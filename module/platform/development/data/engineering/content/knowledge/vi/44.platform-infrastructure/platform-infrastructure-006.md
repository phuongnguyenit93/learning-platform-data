# Quản lý cấu hình catalog, warehouse và storage dùng chung

Trong chương **Hạ tầng nền tảng** của module **DATA_ENGINEERING**, nhóm dữ liệu thường phải duy trì một số tài nguyên dùng chung: **catalog** để quản lý tên bảng, schema, phiên bản và quyền; **warehouse/compute** để thực thi SQL hoặc biến đổi dữ liệu; **storage** để lưu dữ liệu gốc, bảng lakehouse, snapshot, checkpoint và artifact. Cùng một tài nguyên có thể phục vụ nhiều pipeline batch, streaming, dbt, Spark, Airflow, công cụ BI và dịch vụ nội bộ.

Khi mỗi nhóm tự cấu hình bằng tay, các lỗi dễ xuất hiện: môi trường thử nghiệm ghi nhầm vào bảng production; catalog đăng ký sai đường dẫn dữ liệu; một warehouse bị bật liên tục gây tốn phí; bucket bị mở quyền quá rộng; storage lifecycle xóa file mà snapshot còn tham chiếu; hoặc pipeline đã đổi tên catalog nhưng job khác vẫn dùng tên cũ. Đây không chỉ là vấn đề hạ tầng: hậu quả có thể là **sai dữ liệu, mất dữ liệu, gián đoạn consumer và chi phí khó kiểm soát**.

**Quản lý cấu hình tập trung** nhằm định nghĩa và kiểm soát tài nguyên dùng chung như một phần của vòng đời DataOps: mô tả trạng thái mong muốn, quản lý phiên bản, đánh giá thay đổi, áp dụng có kiểm soát, phát hiện sai lệch và có phương án khôi phục.

**Kết quả học tập:** sau bài, người học có thể lập bản đồ cấu hình catalog–warehouse–storage, tổ chức cấu hình theo môi trường, phân quyền producer/consumer, sử dụng Infrastructure as Code (IaC) và kiểm thử chính sách, kết nối dbt/Spark/điều phối, đánh giá thay đổi nguy hiểm và thiết kế runbook xử lý drift/sự cố.

> **Phạm vi:** “warehouse” trong bài chủ yếu chỉ **tài nguyên tính toán/truy vấn SQL** của nền tảng (ví dụ virtual warehouse hoặc compute pool), không đồng nhất với toàn bộ kiến trúc kho dữ liệu. Mã và thông số là ví dụ giáo dục; các dịch vụ cloud, table format và query engine có cú pháp, quyền và khả năng quản trị khác nhau.

## 1. Phân biệt trách nhiệm của catalog, warehouse và storage

| Thành phần | Vai trò chính | Loại cấu hình | Ví dụ sự cố |
| --- | --- | --- | --- |
| **Catalog / metastore** | Định danh dataset, namespace, schema, table location, metadata và quyền theo khả năng hệ thống | Catalog name, database/schema, managed location, table owner, grants, tags, format/version | Bảng trỏ sai location hoặc lộ bảng nhạy cảm |
| **Warehouse / compute** | Thực thi truy vấn, tối ưu, xử lý concurrency, giới hạn tài nguyên | Size/class, autosuspend, max concurrency, queue, budget, query timeout, role | Một workload nặng làm nghẽn dashboard, phí idle tăng |
| **Storage / object store** | Lưu object dữ liệu, transaction log, manifest, snapshot, state, backup | Bucket/container, prefix, encryption, IAM, versioning, lifecycle, replication | Job thử nghiệm ghi đè production hoặc log hết hạn trước replay |
| **Identity / policy** | Xác định ai được phép đọc/ghi/đăng ký bảng/thực thi compute | Service identities, RBAC/ABAC, KMS, secret refs, audit | Quyền ghi bị cấp quá rộng cho toàn bộ catalog |
| **Orchestration / runtime** | Áp dụng cấu hình khi job chạy, theo dõi version và trạng thái | Airflow connection, dbt target, Spark conf, image/adapter version | Job dùng catalog sai giữa dev và prod |

**Ba lớp không thể thay thế nhau.** Một role có `SELECT` trên bảng trong catalog chưa chắc được đọc object storage mà engine phải truy cập; ngược lại, quyền đọc file trực tiếp có thể bỏ qua lớp kiểm soát row/column của catalog nếu kiến trúc cho phép. Việc cấp quyền nên được kiểm thử **end-to-end trên đúng đường truy cập của consumer**, không chỉ kiểm tra một lệnh `GRANT`.

### 1.1. Dữ liệu vật lý và metadata logic

Ví dụ một bảng có định danh logic `prod_analytics.gold.daily_revenue` và vị trí lưu trữ `s3://company-lake-prod/gold/daily_revenue/`. Danh mục có thể chứa tên bảng và pointer tới metadata/snapshot của table format; storage chứa các data files và file quản lý phiên bản. Một query engine đọc bảng thông qua catalog hoặc trực tiếp theo path tùy cấu hình.

Nếu đổi tên bảng hay chuyển location, cần kiểm tra **quan hệ metadata → snapshot/manifest/transaction log → data files**. Không được giả định đổi URI trong một file cấu hình là đủ để di chuyển bảng đang có hàng triệu object.

### 1.2. Cấu hình của nền tảng khác cấu hình của dữ liệu

- **Platform configuration:** bucket, catalog, compute class, network, IAM, KMS, audit, quotas, lifecycle. Thường do platform team quản lý và phê duyệt.
- **Data product configuration:** schema nghiệp vụ, unique key, data contract, chất lượng, owner, SLA, lịch làm mới và consumer. Thường do domain/data owner quyết định.
- **Job/runtime configuration:** input/output refs, concurrency, checkpoint, window, retry, feature flags, tài nguyên Spark/SQL. Có phần do platform định nghĩa guardrails và phần do team pipeline sở hữu.

Tách quyền sở hữu không có nghĩa tách hoàn toàn thay đổi: đổi catalog default của workspace là **platform change** nhưng có thể tác động tới mọi data product dùng tên bảng không đầy đủ.

## 2. Thiết kế kiến trúc cấu hình dùng chung và ranh giới môi trường

```mermaid
flowchart TB
    CFG["Git: cấu hình khai báo + chính sách"] --> CI["CI: validate / plan / security checks"]
    CI --> AP["IaC apply được phê duyệt"]
    AP --> CAT["Catalog: namespaces + metadata + grants"]
    AP --> WH["Warehouse / compute pools"]
    AP --> ST["Storage: buckets / prefixes / encryption"]
    CAT --> ENGINE["SQL / dbt / Spark engine"]
    WH --> ENGINE
    ST --> ENGINE
    ENGINE --> P["Batch + Streaming pipelines"]
    P --> C["Gold tables / BI / API / ML"]
    P --> OBS["Lineage + metrics + audit"]
    AP --> OBS
    CAT --> OBS
    WH --> OBS
    ST --> OBS
```

Cấu hình **mong muốn** nên đến từ nguồn đã được version hóa và xét duyệt. Trạng thái **thực tế** vẫn phải đọc từ tài nguyên đang chạy để tìm drift; chỉ có repository Git không chứng minh mọi thiết lập trên cloud giống như khai báo.

### 2.1. Cô lập môi trường theo mức rủi ro

| Môi trường | Catalog/namespace | Storage | Compute | Quyền điển hình |
| --- | --- | --- | --- | --- |
| Development | `dev_analytics` | Bucket/prefix dev | Compute nhỏ, autosuspend ngắn | Developer ghi trong không gian dev |
| Staging | `staging_analytics` | Tách dev/prod; dữ liệu làm sạch hoặc được kiểm soát | Cấu hình gần prod đủ để test | CI/QA có quyền ghi staging, không ghi prod |
| Production | `prod_analytics` | Bucket prod với policy chặt | Compute riêng theo workload/SLO | Service identities prod được cấp quyền tối thiểu |
| Disaster recovery | Namespace/storage dự phòng | Bản sao/backup ở failure domain phù hợp | Khởi tạo theo runbook | Chỉ bật quyền ghi khi failover được phê duyệt |

Mức cô lập có thể là tài khoản/project/subscription, cluster/workspace, catalog hoặc namespace; **chỉ thêm hậu tố `_dev` vào bảng không bảo đảm cô lập**. Cần tách quyền IAM, đường network, khóa mã hóa, quota và vùng có thể ghi, đặc biệt khi dev/staging dùng chung một engine.

**Không cho môi trường thử nghiệm quyền ghi production**, kể cả khi mã nguồn dùng chung. Việc chỉ chặn bằng biến `ENV=dev` không đủ nếu identity thực tế vẫn có quyền ghi bucket production.

### 2.2. Quy ước tên và định danh ổn định

Một quy ước minh họa:

```text
Catalog: <environment>_<domain>
Schema:  bronze | silver | gold | sandbox
Table:   <business_entity>_<grain_or_purpose>
Bucket:  company-lake-<environment>
Prefix:  <domain>/<layer>/<dataset>/
Warehouse: <environment>_<workload_class>_<size>
Identity:  svc_<environment>_<team>_<role>
```

Cần quyết định những thứ là **định danh logic ổn định** (ví dụ data product ID) và những thứ có thể thay đổi theo triển khai (bucket URI, account ID, warehouse instance). Consumer nên sử dụng interface được công bố thay vì hard-code path storage nếu hệ thống có catalog đủ khả năng.

## 3. Lập inventory và mô hình sở hữu cấu hình

Trước khi đưa tài nguyên vào IaC, phải biết những gì đã tồn tại, đang được ai sử dụng và tác động của từng field.

| Resource | Config trọng yếu | Owner | Consumers/lineage | Mức thay đổi |
| --- | --- | --- | --- | --- |
| `prod_analytics` catalog | Namespace, location, policy, grants | Platform + governance | Spark, dbt, SQL, BI | Có thể lan truyền rộng |
| `gold` schema | Managed location, data owner, read roles | Domain + platform | Mart, dashboard | Cao khi đổi location |
| `prod_transform_wh` | Size, timeout, concurrency, auto-resume | Platform | dbt jobs | Có thể ảnh hưởng SLA/cost |
| `prod_bi_wh` | Compute class, quotas, autosuspend | Analytics platform | BI/reporting | Ảnh hưởng latency/cost |
| `company-lake-prod` | IAM, encryption, versioning, lifecycle | Infra/security | Tất cả bảng prod | Rất cao |
| Streaming checkpoint prefix | Path, retention, identity, engine version | Streaming team | Spark jobs | Rất cao khi đổi |
| Catalog integrations | Metastore endpoints, network, tokens/roles | Platform/security | Mọi connector | Cao và nhạy cảm |

**Yêu cầu tối thiểu cho một resource:** identifier, environment, owner, desired config version, trạng thái thực, các workload phụ thuộc, mức criticality, chính sách bảo mật, change approvers và runbook. Nếu không rõ consumer, thay đổi cấu hình dùng chung phải được xếp là **chưa đủ thông tin tác động**, không mặc định an toàn.

### 3.1. Ma trận RACI ngắn

- **Platform owner:** chịu trách nhiệm kỹ thuật với IaC, compute/storage defaults, drift detection, apply, backup.
- **Security/governance:** phê duyệt quyền, encryption, retention và phân loại dữ liệu.
- **Data producer:** chịu trách nhiệm table schema, job compatibility, data quality, backfill khi thay đổi.
- **Consumer owner:** xác nhận SLA, lịch refresh, query behavior và thay đổi quyền/truy cập.
- **Incident commander/on-call:** điều phối khắc phục, freeze thay đổi nguy hiểm và giao tiếp khi lỗi.

Đối với tài nguyên dùng chung, nên yêu cầu **ít nhất một người có thẩm quyền bên platform và một người sở hữu dữ liệu chịu ảnh hưởng** xem xét các thay đổi lớn. Không cần mọi consumer ký duyệt mọi thay đổi nhỏ, nhưng những thay đổi phá vỡ interface phải có quy trình thông báo và migration.

## 4. Quản lý catalog: namespace, location, format, quyền và metadata

Catalog không chỉ là danh sách tên bảng. Tùy sản phẩm, nó còn giữ table metadata, snapshot pointer, schema evolution, owner, tags, policies và các quan hệ truy cập.

### 4.1. Cấu hình catalog cần khai báo

1. **Catalog ID và environment:** tránh nhầm `prod_analytics` với `dev_analytics` trong SQL không fully qualified.
2. **Namespace/schema:** quy ước và owner của `bronze`, `silver`, `gold`, `sandbox`; không mở write cho tất cả.
3. **Storage mapping:** managed/external table location, default warehouse path, bucket/prefix, vùng dữ liệu.
4. **Table format và runtime compatibility:** Iceberg/Delta/Hudi/Parquet, metadata version, engine readers/writers.
5. **Schema và data contract:** key, nullability, timezone, semantic owner, tags/PII, quality rules.
6. **Quyền:** ai được tạo/đăng ký bảng, xem schema, `SELECT`, `INSERT`, `ALTER`, `DROP`; phân tách platform admin và pipeline writer.
7. **Lineage/audit:** metadata nguồn–đích, query/job run, thay đổi quyền và người dùng.
8. **Backup/restore:** export cấu hình/quyền/metadata theo khả năng công cụ, khả năng phục hồi pointer đúng snapshot.

**Catalog managed table và external table có semantics khác nhau** theo engine: việc `DROP TABLE` có thể xóa data files hoặc chỉ xóa metadata; cần đọc cơ chế thực tế trước khi xây automation. Không giả định hành vi xóa/rename giữa các hệ là giống nhau.

### 4.2. Quy tắc đặt location

| Loại dataset | Vị trí minh họa | Quy tắc |
| --- | --- | --- |
| Raw landing | `s3://company-lake-prod/orders/landing/` | Ghi append hoặc versioned theo thiết kế; giới hạn người sửa |
| Bronze | `s3://company-lake-prod/orders/bronze/` | Phân quyền producer, giữ metadata CDC |
| Silver | `s3://company-lake-prod/orders/silver/` | Đảm bảo quality/merge, table format phù hợp |
| Gold | `s3://company-lake-prod/orders/gold/` | Public nội bộ theo data contract, read-only cho consumer |
| Streaming checkpoint | `s3://company-lake-prod/orders/checkpoints/` | Không dùng làm data table, không dọn tùy ý |
| Sandbox | `s3://company-lake-dev/sandbox/team-x/` | TTL và quota, không chia sẻ quyền ghi với prod |

Mọi URI trên là **giả định minh họa**, không phải tài nguyên tồn tại. Trong thực tế có thể dùng `gs://`, `abfss://`, tên bucket/volume hay storage location riêng của warehouse. Điều quan trọng là có **bản đồ nhất quán** giữa catalog ID và location vật lý.

### 4.3. Đối soát catalog với storage

Một kế hoạch kiểm tra:

- Với mỗi bảng critical, lấy catalog location, table format và snapshot/metadata pointer.
- Kiểm tra pointer có trỏ tới object đang tồn tại và có thể đọc bằng identity/engine đã phê duyệt không.
- Kiểm tra schema contract, partition và metadata version phù hợp với snapshot đang công bố.
- Kiểm tra quyền catalog cùng quyền storage thực tế; consumer không nên bypass table policies bằng đọc path trực tiếp.
- Kiểm tra bảng mồ côi (data còn nhưng catalog thiếu) và entry mồ côi (catalog còn nhưng data mất) **theo policy dọn và retention**, không tự xóa ngay.
- Trước khi chuyển bucket, đổi namespace hoặc nâng table format, lập danh sách job/BI/ML consumer phụ thuộc theo lineage và lịch nâng cấp.

SQL kiểm tra vai trò mang tính minh họa; các engine có cú pháp khác nhau:

```sql
-- PSEUDOCODE SQL: thay bằng GRANT/SHOW GRANTS của engine thực tế.
GRANT USAGE ON CATALOG prod_analytics TO ROLE finance_reader;
GRANT USAGE ON SCHEMA prod_analytics.gold TO ROLE finance_reader;
GRANT SELECT ON TABLE prod_analytics.gold.daily_order_revenue
  TO ROLE finance_reader;

-- Không tự cấp WRITE, ALTER hay DROP cho finance_reader.
```

Đừng đưa những câu lệnh ví dụ vào môi trường thực khi chưa xác nhận engine, chính sách least privilege và cách grant được kế thừa.

## 5. Quản lý warehouse và compute dùng chung

Trong môi trường có nhiều đội truy vấn, một warehouse duy nhất có thể gây **noisy neighbor**: pipeline dbt chạy join lớn làm dashboard chịu queueing, hoặc dashboard mở liên tục ngăn warehouse autosuspend. Mục tiêu là phù hợp mức tài nguyên với kiểu workload và SLO.

### 5.1. Các nhóm cấu hình

| Thuộc tính | Ý nghĩa | Guardrail điển hình |
| --- | --- | --- |
| Compute class/size | Tài nguyên CPU/RAM/engine được cấp | Giới hạn lớp tối đa theo môi trường và ngân sách |
| Min/max scale hoặc replicas | Mức mở rộng khi tải tăng | Quota và upper bound để tránh bill đột biến |
| Auto-suspend/auto-resume | Dừng khi không có truy vấn, bật khi cần | Cân bằng phí idle và cold start |
| Concurrency/queue | Số query/task song song, giới hạn waiting | Cô lập workload nặng/khẩn cấp |
| Query timeout | Cắt query treo hoặc runaway | Phù hợp loại báo cáo, không quá ngắn |
| Idle/compute budget | Kiểm soát compute đã cấp và chi phí kỳ | Alert ngưỡng, owner phê duyệt thay đổi lớn |
| Resource tags | Domain, team, environment, cost center | Phân bổ bill và audit |
| Network/identity | Ai được dùng warehouse và nơi được kết nối | Tách service principals, chặn user trái quyền |
| Monitoring | Latency, queue, utilization, failures, credits | Dashboard và SLO theo workload |

**Warehouse configuration không độc lập hoàn toàn với code SQL.** Một query scan rộng hoặc join skewed vẫn có thể đắt dù warehouse đã autoscale. Tối ưu query plan, partition pruning và materialization trước khi chỉ tăng size.

### 5.2. Phân nhóm workload thay vì chia quyền bừa bãi

Một chính sách minh họa:

- `prod_transform_wh`: dành cho dbt transformation và batch aggregates; chạy theo lịch, giới hạn concurrency.
- `prod_bi_wh`: phục vụ truy vấn BI ngắn, ưu tiên latency; tránh job backfill chiếm tài nguyên.
- `prod_ad_hoc_wh`: khám phá dữ liệu có timeout/quota để ngăn query không giới hạn.
- `dev_shared_wh`: compute nhỏ, autosuspend ngắn, giới hạn chi phí; không được ghi data prod.
- Spark processing cluster: theo queue/pool và quota riêng, nhưng cùng inventory/config governance.

Số warehouse thực tế phụ thuộc nền tảng billing và khả năng isolation. Tách nhiều warehouse đôi khi tăng chi phí idle hoặc phá lợi thế chia sẻ cache; quyết định dựa trên **query profile, concurrency, peak load, SLA và bill thực**.

### 5.3. Ví dụ chi phí idle và autosuspend

Giả sử một compute warehouse được tính **0,30 USD/phút khi đang chạy**. Nếu để luôn bật 24 giờ/ngày:

```text
Chi phí bật liên tục = 24 × 60 × 0,30 = 432,00 USD/ngày
```

Một workload có **bốn khung hoạt động độc lập**, mỗi khung 45 phút; sau mỗi khung warehouse cần thêm 10 phút nhàn rỗi trước autosuspend. Bỏ qua billing granularity, cold start, retry và query overhead để học mô hình:

```text
Thời gian chạy = 4 × (45 + 10) = 220 phút/ngày
Chi phí với autosuspend = 220 × 0,30 = 66,00 USD/ngày
Chênh lệch theo giả định = 432,00 − 66,00 = 366,00 USD/ngày
```

Nếu dashboard phát query liên tục giữa các khung, warehouse có thể **không hề ngủ**; tiết kiệm thực sẽ thấp hơn. Nếu có phí startup/minimum billing, phải cộng vào mô hình. Đừng chọn autosuspend 10 phút chỉ vì ví dụ tiết kiệm nhiều: hãy đo cold start và SLO trước.

### 5.4. Cấu hình warehouse và yêu cầu SLA

- **Transformation:** ưu tiên throughput/hoàn thành theo deadline, có retry/backfill.
- **Serving/BI:** ưu tiên p95 latency, queue time, concurrency và availability.
- **Ad hoc:** ưu tiên quota, timeout và cost isolation.
- **Streaming:** ưu tiên state stability, checkpoint, watermark và latency; không tự bật/tắt engine như batch nếu làm mất SLO.

Cần kiểm tra tác động của **autoscaling, autosuspend và failover** đối với task idempotency, connection pooling và lịch Airflow. Không đổi size trong giờ cao điểm mà không có test/canary khi mọi consumer dùng chung compute.

## 6. Storage dùng chung: bảo mật, lifecycle và tính nhất quán

Storage của lakehouse chứa nhiều hơn file dữ liệu; còn có transaction log, snapshot metadata, delete files, streaming state, backup và artifacts. Một lifecycle rule áp cho toàn bộ bucket có thể phá dữ liệu đang được bảng hay checkpoint tham chiếu.

### 6.1. Cấu hình bắt buộc cân nhắc

| Thuộc tính | Quyết định cần ghi | Sai sót phổ biến |
| --- | --- | --- |
| Bucket/container và prefix | Domain, environment, data layer, owner | Dev/prod dùng cùng đường ghi |
| Vùng dữ liệu | Region, replication, residency | Cross-region latency/egress hoặc vi phạm nơi lưu |
| Mã hóa | At rest, in transit, KMS/key owner/rotation | Có object backup nhưng không giải mã được |
| IAM/storage policy | Reader/writer/admin, prefix scope | Role của một job xóa dữ liệu toàn bucket |
| Versioning/immutability | Cơ chế khôi phục object bị xóa nhầm | Đồng bộ xóa sang vùng dự phòng |
| Lifecycle/TTL | Thời gian lưu từng loại file, log và backup | Transaction log bị dọn trước khi snapshot hết hiệu lực |
| Retention/legal hold | Policy xóa, nhu cầu tuân thủ, deletion workflow | Dữ liệu cần xóa còn trong cache/backups |
| Quota/cost tagging | Lưu lượng, tăng trưởng, storage class | Storage tăng không có owner |
| Audit | Đọc/ghi/xóa, tạo policy, đổi KMS | Không truy được ai đã sửa hoặc xóa |
| DR | Backup, restore test, data integrity, failure domains | Bản sao cũng mất cùng vùng lỗi |

**Bảo mật theo đường dữ liệu:** catalog có masking/row policies nhưng Spark đọc trực tiếp bucket từ service role rộng có thể không áp cùng chính sách; xác định đâu là access path được phép và áp IAM theo phương án đó.

### 6.2. Retention là quan hệ giữa các hệ thống

Một chính sách xóa phải tính đồng thời:

- Thời gian giữ raw events cần để backfill và replay.
- Thời gian giữ CDC/Kafka logs và recovery point.
- Mốc còn cần cho table snapshot/time travel; các file mà snapshot tham chiếu phải còn.
- Streaming checkpoints, state snapshots và recovery.
- Bản sao lưu, disaster recovery, pháp lý/quyền riêng tư.
- Cache, export và bảng thử nghiệm có dữ liệu đã bị xóa ở nguồn.

Ví dụ giả định source event retention **21 ngày**, nhưng một lifecycle rule dọn mọi object raw sau **7 ngày**: việc backfill lại **14 ngày trước** sẽ không còn đủ raw nếu không có nguồn khác. Nếu schema nguồn không thể tái dựng, chỉ đổi SQL dbt cũng không lấy lại được dữ liệu. Cần align retention với RPO/RTO, yêu cầu replay và chính sách xóa.

**Không xóa snapshot/table metadata dựa trên tuổi file thô** khi chưa kiểm tra cơ chế dọn tương thích với Delta/Iceberg/Hudi đang dùng. Các lệnh như `VACUUM`/expire snapshots/remove orphan files có semantics riêng và phải được chạy theo plan kiểm chứng.

### 6.3. Đường lưu trữ phải được bảo vệ khi đổi

Di chuyển bảng giữa bucket hoặc prefix thường phải có kế hoạch:

1. Kiểm tra chủ sở hữu, consumer, format, writer đang hoạt động và backup.
2. Chọn thời điểm đóng băng hoặc cutover có kiểm soát; tránh hai writer cùng sửa một bảng.
3. Di chuyển/copy **đủ data files và metadata liên kết** theo cơ chế format.
4. Đối chiếu số file/hash, schema, snapshot/manifest, quyền và mã hóa.
5. Thay catalog pointer hoặc đăng ký bảng mới theo thao tác hợp lệ; không chỉ sửa một đường dẫn văn bản.
6. Chạy read/write test, data contract/quality và consumer canary.
7. Duy trì rollback/last-good trong thời hạn đã duyệt; dọn path cũ sau khi chắc chắn không còn tham chiếu.

Nếu cross-region/cross-account, cân nhắc KMS grants và network endpoints; object đã copy có thể không thể giải mã bằng identity ở nơi mới dù checksum đúng.

## 7. Danh tính, secret và ranh giới quyền trên ba lớp

Một cấu hình dùng chung đáng tin phải tuân theo **least privilege và separation of duties**.

| Vai trò minh họa | Catalog | Warehouse | Storage |
| --- | --- | --- | --- |
| `svc_prod_ingest` | Đăng ký/ghi vào nguồn bronze được cấp | Compute ingestion đúng phạm vi | Ghi prefix bronze, không xóa bucket |
| `svc_prod_transform` | Đọc bronze/silver; ghi silver/gold đúng dataset | Dùng transform warehouse | Đọc nguồn cần thiết, ghi prefix được cấp |
| `finance_reader` | `SELECT` bảng gold công bố | Sử dụng BI warehouse | Không nhất thiết có direct bucket read |
| `dev_engineer` | Read/write trên dev namespace | Dev warehouse | Ghi dev prefix, không ghi prod |
| `platform_admin` | Quản trị có phê duyệt và audit | Policy/quota | Quản trị cấu hình, không dùng cho mọi job |
| `auditor` | Xem metadata/audit phù hợp | Không cần chạy compute nếu không có use case | Chỉ metadata/log được phép |

Cấp quyền theo **identity của workload** thay vì chia sẻ một secret “admin” cho Airflow, Spark, dbt và BI. Secrets/tokens chỉ đi qua secret manager hoặc cơ chế identity/role federation được hỗ trợ. Git/IaC lưu **tham chiếu** tới secret, không lưu giá trị secret.

### 7.1. Các nguyên tắc cần kiểm tra

- Không public bucket hoặc cấp quyền wildcard toàn kho chỉ để đơn giản hóa kết nối.
- Có chính sách **deny hoặc rào chắn thực tế** ngăn dev/staging ghi prod, cả khi job cấu hình sai URI.
- Không cấp quyền `DROP/ALTER` chỉ vì consumer cần `SELECT`.
- Có đường cấp quyền KMS phù hợp với data location, backup và restore; rotation phải được thử.
- Các tác vụ xóa/chuyển dữ liệu nhạy cảm yêu cầu phê duyệt theo mức độ rủi ro và có audit.
- Account service có vòng đời, owner, rotation, cảnh báo credentials sắp hết hạn.
- Data policy/row-level masking có bằng chứng kiểm tra với role thật; test rằng truy cập bucket trực tiếp không bypass các quyền dự kiến.

### 7.2. Nguy cơ confused deputy và thông số đầu vào

Một service có role mạnh có thể bị người dùng truyền tham số `output_path` trỏ tới bucket production không liên quan. **Chỉ validate kiểu chuỗi không đủ.** Pipeline phải kiểm tra whitelist namespace/location theo environment, xác thực quyền theo nguồn đáng tin và dựa vào IAM chặn ghi ngoài scope.

Khi dùng URL/URI động trong job, không tin toàn bộ input đến từ UI/config bên ngoài; kiểm tra đúng bucket, normalized path, traversal và quyền ghi thực. Không log credentials hoặc chuỗi kết nối chứa mật khẩu vào lỗi Spark/Airflow.

## 8. Cấu hình như mã: một nguồn khai báo, nhiều môi trường

IaC (Terraform, Pulumi, CloudFormation hoặc công cụ tương đương) có thể tạo và quản lý tài nguyên; các manifest cấu hình ứng dụng/contract mô tả cách job sử dụng. **Không phải mọi thực thể trong catalog đều cần IaC trực tiếp**: có thể quản lý cấp quyền/bucket/warehouse bằng IaC, còn table schemas được quản lý bằng migration/dbt. Điều quan trọng là quyền sở hữu và thứ tự thay đổi rõ ràng.

### 8.1. Mẫu cấu hình khai báo không gắn nhà cung cấp

YAML sau là **mẫu thiết kế dành cho học tập**, không phải schema hợp lệ mặc định của bất kỳ provider hay công cụ IaC cụ thể nào:

```yaml
api_version: "training.example/v1"
platform_id: "analytics-platform"

environments:
  production:
    catalog:
      name: "prod_analytics"
      default_format: "iceberg"
      namespaces:
        - name: "bronze"
          owner: "ingestion-team"
          storage_prefix: "s3://company-lake-prod/bronze/"
        - name: "silver"
          owner: "data-engineering"
          storage_prefix: "s3://company-lake-prod/silver/"
        - name: "gold"
          owner: "analytics"
          storage_prefix: "s3://company-lake-prod/gold/"

    storage:
      bucket: "company-lake-prod"
      public_access: false
      require_encryption_at_rest: true
      require_encryption_in_transit: true
      key_reference: "kms://approved-prod-key"
      object_versioning: true
      raw_event_retention_days: 30
      stream_replay_requirement_days: 21
      checkpoint_prefix: "s3://company-lake-prod/checkpoints/"
      checkpoint_cleanup: "approved_runbook_only"

    warehouses:
      - name: "prod_transform_wh"
        workload: "batch_transform"
        size_class: "medium"
        auto_suspend_minutes: 10
        max_concurrent_queries: 8
        monthly_cost_budget_usd: 6000
      - name: "prod_bi_wh"
        workload: "interactive_bi"
        size_class: "small"
        auto_suspend_minutes: 10
        max_concurrent_queries: 16
        monthly_cost_budget_usd: 3000

    principals:
      - name: "svc_prod_transform"
        catalog_write_namespaces: ["silver", "gold"]
        storage_write_prefixes:
          - "s3://company-lake-prod/silver/"
          - "s3://company-lake-prod/gold/"
        warehouse_use: ["prod_transform_wh"]

  development:
    catalog:
      name: "dev_analytics"
    storage:
      bucket: "company-lake-dev"
      public_access: false
      require_encryption_at_rest: true
    warehouses:
      - name: "dev_shared_wh"
        workload: "development"
        size_class: "small"
        auto_suspend_minutes: 5
        monthly_cost_budget_usd: 500
```

Các giá trị và URI là minh họa. Việc YAML ghi `public_access: false` **không tự tắt quyền public** của bucket thật: cần module provider/IaC chuyển thành policy có hiệu lực, kiểm tra plan và kiểm thử sau apply. Tương tự, `checkpoint_cleanup` chỉ là policy intent; muốn bảo vệ phải có cơ chế thực thi và quyền phù hợp.

### 8.2. Invariants để chặn cấu hình nguy hiểm

Trước khi apply, CI nên kiểm tra:

1. Tên catalog, warehouse và bucket trong production phải có owner và môi trường rõ.
2. Storage location của một namespace prod phải nằm trong tập prefix prod đã duyệt.
3. Principal dev không có quyền ghi vào catalog/bucket prod.
4. Bucket chứa dữ liệu nội bộ không được public; có encryption, audit và policy lifecycle.
5. Checkpoint/log/metadata retention đáp ứng replay/recovery requirements hoặc có nguồn phục hồi khác được duyệt.
6. Warehouse có giới hạn size/concurrency/timeout/budget phù hợp policy, trừ ngoại lệ ký duyệt.
7. Không có giá trị secret plaintext trong Git, log hoặc IaC plan được chia sẻ rộng.
8. Mọi thay đổi phá vỡ table location/schema/permission có change plan, consumer impact và rollback.
9. Không có hai module IaC hoặc hai hệ điều phối cùng tuyên bố quản lý một tài nguyên với state xung đột.
10. Sau apply, kiểm tra trạng thái thực để xác nhận policy có hiệu lực — không chỉ “plan xanh”.

### 8.3. Ví dụ Python: kiểm tra một số bất biến cấu hình

Đoạn sau minh họa kiểm tra một **object dict đã parse từ cấu hình được tin cậy**; không phải bộ policy đầy đủ và **không thực hiện thay đổi cloud**:

```python
def validate_platform_config(config: dict) -> list[str]:
    errors = []
    envs = config["environments"]
    prod = envs["production"]
    dev = envs["development"]

    prod_bucket = prod["storage"]["bucket"]
    dev_bucket = dev["storage"]["bucket"]

    if prod_bucket == dev_bucket:
        errors.append("Development and production must not share bucket")

    if prod["storage"].get("public_access") is not False:
        errors.append("Production storage must not be public")

    if prod["storage"].get("require_encryption_at_rest") is not True:
        errors.append("Production storage encryption is required")

    raw_days = prod["storage"]["raw_event_retention_days"]
    replay_days = prod["storage"]["stream_replay_requirement_days"]
    if raw_days < replay_days:
        errors.append("Raw retention shorter than replay requirement")

    allowed = "s3://" + prod_bucket + "/"
    for namespace in prod["catalog"]["namespaces"]:
        location = namespace["storage_prefix"]
        if not location.startswith(allowed):
            errors.append(
                "Namespace location outside prod bucket: "
                + namespace["name"]
            )

    for wh in prod["warehouses"]:
        if wh["auto_suspend_minutes"] <= 0:
            errors.append("Auto suspend missing: " + wh["name"])

    return errors

# Sau khi parse cấu hình YAML ở trên bằng parser được phép:
# violations = validate_platform_config(config)
# if violations: raise RuntimeError(violations)
```

Trong production, không chỉ dùng `startswith` để bảo vệ đường dẫn: phải parse/canonicalize URI, kiểm tra chính xác scheme/bucket/prefix (tránh path alias, escape và encoding), thực thi IAM và dùng policy-as-code/validator theo schema có kiểu. Mẫu trên chỉ dạy cách biểu diễn invariant; không thay thế test quyền thực hoặc Terraform plan.

### 8.4. Tách state, modules và credentials IaC

Một thực hành vận hành quan trọng:

- Quản lý state IaC trong backend có khóa/locking, versioning, mã hóa và quyền riêng; không lưu state local trên máy cá nhân hoặc commit vào Git.
- Tách state/resource boundaries theo environment và mức độ rủi ro; tránh một plan dev kéo theo thay đổi prod.
- Chạy `plan` dưới identity có quyền đọc cần thiết; chỉ `apply` bằng pipeline/role được phê duyệt, có audit.
- Giữ version module và provider đã khóa; test upgrade và migrations trước khi apply.
- Không tin “rollback Git commit” sẽ đảo ngược ngay các thao tác phá hủy đã thực hiện; data, metadata và permission có thể cần kế hoạch restore riêng.
- Nếu tài nguyên đã được tạo thủ công, phải nhập/import theo quy trình đúng trước khi giao cho IaC; không để automation tạo bản sao/giành ownership bất ngờ.

**IaC drift** là khác biệt giữa trạng thái mong muốn và trạng thái đang chạy. Không phải drift nào cũng nên tự động sửa ngay: một thay đổi khẩn cấp đã được phê duyệt trong incident có thể đang bảo vệ production; cần đối chiếu, phân loại và reconciliation có owner.

## 9. Kết nối cấu hình với dbt, Spark và Airflow

Platform configuration nên cung cấp **tham chiếu có tên rõ ràng** cho job thay vì bắt từng pipeline hard-code secret, bucket và warehouse.

### 9.1. dbt

dbt project xác định mô hình, tests và dependencies; adapter/profile chọn target, credentials và endpoint theo engine. Quy trình an toàn:

- Mỗi môi trường dùng **target/profile được cấu hình rõ**, không “default về prod” khi thiếu biến.
- Service identity của CI/dev không có quyền ghi prod.
- dbt models dùng `source`/`ref` hoặc relation names được kiểm soát, không tự ghép path bucket tùy tiện.
- Warehouse/compute của batch được phân bổ theo workload; timeout, retry và concurrency không vượt quota.
- Khi đổi schema/catalog name, chạy compile và test với đúng adapter/version; kiểm tra macros, hooks và materializations có SQL dynamic.
- Data contract/quality test và lineage gắn với phiên bản model đã publish.

Một ví dụ quy tắc cấu hình trong `dbt_project.yml` (trích đoạn; việc target profile cụ thể tùy adapter):

```yaml
name: "analytics"
version: "1.0.0"
config-version: 2
profile: "analytics_warehouse"

models:
  analytics:
    staging:
      +materialized: view
    marts:
      +materialized: incremental
      +schema: gold
```

Đây không tự định nghĩa warehouse vật lý hay quyền. Adapter và profile được chọn theo môi trường, đồng thời **không nên đưa mật khẩu vào file dự án**. Một số adapter không hỗ trợ cùng materialization/namespace semantics; phải kiểm tra cấu hình thực tế trước khi triển khai.

### 9.2. Spark

Spark có thể dùng catalog integration, warehouse/compute pool, object store connector, checkpoint và runtime libraries. Không nên “thử nhiều tên catalog cho tới khi kết nối được”; phải có môi trường và cấu hình chính xác.

```python
# Mã minh họa bên trong Spark job, giả định platform inject
# catalog đã được chuẩn hóa và identity có quyền đúng môi trường.
import os
from pyspark.sql import SparkSession

environment = os.environ["APP_ENV"]
catalog = os.environ["DATA_CATALOG"]

expected_catalog = {
    "development": "dev_analytics",
    "production": "prod_analytics",
}
if environment not in expected_catalog:
    raise ValueError("Unsupported environment")
if catalog != expected_catalog[environment]:
    raise ValueError("Catalog does not match environment")

spark = SparkSession.builder.appName("orders-transform").getOrCreate()

# Catalog phải được Spark runtime/connector cấu hình sẵn trước khi dùng.
# Không nhận tên catalog hoặc storage path tùy ý từ HTTP request.
spark.sql("SELECT 1").collect()
```

Kiểm tra trong code là **defense in depth**, không thay cho IAM/storage policies. Với Spark streaming cần thêm checkpoint path riêng, source offsets, watermark policy và sink commit semantics; thay đổi checkpoint hoặc table format có thể yêu cầu state migration/replay, không chỉ restart process.

### 9.3. Airflow / orchestrator

Airflow hoặc công cụ điều phối khác cần biết:

- Kết nối/secret backend nào được sử dụng theo môi trường; tránh secret nằm trong DAG code.
- Lịch chạy, pool/concurrency, task retries, execution interval và backfill policy.
- Runtime image, dbt/Spark artifact version, warehouse/cluster ID và output catalog.
- Data quality gate trước khi công bố output.
- Job/run IDs liên kết tới catalog, lineage, input snapshot và quality evidence.
- Khi thay đổi cấu hình chung, phạm vi DAG affected và thứ tự rollout.

Một DAG có thể chạy thành công dù parameter `output_schema` trỏ nhầm sang môi trường khác nếu identity có quyền quá rộng. Do đó phải **chặn bằng policy ở platform** và test “negative access” trên staging trước khi promote.

### 9.4. Ràng buộc phiên bản liên hệ

Để tái lập một lần chạy cần ghi:

```text
Git commit + IaC config revision
    + runtime/adapter image digest
    + catalog identifier and table format version
    + warehouse/compute settings
    + storage prefix / security policy revision
    + input snapshot / offsets
    + job run ID
    -> published dataset version + quality result
```

Nếu warehouse size thay đổi giữa hai lần chạy, hiệu năng/cost có thể khác dù SQL giống nhau; nếu catalog pointer đổi, logic query có thể đọc một data version khác. Cả hai đều cần có trong hồ sơ điều tra sự cố.

## 10. Quy trình CI/CD cho thay đổi cấu hình dùng chung

Đổi config của một tài nguyên chung là **thay đổi có khả năng tác động chéo**, nên cần quy trình khác với sửa một câu SQL đơn lẻ.

```mermaid
flowchart TD
    PR["Pull request cấu hình"] --> V["Parse + schema validation + lint"]
    V --> S["Security / policy-as-code checks"]
    S --> PL["IaC plan + dependency/impact review"]
    PL --> AP{"Owner approve?"}
    AP -- "Không" --> PR
    AP -- "Có" --> ST["Apply staging / integration tests"]
    ST --> C{"Data + access + SLA đạt?"}
    C -- "Không" --> FIX["Sửa hoặc rollback staging"]
    FIX --> PR
    C -- "Có" --> PROD["Production canary / change window"]
    PROD --> OBS["Drift + quality + cost + consumer monitor"]
    OBS --> END["Đóng thay đổi với bằng chứng"]
```

### 10.1. Kiểm thử trước khi apply

| Gate | Kiểm tra | Hành động khi fail |
| --- | --- | --- |
| YAML/HCL/schema | Giá trị, kiểu, required fields, reference resolution | Không apply |
| Naming/scope | Namespace/location đúng environment, không trùng owner | Không apply |
| Security | Bucket public, encryption, KMS, IAM, secret leak, network | Chặn và yêu cầu security review |
| Cost | Warehouse size, autosuspend, quota, budget forecast | Review hoặc chặn vượt policy |
| Compatibility | Catalog rename, table format, external location, connector versions | Chưa promote |
| Lineage/consumer impact | Job/BI/API nào dùng resource, deprecation plan | Yêu cầu kế hoạch migration |
| Backup/DR | Có snapshot, state backup, rollback/restore, RPO/RTO | Chưa apply thay đổi phá hủy |
| Staging/integration | dbt compile/tests, Spark read/write, Airflow connection, BI read | Khắc phục trước prod |
| Negative access | Dev role không ghi prod; reader không `DROP`; direct bucket path không bypass policy | Chặn nếu quyền vượt phạm vi |

Một `plan` cho thấy resource sẽ bị **destroy/recreate** không có nghĩa nên chấp nhận chỉ vì tool yêu cầu. Phải xác định hậu quả với catalog data, snapshot, grants, consumer và quyền rollback. Đặc biệt không áp tự động `force destroy` hoặc xóa bucket/table chỉ để pipeline CI xanh.

### 10.2. Triển khai qua staging và canary

- Thử trên staging dùng engine/table format/runtime gần production theo điều kiện bảo mật.
- Với quyền hoặc warehouse config, chọn một nhóm workload/dataset ít rủi ro; kiểm tra query latency, throughput, access denied, chi phí.
- Với catalog location hoặc thay đổi storage, chuẩn bị migration, shadow copy, reconciliation và cutover; **không canary bằng cách tạo hai writer cùng ghi vào một path không được hỗ trợ**.
- Rollout có thời điểm rõ, owner trực, tiêu chí dừng và các query/data tests đang giám sát.
- Nếu lỗi xuất hiện, dừng mở rộng, bảo toàn bằng chứng, quay về cấu hình tương thích hoặc thực hiện restore/backfill đã kiểm chứng.

### 10.3. Rollback có nhiều lớp

| Thay đổi | Có thể revert file config là đủ? | Cần cân nhắc |
| --- | --- | --- |
| Tăng warehouse size | Thường tương đối dễ | SLA/latency khi giảm, queue và budget |
| Giảm warehouse concurrency | Có thể dễ nhưng có tác động | Backlog, query timeout, batch deadlines |
| Cấp quyền đọc nhầm | Revoke cần khẩn cấp | Điều tra audit và dữ liệu đã bị truy cập |
| Đổi catalog name | **Không luôn** | SQL hardcoded, dbt ref, dashboard, grants |
| Di chuyển table location | **Không** | Copy data/log/manifest, writer fencing, snapshot pointers |
| Xóa bucket/snapshot | **Không** | Backup/restore, có thể mất vĩnh viễn |
| Đổi checkpoint/retention | **Không** | State/offset replay, nguy cơ mất/trùng sự kiện |

Đừng coi “Git revert thành công” là đã khôi phục hệ thống. Sau rollback phải **đọc lại tài nguyên thực, chạy data quality/contract và xác nhận consumer**.

## 11. Giám sát, drift detection và FinOps

Cấu hình thay đổi không chỉ qua CI: admin thao tác nóng, cloud policy tự điều chỉnh, tool khác ghi cùng tài nguyên hoặc provider cập nhật giá/giới hạn. Hệ thống cần phát hiện những khác biệt này.

| Tín hiệu | Metric/event gợi ý | Ai cần nhận? |
| --- | --- | --- |
| Desired vs actual config | `config_drift_detected_total`, drift diff có nhãn resource/field | Platform owner |
| Permission change | Audit IAM/catalog grants, public access violations | Security + platform |
| Catalog table mismatch | Invalid table pointers, schema/format mismatch, orphan entries | Data platform + producer |
| Warehouse saturation | Queue wait, p95 query latency, utilization, timeout, autosuspend state | Workload/BI owner |
| Cost anomaly | Compute minutes/credits, idle cost, storage growth, egress | FinOps + resource owner |
| Lifecycle/risk | Retention policy diff, object deletion, replay window remaining | Storage/streaming owner |
| Job configuration | Runtime version, catalog target, checkpoint path, deployment digest | DataOps + pipeline owner |
| Serving quality | Freshness, data quality, consumer impact, publish failures | Data owner + consumer owner |

### 11.1. Phân loại drift

- **Security-critical drift:** bucket public, role dev có quyền prod, mã hóa bị vô hiệu, retention xóa quá sớm. Chặn/thông báo ưu tiên cao và xử lý theo incident runbook.
- **Operational drift:** warehouse size đổi, concurrency giảm, query timeout thay đổi; đánh giá SLA và budget.
- **Metadata drift:** catalog pointer, owner/tags/schema/lineage không khớp nguồn quản trị; có thể làm consumer đọc sai.
- **Authorized emergency change:** thao tác nóng có phê duyệt để cứu hệ thống; cần ghi lại vào nguồn khai báo sau khi ổn định, không để IaC tự ghi đè khi chưa đánh giá.

### 11.2. Cost attribution trên tài nguyên chung

Một warehouse dùng chung có thể khiến nhóm A tạo query nặng còn nhóm B chịu phí trong báo cáo. Nên gắn tag/label theo environment, domain, team và workload; kết hợp query history/job ID để phân bổ chi phí có căn cứ. **Không phải nhà cung cấp nào cũng cung cấp phân bổ chính xác từng query khi warehouse shared**; cần công khai quy tắc chargeback/showback và phần chi phí idle/overhead.

Storage cost cũng bao gồm data, transaction metadata, snapshot, backup, checkpoint, object version, replication và network. Một chính sách cleanup chỉ nhìn dung lượng data table có thể bỏ qua snapshot/log còn chiếm phí, nhưng **dọn sai có thể phá khả năng khôi phục**.

## 12. Runbook sự cố cấu hình dùng chung

### 12.1. Khi phát hiện catalog trỏ sai storage

1. **Phát hiện:** query lỗi, báo schema mismatch, missing snapshot/file hoặc kết quả không đúng.
2. **Contain:** dừng publish/DDL job liên quan, ngăn writer mới tác động path nguy hiểm; thông báo consumer có khả năng ảnh hưởng.
3. **Khoanh vùng:** lấy catalog revision, table location, snapshot ID, commit history, log IaC apply và identity đã thao tác.
4. **Kiểm chứng:** đọc data/table metadata tại snapshot cũ và mới; không tự đổi pointer qua lại khi file đang được ghi.
5. **Khôi phục:** theo table format và engine, restore pointer/snapshot, remount/register hoặc rebuild theo runbook; nếu đã mất data phải sử dụng backup/replay.
6. **Đối soát:** schema, unique key, row count, checksum/aggregate nghiệp vụ, quyền, lineage, consumer query.
7. **Mở lại:** chỉ sau quality gate, kiểm tra dbt/Spark/BI và xác nhận dữ liệu đang phục vụ đúng version.
8. **Hậu kiểm:** bổ sung policy để ngăn thay location ngoài workflow và ghi nguyên nhân.

### 12.2. Khi warehouse dùng chung bị nghẽn hoặc vượt ngân sách

- Xác định workload bằng query history, job/run ID và compute metrics; không đổ lỗi khi chỉ thấy CPU cao.
- Giới hạn query gây áp lực, throttle hoặc chuyển workload batch sang compute riêng nếu kiến trúc cho phép.
- Kiểm tra thay đổi size/concurrency/autosuspend mới nhất và ảnh hưởng tới queue/cold start.
- Đánh giá SLO của các consumer thiết yếu trước khi giảm tài nguyên vì tiết kiệm.
- Nếu cần rollback cấu hình, dùng phiên bản được phê duyệt và quan sát lại p95 latency, timeout, backlog và phí.
- Ghi định mức và điều chỉnh capacity planning để tránh lặp lại.

### 12.3. Khi storage lifecycle đã xóa file quá sớm

1. Dừng job cleanup/lifecycle nếu có thể và ngăn xóa thêm sau khi được phê duyệt.
2. Xác nhận phạm vi file, transaction log/snapshot/stream checkpoint bị ảnh hưởng.
3. Kiểm tra object versioning/replication/backup và quyền KMS; tránh thao tác restore phá thêm file.
4. Chọn recovery point nhất quán giữa data, metadata, offset và job state.
5. Restore vào không gian cô lập; kiểm tra file integrity, schema, data quality và khả năng replay.
6. Chỉ publish/cutover khi producer và consumer quan trọng được xác minh.
7. Sửa retention policy theo yêu cầu time travel, replay/DR và nghĩa vụ xóa; cập nhật IaC để không lặp drift.

**Sự cố quyền truy cập** phải có thêm bước chặn quyền, bảo toàn audit, đánh giá dữ liệu đã được truy cập và xử lý theo quy trình bảo mật. Không biến runbook data engineering thành lý do tái cấp quyền admin rộng cho mọi job.

## 13. Bài tập tình huống: chuẩn hóa hạ tầng dùng chung

Một nhóm có môi trường `development` và `production` phục vụ pipeline orders. Mô hình thiết kế yêu cầu dev không thể ghi prod; raw events cần giữ để replay **21 ngày**; bảng gold production chỉ cho reader truy vấn; compute warehouse batch có thể autosuspend khi idle.

Bản kiểm tra thực tế phát hiện các cấu hình sau (đều là giả định học tập):

| Tài nguyên | Trạng thái đang có | Mục tiêu |
| --- | --- | --- |
| Catalog dev | `dev_analytics`, nhưng default storage prefix là `s3://company-lake-prod/sandbox/` | Dev chỉ ghi storage dev |
| Catalog prod | `prod_analytics.gold` đăng ký bảng qua catalog | Metadata và storage pointer chính xác |
| Bucket prod | Bị bật public read bằng một policy ngoài IaC | Không public, truy cập theo IAM/policy |
| Bucket raw | Lifecycle xóa object sau **7 ngày** | Đủ replay **21 ngày** hoặc có nguồn khôi phục tương đương đã chứng minh |
| Identity dev job | Có quyền ghi vào `s3://company-lake-prod/` | Chỉ ghi prefix/bucket dev |
| Compute prod batch | Luôn bật, giá giả định **0,30 USD/phút** | Chọn autosuspend phù hợp SLA và ngân sách |
| Workload batch | 4 khung không giao nhau/ngày, mỗi khung hoạt động 45 phút | Cần đủ thời gian chạy, sau đó có thể suspend |
| Autosuspend giả định | Sau **10 phút** idle; bỏ qua cold start và minimum billing | Ước lượng chi phí sau thay đổi |
| Consumer | Dashboard Finance đọc `prod_analytics.gold.daily_revenue` | Không bị gián đoạn hay đổi số liệu ngoài kế hoạch |

**Yêu cầu thực hành:**

1. Liệt kê ít nhất **bốn vi phạm** cần chặn ngay và phân nhóm security, reliability hay cost.
2. Vì sao chỉ sửa YAML `default_storage_prefix` về dev chưa đủ để bảo vệ prod? Nêu hai lớp enforcement phải xác minh.
3. Tính chi phí compute/ngày nếu luôn bật và nếu chỉ bật trong 4 khung hoạt động 45 phút, rồi tự suspend sau 10 phút idle mỗi khung. Tính khoản chênh theo giả định.
4. Lập kế hoạch sửa policy public access, quyền dev role và catalog storage mapping mà **không xóa/mất dữ liệu sản xuất**.
5. Nếu đang có bảng external ở `prod_analytics.gold` trỏ vào bucket production, có nên tự sửa pointer sang bucket dev để “đồng bộ” cấu hình không? Giải thích.
6. Hãy phác thảo các gate CI bắt buộc để phát hiện những lỗi trên trước khi `apply`.
7. Đề xuất ba metric drift/FinOps và ba phép kiểm thử hậu triển khai, gồm ít nhất một **negative access test**.
8. Nếu Airflow đã tạo DAG runs nhưng warehouse suspend quá sớm làm các task chậm, làm sao chỉnh autosuspend mà không phá SLA hoặc gây bill vượt ngân sách?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Các lỗi quan trọng: dev catalog trỏ path prod; dev identity có quyền ghi prod; prod bucket public read; raw retention 7 ngày ngắn hơn replay 21 ngày. Warehouse always-on chưa nhất thiết “sai bảo mật” nhưng có nguy cơ chi phí lớn cần đánh giá.
- Phải sửa **cấu hình catalog/connection và policy thực ở IAM/storage**, kèm kiểm thử rằng dev role **không thể** ghi prod. Chỉ thay một chuỗi YAML không thu hồi quyền đã cấp.
- Luôn bật: `24 × 60 × 0,30 = 432,00 USD/ngày`. Autosuspend: `4 × (45 + 10) × 0,30 = 66,00 USD/ngày`. Tiết kiệm lý thuyết **366,00 USD/ngày**, chưa tính minimum billing, cold start, query không đúng bốn khung và phí khác.
- Ưu tiên contain public access và quyền ghi prod của dev; thu hồi/grant lại theo least privilege có audit. Sửa default location dev và test trên namespace thử; không sửa location của bảng prod đang phục vụ nếu không có migration tương thích. Tăng retention/replay bảo vệ dữ liệu còn lại, xem backup cho dữ liệu đã mất; cập nhật nguồn khai báo và apply có phê duyệt.
- Không tự chuyển bảng prod sang dev: đây là thay đổi dữ liệu/metadata nguy hiểm, cần đánh giá snapshot, files, table format, rights và consumer. Cần giữ catalog pointer production đúng.
- CI: schema/naming checks, allowlist prefix, IAM policy và public-access policy, encryption, retention vs replay, budget/autosuspend, plan diff destroy/recreate, integration read/write/negative-access tests, consumer impact review.
- Ví dụ metrics: `config_drift_detected_total`, `warehouse_idle_compute_minutes`, `storage_public_policy_violations`; sau apply test dev không ghi prod, prod service đọc/ghi đúng prefix, Finance BI SELECT bảng gold và quality/reconciliation PASS.
- Kiểm tra queue time, task concurrency, cold start, thực tế traffic giữa khung; dùng autosuspend delay phù hợp hoặc đặt warehouse/compute riêng cho workload cần liên tục; đo chi phí sau rollout và canary trước khi tăng hoặc giảm size.

</details>

## 14. Checklist quản lý cấu hình catalog, warehouse và storage dùng chung

- [ ] Có inventory, owner, môi trường và consumer/lineage cho từng resource trọng yếu.
- [ ] Catalog, warehouse và storage có naming convention cùng bản đồ namespace/location nhất quán.
- [ ] Dev/staging/prod được cô lập bằng policy thực; không chỉ nhãn tên hay biến môi trường.
- [ ] Có một nguồn trạng thái mong muốn được version hóa, kiểm tra và quản lý người được `apply`.
- [ ] Catalog/grants/schema/table format được quản lý có kiểm soát; không có bảng mồ côi hoặc pointer không hợp lệ trong phạm vi đã xác minh.
- [ ] Managed/external table semantics và các thao tác `DROP`/migrate đã được xác nhận theo engine.
- [ ] Warehouses được phân nhóm theo SLO, có quota, concurrency, timeout, autosuspend và cost tags.
- [ ] Storage có IAM/KMS/encryption, audit, versioning/backup và lifecycle theo lớp dữ liệu.
- [ ] Retention log, snapshot, checkpoint, raw và backup đáp ứng yêu cầu replay, DR và quyền riêng tư.
- [ ] Job dbt, Spark, Airflow chọn đúng catalog/warehouse/storage theo environment và identity, không chứa secret plaintext.
- [ ] CI kiểm schema, policy-as-code, IaC plan, compatibility, quyền âm tính (*negative access*) và consumer impact.
- [ ] Thay đổi có destroy/recreate, di chuyển location hoặc thay table format yêu cầu migration/restore plan rõ ràng.
- [ ] Có staged rollout/canary, quality gates, data reconciliation và rollback/forward fix hợp lệ.
- [ ] Sau apply có kiểm tra thực trạng, drift detection, access audits, cost dashboards và cảnh báo.
- [ ] Mỗi thay đổi có owner, ticket/PR, commit/plan ID, thời điểm apply, bằng chứng kiểm thử và ngày đánh giá lại.
- [ ] Khi incident xảy ra, biết cách đóng băng thay đổi, khoanh vùng data/metadata/compute, khôi phục và xác nhận consumer trước khi đóng sự cố.

**Ghi nhớ:** catalog là nơi định danh và quản trị dữ liệu, warehouse cung cấp năng lực xử lý, còn storage giữ trạng thái vật lý và lịch sử cần để khôi phục. Quản lý ba lớp như những phần rời rạc sẽ tạo lỗ hổng về quyền, chất lượng và chi phí. Trong DataOps, cấu hình dùng chung cần được **khai báo có version, kiểm thử, phân quyền, quan sát và khôi phục như một sản phẩm nền tảng** để các pipeline dbt/Spark, kho dữ liệu và consumer có thể phát triển mà không phá nhau.
