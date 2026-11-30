# Data Lake Formation và quản lý metadata của data lake trên Alibaba Cloud

> **Chương:** Nền tảng dữ liệu và phân tích  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Bối cảnh:** Xây dựng và vận hành ứng dụng Java/Spring Boot trên Alibaba Cloud; dữ liệu nghiệp vụ phát sinh trong RDS, OSS, ECS, ACK hoặc SAE và được đưa vào nền tảng phân tích. Bài học tập trung vào **Alibaba Cloud Data Lake Formation (DLF)** để tổ chức catalog, mô tả dữ liệu trong data lake, quản lý vòng đời metadata, phối hợp truy vấn bằng engine phân tích và thiết kế quyền truy cập an toàn.

## 1. Bài toán: có hàng terabyte trên OSS nhưng không biết dữ liệu nào là gì

Một cửa hàng trực tuyến sử dụng Spring Boot và Alibaba Cloud RDS for MySQL để ghi đơn hàng. Hệ thống đẩy event, logs và dữ liệu phân tích lên Object Storage Service (OSS). Sau một năm, bucket chứa rất nhiều file:

```text
oss://company-data-lake/
  orders/2026/11/29/a001.json
  orders/2026/11/29/a002.json
  export/order_20261129.csv
  events/date=2026-11-29/hour=10/part-01.parquet
  events/date=2026-11-29/hour=11/part-02.parquet
  sandbox/orders-backup-final-v2.csv
  unknown/5f2d8c.bin
```

Nhóm phân tích đặt câu hỏi: file nào chứa giao dịch hoàn tất? Schema có những cột nào? Cột `paid_at` đang là UTC hay giờ Việt Nam? Dữ liệu nào được phép cho bộ phận marketing đọc? Nếu một partition mới được upload, làm sao Spark truy vấn được ngay? Nếu ứng dụng đổi kiểu của `order_total`, ai sẽ phát hiện những bảng phân tích bị ảnh hưởng?

OSS **lưu object**, nhưng tên file/bucket tự nó không giải thích quan hệ giữa **dataset, bảng, schema, partition, owner, định dạng, chất lượng và chính sách quyền**.

**Data Lake Formation (DLF)** của Alibaba Cloud hỗ trợ bài toán tổ chức và quản trị metadata cho data lake qua các khả năng catalog/quản lý dữ liệu được sản phẩm và phiên bản cung cấp. DLF không phải “nơi chứa mọi file”: dữ liệu vật lý thường nằm trong OSS hoặc các hệ thống khác; DLF quản lý **thông tin mô tả** để các công cụ hợp lệ có thể khám phá và sử dụng.

### 1.1. Bạn sẽ học được gì?

1. Phân biệt **data lake**, **object storage**, **data catalog/metastore**, **query engine**, **ETL/ELT** và **data warehouse**.
2. Hiểu các đối tượng metadata như catalog, database, table, column, partition, location, owner và properties; không lẫn metadata với file thực.
3. Thiết kế các vùng `raw/bronze`, `clean/silver`, `serving/gold` trên OSS với tiêu chuẩn đặt tên và ownership.
4. Tạo hoặc đăng ký bảng trong DLF theo cách mà edition/engine hỗ trợ; kiểm tra Spark/SQL engine nhìn thấy cùng schema.
5. Quản lý metadata partition, schema evolution, file format, snapshot và cập nhật khi dữ liệu thay đổi.
6. Phân tích quyền ở **hai lớp khác nhau**: DLF/catalog và **OSS/RAM/data engine**, tránh ngộ nhận phân quyền metadata đồng nghĩa cấm truy cập file thô.
7. Kết hợp RDS CDC/batch, Spark trên EMR, Spring Boot, DataWorks hoặc công cụ phù hợp thành một pipeline có kiểm thử.
8. Theo dõi metadata freshness, lineage, data quality, hiệu năng, bảo mật, chi phí và khôi phục sự cố.

**Phạm vi và độ tin cậy:** Alibaba Cloud DLF có thể thay đổi khả năng giữa phiên bản/edition, Region, giao diện quản trị và cách tích hợp với EMR, Spark, DataWorks, MaxCompute, Hologres hoặc các engine khác. Những ví dụ SQL dưới đây thuộc **engine đọc/ghi dữ liệu**, không phải lời khẳng định DLF Console là một SQL engine. Các tên trường giao diện, metadata API, crawler/discovery, quản trị quyền, lakehouse table format và tính năng lineage phải được **xác minh trên DLF và engine đang dùng**. Không dùng pseudo-schema ví dụ như API chính thức.

## 2. Đặt DLF vào đúng vị trí của kiến trúc Alibaba Cloud

| Thành phần | Trách nhiệm chính | Không tự động thực hiện |
| --- | --- | --- |
| **OSS** | Lưu objects, file Parquet/JSON/CSV, lifecycle/retention | Hiểu schema và quan hệ nghiệp vụ của từng file |
| **DLF / Data Catalog** | Quản lý metadata được hỗ trợ: cấu trúc bảng, partition, nguồn dữ liệu, quản trị catalog | Truy vấn SQL, sửa mọi file lỗi, bảo đảm mọi engine enforce quyền |
| **EMR/Spark/engine phân tích** | Đọc file, thực thi SQL/jobs, xử lý và tính toán | Tự đồng bộ metadata DLF khi chưa cấu hình tích hợp |
| **RDS** | Giao dịch OLTP, source of truth cho đơn hàng | Là data lake phục vụ scan hàng tỷ logs tối ưu |
| **DataWorks/ETL/CDC** | Điều phối, đồng bộ, xử lý pipeline theo tính năng cụ thể | Tự bảo đảm exactly-once hoặc schema hợp lệ mọi bước |
| **MaxCompute/Hologres/warehouse** | Dịch vụ phân tích/lưu trữ/serving theo sản phẩm | Mặc nhiên chia sẻ một namespace hoặc quyền DLF nếu chưa tích hợp |
| **RAM/OSS policy/KMS** | Identity và truy cập tài nguyên cloud/objects | Phân loại business data, tự đặt SQL row-level rule |
| **Quick BI/BI tools** | Trực quan và phân tích | Tự tạo dữ liệu gốc có chất lượng |

### 2.1. Metadata không phải dữ liệu

```mermaid
flowchart LR
    App["Spring Boot / RDS / Events"] --> Ingest["CDC / ETL jobs"]
    Ingest --> OSS["OSS data lake\nraw / curated / serving"]
    Catalog["Alibaba Cloud DLF\ncatalog / schema / partition"] -. "Metadata" .-> OSS
    Catalog --> Engine["EMR Spark / query engine\nđã tích hợp"]
    OSS --> Engine
    Engine --> BI["Dashboards / Analytics"]
    Engine --> DS["Machine learning / reports"]
    RAM["RAM / OSS / engine policies"] -. "Access enforcement" .-> OSS
    RAM -. "Engine-specific permissions" .-> Engine
    Ops["Monitoring / audit / quality"] -. "Observe" .-> Ingest
    Ops -. "Observe" .-> Catalog
```

Một engine biết đường tới OSS file chưa chắc cần DLF để đọc trực tiếp theo path. Ngược lại, một table đã có metadata trong DLF **chưa chắc có file tồn tại** ở location đó, hoặc engine có quyền đọc file.

### 2.2. Vì sao cần một catalog dùng chung?

Nếu mỗi Spark job hardcode một path và tự định nghĩa schema:

- Tên/kiểu cột có thể khác giữa các nhóm.
- Đường dẫn đổi làm hàng loạt ứng dụng hỏng.
- Không ai biết bảng nào là chính thức, bảng nào là thử nghiệm.
- Việc phân quyền khó audit.
- Partition mới không được phát hiện nhất quán.
- Tìm nguồn gốc báo cáo và lịch sử schema phức tạp.

Một catalog có governance giúp **công bố dataset có tên, schema, mô tả, người sở hữu và quy tắc truy cập**. Tuy vậy, catalog chỉ hữu ích khi cập nhật cùng vòng đời dữ liệu thực và được công cụ truy vấn sử dụng đúng cách.

## 3. Các thuật ngữ nền tảng

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Data lake** | Kiến trúc lưu dữ liệu nhiều định dạng, thường dựa trên object storage | OSS chứa JSON/Parquet |
| **Metastore/Catalog** | Kho thông tin mô tả dataset/table | DLF quản lý metadata |
| **Namespace/Database** | Nhóm logic bảng/đối tượng theo cơ chế catalog | `commerce_analytics` |
| **Table** | Dataset có tên và schema dùng để truy vấn | `orders_curated` |
| **Schema** | Danh sách cột, kiểu, cấu trúc và quy tắc liên quan | `order_id STRING`, `total DECIMAL` |
| **Partition** | Phân chia dữ liệu để quản lý và truy vấn chọn lọc | `dt=2026-11-29` |
| **Location** | Vị trí vật lý/định danh dữ liệu | Prefix `oss://.../orders/` |
| **Format** | Cách mã hóa file/table | Parquet, ORC, CSV, JSON, Iceberg khi hỗ trợ |
| **Lineage** | Dữ liệu/bảng được tạo từ nguồn và transformation nào | RDS `orders` → curated `orders` |
| **Schema evolution** | Thay đổi schema theo thời gian | Thêm cột `currency` |
| **Metadata freshness** | Mức độ metadata phản ánh dữ liệu hiện tại | Partition mới đã đăng ký? |
| **Data quality** | Độ đúng, đủ, hợp lệ, duy nhất, kịp thời | `order_id` không NULL |
| **Governance** | Ownership, phân loại, quyền, retention, audit | PII chỉ nhóm được phép đọc |

**Metadata phải có vòng đời như code:** review, version, owner, test, triển khai và rollback. Không coi catalog là danh sách tự động luôn đúng.

## 4. Các lớp metadata: kỹ thuật, nghiệp vụ và vận hành

Một bảng có thể có nhiều loại metadata:

**Metadata kỹ thuật:** tên catalog, database, table, column, data types, serialization, file format, OSS location, partition columns, engine table properties.

**Metadata nghiệp vụ:** định nghĩa “doanh thu”, tên owner, nguồn chính thức, data classification, timezone, grain, mức refresh, điều kiện loại trừ đơn hủy.

**Metadata vận hành:** pipeline ID, job run ID, ingestion timestamp, checksum/count, last successful refresh, DQ test status, lineage, retention deadline, SLA và cảnh báo.

### 4.1. Mẫu mô tả dataset cho nhóm kỹ thuật

```yaml
# HỢP ĐỒNG METADATA MINH HỌA, KHÔNG PHẢI SCHEMA DLF API.
dataset_id: commerce.orders_curated
owner: data-platform
business_owner: commerce-analytics
purpose: Completed and paid orders for daily reporting
source_of_truth: rds-commerce.orders
storage:
  provider: alibaba-oss
  region: <actual-region>
  location: oss://<approved-bucket>/silver/orders/
  format: parquet
schema:
  - {name: order_id, type: string, nullable: false}
  - {name: tenant_id, type: string, nullable: false}
  - {name: paid_at_utc, type: timestamp, nullable: true}
  - {name: total_amount, type: "decimal(18,2)", nullable: false}
  - {name: currency, type: string, nullable: false}
partitions: [dt]
time_policy: event instants are UTC; dt represents UTC processing date
pii: restricted
expected_refresh: hourly
retention: per-approved-data-policy
quality_checks:
  - order_id_not_null
  - order_id_unique_per_business_key
  - nonnegative_total_for_applicable_status
```

Không đưa plaintext secrets, AccessKeys, password, customer email hoặc raw PII vào description/tags. Metadata thường được nhiều nhóm khám phá; chính bản thân nó có thể lộ thông tin về hệ thống nếu không kiểm soát quyền.

### 4.2. Định nghĩa một bảng chưa đủ

Ví dụ `total_amount DECIMAL(18,2)` không nói rõ đó là tổng đã trừ hoàn tiền, gồm thuế hay không, đơn vị tiền tệ, hay một order có thể có nhiều payment. Bảng phục vụ BI phải có **business semantics**; nếu không, cùng một cột có thể sinh ra hai báo cáo “doanh thu” khác nhau dù SQL đều chạy thành công.

## 5. Hiểu đối tượng Catalog → Database → Table → Partition

Một mô hình khái quát thường gặp ở các hệ thống metastore:

```text
Catalog (theo phạm vi DLF/engine hỗ trợ)
└── Database: commerce_analytics
    ├── Table: orders_raw
    │   └── Partitions: dt=2026-11-29, dt=2026-11-30
    ├── Table: orders_curated
    │   ├── Columns: order_id, tenant_id, paid_at_utc, total_amount, currency
    │   ├── Partitions: dt=...
    │   └── Location: oss://bucket/silver/orders/
    └── Table: daily_revenue
        ├── Columns: dt, currency, revenue
        └── Location: oss://bucket/gold/daily-revenue/
```

**Chú ý phiên bản:** không phải DLF edition nào cũng biểu diễn hierarchy/catalogs hay quyền trên từng cấp bằng cùng một tên màn hình/API. Các phần sau sử dụng **khái niệm metastore tiêu chuẩn**; bước mapping vào DLF thực tế phải theo tài liệu và connector engine đang dùng.

### 5.1. Table name khác Object prefix

Có thể có:

```text
Logical table: commerce_analytics.orders_curated
Physical prefix: oss://company-data-lake/silver/orders/
```

Đổi table name/alias trong metastore không tự di chuyển hàng nghìn objects trên OSS. Đổi OSS prefix mà không cập nhật table location có thể khiến query trả rỗng hoặc lỗi file not found.

### 5.2. Catalog metadata và table format metadata

Với một bảng Parquet đơn giản, catalog có thể lưu schema, partitions và location. Với định dạng table transactional như **Apache Iceberg** khi stack hỗ trợ, còn có **table metadata/snapshots/manifests** quản lý danh sách data files và phiên bản dữ liệu. Không nhầm metadata cấp DLF với toàn bộ metadata nội tại của Iceberg.

## 6. Thiết kế vùng lưu trữ trên OSS

Một data lake có governance rõ nên phân vùng theo mức xử lý và quyền.

| Zone | Nội dung | Nguồn | Đặc điểm |
| --- | --- | --- | --- |
| **Raw/Bronze** | Dữ liệu nạp gần nguyên trạng, có audit/replay | CDC từ RDS, events, logs | Có schema drift; hạn chế người đọc |
| **Clean/Silver** | Dữ liệu chuẩn hóa, deduplicate, parse types | ETL/Spark | Có kiểm thử chất lượng |
| **Serving/Gold** | KPI/bảng tổng hợp phục vụ BI/ML | Từ Silver | Có định nghĩa nghiệp vụ và SLA |
| **Quarantine** | Bản ghi không hợp lệ chờ xử lý | Validate/ETL | Hạn chế truy cập, retention riêng |
| **Sandbox** | Thử nghiệm có TTL/owner | Nhóm phân tích | Không được coi là nguồn chính thức |

### 6.1. Ví dụ OSS prefix

```text
oss://acme-data-lake/
  raw/
    commerce/orders/
      ingest_dt=2026-11-29/hour=10/part-0001.json.gz
  silver/
    commerce/orders/
      dt=2026-11-29/part-00001.parquet
  gold/
    commerce/daily_revenue/
      dt=2026-11-29/part-00001.parquet
  quarantine/
    commerce/orders/
      ingest_dt=2026-11-29/rejected-0001.json
  _control/
    manifests/
    pipeline-audit/
```

Tên bucket là giả định, không có quyền đọc/ghi mặc định. `oss://` là cú pháp khái niệm; **scheme và OSS filesystem connector** thật trong Spark/EMR phụ thuộc phiên bản, plugin và cấu hình. Không copy một path như thể engine nào cũng hiểu được.

### 6.2. Phân quyền theo zone

- Raw thường chứa dữ liệu gốc/PII và cần hạn chế hơn Gold.
- Gold dành cho báo cáo không có PII có thể cấp cho nhiều nhóm hơn.
- Quarantine có thể chứa bản ghi lỗi giàu thông tin nhạy cảm, không mở cho mọi analyst.
- OSS bucket và KMS key nên có quyền theo service identity/role; không dùng public-read.
- Lifecycle/retention khác nhau theo zone và ràng buộc nghiệp vụ.

### 6.3. Không đặt object name là chứng chỉ dữ liệu đúng

Một file nằm dưới `silver/` không chứng minh nó đã qua quality checks. Muốn công bố là curated, pipeline phải tạo manifest/quality signal, xác nhận schema và commit/visibility theo phương án được thiết kế. Không chuyển prefix của file lỗi sang `silver` để biến nó thành “đã sạch”.

## 7. Từ RDS và ứng dụng Spring Boot tới data lake

Một luồng điển hình:

```mermaid
flowchart LR
    App["Spring Boot order-service"] --> RDS[("RDS MySQL\nOLTP")]
    App --> Outbox["Transactional outbox\nnếu cần sự kiện"]
    RDS --> CDC["DTS / DataWorks / ETL\nchọn theo hỗ trợ"]
    Outbox --> MQ["Durable message bus\nkhi sử dụng"]
    MQ --> Ingest["Stream/batch ingestion"]
    CDC --> Raw["OSS Raw\nappend/CDC events"]
    Ingest --> Raw
    Raw --> Transform["EMR Spark / ETL"]
    Transform --> Clean["OSS Silver\nParquet"]
    Clean --> Quality["DQ + publish"]
    Quality --> Catalog["DLF metadata"]
    Catalog --> BI["Approved query engine / BI"]
```

**Đây là kiến trúc có thể xây**, không khẳng định một connector DTS/Message Queue/DataWorks luôn hoạt động trực tiếp với mọi chế độ DLF. Cần kiểm tra hỗ trợ sản phẩm, Region, dữ liệu và quyền.

### 7.1. Snapshot và CDC có thể gây trùng lặp

Trong nạp dữ liệu từ RDS:

- Một lần full snapshot ban đầu có thể chứa các row.
- CDC sau đó có update/delete hoặc các event trùng ở cửa sổ chuyển giao.
- “Append mọi event vào Parquet và COUNT” không đồng nghĩa số đơn hàng hiện tại.
- Cần khoá nghiệp vụ, ordering/LSN/binlog position, schema version và dedup/merge logic.
- Nên lưu metadata ingestion: nguồn, thời điểm, batch ID và watermark.

### 7.2. Raw nên đủ thông tin để replay

Một record CDC giả định:

```json
{
  "source": "rds-commerce",
  "table": "orders",
  "operation": "UPDATE",
  "primary_key": {"order_id": "o-001"},
  "event_time_utc": "2026-11-29T02:00:00Z",
  "ingested_at_utc": "2026-11-29T02:00:05Z",
  "schema_version": 3,
  "payload": {
    "status": "PAID",
    "total_amount": "125000.00",
    "currency": "VND"
  }
}
```

Đây là **schema logic minh họa**, không phải định dạng event thực của DTS/CDC Alibaba Cloud. Nếu có PII, cần masking/hạn chế quyền ngay cả ở raw và log ETL.

### 7.3. Metadata catalog không khôi phục được event đã mất

DLF ghi rằng table `orders_raw` có cột `operation` và location `raw/orders`, nhưng không thay thế outbox, CDC offset checkpoint hay backup RDS. Nếu pipeline mất một khoảng binlog, chỉ sửa metadata table không tái tạo được giao dịch đã mất.

## 8. Chọn định dạng file và table cho data lake

| Định dạng | Ưu điểm | Điểm cần cân nhắc |
| --- | --- | --- |
| JSON Lines | Dễ nạp event, schema linh hoạt, dễ kiểm tra | Scan tốn tài nguyên, types dễ thiếu nhất quán |
| CSV | Tương thích rộng, đơn giản | Escape/quote/null/encoding, schema không tự mô tả |
| Parquet | Columnar, nén, predicate pushdown theo engine | Cần schema, file compaction và quản lý partition |
| ORC | Columnar, phù hợp hệ sinh thái Hive/engines hỗ trợ | Tương thích/phân tích phụ thuộc engine |
| Apache Iceberg | Table metadata, snapshots và thay đổi dữ liệu theo tính năng engine | Cần catalog/connector/version tương thích, maintenance |
| Apache Hudi/Delta Lake | Upsert/transactions theo công nghệ | Khả năng tích hợp DLF/EMR thay đổi theo version |

**Không giả định DLF tự hỗ trợ đọc, ghi, time travel và tối ưu mọi table format kể trên.** Khả năng phụ thuộc bản DLF, EMR/Spark, connector và engine. Với một data lake mới, chọn format dựa vào update pattern, latency, concurrency và công cụ được tổ chức hỗ trợ thực tế.

### 8.1. Khi nào Parquet hợp lý?

Curated order analytics thường cần quét một số cột trên hàng triệu đơn hàng, lọc theo ngày, tính doanh thu theo currency. Parquet giảm dữ liệu đọc so với JSON/CSV vì lưu theo cột và hỗ trợ compression/predicate pushdown khi engine tương thích.

Tuy nhiên, hàng triệu file Parquet vài kilobyte có thể làm engine tốn thời gian listing/open files. **Small-file problem** là lý do phải thiết kế batch size, compaction và partition đúng.

## 9. Chuẩn hóa table contract trước khi đăng ký vào DLF

Ví dụ bảng `orders_curated`:

| Cột | Kiểu logic | Null? | Diễn giải |
| --- | --- | --- | --- |
| `order_id` | STRING | Không | Mã đơn hàng opaque; không dùng làm PII |
| `tenant_id` | STRING | Không | Tenant đã xác thực từ nguồn dữ liệu |
| `paid_at_utc` | TIMESTAMP | Có | Instant thanh toán theo UTC contract |
| `total_amount` | DECIMAL(18,2) | Không | Số tiền theo đơn vị currency, chưa làm tròn bằng FLOAT |
| `currency` | STRING | Không | Mã tiền tệ có validation |
| `status` | STRING | Không | Trạng thái đơn hàng có enum được version |
| `updated_at_utc` | TIMESTAMP | Không | Thời điểm cập nhật event/projection |
| `dt` | STRING/DATE theo engine | Không | Partition ngày UTC theo contract |

### 9.1. Vì sao cần cả schema và định nghĩa nghiệp vụ?

`total_amount` ở báo cáo “đơn đã trả tiền” có thể khác tổng trước khuyến mãi và hoàn tiền. Chỉ biết `DECIMAL(18,2)` chưa nói liệu dùng đơn vị VND hay USD, đã bao gồm thuế chưa hay event là transaction hay snapshot row. Catalog nên có mô tả và owner để người đọc biết **ngữ nghĩa**.

### 9.2. Không dùng FLOAT cho số tiền

Khi dữ liệu từ RDS `DECIMAL` sang Spark/Parquet, chọn decimal precision/scale phù hợp. Float/double không biểu diễn chính xác mọi số thập phân; phép cộng doanh thu có thể lệch. Schema evolution cũng phải kiểm tra precision overflow, đặc biệt khi tăng số lượng giao dịch hoặc thêm currency.

### 9.3. Time zone là metadata nghiệp vụ

`paid_at_utc` phải có contract rõ: thời điểm tuyệt đối UTC, precision và cách serialize. `dt` có thể là **ngày xử lý UTC**, khác **ngày thanh toán theo thị trường**. Nếu dashboard cần doanh thu ngày ở Việt Nam, chuyển time range theo `Asia/Ho_Chi_Minh` trước khi aggregate. Đừng coi partition `dt=2026-11-29` đương nhiên là ngày theo zone của khách hàng.

## 10. Quy trình tạo Data Catalog/Database/Table trên DLF

**Preflight bắt buộc:** xác minh tên sản phẩm DLF edition/Region, quyền người thao tác, VPC/OSS access, engine tích hợp, khả năng metastore và catalog API. Tên nút, field trong Console và cách gắn engine có thể khác.

### 10.1. Bước A — Tạo và phân quyền catalog

1. Chọn Alibaba Cloud account, Region và workspace/data lake được phê duyệt.
2. Bật hoặc truy cập DLF theo edition có quyền sử dụng.
3. Xác nhận catalog mặc định hoặc tạo catalog nếu sản phẩm hỗ trợ phân cấp đó.
4. Quy hoạch database namespace, owner và naming rules.
5. Thiết lập principal/role có quyền catalog metadata theo mô hình DLF thực tế.
6. Tách quyền của **platform administrator**, **pipeline writer** và **analyst reader**.
7. Ghi audit trail cho thay đổi metadata và IAM/OSS.

### 10.2. Bước B — Tạo database logic

Ví dụ:

```text
Catalog: approved-default-or-named-catalog
Database: commerce_analytics
Owner: data-platform
Purpose: Analytics for paid orders
Location: oss://approved-bucket/silver/commerce/
```

Đây là bảng thông tin kế hoạch, **không phải JSON request có thể gửi thẳng vào OpenAPI DLF**. Không hardcode bucket production trong repo public.

### 10.3. Bước C — Đăng ký table

Xác nhận tối thiểu:

- Table name và owner.
- Storage location tồn tại.
- File format và serialization tương ứng.
- Column names/types/nullable theo engine/catalog.
- Partition columns và loại partition.
- Description, classification/tags nếu có.
- Data refresh policy và lineage reference.
- Ai được sửa schema/location hoặc drop table?
- Engine nào cần thấy metadata và connector nào cung cấp visibility?

### 10.4. Bước D — Kiểm chứng bằng query engine

Đăng ký metadata thành công trong DLF **chưa đủ**. Dùng engine đã được tích hợp:

1. List database/table.
2. Describe schema.
3. Read một partition nhỏ.
4. Đối chiếu row count và sample với manifest/source.
5. Test người đọc được phép.
6. Test người không được phép.
7. Test nếu object/file không tồn tại và metadata stale.

Nếu engine không thấy table, điều tra **DLF metastore/catalog integration** và permission của engine, không tạo table trùng trong một metastore khác chỉ để truy vấn chạy.

## 11. SQL ví dụ: đăng ký external Parquet table

Ví dụ sau thuộc **Spark SQL/Hive-style syntax** trên engine đã cấu hình DLF catalog/metastore thích hợp; **không phải SQL chạy bên trong DLF Console**. Khả năng dùng `USING PARQUET`, `LOCATION`, `CREATE EXTERNAL TABLE` và partition discovery phụ thuộc catalog adapter và Spark/Hive version.

```sql
-- MẪU SPARK SQL CHO LAB: chỉnh theo catalog/engine thực.
CREATE DATABASE IF NOT EXISTS commerce_analytics;

CREATE TABLE IF NOT EXISTS commerce_analytics.orders_curated (
    order_id STRING,
    tenant_id STRING,
    paid_at_utc TIMESTAMP,
    total_amount DECIMAL(18,2),
    currency STRING,
    status STRING,
    updated_at_utc TIMESTAMP,
    dt STRING
)
USING PARQUET
PARTITIONED BY (dt)
LOCATION 'oss://<approved-bucket>/silver/commerce/orders/';
```

**Chú ý quan trọng:** nhiều engine dùng **partition columns trong DDL khác nhau**. Ở một số Spark data source table, partition columns được khai báo trong `CREATE TABLE` như ví dụ; ở Hive SerDe external table, chúng có thể tách trong `PARTITIONED BY (dt STRING)` và sử dụng `STORED AS PARQUET`. Không trộn hai dialect rồi kỳ vọng query chạy trên mọi phiên bản.

### 11.1. Một ví dụ Hive-style khác

```sql
-- MẪU HIVE-SERDE EXTERNAL TABLE: kiểm tra engine compatibility.
CREATE EXTERNAL TABLE commerce_analytics.orders_hive_lab (
    order_id STRING,
    tenant_id STRING,
    total_amount DECIMAL(18,2),
    currency STRING
)
PARTITIONED BY (dt STRING)
STORED AS PARQUET
LOCATION 'oss://<approved-bucket>/silver/commerce/orders_hive_lab/';
```

Hai kiểu table trên có thể không cùng semantics, engine và metadata format. **Chọn một đường đăng ký được hệ thống hỗ trợ** thay vì tạo song song các object trùng tên/đường dẫn ở production.

### 11.2. Không phải cứ tạo table là có dữ liệu

Nếu OSS prefix trống, `SELECT COUNT(*)` có thể trả 0. Nếu files tồn tại nhưng partition metadata chưa được đăng ký, engine có thể không đọc đủ. Nếu files không phải Parquet dù suffix `.parquet`, query có thể thất bại hoặc dữ liệu sai.

## 12. Partition là metadata cực kỳ quan trọng

Giả sử có 3 năm giao dịch nhưng truy vấn chỉ cần ngày 29/11/2026.

```sql
SELECT currency, SUM(total_amount) AS revenue
FROM commerce_analytics.orders_curated
WHERE dt = '2026-11-29'
  AND status = 'PAID'
GROUP BY currency;
```

Nếu `dt` là partition column, engine có thể **partition prune** và chỉ xét prefix của ngày đó, thay vì liệt kê/đọc toàn bộ lake.

### 12.1. Cấu trúc partition trên OSS

```text
silver/commerce/orders/
  dt=2026-11-28/part-00001.parquet
  dt=2026-11-29/part-00001.parquet
  dt=2026-11-29/part-00002.parquet
  dt=2026-11-30/part-00001.parquet
```

Đừng mặc định tên thư mục `dt=...` **tự đồng bộ** với DLF metadata ngay khi một file mới được upload. Tùy engine/catalog, có thể cần explicit add partition, discovery/refresh, repair command hoặc transactional table metadata commit.

### 12.2. Ví dụ kiểm tra partition

```sql
-- Mẫu Hive-compatible engine khi có hỗ trợ:
SHOW PARTITIONS commerce_analytics.orders_curated;

-- Một số triển khai hỗ trợ:
MSCK REPAIR TABLE commerce_analytics.orders_curated;
```

**Cảnh báo:** `MSCK REPAIR TABLE` không được hỗ trợ hoặc có hành vi khác ở từng table format/catalog; có thể tốn nhiều thời gian/liệt kê rất nhiều OSS objects. Không chạy trên prefix lớn trong production chỉ để “làm cho partition hiện lên” mà không dự toán API listing/compute và xác nhận engine.

### 12.3. Partition quá nhỏ là phản tác dụng

Phân partition theo `user_id` với hàng triệu user có thể tạo quá nhiều partitions, metadata overhead lớn và query planning chậm. Cân nhắc:

- Ngày (`dt`) hoặc giờ (`hour`) khi tỷ lệ scan và volume phù hợp.
- Tenant nếu số tenant/usage thực sự hợp lý và access model cần, nhưng tránh cardinality rất lớn.
- Những cột filter phổ biến và phân bố dữ liệu.
- Mức file size, số partition/ngày và query workload.

Partition cardinality là quyết định thiết kế **storage + metadata + compute**, không chỉ thêm một cột vào SQL.

## 13. Metadata freshness: đồng bộ những gì, khi nào?

Có ít nhất bốn trục freshness:

1. **Dữ liệu đã đến OSS chưa?**
2. **Table/partition metadata đã được cập nhật chưa?**
3. **Engine đã refresh/cập nhật catalog cache/snapshot chưa?**
4. **Dữ liệu đã qua quality checks và được công bố cho người dùng chưa?**

Một job ghi file `dt=2026-11-29` thành công nhưng đăng ký partition thất bại sẽ tạo hiện tượng “file có nhưng BI báo không có doanh thu”. Một job chỉ cập nhật metadata trước khi upload xong có thể cho người đọc thấy dữ liệu thiếu một phần.

### 13.1. Publish protocol mẫu

```mermaid
flowchart TD
    Extract["Extract CDC/batch"] --> Stage["Write temporary/staging objects"]
    Stage --> Validate["Schema + row counts + DQ checks"]
    Validate --> Pass{"Valid?"}
    Pass -->|Không| Quarantine["Quarantine + incident"]
    Pass -->|Có| Commit["Publish data / table snapshot\naccording to format"]
    Commit --> Register["Update metadata/partition"]
    Register --> Verify["Read via integrated query engine"]
    Verify --> Mark["Publish ready marker / freshness"]
    Mark --> Consumers["BI / downstream"]
```

**OSS object prefixes không có atomic rename giống filesystem truyền thống trong mọi connector.** Không coi “move staging directory sang final” là giao dịch atomic nếu công cụ thực hiện copy/delete. Với transactional lake table format, dùng cơ chế **snapshot commit** được engine/catalog hỗ trợ; với plain Parquet hãy thiết kế manifest/publish gating và tính nhất quán đọc phù hợp.

### 13.2. Watermark và late-arriving data

Nếu `dt` là ngày sự kiện UTC, dữ liệu đến muộn có thể bổ sung lại một ngày đã công bố. Pipeline phải có **lookback/reprocess policy** và đánh dấu partition cần cập nhật. Không dùng `last_ingest_date` đơn giản để khẳng định tất cả event của ngày cũ đã đầy đủ.

## 14. Schema evolution: thêm, đổi kiểu, xóa cột

Một schema có thể đổi theo thời gian:

```text
Version 1:
  order_id STRING
  total_amount DECIMAL(18,2)
  dt STRING

Version 2:
  order_id STRING
  total_amount DECIMAL(18,2)
  currency STRING          # added
  dt STRING

Version 3:
  order_id STRING
  total_amount DECIMAL(20,4)  # change precision/scale
  currency STRING
  dt STRING
```

Không phải engine nào cũng xử lý schema merge, column defaults, rename và type widening giống nhau. Thêm cột nullable thường dễ hơn đổi kiểu hoặc xóa cột được downstream phụ thuộc.

### 14.1. Ma trận thay đổi

| Thay đổi | Rủi ro | Kiểm thử |
| --- | --- | --- |
| Thêm cột nullable | File cũ có thể trả NULL | Query đọc cả partition cũ/mới |
| Thêm cột NOT NULL | File cũ không có giá trị | Backfill/default/compatibility |
| Đổi INT → BIGINT | Type promotion engine-dependent | Parquet/JDBC schema read |
| DECIMAL precision/scale | Rounding/overflow | Aggregation và financial invariants |
| Đổi tên cột | Downstream SQL có thể fail | Contract/consumer inventory |
| Xóa cột | Mất dữ liệu hoặc query hỏng | Lineage và deprecation period |
| Đổi partition spec | Layout mới/cũ và pruning | Table format migration |
| Đổi timezone semantics | Sai báo cáo lịch sử | Compare instants và local dates |

### 14.2. Quy trình evolution an toàn

1. Tạo proposal có schema diff và business reason.
2. Đối chiếu table format/engine support.
3. Tìm consumers phụ thuộc qua lineage, logs/job definitions khi có.
4. Dùng chiến lược **expand-contract**: thêm field, cập nhật jobs, backfill/đọc tương thích, rồi mới bỏ field cũ.
5. Test trên nhiều partitions, đặc biệt file thuộc schema cũ.
6. Kiểm tra count/checksum, monetary sums và null distribution.
7. Version metadata contract, ghi audit người phê duyệt.
8. Có plan rollback metadata và dữ liệu; chỉ rollback schema catalog có thể không sửa được physical Parquet files đã viết.

## 15. Schema-on-read không có nghĩa schema tùy ý

Data lake thường được mô tả là **schema-on-read** vì file có thể được đọc và diễn giải theo schema khi query. Tuy nhiên:

- File Parquet chứa thông tin schema vật lý; engine còn áp logic table schema/column mapping.
- JSON cho phép nhiều shape, nhưng query engine có thể chuyển các bản ghi lỗi thành NULL hoặc reject theo mode.
- Collation, timezone, DECIMAL, nested structs và arrays có semantics engine-dependent.
- Schema drift không được kiểm soát sẽ khiến dashboard “chạy được nhưng số liệu sai”.

Cần phân loại lỗi:

```text
Invalid JSON line
Missing required field
Unexpected new field
Type mismatch (number -> string)
Decimal overflow
Timezone without offset
Duplicate business key
Late/duplicate CDC event
Unrecognized enum value
```

Lỗi phải được ghi vào quarantine với reason code và source reference; không âm thầm drop bản ghi rồi báo cáo dữ liệu “đầy đủ”.

## 16. Query engine và DLF metastore integration

Một ứng dụng Spark/EMR chỉ nhìn thấy catalog của DLF khi **đã cấu hình integration đúng**. Những quyết định:

- Engine/cluster/workspace nào hỗ trợ DLF catalog hoặc metastore version đang dùng?
- DLF account/Region có khớp với tài nguyên OSS/data engine không?
- Engine service identity có được phép **list/read metadata**?
- Engine runtime identity có quyền **read OSS objects** qua đúng VPC/endpoint?
- Có catalog cache, TTL, refresh hoặc metadata propagation delay không?
- Table format/connector và file system implementation có tương thích?
- Quota/API rate limits của DLF catalog có đáp ứng workload query không?

### 16.1. Trình tự kiểm tra

```sql
-- Chạy trên SQL engine đã kết nối DLF và hỗ trợ dialect thích hợp:
SHOW DATABASES;

SHOW TABLES IN commerce_analytics;

DESCRIBE TABLE commerce_analytics.orders_curated;

SELECT COUNT(*)
FROM commerce_analytics.orders_curated
WHERE dt = '2026-11-29';
```

Các lệnh `SHOW`/`DESCRIBE` khác nhau giữa Spark, Hive, Trino và engine SQL của Alibaba Cloud. Điều quan trọng là kiểm chứng **catalog view và actual data read** trong cùng session/identity.

### 16.2. Nếu engine không nhìn thấy table

Kiểm tra theo thứ tự:

1. Đã chọn đúng engine catalog/database chưa?
2. DLF integration được bật và version tương thích chưa?
3. Quyền truy cập metadata của identity đúng chưa?
4. Table có tạo trong DLF hay trong metastore riêng của engine?
5. Có delay/cache cần refresh theo cách được hỗ trợ không?
6. Nếu thấy table nhưng query lỗi: OSS permissions, region/connector, file format, location và partition metadata.

Không nới quyền thành administrator hoặc cấp OSS `*` chỉ để sửa lỗi không thấy metadata.

## 17. Ví dụ Spark đọc dữ liệu có metadata DLF

Ví dụ Python dành cho một Spark environment **đã cấu hình DLF metastore và OSS connector**:

```python
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

# SparkSession được triển khai trong environment đã được phê duyệt.
spark = SparkSession.builder.appName("orders-revenue-check").getOrCreate()

orders = (
    spark.table("commerce_analytics.orders_curated")
    .where(F.col("dt") == "2026-11-29")
    .where(F.col("status") == "PAID")
)

result = (
    orders.groupBy("currency")
    .agg(F.sum("total_amount").alias("revenue"))
)

result.show(truncate=False)
```

**Không có DLF SDK call trong snippet trên:** `spark.table` chỉ dùng metastore mà Spark environment đã kết nối. Nếu Spark session chưa trỏ đúng DLF, nó có thể báo table không tồn tại hoặc đọc table cùng tên từ metastore khác. Không lấy `show()` làm phương án xuất dữ liệu nhạy cảm ở production logs.

### 17.1. Java/Spark cho nhóm phát triển Java

```java
import org.apache.spark.sql.Dataset;
import org.apache.spark.sql.Row;
import org.apache.spark.sql.SparkSession;

import static org.apache.spark.sql.functions.col;
import static org.apache.spark.sql.functions.sum;

public class OrdersRevenueJob {
    public static void main(String[] args) {
        SparkSession spark = SparkSession.builder()
                .appName("orders-revenue-check")
                .getOrCreate();
        try {
            Dataset<Row> orders = spark.table(
                    "commerce_analytics.orders_curated");

            Dataset<Row> paid = orders
                    .filter(col("dt").equalTo("2026-11-29"))
                    .filter(col("status").equalTo("PAID"));

            Dataset<Row> revenue = paid
                    .groupBy(col("currency"))
                    .agg(sum(col("total_amount")).alias("revenue"));

            revenue.show(false);
        } finally {
            spark.stop();
        }
    }
}
```

Đoạn Java là **core job**; để biên dịch/chạy cần build dependencies và Spark runtime tương thích, driver/executor credentials, classpath và DLF/OSS configuration do platform team cung cấp. Với production, tránh `show()` in hàng chứa PII vào logs; ghi kết quả vào bảng serving hoặc sink có quyền hợp lệ.

### 17.2. Không xử lý hồ sơ tỷ bản ghi trong Spring Boot request thread

Một REST controller Spring Boot không nên mở Spark job quét toàn bộ lake rồi giữ HTTP request chờ hàng phút. Dùng orchestration/batch/async job, xuất aggregate vào serving layer, trả job ID/ready report và phân quyền truy cập. Spring Boot phù hợp làm **API quản lý job và trả kết quả đã tổng hợp**, không phải thay thế compute engine phân tích phân tán.

## 18. Metadata governance và phân quyền nhiều lớp

Một rủi ro lớn là tin rằng “chặn quyền đọc table trong DLF” sẽ tự ngăn mọi cách đọc bytes trên OSS. Thực tế cần phân biệt:

```mermaid
flowchart TB
    Analyst["Analyst / BI identity"] --> Engine["Approved query engine"]
    Engine --> DLF["DLF metadata/catalog"]
    Engine --> OSS["OSS object storage"]
    IAM["RAM / OSS policy / KMS"] -. "AuthZ/AuthN" .-> OSS
    Gov["DLF/engine authorization\nwhen supported"] -. "Catalog/table permission" .-> Engine
    Admin["Platform admin"] --> Gov
    Threat["Principal with raw OSS access"] -. "Có thể bypass engine/table policy" .-> OSS
```

### 18.1. Những lớp kiểm soát cần phối hợp

| Lớp | Câu hỏi bảo mật | Kiểm soát |
| --- | --- | --- |
| RAM | Principal nào được gọi API DLF/OSS/engine? | RAM roles/policies |
| DLF catalog | Ai xem/sửa metadata, catalog/table? | DLF permission/governance theo tính năng |
| SQL engine | Ai được SELECT/WRITE/DDL? Có masking/row filter không? | Engine-specific access controls |
| OSS | Ai GET/LIST/PUT/DELETE object prefix? | Bucket policy/RAM/KMS/VPC |
| Data processing | Job nào được đọc raw PII và ghi silver? | Job identity và secrets |
| Application | Tenant nào được xem dữ liệu của tenant nào? | Spring Security/service authorization |
| Audit | Ai truy cập hay thay metadata? | Audit logs phù hợp từng dịch vụ |

**Nguyên tắc:** bảng `orders_curated` bị ẩn với analyst không bảo đảm người đó không đọc được `oss://.../silver/orders/` bằng SDK nếu RAM/OSS vẫn cho quyền. Cần chặn **đường truy cập file thô** hoặc thiết kế chỉ cho đọc qua engine enforce quyền.

### 18.2. Các vai trò ví dụ

- **Data platform admin:** quản trị catalog, pipeline, permissions và governance; không dùng root cho thao tác thường ngày.
- **ETL writer:** đọc prefix raw được duyệt, ghi silver, tạo/cập nhật partition metadata thuộc phạm vi sở hữu.
- **Analyst reader:** chỉ SELECT các bảng Gold phù hợp; không có OSS raw direct read nếu policy yêu cầu.
- **Data steward:** quản lý mô tả, classification và data quality definitions trong phạm vi được cấp.
- **Auditor:** xem policy/audit/trạng thái dữ liệu theo quyền; không có quyền xóa log.
- **Spring Boot runtime:** chỉ đọc serving result/metadata cần thiết, không cấp DLF admin hoặc OSS bucket wildcard.

Các quyền cụ thể phụ thuộc cơ chế IAM/DLF/engine của edition; role names chỉ là mô hình tổ chức.

## 19. PII, retention, encryption và data classification

Dữ liệu đơn hàng có thể gồm email, số điện thoại, địa chỉ, tên người mua và lịch sử mua hàng. Tạo bảng trong DLF không có nghĩa dữ liệu được phép công khai cho mọi analyst.

### 19.1. Phân loại cột

| Cột | Phân loại minh họa | Hành động |
| --- | --- | --- |
| `order_id` | Internal | Có thể xuất dạng opaque ID |
| `tenant_id` | Internal/restricted | Bảo vệ tenant boundary |
| `buyer_email` | PII | Mask/hash hoặc loại khỏi serving |
| `delivery_address` | Sensitive PII | Chỉ role nghiệp vụ cần thiết |
| `total_amount` | Business confidential | Hạn chế ngoài nhóm được duyệt |
| `currency` | Low sensitivity | Cho phép trong aggregate |
| `paid_at_utc` | Internal | Thận trọng khi kết hợp định danh cá nhân |
| `dt` | Low sensitivity | Có thể dùng partition/filter |

### 19.2. Security controls

- OSS server-side encryption theo lựa chọn được hỗ trợ (SSE/KMS) và quản trị key rotation/access.
- TLS cho data in transit giữa app/ETL/query engine và các dịch vụ.
- RAM roles/temporary credentials; không nhúng AccessKey vào Spark config/Notebook public.
- OSS bucket policy/private VPC endpoint và hạn chế direct access.
- Query-engine masking/row filters **chỉ khi engine thực sự hỗ trợ**, kiểm tra negative tests.
- Kết quả BI được aggregate/masked, không chứa raw PII tùy tiện.
- Lifecycle/retention và deletion requests cần được áp tới **objects, snapshots, partitions, backups, derived tables**, không chỉ metadata record.
- Đánh giá data residency nếu đồng bộ Region hoặc cấp quyền cross-account.

### 19.3. Xóa metadata không xóa dữ liệu

`DROP TABLE` hoặc xóa metadata entry có thể **không xóa OSS objects**; ngược lại, xóa prefix OSS có thể làm table tồn tại nhưng trỏ vào dữ liệu không còn. Semantics phụ thuộc external/managed table format và engine. Trước thao tác xóa cần backup, kiểm tra dependency, yêu cầu pháp lý, khóa KMS, lifecycle/snapshot và quyền thực tế. Không chạy `DROP TABLE` production chỉ để dọn catalog.

## 20. Lineage: nguồn → biến đổi → bảng đích

Ví dụ:

```text
RDS commerce.orders
  → DTS/CDC extraction
  → OSS raw/commerce/orders
  → EMR Spark normalize/deduplicate
  → OSS silver/commerce/orders
  → DLF table commerce_analytics.orders_curated
  → SQL daily revenue aggregation
  → Gold daily_revenue
  → Quick BI dashboard
```

Một lineage hữu ích chứa:

- Source dataset/table/event stream.
- Job/pipeline version và execution ID.
- Input/output partitions và thời điểm.
- Transformation business logic.
- Schema contract version.
- Owner và lịch sử phê duyệt.
- Chất lượng và trạng thái publish.

**Không mặc định DLF tự thu thập lineage của mọi Spark SQL, DataWorks job và BI dashboard.** Tính năng lineage tự động, khả năng liên thông và độ chi tiết column-level phụ thuộc tích hợp. Nếu không có, giữ lineage trong pipeline manifest/data contract và tooling governance khác được tổ chức phê duyệt.

### 20.1. Vì sao lineage cần trước schema change?

Khi muốn đổi `total_amount` thành `decimal(20,4)`, cần biết bảng nào, report nào, model ML nào dựa vào cột đó. Không có lineage, nhóm thường phát hiện lỗi sau khi BI báo số sai. Lineage kết hợp test consumer contracts giúp phát hiện trước deploy.

## 21. Data quality và metadata quality

**Metadata đúng kiểu chưa chắc dữ liệu đúng nghiệp vụ.** Hai mức kiểm thử:

### 21.1. Metadata checks

- Table tồn tại đúng catalog/DB.
- Schema khớp data contract được phê duyệt.
- OSS location trỏ đúng bucket/prefix môi trường.
- Partition mới đã publish/được discover đúng.
- Owner, classification, retention, lineage có giá trị hợp lệ.
- Không có metadata object mồ côi sau cleanup.
- Không có quyền broad grants ngoài policy.

### 21.2. Data checks

- `order_id`/`tenant_id` không NULL.
- Duplicate business keys được giải quyết.
- Amount/currency theo contract, không overflow.
- CDC deletes/updates có xử lý nhất quán.
- Counts đối chiếu RDS theo snapshot/watermark được định nghĩa.
- Tỷ lệ late records dưới ngưỡng SLO.
- Không có dữ liệu của tenant khác trong aggregate.
- Báo cáo theo UTC/local business zone chính xác.

### 21.3. DQ query ví dụ

```sql
SELECT
  COUNT(*) AS row_count,
  COUNT_IF(order_id IS NULL) AS null_order_ids
FROM commerce_analytics.orders_curated
WHERE dt = '2026-11-29';
```

`COUNT_IF` không có ở tất cả SQL engines/dialects. Có thể dùng biểu thức phổ biến hơn:

```sql
SELECT
  COUNT(*) AS row_count,
  SUM(CASE WHEN order_id IS NULL THEN 1 ELSE 0 END)
    AS null_order_ids
FROM commerce_analytics.orders_curated
WHERE dt = '2026-11-29';
```

Tương tự, một row-count lệch không chứng minh dữ liệu mất nếu hai bên đang dùng **khác định nghĩa snapshot/late-arrival/deleted rows**. DQ baseline phải xác định semantics trước.

## 22. Stale metadata, orphan files và sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Table không xuất hiện | Catalog/metastore sai, permission thiếu | Engine integration, DLF scope |
| Table hiện nhưng query 0 rows | Location trống hoặc partition chưa đăng ký | OSS objects, partitions |
| Partition mới không query được | Catalog freshness/registration | Publish job, refresh/discovery |
| Query `file not found` | File đã xóa/di chuyển nhưng metadata cũ | Object listing, location |
| Type mismatch | Schema evolution không tương thích | Parquet physical schema, catalog schema |
| Revenue bị nhân đôi | CDC snapshot + events bị double count | Dedup keys, watermarks |
| Query quá chậm | Small files, quá nhiều partitions, scan rộng | File sizes, pruning, EXPLAIN |
| Analyst bị deny | DLF/engine hoặc OSS permission | Principal/role tại từng layer |
| Analyst đọc được raw trái phép | OSS direct grants quá rộng | Bucket/RAM policy |
| Dữ liệu sau delete vẫn tồn tại | Orphan files/snapshots/backups | Retention, table format cleanup |
| Lineage thiếu | Integration chưa hỗ trợ/không thu thập | Job manifest, connector |
| BI số liệu cũ | Serving layer chưa refresh | Gold job version, watermark |
| Spark đọc sai cột | Schema/catalog/format drift | DDL, Parquet metadata, schema tests |
| Cost tăng mạnh | OSS requests + compute + logs | Query scan, small files, retention |

### 22.1. Orphan objects và metadata orphan

- **Orphan data files:** OSS objects tồn tại nhưng không còn thuộc bảng/snapshot hiện hành.
- **Orphan metadata:** table/partition còn trong catalog nhưng data prefix đã xóa hoặc không còn hợp lệ.

Dọn orphan files có thể giúp giảm chi phí nhưng rất nguy hiểm với transactional table snapshots, time travel và các readers đang chạy. Chỉ xóa theo **cơ chế retention/vacuum/expire snapshots chính thức của table format**, sau khi phân tích dependencies và business retention.

## 23. Performance: partition pruning và small-file problem

Giả sử lake có 365 ngày dữ liệu, mỗi ngày 10 GB, bảng gần 3,65 TB. Query một ngày nên đọc gần mức dữ liệu của partition tương ứng chứ không quét toàn bộ. Tuy nhiên, lợi ích phụ thuộc engine có nhận diện partition và lọc đúng hay không.

```sql
-- Truy vấn có khả năng tận dụng partition pruning
SELECT status, COUNT(*)
FROM commerce_analytics.orders_curated
WHERE dt = '2026-11-29'
GROUP BY status;
```

Tránh biến cột partition thành biểu thức không cần thiết trong điều kiện:

```sql
-- Có thể làm khó partition pruning tùy engine:
WHERE substr(dt, 1, 7) = '2026-11'
```

Nên truy vấn phạm vi partition trực tiếp theo datatype và convention được chọn.

### 23.1. File compaction

Một ngày có 100.000 file Parquet dung lượng 20 KB sẽ tạo nhiều request mở file/listing và task scheduling overhead. Compaction gộp thành các file lớn hơn **theo throughput/engine optimal size thực tế** có thể tăng hiệu năng.

Nhưng compaction phải xử lý:

- Reader đang dùng file cũ.
- Atomic publish/snapshot commit nếu table format hỗ trợ.
- Quản lý object cũ và snapshot retention.
- Quota/chi phí OSS PUT/LIST/GET và compute.
- Metadata/file manifest update.
- Reconciliation nếu compaction job bị crash.

Không chọn “một file khổng lồ” cho mọi dataset; song song xử lý và partition pruning cũng cần số file hợp lý.

### 23.2. Cost-based optimization

Một số engines tận dụng column statistics, file statistics và metadata để tối ưu query. DLF không tự bảo đảm mọi engine thấy statistics mới hoặc hỗ trợ cùng cơ chế. Nếu query plan kém, xem **EXPLAIN**, partition stats, file layout và engine catalog cache trước khi mua thêm compute.

## 24. Metadata lifecycle: tạo, cập nhật, deprecate, xóa

Một workflow governance rõ ràng:

```mermaid
flowchart LR
    Propose["Dataset proposal"] --> Approve["Owner/security review"]
    Approve --> Create["Register metadata"]
    Create --> Validate["Validate schema + access"]
    Validate --> Publish["Publish data contract"]
    Publish --> Monitor["Monitor freshness/quality"]
    Monitor --> Change["Schema/partition update"]
    Change --> Validate
    Monitor --> Deprecate["Deprecate + notify consumers"]
    Deprecate --> Retain["Retention / archival"]
    Retain --> Delete["Controlled delete\nmetadata + data when authorized"]
```

### 24.1. Những quy tắc nên có

- Mỗi table có **owner** và người duyệt khi đổi schema.
- Đặt tên theo ngữ cảnh nghiệp vụ, không theo người tạo.
- Table description có grain, timezone, data quality và classification.
- Cập nhật metadata không được vượt quá data publishing state.
- Có thời gian deprecation trước khi drop columns hoặc đổi location.
- Metadata/ACL changes phải có audit và rollback reference.
- Không xóa dữ liệu chỉ vì đổi tên bảng.

## 25. Reliability, backup và disaster recovery cho data lake

Đừng chỉ backup OSS data mà quên catalog, cũng đừng chỉ export catalog rồi quên data objects.

### 25.1. Các thành phần cần phục hồi

| Thành phần | Bản sao/khả năng phục hồi | Kiểm thử |
| --- | --- | --- |
| OSS objects | Versioning/backup/replication theo policy | Phục hồi một prefix và kiểm tra hash |
| Table definitions | IaC/manifest/metadata export khi được hỗ trợ | Register table trong lab mới |
| Partition entries | Reconstruct/discovery hoặc export metadata | Query một ngày lịch sử |
| Lake table snapshots | Backup/retention theo format | Đọc snapshot hợp lệ sau restore |
| Pipeline code | Git/artifact registry và CI definitions | Chạy lại job từ checkpoint |
| Job state/watermarks | Durable state/checkpoints | Không double count khi resume |
| IAM/permissions | Versioned policy và audit | Positive/negative authorization |
| KMS keys | Key lifecycle/availability | Decrypt object sau restore |
| BI/serving layer | Dashboard/query definitions | Kết quả khớp expected totals |

### 25.2. RPO/RTO phải định nghĩa theo dataset

- Raw CDC: có thể replay từ source bao xa và giữ offset bao lâu?
- Silver: có thể rebuild từ Raw, mất mấy giờ?
- Gold: có thể recompute từ Silver, dashboard được phép trễ bao lâu?
- Catalog: nếu metadata service tạm gián đoạn, engine có cache không, query có chạy không?
- DR Region: data, metadata, IAM, encryption, engine và DNS có đồng bộ đủ không?

**Một data lake có OSS cross-region replication chưa chắc sẵn sàng ở Region thứ hai** nếu catalog, quyền/KMS hoặc engine chưa có hoặc chưa tương thích. Thiết kế DR cần cả control plane lẫn data plane.

## 26. Giám sát, audit và xử lý sự cố

### 26.1. Những tín hiệu nên đo

| Nhóm | Metric/sự kiện | Câu hỏi |
| --- | --- | --- |
| Ingestion | Rows/files/bytes per batch, lag | Dữ liệu tới kịp không? |
| Catalog | Table changes, metadata API errors, partition count | Metadata có hiện hành không? |
| Query | Success/error, duration, scan bytes | Người dùng truy vấn được không? |
| Data quality | Null/duplicate/schema rejects | Dữ liệu có tin cậy không? |
| Security | Failed access, unexpected grants, OSS public flags | Có truy cập không đúng quyền không? |
| Infrastructure | OSS operations, EMR compute/engine health | I/O/compute có nghẽn không? |
| Lineage | Missing job/version/owner | Có giải thích nguồn số liệu không? |
| Cost | OSS storage/requests, ETL compute, catalog/API charges khi áp dụng | Có vượt ngân sách không? |
| DR | Backup age, restore test, watermark gap | Khôi phục được không? |

Nguồn quan sát có thể là Alibaba Cloud CloudMonitor, SLS, ActionTrail, job logs, DataWorks/EMR monitoring và billing data theo khả năng sản phẩm. **Không mặc định ActionTrail ghi tất cả từng thay đổi SQL trong DLF hay từng lần đọc object nếu chưa xác minh dịch vụ/audit configuration.**

### 26.2. Runbook: table có metadata nhưng truy vấn thất bại

1. Xác định account/Region/DLF catalog/database/table/engine và user principal.
2. Ghi release/pipeline/job run và mốc thời gian UTC.
3. Kiểm tra table schema/location/partition metadata.
4. Kiểm tra OSS objects có tồn tại và đúng format.
5. Kiểm tra quyền metadata và quyền OSS (không mặc định là cùng role).
6. Kiểm tra engine OSS connector/VPC endpoint/KMS decrypt.
7. Query một partition nhỏ, dùng EXPLAIN/log nếu phù hợp.
8. Đánh giá schema evolution và file compatibility.
9. Phục hồi catalog entry hoặc dữ liệu theo backup/manifest nếu cần.
10. Ghi root cause, tác động dashboard, corrective action.

### 26.3. Runbook: dashboard thiếu ngày dữ liệu

1. Xem ingestion pipeline đã hoàn thành theo business watermark chưa.
2. Kiểm tra raw files của ngày đó.
3. Kiểm tra silver/gold publish và DQ gates.
4. Kiểm tra partition registration/catalog freshness.
5. Kiểm tra query filter timezone và date semantics.
6. Check late-arriving events/reprocessing policy.
7. Reprocess hoặc register metadata theo quy trình được phê duyệt.
8. So sánh metrics/totals trước khi công bố “đã sửa”.

Không “sửa nhanh” bằng cách tạo table mới chỉ để có dữ liệu nếu làm phân mảnh catalog và mất lineage.

## 27. Chi phí quản lý metadata và data lake

Chi phí data lake không chỉ là số GB OSS.

```text
Total analytical platform cost (khái niệm) =
    OSS stored bytes + requests + transfers + lifecycle
  + ETL/CDC ingestion and job compute
  + EMR/Spark/SQL analytical compute and scan
  + DLF/catalog API/metadata charges if applicable
  + monitoring/log storage and query costs
  + cross-Zone/Region replication and egress
  + security/KMS and governance tooling
  + backup, DR, test environments
```

**Không khẳng định DLF có/không có phí riêng cho mọi phiên bản.** Kiểm tra bảng giá, quotas, feature matrix và Region hiện hành.

### 27.1. Bốn nguồn phí thường bị quên

1. **Listing/open file overhead:** quá nhiều small files, quá nhiều partitions.
2. **Chạy lại ETL:** dữ liệu late hoặc schema drift gây backfill lặp.
3. **Duplicate copies:** raw, silver, gold, staging, backup và orphan files.
4. **Dữ liệu truy cập xuyên Region:** analytics engine và OSS không cùng Region, phát sinh latency/transfer/tuân thủ.

### 27.2. Giảm chi phí mà không phá governance

- Chọn columnar format và nén phù hợp.
- Partition theo filter phổ biến, tránh cardinality quá cao.
- Compaction trên lịch có kiểm soát, giữ snapshots theo retention.
- Theo dõi số lần query quét toàn bảng và query scan bytes.
- Đặt OSS lifecycle cho raw, staging, quarantine và backup theo policy, không xóa data phục vụ audit.
- Dùng serverless/batch compute khi phù hợp, đo CPU time/throughput trước.
- Giới hạn catalog discovery/repeated crawling/listing nếu làm tốn API/quota.
- Dọn table/sandbox mồ côi **sau** khi xác minh physical data và quyền xóa.

## 28. Thực hành 1: tạo metadata catalog cho dữ liệu Parquet

**Điều kiện:** tài khoản Alibaba Cloud lab, DLF edition/Region được phép, OSS bucket private test, một query engine (ví dụ EMR Spark) đã được tích hợp DLF theo tài liệu chính thức. Không chạy trên production hoặc dùng dữ liệu khách hàng thật.

### 28.1. Bộ dữ liệu mẫu

Tạo những bản ghi synthetic, không có PII:

```json
{"order_id":"o-001","tenant_id":"tenant-demo","paid_at_utc":"2026-11-29T02:00:00Z","total_amount":"125000.00","currency":"VND","status":"PAID"}
{"order_id":"o-002","tenant_id":"tenant-demo","paid_at_utc":"2026-11-29T03:00:00Z","total_amount":"250000.00","currency":"VND","status":"PAID"}
```

Đây là **JSON Lines**, không phải một JSON document hoàn chỉnh; muốn lưu thành Parquet phải chuyển bằng Spark/ETL/engine phù hợp. Không đổi đuôi `.jsonl` thành `.parquet` rồi kỳ vọng engine hiểu.

### 28.2. Viết Parquet trong môi trường Spark lab

Ví dụ PySpark, chỉ chạy khi Spark có quyền ghi OSS qua connector đã cấu hình:

```python
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql import types as T

spark = SparkSession.builder.appName("lake-metadata-lab").getOrCreate()

schema = T.StructType([
    T.StructField("order_id", T.StringType(), False),
    T.StructField("tenant_id", T.StringType(), False),
    T.StructField("paid_at_utc", T.StringType(), True),
    T.StructField("total_amount", T.StringType(), False),
    T.StructField("currency", T.StringType(), False),
    T.StructField("status", T.StringType(), False),
])

data = [
    ("o-001", "tenant-demo", "2026-11-29T02:00:00Z",
     "125000.00", "VND", "PAID"),
    ("o-002", "tenant-demo", "2026-11-29T03:00:00Z",
     "250000.00", "VND", "PAID"),
]

df = spark.createDataFrame(data, schema)
df = (
    df.withColumn("total_amount", F.col("total_amount").cast("decimal(18,2)"))
      .withColumn("paid_at_utc", F.to_timestamp("paid_at_utc"))
      .withColumn("dt", F.lit("2026-11-29"))
)

# Placeholder: thay bằng OSS prefix lab đã được duyệt.
target = "oss://<approved-bucket>/silver/commerce/orders_lab/"
df.write.mode("append").partitionBy("dt").parquet(target)
```

**Lưu ý kỹ thuật:** parse `F.to_timestamp`, timezone của Spark session và connector OSS phụ thuộc cấu hình. Trước khi áp mô hình UTC cho production cần thiết lập và xác minh Spark session timezone, rồi thực hiện round-trip tests. `append` có thể tạo bản ghi trùng khi rerun job; lab minh họa thao tác ghi, **không phải exactly-once pipeline**. Với production dùng run ID, manifest và idempotent publish/snapshot commit phù hợp.

### 28.3. Đăng ký và kiểm thử DLF

1. Tạo/đăng ký database `commerce_analytics` qua đường DLF/engine được hỗ trợ.
2. Đăng ký table external `orders_lab` trỏ tới OSS prefix lab.
3. Xác nhận schema, partition `dt`, định dạng Parquet và owner.
4. Kiểm tra engine có thể `DESCRIBE` và `SELECT`.
5. Thử truy vấn `WHERE dt='2026-11-29'`.
6. Ghi bucket/prefix, catalog, engine version và query count.
7. Dùng second identity không có quyền để kiểm thử deny.
8. Dọn data/table sau khi lab kết thúc theo quy trình.

**Kỳ vọng:** người học nêu được rằng **table metadata và file physical là hai thực thể**; thiếu một trong hai, query có thể thất bại.

## 29. Thực hành 2: partition mới, schema drift và metadata freshness

### 29.1. Kịch bản

- Ngày đầu đã có `dt=2026-11-29`.
- Pipeline ghi thêm `dt=2026-11-30`.
- Version schema mới có cột `discount_amount` nullable.
- Engine query theo table metadata cũ.

### 29.2. Bước thử

1. Ghi một partition mới vào OSS lab, dùng data synthetic.
2. Chưa cập nhật metadata, thử truy vấn ngày mới.
3. Quan sát: engine có thể chưa nhìn partition hoặc có hành vi khác tùy table format.
4. Đăng ký/refresh partition theo cách **được DLF/engine hỗ trợ**.
5. Thử truy vấn lại và ghi metadata refresh lag.
6. Thêm cột nullable vào schema theo quy trình versioned.
7. Đọc cả partition cũ và mới, kiểm tra cột mới có `NULL`/default hợp lệ.
8. Chạy DQ checks: order IDs không null, totals đúng.
9. Quan sát lineage/consumer impact và metadata audit.
10. Ghi rollback plan nếu schema mới làm query consumer lỗi.

### 29.3. Bảng kết quả

| Thử nghiệm | Kỳ vọng |
| --- | --- |
| File đã upload, metadata chưa sync | Hiểu có thể bị thiếu partition hoặc schema |
| Refresh/register partition | Query thấy dữ liệu mới theo semantics engine |
| Cột nullable mới | File cũ đọc được khi engine hỗ trợ evolution |
| Cột đổi kiểu không tương thích | Test bắt lỗi trước production |
| File đúng nhưng location sai | Query lỗi hoặc trả rỗng; có cách chẩn đoán |
| Quality fail | Data không được publish làm curated |
| Analyst không được cấp quyền | Bị từ chối theo engine/OSS policy thực |
| Metadata update audit | Có evidence ai/when/what |
| Cleanup | Không xóa nhầm source/production objects |

## 30. Thực hành 3: phân quyền DLF/engine và OSS không bị bypass

**Mục tiêu:** chứng minh tách biệt authorization giữa catalog và storage.

### 30.1. Hai principals

- `etl-writer-lab`: được ghi OSS prefix lab và quản lý metadata table do nhóm sở hữu.
- `analyst-reader-lab`: được SELECT bảng aggregate `daily_revenue_lab` qua approved engine; **không có direct read OSS raw** nếu policy thiết kế như vậy.

### 30.2. Positive/negative tests

1. Writer đăng ký metadata của bảng lab thành công.
2. Reader query bảng Gold theo quyền được cấp thành công.
3. Reader thử query raw PII table và bị từ chối.
4. Reader thử direct OSS GET trên raw prefix và bị từ chối.
5. Writer thử sửa một catalog/DB không thuộc sở hữu và bị từ chối.
6. Không cấp wildcard RAM permission để “vượt qua lỗi” khi test.
7. Audit event cho phép xác minh principal/action/resource theo khả năng từng dịch vụ.
8. Đặt secret/credentials đúng cơ chế, không để access tokens trong notebook output.
9. Review negative tests sau mỗi thay đổi DLF/OSS/RAM policy.

**Giới hạn:** nếu DLF/engine của edition hiện tại không hỗ trợ một lớp quyền/masking kỳ vọng, phải ghi rõ và triển khai guardrail bằng engine/OSS architecture được phê duyệt. Không khẳng định DLF tự enforcement mọi quyền chỉ vì thao tác metadata trả thành công.

## 31. Thực hành 4: phục hồi metadata khi bảng bị mất

**Chỉ thực hiện trên tài nguyên thử nghiệm**, không xóa bảng production.

1. Lưu manifest table contract và thông tin location/partition trước thử.
2. Đăng ký table lab, query một partition thành công.
3. Trong môi trường riêng, mô phỏng mất metadata entry theo phương thức được cho phép; không xóa OSS data.
4. Kiểm tra file Parquet vẫn nằm trên OSS.
5. Khôi phục table metadata bằng manifest/IaC hoặc cách import/registration DLF hỗ trợ.
6. Register/refresh partitions theo engine.
7. Query lại count/sum và so với kết quả baseline.
8. Kiểm thử ACL/OSS permissions không bị thay vô tình.
9. Ghi recovery elapsed time, scope và audit logs.
10. Cleanup resource theo phê duyệt.

**Ý nghĩa:** một bản backup OSS không khôi phục được catalog definition nếu bạn không có contract/metadata export; ngược lại một catalog table definition không giúp nếu objects đã bị xóa.

## 32. Ma trận nghiệm thu cho hệ thống dữ liệu

| Tiêu chí | Bằng chứng cần có |
| --- | --- |
| Dữ liệu đã đến | OSS object count/size, ingestion manifest |
| Metadata hiện hành | DLF table/schema/partition đọc được |
| Query chạy đúng | Engine query result và reconciled totals |
| Schema ổn định | Schema version, compatibility tests |
| Data quality | DQ test pass và quarantine report |
| Ownership | Owner/business owner, documentation |
| Quyền metadata | Catalog/table access theo role |
| Quyền storage | OSS GET/LIST/PUT negative tests |
| PII an toàn | Masked serving data, no public raw bucket |
| Metadata freshness | Watermark và thời gian cập nhật partition |
| Lineage | Nguồn, job version, sink, downstream |
| Recoverability | Restore thử metadata + data |
| Performance | Partition pruning, file size metrics |
| Cost | OSS/storage/requests + compute + catalog khi áp dụng |
| Audit | Change logs cho schema, permissions và publish |
| Cleanup | Xóa đúng lab objects, không tác động production |

## 33. Checklist production

- [ ] Xác nhận chính xác Alibaba Cloud DLF edition/Region, engine integration và giới hạn hỗ trợ.
- [ ] Mỗi dataset có owner, business meaning, classification, SLA/freshness và retention.
- [ ] OSS raw/silver/gold/quarantine zones có prefix và policy rõ.
- [ ] Không đặt secret/AccessKey/PII raw trong catalog properties.
- [ ] Schema table, physical Parquet schema và app data contract tương thích.
- [ ] Có quy tắc nullable, decimal, timezone, enums, normalization và primary keys.
- [ ] Partition strategy được đo theo filter pattern và cardinality; không tạo quá nhiều partitions.
- [ ] Job publish chỉ công bố dữ liệu sau schema/quality verification.
- [ ] Metadata partition được cập nhật/refresh theo engine đúng thời điểm.
- [ ] CDC snapshot/update/delete/dedup/watermark được xử lý có quy tắc.
- [ ] Schema changes có diff, owner approval, consumer tests và rollback.
- [ ] Iceberg/Hudi/Delta chỉ được dùng khi tất cả engine/catalog supports đã kiểm chứng.
- [ ] Metadata object và OSS physical files có vòng đời được quản lý độc lập nhưng phối hợp.
- [ ] RAM/DLF/query engine/OSS/KMS permissions được kiểm thử theo positive/negative cases.
- [ ] Không cho analyst direct read raw OSS ngoài phạm vi được duyệt.
- [ ] Có DQ metrics, metadata freshness, orphan objects và lag alerts.
- [ ] Có lineage từ RDS/event tới Raw/Silver/Gold và dashboard.
- [ ] File compaction, retention và snapshot cleanup không phá active readers.
- [ ] Sizing compute/scan và billing của OSS/EMR/ETL/catalog/logs được dự toán.
- [ ] Có backup/restore test cho data objects, metadata, policies và pipeline state.
- [ ] Có runbook khi table không thấy, partition stale, schema mismatch hoặc query denied.
- [ ] Tài khoản thử nghiệm và dữ liệu giả được xóa đúng hạn sau lab.

## 34. Câu hỏi ôn tập

1. DLF khác OSS ở điểm nào? Vì sao không nên coi chúng là một dịch vụ?
2. Một bảng xuất hiện trong catalog có nghĩa file OSS đã tồn tại không?
3. Vì sao một Spark job có thể đọc file theo path dù chưa đăng ký table DLF?
4. Catalog/database/table/partition khác nhau thế nào?
5. Metadata kỹ thuật khác metadata nghiệp vụ và vận hành ra sao?
6. Vì sao schema `DECIMAL(18,2)` chưa đủ để định nghĩa “doanh thu”?
7. Raw/Bronze, Clean/Silver và Serving/Gold có trách nhiệm gì?
8. Vì sao đặt tên file “curated” không chứng minh dữ liệu đã được làm sạch?
9. RDS CDC snapshot và updates có thể tạo duplicate row thế nào?
10. Vì sao cần outbox hoặc checkpoint cho sự kiện nghiệp vụ quan trọng?
11. Truy vấn `WHERE dt='2026-11-29'` có lợi gì?
12. Khi nào chia partition theo tenant gây vấn đề về metadata?
13. Vì sao upload `dt=2026-11-30` chưa chắc query engine thấy partition mới?
14. Metadata freshness khác data freshness thế nào?
15. Schema evolution thêm nullable column và đổi DECIMAL scale có rủi ro khác nhau ra sao?
16. Vì sao plain Parquet và Iceberg không dùng cùng cơ chế commit/cleanup?
17. DLF có mặc nhiên là SQL engine không?
18. Vì sao `spark.table` chạy được trong cluster A nhưng không thấy bảng ở cluster B?
19. Data Catalog permission có tự chặn OSS SDK direct GET không?
20. RAM role của ETL writer khác analyst reader thế nào?
21. Vì sao xóa table metadata không đồng nghĩa đã xóa dữ liệu người dùng?
22. Lineage giúp gì khi chuẩn bị rename một cột?
23. Vì sao DQ test phải xét unique business keys và watermark?
24. Small-file problem gây phí hoặc latency thế nào?
25. Những gì cần phục hồi nếu mất cả OSS data và DLF catalog?
26. Tại sao OSS replication tới Region B chưa đủ để DR analytics?
27. Chi phí catalog, listing, compute và object storage phối hợp ra sao?
28. Khi query engine báo “permission denied”, điều tra theo những lớp nào?
29. Vì sao report theo ngày Việt Nam không thể chỉ dựa vào partition ngày UTC?
30. Thế nào là bằng chứng một dataset đã sẵn sàng công bố cho BI?

## 35. Đồ án: quản lý metadata cho nền tảng thương mại điện tử

**Bối cảnh:** Spring Boot `order-service` chạy trên ACK/SAE, dữ liệu giao dịch ở RDS MySQL; object hóa đơn trong OSS. Đội phân tích cần dashboard doanh thu theo Việt Nam và một số thị trường quốc tế. Pipeline phải xử lý CDC, late events, data quality, catalog và quyền truy cập.

**Yêu cầu đầu ra:**

1. Thiết kế OSS raw/silver/gold với prefix, định dạng, partition strategy và retention.
2. Vẽ luồng RDS/DTS hoặc CDC → Raw → EMR Spark → Silver/Gold → DLF catalog → query/BI.
3. Định nghĩa metadata contract cho `orders_curated` và `daily_revenue`: cột/kiểu, timezone, owner, business semantics, classification.
4. Thiết kế partition strategy: `dt` là ngày event UTC hay ingestion UTC, ảnh hưởng đến late-arriving data và query BI.
5. Lập quy trình register/update table và partitions vào DLF theo engine tích hợp.
6. Viết SQL kiểm tra revenue, null/duplicates, row count và partition pruning.
7. Đề xuất schema evolution khi bổ sung `discount_amount` và đổi kiểu decimal.
8. Mô hình RAM/OSS/DLF/engine permissions cho ETL writer, BI reader và auditor.
9. Tạo ít nhất một test **deny direct OSS read** cho analyst không được phép.
10. Thiết kế lineage, ownership và quality gates trước khi publish.
11. Tính sơ bộ số objects, chi phí listing/compute, storage growth, compaction và backup.
12. Viết runbook khi partition của hôm nay không xuất hiện, hoặc schema trong DLF lệch Parquet.
13. Thiết kế DR: phục hồi metadata, objects, IAM/KMS và pipelines ở Region khác.
14. Giải thích vì sao dataset tổng hợp không thể thay thế RDS transaction source of truth.

**Tiêu chí đạt:** có manifest schema/ownership, bảng và partition query được qua engine đã tích hợp, data quality đủ tin cậy, phân quyền đa lớp được **kiểm chứng bằng allow/deny**, có lifecycle/lineage/freshness/restore plan và tính được tác động chi phí.

## 36. Nguồn chính thức cần đối chiếu khi triển khai thật

Để tránh sai lệch giữa các edition, trước khi triển khai production hãy đối chiếu tài liệu **đúng thời điểm và Region**:

- **Alibaba Cloud Data Lake Formation:** tổng quan sản phẩm, hỗ trợ Data Catalog/metadata, permission/governance features, phiên bản, quotas và pricing.
- **Alibaba Cloud DLF metadata/catalog management:** database/table/partition operations, metadata import/discovery khi có, engine integrations và API/reference.
- **Alibaba Cloud EMR/Spark:** DLF metastore/catalog connector, OSS filesystem, Spark SQL dialect và supported table formats.
- **Alibaba Cloud OSS:** buckets/prefixes, access policies, lifecycle, encryption, replication, consistency và OSS request costs.
- **Alibaba Cloud DataWorks/DTS:** tích hợp dữ liệu, CDC, orchestration, mapping source/sink và monitoring.
- **Alibaba Cloud RAM/KMS/ActionTrail/CloudMonitor/SLS:** identity, encryption, audit, alarms và operational logs.
- **Apache Spark SQL:** data source tables, schema evolution, partitions và query optimization.
- **Apache Hive Metastore:** external table definitions, SerDe, partition registration và metadata semantics.
- **Apache Iceberg/Hudi/Delta Lake:** table format metadata, snapshots, schema evolution, compaction và deletion nếu stack hỗ trợ.
- **Spring Boot/RDS/JDBC:** source-of-truth transactions, timestamps/UTC, decimal precision, outbox, idempotency và data contracts.

**Nguyên tắc cuối cùng:** **OSS lưu bytes; DLF/catalog mô tả datasets và quyền metadata theo tính năng được hỗ trợ; query engine đọc/xử lý dữ liệu; còn pipeline và nhóm ứng dụng chịu trách nhiệm tính đúng đắn, cập nhật, bảo mật và vòng đời dữ liệu.** Một data lake đáng tin không chỉ có nhiều file, mà phải có metadata có chủ sở hữu, schema kiểm chứng được, partition hiện hành, nguồn gốc rõ ràng, quyền truy cập không bị bypass, khả năng khôi phục và chi phí có thể giải thích.
