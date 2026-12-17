# Đánh giá ảnh hưởng của snapshot, backup và dữ liệu phái sinh

## 1. Bối cảnh và mục tiêu học tập

Trong **DATA_ENGINEERING**, dữ liệu có thể đi qua hệ thống nguồn, luồng thu thập batch/streaming, tầng bronze, silver, gold, data warehouse hoặc lakehouse, rồi tới dashboard, API, feature store và các bản xuất cho đối tác. Công cụ như Spark, dbt, orchestrator và hệ DataOps giúp vận hành các bước này, nhưng đồng thời tạo thêm **bản lịch sử, checkpoint, snapshot, backup và tài sản dữ liệu phái sinh**.

Khi cần sửa/xóa dữ liệu cá nhân, hết hạn lưu giữ, điều chỉnh chính sách truy cập hoặc khôi phục sau sự cố, một thay đổi trên bảng đang hoạt động thường **không đủ**. Dữ liệu cũ có thể vẫn tồn tại trong snapshot của bảng, phiên bản object storage, bản sao dự phòng, file xuất, cache hoặc bảng tổng hợp được tạo từ dữ liệu trước khi thay đổi.

Sau bài này, bạn có thể:

1. Phân biệt bản dữ liệu hiện hành, **snapshot**, **backup**, **replica**, **archive** và **dữ liệu phái sinh** theo cách chúng được tạo và sử dụng.
2. Lập **bản đồ phạm vi ảnh hưởng (impact assessment)** khi có yêu cầu xóa, sửa, rút ngắn retention hoặc khôi phục dữ liệu.
3. Dùng **metadata, catalog, lineage và audit** để tìm dữ liệu ở nhiều lớp, kể cả bản chưa được truy vấn trực tiếp.
4. Thiết kế xử lý an toàn cho **time travel, object versioning, backup bất biến, CDC, streaming replay và derived dataset**.
5. Xây quy trình **kiểm chứng sau xóa và sau restore**, phân biệt hoàn tất xử lý trên hệ thống hoạt động với việc bản lưu trữ hết hạn vật lý.

**Nguyên tắc xuyên suốt:** thay đổi dữ liệu ở nơi phục vụ trực tiếp không chứng minh rằng mọi bản sao và dữ liệu phái sinh đã được xử lý. Ngược lại, xóa mọi bản sao ngay lập tức có thể vi phạm nghĩa vụ lưu giữ, làm mất khả năng khôi phục hoặc phá vỡ dữ liệu phục vụ vận hành. Cần đánh giá **mục đích, thời hạn, khả năng truy cập và nghĩa vụ bảo vệ** của từng loại bản sao trước khi hành động.

> Các tình huống và thời hạn trong bài đều là **giả định để thực hành**, không phải thời hạn bắt buộc theo một luật hoặc nền tảng cụ thể. Việc xóa/lưu giữ dữ liệu thực tế phải tuân theo chính sách của tổ chức, nghĩa vụ pháp lý, hợp đồng và hướng dẫn của người phụ trách quyền riêng tư.

## 2. Phân biệt các bản thể của dữ liệu

Một dataset logic có thể có nhiều phiên bản vật lý và nhiều sản phẩm được dẫn xuất. Mỗi loại có cách bảo vệ, xóa và khôi phục khác nhau.

| Loại | Bản chất | Ví dụ | Điều dễ bị bỏ sót |
|---|---|---|---|
| **Current/active data** | Trạng thái được bảng/API phục vụ ở thời điểm hiện tại | **prod.silver.orders** | Xóa dòng tại đây chỉ xử lý đường đọc hiện hành |
| **Snapshot / time-travel version** | Trạng thái bảng ở một thời điểm, thường tham chiếu tới các data file cũ | Snapshot Iceberg, version của Delta | Snapshot cũ có thể còn truy vấn được sau UPDATE/DELETE |
| **Backup / PITR** | Dữ liệu và metadata để khôi phục sau sự cố | Backup hằng ngày, backup tăng dần, log phục hồi | Restore có thể đưa giá trị đã xóa trở lại |
| **Replica** | Bản sao đồng bộ hoặc bất đồng bộ dùng để phục vụ hay dự phòng | Bảng/cluster ở vùng khác | Replication lag, replica offline, quyền riêng trên vùng đích |
| **Archive** | Dữ liệu chuyển sang lưu trữ lâu dài, có thể đọc chậm hơn | Object storage lớp archive | Ít truy cập không có nghĩa được phép xóa |
| **CDC / event log** | Dòng thay đổi hoặc sự kiện để tái tạo trạng thái | Kafka topic, change feed | Replay lịch sử có thể ghi lại bản ghi đã xóa |
| **Derived dataset** | Dữ liệu tạo bằng biến đổi, join, tổng hợp hoặc đặc trưng hóa | dbt gold, Spark aggregates, ML features | Có thể còn giá trị nhận dạng hoặc lan truyền lỗi nguồn |
| **Export / cache / materialized view** | Dữ liệu được sao chép hoặc lưu để tăng tốc/trao đổi | CSV đối tác, BI cache, Redis cache | Không xuất hiện trong catalog của kho chính |
| **Checkpoint / state store** | Trạng thái xử lý phục vụ streaming và phục hồi job | Spark Structured Streaming checkpoint | Có thể chứa key, state hoặc dữ liệu đầu vào chưa được dọn |

### 2.1. Snapshot không đồng nghĩa với backup

Với nhiều định dạng bảng lakehouse, **snapshot/time travel** là lịch sử metadata và các file dữ liệu được tham chiếu để đọc lại trạng thái cũ. Snapshot thường chia sẻ file với các phiên bản khác. Nó hữu ích khi rollback bảng hoặc kiểm tra dữ liệu quá khứ, nhưng không nhất thiết tách biệt trước hỏng hóc toàn bộ bucket, xóa tài khoản hoặc sự cố vùng.

**Backup** được thiết kế để phục hồi theo mục tiêu khôi phục và cần xác định vị trí độc lập, retention, kiểm tra khả năng restore, quyền truy cập và phạm vi bảo vệ. Một backup có thể là full, incremental, snapshot cấp hệ lưu trữ, export hoặc tổ hợp dữ liệu với transaction log. Không nên kết luận “đã có time travel nên không cần backup”.

### 2.2. Dữ liệu phái sinh không tự động vô hại

Một bảng **gold** không còn cột **customer_id** có thể vẫn tiết lộ thông tin về cá nhân nếu nhóm tổng hợp quá nhỏ, khóa kết hợp cho phép tái nhận dạng, hoặc có bản join khác nối được về nguồn. Dữ liệu giả danh (**pseudonymized**) vẫn có thể là dữ liệu cá nhân nếu có khả năng liên kết lại bằng key hoặc thông tin bổ trợ.

Ngược lại, một tổng hợp thực sự không còn khả năng xác định cá nhân trong bối cảnh áp dụng có thể cần cách xử lý khác với bản sao chứa định danh trực tiếp. **Không tự phân loại toàn bộ kết quả aggregate là ẩn danh**; phải đánh giá mức chi tiết, khả năng liên kết, các nhóm rất nhỏ và tác động của việc loại trừ một bản ghi tới kết quả đã xuất bản.

## 3. Vì sao một lệnh DELETE chưa hoàn thành vòng đời?

Giả sử bảng **prod.silver.orders** chứa đơn hàng với **customer_key = cust_demo_1049**. Job Spark chạy lệnh:

~~~sql
DELETE FROM prod.silver.orders
WHERE customer_key = 'cust_demo_1049';
~~~

Trong engine hỗ trợ DELETE, câu lệnh này có thể khiến dòng **không còn nhìn thấy ở snapshot hiện hành**. Tuy nhiên:

- File dữ liệu cũ vẫn được **snapshot trước đó** tham chiếu hoặc còn trong vùng lưu trữ chưa dọn.
- Backup được tạo **trước khi xóa** vẫn có dòng cũ, đôi khi dưới dạng bản sao tăng dần và log phục hồi.
- Bảng **bronze** và topic CDC nguồn có thể vẫn chứa sự kiện ban đầu.
- Bảng dbt **gold**, feature store, extract hoặc cache đã tạo trước khi xóa vẫn chứa các giá trị phái sinh.
- Một job **backfill/replay** từ dữ liệu cũ có thể đưa thông tin đã xóa trở lại silver/gold.
- Replication hoặc vùng phục hồi sự cố có thể chưa nhận thay đổi.

Vì vậy phải phân biệt:

1. **Không còn phục vụ trong đường đọc hiện hành (logical inaccessibility)**.
2. **Đã xử lý các bản phái sinh cần thiết** và ngăn tái tạo trái quy tắc.
3. **Bản lịch sử/backup đã được cách ly, kiểm soát và xử lý theo lịch phù hợp**.
4. **Bản vật lý và khóa mã hóa liên quan đã hết khả năng khôi phục theo phương pháp được phê duyệt**, nếu chính sách yêu cầu.

Không thể suy ra bước 4 chỉ từ kết quả bước 1. Mỗi nền tảng có cơ chế transaction, snapshot expiration, garbage collection và khả năng giữ file riêng.

## 4. Bản đồ lan truyền dữ liệu trong kiến trúc lakehouse

**Bối cảnh giả định:** dữ liệu khách hàng đi qua ingest, Spark và dbt rồi phục vụ BI và mô hình dự báo. Cùng lúc có backup, snapshot, replica và stream replay.

~~~mermaid
flowchart TD
    S["Hệ thống giao dịch / CDC"] --> K["Topic events.orders"]
    K --> B["Bronze: orders_raw"]
    B --> T["Spark transform"]
    T --> V["Silver: orders"]
    V --> D["dbt models"]
    D --> G["Gold: sales_daily"]
    D --> F["Feature store"]
    G --> BI["Dashboard / BI cache"]
    G --> EX["CSV / API export"]
    B -.-> BS["Snapshot / version cũ"]
    V -.-> VS["Snapshot / time travel"]
    V -.-> BK["Backup / PITR / archive"]
    BK -.-> DR["Vùng khôi phục"]
    K -.-> RE["Event retention / replay"]
    RE -.-> B
~~~

Các **mũi tên liền** là xử lý/tiêu thụ dữ liệu; **mũi tên nét đứt** diễn tả nơi giữ lịch sử hoặc đường có thể phục hồi. Sơ đồ này là khung suy nghĩ, không thay thế inventory thực tế của môi trường.

Một yêu cầu như “loại bỏ dữ liệu cá nhân của một chủ thể khỏi hoạt động xử lý thường ngày” cần theo **cả hai hướng**:

- **Từ nguồn sang downstream:** xác định bảng, view, export, dashboard, feature và cache chịu ảnh hưởng.
- **Từ asset ngược tới lịch sử:** xác định snapshot, object version, backup, replica, archive, CDC và checkpoint có thể vẫn chứa giá trị cũ.

**Lineage** thường mô tả “dataset nào phụ thuộc dataset nào”, nhưng không tự quản lý mọi **đời snapshot** và mọi bản backup. Phải bổ sung **inventory bản sao và thời hạn lưu giữ**.

## 5. Các chiều cần đánh giá khi có thay đổi

| Chiều đánh giá | Câu hỏi cần trả lời | Bằng chứng |
|---|---|---|
| **Phạm vi nhận dạng** | Dữ liệu cần xử lý liên quan cá nhân/đơn hàng/khóa nào? Có khóa gián tiếp không? | ID mapping, schema, glossary, phân loại PII |
| **Vị trí** | Có ở bảng, file, topic, snapshot, replica, backup, cache nào? | Catalog, metastore, storage inventory, backup registry |
| **Đường tiêu thụ** | Ai có thể đọc bản hiện hành hoặc bản lịch sử? | Access policy, query audit, lineage, consumer registry |
| **Nguồn gốc & biến đổi** | Dataset nào được tạo từ dữ liệu này? Có thể tái tạo không? | Spark job inputs/outputs, dbt manifest, DAG, OpenLineage nếu có |
| **Thời gian** | Có từ bao giờ, lưu đến khi nào, snapshot cuối cùng tham chiếu tới file cũ khi nào? | Snapshot history, retention policy, backup catalog |
| **Mục đích và nghĩa vụ** | Được phép lưu cho mục đích gì? Có retention/hold hay hợp đồng nào? | Data policy, legal hold record, bản ghi phê duyệt |
| **Kỹ thuật xử lý** | Xóa, sửa, hạn chế truy cập, mã hóa, tái tính toán hay chờ hết hạn? | Runbook, lệnh hỗ trợ của engine, restore plan |
| **Khả năng tái xuất hiện** | Restore/replay/backfill có đưa dữ liệu cũ trở lại không? | Test khôi phục, deletion ledger, replay policy |
| **Kiểm chứng** | Chứng minh điều gì đã hoàn tất và điều gì còn chờ? | Query/test, file cleanup result, audit, chứng cứ phê duyệt |

Đối với yêu cầu quyền riêng tư, cần biết **căn cứ và phạm vi xử lý**: xóa, sửa sai, giới hạn sử dụng, hết hạn lưu giữ hoặc đáp ứng tranh chấp/hợp đồng có thể dẫn đến những hành động khác nhau. Một asset có thể phải ngừng phục vụ ở hệ hoạt động trong khi bản backup còn được cách ly cho tới khi hết hạn lưu giữ đã được phê duyệt.

## 6. Thiết kế inventory cho snapshot, backup và dữ liệu phái sinh

### 6.1. Nhóm thực thể metadata

Để đánh giá tác động, không nên chỉ có danh sách bảng. Có thể dùng các thực thể:

| Thực thể | Trường quan trọng | Mục đích |
|---|---|---|
| **data_asset** | asset_id, qualified_name, platform, environment, owner, classification, status | Định danh tài sản hiện hành |
| **asset_lineage** | upstream_id, downstream_id, job_id, transform_type, observed_at | Theo dõi lan truyền dữ liệu |
| **snapshot_record** | snapshot_id, asset_id, created_at, expires_at_policy, physical_cleanup_state, referenced_objects | Theo dõi lịch sử bảng và file còn tham chiếu |
| **backup_record** | backup_id, source_assets, region, backup_type, created_at, retention_end, restore_status, immutable_until | Xác định bản phục hồi, khả năng giữ hoặc xóa |
| **replica_record** | replica_id, source_id, destination, sync_watermark, state, access_policy | Theo dõi bản sao và độ trễ cập nhật |
| **derived_asset** | asset_id, source_ids, transform_version, consumer_ids, retention, materialization | Đánh giá dữ liệu phái sinh |
| **privacy_action** | request_id, subject_ref_hash, scope, decision, approved_by, requested_at, status | Theo dõi yêu cầu và quyết định |
| **privacy_action_target** | request_id, asset_or_copy_id, required_action, result, verified_at, evidence_ref | Chứng cứ xử lý theo đối tượng |
| **deletion_guard** | subject_key_token, effective_at, scope, policy_version, expire_if_allowed | Ngăn backfill/restore đưa dữ liệu trở lại |

**subject_ref_hash** chỉ là ví dụ giảm lộ dữ liệu trong log; hash không có salt/key phù hợp vẫn có thể cho phép đoán hoặc liên kết. Registry xử lý quyền riêng tư có thể chính nó chứa dữ liệu nhạy cảm, nên cần định nghĩa quyền truy cập và retention riêng.

### 6.2. Bản ghi inventory minh họa

Đây là **schema YAML tùy chỉnh**, không phải định dạng chuẩn của Iceberg, Delta, dbt hay công cụ backup:

~~~yaml
asset_id: silver-orders-prod
platform: lakehouse
qualified_name: prod.silver.orders
classification: restricted
owner: team-data-commerce
retention:
  active_days: 180
copies:
  - copy_id: silver-orders-snapshots
    kind: table_snapshot
    engine: iceberg
    retention_days: 7
    cleanup_job: spark-snapshot-maintenance
    logical_access: restricted
  - copy_id: silver-orders-backup
    kind: incremental_backup
    retention_days: 30
    restore_environment: isolated-recovery
    immutable_during_retention: true
  - copy_id: silver-orders-dr-replica
    kind: async_replica
    location: secondary-region
    sync_watermark_monitoring: true
derived_assets:
  - prod.gold.fct_sales_daily
  - prod.features.customer_order_stats
  - exports.partner_orders_snapshot
privacy_controls:
  deletion_guard_enabled: true
  restoration_revalidation_required: true
~~~

Metadata như **retention_days** phải có chủ sở hữu, ngày hiệu lực, căn cứ chính sách và bằng chứng job cleanup chạy thực tế. **Khai báo 7 ngày trong catalog không tự làm file hết hạn hoặc bị xóa**.

### 6.3. Bảng tác động cần có cho mỗi yêu cầu

| Đối tượng | Có thể giữ giá trị cũ? | Hướng xử lý mẫu | Cách xác minh |
|---|---|---|---|
| Silver hiện hành | Có | Xóa/sửa đúng subject theo engine; cập nhật downstream | Truy vấn/current snapshot, kiểm tra khóa và số dòng |
| Snapshot silver | Có | Đánh giá chính sách expire/cleanup; hạn chế truy cập lịch sử | Snapshot list, file reference, cleanup audit |
| Backup 30 ngày | Có | Cách ly, bảo vệ, để hết hạn theo chính sách hoặc xóa nếu được phép/hỗ trợ | Backup registry, retention end, restore drill |
| Replica vùng khác | Có thể | Đồng bộ thay đổi, kiểm tra lag và truy cập | Watermark và kiểm thử truy vấn |
| Kafka/CDC log | Có | Tombstone/redaction/replay guard hoặc quản lý retention tùy nền tảng | Topic retention, thử replay có kiểm soát |
| Gold aggregate | Có thể | Đánh giá khả năng nhận dạng, tính lại nếu cần | Reconciliation, lineage và business definition |
| Feature store | Thường có liên kết chủ thể | Xóa feature online/offline, tính lại window | Query cả hai store, audit pipeline |
| CSV/BI cache | Có | Vô hiệu hóa, thu hồi/đề nghị đối tác xử lý theo thỏa thuận | Access/export registry, xác nhận consumer |

## 7. Snapshot và time travel trong lakehouse

### 7.1. Snapshot giữ lại file cũ như thế nào?

Trong các định dạng bảng có cơ chế snapshot, một DELETE/MERGE thường tạo **trạng thái bảng mới**. Engine có thể sử dụng copy-on-write, merge-on-read, deletion vector/file hoặc cách khác tùy format/cấu hình. Dữ liệu cũ có thể còn tồn tại ở file mà snapshot trước vẫn truy cập được.

Sơ đồ đơn giản:

~~~mermaid
flowchart LR
    S1["Snapshot S1: file A + file B"] --> F1["File A: có dòng cũ"]
    S2["Snapshot S2 sau DELETE"] --> F2["File C: dữ liệu mới"]
    S1 --> F3["File B"]
    S2 --> F3
    S1 -.-> H["Time travel vẫn có thể đọc S1"]
    S2 -.-> N["Current read không thấy dòng đã xóa"]
~~~

**Không thể xóa vật lý file A** khi snapshot còn hợp lệ vẫn tham chiếu tới nó mà không ảnh hưởng khả năng time travel. Quá trình loại bỏ bản lịch sử và garbage collection cần phù hợp thời hạn yêu cầu và chính sách phục hồi.

### 7.2. Iceberg, Delta và object storage

| Cơ chế | Ý nghĩa | Giới hạn cần nhớ |
|---|---|---|
| **Iceberg expire snapshots** | Loại snapshot cũ theo cấu hình và giải phóng file không còn được tham chiếu khi quy trình cleanup tương ứng chạy | Phải xét nhánh/tag giữ snapshot, metadata refs và chính sách retention; file có thể vẫn tồn tại nếu được bản khác tham chiếu |
| **Iceberg remove orphan files** | Dọn file không còn được metadata bảng tham chiếu | Không chạy tùy tiện khi có writer/concurrent job hoặc path dùng chung; cần tuân thủ ngưỡng và hướng dẫn engine |
| **Delta VACUUM** | Loại data file không còn được tham chiếu theo retention và cơ chế được hỗ trợ | Xóa file cũ ảnh hưởng khả năng time travel; cần tránh giảm retention thiếu kiểm soát khi streaming/reader lâu |
| **Object storage versioning** | Một object key có thể giữ nhiều version, kể cả sau delete marker | Xóa key hiện hành chưa chắc xóa version cũ; lifecycle và quyền xóa version là riêng |
| **Storage replication** | Sao chép object sang vùng/đích khác | Quy tắc nhân bản delete/metadata và lag tùy cấu hình, không được giả định mọi bản sao đã bị xóa |

Không sử dụng các câu lệnh bảo trì kiểu **VACUUM với retention bằng 0** chỉ để đạt một chỉ số xóa nhanh. Hành động này có thể làm hỏng reader đang chạy, ảnh hưởng rollback/time travel hoặc vi phạm policy. Mọi rút ngắn retention phải được đánh giá tác động và kiểm thử trong môi trường phù hợp.

### 7.3. Cách xử lý kỹ thuật có kiểm soát

1. Xác định **snapshot hiện hành và lịch sử**, metadata refs (branch/tag nếu có), thời hạn time travel và consumer đang phụ thuộc.
2. Thực hiện thay đổi dữ liệu trên **bảng hiện hành** theo cơ chế transaction được hỗ trợ.
3. Đánh giá snapshot chứa thông tin cũ, retention và các ngoại lệ cần giữ.
4. Lên lịch công việc **snapshot expiration + file cleanup** theo đúng engine và policy; kiểm tra kết quả chạy, không chỉ trạng thái submit job.
5. Kiểm tra **object versions, replica, backup, file export** tách biệt với metadata của bảng.
6. Cập nhật catalog, deletion ledger và bằng chứng đã xử lý.

**Các trạng thái cần phân biệt:** **not_visible_in_current_table**, **historical_access_restricted**, **snapshot_expiration_complete**, **unreferenced_file_cleanup_complete** và **all_in_scope_copies_accounted_for**. Không gộp chúng thành một cờ “deleted=true”.

## 8. Backup, khôi phục và dữ liệu riêng tư

### 8.1. Backup có thể giữ dữ liệu lâu hơn bản chính

Một hệ thống có thể giữ bảng hiện hành 180 ngày nhưng backup 30 ngày sau khi tạo, bản full hằng tuần và incremental hằng ngày. Việc xác định bản backup còn chứa một bản ghi cần xem **chuỗi phụ thuộc full/incremental và thời điểm dữ liệu được ghi**, không chỉ nhìn backup cuối cùng.

**Point-in-time recovery (PITR)** có thể dựa vào snapshot và log giao dịch để khôi phục tới mốc trước khi dữ liệu bị xóa. Điều này hỗ trợ an toàn vận hành nhưng có nguy cơ làm sống lại dữ liệu đã được loại khỏi hệ đang phục vụ.

Đặc biệt với **immutable backup/WORM** hoặc bản đang chịu legal hold, việc xóa một object bên trong backup có thể không thực hiện được hoặc không được phép trong thời gian giữ. Tùy chính sách và yêu cầu, có thể áp dụng cách ly, kiểm soát truy cập nghiêm ngặt, chờ hết hạn theo lịch và đảm bảo mọi restore sẽ tái áp dụng các quyết định xử lý dữ liệu.

### 8.2. Quy trình restore phải biết lịch sử xóa

~~~mermaid
flowchart TD
    R["Yêu cầu restore từ backup cũ"] --> I["Khôi phục vào môi trường cô lập"]
    I --> P["Nạp deletion ledger và policy hiện hành"]
    P --> A["Tái áp dụng delete/correction/masking cần thiết"]
    A --> V["Kiểm tra dữ liệu nhạy cảm, schema và chất lượng"]
    V --> D{"Đạt điều kiện phục vụ?"}
    D -- "Không" --> H["Giữ cô lập, sửa lỗi và kiểm tra lại"]
    D -- "Có" --> G["Cấp quyền, mở đường phục vụ"]
    G --> L["Ghi audit và cập nhật catalog"]
~~~

**Deletion ledger** là bản ghi tối thiểu về những quyết định xử lý đã được phê duyệt; nó phải **được bảo vệ độc lập** và đủ tin cậy sau thảm họa. Không nên lưu duy nhất trong database sẽ bị rollback về trạng thái cũ. Hệ thống có thể dùng token nhận dạng an toàn, phạm vi, thời điểm hiệu lực, trạng thái đã xác minh và policy version; không ghi thừa giá trị PII.

Khi restore:

- Khôi phục **trong vùng cô lập** không cho BI/API sản xuất đọc ngay.
- Tải danh sách yêu cầu xóa/sửa có hiệu lực **sau mốc backup** và các thay đổi policy liên quan.
- Áp dụng lại trên dữ liệu phục hồi và downstream cần thiết; xử lý idempotent để chạy lại không làm sai số liệu.
- Kiểm thử các subject đã xử lý **không quay trở lại** trong những đường phục vụ nằm trong phạm vi.
- Chỉ đưa dữ liệu vào production sau khi kiểm tra chất lượng, quyền truy cập, tính toàn vẹn và được phê duyệt.

**RPO/RTO** trả lời mất dữ liệu tối đa cho phép và thời gian phục hồi mục tiêu; **retention** trả lời giữ bao lâu; **privacy deletion state** trả lời dữ liệu nào không còn được phục vụ hoặc đã đến hạn loại bỏ. Ba nhóm mục tiêu có thể xung đột và phải được giải quyết trong thiết kế, không thay thế cho nhau.

### 8.3. Có thể dùng cryptographic erasure không?

**Cryptographic erasure** dựa vào việc hủy khóa mã hóa để dữ liệu không còn giải mã được có thể phù hợp với một số kiến trúc mã hóa phân vùng hoặc từng nhóm dữ liệu. Tuy nhiên, phải chứng minh **khóa thực sự bị hủy ở mọi nơi** và không còn bản plaintext, backup khóa, khóa dùng chung hoặc bản phái sinh vẫn đọc được. Hủy một khóa chung cho nhiều subject có thể làm mất dữ liệu hợp lệ của người khác. Đây không phải nút “xóa mọi bản sao” áp dụng tự động cho mọi lakehouse.

## 9. Dữ liệu phái sinh: batch, streaming và sản phẩm dữ liệu

### 9.1. Lan truyền qua dbt/Spark

Giả sử bảng **silver.orders** chứa **customer_key, order_date, amount_vnd, status**. Các mô hình downstream:

- **gold.fct_sales_daily**: tổng giá trị đơn hoàn tất theo ngày.
- **gold.customer_ltv**: tổng chi tiêu theo từng **customer_key**.
- **features.customer_order_frequency**: tần suất mua theo khách trong 30 ngày.
- **exports.partner_customer_orders**: file xuất có định danh được cung cấp theo hợp đồng.

Khi một subject cần được loại khỏi một mục đích xử lý:

| Derived asset | Mức liên kết với subject | Hướng đánh giá |
|---|---|---|
| **gold.fct_sales_daily** | Không có ID trực tiếp, nhưng có thể phản ánh đóng góp của subject | Xem định nghĩa chỉ số, kích thước nhóm, yêu cầu điều chỉnh và tái tính toán |
| **gold.customer_ltv** | Trực tiếp theo customer_key | Xóa/sửa dòng và mọi snapshot liên quan theo phạm vi |
| **features.customer_order_frequency** | Trực tiếp theo customer_key và có thể ở online/offline store | Xóa cả online/offline, kiểm tra TTL và pipeline tái tạo |
| **exports.partner_customer_orders** | Bản sao ngoài quyền điều khiển trực tiếp của lakehouse | Dựa theo hợp đồng và quy trình thông báo/xác nhận đối tác |

Không thể dùng một câu SQL **DELETE WHERE customer_key = ...** lên mọi derived asset vì nhiều bảng **không có cột customer_key** hoặc có phép tổng hợp không thể đảo ngược bằng xóa một dòng. Cần chọn **rebuild/recompute** hoặc phương án hiệu chỉnh được nghiệp vụ xác nhận.

### 9.2. Thay đổi upstream có thể làm lệch số liệu

Ví dụ trước khi xóa, **gold.fct_sales_daily** ngày 2026-11-01 ghi tổng 12.000.000 VND; một đơn của subject có giá trị 800.000 VND nằm trong tổng đó. Nếu chính sách yêu cầu loại đóng góp khỏi số liệu đã xuất bản và không có điều chỉnh khác, tổng sau xử lý là:

\[
12.000.000 - 800.000 = 11.200.000\ \text{VND}
\]

Đây là **ví dụ số học**; thực tế phải xét status, hoàn tiền, tỷ giá, timezone, tax, dedup, late arrival và quy tắc ghi nhận đã được phê duyệt. Nếu mô hình gold phản ánh báo cáo lịch sử có nghĩa vụ giữ hoặc kết quả đã được ẩn danh hợp lệ, quyết định có cần tính lại phải dựa trên **phạm vi yêu cầu và chính sách**, không tự động sửa mọi chỉ số quá khứ.

### 9.3. Streaming, CDC và backfill

Một event **CREATE/UPDATE** cũ trên Kafka hoặc dữ liệu bronze có thể được phát lại khi khởi động consumer mới, phục hồi checkpoint hoặc backfill Spark. Nếu chỉ xóa silver, replay có thể nạp lại bản ghi.

Các lớp phòng vệ:

1. **Xử lý từ nguồn** nếu có thể: ghi tombstone/event sửa hợp lệ hoặc cập nhật trạng thái theo thỏa thuận.
2. **Deletion guard tại ingest/transform:** khi tái xử lý, kiểm tra danh sách subject/record đã phải loại trừ hoặc sửa theo policy hiện hành.
3. **Idempotency và thứ tự sự kiện:** không để sự kiện cũ ghi đè quyết định mới; dùng version/sequence/event time và chiến lược xử lý late event.
4. **Retention và cleanup nguồn:** quản lý TTL của topic, object, checkpoint và backup tương ứng.
5. **Rebuild downstream:** sau replay, xác minh dữ liệu đã xử lý không tái xuất hiện trong bảng, cache, feature hoặc export.

**Kafka tombstone** trong topic compacted là cơ chế theo khóa để biểu thị xóa cho người tiêu thụ hiểu được sự kiện; nó **không có nghĩa mọi segment cũ, snapshot của consumer hoặc bản backup đã bị xóa vật lý ngay**. Tác dụng và thời gian dọn phụ thuộc cấu hình retention/compaction và trạng thái consumer.

### 9.4. Feature store, mô hình ML và các bản export

Feature store thường có **online store**, **offline store** và snapshot phục vụ huấn luyện. Xóa giá trị trong online store chưa xử lý offline history; việc tái tính từ nguồn chưa được lọc có thể tạo lại feature. Với mô hình đã huấn luyện, không thể kết luận **mô hình không chứa ảnh hưởng của dữ liệu cá nhân** chỉ bằng việc xóa input; cần đánh giá mô hình, quy định và phương án retrain/loại bỏ ảnh hưởng theo khả năng thực tế.

CSV, API payload, báo cáo tải xuống và dữ liệu được chia sẻ cho đối tác phải có **chủ sở hữu, lịch sử phát hành, nơi nhận, retention và quy trình truyền yêu cầu thay đổi**. Tổ chức cần ghi rõ **phạm vi kiểm soát của mình** và bằng chứng từ bên nhận; không tuyên bố đã xóa ở hệ ngoài khi chưa được xác nhận.

## 10. Tính thời hạn xử lý và nguy cơ tồn lưu

Để quản lý privacy và retention, cần ít nhất bốn “đồng hồ”:

1. **Thời điểm dữ liệu được tạo hoặc cập nhật**: liên quan retention nghiệp vụ.
2. **Thời điểm thay đổi/xóa được phê duyệt**: mốc xử lý của yêu cầu.
3. **Thời gian bản lịch sử còn được tham chiếu/khôi phục**: snapshot, backup, archive, versioning.
4. **Thời điểm cleanup chạy và xác minh xong**: có thể muộn hơn ngày hết hạn theo cấu hình.

Ví dụ minh họa: một yêu cầu được phê duyệt lúc **2026-12-01 10:00 UTC**. Bảng hiện hành xử lý ngay sau phê duyệt; snapshot được giữ tối đa **7 ngày** theo chính sách giả định; backup được giữ **30 ngày từ lúc tạo**, tạo mỗi ngày; cleanup chạy hằng ngày và mọi bản sao được kiểm kê đầy đủ.

- **Ngày 01/12**: dòng được ẩn/xóa khỏi bảng đang phục vụ; cập nhật deletion ledger và upstream/downstream theo phạm vi.
- **Trong 7 ngày kế tiếp**: snapshot trước yêu cầu vẫn có thể tham chiếu file cũ cho tới khi expire và cleanup chạy theo chính sách; phải hạn chế truy cập lịch sử.
- **Trong thời hạn backup**: những bản được tạo trước yêu cầu vẫn có thể phục hồi dữ liệu cũ; restore phải tái áp dụng yêu cầu.
- **Sau khi bản cuối cùng có chứa dữ liệu cũ hết hạn**: mới có thể kiểm tra trạng thái cleanup bản vật lý, với điều kiện không có hold, export dài hạn, incremental chain kéo dài hoặc bản sao bị bỏ sót.

**Không được tuyên bố “chắc chắn xóa sạch sau 30 ngày” chỉ vì cấu hình retention_days = 30.** Backup được tạo ở thời điểm khác nhau, có chuỗi phụ thuộc, immutability, quá trình hết hạn chạy trễ và có thể tồn tại các bản giữ đặc biệt. Cần tính theo từng **copy_id**, ghi lịch kiểm tra và công bố rõ những bản còn tồn tại, còn truy cập được hay đã bị khóa.

### 10.1. Ba mốc kiểm chứng

| Mốc | Điều kiện thành công | Ý nghĩa |
|---|---|---|
| **T1: Active path remediated** | Query/API production không còn phục vụ giá trị trong phạm vi; downstream nhạy cảm đã xử lý | Giảm rủi ro truy cập thường ngày |
| **T2: Historical copies controlled** | Đã kiểm kê snapshot/backup/replica và hạn chế truy cập; restore guard hoạt động | Có thể còn bản lịch sử nhưng được quản lý |
| **T3: Retention and physical cleanup verified** | Các bản đến hạn đã expire, file/version/backup đã được cleanup và kiểm chứng; ngoại lệ được ghi nhận | Có bằng chứng xử lý theo phạm vi/chính sách |

Nếu một bản phải giữ vì legal hold, báo cáo rõ **ngoại lệ và biện pháp hạn chế**; không gộp T2 thành T3 và không báo “xóa hoàn toàn” khi bản còn khả năng khôi phục.

## 11. Dùng lineage và catalog để thực hiện impact assessment

### 11.1. Truy xuất đồ thị phụ thuộc

Trước tiên, tìm các downstream **trực tiếp và bắc cầu** của asset chứa dữ liệu cần xử lý. SQL mẫu dưới đây sử dụng **recursive CTE**, có thể cần điều chỉnh cho engine. Đây là ví dụ để đọc bảng lineage đã được xây dựng, không phải lệnh tự động xóa:

~~~sql
WITH RECURSIVE affected_assets AS (
    SELECT
        'prod.silver.orders' AS asset_id,
        0 AS depth,
        'prod.silver.orders' AS lineage_path

    UNION ALL

    SELECT
        l.downstream_asset_id AS asset_id,
        a.depth + 1 AS depth,
        CONCAT(a.lineage_path, ' -> ', l.downstream_asset_id)
            AS lineage_path
    FROM affected_assets AS a
    JOIN asset_lineage AS l
      ON l.upstream_asset_id = a.asset_id
    WHERE a.depth < 10
)
SELECT DISTINCT asset_id, depth, lineage_path
FROM affected_assets
ORDER BY depth, asset_id;
~~~

**Lưu ý:** giới hạn depth chỉ để phòng ngừa truy vấn kéo dài; đồ thị thực tế có thể có **chu trình**, cần cơ chế phát hiện node đã thăm và tránh trùng lặp/cyclic traversal theo engine. Kết quả được dùng để tạo **danh sách đối tượng cần rà soát**, không chứng minh mọi downstream đều còn lưu subject. Cần gắn thêm cột nhạy cảm, phép biến đổi, window time và việc job đã thực thi.

### 11.2. Bổ sung mối quan hệ bản sao

Lineage model không đủ để tìm backup. Nên có quan hệ riêng **copy_of**, **snapshot_of**, **replica_of**, **exported_from**, **materialized_from**, **restorable_from** và **replay_source_of**. Khi truy vấn impact, mở rộng đồ thị xuống cả **copy inventory**.

Mỗi bước phải ghi:

- **Nguồn chứng cứ**: metastore, dbt manifest, Spark job run, backup registry, object inventory, BI/API export record.
- **Độ mới và độ phủ**: nguồn có log đầy đủ không, lần xác minh cuối khi nào, có engine/region ngoài phạm vi không.
- **Owner phụ trách**: người có thể thực hiện xử lý hoặc xác nhận trên mỗi hệ.
- **Mức chắc chắn**: confirmed_contains, may_contain, confirmed_not_containing, unknown.

Không tự đổi **unknown** thành **confirmed_not_containing** vì log trống hoặc công cụ catalog không thấy một bảng. Thiếu telemetry là vấn đề phải xử lý trước khi chốt trạng thái yêu cầu.

### 11.3. Một mẫu hồ sơ đánh giá

~~~yaml
assessment_id: ia-demo-2026-12-01
request_type: privacy_erasure_review
subject_token: demo-subject-token-1049
effective_at_utc: "2026-12-01T10:00:00Z"
policy_reference: privacy-retention-policy-example-v1
scope:
  sources: [prod.silver.orders]
  environments: [prod]
targets:
  - target: prod.silver.orders
    copy_kind: current_table
    contains_subject: confirmed
    action: logical_delete
    status: verified
  - target: prod.silver.orders@snapshot_history
    copy_kind: snapshot
    contains_subject: may_contain
    action: restrict_and_expire_under_policy
    status: pending_retention
  - target: backup/silver-orders
    copy_kind: immutable_backup
    contains_subject: may_contain
    action: isolate_and_reapply_after_restore
    status: pending_retention
  - target: prod.features.customer_order_stats
    copy_kind: derived
    contains_subject: confirmed
    action: delete_and_recompute
    status: pending
decision_owner: team-data-governance
evidence_location: internal-audit-registry
~~~

Hồ sơ này ghi **trạng thái theo từng target**. Nó không tự cấp quyền, tạo lệnh DELETE hoặc xác nhận backup hết hạn. **subject_token** là token minh họa; giá trị thật phải được bảo vệ theo chính sách và liên kết đúng chủ thể một cách an toàn.

## 12. Quy trình thực hành khi tiếp nhận yêu cầu

~~~mermaid
flowchart TD
    A["Nhận yêu cầu xóa/sửa/giới hạn"] --> B["Xác nhận phạm vi và căn cứ"]
    B --> C["Tìm asset và bản sao trong catalog"]
    C --> D["Lineage downstream + inventory lịch sử"]
    D --> E{"Có ngoại lệ retention/hold?"}
    E -- "Có" --> H["Ghi ngoại lệ và biện pháp hạn chế"]
    E -- "Không" --> F["Chọn xử lý theo từng loại bản"]
    H --> F
    F --> G["Xử lý active path và derived data"]
    G --> L["Bảo vệ snapshot/backup và restore guard"]
    L --> M["Kiểm chứng + đối soát + audit"]
    M --> N{"Đủ bằng chứng theo phạm vi?"}
    N -- "Không" --> R["Bổ sung xử lý, owner và mốc tiếp theo"]
    R --> M
    N -- "Có" --> Z["Đóng các bước hoàn thành, theo dõi bản chờ retention"]
~~~

**Bước 1 — Phân loại yêu cầu.** Xác định đây là xóa dữ liệu cá nhân, sửa dữ liệu sai, kết thúc hợp đồng, hết hạn lưu giữ hay chuyển quyền truy cập. Xác minh phạm vi và chính sách với người có thẩm quyền; không dùng lời mô tả mơ hồ “xóa tất cả” làm lệnh kỹ thuật.

**Bước 2 — Xác định định danh và liên kết.** Tìm các khóa trong nguồn, bảng trung gian, dữ liệu dạng event và derived asset. Phân biệt subject ID với order ID; một người có nhiều đơn, một đơn có thể có nhiều quan hệ cần xử lý. Không phát tán danh sách ID thực cho mọi nhóm qua email/log.

**Bước 3 — Lập bản đồ.** Từ catalog và lineage, tìm asset hiện hành; từ metastore/snapshot history, backup registry, object storage và export registry, tìm bản lịch sử, bản sao và dữ liệu phái sinh. Ghi cả vùng/region và hệ bên thứ ba trong phạm vi.

**Bước 4 — Đánh giá nghĩa vụ.** Kiểm tra retention, backup immutability, legal hold, nghĩa vụ kế toán, kiểm toán, khiếu nại và khả năng lưu giữ hợp pháp; phối hợp privacy/legal owner khi cần. Chọn cách xử lý và thời hạn tương ứng cho từng bản.

**Bước 5 — Thực thi trên đường active.** Thay đổi hoặc xóa đúng row/field trên nguồn và bảng đang phục vụ; xử lý cache và downstream nhạy cảm; đồng bộ replica. Cập nhật deletion guard để backfill không hồi sinh thông tin.

**Bước 6 — Kiểm soát lịch sử.** Giới hạn quyền time travel, snapshot, backup, restore và các bản xuất. Lên lịch expiration/cleanup theo chính sách, giám sát kết quả và ghi ngoại lệ nếu không thể xóa ngay.

**Bước 7 — Kiểm chứng.** Query theo khóa trong các asset có thể truy cập; tái chạy mô hình khi cần; kiểm tra catalog, log, trạng thái snapshot/backup và thử restore cô lập để chắc chắn dữ liệu đã xử lý không xuất hiện lại.

**Bước 8 — Ghi bằng chứng và theo dõi.** Lưu quyết định, người chịu trách nhiệm, timestamp, đối tượng còn chờ, hạn xử lý, các test đạt/chưa đạt và thông báo cần thiết tới consumer/đối tác. Chỉ đánh dấu hoàn thành các bước thực sự được xác minh.

## 13. Ví dụ thực hành chi tiết: yêu cầu xử lý dữ liệu đơn hàng

### 13.1. Dữ kiện minh họa

**Yêu cầu R-006** được phê duyệt để loại thông tin gắn với **cust_demo_1049** khỏi các hệ phục vụ phân tích không còn được phép xử lý. Mọi tên và con số sau đây là giả định.

| Tài sản | Vai trò | Hiện trạng | Cách giữ lịch sử |
|---|---|---|---|
| **prod.bronze.orders_raw** | Event gốc từ topic | 4 sự kiện có khóa chủ thể | Object versioning bật; topic retention 14 ngày |
| **prod.silver.orders** | Một dòng/order hiện hành | 2 đơn thuộc chủ thể | Snapshot giữ theo policy 7 ngày |
| **prod.gold.fct_sales_daily** | Tổng hợp giá trị đơn theo ngày | Có đóng góp từ 2 đơn | dbt incremental, backfill có thể chạy lại |
| **prod.features.customer_order_stats** | Feature theo customer | 1 record trực tiếp theo chủ thể | Online store TTL 48 giờ, offline history 60 ngày |
| **backup/silver-orders** | Phục hồi sự cố | Backup hằng ngày, bất biến 30 ngày | Restore vào vùng riêng |
| **exports/partner_orders** | Export đối tác | Đã xuất một file chứa dữ liệu trước yêu cầu | Hợp đồng xử lý và hạn lưu 20 ngày |

Giả định thời điểm yêu cầu có hiệu lực là **2026-12-01 10:00 UTC**. Hai đơn có giá trị **300.000 VND** và **800.000 VND** đã được tính vào một bảng gold; đối tác có nghĩa vụ xác nhận xử lý theo thỏa thuận. Không có legal hold đối với dữ liệu thử nghiệm này, nhưng **backup bất biến** không cho sửa trực tiếp trong thời hạn giữ.

### 13.2. Câu hỏi phân tích

1. Tại sao xóa hai dòng trong **silver.orders** chưa đủ? Hãy kể tên ít nhất sáu vị trí hoặc đường có thể giữ/tạo lại dữ liệu.
2. Bảng **gold.fct_sales_daily** không có **customer_key**: có cần thay đổi không? Cần kiểm tra ngữ nghĩa nào?
3. Phân loại các trạng thái **active**, **snapshot**, **backup**, **feature**, **export** theo việc có thể xử lý ngay và việc cần chờ retention/xác nhận.
4. Thiết kế deletion guard để Spark/dbt backfill từ bronze/topic không đưa lại hai đơn đã xử lý.
5. Vẽ quy trình restore từ backup tạo ngày **2026-11-30** sao cho hệ production không phục vụ lại dữ liệu của subject.
6. Liệt kê bằng chứng cần thu và đề xuất câu trả lời trạng thái cho owner khi các bản backup vẫn còn trong kỳ retention.

### 13.3. Gợi ý tự đối chiếu

**Câu 1:** Các vị trí gồm event gốc, phiên bản object của bronze, snapshot silver, backup, replica (nếu có), derived gold, feature online/offline, export đối tác, BI cache, checkpoint/CDC. Cần đánh giá **từng bản và đường tái tạo**, không chỉ một bảng.

**Câu 2:** Phải xác định yêu cầu có bao gồm loại đóng góp khỏi báo cáo không, dữ liệu aggregate có thể liên kết cá nhân hay không, grain và các quy tắc kế toán/báo cáo. Nếu phạm vi yêu cầu bao gồm việc điều chỉnh chỉ số, có thể tính lại từ nguồn đã loại bản ghi; tổng **đóng góp hai đơn là 1.100.000 VND** trong ví dụ, nhưng không thể trừ một cách máy móc nếu có thay đổi status, refund hoặc các phép tính khác.

**Câu 3:** Current silver và feature online thường có thể xử lý ngay theo giao diện được hỗ trợ; offline feature, gold, cache và source event cần phương án cập nhật/tái tính cụ thể. Snapshot cần expiration và cleanup; backup bất biến cần cách ly, hết hạn đúng chính sách, và restore guard. Export của đối tác cần yêu cầu và bằng chứng xử lý từ bên nhận.

**Câu 4:** Deletion guard ghi token/khóa an toàn, phạm vi và thời điểm có hiệu lực; mọi backfill hoặc reprocess phải xét danh sách này, áp dụng idempotent, kiểm thử late event và từ chối việc tái tạo bản ghi không còn được phép xử lý.

**Câu 5:** Restore backup vào vùng cô lập; nạp deletion ledger được duy trì độc lập; xử lý lại hai đơn và downstream theo policy hiện hành; kiểm tra quyền và query; chỉ sau khi đạt test mới mở phục vụ.

**Câu 6:** Báo cáo nên tách **đường active đã xử lý**, **derived đã xác minh**, **backup/snapshot đang bị hạn chế và chờ retention**, **export cần xác nhận**, **mốc kiểm tra lại**. Không tuyên bố “xóa hoàn toàn” khi vẫn tồn tại bản backup có thể khôi phục.

## 14. Kiểm thử, audit và KPI

### 14.1. Kiểm thử quan trọng

| Nhóm test | Điều cần xác minh | Dấu hiệu lỗi |
|---|---|---|
| **Current read** | Query/endpoint production không trả dữ liệu trong phạm vi | Dòng đã xử lý còn thấy trong bảng/view |
| **History access** | Quyền time travel và snapshot theo policy; không có đường đọc trái phép | Consumer thường đọc được snapshot nhạy cảm cũ |
| **Downstream** | Feature, bảng phái sinh, cache/export được xử lý hoặc đã có ngoại lệ | Bảng LTV vẫn chứa khóa cá nhân |
| **Replay/backfill** | Chạy lại một đoạn log cũ không tái tạo dữ liệu đã xử lý | Spark ingest lại event cũ thành bản ghi active |
| **Backup restore** | Khôi phục cô lập rồi áp dụng ledger mới được quyền phục vụ | Bản đã xóa quay lại sau DR |
| **Cleanup** | Snapshot/file/object version/backup tới hạn đã được dọn đúng chính sách | Catalog nói đã expire nhưng file/backup còn khả năng truy cập không được ghi nhận |
| **Lineage coverage** | Mọi asset trong phạm vi có owner/đường xử lý hoặc ngoại lệ rõ | Export bên ngoài không có bản ghi hoặc người chịu trách nhiệm |
| **Access/audit** | Có log ai xử lý, phê duyệt, kiểm chứng và tác động | Không truy ra được phiên bản policy hay trạng thái backup |

Khi thiết kế test, không đưa giá trị PII thực vào report công khai. Có thể dùng **test subject nhân tạo**, token/ID đã kiểm soát hoặc kiểm chứng bằng truy vấn đặc quyền trong môi trường audit.

### 14.2. Chỉ số vận hành có mẫu số rõ ràng

| KPI | Công thức gợi ý | Diễn giải |
|---|---|---|
| **Copy inventory coverage** | Bản sao đã đăng ký / tổng bản sao trong phạm vi kiểm kê | Không thể kết luận nếu chưa biết các nơi lưu |
| **Target remediation coverage** | Target đã xử lý và kiểm chứng / tổng target phải xử lý | Không tính ngoại lệ chưa được phê duyệt là hoàn tất |
| **Downstream coverage** | Derived asset đã đánh giá / tổng derived asset tìm được | Đo độ đầy đủ đánh giá tác động |
| **Restore revalidation pass rate** | Lần restore drill đạt privacy checks / tổng lần restore drill | Xác minh chống hồi sinh dữ liệu |
| **Overdue retention cleanup** | Số bản đã đến hạn nhưng cleanup chưa xác minh | Giám sát thực thi retention |
| **Pending external confirmation** | Số bản xuất chờ phản hồi đối tác | Chỉ ra phần ngoài quyền điều khiển trực tiếp |

Ví dụ có **15 target** trong phạm vi, **10 đã xử lý và kiểm chứng**, **3 đang bị cách ly chờ retention**, **2 đang chờ xác nhận từ đối tác**. Tỷ lệ hoàn thành có bằng chứng là **10/15 = 66,67%**; không tự cộng 3 bản chờ retention vào nhóm đã xóa vật lý. Nên hiển thị cả **số đang chờ** và **ngày dự kiến kiểm tra lại**, tránh một KPI gây hiểu nhầm.

## 15. Những sai lầm thường gặp

| Sai lầm | Tác động | Cách tránh |
|---|---|---|
| Chỉ DELETE ở bảng hiện hành | Snapshot, backup và derived vẫn có dữ liệu | Lập inventory và lineage trước khi tuyên bố hoàn tất |
| Xem time travel là backup độc lập | Có thể mất khả năng DR hoặc hiểu sai retention | Thiết kế backup và restore riêng |
| Hạ retention xuống 0 để dọn ngay | Ảnh hưởng reader, restore, audit và chính sách | Duyệt retention theo engine và kiểm thử cleanup |
| Không quản lý object versioning/replica | File/version cũ còn đọc được | Inventory mọi version và vùng sao |
| Giữ snapshot bằng branch/tag vô thời hạn | Snapshot không hết hạn như dự kiến | Kiểm tra refs, owner và lifecycle |
| Chỉ xóa feature online | Offline history hoặc training snapshot còn dữ liệu | Kiểm cả online/offline/training path |
| Giả định aggregate luôn ẩn danh | Có nguy cơ tái nhận dạng hoặc số liệu sai | Đánh giá grain, nhóm nhỏ, khả năng liên kết và mục đích |
| Backfill từ bronze không có deletion guard | Dữ liệu đã xử lý xuất hiện lại | Gắn policy vào replay và kiểm thử idempotency |
| Khôi phục backup trực tiếp vào production | Hồi sinh dữ liệu đã xóa hoặc policy cũ | Restore cô lập, áp dụng ledger và tái kiểm tra |
| Coi backup hết retention là đã xóa | Cleanup có thể trễ hoặc bị hold | Lưu bằng chứng cleanup thực tế |
| Bỏ qua export đối tác hoặc BI cache | Bản sao ngoài lakehouse không được xử lý | Có registry phát hành và owner xác nhận |
| Đánh dấu “deleted” bằng một cờ chung | Che giấu trạng thái chờ retention và ngoại lệ | Theo dõi tiến độ riêng cho từng target |
| Log toàn bộ PII trong deletion ledger | Tạo thêm kho dữ liệu nhạy cảm | Tối thiểu hóa, bảo vệ access, thiết lập retention |
| Tuyên bố tuân thủ theo một ngưỡng kỹ thuật chung | Bỏ sót nghĩa vụ pháp lý/hợp đồng cụ thể | Chính sách do bộ phận có thẩm quyền xác nhận |

## 16. Checklist triển khai cho dự án DataOps

Trước khi đóng một yêu cầu liên quan snapshot, backup hoặc dữ liệu phái sinh, kiểm tra:

- [ ] Phạm vi và căn cứ xử lý đã được owner/người có thẩm quyền xác nhận.
- [ ] Định danh dữ liệu cần xử lý được ánh xạ qua bronze, silver, gold, topic, file và feature store.
- [ ] Catalog/lineage có đủ downstream và có danh sách các bản sao lịch sử, snapshot, replica, backup, archive, export.
- [ ] Retention, immutability, legal hold và các nghĩa vụ nghiệp vụ được ghi cho từng bản.
- [ ] Quyền time travel, restore và truy cập backup được giới hạn và audit.
- [ ] Bản hiện hành cùng các derived asset trong phạm vi đã được xử lý/kiểm chứng.
- [ ] Backfill, CDC replay và job Spark/dbt áp dụng deletion guard hoặc cơ chế tương đương.
- [ ] Backup restore được thử ở môi trường cô lập và tái áp dụng các thay đổi privacy.
- [ ] Cleanup snapshot/file/version và backup có lịch vận hành, bằng chứng hoàn tất hoặc ngoại lệ rõ.
- [ ] Các bản export/đối tác và cache có owner, trạng thái thông báo và xác nhận.
- [ ] Báo cáo tách rõ **đã xử lý active**, **còn lịch sử bị kiểm soát**, **chờ hết hạn**, **chưa xác định**.
- [ ] Audit chứa thời điểm, người phê duyệt, policy version, test/evidence và ngày rà soát kế tiếp.

## 17. Tổng kết

Snapshot hỗ trợ **truy vấn lịch sử**, backup hỗ trợ **khôi phục**, replica hỗ trợ **sẵn sàng hoặc phân phối**, còn dữ liệu phái sinh hỗ trợ **phân tích và sản phẩm dữ liệu**. Cùng một dữ liệu nguồn có thể tồn tại ở tất cả những nơi này với nhiều thời hạn và quyền truy cập khác nhau. Vì thế, vòng đời dữ liệu và quyền riêng tư là bài toán **đánh giá cả hệ sinh thái**, không chỉ câu lệnh DELETE trên một bảng.

Trong hệ thống data warehouse/lakehouse dùng **Spark, dbt và DataOps**, cần kết hợp **catalog + lineage + bản đồ bản sao + retention policy + deletion ledger + restore test + audit**. Chỉ khi biết bản nào đã xử lý, bản nào đang được cách ly, bản nào phải chờ hết hạn và bản nào còn thiếu bằng chứng, nhóm dữ liệu mới có thể quản lý ảnh hưởng của snapshot, backup và dữ liệu phái sinh một cách chính xác, an toàn và kiểm toán được.
