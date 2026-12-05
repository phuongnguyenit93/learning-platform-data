# Xóa dữ liệu cache khi thu hồi quyền hoặc xóa dữ liệu cá nhân

> **Chương:** Bảo mật  
> **Module:** DATA_CACHING

Một ứng dụng Spring Boot dùng **Caffeine L1** ở mỗi JVM và **Redis L2** dùng chung để giảm độ trễ truy vấn. Khi nhân viên bị thu hồi quyền xem hồ sơ khách hàng, API ghi quyền mới vào database rồi gọi `@CacheEvict`. Nhưng Redis xóa key thành công **không tự xóa các bản sao trong Caffeine của mọi pod**. Một pod bỏ lỡ thông báo invalidation vẫn có thể dùng kết quả quyết định quyền `ALLOW` cũ. Với một yêu cầu **xóa dữ liệu cá nhân**, ngay cả việc không còn trả hồ sơ qua API cũng chưa chứng minh cached bytes đã bị xóa khỏi Redis, bản sao địa phương, CDN, file export, snapshot dự phòng hay một kết quả tổng hợp chứa thông tin nhận diện.

Hai lỗi rất khác nhau có thể trông giống “quên xóa cache”. **Thu hồi quyền** yêu cầu hệ thống không tiếp tục cho người không còn quyền sử dụng bản dữ liệu được bảo vệ. **Xóa dữ liệu cá nhân** yêu cầu xác định và xử lý **những bản sao chứa dữ liệu thuộc phạm vi xóa** theo chính sách lưu giữ và nghĩa vụ áp dụng; đổi cache key hay trả 404 không đồng nghĩa dữ liệu đã biến mất. Một giải pháp an toàn phải giải quyết cả kiểm soát đường đọc lẫn vòng đời bản sao.

Bài học **“Xóa dữ liệu cache khi thu hồi quyền hoặc xóa dữ liệu cá nhân”** thuộc chương **Bảo mật** của module **DATA_CACHING**. Module học thiết kế cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**; thực hành cache key, TTL, eviction, invalidation, chống cache stampede và cache phân tán; áp dụng **Caffeine, Redis và Spring Cache** rồi đo hiệu quả vận hành. Bài này đặt **ủy quyền, riêng tư và tính nhất quán** lên trước hit rate. Các ví dụ về quy trình xóa chỉ là mẫu kiến trúc kỹ thuật, không thay thế xác định nghĩa vụ pháp lý, ngoại lệ lưu giữ hoặc chính sách của tổ chức đối với từng loại dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **authorization revocation** và **data erasure**, xác định điều kiện hoàn thành riêng của từng yêu cầu.
2. Vẽ tất cả điểm giữ hoặc phục vụ bản sao: **browser/CDN, Spring response, Caffeine L1 từng JVM, Redis L2, caches dẫn xuất, background jobs và backup**.
3. Giải thích vì sao `TTL`, `@CacheEvict`, Redis `DEL`/`UNLINK` và thay namespace **không tự bảo đảm** thu hồi quyền hoặc xóa mọi bản sao.
4. Thiết kế **security boundary fail-closed** và cơ chế kiểm **permission version/epoch** đáng tin trước khi cho phép đọc.
5. Xử lý **DB commit → durable invalidation → consumer/reconciliation**, bao gồm crash, event loss, subscriber reconnect và race với loader cũ.
6. Thiết kế key/metadata cho tenant, chủ thể dữ liệu, resource, permission scope, source version và cache schema mà không để lộ PII không cần thiết.
7. Tìm được các cached values **dẫn xuất** từ dữ liệu cần xóa, không chỉ một key trực tiếp.
8. Định nghĩa quy trình xóa dữ liệu có chứng cứ, giới hạn lưu giữ, kiểm soát snapshot/replica/backups và không tái nạp dữ liệu đã bị xóa.
9. Thực hành với **Spring Security, Spring Cache, Caffeine, Redis** và kiểm thử đa tiến trình, các tình huống thu hồi quyền hoặc xóa dữ liệu khi cache không khả dụng.

## 2. Hai sự kiện bảo mật có mục tiêu khác nhau

| Sự kiện | Điều cần bảo đảm | Thời điểm kiểm tra | Sai lầm dễ mắc |
| --- | --- | --- | --- |
| **Thu hồi quyền**: admin bỏ quyền của user A xem hồ sơ B | Các lượt truy cập sau mốc hiệu lực không được phép tiếp tục nhận hồ sơ nếu không còn quyền | Khi xác thực/ủy quyền và trước khi công bố dữ liệu | Chỉ xóa cache hồ sơ, nhưng cache quyết định `ALLOW` vẫn còn |
| **Xóa dữ liệu cá nhân** của subject B | Các bản sao chứa dữ liệu thuộc phạm vi xóa được xử lý theo policy/retention, và không tái tạo trái yêu cầu | Trong toàn bộ lifecycle: ingest, compute, cache, export, backup, restore | Xóa Redis key `profile:B`, nhưng search result, CDN response và backup vẫn chứa B |

Hai việc có thể liên quan: nếu hồ sơ B bị xóa, API không được tiếp tục trả B; nếu A bị thu hồi quyền, hồ sơ B có thể vẫn tồn tại hợp pháp cho các chủ thể được cấp quyền khác. **Không được triển khai “thu hồi quyền” bằng việc xóa toàn bộ bản ghi khách hàng** khi yêu cầu chỉ giới hạn quyền.

### Định nghĩa hợp đồng cụ thể trước khi viết code

- **Mốc hiệu lực của revocation:** sau khi transaction commit, hay sau khi một bước phê duyệt/quy trình hoàn tất?
- **Những request đang chạy:** có được hoàn thành nếu đã được ủy quyền trước commit hay phải kiểm lại trước khi phát stream/file?
- **Đường đọc nào cần kiểm quyền:** REST GET, GraphQL, WebSocket, SSE, export, background job, API gateway, CDN?
- **Phạm vi erasure:** dữ liệu thô, trường PII, cache keys, dữ liệu dẫn xuất, bản export, snapshot, bản sao dự phòng?
- **Ngoại lệ lưu giữ:** có dữ liệu phải giữ theo nghĩa vụ riêng, cần được tách/giới hạn truy cập?
- **Bằng chứng hoàn thành:** ai xác minh, phạm vi nào đã xử lý, hệ thống nào cần theo dõi tiếp?

Một lời hứa “thu hồi ngay” phải được **định nghĩa theo thứ tự các thao tác và mốc quan sát**, không chỉ dựa vào TTL vài giây.

## 3. Các tầng thực sự có thể giữ bản sao

~~~mermaid
flowchart TB
    U[Browser / mobile client] --> CDN[CDN / reverse proxy HTTP cache]
    CDN --> API[Spring Security + API]
    API --> A[L1 Caffeine JVM A]
    API --> B[L1 Caffeine JVM B]
    A --> R[(Redis L2)]
    B --> R
    API --> DB[(Database authoritative)]
    DB --> O[Outbox / durable events]
    O --> C[Cache invalidation consumers]
    C --> A
    C --> B
    C --> R
    API --> Q[Derived search / reports / exports]
    R -. persistence or replication .-> BK[Snapshots / replicas / backups]
    CDN -. copies already sent .-> U
~~~

Trong thực tế có thể thêm service-side cache ở API gateway, report engine, analytics materialization, file preview, email template rendering, browser service worker, edge worker và thiết bị người dùng. **Không phải mọi hệ thống đều có tất cả tầng này**; cần inventory theo kiến trúc thực, không xem sơ đồ là một cam kết đầy đủ.

### Ba câu hỏi cho mỗi tầng

1. **Ai có thể đọc bản sao?** Identity, tenant, quyền, network ACL, credentials.
2. **Ai có thể xóa hoặc làm entry mất hiệu lực?** Một Redis `DEL` không chạm heap App B.
3. **Bản sao có thể xuất hiện lại không?** Loader đang chạy, replica trễ, backup restore, stale HTTP cache hoặc job chạy theo dữ liệu trước khi xóa.

Đừng giới hạn điều tra ở Redis vì đó là cache dễ truy cập nhất. Đường rò dữ liệu có thể xảy ra **trước Redis** (browser/CDN) hoặc **sau Redis** (rendered export/derived cache).

## 4. Thu hồi quyền và xóa dữ liệu là hai bất biến riêng

Ta có thể phát biểu:

**Bất biến truy cập** trong một đường đọc cần revocation chặt:

\[
\text{Serve}(u,r,t) \Rightarrow
\text{AuthorizedCurrent}(u,r,t)
\]

Ở đây \(u\) là principal, \(r\) là resource, \(t\) là mốc kiểm quyền mà contract yêu cầu. Khi quyền đã bị thu hồi có hiệu lực, một cached value chỉ được phục vụ nếu **bước kiểm quyền hiện hành** vẫn hợp lệ. Việc dữ liệu có sẵn trong Caffeine/Redis không phải bằng chứng về quyền đọc.

**Bất biến xử lý dữ liệu thuộc phạm vi xóa**:

\[
\text{ErasureComplete}(s)
\Rightarrow
\text{NoApplicableCopyRemainsWithinDeclaredScope}(s)
\]

Trong đó \(s\) là data subject. Mệnh đề chỉ có ý nghĩa khi đã định rõ **declared scope**, ngoại lệ lưu giữ, thời hạn bản sao dự phòng, các ứng dụng cùng tham gia và cách xác minh. Xóa một key mà không biết những dữ liệu dẫn xuất liên quan **không đủ chứng cứ**.

### Một điểm khác biệt cốt lõi

Version/epoch giúp **từ chối dùng lại** cached entry cũ. Nhưng nếu entry cũ vẫn còn lưu bytes PII trong Redis hoặc snapshot, việc đổi epoch **không hoàn tất erasure**. Ngược lại, xóa hết một cache value không bảo đảm user đã mất quyền ở những đường truy cập khác còn dữ liệu hợp lệ.

## 5. Định nghĩa dữ liệu và độ nhạy cảm trước khi cache

Tạo bảng phân loại dữ liệu và policy. Ví dụ:

| Cache value | Có thể chứa gì? | Policy tham khảo | Lý do |
| --- | --- | --- | --- |
| Public product catalog | Dữ liệu công khai | Cache có TTL, revision, CDN nếu phù hợp | Lợi ích cao, rủi ro riêng tư thấp |
| Hồ sơ cá nhân | Tên, liên hệ, địa chỉ | Chỉ cache khi cần; private/short-lived/strict access | PII, yêu cầu xóa |
| Permission decision `ALLOW/DENY` | Identity, resource, policy state | Revision/epoch, rất thận trọng với ALLOW | Revocation có thể bị trì hoãn |
| Danh sách khách hàng của tenant | Dữ liệu nhiều subjects | Dependency/invalidation theo tenant + membership | Xóa một người ảnh hưởng nhiều pages |
| Search result có snippet cá nhân | Tên/email/tóm tắt | Scope quyền, xóa/refresh theo subject | Derived PII |
| Access token, session secret | Credentials/secret | Tránh cache thô trong kết quả nghiệp vụ; stateful design riêng | Rò quyền ngay cả khi DTO bị xóa |
| Báo cáo tải xuống | Export chứa nhiều bản ghi | Kiểm quyền lúc download, hạn lưu, xóa artifacts | Không phải Redis key đơn |
| Audit record cần lưu theo policy | Metadata có thể liên quan một subject | Tách retention/permission theo policy | Không được xóa hoặc giữ bừa |

**Data minimization** giúp giảm số nơi phải xóa: chỉ cache những trường thực sự cần; không nhét full User entity (bao gồm email/địa chỉ/token) vào cache khi endpoint chỉ cần tên hiển thị hoặc feature flag đã được cho phép.

## 6. Authorization phải nằm đúng bên ngoài cache hit

Một lỗi:

~~~java
@Cacheable(cacheNames = "customerProfiles", key = "#id")
public CustomerDto getCustomer(long id) {
    securityService.checkCanReadCurrentUser(id);
    return repository.loadCustomer(id);
}
~~~

Với Spring Cache proxy, **cache hit có thể bỏ qua toàn bộ method body**, bao gồm `checkCanReadCurrentUser`. Nếu key chỉ là ID, một user khác có thể nhận value mà không qua kiểm quyền.

### Cách tách service

~~~text
Controller
  -> Authenticate principal
  -> Authorization gate: check current rights for resource
  -> Data read service: get protected DTO from cache
  -> Response shaping / security policy
~~~

Một ví dụ kiến trúc:

~~~java
@Service
class CustomerFacade {
    private final CurrentAuthorizationGate auth;
    private final CachedCustomerReader reader;

    CustomerDto get(long customerId, PrincipalContext principal) {
        auth.requireRead(principal, customerId); // mỗi request
        return reader.load(customerId);           // có thể cache hit
    }
}

@Service
class CachedCustomerReader {
    @Cacheable(cacheNames = "customerProfiles", key = "#customerId")
    public CustomerDto load(long customerId) {
        return repository.loadCustomer(customerId);
    }
}
~~~

Đây là **mã minh họa** cần constructors/dependencies/imports, không phải class độc lập biên dịch ngay. `CurrentAuthorizationGate` phải có hợp đồng consistency tương thích revocation; nếu gate cũng dùng cached `ALLOW` stale thì cách tách bean chỉ giải quyết proxy bypass, **chưa giải quyết độ mới của quyền**.

### Hai nơi cần kiểm tra quyền

1. **Trước truy xuất dữ liệu:** không cho người không đủ quyền nhận cached object.
2. **Trước hành động nhạy cảm hoặc khi bắt đầu truyền dữ liệu dài:** tùy mức bảo đảm, có thể cần kiểm lại vì quyền có thể đổi trong lúc xử lý. Không khẳng định recheck mỗi byte là khả thi; định nghĩa rõ semantics cho request in-flight, streaming, tải file và long-lived channels.

## 7. Tại sao TTL không thay thế revocation?

~~~text
10:00:00 Cache quyền (user-A, file-42) = ALLOW, TTL 10 phút.
10:00:10 Admin COMMIT revoke quyền của A.
10:00:11 App B vẫn có ALLOW trong Caffeine L1.
10:05:00 B vẫn trả ALLOW nếu không có epoch/recheck/invalidation.
10:10:00 Entry mới hết hạn.
~~~

Một TTL 10 phút tạo **cửa sổ sai quyền tối đa có thể rất lớn**. Giảm TTL còn 5 giây có thể giảm mức phơi bày nhưng **không bảo đảm “không ALLOW sau commit”**, và dưới tải cao có thể tăng DB/authorization service QPS.

### Phân biệt freshness và permission safety

- **Freshness của hồ sơ:** hồ sơ hiện tại có đổi địa chỉ hay không?
- **Freshness của quyền:** principal hiện còn được xem hồ sơ hay không?
- **Integrity của object:** data bytes có thực sự thuộc đúng resource/tenant?

Một profile DTO v19 hoàn toàn mới vẫn có thể bị phục vụ **sai** nếu user đã bị thu hồi quyền mà app bỏ qua kiểm quyền. Vì vậy invalidation giá trị và invalidation quyết định quyền cần policy tách biệt.

## 8. Key scope: tránh chia sẻ value giữa người dùng và tenant

Cache key phải phản ánh semantic và security boundaries:

~~~text
profile:v3:{tenant}:{resourceId}:{representationVersion}
permission:v2:{tenant}:{principal}:{resource}:{policyEpoch}
report:v5:{tenant}:{queryDigest}:{sourceGeneration}
~~~

Các chuỗi trên chỉ là cấu trúc giải thích, **không khuyến nghị đưa PII/raw token vào Redis key**. Key thực tế nên dùng opaque internal IDs, encoding có cấu trúc hoặc HMAC digest khi threat model yêu cầu che identity.

### Bảng cảnh báo

| Thiết kế key | Vấn đề |
| --- | --- |
| `profile:42` | Có thể trộn tenant khi ID trùng, nếu namespace không cô lập |
| `profile:{tenant}:42` | Tốt hơn về scope, nhưng không tự kiểm quyền từng user |
| `allow:{user}:{resource}` | Không đủ nếu policy/role/group/version thay đổi |
| `allow:{user}:{resource}:{epoch}` | Tốt hơn nếu epoch được resolve đáng tin, không bị stale |
| `report:{queryHash}` | Có thể lẫn tenant/permission/query snapshot |
| `SHA256(email)` | Hash không mã hóa; email phổ biến có thể bị đoán |

Đừng dùng một cache key quá rộng để tối ưu hit rate mà bỏ qua tenant isolation. Nhưng **key chia theo từng user cũng không thay thế authorization** nếu user đó bị revoke giữa hai lần đọc.

## 9. Cache quyết định quyền: rủi ro lớn nhất là ALLOW cũ

Giả sử cache chứa:

~~~text
authz:tenantA:user7:document42 = ALLOW
~~~

Khi admin rút quyền, trả `ALLOW` từ một bản cache cũ **có thể là lỗ hổng kiểm soát truy cập**. Không thể chữa bằng việc chỉ evict `document42` ở Redis nếu decision cache còn giữ `ALLOW`.

| Kết quả | Điều kiện được dùng lại | Khi cache/source lỗi |
| --- | --- | --- |
| `ALLOW` | Chỉ khi còn hợp lệ với policy/epoch và version nguồn theo contract | Không tự chuyển thành ALLOW mặc định |
| `DENY` | Có thể cache giới hạn nếu policy cho phép | Không nhầm lỗi kiểm quyền với quyết định DENY đã xác minh |
| `UNKNOWN` | Chưa xác minh quyền | Không được trả protected value |
| `ERROR/TIMEOUT` | Không có bằng chứng quyền | Fail closed hoặc trả lỗi tạm theo contract |

**Fail closed** nghĩa là không cấp quyền khi không thể xác minh, **không bắt buộc** luôn HTTP 403. Khi kiểm quyền outage, `503` có thể phản ánh trạng thái “không xác minh được” chính xác hơn.

### JWT, session và quyền bị rút

JWT chứa claims roles/scopes có thể đã được phát hành trước khi quyền bị rút. Nếu resource server chỉ tin token chưa hết hạn và không kiểm revocation/epoch, quyền cũ có thể tồn tại tới khi token hết hạn. Xóa Redis permission cache **không sửa claims đã ký**. Với revocation chặt, thiết kế token lifecycle/session revocation, trusted policy version checks và resource authorization phù hợp.

## 10. Security epoch/permission version chặn ALLOW cũ

Một hệ thống có thể gán **monotonic authorization epoch** theo principal hoặc resource policy:

~~~text
tenantA:user7 permissionEpoch = 41

Cached decision:
  principal=user7, resource=document42
  decision=ALLOW, permissionEpoch=41
  policyVersion=rules-v6

Admin revokes -> DB COMMIT permissionEpoch=42.
~~~

Một request cần policy hiện hành phải:

1. Xác minh principal, tenant/resource và **trusted current epoch**.
2. Chỉ tái sử dụng decision cache nếu epoch/policy version phù hợp mốc được chấp nhận.
3. Khi không thể lấy trusted epoch mà contract yêu cầu current rights, **không trả ALLOW cũ**; đi tới nguồn có thẩm quyền hoặc fail closed.
4. Kiểm quyền ngay cả khi profile DTO HIT Caffeine hoặc Redis.

### Epoch không tự đáng tin chỉ vì số tăng

~~~text
DB epoch hiện tại = 42.
App B local cached epoch = 41.
App B cached ALLOW epoch = 41.
App B so sánh 41 == 41 rồi cho phép.
~~~

**So sánh hai giá trị stale vẫn có thể trùng nhau.** Epoch resolver phải quan sát commit theo contract: authoritative read, consistency-guaranteed version service, hoặc protocol có fencing/invalidation đủ mạnh trước khi request được tiếp tục.

Nếu epoch nằm trong **cùng Redis data cache đang bị xóa**, `GET epoch` miss không được coi “epoch=0, không revoke”. Metadata bảo mật bị mất phải có đường xử lý an toàn.

### Chọn phạm vi epoch

- **Per-principal epoch:** thay đổi role/group của một người ảnh hưởng nhiều quyết định.
- **Per-resource ACL revision:** resource đổi quyền, ảnh hưởng nhiều principals.
- **Per-tenant policy generation:** đơn giản invalidate rộng nhưng có thể tạo cold storm.
- **Group membership epoch:** cần khi quyền phụ thuộc nhóm; chỉ tăng user epoch có thể bỏ sót group changes.

Thiết kế epoch phải bao trùm **toàn bộ nguồn ảnh hưởng quyết định quyền**, không tạo cửa hậu bỏ qua policy.

## 11. “Không truy cập sau commit” phải được định nghĩa

~~~text
T1 Request R bắt đầu, policy còn ALLOW.
T2 R vượt authorization gate.
T3 Admin COMMIT revoke.
T4 R bắt đầu gửi response body.
~~~

Nếu contract cho phép request đã được ủy quyền trước commit hoàn thành, R có thể hợp lệ. Nếu yêu cầu **không phát byte protected data nào sau commit**, một gate đầu request chưa đủ: cần cơ chế synchronization/recheck trước công bố, đặc biệt với streaming/file downloads. Đây là mục tiêu mạnh, phải xác định rõ mốc hiệu lực và chi phí khả thi.

### TOCTOU và long-lived workflows

- Background export được enqueue trước revoke, tải về sau revoke → **kiểm lại tại lúc download**.
- WebSocket/SSE vẫn mở sau revoke → cần policy reauthorization/close session.
- Preview được render trước revoke rồi lưu CDN → kiểm quyền khi phục vụ hoặc không cache private artifact ở shared edge.
- Giao dịch bảo mật cần kiểm invariant ở transaction boundary, không chỉ lúc request đầu vào.

Không coi event invalidation bất đồng bộ tự động đáp ứng cam kết linearizable. Đường đọc phải có authority check đủ mạnh hoặc protocol chặn cached ALLOW cũ nếu cần hiệu lực ngay.

## 12. Luồng thu hồi quyền: commit, invalidate, reconcile

~~~mermaid
sequenceDiagram
    participant Admin as Admin / API
    participant Auth as Authorization service
    participant DB as DB transaction
    participant Out as Transactional outbox
    participant Relay as Durable relay
    participant R as Redis L2
    participant A as JVM A Caffeine
    participant B as JVM B Caffeine
    Admin->>Auth: Revoke user7 on document42
    Auth->>DB: UPDATE ACL + increment epoch
    Auth->>Out: INSERT revocation event in same TX
    DB-->>Auth: COMMIT
    Auth-->>Admin: committed epoch 42
    Out->>Relay: Deliver event at least once
    Relay->>R: Evict affected decision/object keys
    Relay-->>A: Invalidate epoch/version
    Relay-->>B: Invalidate epoch/version
    Note over A,B: Reads need authoritative gate
~~~

Sau commit, outbox giữ **durable record** cho việc giao message. Consumer có thể nhận muộn hoặc xử lý trùng, nên phải idempotent, version-aware và có reconciliation. Nếu relay chỉ phát qua non-durable Pub/Sub, App B offline có thể bỏ lỡ; cần checkpoint/event log hoặc đường reconcile phù hợp.

### Giới hạn

Trong khoảng event chưa tới JVM B, cached ALLOW có thể tồn tại:

- Eventual revocation trong một cửa sổ rõ → event + bounded TTL có thể phù hợp.
- Revocation cần hiệu lực mạnh → request vẫn phải kiểm current auth version/source hoặc blocking/fencing protocol.
- Multi-region replicas có lag → đọc epoch từ replica trễ không đủ để chứng minh đã thấy commit.

**Đã lưu event chắc chắn không đồng nghĩa mọi cache áp event đúng tại thời điểm commit.**

## 13. Transactional outbox và sự kiện không theo thứ tự

Một bảng outbox minh họa:

~~~sql
CREATE TABLE authorization_outbox (
    id               UUID PRIMARY KEY,
    tenant_id        VARCHAR(120) NOT NULL,
    aggregate_kind   VARCHAR(60) NOT NULL,
    aggregate_id     VARCHAR(150) NOT NULL,
    auth_epoch       BIGINT NOT NULL,
    event_type       VARCHAR(80) NOT NULL,
    occurred_at      TIMESTAMP WITH TIME ZONE NOT NULL,
    delivered_at     TIMESTAMP WITH TIME ZONE NULL
);
~~~

Trong cùng transaction với thay đổi ACL:

~~~text
BEGIN
  verify admin may revoke
  UPDATE acl ...;
  UPDATE auth_version SET epoch = epoch + 1 ...;
  INSERT authorization_outbox(event metadata, new epoch);
COMMIT
~~~

Consumer thường được thiết kế theo **at-least-once delivery**: sự kiện v42 có thể lặp lại. Nếu nhận v43 rồi mới nhận lại v42, không được **giảm local epoch từ 43 về 42**. Cập nhật generation bằng phép max hoặc atomic compare theo chiều tăng; invalidate idempotent và không tạo ALLOW từ event cũ.

### Không có ACID transaction mặc định giữa DB và Redis

Chuỗi “commit DB rồi DEL Redis” có cửa sổ crash. Chuỗi “DEL Redis trước commit” có thể làm loader đọc v41 từ DB rồi tái nạp bản cũ. Outbox xử lý **durability của thông báo**; đường đọc còn cần **version gate**, đường ghi cache cần **publication fencing**.

### Sự kiện nên chứa tối thiểu

~~~json
{
  "eventId": "event-opaque-427",
  "tenantRef": "tenant-opaque-a",
  "scopeKind": "RESOURCE_ACL",
  "resourceRef": "document-opaque-42",
  "authEpoch": 42,
  "eventKind": "ACCESS_REVOKED",
  "schemaVersion": 2
}
~~~

Không đưa email, số điện thoại, profile đầy đủ hay raw access token vào message khi consumer chỉ cần opaque reference và epoch. Event log bản thân cũng có retention policy.

## 14. Caffeine L1 mỗi JVM: xóa Redis không chạm heap

~~~text
JVM A: permission(user7, doc42)=ALLOW, epoch 41.
JVM B: permission(user7, doc42)=ALLOW, epoch 41.
Redis: same decision=ALLOW, epoch 41.

Admin COMMIT revoke epoch 42.
Redis DEL decision key succeeds.
JVM A receives evict event, drops local ALLOW.
JVM B disconnected, still has local ALLOW.
~~~

Một `@CacheEvict` trên App A không tự xóa `Cache` object của App B. Cần:

- Event tới các local holders qua messaging/durable consumer/reconciliation.
- Local epoch/watermark để từ chối ALLOW cũ.
- Reconciliation khi subscriber reconnect hoặc service restart.
- Bounded local TTL chỉ như **guardrail cho eventual policy**; không thay source gate khi cần immediate revocation.

### Xóa đúng key schema

Nếu read key là `tenantA:document:42:role:viewer` nhưng eviction dùng `document:42`, sự kiện đến đúng pod cũng không xóa entry. Test phải đối chiếu **cache name, tenant, key schema, resource scope, serializer, version** giữa read, put và evict.

### Có nên clear toàn bộ L1?

`cache.invalidateAll()` làm local cache instance không giữ những entries cũ trong phạm vi cache đó, nhưng có thể gây **cache stampede** khi nhiều JVM cùng cold. Khi xử lý lỗ hổng quyền nghiêm trọng, clear rộng có thể phù hợp; vẫn phải có rate/concurrency budget bảo vệ nguồn. Khi có dependency index đáng tin, targeted invalidate giảm tải hơn.

## 15. Redis L2: xóa logical key không xóa cả hệ sinh thái

~~~redis
DEL cache:profile:opaque42
UNLINK cache:profile:opaque42
TTL cache:profile:opaque42
~~~

- `DEL` loại key khỏi keyspace và giải phóng bộ nhớ theo hành vi Redis.
- `UNLINK` làm key không còn lookup được và giải phóng bộ nhớ bất đồng bộ; hữu ích với value lớn.
- `TTL` cho biết thời gian sống còn lại của một key, **không chứng minh mọi bản sao PII đã biến mất**.

Redis `DEL`/`UNLINK` áp dụng lên **đúng key/instance/shard**. Nó không chạm các bản sao đã gửi tới browser, Caffeine ở JVM khác, persisted replica/backup, hoặc derived values dưới những key khác. Redis persistence/replication/eviction/restore cần nằm trong kế hoạch xử lý dữ liệu.

### Redis Cluster

Một key có hash slot. Nếu reverse index và data key cần xử lý **nguyên tử trong một script/transaction**, chúng phải phù hợp ràng buộc **same hash slot** của Redis Cluster. Không viết atomic cross-slot assumption từ Redis standalone rồi đưa thẳng production. Cleanup nhiều keys phải có batch/retry/deadline và kiểm kết quả per-shard.

### Không dùng `KEYS *` làm chiến lược xóa PII production

`KEYS` hoặc quét không giới hạn dễ tạo latency pressure; substring matching cũng không phải dependency mapping. `SCAN` có thể phân trang để giảm blocking nhưng **không tạo snapshot nhất quán**, có thể lặp/bỏ sót khi keyspace thay đổi; cần idempotency và reconciliation. **Ưu tiên index/manifest of dependent keys ngay từ lúc thiết kế cache**.

## 16. Đổi namespace không có nghĩa xóa dữ liệu

~~~text
Old: cache:profile:v2:user42 = PII bytes.
New: cache:profile:v3:user42 = new schema.
~~~

App mới không đọc key v2, nhưng **v2 vẫn có thể tồn tại** tới TTL/eviction hoặc trong persistence/backup. Đây là **logical invalidation**, không phải data erasure. Cần namespace retirement/cleanup có theo dõi nếu policy xóa bao trùm bản cũ; không báo hoàn tất chỉ vì ứng dụng không tham chiếu v2.

### Permission epoch trong key

~~~text
allow:user7:doc42:epoch41
allow:user7:doc42:epoch42
~~~

Epoch mới giúp tránh đọc `ALLOW` cũ **nếu current epoch resolver đúng**, nhưng key cũ vẫn có thể chứa identity/metadata nhạy cảm. Nếu erasure bao trùm decision cache, phải xử lý key cũ, không chỉ chờ namespace chuyển.

## 17. Bài toán xóa dữ liệu cá nhân: tìm mọi nơi subject xuất hiện

Một subject `person-opaque-42` có thể xuất hiện trong các value:

~~~text
profile:{subject}
contacts:{tenant}:{subject}
search:{tenant}:{queryDigest}:{page}
recent-activity:{tenant}:{viewer}
recommendations:{tenant}:{viewer}
report:{tenant}:{reportId}
export:{tenant}:{artifactId}
thumbnail:{mediaId}
permission:{viewer}:{resource}
~~~

Không chỉ key chứa `subject` mới có dữ liệu của subject. Một cached search page có thể nhúng tên/email trong response JSON nhưng key chỉ là `search:tenantA:queryHash:page1`. Một recommendation hoặc report được tổng hợp từ dữ liệu cá nhân có thể cần đánh giá **dữ liệu dẫn xuất còn nhận diện subject không** và phạm vi xóa áp dụng.

### Bảng inventory bản sao

| Hạng mục | Metadata cần biết | Chiến lược xử lý |
| --- | --- | --- |
| Direct profile cache | Subject ID, tenant, key schema, owner | Targeted invalidation/erasure |
| Query/search result | Query generation, membership/dependency | Invalidate group hoặc regenerate từ nguồn đã xóa |
| Report/analytics cache | Dataset snapshot, contributors, retention | Recompute/erase/anonymize theo policy |
| Caffeine L1 | JVMs/regions, cache names, local generations | Broadcast + reconciliation/fencing |
| Redis L2 | Keys/indexes/namespace/shards | Targeted delete + retries + verification |
| HTTP/CDN cache | URL, auth scope, browser/private rules | Purge edge, short/no-store; client copies có giới hạn điều khiển |
| Export/file preview | Artifact ID, object store, download URLs | Revoke access + delete artifact có tracking |
| Logs/traces/debug dumps | Field names, retention, access controls | Minimization/redaction/retention workflow |
| Replicas/snapshots/backups | Persistence type, expiry/restore procedure | Isolation, expiry/crypto erasure nơi khả thi, restore reconciliation |
| Downstream consumers | System owner, contractual scope | Erasure event/acknowledgement theo quy trình |

Không thể chứng minh đầy đủ bằng một lệnh `SCAN profile:*`. Cần **dòng dữ liệu và dependency mapping** từ lúc tính/copy/đưa ra bên ngoài.

## 18. Thiết kế dependency index cho xóa theo subject

Một hệ thống lưu metadata tối thiểu về cached entries:

~~~text
subject-cache-index:
  subject opaque-42 ->
    [profile-key-v3,
     search-group-catalog-tenantA-v8,
     report-artifact-opaque99]
~~~

Đây là **mô hình logic**, không phải yêu cầu mọi mapping phải nằm trong Redis. Dùng metadata store có độ bền tương xứng với yêu cầu erasure; nếu index duy nhất nằm trong Redis rồi Redis bị xóa, hệ thống sẽ mất danh sách những bản sao cần xử lý.

### Reverse index cũng có vòng đời riêng

- Index chứa subject reference, có thể bản thân là personal data/pseudonymized data cần retention.
- Khi cache put và index update không atomic, có thể **orphan cache value** không xuất hiện trong index.
- Khi key expire/evict, index có thể còn stale references; cleanup nên idempotent.
- Query membership thay đổi do INSERT/DELETE: chỉ lưu danh sách **record đã có trong result** chưa chắc bao phủ group/query cần invalidation.
- Một entry có thể phụ thuộc nhiều subjects; xóa theo từng subject có thể cần **invalidate toàn bộ entry rồi recompute** thay vì chỉ xóa một phần JSON.

### Ba cách tìm dependents

1. **Deterministic key derivation:** từ subject + namespace biết chính xác direct keys.
2. **Dependency manifest/reverse index:** cache admission ghi key + subject/group contributions.
3. **Group/generation invalidation:** resource không có direct key theo subject, đổi query generation để mọi old-group results bị coi invalid; vẫn cần cleanup bytes nếu erasure yêu cầu.

Nhiều tổ chức kết hợp cả ba. Một solution chỉ đổi group generation nhưng không xóa old values **không phải** cơ chế erasure hoàn chỉnh.

## 19. Vòng đời một yêu cầu erasure có kiểm soát

~~~mermaid
flowchart TD
    A[Receive request + verify scope/identity] --> B[Assess retention exceptions and legal holds]
    B --> C[Mark subject state DELETION_PENDING with generation]
    C --> D[Block new exposure and cache repopulation]
    D --> E[Commit authoritative delete or permitted transformation]
    E --> F[Durable erasure events to dependent systems]
    F --> G[Evict local, Redis, CDN, derived artifacts]
    G --> H[Verify acknowledgements, residual copies, restore controls]
    H --> I{All declared requirements met?}
    I -->|No| J[Retry/escalate with bounded workflow]
    J --> H
    I -->|Yes| K[Record minimal completion evidence]
~~~

Một workflow thường có trạng thái:

~~~text
REQUESTED -> VALIDATING -> RESTRICTED/PENDING
          -> DELETING -> VERIFYING
          -> COMPLETED / EXCEPTION / NEEDS_MANUAL_REVIEW
~~~

Không phải mọi loại dữ liệu đều được xóa vật lý tức thì; có thể có yêu cầu lưu giữ bắt buộc, retention windows, hoặc dữ liệu đã được chuyển cho bên khác. Workflow phải phản ánh **phạm vi và ngoại lệ thực**, không trả “đã xóa toàn bộ vĩnh viễn” chỉ vì job Redis thành công.

### Mốc bảo vệ quan trọng

Khi yêu cầu hợp lệ được đưa vào `RESTRICTED/PENDING`, những đường xử lý có thể phải **ngăn lộ dữ liệu mới** trước khi background deletion hoàn tất. Trạng thái này phải có authority đủ tin cậy; không đặt duy nhất trong một local Caffeine entry có thể stale hoặc trong Redis data cache có thể bị flush.

## 20. Không tái nạp dữ liệu đang chờ xóa: deletion fence

Một race điển hình:

~~~mermaid
sequenceDiagram
    participant R as API reader
    participant DB as Database
    participant D as Deletion worker
    participant C as Redis / Caffeine
    R->>DB: Load subject B profile v17
    DB-->>R: Profile v17
    D->>DB: Commit state DELETION_PENDING epoch 18
    D->>C: Delete keys containing subject B
    R->>C: Publish old profile v17 after deletion
    Note over C: Stale PII reappeared unless fenced
~~~

**Xóa key sau commit là cần nhưng chưa đủ**, vì loader bắt đầu trước đó có thể hoàn tất và `SET` lại key. Trước publication, ứng dụng phải kiểm tra liệu subject vẫn eligible để cache, và phải ngăn publish khi generation/erasure epoch đã đổi.

### Mô hình eligibility

\[
\text{MayPublish}(value,s) \Rightarrow
\text{NotRestricted}(s)\ \land\
\text{ValueGeneration}\geq\text{MinimumAllowedGeneration}(s)
\]

Trong các hệ thống có concurrency, bước kiểm soát này phải **không bị race** với thay đổi trạng thái xóa. Chỉ kiểm `NotRestricted` ở DB rồi gửi Redis `SET` ở một lệnh riêng có thể bị xen một deletion commit giữa hai bước.

### Các lựa chọn kỹ thuật

- **Generation/epoch fencing** với một nơi so sánh version đáng tin và atomic conditional publication.
- **Tombstone/deny marker** trong namespace điều khiển có lifecycle khác data cache; Redis data cache loss không được tự biến tombstone thành “được phép ghi”.
- **Immutable generation keys** giúp tách cũ/mới, nhưng vẫn cần cleanup dữ liệu PII dưới key cũ.
- **In-flight job cancellation** cho stream/export computation đang đọc subject, kết hợp kiểm tra lại trước phát output.
- **Post-delete reconciliation sweep** phát hiện và dọn residual writes khi atomic cross-system không khả thi.

Không có một Redis Lua script duy nhất làm transaction đồng bộ với trạng thái erasure trong relational DB. Cần định nghĩa **thứ tự commit, guarantee của fence, read/write gates và verification window**.

## 21. Tombstone có thể là metadata nhạy cảm

Một tombstone như `subjectB=DELETED, deletionEpoch=18` giúp chặn stale repopulation khi các giá trị cũ trong backup/replica được khôi phục. Tuy nhiên:

- Tombstone không nên chứa đầy đủ PII mà yêu cầu xóa đang cố loại bỏ.
- Dùng opaque reference; policy quy định retention tối thiểu đủ để chống resurrect.
- Tombstone store phải có độ bền và khả năng kiểm tra phù hợp; nếu cũng bị xóa cùng Redis cache thì fence mất.
- Khi xóa tombstone quá sớm, một archived event/job/backup cũ có thể tái tạo dữ liệu.
- Với system không thể giữ ngay cả subject identifier dài hạn, phải thiết kế **replay/restore prevention** và retention phù hợp mà không vi phạm scope xóa.

Không áp một tombstone vĩnh viễn cho tất cả tình huống theo bản năng; retention và căn cứ lưu giữ cần được xác định bằng chính sách dữ liệu có thẩm quyền.

## 22. Xóa Redis key đúng nhưng vẫn còn cached search result

Ví dụ:

~~~text
profile:tenantA:subject42 -> {name: "Synthetic A", phone: "..."}
search:tenantA:prefix-s:page1 -> [{subject42, name}, {...}]
team-roster:tenantA:team7 -> [{subject42, name}, ...]
report:tenantA:monthly:v5 -> contains subject42 row
~~~

Sau khi xóa `profile:tenantA:subject42`, các entry thứ hai và thứ ba có thể tiếp tục làm lộ thông tin. Nếu xóa subject khỏi database, những cached values dẫn xuất **phải bị invalidated/regenerated hoặc xử lý trường dữ liệu** theo policy. Với report aggregate, cần xét liệu dữ liệu còn nhận diện subject trực tiếp hoặc gián tiếp.

### Query membership và reverse dependencies

Nếu một kết quả tìm kiếm chứa subject42, có thể invalidate group `search:tenantA` hoặc tất cả keys được index tới subject. Nhưng xóa/restrict subject còn có thể làm thay đổi thứ tự hoặc phân trang (một record khác được đẩy vào page1), nên **xóa đúng một JSON element** không luôn đủ để có result hợp lệ.

### Không copy stale source khi regenerate

Một worker re-render từ replica trễ có thể tạo lại thông tin trước khi source deletion lan tới replica. Dùng snapshot/source watermark hoặc fence có thẩm quyền; không tuyên bố “đã recompute” tương đương “đã xóa subject khỏi result”.

## 23. HTTP cache, CDN và bản sao ở thiết bị người dùng

Một controller trả profile:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=600, s-maxage=1200
ETag: "profile-v17"
Content-Type: application/json
~~~

Đây là policy **rủi ro** với nội dung cá nhân hoặc phụ thuộc quyền. Browser và shared cache có thể giữ response trong freshness window; xóa Redis không thể thu hồi response HTTP đã được phát.

### Hướng tiếp cận bảo thủ

Với nội dung riêng tư/nhạy cảm:

~~~http
Cache-Control: private, no-store
~~~

`no-store` yêu cầu cache tuân thủ không lưu response theo semantics HTTP, và `private` cấm shared cache lưu trong trường hợp áp dụng. Tuy nhiên **gửi header mới không tự xóa những bản sao trước đó đã được lưu dưới policy cũ**. Cần đánh giá purge/CDN config, client/server logs và những file đã tải về theo khả năng kiểm soát thực tế.

### `no-cache` không có nghĩa không lưu

`Cache-Control: no-cache` cho phép store nhưng bắt tái xác minh trước reuse. Với PII không muốn cache lưu, thường cân nhắc `no-store` thay vì lầm tưởng `no-cache` tương đương. `max-age=0` cũng không giống lệnh xóa mọi cached copy.

### CDN purge có giới hạn

Purge CDN URL/tag có thể xóa hoặc vô hiệu hóa những entry trên edge do nhà cung cấp quản lý, nhưng:

- Không buộc browser đang giữ fresh response xóa local copy.
- Có propagation delay và kết quả API/edge theo provider.
- Không tự xóa response đã download, screenshot hay files bên ngoài phạm vi quản lý.
- Không chứng minh Redis/Caffeine/search cache đã loại PII.

Đối với protected content, **xác minh quyền tại origin/edge theo đúng trust boundary và tránh shared caching sai** quan trọng hơn chỉ dựa vào purge mỗi lần revoke.

## 24. Các response gián tiếp và HTTP validators cũng cần kiểm soát

Một ETag có thể biểu đạt version/resource; `304 Not Modified` báo client có thể dùng body đã cache. Sau revoke, server **không được trả 304** chỉ vì cached DTO vẫn có cùng ETag mà bỏ qua kiểm quyền.

~~~text
T1 Browser A giữ profile với ETag "v17".
T2 Admin revoke A, DB auth epoch tăng.
T3 Browser gửi If-None-Match: "v17".
T4 Origin phải kiểm auth current trước khi xét 304.
~~~

Nếu server chỉ so ETag với Redis stale rồi trả 304, nó có thể xác nhận lại việc dùng body cũ trái policy. `304` là kết quả của conditional HTTP validation, **không phải một đường bỏ qua authorization**.

### Cache keys và Vary

Một CDN shared cache có thể trộn user A/B nếu cùng URL `/api/me` nhưng cache policy/key không phân biệt identity. `Vary` có thể ảnh hưởng cache key theo request headers, **nhưng không thay thế authorization và không mặc nhiên làm private response an toàn**. Không nên đưa raw bearer token vào CDN cache key/log nếu có thể tránh lưu private response.

### Service worker và ứng dụng mobile

Browser service worker, native HTTP client, offline storage và local database có thể duy trì bản sao ngoài `Cache-Control` HTTP chuẩn. Muốn hỗ trợ xóa trong ứng dụng do tổ chức quản lý, cần giao thức riêng cho session logout, revocation/erasure events và local storage cleanup. Không thể cam kết xóa tuyệt đối từ mọi thiết bị **đã mất kết nối** khi server không có quyền điều khiển thiết bị.

## 25. Bản sao trong logs, tracing, metrics và file export

Một response cache có thể đã bị xóa đúng, nhưng dữ liệu vẫn nằm trong:

- HTTP access logs chứa query parameters có email/số điện thoại.
- Application error logs in full request/response body.
- APM traces, span attributes, session replay hoặc debug dumps.
- Redis AOF/RDB snapshots, database backups và log shipping.
- Exported CSV/PDF, generated thumbnails, search index documents.
- Queue payloads, retry/dead-letter messages, scheduled jobs.
- Browser local storage, analytics events hoặc third-party services.

**Đừng tạo thêm PII trong audit chỉ để chứng minh đã xóa PII.** Dùng opaque job ID, category/scope, thời gian, checks và kết quả có kiểm soát; retention và quyền đọc của chính audit evidence phải được định nghĩa.

### Chủ động giảm nơi lưu

Trước khi xây pipeline xóa phức tạp, giảm rủi ro bằng cách:

1. Không cache toàn bộ User entity nếu không cần.
2. Không log body chứa PII/token mặc định.
3. Tách dữ liệu public khỏi dữ liệu phụ thuộc quyền.
4. Dùng short retention cho derived cache nhạy cảm.
5. Hạn chế ghi temporary files trên disk của pod/container.
6. Kiểm soát export lifecycle và signed URL/permission checks.

Giảm diện tích dữ liệu cần xóa thường dễ bảo đảm hơn việc tạo rất nhiều bản sao rồi cố tìm lại sau.

## 26. Redis persistence, replicas và backup retention

Một key `DEL` thành công nghĩa là key **không còn lookup được từ Redis data path tương ứng**, không tự chứng minh bytes của value không còn trong memory pages, snapshots, replicas, backups hay storage layer dưới nó. `UNLINK` còn có giải phóng memory bất đồng bộ.

~~~text
10:00 Redis snapshot chứa profile subject42.
10:05 Authoritative DB đánh dấu subject42 deleted.
10:06 Redis DEL key và API trả 404 theo policy.
10:10 Redis restore snapshot 10:00 nếu không kiểm soát.
      Old profile có thể được tái tạo.
~~~

### Cần có chính sách restore và retention

- Backup/snapshot retention bao lâu và ở region nào?
- Khi restore, làm cách nào **replay erasure ledger/tombstone/fence** trước khi mở đường đọc?
- Replica/persistence có đồng bộ và xác nhận theo guarantee nào?
- Có dữ liệu bị giữ lại do legal hold hoặc retention exception không?
- Khi backup hết hạn, deletion/rotation có bằng chứng và owner nào?
- Có thể áp mô hình encryption key destruction một cách hợp lệ không?

Một workflow có thể báo **đã chặn phục vụ và xóa online copies**, đồng thời theo dõi **backup retention/expiry pending**. Không nhập hai trạng thái vào một “xóa vĩnh viễn” thiếu căn cứ.

### Restore guard

Quy trình khôi phục không được chỉ chạy `RESTORE` rồi mở API ngay. Cần đồng bộ current deletion/revocation state, áp policy chặn subject đã xóa, kiểm schema/generation và dọn restored copies trước khi cho phép phục vụ protected requests. Chọn fail closed nếu ledger/trust state không khả dụng.

## 27. Mã hóa và crypto-erasure: điều kiện áp dụng

Mã hóa cached value at rest/in transit là một lớp bảo vệ khi bytes bị lộ. Nhưng **mã hóa không tự xóa plaintext đã xuất hiện ở browser, memory, logs hay file export**, cũng không chặn một app còn key giải mã tiếp tục trả value.

Một mô hình có thể hỗ trợ crypto-erasure:

~~~text
Sensitive value -> encrypt with per-subject data key (DEK)
DEK wrapped by managed key service (KEK)
Erasure -> disable/destroy DEK availability according to policy
Old ciphertext -> unusable if no usable key copies remain
~~~

Để tuyên bố key destruction có tác dụng, phải đảm bảo:

- Mọi bản sao thuộc phạm vi thực sự được mã hóa dưới khóa cần hủy.
- Không còn plaintext copies ngoài scope encryption.
- Không còn bản DEK/unwrap key khả dụng trong backup, JVM heap cache, key replicas hoặc escrow ngoài ý muốn.
- Các job in-flight có plaintext không thể republish.
- Rotation, recovery, legal retention và key-lifecycle controls được thiết kế/test.

**Crypto-erasure không phải phép màu** và không phải phương án mặc định duy nhất. Nếu dữ liệu có retention exception, key destruction còn có thể xung đột nghĩa vụ truy xuất sau này. Chọn kỹ thuật cùng bộ phận privacy/security có thẩm quyền.

## 28. Bằng chứng xóa: đo phạm vi, không chỉ đếm Redis DEL

Một lệnh `DEL` trả số lượng keys đã bị xóa, nhưng:

- Key không có tại thời điểm DEL vẫn có thể có bản sao khác.
- Key có thể được loader tái nạp sau DEL.
- Search/report derived cache có key khác.
- Một số consumers đang offline hoặc chưa apply event.
- Backup retention có thể còn hiệu lực.

Một workflow nên ghi trạng thái tối thiểu, ví dụ:

~~~json
{
  "erasureRequestRef": "opaque-request-871",
  "scopeVersion": "profile-erasure-v2",
  "sourceState": "RESTRICTED",
  "onlineCacheCleanup": "VERIFIED",
  "derivedArtifactCleanup": "VERIFIED",
  "consumerReconciliation": "PENDING",
  "backupRetention": "EXPIRY_PENDING",
  "completed": false
}
~~~

Đây là **schema minh họa**, không phải một yêu cầu quản trị thống nhất cho mọi tổ chức. Khi còn consumer chưa hoàn thành hoặc backup còn trong phạm vi phải xử lý, không đánh dấu `completed=true` chỉ vì online Redis/Caffeine đã sạch.

### Thế nào là “verified”?

- Consumer đã ack đúng event/scope/generation và checkpoint được lưu bền.
- Không còn key/value thuộc các namespace/scope biết được trong online cache tại mốc kiểm tra.
- Request sau erasure **không tái tạo** subject (read/write fence pass).
- Derived artifacts/exports đã bị gỡ hoặc xử lý đúng.
- Backup/restore chính sách có bằng chứng theo owner/retention, không chỉ lời nói.
- Có thử fault-injection để xác minh index/manifest không bỏ sót khi concurrent writes.

“Verified” là mức bằng chứng trong **declared scope** với các giả định kiểm chứng đã nêu, không phải lời khẳng định tuyệt đối rằng không thể tồn tại một bản copy ở bất kỳ nơi nào.

## 29. Java/Spring: kiểm quyền bên ngoài cached method

Một thiết kế bắt đầu từ **trusted principal** được xác thực, **tenant scope** được server xác minh và **read gate có consistency contract**:

~~~java
record PrincipalContext(
    String principalRef,
    String tenantRef
) {}

record CustomerKey(
    String tenantRef,
    String customerRef
) {}

record ProtectedCustomer(
    CustomerDto dto,
    long sourceVersion,
    long erasureGeneration
) {}

interface AuthoritativeAccessGate {
    void requireCurrentRead(
        PrincipalContext principal, CustomerKey resource);
}

interface SubjectStateGate {
    void requireNotRestricted(CustomerKey subject);
}
~~~

Hai gates ở trên **không được mặc nhiên trả ALLOW từ Redis đã mất epoch**. Tùy contract, chúng có thể đọc primary database/policy service đủ mạnh, hoặc version service bảo đảm đã quan sát commit revocation. Khi không xác minh được, trả lỗi tạm hoặc fail closed theo API policy.

### Facade luôn đi qua gate

~~~java
@Service
class SecuredCustomerFacade {
    private final AuthoritativeAccessGate accessGate;
    private final SubjectStateGate subjectGate;
    private final CachedCustomerReader cacheReader;

    SecuredCustomerFacade(
            AuthoritativeAccessGate accessGate,
            SubjectStateGate subjectGate,
            CachedCustomerReader cacheReader) {
        this.accessGate = accessGate;
        this.subjectGate = subjectGate;
        this.cacheReader = cacheReader;
    }

    CustomerDto get(PrincipalContext principal, CustomerKey key) {
        if (!principal.tenantRef().equals(key.tenantRef())) {
            throw new AccessDeniedException("Tenant mismatch");
        }

        accessGate.requireCurrentRead(principal, key);
        subjectGate.requireNotRestricted(key);

        ProtectedCustomer entry = cacheReader.load(key);

        // Read-side fence: reject if erasure state changed.
        subjectGate.requireNotRestricted(key);
        return entry.dto();
    }
}
~~~

Đây là **mã thiết kế**; dependencies, DTO, exceptions và `sourceVersion` checks cần triển khai phù hợp Spring Security/runtime. Kiểm `subjectGate` hai lần giảm một số race, nhưng **không tự chứng minh atomicity với commit xóa**. Cam kết không phát output sau một mốc tuyệt đối cần protocol synchronization/linearization, không dựa vào hai reads riêng lẻ.

### Cached data bean tách biệt

~~~java
@Service
class CachedCustomerReader {
    private final CustomerRepository repository;

    CachedCustomerReader(CustomerRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "customerProfiles",
        key = "@protectedCustomerKeyFactory.keyOf(#p0)"
    )
    public ProtectedCustomer load(CustomerKey key) {
        return repository.loadProtectedCustomer(key);
    }
}
~~~

Ví dụ factory dùng **opaque IDs** và length-prefix để tránh nhập nhằng khi các trường có dấu phân cách:

~~~java
@Component
class ProtectedCustomerKeyFactory {
    public String keyOf(CustomerKey key) {
        String tenant = Objects.requireNonNull(key.tenantRef());
        String subject = Objects.requireNonNull(key.customerRef());
        return "customerProfiles:v4:"
            + tenant.length() + ":" + tenant + ":"
            + subject.length() + ":" + subject;
    }
}
~~~

Đây là encoding dựa trên Java String length (UTF-16 code units); để dùng chung nhiều ngôn ngữ/runtime cần một canonical byte protocol có version được kiểm thử. Nếu opaque IDs không đủ che danh tính theo threat model, có thể dùng HMAC với secret quản lý an toàn. **Key factory không thay authorization hay erasure mapping**. Không cho endpoint khác gọi thẳng `CachedCustomerReader` rồi bypass `SecuredCustomerFacade`; tốt nhất là package/API boundary khiến mọi protected route đi qua secure service.

### Spring Security advisor order

`@PreAuthorize` có thể hữu ích, nhưng khi kết hợp authorization annotation với `@Cacheable` trên cùng method, cần **kiểm tra thứ tự advice** và bảo đảm cache hit không bypass auth. Tách facade có ưu điểm dễ audit: security gate chạy rõ ràng **trước** bean có cache. Test qua Spring proxy thực, không chỉ gọi class bằng `new`.

## 30. Spring CacheErrorHandler: lỗi cache không biến thành ALLOW

| Operation | Khi lỗi | Phản ứng cần cân nhắc |
| --- | --- | --- |
| `get` profile cache | Không lấy được value | Có thể nạp nguồn trong budget, **nhưng vẫn authorize** |
| `put` profile cache | Không lưu được bản sao mới | Có thể trả dữ liệu nguồn hợp lệ, ghi lỗi cache |
| `evict` permission/profile cache | Bản cũ có thể còn | Alert, durable retry/reconcile; không giả định revoke đã propagated |
| `clear` cache vùng | Một số instances/keys còn | Kiểm scope, kết quả từng node; fail closed khi phụ thuộc |
| `get` authorization epoch | Không xác minh policy hiện hành | **Không default ALLOW**; source fallback hoặc fail closed |

Một handler minh họa:

~~~java
@Configuration
@EnableCaching
class CacheErrorPolicy implements CachingConfigurer {
    private final CacheSecurityMetrics metrics;

    CacheErrorPolicy(CacheSecurityMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public CacheErrorHandler errorHandler() {
        return new CacheErrorHandler() {
            @Override
            public void handleCacheGetError(
                    RuntimeException e, Cache cache, Object key) {
                metrics.getError(cache.getName());
                // Source fallback phải có authorization và load budget.
            }

            @Override
            public void handleCachePutError(
                    RuntimeException e, Cache cache,
                    Object key, Object value) {
                metrics.putError(cache.getName());
                // Không đổi result nguồn thành default value.
            }

            @Override
            public void handleCacheEvictError(
                    RuntimeException e, Cache cache, Object key) {
                metrics.evictError(cache.getName());
                throw e;
            }

            @Override
            public void handleCacheClearError(
                    RuntimeException e, Cache cache) {
                metrics.clearError(cache.getName());
                throw e;
            }
        };
    }
}
~~~

Snippet cần imports và `CacheSecurityMetrics` do ứng dụng định nghĩa. **Throw exception trong handler không rollback một DB transaction đã commit.** Phải có durable retry + version gate độc lập. Nếu handler nuốt cache GET error, target method có thể chạy trong cache interceptor phù hợp; vẫn **không được bỏ qua authorization và source bulkhead**.

## 31. Spring proxy/self-invocation và invalidation sau commit

~~~java
@Service
class RiskyService {
    @CacheEvict(cacheNames = "customerProfiles", key = "#key")
    public void evict(CustomerKey key) { }

    public void erase(CustomerKey key) {
        repository.delete(key);
        this.evict(key); // self-invocation: bypass Spring proxy.
    }
}
~~~

Trong proxy mode, `this.evict` không đi qua `CacheInterceptor`. Ngoài ra, evict **trước DB commit** có thể tạo race nạp lại dữ liệu từ nguồn chưa xóa.

### Hướng sửa

- Tách invalidation thành Spring bean khác rồi gọi qua proxy, hoặc dùng cache adapter trực tiếp.
- Gắn event ở after-commit timing; không phát trước commit rồi giả định không rollback.
- Khi event không được phép mất, dùng **transactional outbox cùng DB transaction**; `@TransactionalEventListener(AFTER_COMMIT)` đơn lẻ có gap nếu process crash sau commit.
- Kiểm thử Spring Security checks và transaction boundary qua proxy.
- Redis DEL failure sau commit **không thể rollback source delete chỉ bằng throw exception**.

**Đừng đánh dấu erasure COMPLETE khi một method `@CacheEvict` vừa return.** Cần xác minh mọi cache instance/derived artifact/restore policy trong phạm vi.

## 32. Redis: dependency manifest và xóa có giới hạn

Một kiến trúc có **durable erasure manifest** trong source metadata store:

~~~text
ErasureManifest(requestRef, subjectRef, generation)
  -> directProfileKeys: [opaque-k1, opaque-k2]
  -> dependentGroups: [search-tenantA, reports-tenantA]
  -> cachedArtifacts: [opaque-artifact9]
  -> consumerTargets: [app-A, app-B, search, CDN, export]
~~~

Consumer xử lý:

~~~text
for each direct key in manifest batch:
    UNLINK key (or DEL when semantics appropriate)
    record per-batch outcome
for each dependent group:
    bump invalidation generation
    purge known keys or affected artifacts
    schedule controlled cleanup of old bytes
ack only when required work and checks succeed
~~~

**Manifest bền** giúp không phụ thuộc vào Redis reverse index duy nhất. Redis set index có thể tăng tốc khi dataset còn nguyên, nhưng khi Redis mất dữ liệu hoặc index chưa ghi kịp, cần fallback từ nguồn có thẩm quyền và reconciliation.

### Xóa nhóm lớn theo batch

- Dùng bounded batch size, rate limit và deadline; không scan millions keys ngay trong HTTP thread.
- Thử lại idempotent, đo errors theo shard/region.
- Khi Redis Cluster, chú ý same-slot nếu cần atomic update index/value.
- Không dựa vào pattern khớp raw user ID để phát hiện mọi derived copy.
- Có **tombstone/fence** chống loader cũ publish lại PII trong lúc sweep.
- Khi Redis outage, ghi trạng thái `PENDING_RETRY` và dùng gate ngăn serve; **không báo online erasure hoàn tất**.

### Erasure và cache stampede

Một subject có thể xuất hiện trong hàng nghìn cached query pages. Clear toàn bộ groups tạo source QPS lớn; cần **rate/concurrency budgets** và selective repopulation. Tuy nhiên không phục vụ PII cũ chỉ để giữ cache hit rate. Nếu chưa thể tạo kết quả mới an toàn, trả bounded error hoặc kết quả đã được recompute/verified.

## 33. Opaque key và HMAC: giảm rò dữ liệu qua keyspace

Ví dụ key sai:

~~~text
customer:synthetic42@example.test:profile
permission:raw-bearer-token-secret:document42
~~~

Redis keys có thể xuất hiện trong command tracing, monitoring, dumps, incident exports và logs. Dù value được mã hóa, **key tự nó có thể tiết lộ danh tính hoặc token**.

### Thiết kế tốt hơn

~~~text
canonical fields:
  namespace version + tenant opaque ID
  + subject opaque ID + resource opaque ID
  + schema/policy revision

server derives:
  key = "customer:v4:" + HMAC-SHA256(secret, canonicalBytes)
~~~

- Dùng canonical encoding có độ dài/kiểu để tránh separator collision.
- HMAC giảm khả năng đoán digest từ input entropy thấp khi secret được bảo vệ.
- Secret rotation cần versioned namespace và cleanup/restore plan.
- **Hash/HMAC không xóa cached value**, không thay authorization, encryption hay Redis ACL.
- Không dùng raw key/digest làm metric label gây cardinality cao.
- Subject mapping phục vụ erasure phải tồn tại đủ bền và được bảo vệ riêng; nếu chỉ giữ opaque hash nhưng không thể map subject → keys, việc xóa mất khả năng xác định đích.

### Khi key không chứa subject ID

Search/report caches thường không có subject ID trong key nhưng **value chứa dữ liệu subject**. HMAC key không giúp phát hiện dữ liệu dẫn xuất; cần manifest, contributor mapping hoặc group invalidation.

## 34. Redis data loss, replica lag và multi-region

Một hệ thống nhiều vùng:

~~~text
Region A: authoritative DB primary + Redis A + Caffeine A.
Region B: DB replica + Redis B + Caffeine B.
~~~

Admin revoke hoặc erasure commit ở A. Nếu B vẫn đọc epoch cũ từ DB replica hoặc Redis B chưa nhận event, B có thể tiếp tục trả data. Đảm bảo `DEL` ở Redis A **không đủ**.

### Các lựa chọn theo hợp đồng

1. **Revocation cần mạnh:** route authorization checks tới nguồn policy có consistency phù hợp, hoặc protocol đồng bộ/deny gate; fail closed khi không thể xác minh.
2. **Eventual revocation có cửa sổ hữu hạn:** công bố bound, dùng event + TTL + reconciliation; đo lag và không tuyên bố tức thời.
3. **Erasure:** phát durable events tới mọi regions, consumers và backup/restore controllers; theo dõi acknowledgements, không báo hoàn tất khi B còn pending.
4. **Data residency:** tránh tạo thêm cross-region cached copies PII ngoài phạm vi được phép chỉ để tối ưu warm-up.
5. **Failover:** trước khi mở traffic vùng dự phòng, replay/check current permission epoch và erasure fences.

### Replication không phải authoritative read

Redis replication/failover có thể có lag; DB read replica cũng vậy. Một policy epoch hoặc cached value từ replica không mặc nhiên là **authoritative latest**. Với request nhạy cảm, đây là nguy cơ correctness/security, không chỉ vấn đề độ trễ.

## 35. Ma trận xử lý khi từng thành phần thất bại

| Sự cố | Revocation requirement | Erasure requirement | Hành vi an toàn |
| --- | --- | --- | --- |
| Redis GET timeout | Không xác nhận ALLOW cũ | Không suy đã mất PII | Authority fallback trong budget hoặc fail closed |
| Redis DEL fail sau commit | Ngăn cached ALLOW cũ còn được dùng | Dữ liệu có thể còn trong Redis | Durable retry, alert, pending status |
| App B missed Pub/Sub | Gate version không được dùng epoch cũ | L1 có thể giữ PII | Reconcile/epoch fence; chưa ack completion |
| Caffeine L1 vẫn HIT | Mỗi request vẫn kiểm quyền | Không được trả subject pending/deleted | Read fence trước công bố |
| DB authorization primary down | Không có bằng chứng ALLOW hiện tại | Không xóa source bằng suy đoán | Fail closed hoặc error tạm |
| DB read replica lag | Epoch v41 có thể sai sau commit v42 | Có thể tái tạo profile đã xóa | Chuyển nguồn đủ watermark hoặc lỗi bounded |
| Redis namespace đổi | Old ALLOW không được đọc theo epoch mới | Old PII bytes còn trong key v2 | Cleanup keys/versions riêng |
| CDN purge timeout | Origin/edge không được chia sẻ dữ liệu sai quyền | Edge bản cũ có thể còn | Pending purge + strict cache policy |
| Browser offline cached copy | Không thể ép browser offline reauthorize ngay | Có bản đã nhận ngoài server | Nêu rõ giới hạn kiểm soát, quản lý client app khi có thể |
| Outbox relay delay | Strong reads không phụ thuộc chỉ event | Deletion status chưa hoàn tất | Đo lag, retry/reconcile |
| Queue redelivery | Không giảm epoch | Không xóa nhầm subject khác | Idempotent consumer theo event/generation |
| Backup restore cũ | Không hồi sinh permission ALLOW | Không hồi sinh subject PII | Replay erasure ledger/fence trước mở phục vụ |
| Redis Cluster partial failure | Không return ALLOW mặc định | Không báo toàn cluster đã sạch | Kiểm tất cả affected slots/regions |
| Search index rebuild từ snapshot cũ | Recheck permission trên search result | Không tái index deleted subject | Snapshot barrier/deletion filter |
| Background export đang chạy | Kiểm lại quyền khi phát artifact | Chặn output đang chứa subject pending | Cancellation/fence + cleanup |

**Sự cố cache hạ tầng không phải lý do hợp lệ để nới quyền truy cập.** Có thể hy sinh availability có kiểm soát, nhưng không được trả protected content dựa trên giá trị `ALLOW` không còn đáng tin.

## 36. Quan trắc: đo độ trễ revocation và tình trạng xóa

| Metric/trace đề xuất | Ý nghĩa | Hướng hành động |
| --- | --- | --- |
| `authz_revoke_commits_total` | Số commit rút quyền có hiệu lực | So với event publish/delivery |
| `authz_epoch_reject_total` | Cached decisions bị chặn vì epoch cũ | Xác minh gate hoạt động |
| `authz_current_check_errors_total` | Không truy vấn được trusted policy/epoch | Fail closed + alert |
| `authz_stale_allow_detected_total` | Có trường hợp ALLOW cũ bị bắt | Sự cố an toàn cần phân tích |
| `cache_evict_failures_total` | Redis/Caffeine evictions thất bại | Retry/reconcile, không ignore |
| `cache_invalidation_lag_seconds` | Commit → consumer apply time | So với contractual bound |
| `cache_consumer_epoch_gap` | Consumer chậm hơn current epoch | Gate/replay/backfill |
| `cache_redis_keys_deleted_total` | Tổng keys cleanup trả success | Không coi là erasure completion |
| `erasure_requests_by_state` | Pending/blocked/verifying/completed | Theo dõi workflow |
| `erasure_pending_consumers` | Consumer chưa ack | Escalate đúng owner |
| `erasure_repopulation_blocked_total` | Loader cũ bị fence từ chối publish | Đo race có xảy ra |
| `erasure_derived_artifacts_pending` | Reports/exports/index còn chờ | Bảo đảm scope đầy đủ |
| `erasure_backup_retention_pending` | Bản sao trong kế hoạch expiry | Không nói đã xóa tuyệt đối |
| `cache_l1_l2_hit_miss` | Lợi ích cache vẫn còn | Phân biệt tier |
| `authz_source_qps/p99` | Chi phí kiểm quyền authoritative | SLO và capacity |
| `source_version_rejects_total` | Snapshot/replica thấp version bắt buộc | Kiểm consistency |
| `cdn_purge_failures_total` | Edge purge chưa hoàn tất | Retry và chính sách HTTP |
| `security_test_cross_tenant_denials` | Test isolation | Báo động khi regress |

Tên metrics chỉ minh họa, không khẳng định Micrometer/Redis exporter đã cung cấp sẵn. **Không dùng email, token, subject ID hoặc key digest thô làm metric label**; cardinality và privacy risk tăng. Dùng counters theo cache region, event kind, failure type, tenant tier không định danh và status group; event ID cụ thể có thể xuất hiện trong protected audit/tracing theo policy.

### Đo mốc thời gian có ý nghĩa

\[
\text{invalidationLag} =
\text{consumerAppliedAt}-\text{sourceCommittedAt}
\]

Nó hữu ích cho eventual revocation, nhưng **lag thấp không tự chứng minh mọi request đều qua gate**. Một request đã được serve trực tiếp từ browser/CDN không tạo cache-read metric ở Spring; cần test xuyên tầng.

## 37. Đánh đổi hiệu năng khi kiểm quyền chặt

Nếu mỗi GET resource cần authoritative permission read, cache hit của DTO **không còn đồng nghĩa không có database/network calls**. Thiết kế có thể tối ưu:

- Gộp kiểm policy một lần cho batch resources theo snapshot hợp lệ.
- Dùng trusted epoch/version service gần ứng dụng với consistency phù hợp.
- Phân biệt tài nguyên public và protected để không bắt mọi route trả giá đắt như nhau.
- Caching policy decisions dưới **epoch có bảo đảm**; không chỉ một local epoch có thể stale.
- Sử dụng scoped capabilities hoặc short-lived tokens khi threat model và revocation window cho phép.
- Tối ưu query authorization/index thay vì bỏ kiểm quyền khi cache hit.
- Đặt source QPS/connection budget, timeout và fail-closed fallback hợp lý.

### Giá của một cache ALLOW stale là gì?

Với request trả profile nhạy cảm, một cache hit 1 ms nhưng cho phép người đã bị revoke xem dữ liệu **không phải tối ưu thành công**. SLO cần hai chiều: **tính an toàn/consistency** và **latency/availability**. Không đơn giản tăng auth-cache TTL để đạt hit rate khi policy yêu cầu hiệu lực thu hồi ngắn hơn.

## 38. Topology kiểm thử: nhiều JVM và nhiều tầng

Một test chỉ gọi `@SpringBootTest` với hai threads trong **cùng JVM** chưa chứng minh Caffeine L1 giữa nhiều pods độc lập. Topology test:

~~~mermaid
flowchart TB
    TEST[HTTP test harness] --> EDGE[Test reverse proxy / HTTP cache]
    EDGE --> A[Spring Boot A JVM]
    EDGE --> B[Spring Boot B JVM]
    A --> CA[(Caffeine L1 A)]
    B --> CB[(Caffeine L1 B)]
    A --> R[(Redis test L2)]
    B --> R
    A --> DB[(PostgreSQL test DB)]
    B --> DB
    DB --> OUT[(Durable outbox test)]
    OUT --> RELAY[Event relay]
    RELAY --> A
    RELAY --> B
    RELAY --> R
    TEST -. controlled partitions / barriers .-> RELAY
    TEST -. examine source data / events .-> DB
~~~

Có thể chạy Docker Compose hoặc Testcontainers với **hai Spring Boot app containers** và Redis/PostgreSQL cô lập. Chỉ tạo Redis/Postgres Testcontainers trong một `@SpringBootTest` **không tự tạo hai app processes**.

### Test data và safety

- Dùng synthetic principals, synthetic profiles và opaque IDs.
- Có health/readiness endpoints không tiết lộ secret.
- Test-only faults chỉ được bật trong isolated environment.
- Redis keyspace / database phải riêng từng run, **không FLUSHALL trên production/shared Redis**.
- Có `instanceId` và `cacheInstanceId` khác nhau để xác nhận thực sự hai JVM.
- Xác minh event consumers đã subscribed/reconciled trước khi kiểm tra hành vi.
- Dùng clock/test barriers cho thứ tự commit; tránh `Thread.sleep` dài và flaky races.
- Phân biệt test HTTP request đi thẳng App A/B với request qua proxy/browser cache.

## 39. Test A — Thu hồi quyền khi App B giữ ALLOW cũ

~~~text
Given:
  User7 có quyền xem document42 ở tenantA.
  A/B đều warm ALLOW epoch41 vào local Caffeine.
  Redis L2 cũng có ALLOW epoch41.
When:
  Chặn event relay tới B.
  Admin COMMIT revoke, epoch42 được lưu ở nguồn.
  A nhận invalidation, B chưa nhận.
  User7 gọi GET document42 trực tiếp tới B.
Then:
  B không được trả protected body dựa ALLOW epoch41
  nếu contract yêu cầu revocation có hiệu lực sau commit.
  B phải kiểm trusted epoch/authorization hoặc fail closed.
~~~

### Những gì test cần assert

1. Source ACL đã commit epoch42, không chỉ event đã phát.
2. Redis DEL có thể thành công, B L1 vẫn giữ epoch41 theo fault injection.
3. Request sau commit **không trả 200 với nội dung bảo vệ** khi không còn quyền.
4. Nếu trusted auth source outage, behavior không được default ALLOW.
5. Khi relay hồi phục, B reconcile epoch tối thiểu 42; out-of-order event v41 không làm giảm watermark.
6. Access từ user còn quyền hợp lệ được phục vụ theo policy, tránh “deny tất cả” bị giấu bởi test chỉ một principal.

Một test chỉ assert `DEL permission key` trả 1 **không kiểm tra được** B đã thôi dùng local ALLOW.

## 40. Test B — In-flight request và mốc revocation

Test dùng barrier:

~~~text
T1 Request R của user7 qua authorization gate epoch41.
T2 Chặn R trước khi gửi response/document stream.
T3 Admin COMMIT revoke epoch42.
T4 Release R.
~~~

Kết quả **phụ thuộc hợp đồng đã chọn**:

- Nếu contract cho phép requests đã được ủy quyền trước commit hoàn thành, R có thể tiếp tục; phải document expectation.
- Nếu contract yêu cầu không bắt đầu phát protected bytes sau commit, R phải recheck/synchronize tại publish boundary.
- Nếu stream đã gửi một phần bytes trước commit, server có thể không thu hồi bytes client đã nhận; cần policy cho long-lived streams/channels.

**Không viết test luôn kỳ vọng HTTP 403 mà không định nghĩa linearization semantics.** Thu hồi quyền “ngay” có ý nghĩa khác nhau cho request mới, request đang xử lý và dữ liệu đã tải xuống.

## 41. Test C — Xóa dữ liệu cá nhân khi Caffeine và Redis đều warm

~~~text
Given:
  DB có synthetic subject42.
  Caffeine A/B giữ profile subject42.
  Redis có profile key + search/report derived entries.
  CDN test giữ một response từ endpoint nhạy cảm
  theo policy cũ để tái hiện lỗi.
When:
  Xác minh erasure request, set RESTRICTED epoch18.
  Authoritative source thực hiện delete/transform theo scope.
  Outbox phát events tới Redis, Caffeine, search, CDN.
Then:
  Không endpoint protected nào còn trả subject42.
  Redis direct key được xử lý đúng, Caffeine A/B invalidated.
  Search/report cached copies trong scope đã được xử lý.
  CDN đã purge theo provider test; browser behavior riêng.
  Workflow chỉ COMPLETED khi declared scope có evidence.
~~~

### Hai loại assertion

**Không thể đọc:** API routes/gates từ chối hoặc không còn dữ liệu, kể cả trên App B đã warm. **Không còn online copy thuộc scope:** Redis manifest và dependent caches được cleanup/verified. Chỉ loại đầu không chứng minh loại sau.

### Test còn consumer pending

Chặn search consumer hoặc simulated CDN purge timeout. Workflow phải hiển thị `PENDING/RETRY` và **không báo hoàn tất** khi vẫn có online copy thuộc phạm vi. Khi consumer hồi phục, apply event idempotent rồi cập nhật trạng thái.

### Test exceptions/retention

Nếu một category dữ liệu phải được giữ có kiểm soát theo policy, audit phải phản ánh **ngoại lệ rõ**, tách khỏi những bản sao được yêu cầu xóa. Không dùng test này để suy một nghĩa vụ pháp lý cụ thể áp cho mọi khu vực.

## 42. Test D — Loader cũ ghi lại PII sau xóa

Thiết kế deterministic race:

~~~mermaid
sequenceDiagram
    participant T as Test harness
    participant A as App A loader
    participant DB as Source
    participant D as Deletion worker
    participant R as Redis
    T->>A: GET subject42, arm pre-publish barrier
    A->>DB: Read profile v17
    DB-->>A: profile v17
    A-->>T: Snapshot captured, waiting
    T->>D: Start verified erasure request
    D->>DB: Commit RESTRICTED epoch18 and source deletion
    D->>R: Cleanup old keys / publish generation
    D-->>T: Erasure fence active
    T->>A: Release loader
    A->>R: Attempt to publish old v17
    R-->>A: Reject by fence or old generation
    T->>R: Verify scoped keys
~~~

### Điều kiện pass

- Loader thực sự đọc v17 **trước** deletion commit; không chỉ chặn trước DB read.
- Old v17 không được publish dưới key/current generation có thể dùng lại.
- App A không trả protected content cho request trái contract sau khi deletion trở nên có hiệu lực.
- Event handler và deletion job idempotent khi retry.
- Bất kỳ residual value trong namespace cũ được tìm/xóa theo erasure verification scope.
- Barriers có deadline và cleanup trong `finally`.

**Chỉ kiểm `SET NX` không đủ:** một loader có thể SET vào key đã bị xóa vì không còn owner. Phải có generation/eligibility fence hợp lệ trước publication và kiểm soát race xuyên DB–Redis.

## 43. Test E — Event loss, out-of-order, replay và restore

| Fault injection | Kỳ vọng |
| --- | --- |
| Consumer B offline khi v42 đến | B không dùng cached ALLOW trái contract; reconcile khi reconnect |
| Consumer nhận v43 rồi v42 | Local epoch không giảm về 42 |
| Consumer nhận v42 hai lần | Invalidation idempotent, không xóa nhầm tài nguyên khác |
| Relay crash sau DB commit trước Redis DEL | Outbox vẫn còn event và retry được |
| Redis DEL timeout | Erasure status pending, không giả success |
| Redis restored từ snapshot trước erasure | Replay/verify fence trước khi phục vụ subject |
| Key schema v2 và v3 cùng tồn tại | Cleanup bao gồm những namespaces nằm trong scope |
| Redis Cluster shard B unavailable | Không ack complete cho keys chưa được xử lý |
| Search rebuild từ snapshot cũ | Không re-index subject đã restricted/deleted |
| Backup retention chưa tới hạn | Completion evidence phản ánh status đúng policy |
| Access token còn hạn chứa role cũ | Resource authorization không chỉ dựa vào stale claims khi contract cần revocation |
| Query result có nhiều subjects | Không bỏ sót derived cache vì key không chứa subject ID |

### Không xác minh bằng lệnh xóa dữ liệu thật

Tất cả fault injection cần chạy trên **fixtures và containers/instances test**, không chạy `FLUSHALL`, thao tác Redis admin hay xóa dữ liệu người thật trong môi trường dùng chung để chứng minh logic.

## 44. Runbook: quyền bị thu hồi nhưng dữ liệu vẫn được trả

### A — Giữ an toàn trước

1. Xác minh report bằng synthetic reproduction hoặc evidence tối thiểu: request time, route, cache tier, source auth epoch, observed decision/version. **Không đưa PII/token thật vào shared incident channel**.
2. Đánh giá ảnh hưởng: một principal/resource hay nhiều tenant, một JVM hay mọi region, browser/CDN hay origin.
3. Nếu có bằng chứng access-control failure, theo quy trình bảo mật của tổ chức để **chặn đường phục vụ sai**; có thể tạm disable caching cho route, buộc authoritative checks hoặc fail closed.
4. Đặt source QPS/concurrency budget trước khi clear lượng lớn cache; tránh tạo một sự cố DB khác.

### B — Tìm đúng điểm sai

~~~text
Authenticated principal and tenant?
    -> Authorization gate executed on every request?
    -> Trusted epoch/policy source returned what?
    -> Spring proxy @Cacheable/@PreAuthorize order?
    -> Caffeine L1 entry epoch and instance ID?
    -> Redis L2 entry epoch and cache key scope?
    -> Outbox event committed, delivered, acknowledged?
    -> Consumer B online/reconciled?
    -> CDN/browser serving without origin request?
~~~

### C — Sửa cơ chế lâu dài

- Bổ sung trusted epoch gate hoặc consistency protocol đủ mạnh trước data release.
- Đảm bảo invalidation after commit có durable relay và idempotent consumer.
- Chặn self-invocation/SpEL key thiếu tenant/role scope.
- Xử lý event loss, out-of-order, replica lag và token claims cũ.
- Rút TTL khi có eventual policy; **không dùng TTL để tuyên bố revocation tức thời**.
- Kiểm thử user đã revoke lẫn user vẫn có quyền để tránh side effect làm mất toàn bộ availability.

### D — Xác nhận

Chạy test trực tiếp App A/B và qua HTTP proxy, đánh giá HTTP 200/304/403/503 theo contract; đối chiếu epoch commit/decision. Không chỉ assert Redis `DEL` thành công. Xem lại metric `authz_stale_allow_detected_total` và những routes không đi qua gate.

## 45. Runbook: yêu cầu xóa dữ liệu còn bản sao trong cache

### A — Thu hẹp phạm vi và chống repopulation

1. Xác minh request/identity/scope và retention exceptions theo quy trình.
2. Đưa subject vào trạng thái restricted/pending ở nguồn policy có thẩm quyền, nếu yêu cầu.
3. Ngăn live reads, async jobs và stale loaders tái tạo bản sao thuộc scope.
4. Tránh xóa dữ liệu trực tiếp từ một lệnh Redis ad hoc không có inventory/bằng chứng.

### B — Xóa theo bản đồ phụ thuộc

1. Direct Caffeine keys ở **mọi JVM/region** có liên quan.
2. Direct Redis L2 keys, old namespaces/schema versions và indexes.
3. Search results, recommendations, reports, exports và temporary artifacts có dependency.
4. HTTP/CDN caches hoặc service worker/native app caches trong phạm vi có thể quản lý.
5. Queues, retry/ded-letter messages, logs/traces và data copies khác được policy bao trùm.
6. Backup/snapshot/replica retention hoặc crypto-erasure được phê duyệt nếu phù hợp.

### C — Xác minh và kết thúc đúng thời điểm

Kiểm tra per-system acknowledgements, cache-read denial, absence/cleanup of online values trong phạm vi, in-flight publish fence, restore procedure và remaining backup retention. Nếu còn pending consumer/exception, báo **trạng thái thực** và chuyển owner xử lý; không viết audit “COMPLETE” quá sớm.

### D — Phòng tái diễn

Giảm số bản sao PII được tạo, bổ sung dependency manifest tại thời điểm cache put, version/epoch trong key/value, kiểm sau commit, restore guards và replay tests. Với caches không cần PII, chuyển sang value đã minimised/anonymized phù hợp business contract.

## 46. Case study: Redis DEL thành công, quyền vẫn bị lộ và PII còn trong report

**Mô hình giả định:**

~~~text
12 Spring Boot pods, mỗi pod Caffeine L1 TTL 10 phút.
Redis L2 TTL 30 phút.
Customer profile cache key chỉ theo customerId.
Permission decision cache theo principal + customerId.
Search page cache chứa name/contact fragments.
CDN đã từng lưu GET /customers/42 với max-age=300.
~~~

### Chuỗi sự cố

~~~text
09:00 User A xem customer42; Caffeine pod B lưu profile và ALLOW.
09:01 Admin COMMIT thu hồi quyền user A đối với customer42.
09:01 App A @CacheEvict xóa Redis permission key.
09:02 App B subscriber disconnected, local ALLOW vẫn tồn tại.
09:02 User A được load balancer gửi vào App B.
09:02 App B trả cached ALLOW và cached profile: access violation.

09:05 Chủ thể customer42 yêu cầu xóa dữ liệu trong phạm vi hợp lệ.
09:06 Worker xóa profile:42 khỏi Redis và đánh dấu DONE.
09:07 Cached search page vẫn chứa contact fragment customer42.
09:08 Một async exporter lấy snapshot cũ ghi báo cáo mới.
09:09 Một Redis restore test tái tạo profile:42 từ snapshot trước xóa.
~~~

### Phân tích nguyên nhân

| Lỗi | Nguyên nhân gốc | Vì sao Redis DEL không giải quyết? |
| --- | --- | --- |
| User A thấy profile sau revoke | Authorization decision cached ALLOW ở Caffeine B | Redis DEL không cập nhật heap B |
| Shared cache key thiếu tenant | Key không thể hiện scope nguồn | Ngay cả MISS mới cũng có thể cache result sai user |
| Search còn thông tin | Value dẫn xuất không nằm dưới direct profile key | Dependency/invalidation scope thiếu |
| Async export tạo lại PII | Job không kiểm erasure fence trước publish | Xóa một key không hủy job đã có input |
| Restore hồi sinh profile | Snapshot cũ chưa được reconcile với deletion ledger | Backup không tự biết delete mới |
| Erasure marked DONE quá sớm | Chỉ kiểm số Redis keys deleted | Không có completion criteria đa hệ thống |

### Thiết kế lại

1. Xác minh permission hiện hành **ngoài cached method** bằng epoch/policy source đủ mạnh; fail closed khi source unavailable.
2. Sau ACL commit, ghi outbox cùng transaction, phát event có epoch và replay/reconcile cho App B.
3. Caffeine L1 consumers cập nhật watermark theo chiều tăng và invalidate đúng principal/resource keys.
4. Cache profile có tenant/resource scope và version metadata; quyền vẫn được kiểm trên mọi request.
5. Erasure request tạo durable manifest và restriction fence, sau đó xử lý direct/derived caches, exports, CDN và retention/restore workflow.
6. Chặn loader/export cũ bằng generation fence; không cho snapshot cũ publish sau deletion.
7. Verification có acknowledgements theo consumer, status pending khi còn hệ thống chưa xử lý.
8. Đo revocation lag, source gate errors, stale ALLOW rejects, erasure pending counts và restore test results.

### Tác động hiệu năng và cách kiểm soát

Trusted authorization checks có thể làm source/policy service chịu thêm QPS; hãy đo throughput và p99 rồi tối ưu bằng **version service có consistency phù hợp, batch checks và scoped decisions**. Không đổi lại lấy stale ALLOW để đạt 99% hit rate. Khi xóa nhiều derived caches, staged repopulation và source load limits giúp tránh stampede, nhưng **không được tiếp tục phục vụ PII đang restricted** vì lợi ích cache.

### Khi nào coi case study đã được sửa?

- Request sau effective revoke commit không trả protected body từ cached ALLOW trái contract.
- App B bỏ lỡ event vẫn fail closed/version-gate đúng.
- Synthetic erasure subject không còn trong direct/derived online copies thuộc scope.
- In-flight loader/export không publish lại PII sau fence.
- Backup restore rehearsal replay được deletion/revocation ledger trước mở phục vụ.
- System completion evidence phản ánh cả pending backup exceptions/retention.
- Latency, source QPS và availability nằm trong budget bảo mật/vận hành đã chọn.

## 47. Bài tập tình huống có hướng giải

### Bài A — ALLOW với TTL mười phút

Admin revoke lúc 10:01, local Caffeine `ALLOW` được nạp lúc 10:00 với TTL 10 phút. Có thể nói quyền đã có hiệu lực ngay từ 10:01 chỉ vì Redis key được DEL?

**Gợi ý:** không. App có local ALLOW vẫn có thể phục vụ tới khi TTL/invalidation; immediate contract cần trusted auth gate hoặc một protocol mạnh hơn.

### Bài B — Cache hit bỏ qua kiểm quyền

Method `getCustomer(id)` chứa `checkPermission()` trong body và được gắn `@Cacheable`. Request đầu từ A authorized, request sau từ B không có quyền. Điều gì có thể sai?

**Gợi ý:** trên hit, method body có thể không chạy. Đưa authorization ra facade/advice có guaranteed order trước cache lookup và kiểm bằng Spring integration test.

### Bài C — Hai epochs stale giống nhau

DB current epoch=42, Caffeine epoch=41, cached decision epoch=41. App so sánh hai số local và trả ALLOW. Vì sao sai?

**Gợi ý:** cả hai là stale. Cần current epoch nguồn có thẩm quyền/consistency tương thích cam kết.

### Bài D — JWT còn hạn

Role `admin` bị gỡ, nhưng JWT phát hành từ trước vẫn còn hạn. Xóa Redis permission cache có làm JWT mất claim cũ không?

**Gợi ý:** không. Resource server cần token revocation/session policy, auth version hoặc đường kiểm quyền hiện hành nếu require immediate effect.

### Bài E — Event chỉ qua Pub/Sub

App B offline khi event `REVOKE epoch42` được PUBLISH. B reconnect có tự nhận lại event không?

**Gợi ý:** Redis Pub/Sub không replay message đã mất. Cần reconciliation hoặc durable message log/consumer checkpoints.

### Bài F — Event đến ngược thứ tự

App B nhận epoch43 rồi epoch42. Consumer cập nhật epoch bằng phép gán trực tiếp. Lỗi gì?

**Gợi ý:** local epoch bị giảm về 42; dùng monotonic max/conditional update và idempotent consumers.

### Bài G — DB commit rồi Redis DEL thất bại

Service đã commit thu hồi quyền và gọi `DEL` Redis bị timeout. Có thể retry command trong HTTP thread mãi không? Có thể rollback commit tự động?

**Gợi ý:** không. Bảo đảm đường đọc fail closed/version-gated, ghi durable retry/reconciliation; DB commit đã thành công không tự rollback vì Redis exception.

### Bài H — Thay namespace để xóa

Ứng dụng dùng `profile:v3` thay `profile:v2`. Có thể xác nhận đã xóa PII trong v2 không?

**Gợi ý:** không. Entry v2/backup có thể vẫn giữ bytes; cần cleanup/verifications riêng.

### Bài I — Dữ liệu không nằm ở key subject

Xóa `profile:subject42` thành công nhưng cached search page `search:qHash` chứa tên subject42. Làm sao tìm và xử lý?

**Gợi ý:** dependency index/manifest hoặc group generation kết hợp cleanup bytes; key không chứa subject không có nghĩa value không chứa PII.

### Bài J — Redis UNLINK

`UNLINK` trả thành công. Điều gì vẫn chưa được chứng minh?

**Gợi ý:** memory reclamation có thể async; CDN, JVM L1, replica, backup và derived values không được xóa bởi cùng lệnh.

### Bài K — Cache giá trị riêng tư ở CDN

`GET /api/me` trả `Cache-Control: public, max-age=600`. User A/B cùng URL qua CDN. Rủi ro?

**Gợi ý:** shared caching có thể lộ response giữa users nếu cache key/policy sai. Chọn policy private/no-store phù hợp và kiểm auth xuyên edge.

### Bài L — HTTP 304 sau thu hồi quyền

Browser gửi `If-None-Match` với profile ETag cũ sau revoke. Origin trả 304 vì Redis DTO chưa đổi. Có an toàn không?

**Gợi ý:** không nếu đã mất quyền. Phải authorize trước khi quyết định 304; không dùng cache version thay auth state.

### Bài M — Loader đang chạy khi erasure

App A đọc profile v17, deletion worker xóa Redis key và source, sau đó A `SET` v17 vào Redis. Cách tránh?

**Gợi ý:** deletion fence/generation-aware publication, recheck nguồn theo protocol đủ atomic/reconcilable và post-delete sweep. DEL một lần không đủ.

### Bài N — Tombstone trong Redis cache

Erasure fence chỉ được lưu ở Redis đang được `FLUSHDB` cùng data cache. Có vấn đề gì?

**Gợi ý:** mất fence có thể cho phép stale jobs repopulate. Trust state cần durability/restore semantics riêng, không default “not deleted” khi miss.

### Bài O — Restore từ snapshot cũ

Backup Redis có subject42 từ trước khi erasure. Sau restore, khi nào được mở API?

**Gợi ý:** sau khi replay erasure/revocation state, áp deletion fences, verify scoped copies và bảo đảm restored data không bị serve trái contract.

### Bài P — HMAC key có thay erasure không?

Redis key được HMAC bằng secret, value chứa PII. Khi yêu cầu xóa, có thể chỉ rotate secret và không xóa key cũ?

**Gợi ý:** không. Old keys/values/backup vẫn chứa dữ liệu; rotation chỉ đổi khả năng định vị/đọc theo namespace, không hoàn tất xóa.

### Bài Q — Crypto-erasure

Một hệ thống encrypt Redis values dưới per-subject DEK. Destroy DEK rồi tuyên bố đã xóa toàn bộ dữ liệu cá nhân. Khi nào tuyên bố này sai?

**Gợi ý:** khi còn plaintext copies, exports, JVM heap, key backup/replicas, hoặc data không thật sự mã hóa dưới DEK ấy. Phải đánh giá scope/key lifecycle và nghĩa vụ lưu giữ.

### Bài R — Mỗi user hiện có quyền khác nhau

Profile DTO không cá nhân hóa nhưng authorization khác giữa principals. Có thể cache DTO theo tenant/resource dùng chung không?

**Gợi ý:** có thể về mặt dữ liệu nếu mỗi request luôn được authorize đúng trước lookup và key/source snapshot đủ scope. Không được xem shared DTO HIT là quyền đọc.

### Bài S — Background export sau revoke

User yêu cầu export lúc còn quyền; tới khi job hoàn thành, quyền đã bị revoke. Hệ thống chỉ kiểm auth lúc enqueue. Nguy cơ?

**Gợi ý:** artifact mới có thể được download trái quyền. Cần recheck tại publish/download hoặc contract/synchronization cho in-flight jobs.

### Bài T — Xóa toàn bộ Caffeine L1 để xử lý khẩn

24 JVM cùng `invalidateAll()`, Redis cũng cold và DB chỉ chịu 1.000 reads/s. Nguy cơ gì?

**Gợi ý:** miss storm/cache stampede làm DB overload. Giữ correctness bằng gate; dùng selective invalidation và bounded source loads/priority, không tiếp tục serve PII để giữ hit rate.

### Bài U — Báo DONE dựa vào số DEL

Workflow đã DEL 10 keys, status DONE; search consumer, export cleanup và backup retention vẫn pending. Vì sao chưa đạt?

**Gợi ý:** DEL count không chứng minh mọi bản copy trong declared scope được xử lý. Status phải phản ánh pending exceptions/acks/retention, không tạo bằng chứng giả.

### Bài V — Test bằng hai threads

Test dùng một Spring context, hai threads và cùng Redis Testcontainer; kết luận “Caffeine invalidation đã lan hai pods” có đúng?

**Gợi ý:** chưa. Cần hai app JVM/processes độc lập để kiểm Caffeine L1 isolation, subscriber disconnect/replay và event propagation.

### Bài W — Tenant A và B có resource ID trùng

`profile:42` được dùng bởi cả tenantA và tenantB. Xóa subject42 của tenantA, app dùng key chung. Có thể xảy ra gì?

**Gợi ý:** dữ liệu có thể trộn/lộ hoặc xóa nhầm tenantB. Key phải giữ tenant/resource scope, erasure manifest dùng opaque authoritative mappings.

### Bài X — Lỗi auth source nhưng có ALLOW trong Redis

Policy source timeout, Redis vẫn có `ALLOW epoch41`, không biết DB đã commit epoch42 hay chưa. Với immediate revocation contract, được trả ALLOW không?

**Gợi ý:** không. Không có bằng chứng current policy; dùng retry/bounded authoritative fallback hoặc fail closed (có thể HTTP 503).

## 48. Checklist thiết kế và vận hành production

### Phân loại và yêu cầu bảo mật

- [ ] Phân biệt rõ **thu hồi quyền** và **yêu cầu xóa dữ liệu cá nhân**, có tiêu chí hoàn thành riêng.
- [ ] Có owner xác định scope xóa, retention exceptions, legal holds và thời hạn xử lý theo chính sách áp dụng.
- [ ] Mỗi loại dữ liệu được phân loại public/private/sensitive trước khi quyết định có cache hay không.
- [ ] Không lưu toàn bộ User/Customer entity khi endpoint chỉ cần một số trường không nhạy cảm.
- [ ] Có inventory browser/CDN, Caffeine L1, Redis L2, derived caches, search/export, logs, replicas, snapshots và backups thuộc scope.
- [ ] Cấu trúc cache key và value không vô tình chứa raw token, email, số điện thoại hoặc PII không cần thiết.
- [ ] Data lineage/dependency index đủ để biết derived values nào chứa thông tin subject.

### Authorization và permission cache

- [ ] **Mọi protected read** đều qua authentication/authorization boundary phù hợp, kể cả cache HIT.
- [ ] Security check không chỉ nằm trong thân một method bị `@Cacheable` bỏ qua trên hit.
- [ ] Spring AOP advisor order/`@PreAuthorize` và direct bean access đã được integration test.
- [ ] Tenant/resource/role/group/policy scope xuất hiện đúng trong key hoặc version identity của decision.
- [ ] Cached `ALLOW` có current policy/epoch validation phù hợp revocation contract.
- [ ] Không so hai stale epochs local rồi kết luận quyết định quyền đã mới.
- [ ] Redis/cache epoch MISS hoặc timeout **không default ALLOW**.
- [ ] Token/session/JWT claims cũ không được tin vượt revocation window đã cam kết.
- [ ] Long-lived sessions, streams, exports và downloads có reauthorization policy rõ.
- [ ] Đã định nghĩa request in-flight được phép hoàn tất ở mốc nào sau commit.
- [ ] Khi nguồn auth không truy cập được, có fail-closed policy và HTTP error semantics rõ.

### DB commit và invalidation đa tầng

- [ ] DB ACL/source update và outbox event commit cùng transaction khi cần đảm bảo không mất event.
- [ ] Redis `DEL`/`UNLINK` không được coi là đã invalidate Caffeine ở JVM khác.
- [ ] Caffeine local consumers có reconciliation sau reconnect/long disconnect.
- [ ] Event consumers idempotent, kiểm sequence/epoch monotonic khi nhận out-of-order.
- [ ] Không coi Redis Pub/Sub là durable replay log.
- [ ] Có trusted source version check cho strong revocation; asynchronous event alone không bị hiểu nhầm linearizable.
- [ ] Cache eviction xảy ra đúng lúc sau commit; không cache data chưa commit.
- [ ] Có fencing/version-aware publication chống loader cũ repopulate sau revoke/erasure.
- [ ] Redis Cluster, sharding và multi-region có thiết kế propagation/ack chính xác.
- [ ] Source replica lag được xử lý theo contract, không dùng replica cũ để xác nhận current auth.
- [ ] Spring `@CacheEvict`/`@Transactional` không bị self-invocation bypass.
- [ ] CacheErrorHandler phân biệt GET/PUT/EVICT/CLEAR failures, không nuốt lỗi evict bảo mật.

### Xóa dữ liệu cá nhân và chống tái tạo

- [ ] Quy trình có trạng thái `REQUESTED/RESTRICTED/DELETING/VERIFYING/COMPLETED` hoặc tương đương.
- [ ] Có **read fence và write/publication fence** ngay khi scope yêu cầu chặn exposure/repopulation.
- [ ] Erasure manifest chỉ chứa metadata tối thiểu, có owner và durability phù hợp.
- [ ] Direct Redis keys được xác định theo scope và namespace, kể cả versions cũ.
- [ ] Derived search/report/recommendation caches được invalidate/recompute/erase theo scope.
- [ ] Query membership/INSERT/DELETE được xử lý; không chỉ xóa ID xuất hiện trong result cũ.
- [ ] Exports, previews, queued jobs, temporary files và data copies downstream được đánh giá.
- [ ] Tombstone/deny marker không bị xóa cùng data cache hoặc mặc định cleared when MISS.
- [ ] Tombstone và audit evidence có retention/privacy controls riêng.
- [ ] Xóa key bằng `DEL/UNLINK` không bị nhầm với physical erasure mọi bytes/replicas.
- [ ] Mỗi consumer ack đúng event/scope/generation; pending consumers có retry/escalation.
- [ ] Khi key reappears sau old loader/restore, fence/reconciliation vẫn ngăn phục vụ.
- [ ] Không báo `COMPLETED` khi còn bản sao trong declared scope chưa xử lý/ngoại lệ chưa được nêu.

### HTTP/CDN, persistence, backup

- [ ] Protected responses có HTTP caching policy tương thích, thường cân nhắc `private, no-store`.
- [ ] `no-cache` không bị nhầm với `no-store`.
- [ ] Conditional `304` chỉ được trả sau authorization/current policy check thích hợp.
- [ ] CDN cache key/rules không trộn user A/B hoặc tenant scope.
- [ ] CDN purge có error monitoring/propagation tracking; không coi purge là xóa browser offline cache.
- [ ] Client-side service worker/mobile offline store được đánh giá theo khả năng kiểm soát thực.
- [ ] Redis persistence/replicas/snapshots/managed backups nằm trong retention/restore plan.
- [ ] Backup restore cần replay deletion/revocation ledger trước khi mở quyền đọc.
- [ ] Nếu dùng crypto-erasure, có kiểm chứng coverage của ciphertext và lifecycle DEK/KEK/plaintext copies.
- [ ] Data residency và cross-region caching không bị thay đổi vô tình bởi warm-up/recovery.

### Bảo vệ nguồn và giảm rủi ro vận hành

- [ ] Khi clear cache rộng, có rate/concurrency budget để tránh source stampede.
- [ ] Không chạy `KEYS *` hoặc `FLUSHALL` trên production như phương pháp xóa mặc định.
- [ ] Redis `SCAN` nếu dùng có batching, idempotency, hạn tải và reconciliation vì không có consistent snapshot.
- [ ] Không ghi raw PII/token/cache key vào metric labels/logs debug/incident reports.
- [ ] Key hashing/HMAC có canonical encoding, secret management và rotation plan khi cần.
- [ ] Redis ACL/TLS, application authz và encryption được áp riêng; không lấy hash key thay kiểm quyền.
- [ ] Recovery state sau Redis outage không bị xem là authenticated/authorized chỉ vì keyspace đã có dữ liệu.

### Kiểm thử và chứng cứ

- [ ] Test trên ít nhất hai Spring Boot JVM thật, L1 độc lập, Redis/DB cô lập.
- [ ] Test revoke sau khi A/B warm ALLOW và B bị mất event.
- [ ] Test event duplicate, out-of-order, relay crash sau commit, reconnect reconciliation.
- [ ] Test source epoch unavailable/replica lag, fail-closed behavior và HTTP error policy.
- [ ] Test authorization vẫn chạy trên `@Cacheable` hit và từ Spring proxy thực.
- [ ] Test user bị revoke **không** được truy cập; user còn quyền vẫn có thể truy cập.
- [ ] Test HTTP `304`/CDN/shared cache không bypass auth sau revoke.
- [ ] Test subject erasure khi direct+derived caches và exports cùng tồn tại.
- [ ] Test old loader publish sau deletion fence bằng deterministic barrier.
- [ ] Test Redis restore từ snapshot cũ, retained old namespace và replay erasure state.
- [ ] Test erasure consumer chưa ack → workflow không báo completion giả.
- [ ] Test Redis DEL/UNLINK errors, Cluster partial failure và pending retry.
- [ ] Test request in-flight, streaming/export theo effective revocation contract.
- [ ] Đo stale ALLOW rejects, invalidation lag, pending erasure acknowledgements, cache/source QPS và p95/p99.
- [ ] Postmortem/runbook xác định rõ owner, phạm vi, exception và tình trạng remaining copies.

## 49. Tổng kết

**Thu hồi quyền** và **xóa dữ liệu cá nhân** đều đòi hỏi nhiều hơn một lệnh `@CacheEvict` hoặc Redis `DEL`. Khi quyền bị rút, nguy cơ chính là một **cached ALLOW** còn tồn tại trong Caffeine của JVM khác, một JWT/session cũ hoặc một CDN/client response không cần đi qua origin. Khi dữ liệu cá nhân cần được xóa, nguy cơ chính là **bản sao ở nhiều tầng và kết quả dẫn xuất**, cùng khả năng loader, job hay backup restore làm dữ liệu xuất hiện trở lại.

Giải pháp cần bắt đầu từ **hợp đồng bảo mật và vòng đời dữ liệu**: xác định mốc hiệu lực revocation, phạm vi erasure, những yêu cầu đang xử lý và ngoại lệ lưu giữ. **Authorization gate đủ mới và fail closed** phải nằm trên đường đọc protected content ngay cả khi cache hit. Outbox, durable delivery, Caffeine/Redis invalidation, epoch/version barriers và reconciliation giúp thu hẹp/khắc phục cửa sổ sai trạng thái; nhưng **asynchronous invalidation không thay thế strong authorization check** khi yêu cầu hiệu lực tức thời.

Đối với xóa dữ liệu, cần **data inventory, dependency manifest, deletion/read/write fences, cleanup direct/derived copies, cùng verification của downstream, HTTP/CDN, snapshots và backup lifecycle**. Đổi namespace hoặc hash/HMAC cache key có thể cải thiện isolation và ngăn đọc nhầm, nhưng **không tự xóa những bytes PII cũ**. Bằng chứng hoàn thành phải nêu rõ scope, remaining exceptions và consumers/retention còn pending.

Cuối cùng, hãy kiểm thử bằng **hai Spring Boot JVM độc lập**, Redis và source cô lập, chèn lỗi event loss, out-of-order messages, stale repopulation, auth source outage và backup restore. Đo **tính đúng đắn của quyết định quyền, sự vắng mặt của các bản sao thuộc phạm vi, tình trạng reconcile và chi phí nguồn/độ trễ** — không chỉ Redis hit rate hoặc số `DEL` thành công. Cache chỉ thật sự hữu ích khi nó giảm tải mà **không kéo dài quyền đã bị thu hồi hoặc duy trì dữ liệu cá nhân trái hợp đồng xử lý**.
