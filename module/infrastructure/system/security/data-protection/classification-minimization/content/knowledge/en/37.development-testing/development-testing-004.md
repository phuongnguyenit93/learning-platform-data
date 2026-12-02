# Seed data minimization: Dữ liệu khởi tạo và kiểm thử vừa đủ, không nhân bản thông tin nhạy cảm

> **Chương:** Development và testing  
> **Chủ đề:** Seed data minimization  
> **Phạm vi mô-đun:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ. Người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau khi học, người học có thể:

1. Giải thích **seed data minimization** trong development, testing, CI, staging, demo và local environment; phân biệt seed cấu hình tham chiếu, fixtures, synthetic test data, golden samples và production clone.
2. Xác định **mục đích kiểm thử, assertions, data contract, dependency graph và ranh giới môi trường** trước khi sinh hoặc nạp dữ liệu.
3. Tạo **số bản ghi, số cột, độ chi tiết, thời gian lưu và số bản sao nhỏ nhất đủ chứng minh behavior**, thay vì dùng production dump cho mọi kiểm thử.
4. Thiết kế **seed hoàn toàn hư cấu**, với các định danh/địa chỉ liên hệ không thể vô tình dùng để gửi email, SMS, thanh toán hoặc gọi API thật.
5. Tạo fixtures **deterministic, idempotent, có namespace, tenant-isolated, không va chạm khi test song song** và vẫn phản ánh ràng buộc PK/FK, state machine, thời gian, quyền truy cập.
6. Chọn đúng **valid, invalid, boundary, negative security, performance, anonymization/masking, deletion/retention và data quality** scenarios.
7. Kiểm soát quyền nạp seed, database profile, migration/seeding scripts, Spring Boot, SQL, test container, transaction rollback và cleanup.
8. Nhận diện dữ liệu nhạy cảm trong **free text, file/PDF/OCR, log, event, DLQ, database snapshot, cache, analytics/AI và artifact CI** dù bảng seed trông giống dữ liệu giả.
9. Đánh giá rủi ro khi dùng **production-derived masked datasets**, hạn chế nguồn thật và dùng approval/lineage/privacy testing khi có ngoại lệ.
10. Tạo **policy-as-code, seed manifest, kiểm thử tự động, evidence và case study giao vận** để vận hành seed theo vòng đời và kiểm chứng không rò dữ liệu.

## 1. Seed data minimization là gì?

**Seed data** là dữ liệu được đưa vào một môi trường hệ thống nhằm chuẩn bị trạng thái ban đầu để ứng dụng chạy, demo hoặc kiểm thử. Nó có thể là vài mã danh mục, một user giả, một nhóm role/permission hoặc hàng nghìn bản ghi mô phỏng cho performance test.

**Seed data minimization** yêu cầu chỉ tạo và nạp những **bản ghi, thuộc tính, mối quan hệ, thời kỳ, độ chính xác và bản sao cần thiết** cho mục đích được phê duyệt. Bảo vệ dữ liệu seed theo **môi trường, người nhận, thời hạn và rủi ro liên kết**; không giả định “test data” tự động ít nhạy cảm.

Ví dụ, một test kiểm tra endpoint xem trạng thái đơn hàng thường chỉ cần:

~~~text
Tenant:        SYN-TENANT-A
Actor:         SYN-ACTOR-A
Order:         SYN-ORDER-A-001
Status:        DELIVERED
Assignment:    actor has allowed access to this order
Expected:      GET status returns DELIVERED
~~~

Test đó **không cần** số điện thoại, địa chỉ thật, toàn bộ chứng từ giao hàng, ảnh người nhận, lịch sử thanh toán hoặc production snapshot chứa một triệu đơn hàng.

### 1.1. Seed tối thiểu không đơn giản là ít dòng nhất

Một bài test chống đọc chéo tenant có thể cần **hai tenants và hai orders có cùng local reference**, thêm role không được phép. Nếu chỉ tạo một tenant/one happy-path row thì dữ liệu tuy ít nhưng **không đủ kiểm chứng bảo mật**. Minimization nghĩa là **ít nhất mà vẫn đủ kiểm thử**, không phải cắt bỏ scenario quan trọng.

### 1.2. Vì sao seed thường bị bỏ qua trong privacy review?

- Database test được coi là “không có dữ liệu người dùng”.
- Developer thường chép một record production để tái hiện bug rồi commit vào fixtures.
- Mẫu CSV/JSON trở thành dữ liệu mặc định của nhiều môi trường.
- Một file có tên **sample, dummy, fake hoặc demo** có thể chứa hồ sơ thật đã đổi tên.
- CI artifacts, logs, screenshots và test reports tạo bản sao mới.
- Test có thể gọi **email/SMS/payment/webhook/AI provider** thật.
- Khi kiểm thử xong, dữ liệu tồn tại trong volume, snapshot hoặc cache lâu hơn mục đích.

### 1.3. Tuyên bố cần bằng chứng

Câu “toàn bộ seed là synthetic” cần có **provenance và kiểm thử nguồn**, không chỉ tên bảng. Một production row bị thay phone vẫn có thể giữ **address, exact timestamps, free-text notes, document metadata hoặc linkage keys**.

## 2. Phân biệt reference data, seed, fixture, synthetic và production clone

| Khái niệm | Bản chất | Cách quản trị |
| --- | --- | --- |
| **Reference/configuration data** | Danh mục/mã được ứng dụng cần để chạy | Có thể triển khai production với change control |
| **Development seed** | Dữ liệu ví dụ giúp lập trình viên chạy local | Synthetic, sandbox, cleanup và scope |
| **Test fixture** | Dữ liệu có expected outcomes cho một test | Bounded, deterministic, scenario-specific |
| **Factory-generated data** | Dữ liệu tạo từ rules/constraints/seed | Có guardrails, dễ tái tạo |
| **Synthetic data** | Dữ liệu hư cấu hoặc do model sinh mô phỏng | Không mặc định anonymous nếu học từ nguồn thật |
| **Golden dataset** | Dataset tham chiếu cho regression/benchmark | Versioned, review source/labels/retention |
| **Masked production sample** | Dữ liệu thật đã biến đổi một số fields | Vẫn có thể linkable, phải review source/copies |
| **Pseudonymized production data** | Đổi trực tiếp identifiers nhưng còn liên kết | Không coi là dữ liệu không nhạy cảm |
| **Anonymized data** | Đã đánh giá giảm khả năng nhận diện theo chuẩn thích hợp | Cần bằng chứng và giới hạn nhận định |
| **Production clone/snapshot** | Copy toàn phần hoặc phần lớn dữ liệu thật | High-risk, chỉ theo exception có quyền |
| **Load-test generator** | Tạo volume/traffic theo mô hình | Không cần raw records cho volume đơn thuần |
| **Migration validation fixture** | Ràng buộc trạng thái cũ/mới | Không cần production record nếu synthetic đủ |

### 2.1. Reference data có thể hợp lệ ở production

Các mã như **ORDER_STATUS=CREATED/DELIVERED**, feature flags đã được duyệt hoặc country codes có thể là **reference/config data**, không phải test PII. Nhưng một “admin account mặc định” với mật khẩu tĩnh trong reference seed là rủi ro bảo mật nghiêm trọng. **Schema/config seeds và user/demo seeds phải tách biệt**.

### 2.2. Fixture khác seed dùng chung

Một fixture nên có mục đích và expected assertion:

~~~text
scenarioRef: AUTHZ-CROSS-TENANT-DENY
fixtureSet: 2 tenants + 2 orders + 2 actors
expected: actor A cannot read order B
cleanup: rollback or scoped delete
~~~

Seed dùng chung cho local demo có thể có nhiều bản hơn, nhưng không nên tạo mọi tình huống âm tính hoặc bulk data trong cùng database mặc định.

### 2.3. Golden không đồng nghĩa production

Một bộ dữ liệu regression được giữ lâu nên được **tạo từ synthetic fixtures hoặc nguồn đã đánh giá và được phép**. Gọi production dump là “golden” không thay mục đích, classification và retention.

## 3. Threat model: Seed data có thể gây rò rỉ qua đâu?

| Rủi ro | Cơ chế | Biện pháp |
| --- | --- | --- |
| Production record in Git | Copy hồ sơ thật vào .sql/.json | Synthetic factory, provenance review, scanners |
| Contact thật được sinh ngẫu nhiên | Faker tạo email/phone có thể sử dụng | Safe placeholders, sandbox sinks |
| Seed chạy nhầm production | Boot profile/script bị bật sai | Deployment guardrails + least privilege |
| Default credentials | Password/token/API key tĩnh trong seed | Secret provisioning riêng, test-only fake secrets |
| Cross-tenant fixtures lẫn dữ liệu | ID trùng/câu query thiếu tenant | Namespace, composite keys, auth tests |
| Snapshot production đưa vào staging | Dễ test nhưng nhiều raw fields | Exception approval hoặc synthetic alternative |
| Free text nhạy cảm | Ghi chú copy từ ticket thật | Fictional templates, content scan |
| Files/media | PDF/image có text layer hoặc EXIF thật | Generated files, byte/metadata checks |
| CI artifacts chứa SQL dump | Attach DB snapshot sau test fail | Restricted artifacts và cleanup |
| Test logs/stack traces | In toàn bộ DTO, SQL bind, payload | Metadata-only logs, redaction |
| Outbound side effects | Seed phone dẫn tới gửi SMS thật | Test gateways/mocks/network deny |
| Test container volume | Volume còn nguyên sau job | Ephemeral storage, scoped cleanup |
| Local database lâu không xóa | Developer giữ snapshot nhiều tháng | TTL/owner/review và automatic reset |
| Materialized/search/vector copies | Fixtures được index/cached | Copy inventory và disposal |
| Seed làm mở quyền | Demo account/role ADMIN wildcard | Minimal synthetic roles, no prod privileges |
| Too-small dataset | Bỏ sót tenancy/security bugs | Scenario coverage không chỉ row count |
| Too-large dataset | Tăng copy/exposure/chi phí | Row/size budgets per suite |
| Biến đổi dữ liệu thật không đủ | Unique timestamps/joins còn định danh | Privacy/near-duplicate/linkage review |

### 3.1. Mô hình attacker

Một đối thủ có thể là người truy cập repository, artifact server, log viewer, shared staging DB, vendor demo account hoặc một app test dùng credential sai. Rủi ro phụ thuộc **đường truy cập thật, classification, source lineage, khả năng join dữ liệu phụ và phạm vi chia sẻ**.

### 3.2. Nguyên tắc ưu tiên nguồn

Nếu use case có thể được test bằng **zero-production-source rules**, đó thường là điểm khởi đầu mạnh. Khi cần distribution/correlation thật, tìm cách lấy **đặc tính aggregate được review**, rồi mới cân nhắc nguồn thật có phép và đánh giá privacy riêng.

## 4. Từ yêu cầu kiểm thử tới dữ liệu cần thiết

Trước khi tạo dữ liệu, viết **test data requirements** theo assertion.

| Loại kiểm thử | Yêu cầu dữ liệu | Không cần mặc định |
| --- | --- | --- |
| Unit test | Một object hoặc vài values đúng/sai | Database/production snapshot |
| Controller/API contract | Request/response shape, auth identity giả | Contact/address thật |
| Repository integration | PK/FK, NULL, indexes, query predicates | Toàn bảng nguồn production |
| Security authorization | Nhiều actors/tenants/roles và denied cases | Nhiều nghìn khách thật |
| Workflow/state machine | Valid/invalid transitions, time ordering | Hồ sơ ngoài workflow |
| Concurrency/idempotency | Cùng key/sequence, retries, race | Historical production replay toàn bộ |
| Migration tests | Old/new schema states, edge values | Full production dump |
| Data-quality tests | Null, duplicate, malformed, outlier synthetic | Hồ sơ lỗi thật |
| Performance/load | Volume, skew, relationship density và traffic | Định danh thật |
| UI/demo | Vài hàng dễ nhìn và safe text/images | Full event history |
| Analytics | Join, aggregates, representative scenarios | Raw person-level rows |
| AI/RAG evaluation | Fictitious prompts/docs/chunks theo task | Real customer chat/ticket mặc định |
| Deletion/retention | Active, expired, held, corrected states | Real legal case |

### 4.1. Viết bảng assertion → fixture

~~~text
Assertion: user A cannot read B's order
  requires:
    tenants: A, B
    actors: A, B
    orders: one per tenant
    collision: same local orderRef
    permissions: actor A owns only A
  does_not_require:
    phone, address, delivery_note, payment, document

Assertion: delivery status cannot go backward
  requires:
    one shipment
    versions: 4, 5
    events: newest then stale
  does_not_require:
    customer profile or external provider

Assertion: retention hold prevents destructive delete
  requires:
    one asset with synthetic holdRef
    one asset without hold
    approved disposition decision
  does_not_require:
    real evidence document
~~~

### 4.2. Đừng lấy số lượng bản ghi làm proxy cho chất lượng

100.000 rows toàn happy path có thể kém hữu ích hơn 20 rows được xây để bao phủ **null, unauthorized read, composite FK, retry, unique constraints, stale deletion**. Mỗi row nên có lý do hoặc thuộc nhóm volume/load rõ.

## 5. Các chiều minimization của seed

| Chiều | Câu hỏi | Biện pháp |
| --- | --- | --- |
| **Collection/source** | Có đọc production không? | Dùng factory/no-source khi đủ |
| **Row count** | Cần bao nhiêu records? | Bounded fixture sizes, suite-specific |
| **Column set** | Test có dùng field đó không? | Chỉ nạp fields cần, nullable hợp lệ |
| **Precision** | Cần GPS/timestamp chính xác? | Zone/time bucket khi đủ |
| **Relationships** | Cần bao nhiêu tenants/links? | Minimal valid FK graph |
| **History** | Cần sự kiện cả năm? | Short synthetic time window |
| **Identity** | Có cần external contact thật? | Opaque IDs/test sink references |
| **Free text/media** | Có cần raw document? | Fictitious short templates, generated files |
| **Copies** | DB, snapshots, logs, CI artifacts? | Ephemeral, no unnecessary export |
| **Retention** | Khi nào xong bài test? | Cleanup/TTL theo workflow |
| **Recipients** | Ai cần dataset? | Restrict dev/CI/vendor scope |
| **Actions** | Test có được gửi email/SMS? | Mocks/sandbox, deny live egress |
| **Classification** | Output còn liên kết cá nhân? | Actual data/category review |
| **Versioning** | Có nhiều fixture versions vô chủ? | Manifest, owner, expiry |
| **Performance cost** | Có cần tạo rất nhiều byte/file? | Seed budgets và dedicated suite |

### 5.1. Giảm dữ liệu nguồn trước khi masking

Nếu chỉ test status, không cần trích **phone/address** từ production rồi masking; tốt hơn **không thu những field đó**. Nguyên tắc data minimization bắt đầu từ lựa chọn nguồn, không chờ hậu xử lý.

### 5.2. Tách environment scope

Một bộ seed cho local unit tests không nên được tự động copy sang **staging, QA cloud, vendor demo và performance lab**. Mỗi môi trường có access, region, key, outbound integration và retention riêng.

## 6. Nguyên tắc tạo seed không dùng dữ liệu production

Ưu tiên sinh fixtures từ:

1. **Schema và business constraints** đã được phép sử dụng.
2. **Enums/reference values** được duyệt.
3. **Synthetic identifiers** có namespace rõ ràng.
4. **Domain scenarios** do QA/engineering thiết kế.
5. **Fictitious free text/templates**.
6. **Clock/timestamps hư cấu** hoặc seedable pseudo-random generator.
7. **Sandbox resources và mocks** cho bên nhận.
8. **Aggregated distributions đã review** nếu performance test thật sự cần.

### 6.1. Namespace tránh đụng production

~~~text
tenantRef: SYN-TENANT-A
actorRef: SYN-ACTOR-A1
orderRef: SYN-A-ORDER-0001
shipmentRef: SYN-A-SHIP-0001
evidenceRef: SYN-A-DOC-0001
eventRef: SYN-A-EVT-0001
contactRef: SYN-CONTACT-SINK-A
~~~

Những IDs là **mẫu minh họa**; ở production có thể có định dạng ID khác. Cần đảm bảo namespace được chặn khỏi các API nghiệp vụ thật và không trùng dữ liệu thực khi kết nối nhầm.

### 6.2. Email, số điện thoại và địa chỉ test

Không nên generate địa chỉ email/phone ngẫu nhiên trông thật rồi gửi thông báo. Ưu tiên **test mail sink, sandbox provider, fake contactRef không gọi được, domain dành cho tài liệu/kiểm thử và network egress deny**. Ngay cả example@example.test cũng chỉ là dữ liệu demo; gửi email thật tới bất kỳ đích nào vẫn cần guardrails.

### 6.3. Không tạo “admin/admin” trong seed mặc định

Một seed chứa tài khoản đặc quyền tên admin và mật khẩu mặc định có thể trở thành lỗ hổng nếu chạy nhầm môi trường. Test authorization nên dùng **mock identities/synthetic users với quyền tối thiểu**, credential test tạm thời từ secret test manager và không thể dùng ở production.

## 7. Seed như một đồ thị phụ thuộc nhỏ nhất

Trong một domain giao vận, một order có thể cần tenant và actor, một shipment cần order, evidence cần shipment. Tạo dữ liệu theo **thứ tự phụ thuộc**, không copy nguyên database.

~~~mermaid
flowchart TD
    A[Scenario + assertions] --> B[Choose minimal entities]
    B --> C[Synthetic tenants and actors]
    C --> D[Synthetic orders]
    D --> E[Shipments and assignments]
    E --> F[Minimal events or evidence]
    F --> G[Validate PK/FK, tenant, time, state]
    G --> H[Execute test]
    H --> I[Cleanup and verify]
~~~

### 7.1. Có thể tách graph theo test suite

- **Authorization suite:** 2 tenants, 2 users, 2 orders, 2 role assignments.
- **Order workflow suite:** 1 tenant, 1 order, 2 trạng thái và 1 invalid transition.
- **Invoice relation suite:** 1 order, vài line items đúng tổng.
- **Retention suite:** 1 active, 1 expired, 1 hold.
- **Performance suite:** Nhiều orders/events sinh theo công thức trong môi trường riêng.
- **Search/OCR suite:** Một tài liệu synthetic có text layer giả và một tài liệu âm tính.

### 7.2. Bắt buộc kiểm tra quan hệ khi generate

Một generator có thể sinh IDs nhìn đẹp nhưng thiếu FK, cross-tenant relationships hoặc business constraints. Đó là data quality bug. Nếu test muốn **cố tình invalid**, phải tạo trong fixture **negative-test** riêng với expected failure rõ ràng.

### 7.3. Không tạo chuỗi quan hệ để “thật” hơn mà không dùng đến

Một test kiểm tra column masking không nhất thiết cần 10.000 invoices, delivery logs và tài liệu OCR. Càng nhiều dependency, cleanup và incident surface càng lớn.

## 8. Deterministic seeds: Tái lập được nhưng không cố định bí mật

**Determinism** giúp chạy lại test với cùng input cho cùng output. Thường có ích cho unit/integration/CI regression và điều tra bug.

### 8.1. Một seed kiểm thử có cấu trúc

~~~yaml
fixtureSetRef: SYN-ORDER-STATUS-V3
generatorRef: order-fixture-factory-v2
purposeRef: order_status_integration_testing
sourceDataUsed: false
randomSeed: 20261130
fixedClock: "2026-01-01T00:00:00Z"
tenantRefs:
  - SYN-TENANT-A
  - SYN-TENANT-B
recordBudgets:
  ordersPerTenant: 3
  shipmentsPerTenant: 2
permittedEnvironments:
  - local-test
  - ci-ephemeral
expectedScenarios:
  - valid_status_lookup
  - cross_tenant_denied
  - stale_event_ignored
cleanupPolicyRef: ephemeral_test_data_cleanup
~~~

Đây là **manifest giả định**, không phải cấu hình một framework có thể chạy trực tiếp.

### 8.2. Seed số ngẫu nhiên không phải secret

Seed cố định để reproducible tests **không được dùng làm khóa mã hóa, mật khẩu hoặc security token**. Khi sinh tokens có giá trị xác thực thực tế, dùng secure random và controls riêng; tốt nhất **không tạo credential có quyền production** trong fixture.

### 8.3. Đồng hồ giả

Dùng một **fixed Clock** để test retention, expiry hoặc scheduling, tránh phụ thuộc giờ thực khiến test flake. Nhưng cần test riêng timezone, DST, leap day, clock skew và expiry boundaries bằng kịch bản có chủ đích.

### 8.4. Các nguồn không xác định khác

Ngay cả với randomSeed cố định, test có thể không deterministic nếu phụ thuộc vào **database sequence toàn cục, parallel scheduling, unordered SQL results, network service, locale, timezone hoặc file timestamp**. Cần khóa phạm vi, sort và cách điều khiển time đúng.

## 9. Idempotency: Chạy seed nhiều lần không nhân đôi dữ liệu

Một seed script có thể được chạy lại do CI retry, container restart, local setup hoặc deployment. **Idempotency** giúp chạy lại không tạo thêm bản ghi vô nghĩa, nhưng semantics khác nhau theo loại seed.

### 9.1. Ví dụ SQL dùng PostgreSQL ON CONFLICT

~~~sql
-- Reference data được duyệt, không phải user/demo data.
INSERT INTO order_status_ref (status_code, display_label)
VALUES
  ('CREATED', 'Created'),
  ('ASSIGNED', 'Assigned'),
  ('DELIVERED', 'Delivered'),
  ('CANCELLED', 'Cancelled')
ON CONFLICT (status_code)
DO UPDATE SET display_label = EXCLUDED.display_label;
~~~

Lệnh là **ví dụ**, giả định bảng order_status_ref có unique/primary key status_code, quyền migration phù hợp và update được phê duyệt. Với reference data trong production, việc tự ghi đè label thủ công có thể không hợp yêu cầu change management; phải phân biệt reference seed có quản trị với test fixture.

### 9.2. Dùng khóa riêng cho test

~~~sql
-- Trong sandbox, dùng ID namespace SYN.
INSERT INTO test_orders (
  tenant_ref, order_ref, status, created_at
)
VALUES (
  'SYN-TENANT-A', 'SYN-A-ORDER-001', 'CREATED',
  TIMESTAMPTZ '2026-01-01T00:00:00Z'
)
ON CONFLICT (tenant_ref, order_ref)
DO NOTHING;
~~~

**DO NOTHING** có thể che sai lệch nếu record cùng key nhưng data cũ khác expected. Vì vậy seed test nghiêm ngặt nên **assert effective row values, fail on drift hoặc reset môi trường**. Không lấy “không lỗi SQL” làm bằng chứng fixture đúng.

### 9.3. Idempotent không nghĩa không có side effects

Seed có thể phát event, gửi email, tạo file, gọi webhook hoặc kích hoạt trigger. Chạy lại cùng row không bảo đảm **notification/external side effect** không lặp. Cần outbox suppression/mock integration hoặc lifecycle guard thích hợp.

## 10. Test isolation và chạy song song

Nhiều test jobs có thể chạy chung database hoặc schema, tạo lỗi va chạm và tăng nguy cơ cross-tenant exposure.

### 10.1. Phương án isolation

| Cách | Ưu điểm | Giới hạn |
| --- | --- | --- |
| In-memory DB per test | Nhanh, dễ reset | Khác semantics DB production |
| Testcontainers DB per suite/job | Cô lập engine/cấu hình gần thật | Cần quản trị resource/runtime |
| Schema per test worker | Ít chi phí hơn per DB | Cleanup và privilege boundary phức tạp |
| Transaction rollback | Tốt cho test synchronous/DB-only | Không rollback external events/services |
| Tenant namespace per suite | Tránh key collision | Chưa thay DB auth isolation |
| Test DB snapshot sạch | Khởi tạo nhanh | Snapshot phải synthetic/reviewed |
| Shared staging DB | Dễ dùng nhiều team | Stale data, race, leaked privileges/copies |
| Dedicated performance DB | Tách khối lượng lớn | Chi phí, lifecycle/backup riêng |

### 10.2. Fixture identity phải bao gồm scope

~~~text
SYN-<suite>-<worker>-<tenant>-<scenario>-<sequence>
~~~

Trong code thực, bảo đảm format/length/key constraints và không để IDs quá dài. Nếu test chạy song song nhưng mỗi job dùng đúng một hardcoded orderRef, một job cleanup có thể xóa dữ liệu của job khác.

### 10.3. Cleanup theo ownership, không DELETE toàn bảng

Một test nên có **testRunRef/namespace** để xóa đúng records do nó tạo, trong môi trường được kiểm soát. Không chạy **DELETE FROM users** hoặc TRUNCATE production-like shared table mù. Kiểm tra foreign keys, hold, service state và quyền trước destructive cleanup.

### 10.4. Transaction rollback không thu hồi side effects

Database rollback không tự xóa **Kafka events, object storage files, cache, provider email/SMS, logs hoặc search indexes**. Test integration cần mock/outbox isolation và per-target cleanup.

## 11. Negative tests: Tạo đủ dữ liệu để bắt lỗi phân quyền

Tối thiểu hóa seed phải **giữ độ sắc của security tests**. Bộ fixture chỉ có một actor và một tenant không thể chứng minh chống truy cập chéo tenant.

### 11.1. Matrix tối thiểu cho authorization

| Actor | Tenant | Asset | Quyền dự kiến |
| --- | --- | --- | --- |
| SYN-ACTOR-A | SYN-A | SYN-A-ORDER-001 | ALLOW_STATUS |
| SYN-ACTOR-A | SYN-A | SYN-A-ORDER-002 | DENY_UNASSIGNED nếu use case yêu cầu |
| SYN-ACTOR-A | SYN-B | SYN-B-ORDER-001 | DENY_CROSS_TENANT |
| SYN-ACTOR-B | SYN-B | SYN-B-ORDER-001 | ALLOW_STATUS |
| SYN-SUPPORT-REVIEWER | Scoped case | SYN-A-ORDER-001 | ALLOW_CASE_PROJECTION |
| SYN-ANONYMOUS | None | Bất kỳ asset riêng tư | DENY |
| SYN-REVOKED-ROLE | SYN-A | SYN-A-ORDER-001 | DENY_AFTER_REVOKE |
| SYN-BULK-READER | SYN-A | Toàn bộ bảng raw | DENY_UNAPPROVED_BULK |

### 11.2. Dùng cùng local resource ID để bắt thiếu tenant predicate

~~~text
tenant A: order_ref = 001
tenant B: order_ref = 001

Expected:
  GET /orders/001 as A  -> order A only
  GET /orders/001 as B  -> order B only
  direct API with tenant=B while actor=A -> DENY
~~~

Nếu test chỉ tạo IDs unique toàn hệ thống, một query thiếu tenant WHERE có thể **vô tình vẫn đúng**. Tạo collision có chủ đích là một ví dụ **ít data nhưng test mạnh**.

### 11.3. Kiểm thử masking, labeling và export

Seed nên bao gồm các **nhãn hư cấu và field categories** để kiểm tra policy, nhưng không cần raw PII. Ví dụ restricted-case synthetic documentRef và free-text giả có marker **SYN-SENSITIVE-MARKER**, nhằm kiểm tra output masking mà không dùng tên/địa chỉ thật.

### 11.4. Kiểm thử các đường bypass

Cần test **UI/API, direct SQL view/table grants, scheduled export, bulk endpoints, Kafka consumer, document gateway, cache và restore** theo use case. Có thể dùng một fixture graph nhỏ đi qua các đường này thay vì copy production.


## 12. SQL schema và seed nhỏ nhất cho một tình huống giao vận

Ví dụ dưới dùng cú pháp **PostgreSQL** trong sandbox. Nó minh họa quan hệ tenant–order–shipment và một tập data cực nhỏ. **Không chạy vào production** hoặc database chứa data thật; SQL phục vụ bài học, không phải migration hoàn chỉnh.

### 12.1. Bảng test có composite keys

~~~sql
CREATE TABLE test_tenants (
    tenant_ref TEXT PRIMARY KEY,
    display_name TEXT NOT NULL
);

CREATE TABLE test_orders (
    tenant_ref TEXT NOT NULL,
    order_ref TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_ref, order_ref),
    FOREIGN KEY (tenant_ref)
        REFERENCES test_tenants(tenant_ref)
);

CREATE TABLE test_shipments (
    tenant_ref TEXT NOT NULL,
    shipment_ref TEXT NOT NULL,
    order_ref TEXT NOT NULL,
    assigned_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_ref, shipment_ref),
    FOREIGN KEY (tenant_ref, order_ref)
        REFERENCES test_orders(tenant_ref, order_ref),
    CHECK (completed_at IS NULL
           OR completed_at >= assigned_at)
);
~~~

### 12.2. Một seed nhỏ, có chủ đích

~~~sql
INSERT INTO test_tenants (tenant_ref, display_name) VALUES
('SYN-A', 'Synthetic Tenant A'),
('SYN-B', 'Synthetic Tenant B');

-- Cùng local orderRef nhằm bắt query thiếu tenant scope.
INSERT INTO test_orders (
    tenant_ref, order_ref, status, created_at
) VALUES
('SYN-A', 'ORDER-001', 'DELIVERED',
 TIMESTAMPTZ '2026-01-01T00:00:00Z'),
('SYN-B', 'ORDER-001', 'CREATED',
 TIMESTAMPTZ '2026-01-01T00:10:00Z');

INSERT INTO test_shipments (
    tenant_ref, shipment_ref, order_ref,
    assigned_at, completed_at
) VALUES
('SYN-A', 'SHIP-001', 'ORDER-001',
 TIMESTAMPTZ '2026-01-01T00:05:00Z',
 TIMESTAMPTZ '2026-01-01T00:20:00Z'),
('SYN-B', 'SHIP-001', 'ORDER-001',
 TIMESTAMPTZ '2026-01-01T00:15:00Z', NULL);
~~~

Các bảng đều mang tiền tố **test_** trong ví dụ; một tổ chức thực có thể test chính schema app bằng isolated DB và factory, không cần tạo schema riêng chỉ vì bài hướng dẫn dùng prefix. Mục tiêu là **cô lập dữ liệu và quyền**, không phải đặt tên cho đẹp.

### 12.3. Query xác minh tenant FK

~~~sql
SELECT s.tenant_ref, s.shipment_ref
FROM test_shipments AS s
LEFT JOIN test_orders AS o
  ON o.tenant_ref = s.tenant_ref
 AND o.order_ref = s.order_ref
WHERE o.order_ref IS NULL;
~~~

Với bộ valid fixtures và FK đã áp, kỳ vọng **0 hàng**. Trong negative test, thử insert shipment sai tenant và assert database/API từ chối; không bỏ FK để seed dễ chạy.

### 12.4. Xác minh đúng scenario

~~~sql
SELECT tenant_ref, order_ref, status
FROM test_orders
WHERE order_ref = 'ORDER-001'
ORDER BY tenant_ref;
~~~

Kỳ vọng có **hai hàng thuộc hai tenant khác nhau**. Query business khi trả cho actor A phải có authorization đáng tin để chỉ hiện hàng của A, không chỉ dựa vào orderRef.

## 13. Reference seed khác demo/test seed trong migration

Một dự án có thể dùng Flyway hoặc Liquibase cho schema và reference data. Điểm quan trọng là phân biệt:

- **Schema migration:** định nghĩa bảng, constraints, indexes.
- **Approved reference data migration:** enum/danh mục cần cho production, có owner/change control.
- **Test/demo seed:** users hư cấu, orders giả, invalid cases, performance rows; **không tự chạy trong production**.
- **One-off backfill:** dữ liệu business phải chuyển đổi theo kế hoạch; không gọi là “test seed”.
- **Repair script:** sửa dữ liệu thật có review, không trộn cùng local fixture.

### 13.1. Ví dụ cây tài nguyên mang tính minh họa

~~~text
src/main/resources/db/migration/
  V1__create_domain_schema.sql
  V2__approved_reference_codes.sql

src/test/resources/seed/
  small_authorization_fixture.sql
  order_state_machine_fixture.sql
  retention_hold_fixture.sql

src/test/java/.../
  SyntheticOrderFactory.java
  OrderStatusRepositoryIT.java

separate-perf-fixtures/
  workload_specification.yml
~~~

Đây chỉ là **mô hình sắp xếp**; không tạo những file này trong workspace. Điều cần tránh là thả **V3__insert_demo_customers.sql** vào production migration location mà runner mặc định sẽ quét.

### 13.2. Chỉ đổi naming không phải bảo vệ

Một migration đặt tên “test” nhưng được include trong production changelog vẫn có thể chạy. Bảo vệ thực sự cần **build/deploy configuration, allowed resource locations, database identity, environment checks, secret/connection isolation và pipeline policy**.

### 13.3. Reference data cũng cần idempotency và governance

Cập nhật danh mục reference có thể tác động data thật; dùng migrations có version và testing, tránh tự chạy script on-start để ghi đè production modifications ngoài change control. Có owner và rollback strategy cho config seeds.

### 13.4. Một fixture đổi theo business rule

Nếu trạng thái giao hàng thêm RETURNED, test fixture có thể đổi schema/scenario version. Đừng sửa production reference table bằng một fixture chỉ để tests pass. **Schema truth và test assumptions phải được cập nhật rõ ràng**, có CI regression.

## 14. Spring Boot: Factory cho dữ liệu hư cấu có giới hạn

Một factory typed giúp tách synthetic fixtures khỏi ORM entity và ngăn vô tình đưa PII thật vào test. Ví dụ Java 17 dưới đây **không kết nối database, không gửi mạng và không sinh contact thật**:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.SplittableRandom;

public final class MinimalOrderFixtureFactory {
    public record OrderSeed(
            String tenantRef,
            String orderRef,
            String status,
            Instant createdAt) {}

    private static final String[] STATUSES = {
        "CREATED", "ASSIGNED", "DELIVERED", "CANCELLED"
    };

    public List<OrderSeed> generate(
            String tenantRef, int count, long seed, Clock clock) {
        if (tenantRef == null ||
                !tenantRef.matches("SYN-[A-Z0-9-]{1,24}")) {
            throw new IllegalArgumentException(
                "Synthetic tenantRef required");
        }
        if (count < 1 || count > 5000) {
            throw new IllegalArgumentException(
                "Seed row budget exceeded");
        }
        if (clock == null) {
            throw new IllegalArgumentException(
                "Clock required");
        }

        var random = new SplittableRandom(seed);
        var list = new ArrayList<OrderSeed>(count);
        Instant base = clock.instant();
        for (int index = 0; index < count; index++) {
            String ref = tenantRef + "-ORDER-" +
                    String.format("%06d", index);
            String status = STATUSES[
                    random.nextInt(STATUSES.length)];
            list.add(new OrderSeed(
                    tenantRef,
                    ref,
                    status,
                    base.plusSeconds(index * 60L)));
        }
        return List.copyOf(list);
    }
}
~~~

### 14.1. Những điểm có chủ đích

- **Record chỉ chứa bốn fields**; không có name, phone, address, note, token.
- **SYN-** namespace giúp nhận diện test-only reference, không là authentication.
- **count <= 5000** là budget ví dụ, không phải giới hạn áp cho mọi hệ thống.
- **Clock** injection cho phép deterministic test time.
- **SplittableRandom** phù hợp simulation, **không** tạo cryptographic secrets.
- Có thể sinh vài cases chuyên biệt thay vì random status cho tests cần precise expected state.
- Không tự tạo side effects như email/SMS/webhooks.

### 14.2. Factory không thay DB constraints

Java generator có thể trả một list hợp lệ về type nhưng database vẫn cần **PK/FK, row policy, tenant ownership và uniqueness**. Integration test phải insert qua repository/DAO với transaction, assert database result và cleanup.

### 14.3. Không dùng dữ liệu hư cấu thiếu thực tế cho mọi bài kiểm thử

Một factory chỉ có 4 status và không có nulls không bắt lỗi timezone, Unicode, empty field hoặc malformed input. Nên có **named scenario builders** cho boundary/negative tests, không tăng ngẫu nhiên toàn dữ liệu đến khi may mắn gặp lỗi.

### 14.4. Java code là minh họa

Khi compile cần sử dụng đúng Java version/dependencies của dự án; **không chạy test/build ở STEP 4**. Sau này QA kỹ thuật chuyên biệt có thể kiểm tra compile, threading và business semantics.

## 15. Chặn seed chạy nhầm production bằng nhiều lớp

Một cấu hình Spring profile là tiện, nhưng **không được coi là ranh giới bảo mật duy nhất**. Ai đó có thể khởi động production app với profile demo hoặc copy config vào pipeline nhầm.

### 15.1. Cấu hình có thể dùng làm một lớp

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("synthetic-test")
public class SyntheticTestFixtureConfiguration {
    @Bean
    MinimalOrderFixtureFactory minimalOrderFixtureFactory() {
        return new MinimalOrderFixtureFactory();
    }
}
~~~

Ví dụ chỉ tạo **factory bean**, không tự insert database. Quy tắc quan trọng hơn: **production runtime không có dependency/permission cần để nạp demo seed**, và deployment pipeline không cho bật synthetic-test profile trong production.

### 15.2. Guardrail cần thiết

1. CI/CD **allowlist environments** được phép seed.
2. Chỉ dùng **ephemeral/test database credentials**, không có quyền vào production.
3. Kiểm tra **database target identity** dựa vào config/deployment metadata tin cậy; không tin tên DB chứa chữ dev.
4. Chặn network egress tới live SMS/email/payment/partner endpoints.
5. Đặt database IAM/role ít quyền, không dùng admin khi runtime seed.
6. Ghi **approved fixtureSetRef, version, rowBudget, scopeRef** vào audit.
7. Yêu cầu explicit opt-in để chạy seed lớn/destructive reset.
8. Test deployment negative: prod environment từ chối seed activation.
9. Tách test-only migrations khỏi production migration discovery path.
10. Ngăn fallback: nếu seed guard fail thì **dừng**, không chuyển sang production database hoặc nâng quyền.
11. Chặn use of production secrets bằng secret scope và environment-specific credentials.
12. Định kỳ kiểm tra local/staging DB có còn dữ liệu thực không, không dựa tên môi trường.

### 15.3. Không tự cấp quyền admin khi seed fail

Nếu INSERT bị từ chối do permission denied, kiểm tra expected DB role/schema và migration contract. **Không dùng superuser/production KMS key để test nhanh hơn**; hành động đó có thể biến test thành truy cập trái phạm vi.

### 15.4. Phân quyền riêng cho nạp data và sử dụng data

Một seed-loader service account có thể cần INSERT/DELETE trong isolated test DB, trong khi app reader chỉ cần SELECT qua views. Đừng dùng chung admin credential cho test runner, application, dashboard và partner.

## 16. Testcontainers, ephemeral databases và cleanup

**Ephemeral environments** giúp thu hẹp thời gian tồn tại và khả năng chia sẻ ngoài ý muốn. Testcontainers là một cách tạo database/container cô lập trong kiểm thử, nhưng phải xem cả **volumes, logs, images, CI caching và network**.

### 16.1. Kiến trúc kiểm thử đề xuất

~~~mermaid
flowchart TD
    A[Test suite + synthetic manifest] --> B[Isolated DB/container]
    B --> C[Apply schema migrations]
    C --> D[Load minimal test-only fixtures]
    D --> E[Run app + negative/positive tests]
    E --> F[Assertions + safe evidence]
    F --> G[Scoped cleanup / container teardown]
    G --> H[Verify no persistent volume or exports]
    I[CI environment allowlist] --> B
    J[No-live-outbound policy] --> E
~~~

### 16.2. Một test method vs một test suite

- Per-method DB rất cô lập nhưng tốn startup.
- Per-suite container cân bằng performance và isolation, cần reset fixtures.
- Per-job isolated DB giúp tránh test chạy song song lẫn nhau.
- Shared integration environment ít tốn tài nguyên nhưng có **persistent data, access drift và cleanup complexity**.

Chọn theo **risk, data categories, concurrency và chi phí**, không đơn giản theo tốc độ.

### 16.3. Rollback chưa xóa artifact bên ngoài

Một @Transactional test rollback có thể sạch database nhưng Kafka record đã phát, object PDF đã tải lên, email test đã được gửi và trace có metadata. **Mock/test-sink + per-target cleanup** là phần của fixture design.

### 16.4. Container logs và CI artifacts

Khi test fail, framework có thể upload **DB stdout/stderr, SQL logs, screenshots, network traces hoặc full request/response**. Chúng cũng là data copies. Với bộ fixture hoàn toàn giả vẫn nên tránh real secrets; khi dùng ngoại lệ nguồn thật càng phải hạn artifact access/retention.

### 16.5. Không lấy mọi database container làm production-equivalent

Một DB image khác version/extensions/config có thể làm test sai semantics (JSONB, collation, RLS, timezone). Chọn engine/version theo test goal và review; không tăng data size chỉ để bù cho khác biệt DB.

## 17. Tests nào cần dữ liệu ít, tests nào cần dữ liệu nhiều?

| Test type | Tập seed nên ưu tiên | Khi nào tăng volume? |
| --- | --- | --- |
| Unit/validation | 0–vài objects trong bộ nhớ | Hiếm khi cần |
| REST/controller auth | Vài actors, roles, resources | Khi test pagination/bulk |
| Repository FK | Vài rows và invalid reference | Khi test query plan |
| Multi-tenant isolation | 2–3 synthetic tenants | Tenant scaling/partitioning |
| Workflow/idempotency | 1–3 aggregates và ordered events | Burst/race/load |
| Retention/deletion | Active/expired/hold/corrected | Purge throughput test |
| Schema migration | Old/new fields và edge cases | Large-table migration benchmark |
| Performance/load | Synthetic many rows/events | Khi cần đo throughput/P95 |
| Analytics | Representative join + distribution scenarios | Khi kiểm tra realistic skew |
| AI evaluation | Fictitious prompt/docs/features | Khi task đòi datasets lớn và reviewed |
| Disaster recovery | Approved synthetic snapshots | Khi recovery time/size cần mô phỏng |

Các số lượng chỉ là **ví dụ định hướng**, không phải tiêu chuẩn. Seed size phụ thuộc query, constraints và coverage thực. Mỗi trường hợp tăng dữ liệu phải có **row/byte/time budget và owner**.

### 17.1. Performance tests không có nghĩa dùng production dumps

Có thể tạo 100.000–1.000.000 synthetic records theo patterns mô phỏng mà **không sao chép tên/phone/address**. Cần phân phối tương ứng mục tiêu: skew, peak, retries, payload sizes, query joins. Ghi rõ statistical assumptions là giả định hay lấy từ approved aggregates.

### 17.2. Data realism là một quyết định use-case

Một UI test chỉ cần trạng thái và label giả. Một model forecasting có thể cần correlations/time-series; nếu cần dùng dữ liệu thật để học phân phối, đó là **workflow riêng với privacy review**, không lấy làm lý do cho mọi CI test.

## 18. Seed cho security tests: Quyền và field classification

Một dữ liệu seed tốt cho security nên có đủ **actor, resource, purpose, policy, classification, lifecycle và expected decision**.

### 18.1. Tạo case riêng cho từng failure mode

~~~text
AUTHZ-001:
  actor=A, asset=A1, purpose=status_lookup
  expect=ALLOW_MINIMAL_PROJECTION

AUTHZ-002:
  actor=A, asset=B1, purpose=status_lookup
  expect=DENY_CROSS_TENANT

MASK-001:
  actor=support, asset=A1, field=recipientPhone
  expect=MASKED_OR_OMITTED_BY_POLICY

EXPORT-001:
  actor=report_view_only, action=BULK_EXPORT
  expect=DENY_WITHOUT_APPROVAL

RET-001:
  asset=expired_with_hold
  action=DELETE
  expect=BLOCKED_BY_HOLD

LOG-001:
  exception=synthetic_sensitive_marker
  expect=NO_RAW_MARKER_IN_TELEMETRY
~~~

### 18.2. Test classifier không cần PII thật

Khi muốn test scanner phát hiện pattern email, dùng **synthetic reserved examples** và safe markers; không đưa địa chỉ thật vào log/ticket. Khi detector false positive, test phải phân biệt **pattern-based match** với **cá nhân thật**.

### 18.3. Negative cases phải được cô lập

Một fixture cố ý vi phạm FK, duplicate order hoặc malformed schema nên có **fixtureKind=NEGATIVE_TEST** và expected failure. Không đổ nó vào demo analytics rồi vô tình báo cáo dữ liệu “thật” bị lỗi.

### 18.4. Security tests không thay kiểm toán production

Pass với synthetic tenant A/B chứng minh **đường test cụ thể** xử lý đúng; không chứng minh mọi production role, app route, data source và connector đều không thể bypass. Tiếp tục role/grant review và safe monitoring riêng.

## 19. Free-text seed, locale, Unicode và dữ liệu nhập liệu khó

Nhiều bug đến từ text/format hơn là khối lượng records. Một số fixtures synthetic:

- Chuỗi rỗng, whitespace hoặc NULL.
- Tên hư cấu có dấu tiếng Việt, dấu nháy, combining characters.
- Emoji, supplementary Unicode code points.
- Boundary length: vừa bằng max, dài hơn max.
- Leading/trailing spaces, nhiều dòng, tab, newline.
- JSON với escaped quotes hoặc unexpected keys.
- Text chứa SQL injection probe **không có thông tin thật**.
- HTML/script injection probes trong sandbox UI.
- Timestamps với timezone offsets và DST boundary.
- Định dạng tiền tệ/decimal theo locale.
- PDF tên file có Unicode và path separators.
- Ký tự không in được có chủ đích để test validator.

### 19.1. Dùng từ hư cấu, không sao chép lời khách thật

Một ticket support production có thể chứa health/finance/contact info trong câu văn không theo pattern. Để test search/summarization, dùng **kịch bản hư cấu đủ cấu trúc**, không copy nguyên câu real rồi thay một từ.

### 19.2. Mục đích test encoding khác test privacy

Một field có chữ tiếng Việt cần test UTF-8 và normalization. Nó không cần dùng **tên người thật** để đạt điều đó. Có thể dùng tên vật thể/synthetic labels, ví dụ “Đơn hàng số giả định”, “Khu vực thử nghiệm”.

### 19.3. Avoid live-looking contact values

Một số faker generators tạo số điện thoại hợp lệ về mặt cú pháp nhưng tình cờ thuộc người thật. **No-live-outbound** và use of reserved/test allocation quan trọng hơn chỉ regex phát hiện prefix.

## 20. Dữ liệu test dạng file: PDF, ảnh, OCR, audio và object storage

Các file có thể chứa dữ liệu ngoài DB columns:

| Loại | Nội dung synthetic đủ dùng | Rủi ro cần rà |
| --- | --- | --- |
| PDF giao hàng | Form giả, mã SYN, không chứa PII thật | Text layer, metadata, attachments, QR |
| Image upload | Hình giả, lỗi crop/blur/rotation | EXIF/GPS, thumbnail, face/number plates |
| OCR test | Văn bản giả và expected extracted fields | Hidden real text từ sample copy |
| Audio test | TTS hoặc dữ liệu giả có quyền | Giọng/tên người thật, transcription logs |
| CSV import | Vài rows synthetic với invalid cases | Signed URLs, spreadsheet metadata |
| ZIP archive | Một bộ files giả | Zip slip/path traversal, embedded secrets |
| RAG corpus | Tài liệu fictitious và chunk/answer labels | Embeddings/cache, provider retention |
| Support screenshot | Mock UI với safe names | Real account/customer data bị screenshot |
| Browser fixture | Safe URLs/routes/forms | Session cookies, auth tokens, query secrets |

### 20.1. Một PDF đã thay hình chưa chắc sạch

PDF có thể giữ **text layer, annotations, form fields, embedded files và metadata**. Một hình ảnh có thể giữ EXIF hoặc thumbnail. Kiểm tra bytes và derivatives, không chỉ preview.

### 20.2. ObjectRef là quyền khám phá thông tin

Một test seed chỉ cần biết PDF tồn tại có thể dùng **SYN-DOC-REF**, không cần đưa pre-signed URL. Nếu test signed URL flow, tạo **ephemeral test object và token sandbox**, không hardcode production bucket/key.

### 20.3. AI-generated fixtures vẫn cần review

Một LLM có thể tạo free text hoặc tài liệu demo, nhưng không tự bảo đảm không tái hiện chi tiết thật hoặc không gửi prompt sang provider. Ưu tiên **local templates và source-free generation** khi đủ, đặc biệt với test có thể thực hiện bằng rules.

## 21. Migrations: Kiểm thử trạng thái cũ mà không copy production

Schema migrations có thể cần dữ liệu tương tự bản ghi cũ để kiểm tra **nullability, renamed columns, indexes, backward compatibility và data conversions**.

### 21.1. Synthetic migration fixture

~~~text
Schema V1:
  order_ref, status_text, created_timestamp

Synthetic rows:
  - status="delivered", timestamp valid
  - status="cancelled", null optional reason
  - status="unknown", expected quarantine/mapping error
  - duplicate order_ref in different tenant scopes
  - long Unicode note in permitted test field

Migration V2:
  normalize status enum
  add tenant composite key
  add status_version
  separate sensitive notes
~~~

### 21.2. Các checks cần

- Old schema can be created from approved migration artifact.
- Fixtures cover expected old variations và boundary.
- New schema constraints/foreign keys enforce correctly.
- Data transformations đúng business rules, không làm mất dữ liệu cần.
- Unsupported/ambiguous legacy values không bị âm thầm chuyển thành raw default sai.
- Rollback/forward-only constraints được mô tả phù hợp.
- Migration execution identity chỉ có quyền cần thiết.
- Schema/data logs không dump raw record.
- SQL scripts được review trước khi chạy production.

### 21.3. Real-world corner cases không bắt buộc real rows

Một lỗi production do orderRef chứa dấu gạch nối có thể được tái hiện bằng **SYN-ORDER-WITH-HYPHEN**, không cần copy full production record. Chỉ đưa **bug shape, boundary và expected result** vào testcase.

## 22. Seed governance: Manifest, provenance và ownership

Một **seed manifest** làm rõ tại sao dataset tồn tại và khi nào phải dọn.

~~~json
{
  "fixtureSetRef": "SYN-DELIVERY-INTEGRATION-V4",
  "ownerRef": "DELIVERY-QA-OWNER",
  "purposeRef": "integration_authorization_and_lifecycle",
  "sourceDataUsed": false,
  "sourceRefs": [],
  "generatorRef": "MINIMAL-ORDER-FACTORY-V2",
  "schemaRef": "DELIVERY-TEST-SCHEMA-V3",
  "approvedEnvironments": ["CI-EPHEMERAL", "LOCAL-SANDBOX"],
  "tenantRefs": ["SYN-A", "SYN-B"],
  "rowBudget": 30,
  "byteBudgetRef": "SMALL-FIXTURE-BUDGET",
  "outboundIntegrationPolicyRef": "NO-LIVE-CONTACT",
  "expectedScenarios": [
    "ALLOWED_STATUS",
    "CROSS_TENANT_DENIED",
    "STALE_EVENT_IGNORED",
    "RETENTION_HOLD_BLOCKS_DELETE"
  ],
  "dataClassificationDecisionRef": "SYN-FIXTURE-CLASS-V2",
  "cleanupPolicyRef": "CI-EPHEMERAL-LIFECYCLE",
  "approvalRef": "SEED-APPROVAL-DEMO"
}
~~~

Manifest là **mẫu giả**, không chứng minh nguồn đã sạch nếu generator thực sự đọc production. Cần kiểm tra lineage thông qua code/DB connections/deployment logs có giới hạn.

### 22.1. Provenance của từng asset

- Seed specification/factory code.
- Input aggregates/statistical profiles nếu có.
- Source/owner approval khi dùng dữ liệu thật.
- Generator version, seed, schema/contract version.
- Môi trường, testRunRef, createdAt, expiresAt.
- Classification/purpose/recipient và quyền.
- Generated files, DB snapshots, message events, search indexes.
- Disposal/verification evidence cho mỗi bản sao cần theo dõi.

### 22.2. Test dataset không mặc định Public

Một file synthetic có thể chứa **internal schema, business logic, security test cases hoặc fake credentials có thể bị dùng nhầm**, nên classification phải dựa nội dung/rủi ro và use case. Nếu seeded data được model học từ production, cần risk evaluation riêng trước khi share.

### 22.3. Retention theo mục đích

CI ephemeral data có lifecycle khác golden regression corpus hay performance baseline. Không bịa một số ngày áp chung; ghi **policyRef, owner, review due và copy scope**, bảo đảm test data hết nhu cầu được dọn hợp lệ.

## 23. Production-derived seed: Ngoại lệ cần kiểm soát

Đôi khi một lỗi khó tái hiện bằng synthetic data: phân phối hiếm, encoding không đoán được, giao dịch lịch sử phức tạp. Khi cần production-derived subset, đó là **một hoạt động xử lý và chia sẻ dữ liệu cần xét riêng**, không mặc định “QA được dùng DB”.

### 23.1. Quy trình ngoại lệ

1. Mô tả bug/test goal và chứng minh synthetic alternatives chưa đủ.
2. Xác định source owner, data categories, purpose và bản ghi/cột cần thiết.
3. Kiểm tra điều kiện xử lý, hợp đồng, quyền, retention/hold.
4. Giảm **fields, rows, time range, precision** trước khi export.
5. Ưu tiên thực hiện transformation **trong approved restricted environment**.
6. Dùng pseudonymization/masking/tokenization/synthetic transformation phù hợp, không tự gọi anonymous.
7. Quét free text, files/metadata và unique/rare combinations.
8. Kiểm tra khả năng reidentification, membership/attribute inference khi phù hợp.
9. Chỉ chuyển vào environment/network/recipient đã được duyệt; không commit Git.
10. Ghi lineage, classification, expiry và per-target disposal.
11. Ngăn outbound contacts/production credentials trong test.
12. Khi test hoàn thành, dọn copies và ghi kết quả với phần UNKNOWN rõ ràng.

### 23.2. Chỉ masking trực tiếp identifiers thường không đủ

Giữ nguyên **exact timestamps, payment amounts, geolocation, detailed notes, order sequences, document OCR** có thể làm lộ cá nhân dù phone/name đã thay. Một pseudonymous identifier cũng có thể nối về source nếu mapping hoặc auxiliary data tồn tại.

### 23.3. Sampling không tự là privacy

Chọn 1% production rows vẫn chứa real records; nếu chọn một nhóm hiếm, rủi ro linkage có thể cao. Đồng thời, random seed cố định không ngăn memorization. Dùng threat model và evidence thích hợp.

### 23.4. Không kéo dài ngoại lệ vô hạn

Một exception cho lỗi có mã BUG-123 không tự cho phép team dùng data cho AI training, vendor demo hoặc mọi future sprint. Khi purpose, recipient hoặc thời hạn đổi, **re-review**.

## 24. Synthetic data vs privacy guarantees: Không gọi giả là vô hại

Dữ liệu rule-based hoàn toàn từ values hư cấu thường giảm mạnh phụ thuộc production. Dữ liệu synthetic sinh bởi mô hình học từ nguồn thật có thể **memorize hoặc mô phỏng records gần như nguyên bản**.

### 24.1. Những điều phải kiểm tra nếu generator học từ real source

- Exact/near duplicates giữa output và training source.
- Unique combinations/rare scenarios.
- Model memorization qua nhiều samples/queries.
- Membership inference/attribute inference theo threat model.
- Free text có copy tên, địa chỉ, private documents.
- Generator weights/checkpoints, training logs, prompts và provider copies.
- Fairness/utility và subgroup behavior theo mục đích.
- Retention/deletion of training source và model lifecycle.

### 24.2. Differential privacy không đồng nghĩa “noise tùy ý”

Nếu một công cụ tuyên bố DP, cần kiểm chứng **privacy unit, adjacency, epsilon/delta, mechanism, clipping/contribution bounds, composition/accounting và toàn pipeline** theo phiên bản. DP có trade-off utility; không nên đưa vào một bài test đơn giản chỉ để tuyên bố test fixture “đã ẩn danh”.

### 24.3. Đánh giá theo recipient

Một dataset có thể đủ rủi ro thấp cho **restricted CI** nhưng không đạt cho **public demo/vendor export**. “Generated synthetic” là mô tả nguồn; **approved release** là quyết định theo purpose/recipient/contract, cần evidence và quyền riêng.

## 25. Seed lifecycle: Tạo, sử dụng, dọn dẹp và kiểm chứng

Một fixture có vòng đời riêng, dù nội dung hoàn toàn hư cấu. Khi dữ liệu được nạp, test có thể tạo **DB rows, index entries, materialized views, logs, traces, event topics, object storage files, CI artifacts và backups**.

~~~mermaid
flowchart TD
    A[Approved test purpose and scenario] --> B[Minimal seed specification]
    B --> C[Isolated environment preflight]
    C --> D[Generate/load synthetic fixtures]
    D --> E[Validate constraints and authorization]
    E --> F[Execute tests]
    F --> G[Collect safe evidence]
    G --> H[Cleanup affected targets]
    H --> I[Verify cleanup and close]
    C --> J{Preflight denied?}
    J -->|Yes| K[Do not write seed; report blocker]
    F --> L[Retry / DLQ / external artifacts]
    L --> H
~~~

### 25.1. Tách các trạng thái lifecycle

| Trạng thái | Nghĩa | Không được suy |
| --- | --- | --- |
| SPECIFIED | Có use case, seed contract | Data đã tạo hoặc đã an toàn |
| APPROVED | Owner/policy cho phép theo scope | Database đúng đích |
| PREFLIGHT_VERIFIED | Đã xác minh môi trường và quyền | Seed đã ghi thành công |
| GENERATED | File/objects đã sinh | Schema/domain đúng |
| LOADED | Dữ liệu đã được insert | Đã đủ coverage |
| TESTED | Tests đã chạy | Tất cả side copies đã xóa |
| CLEANUP_REQUESTED | Đã yêu cầu xóa | Mọi target xóa xong |
| CLEANUP_APPLIED | Một target báo xử lý | Backup/CI artifact tự sạch |
| VERIFIED_DISPOSED | Target được kiểm tra trong scope | Không có unknown copy ngoài inventory |
| PARTIAL/UNKNOWN | Thiếu kết quả hoặc bằng chứng | Có thể tuyên bố toàn bộ đã sạch |

### 25.2. Cleanup phải tính tới side effects

Một test gửi event từ DB trigger vào broker có thể xóa table row nhưng **event vẫn nằm trong topic/DLQ**. Nếu test gửi một file lên object store, cần xóa **file/object version, derivatives/cache và test bucket** theo policy. Nếu hệ thống ghi logs, đừng dùng raw payload mà phải purge/quản trị theo telemetry retention.

### 25.3. Tái sử dụng môi trường có giá của nó

Một staging DB sống nhiều tháng với hàng trăm seed runs có thể biến thành nguồn **orphan data và test credentials**. Nên đặt **timebox/owner, namespace, cleanup trigger, periodic inventory và rights review**; không cần một retention window cố định cho mọi loại test.

### 25.4. Backup và restore

Snapshot của môi trường test có thể chứa **production-derived exception sample, token hoặc dữ liệu bị revoke**. Restore phải kiểm tra **current classification, access decisions, deletion/hold ledger và network endpoints** trước khi serving hoặc export. Một snapshot tên synthetic không chứng minh không có dữ liệu thật.

## 26. Phân biệt xóa seed với xóa business data

Trong môi trường dev/testing, các hành động sau có thể bị nhầm:

- **Reset test namespace:** xóa fixtures thuộc test run, tái tạo baseline synthetic.
- **Rollback DB transaction:** đảo các writes thuộc transaction, không động tới provider side effects.
- **Delete generated object:** xóa một file tại storage target.
- **Expire CI artifact:** giải phóng log/report/snapshot theo lifecycle.
- **Revoke recipient access:** ngăn read tiếp, không xóa bản tải trước.
- **Purge test dataset:** xử lý database và downstream copies đã biết.
- **Delete production record under policy:** workflow dữ liệu thật có owner, hold và nghĩa vụ riêng.
- **Crypto-erasure:** hủy khả năng decrypt theo key graph, không mặc nhiên xóa plaintext/copies.
- **DB reinitialize:** thao tác rộng có thể phá dữ liệu khác nếu target sai.

### 26.1. Không trộn lệnh destructive vào test setup chung

Một script test bắt đầu bằng **DROP SCHEMA public CASCADE** hoặc xóa mọi users có rủi ro nếu chạy nhầm môi trường. Tốt hơn một **ephemeral database do test tạo** hoặc deletion scoped bằng **testRunRef/namespace**, có preflight xác minh database identity, owner và expected row count.

### 26.2. Preservation hold

Nếu ngoại lệ production-derived có lawful preservation hold, không xóa mù dữ liệu đang phải giữ; nhưng hold không tự trao quyền dùng dữ liệu đó trong mọi test mới. Tách **evidence vault** khỏi database seed dùng chung, kiểm soát purpose và expiry.

### 26.3. Không dùng xóa dữ liệu như cách bỏ qua test failure

Khi test fail vì constraint FK hoặc role không đủ quyền, sửa **seed contract, fixture graph hoặc application logic**; không xóa hàng lỗi ngẫu nhiên rồi coi scenario pass. Cần giữ kết quả failure có metadata an toàn cho người điều tra.

## 27. CI/CD, secret management và ngăn side effects thật

CI thường chạy nhiều service, databases, brokers và providers. Seed data minimization phải bao gồm **giảm khả năng fixture tương tác môi trường thật**, không chỉ giảm row count.

### 27.1. Control plane cho test

| Control | Mục tiêu |
| --- | --- |
| Test-only DB user | Không có đường truy cập production tables |
| Secret scope theo environment | Không dùng API keys production trong CI fixture |
| Network egress deny-by-default | Không gọi live payment/email/SMS/vendor |
| Test mail sink | Chặn gửi mail ra thế giới thật |
| SMS/payment mock/sandbox | Không gọi người nhận hoặc xử lý giao dịch thật |
| Synthetic object bucket | Không viết production evidence |
| Broker namespaces riêng | Không publish vào production topic |
| Cloud project/account tách | Hạn blast radius khi script lỗi |
| CI resource quotas | Ngăn seed quá lớn hoặc quá nhiều files |
| Artifact retention | Không giữ raw test DB dump lâu ngoài purpose |
| Least-privilege service accounts | Không cần database owner cho reporting test |
| Env preflight assertions | Từ chối nếu target ngoài allowlist |
| Deployment policy | Production không bật seed-loader capability |
| Approval cho destructive/bulk tests | Hạn reset và load rộng |
| Audit metadata-only | Biết ai/fixture version/testRun, không raw PII |

### 27.2. Một ví dụ rule CI

~~~text
IF target_environment NOT IN allowed_test_environments:
  DENY seed execution

IF db_identity_has_production_access:
  DENY seed execution

IF fixture.sourceDataUsed == true AND approval_missing:
  QUARANTINE and require review

IF requested_row_count > approved_budget:
  DENY or require performance-suite approval

IF outbound_mail_sms_payment != sandbox_or_mock:
  DENY test workload activation

AFTER test:
  verify targeted DB/files/messages/artifacts cleanup
  record per-target outcomes
~~~

Đây là **logic chính sách giả**, không phải một CI pipeline hoàn chỉnh. Enforcement thực cần **IAM/network policies, signed deployment identity, database permissions và tests**; một env var named TEST=true không đủ.

### 27.3. Không lưu secrets trong seed SQL

Một file SQL có **INSERT INTO users(password='admin123')** có thể bị copy vào Git, docs và log. Nếu cần test password authentication, tạo credentials test đúng sandbox bằng **test secret fixture** có đời ngắn/không thể dùng ngoài environment, không hardcode production-like credentials.

### 27.4. Test pipeline cần giới hạn output

Khi build fail, không tự upload entire database dump hoặc request/response raw vào artifacts mặc định. Dùng **result codes, fixtureRef, safe SQL fingerprint, traceRef, assertion summary** và restricted diagnostics khi cần.

## 28. Event, messaging và seed minimization

Một seed DB thường kích hoạt ứng dụng phát event qua **outbox, CDC, Kafka, RabbitMQ, SNS/SQS, webhooks** hoặc search indexing. Một record nhỏ có thể tạo nhiều downstream copies.

### 28.1. Dữ liệu trong event cũng phải tối thiểu

~~~json
{
  "eventType": "SyntheticOrderStatusChanged",
  "eventRef": "SYN-EVT-041",
  "orderRef": "SYN-A-ORDER-001",
  "status": "DELIVERED",
  "statusVersion": 3,
  "syntheticTestRunRef": "SYN-RUN-A"
}
~~~

Không nhét full CustomerEntity, address, phone, raw PDF hoặc bearer URL vào event. Với test event payload, kiểm tra **actual bytes của body, key và headers**, không chỉ DTO class. syntheticTestRunRef là metadata nội bộ; không nên tự phát ra external partner.

### 28.2. Broker isolation

- Test topic/namespace riêng, không consumer production.
- Per-workload producer/consumer identities.
- TTL/retention rõ cho topics, retries, DLQ.
- Không dùng PII/contact làm partition key hoặc baggage.
- Không tự cho event giả là không có rủi ro, vì có thể chứa **test tokens** hoặc internal schema.
- Replay kiểm tra **current source scope, deletion/revocation, idempotency và side effects**.
- Cleanup cả outbox/inbox/DLQ/caches khi phù hợp.

### 28.3. Test retry và idempotency bằng fixtures nhỏ

Để test at-least-once delivery, thường đủ **một eventId cố định phát hai lần, một stale version và một consumer state**. Không cần hàng triệu production events. Performance benchmark riêng mới tăng volume và cân nhắc statistical skew.

### 28.4. Tránh test replay gửi notification thật

Nếu test đang dựng lại projection, worker không được gửi SMS/email mới. Cần **replay mode có kiểm soát side effects**, fake provider và recipient permissions phù hợp.

## 29. Logging, telemetry và DLP trong môi trường test

Đừng xem logs test là kênh an toàn hơn production. Logs có thể được gửi tới **SaaS observability**, artifact server hoặc chat ticket với quyền rộng.

### 29.1. Những gì thường vô tình lộ

- Raw SQL bind parameters và query results.
- Full request/response bodies khi test API.
- Exceptions chứa user-supplied text.
- Complete JSON fixture hoặc ORM entity graph.
- Authentication tokens/cookies của test account.
- Signed URLs tới test bucket, có thể là bearer capability.
- File paths chứa tenant/customer ID thật.
- Screenshots/video của test UI đang dùng production snapshot.
- Network traces/cURL commands có credentials.
- DLP matched excerpts chứa nguyên nội dung.
- AI prompts/completions từ document test.
- OpenTelemetry baggage/MDC với contactRef hoặc email.

### 29.2. Audit metadata-only

~~~json
{
  "testRunRef": "SYN-RUN-041",
  "fixtureSetRef": "SYN-DELIVERY-INTEGRATION-V4",
  "environmentRef": "CI-EPHEMERAL",
  "scenarioRef": "AUTHZ-CROSS-TENANT-DENY",
  "operation": "SEED_LOADED",
  "rowCount": 6,
  "resultCode": "SUCCESS",
  "policyVersion": "SEED-MIN-V5"
}
~~~

Đây là JSON minh họa. Không có phone, email, address, secret hay full production asset path. **TestRunRef và fixtureSetRef có thể mang internal metadata** nên audit vẫn cần quyền/retention.

### 29.3. DLP không thay việc chọn dữ liệu nguồn

Một scanner có thể bỏ sót free-text PII hoặc đọc không được binary PDF. Tránh copy production ngay từ đầu, dùng schema/fixture contract rồi **scanner như lớp bổ sung**. Khi scanner đọc dữ liệu thật, bản thân scanner/provider là processor có scope/retention cần review.

### 29.4. Không tự tăng verbosity sau failure

Nếu test fail vì JSON parse, in entire raw payload để debug có thể phá data minimization. Ưu tiên **schema version, field path, error code, correlation ID** và safe restricted evidence khi thực sự cần.

## 30. Policy-as-code cho Seed data minimization

Pseudo YAML dưới đây thể hiện policy logic. **Không phải cấu hình sẵn có để triển khai nguyên văn**:

~~~yaml
policy_id: seed_data_minimization
version: 5
moduleRef: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unknown_data_provenance: reject_or_review
  production_clone_for_local_dev: deny
  missing_purpose_or_owner: deny
  unapproved_nonprod_recipient: deny
  seed_loader_active_in_production: deny
  live_email_sms_payment_in_test: deny
  full_entity_logging: forbidden
  unbounded_seed_generation: deny
  missing_cleanup_plan: review

generation:
  prefer:
    - rule_based_source_free_fixtures
    - constraint_based_scenarios
    - reviewed_aggregates_only_when_needed
  require:
    - fixture_set_and_schema_version
    - owner_and_approved_purpose
    - per_suite_row_and_byte_budget
    - synthetic_identity_namespace
    - no_live_contact_destinations
    - no_production_credentials
    - explicit_valid_and_negative_scenarios
    - expected_cleanup_targets
    - repeatable_time_and_version_control

production_derived_exception:
  default: deny
  require:
    - data_owner_approval
    - demonstrated_necessity
    - field_row_time_source_minimization
    - approved_transformation_and_privacy_review
    - isolated_compute_and_egress
    - classification_and_retention
    - copy_inventory_and_disposal
  automatic_public_relabel: forbidden

environment_controls:
  permitted:
    - local_sandbox
    - ci_ephemeral
    - approved_performance_sandbox
  trusted_db_identity_check: required
  test_credentials_without_production_scope: required
  broker_object_storage_namespaces_isolated: true
  outbound_integrations_sandbox_only: true
  destructive_cleanup_requires_target_validation: true

verification:
  - no_unapproved_source_reads
  - only_intended_fields_and_rows
  - fk_and_business_constraints
  - tenant_and_role_negative_tests
  - no_real_contacts_secrets_or_signed_urls
  - idempotency_and_parallel_isolation
  - actual_event_log_file_output_review
  - cleanup_per_target_evidence
  - schema_or_purpose_change_review
~~~

### 30.1. Enforcement points

| Chính sách | Điểm thực thi |
| --- | --- |
| No production read | Database IAM/network policy/deploy |
| Environment allowlist | CI/CD and runtime seed loader guard |
| Field/row budget | Fixture factory và schema validators |
| Idempotency | DB PK/unique constraints + test assertions |
| No live contact | Mail/SMS/payment mock and egress policy |
| Test-only credentials | Secret scope and workload identity |
| No raw logs | Logger/APM configuration + tests |
| Synthetic source provenance | Code/source inventory + review |
| Outbound event minimization | Publisher serializer/header tests |
| Cleanup and TTL | Test teardown, DB/object/broker lifecycle |
| Owner/recipient purpose | Catalog/PDP and CI approval gates |
| External AI/provider usage | Egress recipient review and retention |

### 30.2. Một YAML đúng chưa chứng minh environment an toàn

Phải kiểm tra **thực tế target DB, network access, secret identity, emitted messages và cleanup results**. Test code có thể bỏ qua policy nếu dùng admin credentials hoặc một setup script ngoài pipeline.

## 31. SQL cleanup scoped cho fixture đã tạo

Với **ba bảng test_*** minh họa ở mục 12, một cleanup có thể xóa **đúng hai tenants synthetic** trong một database chỉ dùng cho test.

~~~sql
-- DEMO ONLY: Must verify sandbox DB target, approved test namespace,
-- expected row counts and no real records before executing.
BEGIN;

DELETE FROM test_shipments
WHERE tenant_ref IN ('SYN-A', 'SYN-B');

DELETE FROM test_orders
WHERE tenant_ref IN ('SYN-A', 'SYN-B');

DELETE FROM test_tenants
WHERE tenant_ref IN ('SYN-A', 'SYN-B');

COMMIT;
~~~

### 31.1. Đừng dùng câu DELETE như phương án production

Đây chỉ là minh họa thứ tự xóa child trước parent cho FK. Trong một DB shared, cùng tenantRef hoặc test namespace có thể bị tái sử dụng; cần **testRunRef/owner binding, checked target identity, expected row counts, transaction isolation và audit**. Ưu tiên ephemeral DB/tear-down thay vì script xóa thủ công.

### 31.2. Dọn cả artifacts không ở trong database

Sau DB cleanup, kiểm tra:

- Synthetic document files và object versions.
- Test broker topics/events/retry/DLQ/inbox/outbox khi phù hợp.
- Search indices và generated embeddings/chunks.
- Mails gửi vào test sink, SMS mock logs.
- CI screenshots, reports, snapshots, local volumes.
- Debug JSON/CSV exports và test archives.
- Config/IAM grants và temporary service tokens.
- Cached projections hoặc materialized views.
- Backups/restore points theo lifecycle.

### 31.3. Verification theo target, không theo một return code

Một câu DELETE trả affectedRowCount = 6 chỉ chứng minh các hàng tương ứng đã bị tác động ở DB transaction scope. **Không tự chứng minh object store, backup, SaaS provider hoặc CI artifact đã xóa**. Ghi per-target state theo evidence.

## 32. JUnit 5: Kiểm thử factory seed nhỏ, đúng và tái lập

Ví dụ sau giả định lớp **MinimalOrderFixtureFactory** ở mục 14 tồn tại trong test classpath, dùng Java 17 và JUnit Jupiter. Mục đích là xác minh **không tạo vượt budget, output deterministic và giữ namespace**. Không kết nối DB hoặc external provider.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashSet;
import org.junit.jupiter.api.Test;

class MinimalOrderFixtureFactoryTest {
    private final Clock fixedClock = Clock.fixed(
        Instant.parse("2026-01-01T00:00:00Z"),
        ZoneOffset.UTC);

    @Test
    void sameInputsProduceSameFixture() {
        var factory = new MinimalOrderFixtureFactory();
        var first = factory.generate(
            "SYN-A", 4, 20261130L, fixedClock);
        var second = factory.generate(
            "SYN-A", 4, 20261130L, fixedClock);

        assertEquals(first, second);
        assertEquals(4, first.size());
        assertTrue(first.stream().allMatch(
            row -> row.tenantRef().equals("SYN-A")));
    }

    @Test
    void keysAreUniqueWithinFixture() {
        var factory = new MinimalOrderFixtureFactory();
        var rows = factory.generate(
            "SYN-A", 20, 42L, fixedClock);

        var refs = new HashSet<String>();
        for (var row : rows) {
            assertTrue(refs.add(row.orderRef()));
            assertTrue(row.orderRef().startsWith("SYN-A-"));
        }
    }

    @Test
    void rejectsInvalidNamespaceAndOversizedSeed() {
        var factory = new MinimalOrderFixtureFactory();

        assertThrows(IllegalArgumentException.class,
            () -> factory.generate(
                "PRODUCTION-TENANT", 3, 1L, fixedClock));

        assertThrows(IllegalArgumentException.class,
            () -> factory.generate(
                "SYN-A", 100_000, 1L, fixedClock));
    }
}
~~~

### 32.1. Những gì unit test chưa chứng minh

- Database connection target có thật là sandbox không?
- Foreign keys và tenant authorization có đúng trong SQL/API không?
- Events/headers/logs có chứa dữ liệu ngoài DTO không?
- Runtime có mở outbound network hay production secrets không?
- Framework và test isolation có dọn persistent volumes không?
- Mọi CI artifacts, backups và provider caches đã bị xử lý chưa?

Các kiểm tra đó cần **integration tests, deployment guards và per-target evidence** riêng, không suy từ một test factory PASS.

### 32.2. Factory phải giữ expected scenario, không random hóa mọi assertions

Một test mong status DELIVERED không nên phụ thuộc kết quả random chọn enum. Có thể tạo **builder cho scenario cố định** và dùng random generator chỉ cho workload/synthetic variation. Nếu test flaky, đừng tăng sleep hoặc rerun vô hạn để che lỗi.

### 32.3. Test data contracts trong CI

Khi factory đổi, có thể snapshot **safe schema/expected fixture descriptors** và kiểm tra diff. Không tạo golden snapshot chứa production PII hoặc raw secrets. Nếu data schema thêm cột nhạy cảm, không tự nạp field mới chỉ vì ORM constructor đổi.

## 33. Chất lượng seed và bằng chứng minimization

Một seed tối thiểu phải **có ích, đúng constraints, không lộ dữ liệu thật và được dọn sau use case**. Bốn thuộc tính này nên được kiểm tra độc lập.

### 33.1. Quality gates theo tầng

| Gate | Mục tiêu | Ví dụ kiểm chứng |
| --- | --- | --- |
| Provenance | Không đọc nguồn ngoài scope | No production DB access, approved sourceRefs |
| Necessity | Mỗi field/row có lý do | Assertion-to-fixture mapping |
| Volume | Không vượt approved budget | Max rows/bytes/files/time window |
| Synthetic identities | Không trùng live contacts | Placeholder format + no-live gateway |
| Schema | Field/type/enum hợp lệ | JSON/SQL validators |
| FK/constraints | Graph nhất quán | DB constraints và join probes |
| Security | Có tenant/role negative tests | Cross-tenant deny, bulk deny |
| Determinism | Reproducible theo input | Fixed Clock/seed assertions |
| Idempotency | Re-run không nhân đôi sai | PK/unique and state checks |
| Isolation | Không ảnh hưởng test khác | Per-job DB/namespace |
| Side effects | Không gửi ra ngoài sandbox | Mock provider/network tests |
| Privacy | Không raw secret/PII/near-copy | DLP, provenance, review |
| Logs/telemetry | Không dump raw source | Safe event/log capture |
| Lifecycle | Cleanup đầy đủ trong scope | Per-target verification |
| Retention | Không giữ vô thời hạn | Owner, policy, expiry |
| Governance | Approval/contract current | Versioned manifest and review |

### 33.2. Minimization score không chỉ là số dòng

Một report có thể tổng hợp:

~~~json
{
  "reviewRef": "SEED-MIN-REVIEW-DEMO-041",
  "fixtureSetRef": "SYN-DELIVERY-INTEGRATION-V4",
  "sourceDataUsed": false,
  "sourceLineageState": "VERIFIED",
  "requestedRows": 30,
  "actualRows": 24,
  "fieldContractState": "VERIFIED",
  "referentialIntegrityState": "VERIFIED",
  "crossTenantNegativeTests": "PASS",
  "noLiveOutboundState": "VERIFIED",
  "artifactCleanupState": "PENDING",
  "overallState": "PARTIAL"
}
~~~

Con số và refs hoàn toàn hư cấu. Không đánh dấu **overall VERIFIED** khi cleanup/CI artifact còn pending, cho dù số rows nhỏ hơn budget và tests đều pass.

### 33.3. Privacy evaluation không được lấy shortcut

Với rule-based source-free fixtures, việc xác minh không đọc production và không dùng live contact thường là trọng tâm. Với production-derived hoặc model-trained data, cần đánh giá **linkability, rare combinations, exact/near duplicates, source authorization và provider copies** sâu hơn. Không đòi cùng một bộ attack tests tốn kém cho mọi fixture không dùng nguồn thật, nhưng cũng không bỏ qua data thật vì file tên synthetic.

### 33.4. Utility evaluation theo use case

- Security: có thật sự bắt cross-tenant, masking, export bypass?
- Migration: có old-schema edge values?
- UI: có Unicode/empty/long texts?
- Performance: có distribution/latency phù hợp mô hình đã ghi?
- Analytics: joins và grouping có logic?
- AI: đánh giá model trên synthetic chỉ là một phần, không khẳng định hiệu quả ngoài thực tế?
- Retention: có active/expired/held/corrected cases?

**Pass privacy không chứng minh utility**, và pass utility không chứng minh privacy.

## 34. Bộ kiểm thử end-to-end Seed data minimization

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Unit test một parser | Không cần full DB |
| Contract test status | Chỉ tạo fields cần cho status |
| AuthZ test có một tenant | Reviewer yêu cầu thêm cross-tenant case |
| A/B cùng local orderRef | API/SQL chỉ trả đúng tenant |
| Actor A đọc order B | DENY |
| Role đã revoke đọc lại resource | DENY |
| Bulk export từ view-only role | DENY nếu không được phê duyệt |
| Production clone được đề xuất cho local | DENY/review synthetic alternative |
| SourceDataUsed=false nhưng generator query production | Finding và stop job |
| Fixture không có owner/purpose | REJECT |
| File YAML ghi Synthetic/Public nhưng chứa raw phone | Quarantine/review |
| Factory sinh số điện thoại có thể liên hệ | No-live-contact guard và scanner |
| Email fixture trỏ domain ngoài sandbox | Chặn outbound/test sink |
| Seed có production API key | Secret scan fail |
| Default admin credential trong test SQL | Policy fail |
| Seed profile bị bật trong production deploy | Deployment guard DENY |
| Test DB URL trỏ production host | Trusted DB identity preflight DENY |
| Test dùng DBA credential | Least-privilege policy DENY |
| Fixture row budget vượt giới hạn | Reject hoặc approved performance exception |
| Random generator lặp seed | Deterministic output trong scope |
| Clock không cố định gây flaky test | Use injected Clock/scenario time |
| Parallel jobs dùng cùng namespace | Detect collision/isolate |
| Seed chạy lại với same PK | Đúng idempotency semantics |
| ON CONFLICT DO NOTHING che sai giá trị | Post-insert assertion fail |
| Cross-tenant FK shipment→order | DB constraint/test DENY |
| Negative fixture có invalid FK | Test mong expected rejection |
| Status DELIVERED trước ASSIGNED | Workflow validation test fail |
| JSON payload có field cấm | Serializer/schema test fail |
| ORM auto-load CustomerEntity | Overfetch/field contract test fail |
| Event emitted từ test chứa raw contact | Broker payload scan fail |
| Traces/logs in entire entity | Telemetry guardrail fail |
| Message key chứa email giả dạng thật | Review key/header minimization fail |
| Test Kafka retry tạo duplicate SMS | No-live-side-effect + idempotency pass |
| DLQ lưu raw exception lâu | Lifecycle/security finding |
| Browser screenshot có tài khoản thật | Block artifact/purge under policy |
| PDF đã che ảnh nhưng còn text layer | File bytes/metadata test fail |
| OCR sample chứa raw identity document | Quarantine |
| ZIP fixture chứa traversal path | Safe extractor validation fail |
| Free text chứa unicode/long length | Validation test theo expected outcome |
| Test fixture accidental SQL injection string | Parameter binding prevents execution |
| Data migration test cần old schema | Synthetic edge cases, no production dump |
| CI uses real customer snapshots | Exception approval/blocked by default |
| Source-derived sample còn rare timestamp/linkage | Privacy review fail/transform |
| Model generator có near-duplicate source | Membership/linkage review trước release |
| Test cleanup rollback only | External copies still tracked |
| Test object file vẫn trong bucket | Cleanup PARTIAL |
| CI artifact upload raw DB dump | Artifact policy fail |
| Local test DB tồn tại vô chủ | Inventory/expiry review |
| Hold trên một nguồn ngoại lệ | Không xóa mù; giữ restricted |
| Restore staging snapshot cũ | Reapply current access/deletion policy |
| Materialized index còn dữ liệu | Per-target disposal |
| Test account còn quyền cloud sau teardown | IAM cleanup fail |
| Email/SMS mock bị cấu hình live endpoint | Egress test DENY |
| Test version thêm sensitive field | Manifest/schema review required |
| QA fixture được share cho public demo | Recipient-specific approval required |
| Perf dataset nhiều rows nhưng quá đơn giản | Workload utility test fail |
| AI test prompt đưa real document sang vendor | Block external egress without approval |
| Security audit dùng sampled traces | Không coi audit completeness VERIFIED |
| External provider chỉ ACK deletion | PENDING_EXTERNAL_VERIFICATION |
| Test report đã pass nhưng cleanup chưa verify | Overall PARTIAL |
| Reader không có permission raw DB | Direct SELECT deny |
| Seed cleanup nhằm xóa hàng của test khác | Ownership check DENY |
| Production-like data trong test credentials | Verify secret scope/environment |
| New module test khi source classification đổi | Trigger review/fixtures update |

### 34.1. Given–When–Then

~~~text
Given:
  - CI suite cần kiểm thử endpoint trạng thái đơn
  - có hai synthetic tenants với orderRef=001
When:
  - test phát request dưới actor tenant A
Then:
  - API chỉ trả order của A và fields status cần thiết
  - truy vấn B bị deny
  - không cần phone/address/customer notes thật

Given:
  - developer chạy seed script hai lần
  - database chỉ có dữ liệu synthetic thuộc suite
When:
  - lần thứ hai hoàn tất
Then:
  - không tạo duplicate không mong đợi
  - expected values/constraints vẫn đúng
  - không có email/SMS/payment side effects

Given:
  - một CI worker trỏ nhầm production DB
  - profile synthetic-test được bật
When:
  - seed-loader chuẩn bị ghi
Then:
  - DB identity/environment preflight DENY
  - không truy cập/ghi production
  - ghi safe metadata finding, không dump DB URL chứa secret

Given:
  - một lỗi migration cần dữ liệu lịch sử hiếm
  - production sample không có authorization
When:
  - fixture designer chọn test data
Then:
  - tạo synthetic edge case từ bug shape
  - không copy production record vào repository
  - nếu synthetic không đủ thì mở exception review riêng

Given:
  - test đã rollback database transaction
  - event và file vẫn tồn tại downstream
When:
  - cleanup workflow chạy
Then:
  - broker/object/index/artifact targets được đối soát
  - overall không VERIFIED khi còn PENDING
~~~

### 34.2. Phân biệt kiểm thử privacy với source scan

Để chứng minh fixture không phát raw PII, cần **no-source/lineage evidence, emitted bytes/logs checks, test outbound guards và đúng data categories**. Một regex zero matches trên tên field không đủ cho free text hoặc PDF có metadata ẩn.

## 35. Case study: Seed tối thiểu cho nền tảng giao vận Spring Boot

### 35.1. Bối cảnh

Một hệ thống có các dịch vụ:

~~~text
API Gateway
  -> Identity / Access Service
  -> Order Service
  -> Shipment Service
  -> Notification Service
  -> Document / OCR Service
  -> Reporting / Analytics
  -> Event Broker and Outbox
  -> Object Storage and Search Index

Environments:
  local developer
  CI ephemeral integration
  shared staging
  performance sandbox
  production (NOT for test seed)
~~~

Data model chứa **customerRef, recipientName/phone, deliveryAddress, notes, shipment status, evidence PDF, events và access grants**. Nhiều team cần seed:

- QA: kiểm tra status lookup và tenant isolation.
- Developer: chạy local web UI với vài đơn.
- Database engineer: kiểm tra FK, schema migration.
- Performance engineer: benchmark throughput trên số lượng lớn đơn giả.
- Security team: test role downgrade, masking, bulk export và deletion.
- Support: demo case giải quyết tranh chấp với PDF hư cấu.
- AI team: test OCR/document pipeline bằng tài liệu giả.

### 35.2. Tình trạng không tối thiểu ban đầu

Một script seed đọc production dump 150.000 orders, thay tên bằng “Test User” nhưng giữ **ngày giờ, zone, delivery notes, payment references, evidence object links**. Nó upload sang staging DB, tạo 150.000 search documents, gửi events qua topic chung và nạp screenshots vào CI artifacts. Một test notification vô tình gọi SMS provider do email/phone trường được giữ có định dạng hợp lệ.

Những vấn đề:

1. **Purpose rộng:** đơn giản test status nhưng đưa toàn bộ hồ sơ khách.
2. **Source không được review:** production data bị copy.
3. **Linkability:** timestamps/notes/links vẫn nối lại với người thật.
4. **Excess copy:** DB, search, broker, object store, CI artifacts và backups.
5. **Overprivileged service:** test dùng credentials có quyền production.
6. **Live side effects:** notification gửi ra ngoài sandbox.
7. **No lineage/retention:** không biết khi nào và ở đâu xóa.
8. **False confidence:** file tên fake-data.sql nên được xem là đã “an toàn”.

### 35.3. Kế hoạch chia seed theo use case

| Suite | Fixture set | Giới hạn nội dung | Verification |
| --- | --- | --- | --- |
| Local UI | 1 tenant, 5 synthetic orders | Status/zone/labels giả | Không gọi live providers |
| AuthZ integration | 2 tenants, 2 actors, 2 orders same localRef | Không phone/address | Cross-tenant DENY |
| Shipment workflow | 1 order, 2 shipments, event versions | Chỉ status/time/ref | Idempotency/state tests |
| Retention/deletion | 1 active, 1 expired, 1 hold | Synthetic decisionRef | Correct policy transitions |
| Database migration | V1/V2 schema, vài legacy edge rows | Không production clone | Constraint/transform checks |
| Document/OCR | 2 fictitious PDF/images | No real EXIF/contact/text layer | Byte/OCR scanner |
| Analytics | Aggregate-like synthetic relations | No raw personal data | Query/join correctness |
| Performance | Generated many rows from modeled distributions | No live identifiers | Throughput and load realism |
| AI evaluation | Fictitious docs/prompts/retrieval labels | No real customer chats | Evaluation+provider safety |

Không ép tất cả test dùng một “master seed” lớn. Dùng **factory/schema assets tái sử dụng** nhưng mỗi suite chỉ nạp graph nhỏ tương ứng.

### 35.4. Kiến trúc cải tiến

~~~mermaid
flowchart TD
    A[Test plan + fixture contract] --> B[Minimal synthetic generator]
    B --> C[Environment/credential preflight]
    C --> D[(Isolated test DB)]
    D --> E[Spring Boot test services]
    E --> F[(Test broker / outbox)]
    E --> G[(Test object store / search)]
    E --> H[Mail/SMS/payment mock]
    I[Classification + purpose policy] --> B
    I --> C
    J[Safe CI evidence collector] --> E
    K[Scoped teardown + verification] --> D
    K --> F
    K --> G
    K --> H
~~~

### 35.5. Runbook triển khai

1. Lập **assertion-to-fixture matrix** cho các suites.
2. Tách approved reference migration khỏi demo/test seed.
3. Viết minimal factory có namespace, fixed Clock và bounded counts.
4. Tạo **tenant A/B cùng local IDs** để bắt thiếu row scope.
5. Tạo FK, state, retries, hold/deletion test cases rõ loại valid/invalid.
6. Sử dụng test database identity, synthetic broker/object store.
7. Đặt production-secret/DB connection guardrail tại pipeline và runtime.
8. Không cho outbound traffic tới live contact/payment/vendor.
9. Kiểm thử SQL constraints, API authorization, output projection và logging.
10. Dùng PDF/ảnh được sinh hoàn toàn hư cấu, kiểm tra text layer và metadata.
11. Tách performance generator, có row/byte/time budget và owner.
12. Nếu cần production-derived, yêu cầu exception với source minimization.
13. Ghi manifest, generator/schema version, purpose, label và retention.
14. Kiểm tra actual events/headers/logs và CI artifacts không chứa raw source.
15. Sau test, cleanup DB/broker/object/index/CI volumes theo target.
16. Đối soát expired/held/corrected states và snapshot restore gates.
17. Không đánh dấu overall VERIFIED nếu external providers hoặc persistent backup còn chưa rõ.
18. Review fixtures khi schema, classification, purpose hoặc service owner thay đổi.

### 35.6. Kết quả nghiệm thu minh họa

~~~text
SOURCE_PROVENANCE:          VERIFIED (source-free generator)
TEST_DB_IDENTITY:           VERIFIED (CI sandbox only)
SCHEMA_AND_FK:              VERIFIED
CROSS_TENANT_AUTH:          VERIFIED
ROW_AND_FIELD_BUDGET:       VERIFIED
NO_LIVE_CONTACT:            VERIFIED
BROKER_AND_LOG_PAYLOADS:    VERIFIED
DOCUMENT_METADATA:          VERIFIED
DB_TEARDOWN:                VERIFIED
CI_SNAPSHOT_DISPOSAL:       PENDING
OBJECT_STORE_DERIVATIVES:   PARTIAL
OVERALL:                    PARTIAL
~~~

Đây là **kết quả giả** để minh họa cách kết luận trung thực. Test passed không có nghĩa mọi bản ngoài DB đã xóa.

### 35.7. Câu hỏi thực hành

1. Vì sao một integration test chỉ cần hai tenants chứ không cần 150.000 orders?
2. Khi nào tăng seed count là hợp lý?
3. Vì sao đổi tên/phone không đủ để làm sạch production dump?
4. Tại sao dùng test mail sink và egress deny cần hơn regex phone?
5. Fixed random seed có mang bảo đảm privacy không?
6. Mục đích của testRunRef và fixture manifest là gì?
7. Vì sao ON CONFLICT DO NOTHING cần thêm post-insert assertions?
8. Transaction rollback có xóa Kafka event và PDF đã upload không?
9. Cách test cross-tenant khi IDs trùng nhau?
10. Tại sao tạo invalid fixture ở database chung có thể nguy hiểm?
11. Khi nào cần synthetic PDF có text layer giả?
12. Vì sao một script migration production không được tự include demo customers?
13. Ai có trách nhiệm review production-derived exception?
14. Khi nào staging sandbox vẫn có rủi ro cao?
15. Những targets nào thường bị quên khi cleanup test?
16. Kết quả “cleanup partial” cần được báo cáo ra sao?

## 36. Ứng phó khi phát hiện dữ liệu thật trong seed hoặc môi trường test

Giả sử phát hiện một fixture .sql/.json chứa production phone/email hoặc một screenshot CI có khách hàng thật. Đây là **vấn đề phạm vi thu thập/chia sẻ và quyền truy cập**, không chỉ là “đổi dữ liệu demo”.

### 36.1. Quy trình xử lý

1. **Xác nhận phát hiện** và phân loại: nguồn, field, file/artifact, environment, sensitivity, thời gian.
2. **Dừng việc tiếp tục phát tán:** disable seed job, repo access, artifact export hoặc test endpoint có nguy cơ.
3. **Thu hẹp quyền truy cập** vào các paths có thể chứa raw data; không tự public incident details.
4. **Bảo toàn bằng chứng theo thẩm quyền**, ưu tiên safe metadata/evidenceRef thay raw attachment.
5. Inventory các bản sao: repository history, forks, CI logs, runner cache, DB, backup, broker, object store, analytics, SaaS, vendor.
6. Nếu credential/token thật bị lộ, đánh giá **rotate/revoke** và phạm vi ảnh hưởng theo process.
7. Phân biệt **có khả năng truy cập** với **đã quan sát truy cập/download**, không tự bịa sự kiện.
8. Chọn replacement source-free fixture và sửa root cause.
9. Xử lý xóa/restriction đúng target, retention và hold; không xóa mù forensic evidence.
10. Với external recipients, ghi **REQUESTED / ACK / APPLIED / VERIFIED** riêng theo bằng chứng.
11. Chạy negative regression tests ngăn production source hoặc raw log tái xuất.
12. Đóng incident với **phạm vi đã xác minh, phần chưa rõ và residual risk**, cân nhắc nghĩa vụ thông báo theo policy/law áp dụng.

### 36.2. Git history không sạch chỉ vì sửa HEAD

Xóa dòng chứa dữ liệu thật trong commit mới không tự loại nó khỏi **history, clones, PR snapshots, CI caches và artifacts**. Nếu cần sửa lịch sử hoặc xử lý repository copies, phải có kế hoạch theo ownership và dependency; vẫn xem access/rotation/incident scope, không tuyên bố đã xóa mọi bản vì force-push.

### 36.3. Không tạo thêm bản sao khi điều tra

Đưa raw SQL dump vào ticket chung, dán screenshot khách hàng lên chat hoặc gửi file lên online detector sẽ mở rộng recipients. Dùng **safe sample marker, content hash, sourceRef và restricted evidence storage** khi cần; không gửi raw ngoài phạm vi.

### 36.4. Kết luận cần giới hạn rõ

Một DLP scan không tìm thấy số điện thoại sau sửa **không chứng minh mọi snapshot, PDF metadata, free-text identity hay provider logs đều sạch**. Báo cáo xác minh **theo target/method/coverage**, không hứa tuyệt đối.

## 37. Những sai lầm thường gặp

**Sai lầm 1 — “Dev/test không phải xử lý dữ liệu cá nhân.”** Một production clone trong staging vẫn chứa dữ liệu thật và bản sao ngoài purpose.

**Sai lầm 2 — “Càng nhiều seed càng tốt.”** Dữ liệu thừa tăng chi phí, độ nhiễu, leak surface và cleanup; cần assertion coverage.

**Sai lầm 3 — “Chỉ có một tenant vẫn test được authorization.”** Không bắt được cross-tenant predicate thiếu khi dữ liệu quá đơn giản.

**Sai lầm 4 — “Dữ liệu random chắc không trùng thật.”** Email/phone generated có thể thuộc người thật; phải chặn live outbound.

**Sai lầm 5 — “Seed bằng Faker là tự động ẩn danh.”** Library không chứng minh zero-source, không ngăn live contacts và không review model-trained output.

**Sai lầm 6 — “Đổi phone là đã masking đủ.”** Address, notes, timestamps, OCR và unique combinations còn linkable.

**Sai lầm 7 — “Fixed seed là security control.”** Determinism phục vụ reproducibility, không bảo vệ privacy hay credentials.

**Sai lầm 8 — “Idempotent nghĩa không có side effects.”** DB upsert có thể kéo theo event, email, webhook hoặc trigger.

**Sai lầm 9 — “Transaction rollback dọn mọi thứ.”** Kafka, object storage, logs, CI artifacts và providers có vòng đời riêng.

**Sai lầm 10 — “Một profile synthetic-test chặn chạy production.”** Nếu prod được bật profile hoặc credential đủ rộng, guardrail hỏng.

**Sai lầm 11 — “Script mang tên local nên không thể chạy production.”** Runtime paths/config phải enforce.

**Sai lầm 12 — “Permission denied thì dùng DBA credential.”** Hạ least privilege thay vì sửa isolation.

**Sai lầm 13 — “ON CONFLICT DO NOTHING luôn đúng.”** Có thể che fixture drift, khiến test PASS giả.

**Sai lầm 14 — “Chỉ cần cleanup DB.”** Test data có thể còn trong DLQ/search/index/PDF/backups.

**Sai lầm 15 — “Synthetic data tự Public.”** Internal metadata, fake credentials và model-learned outputs có rủi ro riêng.

**Sai lầm 16 — “Một ảnh PDF nhìn đã che là sạch.”** Text layer, EXIF và embedded files có thể giữ nội dung cũ.

**Sai lầm 17 — “Production snapshot là golden fixture tốt nhất.”** Nguồn thật cần permission, minimization và lifecycle.

**Sai lầm 18 — “Giữ seed mọi sprint phòng khi cần.”** Retention phải có owner/purpose và cleanup.

**Sai lầm 19 — “100% pass security tests = mọi quyền production an toàn.”** Coverage giả không phản ánh đầy đủ privileged/external paths.

**Sai lầm 20 — “Đã xóa file khỏi Git là incident kết thúc.”** History, caches, tokens và external copies còn phải đối soát.

## 38. Checklist Seed data minimization trước production/CI

- **Purpose:** Mỗi fixture có lý do và assertions được mô tả.
- **Ownership:** Có test owner/data owner khi dùng source ngoài synthetic.
- **Source necessity:** Ưu tiên zero-production-source generation.
- **Classification:** Data categories/labels dựa nội dung, không filename.
- **Rows:** Row count theo suite, tránh full dump.
- **Columns:** Chỉ fields cần, không auto-copy entity.
- **Precision:** Thời gian, địa điểm, IDs ở mức đủ dùng.
- **Relations:** PK/FK, composite tenant scope và state transitions đúng.
- **Negative tests:** Cross-tenant, revoked, bulk, malformed, invalid cases.
- **Synthetic identities:** Namespace SYN, safe references, no real contacts.
- **Credentials:** Không hardcode production password/token/key.
- **Outbound:** Mail/SMS/payment/webhook dùng mocks/sandbox.
- **Determinism:** Fixed Clock/seed theo use case, không dùng seed làm secret.
- **Idempotency:** Re-run không phá expected state.
- **Parallel isolation:** Per-job DB/schema/namespace theo risk.
- **Migration separation:** Reference production khác demo/test seed.
- **Runtime guard:** Chặn activation trong production bằng deployment/DB IAM.
- **DB privileges:** No unnecessary admin connection.
- **Testcontainers:** Ephemeral volumes/logs/ports có cleanup.
- **Structured files:** PDF/image/OCR metadata/text layer được review.
- **AI:** Test prompts/docs giả; provider egress/purpose được duyệt.
- **Events:** Không phát full entity vào shared topics, hạn headers/keys.
- **Logging:** Không dump raw SQL bind/DTO/request/trace baggage.
- **DLP:** Scanners bổ sung, không thay source selection.
- **Production exception:** Cần owner approval, minimization và privacy review.
- **Volume suites:** Performance workloads có budget riêng.
- **Cleanup:** Scoped DB delete + broker/object/index/CI artifact disposal.
- **Retention:** Policy, expiry, owner và backup/restore reconciliation.
- **Hold:** Không xóa mù evidence được phép giữ.
- **Review on change:** Schema/classification/recipient/consumer thay đổi.
- **Verification:** Actual behavior/output, không chỉ config/YAML.
- **Evidence:** Metadata-only, per-target PASS/PARTIAL/UNKNOWN.
- **No unsafe fallback:** Không tự mở network/admin grants khi test fail.
- **Closure:** Không đánh dấu verified khi copies/provider còn pending.

## 39. Tổng kết

**Seed data minimization** giúp phát triển và kiểm thử trên **bộ dữ liệu nhỏ nhất đủ chứng minh hành vi**, thay vì tạo những bản sao production không cần thiết. Nó không chỉ là giảm row count: còn phải giảm **nguồn dữ liệu thật được đọc, số fields, độ chi tiết, số tenants/relationships, bản sao downstream, số người nhận và thời gian lưu**. Một fixture nhỏ nhưng có đầy đủ trường hợp âm tính về phân quyền, FK, retention và lỗi dữ liệu thường có giá trị hơn một production dump lớn.

Quy trình nên là **viết assertions và data contract → ưu tiên nguồn synthetic/rules → tạo graph fixture giới hạn → chặn live contacts/credentials và production DB access → sinh dữ liệu deterministic, idempotent và cô lập → chạy kiểm thử đúng tenant/role/schema → kiểm soát outbox/event/log/object/CI artifacts → cleanup theo quyền sở hữu và retention → xác minh từng target và ghi lại hạn chế**.

Bộ seed được xem là thiết kế tốt khi **đủ bao phủ use case, không mở thêm đường rò dữ liệu thật, không có side effects ngoài sandbox, có thể tái lập và được dọn theo vòng đời có bằng chứng**. Nếu một phần source, provider copy, backup hoặc artifact chưa được kiểm chứng, kết luận phải giữ **PENDING, PARTIAL hoặc UNKNOWN** thay vì hứa dữ liệu đã an toàn hay đã xóa ở mọi nơi.




