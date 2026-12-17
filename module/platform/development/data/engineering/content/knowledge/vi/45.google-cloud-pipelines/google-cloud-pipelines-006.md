# Đối soát Cloud Storage với staging và mart bằng số hàng, khóa, tổng doanh thu cùng kiểm tra quan hệ fact dimension

## 1. Bối cảnh và mục tiêu học tập

Trong **DATA_ENGINEERING**, pipeline trên Google Cloud thường tiếp nhận dữ liệu từ **Cloud Storage**, nạp vào **BigQuery staging**, chuẩn hóa thành **fact/dimension** rồi công bố các bảng **mart** phục vụ phân tích. Spark, dbt và công cụ DataOps giúp biến đổi, điều phối, kiểm tra chất lượng, theo dõi lineage. Tuy nhiên, **job thành công không có nghĩa dữ liệu đã được nạp đầy đủ và tính đúng**.

Một file có chín dòng có thể tạo sáu dòng fact **một cách hợp lệ** nếu một dòng là bản trùng và hai dòng bị cách ly có lý do rõ ràng. Nhưng sáu dòng fact cũng có thể là kết quả **mất ba dòng ngoài ý muốn**. Cần giải thích bằng số liệu, khóa, tổng tiền và bản ghi lỗi, chứ không dựa vào exit code của job.

Sau bài này, người học có thể:

1. Xác định ranh giới đối soát **GCS → staging raw → staging valid/quarantine → fact/dimension → daily mart**.
2. Phân biệt **object count, physical row count, event key, business key, fact grain và aggregate grain**.
3. Viết truy vấn **BigQuery GoogleSQL** đối soát count, khóa trùng, khóa thiếu và **tổng doanh thu theo định nghĩa**.
4. Kiểm tra **quan hệ fact–dimension**, tránh cả **orphan foreign key** lẫn **JOIN nhân dòng**.
5. Thiết kế **phương trình bảo toàn** có giải thích duplicate, quarantine và bộ lọc nghiệp vụ.
6. Dùng **manifest, batch_id, source generation, snapshot/version, audit và quality gate** để tái lập kết quả.
7. Tổ chức xử lý sai lệch, retry/backfill và kiểm tra downstream theo quy trình DataOps.

**Nguyên tắc:** Chỉ so những dữ liệu có **cùng phạm vi batch, snapshot, business date, grain hoặc phép chiếu đã xác định**, cùng đơn vị tiền, cùng định nghĩa nghiệp vụ. Nếu khác grain, dùng **phương trình chuyển đổi**, không ép số hàng bằng nhau.

> Các file, mã đơn, bảng, số tiền và quyền Google Cloud sau đây đều là **giả định để thực hành**, không phải dữ liệu production. Các lệnh SQL, CLI và YAML chỉ là ví dụ tham khảo; cần tạo môi trường test, xác nhận BigQuery edition/định dạng, quyền và chi phí trước khi chạy. Không có lệnh nào được thực thi trong bài học.

## 2. Đối soát từng lớp có nghĩa gì?

| Kiểm tra | Câu hỏi cần trả lời | Điểm giới hạn |
|---|---|---|
| **Row count** | Nguồn/staging/fact có bao nhiêu hàng? | Một số hàng có thể trùng hoặc bị loại hợp lệ |
| **Distinct event_id** | Bao nhiêu sự kiện duy nhất trong batch? | Không thay thế business key khi CDC nhiều version |
| **Distinct order_id** | Bao nhiêu đơn ở grain hiện hành? | Chỉ đúng nếu pipeline cam kết một dòng/order |
| **Set difference** | Event/order nào có ở tầng A nhưng không ở B? | Phải trừ danh sách reject/duplicate đã duyệt |
| **Data quality** | Có null, sai kiểu, âm tiền, enum lạ hoặc orphan? | Cần biết rule version và nhóm quarantine |
| **SUM/COUNTIF theo trạng thái** | Doanh thu completed có bảo toàn không? | SUM tất cả status không phải gross sales |
| **Fact–dimension anti-join** | Foreign key nào không nối được dimension? | JOIN tìm thấy vẫn có thể nhân dòng |
| **Version/audit** | Mỗi số liệu sinh từ file, logic và snapshot nào? | Metadata không tự chứng minh dữ liệu chính xác |

### 2.1. Phương trình bảo toàn count

Khi mỗi dòng raw chỉ thuộc **một nhóm xử lý** và không có nhóm nào bị bỏ sót:

\[
N_{\mathrm{raw}} =
N_{\mathrm{duplicate\ excess}} +
N_{\mathrm{quarantine}} +
N_{\mathrm{accepted}}.
\]

Điều kiện quan trọng: các nhóm phải **loại trừ nhau**. Nếu một event vừa trùng vừa sai số tiền thì phải quy định thứ tự phân loại hoặc cách gắn **nhiều lỗi nhưng chỉ đếm một lần** vào phương trình.

### 2.2. Phương trình bảo toàn amount

Với cùng cột, đơn vị, phạm vi và **cùng tập trạng thái**:

\[
\mathrm{SUM}_{\mathrm{accepted}} =
\mathrm{SUM}_{\mathrm{raw}} -
\mathrm{SUM}_{\mathrm{duplicate\ excess}} -
\mathrm{SUM}_{\mathrm{quarantine}}.
\]

Lưu ý: dòng lỗi có amount âm có thể khiến tổng sau loại bỏ **tăng**, vì trừ số âm. Không được thiết kế quality gate đơn giản là “tổng sau làm sạch phải nhỏ hơn tổng trước”.

## 3. Kiến trúc pipeline trên Google Cloud

~~~mermaid
flowchart TD
    G["Cloud Storage: file theo batch"] --> M["Manifest: URI, generation, checksum"]
    G --> X["BigQuery external table / load job"]
    M --> A["Audit registry"]
    X --> R["BigQuery staging.orders_raw"]
    R --> D["Dedup + conflict detection"]
    D --> Q["Duplicate audit / quarantine"]
    D --> V["staging.orders_valid"]
    C["mart.dim_customer"] --> V
    P["mart.dim_product"] --> V
    V --> F["mart.fact_orders"]
    F --> T["mart.daily_sales"]
    R --> O["Reconciliation job"]
    Q --> O
    V --> O
    F --> O
    T --> O
    C --> O
    P --> O
    O --> K{"Quality gate"}
    K -- "PASS" --> PUB["Publish mart release"]
    K -- "FAIL" --> H["Giữ ở staging + điều tra"]
    O --> A
~~~

**Dịch vụ có thể dùng**: Cloud Storage làm landing, BigQuery cho raw/curated/mart SQL, **Dataflow hoặc Dataproc Spark** khi cần ETL phức tạp, **dbt** làm model/test, **Cloud Composer hoặc Workflows** điều phối và **Cloud Logging/Monitoring** theo dõi. Không cần thêm mọi dịch vụ vào một pipeline nhỏ; lựa chọn phụ thuộc lưu lượng, batch/streaming, chi phí và yêu cầu vận hành.

### 3.1. Ranh giới dữ liệu phải cố định

Một lần đối soát phải gắn với:

- **batch_id** cụ thể, chẳng hạn `batch-006`.
- **Danh sách object GCS đã chốt**, gồm URI và **object generation** khi quy trình hỗ trợ.
- **BigQuery load/query job ID**, source version và row count nhận được.
- **business_date**, timezone và thời điểm cutoff/watermark.
- **Phiên bản schema, logic Spark/dbt, mart release**.
- **Owner và thời điểm bắt đầu/kết thúc kiểm tra**.

Nếu source object bị ghi đè cùng tên hoặc BigQuery staging nhận thêm event giữa hai lần truy vấn, con số đối soát có thể lệch giả. Cần ghim **snapshot/manifest** và kiểm soát writer cạnh tranh.

## 4. Chốt grain và hợp đồng doanh thu

| Tầng | Grain | Khóa/điều kiện |
|---|---|---|
| **GCS physical row** | Một dòng CSV trong một file batch | `batch_id + source_uri + row_no` |
| **Staging raw** | Một hàng nạp từ file | Giữ event_id, row_no, source_uri, batch_id |
| **Deduplicated staging** | Một sự kiện duy nhất trong batch | `batch_id + event_id` |
| **Validated staging** | Một sự kiện đã qua rule dữ liệu và FK | Mỗi accepted event được kiểm chứng |
| **Fact orders** | Một dòng cho một order_id hiện hành | order_id duy nhất trong ví dụ |
| **Dim customer/product** | Một dòng hiện hành mỗi natural key | customer_id/product_id duy nhất |
| **Daily sales mart** | Một dòng trên mỗi business_date | business_date duy nhất |

**Contract nghiệp vụ của bài:**

- `amount_vnd` là số tiền gốc **VND nguyên không âm** cho một đơn; lưu dưới kiểu **NUMERIC** ở BigQuery để tránh lỗi làm tròn floating point.
- `gross_sales_vnd` = **SUM(amount_vnd)** với `status = 'completed'`; các đơn `pending` hoặc `refunded` **vẫn có thể có mặt trong fact** nhưng không được tính vào gross sales.
- `business_date` đã là **ngày nghiệp vụ theo Asia/Ho_Chi_Minh** trong CSV; vì không có timestamp giao dịch UTC, không được tự chế thêm phép chuyển timezone.
- Bài học giả định **mỗi order_id chỉ có một trạng thái hiện hành sau dedup**, không phải luồng CDC chứa nhiều phiên bản. Nếu pipeline thật lưu lịch sử cập nhật, phải có `source_version`, dedup/upsert và cách tính fact current riêng.
- Dimension trong fixture là **Type 1 một dòng/khóa, tất cả active**. Dimension SCD Type 2 cần kiểm tra hiệu lực thời gian riêng ở mục sau.

**Không so tổng tất cả status với gross_sales_vnd** rồi coi chênh lệch là lỗi. Phải thống nhất phép lọc `completed` ở mọi tầng.

## 5. Bộ dữ liệu mẫu: 9 dòng trong Cloud Storage

Giả định một file:

~~~text
gs://example-de-learning/landing/orders/
    business_date=2026-12-15/batch_id=batch-006/part-000.csv
~~~

File CSV gồm một header và **9 data rows**:

~~~csv
row_no,event_id,order_id,customer_id,product_id,business_date,status,amount_vnd
1,E101,O101,C1,P1,2026-12-15,completed,120000
2,E102,O102,C2,P1,2026-12-15,completed,80000
3,E103,O103,C1,P2,2026-12-15,pending,50000
4,E104,O104,C3,P2,2026-12-15,completed,300000
5,E105,O105,C2,P3,2026-12-15,completed,40000
6,E106,O106,C999,P1,2026-12-15,completed,70000
7,E107,O107,C1,P1,2026-12-15,refunded,150000
8,E108,O108,C1,P2,2026-12-15,completed,-20000
9,E105,O105,C2,P3,2026-12-15,completed,40000
~~~

**Những tình huống cố tình tạo:**

- Hàng **#9** là bản sao chính xác của sự kiện **E105** ở hàng **#5**; phải dedup, không đếm thêm đơn.
- Hàng **#6 / E106** chứa **C999**, không có trong dimension khách hàng: lỗi **foreign key**.
- Hàng **#8 / E108** có amount **−20.000 VND**, trái contract không âm.
- **E103** trạng thái pending và **E107** trạng thái refunded **không phải dữ liệu lỗi**, vẫn vào fact sau kiểm tra khác.

### 5.1. Dimension fixtures

**`mart.dim_customer`:**

| customer_id | label | active |
|---|---|---|
| C1 | Khách thử 1 | true |
| C2 | Khách thử 2 | true |
| C3 | Khách thử 3 | true |

**`mart.dim_product`:**

| product_id | label | active |
|---|---|---|
| P1 | Sản phẩm thử 1 | true |
| P2 | Sản phẩm thử 2 | true |
| P3 | Sản phẩm thử 3 | true |

Các mã này chỉ là **synthetic fixture**, không có PII thực. Trong ví dụ, cả hai dimension đều có **3 khóa duy nhất**, không có C999.

### 5.2. Quy trình phân loại được chốt

1. **Raw:** nhận đủ 9 dòng, giữ source file và số dòng.
2. **Dedup:** 1 dòng E105 dư được ghi vào **duplicate audit**; còn **8 event_id** duy nhất.
3. **Validate:** E106 không tìm thấy customer và E108 có amount âm; đưa **2 dòng** vào quarantine có reason.
4. **Accepted:** **6 dòng** (O101, O102, O103, O104, O105, O107).
5. **Fact:** một dòng mỗi order_id được chấp nhận, **6 dòng**.
6. **Daily mart:** một dòng ngày **2026-12-15** với tổng doanh thu completed.

Với production, nếu cùng event_id có payload khác nhau, coi đó là **conflicting duplicate**, **chặn hoặc điều tra**; không tùy tiện giữ record đầu tiên. Trong fixture này hai bản E105 giống hệt.

## 6. Kết quả chuẩn có thể tính tay

### 6.1. Count và key

| Đại lượng | Kỳ vọng | Giải thích |
|---|---:|---|
| GCS data rows, không tính header | **9** | Tất cả dòng vật lý |
| BigQuery raw rows | **9** | Nạp đủ |
| Raw distinct event_id | **8** | E105 lặp hai lần |
| Raw distinct order_id | **8** | O101 đến O108 |
| Duplicate excess | **1** | Bản E105 dư |
| Deduplicated rows | **8** | 9 − 1 |
| Quarantine invalid amount | **1** | E108 |
| Quarantine missing customer | **1** | E106 |
| Total quarantined | **2** | Hai dòng khác nhau |
| Accepted staging rows | **6** | 8 − 2 |
| Fact rows / distinct order_id | **6 / 6** | Không nhân bản order |
| Completed orders in fact | **4** | O101, O102, O104, O105 |
| Daily mart rows | **1** | Một business_date |

Phương trình bảo toàn:

\[
\boxed{9_{\mathrm{raw}} = 1_{\mathrm{duplicate}} + 2_{\mathrm{quarantine}} + 6_{\mathrm{accepted}}.}
\]

**Mart một dòng là đúng vì grain đã đổi từ một dòng/order sang một dòng/ngày.** Không dùng quy tắc “mart phải có 6 dòng” khi nó là aggregate.

### 6.2. Tổng tiền qua các tầng

Tổng **mọi amount_vnd ở raw**, chưa lọc status:

\[
120{.}000 + 80{.}000 + 50{.}000 + 300{.}000 + 40{.}000
+ 70{.}000 + 150{.}000 - 20{.}000 + 40{.}000
= \boxed{830{.}000\ \mathrm{VND}}.
\]

Loại dòng trùng E105 **40.000** thì còn **790.000 VND**. Quarantine E106 **+70.000** và E108 **−20.000**, tổng amount bị loại **+50.000 VND**. Vì vậy:

\[
\boxed{\mathrm{SUM(amount)}_{\mathrm{accepted}}
=830{.}000-40{.}000-(70{.}000-20{.}000)
=740{.}000\ \mathrm{VND}}.
\]

Tổng amount của accepted gồm cả pending và refunded: **120.000 + 80.000 + 50.000 + 300.000 + 40.000 + 150.000 = 740.000 VND**.

**Gross sales** chỉ cộng **4 đơn completed**:

\[
\boxed{120{.}000 + 80{.}000 + 300{.}000 + 40{.}000
= 540{.}000\ \mathrm{VND}}.
\]

Không cộng pending **50.000** và refunded **150.000**. Gross sales không phải net sales sau refund.

### 6.3. Đối soát gross sales theo từng phép lọc

| Tập dữ liệu, cùng filter completed | Tổng VND | Lý do khác biệt |
|---|---:|---|
| **Raw chưa dedup** | **630.000** | Gồm E105 lặp và các dòng invalid/orphan |
| **Sau dedup** | **590.000** | Trừ completed E105 dư 40.000 |
| **Sau loại amount âm E108** | **610.000** | Trừ −20.000 nên tổng tăng 20.000 |
| **Sau loại orphan E106** | **540.000** | Trừ 70.000 |
| **Fact hợp lệ / daily mart** | **540.000** | Đúng định nghĩa |

\[
\boxed{630{.}000 - 40{.}000 - (-20{.}000) - 70{.}000
=540{.}000\ \mathrm{VND}.}
\]

Nếu báo cáo chỉ nói “raw 630.000, mart 540.000, lệch 90.000” thì thiếu chứng cứ. Kết quả chênh lệch **được chấp nhận khi** có **event_id, lý do, trạng thái xử lý và xác nhận business rule** cho từng phần.

### 6.4. Bộ khóa cần hiện diện

**Fact accepted order IDs:** O101, O102, O103, O104, O105, O107.

**Duplicate event ID:** E105 (một bản dư).

**Quarantine event IDs:** E106 (không có C999 ở dim_customer), E108 (amount âm).

**Mart group:** business_date = 2026-12-15; completed_order_count = **4**; gross_sales_vnd = **540000**.

Nếu fact vẫn có 6 dòng nhưng thay O107 bằng O106, phép so COUNT sẽ không bắt được. **Anti-join tập khóa** và **kiểm tra FK** phải đi kèm count.

## 7. Chốt file Cloud Storage bằng manifest

### 7.1. Các trường cần lưu

| Trường | Ví dụ | Lý do |
|---|---|---|
| batch_id | batch-006 | Scope thống nhất |
| object_uri | gs://.../part-000.csv | Danh sách file chính xác |
| generation | Lấy từ metadata GCS | Phân biệt object version cùng tên |
| bytes / crc32c hoặc SHA-256 | Giá trị đo thực | Integrity của file |
| expected_data_rows | 9 | Không tính header |
| schema_version | orders-csv-v1 | Cố định parser, thứ tự/kiểu cột |
| business_date/timezone | 2026-12-15, Asia/Ho_Chi_Minh | Không so sai ngày |
| source_published_at | Mốc thực, theo UTC | Truy vết lúc file sẵn sàng |
| writer completion marker | Theo pipeline thật | Không đọc file đang ghi dở |

**Số object không bằng số hàng**. Đếm newline có thể sai nếu CSV có quoted multiline fields; cần parser thực theo định dạng. Nếu trong prefix có file tạm, glob quá rộng sẽ gây đếm trùng hoặc nạp sai batch.

### 7.2. YAML manifest minh họa

~~~yaml
batch_id: batch-006
environment: test
source_system: demo-commerce
schema_version: orders-csv-v1
business_date: "2026-12-15"
business_timezone: Asia/Ho_Chi_Minh
objects:
  - uri: "gs://example-de-learning/landing/orders/business_date=2026-12-15/batch_id=batch-006/part-000.csv"
    generation: FROM_GCS_OBJECT_METADATA
    expected_data_rows: 9
    crc32c: FROM_GCS_OBJECT_METADATA
source_snapshot_id: TO_BE_CAPTURED
sealed: false
~~~

Các trường `FROM_GCS_OBJECT_METADATA` và `TO_BE_CAPTURED` là placeholder, **không phải bằng chứng đã lấy metadata**. Chỉ chuyển trạng thái **sealed=true** khi quy trình thật xác minh đủ object, quyền, checksum và hoàn tất phát hành. Mọi lần chạy phải lưu **manifest/version đã dùng** cùng kết quả.

### 7.3. Một số rủi ro cần chặn

- File bị **ghi đè cùng URI nhưng khác generation** giữa lúc kiểm kê và lúc load.
- Prefix chứa file của **batch cũ hoặc phần ghi tạm**.
- Object chỉ có header nhưng báo một data row.
- Có **GCS lifecycle/retention** xóa file trước khi khả năng tái lập được xác minh.
- Quyền IAM cho phép một job test xóa cả bucket production.

Không khẳng định “file đã cố định” chỉ dựa vào tên path; cần chính sách không ghi đè hoặc kiểm tra generation.

## 8. Nạp GCS vào BigQuery staging

### 8.1. Chọn cách nhập

| Cách nhập | Điểm mạnh | Điểm cần giám sát |
|---|---|---|
| **BigQuery external table** | Truy vấn file GCS mà chưa cần copy ngay vào bảng native | Source object thay đổi, quyền GCS, schema và hiệu năng |
| **BigQuery load job** | Nạp dữ liệu native cho nhiều truy vấn chất lượng | Job ID, số hàng, schema, bad records, retry |
| **Dataflow / Dataproc Spark** | Phức tạp, nhiều nguồn, streaming hoặc transform nặng | Retry, dead-letter, state, worker và sink guarantees |

Ví dụ chọn **external table → native staging**. Muốn phát hành dữ liệu production nên dùng dataset/schema tách theo môi trường và batch, tránh `CREATE OR REPLACE` lên bảng đang phục vụ.

### 8.2. External table với cột raw string

Để không làm rơi event do cột dữ liệu sai kiểu, parse `amount_vnd` ban đầu thành **STRING**, rồi dùng `SAFE_CAST` trong bước validation.

~~~sql
-- GoogleSQL minh họa; cần file GCS, quyền và dataset test.
CREATE OR REPLACE EXTERNAL TABLE
  `example_project.staging.ext_orders_batch006` (
    row_no INT64,
    event_id STRING,
    order_id STRING,
    customer_id STRING,
    product_id STRING,
    business_date STRING,
    status STRING,
    amount_vnd_raw STRING
  )
OPTIONS (
  format = 'CSV',
  uris = [
    'gs://example-de-learning/landing/orders/business_date=2026-12-15/batch_id=batch-006/part-000.csv'
  ],
  skip_leading_rows = 1
);
~~~

**Lưu ý:** CSV header tên cột thứ tám là `amount_vnd`, external table khai báo cột thứ tám thành `amount_vnd_raw` để nhấn mạnh chưa cast. CSV map cột theo **thứ tự** trong cách cấu hình này; phải xác nhận toàn bộ thứ tự/quote/encoding/delimiter khi áp dụng thật.

Không dùng tùy chọn bỏ qua bản ghi lỗi một cách âm thầm: nếu parser từ chối dòng, cần ghi **file/vị trí, số lượng và lý do**, hoặc điều chỉnh ingest để giữ lỗi vào quarantine, nếu không phương trình raw–mart sẽ thiếu một vế.

### 8.3. Materialize raw và giữ provenance

~~~sql
CREATE OR REPLACE TABLE
  `example_project.staging.orders_raw_batch006` AS
SELECT
  'batch-006' AS batch_id,
  row_no,
  event_id,
  order_id,
  customer_id,
  product_id,
  business_date,
  status,
  amount_vnd_raw,
  _FILE_NAME AS source_uri,
  CURRENT_TIMESTAMP() AS loaded_at_utc
FROM `example_project.staging.ext_orders_batch006`;
~~~

Với các GCS external table tương thích, `_FILE_NAME` là pseudocolumn cho biết **file được đọc**, không tự cung cấp object generation. Muốn truy vết **generation**, dùng manifest hoặc quy trình nhập bổ sung metadata riêng. Phải xác minh hỗ trợ `_FILE_NAME` theo loại external source và BigQuery version thực.

Kiểm tra ngay sau ingest:

~~~sql
SELECT
  batch_id,
  COUNT(*) AS raw_rows,
  COUNT(DISTINCT event_id) AS distinct_events,
  COUNT(DISTINCT order_id) AS distinct_orders,
  COUNTIF(event_id IS NULL OR order_id IS NULL) AS null_key_rows
FROM `example_project.staging.orders_raw_batch006`
GROUP BY batch_id;
~~~

**Expected:** raw_rows **9**, distinct_events **8**, distinct_orders **8**, null_key_rows **0**. Nếu kỳ vọng manifest 9 nhưng BigQuery raw chỉ 8, **không được tiếp tục xuất mart** cho đến khi hiểu vì sao.

## 9. Phát hiện duplicate và xung đột event key

### 9.1. Hai loại trùng phải phân biệt

| Loại | Ví dụ | Xử lý |
|---|---|---|
| **Exact delivery duplicate** | E105, payload trùng ở row_no 5 và 9 | Giữ một bản, ghi một bản dư vào duplicate audit |
| **Conflicting duplicate** | Cùng event_id nhưng amount hoặc status khác nhau | **Fail gate**, điều tra thứ tự hoặc version nguồn; không chọn tùy ý |
| **Nhiều event cho cùng order_id** | Một đơn cập nhật qua nhiều source_version | Dùng version/CDC contract, không mặc định đây là duplicate |

Nếu chỉ kiểm tra `COUNT(DISTINCT event_id)` rồi lấy bản ghi đầu tiên, một event xung đột có thể bị che giấu. Cần kiểm tra **payload nghiệp vụ** trước khi dedup.

### 9.2. SQL tìm duplicate key và payload conflict

~~~sql
SELECT
  batch_id,
  event_id,
  COUNT(*) AS copies,
  COUNT(DISTINCT TO_JSON_STRING(STRUCT(
    order_id, customer_id, product_id,
    business_date, status, amount_vnd_raw
  ))) AS payload_variants
FROM `example_project.staging.orders_raw_batch006`
GROUP BY batch_id, event_id
HAVING COUNT(*) > 1
ORDER BY event_id;
~~~

**Kỳ vọng:** một dòng `event_id=E105`, `copies=2`, `payload_variants=1`. Nếu `payload_variants>1`, không thể coi tất cả là exact duplicate. Trong production, cần canonicalization các giá trị được phép tương đương (ví dụ whitespace hoặc chuẩn thời gian) và version nguồn chính thức trước khi so payload.

### 9.3. Lưu bản được giữ và bản dư

~~~sql
-- Test-only: chay khi da xac nhan khong co payload conflict.
CREATE OR REPLACE TABLE
  `example_project.staging.orders_ranked_batch006` AS
SELECT
  r.*,
  ROW_NUMBER() OVER (
    PARTITION BY batch_id, event_id
    ORDER BY source_uri, row_no
  ) AS duplicate_rank
FROM `example_project.staging.orders_raw_batch006` AS r;

CREATE OR REPLACE TABLE
  `example_project.staging.orders_dedup_batch006` AS
SELECT * EXCEPT(duplicate_rank)
FROM `example_project.staging.orders_ranked_batch006`
WHERE duplicate_rank = 1;

CREATE OR REPLACE TABLE
  `example_project.staging.orders_duplicate_audit_batch006` AS
SELECT *
FROM `example_project.staging.orders_ranked_batch006`
WHERE duplicate_rank > 1;
~~~

Đối với fixture, việc giữ row_no nhỏ hơn là đủ vì hai payload E105 giống hệt. **Không dùng thứ tự file làm quy tắc chọn version mới nhất** nếu nguồn có CDC update. Nếu duplicate conflict, job phải dừng trước những bước tạo bảng này.

### 9.4. Assertion sau dedup

~~~sql
SELECT
  (SELECT COUNT(*) FROM
    `example_project.staging.orders_raw_batch006`) AS raw_rows,
  (SELECT COUNT(*) FROM
    `example_project.staging.orders_dedup_batch006`) AS dedup_rows,
  (SELECT COUNT(*) FROM
    `example_project.staging.orders_duplicate_audit_batch006`)
      AS duplicate_rows;
~~~

**Expected:** `raw_rows=9`, `dedup_rows=8`, `duplicate_rows=1`, và `raw_rows = dedup_rows + duplicate_rows`. Kiểm tra thêm `COUNT(*) = COUNT(DISTINCT event_id)` trong dedup.

## 10. Chất lượng staging và khóa tham chiếu dimension

### 10.1. Phải kiểm tra tính duy nhất của dimension trước khi JOIN

Nếu `dim_customer` vô tình có **hai dòng cùng C1** nhưng JOIN fact bằng natural key mà không xét hiệu lực, các order của C1 sẽ **nhân hai**, khiến SUM tăng dù fact gốc đúng.

~~~sql
-- Cac query nay ky vong tra VE 0 dong.
SELECT customer_id, COUNT(*) AS copies
FROM `example_project.mart.dim_customer`
GROUP BY customer_id
HAVING COUNT(*) <> 1;

SELECT product_id, COUNT(*) AS copies
FROM `example_project.mart.dim_product`
GROUP BY product_id
HAVING COUNT(*) <> 1;
~~~

Trong fixture, cả hai đều phải trả **0 dòng**, còn số distinct key mỗi dimension bằng **3**.

**BigQuery có thể hỗ trợ khai báo metadata primary/foreign key không được cưỡng chế thực thi** tùy cơ chế, vì thế không nên tin rằng khai báo constraint tự loại trùng hay orphan. Kiểm tra bằng query và thiết kế pipeline vẫn cần thiết.

### 10.2. Phân loại lỗi có ưu tiên, tránh đếm chồng

Giả sử bảng dimension đã qua uniqueness gate. Dùng `EXISTS` để kiểm tra khóa có mặt mà **không làm nhân bản dòng staging**. Truy vấn dưới đây tạo tập phân loại; nếu một dòng vi phạm nhiều rule, nó vẫn được tính **một lần** vào quarantine với lý do đầu tiên theo thứ tự đã định.

~~~sql
CREATE OR REPLACE TABLE
  `example_project.staging.orders_classified_batch006` AS
WITH normalized AS (
  SELECT
    d.*,
    SAFE_CAST(d.business_date AS DATE) AS parsed_business_date,
    SAFE_CAST(d.amount_vnd_raw AS NUMERIC) AS parsed_amount_vnd
  FROM `example_project.staging.orders_dedup_batch006` AS d
),
checked AS (
  SELECT
    n.*,
    EXISTS (
      SELECT 1
      FROM `example_project.mart.dim_customer` AS c
      WHERE c.customer_id = n.customer_id AND c.active
    ) AS customer_exists,
    EXISTS (
      SELECT 1
      FROM `example_project.mart.dim_product` AS p
      WHERE p.product_id = n.product_id AND p.active
    ) AS product_exists
  FROM normalized AS n
)
SELECT
  *,
  CASE
    WHEN event_id IS NULL OR TRIM(event_id) = ''
      OR order_id IS NULL OR TRIM(order_id) = ''
      OR customer_id IS NULL OR TRIM(customer_id) = ''
      OR product_id IS NULL OR TRIM(product_id) = ''
      THEN 'MISSING_KEY'
    WHEN parsed_business_date IS NULL
      OR parsed_business_date != DATE '2026-12-15'
      THEN 'INVALID_OR_OUT_OF_SCOPE_DATE'
    WHEN parsed_amount_vnd IS NULL THEN 'INVALID_AMOUNT_TYPE'
    WHEN parsed_amount_vnd < 0 THEN 'NEGATIVE_AMOUNT'
    WHEN status IS NULL OR status NOT IN (
      'pending', 'completed', 'cancelled', 'refunded'
    ) THEN 'INVALID_STATUS'
    WHEN NOT customer_exists THEN 'MISSING_CUSTOMER_DIM'
    WHEN NOT product_exists THEN 'MISSING_PRODUCT_DIM'
    ELSE NULL
  END AS reject_reason
FROM checked;
~~~

**Kỳ vọng theo thứ tự rule này:**

- E108 → `NEGATIVE_AMOUNT`.
- E106 → `MISSING_CUSTOMER_DIM`.
- Sáu event còn lại → `reject_reason IS NULL`.

Trong tình huống thực tế, một record có thể sai nhiều rule cùng lúc. Để không mất thông tin điều tra, có thể ghi **mảng lỗi đầy đủ** bên cạnh `primary_reject_reason`; trong báo cáo số lượng bảo toàn, vẫn chỉ tính **một record quarantine một lần**.

### 10.3. Tách bảng accepted và quarantine

~~~sql
CREATE OR REPLACE TABLE
  `example_project.staging.orders_valid_batch006` AS
SELECT
  batch_id, event_id, order_id, customer_id, product_id,
  parsed_business_date AS business_date,
  status,
  parsed_amount_vnd AS amount_vnd,
  source_uri, row_no
FROM `example_project.staging.orders_classified_batch006`
WHERE reject_reason IS NULL;

CREATE OR REPLACE TABLE
  `example_project.staging.orders_quarantine_batch006` AS
SELECT *
FROM `example_project.staging.orders_classified_batch006`
WHERE reject_reason IS NOT NULL;
~~~

Quarantine cần có **owner, error reason, source file, row_no, batch_id, thời điểm phân loại và hướng xử lý**. Không lưu payload nhạy cảm vào log mở hoặc giữ vô thời hạn. Nếu consumer bắt buộc có đủ mọi đơn, việc chấp nhận 2 dòng quarantine có thể cần **owner approval** chứ không tự động PASS.

### 10.4. Đối soát số lượng tại staging

~~~sql
SELECT
  COUNT(*) AS dedup_rows,
  COUNTIF(reject_reason IS NULL) AS valid_rows,
  COUNTIF(reject_reason IS NOT NULL) AS quarantined_rows,
  COUNTIF(reject_reason = 'NEGATIVE_AMOUNT') AS negative_count,
  COUNTIF(reject_reason = 'MISSING_CUSTOMER_DIM')
    AS missing_customer_count
FROM `example_project.staging.orders_classified_batch006`;
~~~

**Expected:** `dedup_rows=8`, `valid_rows=6`, `quarantined_rows=2`, `negative_count=1`, `missing_customer_count=1`.

### 10.5. Kiểm tra orphan bằng anti-join

Nếu thực thi ở tầng fact sau khi publish, query cần trả **0 dòng**:

~~~sql
SELECT f.order_id, f.customer_id
FROM `example_project.mart.fact_orders` AS f
LEFT JOIN `example_project.mart.dim_customer` AS c
  ON f.customer_id = c.customer_id AND c.active
WHERE c.customer_id IS NULL;

SELECT f.order_id, f.product_id
FROM `example_project.mart.fact_orders` AS f
LEFT JOIN `example_project.mart.dim_product` AS p
  ON f.product_id = p.product_id AND p.active
WHERE p.product_id IS NULL;
~~~

Trong bài này, **E106/C999 phải nằm ở quarantine**, không được lặng lẽ gán C999 thành C1 hoặc bỏ qua quan hệ. Một số hệ warehouse dùng **unknown surrogate key** cho fact chưa có dimension; đó là một **chính sách khác**, cần hợp đồng riêng và metric đếm unknown, không tự áp dụng để làm bài kiểm tra này pass.

## 11. Fact–dimension không được làm nhân doanh thu

### 11.1. Fact đúng vẫn có thể JOIN sai

Một lỗi phổ biến là:

~~~sql
SELECT
  f.business_date,
  SUM(IF(f.status = 'completed', f.amount_vnd, 0))
    AS gross_sales_vnd
FROM `example_project.mart.fact_orders` AS f
JOIN `example_project.mart.dim_customer` AS c
  ON f.customer_id = c.customer_id
GROUP BY f.business_date;
~~~

Nếu dimension C1 bị lặp hai lần, phép JOIN sẽ tạo thêm dòng cho O101, O103, O107. Chỉ O101 trong ba đơn đó có status completed, nên tổng bị cộng thêm **120.000 VND**: từ **540.000** thành **660.000 VND**. Đây là lỗi **JOIN cardinality**, không phải GCS mất dữ liệu.

**Kiểm tra quan hệ** cần cả hai:

- **Coverage:** mỗi fact có đúng dimension key hợp lệ.
- **Cardinality:** với Type 1, mỗi fact join **đúng một** dimension customer và đúng một dimension product.

### 11.2. SQL phát hiện nhân bản join

~~~sql
-- Sau khi fact va dimensions da duoc publish cho dung version.
WITH joined AS (
  SELECT
    f.order_id,
    COUNT(*) AS join_rows
  FROM `example_project.mart.fact_orders` AS f
  LEFT JOIN `example_project.mart.dim_customer` AS c
    ON f.customer_id = c.customer_id AND c.active
  GROUP BY f.order_id
)
SELECT order_id, join_rows
FROM joined
WHERE join_rows <> 1;
~~~

**Giới hạn quan trọng:** LEFT JOIN với **không có dimension match** vẫn sinh ra **một dòng với cột dim NULL**, nên `COUNT(*) = 1` **không phát hiện orphan**. Phải chạy **anti-join** ở mục 10.5 hoặc dùng `COUNT(c.customer_id)` làm số match thực.

Mẫu kiểm tra mạnh hơn:

~~~sql
SELECT
  f.order_id,
  COUNT(c.customer_id) AS customer_matches
FROM `example_project.mart.fact_orders` AS f
LEFT JOIN `example_project.mart.dim_customer` AS c
  ON f.customer_id = c.customer_id AND c.active
GROUP BY f.order_id
HAVING COUNT(c.customer_id) <> 1;
~~~

**Expected:** **0 dòng**, tức mỗi fact có **chính xác một customer dimension match**. Tương tự cần check product dimension.

### 11.3. Nếu dimension dùng SCD Type 2

Với dimension nhiều phiên bản lịch sử, natural key lặp là **hợp lệ** nếu các khoảng hiệu lực **không chồng lấn**. Join chỉ theo customer_id sẽ nhân dòng; phải dùng **as-of join** theo thời điểm fact:

~~~sql
-- PSEUDO-SQL cho dim SCD2 co khoang [valid_from, valid_to).
SELECT f.order_id, d.customer_sk
FROM fact_orders f
LEFT JOIN dim_customer_scd2 d
  ON f.customer_id = d.customer_id
 AND f.event_at >= d.valid_from
 AND (f.event_at < d.valid_to OR d.valid_to IS NULL);
~~~

Trong SQL thật, phải xác nhận business time vs system time, timezone, half-open interval, không overlap, surrogate key và cách xử lý late corrections. **Fixture của bài dùng Type 1**, nên không áp dụng SCD2 để giải thích C999.

## 12. Xây fact orders và daily mart bằng cùng định nghĩa

### 12.1. Fact phải giữ trạng thái hợp lệ, không chỉ đơn completed

Trên **môi trường test** có thể minh họa:

~~~sql
CREATE OR REPLACE TABLE
  `example_project.mart.fact_orders` AS
SELECT
  batch_id,
  event_id AS source_event_id,
  order_id,
  customer_id,
  product_id,
  business_date,
  status,
  amount_vnd
FROM `example_project.staging.orders_valid_batch006`;
~~~

Kỳ vọng **6 order**: O101, O102, O103, O104, O105 và O107. Trong production, **không** dùng `CREATE OR REPLACE TABLE` trên fact có nhiều ngày mỗi khi một batch mới đến; cần transaction/MERGE theo key và partition, hoặc staging + publish có kiểm soát. Câu lệnh chỉ minh họa dữ liệu một batch trong dataset test.

Kiểm tra grain:

~~~sql
SELECT order_id, COUNT(*) AS copies
FROM `example_project.mart.fact_orders`
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

**Expected:** 0 dòng.

### 12.2. Mart gross sales theo ngày

~~~sql
CREATE OR REPLACE TABLE
  `example_project.mart.daily_sales` AS
SELECT
  business_date,
  COUNT(*) AS accepted_orders_all_statuses,
  COUNTIF(status = 'completed') AS completed_order_count,
  SUM(IF(status = 'completed', amount_vnd, 0))
    AS gross_sales_vnd,
  SUM(amount_vnd) AS all_status_amount_vnd
FROM `example_project.mart.fact_orders`
GROUP BY business_date;
~~~

**Kết quả dự kiến:**

| business_date | accepted_orders_all_statuses | completed_order_count | gross_sales_vnd | all_status_amount_vnd |
|---|---:|---:|---:|---:|
| 2026-12-15 | **6** | **4** | **540.000** | **740.000** |

**Row count mart = 1**, không phải 6. Đối soát hợp lệ là:

- `fact COUNTIF(completed) = mart completed_order_count = 4`.
- `fact SUM(IF(completed, amount_vnd, 0)) = mart gross_sales_vnd = 540000`.
- `fact SUM(amount_vnd) = mart all_status_amount_vnd = 740000`.
- `fact COUNT(*) = mart accepted_orders_all_statuses = 6`.

Các đẳng thức trên có ý nghĩa vì **mart group date** và tập fact đang được so **cùng ngày, cùng phiên bản**.

### 12.3. Đối soát không chỉ bằng tổng tiền

Hai record khác nhau có thể có cùng tổng 540.000. Để bắt sai, kiểm tra đồng thời:

1. Tập **order_id**.
2. **Row count** và số distinct keys.
3. Phân phối **status**.
4. Tổng theo **ngày, trạng thái, sản phẩm hoặc tenant** khi cần.
5. **Min/max amount** và các rule về null/âm.
6. **Hash/checksum có chuẩn hóa** hoặc key-level compare cho asset quan trọng.

Không dùng `SUM(amount_vnd)` ở raw để so trực tiếp với `gross_sales_vnd` ở mart: hai chỉ số khác định nghĩa.

## 13. SQL đối soát đầu-cuối và kiểm tra tập khóa

### 13.1. Báo cáo nhiều bước trong một truy vấn

~~~sql
WITH counts AS (
  SELECT 'raw' AS stage, COUNT(*) AS rows
  FROM `example_project.staging.orders_raw_batch006`
  UNION ALL
  SELECT 'duplicate_excess', COUNT(*)
  FROM `example_project.staging.orders_duplicate_audit_batch006`
  UNION ALL
  SELECT 'quarantine', COUNT(*)
  FROM `example_project.staging.orders_quarantine_batch006`
  UNION ALL
  SELECT 'accepted', COUNT(*)
  FROM `example_project.staging.orders_valid_batch006`
  UNION ALL
  SELECT 'fact', COUNT(*)
  FROM `example_project.mart.fact_orders`
  UNION ALL
  SELECT 'daily_mart', COUNT(*)
  FROM `example_project.mart.daily_sales`
)
SELECT stage, rows
FROM counts
ORDER BY stage;
~~~

Expected count: **raw 9, duplicate 1, quarantine 2, accepted 6, fact 6, daily_mart 1**. Truy vấn giúp người học thấy các tầng **không buộc count bằng nhau** khi có lọc/aggregate.

### 13.2. Event/order thiếu ở đích: EXCEPT DISTINCT

~~~sql
-- Accepted order ID nao chua xuat hien trong fact?
SELECT order_id
FROM `example_project.staging.orders_valid_batch006`
EXCEPT DISTINCT
SELECT order_id
FROM `example_project.mart.fact_orders`;
~~~

**Expected: 0 dòng**. Hãy kiểm tra chiều ngược:

~~~sql
-- Order ID bat ngo trong fact nhung khong duoc accepted?
SELECT order_id
FROM `example_project.mart.fact_orders`
EXCEPT DISTINCT
SELECT order_id
FROM `example_project.staging.orders_valid_batch006`;
~~~

**Expected: 0 dòng**. Trong môi trường đa batch, thêm predicate **batch_id, business_date và snapshot** để không so cả fact lịch sử với chỉ một batch.

### 13.3. Đối chiếu amount theo key

Để bắt record đổi tiền nhưng không đổi count:

~~~sql
SELECT
  COALESCE(s.order_id, f.order_id) AS order_id,
  s.amount_vnd AS stage_amount,
  f.amount_vnd AS fact_amount,
  s.status AS stage_status,
  f.status AS fact_status
FROM `example_project.staging.orders_valid_batch006` AS s
FULL OUTER JOIN `example_project.mart.fact_orders` AS f
  ON s.order_id = f.order_id
WHERE
  s.order_id IS NULL
  OR f.order_id IS NULL
  OR s.amount_vnd IS DISTINCT FROM f.amount_vnd
  OR s.status IS DISTINCT FROM f.status;
~~~

**Expected: 0 dòng**. BigQuery hỗ trợ so sánh null-safe bằng `IS DISTINCT FROM`; khi chuyển sang engine khác cần điều chỉnh dialect. Đối chiếu amount ở đây dùng cùng unit/precision.

## 14. Biến câu SQL thành quality gate có bằng chứng

### 14.1. ASSERT trong BigQuery script

BigQuery scripting hỗ trợ `ASSERT` để **dừng job khi điều kiện không đúng**. Ví dụ sau chỉ minh họa một số gate; khi đưa vào production cần thêm kiểm tra nguồn/partition, owner approval, quyền và xử lý lỗi.

~~~sql
-- Du lieu dung cho batch-006 test.
ASSERT (
  (SELECT COUNT(*) FROM
    `example_project.staging.orders_raw_batch006`) = 9
) AS 'Raw row count differs from sealed GCS manifest';

ASSERT (
  (SELECT COUNT(*) FROM
    `example_project.staging.orders_raw_batch006`)
  =
  (SELECT COUNT(*) FROM
    `example_project.staging.orders_duplicate_audit_batch006`)
  +
  (SELECT COUNT(*) FROM
    `example_project.staging.orders_quarantine_batch006`)
  +
  (SELECT COUNT(*) FROM
    `example_project.staging.orders_valid_batch006`)
) AS 'Raw rows are not fully accounted for';

ASSERT (
  (SELECT COUNT(*) FROM
    `example_project.mart.fact_orders`) = 6
) AS 'Fact row count unexpected';

ASSERT (
  (SELECT COUNT(*) FROM
    `example_project.mart.fact_orders`)
  =
  (SELECT COUNT(DISTINCT order_id) FROM
    `example_project.mart.fact_orders`)
) AS 'Duplicate order_id in fact';

ASSERT (
  (SELECT gross_sales_vnd FROM
    `example_project.mart.daily_sales`
   WHERE business_date = DATE '2026-12-15') = 540000
) AS 'Completed sales total does not match controlled fixture';
~~~

**Lưu ý:** Với fixture đã biết, số 9/6/540000 là **golden assertions**. Trong production không nên hardcode doanh thu 540000 cho mọi batch: lấy kỳ vọng từ **sealed source manifest/independent reconciliation logic**, so sánh với tolerance có phê duyệt và điều tra chênh lệch. Query scalar phải đảm bảo **đúng một dòng cho khóa ngày**, nếu không có thể lỗi/NULL; vì vậy hãy thêm gate `mart row count và unique business_date`.

### 14.2. Những gate quan trọng khác

- Không có **payload conflict** theo event_id.
- Count delta phải được giải thích bằng **duplicate và quarantine**.
- **Quarantine theo reason** không vượt budget hoặc có owner approval.
- Fact không có **orphan key** và mỗi fact chỉ join tới **một** dimension record phù hợp.
- **No out-of-scope change:** không ghi đè ngày/tenant khác batch.
- Mart đúng **grain**, đúng **completed count**, đúng **gross sales** và đúng **source version**.
- Lineage và audit ghi **input files, job IDs, SQL/dbt commit, output version**, không chỉ “PASS”.

Để tránh **race** giữa check và publish, nên xây vào **staging release có version**, chạy tests trên đúng phiên bản đó rồi publish bằng cơ chế transaction/pointer phù hợp nền tảng. Không giả định một script gồm nhiều câu lệnh luôn có transaction nguyên tử xuyên GCS, BigQuery, API và dashboard.

## 15. Phạm vi batch, backfill và dữ liệu đến muộn

### 15.1. Đừng lẫn ngày nghiệp vụ với ngày nạp

Một file được công bố ngày **2026-12-16** vẫn có thể chứa đơn thuộc **business_date=2026-12-15**. Nếu kiểm tra staging bằng `DATE(loaded_at_utc)` còn mart theo `business_date`, bạn có thể so hai ngày khác nhau.

| Thời điểm | Ý nghĩa | Dùng cho |
|---|---|---|
| **business_date** | Ngày đơn được ghi nhận theo quy tắc nghiệp vụ | Grain của daily_sales |
| **source_published_at** | Lúc hệ nguồn hoàn tất batch | Tính độ trễ nguồn |
| **loaded_at_utc** | Lúc BigQuery nhận dữ liệu | Theo dõi ingest và retry |
| **processed_at_utc** | Lúc staging/fact được tính xong | Pipeline freshness |
| **published_at_utc** | Lúc mart có thể phục vụ consumer | Serving SLO |
| **data_as_of / cutoff** | Mốc dữ liệu nguồn đã bao phủ theo cam kết | So snapshot giữa các tầng |

Tất cả timestamp vận hành nên lưu **UTC**. Chuyển sang **Asia/Ho_Chi_Minh** khi tính ngày nghiệp vụ nếu nguồn mang timestamp. Fixture của bài **đã có business_date**, nên không tự giả định giờ đặt hàng.

### 15.2. Re-run và idempotency

Với cùng `batch-006` và cùng GCS manifest:

- Nạp lại không được cộng thêm 9 dòng vào một bảng raw lịch sử mà không phân biệt `load_run_id`; nếu dùng append, phải thiết kế **idempotent batch key** và cách chọn phiên bản.
- Không để E105 xuất hiện thành hai đơn trong fact.
- Không cộng **540.000 VND** hai lần khi mart được rebuild hoặc MERGE.
- Kết quả `fact count=6`, `gross_sales=540000` phải ổn định sau retry không thay đổi nguồn.
- Nếu file nguồn có **generation mới**, coi đó là **source revision**; quyết định replace/backfill, không tự xem là retry y hệt.

Trong production, có thể dùng **MERGE theo khóa và source_version**, partition replacement có predicate, hoặc **staging-to-publish**. Không dùng `WHEN NOT MATCHED BY SOURCE THEN DELETE` trên một incremental batch chưa chứa toàn bộ order còn hoạt động.

### 15.3. Late events và sửa số liệu

Một đơn hoàn tất đến muộn hoặc refund được cập nhật sau khi daily mart phát hành có thể làm thay đổi doanh thu của **ngày cũ**. Hãy:

1. Ghi rõ **late-event policy** và cửa sổ backfill.
2. Tính lại các **partition ngày thực sự chịu ảnh hưởng**.
3. Lưu `source_version`, `mart_revision`, reason và run ID.
4. Chạy lại đối soát count/key/SUM và FK trên **tập dữ liệu đã điều chỉnh**.
5. Thông báo consumer khi một chỉ số đã công bố được sửa.

Không buộc số mart của revision mới bằng revision cũ nếu nguồn hợp lệ đã thay đổi; phải đối chiếu **delta nghiệp vụ có chứng cứ**.

## 16. Tự động hóa bằng dbt và kiểm tra SQL

### 16.1. dbt kiểm tra schema/khóa

Trong dự án dbt chạy trên BigQuery, có thể khai báo test cho fact và dimension. Ví dụ YAML sau chỉ là **một phần của schema.yml minh họa**, tên model phải phù hợp dự án:

~~~yaml
version: 2
models:
  - name: fact_orders
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique
      - name: customer_id
        data_tests:
          - not_null
          - relationships:
              to: ref('dim_customer')
              field: customer_id
      - name: product_id
        data_tests:
          - not_null
          - relationships:
              to: ref('dim_product')
              field: product_id
      - name: amount_vnd
        data_tests:
          - not_null

  - name: daily_sales
    columns:
      - name: business_date
        data_tests:
          - not_null
          - unique
      - name: gross_sales_vnd
        data_tests:
          - not_null
~~~

Cú pháp truyền arguments cho test `relationships` có thể khác theo phiên bản dbt Core/adapter; phải kiểm tra dự án thật. **relationships** thông thường kiểm tra FK có mặt, nhưng không chứng minh dimension **không trùng natural key** hoặc tổng tiền đúng. Cần test riêng **dimension uniqueness, COUNT và semantic metric**.

### 16.2. dbt singular test cho revenue reconciliation

Một **singular test** trả về các dòng **vi phạm**, thay vì trả một bảng metric rồi coi chạy thành công là PASS:

~~~sql
-- tests/assert_daily_sales_reconciles.sql
WITH expected AS (
  SELECT
    business_date,
    COUNTIF(status = 'completed') AS completed_orders,
    SUM(IF(status = 'completed', amount_vnd, 0))
      AS expected_gross_sales_vnd
  FROM {{ ref('fact_orders') }}
  GROUP BY business_date
),
actual AS (
  SELECT
    business_date,
    completed_order_count,
    gross_sales_vnd
  FROM {{ ref('daily_sales') }}
)
SELECT
  COALESCE(e.business_date, a.business_date) AS business_date,
  e.completed_orders,
  a.completed_order_count,
  e.expected_gross_sales_vnd,
  a.gross_sales_vnd
FROM expected AS e
FULL OUTER JOIN actual AS a
  ON e.business_date = a.business_date
WHERE
  e.business_date IS NULL
  OR a.business_date IS NULL
  OR e.completed_orders IS DISTINCT FROM a.completed_order_count
  OR e.expected_gross_sales_vnd IS DISTINCT FROM a.gross_sales_vnd;
~~~

**Expected:** test trả **0 dòng**. Test phải chạy trên **cùng release** của fact và mart; nếu fact vừa update nhưng mart chưa build, có thể thấy mismatch tạm thời không phản ánh lỗi logic. Dùng đúng schema CI/staging và chỉ publish khi các model đã cùng version.

### 16.3. Các tầng test không thay thế nhau

| Cấp test | Ví dụ | Bắt lỗi gì? |
|---|---|---|
| **Unit/fixture** | 9 → 1 + 2 + 6, sales 540.000 | Logic dedup/quarantine/aggregation |
| **Contract** | Kiểu NUMERIC, status enum, key not_null | Schema/validation |
| **Referential integrity** | Không orphan, exact one match | Fact–dimension |
| **Integration** | GCS manifest → BigQuery load → fact/mart | Truyền file, quyền, format, job |
| **Semantic** | Pending/refunded không cộng gross sales | Công thức nghiệp vụ |
| **Release/operational** | Batch version, freshness, retry và no out-of-scope write | Độ tin cậy DataOps |

Không chỉ chạy `dbt build` thành công rồi báo đối soát đạt: **kết quả SQL/quality và các file GCS cần được kiểm chứng độc lập**.

## 17. Orchestration: chuyển đối soát thành một bước triển khai

### 17.1. Pipeline có bước chặn rõ ràng

~~~mermaid
flowchart TD
    A["Cloud Storage: manifest sealed"] --> B["Verify objects/generation"]
    B --> C["Load GCS → BigQuery raw"]
    C --> D["Verify raw count and schema"]
    D --> E["Detect duplicate/conflict"]
    E --> F["Validate + quarantine + FK"]
    F --> G["Build fact + daily mart in staging"]
    G --> H["Count/key/revenue/fact-dim tests"]
    H --> I{"PASS/approved exceptions?"}
    I -- "No" --> X["Do not publish; alert owner"]
    I -- "Yes" --> J["Publish approved release"]
    J --> K["Post-publish checks + audit"]
~~~

Orchestrator có thể là **Cloud Composer (Airflow)** hoặc **Workflows**; compute có thể là BigQuery jobs, Dataflow hoặc Dataproc Spark. Mục đích của DAG không phải chỉ xâu chuỗi task, mà còn **ghi quyết định quality gate và tránh phát hành sai**.

Một bảng trách nhiệm:

| Bước | Output/bằng chứng | Điều kiện tiếp tục |
|---|---|---|
| Check source manifest | File list, generation, hash/size, owner | Manifest sealed và đầy đủ |
| Ingest | BigQuery job ID, accepted/rejected parser rows | Count GCS–raw đúng hoặc đã giải thích |
| Dedup | Exact duplicate audit, conflict list | **0 conflict** chưa giải quyết |
| Validation | Accepted/quarantine và reason | Reject trong ngân sách được duyệt |
| Fact build | Version, order key/grain | Unique keys và FK hợp lệ |
| Mart build | Completed counts, gross_sales per date | Semantic reconciliation đạt |
| Release | Commit/snapshot ID, publish timestamp | Được phê duyệt sau tất cả checks |
| Monitoring | Freshness, row/amount drift, query errors | Alert tới owner nếu bất thường |

### 17.2. Ưu tiên staging trước publish

Đối với GCS/batch có rủi ro cao, hạn chế viết trực tiếp bảng mart đang phục vụ. Thay vào đó:

1. Tạo **staging output theo run_id**, không cho consumer đọc.
2. Chạy đầy đủ assertion và lưu **run manifest**.
3. Ghi nhận **pre-publish version** để có kế hoạch rollback.
4. Publish bằng **BigQuery transaction/atomic replacement, view/pointer switch hoặc cơ chế được hỗ trợ** tùy thiết kế.
5. Chạy smoke test sau publish và giữ audit.

Nếu đồng thời cập nhật fact, dim và aggregate, không nên mặc định **ba câu CREATE OR REPLACE** là một transaction nguyên tử; consumer có thể thấy phiên bản lai. Một cách phòng ngừa là gắn **release_id đồng nhất** và publish qua governed views sau khi tất cả asset được kiểm chứng.

## 18. Bảo mật, quyền truy cập và quản trị dữ liệu

### 18.1. Phân tách danh tính

| Workload | Quyền nên có | Không nên có mặc định |
|---|---|---|
| **GCS file producer** | Ghi đúng landing prefix của hệ nguồn | Xóa mart hoặc đổi policy BigQuery |
| **BigQuery loader** | Đọc source GCS, load vào staging test/production đúng scope | DROP mọi dataset, đọc bucket không liên quan |
| **Spark/Dataflow transform** | Đọc đúng source và ghi bảng staging/curated thuộc domain | Đọc tất cả PII của tổ chức |
| **dbt model job** | Đọc staging/dim, ghi bảng model được quản lý | Sửa GCS raw ngoài phạm vi |
| **Reconciliation job** | Đọc metric/key và ghi audit registry | Sửa chính dữ liệu đang kiểm tra để làm PASS |
| **BI consumer** | SELECT governed mart/semantic view | SELECT raw/quarantine nhạy cảm, DELETE |

Thực thi quyền ở **GCS IAM** và **BigQuery dataset/table/view policy**; nếu job đọc file trực tiếp từ GCS, policy SQL ở BigQuery không thay thế quyền storage. Quarantine có thể chứa record sai có PII, nên cần **mã hóa, redaction, role riêng và retention**.

### 18.2. Thống nhất khu vực xử lý

Khi dùng BigQuery và GCS, thiết kế cần xét **location compatibility**, vùng lưu trữ, băng thông/egress và các điều kiện hỗ trợ load/external table thực tế của tổ chức. Không giả định một bucket ở vùng bất kỳ dùng được với mọi BigQuery dataset mà không có ràng buộc hoặc chi phí.

### 18.3. Không ghi payload nhạy cảm vào log đối soát

Log thường chỉ cần **run_id, asset, lỗi, counts, hashed/tokenized keys, source_uri đã xử lý an toàn và bằng chứng truy vết**. Với sự cố cần xem dòng chi tiết, dùng một vùng audit có quyền, thời hạn lưu và approval phù hợp; không tải toàn bộ quarantine lên artifact CI công khai.

## 19. Giám sát freshness, độ đầy đủ, sai lệch và chi phí

| SLI/KPI | Định nghĩa gợi ý | Cảnh báo mẫu |
|---|---|---|
| **Manifest completeness** | Số object đã kiểm chứng / số object dự kiến | Missing object/generation |
| **Ingest row coverage** | Raw rows được giải thích / GCS parsed data rows | 9 expected nhưng raw 8 |
| **Duplicate rate** | Duplicate excess / raw rows | Vượt baseline hoặc conflict phát sinh |
| **Quarantine rate** | Quarantine rows / dedup rows | Có reject không nằm trong budget |
| **Business-key uniqueness** | Fact distinct order_id / fact rows | Khác 1 với grain one-order |
| **FK coverage** | Fact có đúng 1 match dimension / tất cả fact | Một hoặc nhiều orphan/multiple match |
| **Revenue reconciliation delta** | Mart gross − fact completed gross | Khác 0 ngoài tolerance đã duyệt |
| **Freshness lag** | Published_at − source data_as_of | Vượt data product SLO |
| **Cost/bytes scanned** | BigQuery bytes processed, runtime, GCS transfer | Tăng bất thường so cùng workload |
| **Re-run parity** | Tỷ lệ chạy lại cùng manifest ra cùng kết quả | Retry tạo bản ghi hoặc tiền trùng |

Ví dụ **quarantine rate = 2/8 = 25%** trên tập deduplicated, còn **duplicate rate = 1/9 ≈ 11,11%** trên raw. Đây là tỷ lệ **cao do fixture cố tình chứa lỗi**; không dùng làm ngưỡng production.

### 19.1. Phân biệt PASS kỹ thuật và exception nghiệp vụ

Fixture này chủ động có **hai record quarantine**. Nếu policy của data product yêu cầu **mọi đơn giao dịch phải hợp lệ trước báo cáo**, có thể phải **FAIL release** cho tới khi C999 được làm rõ và amount âm được sửa ở nguồn. Nếu policy cho phép publish tập hợp hợp lệ và đưa dòng lỗi vào một quy trình SLA riêng, có thể **PASS_WITH_APPROVED_REJECTS** khi:

- Đã giải thích đủ 2 record reject bằng event IDs.
- Owner phê duyệt số lượng, lý do và tác động doanh thu.
- Quarantine có hạn xử lý, người phụ trách và theo dõi.
- Consumer biết mart chỉ chứa **accepted records**.

Do đó **“tính đúng 540.000” không đồng nghĩa “được phép phát hành”**. Quyết định publish phải phản ánh completeness SLO và quy định nghiệp vụ, không chỉ con số fixture.

### 19.2. Theo dõi chi phí

Nhiều truy vấn full scan vào raw/fact lớn có thể tốn tài nguyên. Tối ưu bằng:

- **Partition** theo business_date khi hợp lý, **cluster** theo order_id/customer_id nếu truy vấn thực cần.
- Dùng **batch_id + partition predicate** trong query để tránh quét các kỳ khác.
- Lưu metric aggregate/audit đã tính để giảm full scan lặp, nhưng không bỏ bước kiểm chứng khi source version đổi.
- Giám sát BigQuery job metrics và GCS operations, cân nhắc incremental reconciliation theo cửa sổ thay đổi.
- Tránh dùng `COUNT(DISTINCT)` không có mục đích trên bảng cực lớn; chọn chiến lược exact/approx đúng yêu cầu kiểm toán. **Approximate count không thay thế exact audit** khi phải chứng minh không thiếu bản ghi.

## 20. Run manifest đối soát và mẫu báo cáo

### 20.1. Báo cáo kỹ thuật mẫu

~~~yaml
reconciliation_id: rec-batch-006
service: DATA_ENGINEERING
environment: test
business_date: "2026-12-15"
source:
  system: gcs
  batch_id: batch-006
  manifest_version: FROM_VALIDATED_MANIFEST
  object_count: 1
  data_rows: 9
  source_generation: FROM_GCS_METADATA
pipeline:
  bq_load_job_id: FROM_BIGQUERY_JOB
  transform_code_commit: FROM_GIT
  fact_release_id: FROM_COMMIT
  mart_release_id: FROM_COMMIT
counts:
  raw: 9
  distinct_event_ids: 8
  duplicate_excess: 1
  quarantine: 2
  accepted: 6
  fact_rows: 6
  fact_distinct_order_ids: 6
  daily_mart_rows: 1
quarantine_by_reason:
  NEGATIVE_AMOUNT: 1
  MISSING_CUSTOMER_DIM: 1
metrics_vnd:
  raw_all_status_sum: 830000
  accepted_all_status_sum: 740000
  raw_completed_sum: 630000
  fact_completed_sum: 540000
  mart_gross_sales: 540000
validation:
  fixture_math: expected_as_documented
  fact_dim_orphans: EXPECTED_ZERO
  conflicting_duplicates: EXPECTED_ZERO
  tests_executed: false
publish:
  decision: not_evaluated
  approved_by: null
~~~

**Đây là một mẫu mô tả đáp án kỳ vọng, không phải log đã chạy.** Trường `tests_executed: false` và `decision: not_evaluated` phải được cập nhật bởi pipeline thực khi có kết quả, chứ không được tự thay bằng PASS. Phiên bản dữ liệu, GCS generation, job ID, code commit, approve record phải là giá trị từ công cụ vận hành.

### 20.2. Mismatch log nên có gì?

| Trường | Mục đích |
|---|---|
| run_id / batch_id | Scope lần chạy |
| source_file / generation / row_no | Truy lại dòng GCS |
| event_id / order_id (được bảo vệ) | Tìm record lệch |
| stage / check_id | Ví dụ GCS_TO_RAW_COUNT hoặc FACT_DIM_FK |
| expected / observed | Số liệu hoặc giá trị đối chiếu |
| reason / classification | duplicate, orphan, invalid, missing, join_multiplication |
| input_version / output_version | Tránh so nhầm hai snapshot |
| owner / status / verified_at | Theo dõi tới khi đóng |

Không chỉ ghi danh sách “FAIL” chung: cần **khóa lệch** để làm rõ dữ liệu bị mất, bị nhân bản hay bị loại theo policy.

## 21. Runbook khi count, key hoặc revenue lệch

~~~mermaid
flowchart TD
    A["Quality gate FAIL"] --> B["Dừng publish / giữ staging release"]
    B --> C["Xác nhận manifest và snapshot/version"]
    C --> D{"Sai khác xuất hiện từ đâu?"}
    D -- "GCS → raw" --> E["Kiểm tra parser, URI, generation, load job"]
    D -- "Raw → valid" --> F["Xem duplicate/conflict và quarantine"]
    D -- "Valid → fact" --> G["Anti-join keys, MERGE và idempotency"]
    D -- "Fact → mart" --> H["Check grain, status, JOIN cardinality, SUM"]
    E --> I["Sửa nguyên nhân + tái xử lý cô lập"]
    F --> I
    G --> I
    H --> I
    I --> J["Rerun reconciliation theo cùng version"]
    J --> K{"Đạt gate và approval?"}
    K -- "Không" --> B
    K -- "Có" --> L["Publish + ghi audit"]
~~~

**Bước 1 — Bảo toàn bằng chứng.** Giữ input manifest, BigQuery job ID, logs, các bảng staging theo run ID, model version và query đối soát. Không xóa dữ liệu có thể dùng để tái lập lỗi nếu policy cho phép giữ.

**Bước 2 — Khoanh vùng bước sai đầu tiên.** Nếu GCS dự kiến 9 và raw 8, bắt đầu ở parser/load, không vội sửa dbt. Nếu raw 9, valid 6 có quarantine đúng nhưng fact 5, kiểm tra key-level anti-join và MERGE. Nếu fact 6 mà mart 610.000, kiểm tra status filter, join và việc duplicate dimension.

**Bước 3 — Kiểm tra sự kiện nghiệp vụ.** Refund và pending có thể khiến total amount và gross sales khác nhau. Nếu doanh thu lệch, xác nhận metric definition trước khi tăng/giảm amount để ép pass.

**Bước 4 — Phục hồi trong vùng cô lập.** Tái xử lý từ manifest cố định; nếu có writer khác, dùng staging/release version để không ghi đè thay đổi hợp lệ. Khi khôi phục từ snapshot/backup, chú ý những quyết định xóa/sửa theo privacy/retention đã có hiệu lực.

**Bước 5 — Chạy lại đủ gate.** Count, duplicate, quarantine, accepted set, fact uniqueness, FK và revenue reconciliation. Chỉ publish khi phù hợp policy và có approval cho reject/variance.

**Bước 6 — Ngăn tái diễn.** Bổ sung fixture, tests, alert, ownership và retry policy. Đo **MTTD/MTTR** theo incident và kiểm tra consumer đã nhận bản báo cáo sai hay chưa.

### 21.1. Các cách “sửa nhanh” nguy hiểm

- **Bỏ luôn dòng không tìm thấy dimension mà không báo quarantine:** làm count giảm âm thầm.
- **JOIN dim theo natural key không kiểm uniqueness/hiệu lực:** nhân dòng và tiền.
- **CAST lỗi thành 0 hoặc COALESCE tùy tiện:** thay đổi số tiền/ý nghĩa nghiệp vụ.
- **Dùng approximate SUM hoặc FLOAT64 cho tiền:** dễ tạo sai lệch không được kiểm toán.
- **Tự thay gross_sales bằng tổng raw:** đưa duplicate, pending, refunded và orphan vào chỉ số.
- **FULL OVERWRITE mart trên production sau một lỗi batch:** có thể xóa lịch sử các ngày khác.
- **Tắt quality gate để DAG xanh:** che vấn đề ở hệ phục vụ downstream.

## 22. Bài thực hành: đối soát GCS, staging và mart

### 22.1. Đề bài

Bạn phụ trách pipeline **Cloud Storage → BigQuery staging → mart.fact_orders + dimension → mart.daily_sales**. Dùng **đúng CSV 9 dòng và hai dimension ở mục 5**, contract ở mục 4, và chỉ xử lý batch `batch-006` cho ngày `2026-12-15`. Mọi dữ liệu là nhân tạo.

Yêu cầu vận hành giả định:

- File GCS đã được producer chốt, nhưng người học phải nêu cách **xác minh manifest và generation**.
- Một order cần tồn tại **đúng một dòng trong fact**.
- Event ID trùng với cùng payload là duplicate có thể loại, còn payload conflict là lỗi nghiêm trọng.
- Khóa customer/product phải tồn tại và active trong dimension; không tự thay C999 bằng C1.
- Amount phải là số nguyên VND không âm; status pending/refunded hợp lệ nhưng không tính gross sales.
- Bảng daily_sales group theo **business_date đã cho**, không theo thời điểm nạp.

### 22.2. Nhiệm vụ

1. Mô tả các bước kiểm tra GCS manifest, BigQuery load job, batch ID và provenance.
2. Viết SQL tính `raw_rows, distinct_event_id, distinct_order_id, SUM(all amount), SUM(completed amount)`.
3. Phát hiện bản trùng **E105**; phân biệt exact duplicate với conflict.
4. Xác định **hai event quarantine và lý do**, rồi tính accepted rows.
5. Tạo fact một dòng/order; xác minh `COUNT(*) = COUNT(DISTINCT order_id)` và tập key chính xác.
6. Kiểm tra `dim_customer` và `dim_product` duy nhất, không orphan, và **mỗi fact có chính xác một match**.
7. Tính gross sales theo completed và reconcile với daily mart; nêu vì sao raw 9/fact 6/mart 1 là hợp lệ.
8. Nếu vô tình có hai dim_customer rows C1, hãy tính doanh thu **sau JOIN sai** rồi đề xuất assertion phát hiện.
9. Viết một quality gate có **phương trình bảo toàn**, khác biệt theo ID, lý do reject và quyết định publish.
10. Thiết kế retry/backfill khi GCS cùng URI nhưng khác generation và nêu vì sao không thể coi đây là một lần chạy lại y hệt.

### 22.3. Gợi ý tự đối chiếu

**Số hàng và khóa:** raw **9**; distinct event ID **8**; duplicate excess **1**; quarantine **2** gồm E106/C999 và E108/−20.000 VND; accepted **6**; fact **6 dòng/6 order IDs duy nhất**; daily mart **1 dòng**.

**Tổng tiền:**

- Raw tất cả status: **830.000 VND**.
- Raw completed chưa dedup: **630.000 VND**.
- Sau dedup, tổng completed: **590.000 VND**.
- Loại amount âm và orphan: completed gross **540.000 VND**.
- Fact tổng mọi status **740.000 VND**, fact completed **4 đơn / 540.000 VND**.
- Mart ngày **2026-12-15**: accepted_orders_all_statuses **6**, completed_order_count **4**, gross_sales_vnd **540.000**, all_status_amount_vnd **740.000**.

**FK:** fact không có C999, customer keys C1/C2/C3 và product keys P1/P2/P3 đều tồn tại, mỗi key chỉ khớp một dimension row. **Nếu C1 bị nhân đôi trong dim_customer**, một JOIN thiếu kiểm uniqueness làm số doanh thu completed tăng thêm amount O101 **120.000**, lên **660.000 VND**; đây là ví dụ chứng minh **FK coverage riêng không đủ**.

**Chính sách publish:** Fixture có 2 dòng reject cố ý. Một gate có thể ghi kết quả phép tính đúng nhưng vẫn yêu cầu **owner approval** trước publish nếu completeness policy không cho phép bỏ hai dòng. Không tự kết luận PASS chỉ vì ra đúng 540.000.

## 23. Checklist áp dụng vào pipeline DataOps

Trước khi cho phép một batch đi từ Cloud Storage tới mart:

- [ ] GCS prefix/file list/generation đã được kiểm kê và manifest **sealed có bằng chứng**.
- [ ] Nêu đúng **schema version, batch_id, business_date, timezone, cutoff và source version**.
- [ ] Có số **data rows** từ parser, không dùng số object hoặc newline đếm tùy tiện.
- [ ] BigQuery load giữ **source_uri, row_no, batch_id, job_id** hoặc metadata truy vết tương đương.
- [ ] So `raw count` với GCS theo cùng snapshot, kiểm tra số parser-rejected records.
- [ ] Detect exact duplicate và conflicting duplicate; không chọn record khác payload tùy ý.
- [ ] Quarantine có **event ID, reason, amount, owner và SLA**, không xóa âm thầm.
- [ ] Đảm bảo phương trình **raw = duplicate + quarantine + accepted** với nhóm không chồng lấn.
- [ ] Fact có grain/business key đúng, không thiếu hay dư `order_id` theo accepted.
- [ ] Dimension không có key trùng ngoài hợp đồng SCD; kiểm tra **zero orphan và exact-one-match**.
- [ ] Tổng tiền dùng **NUMERIC**, đơn vị VND và chỉ số gross sales loại pending/refunded.
- [ ] Mart aggregate được so bằng **count/metric theo group key**, không ép row count với fact.
- [ ] Có đối soát **SUM theo từng bước** và key-level diff; không chỉ một tổng cuối.
- [ ] Snapshot/manifest và code/registry/target release version được ghi vào audit.
- [ ] Test trong CI và quality gate có cơ chế **fail closed** khi thiếu metadata/chứng cứ bắt buộc.
- [ ] Retry/backfill **idempotent**, không nhân bản doanh thu hoặc ghi đè ngoài partition.
- [ ] Quyền GCS và BigQuery đúng vai trò; quarantine/log được bảo vệ.
- [ ] Có monitoring freshness, reject, duplicate, FK, metric drift, chi phí và cảnh báo theo owner.
- [ ] Publish chỉ sau khi gate đạt và các ngoại lệ được người có quyền phê duyệt.

## 24. Tổng kết

**Đối soát Cloud Storage với staging và mart** là kiểm tra **bản ghi đi qua từng ranh giới như thế nào**, không chỉ so hai bảng có cùng số dòng. Một batch có thể hợp lệ khi **9 dòng raw → 1 duplicate + 2 quarantine + 6 fact**, trong khi daily mart chỉ có **1 dòng**; điểm quyết định là có đủ **khóa, lý do, phiên bản và phép tính giải thích**, và fact vẫn gắn đúng dimension.

Trong bài thực hành, **gross sales completed hợp lệ là 540.000 VND**; sự chênh so với raw completed 630.000 được giải thích bởi duplicate 40.000, dòng âm −20.000 và orphan 70.000. Một lỗi dimension duplicate còn có thể làm JOIN nhân doanh thu lên **660.000 VND** dù fact vẫn sáu dòng, cho thấy phải kiểm tra **cả foreign-key coverage lẫn join cardinality**.

Với hệ thống **Google Cloud, BigQuery, Spark/dbt và DataOps**, quy trình đáng tin cậy là **chốt GCS manifest → nạp staging có provenance → dedup/validate và giữ quarantine → xây fact/dimension/mart đúng grain → reconcile count/key/SUM/FK → quality gate → publish versioned → theo dõi và có runbook khôi phục**. Đó là cách chuyển những con số đối soát thành bằng chứng kỹ thuật có thể tái lập, kiểm toán và tin cậy trong vận hành.
