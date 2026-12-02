# MaxCompute cho kho dữ liệu và xử lý theo lô trên Alibaba Cloud

## 1. Bài toán thực tế: từ giao dịch hằng ngày đến báo cáo T+1

Nền tảng Orders có dữ liệu giao dịch trong ApsaraDB RDS/PolarDB, sự kiện thanh toán trong ứng dụng trên ACK, file nhật ký trên Object Storage Service (OSS) và yêu cầu báo cáo doanh thu theo ngày, merchant, sản phẩm và kênh bán. Nhóm vận hành muốn có báo cáo **T+1** vào 07:00 sáng: dữ liệu nghiệp vụ ngày T đã được nạp, làm sạch, khử trùng và tổng hợp trước giờ mở dashboard. Một câu truy vấn báo cáo quét hàng trăm triệu records không nên làm nghẽn primary database đang xử lý checkout.

**Alibaba Cloud MaxCompute (ODPS)** là nền tảng xử lý dữ liệu phân tán, managed, phù hợp xây dựng **data warehouse**, thực thi **SQL phân tích theo lô**, xử lý dữ liệu lớn và lưu dữ liệu bảng. Thay vì tự vận hành Hadoop/Spark clusters cho mọi job, đội dữ liệu tạo **project**, **tables/partitions** và gửi **SQL jobs** tới MaxCompute. Dữ liệu có thể đến từ RDS/MySQL, OSS, logs, DataWorks Data Integration và các nguồn khác; lịch chạy, phụ thuộc và cảnh báo được tổ chức bằng DataWorks hoặc công cụ điều phối phù hợp.

Trong chương **Nền tảng dữ liệu và phân tích** thuộc module **CLOUD_PROVIDERS_ALIBABA**, bài này liên hệ MaxCompute với xây dựng/vận hành ứng dụng Alibaba Cloud: VPC, RAM, OSS, ECS/ACK, RDS/PolarDB, DataWorks, Hologres, bảo mật, giám sát, mở rộng và kiểm soát chi phí.

### 1.1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vị trí MaxCompute trong kiến trúc warehouse/lakehouse và phân biệt với RDS, Hologres, EMR, Flink, OSS.
2. Hiểu **project**, internal/external tables, partitions, lifecycle, distributed SQL jobs và compute quota.
3. Thiết kế mô hình phân lớp **ODS → DWD → DWS → ADS**, nguồn chuẩn, grain, keys và hợp đồng thời gian.
4. Nạp dữ liệu theo lô qua **DataWorks Data Integration**, **Tunnel** hoặc OSS external tables phù hợp.
5. Viết MaxCompute SQL cho partitioned tables, `INSERT INTO`, `INSERT OVERWRITE`, `ROW_NUMBER`, `GROUP BY` và kiểm thử đối soát.
6. Lập lịch **T+1** dựa trên `bizdate`, mô hình DAG phụ thuộc, xử lý late events và backfill idempotent.
7. Tối ưu bằng partition pruning, đúng loại join, phân bố dữ liệu và tài nguyên tính toán; tránh quét toàn bảng.
8. Thiết kế phân quyền RAM/MaxCompute/DataWorks, bảo vệ PII, lifecycle, backup và truy vết.
9. Giám sát lỗi batch jobs, SLA dữ liệu, billing compute/storage/download và thực hiện lab end-to-end.

**Điểm cần nhớ:** MaxCompute là **engine xử lý phân tích**; không tự biến dữ liệu thành báo cáo đúng chỉ vì `SELECT` chạy thành công. Chất lượng dữ liệu, grain, thứ tự workflow, quy tắc khử trùng, lịch sử thay đổi và định nghĩa doanh thu là trách nhiệm thiết kế của đội dữ liệu.

## 2. Chọn MaxCompute khi nào? Phân biệt kho dữ liệu với hệ thống OLTP

| Dịch vụ | Vai trò chính | Điểm mạnh | Không nên dùng thay thế |
| --- | --- | --- | --- |
| **MaxCompute** | Warehouse/lakehouse compute; SQL batch trên dữ liệu lớn | Managed distributed SQL, partition, storage/compute tách biệt | Transaction per request dưới vài ms như checkout |
| **RDS/PolarDB** | Database quan hệ giao dịch (OLTP) | ACID, index/transaction, cập nhật từng bản ghi | Quét lịch sử khổng lồ bằng query báo cáo nặng trên primary |
| **OSS** | Object storage, data lake/raw files | Lưu file/log/parquet/images bền vững, storage classes | Thực thi trực tiếp JOIN/GROUP BY nghiệp vụ |
| **DataWorks** | Data integration, development, scheduling, governance | DAG dependencies, sync jobs, tham số lịch, vận hành | Thay thế engine SQL MaxCompute bằng bản thân scheduler |
| **Hologres** | Realtime/interactive analytics, serving | Truy vấn tương tác độ trễ thấp, có thể phục vụ BI/dashboard | Thực thi mọi ETL T+1 chỉ để đạt latency rất thấp |
| **EMR** | Managed big-data ecosystem | Spark/Hive/OSS/compute linh hoạt | Chọn mặc định khi chỉ cần SQL batch trên MaxCompute |
| **Realtime Compute for Apache Flink** | Streaming/real-time transformations | Event-time/windowing và cập nhật liên tục | Batch warehouse T+1 đơn giản nếu chưa cần realtime |

**Kết hợp thực tế:** dữ liệu giao dịch được **ghi vào RDS/PolarDB**, đồng bộ bản sao thay đổi sang **MaxCompute**, tính `dws_sales_day` bằng SQL batch, sau đó xuất sang **Hologres/BI** nếu dashboard yêu cầu query tương tác. Phân tích đọc trên warehouse không phải đọc trực tiếp primary OLTP.

### 2.1. T+1 khác realtime thế nào?

Giả sử lúc 02:00 ngày **29/11/2026** workflow tổng hợp dữ liệu ngày **28/11/2026**:

```text
Ngày nghiệp vụ (T): 2026-11-28
Thời điểm scheduler (T+1): 2026-11-29 02:00
Partition được xử lý: ds='20261128'
Thời điểm dashboard mong muốn: 2026-11-29 07:00
```

T+1 mô tả **độ tươi dữ liệu** theo lịch ngày, không có nghĩa chạy job vào buổi sáng sẽ tự lấy đúng ngày nếu dùng `CURRENT_DATE`. Scheduler có thể trễ, chạy lại hoặc backfill; **business date phải là tham số cụ thể**, không phụ thuộc đồng hồ của execution node.

### 2.2. Mục tiêu đúng dữ liệu và SLA

Một job `Succeeded` chỉ xác nhận engine không lỗi; vẫn có thể chứa record thiếu, doanh thu trùng hoặc ngày lệch timezone. Định nghĩa thêm:

- **Freshness:** partition `ds=20261128` có dữ liệu trước 07:00 sáng.
- **Completeness:** số payment events/đơn hàng khớp số liệu nguồn trong ngưỡng.
- **Uniqueness:** một `payment_id` chỉ đóng góp một khoản doanh thu hợp lệ.
- **Validity:** `paid_amount >= 0`, status và currency hợp lệ.
- **Lineage:** truy được từ `ads` về `dws → dwd → ods → source`.
- **Recovery:** có runbook chạy lại partition và đối soát sau lỗi.

## 3. Kiến trúc MaxCompute: project, SQL engine, storage và compute quotas

```mermaid
flowchart TB
    SRC["RDS/PolarDB, OSS, events, logs"] --> INTEG["DataWorks Data Integration / Tunnel / external tables"]
    INTEG --> ODS["MaxCompute project: ODS partitions"]
    ODS --> SQL["MaxCompute distributed SQL jobs"]
    SQL --> DWD["DWD cleansed facts"]
    DWD --> DWS["DWS aggregates"]
    DWS --> ADS["ADS reporting data"]
    ADS --> OUT["BI / Hologres / controlled export"]
    WORK["DataWorks scheduler and dependency DAG"] -. "orchestrates" .-> INTEG
    WORK -. "orchestrates" .-> SQL
    POLICY["RAM + project ACL/policy + LabelSecurity + audit"] -. "controls" .-> ODS
```

### 3.1. MaxCompute project là gì?

**Project** là không gian logic cơ bản để quản lý bảng, dữ liệu, users/roles, jobs, configuration, compute/storage và chi phí. Project không đồng nghĩa **DataWorks workspace**: DataWorks workspace dùng để phát triển/phối hợp/schedule, trong khi MaxCompute project là môi trường engine và data assets thực.

Ví dụ tên logic:

```text
Project:     orders_warehouse_dev
Workspace:   orders_analytics_dev (DataWorks, liên kết project)
Tables:      ods_payment_events, dwd_paid_payment_day,
             dws_merchant_sales_day, ads_revenue_dashboard
Partitions:  ds='20261128', ds='20261129', ...
```

Tên là minh họa; project/region thật phải do tổ chức cấp. Với production, tách dev/test/prod hoặc dùng môi trường được cấu hình cô lập; không cho developer thao tác `DROP TABLE` trên project prod chỉ vì có quyền trong DataWorks dev.

### 3.2. Tách compute–storage

MaxCompute lưu dữ liệu dạng bảng được tối ưu cho phân tích, có định dạng columnar/compression và distributed storage do nền tảng quản lý. Compute chạy job riêng, có **quota/resource group**, billing theo phương thức mua. Tài liệu storage tháng 09/2026 mô tả dữ liệu nội bộ có **ba replicas mặc định** và tỷ lệ nén tham khảo khoảng **6,5 lần**; tỷ lệ thật phụ thuộc dữ liệu, không được dùng làm cam kết bill chính xác.

**Không có ECS node do người học tự SSH vào để gắn ổ cứng cho mỗi bảng.** Tuy nhiên cần tính quota, concurrency, storage retention và giới hạn scan vì một câu SQL vẫn có thể chiếm tài nguyên và phát sinh chi phí lớn.

### 3.3. Đơn vị khái niệm

| Thành phần | Ý nghĩa | Câu hỏi khi thiết kế |
| --- | --- | --- |
| **Project** | Workspace engine cho data assets/quyền | Ai sở hữu? Dev hay prod? |
| **Internal table** | Dữ liệu lưu nội bộ MaxCompute | Cần tốc độ/optimize SQL thường xuyên? |
| **External table** | Metadata map dữ liệu ngoài, ví dụ OSS | Có đủ quyền OSS/Region, format, schema? |
| **Partition** | Phân vùng logic theo `ds`, `hour`, `region`... | Query có filter để prune? |
| **Instance/job** | Một lần thực thi SQL/MapReduce/Spark... | Thành công? duration? data quality? |
| **Quota** | Tài nguyên compute/concurrency được cấp | SLA batch và phí đáp ứng chưa? |
| **Lifecycle** | Tự thu hồi bảng hoặc partition theo lần thay đổi cuối | Có vi phạm retention/điều tra hay không? |
| **DataWorks task** | Node lập lịch/tích hợp/SQL với dependencies | Chạy ngày nào, upstream đã xong chưa? |

## 4. Xây data warehouse phân lớp ODS, DWD, DWS và ADS

```text
Source RDS/PolarDB payment table       Source OSS payment events
                 \                      /
                  --> ODS (raw/near-raw) 
                           |
                           | cleanse + parse + deduplicate
                           v
                       DWD (atomic fact, stable grain)
                           |
                           | GROUP BY merchant/day
                           v
                       DWS (summary metrics)
                           |
                           | business semantics/report view
                           v
                       ADS (consumption-ready mart)
```

| Layer | Mục đích | Bảng ví dụ | Contract quan trọng |
| --- | --- | --- | --- |
| **ODS** | Nhận dữ liệu nguồn gần nguyên bản, có thông tin batch/event | `ods_payment_events` | Source IDs, ingestion timestamp, schema version |
| **DWD** | Chuẩn hóa, làm sạch, dedup ở grain được xác định | `dwd_paid_payment_day` | Một hàng cho một payment đã xác nhận trong ngày business |
| **DWS** | Tổng hợp số liệu dùng chung theo subject | `dws_merchant_sales_day` | Grain `merchant_id, ds`; định nghĩa GMV rõ |
| **ADS** | Đáp ứng nhu cầu dashboard/report/BI cụ thể | `ads_revenue_dashboard` | Dataset contract, quyền truy cập và SLA |

### 4.1. Grain trước, SQL sau

**Grain** là ý nghĩa của **một hàng**. Nếu DWD chọn grain là một `payment_id` đã thanh toán thành công, duplicate delivery của một event không làm tăng doanh thu. Nếu DWS là `merchant_id × business_date`, mỗi merchant phải có tối đa một hàng cho một ngày.

**Định nghĩa GMV mẫu:** tổng các khoản thanh toán `PAID` theo ngày thanh toán, không tính hoàn tiền trong chính metric này. Refunds phải có fact riêng và net revenue được định nghĩa riêng. Không lấy trạng thái hiện tại của orders từ một bảng snapshot rồi cộng `amount` theo ngày cập nhật, vì order có thể đi qua nhiều trạng thái và bị đếm lặp.

### 4.2. Thời gian sự kiện và ngày partition

Ba loại thời gian:

- **Event time:** `paid_at`/thời điểm giao dịch thực sự xảy ra.
- **Ingestion time:** thời điểm hệ nhận event hoặc nạp vào warehouse.
- **Processing/schedule time:** thời điểm MaxCompute job chạy.

Mô hình T+1 nên dùng `ds` theo **business date đã chuẩn hóa timezone**. Với Việt Nam có thể quy ước `Asia/Ho_Chi_Minh`, nhưng nếu đa Region phải ghi rõ quy tắc chuyển UTC và daylight saving/timezone khác của nguồn; không dùng `substr(timestamp_utc,1,8)` để tính ngày địa phương một cách ngầm định.

### 4.3. Ngữ nghĩa thay đổi của nguồn

Một payment có thể có `CREATED → AUTHORIZED → PAID → REFUNDED`. Nếu ODS nhận nhiều event, DWD cần phân biệt:

- **fact thanh toán thành công:** đóng góp GMV một lần khi PAID (dedup theo payment ID và business date được chuẩn hóa).
- **fact hoàn tiền:** ghi riêng refund ID/event, không ghi đè fact PAID rồi mất dấu nguồn gốc.
- **current payment status snapshot:** chỉ phản ánh trạng thái mới nhất, không dùng thay ledger lịch sử.

Trước khi thiết kế SQL, chốt data contract từ producer: payment ID có toàn cục duy nhất không; late event có thể tới sau mấy ngày; `PAID` có bị hủy/reversed không; tiền tệ nào; `amount` đã thuế/phí chưa.

## 5. Đưa dữ liệu vào MaxCompute theo lô

### 5.1. DataWorks Data Integration cho MySQL/RDS/OSS

**DataWorks Data Integration** là đường phổ biến để nạp dữ liệu từ nhiều nguồn. Với **batch synchronization**, cấu hình source reader/destination writer, cột, filter, partition đích, tài nguyên DataWorks resource group và lịch chạy. Tài liệu tháng 08/2026 mô tả các kiểu **batch, real-time và synchronization solutions**; với bài này chọn **batch T+1**.

Ví dụ:

```text
RDS payment table / event outbox
    -> Data Integration batch reader (select changed rows by watermark)
    -> DataWorks resource group with source network access
    -> MaxCompute writer to ods_payment_events / ds='20261128'
    -> SQL DWD/DWS/ADS jobs on MaxCompute
```

**Không tự coi batch SELECT `updated_at BETWEEN ...` là CDC hoàn chỉnh.** Nó có thể bỏ sót hard deletes, update cùng timestamp, late commit, transaction còn mở hoặc thay đổi khóa. Nếu cần lịch sử chính xác, dùng binlog/CDC solution hoặc source outbox và lưu **source offset/LSN/event ID**. Với batch extract, dùng **high-water mark có overlap + dedup**, đối soát count và log watermark đã commit.

### 5.2. Tunnel để upload/download batch

MaxCompute có **Tunnel** cho import/export. Dùng **standard Tunnel** cho nạp dữ liệu theo lô từ file/lệnh điều khiển (ví dụ odpscmd), còn **Stream Tunnel** phù hợp continuous/microbatch writes. Dữ liệu nạp vào table/partition phải khớp schema/encoding; upload có thể hoàn tất về transport nhưng vẫn cần kiểm tra row count và quality.

**Không dùng Tunnel làm giải pháp SQL query engine**: Tunnel chỉ di chuyển dữ liệu, còn truy vấn `GROUP BY` chạy trong MaxCompute SQL. Export số lượng lớn còn có chi phí download/quota và rủi ro rò rỉ PII.

### 5.3. OSS external tables và import-then-query

Tệp CSV/Parquet/ORC trong **OSS cùng Region** có thể được map bằng external table, hoặc import vào internal table cho các truy vấn lặp lại. External table đọc trực tiếp từ OSS; internal table được MaxCompute tối ưu storage/scan. Tài liệu OSS external tables cập nhật **29/10/2026** khuyến nghị **import vào internal tables** khi cần hiệu năng cho nhiều truy vấn; OSS external tables có giới hạn **một file tối đa 2 GB** đối với các phương án được mô tả.

```text
OSS/raw/payments/ds=20261128/part-0001.parquet
  -> OSS external table (metadata/schema)
  -> SELECT ... -> INSERT OVERWRITE TABLE ods_payment_events
  -> internal table cho SQL batch
```

Phải tạo RAM Role cho MaxCompute truy cập OSS, cấu hình role ARN/endpoint theo tài liệu, kiểm tra data format, đường dẫn `ds=...` và quyền bucket. **Xóa external table không có nghĩa xóa dữ liệu OSS**; nhưng `DROP`/xóa bucket ở OSS vẫn là hành động phá dữ liệu.

### 5.4. Chọn đường nạp theo nguồn

| Nguồn | Cách nạp | Ưu điểm | Cạm bẫy |
| --- | --- | --- | --- |
| RDS/PolarDB bảng giao dịch | Data Integration batch/CDC | Gọn với SQL source, watermark | Trễ commit, hard delete, quyền mạng, DB load |
| OSS CSV/Parquet/ORC | Data Integration/OSS external table/LOAD | Rẻ cho raw files và batch | Schema drift, encoding, small files, cross-region |
| SLS/logs | Data integration/batch export theo connector | Có logs/events | PII và event-time boundaries |
| Queue/EventBridge | Tích hợp qua connector/landing path | Event-driven, có khả năng CDC | Duplicate/out-of-order và số lần giao |
| Local lab file | odpscmd Tunnel | Dễ thử nghiệm | Không dùng file thủ công làm production pipeline |

## 6. Chuẩn bị môi trường: project, quyền, mạng và compute quota

### 6.1. Checklist chuẩn bị

1. Chọn **Region** hỗ trợ MaxCompute, DataWorks và nguồn dữ liệu; với OSS external table ưu tiên **cùng Region**.
2. Tạo project **dev/lab** bằng MaxCompute Console nếu được cấp quyền. Đọc kỹ tác động khi xóa project: thao tác xóa có thể **không khôi phục được dữ liệu**.
3. Cấu hình compute quota/billing phù hợp và giới hạn concurrency/cost budget; đừng dùng quota Production cho lab không kiểm soát.
4. Tạo DataWorks workspace, liên kết project và chọn Data Integration resource group có network connectivity tới RDS/OSS/MaxCompute.
5. Cấp RAM permissions để thao tác console/API và **MaxCompute project roles/ACL** để tạo/đọc/ghi tables; hai tầng **không tự thay nhau**.
6. Chuẩn bị MaxCompute SQL editor (DataWorks ODPS SQL, SQL Analysis, MaxCompute client/Cloud Shell) và cấu hình quyền `CreateTable`, `Select`, `Update/Alter` đúng tài liệu thao tác.
7. Cấu hình SLS/CloudMonitor/DataWorks Operation Center alerts, owner của pipeline, SLA và retention.

### 6.2. Network resource group không phải database connection từ MaxCompute SQL

DataWorks synchronization thường chạy trong **resource group** cần kết nối tới nguồn MySQL trong VPC. Một job SQL MaxCompute sau khi ODS đã có dữ liệu **không nhất thiết** mở network connection trực tiếp tới nguồn. Vì vậy cần tách sự cố:

- Source extractor lỗi do IP whitelist/route/port 3306.
- MaxCompute SQL lỗi do thiếu project permission/table/partition.
- OSS external table lỗi do role ARN/bucket policy/endpoint.

**Không mở public endpoint RDS hoặc whitelist toàn Internet** để sửa lỗi kết nối cho một resource group. Dùng network path, security group và IP range được phép.

## 7. Mô hình partitioned tables cho ví dụ Orders

MaxCompute cho phép tạo **internal tables** với `PARTITIONED BY`. Partition keys **không nên** lặp trong danh sách cột dữ liệu thông thường. Ví dụ dùng ngày `ds=YYYYMMDD` ở cuối:

```sql
-- Chạy trong project lab đúng context; đừng chạy trong project Production.
CREATE TABLE IF NOT EXISTS ods_payment_events (
  payment_id       STRING,
  event_id         STRING,
  order_id         STRING,
  merchant_id      STRING,
  amount           DECIMAL(18,2),
  currency         STRING,
  payment_status   STRING,
  event_ts         STRING,
  ingested_at      STRING
)
PARTITIONED BY (ds STRING)
LIFECYCLE 30;

CREATE TABLE IF NOT EXISTS dwd_paid_payment_day (
  payment_id       STRING,
  order_id         STRING,
  merchant_id      STRING,
  paid_amount      DECIMAL(18,2),
  currency         STRING,
  paid_at          STRING
)
PARTITIONED BY (ds STRING)
LIFECYCLE 365;

CREATE TABLE IF NOT EXISTS dws_merchant_sales_day (
  merchant_id      STRING,
  currency         STRING,
  paid_count       BIGINT,
  gross_amount     DECIMAL(28,2)
)
PARTITIONED BY (ds STRING)
LIFECYCLE 365;

CREATE TABLE IF NOT EXISTS ads_revenue_dashboard (
  merchant_id      STRING,
  currency         STRING,
  paid_count       BIGINT,
  gross_amount     DECIMAL(28,2)
)
PARTITIONED BY (ds STRING)
LIFECYCLE 90;
```

**Dữ liệu là giả lập.** `amount` dùng **DECIMAL**, không dùng `DOUBLE` để cộng số tiền. `currency` được đưa vào grain tổng hợp để tránh cộng VND với USD. `event_ts`/`ingested_at` dùng định dạng **ISO UTC có thứ tự từ điển nhất quán** trong lab; Production nên chuẩn hóa thành kiểu timestamp được hỗ trợ và xử lý timezone rõ ràng. `ds` đại diện ngày thanh toán đã xác thực, không phải tự lấy từ thời điểm job chạy.

### 7.1. Về `LIFECYCLE`

`LIFECYCLE n` quản lý thời hạn dữ liệu: theo tài liệu 09/2026, việc thu hồi dựa trên **LastModifiedTime** của table/partition, tính bằng **ngày**, hệ thống quét định kỳ. Với bảng partition, các partition có thể hết hạn độc lập; một partition được backfill/overwrite có thời điểm cập nhật mới nên **thời gian giữ có thể thay đổi**. Không hiểu `LIFECYCLE 30` là “luôn giữ đúng 30 ngày business dates”.

Chỉ đặt lifecycle theo retention policy đã duyệt và legal hold. Trong Production có thể cần ODS 90 ngày, DWD nhiều năm hoặc archive OSS, tùy ngành/nghiệp vụ. Xóa do lifecycle không phải backup và dữ liệu đã thu hồi không nên được coi là có thể restore bất cứ lúc nào.

### 7.2. Giới hạn partition

Tài liệu CREATE TABLE năm 2026 cho biết MaxCompute hỗ trợ tối đa **sáu cấp partition**, và giới hạn mặc định **60.000 partitions mỗi bảng**, có thể cấu hình theo project. Đây là hạn mức kỹ thuật, **không phải khuyến nghị tạo 60.000 partitions**. Nhiều partitions li ti có thể tăng metadata overhead và job planning.

## 8. Partition pruning và định nghĩa ngày `ds`

**Partition pruning** xảy ra khi SQL có điều kiện `WHERE` cho partition keys, giúp engine bỏ qua partition không cần thiết. Ví dụ đúng:

```sql
-- Tốt: điều kiện trực tiếp trên partition column.
SELECT merchant_id, COUNT(*) AS n
FROM ods_payment_events
WHERE ds = '20261128'
GROUP BY merchant_id;

-- Tốt: đọc hai ngày liên tiếp cho đối soát.
SELECT payment_id, payment_status
FROM ods_payment_events
WHERE ds BETWEEN '20261127' AND '20261128';
```

Ví dụ không nên dùng làm mặc định:

```sql
-- Dễ làm giảm hiệu quả pruning, hoặc bị policy full-scan chặn.
SELECT COUNT(*) FROM ods_payment_events;

-- Lọc trên cột dữ liệu nhưng không có ds, có thể quét nhiều partitions.
SELECT COUNT(*) FROM ods_payment_events WHERE merchant_id='m001';
```

**Không bật `set odps.sql.allow.fullscan=true` đại trà** để bỏ chặn full table scan. Với dữ liệu 3 năm, lọc đúng `ds` giúp giảm đáng kể dữ liệu quét, thời gian tính toán và chi phí theo billing model.

### 8.1. Chọn partition key như thế nào?

| Lựa chọn | Phù hợp | Rủi ro |
| --- | --- | --- |
| `ds=YYYYMMDD` | T+1 daily warehouse, dữ liệu theo ngày | Một ngày quá lớn cần tối ưu file/cluster |
| `ds, hh` | Hourly windows, nhu cầu backfill theo giờ | 24× số ngày; nhiều metadata hơn |
| `ds, region` | Region-driven processing/data sovereignty | Bùng partitions nếu region/tenant phân mảnh |
| `merchant_id` làm partition | **Thường không hợp lý** với hàng triệu merchants | Partition explosion và metadata overhead |
| Không partition | Bảng dimension nhỏ, dữ liệu ít | Table fact lớn bị full scan |

**Không phân vùng theo `order_id` hoặc `user_id` có cardinality cực cao** chỉ để một số query lookup nhanh; MaxCompute không phải OLTP index database. Nếu cần serving point lookup tức thời, dùng Hologres/RDS/Redis theo đặc tính query.

## 9. Dữ liệu mẫu trong ODS và khác biệt INSERT INTO/OVERWRITE

### 9.1. Tạo một partition và nạp sự kiện mẫu

Các câu SQL sau chạy trên **MaxCompute project lab** đã được cấp quyền, không phải SQL của RDS/MySQL. Trước tiên bảo đảm bảng ở mục 7 tồn tại:

```sql
ALTER TABLE ods_payment_events
ADD IF NOT EXISTS PARTITION (ds='20261128');

-- VALUES dùng cho dữ liệu demo nhỏ, không dùng để upload millions of rows.
INSERT INTO TABLE ods_payment_events PARTITION (ds='20261128')
VALUES
 ('p100','e100a','o100','m01',150000.00,'VND','PAID',
  '2026-11-28 09:10:00','2026-11-28 09:10:01'),
 ('p100','e100b','o100','m01',150000.00,'VND','PAID',
  '2026-11-28 09:10:00','2026-11-28 09:11:00'),
 ('p101','e101a','o101','m01',250000.00,'VND','PAID',
  '2026-11-28 12:00:00','2026-11-28 12:00:01'),
 ('p102','e102a','o102','m02', 90000.00,'VND','CREATED',
  '2026-11-28 13:00:00','2026-11-28 13:00:01');

SELECT payment_id, event_id, merchant_id,
       amount, payment_status, ds
FROM ods_payment_events
WHERE ds='20261128'
ORDER BY payment_id, event_id;
```

**Dữ liệu mong đợi:** bốn event rows trong ODS, nhưng **chỉ hai thanh toán PAID khác nhau**: p100 và p101. p100 xuất hiện hai lần để kiểm tra khử trùng; p102 chỉ CREATED nên không được tính doanh thu.

`INSERT INTO` **append** dữ liệu. Nếu chạy lại lệnh demo trên cùng partition mà không cleanup sẽ có **tám rows**, chứ không tự chặn duplicate. Đây là lý do không chọn `INSERT INTO` vô điều kiện cho một batch job cần rerun idempotent. Dữ liệu thật phải có event identity/watermark và unique business keys do pipeline đảm bảo.

### 9.2. Khác biệt `INSERT INTO` và `INSERT OVERWRITE`

| Lệnh | Hiệu quả | Trường hợp thường dùng | Rủi ro |
| --- | --- | --- | --- |
| `INSERT INTO TABLE ... PARTITION (...)` | Ghi nối tiếp vào partition | Append log/event raw theo batch, có dedup downstream | Replay cùng batch làm tăng dữ liệu |
| `INSERT OVERWRITE TABLE ... PARTITION (...)` | **Thay toàn bộ nội dung partition đích** theo SELECT mới | Rebuild DWD/DWS/ADS của đúng business date | Có thể xóa dữ liệu partition cũ nếu input thiếu hoặc SELECT sai |
| `INSERT OVERWRITE TABLE ...` không có partition | Thay toàn bảng không phân vùng | Snapshot nhỏ, có approval | Có thể mất cả dataset |
| `LOAD INTO/OVERWRITE` | Nạp dữ liệu từ external source theo quy tắc LOAD | OSS/external data vào MaxCompute | Tên lệnh và ảnh hưởng dữ liệu khác SQL INSERT |

Tài liệu MaxCompute cập nhật **30/09/2026** xác nhận `INSERT OVERWRITE` thay data của table/partition đích, còn `INSERT INTO` append. **Idempotency** của daily batch chỉ đạt khi **input ổn định**, target partition đúng và toàn bộ downstream được tái tính hoặc thay thế nhất quán. `OVERWRITE` với nguồn trống là một sự cố mất báo cáo, không phải “job chạy lại an toàn”.

### 9.3. Bảo vệ trước OVERWRITE

Trong Production, trước khi overwrite:

1. Chốt source partition đã đến đủ dữ liệu và checksum/count đáp ứng ngưỡng.
2. Xác nhận business date đúng bằng lịch/DataWorks parameter test.
3. Nếu input có thể rỗng vì sự cố, **fail upstream quality gate**, không xuất bảng trống.
4. Có snapshot/recovery strategy (ví dụ staging table và data versioning/backup theo khả năng nền tảng).
5. Ghi metrics trước/sau và audit ai đã chạy job/backfill.

## 10. DWD: làm sạch, khử trùng và tạo payment facts

### 10.1. Quy tắc business của ví dụ

Một hàng DWD = **một `payment_id` thanh toán thành công** trong business date, với `amount >= 0`, currency hợp lệ. Bản event PAID trùng sẽ chỉ đóng góp một hàng theo `ROW_NUMBER`. Dữ liệu refunded/chargeback được mô hình riêng, không âm thầm trừ trong fact paid.

```sql
-- Tính lại đúng partition 28/11/2026; trong DataWorks dùng bizdate.
INSERT OVERWRITE TABLE dwd_paid_payment_day
PARTITION (ds='20261128')
SELECT payment_id,
       order_id,
       merchant_id,
       amount AS paid_amount,
       currency,
       event_ts AS paid_at
FROM (
    SELECT payment_id, event_id, order_id, merchant_id,
           amount, currency, event_ts, ingested_at,
           ROW_NUMBER() OVER (
               PARTITION BY payment_id
               ORDER BY event_ts DESC, ingested_at DESC, event_id DESC
           ) AS rn
    FROM ods_payment_events
    WHERE ds='20261128'
      AND payment_status='PAID'
      AND payment_id IS NOT NULL
      AND merchant_id IS NOT NULL
      AND currency IN ('VND', 'USD')
      AND amount >= 0
) t
WHERE rn=1;

SELECT payment_id, paid_amount, currency
FROM dwd_paid_payment_day
WHERE ds='20261128'
ORDER BY payment_id;
```

**Kết quả mong đợi:** p100 = 150.000 VND, p101 = 250.000 VND, tổng 400.000 VND; không có p102. **Câu SQL là ví dụ trong lab**, chưa xử lý mọi khả năng như một payment cập nhật PAID qua nhiều business dates, correction amount, nhiều currencies đổi giá, refunds, chargebacks hoặc GDPR deletion.

### 10.2. Hai vấn đề dễ bị bỏ sót

**Duplicate do nguồn:** p100 có hai event rows cùng ngày. `ROW_NUMBER` với `ORDER BY` ổn định chọn một hàng. Nhưng nếu `amount` của hai PAID events khác nhau, không chỉ chọn “latest” rồi bỏ qua: cần **business validation** và reconciliation với authoritative payment ledger.

**Late events xuyên ngày:** một event `paid_at=2026-11-28 23:59` có thể được ingested vào **29/11**. Nếu partition `ds` ODS là **ngày ingest**, câu SQL đọc `ds=20261128` sẽ bỏ sót. Ví dụ này **quy ước ODS `ds` là business date**, và ingestion pipeline có thể ghi late event trở lại partition cũ. Nếu hệ thống chọn ODS `ds=ingest_date`, phải thiết kế thêm mapping event date và recompute DWD qua đủ cửa sổ late arrivals.

### 10.3. Dedup không phải uniqueness constraint

Bảng MaxCompute internal thông thường là dữ liệu phân tích; không giả định nó có **enforced unique PRIMARY KEY** như RDS InnoDB. Câu `ROW_NUMBER` là bước logic trong pipeline. Nếu cần **row-level UPDATE/DELETE/MERGE** với ACID/upsert, khảo sát **Delta/transactional tables** theo engine/features hiện hành, thay vì áp SQL của MySQL vào bảng ordinary.

### 10.4. Kiểm tra chất lượng DWD

```sql
-- Đúng data grain: không payment_id nào có hơn một hàng.
SELECT payment_id, COUNT(*) AS dup_count
FROM dwd_paid_payment_day
WHERE ds='20261128'
GROUP BY payment_id
HAVING COUNT(*) > 1;

-- Phải bằng 0:
SELECT COUNT(*) AS invalid_count
FROM dwd_paid_payment_day
WHERE ds='20261128'
  AND (payment_id IS NULL OR merchant_id IS NULL
       OR paid_amount < 0 OR currency IS NULL);

-- Quan sát số records và tổng doanh thu mẫu:
SELECT COUNT(*) AS paid_count,
       SUM(paid_amount) AS gross_paid
FROM dwd_paid_payment_day
WHERE ds='20261128';
```

Số lượng `dup_count=0` và `invalid_count=0` chưa đủ khi **thiếu records**. Cần so source payment ledger count/amount theo business date, số bị filter, số late events và schema version. Với currency khác nhau, không cộng `SUM(amount)` xuyên currencies để báo “tổng doanh thu”.

## 11. DWS/ADS: tổng hợp doanh thu có grain rõ ràng

### 11.1. DWS theo merchant và currency

```sql
INSERT OVERWRITE TABLE dws_merchant_sales_day
PARTITION (ds='20261128')
SELECT merchant_id,
       currency,
       COUNT(*) AS paid_count,
       CAST(SUM(paid_amount) AS DECIMAL(28,2)) AS gross_amount
FROM dwd_paid_payment_day
WHERE ds='20261128'
GROUP BY merchant_id, currency;

SELECT merchant_id, currency, paid_count, gross_amount
FROM dws_merchant_sales_day
WHERE ds='20261128'
ORDER BY merchant_id;
```

Kỳ vọng có một hàng `m01, VND, 2, 400000.00`. Mỗi row DWS có grain **merchant_id × currency × ds**; nếu trong tương lai thêm dimension `channel`, phải cập nhật data contract, không bí mật thay grain làm dashboard đếm lặp.

### 11.2. ADS cho dashboard

```sql
-- Ở lab minh họa ADS chứa bản snapshot ngày; Production có thể
-- thêm tỉ lệ conversion, refunds, orders và chiều so sánh.
INSERT OVERWRITE TABLE ads_revenue_dashboard
PARTITION (ds='20261128')
SELECT merchant_id, currency, paid_count, gross_amount
FROM dws_merchant_sales_day
WHERE ds='20261128';

SELECT merchant_id, currency,
       paid_count, gross_amount
FROM ads_revenue_dashboard
WHERE ds='20261128';
```

**ADS trong MaxCompute không phải endpoint giao dịch trực tiếp** cho mỗi HTTP request. Nếu BI cần truy vấn tương tác trong vài trăm milliseconds, cân nhắc xuất/đồng bộ ADS sang **Hologres** hoặc data serving system có SLA phù hợp, thay vì để mọi người dùng frontend gửi query lớn lên MaxCompute.

### 11.3. Quy trình publish an toàn

```text
ODS source landing complete
  -> Validate ODS row count/schema/source watermark
  -> Build DWD for ds
  -> Validate DWD uniqueness/amount/required fields
  -> Build DWS for ds
  -> Reconcile DWD ↔ DWS amounts per currency
  -> Build ADS for ds
  -> Publish data-ready marker/metadata
  -> Dashboard reads only completed ds
```

Nếu DWD chưa đạt quality gate, **không cho ADS publication chạy**. Chỉ có `INSERT OVERWRITE` success không chứng minh dữ liệu đúng. Có thể giữ bảng staging/version trước khi thay partition đang phục vụ, theo tính năng và quy trình tổ chức.

## 12. DataWorks workflow: T+1, bizdate, upstream dependencies và SLA

**DataWorks** giữ lịch và phụ thuộc, MaxCompute thực thi SQL. Theo tài liệu DataWorks tháng **09–10/2026**, workflow đặt các nodes vào **DAG**; job instance chỉ chạy khi tới giờ được schedule **và upstream dependencies** đã sẵn sàng. Hình dung:

```mermaid
flowchart TD
    SYNC["01 sync_rds_payments_to_ods\nData Integration, ds=bizdate"] --> Q1["02 validate_ods\ncount, watermark, invalid rows"]
    Q1 --> DWD["03 build_dwd_paid_payment_day\nMaxCompute SQL"]
    DWD --> Q2["04 validate_dwd\nunique payment + source recon"]
    Q2 --> DWS["05 build_dws_merchant_sales_day"]
    DWS --> Q3["06 reconcile_dws"]
    Q3 --> ADS["07 build_ads_revenue_dashboard"]
    ADS --> PUB["08 publish_ready_marker + alert"]
```

### 12.1. Business date khác scheduled date

DataWorks có hai gốc thời gian:

- `$bizdate` hoặc `${yyyymmdd}`: **ngày nghiệp vụ**, trong lịch daily T+1 thường là **ngày trước ngày schedule**.
- `$cyctime` hoặc `$[yyyymmddhh24miss]`: **thời gian instance được schedule**, không phải lúc execution thật sự bắt đầu.

Ví dụ node chạy theo lịch 02:00 ngày 29/11/2026 nhưng resource queue chậm tới 03:30, **bizdate vẫn là 20261128** theo lịch. Không thay source partition bằng `CURRENT_DATE` rồi báo cáo sai ngày khi job bị delay.

### 12.2. Khai báo tham số trong DataWorks ODPS SQL

Trong code node:

```sql
-- Đây là code dùng trong DataWorks; placeholder phải được DataWorks resolve.
INSERT OVERWRITE TABLE dws_merchant_sales_day
PARTITION (ds='${bizdate}')
SELECT merchant_id, currency,
       COUNT(*) AS paid_count,
       CAST(SUM(paid_amount) AS DECIMAL(28,2)) AS gross_amount
FROM dwd_paid_payment_day
WHERE ds='${bizdate}'
GROUP BY merchant_id, currency;
```

Trong **Scheduling Settings → Scheduling Parameters**, tạo mapping **`bizdate = $bizdate`** (hoặc biểu thức custom phù hợp) để node chạy lịch thay `${bizdate}` bằng `20261128`. Với chạy **trực tiếp ở MaxCompute SQL editor/odpscmd** mà không có DataWorks parameter substitution, **phải thay bằng literal ngày hoặc cơ chế tham số của công cụ thật**; gửi SQL chứa placeholder chưa được thay vào engine có thể lỗi.

### 12.3. Kiểm tra lịch trước publish

1. Đặt dependency đúng giữa các nodes, không chỉ căn giờ 01:00, 02:00, 03:00.
2. Test một **business date cố định** trong môi trường dev để chứng minh template resolve đúng.
3. Đặt timeout, retry policy, owner, priority/quota theo SLA; retry chỉ khi biết job idempotent.
4. Deploy từ DataWorks Data Studio tới Operation Center theo quy trình phê duyệt.
5. Kiểm tra **generated scheduling instances**, dependency wait time, data quality output và alert khi trễ.
6. Với production, không vô hiệu hóa upstream checks để “ép DAG chạy” khi dữ liệu chưa đủ.

### 12.4. Giới hạn `$bizdate`

Nếu ingest theo ngày địa phương nhưng source timestamps là UTC, không lấy `$bizdate` và cho rằng mọi events đều thuộc partition đó. `$bizdate` chỉ truyền **ngày muốn xử lý**, còn logic xác định business date từ source timezone phải nằm trong data contract/extractor.

## 13. Incremental loads, watermark, late arrivals và backfill

### 13.1. Full snapshot và incremental có gì khác?

| Loại nạp | Cách làm | Hợp với | Rủi ro |
| --- | --- | --- | --- |
| **Full snapshot hàng ngày** | Copy toàn bảng/source snapshot mỗi ngày | Dimension nhỏ, dataset ít | Chi phí/tải nguồn cao khi dữ liệu lớn |
| **Incremental by updated_at** | Lấy dữ liệu thay đổi sau watermark | OLTP bảng lớn có updated timestamp đáng tin | Hard delete, late commit, trùng timestamp |
| **CDC/binlog** | Nhận insert/update/delete events theo nguồn log | Chuyển thay đổi cần độ chính xác tốt hơn | Offset, transaction ordering, schema evolution |
| **Append-only event stream** | Thêm events có ID không thay đổi | Orders/payments/event sourcing | Duplicate/out-of-order cần dedup |
| **OSS partitioned files** | Nạp file theo prefix ngày/batch manifest | Batch uploads, logs | File thiếu, partial upload, schema drift |

### 13.2. Watermark không được commit trước dữ liệu

```text
Extract source up to watermark W2
   -> Write ODS partition (landing/staging)
   -> Validate source count/checksum / quality
   -> Commit batch metadata: last_successful_watermark = W2

Nếu fail trước quality gate:
   -> KHÔNG nâng last_successful_watermark
   -> rerun W1..W2 with overlap + dedup/overwrite
```

Với event source có commit timestamp/offset, dùng **offset log chính thức** khi có thể. Nếu chỉ có `updated_at`, đặt overlap window theo SLA và chống trùng bằng source ID/version. **Không dùng MAX(updated_at) trên batch vừa nạp làm watermark an toàn** nếu nguồn có transaction commit muộn hoặc clock skew.

### 13.3. Late arrivals và cửa sổ sửa dữ liệu

Ví dụ data của ngày 28/11 được đóng lúc 04:00 ngày 29/11, nhưng một payment event với event time 28/11 đến lúc 06:00. Có ba chiến lược:

1. **Cutoff cứng:** chấp nhận late event nằm trong exception queue, được xử lý adjustment riêng; business biết dữ liệu T+1 là provisional.
2. **Sliding reprocess window:** mỗi đêm tái tính 3–7 business dates gần nhất bằng `INSERT OVERWRITE` đúng partition; cần nguồn ODS đã bao gồm late events.
3. **Correction ledger:** giữ versioned adjustments có audit, để báo cáo “as of” và replay được.

Không mặc định mọi tổ chức đều chấp nhận số liệu ngày hôm qua bị thay khi job chạy lại. Với báo cáo tài chính đã khóa sổ, corrections có thể phải ghi thành **adjustments** theo chính sách, không overwrite lịch sử mà không có dấu vết.

### 13.4. Backfill an toàn

Backfill khác rerun một job lỗi: có thể đụng hàng trăm partitions và làm tăng đáng kể compute/storage. Runbook:

1. Xác định danh sách **business dates và tables** cần xây lại.
2. Chốt phiên bản code, schema, rule phân loại payment/refund và batch watermark.
3. Kiểm tra source raw/ODS còn retention; nếu lifecycle đã xóa partition thì phải restore từ nguồn.
4. Chạy **dev/staging sample**, quality gate và đối soát theo ngày.
5. Chia backfill thành **small batches**, đặt quota/concurrency, tránh chiếm slot của SLA T+1.
6. `OVERWRITE` đúng partitions, kiểm tra DWD → DWS → ADS theo phụ thuộc.
7. Publish data-ready marker/corrected report version và thông báo stakeholder về thay đổi số liệu.
8. Ghi audit người duyệt, query/job IDs, trước/sau counts/amounts và cost.

**Không** dùng `INSERT INTO` cho toàn bộ backfill của bảng aggregate nếu có thể làm double count; không chạy `INSERT OVERWRITE` lên partition Production khi upstream quality còn lỗi.

## 14. External OSS tables, LOAD và dữ liệu lakehouse

### 14.1. Internal vs external table

| Yếu tố | Internal table | OSS external table |
| --- | --- | --- |
| Dữ liệu nằm ở đâu | MaxCompute managed storage | OSS path được metadata map |
| Tối ưu cho query lặp | Có thể tốt hơn nhờ internal format/engine | Phụ thuộc file format, directory layout và OSS I/O |
| Khi xóa table metadata | Tác động tới dữ liệu MaxCompute theo lệnh/lifecycle | Xóa metadata không đồng nghĩa xóa objects OSS |
| Quyền đọc | Project ACL/policy/labels | Project quyền **và** RAM Role/OSS policy |
| Partition pruning | Theo internal partition metadata | Cần mapping OSS partition paths chuẩn |
| Tình huống | DWD/DWS/ADS thường xuyên dùng | Raw files/data lake, occasional query/import |

### 14.2. SQL ví dụ external table (cần thay placeholder)

```sql
-- Mẫu cú pháp, PHẢI thay OSS endpoint/bucket/role và format thật.
-- Với format open source như PARQUET, kiểm tra session settings:
SET odps.sql.hive.compatible=true;

CREATE EXTERNAL TABLE IF NOT EXISTS ext_orders_parquet (
    payment_id STRING,
    order_id STRING,
    merchant_id STRING,
    amount DECIMAL(18,2),
    currency STRING,
    payment_status STRING
)
PARTITIONED BY (ds STRING)
STORED AS PARQUET
LOCATION 'oss://OSS_CLASSIC_ENDPOINT/BUCKET/raw/orders/';

-- Khi partitions đã được tạo/đăng ký theo format và layout:
SELECT payment_id, order_id
FROM ext_orders_parquet
WHERE ds='20261128';
```

**Không chạy nguyên trạng:** location và OSS Role/ARN là placeholders. OSS external tables theo tài liệu cần **Region trùng** với MaxCompute project, file format/schema tương thích, OSS endpoint thuộc loại **classic network endpoint** theo hướng dẫn, file kích thước phù hợp và role có quyền. Đối với paths nhiều cấp, phải tạo/register partitions theo mode hỗ trợ; **chỉ viết `PARTITIONED BY` không tự bảo đảm query đọc đúng toàn bộ prefix**.

### 14.3. Khi nào nên LOAD vào internal table?

Nếu cùng một dataset OSS được phân tích hàng chục lần, nhập vào internal table có thể giảm round trips và tận dụng tối ưu lưu trữ nội bộ. MaxCompute hỗ trợ `LOAD INTO` (append) và `LOAD OVERWRITE` (thay data) theo điều kiện nguồn/đích; cần hiểu tác động lên partition và permission. Dù dùng `LOAD` hay `INSERT`, vẫn phải quality gate.

### 14.4. Tại sao small files và schema drift nguy hiểm?

- Hàng chục nghìn file tiny Parquet/JSON có overhead listing/mở file và nhiều tasks nhỏ.
- Cột `amount` từ DECIMAL chuyển thành STRING ở file mới có thể làm query error hoặc parse sai.
- Ký tự đặc biệt/space ở OSS path, archive objects chưa restore hoặc cross-region có thể khiến external reads lỗi.
- Schema mới phải có **contract version, migration/compatibility plan**, không để kiểu dữ liệu ngầm ép sai.

Nếu cần lakehouse đa engine, khảo sát **Data Lake Formation/Open Lake** theo phiên bản và catalog governance; không mặc định mọi OSS file type, Hudi/Iceberg/Delta feature sẽ có cùng API/hành vi trên mọi MaxCompute release.

## 15. MaxCompute SQL: kiểu dữ liệu, window functions và các sai lầm từ OLTP

MaxCompute hỗ trợ SQL phân tích với `JOIN`, `GROUP BY`, aggregate, window functions, SQL UDFs và các mở rộng khác. Tuy có cú pháp giống SQL phổ biến, **không phải lệnh MySQL nào cũng chạy nguyên trạng**. Chọn phiên bản data type/SQL dialect và kiểm tra tài liệu engine thực tế.

### 15.1. Chọn type đúng từ nguồn

| Loại dữ liệu | Gợi ý | Vấn đề cần tránh |
| --- | --- | --- |
| Business IDs | `STRING` nếu có prefix, leading zero, UUID | Ép ID `"000123"` thành số rồi mất zero |
| Số đếm | `BIGINT` | `INT` không đủ khi event count lớn |
| Tiền tệ | `DECIMAL(p,s)` theo range và scale | `DOUBLE` gây sai số cộng dồn |
| Thời gian | `DATE`, `DATETIME`, `TIMESTAMP` theo dialect | Nhầm timezone/precision, cast không kiểm soát |
| Text/JSON | `STRING`, struct/map theo type version | Đọc JSON bằng substring thủ công |
| Trạng thái | `STRING` với controlled vocabulary | Nhận `paid`, `PAID `, `Success` như ba trạng thái |
| Boolean flags | `BOOLEAN` hoặc type phù hợp | Dùng `'false'` như chuỗi rồi sai truthiness |

Trong ODS có thể giữ bản raw và những fields như `source_schema_version`, `source_offset`, `ingested_at`; DWD chuyển kiểu **chủ động** và ghi số records chuyển đổi lỗi. Không bỏ rows âm thầm khiến báo cáo thiếu mà quality gate vẫn “success”.

### 15.2. Khử trùng với ROW_NUMBER

`ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` gán thứ tự cho các rows cùng một key. Trường `ORDER BY` cần có cách quyết định khi hai events trùng timestamp; nếu không, kết quả có thể không ổn định giữa những lần chạy.

```sql
-- Chỉ nhìn duplicate keys trong ODS của một ngày.
SELECT payment_id, COUNT(*) AS copies
FROM ods_payment_events
WHERE ds='20261128'
GROUP BY payment_id
HAVING COUNT(*) > 1;
```

Với source CDC, có thể chọn `source_commit_version`, `binlog_position` hoặc một event sequence có ý nghĩa thứ tự thay vì chỉ `ingested_at`. Nếu một payment có nhiều điều chỉnh hợp lệ, việc chỉ lấy bản “mới nhất” có thể làm mất lịch sử; chọn **event fact** hay **latest snapshot** trước khi chọn window function.

### 15.3. Joins và duplicate dimension

Nếu dimension `dim_merchant` có hai rows cho cùng `merchant_id`, `JOIN` có thể **nhân đôi doanh thu** mà SQL vẫn chạy thành công. Trước join, kiểm tra key uniqueness/version validity (SCD Type 2) và join theo effective time khi cần:

```text
Fact payment p100 -> merchant m01
Dimension merchant m01 has two active rows
JOIN output -> two rows p100, amount duplicated!
```

Mọi bảng dimension tham gia calculation phải công bố **grain, uniqueness, effective_from/effective_to**, ví dụ một row active per merchant hoặc bản lịch sử có version boundaries.

### 15.4. SQL batch khác OLTP

- Không dùng MaxCompute như nơi xử lý `SELECT ... WHERE order_id=?` cho từng request người dùng, trừ khi đã có serving design chuyên biệt.
- Không giả định primary key, foreign key và `UPDATE ... WHERE id=?` có hiệu lực như RDS với **ordinary tables**.
- `INSERT OVERWRITE` ghi lại partition, không phải in-place update một row.
- `LIMIT 100` trên query không lọc partition **không phải bảo đảm chỉ scan 100 rows** để giảm phí.
- Không tạo một UDF Python/Java chỉ để thay phép `CAST`, `CASE WHEN`, aggregate đã có built-in; UDF có overhead, cần quản lý package/security/version.
- Với SQL dùng CTAS/LIKE, kiểm tra lifecycle và partition properties: **CTAS không tự sao chép phân vùng của bảng nguồn** theo tài liệu 2026.

## 16. Hiệu năng: giảm dữ liệu quét trước khi tăng compute

### 16.1. Tối ưu theo thứ tự tác động

1. **Partition pruning:** luôn `WHERE ds=...` hoặc range cụ thể trên fact tables.
2. **Column pruning:** chỉ `SELECT` những cột cần, tránh `SELECT *` khi dataset rộng.
3. **Filter sớm:** lọc status/currency/date trước join/aggregate khi semantics cho phép.
4. **Tránh shuffle vô ích:** dùng `GROUP BY` đúng grain; phân bố join keys và loại bỏ duplicate nguồn.
5. **Giảm data skew:** join key null/hot merchant có thể khiến một reducer/job stage chậm.
6. **Nhỏ hóa dimension/broadcast:** thử cơ chế broadcast/MapJoin được engine hỗ trợ khi bảng nhỏ; kiểm tra plan, không ép với bảng quá lớn.
7. **Quản lý file size/partition count:** tránh quá nhiều partitions hoặc tiny OSS files.
8. **Tài nguyên/quota:** khi SQL đã hợp lý, mới tăng quota/concurrency hoặc phân lịch batch.

### 16.2. Partition pruning so với full scan

Một bảng fact có 365 partitions ngày và mỗi partition 100 GiB. Một query chỉ cần ngày hôm qua nên tham chiếu trực tiếp `ds`. Nếu engine buộc đọc tất cả vì thiếu filter, dữ liệu phải scan có thể lớn hơn rất nhiều. Kích thước và phí thực tế phụ thuộc nén, cột được đọc, optimizer và billing mode; đừng tính chi phí chính xác chỉ từ số partition.

```sql
-- Không nên dùng làm dashboard daily:
SELECT merchant_id, COUNT(*)
FROM dwd_paid_payment_day
GROUP BY merchant_id;

-- Hợp lý hơn nếu dashboard chỉ cần ngày cụ thể:
SELECT merchant_id, COUNT(*)
FROM dwd_paid_payment_day
WHERE ds='20261128'
GROUP BY merchant_id;
```

Trong một số project, full scan partitioned table bị hạn chế trừ khi bật setting riêng. **Đừng dùng setting bỏ bảo vệ làm tối ưu hiệu năng**; sửa điều kiện filter và data model.

### 16.3. Join skew do keys nóng

Giả sử 80% rows thuộc merchant `m01`, một `JOIN/GROUP BY merchant_id` có thể dồn dữ liệu tới một nhóm tasks trong shuffle. Dù cluster có compute quota lớn, một stage vẫn kéo dài.

| Dấu hiệu | Phân tích | Hướng xử lý |
| --- | --- | --- |
| Chỉ một vài tasks rất chậm | Skew hot key hoặc một partition quá lớn | Xem key distribution, repartition/salt khi phép toán cho phép |
| Scan bytes lớn bất thường | Thiếu `ds`, `SELECT *`, input sai | Push filter/projection, sửa data contract |
| Hàng DWS đếm gấp đôi | Dimension duplicate hoặc join many-to-many | Uniqueness checks, join grain và effective time |
| Input nhỏ nhưng job khởi động chậm | Metadata nhiều partitions, quota queue | Coalescing data/partitions, xem job scheduling |
| Query chậm khi OSS external | Tiny files, OSS rate/bandwidth, SerDe | Import internal hoặc gộp files phù hợp |

Nếu dùng **salting** để giải skew trên aggregation, cần tổng hợp lại salt buckets ở bước sau để không thay đổi kết quả nghiệp vụ. Không áp kỹ thuật này với `COUNT(DISTINCT)` hoặc transaction semantics mà chưa chứng minh tương đương.

### 16.4. Kế hoạch thực thi và đo đạc

Khi có quyền/engine hỗ trợ, dùng **EXPLAIN/plan diagnostics**, job logs, task/stage metrics và thông tin data scanned/CPU/IO trong MaxCompute Console/DataWorks Operation Center. Đo:

- Runtime và wait-for-quota time.
- Data scanned/read/write, partitions touched.
- Shuffle bytes, stage skew, records rejected.
- Source ingestion delay và data-ready publication time.
- Quality gate results và số liệu đối soát.

Một job giảm từ 15 xuống 10 phút chưa chắc tiết kiệm nếu cần compute quota gấp bốn. So sánh **compute cost, duration, freshness và correctness** cùng lúc.

## 17. Bảo mật: RAM, MaxCompute roles, DataWorks và dữ liệu nhạy cảm

### 17.1. Ba lớp quyền độc lập

| Lớp | Được quản lý ở đâu | Quản lý gì? |
| --- | --- | --- |
| **RAM / Cloud API** | Alibaba Cloud RAM | Ai được tạo project, gọi Console/OpenAPI, truy cập OSS/RDS theo policy |
| **MaxCompute project** | MaxCompute users/roles, ACL/policy/labels | Ai được SELECT/UPDATE/CREATE/ALTER/DOWNLOAD trên bảng/dữ liệu |
| **DataWorks workspace** | DataWorks roles và môi trường develop/production | Ai được viết, review, deploy và schedule tasks |

Có quyền **DataWorks workspace editor** không đồng nghĩa tự có `SELECT` mọi bảng MaxCompute Production. Có quyền RAM tạo project không tự cấp quyền đọc bảng trong project theo mọi trường hợp. Gán least privilege theo từng service account/data engineer/analyst/BI, không chia sẻ AccessKey của tài khoản chính.

### 17.2. Ví dụ role design

| Chủ thể | Quyền phù hợp | Quyền không cần |
| --- | --- | --- |
| Data Integration executor | Đọc source cần thiết, ghi `ods_payment_events` đúng project/partition | DROP toàn project |
| DWD transformer | SELECT ODS, ghi DWD | Đọc raw PII không cần thiết ngoài input contract |
| DWS/ADS transformer | SELECT DWD, ghi DWS/ADS | Tạo project/bucket/network |
| Analyst | SELECT ADS đã kiểm duyệt | SELECT raw payment PII/Download toàn nguồn |
| Auditor/SRE | Log/lineage/jobs/metrics theo quyền | Ghi đè lịch sử doanh thu |
| Security owner | Phê duyệt labels/masking/download policy | Dùng account vận hành để chạy SQL thủ công |

### 17.3. Label-based Access Control

MaxCompute hỗ trợ **LabelSecurity** để phân cấp độ nhạy cảm cho bảng/cột và mức quyền của users/roles, có thể bật bởi project owner theo quy trình. Tài liệu tháng **05/2026** nêu tính năng này **tắt mặc định**; khi bật, user vừa cần **SELECT permission**, vừa phải đạt mức sensitivity label cho dữ liệu đó.

Ví dụ trường `customer_phone`, `identity_number`, `payment_token` có mức bảo vệ cao hơn `merchant_id` hoặc metric aggregate. Không cho một analyst “xem toàn bộ” chỉ để đếm doanh thu; **mask/tokenize** trước DWD/ADS nếu cần. Không lưu card PAN/secret raw vào warehouse như một cột bình thường.

### 17.4. OSS external và service roles

Khi MaxCompute đọc OSS external tables, cần RAM Role có `GetObject/ListBucket` đúng bucket/prefix tùy mode và gắn role ARN theo tài liệu; tránh `oss:*` toàn account. Với source RDS, DataWorks resource group có network path và DB user giới hạn `SELECT` bảng cần đồng bộ; không dùng root DBA password.

### 17.5. Mã hóa, audit và khả năng phục hồi

- MaxCompute cung cấp lưu trữ được nền tảng quản lý; kiểm tra KMS/encryption-at-rest settings, network controls và điều kiện Region/edition.
- Kiểm soát export/download: chính sách download permissions, request audit và giới hạn dữ liệu xuất khỏi Region.
- Không lưu AccessKey/password/OSS signed URL vào SQL source, SLS hoặc file CSV nộp bài.
- Quản lý lineage/source-to-target và thời điểm overwrite/backfill để truy vết số liệu.
- Lifecycle, backup retention, project deletion và data governance phải phối hợp; **three replicas không thay backup/restore** khi dữ liệu bị ghi sai hoặc xóa logic.

## 18. Vận hành batch: metrics, cảnh báo, lỗi và dữ liệu đầu ra

### 18.1. Hai dòng quan sát độc lập

**Hạ tầng thực thi:** thời lượng sync, job queue wait, MaxCompute instance success/failure, quota usage, SQL error, retry count, data scanned, OSS/RDS connectivity.

**Chất lượng dữ liệu:** partition xuất hiện đúng thời hạn, count/amount reconciliation, duplicate payment IDs, null critical fields, valid currency, last source event timestamp, late arrivals và sự khác biệt giữa DWS/ADS.

Không được coi job `Succeeded` là đạt data SLA. Một batch ghi 0 rows vì source job trỏ nhầm `ds` vẫn có thể được engine báo thành công.

### 18.2. Bảng monitor và phản ứng

| Chỉ số | Ví dụ cảnh báo | Phản ứng |
| --- | --- | --- |
| `ods_ready` | Chưa hoàn tất trước 03:00 | Xem nguồn/Data Integration, quota/network |
| `dwd_uniqueness` | `payment_id` trùng trong DWD | Chặn DWS, kiểm tra dedup |
| `row_count_delta` | Giảm vượt ngưỡng so với nguồn | Chặn publish, kiểm tra filter/lateness |
| `amount_reconciliation` | Sai lệch theo currency > threshold | Xem source ledger, refunds, rounding |
| `job_duration` | DWS chạy lâu gấp đôi baseline | EXPLAIN, skew, quota wait |
| `data_freshness` | Dashboard chưa có ds của ngày T lúc 07:00 | Incident dữ liệu, giữ bản trước và gắn stale banner |
| `storage_lifecycle` | ODS partition chuẩn bị hết hạn trước kỳ backfill | Archive hoặc chỉnh retention có approval |
| `cost_spike` | Scan/compute/storage tăng mạnh | SQL regression/full scan, small files, retries |
| `security_change` | Role/LabelSecurity/download policy bị đổi | Audit và security review |

### 18.3. Phân biệt retry kỹ thuật và chạy lại nghiệp vụ

- **Transient infrastructure failures:** có thể retry MaxCompute job theo chính sách giới hạn nếu statement idempotent và input đầy đủ.
- **Data-quality failures:** không retry cùng SQL vô hạn; cần sửa nguồn/rule hoặc quarantine records.
- **Backfill/correction:** phải xác định danh sách partitions, data owner, version và publish change log.
- **Systemic incident:** nếu cả RDS, OSS hoặc quota thất bại, cần pause downstream DAG và bảo vệ nguồn thay vì cho hàng trăm tasks chạy lại đồng loạt.

## 19. Chi phí MaxCompute, DataWorks và OSS: tối ưu đúng hạng mục

Theo tài liệu MaxCompute cập nhật **10/10/2026**, các khoản phí có thể gồm **storage, compute và download**, với lựa chọn tính phí theo use hoặc subscription theo tài nguyên. Bên cạnh đó còn phí DataWorks resource groups/scheduling hoặc tính năng khác, OSS storage/requests/traffic, DTS/network và hệ BI/serving theo cách dùng.

| Hạng mục | Nguồn tính phí | Cách tối ưu |
| --- | --- | --- |
| **MaxCompute storage** | Bảng nội bộ, kích thước nén, thời gian lưu | Lifecycle đúng retention, bỏ intermediate không cần |
| **Backup storage** | Phần vượt mức miễn phí/retention theo policy | Chốt retention và restore needs |
| **SQL compute** | Job scan/CPU/compute resource theo billing model | Partition pruning, query plan, giảm full scans |
| **Subscription quota** | Tài nguyên reserved và mức sử dụng | Đặt đúng peak batch window và concurrency |
| **Downloads/exports** | Data export theo quy định/size | Không xuất raw tables nhiều lần ra local |
| **DataWorks** | Data Integration resource group/edition/scheduler | Dồn lịch phù hợp, giảm redundant sync |
| **OSS** | Files, storage classes, requests, egress | Internal endpoints cùng Region, định dạng columnar |
| **Monitoring/audit/BI** | SLS/CloudMonitor/Hologres/BI khi dùng | Sampling, retention và data marts gọn |
| **Source OLTP** | RDS CPU/IO/network khi extract | Tránh full copy tải lớn trong giờ checkout |

**Không đưa một bảng giá USD giả định** vì Region, edition, subscription, quota và chính sách thay đổi. Tra **Pricing Calculator**, MaxCompute billing report và hóa đơn theo project/resource tags trước khi phê duyệt.

### 19.1. Công thức tư duy

```text
Monthly_total_cost ≈
  MaxCompute_compute_jobs_or_quota
  + MaxCompute_storage_GB_hours
  + backup_storage_beyond_free_retention
  + data_download_charges
  + DataWorks_integration_resource_groups
  + OSS_storage_requests_transfer
  + source_RDS_read_load
  + downstream_Hologres_BI_and_monitoring
```

Ví dụ một query bảng 365 partitions chỉ cần ngày T: thêm `WHERE ds=...` có thể giảm scan đáng kể, nhưng mức phí giảm còn phụ thuộc cách tính phí **compute** cụ thể. Đừng giả định phí luôn tỉ lệ tuyến tính với số GiB nén; cần xem billable metering và job statistics.

### 19.2. Lifecycle và phí dữ liệu bị giữ ngoài ý muốn

Với một ODS table 30-day lifecycle, partitions có thể bị xóa theo **LastModifiedTime** sau 30 ngày không cập nhật; backfill partition cũ có thể khiến thời gian tính lại. Một pipeline chạy lại mỗi ngày trên **cả 365 partitions** có thể vô tình giữ dữ liệu lâu hơn kỳ vọng. Định kỳ đối soát số partitions, tuổi sửa đổi, table bytes và policy pháp lý; không dùng lifecycle thay data ownership.

## 20. Troubleshooting: vì sao batch chậm, sai số liệu hoặc không chạy?

### 20.1. Quy trình chẩn đoán theo thứ tự

```text
Dashboard chưa có số liệu ngày T?
  |
  +-- DataWorks instance đã được sinh đúng schedule/bizdate?
  |       |
  |       +-- Dependency upstream đang Waiting/Failed?
  |
  +-- Data Integration đã nạp ODS vào ds của ngày T?
  |       |
  |       +-- RDS network/DB user/filter/watermark?
  |       +-- OSS endpoint/role/file/schema/partition registration?
  |
  +-- ODS quality gate count/amount/schema đã PASS?
  |
  +-- MaxCompute DWD SQL thành công?
  |       |
  |       +-- Missing table/partition/permissions, data types?
  |       +-- Query full scan, skew, quota wait, resource timeout?
  |
  +-- DWS/ADS đã overwrite đúng partition ds=T?
  |
  +-- Source vs DWD vs DWS reconciliation đạt?
  |
  +-- Dashboard/BI đọc đúng project/endpoint/partition?
```

### 20.2. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Bước xử lý |
| --- | --- | --- |
| `Table not found` | Sai project/schema/table name hoặc chưa deploy SQL DDL | Xác minh project context và bảng của môi trường |
| `Partition not found` / query 0 rows | Sai `ds`, partition chưa được tạo/nạp, schedule sai ngày | Check `SHOW PARTITIONS`/metadata và bizdate |
| `Permission denied` khi SELECT | User/role chưa có `Select` hoặc LabelSecurity ngăn | Kiểm tra RAM, project ACL/labels; không cấp Admin bừa |
| DataWorks sync không kết nối MySQL | Network route/VPC/resource group, whitelist, RDS account | Kiểm tra connectivity và quyền source |
| OSS external table không đọc được | Region khác, role ARN, SerDe, path/format, archive data | Kiểm tra đúng classic endpoint, OSS Role, partition mapping |
| DWD tăng row count sau rerun | `INSERT INTO` append hoặc upstream duplicate | Chuyển sang idempotent staging/overwrite đúng partition, dedup |
| DWS có GMV tăng gấp đôi | Duplicate `payment_id`, join dimension many-to-many | Xác định grain, unique tests và source reconciliation |
| DWS bị 0 rows dù SQL success | ODS partition rỗng, `ds` sai, filter quá chặt | Chặn publish, kiểm tra count và data contract |
| Job chậm sau thêm data | Quét nhiều partitions, big join, skew/small files | Filter `ds`, xem plan/metrics và split workloads |
| Job `Waiting` lâu | Upstream chưa xong hoặc quota/concurrency thiếu | Xem Operation Center dependencies và compute quota |
| Backfill ngày cũ không có input | ODS lifecycle đã thu hồi hoặc raw source không còn | Restore nguồn/OSS archive trước khi reprocess |
| Schema thay đổi làm SQL lỗi | Source đổi type/column, SerDe/DDL chưa cập nhật | Version schema, cast có kiểm soát, test Staging |
| Report sai một ngày | Timezone conversion hoặc `bizdate` mapping sai | Kiểm tra event time/business date vs scheduled time |
| Phí tăng đột biến | Full scan, failed retries, storage lifecycle, exports | Xem job stats/billing và truy vấn gần nhất |
| External data thiếu | Upload mới một phần, manifest chưa ready | Chỉ đọc published/committed batch files |

### 20.3. Câu SQL chỉ đọc để điều tra

```sql
-- Có input cho ngày T không?
SELECT COUNT(*) AS ods_rows,
       COUNT(DISTINCT payment_id) AS ods_payment_ids
FROM ods_payment_events
WHERE ds='20261128';

-- Đếm DWD theo currency; không cộng VND và USD thành một số.
SELECT currency, COUNT(*) AS payments, SUM(paid_amount) AS amount
FROM dwd_paid_payment_day
WHERE ds='20261128'
GROUP BY currency;

-- Kiểm tra DWS đã aggregate chưa.
SELECT merchant_id, currency, paid_count, gross_amount
FROM dws_merchant_sales_day
WHERE ds='20261128'
ORDER BY merchant_id;
```

Chạy những truy vấn này với user có quyền đã duyệt. Tránh **export toàn bộ ODS nhạy cảm** chỉ để gửi ticket; ưu tiên aggregate metrics, IDs đã ẩn danh và job instance logs.

### 20.4. Runbook khi có số liệu sai

1. Gắn trạng thái dashboard là **data delayed/provisional** thay vì hiển thị âm thầm kết quả sai.
2. Tạm dừng bước **publish ADS** của partition đang lỗi; tránh ghi đè dữ liệu đã xác nhận.
3. Lưu job instance ID, code version, bizdate, source watermark, row counts và SQL plan/billing.
4. Khoanh vùng theo DAG: source → ODS → DWD → DWS → ADS; xác định bước đầu tiên có chênh lệch.
5. Khắc phục source/transform/quality gate, diễn tập lại trong Staging với đúng business date.
6. Dùng **backfill có danh sách partition rõ**, quality gate và reconcile, không chạy query fullscan tùy tiện.
7. Chỉ publish lại khi owner data/business phê duyệt; lưu thời điểm correction và ảnh hưởng báo cáo.
8. Bổ sung kiểm thử tự động/monitoring để lỗi tương tự được chặn ở lần tiếp theo.

## 21. Bài thực hành: xây kho dữ liệu thanh toán T+1 từ ODS đến ADS

### 21.1. Phạm vi và yêu cầu an toàn

Thực hành trên **MaxCompute project lab** có quyền tạo bảng và quota/phí đã được phê duyệt. DataWorks workspace dành cho lab có thể cấu hình scheduler; nếu không có DataWorks, học viên có thể chạy SQL thủ công theo thứ tự nhưng **phải ghi rõ không kiểm thử scheduling thật**. Dữ liệu mẫu hoàn toàn giả lập.

Đầu ra yêu cầu: schema ODS/DWD/DWS/ADS, code SQL, pipeline DAG, data quality results, mô tả watermark/bizdate/late-event, chi phí ước lượng theo hạng mục và runbook cleanup.

### 21.2. Chuẩn bị

1. Xác nhận current MaxCompute project/Region, SQL dialect/data type settings và available quota.
2. Tạo bốn tables trong **mục 7**; chọn lifecycle chỉ cho project lab.
3. Nạp bốn events vào `ods_payment_events ds='20261128'` như **mục 9**. Không chạy `INSERT INTO` nhiều lần nếu chưa xóa/khôi phục partition mẫu có kiểm soát.
4. Chụp/ghi lại `SELECT COUNT(*)` ODS và số `COUNT(DISTINCT payment_id)`; expected: 4 events, 3 payment IDs, trong đó hai PAID.
5. Chạy transformation `INSERT OVERWRITE` của **mục 10–11**; xác minh DWD có đúng p100/p101, DWS m01 tổng 400.000 VND.

### 21.3. Thử tính idempotent

1. Ghi row count và amount hiện tại của DWD/DWS/ADS partition `20261128`.
2. Chạy lại **chỉ** DWD, DWS, ADS `INSERT OVERWRITE` với cùng ODS, không chạy lệnh ODS `INSERT INTO` thêm lần nữa.
3. Kiểm tra row count/amount **không đổi** và job logs cho biết partition nào bị ghi đè.
4. Thử trên lab thêm một event PAID trùng `payment_id=p101` vào ODS, chạy lại transformation, vẫn phải có đúng hai paid payments.
5. Nêu rõ **giới hạn**: dedup đúng trong ngày, không chứng minh đúng xuyên business dates hoặc refunds; cần hợp đồng nguồn và reconciliation nâng cao.

### 21.4. Thử quality gate trước khi publish

1. Cố tình tạo một event có currency không hợp lệ trong ODS lab.
2. Nếu pipeline **có quality gate nghiêm**, node validation phải báo lỗi/quarantine và **không cho ADS được publish**.
3. Nếu SQL DWD chỉ lọc currency rồi tiếp tục, giải thích vì sao kết quả thiếu dữ liệu có thể bị coi là success, và sửa workflow để count invalid records được báo rõ.
4. Với một ODS partition rỗng hoặc sai `ds`, thiết kế gate không cho `INSERT OVERWRITE` xóa DWS hợp lệ.

### 21.5. Thử chạy lịch DataWorks

1. Tạo workflow có các nodes: sync/prepare ODS → validate → DWD → validate → DWS → reconcile → ADS → publish.
2. Cấu hình tham số `bizdate=$bizdate`, test trả `20261128` khi job lịch chạy 29/11/2026.
3. Trong node SQL, thay literal `'20261128'` bằng placeholder DataWorks tương ứng; test **parameter expansion** trước deploy.
4. Đặt downstream dependency vào upstream success **và** quality status.
5. Thiết lập alert job Failed/timeout, freshness SLA và retries chỉ cho idempotent tasks.
6. Nếu không triển khai môi trường thật, nộp sơ đồ DAG và expected values, không khẳng định đã có production scheduler.

### 21.6. Thử late event và backfill

1. Thêm trong lab payment p103 với **event time 28/11** nhưng **ingested_at 29/11**; vẫn nạp vào partition theo **business date 28/11**.
2. Chạy lại DWD/DWS/ADS cho đúng partition; số paid_count tăng từ 2 lên 3 và amount tăng đúng theo p103.
3. Chốt báo cáo correction và xác định ADS đã thay đổi sau lần publish trước.
4. Giải thích nếu ODS được partition theo ingestion date thay vì business date thì SQL phải đổi logic reading/backfill thế nào.
5. Giải thích vì sao một lệnh backfill trên 30 days phải có quota/concurrency/cost guard.

### 21.7. Ma trận nghiệm thu

| Mã | Kiểm thử | Kỳ vọng/bằng chứng |
| --- | --- | --- |
| T01 | Đúng project và Region | Không dùng Production; có owner/quota/budget |
| T02 | Tạo schema | ODS/DWD/DWS/ADS, `ds`, lifecycle đúng |
| T03 | Nạp ODS | 4 source events, 3 unique payment IDs |
| T04 | Dedup | DWD chỉ 2 paid payments, không có p102 |
| T05 | GMV | DWS merchant m01/VND = 400.000, count=2 |
| T06 | ADS | Partition `ds=20261128` có snapshot đúng |
| T07 | Rerun | Cùng source, rerun DWD/DWS/ADS không tăng số liệu |
| T08 | Duplicate event | ODS trùng thêm nhưng DWD không double count |
| T09 | Invalid currency | Quality gate phát hiện và chặn/đưa quarantine |
| T10 | ODS rỗng | Pipeline không overwrite mất report hợp lệ |
| T11 | Partition pruning | Query có `WHERE ds=...` và so plan/cost với query bất hợp lý |
| T12 | DataWorks DAG | Dependency và bizdate của ngày trước được giải thích |
| T13 | Late event | Backfill đúng partition ngày nghiệp vụ, có correction audit |
| T14 | External OSS design | Có quyền/Region/path/format và không nhầm external/internal |
| T15 | Least privilege | Tách RAM, MaxCompute ACL và DataWorks workspace |
| T16 | Lifecycle | Hiểu LastModifiedTime và chính sách retention |
| T17 | FinOps | Phân biệt storage, compute, download, DataWorks, OSS |
| T18 | Incident runbook | Có troubleshooting, quyết định pause/publish và recovery |
| T19 | Cleanup | Không còn tài nguyên lab trả phí ngoài retention đã phê duyệt |

### 21.8. Mẫu báo cáo kết quả

```text
Project / Region / DataWorks workspace:
Business date / schedule time:
ODS rows / distinct payment IDs / invalid rows:
DWD rows / duplicate IDs / amount by currency:
DWS and ADS rows / reconciliation result:
Late-event scenario and corrected amount:
MaxCompute job IDs / duration / scanned bytes:
Partition pruning evidence:
Roles / source network / OSS access:
Lifecycle / backup / data retention:
Costs by compute, storage, downloads, DataWorks and OSS:
Incidents or blockers / go-no-go for Production:
```

Không nộp raw payment/customer PII, AccessKeys, database passwords hoặc signed OSS URLs. Tất cả ảnh/chụp màn hình cần che dữ liệu nhận dạng. Cleanup tables/partitions chỉ khi chủ dữ liệu xác nhận không còn dữ liệu cần giữ và không có báo cáo phụ thuộc.

## 22. Checklist Production: warehouse batch có thể vận hành

- [ ] Đã xác định vì sao dùng **MaxCompute**, không đẩy OLTP query sang warehouse hoặc ngược lại.
- [ ] Có danh sách nguồn RDS/PolarDB, OSS và hợp đồng định dạng/thời gian/retention.
- [ ] Có owner và sơ đồ lineage **ODS → DWD → DWS → ADS**.
- [ ] Mỗi bảng có grain, unique keys logic, business metric definitions và currency handling.
- [ ] Tách event time/ingest time/processing time, đã chuẩn hóa timezone/business date.
- [ ] Có `ds` partitioning hợp lý, không tạo partition per order/tenant quá nhỏ.
- [ ] Các fact queries có partition predicates; không full scan thường xuyên.
- [ ] ODS có event ID/source offsets, policy replay/CDC/late events và schema version.
- [ ] `INSERT INTO` append và `INSERT OVERWRITE` được dùng đúng, có gate trước overwrite.
- [ ] DWD có dedup và kiểm tra trường dữ liệu bắt buộc.
- [ ] DWS/ADS reconciliation và checks chặn publish khi fail.
- [ ] DataWorks workflow dùng **upstream dependencies** và **bizdate** đúng, không chỉ chạy theo giờ.
- [ ] Rerun, backfill, correction có version/approval/cost limit và kiểm chứng trên Staging.
- [ ] Tài nguyên/compute quota đáp ứng daily SLA và có alert quota wait/job duration.
- [ ] DataWorks resource group có đường mạng vào source theo least privilege.
- [ ] OSS external table dùng đúng Region, role ARN và file format/path; khi cần hiệu năng nhập internal.
- [ ] MaxCompute RAM, project roles, DataWorks workspace permissions được tách biệt.
- [ ] Có LabelSecurity/masking/download controls cho dữ liệu nhạy cảm.
- [ ] Có lifecycle, backup/restore strategy, legal hold và audit hoạt động.
- [ ] Có metric freshness/completeness/validity/uniqueness và báo cáo source reconciliation.
- [ ] Có dashboard/BI serving layer phù hợp; không sử dụng MaxCompute batch trực tiếp cho từng request OLTP.
- [ ] Có báo cáo billing compute/storage/download/DataWorks/OSS, phân loại owner và alerts.
- [ ] Có runbook tình huống source thiếu, partition rỗng, SQL sai, late event, schema drift và quá hạn SLA.

## 23. Nguồn tài liệu chính thức Alibaba Cloud tham khảo

Các tài liệu được đối chiếu với sản phẩm năm **2026**; khi triển khai phải xác minh phiên bản, Region, table type, quota và quyền thực tế:

- [MaxCompute — Overview of external tables](https://www.alibabacloud.com/help/en/maxcompute/overview-11) — internal/external compute, data warehouse và lakehouse.
- [MaxCompute — Storage overview](https://www.alibabacloud.com/help/en/maxcompute/user-guide/storage-overview) — managed columnar storage, storage/compute separation (09/2026).
- [MaxCompute — Create and manage projects](https://www.alibabacloud.com/help/en/maxcompute/user-guide/manage-projects-in-the-new-maxcompute-console) — project setup, quyền và an toàn dữ liệu (10/2026).
- [MaxCompute — CREATE TABLE](https://www.alibabacloud.com/help/en/maxcompute/create-table) — partitioned tables, clustering, CTAS và giới hạn (08/2026).
- [MaxCompute — Partition](https://www.alibabacloud.com/help/en/maxcompute/user-guide/partition) — partition pruning, multi-level partitions (09/2026).
- [MaxCompute — INSERT INTO/INSERT OVERWRITE](https://www.alibabacloud.com/help/en/maxcompute/insert-or-update-data-into-a-table-or-a-static-partition) — append so với overwrite (09/2026).
- [MaxCompute — Dynamic partitions](https://www.alibabacloud.com/help/en/maxcompute/insert-or-overwrite-data-into-dynamic-partitions) — phân vùng được resolve từ SELECT (10/2026).
- [MaxCompute — VALUES](https://www.alibabacloud.com/help/en/maxcompute/values) — dữ liệu SQL lab nạp nhỏ (08/2026).
- [MaxCompute — Window functions / ROW_NUMBER](https://www.alibabacloud.com/help/en/maxcompute/row-number) — khử trùng dựa trên partition key/order (06/2026).
- [MaxCompute — Lifecycle](https://www.alibabacloud.com/help/en/maxcompute/user-guide/lifecycle) — retention theo LastModifiedTime (09/2026).
- [MaxCompute — Manage lifecycle](https://www.alibabacloud.com/help/en/maxcompute/lifecycle-management-operations) — tác động khi partition/table hết hạn (09/2026).
- [MaxCompute — Data transfer using DataWorks](https://www.alibabacloud.com/help/en/maxcompute/use-dataworks-data-integration-to-run-data-synchronization-jobs) — batch/real-time integration (08/2026).
- [MaxCompute — Data tunneling overview](https://www.alibabacloud.com/help/en/maxcompute/overview-of-dts) — standard Tunnel và Stream Tunnel (07/2026).
- [MaxCompute — OSS external tables](https://www.alibabacloud.com/help/en/maxcompute/access-external-tables/) — SerDe/format, OSS Role, Region và 2 GB file limit (10/2026).
- [MaxCompute — LOAD](https://www.alibabacloud.com/help/en/maxcompute/load-2) — LOAD INTO/OVERWRITE từ external data (09/2026).
- [DataWorks — Scheduled workflow orchestration](https://www.alibabacloud.com/help/en/dataworks/user-guide/workflow) — DAG dependencies và lịch T+1 (09/2026).
- [DataWorks — Scheduling parameter formats](https://www.alibabacloud.com/help/en/dataworks/user-guide/supported-formats-for-scheduling-parameters) — business date, scheduled time, syntax (10/2026).
- [DataWorks — Configure scheduling parameters](https://www.alibabacloud.com/help/en/dataworks/user-guide/configure-and-use-scheduling-parameters) — placeholder mapping và validation (08/2026).
- [MaxCompute — Permissions overview](https://www.alibabacloud.com/help/en/maxcompute/user-guide/permissions) — RAM user/role, project ACL/policy và Download controls (07/2026).
- [MaxCompute — LabelSecurity](https://www.alibabacloud.com/help/en/maxcompute/user-guide/label-based-access-control) — dữ liệu nhạy cảm và level-based access (05/2026).
- [MaxCompute — Billing methods](https://www.alibabacloud.com/help/en/maxcompute/overview-price) — compute/storage/download và backup retention (10/2026).
- [DataWorks — Batch synchronization concepts](https://www.alibabacloud.com/help/en/dataworks/user-guide/supported-data-source-types-and-read-and-write-operations) — source types, periodic/incremental batch, CDC (10/2026).

**Kết luận:** MaxCompute phù hợp làm nền tảng **xử lý phân tích theo lô** và lưu kho dữ liệu lớn trên Alibaba Cloud; DataWorks điều phối ingestion và DAG, còn các hệ OLTP/serving giữ trách nhiệm riêng. Một thiết kế tốt phải kết hợp **partition pruning, SQL đúng grain, idempotent rerun, data quality gates, security và FinOps**. Không triển khai câu lệnh overwrite/drop trong Production nếu chưa có nguồn dữ liệu đầy đủ, bản kiểm tra chất lượng và phê duyệt theo quy trình.


