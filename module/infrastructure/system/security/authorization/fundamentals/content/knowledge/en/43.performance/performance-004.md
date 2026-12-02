# Local decision cache: Tăng tốc quyết định phân quyền tại từng ứng dụng

## 1. Local decision cache là gì?

Mỗi lần một API nhận yêu cầu, hệ thống có thể phải xác thực chủ thể, lấy membership, role, ACL, thuộc tính của tài nguyên, phiên bản policy rồi đánh giá **subject – action – resource – context**. Khi nhiều request giống nhau xuất hiện, việc tính lại toàn bộ có thể làm tăng độ trễ, số lần gọi Policy Decision Point (PDP) và tải lên cơ sở dữ liệu.

**Local decision cache** là bộ nhớ đệm đặt **ngay trong tiến trình (in-process) của API, worker hoặc một PDP instance**, lưu tạm kết quả quyết định phân quyền đã đánh giá, thường là `ALLOW` hoặc `DENY`, để các yêu cầu tương đương có thể tái sử dụng nhanh.

Ví dụ:

~~~text
An đọc document/41 trong tenant Acme.
API-1 hỏi PDP và nhận ALLOW theo policy v12, ACL revision 7.
API-1 lưu ALLOW cục bộ trong một khoảng ngắn.

An gọi lại với cùng action, object và ngữ cảnh phù hợp.
API-1 có thể tái sử dụng ALLOW nếu mọi dependency còn hiệu lực.

Admin thu hồi quyền đọc của An trên document/41.
ACL revision tăng lên 8.
API-1 không được dùng ALLOW của revision 7 để cho phép truy cập mới
nếu sản phẩm yêu cầu quyền mới có hiệu lực sau commit.
~~~

Đây là bài thuộc chương **Performance** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Tối ưu hiệu năng **không được đánh đổi nguyên tắc cấp quyền tối thiểu, tách tenant, thực thi tại server và khả năng kiểm toán**. Cache là một bản sao của quyết định bảo mật, không phải nguồn sự thật mới.

Sau bài học, người học có thể:

- Phân biệt local decision cache (L1), distributed cache (L2), cache thuộc tính quyền và memoization trong một request.
- Xác định trường hợp có thể cache và trường hợp cần đánh giá lại.
- Thiết kế cache key không trộn chủ thể, tenant, action, resource, policy hoặc context.
- Phối hợp TTL, phiên bản quyền, invalidation và giới hạn độ trễ thu hồi.
- Xử lý lỗi cache, PDP, event bus, multi-instance, concurrency, race và cache stampede.
- Đo hiệu năng bằng hit ratio, độ trễ p95/p99, số gọi PDP mà không bỏ qua các chỉ số bảo mật.
- Viết kiểm thử chứng minh cache không tạo đường vượt RBAC, ABAC, ACL hoặc ranh giới tenant.

## 2. Vì sao quyết định phân quyền tốn thời gian?

Một lần authorize thường liên quan nhiều bước:

~~~mermaid
flowchart LR
  A[API request] --> B[PEP]
  B --> C[PDP]
  C --> D[PIP membership/roles]
  C --> E[PIP resource/ACL]
  C --> F[Policy bundle]
  D --> G[Decision]
  E --> G
  F --> G
  G --> B
~~~

Ví dụ logic:

~~~text
authorize(
  subject = user-An,
  action = document.read,
  resource = document/41,
  context = {
    tenant: Acme,
    membership: ACTIVE,
    classification: INTERNAL,
    sessionAssurance: NORMAL
  }
) = ALLOW
~~~

Chi phí có thể nằm ở network hop tới PDP, truy vấn RBAC/ACL, gọi directory, xây policy input, evaluate rule hoặc serialization. Nếu cùng một document được đọc nhiều lần bởi cùng chủ thể, một decision cache hợp lệ có thể giảm những chi phí này.

Tuy nhiên, nhiều quyết định **trông giống nhau nhưng không tương đương**. Ví dụ, user An với `document.read` và user Bình cùng action nhưng ACL khác; một object trong tenant khác có thể trùng ID dạng số; một phiên mới có step-up assurance khác. Cache phải tôn trọng mọi yếu tố làm thay đổi kết quả.

## 3. Local decision cache so với các lớp cache khác

| Loại | Nơi lưu | Nội dung | Điểm cần lưu ý |
| --- | --- | --- | --- |
| Per-request memoization | Trong context của một request | Kết quả tính lặp lại trong chính request | Hết hiệu lực khi request kết thúc, dễ giới hạn nhất |
| **L1 local decision cache** | RAM một API/PDP process | ALLOW/DENY và metadata | Cực nhanh nhưng không được chia sẻ/invalidate tự động giữa các node |
| L2 distributed decision cache | Redis hoặc cache service dùng chung | Quyết định đã tính | Có network hop và yêu cầu key/invalidation đúng |
| PIP attribute cache | RAM/Redis/DB cache | Role, membership, ACL, resource attributes | Dữ kiện quyền stale có thể khiến quyết định mới vẫn sai |
| Policy bundle cache | Local PDP | Policy definitions/version | Phải biết khi version mới được kích hoạt |
| Response/data cache | API/CDN/browser | Dữ liệu đã được lọc quyền | Rủi ro lộ dữ liệu giữa subject/tenant dù decision cache đúng |

Một mô hình thường gặp:

~~~text
Request -> Authenticate -> Resolve resource/context
        -> L1 decision cache?
             HIT hợp lệ -> Decision
             MISS -> L2/PDP -> Decision -> L1 (nếu cacheable)
        -> PEP thực thi khi ALLOW
~~~

Mỗi API instance có cache **riêng**. Việc xóa một key trong Redis không bảo đảm API-1 và API-2 đã xóa bản copy L1. Việc restart API-1 cũng không khiến API-2 xóa cache.

**Không nhầm cache hiệu năng với quyền được cấp.** Kết quả đã từng là ALLOW không tự được phép tái sử dụng cho một yêu cầu mới nếu dữ kiện quyền không còn như trước.

## 4. Điều kiện để được tái sử dụng một quyết định

Có thể mô tả:

~~~text
D = authorize(S, A, R, C, P, F)

S = subject đã xác thực
A = action cụ thể
R = resource cụ thể, gồm tenant/owner/ACL
C = context ảnh hưởng quyền
P = policy version và ngữ nghĩa đánh giá
F = dữ kiện quyền và phiên bản liên quan
~~~

Một entry cache chỉ an toàn khi request mới dùng **cùng hàm quyết định và các dữ kiện tương đương** theo chính sách của hệ thống. Có ba rủi ro chính:

1. **Collision/trộn phạm vi:** hai yêu cầu khác quyền nhưng tạo cùng key.
2. **Staleness:** key từng đúng nhưng role, ACL, trạng thái resource hoặc policy đã thay.
3. **Enforcement bypass:** API trả dữ liệu hoặc thực hiện side effect dựa trên cache mà bỏ qua authentication, tenant scope, token expiry hay điểm kiểm tra quyền bắt buộc.

Một bất biến quan trọng:

~~~text
cacheHitMayBeUsed(request, entry) ONLY IF
  authenticationIsCurrentlyValid(request)
  AND sameVerifiedAuthorizationScope(request, entry)
  AND allDecisionDependenciesStillAcceptablyFresh(entry)
  AND cacheEntryIntegrityAndExpiryAreValid(entry)
  AND actionAllowsCachingUnderSecurityPolicy(request.action)
~~~

Nếu không thể chứng minh một trong các điều kiện này thì **cache miss và đánh giá lại**, hoặc chặn hành động khi nguồn quyền bắt buộc không sẵn sàng. Không tự coi thiếu kiểm tra là ALLOW.

## 5. Thiết kế cache key đủ chiều bảo mật

Một key logic có thể chứa:

~~~text
authz:l1:v2:
  tenant={verifiedTenantId}:
  subject={authenticatedSubjectId}:
  sessionScope={verifiedSessionOrDelegationRef}:
  action={registeredAction}:
  resourceType={type}:
  resourceId={verifiedResourceId}:
  membershipRev={membershipRevision}:
  policyRev={policyRevision}:
  resourceAuthzRev={resourceAuthorizationRevision}:
  context={contextFingerprint}
~~~

Trong implementation có thể tạo key dạng fingerprint/HMAC của một biểu diễn có cấu trúc và chuẩn hóa thay vì ghép chuỗi dài. Chú ý:

| Thành phần | Vì sao cần |
| --- | --- |
| Subject ID | Quyền của An không được tái dùng cho Bình |
| Tenant đã xác minh | An ở Acme không dùng ALLOW của Beta |
| Action | `document.read` khác `document.export` và `document.delete` |
| Resource type và ID | `document/41` khác `payment/41` |
| Effective membership/role revision | Role bị thu hồi không còn dùng quyền cũ |
| Policy version | Quy tắc đổi không dùng decision theo policy trước |
| Resource authorization revision | ACL, owner, classification thay đổi phải làm stale |
| Context fingerprint | IP, session assurance, risk, purpose... có thể làm thay kết quả |
| Identity/delegation/session scope nếu liên quan | Quyết định của một phiên/ủy quyền không tự áp dụng cho phiên khác |

**Không lấy tenant, role hoặc subject từ body do client tự gửi** để xây key. PEP phải lấy chúng từ session/token đã xác thực và nguồn quyền đáng tin cậy; ID tài nguyên phải được resolve theo tenant/resource thực tế.

Không lưu access token thô, cookie, email, số tài khoản, danh tính nhạy cảm vào key hoặc metric. Khi dùng hash, cần biểu diễn canonical, phân tách trường rõ và lựa chọn hàm hash phù hợp; **hash không tự làm dữ liệu bí mật** nếu không có kiểm soát quyền hoặc khóa HMAC khi cần.

## 6. Ví dụ key yếu gây lỗ hổng nghiêm trọng

### Chỉ có role + action

~~~text
key = "EDITOR:document.read"
~~~

Bình có role EDITOR được đọc document/41 không suy ra An hoặc Bình đọc được document/42. ACL, owner, classification và tenant đã bị loại khỏi key.

### Chỉ có subject + resource ID

~~~text
key = "user-An:41"
~~~

Một ALLOW cho `document.read` có thể bị dùng nhầm khi gọi `document.delete`. ID `41` còn có thể thuộc loại resource khác hoặc tenant khác.

### Chỉ có user + action + resource, bỏ version

~~~text
key = "user-An:document.read:doc-41"
~~~

Admin thu hồi role/ACL nhưng cache tiếp tục ALLOW đến hết TTL. Nếu yêu cầu thu hồi gần tức thời hoặc ngay sau commit, key này chưa đủ.

### Tin ngữ cảnh do client cung cấp

~~~text
key = req.headers["X-Tenant-Id"] + ":" + req.body.userId
~~~

Client có thể tự thay tenant/user để tạo key khác hoặc chiếm phạm vi cache. Việc key được xây ở server **không đủ** nếu dữ kiện tạo key chưa được xác minh.

### Bỏ qua state của tài nguyên

~~~text
document/41 đang DRAFT -> user được update
document/41 chuyển LOCKED -> decision UPDATE cũ vẫn ALLOW
~~~

Một decision cache phải phụ thuộc trạng thái/tình huống khiến policy cho phép. Với resource thay đổi nhanh, có thể cần revision, TTL rất ngắn hoặc không cache.

## 7. Chọn loại quyết định được cache

Nhiều policy engine trả `ALLOW`, `DENY` và `ERROR/INDETERMINATE`.

| Decision | Có nên cache? | Lưu ý |
| --- | --- | --- |
| **ALLOW** | Chỉ nếu dependencies ổn định và đáp ứng revocation contract | Rủi ro an ninh lớn nhất khi stale |
| **DENY** | Có thể, nếu key và độ mới đúng | Stale DENY gây khó sử dụng sau khi cấp quyền |
| **ERROR/INDETERMINATE** | Thường **không** cache như quyết định quyền | Phải phân biệt lỗi dịch vụ, không biến thành ALLOW hoặc DENY lâu dài |
| **CHALLENGE/STEP_UP_REQUIRED** | Chỉ theo contract rõ, thường ngắn hoặc không cache | Mức bảo đảm phiên có thể đổi ngay sau step-up |
| **NOT_APPLICABLE** | Không tự là quyền; phải theo combining/default policy | Không thể coi không match là ALLOW |

**Default deny và fail closed:** nếu không có ALLOW đáng tin cậy, PEP không được thực thi action. Nhưng không nên làm mất thông tin sự cố bằng việc đổi `PDP_TIMEOUT` thành `DENY` rồi cache DENY trong nhiều phút.

Một số engine trả obligations như redaction, audit requirement hoặc transaction limits. Nếu ALLOW đi kèm obligation bắt buộc, cache phải bảo đảm obligation vẫn áp dụng cho **chính resource/context** và PEP thực thi được; không cache mỗi bit ALLOW rồi bỏ qua nghĩa vụ lọc field.

## 8. Không phải action nào cũng cache như nhau

| Action hoặc tình huống | Hướng xử lý |
| --- | --- |
| Đọc dữ liệu ít nhạy cảm, điều kiện ổn định | Có thể dùng L1 TTL ngắn và revision |
| Đọc tài liệu nội bộ có ACL | Chỉ cache nếu phân biệt object/tenant/ACL revision, đáp ứng revocation |
| Search/list | Cache quyền collection chưa đủ; từng hit, count, facet phải tuân quyền |
| Export | Kiểm tra quyền đối với toàn bộ tập dữ liệu và thời điểm job/download phù hợp |
| Cấp hoặc thu hồi role, publish policy | Thường kiểm tra theo nguồn có thẩm quyền, tránh ALLOW stale |
| Chuyển tiền, duyệt giao dịch, xóa dữ liệu nhạy cảm | Kiểm tra quyền và state gần lúc commit; không tin riêng L1 |
| Decision phụ thuộc IP/risk/step-up/session age | Không cache hoặc ràng buộc ngữ cảnh và expiry rất chặt |
| Resource/share link đã hết hạn | Không dùng ALLOW cache sau thời hạn capability/grant |
| Unknown policy hoặc missing required attributes | ERROR/fail closed, không tạo ALLOW mặc định |

Không có một TTL chung “đúng cho mọi action”. Hệ thống phải xây **bản đồ cacheability** theo độ nhạy và yêu cầu nhất quán. Nếu không thể mô tả đầy đủ mọi dependency của một rule ABAC, lựa chọn an toàn là **bỏ qua cache** cho quyết định đó.

## 9. TTL chỉ giới hạn thời gian, không bảo đảm thu hồi ngay

**Time-To-Live (TTL)** là thời gian tối đa một entry được lưu/được sử dụng theo cấu hình. Ví dụ `TTL=5 giây` nghĩa là một ALLOW có thể được dùng đến gần 5 giây sau khi dữ kiện nguồn thay đổi nếu không có cơ chế invalidation khác.

Phân biệt:

- **Entry expiry:** thời điểm local cache không dùng kết quả.
- **Role/grant expiry:** thời điểm quyền nghiệp vụ hết hạn.
- **Access token/session expiry:** thời điểm credential không còn hợp lệ.
- **Policy freshness deadline:** mốc giới hạn mức cũ dữ liệu được chấp nhận.
- **Revocation commit:** lúc quyền bị thu hồi ở source of truth.

Một TTL hợp lệ về thời gian thường bị chặn bởi:

~~~text
effectiveTTL = min(
  configuredDecisionTTL,
  tokenExpiresAt - now,
  sessionExpiresAt - now,
  grantExpiresAt - now,
  policyFreshnessDeadline - now,
  relevantContextDeadline - now
)
~~~

Công thức chỉ có ý nghĩa với những mốc đang áp dụng; nếu một mốc bắt buộc không biết, không được tự giả định vô hạn. Đừng cache entry với TTL âm/zero; đó là cache miss/không cache.

**Quan trọng:** rút ngắn TTL chỉ giảm cửa sổ rủi ro, không chứng minh mọi request mới sau revocation đã bị chặn. Với action yêu cầu thu hồi sau commit, phải kiểm tra revision/trạng thái từ nguồn đủ nhất quán hoặc đánh giá trực tiếp.

## 10. Versioned decision cache: tránh dùng kết quả của quyền cũ

Một cách kiểm soát staleness là gắn quyết định cache với các **revision** được tăng khi dữ kiện quyền thay đổi.

~~~text
Trước khi An bị thu hồi role:
  membershipRevision = 7
  policyRevision     = 12
  resourceAclRevision= 3
  key = (An, Acme, document.read, doc-41, m7, p12, acl3)
  value = ALLOW

Sau khi role bị thu hồi:
  membershipRevision = 8
  key = (An, Acme, document.read, doc-41, m8, p12, acl3)
  value = DENY
~~~

Entry `ALLOW(m7)` có thể vẫn tồn tại trong RAM đến khi TTL/LRU xóa, nhưng request mới **đọc revision m8 từ nguồn có thẩm quyền** sẽ không truy cập nó.

Các revision có thể gồm:

| Revision | Thay đổi khi nào? | Phạm vi |
| --- | --- | --- |
| `membership_revision` | User nhận/mất role, đổi trạng thái membership | Subject × tenant |
| `role_definition_revision` | Role → permission mapping thay đổi | Role/tenant hoặc policy scope |
| `policy_revision` | Rule RBAC/ABAC, combining hoặc default đổi | Tenant/global policy |
| `resource_authz_revision` | ACL, owner, classification, visibility đổi | Object hoặc nhóm object |
| `group_revision` | Thành viên/quan hệ nhóm đổi | Group và subject bị ảnh hưởng |
| `session_revision` | Session/credential bị thu hồi theo policy | Session/subject |

Không nhất thiết có đủ tất cả các revision vật lý. Có thể dùng một **authz epoch** tổng hợp nếu chứng minh nó tăng ở mọi thay đổi liên quan. Epoch quá rộng gây nhiều cache miss; epoch quá hẹp bỏ sót sự kiện và tạo cấp quyền sai.

**Cảnh báo:** nếu revision cũng được đọc từ local cache stale, versioned key không giải quyết revocation. Quyền thực tế phụ thuộc mức nhất quán của nguồn revision ở thời điểm yêu cầu.

## 11. Revocation consistency là yêu cầu trước khi tối ưu

Xác định rõ SLA/SLO về độ trễ quyền:

| Mức yêu cầu | Ví dụ | Local cache có phù hợp? |
| --- | --- | --- |
| Quyền hiện hành ở điểm commit | Cấp admin, chuyển tiền, xóa dữ liệu nhạy cảm | Không được chỉ dựa vào L1; kiểm tra nguồn đáng tin cậy trong ranh giới transaction |
| Request mới ngay sau revocation commit phải từ chối | Truy cập dữ liệu cực nhạy cảm | Cần revision/authorization check có tính nhất quán đủ mạnh; local TTL một mình không đáp ứng |
| Cho phép cửa sổ stale ngắn được định nghĩa | Một số API đọc ít nhạy cảm | L1 với TTL ngắn, event invalidation và đo độ trễ |
| Không có dữ kiện phân quyền | Tài liệu công khai thật sự | Có thể cache dữ liệu thông thường; không dùng cache quyết định user-specific |

Mốc “đổi quyền đã có hiệu lực” thường là **sau khi transaction quyền được commit** chứ không chỉ lúc admin bấm Save hoặc sự kiện đến queue. Phải quyết định yêu cầu áp dụng đối với request đã bắt đầu trước commit, request mới sau commit, stream đang chạy và job bất đồng bộ.

Không hứa **revocation tức thời tuyệt đối** chỉ nhờ broadcast event. Đường truyền event có độ trễ và có thể gián đoạn; nếu cần guarantee mạnh, phải dùng một cơ chế có thẩm quyền tại request/commit và định nghĩa hành vi khi cơ chế đó mất kết nối.

## 12. Invalidation theo sự kiện ở nhiều tiến trình

Trong một deployment nhiều API instances:

~~~mermaid
flowchart TD
  A[Admin thay role hoặc ACL] --> B[DB transaction và revision]
  B --> C[Transactional outbox]
  C --> D[Event broker]
  D --> E[API-1 L1 invalidate]
  D --> F[API-2 L1 invalidate]
  D --> G[API-3 L1 invalidate]
  E --> H[Request trên API-1]
  F --> I[Request trên API-2]
  G --> J[Request trên API-3]
~~~

Một event minh họa:

~~~json
{
  "event_id": "evt-821",
  "event_type": "authorization.membership_changed",
  "subject_ref": "user-An",
  "tenant_ref": "tenant-Acme",
  "previous_revision": 7,
  "new_revision": 8,
  "committed_at": "2026-11-28T09:02:00Z",
  "change_id": "chg-32"
}
~~~

Không đưa token thô, toàn bộ danh sách role hay dữ liệu tài liệu nhạy cảm vào event khi chỉ cần invalidation.

### Điểm dễ sai: message broker consumer group

Ở nhiều hệ thống queue, **các consumer cùng một consumer group chia nhau message**. Nếu API-1 nhận event nhưng API-2 không nhận, cache L1 ở API-2 vẫn stale. Để mỗi node nhận thông tin invalidation, cần cơ chế **fan-out/broadcast** phù hợp (ví dụ mỗi instance có subscription riêng), hoặc thiết kế node tự đọc revision có thẩm quyền thay vì dựa vào event. Pub/sub best-effort vẫn không phải bằng chứng event chắc chắn tới mọi node.

### Yêu cầu vận hành

- Sự kiện chỉ được phát sau khi thay đổi quyền commit, thường thông qua transactional outbox.
- Consumer xử lý **idempotent** vì message có thể trùng.
- Nếu event v8 đến trước v7, không được hạ revision từ v8 xuống v7.
- Node khởi động mới phải khởi tạo trạng thái revision đáng tin cậy, không coi mình đã nhận đủ lịch sử.
- Đối với node offline/đứt bus, phải có TTL/freshness deadline hoặc kiểm tra nguồn quyền, không dùng ALLOW vô hạn.
- Multi-region cần xét replication lag và cách request chuyển region.
- Theo dõi độ trễ từ `committed_at` đến thời điểm các node đã ngừng dùng version cũ.

**Eviction giúp dọn cache và phản ứng nhanh; revision có thẩm quyền giúp ràng buộc tính đúng đắn.** Hai cơ chế thường bổ sung cho nhau.

## 13. Race giữa cache fill và việc thu hồi quyền

Xét chuỗi sau:

~~~text
T1  Request A đọc membership revision=7 và quyền cho phép.
T2  A gọi PDP, việc evaluate mất nhiều thời gian.
T3  Admin thu hồi role, commit revision=8.
T4  Consumer xóa cache theo user-An.
T5  A mới trả về ALLOW và ghi lại vào local cache.
~~~

Nếu key không mang revision, ALLOW đã bị xóa có thể **tái xuất hiện** sau invalidation. Đây là cache-fill race.

Biện pháp:

1. **Versioned key:** kết quả tính trên revision 7 chỉ được ghi dưới key m7; request mới đọc revision 8 sẽ không dùng m7.
2. **Fencing/generation:** nếu local cache có generation counter, write chỉ được phép khi generation vẫn khớp lúc bắt đầu tính.
3. **Recheck revision tại thời điểm lưu hoặc side effect:** cần khi hệ thống đòi consistency mạnh hơn.
4. **Không overwrite revision mới bằng event cũ:** compare-and-set hoặc max revision trong consumer.
5. **Đo tuổi quyết định:** event/metric giúp phát hiện thời gian đánh giá kéo dài vượt giới hạn.

Versioned key **không tự hủy request A đã bắt đầu trước khi role bị thu hồi**. Với thao tác ghi nhạy cảm, cần kiểm tra lại quyền ở gần commit, hoặc khóa/phiên bản tài nguyên phù hợp để tránh TOCTOU.

## 14. Local cache không được bỏ qua kiểm tra access token

Một lỗi nghiêm trọng:

~~~text
09:10 Token của An còn hạn. Cache ALLOW được ghi TTL 15 phút.
09:15 Access token hết hạn.
09:17 API trả ALLOW từ local cache mà không verify token hiện tại.
~~~

Khi đó cache đã trở thành đường bypass authentication. Thứ tự đúng:

~~~text
Request
  -> Xác minh token/session, issuer/audience/expiry/revocation cần thiết
  -> Xác minh subject và tenant
  -> Resolve resource và các dữ kiện không thể bỏ qua
  -> Kiểm tra revision/context phù hợp
  -> Đọc local decision cache
  -> Nếu cache miss: evaluate bằng PDP
  -> PEP thực thi chỉ khi quyết định hợp lệ là ALLOW
~~~

Nếu JWT chứa role đã bị thu hồi nhưng vẫn chưa hết hạn, xác minh JWT không đủ để chứng minh role còn hiệu lực. Phải kiểm tra membership/revision hoặc có cơ chế thu hồi theo SLA. Nếu dùng opaque token/introspection, cache kết quả `active=true` cũng cần chính sách thời gian và vô hiệu hóa riêng.

Với user đa tenant, token có scope Acme không cho phép request đọc object Beta; local cache không được làm mất ranh giới này.

## 15. Tránh cache context ABAC biến động nhanh

RBAC thường ổn định hơn các điều kiện ABAC như:

- Thời gian: chỉ cho đọc trong giờ làm việc.
- IP/network: chỉ cho phép từ mạng được duyệt.
- Thiết bị: chỉ từ thiết bị quản lý hoặc có device trust.
- Risk score: mức rủi ro thay đổi trong session.
- Step-up: hành động nhạy cảm yêu cầu xác thực tăng cường gần đây.
- Resource state: payment đã bị khóa, document thay classification.
- Temporary grant: quyền chia sẻ hết hạn lúc một mốc cụ thể.

Ví dụ:

~~~text
allowExport =
    roleAllows("report.export")
    AND subject.tenant_id == report.tenant_id
    AND context.device_trust == "MANAGED"
    AND context.risk_level != "HIGH"
    AND now < share.expires_at
~~~

Nếu cache key chỉ có subject/action/report nhưng không có device trust, risk và expiry, ALLOW cũ có thể được áp dụng trong context mới không an toàn.

Các hướng xử lý:

1. **Không cache** action có điều kiện khó mô tả hoặc quá biến động.
2. Dùng context fingerprint canonical có kiểm soát khi những thuộc tính ảnh hưởng quyền ổn định trong TTL.
3. Ràng buộc TTL bởi thời hạn ngắn nhất của step-up, grant, policy và session.
4. Khi thuộc tính phụ thuộc dịch vụ thời gian thực, dùng phiên bản/freshness token có thẩm quyền.
5. Giữ kiểm tra “bắt buộc hiện hành” ở PEP hoặc tại commit cho operation nhạy cảm.

Không nên ghi IP, risk score hoặc định danh thiết bị vào cache key/metric dưới dạng plaintext nếu không cần thiết.

## 16. Cache key và tài nguyên chưa resolve

Có những request nhận `documentId` nhưng resource thuộc tenant khác hoặc không tồn tại. Nếu cache key được xây bằng ID chưa kiểm chứng và L1 trả ALLOW trước khi resolve resource, kẻ tấn công có thể khai thác nhầm lẫn namespace, owner, tenant hoặc resource type.

Một cách an toàn:

~~~text
input documentId from client
  -> resolve document under verified tenant/scope
  -> acquire trusted resource id, tenant, authz revision
  -> derive key and evaluate rule
~~~

Tùy kiến trúc, để tối ưu hiệu năng có thể cache dữ kiện resolve resource với namespace/tenant/version đúng và giới hạn độ mới. Nhưng kết quả `ALLOW` chỉ được dùng khi chính xác tài nguyên có hiệu lực với ranh giới được bảo vệ. Một object mới được tạo lại với ID cũ hoặc chuyển tenant/owner phải làm cache trước đó không áp dụng.

Đối với nested route `/projects/:projectId/tasks/:taskId`, cần kiểm tra task thuộc đúng project đã xác minh. Không dùng ALLOW của project để thay thế quyền trên task có ACL riêng.

## 17. Tính nhất quán của dữ kiện trước khi cache

Một decision có thể sai ngay từ lúc tính nếu PIP đọc role từ replica bị trễ nhưng ACL từ source mới. Cache sẽ **khuếch đại** lỗi đó trong thời gian entry sống.

Các lựa chọn thiết kế:

- Đọc snapshot dữ kiện theo nguồn và mức nhất quán phù hợp yêu cầu action.
- Nếu policy/version có dependency, xác định rõ revision nào tạo thành một snapshot hợp lệ.
- Với multi-store, cân nhắc version vector, authz epoch tổng hợp hoặc conservative recheck.
- Nếu PIP không thể cung cấp facts hợp lệ, trả `ERROR/INDETERMINATE` thay vì cho phép.
- Ghi policy version, membership revision và resource authorization revision đi kèm decision để truy vết.
- Tránh cập nhật membership ở transaction này và tăng revision ở transaction khác; nếu crash giữa chừng, key có thể tiếp tục trỏ dữ kiện cũ.

Một cách cập nhật membership và revision trong cùng transaction:

~~~sql
BEGIN;

DELETE FROM tenant_user_roles
WHERE tenant_id = :verified_tenant_id
  AND user_id = :target_user_id
  AND role_id = :role_id;

-- Trong code thật, xác nhận số hàng ảnh hưởng và chính sách
-- tăng revision khi thay đổi thật sự xảy ra.
UPDATE tenant_memberships
SET authz_revision = authz_revision + 1
WHERE tenant_id = :verified_tenant_id
  AND user_id = :target_user_id;

INSERT INTO authz_outbox (
  event_id, event_type, tenant_id, subject_id, created_at
) VALUES (
  :event_id,
  'membership.authorization_changed',
  :verified_tenant_id,
  :target_user_id,
  CURRENT_TIMESTAMP
);

COMMIT;
~~~

SQL chỉ minh họa nguyên tắc nguyên tử. Một hệ thống thật phải kiểm tra người thực hiện có quyền sửa role, cập nhật đúng tenant, tránh race và xử lý commit conflict. Outbox phát event sau commit; event gửi tới node khác không thay thế yêu cầu authoritative revision.

## 18. Ví dụ TypeScript: một bộ nhớ đệm quyết định cục bộ

Pseudocode sau minh họa cách phân tách bước xác thực, đọc phiên bản quyền, tạo key và chỉ cache quyết định hợp lệ. Các service là abstractions do ứng dụng cung cấp, không phải một thư viện cụ thể.

~~~ts
type Decision = "ALLOW" | "DENY" | "ERROR";

type VerifiedRequestContext = {
  subjectId: string;
  verifiedTenantId: string;
  authenticated: true;
  sessionExpiresAtMs: number;
  contextFingerprint: string;
};

type AuthzSnapshot = {
  kind: "OK";
  membershipActive: boolean;
  membershipRevision: number;
  policyRevision: number;
  resourceRevision: number;
  facts: unknown;
  freshnessDeadlineMs: number;
};

type SnapshotResult = AuthzSnapshot | { kind: "UNAVAILABLE" };

type CacheEntry = {
  decision: "ALLOW" | "DENY";
  expiresAtMs: number;
};

const localDecisionCache = new Map<string, CacheEntry>();

function keyOf(parts: {
  tenant: string;
  subject: string;
  action: string;
  resourceType: string;
  resourceId: string;
  membershipRev: number;
  policyRev: number;
  resourceRev: number;
  context: string;
}): string {
  // Demo serialization; production nên dùng canonical encoding,
  // giới hạn độ dài, fingerprint/HMAC khi phù hợp và LRU bounded.
  return JSON.stringify(parts);
}

async function authorizeWithL1(
  ctx: VerifiedRequestContext,
  action: string,
  resourceId: string,
  nowMs: number
): Promise<Decision> {
  // PEP đã xác thực token và bảo đảm ctx thực sự đáng tin.
  // Không cache khi session hết hạn.
  if (!ctx.authenticated || nowMs >= ctx.sessionExpiresAtMs) {
    return "DENY";
  }

  const resource = await resourceRepo.findWithinTenant(
    resourceId,
    ctx.verifiedTenantId
  );
  if (!resource) return "DENY";

  // Nguồn snapshot phải đáp ứng consistency của action.
  const snapshot: SnapshotResult = await authzSource.readSnapshot({
    subjectId: ctx.subjectId,
    tenantId: ctx.verifiedTenantId,
    resourceId: resource.id,
    action
  });

  if (snapshot.kind === "UNAVAILABLE") return "ERROR";
  if (!snapshot.membershipActive) return "DENY";

  const key = keyOf({
    tenant: ctx.verifiedTenantId,
    subject: ctx.subjectId,
    action,
    resourceType: resource.type,
    resourceId: resource.id,
    membershipRev: snapshot.membershipRevision,
    policyRev: snapshot.policyRevision,
    resourceRev: snapshot.resourceRevision,
    context: ctx.contextFingerprint
  });

  const cached = localDecisionCache.get(key);
  if (cached && cached.expiresAtMs > nowMs) {
    return cached.decision;
  }

  const result: Decision = await policyEvaluator.evaluate({
    subjectId: ctx.subjectId,
    action,
    resource,
    context: ctx,
    verifiedFacts: snapshot.facts,
    policyVersion: snapshot.policyRevision
  });

  const deadlineMs = Math.min(
    nowMs + 3000,
    ctx.sessionExpiresAtMs,
    snapshot.freshnessDeadlineMs
  );

  if (
    (result === "ALLOW" || result === "DENY") &&
    deadlineMs > nowMs &&
    isCacheableAction(action)
  ) {
    localDecisionCache.set(key, {
      decision: result,
      expiresAtMs: deadlineMs
    });
  }

  return result;
}
~~~

Các điểm quan trọng:

1. Ví dụ giả định `VerifiedRequestContext` đã được thiết lập **sau khi verify credential**. Handler thật phải phân biệt lỗi xác thực (thường 401) với DENY do policy (403/404); giá trị `DENY` trong hàm này chỉ là quyết định nội bộ.
2. `readSnapshot` phải lấy đúng quyền hiện hành theo consistency cần thiết. Nếu nó chỉ đọc L1 thuộc tính cũ, quyết định vẫn có thể stale.
3. Local `Map` minh họa cơ chế, **không phù hợp production** khi không có giới hạn kích thước, eviction, metrics và invalidation.
4. `3 giây` chỉ là TTL giả định để minh họa, không phải khuyến nghị mặc định.
5. Nếu action nhạy cảm yêu cầu recheck tại commit, hàm này **không thay thế** bước đó.
6. Nếu token có mốc expiry sớm hơn session, hệ thống phải đưa deadline token vào giới hạn, hoặc verify token mỗi request trước khi gọi hàm.
7. Policy result ERROR không được ghi vào cache như ALLOW hoặc DENY; cache backend lỗi phải có đường xử lý an toàn.

Thiết kế production có thể dùng LRU bounded cache có TTL và thư viện concurrency-safe. Nếu runtime đa luồng, cần đảm bảo cập nhật, invalidation và check generation không có data race.

## 19. Eviction, giới hạn bộ nhớ và cold start

Local cache nhanh nhưng chiếm RAM của mỗi instance. Các vấn đề hiệu năng/vận hành:

- **Unbounded growth:** mỗi combination user/resource/action tạo entry mới, có thể khiến process hết bộ nhớ.
- **High cardinality:** mỗi request có IP/time/risk khác nhau tạo key mới, hit ratio thấp.
- **Cold start:** node mới/restart chưa có entry, PDP nhận nhiều request cùng lúc.
- **Thundering herd:** khi TTL hết hạn, nhiều request cùng gọi PDP cho cùng key.
- **Tenant hot spot:** một tenant gửi nhiều request có thể chiếm phần lớn cache của các tenant khác.
- **Garbage collection:** dữ liệu và key quá lớn làm tăng thời gian GC, p99 latency xấu đi.

Các biện pháp:

1. Cấu hình số entry/tổng dung lượng tối đa, ưu tiên LRU/size-aware eviction.
2. Dùng TTL ngắn và **không dùng TTL dài chỉ vì hit ratio tăng**.
3. Single-flight/request coalescing cho cùng key và generation, tránh nhiều PDP evaluation đồng thời.
4. Thêm jitter vừa phải cho expiry để tránh thác request cùng lúc.
5. Có giới hạn theo tenant hoặc quota hợp lý nếu tải không cân bằng.
6. Tránh lưu nguyên policy input, token hoặc object chứa dữ liệu cá nhân trong cache entry.
7. Chấp nhận miss khi node khởi động; không phục hồi decision ALLOW từ disk không kiểm chứng.

**Tối ưu hit ratio không quan trọng hơn ngăn stale ALLOW.** Khi cache bị đầy, evict một entry là an toàn nếu miss buộc phải đánh giá lại đúng cách.

## 20. Cache stampede, single-flight và timeout

Ví dụ 100 request giống nhau đến API-1 ngay khi ALLOW hết TTL. Nếu tất cả cùng gọi PDP, tải tăng đột biến dù cache vốn nhằm giảm tải.

Một cơ chế **single-flight** có thể gom nhiều request cho cùng cache key để chỉ một request tính, các request khác chờ quyết định. Tuy nhiên:

- Không nhóm những request khác subject, tenant, action, resource hoặc context.
- Không tiếp tục chờ vô hạn; đặt timeout và giới hạn số waiter.
- Nếu quyền thay đổi trong lúc đang tính, kết quả phải được gắn đúng revision/generation.
- Không cho một lỗi PDP bị cache vĩnh viễn và phục vụ như quyết định DENY.
- Chú ý cancellation: một request client rời đi không được khiến toàn bộ request hợp lệ bị hủy tùy tiện.
- Với action quan trọng, có thể bỏ qua single-flight hoặc phải kiểm tra lại quyền trước commit.

Stale-while-revalidate có thể hữu ích cho **dữ liệu công khai**, nhưng không tự an toàn cho **ALLOW** của quyết định phân quyền: trả ALLOW cũ trong lúc refresh có thể cấp lại quyền đã thu hồi. Không bật stale-while-revalidate cho authorization nếu không có policy chính thức bảo đảm giới hạn rủi ro được phép.

## 21. Negative caching và các kết quả không tồn tại

Cache `DENY` có thể giảm tải khi một user lặp lại yêu cầu không có quyền. Nhưng có hai trường hợp cần phân biệt:

1. Resource thật sự không tồn tại.
2. Resource tồn tại nhưng user không có quyền biết nó tồn tại.

Nếu hệ thống dùng 404 cho cả hai, không nên lưu `NOT_FOUND` ở key **chung cho mọi user** rồi làm lộ sự khác biệt hoặc từ chối nhầm người vừa được cấp quyền.

Ví dụ:

~~~text
An chưa có quyền doc-41 -> DENY được cache.
Admin chia sẻ doc-41 cho An -> grant revision tăng.
An đọc lại với key revision mới -> cần đánh giá lại, có thể ALLOW.
~~~

Nếu DENY cache thiếu grant/ACL revision, An có thể bị từ chối lâu sau khi được cấp quyền. Đây là lỗi nhất quán vận hành, và đôi khi ảnh hưởng quy trình nghiệp vụ.

Không cache một `PDP_UNAVAILABLE` thành `NOT_FOUND` rồi tưởng đối tượng thật sự không tồn tại. Các error states cần được giữ riêng, ghi metric/audit an toàn và retry phù hợp.

## 22. Decision cache không thay thế field filtering và data cache

Một ALLOW cho `employee.read` chưa chắc người dùng được xem `salary`, `bankAccount`, `managerNotes` hoặc `isAdmin`. Cần tách:

~~~text
canReadEmployee(subject, employee) -> ALLOW
canReadField(subject, employee, "salary") -> DENY
~~~

Nếu cache kết quả object-level ALLOW rồi serializer trả nguyên entity, lỗ hổng field-level authorization vẫn tồn tại.

Đối với response/data cache:

- Không dùng cache key theo URL đơn thuần cho response riêng tư của nhiều user.
- Tách tenant, subject, quyền field, policy/resource revision nếu nội dung phụ thuộc chúng.
- Sau role/ACL change, response cache có thể stale dù decision cache đã invalidated.
- List, search, count, facet, snippets và export phải lọc theo quyền **trước khi tính/hiển thị** dữ liệu dẫn xuất.
- Không dùng một ALLOW của `document.read` để cho phép `document.export` hay `document.delete`.

Với dữ liệu rất nhạy cảm, việc không cache response (ví dụ chính sách `no-store`) có thể đơn giản và an toàn hơn một chiến lược invalidate phân tán phức tạp. Cache quyết định và cache dữ liệu cần được review **độc lập**.

## 23. L1 và L2: mô hình kết hợp

Một số hệ thống dùng L1 local cache trước L2 Redis, rồi đến PDP:

~~~text
1. Authentication/verified context
2. Load authoritative revisions required by action
3. Lookup L1(key)
4. If miss -> lookup L2(key)
5. If miss -> evaluate PDP -> store L2/L1 if allowed
6. PEP executes only on valid ALLOW
~~~

Lợi ích: L1 tránh network hop Redis; L2 chia sẻ kết quả giữa các node. Nhưng mô hình này làm invalidation khó hơn:

- Xóa L2 không tự xóa L1.
- L1 có thể chứa entry sai dù L2 đã cập nhật.
- Cache L2 có thể bị trộn tenant do key thiếu scope.
- Consumer của từng node có thể bỏ lỡ event.
- Local time mỗi node có thể lệch, ảnh hưởng TTL/expiry.
- Nhân rộng L1 trên N instances có thể tăng tổng memory N lần.

Nếu cần bảo đảm revocation mạnh và đã phải gọi một nguồn revision có thẩm quyền mỗi request, hãy **đo lợi ích thực tế**: check một revision nhẹ hơn full PDP có thể vẫn đáng giá, nhưng đôi khi bỏ L1 và tối ưu policy/PIP lại đơn giản hơn.

## 24. Hiệu năng: nên đo gì?

Chỉ số về tốc độ:

| Chỉ số | Ý nghĩa |
| --- | --- |
| L1 hit ratio | Tỷ lệ lookup tìm được entry hợp lệ ở local cache |
| L2 hit ratio | Tỷ lệ lookup được giải quyết ở cache chia sẻ sau L1 miss |
| PDP call rate | Số lần evaluate thực sự trên giây |
| Authorization latency p50/p95/p99 | Độ trễ từ lúc bắt đầu kiểm tra quyền đến khi có kết quả |
| Invalidation latency | Thời gian từ commit quyền đến khi node không còn dùng revision cũ |
| Entry age at hit | Tuổi quyết định được tái sử dụng |
| Cache evictions | Số entry bị xóa vì đầy/TTL/revision |
| Memory footprint / GC pause | Tác động RAM và garbage collection |
| Stampede/concurrent misses | Số yêu cầu đồng thời tính lại cùng key |
| PDP error rate | Có thể cho thấy cache đang che lấp sự cố hoặc làm tải tăng khi miss |

Chỉ số **bảo mật và tính đúng đắn** quan trọng không kém:

- Có quyết định ALLOW được trả sau khi role/ACL bị revoke vượt SLA không?
- Có cross-tenant cache hit nào xảy ra không?
- Có lỗi thiếu trường revision hoặc policy version khi lấy cache không?
- Có event invalidation trễ/mất hoặc node chưa cập nhật không?
- Có action nhạy cảm được thực thi dựa duy nhất vào cached ALLOW không?
- Có audit record thiếu policy version, decision source hay dữ kiện scope không?

Không đưa raw user ID, token, resource ID hoặc policy chứa bí mật vào metric labels vì cardinality và privacy. Có thể dùng action category, decision outcome, tenant tier (nếu phù hợp) và trạng thái cache.

## 25. Benchmark local cache đúng cách

Một benchmark nên có ít nhất bốn trạng thái:

1. **No cache baseline:** PDP/PIP hiện tại, dữ liệu và policy thực tế.
2. **Warm local cache:** cùng nhóm request phù hợp, đã có entry hợp lệ.
3. **Cold/miss-heavy workload:** nhiều object/user/action khác nhau, L1 hit ratio thấp.
4. **Invalidation-heavy workload:** thay role/ACL/policy liên tục, nhiều cache miss và event.

Khi đo, giữ tương đương workload, số node, query profile, số tenant, phân phối quyền và policy complexity. Theo dõi p50, p95, p99 thay vì chỉ trung bình.

Một số câu hỏi:

- L1 có thực sự giúp khi PDP nằm cùng process?
- Nếu key chứa nhiều revision, hit ratio còn đủ cao không?
- Chi phí lấy revision mỗi request có lớn hơn chi phí PDP?
- Thêm RAM có làm p99 bị GC ảnh hưởng?
- Khi admin thu hồi hàng loạt role, số cache miss/PDP call có tăng đột biến không?
- Lưu `DENY` có cải thiện kết quả đáng kể hay chỉ tạo stale DENY sau khi grant mới?
- Khi broker mất kết nối, hành vi có vẫn đáp ứng revocation SLA không?

**Benchmark hiệu năng không thay thế kiểm thử phân quyền.** Một phương án cache chỉ được xem là thành công khi cải thiện latency/tải **và** giữ nguyên hành vi bảo mật mong đợi.

## 26. Audit và troubleshooting khi decision đến từ L1

Một quyết định cache hit không có nghĩa bỏ qua audit cần thiết. Với thao tác nhạy cảm, hệ thống vẫn cần khả năng truy vết ai làm gì, trên resource nào, theo policy nào và kết quả ra sao.

Ví dụ audit event nội bộ:

~~~json
{
  "event_type": "authorization.decision",
  "request_id": "req-711",
  "subject_ref": "user-pseudo-An",
  "tenant_ref": "tenant-Acme",
  "action": "document.read",
  "resource_ref": "document-pseudo-41",
  "decision": "ALLOW",
  "decision_source": "LOCAL_L1_CACHE",
  "policy_version": "v12",
  "membership_revision": 8,
  "resource_authz_revision": 3,
  "cache_entry_age_ms": 410,
  "outcome": "served"
}
~~~

Tần suất ghi audit phụ thuộc chính sách và mục đích; có thể cần event riêng cho mọi thao tác nhạy cảm hoặc sample telemetry hiệu năng cho action ít rủi ro. Nhưng **không được lược bỏ audit bắt buộc** chỉ vì kết quả lấy từ cache.

Đối với DENY do policy và ERROR do nguồn quyền, giữ hai mã lý do riêng. Nếu dùng 404 để che giấu sự tồn tại tài nguyên, response client có thể giống nhau, nhưng log nội bộ được phân quyền vẫn cần đủ thông tin điều tra.

Không log token thô, cookie, nội dung tài liệu hoặc full policy input nhạy cảm. Nếu entry cache có chứa dữ liệu nhạy cảm, quy trình dump heap/core dump cũng cần quyền và retention phù hợp.

## 27. Kiểm thử tính đúng đắn của local decision cache

Fixture tối thiểu:

~~~text
Tenant Acme:
  An   -> VIEWER, active
  Bình -> EDITOR, active
  doc-41  -> owner=An, classification=INTERNAL
  doc-42  -> owner=Bình, ACL đọc chỉ cho Bình
  doc-43  -> owner=Bình, ACL đọc cho An và Bình

Tenant Beta:
  Dung -> TENANT_ADMIN, active
  doc-51 -> owner=Dung

Infrastructure:
  API-1, API-2 có L1 riêng
  Redis L2 tùy chọn
  PDP/PIP có thể trả lỗi
  Event bus có thể delay, duplicate, out-of-order
~~~

Ma trận kiểm thử:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| An đọc doc-41 hai lần trên API-1 | Lần hai có thể L1 hit và vẫn đúng quyền |
| Bình gọi cùng action/ID của An | Không dùng ALLOW của An |
| An đọc doc-42 sau khi đọc doc-41 | Không dùng ALLOW của doc-41 |
| An đọc doc-43 được ACL chia sẻ | ALLOW nếu mọi điều kiện khác thỏa |
| An đọc doc-51 thuộc Beta | DENY, không cross-tenant |
| An dùng `document.read` trước, sau đó `document.delete` | Không tái dùng ALLOW cho action khác |
| Role của An bị revoke sau khi cache ALLOW | Request mới tuân revocation contract |
| ACL doc-43 bị thu hồi | Decision của revision cũ không cấp quyền |
| Policy v12 đổi sang v13 | Không dùng decision v12 cho rule v13 |
| Document chuyển DRAFT sang LOCKED | Decision update cũ không còn hợp lệ |
| Event v8 đến trước v7 | Consumer không làm lùi version |
| Consumer của API-2 offline | Không để stale ALLOW vượt freshness deadline |
| Evict xảy ra rồi request cũ trả ALLOW | Cache-fill race không hồi sinh quyền mới bị thu hồi |
| JWT của An hết hạn, L1 vẫn ALLOW | Bắt buộc từ chối credential, không bypass authentication |
| Session step-up hết hạn | Không dùng context fingerprint cũ để approve action nhạy cảm |
| PIP timeout | ERROR/fail closed; không tạo ALLOW từ fallback |
| PDP timeout khi cache miss | Không trả stale ALLOW ngoài policy |
| L1 cache full | Evict an toàn, miss đánh giá lại |
| Nhiều request cache miss cùng key | Single-flight đúng scope và không gây deadlock |
| HR response đã cache, viewer cùng URL | Không dùng response/data cache sai quyền |
| Role được cấp mới nhưng DENY cũ còn cache | Fresh revision dẫn tới đánh giá lại và ALLOW khi đủ quyền |
| Nested project/task không khớp quan hệ | Không cấp quyền dựa trên parent ID khác |
| Batch/export có item tenant khác | Không lộ/tác động item bị cấm |
| Action payment/role.grant ngay lúc revoke | Kiểm tra lại tại commit theo yêu cầu |
| Node vừa restart không có event history | Vẫn đọc version/nguồn tin cậy đúng |
| Cache backend hoặc invalidation pipeline lỗi | Không fail open; ghi metric/audit phù hợp |

## 28. Test race và tính nhất quán với controlled clock

Một test hữu ích có thể mô phỏng:

~~~text
1. Seed user-An có quyền doc-41, membership revision=7.
2. Request R1 đọc revision=7 rồi tạm dừng trước khi ghi cache.
3. Admin thu hồi quyền: DB commit revision=8.
4. Truyền event invalidate v8 đến API-1.
5. Cho R1 hoàn tất và cố ghi ALLOW(m7).
6. Request R2 bắt đầu sau commit; phải lấy revision=8.
7. Assert R2 không dùng ALLOW(m7), kết quả đúng theo policy.
8. Với action nhạy cảm, assert transaction không commit trái quyền.
~~~

Các đặc tính khác cần kiểm tra:

- Mốc chính xác tại TTL expiry: `now >= expiresAt` là miss.
- Clock skew giữa API-1 và API-2, mốc token/session/grant expiry.
- L1 eviction khi cache đạt capacity và không có memory leak.
- Race `get(key)`, `invalidate(key)`, `set(key)`, tránh overwrite generation mới.
- Đảo thứ tự event theo subject/tenant và trùng event.
- Failover/rolling deploy nhiều phiên bản policy; quyết định ghi đúng policy version của engine.
- Phiên bản role thay đổi hàng loạt, không bỏ sót người dùng đã kế thừa role mapping.
- Tăng tài nguyên trong cùng tenant và multi-tenant ID collision.

**Đừng chỉ assert** hàm `cache.invalidate` đã được gọi. Phải gọi API thật hoặc mô phỏng sát luồng PEP/PDP, rồi chứng minh dữ liệu không lộ và side effect không xảy ra.

## 29. Bài tập thực hành: tự xây L1 cache có giới hạn bảo mật

Thiết kế API:

~~~text
GET    /documents/:id
PATCH  /documents/:id
POST   /documents/:id/export

Roles: VIEWER, EDITOR
Tenants: Acme, Beta
Resource attributes: owner, ACL, classification, state
Policy: default deny
~~~

Yêu cầu:

1. Viết `authorize(subject, action, resource, context)` cho read/update/export; tenant luôn là điều kiện bắt buộc.
2. Chọn những decision nào có thể cache tại L1 và những action nào bắt buộc kiểm tra trực tiếp.
3. Thiết kế key gồm subject, tenant, action, resource ID/type, policy/membership/ACL revision và ngữ cảnh thích hợp.
4. Dùng bounded TTL/LRU và không cache ERROR; phân biệt ALLOW với DENY.
5. Trong transaction đổi role hoặc ACL, tăng revision nguyên tử và ghi outbox.
6. Thiết kế invalidation cho **mọi API instance**, không chỉ một consumer trong shared competing group.
7. Kiểm tra access token/session trước lookup; giới hạn TTL theo expiry của credential và grant.
8. Viết test race khi cache fill ALLOW của revision cũ đến sau khi revoke.
9. Viết benchmark no-cache/cold-cache/warm-cache và đo p95/p99, PDP call rate, memory, event lag.
10. Kiểm thử cross-tenant, stale DENY sau grant, field-level response, search/export và side effect trên action nhạy cảm.

### Checklist trước khi triển khai

- L1 có được hiểu là cache của **một process**, không phải trạng thái toàn cluster?
- Cache key có bao phủ toàn bộ dependency làm thay đổi quyết định?
- Subject/tenant/resource và version được xác minh ở server?
- Đã xác định revocation consistency và hành động nào không được dùng ALLOW stale?
- TTL có bị chặn bởi token/session/grant/ABAC expiry?
- Có xử lý event duplicate, missing, out-of-order, consumer offline và node mới?
- Có chống cache-fill race, request concurrency và thundering herd?
- Cache có bounded memory và eviction không làm giảm tính đúng đắn?
- PDP/PIP lỗi có trả ERROR và fail closed thay vì fallback ALLOW?
- Có bảo đảm cached ALLOW không bỏ qua field filtering, search trimming hay object authorization?
- Audit và metrics có ghi policy version, decision source, invalidation lag mà không lộ token?
- Negative integration tests có chứng minh không cross-tenant và không commit trái quyền?

**Ghi nhớ:** **Local decision cache tăng tốc một quyết định đã từng được tính, không trao quyền mới.** L1 chỉ an toàn khi key biểu diễn đúng **subject – action – resource – context**, mọi phiên bản policy/role/ACL liên quan được cập nhật theo mức nhất quán cần thiết, credential còn hợp lệ và PEP chỉ thực thi trên ALLOW đáng tin cậy. TTL, LRU và broadcast invalidation là công cụ hiệu năng; chúng không thay thế nguồn quyền có thẩm quyền, fail closed, kiểm toán và kiểm thử thu hồi quyền.
