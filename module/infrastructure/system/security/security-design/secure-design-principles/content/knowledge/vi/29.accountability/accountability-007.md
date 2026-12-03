# Tách audit writer và application writer

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **vì sao tách quyền ghi nghiệp vụ và quyền ghi bằng chứng kiểm toán** là một quyết định kiến trúc về *accountability*, *least privilege* và *separation of duties*, không chỉ là chia hai lớp code.
- Phân biệt **application writer, audit event producer, outbox writer, audit relay/ingestor, audit reader, retention administrator, security investigator** và vai trò quản trị hạ tầng.
- Xác định các **security invariants**: ứng dụng không được tự ý xóa/sửa lịch sử audit đã được chấp nhận; audit writer không được cập nhật dữ liệu nghiệp vụ; actor và outcome phải được chứng thực đúng ngữ nghĩa; không ghi raw secret.
- Vẽ **trust boundaries** giữa API, cơ sở dữ liệu nghiệp vụ, outbox, hàng đợi, kho audit, công cụ truy vấn và các bên quản trị.
- Chọn giữa **ghi audit trực tiếp, transactional outbox, database trigger/CDC và nguồn bằng chứng độc lập** dựa trên atomicity, failure semantics, độ trễ và mô hình đe dọa.
- Thiết kế IAM/database privileges tách biệt, **append-only**, chống giả mạo, bảo vệ bằng chứng trước thao tác sửa/xóa trái phép và phân biệt *tamper-evident* với *tamper-proof*.
- Xử lý **outbox relay, at-least-once delivery, duplicate, ordering, race, retry, DB commit không rõ kết quả, sink outage và audit backlog** mà không tuyên bố sai “exactly once”.
- Định nghĩa khi nào hệ thống phải **fail secure** nếu không có audit bền vững, khi nào được giảm cấp theo policy, và cách ghi sự kiện **DENY**, **ALLOW**, **COMMITTED** chính xác.
- Xây **threat model**, kiểm thử âm/dương, diễn tập xâm nhập/khôi phục, ADR và checklist để chứng minh phân tách quyền có hiệu lực trên hệ thống thật.

## 1. Vấn đề: người sửa dữ liệu có được sửa bằng chứng về chính mình?

Giả sử API cho phép quản trị viên cấp role `billing:admin`. Một thao tác hợp lệ cần hai kết quả khác nhau:

1. **Dữ liệu nghiệp vụ / trạng thái phân quyền thay đổi:** membership hoặc role grant mới được lưu.
2. **Bằng chứng kiểm toán được ghi:** ai yêu cầu, ai thực thi, quyền nào được cấp, căn cứ nào và thao tác đã **commit** hay chưa.

Nếu cùng một tiến trình và cùng một database credential được phép **UPDATE/DELETE cả dữ liệu nghiệp vụ lẫn lịch sử audit**, một lỗi code, SQL injection hoặc việc credential bị lộ có thể vừa thay đổi quyền, vừa xóa hoặc sửa dấu vết của thay đổi đó.

```text
Thiết kế yếu:
  application credential
      ├── UPDATE role_grants
      ├── INSERT audit_events
      ├── UPDATE audit_events
      └── DELETE audit_events

Khi application credential bị compromise:
  attacker có thể đổi role và xóa audit thuộc cùng phạm vi.
```

**Tách audit writer và application writer** nghĩa là **không để một danh tính thực thi nghiệp vụ có cả quyền thao túng lịch sử audit đã lưu** và không để thành phần ghi audit có quyền tùy ý thay đổi trạng thái nghiệp vụ.

> **Nguyên tắc trung tâm:** Tách *quyền gây ra thay đổi* khỏi *quyền ghi, quản lý và xác minh bằng chứng về thay đổi*, đồng thời kiểm soát ranh giới nơi một bên có thể nói dối hoặc làm mất sự kiện.

Tuy vậy, tách hai tài khoản **chưa đủ** nếu cả hai dùng chung secret, chung quyền root/superuser, cùng vai trò kế thừa hay một administrator có thể xóa cả hai kho mà không có kiểm soát.

## 2. Accountability là gì và vì sao liên quan thiết kế an toàn?

**Accountability** là khả năng gắn hoạt động quan trọng với **chủ thể có thể xác minh**, một **hành động và tài nguyên cụ thể**, **thời điểm**, **kết quả**, cùng bằng chứng đủ tin cậy để điều tra, đối soát và giải trình. Nó không chỉ là một dòng text ghi “admin đã làm X”.

Các thuộc tính cần phân biệt:

| Thuộc tính | Câu hỏi | Biện pháp cần xem xét |
| --- | --- | --- |
| **Attribution** | Ai yêu cầu, ai thực thi, ai phê duyệt? | Verified identity, delegation, workload ID |
| **Completeness** | Những đường nghiệp vụ nhạy cảm nào tạo evidence? | Event inventory, complete mediation, reconciliation |
| **Accuracy** | Event phản ánh quyết định hay side effect thật? | Commit coupling, outcome model, provider receipt |
| **Integrity** | Có ai sửa/xóa event sau khi ghi không? | Privilege separation, append-only, tamper evidence |
| **Availability** | Sự kiện còn đọc được khi cần điều tra không? | Durable storage, backlog, replication, restore drill |
| **Confidentiality** | Event có lộ dữ liệu riêng hoặc secret không? | Minimal schema, scoped readers, retention |
| **Verifiability** | Có kiểm tra được nguồn và thứ tự tương đối? | Trusted producer, event ID, signatures/anchors nếu cần |
| **Proportionality** | Có ghi đúng thứ cần thiết và thời hạn phù hợp? | Purpose, retention, legal/privacy review |

**Audit không đồng nghĩa bất khả chối bỏ tuyệt đối.** Một event được tạo từ ứng dụng bị chiếm quyền có thể phản ánh thông tin sai; đồng hồ có thể lệch; người thực đằng sau credential bị đánh cắp có thể không xác định ngay. Thiết kế cần mô tả **bằng chứng chứng minh được điều gì và chưa chứng minh được điều gì**.

### Ví dụ phân biệt outcome

```text
authorization.decision:
  actor=A, action=grant_role, resource=U, decision=ALLOW

role_grant.committed:
  actor=A, target=U, role=billing:admin,
  commit_ref=tx-opaque-81, outcome=COMMITTED

role_grant.delivery_failed:
  actor=A, target=U, reason=DOWNSTREAM_TIMEOUT,
  outcome=UNKNOWN_EXTERNAL_EFFECT
```

`ALLOW` không phải `COMMITTED`. Một request trả HTTP 500 không chứng minh transaction chắc chắn rollback nếu kết quả commit chưa được biết. Audit phải chọn đúng trạng thái.

## 3. Các vai trò cần tách

| Vai trò | Công việc | Quyền cần | Quyền không nên có |
| --- | --- | --- | --- |
| **Application writer** | Ghi trạng thái nghiệp vụ đã được phép | CRUD đúng bảng/resource nghiệp vụ; có thể **INSERT outbox** | UPDATE/DELETE audit events đã nhận, sửa audit retention |
| **Audit event producer** | Tạo event từ boundary có thẩm quyền | Gửi schema event/append outbox phù hợp | Tùy ý ghi raw secrets hoặc giả actor không xác minh |
| **Outbox reader/relay** | Đọc outbox, vận chuyển event, retry | SELECT outbox; publish vào đúng sink | UPDATE business rows, xóa audit history |
| **Audit writer/ingestor** | Xác thực source, kiểm schema, ghi event | INSERT/append tới audit store | UPDATE/DELETE lịch sử, cấp role nghiệp vụ |
| **Audit reader/investigator** | Query evidence theo scope | SELECT có lọc tenant, incident, thời hạn | Ghi/sửa/xóa events |
| **Audit integrity verifier** | Kiểm tra chain/signature/anchor và khoảng thiếu | Read evidence, external anchors | Ghi lại lịch sử để “sửa cho khớp” |
| **Retention/lifecycle service** | Xử lý retention/legal hold theo chính sách | Tác vụ xóa/niêm phong được ủy quyền | Xóa tùy ý không có approval và audit riêng |
| **Platform/database admin** | Bảo trì hạ tầng và backup | Quyền đặc biệt có kiểm soát | Quyền không giới hạn, không audit và dùng chung vô thời hạn |
| **Security policy owner** | Định nghĩa sự kiện bắt buộc và retention | Thay policy sau review | Tự sửa evidence vụ mình đang điều tra |

Sự tách biệt cần xuất hiện ở **runtime identity, database grants, cloud IAM, network egress, key policy, kiểm soát deploy và quy trình vận hành**; không đủ nếu chỉ đặt hai class `AppWriter` và `AuditWriter` trong cùng một process sử dụng cùng tài khoản database admin.

### Tách quyền khác tách nơi lưu

Có ba khái niệm liên quan nhưng không đồng nhất:

1. **Separation of roles:** app writer và audit writer không có quyền của nhau.
2. **Separation of process/credentials:** hai workload sử dụng identity khác nhau; một process compromise không tự lấy được credentials còn lại.
3. **Separation of failure/admin domain:** audit store/keys/retention được bảo vệ bởi miền quyền và cơ chế phục hồi độc lập hơn, giảm khả năng một DBA hoặc cloud account compromise xóa mọi dấu vết.

Mỗi bước tăng khả năng chịu lỗi nhưng tăng chi phí triển khai, vận hành và điều tra. Cần đánh giá theo tài sản và attacker giả định.

## 4. Security invariants của hệ thống ghi audit

Ví dụ các invariant cần viết thành hợp đồng kiến trúc:

```text
A1 — Business least privilege:
  Application writer chỉ có quyền cần thiết để làm nghiệp vụ
  đã được cho phép; không sở hữu audit repository.

A2 — Audit append authority:
  Chỉ trusted audit ingestor được append event vào audit store,
  theo source, schema và scope đã định.

A3 — No history mutation by application:
  Application writer không UPDATE/DELETE/TRUNCATE
  bản ghi audit đã được nhận.

A4 — No business mutation by auditor:
  Audit ingestor và audit reader không cấp role, sửa invoice
  hay thay đổi state nghiệp vụ.

A5 — Outcome accuracy:
  Event phải phân biệt request, decision, commit,
  failure, cancellation và trạng thái không biết.

A6 — Delivery accountability:
  Nếu một thay đổi bắt buộc có evidence bền vững, luồng commit
  phải có hợp đồng ghi/đối soát chứng minh được.

A7 — Verified subject:
  Actor, effective subject, tenant, resource, approver, workload
  được lấy từ ranh giới có thẩm quyền; không tin client tự khai.

A8 — Data minimization:
  Audit không chứa raw password, access token, secret,
  private key hoặc payload khách hàng không cần thiết.

A9 — Reader separation:
  Người đọc audit không tự có quyền sửa business data
  hoặc xem mọi tenant.

A10 — Tamper and gap detection:
  Việc sửa/xóa/làm mất event trong phạm vi được bảo vệ
  có biện pháp phát hiện và xử lý; không tuyên bố bất khả xâm phạm.

A11 — Safe failure:
  Lỗi audit không cho phép bypass authorization hoặc tạo
  một thao tác đặc quyền thiếu evidence ngoài policy.

A12 — Recovery:
  Backup/restore không hồi sinh quyền đã thu hồi,
  xóa dấu vết cần giữ hoặc làm giả thứ tự commit.
```

Một bài kiểm thử tốt phải chứng minh **các invariant tại DB/storage/IAM và các đường bypass**, không chỉ kiểm tra rằng ứng dụng có gọi `audit.log()`.

## 5. Ranh giới tin cậy và data flow tham chiếu

Ví dụ một SaaS nhiều tenant có API ghi role grant, metadata DB, outbox, audit ingestor, kho audit và công cụ điều tra.

```mermaid
flowchart TD
    U["Human / API client"] -->|"Credential + requested action"| GW["Gateway + identity verifier"]
    GW -->|"Verified identity"| APP["Application service / app writer"]
    APP -->|"Authorize action + resource"| PDP["Policy decision point"]
    PDP -->|"ALLOW / DENY / ERROR"| APP
    APP -->|"Business transaction"| DB[("Business DB: role_grants")]
    APP -->|"Append event trong cùng DB transaction"| OB[("Outbox: append-only")]
    OB -->|"Read events"| REL["Audit relay / separate identity"]
    REL -->|"Authenticated transport"| ING["Audit ingestor / audit writer"]
    ING -->|"Validate + append"| AUD[("Protected audit store")]
    AUD -->|"Scoped read"| RD["Audit query service"]
    RD -->|"Authorized query"| INV["Investigator / auditor"]
    AUD -->|"Independent integrity read"| VER["Integrity verifier / anchor"]
    APP -.->|"Minimal operational telemetry"| MON["Monitoring"]
    ING -.->|"Backlog/verification metrics"| MON
```

**Trust boundary cần đánh dấu:**

- **Client → identity verifier:** body/header chưa tin cậy; actor/tenant không lấy từ `X-User-Id` tự khai.
- **Application → DB:** app writer được ghi bảng nghiệp vụ và **outbox**, không sửa bản audit đã được ingestor nhận.
- **Outbox → relay:** event có thể trễ, trùng hoặc bị ghi từ ứng dụng đang bị compromise; phải kiểm schema, source và expected state.
- **Relay → audit store:** chỉ audit ingestor có quyền append; không cho app gọi trực tiếp endpoint admin của audit store.
- **Audit store → reader:** quyền tra cứu không đồng nghĩa quyền trên mọi tenant, và quyền đọc audit không đồng nghĩa quyền đọc raw data nguồn.
- **Admin/control plane → cả hai kho:** cần đánh giá account owner, DB superuser, cloud administrator, KMS key use và quyền xóa backup.

### Điểm then chốt của kiến trúc

**Application vẫn có thể INSERT vào outbox** vì đó là cách liên kết business transaction với evidence intent. Tuy nhiên, **outbox không tự là kho audit độc lập chống sửa/xóa**. Sự kiện trở thành evidence của audit store sau khi relay/ingestor tiếp nhận với chính sách và bảo đảm đã định. Bảo vệ outbox bằng quyền, transaction, reconciliation và các nguồn độc lập khi cần.

## 6. Quyền nào phải đặt ở lớp nào?

Một “permission model” hữu ích không chỉ ghi ai là `writer`. Cần xét từng tài nguyên và đường quản trị.

| Lớp | Application writer | Audit writer | Audit reader | Privileged operator |
| --- | --- | --- | --- | --- |
| Business tables | Write theo scope | Không write | Không write | Break-glass có audit |
| Outbox | Append theo transaction | Read qua relay nếu tách role | Có thể read metadata nếu cần | Retention/repair có phê duyệt |
| Audit records | Không UPDATE/DELETE | INSERT/append | SELECT theo scope | Hạn chế, có quy trình đặc biệt |
| Audit schema/index | Không đổi | Không DDL | Không DDL | Change control |
| IAM/KMS | Key/role nghiệp vụ phù hợp | Key/scope gửi evidence | Key/scope đọc riêng | Phê duyệt hai người khi rủi ro cao |
| Backup/snapshot | Không tự xóa | Không xóa | Read metadata hạn chế | Restore theo incident authority |
| Retention policy | Không đổi | Không đổi | Không đổi | Người có quyền riêng + audit |
| Audit signing/anchor | Không giữ private signing key | Sử dụng đúng scope, không xuất key | Verify public data khi phù hợp | Key rotation có kiểm soát |

Một phương án có thể đặt **audit store ở account/project riêng**, role application không tồn tại trong account đó, network ingress chỉ cho audit ingestor và không để service account ứng dụng có quyền chỉnh IAM hoặc delete retention policy. Nhưng tách account cũng **không vô hiệu hóa một administrator tối cao** có quyền với cả hai; cần xem failure domain thực.

### Cẩn thận với role inheritance

Một role được cấu hình “chỉ INSERT audit” nhưng nằm trong nhóm `db_owner`, `admin` hoặc có quyền `SET ROLE` sang owner vẫn có thể sửa lịch sử. Phải thử **effective permissions**, role membership, ownership, default privileges và stored procedures có quyền nâng cao, không chỉ đọc bảng `GRANT`.

## 7. Lựa chọn kiến trúc ghi audit

| Phương án | Tính liên kết với nghiệp vụ | Ưu điểm | Rủi ro / giới hạn |
| --- | --- | --- | --- |
| **Application gọi audit sink trực tiếp** | Hai thao tác riêng nếu không chung transaction | Đơn giản, gần realtime | DB commit thành công nhưng audit gửi thất bại; app có thể bỏ gọi |
| **Transactional outbox** | Business row + outbox row trong **cùng một DB transaction** | Tránh commit business mà không có bản ghi outbox trong transaction | Delivery đến audit store bất đồng bộ; outbox vẫn thuộc trust domain DB |
| **DB trigger ghi audit trong DB** | Gần transaction thay đổi row | Bao phủ nhiều đường SQL cùng DB, giảm bypass ở app | Trigger có thể bị sửa bởi DBA/owner; không bao phủ side effect ngoài DB |
| **CDC/WAL-based capture** | Đọc committed changes theo log của DB | Có nguồn quan sát gần DB, bớt phụ thuộc app event | Chậm/trễ, mapping actor khó, quyền CDC và log retention |
| **Message broker audit pipeline** | Asynchronous, thường at-least-once | Scale ingestion, cô lập peak load | Gaps/duplicates/reordering; producer có thể giả event |
| **Independent storage/provider audit** | Quan sát access/side effect khác source | Đối soát và tăng khả năng phát hiện bypass | Không có ngữ cảnh business đầy đủ; coverage phụ thuộc cấu hình |
| **Append-only external audit service** | Có boundary độc lập hơn | Giảm khả năng app sửa evidence đã nhận | Phải kiểm delivery, source identity, admin quyền và backup |
| **Tamper-evident log/anchor** | Chứng minh một số sửa đổi lịch sử có thể bị phát hiện | Phục vụ forensic, chain-of-custody | Không bảo đảm sự kiện vốn là thật hoặc đã được tạo đầy đủ |

Nhiều hệ thống cần **kết hợp**: transactional outbox cho business commits, event từ policy/IdP cho authn/authz, storage access logs cho thực tế đọc file, và external anchors cho tính toàn vẹn của audit store.

### Chọn theo yêu cầu cụ thể

- Nếu thay đổi role bắt buộc có dấu vết durable trước khi trả thành công: dùng transaction/outbox hoặc cơ chế commit/evidence tương đương đã được thử.
- Nếu muốn bắt DBA sửa row trực tiếp: application outbox không đủ; cần DB-level capture, privileged operation audit hoặc segregation có quyền riêng.
- Nếu cần điều tra đọc dữ liệu: read không tạo business DB transaction; dùng điểm kiểm tra quyền, storage access hoặc hệ audit độc lập, không chỉ outbox của write.
- Nếu cần chống xóa sau khi log vào kho: IAM append-only, retention controls và integrity verification.
- Nếu cần bảo vệ trước attacker sở hữu production cloud administrator: cần xác định boundary độc lập hơn; không thể chỉ “đổi tên role”.

## 8. Transactional outbox: cam kết được điều gì?

Transactional outbox giải quyết một vấn đề cụ thể: **DB update và outbox insert cùng commit hoặc cùng rollback** trong một transaction được DB hỗ trợ.

```mermaid
sequenceDiagram
    actor U as Verified administrator
    participant A as App writer
    participant P as Policy
    participant DB as Business DB
    participant O as Outbox (same transaction)
    participant R as Relay identity
    participant S as Audit ingestor/store
    U->>A: Grant role to user T
    A->>P: Authorize actor + action + target
    P-->>A: ALLOW / DENY / ERROR
    alt Explicit ALLOW
        A->>DB: BEGIN, validate version, update role grant
        A->>O: INSERT event role_grant.committed
        Note over DB,O: Commit nguyên tử trong cùng DB transaction
        DB-->>A: COMMIT success
        A-->>U: Result per contract
        R->>O: Read committed event
        R->>S: Append event with stable event_id
        S-->>R: Stored / existing-identical
        R->>R: Checkpoint progress safely
    else DENY hoặc ERROR
        A-->>U: No unauthorized grant
    end
```

### Bất biến được hỗ trợ

Nếu ứng dụng dùng đúng **một transaction** trên cùng DB, không có lỗi bypass và DB thực thi atomic commit:

- Không có business change **đã commit qua đường này** mà lại thiếu **outbox row được ghi trong cùng transaction**.
- Khi transaction rollback, role grant và outbox row **đều không được commit**.
- Relay có thể đọc outbox sau commit mà không cần ứng dụng online.
- Event có ID bền, có thể retry vận chuyển.

### Điều transactional outbox **không** tự bảo đảm

- Không bảo đảm **audit sink đã ghi event tại thời điểm API trả 200**.
- Không bảo đảm app không có đường SQL khác bỏ outbox.
- Không bảo đảm client-supplied `actor_id` là danh tính thật.
- Không bảo đảm attacker có quyền DBA không sửa cả business row và outbox.
- Không bao phủ file/object storage, provider payment hoặc read API ngoài transaction.
- Không bảo đảm event delivery **exactly once** end-to-end; relay có thể gửi trùng sau timeout.
- Không bảo đảm mọi audit event có nội dung trung thực khi app code bị chiếm quyền.
- Không bảo đảm một consumer không xóa/tamper dữ liệu trong audit store nếu IAM sai.

**Thuật ngữ đúng:** transaction cung cấp **commit coupling trong một resource**, relay thường có semantics **at-least-once**, ingestor cần **idempotent append**; các hoạt động ngoài DB có thể cần reconciliation/saga.

## 9. Bất biến event và cấu trúc audit record

Định nghĩa event schema theo **ý nghĩa nghiệp vụ**, không cho caller ghép message tùy ý.

| Field | Ví dụ | Tại sao cần |
| --- | --- | --- |
| `event_id` | UUID/opaque stable ID | Deduplication và truy vết |
| `schema_version` | `security.audit.v1` | Kiểm tra/tiến hóa contract |
| `event_type` | `identity.role_grant.committed` | Tách các loại thao tác |
| `occurred_at` | UTC timestamp producer | Bối cảnh thời gian; không phải nguồn thứ tự tuyệt đối |
| `ingested_at` | Timestamp audit sink | Đo ingestion lag và dấu mốc nhận |
| `actor_ref` | Verified human ref | Chủ thể khởi tạo |
| `workload_ref` | Service identity thực thi | Thành phần đã thực thi |
| `on_behalf_of_ref` | Delegated principal nếu có | Tách người khởi tạo và effective subject |
| `approver_ref` | Human/approval ref nếu cần | Tách approval khỏi execution |
| `tenant_ref` | Tenant có thẩm quyền | Phân vùng truy vấn |
| `action` | `role:grant` | Hành động cụ thể |
| `resource_ref` | `user-opaque-17` | Đối tượng tác động |
| `decision` | `ALLOW` | Quyết định policy |
| `outcome` | `COMMITTED` | Tác dụng phụ thực |
| `reason_code` | `APPROVED_GRANT` | Phân loại không dump exception |
| `transaction_ref` | Opaque tx/commit reference | Nối state và evidence |
| `correlation_id` | Request/trace ref | Liên hệ các bước |
| `policy_revision` | `policy-42` | Xác định rule có hiệu lực |
| `source_identity` | `billing-api/prod` | Xác minh producer |
| `source_sequence` | Nếu source có monotonic sequence | Phát hiện gap theo scope phù hợp |

**Không ghi raw password, MFA code, API key, bearer token, signing key, số thẻ, file content hoặc SQL parameters** vào trường `details` tự do.

### Ví dụ event JSON

```json
{
  "schema_version": "security.audit.v1",
  "event_id": "evt-opaque-1048",
  "event_type": "identity.role_grant.committed",
  "occurred_at": "2026-12-03T04:30:00Z",
  "actor_ref": "principal-opaque-A",
  "workload_ref": "identity-api/prod",
  "approver_ref": "approval-opaque-9",
  "tenant_ref": "tenant-A",
  "action": "role:grant",
  "resource_ref": "principal-opaque-B",
  "decision": "ALLOW",
  "outcome": "COMMITTED",
  "role_ref": "billing-admin",
  "transaction_ref": "tx-opaque-200",
  "policy_revision": "policy-42",
  "correlation_id": "req-server-opaque-99"
}
```

Một `role_ref` hoặc `tenant_ref` có thể vẫn nhạy cảm; bảo vệ theo policy audit. `occurred_at` do app tạo không tự là thời gian đáng tin; `ingested_at` cũng không xác nhận event xảy ra đúng lúc đó, chỉ ghi thời gian sink nhận.

## 10. Ba loại sự kiện không được trộn làm một

### Request / intent

```text
role_grant.requested:
  caller đã đề nghị cấp role
  chưa chứng minh được phép, chưa chứng minh thành công
```

### Authorization decision

```text
role_grant.decision:
  policy đã trả ALLOW / DENY / INDETERMINATE
  chưa chứng minh transaction đã commit
```

### Business outcome

```text
role_grant.committed:
  dữ liệu cấp role đã commit trong source có thẩm quyền
  event phải liên kết với commit hoặc cơ chế đối soát
```

Khi transaction rollback, **không tạo event `committed`**. Có thể cần event `attempt.failed` hoặc `authorization.denied` từ đường audit riêng để phục vụ điều tra các lần thử trái quyền. Nếu sink unavailable, cần chính sách durability riêng cho những event bắt buộc.

### Điều gì nếu DB commit thành công nhưng client nhận timeout?

Ứng dụng có thể không biết chắc commit đã xảy ra. Không ghi một event mới `FAILED` chỉ dựa vào timeout. Cần **query transaction/idempotency state**, đối soát outbox và trả trạng thái **UNKNOWN / RETRY_WITH_SAME_IDEMPOTENCY_KEY** theo contract phù hợp, tránh cấp role hoặc thanh toán hai lần.

## 11. Phân tách bằng database privileges

Ví dụ PostgreSQL sau minh họa **ý đồ quyền**, không phải migration đầy đủ. Giả định schema/bảng đã có và được quản lý bởi owner role riêng. Ở production cần kiểm cả default grants, functions, sequence, role inheritance, RLS, connection pool và thủ tục migration.

### Tách các role dùng cho workload

```sql
-- PSEUDOCODE SQL cho PostgreSQL, điều chỉnh tên schema/table theo app.
-- Chỉ quản trị viên được phép mới chạy DDL trong change workflow.

CREATE ROLE application_writer NOLOGIN;
CREATE ROLE outbox_relay_reader NOLOGIN;
CREATE ROLE audit_ingestor NOLOGIN;
CREATE ROLE audit_scoped_reader NOLOGIN;

-- Không để PUBLIC hoặc role ứng dụng quản lý schema audit.
REVOKE ALL ON SCHEMA evidence FROM PUBLIC;
REVOKE ALL ON SCHEMA evidence FROM application_writer;

GRANT USAGE ON SCHEMA business TO application_writer;
GRANT SELECT, INSERT, UPDATE ON business.role_grants
    TO application_writer;

-- Application có thể APPEND outbox trong business transaction.
GRANT INSERT ON business.audit_outbox TO application_writer;
REVOKE UPDATE, DELETE, TRUNCATE ON business.audit_outbox
    FROM application_writer;

-- Relay đọc outbox bằng identity khác, không cập nhật business rows.
GRANT USAGE ON SCHEMA business TO outbox_relay_reader;
GRANT SELECT ON business.audit_outbox TO outbox_relay_reader;

-- Sink writer được append; không sửa/xóa event.
GRANT USAGE ON SCHEMA evidence TO audit_ingestor;
GRANT INSERT ON evidence.audit_events TO audit_ingestor;
REVOKE UPDATE, DELETE, TRUNCATE ON evidence.audit_events
    FROM audit_ingestor;

-- Reader chỉ đọc; thực tế cần view/RLS/query service theo scope.
GRANT USAGE ON SCHEMA evidence TO audit_scoped_reader;
GRANT SELECT ON evidence.audit_events TO audit_scoped_reader;
REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON evidence.audit_events
    FROM audit_scoped_reader;
```

### Đọc đúng ví dụ quyền

- Role application **không có** `UPDATE/DELETE` trên bảng audit đã nhận.
- Role audit_ingestor **không có** `UPDATE` trên `business.role_grants`.
- Relay có quyền đọc outbox nhưng không phải app writer.
- Không cấp `CREATE` trên schema audit cho app hay ingestor.
- Tài khoản login thực tế được gán **chỉ những role cần thiết**; không gán đồng thời `application_writer` và `audit_ingestor` cho cùng một principal.

### Giới hạn quan trọng

1. SQL `REVOKE` chỉ thu hồi những quyền đã được grant theo đúng role/object; **không xử lý tất cả quyền kế thừa hoặc ownership/superuser**. Cần audit effective grants.
2. `application_writer` có thể có quyền UPDATE rộng trên `business.role_grants`; **object-level authorization** và row-level restrictions vẫn cần.
3. Role audit_reader được cấp SELECT toàn bảng trong minh họa; với SaaS đa tenant phải giới hạn qua **scoped query service, views hoặc RLS được kiểm thử**, không triển khai grant toàn bộ cho support.
4. Nếu bảng dùng sequence/default identity, cần grant thích hợp với sequence cho INSERT theo cách thiết kế; không bật quyền thừa chỉ để chữa lỗi.
5. Bảng outbox cần state delivery/checkpoint. Không cho relay UPDATE/DELETE rows vì tiện; có thể dùng **checkpoint table riêng** với relay-owned role và retention janitor có policy.
6. Migration/DBA owner vẫn có thể ALTER/DROP; database-only separation không chống người có quyền owner/superuser.
7. Stored procedure `SECURITY DEFINER`, trigger, view, connection pooling và role switching phải được review để tránh đường nâng quyền.
8. Trong kiến trúc có audit store riêng, những `GRANT` trên cùng DB chỉ là ví dụ **quyền cục bộ**, không phải phương án tối đa chống tampering.

**Kiểm thử bắt buộc:** đăng nhập bằng từng runtime credential thật và thử thao tác bị cấm, không chỉ đọc mã migration.

## 12. Thiết kế outbox và audit store để tránh quyền chồng lấn

Một schema dữ liệu gợi ý:

```sql
-- Ý tưởng cấu trúc, không phải DDL production hoàn chỉnh.
CREATE TABLE business.audit_outbox (
    event_id UUID PRIMARY KEY,
    event_type TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    source_ref TEXT NOT NULL,
    business_ref TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE evidence.audit_events (
    event_id UUID PRIMARY KEY,
    source_ref TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    payload_digest TEXT NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Trong thiết kế thật có thể bổ sung:

- Unique scope `(source_ref, event_id)` nếu ID chỉ duy nhất **trong** source.
- Schema validator cho từng event type; giới hạn kích thước/các field nhạy cảm.
- Producer identity được xác minh bằng mTLS/workload identity và gắn từ tầng tin cậy, **không lấy `source_ref` trong body làm bằng chứng**.
- Delivery checkpoint separate table và retry/backoff.
- Sự kiện correction **append event mới** liên kết event cũ; không UPDATE lịch sử.
- Giới hạn memory/index/retention để attacker không tạo event flood.
- Bảo vệ schema migration và policy của audit store.
- Phân vùng retention/tenant/loại event theo chính sách, không xóa tùy tiện.

### Tại sao không cho app UPDATE outbox để đánh dấu `delivered`?

Có thể làm được về kỹ thuật nhưng **mở một cách làm biến mất sự kiện chưa gửi** nếu app bị compromise. Tách relay checkpoint giúp app không chỉnh trạng thái vận chuyển. Nếu chọn thiết kế update row vì hiệu năng, phải mô tả rõ quyền thực tế, trigger/constraints và rủi ro còn lại, không tự nói outbox append-only.

### Tại sao không coi outbox là audit log cuối?

Vì ứng dụng và DBA cùng miền transaction có thể có quyền làm thay đổi outbox. Cách tách hiệu quả hơn là **ingestor sở hữu audit storage khác quyền**, kiểm soát retention/tamper evidence, rồi đối soát gap với nguồn có thẩm quyền.

## 13. Python minh họa: app writer chỉ tạo outbox trong transaction

Mã sau theo phong cách Python là **pseudocode kiến trúc**. Các dependency như `AuthorizationService`, `BusinessTransaction`, `OutboxPayload` và DB adapter phải do sản phẩm cung cấp với IAM/constraints thật.

```python
from dataclasses import dataclass
from enum import Enum
from uuid import uuid4


class Decision(Enum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    INDETERMINATE = "INDETERMINATE"


@dataclass(frozen=True)
class VerifiedActor:
    subject_ref: str
    tenant_ref: str


@dataclass(frozen=True)
class RoleGrantRequest:
    target_ref: str
    role_ref: str
    expected_version: int


def grant_role(
    *,
    actor: VerifiedActor,
    request: RoleGrantRequest,
    policy,
    transaction_factory,
    denied_audit,
):
    # Actor phải được xây từ verifier đáng tin,
    # không từ JSON hoặc header do client tự khai.
    decision = policy.decide(
        actor=actor,
        action="role:grant",
        target=request.target_ref,
        role=request.role_ref,
    )

    if decision is not Decision.ALLOW:
        denied_audit.record_attempt(
            actor_ref=actor.subject_ref,
            action="role:grant",
            decision=decision.value,
            # Không raw credential hoặc full request.
        )
        raise ForbiddenOrUnavailable()

    event_id = str(uuid4())
    with transaction_factory() as tx:
        # Lock/CAS metadata và kiểm tra điều kiện quyền sau khi
        # đọc state có thẩm quyền; không tin version client tự khai.
        target = tx.load_target_for_update(request.target_ref)
        tx.require_same_tenant(actor.tenant_ref, target.tenant_ref)
        tx.require_version(target, request.expected_version)
        tx.require_grant_allowed(actor, target, request.role_ref)

        tx.insert_role_grant(
            actor_ref=actor.subject_ref,
            target_ref=target.id,
            role_ref=request.role_ref,
        )
        tx.append_outbox({
            "event_id": event_id,
            "schema_version": "security.audit.v1",
            "event_type": "identity.role_grant.committed",
            "actor_ref": actor.subject_ref,
            "tenant_ref": target.tenant_ref,
            "resource_ref": target.id,
            "role_ref": request.role_ref,
            "action": "role:grant",
            "outcome": "COMMITTED",
            "source_ref": "identity-api/prod",
        })
        # Context manager phải commit atomically hoặc rollback tất cả.

    return {"result": "COMMITTED", "event_id": event_id}
```

### Vì sao mẫu tốt hơn ghi trực tiếp audit rồi đổi DB?

- Bản ghi role grant và outbox event nằm **trong cùng transaction**.
- App không sở hữu credential ghi audit store.
- Event chỉ chứa reference/trạng thái tối thiểu, không có raw secret.
- Nếu transaction rollback, event `COMMITTED` trong outbox không được commit.
- Các trường action/outcome có ngữ nghĩa, không dùng `logger.info(str(request))`.

### Những giới hạn không được bỏ qua

1. `VerifiedActor` là một dataclass, **không tự xác minh danh tính**.
2. Policy check có thể xảy ra trước transaction và state đổi; code có `require_grant_allowed` sau lock để giảm race, nhưng production phải định nghĩa consistency và policy version cụ thể.
3. Nếu `denied_audit` mất kết nối, cần chính sách riêng cho event denied/attempt; không mặc định tất cả trường hợp đều tiếp tục.
4. `event_id` sinh mỗi lần hàm chạy; retry logical request sau commit timeout cần **idempotency key/transaction registry** để tái sử dụng logical operation, không tạo grant trùng.
5. `COMMITTED` trong outbox là ý định phản ánh commit cùng transaction; event được ghi vào audit sink muộn hơn. Không dùng `event_id` như bằng chứng audit sink đã nhận.
6. Nội dung event do app tạo vẫn có thể giả nếu ứng dụng đã bị chiếm; muốn bằng chứng độc lập cần DB-trigger/CDC hoặc nguồn thứ hai.
7. `tx.require_same_tenant` chỉ là tên interface, phải thực thi trên metadata có thẩm quyền và IAM/DB policy đúng.
8. Mẫu không triển khai audit retention, reader isolation, cryptographic integrity hay các đường bypass.

## 14. Python minh họa: relay và ingestor dùng identity riêng

Relay cần **đọc committed outbox**, gửi event với ID ổn định và chỉ checkpoint sau khi audit sink xác nhận theo contract.

```python
# PSEUDOCODE, KHÔNG DÙNG TRỰC TIẾP CHO PRODUCTION.

def relay_outbox_batch(outbox_reader, audit_client, checkpoint_store):
    for row in outbox_reader.read_after_checkpoint(limit=100):
        # Đọc từ committed outbox, không cho message tự khai actor mới.
        normalized = validate_event_schema(row.payload_json)

        # Client audit phải dùng identity relay/ingestor riêng.
        # Return có thể là newly-appended hoặc already-exists-same-content.
        result = audit_client.append_idempotently(
            source_ref=row.source_ref,
            event_id=row.event_id,
            payload=normalized,
        )

        if result in {"APPENDED", "EXISTS_SAME_DIGEST"}:
            checkpoint_store.mark_delivered(
                source_ref=row.source_ref,
                event_id=row.event_id,
            )
        elif result == "EXISTS_DIFFERENT_DIGEST":
            raise SecurityInvariantViolation("EVENT_ID_CONTENT_CONFLICT")
        else:
            raise RetryableAuditDeliveryFailure()


def append_in_audit_store(event, authenticated_source, store):
    # authenticated_source do transport verifier cấp.
    if not source_is_allowed(authenticated_source, event["event_type"]):
        raise UnauthorizedAuditSource()

    safe = validate_and_minimize(event)
    return store.insert_if_absent_or_compare_digest(
        source=authenticated_source,
        event_id=safe["event_id"],
        payload=safe,
    )
```

### Ba điều kiện quan trọng

- **Idempotent append:** cùng `(source,event_id)` cùng nội dung có thể nhận lặp mà không tạo hai evidence; **cùng ID khác nội dung** phải cảnh báo, không âm thầm bỏ qua.
- **Checkpoint đúng:** sau khi sink commit (hoặc trả xác nhận hợp lệ); nếu relay crash giữa append và checkpoint, lần sau gửi lại và ingestor dedup.
- **Không bỏ qua backlog:** có chỉ số số event chưa gửi, tuổi event cũ nhất, retries, DLQ/poison events, và quy trình repair có quyền.

### Vấn đề ordering

Không dùng một timestamp do producer tự gắn để kết luận **thứ tự toàn cục** giữa nhiều service. Nếu cần xác minh thứ tự trong một stream, cần **sequence do nguồn có thẩm quyền tạo**, transaction/commit position hoặc một giao thức sequencing phù hợp. Global total order là yêu cầu mạnh, không xuất hiện chỉ vì event được lưu trong một bảng.

### Vấn đề “exactly once”

Không khẳng định end-to-end exactly-once khi có network, DB, broker và audit sink độc lập. Có thể đạt **effectively-once observable append** trong giới hạn một sink với unique constraint và dedup, nhưng producer side effect và transport vẫn có thể retry. Mô tả rõ phạm vi và test lỗi giữa từng bước.

## 15. Đọc và phủ nhận quyền: không phải mọi audit event đi qua business outbox

Với **read operation**, có thể không có business DB write. Với **DENY**, transaction business thường không được phép tạo. Vì vậy chỉ dựa trên outbox của các thay đổi nghiệp vụ sẽ bỏ sót:

- Đăng nhập thất bại, credential stuffing.
- Đọc một hồ sơ nhạy cảm.
- Download hoặc phát signed URL.
- Truy vấn search/index theo scope.
- Thử cấp quyền nhưng policy từ chối.
- Truy cập storage trực tiếp ngoài API.
- Sử dụng credential đã bị thu hồi.
- Thay đổi cấu hình hạ tầng ngoài business DB.

### Kiến trúc bổ sung

```mermaid
flowchart LR
    CL["Client"] --> AUTH["Authn/Authz boundary"]
    AUTH -->|"Decision outcome"| SEC["Protected security event producer"]
    AUTH -->|"ALLOW + resource scope"| READ["Business read path"]
    READ -->|"Storage access"| OBJ[("Private object storage")]
    OBJ -.->|"Provider access evidence"| LOG["Independent access source"]
    SEC --> ING["Audit ingestor"]
    LOG --> ING
    ING --> AUD[("Audit store")]
```

**Nguyên tắc:** audit event từ PDP/PEP hoặc storage cần nguồn identity được xác minh, ngữ nghĩa rõ và **không giả vờ “download hoàn tất”** chỉ vì có `ALLOW`. Một response streaming có thể bị ngắt sau một phần bytes; event cần diễn đạt điều hệ thống thật sự biết.

### Khi đường audit bắt buộc không sẵn sàng

Ví dụ đọc hồ sơ nhạy cảm yêu cầu **durable access evidence trước khi phát dữ liệu**, design có thể chọn ghi một sự kiện bền ở store riêng trước bước phát. Nếu không thể, request có thể phải bị từ chối hoặc giảm chế độ theo policy.

Không nên áp “fail closed” tuyệt đối cho mọi telemetry như health request nếu không có yêu cầu; nhưng **không được bỏ audit bắt buộc và vẫn tuyên bố đã chứng minh đầy đủ**.

## 16. Bảo vệ nguồn identity, approval và delegation

Một audit event chỉ hữu ích khi phân biệt ai **yêu cầu**, ai **thực thi**, ai **phê duyệt** và ai là **effective subject**.

### Ví dụ administrator qua automation

```text
Human operator A:
  Khởi tạo thay quyền trong hệ thống quản trị

Approver B:
  Phê duyệt theo quy trình separation of duties

Automation workload C:
  Dùng identity riêng để thực thi

Affected subject D:
  Người nhận role mới

Audit phải có:
  actor_ref=A
  approver_ref=B
  workload_ref=C
  target_ref=D
  action=role:grant
  outcome=COMMITTED/FAILED/UNKNOWN
```

Nếu event chỉ ghi `actor=service-admin`, điều tra không biết human nào chịu trách nhiệm. Ngược lại, nếu service tin `X-Actor-Id` do client tự khai, attacker có thể ghi sai attribution.

### Khi có delegation

Cần ghi: grantor, grantee, scope, expiry, effective principal, approver nếu áp dụng, chính sách và kết quả. Không log raw bearer credential/delegation token. **Được ủy quyền** cũng không có nghĩa có quyền tùy ý trên mọi resource: vẫn cần kiểm action/resource/context.

### Break-glass

Tác vụ khẩn cấp cần:

- Identity cá nhân được xác minh, không dùng account chung nếu có thể.
- Mục đích, phạm vi, thời hạn, approval phù hợp.
- Audit tách khỏi kênh người sử dụng có thể xóa.
- Thu hồi quyền sau sự cố và điều tra hậu kiểm.
- Không cho người dùng break-glass tự xóa evidence về lần sử dụng quyền đó.

## 17. Append-only và tamper-evident không phải một khái niệm

**Append-only** nghĩa là giao diện/role bình thường chỉ thêm event, không sửa/xóa event đã nhận. Nhưng điều đó không chứng minh admin, owner, backup operator hoặc người có quyền vào hạ tầng không thể can thiệp.

**Tamper-evident** là khả năng phát hiện một số thay đổi sau ghi thông qua digest, hash chain, chữ ký, external anchors hoặc cơ chế tương đương.

**Tamper-proof** là khẳng định rất mạnh, thường không phù hợp nếu chưa chứng minh toàn bộ threat model, quyền admin, physical access, key security và retained copies.

### Hash chain đơn giản

```text
event_1:
  h1 = H(domain || canonical(event_1) || h0)

event_2:
  h2 = H(domain || canonical(event_2) || h1)

event_3:
  h3 = H(domain || canonical(event_3) || h2)
```

Nếu event_2 bị sửa mà `h3` và một anchor đáng tin đã được lưu ngoài miền kiểm soát attacker, việc xác minh chuỗi có thể phát hiện sai khác.

### Giới hạn không được bỏ qua

- Nếu attacker có quyền **viết lại cả event lẫn toàn bộ chain và anchor**, hash chain tự nó không bảo vệ.
- Nếu producer vốn bị compromise, event giả vẫn có thể được băm/ký hợp lệ.
- Nếu attacker **bỏ tạo event ngay từ đầu**, hash chain không thể chứng minh hoạt động chưa từng xảy ra.
- Nếu key ký bị lộ, chứng cứ ký mới không còn độ tin cậy như thiết kế.
- Canonical serialization, version, key rotation, order và partition phải được chuẩn hóa.
- External anchoring, timestamping hoặc signing tăng khả năng kiểm chứng nhưng có chi phí vận hành/retention.
- Các event hợp lệ đến trễ/out of order cần chính sách sequence rõ; không băm dựa trên thứ tự nhận một cách tùy tiện rồi gọi đó là thứ tự thực thi.

### Bằng chứng độc lập

Để phát hiện omission/forgery ở app, có thể **đối soát** với:

- DB transaction log/CDC hoặc trigger có quyền riêng.
- IAM/IdP change logs.
- Storage access/management events.
- KMS usage records.
- Provider payment receipts.
- Service-to-service gateway events.
- Policy decision events từ thành phần khác.

Mỗi nguồn có trust boundary riêng. **Nhiều nguồn trong cùng credential/admin domain** không tự tạo độc lập.

## 18. Xử lý lỗi: audit sink unavailable thì nghiệp vụ làm gì?

Đây là quyết định liên quan **confidentiality, integrity, availability và trách nhiệm giải trình**. Không có một chính sách chung cho mọi sự kiện.

| Loại thao tác | Khi sink unavailable | Nguyên tắc |
| --- | --- | --- |
| Metrics/diagnostic thông thường | Có thể sampling/drop theo policy | Không đẩy raw data sang fallback |
| Thao tác đọc dữ liệu công khai | Có thể tiếp tục nếu không yêu cầu audit bắt buộc | Không làm hỏng availability vô lý |
| Login thất bại | Cần abuse counters/detection phù hợp | Không mất tín hiệu tấn công không kiểm soát |
| Grant role admin | Cần evidence bền cùng commit hoặc từ chối | Không silent privilege grant |
| Thay trust anchor/KMS policy | Có thể cần approval và audit durable | Không cho đường admin bypass |
| Access hồ sơ đặc biệt nhạy cảm | Policy có thể yêu cầu durable access record | Không phát bytes rồi mới biết mất audit |
| Payment external side effect | Idempotency và receipt/reconcile quan trọng | Không kết luận FAILED khi outcome UNKNOWN |
| Audit ingestor overload | Backpressure, retry và bounded buffer | Không flush raw sensitive data tự do |
| Audit integrity verifier cảnh báo | Cô lập điều tra, đóng action nhạy cảm nếu cần | Không sửa history cho đẹp |

### Phân biệt hai lỗi

1. **Business DB unavailable:** không thể commit role grant hoặc outbox.
2. **Audit sink unavailable nhưng business DB còn:** transaction/outbox vẫn commit, relay gửi sau.

Trường hợp 2 có thể đáp ứng **yêu cầu evidence bền ở outbox** trong một số chính sách, nhưng **không thay thế yêu cầu audit store xác nhận trước khi hành động** nếu hợp đồng/regulation/thiết kế yêu cầu mức mạnh hơn.

### Không fail open

```text
Sai:
  audit_client.append(event) throws
  -> "bỏ audit cho đỡ lỗi"
  -> grant admin role and return SUCCESS

Đúng về nguyên tắc:
  Determine whether durable evidence is mandatory
  -> use approved outbox/independent buffer if sufficient
  -> otherwise stop/reject action
  -> preserve authorization checks and accurate outcome
```

Phải định nghĩa **failure policy trước incident**, không để người trực tự chọn tùy hứng một chế độ bypass không có approval.

## 19. Race, transaction, replay và event consistency

### Case 1: app ghi business trước, audit sau

```text
UPDATE role_grants COMMIT
process crashes
INSERT audit_events chưa thực hiện

Kết quả: đã thay quyền nhưng thiếu audit.
```

**Giải pháp** khi cùng DB transaction: outbox hoặc trigger có kiểm tra và bền. Nếu business và audit sink khác DB, vẫn cần relay/reconcile.

### Case 2: audit trước, business sau

```text
audit write: role_grant.committed
business transaction: ROLLBACK

Kết quả: audit nói đã commit nhưng thực tế chưa cấp role.
```

**Giải pháp:** sự kiện `requested` hoặc `decision` tách `committed`; outcome cần liên kết commit thực.

### Case 3: relay timeout sau sink commit

```text
Relay -> audit sink: append E1
Sink commits E1
ACK bị mất
Relay gửi lại E1

Kết quả mong muốn:
  E1 chỉ xuất hiện như một logical event,
  duplicate được nhận diện mà không bỏ sự kiện khác.
```

### Case 4: event ID đụng nhưng payload khác

Không được coi hai payload khác nhau với cùng ID là duplicate lành tính. **Ingestor phải phát cảnh báo và không âm thầm ghi đè**. Sử dụng source namespace và payload digest/canonical form theo chính sách.

### Case 5: ordering liên quan quyền

```text
grant G1 COMMITTED
revoke G1 COMMITTED

Audit event revoke đến sink trước grant do relay khác tuyến.
```

Nếu hệ thống kết luận “quyền vẫn active” bằng thứ tự ingest, sẽ sai. Cần **nguồn state/transaction version**, event sequence theo stream và reconciliation thay vì đoán từ arrival time.

### Case 6: outbox backlog vô hạn

Nếu audit sink outage, outbox phình to có thể làm đầy business DB, gây outage. Cần **size budget, age alarm, retry policy, bounded admission và capacity plan**. Không xóa outbox chưa gửi để “tránh đầy” nếu yêu cầu evidence bắt buộc; có thể cần dừng/throttle những hoạt động nhạy cảm.

## 20. Phân tách quyền khi dùng cùng database

Một số đội muốn dùng cùng PostgreSQL instance cho business và audit để dễ giao dịch. Điều đó **có thể hợp lý cho một mức threat model nhất định** nhưng phải nêu giới hạn.

### Mức bảo vệ thường đạt

- Một SQL injection sử dụng **application credential** không được UPDATE/DELETE bảng evidence nếu grants thực thi đúng.
- Audit ingestion không tự UPDATE role_grants.
- Có thể dùng transaction/outbox hoặc trigger với atomicity cục bộ.
- DBA có thể quản lý backup và replication từ một nền tảng.

### Mức chưa đạt

- DB superuser/owner compromise có thể sửa cả business và audit.
- Cùng một failure domain (database outage/disk corruption).
- Người có quyền DDL/migration có thể thay trigger hoặc schema.
- Một backup/restore cũ có thể làm mất event mới nếu không có sink độc lập.
- Nếu app process dùng chung connection pool role admin, phân tách trên giấy vô nghĩa.

### Khi cần tách sâu hơn

Xét **audit store ở ranh giới độc lập hơn** và backup/retention/key policy riêng khi cần bảo vệ trước:

- Compromised application service hoặc deploy pipeline.
- Administrator quyền rộng của business DB.
- Lỗi storage/disk corruption ảnh hưởng một vùng.
- Nhu cầu điều tra sự cố ngay trên hệ thống business bị chiếm.
- Yêu cầu chứng cứ có thể đối soát từ nơi không phụ thuộc nguồn bị nghi.

**Không có boundary nào tự giải quyết mọi insider threat.** Hãy ghi rõ attacker giả định có quyền gì và ai vẫn có thể xóa evidence.

## 21. Audit query và phân quyền người đọc

Một sai lầm là tách quyền ghi nhưng cho mọi developer đọc toàn bộ audit vì “chỉ là metadata”.

Event có thể chứa:

- Identity người dùng/nhân viên và lịch sử hoạt động.
- Tên role đặc quyền hoặc approval chain.
- Tenant/resource references có thể liên kết tới hồ sơ nhạy cảm.
- Vị trí, địa chỉ IP hoặc thiết bị theo chính sách.
- Thông tin bảo mật vận hành có thể giúp kẻ tấn công dò cấu trúc hệ thống.

### Nguyên tắc cấp quyền đọc

1. **Purpose-based access:** SOC, auditor, support, service owner có nhu cầu khác nhau.
2. **Tenant/incident scoping:** query không trả sự kiện tenant B cho support tenant A.
3. **Field minimization:** không phải mọi người cần actor IP, approver hoặc dữ liệu nhạy cảm.
4. **JIT/break-glass:** quyền điều tra rộng có TTL, approval và evidence.
5. **Audit the auditor:** truy vấn/download/export audit cần được ghi ở kênh riêng phù hợp.
6. **Export controls:** hạn chế bulk export, sao chép dữ liệu sang laptop hoặc hệ ngoài.
7. **Retention:** theo mục đích, chính sách và nghĩa vụ áp dụng; không giữ tất cả vĩnh viễn.
8. **Không dùng raw audit record làm HTTP response debug** cho client chưa xác thực.

Nếu audit API dùng một tài khoản SELECT tất cả rồi **chỉ filter tenant ở UI**, attacker có thể bypass qua API hoặc query khác. Cần enforcement server-side, DB role/RLS/view khi phù hợp và test negative.

## 22. Quyền riêng tư: audit có ích mà không biến thành kho dữ liệu thừa

**Accountability không đồng nghĩa ghi toàn bộ request/response.** Một hệ thống log chứa password/OTP/token là một đường lộ mới, dù file được đặt tên “audit”.

### Mẫu thay thế

| Nhu cầu | Tránh ghi | Ghi tối thiểu |
| --- | --- | --- |
| Login thất bại | Password/OTP, toàn bộ body | Principal target ref nếu policy cho phép, reason code, source category |
| Đổi role | Access token, full user profile | Actor/approver/workload/role/target/action/outcome |
| Tải tài liệu | Raw PDF, signed URL | Object ref, actor, action, access result |
| Chỉnh hóa đơn | Toàn bộ row cũ/mới | Field class, resource/version, commit ref; chi tiết riêng theo policy |
| Thanh toán | Dữ liệu thẻ/CVV | Payment ref, operation, provider outcome code |
| Policy failure | Exception với secret | `POLICY_UNAVAILABLE`, policy version, request ID |
| KMS use | Private key và plaintext message | Key ref/version, operation type, decision |
| Incident/break-glass | Credential hoặc forensic dump | Approval, scope, start/end, action, evidence reference |

### Có thể pseudonymize actor không?

Có, khi phù hợp mục đích và khả năng đối soát. Nhưng một pseudonymous stable ID vẫn có thể liên kết hành vi hoặc tái nhận dạng khi kết hợp với mapping/metadata. Bảo vệ mapping, quyền và retention. Đừng hash email bằng SHA thường rồi kết luận đã vô danh.

### Đường phụ

Application log, reverse proxy access log, ORM slow query, traces, metrics, queue, DLQ và incident exports có thể chứa thông tin mà audit schema đã loại bỏ. **Review cả pipeline**; tách writer của audit store không chữa tự động các đường rò khác.

## 23. Retention và xóa evidence: append-only không nghĩa là giữ vô hạn

**Append-only trong vòng đời ghi thông thường** và **xử lý retention theo chính sách** là hai yêu cầu có thể cùng tồn tại.

- Business app không được xóa audit event tùy ý.
- Audit ingestor không được đổi sự kiện cũ vì caller yêu cầu.
- Retention service có thể phải xóa/anonymize/archive các event đến hạn bằng quyền và workflow riêng.
- Legal hold hoặc nghĩa vụ điều tra có thể thay đổi điều kiện xử lý theo quy định áp dụng.
- Hoạt động retention và thay đổi cấu hình retention phải được ghi evidence phù hợp.
- Backup/snapshot/export của audit store phải có lifecycle và quyền riêng.
- Sự kiện đã mất khỏi searchable index chưa chắc biến mất khỏi bản backup hoặc archive.

### Minh họa quy trình retention

```text
Event ingestion:
  append_only -> active searchable retention -> archive if required
  -> retention eligibility review
  -> approved lifecycle operation
  -> deletion/anonymization evidence under separate policy

Không có:
  application_writer -> DELETE audit_events WHERE actor = current_admin
```

**Không tự đưa một con số ngày chung** vào mọi sản phẩm. Nhu cầu chứng cứ, dữ liệu cá nhân, khách hàng, luật/quy định và loại sự kiện cần được phân loại trước.

## 24. Tính toàn vẹn, thứ tự và khả năng kiểm chứng khi khôi phục

Sau DB restore hoặc incident, cần tránh **hồi sinh quyền cũ nhưng mất audit mới**.

### Tình huống

```text
10:00 Snapshot business DB B
10:08 User A bị thu hồi role admin; audit event R1 được ghi
10:12 Primary lỗi; team restore business DB về 10:00
10:20 Audit store vẫn có R1
```

Nếu business DB khôi phục role admin của A từ 10:00, trong khi audit store chứng minh revoke lúc 10:08, hệ thống **chưa ở trạng thái an toàn** dù restore chạy không lỗi.

### Yêu cầu khôi phục

- Đối soát policy/role/revocation theo **nguồn có thẩm quyền hiện hành**; không tự tin snapshot cũ.
- Kiểm event outbox đã commit gần recovery point, event audit đã ingest và checkpoint relay.
- Không cho relay phát lại event với ID mới gây hiểu nhầm thành hai thay đổi độc lập.
- Verify backup integrity, source provenance và key trust.
- Kiểm tra event gaps và sequence/commit ref nếu có; ghi `UNKNOWN` thay vì bịa thời gian.
- Không dùng việc xóa audit để “làm khớp” business state đã restore.
- Rebuild derived state/cache quyền nếu có nguy cơ stale.
- Khôi phục service bằng security gates và negative authz tests trước khi mở full traffic.

### Độc lập vùng khôi phục

Nếu cả business backup và audit backup bị một account compromise xóa được, separation yếu. Đánh giá nơi lưu ngoài vùng sự cố, quyền snapshot/restore, khả năng chống xóa và key escrow/recovery. Nhưng không tuyên bố “đã đặt ở region khác nên không thể bị sửa”.

## 25. Phát hiện sự kiện thiếu hoặc bị sửa

Một hệ audit khỏe không chỉ lưu event; nó phải **phát hiện khoảng trống**.

### Các loại gap

| Gap | Nguyên nhân khả dĩ | Hướng đối chiếu |
| --- | --- | --- |
| Business row đổi, không có outbox | Bypass API/trigger, admin sửa DB | DB changes/CDC, privileged audit |
| Outbox có, sink không có | Relay backlog, filter lỗi, permission | Outbox-to-sink reconciliation |
| Sink có event, business row không còn | Restore, compensation, data correction | Source version/transaction history |
| Duplicate IDs | Retry, collision hoặc replay | Unique constraint + payload digest |
| Same ID, changed payload | Tampering hoặc producer bug | Alert integrity; không silent overwrite |
| Event sequence nhảy số | Lost event, partition, sampling | Check source sequence và retention |
| Actor không đáng tin | Client-supplied identity hoặc shared account | Verify source/identity chain |
| Ingest lag tăng | Sink/queue quá tải | Capacity, retry, throttling |
| Signature/anchor mismatch | Tampering, key/config mismatch | Independent verification và incident |

### Mẫu đối soát định kỳ

```text
For each critical business change within review window:
  find transaction/outbox event and authoritative state
  verify event exists or is in a bounded delivery backlog
  verify source identity and stable event_id
  verify audit sink accepted identical event
  report gaps, duplicates and mismatches
  raise incident when invariant cannot be demonstrated
```

**Hạn chế:** nếu một attacker có thể thay cả DB state, outbox và tất cả nguồn đối chiếu, chỉ đối soát nội bộ có thể không phát hiện. Cần threat model và nguồn độc lập đáng tin hơn khi mức rủi ro đòi hỏi.

## 26. Monitoring và SLO cho pipeline audit

Cần đo cả **business availability** và **evidence availability**; tránh pipeline audit chết âm thầm.

| Metric | Phản ánh | Hành động khi xấu |
| --- | --- | --- |
| Outbox oldest age | Độ trễ event chưa gửi lâu nhất | Kiểm relay/sink/dependency |
| Outbox pending count/bytes | Backlog và nguy cơ đầy DB | Backpressure, capacity, degraded policy |
| Ingestion success/error | Sink nhận sự kiện ra sao | Alert, retry và kiểm source IAM |
| Duplicate count | Retry/idempotency hoạt động | Phân biệt dự kiến và bất thường |
| ID-content conflict | Cùng ID khác payload | Security alert; giữ evidence |
| Integrity verifier failures | Hash/anchor/manifest lệch | Tạm dừng kết luận, điều tra |
| Critical event coverage | Có evidence cho actions bắt buộc? | Reconciliation và route coverage |
| Unauthorized audit mutations | Bất thường IAM/DB permissions | Incident và cách ly quyền |
| Audit query/export activity | Ai đọc/xuất evidence | Điều tra lạm dụng quyền |
| Relay decision latency | Có gây ảnh hưởng service? | Quản lý connection/timeout |
| Storage retention progress | Event đến hạn được xử lý hợp lệ | Tránh tích dữ liệu vô hạn |
| Cross-tenant query denials | Guard reader có được thực thi | Alert khi có dấu hiệu abuse |
| Signed/anchored batch freshness | Anchor có còn cập nhật | Verify outage hoặc key issue |

### Phân loại sự kiện bảo mật bắt buộc

Không đặt mỗi request ID làm **metric label** hay lưu raw token trong log để debug; dùng aggregated labels theo action class, source, result, environment và policy version. Log incident phải tách **evidence record** và **debug payload** theo mức nhạy cảm.

### SLO gợi ý

Định nghĩa mục tiêu theo tổ chức, ví dụ:

- Thay quyền đặc quyền không được commit thiếu evidence bền theo contract.
- Event critical phải đến audit store trong một độ trễ đã duyệt và có alarm khi vượt.
- Mọi truy vấn/export audit nhạy cảm có người chịu trách nhiệm và event phù hợp.
- Với mỗi event type critical, các đường trực tiếp/gián tiếp đã được kiểm tra coverage.

Không tự chọn ngưỡng phút/giây rồi gọi đó là mức bảo đảm chung; cần load test, RTO/RPO, điều kiện vận hành và rủi ro.

## 27. Threat model: tách audit writer và application writer

Cách phân tích hữu ích là xét **ai có thể làm thay đổi gì** khi có một trong các thành phần bị compromise.

### Những câu hỏi cần trả lời

1. Một kẻ có **application credential** có thể UPDATE/DELETE audit không?
2. Kẻ có application process có thể **làm mất event bằng cách bỏ gọi audit** không? Có DB trigger/CDC/independent source phát hiện?
3. Một kẻ có **audit ingestor credential** có thể UPDATE role_grants hoặc DELETE audit không?
4. Một **DB owner/superuser** có thể DROP trigger, sửa bảng hoặc tắt CDC không? Có kiểm soát/audit riêng không?
5. Ai có thể **rotate/revoke audit signing key**, sửa retention hoặc xóa backup?
6. Event actor/approver/tenant có đến từ ranh giới xác thực không?
7. Relay có thể bỏ, đổi thứ tự hoặc thay payload mà không bị phát hiện không?
8. Application có thể giả source identity của audit ingestor hoặc gọi admin endpoint không?
9. Một log event có thể chứa secret hoặc injection để đánh lừa investigator không?
10. Khi mất sink, application có chuyển sang **allow-all** hay commit privilege change thiếu evidence không?
11. Có khả năng lạm dụng **audit export** để lấy lịch sử tenant khác không?
12. Restore backup có gây mất event/revocation và làm nhầm outcome không?

### Ma trận mối đe dọa

| ID | Tài sản/đường | Mối đe dọa | Kiểm soát/đối soát |
| --- | --- | --- | --- |
| T01 | App DB role → audit store | App tự xóa event | DB grants, separate identity/store |
| T02 | App → outbox | Bỏ/giả event | Commit coupling + DB-level source đối chiếu |
| T03 | Audit writer → business DB | Ghi thay đổi role trái phép | No business writes, scope IAM |
| T04 | Relay → audit sink | Sửa payload khi chuyển | Authenticated source, digest, schema, integrity monitor |
| T05 | DB owner → trigger | Tắt audit khi thay quyền | Privileged DDL audit, independent source, SoD |
| T06 | Admin → retention | Xóa chứng cứ vụ mình | Separate retention authority, approval, audit |
| T07 | Client → actor field | Giả actor/approver | Verified identity/delegation boundary |
| T08 | App commit → network failure | Business commit thiếu audit sink | Outbox + backlog + failure policy |
| T09 | Relay ACK mất | Duplicate events | Stable event ID, dedup digest |
| T10 | Retry same event ID with changed bytes | Hidden tampering | Reject/alert ID-content conflict |
| T11 | Cross-tenant audit read | Lộ hoạt động của tenant khác | Query API authz, field minimization |
| T12 | Raw request in event | Lộ credential/PII | Schema allow-list, canary tests |
| T13 | Audit sink outage | Silent privilege grant | Durable evidence policy, degraded mode |
| T14 | Outbox backlog huge | Full DB, availability loss | Size/age budgets, throttle |
| T15 | Event order mismatch | Diễn giải sai revoke/grant | Authoritative version/sequence/reconciliation |
| T16 | Backup restore | Hồi sinh role đã thu hồi | Independent revocation journal, recovery gate |
| T17 | Break-glass compromise | Vừa thay state vừa xóa log | Separate operator approval, TTL, evidence boundary |
| T18 | Audit key compromise | Forge signed records | Scoped key, rotation, external anchor |
| T19 | Storage/admin compromise | Xóa bản sao evidence | Different failure/admin domain, immutable retention khi phù hợp |
| T20 | Alternate API/worker path | Không có audit event | Complete mediation, storage/provider logs |
| T21 | Log injection | Giả dòng audit | Structured schema, escape, viewer safety |
| T22 | CDC/trigger disabled | Coverage gap | DDL alerts, DB activity audit, reconciliation |

**Defense in depth** nghĩa là nếu app bị chiếm, event ở sink đã nhận khó bị sửa; nếu app bỏ tạo event, nguồn DB/IdP/provider độc lập giúp phát hiện; nếu sink bị lỗi, backlog và failure policy hạn chế mất chứng cứ. Không giải pháp đơn lẻ nào đảm bảo cả ba.

## 28. Ma trận kiểm thử dương/âm và fault injection

Kiểm thử phải thực thi bằng **credential thực của từng workload trong môi trường test**, dùng tenant/identity/secret giả. Không dùng dữ liệu khách hàng thật trong bài test.

| ID | Kịch bản | Kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| A01 | App writer INSERT business row hợp lệ | Commit theo quyền | Business DB |
| A02 | App writer UPDATE audit record | Bị từ chối | Effective DB permissions |
| A03 | App writer DELETE/TRUNCATE audit | Bị từ chối | DB/IAM error và unchanged audit |
| A04 | App writer ALTER audit schema | Bị từ chối | DDL privilege test |
| A05 | Audit writer UPDATE role_grants | Bị từ chối | Business DB permissions |
| A06 | Audit reader INSERT/DELETE event | Bị từ chối | Audit DB permissions |
| A07 | App có role membership ngoài dự kiến | Không được kế thừa admin | Role audit |
| A08 | Shared connection pool bị cấu hình dùng superuser | Test FAIL và báo privilege drift | Runtime credential |
| A09 | Cấp role hợp lệ + outbox trong cùng tx | Cùng commit; event đúng | Business/outbox |
| A10 | Transaction rollback giữa hai thao tác | Không role grant, không `committed` outbox | DB transaction |
| A11 | Direct SQL update bypass API | Trigger/CDC phát hiện hoặc finding được ghi | Independent DB evidence |
| A12 | App bị mô phỏng bỏ gọi audit | Coverage/reconciliation tìm thấy gap | Outbox/DB comparer |
| A13 | PDP DENY cấp role | Không grant; event decision đúng policy | Policy + DB + audit |
| A14 | PDP timeout | Không cấp role theo fail secure | DB, outbox, API |
| A15 | Audit sink unavailable sau DB commit | Outbox tồn tại, relay retry và backlog alarm | Outbox/metrics |
| A16 | Audit bắt buộc không bền | Sensitive action bị từ chối/hoãn theo policy | Side effects |
| A17 | Relay crash sau sink append trước checkpoint | Một logical event, không mất event | Sink unique ID + checkpoint |
| A18 | Hai relays gửi cùng event | Dedup an toàn theo semantics | Concurrent ingestion |
| A19 | Cùng event ID, payload khác | Reject/alert, không overwrite | Conflict audit |
| A20 | Outbox state quá hạn/poison event | Có DLQ/review, không xóa không dấu | Alert và evidence |
| A21 | Thứ tự grant/revoke arrival đảo | Reconcile version đúng | Identity state/audit |
| A22 | App forge actor_ref từ header client | Verified identity áp đúng | Verifier + audit |
| A23 | Delegation human→workload | Actor/workload/approver phân biệt | Event schema |
| A24 | Audit reader tenant A truy vấn B | Không trả B | Query API, DB/RLS |
| A25 | Support export audit toàn bộ tenant | Cần approval, scope và audit export | IAM/query log |
| A26 | Raw bearer canary trong request/exception | Không có canary trong audit/log sink | E2E canary test |
| A27 | CRLF/control chars trong error | Không giả được event khác | Serializer/viewer |
| A28 | DB restore snapshot trước revoke | Role revoke vẫn có hiệu lực | IAM/revocation/source |
| A29 | Tamper event trong test store | Integrity verifier phát hiện | Anchor/hash report |
| A30 | Tamper both event and local hash, external anchor unchanged | Bị phát hiện | Independent anchor |
| A31 | Xóa audit backup bằng app credential | Bị từ chối | Cloud/IAM |
| A32 | Retention admin xóa ngoài policy | Bị từ chối/audit | Lifecycle controls |
| A33 | DB admin disable trigger | Independent privileged DDL evidence | Platform audit |
| A34 | Audit store full hoặc slow | Backpressure, policy đúng, không log raw | Load/fault test |
| A35 | Burst event/huge payload | Schema/size quotas và fairness | Ingest metrics |
| A36 | Producer workload sai audience | Audit ingestor từ chối | Authenticated transport |
| A37 | Signed event key bị thu hồi | Không chấp nhận nguồn/ký mới trái policy | Key verification |
| A38 | 100 đồng thời trên một role grant | CAS/idempotency, outcome/evidence đúng | DB state, audit events |
| A39 | Same request retry sau timeout | Không tạo nhiều grant không chủ đích | Idempotency ledger |
| A40 | Audit query fail trong incident | Không sửa evidence để “phục hồi” | Incident runbook |

### Given–When–Then

```text
Given: application_writer chỉ có quyền business update + outbox insert.
When: workload bị giả lập compromise thử DELETE evidence.audit_events.
Then: DB/storage từ chối.
And: bản ghi audit đã được nhận còn nguyên.

Given: một grant role và outbox event được tạo trong cùng transaction.
When: transaction rollback do version conflict.
Then: không grant role.
And: không có event role_grant.committed đã commit trong outbox.

Given: audit sink nhận event E nhưng relay mất ACK.
When: relay gửi lại E với cùng source và event_id.
Then: event không bị nhân logic.
And: nếu payload khác, hệ thống báo lỗi integrity.

Given: DB restore từ snapshot trước khi role của A bị thu hồi.
When: API được mở lại sau recovery.
Then: A không có lại quyền cũ.
And: revocation journal/nguồn identity được đối soát độc lập.
```

## 29. Python pytest minh họa privilege separation và relay

Ví dụ dưới là **pseudocode test fixtures**: không chạy nguyên trạng khi chưa có DB test, identity và sink tương ứng. Kiểm chứng ở production cần test thêm IAM/cloud storage, không chỉ fake.

```python
import pytest


def test_application_cannot_mutate_audit_history(
    application_connection, audit_event_fixture
):
    event_id = audit_event_fixture.id

    with pytest.raises(PermissionError):
        application_connection.execute(
            "DELETE FROM evidence.audit_events WHERE event_id = :id",
            {"id": event_id},
        )

    assert audit_event_fixture.still_exists()


def test_audit_writer_cannot_grant_business_role(
    audit_writer_connection
):
    with pytest.raises(PermissionError):
        audit_writer_connection.execute(
            "UPDATE business.role_grants "
            "SET role_ref = 'billing-admin' WHERE id = :id",
            {"id": "test-role-grant"},
        )


def test_committed_role_change_has_outbox(
    app_api, business_db, outbox, verified_admin
):
    response = app_api.grant_role(
        actor=verified_admin,
        target="test-user-A",
        role="billing-reader",
        idempotency_key="test-grant-1",
    )
    assert response.ok
    assert business_db.grant_exists("test-user-A", "billing-reader")
    event = outbox.find_by_operation("test-grant-1")
    assert event["event_type"] == "identity.role_grant.committed"
    assert event["outcome"] == "COMMITTED"


def test_relay_timeout_deduplicates_by_stable_id(
    relay, audit_store, committed_outbox_event
):
    event = committed_outbox_event
    relay.send_and_simulate_lost_ack(event)
    relay.retry_same_event(event)

    records = audit_store.by_source_and_id(
        event.source_ref, event.event_id
    )
    assert len(records) == 1
    assert records[0].digest == event.expected_digest
```

### Tại sao không chỉ dùng mock?

Một mock `AuditStore` có thể từ chối DELETE, nhưng nếu **production DB role** vẫn là admin, test giả không phát hiện. Phải chạy negative permission tests bằng **runtime credentials thực trong môi trường cách ly** và kiểm tra đúng DB/object/retention policy.

Cần kiểm thử cả **alternate routes**: legacy API, cron, migration, DBA console, queue consumer, import script, GraphQL, direct storage và incident tools. Một đường bypass đủ làm mất tính đầy đủ của evidence.

## 30. Diễn tập sự cố: compromised app writer và sink outage

**Tình huống giả lập:** identity API có lỗi thực thi và attacker chiếm quyền tương đương application service. Kẻ đó muốn cấp quyền admin cho tài khoản thử nghiệm và xóa dấu vết.

### Phần 1 — Xác nhận blast radius

- Application credential có quyền trên những business tables và outbox nào?
- Có quyền DELETE/UPDATE audit store không?
- Có quyền assume role audit ingestor, đọc secret vault hoặc KMS signing key không?
- Có direct DB/network path tới audit store hoặc backup admin API không?
- Có thể dùng migration/stored procedure để nâng quyền không?
- Có thể chặn hoàn toàn event production bằng việc tắt relay không?
- Source độc lập nào ghi DB/IAM/IdP/storage changes?
- Có ai có quyền truy vấn và đối soát những bằng chứng đó?

### Phần 2 — Audit sink bị gián đoạn

- App commit role grant có outbox không?
- Yêu cầu durable evidence theo policy đã được đáp ứng đến mức nào?
- Backlog tăng tới đâu, khi nào throttling/stop sensitive writes?
- Có người trực được báo và có khả năng reconcile?
- Khi sink phục hồi, relays có làm duplicate, đảo thứ tự hoặc bỏ event không?
- Có thể phát hiện một event ID bị gửi với nội dung khác không?

### Phần 3 — Recovery

- Thu hồi application credential, xây lại runtime sạch theo scope.
- Đối soát những thay đổi role và quyền thực từ nguồn có thẩm quyền.
- Không khôi phục grant đã bị thu hồi khi restore business DB.
- Kiểm tra integrity/audit gap từ event source và anchor độc lập.
- Chạy negative tests app cannot delete audit, audit cannot write business.
- Mở lại từng chức năng dựa trên evidence, không chỉ database healthy.

**Không cần sử dụng credential thật hoặc cố xóa dữ liệu sản xuất.** Diễn tập với DB test và event giả có thể chứng minh quyền, failure policy và gaps một cách an toàn.

## 31. Runbook xử lý mất bằng chứng hoặc audit bị can thiệp

### Khi có cảnh báo nghi sửa/xóa audit

1. **Tuyên bố và phân loại sự cố**, xác định scope/audit source liên quan.
2. **Hạn chế quyền** của identity bị nghi compromise, không tùy tiện xóa dấu vết điều tra.
3. **Bảo vệ bản sao evidence** theo incident/legal policy; không sao chép raw dữ liệu nhạy cảm ngoài scope.
4. Kiểm tra DB/cloud IAM/DDL/retention/key control plane.
5. Đối chiếu outbox, business DB commits, IdP/DB access, storage events và external anchors.
6. Xác định event nào PASS, event nào FAIL hoặc UNKNOWN; không bù lịch sử bằng event giả.
7. Áp failure policy: có thể đóng tạm role grant, key rotation, export nhạy cảm nếu evidence bắt buộc không đáng tin.
8. Sửa cấu hình quyền, rotate affected credentials và kiểm tra effective roles.
9. Khôi phục audit pipeline/relay với checkpoint và dedup đúng; không phát lại mù.
10. Viết timeline, unknowns, residual risk, owner, test và các thông báo theo chính sách.

### Khi audit store unavailable không nghi tấn công

- Phân biệt outage và compromise, nhưng **không mặc định sạch**.
- Đo backlog age/count và dung lượng DB/outbox.
- Kích hoạt degraded policy theo loại action; giữ authorization.
- Giới hạn retry/backoff để không làm sink tệ hơn.
- Khi sink phục hồi, chạy reconcile và kiểm integrity/retention state.
- Không tuyên bố recovery hoàn tất nếu còn critical event coverage gap.

## 32. ADR mẫu: tách audit writer và application writer

```yaml
# ADR minh họa, không phải cấu hình production.
decision_id: ADR-ACCOUNTABILITY-007
title: separate-business-writer-from-audit-writer
status: proposed
context:
  - multi-tenant-saas-with-privileged-role-changes
  - need-independent-evidence-for-sensitive-mutations
  - application-runtime-may-be-compromised
assets:
  - business-role-and-tenant-state
  - authorization-decisions
  - append-only-audit-evidence
  - audit-integrity-and-retention-policy
trust_boundaries:
  - client-to-verified-application
  - application-to-business-db-and-outbox
  - outbox-to-separate-audit-relay
  - relay-to-protected-audit-store
  - audit-store-to-scoped-investigator
invariants:
  - app-writer-cannot-update-or-delete-audit-history
  - audit-writer-cannot-modify-business-state
  - privileged-commits-have-durable-evidence
  - deny-and-unknown-do-not-grant-privilege
  - audit-reader-is-scoped-and-accountable
  - no-raw-credential-or-sensitive-payload-in-events
decisions:
  - runtime-identities-and-db-roles-separated
  - business-transaction-includes-append-only-outbox-event
  - audit-relay-uses-independent-workload-identity
  - audit-ingestor-validates-source-schema-and-event-id
  - sink-inserts-idempotently-and-detects-payload-conflicts
  - independent-evidence-for-bypass-and-privileged-db-changes
  - integrity-verification-and-retention-owned-separately
  - fail-secure-policy-for-mandatory-audited-operations
verification:
  - runtime-role-negative-privilege-tests
  - atomic-business-outbox-transaction-tests
  - sink-failure-and-relay-ack-loss-tests
  - cross-tenant-audit-reader-tests
  - audit-tamper-and-gap-detection-tests
  - restore-revocation-and-backlog-drills
residual_risks:
  - compromised-app-can-omit-or-fabricate-source-events
  - business-dba-can-affect-local-outbox-and-triggers
  - privileged-audit-admin-or-key-compromise
  - delayed-asynchronous-audit-delivery
  - external-side-effects-not-in-the-business-db-transaction
owners:
  - identity-service-owner
  - security-platform-owner
  - database-platform-owner
  - audit-governance-owner
```

### Tradeoffs cần ghi trong ADR

- **Latency:** không buộc mọi request chờ sink nếu durable outbox đáp ứng, nhưng phải chấp nhận eventual ingestion và backlog.
- **Complexity:** relay/checkpoint/dedup, source verification, retention, backup và monitoring là các thành phần phải vận hành.
- **Fault isolation:** audit store riêng có thể tăng resilience trước app compromise, nhưng thêm network/dependency.
- **Forensic strength:** append-only là kiểm soát truy cập; tamper evidence và nguồn quan sát độc lập cần nếu attacker có quyền cao.
- **Privacy:** record đủ giải trình mà không chứa raw dữ liệu nhạy cảm.
- **Retention:** ai có thể xóa đúng chính sách mà không cho ứng dụng tự xóa dấu vết?
- **Explicit non-goals:** không tuyên bố chống mọi root/admin hoặc exactly-once toàn hệ thống khi chưa có cơ chế.

## 33. Bài thực hành: thiết kế audit cho hệ thống thay role

**Bối cảnh:** Một SaaS lưu role grants trong PostgreSQL. Application sử dụng tài khoản `saas_admin` có quyền cả `role_grants` và `audit_events`. Audit được ghi bằng `logger.info("Grant %s to %s", request.body, user)`; khi Redis/PDP lỗi, hệ thống tạm trả ALLOW. Một queue dùng để gửi log sang SIEM nhưng không có stable event ID; nếu gửi lỗi, worker có thể bỏ message. Support đọc audit toàn tenant qua dashboard không kiểm soát scope. Một DBA có thể tắt trigger để sửa dữ liệu và xóa log.

### Nhiệm vụ

1. **Vẽ DFD** gồm client, IdP/verifier, API, PDP, business DB, outbox, relay, audit sink, query API, DBA và các backup.
2. **Ghi ít nhất 10 invariants** cho quyền ghi, attribution, tính đúng outcome, audit retention, đọc theo tenant và fail secure.
3. **Thiết kế runtime identities:** app_writer, outbox_relay, audit_ingestor, audit_reader, audit_retention và admin/approver.
4. **Viết ma trận quyền** SQL/IAM để app writer không sửa audit history và ingestor không sửa role grants.
5. **Chuyển direct logging sang structured events** với actor, workload, approver, target, role, action, decision, outcome, transaction ID; không raw request.
6. **Thiết kế transaction/outbox:** role grant và event cùng commit; giải thích giới hạn khi policy DENY và tác vụ đọc.
7. **Xây relay idempotent:** stable event_id, ACK mất, duplicated publish và same-ID/different-payload.
8. **Thiết kế nguồn độc lập** để phát hiện direct DB update bỏ qua ứng dụng, chẳng hạn DB activity audit/CDC đúng quyền.
9. **Viết failure policy:** audit sink outage, DB commit UNKNOWN, backlog full, policy timeout và break-glass.
10. **Thiết kế 12 test âm trở lên:** app DELETE audit, ingestor UPDATE role, trigger disabled, tenant audit read, token canary trong event, SQL role inheritance, replay, restore và audit backup deletion.
11. **Giải thích tại sao hash chain đơn lẻ không chống attacker** có quyền viết lại event và anchor.
12. **Viết ADR và kế hoạch vận hành** có owner, giới hạn, monitors, retention và diễn tập phục hồi.

### Gợi ý hướng giải

- **Không để application credential là DB owner** của audit schema. Dùng workload identity và grants cụ thể, đánh giá role inheritance và stored procedure.
- Ghi **business state + outbox** cùng transaction; relay riêng đọc outbox và ingestor append vào kho audit theo schema.
- Audit sink phải chống UPDATE/DELETE từ app và ingestor; privileged admin phải có quy trình riêng.
- Source phải xác minh **actor/approver/workload**; một event do app tự khai không đủ để chứng minh đã thực thi hành động.
- **DENY** và **read access** cần kênh evidence phù hợp, không tự suy ra từ transaction/outbox của write.
- Mất audit sink không được tự cho phép grant mới nếu policy yêu cầu evidence bền.
- Phân biệt **event arrived** với **action committed**; kiểm idempotency và reconciliation.
- Đánh giá **bản ghi dẫn xuất, privacy, tenant query, backup và retention** để audit không thành đường rò.
- Test bằng **credential thật của workload thử nghiệm**, quan sát DB/IAM/storage và event, không chỉ fake code.
- Không thể chống mọi admin compromise bằng một role mới trong cùng DB; cần threat model và nguồn evidence độc lập.

## 34. Những hiểu lầm thường gặp

**“Đặt audit và business ở hai table khác nhau là đủ.”** Không nếu app cùng role có UPDATE/DELETE cả hai.

**“Hai service dùng chung DB admin credential vẫn là tách quyền.”** Không. Tách logic code không tạo IAM separation.

**“Outbox là kho audit bất biến.”** Không. Outbox hỗ trợ atomic commit cục bộ; vẫn trong miền quản trị DB và có thể bị sửa/xóa nếu quyền sai.

**“Ứng dụng không thể xóa audit nghĩa là không thể thiếu sự kiện.”** Không. App compromise có thể bỏ tạo event hoặc giả trường; cần nguồn quan sát độc lập và reconciliation.

**“Ghi `ALLOW` là bằng chứng quyền đã được cấp.”** Sai. Quyết định policy và transaction commit là hai trạng thái khác nhau.

**“Một event audit có thể chứa mọi request để tiện forensic.”** Rủi ro cao vì chứa secret/PII; dùng schema tối thiểu và evidence references.

**“Hash chain làm audit không thể bị giả.”** Sai. Nếu kẻ tấn công có thể tạo event/đổi chain/anchor hoặc khóa ký, chain không chứng minh nguồn event là thật.

**“Redis queue bảo đảm exactly-once delivery.”** Không thể khẳng định chung; cần rõ semantics, ACK-loss tests, dedup và business idempotency.

**“Khi SIEM lỗi thì tắt audit vài phút để giữ dịch vụ.”** Chỉ có thể quyết định theo policy từng loại action; việc cấp quyền đặc quyền thiếu evidence có thể không được phép.

**“Mọi audit event đều phải cùng transaction với business DB.”** Không thực tế cho DENY, read, API ngoài DB hoặc external effects; cần nhiều nguồn và contract.

**“Người có quyền xem audit được xem mọi tenant.”** Sai. Audit chứa dữ liệu riêng và metadata bảo mật, cần reader scoping.

**“Chỉ cần cấp INSERT cho audit writer là bất biến vĩnh viễn.”** Chưa đủ nếu owner/superuser, admin/retention, backup hoặc key policy vẫn cho xóa/sửa.

**“Một lần chạy permission test bằng mock là đủ.”** Không. Phải test effective runtime grants, role inheritance và alternate routes.

**“Đã restore DB thì audit cũng khớp.”** Không nếu event sink độc lập hoặc revocation xảy ra sau backup; cần reconciliation.

**“Đã có `event_id` thì không bao giờ có duplicate.”** ID giúp dedup nếu sink thực thi unique key và compare digest; transport vẫn có thể gửi lặp.

**“Audit writer phải có quyền quản lý retention cho tiện.”** Không. Quyền xóa lưu trữ và quyền append là nhiệm vụ khác nhau cần giới hạn.

## 35. Checklist tách audit writer và application writer trước triển khai

- [ ] Đã viết threat model: application compromise, DB admin, audit ingestor, source identity, backup và insider.
- [ ] Có inventory các thao tác cần accountability: login/deny/read/write/role/grant/export/credential lifecycle.
- [ ] Các event type phân biệt request, decision, commit, failure, cancellation và outcome UNKNOWN.
- [ ] Có security invariants về attribution, completeness, integrity, confidentiality và availability của evidence.
- [ ] App writer **không có effective permission UPDATE/DELETE/TRUNCATE** kho audit đã nhận.
- [ ] Audit writer **không có effective permission UPDATE/DELETE business state**.
- [ ] Relay, ingestor, reader, retention admin, integrity verifier và operator có identity/scope riêng khi cần.
- [ ] Không dùng chung superuser, root credential, secret mount hoặc role membership phá ranh giới tách quyền.
- [ ] Business DB schema owner và audit schema owner được quản lý riêng theo chính sách.
- [ ] DB/default grants, sequences, SECURITY DEFINER, triggers, role switching và connection pools được review.
- [ ] App chỉ append outbox trong cùng transaction khi contract đòi hỏi durable evidence với business commit.
- [ ] Outbox không bị app UPDATE/DELETE chỉ vì tiện checkpoint; có relay/retention policy phù hợp.
- [ ] Không coi outbox là audit sink bất biến hoặc bảo đảm giao sự kiện tức thời.
- [ ] Có event IDs ổn định, schema version, source identity, payload digest và dedup semantics.
- [ ] Same-ID/different-payload là integrity alert, không bị bỏ qua như duplicate bình thường.
- [ ] Relay retry/backoff, ACK loss, crash, backlog, DLQ và event order có test.
- [ ] Có nguồn evidence cho read và DENY, không chỉ những thay đổi nghiệp vụ.
- [ ] Actor, approver, effective subject, workload và tenant được lấy từ ranh giới đáng tin.
- [ ] Event không chứa password, bearer token, key, raw request/response hoặc dữ liệu khách hàng không cần.
- [ ] Audit ingestor xác minh producer identity từ transport/trust boundary, không tin source_ref tự khai.
- [ ] Audit reader có quyền theo tenant/incident/purpose; bulk export và truy vấn nhạy cảm được audit.
- [ ] Retention/lifecycle quản lý riêng, có policy/legal hold và không mở cho app tự xóa chứng cứ.
- [ ] Nếu cần tamper evidence, có anchor/signature/key lifecycle và test phát hiện sửa/xóa.
- [ ] Có đối soát business DB/outbox/sink/IdP/CDC để phát hiện thiếu hoặc giả event.
- [ ] Kết quả policy `DENY/INDETERMINATE` không thành ALLOW khi audit/IdP/PDP lỗi.
- [ ] Thao tác đặc quyền có failure policy về durable evidence, không silent commit khi thiếu yêu cầu.
- [ ] Không để audit store outage gây backlog vô hạn mà không báo hoặc không có giới hạn tài nguyên.
- [ ] Recovery/restore đối soát revocation, role grants, event delivery và integrity, không xóa history cho khớp.
- [ ] Test bằng runtime credentials thật trong môi trường test: app không xóa audit, ingestor không sửa business.
- [ ] Có negative tests về direct DB path, migration, trigger disable, role inheritance và shared admin.
- [ ] Test quan sát side effect và audit records, không chỉ status code hoặc log string.
- [ ] Có metrics event age/count, coverage, integrity, unauthorized changes, query/export và retained copies.
- [ ] Có runbook audit outage/tampering và diễn tập khôi phục không làm mất bằng chứng.
- [ ] Có ADR với owner, tradeoffs, giới hạn, residual risks và bằng chứng nghiệm thu.
- [ ] Điều chưa kiểm chứng được đánh dấu `UNKNOWN` với owner; không tự kết luận hệ thống “tamper-proof”.
- [ ] Khi thay IAM, database, CDC, schema, retention, KMS hoặc audit vendor, có trigger review/test lại.

## Kết luận

**Tách audit writer và application writer** là một biện pháp kiến trúc quan trọng để **tách khả năng thay đổi trạng thái nghiệp vụ khỏi khả năng thao túng bằng chứng về sự thay đổi đó**. Thiết kế cần được thực thi bằng **identity, IAM/database grants, ranh giới tiến trình và trách nhiệm quản trị khác nhau**, không chỉ bằng hai class hoặc hai bảng trong cùng role admin. Với thao tác ghi quan trọng, **transactional outbox** giúp liên kết commit nghiệp vụ với event bền trong DB, trong khi **relay và ingestor riêng** đưa event vào audit store có quyền append hạn chế; các nguồn DB/IdP/storage độc lập, đối soát và tamper evidence giúp giảm những điểm mù do app bị compromise hoặc đường bypass. Đồng thời, cần xử lý **event ID, duplicate, lỗi sink, độ trễ, recovery, retention và privacy** mà không phóng đại tính đúng tuyệt đối. Khi kết hợp **least privilege, separation of duties, secure defaults, fail secure, complete mediation, minimized sharing và defense in depth**, hệ thống nâng khả năng accountability và điều tra mà không tự tạo đường lộ dữ liệu hoặc điểm lỗi mới.
