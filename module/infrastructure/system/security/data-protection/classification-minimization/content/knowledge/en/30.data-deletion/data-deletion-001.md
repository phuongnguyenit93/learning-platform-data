# Delete record

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **Delete record (xóa bản ghi)** là gì trong vòng đời dữ liệu, khác **ẩn khỏi giao diện, soft delete, hard delete, anonymization, pseudonymization, crypto-erasure, retention expiry** và **xóa bản sao** ở các hệ thống liên quan.
- Xác định **đúng đối tượng và phạm vi xóa** theo subject, tenant, object ID, field, purpose, phiên bản, dữ liệu dẫn xuất và các quan hệ; tránh xóa nhầm record của người khác hoặc chỉ xóa một row trong khi dữ liệu vẫn tồn tại ở nơi khác.
- Phân biệt **yêu cầu xóa từ người dùng**, **xóa định kỳ theo retention**, **xóa vì dữ liệu thu thừa**, **xóa một bản nhập sai**, **xóa sau correction**, và **xóa theo sự cố**, với quyền và điều kiện xử lý khác nhau.
- Thiết kế bước **eligibility decision** dựa trên purpose, retention trigger, nghĩa vụ/hold hợp lệ, business state, phiên bản policy và sự chấp thuận của owner; không hiểu “xóa ngay” là luôn được phép hay có thể thực hiện với mọi bản copy.
- Thiết kế **state machine và deletion job** có authorization, idempotency, audit, retry, tombstone, transactional outbox, CDC và xác minh downstream; hiểu rằng **eventual consistency** không đồng nghĩa đã xóa sạch ngay lúc API trả thành công.
- Áp dụng ví dụ **Spring Boot, SQL, YAML, JSON, Mermaid** để xóa theo tenant/object scope, tránh mass deletion, xử lý khóa ngoại, transaction, index/cache và quy trình propagation.
- Phân tích **log, tracing, search, analytics, queue/DLQ, object storage, export, vendor, test, archive và backup/DR**, kể cả nguy cơ **restore làm hồi sinh dữ liệu đã xóa**.
- Đánh giá khi nào có thể dùng **cryptographic erasure** và những giả định cần chứng minh; không coi xóa key reference, đổi khóa, mã hóa ở DB hoặc xóa row là bảo đảm xóa mọi plaintext/copy.
- Xây dựng **deletion evidence** không lưu lại raw dữ liệu cần xóa, phân biệt quyết định, thực thi, xác minh và ngoại lệ, có owner/risk/retention riêng.
- Kiểm thử cả **happy path, negative path, concurrency, legal hold, partial failure, downstream lag và restore**, hoàn thiện case study, bài thực hành và checklist kỹ thuật.

## 1. Delete record là gì?

**Delete record** là quá trình làm cho một **bản ghi hoặc phần thông tin thuộc phạm vi xác định** không còn tồn tại, không còn khả dụng hoặc không còn được xử lý theo hình thức trước đó, phù hợp với **quyết định vòng đời đã được phép**.

Trong một hệ thống đơn giản, xóa có thể là lệnh `DELETE FROM ... WHERE id = ...`. Nhưng ở hệ thống sản xuất, bản ghi thường liên quan tới:

- Bảng chính, bảng phụ và quan hệ.
- Lịch sử chỉnh sửa, audit và event store.
- Cache, search index, materialized view.
- Queue, retry, dead-letter queue (DLQ), outbox, CDC.
- Data warehouse, BI raw/derived dataset và vector index.
- File export, object storage, email attachment, tài liệu văn phòng.
- Log, APM, tracing, incident evidence và dữ liệu thử nghiệm.
- Backup, snapshot, archive, disaster recovery replica.
- Dữ liệu đã chuyển cho bên nhận hoặc đối tác.

Xóa thành công một row **chỉ chứng minh row đó không còn ở vị trí đã kiểm tra**. Nó không tự chứng minh những bản copy, output dẫn xuất, khóa giải mã và recipient data đã được xử lý.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, xóa bản ghi là một phần của **minimization suốt vòng đời**: chỉ tạo và giữ dữ liệu cần thiết, đúng mục đích, rồi xử lý theo chính sách khi mục đích hoặc điều kiện giữ không còn. Nó liên kết chặt với **classification, data inventory, access control, sharing minimization, retention, masking, encryption, logs, backups và test data**.

> **Nguyên tắc:** Xóa đúng không chỉ là “chạy lệnh DELETE” mà là **quyết định đúng record, đúng điều kiện, đúng phạm vi, truyền quyết định đến các bản sao có liên quan và có bằng chứng trung thực về kết quả**.

### 1.1. Ví dụ ngắn

Một khách yêu cầu xóa địa chỉ giao hàng cũ đã hết nhu cầu. Hệ thống thực hiện:

```sql
DELETE FROM shipping_address
WHERE address_ref = 'ADDR-TEST-007';
```

Lệnh có thể trả `1 row affected`. Nhưng địa chỉ cũ còn trong:

- `shipment_export.csv` trên object storage;
- `OrderCreated` event ở broker;
- search index hỗ trợ tra cứu;
- support ticket đã copy nội dung;
- bản backup và dữ liệu thử nghiệm.

Vì vậy **“đã xóa DB row”** và **“đã xử lý dữ liệu theo phạm vi toàn vòng đời”** là hai tuyên bố khác nhau. Cần xác định những target nào thuộc nghĩa vụ/điều kiện xử lý hiện tại, target nào còn hạn lưu theo ngoại lệ, và việc xóa từng bản sao có thể chứng minh đến đâu.

### 1.2. Mục đích bảo vệ và mục đích nghiệp vụ

Không mọi bản ghi đều được xóa ngay khi có yêu cầu. Có record còn cần cho xử lý giao dịch, đối soát, giải quyết tranh chấp hoặc nghĩa vụ đã xác định. Nhưng sự tồn tại của một mục đích hợp lệ cho **một số trường** không tự cho phép giữ **mọi thông tin trong record** hoặc cấp mọi service quyền đọc.

Ví dụ mã giao dịch có thể còn được phép giữ theo một schedule, còn số điện thoại giao hàng có thể đã hết purpose. Thiết kế nên hỗ trợ **field-level deletion/minimization** thay vì chỉ có hai lựa chọn “giữ cả đơn” hoặc “xóa toàn đơn”.

### 1.3. Delete record có thể là nhiều bước

Một quy trình có thể gồm:

1. **Tiếp nhận và xác minh yêu cầu hoặc trigger**.
2. **Định danh record và các bản liên quan**.
3. **Quyết định eligibility**, giữ hay xóa theo policy.
4. **Cô lập hoặc ngừng xử lý/chi sẻ ngoài mục đích** trong lúc chờ.
5. **Xóa/loại/biến đổi dữ liệu** ở source.
6. **Truyền tác động** tới cache, index, event consumers, export và recipients.
7. **Reconcile backup/restore**, xử lý dữ liệu được phục hồi.
8. **Kiểm chứng và audit**, nêu rõ target đã hoàn thành, pending, ngoại lệ và giới hạn.

Không phải mọi bước đều áp cho mọi dữ liệu. Nhưng một quy trình thiếu **scope, ownership và evidence** dễ tạo ra tình huống xóa nhầm hoặc tuyên bố quá mức.

## 2. Phân biệt các hình thức “xóa”

| Thuật ngữ | Thực chất | Lợi ích | Giới hạn quan trọng |
|---|---|---|---|
| **Hard delete** | Loại row/object khỏi logical storage | Không còn truy vấn được từ bảng/vùng nguồn | MVCC, WAL, replicas, backups, copies vẫn có thể chứa dữ liệu |
| **Soft delete** | Đánh dấu `deleted_at`/`is_deleted` | Dễ rollback và giữ referential history | **Dữ liệu vẫn còn**, có thể bị đọc qua query thiếu filter |
| **Tombstone** | Marker cho biết object đã bị xóa/không được tái tạo | Truyền deletion qua event/CDC/replay | Marker cần version, scope, lifecycle và không phải plaintext deletion |
| **Anonymization** | Biến đổi để không còn khả năng nhận diện theo đánh giá thích hợp | Có thể giữ một số giá trị thống kê | Khó chứng minh với dữ liệu liên kết; không gọi mọi masking là anonymous |
| **Pseudonymization** | Thay định danh bằng token/mã có thể liên kết hoặc tái nhận diện khi có thông tin bổ sung | Giảm tiếp xúc với định danh trực tiếp | Thường **không phải xóa**; mapping/key có thể cho tái nhận diện |
| **Masking** | Che một phần khi xem/trả dữ liệu | Giảm lộ ở UI/report | Plaintext có thể còn trong DB, log, cache |
| **Crypto-erasure** | Làm key cần thiết để giải mã không còn khả dụng/được hủy dưới giả định chặt | Hữu ích khi ciphertext phân tán và key scope phù hợp | Phải chứng minh không còn key/plaintext copy; dễ ảnh hưởng record khác |
| **Retention expiry** | Đạt mốc dữ liệu đủ điều kiện xử lý theo policy | Tạo trigger quản trị | Không tự là lệnh xóa và có thể có hold/exception |
| **Access revocation** | Thu quyền đọc/decrypt/nhận dữ liệu | Giảm khả năng sử dụng về sau | Không xóa ciphertext, plaintext đã tải hoặc backup |
| **Archive** | Chuyển record sang vùng lưu dài hạn | Có thể phù hợp nghĩa vụ/nhu cầu | Không phải xóa; quyền/retention vẫn phải quản trị |
| **Physical media sanitization** | Loại dữ liệu khỏi thiết bị/media theo cơ chế thích hợp | Hữu ích khi loại bỏ thiết bị | Không thay deletion của object trên nhiều hệ thống |

### 2.1. Hard delete không luôn xóa ngay các bytes vật lý

Cơ sở dữ liệu có thể dùng **MVCC**, transaction logs, write-ahead log, replication hoặc snapshot; sau lệnh `DELETE`, bytes có thể còn trong storage cho tới khi được thu hồi/ghi đè/loại theo cơ chế của nền tảng.

Không tự kết luận `DELETE 1` đồng nghĩa **mọi block vật lý đã được ghi đè an toàn**. Đánh giá mục tiêu xóa theo threat model, storage engine và quy trình sao lưu/phục hồi.

### 2.2. Soft delete không thay deletion thực sự

`is_deleted=true` có thể hữu ích khi cần khoảng khôi phục hoặc business workflow, nhưng:

- Admin/SQL/backup vẫn có thể truy cập dữ liệu.
- Index, search, cache, export, analytics có thể bỏ qua flag.
- Foreign key/reference và event history vẫn giữ field.
- Nếu retention đã hết và không có ngoại lệ hợp lệ, chỉ giữ mãi soft-deleted data không đạt mục tiêu minimization.

Cần có **lịch hard deletion hoặc phương án xử lý dữ liệu thỏa chính sách** sau khi hết điều kiện giữ.

### 2.3. Masking/pseudonymization khác xóa

Trả `***-***-1234` trong API chỉ mask phần hiển thị. Xóa thật phải xác định nơi chứa phone gốc và mapping. Một `hash(email)` có thể vẫn dễ tra cứu hoặc liên kết nên không tự xem là anonymous.

### 2.4. Khi nào nên chọn loại nào?

- Xóa một draft nhập nhầm, không còn purpose: thường cần **xóa dữ liệu và mọi bản copy cần xử lý**.
- Hủy một giao dịch đang xử lý: cần **đúng business state**; có thể xóa field thừa nhưng giữ chứng từ cần thiết.
- Chấm dứt một tài khoản: có thể cần **deactivate ngay**, sau đó xử lý các record theo schedule/hold và recipients.
- Dữ liệu lịch sử trong backup: có thể áp **backup retention kết hợp restore reconciliation** nếu không sửa trực tiếp từng snapshot được; phải mô tả rõ giới hạn.
- Dữ liệu cần giữ để chứng minh hành động xóa: lưu **metadata audit tối thiểu**, không tái lưu full payload.

## 3. Các trigger của Delete record

| Trigger | Ví dụ | Cần xác minh |
|---|---|---|
| **User-initiated deletion request** | Yêu cầu xóa địa chỉ cũ | Identity, scope, record ownership, policy |
| **Retention expiry** | Dữ liệu giao hàng không còn cần sau mốc đã duyệt | Trigger/time, schedule version, hold |
| **Purpose completion** | Hoàn tất quy trình giao hàng/case | Những purpose khác còn hợp lệ không |
| **Data correction** | Bản ghi cũ sai, cần loại hoặc thay | Chỉ xóa oldValue nào, giữ evidence nào |
| **Overcollection remediation** | Phát hiện form thu ngày sinh không cần | Nguồn nào đã sao chép field thừa |
| **Revocation/withdrawal** | Thay đổi trạng thái quyền hoặc preference có hiệu lực | Phạm vi và điều kiện xử lý áp dụng |
| **Account closure** | Khách đóng tài khoản | Gắn record với account/transactions, exceptions |
| **Security incident** | Dữ liệu bị copy vào log/warehouse sai | Containment, ảnh hưởng và bản sao trước đó |
| **Contract/vendor offboarding** | Ngừng chia sẻ với một recipient | Bản bên nhận đã nhận, onward sharing |
| **Application retirement** | Xóa dataset khi hệ thống ngừng dùng | Backup, archive, owner, chứng minh migration |
| **Test cleanup** | Xóa synthetic run hoặc production-derived fixture | Phân biệt synthetic và data thật; môi trường |
| **Tenant offboarding** | Loại dữ liệu thuộc một tenant | Multi-tenant isolation, shared tables, downstream copies |

Một trigger **chưa đủ để ra quyết định xóa**. Cần áp **eligibility rules** cùng phiên bản policy, owner, hold, data subject scope, transaction state và điều kiện lưu khác.

### 3.1. Không suy retention chỉ từ created_at

Ví dụ một đơn tạo ngày 1 nhưng giao xong ngày 7. Policy có thể tính retention từ **delivery completion** hoặc thời điểm khác. Không hardcode `DELETE WHERE created_at < NOW() - INTERVAL '30 days'` khi trigger có thể không phải ngày tạo.

### 3.2. Xóa theo yêu cầu và xóa định kỳ có mức xác minh khác nhau

- **Yêu cầu từ cá nhân**: xác thực người yêu cầu, quyền đối với record và giới hạn disclosure.
- **Job định kỳ**: chạy với service identity có scope, policy version, danh sách target có thể kiểm chứng và cơ chế an toàn chống mass delete.
- **Xử lý sự cố**: có thể cần cô lập và khắc phục nhanh nhưng vẫn phải biết target, evidence và hold nếu liên quan.

Không cho job retention dùng superuser với câu lệnh không có guard chỉ vì “chạy nội bộ”.

## 4. Xác định đúng record và phạm vi dữ liệu

### 4.1. Record identity không phải luôn một ID

Một khách có thể có:

- `customer_ref`;
- nhiều `shipping_address_ref`;
- `shipment_ref` và `order_ref`;
- support case, export object, cache keys;
- token/pseudonym của analytics;
- các bản ghi do đối tác tạo;
- một hoặc nhiều mapping identity.

Delete request có thể chỉ nhắm **một địa chỉ** chứ không nhắm cả account. Nếu ánh xạ từ subject tới record sai, có thể xóa nhầm dữ liệu của người khác.

### 4.2. Các chiều scoping

| Chiều | Câu hỏi | Cách hạn sai sót |
|---|---|---|
| **Tenant** | Record thuộc tenant nào? | Server-resolved tenant, row-level auth |
| **Subject** | Dữ liệu thuộc/đề cập ai? | Identity/subject mapping có quyền |
| **Object** | Xóa toàn entity hay một record con? | Explicit object reference |
| **Field** | Xóa phone, address hay cả row? | Field-level contract, data map |
| **Purpose** | Bản copy cho purpose nào đã hết? | Purpose registry, không xóa nhầm dữ liệu cần hợp lệ |
| **Version** | Row/field hiện đã được sửa chưa? | Optimistic locking, policy/version checks |
| **Recipient** | Bản nào đã chia sẻ với ai? | Export/recipient inventory |
| **Time** | Có dữ liệu được tạo sau request không? | Watermark/ongoing processing controls |
| **Derived** | Tính lại output, xóa token, aggregation? | Provenance và khả năng liên kết |
| **Hold** | Có lệnh giữ hợp lệ ở phạm vi nào? | Authorized hold registry |
| **Copy** | Cache, index, logs, backups và vendor nào? | Data map/copy inventory |

### 4.3. Không sử dụng email/phone làm khóa xóa duy nhất

Email, số điện thoại có thể đổi, dùng chung, bị normalization khác nhau hoặc tồn tại trong nhiều tenant. Một truy vấn kiểu:

```sql
-- Ví dụ nguy hiểm: xóa dựa vào giá trị không đủ scope.
DELETE FROM customer_contact WHERE email = :email;
```

có thể ảnh hưởng record của tenant khác hoặc người khác. Ưu tiên **opaque record refs, tenant predicate, quyền theo object/subject và version**; khi cần tra cứu bằng identifier, phải xác minh mối liên hệ và scope.

### 4.4. Không xóa nhầm records liên quan đến người khác

Một đơn hàng gồm người đặt và người nhận khác nhau. Yêu cầu xóa địa chỉ người nhận không mặc định cho phép xóa toàn bộ giao dịch do người đặt sở hữu.

Đây là bài toán **multi-subject data**. Cần phân loại field/record theo subject và purpose, có phương án minimization cục bộ và xử lý quan hệ thay vì cascade vô điều kiện.

### 4.5. Đánh dấu vùng dữ liệu mới phát sinh khi đang xóa

Nếu một service tiếp tục nhận event tạo bản copy contact trong lúc deletion chạy, có thể xảy ra **race**: xóa cache xong, consumer cũ lại ghi cache. Nên có **deletion state/tombstone hoặc deny-processing gate** và event ordering để ngăn tái tạo ngoài policy.

## 5. Quyết định eligibility: xóa, giữ có giới hạn hay chờ

Delete record là một **quyết định quản trị**, không chỉ là hành động database.

### 5.1. Đầu vào cho eligibility

- Record/field/subject/tenant đã được xác minh.
- Purpose và loại dữ liệu.
- Classification/sensitivity.
- Retention trigger, schedule và phiên bản.
- Business status (active order, fulfilled shipment, open case).
- Legal/regulatory/contractual hold nếu có và đã được duyệt đúng scope.
- Source/copy inventory.
- Actor/job có quyền yêu cầu xóa.
- Quá trình correction/deletion khác đang chạy.
- Recipient restrictions hoặc nghĩa vụ downstream.

### 5.2. Decision matrix mẫu

| Tình huống | Quyết định cần xem xét | Giải thích |
|---|---|---|
| Draft test không có dữ liệu thật, hết TTL | Delete | Không còn purpose giữ |
| Địa chỉ phụ đã hết nhu cầu, không có hold | Delete field/record và liên quan | Giảm dữ liệu nguyên bản |
| Đơn đang giao cần địa chỉ | Defer/restrict theo workflow | Xóa ngay có thể phá mục đích đang thực hiện |
| Mã giao dịch còn phải giữ, contact đã hết purpose | Partial delete / separate retention | Không giữ toàn record vì một field còn cần |
| Có hold được duyệt chỉ cho transaction evidence | Retain đúng scope của hold | Không mở rộng hold ra mọi contact |
| Record bị tạo sai tenant | Incident/correction + delete theo owner | Kiểm tra đã chia sẻ sai trước đó |
| Vendor offboarding | Stop sharing + downstream request | Xóa nguồn không tự xóa bản đã nhận |
| Backup không thể sửa từng snapshot | Retention/restore reconciliation đã review | Không báo “đã xóa mọi backup” ngay |
| Yêu cầu không xác thực được subject | Verify, không execute | Ngăn xóa trái phép |
| Job phát hiện target count vượt ngưỡng | Pause/review | Tránh mass delete do lỗi filter |

### 5.3. Legal hold không phải cờ do client gửi

Một input `legal_hold=true` hoặc `retain_forever` không tạo thẩm quyền. Hold cần nguồn có quyền, lý do, phạm vi, thời điểm, owner, review và release path. Cũng không tự cho rằng “đang có hold” nghĩa giữ **mọi field nhạy cảm** nếu hold chỉ áp trên một tập evidence.

### 5.4. Không hứa thời hạn pháp lý cố định

Các nghĩa vụ xử lý yêu cầu xóa, retention và ngoại lệ phụ thuộc khu vực pháp lý, vai trò và bối cảnh. Bài này không đưa ra hạn ngày mang tính phổ quát. Hệ thống cần dùng **policy registry có thẩm quyền** và quá trình review, không hardcode một deadline giống nhau cho mọi loại dữ liệu.

### 5.5. Deletion decision có thể là nhiều quyết định cho từng field

Ví dụ:

```text
Order #O-TEST-08:
  order_ref                 → retain as required by approved schedule
  transaction_ref           → retain within payment purpose
  recipient_phone           → delete when shipping purpose ends
  delivery_note             → delete when no longer needed
  support_case_metadata     → separately assess by case/retention
  BI weekly delivery count  → separately assess re-identification risk
```

Không dùng `DELETE entire order` nếu sẽ làm mất dữ liệu còn cần hợp lệ; cũng không dùng `retain entire order` để tránh thiết kế selective deletion.

## 6. State machine của một yêu cầu xóa

Một deletion workflow cần trạng thái **có ngữ nghĩa thực tế** và có thể phục hồi khi lỗi.

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> IDENTITY_VERIFIED: requester/target verified
    RECEIVED --> REJECTED: unauthorized/invalid
    IDENTITY_VERIFIED --> ELIGIBILITY_REVIEW
    ELIGIBILITY_REVIEW --> BLOCKED_BY_HOLD: authorized hold
    ELIGIBILITY_REVIEW --> DEFERRED: active valid purpose
    ELIGIBILITY_REVIEW --> APPROVED: eligible scope
    APPROVED --> PREPARING
    PREPARING --> SOURCE_DELETING
    SOURCE_DELETING --> DOWNSTREAM_PENDING
    DOWNSTREAM_PENDING --> VERIFYING
    VERIFYING --> COMPLETED: required targets verified
    VERIFYING --> PARTIAL: outstanding/unknown targets
    PARTIAL --> DOWNSTREAM_PENDING: retry/remediation
    BLOCKED_BY_HOLD --> ELIGIBILITY_REVIEW: hold released
    DEFERRED --> ELIGIBILITY_REVIEW: trigger reached
    REJECTED --> [*]
    COMPLETED --> [*]
```

### 6.1. Phân biệt decision, execution và verification

- `APPROVED`: đã đủ điều kiện/xác nhận scope, **chưa xóa**.
- `SOURCE_DELETED`: đã xóa tại source theo kiểm chứng, **chưa hoàn tất bản sao**.
- `DOWNSTREAM_PENDING`: các target có job/ack, chưa đủ xác minh.
- `PARTIAL`: một số nơi thành công, một số lỗi/không xác nhận.
- `COMPLETED`: đạt **tiêu chí hoàn thành đã nêu trước** cho target trong phạm vi, có evidence.
- `REJECTED` hoặc `DEFERRED`: không được tự báo như “đã xóa thành công”.

### 6.2. Giới hạn của COMPLETED

**COMPLETED không có nghĩa xóa tuyệt đối mọi byte trong vũ trụ.** Báo cáo phải nêu:

- Targets nằm trong phạm vi và cách xác minh.
- Các nơi xử lý gián tiếp (backup/DR) theo schedule/reconciliation.
- Bản copies ở bên nhận nào có xác nhận nào.
- Hold/exception hợp lệ và trạng thái.
- Những gaps hoặc unknown chưa đủ bằng chứng.

### 6.3. Deletion job ID riêng và idempotent

Một deletion request có thể dẫn tới nhiều target actions. Đặt `deletion_job_ref` opaque, có `object_ref`/`tenant_ref`/`scope_ref`/`policy_version` và **idempotency** để retry không tạo side effects ngoài ý muốn.

Không dùng phone/email làm primary key cho job hoặc metrics labels.

## 7. Kiến trúc Delete record theo boundary

```mermaid
flowchart TD
    R[User/Retention/Incident Trigger] --> A[Authenticated Deletion API]
    A --> B[Subject/tenant/object verification]
    B --> C[Eligibility + Hold + Retention Policy]
    C -->|Approved| D[Deletion Orchestrator]
    C -->|Deferred/Restricted| H[(Policy Decision Metadata)]
    D --> T[Source DB transaction + deletion marker]
    T --> O[(Transactional outbox)]
    O --> Q[Event broker / CDC]
    Q --> X[Cache invalidation]
    Q --> S[Search/index removal]
    Q --> W[Warehouse/derived data review]
    Q --> F[Object exports / file stores]
    Q --> V[Recipient/vendor workflow]
    D --> BAK[Backup/DR restore reconciliation]
    X --> Z[Status/Ack registry]
    S --> Z
    W --> Z
    F --> Z
    V --> Z
    BAK --> Z
    Z --> P[Verification + residual risk]
    P --> E[(Minimized deletion audit)]
    D --> E
```

Sơ đồ là **kiến trúc tham khảo**. Không phải mọi target đều có API xóa từng record. Một số backup dùng cơ chế retention/restore reconciliation; một số recipient chỉ cung cấp bằng chứng theo hợp đồng; một số derived aggregate có thể không cần xử lý nếu đã được đánh giá phù hợp. Những giới hạn phải được **nêu rõ**, không che bằng một event “deleted”.

### 7.1. Source of truth cho yêu cầu xóa

Cần một nơi quản trị trạng thái job và scope, ví dụ deletion registry:

- `job_ref`, `object_ref`, `tenant_ref` (opaque).
- `policy_ref`, `policy_version`, `trigger_ref`.
- `authorized_decision`, `deletion_scope`.
- `created_at`, `effective_at` và deadline nếu có policy.
- `target_ref`, `target_state`, `attempt_count`, `verified_at`.
- `hold_ref` nếu có và đã được xác minh.
- `final_status`, `unresolved_gaps` và closure approver.

Không lưu **raw address, phone, full entity, wrapped DEK hoặc client secret** trong deletion registry; việc audit xóa không được trở thành một database khách hàng thứ hai.

### 7.2. Cần target inventory thực tế

```text
source DB
   ├── relational child tables
   ├── cache / session
   ├── search / indexes
   ├── event broker / outbox / DLQ
   ├── data warehouse / BI raw
   ├── derived outputs / embeddings
   ├── object storage / export
   ├── email / support cases / logs
   ├── partner / vendor
   ├── staging / test copies
   └── snapshot / backup / DR
```

Đây là checklist rà soát, không có nghĩa phải xóa một aggregate đã thực sự được đánh giá không còn liên kết với subject bằng cùng chiến lược raw data. Quyết định cần **phân loại target**, đúng scope và khả năng kỹ thuật.

## 8. API Delete record an toàn

### 8.1. API ở boundary

Ví dụ:

```http
DELETE /api/tenants/{tenantRef}/shipping-addresses/{addressRef}
Authorization: Bearer <token>
If-Match: "<row-version-if-used>"
Idempotency-Key: <opaque-request-key>
```

Đây là **ví dụ giao thức**, không phải lệnh thật. Một API cần xác thực, kiểm tra object/tenant và semantics của `DELETE` hoặc `POST /deletion-requests` theo hợp đồng.

Trên request nhạy cảm, có thể chọn **tạo deletion job bất đồng bộ** và trả một opaque `job_ref` để query trạng thái. Không nhất thiết xóa tức thời trong HTTP request nếu downstream nhiều hệ.

### 8.2. Trả đúng trạng thái

| Tình huống | Hướng phản hồi thiết kế | Cảnh báo |
|---|---|---|
| Request tạo job hợp lệ | `202 Accepted` + job reference | Chỉ nghĩa đã nhận xử lý |
| Xóa source đồng bộ hoàn tất | `204 No Content` nếu phù hợp contract | Không tự bao gồm downstream |
| Job đang xử lý | `PENDING`/`IN_PROGRESS` | Không ghi COMPLETED |
| Không được phép | Từ chối an toàn (ví dụ 403) | Không lộ tồn tại record ngoài quyền |
| Record không thấy | Contract phải định nghĩa idempotent 404/204 | Tránh existence oracle cross-tenant |
| Retention/hold | `DEFERRED` hoặc trạng thái hạn quyền | Không tiết lộ chi tiết hold nhạy cảm |
| Một số target chưa xử lý | `PARTIAL`/`PENDING_RETRY` | Nêu target class, không đưa raw dữ liệu |
| Source đã xóa, job duplicate | Trả trạng thái nhất quán theo scope | Không phát event không giới hạn |
| Conflict với version mới | `409`/`412` theo contract | Không xóa record đã sửa sau xác nhận scope |

Mã HTTP cụ thể phụ thuộc API design; `204` không nên được diễn giải như một chứng chỉ xóa toàn bộ hệ sinh thái.

### 8.3. Không tin tenant hoặc target chỉ từ URL

Một URL `/tenants/tenant-b/addresses/...` không chứng minh caller được quyền với tenant B. Backend phải resolve principal/tenant/object ownership và purpose, không dùng client-provided claims như `is_admin`, `delete_all=true` hoặc `legal_hold=false` để bypass.

### 8.4. Chống mass assignment và mass deletion

Không chấp nhận body:

```json
{
  "tenant_ref": "ANY",
  "object_ref": "*",
  "ignore_legal_hold": true,
  "include_all_related_data": true,
  "force_delete": true
}
```

mà không có policy/authority riêng. API xóa bulk phải có phạm vi đã duyệt, dry-run/row count, giới hạn batch, review khi vượt ngưỡng và audit riêng; không tương đương endpoint xóa một record.

### 8.5. Không đặt dữ liệu cá nhân trong URL/log

Đường dẫn theo email hoặc phone có thể bị ghi ở gateway/access logs, APM và history. Ưu tiên opaque IDs và log metadata. Không phản hồi full record đã xóa chỉ để user kiểm tra, trừ trường hợp thật sự cần và đã phân quyền.

## 9. Spring Boot: xử lý xóa theo tenant/object có kiểm soát

Các ví dụ dưới đây là **pseudocode gần Java/Spring Boot**: minh họa trách nhiệm kiểm tra, transaction, outbox và metadata. Chúng **không phải một ứng dụng đầy đủ có thể biên dịch ngay**: các repository, authorization services, policy registry và types phải được triển khai, kiểm thử và review.

### 9.1. Controller nhận object reference

```java
@RestController
@RequestMapping("/api/shipping-addresses")
final class ShippingAddressDeletionController {
    private final AddressDeletionService service;

    ShippingAddressDeletionController(AddressDeletionService service) {
        this.service = service;
    }

    @DeleteMapping("/{addressRef}")
    ResponseEntity<DeletionRequestView> requestDelete(
            @PathVariable String addressRef,
            Authentication authentication,
            @RequestHeader(value = "Idempotency-Key",
                           required = false) String requestKey) {
        // TrustedActorResolver lấy identity từ Spring Security.
        AuthenticatedActor actor = trustedActorResolver.resolve(authentication);
        DeletionRequestView view = service.requestDelete(
            actor, addressRef, requestKey);
        return ResponseEntity.accepted().body(view);
    }
}
```

API trả `202` bởi vì có thể còn target downstream. `addressRef` là opaque ID; không được log full request/body. Không sử dụng `@DeleteMapping` làm lý do bỏ qua purpose/hold/retention checks.

### 9.2. Service có eligibility trước khi xóa

```java
// Pseudocode: collaborator classes và domain types cần tự định nghĩa.
public DeletionRequestView requestDelete(
        AuthenticatedActor actor,
        String addressRef,
        String requestKey) {

    VerifiedRecordScope scope = authorization.requireDeleteAccess(
        actor, "shipping_address", addressRef);

    DeletionDecision decision = eligibilityPolicy.evaluate(
        scope.tenantRef(),
        scope.objectRef(),
        scope.dataCategories(),
        scope.purposeRefs(),
        scope.retentionPolicyRef()
    );

    if (!decision.isApproved()) {
        deletionAudit.recordDecisionMetadata(
            actor.actorRef(), scope.objectRef(),
            decision.code(), decision.policyVersion()
        );
        return DeletionRequestView.fromDecision(decision);
    }

    return deletionJobService.createIdempotentJob(
        actor.actorRef(),
        scope,
        decision.approvedScope(),
        decision.policyVersion(),
        requestKey
    );
}
```

**Quan trọng:** không tự tạo `APPROVED` vì người dùng có quyền đọc. Cần quyền **delete** và điều kiện lifecycle. Nếu business source thay đổi giữa `evaluate` và `execute`, phải xác minh lại tại transaction boundary hoặc dùng version/precondition.

### 9.3. Xóa ở source và phát marker qua outbox

```java
@Transactional
public SourceDeletionResult executeSourceDeletion(DeletionJob job) {
    // Verify job scope + policy version + allowed state + hold again
    // at the transaction boundary.
    DeletionScope scope = deletionGuard.requireExecutable(job);

    // Lock or use compare-and-swap to avoid deleting a changed record.
    LockedAddress row = addressRepository.lockByTenantAndRef(
        scope.tenantRef(), scope.objectRef());

    if (row == null) {
        return SourceDeletionResult.alreadyAbsent(job.jobRef());
    }

    deletionGuard.requireSameVersionAndScope(scope, row);

    // Remove only fields/rows covered by the deletion decision;
    // evaluate relational dependencies before implementation.
    int affected = addressRepository.deleteExact(
        scope.tenantRef(), scope.objectRef(), row.version());

    if (affected != 1) {
        throw new ConcurrentModificationException("Deletion scope changed");
    }

    deletionMarkerRepository.upsertVersionedTombstone(
        scope.tenantRef(), scope.objectRef(),
        job.jobRef(), scope.deletionVersion());

    outboxRepository.insertMetadataEvent(
        "DataRecordDeleted",
        job.jobRef(), scope.tenantRef(),
        scope.objectRef(), scope.deletionVersion());

    return SourceDeletionResult.deleted(job.jobRef());
}
```

Một implementation thật cần:

- `@Transactional` thực sự bao bọc repository/marker/outbox trong cùng database transaction nếu chọn thiết kế này.
- Bảo đảm **idempotency/unique constraints** cho marker và outbox, tránh duplicate job hoặc marker conflict.
- Không ghi “SUCCESS” vào external audit sink trước commit mà không có cơ chế bù/trạng thái phù hợp.
- Không gửi full row/address/phone vào tombstone hoặc outbox.
- Không xóa nhầm các child records thuộc giao dịch/subject khác.
- Không tự coi `affected = 0` là success nếu nguyên nhân là sai tenant hoặc version.
- Tránh lộ record existence ra caller không có quyền.
- Có kế hoạch xử lý transaction timeout, publisher retry và target failures.

### 9.4. Security ở repository là defense in depth

Một repository nên có predicate **tenant + object + version** hoặc cơ chế cô lập tương đương, không chỉ `DELETE BY id` nếu ID có thể được tham chiếu qua nhiều tenant.

Không rely solely on `securityService.check(...)` rồi xóa bằng lệnh unscoped nếu data permissions có thể thay đổi hoặc race xảy ra. Kiểm tra cả DB constraints/RLS theo kiến trúc.

### 9.5. Vì sao không tự động cascade mọi quan hệ?

Một `Shipment` có thể tham chiếu:

- Địa chỉ người nhận.
- Payment transaction metadata.
- Carrier assignment.
- Support case.
- Audit references.

Nếu cấu hình `CascadeType.REMOVE` trên mọi quan hệ, xóa địa chỉ có thể xóa nhầm transaction hoặc support case còn cần. Định nghĩa ownership và lifecycle cho từng entity, test cascade FK trước khi bật.

### 9.6. Xóa trong Spring không phải “đã xóa mọi bản”

Sau khi transaction commit, search index, cache, analytic sink, object exports, backups và đối tác có thể còn dữ liệu. Controller cần phản ánh **trạng thái orchestrator**, không hứa hoàn tất downstream ngay.

## 10. SQL: xóa đúng record và kiểm soát ràng buộc

### 10.1. Delete với tenant/object guard

```sql
-- PostgreSQL-style, minh họa logic.
DELETE FROM shipping_address
WHERE tenant_ref = :verified_tenant_ref
  AND address_ref = :verified_address_ref
  AND row_version = :expected_row_version
RETURNING address_ref;
```

`verified_tenant_ref` phải đến từ context server đã xác thực. Với một DBMS không hỗ trợ `RETURNING`, cần dùng cách đếm affected rows/transaction phù hợp. Không dùng tham số do client khai là tenant đã xác minh.

### 10.2. Cảnh báo DELETE không có WHERE

```sql
-- TUYỆT ĐỐI KHÔNG dùng trong workflow xóa một record.
DELETE FROM shipping_address;
```

Với bulk cleanup theo policy, cần allowlist target, giới hạn batch, transaction, snapshot/copy inventory, dry-run và approval; không mở quyền một record sang entire table.

### 10.3. Khóa ngoại và dữ liệu phụ thuộc

| Quan hệ | Ví dụ | Quyết định cần review |
|---|---|---|
| **Owned child** | Draft note chỉ thuộc một địa chỉ | Có thể xóa cùng parent nếu đủ điều kiện |
| **Shared reference** | Address linked từ nhiều shipments | Không cascade nếu shipments còn hợp lệ |
| **Transaction evidence** | Payment ref liên quan order | Retention riêng, chỉ xóa contact có thể |
| **Audit trail** | Event về hành động xóa/sửa | Metadata tối thiểu, quyền và lifecycle riêng |
| **Search projection** | Index chứa phone/address | Xóa/invalidate theo object scope |
| **Attachment** | File chứa scan hoặc hướng dẫn giao | Có object key và version/lifecycle riêng |
| **Derived aggregate** | Tổng đơn theo tuần | Đánh giá tính nhận diện và mục đích |
| **Subject mapping** | Token↔identity | Mapping deletion có thể cần khác source row |

**Không gắn một mệnh lệnh `ON DELETE CASCADE` cho mọi foreign key** mà chưa xác minh data ownership và retention.

### 10.4. Soft delete có thể cần giai đoạn riêng

```sql
UPDATE shipping_address
SET lifecycle_state = 'PENDING_DELETION',
    deletion_job_ref = :verified_job_ref,
    row_version = row_version + 1
WHERE tenant_ref = :verified_tenant_ref
  AND address_ref = :verified_address_ref
  AND lifecycle_state = 'ACTIVE'
  AND row_version = :expected_version;
```

Đây là **trạng thái nghiệp vụ trung gian**, không chứng minh dữ liệu đã biến mất. Cần khóa các luồng đọc/xuất không được phép trong lúc `PENDING_DELETION`, rồi thực hiện xóa thực tế đúng chính sách.

### 10.5. Không lưu oldValue vào bảng audit xóa

```sql
-- Định dạng metadata minh họa; dùng types phù hợp nền tảng.
CREATE TABLE deletion_job (
    job_ref                VARCHAR(128) PRIMARY KEY,
    tenant_ref             VARCHAR(128) NOT NULL,
    object_ref             VARCHAR(128) NOT NULL,
    scope_ref              VARCHAR(128) NOT NULL,
    policy_ref             VARCHAR(128) NOT NULL,
    policy_version         VARCHAR(64) NOT NULL,
    state                  VARCHAR(40) NOT NULL,
    requested_at           TIMESTAMP NOT NULL,
    verified_at            TIMESTAMP,
    outcome_code           VARCHAR(64)
);

CREATE TABLE deletion_target_status (
    job_ref                VARCHAR(128) NOT NULL,
    target_ref             VARCHAR(128) NOT NULL,
    state                  VARCHAR(40) NOT NULL,
    attempt_count          INTEGER NOT NULL DEFAULT 0,
    last_outcome_code      VARCHAR(64),
    verified_at            TIMESTAMP,
    PRIMARY KEY (job_ref, target_ref)
);
```

Các IDs vẫn có thể liên kết người/dữ liệu nếu mapping còn; cần classification, IAM, retention. Không thêm `old_phone`, `old_address` hoặc `full_json_snapshot` vào bảng này như một “bằng chứng xóa”.

### 10.6. Vacuum/compaction không phải một API bảo đảm erasure tức thời

Một số DB có background cleanup, compaction, snapshots hoặc WAL. Việc chạy vacuum/compaction không tự làm mọi bản copy/backups, exports và storage blocks không thể phục hồi. Các yêu cầu **physical sanitization** phải được đánh giá riêng theo engine và threat model, không hứa từ SQL transaction.

## 11. Soft delete: khi nào dùng, khi nào không đủ?

### 11.1. Lợi ích có điều kiện

Soft delete có thể hỗ trợ:

- Một khoảng xác minh trước hard delete.
- Khôi phục nếu thao tác nhầm khi còn hợp lệ.
- Ngăn hiển thị trong workflow đang chuyển trạng thái.
- Giữ reference để tránh replay/resurrection.
- Điều phối xóa bất đồng bộ nhiều target.

Nhưng **soft delete không tự là final deletion**. Nó còn dữ liệu trong DB và có thể còn accessible bởi admin, SQL, ORM, backup hay code không filter.

### 11.2. Những lỗi phổ biến

```java
// Query không filter deleted status có thể vô tình trả dữ liệu.
List<ShippingAddress> all = repository.findAll();
```

Nếu hệ có soft delete, repository và mọi read path (reporting, admin, export, background job, security search) cần thực thi state/authorization. Không chỉ thêm `@Where` vào ORM mà bỏ qua native SQL, analytics, materialized views.

### 11.3. Khi nào hard delete?

Khi đủ điều kiện theo policy, có thể dùng hard delete, field overwrite/removal, tách bản ghi hoặc biện pháp xử lý khác phù hợp. Quyết định tùy FK, event-sourcing, audit nghĩa vụ, backup và khả năng phục hồi.

Một lớp soft delete lâu dài không thể được dùng để né requirement delete khi nguyên nhân giữ không còn.

### 11.4. Đừng “khôi phục từ soft delete” trái quyền

Ngay cả khi row còn, quyền và purpose có thể đã thay đổi. Một thao tác restore phải **xác minh lại** request, actor, legal/retention eligibility và downstream consequences. Không cho một endpoint admin click “undelete” và mở lại mọi record đã đủ điều kiện xóa.

## 12. Tombstone, event ordering và ngăn dữ liệu hồi sinh

### 12.1. Tombstone là gì?

Một **tombstone** là marker thể hiện một object/key đã bị xóa hoặc không còn được tái tạo. Trong event streams/CDC, nó giúp các consumer biết rằng bản đọc/được cache trước đó phải bị loại hoặc ngừng dùng.

Ví dụ event metadata:

```json
{
  "event_id": "EVT-TEST-DEL-001",
  "event_type": "DataRecordDeleted",
  "schema_version": 2,
  "tenant_ref": "TENANT-TEST-A",
  "asset_ref": "orders.shipping_address",
  "object_ref": "ADDR-TEST-007",
  "deletion_ref": "DEL-TEST-009",
  "deletion_version": 12,
  "policy_ref": "shipping-address-retention-v3",
  "occurred_at": "2026-11-30T08:40:00Z"
}
```

Các giá trị chỉ minh họa. Event **không chứa phone, address hoặc full deleted row**. Một tombstone vẫn có thể liên kết subject; cần IAM, retention và access scope.

### 12.2. Không tái tạo dữ liệu từ event cũ

Giả sử:

```text
t1: AddressCreated(version=10)
t2: AddressUpdated(version=11)
t3: AddressDeleted(version=12)
t4: một consumer replay AddressCreated(version=10)
```

Nếu consumer chấp nhận event ở t4 mà không đối chiếu deletion watermark, nó có thể **hồi sinh bản ghi đã xóa**.

Consumer cần thiết kế **version/order checking, tombstone lifecycle, deduplication và policy reconciliation**. Tên hành động `Created` trong event không cho phép bỏ qua deletion state mới hơn.

### 12.3. Tombstone retention có trade-off

Giữ tombstone mãi có thể tạo metadata subject-level lâu dài; xóa tombstone quá sớm có thể cho phép replay dữ liệu cũ từ archive. Cần cân bằng:

- Replay horizon của event/backup.
- Nơi còn data cũ có thể quay lại.
- Thiết kế version/watermark ở trung tâm.
- Khả năng giảm subject refs mà vẫn chống tái tạo.
- Retention và access policy của tombstone.

Không có một mốc ngày phổ quát cho tombstone. Thiết kế cần biết **bao lâu dữ liệu cũ còn có khả năng được nạp lại**.

### 12.4. Delete event không đồng nghĩa target đã xóa

Publisher đưa `DataRecordDeleted` vào Kafka, nhưng consumer có thể đang offline, DLQ bị backlog hoặc adapter bị lỗi. Trạng thái global phải tính **target acknowledgements/evidence**, không chỉ sự kiện đã publish.

## 13. Idempotency, retry và concurrency của deletion jobs

### 13.1. Vì sao deletion cần idempotency?

- User bấm xóa hai lần.
- Client timeout và gửi lại.
- Retention scheduler chạy lại cùng batch.
- Broker gửi lại event.
- Consumer crash sau khi xóa nhưng trước ack.
- Một target trả 404 vì bản đã được xóa từ trước.
- Có nhiều request trùng target nhưng khác scope hoặc policy.

Các trường hợp này cần xử lý **có ngữ nghĩa**, không biến mỗi retry thành một job xóa thêm dữ liệu khác.

### 13.2. Khóa idempotency phải đúng scope

Một khóa có thể xác định bởi:

```text
tenant + asset + object_ref + deletion_scope + policy_version + request_ref
```

Đây là biểu diễn khái niệm. Sử dụng opaque references, uniqueness constraints và quyền phù hợp; tránh phone/email trong cache key hoặc log. Cùng key với **scope khác** phải bị conflict/review, không silently dùng job cũ làm bằng chứng.

### 13.3. Delete exact vs already absent

Một target trả `NOT_FOUND` có thể nghĩa:

- Record thực sự đã được xóa trước đó theo cùng job.
- Caller nhìn sai tenant và không có quyền biết record.
- Một process khác đã sửa/xóa record.
- Index/service chưa đồng bộ.
- Object version không còn cùng nghĩa.

Không tự đánh dấu `SUCCESS_ALREADY_ABSENT` cho mọi 404 nếu chưa xác minh scope/authorization và trạng thái từ source đáng tin.

### 13.4. Race với update và recreate

Nếu người dùng vừa sửa địa chỉ, một deletion job đang chạy dựa trên version cũ phải không tự xóa bản mới ngoài scope. Dùng **optimistic locking** hoặc transaction verification, versioned events và trạng thái `PENDING_DELETION` khi cần.

Nếu business cho phép tạo địa chỉ mới với cùng subject sau khi xóa địa chỉ cũ, phải phân biệt **record version/object ID**; không dùng broad tombstone chỉ theo email làm cấm vĩnh viễn mọi dữ liệu mới hợp lệ.

### 13.5. Retry có giới hạn và dead-letter handling

Target deletion failure có thể retry, nhưng cần:

- Backoff và xử lý rate limit.
- Idempotent consumer.
- Thời hạn/owner review.
- DLQ không chứa raw record.
- Alert khi vượt threshold.
- Manual remediation có quyền với evidence.
- Không chuyển job sang COMPLETED chỉ vì đã retry đủ N lần.

Một DLQ tồn đọng vẫn là **bản sao/metadata cần lifecycle**, không phải nơi “quên” các yêu cầu xóa.

## 14. Outbox/CDC và consistency xuyên dịch vụ

### 14.1. Vì sao dùng transactional outbox?

Xóa row ở DB rồi gửi event là hai bước. Nếu DB commit nhưng event không publish, downstream vẫn còn dữ liệu. Nếu event publish trước DB transaction commit, downstream xóa trước nhưng source rollback.

**Transactional outbox** giúp lưu **thay đổi source cùng event metadata trong transaction local**. Publisher sau đó gửi event. Thiết kế này giảm một loại bất nhất nhưng **không bảo đảm exactly-once hoặc xóa hoàn tất ở mọi consumer**.

### 14.2. Outbox event metadata, không phải payload đã xóa

Không nên đưa full phone/address vào `DataRecordDeleted` “để consumer biết xóa gì” nếu có thể dùng `tenant_ref + object_ref + deletion_version + asset_ref`. Nếu consumer đã index theo email, cần thiết kế **mapping/token có quyền** hoặc source record reference, không đưa raw email vào mọi topic.

### 14.3. CDC có thể lộ giá trị before-image

Một số CDC connector có thể phát full row **before/after** hoặc transaction log. Xóa ở DB có thể vô tình phát nội dung nhạy cảm của record đã xóa tới nhiều subscribers.

Cần xem:

- CDC payload contract cho `DELETE`.
- Connector configuration và before-image behavior.
- Topic ACL và consumers.
- Message retention, DLQ và replay.
- Những downstream stores đã giữ raw payload.
- Cách gửi marker tối thiểu thay cho full row khi phù hợp.

Không coi `DELETE` event là an toàn về privacy chỉ vì hành động là xóa.

### 14.4. Trạng thái eventual consistency cần được nói rõ

Một target search index có thể xóa sau vài giây; một warehouse cần xử lý batch; một vendor có workflow thủ công. API có thể trả `202 Accepted` rồi cho người yêu cầu theo dõi **status có nghĩa**.

Không hứa immediate global deletion nếu hệ có propagation delay hoặc target không thể xác minh tức thời.

### 14.5. Retry và out-of-order events

```text
CREATE v3 -> UPDATE v4 -> DELETE v5 -> late UPDATE v4
```

Consumer phải tránh để `UPDATE v4` ghi lại bản dữ liệu sau `DELETE v5`. Cần **monotonic version, tombstone/ watermark, authorized replay policy và idempotency**. Không phụ thuộc duy nhất thời gian đến message vì network có thể đảo thứ tự.

## 15. Xóa field hoặc bản ghi con thay vì xóa cả entity

### 15.1. Một record có nhiều mục đích

Ví dụ Order record chứa:

| Field | Purpose | Cách xử lý minh họa |
|---|---|---|
| `order_ref` | Theo dõi/đối soát | Retain theo schedule được duyệt |
| `payment_transaction_ref` | Payment/settlement | Retention riêng |
| `recipient_phone` | Giao hàng | Xóa/loại khi hết purpose và không còn ngoại lệ |
| `delivery_address` | Giao hàng | Xóa/loại theo trigger thích hợp |
| `delivery_note` | Chỉ dẫn giao hàng | Loại sớm nếu không cần |
| `marketing_preference` | Purpose riêng nếu tồn tại | Không buộc giữ trong Order |
| `weekly_delivery_count` | BI aggregate | Đánh giá re-identification, retention riêng |
| `support_case_ref` | Hỗ trợ | Không xóa nhầm dữ liệu của case khác |

**Một field còn mục đích hợp lệ không tự biện minh cho việc giữ mọi field còn lại.**

### 15.2. Field-level delete với SQL

```sql
-- Minh họa: xóa thông tin tác nghiệp giao hàng,
-- chỉ sau khi eligibility và row/tenant/version checks đã PASS.
UPDATE orders
SET recipient_phone_ct = NULL,
    delivery_address_ct = NULL,
    delivery_note_ct = NULL,
    row_version = row_version + 1
WHERE tenant_ref = :verified_tenant
  AND order_ref = :verified_order
  AND row_version = :expected_version;
```

Việc đặt cột `NULL` có thể không được phép do schema/FK và chưa đồng nghĩa xóa mọi vật lý/backup/copy. Đồng thời, nó có thể phá các chức năng còn đang cần dữ liệu, vì vậy **eligibility và transition state** phải được xác minh trước.

### 15.3. Data model nên hỗ trợ khác biệt retention ngay từ đầu

Nếu contact, transaction và behavior đều nằm trong một JSON blob duy nhất, việc xóa có chọn lọc rất khó. Phân tách assets, fields/keys và data products theo lifecycle ngay từ giai đoạn thiết kế tạo dữ liệu có thể giảm cả chi phí xóa và nguy cơ giữ quá lâu.

### 15.4. Cẩn thận với shared entity

Một address record có thể được tham chiếu bởi hai vận đơn, trong đó một vận đơn còn hoạt động. Xóa address row có thể làm lỗi nghiệp vụ. Có thể chọn lưu một snapshot đã giảm field phục vụ giao vận hiện hành hoặc thiết kế address per shipment với lifecycle riêng. **Không có một đáp án tự động**; cần record ownership, permission và purpose rõ.

## 16. Cache, search index và materialized views

### 16.1. Cache có thể lưu bản rõ sau khi DB đã xóa

Một record được decrypt ở application rồi cache theo `customer_id` hoặc `address_ref` có thể vẫn được trả cho người dùng sau source deletion. Cần kiểm tra:

- **Cache key:** có gắn tenant, asset, object, purpose đúng scope không?
- **Cache value:** raw phone/address hay chỉ projection tối thiểu?
- **TTL và invalidation:** deletion event có xóa đúng key/cache replicas?
- **Authorization:** cache hit có bỏ qua kiểm tra quyền/object state không?
- **Logging/metrics:** cache key có chứa PII hoặc dữ liệu bí mật không?
- **Failure:** nếu invalidation lỗi, có còn read từ cache không?

Xóa bằng cách chỉ đặt `is_deleted` trong DB mà giữ cached DTO là một **lỗi propagation** phổ biến.

### 16.2. Pattern kiểm soát stale reads

Một số hướng thiết kế có thể kết hợp:

1. Invalidate cache theo opaque object reference sau deletion.
2. Không cache raw data nếu nhu cầu không đủ mạnh.
3. Có deletion-state check trước trả dữ liệu nhạy cảm, ngay cả khi cache hit.
4. Key namespace theo version/watermark nếu phù hợp.
5. TTL ngắn và giới hạn replication.
6. Theo dõi cache invalidation acknowledgements.
7. Test cache hit trước/sau deletion và khi event đến trễ.

Không giả định cache TTL sẽ giải quyết ngay yêu cầu xóa nếu còn khoảng tồn tại không phù hợp policy. Cũng không tuyên bố “đã xóa cache” chỉ vì publish `CacheInvalidate` event.

### 16.3. Search index

Search engines có thể giữ:

- Document fields.
- Stored source body.
- Tokenized terms/inverted index.
- Snapshots/replicas.
- Query logs và search suggestions.

Nếu người dùng tìm `recipient_phone` hoặc `delivery_address`, cần xóa document đúng object/tenant/version và đánh giá những index/token/replicas liên quan.

Không tự tin rằng `DELETE /index/_doc/id` đồng nghĩa mọi physical segment hoặc snapshot đã bị ghi đè. Kiểm tra semantics của engine và mục tiêu deletion thực tế.

### 16.4. Materialized views và read models

Một bảng `shipping_contact_search` được cập nhật bất đồng bộ có thể giữ raw data khi source row biến mất. Nếu view được xây lại từ event log cũ, cần **replay reconciliation** để không hồi sinh record đã xóa.

### 16.5. Verification với target không truy vấn trực tiếp

Một số cache hoặc hệ thống search không thể chứng minh absence vật lý tức thời. Có thể kiểm chứng ở mức **API/query/read path, invalidation outcome, version watermark và retention process**, đồng thời ghi rõ giới hạn. Không khẳng định mức đảm bảo cao hơn evidence.

## 17. Log, tracing, audit và sự cố “xóa rồi lại lưu”

### 17.1. Debug logging có thể tái tạo dữ liệu cần xóa

Một workflow sai:

```java
log.info("Deleting address {}", addressEntity);
deleteService.delete(addressEntity);
log.info("Deleted old value {}", addressEntity.getFullAddress());
```

Ngay trước và sau xóa, hệ thống đã **ghi bản rõ vào log collector**, tạo bản sao mới với quyền/retention thường khác DB.

Hướng tốt hơn:

```java
log.info(
    "event=data_deletion_source_complete jobRef={} " +
    "assetRef={} outcome={}",
    safeJobRef, "orders.shipping_address", "SUCCESS"
);
```

`safeJobRef` phải là opaque ID được thiết kế, không chứa email/phone. Nếu cần biết record nào cho audit, lưu `object_ref` có quyền/retention thích hợp, không full address.

### 17.2. Deletion request cũng có thể chứa dữ liệu nhạy cảm

Một yêu cầu “xóa email abc@example...” hoặc danh sách records từ file upload có thể đi qua:

- API gateway và URL/query log.
- Service logs và APM spans.
- Error reports.
- Support tickets.
- Workflow approvals.
- Task queue và retry payload.
- Analytics events đo nút “Delete”.

**Không thu raw identifier/client body nhiều lần** trong các nhánh này. Nên nhận opaque reference qua channel có bảo vệ, kiểm tra identity, dùng correlation code và metadata tối thiểu.

### 17.3. Audit phải ghi kết quả trung thực

Phân biệt:

```text
DELETE_REQUEST_RECEIVED
IDENTITY_VERIFIED
ELIGIBILITY_APPROVED
SOURCE_DELETE_COMMITTED
TOMBSTONE_PUBLISHED
TARGET_ACK_RECEIVED
TARGET_VERIFIED
PARTIAL_WITH_GAPS
FINAL_CLOSURE_REVIEWED
```

Không tự dùng event `SOURCE_DELETE_COMMITTED` làm bằng chứng vendor đã xóa hoặc backup đã hết đời.

### 17.4. Khi audit phải giữ bằng chứng nhưng đối tượng yêu cầu xóa

Cần tách **metadata tối thiểu về hành động xóa** khỏi nội dung cá nhân đã xóa:

- `job_ref`, time, asset class, policy version, outcome.
- Người/role có thẩm quyền hoặc scoped actor ref khi cần.
- Target status và evidence refs.
- Hold/exception metadata có hạn quyền.
- Không giữ oldValue, full JSON, ảnh giấy tờ, raw address để “chứng minh đã xóa”.

Audit này vẫn có thể liên kết subject; cần policy/retention riêng, IAM và review các bản sao audit.

### 17.5. Sự cố do raw logs cũ

Nếu trước đây ứng dụng từng log full phone/address, xóa primary DB record **không xóa dữ liệu trong log storage, index, archive và third-party observability**. Cần incident/data-cleanup workflow riêng, đánh giá scope, quyền và khả năng xóa/retention của từng target.

## 18. Data warehouse, analytics, derived và ML artifacts

### 18.1. Raw data warehouse là một bản copy

Analytics có thể đọc CDC hoặc event và tạo dataset như:

```text
orders_raw
shipping_contact_daily
support_customer_join
behavioral_session_features
customer_embedding_index
weekly_delivery_aggregates
```

Không phải mọi asset đều có cùng policy:

- `orders_raw` có thể chứa nguyên PII và cần xóa/correction theo subject/record.
- `customer_embedding_index` có thể lưu nguồn liên quan đến subject và cần review/xóa khi phù hợp.
- `weekly_delivery_aggregates` có thể không còn nhận diện nếu đã được đánh giá đúng, nhưng không được suy ngay chỉ từ tên “aggregate”.
- Một dataset có mục đích/nghĩa vụ retention riêng vẫn phải được xem xét theo scope thực tế.

### 18.2. Delete propagation qua pipeline

```mermaid
flowchart LR
    A[Primary DB deletion] --> T[Versioned tombstone]
    T --> S[Streaming consumer]
    T --> B[Batch reconciliation]
    S --> R[(Raw analytics store)]
    S --> I[(Search / Feature index)]
    B --> R
    B --> D[Derived outputs review]
    R --> D
    I --> D
    D --> E[Recompute / remove / retain justified aggregate]
    E --> V[Verification status]
```

Một pipeline nên có mapping từ `source_object_ref` tới output/partition/index đủ để xử lý đúng record. Nếu data lineage không tồn tại, phải ghi **coverage gap** và có remedial plan, không coi downstream đã xóa chỉ nhờ không tìm thấy ID trong catalog.

### 18.3. Derived data không tự biến mất khi xóa nguồn

Ví dụ một mô hình tính `customer_delay_score`, output được lưu trong Feature Store. Xóa raw address ở source có thể không thay đổi score hoặc model artifact. Cần xác định:

- Output có chứa/đại diện thông tin cá nhân hoặc có thể liên kết không?
- Có yêu cầu xóa/recompute output không?
- Score có còn dùng cho purpose hiện hành không?
- Feature index, cache, training/evaluation datasets có bản copy nào?
- Cần làm gì với model đã huấn luyện, và bằng chứng/giới hạn nào có thể xác minh?

Không mặc định việc xóa record khỏi training set đồng nghĩa **mô hình đã quên mọi ảnh hưởng** của record. Nếu có yêu cầu xử lý model artifacts, cần phương án riêng được review; không hứa machine unlearning chỉ từ DELETE SQL.

### 18.4. Materialized aggregate và nhóm nhỏ

Nếu tổng số giao hàng theo tuần chỉ có một khách trong nhóm, việc giữ aggregate có thể cho suy ra thông tin. Nên đánh giá kích thước nhóm, các chiều filter, auxiliary data và khả năng liên kết trước khi kết luận bản aggregate không cần xử lý subject-level deletion.

### 18.5. BI cần data minimization ở nguồn

Tốt nhất không gửi raw contact sang BI khi chỉ cần số lượng vận đơn. Giảm ngay bản sao từ đầu khiến deletion scope đơn giản hơn, ít target hơn và ít khả năng hồi sinh dữ liệu.

## 19. Object storage, file exports và tài liệu

### 19.1. Bản export có vòng đời riêng

Một file `shipping_export.csv` được tạo cho Carrier A có thể lưu ở:

- Object storage chính.
- Versioned object bucket.
- CDN/cache.
- Downloaded laptop.
- Browser Downloads.
- Shared drive hoặc email.
- Partner systems.
- Backup của object store.

Xóa DB row không tự xóa các bản này. Deletion inventory cần biết **object reference, export purpose, recipient, scope, version và retention**.

### 19.2. Xóa object versioned

Một object store có thể dùng **versioning**; xóa key tạo delete marker nhưng các phiên bản cũ vẫn còn. Cần biết lifecycle policy và khả năng xóa từng version theo quyền/phê duyệt. Không ghi “purged all versions” chỉ vì API trả thành công cho một delete marker.

### 19.3. Không lưu PII trong object key

Tên key `customers/email@example.com/exports/raw.csv` có thể lưu email trong logs, metrics, URLs và bucket listings ngay cả khi file bị xóa. Dùng opaque IDs và metadata có kiểm soát.

### 19.4. File không thể xóa trực tiếp từng row

Một CSV chứa 500 records, chỉ một record đủ điều kiện xóa. Xóa cả file có thể ảnh hưởng 499 records còn hợp lệ; giữ file nguyên là giữ thừa record cần xử lý.

Các phương án cần review:

- **Rebuild file** với projection đã lọc, version mới và lifecycle của version cũ.
- Dừng quyền tải file cũ, rồi xóa các object versions theo policy.
- Không tạo raw export nữa, chuyển sang recipient-specific API.
- Nếu file ở bên nhận, yêu cầu correction/deletion theo thỏa thuận và khả năng kỹ thuật.
- Dùng per-record/per-batch encryption/granularity khi thích hợp ngay từ thiết kế.

### 19.5. File tạm và multipart upload

Một export thất bại vẫn có thể để lại chunks/multipart uploads, temp files hoặc worker artifacts. Cần cleanup jobs, owner và retention, không chỉ xóa object thành công sau khi workflow kết thúc.

## 20. Chia sẻ với đối tác và xóa dữ liệu đã chuyển

### 20.1. Sender không kiểm soát tuyệt đối recipient

Nếu Carrier A nhận bản rõ số điện thoại để giao hàng, xóa contact ở Order DB hay thu hồi key ở bên gửi **không xóa bản plaintext mà Carrier A đã sao chép**.

Cần quản trị:

- Recipient identity, approved purpose và các trường được phép nhận.
- Contract/processor responsibilities khi có.
- Retention và deletion/correction expectations.
- Onward sharing/subprocessors trong phạm vi được phép.
- Cách gửi thông báo và nhận acknowledgement/evidence.
- Offboarding khi hợp đồng/workflow kết thúc.
- Handling khi recipient không phản hồi hoặc không thể xác minh.

Không suy rằng đối tác đã xóa tất cả dữ liệu chỉ vì API báo `202 Accepted`.

### 20.2. Mẫu trạng thái xử lý phía recipient

| Trạng thái | Ý nghĩa | Điều không nên suy |
|---|---|---|
| `NOT_REQUIRED` | Target không nằm trong scope sau review | Không có bản sao ở nơi khác |
| `REQUEST_NOT_SENT` | Chưa gửi yêu cầu | Bên nhận đã biết |
| `REQUEST_SENT` | Đã gửi tới endpoint/đầu mối | Đã xóa |
| `ACKNOWLEDGED` | Bên nhận xác nhận tiếp nhận | Đã thực thi |
| `REPORTED_COMPLETED` | Bên nhận báo đã làm | Có bằng chứng độc lập toàn hệ thống |
| `VERIFIED_TO_DEFINED_STANDARD` | Xác minh trong phạm vi thỏa thuận/test | Mọi backup, downstream, thiết bị đã xóa |
| `UNVERIFIED` | Thiếu thông tin/khả năng kiểm tra | Có thể báo COMPLETED |
| `EXCEPTION_RETAINED` | Có lý do giữ theo policy/contract | Được dùng cho purpose mới |

Một hệ thống có thể chọn độ tin cậy/bằng chứng khác nhau theo rủi ro. Phải nói **tiêu chuẩn verification** chứ không chỉ tên trạng thái.

### 20.3. Giảm dữ liệu chia sẻ là cách giảm deletion burden

Nếu Carrier A chỉ được xem địa chỉ đúng đơn đang giao qua API có kiểm soát, thay vì tải file tất cả khách, số bản copy phải quản trị và rủi ro khi xóa về sau có thể giảm.

### 20.4. Revoke link không phải xóa file đã tải

Thu hồi pre-signed URL hoặc permission ngăn download mới, nhưng không thu hồi bản file đã tải về. Cần quản trị recipient, endpoint copy, cache và backup phù hợp.

### 20.5. Partner offboarding và stop-processing

Ngoài yêu cầu xóa, có thể cần ngừng tạo bản copy mới, disable integration, revoke credentials, rotate scoped keys và kiểm tra exports còn tồn tại. Quy trình này không tự thay việc xử lý những bản đã nhận.

## 21. Backup, snapshots, DR và restore reconciliation

### 21.1. Vì sao backup làm deletion phức tạp?

Backup được tạo để **khôi phục trạng thái cũ**. Nếu xóa một record ở production sau snapshot, snapshot đó vẫn có thể chứa record khi được phục hồi.

Một số hệ có thể chỉnh/xóa từng record trong backup; nhiều hệ không hỗ trợ việc đó một cách đơn giản hoặc an toàn. Cần phân biệt **khả năng kỹ thuật, lịch lưu backup, quyền khôi phục, encryption và quy trình tái áp deletion khi restore**.

### 21.2. Không xóa backup bừa bãi

Xóa toàn bộ snapshot vì một record có thể phá khả năng phục hồi của hàng triệu record còn được phép giữ. Đánh giá:

- Có yêu cầu deletion thực tế nào áp trên backup và cách đáp ứng?
- Snapshot nào còn chứa record?
- Có thể xóa/rewrite chọn lọc không?
- Backup retention và expiry đã được review?
- Backup được bảo vệ bằng key/access thế nào?
- Có data in use trong DR restore/testing?
- Có thể ngăn truy cập raw records từ backup ngoài purpose?
- Restore reconciliation có được kiểm thử không?

Không áp một chiến lược phổ quát cho mọi loại backup.

### 21.3. Restore reconciliation là gì?

Khi khôi phục backup cũ, hệ phải **tái áp các quyết định deletion/correction/access-policy mới hơn snapshot** trước khi mở luồng phục vụ bình thường, nếu kiến trúc sử dụng mô hình này.

Ví dụ:

```mermaid
flowchart TD
    A[Select authorized backup] --> B[Restore to isolated environment]
    B --> C[Verify keys, integrity and policy versions]
    C --> D[Load trusted deletion/correction registry]
    D --> E[Reapply tombstones and retention decisions]
    E --> F[Rebuild caches/indexes/derived targets]
    F --> G[Verify target absence and access policy]
    G --> H{Verification PASS?}
    H -->|No| I[Keep isolated / remediate]
    H -->|Yes| J[Approve service re-entry]
    J --> K[Audit restore scope, gaps, owner]
```

### 21.4. Registry deletion cũng cần khôi phục bền vững

Nếu chỉ backup DB chính mà **không có bản đáng tin của deletion decisions/tombstones mới**, việc restore có thể không biết record nào đã xóa. Registry cần protection, access control, appropriate recovery, versioning và retention tương xứng replay/backup horizon.

### 21.5. Không mở quyền trước reconciliation

Một snapshot được khôi phục trong DR có thể chứa records đã xóa, role đã bị thu hồi hoặc config cũ. Nếu mở traffic ngay, người dùng có thể đọc dữ liệu không còn được phép giữ/hiển thị. Nên có **isolated restore, integrity/version checks và policy reconciliation** trước khi phục vụ theo tiêu chí đã duyệt.

### 21.6. Backup immutability và nghĩa vụ

Immutable backup có thể phục vụ mục tiêu chống sửa/xóa trái phép, nhưng tạo giới hạn thực tế đối với xóa chọn lọc. Cần governance và hướng xử lý phù hợp, không tuyên bố “immutable nên mọi nghĩa vụ xóa được miễn” hoặc “phải xóa snapshot ngay” nếu chưa đánh giá bối cảnh.

### 21.7. Bằng chứng backup deletion nên trung thực

Có thể ghi:

```text
Primary DB: verified absent
Search/cache: verified within defined controls
Backup snapshots: pending natural expiry per approved policy
DR restore: reconciliation runbook tested on synthetic fixture
Vendor copies: reported completed, not independently verified
```

Đây là **cách mô tả scope**, không phải chứng minh mọi snapshot đã được xóa hoàn toàn.

## 22. Cryptographic erasure và phạm vi khóa

### 22.1. Ý tưởng crypto-erasure

Khi dữ liệu chỉ tồn tại dưới dạng **ciphertext đúng thuật toán** và **khóa duy nhất cần để giải mã** bị phá hủy không thể khôi phục, dữ liệu có thể trở nên không thể đọc được dưới những giả định xác định. Đây là một kỹ thuật hữu ích, nhưng cần đánh giá kỹ điều kiện.

### 22.2. Điều kiện cần xem xét

- Dữ liệu đã được mã hóa đúng, có authenticated encryption phù hợp.
- Khóa có scope **đúng đối tượng dự định xóa**.
- Không còn plaintext key ở application memory/cache/dump, secret store, logs hoặc backup.
- Không còn bản key material/recovery material khác có thể giải mã.
- Không còn plaintext copies ở file export, cache, event, logs, vendor hoặc test.
- Có bằng chứng key destroyed/disabled theo semantics của KMS/HSM thực tế.
- Có kế hoạch về snapshot, replica và key version khác.
- Không ảnh hưởng dữ liệu còn hợp lệ của những object khác.

### 22.3. Khi KEK dùng chung, không hủy để xóa một record

Ví dụ một KEK bao bọc DEK của 10.000 objects. Hủy KEK có thể làm **tất cả** mất khả năng giải mã, không chỉ object cần xóa.

Nếu cần selective erasure, thiết kế key hierarchy/DEK granularity phù hợp và **bằng chứng key copy** ngay từ đầu. Việc “xóa wrapped DEK của object” có thể có ích nhưng không tự chứng minh không còn wrapped DEK ở backup hoặc DEK plaintext ở nơi khác.

### 22.4. Revoke/rotate khác destroy

| Hành động | Tác dụng chính | Điều không bảo đảm |
|---|---|---|
| Revoke IAM grant | Giảm quyền gọi KMS | Key/ciphertext không còn |
| Disable key | Ngừng crypto operations trong scope | Không có key backup/copy |
| Rotate KEK | Dùng key mới cho wrap/mã hóa mới hoặc migration | Bản cũ không còn giải được |
| Rewrap DEK | Bọc lại DEK bằng KEK mới | DEK đã lộ được thu hồi |
| Re-encrypt với DEK mới | Tạo ciphertext mới cho dữ liệu còn cần | Xóa những bản plaintext đã bị lấy |
| Destroy key material | Làm mất khả năng giải mã nếu key là duy nhất | Mọi bản sao dữ liệu đã được xóa |

### 22.5. Encryption at rest không giải quyết bản rõ đã chuyển

Một CSV đã được tải ở bản rõ sang đối tác sẽ không biến mất khi key ở source bị hủy. Cần **sharing/recipient lifecycle** ngoài KMS.

### 22.6. Đừng dùng crypto-erasure thay data minimization

Nếu không tạo bản raw export và không log contact ngay từ đầu, việc xóa có ít target hơn. Cryptography giúp bảo vệ một số bản mã cần giữ; nó **không hợp thức hóa việc thu và chia sẻ dữ liệu không cần**.

## 23. Test data, staging và các bản sao trong quy trình phát triển

### 23.1. Production snapshot chuyển sang test là một bản copy

Một team có thể tạo staging bằng backup production để debug. Khi user yêu cầu xóa data ở prod, staging dump có thể vẫn chứa raw contact. Cần inventory, authorization, retention và cleanup cho các bản production-derived copies.

**Ưu tiên synthetic data** cho test. Nếu thật sự cần sample dữ liệu thực theo một quy trình đã được duyệt, phải có scope nhỏ nhất, đánh giá khả năng tái nhận diện, quyền hạn, masking/pseudonymization phù hợp, retention và deletion propagation.

### 23.2. Fixtures không mặc định anonymous

Thay ba ký tự của email hoặc hash số điện thoại không chứng minh dữ liệu đã ẩn danh. Test fixtures có thể giữ order IDs, timestamps và địa chỉ có thể liên kết lại. Cần review theo dataset, không dựa tên `anonymized_test_copy`.

### 23.3. Deletion tests không dùng dữ liệu thật mặc định

Dùng identifiers giả, records synthetic và source/target mô phỏng:

```json
{
  "tenant_ref": "TENANT-TEST-A",
  "object_ref": "ADDR-TEST-007",
  "recipient_phone": "0000000000",
  "delivery_address": "Synthetic Test Address",
  "classification_ref": "CONFIDENTIAL_TEST",
  "retention_policy_ref": "synthetic-policy"
}
```

Các giá trị không phải số liên hệ hoặc địa chỉ sử dụng thực. Mục tiêu là test **flow, authorization, propagation và audit minimization**.

### 23.4. Tạo test deletion marker riêng

Một marker synthetic có thể xuất hiện trong fake cache/search/export trước khi chạy deletion. Sau đó xác minh marker không còn được trả ở supported read paths. Đừng để marker thật được ghi vào production log, external telemetry hoặc kho test không kiểm soát.

### 23.5. Test cleanup là lifecycle của test artifacts

Temporary DB, object store, KMS test keys, snapshots, CI logs, test reports và fixtures có thể chứa synthetic hoặc dữ liệu production-derived. Cần cleanup/TTL và quyền, không coi test environment là ngoài data inventory.

## 24. Audit, telemetry và cách xác nhận mức độ hoàn thành

### 24.1. Deletion audit không phải một bản sao payload

Một deletion event có thể ghi:

```json
{
  "event_ref": "AUD-TEST-DEL-001",
  "job_ref": "DEL-TEST-009",
  "event_type": "DELETION_SOURCE_COMMITTED",
  "asset_ref": "orders.shipping_address",
  "tenant_ref": "TENANT-TEST-A",
  "object_ref": "ADDR-TEST-007",
  "scope_ref": "shipping-contact-only",
  "trigger_type": "RETENTION_ELIGIBLE",
  "policy_ref": "shipping-address-retention-v3",
  "actor_role_ref": "deletion-worker",
  "authorization_decision": "PERMIT",
  "execution_outcome": "COMMITTED",
  "occurred_at": "2026-11-30T08:45:00Z"
}
```

Tất cả references là giả định. `object_ref` có thể có khả năng liên kết, vì vậy audit store vẫn cần access/retention controls. Tránh ghi raw address, phone, DEK, full SQL bind params hay file evidence vào cùng event.

### 24.2. Bốn mức “đã xóa” khác nhau

| Mức | Câu khẳng định hợp lý khi có evidence | Không suy thêm |
|---|---|---|
| **Decision verified** | Job có scope và eligibility hợp lệ | Dữ liệu đã bị xóa |
| **Source execution verified** | Source row/field không còn theo readback và commit status | Cache/vendor/backup đã xử lý |
| **Target propagation verified** | Các target trong danh sách đã ack/được kiểm chứng theo tiêu chuẩn | Mọi bản copy không biết tới đã biến mất |
| **Closure reviewed** | Tiêu chí hoàn tất theo policy được đáp ứng, gaps được ghi | Hoàn toàn không thể phục hồi trong mọi môi trường |

### 24.3. Evidence từ đâu?

- Transaction outcome + affected row/version.
- Post-delete query/readback theo tenant/object.
- Target ack và verification query.
- Cache/search invalidation test.
- Data lineage/copy inventory.
- Restore reconciliation evidence.
- Vendor response/acknowledgment trong phạm vi hợp đồng.
- Audit/approval policy versions.
- Không dùng raw payload làm tiêu chí mặc định.

### 24.4. Khi evidence thiếu

Ghi `UNKNOWN`, `UNVERIFIED`, `PARTIAL` hoặc `EXCEPTION_RETAINED` và owner. Đừng ép COMPLETED để đóng ticket khi một target không có API, trả lỗi hoặc không có bản ghi xác minh.

### 24.5. Metrics tránh high-cardinality và PII

Ví dụ chỉ số:

```text
deletion_jobs_total{asset="shipping_address",outcome="completed"} 1
deletion_targets_pending{target_class="search_index"} 3
deletion_restore_reconciliation_failures_total{environment="dr"} 0
```

Không dùng email, phone, customer ID hoặc full object path trong metric label; các dimensions và nhóm nhỏ cũng cần review khả năng liên kết.

### 24.6. Khi nào cần review bởi con người?

Các trường hợp đáng được review gồm: bulk delete rất lớn, hold conflict, xóa cross-tenant, deletion trên financial evidence, crypto-erasure của key dùng chung, data vendor không xác nhận, restore inconsistency hoặc risk nghiêm trọng từ false deletion.

Không phải mọi single-row deletion cần phê duyệt thủ công; workflow nên tương xứng rủi ro.

## 25. Partial failure, incident và recovery plan

### 25.1. Phân biệt xóa lỗi với xóa sai

**Delete failure:** một target chưa xử lý hoặc không xác minh được. Có thể retry/khắc phục với scope đã duyệt.

**Wrong deletion:** đã xóa nhầm record còn cần hợp lệ hoặc ngoài quyền. Cần incident workflow, có thể khôi phục có kiểm soát nếu phù hợp, đánh giá hậu quả và sửa kiểm soát.

**Incomplete deletion:** source đã xóa nhưng raw copies còn tồn tại ở downstream.

**Data resurrection:** bản đã xóa quay lại qua replay/restore/sync.

Mỗi dạng cần cách xử lý khác nhau.

### 25.2. Timeline lỗi minh họa

```text
08:00 Deletion eligible and job approved
08:01 Source row deleted, outbox event committed
08:02 Search invalidation success
08:03 Cache invalidation timed out
08:04 Warehouse consumer offline
08:05 Vendor request acknowledged (not yet executed)
08:06 Job status PARTIAL; user sees processing/pending
08:10 Cache retried and verified
Later Warehouse verified; vendor still unverified
Final closure requires criteria review and documented gaps
```

Không ghi “deleted everywhere at 08:01” vì chỉ source DB đã hoàn tất.

### 25.3. Retry an toàn

- Bảo toàn `job_ref` và scope/policy version.
- Re-evaluate nếu hold/purpose/state thay đổi.
- Idempotent target deletion; tránh cascade ngoài scope.
- Dedup/monotonic tombstones.
- Backoff và rate limit.
- Deadline/owner cho pending.
- Không log raw payload.
- Không bỏ qua verification khi target trả success.

### 25.4. Khi đã xóa nhầm

Một hành động restore phải được **quyết định theo policy**; không tự lấy bản backup chứa nhiều dữ liệu đã xóa từ trước rồi phục hồi công khai. Có thể cần:

1. Khoanh phạm vi record và phiên bản bị xóa sai.
2. Tạm ngừng các automation gây thêm ảnh hưởng.
3. Xác định nguồn backup/recovery hợp lệ.
4. Khôi phục trong vùng cô lập và lọc đúng record nếu được duyệt.
5. Reconcile deletion/correction states khác.
6. Kiểm tra quyền/tenant/purpose của dữ liệu được phục hồi.
7. Audit sự kiện và residual risk.
8. Thực hiện biện pháp giảm khả năng tái diễn.

Không coi “undelete” là luôn được phép với dữ liệu đã đáp ứng yêu cầu xóa hợp lệ.

### 25.5. Khi xóa do sự cố rò rỉ

Nếu dữ liệu đã phát tán ra log, vendor hoặc external account, xóa ở source không thu hồi được bản đã sao chép. Cần phối hợp **containment, access revocation, notification/response theo bối cảnh, evidence preservation có kiểm soát và downstream remediation**, không tuyên bố vấn đề đã hết chỉ vì DELETE thành công.

## 26. Threat modeling và risk register cho Delete record

### 26.1. Những kịch bản phải xem xét

| ID | Rủi ro | Điểm yếu có thể gây ra | Kiểm soát cần xác minh |
|---|---|---|---|
| `D-01` | Xóa record tenant B từ tenant A | Chỉ dùng ID, thiếu tenant/object auth | Verified tenant + object ownership |
| `D-02` | Xóa toàn bảng do thiếu WHERE | Bulk job không có guard | Approved target set, row limits, dry-run |
| `D-03` | Client tự bỏ legal hold | Tin `ignore_hold=true` | Hold registry có thẩm quyền |
| `D-04` | Xóa data còn cần cho giao dịch | Không kiểm tra lifecycle/purpose | Eligibility policy + business state |
| `D-05` | Giữ toàn record vì một field cần | Retention không chia theo field | Field-level minimization, separate assets |
| `D-06` | Soft delete nhưng API vẫn trả row | Query thiếu filter/auth | Read-path policy test |
| `D-07` | Cascade xóa payment evidence | FK/ORM ownership sai | Dependency review + transaction tests |
| `D-08` | Retry xóa object mới cùng reference | Không có version guard | Optimistic locking và opaque IDs |
| `D-09` | Race xóa với update | Precondition stale | Transaction-time validation |
| `D-10` | Consumer replay event cũ | Không có tombstone/version watermark | Monotonic delete version + reconciliation |
| `D-11` | CDC delete mang full before-image | Payload overcollection | CDC contract review + topic ACL |
| `D-12` | DLQ giữ raw event cũ | Retention thiếu | DLQ cleanup, minimal event metadata |
| `D-13` | Cache còn phone sau DB delete | Invalidation thất bại | Cache verification + fail-safe read |
| `D-14` | Search index tái tạo record | Rebuild từ snapshot cũ | Replay/deletion reconciliation |
| `D-15` | BI warehouse giữ raw contact | Copy inventory không đủ | Lineage + deletion propagation |
| `D-16` | Derived score có liên kết subject | Chỉ xóa source row | Derived data review/recompute |
| `D-17` | Vendor vẫn giữ CSV | Không có partner lifecycle | Recipient request + evidence + exception |
| `D-18` | Pre-signed link đã revoke nhưng file còn | Nhầm revoke với delete | Object version/copy inventory |
| `D-19` | Backup restore hồi sinh record | Không áp deletion ledger | Isolated restore + reconciliation |
| `D-20` | Xóa KEK chung để xóa một record | Key granularity không phù hợp | Crypto-erasure scope impact review |
| `D-21` | Deletion audit lưu full oldValue | Evidence overcollection | Metadata-only audit + access review |
| `D-22` | API trả 204 khi downstream pending | Outcome semantics mơ hồ | Job status + target states |
| `D-23` | Xóa subject mapping nhầm người | Identity linkage không chính xác | Verified subject/object mapping |
| `D-24` | Xóa record đa chủ thể trái quyền | Scope không xét shared ownership | Multi-subject policy review |
| `D-25` | Staging copy dữ liệu đã xóa ở prod | Production-derived test data | Synthetic/default test isolation |
| `D-26` | Job nạp sai policy version | Registry drift | Versioned eligibility + reconcile |
| `D-27` | Xóa key ref chứ không hủy key | Nhầm metadata với crypto-erasure | KMS/key evidence và copy check |
| `D-28` | Tự đóng job dù vendor không phản hồi | Không có pending/unknown state | Evidence-based closure criteria |
| `D-29` | Xóa nhầm khiến hệ thống ngừng hoạt động | Không có dependency analysis | Dry-run, FK tests, safe recovery plan |
| `D-30` | Khôi phục nhầm dữ liệu đã xóa hợp lệ | Restore không lọc theo ledger | Controlled restore và audit |
| `D-31` | Log/metric tạo bản sao khi xóa | Raw object serialization | Structured safe logging |
| `D-32` | Tombstone giữ vô hạn dưới dạng PII | Không giới hạn metadata lifecycle | Pseudonymous refs/retention review |

Đây là **threat model mẫu**, không phải kết luận tồn tại lỗ hổng trong bất kỳ hệ thống thật nào. Mỗi risk cần owner, likelihood/impact theo bối cảnh và bằng chứng kiểm tra.

### 26.2. Risk register YAML minh họa

```yaml
risk_ref: DEL-TEST-RISK-017
scope:
  environment: production_example
  asset_ref: orders.shipping_address
  tenant_scope: verified_per_tenant
  data_categories:
    - delivery_contact
    - delivery_address
scenario:
  trigger: retention_eligible_deletion
  source_action: hard_delete
  downstream_target: search_index
  risk: stale_search_document_retains_contact_data
  trust_boundary: source_db_to_search_index
assumptions:
  - source_delete_is_atomic_with_outbox_marker
  - search_consumer_may_process_events_out_of_order
assessment:
  likelihood: needs_contextual_review
  impact: potentially_high
controls:
  preventive:
    - server_side_tenant_object_authorization
    - versioned_tombstone
    - read_path_deleted_state_filter
  detective:
    - post_delete_search_query_check
    - target_acknowledgment_monitor
  corrective:
    - idempotent_search_purge
    - controlled_reconciliation
evidence:
  test_ref: synthetic-delete-replay-case
  verification_state: NOT_YET_VERIFIED
  reviewed_policy_version: 3
owners:
  business: logistics
  technical: data_platform
  security: application_security
review_triggers:
  - schema_change
  - index_rebuild
  - retention_policy_change
  - backup_restore
  - new_downstream_consumer
```

Mẫu không là policy được triển khai, không xác minh risk thật. `NOT_YET_VERIFIED` phải được giữ cho tới khi có test/runtime evidence; không tự sửa thành `PASS` vì đã viết YAML.

## 27. Triển khai deletion workflow theo từng giai đoạn

### 27.1. Giai đoạn 0 — Data map và scope

- Lập inventory asset và data category.
- Xác định record/object/subject/tenant mapping.
- Liệt kê các bản sao và recipients.
- Xác định purpose, retention trigger, hold và exceptions.
- Xác định DB FK, versioning, audit, CDC/outbox và replay horizon.
- Có owner cho từng target.
- Ghi rõ nơi không có quyền/khả năng xóa trực tiếp.

**Không bắt đầu bằng việc tạo job `DELETE FROM table`** nếu chưa biết bản copy và business dependencies.

### 27.2. Giai đoạn 1 — Thiết kế policy/decision

- Define eligibility rules theo asset/field/purpose.
- Xác định thẩm quyền đối với requester/retention worker.
- Thiết kế hold/review/exception.
- Định nghĩa trạng thái `PENDING/DEFERRED/PARTIAL/COMPLETED` có điều kiện.
- Thiết kế thông tin phản hồi tối thiểu, tránh lộ record existence.
- Review retention policy version và quyền khi scope thay đổi.

### 27.3. Giai đoạn 2 — Source deletion có guard

- API/service xác thực actor và target.
- Dùng transaction/unique constraints và version checks.
- Review FK/cascade và record relationships.
- Không log full oldValue.
- Lưu deletion job và marker theo contract.
- Test mass-delete guards, 404/409/412 semantics và retry.

### 27.4. Giai đoạn 3 — Propagation và reconciliation

- Phát versioned tombstone qua outbox/CDC.
- Consumers xóa/invalidate cache, search, derived raw datasets.
- File/export object xử lý versions/retention.
- Partner deletion/correction workflows theo scope.
- Backup restore reconciliation.
- Chặn replay làm hồi sinh data.
- Theo dõi target status/evidence.

### 27.5. Giai đoạn 4 — Verification và review

- Có post-delete read/query tests.
- Phân biệt ACK với verified absent.
- So target inventory với actual job outcomes.
- Review pending/unknown/exception và người chịu trách nhiệm.
- Audit metadata có retention riêng.
- Báo cáo thực tế với các giới hạn, không “complete” khi chưa đạt criteria.

### 27.6. Giai đoạn 5 — Duy trì

- Review khi thêm consumer, bảng, index, cache hoặc vendor.
- Test khi thay DB/CDC/queue/search/backup/version.
- Review schema/retention/hold.
- Chạy restore drills trong môi trường cách ly.
- Kiểm tra deletion jobs backlog và duplicate/out-of-order.
- Dọn historical raw copies phát hiện sau này.
- Cập nhật deletion maps khi source export contract thay đổi.

```mermaid
flowchart LR
    A[Inventory + purpose/hold review] --> B[Design scope and authorization]
    B --> C[Guarded source deletion]
    C --> D[Versioned outbox / tombstones]
    D --> E[Downstream target remediation]
    E --> F[Verification + closure review]
    F --> G[Monitoring, restore drills, new sources]
    G --> A
```

### 27.7. Definition of Done thực tế

Không dùng một tiêu chí “HTTP returned 204”. Một DoD cần có:

- Đã xác minh identity và target scope.
- Eligibility/hold đúng policy version.
- Source action commit/absence được kiểm tra.
- Mọi target bắt buộc nằm trong inventory.
- Target statuses có evidence hoặc pending/exception được nêu rõ.
- Replay, restore và backup được quản trị theo phương án đã duyệt.
- Không sinh raw copies qua audit, error hoặc retries.
- Có owner, metrics, risk acceptance và review.

## 28. Case study: xóa địa chỉ giao hàng cũ khỏi hệ thống đa dịch vụ

### 28.1. Bối cảnh giả định

Một nền tảng bán hàng có:

- **Order Service** lưu đơn hàng và trạng thái giao dịch.
- **Shipping Address Service** lưu tên, số điện thoại, địa chỉ nhận hàng.
- **Support Service** quản lý case.
- **Carrier Adapter** gửi field cần cho bên giao hàng.
- **Cache/Search** phục vụ truy vấn.
- **Outbox/Kafka** chuyển `AddressUpdated` và `AddressDeleted`.
- **BI Platform** tổng hợp số đơn, cùng một dataset raw cũ.
- **Object Storage** lưu bản CSV export.
- **Log/APM/Backup/DR/Staging** tạo các bản sao.
- **Deletion Orchestrator** tiếp nhận yêu cầu và quản trị trạng thái.

Một khách hàng yêu cầu xóa **địa chỉ cũ `ADDR-TEST-007`** không còn dùng cho bất kỳ vận đơn đang hoạt động nào. Các mã test ở đây đều **giả lập**.

### 28.2. Sai sót của thiết kế ban đầu

1. UI gọi `DELETE /addresses/ADDR-TEST-007` và nhận `204` ngay.
2. Repository chỉ đặt `is_deleted = true`, không có hard deletion policy.
3. API Admin/export không filter `is_deleted`.
4. Cache giữ DTO có address/phone.
5. Search index có document chứa full address.
6. Kafka topic `AddressUpdated` giữ bản raw history.
7. Event consumer của BI dùng replay để khôi phục contact từ topic.
8. Một CSV đã được Carrier A tải về trước đó.
9. Backup snapshot vẫn có record.
10. Một staging database lấy từ production snapshot.
11. Log có câu `Deleted address=<raw address>`.
12. Audit chỉ ghi `DELETE_SUCCESS`, không có target inventory.

Kết quả: giao diện không còn hiện địa chỉ, nhưng **không thể trung thực báo mọi dữ liệu liên quan đã được xử lý**.

### 28.3. Bước 1 — Xác minh identity, record và purpose

- Caller đã xác thực với một tài khoản có quyền với `ADDR-TEST-007`.
- Server resolve tenant/object relationship, không tin tenant do client gửi.
- Địa chỉ không đang cần cho shipment chưa hoàn thành.
- Review retention/hold của record/field và mối liên hệ với transaction evidence.
- Xác định dữ liệu cần xóa: phone/address fields, associated search/caches/raw copies; không tự xóa payment references còn mục đích hợp lệ.
- Đánh dấu record version để chống race.

### 28.4. Bước 2 — Quyết định eligible

Giả sử policy review cho biết **địa chỉ cũ đủ điều kiện xóa** ở source/contact assets, còn order transaction refs tiếp tục theo lịch riêng. Job được duyệt với:

```yaml
job_ref: DEL-TEST-009
scope:
  tenant_ref: TENANT-TEST-A
  asset_ref: orders.shipping_address
  object_ref: ADDR-TEST-007
  fields:
    - recipient_phone
    - delivery_address
  related_data:
    - cache_projection
    - search_document
    - raw_export_versions_where_present
policy:
  retention_ref: approved-shipping-retention-v3
  decision: DELETE_APPROVED
  hold_ref: none_verified_for_scope
  version: 3
state: APPROVED
expected_actions:
  - guarded_source_delete
  - publish_tombstone
  - downstream_reconciliation
  - recipient_review
  - restore_policy_review
```

Đây chỉ là mô tả nghiệp vụ, không phải cú pháp job engine có thật; `hold_ref` phải đến từ registry đáng tin.

### 28.5. Bước 3 — Source transaction

- Xác minh row_version vẫn đúng.
- Xóa/loại contact row/fields đúng scope.
- Ghi versioned tombstone/outbox cùng transaction.
- Không log raw oldValue.
- Không tự xóa Order/Payment transaction records ngoài quyết định.

### 28.6. Bước 4 — Downstream propagation

| Target | Action | Verification |
|---|---|---|
| Source Address DB | Delete exact record/fields | Readback không trả record đúng scope |
| Cache | Invalidate mọi scoped keys | Cached API không trả address cũ |
| Search index | Remove matching document/fields | Search query không còn hiển thị |
| Kafka consumer | Apply tombstone/watermark | Replay event cũ không hồi sinh |
| BI raw | Delete/migrate subject-linked rows | Có target count/status evidence |
| BI aggregate | Review linkability và necessity | Có quyết định dữ liệu còn hợp lệ hay không |
| Object export | Identify file/versions containing address | Xóa/rebuild theo scope và retention |
| Carrier A | Scoped request/acknowledgement | Không nhầm ACK với independent verification |
| Log/APM | Review historic raw content | Remediation/retention theo policy |
| Backup/DR | Snapshot policy, restore reconciliation | Synthetic restore drill và ledger |
| Staging | Review production-derived copy | Deletion/cleanup, ưu tiên synthetic fixtures |

### 28.7. Bước 5 — Tránh hồi sinh dữ liệu

Một Search Reindex job bắt đầu từ snapshot cũ. Nếu không đọc deletion ledger hoặc tombstone, nó có thể nạp lại address vừa xóa. Workflow cần áp **deletion_version** và policy reconciliation trước khi cho index/query phục vụ.

### 28.8. Bước 6 — Báo cáo trung thực

Giả sử kiểm chứng được source/cache/search/BI raw, nhưng Carrier A chưa cung cấp bằng chứng và backup snapshot còn lưu theo policy đã review. Không viết `DELETED_EVERYWHERE`.

Một phản hồi nội bộ:

```text
Deletion Job: DEL-TEST-009
Source scope: verified completed
Cache and search: verified completed
Raw analytics: verified completed
Partner: request acknowledged; execution not independently verified
Backup: remains under reviewed retention, restore reconciliation tested
Other copies: historical log scan pending
Overall: PARTIAL / awaiting defined closure criteria
Owner: data protection + logistics
No raw address/phone stored in deletion audit
```

Mẫu này mô tả **cách nói trung thực** và các trạng thái giả định, không phải dữ liệu production.

### 28.9. Điều có thể cải thiện ngay từ Create data

- Không phát raw address vào general event topic.
- BI dùng aggregate thay raw contact.
- Export theo assigned carrier/field/row, không tạo CSV tất cả khách.
- Ngăn logging full DTO.
- Synthetic test thay production dump.
- Tách contact khỏi transaction evidence với retention độc lập.
- Có data map và deletion job registry từ lúc thiết kế.

Khi giảm số bản sao **trước khi dữ liệu được tạo và chia sẻ**, việc xóa sau đó đơn giản, đáng tin và ít tốn kém hơn.

## 29. Ma trận kiểm thử Delete record

Một bài kiểm thử tốt phải xác minh **đúng scope, đúng authorization, đúng policy, đúng target outcome** và **không vô tình tạo bản copy mới**.

### 29.1. API, authorization và database

| Test | Tình huống | Kết quả mong đợi |
|---|---|---|
| **DR-01** | Actor xóa record thuộc tenant của mình với policy hợp lệ | Job scope đúng, source xóa theo contract |
| **DR-02** | Tenant A yêu cầu xóa object của B | Bị chặn, không tiết lộ object ngoài quyền |
| **DR-03** | Caller chỉ có quyền đọc | Không được xóa |
| **DR-04** | Không chứng minh được subject ownership | Không execute, yêu cầu review |
| **DR-05** | Client gửi `force_delete=true` | Không bypass eligibility |
| **DR-06** | Client gửi `ignore_hold=true` | Không bỏ hold có thẩm quyền |
| **DR-07** | Record đang phục vụ shipment active | Defer/partial theo policy |
| **DR-08** | Contact hết purpose nhưng payment ref còn cần | Chỉ xóa field đúng scope |
| **DR-09** | Record có multi-subject relation | Không cascade xóa ngoài scope |
| **DR-10** | Client gửi `object_ref=*` | Không thực thi mass delete |
| **DR-11** | SQL DELETE thiếu WHERE trong code review/test | Guard/build checks phát hiện |
| **DR-12** | FK shared reference | Không xóa nhầm linked business evidence |
| **DR-13** | Unexpected affected row count | Không tự report SUCCESS |
| **DR-14** | Row version thay đổi sau approval | Conflict/revalidate, không xóa record mới |
| **DR-15** | DB transaction rollback | Không ghi source deletion complete |
| **DR-16** | Client timeout sau commit | Retry idempotent, không duplicate effects |
| **DR-17** | Cùng job key với scope khác | Conflict/review thay vì trả job cũ |
| **DR-18** | Source row already absent theo đúng job/scope | Trạng thái idempotent có evidence |
| **DR-19** | Source trả 404 do wrong tenant | Không đánh dấu deletion complete |
| **DR-20** | Hold được release đúng phạm vi | Reassess eligibility rồi mới execute |

### 29.2. Event, cache, search và dữ liệu dẫn xuất

| Test | Tình huống | Kết quả mong đợi |
|---|---|---|
| **DR-21** | Source delete commit, outbox publisher lỗi | Event vẫn pending/retry có kiểm soát |
| **DR-22** | Delete event delivered hai lần | Consumer idempotent |
| **DR-23** | UPDATE v4 đến sau DELETE v5 | Không hồi sinh dữ liệu |
| **DR-24** | Tombstone biến mất quá sớm, replay event cũ | Test phát hiện resurrection risk |
| **DR-25** | CDC delete có before-image full contact | Kiểm tra/loại raw payload ngoài contract |
| **DR-26** | DLQ chứa old raw event | Xử lý lifecycle phù hợp |
| **DR-27** | Cache hit sau DB delete | Không trả plaintext từ cache |
| **DR-28** | Cache invalidation thất bại | Job PARTIAL, retry/guarded read |
| **DR-29** | Search index replica còn document | Query/target verification không PASS giả |
| **DR-30** | Rebuild search từ snapshot cũ | Reconcile deletion ledger |
| **DR-31** | Materialized view có phone/address | Propagate đúng scope |
| **DR-32** | BI raw dataset lưu subject-linked data | Target deletion/verification |
| **DR-33** | Aggregate nhóm nhỏ còn linkability | Review trước khi retain |
| **DR-34** | Feature store chứa output của subject | Xóa/recompute theo policy |
| **DR-35** | ML training dataset đã copy row | Inventory/decision, không chỉ xóa DB |
| **DR-36** | Event archive replay sau account closure | Không tái tạo data ngoài purpose |
| **DR-37** | Consumer mới được cấp topic | Không tự có quyền đọc raw deleted content |
| **DR-38** | Request tạo lại object ID cũ | Không bypass tombstone/authorization |
| **DR-39** | Consumer ack nhưng chưa xóa data | Verification phân biệt ACK và done |
| **DR-40** | Target unavailable lâu | PARTIAL/UNKNOWN, owner và alert |

### 29.3. File, vendor, backup và quyền riêng tư

| Test | Tình huống | Kết quả mong đợi |
|---|---|---|
| **DR-41** | Object versioned bị xóa key | Kiểm tra versions/markers, không ghi purged giả |
| **DR-42** | CSV có một record cần xóa | Rebuild/delete object theo scope, không xóa nhầm khác |
| **DR-43** | Export link revoked nhưng file đã tải | Downstream copy vẫn được xem xét |
| **DR-44** | Carrier nhận deletion request | Chỉ ghi ACK, không tự VERIFIED |
| **DR-45** | Carrier không phản hồi | Target UNVERIFIED và escalation |
| **DR-46** | Partner offboarding | Stop new transfers và xử lý old copies |
| **DR-47** | Backup chứa record đã xóa | Policy/retention và restore reconciliation đúng |
| **DR-48** | DR restore snapshot cũ | Record không được đưa vào served state sau reconciliation |
| **DR-49** | Deletion ledger không restore được | Drill fail/alert, không mở data cũ |
| **DR-50** | Crypto-erasure định hủy KEK chung | Impact guard chặn ngoài scope |
| **DR-51** | Chỉ xóa key reference | Không ghi crypto-erasure completed |
| **DR-52** | Key destroyed nhưng vendor có plaintext | Không báo xóa toàn bộ |
| **DR-53** | Log deletion event ghi full phone | Privacy test phát hiện và remediation |
| **DR-54** | Audit store có subject ID mapping | Access/retention kiểm tra |
| **DR-55** | Staging phục hồi production dump cũ | Xóa/kiểm soát production-derived copy |
| **DR-56** | Test fixture có data thật bị “mask nhẹ” | Review re-identification, ưu tiên synthetic |
| **DR-57** | Metrics label chứa email/object key nhạy cảm | Không ghi label ngoài contract |
| **DR-58** | Job được báo COMPLETED khi target còn pending | Status verification test fail |
| **DR-59** | User xóa nhầm và yêu cầu restore | Controlled restore chỉ theo policy |
| **DR-60** | Lỗi xóa trong incident xử lý dữ liệu lộ | Có containment/copy remediation, không chỉ source delete |

### 29.4. Phân biệt các loại test

- **Unit tests:** eligibility/state transitions, FK scope, tenant/role guards, idempotency.
- **Integration tests:** transaction/outbox/CDC, cache, search, object store.
- **Contract tests:** event/tombstone schemas, recipient identity, ACK semantics.
- **Security tests:** cross-tenant/subject, mass-delete, IAM, hold bypass.
- **Lifecycle tests:** trigger/retention, key scope, replay/restore, copy inventory.
- **Privacy tests:** synthetic marker không bị log/đưa vào audit và metrics.
- **Operational tests:** backlog, retries, partial failure, rollback/DR drill.
- **Verification tests:** expected target absence và status consistency.

### 29.5. Test không được chỉ kiểm tra HTTP status

Một `DELETE 204` có thể xảy ra khi controller chỉ update `is_deleted`, trong khi cache/search và vendor chưa thay đổi. Phải kiểm tra **post-delete visibility, internal target outcome, tombstone/replay, object copies, backup strategy và bằng chứng**.

## 30. Bài thực hành: thiết kế Delete record cho ứng dụng Spring Boot

**Bài toán:** Một nền tảng SaaS đa tenant quản lý vận đơn, contact giao hàng, đối soát và support. Dữ liệu được lưu ở PostgreSQL, Redis, search engine, Kafka, object storage và một cloud data warehouse. Carrier được duyệt nhận file export. Production tạo backup/DR, staging từng dùng production snapshot. Hiện endpoint `DELETE /addresses/{id}` chỉ đặt `deleted=true` và luôn trả `204`.

### 30.1. Nhiệm vụ

1. Viết **mục đích và phạm vi xóa** khi khách muốn loại một địa chỉ cũ.
2. Lập **data inventory/copy graph** cho source, cache, search, queue/DLQ, warehouse, export, logs, staging, backup, vendor.
3. Phân loại raw contact, transaction evidence, derived metrics, audit/tombstones và test data.
4. Thiết kế **scope model** gồm tenant, subject, object, field, purpose, version và retention policy.
5. Lập **eligibility matrix**: active shipment, completed shipment, payment evidence, support case, legal hold.
6. Thiết kế API nhận request và trả job status, phân biệt `202` với final completion.
7. Viết request/response DTO không nhận `force_delete` hoặc `ignore_hold` từ caller.
8. Viết guarded SQL `DELETE WHERE tenant AND object AND version` hoặc field-level update có lý do.
9. Thiết kế transaction và unique constraints cho idempotency, duplicate request và concurrent update.
10. Vẽ state machine có `DEFERRED`, `PARTIAL`, `VERIFIED`/`COMPLETED` theo tiêu chí rõ.
11. Thiết kế tombstone/outbox event metadata không chứa phone/address.
12. Thiết kế consumer chống out-of-order `UPDATE` đến sau `DELETE`.
13. Thiết kế invalidation và verification cho Redis/search.
14. Thiết kế cách loại record khỏi raw warehouse, derived outputs và small-cell aggregates.
15. Đề xuất xử lý một CSV export chứa 100 records nhưng chỉ một record đủ điều kiện xóa.
16. Thiết kế recipient/vendor request và status không nhầm `ACK` với `VERIFIED`.
17. Thiết kế backup/DR strategy, restore reconciliation và điều kiện mở lại dịch vụ.
18. Phân tích tại sao xóa một wrapped DEK/KEK có hoặc không đủ điều kiện crypto-erasure.
19. Thiết kế deletion audit metadata, lifecycle của chính audit/tombstones và privacy controls.
20. Viết ít nhất 20 tests gồm cross-tenant, hold bypass, retry, partial failure, replay, DR restore và raw logging.
21. Đề xuất metrics: target lag, source success, partial jobs, restore findings, unknown copies.
22. Thiết kế cách phản hồi yêu cầu khi có record còn được giữ hợp lệ theo một purpose khác.
23. Đưa ra runbook khi xóa nhầm data cần để giao hàng và khi vendor không hợp tác.
24. Nêu owner, evidence đã xác minh, pending gaps và residual risk.
25. Đề xuất thay đổi ở **Create/Share data** để những lần xóa tương lai ít target hơn.

### 30.2. Một đáp án hướng tiếp cận

```text
REQUEST:
  Actor authenticated, tenant/object ownership verified
  Deletion scope is one old shipping address and its copies

POLICY:
  Retention/hold/purpose eligibility reviewed
  Active shipment dependency checked
  Payment transaction evidence handled separately

SOURCE:
  Guarded transaction with version check
  No full oldValue logs
  Tombstone + outbox event in same DB transaction

DOWNSTREAM:
  Cache/search invalidation
  Raw warehouse delete/reconcile
  File export versions and vendor request review
  Prevent CDC/event replay resurrection

RECOVERY:
  DR restore isolated
  Deletion/correction ledger replayed
  Policies revalidated before serving

EVIDENCE:
  Source commit + post-delete read
  Target-specific status/evidence
  Unknown/vendor/backup limits named explicitly

OUTCOME:
  COMPLETED only when defined closure criteria met
  PARTIAL when required target is unverified
  Never claim deletion of every unknown physical copy
```

### 30.3. Ví dụ test case dạng Given/When/Then

```text
Given:
  Tenant A owns ADDR-TEST-007 and policy permits deletion.
  Redis/search/warehouse contain synthetic contact for that object.
  A delayed AddressUpdated(v4) and AddressDeleted(v5) exist.
  A DR snapshot predates the deletion.
When:
  Authorized actor requests deletion and job completes source stage.
  Downstream consumers receive deletion v5 and then late update v4.
  Disaster recovery test restores the old snapshot in isolation.
Then:
  Source row is absent for verified tenant and object.
  Late v4 cannot recreate the object.
  Cache/search/warehouse do not return the synthetic marker.
  Restore reconciliation prevents the old object being served.
  Vendor evidence remains pending until received and reviewed.
  Audit contains refs/status/policy version, not raw address/phone.
  Job state accurately reflects verified and unverified targets.
```

### 30.4. Mẫu báo cáo kiểm chứng học tập

```text
Module: Data deletion / Delete record
Asset: orders.shipping_address
Scope: tenant-scoped address record deletion
Policy version: 3

Verified in synthetic test:
  Object/tenant authorization
  Guarded source deletion
  Versioned tombstone and outbox
  Cache/search negative read after deletion
  Out-of-order event does not resurrect record
  Audit logs do not include synthetic contact payload

Pending:
  Warehouse backfill/replay full coverage
  Vendor acknowledgment and execution verification
  Backup restoration across older snapshot versions
  Historical raw logs and staging-copy inventory

Limitations:
  "Source deleted" does not mean every copy was destroyed
  Snapshot expiry and crypto-erasure need separate evidence
  No claim of universal legal compliance

Owners:
  Data Owner, Application Security, Platform,
  Data Governance, DR, Vendor Relations
```

Đây là **mẫu bài tập**, không mô tả đã chạy môi trường thực tế.

## 31. Những sai lầm thường gặp

| Sai lầm | Vì sao không đúng hoặc nguy hiểm | Hướng cải thiện |
|---|---|---|
| “DELETE 1 row nghĩa là dữ liệu biến mất mọi nơi.” | Có cache/index/export/backup/vendor | Copy inventory + per-target verification |
| “Soft delete là xóa hoàn toàn.” | Plaintext và SQL paths vẫn còn | Hard deletion/retention transition phù hợp |
| “Đặt `deleted_at` rồi không cần việc khác.” | Không xử lý bản sao | Tombstone, downstream lifecycle |
| “`204` tức hoàn tất toàn hệ.” | Downstream có thể bất đồng bộ | Job states và `202`/status đúng |
| “Bất cứ user nào có quyền xem đều được xóa.” | Delete là quyền riêng | Object/tenant delete authorization |
| “Lấy email làm WHERE là đủ.” | Email có thể dùng chung/đổi | Verified object ref + tenant/version |
| “Client khai `ignore_hold` thì được.” | Không có authority | Hold registry và eligibility |
| “Một field còn retention thì giữ toàn record.” | Giữ contact ngoài purpose | Field-level minimization |
| “Xóa địa chỉ nên cascade mọi order.” | Có thể mất transaction hợp lệ | FK/ownership review |
| “Retry không ảnh hưởng xóa.” | Có thể xóa nhầm version mới | Idempotency + version guards |
| “Không có target row là success.” | Có thể wrong tenant/404 | Evidence và scope validation |
| “Outbox giải quyết exactly-once.” | Retry và consumer duplicate còn | Dedup và reconciliation |
| “Delete event đã publish thì xong.” | Consumer có thể offline | Ack + post-delete verification |
| “Tombstone mãi là tốt.” | Metadata liên kết subject over-retention | Replay horizon/retention review |
| “Xóa tombstone ngay là tốt.” | Replay có thể hồi sinh data | Version watermark và restore policy |
| “CDC DELETE không chứa PII.” | Before-image có thể là full row | Connector/payload review |
| “Cache TTL đủ thay xóa.” | Dữ liệu còn đọc trong TTL | Invalidate và guard read |
| “Search DELETE xóa mọi snapshot.” | Replicas/segments/index backups | Engine-specific verification |
| “Aggregate chắc chắn anonymous.” | Small-cell và joins có thể suy ngược | Re-identification review |
| “Xóa khỏi training set là model quên data.” | Model artifact có thể còn ảnh hưởng | Scoped ML review/response |
| “Revoke URL là xóa file đã tải.” | Recipient vẫn có plaintext | Vendor/recipient lifecycle |
| “DELETE object key là xóa mọi version.” | Versioned buckets giữ lịch sử | Version/lifecycle handling |
| “Xóa DB row thì backup tự sạch.” | Snapshot cũ còn | Retention + restore reconciliation |
| “Backup immutable thì không cần quan tâm deletion.” | Vẫn có scope/restore nghĩa vụ | Governance và residual risk |
| “Hủy KEK chung cho một user.” | Làm mất access hàng nghìn records | Key granularity/impact assessment |
| “Xóa key ref là crypto-erasure.” | Material/copies còn | Key destruction evidence |
| “Mã hóa dữ liệu đủ để không cần xóa.” | Ciphertext/keys/plaintext copies còn | Purpose và lifecycle |
| “Audit phải giữ full dữ liệu cũ.” | Tạo bản raw mới | Metadata-only evidence |
| “Để xóa nhanh hãy dùng superuser.” | Blast radius/risk cao | Scoped service identity |
| “Không có DLP event là không có bản copy.” | Kênh chưa được instrument | Data map và independent verification |
| “Xóa production là staging tự xóa.” | Dumps ngoài chính sách | Test-data inventory |
| “Vendor trả ACK nghĩa họ đã xóa.” | Receipt khác execution | Status/evidence theo contract |
| “Lỗi target thì cứ đóng job.” | Gaps không được xử lý | PARTIAL/UNKNOWN + escalation |
| “Restore backup là rollback an toàn.” | Có thể hồi sinh deleted records khác | Isolated restore và reconcile |
| “Không có row nghĩa đã xóa physical bytes.” | MVCC/WAL/storage copies | Engine/threat-model specific assurance |
| “Xóa dữ liệu là mặc nhiên tuân thủ luật.” | Điều kiện khác theo context | Authorized policy/legal review |

## 32. Checklist triển khai Delete record

- [ ] Đã xác định **mục đích xóa** và điều kiện eligibility theo policy.
- [ ] Phân biệt Delete record với soft delete, masking, archive, revoke và crypto-erasure.
- [ ] Có inventory record, field, tenant, subject, purpose và các bản sao liên quan.
- [ ] Scope được xác minh bằng opaque object ref, tenant và object-level permissions.
- [ ] Không dùng email/phone hoặc raw ID client khai làm thẩm quyền duy nhất.
- [ ] Có quyền `DELETE` riêng, không mặc định từ `READ`.
- [ ] Đã kiểm tra retention trigger, active business purpose và hold có thẩm quyền.
- [ ] Không nhận `force_delete`, `ignore_hold`, `retention_forever` như quyền từ client.
- [ ] Có xử lý partial field deletion khi record chứa nhiều purpose.
- [ ] Multi-subject/shared records và FK dependencies đã được review.
- [ ] Có state machine phân biệt received/approved/source deleted/partial/completed.
- [ ] API không tuyên bố global completion chỉ từ `204`/`202`.
- [ ] Transaction xử lý row/version guard và kiểm tra affected count.
- [ ] Mass deletion có approved target list, row limits, dry-run và review theo rủi ro.
- [ ] Có idempotency key, retries an toàn và conflict handling.
- [ ] Có optimistic locking/concurrency để không xóa nhầm record mới.
- [ ] Có transactional outbox hoặc cơ chế bảo đảm marker không mất sau commit.
- [ ] Tombstone/event chứa metadata tối thiểu, không full before-image/contact.
- [ ] Consumer xử lý duplicate, event out-of-order và replay chống resurrection.
- [ ] Tombstone/ledger có lifecycle tương thích replay/backup horizon.
- [ ] Cache invalidation thực sự kiểm chứng, không chỉ publish event.
- [ ] Search/read models không còn trả dữ liệu qua supported read paths.
- [ ] Analytics raw/derived/feature/vector stores được phân loại và quản trị theo scope.
- [ ] Aggregate được đánh giá linkability trước khi coi không còn subject-level.
- [ ] Object exports có owner, scope, versions, temporary files và retention.
- [ ] Revoke links không bị hiểu nhầm là xóa các bản đã tải.
- [ ] Recipient/vendor status phân biệt request/ack/verified/unknown.
- [ ] Backup/snapshot/DR policy và key recovery phù hợp.
- [ ] Restore reconciliation được test trước khi mở lại service.
- [ ] Không dùng crypto-erasure nếu key scope/copies không chứng minh điều kiện.
- [ ] Không hủy KEK/DEK chung gây hại cho records còn cần hợp lệ.
- [ ] Log, APM, SQL bind parameters và exception không ghi raw giá trị đã xóa.
- [ ] Deletion audit lưu actor/job/policy/target outcome tối thiểu, không full oldValue.
- [ ] Deletion registry, evidence, tombstone và metrics có IAM, classification, retention.
- [ ] Không dùng customer ID/phone/email làm metric labels hoặc full URLs.
- [ ] Có test cross-tenant, authorization, hold, cascade/FK và mass-delete guards.
- [ ] Có test retry, transaction rollback, concurrency, duplicate/out-of-order events.
- [ ] Có negative readback tests cho cache/search/warehouse và source.
- [ ] Có test object versions, export scope, vendor workflow và DLQ.
- [ ] Có DR restore drill với deletion ledger và policy reconciliation.
- [ ] Test/staging ưu tiên synthetic data, không tự copy raw production.
- [ ] Có trạng thái `PARTIAL`/`UNVERIFIED` khi evidence chưa đủ.
- [ ] Có incident runbook cho xóa nhầm, data resurrection và residual leakage.
- [ ] Có owner, target verification standard, policy version và review trigger.
- [ ] Đã tối thiểu hóa data ngay từ Create/Share để giảm số copy phải xóa về sau.
- [ ] Không tuyên bố xóa mọi byte/thiết bị/bên nhận hoặc compliance hoàn chỉnh khi chưa có cơ sở.

## 33. Tổng kết: Delete record là một quy trình có phạm vi và bằng chứng

Có thể ghi nhớ **sáu câu hỏi**:

1. **What:** Record/field/subject/tenant nào được yêu cầu xóa và phiên bản nào?
2. **Why and when:** Retention, purpose, quyền, hold hoặc trigger nào quyết định eligibility?
3. **Who:** Actor/job nào có quyền quyết định và thực thi?
4. **Where:** Source, cache, index, queue, warehouse, export, vendor, test, log, backup nào có dữ liệu?
5. **How:** Hard/partial delete, tombstone, outbox/CDC, recipient workflow và restore reconciliation xử lý thế nào?
6. **Proof:** Có evidence nào cho từng target và còn những `PARTIAL`, `UNKNOWN` hoặc ngoại lệ nào?

**Ghi nhớ:** **Delete record không kết thúc ở câu lệnh SQL, cờ `is_deleted` hoặc HTTP `204`.** Xóa an toàn cần **xác minh đúng phạm vi và thẩm quyền, điều kiện retention/hold, transaction/khóa ngoại, idempotency, tombstone chống replay, propagation tới bản sao, kiểm thử backup/restore và audit chỉ chứa metadata tối thiểu**. Một kết luận đúng phải phân biệt **source deleted, targets verified, exceptions và residual gaps**. Hiệu quả bền vững nhất vẫn bắt đầu từ **không thu/không tạo/không chia sẻ dữ liệu thừa**, để các bản ghi thực sự cần xóa có ít đường lan truyền và có thể xử lý theo toàn bộ vòng đời.





