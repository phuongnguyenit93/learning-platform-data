# Giới hạn truy vấn lịch sử, tài nguyên và tính năng theo phiên bản triển khai

> **Chương:** Các thế hệ InfluxDB  
> **Dịch vụ:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Bối cảnh:** InfluxDB lưu trữ và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Khi thiết kế hệ thống, phải phân biệt **thế hệ engine**, **sản phẩm/kiểu triển khai**, **ngôn ngữ truy vấn**, **chính sách lưu giữ**, **khả năng đọc lịch sử**, **hạn mức tài nguyên** và **công cụ thu thập, cảnh báo**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao “giữ được dữ liệu một năm” **không** đồng nghĩa với “một truy vấn có thể đọc trọn một năm”, và vì sao truy vấn một ngày của năm trước khác với truy vấn liên tục 365 ngày.
2. Đọc đúng giới hạn của InfluxDB 1.x, 2.x, 3 Core, 3 Enterprise và các dịch vụ InfluxDB Cloud, tránh gộp tất cả thành “InfluxDB 3”.
3. Nhận diện năm nhóm giới hạn: retention, cửa sổ lịch sử/file scan, CPU–RAM–I/O, quota dịch vụ, và tính năng theo edition.
4. Chọn cú pháp InfluxQL, Flux hoặc SQL đúng phiên bản; thiết kế query có bộ lọc thời gian, tag và mức tổng hợp phù hợp.
5. Đề xuất cách chia cửa sổ lịch sử, downsampling, giới hạn cardinality, cấu hình collector Telegraf, kiểm soát alert và đo hiệu năng thực nghiệm.

Các giá trị cấu hình ở bài này mô tả **tài liệu InfluxData được đối chiếu ngày 07/12/2026**. Đối với triển khai thật, kiểm tra lại đúng **phiên bản minor, edition, loại engine, gói dịch vụ và configuration thực tế**: mặc định, tên option, quota và tính năng có thể thay đổi giữa các bản phát hành.

## 2. Năm ranh giới thường bị nhầm lẫn

Một hệ thống nhận nhiệt độ cảm biến mỗi 10 giây, giữ dữ liệu 180 ngày. Kỹ sư thử truy vấn tất cả bản ghi 180 ngày rồi gặp lỗi. Điều đó **chưa chứng minh dữ liệu đã mất**. Truy vấn có thể vi phạm giới hạn file, thời gian thực thi, bộ nhớ hoặc quota, trong khi dữ liệu vẫn còn trên đĩa.

| Ranh giới | Câu hỏi đúng | Ví dụ lỗi / hiểu nhầm |
|---|---|---|
| **Retention** (thời hạn giữ) | Timestamp của point còn thuộc thời gian được phép đọc không? | Dữ liệu ngoài 30 ngày bị hết hạn, dù file vật lý chưa dọn ngay |
| **Query lookback/window** | Một query được phép quét bao nhiêu giờ/ngày hoặc bao nhiêu file? | InfluxDB 3 Core mặc định thường giới hạn ~72 giờ dữ liệu **mỗi truy vấn** |
| **Tài nguyên cục bộ** | CPU, RAM, cache, IOPS, băng thông và số query đồng thời có đủ không? | Query `GROUP BY` triệu series làm đầy RAM hoặc tăng thời gian |
| **Service quota** | Nhà cung cấp cho phép bao nhiêu dữ liệu đọc/ghi, thời gian xử lý, file và partition? | Cloud trả `429 Too Many Requests` hoặc `ResourceExhausted` |
| **Feature/edition** | Bản này có SQL, Flux, InfluxQL, compaction lịch sử, HA, alerting, retention cập nhật được không? | Copy query Flux từ InfluxDB 2 sang InfluxDB 3; kỳ vọng Core tự có HA Enterprise |

**Phân biệt ba chiều thời gian:**

- **Tuổi dữ liệu:** bản ghi đo ở tháng trước vẫn có thể hợp lệ nếu retention đủ dài.
- **Độ rộng truy vấn:** truy vấn từ 01/11 đến 02/11 (24 giờ) khác hẳn truy vấn từ 01/01 đến 01/12 (nhiều tháng), dù cùng kết thúc bằng truy vấn những point cũ.
- **Độ phân giải kết quả:** trả từng mẫu 10 giây khác với tính một giá trị trung bình mỗi giờ. Kết quả ít dòng không tự bảo đảm engine đọc ít file, nhưng tiền tổng hợp đúng cách có thể giảm đáng kể khối lượng đọc.

### 2.1. Ví dụ tính tải thô

Giả sử **10.000 cảm biến**, mỗi cảm biến ghi **một point mỗi 10 giây**, mỗi point gồm hai field số thực và ba tag ổn định.

```text
Số point/ngày = 10.000 × (86.400 / 10) = 86.400.000
Số point/30 ngày = 2.592.000.000
Số point/180 ngày = 15.552.000.000
```

Đây là lượng point logic, **không phải số byte** hay số series. Số byte phụ thuộc nén, loại field, mật độ tag, index, WAL, compaction và hình thức triển khai. Số series và số file có thể tăng theo tốc độ khác số point. Nếu mỗi cảm biến thay `session_id` trong tag ở mỗi lần gửi, tính cardinality sẽ rất khác trường hợp chỉ dùng `sensor_id` và `site`.

## 3. Ma trận thế hệ, sản phẩm và truy vấn lịch sử

### 3.1. Những dòng sản phẩm không thể đánh đồng

| Triển khai | Engine/mô hình | Ngôn ngữ truy vấn phù hợp | Giới hạn truy vấn lịch sử chủ yếu | Nhận xét về tính năng |
|---|---|---|---|---|
| **InfluxDB 1.x OSS** | TSM, database + retention policy (RP), shard/series index | **InfluxQL**; Flux ở các bản 1.x hỗ trợ và khi bật/cấu hình | Không có quy tắc “72 giờ” cố định kiểu Core 3; bị chi phối bởi RP, shard, cardinality, tốc độ I/O, timeout/concurrency | Continuous query (CQ), RP; OSS đơn nút không tự có HA cluster |
| **InfluxDB 1.x Enterprise/Cloud** | Nền tảng 1.x, có triển khai cụm/dịch vụ | InfluxQL; khả năng Flux theo bản/cấu hình | Tương tự nguyên lý TSM nhưng còn cấu hình cụm, dịch vụ, hợp đồng | HA, replica và mở rộng phụ thuộc gói/cấu trúc cụm |
| **InfluxDB 2.x OSS** | TSM/TSI, organization + bucket (kèm retention) | **Flux**; InfluxQL qua tương thích/DBRP mapping khi được cấu hình | Không áp giới hạn 72 giờ của Core 3; có giới hạn RAM Flux, hàng đợi/query concurrency, retention, shard, máy chủ | Task Flux, checks/notification rules theo khả năng của bản 2.x |
| **InfluxDB Cloud (TSM)** | Dịch vụ managed trên engine TSM | Flux, InfluxQL (theo endpoint/DBRP mapping) | Quota theo plan: thời gian query, băng thông đọc, cardinality, số tài nguyên | Hạn mức thuộc **plan**, không suy ra từ OSS 2.x |
| **InfluxDB 3 Core (OSS)** | Columnar Arrow/Parquet + DataFusion; database/table | **SQL, InfluxQL**; **không hỗ trợ Flux** | Mặc định `--query-file-limit=432` file; thường tương ứng **tối đa khoảng 72 giờ mỗi query**, có thể ít hơn | Retention database đặt khi tạo, không sửa trực tiếp trong Core; cache gần nhất/distinct, Processing Engine; không có kiến trúc HA Enterprise |
| **InfluxDB 3 Enterprise** | Engine 3 và cơ chế lưu/index/compaction nâng cao; tùy bản có engine nâng cấp | SQL, InfluxQL; không Flux | Thiết kế cho truy vấn lịch sử rộng và compaction hiệu quả; vẫn giới hạn bởi tài nguyên/cấu hình/edition, không phải vô hạn | HA, read replica, retention mức database/table và thay đổi retention; tính năng cụ thể theo bản và license |
| **InfluxDB Cloud Serverless (engine 3)** | Managed, multi-tenant, bucket/table; API ghi kiểu v1/v2 | SQL, InfluxQL; Flux **không được hỗ trợ chính thức** | Quota theo plan và giới hạn file/partition, thời gian query; **không** áp mặc định 432 file của Core | Có giới hạn bảng/cột trên bucket; không có native v3 write API hoặc Processing Engine như Enterprise |
| **InfluxDB Cloud Dedicated / InfluxDB 3 Cloud và các gói managed khác** | Dịch vụ InfluxDB 3 dành cho workload riêng/tùy sản phẩm | SQL, InfluxQL | Tùy cấu hình cluster, tài nguyên query, timeout, SLA và hợp đồng | Khả năng scale, replica, vận hành phụ thuộc SKU; phải đọc tài liệu đúng sản phẩm |

> **Điểm then chốt:** “1.x/2.x/3.x” là **thế hệ**, còn “OSS/Core/Enterprise/Cloud Serverless/Cloud Dedicated” là **kiểu cung cấp và giới hạn sản phẩm**. Chữ “InfluxDB Cloud” trên hai tài khoản có thể chỉ hai engine khác nhau. Hãy xác minh tên engine trước khi viết query hoặc migration.

### 3.2. Lược đồ quyết định nhanh

```mermaid
flowchart TD
    Q[Muốn truy vấn lịch sử hoặc báo cáo dài hạn] --> V{Đang dùng sản phẩm nào?}
    V --> A[1.x TSM]
    V --> B[2.x OSS / Cloud TSM]
    V --> C[3 Core]
    V --> D[3 Enterprise / 3 Cloud]
    A --> AA[Kiểm tra RP, shard, InfluxQL, index, query timeout]
    B --> BB[Kiểm tra bucket retention, Flux/InfluxQL, quota và RAM]
    C --> CC[Kiểm tra retention, số Parquet file, cửa sổ và RAM]
    D --> DD[Kiểm tra compaction, cấp quyền, SLA, quota và tài nguyên]
    CC --> E{Cửa sổ vượt hạn mức file?}
    E -->|Có| F[Chia khoảng / tiền tổng hợp / cân nhắc Enterprise]
    E -->|Không| G[Benchmark query và tải đồng thời]
```

## 4. Trọng tâm: tại sao InfluxDB 3 Core thường chỉ query khoảng 72 giờ?

InfluxDB 3 Core ghi dữ liệu vào cấu trúc Parquet theo các khoảng thời gian (*generation 1*). Đường truy vấn phải mở các file Parquet phù hợp với điều kiện thời gian và bộ lọc. Core đặt giới hạn **số file mà một truy vấn được đọc**, mặc định hiện hành:

```text
--query-file-limit = 432 file
--gen1-duration   = 10m

Giả định lý tưởng: 1 file cho mỗi khoảng 10 phút
432 file × 10 phút = 4.320 phút = 72 giờ = 3 ngày
```

Nguồn: [InfluxDB 3 Core configuration options — query-file-limit và gen1-duration](https://docs.influxdata.com/influxdb3/core/reference/config-options/) và [Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/).

Đó là **ước lượng trên điều kiện mặc định**, không phải luật “dữ liệu cũ hơn 72 giờ bị cấm”:

1. **Một query đọc 24 giờ ở sáu tháng trước** có thể thành công nếu retention còn giữ dữ liệu, số file đọc trong giới hạn và có đủ tài nguyên.
2. **Một query đọc 30 ngày gần nhất** có thể thất bại vì đụng quá nhiều file dù mọi point đều chưa hết hạn.
3. **Ngay cả query ngắn hơn 72 giờ** có thể vượt 432 file nếu một khoảng thời gian có nhiều file (ví dụ ingest trễ/backfill, nhiều lô ghi), hoặc cách tổ chức file làm số file scan tăng.
4. Không phải query nào cũng phải đọc đúng một file cho mỗi 10 phút; bộ lọc table/series và trạng thái compaction ảnh hưởng số file thực sự chạm đến.

### 4.1. Mô hình hình dung

```text
Dữ liệu giữ 180 ngày: |----------------------------------------------|
                         ▲ dữ liệu cũ vẫn còn       ▲ hiện tại

Query A: [24 giờ của 90 ngày trước]  → có thể chạy
Query B: [liền mạch 180 ngày      ]  → rất dễ chạm file limit
Query C: [72 giờ gần nhất        ]  → không bảo đảm chạy nếu >432 file

Retention = dữ liệu nào còn hợp lệ
File limit = một lần query được mở bao nhiêu file
```

Tham số `--query-file-limit` có thể tăng, ví dụ trong lệnh chạy server Core:

```bash
# Tùy chọn khi khởi chạy instance Core, không phải câu SQL.
influxdb3 serve --query-file-limit 864
```

Lệnh trên **chỉ minh họa một tham số**; triển khai thực tế còn cần đầy đủ cấu hình object store, node ID, thông tin xác thực và storage theo hướng dẫn cài đặt. Tăng từ 432 lên 864 **không bảo đảm** đọc được chính xác sáu ngày hoặc làm query nhanh hơn: nhiều file hơn làm tăng thời gian đọc, bộ nhớ, I/O và số GET object storage; có thể dẫn tới **OOM** và ảnh hưởng các truy vấn khác. Trong phần lớn workload Core, cách an toàn hơn là giới hạn thời gian mỗi query, tăng hiệu quả bộ lọc, tính aggregate trước hoặc chọn Enterprise cho lịch sử dài.

### 4.2. Chia cửa sổ lịch sử đúng cách

Thay vì hỏi “nhiệt độ trung bình cả 90 ngày” trong một query trên Core, chia thành nhiều đoạn không chồng lấn, ví dụ 6 giờ/12 giờ/24 giờ (chọn sau benchmark). Mỗi đoạn chạy một SQL query với **mốc UTC rõ ràng**, rồi hợp nhất kết quả trong job/warehouse. Ví dụ trên bảng `device_metrics` có tag `site` và field `temperature_c`:

```sql
-- SQL cho InfluxDB 3 Core/Enterprise.
-- Lấy dữ liệu đúng 1 ngày lịch sử (đầu vào tồn tại, retention đủ dài).
SELECT
  site,
  COUNT(temperature_c) AS sample_count,
  SUM(temperature_c) AS temperature_sum,
  MIN(temperature_c) AS min_temperature,
  MAX(temperature_c) AS max_temperature
FROM device_metrics
WHERE time >= '2026-09-01T00:00:00Z'
  AND time <  '2026-09-02T00:00:00Z'
  AND site = 'plant_hn'
GROUP BY site;
```

Khi ghép nhiều cửa sổ, dùng **`[start, stop)`**: đầu khoảng bao gồm, cuối khoảng loại trừ. Như vậy một point đúng 00:00 ở ranh giới chỉ xuất hiện một lần. Để tính trung bình cả 90 ngày từ các cửa sổ có số sample khác nhau, **không** lấy trung bình các giá trị trung bình một cách đơn giản:

```text
avg_90d = SUM(temperature_sum_per_window)
          / SUM(sample_count_per_window)

min_90d = MIN(min_temperature_per_window)
max_90d = MAX(max_temperature_per_window)
```

Lưu ý `COUNT(field)` bỏ qua field null; nếu cần đếm point hay sự kiện theo quy ước khác, chọn phép đếm phù hợp. Tính p95, tốc độ thay đổi, số sự kiện duy nhất hoặc JOIN ở mức toàn kỳ **không phải luôn có thể tổng hợp chính xác** từ trung bình/ngưỡng đã gộp. Với percentile, cần giữ histogram/phân phối hoặc dùng phương pháp xấp xỉ có sai số được công bố.

### 4.3. Chẩn đoán lỗi Core trước khi tăng tài nguyên

Nếu query thất bại:

1. Kiểm tra message: “query would read too many files”/giới hạn file khác với lỗi hết RAM, timeout và bảng không tồn tại.
2. Giảm cửa sổ từ 72 giờ → 24 giờ → 6 giờ; ghi lại số file truy cập nếu log/metrics cung cấp.
3. Chỉ SELECT field cần dùng, thêm điều kiện `time`, `site`, `sensor_id`; tránh `SELECT *` trên hàng triệu điểm.
4. Đo lần chạy nguội/nóng, số query đồng thời, RAM và cache; object storage có độ trễ khác disk cục bộ.
5. Xác minh retention. Dữ liệu đã hết hạn **không thể phục hồi chỉ bằng việc tăng file limit**.
6. Nếu nhu cầu nghiệp vụ thường xuyên đòi 30–365 ngày trong một query, đánh giá **InfluxDB 3 Enterprise**, kho phân tích hoặc pipeline aggregate lịch sử.

## 5. InfluxDB 1.x: giới hạn theo shard, index và tài nguyên

Dòng InfluxDB 1 OSS sử dụng **TSM** và lưu theo **database → retention policy → shard group**. RP quyết định khoảng thời gian giữ dữ liệu; data được xóa theo shard group khi hết hạn. Đọc lịch sử xa không tự bị chặn bởi quy tắc 72 giờ của Core 3, nhưng truy vấn tháng/năm có thể phải quét nhiều shard và series. Tài liệu sizing 1.x phân biệt query đơn giản vài giờ, query trung bình nhiều tuần và query phức tạp tháng/năm; đây là hướng dẫn đo tải, **không phải SLA cứng**.

### 5.1. Ví dụ InfluxQL đúng phiên bản 1.x

```sql
-- InfluxQL, dùng trong database 'factory' khi retention còn dữ liệu.
-- Tính trung bình mỗi giờ trong 30 ngày.
SELECT MEAN("temperature_c") AS "avg_temp"
FROM "device_metrics"
WHERE "site" = 'plant_hn'
  AND time >= now() - 30d
GROUP BY time(1h), "sensor_id" fill(none)
```

Nếu lọc ít tag, có hàng triệu series, 720 khoảng giờ × series có thể làm tăng RAM/kích thước phản hồi. Giảm độ phân giải, bỏ `sensor_id` khỏi `GROUP BY` nếu không cần so sánh từng cảm biến, và dùng continuous query/retention policy cho tổng hợp dài hạn. **Đừng hiểu `LIMIT 10` là engine sẽ chỉ đọc mười point từ đĩa:** limit áp dụng lên kết quả và không thay thế điều kiện thời gian/index.

### 5.2. Các ràng buộc tài nguyên thường gặp

- **Cardinality:** trên engine TSM, mỗi tổ hợp measurement/tag set (theo mô hình index của phiên bản) làm tăng số series; tag chứa `request_id`/`trace_id` thay đổi liên tục làm index phình. Field có vai trò khác tag khi lọc/nhóm.
- **Shard quá nhiều:** khoảng dữ liệu rất rộng với shard duration ngắn gây nhiều thao tác mở/query shard và metadata.
- **WAL, TSM compaction và disk IOPS:** ghi, nén, query lịch sử và retention cạnh tranh tài nguyên.
- **Concurrency/timeouts:** phần `[coordinator]` của 1.x có `max-concurrent-queries`, `query-timeout`, `log-queries-after`. Ví dụ cấu hình **chỉ dành cho 1.x**:

```toml
[coordinator]
  max-concurrent-queries = 20
  query-timeout = "30s"
  log-queries-after = "10s"
```

Đây là **giá trị ví dụ** cần thử nghiệm, không phải khuyến nghị chung hay mặc định. Mặc định được tài liệu 1 OSS ghi là `max-concurrent-queries = 0` (không giới hạn), `query-timeout = "0s"` (không giới hạn thời gian). “Không giới hạn ở cấu hình” không có nghĩa máy không cạn RAM. Trên 1.x Enterprise, cấu hình, replication, shard ownership và kích thước cluster cũng phải được kiểm tra riêng.

## 6. InfluxDB 2.x: giới hạn theo bucket, Flux và query-controller

InfluxDB 2 OSS vẫn dùng TSM/TSI cho nhánh OSS 2; tổ chức dữ liệu bằng **organization/bucket**, bucket có retention period. Flux thường là công cụ trực tiếp để nhóm/lọc/aggregate; InfluxQL có thể hoạt động thông qua API và **DBRP mapping** được cấu hình tương ứng. Không lấy cú pháp SQL InfluxDB 3 áp vào 2.x.

### 6.1. Ví dụ Flux trên 2.x

```flux
from(bucket: "factory_metrics")
  |> range(start: -30d)
  |> filter(fn: (r) =>
    r._measurement == "device_metrics" and
    r._field == "temperature_c" and
    r.site == "plant_hn"
  )
  |> aggregateWindow(every: 1h, fn: mean, createEmpty: false)
  |> yield(name: "hourly_avg")
```

Điều kiện `range` tránh scan vô hạn; `filter` đẩy lọc xuống sớm; `aggregateWindow` giảm số điểm trả về. Tuy nhiên kết quả 720 điểm/cảm biến vẫn có thể lớn nếu số series nhiều. Khi cần retention dài, cân nhắc bucket dữ liệu thô và bucket aggregate riêng; Flux tasks thuộc hệ 2.x, **không chạy như cũ trên InfluxDB 3**.

### 6.2. Cấu hình sức chịu tải của 2.x OSS

Các option sau thuộc tiến trình `influxd` nhánh OSS v2 và cần đọc lại ở **minor version thực tế**:

| Option OSS v2 | Tác dụng | Điểm cần chú ý |
|---|---|---|
| `query-concurrency` | Số Flux query thực thi đồng thời | `0` nghĩa là không giới hạn ở cấp cấu hình |
| `query-queue-size` | Số query chờ trước khi từ chối thêm | `0` nghĩa là không đặt giới hạn queue |
| `query-memory-bytes` | Hạn mức bộ nhớ một query | Mặc định theo tài liệu là unlimited nếu không cấu hình |
| `query-max-memory-bytes` | Tổng ngân sách bộ nhớ query | Cần đồng bộ với số query đang chạy |
| `query-initial-memory-bytes` | Bộ nhớ ban đầu gán cho query | Phụ thuộc logic đặt memory limit |

Ví dụ chạy server 2.x OSS cho môi trường thử nghiệm (đơn vị là byte):

```bash
# Ví dụ giới hạn số Flux query đồng thời; tùy chỉnh từ benchmark.
influxd --query-concurrency=8 --query-queue-size=16
```

Khi có nhiều dashboard refresh 5 giây một lần, số yêu cầu có thể vượt khả năng truy vấn; một queue không giới hạn làm độ trễ tăng và có thể gây áp lực bộ nhớ. Cần đặt timeout ở API/client phù hợp, điều tiết refresh, giữ `range` hẹp, hoặc pre-aggregate dữ liệu. **Không chép option `influxd` của 2.x sang CLI `influxdb3 serve`**.

### 6.3. Retention ở 2.x không giống truy vấn hết hạn của 3.x

Tài liệu 2 OSS nêu retention xóa **shard group**, không xóa từng point liên tục. Một số point quá hạn tuổi retention vẫn có thể query được **cho đến khi shard group của chúng bị dịch vụ retention dọn**. Điều này khác cơ chế 3 Core/Enterprise: dữ liệu vượt retention được **lọc khỏi kết quả tại thời điểm query**, dù file vật lý có thể chưa bị xóa. Vì vậy **đừng dùng sự xuất hiện của point hơi quá hạn trên 2.x** để chứng minh retention sai; và đừng dùng việc còn file Parquet trên 3.x để suy ra point còn query được.

## 7. InfluxDB 3 Enterprise: mở rộng lịch sử, nhưng vẫn cần ngân sách

Enterprise phát triển từ dòng 3 Core và cung cấp **compaction/index cho truy vấn lịch sử**, HA/read replicas và các năng lực vận hành cấp sản phẩm. Điều này giải quyết bài toán Core thường phải mở quá nhiều file Parquet của khoảng dữ liệu dài: Enterprise tổ chức/compact dữ liệu cho truy vấn lịch sử hiệu quả hơn. Tuy nhiên:

- Query scan nhiều năm, nhiều table và JOIN vẫn tiêu tốn CPU, RAM, băng thông object storage và thời gian, nhất là khi thiếu predicate `time`.
- Năng lực song song chịu giới hạn license, cấu hình lõi/threads và số máy. **Enterprise không có nghĩa mặc định vô hạn core, query hay thời gian**.
- Một số option giới hạn schema/compaction khác nhau giữa **Parquet engine cũ** và **upgraded storage engine** (các bản Enterprise mới). Phải kiểm tra phiên bản và liệu cluster đã nâng storage engine chưa, thay vì copy tham số từ bài blog cho bản 3.0.
- Dùng read replica/HA phải kiểm tra replication lag, failover, backup/restore và lịch bảo trì; không tự suy từ một nút Core.

Ví dụ dùng SQL trên Enterprise cũng tương thích SQL Core, nhưng có thể đọc khoảng dài nếu dữ liệu còn giữ và tài nguyên đủ:

```sql
-- SQL InfluxDB 3 Enterprise: thống kê theo ngày của từng site.
SELECT
  DATE_BIN(
    INTERVAL '1 day',
    time,
    '2026-01-01T00:00:00Z'::TIMESTAMP
  ) AS day_utc,
  site,
  AVG(temperature_c) AS avg_temperature_c,
  MAX(temperature_c) AS max_temperature_c
FROM device_metrics
WHERE time >= '2026-01-01T00:00:00Z'
  AND time <  '2026-11-01T00:00:00Z'
GROUP BY 1, site
ORDER BY 1, site;
```

SQL này là **mẫu truy vấn**, không phải bảo đảm hoàn thành tốt trên mọi cluster hoặc chính sách retention. Về semantics, `AVG` tính trung bình các mẫu ghi lại, không tự động là trung bình có trọng số theo thời gian nếu nhịp gửi không đều. Với các cảm biến mất mạng, nên xem xét cách nội suy, thời lượng có mặt của mẫu và tiêu chí missing data.

### 7.1. Mức giữ dữ liệu giữa Core và Enterprise

| Hành vi | 3 Core | 3 Enterprise |
|---|---|---|
| Retention mặc định | `none`: không hết hạn dữ liệu | `none`: không hết hạn dữ liệu |
| Đặt retention lúc tạo database | Có | Có |
| Sửa trực tiếp retention database đã tạo | **Không**; phải tạo database mới và di chuyển dữ liệu | Có, theo API/CLI và quyền |
| Retention riêng mỗi table | Không phải tính năng Core tương đương Enterprise | Có; table-level có thể override database |
| Point vượt retention có xuất hiện trong query? | Không, bị lọc tại query time | Không, bị lọc tại query time |
| File đã hết hạn xóa vật lý ngay? | Không nhất thiết; dịch vụ dọn/compaction xử lý sau | Không nhất thiết; dọn/compaction có thể xử lý sau |

**Bẫy khi di chuyển:** Trong InfluxDB 3, dùng `none` cho retention vô hạn. Giá trị `0d`/`0h` làm dữ liệu bị xem là hết hạn ngay tại query time; không chuyển nguyên văn quy ước “0 = infinite” từ một số cấu hình 1.x/2.x sang 3.x. Retention là giới hạn theo tuổi timestamp, **không** phải khống chế số file mà một query đọc.

## 8. Các gói Cloud: cùng InfluxDB nhưng quota có thể khác hẳn OSS

Đối với Cloud, cần hỏi trước: “Tài khoản đang chạy **Cloud (TSM)**, **Cloud Serverless (engine 3)**, **Cloud Dedicated**, **InfluxDB 3 Cloud** hay một biến thể quản lý khác?”. Trong giao diện hoặc thông tin phiên bản tổ chức có thể xác định engine. Không thể dựa vào tên miền hoặc câu nói “mình dùng InfluxDB Cloud” để áp một bảng quota duy nhất.

### 8.1. Ví dụ hạn mức Cloud (TSM)

Theo [Cloud (TSM) limits](https://docs.influxdata.com/influxdb/cloud/account-management/limits/), mỗi organization chịu quota theo plan (ví dụ data-in/5 phút, read payload/5 phút, cardinality, bucket/task/check); giới hạn query processing toàn cục được tài liệu liệt kê là **90 giây**. Tài khoản Free và Usage-Based có số liệu khác nhau, và quota có thể cập nhật theo gói/hợp đồng. Server trả `429` khi vượt hạn mức tốc độ; nên dùng `Retry-After` hoặc backoff có giới hạn.

**Không áp những giá trị Cloud TSM này vào OSS 2.x:** OSS không phải dịch vụ được chia tài nguyên theo plan, nhưng lại bị giới hạn bởi máy chạy thực tế.

### 8.2. Ví dụ hạn mức Cloud Serverless (engine 3)

Theo [Cloud Serverless limits](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/limits/), tài liệu hiện hành ghi:

- Tối đa **500 table/bucket** và **200 column/table** tại lớp lưu trữ (time, tags, fields đều là column).
- **Query processing time: 90 giây** (giới hạn toàn cục được công bố trong tài liệu).
- Quota đọc/ghi tính theo các cửa sổ thời gian; ví dụ Free có mức **1.000 Parquet file/query, 500 partition/query**, Usage-Based có mức **10.000 file/query, 2.000 partition/query**. Các mức đó thuộc *Cloud Serverless plan* được nêu, **không** phải giới hạn 432 file của Core.
- API có thể trả `ResourceExhausted` khi query vượt số file/partition, hoặc `429` khi vượt quota tốc độ; cách khắc phục khác nhau.
- Cloud Serverless dùng endpoint ghi tương thích v1/v2; **không cung cấp native `/api/v3/write_lp`** như InfluxDB 3 Core/Enterprise. Không giả định plugin Telegraf `influxdb_v3` có thể dùng ngay với Serverless.

Số bảng/cột là **giới hạn schema**, không phải series cardinality. Dùng một table riêng cho từng cảm biến sẽ sớm đụng số table; tốt hơn là table theo loại phép đo với tag `sensor_id` phù hợp. Nhưng dùng quá nhiều field động trong cùng một table có thể chạm giới hạn cột. Lựa chọn schema cần theo cả bộ dữ liệu và edition.

## 9. Query đúng ngôn ngữ: một ý định, ba cách viết

Giả sử database hoặc bucket đã có dữ liệu `device_metrics`, tag `site="plant_hn"`, field `temperature_c`. Mục tiêu: tính trung bình từng giờ của một site trong 24 giờ gần nhất.

### 9.1. InfluxDB 1.x — InfluxQL

```sql
SELECT MEAN("temperature_c") AS "avg_c"
FROM "device_metrics"
WHERE "site" = 'plant_hn'
  AND time >= now() - 24h
GROUP BY time(1h) fill(none)
```

Khi cần lịch sử dài, retention policy và điều kiện thời gian xác định phần còn đọc được; tối ưu shard, index, CQ/downsampling nếu có. Đừng dùng SQL `DATE_BIN` trên InfluxDB 1.x.

### 9.2. InfluxDB 2.x — Flux

```flux
from(bucket: "factory_metrics")
  |> range(start: -24h)
  |> filter(fn: (r) =>
    r._measurement == "device_metrics" and
    r._field == "temperature_c" and
    r.site == "plant_hn"
  )
  |> aggregateWindow(every: 1h, fn: mean, createEmpty: false)
  |> yield(name: "avg_c")
```

Đây là Flux dùng trên 2.x, không chạy trên 3 Core/Enterprise. Flux hiện ở **maintenance mode**; hệ thống 2.x đang vận hành có thể tiếp tục dùng nhưng khi chuyển sang 3.x cần viết lại query/task bằng SQL, InfluxQL hoặc pipeline ngoài.

### 9.3. InfluxDB 3 Core/Enterprise — SQL

```sql
SELECT
  DATE_BIN(
    INTERVAL '1 hour',
    time,
    '2026-01-01T00:00:00Z'::TIMESTAMP
  ) AS window_utc,
  AVG(temperature_c) AS avg_c
FROM device_metrics
WHERE site = 'plant_hn'
  AND time >= NOW() - INTERVAL '24 hours'
GROUP BY 1
ORDER BY 1;
```

`DATE_BIN` gom các mốc theo giờ; tham số origin dùng để canh ranh giới cửa sổ. SQL trên InfluxDB 3 dựa trên DataFusion; có SQL/JOIN/window function nhưng vẫn cần thời gian lọc, kiểm soát table và đo tài nguyên. 3.x cũng hỗ trợ InfluxQL qua API phù hợp; **không** suy ra InfluxQL có mọi chức năng SQL và không cho rằng Flux được hỗ trợ do endpoint ghi v2 tương thích.

### 9.4. Đọc lịch sử bằng CLI 3 Core

```bash
# Ví dụ lệnh truy vấn 24h gần nhất; token/host/port cần cấu hình riêng.
influxdb3 query --database factory --language sql   "SELECT time, site, temperature_c FROM device_metrics WHERE time >= NOW() - INTERVAL '24 hours' LIMIT 100"
```

Đây là cú pháp của CLI `influxdb3`, **khác** CLI `influx` và server `influxd` của 2.x. Lệnh có `LIMIT 100` chỉ giới hạn kết quả trả về, không thay thế việc lọc thời gian, không giải quyết giới hạn file 3 Core. Tùy hệ điều hành, cách xuống dòng trong shell khác nhau; ghép lệnh thành một dòng nếu dùng PowerShell.

## 10. Thu thập bằng Telegraf cũng cần đúng thế hệ API

Dùng cùng một `inputs.cpu`, output plugin được chọn theo **đích ghi**:

| Đích | Plugin Telegraf thường dùng | API và lưu ý |
|---|---|---|
| 1.x | `[[outputs.influxdb]]` | Ghi theo API v1, database/RP |
| 2.x OSS/TSM | `[[outputs.influxdb_v2]]` | Ghi theo API v2, token, organization, bucket |
| 3 Core/Enterprise native | `[[outputs.influxdb_v3]]` | API `/api/v3/write_lp`, yêu cầu Telegraf **1.38+** |
| 3 Core/Enterprise compatibility | `[[outputs.influxdb_v2]]` hoặc v1 | Có thể dùng khi migration, nhưng cấu hình ánh xạ database khác 2.x |
| Cloud Serverless | Plugin tương thích v1/v2 | Không dùng native v3 API nếu sản phẩm không cung cấp |

Ví dụ tối thiểu **chỉ dành cho 3 Core/Enterprise native** đã có database `factory`:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  database = "factory"
  token = "${INFLUX_TOKEN}"
```

- Đặt token vào biến môi trường/secrets manager; ở production dùng TLS và token đúng quyền.
- Bật buffer/retry/giới hạn batch thích hợp; kiểm tra backlog và point bị drop khi mất mạng.
- Khi thu thập 10.000 thiết bị, tốc độ ghi thô quyết định storage, nhưng **không quyết định độc lập** độ nhanh của query lịch sử. Cần kiểm tra write workload và read workload đồng thời.
- Với Prometheus metric qua Telegraf vào 3 Core, tài liệu khuyến nghị `metric_version = 1` cho `inputs.prometheus` để tránh một table quá rộng/sparse ở chế độ metric version 2; đây là lưu ý riêng cho đường ghi và schema của 3.x.

Tham khảo: [Configure Telegraf for InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/).

## 11. Tài nguyên nào thực sự quyết định độ trễ?

Một query thời gian tiêu biểu phải tìm table/measurement, lọc thời gian/tag, chọn file/shard, đọc cột/field, gộp theo series/time window và truyền kết quả. Các thành phần có thể là nút nghẽn khác nhau theo engine.

| Đại lượng | Ảnh hưởng | Cách kiểm chứng |
|---|---|---|
| **Độ rộng thời gian** | Nhiều shard (1/2) hoặc Parquet file (3) phải đọc | Chạy cùng query với `1h`, `24h`, `7d` và so sánh |
| **Cardinality** | 1/2 TSM chịu chi phí index series lớn; 3 tối ưu khác nhưng nhiều group/tag vẫn tốn chi phí | Đếm series/tag values, group thực tế, CPU/RAM |
| **Số field/cột và schema** | Scan cột không cần thiết, bảng quá rộng, giới hạn số cột ở một số Cloud plan | So sánh SELECT field cụ thể và `SELECT *` |
| **CPU và execution threads** | Tính `GROUP BY`, sorting, JOIN/window, giải nén | p50/p95/p99 latency khi thay concurrency |
| **RAM, cache, WAL** | Query out-of-memory, cache evict, áp lực ghi và compaction | RSS/heap/query memory, cache hit, log OOM |
| **Disk IOPS và object-storage GET** | Tăng latency cho lịch sử lạnh, nhiều file nhỏ | Số request/bytes đọc, network, độ trễ từng tầng |
| **Kích thước phản hồi và client** | Server tính xong vẫn có thể timeout truyền hàng triệu dòng | Số row và payload, network/client timeout |
| **Backfill/out-of-order** | Tạo thêm file/shard, tăng compaction, thay đổi query file count | Đo độ trễ event time vs arrival time, số file theo time range |
| **Số dashboard và alert query đồng thời** | Query tốt khi chạy một mình nhưng chậm khi tất cả refresh | Benchmark burst/concurrency và SLO thực tế |

### 11.1. Quy trình benchmark có thể tái lập

Chọn ba lớp query đại diện:

- **Hot:** last value mỗi sensor, 15 phút gần nhất, p95 latency dashboard dưới mục tiêu của hệ thống.
- **Warm:** aggregate 1 ngày/7 ngày theo site, nhiều nhóm và nhiều người dùng cùng xem.
- **Cold:** một ngày ở 90 ngày trước, sau đó một tháng lịch sử; đo cache lạnh/nóng, file/shard và số row.

Dùng cùng dữ liệu/schema/config cho ba thử nghiệm. Ghi: phiên bản đầy đủ, edition, thông số CPU/RAM/storage, batch ingest, cardinality, retention, số series sau filter, client timeout, concurrency và kết quả p50/p95/p99. So sánh số liệu **từ máy thật** trước khi chọn “cần thêm RAM”, “nâng query-file-limit” hay “đổi lên Enterprise”.

Ví dụ nếu 1.000 dashboard refresh mỗi 10 giây thì trung bình có thể có **100 lượt truy vấn/giây** nếu mỗi dashboard phát một query; dashboard thực tế có thể phát nhiều query nên áp lực lớn hơn. Đây chỉ là phép tính tải, chưa có caching, phân bố người dùng hay staggering. Việc định giới hạn `query-concurrency` và refresh cần bám phân bố tải đo được.

## 12. Lưu giữ, downsampling, cảnh báo và lịch sử dài

Đối với dữ liệu metrics/cảm biến, áp dụng mô hình phân tầng theo nhu cầu đọc, ví dụ:

| Tầng | Dữ liệu | Mục tiêu | Chiến lược |
|---|---|---|---|
| **Thô (hot)** | Mẫu mỗi 10 giây, 7–14 ngày | Điều tra sự cố, biểu đồ gần | Bucket/database ngắn hạn, query window hẹp |
| **Tổng hợp (warm)** | min/max/avg/count mỗi 5 phút, 90–180 ngày | Báo cáo vận hành và so sánh thiết bị | CQ 1.x; Flux task 2.x; pipeline/Processing Engine hoặc job ngoài phù hợp 3.x |
| **Lịch sử (cold)** | min/max/avg/count theo giờ/ngày, 1–5 năm | Tuân thủ, mùa vụ, capacity planning | Kho lịch sử/warehouse hoặc triển khai 3 Enterprise có tài nguyên phù hợp |

Bảng là **ví dụ thiết kế**, không phải hạn mức mặc định của InfluxDB. Trên Core 3, việc retention database `none` không biến query toàn 5 năm thành một câu lệnh an toàn; công việc aggregate có thể cần xử lý theo cửa sổ hoặc hệ thống khác. Nếu aggregate cần tính lại do dữ liệu đến muộn, phải xác định thời gian watermark, lịch chạy lại và idempotency để tránh kết quả sai.

### 12.1. Cảnh báo thời gian thực khác với truy vấn phân tích lịch sử

Một cảnh báo “CPU > 90% trong 5 phút” thường chỉ cần thời gian gần; không cần quét 180 ngày. Cảnh báo “thiết bị không gửi dữ liệu trong 2 phút” cần phân biệt **không có point**, collector bị lỗi và thiết bị đã tắt theo lịch. Dữ liệu thô vượt retention hoặc bị mất không thể được phục hồi qua downsampling.

- **1.x:** có thể phối hợp InfluxDB, CQ và Kapacitor hoặc hệ thống rule bên ngoài.
- **2.x:** task/notification/checks theo bản triển khai; giới hạn task/rule theo plan nếu dùng Cloud TSM.
- **3.x:** dùng Processing Engine/trigger nếu sản phẩm hỗ trợ, hoặc Grafana/rule engine khác; **Cloud Serverless không có cùng Processing Engine như Enterprise**.
- **Mọi bản:** cần cảnh báo về chính bộ lưu trữ/collector: ingest lag, disk/RAM, quota, lỗi ghi, fail query, job downsampling trễ, token hết quyền.

Tránh dùng query quá dài làm health check hay alert mỗi 10 giây: nó gây tải, dễ timeout và che khuất sự cố thực. Alert nên lọc một khoảng ngắn với ngữ nghĩa rõ cho `no data`, cooldown, routing và runbook.

## 13. Bảng xử lý sự cố: biểu hiện → khả năng nguyên nhân

| Biểu hiện | Khả năng gây ra | Cách kiểm tra và hướng sửa |
|---|---|---|
| 3 Core đọc 30 ngày bị báo quá nhiều file | Vượt `query-file-limit`; thời gian query rộng/file tạo nhiều | Thử 6–24 giờ, đếm file, chỉ chọn bảng/tag cần; xem nhu cầu Enterprise |
| 3 Core query một ngày rất cũ trả rỗng | Retention đã hết; dữ liệu chưa ingest; sai timestamp/timezone/table | Kiểm tra retention, write logs, mốc UTC, định nghĩa field/tag; tăng file limit không giải quyết |
| 3 Core đọc 24h vẫn thất bại do file limit | Nhiều file trên cùng khoảng, backfill/late writes | Thu hẹp window, theo dõi quá trình ghi và compaction, tránh tăng limit vô tội vạ |
| 1/2 TSM liên tục OOM | Cardinality cao, query group nhiều series, time range rộng | Kiểm tra tag thiết kế, series cardinality, số shard; sửa schema và query |
| 2 OSS Flux query chậm/queue dài | `range` quá rộng, `map`/`join` tốn RAM, nhiều dashboard chạy cùng lúc | Lọc sớm, pre-aggregate, giới hạn concurrency, phân bổ ngân sách RAM |
| Cloud trả `429` | Vượt quota tốc độ query/write của plan | Đọc `Retry-After`, backoff, giảm batch/query rate, xem quota chính thức |
| Cloud Serverless trả `ResourceExhausted` | Query vượt file/partition limit | Chia thời gian, giảm dữ liệu scan, thay đổi query hoặc gói |
| Truy vấn qua client timeout nhưng server vẫn khỏe | Query quá nặng hoặc timeout ở client/proxy | So sánh server log với client timeout, đo bytes trả về, cải thiện query |
| Query Flux trên InfluxDB 3 không chạy | Flux không được 3.x hỗ trợ | Đổi sang SQL hoặc InfluxQL; viết lại task |
| Telegraf ghi v3 không thành công | Plugin/endpoint/token sai bản, Telegraf cũ, mismatch database | Xác minh phiên bản Telegraf, `influxdb_v3` ≥1.38, API v3; hoặc dùng compatibility đúng cấu hình |

Không khắc phục mọi lỗi bằng tăng timeout hay RAM. Cần phân biệt lỗi **semantics/schema**, **retention**, **file count**, **quota** và **hardware** trước khi thay cấu hình.

## 14. Các kịch bản quyết định

**Kịch bản A — 6 tháng telemetry, chỉ cần dashboard 24 giờ gần nhất.**  
Một node 3 Core có thể là lựa chọn hợp lý nếu ingest, cardinality, HA và lưu trữ đáp ứng nhu cầu; retention có thể dài hơn độ rộng query. Cần benchmark 24 giờ thật và xác nhận số file không vượt ngưỡng mặc định, không suy từ 72 giờ lý tưởng.

**Kịch bản B — cần phân tích trực tiếp 12 tháng dữ liệu thô mỗi ngày.**  
Tránh mặc định Core có thể trả một query 12 tháng; cân nhắc Enterprise có compaction/index lịch sử, warehouse hoặc pipeline aggregate. Định nghĩa rõ phép tổng hợp trước khi chỉ giữ dữ liệu downsampled.

**Kịch bản C — nhà máy đã dùng 2.x OSS với hàng trăm Flux tasks.**  
Migration lên 3.x không chỉ đổi image: Flux không chạy, task phải chuyển thành job/trigger phù hợp, retention khác, query grammar khác, cần chuyển data và kiểm chứng đầu ra. Nếu những tính năng đó đang đáp ứng SLA, có thể tiếp tục 2.x và lập kế hoạch migration dựa trên lợi ích cụ thể.

**Kịch bản D — Cloud Serverless Free báo lỗi giới hạn cột.**  
Đây là **schema/service limit** (ví dụ 200 cột/table), không phải lỗi 72h hoặc series cardinality của TSM. Kiểm tra cách biến các metric Prometheus thành table/field; tránh tách table vô tội vạ vì còn giới hạn số table/bucket.

**Kịch bản E — theo dõi SLO ứng dụng bằng cảnh báo mỗi phút.**  
Dù hệ thống lưu raw metrics một năm, alert chỉ nên query cửa sổ gần có độ trễ xử lý được kiểm soát; dự kiến kênh dự phòng nếu InfluxDB/collector gặp sự cố. Hệ thống trực ca, chống báo động lặp và runbook là trách nhiệm của lớp monitoring, không đơn thuần của database.

## 15. Checklist trước khi đưa một bản InfluxDB vào production

1. **Xác định phiên bản chính xác:** 1.x, 2.x, 3 Core/Enterprise; OSS vs Cloud TSM/Serverless/Dedicated; kiểm tra engine và các option thực tế. Ghi lại version, edition, plan, storage engine và region.
2. **Chụp mô tả dữ liệu:** measurements/tables, tags, fields, timestamp precision, cardinality, tần suất ghi, dữ liệu trễ, nguồn Telegraf và độ rộng bảng.
3. **Định nghĩa query mẫu:** gần 15 phút, 24 giờ, tuần, tháng, một ngày cách đây 90 ngày; query có hay không JOIN/series grouping; đặt SLA latency và concurrency.
4. **Đọc retention và query limit:** RP/shard 1.x, bucket 2.x, retention database/table 3.x; `--query-file-limit` Core, quota Cloud và timeout riêng của mỗi client.
5. **Benchmark thực tế:** cold/hot cache, burst 5× ingest, dashboard đồng thời, số file hoặc shard, RAM/IOPS và lỗi OOM/timeout/429.
6. **Chốt kiến trúc giữ lịch sử:** chọn chính sách raw/aggregate và backfill; định nghĩa phép tính có thể gộp đúng từ các cửa sổ.
7. **Kiểm tra vận hành:** token/TLS, backup/restore, HA, replica lag, alert, Telegraf retry, monitoring chính instance và plan nâng cấp.
8. **Kiểm thử migration:** chạy truy vấn cùng khoảng thời gian trên hệ nguồn và đích, so sánh count/min/max/avg theo keys, xác minh chênh lệch do precision/timestamp/retention và viết lại task Flux nếu chuyển sang 3.x.

### Câu hỏi tự kiểm tra

1. **Retention của 3 Core đặt `none` thì query 365 ngày chắc chắn chạy?** Không. Retention và số file được đọc bởi một query là hai giới hạn khác nhau.
2. **InfluxDB 3 Core chỉ đọc được dữ liệu tạo trong 72 giờ vừa qua?** Không. Một cửa sổ ngắn nằm ở quá khứ vẫn có thể đọc nếu chưa hết retention; quy tắc 72 giờ nói về độ rộng query ước tính ở cấu hình file mặc định.
3. **Tăng `--query-file-limit` gấp đôi thì query chạy nhanh gấp đôi?** Không. Scan nhiều file thường tốn thêm bộ nhớ và I/O, thậm chí OOM.
4. **InfluxDB 2.x có bị giới hạn cứng 72 giờ như Core 3?** Không. Vấn đề chính của nó là retention, shard/index, query controller, tài nguyên và hạn mức Cloud nếu là dịch vụ managed.
5. **3 Enterprise hỗ trợ lịch sử dài có nghĩa không cần time predicate?** Không. Truy vấn thiếu ràng buộc thời gian vẫn gây scan lớn và tốn tài nguyên.
6. **Cloud Serverless dùng engine 3 nên Telegraf `outputs.influxdb_v3` chắc chắn tương thích?** Không. Cloud Serverless sử dụng API ghi tương thích v1/v2, khác native v3 API của Core/Enterprise.
7. **Muốn tính trung bình chung từ nhiều cửa sổ có số điểm khác nhau, lấy AVG của các AVG?** Không. Cần `SUM(sum) / SUM(count)` hoặc định nghĩa trọng số thích hợp.
8. **Có thể giữ Flux tasks khi nâng 2.x lên 3.x?** Không. Phải thay thế logic bằng SQL/InfluxQL kết hợp scheduler/Processing Engine hoặc hệ thống bên ngoài.

## 16. Tài liệu chính thức để kiểm tra theo phiên bản

Tất cả URL trong phần này là tài liệu công khai của InfluxData; người triển khai phải chọn đúng bản/plan đang chạy và kiểm tra lại khi nâng cấp:

- [Which InfluxDB 3 should I use? — phân biệt Core, Enterprise, Cloud Serverless, Cloud](https://docs.influxdata.com/influxdb3/which-influxdb-3/).
- [InfluxDB 1 OSS — Hardware sizing guidelines](https://docs.influxdata.com/influxdb/v1/guides/hardware_sizing/).
- [InfluxDB 1 OSS — Configuration: query management](https://docs.influxdata.com/influxdb/v1/administration/config/).
- [InfluxDB 2 OSS — Configuration options: query concurrency/memory](https://docs.influxdata.com/influxdb/v2/reference/config-options/).
- [InfluxDB 2 OSS — Data retention / shard group](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/).
- [InfluxDB Cloud (TSM) — Limits and quotas](https://docs.influxdata.com/influxdb/cloud/account-management/limits/).
- [InfluxDB 3 Core — Query data and khoảng ~72 giờ](https://docs.influxdata.com/influxdb3/core/get-started/query/).
- [InfluxDB 3 Core — Configuration options: query-file-limit, gen1-duration](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
- [InfluxDB 3 Core — SQL basic query với mốc thời gian tuyệt đối](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/).
- [InfluxDB 3 Core — Data retention và quy tắc `none`, `0d`](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/).
- [InfluxDB 3 Enterprise — Data retention và table-level retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/).
- [InfluxDB 3 Enterprise — Resource/configuration và storage engine](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/).
- [InfluxDB Cloud Serverless — Giới hạn bảng/cột, file/partition, quota](https://docs.influxdata.com/influxdb3/cloud-serverless/admin/billing/limits/).
- [InfluxDB 3 Core — Telegraf v3 native và v1/v2 compatibility](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/).
- [The future of Flux — Flux maintenance mode](https://docs.influxdata.com/flux/v0/future-of-flux/).

**Ghi nhớ:** chọn InfluxDB theo **workload + edition + giới hạn đo được**. Tuổi dữ liệu, độ rộng truy vấn, số file, bộ nhớ, quota Cloud và mức tính năng là những câu hỏi độc lập; chỉ khi trả lời riêng từng câu mới có thể thiết kế retention, query, thu thập và cảnh báo tin cậy.
