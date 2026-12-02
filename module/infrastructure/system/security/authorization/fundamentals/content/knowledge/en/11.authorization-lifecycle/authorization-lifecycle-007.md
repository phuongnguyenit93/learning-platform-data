# Thu hồi permission — Chấm dứt quyền truy cập trong authorization lifecycle

## Mục tiêu học tập

Trong mô-đun **SECURITY_AUTHORIZATION_FUNDAMENTALS**, mọi quyết định cấp quyền đều phải xét **principal**, **action**, **resource** và **context**. Bài **Thu hồi permission**, thuộc chương **Authorization lifecycle**, giải thích những gì phải xảy ra từ khi một quyền không còn cần thiết cho đến khi hệ thống thực sự ngừng cho phép hành động đó.

Sau bài học, bạn có thể:

1. Phân biệt thu hồi **grant**, **role assignment**, **group membership**, **tenant membership**, **permission của role**, **delegated scope** và **token/credential**.
2. Xác định quyền hiệu lực có thể còn tồn tại qua nhiều nguồn RBAC, ABAC, ACL trực tiếp, phân cấp tài nguyên và quyền cấp đối tượng.
3. Thiết kế quy trình có yêu cầu, phê duyệt, commit thay đổi, lan truyền, kiểm chứng và audit.
4. Xử lý cache, JWT, session, service principal, job bất đồng bộ và các đường tải tài nguyên trực tiếp sau khi thu hồi.
5. Viết kiểm tra an toàn phía server, mô tả rủi ro TOCTOU, xác định độ trễ thu hồi và kiểm thử các tình huống lạm quyền.

## 1. Thu hồi permission là gì?

**Thu hồi permission (permission revocation)** là quá trình làm chấm dứt hoặc thu hẹp sự cấp quyền đã tồn tại, để một principal không còn được thực hiện một action nhất định trên tài nguyên hoặc phạm vi tài nguyên được xác định.

Ví dụ, user **usr-17** được cấp quyền **invoice.export** trong tenant **org-a** để hoàn thành một dự án. Khi dự án kết thúc, người quản lý có thẩm quyền thu hồi quyền export đó. Mục tiêu là không còn request hợp lệ nào có thể sử dụng **grant đã thu hồi** để xuất dữ liệu.

~~~text
authorize(principal, action, resource, context)
     -> ALLOW | DENY

Trước thu hồi: usr-17 + invoice.export + org-a/invoice-81 -> ALLOW
Sau thu hồi:  usr-17 + invoice.export + org-a/invoice-81 -> DENY
              nếu không còn đường cấp quyền hợp lệ nào khác.
~~~

Điều kiện ở dòng cuối rất quan trọng: **thu hồi một grant không đồng nghĩa chắc chắn mất quyền hiệu lực**. User có thể vẫn được export nhờ một role, group hoặc ACL khác.

**Authentication** xác định user/service là ai; **authorization** quyết định được làm gì. User có thể tiếp tục đăng nhập và đọc dữ liệu sau khi bị thu hồi quyền export. Không cần vô hiệu hóa toàn bộ tài khoản để thu hồi một action riêng lẻ.

## 2. Cần xác định chính xác đối tượng được thu hồi

Từ “quyền” có thể chỉ permission được định nghĩa hoặc quan hệ cấp quyền. Hai thứ này khác nhau.

| Thao tác | Ví dụ | Ảnh hưởng |
| --- | --- | --- |
| **Revoke grant trực tiếp** | Gỡ document.delete của usr-17 trên doc-81 | Chỉ một nguồn cấp quyền đúng resource |
| **Remove role assignment** | Bỏ project_editor của usr-17 tại project A | Mất những quyền do assignment đó mang đến |
| **Remove group membership** | Bỏ user khỏi finance-export | Mất những quyền đi qua group đó |
| **Change role definition** | Xóa invoice.export khỏi finance_analyst | Ảnh hưởng tất cả principal dùng role |
| **Revoke ACL/inherited permission** | Gỡ ALLOW tại folder cha | Có thể tác động cả cây con |
| **Revoke tenant membership** | Loại user khỏi org-a | Ảnh hưởng những grant phụ thuộc membership tenant |
| **Revoke delegated consent** | Rút scope cho ứng dụng hành động thay user | Ảnh hưởng delegation đã cấp |
| **Revoke service grant** | Gỡ customer.write của sync-worker | Thu hẹp quyền workload |
| **Revoke credential/token** | Vô hiệu API key, refresh token hoặc session | Ngăn một cách xác thực cụ thể; grant khác có thể vẫn còn |
| **Disable principal** | Khóa user/service account | Có thể chặn nhiều action tùy policy, không nhất thiết xóa grant |

Thu hồi một **ALLOW** cũng khác với việc thêm **DENY tường minh**. Trong policy deny-overrides, DENY có thể chặn mọi nguồn ALLOW, nhưng nó không thay thế việc quản lý vòng đời các grant cũ và có thể gây phạm vi ảnh hưởng lớn hơn mong muốn.

Vì vậy trước khi thao tác, hãy hỏi: **Thu hồi action gì, đối với principal nào, trong tenant và resource nào, từ nguồn cấp nào, cho đến thời điểm nào?**

## 3. Các mốc trong vòng đời thu hồi

Một grant có thể được mô hình hóa với các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Requested: Xin quyền
    Requested --> Approved: Được duyệt
    Requested --> Rejected: Từ chối
    Approved --> Active: Có hiệu lực
    Active --> Expired: Đến hạn
    Active --> Suspended: Tạm ngừng
    Suspended --> Active: Kích hoạt lại được duyệt
    Active --> Revoked: Thu hồi
    Suspended --> Revoked: Thu hồi
    Expired --> [*]
    Revoked --> [*]
    Rejected --> [*]
~~~

Sơ đồ mang tính minh họa; không phải nền tảng nào cũng có đầy đủ trạng thái. Cần phân biệt **trạng thái grant tại nguồn** với **quyền thực sự đang được thực thi tại PEP**.

Một lần thu hồi thường có các mốc:

1. **Requested:** Có yêu cầu thu hồi, nhưng chưa nhất thiết được duyệt.
2. **Authorized/approved:** Hệ thống xác minh actor có quyền revoke trong phạm vi tương ứng và có phê duyệt cần thiết.
3. **Committed:** Grant/policy được thay đổi trong nguồn dữ liệu có thẩm quyền.
4. **Propagated:** PDP, PIP, cache hoặc các service liên quan đã nhận thay đổi.
5. **Enforced/verified:** Một phép kiểm tra tại PEP chứng minh request không còn ALLOW theo phạm vi mục tiêu.

~~~mermaid
sequenceDiagram
    participant Admin as Người quản lý
    participant PAP as PAP / Grant manager
    participant DB as Grant store
    participant EV as Event / Outbox
    participant PDP as PDP / PIP / Cache
    participant API as PEP / API

    Admin->>PAP: Yêu cầu thu hồi grant
    PAP->>PAP: Xác thực và authorize grant.revoke
    PAP->>DB: Commit revoke + audit
    DB-->>PAP: Version grant mới
    PAP->>EV: Phân phối thay đổi an toàn
    EV-->>PDP: Invalidate/đồng bộ
    API->>PDP: Kiểm tra quyền request mới
    PDP-->>API: DENY nếu không còn ALLOW khác
    PAP-->>Admin: Trạng thái thực tế của quy trình
~~~

Không nên báo “đã thu hồi hoàn toàn” chỉ vì trạng thái trong database là **revoked**. Phải biết những PEP nào đã dùng dữ liệu mới, token nào còn hạn và có đường grant khác còn ALLOW hay không.

**Thời điểm có hiệu lực** phải được định nghĩa rõ: request bắt đầu sau commit phải bị chặn, hay cả mutation commit sau revoke cũng phải bị chặn? Cam kết thứ hai đòi hỏi kiểm soát đồng thời mạnh hơn.

## 4. Thu hồi một nguồn nhưng quyền vẫn còn từ nguồn khác

Giả sử usr-17 có **invoice.export** tại org-a nhờ cả grant trực tiếp và group.

~~~mermaid
flowchart TD
    U["usr-17"] --> D["Grant trực tiếp: invoice.export"]
    U --> G["Group finance-ops"]
    G --> R["Role finance_analyst"]
    R --> P["Permission invoice.export"]
    D --> A["Quyền export hiệu lực"]
    P --> A
~~~

| Thay đổi | Đường trực tiếp | Group/role | Kết quả hiệu lực |
| --- | --- | --- | --- |
| Chưa thu hồi | ALLOW | ALLOW | Có thể ALLOW |
| Revoke grant trực tiếp | Không còn | ALLOW | Có thể vẫn ALLOW |
| Loại khỏi group | ALLOW | Không còn | Có thể vẫn ALLOW |
| Thu hồi cả hai đường | Không còn | Không còn | DENY nếu không còn đường khác |
| Thêm DENY tường minh | Tùy trạng thái | Tùy trạng thái | Theo policy combining; deny-overrides sẽ chặn |

Khi có RBAC và group lồng nhau, hãy lưu **provenance** của quyền: user → group → role → permission; user → direct ACL; user → tenant membership → role; hoặc quyền kế thừa từ tài nguyên cha.

### 4.1. Tài nguyên phân cấp

Một folder cha có thể cấp quyền đọc cho các tài liệu con. Xóa ACL trực tiếp ở tài liệu con không bảo đảm DENY nếu grant ở cha vẫn áp dụng. Ngược lại, thu hồi ALLOW tại cha có thể làm hàng nghìn tài liệu mất khả năng truy cập.

Hãy kiểm tra semantics của kế thừa, ranh giới dừng kế thừa và khả năng di chuyển tài nguyên sang cha khác. Quan hệ liên kết (link) không mặc nhiên là quan hệ cho phép kế thừa.

### 4.2. Tenant và object scope

Thu hồi **invoice.export** ở tenant A không được làm mất grant hợp lệ ở tenant B. Người quản trị A không được sửa grant thuộc B bằng cách đổi ID trên URL.

Tài liệu **doc-81** và **doc-82** dù cùng tenant vẫn là hai object khác nhau. Một revoke theo object chỉ nhắm đúng đối tượng và nguồn quyền đã được xác minh tại server.

### 4.3. ABAC và trạng thái principal

Ngay cả khi grant còn active, ABAC có thể từ chối vì account bị disabled, resource bị khóa, classification thay đổi hoặc thời hạn đã hết. Khi account được kích hoạt lại, grant còn sót có thể làm quyền “sống lại”.

Vì vậy offboarding không nên chỉ khóa tạm account rồi bỏ qua rà soát những grant tồn dư. Cần quản lý **vòng đời grant** riêng với **trạng thái principal**.

## 5. Ai được phép thu hồi quyền?

Thu hồi là một **action cần phân quyền**, ví dụ **grant.revoke**, **permission.manage** hay tên nghiệp vụ tương ứng.

~~~http
POST /api/tenants/org-a/grants/grant-204/revoke HTTP/1.1
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{"reason":"assignment_ended"}
~~~

Server phải:

1. Xác thực actor từ token/session đã kiểm chứng, không nhận **isAdmin** từ body.
2. Tải grant theo ID, xác minh principal mục tiêu, action, resource scope và tenant thật.
3. Kiểm tra actor có **grant.revoke** trên đúng tenant và phạm vi grant.
4. Áp dụng quy tắc phê duyệt, SoD hoặc bảo vệ danh tính nhạy cảm khi cần.
5. Ghi nguyên nhân, actor, thời điểm, phiên bản và kết quả do server xác nhận.

**Quyền revoke không nhất thiết đồng nghĩa quyền grant hay policy.publish.** Có thể tách các quyền này để người quản trị không tự cấp rồi tự phê duyệt hoặc che giấu dấu vết.

Một API cho phép revoke một credential không nhất thiết cho phép sửa mọi permission của service principal sở hữu credential đó.

## 6. Vai trò PEP, PDP, PAP, PIP

| Thành phần | Trách nhiệm trong thu hồi |
| --- | --- |
| **PAP / grant management** | Kiểm soát ai được sửa grant/policy, phê duyệt và version thay đổi |
| **Grant/policy store** | Giữ trạng thái quyền, nguồn cấp và lịch sử có thẩm quyền |
| **PIP** | Cung cấp membership, role, owner, ACL, tenant, trạng thái principal/resource hiện hành |
| **PDP** | Đánh giá quyền hiệu lực theo chính sách và thuộc tính; deny by default |
| **PEP** | Kiểm tra kết quả và **chặn thực thi** khi không có PERMIT hợp lệ |

Nếu PDP đã trả DENY mà PEP vẫn thực hiện truy vấn đọc hoặc thao tác ghi, việc thu hồi thất bại dù policy đúng. Nếu PIP còn dùng snapshot membership cũ, PDP có thể tiếp tục PERMIT.

Khi không truy xuất được dữ liệu quyền cần thiết, áp dụng **fail closed**. Không chuyển lỗi PDP/PIP hoặc trạng thái không rõ thành ALLOW.

## 7. Thu hồi role, group và định nghĩa permission

Các thao tác có mức ảnh hưởng khác nhau:

| Thao tác | Tác động | Cần kiểm tra |
| --- | --- | --- |
| Bỏ một role assignment | Thường một principal trong một scope | Có role hoặc ACL khác còn cấp action? |
| Bỏ user khỏi group | Quyền đi qua group | Group lồng và group khác còn cấp? |
| Xóa permission khỏi role definition | Mọi thành viên role bị ảnh hưởng | Có làm gián đoạn user/service hợp lệ? |
| Bỏ ACL document | Một object, có thể ảnh hưởng con | ALLOW từ parent hoặc share khác? |
| Revoke tenant membership | Quyền phụ thuộc tenant | Có grant/delegation độc lập cần xử lý? |
| Revoke delegated consent | Ứng dụng/tenant/user trong scope delegation | Token đã phát hành còn hiệu lực? |

Trước khi thay permission của role dùng chung, cần **impact analysis** các principal, tenant, workload và hành động bị ảnh hưởng. Để thu hồi quyền của một user, sửa role toàn cục thường là giải pháp quá rộng.

## 8. Token, session và credential sau thu hồi

JWT tự chứa vẫn có thể hợp lệ về **chữ ký, issuer, audience và thời hạn** sau khi grant trong database đã revoked. Cần phân biệt **token hợp lệ về xác thực** với **quyền còn hiệu lực theo chính sách hiện tại**.

- Thu hồi refresh token có thể ngăn cấp access token mới nhưng không tự vô hiệu hóa mọi access token đã phát hành.
- Thu hồi API key khóa một cách xác thực; nếu principal còn key khác hoặc workload identity khác, nó có thể tiếp tục xác thực.
- Logout hoặc khóa session không tự dọn các grant của account tại role/ACL.
- Access token có claim role cũ có thể còn được chấp nhận nếu API chỉ dựa vào claim và không kiểm tra trạng thái quyền hiện hành.

### 8.1. Các chiến lược hỗ trợ thu hồi

| Chiến lược | Cơ chế | Đánh đổi |
| --- | --- | --- |
| **Access token ngắn hạn** | Quyền cũ mất hiệu lực khi token hết hạn | Có cửa sổ cho đến expiry nếu PEP chỉ dựa vào claim |
| **Online authorization** | Mỗi request nhạy cảm hỏi PDP/nguồn grant hiện hành | Giảm độ trễ thu hồi, tăng dependency và latency |
| **Token introspection** | Kiểm tra trạng thái token tại nguồn có thẩm quyền | Phải quản lý cache và tính sẵn sàng |
| **Authorization epoch/version** | So version trong token/decision với version hiện hành | Cần đồng bộ và đảm bảo nơi thực thi biết version mới |
| **Token denylist** | Chặn token ID đã thu hồi | Cần phân phối danh sách và quản lý TTL |
| **Event-driven invalidation** | Phát sự kiện để PEP/PDP xóa cache | Có độ trễ, mất event và cần reconciliation |

Không có phương án phù hợp cho mọi hệ thống. Với **delete**, **export dữ liệu nhạy cảm**, **quản lý danh tính** và **thay policy**, nên ưu tiên cơ chế đối chiếu trạng thái quyền hiện hành và có SLA thu hồi chặt hơn.

**Không tuyên bố quyền đã mất ngay lập tức** nếu những access token còn hạn vẫn được cho phép mà chưa có kiểm tra revocation bổ sung.

## 9. Cache và tính mới của quyết định quyền

Một ứng dụng có thể cache PERMIT để giảm số lần hỏi PDP. Khi revoke, những quyết định cũ phải được kiểm soát.

~~~text
Sai:
    cache[resourceId] = PERMIT

Key có thêm phạm vi:
    cache[principalId, actor/delegatedScope, action,
          tenantId, resourceId, resourceVersion,
          policyVersion, relevantContext] = decision
~~~

Ngay cả key tốt vẫn có thể chứa một PERMIT cũ trong thời gian TTL. Cần kết hợp:

1. **Invalidate** theo principal, grant, tenant hoặc tập resource bị ảnh hưởng.
2. **Version/epoch** để PEP không dùng decision cũ khi policy/grant thay đổi.
3. **TTL giới hạn** phù hợp độ nhạy action.
4. **Event delivery có retry và reconciliation**, tránh một consumer mất sự kiện rồi giữ cache vô thời hạn.
5. **Fail closed** khi không kiểm chứng được độ mới bắt buộc.

Đừng chỉ invalidate cache ở API chính nhưng bỏ qua gateway, sidecar, service khác hoặc bản PDP dự phòng.

Nếu group lồng thay đổi, version chỉ của grant trực tiếp không đủ phản ánh hết principal chịu ảnh hưởng. Cần quản lý dependency và phạm vi invalidation phù hợp.

## 10. Job bất đồng bộ, service principal và đường truy cập phụ

Một permission bị revoke có thể còn được sử dụng qua những đường không phải request đồng bộ.

| Đường | Nguy cơ | Cách kiểm soát |
| --- | --- | --- |
| **Background job** | Job được xếp khi còn quyền, chạy sau revoke | Kiểm tra lại quyền tại thời điểm chạy hoặc dùng ủy quyền có hạn đã được thiết kế |
| **Delegated access** | Service vẫn làm thay user đã mất quyền | Xét actor, effective user, scope, tenant và trạng thái delegation |
| **Pre-signed URL** | URL vẫn dùng được đến hết hạn dù ACL user đã đổi | TTL, khả năng revoke phù hợp hoặc truy cập qua PEP |
| **Batch/GraphQL** | Đường phụ không kiểm tra quyền trên mỗi object | Xác minh mỗi action và resource tại server |
| **Object storage trực tiếp** | API chặn nhưng storage vẫn cho tải tệp | Kiểm soát capability, bucket và vòng đời URL |
| **Service account dùng chung** | Worker cũ dùng credential còn hiệu lực | Tách workload principal, thu hẹp grant và thu hồi credential |

**Ví dụ job export:** User tạo job khi còn quyền export, rồi bị thu hồi trước khi worker chạy. Nếu chính sách yêu cầu quyền **tại thời điểm thực thi**, worker phải kiểm tra lại và từ chối. Nếu tổ chức cho phép ủy quyền đã được chốt khi tạo job, cần chứng cứ ủy quyền có action, tenant, resource, expiry và cơ chế thu hồi được quy định rõ.

**Pre-signed URL** là một khả năng truy cập độc lập trong thời hạn của URL. Revoke một role user có thể không vô hiệu URL đó; phải đưa loại đường truy cập này vào SLA thu hồi ngay từ thiết kế.

## 11. Mô hình grant và bằng chứng thu hồi

Ví dụ một grant trước khi revoke:

~~~json
{
  "grantId": "grant-204",
  "principalId": "usr-42",
  "tenantId": "north",
  "action": "document.read",
  "resourceScope": "document:doc-70",
  "sourceType": "direct",
  "status": "active",
  "version": 4,
  "grantedAt": "2026-11-01T09:00:00Z",
  "expiresAt": null
}
~~~

Bản ghi sau thu hồi có thể là:

~~~json
{
  "grantId": "grant-204",
  "principalId": "usr-42",
  "tenantId": "north",
  "action": "document.read",
  "resourceScope": "document:doc-70",
  "status": "revoked",
  "version": 5,
  "revokedAt": "2026-11-28T10:00:00Z",
  "revokedBy": "usr-security-admin",
  "revocationReason": "assignment_ended"
}
~~~

Các JSON chỉ mô tả dữ liệu **server có thẩm quyền**. Client không được gửi actor, tenant, version hoặc trạng thái tự khai để sửa quyền ngoài scope.

Không nên xóa mọi dấu vết grant khi thu hồi: audit cần chứng minh **ai đã được cấp gì, khi nào và ai thu hồi**. Có thể dùng trạng thái revoked và audit append-only, hoặc kiến trúc event-sourced có kiểm soát.

## 12. Ví dụ PostgreSQL: revoke có điều kiện và outbox

Giả sử bảng **authorization_grants** có id, status, version, revoked_at, revoked_by cùng các trường principal, tenant, action và scope. Bảng **authorization_events** lưu audit; **authorization_outbox** lưu sự kiện để cập nhật cache/PDP.

Đoạn SQL dưới đây minh họa **bước commit**. Trước khi chạy, server phải **xác thực actor** và **kiểm tra quyền grant.revoke trên grant thực**, không dựa vào tenant ID/client tự khai.

~~~sql
BEGIN;

-- $1: grant_id
-- $2: expected_version
-- $3: verified_actor_principal_id

UPDATE authorization_grants AS g
SET
    status = 'revoked',
    version = g.version + 1,
    revoked_at = CURRENT_TIMESTAMP,
    revoked_by = $3
WHERE g.id = $1
  AND g.version = $2
  AND g.status = 'active'
RETURNING
    g.id, g.principal_id, g.tenant_id,
    g.action, g.resource_scope, g.version;

-- Ứng dụng PHẢI xác minh UPDATE trả đúng một dòng.
-- Nếu không có dòng: ROLLBACK; không báo thành công.

INSERT INTO authorization_events (
    grant_id, actor_principal_id, event_type, created_at
)
VALUES ($1, $3, 'grant_revoked', CURRENT_TIMESTAMP);

INSERT INTO authorization_outbox (
    aggregate_id, event_type, created_at
)
VALUES ($1, 'authorization_grant_revoked', CURRENT_TIMESTAMP);

COMMIT;
~~~

**Lưu ý triển khai:**

- Nếu UPDATE hoặc INSERT audit/outbox thất bại, transaction phải ROLLBACK. Trường hợp một grant đã revoked cần được xử lý idempotent theo hợp đồng API, không tái cấp quyền.
- Ví dụ SQL **chưa kiểm tra** actor có permission **grant.revoke**, chưa thể hiện cơ chế khóa/transaction bảo vệ điều kiện quản trị thay đổi đồng thời; phần đó bắt buộc có ở hệ thống thật.
- Outbox giúp tránh sự cố grant đã commit nhưng process chết trước khi phát event. Consumer phải retry, xử lý trùng và reconcile.
- Event cần gắn với grant/version/scope tin cậy. Nếu role/group thay đổi ảnh hưởng nhiều principal, chỉ invalidate một grant ID là chưa đủ.
- Bản ghi audit chỉ lưu metadata cần thiết; không ghi credential hoặc dữ liệu nhạy cảm.

## 13. Ví dụ TypeScript: phân biệt revoked grant và quyền hiệu lực

Hàm sau giả định server đã materialize các grant (bao gồm quyền qua role/group/ACL) **cho đúng principal và object**. Nó minh họa việc bỏ qua grant revoked; không có nghĩa đã triển khai toàn bộ engine RBAC/ABAC.

~~~typescript
type Action = "document.read" | "document.update" | "document.delete";

type Principal = {
  id: string;
  status: "active" | "disabled";
  activeTenantId: string;
};

type Resource = {
  id: string;
  tenantId: string;
  deleted: boolean;
};

type Membership = {
  principalId: string;
  tenantId: string;
  active: boolean;
};

type Grant = {
  id: string;
  principalId: string;
  action: Action;
  tenantId: string;
  resourceId: string;
  status: "active" | "revoked";
  expiresAtMs: number | null;
  source: "direct" | "role" | "group" | "object_acl";
};

function isGrantEffective(
  grant: Grant,
  principal: Principal,
  action: Action,
  resource: Resource,
  nowMs: number
): boolean {
  return (
    grant.status === "active" &&
    (grant.expiresAtMs === null || grant.expiresAtMs > nowMs) &&
    grant.principalId === principal.id &&
    grant.action === action &&
    grant.tenantId === resource.tenantId &&
    grant.resourceId === resource.id
  );
}

function authorizeWithMaterializedGrants(
  principal: Principal,
  action: Action,
  resource: Resource,
  membership: Membership | null,
  grants: readonly Grant[],
  nowMs: number
): boolean {
  if (principal.status !== "active" || resource.deleted) return false;
  if (principal.activeTenantId !== resource.tenantId) return false;
  if (
    !membership?.active ||
    membership.principalId !== principal.id ||
    membership.tenantId !== resource.tenantId
  ) return false;

  return grants.some(grant =>
    isGrantEffective(grant, principal, action, resource, nowMs)
  );
}
~~~

**Giới hạn:** Code dùng ALLOW khi tìm thấy một grant active, chưa xét **DENY tường minh**, điều kiện ABAC, policy combining, quyền theo hierarchy, delegation hoặc snapshot version. Hệ thống production phải sử dụng bộ quyết định quyền đầy đủ; không bỏ qua rule hạn chế vì một grant ALLOW được materialize.

Nếu **grant-A** đã revoked nhưng **grant-B** vẫn active, hàm có thể trả true. Đây là minh họa quan trọng cho việc **không đồng nhất revoke một grant với mất quyền hiệu lực**.

Các đối tượng **grants**, **membership**, **principal** và **resource** phải được tạo hoặc truy xuất bởi server/PIP đáng tin cậy, không lấy trực tiếp từ request body.

## 14. Rủi ro TOCTOU khi revoke đồng thời

Một race condition điển hình:

1. Request R kiểm tra quyền và nhận **ALLOW**.
2. Quản trị viên revoke grant; transaction revoke commit.
3. Request R tiếp tục xóa/cập nhật dựa trên quyết định đã cũ.

Đó là **time-of-check to time-of-use (TOCTOU)**. Biện pháp tùy yêu cầu nhất quán:

| Yêu cầu | Phương án | Giới hạn |
| --- | --- | --- |
| Thu hồi có độ trễ giới hạn | TTL ngắn, event invalidate, giám sát | Có cửa sổ request cũ còn ALLOW |
| Kiểm tra ngay trước mutation | Tra grant hiện hành + conditional write | Vẫn cần xử lý race với revoke và grant gián tiếp |
| Tuần tự hóa revoke với action nhạy cảm | Transaction/isolation/lock theo thứ tự nhất quán | Chi phí và nguy cơ deadlock |
| Ràng buộc version | Kiểm tra authorization epoch và resource version tại commit | Cần nguồn version đáng tin và đồng bộ |

**Gọi PDP thêm một lần không tự giải quyết mọi race**. Nếu revoke vẫn có thể xảy ra giữa lần kiểm tra và commit ghi, phải dùng cơ chế giao dịch/phối hợp phù hợp với cam kết.

Phân biệt hai SLA: “request bắt đầu sau revoke commit phải DENY” và “mọi mutation commit sau revoke phải DENY”. SLA thứ hai mạnh hơn, đặc biệt khi phân quyền phụ thuộc nhiều DB và dịch vụ.

## 15. Quy trình thu hồi xuyên hệ thống

Một lần offboarding hoặc thu hồi toàn tenant có thể liên quan identity provider, API gateway, ứng dụng, object storage, CI/CD, secrets manager và đối tác.

Cần có inventory, phân tầng mức rủi ro, triển khai theo từng nguồn có thẩm quyền và theo dõi trạng thái từng hệ thống:

~~~text
requested -> authorized -> committed_local -> propagating
          -> verified_complete
          hoặc -> partially_applied / failed_requires_action
~~~

Không thể giả định tất cả hệ thống có transaction chung. Nếu một bước thất bại, hiển thị **pending** hoặc **partial** cùng retry và alert; không báo completed toàn bộ.

Với quyền nhạy cảm, có thể cần chặn tạm ở PEP/gateway khi hệ thống downstream chưa xác nhận revoke, nhưng biện pháp đó cũng phải có policy và phạm vi rõ ràng.

### 15.1. Service principal và các bản sao workload

Thu hồi grant của service không đủ nếu những instance còn credential/token, hoặc service có role rộng qua group khác. Cần kiểm tra:

- Principal/workload owner và môi trường production, staging.
- Tất cả token và credential có thể còn hiệu lực.
- Job và queue consumer đang sử dụng principal.
- Scope tenant/action/resource và các đường grant gián tiếp.
- Actor service và effective user nếu service làm việc thay người dùng.

Không cho worker có quyền kỹ thuật rộng dùng đặc quyền của mình để thực thi thay user đã mất quyền, nếu không có delegated scope hợp lệ; đó là nguy cơ **confused deputy**.

## 16. Audit và thời điểm hoàn tất

Bản ghi thu hồi nên có:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| requestId | revoke-918 | Ghép log xuyên hệ thống |
| actorPrincipalId | usr-security-admin | Ai thực hiện |
| targetPrincipalId | usr-42 | Ai bị thay đổi quyền |
| grantId/source | grant-204/direct | Nguồn bị thu hồi |
| tenantId | north | Phạm vi tenant |
| action/resourceScope | document.read/doc-70 | Phạm vi permission |
| authorizationDecision | PERMIT | Actor có quyền revoke không |
| changeOutcome | committed | Kết quả cập nhật nguồn |
| propagationOutcome | acknowledged/pending | Tình trạng đồng bộ |
| verifiedOutcome | DENY/still-ALLOW/unknown | Quyền hiệu lực đã kiểm tra |
| policyVersion/grantVersion | v18/5 | Truy vết phiên bản |
| reason/timestamp | assignment_ended/thời điểm | Cơ sở nghiệp vụ và điều tra |

**Quyết định ALLOW cho API revoke không đồng nghĩa revoke đã hoàn tất.** Có thể xảy ra conflict, lỗi database, cache cũ hoặc nguồn ALLOW khác.

Chỉ số nên theo dõi: **time-to-commit**, **time-to-enforce**, độ trễ propagation, số revoke partial, số quyền dư sau revoke và số permit cache/token vượt thời hạn được chấp thuận.

Không ghi access token, refresh token, private key, API key hay nội dung tài liệu nhạy cảm trong audit. Công cụ xem quyền và log cũng cần được phân quyền.

## 17. Ma trận kiểm thử thu hồi

Giả sử hai user, hai tenant **north/south**, hai document, các role/group lồng, ACL trực tiếp và một service principal dùng token tải dữ liệu. Kiểm tra qua **PEP/API**, không chỉ UI.

| Tình huống | Kết quả cần xác minh |
| --- | --- |
| Revoke grant trực tiếp nhưng role vẫn cấp cùng permission | Không tuyên bố mất quyền nếu còn ALLOW |
| Loại user khỏi group nhưng group khác còn cấp quyền | Phát hiện và giải thích đường ALLOW còn lại |
| Revoke permission tại north | Không xóa nhầm quyền hợp lệ tại south |
| User chỉ có grant.read gọi API revoke | Server DENY |
| Client đổi grantId sang tenant khác | Server kiểm tra scope và tenant thật |
| Role definition bị bỏ quyền delete | Các principal phụ thuộc role được đánh giá lại |
| Bỏ ACL con nhưng cha vẫn cấp ALLOW | Kết quả theo chính sách kế thừa, không mặc định DENY |
| Revoke membership khi JWT còn hạn | Tuân theo chính sách revocation; không chỉ tin claim cũ |
| Revoke refresh token, access token còn hạn | Không báo access token đã mất hiệu lực nếu chưa có bằng chứng |
| Invalidate cache của một PEP, PEP khác vẫn giữ ALLOW | Phát hiện trạng thái chưa đồng bộ |
| PDP/PIP lỗi trong lúc xét quyền | Fail closed với action được bảo vệ |
| Revoke đồng thời với DELETE đang xử lý | Thử thứ tự commit theo SLA đã định |
| Job được queue trước revoke, chạy sau revoke | Kiểm tra lại theo chính sách hoặc ủy quyền có hạn |
| Signed URL được cấp trước revoke | Xác minh TTL và cơ chế thu hồi theo hợp đồng |
| API đọc bị chặn nhưng download trực tiếp vẫn hoạt động | Chưa đóng đợt revoke, phát hiện bypass |
| Revoke trùng cùng grant | Idempotent, không tái cấp quyền |
| Hai admin revoke cùng grant với version khác nhau | Conflict xử lý đúng, không ghi sai audit |
| Event invalidate bị mất | Retry/reconciliation phát hiện và sửa trạng thái |
| Downstream revoke thất bại | Ghi partial/pending, không báo hoàn tất |
| Account bị khóa rồi kích hoạt lại | Grant cũ không được sống lại trái chính sách |

## 18. Bài tập tình huống: thu hồi export sau khi chuyển bộ phận

**Bối cảnh:** SaaS có hai tenant **alpha** và **beta**.

- User **usr-90** trước đây làm tài chính ở alpha, hiện phụ trách nội dung ở beta.
- usr-90 có grant trực tiếp **invoice.export** ở alpha, đồng thời là thành viên **alpha-finance**, group này cũng cấp quyền export.
- API dùng JWT có claim role cũ; một số PEP cache PERMIT.
- Một job export của usr-90 được xếp hàng nhưng chưa chạy.
- Service **export-worker** có quyền xử lý job theo tenant và chạy ở cả alpha/beta.
- Admin alpha cần thu hồi export của usr-90 tại alpha mà không ảnh hưởng quyền hợp lệ ở beta.

**Câu hỏi:**

1. Vì sao xóa grant trực tiếp chưa đủ?
2. Cần xác định và thay đổi những nguồn quyền nào?
3. JWT cũ/cache PERMIT gây ảnh hưởng gì tới thời điểm hiệu lực?
4. Job được queue trước revoke có nên chạy sau revoke không?
5. Export-worker có thể dùng đặc quyền service để bỏ qua quyền user không?
6. Cần xác minh gì trước khi đánh dấu completed?
7. Nếu PDP/PIP không sẵn sàng, có thể ghi verified=DENY không?

**Gợi ý lời giải:**

1. User còn ALLOW qua group alpha-finance hoặc nguồn khác, nên quyền hiệu lực có thể vẫn tồn tại.
2. Gỡ grant trực tiếp và membership/role liên quan trong alpha; rà soát ACL, delegation, group lồng và tenant scope. Không ảnh hưởng beta.
3. Token còn hạn có thể mang claim cũ; cache có thể giữ PERMIT. Phải có TTL/version/introspection/online check theo SLA thu hồi.
4. Nếu policy yêu cầu quyền tại thời điểm thực thi, job phải kiểm tra lại và từ chối. Nếu dùng ủy quyền chốt trước, phải có scope, expiry và điều kiện revoke rõ.
5. Không. Cần xét actor, effective user và delegated scope; tránh confused deputy.
6. Kiểm tra commit, propagation, PEP tại alpha trả DENY cho export, không có đường quyền khác và các quyền hợp lệ của beta vẫn hoạt động. Ghi audit kết quả.
7. Không. Chỉ có thể ghi **unknown/pending** và chặn hành động theo fail closed; không tuyên bố xác minh khi chưa có bằng chứng.

## 19. Checklist đóng một lần thu hồi

- [ ] Xác định chính xác principal, action, resource và tenant bằng dữ liệu đáng tin.
- [ ] Actor có quyền revoke trên đúng scope; có phê duyệt khi cần.
- [ ] Rà soát mọi nguồn grant trực tiếp và gián tiếp.
- [ ] Chọn phạm vi thu hồi đủ chính xác, tránh tác động quyền hợp lệ khác.
- [ ] Commit thay đổi và audit nhất quán, kiểm tra version/idempotency.
- [ ] Xử lý đồng bộ hoặc hiệu lực cache, policy, token, session, credential.
- [ ] Kiểm tra job, delegation, signed URL và API phụ.
- [ ] Giải quyết race revoke với action nhạy cảm theo SLA.
- [ ] Xác minh tại PEP/PDP ở đúng tenant và object.
- [ ] Ghi rõ verified, pending, partial hoặc failed, không tự suy từ DB.
- [ ] Kiểm tra các quyền hợp lệ khác vẫn hoạt động.

## Ghi nhớ

**Thu hồi permission là một quá trình xuyên suốt authorization lifecycle, không chỉ là xóa một dòng grant.** Hệ thống phải biết quyền đến từ đâu, thu hồi đúng phạm vi theo **principal, action, resource và context**, cập nhật PEP/PDP/PIP và quản lý token, cache, job cùng những đường grant gián tiếp. **Deny by default** và **fail closed** bảo vệ tài nguyên khi không còn ALLOW hợp lệ hoặc khi không thể xác minh trạng thái. Một đợt thu hồi chỉ được coi là hoàn tất theo phạm vi đã cam kết khi **quyền hiệu lực tại điểm thực thi** được kiểm chứng, và các hệ thống chưa đồng bộ hoặc ngoại lệ đều được ghi nhận rõ.
