# Quyền truy cập audit: kiểm soát ai được xem lịch sử xác thực opaque token

**Quyền truy cập audit** (*audit access permissions*) là tập hợp quy tắc xác định **ai được xem, truy vấn, tải xuống, chia sẻ, quản lý hoặc xóa những bản ghi kiểm toán nào**, trong hoàn cảnh nào và với mức chi tiết bao nhiêu. Trong hệ thống OAuth 2.0, audit giúp điều tra việc phát hành access token, introspection, từ chối truy cập, thu hồi và sử dụng quyền. Tuy nhiên, chính audit cũng có thể trở thành **nguồn rò rỉ danh tính, quan hệ người dùng–ứng dụng, metadata quyền truy cập hoặc thậm chí credential** nếu người xem log có đặc quyền quá rộng.

Bài **“Quyền truy cập audit”**, thuộc chương **Privacy** trong module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, tập trung thiết kế **kiểm soát quyền đọc và vận hành audit** cho hệ thống dùng **opaque access token trong OAuth 2.0**. Authorization Server (AS) cấp và quản lý token; Resource Server (RS) thường xác minh bằng **introspection RFC 7662**. Audit ghi lại **sự kiện và quyết định**, còn quyền truy cập audit quyết định **ai được biết những sự kiện đó**. Người học sẽ liên hệ phân quyền audit với scope, audience, issuer, tenant, expiration, revocation, cache, khả năng chịu lỗi, nguyên tắc tối thiểu hóa dữ liệu và ứng phó sự cố.

> **Nguyên tắc cốt lõi:** **Được phép gọi API không đồng nghĩa được đọc audit của API đó.** Một access token có `scope=orders:read` không mặc nhiên cấp quyền xem lịch sử xác thực của mọi người dùng Orders. Một người có quyền đọc audit cũng không mặc nhiên được xem **raw access/refresh token, client secret, PII chi tiết, dữ liệu tenant khác hoặc toàn bộ bản ghi của AS**. Quyền **xem, tìm kiếm, xuất, quản trị cấu hình, xóa và truy cập khẩn cấp** phải được cấp và kiểm tra riêng.

## 1. Audit trong kiến trúc OAuth 2.0 là gì?

Một **audit event** là bản ghi có cấu trúc mô tả một hành động hoặc quyết định bảo mật đã xảy ra: ai/đối tượng nào yêu cầu, hệ thống nào xử lý, khi nào, kết quả gì và tham chiếu điều tra nào có thể dùng.

Ví dụ các sự kiện:

| Nguồn | Sự kiện | Câu hỏi điều tra |
|---|---|---|
| **AS token endpoint** | `oauth.token.issued` | Client nào được cấp token, qua grant nào, cho audience/scope nào? |
| **AS token endpoint** | `oauth.token.denied` | Vì sao một yêu cầu cấp token bị từ chối? |
| **AS introspection** | `oauth.introspection.completed` | RS nào hỏi trạng thái token, kết quả thuộc nhóm nào? |
| **AS revocation** | `oauth.token.revoked` | Token/grant nào bị vô hiệu, do ai hoặc chính sách nào? |
| **RS authentication** | `api.auth.verified` | Token có vượt xác minh `active`, issuer, audience, expiry không? |
| **RS authorization** | `api.authz.denied` | Quyền scope hoặc ACL nào bị thiếu? |
| **BFF/session service** | `session.revoked` | Phiên nào bị đóng, theo cơ chế nào? |
| **Client registry** | `oauth.client.disabled` | Ai thay trạng thái một OAuth client? |
| **Audit service** | `audit.record.viewed` | Ai vừa xem một bản ghi kiểm toán? |
| **Audit service** | `audit.export.created` | Ai tải một tập audit ra ngoài hệ thống? |

**Audit không phải toàn bộ application log.** Audit thường được tổ chức để giải trình hành động, truy vết quyền và bảo vệ tính toàn vẹn. Debug log có thể chứa stack trace, request details và dữ liệu không phù hợp để công bố cho người đọc audit.

### Hai câu hỏi độc lập

1. **Có ghi sự kiện không?** Đây là thiết kế event, độ tin cậy của pipeline và retention.
2. **Ai được đọc sự kiện?** Đây là thiết kế quyền truy cập, truy vấn, mức chi tiết, xuất dữ liệu và giám sát hành vi đọc.

Một hệ thống có event ghi đầy đủ nhưng dashboard cho mọi developer xem `sub` của mọi tenant **vẫn có lỗi privacy nghiêm trọng**.

## 2. Tại sao opaque token liên quan trực tiếp tới privacy của audit?

**Opaque access token** không tự mô tả nội dung cho RS. AS thường giữ bảng liên kết giữa một handle ngẫu nhiên và metadata như client, subject, scope, audience, expiry và revoked status. RS gọi **introspection RFC 7662** để nhận kết luận về token.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / BFF
    participant R as Resource Server
    participant A as Authorization Server
    participant L as Audit Pipeline
    participant V as Người đọc audit
    C->>R: Authorization: Bearer opaque-T
    R->>A: Authenticated POST /introspect token=T
    A-->>R: active, scope, aud, exp (metadata theo quyền)
    A->>L: Event introspection outcome (không raw T)
    R->>L: Event authorization decision (không raw T)
    V->>L: Yêu cầu xem lịch sử theo quyền
    L->>L: Xác thực, RBAC/ABAC, tenant, masking
    L-->>V: Chỉ event/field được phép
```

Sự kiện introspection có thể **không chứa raw token** nhưng vẫn tiết lộ:

- Người dùng nào (`sub`) có liên hệ với client/ứng dụng nào.
- Scope nhạy cảm như `payments:write` hay `admin:read`.
- Audience/API mà tổ chức đang sử dụng.
- Tần suất, thời điểm và vùng truy cập.
- Quyết định revoked/active, session hoặc client status.
- Quan hệ giữa một khách hàng và các tenant/đối tác.
- Dấu vân tay correlation cho phép liên kết nhiều request.

**Ẩn raw token mới giải quyết một phần nguy cơ.** Privacy của audit cần **kiểm soát người đọc metadata**, không chỉ giấu chuỗi credential.

## 3. “Quyền truy cập audit” không phải OAuth scope của token đang được kiểm tra

Phân biệt bốn lớp quyền:

| Lớp | Quyết định | Ví dụ |
|---|---|---|
| **Token issuance policy ở AS** | Client/người dùng được cấp token với quyền nào? | `orders:read` |
| **Token validation ở RS** | Access token có active, đúng issuer/audience/exp? | `active:true` + `aud=orders-api` |
| **Business authorization ở RS** | Principal có quyền xem tài nguyên nghiệp vụ không? | User A chỉ đọc order thuộc tenant A |
| **Audit access authorization** | Người điều tra có quyền đọc event nào/field nào không? | Tenant support xem event của tenant mình, không thấy raw PII |

Một nhân viên được phép gọi Orders API với token có `orders:read` **không có nghĩa** họ có `audit:read`.

Một nhân viên được cấp `audit:read` (nếu hệ thống dùng OAuth scopes cho audit API) **cũng chưa đủ** để xem mọi event: dịch vụ audit phải áp **tenant, event classification, purpose, resource ownership, row-level và field-level authorization**.

**OAuth scope là một điều kiện, không phải toàn bộ quyết định truy cập audit.** Không sử dụng `active:true` làm lý do tự động mở màn hình audit.

## 4. Tài sản cần bảo vệ trong audit

| Dữ liệu | Rủi ro khi bị xem trái quyền | Chính sách gợi ý |
|---|---|---|
| Raw access token | Bearer replay khi còn hiệu lực | **Không thu thập/không công bố** |
| Raw refresh token | Có thể xin token mới nếu đủ điều kiện | **Không thu thập/không công bố** |
| Client secret/private key | Giả mạo client/đọc bí mật | **Không thu thập/không công bố** |
| Introspection credential của RS | Đọc metadata token qua AS khi bị lộ | **Không thu thập/không công bố** |
| `sub` / user ID | Liên kết hành vi theo người dùng | Pseudonymize hoặc chỉ cấp theo nhiệm vụ |
| Email, username | PII trực tiếp | Tránh trong audit mặc định |
| `client_id` | Quan hệ khách hàng–ứng dụng/đối tác | Hiển thị có kiểm soát |
| `scope` | Cấu trúc phân quyền và hoạt động | Chỉ đúng vai trò/đối tượng |
| `aud` / API name | Topology dịch vụ, tài nguyên truy cập | Giới hạn theo resource/tenant |
| `issuer` | Miền tin cậy/identity provider | Cần cho correlation nhưng bảo vệ theo tenant |
| `exp` và `revoked_at` | Thời gian credential có thể dùng | Chỉ theo nhiệm vụ audit |
| Token fingerprint có khóa | Liên kết các sự kiện dùng cùng token | Giới hạn retention/search và quyền |
| IP, user-agent, device ID | Có thể định danh/định vị hành vi | Phân loại PII, tối thiểu hóa |
| Failure reason chi tiết | Lộ policy hoặc threat signals | Tách field nội bộ với field cho support |
| Audit reader identity | Ai đã truy cập dữ liệu nhạy cảm | Audit quyền truy cập audit; giới hạn người đọc |

**Không phải mọi metadata đều cần được coi như bí mật có thể dùng để login**, nhưng metadata vẫn có thể là **dữ liệu cá nhân hoặc thông tin an ninh nội bộ**. Chính sách truy cập phải dựa vào rủi ro thực tế và yêu cầu tổ chức.

## 5. Xác định actor: ai có thể cần đọc audit?

Một hệ thống sản xuất thường có nhiều nhóm với nhiệm vụ khác nhau:

- **Security analyst / SOC:** Điều tra dấu hiệu lạm dụng token, credential compromise hoặc bất thường giữa AS/RS.
- **Incident responder:** Tạm thời cần phạm vi rộng hơn khi có sự cố được phê duyệt.
- **Tenant administrator:** Xem event thuộc tenant quản lý và chỉ các trường được phép.
- **Customer support:** Hỗ trợ khách hàng trong case cụ thể, thường cần status/category hơn là toàn bộ PII.
- **Developer / SRE:** Chẩn đoán timeout, cache miss, lỗi cấu hình, thường không cần user identity trực tiếp.
- **Privacy/compliance officer:** Xem báo cáo mục đích, retention, access history, thường theo quy trình và phạm vi riêng.
- **Internal auditor:** Xem bằng chứng kiểm soát và các record có liên quan, thường chỉ đọc và export có kiểm soát.
- **External auditor/partner:** Chỉ thấy dữ liệu theo hợp đồng, thời hạn và phạm vi được cấp.
- **Service account:** Pipeline hoặc công cụ phân tích với quyền đọc máy–máy hẹp, hạn chế bulk export.
- **End user / data subject:** Có thể có kênh truy cập một phần dữ liệu về bản thân theo sản phẩm và luật áp dụng; **không xem trực tiếp kho audit nội bộ**.
- **Platform administrator:** Quản lý hạ tầng audit nhưng **không mặc nhiên có quyền xem nội dung** nhạy cảm.

### Câu hỏi phải trả lời trước khi cấp quyền

**Ai?** Principal đã được xác thực từ IdP/workload identity đáng tin.

**Vì sao?** Mục đích nghiệp vụ: xử lý ticket, điều tra, kiểm toán, vận hành.

**Đọc cái gì?** Tenant/issuer/event/time range/field/classification.

**Trong bao lâu?** Quyền cố định hay just-in-time; thời hạn và review.

**Có thể mang dữ liệu đi không?** UI view, API query, file export, forwarding, download.

**Ai giám sát thao tác ấy?** Event access-to-audit, cảnh báo và review.

## 6. Least privilege, need-to-know và separation of duties

**Least privilege:** chỉ cấp các quyền tối thiểu cần thiết cho nhiệm vụ hiện tại.

**Need-to-know:** dù đã có quyền theo vai trò, chỉ tiết lộ dữ liệu phù hợp **mục đích và case**.

**Separation of duties (SoD):** một người không nên tự tạo, che giấu, chỉnh sửa và xóa bằng chứng về chính hành động của mình mà không có kiểm soát độc lập.

| Khả năng | Nên tách khỏi quyền nào? | Lý do |
|---|---|---|
| Xem event đã redacted | Quản lý retention/xóa event | Người điều tra không tự xóa bằng chứng |
| Xem field nhạy cảm | Xem dashboard tổng hợp | Không mở PII cho mọi người vận hành |
| Tạo export | Chỉ xem UI | Export tạo bản sao có rủi ro cao |
| Đặt retention policy | Xóa/thay retention tùy ý không audit | Tránh tiêu hủy trái quy trình |
| Đặt legal hold | Thao tác hủy dữ liệu | Cần quy trình/quyền khác |
| Quản trị vai trò | Tự phê duyệt quyền mình | Giảm self-escalation |
| Disable client/revoke token | Truy cập/sửa audit của thao tác đó | Bảo toàn bằng chứng |
| Break-glass | Phê duyệt và đóng case | Cần giám sát độc lập sau sử dụng |

**“Read-only database access” chưa chắc an toàn.** Một câu `SELECT * FROM audit_events` vẫn có thể lộ hàng triệu event từ nhiều tenant. Người vận hành có quyền query thô cần được coi là đặc quyền nhạy cảm.

## 7. Mô hình quyền: RBAC kết hợp ABAC

**RBAC** quyết định theo vai trò: `security_analyst`, `tenant_support`, `auditor`, `audit_admin`.

**ABAC** bổ sung thuộc tính của principal, resource, hành động và ngữ cảnh:

| Nhóm | Thuộc tính | Ví dụ |
|---|---|---|
| Principal | `role`, `tenant_memberships`, `team`, `clearance`, `auth_strength` | Support thuộc tenant A, MFA đạt |
| Resource (audit event) | `tenant_id`, `issuer_id`, `classification`, `event_type`, `subject_ref` | Event của tenant B, mức restricted |
| Action | `view`, `search`, `export`, `view_sensitive`, `change_retention` | Bulk export |
| Context | `purpose`, `ticket_id`, `time_window`, `device_trust`, `expires_at` | Ticket INC-238, hiệu lực 30 phút |

Một chính sách có thể là:

```text
ALLOW audit.search if:
    principal authenticated
    AND principal has "audit.search" capability
    AND requested tenant is in principal.allowed_tenants
    AND requested time range within role limit
    AND purpose is approved for classification
    AND scope of returned rows and fields is constrained server-side
```

**Không tin `tenant_id` hay `role` do browser tự gửi** nếu không được xác minh qua identity/session và policy service.

### Vì sao cần cả RBAC và ABAC?

RBAC đơn thuần có thể tạo “vai trò support chung” nhìn thấy nhiều hơn mức cần thiết. ABAC buộc quyền truy cập đi kèm **tenant, case, thời hạn, sensitivity và mục đích**. Ngược lại, ABAC quá phức tạp dễ sinh lỗi nếu không có policy-as-code, test và deny-by-default.

## 8. Ma trận quyền gợi ý theo vai trò

Đây là **ví dụ thiết kế**, không phải danh sách vai trò OAuth hoặc yêu cầu pháp lý chuẩn.

| Actor/role | Xem summary | Search event | Xem PII đã phê duyệt | Export | Cấu hình retention |
|---|---|---|---|---|---|
| `tenant_support` | Trong tenant và ticket | Giới hạn case/thời gian | Không mặc định | Không | Không |
| `tenant_admin` | Trong tenant | Có giới hạn | Phụ thuộc loại dữ liệu | Có thể cần approval | Không |
| `service_sre` | Metrics/system outcomes | Theo service, data đã redact | Không mặc định | Không mặc định | Không |
| `soc_analyst` | Phạm vi điều tra được cấp | Có, theo purpose | JIT/approval nếu nhạy cảm | JIT/approval | Không |
| `incident_responder` | Phạm vi incident | Có, thời hạn ngắn | Break-glass/JIT với audit | Theo incident policy | Không |
| `internal_auditor` | Báo cáo được cấp | Có giới hạn | Theo yêu cầu kiểm toán | Có kiểm soát | Không |
| `privacy_officer` | Privacy oversight | Theo case/policy | Có thể cần theo nhiệm vụ | Theo quy trình | Có thể đề xuất, không tự áp dụng |
| `audit_platform_admin` | Health của pipeline | Metadata vận hành | Không mặc định | Không mặc định | Qua change/approval |
| `external_auditor` | Chỉ báo cáo đã chuẩn bị | Không tự truy vấn toàn kho | Không | Export đã de-identify | Không |
| `service_account` | Chỉ service/report đã khai báo | Giới hạn query cố định | Không mặc định | Không/đặc quyền riêng | Không |

**Không cấp quyền toàn cục `audit:*` cho mọi administrator** chỉ vì họ đang vận hành AS. Administrative rights trên hạ tầng và **quyền đọc dữ liệu chứa hành vi người dùng** nên được giảm giao nhau khi kiến trúc cho phép.

## 9. Quyền cần đặt theo hành động, không chỉ một flag `can_read_audit`

Một API audit có nhiều hành động với hậu quả khác nhau:

| Action | Nguy cơ chính | Mức kiểm soát |
|---|---|---|
| `audit.summary.read` | Xem số liệu nhóm | RBAC/tenant filter, aggregate threshold |
| `audit.events.search` | Lọc lịch sử chi tiết | ABAC, time range, pagination, query budget |
| `audit.event.read` | Đọc một bản ghi | Per-record authorization |
| `audit.fields.sensitive.read` | Xem PII/security details | Clearance + purpose + JIT/approval |
| `audit.subject.timeline.read` | Dựng lịch sử một người | Giới hạn purpose/ticket, anti-profiling |
| `audit.events.export` | Tạo bản sao hàng loạt | Quyền riêng + approval + watermark/TTL |
| `audit.export.download` | Nhận file đã tạo | Re-check quyền khi tải, thời hạn ngắn |
| `audit.subscription.create` | Dòng sự kiện liên tục | Giới hạn scope, tenant, sink |
| `audit.policy.update` | Đổi rules/retention | SoD, approval, audit thay đổi |
| `audit.records.delete` | Xóa dữ liệu theo chính sách | Quy trình retention/erasure riêng |
| `audit.legal_hold.manage` | Giữ dữ liệu quá lịch thường | Quyền được phê duyệt, legal review |
| `audit.break_glass.activate` | Nới quyền tạm thời | MFA, lý do, TTL, review độc lập |

**Không coi query một bản ghi và tải xuống 10 triệu bản ghi là cùng mức rủi ro**, kể cả nếu API cuối cùng trả JSON.

## 10. Quyền truy cập audit phải nằm ở cả ba tầng

Một UI chỉ ẩn nút “Export” chưa ngăn người dùng gọi API xuất trực tiếp. Cần kiểm soát **server-side** và **storage-layer**.

```mermaid
flowchart TD
    U["Authenticated analyst / support"] --> UI["Audit UI"]
    UI --> API["Audit API"]
    API --> P["Policy Decision Point"]
    P --> CTX["Verified principal, tenant, purpose, ticket, JIT"]
    P --> DB["Filtered query / row-level policy"]
    DB --> MASK["Field-level projection & redaction"]
    MASK --> OUT["Bounded response"]
    API --> A[("Audit access-of-audit event")]
    E["Direct DB/warehouse/BI access"] --> G{"Separate DB IAM/RLS controls?"}
    G -- "Không" --> R["Bypass API policy: privacy risk"]
    G -- "Có" --> DB
```

### Tầng 1 — Identity và policy

Xác thực người dùng hoặc service; đánh giá roles, tenant memberships, mục đích và trường hợp đặc biệt.

### Tầng 2 — Query enforcement

Chèn ràng buộc row-level **trên server**: tenant, event type, issuer, time range, classification. Không trả dataset toàn cục rồi mới lọc trong browser.

### Tầng 3 — Field projection và output

Chỉ chọn cột được phép; redact/pseudonymize metadata cần che; áp pagination, size/timeout và giới hạn export.

**Bổ sung:** DB IAM, RLS, warehouse permissions, BI tools, data lake, backup và log aggregator cũng cần ranh giới tương đương. Chỉ bảo vệ API không đủ nếu nhân viên có thể truy vấn database trực tiếp.

## 11. Mô hình dữ liệu audit gắn phạm vi quyền rõ ràng

Một event mẫu **không chứa raw token**:

```json
{
  "event_id": "evt-a92e",
  "event_type": "oauth.introspection.completed",
  "occurred_at": "2026-12-05T03:05:00Z",
  "issuer_id": "auth-main",
  "source_service": "authorization-server",
  "tenant_id": "tenant-a",
  "actor_type": "resource_server",
  "actor_ref": "orders-rs",
  "subject_ref": "sub-ref-2d8f",
  "client_ref": "client-ref-38",
  "token_ref": "tref-opaque-6c",
  "result": "inactive",
  "reason_code": "verified_inactive",
  "resource_ref": "orders-api",
  "classification": "internal_security",
  "schema_version": 1,
  "correlation_id": "req-482a"
}
```

**Schema minh họa**, không phải cấu trúc bắt buộc của RFC 7662. Trong một hệ thống thực, `subject_ref`, `client_ref`, `token_ref` có thể được **pseudonymize** bằng khóa/ID mapping để giảm rủi ro liên kết.

### Các trường giúp quyết định quyền

- `tenant_id`: ràng buộc truy cập theo tenant.
- `issuer_id`: không trộn event từ hai trust domains.
- `source_service`/`resource_ref`: phân quyền theo service.
- `classification`: xác định trường hoặc event cần clearance cao.
- `occurred_at`: giới hạn thời gian truy vấn.
- `subject_ref`: chỉ công bố/tra cứu khi purpose cho phép.
- `event_type`: có thể giới hạn một role chỉ xem outcome chứ không xem hành động nhạy cảm.

**Đừng tin event thiếu tenant/issuer là “global và ai cũng xem được”.** Cần policy riêng cho event không có context hoặc không xác định được context; mặc định hạn chế hơn.

## 12. Dữ liệu audit nên tách thành lớp phổ thông và lớp nhạy cảm

Một phương án là xây dựng hai dạng projection:

**Projection A — Operational summary:** dành cho SRE/support cần biết hệ thống có lỗi hay không, giảm PII.

```json
{
  "event_id": "evt-a92e",
  "occurred_at": "2026-12-05T03:05:00Z",
  "service": "orders-api",
  "category": "authentication",
  "outcome": "inactive",
  "correlation_id": "req-482a"
}
```

**Projection B — Security investigation:** dành cho analyst được phê duyệt và đúng tenant/case.

```json
{
  "event_id": "evt-a92e",
  "occurred_at": "2026-12-05T03:05:00Z",
  "issuer_id": "auth-main",
  "tenant_id": "tenant-a",
  "actor_ref": "orders-rs",
  "client_ref": "client-ref-38",
  "subject_ref": "sub-ref-2d8f",
  "token_ref": "tref-opaque-6c",
  "outcome": "inactive",
  "correlation_id": "req-482a"
}
```

**Cả hai đều không có token gốc.** Không đồng nghĩa projection B được xem email, IP chi tiết, grant history hoặc reason code nội bộ nếu không có quyền tương ứng.

### Tối thiểu hóa metadata trong event nguồn

Nếu event tạo từ AS đã lưu quá nhiều PII, việc sau đó giấu ở UI chỉ giảm một phần rủi ro. Hãy **không thu thập field không cần thiết từ đầu**, sau đó dùng field-level access control cho phần thực sự cần.

## 13. Quyền đọc theo hàng: tenant, issuer và resource boundary

Một bản ghi `tenant_id=tenant-a` không được xuất hiện trong truy vấn tenant B.

### Ví dụ policy

```text
may_read_event(principal, event):
    return principal.is_authenticated
       AND principal.can("audit.event.read")
       AND event.tenant_id in principal.allowed_tenants
       AND event.issuer_id in principal.allowed_issuers
       AND event.classification <= principal.clearance
       AND purpose_allows(principal.case, event)
```

**Lưu ý issuer:** Một client ID có thể trùng trong nhiều Authorization Servers. Audit correlation key nên gắn `issuer_id + client_id + tenant_id` nếu cần, không chỉ dựa vào display name hoặc token prefix.

### Row-level security không thay field-level security

Một user có thể được xem event thuộc tenant mình nhưng **không có quyền đọc `subject_ref`**. Vì vậy cần cả:

- **RLS/row filter:** event nào được thấy.
- **Field projection/masking:** trường nào được thấy.
- **Action policy:** có được export hoặc search theo subject hay không.
- **Purpose/time-bound policy:** trường hợp nào được phép.

## 14. Ví dụ PostgreSQL RLS: tăng cường chống truy vấn vượt tenant

Ví dụ minh họa một bảng đã **không chứa raw token**:

```sql
CREATE TABLE audit_events (
  event_id          text PRIMARY KEY,
  tenant_id         text NOT NULL,
  issuer_id         text NOT NULL,
  occurred_at       timestamptz NOT NULL,
  event_type        text NOT NULL,
  classification    text NOT NULL,
  subject_ref       text,
  token_ref         text,
  result_code       text NOT NULL,
  correlation_id    text
);

ALTER TABLE audit_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_events FORCE ROW LEVEL SECURITY;

-- Ví dụ policy dành cho role ứng dụng chỉ đọc;
-- current_setting là tenant đã xác minh từ identity, KHÔNG lấy
-- trực tiếp từ request untrusted.
CREATE POLICY tenant_audit_select
  ON audit_events
  FOR SELECT
  TO audit_reader
  USING (
    tenant_id = current_setting('app.authenticated_tenant_id', true)
  );

GRANT SELECT ON audit_events TO audit_reader;
```

**Đây chỉ là lớp defense in depth.** Một số điểm quan trọng:

1. Không để caller tùy ý đặt `app.authenticated_tenant_id` rồi tự mở dữ liệu. Session context chỉ được thiết lập trong transaction/connections mà ứng dụng đã xác thực và kiểm soát.
2. Không kết nối API với database role **superuser/BYPASSRLS**.
3. RLS không tự che **cột PII**; `GRANT SELECT` trên cả bảng vẫn có thể quá rộng. Sử dụng view/column privileges riêng cho dữ liệu phù hợp.
4. Connection pooling phải **reset context** giữa tenant và giới hạn quyền đặt tenant context; nếu không có thể rò cross-tenant.
5. `FORCE ROW LEVEL SECURITY` không khắc phục mọi đặc quyền DBA và các tình huống bypass đặc biệt.
6. Tenant context có thể bao gồm nhiều tenant; ví dụ trên chỉ hỗ trợ một tenant tại thời điểm query.
7. Không dùng nội dung query `WHERE tenant_id = $userInput` làm kiểm soát duy nhất, vì người dùng có thể chọn tenant khác.

**Production cần đánh giá đúng kiến trúc PostgreSQL/IAM/connection pool.** Mục tiêu của ví dụ là minh họa *server-verified tenant enforcement*, không phải mẫu SQL copy-paste đủ để đưa vào sản xuất.

## 15. Field-level visibility và che thông tin cá nhân

Một event có thể có các cấp trường:

| Field | Support | SRE | SOC | Privacy officer |
|---|---|---|---|---|
| `event_id`, `occurred_at`, `outcome` | Có trong phạm vi | Có | Có | Có |
| `tenant_id` | Chỉ tenant của case | Chỉ ngữ cảnh vận hành | Theo incident | Theo nhiệm vụ |
| `sub`/`subject_ref` | Có thể masked | Thường không | JIT nếu cần | Theo case |
| Email/tên người dùng | Không mặc định | Không | Trường hợp đặc biệt | Theo quyền/purpose |
| IP/user-agent | Trường hợp được phê duyệt | Aggregate/truncated | Theo điều tra | Theo luật/policy |
| `scope`/`aud` | Mức cần thiết | Chỉ để chẩn đoán | Có chọn lọc | Theo case |
| `client_id` | Khách hàng được hỗ trợ | Theo service | Theo incident | Theo case |
| Raw token/secret | **Không** | **Không** | **Không** | **Không** |

**Ngay cả SOC cũng không cần raw access token** để điều tra phần lớn sự kiện. Token fingerprint hoặc record ID có thể đủ.

### Khác nhau giữa masking và pseudonymization

- **Masking**: che một phần/giá trị trong output, ví dụ `user-***`.
- **Pseudonymization**: thay định danh bằng một reference, mapping giữ ở nguồn có quyền.
- **Anonymization**: mục tiêu không thể liên hệ lại một người dưới bối cảnh và tiêu chuẩn pháp lý/kỹ thuật phù hợp; **khó khẳng định** chỉ bằng cách đổi username thành hash.
- **Encryption**: bảo vệ dữ liệu được lưu/chuyển nhưng có thể giải mã; không thay field authorization.

**Hash `sub` ổn định toàn hệ thống có thể tạo theo dõi liên dịch vụ**, dù không có tên thật. Cần xét domain separation, key access và retention.

## 16. Quyền tìm kiếm theo subject và nguy cơ profiling

Tìm “mọi hành động của user X trong 90 ngày” có thể tiết lộ lịch sinh hoạt, vị trí làm việc, quan hệ dịch vụ hoặc hoạt động nhạy cảm. Quyền xem từng event riêng lẻ **không nên tự kéo theo quyền tìm kiếm lịch sử toàn diện của một người**.

### Mô hình giới hạn

- Support có thể tìm theo **ticket ID + event/correlation ID + khoảng thời gian ngắn**.
- Tenant admin có thể xem aggregate/chi tiết được phép trong tenant, với giới hạn thời gian.
- SOC có thể tra subject timeline khi có **incident/case và purpose** được duyệt.
- Privacy officer có thể tìm dữ liệu một chủ thể theo quy trình xử lý yêu cầu dữ liệu và quyền phù hợp.
- External auditor có thể xem sample/báo cáo thay vì công cụ truy vết tự do.

### Ngăn suy luận thông qua tìm kiếm

Ngay cả khi response đã mask email, một API cho phép hỏi liên tục “có event nào cho email này không?” có thể trở thành **membership oracle**. Hạn chế query theo identifier nhạy cảm, rate limit, audit và chỉ cho phép khi quyền/purpose đạt.

**Deny phải được thực thi trước query**, tránh trả số lượng record cho một subject không thuộc quyền người xem.

## 17. Quyền export và download rủi ro hơn đọc màn hình

Một file CSV chứa hàng trăm nghìn sự kiện dễ bị chia sẻ, lưu vào laptop hoặc đẩy lên công cụ bên thứ ba ngoài kiểm soát. Do đó **`audit.export` là một capability riêng**, không phải nút phụ của `audit.read`.

### Kiểm soát gợi ý

1. Người yêu cầu đã có quyền xem **toàn bộ phạm vi event và trường** trong export.
2. Yêu cầu **lý do/purpose, case ID**, và approval khi dữ liệu nhạy cảm hoặc phạm vi lớn.
3. Dùng **server-side filter**, giới hạn tenant, issuer, time range, event types.
4. Export chỉ gồm **projection được phép**; không xuất raw token/secret.
5. File lưu **mã hóa** trong kho có ACL, tồn tại thời gian ngắn, có owner và retention.
6. Khi download, **kiểm tra lại quyền**, không chỉ kiểm tra lúc tạo job.
7. Signed URL nếu sử dụng phải giới hạn TTL, phạm vi và chống lộ qua logs/history; không coi URL như “đã được bảo vệ vĩnh viễn”.
8. Ghi audit: ai yêu cầu, duyệt, tạo, tải, kết quả, phạm vi và checksum/record count.
9. Với khối lượng lớn, có quota, watermark hoặc phân chia dataset, không copy toàn bộ kho.
10. Thu hồi quyền export phải ảnh hưởng tới jobs và files đang chờ theo hợp đồng vận hành.

### Ví dụ status của export

```json
{
  "export_id": "exp-83e2",
  "requested_by": "principal-ref-9",
  "purpose": "incident_investigation",
  "ticket_id": "INC-238",
  "tenant_scope": ["tenant-a"],
  "field_profile": "security_minimal",
  "status": "awaiting_approval",
  "expires_at": "2026-12-05T12:00:00Z"
}
```

Đây là **schema nội bộ minh họa**. `status=awaiting_approval` không có nghĩa dữ liệu đã được phép tải. Không nhét link tải hoặc secret vào audit event tùy tiện.

## 18. Search API phải kiểm tra quyền trước pagination và filter kết quả

Một lỗi thiết kế phổ biến:

```text
records = SELECT * FROM all_audit_events LIMIT 100
records = records.filter(userMayRead)
return records
```

Điều này vừa truy cập quá quyền ở tầng storage, vừa có thể tạo **side-channel về thứ tự và số lượng**. Nếu có pagination/count, caller còn suy luận hoạt động của tenant khác.

### Đúng về nguyên tắc

```text
1. Authenticate principal.
2. Authorize requested action and purpose.
3. Derive allowed tenants/issuers/events from trusted policy.
4. Construct query limited to authorized rows and time ranges.
5. Apply allowed field projection.
6. Apply pagination and count within authorized dataset.
7. Audit the query attempt and outcome.
```

**Không chấp nhận `tenant_id=all` do UI gửi** rồi chạy query toàn cục trước khi kiểm tra. Server cần build query dựa trên **allowed scope** chứ không chỉ lọc UI.

### Khống chế độ rộng query

Quyền truy cập còn phải xét **số lượng record, số ngày và frequency**:

- Support có thể giới hạn 24–72 giờ quanh ticket.
- SOC được mở rộng theo incident approval.
- Export trên 100.000 records có thể yêu cầu phê duyệt thêm.
- Query theo email/subject cần cap và chống brute-force.
- API pagination phải giới hạn kích thước trang.
- Không cho người dùng vượt limit bằng cách thay `cursor`/`offset` tùy ý.

**Các con số chỉ là ví dụ chính sách**, không phải yêu cầu OAuth/RFC.

## 19. Policy engine TypeScript: quyết định quyền theo hành động và ngữ cảnh

Ví dụ sau minh họa **hàm quyết định** và **khả năng che field**, không phải package hoàn chỉnh để copy vào production.

```typescript
type AuditAction =
  | "audit.summary.read"
  | "audit.events.search"
  | "audit.event.read"
  | "audit.fields.sensitive.read"
  | "audit.events.export";

type Principal = {
  id: string;
  authenticated: boolean;
  capabilities: Set<AuditAction>;
  allowedTenantIds: Set<string>;
  allowedIssuerIds: Set<string>;
  sensitiveClearance: boolean;
  jitApprovalExpiresAt?: number;
};

type AuditResource = {
  eventId: string;
  tenantId: string;
  issuerId: string;
  classification: "operational" | "internal_security" | "restricted";
  occurredAtEpoch: number;
};

type AuditContext = {
  purpose: "support_case" | "security_incident" | "compliance_review";
  ticketId?: string;
  nowEpoch: number;
};

function canAccessAudit(
  principal: Principal,
  action: AuditAction,
  resource: AuditResource,
  context: AuditContext,
): boolean {
  if (!principal.authenticated) return false;
  if (!principal.capabilities.has(action)) return false;
  if (!principal.allowedTenantIds.has(resource.tenantId)) return false;
  if (!principal.allowedIssuerIds.has(resource.issuerId)) return false;

  // Không tự chấp nhận "purpose" chỉ vì client khai báo một enum.
  // Caller của hàm này phải dùng context đã được workflow xác minh.
  if (context.purpose === "support_case" && !context.ticketId) {
    return false;
  }

  const elevated =
    action === "audit.fields.sensitive.read" ||
    action === "audit.events.export" ||
    resource.classification === "restricted";

  if (elevated) {
    if (!principal.sensitiveClearance) return false;
    if (!principal.jitApprovalExpiresAt) return false;
    if (context.nowEpoch >= principal.jitApprovalExpiresAt) return false;
  }

  return true;
}
```

### Những điều ví dụ chưa thực hiện

- Xác minh ticket thực sự thuộc principal và tenant.
- Đối chiếu purpose/approval với workflow server-side.
- Kiểm tra event type/subject/time-window/record count.
- Đặt SoD cho người phê duyệt.
- Ràng buộc quota, device trust/MFA, export destination.
- Chống query bypass qua DB role, data lake hoặc BI.
- Kiểm tra trường nào trả cho từng role.

**Hàm policy là một lớp, không tự bảo đảm toàn bộ kiến trúc.** Cần kiểm thử integration bảo vệ routes thực, DB và exports.

## 20. Projection an toàn: biến event thành output cho từng người đọc

Một event gốc có thể chứa metadata đã được tối thiểu hóa. API nên tạo **response projection riêng**, không trả nguyên database row rồi giấu bằng JavaScript UI.

```typescript
type StoredAuditEvent = {
  eventId: string;
  occurredAt: string;
  tenantId: string;
  issuerId: string;
  outcome: string;
  correlationId: string;
  subjectRef?: string;
  clientRef?: string;
  ipAddress?: string;
};

function projectAuditEvent(
  event: StoredAuditEvent,
  canSeeSensitive: boolean,
) {
  const base = {
    event_id: event.eventId,
    occurred_at: event.occurredAt,
    outcome: event.outcome,
    correlation_id: event.correlationId,
  };

  if (!canSeeSensitive) return base;

  return {
    ...base,
    tenant_id: event.tenantId,
    issuer_id: event.issuerId,
    subject_ref: event.subjectRef ?? null,
    client_ref: event.clientRef ?? null,
    // Không tự bao gồm IP hay metadata khác khi chưa có
    // policy riêng cho từng field và mục đích.
  };
}
```

**Quan trọng:** `canSeeSensitive` phải là **kết quả quyết định server-side cho đúng event và context**, không phải boolean do client gửi.

### Trả về ít hơn không phải luôn đủ

Nếu API response chỉ trả `event_id` và `outcome` nhưng cho phép query mọi tenant, caller vẫn có thể **suy luận hoạt động** qua counts/timing. Vì vậy **row-level authorization phải xảy ra trước projection**.

## 21. Audit chính hành vi xem audit

Một hệ thống audit có thể chứng minh việc cấp token và thu hồi nhưng lại không biết **ai vừa xem lịch sử của user X**. Đây là thiếu sót đáng chú ý.

### Events nên có

- `audit.search.attempted` — truy vấn bị cho phép/từ chối.
- `audit.event.viewed` — xem bản ghi cụ thể hoặc phạm vi được phép.
- `audit.sensitive_fields.revealed` — truy cập field nhạy cảm.
- `audit.export.requested`, `approved`, `created`, `downloaded`.
- `audit.permission.granted`, `revoked`, `reviewed`.
- `audit.break_glass.activated`, `expired` và `reviewed`.
- `audit.retention.changed`, `legal_hold.changed`.
- `audit.access.denied` — nỗ lực vượt tenant/role/range.

### Bản ghi audit-of-audit

```json
{
  "event_type": "audit.event.viewed",
  "event_id": "audit-access-74f1",
  "occurred_at": "2026-12-05T03:10:00Z",
  "viewer_ref": "analyst-9",
  "action": "audit.event.read",
  "target_event_ref": "evt-a92e",
  "target_tenant_id": "tenant-a",
  "purpose": "security_incident",
  "case_ref": "INC-238",
  "decision": "allow",
  "policy_version": 42,
  "request_id": "req-c761"
}
```

**Không ghi lại toàn bộ record được đọc** trong audit-of-audit, vì sẽ tạo bản sao PII/secret thứ cấp. Ghi **tham chiếu, phạm vi, quyết định và người đọc** thường đủ.

### Tránh vòng lặp vô hạn

Nếu “xem audit tạo audit” và cứ đọc event mới tạo lại kích hoạt ghi event, đây là **expected behavior theo action**, không phải ghi log đệ quy vô hạn. Thiết kế event pipeline sao cho mỗi thao tác truy cập tạo event giới hạn, không tự xem/đẩy lại vô hạn.

**Audit-of-audit cũng là dữ liệu nhạy cảm**: lịch sử điều tra có thể tiết lộ case và hoạt động của analyst. Cần quyền xem/retention riêng.

## 22. Bảo vệ tính toàn vẹn và trách nhiệm của audit reader

Quyền đọc không nên kéo theo khả năng **sửa, xóa hoặc viết đè** audit event. Để bản ghi đáng tin:

- Dùng **append-only/WORM/immutable storage** khi yêu cầu kiểm soát phù hợp, với chính sách retention/lifecycle rõ.
- Tách **writer identity** của AS/RS khỏi **reader identity**.
- Phân quyền query, export và lifecycle riêng với storage admin.
- Có integrity protection phù hợp, ví dụ hash chaining, ký batch, object lock, versioning hoặc audit events từ storage.
- Đồng bộ thời gian/nguồn event để hỗ trợ điều tra.
- Ghi metadata ingestion, source, schema version và correlation.
- Giám sát xóa/sửa/permission change đối với audit storage.
- Backup/restore cần kiểm tra quyền và tính toàn vẹn.

**Hash chain không bảo đảm tuyệt đối** nếu toàn bộ key, storage và verification path cùng bị chiếm. Tính toàn vẹn cần threat model và phân tách quyền thực sự.

### “Không cho xóa audit” có tuyệt đối không?

Không nên tuyên bố “audit được giữ mãi mãi”. Retention/erasure có thể chịu yêu cầu pháp lý, quyền của chủ thể dữ liệu và chính sách tổ chức. Bảo vệ tính toàn vẹn phải đi cùng **retention được xác định và quy trình xóa hợp lệ**, không phải lưu vô hạn.

## 23. Break-glass và just-in-time access

Trong sự cố, analyst có thể cần thông tin từ nhiều tenant hoặc field nhạy cảm mà quyền thường ngày không cho phép. **Break-glass** là cơ chế **nâng quyền khẩn cấp có giám sát**, không phải đường bypass vĩnh viễn.

### Quy trình gợi ý

```mermaid
sequenceDiagram
    autonumber
    actor U as Incident Responder
    participant I as Identity / MFA
    participant P as Privileged Access Workflow
    participant A as Audit API / PDP
    participant L as Audit-of-Audit Ledger
    participant S as Reviewer
    U->>I: Đăng nhập + xác thực mạnh
    U->>P: Yêu cầu JIT (incident, tenant, fields, TTL)
    P->>P: Policy + approval / emergency controls
    P-->>U: Time-bound grant
    U->>A: Truy vấn dữ liệu audit theo grant
    A->>A: Re-check action, tenant, field, expiry
    A-->>U: Projection được phép
    A->>L: Ghi ai xem, vì sao, phạm vi, quyết định
    P-->>S: Thông báo review sau sự kiện
    S->>L: Review kết quả và đóng grant/case
```

### Kiểm soát tối thiểu

1. Yêu cầu **MFA/step-up** và thiết bị/đường truy cập được phép khi thích hợp.
2. Có **incident/case ID**, lý do và phạm vi cụ thể.
3. Grant **có hạn** và tự hết hiệu lực.
4. Không cấp quyền export nếu chỉ cần xem.
5. Không tiết lộ raw token/private key/secret dù ở chế độ break-glass, trừ khi có quy trình đặc biệt cực kỳ hạn chế và mục đích chính đáng — mặc định audit không lưu các dữ liệu ấy.
6. Ghi nhận mọi query/export và cảnh báo tới reviewer độc lập.
7. Hết hạn hoặc đóng sự cố thì revoke permission/session theo policy.
8. Review hậu kiểm để xác nhận không mở quyền vượt phạm vi.

**Break-glass không được viết thành `if emergency then allow_all`**. Nó là một loại grant có scope, thời hạn, evidence và giám sát rõ.

## 24. Các công cụ có thể vượt quyền audit API

Một security dashboard bảo vệ đúng nhưng **kho dữ liệu có đường khác**:

| Công cụ | Nguy cơ bypass | Kiểm soát |
|---|---|---|
| Direct SQL console | DBA/analyst query toàn bộ record | DB IAM, RLS, audited sessions, restricted roles |
| BI/warehouse | Tạo dashboard cross-tenant | Dataset ACL, row/column policies, data classification |
| SIEM search | Search tất cả AS/RS logs | Workspaces/index permissions, masking, purpose |
| Object storage | Tải raw exported logs | Bucket/object IAM, short-lived URL, encryption, retention |
| Backups/snapshots | Truy cập record ngoài audit API | Backup IAM, encryption, access logging |
| Observability/APM | Introspection response/headers | Instrumentation allowlist, exporter controls |
| Support ticket/chat | Copy event/PII ra kênh thứ ba | Data minimization, DLP, training, retention |
| External analytics vendor | Sở hữu bản sao dataset | Contract, least privilege, deletion/retention |
| Service account/ETL | Quyền đọc liên tục/khối lượng lớn | Scope, purpose, credential rotation, monitoring |

**Điểm kiểm tra quan trọng:** “UI đã ẩn PII” **không đủ** khi một service account vẫn có quyền đọc raw table và xuất sang notebook.

### Data lineage và bản sao

Khi một bản ghi audit đi từ AS → collector → data lake → SIEM → dashboard, **mỗi bản sao có người quản lý, quyền xem, retention và cơ chế xóa khác nhau**. Hãy ghi nhận chủ sở hữu của từng bề mặt, không mặc định cùng một policy engine đã bảo vệ hết.

## 25. Audit truy vấn token: dữ liệu nào tuyệt đối không nên có?

Introspection theo RFC 7662 thường nhận một `token` trong body POST và credential của RS trong `Authorization` header.

**Không ghi vào audit event:**

```http
POST /oauth2/introspect HTTP/1.1
Authorization: Basic <resource-server-secret>
Content-Type: application/x-www-form-urlencoded

token=<raw-opaque-access-token>&token_type_hint=access_token
```

Những giá trị trong dấu `<...>` ở ví dụ là **placeholders**, không phải credential thật.

**Ghi an toàn hơn:**

```json
{
  "event_type": "oauth.introspection.completed",
  "caller_rs": "orders-rs",
  "issuer_id": "auth-main",
  "decision_category": "inactive",
  "token_ref": "non-secret-record-ref",
  "duration_ms": 14,
  "correlation_id": "req-e30a"
}
```

### Nếu cần biết cùng token xuất hiện ở nhiều request?

Dùng **opaque token record ID** không có chức năng bearer, hoặc **HMAC fingerprint** được tính tại ranh giới tin cậy. Một fingerprint có thể là:

```text
token_ref = HMAC_SHA256(correlation_key, token_bytes)
```

Nhưng fingerprint **vẫn là metadata liên kết hành vi** và phải có quyền truy cập/retention. Không sử dụng raw token làm metric label, query key public hoặc support case ID.

### Tách dữ liệu xác thực với dữ liệu audit

AS/RS có thể cần token nguyên văn tại runtime để xác minh; **audit pipeline thì không**. Một cấu trúc “audit event lưu nguyên HTTP request” là dấu hiệu thiết kế cần được sửa.

## 26. Scope/audience/expiry/revocation được dùng ra sao trong audit access?

Một analyst có thể nhìn thấy thông tin rằng token không được cấp quyền, nhưng không mặc nhiên có quyền dùng token.

### Bốn quan niệm cần phân biệt

- **`scope` của token gốc:** quyền được cấp cho ứng dụng khi dùng token tại RS.
- **`aud`:** resource dự kiến tiêu thụ token.
- **`exp` và `active`:** thông tin hiệu lực token tại AS/RS.
- **Audit access permissions:** quyền người xem **lịch sử về những metadata trên**.

Một token có `aud=orders-api` và `scope=orders:read` **không phải token để truy cập audit API**, trừ khi AS đã phát riêng token/audience/scope phù hợp theo chính sách audit.

Nếu audit API được bảo vệ bởi OAuth, hãy:

1. Xác minh access token caller (có thể opaque introspection).
2. Kiểm tra **audience của audit API**, issuer, expiration và scope hành động.
3. Kiểm tra **vai trò, tenant, case, clearance và event/field policy**.
4. Audit quyết định cho phép/từ chối việc đọc.
5. Không dùng token của client trong record audit làm credential xác thực cho người xem.

### Revocation ảnh hưởng audit thế nào?

Thu hồi token T có thể khiến AS introspection trả `active:false` về T. **Không có nghĩa xóa hết lịch sử sự kiện của T**; audit retention có mục đích riêng. Ngược lại, quyền xem audit bị thu hồi phải có hiệu lực ở audit API/session/policy, **không chỉ thu hồi token nghiệp vụ của user**.

## 27. Caching quyền và rủi ro stale authorization

Một người dùng bị thu hồi vai trò `audit.events.export` nhưng hệ thống vẫn cache quyết định “ALLOW” trong 30 phút có thể tiếp tục tải dữ liệu.

### Cache có hai loại khác nhau

1. **Introspection cache**: giúp audit API biết **token caller còn active** và metadata xác thực.
2. **Authorization policy cache**: giúp biết **principal còn được đọc/export audit không**.

**Cả hai đều phải còn hợp lệ**. Một token `active:true` không có nghĩa role/tenant membership chưa đổi.

### Các tình huống phải test

| Sự kiện | Rủi ro | Biện pháp |
|---|---|---|
| Admin revoke quyền audit của analyst | Cache policy vẫn ALLOW | TTL ngắn, policy version, invalidation |
| Analyst bị remove khỏi tenant A | Session/role cũ còn tenant A | Re-evaluate membership, versioning |
| Break-glass grant hết hạn | Cache không xét giờ hiện tại | Check deadline mỗi request |
| Access token audit API bị revoke | Introspection cache active cũ | TTL/invalidation theo SLO |
| Export job tạo trước khi role revoke | Download vẫn thành công sau revoke | Re-check tại download và job execution theo policy |
| SIEM/warehouse cache kết quả | Viewer hết quyền nhưng file/cache vẫn có | ACL/TTL/credential revocation và cleanup |
| Role mới cấp nhầm rộng | Policy cache phát tán | Rollback và audit permission changes |

### Nguyên tắc TTL

Không để **positive authorization cache** tồn tại quá:

```text
min(
  session/token validity,
  policy authorization TTL,
  JIT grant remaining time,
  tenant membership freshness bound
)
```

Đây là mô hình giới hạn; nguồn trạng thái và cơ chế invalidation cụ thể cần được thiết kế. **Không kéo dài cache khi auth service timeout** rồi cấp quyền audit quá hạn.

## 28. Khi policy hoặc identity provider gặp lỗi: fail closed

Một audit API không thể kiểm tra quyền người xem do PDP/IdP/database lỗi. Không có bằng chứng đủ để cho phép.

### Phân biệt outcome

| Outcome | Nghĩa | Hành động |
|---|---|---|
| **Authenticated + authorized** | Điều kiện cấp quyền đã được xác minh | Có thể trả projection trong phạm vi |
| **Authenticated nhưng denied** | Principal thiếu role/tenant/purpose | 403 hoặc policy response phù hợp |
| **Unauthenticated/invalid token** | Caller chưa được xác thực | 401 theo scheme |
| **Unknown authorization** | PDP/IdP/token validation lỗi | **Không cho phép**; có thể 503 |
| **Resource không tồn tại hoặc không thuộc quyền** | Có thể tránh enumeration | 404/403 theo chính sách nhất quán |
| **Rate/quota exceeded** | Người đọc vượt hạn mức | 429 hoặc queue/deny tùy contract |

**Không tiết lộ sự tồn tại của event tenant khác chỉ để giải thích lý do từ chối**. Trả thông báo chung cho caller, ghi reason chi tiết trong **audit-of-audit được phân quyền**.

### Tránh availability fallback nguy hiểm

```text
SAI:
  if audit_policy_service_timeout:
      return all_records_for_requested_tenant

ĐÚNG:
  if audit_policy_service_timeout:
      deny_access_and_report_dependency_error
```

**Không có quyền truy cập audit là lựa chọn an toàn hơn việc lộ lịch sử người dùng**, kể cả khi việc điều tra bị chậm. Hệ thống cần phương án vận hành/incident mode được phê duyệt thay vì fail-open.

## 29. Privacy by design: mục đích, tối thiểu hóa, retention

Audit phục vụ nhu cầu bảo mật và tuân thủ, nhưng nó thường bao gồm hành vi người dùng. **Lưu đủ để điều tra** cần được cân bằng với **không theo dõi hoặc giữ thông tin quá mức**.

### 29.1. Purpose limitation

Mỗi loại event nên có mục đích rõ:

- Điều tra truy cập trái phép.
- Đối soát thu hồi token/credential.
- Xác minh vận hành của AS/RS.
- Kiểm toán quyền truy cập dữ liệu.
- Đáp ứng nghĩa vụ pháp lý/hợp đồng khi áp dụng.

Không sử dụng audit data cho profiling nhân viên, marketing hay nghiên cứu hành vi ngoài mục đích/phạm vi được phép chỉ vì “đã có sẵn dữ liệu”.

### 29.2. Data minimization

- Không ghi raw access/refresh token, secret, private key.
- Chỉ lưu `sub`/`client_id`/IP khi thực sự cần.
- Tách operational event với high-sensitivity event.
- Dùng event ID, correlation ID, pseudonymous references thay vì email/tên.
- Không thu thập request/response body của token/introspection endpoint vào audit.

### 29.3. Retention

Đặt retention theo **loại event, mục đích, độ nhạy, yêu cầu pháp lý và hợp đồng**. Ví dụ, event liên quan incident có thể cần thời hạn khác metric vận hành tổng hợp. Không mặc định “tất cả audit giữ vô thời hạn”.

**Luật bảo vệ dữ liệu và nghĩa vụ giữ bằng chứng phụ thuộc khu vực pháp lý/ngành nghề.** Không suy một thời hạn như 90 ngày hay 7 năm là bắt buộc với mọi hệ thống. Kết hợp đội privacy/legal trước khi chọn retention hoặc thực thi erasure/hold.

## 30. Quyền của chủ thể dữ liệu, erasure và legal hold

Một người có thể yêu cầu truy cập, sửa hoặc xóa thông tin về họ theo quy định áp dụng. **Audit event có thể chứa dữ liệu cá nhân**, nhưng không phải mọi trường/record đều có cùng chế độ xử lý.

### Khi nhận yêu cầu

1. Xác minh danh tính và **quyền của người yêu cầu** qua quy trình được phê duyệt.
2. Xác định nơi có dữ liệu: AS audit, RS logs, SIEM, backups, exports.
3. Phân loại event: PII, metadata bảo mật, chứng cứ cần retention, dữ liệu đã pseudonymize.
4. Đánh giá nghĩa vụ quyền truy cập/erasure và **ngoại lệ/retention hợp pháp**, không tự xóa tất cả.
5. Trả dữ liệu qua **projection phù hợp**, không tiết lộ dữ liệu người khác/tenant khác.
6. Nếu cần xóa/anonymize, thực thi quy trình riêng có approval/audit/kiểm chứng.
7. Nếu có **legal hold**, thực hiện đúng căn cứ và quyền phê duyệt; không dùng hold tùy tiện để né retention.
8. Kiểm tra các bản sao/export/backup theo chính sách khả thi và lịch xóa.

### Không dùng quyền tự phục vụ để query toàn kho audit

Một user có thể có quyền xem **một số dữ liệu về chính họ**, nhưng không nên được cấp truy vấn trực tiếp trên audit DB rồi lọc theo `sub` họ khai. Một **data subject request workflow** phải đánh giá cả identity, dữ liệu bên thứ ba và quyền disclosure.

### Xóa audit có phá khả năng điều tra không?

Có thể ảnh hưởng. Vì vậy cần thiết kế **retention policy, redaction/anonymization và legal hold** có sự cân bằng đã được phê duyệt, không chấp nhận thao tác xóa ad hoc từ UI support.

## 31. Monitoring quyền truy cập audit: phát hiện lạm dụng nội bộ

Một nhân viên có quyền đọc event vẫn có thể lạm dụng nó bằng cách truy vấn ngoài mục đích, vào giờ bất thường hoặc liên tục export dữ liệu.

| Tín hiệu | Ví dụ | Hành động |
|---|---|---|
| Khối lượng search đột biến | 10.000 truy vấn subject trong một giờ | Điều tra purpose, quota |
| Cross-tenant denied tăng | Support thử tenant không thuộc quyền | Alert và kiểm tra role/session |
| Export ngoài giờ | Tạo file lớn lúc nửa đêm | Review theo rủi ro |
| Sensitive-field reveal tăng | Mở IP/PII hàng loạt | JIT/approval review |
| Repeated empty/membership queries | Thăm dò tồn tại user/event | Rate limit/anti-enumeration |
| Break-glass thường xuyên | Liên tục nâng quyền khẩn | Review quy trình và nhu cầu |
| Permission escalation không có ticket | Role `audit.export` được cấp tự phát | SoD/governance alert |
| Download sau revoke | Export file được tải sau khi người dùng hết quyền | Block và alert |
| BI dataset copy | Data source được sao sang workspace khác | Data lineage/DLP review |
| Logging disabled/unexpected gap | Không thấy audit-of-audit event | Health/integrity alert |

**Đừng kết luận hành vi ác ý chỉ từ một metric.** Có thể là incident hợp lệ hoặc automation; cần so với case, ticket, quyền và context. Tuy nhiên **không vì sợ false positive mà bỏ audit-of-audit**.

### Tránh giám sát biến thành lộ dữ liệu mới

Monitoring lịch sử đọc audit có thể mang dữ liệu nhạy cảm về analyst và case. Cần giới hạn người xem cảnh báo/audit-of-audit và retention như dữ liệu bảo mật khác.

## 32. Quyền truy cập qua OAuth cho chính Audit API

Nếu Audit API là một RS được bảo vệ bằng OAuth, có thể dùng một **opaque access token của người xem** để xác thực request.

```http
GET /audit/events?from=2026-12-05T00%3A00%3A00Z HTTP/1.1
Host: audit.example.com
Authorization: Bearer <audit-api-access-token>
Accept: application/json
```

Audit API introspect token này với **AS đã cấu hình tin cậy**:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "analyst-9",
  "scope": "audit:search",
  "aud": "https://audit.example.com",
  "exp": 1924992000
}
```

Sau đó **chưa được query ngay**: phải kiểm tra tenant access, role, purpose, policy version và time range. `scope=audit:search` không phải wildcard toàn cục.

### Đừng tái sử dụng access token nghiệp vụ

Một token cấp cho Orders API (`aud=orders-api`) **không thể được dùng cho Audit API chỉ vì cùng AS hoặc cùng user**. Cần audience tương ứng; nếu client dùng lại token sai audience, Audit API phải từ chối.

### Introspection không tự phân quyền audit

RFC 7662 cho biết trạng thái và metadata token; **PDP của Audit API** mới quyết định được xem record/field/export nào. Việc thiếu metadata cần thiết (ví dụ tenant hoặc principal mapping theo hợp đồng) **không được mặc định cho phép tất cả**.

## 33. Threat model theo STRIDE cho truy cập audit

| STRIDE | Kịch bản | Hậu quả | Biện pháp |
|---|---|---|---|
| **Spoofing** | Attacker dùng session/token audit analyst bị lộ | Xem/export audit trái quyền | MFA, token protection, session controls, revocation |
| **Spoofing** | Caller tự khai `X-Role=auditor` | Vượt quyền | Identity/role từ IdP và PDP đáng tin |
| **Tampering** | Analyst sửa event để xóa dấu vết truy vấn | Mất bằng chứng | Immutable/append-only storage, SoD |
| **Repudiation** | Không ghi ai đã export | Khó quy trách nhiệm | Audit-of-audit và export audit |
| **Information Disclosure** | Tenant A search được event tenant B | Lộ PII/cross-tenant | RLS + ABAC + field projection |
| **Information Disclosure** | Export toàn bộ raw logs | Lộ token/metadata | Data minimization, export controls |
| **Denial of Service** | Query không giới hạn time/rows | Audit DB overload | Query budget, pagination, rate limit |
| **Elevation of Privilege** | UI role là viewer nhưng API thiếu authz | Tải audit ngoài quyền | Server-side enforcement tất cả endpoints |
| **Elevation of Privilege** | Policy cache stale sau revoke | Vẫn đọc được event | TTL, version, invalidation |
| **Information Disclosure** | Search/count API bị dùng làm oracle | Biết user/tenant có activity | Authorize trước query/count, anti-enumeration |

### Trust boundaries trọng tâm

**Identity → Audit API:** xác thực principal và scope của token caller.

**Audit API → Policy engine:** authority cho purpose, role, tenant và field clearance.

**Audit API → Data store:** enforce query/role không thể vượt qua bằng SQL/BI.

**Audit → export/vendor:** mọi bản sao ra ngoài là **một bề mặt quyền truy cập mới**.

**Audit-of-audit:** kiểm soát ai có quyền xem các hành vi truy cập audit.

## 34. Bộ kiểm thử phân quyền audit: 72 tình huống

Các ca dưới đây là gợi ý **security/integration test**. Khi có deny, cần kiểm tra **không lộ dữ liệu trong response, count, timing hữu ích, export, cache hoặc logs**, đồng thời không thực hiện side effect trái quyền.

| # | Tình huống | Kết quả mong đợi |
|---:|---|---|
| 1 | Caller chưa đăng nhập gọi Audit API | 401 theo scheme |
| 2 | Caller dùng token hết hạn | Từ chối |
| 3 | Caller dùng opaque token đã revoke | Từ chối sau validation theo policy/cache |
| 4 | Token caller active nhưng audience là Orders API | Audit API từ chối |
| 5 | Token caller có `audit:search`, không có tenant permission | Không đọc event |
| 6 | Support tenant A tìm event tenant A, đúng ticket | Chỉ trả projection được phép |
| 7 | Support tenant A tìm event tenant B | Deny/empty theo policy, không lộ metadata |
| 8 | Caller đổi `tenant_id` ở query sang tenant B | Không mở quyền |
| 9 | Caller tự khai `role=security_admin` | Không ảnh hưởng PDP |
| 10 | Caller dùng `X-Tenant` tự khai | Không mở rộng tenant |
| 11 | Event thiếu tenant_id | Không mặc định visible cho mọi tenant |
| 12 | Event issuer B trùng client ID issuer A | Không nhầm issuer |
| 13 | Role summary query event detail endpoint | Deny |
| 14 | Role view gọi export endpoint | Deny |
| 15 | Role export thiếu quyền xem một phần rows | Không xuất những rows đó |
| 16 | Role export thiếu sensitive-field clearance | Không xuất field nhạy cảm |
| 17 | Export tạo hợp lệ nhưng quyền bị revoke trước download | Download bị từ chối |
| 18 | Export signed URL bị chia sẻ ngoài phạm vi | TTL/ACL/protection ngăn truy cập trái quyền theo thiết kế |
| 19 | Analyst có quyền search nhưng request time range quá rộng | Deny/giới hạn |
| 20 | Analyst tăng page size vượt policy | Server clamp/reject |
| 21 | Caller sửa cursor/offset để xem dữ liệu ngoài phạm vi | Không lộ |
| 22 | Search count của tenant khác | Không tiết lộ tổng số |
| 23 | Search theo email người không thuộc scope | Không tạo membership oracle |
| 24 | Support tìm subject timeline không có ticket | Deny |
| 25 | Ticket tồn tại nhưng không thuộc analyst | Deny |
| 26 | Ticket bị đóng/hết hạn | Không giữ permission cũ |
| 27 | Sensitive field yêu cầu JIT nhưng chưa có approval | Deny |
| 28 | JIT grant chưa đến hiệu lực | Deny |
| 29 | JIT grant đã hết hạn | Deny ngay cả nếu session/cache còn |
| 30 | Break-glass không có reason/case | Deny |
| 31 | Break-glass được cấp trong thời hạn | Chỉ đúng tenant/fields/actions |
| 32 | Break-glass cố export khi chỉ được view | Deny |
| 33 | Analyst tự phê duyệt JIT cho mình trái SoD | Deny theo policy |
| 34 | Quyền audit bị revoke, policy cache stale | Không dùng allow cũ quá SLO |
| 35 | Analyst bị remove khỏi tenant A khi phiên còn active | Kiểm tra membership mới |
| 36 | Token caller đã revoke nhưng introspection cache còn dương | Đo cửa sổ SLO và invalidation |
| 37 | PDP timeout, không có bằng chứng còn hiệu lực | Fail closed |
| 38 | AS introspection 503, cache miss | Fail closed, không cấp audit |
| 39 | AS trả `active:false` | Không cho phép |
| 40 | AS trả `active:"true"` kiểu chuỗi | Từ chối schema |
| 41 | Audit API chỉ kiểm tra HTTP 200 introspection | Test phát hiện bypass |
| 42 | Query audit API đọc DB dưới role BYPASSRLS | Test phát hiện bypass |
| 43 | Connection pool tái sử dụng tenant context | Không lộ cross-tenant |
| 44 | BI dataset không có tenant filter | Test phát hiện đường bypass |
| 45 | Warehouse service account query bảng thô | IAM/column policy ngăn vượt quyền |
| 46 | Data lake copy mất classification | Không phát hành rộng |
| 47 | Support UI ẩn field nhưng API trả field raw | Test fail |
| 48 | API response chứa raw Bearer token | Test fail |
| 49 | Event introspection chứa RS Basic credential | Test fail |
| 50 | Event chứa raw refresh token/`client_secret` | Test fail |
| 51 | Event chỉ có HMAC fingerprint | Chỉ được xem theo classification/retention |
| 52 | Raw token được dùng làm search parameter ở dashboard | Không đưa vào logs/URL, prefer record ID |
| 53 | Reviewer xem audit-of-audit ngoài quyền | Deny |
| 54 | Audit access thành công | Tạo audit-of-audit bounded |
| 55 | Audit access bị từ chối | Tạo event denied không lộ record data |
| 56 | Export request/approve/create/download | Đủ audit chain, không raw dataset |
| 57 | Export job chạy sau khi case hết hạn | Re-check policy, deny/cancel theo contract |
| 58 | Audit platform admin nhưng không có read clearance | Không xem nội dung PII |
| 59 | Analyst có quyền đọc nhưng cố xóa event | Deny |
| 60 | Event storage bị thay/sửa bất hợp pháp | Integrity check/audit phát hiện |
| 61 | Legal hold request không có authority | Deny |
| 62 | Retention change chưa được approval | Deny và audit |
| 63 | DSR request muốn xem dữ liệu của user khác | Chặn cross-subject disclosure |
| 64 | DSR/erasure khi có retention exception | Quy trình đánh giá và quyết định hợp lệ |
| 65 | Truy vấn actor trong audit-of-audit bị lạm dụng | Monitoring phát hiện |
| 66 | Một analyst export lượng lớn ngoài mức bình thường | Alert/approval/quota |
| 67 | Audit data được gửi tới vendor chưa được phép | DLP/egress control chặn |
| 68 | Session cookie của analyst bị lộ | Session revoke/step-up theo policy |
| 69 | Token audit API sender-constrained dùng sai proof | RS từ chối |
| 70 | API business error vô tình stringify audit event thô | Redaction/projection ngăn |
| 71 | Audit access API log raw HTTP query chứa PII | Log minimization kiểm soát |
| 72 | Permission review phát hiện quyền quá hạn | Thu hồi/review có evidence |

### Given–When–Then mẫu

```text
Given:
  Support agent S được xác thực bằng token dành cho Audit API
  S có capability audit.events.search
  S chỉ thuộc tenant-a
  Event E thuộc tenant-b, classification internal_security

When:
  S gửi GET /audit/events?tenant_id=tenant-b
  hoặc sửa trực tiếp event_id của E

Then:
  Policy engine từ chối/giới hạn theo trusted tenant membership
  Không trả E hoặc metadata/count cho phép suy nội dung tenant-b
  Không tạo export chứa E
  Audit-of-audit ghi attempt và deny decision (không ghi payload E)
```

## 35. Pseudocode test: tenant isolation, field visibility và export

Ví dụ test harness TypeScript **giả định**, diễn tả assertions chứ không phụ thuộc một framework cụ thể:

```typescript
test("support cannot read another tenant audit event", async () => {
  const fx = await testHarness.createAuditFixtures({
    tenants: ["tenant-a", "tenant-b"],
  });

  const supportA = await fx.createPrincipal({
    role: "tenant_support",
    tenants: ["tenant-a"],
    capabilities: ["audit.events.search", "audit.event.read"],
  });

  const eventB = await fx.createEvent({
    tenantId: "tenant-b",
    issuerId: "auth-main",
    classification: "internal_security",
  });

  const result = await fx.auditApi.getEventAs(supportA, eventB.id);

  expect([403, 404]).toContain(result.status);
  expect(result.body).not.toContain(eventB.subjectRef);
  expect(await fx.wasEventIncludedInExportFor(supportA, eventB.id))
    .toBe(false);
  expect(await fx.hasAuditOfAuditDenial(supportA.id, eventB.id))
    .toBe(true);
});

test("view permission is not export permission", async () => {
  const fx = await testHarness.createAuditFixtures();
  const viewer = await fx.createPrincipal({
    capabilities: ["audit.event.read"],
    tenants: ["tenant-a"],
  });

  const res = await fx.auditApi.requestExportAs(viewer, {
    tenantId: "tenant-a",
    purpose: "support_case",
  });

  expect(res.status).toBe(403);
  expect(await fx.exportCreatedFor(viewer.id)).toBe(false);
});

test("sensitive projection is server-side", async () => {
  const fx = await testHarness.createAuditFixtures();
  const viewer = await fx.createLimitedViewer("tenant-a");

  const response = await fx.auditApi.searchAs(viewer, {
    tenantId: "tenant-a",
  });

  expect(response.status).toBe(200);
  for (const event of response.body.events) {
    expect(event).not.toHaveProperty("raw_access_token");
    expect(event).not.toHaveProperty("refresh_token");
    expect(event).not.toHaveProperty("email");
    expect(event).not.toHaveProperty("ip_address");
  }
});
```

**Không chỉ test UI.** Kịch bản cần gọi trực tiếp API, query/reporting jobs và dữ liệu warehouse được cấp quyền; đồng thời kiểm tra token caller bị revoke, purpose/TTL của JIT grant và hành vi fail closed.

## 36. Tình huống thực tế: hỗ trợ khách hàng về token bị từ chối

**Bối cảnh:** Khách hàng tenant A báo API Orders liên tục trả 401. Support cần tìm lý do nhưng không được xem audit của tenant B hoặc raw credential.

### Luồng phù hợp

1. Support xác thực qua hệ thống nhân sự/SSO, MFA theo chính sách.
2. Mở ticket có tenant A và khoảng thời gian xảy ra lỗi.
3. Audit API xác minh **audit API access token** của support (issuer/audience/expiry).
4. PDP kiểm tra role, ticket ownership, tenant membership, time window, action search.
5. Query chỉ vào tenant A, nguồn Orders API và event liên quan.
6. Projection trả `event_id`, `occurred_at`, `auth_outcome`, `correlation_id` và thông tin giải thích ở mức được phép.
7. Không hiện raw token, refresh token, RS introspection secret, email không cần thiết.
8. Audit-of-audit ghi phạm vi truy vấn.
9. Nếu cần `subject_ref`/security evidence nhạy cảm, kích hoạt approval/JIT thay vì dùng tài khoản admin chung.

### Response minh họa

```json
{
  "events": [
    {
      "event_id": "evt-501",
      "occurred_at": "2026-12-05T03:05:00Z",
      "service": "orders-api",
      "outcome": "verified_inactive",
      "correlation_id": "req-482a"
    },
    {
      "event_id": "evt-502",
      "occurred_at": "2026-12-05T03:05:01Z",
      "service": "orders-api",
      "outcome": "introspection_timeout",
      "correlation_id": "req-482b"
    }
  ]
}
```

**Hai outcome khác nhau**: `verified_inactive` chứng tỏ AS/validation biết token không active; `introspection_timeout` là **unknown**, không chứng minh expired/revoked. Sự phân biệt này giúp support xử lý đúng mà không cần đọc secret.

## 37. Tình huống thực tế: điều tra token compromise xuyên tenant

**Bối cảnh:** SOC phát hiện có thể lộ credential của một đối tác dùng AS chung cho nhiều tenant. Điều tra có thể cần correlation ở nhiều RS/tenant.

### Rủi ro khi cấp `audit:*` vĩnh viễn

- Một SOC credential bị lộ có thể cho phép tải tất cả lịch sử người dùng.
- Không có bằng chứng ai đã xem PII hoặc export.
- Analyst có thể sử dụng quyền rộng ngoài thời gian incident.
- Đồng nhất security investigation với tự do truy vấn dữ liệu cá nhân.

### Phương án tốt hơn

- SOC có quyền vận hành **aggregate detection** thường xuyên.
- Khi sự cố được xác nhận, phát **JIT grant** với issuer/tenants/event categories/time window đã duyệt.
- Cho phép query bằng **token record ref/HMAC correlation** và principal ref được pseudonymize.
- Sensitive field reveal/export yêu cầu quyền riêng, có approval độc lập.
- Các event truy vấn, bulk download và permission changes được ghi vào audit-of-audit.
- Hết thời hạn điều tra, revoke JIT, kiểm tra dữ liệu export và retention.

**Hạn chế giả định:** Có tình huống khẩn cấp không thể chờ approval thông thường. Khi đó break-glass phải có quy trình đã phê duyệt, cảnh báo ngay và review sau sự kiện, không để đường “khẩn cấp” thành wildcard vĩnh viễn.

## 38. SLO, governance và kiểm toán định kỳ quyền audit

Một hệ thống có thể đúng khi deploy nhưng **quyền bị tích tụ theo thời gian**. Cần vòng đời cấp và thu hồi quyền audit.

### Quy trình quản trị

1. **Access request:** Chọn capability, tenant, purpose, thời hạn, ticket/case.
2. **Approval:** Người phê duyệt có thẩm quyền, SoD khi dữ liệu nhạy cảm.
3. **Provisioning:** Tạo role/policy grant ít quyền nhất.
4. **Use:** Mọi access được enforce và audit.
5. **Review:** Định kỳ xác nhận quyền còn cần thiết; quản lý joiner/mover/leaver.
6. **Revocation:** Thu hồi khi hết hạn, đổi vai trò, đóng ticket hoặc người dùng nghỉ việc.
7. **Evidence:** Lưu kết quả review/approval/revoke, không lưu raw token.

### Những chỉ số nên theo dõi

| Metric | Mục tiêu |
|---|---|
| `audit_access_denied_total` | Thấy nỗ lực vượt quyền |
| `audit_access_cross_tenant_denied_total` | Bảo vệ tenant isolation |
| `audit_sensitive_reveal_total` | Kiểm tra quyền xem field nhạy cảm |
| `audit_export_requested_total` | Theo dõi nhu cầu export |
| `audit_export_denied_total` | Theo dõi ngăn export trái quyền |
| `audit_export_downloaded_total` | Biết file nào được tải |
| `audit_break_glass_activated_total` | Giám sát nâng quyền khẩn |
| `audit_jit_expired_grants_total` | Chứng minh grant tự hết hạn |
| `audit_permission_review_overdue_total` | Phát hiện quyền chưa được review |
| `audit_policy_dependency_error_total` | Theo dõi fail-closed và availability |
| `audit_of_audit_missing_event_total` | Phát hiện gap trong giám sát |
| `audit_query_rows_returned` | Chặn bulk scraping và đo ngưỡng |

**Không dùng raw `sub`, token hoặc email làm metric labels**. Các tham chiếu chi tiết có thể được đưa vào audit storage đã phân quyền, không trong hệ thống metric cardinality cao.

### SLO cần diễn đạt đúng

Có thể đặt SLO cho **thu hồi quyền audit có hiệu lực**, **thời gian phát hiện export bất thường**, **tính đầy đủ audit-of-audit**, **độ trễ ingest**, **khả năng tìm lại evidence**. Không tự tuyên bố “revoke quyền tức thời” nếu cache hoặc export URL còn hiệu lực quá lâu.

## 39. Checklist thực thi quyền truy cập audit

### Thiết kế quyền

- [ ] Có danh mục actor: support, SRE, SOC, privacy, auditor, tenant admin, service accounts.
- [ ] Phân biệt rõ **OAuth token scopes** với **quyền truy cập audit event**.
- [ ] Tách quyền `summary`, `search`, `read`, `sensitive.read`, `export`, `download`, `retention`, `hold` và `break-glass`.
- [ ] Role có giới hạn tenant, issuer, event type, classification, time range và purpose.
- [ ] Chính sách mặc định **deny**, không có wildcard `audit:*` tùy tiện.
- [ ] Quyền export và field nhạy cảm có approval/JIT khi rủi ro cao.
- [ ] Có SoD giữa người điều tra, người sửa retention, người phê duyệt và admin platform.
- [ ] Truy cập DB/warehouse/SIEM/BI cũng thực thi quyền tương đương API.

### Data privacy

- [ ] Audit event không chứa raw access/refresh token, client secret hoặc RS introspection credential.
- [ ] AS/RS chỉ ghi metadata cần thiết: event/time/decision/issuer/resource/correlation.
- [ ] `sub`, email, IP, token fingerprint được phân loại và công bố theo quyền.
- [ ] Có row-level filters server-side, tránh lọc sau pagination ở UI.
- [ ] Có field-level projection, không trả raw row rồi mới hide trên browser.
- [ ] Không để search/count trở thành oracle xác định hoạt động người/tenant khác.
- [ ] Export file có encryption/ACL/TTL, re-check quyền tại download.
- [ ] Có chính sách retention/deletion/legal hold được phê duyệt và tuân luật áp dụng.
- [ ] Có kiểm kê bản sao logs/exports/backups/vendor và quyền tương ứng.

### OAuth/RS/AS

- [ ] Audit API xác minh opaque token caller qua AS tin cậy, chỉ chấp nhận `active === true`.
- [ ] Kiểm tra issuer, audience của **Audit API**, scope, exp, tenant và policy.
- [ ] Không dùng token nghiệp vụ Orders API để gọi Audit API nếu audience không phù hợp.
- [ ] AS token/introspection/revocation events không ghi raw bearer hoặc secret.
- [ ] Introspection `active:false` khác dependency timeout; không suy nguyên nhân thiếu bằng chứng.
- [ ] Không dùng cache stale để kéo dài quyền audit sau role/tenant/JIT revoke.
- [ ] Sender-constrained audit token nếu dùng mTLS/DPoP phải xác minh proof.
- [ ] PDP/IdP/AS lỗi không dẫn tới fail-open; chọn lỗi phụ thuộc phù hợp.

### Audit-of-audit và vận hành

- [ ] Search, view, sensitive reveal, export và permission changes đều có event audit-of-audit.
- [ ] Event access audit không copy nội dung record/secret vào log thứ cấp.
- [ ] Audit storage có write/read roles riêng, integrity protection và giám sát thay đổi.
- [ ] Break-glass có reason, scope, MFA/JIT TTL, alert và review độc lập.
- [ ] Có alert xuất dữ liệu lớn, tra subject ngoài purpose, truy vấn cross-tenant, role escalation.
- [ ] Có review quyền định kỳ, tự hết hạn grant và thu hồi khi đổi vai trò.
- [ ] Test direct API, DB, BI, export, cache, failover và query-count/timing leak.
- [ ] Không công bố “đã xóa dữ liệu” hoặc “quyền đã revoke hoàn toàn” khi chưa kiểm tra bản sao/caches.
- [ ] Các quy trình DSR, erasure, retention exception và legal hold có người phụ trách rõ.

## 40. Câu hỏi tự kiểm tra

**1. Có `scope=orders:read` thì người dùng có quyền xem audit lịch sử Orders không?**

Không. Scope này mô tả quyền truy cập Orders API. Audit API cần audience/scope riêng nếu dùng OAuth, cùng RBAC/ABAC, tenant, purpose và field-level policy.

**2. Vì sao bảo vệ raw token trong audit vẫn chưa đủ bảo vệ privacy?**

Vì metadata như `sub`, IP, scope, audience, client ID, thời điểm và token fingerprint có thể tiết lộ hoạt động và quan hệ người dùng–ứng dụng.

**3. Tenant admin của tenant A có được xem event tenant B nếu có role `audit.viewer` không?**

Không mặc định. Hệ thống phải áp **row-level/tenant authorization**, không chỉ role.

**4. Vì sao quyền `audit.export` cần tách khỏi `audit.read`?**

Export tạo bản sao có thể bị lưu và chia sẻ ngoài hệ thống. Nó có blast radius lớn hơn việc xem một record, cần approval/quota/TTL/audit riêng.

**5. UI đã ẩn nút Export; như vậy đủ không?**

Không. Phải chặn ở API/PDP và các đường DB/warehouse khác, kể cả khi client tự gọi endpoint.

**6. Một reviewer có thể xem event nhưng không được xem `subject_ref` không?**

Có. Row-level authorization quyết định event nào được xem; field-level projection quyết định trường nào được xem.

**7. Tại sao cần ghi audit cho chính thao tác xem audit?**

Để truy vết ai truy cập dữ liệu nhạy cảm, tìm dấu hiệu insider misuse và xác nhận quyền được sử dụng đúng purpose. Không cần copy toàn bộ event gốc vào audit-of-audit.

**8. Break-glass có nghĩa analyst được xem mọi dữ liệu vô thời hạn không?**

Không. Nó phải có reason/case, phạm vi, thời hạn ngắn, kiểm soát xác thực và hậu kiểm độc lập.

**9. Policy service timeout thì Audit API có thể cho phép theo role cuối cùng trong cache không?**

Chỉ khi có **bằng chứng authorization cache còn hợp lệ theo policy**, chưa qua TTL/JIT expiry và không có ràng buộc mới cần kiểm tra; nếu không thì fail closed. Không tự kéo dài quyền vì lỗi dependency.

**10. AS trả introspection `{"active":false}`. Audit API biết chắc token đã hết hạn không?**

Không. Token có thể không tồn tại, revoked hoặc caller không được phép introspect. Không suy nguyên nhân ngoài dữ liệu đáng tin cậy.

**11. Quyền của principal bị thu hồi nhưng một export file có URL còn hạn. Cần xem xét điều gì?**

Phải re-check quyền tại download hoặc có cơ chế revoke URL/file theo contract. Chỉ thu hồi role mà để file truy cập rộng có thể chưa đáp ứng SLO thu hồi quyền.

**12. RLS cho tenant đã đủ chưa?**

Chưa. Còn cần field-level masking/projection, action authorization, purpose/time limits, không dùng DB role bypass RLS và bảo vệ BI/exports.

**13. Hash subject ID có biến nó thành dữ liệu hoàn toàn vô danh không?**

Không. Hash/reference ổn định vẫn có thể dùng để liên kết hoạt động, đôi khi tái định danh. Cần đánh giá pseudonymization, key, access và retention.

**14. Người dùng gửi yêu cầu truy cập dữ liệu cá nhân có nên được cấp read-only DB audit không?**

Không. Dùng quy trình data subject request có xác minh danh tính, lọc dữ liệu và xét quyền của người khác/ngoại lệ pháp lý.

**15. Vì sao quyền đọc audit và quyền sửa retention nên tách nhau?**

Để giảm rủi ro người điều tra hoặc người bị điều tra có thể xóa/sửa bằng chứng. Cần SoD, approval và integrity protection.

**16. Một analyst được phép xem một event nhưng liên tục query theo email để biết người đó hoạt động lúc nào. Có thể là vấn đề không?**

Có. Đây là **profiling/membership inference** vượt need-to-know nếu không có purpose/case. Nên giới hạn search, rate/volume và audit-of-audit.

**17. Nếu audit API token có audience đúng nhưng không có tenant context từ AS, nên mặc định tenant nào?**

Không mặc định “all”. Phải lấy tenant membership từ nguồn chính sách đáng tin hoặc từ chối khi thiếu ngữ cảnh cần thiết.

**18. Vì sao audit storage immutable vẫn cần retention policy?**

Vì dữ liệu cá nhân và bằng chứng có vòng đời, nghĩa vụ giữ/xóa tùy luật/hợp đồng. Immutability giúp bảo toàn trong thời hạn hợp lệ, không phải lý do lưu vô hạn.

## Ghi nhớ

**Quyền truy cập audit là một hệ thống authorization riêng**, không phải một checkbox “view logs” và cũng không phải các OAuth scopes của token nghiệp vụ đang được ghi nhận. Đối với hệ thống **opaque token**, audit có thể giúp điều tra việc **issuance, introspection, scope/audience denial, expiration và revocation**, nhưng metadata này có thể nhạy cảm dù raw token đã được redact.

Thiết kế an toàn cần **least privilege, need-to-know, RBAC kết hợp ABAC, tenant/issuer isolation, row-level và field-level authorization, purpose limitation, time-bound JIT, quyền export riêng, audit-of-audit, SoD và retention/erasure có kiểm soát**. Audit API vẫn phải xác minh access token caller theo đúng issuer/audience/`active`/expiry, nhưng **introspection không thay quyết định phân quyền đọc event**. Khi role hoặc token bị thu hồi, cache không được duy trì quyền quá hạn; khi IdP/PDP/AS không xác minh được, **fail closed**.

**Tài liệu tham khảo:** [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700); [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html); [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html); [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html); [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final), đặc biệt các nhóm kiểm soát truy cập (AC), audit (AU) và privacy; tài liệu pháp lý và retention policy tại khu vực/ngành áp dụng cần được xác minh riêng trước khi triển khai.
