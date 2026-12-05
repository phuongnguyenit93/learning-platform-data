# Cache quyền truy cập và yêu cầu thu hồi quyền kịp thời

> **Chương:** Thiết kế nghiệp vụ  
> **Module:** `DATA_CACHING`

## 1. Vì sao cache quyết định phân quyền khó hơn cache thông tin sản phẩm?

Một hệ thống quản lý tài liệu có người dùng An được quyền xem tài liệu `D42`. Backend kiểm tra quyền qua một dịch vụ chính sách hoặc các bảng quan hệ user–role–group–resource. Vì phép kiểm tra diễn ra trên hầu hết request, nhóm phát triển đặt một cache:

```text
authorization:tenantA:An:D42:READ -> ALLOW
TTL = 5 phút
```

Lúc 10:00:00, quản trị viên **thu hồi** quyền `READ` của An. Dữ liệu quyền trong database được commit lúc 10:00:01, nhưng một JVM vẫn giữ `ALLOW` trong Caffeine đến 10:04:30. Nếu API tiếp tục tin vào entry đó, An có thể đọc nội dung sau khi quyền bị thu hồi.

Tính năng cache đã làm request nhanh hơn, nhưng **làm sai hợp đồng bảo mật**. Với dữ liệu sản phẩm công khai, stale vài chục giây có thể chấp nhận được; với quyền truy cập tài liệu nội bộ, thanh toán, xuất dữ liệu cá nhân hoặc thao tác quản trị, một `ALLOW` stale có thể là sự cố nghiêm trọng.

Vì vậy cache quyền truy cập là bài toán **freshness của quyết định an ninh**, không chỉ bài toán hit rate.

Trong module **DATA_CACHING**, chúng ta thiết kế cache để giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Các khái niệm cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán, Caffeine, Redis và Spring Cache đều liên quan; nhưng **không có cơ chế cache chung nào tự bảo đảm quyền được thu hồi kịp thời**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **cache dữ liệu**, **cache sự kiện/quy tắc quyền** và **cache quyết định `ALLOW`/`DENY`**.
2. Liệt kê đầy đủ các yếu tố tạo nên một quyết định quyền: principal, tenant, resource, action, session, role/group, thuộc tính và policy version.
3. Đặt **mốc hiệu lực và thời hạn tối đa cho thu hồi quyền**, thay vì nói chung chung “invalidation nhanh”.
4. Giải thích vì sao TTL ngắn và Redis Pub/Sub **không** tự bảo đảm thu hồi tức thời ở nhiều JVM.
5. Thiết kế version/epoch trong cache key hoặc kiểm tra tại nguồn để tránh `ALLOW` stale.
6. Nhận diện race giữa revoke, cache loader và cache put.
7. Chọn fail-open/fail-closed theo mức độ nhạy cảm, không biến lỗi Redis thành bypass phân quyền.
8. Áp dụng Caffeine/Redis/Spring Security đúng ranh giới thực thi.
9. Kiểm thử concurrency, mất event, network partition, JWT/session revocation và quan sát độ trễ thu hồi.

## 2. Phân quyền là một quyết định, không phải một giá trị đơn giản

Mô hình logic:

```text
decision = authorize(
    subject,
    tenant,
    resource,
    action,
    attributes,
    policy_state,
    environment
)

decision ∈ {ALLOW, DENY}
```

Đây là mô hình hai trạng thái **khi đã có đủ bằng chứng để quyết định**. Trong vận hành thực tế cần phân biệt cả `ERROR`/`INDETERMINATE`, ví dụ không thể tải policy, Redis timeout hoặc thiếu thuộc tính. **Không tự biến ERROR thành ALLOW.**

### 2.1. Các yếu tố thường ảnh hưởng quyết định

| Yếu tố | Ví dụ | Nếu thiếu trong cache key hoặc invalidation |
| --- | --- | --- |
| Subject/principal | `user-123` | User B nhận nhầm quyết định của user A |
| Tenant/organization | `tenant-A` | Quyền giữa các tenant bị trộn |
| Resource type và ID | `document:D42` | ALLOW cho D42 bị áp vào D43 |
| Action | `READ`, `EDIT`, `DELETE` | Quyền xem biến thành quyền sửa |
| Role/group membership | `finance-reviewers` | User rời group vẫn được ALLOW |
| Resource ACL/owner | Chủ tài liệu thay đổi | ALLOW cũ tồn tại sau chuyển sở hữu |
| Policy/rule version | `policy-v19` | Triển khai rule mới nhưng vẫn dùng quyết định cũ |
| Session/token state | Session bị logout hoặc token bị revoke | Người dùng vẫn có quyền qua token cũ |
| Thuộc tính môi trường | Thời gian, IP, thiết bị, mức rủi ro | Quyết định theo ngữ cảnh bị áp sai |
| Data/version | Hồ sơ đã khóa, invoice đã chốt | Quyết định trên trạng thái cũ |

**Cache key tốt không chỉ có `userId` và `resourceId`.** Nhưng đưa toàn bộ context tùy ý vào key sẽ tạo cardinality lớn, khó invalidation và không bảo đảm đúng nếu context được chuẩn hóa sai. Với thuộc tính biến động nhanh, thường nên **bypass decision cache** hoặc cache các facts ổn định hơn.

### 2.2. RBAC, ABAC và ReBAC có rủi ro cache khác nhau

- **RBAC** (*role-based*): user có role, role được cấp action. Thu hồi role hoặc user rời group có thể ảnh hưởng nhiều resources.
- **ABAC** (*attribute-based*): quyết định phụ thuộc thuộc tính user/resource/môi trường, ví dụ `ownerId`, `classification`, IP, thời điểm, device posture. Một thay đổi thuộc tính có thể làm invalidation theo key rất khó.
- **ReBAC** (*relationship-based*): quyền đến từ quan hệ như user là thành viên project, project thuộc folder, folder chứa document. Thu hồi một cạnh quan hệ có thể làm nhiều quyết định cũ mất hiệu lực.

Không có chiến lược TTL hay evict-by-resource đơn nhất đủ cho mọi mô hình. **Phạm vi thay đổi của chính sách** quyết định phạm vi invalidation/revision.

## 3. Phân biệt ba lớp cache

```mermaid
flowchart TD
    R[Request: subject, resource, action] --> PEP[Điểm kiểm soát truy cập PEP]
    PEP --> DC{Decision cache}
    DC -- ALLOW hợp lệ --> B[Business operation]
    DC -- Không có decision đáng tin --> PDP[PDP / Policy engine]
    PDP --> FACTS[Role, group, ACL, policy facts]
    FACTS --> FC{Facts cache}
    FC -- Miss hoặc version không đạt --> SRC[(Nguồn quyền có thẩm quyền)]
    SRC --> FACTS
    PDP --> DC
    DC -- DENY --> X[403 hoặc 404 theo API contract]
    B --> DATA[Data cache Caffeine / Redis]
    DATA --> DB[(Nguồn dữ liệu nghiệp vụ)]
```

### 3.1. Cache dữ liệu nghiệp vụ

`productViews:P42` hoặc `documentBody:D42` chứa DTO/body. Cache này giảm chi phí đọc nội dung, **không quyết định ai được phép đọc**. Một API được bảo vệ phải thực hiện authorization phù hợp ngay cả khi body hit Redis/Caffeine.

### 3.2. Cache các facts/quy tắc quyền

Ví dụ:

```text
memberOf:tenantA:user123 -> [editors,finance]
resourceAcl:tenantA:D42 -> ACL revision 51
policy:tenantA -> policy revision 19
```

Cache facts có thể giúp PDP tính nhanh decision, nhưng facts vẫn phải mới đúng hợp đồng. Một group membership stale có thể tiếp tục tạo ra `ALLOW` ngay cả khi decision cache không dùng.

### 3.3. Cache quyết định

```text
decision:tenantA:user123:document:D42:READ -> ALLOW
```

Đây là lớp nguy hiểm khi thu hồi quyền, vì nó bỏ qua cả việc tính lại các facts. Cache quyết định cần **key scope, revision, expiry, bypass và kiểm tra lỗi** nghiêm ngặt hơn cache body thông thường.

### 3.4. Không cache exception như một quyết định

```text
Policy DB timeout     ≠ DENY theo nghĩa nghiệp vụ
Redis GET timeout     ≠ ALLOW
Missing attribute     ≠ ALLOW
Resource not found    ≠ Permission denied một cách mặc định
```

Hệ thống có thể **trả DENY cho caller để an toàn** khi không xác định được, nhưng metric/log phải ghi `INDETERMINATE/ERROR` thay vì giả rằng policy engine đã xác nhận user không có quyền. Việc phân biệt này rất quan trọng khi điều tra sự cố và phục hồi.

## 4. Định nghĩa “thu hồi kịp thời” bằng một hợp đồng đo được

“Thu hồi ngay” chưa đủ rõ về mặt kỹ thuật. Cần xác định:

1. **Điểm bắt đầu hiệu lực:** thời điểm quản trị viên bấm nút, thời điểm policy DB commit hay thời điểm authorization service xác nhận?
2. **Phạm vi:** không cho bắt đầu request mới, không cho tiếp tục download đang mở, hay hủy cả tác vụ đã chạy?
3. **Deadline:** tối đa 1 giây, 5 giây hay chấp nhận hết TTL?
4. **Tính chất:** yêu cầu cứng cho mọi request, hay SLO p99 với một ngân sách vi phạm?
5. **Khi hệ thống lỗi:** có được tiếp tục dùng ALLOW cũ không?
6. **Phạm vi địa lý:** một JVM, một vùng triển khai hay mọi region/DC?

### 4.1. Bốn mức hợp đồng minh họa

| Mức | Hợp đồng ví dụ | Thiết kế điển hình |
| --- | --- | --- |
| Eventual/không nhạy cảm | Quyền mới được áp dụng trong tối đa 60 giây khi hệ thống khỏe | TTL ngắn + event invalidation, đo p99 |
| Thu hồi nhanh có SLO | p99 request sau commit từ chối trong 2 giây | Durable event + ack/observability + version/bounded fallback |
| Không cấp ALLOW sau mốc revoke cho request **mới bắt đầu** | Từ thời điểm commit, mọi quyết định mới phải xác nhận revision mới | Authoritative/linearizable gate hoặc fencing; không dựa thuần TTL |
| Không cho thao tác **hoàn tất** sau revoke | Điều kiện tại thời điểm tác vụ có side effect/commit | Serialize quyền với operation ở nguồn; transaction/lock/version constraints |

Đây là **ví dụ phân loại**, không phải SLA phổ quát. Quyền đọc tài liệu bình thường và quyền chuyển tiền có thể cần hai hợp đồng khác nhau.

### 4.2. Cẩn thận với thời điểm bắt đầu và hoàn tất request

```text
10:00:00.000  Request A bắt đầu và kiểm tra ALLOW v7
10:00:00.100  Admin commit REVOKE v8
10:00:00.300  Request A hoàn tất đọc/ghi
```

Nếu hợp đồng chỉ nói **requests bắt đầu sau commit** phải bị từ chối, A có thể vẫn hợp lệ. Nếu hợp đồng là **không side effect nào được commit sau revoke**, cần kiểm tra quyền gần điểm commit và serialization/fencing thích hợp. **Một lần cache lookup ở đầu request không thể tự bảo đảm yêu cầu thứ hai.**

### 4.3. Độ trễ thu hồi end-to-end

Đối với cơ chế event invalidation:

\[
D_{\text{revoke}} =
D_{\text{commit→publish}} +
D_{\text{delivery}} +
D_{\text{apply}} +
D_{\text{inflight}}
\]

Các thành phần có thể chồng lấn theo implementation; đây là mô hình ngân sách để tìm điểm trễ, không phải đẳng thức đo cho mọi đường đi. Nếu một event **mất hẳn**, `D_delivery` có thể không hữu hạn. Pub/Sub best-effort và TTL dài không thể tạo **bảo đảm tuyệt đối** theo mô hình này.

Hãy báo cáo cả **p50, p95, p99 và số vi phạm deadline**; nếu đây là security invariant cứng thì cần một cơ chế xác nhận tại nguồn, không chỉ dashboard p99 đẹp.

## 5. TTL ngắn có giải quyết revoke không?

Giả sử `ALLOW` được cache bằng `expireAfterWrite(30s)`.

```text
t=00s  Cache ALLOW cho user123, D42, READ
t=01s  DB commit revoke
t=02s  Request hit ALLOW cũ
...
t=30s  Cache entry hết hạn theo policy
```

Trong điều kiện expiry hoạt động như dự tính, **cửa sổ ALLOW stale** có thể gần bằng TTL còn lại sau commit. TTL 30 giây **không đáp ứng** hợp đồng “không ALLOW sau commit”.

### 5.1. Công thức biên xấp xỉ

Với `TTL = T` và một entry được tạo ngay trước revoke:

\[
W_{\text{stale}} \lesssim T
\]

Đây là **biên gần đúng** khi TTL không bị refresh/extend, không có stale-on-error và không có bug key/version. Nếu một refresh gia hạn TTL cho ALLOW cũ sau revoke, cửa sổ có thể dài hơn. Nếu cần một guarantee cứng, phải chứng minh mọi đường đọc tuân theo policy, kể cả network partition và in-flight work.

### 5.2. `expireAfterAccess` nguy hiểm nếu quyền đã thu hồi

Nếu mỗi lần hit làm mới expiry (`expireAfterAccess`), một entry ALLOW liên tục được truy cập có thể sống rất lâu khi hệ thống không invalidate. Với quyền nhạy cảm, **đừng lấy idle TTL làm biên revocation**. Dùng hard expiry/version/authoritative verification.

### 5.3. TTL không thay thế invalidation

Với SLA eventual, TTL là **fallback khi event thất bại**. Với SLA mạnh, TTL chỉ giảm chi phí và thời gian stale trong những chế độ nhất định; authorization vẫn cần gate có tính đúng đắn phù hợp.

### 5.4. TTL âm cũng có rủi ro

`DENY` được cache có thể giữ người dùng mất quyền sau khi quyền đã được cấp lại. Điều này thường là vấn đề availability/UX hơn là rò dữ liệu, nhưng có thể ảnh hưởng quy trình khẩn cấp. Policy version và invalidation cũng phải bao phủ cả **grant lẫn revoke**.

## 6. Thiết kế cache key: tránh va chạm và thiếu phạm vi

Sai:

```java
@Cacheable(cacheNames = "permissions", key = "#p0")
public boolean canRead(String resourceId) {
    // Quyết định thực tế còn phụ thuộc vào người đang đăng nhập.
    return currentUserCanRead(resourceId);
}
```

Key chỉ có `resourceId` khiến quyết định của user A có thể được trả cho user B. Thậm chí nếu sửa thành `userId + ':' + resourceId`, vẫn thiếu **action, tenant và mọi yếu tố điều kiện**.

### 6.1. Key scope tối thiểu thường dùng

```text
authorization-decision:v4:
tenantId:
subjectId:
resourceType:
resourceId:
action:
policyRevision:
membershipRevision:
resourceAclRevision:
credentialEpoch:
contextFingerprint
```

Đây là **schema logic**. Không nhất thiết nối các trường thành một string thủ công trong production; có thể dùng một immutable key record và serializer có canonical encoding.

### 6.2. Khóa phải phản ánh representation của chính sách

Ví dụ `canView(D42)` phụ thuộc thêm:

- User đã xác thực bằng MFA chưa?
- User có role finance đang hiệu lực không?
- Resource được gắn nhãn `confidential` không?
- Tenant policy đang ở revision nào?
- Access token/session đã bị vô hiệu hóa chưa?
- Có restriction theo IP, device hoặc thời gian không?

Nếu những yếu tố đó thay đổi giữa requests, **cache decision chỉ theo ID là không an toàn**. Có thể không đưa IP thô vào key (cardinality/PII cao) mà chọn **bypass cache** cho policy dựa vào environment động.

### 6.3. Key scope không thay thế authorization

Thêm tenant vào Redis key giúp tránh cache collision, nhưng **không xác thực tenant/user**, không ngăn ứng dụng dùng một tenant ID do caller tự khai gian. Quyết định subject/tenant phải lấy từ **trusted authentication context** và kiểm tra quyền với resource thực.

### 6.4. Những yêu cầu kỹ thuật

- Sử dụng canonical representation, escaping/length-prefix để tránh collision khi ID chứa dấu phân cách.
- Gắn schema version để hỗ trợ rollout.
- Không đưa access token, password, raw claims, PII nhạy cảm vào log/metrics/cache keys nếu có thể tránh.
- Với multi-tenant, xác định rõ `tenantId` nào có thẩm quyền và có thể quản trị policy của resource.
- Limit high-cardinality keys bằng admission/budget để tránh attackers tạo vô số combinations.

## 7. Chọn cache những gì: facts hay decisions?

| Đặc tính | Cache ACL/role facts | Cache `ALLOW`/`DENY` decision |
| --- | --- | --- |
| Giá trị | Role memberships, ACL records, policy versions | Kết quả kiểm tra cụ thể |
| Số lượng keys | Theo subject/resource/fact | Tích số subject × resource × action × context |
| Invalidation khi revoke | Facts liên quan phải được làm mới | Mọi decisions bị ảnh hưởng phải mất hiệu lực |
| Chi phí tính lại | PDP còn phải evaluate | Hit nhanh nhất |
| Nguy cơ sai | Facts stale có thể tạo ALLOW sai | ALLOW stale được trả trực tiếp |
| Khi thích hợp | Facts chậm nhưng revision đáng tin | Policy ổn định, scope rõ, revoke được kiểm soát |

Trong nhiều hệ thống, cách an toàn/hiệu quả là **cache một số facts ổn định** và dùng policy engine đánh giá lại trên một **revision được xác thực**. Nếu policy thuộc loại security-critical với dữ liệu động, **không cache ALLOW** hoặc chỉ cache sau một authoritative check mỗi lần.

### 7.1. Vì sao không nên cache toàn bộ user-role graph?

Một user thuộc group A; group A thuộc group B; role B cho quyền đọc tất cả documents trong project. Khi user rời group A, có thể ảnh hưởng hàng nghìn decisions. Nếu cache lưu mọi path resolved và mọi decisions, invalidation không đơn giản là xóa `permissions:userId`.

Đối với ReBAC, thường cần **revision theo đồ thị/group hierarchy** hoặc giới hạn phạm vi cache, và test thay đổi một cạnh làm mất những ALLOW nào.

### 7.2. Deny-by-default không phải cache `DENY` mãi mãi

Policy engine nên từ chối khi không đủ thông tin để cho phép trong hệ thống nhạy cảm. Nhưng **cache `DENY`** lâu là một lựa chọn riêng, có thể chặn grant vừa cấp. Phân biệt **quyết định trên facts đầy đủ**, **exception**, và **not-yet-propagated grant** khi đặt TTL.

## 8. Hai chiến lược thiết kế thực tế

### 8.1. Chiến lược A: TTL + invalidation, chấp nhận bounded eventual consistency

Phù hợp khi nghiệp vụ cho phép một cửa sổ stale cụ thể:

```text
1. User yêu cầu READ D42
2. Spring / Caffeine / Redis lookup decision
3. Nếu hit còn TTL → dùng decision
4. Nếu miss → PDP tính lại từ facts/source
5. Khi policy đổi → event invalidation tới các caches
6. Nếu miss event → hard TTL cuối cùng làm entry hết hiệu lực
```

Điểm mạnh: latency thấp khi hit và giảm QPS PDP. Điểm yếu: **không thể bảo đảm revoke tức thời** trong trường hợp event chậm/mất, partition hoặc cached ALLOW còn TTL.

**Tài liệu và API phải công bố cửa sổ consistency chấp nhận được**; không mô tả hệ thống này là “ngay lập tức thu hồi” nếu không có enforcement khác.

### 8.2. Chiến lược B: verified revision/epoch trước khi dùng cached ALLOW

Mỗi thay đổi quyền tăng một revision phù hợp, và mọi quyết định ALLOW chỉ được dùng khi gắn với một **revision đã được xác thực từ nguồn có thẩm quyền**:

```text
1. Request → verify trusted identity/session
2. Đọc revision/authorization snapshot đáng tin
3. Cache lookup key chứa revision đó
4. Hit đúng revision → có thể dùng decision
5. Miss → PDP evaluate dựa trên snapshot phù hợp
6. Revocation commit tăng revision → key cũ không còn được chọn
```

Ưu điểm: không cần enumerate mọi decision keys để xóa sau revoke nếu **revision mới được đọc đáng tin**. Nhược điểm: mỗi request có thể cần một remote/authoritative read hoặc một **cơ chế revision lease** với freshness contract.

**Cảnh báo:** verified revision ở đầu request vẫn có race:

```text
t1: Request đọc revision v7
t2: Admin commit revoke v8
t3: Request dùng ALLOW cache ở key v7
```

Để đạt guarantee **không thao tác nào hoàn tất sau revoke**, phải serialize/verify quyền tại điểm thực thi hoặc commit nghiệp vụ. Một lần kiểm tra revision trước cache hit không tự đóng **TOCTOU** (*time-of-check to time-of-use*) window.

## 9. Version và epoch: thiết kế theo nguồn thay đổi

Một policy không có duy nhất một loại revision. Ví dụ:

```text
tenantPolicyRevision(tenantA)       = 19
subjectMembershipRevision(user123) = 72
resourceAclRevision(D42)           = 51
credentialEpoch(session-s7)        = 4
```

Nếu admin:

- Thay rule chung cho tenant → tăng `tenantPolicyRevision`.
- Thu hồi membership của user → tăng `subjectMembershipRevision`.
- Xóa một ACL trên tài liệu → tăng `resourceAclRevision`.
- Logout/revoke session → tăng `credentialEpoch` hoặc chặn `jti` ở nguồn online.

Khi cache key bao gồm các revision thực sự ảnh hưởng quyết định, một sự thay đổi có thể làm **key cũ không còn được tra tới**, dù entry vật lý vẫn sống cho tới TTL/eviction.

### 9.1. Chọn phạm vi revision: coarse hay fine-grained?

| Phạm vi revision | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Toàn deployment | Đơn giản, dễ chứng minh cache generations đổi | Mỗi revoke làm mọi decisions miss, stampede lớn |
| Mỗi tenant | Giảm phạm vi so với global | Một thay đổi user có thể làm cả tenant lạnh cache |
| Mỗi user | Hợp với membership/role của user | Không phủ ACL/resource hay policy chung |
| Mỗi resource | Hợp với owner/ACL của resource | Không phủ group membership của user |
| Vector nhiều revisions | Tách chính xác nguồn biến đổi | Key dài, nhiều remote reads, version coherence phức tạp |

**Một revision của resource không đủ cho revoke membership của user.** Ngược lại, chỉ user revision không đủ khi admin đổi policy của cả tenant hoặc thu hồi ACL trên D42.

### 9.2. Mốc revision phải bền vững, đơn điệu

Nếu `revision` giảm từ 72 về 1 sau failover, old cache entries có thể vô tình được dùng lại khi key generation trùng. Nguồn revision cần:

- Monotonic progression theo scope.
- Quy tắc xử lý restart/failover/replay.
- Không reset/collision khi migrate Redis hoặc DB.
- Kiểm soát quyền ghi và tính toàn vẹn.
- Tránh reuse key version cho các semantics chính sách khác nhau.

Một UUID generation token cũng có thể dùng để tránh trùng, nhưng cần phát hành/đọc nhất quán và giải thích ordering khi xử lý event cũ.

### 9.3. Revision phải được đọc ở cấp độ tin cậy tương xứng

Nếu app cache `tenantPolicyRevision=19` trong Caffeine 5 phút nhưng DB đã lên 20, một key chứa revision cũng **không giúp gì**: app vẫn tra key 19. “Cache key có version” không đủ nếu version được lấy từ nguồn stale.

Có thể dùng:

- Authoritative read mỗi quyết định cho mức an toàn cao.
- Lease được ràng buộc thời hạn/thỏa thuận stale max cho mức eventual.
- Redis primary với consistency/failure policy đã được thẩm định.
- Gate trong transaction của nguồn tài nguyên cho hoạt động cần serialization mạnh.

Không nói “Redis mạnh hơn Caffeine nên luôn đủ”: Redis replica lag, network partitions và DB–Redis dual-write races vẫn tồn tại.

## 10. Quy trình revoke có transaction và sự kiện bền vững

Một revoke an toàn cần **bản ghi nguồn có thẩm quyền**:

```mermaid
sequenceDiagram
    participant A as Admin
    participant S as Permission service
    participant DB as Policy DB / transaction
    participant OB as Outbox relay
    participant BUS as Durable event bus
    participant L1 as Caffeine L1 các JVM
    participant L2 as Redis L2
    A->>S: Revoke user123 READ D42
    S->>DB: BEGIN; delete ACL; increment revision; insert outbox
    DB-->>S: COMMIT revision 52
    S-->>A: Revoke committed
    DB->>OB: Outbox entry available
    OB->>BUS: Publish revoke revision 52
    BUS->>L1: Invalidate / advance revision
    BUS->>L2: Invalidate / advance revision
    Note over L1,L2: Event hữu ích nhưng có thể đến trễ
    Note over S,DB: Authoritative revision gate mới ràng buộc quyết định mạnh
```

Đưa **ACL update, revision bump, outbox record** vào cùng một database transaction giúp tránh trường hợp DB commit quyền mới nhưng không có bản ghi sự kiện để replay sau crash.

### 10.1. Service revoke minh họa

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PermissionAdministrationService {
    private final AccessGrantRepository grants;
    private final AccessRevisionRepository revisions;
    private final AccessOutboxRepository outbox;

    public PermissionAdministrationService(
            AccessGrantRepository grants,
            AccessRevisionRepository revisions,
            AccessOutboxRepository outbox) {
        this.grants = grants;
        this.revisions = revisions;
        this.outbox = outbox;
    }

    @Transactional
    public long revokeRead(
            String tenantId, String subjectId, String documentId) {

        // Repositories ở đây là abstraction của ứng dụng:
        // các thao tác phải thuộc cùng database transaction.
        grants.removeReadGrant(tenantId, subjectId, documentId);
        long revision =
            revisions.incrementDocumentAclRevision(tenantId, documentId);
        outbox.insertRevocation(
            tenantId, subjectId, documentId, "READ", revision);
        return revision;  // Transaction commit sau khi method kết thúc.
    }
}
```

Các repository và methods trong ví dụ **không phải API sẵn có của Spring**. `incrementDocumentAclRevision` cần atomic update/locking ở database để hai admin đồng thời không mất revision; có thể dùng `UPDATE ... SET version = version + 1 RETURNING version` với DB hỗ trợ.

**Trả revision từ method chưa đồng nghĩa downstream đã xử lý sự kiện.** Transaction interceptor còn phải commit thành công, outbox relay có thể publish sau đó. Nếu API trả `200` cho admin nghĩa là “không request nào còn được ALLOW”, hệ thống phải có gate đồng bộ đủ mạnh hoặc đợi các acknowledgement có contract; **một outbox bất đồng bộ không tự tạo cam kết tức thời**.

### 10.2. Không dual-write DB và Redis như một transaction giả

Sai về mặt bảo đảm:

```text
UPDATE database ACL
SET Redis permission cache = DENY
Trả 200
```

Process có thể crash sau DB commit trước Redis write. Hoặc Redis write thành công nhưng DB rollback. Không có distributed transaction được chứng minh chỉ từ hai lệnh liên tiếp.

Giải pháp:

- DB là source-of-truth và chứa revision/transactional outbox.
- Event propagation giúp giảm latency nhưng có retry và dedup.
- Khi cần quyết định mạnh, kiểm tra authoritative revision/gate, không chờ event.
- Giám sát outbox backlog và reconciliation giữa cache revisions và nguồn.

### 10.3. Event phải idempotent và chống đảo thứ tự

```text
Revoke event revision 52 đến trước
Grant/older event revision 51 đến sau
```

Nếu consumer mù quáng ghi revision 51 lên local store, nó có thể khiến stale ALLOW quay lại. Consumer nên xử lý **monotonic max/update-if-newer** cho từng scope và idempotency key; với Redis cần **atomic compare-and-set** (Lua/transaction/conditional logic phù hợp) thay vì `GET rồi SET` dễ race.

Sự kiện có thể chứa `tenantId, resourceId, revision, eventId, eventType` và metadata tối thiểu cần để invalidation, không nhúng token, dữ liệu nhạy cảm hoặc toàn bộ ACL nếu không thực sự cần.

## 11. Races: revoke và loader không xảy ra theo một thứ tự đẹp

### 11.1. Revoke trước, loader cũ put sau

```mermaid
sequenceDiagram
    participant R as Request A
    participant C as Cache
    participant P as Policy DB
    participant W as Admin
    R->>C: Lookup user123:D42:READ
    C-->>R: MISS
    R->>P: Read policy v51 (ALLOW)
    W->>P: Revoke, COMMIT v52
    W->>C: Evict old key / publish invalidation
    R->>C: PUT ALLOW v51 (kết quả loader cũ)
    Note over C: Nếu chỉ evict, ALLOW bị hồi sinh
```

Kỹ thuật **evict key đúng lúc** vẫn có thể thua một loader in-flight. Vì vậy hãy cân nhắc:

- Key theo revision và luôn xác minh revision được sử dụng.
- Từ chối cache write nếu revision thấp hơn **min-accepted revision**.
- Double-check revision sau khi evaluate nếu cần, nhưng vẫn có một cửa sổ TOCTOU.
- Với tác vụ nhạy cảm, authoritative check ở điểm sử dụng/commit.
- Per-key coalescing và deadline để giảm số loaders tranh chấp.

### 11.2. Version trong key giúp nhưng không thay quyền kiểm soát

```text
Decision v51 → cached at key(..., rev=51)
Admin commit rev=52
New request fetches rev=52
Lookup key(..., rev=52) -> MISS → evaluate theo policy mới
```

Entry v51 có thể còn trong Redis nhưng không được lookup bằng key v52. Đây là ưu điểm của **generation/versioned keys**. Tuy vậy nếu request đọc nhầm revision 51 do replica lag hoặc cache của revision, stale ALLOW vẫn có thể được dùng.

### 11.3. Cửa sổ check-then-act

```text
Request reads auth version 51 -> ALLOW
Admin commits revoke version 52
Request starts export of confidential data
```

Nếu hệ thống phải ngăn cả **lệnh export bắt đầu sau commit**, kiểm tra revision ở đầu request trước revoke chưa đủ. Đặt một **policy gate** sát hành động:

- Check revision/ACL ngay trước khi bắt đầu export.
- Với mutation cần bảo đảm thứ tự, serialize transaction của mutation và revoke qua một **row lock/version condition** phù hợp.
- Định nghĩa behavior cho streaming/download dài: kiểm tra định kỳ, cancel token, hoặc chỉ đảm bảo requests mới.

**Không có giải pháp đơn giản chỉ từ cache TTL cho việc hủy một operation đã được phép bắt đầu.**

## 12. Với yêu cầu mạnh, điểm thực thi phải cùng ranh giới nhất quán

Giả sử hai thao tác:

1. `revoke(user123, D42)` cập nhật ACL/revision.
2. `approve(D42)` là một mutation chỉ được phép khi user còn quyền.

Một thiết kế cần đảm bảo cả hai thao tác **cùng đồng bộ trên một dòng guard/ACL version**, và `approve` kiểm tra quyền trong transaction có cùng serialization boundary với `revoke`. Ví dụ khái niệm:

```sql
BEGIN;

-- Khoá một guard row được cả revoke và protected operation dùng chung.
SELECT acl_revision
FROM document_access_guard
WHERE tenant_id = :tenantId AND document_id = :documentId
FOR UPDATE;

-- Trong cùng transaction, kiểm tra quyền hiện hành cho subject/action.
-- Chỉ thực hiện UPDATE nghiệp vụ khi kiểm tra còn ALLOW.

COMMIT;
```

Khi `revoke` cũng lock cùng row trước khi thay policy, database có thể serialize thứ tự giữa revoke và protected mutation. **Không copy nguyên SQL này như một guarantee cho mọi topology**: còn phụ thuộc isolation, mọi write path đều tuân thủ lock, lock ordering, cross-database transactions và việc policy có phụ thuộc group/tenant ở các dòng khác không.

Với **đọc dữ liệu nhạy cảm**, khóa database lâu cho mỗi request có thể không thực tế. Có thể dùng authorization gateway có consistency mạnh, short-lived signed capabilities với epoch enforcement, hoặc giới hạn sessions; phải nêu rõ SLA và failure semantics.

### 12.1. Fencing token khác cache expiration

Fencing token/revision đơn điệu cho phép tài nguyên **từ chối tác vụ từ client sở hữu token cũ**, nếu điểm thực thi thực sự so sánh token. Một distributed lock lease hết hạn không tự khiến worker cũ ngừng gửi thao tác; tài nguyên phải enforce fencing để ngăn stale holder.

`sourceVersion`/fencing chỉ có tác dụng nếu **được kiểm tra tại boundary đúng**; viết token vào log mà không check là vô nghĩa.

### 12.2. Strong read cần cân nhắc chi phí

Một authoritative revision read trên mỗi request có thể tăng latency và QPS của policy store; bù lại, nó làm nhỏ hoặc loại bỏ stale window theo contract đã chọn. Có thể:

- Cache **policy evaluation** đắt tiền nhưng vẫn kiểm tra revision rẻ.
- Dùng locally verified lease với thời hạn rõ nếu hợp đồng cho phép bounded stale.
- Phân loại hành động: READ ít nhạy cảm được TTL ngắn, ADMIN/EXPORT/TRANSFER phải online check.
- Gộp nhiều kiểm tra cùng scope trong một request nếu được bảo đảm logic/transaction.

**Không tối ưu tất cả các action theo cùng một cache policy.**

## 13. Caffeine và Redis: hai tầng có hai loại stale

```mermaid
flowchart TD
    REQ[Spring authorization guard] --> V[Read trusted revision / access snapshot]
    V --> L1[Caffeine decision L1 - một JVM]
    L1 -->|Miss| L2[Redis decision L2 - nhiều JVM]
    L2 -->|Miss| PDP[Policy engine]
    PDP --> SRC[(Policy source)]
    SRC --> PDP
    PDP --> L2
    L2 --> L1
    L1 --> DEC{ALLOW / DENY}
    DEC -- ALLOW --> ACT[Protected operation]
    DEC -- DENY --> STOP[Reject]
```

Sơ đồ mô tả **một kiến trúc multi-tier tự thiết kế**. Spring Cache `CompositeCacheManager` không tự tạo read-through L1→L2/coherent invalidation cho mọi provider.

### 13.1. Caffeine L1

- Mỗi JVM có own cache và thời điểm expiry riêng.
- `expireAfterWrite`/`maximumSize` giúp giới hạn tuổi và entry count.
- Evict ở JVM A **không tự evict** ở JVM B.
- Khi event subscriber bị disconnect hoặc service đang restart, một số ALLOW cũ có thể còn.
- Caffeine không tự biết DB ACL đã commit một revision mới.

### 13.2. Redis L2

- Chia sẻ quyết định trên nhiều JVM nếu cùng key/namespace.
- Redis TTL/eviction giúp giới hạn footprint.
- Redis replica có thể lag; đọc từ replica khi phải xác nhận revision mạnh có thể sai.
- Redis outage có thể khiến mọi misses/online checks fallback.
- Đổi schema serializer giữa deployments có thể đọc sai decision envelope.

### 13.3. L1 TTL dài hơn L2?

```text
Redis L2 decision TTL = 10s
Caffeine L1 TTL       = 60s
```

Một JVM có thể tiếp tục hit `ALLOW` từ L1 sau khi Redis entry đã hết hạn và policy đã đổi. **TTL L2 ngắn không bảo vệ L1**. Với quyền nhạy cảm, mọi tầng đọc ALLOW phải có cùng revision/freshness contract.

### 13.4. Invalidation message là acceleration, không phải quyền nguồn

Redis Pub/Sub, local event bus hoặc một notification stream có thể giúp cập nhật L1 nhanh hơn. Nhưng **Pub/Sub truyền thống không phải durable queue và không replay tự động cho subscriber offline**. Nếu chỉ dựa vào event, một JVM bỏ lỡ revoke có thể tiếp tục ALLOW tới TTL; nếu TTL kéo dài khi access, vấn đề còn nặng hơn.

Kết hợp:

- Durable outbox/bus để replay khi consumer phục hồi.
- Monotonic revision với authoritative verification.
- TTL như giới hạn phụ phù hợp SLA.
- Health metric cho event lag và local revision.

## 14. Quyết định khi Redis hay policy store gặp lỗi

Một chính sách truy cập không thể lấy độ sẵn sàng thay thế cho tính đúng đắn mà không có chấp thuận nghiệp vụ.

| Sự kiện | Hành vi không an toàn | Phương án theo mức nhạy cảm |
| --- | --- | --- |
| Redis decision cache GET timeout | Mặc định ALLOW | Fallback PDP/source qua bulkhead hoặc từ chối |
| Policy DB không đọc được revision | Dùng ALLOW cũ không giới hạn | Fail-closed với action nhạy cảm; công bố degraded mode cho action ít nhạy |
| Group membership lookup lỗi | Coi user vẫn ở group cũ | Mark INDETERMINATE, không cấp quyền mới |
| Event invalidation bị mất | Tin local cache mãi | Revision check, TTL hard bound, reconciliation |
| Redis SET/evict timeout | Tưởng invalidate đã chắc chắn | Retry/idempotent reconciliation, không dùng cache hit cũ trái contract |
| JWT còn hạn nhưng session revoked | Chỉ verify chữ ký JWT | Online session epoch/revocation check nếu cần thu hồi sớm |

### 14.1. Fail-closed là gì?

Trong action cần xác nhận quyền, nếu không thể chứng minh `ALLOW` hợp lệ thì **không thực hiện thao tác**. HTTP response có thể là `503`/`403` tùy contract; về telemetry nên phân biệt:

- `DENY` do chính sách xác nhận.
- `INDETERMINATE` do lỗi hạ tầng/thiếu facts.

Không gửi những lỗi nội bộ/chi tiết ACL nhạy cảm vào response cho người dùng. Với dịch vụ tài chính/quản trị, việc thất bại sớm có thể đúng hơn trả thành công dựa trên quyền cũ.

### 14.2. Fail-open có thể chấp nhận ở đâu?

Một số hệ thống có risk acceptance rõ ràng cho nội dung công khai hoặc action rất ít nhạy: nếu policy service lỗi, có thể phục vụ cached public content trong một hard stale window. **Đây không phải khuyến nghị mặc định cho quyền bảo mật.**

Hợp đồng fail-open phải được phê duyệt, giới hạn tối đa và theo dõi; tuyệt đối không áp cùng policy cho READ công khai, DELETE tài liệu mật và TRANSFER tiền.

### 14.3. Timeout và retry

Khi Redis không có response trong 20ms, tự động retry năm lần rồi fallback policy DB có thể làm API p99 tăng và policy DB bị overload. Dùng deadline chung, bounded retry/backoff, circuit breaker và bulkhead.

**Không cache lỗi timeout thành `ALLOW` hoặc một `DENY` bền vững**. Có thể từ chối request đang lỗi, nhưng không thay đổi policy facts chỉ vì backend không sẵn sàng.

## 15. Cấu hình Caffeine để cache quyết định có giới hạn

Ví dụ local cache:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<DecisionKey, Decision> localDecisions =
    Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterWrite(Duration.ofSeconds(5))
        .recordStats()
        .build();
```

`DecisionKey` và `Decision` là các types ứng dụng, được định nghĩa ở phần sau. Đây là một **capacity/TTL safety net**:

- `maximumSize` giới hạn số entries xấp xỉ theo eviction policy, **không phải số bytes heap tuyệt đối**.
- `expireAfterWrite` không tự cập nhật quyền khi DB commit.
- `recordStats` hỗ trợ quan sát hit/miss/eviction, không đo trực tiếp unauthorized ALLOW.
- `Cache.get(key, loader)` có thể gộp một số loads cùng key trong một instance, **không tạo distributed single-flight**.

Với quyền cần strong revocation, logic trước khi tra cache **phải nhận được revision/authorization snapshot đáng tin** hoặc đường quyền phải bypass decision cache; `expireAfterWrite(5s)` không đủ để cam kết “immediate”.

### 15.1. Có nên dùng `refreshAfterWrite`?

Background refresh từ facts cũ có thể hồi sinh ALLOW sau revoke. Nếu dùng refresh:

- Loader phải gắn với revision cụ thể, không được ghi value v7 vào key v8.
- Không làm mới TTL của ALLOW stale vượt hard age limit.
- Bounded executor/queue và source bulkhead.
- Lỗi refresh không tự biến thành ALLOW vô hạn.

Với authorization nhạy cảm, **cache miss + authoritative evaluation** thường dễ lập luận hơn serve-stale-while-revalidate.

## 16. Ví dụ typed authorization decision với revision key

Đây là **mẫu code minh họa thiết kế**, không phải thư viện phân quyền hoàn chỉnh. Nó tách identity, snapshot và policy evaluation:

```java
import java.util.Objects;

enum Action { READ, EDIT, DELETE, EXPORT }
enum Decision { ALLOW, DENY }

record AuthContext(
    String tenantId,
    String subjectId,
    String sessionId,
    String contextClass
) {}

record ResourceRef(String type, String id) {}

record RevisionVector(
    long tenantPolicyRevision,
    long membershipRevision,
    long resourceAclRevision,
    long credentialEpoch
) {}

record DecisionKey(
    String tenantId,
    String subjectId,
    String resourceType,
    String resourceId,
    Action action,
    RevisionVector revisions,
    String contextClass
) {}

record AccessSnapshot(
    RevisionVector revisions,
    boolean authenticated,
    boolean activeSession,
    java.util.Set<String> roles,
    java.util.Set<String> allowedActions
) {}

interface AuthoritativeAccessStore {
    // Phải trả một snapshot nhất quán theo policy contract.
    // Không được trả stale version khi action yêu cầu revocation mạnh.
    AccessSnapshot load(
        AuthContext context, ResourceRef resource, Action action);
}

interface PolicyEngine {
    Decision evaluate(
        AccessSnapshot snapshot, AuthContext context,
        ResourceRef resource, Action action);
}
```

Để cache quyết định:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

final class VersionedAuthorizationService {
    private final AuthoritativeAccessStore store;
    private final PolicyEngine engine;
    private final Cache<DecisionKey, Decision> decisions =
        Caffeine.newBuilder()
            .maximumSize(50_000)
            .expireAfterWrite(Duration.ofSeconds(5))
            .build();

    VersionedAuthorizationService(
            AuthoritativeAccessStore store, PolicyEngine engine) {
        this.store = store;
        this.engine = engine;
    }

    Decision decide(
            AuthContext context, ResourceRef resource, Action action) {
        // AUTH: context lấy từ nguồn xác thực đáng tin; không từ body/URL
        // do caller tự chọn mà không kiểm tra.
        AccessSnapshot snapshot = store.load(context, resource, action);
        if (!snapshot.authenticated() || !snapshot.activeSession()) {
            return Decision.DENY;
        }

        DecisionKey key = new DecisionKey(
            context.tenantId(), context.subjectId(),
            resource.type(), resource.id(), action,
            snapshot.revisions(), context.contextClass());

        return decisions.get(key,
            ignored -> engine.evaluate(snapshot, context, resource, action));
    }
}
```

### 16.1. Những điều ví dụ đảm bảo và không đảm bảo

**Có thể đạt khi `store.load` được thiết kế đúng:**

- Cache decision chỉ được tra với revision của snapshot đã nhận.
- Khi revision đổi, key mới không hit entry của revision cũ.
- Mỗi entry có TTL và số lượng entry local được giới hạn.
- Session bị xác định inactive thì không trả ALLOW từ cache.

**Không tự đảm bảo:**

- Snapshot đọc từ DB/Redis có chắc mới nhất và nhất quán hay không.
- Revoke commit ngay sau `store.load` có bị chặn ở điểm sử dụng không.
- Context class có bao phủ tất cả ABAC attributes biến động không.
- Policy engine không dùng dữ liệu ngoài snapshot mà chưa có trong key hay không.
- Tất cả app instances có dùng cùng semantics/version schema không.

Nếu `store.load` lỗi hoặc trả trạng thái không xác định, production nên **trả lỗi/deny theo risk policy**, không dùng một fallback `ALLOW` không kiểm chứng. Ngoài ra `record` là ví dụ Java hiện đại; hãy điều chỉnh Java/Spring versions tương ứng.

### 16.2. Vì sao đưa toàn bộ `roles` vào snapshot mà không đưa vào key?

Trong mô hình này, giả định **membershipRevision tăng khi roles đổi** và policy engine chỉ dùng các thuộc tính đã được snapshot version tương ứng. Nếu roles thay mà revision không tăng, key có thể hit ALLOW cũ. Đây là **invariant phải kiểm thử**, không phải magic của Java record.

Nếu policy đánh giá thêm device posture, IP, thời gian hoặc risk score mới theo request, phải đưa chúng vào **context fingerprint canonical** phù hợp hoặc không cache decision đó.

### 16.3. Sau khi evaluate cần recheck hay không?

Một double-read revision sau policy evaluation có thể phát hiện revoke xảy ra **trong lúc loader tính**, giúp giảm stale-put; nhưng vẫn có race sau double-read và trước protected operation. Đừng quảng bá double-check như một guarantee tuyệt đối. Với thao tác có tác động nhạy cảm, đặt gate sát commit/source.

## 17. Tích hợp Spring Security: guard phải chạy dù dữ liệu đã cache

Một lỗi rất dễ mắc:

```java
@Cacheable(cacheNames = "documents", key = "#p0")
public DocumentView readDocument(String documentId) {
    // Sai nếu đây là nơi duy nhất kiểm tra quyền.
    authorizationService.checkCanRead(documentId);
    return repository.loadDocumentView(documentId);
}
```

Nếu `@Cacheable` hit, **method body có thể không chạy**, vì vậy việc kiểm tra quyền nằm bên trong method có nguy cơ **bị bỏ qua**. Đặc biệt nguy hiểm nếu cache key chỉ có `documentId` và service dùng chung giữa người dùng.

**Không dùng cache body để quyết định quyền.** Hãy đặt một enforcement boundary mà **mọi request phải đi qua trước khi lấy content**, kể cả khi content nằm sẵn trong Caffeine/Redis.

### 17.1. Tách guard với service cache dữ liệu

Ví dụ dưới đây sử dụng Spring Method Security, và minh họa một boundary rõ ràng:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}
```

```java
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("permissionGuard")
class PermissionGuard {
    private final VersionedAuthorizationService authorization;
    private final TrustedAuthContextResolver contextResolver;

    PermissionGuard(
            VersionedAuthorizationService authorization,
            TrustedAuthContextResolver contextResolver) {
        this.authorization = authorization;
        this.contextResolver = contextResolver;
    }

    public boolean canRead(Authentication authentication, String documentId) {
        // Resolver phải từ chối anonymous/invalid/revoked credentials;
        // isAuthenticated() một mình không đủ trong mọi cấu hình.
        AuthContext ctx = contextResolver.resolve(authentication);
        return authorization.decide(
            ctx, new ResourceRef("document", documentId), Action.READ)
            == Decision.ALLOW;
    }
}
```

`TrustedAuthContextResolver` là interface/adapter của ứng dụng; nó lấy trusted `tenantId`, immutable subject ID, credential state và context class từ authentication/security context đã được xác thực, **không lấy userId từ query string**.

Boundary service:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class ProtectedDocumentService {
    private final DocumentViewCacheService views;

    ProtectedDocumentService(DocumentViewCacheService views) {
        this.views = views;
    }

    @PreAuthorize("@permissionGuard.canRead(authentication, #p0)")
    public DocumentView read(String documentId) {
        return views.loadPublicShape(documentId);
    }
}
```

Dữ liệu chỉ được cache sau khi guard cho phép:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
class DocumentViewCacheService {
    private final DocumentRepository repository;

    DocumentViewCacheService(DocumentRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "documentBody", key = "#p0")
    public DocumentView loadPublicShape(String documentId) {
        return repository.loadView(documentId);
    }
}
```

`DocumentView` và repositories là các loại ứng dụng. Tên `loadPublicShape` mang nghĩa **DTO được phép chia sẻ giữa những user đã được phân quyền**; nó không được chứa watermark theo user, dữ liệu cá nhân hóa, token hoặc secret khác nhau giữa callers. Nếu body phụ thuộc tenant/role/locale, key và cache policy cũng phải chứa đúng scope.

### 17.2. Một guard ở controller thôi có đủ không?

Không mặc định. Nếu một code path khác có thể gọi trực tiếp `DocumentViewCacheService` hoặc repository để trả body, nó có thể bypass guard. Cần:

- Enforce authorization tại **mọi public application boundary**; test cả REST, GraphQL, gRPC, background job, export và internal APIs.
- Đặt service data/cache chỉ trong vùng tin cậy hoặc bảo vệ nó bằng guard riêng phù hợp.
- Không dùng tên method là cơ chế bảo mật.
- Kiểm tra request qua Spring proxy/Method Security (self-invocation có thể bypass advice).
- Dùng defense-in-depth tại DB/resource gate cho thao tác đặc biệt nhạy cảm.

### 17.3. Vì sao không chỉ gắn `@PreAuthorize` và `@Cacheable` trên cùng một method?

Việc nhiều Spring AOP advisors cùng bao một method có **ordering** và proxy semantics. Nếu cache advice trả kết quả từ ngoài security advice, security check có thể không được thực thi theo kỳ vọng. Cấu hình cụ thể còn phụ thuộc framework và ordering.

**Cách dễ kiểm chứng hơn:** tách một method/boundary có `@PreAuthorize` **ở phía ngoài** việc gọi service `@Cacheable`, và viết integration test chứng minh **cả cache hit cũng phải chạy guard**. Không trông chờ vào một thứ tự AOP được giả định mà chưa test.

### 17.4. Không cấp quyền dựa vào exception

`permissionGuard.canRead(...)` có thể gặp lỗi policy store hoặc identity resolution. Với action nhạy cảm, đường lỗi phải làm request **không được ALLOW**, thường bằng exception/deny response được xử lý có kiểm soát; không catch mọi exception rồi `return true` để “giữ uptime”.

## 18. JWT, session và credential revocation cũng là cache invalidation

Một access token tự chứa dạng JWT có chữ ký hợp lệ có thể chứa:

```json
{"sub":"user123","tenant":"tenantA","roles":["viewer"],"iat":1781511000,"exp":1781514600}
```

Đây là **payload minh họa**, không phải token thật; chữ ký JWT và các claims khác không được trình bày. Nếu server chỉ verify chữ ký và `exp` **mà không hỏi trạng thái quyền online**, token có thể tiếp tục được chấp nhận cho đến khi hết hạn, kể cả khi role đã bị revoke.

### 18.1. Các cơ chế thường gặp

| Cơ chế | Cách hoạt động | Giới hạn |
| --- | --- | --- |
| Access token TTL ngắn | Hạn chế thời gian sử dụng token cũ | Không tạo revoke ngay trước `exp` |
| Server-side session invalidation | Server kiểm tra session còn active | Cần store/check có độ mới đúng |
| Token `jti` denylist | Chặn token cụ thể đến khi hết hạn | Phải kiểm tra denylist online và xử lý outage |
| Subject/session epoch | Token mang epoch; gateway so với authoritative epoch | Epoch đọc stale thì revoke vẫn chậm |
| Opaque token introspection | Hỏi authorization server khi cần | Tăng latency/availability dependency; introspection cache TTL quyết định stale |
| Short-lived capability/fencing | Resource kiểm tra capability/version | Phải bảo vệ issuance, expiry, revoke và point-of-use |

### 18.2. Token hợp lệ không đồng nghĩa user còn quyền

`JWT signature valid` chỉ chứng minh integrity của token theo khóa issuer; nó **không tự chứng minh** group membership/ACL hiện tại. Thời hạn token và thời hạn cache permission là hai cửa sổ khác nhau.

Ví dụ:

```text
Token exp sau 15 phút
Permission cache TTL 30 giây
Admin revoke group membership lúc phút 2
```

Nếu app vẫn tin vào role claim trong JWT 15 phút mà không re-check, giảm cache decision TTL từ 30 giây xuống 1 giây **không** khắc phục stale claim. Cần thiết kế cơ chế kiểm tra role/session epoch online hoặc giới hạn loại quyền được đưa vào token.

### 18.3. Đừng cache token/secret dưới dạng key

Redis key chứa raw JWT có thể bị lộ qua logs, dashboard, snapshots hoặc command traces. Thường nên dùng **opaque token ID/JTI hash với scope**, và chỉ lưu metadata tối thiểu; hash vẫn có rủi ro nếu đầu vào có entropy thấp và không thay thế ACL/TLS.

Truy cập Redis decision cache cũng là một bề mặt an ninh: cần network isolation, TLS khi phù hợp, authentication/ACL, namespace và quyền write chặt. Một actor ghi tùy ý `ALLOW` vào Redis có thể gây bypass nghiêm trọng dù policy DB đúng.

## 19. Mô hình authorization nhiều tầng và thứ tự kiểm tra

Một request đọc dữ liệu có thể đi qua:

```text
1. TLS/session/token authentication
2. Credential/session revocation check
3. Subject/tenant binding từ trusted context
4. Resource existence/identity và authorization scope
5. Policy decision với revision phù hợp
6. Data read (Caffeine/Redis/DB)
7. Optional re-check tại điểm tác vụ nhạy cảm
8. Audit decision/operation (không log dữ liệu nhạy cảm)
```

### 19.1. Authentication trước authorization

Một cache `ALLOW` cũ của `user123` không được dùng để thay việc xác minh token/session hiện tại. Người không có credentials hợp lệ không thể “đưa userId=user123” rồi được cache grant.

### 19.2. Resource existence và 403/404

Một endpoint có thể chọn trả `404` thay vì `403` cho tài nguyên mà caller không được phép xem để giảm lộ sự tồn tại. Đây là **API/security contract**, không phải lý do cache “not found” theo key thiếu scope.

```text
User A không có quyền với D42 -> response 404 (masking)
User B có quyền với D42       -> response 200
```

Nếu cache 404 dưới key `document:D42` dùng chung, user B có thể bị trả nhầm 404. Kết quả 403/404 **phụ thuộc người gọi** phải được scope đúng, hoặc được tính lại.

### 19.3. Authorization sau cache hit có thể quá muộn

Nếu controller đã lấy body từ Redis rồi mới check quyền, body có thể đã được deserialize/logged/traced hoặc dùng trong side effects trước khi deny. Đặt authorization **trước khi truy cập hoặc xuất dữ liệu nhạy cảm**, theo threat model của ứng dụng.

### 19.4. Data cache không phải ACL

Đừng dựa vào việc Redis key khó đoán để cấp quyền. Cache key được thiết kế để tìm dữ liệu hiệu quả, không tạo security boundary; authorization và tenant isolation phải được enforce độc lập.

## 20. Negative decisions: `DENY` cũng cần thu hồi khi grant

Giả sử:

```text
10:00:00  User A không có quyền EDIT D42 -> DENY cached
10:00:05  Admin cấp quyền EDIT D42 -> DB commit
10:00:06  User A vẫn bị DENY từ cache
```

Kết quả `DENY` stale làm hệ thống **không cho dùng quyền vừa cấp**, có thể phá workflow nhưng thường ít nguy hiểm hơn `ALLOW` stale sau revoke. Tuy vậy, không phải mọi môi trường đều cho phép DENY stale: tài khoản khẩn cấp có thể cần mở quyền đúng hạn.

### 20.1. Hai hướng TTL khác nhau

| Decision | Rủi ro khi stale | Chính sách minh họa |
| --- | --- | --- |
| `ALLOW` | Rò dữ liệu, hành động trái phép sau revoke | TTL rất ngắn hoặc verified version/online enforcement |
| `DENY` | Từ chối người vừa được grant | TTL ngắn và grant invalidation |
| `INDETERMINATE` | Che lỗi hạ tầng nếu cache như quyết định | Không cache như ALLOW/DENY bền vững |

### 20.2. Negative caching theo resource có thể tạo lỗ hổng

`DENY` cho user A không được biến thành “resource D42 không tồn tại” cho mọi user. Cùng tài nguyên vẫn có thể hợp lệ với user B. Nếu dùng 404 masking, decision cache phải theo caller/scope và không rò metadata.

### 20.3. Grant event cũng cần xử lý như revoke

Nếu event `GRANT revision 52` đến sau `REVOKE revision 53`, không thể cho phép event cũ ghi đè current state. Mỗi event nên đi với revision và consumer apply theo monotonic ordering hoặc fetch source snapshot khi event lệch.

## 21. Tránh stampede khi invalidation diện rộng

Một thay đổi tenant policy revision có thể làm 100.000 decision keys trở nên không được truy cập nữa. Trong 1 giây sau commit, cả 20 JVM cùng miss.

```text
Trước revoke:
  20 JVM, 5.000 authorization requests/s toàn cụm
  95% cache hit -> ~250 PDP evaluations/s

Sau bump tenant policy revision:
  cache key generation mới, hit rate giảm tạm thời
  Có thể tới ~5.000 PDP evaluations/s nếu không có coalescing
```

**Đây là tình huống giả định** để tính impact. Nếu PDP/source chỉ xử lý tốt 1.000 evaluations/s, một lần revoke có thể tạo quá tải khiến authorization lỗi hàng loạt.

### 21.1. Biện pháp bảo vệ

- Caffeine `Cache.get(key, loader)` hoặc single-flight để gộp concurrent calls **cùng key trên một JVM**.
- Redis/shared coordination khi hợp lý, nhưng không dùng stale ALLOW chỉ vì có lock contention.
- Global policy-evaluation bulkhead/rate limits, phân bổ capacity trên toàn deployment.
- Bounded queue và request deadline: không tích hàng triệu pending auth checks.
- Coarse/granular revisions cân đối giữa invalidation correctness và blast radius.
- Warm-up có chọn lọc **chỉ với facts không nhạy**, không pre-approve user/resource tùy tiện.
- **Fail-closed** với action nhạy cảm khi PDP unavailable, thay vì phục vụ ALLOW cũ vô hạn.

### 21.2. Không mở rộng TTL để chữa storm bảo mật

Đẩy `ALLOW` TTL từ 5 giây lên 10 phút làm cache hit cao và giảm load PDP, nhưng tăng cửa sổ stale nguy hiểm. Sửa source capacity/single-flight hoặc phân hoạch revision trước khi chấp nhận đổi security SLA.

### 21.3. Stampede khác “mất quyền”

Nếu PDP quá tải và request bị từ chối vì không xác minh được, đó là **availability failure** cần quan sát, không phải bằng chứng policy DENY hợp lệ. Dashboard phải phân biệt unauthorized và indeterminate/unavailable.

## 22. Cardinality và chi phí cache quyền

Một decision key theo subject × resource × action có thể có số lượng rất lớn:

```text
10.000 subjects
× 100.000 resources
× 4 actions
= 4.000.000.000 potential decision combinations
```

Không có nghĩa sẽ cache hết 4 tỷ keys, nhưng nếu tự động put mọi combination từ requests (kể cả attacker-generated), cache có thể liên tục evict useful entries và tăng Redis memory/CPU.

### 22.1. Budget theo working set thực

Ví dụ có 50.000 decision entries trong một JVM, mỗi key+value/overhead ước tính trung bình 350 byte:

```text
50.000 × 350 B = 17.500.000 B ≈ 16,69 MiB/JVM
20 JVM × 16,69 MiB ≈ 333,8 MiB cộng dồn
```

Các con số chỉ là minh họa; Java object graph, Caffeine metadata, reference size, GC và serializers phải đo bằng heap profiler. `maximumSize` giới hạn số entries theo policy, không phải heap bytes tuyệt đối.

### 22.2. Caffeine, Redis và nhiều versions

Versioned keys khiến những entries v51 có thể còn lưu vật lý sau khi v52 được sử dụng. TTL/eviction giới hạn tồn dư; nếu schema/namespace thay đổi hàng loạt, phải tính memory multiplier và có cleanup strategy phù hợp.

### 22.3. Cache admission

Không cache các quyết định:

- Hiếm gặp, mỗi key chỉ một lần và policy evaluation rẻ.
- Phụ thuộc IP/geo/device posture quá biến động.
- Liên quan action có revocation mạnh không có trusted revision gate.
- Có output quá lớn hoặc context fingerprint không ổn định.

**Không phải permission check nào cũng xứng đáng đưa vào Redis.** Đo cost/benefit theo latency, PDP QPS, memory và stale risk.

## 23. Một ví dụ tính toán độ trễ và chi phí

Giả sử trong một thời kỳ ổn định:

```text
Authorization requests         = 3.000/s
Decision cache hit              = 90%
Local hit latency               = 0,3 ms
PDP evaluation on miss          = 15 ms
Trusted revision check          = 2 ms mỗi request
```

Với đường dùng verified revision + decision cache, độ trễ trung bình đơn giản (bỏ queue/overheads):

\[
T_{\text{avg}} \approx T_{\text{revision}} +
     hT_{\text{hit}} + (1-h)T_{\text{miss}}
\]

Thay số:

```text
T_avg ≈ 2 + 0,9 × 0,3 + 0,1 × 15
      ≈ 3,77 ms
```

Nếu không cache và mỗi request phải evaluate PDP 15ms, lời ích trung bình trong ví dụ khá lớn. Nhưng **revision check 2ms vẫn xảy ra mỗi request**, và 3,77ms **không** là p99, không chứng minh safety, không gồm saturation khi bump revision.

### 23.1. Nếu kiểm tra revision cũng cache 30 giây?

Latency có thể giảm nhưng **mất giả định mỗi request thấy revision mới**. Khi đó hệ thống quay về mô hình stale theo TTL của revision cache và không thể dùng công thức latency để chứng minh revocation guarantee.

### 23.2. Khi Redis/policy DB lỗi

Nếu revision check buộc online, backend hỏng có thể làm các requests nhạy cảm bị từ chối. Đây là trade-off rõ ràng giữa **availability và revocation freshness**. Cần capacity, redundancy, fault-tolerance và deadline cho revision store; không giải bằng cached ALLOW vô hạn.

### 23.3. Cần đo chi phí end-to-end

Tổng chi phí gồm:

- CPU policy evaluation, role/ACL joins.
- Redis network/serialization/connection wait.
- Caffeine heap/GC.
- Durable event publication và consumer lag.
- Authorization denial/error rate và business conversion.
- Security incidents/violations do stale ALLOW.

Tối ưu cache theo **một metric duy nhất** (hit rate hoặc số Redis calls) dễ dẫn đến quyết định tồi.

## 24. Bảo mật hệ thống cache và sự kiện

Decision cache không chứa body tài liệu nhưng vẫn là **security-sensitive data**. Một attacker ghi được `ALLOW` vào cache có thể thay đổi kết quả authorization.

### 24.1. Redis cần boundary độc lập

- Bảo vệ network và Redis credentials bằng secret management.
- Áp TLS khi deployment/network yêu cầu.
- Phân Redis ACL/namespace/quyền commands giữa các dịch vụ; ngăn ứng dụng không liên quan ghi decision keys.
- Có retention/TTL và bảo vệ backups/snapshots chứa dữ liệu quyền.
- Không log raw access token, permission graph hoặc key có PII nhạy cảm.
- Tách cache dữ liệu public khỏi vùng phân quyền nếu threat model yêu cầu.

### 24.2. Event bus và outbox

- Xác thực publisher/consumer; không cho bất kỳ producer nào tùy tiện gửi `GRANT`/`REVOKE`.
- Dùng event ID, revision, schema version, correlation ID vừa đủ.
- Dedup/retry và dead-letter handling, tránh silently drop event.
- Metric consumer lag, last applied revision, backlog và retry failures.
- Khi phát hiện gap revisions, fetch authoritative snapshot thay vì giả vờ mọi event đã đến.

### 24.3. Audit

Audit một revoke nên ghi:

```text
who initiated revocation (trusted admin identity)
tenant/resource/action scope
source commit timestamp and revision
outbox eventId and dispatch state
consumer progress/ack where required
effective enforcement confirmation according to SLA
```

Audit là bằng chứng vận hành, không tự là authorization enforcement. Tránh lưu nội dung tài liệu hoặc token thô trong audit log; quyền đọc audit cũng phải được quản lý.

## 25. Unit test: revision mới làm decision cũ không còn được dùng

Ví dụ JUnit 5 dùng types ở phần 16; **không cần Redis** để minh họa tác dụng của key có revision. Test dưới đây cố tình giả định `store.load` luôn trả trusted snapshot mới.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class VersionedAuthorizationServiceTest {
    private static final AuthContext USER =
        new AuthContext("tenantA", "user123", "session7", "stable");
    private static final ResourceRef DOCUMENT =
        new ResourceRef("document", "D42");

    @Test
    void revokeRevisionMakesOldAllowKeyUnreachable() {
        AtomicReference<AccessSnapshot> current =
            new AtomicReference<>(new AccessSnapshot(
                new RevisionVector(19, 72, 51, 4),
                true, true, Set.of("viewer"), Set.of("READ")));

        AtomicInteger evaluations = new AtomicInteger();
        AuthoritativeAccessStore store =
            (context, resource, action) -> current.get();
        PolicyEngine engine = (snapshot, context, resource, action) -> {
            evaluations.incrementAndGet();
            return snapshot.allowedActions().contains(action.name())
                ? Decision.ALLOW
                : Decision.DENY;
        };
        var service = new VersionedAuthorizationService(store, engine);

        assertEquals(Decision.ALLOW,
            service.decide(USER, DOCUMENT, Action.READ));
        assertEquals(Decision.ALLOW,
            service.decide(USER, DOCUMENT, Action.READ));
        assertEquals(1, evaluations.get()); // Reuse same revision key.

        // Revoke commit được mô phỏng bằng snapshot mới có revision 52.
        current.set(new AccessSnapshot(
            new RevisionVector(19, 72, 52, 4),
            true, true, Set.of("viewer"), Set.of()));

        assertEquals(Decision.DENY,
            service.decide(USER, DOCUMENT, Action.READ));
        assertEquals(2, evaluations.get());
    }
}
```

**Đọc kết quả đúng:** test chứng minh **khi revision được trả về mới**, `ALLOW` ở key v51 không bị reuse cho v52. Nó **không chứng minh** database revision được đọc linearizable, revoke event không mất hoặc một operation bắt đầu trước revoke không hoàn tất sau revoke.

### 25.1. Test lỗi snapshot store không được tái sử dụng ALLOW mù quáng

```java
import java.util.concurrent.atomic.AtomicBoolean;

@Test
void sourceFailureDoesNotAutomaticallyReuseOldAllow() {
    AtomicBoolean failSource = new AtomicBoolean(false);
    AccessSnapshot granted = new AccessSnapshot(
        new RevisionVector(19, 72, 51, 4),
        true, true, Set.of("viewer"), Set.of("READ"));

    AuthoritativeAccessStore store = (ctx, resource, action) -> {
        if (failSource.get()) {
            throw new IllegalStateException("revision source unavailable");
        }
        return granted;
    };
    PolicyEngine engine = (snapshot, ctx, resource, action) ->
        snapshot.allowedActions().contains(action.name())
            ? Decision.ALLOW : Decision.DENY;
    var service = new VersionedAuthorizationService(store, engine);

    assertEquals(Decision.ALLOW,
        service.decide(USER, DOCUMENT, Action.READ));
    failSource.set(true);

    assertThrows(IllegalStateException.class,
        () -> service.decide(USER, DOCUMENT, Action.READ));
}
```

Đây là **phần method test** có thể thêm vào class phía trên, sử dụng `USER`/`DOCUMENT` và imports của class đó. Trong production, exception nên được chuyển thành một response như `503` hoặc deny an toàn theo policy, không lộ stack trace hay nội dung ACL. Điều quan trọng là **không trả `ALLOW` chỉ vì đã cache từ trước khi source revision bị lỗi**.

### 25.2. Test thay đổi membership và tenant policy

Ngoài resource ACL:

```text
1. Cache ALLOW tại (policy=19, membership=72, acl=51)
2. User rời role → membership=73, ACL vẫn 51
3. Key mới miss → evaluate thành DENY

4. Admin đổi tenant policy → policy=20
5. Key policy=19 không được dùng cho policy=20
```

Test này phát hiện một bug hay gặp: key chỉ có `resourceAclRevision` nên thu hồi một role vẫn hit ALLOW.

### 25.3. Test grant sau DENY

```text
Initial snapshot: membership=73, allowedActions=empty → DENY
Grant commit:     membership=74, allowedActions={READ}
Next request:     key revision 74 → ALLOW, không reuse DENY 73
```

Lưu ý không để test chỉ xác minh revoke; **grant consistency** cũng là một phần của nghiệp vụ.

## 26. Integration test: xác minh thực sự thu hồi kịp thời

Unit test về cache key chỉ kiểm tra một phần. Muốn đưa ra lời hứa thu hồi quyền ở production, cần test **source transaction, nhiều JVMs, event bus, Redis/Caffeine, Spring Security và protected operation**.

### 26.1. Bài test hai instance

```text
App A và B đều có Caffeine L1
Redis L2 chung
Policy DB chung

1. User123 READ D42 qua A -> ALLOW cache
2. User123 READ D42 qua B -> ALLOW cache
3. Admin revoke READ, commit revision 52
4. Ngay sau commit, gửi nhiều requests qua A và B
5. Đo bất kỳ ALLOW nào sau mốc cam kết
6. Kiểm tra policy đúng với SLA đã định nghĩa
```

Nếu hợp đồng là p99 ≤2s, đo phân phối latency từ commit đến thời điểm **mọi đường đọc phù hợp chính sách mới** trong thí nghiệm, với clocks/correlation events đáng tin. Nếu hợp đồng là **invariant cứng**, không dùng p99 để che một số request sai.

### 26.2. Inject lỗi không dễ thấy ở unit test

| Fault | Cách mô phỏng có kiểm soát | Điều cần chứng minh |
| --- | --- | --- |
| Caffeine L1 còn ALLOW | Chọn JVM đã warm | L1 không được bypass revision/guard |
| Redis replica lag | Cho remote read path quan sát version cũ | Strong mode không đọc stale replica làm ALLOW |
| Pub/Sub subscriber offline | Tắt event subscriber một JVM | Durable replay hoặc online check vẫn chặn ALLOW cũ |
| Event v52 đến trước v51 | Đảo thứ tự delivery | Monotonic apply; không quay về revision thấp |
| Outbox relay chậm | Delay publish sau DB commit | Correctness không phụ thuộc event tức thời nếu contract mạnh |
| Process crash sau commit | Crash trước khi emit live notification | Outbox/reconciliation không mất revoke |
| Loader ALLOW chậm | Chặn loader bằng latch, revoke rồi thả | Không repopulate ALLOW vào revision mới |
| Redis GET timeout | Inject network fault | Không tự fail-open cho action nhạy cảm |
| Policy DB unavailable | Stop test source | INDETERMINATE không được ALLOW |
| Access token cũ | Revoke session/epoch | Token chỉ còn chữ ký hợp lệ không bypass online check |
| Policy change nhiều tenants | Bump một tenant | Không làm tenant khác nhận sai quyền |
| RBAC group revoke | Rút membership | Mọi affected resources bị deny theo SLA |
| ReBAC graph change | Xóa quan hệ group/folder | Quyết định gián tiếp được invalidated |
| Grant sau deny | Cấp quyền mới | DENY cũ không làm grant bị chặn quá hạn |
| User switch trong cùng session | Đổi principal/tenant | Không reuse cache entry của người khác |
| Same resource ID multi-tenant | D42 ở tenant A và B | Không cross-tenant leakage |

### 26.3. Test TOCTOU ở điểm nghiệp vụ

Đối với mutation cần guarantee mạnh:

```text
Thread 1: authorize operation từ ACL revision 51
Thread 2: revoke ACL, commit revision 52
Thread 1: cố commit mutation
```

Test phải kiểm tra **protected mutation có được commit trái hợp đồng hay không**. Dùng `CountDownLatch`/barrier để điều khiển lịch và DB transactions thật; không dựa vào `Thread.sleep(100)` rồi đoán thứ tự.

Nếu transaction/lock/fencing không đúng, cache có thể đã invalidated nhưng mutation vẫn được commit từ một request đã được ALLOW trước revoke.

### 26.4. Kiểm chứng điểm bảo vệ Spring

Thực hiện ít nhất:

- First READ cache miss, user có quyền → 200.
- Second READ body cache hit, user có quyền → 200.
- Revoke quyền, body vẫn còn ở Redis → request bị chặn theo contract, **không được lấy body làm bằng chứng có quyền**.
- Caller khác không có quyền, cùng document ID → bị chặn.
- Caller giả mạo tenant/user ID qua URL/header → không được nâng quyền.
- Gọi qua một service entry point khác → guard vẫn được thực thi.
- Self-invocation/async/GraphQL/internal API → không bỏ qua protection.
- Serialization và logs không lộ cached content trước authorization.

### 26.5. Không làm fault injection trên production tùy tiện

Tắt Redis/policy DB hoặc thao tác revoke quyền thật có thể gây ảnh hưởng nghiêm trọng. Dùng test infrastructure, canary controlled environment, synthetic users và các tài nguyên giả; có rollback rõ, giới hạn blast radius và audit.

## 27. Đo lường: revocation lag quan trọng hơn hit rate

### 27.1. Bộ metric gợi ý

```text
authorization_decision_total{
    action, resource_class, outcome=allow|deny|indeterminate}
authorization_decision_duration_seconds{action,source}
authorization_cache_lookup_total{tier,result=hit|miss|error}
authorization_cache_load_duration_seconds{tier}
authorization_revision_read_duration_seconds{source}
authorization_revision_age_seconds{scope}
authorization_revocation_committed_total{scope}
authorization_revocation_effective_delay_seconds{scope}
authorization_revocation_sla_violation_total{action}
authorization_outbox_backlog{scope}
authorization_event_delivery_lag_seconds{consumer_group}
authorization_event_replay_total{result}
authorization_stale_allow_blocked_total{action}
authorization_source_error_total{source}
authorization_fallback_rejection_total{action}
authorization_policy_evaluation_inflight{cluster}
api_request_duration_seconds{route}
```

Đây là **mẫu tên metric để tự instrument**, không phải metric được Caffeine/Redis/Spring Security tự động xuất ra đầy đủ. Một số metric như `stale_allow_blocked_total` chỉ đo được nếu có cơ chế version comparison/audit đáng tin; đừng ghi số “0” mặc định rồi coi là đã an toàn.

### 27.2. Định nghĩa đúng “effective delay”

`revocation_effective_delay` cần một **observable condition**: ví dụ thời điểm DB commit v52 đến lúc mọi policy enforcement points trong phạm vi không còn nhận ALLOW v51 cho requests mới. Nếu không có test probes hoặc acknowledgements, bạn chỉ đo được **delivery lag tới consumer** chứ chưa đo “quyền thực sự đã mất ở mọi API”.

Khi có region/data centers và clock skew, nên dùng correlation ID/monotonic intervals tại từng component; đo wall-clock giữa machines cần đồng bộ đồng hồ và sai số được tính. Những sự kiện đang in-flight tại mốc revoke phải được phân loại theo hợp đồng ở phần 4.

### 27.3. Hit rate không đủ

Giả sử:

```text
Authorization check requests:    100.000
Valid cache hits:                 98.000
Misses:                            1.500
Provider errors:                     500
Unauthorized ALLOW after revoke:       3
```

Hit rate nhìn có vẻ rất cao, nhưng **3 sự kiện ALLOW trái phép** có thể là lỗi bảo mật nghiêm trọng. Không dùng hiệu năng trung bình để che tính đúng đắn.

### 27.4. Tránh telemetry làm lộ dữ liệu

Không gắn `subjectId`, `resourceId`, raw token, document title hoặc ACL detail vào metric labels vì cardinality và privacy. Có thể ghi các ID này vào **audit storage riêng có quyền truy cập và retention phù hợp** nếu cần điều tra, với bảo vệ và truy vết ai đã xem audit.

## 28. Runbook: phát hiện user vẫn truy cập sau revoke

**Bước 1 — Xác nhận phạm vi và thời điểm.** Revoke được commit khi nào, revision bao nhiêu, user/session/resource/action/tenant nào? Request được ALLOW bắt đầu trước hay sau commit? Có thể là download đang chạy?

**Bước 2 — Truy vết enforcement.** Request có qua `@PreAuthorize`/security filter/permission guard hay body được trả trực tiếp từ một cache method không bảo vệ? Có bypass qua internal API/export job không?

**Bước 3 — Kiểm tra trusted identity.** User/tenant lấy từ authentication context hay từ header/request body không đáng tin? JWT/session có đang được revalidate sau revoke không?

**Bước 4 — Kiểm tra revision.** Source DB v52 nhưng JVM đọc v51? Đó là Caffeine revision cache stale, Redis replica lag, policy snapshot cũ hay event delay? So schema key/version.

**Bước 5 — Kiểm tra các tầng cache.** Caffeine L1 ở JVM nào giữ ALLOW, Redis L2 có key cũ, có stale-on-error hoặc refreshAfterAccess kéo dài tuổi không?

**Bước 6 — Kiểm tra event pipeline.** Outbox đã publish chưa, consumer lag/gap/retry thế nào, event v51 có ghi đè v52 không?

**Bước 7 — Kiểm tra loader race.** Có policy evaluation bắt đầu trước revoke rồi PUT ALLOW sau invalidation không? Decision key có revision không?

**Bước 8 — Kiểm tra protected operation.** Nếu quyền bị revoke sau initial check, operation có final gate hoặc fencing/transaction serialize không?

**Bước 9 — Cô lập sự cố.** Với action nhạy cảm, chuyển sang authoritative verification/fail-closed có kiểm soát; không `FLUSHALL` Redis bừa bãi hoặc clear toàn bộ cache gây stampede nếu chưa có source capacity.

**Bước 10 — Khắc phục và kiểm chứng.** Bổ sung regression test sát race, dashboard effective delay, audit và chính sách rollback. Viết postmortem phân biệt lỗi **authz correctness** và lỗi **availability**.

### 28.1. Khi giảm TTL không sửa được vấn đề

Nếu ACL đã bị revoke nhưng JWT claim cũ vẫn được tin trong 15 phút, giảm Caffeine TTL xuống 1 giây chỉ khiến hệ thống **lặp lại cùng quyết định ALLOW** từ claim stale. Cần thay source/facts/revision contract.

### 28.2. Khi việc “xóa tất cả cache” làm tình hình tệ hơn

Evict toàn bộ decision cache cùng lúc có thể tạo làn sóng policy evaluations quá khả năng của DB, khiến legitimate users bị từ chối hoặc hệ thống phải bật unsafe fail-open. Hãy chọn scoped generation bump, bulkhead, canary và replay/reconciliation theo thiết kế.

## 29. Bài thực hành: xây cache quyền đọc có thời hạn thu hồi

### 29.1. Bối cảnh

Một hệ thống SaaS có:

```text
Tenant A và Tenant B
Users trong nhiều groups
Documents riêng theo tenant, ACL theo user/group
Read, Edit, Delete, Export actions
Spring Security + Spring Boot
Caffeine decision cache trên 10 JVM
Redis L2 chia sẻ
PostgreSQL policy DB + transactional outbox
```

Yêu cầu minh họa:

- `READ` trên tài liệu nội bộ chấp nhận SLA 2 giây ở p99 trong chế độ khỏe, nhưng phải xử lý đúng khi lỗi nguồn.
- `DELETE` và `EXPORT` dữ liệu nhạy cảm không được thực thi khi chưa xác nhận quyền hiện hành theo contract mạnh.
- Thay đổi role/group, ACL, tenant policy và session revocation đều phải được xử lý.
- Không trả nội dung tài liệu cho caller không được phép chỉ vì Redis body cache hit.

### 29.2. Nhiệm vụ

1. Vẽ sơ đồ PEP/PDP, authn, policy source, L1/L2, event path và protected data path.
2. Định nghĩa security contract cho từng action: mốc hiệu lực, maximal stale, lỗi nguồn và in-flight behavior.
3. Liệt kê tất cả thuộc tính có thể thay đổi decision và quyết định phần nào được cache.
4. Thiết kế `DecisionKey` không collision, đầy tenant/subject/resource/action/revision.
5. Định nghĩa `RevisionVector` có tenant policy, membership, ACL và credential epoch.
6. Cài đặt mock `AuthoritativeAccessStore` và `PolicyEngine`, chứng minh `ALLOW` bị thay thành `DENY` sau revision bump.
7. Viết `@PreAuthorize` boundary để cache body không bypass permission check.
8. Cài đặt revoke DB transaction cùng version bump và transactional outbox trong môi trường test.
9. Tạo consumer event idempotent có monotonic revision và replay sau restart.
10. Test lost/late events, Redis timeout, policy DB outage, multiple JVMs và JWT revoked.
11. Dùng latches tạo loader bắt đầu v51 nhưng PUT sau khi v52 commit.
12. Với `DELETE`, kiểm thử nguồn/transaction gate chặn side effect sau revoke theo contract.
13. Đo p99 auth latency, PDP QPS, cache footprint, event lag và số unauthorized ALLOW.
14. Thiết kế rollback khi một thay đổi policy khiến tenant-wide cache miss storm.

### 29.3. Ma trận nghiệm thu

| Kịch bản | Điều kiện đạt |
| --- | --- |
| User hợp lệ, revision hiện hành | ALLOW theo policy, hit cache hợp lệ |
| Same document, user khác | Không reuse quyết định của user trước |
| Same document, tenant khác | Không cross-tenant data/decision leakage |
| READ được revoke sau DB commit | Bị chặn trong SLA đã định nghĩa |
| User rời group | Membership revision làm quyết định cũ mất hiệu lực |
| Resource ACL đổi | Resource ACL revision thay đổi key |
| Tenant policy đổi | Tenant policy revision bao phủ các decisions liên quan |
| Session revoked, JWT chưa hết hạn | Online credential check không chấp nhận session |
| DENY trước, GRANT sau | Key/revision mới cho phép theo policy mới |
| Event delivery mất/chậm | Strong actions vẫn có online gate; eventual mode tuân SLA đã chọn |
| Event đảo thứ tự | Old revision không ghi đè newer revision |
| Loader v51 ghi sau invalidate v52 | Không làm request dùng ALLOW stale theo guard/key mới |
| Redis lỗi | Không fail-open quyền nhạy cảm |
| Policy source lỗi | Trả INDETERMINATE/controlled reject, không ALLOW |
| Decision hit nhưng body Redis hit | Guard vẫn chạy trước trả nội dung |
| Protected DELETE sau revoke | Source/commit boundary chặn theo strong contract |
| Massive version bump | PDP/DB không overload, có rate limits |
| Cache key cardinality cao | Entry budget/admission giữ memory trong phạm vi |
| Audit/metrics | Đo đúng revocation effective delay và error outcomes |

### 29.4. Báo cáo kết quả

Nên ghi:

```text
Authorization contract:
  READ: stale SLA ..., fallback ...
  DELETE: enforcement gate ..., commit semantics ...

Cache:
  Caffeine maximumSize ..., expireAfterWrite ...
  Redis TTL ..., serialization ..., namespace ...
  Revision source consistency ...

Load/failure tests:
  healthy auth p50/p95/p99 ...
  revocation effective delay distribution ...
  stale ALLOW count ...
  Redis outage deny/indeterminate ...
  policy DB outage deny/indeterminate ...
  PDP QPS peak on revision bump ...

Consistency:
  commit → outbox → event → local revision ...
  in-flight operations classification ...
  remaining gaps / risk acceptance ...
```

Không tự điền số liệu giả vào báo cáo production. Kết quả có ý nghĩa khi đo bằng hệ test với workload, replica topology và failure injection đại diện.

## 30. Những sai lầm thường gặp

**Sai lầm 1: “Cache quyền truy cập giống cache tên sản phẩm.”** `ALLOW` stale có thể trực tiếp gây truy cập trái phép; freshness là một phần của security contract.

**Sai lầm 2: “TTL 60 giây nghĩa revoke tức thì.”** Entry ALLOW có thể tiếp tục sống đến expiry, thậm chí dài hơn nếu expiry bị refresh.

**Sai lầm 3: “`expireAfterAccess` là thời hạn cứng.”** Hit liên tục có thể giữ ALLOW cũ trong một thời gian rất dài nếu không có hard expiry.

**Sai lầm 4: “Redis Pub/Sub bảo đảm tất cả JVM nhận revoke.”** Subscriber offline có thể bỏ lỡ message; Pub/Sub truyền thống không durable/replay như một queue.

**Sai lầm 5: “Chỉ xóa Redis key là đủ.”** Caffeine L1 ở mỗi JVM vẫn có thể trả ALLOW cũ.

**Sai lầm 6: “Key có version là đủ, dù version cũng được cache 5 phút.”** App vẫn có thể dùng old revision và old ALLOW.

**Sai lầm 7: “Resource ACL revision thay đổi sẽ tự thu hồi role membership.”** User/group/tenant policy có các revision scope khác nhau.

**Sai lầm 8: “Revoke chỉ xóa một direct grant là chắc chắn DENY.”** Nếu user còn quyền qua role/group/owner/policy khác, kết quả tổng hợp có thể vẫn ALLOW. Phải xác định semantics của revoke ở nguồn.

**Sai lầm 9: “Cache key chỉ có documentId là đủ cho tất cả users.”** Quyền phụ thuộc subject, tenant, action và context.

**Sai lầm 10: “Bỏ username vào key là đã bảo mật.”** Username có thể thay đổi/được tái sử dụng; dùng stable trusted principal ID và các scope liên quan.

**Sai lầm 11: “`403` và `404` là negative cache chung cho mọi caller.”** Unauthorized/masked-not-found phụ thuộc principal và có thể tiết lộ resource.

**Sai lầm 12: “JWT còn chữ ký hợp lệ tức role chưa bị revoke.”** Token claim có thể stale cho đến `exp` nếu không có online check.

**Sai lầm 13: “Redis cache lỗi thì catch exception rồi return ALLOW để API vẫn chạy.”** Đây là fail-open nguy hiểm cho hành động nhạy cảm.

**Sai lầm 14: “Mọi lỗi source phải được cache như DENY trong 10 phút.”** Source unavailable là indeterminate; cache kết quả này có thể phá availability và che lỗi.

**Sai lầm 15: “Đã thêm `@PreAuthorize` lên method có `@Cacheable` thì chắc chắn guard chạy trên hit.”** Advice/proxy ordering phải được kiểm chứng; tách protected boundary thường dễ suy luận hơn.

**Sai lầm 16: “Kiểm tra quyền nằm bên trong method `@Cacheable` là đủ.”** Cache hit có thể bỏ qua method body và permission check.

**Sai lầm 17: “Tất cả routes đều đi qua cùng controller nên không cần guard ở tầng service.”** Background jobs, GraphQL, gRPC và internal APIs có thể đi đường khác.

**Sai lầm 18: “Policy DB commit và Redis SET có tính nguyên tử.”** Đó là dual-write giữa hai systems, cần outbox/version hoặc source gate.

**Sai lầm 19: “Outbox phát event là revoke đã có hiệu lực ở mọi nơi.”** Event có thể chậm, chưa apply hoặc consumer đang lỗi.

**Sai lầm 20: “Evict trước revoke hoặc ngay sau revoke không thể race.”** In-flight loader có thể PUT ALLOW cũ sau invalidation.

**Sai lầm 21: “Event v51 đến sau v52 cũng cứ apply.”** Old event có thể kéo local revision lùi và kích hoạt stale keys.

**Sai lầm 22: “Kiểm tra revision một lần ở đầu request đảm bảo không mutation nào commit sau revoke.”** Vẫn có TOCTOU; cần enforcement/fencing tại protected operation.

**Sai lầm 23: “Dùng distributed lock là đủ để thu hồi mạnh.”** Lease hết hạn không vô hiệu hóa worker cũ nếu resource không kiểm tra fencing.

**Sai lầm 24: “Caffeine `maximumSize` đặt trần tuyệt đối RAM.”** Nó giới hạn số entry theo policy; overhead, pending tasks và source snapshots vẫn tốn heap.

**Sai lầm 25: “Giữ deny cache vô hạn không có tác động.”** Người mới được grant có thể không dùng được quyền, nhất là workflow khẩn cấp.

**Sai lầm 26: “Policy revision bump tenant-wide không gây tải.”** Nó có thể làm mọi decision cache miss và tạo stampede PDP.

**Sai lầm 27: “Chỉ cần hit rate 99% là security cache tốt.”** Một ALLOW trái phép sau revoke có thể là sự cố nghiêm trọng.

**Sai lầm 28: “Metric consumer lag bằng 0 nghĩa không có stale ALLOW.”** Có thể có local L1 chưa evict, client dùng old revision, hoặc thao tác in-flight.

**Sai lầm 29: “Authorization cache có thể public/shared với ứng dụng khác.”** Decision store có dữ liệu nhạy cảm và phải được kiểm soát quyền ghi/đọc chặt.

**Sai lầm 30: “Không biết policy hiện hành thì có thể dùng ALLOW cũ cho mọi action.”** Fail-open cần được phê duyệt theo risk contract, không bao giờ là fallback ngầm.

## 31. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao cached `ALLOW` nguy hiểm hơn một bản product description cũ?

*Đáp án gợi ý:* ALLOW cũ có thể tiếp tục cấp quyền sau revoke; hậu quả là truy cập trái phép, không đơn thuần độ mới hiển thị.

**Câu 2.** Nếu policy là RBAC và user rời group, một key chỉ có `resourceAclRevision` có đủ không?

*Đáp án gợi ý:* Không; cần membership/group revision hoặc kiểm tra facts tại nguồn.

**Câu 3.** `TTL = 30s` với entry ALLOW tạo ngay trước revoke có đáp ứng “không ALLOW sau commit” không?

*Đáp án gợi ý:* Không; có thể tồn tại cửa sổ stale gần 30 giây, chưa kể failure paths.

**Câu 4.** Vì sao `expireAfterAccess` có thể không có hard revocation bound?

*Đáp án gợi ý:* Hit liên tục kéo dài tuổi entry; phải có hard expiry/revision verification.

**Câu 5.** Phân biệt cache facts và cache decision.

*Đáp án gợi ý:* Facts chứa ACL/role/policy data; decision lưu kết quả ALLOW/DENY cho subject–resource–action–context.

**Câu 6.** Cache key cho `READ D42` nên xét tối thiểu những scope nào?

*Đáp án gợi ý:* Trusted tenant, principal, resource type/ID, action, các policy/membership/ACL/session revisions và ABAC context ảnh hưởng quyết định.

**Câu 7.** Vì sao đưa `tenantId` vào key nhưng tin giá trị tenant do caller gửi vẫn không an toàn?

*Đáp án gợi ý:* User có thể giả mạo tenant; tenant phải được ràng buộc với trusted identity và resource authorization.

**Câu 8.** Caffeine L1 trên JVM B có tự mất entry khi JVM A evict Redis không?

*Đáp án gợi ý:* Không; cần cơ chế invalidation đa JVM hoặc authoritative revision gate.

**Câu 9.** Redis Pub/Sub có cung cấp replay cho subscriber offline theo mặc định không?

*Đáp án gợi ý:* Không; dùng durable bus/outbox/reconciliation khi cần.

**Câu 10.** Tại sao một key có `rev=52` vẫn có thể sai nếu revision được đọc từ replica stale?

*Đáp án gợi ý:* App có thể vẫn đọc rev51 và tra cached ALLOW cũ; key version cần nguồn revision tin cậy.

**Câu 11.** Hai lần revoke đồng thời làm thế nào tránh lost version increment?

*Đáp án gợi ý:* Atomic increment/update với DB concurrency control trong cùng transaction; không dùng read-modify-write không khóa.

**Câu 12.** Vì sao outbox hữu ích nhưng không tự chứng minh thu hồi tức thời?

*Đáp án gợi ý:* Ghi event bền cùng DB commit, nhưng relay/consumer có thể chậm; cần online gate cho invariant mạnh.

**Câu 13.** Revoke v52 commit rồi loader v51 put ALLOW sau evict: lỗi gì?

*Đáp án gợi ý:* Stale fill/resurrection; dùng revisioned keys, min revision guard và point-of-use enforcement.

**Câu 14.** Một user đã được ALLOW ở đầu request, admin revoke trước khi mutation commit. Khi nào cần kiểm tra lại?

*Đáp án gợi ý:* Nếu contract không cho commit sau revoke, kiểm tra/serialize quyền sát protected operation/commit.

**Câu 15.** Redis GET timeout có phải lý do trả ALLOW không?

*Đáp án gợi ý:* Không; fallback authoritative PDP nếu có ngân sách hoặc fail-closed theo action risk.

**Câu 16.** Vì sao policy timeout không nên bị cache như business DENY dài hạn?

*Đáp án gợi ý:* Đây là INDETERMINATE/ERROR, cần telemetry riêng và recovery; cache dài che lỗi và chặn user hợp lệ.

**Câu 17.** `@Cacheable` trên method có permission check trong body gây nguy cơ gì?

*Đáp án gợi ý:* Hit bỏ qua body, do đó có thể bỏ qua permission check.

**Câu 18.** Làm sao bảo đảm body Redis đã cache không được trả cho user sau revoke?

*Đáp án gợi ý:* Guard chạy trước đường trả content kể cả cache hit, với trusted revision/final gate theo hợp đồng.

**Câu 19.** Token JWT còn hạn sau logout cần gì nếu session phải bị revoke ngay?

*Đáp án gợi ý:* Online session epoch/introspection/denylist hoặc capability gate; chữ ký và exp một mình chưa đủ.

**Câu 20.** Nếu user đang `DENY` được grant mới, cache policy cần xử lý gì?

*Đáp án gợi ý:* Increment revision/invalidate DENY cũ để grant có hiệu lực trong SLA.

**Câu 21.** Một tenant policy revision bump làm 5.000 PDP evaluations/s thay vì 250/s: nên sửa gì?

*Đáp án gợi ý:* Scoped versions, single-flight, global bulkhead, capacity, bounded queue/deadline; không tăng ALLOW TTL vô hạn.

**Câu 22.** Có nên cache quyết định phụ thuộc IP/device posture thay đổi liên tục không?

*Đáp án gợi ý:* Thường bypass hoặc đưa context fingerprint chuẩn hóa và freshness phù hợp; tránh key thiếu thuộc tính hoặc cardinality quá cao.

**Câu 23.** Revocation effective delay khác event delivery lag thế nào?

*Đáp án gợi ý:* Delivery lag chỉ biết consumer nhận event, effective delay phản ánh enforcement points đã ngừng ALLOW theo contract.

**Câu 24.** Security invariant “không thao tác nào commit sau revoke” có thể được chứng minh chỉ bằng p99 revocation delay 2s không?

*Đáp án gợi ý:* Không; p99 là mục tiêu thống kê, cần enforcement tại source/commit và kiểm thử race.

**Câu 25.** Vì sao giữ raw JWT làm Redis key có rủi ro?

*Đáp án gợi ý:* Token có thể lộ qua logs/snapshots/monitoring; cần opaque identifiers và Redis ACL/TLS/retention phù hợp.

## 32. Checklist thiết kế trước khi triển khai

Trước khi bật cache decision trong production, nhóm nên xác nhận:

- [ ] **Hợp đồng:** action nào được phép stale, tối đa bao lâu, từ mốc nào và áp vào request đang chạy thế nào?
- [ ] **Identity:** principal/tenant/session được lấy từ nguồn xác thực đáng tin, không từ input caller giả mạo?
- [ ] **Key:** resource/action/policy/membership/ACL/session và context nào ảnh hưởng ALLOW/DENY?
- [ ] **Nguồn phiên bản:** revision có monotonic và được đọc với consistency tương xứng?
- [ ] **Revoke:** DB ACL update, revision bump và outbox được commit nguyên tử?
- [ ] **Events:** consumer replay/dedup/order, metric backlog và xử lý event gap?
- [ ] **Multi-JVM:** Caffeine L1/Redis L2 cùng version/freshness contract?
- [ ] **Concurrency:** loader v51 đến sau revoke v52 không thể được dùng cho request revision mới?
- [ ] **TOCTOU:** action nhạy cảm có gate/fencing tại điểm sử dụng hoặc commit?
- [ ] **Failure:** Redis/policy store lỗi có fail-closed phù hợp, timeout/bulkhead rõ?
- [ ] **Spring Security:** guard chạy trên mọi entry point, kể cả data cache hit?
- [ ] **Credentials:** JWT/session revocation không phụ thuộc duy nhất token expiry?
- [ ] **Capacity:** keys/versions/TTL/eviction/metrics không gây memory hoặc PDP stampede?
- [ ] **Tests:** unit, integration, concurrency, failover, multi-tenant và security regression đã chạy?
- [ ] **Observability:** đo effective revoke, unauthorized ALLOW, indeterminate, p99 và audit?

Nếu không thể trả lời các câu hỏi trên, **không mặc định chọn cache ALLOW lâu chỉ để giảm độ trễ**. Có thể bắt đầu với online authorization không cache ở các action nhạy cảm rồi tối ưu facts/evaluation sau khi đo baseline và threat model.

## Ghi nhớ

**Cache quyền truy cập là một phần của cơ chế bảo mật, không chỉ là tối ưu hiệu năng.** Quyết định `ALLOW` phải được ràng buộc với **đúng subject, tenant, resource, action, session, context và revision của policy/facts liên quan**. Một `ALLOW` stale sau revoke có thể gây truy cập trái phép; một `DENY` stale sau grant có thể chặn người dùng hợp lệ. TTL, eviction, Redis Pub/Sub và Caffeine local **không tự tạo cam kết thu hồi tức thời**.

**Để thu hồi kịp thời, phải định nghĩa SLA và điểm hiệu lực chính xác.** Với eventual consistency được chấp nhận, dùng TTL cứng + invalidation + đo revocation delay. Với yêu cầu mạnh, dùng **authoritative revision/epoch hoặc enforcement gate** và xử lý các race giữa read–revoke–put. Khi một operation không được phép hoàn tất sau revoke, cần **fencing/transaction/source check tại điểm thực thi**, vì kiểm tra ở đầu request vẫn có TOCTOU. Transactional outbox giúp không mất invalidation event sau commit nhưng không bảo đảm consumer xử lý ngay.

Trong **DATA_CACHING**, hãy tách **data cache** khỏi **authorization guard**: một `@Cacheable` hit không được bỏ qua `@PreAuthorize` hoặc kiểm tra tại nghiệp vụ. Với Caffeine/Redis nhiều JVM, kiểm soát revision consistency, ttl, queue, single-flight, error policy, fail-closed và quyền ghi cache. Đo **p95/p99, PDP QPS, effective revoke delay, stale ALLOW, indeterminate errors và source capacity**. Một hệ thống chỉ thật sự hưởng lợi từ cache quyền khi **nhanh hơn mà vẫn không trả quyền đã bị thu hồi**.
