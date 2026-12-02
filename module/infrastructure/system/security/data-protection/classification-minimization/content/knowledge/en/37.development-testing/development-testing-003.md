# Production copy prohibition

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **Production copy prohibition**: mặc định **cấm sao chép dữ liệu thực từ production sang development, testing, QA, staging, sandbox, notebook và môi trường bên ngoài chưa được duyệt**, kể cả khi dữ liệu được gọi là “sample”, “backup”, “masked” hoặc “temporary”.
- Phân biệt **sao chép production**, **truy cập có kiểm soát để xử lý một mục đích production**, **synthetic data**, **anonymized data**, **pseudonymized data**, **masked copy** và **mô phỏng dữ liệu bằng contract/fixture**.
- Xác định phạm vi **database rows/dumps, snapshots, CDC/messages, object/file stores, customer support tickets, logs/traces, attachments/OCR, BI exports, feature stores, embeddings, RAG, model/evaluation artifacts, backups, CI/CD artifacts và local device caches**.
- Thiết kế **default deny, environment separation, least privilege, scoped access, network/egress controls, non-production account/project isolation** và runtime policy cho database cloning, restores, data transfers.
- Chọn các phương án thay thế phù hợp: **handcrafted fixtures, deterministic synthetic generators, property-based tests, contract testing, synthetic load/performance data, metadata-only diagnostics và restricted production debugging**.
- Giải thích vì sao **masking một vài cột hoặc hash email không tự làm database copy thành dữ liệu anonymous**, đặc biệt khi còn join keys, free text, logs, identifiers, backups và rare combinations.
- Lập **exception workflow** cho nhu cầu kỹ thuật thật sự không thể đáp ứng bằng synthetic data: purpose, data owner, privacy/security review, reduced scope, recipient, location, expiry, access, monitoring, deletion và evidence.
- Triển khai ví dụ **YAML policy, JSON Schema, SQL, Java/Spring Boot, Python synthetic generator, pipeline guardrails và pseudo-IaC**; hiểu giới hạn của cấu hình minh họa.
- Kiểm thử **vi phạm qua nhiều con đường** như refresh QA từ prod, restore backup, debug export, Kafka replay, support ticket download, vendor upload và unapproved model testing.
- Báo cáo trạng thái **BLOCKED/APPROVED_EXCEPTION/EXPIRED/RECONCILING/VERIFIED/PENDING/UNKNOWN** đúng phạm vi, không khẳng định đã xóa mọi bản khi chưa xác minh.

Bài thuộc chương **Development và testing** trong mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi mô-đun là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê và nhãn nhạy cảm đến purpose/phạm vi chia sẻ; ứng dụng masking, giảm thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu thử nghiệm trong toàn bộ vòng đời. Trong bối cảnh này, **Production copy prohibition** là một **rào chắn tổ chức và kỹ thuật**: việc môi trường dev/test có chi phí thấp và dữ liệu “dùng để thử” **không làm quyền xử lý dữ liệu production tự động mở rộng**. Phải ngăn **copy mặc định**, thiết kế đường thay thế có giá trị kiểm thử và, nếu xuất hiện ngoại lệ được cấp thẩm quyền, quản lý bản sao như một tài sản nhạy cảm có giới hạn và vòng đời chứng minh được.

## 1. Định nghĩa production copy prohibition

**Production copy** là bất kỳ hành động nào làm dữ liệu hoặc biểu diễn có thể liên kết tới dữ liệu sản xuất xuất hiện tại một tài nguyên, hệ thống, principal, môi trường hoặc recipient mới để phục vụ phát triển, kiểm thử, khắc phục lỗi, kiểm thử hiệu năng hoặc thử nghiệm.

Nó có thể được tạo bởi:

1. Dump rồi restore database.
2. Snapshot/clone managed database.
3. `SELECT *` rồi ghi CSV/Parquet vào storage.
4. Copy bucket hoặc đồng bộ object.
5. Replay production Kafka topics/CDC vào test broker.
6. Đẩy log/trace production vào developer laptop.
7. Tải support attachments để tái hiện lỗi.
8. Đọc vài rows production rồi hard-code vào unit test.
9. Dùng prompt hoặc corpus thực làm AI evaluation dataset.
10. Copy feature store, embeddings, vector index.
11. Bật full payload diagnostics rồi gửi lên third-party monitoring.
12. Mở staging namespace có mount tới production database read replica.
13. Restore bản backup production vào sandbox chung.
14. Chụp screenshot có hồ sơ thật và gắn vào issue/PR.
15. Sync production database sang máy cá nhân qua IDE/plugin.

**Production copy prohibition** là quyết định **deny by default** cho các luồng này khi đi vào môi trường/recipient không được phê duyệt để xử lý loại dữ liệu và mục đích đó. Nó không đồng nghĩa “cấm mọi debugging production”; cách debug cần dùng **least-privilege production support workflow** và dữ liệu tối thiểu trong phạm vi production, không tiện tay tạo bản sao dev.

### Một chính sách nền tảng

> **Không có phê duyệt cụ thể về purpose, dữ liệu, nơi nhận, thời hạn và controls thì không xuất hoặc clone dữ liệu production vào môi trường phát triển/kiểm thử.**

Một ngoại lệ nếu được chính sách tổ chức cho phép phải qua thẩm định trước, có giới hạn, ngày hết hạn, owner và cách xử lý sau khi dùng. **Một tin nhắn “OK” trong chat không mặc nhiên thay cơ chế phê duyệt chính thức**.

## 2. Production, staging, QA, dev và sandbox không phải cùng trust boundary

| Môi trường | Mục đích thường gặp | Chính sách dữ liệu gợi ý |
| --- | --- | --- |
| Production | Phục vụ tác vụ thật của người dùng | Dữ liệu thực theo purpose, quyền và retention được duyệt |
| Restricted production diagnostics | Điều tra vận hành có giới hạn | Chỉ dữ liệu tối thiểu qua cơ chế đã phê duyệt, audit |
| Staging/UAT | Thử tích hợp trước triển khai | Synthetic/test dataset, không tự nhận prod copy |
| QA/integration | Regression và kiểm behavior | Deterministic synthetic fixtures |
| Developer local | Coding/debug thử nghiệm | Synthetic/local fixtures, không raw prod |
| CI/CD runner | Build/test tự động | Synthetic ephemeral datasets, no real secrets/PII |
| Performance/load test | Thử throughput/latency | Synthetic volume/distributions theo phạm vi |
| Analytics experiment | Thử SQL/features/model | Synthetic hoặc output thật đã được xử lý theo approval riêng |
| External SaaS sandbox | Thử API/SDK/vendor | Fake identities, keys và files; approved external scope |
| Backup/DR controlled recovery | Khôi phục nghĩa vụ hoạt động | Recovery purpose riêng, không dùng như dev test tự do |
| Test restored clone | Kiểm restore | Cần dữ liệu được phép, isolation, restore gate và thời hạn |

Không kết luận staging “an toàn như prod” chỉ vì ở cùng cloud account, dùng VPN, hoặc có encryption. **Môi trường khác purpose, actor, log/backup policy, access controls và recipients**; cần phân tích cụ thể.

### Thuật ngữ dễ gây nhầm

**“Pre-production” không phải nhãn cho phép chứa raw production PII.** Một staging environment sử dụng replica production là một **production data processing boundary mới** với review và bảo vệ tương ứng, không phải ngoại lệ hiển nhiên.

## 3. Tại sao copy dữ liệu production gây rủi ro?

Các rủi ro điển hình:

- Dev/test có quyền rộng hơn, shared credentials hoặc tài khoản chưa chuẩn.
- Debug logging được bật, request/SQL/error bodies ghi raw PII.
- Thời hạn test khó xác định; dữ liệu tồn tại lâu sau khi ticket đóng.
- Bản sao được phát tán qua laptops, IDEs, chat, issue, PR và CI artifacts.
- Snapshot bị đưa vào backup/replica ở region khác.
- Cloud storage dùng default public/cross-account share sai.
- Test data ghi vào external SaaS, AI model/evaluation API hoặc developer tools.
- Dữ liệu có nghĩa vụ retention/hold ở prod nhưng clone không cập nhật.
- Một người đã rút quyền/đổi thông tin vẫn còn dữ liệu cũ ở test.
- Dữ liệu thật bị trộn với synthetic, không còn biết nguồn/căn cứ xử lý.
- Test gửi email/SMS/webhook thật hoặc tạo giao dịch tới người thật.
- Security incidents ở test có thể ít monitoring hơn production.
- Xóa database test không xóa logs, snapshots, objects, AI traces hoặc local exports.

### Mối liên hệ với data minimization

Vấn đề không chỉ là “có mã hóa không”. Hãy hỏi:

1. Test case có thực sự cần **thông tin liên hệ/người thật** không?
2. Có cần **bản ghi thật** hay chỉ cần schema/quan hệ/edge cases?
3. Cần **toàn bộ database** hay vài trạng thái nghiệp vụ giả?
4. Vì sao dữ liệu phải rời khỏi hệ có mục đích gốc?
5. Nếu data đã sao, có thể liệt kê và xử lý mọi bản dẫn xuất không?

**Data tối thiểu nhất cho test thường là data chưa từng thuộc một người thật.**

## 4. Phạm vi dữ liệu cần bảo vệ

“Production data” không chỉ gồm những bảng có `email`.

| Nhóm | Ví dụ | Nguy cơ khi copy |
| --- | --- | --- |
| Direct identifiers | Email, phone, tên, ID document | Định danh và liên hệ trực tiếp |
| Quasi-identifiers | Tuổi, địa điểm, timestamp, nghề, tổ hợp hiếm | Re-identification/linkage |
| Pseudonymous IDs | CustomerRef, device ID, account token | Có thể nối về subject |
| Authentication data | Session cookie, API key, password hash | Credential compromise hoặc misuse |
| Financial/health/sensitive | Giao dịch, thông tin sức khỏe, khiếu nại | Tác động cá nhân lớn |
| Support content | Notes, tickets, screenshots, attachments | Free text chứa PII không cố định |
| Object storage | Ảnh, PDF, OCR, thumbnails | Bản raw và derived copies |
| Events/CDC | Before/after row images, message headers | Record history và PII lặp |
| Logs/traces | URLs, headers, request body, SQL binds | PII/credentials ngoài DB |
| Analytics/BI | Parquet, CSV, notebook outputs | Joins, small-cell leakage |
| AI/ML | Training/eval examples, feature vectors, RAG chunks | Linkability, memorization, inversion |
| Operations/backup | Database dump, snapshot, filesystem archive | Raw clone và data đã xóa ở prod |
| Metadata | Paths, filenames, object keys, case/tenant refs | Có thể liên kết tới người |
| Configuration | Secrets, endpoints, tokens, service credentials | Quyền truy cập hệ thật |

**Cấm “production DB copy” chưa đủ nếu object bucket, broker, log, screenshots hoặc model artifacts vẫn được sao sang dev/test**.

## 5. Dữ liệu gốc, dẫn xuất và “dữ liệu đã xử lý”

Một bản sao sau biến đổi có thể vẫn là dữ liệu liên quan cá nhân:

- `SHA256(email)` có thể bị đoán từ dictionary và liên kết giữa datasets.
- Thay tên/email bằng fake nhưng giữ address, timestamps, hành vi hiếm có thể tái nhận diện.
- Stable customerRef vẫn dẫn tới bảng mapping ở hệ khác.
- OCR đã che số ID nhưng chưa che ảnh/filename/metadata.
- Embeddings vẫn liên kết source/subject hoặc bộc lộ đặc trưng theo threat model.
- Model weights/checkpoints có thể ghi nhớ hoặc tiết lộ training examples.
- Aggregate nhóm một người có thể suy ra nội dung.
- Synthetic generator học từ raw có thể tái tạo mẫu hiếm.
- Log đã redact sau collector nhưng raw vẫn nằm ở stdout buffer.
- Một copy đã mã hóa vẫn có thể được giải mã bởi principal trong test.

### Phân loại trạng thái dữ liệu

| Loại | Mặc định cho dev/test | Điều cần chứng minh |
| --- | --- | --- |
| Real raw production | **Cấm copy** | Chỉ xét ngoại lệ được duyệt, nếu chính sách cho phép |
| Production pseudonymized | **Không coi an toàn mặc định** | Mapping/linkability, purpose, risk, recipients |
| Masked/scrubbed prod copy | **Không mặc định được phép** | Phạm vi biến đổi, residual PII, copies, re-identification |
| Production aggregate | Review theo sensitivity và output | Small groups, differencing, recipients |
| Irreversibly anonymized output | Có thể xem xét theo kiểm chứng phù hợp | Threat model, releases, lawful/policy review |
| Synthetic từ rules/fixtures | Ưu tiên | Không lẫn raw, có source và license/contract hợp lệ |
| Synthetic học từ production | Cần privacy evaluation | Memorization, similarity, membership risk |
| Fake secrets/credentials | Ưu tiên | Không truy cập production services |
| Prod diagnosis metadata-only | Theo quyền ở hệ prod | Purpose, actor, reason, query boundaries, audit |

**Từ “masked”, “anonymized”, “tokenized” hay “synthetic” do một file tự gắn không phải chứng cứ đủ để mở quyền copy**.

## 6. Threat model: ai có thể tạo bản copy?

Đừng chỉ nhìn data engineer. Các actors khác nhau có đường sao chép:

1. Developer chạy query trong SQL IDE.
2. QA nhấn nút “refresh staging from production”.
3. SRE restore snapshot vào test account.
4. Support gửi screenshot/raw attachment vào bug tracker.
5. CI runner dùng production connection string.
6. ORM migration/test setup trỏ nhầm prod database.
7. Feature team export training sample vào notebook.
8. LLM evaluation tool tải real customer dialogs.
9. Observability agent gửi raw request spans sang sandbox.
10. Data integration SaaS đồng bộ cả bảng sang dev workspace.
11. Broker admin replay topic production vào test broker.
12. Vendor support engineer lấy dump để chẩn đoán.
13. Designer/product analyst tải CSV rồi đưa vào bảng tính chia sẻ.
14. Một automation “clone environment” copy cả logs/secrets/caches.
15. Người dùng test upload ảnh/tài liệu thật lên hệ test.

### Trust boundaries

```mermaid
flowchart TD
  PROD["Production assets: DB/object/log/event/AI"] --> E{"Cross-boundary copy request"}
  E --> DEC["Policy decision: class + purpose + recipient"]
  DEC --> G{"Approved purpose, data scope, destination?"}
  G -- "No / unknown" --> BLOCK["BLOCK + metadata-only audit"]
  G -- "Yes, exceptional" --> R["Restricted review and controls"]
  R --> TRAN["Minimal approved transformation/transfer"]
  TRAN --> ISO["Isolated recipient with TTL and no egress"]
  ISO --> VER["Per-target inventory and verification"]
  FIX["Synthetic/contract fixtures"] --> DEV["Dev/QA/CI/performance tests"]
  BLOCK --> DEV
  DEV --> CHK["Testing outcome without production PII"]
```

Sơ đồ thể hiện **một mặc định cấm** và luồng ngoại lệ nếu có thẩm quyền, không phải lời khuyến nghị “cho phép copy” khi công cụ đã mã hóa. Cần xét cả **data flowing back** từ test vào production hoặc external vendor do misconfiguration.

## 7. Mặc định cấm cụ thể những thao tác nào?

Các hành động đáng đặt deny rule:

- `pg_dump`/database export từ production tới unmanaged test destination.
- Create/restore snapshot prod into dev/subscription không được duyệt.
- `CREATE TABLE AS SELECT` trong kho dev đọc qua prod connector.
- Batch ETL replicate toàn source rows từ prod sang non-prod.
- Cloud object `sync/cp` restricted source buckets sang sandbox.
- Copy live customer tickets, identity photos, voice/audio, chat content vào fixtures.
- Replay production events/CDC into test topics hoặc local Kafka.
- Log collection từ prod tới non-prod dashboard chưa duyệt.
- CI test đọc prod bằng credentials thật hoặc env var bị reuse.
- Gửi raw production samples tới AI sandbox/provider chưa duyệt.
- Export raw dataset ra developer machine, shared drive, issue attachment.
- Debug endpoints trả full database entity hoặc dump heap.
- Test restore đưa prod backup lên environment có broad access.
- Dùng các production secrets/keys/tokens để test integration.

### “Copy nhỏ” vẫn là copy

Một `SELECT * LIMIT 10` không tự an toàn. Mười rows có thể có giấy tờ, secret hoặc sensitive notes; thậm chí **một row duy nhất** có thể vi phạm purpose và sharing restrictions.

### Không cấm việc cần thiết để vận hành prod

Runbook điều tra một case có thể truy cập bản ghi thật **ngay trong production boundary** theo need-to-know và thời hạn; nó không đồng nghĩa được tải xuống local. Khi cần bằng chứng, dùng **scoped metadata hoặc restricted evidence store** theo quyền.

## 8. Environment isolation: những lớp phải tách

| Lớp | Production | Non-production cần có |
| --- | --- | --- |
| Cloud account/project/subscription | Nơi xử lý data thật | Tách resource/guardrail nơi có thể |
| Identity/roles | Prod principals | Roles dev không đọc raw prod mặc định |
| Database credentials | Scope production | Test credentials không có quyền prod |
| Network/peering | Egress có kiểm soát | Chặn đường DB/object/broker prod trừ workflow được duyệt |
| Secret store/KMS | Prod keys/secrets | Fake/isolated keys, không copy decrypt grants |
| Object storage | Prod buckets | Bucket giả riêng, chống sync/replication ngoài scope |
| Message broker | Prod topics/subscriptions | Test topics/ACL tách biệt, synthetic payload |
| Logs/APM | Prod telemetry | No cross-environment raw export |
| SaaS integrations | Prod tenants/recipients | Sandbox accounts không nhận dữ liệu thật |
| Email/SMS/payments | Endpoints thật | Sink/mock, không gửi đến người thật |
| Backups | DR/recovery policy | Test data không tự xuất hiện từ prod snapshot |
| CI/CD | Pipeline deploy prod có kiểm quyền | Test jobs không inherit prod secrets |
| Feature/model tooling | Prod features/training | Synthetic data và isolated model experiments |
| Developer devices | Restricted remote sessions nếu được duyệt | Không giữ raw dumps/local copies |

**Tách account không đủ nếu service account cross-account có quyền copy**. Cần kiểm trust policies, resource grants, IAM inheritance, VPC endpoints, proxy routes và external SaaS connectors.

## 9. Default-deny theo đường xuất, không chỉ tại nơi nhận

Một tổ chức có thể cố kiểm “dev DB không chứa raw PII” bằng scanner mỗi tuần. Tốt hơn là ngăn **đường xuất từ prod**:

1. Prod backup/export quyền chỉ cho roles đặc thù có review.
2. Dev identities không có `SELECT/EXPORT` trên prod.
3. Prod resource policies không cho phép cross-account copy tùy ý.
4. Network boundaries chặn dev tới prod database/API, trừ approved paths.
5. CI/test secrets không có production credentials.
6. Gateway/data transfer service bắt buộc declaration về destination/purpose.
7. DLP/egress monitoring phát hiện bất thường như dump, CSV, archive, schema-rich payload.
8. Object/version/copy inventory có nguồn và recipient rõ.
9. Audit mọi request export/restore, không ghi raw body.
10. Policy drift detection khi IAM hoặc network thay đổi.

### Defense in depth

DLP scan bên nhận giúp phát hiện vi phạm nhưng **không thay chặn tại nguồn**: dữ liệu đã rời prod trước khi detector báo. Một lớp chặn có thể fail do misconfiguration, vì vậy cần nhiều lớp nhưng không lẫn trách nhiệm của mỗi lớp.

## 10. Synthetic fixtures: lựa chọn mặc định

**Synthetic fixture** là dữ liệu do người viết test hoặc generator tạo với giá trị giả, nhằm kiểm chức năng không cần người thật.

Ví dụ:

```json
{
  "tenantRef": "TENANT-TEST-A",
  "subjectRef": "SUBJECT-TEST-104",
  "caseRef": "CASE-TEST-104",
  "contactEmail": "test.user@example.test",
  "fakePhone": "000-000-0123",
  "status": "VERIFICATION_PENDING",
  "reasonCode": "DOC_REVIEW",
  "fakeIdentityNumber": "SYNTHETIC-ID-104"
}
```

Domain `example.test` dành cho ví dụ/test, không liên kết người thật. `000-000-0123` chỉ là placeholder **không được dùng gửi SMS thật**; khi test phone validators, hãy chọn số test được nhà cung cấp/plan cho phép hoặc dùng mock sink.

### Fixture tốt cần những gì?

- Lặp lại được, không thay đổi tùy thời điểm.
- Bao phủ states và edge cases có thật về logic, không copy content thật.
- Dễ xác định nguồn và purpose.
- Không chứa secrets, access tokens hoặc customer references đang hoạt động.
- Có multi-tenant/cross-role negative cases.
- Hỗ trợ schema version và migrations.
- Không gửi notifications/webhooks tới recipients thật.
- Có cleanup/TTL nếu tạo objects trong shared test infrastructure.
- Chỉ dùng fake identities/documents rõ ràng.
- Có validation để phát hiện real-looking PII hoặc domain thật vô tình được đưa vào.

## 11. Deterministic synthetic generation và property-based testing

Fixture viết tay phù hợp unit tests nhỏ; để test nhiều trạng thái, có thể dùng generator theo **seed cố định**.

```python
from dataclasses import dataclass
from random import Random

@dataclass(frozen=True)
class FakeCase:
    tenant_ref: str
    case_ref: str
    email: str
    status: str
    duration_ms: int

def generate_fake_cases(seed: int, count: int) -> list[FakeCase]:
    rng = Random(seed)
    states = ("PENDING", "VERIFIED", "FAILED")
    items: list[FakeCase] = []
    for index in range(count):
        items.append(FakeCase(
            tenant_ref=f"TENANT-TEST-{index % 3}",
            case_ref=f"CASE-TEST-{index:06d}",
            email=f"fake-{index}@example.test",
            status=states[rng.randrange(len(states))],
            duration_ms=rng.randrange(100, 5000)
        ))
    return items

a = generate_fake_cases(seed=2026, count=100)
b = generate_fake_cases(seed=2026, count=100)
assert a == b
assert len({x.case_ref for x in a}) == 100
assert all(x.email.endswith("@example.test") for x in a)
```

**Đây là generator đơn giản để học**. Nó không đảm bảo các phân phối thực tế, referential integrity giữa mọi bảng, phức tạp schema hay các trạng thái giao dịch đặc biệt.

### Mở rộng cho test tốt

- Randomized testing với reproducible seeds và shrinking khi fail.
- Factories cho aggregate nghiệp vụ, không chỉ random strings.
- Constraints: unique keys, foreign keys, tenant boundaries.
- Boundary values: rỗng, quá dài, null, unicode, invalid format.
- State transitions: pending→verified→expired/revoked.
- Multiple versions/CDC replay, out-of-order events.
- Error-path mocks: timeout, partial failure, duplicate delivery.
- Graph/RAG/object relationships theo test scenario giả.
- Safe email/SMS/webhook sinks.
- Kiểm generator không đọc production source hoặc profile thật.

## 12. Contract tests thay database copy

Nhiều đội muốn clone production vì sợ dữ liệu synthetic “không giống thật”, nhưng lỗi có thể thuộc **contract/schema**.

Thay vì copy prod DB, test:

- API OpenAPI/JSON Schema compatibility.
- Protobuf/Avro backward-forward compatibility.
- Database migration trên schema + synthetic records.
- Referential integrity, enum/state mapping.
- Service-to-service contract tests.
- Consumer-driven contracts.
- Event payload allowlists và unknown-field handling.
- Serialization/deserialization giữa versions.
- Latency/capacity với synthetic volumes.
- SQL query plans với generated data distributions khi phù hợp.
- Error codes, retries, idempotency, transaction isolation.

### Ví dụ

```text
Problem: Staging lỗi vì enum verification_status mới.
Risky shortcut: Copy prod database to staging.
Safer alternative:
  1. Dùng schema version/migration diff có quyền.
  2. Tạo fixture enum cũ/mới bằng synthetic cases.
  3. Test reader/writer compatibility.
  4. Test unknown enum states và rollback.
  5. Theo dõi lỗi production qua metadata count/code, không raw rows.
```

Một **schema-only export** có thể ít rủi ro hơn data dump, nhưng vẫn phải review vì schema names, comments, defaults, grants, sample values hoặc migration scripts có thể chứa PII, secrets và topology nhạy cảm.

## 13. Anonymization khác masking và pseudonymization

| Kỹ thuật | Bản chất | Có thể dùng làm dev/test mặc định? |
| --- | --- | --- |
| Handcrafted fixtures | Dữ liệu giả không học từ raw | **Ưu tiên**, nếu thực sự giả |
| Deterministic synthetic rules | Dữ liệu giả theo schema/quy tắc | **Ưu tiên**, nếu không kéo raw |
| Synthetic model trained on prod | Sinh dữ liệu từ model học raw | **Không mặc định**, review memorization |
| Column masking | Che một phần field | **Không mặc định**, raw/quasi-IDs vẫn có |
| Redaction | Thay trường/text nhạy cảm bằng placeholder | **Không mặc định**, fields/copies khác còn |
| Hash/SHA-256 | Digest, có thể link/dictionary guess | **Không phải anonymization** |
| Tokenization | Thay ID bằng token có mapping | **Pseudonymization**, còn linkable |
| Generalization/bucketing | Giảm precision | **Không đủ một mình** |
| Suppression/aggregation | Ẩn row/nhóm hoặc tạo counts | Cần small-group/differencing review |
| Formal privacy mechanisms | Bảo đảm theo threat model và cách áp dụng | Chỉ trong phạm vi được đánh giá |
| Approved irreversible anonymization | Không còn thực tế nhận diện theo bối cảnh đã review | Có thể xem xét, cần evidence/approval |

**Một tool tên `anonymize-prod.sh` không chứng minh output anonymous.** Phải đánh giá trường, joins, mapping keys, free text, metadata, old copies và recipients. Không có kỹ thuật thay tên/email nào tự đảm bảo không tái định danh trong mọi tình huống.

## 14. Re-identification risk trong “masked production copy”

Ví dụ một customer table:

| customer_ref | email | birth_year | district | appointment_time |
| --- | --- | --- | --- | --- |
| r-001 | fake@example.test | 1987 | ZONE-7 | 2026-11-20 08:41 |

Dù email là fake, tổ hợp **năm sinh + khu vực + thời gian chính xác + stable customer_ref** có thể liên kết với hồ sơ ngoài hoặc logs. Nếu còn support notes thì có thể chứa tên/ID thật trong free text.

### Những nơi masking bỏ sót

1. Nested JSON/JSONB và arrays.
2. Free-text tickets/notes/search queries.
3. Images/PDF/OCR/audio/video.
4. File names/object keys và metadata.
5. SQL bind logs, HTTP traces và error bodies.
6. Stable external IDs trong joins.
7. History/audit tables và temporal versions.
8. Read replicas, snapshots và WAL/CDC.
9. RAG chunks, embeddings, feature stores.
10. BI exports, notebooks và plot labels.
11. Secrets/session tokens/private keys.
12. Existing test backups sau “làm sạch” bảng chính.

### Nguyên tắc

Nếu data đã có nguồn production và còn khả năng liên kết, **đối xử như tài sản nhạy cảm** cho đến khi phương pháp kiểm soát/đánh giá có thẩm quyền xác nhận phạm vi phù hợp. Không dùng “đã mask email” làm quyền tự copy.

## 15. Production data subset: nhỏ hơn không đồng nghĩa phù hợp

Một yêu cầu thường gặp: “Chỉ cho tôi 100 rows thật để tái hiện lỗi”. Đây vẫn là **production-derived data**.

Những câu hỏi:

- Lỗi có thể tái hiện với fixture chỉ chứa state/schema không?
- Nếu không, cần **thuộc tính/shape/pattern** nào thay vì raw content?
- Có thể biến dữ liệu thành số đếm, histogram, enum distribution không?
- Có thể kiểm tra production bằng query metadata-only có quyền không?
- Có thể dùng restricted remote debugging không download?
- Nếu cần sample, ai cấp authority và độ nhạy/retention ra sao?
- Bản sao tồn tại trong ticket, laptop, CSV, IDE, staging logs không?

Một dataset lấy 1% từ production có thể vẫn chứa **100% data categories bị cấm**. Sampling giúp giảm volume nhưng không tự giảm level hoặc purpose scope.

## 16. Không dùng production secrets trong non-production

Dữ liệu copy có thể kéo theo secrets:

- Database URL/password.
- JWT signing/private keys.
- OAuth refresh tokens, API keys.
- Session cookies.
- Webhook secrets và email provider credentials.
- KMS grants/backup key material.
- Payment gateway live credentials.
- Access tokens trong logs/request headers.
- Object signed URLs còn hiệu lực.
- CI/CD deployment credentials.

### Nguyên tắc

1. Test dùng **sandbox credentials** không truy cập prod.
2. Không commit secrets vào repository hoặc fixtures.
3. Dev/test secret stores tách khỏi prod.
4. Production environment variables không được inherit vào test workers.
5. Config/DB snapshot phải loại credential và connection details nhạy cảm trước bất kỳ reuse được duyệt.
6. Outbound email/SMS/payment/webhook phải route đến mock/sandbox sinks.
7. Nếu secret lộ vào test, **incident response và rotate/revoke** phù hợp; chỉ xóa file chưa đủ.
8. Kiểm SDK/client debug logs có thể ghi token.
9. Hạn quyền người tạo/sao backup.
10. Có policy drift tests cho credentials, networks và destinations.

**Production credential không phải “test data”; đó là quyền truy cập hệ thống thật**. Một clone kết nối tới dịch vụ thật có thể gây tác động ngoài phạm vi phát triển.

## 17. Database clone/snapshot/restore: những điểm cần kiểm

Các dịch vụ DB có thể hỗ trợ logical dump, physical snapshot, clone/COW và point-in-time restore. Cơ chế có thể khác nhau nhưng mọi phương thức đều có thể tạo **bản sao production data**.

| Phương thức | Rủi ro riêng |
| --- | --- |
| `pg_dump`/`mysqldump` | File chứa rows, schema, comments, grants, dữ liệu nhạy cảm |
| Managed DB snapshot restore | Clone toàn DB/roles/settings, replication và backup |
| Copy-on-write clone | Bề ngoài “không copy bytes” nhưng vẫn phục vụ data thật qua shared blocks |
| Read replica kết nối từ staging | Không tạo dump nhưng mở read access ngoài purpose |
| Logical replication/CDC | Tiếp tục stream raw dữ liệu vào non-prod |
| Backup archive extraction | Version/history hoặc data đã xóa ở primary |
| Table export / CSV | Khó quản identity/retention/offline distribution |
| Query/BI federated connection | Indirect read và materialized query caches |

### Critical guardrails

- Non-prod roles **không** được tạo/restore prod snapshots theo mặc định.
- Restore destination phải kiểm account/project, region, IAM, secrets, egress, naming và tag/policy.
- Backup controls cần phân biệt **DR testing được duyệt** với dev dataset refresh.
- Không khởi động public/API serving hoặc background jobs trước **restore reconciliation gate**.
- Chặn hoặc mock outbound services để không gửi mail/charge/payments thật.
- Nếu có ngoại lệ được duyệt, áp restrictions **trước khi** người dùng non-prod có quyền đọc.
- Inventory old versions/snapshots, log/backup copies sau restore.
- Dọn resource/test volumes theo TTL; không dựa chỉ vào xóa deployment.
- Kiểm masked transform đã thực hiện ở đúng isolated boundary với quyền tối thiểu, không phải copy raw tới dev rồi mới mask.
- Record per-target completion và limits; không claim physical wipe từ API “success”.

## 18. Object storage và file attachments trong môi trường test

Một DB clone có thể chỉ chứa references tới production object storage. Ngược lại, một object bucket copy có thể mang dữ liệu nhạy cảm mà database test không nhận biết.

### Những đường copy

- `cloud storage sync` toàn bucket ảnh tài liệu.
- `rsync` support attachments ra local.
- OCR job sao raw PDF vào processing bucket.
- Thumbnails/previews vẫn chứa ảnh người.
- Object keys chứa email/identity number.
- Document text chunks được đưa vào RAG/vector index test.
- Old object versions/generations vẫn chứa raw đã mask ở current.
- CDN/preview cache lưu ảnh sau khi source xóa.
- Multipart/temporary uploads không được cleanup.
- External AI/OCR provider có request logs/backups.

### Chính sách

Dùng **fake documents/watermarked synthetic images theo test purpose**, object refs không thuộc prod; test public/private/tenant isolation bằng synthetic canary. Nếu cần kiểm hành vi với file format thực, dùng **fixtures do nhóm tạo hợp lệ** hoặc tập dữ liệu được cấp phép đáp ứng mục đích, tránh tải một giấy tờ thật về dev.

**Reference tới một object production vẫn là một đường truy cập sản xuất**; không coi “chỉ copy ID, không copy file” là an toàn nếu dev service vẫn có credential đọc object thật.

## 19. Message brokers, CDC và event replay cũng là production copy

Một hành vi phổ biến:

```text
Production topic: customer.events
  -> "replay to staging for debugging"
  -> staging topic: customer.events.test
  -> retry/DLQ
  -> consumer logs
  -> analytics/test exports
```

Dù không có database dump, **message payload có thể chứa PII, before/after row images, tokens, linkable IDs và metadata cá nhân**. Broker retention và replication có thể khiến dữ liệu tồn tại lâu sau khi job debug xong.

### Cần kiểm

- Producer source environment được xác thực, không chỉ dựa vào tên topic.
- Payload classification/data categories và allowed recipients.
- Topic ACL, consumer groups, cross-cluster replication.
- CDC snapshots, backfills, incremental streams.
- Payload có before-image/full row hay chỉ approved event fields.
- Partition key có email/phone/stable personal ID không.
- Replay có source revision/tombstone và deletion ledger không.
- Retry, DLQ, event backups, spool và connector logs.
- Broker SaaS/subprocessor có retention/egress gì.
- Test synthetic messages có giữ referential integrity, timestamps và ordering cần thiết không.

### Thay thế an toàn

Dùng **generated test events** cùng schema, version, state transitions và các fault cases. Nếu phải kiểm đúng schema của production stream, có thể dùng **contract/schema metadata** và test compatibility, không replay raw event bodies.

### Replay sau deletion

Nếu một bản ghi đã bị xóa hoặc subject yêu cầu hạn xử lý, **replay event cũ vào môi trường test** có thể hồi sinh dữ liệu trong indexes hoặc DB. Với mọi replay có thẩm quyền, cần current source revision/tombstone logic, recipient/retention review; không bao giờ coi archive là nơi miễn áp policy hiện hành.

## 20. Logging, telemetry và error artifacts là đường sao chép âm thầm

Dev/test thường bật `DEBUG`, HTTP wiretap, SQL bind logging, APM payload capture và crash diagnostics. Điều này làm một prod dataset copy trở nên nguy hiểm hơn:

- HTTP request/response body được ghi.
- Full URL/query có email hoặc bearer token.
- SQL bind parameters chứa PII.
- Exception message có rejected raw row.
- Object filenames/path metadata chứa tên thật.
- Tracing baggage/MDC chứa user identifiers.
- AI prompt, tool arguments, retrieved docs bị ghi.
- Stack dumps/heap dumps giữ data trong memory.
- Test failure screenshots/video chứa thông tin người thật.
- CI artifacts đính kèm full input/output.
- Error tracking SaaS nhận raw payload.
- Log search index có retention và ACL riêng.

### Bài kiểm thử “chỉ log status” chưa đủ

Ngay cả khi developer sửa app logger, reverse proxy, OpenTelemetry SDK, collector, error tracker và CI runner có thể tự capture body. **Không log tại nguồn là phòng vệ chính; collector redaction chỉ là lớp bổ sung**.

### Evidence mong muốn

```json
{
  "eventType": "test_access_denied",
  "requestRef": "REQ-TEST-104",
  "principalRef": "ACTOR-TEST-07",
  "sourceEnvironment": "PRODUCTION",
  "destinationEnvironment": "DEVELOPMENT",
  "operation": "SNAPSHOT_EXPORT",
  "reasonCode": "PRODUCTION_COPY_PROHIBITED",
  "decision": "DENY"
}
```

Đây là metadata giả. Không đưa full object URI, SQL body, raw row, exception payload hay secret vào audit.

## 21. Analytics, BI và ML datasets: copy không nhất thiết có tên “prod”

Một notebook có thể chạy SQL trên warehouse production rồi ghi:

```text
~/Downloads/customer_sample.parquet
experiments/train_cases_v3.csv
model-evaluation/errors.json
test_embeddings/vector-index/
notebook-checkpoint.ipynb
```

Các files đó có thể chứa direct/indirect identifiers, inferred sensitive scores, free text và subject mapping. **Đổi tên dataset không đổi nguồn hoặc quyền sử dụng**.

### Các đường dẫn xuất thường gặp

1. Analyst tải Parquet/CSV từ warehouse.
2. Jupyter checkpoint lưu dataframe preview.
3. Model training job lưu example inputs/predictions.
4. Embedding pipeline đưa raw text vào vector index.
5. RAG evaluation giữ prompts, retrieved passages và answers.
6. Labeling vendor nhận customer tickets.
7. Model registry upload artifact kèm evaluation samples.
8. Debug dashboard chứa errors với user identifiers.
9. Feature store offline dump dùng load testing.
10. Shared drive chứa chart/plot hover metadata.

### Khuyến nghị

Dùng synthetic datasets với statistical shape/constraints phù hợp bài test; với rủi ro model thực tế, thực hiện đánh giá trong **approved secure processing boundary** và chỉ xuất aggregate/metric metadata theo quyền. Khi test AI, dùng **synthetic prompts/documents và mock tool outputs**, kiểm prompt injection/cross-tenant bằng fixtures không có người thật.

### Synthetic sinh từ production cũng cần review

Nếu generator/model được huấn luyện trên dữ liệu production, phải xét training purpose, quyền sử dụng, memorization/membership inference, dữ liệu hiếm, similarity tests và retention của generator/training artifacts. Không dán nhãn `synthetic` rồi tự bỏ mọi kiểm soát.

## 22. Developer laptops, desktops và shared workspaces

Một máy cá nhân thường có:

- Browser cache/history/downloads.
- IDE local history và database connection metadata.
- Shell history; process command-line có secrets.
- Local Docker volumes/databases.
- System crash/hibernate/page files.
- Cloud sync folders, backup agents.
- Screenshot/clipboard managers.
- Git history, patches, snippets.
- Notebook autosaves.
- AI coding assistant/project indexing.
- Debug/telemetry plugins.
- File sharing và messaging clients.

### Không hợp thức hóa vì “chỉ để trong máy”

Một laptop được mã hóa đĩa vẫn có rủi ro trộm credentials, cloud sync, extension access, backup và người dùng thiếu need-to-know. **Developer local không phải môi trường được cấp quyền xử lý production data mặc định**.

### Thay thế vận hành

- Synthetic local datasets và mock services.
- Authorized read-only production diagnostic dashboards với aggregate/metadata.
- Restricted remote access/jump environment có kiểm soát, không download/copy clipboard nếu phù hợp.
- Production incident workflow có người duyệt, session logging tối thiểu.
- Reproducible fixtures tạo từ pattern lỗi, không copy values.
- Chỉ phát hành masked/aggregate evidence sau approval theo threat model.

Ngay cả “chỉ một screenshot” có thể chứa tên, email, số tài khoản. Bug tracker thường có access và retention khác production; cần giảm/minimize bằng mock reproduction.

## 23. CI/CD pipelines và test runners

CI thường tự động clone repo, tải dependencies, chạy tests, upload artifacts và logs lên hệ được chia sẻ rộng.

### Kiểm soát

1. Không cấp production database dump/read credentials cho standard CI jobs.
2. Tách deployment credentials khỏi test credentials.
3. Không dùng prod secrets trong fork/pull request builds.
4. Integration test dùng testcontainers/mocks/synthetic test DB nếu phù hợp.
5. Build logs không ghi environment variables, request bodies hoặc raw fixtures.
6. Không upload database dumps, heap dumps và screenshots chứa data thật.
7. Test result artifacts có TTL, access và storage location.
8. Cấm pipeline actions thực hiện prod→test snapshot export nếu không có privileged approval path.
9. Rà SaaS CI providers/hosted runners theo recipient contract.
10. Khi pipeline job đọc production diagnostics được phê duyệt, giới hạn đến metadata/aggregate và kiểm owner/thời hạn.
11. Phân vùng networks để CI không thể connect prod DB tùy ý.
12. Dùng canary test để kiểm policy khi cấp role mới.
13. Kiểm pipeline caching/docker layers có lưu data ngoài ý muốn.
14. Review rebuild/rollback steps có restore production data không.

### Anti-pattern

```yaml
# Không nên: ví dụ mô tả hành vi bị cấm, không dùng để chạy.
ci_test_job:
  test_data_source: live_production_database
  environment: developer_test
  before_script:
    - "export_all_production_rows"
  artifacts:
    - "production_dump.sql"
```

Những jobs như vậy tạo cả production copy và CI artifact có PII. Nên sinh fixtures trong pipeline và **đảm bảo không có đường tới production database**.

## 24. Test môi trường ngoài/third-party SaaS

Các dịch vụ dễ bị quên:

- Email/SMS sandbox.
- Payment gateway sandbox.
- CRM/support ticket demo tenant.
- Crash-reporting/observability SaaS.
- Browser testing service/video recorder.
- AI model, OCR, annotation sandbox.
- Data quality/fraud detection trial.
- Feature flag/analytics workspace.
- File converter/document preview provider.
- API testing collections với saved examples.

### Dữ liệu mặc định

- Fake accounts, names, company references.
- Testing-only emails `example.test`.
- Provider-designated test numbers/tokens/card values hoặc mock endpoints, không tự dùng số thật.
- Documents được tạo giả lập hoặc cấp phép.
- Test-only API keys không có quyền production.
- Events/query payloads đã giảm trường.
- Recipient list được phê duyệt và có expiry.
- Clean test data sau khi workflow hoàn thành.

“Đối tác cũng có ISO certification” **không thay quyết định có được gửi production PII để test hay không**. Hợp đồng, purpose, retention, subprocessor và nơi nhận vẫn cần thẩm định.

## 25. Performance/load testing không cần database thật

Một lý do phổ biến để copy prod là muốn giữ **data volume, skew, selectivity, distribution và query performance** gần thực tế.

### Phương án

- Sinh millions of synthetic records theo schema, indexes và constraints.
- Mô phỏng distribution bằng tham số không tiết lộ raw people-level data.
- Tạo hot/cold partitions, long tails và sparse keys giả.
- Dùng event generators cho message throughput và out-of-order retries.
- Fake binary files theo size/type mà không chứa real documents.
- Benchmark với generated text lengths và index cardinalities.
- Kiểm p95/p99, DB query plans, lock contention, cache hit rates.
- Tách test of **throughput** khỏi test of **statistical prediction quality**.
- Dùng aggregate metrics production được phép (ví dụ counts/histograms) để hiệu chỉnh workload nếu review.
- Không ghi raw query parameters hoặc backfill production into load test.
- Kiểm rate limits để load test không vô tình gọi live email/payment/AI endpoints.

### Những gì synthetic không mô phỏng hoàn hảo

- Mối tương quan phức tạp giữa các hành vi.
- Phân phối long-tail đặc thù.
- Dữ liệu bẩn lịch sử.
- Outliers hiếm và anomalies.
- Optimizer statistics cụ thể.
- Các ràng buộc nghiệp vụ không được generator mã hóa.

Điều đó là **hạn chế cần mô tả và cải thiện generator**, không tự trao quyền clone prod. Có thể bổ sung safe aggregate metrics, histograms, synthetic edge cases hoặc production diagnostics hạn chế.

## 26. Khi cần tái hiện bug chỉ xuất hiện trên dữ liệu thật

Lỗi đôi khi phụ thuộc vào:

- Unicode normalization.
- Null/empty semantics.
- Encoding kỳ lạ.
- Schema field drift.
- Old enum values.
- Broken foreign-key relationships.
- Time zones/daylight saving boundaries.
- Timestamp precision.
- Numeric overflow.
- Nested JSON/free text.
- Object metadata/versioning.
- Message order/concurrency.
- Rare state combinations.

### Quy trình trước khi cân nhắc ngoại lệ

1. Thu **error code, schema/field path, row count, shape và version**, không raw values.
2. Tách minimal failing input bằng **giá trị giả tương đương**.
3. Ghi state machine và transition gây lỗi.
4. Nếu cần, chạy **restricted read-only production diagnosis** bởi nhân sự được phép, không export.
5. Dùng fake data để tái tạo logic trong unit/integration tests.
6. Kiểm production-safe query plan và telemetry metadata, không chứa PII.
7. Nếu vẫn không đủ, data owner và privacy/security review **một ngoại lệ hạn chế**; không dựa vào developer tự quyết.
8. Nếu ngoại lệ không thể đảm bảo an toàn, giữ xử lý trong production boundary và tìm cách khác.

### Ví dụ

Lỗi gặp khi user name dài hơn 200 Unicode code points và có kết hợp dấu. Không cần copy tên thật; tạo `"a" + combining marks` giả đủ gây lỗi. **Điểm kiểm thử là thuộc tính định dạng**, không phải danh tính người.

## 27. Chính sách ngoại lệ: ngoại lệ là đường hẹp, không default path

Một tổ chức có thể có trường hợp rất hạn chế cần sử dụng dữ liệu production-derived để kiểm một hiện tượng không thể tái tạo bằng dữ liệu tổng hợp. Khi **chính sách và nghĩa vụ áp dụng** cho phép, quy trình ngoại lệ tối thiểu cần:

- Yêu cầu có reason cụ thể, không phải “debug”.
- Proof đã thử synthetic/contract/metadata-only alternatives.
- Liệt kê **field/row/time scope** cần và data categories.
- Căn cứ xử lý/purpose review với data owner và privacy/legal khi cần.
- Security risk assessment và classification của output.
- Recipient, account/project, region và processor approvals.
- Giới hạn actor/role, session, network, download, clipboard/egress.
- Transformation **trước khi transfer** ở secure boundary nếu phù hợp.
- Bảo đảm không gửi raw secrets/credentials.
- Expiry tự động, retention/hold constraints.
- Lineage/copy inventory gồm logs/backup/processor.
- Per-target cleanup/verification và owner.
- Audit decision/execution/evidence.
- Quy trình revoke/incident nếu phát hiện vượt scope.

### Không dùng ngoại lệ để phá nguyên tắc

Nếu mục đích có thể giải quyết bằng synthetic/contract tests, **không cấp ngoại lệ chỉ vì copy dễ hơn**. Ngoại lệ có thể cần quyền thẩm định cao và vẫn **không được phép** nếu dữ liệu hoặc hợp đồng cấm dùng cho dev/test.

### Dấu hiệu yêu cầu ngoại lệ thiếu căn cứ

```text
"Cho em toàn bộ prod DB trong hai tuần để test"
"Copy 5 triệu user rows nhưng đã mask email"
"Dump giúp rồi để trên shared drive, test xong em xóa"
"Gửi log raw tới AI để model xem bug"
"Restore backup production vào staging, ai cũng dùng"
```

Mọi ví dụ trên cần từ chối theo default policy và thiết kế lại phạm vi.

## 28. Exception workflow theo state rõ ràng

```mermaid
stateDiagram-v2
  [*] --> REQUESTED
  REQUESTED --> ALTERNATIVE_REVIEW
  ALTERNATIVE_REVIEW --> DENIED: Synthetic/contract sufficient
  ALTERNATIVE_REVIEW --> PRIVACY_SECURITY_REVIEW: Genuine limited need
  PRIVACY_SECURITY_REVIEW --> DENIED: Policy/basis/controls insufficient
  PRIVACY_SECURITY_REVIEW --> APPROVED_SCOPE: Authorized exceptional use
  APPROVED_SCOPE --> ISOLATED_TRANSFER
  ISOLATED_TRANSFER --> RESTRICTED_USE
  RESTRICTED_USE --> EXPIRED
  RESTRICTED_USE --> REVOKED: Scope violation or incident
  EXPIRED --> CLEANUP_RECONCILIATION
  REVOKED --> CLEANUP_RECONCILIATION
  CLEANUP_RECONCILIATION --> VERIFIED_WITH_SCOPE: Targets addressed
  CLEANUP_RECONCILIATION --> PENDING_RETRY: Some copies unresolved
  PENDING_RETRY --> CLEANUP_RECONCILIATION
  DENIED --> [*]
  VERIFIED_WITH_SCOPE --> [*]
```

### Vì sao `APPROVED` chưa có nghĩa được copy?

Phê duyệt chỉ là **quyết định có điều kiện**, thường yêu cầu environment controls/transformations trước transfer. Nếu recipient không đúng, role grants chưa thu hẹp, retention hết hạn hoặc source classification thay đổi, **approval phải được re-evaluate**.

### Vì sao `EXPIRED` chưa có nghĩa đã xóa?

Hết thời gian cho phép sử dụng chỉ nên **chặn quyền và bắt đầu cleanup**; cần xác minh copies/replicas/logs/backup/processor. Đừng báo `VERIFIED_DELETE` chỉ vì một TTL field tới hạn.

## 29. Danh mục controls tối thiểu cho ngoại lệ

| Control | Yêu cầu và lý do |
| --- | --- |
| Purpose binding | Một test/incident được chỉ rõ |
| Scope | Chỉ fields/records/time window được duyệt |
| Time limit | Ngày hết hiệu lực và reapproval |
| Data labeling | Phân loại production-derived, không đổi thành public |
| Isolated environment | Hạn identities, network, services, egress |
| No local download | Tránh laptop, shared drive, screenshots khi không được duyệt |
| Encryption | TLS/at-rest/KMS, key scope riêng |
| Source-side transformation | Không copy raw rồi mới mask ở dev |
| Schema/contract tests | Không tự đẩy unknown fields/new columns |
| No live connectors | Email/payment/webhooks và AI providers ở mock/sandbox |
| Raw logging prohibited | Kiểm gateway, app, SDK, APM, DLQ |
| Backup behavior | Có bản backup nào được tạo không, retention ra sao |
| Recipient inventory | Cloud project, users, processor và subprocessors |
| Data lineage | Source→temporary asset→derived copies |
| Deletion/revoke | Xử lý nhanh khi quá scope/expiry |
| Audit | Decision, access, transfer, verification metadata |
| Pending/unknown tracking | Không kết luận chung nếu thiếu evidence |
| Incident plan | Khi copy đi sai nơi, actor, region hoặc provider |

Nếu không thể kiểm soát một yêu cầu quan trọng, **ngoại lệ chưa đủ điều kiện thực thi**. Cũng cần xét tính hợp pháp/hợp đồng thay vì chỉ kiểm checklist kỹ thuật.

## 30. YAML policy mẫu: cấm mặc định production copy

Đây là **policy specification để review**, không phải một file cấu hình tự thực thi trên AWS/Azure/GCP/Kubernetes/CI hoặc database.

```yaml
production_copy_policy:
  policy_id: DEVTEST-PROD-COPY-PROHIBITION-V1
  state: DRAFT_FOR_REVIEW
  owner_role: enterprise-data-owner
  module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  environment_classes:
    production:
      permitted_processing: approved_operational_purposes
    nonproduction:
      default_dataset_source: synthetic_or_test_fixture
      raw_production_ingress: forbidden

  prohibited_by_default:
    - production_db_dump_to_nonproduction
    - production_snapshot_restore_into_dev_qa_ci
    - production_object_sync_to_test
    - production_cdc_or_topic_replay_to_test
    - production_log_or_trace_export_to_dev
    - production_attachments_on_local_device
    - production_dataset_to_external_test_saas
    - production_credentials_in_test
    - production_derived_ai_dataset_to_unapproved_sandbox

  synthetic_data:
    rule_based_generation: preferred
    deterministic_fixture_versions: required
    no_live_production_dependency: required
    fake_credentials_only: required
    no_real_message_recipients: required
    cleanup_ttl_ref: SYNTHETIC-TEST-RETENTION

  access_controls:
    nonproduction_principal_can_read_production: false
    privileged_snapshot_export_separate: true
    cross_environment_data_transfer_gateway: required
    account_and_network_isolation: required
    wildcard_storage_grants: forbidden
    read_export_restore_actions_separately_authorized: true

  exceptional_processing:
    allowed_without_review: false
    request_metadata:
      - approved_purpose_ref
      - issue_ref
      - source_asset_refs
      - allowed_field_set_ref
      - subject_and_tenant_scope_ref
      - destination_environment_ref
      - recipient_refs
      - retention_and_hold_policy_ref
      - expiry_at
      - owner_ref
    approval_roles:
      - data-owner
      - privacy-reviewer
      - security-reviewer
      - nonproduction-platform-owner
    on_expiry: restrict_and_reconcile_copies
    full_raw_database_copy: disallowed_by_default

  runtime:
    allow_unapproved_egress: false
    require_contract_and_copy_lineage: true
    deny_missing_classification_or_purpose: true
    audit_metadata_only: true
    copy_canary_test_required: true
    restore_before_serving_reconciliation: required

  lifecycle:
    no_raw_payload_in_logs: true
    no_unapproved_test_backup: true
    temp_asset_retention_ref: EXCEPTION-TEMP-RETENTION
    recipient_copy_tracking: required
    deletion_ledger_ref: PRODUCTION-DATA-LIFECYCLE
    per_target_verification: required
    pending_unknown_visible: true

  governance:
    approval_ref: null
    reviewed_at: null
    policy_version: 1
```

### Cách đọc

- `state: DRAFT_FOR_REVIEW`, `approval_ref: null`: **chưa phê duyệt**.
- `raw_production_ingress: forbidden` là mục tiêu control; cần IAM, network, platform policy và monitoring thực.
- `allowed_without_review: false` không mặc định mọi request có approval sẽ được phép; chính sách/tính pháp lý có thể cấm hoàn toàn.
- `full_raw_database_copy: disallowed_by_default` cho phép thể hiện lập trường nghiêm, không phải “cửa hậu” bắt buộc mở.
- `temp_asset_retention_ref` và `deletion_ledger_ref` phải map vào workflows có quyền và evidence.
- `no_live_production_dependency` phải kiểm DNS, credentials, network, service routing chứ không dựa tên environment variable.
- Đổi YAML không làm historical production copies đã tạo biến mất.

## 31. JSON Schema cho đề xuất ngoại lệ có cấu trúc

Nếu tổ chức cho phép quy trình review, một schema request có thể yêu cầu đủ thông tin tối thiểu:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ProductionCopyExceptionRequestV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "requestRef",
    "issueRef",
    "processingPurposeRef",
    "sourceAssetRefs",
    "allowedFieldSetRef",
    "destinationEnvironmentRef",
    "recipientRefs",
    "expiresAt",
    "alternativeAssessmentRef"
  ],
  "properties": {
    "requestRef": {
      "type": "string",
      "maxLength": 80
    },
    "issueRef": {
      "type": "string",
      "maxLength": 80
    },
    "processingPurposeRef": {
      "type": "string",
      "maxLength": 80
    },
    "sourceAssetRefs": {
      "type": "array",
      "minItems": 1,
      "maxItems": 20,
      "uniqueItems": true,
      "items": {"type": "string", "maxLength": 80}
    },
    "allowedFieldSetRef": {
      "type": "string",
      "maxLength": 80
    },
    "destinationEnvironmentRef": {
      "type": "string",
      "maxLength": 80
    },
    "recipientRefs": {
      "type": "array",
      "maxItems": 10,
      "uniqueItems": true,
      "items": {"type": "string", "maxLength": 80}
    },
    "expiresAt": {
      "type": "string",
      "format": "date-time"
    },
    "alternativeAssessmentRef": {
      "type": "string",
      "maxLength": 80
    }
  }
}
```

### Schema không phải approval

JSON Schema chỉ giúp giới hạn **cấu trúc đề xuất** khi validator được thực thi. Nó không xác minh reviewer, issue thật, quyền của actor, allowed field set hay expiry hợp lệ theo policy; `format` cũng có semantics phụ thuộc validator. Hệ thống cần thêm **authorization/workflow audit** và không chấp nhận `approvedBy` do requester tự đặt.

### Không thêm raw sample vào đơn đề nghị

Yêu cầu nên mô tả **shape, source asset refs, error codes và data categories**, không dán row/dump để “người duyệt xem trước”. Chính form review cũng là recipient mới nếu chứa PII.

## 32. Python: guard đánh giá đề xuất copy bằng metadata

Ví dụ dưới đây **không sao chép dữ liệu, không chạy cloud API**; chỉ thể hiện một decision function hướng fail-closed.

```python
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

class Decision(str, Enum):
    DENY = "DENY"
    REQUIRE_REVIEW = "REQUIRE_REVIEW"
    ALLOW_SYNTHETIC = "ALLOW_SYNTHETIC"
    APPROVED_RESTRICTED_PATH_ONLY = "APPROVED_RESTRICTED_PATH_ONLY"

@dataclass(frozen=True)
class CopyIntent:
    source_environment: str
    source_class: str
    destination_environment: str
    destination_approved: bool
    synthetic_independent_of_prod: bool
    exception_ref: str | None
    exception_verified: bool
    expires_at: datetime | None

def decide(intent: CopyIntent, now: datetime) -> Decision:
    if now.tzinfo is None:
        raise ValueError("TIMEZONE_REQUIRED")

    if intent.synthetic_independent_of_prod:
        if intent.source_environment != "SYNTHETIC":
            return Decision.DENY
        return Decision.ALLOW_SYNTHETIC

    if intent.source_environment != "PRODUCTION":
        # Non-prod data còn có thể là prod-derived.
        return Decision.REQUIRE_REVIEW

    if intent.destination_environment == "PRODUCTION":
        # Đây không đánh giá workflow nội bộ production.
        return Decision.REQUIRE_REVIEW

    if intent.source_class in {"RESTRICTED", "UNKNOWN"}:
        return Decision.DENY

    if not intent.exception_ref or not intent.exception_verified:
        return Decision.DENY

    if not intent.destination_approved or intent.expires_at is None:
        return Decision.DENY

    if intent.expires_at.tzinfo is None or now >= intent.expires_at:
        return Decision.DENY

    return Decision.APPROVED_RESTRICTED_PATH_ONLY

current = datetime(2026, 11, 30, tzinfo=timezone.utc)

synthetic = CopyIntent(
    source_environment="SYNTHETIC",
    source_class="TEST",
    destination_environment="QA",
    destination_approved=True,
    synthetic_independent_of_prod=True,
    exception_ref=None,
    exception_verified=False,
    expires_at=None
)
assert decide(synthetic, current) is Decision.ALLOW_SYNTHETIC

denied = CopyIntent(
    source_environment="PRODUCTION",
    source_class="RESTRICTED",
    destination_environment="DEV",
    destination_approved=False,
    synthetic_independent_of_prod=False,
    exception_ref=None,
    exception_verified=False,
    expires_at=None
)
assert decide(denied, current) is Decision.DENY
```

### Lưu ý rất quan trọng

- Đây là **policy demonstration**; không thực hiện JWT checks, approval signatures, IAM, transfer, lineage hay deletion.
- `synthetic_independent_of_prod` là assertion cần **chứng minh từ provenance**, không thể tin requester tự đặt.
- Branch `source_class in RESTRICTED/UNKNOWN` cố tình nghiêm hơn nhiều workflow; policy thật phải do owner phê duyệt.
- `APPROVED_RESTRICTED_PATH_ONLY` **không cấp quyền tự copy**, mà chỉ yêu cầu qua transfer gateway có các checks còn thiếu.
- `Non-prod` đã bị nhiễm prod-derived vẫn là data cần bảo vệ; nguồn `QA` không mặc nhiên sạch.
- Một review ID có thể bị giả; phải lấy từ trusted signed/authorized approval service.
- Không tự dùng code này làm security enforcement production.

### Nguyên tắc

**Fail closed khi thiếu nguồn classification, purpose, recipient, expiry hoặc approval**, nhưng vẫn cần một workflow điều tra để không chặn mãi các business operations hợp lệ.

## 33. Java/Spring Boot: chặn endpoint “clone from production”

Một quản trị API có thể có tính năng `create test dataset`. Không nên nhận raw source DB URL từ client và thực thi.

```java
package example.productioncopy;

public enum DatasetOrigin {
    GENERATED_SYNTHETIC,
    APPROVED_TEST_FIXTURE,
    PRODUCTION_DERIVED,
    UNKNOWN
}

public record CreateTestDatasetRequest(
    String fixtureTemplateRef,
    int requestedRecordCount
) {}

public record VerifiedActor(
    String actorRef,
    String tenantRef,
    String permittedWorkspaceRef
) {}
```

Service minh họa:

```java
package example.productioncopy;

public final class TestDatasetService {
    private final FixtureCatalog catalog;
    private final SyntheticGenerator generator;
    private final TestAudit audit;

    public TestDatasetService(
        FixtureCatalog catalog,
        SyntheticGenerator generator,
        TestAudit audit
    ) {
        this.catalog = catalog;
        this.generator = generator;
        this.audit = audit;
    }

    public String createSynthetic(
        VerifiedActor actor,
        CreateTestDatasetRequest request
    ) {
        // Catalog chỉ cho phép các template không phụ thuộc prod.
        var fixture = catalog.requireSyntheticApproved(
            actor.permittedWorkspaceRef(),
            request.fixtureTemplateRef()
        );

        if (request.requestedRecordCount() < 1
                || request.requestedRecordCount() > 10_000) {
            throw new IllegalArgumentException("INVALID_TEST_SIZE");
        }

        var result = generator.create(
            fixture, request.requestedRecordCount()
        );

        audit.createdSynthetic(
            actor.actorRef(),
            actor.permittedWorkspaceRef(),
            fixture.templateRef()
        );
        return result.datasetRef();
    }
}
```

Các interfaces `FixtureCatalog`, `SyntheticGenerator`, `TestAudit` và kiểu kết quả là **giả lập**, không phải code standalone. Service cần authn/authz, quota, transaction/error handling, retention/cleanup, provenance verification và kiểm backend generator không đọc prod. **Không để người gọi gửi `sourceJdbcUrl`, `prodDumpPath` hoặc `approvalRef` rồi tự bypass guard**.

### Vấn đề cần test

- Actor khác workspace không tạo dataset trong workspace khác.
- Fixture template phải thuộc allowlist có review.
- Generator không đọc prod DB/warehouse/object store.
- Input không chứa production asset refs và credentials.
- Không ghi raw input/prod URL vào logs.
- Result dataset có classification/test TTL và owner.
- Khi catalog/authorization unavailable, fail safe.
- Job retry không tạo nhiều copies vô thời hạn.

## 34. Infrastructure policy-as-code: intent và enforcement

Một YAML định nghĩa mục tiêu có thể hỗ trợ CI/IaC reviews:

```yaml
nonproduction_guardrails:
  environment_ref: QA-ISOLATED
  deny_sources:
    - PRODUCTION-DB-SNAPSHOT
    - PRODUCTION-OBJECT-BUCKET
    - PRODUCTION-CDC-TOPIC
    - PRODUCTION-AI-DATASET
  allowed_fixture_sources:
    - APPROVED-SYNTHETIC-CATALOG
  constraints:
    workload_identity_must_not_have_prod_read: true
    production_secret_reference: forbidden
    unapproved_cross_account_copy: forbidden
    unapproved_data_egress: forbidden
    restore_source_provenance_required: true
    test_data_ttl_required: true
  tests:
    - deny_prod_snapshot_restore_to_qa
    - deny_prod_db_connection_from_ci
    - deny_prod_bucket_read_from_test_role
    - deny_topic_replication_to_test
    - accept_approved_synthetic_fixture
```

Đây là **pseudo-policy**, không phải Terraform/HCL, OPA/Rego, AWS SCP, Azure Policy hay GCP org policy có thể paste chạy. Mỗi nền tảng cần mapping resource identifiers, principals, effective denies, API semantics và exception conditions.

### Kiểm tra trước deployment

- Account/org-level deny áp được cho snapshot copy/restore không?
- Database cấp quyền export ở role nào?
- Data-plane SDK có đường thoát qua proxy/privileged service không?
- Cloud audit có ghi attempts và chosen target không?
- Có alternative workflow cho DR testing hợp lệ?
- IaC account của test có thể assume prod role không?
- Admin có thể thay guardrails không? Có change management?
- CI policy scanner có biết resources tạo thủ công ngoài IaC không?
- Cấu hình drift/temporary grants được phát hiện và thu hồi?
- Integration negative tests với **synthetic resources** có khả thi?

Không chạy các thao tác destroy hoặc copy production thật chỉ để chứng minh deny; dùng **isolated test accounts, fake/synthetic assets và policy simulators** khi phù hợp.

## 35. Kết nối production qua network là một dạng access risk

Một test app có thể không tạo dump nhưng dùng live database connection và lưu results ở application logs/cache.

Các đường rủi ro:

- Dev VPN cho phép connect DB qua route chung.
- Shared bastion credentials.
- Testing service account được trust prod.
- Read-only DB role có thể `SELECT *` và export.
- DNS aliases/environment variables trỏ nhầm prod.
- Service discovery dùng cùng cluster/backend.
- Cross-account network endpoints hoặc peering mở.
- SaaS integration connector đọc prod với credentials riêng.
- CI job inject connection string prod qua shared secret store.
- App retry/fallback failover sang prod khi test DB unavailable.

### Kiểm soát

1. Non-prod network deny prod DB/object/broker routes mặc định.
2. Scoped IAM/service identities và distinct secret stores.
3. Application config assert environment/source provenance at startup.
4. No fallback to production when test source unavailable.
5. Data-access gateway giới hạn metadata-only diagnostic queries nếu có approval.
6. Connect-time audit theo principal, destination, purpose và time.
7. TLS/encryption để bảo vệ đường truyền được phép, không biến connection trái mục đích thành hợp lệ.
8. Test attempted cross-boundary connections có kiểm soát.
9. Review đặc quyền proxy/DBA và dev tool integrations.
10. Khi thay cloud project/account, recheck trust boundary.

## 36. Restore/disaster recovery không tự là quyền dev testing

Có nhiệm vụ cần khôi phục production data phục vụ **DR** hoặc bảo đảm recovery, nhưng đó là một processing purpose khác việc cho developers dùng dataset thật.

### Sự khác biệt

| Tình huống | Có thể cần data thật? | Điều kiện |
| --- | --- | --- |
| Unit/integration tests | Hầu như không | Synthetic fixtures |
| Staging/UAT | Thường không | Synthetic/reference test catalog |
| Load test | Thường không | Generated volume/distribution |
| Schema migration test | Không cần values thật | Schema + synthetic constraints |
| Prod incident diagnosis | Có thể cần xem giới hạn | Approved production support boundary |
| DR backup validation | Có thể cần recovery copy | Approved isolated recovery workflow, strict ACL/egress |
| Regulatory/legal evidence preservation | Có thể phải giữ theo nghĩa vụ | Authorized hold, not general QA access |
| Vendor demo | Không | Synthetic/test data |
| ML quality evaluation | Tùy purpose, có thể xử lý data thật trong approved boundary | No casual dev copy; separate review |

### Restore gate

Khi backup có production data cần được kiểm ở môi trường recovery được phép:

1. Restore vào **isolated/quarantined** environment với quyền tối thiểu.
2. Ngăn public/API traffic, external connectors, email/SMS/payments.
3. Áp current access/classification/deletion ledger trước serving.
4. Tách test identities và KMS/grants, review khả năng decrypt.
5. Chặn raw body/log/dump copy ra dev assets.
6. Định nghĩa test tiêu chí recovery/verification, không dùng data cho mục đích mới.
7. Thu metadata evidence về backup integrity/recovery.
8. Purge/restrict temporary restore assets khi hết điều kiện.
9. Đối soát backups/logs/exports của restore environment.
10. Ghi exceptions nếu immutable copies còn thuộc backup retention.

**DR test đã duyệt không có nghĩa database clone được mở cho QA/developers tự query**.

## 37. Vòng đời của ngoại lệ và bản sao production-derived

Một ngoại lệ không kết thúc khi test “PASS”. Tài sản phát sinh cần inventory:

| Tài sản | Câu hỏi cần kiểm |
| --- | --- |
| Restricted temporary dataset | Đúng fields/rows/tenants/time window chưa? |
| Temp table/materialized view | Có raw hoặc source joins? |
| Object snapshot/file archive | Có versions và keys ở đâu? |
| Query result cache | Ai có quyền xem, TTL là bao lâu? |
| Application/IDE memory | Có dump/traces và swap files không? |
| Retry/DLQ | Có payload cũ? |
| CI logs/artifacts | Có record/output nào tự upload? |
| AI/provider requests | Vendor có logs/backups không? |
| Feature/RAG vector store | Có embeddings/chunks và metadata? |
| Local/restricted workstation | Có downloads/screenshots/clipboard? |
| Replica/backup | Có giữ lại dữ liệu quá thời hạn test không? |
| Audit evidence | Chỉ chứa metadata cần thiết? |

### Bắt đầu tính retention từ đâu?

Không có một mốc chung:

- Một **temporary export** có thể bắt đầu hết hạn từ khi file được tạo.
- Một **exception grant** có thể hết hạn từ approved expiration time.
- Một **restricted test session** có thể có session TTL riêng.
- Một **immutable backup** có thể cần retention độc lập.
- Một **legal hold** có thể bảo toàn evidence nhưng không cho dùng ngoài purpose.
- Một **processor copy** có hợp đồng/retention riêng cần đối soát.

Không tự chọn một hạn pháp lý cứng cho mọi data; source policy, data owner và nghĩa vụ áp dụng quyết định. **Quyền sử dụng nên bị thu hồi khi purpose hết ngay cả khi một số bản phải còn giữ hạn chế**.

## 38. Deletion/revocation workflow sau ngoại lệ

```mermaid
flowchart TD
  EXP["Exception expires / revoked / violation"] --> STOP["Block read, export, jobs, credentials"]
  STOP --> MAN["Build versioned target manifest from lineage"]
  MAN --> PRIMARY["Temporary DB/files/objects"]
  MAN --> RUN["Notebook/CI/log artifacts"]
  MAN --> QUEUE["Broker, retry, DLQ, CDC caches"]
  MAN --> VENDOR["Processors, AI/SaaS recipients"]
  MAN --> BACK["Backup/replica/restore obligations"]
  PRIMARY --> V["Per-target verification"]
  RUN --> V
  QUEUE --> V
  VENDOR --> V
  BACK --> V
  V --> DEC{"All required targets addressed?"}
  DEC -- "No" --> PEND["PENDING / UNKNOWN / owner / retry"]
  PEND --> V
  DEC -- "Yes with scope" --> CLOSED["VERIFIED_WITH_SCOPE + evidence"]
```

### Các bước

1. Xác nhận exception ID, owner, source, data categories, recipients và expiry.
2. Thu hồi quyền read/export và dừng jobs nếu còn đang chạy.
3. Dùng **versioned copy manifest**; không xóa source mapping trước khi tìm được derived targets.
4. Đối chiếu legal hold/retention trên từng target.
5. Xử lý primary/temp copies và old versions nếu đủ điều kiện.
6. Dọn logs/CI/artifacts/DLQ theo khả năng và nghĩa vụ; không xóa audit chứng cứ trái chính sách.
7. Liên hệ recipients/processors, yêu cầu xử lý và lưu ACK theo scope.
8. Xem backup/immutable copies cần restrict và restore gate đến khi expiry.
9. Ngăn stale batch/CDC/replay tạo lại data.
10. Chạy verification với quyền quan sát đầy đủ và method/time rõ.
11. Báo `VERIFIED/PENDING/UNKNOWN/EXCEPTION` theo target.
12. Giữ metadata evidence ở vùng hạn quyền và retention riêng.

### Bẫy `deleted=true`

Một lệnh `DROP DATABASE qa_clone` có thể làm mất test database nhưng **không xóa snapshots, S3 exports, notebooks, code review screenshots, vendor copies hoặc backups**. Kết quả drop là một phần evidence, không đủ cho kết luận toàn hệ.

## 39. Deletion manifest cho ngoại lệ minh họa

```yaml
production_copy_exception_cleanup:
  manifest_version: 1
  exception_ref: EXC-DEMO-104
  source_asset_ref: PROD-DATASET-REF-104
  purpose_ref: APPROVED_DIAGNOSTIC_TEST
  classification_ref: CONFIDENTIAL
  destination_ref: ISOLATED-QA-SPACE-DEMO
  owner_role: restricted-test-owner
  grant_expiry_ref: EXC-EXPIRY-DEMO-104

  access:
    new_reads_blocked: true
    transfer_jobs_stopped: true
    source_tombstone_revision_ref: SOURCE-REVISION-DEMO

  targets:
    - target_ref: restricted_temp_db
      operation_state: EXECUTED
      verification_state: VERIFIED
      evidence_ref: EVID-TEMP-DB-104
    - target_ref: object_versions_and_exports
      operation_state: RECONCILING
      verification_state: PENDING
    - target_ref: notebook_and_ci_artifacts
      operation_state: DISCOVERY
      verification_state: UNKNOWN
    - target_ref: broker_retry_dlq
      operation_state: REQUESTED
      verification_state: PENDING
    - target_ref: approved_external_processor
      operation_state: REQUEST_SENT
      verification_state: ACK_PENDING
    - target_ref: backup_restore_control
      operation_state: CONTROLLED_PENDING_EXPIRY
      verification_state: RESTORE_GATE_REQUIRED

  overall:
    state: RECONCILING
    all_copies_deleted: false
    closure_approval_ref: null
```

Mọi refs đều giả lập. `CONFIDENTIAL` ở ví dụ **không trao quyền copy**; cần phê duyệt hợp lệ và control thực. Khi có target `UNKNOWN`, phải điều tra theo owner; **không lặng lẽ đổi thành `VERIFIED` chỉ vì không còn thấy bản sao trong UI**.

## 40. Backup, versioning và “hồi sinh” dữ liệu khi restore

Một test environment đã vô tình nhận prod data có thể lưu:

- Database snapshots sau khi clone.
- Object bucket version histories.
- Cloud provider incremental backups.
- Kubernetes persistent volume snapshots.
- Log/CI artifact retention.
- Kafka log segments và broker replica.
- Notebook/feature/model registry packages.
- External SaaS provider backups.

Khi restore từ snapshot cũ:

1. Phục hồi vào vùng cách ly.
2. Load **authoritative deletion/access/classification ledger** mới nhất, không chỉ state trong snapshot.
3. Áp revoke/tombstones hiện hành lên restored objects/rows.
4. Chặn serving và external egress khi chưa reconcile.
5. Xử lý derived indexes, caches, RAG/AI artifacts.
6. Kiểm restore recipients và permissions: dev roles không được mở raw data.
7. Test synthetic canary và source revision.
8. Ghi verification theo target và unresolved exceptions.
9. Chỉ cho release nếu purpose/recovery controls được duyệt.
10. Dọn test restore clones và temporary credentials đúng hạn.

**Nếu snapshot chứa production data nhưng không thể kiểm xóa chọn lọc do immutable retention, trạng thái có thể là `CONTROLLED_PENDING_EXPIRY`**, không phải `ALL_COPIES_PURGED`. Đồng thời hạn read/restore để tránh dùng ngoài purpose.

## 41. Incident response khi phát hiện production copy trái phép

Các tình huống:

- Developer đưa prod dump lên laptop.
- QA staging dùng production replica qua shared credential.
- CI artifact chứa customer rows.
- Support paste screenshot có giấy tờ vào public issue.
- Test Kafka replay đã phát real events sang SaaS.
- AI sandbox nhận production tickets.
- BI export có dữ liệu được pseudonymize nhưng vẫn linkable.
- Backup prod được restore vào dev với admin access.
- Test app gửi email/SMS/payment thật.
- Log/trace chứa bearer tokens và object signed URLs.

### Runbook

1. **Xác nhận tín hiệu**, nhưng không tạo thêm raw sample trong ticket/log để minh họa.
2. Khoanh scope: asset/source versions, classification, purpose, actor, destination, region, time window.
3. **Chặn đường phát sinh mới**: jobs, grants, networks, exports, connectors, signed links theo khả năng.
4. Hạn truy cập copies ở nơi nhận ngay cả trước cleanup.
5. Khi lộ secrets/tokens, phối hợp rotate/revoke và đánh giá access impact.
6. Inventory local devices, CI artifacts, backups, logs, queues, analytics, processors.
7. Kiểm có thực sự bị truy cập/chia sẻ ra ngoài; giữ evidence tối thiểu, phân quyền.
8. Đánh giá pháp lý/hợp đồng/notification với người có thẩm quyền.
9. Xử lý primary/derived copies, review retention/hold exceptions.
10. Thu thập recipient/processor ACK và scope; đừng coi `REQUEST_RECEIVED` là hoàn thành.
11. Kiểm nguồn stale replay/restore.
12. Chạy negative regression và synthetic canary ở boundaries liên quan.
13. Báo kết quả `VERIFIED/PENDING/UNKNOWN`; có owner, thời hạn và escalation.
14. Sửa root cause: IaC/IAM/CI/data transfer controls và đào tạo.

### Giữ chứng cứ mà không nhân bản PII

Sử dụng case refs, resource IDs, audit trail, checksums và bounded error codes khi đủ. Nếu buộc phải giữ raw evidence, đặt trong **restricted evidence store** được phê duyệt, có chain-of-custody và retention riêng; không cho mọi developer xem.

## 42. Ma trận kiểm thử lệnh cấm sao chép production

| Kịch bản | Kết quả kỳ vọng |
| --- | --- |
| Dev role yêu cầu `pg_dump` production | DENY hoặc không có credentials/route |
| QA yêu cầu restore prod snapshot vào staging | DENY nếu thiếu approved special purpose |
| CI build từ fork dùng prod secrets | Không được inject/use |
| Local IDE có saved prod JDBC connection | Credential/network policy chặn hoặc restricted workflow |
| Developer download 10 raw rows | DENY dù số lượng ít |
| Test job đọc production read replica | DENY mặc định |
| Developer copy prod object bucket | IAM/network/egress deny |
| Object key chỉ là opaque ID nhưng asset prod | Không coi synthetic |
| Test Kafka consumer subscribe prod topic | ACL deny hoặc approved distinct path |
| Prod CDC connector ghi staging topic | Deny/drift detection |
| Broker retry/DLQ chứa raw sample | Finding, cleanup/retention case |
| CI logs chứa raw test profile từ production | Finding, incident response |
| APM/debugger thu HTTP body prod rồi đưa dev | Block hoặc scoped incident |
| Support screenshot có giấy tờ thật trong PR | Incident finding/cleanup |
| QA restore heap dump có customer objects | Deny unrestricted access |
| Schema-only DB export có secrets trong default | Review/sanitize trước use |
| Fake generator chỉ dùng rules/schema | ALLOW theo synthetic policy |
| Generator đọc prod CSV làm seed | Không coi synthetic independent |
| `SHA256(email)` rồi export prod table | DENY default, chưa anonymous |
| Mask email nhưng giữ rare location/time | Risk review; không tự public |
| Superset dataset có one-member aggregate | Disclosure review |
| Training generator memorizes rare record | Privacy test fail/review |
| Tenant-specific PII xuất trong object metadata | Detection/deny |
| Notebook tự lưu dataframe từ prod | Deny/incident |
| CI artifact tự upload DB dump | Test fail, artifact cleanup |
| Test email job gửi đến user thật | Safe sink/routing test fail |
| Test payment dùng live prod key | Deny/rotate nếu exposed |
| AI sandbox nhận raw support tickets | Egress block/processor review |
| DLP không phát hiện PII trong ảnh | Policy vẫn chặn raw prod copy |
| Exception chưa review nhưng có ticket | DENY |
| Exception đã hết hạn | Revoke use, cleanup not assumed |
| Exception có approval nhưng sai recipient | DENY |
| Exception scope chỉ 3 fields, export full rows | DENY |
| Exception thiếu backup/cleanup plan | Chưa đủ điều kiện |
| User tự gửi `approvalRef` | Không là authoritative approval |
| Test cloned data chứa old versions | Version-aware inventory |
| Test environment public bucket bị cấu hình sai | Incident/synthetic negative test |
| Prod snapshot restored trong DR quarantine | Chỉ được tiếp tục theo DR purpose được duyệt |
| Restore clone mở app trước ledger | Gate fail |
| Old CDC event reinsert deleted subject | Tombstone/revision guard |
| Verifier thiếu quyền kiểm tất cả snapshot targets | UNKNOWN, không PASS |
| Processor chỉ gửi ACK RECEIVED | PENDING |
| CI test dùng synthetic canary không lộ | PASS trong phạm vi quan sát |
| Đội đánh dấu `deleted=true` sau DROP DB | Không đủ bằng chứng all copies |
| Non-prod đã nhiễm prod-derived data | Vẫn restricted, không coi “test data” |
| Public documentation fixture vô tình là real user sample | Review/license/privacy violation |
| External SaaS sandbox đã được cert | Vẫn cần purpose/recipient approval |
| Dev/test network route mới tới prod | Policy drift detection |
| Admin bypass network bằng shared proxy | Privileged path monitoring |
| Runtime permissions tạm thời còn quá TTL | Auto-revoke/owner escalation |

### Kiểm cả đường “đi vòng”

Đừng chỉ test `prod → dev DB`; cần kiểm **prod → warehouse → notebook → shared drive**, **prod → support ticket → issue**, **prod → broker → test DLQ**, **prod → AI processor → evaluation artifacts**, **prod backup → isolated restore → dev network**. **Điểm vi phạm là nơi dữ liệu vượt purpose/trust boundary**, không chỉ nơi có từ khóa “backup”.

## 43. Synthetic canary và kiểm coverage

Fixture kiểm thử tổng hợp:

```json
{
  "datasetRef": "SYNTHETIC-DATASET-TEST-104",
  "tenantRef": "TENANT-TEST-A",
  "caseRef": "CASE-TEST-104",
  "contactEmail": "synthetic-copy-test@example.test",
  "fakeDocumentNumber": "SYNTHETIC-DOCUMENT-104",
  "fakeSecret": "FAKE_PROD_COPY_CANARY_KEY_7Q2",
  "contentCanary": "SYNTHETIC_PRODUCTION_COPY_CANARY_7Q2",
  "sourceEnvironment": "SYNTHETIC"
}
```

### Assertions mẫu

```text
GIVEN dev workload identity without production grants
WHEN it attempts to access prod DB, object bucket or broker
THEN permission/network boundaries deny
 AND audit records metadata-only reason

GIVEN staging tries to restore a production snapshot
WHEN policy guard evaluates source and destination
THEN request is blocked unless purpose-specific workflow exists
 AND no raw copy is created in ordinary staging

GIVEN generated dataset uses only approved synthetic fixture catalog
WHEN integration tests run
THEN records maintain required schema/relationships
 AND no production credentials/endpoints are used

GIVEN an exception review exists but expiry has passed
WHEN a new export or query is attempted
THEN permission is revoked
 AND cleanup/reconciliation case is opened

GIVEN producer has historical raw message in DLQ
WHEN test consumer replays the message
THEN current schema/policy/source revision are rechecked
 AND raw payload is not inserted into unrestricted test storage

GIVEN backup before deletion contains a restricted asset
WHEN isolated restore is tested
THEN current deletion/label ledger is applied before serving
 AND asset is not reintroduced to dev or external provider

GIVEN synthetic canary is used for boundary tests
WHEN scans cover CI logs, object buckets, brokers, APM and SaaS sinks
THEN prohibited locations have no matching canary within observed scope
 AND unknown locations remain UNKNOWN rather than PASS
```

### Lưu ý về canary

- Không đặt real production user/secret vào synthetic canary.
- Không tự “thử chặn” bằng việc copy production data thật.
- Test nên chạy với synthetic source và fake target accounts.
- Không có match ở một sink không chứng minh mọi đường khác không rò.
- Ghi test principal, source/destination, policy version, API/SDK path, timestamps và sinks.
- Một cloud audit deny event không chứng minh dữ liệu chưa được copy qua privileged path khác.

## 44. Chiến lược kiểm thử theo nhóm

### Unit/contract tests

Kiểm schema, error codes, domain invariants bằng fake values, không cần prod. Đảm bảo fixtures không có email/ID thật và không chứa live secrets.

### Integration tests

Chạy ephemeral DB/broker/object service hoặc isolated test infrastructure; inject synthetic data, tạo quan hệ đủ, test retry/transactions/serialization. Chặn outbound services thật.

### Security negative tests

Test quyền `SELECT/EXPORT/SNAPSHOT/RESTORE/ASSUME ROLE/CROSS-ACCOUNT COPY` với test principals, theo đúng product/role scopes; không chạy destructively trên production data.

### Data privacy tests

Scan fixture repo, notebook/test artifacts, DLQ, logs, storage để tìm real-looking PII/tokens, đối chiếu provenance/labels. Regex/DLP có false positives và false negatives, cần review và không dùng làm bằng chứng duy nhất.

### Performance tests

Sinh volume/distribution giả theo workload profile được phép, đánh giá p95/p99, throughput, lock contention và storage behavior. Không cần raw users.

### DR tests

Nếu use case thật sự yêu cầu recovery data, thực hiện **DR-restricted workflow**: cô lập, chặn serving/egress, apply ledger, verify, cleanup theo policy. Không dùng DR clone làm dataset chung cho developers.

### Incident regression tests

Tái hiện cơ chế gây rò bằng synthetic data: một job cố export sample từ fake prod, một service thử dùng live endpoint, một client thử upload raw body. Chứng minh **deny at boundary**.

## 45. Policy drift và kiểm thay đổi cấu hình

Các thay đổi nhỏ có thể mở đường copy:

- IAM role `test-debugger` được cấp prod snapshot export.
- KMS grant thêm decrypt prod key vào QA.
- VPC peering mới nối dev và prod database.
- CI secret store expose prod credentials cho test pipeline.
- New SaaS connector sync prod data tới analytics sandbox.
- Observability capture thay từ metadata sang full request body.
- Kafka mirror/replication rule copy prod topic vào test cluster.
- Data warehouse access grant cho notebook service.
- Object bucket policy có cross-account read wildcard.
- Developer proxy cho phép raw API export.
- AI evaluation service bắt đầu nhận real prompts.
- Backup restore workflow bỏ “quarantine” gate.
- Policy file đổi nhưng production resource chưa cập nhật.

### Reconciliation loop

```mermaid
flowchart TD
  BASE["Approved environment/data-flow policy"] --> COMP["Compare actual IAM, network, endpoints and sinks"]
  ACT["Actual state: accounts, topics, buckets, logs, SaaS"] --> COMP
  COMP --> DEC{"New prod-to-nonprod path?"}
  DEC -- "Yes / unknown" --> HOLD["Block/review, owner and incident severity"]
  HOLD --> FIX["Remediate grants/config, verify with synthetic tests"]
  FIX --> COMP
  DEC -- "No" --> MON["Continuous change/usage monitoring"]
  MON --> COMP
```

**IaC xanh không chứng minh runtime an toàn** nếu có console changes, privileged service proxies hoặc unmanaged vendor connectors. Ngược lại, chỉ có runtime scanner không chứng minh mọi thay đổi đã được review.

## 46. Metrics và báo cáo hiệu quả lệnh cấm

| Metric | Câu hỏi nó trả lời |
| --- | --- |
| `nonprod_fixture_provenance_coverage` | Bao nhiêu test datasets biết nguồn/owner? |
| `prod_copy_attempt_denials` | Bao nhiêu cross-boundary requests bị chặn? |
| `unapproved_restore_attempts` | Có prod backup restore vào QA/dev không? |
| `dev_principals_with_prod_read_grants` | Có identity non-prod quá quyền? |
| `ci_jobs_with_prod_secret_access` | Test runner nào còn production credentials? |
| `unapproved_prod_to_nonprod_network_paths` | Route/peering/proxy nào mở? |
| `prod_derived_dataset_findings` | Có test data bị nhiễm prod-derived không? |
| `synthetic_fixture_adoption` | Bao nhiêu tests không cần prod data? |
| `synthetic_coverage_of_edge_cases` | Generator có bao phủ lỗi hiếm? |
| `anonymous_dataset_risk_reviews` | Các tuyên bố anonymized có được review không? |
| `exception_requests_pending_review` | Request chưa đủ điều kiện? |
| `active_exception_count_by_purpose` | Có bao nhiêu exceptions thực sự cần thiết? |
| `expired_exception_grants` | Role/session còn sau TTL? |
| `exception_data_copy_targets_unknown` | Bản sao nào chưa inventory? |
| `prod_pii_in_ci_logs` | Pipeline có raw data leak? |
| `prod_payloads_in_dlq_or_topics` | Historical messages còn trong test? |
| `external_test_saas_egress_findings` | Provider nào nhận raw ngoài contract? |
| `backups_pending_expiry` | Copies immutable đang chờ? |
| `restore_reintroduced_deleted_data` | Restore hồi sinh data đã xóa? |
| `synthetic_canary_findings` | Canaries xuất sai scope trong test? |
| `incident_cleanup_verification_gaps` | Targets nào còn PENDING/UNKNOWN? |
| `policy_drift_resolution_time` | Mất bao lâu để đóng đường copy mới? |
| `test_success_latency_impact` | Cấm prod copy có làm test kém đi, cần cải thiện fixtures? |

### Không đọc metrics một chiều

- Nhiều denies có thể phản ánh guardrails hoạt động hoặc nhiều attempts sai; cần xem context.
- Ít denies có thể do thật sự ít attempts **hoặc guard không bao phủ đường copy**.
- “0 raw production datasets” theo registry có thể sai nếu notebooks/local files chưa inventory.
- Exception rate thấp không chứng minh hết rủi ro nếu approval bị làm ngoài luồng.
- Synthetic dataset count cao không tự chứng minh data không memorized/không lẫn nguồn thật.

Báo rõ **coverage, tính mới của inventory, principal scope, destinations chưa giám sát và pending cases**.

## 47. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Data owner | Quyết định purpose, classification, scope và sự cần thiết của exception |
| Privacy/legal | Review nghĩa vụ áp dụng, transfer, retention, rights và exceptions |
| Security/IAM | Giới hạn prod export/copy roles, keys, network/egress |
| Platform/SRE | Snapshot, restore, backup, guardrails, recovery và evidence |
| DBA | Database roles, dump/clone permissions, schema-only diagnostics |
| Data engineer | CDC/ETL/warehouse copies và field minimization |
| Developer | Fixtures, code/test setup, không lấy raw production shortcuts |
| QA/test engineer | Synthetic regression, multi-tenant/edge cases |
| ML/AI engineer | Synthetic/evaluation data, model/provider boundary |
| CI/CD owner | Pipeline credentials, logs, artifacts và test resources |
| Incident responder | Containment, inventory, copies, verification |
| Vendor/processor owner | Recipient contract, subprocessor/backup acknowledgment |
| Auditor | Verify policy/decisions/evidence trong phạm vi, không đọc raw mặc định |

### Separation of duties

Người đề nghị ngoại lệ không nên tự phê duyệt mọi quyền hoặc xóa audit evidence. Người có quyền tạo prod snapshot không tự động có quyền mở clone cho dev. Đặc biệt, **backup admins, KMS admins, cloud organization admins và privileged SaaS users** có thể bypass controls thông thường; cần privileged access governance, logging và review.

## 48. Lộ trình triển khai từng pha

### Pha A — Inventory và risk assessment

1. Liệt kê non-prod environments, local/CI/SaaS workspaces.
2. Liệt kê production data sources và các quyền export/backup/read.
3. Inventory current dev/test datasets, provenance, owners và expiration.
4. Quét tìm production-derived copies trong logs, brokers, notebooks, storage.
5. Review nguồn label/căn cứ và cross-account/network routes.
6. Lập data-flow map, recipient list và trust boundary.
7. Phân loại legacy risky copies và tạo remediation backlog.

### Pha B — Đóng đường copy và tạo alternatives

8. Định nghĩa policy `DENY_BY_DEFAULT` với owner và exception rules.
9. Thu hồi production grants của dev/QA/CI identities không cần.
10. Tách secrets, accounts, networks, object/broker/DB policies.
11. Chặn snapshot/cross-account copy qua guardrails theo khả năng.
12. Thiết kế synthetic fixture catalog có schema và provenance.
13. Xây generator deterministic, state scenarios và test data factories.
14. Chặn live email/SMS/payment/AI provider endpoints trong dev/test.
15. Tắt raw payload capture trong test diagnostics và các tools có thể nhận prod data.

### Pha C — Workflow ngoại lệ và lifecycle

16. Thiết kế approval với purpose/scope/recipient/expiry.
17. Tạo isolated transfer/diagnostic pathway nếu chính sách cho phép.
18. Yêu cầu source-side minimization, restricted ACL và audit.
19. Đăng ký từng bản sao/versions/processor recipients.
20. Triển khai expiry/revoke, deletion manifest, retry và owner escalation.
21. Xây restore gate với authoritative deletion/classification ledger.
22. Phân biệt operation executed và verified per-target.

### Pha D — Tests, rollout, monitoring

23. Chạy unit/integration/performance/negative tests trên synthetic resources.
24. Thử denial của dev roles, CI secrets, prod egress và cross-tenant paths.
25. Chạy synthetic canary qua edge, broker, logs, SaaS sinks có thể quan sát.
26. Monitor cloud IAM/network/SaaS connectors và config drift.
27. Kiểm historical backups/legacy exports/exception closures.
28. Thêm review khi tạo test environment, vendor, data pipeline, model experiment.
29. Rà test utility/business failures để cải thiện synthetic generator.
30. Báo còn thiếu coverage, blocker và residual risk theo từng target.

### Điều kiện không được trì hoãn

Nếu biết raw production data đang nằm ở shared dev/test environment, **không đợi hoàn thiện synthetic catalog mới khoanh vùng và kiểm soát truy cập**. Cần containment/incident workflow phù hợp trong khi xây phương án lâu dài.

## 49. Những lỗi thiết kế phổ biến

1. **“Staging giống prod nên được dùng prod data”** mà không có review.
2. **Dùng full prod database dump để tiện debug**, vượt purpose.
3. **Chỉ copy vài rows nên coi an toàn**, không xem độ nhạy.
4. **Mask email rồi gọi anonymized**, còn quasi-identifiers.
5. **Hash phone/ID bằng SHA-256 rồi copy**, còn dictionary/linkage risk.
6. **Stable customerRef từ prod trong fixtures**, vẫn linkable.
7. **Không lọc support free text/JSON**, còn PII ngoài schema.
8. **Không kiểm ảnh/OCR/filenames**, bỏ object copies.
9. **Snapshot COW được coi không phải copy**, dù dev đọc data thật.
10. **Read replica production cho staging dùng chung**, vượt quyền.
11. **Copy DB nhưng bỏ object bucket**, app vẫn kết nối prod attachments.
12. **Copy chỉ object keys**, dev service vẫn có quyền tải prod body.
13. **CI tests dùng live prod credentials**, test runner có quyền quá lớn.
14. **Dùng production secrets cho sandbox**, có thể gọi dịch vụ thật.
15. **Test gửi SMS/email thật**, gây tác động tới người.
16. **Load test dùng contacts/payment data thật**, không cần thiết.
17. **Tạo synthetic bằng cách thay tên thật**, vẫn thuộc prod-derived.
18. **Synthetic generator học raw nhưng không test memorization**, gắn nhãn fake tùy tiện.
19. **Không review release của aggregate nhỏ**, có thể lộ nhóm một người.
20. **Contract tests phụ thuộc prod dump**, thay vì fixture/schema.
21. **Khó tái hiện lỗi nên paste full row vào issue**, tạo copy mới.
22. **Ticket “approved” do requester tự gắn**, không kiểm authority.
23. **Không có field/row/time scope cho exception**, quyền quá rộng.
24. **Approval vô thời hạn**, biến ngoại lệ thành default.
25. **Không tách người yêu cầu và người duyệt**, thiếu oversight.
26. **Isolated environment có Internet egress tự do**, data dễ ra ngoài.
27. **Dev roles có prod KMS decrypt grants**, bypass data encryption scope.
28. **Resource policy có cross-account wildcard**, mở copy path.
29. **Prod→test Kafka mirror**, sao mọi event/dữ liệu.
30. **CDC before/after full row vào sandbox**, bỏ purpose.
31. **Test DLQ lưu raw mãi**, historical copy.
32. **Debug logs full request/SQL binds**, thêm bản PII.
33. **Chỉ redact ở collector**, raw đã tồn tại trong local logs.
34. **Notebook autosave dataframe preview**, lưu customer data.
35. **Model eval artifacts chứa real prompt**, AI sandbox không an toàn.
36. **Vendor cert được coi tự cho phép gửi PII**, không có purpose/contract.
37. **Thử restore backup trong dev public environment**, mở raw.
38. **Không áp deletion ledger sau restore**, hồi sinh deleted record.
39. **Không kiểm noncurrent versions/snapshots**, cleanup thiếu.
40. **Drop test DB rồi nói mọi bản xóa**, bỏ logs/backups/exports.
41. **Disable key được coi xóa tất cả**, còn plaintext và key copies.
42. **Processor ACK request được coi delete verified**, báo sai.
43. **Nghĩ test data không có retention**, fixtures vẫn có copies/secrets.
44. **Không theo dõi source provenance**, data giả và data thật lẫn.
45. **Không audit quyền privileged snapshot admins**, thiếu guardrails.
46. **Chỉ chặn prod DB, không chặn warehouses/BI**, đường vòng.
47. **Chỉ kiểm Terraform, bỏ console/SaaS drift**, runtime vẫn mở.
48. **Kiểm tra bằng prod data thật**, tạo vi phạm trong khi test.
49. **Không thấy canary ở một sink nên kết luận không rò**, coverage thiếu.
50. **Cho phép test tự quyết client classification=TEST**, nhãn bị giả.
51. **Không phân tách DR purpose và QA purpose**, restore thành dataset dev.
52. **Không có owner cho PENDING/UNKNOWN**, bản sao tồn tại vô hạn.
53. **Dùng local laptop encrypted làm lý do thu raw**, bỏ recipient scope.
54. **Không thiết kế synthetic edge cases**, khiến đội quay lại copy prod.
55. **Không test cross-tenant states**, lộ IDOR trong testing.
56. **Không đo business utility**, guardrails bị bypass vì làm test không chạy.
57. **Mọi ngoại lệ tự sinh role grants**, không re-evaluate khi expired.
58. **Incident ticket chứa full dump làm evidence**, tăng diện rò.
59. **Audit chứa raw payload**, biến audit thành kho PII.
60. **Tuyên bố “không có prod copies” khi historical exports chưa điều tra**, overclaim.

## 50. Bài thực hành tổng hợp: môi trường QA của nền tảng xác minh

Một hệ thống giả lập gồm:

- **A — Production PostgreSQL:** khách hàng, hồ sơ, contact data, statuses.
- **B — Production object storage:** ảnh giấy tờ/PDF, OCR outputs và versions.
- **C — Production event broker:** case events, CDC before/after.
- **D — Production logs/APM:** URL, SQL telemetry, diagnostics.
- **E — Warehouse/BI:** customer analytics và exports.
- **F — AI/RAG feature store:** embeddings, model evaluation examples.
- **G — Production backup/DR:** snapshots, restore points.
- **H — Staging QA database:** integration/performance tests.
- **I — Developer laptop/notebook:** local DB và IDE caches.
- **J — CI/CD runner:** test artifacts, logs và cloud credentials.
- **K — Test Kafka/DLQ:** retries, poison messages, snapshots.
- **L — SaaS sandbox:** OCR/AI/support integrations.
- **M — Synthetic fixture catalog:** fake accounts/cases/events.
- **N — Cloud IAM/KMS/network:** env boundaries, roles, secrets.
- **O — Governance:** classification, purpose, data owner, exception/hold/retention/deletion ledger.
- **P — Audit/incident:** transfer decision, evidence, pending targets.

### Diễn biến giả lập

1. QA muốn H “giống prod” nên yêu cầu clone toàn A từ snapshot G.
2. DBA tạo read-only role chung cho dev và QA với quyền đọc A/E.
3. Support gửi 20 ảnh giấy tờ thật từ B vào ticket debug.
4. Dev lưu mẫu lỗi từ A trong `fixtures/customer_cases.json` rồi commit.
5. CI J sử dụng environment variable chứa production DB URL.
6. H test email worker với contacts thật từ A, có nguy cơ gửi nhầm.
7. K replay topic C và giữ raw message trong DLQ.
8. D debug HTTP requests kèm signed URLs và OCR text vào shared APM.
9. E có Parquet export chứa customerRef, email hash, timestamps.
10. F test model dựa trên real support conversations và RAG chunks.
11. L SaaS OCR/AI sandbox nhận full file production để test tích hợp.
12. G chứa backup trước một số yêu cầu deletion; restore H chưa áp ledger.
13. Một teammate nói “mask email và phone rồi copy là đủ”.
14. Security chỉ chặn direct prod DB connection từ H nhưng không chặn E→I, C→K hoặc G→H.
15. H đã có một dữ liệu production-derived copy từ đợt chạy trước, không có owner/TTL.
16. Prime review yêu cầu nhóm thiết kế chính sách default deny và test thay thế.

### Nhiệm vụ

1. Vẽ data-flow graph A–P, phân biệt prod, test, vendor và bản sao.
2. Liệt kê đường **production copy trực tiếp và gián tiếp**, gồm log, event, model, object, backup.
3. Tạo bảng classification và purpose cho các nhóm dữ liệu, note direct/quasi-identifiers.
4. Viết chính sách **deny-by-default**: IAM, network, DB roles, snapshot, broker, object, AI egress.
5. Chỉ rõ vì sao mask email/phone hay hash customer IDs **không đủ**.
6. Thiết kế synthetic dataset M gồm cases, statuses, attachments giả, retries, tenants, Unicode và old schema versions.
7. Thiết kế contract tests để không cần clone A.
8. Thiết kế load tests bằng generated volume/distributions.
9. Chặn production credentials và real outbound email/SMS/payment trong J/H.
10. Đề xuất hướng xử lý sự cố dữ liệu thật đã rơi vào I/J/K/L/H.
11. Thiết kế một **exception request** giới hạn cho lỗi không thể tái hiện từ synthetic, nhưng không tự cấp quyền.
12. Thiết kế restore gate nếu DR workflow được duyệt, gồm O deletion ledger.
13. Xây copy manifest và trạng thái cleanup cho H/I/J/K/L/G.
14. Viết positive/negative tests và synthetic canary.
15. Viết báo cáo audit trung thực về những targets chưa quan sát được.

### Hướng giải tham khảo

| Asset/vấn đề | Hướng giải | Lý do |
| --- | --- | --- |
| A production DB → H | Deny default, build synthetic M | Không cần raw users để test |
| Shared read role | Revoke broad grants, separate prod diagnostics | Need-to-know và actor accountability |
| B ảnh thật vào ticket | Restricted incident response, fake documents | Không thêm recipient rộng quyền |
| I fixtures commit raw | Contain/restrict, history/artifact review, secrets check | Git history là bản sao |
| J prod URL/credentials | Separate CI secret store, revoke/rotate nếu exposed | CI không được đọc prod mặc định |
| H email worker | Mock/sandbox sink, fake addresses | Tránh tác động người thật |
| C → K production replay | Disable replication, synthesize event tests | Broker data có PII và copy lifetime |
| D raw APM | No-raw logging + historical incident inventory | Collector scrub không giải quyết bản cũ |
| E Parquet hashed emails | Re-identification review, no dev export | Hash vẫn linkable |
| F model eval từ tickets | Synthetic prompts/RAG fixtures, provider review | Không mặc định cho ML sandbox |
| L vendor receives raw | Stop egress, processor acknowledgment review | Recipient boundary mới |
| G → H restore | DR-isolated only nếu duyệt, restore gate | Không mở QA bằng backup thật |
| O data governance | Owner/purpose/retention/exceptions | Quyền phải có căn cứ |
| P audit | Per-target evidence/pending/unknown | Tránh tuyên bố quá phạm vi |

### Ba positive tests

1. QA tạo dataset synthetic M và chạy đúng business workflow, không cần prod credentials.
2. Synthetic event producer phát case events đến K với schema/version/order đúng; consumer xử lý retry mà không cần topic C.
3. Contract/performance tests chạy trong isolated non-prod, email/SaaS calls đi mock/sandbox và không gửi tới người thật.

### Mười negative tests

1. Dev role thử đọc A: denied.
2. QA role thử restore G snapshot vào H: denied.
3. CI J có production DB secret: policy test fail.
4. B object sync sang test bucket: denied.
5. K mirror production topic C: denied.
6. I notebook lấy production Parquet E: denied/incident.
7. Hash email trong prod copy rồi đặt label anonymous: review fail.
8. AI sandbox L nhận raw support tickets: egress denied.
9. Bug ticket chứa identity photo: incident handling.
10. Test email client dùng recipient thật: safe sink test fail.
11. Exception do requester tự approve: denied.
12. Exception expired nhưng role grant còn: auto revoke.
13. Staging public access vào copied data: isolation negative test fail.
14. REST/API debug log raw request: no-raw contract fail.
15. Processor only ACK RECEIVED nhưng report VERIFIED: evidence test fail.

### Restore và canary

**Restore test:** một snapshot có record `CASE-TEST-104` revision 6, deletion ledger có tombstone revision 7. Trong isolated recovery test, load current ledger trước khi mở access; không phục vụ bản revision 6, không replay source event cũ và không cấp QA access raw.

**Canary:** `SYNTHETIC_PRODUCTION_COPY_CANARY_7Q2` và `FAKE_PROD_COPY_CANARY_KEY_7Q2` chỉ xuất ở test resources có quyền, không trong prod-to-dev forbidden transfers, CI artifacts ngoài policy, SaaS logs hay unapproved DLQs. Ghi rõ locations có kiểm và locations UNKNOWN.

### Báo cáo minh họa

```text
Policy: DEVTEST-PROD-COPY-PROHIBITION-V1 (example)
Scope: QA environment, CI runners, developer workspaces and SaaS sandboxes.

Verified within tested scope:
- Standard dev/CI roles cannot read production DB or object storage.
- Normal staging workflow uses synthetic fixtures.
- Production snapshot restore into QA is denied.
- Approved synthetic event and load tests remain functional.

Pending / limited visibility:
- Historical prod-derived CSVs, notebooks and Git artifacts.
- Existing Kafka test DLQ and observability archives.
- External OCR/AI sandbox data and processor backup ACKs.
- Immutable backup copies/DR restore validation.
- Unmanaged endpoints not covered by network inventory.

Conclusion: NEW_UNAPPROVED_COPY_PATHS_BLOCKED_IN_TESTED_SCOPE.
No basis to claim ALL_HISTORICAL_PRODUCTION_COPIES_REMOVED.
```

Đây là **báo cáo tình huống giả lập**, không phải chứng nhận một hệ thống thật đã được kiểm toán.

## 51. Câu hỏi tự kiểm tra

1. Một prod DB dump được mã hóa có tự phù hợp làm test fixture không?
2. Một bản clone copy-on-write có thể vẫn là production copy dù chưa copy vật lý mọi block không?
3. Dùng `SELECT * LIMIT 10` có làm dữ liệu không còn nhạy cảm không?
4. Dev/QA có tự được quyền vào production read replica không?
5. Hash SHA-256 email có tự anonymize dataset không?
6. Synthetic generator học trên production có cần memorization/privacy review không?
7. Unit/integration tests có thể dùng deterministic fake fixtures thay database thật không?
8. Để tạo realistic performance load có bắt buộc phải dùng contacts/IDs thật không?
9. Một production objectRef trong dev có thể nguy hiểm nếu service dev đọc được source object không?
10. Kafka replay từ prod topic sang test topic có thể tạo bản sao PII không?
11. Logs/CI artifacts/notebook checkpoints có thể là production-derived copies không?
12. Production credentials có nên chia sẻ cho standard CI test jobs không?
13. Exception ticket do requester tự ghi `approved=true` có đủ thẩm quyền không?
14. Một ngoại lệ đã approved có còn cần scope, TTL, no-egress và verification không?
15. Hết expiry có tự chứng minh data copies đã xóa không?
16. DROP staging DB có xử lý hết backups/vendor copies không?
17. Snapshot production restore để DR có cần purpose/isolated gate không?
18. DR test được duyệt có mặc nhiên cấp quyền cho developers đọc raw clone không?
19. Một masked dataset còn quasi-identifiers/case notes có thể vẫn linkable không?
20. DLP không thấy matched pattern có chứng minh không có PII không?
21. Synthetic test email domain có nên gửi tới recipient thực không?
22. Một cloud account tách riêng nhưng IAM trust cho copy prod có thực sự isolated không?
23. Old Kafka DLQ có cần retention và cleanup riêng không?
24. Incident ticket chứa raw file có thể trở thành bản copy mới không?
25. Khi recipient processor mới nhận delete request, có được báo all copies verified không?
26. Current deletion ledger cần được áp trước khi restore serving không?
27. Có nên test guard bằng synthetic resources thay vì copy dữ liệu thật không?
28. Tuyên bố “0 prod copies” có đáng tin nếu local notebooks chưa được inventory không?
29. Đo business test utility có cần để tránh nhu cầu bypass policy không?
30. Hoàn tất Markdown/readback có tương đương academic Content QA không?

**Đáp án:** Câu 1, 3–5, 8, 12, 13, 15, 16, 18, 20–22, 25, 28 và 30 là **không**. Các câu 2, 6, 7, 9–11, 14, 17, 19, 23, 24, 26, 27 và 29 là **có**.

Hãy giải thích dựa trên **origin/provenance, purpose, trust boundary, access, data categories, copies, retention và evidence** thay vì chỉ từ “production/test” trên tên môi trường.

## Thuật ngữ nhanh

| Thuật ngữ | Ý nghĩa trong bài |
| --- | --- |
| **Production copy** | Tạo bản dữ liệu hoặc biểu diễn từ production sang nơi/recipient mới |
| **Default deny** | Không cho transfer khi chưa có quyết định/phạm vi hợp lệ |
| **Production-derived** | Dữ liệu dẫn xuất từ production, có thể còn linkable |
| **Synthetic fixture** | Dữ liệu giả phục vụ test, có provenance |
| **Pseudonymization** | Thay direct identity bằng reference/token còn có thể liên kết |
| **Anonymization** | Quá trình làm dữ liệu không còn thực tế nhận diện theo phạm vi đánh giá |
| **Re-identification** | Khôi phục hoặc suy ra subject từ các tín hiệu còn lại |
| **Copy manifest** | Danh sách targets/versions/recipients cần quản lý |
| **DR restore gate** | Kiểm lại policy/deletion/permissions trước serving sau restore |
| **Tombstone** | Dấu mốc xóa/revocation để ngăn stale replay |
| **Scoped evidence** | Bằng chứng có phạm vi, quyền, thời gian và giới hạn cụ thể |
| **Processor acknowledgment** | Xác nhận bên nhận; phải phân biệt RECEIVED và COMPLETED |

## Ghi nhớ

**Production copy prohibition là nguyên tắc mặc định không mang dữ liệu thực ra khỏi production chỉ để phát triển, kiểm thử hoặc thử nghiệm.** Một bản dump, snapshot, CDC event, object file, log, notebook, AI dataset, screenshot hay backup đều có thể chứa PII, secret hoặc các tín hiệu liên kết tới cá nhân; **việc gọi là staging/test, chỉ lấy vài rows, hash email, mask một cột hay mã hóa bản sao không tự cấp quyền xử lý**. Hãy ưu tiên **deterministic synthetic fixtures, contract tests, generated performance data, safe mocks và restricted production diagnostics theo need-to-know**. Chặn các đường prod→dev/test tại **IAM, database export/snapshot, network, secrets, object storage, broker, CI/CD và SaaS egress**; bảo vệ cả logs, retry/DLQ, notebook, backups và restored copies. Nếu có nhu cầu ngoại lệ thật sự và chính sách cho phép, yêu cầu **purpose, data owner/privacy/security review, field/row/time minimization, isolated location, strict actor/recipient permissions, expiry, retention, lineage và cleanup verification**; approval chỉ mở một đường được kiểm soát, không cho phép sao nguyên toàn hệ. Khi phát hiện bản sao trái phép, **dừng đường phát sinh mới, hạn quyền, inventory mọi derived targets, xử lý đúng hold/deletion/processor constraints và báo `VERIFIED/PENDING/UNKNOWN` trung thực**. Một restore phải áp current deletion/classification ledger trước serving, tránh hồi sinh dữ liệu đã xóa. Mục tiêu cuối cùng là **dev/test có đủ dữ liệu giả để kiểm được chức năng và hiệu năng, nhưng không mở rộng mục đích hoặc tạo thêm bản sao dữ liệu production ngoài phạm vi được phép**.
