# Diễn tập khôi phục dữ liệu, metadata và trạng thái điều phối

Trong chương **Độ tin cậy vận hành** của module **DATA_ENGINEERING**, một hệ thống kho dữ liệu hoặc lakehouse được xem là có khả năng phục hồi khi có thể khôi phục **dữ liệu đúng**, **metadata mô tả đúng dữ liệu đó** và **trạng thái thực thi pipeline đủ nhất quán để tiếp tục chạy**. Việc khôi phục thành công vài file Parquet chưa đủ nếu catalog trỏ sai snapshot; khởi động lại Airflow chưa đủ nếu một DAG ghi trùng phân vùng; và việc Spark Structured Streaming tiếp tục chạy chưa đủ nếu checkpoint và sink không còn đồng bộ.

**Diễn tập khôi phục** (*disaster recovery drill*) là thực hành có kế hoạch trong môi trường được cô lập để kiểm chứng toàn bộ chuỗi khôi phục, đo thời gian thực tế, tìm thiếu sót và cải tiến runbook. Đây không phải hành động gây sự cố trên production để “thử xem có tự sửa được không”.

Bài học giải thích cách chuẩn bị các bản sao lưu và **điểm khôi phục nhất quán**, sử dụng RPO/RTO, khôi phục các tầng data–metadata–orchestration, xử lý offset/checkpoint và backfill, đối soát đầu ra, đồng thời tổ chức một buổi diễn tập có bằng chứng. Các con số và công cụ trong ví dụ là **giả định học tập**, phải điều chỉnh theo SLA, kiến trúc và yêu cầu bảo mật thực tế.

**Sau bài học, người học có thể:**

- Phân biệt backup, restore, failover, replay và rebuild; tính và đo RPO/RTO.
- Lập bản đồ phụ thuộc phục hồi cho object storage, catalog, schema, DAG/task state và streaming checkpoint.
- Chọn điểm khôi phục nhất quán để không tạo metadata mồ côi hoặc xử lý trùng dữ liệu.
- Thiết kế dry run, thử nghiệm chuyển vùng, restore drill và kế hoạch quay về an toàn.
- Xác minh quyền truy cập, tính đúng đắn dữ liệu, SLA và mức sẵn sàng của consumer trước khi tuyên bố khôi phục hoàn tất.

## 1. “Khôi phục được” nghĩa là khôi phục những gì?

Một data platform thông thường có nhiều lớp cần quản lý độc lập:

| Lớp | Tài sản cần xét | Nếu bỏ sót |
| --- | --- | --- |
| **Dữ liệu gốc/bản tin** | CDC log, Kafka topic, file landing, bronze, source snapshots | Không có dữ liệu để replay; nguy cơ mất sự kiện |
| **Dữ liệu biến đổi** | Silver/gold, bảng mart, materialized views, feature store | Dashboard/API phục vụ số liệu thiếu hoặc sai |
| **Table metadata** | Schema, partition, manifest, transaction log, snapshot pointer | Data file còn nhưng bảng không đọc được hoặc đọc sai version |
| **Catalog và governance** | Namespace, table registration, quyền, owner, tags, policy, lineage | Không tìm được bảng, quyền bị mở quá rộng hoặc metadata lỗi thời |
| **Orchestration** | DAG definitions, DAG run/task instance, scheduling metadata, queues, trigger state | Chạy lại sai lịch, bỏ lượt chạy, nhân đôi side effect |
| **Streaming state** | Offset, consumer group, checkpoint, state store, watermark, sink transaction ID | Mất/trùng sự kiện, không khôi phục được aggregate có trạng thái |
| **Runtime và cấu hình** | Image/lockfile, connector, biến cấu hình, secret references, IAM | Restore dữ liệu xong nhưng job không kết nối hoặc không tương thích |
| **Bằng chứng và vận hành** | Backup manifest, checksums, audit, runbook, SLO, incident timeline | Không biết đã restore đến đâu, thiếu cơ sở đóng sự cố |

**Backup** là bản sao giúp khôi phục; **restore** đưa bản sao trở lại hệ thống; **failover** chuyển hoạt động sang hệ dự phòng; **replay** xử lý lại sự kiện từ log; **rebuild** tái tính kết quả biến đổi từ nguồn đáng tin. Chúng có quan hệ nhưng không thay thế cho nhau. Ví dụ, khôi phục catalog không tự phục hồi các object data đã bị xóa; còn replay chỉ làm được khi nguồn có đủ lịch sử và logic ghi đích idempotent.

### 1.1. Các lỗi thực tế cần mô phỏng

- Xóa nhầm một partition hoặc đổi schema khiến bảng không còn đọc được.
- Object storage hoặc vùng hạ tầng mất truy cập; replication chậm hoặc mang theo hành động xóa nhầm.
- Catalog/metastore lỗi, trỏ tới location/snapshot không còn tồn tại.
- Airflow metadata database hỏng, scheduler không biết DAG run đã chạy đến bước nào.
- Spark driver chết, streaming checkpoint không tương thích với bản ứng dụng mới.
- Dữ liệu đầu ra đã được ghi nhưng task báo thất bại trước khi ACK: chạy lại có thể ghi trùng.
- Secret, IAM role hoặc khóa giải mã không khả dụng dù file backup vẫn còn.
- Một phiên bản pipeline mới làm sai dữ liệu; muốn quay lui phải xem cả version bảng và state của consumer.

**Định nghĩa phạm vi:** diễn tập phải chọn một tập asset, môi trường, kịch bản và mục tiêu rõ. Không biến bài thử một bảng silver thành tuyên bố toàn bộ data platform đã đạt yêu cầu disaster recovery.

## 2. RPO, RTO, độ bền và mức khôi phục

Hai chỉ tiêu cơ bản:

- **RPO — Recovery Point Objective:** mức mất dữ liệu tối đa có thể chấp nhận, đo bằng khoảng cách thời gian giữa thời điểm sự cố và **điểm dữ liệu cuối cùng thực sự phục hồi được** theo định nghĩa đã thống nhất.
- **RTO — Recovery Time Objective:** thời gian tối đa từ mốc kích hoạt sự cố đến khi **dịch vụ và consumer trọng yếu đã phục hồi theo tiêu chí chấp nhận**, không chỉ đến khi một tiến trình bật lại.

```text
RPO thực tế = thời điểm sự cố - mốc dữ liệu cuối đã khôi phục chắc chắn
RTO thực tế = thời điểm xác nhận phục hồi - thời điểm bắt đầu sự cố
```

Trong data engineering, phải định nghĩa **mốc dữ liệu cuối** thuộc loại nào: sự kiện nguồn đã commit, offset CDC, ingestion watermark, object đã durable, hay batch mart đã publish. Nếu ghi “RPO 5 phút” nhưng chỉ chứng minh event-time của dashboard, kết luận có thể sai vì nguồn đã nhận sự kiện trễ. RPO nên gắn một đơn vị khôi phục cụ thể (ví dụ log sequence number hoặc snapshot/offset range); thời gian là thước đo theo thỏa thuận.

**Ví dụ:** sự cố lúc 14:00 UTC. Sau khôi phục, dữ liệu đáng tin mới nhất bao phủ các commit nguồn đến 13:55. Nếu các khoảng giữa được đối soát đầy đủ, mất tối đa 5 phút tiến độ tại mốc đó, tức RPO thực tế 5 phút. Nếu dịch vụ phục vụ consumer lại bình thường lúc 15:10, RTO là 70 phút.

| Chỉ tiêu | Cần thống nhất với chủ sở hữu |
| --- | --- |
| RPO theo nguồn và mart | Không phải mọi tầng có cùng RPO; mart có thể tái dựng từ nguồn |
| RTO theo dịch vụ | API realtime và báo cáo tài chính có deadline khác nhau |
| RTO theo consumer | Cần tính cả dashboard refresh, downstream backfill và kiểm chứng |
| SLO/SLA | Tiêu chí đáp ứng, cửa sổ đo, ngoại lệ và cách truyền thông |
| Độ ưu tiên | Bảng critical có thể khôi phục trước bảng thử nghiệm |
| Tính đúng đắn | Không đổi dữ liệu sai lấy một RTO “đẹp”; kiểm chứng là một phần của phục hồi |

**RPO/RTO là mục tiêu, không phải lời hứa từ việc đã có backup.** Snapshot hàng giờ không tự đảm bảo RPO 5 phút nếu không có redo log/CDC để bù. Bản sao lưu ở cùng vùng lỗi, cùng khóa KMS bị mất hoặc chưa bao giờ thử restore cũng không tạo ra khả năng phục hồi đáng tin.

## 3. Chọn điểm khôi phục nhất quán trên nhiều lớp

Một pipeline thường có thứ tự:

```mermaid
flowchart LR
    A["Nguồn / CDC / Kafka"] --> B["Raw + Bronze"]
    B --> C["Silver"]
    C --> D["Gold / API / BI"]
    CAT["Catalog / Metastore<br/>schema + snapshot refs"] -.-> B
    CAT -.-> C
    CAT -.-> D
    OR["Airflow DAG run / Task state"] -.-> B
    OR -.-> C
    OR -.-> D
    CK["Stream offset / checkpoint"] -.-> B
    CK -.-> C
    BK["Backup manifest / recovery plan"] -.-> CAT
    BK -.-> OR
    BK -.-> CK
    BK -.-> B
```

Một **consistent recovery point** là tổ hợp các phiên bản cho phép hệ thống đọc và tiếp tục ghi mà không vi phạm những bất biến quan trọng. Không nhất thiết tất cả file phải có cùng timestamp; quan trọng là sự phụ thuộc giữa chúng hợp lệ.

Ví dụ:

- Data file và transaction log của bảng tại snapshot `S104` còn đầy đủ.
- Catalog phải trỏ tới bảng/namespace có thể đọc snapshot `S104`; không được trỏ tới file của `S109` đã mất.
- Airflow có thể báo task `load_silver` hoàn tất, nhưng nếu silver chỉ được restore về trước commit đó, phải đối chiếu lại rồi lên kế hoạch replay.
- Kafka checkpoint có offset `O1500` trong khi sink chỉ chứa dữ liệu đến `O1450`: nếu tiếp tục từ `O1501`, có nguy cơ mất sự kiện `1451..1500`.
- Nếu sink đã commit đến `O1500` nhưng checkpoint chỉ có `O1450`, replay có thể tạo trùng nếu sink không idempotent.

### 3.1. Chốt mốc bằng backup manifest

Một bản manifest khôi phục mang tính minh họa:

```yaml
recovery_set_id: dr-orders-2026-12-16-1340
captured_at_utc: "2026-12-16T13:40:00Z"
source:
  system: orders-cdc
  durable_position: "lsn:480000"
lakehouse:
  bronze_orders: "snapshot-310"
  silver_orders: "snapshot-207"
catalog:
  exported_revision: "catalog-92"
orchestrator:
  metadata_backup_ref: "backup://airflow/meta-1340"
streaming:
  checkpoint_ref: "backup://spark/orders-1340"
runtime:
  application_release: "orders-pipeline-v8"
  image_ref: "registry.example.invalid/orders@sha256:<approved-digest>"
verification:
  status: "PENDING"
```

Đây **không phải định dạng chuẩn của một sản phẩm**. Những ref là ví dụ, digest và snapshot ID chưa dùng để chạy được. Một recovery set thực tế cần backup ID, hash/ETag, vị trí lưu, quyền giải mã, trạng thái transaction và dấu hiệu cho biết ảnh chụp có đủ dữ liệu để restore hay không.

**Không mặc định** một manifest chụp lúc 13:40 có nghĩa mọi thành phần đã commit cùng lúc. Muốn có tính nhất quán liên hệ nhiều hệ thống, cần checkpoint/quiesce hoặc cơ chế xác nhận offset–sink commit và quản lý một điểm cắt chung. Với nhiều nguồn, có thể không tồn tại giao dịch toàn cục; thay vào đó xác lập một điểm phục hồi an toàn và replay các phần thiếu bằng thao tác idempotent.

### 3.2. Bảng dependency phục hồi

| Khôi phục | Phụ thuộc tối thiểu | Nguy cơ nếu phục hồi sai thứ tự |
| --- | --- | --- |
| Object storage/table files | Backup còn, KMS/credentials/namespace, đủ log/manifest | File thiếu, không giải mã được |
| Table metadata/catalog | Table files/snapshot còn, thông tin schema, location | Catalog trỏ tới dữ liệu không tồn tại |
| Warehouse/marts | Bronze/silver hoặc snapshot hợp lệ, schema compatible | Bản ghi sai/thiếu, metrics không thể đối soát |
| Airflow scheduler | DAG code/version, metadata DB, connections/identity | Phát lịch sai, retry và backfill không an toàn |
| Spark streaming | Code/connector, checkpoint/state tương thích, input log, sink | Bỏ sót/nhân đôi sự kiện |
| Consumer | Dataset version đã verified, quyền truy cập, refresh | Dashboard/API phục vụ bảng cũ hoặc bảng chưa kiểm chứng |

**Thứ tự không luôn tuyến tính:** có thể khôi phục catalog trước để định vị snapshot, nhưng *không công bố bảng* cho consumer khi metadata chưa được đối chiếu với file thực. Cần runbook cụ thể cho format/runtime đang dùng.

## 4. Chuẩn bị backup và khả năng phục hồi trước sự cố

### 4.1. Phạm vi backup không chỉ là dữ liệu

Một chiến lược khả thi thường kết hợp:

1. **Dữ liệu và log phục hồi:** snapshot/object version, transaction log/table metadata, event/CDC log đủ giữ trong cửa sổ RPO.
2. **Catalog và định nghĩa:** schemas, namespaces, table pointers, quyền, tags và chính sách quản trị dữ liệu theo khả năng export/backup của nền tảng.
3. **Orchestrator:** metadata DB và thông tin cấu hình cần phục hồi, DAG definitions lưu trong Git, version image/requirements; không nhầm Git với backup trạng thái DAG run.
4. **Streaming:** checkpoint/state cần nhất quán với log nguồn và sink. Nếu không thể sao lưu có tính nhất quán, chuẩn bị chiến lược xây lại state từ offset/snapshot an toàn.
5. **Security dependencies:** quyền IAM, secret references, KMS keys/rotation policies, network và DNS. Tránh sao chép bí mật thật vào manifest công khai.
6. **Recovery evidence:** backup jobs, hash kiểm chứng, restore test logs, bản đồ lineage, owner, SLO và quy trình truy cập khi hệ thống chính không hoạt động.

Cần tách failure domain: một bản sao ở cùng account/vùng lưu trữ với dữ liệu chính có thể chịu cùng lỗi hoặc bị một credential bị lộ xóa cả hai. Sử dụng phân quyền, immutability/offline copy, đa vùng/tài khoản khi được yêu cầu và retention bảo vệ. Cấu hình replication phải kiểm tra xem hành động xóa nhầm có được nhân bản ngay hay không.

### 4.2. Kiểm soát tính toàn vẹn, tính đọc được và bảo mật

| Kiểm soát | Kiểm chứng khi diễn tập |
| --- | --- |
| Backup hoàn tất | Có manifest, checksum/ETag thích hợp, không có file còn ghi dở |
| Khả năng giải mã | KMS/key và quyền còn dùng được, không xuất khóa ra log |
| Tương thích phiên bản | Table format/runtime, Airflow schema, driver, JVM/Python version được hỗ trợ |
| Quyền và ranh giới mạng | Identity phục hồi có quyền đúng; vùng restore không public |
| Retention và bản sao bất biến | Backup không hết hạn trước yêu cầu; khó bị thay/xóa trái phép |
| Truy vết | Gắn mã backup, source snapshot, thời gian chụp, restore run và owner |
| Test phục hồi | Đã thực sự mở/đọc/truy vấn dữ liệu, không chỉ kiểm tra backup job success |
| Quyền riêng tư | Dùng dữ liệu đã làm sạch hoặc môi trường có kiểm soát; áp lại deletion ledger khi restore |

**Backup success ≠ restore success.** Một ảnh chụp có thể tồn tại nhưng thiếu khóa giải mã, thiếu manifest, không phù hợp engine mới hoặc chỉ phục hồi được sau RTO. Diễn tập là cách phát hiện các khoảng trống này.

## 5. Khôi phục lakehouse và metadata đúng phiên bản

### 5.1. Dữ liệu, transaction log và catalog là một tập có quan hệ

Các định dạng bảng như Delta Lake, Apache Iceberg hoặc Apache Hudi quản lý phiên bản và cập nhật theo cơ chế khác nhau. Chỉ copy file Parquet không nhất thiết mang theo transaction log, manifest list, metadata JSON, delete file hoặc timeline; thao tác “khôi phục catalog” cũng không tự tái tạo file bị mất.

| Thành phần | Vai trò khi khôi phục | Điểm cần cảnh giác |
| --- | --- | --- |
| Data files | Chứa bản ghi thực tế | Các file tham chiếu phải còn và đọc được |
| Delta transaction log / metadata | Xác định version và các thao tác trên bảng | Không lấy log version mới trỏ vào file đã mất |
| Iceberg metadata/manifest/snapshot | Xác định cây snapshot và tập file | Catalog pointer phải trỏ version hợp lệ |
| Hudi timeline/metadata | Theo dõi commit và file group | Phục hồi timeline khớp dữ liệu |
| Catalog/metastore | Đăng ký bảng, location, schema và policy | Có thể mất bảng dù file còn hoặc rò quyền khi tạo lại |
| View/materialized view | Logic và dữ liệu phục vụ | Có thể phải rebuild và kiểm chứng phụ thuộc |
| Access control / tags | Quyền và chính sách quản trị | Restore metadata có thể làm sống lại quyền không còn hợp lệ |

Cần tham khảo quy trình phục hồi **theo engine và phiên bản đang chạy**. Các lệnh như time travel/restore, snapshot rollback hoặc maintenance **không hoán đổi cho nhau** giữa các định dạng. Nhiều hệ thống object store có versioning nhưng phục hồi một object đơn lẻ có thể làm hỏng tính nhất quán của tập metadata/manifest.

### 5.2. Trình tự diễn tập lakehouse tham khảo

1. Xác nhận recovery set đã được phê duyệt, snapshot mục tiêu và bản backup còn toàn vẹn.
2. Dựng **catalog, bucket và schema cô lập**; không khôi phục chồng lên đường dẫn production.
3. Khôi phục đúng tập data files cùng transaction log/manifest/timeline mà snapshot tham chiếu.
4. Import/đăng ký metadata catalog theo phiên bản tương thích; kiểm tra location, schema và pointer.
5. Kiểm tra quyền IAM, row/column policies, ownership, tags/lineage cơ bản; không tự copy role rộng từ môi trường drill sang production.
6. Mở bảng ở chế độ kiểm tra: đọc schema, lấy row count, kiểm tra khóa, partition, snapshot history, kiểm tra khả năng time travel theo phạm vi phù hợp.
7. Rebuild mart/view có thể tái tính; đối soát input–output theo batch/partition và data contract.
8. Chỉ công bố dữ liệu cho consumer trong một kịch bản failover thực khi đã đạt quality gates và được phê duyệt.

**Không chạy cleaner/VACUUM hoặc xóa snapshot cũ ngay sau restore chỉ để giảm dung lượng**: có thể làm mất file đang cần cho recovery/streaming và xóa bằng chứng trước khi đối soát. Maintenance phải theo plan đã kiểm chứng.

### 5.3. Metadata nào cần tái tạo và metadata nào phải đối chiếu?

- **Schema và bảng:** tên, loại, cột, partition, location, table format và pointer.
- **Phiên bản dữ liệu:** snapshot ID, commit/timeline, các file mà version tham chiếu.
- **Catalog governance:** owner, tags, policies, tài nguyên liên quan, quyền đặc biệt đã được duyệt.
- **Lineage:** quan hệ producer–consumer được tái dựng từ dbt manifest, Spark/OpenLineage events hoặc catalog, nhưng phải phân biệt lịch sử ghi nhận và lineage hiện hành.
- **Định nghĩa biến đổi:** SQL/dbt models và Python/Spark code phải lấy từ **commit đã phê duyệt**, không từ workspace không xác định.
- **Data contract và kiểm thử:** cùng contract/schema version phù hợp với snapshot, tránh chạy code mới trên schema cũ rồi tưởng lỗi backup.

Nếu hệ thống chỉ khôi phục dữ liệu và schema mà không có lineage runtime lịch sử, phải ghi **độ thiếu hụt metadata** trong kết quả drill. Không tuyên bố đã khôi phục đầy đủ một metadata catalog khi thiếu ownership/policy/lineage cần thiết.

## 6. Khôi phục trạng thái điều phối và scheduler

### 6.1. Airflow: mã DAG khác metadata database

Mã DAG thường lưu ở Git/image, còn Airflow metadata DB giữ thông tin DAG runs, task instances, scheduling state, một phần cấu hình và metadata khác tùy phiên bản/tích hợp. Ngoài ra còn có executor, hàng đợi, worker, secrets backend và hệ thống đích thực hiện side effect.

| Nhóm | Nguồn khôi phục | Xác minh |
| --- | --- | --- |
| DAG code và plugins | Commit Git, artifact/image digest | Parse đúng trên version Airflow tương thích |
| Metadata DB | Backup/PITR theo công cụ DB | Schema migration, DAG runs và task states hợp lệ |
| Scheduler/triggerer/executor | Cấu hình triển khai, runtime được kiểm thử | Không phát hai scheduler không được phối hợp; jobs/queues ổn định |
| Connection/Variables | Secret backend, config được quản lý hoặc backup có quyền | Không log secret, quyền đúng, endpoint đúng |
| Pools/concurrency | Config/metadata theo phiên bản | Không vượt giới hạn khi catchup |
| Tác vụ đang chạy | Logs, task IDs, trạng thái đích, commit markers | Đã ghi thành công chưa, cần rerun hay cần đánh dấu thủ công |
| XCom/logs/artifacts | Lưu trữ riêng hoặc metadata DB theo cấu hình | Không nhầm thiếu XCom với dữ liệu chính; xem rủi ro PII |
| Timetable và backfill | DAG schedule, logical date/data interval | Không bỏ sót hoặc chạy trùng khoảng |

**Khôi phục metadata DB tới một thời điểm cũ không tự đảo ngược side effect đã xảy ra ở warehouse hoặc API.** Ví dụ ở 10:01 task ghi partition và commit thành công; metadata backup lúc 10:00 báo `RUNNING`. Nếu scheduler mới retry ngay, có thể ghi lặp. Vì vậy, *task state* là tín hiệu điều phối, không phải bằng chứng cuối cùng của việc commit dữ liệu.

### 6.2. Runbook phục hồi orchestration

1. Tạm ngăn lịch chạy và consumer production theo thay đổi đã được phê duyệt; chọn một scheduler owner để tránh *split-brain*.
2. Khôi phục metadata DB vào môi trường cô lập đúng Airflow/database schema tương thích; không tự chạy migration phá hủy khi chưa có backup kiểm chứng.
3. Phục hồi mã DAG, dependency/runtime, cấu hình, IAM và secret references từ nguồn được phê duyệt.
4. Đối chiếu từng DAG run trọng yếu với **bằng chứng từ data sink**: partition/version đã commit, job external ID, idempotency key, log nguồn.
5. Phân loại task: đã commit và được xác nhận; chưa ghi; trạng thái không chắc; cần kiểm tra thủ công. Không “mark success” hàng loạt để dashboard xanh.
6. Bật lại scheduler/worker trong giới hạn pool và concurrency; phát lại **các data interval thiếu** theo thứ tự và đúng retry policy.
7. Đo backlog, orphaned tasks, duplicate writes, freshness, downstream impact và thời gian xử lý bù.
8. Chỉ mở lại consumer khi dữ liệu và job state được xác minh, đồng thời không còn các nhánh chạy song song không được kiểm soát.

Với hệ điều phối khác (Dagster, Prefect, Argo...), các thực thể state khác nhau nhưng nguyên tắc tương tự: code release, metadata/event store, quyền, hàng đợi và side effect cần được phục hồi/đối chiếu **theo ngữ nghĩa riêng của sản phẩm**.

```mermaid
flowchart TD
    A["Khôi phục metadata orchestration"] --> B["Tạm dừng scheduler/consumer"]
    B --> C["Đối chiếu data sink + commit marker"]
    C --> D{"Trạng thái thực tế của task?"}
    D --> E["Đã commit: xác nhận, không ghi lại"]
    D --> F["Chưa commit: rerun có kiểm soát"]
    D --> G["Chưa rõ: cô lập và điều tra"]
    E --> H["Khai báo lại trạng thái chính xác"]
    F --> H
    G --> H
    H --> I["Resume + kiểm chứng dữ liệu"]
```

## 7. Phục hồi CDC, checkpoint và streaming state

Batch thường có ranh giới file/partition rõ hơn; streaming có trạng thái và offset liên tục nên dễ gặp sai lệch giữa **input đã tiêu thụ** và **output đã commit**.

### 7.1. Ba đối tượng phải khớp nhau

1. **Nguồn sự kiện:** Kafka topic/partition offsets, CDC log position/LSN, thời gian giữ log và cách tái đọc.
2. **State xử lý:** Spark checkpoint, state store, watermark, schema state/serializer và cấu hình job.
3. **Sink:** snapshot/version đã ghi, transaction log, key/merge semantics, dedup hoặc transactional identifier.

| Tình huống | Hệ quả | Cách xử lý có kiểm soát |
| --- | --- | --- |
| Checkpoint chỉ tới offset 900; sink đã ghi tới 950 | Replay 901–950 có thể ghi trùng | Kiểm tra cơ chế idempotent/transactional sink trước khi replay |
| Checkpoint tới 950; sink chỉ có dữ liệu tới 900 | Tiếp tục từ 951 có nguy cơ mất 901–950 | Khôi phục checkpoint/sink về consistent cut hoặc replay có chứng cứ |
| Checkpoint hỏng, log nguồn vẫn còn | Có thể rebuild state từ log nếu logic hỗ trợ | Khởi tạo checkpoint mới có kế hoạch, replay theo offset xác định |
| Log nguồn đã hết retention | Không thể giả định replay toàn bộ | Dùng snapshot nguồn/batch restore hoặc công nhận mất dữ liệu theo RPO |
| Bản code mới đổi state schema | Checkpoint cũ có thể không tương thích | Chọn release tương thích hoặc migration/rebuild đã thử |
| CDC có delete/update | Replay sai thứ tự làm hồi sinh bản ghi | Giữ ordering, LSN/tombstone, upsert/merge idempotent |

**Cảnh báo quan trọng:** câu “exactly once” thường chỉ đúng trong phạm vi nguồn–engine–sink và điều kiện giao dịch cụ thể. Không coi Spark checkpoint tự đảm bảo mọi JDBC/API write bên ngoài đều exactly-once. Cần biết sink có commit atomic theo batch, transaction ID hay khóa nghiệp vụ hay không.

### 7.2. Diễn tập streaming an toàn

- Tạo **consumer group**, checkpoint path và sink riêng cho drill; không dùng checkpoint production.
- Chụp offset đầu/cuối trên từng partition và version schema/connector; nếu replay, bảo đảm event vẫn nằm trong retention.
- Khôi phục state từ recovery set hoặc rebuild theo input log và chính sách late events.
- Chạy thử kill/restart driver; kiểm chứng offset tiến triển, watermark và sink không mất/trùng dữ liệu.
- Dùng data contract, số bản ghi/khóa và metric nghiệp vụ để so trước/sau; không chỉ so tổng số event nhận.
- Không tạo side effect thật (gửi email, tính phí, gọi API đối tác) trong drill; dùng mock hoặc namespace riêng.
- Trước failover production, có phương án fencing để không có hai writer cùng ghi đích nếu hệ thống không hỗ trợ multi-writer an toàn.

Nếu một stream dùng checkpoint cũ không mở được vì đổi phiên bản, việc **xóa checkpoint rồi khởi chạy lại** không phải giải pháp an toàn mặc định. Phải xác định điểm đọc lại, khả năng dựng lại state, mức mất dữ liệu, idempotency và ảnh hưởng downstream.

## 8. Kịch bản diễn tập và runbook từ đầu đến cuối

### 8.1. Phạm vi và điều kiện an toàn

Trước buổi drill, ghi:

| Trường kế hoạch | Nội dung bắt buộc |
| --- | --- |
| `drill_id` và owner | Ai điều phối, ai phụ trách data, metadata, runtime và consumer |
| Mục tiêu | Asset nào, giả lập lỗi nào, RPO/RTO và chất lượng dữ liệu cần đạt |
| Phương án cô lập | Account/project, network, namespace, catalog, bucket và checkpoint riêng |
| Recovery set | Backup IDs, checksum, key references, snapshot/offset, version code |
| Entry criteria | Quyền cần thiết, backup đã kiểm tra, cửa sổ lịch chạy, rollback plan |
| Stop conditions | Nguy cơ ghi production, lộ dữ liệu, sai phạm vi hoặc thiếu quyền |
| Bằng chứng | Run logs, timestamp, diff theo khóa, data tests, lineage và approvals |
| Communications | Người trực, data owner, business owner, kênh escalation |

**Safety rails:** drill trên bản sao có kiểm soát, tốt nhất dữ liệu synthetic/đã che dữ liệu; khi buộc dùng dữ liệu thật, áp dụng phân quyền, mã hóa, audit và retention như production. Không thử xóa/cắt nguồn production, không chuyển DNS thực, không tạo external side effect trừ khi có bài diễn tập riêng được phê duyệt rõ.

### 8.2. Chuỗi thao tác chuẩn

```mermaid
flowchart LR
    P["Prepare: chọn recovery set"] --> S["Simulate failure cô lập"]
    S --> D["Restore data + transaction log"]
    D --> M["Restore catalog + policy"]
    M --> O["Restore orchestrator + runtime"]
    O --> C["Align CDC/checkpoint/sink"]
    C --> B["Replay/backfill đúng phạm vi"]
    B --> V["Validate data + consumer"]
    V --> G{"RPO/RTO + chất lượng đạt?"}
    G -- "Không" --> R["Giữ drill cô lập; điều tra"]
    G -- "Có" --> F["Report + đóng drill + cải tiến"]
```

**Giai đoạn A — Prepare:** đóng băng phạm vi bài thử, ghi thời điểm bắt đầu, định nghĩa baseline, backup manifest, phiên bản pipeline và tiêu chí đạt. Xác minh khả năng đọc backup và quyền giải mã trước khi kích hoạt mô phỏng lỗi.

**Giai đoạn B — Simulate:** tạo môi trường đích trống hoặc bản dựng có tình trạng lỗi giả lập. Chặn kết nối ghi tới production ở mức IAM/network, không chỉ bằng biến cấu hình.

**Giai đoạn C — Restore data/metadata:** đưa về snapshot nhất quán trong namespace thử; đọc file, kiểm tra transaction log/manifest/catalog pointer, schema, owner và RBAC. Không công bố trực tiếp cho consumer.

**Giai đoạn D — Restore orchestration/state:** phục hồi DAG code, metadata DB, scheduler một cách có kiểm soát; dựng offset/checkpoint hoặc kế hoạch replay phù hợp với sink; kiểm tra job đã commit mà metadata chưa ghi nhận.

**Giai đoạn E — Replay/backfill:** chỉ chạy các khoảng thực sự thiếu, theo thứ tự nếu cần; dùng idempotency key/merge và kiểm tra CDC delete. Hạn chế concurrency để tránh quá tải các dịch vụ khôi phục.

**Giai đoạn F — Verify:** chạy đối soát dữ liệu theo khóa, số lượng, checksum/aggregate có ý nghĩa, schema, freshness, quyền và consumer. Đo RPO/RTO từ timeline đã ghi.

**Giai đoạn G — Decide:** chốt `PASS`, `PARTIAL` hoặc `FAIL` cho đúng phạm vi, ghi lỗi còn tồn, owner, deadline khắc phục và thay đổi runbook. Thu dọn môi trường drill theo retention và chính sách riêng tư; bảo toàn bằng chứng kiểm toán cần giữ.

### 8.3. Giới hạn rollback và cắt chuyển thật

Trong một DR failover thực, nếu phiên bản đã khôi phục bắt đầu **nhận ghi mới**, quay về primary cũ là một bài toán *failback* có thể có hai nhánh dữ liệu khác nhau. Cần cơ chế fencing, xác định nguồn sự thật, đồng bộ chênh lệch/CDC và kiểm chứng trước khi đổi traffic lại. Không tự động mở hai scheduler hoặc hai streaming writer cùng active chỉ để giảm RTO nếu hệ thống không hỗ trợ mô hình đó.

## 9. Kiểm chứng phục hồi: có dữ liệu, đúng dữ liệu, đúng consumer

**Điều kiện đạt** phải được chứng minh ở nhiều lớp:

| Lớp kiểm chứng | Phép thử | Kết quả kỳ vọng |
| --- | --- | --- |
| Backup integrity | Manifest + checksum, object presence | Không thiếu file/snapshot cần thiết |
| Table format | Đọc metadata/transaction log và snapshot đích | Catalog pointer hợp lệ, query được |
| Schema/contract | Kiểu cột, nullability, khóa, ràng buộc | Phù hợp contract tại recovery point |
| Dữ liệu | Row count, min/max event/commit position, unique key | Khớp baseline hoặc sai khác được giải thích |
| Nghiệp vụ | Tổng doanh thu theo ngày, đơn hàng trạng thái | Đối soát các chỉ tiêu trọng yếu |
| CDC/streaming | Offset theo partition, checkpoint, lag, restart | Không mất/trùng ngoài giới hạn được chấp nhận |
| Orchestration | DAG run, task state và commit markers | Không bỏ lượt chạy hoặc ghi trùng |
| Catalog/governance | Owner, grants, row/column policies, tags | Không mở rộng quyền ngoài policy |
| Consumer | dbt mart, dashboard, API, feature store | Đọc phiên bản restored/verified, không trỏ dữ liệu cũ |
| Security | Secret/KMS/IAM/audit | Khóa đọc được theo quyền, không làm lộ bí mật |
| Thời gian | Timeline đo RPO/RTO | Trong mục tiêu của asset/consumer |

### 9.1. Ví dụ SQL để đối soát sau restore

Giả sử `expected.orders_keys` chứa tập khóa của một **snapshot nguồn được duyệt** tại recovery point, `recovered.silver_orders` là bảng phục hồi, và `order_id` không null/duy nhất theo contract. Các truy vấn minh họa cần được điều chỉnh theo SQL dialect và partition phù hợp.

```sql
-- 1. Chặn nếu xuất hiện khóa NULL hoặc trùng ở bảng phục hồi.
SELECT order_id, COUNT(*) AS row_count
FROM recovered.silver_orders
GROUP BY order_id
HAVING order_id IS NULL OR COUNT(*) > 1;

-- 2. Tìm khóa kỳ vọng nhưng bị thiếu sau phục hồi.
SELECT e.order_id
FROM expected.orders_keys AS e
WHERE NOT EXISTS (
  SELECT 1
  FROM recovered.silver_orders AS r
  WHERE r.order_id = e.order_id
);

-- 3. Tìm khóa ngoài tập được phép tại recovery point.
SELECT r.order_id
FROM recovered.silver_orders AS r
WHERE NOT EXISTS (
  SELECT 1
  FROM expected.orders_keys AS e
  WHERE e.order_id = r.order_id
);
```

Để đối soát giá trị nghiệp vụ, cần so `amount_vnd`, `status`, `completed_at` theo cùng grain và timezone; không đủ chỉ khớp số dòng. Nếu một phần dữ liệu đã được replay có chủ đích tới mốc mới hơn backup, expected set cũng phải cùng mốc đó. Truy vấn kiểm chứng nên chạy với quyền đọc, lưu kết quả tổng hợp và tham chiếu đến bằng chứng theo chính sách, **không đưa PII vào alert/log phổ biến**.

### 9.2. Trạng thái sau diễn tập

- **PASS:** recovery set hợp lệ, đầy đủ kiểm thử bắt buộc, RPO/RTO và khả năng phục vụ consumer đạt.
- **PARTIAL:** chỉ một số asset đạt; ví dụ bronze đã phục hồi nhưng mart/feature store chưa hoàn tất.
- **FAIL:** không phục hồi được, vượt mục tiêu bắt buộc hoặc có vi phạm tính đúng đắn/an toàn nghiêm trọng.
- **INCONCLUSIVE:** thiếu baseline, nguồn chứng cứ hoặc công cụ đo; không thể kết luận đã đạt.

Không chuyển `PARTIAL` thành `PASS` chỉ vì đã “khởi động lại Airflow”, và không dùng kết quả DR drill trong môi trường thử để khẳng định production đã thật sự failover thành công nếu chưa diễn tập đúng phạm vi tương ứng.

## 10. Theo dõi năng lực phục hồi và cải tiến liên tục

Một hệ thống có backup nhưng chưa được diễn tập lâu ngày có thể tích lũy thay đổi không tương thích: nâng cấp Spark, đổi catalog, di chuyển secrets backend hoặc thêm consumer mà runbook chưa cập nhật.

| Metric vận hành | Ý nghĩa |
| --- | --- |
| `backup_success_rate` | Tỷ lệ backup đủ điều kiện, không chỉ job status |
| `backup_restore_test_age_days` | Số ngày từ lần kiểm chứng restore cuối |
| `restore_rpo_minutes` | RPO quan sát thực tế so với mục tiêu |
| `restore_rto_minutes` | RTO quan sát từ incident đến consumer verified |
| `catalog_restore_coverage_ratio` | Tỷ lệ table/schema/policy cần thiết đã phục hồi |
| `orchestration_reconciliation_pending` | DAG runs/task instances chưa đối chiếu sink |
| `stream_replay_gap_events` | Số sự kiện chưa khôi phục được trên phạm vi đo |
| `duplicate_write_incidents` | Số sự cố ghi trùng do retry/replay |
| `critical_consumer_recovery_ratio` | Tỷ lệ consumer quan trọng đã nhận bản dữ liệu verified |
| `drill_action_items_overdue` | Hạng mục còn tồn sau DR drill |

Cần quy định chu kỳ diễn tập dựa vào criticality và thay đổi kiến trúc. Một đợt nâng cấp version table format, chuyển orchestrator metadata DB, đổi cloud region hay sửa cơ chế checkpoint là lý do để thực hiện lại những bài thử liên quan, không chờ tới lịch diễn tập toàn bộ hàng năm.

**Báo cáo drill** nên chứa: `drill_id`; owner và scope; sự cố mô phỏng; backup/recovery set; timeline từng bước; RPO/RTO; bảng pass/fail theo asset; kết quả quality/contract/ACL; consumer đã verified; các tác vụ thủ công; điểm không tự động hóa được; và hành động khắc phục có hạn hoàn thành. Không đính kèm plaintext secrets hoặc dữ liệu khách hàng.

## 11. Bài tập tình huống: khôi phục pipeline đơn hàng sau sự cố

Một hệ thống đơn hàng có luồng:

```text
Orders DB --CDC--> Kafka --> Spark ingestion --> bronze.order_events
                                         |
                                         +--> silver.orders
                                                   |
                                                dbt mart
                                                   |
                                             Dashboard Finance
Airflow điều phối backfill và dbt.
Catalog lưu table registration/snapshot pointers và quyền.
```

Lúc **14:00 UTC** hệ thống lakehouse bị sự cố; nhóm cần khôi phục vùng DR cô lập theo recovery plan. Giả định cho bài tập:

| Thông tin | Giá trị giả định |
| --- | --- |
| Thời điểm sự cố | 14:00 UTC |
| RPO đã duyệt | Tối đa 15 phút ở log sự kiện nguồn đã commit |
| RTO đã duyệt | Tối đa 90 phút cho Dashboard Finance đã được kiểm chứng |
| Bản backup data/table | Snapshot nhất quán tới 13:40 |
| Bản export catalog | Chụp lúc 13:45, phải kiểm chứng pointer tương thích data snapshot |
| Airflow metadata DB backup | Chụp lúc 13:50 |
| Kafka/CDC log | Còn đầy đủ để replay từ 13:40 tới 13:55 và hơn thế nữa |
| Khả năng ghi sink | Hỗ trợ merge/upsert idempotent theo `order_id` và version nghiệp vụ |
| Thời điểm phục hồi dự kiến | 15:10 UTC, nếu toàn bộ consumer được xác minh |
| Nguồn code | DAG, Spark job và dbt project có release/commit đã phê duyệt |

Dữ liệu giả định bổ sung: Airflow metadata backup lúc 13:50 ghi `load_silver(batch-418)=SUCCESS`; nhưng snapshot data lúc 13:40 **chưa có** batch-418. Trong phần log CDC được lưu có các sự kiện update/delete phải giữ đúng thứ tự; Spark state cần được phục hồi hoặc tái dựng từ dữ liệu nguồn.

**Yêu cầu người học:**

1. Tính khoảng cách từ thời điểm sự cố tới snapshot data 13:40. Chỉ khôi phục snapshot đó có đạt RPO 15 phút không?
2. Nếu replay và **đối soát thành công toàn bộ commit nguồn đến 13:55**, RPO thực tế là bao nhiêu? Nếu Dashboard Finance trở lại với dữ liệu verified lúc 15:10, RTO thực tế là bao nhiêu? Đạt cả hai mục tiêu không?
3. Vì sao export catalog 13:45 không được phép mặc định trỏ tới mọi table metadata mới nhất khi data chỉ tới 13:40? Cần những kiểm tra gì trước khi cho truy vấn?
4. Vì sao task `load_silver(batch-418)=SUCCESS` trong Airflow backup không có nghĩa batch-418 đã có ở restored silver? Nêu cách đối chiếu và khôi phục đúng interval.
5. Lập danh sách ít nhất **sáu thành phần** phải xét ngoài file dữ liệu (ví dụ catalog, permissions, transaction logs, DAG state, checkpoint, CDC offset, KMS, consumer).
6. Giả sử checkpoint ghi nhận offset mới hơn sink, điều gì có thể xảy ra nếu resume ngay từ checkpoint? Đề xuất cách xử lý có kiểm chứng.
7. Đưa ra ít nhất năm phép kiểm chứng và ba điều kiện dừng để diễn tập **không** ảnh hưởng production hoặc làm sai dữ liệu.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Snapshot 13:40 cách 14:00 **20 phút** nên nếu chỉ phục hồi tới đó, RPO mục tiêu 15 phút **không đạt**.
- Replay được kiểm chứng tới 13:55 còn cách sự cố **5 phút**: RPO thực tế 5 phút, **đạt**. Dashboard Finance confirmed verified 15:10 cách 14:00 **70 phút**: RTO 70 phút, **đạt**. Chỉ tuyên bố kết quả này khi các commit trong cửa sổ đã được đối soát, consumer đã refresh đúng và không có khoảng trống chưa biết.
- Catalog 13:45 có thể trỏ snapshot/file sinh sau 13:40 mà chưa được phục hồi. Cần đối chiếu table pointer, log/manifest, location, schema, ACL, khả năng đọc và backup integrity; nếu không phù hợp phải chọn metadata tương thích hoặc replay/restore đầy đủ rồi mới công bố.
- Metadata Airflow phản ánh trạng thái task tại thời điểm sao lưu, nhưng data snapshot cũ hơn không chứa output của task. Tạm dừng scheduler, đối chiếu batch/commit marker với sink, chọn rerun/backfill đúng interval bằng merge/upsert idempotent, xác minh dữ liệu rồi cập nhật trạng thái điều phối có căn cứ.
- Ngoài file dữ liệu: transaction log, catalog/metastore, snapshot pointer, DAG code và metadata DB, task runs, IAM/KMS/secret backend, Kafka offsets, Spark checkpoints/state, schema registry, dbt mart, dashboard refresh, audit/retention.
- Checkpoint mới hơn sink có thể khiến bỏ qua các event chưa ghi; cần chọn consistent cut hoặc replay từ mốc đúng sau khi xác nhận sink idempotent, offset retention và thứ tự CDC, rồi kiểm tra không mất/trùng dữ liệu.
- Kiểm tra schema/data contract, file/manifest integrity, unique key/missing keys, aggregate doanh thu theo ngày, CDC deletes, job states, feature/dashboard freshness, quyền và RPO/RTO. Dừng nếu quyền có thể ghi production, thiếu khóa/backup hợp lệ, phát hiện snapshot pointer không tồn tại, không chứng minh được offset/sink consistency, hoặc không thể bảo vệ dữ liệu nhạy cảm.

</details>

## 12. Checklist trước khi kết luận DR drill thành công

- [ ] Đã xác định rõ kịch bản, phạm vi asset, owner, RPO/RTO và consumer trọng yếu.
- [ ] Có inventory backup data, transaction log, catalog, orchestration state, checkpoint, runtime và quyền giải mã.
- [ ] Recovery set có bằng chứng nhất quán giữa source position, table snapshot, metadata và state điều phối.
- [ ] Restore vào môi trường cô lập với quyền tối thiểu; không có đường ghi/side effect tới production.
- [ ] Metadata catalog trỏ đúng file/snapshot, schema và table format mà runtime được phê duyệt hỗ trợ.
- [ ] KMS/IAM/secret references, row/column policies và lineage cần thiết đã được kiểm tra.
- [ ] Airflow/DAG state được đối chiếu với commit dữ liệu thực, không “mark success” hàng loạt theo backup.
- [ ] Checkpoint, offset, state store và sink commit của streaming được căn chỉnh; có cơ chế replay idempotent.
- [ ] Data tests bao gồm missing/duplicate keys, null/contract, aggregate nghiệp vụ và sự kiện CDC update/delete.
- [ ] dbt mart, dashboard/API và consumer trọng yếu đã refresh, đọc đúng dataset version và đạt SLA.
- [ ] RPO/RTO được **đo từ timeline thực**, không suy đoán từ lịch chạy backup.
- [ ] Các tình huống không khôi phục được và hành động cần cải tiến đã được ghi với owner, deadline và trạng thái.
- [ ] Bằng chứng được bảo vệ, môi trường drill được thu dọn theo retention, không lộ dữ liệu/secret.
- [ ] Chỉ ghi `PASS` cho đúng phạm vi đã kiểm chứng; phần còn thiếu ghi `PARTIAL`/`FAIL`/`INCONCLUSIVE` minh bạch.

**Ghi nhớ:** độ tin cậy khôi phục không nằm ở việc “có bản sao lưu”, mà ở khả năng **khôi phục một trạng thái nhất quán của dữ liệu, metadata và bộ điều phối**, tiếp tục xử lý không mất/trùng dữ liệu, và xác nhận consumer thực sự nhận kết quả đúng trong RPO/RTO đã cam kết.
