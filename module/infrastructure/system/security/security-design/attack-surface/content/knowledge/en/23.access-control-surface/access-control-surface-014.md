# Authorization cache

## Mục tiêu bài học

Sau bài này, bạn có thể giải thích vai trò của cache trong quá trình ra quyết định authorization; phân biệt cache kết quả phân quyền với cache dữ liệu, session và token; thiết kế cache key bao phủ đầy đủ subject, resource, action, tenant và ngữ cảnh policy; xác định TTL, invalidation và yêu cầu nhất quán khi quyền thay đổi; đồng thời bảo vệ cache khỏi poisoning, truy cập chéo tenant, replay quyết định cũ và lỗi fail-open. Bạn cũng sẽ biết cách đo lường hit ratio, độ trễ và stale-decision window, xử lý sự cố và kiểm thử authorization cache trong phạm vi được phê duyệt.

## 1. Authorization cache là gì?

**Authorization cache** lưu tạm kết quả hoặc dữ liệu cần thiết cho quyết định phân quyền để giảm số lần gọi policy engine, identity service hoặc database. Khi một request yêu cầu thực hiện hành động trên tài nguyên, hệ thống có thể tra cache trước; nếu có kết quả còn hợp lệ, policy enforcement point (PEP) sử dụng kết quả đó thay vì tính toán lại toàn bộ policy.

Ví dụ:

- API kiểm tra user có quyền `invoice:read` trên invoice cụ thể.
- Service kiểm tra workload `report-worker` có thể gọi operation `report:generate`.
- SaaS backend xác minh một principal có membership trong tenant và được phép truy cập project.
- Gateway tra cứu policy đã tính cho route, method, scope và client.
- Hệ thống kiểm tra user có thể xem một record theo quan hệ owner/team.

Cache có thể lưu:

- Quyết định allow/deny cho một bộ subject-resource-action-context.
- Permission hoặc role đã được tính từ nhiều nguồn.
- Membership/relationship data phục vụ policy evaluation.
- Policy bundle hoặc policy version đã biên dịch.
- Metadata ngắn hạn về trạng thái tài khoản hoặc credential.

Các loại dữ liệu trên có vòng đời khác nhau. Cache policy bundle không giống cache kết quả allow/deny; cache membership không đồng nghĩa cache user profile; cache introspection token không tự động là authorization cache. Phải xác định rõ dữ liệu nào được cache, ai tạo, ai tiêu thụ và điều kiện nào làm nó hết hiệu lực.

Authorization cache là một phần của access-control surface. Nếu cache key thiếu tenant, action hoặc resource; nếu quyết định allow cũ vẫn được dùng sau khi quyền bị thu hồi; hoặc nếu một caller có thể ghi cache entry, hệ thống có thể cấp quyền vượt quá policy hiện tại.

## 2. Vị trí của cache trong kiến trúc authorization

Một kiến trúc thường có Policy Enforcement Point (PEP), Policy Decision Point (PDP), policy store và cache:

```mermaid
flowchart TD
    R[Incoming request] --> PEP[Policy Enforcement Point]
    PEP --> K{Authorization cache lookup}
    K -->|Valid hit| D[Cached decision]
    K -->|Miss or expired| PDP[Policy Decision Point]
    PDP --> S[Policy, identity and relationship data]
    S --> E[Evaluate subject/resource/action/context]
    E --> W[Store decision with bounded TTL]
    W --> D
    D --> PEP
    PEP -->|Allow| H[Protected handler]
    PEP -->|Deny or indeterminate| X[Reject request]
    C[Policy or membership change] --> I[Invalidation/event channel]
    I --> K
```

PEP là nơi bắt buộc thực thi quyết định trước khi truy cập dữ liệu hoặc tạo side effect. PDP đánh giá policy. Cache có thể nằm trong PEP, sidecar, gateway, service hoặc một cache phân tán dùng chung.

Một số nguyên tắc:

- Cache chỉ là tối ưu hóa; policy và nguồn dữ liệu chuẩn vẫn là nguồn sự thật.
- Cache hit không được bỏ qua kiểm tra các điều kiện chưa được đưa vào cache key hoặc chưa hết hạn.
- Chỉ PEP có trách nhiệm mới được quyết định cách xử lý allow, deny và indeterminate.
- Mọi thay đổi quyền quan trọng cần có chiến lược invalidation hoặc giới hạn stale window.
- Nếu không thể chứng minh cache entry còn phù hợp, xử lý như cache miss hoặc từ chối theo policy.

## 3. Khi nào nên cache quyết định authorization?

Cache hữu ích khi policy evaluation có chi phí đáng kể, ví dụ truy vấn membership, gọi policy service từ xa hoặc tính quan hệ phức tạp. Tuy nhiên, không phải quyết định nào cũng phù hợp để cache.

Nên cân nhắc cache khi:

- Một quyết định giống nhau được yêu cầu thường xuyên.
- Policy evaluation có latency hoặc chi phí cao.
- Dữ liệu quyền có vòng đời và cơ chế invalidation rõ ràng.
- Có thể xác định đầy đủ các thuộc tính ảnh hưởng đến kết quả.
- Stale window được chấp nhận theo mức rủi ro của hành động.

Hạn chế hoặc tránh cache dài hạn khi:

- Quyền phụ thuộc vào trạng thái thay đổi tức thời như tài khoản bị khóa hoặc phiên bị revoke.
- Hành động có tác động lớn như chuyển tiền, xóa dữ liệu, thay đổi IAM hoặc cấp quyền quản trị.
- Policy phụ thuộc vào thời gian, risk score, thiết bị, vị trí hoặc approval thay đổi liên tục.
- Không thể xác định tenant/resource/context đầy đủ.
- Không có cơ chế invalidation đáng tin cậy.
- Một quyết định cũ có thể gây vi phạm pháp lý hoặc lộ dữ liệu nghiêm trọng.

Có thể cache kết quả ít nhạy cảm trong thời gian ngắn và luôn revalidate cho hành động đặc quyền. Mục tiêu là cân bằng latency, availability và độ mới của quyết định, dựa trên threat model chứ không chọn TTL chỉ vì muốn tăng hit ratio.

## 4. Phân biệt các loại cache liên quan

| Loại cache | Dữ liệu được lưu | Rủi ro chính |
|---|---|---|
| Authorization decision cache | Allow/deny cho một ngữ cảnh cụ thể | Dùng quyết định cũ hoặc sai ngữ cảnh |
| Permission/role cache | Permission đã tổng hợp cho principal | Role revoke không có hiệu lực kịp thời |
| Relationship/membership cache | Quan hệ user-team-project-tenant | Truy cập sai quan hệ hoặc tenant |
| Policy bundle cache | Policy đã tải/biên dịch | Dùng policy version cũ |
| Token introspection cache | Token active, subject, scope hoặc trạng thái | Token revoked nhưng vẫn được chấp nhận |
| Session cache | Session state và login metadata | Session fixation, stale session hoặc replay |
| Resource/data cache | Nội dung object hoặc API response | Rò rỉ dữ liệu giữa user/tenant |
| Query/result cache | Kết quả truy vấn database/search | Kết quả vượt quyền hoặc stale data |

Một cache có thể lưu nhiều loại dữ liệu, nhưng phải tách namespace, key schema, TTL, access policy và invalidation semantics. Không dùng một cache entry `user_is_admin=true` làm căn cứ chung cho mọi resource và mọi hành động.

## 5. Xác định decision context trước khi tạo cache key

Một quyết định authorization thường là hàm của nhiều đầu vào:

\[
Decision = Policy(Subject, Action, Resource, Context, PolicyVersion)
\]

Các thuộc tính có thể ảnh hưởng:

- **Subject:** user ID, service identity, client ID, group, role và trạng thái tài khoản.
- **Action:** read, create, update, delete, approve, export, impersonate hoặc operation cụ thể.
- **Resource:** loại object, ID, owner, classification và trạng thái.
- **Tenant:** tenant hiện tại, membership và quan hệ cross-tenant được cho phép.
- **Context:** thời gian, network zone, device posture, MFA freshness, risk score và request purpose.
- **Policy version:** phiên bản rule, relationship schema hoặc policy bundle đang áp dụng.
- **Credential/session state:** token/session version, revocation epoch hoặc authentication strength.

Không phải policy nào cũng dùng mọi thuộc tính. Nhưng cache key phải phản ánh mọi đầu vào có thể làm thay đổi kết quả. Nếu policy phụ thuộc `MFA age` mà key không có authentication freshness, quyết định allow từ phiên vừa MFA có thể bị tái sử dụng sau khi session không còn đáp ứng yêu cầu.

## 6. Thiết kế cache key an toàn

Cache key xác định chính xác một quyết định. Key quá ngắn có thể khiến hai ngữ cảnh khác nhau dùng chung kết quả; key quá rộng có thể làm cache khó quản lý hoặc gây cardinality cao.

Một cấu trúc khái quát:

```text
authz:v3:{policy-version}:{tenant}:{subject}:{action}:{resource-type}:{resource-id}:{context-fingerprint}
```

Đây là ví dụ minh họa. Hệ thống cần canonicalize và encode từng thành phần an toàn, tránh nối chuỗi mơ hồ hoặc cho phép delimiter collision.

Nguyên tắc:

- Bao gồm tenant hoặc security domain nếu policy có tenant scope.
- Bao gồm subject/client/workload identity đã xác minh.
- Bao gồm action cụ thể; `read` và `delete` không được dùng chung key.
- Bao gồm resource type và resource identifier khi policy phụ thuộc object.
- Bao gồm policy version hoặc authorization epoch.
- Bao gồm context fingerprint cho thuộc tính động ảnh hưởng đến policy.
- Chuẩn hóa case, encoding và identifier theo một quy tắc thống nhất.
- Không dùng giá trị do client tự khai báo làm identity key nếu chưa xác minh.
- Không đưa raw token, cookie hoặc secret vào cache key.

### 6.1. Không cache theo role đơn thuần

Một role như `editor` có thể được phép sửa project A nhưng không được sửa project B; có thể được quyền đọc nhưng không được export; có thể có quyền trong tenant X nhưng không có trong tenant Y. Key chỉ gồm role sẽ làm mất các ranh giới này.

### 6.2. Canonicalization và collision

Nếu hai bộ input khác nhau tạo cùng key do nối chuỗi thiếu delimiter hoặc normalization khác nhau, cache có thể trả quyết định sai. Dùng encoding có cấu trúc, hash canonical serialization và version schema. Không tự ý lowercase mọi identifier nếu hệ thống phân biệt hoa thường.

### 6.3. Context fingerprint

Với ABAC, context có thể có nhiều field. Có thể tạo fingerprint từ tập thuộc tính policy thực sự sử dụng. Phải định nghĩa field nào được đưa vào, cách canonicalize và thời hạn hợp lệ. Không đưa toàn bộ request headers hoặc dữ liệu cá nhân vào key; chỉ dùng thuộc tính cần thiết và tránh lưu PII trực tiếp.

## 7. Cache key và tenant isolation

Trong SaaS đa tenant, tenant là một phần của security boundary. Cùng một subject có thể thuộc nhiều tenant với role khác nhau; cùng một resource ID có thể tồn tại ở nhiều tenant.

Biện pháp:

- Lấy tenant context từ membership/identity đã xác minh phía server.
- Đưa tenant ID vào cache key nếu quyết định phụ thuộc tenant.
- Kiểm tra resource thực sự thuộc tenant trong policy/data layer.
- Không tin `X-Tenant-ID`, query parameter hoặc body field do client gửi nếu chưa xác minh quyền switch tenant.
- Phân vùng cache hoặc namespace theo tenant khi phù hợp.
- Đảm bảo invalidation của tenant A không vô tình xóa hoặc sửa entry của tenant B.
- Kiểm tra shared cache, local cache và replica đều giữ cùng ranh giới.
- Không dùng key ngắn như `user:123:can-read` cho mọi tenant/resource.

Tenant isolation cần tồn tại cả ở cache layer và nơi truy cập dữ liệu. Cache key đúng không cứu được một handler bỏ qua object authorization sau khi nhận cache hit.

## 8. Cache allow và cache deny

Cache có thể lưu quyết định `allow`, `deny` hoặc `indeterminate`. Mỗi loại có rủi ro khác nhau.

- **Allow cache:** tăng nguy cơ stale privilege khi quyền bị thu hồi.
- **Deny cache:** có thể giữ người dùng bị từ chối sau khi quyền đã được cấp; gây lỗi availability hoặc support issue.
- **Indeterminate/error cache:** nếu cache lỗi tạm thời như kết quả deny/allow, có thể tạo hành vi kéo dài ngoài ý muốn.

Không chuyển lỗi PDP thành allow. Nếu cần cache lỗi, phân biệt rõ error type, thời gian rất ngắn và policy fallback. Thông thường, lỗi hoặc kết quả không xác định nên không được ghi thành allow.

Negative caching có thể hữu ích để giảm lặp truy vấn không hợp lệ, nhưng phải đặt TTL phù hợp và invalidation khi membership/permission được cấp. Với route có onboarding hoặc cấp quyền ngay sau thao tác, deny cache dài có thể làm người dùng hợp lệ bị từ chối trong thời gian khó giải thích.

## 9. TTL và stale-decision window

TTL xác định thời gian cache entry được xem là còn hợp lệ. TTL càng dài thì hit ratio có thể càng cao nhưng stale decision window cũng lớn hơn.

TTL cần dựa trên:

- Mức độ nhạy cảm của resource/action.
- Tần suất thay đổi role, membership và policy.
- Khả năng revoke khẩn cấp.
- Độ trễ của event invalidation.
- Độ trễ đồng bộ giữa các region/replica.
- Hậu quả của allow cũ và deny cũ.
- Yêu cầu compliance và SLA.

Ví dụ định hướng, không phải giá trị mặc định cho mọi hệ thống:

| Loại quyết định | Cách tiếp cận TTL |
|---|---|
| Public metadata không có dữ liệu nhạy cảm | Có thể dùng TTL dài nếu policy ổn định |
| Read access thông thường | TTL ngắn đến trung bình, có invalidation |
| Membership/role thay đổi thường xuyên | TTL ngắn và event invalidation |
| Admin/destructive/financial action | Revalidate hoặc TTL rất ngắn kèm step-up |
| Account disabled/token revoked | Cần cơ chế revoke nhanh, không chỉ chờ TTL |
| Policy bundle | Gắn policy version và rollout có kiểm soát |

TTL không phải thời hạn tuyệt đối nếu cache có thể được gia hạn khi hit. Tránh sliding expiration vô hạn cho allow decision vì entry có thể tồn tại lâu chỉ vì liên tục được truy cập.

## 10. Invalidation khi quyền thay đổi

Invalidation làm cache entry cũ không còn được sử dụng khi policy hoặc dữ liệu quyền thay đổi. Các trigger phổ biến:

- User bị disable hoặc xóa.
- Role/permission được thêm, sửa hoặc thu hồi.
- User rời group/team/project/tenant.
- Resource đổi owner, classification hoặc trạng thái.
- Token/session bị revoke.
- Policy bundle hoặc relationship schema thay đổi.
- Tenant bị suspend hoặc thay đổi plan/quyền.
- Device/risk/MFA context thay đổi.

### 10.1. Invalidate theo subject/resource

Có thể xóa tất cả entry của một subject, một resource hoặc một tenant. Cách này cần index hoặc tag để tìm entry liên quan. Xóa toàn bộ cache dễ thực hiện nhưng có thể gây cache stampede và tăng tải PDP.

### 10.2. Version/epoch strategy

Một cách khác là gắn version hoặc authorization epoch vào key. Khi role/membership thay đổi, tăng epoch; key mới không còn trùng entry cũ. Ví dụ:

```text
authz:v3:tenant-7:user-42:epoch-18:invoice:read:invoice-900
```

Nếu epoch đổi từ 18 sang 19, entry cũ không còn được lookup. Tuy nhiên, nguồn epoch phải được cập nhật và đọc nhất quán; cache epoch stale vẫn có thể làm quyết định cũ tiếp tục được sử dụng.

### 10.3. Event-driven invalidation

Policy service hoặc identity system có thể phát event như `membership.revoked`, `role.changed` hoặc `resource.owner_changed`. Consumer nhận event và xóa entry liên quan.

Event invalidation cần:

- Event ID để chống xử lý lặp.
- Version/sequence để phát hiện event đến sai thứ tự.
- Retry và dead-letter handling.
- Monitoring consumer lag và event loss.
- Cơ chế reconcile định kỳ với nguồn dữ liệu chuẩn.
- Không ghi nhận invalidation hoàn tất trước khi cache thực sự được cập nhật theo semantics yêu cầu.

Event-driven invalidation giảm stale window nhưng không tự bảo đảm zero stale. Cần đo end-to-end delay từ lúc quyền thay đổi đến lúc mọi PEP/region ngừng dùng quyết định cũ.

## 11. Consistency trong hệ thống phân tán

Một hệ thống có nhiều API instance, gateway, region và cache tier có thể thấy trạng thái quyền khác nhau trong một khoảng thời gian.

Các mô hình thường gặp:

- **Strong consistency:** mọi lần đọc thấy cập nhật mới theo semantics của store; chi phí và latency có thể cao.
- **Eventual consistency:** cập nhật lan dần; stale window tồn tại.
- **Bounded staleness:** hệ thống giới hạn thời gian dữ liệu có thể cũ.
- **Version-based consistency:** consumer chỉ chấp nhận entry phù hợp version/epoch hiện tại.

Chọn mô hình theo mức rủi ro. Hành động chuyển tiền, cấp quyền admin hoặc xóa tài nguyên có thể cần đọc trạng thái quyền mới nhất hoặc revalidate; một thao tác đọc metadata ít nhạy cảm có thể chấp nhận bounded staleness.

### 11.1. Invalidation fan-out

Khi một user có hàng nghìn cache entry ở nhiều instance, xóa từng entry có thể tốn kém. Có thể dùng subject epoch hoặc namespace version để vô hiệu hóa theo nhóm. Cần tránh tăng epoch không đồng bộ hoặc để instance tiếp tục dùng epoch cũ.

### 11.2. Multi-region

Region A có thể nhận revoke event trước region B. Nếu user bị thu hồi quyền, cần xác định region nào có thể tiếp tục cho phép request và trong bao lâu. Có thể dùng global revocation epoch, synchronous check cho action nhạy cảm hoặc giới hạn quyền ở region chưa nhận được update.

### 11.3. Clock và expiry

TTL dựa trên thời gian cần xử lý clock skew. Đồng bộ thời gian, dùng monotonic clock khi phù hợp cho local duration và tránh để clock rollback kéo dài hiệu lực cache. Khi nhận timestamp từ event hoặc client, không dùng nó làm nguồn thời gian tin cậy duy nhất.

## 12. Cache poisoning và kiểm soát ghi

Cache poisoning xảy ra khi attacker khiến hệ thống lưu hoặc dùng entry sai. Trong authorization cache, một entry `allow` giả có thể dẫn đến truy cập trái phép.

Các đường rủi ro:

- Client kiểm soát một phần cache key hoặc cache namespace.
- API cho phép caller ghi trực tiếp permission/decision vào cache.
- Một service có quyền ghi cache quá rộng bị xâm nhập.
- Serialization/deserialization không an toàn hoặc key collision.
- Cache shared giữa environment hoặc tenant.
- Replica/restore nạp lại entry cũ mà không kiểm tra version.
- Cache key chỉ dựa trên dữ liệu chưa xác thực.

Biện pháp:

- Chỉ trusted PDP hoặc service identity được phép tạo decision entry.
- PEP không nhận decision từ client request hoặc query parameter.
- Dùng network isolation, authentication và ACL cho cache store.
- Phân tách quyền read/write/admin và namespace theo environment.
- Canonicalize key và version schema.
- Bảo vệ serialization format; tránh deserialize object tùy ý.
- Giới hạn TTL và xác minh policy version/epoch khi đọc.
- Audit các thao tác ghi, flush, restore và config change.
- Không dùng cache key như secret hoặc authorization token.

## 13. Bảo vệ cache store và credential

Authorization cache có thể chứa metadata nhạy cảm như subject ID, tenant, role, relationship hoặc policy result. Dù không lưu token, nội dung cache vẫn có thể tiết lộ cấu trúc quyền và dữ liệu nội bộ.

Kiểm soát hạ tầng:

- Chỉ mở cache endpoint trong network/private subnet cần thiết.
- Bật TLS hoặc mTLS khi dữ liệu đi qua network không hoàn toàn tin cậy.
- Dùng authentication và ACL theo service identity.
- Tách quyền ứng dụng khỏi quyền quản trị cache.
- Không dùng chung credential admin cho mọi service.
- Rotate secret và kiểm soát quyền truy cập secret manager.
- Mã hóa persistence/snapshot/backup theo policy.
- Hạn chế shell/debug console và administrative commands.
- Audit flush, key scan, export, restore và configuration changes.
- Giám sát kết nối lạ, command bất thường và thay đổi eviction policy.

Không ghi access token, refresh token, cookie hoặc private key vào cache key/value trừ khi kiến trúc credential store riêng yêu cầu và có kiểm soát tương ứng. Cache authorization nên lưu kết quả tối thiểu cần thiết, không sao chép toàn bộ principal object.

## 14. Negative caching và xử lý permission vừa được cấp

Negative caching lưu kết quả deny hoặc “không có membership” trong một khoảng thời gian để tránh truy vấn lặp. Tuy nhiên, khi admin vừa cấp quyền, cache deny cũ có thể khiến thao tác hợp lệ vẫn thất bại.

Thiết kế:

- TTL deny phù hợp với tần suất cấp quyền và mức độ quan trọng của thao tác.
- Invalidate ngay khi membership/permission được tạo hoặc cập nhật.
- Dùng version/epoch để tránh phụ thuộc hoàn toàn vào xóa entry.
- Hiển thị lỗi nhất quán và có correlation ID để support điều tra.
- Không tự động fallback sang allow chỉ vì deny cache chưa được cập nhật.
- Với workflow cấp quyền, có thể đợi xác nhận invalidation trước khi báo hoàn tất.

Không dùng một TTL dài cho mọi deny. Deny do policy vĩnh viễn có thể cache lâu hơn deny do thiếu membership tạm thời hoặc do một service đang lỗi.

## 15. Contextual và time-based authorization

ABAC có thể dựa trên thời gian, IP/network zone, thiết bị, MFA freshness, risk score hoặc trạng thái resource. Những giá trị này thay đổi trong khi cache entry vẫn còn TTL.

Ví dụ:

- Quyền chỉ hợp lệ trong giờ làm việc.
- Admin cần MFA trong vòng 10 phút trước thao tác.
- Thiết bị phải còn compliant.
- Risk score tăng khiến session bị yêu cầu step-up.
- Resource chuyển từ `draft` sang `approved`.

Biện pháp:

- Xác định context nào thực sự ảnh hưởng đến policy.
- Đưa context fingerprint vào key nếu có thể xác định ổn định.
- Giới hạn TTL không vượt quá thời điểm policy condition hết hiệu lực.
- Revalidate context động trước hành động nhạy cảm.
- Không cache risk score hoặc device posture quá lâu nếu trạng thái có thể đổi nhanh.
- Khi context không có hoặc không xác định, xử lý theo policy deny/step-up.

Với time-based policy, có thể đặt TTL không vượt quá thời điểm chuyển trạng thái tiếp theo. Ví dụ quyền kết thúc lúc 17:00 thì entry allow không được sống đến sau mốc đó chỉ vì TTL mặc định là 15 phút.

## 16. Authorization cache và token/session cache

Token cache thường lưu kết quả xác minh token hoặc introspection; session cache lưu trạng thái đăng nhập. Authorization cache lưu quyết định một principal có thể thực hiện hành động trên resource cụ thể hay không.

Một token có thể còn hiệu lực nhưng quyền của user đã bị thu hồi. Ngược lại, user có thể có permission nhưng access token đã hết hạn hoặc session đã revoke. Hai lớp cần được đánh giá riêng.

Luồng kiểm tra có thể gồm:

1. Xác thực credential và kiểm tra expiry/revocation theo policy.
2. Tạo principal đáng tin với identity, issuer, audience và authentication context.
3. Tạo authorization input từ principal, action, resource và tenant.
4. Tra authorization cache bằng key đủ ngữ cảnh.
5. Nếu miss/stale, gọi PDP và ghi kết quả có TTL/version.
6. Enforce decision trước handler/side effect.

Không để một token introspection cache hit tự động được xem là allow cho mọi route. Token validity và permission là hai điều kiện độc lập.

## 17. Resource/data cache và nguy cơ confused authorization

Một ứng dụng có thể cache response hoặc object sau khi authorization. Nếu data cache key thiếu user/tenant hoặc handler không re-check quyền, response đã được tạo cho người có quyền cao có thể được trả cho người khác.

Nguyên tắc:

- Phân biệt cache decision và cache resource/response.
- Authorization phải diễn ra trước khi trả dữ liệu được cache, trừ khi cache layer tự enforce cùng policy.
- Data cache key cần partition theo tenant/principal hoặc theo classification/access scope.
- Không giả định decision cache hit chứng minh data cache entry vẫn phù hợp.
- Invalidate data cache khi resource owner, classification hoặc permission thay đổi.
- Kiểm tra CDN, reverse proxy, application cache, ORM cache và DataLoader cache.
- Không cache response nhạy cảm trong shared cache public nếu không có policy rõ.

Một route có thể có authorization đúng nhưng CDN cache response sai; hoặc cache response đúng nhưng authorization decision cũ cho phép truy cập. Hai vấn đề cần test riêng.

## 18. Failure mode: cache unavailable, timeout và stale state

Khi cache không khả dụng, PEP cần biết fallback policy. Có ba lựa chọn chính:

- **Fail closed:** từ chối hoặc trả lỗi tạm thời khi không thể xác minh quyền.
- **Fallback to PDP:** bỏ cache và đánh giá trực tiếp nếu PDP còn hoạt động.
- **Use bounded stale entry:** chỉ dùng entry cũ trong khoảng giới hạn được policy cho phép.

Không mặc định fail open. Nếu cache lỗi, không thể kết luận rằng user được phép chỉ vì trước đây có một lần allow.

### 18.1. Cache miss storm

Flush hoặc hết hạn đồng loạt có thể khiến nhiều request cùng gọi PDP, tạo tải đột biến. Biện pháp gồm TTL jitter, request coalescing, single-flight, rate limit và capacity planning. Tuy nhiên, không để kỹ thuật chống stampede kéo dài allow cũ ngoài stale window.

### 18.2. Stale-while-revalidate

Stale-while-revalidate có thể cải thiện availability bằng cách dùng entry cũ trong khi refresh. Với authorization, chỉ áp dụng cho quyết định và action được đánh giá là chấp nhận được; đặt stale limit rõ ràng và không áp dụng chung cho admin/destructive action.

### 18.3. Eviction và memory pressure

Cache có thể evict entry trước TTL do memory pressure. PEP phải xử lý như cache miss, không dùng fallback không an toàn. Giám sát eviction rate, memory, fragmentation và key cardinality.

## 19. TTL, refresh và invalidation không đồng bộ

Một số hệ thống refresh entry khi gần hết hạn; số khác chỉ tính lại sau expiry. Refresh có thể gây race giữa hai policy version hoặc giữa revoke và refresh.

Kiểm soát:

- Refresh phải đọc policy version/epoch hiện tại.
- Không ghi kết quả từ request cũ đè lên entry mới hơn.
- Dùng compare-and-set hoặc version check nếu cache store hỗ trợ.
- Đảm bảo invalidation event không bị ghi đè bởi refresh đang chạy.
- Có giới hạn retry khi PDP lỗi.
- Đo thời gian từ policy change đến khi mọi cache node áp dụng.
- Có reconcile định kỳ để phát hiện consumer bỏ lỡ event.

Ví dụ: lúc 10:00 PDP bắt đầu tính allow theo policy version 12; lúc 10:00:01 admin revoke permission và version tăng lên 13; nếu response cũ đến cache sau event invalidation, entry version 12 có thể bị ghi lại. Cache write cần kiểm tra version để từ chối kết quả cũ.

## 20. Observability và audit

Theo dõi authorization cache cần trả lời: cache có tăng hiệu năng không, quyết định có đúng ngữ cảnh không và stale window có nằm trong policy không?

Metrics hữu ích:

- Hit/miss ratio theo service, route và decision type.
- Lookup latency và PDP evaluation latency.
- Entry age tại thời điểm sử dụng.
- TTL distribution và eviction rate.
- Invalidation event lag, failure và retry.
- Policy version/epoch mismatch.
- Cache backend availability, timeout và connection error.
- Negative-cache hit và thời gian deny sau khi quyền được cấp.
- Stale allow/deny use theo action class.
- Key cardinality và memory usage.
- Cache stampede, request coalescing và PDP load.

Audit event nên ghi principal reference, tenant, action, resource type/ID theo policy, allow/deny, policy version, cache hit/miss, entry age và correlation ID. Không ghi token, cookie, secret hoặc toàn bộ resource payload.

### 20.1. Phát hiện bất thường

Theo dõi:

- Allow decision được sử dụng với policy version cũ sau khi revoke.
- Một tenant có cache hit rate hoặc key cardinality bất thường.
- Nhiều cache write từ identity không phải PDP.
- Invalidation consumer bị lag hoặc mất kết nối.
- Cache entry có TTL vượt giới hạn policy.
- Cache key thiếu tenant/action/resource segment.
- Nhiều cache miss đột ngột sau deploy hoặc flush.
- Cache store nhận kết nối hoặc lệnh quản trị ngoài baseline.
- Deny cache giữ user bị từ chối lâu sau khi permission đã được cấp.

Không log toàn bộ cache key nếu nó chứa định danh nhạy cảm; có thể log hash/fingerprint cùng các trường đã được phép.

## 21. Kiểm thử authorization cache có kiểm soát

Kiểm thử cần xác định service, policy engine, cache tier, tenant, subject, resource, action và thay đổi quyền được phép. Dùng identity thử nghiệm và dữ liệu giả; không thay đổi quyền của người dùng thật hoặc flush cache production ngoài kế hoạch được phê duyệt.

Quy trình tham khảo:

1. **Xác nhận scope:** liệt kê PEP, PDP, cache store, policy source, service và môi trường.
2. **Review key schema:** xác minh subject, tenant, action, resource, context và policy version được bao phủ.
3. **Kiểm tra cross-tenant:** tạo hai tenant test với resource ID tương tự và xác minh entry không dùng chung.
4. **Kiểm tra action separation:** allow `read` không được tái sử dụng cho `delete`, `export` hoặc `admin`.
5. **Kiểm tra permission revoke:** cho phép, warm cache, revoke permission và đo thời gian entry cũ ngừng được sử dụng.
6. **Kiểm tra permission grant:** tạo deny entry, cấp quyền và xác minh invalidation/epoch làm quyền mới có hiệu lực.
7. **Kiểm tra resource change:** đổi owner hoặc classification và xác minh decision cũ bị vô hiệu hóa.
8. **Kiểm tra context:** thay MFA freshness, device posture hoặc time window và xác minh cache không dùng context cũ.
9. **Kiểm tra policy rollout:** tăng policy version và xác minh entry version cũ không được chấp nhận ngoài giới hạn.
10. **Kiểm tra event ordering:** mô phỏng duplicate, delay và out-of-order invalidation event trong test.
11. **Kiểm tra cache outage:** làm cache test unavailable và xác minh fallback fail closed hoặc gọi PDP theo policy.
12. **Kiểm tra stampede:** dùng tải giới hạn để xác minh request coalescing, TTL jitter và PDP capacity.
13. **Kiểm tra cache ACL:** xác minh chỉ identity được phép mới có thể ghi, flush hoặc đọc namespace nhạy cảm.
14. **Kiểm tra observability:** xác minh hit/miss, age, policy version và invalidation lag được ghi mà không lộ credential.
15. **Retest:** xác minh remediation và đo stale window sau triển khai.

Không dùng cache flush toàn cụm production hoặc giả mạo decision entry trên cache thật để chứng minh lỗ hổng. Dùng namespace test, test identity, synthetic policy và cache instance cô lập.

## 22. Ghi nhận phát hiện và ưu tiên xử lý

Một finding authorization cache nên ghi PEP/PDP, cache tier, key schema, TTL, invalidation path, policy version, action/resource/tenant context, bằng chứng và owner. Không đưa token hoặc raw cache credential vào báo cáo.

| Phát hiện | Tác động có thể có | Hướng xử lý |
|---|---|---|
| Cache key chỉ gồm subject hoặc role | Dùng allow sai resource/action/tenant | Bổ sung đầy đủ decision context |
| Không có tenant trong key | Truy cập chéo tenant | Tenant-scoped key và data-layer check |
| Allow TTL quá dài | Quyền đã revoke vẫn còn hiệu lực | TTL theo rủi ro, epoch và invalidation |
| Invalidation event bị mất | Stale decision kéo dài | Retry, reconcile và đo event lag |
| Policy version không nằm trong key | Policy mới dùng kết quả cũ | Versioned key và write-time version check |
| Cache store cho app ghi tùy ý | Cache poisoning thành allow giả | ACL, PDP-only write và audit |
| Cache outage fallback allow | Bypass authorization khi lỗi | Fail closed hoặc fallback PDP |
| Deny cache không invalidated | User hợp lệ bị từ chối | Negative TTL ngắn và grant invalidation |
| ABAC context không được key hóa | Quyết định cũ dùng sai thiết bị/MFA/time | Context fingerprint, TTL bound và revalidate |
| Shared data cache thiếu principal/tenant | Rò rỉ response chéo user | Tách data cache key và kiểm tra quyền |
| Refresh ghi đè revoke mới | Allow cũ được tái tạo | Version/CAS và race-safe invalidation |

Ưu tiên theo action được bảo vệ, dữ liệu, số tenant, stale window và khả năng ghi cache. Một allow cũ cho thao tác admin hoặc chuyển tiền cần xử lý khẩn cấp hơn deny cũ làm chậm onboarding.

## 23. Ví dụ: authorization cache cho SaaS đa tenant

Một nền tảng SaaS có nhiều tenant. API `GET /projects/{id}` kiểm tra user có quyền `project:read`; API `DELETE /projects/{id}` yêu cầu `project:delete` và membership ở tenant tương ứng. Policy engine lấy role, team membership và project owner từ nhiều nguồn.

Thiết kế cache:

- PEP xác minh access token trước khi tạo principal.
- Tenant context được xác định từ membership đã xác minh ở server side.
- Cache key gồm policy version, tenant, subject, action, resource type/ID và context fingerprint cần thiết.
- PDP là identity duy nhất được phép ghi authorization decision.
- Allow/deny entry có TTL khác nhau theo action; delete/admin yêu cầu revalidate hoặc TTL rất ngắn.
- Membership/role/resource-owner change phát event có version để invalidate.
- PEP kiểm tra epoch/version trước khi dùng entry.
- Cache store có TLS, ACL và network isolation; app chỉ được read namespace cần thiết.
- Data cache có key riêng và partition theo tenant; authorization vẫn được kiểm tra trước khi trả object.
- Metrics ghi hit/miss, entry age, policy version và invalidation lag.

Trong test, nhóm tạo hai tenant có project ID giống nhau. User A có quyền read project ở tenant A nhưng không có quyền ở tenant B. Họ warm cache cho tenant A, sau đó gọi route với tenant B và xác minh cache miss/deny đúng. Tiếp theo, nhóm warm allow rồi revoke membership; họ đo thời gian từ revoke đến khi mọi instance từ chối request. Cuối cùng, họ làm cache test unavailable và xác minh API gọi PDP hoặc fail closed, không dùng allow cũ vô thời hạn.

## 24. Theo dõi thay đổi authorization cache

Authorization cache thay đổi khi sửa policy, role, relationship schema, cache key, TTL, store, invalidation event hoặc PEP implementation.

Nên theo dõi:

- Cache key schema và version.
- TTL, stale limit và negative-cache policy.
- Policy bundle/version và authorization epoch.
- Invalidation topic, event schema, consumer group và retry policy.
- Cache ACL, network exposure, credential và encryption settings.
- PEP/PDP deployment và fallback behavior.
- Context attribute mới được thêm vào ABAC.
- Tenant mapping, membership và resource ownership model.
- Data cache/CDN key và authorization ordering.
- Multi-region replication và consistency setting.
- Flush, restore, eviction policy và cache snapshot.

Đưa key schema, TTL policy và invalidation contract vào version control. Thay đổi làm tăng stale window hoặc mở rộng quyền ghi cache cần review của owner access control/security. Dùng policy-as-code hoặc test contract để phát hiện key thiếu tenant/action/resource và TTL vượt giới hạn.

Chỉ số hữu ích:

- Tỷ lệ quyết định authorization được cache theo action class.
- P50/P95/P99 cache lookup và PDP latency.
- Stale-decision window thực tế sau revoke.
- Invalidation delivery success và consumer lag.
- Số entry dùng policy version cũ.
- Cache write từ identity không được phép.
- Cross-tenant test failure và authorization regression.
- Tỷ lệ deny cache còn tồn tại sau khi grant.
- PDP request surge khi cache miss/flush.
- Số exception cho stale-while-revalidate và ngày hết hạn.

## 25. Những hiểu lầm thường gặp

- **“Cache chỉ ảnh hưởng hiệu năng.”** Cache authorization có thể quyết định ai được phép truy cập.
- **“User đã đăng nhập thì có thể cache `is_allowed=true`.”** Quyền còn phụ thuộc action, resource, tenant và context.
- **“TTL ngắn luôn giải quyết revoke.”** Invalidation delay, replication và clock skew vẫn có thể kéo dài stale window.
- **“Event invalidation bảo đảm tức thời.”** Event có thể trễ, mất hoặc đến sai thứ tự.
- **“Deny cache vô hại.”** Deny cũ có thể chặn người vừa được cấp quyền.
- **“Cache key có user ID là đủ.”** Cần bao phủ mọi đầu vào policy sử dụng.
- **“Token hợp lệ nghĩa authorization cache allow vẫn hợp lệ.”** Token/session validity và resource permission là hai lớp khác nhau.
- **“Cache store nằm trong private network nên không cần ACL.”** Workload nội bộ có thể bị chiếm hoặc cấu hình sai.
- **“Stale-while-revalidate phù hợp cho mọi action.”** Admin/destructive action thường cần quyết định mới hơn.
- **“Cache flush là cách invalidation đơn giản nhất.”** Flush rộng có thể tạo stampede và ảnh hưởng toàn hệ thống.
- **“Decision cache và response cache là một.”** Chúng có key, dữ liệu và rủi ro riêng.
- **“Hit ratio cao nghĩa cache an toàn.”** Hit ratio không đo được correctness hoặc stale decision.

## 26. Checklist authorization cache review

- [ ] Đã xác định PEP, PDP, cache store và nguồn policy chuẩn chưa?
- [ ] Đã phân biệt decision cache, permission cache, token/session cache và data cache chưa?
- [ ] Cache key bao gồm subject, tenant, action, resource và context cần thiết chưa?
- [ ] Key được canonicalize/version hóa và tránh collision chưa?
- [ ] Không dùng raw token, cookie hoặc client-supplied identity trong key chứ?
- [ ] Allow, deny và error/indeterminate có TTL và semantics riêng không?
- [ ] TTL có giới hạn stale window theo độ nhạy cảm của action không?
- [ ] Có cơ chế invalidation khi role, membership, resource hoặc policy thay đổi không?
- [ ] Invalidation event có retry, dedupe, ordering, monitoring và reconcile không?
- [ ] Policy version/epoch được kiểm tra cả khi lookup và khi ghi entry không?
- [ ] Multi-region consistency và clock skew đã được đánh giá chưa?
- [ ] Context động như MFA, device, time và risk có được key hóa hoặc revalidate không?
- [ ] Cache store có network isolation, TLS, ACL, credential rotation và audit không?
- [ ] Chỉ PDP/trusted identity được phép ghi decision entry không?
- [ ] Cache outage, miss storm, eviction và refresh race có fallback an toàn không?
- [ ] Negative cache được invalidated khi quyền mới được cấp không?
- [ ] Resource/data cache có key và authorization ordering độc lập không?
- [ ] Metrics có đo entry age, stale window, invalidation lag và policy version không?
- [ ] Test bao phủ cross-tenant, action separation, revoke/grant, context change và cache outage chưa?
- [ ] Exception stale policy có owner, lý do và expiry không?

## Kết luận

Authorization cache có thể giảm độ trễ và tải cho policy engine, nhưng mỗi cache hit cũng là một quyết định truy cập được tái sử dụng. Thiết kế an toàn cần key phản ánh đầy đủ subject, action, resource, tenant và context; TTL phù hợp với rủi ro; invalidation/versioning đáng tin cậy; cache store được bảo vệ; và fallback không biến lỗi thành quyền truy cập. Khi đo được stale window, kiểm thử revoke/grant và tách decision cache khỏi data cache, tổ chức có thể tối ưu hiệu năng mà vẫn duy trì ranh giới phân quyền.
