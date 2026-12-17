# Dùng dry run và metadata job BigQuery để đo dữ liệu quét, kiểm tra partition pruning và giới hạn chi phí bài chạy

## 1. Mục tiêu và phạm vi

Trong pipeline Google Cloud, một câu SQL đúng kết quả vẫn có thể đọc quá nhiều dữ liệu. Bài này thiết lập vòng kiểm soát cho bước biến đổi BigQuery:

```text
SQL đã biên dịch + tham số + location
               |
               v
        Dry run, ghi ước lượng
               |
        Kiểm tra ngân sách
          /           \
       Không          Đạt
        |              |
    Dừng, sửa SQL   Chạy có maximum_bytes_billed
                       |
                 Ghi metadata job
                       |
             Đối chiếu, phát hiện hồi quy
```

Sau bài học, người học có thể:

- Phân biệt dữ liệu ước lượng, dữ liệu xử lý và dữ liệu tính phí.
- Thiết kế phép so sánh để kiểm tra partition pruning.
- Đặt trần theo byte cho từng truy vấn on-demand.
- Gắn số đo với phiên bản SQL và lần chạy pipeline để điều tra được sau này.

Đây là kỹ năng DataOps áp dụng cho tác vụ ELT, mô hình dbt đã biên dịch hoặc truy vấn tiêu thụ dữ liệu sau Spark. Nó không đo chi phí của bản thân Spark, Pub/Sub, Dataflow hay toàn bộ lakehouse.

> Các tên project, bảng và số liệu bên dưới là tình huống học tập. Bài viết không yêu cầu tạo tài nguyên. Chỉ thử trên môi trường đã được cấp quyền và ngân sách. Mã được trình bày để học, không phải bằng chứng một job đã được chạy.

## 2. Chọn đúng số đo trước khi tối ưu

### 2.1. Ba câu hỏi khác nhau

| Câu hỏi | Dữ liệu cần lấy |
|---|---|
| Nếu chạy SQL này thì dự kiến đọc bao nhiêu? | Kết quả dry run, `totalBytesProcessed` |
| Job đã thực sự xử lý bao nhiêu? | `total_bytes_processed` trong metadata job |
| Bao nhiêu byte được dùng làm cơ sở tính phí on-demand? | `total_bytes_billed` |
| Job tiêu thụ tài nguyên tính toán thế nào? | `total_slot_ms`, thời gian chờ và thời gian chạy |
| Kết quả có lấy từ cache không? | `cache_hit` |

API dùng camelCase; các view SQL thường dùng snake_case. `totalBytesProcessedAccuracy` trong thống kê dry run có thể là `PRECISE`, `UPPER_BOUND`, `LOWER_BOUND` hoặc `UNKNOWN`. Không được tự coi mọi ước lượng là một cận trên. [Tham chiếu JobStatistics2](https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/Job#JobStatistics2).

Byte ở đây không phải kích thước file Parquet đã nén trên Cloud Storage hay số byte kết quả trả về. BigQuery tính xử lý theo các cột được đọc. Quy tắc tính phí còn có làm tròn và mức tối thiểu; vì vậy không suy ra rằng `processed = billed` ở mọi job. Với on-demand, mức tối thiểu là 10 MB mỗi bảng được tham chiếu và 10 MB mỗi truy vấn. [Quy tắc giá BigQuery](https://cloud.google.com/bigquery/pricing).

### 2.2. Không dùng byte như hóa đơn chung

Với on-demand, có thể ước tính phần phân tích SQL bằng:

```text
chi_phí_phân_tích ≈ bytes_tính_phí / 2^40 × đơn_giá_mỗi_TiB
```

Đơn giá phải lấy theo khu vực, hợp đồng và thời điểm thực tế. Công thức chưa trừ hạn mức miễn phí hoặc chiết khấu, chưa gồm lưu trữ và dịch vụ khác.

Với capacity-based, tiền tính toán gắn với slot capacity; không lấy `total_bytes_billed × đơn_giá_TiB` để kết luận hóa đơn. `total_slot_ms` cũng không tự chuyển thành chi phí chính xác của một job nếu chưa có phương pháp phân bổ reservation. [Các mô hình chi phí BigQuery](https://docs.cloud.google.com/bigquery/docs/best-practices-costs).

Đơn vị dùng trong bài:

```text
1 GiB = 1,073,741,824 byte
1 TiB = 1,099,511,627,776 byte
8 GiB = 8,589,934,592 byte
```

Không viết “8 GB” rồi truyền số byte của 8 GiB mà không giải thích.

## 3. Tình huống: tác vụ tổng hợp đơn hàng mỗi ngày

Giả sử đã có bảng native BigQuery `YOUR_PROJECT.analytics.orders` tại `asia-southeast1`:

| Cột | Kiểu | Ý nghĩa |
|---|---|---|
| `order_date` | DATE | Ngày nghiệp vụ, cũng là cột partition theo ngày |
| `order_id` | STRING | Mã đơn hàng |
| `customer_id` | STRING | Mã khách hàng |
| `amount` | NUMERIC | Giá trị đơn |
| `payload` | STRING | Nội dung thô, không cần cho báo cáo này |

Giả định phục vụ phép đo:

- Bảng có 30 partition từ 2026-01-01 đến hết 2026-01-30.
- Bảng chưa cluster; không dùng row-level access policy.
- Dữ liệu không thay đổi trong lúc so sánh.
- Tác vụ cần tổng tiền và số đơn của ngày 2026-01-15.
- Ngân sách nội bộ của một truy vấn là 8 GiB.

Trước khi thử, xác nhận kiểu partition trong thông tin bảng. Tên cột có chữ “date” không chứng minh bảng đã partition theo cột đó. Nếu bảng đã bắt buộc partition filter, truy vấn thiếu filter có thể bị từ chối; giữ nguyên rào chắn này, không tắt chỉ để lấy số baseline.

Có thể khảo sát phân bố partition bằng metadata:

```sql
SELECT
  partition_id,
  total_rows,
  total_logical_bytes,
  ROUND(total_logical_bytes / POW(1024, 3), 3) AS logical_gib
FROM `YOUR_PROJECT.analytics.INFORMATION_SCHEMA.PARTITIONS`
WHERE table_name = 'orders'
ORDER BY partition_id;
```

`total_logical_bytes` mô tả dữ liệu lưu trong partition, không phải số byte chắc chắn quét bởi một SQL chỉ chọn vài cột. View này dùng để nhận biết ngày rỗng hoặc ngày có dữ liệu đột biến, không thay cho dry run. [View PARTITIONS](https://docs.cloud.google.com/bigquery/docs/information-schema-partitions).

## 4. Kiểm tra partition pruning bằng phép so sánh có kiểm soát

Partition pruning là loại bỏ partition không cần đọc. Điều kiện phải cho phép BigQuery xác định partition từ bộ lọc; biểu thức phụ thuộc kết quả đọc một bảng khác có thể không làm được việc đó. [Truy vấn bảng partition](https://docs.cloud.google.com/bigquery/docs/querying-partitioned-tables).

### 4.1. Chỉ thay bộ lọc, giữ nguyên phần còn lại

**A. Baseline, chỉ dry run, không chạy thật:**

```sql
SELECT
  COUNT(order_id) AS order_count,
  SUM(amount) AS gross_amount
FROM `YOUR_PROJECT.analytics.orders`;
```

**B. Cùng projection và phép tổng hợp, thêm ngày partition:**

```sql
SELECT
  COUNT(order_id) AS order_count,
  SUM(amount) AS gross_amount
FROM `YOUR_PROJECT.analytics.orders`
WHERE order_date >= DATE '2026-01-15'
  AND order_date < DATE '2026-01-16';
```

**C. Mở rộng có chủ đích sang hai ngày:**

```sql
SELECT
  COUNT(order_id) AS order_count,
  SUM(amount) AS gross_amount
FROM `YOUR_PROJECT.analytics.orders`
WHERE order_date >= DATE '2026-01-15'
  AND order_date < DATE '2026-01-17';
```

Để so sánh đúng, giữ cùng bảng, cùng các cột, cùng thời điểm dữ liệu. Không so `SELECT *` cả tháng với một phép tổng hợp một ngày rồi quy toàn bộ mức giảm cho pruning.

Ví dụ **kết quả giả lập**, không phải số đo từ Google Cloud:

| Biến thể | Ước lượng dry run |
|---|---:|
| A: không giới hạn ngày | 180 GiB |
| B: một ngày | 6 GiB |
| C: hai ngày | 12 GiB |

Từ giả định này:

```text
tỷ_lệ_giảm_B_so_với_A = 1 - 6 / 180 = 96.67%
tỷ_lệ_byte_còn_lại = 6 / 180 = 3.33%
```

B là ứng viên phù hợp trần 8 GiB; C thì không. Sự thay đổi theo cửa sổ ngày là bằng chứng phù hợp với pruning, không phải danh sách chính xác các partition đã đọc. Partition không đều nhau thì hai ngày không nhất thiết gấp đôi một ngày.

### 4.2. Bộ lọc động dễ làm phép đo sai ý định

```sql
-- Không dùng làm cách bảo đảm chỉ quét một partition.
SELECT
  COUNT(o.order_id) AS order_count,
  SUM(o.amount) AS gross_amount
FROM `YOUR_PROJECT.analytics.orders` AS o
WHERE o.order_date = (
  SELECT MAX(c.target_date)
  FROM `YOUR_PROJECT.control.run_calendar` AS c
);
```

Đề xuất thiết kế: orchestration xác định ngày chạy trước, rồi truyền tham số DATE cho SQL. Không “chữa” bằng cách xóa bộ lọc nghiệp vụ. Kiểm tra lại dry run sau khi SQL được render.

Một số tình huống cần phân biệt:

- Partition theo `order_date`: lọc chính cột đó.
- Partition theo thời gian nạp: kiểm tra `_PARTITIONTIME` hoặc `_PARTITIONDATE`, không nhầm với ngày sự kiện.
- Bảng cluster: block pruning và partition pruning là hai cơ chế khác nhau.
- Không khẳng định mọi hàm bọc cột ngày đều phá pruning. Với biểu thức thực tế, dùng phép đo thay vì quy tắc tuyệt đối.

Đối với ngày nghiệp vụ Việt Nam nhưng partition theo thời gian UTC, viết rõ quy ước múi giờ. Giảm byte mà bỏ sót các đơn quanh nửa đêm vẫn là một lỗi dữ liệu.

## 5. Dry run: kiểm tra trước, chưa chạy truy vấn dữ liệu

Dry run xác thực truy vấn và trả ước lượng; không dùng query slots và không bị tính phí cho lần dry run. Nó không trả kết quả của phép tổng hợp để xác nhận nghiệp vụ. Với federated query, số 0 có thể chỉ là cận dưới; bảng có row-level security cũng có thể trả 0 để bảo vệ thông tin. [Hướng dẫn dry run](https://docs.cloud.google.com/bigquery/docs/running-queries#dry-run).

### 5.1. Ví dụ Python chỉ dry run

Điều kiện trước khi người học tự chạy:

- Đã có `google-cloud-bigquery` và Application Default Credentials phù hợp.
- Có quyền tạo query job ở project thực thi, quyền đọc dữ liệu cần thiết.
- Thay `YOUR_PROJECT` bằng project được phép sử dụng.
- Dataset và location khớp với ví dụ hoặc được sửa đồng bộ.

```python
import datetime
import hashlib
from google.cloud import bigquery

PROJECT = "YOUR_PROJECT"
LOCATION = "asia-southeast1"
CAP_BYTES = 8 * 1024**3
RUN_DATE = datetime.date(2026, 1, 15)

sql = """
SELECT
  COUNT(order_id) AS order_count,
  SUM(amount) AS gross_amount
FROM `YOUR_PROJECT.analytics.orders`
WHERE order_date = @run_date
"""

parameters = [
    bigquery.ScalarQueryParameter("run_date", "DATE", RUN_DATE)
]
client = bigquery.Client(project=PROJECT)

dry_config = bigquery.QueryJobConfig(
    dry_run=True,
    use_query_cache=False,
    query_parameters=parameters,
)
dry_job = client.query(
    sql,
    location=LOCATION,
    job_config=dry_config,
)
estimated_bytes = dry_job.total_bytes_processed
stats = dry_job.to_api_repr().get("statistics", {}).get("query", {})
accuracy = stats.get("totalBytesProcessedAccuracy", "UNKNOWN")

print({
    "sql_sha256": hashlib.sha256(sql.encode("utf-8")).hexdigest(),
    "run_date": RUN_DATE.isoformat(),
    "location": LOCATION,
    "estimated_bytes": estimated_bytes,
    "estimate_accuracy": accuracy,
    "cap_bytes": CAP_BYTES,
})

if estimated_bytes is None:
    raise RuntimeError("Thiếu ước lượng; cần xem xét thủ công.")
if accuracy in {"LOWER_BOUND", "UNKNOWN"}:
    raise RuntimeError("Không dùng ước lượng này làm bảo đảm ngân sách.")
if estimated_bytes > CAP_BYTES:
    raise RuntimeError("Vượt trần nội bộ; không nộp job chạy thật.")

print("Qua cổng ước lượng. Chưa chạy truy vấn thật.")
```

Nếu client hoặc loại truy vấn không cung cấp accuracy, đoạn mã chủ động dừng. Đây là **chính sách bảo thủ của ví dụ**, không phải điều kiện bắt buộc của BigQuery. Không đổi `UNKNOWN` thành `PRECISE` cho tiện.

Hash SQL chưa đủ nhận dạng lần chạy: cùng chuỗi SQL nhưng tham số ngày khác nhau có thể đọc lượng dữ liệu khác. Khi lưu bằng chứng, giữ cả tham số không nhạy cảm, version nguồn và location. Không đưa token, khóa dịch vụ hoặc dữ liệu cá nhân vào log.

### 5.2. Dry run không phải cam kết không thay đổi

Giữa dry run và chạy thật, bảng có thể nhận thêm dữ liệu, view có thể đổi hoặc tham số bị thay thế. Vì vậy cổng trước chạy và giới hạn gắn với job thật phải cùng tồn tại.

Đối với dbt, kiểm tra SQL sau compile của đúng target và nhánh incremental/full-refresh. Dry run một câu SELECT rút gọn không bảo đảm chi phí cho câu MERGE thực sự do adapter gửi đi.

## 6. Giới hạn bài chạy bằng maximum bytes billed

`maximum_bytes_billed` trong Python tương ứng `maximumBytesBilled` của API và `--maximum_bytes_billed` của bq. Đây là rào chắn theo byte cho truy vấn on-demand: khi ước lượng trước thực thi vượt giới hạn, truy vấn bị từ chối mà không tính phí truy vấn đó. Với bảng cluster, ước lượng có thể là cận trên lớn hơn thực tế nên có thể bị từ chối dù lần chạy thật có khả năng đọc ít hơn. [Giới hạn byte tính phí](https://docs.cloud.google.com/bigquery/docs/best-practices-costs#restrict_the_number_of_bytes_billed_per_query).

**Đoạn sau là chạy thật, có thể phát sinh phí.** Chỉ dùng sau khi có ngân sách và sau phần dry run ở trên; không phải bước cần chạy để đọc bài.

```python
run_config = bigquery.QueryJobConfig(
    use_query_cache=False,
    maximum_bytes_billed=CAP_BYTES,
    query_parameters=parameters,
    labels={
        "pipeline": "daily_orders",
        "step": "aggregate",
        "purpose": "pruning_lab",
    },
)
job = client.query(sql, location=LOCATION, job_config=run_config)
print({"job_id": job.job_id, "location": job.location})
job.result()  # Chờ hoàn tất; lỗi được đưa lên caller.
print({
    "processed_bytes": job.total_bytes_processed,
    "billed_bytes": job.total_bytes_billed,
    "cache_hit": job.cache_hit,
    "slot_ms": job.slot_millis,
})
```

Lưu `job_id` ngay khi nộp để vẫn điều tra được nếu bước chờ lỗi. Khi triển khai thật, ghi cả trạng thái thất bại, không chỉ log các job thành công.

Nguyên tắc vận hành cho ví dụ:

1. Giữ 8 GiB là chính sách đã chấp thuận, không tự nâng lên chỉ để retry qua lỗi.
2. Sửa phạm vi ngày hoặc projection trước khi đề xuất ngân sách lớn hơn.
3. Nếu muốn backfill 30 ngày, phân bổ ngân sách cho toàn backfill, không coi trần mỗi job là trần tổng.
4. Không dùng timeout hay nút Cancel thay cho trần byte; hủy job đang chạy vẫn có thể phát sinh phí. [Lưu ý về tính phí và hủy truy vấn](https://cloud.google.com/bigquery/pricing).

`LIMIT 10` giới hạn kết quả, không phải rào chắn ngân sách đáng tin cậy. Việc chọn đúng cột và giảm đầu vào cần được đánh giá riêng với xử lý join, aggregate và shuffle. [Tối ưu tính toán truy vấn](https://docs.cloud.google.com/bigquery/docs/best-practices-performance-compute).

## 7. Lấy metadata sau chạy và đọc đúng trạng thái

### 7.1. Không bỏ qua project, location và quyền

Một khóa tra cứu nên gồm `project_id + location + job_id`. Project chứa bảng có thể khác project thực thi và chịu phí query. `DONE` chỉ nghĩa là job đã kết thúc; cần kiểm tra `error_result` để phân biệt thành công và lỗi. [Quản lý job BigQuery](https://docs.cloud.google.com/bigquery/docs/managing-jobs).

`JOBS_BY_PROJECT` cung cấp metadata gần thời gian thực. Cần quyền `bigquery.jobs.listAll` và quyền nộp truy vấn metadata; không cấp BigQuery Admin chỉ để làm báo cáo. View phải có region qualifier và location thực thi tương ứng. [View JOBS](https://docs.cloud.google.com/bigquery/docs/information-schema-jobs).

### 7.2. Truy vấn một job cụ thể

Thay `JOB_ID_FROM_CLIENT` bằng ID đã ghi; chạy SQL metadata tại `asia-southeast1`:

```sql
SELECT
  job_id,
  parent_job_id,
  creation_time,
  start_time,
  end_time,
  state,
  statement_type,
  error_result.reason AS error_reason,
  error_result.message AS error_message,
  cache_hit,
  total_bytes_processed,
  total_bytes_billed,
  ROUND(total_bytes_processed / POW(1024, 3), 3) AS processed_gib,
  ROUND(total_bytes_billed / POW(1024, 3), 3) AS billed_gib,
  total_slot_ms,
  TIMESTAMP_DIFF(start_time, creation_time, MILLISECOND) AS queue_ms,
  TIMESTAMP_DIFF(end_time, start_time, MILLISECOND) AS elapsed_ms
FROM `YOUR_PROJECT.region-asia-southeast1.INFORMATION_SCHEMA.JOBS_BY_PROJECT`
WHERE creation_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
  AND job_id = 'JOB_ID_FROM_CLIENT';
```

Thời gian trong ví dụ:

```text
queue_ms   = start_time - creation_time
elapsed_ms = end_time - start_time
```

Không dùng `total_slot_ms / 1000` làm thời gian chạy theo đồng hồ. Ví dụ giả lập: job chạy 10 giây và dùng tổng 200.000 slot-ms tương đương trung bình khoảng 20 slot trong khoảng đó; không phải job chạy 200 giây.

Nếu chưa thấy job, kiểm tra bộ ba định danh, cửa sổ thời gian, độ trễ metadata và quyền trước khi kết luận “không có phí”. Không đổi giá trị `NULL` thành 0 một cách âm thầm.

Truy vấn `INFORMATION_SCHEMA` cũng có chi phí: on-demand có mức tối thiểu 10 MB, capacity-based dùng slots; kết quả các truy vấn metadata này không được cache. Có thể dùng API lấy metadata một job khi chỉ cần kiểm tra job đó, thay vì quét lịch sử liên tục. [Chi phí INFORMATION_SCHEMA](https://docs.cloud.google.com/bigquery/docs/information-schema-intro#pricing).

### 7.3. Kiểm tra cache trước khi so sánh

Nếu `cache_hit = TRUE`, không dùng việc job đọc ít hoặc chạy nhanh để kết luận đã pruning tốt hơn. Khi thí nghiệm có ngân sách, tắt query result cache bằng `use_query_cache=False`; trong production có thể giữ cache để tận dụng lợi ích của nó. Tắt result cache không có nghĩa loại bỏ mọi cơ chế cache của hệ thống. [Kết quả truy vấn được cache](https://docs.cloud.google.com/bigquery/docs/cached-results).

### 7.4. Cần xem số partition đã xử lý?

Trong JSON metadata API, xem `statistics.query.totalPartitionsProcessed` nếu trường này được cung cấp. Nó cộng partition từ tất cả bảng partition mà job tham chiếu, không cho danh sách từng partition và không phải cột `total_partitions_processed` của view JOBS. [Thống kê query job](https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/Job#JobStatistics2).

Với truy vấn chỉ một bảng của tình huống, đây là bằng chứng bổ sung hữu ích. Với join nhiều bảng, không diễn giải “2 partition” thành “2 ngày của bảng orders” khi chưa phân tích từng nguồn.

## 8. Từ số đo đơn lẻ đến kiểm soát pipeline

Đề xuất bản ghi vận hành tối thiểu:

| Nhóm | Thuộc tính |
|---|---|
| Định danh | Pipeline, task, run ID, attempt, phiên bản code |
| Đầu vào | SQL hash, tham số ngày, chế độ incremental hoặc full-refresh |
| Dự kiến | Dry-run bytes, accuracy, thời điểm ước lượng, trần byte |
| Job | Project thực thi, location, job ID, parent job ID |
| Kết quả | State, lỗi, cache hit, processed bytes, billed bytes, slot-ms |
| Nghiệp vụ | Số dòng đầu ra, đối soát tổng tiền, kiểm tra trùng mã đơn |

Đây là thiết kế đề xuất, không phải schema bắt buộc của Google Cloud. Một bản ghi phải nối được ngược về SQL thực sự đã gửi. Nếu retry tạo attempt khác, lưu riêng để tổng hợp đủ chi phí và tìm nguyên nhân lặp.

Ví dụ chính sách nhóm có thể thống nhất:

```text
Nếu dry run > 8 GiB:
    chặn submit và ghi lý do
Nếu estimate không đủ tin cậy:
    chuyển kiểm tra thủ công, không tự cho qua
Nếu job thất bại:
    ghi định danh và lỗi, không tự nâng trần
Nếu thành công nhưng processed tăng bất thường:
    kiểm tra ngày chạy, schema, SQL đã compile và dữ liệu tăng
Nếu kết quả sai đối soát:
    fail kiểm tra chất lượng dù chi phí thấp
```

Baseline nên tách theo loại tác vụ, số ngày và lượng dữ liệu. Một ngày cao điểm kinh doanh không giống lỗi full scan; một tác vụ backfill không nên so trực tiếp với job một ngày.

Đối với streaming, xác định rõ mỗi lần biến đổi xử lý cửa sổ nào, dữ liệu đến muộn được đọc lại bao nhiêu ngày và số lần chạy trong ngày. Chi phí mỗi job thấp nhưng chạy quá thường xuyên vẫn có thể vượt kế hoạch.

### 8.1. Tránh cộng trùng script cha và job con

Script nhiều câu lệnh có parent job và các child job. Khi tổng hợp chi phí từ JOBS, loại hàng `statement_type = 'SCRIPT'` để không cộng lại số đã có ở child jobs:

```sql
AND (statement_type IS NULL OR statement_type <> 'SCRIPT')
```

Không đồng thời loại tất cả hàng có `parent_job_id`, vì có thể bỏ mất chính những child job cần tính. Quy tắc này phục vụ tổng hợp mức statement; bảng theo dõi cấp pipeline vẫn giữ quan hệ cha-con. [Hướng dẫn tổng hợp từ JOBS](https://docs.cloud.google.com/bigquery/docs/information-schema-jobs).

### 8.2. Dry run không bao phủ mọi script

Với script, `CALL` không kiểm tra nội dung procedure; DDL khiến dry run dừng sau câu DDL đầu; `EXECUTE IMMEDIATE` không thực thi SQL động để xác thực; ước lượng DML không phản ánh dữ liệu đã bị thay đổi bởi các câu trước đó. [Giới hạn dry run nhiều câu lệnh](https://docs.cloud.google.com/bigquery/docs/multi-statement-queries#dry-run_a_multi-statement_query).

Vì vậy một pipeline gồm procedure, MERGE và bảng tạm cần kiểm soát từng bước thực sự chạy, không dùng một lần dry run script làm “chứng nhận toàn pipeline dưới 8 GiB”.

## 9. Thực hành tự đối chiếu, không cần tài khoản cloud

### Đề bài

Dùng bảng số liệu **giả lập độc lập** sau. Tất cả job thành công, on-demand, cùng phiên bản bảng và cùng projection; đơn vị GiB đã được thống nhất. “Billed” là số cho sẵn, không cần tự áp dụng lại quy tắc làm tròn.

| Job | Cửa sổ dữ liệu | Dry run | Processed | Billed | Cache hit |
|---|---|---:|---:|---:|---|
| J1 | Không giới hạn ngày | 180 | 180 | 180 | false |
| J2 | Một ngày | 6 | 6 | 6 | false |
| J3 | Một ngày, lặp lại J2 | 6 | 0 | 0 | true |

Giới hạn mỗi truy vấn là 8 GiB. Trả lời:

1. Truy vấn nào được phép nộp theo cổng ước lượng? Có nên chạy thật J1 để hoàn thành phép so sánh không?
2. Mức giảm byte từ J1 sang J2 là bao nhiêu?
3. J3 có chứng minh lần sửa SQL mới đã pruning tốt hơn J2 không?
4. Nếu lên kế hoạch 12 lần chạy kiểu J2, mỗi lần được tính phí 6 GiB, tổng dự kiến là bao nhiêu TiB?
5. Nếu một job mới có dry run 12 GiB nhưng giới hạn vẫn 8 GiB, scheduler nên tự tăng giới hạn lên 16 GiB không?
6. Một job `DONE`, `error_result` khác NULL có được đánh dấu thành công không?

### Gợi ý tự đối chiếu

1. Theo số ước lượng, J2 và J3 không vượt trần; J1 bị chặn. Không cần chạy J1 thật, dry run đã đủ làm baseline cho phép kiểm tra trước chạy.
2. `1 - 6/180 = 96.67%`. So cùng projection nên không lẫn hiệu ứng bỏ cột.
3. Không. J3 dùng result cache, không phải một lần đọc đầu vào tương đương J2.
4. `12 × 6 = 72 GiB = 72/1024 = 0.0703125 TiB`. Đây là tổng byte theo giả định, chưa phải hóa đơn.
5. Không. Dừng và kiểm tra phạm vi dữ liệu/SQL; thay ngân sách là quyết định riêng.
6. Không. `DONE` bao gồm cả job kết thúc do lỗi.

Thử mở rộng suy luận: mỗi lần retry có thể tạo thêm một lần xử lý được tính phí. Ngân sách phải gắn với số attempt và cửa sổ backfill, không chỉ số task trên DAG.

## 10. Checklist hoàn thành

- [ ] Xác nhận đúng cột và kiểu partition, cùng project/location.
- [ ] Đo SQL cuối cùng với đúng tham số, không đo bản viết tay khác.
- [ ] Tách tác động của pruning, projection và cache.
- [ ] Ghi bytes cùng đơn vị và mức tin cậy của ước lượng.
- [ ] Không diễn giải dry run 0 bytes thành miễn phí trong mọi trường hợp.
- [ ] Gắn trần byte vào job thật, không chỉ kiểm tra phía scheduler.
- [ ] Giữ `job_id`, trạng thái lỗi và quan hệ cha-con.
- [ ] Không cộng trùng script cha với statement con.
- [ ] Đối soát kết quả nghiệp vụ song song với chi phí.
- [ ] Có ngân sách tổng cho lịch chạy, retry và backfill.

**Điểm cốt lõi:** dry run hỗ trợ quyết định trước chạy; trần byte bảo vệ lần chạy on-demand; metadata job chứng minh điều đã xảy ra. Cần cả ba để một bước biến đổi dữ liệu vừa đúng, vừa kiểm soát được.
