# Cache authorization decision

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **cache authorization decision** là gì, khác cache dữ liệu, cache identity, cache policy và cache kết quả truy vấn.
2. Mô tả ranh giới giữa **Policy Enforcement Point (PEP)**, **Policy Decision Point (PDP)**, **Policy Information Point (PIP)**, **policy administration** và tầng cache.
3. Phân tích khi nào được cache **PERMIT**, **DENY**, **NOT_APPLICABLE**, **INDETERMINATE**; vì sao một kết quả hợp lệ trong quá khứ không đương nhiên hợp lệ ở request hiện tại.
4. Thiết kế cache key và điều kiện hiệu lực có tính đến **principal, tenant, action, resource, policy/grant/ACL version, audience, session và ngữ cảnh rủi ro**.
5. Chọn thời hạn TTL, invalidation và mức nhất quán phù hợp với **revocation SLA**, tài nguyên nhạy cảm, độ mới của context và khả năng hệ thống.
6. Ngăn **cross-tenant authorization leakage, stale PERMIT, confused deputy, BOLA/IDOR, TOCTOU, quyền mở rộng do lỗi PDP/cache, cache poisoning**.
7. Đánh giá giới hạn Redis, local cache, distributed cache, cache stampede, eventual consistency, clock skew, failover và việc cập nhật quyền ở nhiều vùng.
8. Áp dụng ví dụ Python, unit test âm, SQL có điều kiện, ma trận kiểm thử, ADR và checklist để chứng minh thiết kế trước triển khai.

## 1. Tại sao phải cache quyết định phân quyền?

Một nền tảng SaaS có API hiển thị danh sách hóa đơn. Với mỗi request, backend thường phải:

1. Xác thực session hoặc access token.
2. Xác định user, tenant, vai trò và điều kiện xác thực bổ sung.
3. Tải metadata của hóa đơn hoặc một tập tài nguyên.
4. Hỏi policy engine xem chủ thể được phép làm hành động này hay không.
5. Chỉ khi được phép mới đọc/trả dữ liệu và thực hiện side effect phù hợp.

Nếu Policy Decision Point phải tra vai trò, nhóm, ACL, tenant membership, trạng thái tài nguyên và policy liên quan qua nhiều dịch vụ, việc đánh giá có thể tốn thời gian. Một số ứng dụng sẽ cache kết quả:

```python
if authorization_cache.get((user_id, invoice_id)):
    return invoice_repository.get(invoice_id)
```

Đoạn code ngắn nhưng **không an toàn**. Nó thiếu action, tenant, phiên đăng nhập, policy version, trạng thái resource, thời gian hết hạn và nguồn của quyết định. Một permission cũ có thể sống lâu hơn quá trình thu hồi quyền; một kết quả dành cho `invoice:read` có thể bị dùng nhầm khi `invoice:export`.

> **Bất biến:** Một cache hit **chỉ được thay thế việc đánh giá chính sách mới** trong phạm vi mà policy đã cho phép sử dụng lại quyết định, với các điều kiện **vẫn chứng minh được đúng**. Nếu không chứng minh được hiệu lực của quyết định, không tự cho phép truy cập.

Đây là bài thuộc chương **Authorization design** trong module *Secure Design Principles*. Trọng tâm không chỉ là tối ưu tốc độ mà là giữ **least privilege, complete mediation, secure defaults, defense in depth và fail-secure behavior** khi thêm một tầng lưu trạng thái có thể cũ.

### 1.1. Ví dụ thu hồi quyền

Lúc 09:00, user `alice` được phép `invoice:read` trong tenant A. PDP trả `PERMIT`, ứng dụng cache trong 30 phút.

Lúc 09:01, quản trị viên xóa Alice khỏi nhóm kế toán. Nếu request lúc 09:02 nhận **cached PERMIT** mà không có cơ chế cập nhật hoặc kiểm soát hiệu lực, hệ thống vẫn trả dữ liệu dù quyền đã bị thu hồi.

Ở hệ thống đọc dữ liệu công khai, cửa sổ lệch vài giây có thể được policy chấp nhận. Với quyền xuất dữ liệu cá nhân hàng loạt, duyệt chuyển tiền hoặc thay IAM, sự trì hoãn đó có thể **không chấp nhận được**. Vì vậy **không có TTL chung an toàn cho mọi hành động**.

### 1.2. Cache phải tăng tốc, không tạo thêm thẩm quyền

Một hệ thống phân quyền có thể dùng cache như **bản sao có điều kiện**, không phải nơi tự quyết định quyền. Cần trả lời:

- Ai phát hành quyết định ban đầu và đang dùng phiên bản policy nào?
- Một cache entry có thể áp dụng lại với **ai, thao tác gì, object nào, ở tenant nào**?
- Các dữ kiện quyết định quyền có thể đổi trong TTL không?
- Có nguồn **revision/epoch** hoặc cơ chế vô hiệu hóa được bảo đảm không?
- Khi dependency mất kết nối, hệ thống được phép dùng kết quả cũ đến mức nào?
- Có thể chứng minh một request DENY **không gây side effect** ở DB, queue, storage và external API không?

## 2. Tách các loại cache liên quan tới identity và authorization

| Loại cache | Nội dung | Rủi ro chính | Cơ chế bảo vệ |
|---|---|---|---|
| **Authentication/session cache** | Session còn hoạt động, token introspection, device state | Session bị revoke nhưng vẫn được nhận | Session epoch, expiry, token revocation, issuer policy |
| **Identity/attribute cache** | Nhóm, role, tenant membership, assurance | Thuộc tính cũ được PDP dùng để cấp quyền | Attribute version, freshness, source authority |
| **Policy bundle cache** | Rule/logic của PDP | Rule cũ sau thay chính sách | Signed/versioned policy, atomic rollout, rollback control |
| **Authorization decision cache** | PERMIT/DENY cho subject/action/resource/context | Stale PERMIT, cache-key collision, chéo tenant | Exact key, bounded validity, revocation/version |
| **Resource metadata cache** | Owner, tenant, ACL, classification, status | Object đổi owner/status nhưng metadata cũ | Resource/ACL revision, transaction, query scope |
| **Response/data cache** | Nội dung invoice/report đã trả | Trả dữ liệu cũ hoặc của người khác dù policy đúng | Cache variation theo scope, authz trước release, invalidation |
| **Capability/token cache** | Delegated bearer, signed URL, STS token | Token bị replay hoặc tiếp tục sống sau revoke | Audience, scope, TTL, sender constraint, revoke |
| **Negative lookup cache** | Resource không tồn tại, user không thuộc nhóm | Không thấy resource/quyền mới sau cấp phép | Short TTL, scope, invalidation, phân biệt lỗi |

**Không thể chỉ cache decision đúng rồi trả dữ liệu mà quên bảo vệ response cache.** Ví dụ người dùng mới bị xóa quyền có thể vẫn tải được tài liệu bằng **signed URL** còn hiệu lực; quyết định PERMIT đã bị xóa khỏi Redis nhưng URL bearer chưa bị thu hồi.

## 3. Kiến trúc PEP, PDP, PIP và cache

### 3.1. Vai trò

- **PEP — Policy Enforcement Point:** nơi **chặn hoặc cho phép** request/side effect. Có thể nằm ở API, service, query boundary hoặc data service.
- **PDP — Policy Decision Point:** đánh giá quyền dựa trên policy, actor, action, resource và context.
- **PIP — Policy Information Point:** cung cấp thuộc tính, membership, ACL, resource state và các dữ kiện cần cho quyết định.
- **PAP/policy authority:** nơi quản trị, xuất bản, thay đổi và version hóa policy/grant.
- **Decision cache:** giữ bản sao quyết định cùng **căn cứ phiên bản và hạn dùng**; không tạo PERMIT mới.
- **Audit/observability:** ghi ai quyết định, hiệu lực, cache source/hit, thay đổi quyền và side effect.

```mermaid
flowchart LR
    U["Client / workload"] --> API["API adapter: authn"]
    API --> PEP["PEP / use case"]
    PEP --> M["Resource metadata + tenant scope"]
    PEP --> V["Authoritative versions / revocation state"]
    PEP --> C[("Scoped decision cache")]
    C -->|"Valid exact PERMIT"| PEP
    C -. "Miss / expired / invalid" .-> PDP["PDP"]
    PEP --> PDP
    PDP --> PIP["Identity / ACL / policy attributes"]
    PAP["Policy/grant authority"] --> PIP
    PAP --> V
    PDP --> C
    PEP -->|"Permit + transaction guard"| D[("DB / resource server")]
    PEP -->|"DENY/UNAVAILABLE"| X["No sensitive side effect"]
    PEP --> A[("Audit / metrics")]
```

**Mũi tên logic, không mặc định trình tự gọi chính xác của mọi hệ thống.** Một cache nằm trong PDP có thể không nhìn thấy actor trực tiếp; một PDP và PIP có thể hợp nhất. Dù bố trí thế nào, **PEP phải cưỡng chế** kết quả và dữ liệu/DB cần giới hạn quyền độc lập khi phù hợp.

### 3.2. “Mỗi lần truy cập đều kiểm tra quyền” có mâu thuẫn cache không?

**Complete mediation** đòi mọi đường truy cập tài nguyên phải đi qua cơ chế kiểm soát. Nó **không nhất thiết** đòi PDP gọi network cho mọi request nếu cache là một phần **được chứng minh là hợp lệ** của cơ chế quyết định.

Tuy nhiên, một ứng dụng bỏ qua PEP và tự đọc Redis để lấy `can_read=true` không thỏa complete mediation. PEP phải:

1. Xác định request/identity/context hiện tại.
2. Kiểm tra chính xác cache entry còn hợp lệ theo policy.
3. Trả PERMIT hoặc đánh giá lại từ PDP.
4. Chặn hành động khi không có bằng chứng PERMIT có hiệu lực.
5. Giữ các guard cấp resource/DB ở nơi side effect diễn ra.

### 3.3. Cache có thể đặt ở đâu?

| Vị trí | Điểm mạnh | Rủi ro |
|---|---|---|
| **Request-scope memoization** | Không lặp cùng check trong một request, dễ giới hạn tuổi | Dùng lại sau khi context/resource đổi giữa các bước |
| **In-process TTL cache** | Độ trễ thấp, không thêm network | Nhiều Pod không đồng bộ, revoke khó và mất state sau restart |
| **Shared Redis/cache service** | Dùng chung giữa replicas, atomic primitive | Replication, failover, namespace, ACL, outage, cache poisoning |
| **Bên trong PDP** | Policy engine kiểm soát key và version | PEP có thể không biết độ mới, policy updates/attributes có thể cũ |
| **At edge/gateway** | Giảm tải các service | Không đủ object state, backend bypass, nhầm role chung với quyền data |
| **Database-side policy/query** | Kiểm soát gần dữ liệu, tính nguyên tử theo transaction | Cần DB role/RLS đúng; một số policy động không ở DB |

Một bộ lọc role ở gateway có thể giảm tải nhưng **không thay** object authorization tại data service.

## 4. Security contract của một cached decision

Một decision entry nên có ngữ nghĩa rõ như:

```json
{
  "decision": "PERMIT",
  "subject": "user-42",
  "tenant": "tenant-a",
  "action": "invoice:read_summary",
  "resource": "invoice-17",
  "audience": "invoice-api",
  "policy_revision": 81,
  "subject_grants_revision": 12,
  "tenant_acl_revision": 7,
  "resource_acl_revision": 19,
  "session_generation": 4,
  "context_digest": "authenticated-context-fingerprint",
  "issued_at": "2026-12-03T09:00:00Z",
  "expires_at": "2026-12-03T09:00:20Z",
  "decision_source": "policy-service"
}
```

Đây là **mô hình minh họa**, không phải định dạng token chuẩn. `context_digest` cần lấy từ context đã xác minh, không chỉ lấy một chuỗi do client gửi. Việc serialise decision sang Redis cũng cần chống sửa trái phép và giới hạn quyền truy cập.

### 4.1. Các thành phần quan trọng

| Thành phần | Lý do |
|---|---|
| **Subject/actor** | Quyền thuộc chủ thể cụ thể, không dùng chung vì cùng role |
| **Session/credential generation** | Cùng user nhưng session bị revoke hoặc mức xác thực khác |
| **Tenant** | Không dùng PERMIT của tenant A cho tenant B |
| **Action** | Quyền `read` không thành `export`, `approve`, `write` |
| **Resource ID + scope** | Cùng role không có quyền trên mọi invoice |
| **Resource owner/classification/state/ACL revision** | Dữ kiện có thể đổi sau khi cache |
| **Policy revision** | Rule thay đổi làm quyết định cũ mất hiệu lực |
| **Membership/subject revision** | Đổi role, nhóm, khóa tài khoản, thu hồi grant |
| **Audience/workload** | Quyết định của `invoice-api` không được tự dùng ở `admin-api` |
| **Dynamic context** | IP/risk score, assurance, time window, device, purpose |
| **Issued-at / expiry** | Giới hạn cửa sổ có thể sử dụng lại |
| **Decision type** | Không đồng nhất DENY, UNKNOWN, NOT_APPLICABLE, UNAVAILABLE |

Một cache key thiếu **bất kỳ thuộc tính nào có thể thay đổi kết quả policy** đều có nguy cơ áp sai quyết định.

### 4.2. Tên key và hash

Một dạng logic:

```text
authz:v3:
  environment=<prod>
  audience=<invoice-api>
  subject=<user-42>
  session_generation=<4>
  tenant=<tenant-a>
  action=<invoice:read_summary>
  resource=<invoice-17>
  policy_revision=<81>
  subject_grants_revision=<12>
  tenant_acl_revision=<7>
  resource_acl_revision=<19>
  context_digest=<...>
```

Thực tế có thể serialize cấu trúc chuẩn rồi hash bằng hàm phù hợp để tránh key quá dài. **Hash không thay authorization**, và không đảm bảo chống dữ liệu đầu vào độc hại nếu key không được tạo từ context đúng. Tránh đưa raw bearer/token/session cookie vào cache key vì chúng có thể xuất hiện trong log và dump Redis.

### 4.3. Các field context không được tự khai

`tenant_id`, `is_admin`, `verified_device`, `support_grant`, `policy_revision` hoặc `actor_id` do client gửi không tự có thẩm quyền. Chúng phải lấy từ identity adapter, object repository, policy authority và nguồn trạng thái đã xác minh.

```python
# PHẢN VÍ DỤ: input do client chọn làm toàn bộ cache key.
key = (request.json["user"], request.json["tenant"], resource_id)
if cache.get(key) == "ALLOW":
    return export_all_invoices()
```

Kẻ tấn công có thể chọn danh tính/tenant khác, còn quyền `export` không được ràng buộc trong key. Kiểm tra cache không thể làm dữ liệu giả trở nên đáng tin.

## 5. PERMIT, DENY, INDETERMINATE và NOT_APPLICABLE

### 5.1. Chỉ PERMIT được dùng để mở quyền

Một PDP có thể trả:

- **PERMIT:** chính sách áp dụng và cho phép hành động trong context đã đánh giá.
- **DENY:** có căn cứ từ chối.
- **NOT_APPLICABLE:** chính sách đang xét không áp dụng; không phải PERMIT.
- **INDETERMINATE:** thiếu dữ kiện hoặc không đánh giá được chính sách.
- **UNAVAILABLE:** policy service hoặc nguồn thuộc tính không dùng được; tùy implementation có thể là lỗi riêng.

PEP cần phân biệt kết quả nội bộ dù phản hồi ra ngoài có thể tương tự nhau. **Không có PERMIT hợp lệ → không thực hiện hành động nhạy cảm.**

### 5.2. Có nên cache DENY?

Có thể, nhưng phải có hợp đồng rõ:

| Kết quả | Khi cache có thể hữu ích | Rủi ro |
|---|---|---|
| **PERMIT** | Read thấp rủi ro, context ổn định, TTL/revoke có căn cứ | **Stale allow** sau revoke/đổi owner/policy |
| **DENY** | Giảm tải các request lặp trái quyền | **Stale deny** sau khi vừa cấp quyền; lockout/DoS |
| **NOT_APPLICABLE** | Tối ưu nội bộ PDP khi kết hợp policies | Không được PEP nhầm là PERMIT |
| **INDETERMINATE** | Cache ngắn trạng thái lỗi để giảm tải có thể cân nhắc | Nếu chuyển thành default allow là lỗ hổng |
| **UNAVAILABLE** | Circuit breaker/health state, không phải grant | Lỗi tồn tại nhưng bị diễn giải thành quyền |

Trong phần ví dụ thực hành, **chỉ cache PERMIT cho action ít rủi ro**, không cache DENY để giữ semantics dễ kiểm chứng. Một hệ thống khác có thể cache DENY rất ngắn nếu product yêu cầu và đã có invalidation phù hợp.

### 5.3. Negative caching có thể giấu việc cấp quyền mới

Alice không có quyền đọc `invoice-17` lúc 09:00, PDP trả DENY. Admin cấp quyền cho Alice lúc 09:01, nhưng cache DENY 30 phút làm ứng dụng tiếp tục báo không có quyền. Đây chủ yếu là lỗi chức năng/availability, nhưng trong quy trình khẩn cấp cũng có thể gây hại.

Không vì tránh stale DENY mà **biến DENY cũ thành ALLOW** khi PDP lỗi. Cách xử lý là TTL/invalidation/version và yêu cầu đánh giá lại.

## 6. TTL không thể đứng một mình

Giả sử cache TTL cố định 10 phút; policy yêu cầu revoke có hiệu lực trong 30 giây. Nếu không có cơ chế invalidation đáng tin và verifier không kiểm tra revision, thiết kế **không đáp ứng SLA**.

### 6.1. Những giới hạn thời gian cần lấy min

Một cached PERMIT không được sống lâu hơn:

1. TTL tối đa theo loại action/risk.
2. Thời hạn của session/access token đã xác minh.
3. Thời hạn delegated grant/JIT access hoặc step-up.
4. Thời hạn của resource capability/policy validity.
5. Độ mới tối đa của các attribute dùng để ra quyết định.
6. Thời điểm phải re-check theo revoke SLA và policy loại action.

Công thức ý tưởng:

\[
t_{\mathrm{expire}} =
\min(t_{\mathrm{issued}} + \mathrm{TTL}_{\mathrm{risk}},
t_{\mathrm{session}},
t_{\mathrm{grant}},
t_{\mathrm{policy}},
t_{\mathrm{context}})
\]

**Chỉ những hạn đã được xác định và có cơ sở tin cậy mới được sử dụng.** Nếu không biết một hạn bắt buộc, không tự đặt “vô hạn” để cache.

### 6.2. TTL và revocation event

Một hệ thống có thể gửi sự kiện `RoleRevoked` để xóa các cache entries. Đây là tối ưu mạnh nhưng phải xác định:

- Ai tạo sự kiện và lúc nào **so với commit thay đổi role**?
- Event có thể mất, đến trễ, đến trùng hoặc đảo thứ tự không?
- Mọi Pod/region nhận được event và thực thi invalidation thế nào?
- Nếu cache service không khả dụng lúc invalidate, entry cũ có còn không?
- Có cơ chế **revision/epoch** để chặn stale PERMIT ngay cả khi event mất không?
- SLA thu hồi được đo từ thời điểm **có thẩm quyền** nào?

Không được tuyên bố “revoke tức thì” chỉ vì đã publish event vào broker nếu chưa chứng minh end-to-end propagation.

### 6.3. Revocation SLA là điều kiện thiết kế

Ví dụ: chính sách yêu cầu các quyền hỗ trợ bị thu hồi có hiệu lực trong 10 giây. Một cache PERMIT 60 giây **không thể đáp ứng bằng TTL đơn thuần**. Cần TTL ngắn hơn đáng kể, hoặc kiểm tra phiên bản/thu hồi từ nguồn nhất quán trước khi dùng cached PERMIT, và đo lường/cảnh báo.

**Trường hợp quyền cao:** với `iam:grant_admin`, `payment:approve`, `secrets:export`, thường cần đánh giá mới ở thời điểm hành động hoặc quyết định rất ngắn với guard tại commit; không áp dụng TTL theo lợi ích tối ưu latency chung.

### 6.4. Time-of-check/time-of-use vẫn tồn tại

Ngay cả khi PDP được gọi live, quyền có thể đổi **sau PERMIT nhưng trước DB commit**. Cache khiến khoảng thời gian này đáng chú ý hơn, nhưng loại cache không tự giải quyết TOCTOU.

Với thao tác có side effect, cần transaction, row version, tenant/owner guard, status check và policy/revoke semantics rõ ở thời điểm commit.

## 7. Quyền theo đối tượng, tenant và dữ liệu nhạy cảm

Một cache key theo `role=accountant` hoặc `user_id` thôi là không đủ cho **object authorization**.

### 7.1. Tenant isolation

User Alice thuộc tenant A và tenant B nhưng quyền ở hai tenant khác nhau. Nếu cache key chỉ `(alice, invoice:read)`, một PERMIT trong A có thể bị áp cho B.

```text
ALICE / tenant A / invoice-1 / invoice:read => PERMIT
ALICE / tenant B / invoice-2 / invoice:read => DENY
```

Mọi thành phần quyết định quyền cần scope theo **tenant hiện tại và resource thật**, không chỉ theo tenant mà client tự khai. Cần kiểm tra tenant của resource từ nguồn server và dữ liệu thực tế.

### 7.2. IDOR/BOLA

Kẻ tấn công biết ID `invoice-2` của tenant khác. Nếu backend lookup cache bằng `resource_type=invoice` thay vì `resource_id` và owner, permission có thể bị áp quá rộng. Đây là nhóm lỗi **Broken Object Level Authorization** ngay cả khi request có JWT hợp lệ.

### 7.3. Field-level permission

Quyền `invoice:read_summary` không đồng nghĩa quyền xem số tài khoản ngân hàng, internal notes hoặc xuất toàn bộ báo cáo. Nếu cùng endpoint hỗ trợ `fields=all`, trường dữ liệu được trả cũng là **context của authorization**, hoặc tốt hơn dùng action/projection cụ thể.

### 7.4. Dữ liệu trả về có thể có TTL khác permission

Sau cache PERMIT, response cache chứa full invoice của Alice có thể còn sống trong CDN hoặc signed URL storage. Quyền bị thu hồi không đồng nghĩa các capability được cấp trước tự biến mất. Thiết kế **authorization decision cache** phải đồng thời review **response cache, object storage URL, browser cache và CDN**.

## 8. Ngữ cảnh động và risk-adaptive authorization

Một policy có thể phụ thuộc:

- Mức MFA/step-up trong phiên.
- Thiết bị đáng tin, session age, sign-in risk.
- IP/ASN/địa điểm mạng hoặc vùng triển khai, với chính sách riêng.
- Giờ làm việc, break-glass window, incident mode.
- Trạng thái legal hold, classification, owner và record status.
- Delegation grant, ticket/approval, separation of duties.
- Tổng hạn mức giao dịch, quota và trạng thái hành động trước đó.

**Không thể cache PERMIT mà bỏ những biến này khỏi key/validity.**

### 8.1. Context không ổn định → tránh shared cache

Một policy “cho phép hoàn tiền dưới hạn mức khi user vừa step-up trong 2 phút và không tự duyệt giao dịch của mình” không phù hợp với cache có TTL 5 phút chỉ theo role.

Có thể:

- Không cache decision cho action này.
- Chỉ memoize trong một request với snapshot đáng tin và recheck tại commit.
- Cache các **attribute ổn định** nhưng vẫn đánh giá điều kiện động từ authority mới.
- Dùng policy/result có version và validity cực ngắn, nếu hệ thống chứng minh được.

### 8.2. Không đưa raw PII/secret vào cache key

Dù context thay đổi, đừng log/chèn raw access token, mật khẩu, full IP khi không cần, số thẻ hoặc signed URL vào key. Có thể dùng một **context fingerprint** được tạo từ thuộc tính đã xác minh và đã chuẩn hóa, nhưng phải tránh collision, thiếu trường và không làm mất sự phân biệt policy cần.

### 8.3. Revocation và assurance

Một user login lại bằng MFA có thể được PERMIT cho export; cùng user trong phiên cũ không MFA không được dùng cùng cache entry. Vì vậy cần ràng buộc **authentication context/session generation/assurance** đã được xác minh. Thay đổi session/capability không được bị lẫn thành permission mới.

## 9. Policy version, grant version và resource revision

### 9.1. Vì sao chỉ có `policy_version` chưa đủ?

Policy rule có thể không đổi, nhưng:

- Alice bị xóa khỏi nhóm accountant.
- Tenant đổi quản trị viên.
- Owner của invoice chuyển sang user khác.
- ACL trực tiếp của object bị thay.
- Support delegation grant bị revoke.
- Session bị khóa.

Nếu key chỉ chứa `policy_version`, mọi thuộc tính thay đổi trên **PIP** vẫn có thể khiến cached PERMIT sai.

### 9.2. Mô hình version/epoch

Một kiến trúc có thể duy trì:

| Watermark | Khi nào tăng | Ai quản lý |
|---|---|---|
| `policy_revision` | Khi thay rule/policy bundle có thẩm quyền | Policy authority/PAP |
| `subject_grants_version` | Khi user role, group, tenant membership, grant/revoke thay | Identity/grant authority |
| `tenant_acl_version` | Khi quyền cấp tenant thay | Tenant ACL authority |
| `resource_acl_version` | Khi owner, ACL, classification, trạng thái liên quan đổi | Resource authority/DB |
| `session_generation` | Khi session/step-up/revocation state thay | Authentication/session authority |
| `workload_policy_version` | Khi IAM/policy service-to-service thay | Workload IAM/control plane |
| `context_digest` | Khi thuộc tính động có ảnh hưởng đổi | Trusted context builder |

**Không nhất thiết mọi hệ thống phải có đúng bảy watermark.** Đây là phân rã để rà soát phụ thuộc và làm rõ nguồn thẩm quyền.

### 9.3. Version phải đến từ nguồn đáng tin

Nếu request gửi `policy_revision=81` còn current là 82, không được tin 81 để sử dụng cache cũ. Nếu một cache local chưa nhận được revoke event nên vẫn nghĩ version=81, việc so “cache entry 81 với local version 81” **không chứng minh quyền còn hiệu lực**.

Một giải pháp bảo thủ là **đọc version từ authority nhất quán ở mỗi request** trước khi dùng cache (chi phí network vẫn tồn tại nhưng tiết kiệm phần PDP evaluate). Giải pháp tối ưu hơn có thể dựa trên event propagation có consistency/TTL/SLA đã được chứng minh; không tự coi eventual consistency là strong consistency.

### 9.4. Atomic rollout policy

PDP/PEP, policy bundle và PIP watermark cần nhất quán. Nếu PEP lấy `revision=82` nhưng PDP khi miss vẫn evaluate bằng rules 81, rồi gắn cache key 82, entry đó là **ghi nhãn sai**.

Cần **version-pinned evaluation** hoặc giao thức snapshot/transaction để bảo đảm decision thực sự được tính dưới revision/attributes được ghi trên entry.

### 9.5. Chống rollback phiên bản

Khi failover hoặc restore từ backup, version mới không được tự giảm mà khiến old PERMIT xuất hiện lại. Có thể dùng monotonic epoch, replay-resistant control plane, signed/versioned policy release và quy trình recovery được phê duyệt.

## 10. Cache keys và invalidation: thiết kế theo dependency graph

```mermaid
flowchart TD
    A["Principal + session generation"] --> K["Decision cache key"]
    B["Action + audience + tenant"] --> K
    C["Resource ID + owner/ACL revision"] --> K
    D["Policy + subject grants + tenant ACL versions"] --> K
    E["Trusted context fingerprint"] --> K
    K --> ENTRY["PERMIT + bounded valid_until"]
    F["Role/grant revoke"] --> D
    G["Resource transfer/classification change"] --> C
    H["Step-up/session revocation"] --> A
    I["Policy publish/rollback"] --> D
    F -. "Invalidate / epoch bump" .-> ENTRY
    G -. "Invalidate / epoch bump" .-> ENTRY
    H -. "Invalidate / epoch bump" .-> ENTRY
    I -. "Invalidate / epoch bump" .-> ENTRY
```

Một cache key tốt **phân biệt các trường hợp**, còn invalidation/version xác định **khi nào** kết quả không còn được dùng. Một trong hai không thay thế hoàn toàn cái kia.

### 10.1. Invalidation chủ động

Khi một event có thẩm quyền xảy ra:

1. Commit role/ACL/grant/policy thay đổi.
2. Tăng revision/epoch của đối tượng liên quan theo transaction hoặc giao thức nhất quán.
3. Phát invalidation event bền vững (có thể qua outbox).
4. Xóa hoặc đánh dấu cache entries phụ thuộc.
5. Đảm bảo một service nhận event trùng/sai thứ tự **không giảm epoch**.
6. Đo độ trễ từ **commit revoke** đến khi request không còn được PERMIT.
7. Có fallback TTL/recheck khi event mất, partition, worker restart.

Nếu chỉ xóa key theo prefix có chi phí cao, có thể dùng namespace với version để **tạo key mới**, nhưng phải quản lý tuổi đời entries cũ, memory/eviction và đảm bảo current version không stale.

### 10.2. Invalidation không thể là một callback sau request

Một hàm `remove_user()` chỉ gửi tín hiệu xóa cache sau khi trả thành công có thể bỏ mất invalidation khi process crash. Nếu policy yêu cầu revoke mạnh, cần đưa thay đổi state và sự kiện invalidation vào một cơ chế **bền vững/nhất quán**.

### 10.3. Không để “refresh in background” mở quyền

Stale-while-revalidate là kỹ thuật phổ biến cho nội dung public, nhưng với **authorization PERMIT**, việc trả stale result rồi mới cập nhật có thể tạo quyền trái phép. Chỉ được dùng khi policy có **cửa sổ stale được chấp thuận** rõ, không áp dụng mặc định cho thao tác nhạy cảm.

## 11. Chọn chính sách cache theo mức rủi ro

Ví dụ **phân loại minh họa**, không phải SLA mặc định:

| Nhóm action | Policy cache cân nhắc | Điều kiện tối thiểu |
|---|---|---|
| Đọc metadata công khai | Có thể ít cần authorization cache | Không biến data public thành private, giữ rate limits |
| `invoice:read_summary` ít nhạy cảm | PERMIT ngắn, theo scope và watermark | TTL/invalidations đáp ứng revoke SLA |
| `invoice:download` có PII | Chặt hơn, đôi khi không cache | Kiểm tra resource/field, capability TTL/revoke |
| Xuất dữ liệu hàng loạt | Thường **không cache PERMIT** | Fresh policy, purpose, volume và object scope |
| `payment:approve` / `transfer` | Không dùng TTL cache rộng | Current policy, SoD, limits, transaction guard |
| `iam:grant_admin` / secrets | Đánh giá mới và kiểm tra ở điểm thực thi | Approval/JIT/revoke/step-up, audit bắt buộc |
| Support `view-as` | Có thể cache rất ngắn nếu SLA cho phép | Ticket/consent/grant version, field projection |
| Support `act-as` | Thường bỏ cache | Approval, actor/subject, resource và audit tại execution |
| Worker xử lý job đã cấp grant | Phụ thuộc ngữ nghĩa revoke tại execution | Workload identity, job assignment/TTL, resource check |

Một policy có thể cho phép cache **thuộc tính không nhạy cảm** lâu hơn cache **kết quả cuối cùng**. Ví dụ role membership có TTL ngắn, nhưng quyền hoàn tiền vẫn được PDP/DB đánh giá live với hạn mức/SoD.

## 12. Failure modes và fail secure

| Sự cố | Hành vi nguy hiểm | Hành vi an toàn |
|---|---|---|
| Cache miss | Giả định ALLOW vì “chưa bị deny” | Hỏi PDP hoặc từ chối khi không xác minh được |
| Cache timeout | Dùng stale ALLOW vô hạn | Bỏ cache, evaluate live nếu khả dụng; không tự tăng quyền |
| PDP timeout | `except: return True` | Từ chối/defer action nếu không có PERMIT hợp lệ theo contract |
| Revocation source down | Tin revision local cũ | Không dùng cache nếu không chứng minh được watermark đúng |
| Invalid cache payload | Parse bool truthy, `None` thành True | Kiểm tra kiểu, schema, scope và expiry; miss/fail secure |
| Redis failover | Revoked key có thể xuất hiện lại | Version/recheck hoặc chặn cache hit tới khi authority khôi phục |
| Clock skew | Entry hết hạn vẫn còn “valid” | Timestamp đã chuẩn hóa, clock monitoring và hạn an toàn |
| Policy rollout lệch revision | Gắn decision 81 vào key 82 | Version-pinned evaluation, không cache entry không nhất quán |
| Wrong tenant key | Tenant A dùng ALLOW của B | Key đủ scope, resource tenant check và DB guard |
| Role revoked sau PERMIT | DB vẫn ghi vì cache còn | Fresh recheck/transaction/version cho action nhạy cảm |
| Cache stampede | 10.000 miss gây sập PDP | Request coalescing, rate limits; không fallback allow |
| Cache full / OOM | Cache evict lộn xộn, service “bỏ authz” | Tối ưu/bypass cache, fail secure và capacity protection |
| Audit outage | Thành công action nhưng mất audit bắt buộc | Durable audit/transaction hoặc dừng theo policy |
| Signed URL còn hạn | Revoked user vẫn tải object | TTL/scope/revoke capability theo yêu cầu |
| Multi-region lag | Region B vẫn tin version cũ | Consistency theo SLA hoặc chặn sensitive action ở region B |

### 12.1. Cache không phải nguồn PERMIT trong lúc thiếu authority

Một nguyên tắc bảo thủ: nếu không lấy được **current revision/identity/resource state** và policy không cho phép stale decision, không sử dụng entry cũ. Nếu cache chỉ là một tối ưu không có thẩm quyền, lỗi cache có thể **fallback sang PDP live**, miễn là PDP dùng nguồn identity/policy đúng.

### 12.2. Trường hợp hợp lệ khi PDP down nhưng có cached PERMIT?

Một policy **đã phê duyệt rõ ràng** có thể cho phép dùng cached PERMIT cho một action đọc ít rủi ro trong **cửa sổ hữu hạn**, khi hệ thống vẫn chứng minh được identity/resource/revocation watermark. Đây là một **quyết định đánh đổi được ghi trong ADR**, không phải “fail secure” mặc định cho mọi loại quyền.

Với action đòi **fresh evaluation**, PDP down → không có quyền mới, dù một entry cũ còn TTL. Không được áp dụng nguyên một fallback cho mọi action.

### 12.3. Audit và observability

Cần phân biệt `CACHE_HIT_VALID`, `CACHE_MISS`, `CACHE_EXPIRED`, `REVOKE_VERSION_MISMATCH`, `POLICY_DENY`, `PDP_UNAVAILABLE`, `CACHE_UNAVAILABLE`. Không ghi raw token/secret/PII vào cache key hoặc log. Có thể dùng resource type/hashed IDs theo policy retention.

## 13. Ví dụ Python: cache PERMIT có điều kiện rõ ràng

Đây là một **mô hình didactic**, không phải thư viện authz production. Để dễ hiểu và tránh stale PERMIT, mỗi lần gọi đều đọc **metadata resource và policy/identity watermark từ nguồn có thẩm quyền** trước khi xét cache. Cách này vẫn có chi phí đọc nguồn, nhưng có thể tiết kiệm phần đánh giá policy phức tạp.

**Bất biến của ví dụ:**

- Principal đã được authentication adapter xác minh từ credential phù hợp.
- Chỉ cache action ít rủi ro `invoice:read_summary`.
- Key gắn user, tenant, session generation, action, resource, owner, ACL revision và policy/grant/tenant versions.
- Chỉ cache một PERMIT có kiểu, với TTL nhỏ hơn session expiration.
- Không cache DENY/UNKNOWN; PDP lỗi không thành PERMIT.
- Cache lỗi → evaluate PDP live; **authority snapshot lỗi → fail secure**.
- Với action write/high risk không dùng cache; business effect còn cần DB/transaction guard.
- Demo dùng clock timezone-aware do caller/test cung cấp; hệ thống thật phải dùng time source tin cậy.

### 13.1. Định nghĩa contract và cache

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from threading import Lock
from typing import Protocol


class AccessDenied(Exception):
    pass


class SecurityDependencyUnavailable(Exception):
    pass


class Decision(Enum):
    PERMIT = "permit"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


@dataclass(frozen=True)
class VerifiedPrincipal:
    user_id: str
    tenant_id: str
    authenticated: bool
    session_generation: int
    session_expires_at: datetime


@dataclass(frozen=True)
class ResourceMetadata:
    resource_id: str
    tenant_id: str
    owner_id: str
    acl_version: int
    classification: str


@dataclass(frozen=True)
class AuthzVersions:
    policy_version: int
    subject_grants_version: int
    tenant_acl_version: int


@dataclass(frozen=True)
class CacheKey:
    user_id: str
    tenant_id: str
    session_generation: int
    action: str
    audience: str
    resource_id: str
    owner_id: str
    resource_classification: str
    resource_acl_version: int
    policy_version: int
    subject_grants_version: int
    tenant_acl_version: int


@dataclass(frozen=True)
class CachedPermit:
    issued_at: datetime
    valid_until: datetime


class ResourceAuthority(Protocol):
    def current_for_tenant(
        self, tenant_id: str, resource_id: str
    ) -> ResourceMetadata | None: ...


class VersionAuthority(Protocol):
    def current_versions(
        self, principal: VerifiedPrincipal, resource: ResourceMetadata
    ) -> AuthzVersions: ...


class PDP(Protocol):
    def evaluate(
        self, principal: VerifiedPrincipal,
        resource: ResourceMetadata,
        action: str,
        versions: AuthzVersions,
    ) -> Decision: ...


class DecisionCache(Protocol):
    def get(self, key: CacheKey) -> CachedPermit | None: ...
    def put(self, key: CacheKey, value: CachedPermit) -> None: ...


class MemoryCache:
    """Chỉ test/demo; không bền qua restart hoặc nhiều Pod."""
    def __init__(self):
        self._data: dict[CacheKey, CachedPermit] = {}
        self._lock = Lock()

    def get(self, key: CacheKey) -> CachedPermit | None:
        with self._lock:
            return self._data.get(key)

    def put(self, key: CacheKey, value: CachedPermit) -> None:
        with self._lock:
            self._data[key] = value


class AuthorizationGate:
    AUDIENCE = "invoice-api"
    CACHEABLE_ACTIONS = frozenset({"invoice:read_summary"})
    CACHE_TTL_SECONDS = 20

    def __init__(
        self, resources: ResourceAuthority,
        versions: VersionAuthority,
        pdp: PDP,
        cache: DecisionCache,
    ):
        self.resources = resources
        self.versions = versions
        self.pdp = pdp
        self.cache = cache

    def authorize(
        self, principal: VerifiedPrincipal, *,
        action: str, resource_id: str, now: datetime,
    ) -> None:
        # Không nhận principal do request JSON tự khai.
        if (
            not principal.authenticated
            or not principal.user_id
            or not principal.tenant_id
            or principal.session_generation < 1
            or not action or not resource_id
            or now.tzinfo is None
            or principal.session_expires_at.tzinfo is None
            or now >= principal.session_expires_at
        ):
            raise AccessDenied()

        try:
            resource = self.resources.current_for_tenant(
                principal.tenant_id, resource_id
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc
        if (
            resource is None
            or resource.tenant_id != principal.tenant_id
            or resource.resource_id != resource_id
        ):
            raise AccessDenied()

        # Không phải mọi action đều được phép dùng cache.
        cacheable = action in self.CACHEABLE_ACTIONS

        # Versions được đọc từ authority nhất quán, không từ client
        # hoặc cache entry hiện có.
        try:
            versions = self.versions.current_versions(
                principal, resource
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc

        if (
            resource.acl_version < 1
            or versions.policy_version < 1
            or versions.subject_grants_version < 1
            or versions.tenant_acl_version < 1
        ):
            raise AccessDenied()

        key = CacheKey(
            user_id=principal.user_id,
            tenant_id=principal.tenant_id,
            session_generation=principal.session_generation,
            action=action,
            audience=self.AUDIENCE,
            resource_id=resource.resource_id,
            owner_id=resource.owner_id,
            resource_classification=resource.classification,
            resource_acl_version=resource.acl_version,
            policy_version=versions.policy_version,
            subject_grants_version=versions.subject_grants_version,
            tenant_acl_version=versions.tenant_acl_version,
        )
        if cacheable:
            try:
                cached = self.cache.get(key)
            except Exception:
                # Cache lỗi chỉ giảm hiệu năng, không tự cấp quyền.
                cached = None
            if (
                isinstance(cached, CachedPermit)
                and cached.issued_at.tzinfo is not None
                and cached.valid_until.tzinfo is not None
                and cached.issued_at <= now < cached.valid_until
                and cached.issued_at < cached.valid_until
                and cached.valid_until <= (
                    cached.issued_at
                    + timedelta(seconds=self.CACHE_TTL_SECONDS)
                )
                and cached.valid_until <= principal.session_expires_at
            ):
                return

        # Đòi PDP đánh giá đúng versions/snapshot được ghi trong key.
        # Production phải bảo đảm version-pinned evaluation.
        try:
            verdict = self.pdp.evaluate(
                principal, resource, action, versions
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc
        if verdict is not Decision.PERMIT:
            raise AccessDenied()

        if cacheable:
            expiry = min(
                now + timedelta(seconds=self.CACHE_TTL_SECONDS),
                principal.session_expires_at,
            )
            try:
                self.cache.put(
                    key, CachedPermit(issued_at=now, valid_until=expiry)
                )
            except Exception:
                # PERMIT vừa được đánh giá live vẫn hợp lệ cho request
                # hiện tại; cache lưu thất bại không thành bypass.
                pass
        # Caller sau đó phải bảo vệ DB/object tại điểm sử dụng.
```

### 13.2. Đọc đúng những gì ví dụ chứng minh

- **Hit chỉ dùng được khi key và validity match.** Thay đổi grants version, owner, classification hoặc resource ACL version tạo key khác; cached entry còn bị giới hạn bằng cả thời điểm phát và TTL tối đa của action.
- **High-risk action không được cache**, nhưng vẫn được kiểm tra bằng PDP.
- **Resource lookup xảy ra trước hit** nên tenant mismatch không bị cache che khuất.
- **Cache error không tạo quyền:** fallback sang PDP, không fallback thành `True`.
- **Version authority error từ chối:** không thể chứng minh quyền còn hiệu lực thì không chấp nhận cached PERMIT.
- **Session expiry chặn trước cache hit:** không có chuyện cache sống lâu hơn session được cung cấp.
- **Cache storage chỉ nhận PERMIT**, không có tuple `(False, True)` dễ nhầm.

**Mô hình cần bổ sung trong production:**

1. `VerifiedPrincipal` phải được tạo ở một **authentication boundary đáng tin**; Python dataclass một mình không ngăn caller tạo giả.
2. `current_for_tenant` và `current_versions` phải dùng dữ liệu đủ mới/nhất quán để đáp ứng revoke SLA. Nếu chúng lại dùng **stale local cache không kiểm soát**, mô hình mất bảo đảm.
3. PDP phải **evaluate đúng versions** được truyền. Nếu policy thay trong lúc evaluate, phải phát hiện conflict/retry hoặc trả decision có revision xác thực, không “đóng dấu” phiên bản sai.
4. `CachedPermit` cần thêm **policy-defined expiry/grant expiry/context expiry** nếu thực tế dùng các thuộc tính đó; ví dụ đơn giản chỉ giới hạn session.
5. Cần ràng buộc **audience/environment/workload**, context động/assurance và legal purpose theo policy. Ví dụ cố định audience, nên không dùng cùng instance cho API khác.
6. In-memory cache không dùng cho assurance phân tán; implement thực phải có ACL, schema, TTL eviction, monitoring và consistency.
7. Cache hit **không bảo đảm atomicity với hành động**; cần DB/version/tenant guard ở điểm tác động.
8. Action `invoice:read_summary` phải được triển khai **đúng projection**; không gọi hàm trả full invoice/sensitive data sau PERMIT summary.
9. Nếu action phụ thuộc **policy online liên tục**, phải bỏ cache hoặc bổ sung online check, dù có current watermark.
10. `session_generation` không phải raw session cookie. Đừng đưa bearer token vào key/log.
11. Lỗi clock, revocation event, regional failover và JWT expiry không được giải quyết hoàn toàn bởi unit test.
12. Code không triển khai audit; hãy bổ sung audit policy với actor, resource, decision source, cache hit và side effects.

## 14. Unit test: PERMIT chính xác, revoke, cross-tenant và fail secure

### 14.1. Fake authority và PDP

```python
from dataclasses import replace


class FakeResources:
    def __init__(self, resource):
        self.resource = resource
        self.calls = 0
        self.fail = False

    def current_for_tenant(self, tenant_id, resource_id):
        self.calls += 1
        if self.fail:
            raise TimeoutError("resource authority unavailable")
        # Cố ý không lọc tenant để test lớp phòng vệ tại gate.
        return self.resource


class FakeVersions:
    def __init__(self):
        self.policy = 1
        self.subject = 1
        self.tenant = 1
        self.fail = False

    def current_versions(self, principal, resource):
        if self.fail:
            raise TimeoutError("versions unavailable")
        return AuthzVersions(self.policy, self.subject, self.tenant)


class FakePDP:
    def __init__(self):
        self.calls = 0
        self.permit = True
        self.fail = False

    def evaluate(self, principal, resource, action, versions):
        self.calls += 1
        if self.fail:
            raise TimeoutError("PDP unavailable")
        if self.permit:
            return Decision.PERMIT
        return Decision.DENY


class BrokenCache:
    def get(self, key):
        raise ConnectionError("cache unavailable")

    def put(self, key, value):
        raise ConnectionError("cache unavailable")


def fixture():
    now = datetime(2026, 12, 3, 9, 0, tzinfo=timezone.utc)
    principal = VerifiedPrincipal(
        user_id="alice",
        tenant_id="tenant-a",
        authenticated=True,
        session_generation=3,
        session_expires_at=now + timedelta(minutes=3),
    )
    resource = ResourceMetadata(
        resource_id="inv-42",
        tenant_id="tenant-a",
        owner_id="alice",
        acl_version=5,
        classification="summary",
    )
    resources = FakeResources(resource)
    versions = FakeVersions()
    pdp = FakePDP()
    cache = MemoryCache()
    gate = AuthorizationGate(resources, versions, pdp, cache)
    return now, principal, resources, versions, pdp, cache, gate


def expect_denied(fn):
    try:
        fn()
        assert False, "Unauthorized request was accepted"
    except (AccessDenied, SecurityDependencyUnavailable):
        pass


def test_matching_scope_can_use_valid_cached_permit():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(seconds=1)
    )
    assert pdp.calls == 1
    assert resources.calls == 2  # Không bỏ resource trust boundary.


def test_other_tenant_does_not_get_cached_permit():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    attacker = replace(principal, tenant_id="tenant-b")
    expect_denied(lambda: gate.authorize(
        attacker, action="invoice:read_summary",
        resource_id="inv-42", now=now
    ))
    assert pdp.calls == 1


def test_revoke_subject_grant_version_invalidates_permit():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    versions.subject += 1  # Authority ghi nhận revoke.
    pdp.permit = False
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(seconds=2)
    ))
    assert pdp.calls == 2


def test_changed_resource_acl_rechecks_policy():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    resources.resource = replace(
        resources.resource, owner_id="bob", acl_version=6
    )
    pdp.permit = False
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(seconds=1)
    ))
    assert pdp.calls == 2


def test_policy_revision_change_invalidates_cached_permit():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    versions.policy += 1
    pdp.permit = False
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(seconds=1)
    ))
    assert pdp.calls == 2


def test_high_risk_action_never_uses_decision_cache():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="payment:approve",
        resource_id="inv-42", now=now
    )
    pdp.fail = True
    expect_denied(lambda: gate.authorize(
        principal, action="payment:approve",
        resource_id="inv-42", now=now + timedelta(seconds=1)
    ))
    assert pdp.calls == 2


def test_session_expiry_blocks_previously_cached_permit():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(minutes=3)
    ))
    assert pdp.calls == 1


def test_expired_cache_entry_requires_fresh_pdp():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    pdp.permit = False
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(seconds=21)
    ))
    assert pdp.calls == 2


def test_cache_down_falls_back_to_live_pdp_not_allow():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    pdp.permit = False
    gate = AuthorizationGate(
        resources, versions, pdp, BrokenCache()
    )
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    ))
    assert pdp.calls == 1


def test_versions_unavailable_rejects_even_if_cached():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    versions.fail = True
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(seconds=1)
    ))
    assert pdp.calls == 1


def test_cache_cannot_be_used_for_other_action():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    pdp.permit = False
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:export",
        resource_id="inv-42", now=now + timedelta(seconds=1)
    ))
    assert pdp.calls == 2


def test_untrusted_cache_value_cannot_create_permit():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    # Điền một key chính xác sau lần PERMIT hợp lệ.
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    key = next(iter(cache._data))  # Chỉ introspection test fake.
    cache._data[key] = "PERMIT"     # Kiểu payload giả.
    pdp.permit = False
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(seconds=1)
    ))
    assert pdp.calls == 2
+def test_resource_authority_must_return_requested_id():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    resources.resource = replace(
        resources.resource, resource_id="inv-other"
    )
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    ))
    assert pdp.calls == 0


def test_changed_classification_cannot_reuse_old_permit():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    resources.resource = replace(
        resources.resource, classification="restricted"
    )
    pdp.permit = False
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(seconds=1)
    ))
    assert pdp.calls == 2


def test_cache_entry_cannot_extend_risk_ttl():
    now, principal, resources, versions, pdp, cache, gate = fixture()
    gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now
    )
    key = next(iter(cache._data))  # Chỉ truy cập nội bộ fake để test.
    cache._data[key] = CachedPermit(
        issued_at=now,
        valid_until=now + timedelta(minutes=2),
    )
    pdp.permit = False
    expect_denied(lambda: gate.authorize(
        principal, action="invoice:read_summary",
        resource_id="inv-42", now=now + timedelta(seconds=1)
    ))
    assert pdp.calls == 2
```

### 14.2. Các test còn thiếu ở mức tích hợp

Các unit test chỉ chứng minh logic nội bộ có thể đúng với fake. Chúng **không** chứng minh:

- Source identity thực sự không tạo `VerifiedPrincipal` từ header do client gửi.
- Resource authority và version authority có nhất quán với **PDP snapshot** không.
- Redis có hạn TTL và ACL đúng, key namespace không bị attacker ghi.
- Vấn đề **replication/failover** làm version hoặc entry cũ xuất hiện lại.
- Sự kiện revoke đến mọi region trong **SLA**.
- DB role/RLS chặn truy cập tài nguyên ngoài tenant khi ứng dụng lỗi.
- Transaction guard không bị TOCTOU giữa cache hit và commit.
- KMS/secret grants, delegation expiry, MFA/assurance và external signed URLs được áp đúng.
- Clock drift, cache expiry, resource version update, network partition và policy bundle rollout được xử lý thực tế.
- Audit bao gồm quyết định cached permit, actor, resource, source và side effect.

Những điểm này cần integration/security test ở môi trường được ủy quyền.

## 15. TOCTOU và cơ chế phòng vệ gần dữ liệu

Một user được cached PERMIT đọc invoice lúc 09:00:00; lúc 09:00:01 invoice đổi tenant hoặc owner; lúc 09:00:02 backend dùng permission cache rồi chạy SQL:

```sql
-- PHẢN VÍ DỤ: không có tenant, state, version, field projection.
SELECT * FROM invoices WHERE id = :invoice_id;
```

Ngay cả khi cache key có `tenant-a`, truy vấn trên không áp phạm vi tenant. Trong hệ thống nhiều tenant, cần **ràng buộc dữ liệu tại điểm truy cập**:

```sql
-- Ví dụ SELECT chỉ những field đã phê duyệt cho summary.
SELECT id, total_minor, status
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND version = :resource_version_checked
LIMIT 1;
```

Truy vấn này chỉ là một guard. Nếu quyền còn phụ thuộc role/ACL, policy vẫn phải được thực thi từ nguồn có thẩm quyền; **tenant filter không đủ để chứng minh mọi quyền**.

### 15.1. Update có điều kiện

Với operation nhạy cảm như duyệt hóa đơn, không cache PERMIT rộng rồi gọi generic `save(entity)`. Thực hiện thêm các guard nguyên tử:

```sql
UPDATE invoices
SET status = 'APPROVED',
    approved_by = :verified_actor_id,
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'SUBMITTED'
  AND version = :expected_version
  AND created_by <> :verified_actor_id
RETURNING id, version;
```

- User/tenant/actor đến từ verified context, không do request tự khai.
- `version`/state giúp giảm race và tránh duyệt invoice đã đổi trạng thái.
- `created_by <> actor` là ví dụ rule separation of duties, **không thay toàn bộ policy**.
- Nếu không update được hàng nào, không tự bỏ điều kiện để “force approve”.
- Audit/outbox và idempotency cần được kết hợp vào transaction thực tế.

### 15.2. PostgreSQL RLS là một lớp bổ sung

RLS và DB role theo tenant có thể ngăn đọc chéo tenant kể cả khi app cache sai. Nhưng owner/superuser/BYPASSRLS có ngoại lệ và còn phải xét raw SQL, security-definer function, connection pool context.

**Không dùng kết luận “có RLS rồi nên authz cache muốn đặt TTL bao lâu cũng được”.** RLS thường không biểu diễn đầy đủ action, approval, field-level redaction hoặc revocation từ PDP.

### 15.3. Tính nhất quán của cache với DB transaction

Nếu resource state chuyển từ `SUBMITTED` sang `APPROVED` trong cùng transaction, việc ghi event invalidation **sau** commit mà không có cơ chế đảm bảo có thể bị mất. Cân nhắc transactional outbox, per-resource revision và test lặp sau crash.

## 16. Cache stampede, cache poisoning và denial of service

Một hệ thống thường cache để giảm tải PDP. Nhưng cache cũng tạo bề mặt tấn công:

### 16.1. Cache stampede

Khi 10.000 request cùng miss hoặc cùng hết TTL, tất cả gọi PDP, gây spike CPU/DB. Biện pháp:

- Request coalescing/singleflight **theo key chính xác**.
- Rate limit theo actor/tenant và tổng capacity.
- TTL jitter có giới hạn trong **validity window**, không làm entry sống lâu hơn policy cho phép.
- Giám sát PDP p95/p99 và miss storm.
- Bounded queues, deadlines và circuit breaker.

**Không được xử lý PDP overload bằng `allow-on-error`.**

### 16.2. Cache poisoning

Nếu một service ít quyền có thể ghi `PERMIT` vào Redis namespace của Authorization Gate, attacker có thể đưa entry giả. Cần:

- Tách cache credential/ACL cho workload write và read.
- Schema/value validation, key scope, TTL và limit.
- Không cho client tự ghi cache key hoặc attribute `authorized=true`.
- Bảo vệ transport, identity, encryption at rest khi cần và audit quyền admin của cache.
- Với trust domain tách biệt, có thể thêm integrity proof hoặc chuyển cache vào PDP có thẩm quyền.

Không tự cho rằng Redis nằm trong private subnet là đủ.

### 16.3. High-cardinality key abuse

Attacker tạo vô số resource IDs giả, tenant IDs hoặc context variations khiến cache đầy, evict entries hữu ích và tăng PDP load. Rate limit, input length, cache admission policy, quota/namespace, TTL và negative lookup handling phải được review.

### 16.4. Permission probing qua cache timing

Một cache hit có thể nhanh hơn miss, gây **timing side channel** suy đoán resource tồn tại hoặc user có quyền. Tùy threat model, cần tránh trả khác biệt rõ, hạn chế cache key shared giữa tenants, chuẩn hóa thông điệp lỗi và monitoring abuse.

## 17. Phân phối revoke qua nhiều region

```mermaid
sequenceDiagram
    participant ADM as Tenant admin
    participant AUTH as Grant/policy authority
    participant OUT as Durable outbox
    participant A as Region A PEP/cache
    participant B as Region B PEP/cache
    participant PDP as PDP
    ADM->>AUTH: Revoke role Alice
    AUTH->>AUTH: Commit grant version 12 -> 13
    AUTH->>OUT: Record invalidation event
    OUT-->>A: Version 13 (có thể trễ)
    OUT-->>B: Version 13 (có thể trễ)
    A->>A: Invalidate / select key version 13
    B->>B: Invalidate / select key version 13
    B->>AUTH: Confirm current version if required
    AUTH-->>B: 13
    B->>PDP: Re-evaluate, cannot reuse version 12 PERMIT
```

**Điểm quan trọng:** event có thể đến trễ/mất. Muốn đảm bảo revoke nghiêm, request sau revoke phải dựa vào **nguồn version đủ nhất quán** hoặc cơ chế đã chứng minh độ trễ không vượt SLA. Một bản version local 12 không trở thành “current” chỉ vì Pod chưa được báo 13.

### 17.1. Strong consistency hay eventual consistency?

| Phương án | Phù hợp | Rủi ro còn lại |
|---|---|---|
| Read current version từ authority mỗi request | Revoke chặt, action quan trọng | Thêm network/availability dependency |
| Event invalidation + TTL rất ngắn | Read ít rủi ro khi SLA cho phép | Event lag/partition, stale trong cửa sổ |
| Cache local lâu, không version | Dữ liệu công khai/trường hợp không phải authz | Không phù hợp với sensitive PERMIT |
| Single writer/region authority | Giảm conflict, thích hợp một số nghiệp vụ | Latency/failover, availability |
| Distributed strongly consistent ledger | Policy/role state cần tính nhất quán cao | Complexity/cost và failure partition |
| Online PEP/PDP tại commit | Quyết định nhạy cảm | Cần transaction/policy semantics rõ |

### 17.2. Revocation propagation cần đo bằng test

Một số liệu cần theo dõi:

```text
revoke_commit_time
first_denied_request_time_per_region
max_observed_revoke_lag = max(first_denied - revoke_commit)
```

**Đo trên nhiều actor/action/resource**, cả session cache, policy revision và data cache. Không tự tuyên bố SLA đạt dựa vào thời gian publish event mà không đo thời điểm **PERMIT thực sự ngừng được chấp nhận**.

### 17.3. Khi một region offline

Nếu region B mất kết nối với grant authority và hết hạn validity của cache:

- Với action nhạy cảm → từ chối/defer theo fail-secure policy.
- Với action đọc thấp rủi ro → chỉ dùng cache theo cửa sổ đã phê duyệt và có current-version evidence tương ứng.
- Không tự tăng TTL vì downtime.
- Khi region kết nối lại, bắt kịp epoch/version trước khi dùng cache lại.
- Kiểm tra rollback và split-brain trong runbook.

## 18. Cache authorization trong GraphQL, list API và batch jobs

### 18.1. GraphQL field-level authorization

Một GraphQL request có thể trả nhiều object và field trong cùng một lần gọi. Nếu cache PERMIT ở mức “user được gọi `query invoices`” rồi resolver trả `bank_account` hoặc `internal_notes`, field-level policy đã bị bỏ qua.

Thiết kế:

- Action/query scope tường minh.
- Mỗi object/field nhạy cảm được kiểm soát với context phù hợp.
- Request-level memoization dùng key đúng user/action/resource/field.
- Batching PDP được phép, nhưng kết quả phải được **gắn lại đúng từng object**.
- Không cache response của tenant A để dùng cho B chỉ vì query string giống nhau.

### 18.2. List/export

Quyền `invoice:list` có thể cho phép đọc **một tập object được lọc**. Cache PERMIT cho list không có nghĩa mỗi invoice trong tập đều được export. Query phải áp tenant/RLS/owner/visibility trước khi trả; export có action, field scope và giới hạn riêng.

### 18.3. Worker bất đồng bộ

Một job được enqueue lúc quyền còn PERMIT; worker chạy sau khi quyền đổi. Cần quyết định **re-authorize at execution** hoặc cấp grant job có expiry và revoke semantics rõ.

Queue message như:

```json
{"job_id":"job-17","tenant_id":"tenant-a","approved":true}
```

không tự trở thành quyền. Worker phải tra job record/assignment, xác thực workload và kiểm tra resource/policy theo hành động. Không lưu raw user token/refresh token trong queue để worker dùng cached decision không giới hạn.

### 18.4. BFF và gateway

Gateway có thể thực hiện coarse-grained authorization, nhưng backend cần object-level authorization. Một quyết định của gateway không tự chuyển thành permission cho worker/CLI/admin path. Nếu chuyển context, phải có source authentication/integrity; không tin header `X-Authorized: true` do client giả.

## 19. Bảo mật cache backend và vận hành

### 19.1. Redis/Key-value store

- Dùng service identity riêng và ACL cho authz cache.
- Giới hạn các namespace/key commands, không chia sẻ Redis admin credential với workload thường.
- Dùng TLS/identity, network policy và rotation phù hợp môi trường.
- Không lưu raw bearer token/session ID làm key/value.
- Cache entries có TTL tuyệt đối và hạn dùng ở application để bảo vệ khi Redis TTL cấu hình sai.
- Test eviction, restart, failover, replication delay và multi-region.
- Không dùng `FLUSHALL` như một cơ chế thu hồi quyền hằng ngày.
- Nếu TTL của Redis và validity trong payload khác nhau, **application phải tin hạn chặt hơn**.

### 19.2. Redis không quyết định tính đúng của authority

Một Redis `GET` trả được entry không chứng minh policy/grants còn hiệu lực. Nếu quyền dùng cache phụ thuộc version, version phải được lấy từ nguồn có thẩm quyền. Nếu Redis bị chiếm, cache integrity phải được bảo vệ bằng phân quyền và thiết kế.

### 19.3. Audit cached PERMIT

Một lần dùng cache hit cho PERMIT vẫn là **một lần truy cập tài nguyên**. Có thể không cần audit mọi request public, nhưng với dữ liệu nhạy cảm cần log đủ:

- Actor/session reference không phải raw token.
- Action, tenant, object/reference, policy revision.
- Quyết định lấy từ PDP hay cached, age của entry và cơ sở validity.
- Side effect và kết quả.
- Trạng thái revocation/invalidation khi liên quan.

Audit phải có quyền và retention tách khỏi actor đang thao tác, tránh dữ liệu nhạy cảm tràn vào log.

### 19.4. Metrics có thể đo

| Metric | Ý nghĩa |
|---|---|
| `authz_cache_hit_ratio` theo action/risk | Lợi ích hiệu năng, phát hiện spike |
| `authz_decision_age_seconds` | PERMIT được dùng lại lâu tới đâu |
| `authz_cache_stale_reject_total` | Entry sai version/expiry bị từ chối |
| `authz_revocation_lag_seconds` | Độ trễ từ revoke commit đến DENY thật |
| `authz_pdp_unavailable_total` | Mức phụ thuộc PDP |
| `authz_cache_unavailable_total` | Lỗi cache backend |
| `authz_cross_tenant_denied_total` | Truy cập ngoài tenant bị ngăn (không log PII) |
| `authz_policy_version_mismatch_total` | Rolling policy không nhất quán |
| `authz_direct_path_test_failures` | Các đường worker/CLI/backend bypass |
| `authz_sensitive_action_cache_hit_total` | Kỳ vọng 0 nếu policy cấm cache action nhạy cảm |

Chỉ số bị phân mảnh theo tenant/user có thể gây **high cardinality** và lộ thông tin; dùng label đã hạn chế, aggregation và sample phù hợp.

## 20. Ma trận kiểm thử AC01–AC34

| ID | Kịch bản | Kết quả kỳ vọng |
|---|---|---|
| AC01 | PERMIT lần đầu cho `invoice:read_summary` | PDP đánh giá đúng actor/action/resource, cache có hạn |
| AC02 | Lặp lại request cùng exact scope, entry còn hiệu lực | Hit chỉ khi watermark và context còn khớp |
| AC03 | User B cố dùng cached PERMIT của User A | Không chia sẻ kết quả giữa chủ thể |
| AC04 | User A dùng PERMIT tenant A để đọc tenant B | DENY, không lộ dữ liệu cross-tenant |
| AC05 | Có quyền read nhưng request export | Cache read không mở quyền export |
| AC06 | Có quyền summary nhưng request full PII | Field-level/object policy từ chối |
| AC07 | Object chuyển owner | ACL/resource revision thay, re-evaluate |
| AC08 | Object chuyển tenant | Không dùng cache cũ; DB/PEP chặn |
| AC09 | Role của user bị thu hồi | Subject grants revision tăng, PERMIT cũ không dùng |
| AC10 | Grant vừa được cấp nhưng cached DENY còn | TTL/invalidation không giữ stale deny ngoài policy |
| AC11 | Policy rule thay version | Cache cũ bị miss, PDP đánh giá đúng version |
| AC12 | Tenant ACL thay version | Cache cũ bị invalid |
| AC13 | Session hết hạn | Không trả PERMIT từ cache |
| AC14 | Session reset/generation thay | Không reuse entry của session cũ |
| AC15 | User step-up MFA hết hạn | Không dùng PERMIT cần assurance cũ |
| AC16 | Support delegation grant bị revoke | Cached PERMIT không vượt revoke SLA |
| AC17 | Event invalidation bị mất | TTL/version authority vẫn ngăn stale lâu quá SLA |
| AC18 | Invalidation đến sai thứ tự | Revision không giảm |
| AC19 | PDP timeout trên action nhạy cảm | DENY/defer, không fallback allow |
| AC20 | Cache store không khả dụng | Live PDP fallback hoặc fail secure theo contract |
| AC21 | Version authority không khả dụng | Không tự tin local stale PERMIT |
| AC22 | Cache entry payload `PERMIT` giả/sai schema | Không dùng entry để cấp quyền |
| AC23 | Redis failover phục hồi entry cũ | Version/expiry check chặn reuse trái phép |
| AC24 | Hai request cùng miss / stampede | PDP không quá tải đến mức bypass authz |
| AC25 | Cache key collision hoặc thiếu action | Không có cross-action reuse |
| AC26 | GraphQL query nhiều object/field | Không áp PERMIT của object A cho B |
| AC27 | API list trả dữ liệu theo tenant/owner | Query và field projection đúng scope |
| AC28 | Worker dùng queue message `approved=true` | Recheck job/policy tại execution |
| AC29 | API trả 403 nhưng queue/DB đã bị thay đổi | FAIL; side effect phải bị phát hiện |
| AC30 | Resource đổi giữa cache hit và DB write | Transaction/version guard chặn trái quyền |
| AC31 | Token có audience API khác | Không dùng cached authz của audience sai |
| AC32 | Revoke ở region A, region B còn cache cũ | Đo/đảm bảo revocation SLA |
| AC33 | Rollback policy version và cache snapshot | Không hồi sinh PERMIT đã thu hồi |
| AC34 | Audit/monitoring báo cache hit nhưng mất actor/subject | FAIL; phải đủ trace theo policy |

### 20.1. Test âm phải kiểm tra hậu quả

Một HTTP `403` có thể vẫn là **FAIL** nếu:

- DB đã cập nhật invoice từ tenant khác.
- Queue đã nhận job export dù PDP trả DENY.
- Signed download URL đã được phát và có thể dùng.
- Storage trả bản cached full invoice cho người chỉ có quyền summary.
- Audit chỉ ghi `CACHE_HIT` nhưng không còn real actor/resource.
- Region khác vẫn chấp nhận cached PERMIT vượt SLA.

Cần so sánh trạng thái trước/sau và test bằng **runtime identity thật** tương đương production, không chỉ mock function `is_allowed()`.

### 20.2. Mẫu bằng chứng

```text
TEST_ID: AC09
ENVIRONMENT: staging cô lập, dữ liệu tổng hợp
ACTOR: alice / tenant-a / session generation 3
ACTION: invoice:read_summary
RESOURCE: inv-42
BEFORE: PDP PERMIT; authz cache entry policy=81, grants=12
FAULT: admin revoke quyền của alice; grants version=13
EXPECTED: request tiếp theo không dùng entry grants=12
OBSERVED: <điền sau test>
REVOKE_LAG: <đo từ revoke commit tới lần DENY>
SIDE_EFFECT: <DB, response cache, signed URL, audit>
RESULT: <PASS/FAIL>
OWNER: <người thực hiện>
```

Không ghi PASS khi chưa chạy. Không thực thi fault injection hoặc revoke người dùng thật bên ngoài phạm vi thử nghiệm được phép.

## 21. Tình huống thực hành: SaaS xuất hóa đơn nhiều tenant

Một công ty có Customer Portal, Billing API, Policy Service, Redis và worker xuất báo cáo. Thiết kế cũ:

1. Một decorator `@cache(ttl=1800)` áp lên `is_allowed(user_id, role)`.
2. Cache key **không có tenant, action hoặc resource ID**.
3. Billing API cache PERMIT của `invoice:read` rồi dùng cho `invoice:export`.
4. Khi tenant admin revoke role, hệ thống gửi một **best-effort pub/sub event** để xóa entry.
5. Nếu Redis không nghe thấy event, cached PERMIT còn 30 phút.
6. Khi Policy Service timeout, helper trả `True` để “tránh gián đoạn”.
7. Redis role dùng chung giữa Customer, Support và Billing có quyền đọc/ghi mọi key.
8. Support view-as dùng cùng cache key với customer thật.
9. Resource được chuyển owner nhưng ACL version không nằm trong cache key.
10. Worker job chạy sau một giờ và tin `approved=true` trong queue.
11. CDN cache response của `/invoices/42` không phân biệt session.
12. Một region phục hồi snapshot Redis cũ sau failover.
13. Audit chỉ ghi kết quả ở endpoint, không phân biệt cached PERMIT và PDP.
14. Team QA chỉ test response status, không test DB hoặc signed URL.

### 21.1. Phân tích rủi ro

| Thiết kế cũ | Rủi ro | Biện pháp |
|---|---|---|
| Key `(user_id, role)` | Cross-tenant/action/resource permission reuse | Composite key theo subject/tenant/action/resource/context |
| TTL 30 phút | Revoked user tiếp tục PERMIT | Risk-based TTL + version/invalidation |
| Pub/sub best effort | Event mất, cache không stale-aware | Version authority, outbox, đo lag |
| PDP timeout → True | Outage biến thành mở quyền | Fail secure; live fallback chỉ khi nguồn đủ tin |
| Một Redis credential mọi service | Poison/tamper cached PERMIT | IAM/ACL và namespace riêng |
| View-as dùng user cache | Support lạm dụng quyền subject | Actor+subject+grant+mode/audience riêng |
| Owner đổi nhưng key không đổi | BOLA/IDOR | Resource ACL/owner revision và DB guard |
| Worker tin `approved=true` | Bypass policy ở execution | Job record, workload identity và reauth |
| CDN cache full invoice | Dữ liệu bị lộ dù authz đã sửa | Response cache partition và recheck |
| Redis snapshot cũ | Hồi sinh PERMIT | Epoch/version chống rollback và validation |
| Không audit hit age | Không đo revoke hoặc điều tra | Decision source/age/policy version metrics |
| Chỉ test HTTP | Side effect đã xảy ra không bị phát hiện | Test DB/queue/storage/external paths |

### 21.2. Kiến trúc cải tiến

```mermaid
flowchart LR
    U["User/session được xác minh"] --> API["Billing PEP"]
    API --> META["Resource metadata + tenant check"]
    API --> VER["Current grants/ACL/policy watermarks"]
    API --> C[("Scoped cache, short-lived PERMIT")]
    C -- "Key/TTL/version match" --> API
    API -- "Miss/invalid" --> PDP["Policy PDP"]
    PDP --> PIP["Authoritative policy attributes"]
    API -->|"Low risk read"| D[("Scoped DB SELECT + projection")]
    API -->|"High risk fresh PERMIT"| T[("Transactional update + SoD")]
    REVOKE["Role/ACL commit"] --> OUT[("Durable invalidation outbox")]
    OUT --> VER
    OUT -. "Evict / version bump" .-> C
    API --> A[("Audit, cache hit age, revoke lag")]
```

### 21.3. Kế hoạch migration theo rủi ro

1. **Inventory** mọi nơi dùng cached authz, kể cả GraphQL, worker, CLI, admin và data cache.
2. **Phân loại action**: public/low-risk read, PII, export, payment, IAM và support delegation.
3. **Đổi interface** từ `is_allowed(user_id, role)` thành subject/action/resource/context với authority có thẩm quyền.
4. **Tách các nguồn version**: policy, subject grant, tenant ACL, resource owner/ACL, session/assurance.
5. **Vô hiệu hóa cache cho action nhạy cảm** trước khi đưa cơ chế mới vào.
6. **Tạo composite keys** và giới hạn TTL theo policy, expiry, revocation SLA; không đưa raw tokens vào key.
7. **Thêm invalidation bền vững** và kiểm chứng consistency; rollback không giảm epoch.
8. **Harden backend cache** bằng IAM/ACL, TTL, schema validation, audit và quota.
9. **Bổ sung transaction guard/DB role/RLS** để giảm blast radius khi app lỗi.
10. **Kiểm thử AC01–AC34** cùng fault injection PDP/cache, race, multi-region, worker và signed URLs.
11. **Canary/observe** cache hit ratio, decision age, stale-hit rejects, revoke lag và side effects.
12. **Rollout/rollback có kiểm soát**: không dùng `AUTHZ_CACHE_BYPASS=ALLOW`; rollback chỉ về policy version hợp lệ và không hồi sinh grant cũ.

### 21.4. Bài tập thiết kế

**Bài tập 1 — Thiết kế key.** Alice có quyền `invoice:read_summary` trong tenant A nhưng không được `invoice:export`. Liệt kê key fields và dự đoán chuyện gì xảy ra nếu thiếu `action` hoặc `tenant`.

**Bài tập 2 — TTL và SLA.** Policy yêu cầu quyền bị revoke trong 15 giây. Local cache PERMIT TTL 60 giây và pub/sub invalidation không đảm bảo. Đề xuất sửa kiến trúc và phép đo chứng minh đáp ứng SLA.

**Bài tập 3 — Concurrent mutation.** Owner của invoice đổi sau cache hit nhưng trước DB SELECT. Viết điều kiện SQL và cách lấy resource revision chính xác.

**Bài tập 4 — Redis outage.** Cache down, PDP vẫn hoạt động, version authority còn truy cập được. Luồng nào có thể fallback live? Luồng nào phải từ chối khi authority cũng down?

**Bài tập 5 — Batch/GraphQL.** API trả 50 invoice và 6 field, một số field chỉ admin được thấy. Mô tả cách batch PDP mà không sử dụng PERMIT của object A cho B hoặc PERMIT field summary cho PII.

**Bài tập 6 — Revoke đa vùng.** Vùng B offline 25 giây trong khi revoke SLA là 10 giây. Quyền nhạy cảm phải xử lý ra sao nếu không thể xác nhận current version?

### 21.5. Câu hỏi tự kiểm tra

**1. Cache PERMIT 30 phút có an toàn nếu Redis dùng TLS?** Không. TLS bảo vệ kết nối, không giải quyết stale decision hoặc quyền bị revoke.

**2. Có `policy_revision` trong key là đủ chưa?** Không. Role/group/ACL/resource/session có thể đổi trong khi policy rule không đổi.

**3. Một cache miss có nghĩa quyền chưa bị từ chối nên có thể allow?** Không. Miss → đánh giá lại hoặc từ chối nếu không chứng minh được PERMIT.

**4. DENY có thể cache không?** Có thể với TTL/invalidation rõ; stale DENY có thể giữ người dùng bị khóa sau khi được cấp quyền.

**5. Event invalidation bị mất thì sao?** Cần TTL/version authority/reconciliation và revocation SLA đo được; không coi pub/sub là bảo đảm tuyệt đối.

**6. Cần kiểm tra quyền ở mọi request dù đã cache?** PEP phải đánh giá **hiệu lực của cached decision** ở mọi request; không nhất thiết gọi PDP live cho mọi request nếu policy cho phép và có bằng chứng.

**7. Cache hit với action `invoice:read_summary` có được dùng để xuất PDF full invoice?** Không. Action, field projection và resource scope khác nhau.

**8. Khi PDP down, có thể dùng cached PERMIT?** Chỉ nếu policy cho phép **cho đúng action, trong hạn, với dữ kiện current/version đã chứng minh**; không là fallback mặc định.

**9. Redis `SET NX` có chứng minh revoke state nhất quán multi-region không?** Không. Một lệnh nguyên tử trên một primary không bảo đảm mọi replica/region có cùng state sau failover.

**10. DB RLS có làm cached PERMIT tự đúng không?** Không. RLS có thể phòng vệ theo tenant, nhưng quyền action/approval và field-level vẫn cần kiểm tra.

## 22. Architecture Decision Record (ADR)

> **ADR-SEC-AUTHZ-010 — Cache authorization decision có điều kiện và có thể thu hồi**
>
> **Bối cảnh:** Nền tảng nhiều tenant cần giảm latency PDP cho các lượt đọc invoice, nhưng user role/ACL/resource owner thay đổi thường xuyên; một số endpoint có export, support view-as và worker bất đồng bộ.
>
> **Mục tiêu:** Giảm số lần evaluate PDP cho hành động được phép cache mà không tạo stale PERMIT vượt revocation SLA hoặc cross-tenant/action/resource bypass. Mọi side effect nhạy cảm vẫn có authorization ở điểm thực thi.
>
> **Phương án:** (A) Cache theo `(user, role)` 30 phút, invalidation best-effort; (B) Composite key + short TTL; (C) Composite key, version authority, invalidation bền vững và transactional guards, policy cacheability theo risk.
>
> **Quyết định:** Chọn C. Chỉ cache PERMIT cho allowlist hành động low-risk. Decision key gồm subject, session generation, tenant, action, audience, resource owner/ACL revision, policy/grant/tenant versions và context phù hợp. DENY/UNKNOWN không biến thành PERMIT; action nhạy cảm đánh giá mới.
>
> **Trust boundary:** Authentication tạo principal đã xác minh; Resource/Version Authority cấp metadata current; PDP evaluate theo phiên bản được ghi; PEP xác minh key/expiry và cưỡng chế; DB/RLS/transaction phòng vệ chiều sâu.
>
> **TTL/revoke:** Validity không vượt session/grant/policy/context expiry và TTL theo risk. Invalidation qua kênh có kiểm soát, version/epoch giúp không tin entry cũ, đo thực tế revoke lag theo region. Không tuyên bố instant revoke khi chỉ có pub/sub.
>
> **Failure:** Cache down → PDP live nếu authority khả dụng; authority/PDP down → fail secure theo mức rủi ro, không `allow-on-timeout`. Không phục hồi stale PERMIT sau failover/rollback, không hạ policy vì để duy trì availability.
>
> **Đánh đổi:** Tăng read/version overhead, memory/cardinality, policy rollout/invalidation complexity và test concurrency/multi-region; đổi lại giới hạn phạm vi sai quyền và cải thiện khả năng audit.
>
> **Bằng chứng:** AC01–AC34, real IAM/DB role/RLS checks, race/resource change, PDP outage, cache poisoning, Redis failover, revoke lag và signed URL/data cache tests.
>
> **Rủi ro còn lại:** Authority snapshot không nhất quán, event lag, token/session revoke ngoài cache, PEP bypass từ worker/CLI, DB owner role, stale response cache, cache timing side channel và policy deployment drift. Có owner, revocation SLA, runbook và lịch review.

## 23. Checklist review trước triển khai

- [ ] Đã phân biệt decision cache với attribute, policy, session, resource và response/data cache.
- [ ] Mọi entrypoint đi qua PEP: HTTP, GraphQL, worker, CLI, admin/maintenance, jobs.
- [ ] PDP/PIP/authority và cache có ranh giới tin cậy, vai trò và quyền runtime rõ.
- [ ] Chỉ có **PERMIT được chứng minh còn hiệu lực** mới mở quyền; DENY/UNKNOWN/INDETERMINATE không thành ALLOW.
- [ ] Có allowlist action được cache, phân loại theo risk và cơ chế bảo vệ action nhạy cảm.
- [ ] Key phân biệt subject, tenant, action, audience, resource và context ảnh hưởng decision.
- [ ] Session/credential generation, assurance, grants, ACL/resource revisions và policy version được xem xét.
- [ ] Cache key/context lấy từ nguồn đáng tin, không từ header/JSON do client tự khai.
- [ ] Không chứa raw bearer, session cookie, private key, token hay PII không cần thiết trong key/value/log.
- [ ] TTL và expiry không vượt những hạn đã xác minh của session/grant/policy/context.
- [ ] Revocation SLA đã định, được đo ở **thời điểm request thực bị DENY**, không chỉ lúc publish invalidation.
- [ ] Có kế hoạch với sự kiện revoke đến trễ/mất/trùng/sai thứ tự và multi-region network partition.
- [ ] Current versions đến từ nguồn đủ nhất quán; không tự tin local stale epoch.
- [ ] PDP evaluate gắn với cùng policy/attribute snapshot được ghi trong key/entry.
- [ ] Revoke/role/ACL change có durable event hoặc cơ chế authority/recheck đáp ứng SLA.
- [ ] Negative caching nếu có không gây stale DENY ngoài policy và không che lỗi nguồn.
- [ ] Không dùng stale-while-revalidate cho sensitive PERMIT nếu chưa có approval rõ.
- [ ] Cache down có fallback live PDP được bảo vệ hoặc fail secure, không `return True`.
- [ ] Version authority/PDP unavailable không biến thành quyền mới hoặc TTL vô hạn.
- [ ] Response cache, CDN, signed URL và object storage không bypass revocation.
- [ ] DB role/RLS và query tenant/object/version guard được kiểm chứng, không dùng owner role rộng.
- [ ] TOCTOU/side effects được xử lý bằng transaction, conditional update, idempotency/outbox khi cần.
- [ ] Redis/cache backend có IAM/ACL, network protection, schema validation, TTL, quota và audit.
- [ ] Chống key collision, cache poisoning, high-cardinality abuse, stampede và timing leak khi liên quan.
- [ ] Audit/metrics ghi decision source, policy version, age, actor, resource và outcome theo data protection policy.
- [ ] Chạy test AC01–AC34 gồm chéo tenant, khác action/resource, revoke, expire, failover, wrong audience và direct backend.
- [ ] Test negative kiểm tra cả **DB, queue, storage, IAM, token issuance, response cache và audit**, không chỉ status code.
- [ ] Kiểm tra identity thực, policy rollout, cache state và side effects trong staging được ủy quyền.
- [ ] Có ADR, owner, revocation SLA, runbook cache outage, policy rollback và recovery chống hồi sinh grant cũ.

**Ghi nhớ:** Cache authorization decision là một **bản sao có thời hạn của quyết định thuộc về policy authority**, không phải nguồn quyền mới. Một cached PERMIT chỉ an toàn khi **đúng actor, đúng tenant, đúng action, đúng resource, đúng context, đúng policy/ACL version và vẫn trong hạn được chấp thuận**. Hãy dùng cache có chọn lọc, kiểm tra hiệu lực tại mỗi access, phối hợp revocation/invalidation với DB/transaction và mặc định không thực hiện thao tác nhạy cảm khi thiếu bằng chứng quyền. Tối ưu độ trễ chỉ có giá trị khi không biến một quyền đã thu hồi thành đường bypass của hệ thống.
