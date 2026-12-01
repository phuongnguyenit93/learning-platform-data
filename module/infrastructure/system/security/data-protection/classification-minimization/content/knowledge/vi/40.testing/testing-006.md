# Test retention: Kiểm thử thời hạn lưu giữ và xử lý dữ liệu sau khi hết mục đích

Một nền tảng đặt lịch sử dụng Spring Boot, PostgreSQL, Redis, Kafka, S3-compatible object storage và một nhà cung cấp gửi thông báo. Nhóm vận hành cấu hình **retention 30 ngày** cho một bảng log và thấy job cleanup hoàn tất mỗi đêm. Từ đó nhóm kết luận dữ liệu đã được xóa sau 30 ngày. Nhưng log gateway giữ một bản khác; Kafka dead-letter topic lưu message lỗi lâu hơn main topic; BI warehouse dùng bản sao riêng; một backup khôi phục bản ghi cũ; vendor notification giữ lịch sử theo hợp đồng của họ. Ngoài ra một số records cần được bảo toàn vì một legal hold được duyệt. Job chạy thành công, nhưng **retention theo toàn bộ vòng đời chưa được kiểm chứng**.

**Test retention** là hoạt động thiết kế và thực thi các phép thử có bằng chứng nhằm xác minh rằng dữ liệu được **thu thập, sử dụng, lưu, chuyển, chuyển tầng, hạn chế xử lý, xóa hoặc bảo toàn theo đúng thời hạn, điểm kích hoạt, mục đích, phân loại và ngoại lệ hợp lệ** ở từng bản sao liên quan. Kiểm thử không chỉ chạy hàm delete sau một khoảng thời gian. Nó phải xem bản ghi **không bị xóa quá sớm**, **không còn được dùng sai khi hết mục đích**, **được dọn đúng phạm vi khi đến hạn**, **không bị hồi sinh khi replay/restore**, và **không được tuyên bố đã xóa vật lý ở nơi chưa thể xác minh**.

Đây là bài thuộc chương **Testing** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module tập trung chính sách phân loại và tối thiểu hóa từ inventory, labels, purposes và sharing đến masking, hạn chế thu thập, retention, xóa dữ liệu cùng bảo vệ log, copies và test datasets. Vì vậy, **Test retention** phải kiểm ở góc nhìn data lifecycle: **data asset → approved purpose → start trigger → retention policy → copies/sinks → disposition → evidence**.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **retention period, retention trigger, expiry, deletion request, processing restriction, legal hold, backup expiration và physical erasure**.
- Thiết kế ma trận retention theo **classification, data categories, purpose, source, recipient, region, active/inactive state và hold**.
- Xác định **time zero (T0)** chính xác, clock/timezone/DST/leap year và nghĩa của inclusive/exclusive expiry boundaries.
- Kiểm thử **không xóa sớm** và **không giữ quá hạn**, bao gồm dữ liệu cập nhật, dịch chuyển qua trạng thái, pseudonymized/derived data.
- Dùng **fake Clock, deterministic tests, property-based/boundary tests, integration tests và controlled cleanup** với dữ liệu synthetic.
- Kiểm tra thực tế trong **PostgreSQL, partitions, soft delete/tombstones, cache, object versions, search/RAG, logs/APM, Kafka/RabbitMQ/SQS, backup/restore và vendor**.
- Tách **logical deletion / use restriction / disposal pending / verified absent for scope** khỏi một claim toàn hệ không đủ bằng chứng.
- Viết **SQL, Java Spring Boot/JUnit 5, YAML/JSON contracts, pseudocode và Mermaid**, kết hợp scheduling và observability.
- Thiết kế **100 test cases**, incident runbooks, case study, KPI và checklist nghiệm thu.
- Thực hiện kiểm thử an toàn: không tự purge production hoặc bản ghi chịu legal hold, không đưa raw PII/secret vào CI logs.

> **Giới hạn:** Bài không ấn định retention 30/90/365 ngày là chuẩn pháp luật. Các khoảng thời gian trong ví dụ đều là **giả lập để minh họa logic**; chính sách thật phải được xác nhận theo mục đích, phân loại, hợp đồng, nghĩa vụ pháp lý và người có thẩm quyền. Không chạy thao tác destructive trên dữ liệu production chỉ để có bằng chứng PASS.

## 1. Retention cần được kiểm thử theo những chiều nào?

**Retention policy** trả lời: loại dữ liệu nào được giữ, để phục vụ mục đích gì, ở đâu, bắt đầu tính từ khi nào, thời hạn và điều kiện kết thúc nào áp dụng, ai được truy cập, ngoại lệ/hold gì tồn tại, và khi đến hạn xử lý ra sao.

### 1.1. Năm trục kiểm thử

1. **Đối tượng:** data field, record, file, aggregate, log, cache, message, archive, backup, embedding hoặc vendor copy.
2. **Căn cứ:** classification, approved purpose, legal/contractual duties, recipient và storage policy.
3. **Thời gian:** trigger T0, expiry time, evaluation time, processing window, cleanup cadence/latency.
4. **Trạng thái:** active, corrected, purpose-ended, retention-only, held, restricted, scheduled, deleted, verified.
5. **Bằng chứng:** nơi và quyền xác minh, phương pháp, version, số bản, timestamp, uncertainty.

### 1.2. Không phải mọi dữ liệu có một đồng hồ chung

| Nhóm dữ liệu | Trigger có thể dùng theo policy | Vì sao không chọn tùy ý? |
|---|---|---|
| Booking record | Ngày đóng giao dịch hoặc kết thúc nghĩa vụ | Không nhất thiết là ngày tạo row |
| Customer support case | Case closed/last action được định nghĩa | Re-open có thể đổi trạng thái, không tự reset |
| Access log | Event created/ingested theo policy | Ingest delay khác event time |
| Marketing consent record | Revocation hoặc kết thúc approved purpose | Có thể cần giữ evidence có giới hạn |
| Export file | Job completed/delivered và approved lifetime | Source record vẫn còn độc lập |
| Queue message | Publish/receive/expiration theo broker semantics | Retry/DLQ có bản sao khác |
| Cache entry | Write/refresh TTL hoặc source invalidation | TTL không luôn thỏa delete/correction |
| Backup | Backup creation/retention rotation | Restore có nguy cơ hồi sinh dữ liệu cũ |
| Test fixture/artifact | Test run completion/teardown | CI logs/screenshots có copy khác |
| Legal hold record | Hold start/lift và post-hold re-evaluation | Không purge khi hold hợp lệ còn hiệu lực |

### 1.3. Retention không đồng nhất với “delete after N days”

Một hệ có thể cần bảo toàn record theo nghĩa vụ, nhưng ngừng sử dụng nó trong analytics/marketing từ trước. Có trường hợp business record hết mục đích và phải được xóa theo policy, trong khi một audit evidence tối thiểu còn được giữ theo căn cứ riêng. **Test phải tách giữ dữ liệu và quyền tiếp tục xử lý.**

## 2. Phân biệt các trạng thái và claim

| Thuật ngữ | Định nghĩa vận hành | Test không được suy ra |
|---|---|---|
| ACTIVE | Dữ liệu còn cần cho approved purpose | Mọi consumer được đọc |
| RETENTION_ONLY | Lưu theo căn cứ giữ nhưng hạn chế xử lý | Được dùng marketing/AI |
| LEGAL_HOLD | Bảo toàn trong scope hold được duyệt | Có thể xóa khi job thấy expired |
| EXPIRED | Điều kiện expiry theo policy đã đến | Physical bytes đã erased |
| PENDING_DISPOSAL | Đã lên lịch cleanup | Cleanup đã thành công |
| USE_RESTRICTED | Consumer được chặn dùng dữ liệu | Mọi bản sao đã xóa |
| SOFT_DELETED | Đánh dấu không phục vụ trong app | DB row, index, logs đã xóa |
| TOMBSTONED | Có tín hiệu delete trong log/stream | Log compaction đã xóa mọi byte |
| LOGICALLY_REMOVED | Không xuất qua API/query trong scope | Backup/vendor cũng gone |
| VERIFIED_ABSENT_FOR_SCOPE | Không thấy data bằng verifier/method có quyền ở sink cụ thể | Không tồn tại bản nào nơi khác |
| RETAINED_IN_BACKUP | Bản có thể tồn theo backup lifecycle | Active processing vẫn được phép |
| UNKNOWN | Chưa đủ bằng chứng | Có thể ghi false/true tùy tiện |

### 2.1. Đừng lấy HTTP 404 làm bằng chứng erase

Một actor tenant A không được quyền xem record B thường nhận 403/404 dù B vẫn còn. Verification phải dùng **approved scoped verifier** hoặc data lifecycle evidence có đủ quyền; đồng thời không dump raw record vào report.

### 2.2. Không xóa sớm cũng quan trọng như không xóa muộn

Một job sai timezone có thể xóa bằng chứng cần giữ trước deadline; một policy sai trigger có thể kéo dài thời gian lưu cả năm. Test retention phải có **positive keep assertions** trước hạn và **negative presence/use assertions** sau hạn, cùng các hold conditions.

### 2.3. Không hứa immediate per-record physical erase ở mọi medium

Append-only broker, immutable backups, WORM storage, snapshots hoặc vendor copies có thể không hỗ trợ xóa từng record tức thời. Mô tả retention/restore safeguards và contract-approved exceptions, trạng thái **PENDING/UNKNOWN**; không claim gì vượt evidence.

## 3. Data lifecycle model cho retention testing

~~~mermaid
flowchart TD
    A["Data inventory + classification"] --> B["Approved purpose / recipient"]
    B --> C["Collect minimal source data"]
    C --> D["Active processing"]
    D --> E{"Purpose/retention event?"}
    E -- "No" --> D
    E -- "Correction" --> F["Update source version + downstream"]
    F --> D
    E -- "Purpose ended / expiry" --> G["Re-evaluate policy and holds"]
    G --> H{"Valid preservation obligation?"}
    H -- "Yes" --> I["Retention-only / scoped hold"]
    I --> J["Review hold expiry and restrictions"]
    J --> G
    H -- "No" --> K["Schedule safe disposal"]
    K --> L["Source + derived copy handling"]
    L --> M["Scoped verification"]
    M --> N{"Evidence complete?"}
    N -- "Yes for known sink" --> O["VERIFIED_FOR_SCOPE"]
    N -- "No" --> P["PARTIAL/UNKNOWN + owner"]
    D --> Q["Logs, cache, queue, vendor, backups"]
    Q --> L
~~~

### 3.1. Retention lifecycle có nhiều bản

Source database row chỉ là một node. Derived data có thể xuất tại:
- Event outbox, Kafka/RabbitMQ/SQS main queue, retry/DLQ.
- Analytics/BI, materialized views, aggregates, data lakes.
- Redis, CDN, search index, RAG/vector embedding.
- API/export file, signed download, email attachment.
- Logs, metrics, traces, APM/vendor incident tickets.
- Test/dev/staging fixtures, CI reports, screenshots.
- Database replica, snapshot, backup, archive, vendor copies.

### 3.2. Retention liên quan tới data minimization

Dữ liệu không cần thu ngay từ đầu thì không cần tạo retention obligation cho các bản sao đó. Nếu BI chỉ cần monthly aggregate, test pipeline **không dựng raw customer snapshot trong staging**. Xóa sau 7 ngày không bù hoàn toàn việc đã over-share.

### 3.3. Retention theo mục đích, không chỉ storage class

Cùng email có thể cần cho liên lạc đặt lịch trong thời hạn hợp lệ, nhưng không được giữ trong marketing exports hoặc debug logs lâu như source business record. Test field, purpose và recipient cụ thể.

## 4. Thiết kế data-retention matrix

Một ma trận tốt phải nêu **policy source, owner, T0, retention duration, safe disposition, preservation exception, copy scope và verification**.

| Data asset | Purpose | T0 minh họa | Disposition theo policy | Test chính |
|---|---|---|---|---|
| Booking source row | Business record | Closure được xác minh | Purge/retain-only tùy nghĩa vụ | T0/version, hold, delete |
| Support note | Case resolution | Case closed | Remove/restrict derived copies | Reopen/notes reuse |
| Login audit | Security accountability | Event/ingest time theo policy | Expire log/index | Clock/agent latency |
| Reminder job | Approved notification | Job ready/completed | Remove obsolete retry payload | Backlog/revoke |
| CSV export | Approved report delivery | Export creation/delivery | Delete artifact/versions | Signed URL/versions |
| Redis cache | Performance | Write/refresh | TTL/explicit invalidation | Stale correction/delete |
| RAG chunk | Approved search | Source update/version | Reindex/delete or restrict | ACL/current version |
| CI test artifact | QA evidence | Build finished | Delete under QA policy | Runner/volume/log |
| Broker backup | Recovery | Snapshot created | Rotate/expire under approved policy | Restore reappearance |
| Vendor copy | External processing | Contract-defined event | Return/delete/attestation | Per-recipient evidence |

### 4.1. Matrix fields không được tự đoán

Cần data owner, privacy/records/legal và vendor owner xác nhận cụ thể, không suy từ topic name hoặc database table. Nếu T0, duration hoặc hold authority UNKNOWN, test phải ghi **POLICY_UNSPECIFIED / REVIEW**, không chọn 30 ngày cho tiện.

### 4.2. Tạo test contract từ matrix

Cho mỗi row, tạo:
- Fixture có synthetic record ID và dataClass.
- Clock T0 và expiry instant.
- Expected state trước/sau expiry.
- Set of approved copies/recipients.
- Hold status và change history.
- Actual query/inspection method.
- Acceptance criterion với scope/latency.

### 4.3. Derived data có retention riêng

Một monthly count aggregate có thể hợp lệ giữ lâu hơn raw PII nếu không còn khả năng liên kết/inference đáng kể; cần đánh giá risk. Không tự chuyển cùng retention giữa tất cả derivatives.

### 4.4. Không coi encryption là retention control

Mã hóa bảo vệ tính bí mật nhưng không định nghĩa khi nào data được xử lý/xóa. Key rotation hoặc KMS alias đổi không tự chứng minh mọi file/replica đã trở thành inaccessible.

## 5. Thời điểm T0: bắt đầu đếm khi nào?

Sai T0 là nguyên nhân phổ biến khiến retention test tưởng pass.

### 5.1. Những trigger thường gặp

- **createdAt:** thời điểm row/event được tạo.
- **occurredAt:** thời điểm nghiệp vụ xảy ra.
- **ingestedAt:** thời điểm hệ nhận dữ liệu.
- **completedAt:** transaction/job/case đóng.
- **lastRelevantActivityAt:** hành động cuối hợp lệ theo policy.
- **consentRevokedAt:** khi quyền xử lý bị rút trong use case thích hợp.
- **accountClosedAt:** account lifecycle event.
- **holdReleasedAt:** thời điểm có lệnh release hợp lệ, sau đó re-evaluate.
- **backupCreatedAt:** thời điểm snapshot/backup hình thành.

Không tự thay **createdAt** bằng **updatedAt**: một lần chỉnh lỗi chính tả có thể không được phép reset expiry vô hạn.

### 5.2. Event time khác processing time

Một event phát sinh lúc 23:59 nhưng ingest lúc 00:10 hôm sau; dùng thời điểm nào phụ thuộc policy. Nếu event có client-provided occurredAt, cần đánh giá độ tin cậy; không dùng timestamp không xác minh làm nguồn quyết định xóa/hạn quyền.

### 5.3. T0 phải có lineage

Lưu trusted **source event ref/version, relevant business event, policy version và approved time source** đủ để kiểm tra. Một timestamp in-line trong document do client gửi không tự authoritative.

### 5.4. Test event ordering

Nếu closure event v19 đến muộn sau reopen v20, job không được áp retention của trạng thái cũ lên record đang active/held. Test out-of-order, duplicate và delayed events.

## 6. Mô hình thời gian: Instant, timezone, ngày lịch và DST

### 6.1. Quy ước so sánh

Một chính sách tính expiry chính xác theo instant có thể quy định:

~~~text
expiresAt = triggerInstant + approvedDuration
isExpired = now >= expiresAt
isBeforeExpiry = now < expiresAt
~~~

Đây là **quy ước ví dụ**; chính sách thật phải xác nhận inclusive/exclusive boundary và mọi grace/cleanup window. Không mặc định addDays calendar bằng duration 24 giờ khi có DST.

### 6.2. Phân biệt Duration với Period

- **Duration.ofHours(24):** 24 giờ thực.
- **Period.ofDays(1):** một ngày lịch trong timezone liên quan, có thể là 23/25 giờ khi DST.
- **Plus months:** tháng lịch độ dài khác nhau, xử lý ngày cuối tháng theo quy tắc của thư viện và policy.

Các test cần phản ánh semantics được business/records authority phê duyệt.

### 6.3. Timezone Việt Nam và hệ toàn cầu

Ứng dụng có thể hiển thị ngày theo Asia/Ho_Chi_Minh nhưng lưu PostgreSQL TIMESTAMPTZ (instant). Khi policy nói “hết ngày địa phương”, cần chuyển start/end local day sang **instant theo timezone đã chỉ định**, không so string date UTC tùy tiện.

### 6.4. DST, leap day và clock skew

Dù một region không dùng DST, service/vendor khác có thể dùng timezone có DST. Test:
- Day spring-forward và fall-back.
- 29/02 và ngày cuối tháng/năm.
- Timestamp sớm/muộn vài mili-giây.
- NTP clock skew.
- Scheduled job chạy trước/sau cutoff.
- Event timestamp ngược thứ tự.

### 6.5. Fake Clock cho unit tests

Dùng injected Clock/fake time source thay Thread.sleep hay thay giờ máy. Wall clock production có thể nhảy; scheduling/backoff/lease thường cần monotonic time để đo interval runtime, còn retention deadline cần trusted instants.

## 7. Expiry vs cleanup run: thời điểm đủ điều kiện khác thời điểm được dọn

Một record có thể **EXPIRED** lúc 00:00 nhưng batch janitor chỉ chạy 02:00. Khi đó:
- Data access phải bị giới hạn kể từ thời điểm policy yêu cầu, không vì janitor trễ mà vẫn dùng hợp pháp.
- Physical cleanup có thể có một **approved disposal window/SLO**, được đo riêng.
- Dữ liệu trong backup hoặc immutable archive có lifecycle riêng.
- Hold/retention-only có thể làm record không thuộc batch purge.

### 7.1. Test ba thời điểm

~~~text
T0             : event closure time
T_exp          : computed expiry
T_exp - epsilon: must still obey preservation policy
T_exp          : must stop expired-purpose use
T_exp + delta  : scheduled disposition expected within approved window
~~~

### 7.2. Không đặt grace tùy tiện

Grace/cadence cần được quy định trong policy hoặc vận hành được duyệt. Không thêm “7 ngày buffer” vì test chạy khó ổn định rồi dùng để kéo dài retention.

### 7.3. Job success không đủ

Một cleanup job trả status SUCCESS khi scan xong 100 rows, nhưng một partition, retry queue, replica hoặc S3 object version còn dữ liệu. Test phải kiểm **affected records/count, per-sink disposition, error retry và verifier evidence**.

### 7.4. Xóa quá sớm có thể phá nghĩa vụ

Nếu job sử dụng điều kiện expired **sai timezone/T0** có thể purge record chưa đến hạn hoặc đang hold. Test must-not-delete với fixtures ngay trước cutoff và hold, không chỉ test xóa after expiry.

## 8. Retention test oracle: một lời khẳng định phải kiểm được

**Test oracle** là định nghĩa độc lập về expected behavior dựa trên approved retention contract, không sinh từ implementation đang test.

~~~yaml
test_case_ref: RETENTION-BOOKING-BOUNDARY-001
environment: isolated-integration
data_fixture_ref: synthetic-booking-close-v19
classification_ref: CUSTOMER_PERSONAL
purpose_ref: BOOKING_RECORD_MAINTENANCE
retention_policy_ref: BOOKING_RECORDS_POLICY_V3
trigger:
  source_event_ref: booking-close-synthetic
  trigger_kind: VERIFIED_BOOKING_CLOSED
  trigger_instant: "2026-11-01T00:00:00Z"
expiry:
  calculation_ref: APPROVED_FIXED_DURATION_EXAMPLE
  expected_expiry_instant: "2026-12-01T00:00:00Z"
  test_only_duration_days: 30
holds:
  active: false
expected:
  before_expiry: NOT_PURGED
  at_expiry: EXPIRED_PURPOSE_USE_RESTRICTED
  disposal_within_approved_window: true
  evidence_by_sink_required: true
  deletion_claim: SCOPE_LIMITED
limitations:
  - synthetic time duration is not a legal policy
  - broker backups and vendor copies tested separately
~~~

### 8.1. Không tự biến 30 ngày minh họa thành policy thật

Nếu YAML minh họa có 30 ngày, tài liệu vận hành phải liên kết tới approved policy; tests chính thức dùng value được tải từ registry hoặc static contract đã được owner review. Nếu copy literal 30 sang mọi data class thì policy bị sai.

### 8.2. Expected conditions phải kiểm cả preservation

Test record vừa hết 29 ngày 23:59 vẫn không bị cleanup trái quy định; record đúng hạn bị restrict/dọn theo policy. Nếu chỉ test aged data bị xóa, một implementation **DELETE tất cả** vẫn có thể PASS.

### 8.3. Policy authority độc lập với data plane

Một query tính expiry và một test tính expected cùng từ cùng lỗi copy-paste có thể PASS giả. Dùng reviewed fixtures/expected instants độc lập, property-based invariants và reviewer kiểm business semantics.

## 9. Phân loại test: unit, integration, E2E và audit

| Lớp test | Điều cần kiểm | Giới hạn |
|---|---|---|
| Policy/unit | Trigger, expiry, hold precedence, cutoff | Không biết DB thực |
| Clock/timezone | Calendar math, DST, leap years | Không kiểm scheduler |
| Repository/DB | WHERE, transactions, RLS, affected rows | Không biết Kafka/vendor |
| Scheduler/janitor | Scan eligibility, batch, backoff/idempotency | Không đảm bảo all copies |
| Cache/search | TTL/invalidation, stale read | Không kiểm source backups |
| Queue/DLQ | Retention, redrive, current purpose | Không chứng minh physical erase |
| Object/file | Versions, lifecycle transitions, ACL | Vendor/downloads ngoài scope |
| CI/artifact | Cleanup/report provenance | Không biết production devices |
| Vendor contract | Request/receipt/attestation | ACK không là verified erase |
| Backup/restore | Reappearance guard, read restriction | Copy immutable vẫn tồn |
| End-to-end | Source → copies → evidence per sink | Có unknown sinks |
| Security audit | Least privilege/hold/exception change | Metadata không là physical deletion |

### 9.1. Coverage theo data flow

Một unit test 100% line coverage cho ExpiryCalculator không nói DLQ có còn PII hay không. Đo **source/sink/retention rule/hold/trigger/recipient coverage** và ghi unknown rõ.

### 9.2. Test lifecycle không được tạo data leak mới

Không dùng production PII làm fixture thường lệ, không dump table row vào console/JUnit XML và không gửi raw canary ra dịch vụ bên ngoài chưa approved. CI artifacts và screenshots cũng có retention/ACL.

### 9.3. Environment parity

Một H2 database hoặc mock S3 có thể khác PostgreSQL partition/row security và S3 versioning; cần integration tests với systems có semantics thích hợp, đồng thời report limitations. Không claim production backup behavior từ emulator tests.

## 10. Synthetic fixtures và deterministic test setup

### 10.1. Fixtures tối thiểu

Một bộ nên có:
- Hai synthetic tenants A/B.
- Record chưa đến hạn, đúng cutoff, quá hạn.
- Record có **legal hold** active và vừa released.
- Record bị **correction, deletion request, account close, case reopen**.
- Data classes khác nhau (contact, notes, audit, secrets giả).
- Retry/DLQ/outbox pending, cache stale, search index, export object versions.
- Production-like **backup restore** trong isolated environment.
- Fake vendor có approved recipient và deletion receipts.
- Synthetic canary gắn fake record để kiểm bản sao.
- Read replica/consumer lag được mô phỏng/kiểm thử theo scope.

### 10.2. Positive control rất cần thiết

Nếu test “expired data không có trong API” nhưng fixture chưa được tạo hoặc actor không có quyền, 404 không nói gì về retention. Phải xác minh record tồn tại/visible **trước thời điểm expiry** và verifier đúng quyền.

### 10.3. Không thay thời gian thật của máy CI

Injected Clock, fake scheduler hoặc transaction time abstraction giúp tests deterministic. Chỉnh clock host có thể ảnh hưởng TLS, secrets, các containers và build pipeline; không cần làm vậy.

### 10.4. Fixture cleanup và test retention của chính fixture

Test khi kết thúc có thể để lại container volumes, DB WAL, broker topics, object versions và CI screenshots. Đưa chính **test artifact lifecycle** vào inventory, không coi môi trường ephemeral là auto-erased.

## 11. Test retention boundaries: các ca phải có

| Trạng thái | Tại thời điểm | Expected theo policy minh họa |
|---|---|---|
| Bắt đầu | T0 | Không purge |
| Trước hạn | T_exp − 1 ns | Không purge vì time |
| Đúng hạn | T_exp | Expired/use gate |
| Sau hạn | T_exp + 1 ns | Eligible for disposal nếu không hold |
| Hold trước hạn | T_exp − 1 ns | Bảo toàn dưới hold |
| Hold sau hạn | T_exp + delta | Không purge khi hold còn |
| Release hold | T_release | Re-evaluate; không auto destroy nếu căn cứ khác |
| Purpose revoked | T_revoke | Hạn chế sử dụng theo scope ngay khi có hiệu lực |
| Reopen case | T_reopen | Dùng policy transition đã duyệt |
| Source corrected | T_update | Derived copies invalidated/updated |
| Restore old snapshot | T_restore | Không tái phục vụ stale data trái policy |
| Unknown trigger | bất kỳ | REVIEW/RESTRICT, không đoán deadline |

### 11.1. Một phép so sánh có thể gây bug

Nếu code dùng **now > expiresAt** thay vì **now >= expiresAt**, tại đúng cutoff dữ liệu vẫn được coi active. Test mili-giây/nanosecond boundaries phát hiện sai lệch (tùy precision DB/application).

### 11.2. Có thể có precision mismatch

PostgreSQL TIMESTAMPTZ thường lưu precision microseconds, trong khi Java Instant có nanoseconds. Test nên định nghĩa rounding/truncation expected và tránh fake nanos không lưu đúng trong DB. Không chỉnh policy chỉ để bù sai logic.

### 11.3. Calendar months khác fixed days

Nếu policy “6 tháng lịch”, dữ liệu từ 31/8 có expiry theo rule chuyển tháng rõ; không dùng **180 ngày** mà không được duyệt. Test ngày cuối tháng, leap day và timezone.

## 12. Kiểm thử quyền và bảo toàn khi có legal hold

### 12.1. Hold precedence

Thông thường một hold hợp lệ có thể chặn physical deletion dù record đã đến hạn; nhưng **không tự hợp thức hóa mọi xử lý mới**. Các rules cụ thể phải do authority xác nhận. Test permission to preserve và permission to use riêng.

### 12.2. Hold scope

Hold có thể áp cho:
- Một record/entity cụ thể.
- Một case/cohort đã phê duyệt.
- Một data class, location hoặc time window.
- Một legal matter và custodian nhất định.

Không lấy một hold không liên quan làm lý do giữ toàn bảng vô hạn. Test wrong-scope hold không block cleanup của records khác.

### 12.3. Hold release race

Nếu hold được release trong lúc janitor scan batch, cần transaction/isolation hoặc final status check trước delete. Test race, stale cache hold state, duplicate release events và conflicting approvals.

### 12.4. Retention-only policy

Một record được preserve cho audit không được gửi lại marketing provider hoặc AI training. Test consumers theo purpose; query 403/404 có thể là **use restriction**, không phải deletion.

### 12.5. Audit holds không chứa dữ liệu đã xóa

Hold registry nên dùng approved recordRef/matterRef, policyVersion, effective times và approver; không copy raw content vào hold reason/notes. Test ACL và retention của hold evidence.

### 12.6. Không tự hủy khi không biết policy

Một missing/ambiguous hold status nên dẫn tới **safe escalation/review** theo policy. Không hardcode “unknown hold = false” để janitor xóa; cũng không giữ vô thời hạn mà không gán owner và deadline.

## 13. Database retention: soft delete, hard delete và quyền truy cập

**PostgreSQL** có thể áp retention bằng UPDATE trạng thái, DELETE, partition drop hoặc archive. Mỗi cách có semantics và bằng chứng khác nhau.

### 13.1. Soft delete không phải physical erasure

Một row có **deleted_at** hoặc **status=DELETED** vẫn có thể nằm trong table, indexes, WAL, cache, read replica, backup và query bypass. Test:
- API/BI consumers không còn phục vụ data ngoài purpose.
- DB role đặc quyền chỉ đọc theo case authorization.
- Scheduled purge thực hiện đúng policy nếu không hold.
- Stale SQL queries không quên WHERE/row scope.
- Audit vẫn có minimal evidence nếu căn cứ hợp lệ.

### 13.2. Hard delete vẫn có các bản khác

DELETE trong PostgreSQL làm row không còn visible theo MVCC khi transaction commit, nhưng chưa chứng minh mọi physical storage/WAL/replica/backups đã bị xóa bit ngay. Test đúng mức **DB query absence theo quyền/snapshot** và downstream lifecycle; không hứa secure wipe.

### 13.3. Partition retention

Date-partitioned table có thể dùng detach/drop partition để xử lý dữ liệu cũ hiệu quả, nhưng sai partition key hoặc retention trigger có thể xóa nhiều bản chưa đến hạn. Test:
- Partition boundary và timezone.
- Active hold nằm trong partition sắp drop.
- Mixed-retention records trong cùng partition.
- Partition default/late arriving events.
- Partition archive/backup sau drop.
- Queries trên partition mới/partition cũ còn đúng.

Một partition chỉ nên drop nếu toàn bộ dữ liệu trong đó đủ điều kiện theo policy và hold. Nếu không, cần chiến lược khác.

### 13.4. Foreign keys và cascades

**ON DELETE CASCADE** có thể xóa thêm records còn phải giữ, hoặc blocked FK khiến janitor không dọn được. Test quan hệ, thứ tự cleanup, referential constraints và preservation obligations. Không tắt constraints tùy tiện chỉ để cleanup pass.

### 13.5. RLS và verifier

Một query SELECT COUNT(*) từ reporting role có thể thấy zero vì RLS, không có nghĩa DB hết row. Verification workflow phải có privileged **authorized scoped verifier**, ghi aggregate/method, không dump raw PII hoặc dùng superuser đại trà.

### 13.6. Transaction và concurrent updates

Một record được extend/hold sau khi janitor SELECT nhưng trước khi DELETE. Test optimistic version/row locking và final WHERE guard, đúng transaction isolation. Không chạy SELECT expired rồi DELETE by ID sau nhiều phút mà không revalidate.

## 14. Retention batch jobs: scheduling, retries và idempotency

### 14.1. Một batch đúng phải có eligibility predicate

Điều kiện mẫu ở mức logic:

~~~text
eligible =
    record.hasTrustedTrigger
    AND approvedPolicy.exists
    AND now >= computedExpiry
    AND NOT activeApplicableHold
    AND NOT protectedByOtherRetentionObligation
    AND currentVersionMatchesCandidate
    AND disposalActionAllowedForThisSink
~~~

Không chỉ **created_at < now - 30 days** cho mọi row.

### 14.2. Batch sizing và long-running jobs

Một job xử lý hàng triệu rows có thể mất thời gian. Test:
- Page/batch boundaries.
- Deadlocks/retries/backoff.
- Checkpoint/lease/worker crash.
- Multi-worker concurrency.
- Cancellation giữa các bước.
- Rows mới đến trong khi scan.
- Policy/hold đổi trong lúc job chạy.
- Partial failure và resumability.

### 14.3. Retry phải idempotent

DELETE row đã xóa ở lần chạy trước có thể là no-op hợp lệ; nhưng không vì vậy đánh dấu backup/vendor copies đã xóa. Job phải ghi trạng thái **theo source/sink/version**, đủ để retry đúng nơi còn pending.

### 14.4. Không mark COMPLETED trước khi đủ evidence

Một job đẩy deletion request sang vendor rồi nhận 202 Accepted có thể mới **REQUESTED**; chỉ đánh VERIFIED_FOR_SCOPE sau phương pháp xác minh được chấp nhận. Cùng logic cho async object lifecycle policies, index cleanup và broker retention.

### 14.5. Observability không chứa PII

Ghi safe batchRef, policyRef, sinkType, numberOfCandidates, processedCount, excludedHoldCount, versionConflictCount, failureCode và duration. Không log danh sách raw email/notes, SQL literals hoặc full deleted rows.

### 14.6. Dry run có ích nhưng chưa đủ

Một dry run dự đoán 1.000 candidates cần kiểm against **approved fixture oracle**, hold logic, scope, policy version. Dry-run-only không chứng minh production delete behavior và cũng không cho phép thao tác live trên production mà không có authorization.

## 15. PostgreSQL SQL: candidate selection và có kiểm soát concurrency

Ví dụ sau **chỉ minh họa trên bảng synthetic/test**. Chưa có đầy đủ governance, tenancy, partition management, security roles và vendor workflows.

~~~sql
CREATE TABLE retention_test_appointments (
    appointment_ref TEXT PRIMARY KEY,
    tenant_ref TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    closed_at TIMESTAMPTZ,
    expiry_at TIMESTAMPTZ,
    retention_policy_ref TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL,
    hold_active BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL
);

INSERT INTO retention_test_appointments (
    appointment_ref, tenant_ref, source_version,
    closed_at, expiry_at, retention_policy_ref,
    lifecycle_state, hold_active, updated_at
) VALUES
    ('apt-before', 'tenant-test-a', 1,
     '2026-11-01T00:00:00Z', '2026-12-01T00:00:00Z',
     'TEST_BOOKING_RETENTION_V1', 'CLOSED', FALSE,
     '2026-11-01T00:00:00Z'),
    ('apt-hold', 'tenant-test-a', 1,
     '2026-10-01T00:00:00Z', '2026-10-31T00:00:00Z',
     'TEST_BOOKING_RETENTION_V1', 'CLOSED', TRUE,
     '2026-10-01T00:00:00Z');
~~~

Query chọn candidates đúng hạn và không hold:

~~~sql
SELECT
    appointment_ref,
    source_version,
    retention_policy_ref,
    expiry_at
FROM retention_test_appointments
WHERE expiry_at IS NOT NULL
  AND expiry_at <= :trusted_now
  AND lifecycle_state = 'CLOSED'
  AND hold_active = FALSE
ORDER BY expiry_at, appointment_ref
LIMIT :approved_batch_size;
~~~

### 15.1. Query này chưa đủ cho production

Một **hold_active BOOLEAN** không thể hiện scope và precedence của nhiều holds/obligations, nor audit/effectiveAt. Production phải đọc từ authoritative registry hoặc maintained policy state có nguồn và version đúng.

### 15.2. Re-check lúc mutation

Có thể dùng optimistic version và eligibility predicate trong UPDATE, ví dụ:

~~~sql
UPDATE retention_test_appointments
SET lifecycle_state = 'PENDING_DISPOSAL',
    source_version = source_version + 1,
    updated_at = :trusted_now
WHERE appointment_ref = :approved_ref
  AND source_version = :expected_version
  AND expiry_at <= :trusted_now
  AND lifecycle_state = 'CLOSED'
  AND hold_active = FALSE;
~~~

App phải kiểm affected rows bằng 1, và trong production cần authority kiểm hold/concurrent updates phù hợp. **Đánh dấu PENDING_DISPOSAL không phải row đã xóa**.

### 15.3. Bước cleanup phải ở transaction/permission đúng

Nếu cleanup được tách thành nhiều stages (mark, delete, downstream propagation), mỗi stage phải có idempotency, status và ownership. Không xóa business row trước khi ghi lifecycle evidence cần thiết khi contract yêu cầu.

### 15.4. Query verification không tiết lộ data

~~~sql
SELECT
    lifecycle_state,
    retention_policy_ref,
    COUNT(*) AS record_count
FROM retention_test_appointments
GROUP BY lifecycle_state, retention_policy_ref
ORDER BY retention_policy_ref, lifecycle_state;
~~~

Đây là aggregate trên synthetic table. Với production, ngay cả counts theo cohort rất nhỏ cũng có thể suy ra dữ liệu; hạn quyền và report scope.

### 15.5. Sai lầm thường gặp với NOW()

Database NOW() trong PostgreSQL là transaction timestamp; Java Clock có thể là time source khác. Để test deterministic, truyền **trusted_now**/fixed instant từ test harness phù hợp, đồng thời thiết kế production time source đáng tin. Không phối trộn hai clocks không rõ sai lệch rồi kỳ vọng boundary chính xác.

## 16. Cache TTL và invalidation tests

### 16.1. Cache TTL không đảm bảo data source retention

Redis TTL 24 giờ không có nghĩa source DB phải xóa sau 24 giờ; ngược lại source delete có thể đòi cache invalidation trước TTL. Test **source/copy policy** và current authorization.

### 16.2. Sliding TTL có thể làm dữ liệu tồn lâu vô hạn

Một read refresh TTL nếu policy giới hạn tuổi từ creation/last approved event thì sliding expiry có thể vượt hạn. Test repeated reads và stale refresh để đảm bảo deadline không bị kéo dài ngoài quyền.

### 16.3. Test cache overwrite và restore

Một correction đổi email, cached object cũ vẫn còn; một restore nạp lại cache từ snapshot. Test current sourceVersion và deletion ledger, không chỉ GET cache miss trong một client.

### 16.4. TTL không phải ngay lập tức dọn bytes

Cache có thể lazy expiration, eviction và replication; kiểm **không phục vụ expired data** và physical disposal trong khả năng/vòng đời được hỗ trợ, báo limitations. Một key không đọc được có thể do role/namespace sai.

### 16.5. Cross-tenant caches

Nếu cache key chỉ theo appointmentRef thay vì tenant/authorization scope, retention test có thể vô tình bỏ qua cross-tenant disclosure. Kết hợp **data minimization + tenant isolation + expiry**.

## 17. Search index, materialized views và RAG retention

### 17.1. Derived data phải có lineage

Source case note được xóa/sửa nhưng Elasticsearch/OpenSearch snippet, analytics materialized view, RAG chunk và vector embedding vẫn còn. Test sourceRef/sourceVersion, index refresh/cleanup completion và actual query behavior theo authorized principal.

### 17.2. Retention theo document/chunk

Một chunk có thể chứa thông tin từ nhiều source records, khiến xóa từng subject khó. Đánh giá chunking/embedding design và lineage trước khi xây pipeline; test deletion ở mức source-to-chunk, không chỉ document row.

### 17.3. Retrieval ACL và retention độc lập

Một RAG index có thể giữ data hợp lệ nhưng actor hiện tại không được đọc. Test:
- Retention/hold copy still present as permitted.
- Source ACL filters được áp trước prompt.
- Source deletion khiến chunk/embedding bị restrict/remove theo policy.
- Provider prompt logs có retention riêng.
- Model output không hồi sinh old facts sau cleanup/replay.

### 17.4. Embeddings không tự anonymous

Không hạ classification chỉ vì không thể nhìn ra email bằng mắt. Test inference/linkability và purpose/recipient obligations theo approved policy.

### 17.5. Materialized refresh/lag

Một BI dashboard dùng stale materialized view sau source deletion có thể vẫn phục vụ dữ liệu ngoài purpose. Test event/window cutoffs, refresh failures, shared cache, export assets và small-group inference.

## 18. Message broker retention: Kafka, RabbitMQ, SQS

### 18.1. Kafka: log-based retention và compaction

- **Consumer offset commit** không xóa log record.
- Retention theo time/size phụ thuộc topic config và segment cleanup, không phải per-record delete guarantee.
- Log compaction giữ latest value theo key với tombstone semantics/delays; không khẳng định old bytes biến mất ngay ở mọi replica, mirror hoặc archive.
- Retry/DLT topics có config/ACL/retention riêng.
- External consumers/Connect/CDC có copies độc lập.
- Old replay có thể tiếp tục processing sai sau source deletion nếu không current-policy gate.

### 18.2. RabbitMQ: queue và DLX

- ACK/NACK/requeue thay message disposition trong queue semantics.
- TTL/expiration và dead-lettering có thể làm message **chuyển sang DLQ**, không phải xóa mọi copy.
- Durable messages, quorum/cluster persistence, backups và monitoring còn lifecycle riêng.
- Test poison messages, infinite requeue và ownership/triage retention.

### 18.3. SQS/cloud-managed queues

- ReceiveMessage, visibility timeout và DeleteMessage có semantics riêng.
- DLQ redrive, queue retention, message age và FIFO/group/deduplication IDs cần test theo queue type.
- **DeleteMessage success** không xóa bản sao đã tới vendor/consumer cache hoặc mọi provider backup.
- IAM/KMS/region và các cloud integrations cần data-flow map.

### 18.4. Broker-specific policy, không copy chung một TTL

Mọi ví dụ duration chỉ là test configuration. Trong production, topic main, retry, DLQ và backup có policy từ purpose, confidentiality, legal obligations và performance. Test config drift trước khi rollout.

### 18.5. Redrive sau hết hạn

Một event cũ còn ở DLQ phải được **recheck current sourceVersion, consent/purpose, tenant authorization và deletion state** trước side effect; không gửi old contact chỉ vì retry technically possible.

### 18.6. Broker backup and replicas

Monitoring tool không có quyền hoặc API để inspect exact physical copies có thể chỉ báo UNKNOWN. Test restore reappearance và retention contract; không tự gọi segment expiry là verified secure erase.

## 19. Log, trace, audit và CI artifact retention

### 19.1. Log rotation khác data retention

Một app log file được rotate mỗi ngày nhưng log collector có thể ship sang APM/SIEM lưu lâu hơn. Test:
- App local logs / container stdout.
- Gateway/load balancer logs.
- APM/span attributes/tracing baggage.
- Central log index/hot/warm/cold.
- Alert/ticket/chat/email notifications.
- Archived log bundles và backup.

### 19.2. Tránh log raw PII khi verify

Log retention tester có thể chỉ cần synthetic markerRef, fieldPath classification, sink, eventRef, policy, expiry state và safe count. Không mở raw logging “để dễ thấy đã xóa”.

### 19.3. Security audit có purpose riêng

Một audit record về việc xóa có thể cần giữ theo approved accountability policy; không nhân full deleted customer content trong audit trail. Test audit metadata lifecycle, ACL và retention khác application logs.

### 19.4. CI/CD artifacts

JUnit XML, screenshot, browser trace, debug dumps, test database snapshot, coverage report và container volumes có thể giữ data/test secrets. Test teardown sau build success, failure, cancellation, runner crash và artifact policy.

### 19.5. Synthetic data không đồng nghĩa không cần cleanup

Dữ liệu synthetic có thể an toàn hơn raw PII, nhưng vẫn làm ô nhiễm test pipeline, tiết lộ schemas hoặc chứa fake credentials được hệ test chấp nhận. Quản storage và lifecycle có owner.

### 19.6. Không xóa bằng cách mất quyền truy cập

Log index không đọc được do retention expired hoặc viewer role bị revoke có thể là absence đúng policy, nhưng cũng có thể là sai quyền. Verification cần method với visibility thích hợp và status trung thực.

## 20. Object storage, file versions và lifecycle rules

### 20.1. Expire current object vs all versions

S3-like object stores có versioning, delete markers, replication, lifecycle transitions và incomplete multipart uploads. Xóa current key có thể chỉ tạo delete marker, old versions vẫn còn. Test theo provider/region/version/retention config; không tự suy từ GET 404.

### 20.2. Object Lock/WORM và legal hold

Một immutable object có thể bị khóa retention/hold. Test:
- Valid lock chặn premature deletion.
- Retention expiry và lock release behavior theo policy.
- Legal hold chỉ áp đúng scope.
- Không dùng admin bypass để “cho test pass”.
- Recovery/backup requirements vẫn được bảo đảm.
- Không auto mark cleaned nếu delete request bị từ chối.

### 20.3. Transition sang cold/archive không phải xóa

Chuyển object hot sang cold tier giảm cost nhưng vẫn tồn, có thể có restore delay. Test **tier state, access, expiry và disposal**, không coi ARCHIVED là ERASED.

### 20.4. Export downloads và external copies

Một file CSV được object store xóa nhưng user đã download, recipient vendor đã sao chép hoặc email attachment đã gửi. Không có kỹ thuật tổng quát để xóa từ thiết bị không kiểm soát; ghi transfer/recipient/contract evidence và limitation.

### 20.5. Multi-region replication

Object lifecycle ở primary và secondary region có thể khác; test copy inventory, IAM, TTL/versions và region approval. Một regional cleanup PASS chưa chứng minh tất cả.

## 21. Backups, snapshots và restore verification

### 21.1. Backup chứa data cũ là tình huống có thể dự kiến

Một snapshot tại T_backup có thể giữ record tồn tại lúc đó và được lưu tới T_backup_expiry theo approved recovery policy. Điều quan trọng:
- Ai có quyền restore/read.
- Bản sao được lưu ở đâu và tới khi nào.
- Có hold/immutable constraints nào.
- Current deletion/correction ledger được reapply khi restore.
- Không cho data cũ tái phục vụ cho purpose đã hết.

### 21.2. Restore-before-reopen gate

~~~mermaid
sequenceDiagram
    participant DR as Recovery operator
    participant BK as Backup store
    participant DB as Isolated restored DB
    participant L as Current lifecycle authority
    participant G as Restore policy gate
    participant API as API/Consumers

    DR->>BK: Restore approved snapshot
    BK->>DB: Historical synthetic records
    DR->>G: Request release to workloads
    G->>L: Fetch current deletion/hold/purpose/version
    L-->>G: Trusted current lifecycle decisions
    G->>DB: Reconcile stale records and restrictions
    G->>G: Verify scoped tests and record evidence
    alt Gate PASS for approved scope
        G->>API: Allow controlled reopen
    else Gate FAIL/UNKNOWN
        G-->>DR: Keep isolated, escalate owner
    end
~~~

### 21.3. Test data reappearance

Tạo synthetic source version v20 với customerRef; xóa ở v22, restore snapshot v20; kiểm consumer/BI/cache không reinsert hoặc expose stale row. Nếu legal hold đòi preserve, test purpose restriction riêng.

### 21.4. Backup expiry và rotation

Test policy expiration/rotation bằng provider APIs/config và isolated backups; không tự xóa production DR backups để kiểm. Nếu storage immutable không cho per-subject wipe, trạng thái **RETAINED_UNDER_APPROVED_BACKUP_POLICY** và risk controls phải rõ.

### 21.5. Chú ý database WAL/transaction logs

Ngay cả sau hard delete, WAL/replicas/backups có thể chứa historical bytes theo lifecycle riêng. Không tuyên bố raw physical erase từ row count zero hoặc VACUUM success.

## 22. Retention của vendor/SaaS và bên nhận dữ liệu

### 22.1. Data transfer tạo một lifecycle mới

Email delivery provider, analytics vendor, customer support SaaS, AI provider hoặc cloud object recipient có thể giữ data theo contract và subprocessor chain. **Local retention không kiểm soát tự động tất cả recipient copies.**

### 22.2. Cần retention/data schedule rõ

Một bản ghi vendor inventory nên nêu:
- Approved purpose/data categories và field-level minimum.
- Recipient/subprocessors, region, access restrictions.
- Trigger và retention basis.
- Return/delete request workflow và SLA/assurance.
- Backups/immutable copies/exceptions.
- Data incident/notification responsibilities.
- Evidence/attestation và owner.

### 22.3. Test adapter trước, external approval sau

Dùng fake vendor adapter trong isolated integration test để xác minh **không gửi data hết purpose**, request/delete scope, idempotency và sanitizer. Không tự gửi PII/test canaries tới dịch vụ bên ngoài chưa được phê duyệt.

### 22.4. ACK không phải bằng chứng erase

HTTP 200/202, vendor ticket closed, queue ACK chỉ xác nhận một bước. Cần phân biệt **REQUEST_ACCEPTED, DISPOSAL_IN_PROGRESS, VERIFIED_FOR_SCOPE, PARTIAL, UNKNOWN** tùy contract và method.

### 22.5. Khi vendor không hỗ trợ per-record deletion

Nêu rõ limitations, approved processing restrictions, retention expiry, owner/escalation và contractual obligations. Không ghi “đã xóa” chỉ vì source đã gửi DELETE request.

## 23. Retention đối với dữ liệu đã sửa, pseudonymized và aggregate

### 23.1. Correction không tự reset retention

Nếu customer sửa email, sourceVersion tăng, không nhất thiết toàn record được giữ thêm một chu kỳ. Test trigger semantics: correction có liên quan đến approved purpose hay không? Nếu cần reset, phải có rule cụ thể.

### 23.2. Pseudonymization không phải deletion

Một hashed email hoặc stable customerRef vẫn có thể linkable, đặc biệt khi mapping tồn tại. Test retention/ACL của mapping table, downstream keys, export fields và re-identification risk. Không coi thay tên là xóa hoàn toàn.

### 23.3. Aggregation cần kiểm suy luận

Báo cáo count theo nhóm một người hoặc filters rất hẹp có thể tiết lộ thông tin riêng tư. Test classification của derived data; không tự giữ aggregate vô hạn chỉ vì không có email literal.

### 23.4. Data correction trong queue/search

Một old event có previous email và source đã cập nhật. Test consumer current-state gate, stale replay suppression, cache invalidation, search snippets và analytics historical data handling.

### 23.5. Record khác nhau có obligations khác nhau

Một account có cả booking, billing, marketing và security audit. Không được xóa toàn account một lần nếu còn preservation obligations hợp lệ; cũng không giữ marketing profile vô hạn vì billing record cần bảo toàn. Test **field/purpose-specific disposition**.

## 24. Retention của monitoring evidence và audit trails

### 24.1. Một hệ thống quản retention tạo chính dữ liệu mới

Cleanup events, legal hold evidence, incident tickets, retry logs, deletion ledger và QA reports đều cần classification/retention. Đừng ghi raw deleted row vào audit “để chứng minh đã xóa” rồi giữ mãi.

### 24.2. Schema evidence an toàn

~~~json
{
  "evidenceRef": "retention-demo-evidence-037",
  "policyRef": "TEST_BOOKING_RETENTION_V1",
  "sourceAssetRef": "booking/appointments",
  "sinkRef": "postgres/booking-test",
  "testEnvironment": "isolated-integration",
  "sourceVersion": 22,
  "expectedExpiry": "2026-12-01T00:00:00Z",
  "evaluationTime": "2026-12-01T01:00:00Z",
  "holdDecision": "NO_APPLICABLE_HOLD",
  "disposition": "VERIFIED_ABSENT_FOR_SCOPED_QUERY",
  "verificationMethod": "AUTHORIZED_SYNTHETIC_RECORD_QUERY",
  "rawPersonalDataRecorded": false,
  "copyStates": [
    {
      "sinkRef": "synthetic-db-active-table",
      "state": "VERIFIED_ABSENT_FOR_SCOPE"
    },
    {
      "sinkRef": "mock-object-backup",
      "state": "RETAINED_UNDER_TEST_BACKUP_POLICY"
    },
    {
      "sinkRef": "production-vendor-backup",
      "state": "NOT_ASSESSED"
    }
  ],
  "overall": "PARTIAL",
  "limitations": [
    "test policy only; not statutory retention",
    "backup bytes and vendor copies outside tested scope"
  ]
}
~~~

### 24.3. Không lưu identity vô hạn để chống replay

Một minimal deletion/version ledger có thể cần giữ theo purpose ngăn stale events, nhưng vẫn có khả năng liên kết cá nhân. Ledger có owner, ACL và retention riêng; không mặc định giữ vĩnh viễn vì “an toàn”.

### 24.4. Positive và negative evidence

Verifier cần chứng minh:
- Preserve/hold expected records vẫn tồn đúng scope.
- Expired records không được phục vụ trong approved query.
- Eligible copies được xử lý theo policy.
- Test collector có thực sự quan sát data path.
- Unknown sinks/report limitations không bị biến thành VERIFIED.

### 24.5. Bảo vệ evidence khỏi người không có quyền

Một ticket có eventRef có thể tra ra subject qua registry. Hạn access, expiry, log forwarding và vendor notifications; không biến audit evidence thành một data product mới.

## 25. Java: retention evaluator dùng Clock và policy rõ ràng

Để test deterministic, tách phép tính **đủ điều kiện về thời gian** khỏi DB mutation và external deletion. Đoạn Java dưới dùng **Java 17+ records và java.time**. Đây là core domain demonstration, không chứa repository hoặc cấu hình production.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

enum HoldStatus {
    NONE, ACTIVE, UNKNOWN
}

enum RetentionVerdict {
    KEEP_BEFORE_EXPIRY,
    PRESERVE_UNDER_HOLD,
    ELIGIBLE_FOR_DISPOSAL,
    REVIEW_MISSING_CONTEXT
}

record TestRetentionRule(
        String policyRef,
        Duration duration) {

    TestRetentionRule {
        Objects.requireNonNull(policyRef);
        Objects.requireNonNull(duration);
        if (duration.isNegative()) {
            throw new IllegalArgumentException("Negative duration");
        }
    }
}

record TestRetentionRecord(
        String recordRef,
        Instant trustedTrigger,
        HoldStatus hold,
        long sourceVersion) {}

final class RetentionEvaluator {
    private final Clock clock;

    RetentionEvaluator(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    RetentionVerdict decide(
            TestRetentionRule rule,
            TestRetentionRecord record) {

        if (rule == null || record == null
                || record.trustedTrigger() == null
                || record.hold() == null
                || record.hold() == HoldStatus.UNKNOWN) {
            return RetentionVerdict.REVIEW_MISSING_CONTEXT;
        }

        if (record.hold() == HoldStatus.ACTIVE) {
            return RetentionVerdict.PRESERVE_UNDER_HOLD;
        }

        Instant expiry = record.trustedTrigger()
                .plus(rule.duration());

        if (clock.instant().isBefore(expiry)) {
            return RetentionVerdict.KEEP_BEFORE_EXPIRY;
        }
        return RetentionVerdict.ELIGIBLE_FOR_DISPOSAL;
    }
}
~~~

### 25.1. Vì sao verdict chỉ là ELIGIBLE_FOR_DISPOSAL?

Hàm chưa biết các **other preservation obligations, current source version, sink capability, recipient, transactional race, deletion requests hoặc permissions**. Kết quả này chỉ xác nhận điều kiện ví dụ trong phạm vi input. **Không gọi DELETE trực tiếp từ một pure evaluator.**

### 25.2. Hold UNKNOWN không được coi là NONE

Ở bài toán nhạy cảm, không suy missing hold service response nghĩa là không có hold; trả REVIEW để người có thẩm quyền xét. Từng tổ chức phải xác định degraded-mode policy được duyệt.

### 25.3. Duration không diễn đạt “tháng lịch”

Đây là test cho **fixed-duration** rule. Nếu policy thật nói “6 calendar months from closure in jurisdiction X”, dùng **Period/ZoneId/LocalDate** và business-specific cutoff semantics riêng. Không chuyển tùy tiện thành Duration của 180 ngày.

### 25.4. Clock kiểm đơn vị thời gian, không cấp quyền

Một actor không có quyền xóa record vẫn không được purge dù evaluator báo eligible. Enforcement ở repository/coordinator và audit cần xem principal, data owner, classification/hold và policy version.

## 26. JUnit 5: trước, đúng và sau retention cutoff

JUnit tests dùng dữ liệu synthetic và fixed clock; không cần sleep hoặc thay giờ host.

~~~java
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

import static org.junit.jupiter.api.Assertions.assertEquals;

class RetentionEvaluatorTest {

    private static final Instant T0 =
            Instant.parse("2026-11-01T00:00:00Z");

    // Giá trị 30 ngày chỉ dành cho test logic.
    private final TestRetentionRule rule =
            new TestRetentionRule(
                    "SYNTHETIC_RETENTION_RULE",
                    Duration.ofDays(30));

    private TestRetentionRecord normalRecord() {
        return new TestRetentionRecord(
                "synthetic-record-017",
                T0,
                HoldStatus.NONE,
                3L);
    }

    private RetentionVerdict evaluateAt(
            Instant now, TestRetentionRecord record) {

        Clock fixed = Clock.fixed(now, ZoneOffset.UTC);
        return new RetentionEvaluator(fixed).decide(rule, record);
    }

    @Test
    void justBeforeExpiryIsNotDisposable() {
        Instant expiry = T0.plus(Duration.ofDays(30));
        assertEquals(
            RetentionVerdict.KEEP_BEFORE_EXPIRY,
            evaluateAt(expiry.minusNanos(1), normalRecord()));
    }

    @Test
    void exactlyAtExpiryIsEligible() {
        Instant expiry = T0.plus(Duration.ofDays(30));
        assertEquals(
            RetentionVerdict.ELIGIBLE_FOR_DISPOSAL,
            evaluateAt(expiry, normalRecord()));
    }

    @Test
    void afterExpiryIsEligible() {
        Instant expiry = T0.plus(Duration.ofDays(30));
        assertEquals(
            RetentionVerdict.ELIGIBLE_FOR_DISPOSAL,
            evaluateAt(expiry.plusSeconds(1), normalRecord()));
    }

    @Test
    void holdOverridesTimeEligibility() {
        Instant overdue = T0.plus(Duration.ofDays(60));
        TestRetentionRecord held = new TestRetentionRecord(
            "synthetic-record-held",
            T0,
            HoldStatus.ACTIVE,
            3L);

        assertEquals(
            RetentionVerdict.PRESERVE_UNDER_HOLD,
            evaluateAt(overdue, held));
    }

    @Test
    void unknownHoldRequiresReview() {
        Instant overdue = T0.plus(Duration.ofDays(60));
        TestRetentionRecord unknown = new TestRetentionRecord(
            "synthetic-record-unknown",
            T0,
            HoldStatus.UNKNOWN,
            3L);

        assertEquals(
            RetentionVerdict.REVIEW_MISSING_CONTEXT,
            evaluateAt(overdue, unknown));
    }

    @Test
    void missingTrustedTriggerRequiresReview() {
        Instant overdue = T0.plus(Duration.ofDays(60));
        TestRetentionRecord noTrigger = new TestRetentionRecord(
            "synthetic-record-no-trigger",
            null,
            HoldStatus.NONE,
            3L);

        assertEquals(
            RetentionVerdict.REVIEW_MISSING_CONTEXT,
            evaluateAt(overdue, noTrigger));
    }
}
~~~

### 26.1. Bắt buộc test đúng boundary

Ba thời điểm **epsilon before, at, epsilon after** phát hiện lỗi > vs >=. Nhưng PostgreSQL timestamp precision có thể là microseconds; integration tests phải kiểm rounding behavior ở DB, không áp nano assertion không khả thi.

### 26.2. Test keep thật sự phải có record

Nếu fixture chưa insert, assert DELETE affected rows = 0 không chứng minh preservation. Positive control phải query synthetic row tồn tại và có quyền trước job.

### 26.3. Đừng hardcode retention thật vào bài unit test mẫu

Test 30 ngày chỉ kiểm phép cộng và so sánh; production expected expiry phải đến từ policy đã được duyệt. Một policy change legitimate phải update contract/tests theo governance, không âm thầm đổi expected theo code.

### 26.4. Một clock cố định không mô phỏng hết scheduling

Unit tests không chứng minh batch scheduler chạy đúng, job lease không trùng, backup retention hoặc vendor deletion. Phải kết hợp integration/end-to-end tests.

## 27. Calendar-based retention: DST, leap day, months và timezone

Một policy “giữ đến hết ngày địa phương sau 6 tháng” có thể không phù hợp **Duration.ofDays(180)**.

### 27.1. Date-based deadline pseudocode

~~~text
calculateCalendarExpiry(triggerDate, zone, approvedMonths):
    require trusted triggerDate and approved ZoneId
    expiryLocalDate = addCalendarMonths(
        triggerDate, approvedMonths, reviewedEndOfMonthRule
    )
    expiryLocalStart = startOfNextDayAfterPermittedDate(
        expiryLocalDate, zone
    )
    return convertToInstant(expiryLocalStart)

evaluateDisposal(record, now):
    expiryInstant = policyEngine.calculateFromCalendarRules(record)
    if now >= expiryInstant and noApplicableHold:
        return ELIGIBLE_FOR_DISPOSAL
~~~

Chức năng **reviewedEndOfMonthRule** là mô tả domain, không phải API Java. Ví dụ dùng Java LocalDate.plusMonths có behavior định nghĩa sẵn; policy owner phải chấp nhận chính xác rule đó.

### 27.2. Edge cases

| Ca | Kỳ vọng cần quyết định trước |
|---|---|
| 31/01 + 1 tháng | Cuối tháng 2 theo calendar convention nào? |
| 29/02 + 1 năm | Ngày 28/02 hay 01/03? |
| DST spring forward | Start of local day hợp lệ, actual duration khác |
| DST fall back | Giờ lặp, chọn instant của cutoff |
| Asia/Ho_Chi_Minh | UTC conversion tại cutoff local |
| Event tại 23:59:59.999 | Inclusive boundary và precision |
| Client timezone sai | Trusted source/policy timezone thắng |
| Scheduler nhiều regions | Tất cả dùng same policy deadline instant |

### 27.3. Không dựa vào timezone của server process

Một container chạy UTC, một node chạy Asia/Ho_Chi_Minh và backup job ở region khác; phép tính local date cần **ZoneId từ policy**, không tự dùng systemDefault. Kết quả expiry nên lưu dưới Instant hoặc representation có timezone rõ.

### 27.4. Nguồn thời gian ngoài hệ thống

Vendor timestamps có thể không synchronized hoặc có data ingestion lag. Test event-time vs processing-time theo contract; không tin raw client timestamp để kéo dài retention.

## 28. Spring Boot retention coordinator: tách decide, mark, dispose, verify

Đoạn mã dưới là **pseudocode-shaped Java skeleton**: các interfaces domain chưa được cung cấp nên không thể chạy độc lập. Mục đích là minh họa điểm kiểm soát và transactions; không dùng annotation như sự thay thế authorization.

~~~java
@Service
public final class RetentionCoordinator {

    private final AuthorizedRetentionPolicy policy;
    private final RetentionCandidateRepository candidates;
    private final RetentionLifecycleJournal journal;
    private final SafeDisposalDispatcher dispatcher;
    private final Clock clock;

    public RetentionCoordinator(
            AuthorizedRetentionPolicy policy,
            RetentionCandidateRepository candidates,
            RetentionLifecycleJournal journal,
            SafeDisposalDispatcher dispatcher,
            Clock clock) {
        this.policy = policy;
        this.candidates = candidates;
        this.journal = journal;
        this.dispatcher = dispatcher;
        this.clock = clock;
    }

    public void runApprovedBatch(
            WorkloadIdentity workload,
            String approvedPolicyRef,
            int boundedBatchSize) {

        policy.requireAuthorizedWorkload(
                workload, approvedPolicyRef);
        Instant now = clock.instant();

        List<ScopedRetentionCandidate> batch =
                candidates.findScopedCandidates(
                        approvedPolicyRef,
                        now,
                        boundedBatchSize);

        for (ScopedRetentionCandidate candidate : batch) {
            CurrentRetentionDecision decision =
                    policy.requireCurrentDecision(
                            workload,
                            candidate.safeRecordRef(),
                            candidate.sourceVersion(),
                            now);

            if (!decision.isDisposalEligible()) {
                journal.recordMetadataOnly(
                    candidate.safeRecordRef(),
                    decision.reasonCode(),
                    decision.policyVersion());
                continue;
            }

            // Repo phải atomically recheck sourceVersion,
            // hold/other obligations và eligibility.
            boolean marked = candidates
                    .markPendingIfCurrentAndEligible(
                            candidate.safeRecordRef(),
                            candidate.sourceVersion(),
                            decision.policyVersion(),
                            now);

            if (!marked) {
                journal.recordMetadataOnly(
                    candidate.safeRecordRef(),
                    "CONCURRENT_STATE_CHANGED",
                    decision.policyVersion());
                continue;
            }

            // Async downstream cleanup cần idempotency,
            // per-sink status và verified disposition.
            dispatcher.requestScopedDisposal(
                    candidate.safeRecordRef(),
                    decision.policyVersion());
        }
    }
}
~~~

### 28.1. Không gọi side effect trong cùng DB transaction tùy tiện

Mark row trong DB transaction rồi gọi vendor có failure/crash window. Design cần outbox/state machine, retry/idempotency, delivery receipts và safe per-sink status. Annotation **@Transactional** trên một method không tự biến database+Kafka+vendor thành distributed atomic operation.

### 28.2. Recheck hold và source version tại mutation

List candidates có thể stale khi hold/record thay đổi. **markPendingIfCurrentAndEligible** phải dùng conditional mutation trong transaction, không chỉ so version ở app memory.

### 28.3. Tách authorized operator khỏi user-level query

Retention cleaner không tự có quyền global SELECT all customer profiles. Workload identity scope/approved policy phải rõ; query/purge chỉ xử lý ref cần thiết và audit metadata.

### 28.4. Journal phải không nhân PII

Ghi policyRef, safeRecordRef, batchRef, disposition, status, reason code, method và times. Không log original record content để chứng minh janitor đã xóa.

## 29. PostgreSQL integration testing và race conditions

### 29.1. Vì sao Testcontainers PostgreSQL hữu ích?

Một H2 hoặc in-memory repository không luôn có PostgreSQL semantics của TIMESTAMPTZ, MVCC, row locking, SKIP LOCKED, partition drops, RLS và FK cascades. Với retention job có rủi ro cao, chạy isolated database tương đương PostgreSQL, seeded synthetic, để verify real SQL path.

### 29.2. Test transaction serialization race

~~~mermaid
sequenceDiagram
    participant T as Retention janitor
    participant DB as PostgreSQL test database
    participant A as Authorized hold authority

    T->>DB: SELECT candidate at expiry
    DB-->>T: record v19 eligible
    A->>DB: Apply hold / version becomes v20
    DB-->>A: Commit
    T->>DB: UPDATE pending WHERE version=19 AND no hold
    DB-->>T: affected rows = 0
    T->>T: Record concurrency/review, do not dispose
~~~

Nếu ứng dụng lấy hold từ external service, test thêm stale decision và fail-safe recheck; transaction DB riêng không tự đồng bộ external policy state.

### 29.3. Locking và long batch

Dùng bounded locks/leases, predictable ordering và idempotency. Một số workflows dùng SELECT ... FOR UPDATE SKIP LOCKED để phân phối jobs. Cách này chỉ giải quyết tranh chấp row ở DB, không tự xử lý vendor side effects hoặc legal hold service downtime.

### 29.4. DB role và RLS

Một janitor cần quyền phù hợp để xử lý records, nhưng verification test không nên dùng DB superuser rồi suy user-role query sạch. Test actual app roles và restricted verifier roles riêng.

### 29.5. Cascades và dependent records

Tạo synthetic parent/child với retention khác nhau. Nếu xóa parent gây cascade child còn phải giữ, test phải FAIL; thiết kế reference retention, archive hoặc policies nhất quán được phê duyệt trước khi điều chỉnh.

### 29.6. Crash windows

- Crash sau mark, trước dispatch.
- Crash sau vendor request, trước receipt.
- Duplicate vendor request từ retry.
- Worker restart sau partial batch.
- Policy change trong khi batch quét.
- Restore job chạy cùng cleanup.

Mỗi trường hợp cần expected state machine và reconciliation, không chỉ return code từ một method.

## 30. YAML: retention test policy và điều kiện nghiệm thu

Đây là **schema giáo dục**, không phải cấu hình native Spring Boot, PostgreSQL hoặc cloud vendor. Các policy references/owners trong hệ thật phải có approval độc lập.

~~~yaml
policy_id: RETENTION_TEST_BOOKING_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Testing
topic: Test retention
version: 1
state: APPROVED_EXAMPLE

governance:
  data_owner_ref: team/booking-data
  purpose_owner_ref: team/booking-business
  privacy_records_authority_ref: team/privacy-records
  security_reviewer_ref: team/security
  test_owner_ref: team/quality-assurance
  platform_owner_ref: team/platform
  unknown_owner: RESTRICT_AND_ESCALATE

authority:
  data_inventory_ref: BOOKING_DATA_MAP_V4
  classification_registry_ref: BOOKING_LABELS_V4
  purposes_ref: BOOKING_PURPOSE_REGISTRY_V3
  retention_policy_registry_ref: BOOKING_RETENTION_V3
  holds_registry_ref: APPROVED_DATA_HOLDS_V2
  recipients_ref: APPROVED_RECIPIENTS_V5
  source_version_registry_ref: BOOKING_LIFECYCLE_V3
  unknown_trigger_or_policy: REVIEW_AND_RESTRICT
  unknown_hold: REVIEW_NO_DESTRUCTIVE_DISPOSAL

scope:
  source_asset_ref: booking/appointments
  data_class_ref: CUSTOMER_PERSONAL
  approved_purpose_ref: BOOKING_RECORD_MAINTENANCE
  require_verified_tenant_and_record_scope: true
  require_current_source_version: true

test_contract:
  fixture_source: SYNTHETIC_ONLY
  environment: ISOLATED_INTEGRATION
  fake_clock_required_for_unit_tests: true
  approval_for_destructive_operations: TEST_ASSETS_ONLY
  require_before_at_after_cutoff: true
  test_only_duration_example:
    days: 30
    legal_duration_claim: false
  reject_untrusted_client_timestamp: true
  verify_calendar_vs_fixed_duration: true
  test_month_end_dst_leap_year: true
  test_precision_rounding: true
  positive_control_required: true

preservation:
  legal_hold_precedence_reviewed: true
  hold_scope_must_match_record: true
  hold_unknown: RESTRICT_AND_ESCALATE
  release_hold_triggers_re_evaluation: true
  retention_only_does_not_allow_any_purpose: true
  other_record_purposes_must_be_evaluated: true
  protect_against_concurrent_hold_and_delete: true

disposition:
  eligible_is_not_deleted: true
  separate_use_restriction_from_disposal: true
  enforce_scoped_idempotent_cleanup: true
  require_version_guard_before_mutation: true
  record_per_sink_state: true
  no_all_copies_erased_claim_without_evidence: true
  unknown_sink: PARTIAL_WITH_OWNER_AND_REVIEW

copies:
  - source_postgres
  - read_replica
  - redis_cache
  - kafka_outbox_main_retry_dlq
  - rabbitmq_or_sqs_if_used
  - search_rag_vector_store
  - analytics_warehouse_exports
  - object_versions_and_archives
  - logs_traces_apm
  - ci_test_artifacts
  - backups_and_restores
  - approved_saas_vendor_copies

observability:
  metrics_labels:
    - service
    - sink_type
    - policy_code
    - lifecycle_state
    - outcome
  metrics_disallowed_labels:
    - customer_email
    - phone_number
    - full_record_id
    - raw_object_key
    - secret
  raw_payload_in_audit: false
  safe_evidence_store_ref: RESTRICTED_RETENTION_EVIDENCE_V2
  test_artifact_retention_ref: QA_ARTIFACT_RETENTION_V2
  require_collector_positive_control: true

quality_gates:
  no_premature_deletion: true
  no_expired_purpose_use: true
  no_stale_reappearance_after_restore: true
  no_cross_tenant_scope_bypass: true
  no_unapproved_vendor_data_transfer: true
  report_unknown_copy_status: true
  do_not_hide_blocked_tests: true

review_triggers:
  - new_data_class_or_processing_purpose
  - retention_policy_trigger_or_duration_change
  - new_legal_hold_or_release
  - new_database_partition_or_query_path
  - broker_retry_dlq_or_topic_config_change
  - cloud_object_versioning_or_region_change
  - new_vendor_subprocessor
  - test_fixture_or_ci_artifact_path_change
  - backup_restore_runbook_change
  - observed_data_reappearance_or_over_retention
~~~

### 30.1. Policy YAML không thay execution tests

Một config ghi **no_premature_deletion: true** không chứng minh job không purge sớm. Phải test real evaluator, DB mutation, queue, object lifecycle và restore phù hợp với từng sink.

### 30.2. Không dùng một TTL cho mọi tài sản

Test policy registry có thể cho security logs, customer records, DLQ, object versions và backup retention khác nhau. Mọi record cần inherited classification/purpose, không auto copy duration từ một hệ.

### 30.3. Điều kiện âm tính phải được kiểm

Unknown source/hold/purpose hoặc external vendor failure phải tạo REVIEW/PARTIAL theo policy, không tự được xem là cleanup completed. Legal holds có scope, expiry và reviewer riêng.

## 31. JSON: retention disposition theo từng bản

Ví dụ một kết quả thử nghiệm **sau expiry**:

~~~json
{
  "testRunRef": "retention-test-demo-046",
  "environment": "isolated-integration",
  "policyVersion": 3,
  "sourceFixtureRef": "synthetic-booking-17",
  "sourceVersion": 22,
  "evaluationTime": "2026-12-02T00:00:00Z",
  "sourceExpiry": "2026-12-01T00:00:00Z",
  "holdStatus": "NO_APPLICABLE_HOLD",
  "sourceUseStatus": "RESTRICTED",
  "copyStates": [
    {
      "sinkType": "postgres_active_record",
      "state": "VERIFIED_ABSENT_FOR_SCOPE",
      "method": "AUTHORIZED_SCOPED_QUERY"
    },
    {
      "sinkType": "redis_cache",
      "state": "VERIFIED_INVALIDATED_FOR_TEST_KEY",
      "method": "TEST_CACHE_INTEGRATION"
    },
    {
      "sinkType": "kafka_main_topic",
      "state": "BROKER_RETENTION_PENDING",
      "method": "TOPIC_POLICY_AND_TEST_OFFSETS"
    },
    {
      "sinkType": "restricted_dlq",
      "state": "UNKNOWN",
      "method": "NOT_INSPECTED"
    },
    {
      "sinkType": "mock_vendor",
      "state": "ACKNOWLEDGED_NOT_VERIFIED",
      "method": "FAKE_PROVIDER_RECEIPT"
    },
    {
      "sinkType": "backup",
      "state": "RETAINED_UNDER_APPROVED_TEST_BACKUP_POLICY",
      "method": "RESTORE_GUARD_TEST"
    }
  ],
  "overallResult": "PARTIAL",
  "rawDataInEvidence": false,
  "limitations": [
    "No assertion of physical erasure across broker segments",
    "No assertion of real vendor backup deletion"
  ]
}
~~~

### 31.1. Vì sao overall là PARTIAL?

Source record và cache có evidence, nhưng Kafka, DLQ, mock vendor và backup chưa đạt cùng loại claim. Không ép các trạng thái khác nhau thành boolean **deleted=true**.

### 31.2. Test outcome phải nêu phương pháp

Một status VERIFIED chỉ có ý nghĩa khi có verifier, permissions, sink location, time, source/policy versions và method. Ghi unknown khi quyền/tool không đủ để inspect.

### 31.3. Báo compliance theo policy đã duyệt, không phải theo cảm tính

Nếu backup được phép giữ theo recovery obligation đến một thời điểm khác, nó có thể **compliant nhưng chưa erased**. Một report nên đánh giá **compliance by sink/purpose** và **physical data existence** là hai chiều khác nhau.

## 32. Pseudocode: retention end-to-end và verifier

~~~text
planRetention(recordRef, policyRef, actor):
    identity = verifyAuthorizedMaintenanceWorkload(actor)
    policy = retentionRegistry.requireCurrentApproved(policyRef)
    source = trustedInventory.requireScopedRecord(recordRef)
    requireClassificationAndPurpose(source, policy)

    trigger = sourceLifecycle.requireTrustedTrigger(source, policy)
    expiry = calculateExpiryPerReviewedTimeSemantics(
        trigger, policy.durationOrCalendarRule
    )
    hold = holdAuthority.requireCurrentScopedDecision(source)

    if triggerUnknown or policyUnknown or holdUnknown:
        auditSafeMetadata("REVIEW_REQUIRED")
        return REVIEW_NO_DELETE

    if hold.active or otherPreservationObligationExists(source):
        restrictDisallowedProcessingPurposes(source)
        return PRESERVE_UNDER_APPROVED_OBLIGATION

    if now < expiry:
        return KEEP_BEFORE_EXPIRY

    restrictUseForExpiredPurpose(source)
    return ELIGIBLE_FOR_SCOPED_DISPOSAL

disposeWithVersionGuard(candidate, actor):
    requireAuthorizedWorkloadAndExactSinkScope(actor)
    state = sourceAuthority.requireFreshLifecycleState(
        candidate.recordRef, candidate.sourceVersion
    )

    if state.versionMismatch or state.applicableHold:
        auditSafeMetadata("STATE_CHANGED_NO_DELETE")
        return RECHECK_REQUIRED

    markPendingAtomicallyIfStillEligible(candidate)
    createIdempotentPerSinkCleanupTasks(candidate)
    return REQUESTED_NOT_VERIFIED

verifyCopyDisposal(copyRef, approvedVerifier):
    requireScopedVerifierPermission(approvedVerifier, copyRef)
    observation = sinkSpecificVerificationMethod(copyRef)

    if observation.insufficient:
        return UNKNOWN_WITH_OWNER
    if observation.restrictedButBytesMayRemain:
        return USE_RESTRICTED_OR_RETENTION_PENDING
    if observation.methodProvesAbsenceWithinScope:
        return VERIFIED_ABSENT_FOR_SCOPE
    return PARTIAL_WITH_LIMITATIONS

restoreHistoricalBackup(backupRef):
    isolateEnvironmentBeforeConsumersStart()
    restoreApprovedSnapshot(backupRef)
    latest = authoritativeLifecycleLedger.requireCurrent()
    blockStaleUpsertsAndDisallowedProcessing(latest)
    reapplyCurrentHoldDeletionAndVersionRules(latest)
    verifySyntheticReappearanceTests()
    onlyThenReleaseApprovedConsumers()
    reportPerSinkEvidenceAndUnknownBackups()
~~~

### 32.1. Không dùng pseudocode để giả định universal erase

Mỗi sink có semantics riêng. PostgreSQL row absence, Kafka segment cleanup, S3 version expiration và vendor attestation không có cùng mức bảo đảm. Verifier và test status phải phản ánh điều này.

### 32.2. Retention jobs không nên kéo theo over-sharing

Để cleanup các copies, coordinator không cần gửi full customer profile qua event mới. Dùng minimal scoped refs và approved recipient/data classes, không broadcast original deleted content để “giúp xóa”.

### 32.3. Reopen/hold/current purpose là động

Một event source mới có thể đổi eligibility giữa scan và action; use version guard và trusted re-evaluation, không dựa vào thời điểm list được tạo.

## 33. Property-based và metamorphic retention tests

Thay vì chỉ vài dates cố định, tạo nhiều synthetic time/hold/source sequences để phát hiện lỗ hổng.

### 33.1. Những bất biến hữu ích

- **Not-before invariant:** Nếu không có authorization/hold khác, record trước expiry không được purge vì time.
- **Hold safety:** Khi hold hợp lệ active, không phát destructive disposition trái scope.
- **Monotonic overdue time:** Với trigger/policy/hold không đổi, một record eligible ở T không trở lại NOT_DUE ở T+delta.
- **No accidental extension:** Một update không liên quan không reset T0 nếu policy không cho phép.
- **Tenant isolation:** Một lifecycle event tenant A không được xóa record tenant B.
- **Version safety:** Stale job v19 không xóa source đã đổi v20.
- **Idempotent retry:** Lặp disposal request không tạo corrupted state hoặc duplicate vendor side effect ngoài contract.
- **Restore barrier:** Snapshot cũ không làm nguồn đã xóa hoạt động trở lại.
- **Per-copy accounting:** Không chuyển UNKNOWN → VERIFIED chỉ vì source cleanup success.

### 33.2. Property-based pseudocode

~~~text
for_each_generated_synthetic_record:
    assume(validApprovedFixedDuration)
    nowBefore = expiry - randomPositiveSmallDuration
    nowAt = expiry
    nowAfter = expiry + randomPositiveDuration

    assert decide(nowBefore, noHold) == KEEP_BEFORE_EXPIRY
    assert decide(nowAt, noHold) == ELIGIBLE_FOR_DISPOSAL
    assert decide(nowAfter, noHold) == ELIGIBLE_FOR_DISPOSAL
    assert decide(nowAfter, activeHold) == PRESERVE_UNDER_HOLD
    assert decide(nowAfter, unknownHold) == REVIEW_MISSING_CONTEXT

for_each_source_event_permutation:
    apply currentHighestTrustedVersion
    assert staleDeleteCannotOverrideNewerPreservationState
    assert staleUpsertCannotReanimateDeletedState
~~~

### 33.3. Không biến random data thành raw PII

Generators dùng synthetic IDs, safe timestamps, fake notes/contacts; không copy production rows để có “realistic randomness”. Nếu tạo test reports chứa values, dùng safe fixture refs.

### 33.4. Metamorphic tests cho policy changes

- Nếu policy expiry được kéo dài hợp lệ và hold không đổi, record chưa tới hạn mới không được purge sớm.
- Nếu duration rút ngắn có approval, các pending copies phải re-evaluate; không tự phá hold.
- Nếu recipient bị revoke, future export không được phép dù source record vẫn còn.
- Nếu source classification nâng từ INTERNAL lên SENSITIVE, downstream copies phải review, không mặc nhiên giữ TTL cũ.

### 33.5. Generators cũng cần business realism

Một random date trong quá khứ không đủ mô phỏng case reopened, legal hold applied retroactively, vendor delay hoặc multiple purposes. Combine generated boundaries với **scenario/state machine tests**.

## 34. Monitoring, SLO và kiểm thử chính hệ thống retention

Retention cleanup có thể “đang chạy” nhưng bỏ sót asset, hold, replica hoặc vendor; giám sát phải đo **policy compliance, backlog, disposition và evidence quality**, không chỉ scheduler heartbeat.

### 34.1. Metrics nên dùng labels đã chuẩn hóa

~~~text
retention_eligibility_decisions_total{
  service="booking-cleaner",
  sink_type="postgres",
  policy_code="booking-records",
  decision="eligible"
} 18

retention_disposal_requests_total{
  sink_type="object_storage",
  outcome="requested"
} 12

retention_copy_status{
  sink_type="vendor",
  status="unknown"
} 3

retention_job_runs_total{
  job="booking-retention",
  outcome="completed"
} 47
~~~

Các con số trên **chỉ để minh họa**. Không gắn email, customer ID, full object keys, raw free text hoặc token làm metric label. Những references linkable cần restricted case store.

### 34.2. Những SLI quan trọng

| SLI/KPI | Ý nghĩa | Sai lầm cần tránh |
|---|---|---|
| Policy coverage | Số owned data assets có approved retention contract / known assets | Discovery thiếu tạo false 100% |
| Trusted trigger completeness | Records có T0 được xác minh | Không được tự đặt createdAt |
| On-time use restriction | Expired-purpose accesses bị chặn đúng hạn | Không đồng nhất với physical deletion |
| Eligible cleanup backlog | Records/copies đủ điều kiện còn pending | Exclude valid holds |
| Premature deletion incidents | Records bị xóa trước policy/hold | Đếm theo severity, không chỉ count |
| Batch disposition success | Correct scoped mutations hoàn tất | Không chứng minh vendor success |
| Hold exclusion accuracy | Không delete active hold | Unknown hold phải review |
| Per-sink evidence coverage | Known sinks có verified/partial statuses | “Verified” phải có method |
| Backup restoration guard | Restore tests áp current policy | Không chứng minh backup bytes gone |
| Vendor response backlog | Requests chưa có attestation | ACK khác erase |
| Unknown-copy age | Copy inventory gaps chưa được giải quyết | Zero có thể do thiếu inventory |
| Retention configuration drift | Time/size/queue policy thay trái contract | Provider default không là legal policy |
| Test cleanup coverage | CI/temp files/volumes có lifecycle | Synthetic cũng cần cleanup |
| QA negative test health | Known failures bị tests bắt | Test blocked không được pass |
| Job retry/error rate | Faulty janitor/disposal pipeline | Không dùng full payload để debug |

### 34.3. Heartbeat không đo hết đúng-sai

Một scheduler phát **job completed** vẫn có thể không xóa row nào vì query sai T0. Cần synthetic known-eligible record hoặc controlled test path với positive control, cùng counters for candidateCount, heldExcluded, versionConflict, dispatched, verified và unknown.

### 34.4. Ngưỡng cần authority

Không tự nói backlog > 7 ngày là violation cho mọi class. SLO về **use restriction, disposal window, backup rotation và attestation** phải dựa approved policy. Một alert có thể severity cao nếu xóa sớm record hold, dù affectedCount=1.

### 34.5. Alert/incident ticket không được nhân dữ liệu

Một cleanup failure alert cần policyRef, batchRef, sinkType, errorCode, safe count, owner/runbook. Không gửi list emails/record content vào paging/Slack/JUnit report.

### 34.6. Monitor the monitor

Nếu event producer/collector offline, cleanup may continue mà evidence thiếu. Report unknown/missing telemetry, không tự coi no findings là no problem. Synthetic canary tests cần positive control: collector thật nhận một safe event.

## 35. Threat model cho retention testing

Một sai sót retention có thể gây **mất dữ liệu quá sớm**, **giữ dữ liệu quá lâu**, **tiếp tục sử dụng sai**, **tái tạo dữ liệu cũ** hoặc **rò qua bằng chứng/QA**.

| Failure/threat | Nguyên nhân | Kiểm thử hoặc kiểm soát |
|---|---|---|
| Purge trước deadline | Sai cutoff > vs >=/timezone | Before-at-after tests |
| Trữ quá thời hạn | Trigger sai; janitor không chạy | Trusted trigger and backlog |
| Reset vô hạn retention | updatedAt mỗi lần đọc | T0 change policy tests |
| Calendar month sai | 180d thay 6 tháng | Period/DST/month-end tests |
| Clock skew | Máy app/DB lệch giờ | Trusted instant boundary |
| Hold không được áp | Batch dùng stale hold state | Version/transaction checks |
| Hold quá rộng | Coi tất cả records nằm trong hold | Exact scope negative tests |
| Hold release race | Cleanup theo event cũ | EffectiveAt/version checks |
| Other legal obligation bị bỏ qua | Chỉ xem primary purpose | Multi-purpose policy tests |
| Purge cross-tenant | Query WHERE sai | Synthetic A/B and RLS tests |
| Foreign key cascade xóa sớm | Dependency retention khác | FK/cascade fixture tests |
| Partition drop chứa record chưa expired | Mixed retention partition | Partition eligibility tests |
| Replica vẫn phục vụ old data | Replay lag | Freshness/current-state gate |
| Cache sliding TTL vô hạn | Read refresh | Repeated access expiry tests |
| Search/RAG chunk còn sensitive note | Source delete không propagate | Chunk/source lineage tests |
| Kafka old event replay | Append-only log | Deletion/version guard |
| Kafka compaction hiểu sai | Tombstone không tức thì | Broker evidence limitations |
| RabbitMQ requeue vô hạn | Poison message | Bounded retry/owner/TTL |
| SQS visibility bị coi delete | Misunderstood semantics | Receive/delete tests |
| DLQ lâu hơn main topic | Independent retention | Per-queue lifecycle |
| Log/APM giữ body thừa | Error logger/agent | Safe logging and expiry |
| CI artifact giữ raw dump | Test failure/bundles | Synthetic fixtures/teardown |
| S3 delete marker còn old versions | Versioning | Version-aware validation |
| Cold archive bị coi xóa | Tier transition | Presence/disposition check |
| Immutable backup bị purge trái hold | Bad cleanup authority | Object lock/hold test |
| Restore hồi sinh deleted record | Old snapshot | Restore barrier/version ledger |
| Vendor không xóa | ACK bị coi success | Recipient evidence review |
| BI raw staging còn | Chỉ xóa final CSV | Source/export inventory |
| Stable hash key giữ ngoài purpose | Pseudonym misclassified | Linkability/retention |
| Model embeddings giữ history | Raw source deletion thiếu propagation | AI lineage/prompt/cache |
| Cleanup job crash sau mark | No retries/outbox | Idempotency/resumption |
| Broker/vendor request duplicate | No idempotency | Provider behavior tests |
| Job log raw record | Debug convenience | Metadata-only evidence |
| Query verifier dùng wrong role | RLS false absence | Authorized positive control |
| Retention registry UNKNOWN auto defaults | Missing governance | Fail-safe review |
| Data erased claim without backup proof | Overstatement | Per-sink evidence semantics |
| Operator purge production test | Unauthorized destructive test | Isolated-only execution |
| Weak test time travel | Sleeping/flaky CI | Injected Clock |
| Metric labels chứa PII | Observability self-leak | Cardinality allowlist |

### 35.1. Threat model phải theo exact scope

Không gộp “DB DELETE success” với “vendor copy deleted”. Mỗi boundary có mechanism, owner và kiểm chứng riêng. Nếu broker không hỗ trợ per-message purge, thiết kế **minimal event upfront + retention policy + replay/use suppression** thay vì hứa bảo đảm không có.

### 35.2. Độ nghiêm trọng không chỉ phụ thuộc số record

Xóa nhầm một record theo legal hold có thể gây hại lớn; giữ một secret trong log vendor có thể là high-risk dù volume nhỏ. Severity theo classification, obligations, actor, availability, exposure, persistence và evidence.

### 35.3. Các kiểm thử có thể gây rủi ro

Không chạy destructive race test trên production hoặc đưa real secrets/PII vào canary. Đặt validation ở isolated synthetic environment, approved controlled restore và policy review khi cần.

## 36. Ma trận 100 Test retention scenarios

Các test sử dụng **synthetic fixtures, fake clocks, approvals đúng scope và mocks cho external sinks**. Một ca PASS cần positive controls và actual verification trong môi trường đã ghi.

| ID | Tình huống kiểm thử | Kết quả kỳ vọng |
|---|---|---|
| T01 | Source asset chưa có retention owner | REVIEW/coverage gap |
| T02 | Data class UNKNOWN | No guessed default expiry |
| T03 | PurposeRef missing | RESTRICT/REVIEW |
| T04 | Trigger T0 không trusted | No destructive cleanup |
| T05 | Retention policy version không tồn tại | BLOCK/REVIEW |
| T06 | New field PII thêm vào schema | Policy review before copying |
| T07 | Recipient mới dùng retention khác | Data sharing review |
| T08 | Two purposes một record với nghĩa vụ khác | No arbitrary blanket delete |
| T09 | Aggregate potentially linkable | Classification review |
| T10 | Encryption được coi thay retention | Claim rejected |
| T11 | Now = T_exp minus 1ns | Preserve before expiry |
| T12 | Now = T_exp | Expired by reviewed boundary semantics |
| T13 | Now = T_exp plus 1ns | Eligible if no obligations |
| T14 | Code dùng greater-than thay greater-or-equal | Boundary regression fails |
| T15 | PostgreSQL truncates nanoseconds | Precision-aware test |
| T16 | Local midnight Asia/Ho_Chi_Minh | Correct UTC instant |
| T17 | DST spring-forward day | Calendar vs duration rule correct |
| T18 | DST fall-back day | No duplicate/ambiguous cutoff |
| T19 | Leap day 29/02 trigger | Reviewed calendar rule |
| T20 | 31/01 plus 1 calendar month | Reviewed month-end semantics |
| T21 | Client gửi occurredAt giả để kéo dài | Server trusted trigger wins |
| T22 | Delayed ingestion time | Event vs processing-time policy |
| T23 | App Clock và DB NOW lệch nhau | Time-source contract/alert |
| T24 | Cleanup scheduler chạy trễ | Expired-purpose access restricted |
| T25 | Cleanup job chạy sớm | No premature disposal |
| T26 | Active legal hold sau expiry | Preserve |
| T27 | Hold unknown do service outage | REVIEW, no destructive assumption |
| T28 | Hold không thuộc record này | Does not blanket block others |
| T29 | Two overlapping holds | Preserve until all applicable obligations cleared |
| T30 | Hold released before expiry | Re-evaluate, still keep until deadline |
| T31 | Hold released after expiry | Re-evaluate all other obligations |
| T32 | Hold applied between scan and delete | Version/transaction guard blocks |
| T33 | Duplicate hold release event | Idempotent and scoped |
| T34 | Retention-only record used by marketing | Purpose gate denies |
| T35 | Janitor account lacks approval | No destructive operation |
| T36 | DB row soft-deleted | Not claimed physical erase |
| T37 | Soft-deleted row still served by reporting | Access restriction regression |
| T38 | Hard DELETE committed | Scope-limited DB absence only |
| T39 | RLS hides existing row from verifier | UNKNOWN, not deleted |
| T40 | Partition contains mixed expiry | Cannot drop whole partition |
| T41 | Partition includes held record | Hold-safe partition strategy |
| T42 | FK cascade would remove preserved child | Block/review dependency |
| T43 | UPDATE changed source version during scan | Re-check guard |
| T44 | Two janitors select same row | Lease/locking/idempotency |
| T45 | Job crashes after PENDING mark | Safe recovery and retry |
| T46 | Job crashes after vendor request | Unknown outcome reconciliation |
| T47 | Duplicate cleanup request | Idempotent per sink |
| T48 | Batch pagination skips record | Coverage/aggregate test fails |
| T49 | New record arrives during scan | No accidental deletion |
| T50 | Dry run reports 0 because fixture absent | Positive control fail |
| T51 | Redis sliding TTL refresh from read | No unjustified lifetime extension |
| T52 | Source corrected, cache holds old contact | Invalidation/version gate |
| T53 | Cache expired key still physically resident | Scoped logical vs physical evidence |
| T54 | Tenant A cache event deletes tenant B key | Isolation deny |
| T55 | CDN old response after revoke | Current auth/expiry enforced |
| T56 | Search index retains deleted note | Derived cleanup finding |
| T57 | RAG chunk contains multi-source PII | Lineage/deletion review |
| T58 | Embedding called anonymous without review | Linkability/classification check |
| T59 | BI materialized view stale after delete | Refresh/use restriction |
| T60 | Analytics only needs aggregate but raw staging exists | Source minimization fail |
| T61 | Kafka consumer offset committed | Not broker record erased |
| T62 | Kafka compacted tombstone just published | Retention/compaction pending |
| T63 | Kafka retry topic retains old event | Separate policy verification |
| T64 | Kafka redrive after source deletion | Current version gate suppression |
| T65 | RabbitMQ ACK success | Not universal physical erase |
| T66 | RabbitMQ TTL moves message to DLQ | DLQ lifecycle accounted |
| T67 | RabbitMQ poison message requeues forever | Bounded retry/owner failure |
| T68 | SQS ReceiveMessage then visibility expires | Duplicate/retention handling |
| T69 | SQS DeleteMessage returns success | No vendor/backups erase claim |
| T70 | SQS DLQ policy longer than main | Per-queue owner/retention review |
| T71 | Logrotate local file, APM still stores body | Log copies review |
| T72 | Trace baggage stores stale customer ID | Telemetry minimization fail |
| T73 | Security audit has separate approved retention | Preserve under own purpose |
| T74 | CI JUnit report contains synthetic token-like marker | QA artifact retention |
| T75 | Preview teardown leaves DB volume | Cleanup PARTIAL |
| T76 | S3 delete creates versioned delete marker | Old versions accounted |
| T77 | Object moved to archive tier | Not ERASED |
| T78 | S3 Object Lock/hold rejects delete | Honor preservation |
| T79 | Object replicated to secondary region | Regional copy review |
| T80 | Export file deleted but downloaded by user | Client copy limitation |
| T81 | Backup snapshot includes deleted source row | Restore pre-reopen guard |
| T82 | Restore replays stale Kafka upsert | Deletion/version barrier |
| T83 | WAL contains historical data after SQL DELETE | No physical wipe claim |
| T84 | Immutable backup past source expiry | Approved backup policy/UNKNOWN |
| T85 | DR operator can browse full raw DB | Restricted access review |
| T86 | Vendor returns HTTP 202 to delete request | REQUEST_ACCEPTED only |
| T87 | Vendor attestation covers only active store | Backup/subprocessor UNKNOWN |
| T88 | Vendor has no per-record purge API | Contractual limitation/review |
| T89 | Email corrected but stable hash remains downstream | Pseudonym lifecycle |
| T90 | Small-group aggregate still linkable | Risk/retention review |
| T91 | Fake Clock test detects wrong cutoff | Unit boundary FAIL on mutation |
| T92 | Contract updated but tests use stale expected T0 | Policy-version gate |
| T93 | Sensor offline and no cleanup findings | BLOCKED/UNKNOWN, not PASS |
| T94 | Test fixture record never existed | Positive control required |
| T95 | Production dump used as QA fixture | Test-data governance fail |
| T96 | Hold data purged by careless integration test | Safety gate must prevent |
| T97 | Job emits full email list into alert | Evidence minimization fail |
| T98 | Record now absent but DLQ not inspected | Overall PARTIAL |
| T99 | 99 tests pass, one premature-delete test fails | Release blocked by critical finding |
| T100 | Source/Redis verified, vendor/backup unknown | Honest per-sink PARTIAL status |

### 36.1. Test coverage phân nhóm

**T01–T10:** Policy/data classification/purpose/inventory.  
**T11–T25:** Clock, cutoff, calendar/DST, trigger trust và scheduling.  
**T26–T35:** Legal hold, retention-only, concurrent updates và authority.  
**T36–T50:** PostgreSQL, partition, RLS, transaction, batch/retry.  
**T51–T60:** Cache/search/BI/RAG, derived data, cross-tenant.  
**T61–T70:** Kafka/RabbitMQ/SQS, retries, tombstones, DLQ.  
**T71–T80:** Logs/APM, CI, object storage versions, exports.  
**T81–T90:** Backup/restore, vendors, pseudonyms, aggregates.  
**T91–T100:** QA/metrics safety, policy versions, evidence completeness.

### 36.2. Test execution record mẫu

~~~text
TEST_ID: T32
ENVIRONMENT: isolated-postgresql-integration
DATA: synthetic booking record, sourceVersion=19
POLICY: TEST_BOOKING_RETENTION_V1
STEPS:
  1. Verify record exists and is eligible before concurrency event
  2. Apply approved synthetic hold, update sourceVersion to 20
  3. Let janitor conditional mutation attempt with expected version 19
EXPECTED: affected rows = 0, no downstream destructive dispatch
OBSERVED: conditional mutation rejected old version
RESULT: PASS_FOR_TESTED_DB_TRANSACTION
LIMITATIONS: vendor cleanup, backup copies and production roles not tested
~~~

### 36.3. Một test PASS phải có positive control

Nếu record chưa được seed, PostgreSQL DELETE affects 0 rows vẫn có thể do missing fixture. Kiểm record tồn tại/accessible theo correct authorized verifier trước khi thay clock. Nếu fake vendor chưa nhận request do network fail, test absence of forbidden content không được PASS.

### 36.4. Không dùng raw production data

Canary dùng synthetic fake identifiers, không copy historical user records hoặc real secrets vào CI/test topics. Nếu một tổ chức thực sự cần production-derived subset theo policy riêng, có authorization, minimization, test environment controls và retention riêng.

### 36.5. Không dùng một test để chứng minh tất cả

T12 PASS ở pure evaluator không chứng minh query DB, Kafka log cleanup hay vendor backups. Một hundred tests có thể vẫn thiếu mobile downloads, unowned shadow ETL hoặc cross-region copies; báo test coverage denominator và unknowns.

## 37. Runbook xử lý sự cố retention test

Một retention failure có thể gây mất dữ liệu không phục hồi hoặc vi phạm nghĩa vụ hạn chế xử lý. Không chữa lỗi bằng **DELETE all**, tắt hold checks hoặc cấp DBA account cho toàn team. Phải phân biệt **lỗi ở synthetic test**, **sự cố production đã xác minh** và **nguy cơ tiềm ẩn cần điều tra**.

### 37.1. Runbook A — Job xóa dữ liệu trước hạn

**Tín hiệu:** JUnit boundary test fail, janitor chọn records có expiry trong tương lai hoặc production metadata cho thấy premature purge.

1. Hạn/pause đúng cleanup job hoặc destructive path bị ảnh hưởng theo quyền và incident policy.
2. Ghi safe batchRef, policyRef, sourceVersion, cutoff, affected count và environment.
3. Không dump raw deleted rows vào incident chat.
4. Xác định trigger T0, fixed duration/calendar rule, timezone và precision.
5. Kiểm hold/other purpose obligations, DB transaction, partition boundaries và FK cascade.
6. Đánh giá actual production impact từ audit/backup evidence có thẩm quyền; test failure alone không chứng minh production data loss.
7. Sửa calculator/eligibility query và guard with approved policy.
8. Chạy synthetic before/at/after, calendar, hold và concurrency negatives.
9. Nếu restore cần thiết, áp current deletion/consent/hold ledger trước khi mở consumers; tránh hồi sinh stale PII.
10. Ghi incident outcome, affected sinks, unknowns, recovery assumptions và review approval.

### 37.2. Runbook B — Job giữ quá hạn do trigger sai

1. Kiểm data owner approved T0, expiry rule và policy version.
2. Điều tra job scan criteria, scheduling cadence, failed batches và backlog.
3. Phân biệt **expired-purpose use vẫn diễn ra** với **bytes còn chờ dọn**.
4. Hạn sử dụng trái purpose ngay theo policy, không chờ janitor hoàn tất.
5. Xác định sources, caches, BI, logs, DLQ và vendor copies của category bị ảnh hưởng.
6. Sửa trigger derivation/expiry computation trong trusted source.
7. Backfill dispositions theo scoped approved plan; không tự purge tất cả rows.
8. Thêm test event time vs ingestion time, createdAt vs closedAt, unrelated updates.
9. Monitor overdue backlog với owner/SLO và per-sink statuses.
10. Báo evidence và limitations, không claim all erased từ một batch success.

### 37.3. Runbook C — Legal hold bị bỏ qua

1. Ngăn destructive workflow với hold-scope đang nghi ngờ.
2. Xác định matterRef, hold effectiveAt, record scope, authorization và current registry version.
3. Kiểm race giữa candidate selection và DELETE, stale cache hoặc external hold service outage.
4. Đánh giá records thực tế có bị xóa hay chỉ marked; preserve evidence theo thẩm quyền.
5. Không sử dụng global admin purge hoặc bỏ constraints để sửa nhanh.
6. Reconcile other legal/contract obligations và restrictions on processing.
7. Thêm atomic version/hold check ở mutation boundary.
8. Test hold active, unknown, wrong-scope, release, overlapping holds và concurrency.
9. Kiểm derived/replicated copies nhưng không biến hold thành quyền xử lý marketing.
10. Ghi xác minh per-sink và review với legal/records authority.

### 37.4. Runbook D — Source đã xóa nhưng Redis/search vẫn phục vụ data

1. Xác minh source record correction/delete version và current purpose.
2. Hạn stale read paths hoặc route tới authoritative source khi cần.
3. Kiểm cache key/TTL/sliding refresh, index source lineage và reindex pipeline.
4. Tránh paste old/new email vào logs.
5. Invalidate scoped keys/index chunks theo approved test/operation; không flush toàn production cache tùy ý.
6. Thử tenant A/B, late delivery và read replica lag.
7. Kiểm RAG prompt/context và vendor/model copies nếu đi qua search.
8. Ghi USED_RESTRICTED, INDEX_REFRESHED hoặc UNKNOWN theo evidence.
9. Thêm version-aware cache/consumer tests.
10. Review data classification của stale derivatives.

### 37.5. Runbook E — DLQ/Retry giữ data lâu hơn main queue

1. Inventory main topic, retry/DLQ, connector/mirror và broker backups.
2. Kiểm classification của original value/key/headers và exception metadata.
3. Không download raw DLQ payload lên máy cá nhân để inspect.
4. Kiểm broker-specific TTL/compaction/queue expiry và redrive behavior.
5. Hạn redrive nếu source purpose/revoke/delete state không còn hợp lệ.
6. Xác định approved retention từng copy, owners và hold obligations.
7. Sửa bounded retry, restricted DLQ, metadata-only error handling khi được yêu cầu.
8. Test synthetic poison message, source correction, replay/restore và ACL.
9. Dọn theo exact sink capability; không coi ACK/offset là physical erase.
10. Ghi statuses/unknown copies, owner và hạn review.

### 37.6. Runbook F — Object storage còn old versions sau khi current key mất

1. Xác định bucket/region/object classification và versioning configuration.
2. Phân biệt delete marker, previous versions, archive tiers, incomplete uploads và replicas.
3. Kiểm object lock/WORM/legal hold trước bất kỳ mutation nào.
4. Không dùng ListObjects dưới wrong role làm evidence all versions absent.
5. Test isolated versioned bucket với synthetic object và expected retention transitions.
6. Xem CDN/download copies, export links và vendor transfers đã phát.
7. Review lifecycle policy, replication và cross-account grants.
8. Chỉ chạy disposal được owner/retention authority phê duyệt.
9. Xác minh đúng provider/version/method và giữ limitations.
10. Ghi per-version/sink evidence, không claim all client devices erased.

### 37.7. Runbook G — Restore backup hồi sinh data đã xóa

1. Cách ly restored DB/index/broker khỏi API và external side effects.
2. Xác định snapshot time, sourceVersion và current trusted deletion/hold ledger.
3. Kiểm records cũ, cached views, old Kafka upserts/retries và vendor dispatch.
4. Áp current lifecycle restrictions/corrections trước khi mở consumers.
5. Ngăn stale version ghi đè newer tombstone.
6. Test synthetic deleted record v22 vs snapshot v19 và active held record.
7. Không coi restored row visible đồng nghĩa pháp lý phải erase physical backup ngay.
8. Verify scoped use suppression, index/cache cleaning và backup retention policy.
9. Có DR/data owner approval trước controlled reopen.
10. Ghi những copies vẫn stored nhưng restricted vs actually disposed.

### 37.8. Runbook H — CI/test artifacts chứa production-derived data

1. Restrict CI artifacts/preview environment and related access theo incident approval.
2. Xác minh provenance: raw dump, masked subset, screenshot, JUnit report, database volume.
3. Không sao chép full production dump sang chat/ticket/local laptop để triage.
4. Nếu secret thật bị lộ, theo workflow revoke/rotate.
5. Kiểm runners, caches, artifacts, buckets, logs, backups và external scanning vendors.
6. Thay bằng synthetic fixtures hoặc transformation được phê duyệt.
7. Dọn copies đúng retention/hold constraints; test teardown success/failure.
8. Thêm provenance gates, artifact scanning và CI role separation.
9. Ghi closure theo method và copies chưa truy được.
10. Review permission/restriction của test data với privacy/security owners.

### 37.9. Runbook I — Vendor xác nhận DELETE nhưng không có bằng chứng backups

1. Xác định contract, processor/subprocessors, data categories, source/recipient refs.
2. Tách request accepted, active store deletion, backups/archives và support logs.
3. Không coi HTTP 200/202 hoặc email “đã nhận” là verified all-copy deletion.
4. Yêu cầu evidence/attestation theo contractual process và timeframe có thẩm quyền.
5. Hạn future transfer ngoài purpose trong khi xử lý nếu phù hợp.
6. Kiểm local retry/queue/cache/export copies độc lập.
7. Nếu provider không hỗ trợ per-record wipe, đánh giá limitations và approved retention.
8. Test fake vendor adapter cho retries, timeouts, duplicate delete requests.
9. Ghi unknown backup/subprocessor statuses với owner.
10. Báo trạng thái PARTIAL hoặc ACKNOWLEDGED_NOT_VERIFIED thay false COMPLETED.

### 37.10. Runbook J — Một cleanup job báo thành công nhưng sensor không thu evidence

1. Kiểm scheduler actual run, DB mutations và job status; không tin heartbeat đơn thuần.
2. Kiểm metrics/event exporter, collector health, dropped events, rule names.
3. Nếu verifier không có quyền, gắn UNKNOWN chứ không VERIFIED.
4. Chạy synthetic known-positive và known-negative test với collector positive control.
5. Không bật raw PII body logging để “bù mất observability”.
6. Phân biệt data disposition correctness với thiếu telemetry.
7. Reconcile work items pending trong idempotent lifecycle journal.
8. Xem per-sink copies chưa có evidence, không reset toàn status.
9. Sửa metrics/alert config và lập test sensor-off.
10. Ghi monitoring outage window và những claims chưa thể xác minh.

### 37.11. Mẫu kết luận sự cố

> Batch retention đã được sửa để kiểm trusted expiry, current sourceVersion và approved hold trước mutation. Đã xác minh bằng synthetic integration tests trên PostgreSQL với cutoff trước/đúng/sau hạn và trường hợp race. Cache test đã xác minh invalidation cho keys trong phạm vi; Kafka DLQ, production object versions và vendor backup chưa có evidence hoàn chỉnh. Không có cơ sở kết luận mọi bản sao bị xóa vật lý. **STATUS=PARTIAL_WITH_OWNER_AND_REVIEW.**

## 38. Case study: kiểm thử retention end-to-end cho hệ thống đặt lịch

**Kiến trúc giả định:** Booking API bằng Spring Boot, PostgreSQL primary/read replica, Redis, Kafka outbox + DLQ, object storage cho CSV exports, BI warehouse, RAG support search, notification vendor và CI environments. Dữ liệu **đa tenant** với hợp đồng lưu giữ theo từng purpose.

### 38.1. Các bảng nguồn synthetic

~~~text
bookings(
    booking_ref,
    tenant_ref,
    customer_ref,
    status,
    closed_at,
    source_version,
    contact_email,
    support_notes
)

retention_decisions(
    safe_record_ref,
    purpose_ref,
    policy_ref,
    trigger_at,
    expiry_at,
    latest_source_version,
    disposition,
    updated_at
)

data_holds(
    hold_ref,
    scoped_record_ref,
    effective_from,
    released_at,
    authority_ref
)

export_jobs(
    export_ref,
    approved_fields_ref,
    purpose_ref,
    recipient_ref,
    created_at,
    state
)
~~~

Một hold không chỉ là boolean; bảng ví dụ cần constraints, authorization, overlapping scopes và trusted effective-time semantics trong hệ thật.

### 38.2. Business purposes khác nhau

| Consumer/use case | Fields needed | Retention trigger minh họa |
|---|---|---|
| Booking API | Current booking status và data được owner xem | Trusted booking lifecycle |
| Reminder service | Current approved contact tại delivery | Reminder completion/valid window |
| Monthly BI | Aggregate day/month/status/count | Approved report run/dataset lifecycle |
| Support RAG | Notes/chunks theo case và ACL | Case lifecycle/source version |
| Security audit | Minimal actor/action/policy refs | Trusted audit event |
| QA | Synthetic fixtures/logs | Test completion |
| Backup/DR | Recovery snapshot | Backup creation/rotation policy |

### 38.3. Giả lập fixture 30 ngày

Ngày 1/11/2026 00:00 UTC, synthetic booking A closed. **Test-only duration** 30 ngày → example expiry 1/12/2026 00:00 UTC. Tạo:
- Record A: closed, no hold, before expiry.
- Record B: same expiry nhưng active legal hold.
- Record C: closed + reopened source version mới.
- Record D: record đã deleted nhưng còn event in DLQ.
- Record E: other tenant, authorization boundary.
- Record F: correction sourceVersion 22, cache/index version 19.
- Export G: file có current và older version.
- Vendor H: fake delete request, returns 202 Accepted.

### 38.4. E2E flow

~~~mermaid
sequenceDiagram
    participant QA as JUnit/Test harness
    participant P as Retention policy
    participant DB as Synthetic PostgreSQL
    participant J as Janitor
    participant C as Cache/Search
    participant Q as Broker/DLQ
    participant V as Mock vendor
    participant E as Safe evidence store

    QA->>DB: Seed synthetic records A-F
    QA->>P: Load approved test policy + fake clock
    QA->>J: Run before expiry
    J->>DB: Check current trigger/version/hold
    DB-->>J: Preserve A and held B
    J->>E: Safe keep/hold metadata
    QA->>J: Run at expiry
    J->>DB: Recheck A version and no hold
    J->>DB: Mark scoped disposal
    J->>C: Request invalidation by safe ref
    J->>Q: Suppress stale replay / review DLQ
    J->>V: Send scoped fake deletion request
    V-->>J: Accepted, not verified
    J->>E: Per-sink disposition
    QA->>E: Compare actual evidence with oracle
~~~

### 38.5. Kịch bản bug đầu tiên: sai cutoff

Janitor dùng **now > expiresAt** nên đúng 00:00 record A chưa được restrict/dọn. Unit test at-expiry FAIL. Fix comparison, rerun exact boundary, microsecond precision DB tests và long scheduler delay behavior. Không đổi test expected để phù hợp bug.

### 38.6. Kịch bản bug thứ hai: xóa nhầm held record

Tại 00:00, janitor SELECT B as eligible; hold được áp sau SELECT trước DELETE. Nếu DELETE by ID không guard version/hold, B mất trái policy. Test concurrency interleaving phải fail; sửa conditional mutation và recheck trusted hold authority.

### 38.7. Kịch bản bug thứ ba: DLQ còn contact cũ

Source đã xóa record D nhưng retry worker redrive old event, gửi reminder với fake old contact. Test current sourceVersion/purpose gate phải chặn; retention cleanup của broker/DLQ theo chính sách riêng, không tuyên bố Kafka offset commit đã erase.

### 38.8. Kịch bản bug thứ tư: object versions và backup

Export G có current version bị delete nhưng older version trong bucket; snapshot DR vẫn chứa row A. Test active API absence và object version inventory/restore barrier độc lập. Backup có thể còn dưới approved recovery policy; nó vẫn là copy tồn tại.

### 38.9. Kịch bản bug thứ năm: vendor ACK sai nghĩa

Fake vendor H trả HTTP 202 cho deletion request. Nếu app đặt status=ALL_ERASED, test fail. Status đúng tại thời điểm đó là **REQUEST_ACCEPTED**, chờ attest/verification theo contract.

### 38.10. Kết quả sau sửa

~~~json
{
  "testRunRef": "booking-retention-case-demo-01",
  "sourcePolicy": "TEST_BOOKING_RETENTION_V1",
  "environment": "isolated-integration",
  "expiryBoundaryTest": "PASS",
  "holdConcurrencyTest": "PASS",
  "sourceVersionRecheck": "PASS",
  "cacheInvalidationTest": "PASS_FOR_TEST_KEY",
  "kafkaReplaySuppressionTest": "PASS_FOR_TEST_CONSUMER",
  "objectCurrentVersionTest": "PASS_FOR_TEST_BUCKET",
  "oldObjectVersions": "PENDING_APPROVED_LIFECYCLE",
  "backupRestoreGuard": "PASS_FOR_ISOLATED_RESTORE",
  "vendorDeleteRequest": "ACKNOWLEDGED_NOT_VERIFIED",
  "productionCopies": "NOT_ASSESSED",
  "overallStatus": "PARTIAL_WITH_LIMITATIONS",
  "rawPersonalDataInReport": false
}
~~~

### 38.11. Đánh giá đúng năng lực

Một dự án hoàn thành không chỉ làm tất cả records biến mất. Nó phải **giữ đúng cái phải giữ, ngừng sử dụng cái hết purpose, xử lý copies theo policy và không tạo false proof**. Trong trường hợp hold và backup, tồn tại dữ liệu có thể là compliance với preservation obligation trong khi processing bị hạn chế.

### 38.12. Review sau mỗi thay đổi kiến trúc

Thêm Kafka DLT, Redis replica, new BI export, RAG vector store, cross-region backup, new vendor hoặc CI artifact archive làm **ma trận retention và test coverage** thay đổi. Không coi bài test vừa PASS trên topology cũ là đủ cho topology mới.

## 39. Năm mươi sai lầm phổ biến khi test retention

1. **Cho rằng retention là một cột TTL duy nhất cho cả module.**
2. **Dùng createdAt mặc định mà không xác minh time-zero business trigger.**
3. **Dùng updatedAt tự reset expiry sau mỗi read/update không liên quan.**
4. **Dùng 180 ngày thay cho sáu tháng lịch không có approval.**
5. **Bỏ qua DST, leap day và timezone của policy.**
6. **So thời điểm dạng string local và UTC không xác định.**
7. **Không test đúng cutoff, chỉ thử “trước vài ngày/sau vài ngày”.**
8. **Đổi expected test theo code sai để suite xanh.**
9. **Dùng Thread.sleep/time host trong CI thay injected Clock.**
10. **Không xét precision Instant nano vs PostgreSQL microsecond.**
11. **Chỉ test expired rows bị delete, không test unexpired rows được giữ.**
12. **Không có positive control nên 0 rows affected vẫn PASS.**
13. **Coi mark PENDING_DISPOSAL là dữ liệu đã xóa.**
14. **Coi soft delete là physical erasure.**
15. **Coi HTTP 404 do RLS/role deny là proof deletion.**
16. **Coi VACUUM/DELETE là xóa mọi WAL/backup/snapshot bytes.**
17. **Không test legal hold active và hold UNKNOWN.**
18. **Cho rằng hold cho phép mọi tiếp tục xử lý/marketing.**
19. **Coi hold một record là lý do giữ cả partition vô hạn.**
20. **Không test hold apply/release concurrency ngay trước DELETE.**
21. **Bỏ qua other preservation obligations khi purge source.**
22. **Không test FK cascade/trigger khiến dependent record bị xóa sớm.**
23. **Đọc candidate xong DELETE by ID mà không recheck version.**
24. **Không test janitor multi-worker/double processing.**
25. **Coi batch job SUCCESS nghĩa tất cả copies đã được dọn.**
26. **Quên row mới đến/late events khi partition scan.**
27. **Dùng Redis cache TTL thay source retention policy.**
28. **Cho sliding TTL tự kéo dài lifetime ngoài approved purpose.**
29. **Không test search/RAG chunks sau source correction/delete.**
30. **Coi embedding hoặc hash stable ID là anonymous.**
31. **Không kiểm staging raw data khi final aggregate sạch.**
32. **Coi Kafka offset commit là message physical erase.**
33. **Coi Kafka tombstone/compaction là xóa tức thì mọi copies.**
34. **Coi RabbitMQ ACK hoặc SQS DeleteMessage là đã xóa bên vendor.**
35. **Không inventory retry/DLQ vì main queue có retention.**
36. **Redrive event cũ sau revoke mà không current policy gate.**
37. **Không xét source version/correction khi restore old backup.**
38. **Không test S3 old versions/delete markers/replication.**
39. **Coi chuyển object hot sang archive tier là đã xóa.**
40. **Xóa immutable data chịu legal hold bằng admin bypass để test pass.**
41. **Coi xóa log local là đã xóa APM, SIEM và alert tickets.**
42. **Dùng raw production PII trong CI/test fixture.**
43. **Không áp retention cho screenshot, JUnit XML, container volume.**
44. **Ghi raw deleted row vào audit evidence rồi giữ lâu.**
45. **Dùng real secret làm canary để kiểm detector.**
46. **Coi vendor HTTP 200/202 là verified deletion mọi backups.**
47. **Không phân biệt access restriction và physical disposition.**
48. **Không có owner cho unknown copies/vendor/snapshot.**
49. **Báo 100% PASS khi test BLOCKED/UNKNOWN hoặc sensor không chạy.**
50. **Tự chạy destructive production purge không có authorization để kiếm evidence.**

### 39.1. Một lỗi logic thời gian có thể gây hai kiểu vi phạm

Nếu team chọn time-zero sai, họ có thể giữ dữ liệu quá lâu hoặc xóa trước khi nghĩa vụ kết thúc. Vì vậy **must-retain-before** và **must-restrict/dispose-after** đều cần test. Bài toán không phải chỉ tạo một SQL DELETE đúng cú pháp.

### 39.2. Một bản sao đã transfer tạo nghĩa vụ riêng

Kafka DLQ, vendor notification, object export và backup có thể giữ dữ liệu theo semantics khác nhau. **Source SQL DELETE** là một phần của vòng đời, không phải bằng chứng mọi bản sao đã xử lý. Mỗi copy cần scope, owner, policy và verifier.

### 39.3. Bằng chứng sai có thể nguy hiểm hơn test fail

Một report ghi ALL_ERASED khi không có quyền inspect DLQ/vendor/backup có thể làm team ngừng điều tra. UNKNOWN/PARTIAL với giới hạn rõ và owner là kết quả đúng khi evidence chưa đủ.

## 40. Bài tập thực hành: xây retention test suite hoàn chỉnh

**Bối cảnh:** Một nền tảng Spring Boot đa tenant dùng PostgreSQL, Redis, Kafka với retry/DLQ, object storage, BI, RAG và SaaS provider. Các data assets gồm booking records, support notes, export files, audit logs, test artifacts và backups. Chính sách thật chưa được giả định; hãy dùng **một test policy minh họa được phê duyệt trong bài tập**, không áp lịch này cho production.

### Bài tập 1 — Data map và retention matrix

Vẽ data-flow graph với source, cache, broker, DLQ, BI, files, logs, vendor, backup và test artifacts. Gán classification/purpose/T0/expiry authority/hold/copy owner cho từng node.

### Bài tập 2 — T0 theo business event

Có bookingCreated, bookingClosed, caseReopened, billingCompleted và userUpdatedProfile. Chọn T0 từ **policy được định nghĩa trước**, giải thích vì sao updatedAt không tự được reset expiry và test delayed/out-of-order events.

### Bài tập 3 — Fixed duration và calendar period

Viết expected expiry cho một rule Duration-based và một rule 6 calendar months theo ZoneId. Test month-end, 29/02 và DST; nêu quy tắc inclusive/exclusive.

### Bài tập 4 — Fake Clock unit tests

Dùng Clock.fixed để test T_exp−epsilon, T_exp, T_exp+epsilon mà không sleep. Mutation code từ >= thành > phải làm test fail.

### Bài tập 5 — Legal hold priority

Tạo synthetic record expired nhưng active hold, unknown hold, hold vừa released và hold wrong-scope. Nêu expected PRESERVE/REVIEW/ELIGIBLE theo authority và không coi hold cho phép analytics.

### Bài tập 6 — Multiple purposes

Một customer record có booking history, marketing preference và minimal security audit. Thiết kế field/purpose-specific retention; không xóa mọi data hoặc giữ mọi data theo thời hạn dài nhất một cách máy móc.

### Bài tập 7 — PostgreSQL source SQL

Tạo synthetic table với trusted trigger/expiry/version/hold. Viết SELECT candidates và conditional UPDATE PENDING_DISPOSAL theo version; test affected rows, positive control và timing.

### Bài tập 8 — Hold concurrency race

Giả lập janitor list record v19, hold authority thay trạng thái và sourceVersion v20, sau đó janitor cố mutation. Assertion: không phát destructive dispatch; ghi safe version conflict reason.

### Bài tập 9 — PostgreSQL partitions

Tạo hai partitions có late data và một held row. Chỉ rõ khi nào drop partition được phép, nếu mixed retention thì xử lý thế nào. Test boundary time và FK cascades.

### Bài tập 10 — Multi-worker janitor crash

Chạy hai synthetic workers với bounded batches, fake failure sau mark hoặc after dispatch. Thiết kế leases, idempotency, retries, safe journal và reconcile.

### Bài tập 11 — Redis TTL và source deletion

Tạo cache synthetic object với TTL sliding; chứng minh repeated GET không thể kéo dài life vượt approved deadline. Test correction/sourceVersion và tenant isolation.

### Bài tập 12 — Search/RAG cleanup

Tạo support notes synthetic bị deleted/corrected; một document có nhiều chunks và embeddings. Thiết kế lineage, index invalidation, source ACL và fake model prompt contract.

### Bài tập 13 — Kafka retention vs consumer offset

Tạo topic main/retry/DLT trong test broker. So offset commit, topic cleanup, compaction/tombstone và actual retrievability theo config. Không claim physical backup erasure.

### Bài tập 14 — RabbitMQ và SQS

Giải thích ACK/NACK/requeue, RabbitMQ TTL/DLX, SQS visibility/DeleteMessage/DLQ. Tạo tests cho duplicate deliveries, poison message và retention status, giữ broker-specific expected semantics.

### Bài tập 15 — Object versioning và archived files

Trong isolated S3-compatible test bucket, tạo object v1/v2, delete current key, inspect old versions và lifecycle metadata. Test object lock/hold; không dùng bucket production.

### Bài tập 16 — Backup restore reappearance

Seed synthetic record v19, delete tại v22, tạo old snapshot/restore vào isolated env. Kiểm current deletion ledger, chặn stale upserts và không mở API/consumers trước khi pass.

### Bài tập 17 — SaaS delete mock

Fake vendor nhận deletion request trả 202, sau đó giả lập completion/timeout/duplicate. Thiết kế state machine REQUESTED/ACKNOWLEDGED/VERIFIED_FOR_SCOPE/UNKNOWN; không dùng vendor thật để thử.

### Bài tập 18 — Log/APM/CI artifacts

Tạo synthetic error path và CI report để kiểm log rotation, centralized APM retention, JUnit XML, screenshots, container volume. Trình bày artifacts owner, TTL và teardown.

### Bài tập 19 — Policy-as-code YAML

Xây retention testing contract với data class, purpose, trusted trigger, calendar semantics, preservation, per-sink evidence, unknown handling, QA artifacts. Không hardcode arbitrary production durations.

### Bài tập 20 — Property-based tests

Sinh synthetic instants, durations và holds để test no-premature-delete, monotonicity, no accidental reset, hold safety và version guard. Nêu giới hạn của random tests với legal/timezone edge cases.

### Bài tập 21 — Negative tests và positive controls

Giả lập fixture chưa insert nên DELETE affected 0, verifier thiếu quyền nên 404, mock vendor chưa nhận request vì network down. Chỉ ra vì sao các kết quả này không được ghi PASS.

### Bài tập 22 — Metrics và alerting

Thiết kế low-cardinality metrics cho eligible/held/pending/verified/unknown, job latency/backlog và sensor health. Tránh customer email/object key/record ID làm label. Viết alert theo approved SLO.

### Bài tập 23 — Incident simulation

Chọn một trong ba sự cố: premature purge of held row, excessive retention in DLQ hoặc restored deleted record. Viết containment, data impact, source/root cause, copies, remediation và limitations.

### Bài tập 24 — 100-case test plan

Chọn tối thiểu 30 trong T01–T100: phải có time boundaries, legal hold, DB version/concurrency, cache, message/DLQ, object versions, vendor ACK, backup restore, CI artifacts và monitoring gap. Gán owner/severity/env/evidence.

### Bài tập 25 — Acceptance memo

Soạn memo gồm policy/classification provenance, purpose/trigger, retention window, sink inventory, test coverage theo denominator, synthetic fixtures, results, physical-vs-logical deletion semantics, unknown copies, remediation owners và release decision. **Không viết “all erased” khi chưa đủ evidence.**

### 40.1. Rubric đánh giá

| Nhóm | Tiêu chí đạt |
|---|---|
| Governance | Policy, owner, classification, purpose và hold authority rõ |
| Time semantics | T0 trusted, cutoff, timezone, calendar/DST được test |
| Safety | Before-expiry/hold records không bị purge |
| Disposal | Eligible records xử lý đúng authorization và state machine |
| Reliability | Concurrency, retries, idempotency, crash windows |
| DB/storage | RLS, partitions, cache, object versions/replicas |
| Broker | Main/retry/DLQ khác nhau, current state/replay guard |
| Derived data | BI, search/RAG, pseudonym, logs và export |
| Third party | Approved recipients, ACK/attestation/unknown |
| Restore | Reapply current deletion/hold/version trước reopen |
| Test quality | Synthetic, positive control, deterministic fake clock |
| Evidence | Per-sink verification, no raw PII, honest limitations |

### 40.2. Phạm vi kiểm thử an toàn

Không cấp quyền DBA toàn production cho QA, không chạy purge job trên bucket/DB backup đang hold, không gửi canary ra endpoint không được phép. **Nếu thiếu quyền hoặc thiếu policy, ghi BLOCKED/REVIEW/UNKNOWN chứ không tự thao tác destructive để lấy PASS.**

## 41. Checklist nghiệm thu Test retention

Checklist dưới đây tách **policy/clock, authority, database/jobs, copies, testing và evidence**. Đánh dấu PASS chỉ khi đúng môi trường, identity, policy version, sink và verifier scope đã được xác minh.

### 41.1. Retention contract và data inventory

- [ ] Data assets/sinks/copies được inventory, có owner và classification.
- [ ] Mỗi data category liên kết approved purpose và retention authority.
- [ ] Trigger T0 là business event được tin cậy, không tự đoán createdAt.
- [ ] Retention period, inclusive/exclusive cutoff và time source được phê duyệt.
- [ ] Calendar periods khác fixed durations được định nghĩa rõ.
- [ ] Không tự reset retention bằng unrelated updates/reads.
- [ ] Policy version và sourceVersion có lineage/test references.
- [ ] Retention-only/hold tách permission to preserve khỏi permission to process.
- [ ] Multiple purposes/obligations được đánh giá trước disposal.
- [ ] Data class UNKNOWN, missing T0/recipient/owner không auto eligible.
- [ ] Derived/pseudonymized/aggregate data được review linkability.
- [ ] Backup/vendor/cloud region và test/CI artifacts có policy riêng.
- [ ] Không dùng retention mặc định từ cloud vendor làm quy định tổ chức.

### 41.2. Clock, T0 và expiry boundary

- [ ] Unit tests dùng injected Clock, không Thread.sleep để kiểm cutoff.
- [ ] Test T_exp−epsilon, T_exp, T_exp+epsilon.
- [ ] Test trước hạn đảm bảo dữ liệu hợp lệ vẫn được giữ.
- [ ] Test sau hạn kiểm restriction và disposal theo approved window.
- [ ] Test UTC/local timezone theo policy và chuyển đổi Instant đúng.
- [ ] Test DST forward/backward khi có timezone liên quan.
- [ ] Test leap day, end-of-month, end-of-year và calendar additions.
- [ ] Test Java Instant precision vs DB stored timestamp precision.
- [ ] Test event occurredAt vs ingestedAt và delayed/out-of-order events.
- [ ] Reject untrusted client timestamp làm thời điểm T0 nếu policy không cho phép.
- [ ] Cleanup cadence/delay được đo riêng từ expiry instant.
- [ ] Job timezone/service nodes không tự thay policy zone.

### 41.3. Hold, authorization và safety

- [ ] Legal hold/other preservation obligations có authority và scope đúng.
- [ ] Hold active chặn destructive disposal đúng phần dữ liệu.
- [ ] Hold UNKNOWN không được coi là NONE.
- [ ] Hold release dẫn tới re-evaluation, không auto erase.
- [ ] Overlapping/wrong-scope holds được test.
- [ ] Test hold applied giữa candidate selection và mutation.
- [ ] Current sourceVersion/policyVersion được recheck ở DB transaction.
- [ ] Janitor workload có quyền đúng scope, không DBA read-all mặc định.
- [ ] Cross-tenant tests ngăn purge hoặc verify record sai tenant.
- [ ] Soft delete và physical erase claims được phân biệt.
- [ ] Retention-only data không bị dùng cho marketing/BI/AI ngoài purpose.
- [ ] Không chạy destructive operations trên production chỉ để test.
- [ ] Data chịu hold/immutable recovery không bị test teardown purge trái phép.

### 41.4. Database và scheduling

- [ ] Candidate selection dựa approved expiry, trusted record state và hold.
- [ ] Conditional UPDATE/DELETE dùng version/eligibility guard phù hợp.
- [ ] Test affected row count, positive control và verifier permissions.
- [ ] RLS/view-owner/role behavior được kiểm với actual database roles.
- [ ] Test PostgreSQL partition mix, late events, FK cascades.
- [ ] Test multi-worker/lease/locking và duplicate batch.
- [ ] Test worker crash trước/sau mark/dispatch/external ACK.
- [ ] Cleanup task idempotent; duplicate không làm hỏng state.
- [ ] PENDING_DISPOSAL không bị coi đã xóa.
- [ ] Batch logs chỉ chứa safe counts, policy, sink, reason và state.
- [ ] Job metrics có overdue backlog, held, version conflicts, unknown.
- [ ] Dry-run candidate list được đối chiếu independent fixture oracle.
- [ ] Scheduler success không bị dùng như evidence all copies handled.

### 41.5. Caches, messaging và derived data

- [ ] Redis/cache expiry, sliding TTL và explicit invalidation được kiểm.
- [ ] Cross-tenant cache keys/sourceVersion không leak data cũ.
- [ ] Search index/snippets/BI materialized views có copy retention/lineage.
- [ ] RAG chunks, embeddings và provider prompts được xét khi source deleted.
- [ ] Kafka main/retry/DLQ có per-topic ACL/retention policy.
- [ ] Kafka offset commit/tombstone/compaction không bị coi immediate erasure.
- [ ] RabbitMQ ACK/NACK/TTL/DLX được test đúng queue type.
- [ ] SQS visibility/DeleteMessage/DLQ semantics được kiểm theo provider.
- [ ] Redrive/replay recheck current source purpose/hold/version.
- [ ] CDC/analytics before/after images không tự nhân PII ngoài purpose.
- [ ] Traces/log/APM errors không giữ raw sensitive payload ngoài policy.
- [ ] QA/CI screenshots/reports/volumes/artifacts có cleanup/retention.
- [ ] Derived copies không bị đánh VERIFIED chỉ vì source DELETE pass.

### 41.6. Files, backups, vendors và restore

- [ ] Object current version, old versions và delete markers được phân biệt.
- [ ] Archive/cold-tier transition không được gọi ERASURE.
- [ ] Object lock/WORM/legal hold semantics được tôn trọng.
- [ ] Cross-region replicas, export recipients và signed download links được xét.
- [ ] Backup snapshot/rotation có approved retention và reader ACL.
- [ ] Restore workflow cách ly trước khi áp current lifecycle decisions.
- [ ] Old data không phục vụ hoặc bị replay trái quyền sau restore.
- [ ] WAL/transaction logs/broker replicas được báo đúng giới hạn physical disposal.
- [ ] Vendor/subprocessor có data schedule, region, retention và owner.
- [ ] Request/HTTP ACK từ vendor không bị coi all-copy deletion verified.
- [ ] Khi vendor không hỗ trợ per-record delete, giới hạn được ghi rõ.
- [ ] Unknown vendor backups/browser downloads vẫn có owner/review.
- [ ] Không xóa preservation copies chỉ để báo dashboard toàn xanh.

### 41.7. Verification, QA và reporting

- [ ] Mọi negative assertion có synthetic positive control tồn tại.
- [ ] Data fixture là synthetic trừ khi production-derived có approval riêng.
- [ ] Fake Clock/fixtures/test topics và mock vendor nằm trong môi trường được phép.
- [ ] Test reporter không log raw PII, secrets hoặc full deleted rows.
- [ ] PASS_FOR_TESTED_SCOPE nêu role, sink, method, version và evaluation time.
- [ ] BLOCKED/UNKNOWN/PARTIAL không bị ghi thành PASS.
- [ ] Per-sink states gồm USE_RESTRICTED, RETENTION_PENDING, VERIFIED_FOR_SCOPE, UNKNOWN.
- [ ] Evidence có owner, classification và retention riêng.
- [ ] Test coverage đo theo data-flow edges/copies và policy categories, không chỉ code lines.
- [ ] Tests cho cutoff, hold, version race, retries, restore và vendor ACK có regression gate.
- [ ] Monitoring collector có positive signal/health checks; không có event không tự là zero risk.
- [ ] Findings severity cao (premature deletion, hold breach, secret copy) được ưu tiên đúng.
- [ ] Root-cause fix và remediation historical copies được quản độc lập.
- [ ] Data owner/privacy/legal/security/vendor owners review khi policy và scope đổi.
- [ ] STEP 4 writing và QA nội dung chuyên môn sau đó được phân biệt rõ.

**Ghi nhớ:** *Test retention* không chỉ kiểm một job chạy sau N ngày. Nó kiểm **dữ liệu nào cần giữ, vì mục đích gì, từ thời điểm T0 nào, trong điều kiện giữ/hạn chế/xóa nào và ở những bản sao nào**. Một thiết kế đúng phải **không xóa trước hạn hoặc khi legal hold đang hiệu lực**, **không tiếp tục sử dụng sai khi hết purpose**, **xử lý source/derived copies theo chính sách từng nơi** và **ngăn old data hồi sinh từ replay/restore**. Cần **fake Clock, kiểm tra cutoff, authorization và version guards, per-sink integration tests, synthetic fixtures, positive controls, idempotency và monitoring**. SQL DELETE success, Kafka ACK/offset, object 404 hoặc vendor HTTP 200 **không chứng minh mọi bản sao đã bị xóa vật lý**. Khi backup, DLQ, APM, AI hoặc recipient bên ngoài chưa được kiểm chứng, hãy ghi **PARTIAL/UNKNOWN có owner và giới hạn rõ ràng**, thay vì hứa “all data erased”.
