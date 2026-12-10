# Xây dựng đường cơ sở (baseline) cho tập dữ liệu

Một ngày hệ thống nhận 10.000 đơn hàng, ngày hôm sau chỉ nhận 7.400 đơn. Đó là lỗi pipeline, biến động kinh doanh thông thường, hay do ngày nghỉ? Câu trả lời không thể rút ra chỉ bằng việc kiểm tra kiểu dữ liệu và các trường `NULL`. Ta cần biết **tập dữ liệu thường có đặc điểm gì trong cùng điều kiện**, rồi so sánh kỳ hiện tại với mức tham chiếu đó.

Trong chương **Khảo sát dữ liệu** của mô-đun **DATA_QUALITY**, *đường cơ sở chất lượng dữ liệu* (*data quality baseline*) là tập hợp **chỉ số, phân bố, phạm vi so sánh và thời điểm tham chiếu được xác nhận**. Baseline giúp phát hiện thay đổi bất thường, hiệu chỉnh cảnh báo và kiểm tra tác động của một bản phát hành pipeline. Nó không tự chứng minh dữ liệu chính xác và không thay thế các quy tắc nghiệp vụ bắt buộc.

Bài học trình bày quy trình profiling, đặt chỉ số cho sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, tạo baseline có phiên bản bằng SQL, diễn giải biến động và dùng Java để đưa ra phản ứng phù hợp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **profile của một kỳ dữ liệu**, **baseline qua nhiều kỳ**, **ngưỡng chấp nhận** và **cảnh báo bất thường**.
2. Chọn mẫu dữ liệu và phân khúc so sánh phù hợp với nguồn, lịch nạp, mùa vụ và mục đích sử dụng.
3. Xây dựng tập chỉ số có công thức, mẫu số và thời gian đo rõ ràng bằng PostgreSQL.
4. Tạo baseline từ các kỳ lịch sử đã xác minh, tránh học theo dữ liệu có sự cố.
5. Kết hợp baseline với quy tắc cứng để quyết định `PASS`, `WARN` hoặc `BLOCK`.
6. Lưu dấu vết, theo dõi thay đổi và kiểm chứng baseline sau khi pipeline hoặc nghiệp vụ đổi.

## 2. Hiểu đúng các khái niệm

| Khái niệm | Bản chất | Ví dụ |
|---|---|---|
| **Data profile** | Ảnh chụp đặc điểm của một tập dữ liệu cụ thể | Batch hôm nay có 10.000 dòng, 0,12% dòng thiếu `customer_id`. |
| **Baseline** | Khoảng hoặc phân bố tham chiếu của các profile **có thể so sánh** | Các ngày thứ Hai bình thường có trung vị 10.075 đơn. |
| **Ngưỡng nghiệp vụ (hard rule)** | Điều kiện dữ liệu phải thỏa, có thể bất kể lịch sử | Không có khóa giao dịch trùng; sai tiền đối soát bằng 0. |
| **Ngưỡng phát hiện biến động** | Mức chênh lệch so với baseline cần điều tra | Số dòng giảm hơn 20% so với trung vị ngày tương đương. |
| **Data drift** | Đặc điểm/phân bố dữ liệu thay đổi | Tỷ lệ đơn từ API tăng từ 10% lên 45%. |
| **Schema drift** | Cấu trúc/hợp đồng dữ liệu thay đổi | Cột `amount_vnd` đổi kiểu hoặc bị bỏ. |

**Không dùng baseline để hợp thức hóa dữ liệu lỗi.** Nếu 5% đơn thường xuyên thiếu khóa bắt buộc, “5% là bình thường” chỉ mô tả hiện trạng; mục tiêu chất lượng vẫn có thể phải là **0% thiếu khóa**. Ngược lại, một thay đổi lớn so với baseline chưa chắc là lỗi: hệ thống mở thị trường mới hoặc có chiến dịch bán hàng có thể tạo tăng trưởng thật.

Baseline là **bằng chứng quan sát**, còn ngưỡng chấp nhận là **quyết định theo rủi ro và mục đích sử dụng**. Chúng cần được sử dụng cùng nhau.

## 3. Chọn đúng tập dữ liệu và phạm vi so sánh

### 3.1. Trước khi chạy profiling, lập hợp đồng quan sát

Với mỗi dataset, ghi rõ:

- **Đơn vị quan sát:** một dòng là đơn hàng, sự kiện thay đổi trạng thái hay một dòng chi tiết? Khóa duy nhất theo `order_id`, `event_id` hay tổ hợp trường nào?
- **Phạm vi của kỳ:** một `batch_id`, ngày kinh doanh, khoảng `event_time` hoặc khoảng `ingestion_time`? Có dữ liệu đến trễ, nạp bù (*backfill*) hay bản ghi CDC đa phiên bản không?
- **Nguồn và phiên bản:** hệ thống phát sinh, phiên bản schema, logic ETL/ELT, bảng tham chiếu, quy tắc chuẩn hóa.
- **Người dùng và tác vụ:** dashboard theo giờ, báo cáo doanh thu, phát hiện gian lận hay nghiên cứu khám phá?
- **Nhóm đối sánh:** nguồn, khu vực, sản phẩm, trạng thái, ngày trong tuần, mùa cao điểm, chế độ nạp realtime/batch.
- **Độ tin cậy và quyền truy cập:** dữ liệu nhạy cảm có cần che, tổng hợp hoặc hạn chế quyền trước khi lưu profile không?

Ví dụ, so tổng số đơn ngày Chủ nhật với trung vị ngày thứ Hai dễ tạo cảnh báo sai. So một đợt nhập lại dữ liệu lịch sử với batch realtime còn sai hơn, vì độ trễ có bản chất khác. Hãy chọn **cohort** (nhóm dữ liệu tương đồng) trước khi diễn giải các chỉ số.

### 3.2. Cần cả mức tổng thể lẫn mức phân khúc

Giả sử tỷ lệ thiếu mã khách hàng toàn hệ thống chỉ 0,2%, nhưng riêng nguồn đối tác A thiếu tới 12%. Chỉ nhìn số tổng thể sẽ bỏ sót vấn đề tại một nguồn nhỏ. Tối thiểu nên đo:

1. **Toàn bộ batch:** số dòng, số khóa duy nhất, tỷ lệ lỗi chung, thời gian hoàn tất.
2. **Theo nguồn hoặc phân khúc quan trọng:** tỷ lệ thiếu, lỗi miền giá trị, số dòng và độ trễ.
3. **Theo thời gian:** giờ, ngày trong tuần, kỳ chốt hoặc mùa vụ phù hợp với nhịp kinh doanh.

Phân khúc quá nhỏ lại tạo chỉ số nhiễu: một lỗi trong 5 dòng tương đương 20%. Cần lưu **cả tử số, mẫu số và số kỳ lịch sử**, đồng thời có quy tắc khi dữ liệu quá ít để hình thành baseline đáng tin.

## 4. Tình huống xuyên suốt: dữ liệu đơn hàng theo batch

Giả sử dữ liệu nguồn có schema:

```sql
-- PostgreSQL 15+. DDL minh họa, không chạy trên bảng đã có dữ liệu.
CREATE TABLE raw_orders (
    batch_id          TEXT NOT NULL,
    source_system     TEXT,
    order_id          TEXT,
    customer_id       TEXT,
    amount_vnd        NUMERIC(18,2),
    status            TEXT,
    order_ts          TIMESTAMPTZ,
    ingested_at       TIMESTAMPTZ
);
```

Các giả định của ví dụ:

- `batch_id` định danh một lần nhận **các đơn mới phát sinh trong ngày**; mỗi đơn hợp lệ xuất hiện **một lần trong mỗi cặp (`batch_id`, `source_system`)**. Nếu mã đơn được dùng chung trên nhiều nguồn, không kiểm tra duy nhất chỉ theo `order_id` trên toàn bộ batch.
- `source_system` phải có giá trị; `order_id` không được `NULL` hoặc rỗng sau khi bỏ khoảng trắng; `customer_id` có thể thiếu tùy luồng mua hàng.
- `amount_vnd` phải có giá trị và **không âm**; trạng thái thuộc `CREATED`, `PAID`, `CANCELLED`. Quy tắc hoàn tiền, khoản âm hoặc số 0 cần xác nhận lại trong hệ thống thực.
- `order_ts` là thời gian tạo đơn mới, `ingested_at` là thời gian pipeline nhận, cả hai dùng kiểu có múi giờ. Với luồng **đơn mới**, trễ tiếp nhận được đo bằng `ingested_at - order_ts`. Nếu nguồn gửi snapshot chứa cả **đơn lịch sử**, phải đo từ thời điểm cập nhật nguồn/heartbeat thích hợp, không lấy tuổi của đơn cũ làm độ trễ pipeline.
- Baseline số lượng chỉ so sánh **batch hoàn chỉnh của các ngày kinh doanh tương đồng**, không ghép batch chưa xong vào lịch sử.

Đây là **hợp đồng giả định phục vụ bài học**, không phải chuẩn nghiệp vụ chung. Nếu hệ thống dùng CDC hay cho phép một đơn qua nhiều phiên bản, phải đổi mức hạt và phép đếm trùng tương ứng.

Luồng hình thành baseline:

```text
raw_orders (batch hiện tại)
       │
       ├─► kiểm tra hard rule / hợp đồng nguồn ─► lỗi cần xử lý
       │
       └─► data profiling ─► profile của batch
                                      │
      các profile lịch sử đã xác minh ─┤
                    │                 ▼
             chuẩn hóa cohort      so sánh
                    │                 │
                    ▼                 ▼
             baseline có phiên bản  cảnh báo + giải thích
                                      │
                            xử lý / phê duyệt / giám sát
```

## 5. Thiết kế bộ chỉ số nền tảng

Một baseline tốt gồm **chỉ số vận hành của tập dữ liệu** (số dòng, schema, phân bố) và **chỉ số chất lượng theo quy tắc**.

| Nhóm | Chỉ số và cách hiểu | Lưu ý |
|---|---|---|
| Quy mô | Tổng dòng, số khóa khác nhau, số dòng/nguồn | Một giảm đột ngột có thể là lỗi mất dữ liệu hoặc biến động kinh doanh. |
| Đầy đủ | Số/tỷ lệ `order_id`, `customer_id`, `order_ts` thiếu | Phải định nghĩa `NULL`, rỗng, khoảng trắng, giá trị giả như `N/A`. |
| Hợp lệ | Số `amount_vnd < 0` hoặc ngoài tập `status` | Kiểm tra quy tắc nghiệp vụ, không chỉ kiểu dữ liệu. |
| Duy nhất | Số **dòng dư** theo (`source_system`, `order_id`) trong batch | Không coi khóa rỗng là khóa hợp lệ; đo lỗi khóa rỗng riêng. |
| Kịp thời | p50/p95/p99 trễ tiếp nhận, số dòng quá SLA | Bỏ các cặp thời gian hỏng khỏi phân vị nhưng phải báo lỗi timestamp riêng. |
| Nhất quán | Chênh số dòng/tiền giữa raw, staging và đích theo cùng mức hạt | Có lọc hợp lệ thì phải đối soát theo tập *được chấp nhận*, không so thô. |
| Chính xác | Sai lệch tiền so với sổ thanh toán/chứng từ có thẩm quyền | Không thể suy ra độ chính xác chỉ từ min/max hay tính hợp lệ. |
| Phân bố | p50/p95 số tiền, tỷ trọng trạng thái, nguồn, vùng, nhóm sản phẩm | So phân bố theo nhóm để phát hiện drift che khuất trong số tổng. |

Đối với mọi tỷ lệ, ghi công thức **tử số / mẫu số × 100%**, đơn vị phần trăm và quy định khi mẫu số bằng 0. Để so sánh các kỳ có kích thước khác nhau, cần lưu **cả số tuyệt đối lẫn tỷ lệ**. Khi độ chính xác không có nguồn tham chiếu, đánh dấu `NOT_MEASURED` thay vì coi là đạt.

### 5.1. Truy vấn profiling của một batch bằng PostgreSQL

Tham số `$1` là `batch_id` do ứng dụng truyền vào. Kết quả trả về **một profile cho mỗi `source_system`**:

```sql
WITH scoped AS (
    SELECT
        source_system,
        NULLIF(BTRIM(order_id), '') AS order_key,
        NULLIF(BTRIM(customer_id), '') AS customer_key,
        amount_vnd, status, order_ts, ingested_at
    FROM raw_orders
    WHERE batch_id = $1
)
SELECT
    source_system,
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE order_key IS NULL)
        AS missing_order_ids,
    COUNT(order_key) - COUNT(DISTINCT order_key)
        AS duplicate_order_excess,
    COUNT(*) FILTER (WHERE customer_key IS NULL)
        AS missing_customer_ids,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE customer_key IS NULL)
        / NULLIF(COUNT(*), 0), 3
    ) AS missing_customer_pct,
    COUNT(*) FILTER (
        WHERE amount_vnd IS NULL OR amount_vnd < 0
    ) AS invalid_amounts,
    COUNT(*) FILTER (
        WHERE status IS NULL
           OR status NOT IN ('CREATED', 'PAID', 'CANCELLED')
    ) AS invalid_statuses,
    COUNT(*) FILTER (
        WHERE order_ts IS NULL OR ingested_at IS NULL
    ) AS missing_timestamps,
    COUNT(*) FILTER (
        WHERE ingested_at < order_ts
    ) AS negative_latency,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY EXTRACT(
            EPOCH FROM (ingested_at - order_ts)
        ) / 60.0
    ) FILTER (
        WHERE order_ts IS NOT NULL
          AND ingested_at IS NOT NULL
          AND ingested_at >= order_ts
    ) AS p95_ingest_latency_minutes,
    MIN(amount_vnd) AS min_amount,
    MAX(amount_vnd) AS max_amount
FROM scoped
GROUP BY source_system
ORDER BY source_system NULLS FIRST;
```

**Cách đọc profile:**

- `duplicate_order_excess` đo số dòng dư theo khóa *trong từng nguồn*. Nếu cùng mã xuất hiện 3 lần, có 2 dòng dư. `NULL` và chuỗi rỗng đã được tách sang chỉ số `missing_order_ids`.
- Nhóm `source_system IS NULL` cũng sẽ xuất hiện nếu nguồn bị thiếu; đây là lỗi hợp đồng cần kiểm tra. Không lặng lẽ gộp nó vào nguồn khác.
- Những dòng có thời gian thiếu hoặc `ingested_at < order_ts` không tham gia phép tính p95. Nếu không có dòng có độ trễ hợp lệ, p95 là `NULL` và phải được đánh dấu **không đo được**, không coi là 0 phút.
- Query trả về **0 dòng** khi batch không có dữ liệu; phải kiểm tra sự tồn tại batch và tập nguồn dự kiến bằng manifest/lịch nạp riêng. Không diễn giải bảng kết quả rỗng là “không có lỗi”.
- `min_amount` và `max_amount` giúp phát hiện giá trị bất thường, nhưng không chứng minh số tiền chính xác. Có thể bổ sung p50/p95 số tiền trên tập hợp lệ khi cần phân tích phân bố.

Ví dụ kiểm tra có dữ liệu trong batch:

```sql
SELECT COUNT(*) AS batch_rows
FROM raw_orders
WHERE batch_id = $1;
```

Nếu lịch nạp quy định phải có dữ liệu nhưng `batch_rows = 0`, cổng chất lượng cần báo **NO_DATA**; nếu đã có manifest từ nguồn về số dòng kỳ vọng, nên đối soát số dòng thực nhận với manifest.

### 5.2. Profiling trạng thái và phân bố, không chỉ đếm lỗi

Giả sử tỷ lệ đơn hủy tăng đột ngột. Đây có thể là thay đổi thực tế hoặc lỗi ánh xạ trạng thái:

```sql
SELECT
    source_system,
    status,
    COUNT(*) AS rows_in_status,
    ROUND(
        100.0 * COUNT(*)
        / NULLIF(
            SUM(COUNT(*)) OVER (PARTITION BY source_system), 0
        ), 2
    ) AS pct_within_source
FROM raw_orders
WHERE batch_id = $1
GROUP BY source_system, status
ORDER BY source_system, rows_in_status DESC;
```

Nếu trạng thái lạ xuất hiện, cần đồng thời kiểm tra **validity**; nếu trạng thái vẫn hợp lệ nhưng tỷ trọng thay đổi lớn, xem đó là tín hiệu **drift** cần giải thích. Hai loại tín hiệu này không nên bị gộp vào một cột “lỗi”.

### 5.3. Muốn đo accuracy phải có tham chiếu

Đối với đơn `PAID`, có thể so số tiền với bảng sổ thanh toán đã hoàn tất, **nếu** hai bên cùng định nghĩa số tiền (bao gồm thuế, phí, chiết khấu) và cùng cửa sổ đối soát. Trước khi JOIN phải xác thực khóa duy nhất của cả hai bên:

```sql
-- Giả định payment_ledger(batch_id, source_system,
--                        order_id, settled_vnd)
SELECT
    s.source_system,
    s.order_id,
    s.amount_vnd AS source_amount,
    p.settled_vnd AS authoritative_amount
FROM raw_orders AS s
JOIN payment_ledger AS p
  ON p.batch_id = s.batch_id
 AND p.source_system = s.source_system
 AND p.order_id = s.order_id
WHERE s.batch_id = $1
  AND s.status = 'PAID'
  AND s.amount_vnd IS DISTINCT FROM p.settled_vnd;
```

Đây mới là kiểm tra sai **giá trị đã đối sánh**. Cần bổ sung kiểm tra thiếu ở hai phía bằng `LEFT JOIN`/`FULL JOIN` phù hợp hợp đồng, kiểm tra nhiều bút toán/hoàn tiền, và bảo đảm `payment_ledger` thực sự đáng tin. Khi chưa có nguồn tham chiếu, chỉ được báo “độ chính xác chưa được xác nhận”.

## 6. Thu thập lịch sử và tạo baseline có thể tái lập

### 6.1. Profile nào được đưa vào đường cơ sở?

Đề xuất chọn **8–12 tuần** lịch sử nếu có đủ dữ liệu, sau đó kiểm tra sự ổn định thay vì máy móc áp dụng cùng độ dài cho mọi hệ thống. Mỗi profile lịch sử nên có:

- `run_date` (ngày kinh doanh theo múi giờ thống nhất), `batch_id`, `source_system`, `run_mode` (ví dụ `NORMAL` hoặc `BACKFILL`);
- số dòng, số lượng và tỷ lệ lỗi, phân vị độ trễ, phân bố quan trọng;
- mã phiên bản schema, pipeline, hợp đồng dữ liệu và bộ quy tắc; tình trạng batch **hoàn chỉnh**;
- dấu hiệu sự cố đã được xác nhận, chiến dịch đặc biệt, thay đổi phạm vi dữ liệu và việc nạp bù;
- người xác minh, thời điểm ghi profile, phiên bản công thức đo và chính sách lưu trữ.

**Chỉ chọn kỳ được xác nhận đủ điều kiện so sánh**: batch hoàn chỉnh, không có lỗi nghiêm trọng chưa giải quyết, cùng mức hạt và cùng phiên bản quy tắc đo. Không tự động xóa mọi điểm ngoại lệ; nếu là biến động kinh doanh thật lặp lại theo mùa, hãy phân thành cohort riêng hoặc giữ có chú thích.

### 6.2. Ví dụ bảng profile lịch sử

Giả sử hệ thống đã lưu `dq_profile_daily` với các cột:

```text
run_date DATE
batch_id TEXT
source_system TEXT
run_mode TEXT
total_rows BIGINT
missing_customer_pct NUMERIC
duplicate_order_excess BIGINT
invalid_amounts BIGINT
p95_ingest_latency_minutes DOUBLE PRECISION
is_complete BOOLEAN
is_approved_for_baseline BOOLEAN
profile_rule_version TEXT
```

**Một dòng biểu diễn đúng một (`run_date`, `source_system`, `run_mode`)** cho phiên bản profile đang xét. Nếu có nhiều lần chạy lại cùng ngày, phải chọn **một phiên bản đã chốt**, không đưa mọi lần chạy lại vào baseline như các ngày độc lập.

Để tính đường cơ sở **theo nguồn và thứ trong tuần** cho batch bình thường, giả sử `$1` là ngày bắt đầu (gồm), `$2` là ngày kết thúc (không gồm), và chỉ dùng các profile đã được phê duyệt:

```sql
SELECT
    source_system,
    EXTRACT(ISODOW FROM run_date)::int AS weekday_iso,
    COUNT(*) AS observed_days,
    PERCENTILE_CONT(0.50) WITHIN GROUP (
        ORDER BY total_rows
    ) AS median_rows,
    PERCENTILE_CONT(0.05) WITHIN GROUP (
        ORDER BY total_rows
    ) AS p05_rows,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY total_rows
    ) AS p95_rows,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY missing_customer_pct
    ) AS p95_missing_customer_pct,
    COUNT(p95_ingest_latency_minutes)
        AS days_with_valid_latency,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY p95_ingest_latency_minutes
    ) AS p95_of_daily_p95_latency
FROM dq_profile_daily
WHERE run_date >= $1::date
  AND run_date <  $2::date
  AND run_mode = 'NORMAL'
  AND is_complete IS TRUE
  AND is_approved_for_baseline IS TRUE
  AND profile_rule_version = 'orders-profile-v1'
GROUP BY source_system, EXTRACT(ISODOW FROM run_date)
HAVING COUNT(*) >= 6
ORDER BY source_system, weekday_iso;
```

Giải thích các lựa chọn:

- `ISODOW` = 1 cho thứ Hai, …, 7 cho Chủ nhật. Chỉ so sánh với cùng thứ trong tuần; có thể phân theo giờ/kỳ chốt nếu nghiệp vụ cần.
- `median_rows` ít nhạy với một vài ngày cực trị hơn trung bình số học. `p05_rows` và `p95_rows` mô tả vùng phân bố quan sát, **không phải** giới hạn chất lượng bắt buộc.
- `p95_of_daily_p95_latency` là phân vị 95% của các **p95 độ trễ theo ngày**, khác p95 trên toàn bộ bản ghi gộp. Phải ghi rõ định nghĩa, tránh so hai phép đo khác nhau.
- `HAVING COUNT(*) >= 6` chỉ là **số kỳ tối thiểu cho minh họa**. Sáu ngày vẫn thường quá ít để suy luận ổn định về đuôi phân bố; cần tăng số quan sát hoặc đánh dấu baseline yếu khi ứng dụng thật.
- `COUNT(p95_ingest_latency_minutes)` giúp thấy số kỳ có dữ liệu latency; nếu chỉ có vài kỳ hợp lệ, không dùng phân vị này làm cổng chặn.

Các giá trị tính ra cần được **chốt thành một phiên bản baseline bất biến** với cửa sổ lịch sử, tập cohort, công thức, chính sách loại sự cố, ngày hiệu lực và người duyệt. Query động trên dữ liệu lịch sử luôn thay đổi sẽ khiến cùng một batch có kết luận khác nhau theo ngày chạy.

### 6.3. Ví dụ số liệu và cách diễn giải

Trong tám ngày **thứ Hai** tương đồng, số đơn của một nguồn lần lượt là:

```text
9.700  9.900  9.980  10.050  10.100  10.200  10.350  10.400
```

Trung vị = `(10.050 + 10.100) / 2 = 10.075`. Nếu thứ Hai hiện tại nhận 7.400 đơn, mức thay đổi tương đối là:

```text
delta_pct = 100 × (7.400 - 10.075) / 10.075
          ≈ -26,55%
```

Nếu quy tắc cảnh báo quy định **giảm trên 20% so với trung vị cùng thứ**, ngày hôm nay là ứng viên cần điều tra. Nhưng để khẳng định pipeline mất dữ liệu, phải kiểm tra manifest số dòng kỳ vọng, thay đổi lưu lượng thực, trạng thái batch và nhóm nguồn bị ảnh hưởng. Một đợt nghỉ lễ có thể làm giảm đơn thật.

Khi dữ liệu lệch nhiều, có thể dùng thêm **MAD** (*median absolute deviation*: trung vị của trị tuyệt đối chênh lệch so với trung vị) hoặc các phân vị lịch sử. Với nhóm nhỏ, nhiều giá trị giống nhau hoặc phân bố lệch, MAD có thể bằng 0; đừng chia cho MAD bằng 0 hay coi đó là độ chắc chắn tuyệt đối. Nên dùng ngưỡng tối thiểu theo quy mô, kiểm tra số mẫu và kiến thức nghiệp vụ.

## 7. So sánh batch hiện tại với baseline

Giả sử có bảng baseline đã chốt:

```text
dq_baseline_v1(
    baseline_version TEXT,
    source_system TEXT,
    weekday_iso INT,
    median_rows DOUBLE PRECISION,
    min_history_days INT
)
```

Ví dụ phát hiện bất thường về số lượng cho một ngày đã chốt (tham số `$1` = ngày hiện tại, `$2` = phiên bản baseline):

```sql
SELECT
    p.run_date,
    p.source_system,
    p.total_rows,
    b.median_rows,
    CASE
        WHEN b.baseline_version IS NULL
            THEN 'NO_BASELINE'
        WHEN b.min_history_days < 6 OR b.median_rows <= 0
            THEN 'INSUFFICIENT_BASELINE'
        WHEN p.is_complete IS NOT TRUE
            THEN 'INCOMPLETE_BATCH'
        WHEN p.total_rows < b.median_rows * 0.80
            THEN 'VOLUME_DROP_ALERT'
        ELSE 'WITHIN_VOLUME_BAND'
    END AS volume_check
FROM dq_profile_daily AS p
LEFT JOIN dq_baseline_v1 AS b
  ON b.baseline_version = $2
 AND b.source_system = p.source_system
 AND b.weekday_iso = EXTRACT(ISODOW FROM p.run_date)::int
WHERE p.run_date = $1::date
  AND p.run_mode = 'NORMAL';
```

`VOLUME_DROP_ALERT` mới là **tín hiệu điều tra**. Quyết định `BLOCK` hay `WARN` phải dựa trên hậu quả với người sử dụng và bằng chứng khác. Ví dụ: nếu số đơn được nguồn xác nhận trong manifest là 10.000 nhưng chỉ nhận 7.400 và báo cáo cần đầy đủ, phải chặn phát hành. Nếu nguồn xác nhận thực tế chỉ có 7.400, cần cập nhật giải thích chứ không gắn nhãn lỗi mất bản ghi.

**Lưu ý:** `min_history_days` trong ví dụ là số kỳ lịch sử đã chốt cho cohort, không phải điều kiện đầy đủ về độ tin cậy thống kê. Một thiết kế chạy thật nên lưu số mẫu thực, độ phân tán, cờ dữ liệu thiếu, lịch chiến dịch và mức cảnh báo riêng theo nguồn.

### 7.1. Phối hợp hard rule và baseline như thế nào?

| Kiểm tra | Loại | Kết quả ví dụ | Hành động |
|---|---|---|---|
| Khóa đơn trùng = 0 | Hard rule | 2 dòng dư | **BLOCK** dữ liệu dùng tính tiền/đếm đơn |
| Số tiền âm = 0 | Hard rule của ví dụ | 0 dòng | Đạt quy tắc này |
| Số dòng giảm quá 20% so với trung vị cùng cohort | Baseline anomaly | Giảm 26,55% | **WARN/điều tra**, có thể nâng lên BLOCK khi xác nhận thiếu dữ liệu |
| Tỷ lệ thiếu mã khách tăng từ 0,05% lên 0,30% | Drift chất lượng | 0,30% | Cảnh báo và phân tích theo nguồn; gate theo ngưỡng của consumer |
| p95 ingestion từ 5 lên 18 phút | Drift + SLA | 18 phút | Nếu SLA là 10 phút, xử lý như vi phạm SLA theo chính sách |

Không cộng các chỉ số thành một “điểm chất lượng” duy nhất để cho phép lỗi nghiêm trọng bị bù bởi các chỉ số tốt. Một baseline tốt cũng phải lưu các **vùng không đo được** và mức tin cậy, không chỉ các con số trung bình.

## 8. Ví dụ Java: diễn giải profile và tạo cảnh báo

Đoạn Java 17+ sau minh họa một lớp đánh giá đơn giản. Một lỗi khóa bắt buộc làm `BLOCK`; giảm số lượng so baseline chỉ làm `WARN`. Trường hợp thiếu baseline phải được nêu rõ để điều tra, thay vì mặc nhiên coi là đạt.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

public final class BaselineGate {
    public enum Decision { PASS, WARN, BLOCK }

    public record Profile(
        long totalRows,
        long missingOrderIds,
        long duplicateOrderExcess
    ) {}

    public record Baseline(
        BigDecimal medianRows,
        int historyDays
    ) {}

    public record Result(Decision decision, List<String> reasons) {}

    public static Result evaluate(Profile current, Baseline baseline) {
        List<String> blocks = new ArrayList<>();
        List<String> warnings = new ArrayList<>();

        if (current.totalRows() == 0)
            blocks.add("EMPTY_EXPECTED_BATCH");
        if (current.missingOrderIds() > 0)
            blocks.add("MISSING_ORDER_ID");
        if (current.duplicateOrderExcess() > 0)
            blocks.add("DUPLICATE_ORDER_ID");

        if (baseline == null || baseline.historyDays() < 6
                || baseline.medianRows() == null
                || baseline.medianRows().signum() <= 0) {
            warnings.add("BASELINE_NOT_READY");
        } else {
            BigDecimal minimumExpected = baseline.medianRows()
                .multiply(new BigDecimal("0.80"));
            if (BigDecimal.valueOf(current.totalRows())
                    .compareTo(minimumExpected) < 0) {
                warnings.add("VOLUME_DROP_VS_BASELINE");
            }
        }

        if (!blocks.isEmpty())
            return new Result(Decision.BLOCK, List.copyOf(blocks));
        if (!warnings.isEmpty())
            return new Result(Decision.WARN, List.copyOf(warnings));
        return new Result(Decision.PASS, List.of());
    }
}
```

Đây là **minh họa logic**, không phải bộ gate đầy đủ: `EMPTY_EXPECTED_BATCH` chỉ hợp lý khi hợp đồng quy định batch phải có dữ liệu; hệ thống thật phải kiểm tra **trạng thái hoàn tất, nguồn dự kiến, mức độ chính xác, SLA, ngưỡng theo mục đích và các metric không đo được**. Baseline cũng phải được chọn đúng nguồn, ngày, chế độ nạp và phiên bản trước khi gọi hàm.

## 9. Chọn ngưỡng và vận hành giám sát

Một baseline chỉ có ích nếu biến thành thao tác có thể kiểm chứng:

1. **Bắt đầu từ quy tắc bất biến:** khóa, schema, công thức tiền, số dòng đầu vào/đầu ra sau lọc, trạng thái bắt buộc và SLA. Các ngưỡng này gắn với rủi ro và chủ dữ liệu phê duyệt.
2. **Thiết lập tín hiệu thay đổi:** chênh lệch số dòng, tỷ lệ thiếu, các phân vị, tỷ trọng `status`/`source_system`; so các cohort tương đồng.
3. **Chạy quan sát trước khi chặn:** dùng lịch sử để kiểm tra số cảnh báo, các ngày đặc biệt và tỷ lệ cảnh báo sai. Nâng thành gate khi hiểu hậu quả và đủ bằng chứng.
4. **Lập đường xử lý:** mỗi cảnh báo cần `dataset`, `batch_id`, `rule_id`, metric hiện tại, baseline version, chênh lệch, nguồn và người trực.
5. **Lưu kết quả xác minh:** sự cố nguồn, lỗi biến đổi, thay đổi sản phẩm có chủ đích hay biến động thật; ghi lại quyết định và biện pháp khắc phục.
6. **Đánh giá lại định kỳ:** đổi ngưỡng khi nghiệp vụ hay hệ thống đổi có phê duyệt, ghi hiệu lực và có khả năng so sánh phiên bản cũ/mới.

### 9.1. Khi nào phải xây lại baseline?

Các tín hiệu điển hình gồm thay schema hoặc logic chuẩn hóa, thay đổi quy tắc lọc, bổ sung nguồn, chiến dịch kinh doanh kéo dài, đổi SLA, chuyển từ batch sang streaming, thay định nghĩa `order_id` hoặc thay cách tính một KPI. Khi đó:

- Đánh dấu thời điểm thay đổi và **không trộn số liệu trước/sau khi định nghĩa thay đổi** như thể là một phân bố đồng nhất.
- Nếu thay đổi được xác nhận là hợp lệ, tạo **baseline version mới** trên khoảng lịch sử phù hợp; cân nhắc chạy song song và so kết quả trước khi áp dụng.
- Không tự động “học lại” hằng ngày từ batch lỗi chưa được xác minh, vì baseline có thể dần chấp nhận chất lượng suy giảm (*baseline contamination*).
- Giữ bản cũ để giải thích các quyết định quá khứ và phục vụ kiểm toán.

### 9.2. Rủi ro khi chỉ nhìn baseline

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Dùng toàn bộ lịch sử, kể cả đợt lỗi pipeline | Hạ thấp chuẩn và che giấu sự cố lặp lại | Chỉ dùng kỳ đủ điều kiện và lưu cờ sự cố |
| So ngày lễ với ngày thường | Cảnh báo giả do mùa vụ | Dùng cohort lịch/ngày hợp lý |
| Dùng trung bình toàn hệ thống | Che lỗi của nguồn nhỏ | Lưu profile theo nguồn, phân khúc và số mẫu |
| Bỏ giá trị `NULL` khi tính p95 mà không báo số bỏ | Chỉ số độ trễ trông “đẹp” hơn thực tế | Đo riêng thiếu timestamp và độ trễ âm |
| Tự động nới hard rule khi lịch sử xấu | Sai tiền/trùng đơn vẫn được PASS | Giữ quy tắc bắt buộc độc lập |
| So hai phiên bản công thức đo khác nhau | Kết luận drift giả | Version công thức, schema, quy tắc và backfill khi cần |
| Coi thay đổi phân bố là bằng chứng lỗi | Can thiệp sai vào dữ liệu kinh doanh hợp lệ | Xác minh với chủ nguồn, manifest, sự kiện nghiệp vụ |

## 10. Bài thực hành có hướng dẫn

Một pipeline thu đơn từ nguồn `marketplace-api` vào mỗi ngày **thứ Hai**. Tám thứ Hai hợp lệ trong 8 tuần gần nhất có số dòng:

```text
9.700, 9.900, 9.980, 10.050, 10.100, 10.200, 10.350, 10.400
```

Ngày hiện tại: **7.400 dòng**, **2 dòng dư do trùng khóa**, **15 dòng thiếu `customer_id`**, `p95` độ trễ **18 phút**. Chính sách của dashboard yêu cầu khóa đơn **không được trùng** và p95 độ trễ **≤ 10 phút**; quy tắc khảo sát đặt cảnh báo khi số dòng giảm hơn **20%** so với trung vị cohort.

Hãy tự trả lời:

1. Trung vị số dòng lịch sử và tỷ lệ biến động của ngày hiện tại là bao nhiêu?
2. Tỷ lệ thiếu mã khách hàng hôm nay là bao nhiêu? Muốn nhận xét “cao bất thường” còn cần thêm dữ liệu gì?
3. Đâu là vi phạm hard rule, đâu là tín hiệu baseline? Pipeline có thể PASS không?
4. Trước khi kết luận nguồn mất dữ liệu, cần kiểm chứng những bằng chứng nào?
5. Nếu hôm nay là đợt chạy backfill thay vì ngày thường, cần xử lý baseline ra sao?

### Đáp án tham khảo

1. Trung vị là **10.075 dòng**; thay đổi `(7.400 - 10.075) / 10.075 × 100 ≈ -26,55%`, vượt ngưỡng cảnh báo giảm 20%.
2. Thiếu `customer_id` = `15 / 7.400 × 100 ≈ 0,203%`. Cần baseline **cùng nguồn, cùng cohort** cho tỷ lệ thiếu mã, số quan sát lịch sử, mức ảnh hưởng KPI và ngưỡng chấp nhận theo mục đích; chỉ 0,203% chưa đủ để kết luận bất thường.
3. **Hai dòng khóa trùng** và **p95 18 phút > SLA 10 phút** là vi phạm các yêu cầu trực tiếp trong ví dụ. **Số lượng giảm 26,55%** là tín hiệu so baseline cần điều tra. Dữ liệu không được `PASS` khi quy tắc khóa bắt buộc bị vi phạm; việc chặn hay hoãn toàn bộ phát hành phải theo phạm vi và chính sách consumer.
4. Kiểm tra manifest số dòng nguồn dự kiến, batch đã hoàn tất chưa, lịch sự kiện/chiến dịch/nghỉ lễ, số dòng theo nguồn và giờ, log pipeline, watermark, lỗi API, số bản ghi cách ly và thay đổi schema.
5. **Backfill** có nhịp nạp và độ trễ khác; không so trực tiếp với baseline `NORMAL`. Sử dụng cohort chính sách riêng cho backfill và không đưa kỳ nạp bù vào baseline hoạt động thường ngày.

## 11. Ghi nhớ

Xây dựng baseline là một **quy trình có quản trị**, không chỉ là phép tính trung bình: xác định hợp đồng và mức hạt → profiling từng kỳ → chọn các kỳ lịch sử đáng tin và cohort phù hợp → tính phân bố tham chiếu → chốt phiên bản baseline → so sánh kỳ mới → điều tra, ghi nhận và cập nhật có kiểm soát. Baseline giúp tìm **thay đổi đáng chú ý**; quy tắc nghiệp vụ và bằng chứng đối soát mới quyết định **dữ liệu có đủ chất lượng cho mục đích sử dụng hay không**.
