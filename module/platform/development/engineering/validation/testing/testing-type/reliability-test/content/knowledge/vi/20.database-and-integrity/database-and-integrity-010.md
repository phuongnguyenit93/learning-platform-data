# Giữ bằng chứng trạng thái dữ liệu trước và sau sự cố

*Chương: Database và toàn vẹn*

Trong mô-đun VALIDATION_TESTING_TYPE_RELIABILITY_TEST, một bài kiểm thử độ tin cậy chỉ có thể kết luận hệ thống bảo toàn dữ liệu khi nhóm có bằng chứng đủ tin cậy về trạng thái trước sự cố, các thay đổi trong thời gian xảy ra sự cố và trạng thái sau phục hồi. Ảnh chụp màn hình, một dòng log “commit thành công” hoặc tổng số bản ghi bằng nhau thường không đủ. Dữ liệu có thể bị mất rồi được thay bằng bản ghi khác, bị ghi trùng, sai thứ tự, lệch giữa database và object storage, hoặc được khôi phục từ một điểm không đáp ứng RPO.

Bằng chứng trạng thái dữ liệu cần trả lời được những câu hỏi cụ thể:

- Trước fault, những transaction nào đã commit và được xác nhận với caller?
- Có transaction nào đang xử lý hoặc chưa rõ kết quả tại thời điểm sự cố không?
- Snapshot, transaction log, replication position và checkpoint tương ứng với thời điểm nào?
- Sau restart, failover hoặc restore, những dữ liệu nào còn tồn tại, bị mất, bị lặp hoặc thay đổi?
- Các quan hệ và invariant nghiệp vụ có còn đúng không?
- Dữ liệu dẫn xuất như cache, search index, outbox/inbox và object có hội tụ với nguồn chuẩn không?
- Kết quả có thể được một người khác tái kiểm tra từ artifact đã lưu không?

Bài học này hướng dẫn cách thiết kế evidence plan trước khi chạy thử, chụp trạng thái nhất quán, ghi lại transaction và recovery position, bảo vệ tính toàn vẹn của artifact, so sánh dữ liệu trước/sau và đưa ra kết luận có căn cứ theo RPO/RTO. Trọng tâm là tạo ra một chuỗi bằng chứng có thể truy xuất từ request đến transaction, record, event và trạng thái sau phục hồi.

## 1. Vì sao phải giữ bằng chứng trước và sau sự cố?

### 1.1. Trạng thái sau sự cố không tự nói lên điều gì đã xảy ra

Giả sử database có 10.000 đơn hàng trước khi failover và vẫn có 10.000 đơn hàng sau failover. Chỉ so sánh số lượng không chứng minh dữ liệu đúng. Một đơn hàng có thể biến mất, một đơn hàng khác bị tạo trùng, và tổng số vẫn giữ nguyên.

Tương tự:
- Tổng số tiền có thể đúng nhưng một khoản thanh toán cụ thể bị thiếu.
- Queue depth có thể bằng 0 nhưng message đã bị bỏ qua.
- Snapshot có thể restore thành công nhưng thiếu transaction đã được xác nhận.
- Replica có thể bắt kịp nhưng đã áp dụng dữ liệu theo thứ tự sai.
- API có thể trả success sau phục hồi nhưng đọc từ cache stale.
- Một bản ghi có thể còn tồn tại nhưng trạng thái nghiệp vụ hoặc quan hệ tham chiếu đã sai.

Bằng chứng trước sự cố cung cấp baseline. Bằng chứng trong sự cố cho biết các thao tác đã được chấp nhận, đang xử lý hoặc chưa rõ kết quả. Bằng chứng sau sự cố cho phép đối chiếu các trạng thái này với dữ liệu đã phục hồi.

### 1.2. Bằng chứng cần phân biệt ba lớp

| Lớp | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| Trạng thái dữ liệu | Dữ liệu và quan hệ nào đang tồn tại? | Snapshot, query export, checksum, row identity |
| Lịch sử thay đổi | Những transaction/event nào đã xảy ra? | WAL/redo log, LSN, binlog, transaction ID, broker offset |
| Hành vi quan sát được | Hệ thống đã trả lời hoặc xác nhận điều gì? | Request ID, response, ack, trace, business receipt |

Ba lớp cần được liên kết. Một transaction log có thể chứng minh commit, nhưng không chứng minh client đã nhận response. Một HTTP 200 chứng minh server trả success, nhưng nếu thiếu transaction reference thì khó xác định record nào cần tồn tại sau restore.

### 1.3. Bằng chứng là một phần của test design

Không nên đợi test fail rồi mới nghĩ cách lấy dữ liệu. Trước khi inject fault, xác định:
- Các thực thể nghiệp vụ cần kiểm tra.
- ID ổn định để truy vấn trước/sau.
- Nguồn dữ liệu chuẩn.
- Transaction và log position cần ghi.
- Cách lấy snapshot nhất quán.
- Artifact được lưu ở đâu và ai có quyền đọc.
- Cách kiểm tra tính toàn vẹn của artifact.
- Cách xử lý dữ liệu nhạy cảm.
- Điều kiện nào đủ để kết luận pass, fail hoặc inconclusive.

Nếu không có baseline hoặc transaction inventory, nhiều kết quả sau sự cố sẽ không thể phân loại.

## 2. Mô hình evidence chain

### 2.1. Liên kết từ ý định đến trạng thái bền vững

Một chuỗi bằng chứng tốt liên kết được:

**Run ID → Operation ID → Request ID → Transaction ID → Business ID → Event/Message ID → Recovery position → Post-recovery record.**

Ví dụ một request tạo đơn:
1. Test harness tạo operation ID.
2. Client gửi request với idempotency key.
3. API ghi request ID và trace ID.
4. Database commit transaction có transaction ID hoặc commit position.
5. Business record có order ID.
6. Outbox phát event có event ID.
7. Broker lưu message ở partition/offset.
8. Consumer ghi inbox và downstream effect.
9. Sau failover, nhóm truy vấn lại order, event, offset và downstream record.

Mỗi thành phần không nhất thiết dùng cùng một ID. Cần có correlation map để nối các reference.

### 2.2. Evidence graph

Có thể mô hình hóa các quan hệ:

~~~mermaid
flowchart TD
    A["Run ID"] --> B["Operation ID"]
    B --> C["Request / Trace ID"]
    C --> D["Transaction ID"]
    D --> E["Business record ID"]
    D --> F["Commit position / LSN"]
    E --> G["Outbox event ID"]
    G --> H["Broker message ID / offset"]
    H --> I["Consumer inbox record"]
    I --> J["Downstream business effect"]
    F --> K["Backup / restore point"]
    K --> L["Post-recovery query result"]
    J --> M["Reconciliation report"]
    L --> M
~~~

Evidence graph giúp xác định chỗ thiếu liên kết. Nếu có request ID nhưng không có transaction ID, cần tra log hoặc query theo business reference. Nếu có broker offset nhưng không thể liên kết message với business operation, cần cải thiện metadata của event.

### 2.3. ID phải ổn định và không tái sử dụng

Dùng ID duy nhất theo run hoặc operation:
- Run ID: một lần thực hiện test.
- Fault ID: một fault injection cụ thể.
- Operation ID: một ý định nghiệp vụ.
- Request ID: một lần truyền request.
- Transaction ID: một transaction database hoặc provider.
- Business ID: order/payment/account ID.
- Event ID: một sự kiện phát ra.
- Message ID: một message trong broker.
- Snapshot ID: artifact backup.
- Recovery ID: một lần restore/failover.

Không tái sử dụng ID giữa các run nếu điều đó làm truy vấn lẫn dữ liệu. Có thể dùng prefix theo run để dễ lọc nhưng tránh đưa secret hoặc thông tin cá nhân vào ID.

## 3. Xác định nguồn dữ liệu chuẩn và phạm vi bằng chứng

### 3.1. Source of truth

Trước khi so sánh, phải biết hệ thống nào là nguồn chuẩn cho từng loại dữ liệu.

| Dữ liệu | Nguồn chuẩn thường gặp | Dữ liệu dẫn xuất |
|---|---|---|
| Đơn hàng | Order database | Search index, cache, analytics |
| Thanh toán | Payment ledger hoặc provider record theo contract | Dashboard, reporting projection |
| Tồn kho | Inventory ledger/database | Cache số lượng, search |
| File/object | Object store và manifest | Database reference, CDN cache |
| Message processing | Business transaction và inbox/outbox | Consumer metrics, dashboard |
| User/session | Identity store | Token cache, local session cache |
| Search document | Source database/event log | Search index |
| Job execution | Durable job store | Scheduler memory state |

Không mặc định database nào cũng là nguồn chuẩn. Với thanh toán bên ngoài, provider có thể là nguồn xác nhận charge; ledger nội bộ là nguồn chuẩn cho sổ sách của tổ chức. Cần mô tả cách đối soát hai bên.

### 3.2. Phạm vi lấy mẫu

Có thể kiểm tra:
- Toàn bộ record trong một test dataset nhỏ.
- Tất cả operation ID trong một run.
- Một partition hoặc tenant được cô lập.
- Một khoảng LSN/sequence.
- Các business invariant tổng hợp.
- Một mẫu có chủ đích ở ranh giới trước/sau fault.

Sampling phù hợp cho kiểm tra xu hướng hoặc dataset rất lớn, nhưng không đủ để chứng minh không mất một giao dịch quan trọng nếu không có inventory đầy đủ. Ghi rõ phạm vi, điều kiện lọc, số lượng kỳ vọng và những gì không được bao phủ.

### 3.3. Tách dữ liệu thử khỏi dữ liệu thật

Dùng tenant, schema, database hoặc namespace riêng nếu có thể. Tạo fixture có ID duy nhất và dữ liệu tổng hợp. Nếu phải dùng dữ liệu production-like, áp dụng masking hoặc tokenization và chỉ giữ trường cần thiết cho invariant.

Không đưa password, token, private key, dữ liệu cá nhân hoặc payment credential vào evidence bundle. Artifact phải được phân quyền và có retention phù hợp.

## 4. Chụp trạng thái trước sự cố

### 4.1. Baseline snapshot

Trước fault, ghi:
- Database/schema/cluster identity.
- Primary/leader và replication topology.
- Snapshot ID và timestamp.
- Transaction log position hoặc LSN.
- Replication lag và replica position.
- Row count theo entity/partition.
- Business ID inventory.
- Tổng hợp nghiệp vụ như số dư, tổng tiền hoặc số lượng tồn.
- Unique constraint và referential integrity status.
- Outbox/inbox state.
- Broker topic/partition/offset và queue depth.
- Object manifest, version và checksum.
- Cache generation hoặc watermark nếu có.
- Build, schema version và config version.

Baseline phải có thời điểm rõ ràng và định nghĩa snapshot consistency. Nếu các bảng được export ở các thời điểm khác nhau, quan hệ giữa chúng có thể không phản ánh cùng một trạng thái.

### 4.2. Snapshot nhất quán

Có nhiều cách tạo snapshot:
- Database-native snapshot hoặc backup có consistency guarantee.
- Transactional snapshot/isolation phù hợp.
- Storage snapshot được phối hợp với database checkpoint.
- Logical export trong một transaction snapshot.
- Quiesce write ngắn hạn rồi capture.
- Snapshot từ replica đã xác nhận đồng bộ đến vị trí cần thiết.

Chọn cách phù hợp với engine và workload. Không giả định copy file data directory khi database đang chạy sẽ tạo backup nhất quán. Với distributed database, cần hiểu snapshot consistency giữa shard/partition và coordinator.

### 4.3. Ghi rõ điểm thời gian và log position

Timestamp một mình không đủ để xác định trạng thái database. Ghi thêm:
- Database system identifier hoặc cluster ID.
- LSN, SCN, transaction sequence hoặc log sequence tương đương.
- Snapshot start/end.
- Checkpoint position.
- Replica replay position.
- Transaction đang active nếu có.
- Isolation level hoặc snapshot token.

Với mỗi engine, thuật ngữ và cách lấy vị trí khác nhau. Dùng công cụ chính thức và lưu output gốc có timestamp.

### 4.4. Baseline query

Ví dụ truy vấn tổng quan theo business key:

~~~sql
SELECT
    status,
    COUNT(*) AS record_count,
    SUM(amount) AS total_amount
FROM orders
WHERE test_run_id = :run_id
GROUP BY status
ORDER BY status;
~~~

Lấy danh sách định danh:

~~~sql
SELECT order_id, customer_ref, status, amount, version, updated_at
FROM orders
WHERE test_run_id = :run_id
ORDER BY order_id;
~~~

Kiểm tra tham chiếu mồ côi:

~~~sql
SELECT o.order_id
FROM orders o
LEFT JOIN customers c ON c.customer_id = o.customer_id
WHERE o.test_run_id = :run_id
  AND c.customer_id IS NULL;
~~~

Các truy vấn phải khớp schema thực tế và chạy trên snapshot hoặc read-only view có consistency đã biết. Ghi lại query version, parameter, isolation level, thời điểm và row count trả về.

## 5. Ghi transaction inventory trước và trong fault

### 5.1. Transaction inventory

Transaction inventory là danh sách các operation cần đối chiếu. Với mỗi operation, ghi:

| Trường | Mục đích |
|---|---|
| Run ID | Liên kết với lần test |
| Operation ID | Định danh ý định nghiệp vụ |
| Idempotency key | Nhận diện retry cùng ý định |
| Request ID | Liên kết lần gửi cụ thể |
| Business ID | Record cần tồn tại |
| Transaction ID | Liên kết commit/rollback |
| Started at | Mốc bắt đầu |
| Acknowledged at | Mốc client nhận xác nhận |
| Outcome before fault | Committed, rejected, pending hoặc unknown |
| Expected effect | Kết quả nghiệp vụ cần có |
| Evidence reference | Log/trace/query artifact |

Ghi inventory trước khi inject để tránh mất dấu các request đang chạy khi process hoặc database gặp lỗi.

### 5.2. Phân loại outcome

| Outcome | Ý nghĩa | Cách đối chiếu sau phục hồi |
|---|---|---|
| Acknowledged success | Caller nhận xác nhận thành công | Business effect phải tồn tại theo contract |
| Confirmed rollback/failure | Transaction không commit | Không được có effect tương ứng |
| Pending | Đã bắt đầu nhưng chưa có kết quả cuối | Tra cứu transaction/log hoặc reconciliation |
| Unknown | Client không biết commit/rollback | Không suy đoán; tra cứu bằng ID |
| Asynchronous accepted | Đã nhận vào queue nhưng chưa hoàn tất | Kiểm tra message durable và processing state |

Một HTTP 202 hoặc “accepted” không có nghĩa business transaction đã hoàn tất. Ghi rõ acknowledgement là acceptance, commit success hay completion.

### 5.3. Cửa sổ commit/response

Kịch bản quan trọng là transaction commit nhưng response bị mất. Cần giữ:
- Request ID.
- Idempotency key.
- Transaction ID hoặc commit position.
- Business ID.
- Timestamp commit.
- Timestamp timeout.
- Retry request ID.
- Kết quả sau retry.

Sau phục hồi, đối chiếu số business effect và kết quả trả về. Retry phải giữ cùng idempotency key nếu vẫn là cùng ý định.

### 5.4. Transaction đang mở

Nếu fault xảy ra khi transaction còn active:
- Ghi transaction/session ID nếu engine cho phép.
- Ghi lock/wait state và transaction age.
- Xác định engine rollback tự động hay recovery log sẽ replay.
- Không query state đang thay đổi mà không ghi isolation/consistency.
- Sau recovery, xác minh transaction commit hoặc rollback.
- Kiểm tra lock không còn bị giữ bởi session zombie.

## 6. Bằng chứng từ transaction log, WAL và replication

### 6.1. Transaction log

Transaction log ghi lại thay đổi cần thiết cho durability và recovery. Tùy engine, tên gọi có thể là WAL, redo log, binlog, journal hoặc transaction log.

Thông tin cần ghi:
- Log sequence range.
- Checkpoint.
- Commit/prepare records liên quan.
- Backup chain.
- Recovery target.
- Replay start/end.
- Errors hoặc skipped/corrupt segments.
- Replication acknowledgement/position.

Không cần xuất toàn bộ log vào báo cáo. Lưu reference và trích đoạn đã lọc theo transaction ID hoặc khoảng sequence, bảo đảm artifact không chứa secret.

### 6.2. LSN/SCN và recovery point

Log position giúp xác định đến đâu dữ liệu đã được ghi hoặc replay. Khi failover:
- Ghi primary position trước sự cố nếu còn truy cập được.
- Ghi replica replay/receive position.
- Ghi vị trí được chọn khi promote.
- Ghi gap giữa primary và replica.
- Ghi thời điểm transaction được acknowledge.
- Ghi log position sau recovery.

RPO cần được đánh giá từ dữ liệu có thể phục hồi so với các write đã được xác nhận trong phạm vi cam kết. Một replica position gần primary không tự chứng minh mọi acknowledged transaction đã được replay.

### 6.3. Replication acknowledgement

Hiểu semantics của replication:
- Async replication có thể acknowledge trước khi replica nhận hoặc replay transaction.
- Semi-sync có thể chờ một điều kiện xác nhận cụ thể.
- Sync replication có thể chờ durability ở một hoặc nhiều replica theo cấu hình.
- Quorum/consensus database có semantics commit theo term/index/quorum.

Ghi đúng điều kiện mà hệ thống coi transaction là durable. Không dùng từ “đã replicate” nếu chỉ biết replica đã nhận log nhưng chưa replay hoặc chưa đáp ứng quorum policy.

### 6.4. Bằng chứng split-brain

Khi failover, cần ghi:
- Leader/primary identity trước và sau.
- Epoch/term/generation.
- Quorum state.
- Fencing event.
- Write endpoint và route.
- Các transaction được nhận ở mỗi site.
- Bằng chứng site cũ không còn nhận write.

Nếu hai primary cùng nhận ghi, snapshot sau sự cố có thể chứa divergent state. Không thể chỉ so row count để kết luận dữ liệu nhất quán.

## 7. Bằng chứng từ broker, inbox và outbox

### 7.1. Broker state

Với message-driven service, baseline cần:
- Cluster/topic/queue identity.
- Partition và leader.
- Offset/sequence trước fault.
- Consumer group và member.
- Committed offset.
- Lag và oldest message age.
- Retry/DLQ count.
- Retention và replication state.

Sau restart/failover, ghi lại cùng thông tin để xác định message nào có thể được redeliver hoặc chưa được xử lý.

### 7.2. Inbox/deduplication

Nếu consumer dùng inbox table, ghi:
- Consumer name.
- Message ID.
- Processed timestamp.
- Business reference.
- Transaction ID nếu có.
- Unique constraint.
- Inbox snapshot hoặc query result.

Business effect và inbox record nên được commit cùng transaction nếu thiết kế yêu cầu dedup nguyên tử. Sau restart, nếu business row còn nhưng inbox record mất, redelivery có thể tạo duplicate. Nếu inbox record còn nhưng business row mất, consumer có thể bỏ qua message cần replay.

### 7.3. Outbox

Outbox evidence cần:
- Event ID.
- Aggregate/business ID.
- Sequence/version.
- Created timestamp.
- Publish attempt.
- Published checkpoint.
- Broker acknowledgement hoặc reference.
- Consumer result.

Publisher có thể gửi lại event sau khi mất acknowledgement. Vì vậy, một outbox event có thể được publish nhiều lần nhưng consumer vẫn phải tạo một business effect theo semantics.

### 7.4. Đối chiếu end-to-end

Với mỗi operation, đối chiếu:
- Business transaction.
- Outbox event.
- Broker message/offset.
- Inbox record.
- Downstream business effect.

Không chỉ kiểm tra queue depth bằng 0. Queue có thể rỗng vì message đã bị dead-letter, expire hoặc bị bỏ qua. Cần đối chiếu message inventory với kết quả nghiệp vụ.

## 8. Checksum, hash và manifest

### 8.1. Mục đích

Checksum hoặc hash giúp phát hiện artifact bị thay đổi hoặc dữ liệu bị hỏng giữa lúc capture, copy và readback. Chúng không tự chứng minh dữ liệu đúng về mặt nghiệp vụ. Một backup sai nhưng hash ổn định vẫn là backup sai.

Dùng checksum cho:
- Backup file và snapshot export.
- Object manifest.
- Logical export.
- Evidence bundle.
- Query result artifact.
- Config/version manifest nếu cần.

### 8.2. Tạo manifest

Manifest nên có:
- Artifact ID.
- File/object reference.
- Size.
- Hash algorithm.
- Hash value.
- Capture timestamp.
- Source system/database identity.
- Snapshot/log position.
- Query/script version.
- Run ID và fault ID.
- Người hoặc automation tạo artifact.

Ví dụ:

~~~text
artifact_id: baseline-orders-run-42
source: orders-db-test
snapshot_ref: snapshot-2026-12-10T02-00Z
log_position: 0/7A12BC90
captured_at_utc: 2026-12-10T02:00:14Z
file: baseline-orders.csv
bytes: 482901
algorithm: SHA-256
sha256: <computed-hash>
query_version: evidence/orders-baseline-v3
run_id: reliability-run-42
~~~

Giá trị hash phải được tính từ file thực tế. Không tự điền hash minh họa vào báo cáo như thể đó là kết quả.

### 8.3. Kiểm tra hash khi readback

Sau khi lưu hoặc chuyển artifact:
1. Đọc lại đúng file/object.
2. Tính lại hash bằng cùng thuật toán.
3. So sánh với manifest.
4. Ghi kết quả và thời điểm.
5. Nếu không khớp, đánh dấu artifact invalid và không dùng làm bằng chứng.

Hash bảo đảm tính toàn vẹn byte-level. Để bảo đảm chain of custody mạnh hơn, có thể ký manifest hoặc lưu artifact trong storage có immutable retention và audit.

### 8.4. Hash dữ liệu có thứ tự ổn định

Nếu hash logical rows, cần chuẩn hóa:
- Thứ tự row theo primary/business key.
- Encoding.
- Null representation.
- Timestamp format và timezone.
- Decimal precision.
- Field order.
- JSON canonicalization.
- Collation và case sensitivity nếu có.

Nếu không chuẩn hóa, cùng dữ liệu có thể cho hash khác do thứ tự export hoặc formatting. Nếu hash partition, ghi partition key và cách combine digest.

## 9. So sánh trạng thái trước và sau sự cố

### 9.1. So sánh theo định danh

Với dataset có ID ổn định, so sánh tập key:
- Missing keys: tồn tại trước nhưng không có sau.
- Unexpected keys: xuất hiện sau nhưng không có trong inventory dự kiến.
- Duplicate keys: một key có nhiều record hoặc nhiều business effect.
- Changed rows: key còn nhưng field quan trọng thay đổi.
- Orphan references: quan hệ tham chiếu không còn hợp lệ.

Ví dụ SQL kiểm tra record trước có bị mất sau restore:

~~~sql
SELECT before_state.order_id
FROM evidence_before_orders before_state
LEFT JOIN orders after_state
    ON after_state.order_id = before_state.order_id
WHERE after_state.order_id IS NULL;
~~~

Kiểm tra record xuất hiện ngoài inventory dự kiến:

~~~sql
SELECT after_state.order_id
FROM orders after_state
LEFT JOIN evidence_before_orders before_state
    ON before_state.order_id = after_state.order_id
WHERE before_state.order_id IS NULL;
~~~

Bảng evidence trước cần là snapshot có consistency đã biết, không phải query chạy vào thời điểm tùy ý.

### 9.2. So sánh nội dung

Không chỉ so primary key. So sánh field nghiệp vụ:
- Status.
- Amount/currency.
- Version.
- Owner/tenant.
- Created/updated timestamp.
- Foreign key.
- Sequence/version.
- Checksum hoặc payload hash.
- Soft-delete marker.

Phân loại thay đổi hợp lệ, thay đổi do replay, thay đổi do compensation và thay đổi ngoài dự kiến. Ví dụ, một payment được hoàn tiền sau sự cố có thể có trạng thái khác nhưng vẫn đúng nếu có compensation transaction liên kết.

### 9.3. Kiểm tra duplicate

Kiểm tra theo business uniqueness, không chỉ row ID. Một thao tác lặp có thể tạo hai record với hai UUID khác nhau nhưng cùng operation ID.

~~~sql
SELECT operation_id, COUNT(*) AS effect_count
FROM business_effects
WHERE test_run_id = :run_id
GROUP BY operation_id
HAVING COUNT(*) > 1;
~~~

Nếu nghiệp vụ cho phép nhiều effect cho một operation, định nghĩa uniqueness theo effect type hoặc business rule cụ thể.

### 9.4. Kiểm tra invariant tổng hợp

Ví dụ:
- Tổng debit bằng tổng credit theo ledger.
- Số dư đầu + credit - debit bằng số dư cuối.
- Tổng số lượng phân bổ không vượt tồn kho.
- Mỗi order line thuộc đúng một order.
- Mỗi payment capture có một payment intent hợp lệ.
- Event sequence không bị gap ngoài policy.
- Tổng giá trị các shard khớp control total.

Tổng hợp có thể phát hiện sai lệch lớn nhưng không thay thế đối chiếu từng operation ID. Dùng cả kiểm tra record-level và aggregate-level.

## 10. Bảo đảm snapshot nhất quán trong hệ thống phân tán

### 10.1. Snapshot nhiều thành phần

Một ứng dụng có thể lưu dữ liệu ở database, broker, object store và search index. Nếu capture từng thành phần ở các thời điểm khác nhau, chúng có thể không đại diện cho cùng một logical point.

Ví dụ:
- Database snapshot chứa order mới.
- Broker offset snapshot được capture trước khi event của order được publish.
- Object store snapshot chưa có file được order tham chiếu.
- Search index đã có projection từ event nhưng database snapshot cũ hơn.

Kết quả là so sánh thấy thiếu hoặc thừa dù từng snapshot riêng đều hợp lệ.

### 10.2. Tạo consistent cut

Một consistent cut là tập trạng thái của nhiều thành phần không vi phạm quan hệ nhân quả đã biết. Cách thực hiện tùy hệ thống:
- Tạm dừng producer/consumer và ghi checkpoint.
- Dùng transaction/outbox sequence để xác định event boundary.
- Ghi database snapshot cùng LSN.
- Ghi broker offsets tương ứng.
- Capture object manifest/version.
- Ghi watermark của projection.
- Sử dụng distributed snapshot protocol nếu kiến trúc hỗ trợ.

Nếu không thể tạo consistent cut toàn hệ thống, ghi rõ từng thành phần được capture ở thời điểm/position nào và cách reconciliation xử lý phần chênh.

### 10.3. Quiesce và freeze

Tạm dừng write có thể giúp tạo baseline nhất quán, nhưng có thể làm thay đổi failure mode hoặc không khả thi trong production-like workload.

Nếu dùng quiesce:
- Ghi thời điểm bắt đầu/kết thúc.
- Xác nhận write mới đã dừng.
- Đợi transaction in-flight hoàn tất hoặc phân loại pending.
- Ghi broker offset và outbox watermark.
- Capture snapshot.
- Mở lại workload và xác nhận không mất message.

Nếu test cần đo hành vi trong tải liên tục, dùng snapshot/CDC/transaction boundary phù hợp thay vì dừng toàn bộ traffic.

### 10.4. Eventual consistency

Với search index, cache và read replica, trạng thái có thể hội tụ sau một khoảng thời gian. Định nghĩa:
- Source of truth.
- Expected lag.
- Watermark/sequence.
- Deadline hội tụ.
- Điều kiện khi vượt deadline.
- Cách rebuild hoặc replay.

Không kết luận mất dữ liệu ngay khi projection chưa cập nhật nếu contract cho phép lag. Nhưng cũng không chấp nhận “eventual” vô hạn; cần bounded convergence và evidence cho thấy watermark tiến triển.

## 11. Chụp bằng chứng trong lúc sự cố

### 11.1. Capture theo trigger

Khi fault được inject hoặc incident bắt đầu, ghi:
- Fault ID và trigger time.
- Target và failure domain.
- Build/config version.
- Primary/leader identity.
- Transaction inventory snapshot.
- Active transaction/session.
- Log position và replication state.
- Queue offsets/lag.
- Request/trace đang in-flight.
- Operator action.
- Error rate, latency và saturation.

Nếu việc capture có thể làm tăng tải hoặc kéo dài outage, ưu tiên metadata nhẹ và artifact có thể lấy sau từ log bền vững.

### 11.2. Không làm thay đổi trạng thái khi chỉ muốn quan sát

Một query có thể gây lock, tăng I/O hoặc thay đổi cache. Một lệnh failover hoặc checkpoint có thể thay đổi state. Tách:
- Read-only observation.
- State-changing recovery action.
- Evidence capture.
- Cleanup.

Ghi rõ action nào có side effect. Ưu tiên snapshot hoặc read-only replica để truy vấn sâu.

### 11.3. Ghi nhận điều chưa thể thu thập

Trong incident thật, một số node có thể mất hoàn toàn. Ghi:
- Artifact nào không truy cập được.
- Vì sao không truy cập được.
- Dữ liệu có thể lấy từ replica/log khác không.
- Mức độ ảnh hưởng đến kết luận.
- Kế hoạch bổ sung instrumentation.

Thiếu bằng chứng không đồng nghĩa dữ liệu bị mất; nhưng cũng không thể kết luận dữ liệu được bảo toàn nếu không có cách xác minh.

## 12. Bằng chứng sau restart, failover hoặc restore

### 12.1. Post-recovery snapshot

Sau khi hệ thống phục hồi, capture cùng nhóm thông tin như baseline:
- Cluster/database identity.
- Primary/leader và epoch.
- Snapshot/restore ID.
- Log position.
- Replication position.
- Row/business ID inventory.
- Aggregate totals.
- Referential integrity.
- Outbox/inbox.
- Broker offsets/lag.
- Object manifest/checksum.
- Cache/search watermark.
- Build/config version đang chạy.

Dùng cùng query version và parameter khi có thể để phép so sánh có ý nghĩa.

### 12.2. Phân biệt service restored và fully recovered

Service restored có thể đạt khi luồng nghiệp vụ cốt lõi hoạt động. Fully recovered cần thêm:
- Data reconciliation hoàn tất.
- Replica lag trong ngưỡng.
- Consumer backlog trở về target.
- Search/cache projection hội tụ.
- Transaction unknown được giải quyết.
- Không còn stale primary hoặc worker.
- Backup/monitoring/alerting hoạt động.
- RTO/RPO được xác nhận.

Ghi timestamp riêng cho hai mốc. Không kết thúc recovery chỉ vì một business probe trả success.

### 12.3. Kiểm tra transaction đã xác nhận

Với mỗi acknowledged operation:
1. Tra cứu operation ID.
2. Tìm transaction/business record.
3. Kiểm tra status và version.
4. Xác minh event/outbox nếu cần.
5. Kiểm tra downstream effect.
6. Xác nhận record không duplicate.
7. Ghi kết quả vào reconciliation report.

Nếu transaction được xác nhận ở phía API nhưng provider ngoài có trạng thái unknown, giữ trạng thái pending/inconclusive cho đến khi đối soát xong.

### 12.4. Kiểm tra dữ liệu chưa được xác nhận

Với operation pending/unknown:
- Tra transaction log hoặc commit status.
- Tra business key.
- Kiểm tra idempotency record.
- Kiểm tra message/outbox.
- Tra provider reference nếu có.
- Xác định retry/replay an toàn.
- Ghi kết quả cuối cùng.

Không đưa operation unknown vào nhóm “mất” hoặc “thành công” nếu chưa có bằng chứng.

## 13. Đo RPO từ bằng chứng dữ liệu

### 13.1. Định nghĩa mốc

RPO là lượng dữ liệu có thể mất tối đa theo mục tiêu. Để đo trong test:
- Xác định mốc bắt đầu disruption theo quy ước.
- Lưu danh sách write đã được xác nhận trước mốc đó.
- Lưu commit/log position.
- Xác định recovery point sau restore/failover.
- So sánh acknowledged write inventory với trạng thái sau phục hồi.

RPO theo thời gian có thể được biểu diễn bằng khoảng từ thời điểm dữ liệu cuối cùng được khôi phục đến thời điểm disruption, nhưng cần kiểm tra các giao dịch thực tế. Một khoảng thời gian nhỏ vẫn có thể mất một giao dịch có giá trị lớn.

### 13.2. Đo RPO theo transaction

Lập danh sách:
- Acknowledged writes còn tồn tại.
- Acknowledged writes bị thiếu.
- Write chưa được acknowledge nhưng đã commit.
- Write đã rollback.
- Operation unknown.
- Duplicate effect.
- Compensation hoặc replay đã thực hiện.

Ghi count và business reference. Nếu có acknowledged write bị thiếu ngoài contract, đó là failure ngay cả khi con số RPO thời gian nhìn chung đạt.

### 13.3. Ví dụ đối chiếu

Giả sử test tạo 100 operation:
- 80 operation nhận success.
- 10 operation nhận timeout nhưng transaction đã commit.
- 5 operation rollback rõ ràng.
- 5 operation đang pending khi fault xảy ra.

Sau restore:
- 90 business record có trong database.
- 5 rollback không có record.
- 5 pending được xác minh rollback.
- 2 record có duplicate downstream effect.

Không thể chỉ kết luận “90/100 còn lại”. Cần đối chiếu ID:
- 80 acknowledged success phải còn.
- 10 timeout nhưng đã commit phải còn hoặc được xử lý theo contract.
- 5 rollback không có effect.
- 5 pending phải được xác định.
- 2 duplicate downstream effect là vi phạm invariant.

## 14. Đo RTO bằng timeline có evidence

RTO là thời gian mục tiêu để khôi phục dịch vụ theo tiêu chí đã định. Bằng chứng cần có:
- Disruption start.
- Detection.
- Recovery decision.
- Infrastructure ready.
- Data service ready.
- Application readiness.
- Traffic admission.
- First successful business probe.
- Stable service.
- Fully recovered.

RTO thường nên kết thúc ở mốc service restored theo contract, không nhất thiết chờ toàn bộ hậu kiểm. Tuy nhiên, ghi riêng fully recovered để biết công việc còn lại.

Một timeline minh họa:

| Mốc | Thời gian | Evidence |
|---|---|---|
| Fault bắt đầu | T0 | Fault injector/audit |
| Incident được phát hiện | T1 | Alert/event |
| Restore bắt đầu | T2 | Runbook event |
| Database ready | T3 | Role, query và recovery position |
| Application ready | T4 | Readiness transition |
| Business probe success | T5 | Transaction ID |
| Stable service | T6 | SLI window |
| Fully recovered | T7 | Reconciliation/backlog report |

Các thời điểm phải lấy từ artifact thực tế và cùng quy ước timezone/clock. Không tự điền số đo ví dụ thành kết quả của test.

## 15. Phân loại sai lệch dữ liệu

Khi so sánh trước/sau, phân loại rõ:

| Loại sai lệch | Dấu hiệu | Hướng điều tra |
|---|---|---|
| Missing record | Key có trước nhưng không có sau | RPO, log replay, backup boundary |
| Duplicate record/effect | Một operation tạo nhiều effect | Retry, inbox, idempotency, replay |
| Changed value | Key còn nhưng field khác | Concurrent write, stale overwrite, schema transform |
| Orphan reference | Foreign key/object reference không tồn tại | Restore order, partial backup |
| Sequence gap | Thiếu event/transaction sequence | Offset, log gap, retention |
| Stale projection | Search/cache/replica chưa hội tụ | Consumer lag, watermark, rebuild |
| Divergent replica | Hai site có state khác nhau | Split-brain, fencing, conflict resolution |
| Unknown outcome | Không xác định commit/rollback | Transaction lookup, provider reconciliation |
| Corrupt artifact | Hash/checksum không khớp | Storage, transfer, backup integrity |
| Unauthorized mutation | Data thay đổi ngoài workload dự kiến | Access/audit log, operator action |

Không gộp mọi sai lệch vào một con số “data mismatch”. Phân loại giúp xác định lỗi thiết kế, recovery procedure hay evidence pipeline.

## 16. Bảo vệ chain of custody và chất lượng evidence

### 16.1. Evidence bundle

Một bundle có thể chứa:
- Manifest.
- Baseline snapshot reference.
- Post-recovery snapshot reference.
- Query và script version.
- Transaction inventory.
- Log/trace/metric references.
- LSN/offset/checkpoint.
- Hash/checksum.
- Timeline.
- Reconciliation report.
- Runbook action log.
- Limitations và unresolved items.

Mỗi artifact cần liên kết với run ID và capture time.

### 16.2. Immutable storage và access control

Khi yêu cầu audit cao:
- Lưu artifact vào storage có versioning/retention lock.
- Giới hạn quyền ghi/xóa.
- Ghi audit truy cập.
- Ký manifest nếu quy trình hỗ trợ.
- Phân quyền đọc theo nguyên tắc tối thiểu.
- Đặt retention theo chính sách.
- Không dùng shared folder không kiểm soát cho dữ liệu nhạy cảm.

Không sửa artifact gốc sau khi capture. Nếu cần che dữ liệu, tạo bản sanitized riêng và liên kết hash/reference của bản gốc theo policy.

### 16.3. Tái lập query

Lưu:
- SQL/script version hoặc commit.
- Parameters và filter.
- Database/schema version.
- Isolation level.
- Timestamp và timezone.
- User/role thực thi.
- Số dòng và output hash.
- Tool/client version nếu có.

Không chỉ lưu screenshot của query result. Screenshot có thể hữu ích làm minh họa nhưng khó tự động kiểm tra và không thay thế dữ liệu có cấu trúc.

### 16.4. Giới hạn kết luận theo evidence

Mỗi kết luận phải chỉ ra artifact hỗ trợ. Ví dụ:
- “Không mất acknowledged write trong phạm vi run” cần transaction inventory, commit/ack evidence và post-recovery lookup.
- “Không có duplicate effect” cần business key/operation ID và downstream reconciliation.
- “RPO đạt” cần recovery point và danh sách acknowledged writes.
- “Service restored trong RTO” cần timeline và business probe/SLI.

Nếu một lớp không có bằng chứng, ghi rõ limitation thay vì suy luận.

## 17. Thiết kế bài kiểm thử giữ bằng chứng

### 17.1. Trước khi chạy

1. Chọn failure mode và phạm vi dữ liệu.
2. Tạo run ID, operation ID và fault ID.
3. Xác định source of truth.
4. Chụp baseline nhất quán.
5. Lưu log position, replica position và broker offset.
6. Tạo transaction inventory.
7. Tính hash và tạo manifest.
8. Kiểm tra artifact có thể đọc lại.
9. Xác minh query chỉ đọc và quyền truy cập.
10. Đặt stop condition và cleanup.

### 17.2. Trong khi inject fault

1. Ghi fault trigger và timestamp.
2. Ghi request/message đang in-flight.
3. Ghi transaction và replication state.
4. Ghi primary/leader và fencing event.
5. Lưu các operator action.
6. Ghi lỗi và SLI theo cửa sổ thời gian.
7. Capture thêm artifact nếu an toàn.
8. Không thay đổi dữ liệu chỉ để làm query dễ hơn.

### 17.3. Sau phục hồi

1. Ghi restore/failover ID và recovery point.
2. Chụp post-recovery snapshot.
3. Ghi log position, replica state và offsets.
4. Chạy lại query baseline trên trạng thái sau.
5. So sánh missing/extra/changed/duplicate.
6. Kiểm tra invariant và quan hệ.
7. Đối soát event, inbox/outbox và object.
8. Tính RPO/RTO từ mốc có evidence.
9. Xác minh hash/manifest.
10. Lưu report và unresolved items.

### 17.4. Cleanup

Sau khi evidence đã được lưu và xác minh:
- Xóa fixture theo policy.
- Giữ lại artifact cần audit.
- Dọn queue/test topic nếu được phép.
- Khôi phục config và traffic policy.
- Xác minh không còn fault active.
- Ghi cleanup timestamp.
- Không xóa baseline hoặc post-recovery artifact trước khi hoàn tất review.

## 18. Ma trận kịch bản kiểm thử

| ID | Sự cố | Bằng chứng trước | Bằng chứng trong fault | Bằng chứng sau | Assertion |
|---|---|---|---|---|---|
| EVD-01 | Process crash | Transaction inventory, row IDs | In-flight request, exit event | Business lookup, log position | Commit/rollback được xác định |
| EVD-02 | DB failover | Primary/replica LSN, acknowledged writes | Leader change, fencing | New primary, missing/extra IDs | RPO và single-writer đúng |
| EVD-03 | Response mất sau commit | Request/key/transaction mapping | Timeout/drop event | Same business ID after retry | Không duplicate |
| EVD-04 | Consumer crash trước ack | Message ID/offset, inbox baseline | Commit và crash timeline | Inbox/business state, redelivery | Một business effect |
| EVD-05 | Backup restore | Snapshot manifest, checksum, LSN | Restore action/log | Restored data, integrity query | Recovery point đúng |
| EVD-06 | Network partition | Replication position và quorum | Partition start/end | Leader/term, divergent state | Không split-brain |
| EVD-07 | Object store outage | Object manifest/version | Failed read/write | Object checksum/reference | Không dangling reference |
| EVD-08 | Long transaction | Active transaction inventory | Lock/timeout/crash | Commit/rollback state | Không orphan lock/effect |
| EVD-09 | Cache/search stale | Source version/watermark | Restart/rebuild | Projection watermark | Hội tụ trong deadline |
| EVD-10 | Replay sau restore | Event sequence/inbox | Replay range | Processed IDs/business effects | Không bỏ hoặc nhân đôi event |
| EVD-11 | Corrupt backup artifact | Original hash/manifest | Transfer/restore errors | Recomputed hash and restore result | Artifact integrity được xác minh |
| EVD-12 | Concurrent writes | Version/transaction inventory | Failover/restart | Version conflict/reconciliation | Không mất cập nhật hợp lệ |

Chạy từng failure mode riêng trước. Khi kết hợp nhiều fault, cần xác định interaction hypothesis và evidence bổ sung.

## 19. Mẫu evidence plan và reconciliation

Mẫu YAML dưới đây giúp định nghĩa artifact trước khi chạy. Dùng reference an toàn; không đưa secret hoặc dữ liệu cá nhân vào file.

~~~yaml
experiment:
  run_id: "<unique-run-id>"
  service: "<service-name>"
  environment: "<approved-test-environment>"
  build: "<commit-or-version>"
  config_version: "<config-reference>"
  fault_id: "<unique-fault-id>"

scope:
  source_of_truth: "<database-or-system>"
  entities: ["<entity-name>"]
  partitions_or_tenants: ["<test-scope>"]
  expected_operations: "<count-or-inventory-reference>"
  business_invariants: ["<invariant>"]

baseline:
  captured_at_utc: "<timestamp>"
  database_id: "<cluster-or-database-reference>"
  snapshot_id: "<snapshot-reference>"
  log_position: "<LSN-SCN-or-sequence>"
  primary_or_leader: "<node-reference>"
  replica_positions: ["<replica-reference-and-position>"]
  broker_offsets: ["<topic-partition-offset>"]
  transaction_inventory: "<artifact-reference>"
  row_inventory: "<artifact-reference>"
  object_manifest: "<artifact-reference>"
  query_version: "<query-or-script-reference>"

fault:
  type: "<crash-failover-partition-restore>"
  trigger_at_utc: "<timestamp>"
  target: "<component-reference>"
  duration: "<bounded-duration>"
  operator_actions: "<audit-reference>"

recovery:
  recovery_point: "<position-or-snapshot>"
  restored_at_utc: "<timestamp>"
  new_primary_or_leader: "<node-reference>"
  replay_range: "<start-end-position>"
  service_restored_at_utc: "<timestamp>"
  fully_recovered_at_utc: "<timestamp>"

post_state:
  captured_at_utc: "<timestamp>"
  database_id: "<cluster-or-database-reference>"
  log_position: "<position>"
  row_inventory: "<artifact-reference>"
  transaction_inventory: "<artifact-reference>"
  broker_offsets: ["<topic-partition-offset>"]
  object_manifest: "<artifact-reference>"
  reconciliation_report: "<artifact-reference>"

integrity:
  artifacts:
    - id: "<artifact-id>"
      reference: "<immutable-storage-reference>"
      bytes: "<size>"
      algorithm: "SHA-256"
      digest: "<computed-digest>"
      verified_after_readback: true

assessment:
  acknowledged_writes_missing: "<count>"
  duplicate_effects: "<count>"
  changed_records: "<count>"
  unknown_outcomes: "<count>"
  rpo_observed: "<duration-or-inconclusive>"
  rto_observed: "<duration-or-inconclusive>"
  result: "pass | fail | inconclusive"
  limitations: ["<evidence-gap>"]
~~~

Các giá trị true/count/duration trong mẫu chỉ là placeholder cấu trúc. Chỉ điền kết quả sau khi chạy và có artifact xác minh.

## 20. Những sai lầm thường gặp

- **Chỉ chụp trạng thái sau sự cố:** không có baseline để biết record nào bị mất hoặc thay đổi. Capture trước fault.
- **Chỉ so row count:** một record mất và một record trùng có thể bù số lượng. So theo business key và operation ID.
- **Dùng timestamp thay cho log position:** timestamp không xác định chính xác transaction boundary. Ghi LSN/SCN/offset/checkpoint.
- **Chụp từng hệ thống ở thời điểm không liên quan:** database, broker và object store có thể không cùng logical point. Tạo consistent cut hoặc ghi rõ chênh lệch.
- **Coi HTTP 200 là bằng chứng commit:** response và durability có thể khác boundary. Liên kết request với transaction và business record.
- **Coi timeout là rollback:** transaction có thể đã commit. Tra cứu outcome bằng ID.
- **Chỉ lưu screenshot:** khó tái kiểm tra và tự động đối chiếu. Lưu query output, manifest và reference có cấu trúc.
- **Không ghi query/version/parameter:** người khác không thể tái lập phép so sánh. Version hóa evidence query.
- **Không tính hash hoặc không readback:** artifact có thể bị thay đổi hoặc hỏng trong quá trình lưu. Xác minh hash sau khi lưu.
- **Hash nhưng không kiểm tra semantics:** artifact sai vẫn có hash ổn định. Kết hợp integrity với business invariant.
- **Bỏ qua inbox/outbox:** database đúng nhưng message hoặc downstream effect bị mất/trùng. Đối chiếu end-to-end.
- **Không kiểm tra replica/fencing:** trạng thái sau failover có thể đến từ hai primary. Ghi leader/epoch và chứng cứ fencing.
- **Gộp pending với lost:** thao tác chưa rõ kết quả bị phân loại sai. Giữ nhóm unknown đến khi tra cứu xong.
- **Không ghi giới hạn evidence:** kết luận quá mức so với dữ liệu. Nêu rõ phạm vi và missing artifact.
- **Không bảo vệ dữ liệu nhạy cảm:** evidence bundle có thể trở thành nơi rò rỉ. Mask, phân quyền và giữ reference an toàn.
- **Kết thúc khi probe đầu tiên thành công:** backlog hoặc reconciliation có thể còn sai. Ghi riêng service restored và fully recovered.

## 21. Checklist bằng chứng trạng thái dữ liệu trước và sau sự cố

- [ ] Run ID, fault ID và operation ID được tạo duy nhất.
- [ ] Source of truth cho từng entity được xác định.
- [ ] Baseline snapshot có consistency guarantee và timestamp.
- [ ] Database identity, primary/leader và log position được ghi.
- [ ] Replica position, lag và quorum/epoch được lưu.
- [ ] Transaction inventory phân biệt acknowledged, rollback, pending và unknown.
- [ ] Request, transaction, business ID và event/message được liên kết.
- [ ] Broker offset, inbox/outbox và DLQ state được ghi.
- [ ] Object manifest, version và checksum được capture.
- [ ] Query/script version, parameter và isolation level được lưu.
- [ ] Artifact manifest có size, hash và capture metadata.
- [ ] Artifact được readback và hash được xác minh.
- [ ] Post-recovery snapshot được capture theo cùng phạm vi.
- [ ] Missing, extra, changed, duplicate và orphan record được phân loại.
- [ ] Business invariant và aggregate control total được kiểm tra.
- [ ] Eventual consistency có watermark và convergence deadline.
- [ ] RPO được đối chiếu với acknowledged write inventory.
- [ ] RTO có timeline từ disruption đến service restored.
- [ ] Fully recovered có bằng chứng reconciliation/backlog.
- [ ] Evidence không chứa secret hoặc dữ liệu không cần thiết.
- [ ] Quyền truy cập, retention và chain of custody được xác định.
- [ ] Unknown outcome và evidence gap được ghi rõ.

## 22. Tiêu chí kết luận

Một bài kiểm thử đạt khi:
1. Baseline trước fault được capture với nguồn, thời điểm và consistency boundary rõ.
2. Các operation có thể liên kết từ request đến transaction và business effect.
3. Fault trigger và timeline được xác nhận bằng evidence.
4. Recovery point và log/replication position được ghi.
5. Post-recovery state được capture trên cùng phạm vi có thể so sánh.
6. Acknowledged write không bị mất ngoài durability/RPO contract.
7. Không có duplicate business effect hoặc quan hệ dữ liệu sai.
8. Pending/unknown outcome được tra cứu hoặc phân loại minh bạch.
9. Artifact có manifest, hash và readback xác minh.
10. RTO/RPO được tính từ timestamp và dữ liệu thực, không suy đoán.
11. Service restored và fully recovered được ghi riêng.
12. Evidence đủ để một người khác tái chạy query và kiểm tra kết luận.

Phân loại:
- **PASS:** baseline và post-state đủ tin cậy; invariant trọng yếu đúng; không có acknowledged write bị mất hoặc duplicate effect ngoài contract; RTO/RPO đạt mục tiêu.
- **FAIL:** có dữ liệu mất, trùng, sai quan hệ hoặc recovery vượt mục tiêu; artifact xác nhận vi phạm.
- **INCONCLUSIVE:** thiếu baseline, snapshot không nhất quán, transaction outcome chưa rõ, artifact hash không khớp hoặc telemetry không đủ để xác định trạng thái.

Bằng chứng tốt không chỉ là một tập file được lưu lại. Nó là chuỗi liên kết có thể kiểm tra từ trạng thái trước sự cố, các thay đổi trong lúc fault, recovery point đến dữ liệu sau phục hồi. Khi nhóm chuẩn bị baseline, transaction inventory, log position, manifest và query đối chiếu trước khi chạy, kết quả reliability test có thể chứng minh cụ thể dữ liệu nào được bảo toàn, dữ liệu nào bị ảnh hưởng và liệu hệ thống đã phục hồi đúng theo RPO/RTO hay chưa.
