# Cache hồ sơ người dùng có phân quyền

> **Chương:** Thiết kế nghiệp vụ  
> **Module:** DATA_CACHING  
> **Phạm vi:** Thiết kế cache cho hồ sơ người dùng khi kết quả phụ thuộc tenant, danh tính người xem, quyền truy cập, quan hệ giữa người xem–chủ hồ sơ và chính sách bảo mật. Vận dụng cache key, TTL, eviction, invalidation, Caffeine, Redis, Spring Cache và đo hiệu quả mà không tạo đường rò rỉ dữ liệu hay bỏ qua thu hồi quyền.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **người yêu cầu xem** (viewer/principal), **chủ hồ sơ** (subject), **tenant**, **quyền** và **projection** trả về.
2. Nhận diện lỗi rò rỉ xuyên người dùng/tenant do cache key chỉ chứa `profileId` hoặc vì cache hit bỏ qua authorization.
3. Thiết kế dữ liệu hồ sơ được cache ở dạng **bản chiếu tối thiểu**, không để payload đầy đủ chứa thông tin nhạy cảm đi qua cache chia sẻ không cần thiết.
4. Thiết kế key dựa trên security scope khi cần, nhưng hiểu vì sao **gắn viewerId hoặc role vào key vẫn chưa đủ** để bảo đảm quyền hiện hành.
5. Chọn lớp Caffeine local, Redis shared hoặc cache hai tầng dựa trên reuse, mức độ nhạy cảm, giới hạn heap và rủi ro mất đồng bộ.
6. Quy định chính sách TTL, fail-closed, negative caching, version/generation và invalidation sau cập nhật hồ sơ/ACL/tenant membership.
7. Xây dựng đường đọc Spring Boot + Spring Security có ủy quyền rõ, phân biệt cache miss/stale/error và bảo vệ DB khi cache lỗi.
8. Kiểm thử thu hồi quyền, thay đổi quan hệ, quyền admin, đọc chéo tenant, race giữa loader và invalidation, lỗi Redis và HTTP cache.
9. Định nghĩa metrics có thể quan sát cache performance mà không ghi lộ PII, token hay cache key nhạy cảm.

## 1. Một hồ sơ có nhiều “bản đúng” tùy người xem

Giả sử ứng dụng có tài khoản người dùng `u17` với dữ liệu nguồn:

```json
{
  "userId": "u17",
  "tenantId": "t42",
  "displayName": "An",
  "avatarUrl": "/avatars/u17.png",
  "email": "an@example.test",
  "phone": "+84-xxx",
  "dateOfBirth": "1995-01-01",
  "salaryBand": "internal",
  "securityFlags": ["mfa-enabled"],
  "profileRevision": 218
}
```

Một API không nên trả nguyên object này cho tất cả người xem.

- Khách chưa đăng nhập có thể chỉ được xem tên hiển thị và avatar, nếu hồ sơ được công khai.
- Đồng nghiệp có quyền xem danh bạ có thể thấy email công việc.
- Chính chủ có thể thấy số điện thoại riêng, tùy chính sách.
- Quản trị viên thuộc đúng tenant có thể thấy một số trường vận hành đã được cấp phép.
- Một quản trị viên khác không nhất thiết được xem tất cả PII chỉ vì có role `ADMIN`.
- Người vừa bị thu hồi quyền không được dùng cache hit để tiếp tục xem thông tin.
- Người ở tenant khác phải bị từ chối kể cả khi đoán đúng `userId`.

Do đó hàm đọc nghiệp vụ gần với:

\[
\operatorname{View} =
f(\operatorname{tenant},\operatorname{viewer},
\operatorname{subject},\operatorname{relationship},
\operatorname{permissions},\operatorname{policyVersion},
\operatorname{profileVersion})
\]

Không phải đơn thuần `getProfile(userId)`.

**Bất biến cốt lõi:** kết quả được trả phải phù hợp quyền hiện hành của **viewer** đối với **subject** và loại trường cần đọc, không chỉ có key tồn tại trong Redis.

## 2. Phân biệt authentication, authorization và field visibility

Ba bước có chức năng khác nhau:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Caller là ai? | Access token hợp lệ xác định principal `u20` |
| **Authorization** | Caller được thực hiện hành động này với resource nào? | `u20` được đọc hồ sơ `u17` trong tenant `t42`? |
| **Field-level visibility** | Caller được xem trường nào? | Được xem displayName nhưng không được xem phone? |

**Một HTTP 200 không đồng nghĩa được thấy tất cả fields.**

Authorization có thể dựa trên:

- RBAC: vai trò hoặc nhóm vai trò.
- ABAC: thuộc tính như department, classification, tenant, purpose.
- ReBAC: quan hệ user–user/user–team, ví dụ manager-of, colleague-of, owner-of.
- Scope từ client credential; session risk hoặc device posture.
- Điều kiện thời gian, trạng thái tài khoản và policy revision.
- Nguồn cấp quyền có thẩm quyền, thường không chỉ là một claim bất biến trong token.

Chọn cơ chế thực tế dựa trên domain, nhưng cache phải **không làm suy yếu** bất kỳ điều kiện kiểm tra nào.

## 3. Phân biệt profile subject và viewer

Một lỗi điển hình:

```java
@Cacheable(cacheNames = "profiles", key = "#userId")
public ProfileDto getProfile(String userId) {
    return repository.loadProfile(userId);
}
```

Nếu method trả projection thay đổi theo principal hiện hành, key chỉ có `userId` là sai:

```text
Request 1:
  Viewer = admin t42, Subject = u17
  Method trả email + số điện thoại
  Cache key = profiles::u17

Request 2:
  Viewer = guest, Subject = u17
  Cache hit profiles::u17
  Guest nhận dữ liệu admin từng được trả
```

**Đây là rò rỉ dữ liệu qua cache**, dù code nguồn có thể kiểm tra quyền trong method: ở lần hit, method có thể **không chạy**.

Khi method có hành vi phụ thuộc principal, không thể cache output theo subject ID một cách mù quáng. Cần thiết kế lại nơi đặt authorization và key, không chỉ thay TTL ngắn hơn.

## 4. Security invariant phải được kiểm tra trên mọi cache path

Mô hình một request:

```mermaid
flowchart TD
    A["Authenticated request"] --> B["Resolve tenant + subject + required action"]
    B --> C{"Authorize hiện hành?"}
    C -- "Không" --> D["403/404 theo security policy, không tiết lộ data"]
    C -- "Có" --> E["Determine allowed projection"]
    E --> F["Lookup scoped/versioned cache"]
    F --> G{"Hit còn hợp lệ?"}
    G -- "Có" --> H["Recheck constraints nếu policy yêu cầu"]
    H --> I["Return permitted projection"]
    G -- "Miss / stale" --> J["Load authoritative record có source budget"]
    J --> K["Project allowlisted fields"]
    K --> L["Version-aware publish"]
    L --> I
```

Mọi nhánh cần bảo đảm:

1. Người xem đã được xác thực phù hợp.
2. Tenant và resource scope được xác định từ nguồn đáng tin, không tin tùy ý client query param.
3. Authorization được thực hiện **trước khi trả dữ liệu cached**.
4. Cache value không chứa fields vượt quá projection mà đường đọc có thể trả.
5. Khi cấp quyền thay đổi, cache không tiếp tục cho phép hành động bị thu hồi theo security contract.
6. Cache failure không mặc định chuyển thành “cho phép đọc”.
7. Trả lỗi không làm lộ việc subject tồn tại ở tenant khác nếu policy yêu cầu che giấu.

Không có một thứ tự proxy Spring Cache nào tự đảm bảo các bất biến này trong mọi cấu hình. **Test hit path** là bắt buộc.

## 5. Một bảng threat model đơn giản

| Mối đe dọa | Đường gây ra | Biện pháp |
| --- | --- | --- |
| Cross-tenant leak | Key không có tenant, repository không lọc tenant | Tenant isolation ở DB/query + key scope |
| Cross-viewer leak | Cache output theo subject ID | Projection public hoặc viewer/policy scoped key |
| Role downgrade còn thấy dữ liệu | TTL dài/permission snapshot cũ | Current authorization, revocation generation/fail closed |
| Bị đoán ID (IDOR) | API kiểm tra object existence nhưng không kiểm tra object permission | Resource-level authorization trước dữ liệu |
| Data oversharing | Cache full ORM entity rồi serialize cho client | Field allowlist và DTO immutable |
| Session/logout stale | Cache `isAllowed=true` quá lâu | Không cache positive decision nếu yêu cầu revoke tức thời |
| Cache poisoning | Tenant/locale/claims từ headers không trusted | Canonical key từ authenticated context |
| Rò thông tin qua Redis | Key chứa email/token hoặc Redis ACL rộng | Opaque IDs, TLS/ACL, logs redacted |
| Cache stampede | Revocation/flush làm nhiều misses | Per-key coalescing + global source budget |
| Old loader resurrects data | DB UPDATE/DELETE rồi loader put revision thấp | Source revision/generation/fencing |
| Negative cache sai | 403/404 bị cache cho viewer khác | Scope đúng và không biến lỗi thành NOT_FOUND |
| HTTP shared cache leak | CDN cache GET /users/{id} cá nhân hóa | `Cache-Control: no-store`/private và CDN bypass |

Đây là threat model cho thiết kế cache, không thay thế security review hoặc policy của tổ chức.

## 6. Phân loại dữ liệu hồ sơ trước khi cache

Không phải mọi trường hồ sơ cần cùng chính sách.

| Nhóm trường | Ví dụ | Cache recommendation |
| --- | --- | --- |
| Public profile | Tên công khai, avatar đã được phép công bố | Có thể cache theo subject+tenant+schema, nếu authorization/publicness được kiểm soát |
| Directory-visible | Email công việc, team | Cache projection theo policy/relationship scope, có invalidation |
| Self-only | Email cá nhân, số điện thoại riêng | Ưu tiên no-store HTTP; nếu cache nội bộ, hạn chế scope và lifetime |
| HR/sensitive | Lương, giấy tờ, thuộc tính nhạy cảm | Tránh cache nếu không có nhu cầu/kiểm soát đủ; source-authoritative |
| Security state | Tài khoản khóa, token revoked, MFA status | Không suy quyền từ bản cached stale; require authoritative policy |
| Derived UI fields | Avatar thumbnail URL, display preferences | Cân nhắc L1/L2 khi không gây rò dữ liệu |
| Metadata | `profileRevision`, `policyRevision` | Có thể dùng để guard, phải tin cậy và có update protocol |

**Nguyên tắc data minimization:** chỉ cache những dữ liệu thật sự cần để đáp ứng đường đọc và chỉ với thời gian/phạm vi được phép.

Cache value thường nên là **immutable DTO**. Không đưa entity JPA có lazy properties, relation nhạy cảm, persistence context hoặc object có method mutate vào shared cache.

## 7. Hai chiến lược cache: bản dữ liệu gốc và projection

### Phương án A — Cache canonical source snapshot

```text
Redis: profile:t42:u17:revision218 -> dữ liệu đầy đủ nội bộ
GET -> authorize viewer -> load snapshot -> lọc trường -> trả DTO
```

**Ưu điểm:** một shared copy có thể hỗ trợ nhiều projections.

**Nhược điểm:** cache server giữ PII rộng, thao tác deserialize có thể lộ field thừa; một sai sót trong projection có phạm vi nghiêm trọng. Phải có ACL mạnh, encryption/retention, zero-trust policies và field minimization.

Có thể phù hợp khi cache là một thành phần tin cậy trong backend với vận hành bảo mật chặt, nhưng không mặc định tối ưu.

### Phương án B — Cache projected view có scope

```text
profilePublic:t42:u17:v3 -> public fields only
profileDirectory:t42:viewerScope:subject:policyV -> directory fields
profileSelf:t42:u17:v3 -> self-allowed DTO
```

**Ưu điểm:** giới hạn dữ liệu trong từng entry; đường đọc ít nguy cơ serialize quá mức.

**Nhược điểm:** nhiều variants, key cardinality tăng và invalidation phức tạp; viewer policy/relation thay đổi cần xóa/đổi key.

**Lựa chọn thực dụng:** cache public projection theo subject để tận dụng reuse, còn private/directory projections dùng scope/TTL/authorization phù hợp, thậm chí không cache nếu lợi ích nhỏ hơn rủi ro.

## 8. Permission checks độc lập với cache dữ liệu

Không nên đồng nhất hai nhiệm vụ:

```text
A. authorize(viewer, action, subject, context) -> ALLOW/DENY
B. loadProfile(subject) -> record revision R
C. project(record, allowedFields) -> response
```

Nếu `authorize` trả DENY, không chạy B/C cho đường trả dữ liệu.

Khi A trả ALLOW, điều đó chỉ áp cho:

- Một viewer/principal.
- Một action (read self, read directory, read admin fields...).
- Một subject/resource và tenant cụ thể.
- Một set policy inputs ở một thời điểm.
- Một security version hoặc risk context nếu nghiệp vụ yêu cầu.

Không suy rằng ALLOW read-directory đồng nghĩa ALLOW read-private. Và không dùng `viewer's ADMIN role` mà bỏ qua tenant/relationship/resource classification.

### Có được cache quyết định quyền không?

Có thể trong một số hệ thống, nhưng phải có **revocation contract** và chính sách freshness riêng. Với quyền cần thu hồi tức thời, positive authorization cache TTL dài thường không phù hợp. Phân tích cụ thể ở phần sau.

## 9. Cache key cần mô tả đúng identity của kết quả

Một key mẫu cho projected view:

```text
{service}:{environment}:{schema}:
{tenant}:{subject}:{projection}:{viewerScope}:{policyGeneration}

profile-svc:prod:v4:t42:u17:directory:team-A:acl-982
```

Không nhất thiết mọi thành phần luôn xuất hiện, nhưng phải hiểu:

| Thành phần | Mục đích |
| --- | --- |
| `service/environment` | Tránh chia sẻ namespace giữa các ứng dụng/môi trường |
| `schemaVersion` | Tách format key/payload khi deploy |
| `tenant` | Không trùng key giữa tenants |
| `subjectId` | Profile được xem |
| `projection` | Public/self/directory/admin... |
| `viewerScope` | Chỉ có ý nghĩa khi các viewers trong scope nhận kết quả giống hệt |
| `policyGeneration` | Ngăn dùng bản chiếu cũ sau policy change nếu được cập nhật đúng |
| `locale`/`currency` | Khi output thay theo input đó |
| `profileRevision` | Khi dùng immutable snapshot/versioned values |

**Key đủ scope nhưng authorization vẫn phải được kiểm tra.** Viewer scope hoặc policy generation không chứng minh caller hiện nay vẫn được cấp quyền.

## 10. Vì sao chỉ thêm viewerId vào key chưa đủ?

Một sửa chữa vội:

```text
profile:t42:u17:viewer-u20
```

Nó ngăn **trực tiếp** viewer u21 nhận cache entry của u20 nếu mọi đường chọn key đều đúng. Nhưng:

- Viewer u20 vừa bị chuyển bộ phận, mất quyền nhưng key vẫn còn.
- U20 từng là manager của u17, nay không còn quan hệ đó.
- Policy field visibility thay đổi.
- U20 bị khóa hoặc session bị revoke.
- Một admin dùng “view-as”/impersonation khác cần policy đặc biệt.
- Key không chứa locale hoặc version làm response sai variant.
- Một permission guard nằm **bên trong @Cacheable method** sẽ không chạy trên hit.

**Thêm viewerId là biện pháp tách biến thể, không phải permission enforcement.**

Một chiến lược đáng tin hơn là giữ authorization check bên ngoài cached method hoặc kiểm revision/epoch từ nguồn phù hợp **trước khi** dùng cached projection.

## 11. Viewer scope rộng hay hẹp: đánh đổi cache hit và memory

Giả sử có 500 viewers đều được phép xem cùng public projection của u17.

**Key theo từng viewer:**

```text
public:t42:u17:viewer-u01
public:t42:u17:viewer-u02
...
public:t42:u17:viewer-u500
```

Có thể tạo 500 bản giống hệt nhau, tăng RAM và invalidation fan-out, dù output public thực sự không phụ thuộc viewer.

**Key theo projection public:**

```text
public:t42:u17:schema-v3
```

Chỉ một bản. Mọi viewer đủ điều kiện có thể dùng, nếu publicness được xác định chính xác và route không cá nhân hóa.

Với directory visibility, group/team scope chỉ có thể dùng chung nếu **mọi viewer trong scope thật sự nhận cùng field set và permission semantics**; nếu quan hệ per-person khác nhau, phải dùng key/view đúng scope hoặc bỏ cache projection.

### Quy tắc

1. Lặp dữ liệu không phụ thuộc viewer → cache theo resource/projection.
2. Dữ liệu phụ thuộc quyền viewer → cần authorization hiện hành; key phản ánh những input xác định output.
3. Nếu permission state thay đổi quá thường xuyên và mỗi viewer có kết quả khác → cân nhắc không cache personalized projection.
4. Dùng canonical DTO không chứa secrets thay vì cache nguyên entity và cố gắng filter muộn.
5. Đo key cardinality thực, không tối ưu hit rate bằng cách làm rộng scope thiếu an toàn.

## 12. Namespace và key encoding phải không rò PII

Một key Redis dạng:

```text
profile:tenant=t42:email=an@example.test:viewer-token=eyJ...
```

là thiết kế kém, vì Redis key có thể xuất hiện trong:

- Monitoring, CLI, traces và debug logs.
- Memory dumps, backups/snapshots theo cấu hình.
- Metrics cardinality hoặc application error messages.
- Administrative tools và operational exports.

Nên dùng opaque/stable IDs, không đưa access tokens, email, phone hay raw permission grants vào key. Nếu cần biểu diễn một normalized scope dài, có thể băm **canonical normalized input** và có chiến lược chống collision phù hợp.

Ví dụ:

```text
profile:prod:v4:t42:subject-u17:projection-directory:scope-h7a2
```

Hash của sensitive scope không tự mã hóa toàn bộ dữ liệu; collision, enumeration và thông tin từ metadata vẫn cần được phân tích. Không coi key hashing là encryption hoặc authorization.

## 13. Khi nào không cache private profile?

Hãy mạnh dạn **không cache** nếu:

- Dữ liệu cực nhạy cảm và ít được đọc lặp lại.
- Viewer-specific projection có cardinality gần bằng số requests.
- Revocation phải có hiệu lực tức thì mà hệ thống không đủ cơ chế version validation.
- Người dùng yêu cầu xóa/thay đổi dữ liệu theo nghĩa vụ pháp lý mà cache retention không kiểm soát đủ.
- Dữ liệu chứa secrets/session recovery tokens, authentication factors.
- Phát sinh rủi ro lớn nếu stale, ví dụ account restrictions/entitlements tại bước quyết định.
- Cache chỉ giúp giảm một lượng DB load không đáng kể so với complexity/cost.

Mục tiêu của DATA_CACHING là giảm độ trễ và tải nguồn **mà vẫn kiểm soát tính đúng đắn, độ mới, dung lượng**; bỏ cache với dữ liệu không phù hợp là một quyết định kỹ thuật đúng đắn.

## 14. Nguy cơ “authorization inside @Cacheable”

Ví dụ lỗi:

```java
@Cacheable(cacheNames = "profileDetails", key = "#subjectId")
public ProfileDetails read(String subjectId) {
    authorization.requireCanReadPrivate(subjectId);
    return repository.loadPrivate(subjectId);
}
```

Trong lời gọi lần đầu, authorization chạy. Nhưng khi cache hit, Spring Cache có thể trả value mà không gọi method, nên permission check trong method không được thực hiện.

**Thiết kế lại boundary:**

```java
public ProfileView readProfile(PrincipalContext viewer,
                               String subjectId) {
    authorization.requireCurrentAccess(
        viewer, subjectId, "profile:read");
    return profileCacheReader.loadAllowedView(
        viewer.tenantId(), subjectId, viewer.projectionScope());
}
```

Đây là **pseudocode**: authorization và policy cần lấy từ nguồn hiện hành, không chỉ `PrincipalContext` client tự khai. Cached method chỉ nhận input đã canonicalized; key/projection phải không cấp dữ liệu vượt quá quyền.

Nếu cần field-level conditions liên tục, có thể load một minimal canonical snapshot nội bộ rồi áp projection sau check, thay vì cache final output per viewer.

## 15. Read path mẫu: authorize rồi chọn projection

```mermaid
sequenceDiagram
    participant U as Viewer
    participant API as Spring Boot API
    participant AZ as Authorization service/source
    participant L1 as Caffeine L1
    participant L2 as Redis L2
    participant DB as Profile DB
    U->>API: GET /tenants/t42/profiles/u17
    API->>AZ: canRead(viewer, subject, fields, context)
    alt DENY
        AZ-->>API: DENY
        API-->>U: 403/404 theo policy
    else ALLOW + allowed field set/policyGeneration
        AZ-->>API: allowed projection + current guard
        API->>L1: GET scoped key
        alt L1 valid hit
            L1-->>API: immutable projection
        else L1 miss/stale
            API->>L2: GET scoped key
            alt L2 valid hit
                L2-->>API: projection
            else L2 miss/stale
                API->>DB: load permitted source snapshot
                DB-->>API: source revision
                API->>L2: conditional publish
            end
        end
        API-->>U: Minimal allowed ProfileView
    end
```

Trong triển khai thực, những phần authorization và source load có thể cần kiểm tra trong cùng transactional/versioned consistency model để giải quyết thu hồi quyền đồng thời. Không coi một check rất sớm là đủ cho mọi strict revocation requirement khi request chậm.

**Chia sẻ cache data khác với chia sẻ authorization decision.** Lưu chỉ projection được phép và không bỏ qua guard trên hit.


## 16. Cache quyết định quyền: positive allow là vùng nguy hiểm

Giả sử ứng dụng cache:

```text
authz:tenant=t42:viewer=u20:subject=u17:action=viewPrivate -> ALLOW
TTL = 15 phút
```

Đến phút 1, chủ hồ sơ thu hồi quyền `u20`. Nếu API vẫn tin entry ALLOW còn fresh cho tới phút 15, người bị thu hồi có thể tiếp tục xem private profile trong 14 phút.

Cần phân biệt **permission decision cache** với **profile data cache**:

| Loại | Khi stale | Rủi ro |
| --- | --- | --- |
| Positive `ALLOW` | Người đã mất quyền vẫn được truy cập | Lộ dữ liệu |
| Negative `DENY` | Người vừa được cấp quyền vẫn bị từ chối | Giảm khả dụng |
| Profile public projection | Người xem thấy tên/avatar cũ | Tùy chính sách |
| Profile private projection | Dữ liệu riêng tư cũ, bị dùng sai người | Có thể nghiêm trọng |
| Current auth policy generation | Không nhận ra revocation | Vô hiệu hóa guard |

Không thể lấy “cả hai đều có TTL 60 giây” để kết luận chúng có cùng độ an toàn. Với quyền cần thu hồi khẩn cấp, **không cache positive allow** hoặc dùng một cơ chế version/epoch/revocation đủ tin cậy, đã được kiểm thử end-to-end.

### Negative authz có an toàn hơn không?

Một `DENY` stale thường làm giảm khả dụng thay vì lộ dữ liệu, nhưng cũng cần xem xét tình huống đổi quyền, support incident hoặc business workflows. Không được cache `DENY` quá rộng khiến tenant A/subject B bị áp sang người khác, và không biến dependency timeout thành DENY hay ALLOW mà không có policy rõ.

## 17. Revocation SLO phải được viết trước khi đặt TTL

Một hợp đồng có thể là:

> Sau khi quản trị viên thu hồi quyền `profile:read-private` ở thời điểm DB commit, không request mới nào được cho phép dựa trên quyền đã thu hồi.

Đây là mục tiêu **rất nghiêm ngặt**: phải xác định “request mới”, thời điểm quyết định, concurrent requests và nguồn ủy quyền.

Một hợp đồng mềm hơn:

> Mọi request có quyền phụ thuộc vào ACL phải chuyển sang policy generation mới trong tối đa một số giây đã công bố.

Cả hai đều cần chứng minh bằng kiến trúc, không chỉ TTL.

**Mô hình không có hard guarantee nếu chỉ dùng TTL:** nếu `ALLOW` được cache trong 60 giây, sau DB commit revoke ở giây thứ 1, cửa sổ sử dụng quyền cũ có thể gần 59 giây. Nếu L1 nhận bản cũ từ L2 và reset TTL, cửa sổ còn có thể dài hơn.

### Chọn fail-closed

- Khi service xác thực/ủy quyền có lỗi, không tự coi `ALLOW` vì cache còn bản cũ.
- Với dữ liệu nhạy cảm, thiếu xác nhận quyền hiện hành → trả lỗi hoặc từ chối an toàn theo policy.
- Không khẳng định `403` luôn đúng cho mọi lỗi hạ tầng: có thể trả `503` để phản ánh lỗi tạm, nhưng **không** tiết lộ dữ liệu.
- Log/audit lý do quyết định ở mức không chứa PII không cần thiết.
- Không “nới TTL khi authz service outage” nếu điều đó cho phép quyền đã revoke.

## 18. Policy revision và permission generation

Một cách tránh dùng projection sai sau thay đổi policy là gắn version:

```text
tenant t42:
  policyGeneration = 103
viewer u20:
  grantsRevision = 78
subject u17:
  aclRevision = 54

key = profile:t42:u17:directory:scope-teamA:pg103:gr78:acl54
```

Khi grants hoặc ACL đổi, version trong key đổi; entry thuộc generation cũ không còn được lookup bởi đường đọc nhận generation mới.

**Nhưng chỉ có ích nếu các versions được lấy từ nguồn bảo đảm freshness theo yêu cầu.** Nếu `grantsRevision=78` cũng được cache trên JVM 5 phút, thì revocation 79 vẫn không được nhìn thấy và key cũ vẫn được truy cập.

### Các mô hình thiết kế

1. **Authoritative check mỗi request:** phù hợp revocation nghiêm ngặt, chi phí source/authz cao hơn.
2. **Epoch/version từ authoritative low-latency service:** chỉ đủ nếu nguồn epoch có giao thức cập nhật/độ mới theo SLO.
3. **Push invalidation tới mọi L1:** cần durable delivery hoặc catch-up cho offline pods; broadcast thuần túy có thể mất.
4. **Signed short-lived authorization capability:** giảm lượng check nhưng vẫn có cửa sổ revoke đến khi hết hạn nếu không có revocation list/epoch check.
5. **Versioned immutable projection:** giúp không dùng lại bản chiếu cũ nhưng vẫn cần current pointer tin cậy.

Đừng dùng token JWT có role 30 phút rồi tuyên bố Redis TTL 5 giây làm quyền được thu hồi trong 5 giây: nếu authorization chỉ dựa vào JWT claim chưa hết hạn, vấn đề nằm trước Redis.

## 19. Thay đổi quan hệ người xem–chủ hồ sơ

Quyền không chỉ thay đổi khi role đổi. Ví dụ:

- Nhân viên u20 chuyển từ nhóm A sang nhóm B.
- u20 không còn là manager của u17.
- u17 chuyển tenant.
- Chủ hồ sơ chặn người xem u20.
- User bật chế độ ẩn số điện thoại.
- Chính sách công ty đổi visibility rule cho toàn bộ directory.
- Tenant mất hiệu lực subscription.
- Support session impersonation kết thúc.

Mỗi trường hợp có thể làm **field set**, access decision và cache identity thay đổi dù profile source record chưa update.

### Invalidation dependencies

| Sự kiện | Có thể cần invalidate |
| --- | --- |
| `ProfileUpdated(subject)` | Data snapshot và các projections của subject |
| `ViewerRoleChanged(viewer)` | Permission decisions và viewer-specific projections |
| `MembershipChanged(viewer,group)` | Relationship/group-based views |
| `ProfileVisibilityChanged(subject)` | Public/directory/private projections, CDN public representation nếu có |
| `TenantPolicyChanged(tenant)` | Policy generation + affected authorization/read caches |
| `UserDisabled(viewer)` | Active session/permission state, không chỉ profile data |
| `SubjectDeleted(subject)` | Data projections, negative cache và HTTP response |
| `AccessRevoked(viewer,subject)` | Relationship-based policy decision và scoped views |

**Phải lưu dependency graph hoặc dùng thế hệ/version phù hợp**. Xóa riêng key `profile:t42:u17` không đủ nếu đã cache nhiều viewer-specific projections hoặc Caffeine L1 trên nhiều JVM.

## 20. Profile revision không bằng permission revision

Giả sử profile u17 đang ở revision 218, còn ACL revision 53 → 54 sau một revoke. Dữ liệu hồ sơ không hề đổi nên `profileRevision=218` vẫn đúng.

Nếu key chỉ là:

```text
profile:t42:u17:revision218
```

nó không nhận biết ACL đã đổi. Với cached projection đã chứa private fields của viewer từng được phép, key vẫn có thể match.

Vì vậy cần ít nhất hai miền version:

- **Data revision:** nội dung nguồn thay đổi.
- **Access/policy revision:** tập quyền hoặc quy tắc chiếu trường thay đổi.

Có thể cần thêm relation generation, tenant policy epoch và schema version. Nhưng không nhất thiết nhét mọi version vào key: có thể xác thực authorization hiện hành mỗi request rồi chỉ cache **public/minimal data**, giảm số variants.

### Tách dữ liệu và quyền là cách giảm complexity

Nếu mỗi request cần kiểm quyền mới, cache canonical **public-only** profile data để giảm DB QPS vẫn hữu ích. Các trường private có thể lấy từ source ở đường hiếm, thay vì cache 10.000 viewer-specific private projections.

## 21. Projection dạng allowlist, không phải blacklist

Một anti-pattern:

```java
Map<String, Object> fields = convertEntityToMap(profile);
fields.remove("passwordHash");
fields.remove("securityFlags");
return fields; // Có thể vô tình để lộ trường mới!
```

Khi schema thêm `nationalId` hoặc `privateNotes`, blacklist cũ không biết để loại. An toàn hơn là định nghĩa allowlisted DTO:

```java
public record PublicProfileView(
    String userId,
    String displayName,
    String avatarUrl,
    long profileRevision
) {}

public record DirectoryProfileView(
    String userId,
    String displayName,
    String avatarUrl,
    String workEmail,
    long profileRevision,
    long policyGeneration
) {}
```

**Đừng coi DirectoryProfileView là automatically safe**; chỉ tạo/trả sau khi business authorization quyết định field `workEmail` được thấy.

### Immutable DTO

- Dùng record/immutable classes nếu phù hợp.
- Không trả JPA entity với lazy relationships và mutable state.
- Không để các caller có thể sửa trực tiếp cached object.
- Xóa/hạn chế những field không cần cho response.
- Tách serialization schema với source revision.
- Với dữ liệu có consent, kiểm tra consent/policy trước khi dựng projection.
- Có test đảm bảo field mới thêm vào entity **không tự xuất hiện** trong DTO/JSON API.

## 22. Dùng Spring Security đúng vị trí, tránh suy từ request không tin cậy

Những dữ liệu như `tenantId`, `viewerId`, scopes và groups phải lấy từ trusted authentication/authorization context hoặc được xác minh với nguồn có thẩm quyền.

Anti-pattern:

```java
@GetMapping("/tenants/{tenantId}/profiles/{subjectId}")
ProfileView read(@PathVariable String tenantId,
                 @PathVariable String subjectId,
                 @RequestHeader("X-Role") String role) {
    return profileService.read(tenantId, subjectId, role);
}
```

Nếu `X-Role` do client tự đặt và service tin nó, attacker có thể tự khai `ADMIN`. Cache key đủ role cũng không ngăn được.

### Spring Security context

Với request qua Spring Security filter chain, `Authentication`/principal chứa dữ liệu được xác thực, nhưng:

- Claims có thể cũ so với DB revoke.
- Spring Security expression `hasRole('ADMIN')` không tự kiểm tenant/subject/field scope.
- `@PreAuthorize` cần bảo đảm method được gọi qua Spring AOP proxy và advisor order phù hợp.
- Method security ở một method `@Cacheable` có thể tương tác với caching advisor; không giả định thứ tự kiểm tra/short-circuit luôn đảm bảo mà không test.
- Service account/on-behalf-of/impersonation có các chiều policy riêng.
- Async tasks có thể không tự mang nguyên security context một cách an toàn; cần explicit context propagation.

**Thiết kế boundary rõ:** service kiểm access **ngoài** cached data method, tránh phụ thuộc vào một advisor order khó kiểm chứng.

## 23. Một cấu trúc Spring Boot an toàn để bắt đầu

Chia service thành ba vai trò:

```text
ProfileController
    |
    v
AuthorizedProfileService
    |----> ProfileAuthorizationPort (policy hiện hành)
    |
    +----> PublicProfileCacheReader (data tối thiểu, không quyết định quyền)
    |
    +----> PrivateProfileSourceReader (source khi policy yêu cầu)
    |
    v
Response DTO (đã allowlist fields)
```

Pseudocode:

```java
public final class AuthorizedProfileService {
    private final ProfileAuthorizationPort policy;
    private final PublicProfileCacheReader publicProfiles;
    private final ProfileRepository repository;

    public ProfileView read(ProfileRequestContext ctx,
                            String subjectId) {
        // ctx đã được xây từ principal được xác thực,
        // không trực tiếp từ role/tenant headers của client.
        AccessGrant grant = policy.requireCurrentGrant(
            ctx.viewerId(), ctx.tenantId(), subjectId,
            "profile:read", ctx.requestedFieldScope());

        PublicProfileView base = publicProfiles.read(
            ctx.tenantId(), subjectId);

        if (grant.projection() == Projection.PUBLIC) {
            return ProfileView.fromPublic(base);
        }

        // Áp field-level policy; có thể đọc nguồn cho dữ liệu private.
        PrivateFields permitted = repository.loadPermittedFields(
            ctx.tenantId(), subjectId, grant.allowedFields(),
            grant.requiredRevision());

        return ProfileView.mergeAllowlisted(base, permitted, grant);
    }
}
```

**Đây là mã minh họa kiến trúc**, không thể copy chạy ngay: các interfaces/types phải được hiện thực, policy phải chống race và repository phải enforce tenant/field scope. Khi request cần strict revocation tới thời điểm hoàn tất, cần version check/transactional decision model ở gần thời điểm trả response.

### Lợi ích

- Public data có thể reuse từ Caffeine/Redis mà không mang PII dư.
- Authorization chạy mỗi request ở boundary rõ.
- Private fields không bị cache một cách ngẫu nhiên.
- Có thể đo riêng cache data và chi phí authz.
- Khả năng thay provider không kéo theo thay đổi access policy.


## 24. @Cacheable trên hàm lấy public DTO: thuận tiện và phải đúng key

Ví dụ một method chỉ lấy projection public đã được xác nhận là public theo policy:

```java
@Service
public class PublicProfileCacheReader {
    private final ProfileRepository repository;

    public PublicProfileCacheReader(ProfileRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "publicProfile",
        key = "#tenantId + ':' + #subjectId + ':v3'",
        sync = true
    )
    public PublicProfileView read(String tenantId, String subjectId) {
        return repository.loadPublicProfile(tenantId, subjectId);
    }
}
```

**Điều kiện:** method không chứa logic viewer-specific, không trả dữ liệu private, repository enforce tenant boundary và profile publicness không bị lấy sai. Nếu subject chuyển từ PUBLIC sang PRIVATE, entry đã cache cần invalidate hoặc read gate phải kiểm trạng thái công khai hiện hành trước khi trả.

Không dùng `@Cacheable(sync=true)` để giả định đã có distributed single-flight trên 20 JVM. Provider có thể coalesce loaders trong phạm vi một cache instance, không ngăn nhiều pods cùng miss.

### Spring AOP self-invocation

Nếu caller trong cùng bean gọi `this.read(...)` ở Spring proxy mode thông thường, caching advice có thể không chạy. Unit tests gọi POJO trực tiếp cũng không chứng minh annotation hoạt động. Integration test phải gọi method qua Spring bean/proxy thật.

## 25. Một cache region chứa một kiểu projection rõ ràng

Không nên dùng chung `profile` cho cả:

```text
publicProfile -> PublicProfileView
privateProfile -> PrivateProfileView
adminProfile -> AdminProfileView
```

nếu cache manager/serializer/key scheme không bảo đảm tách kiểu. Với Redis, type mismatch/rolling schema upgrades có thể gây deserialize error hoặc lộ fields không thuộc representation kỳ vọng.

Gợi ý regions:

| Region | Value | Key dimension | Độ nhạy |
| --- | --- | --- | --- |
| `publicProfile` | PublicProfileView | tenant, subject, schema | Thấp hơn, theo publicness policy |
| `directoryProfile` | DirectoryProfileView | tenant, subject, projection/policy scope | Trung bình |
| `selfProfileDraft` | PrivateProfileView | tenant, subject, viewer=self, version | Cao, nhiều trường hợp không cache |
| `profileAuthzDecision` | Decision metadata | viewer, subject, action, policy version | Rất nhạy với revoke; ưu tiên không cache |
| `profileExistence` | Existence/negative | tenant, subject, visibility context | Có thể làm lộ tồn tại, phải kiểm scope |

**Không để tên region quyết định access.** Đường data retrieval và authorization vẫn phải enforce permission cùng policy của endpoint.

## 26. Caffeine L1: nhanh nhưng quyền không tự cập nhật giữa JVM

Caffeine giúp giảm network và load cho các public/minimal projections:

```java
Cache<PublicProfileKey, PublicProfileView> cache =
    Caffeine.newBuilder()
        .maximumSize(25_000)
        .expireAfterWrite(Duration.ofSeconds(20))
        .recordStats()
        .build();
```

Đây là ví dụ tạo cache, cần import và bean singleton trong ứng dụng.

Cân nhắc:

- Một pod restart sẽ mất L1, pod khác còn L1 cũ.
- Invalidation trong JVM A không xóa L1 của JVM B.
- `expireAfterWrite` không tự làm mới quyền từ DB.
- `maximumSize` giới hạn số entry, không đo heap bytes chính xác.
- Cached mutable object có thể bị request khác sửa.
- Khi profile chuyển PRIVATE, bản `PublicProfileView` cũ có thể vẫn được trả nếu API tin `PUBLIC` chỉ từ cached DTO.

**Với publicness/permission thay đổi nhanh, cần guard hiện hành hoặc invalidate mọi affected L1 theo cơ chế đáng tin**. TTL ngắn chỉ là một lớp giảm rủi ro, không phải hard guarantee.

## 27. Redis L2: chia sẻ data, không tự giải quyết authorization

Redis phù hợp làm L2 khi nhiều JVM đọc cùng public profile working set:

```text
Pod A Caffeine L1 --\
Pod B Caffeine L1 ---+-> Redis L2 -> Source DB
Pod C Caffeine L1 --/
```

Lợi ích:

- Các pods reuse data snapshot do pod khác populate.
- Giảm duplicate DB loads lúc scale-out.
- Có TTL, eviction, capacity và metrics ở shared tier.
- Với version-aware envelope, hỗ trợ invalidation và conditional publication.

Giới hạn:

- Redis shared value có thể bị đọc bởi mọi client credential có quyền; cần ACL/TLS/network isolation.
- Redis keyspace không phải boundary giữa tenants nếu credentials quá rộng.
- Redis primary/replica có replication lag; đọc replica có thể nhận data cũ.
- Redis Cluster chỉ shard keys, không bảo đảm permission mới nhất.
- Eviction/TTL có thể làm mất marker bảo vệ revocation nếu thiết kế sai.
- Một Redis outage có thể ảnh hưởng nhiều pods cùng lúc và tạo DB avalanche.

**Nếu dữ liệu là private profile, xem xét có thật sự nên đặt ở Redis không**; việc serializer/at-rest protection/retention và least privilege phải tương ứng mức nhạy cảm.

## 28. Cache L1 → L2 và định nghĩa HIT hợp lệ

Một entry chỉ được coi là hit hợp lệ nếu thỏa tất cả:

1. Key đúng tenant, subject, projection, schema và phiên bản scope.
2. Value được deserialize đúng kiểu, không chứa fields vượt projection.
3. Source revision không thấp hơn minimum cần có.
4. Policy/access generation phù hợp khi output phụ thuộc policy.
5. Entry chưa hết expiry/hard deadline theo lớp cache.
6. Caller vẫn có quyền **hiện hành**.
7. Nếu dùng negative hit, key và policy bảo đảm không tiết lộ resource.

```text
Request
  -> Authorize viewer/subject/action
  -> Lookup Caffeine L1
     HIT + guards satisfied: return
     MISS/STALE -> Redis L2
        HIT + guards satisfied: L1 populate + return
        MISS -> Source load + conditional publish
        ERROR -> policy-driven bounded fallback or fail closed
```

**CompositeCacheManager không mặc nhiên tạo cascading cache L1→L2.** Cần read coordinator/custom adapter với semantics rõ. Một lỗi Redis timeout không phải một MISS và không được biến thành `NOT_FOUND`.

## 29. TTL phải gắn với khả năng thay đổi quyền, không chỉ độ nóng

Ví dụ các nhóm dữ liệu:

| Region | TTL minh họa | Ràng buộc quan trọng |
| --- | ---: | --- |
| Public display name/avatar | 30–120s | Publicness change invalidate/version guard |
| Directory projection | 10–30s | ACL/relationship revision phải được kiểm tra |
| Viewer-specific private projection | 0–10s hoặc không cache | Authz/consent/revocation policy |
| Permission `ALLOW` decision | Không cache hoặc rất ngắn với epoch check | Không vượt revoked permission |
| Permission `DENY` | Ngắn theo nghiệp vụ, scope đúng | Không cản grant mới quá lâu |
| Account disabled/suspended | Authoritative guard | Không quyết định từ stale snapshot |

Các con số chỉ là **ví dụ để thảo luận**, không phải TTL production mặc định. Từ database commit tới lúc người không còn quyền bị chặn là **security freshness SLO**, khác TTL entry.

### Một phép tính đơn giản

Một `ALLOW` được cache ở `t=0` với TTL 300 giây, DB revoke ở `t=1`. Trong mô hình không có invalidation/epoch check, cửa sổ dùng quyết định cũ có thể gần 299 giây.

Giảm TTL 300 xuống 30 giây chỉ giảm cửa sổ tiềm ẩn, **không thể biến nó thành 0**. Cần nguồn quyết định hiện hành hoặc giao thức revoke chặt hơn khi yêu cầu.

## 30. Negative cache: phân biệt “không tồn tại” và “không được xem”

Một API có thể trả:

- `404 NOT_FOUND` vì subject không tồn tại trong tenant.
- `403 FORBIDDEN` vì viewer không được xem.
- `404` có chủ đích để **che giấu tồn tại** của subject theo security policy.
- `503` do authz service/DB unavailable.
- `200` chứa projection có giới hạn.

Không bao giờ coi các outcomes này cùng một loại cache miss/negative hit.

### Ví dụ sai

```text
Viewer A bị từ chối xem u17, API trả 404 để giấu tồn tại.
Ứng dụng cache negative key profile:t42:u17 -> NOT_FOUND.
Viewer B có quyền xem u17, cache hit NOT_FOUND.
Kết quả sai và có thể ảnh hưởng nghiệp vụ.
```

### Cách tiếp cận

- Negative existence cache dùng key theo **tenant/resource visibility scope** nếu có thể và thời gian rất ngắn.
- Authorization DENY không nên bị cache thành global `NOT_FOUND` cho mọi viewers.
- Khi CREATE/RESTORE/unhide profile, invalidate negative entries liên quan.
- Khi authz/DB timeout, trả kết quả lỗi theo policy; không ghi negative cache.
- Nếu việc phân biệt tồn tại với không được phép có thể làm lộ thông tin, response/error policy phải thống nhất.
- Không đưa subject identifier raw vào error messages/logs vượt phạm vi cần thiết.

**Negative caching đặc biệt nhạy cảm với multi-tenant và resource enumeration**; kiểm tra security semantics trước khi dùng để giảm tải nguồn.


## 31. Invalidation sau cập nhật hồ sơ và thay đổi quyền

Một hồ sơ có nhiều cache representations nên event nghiệp vụ phải đủ ngữ nghĩa.

Ví dụ các events:

```text
ProfileContentChanged(tenant=t42, subject=u17, profileRev=219)
ProfileVisibilityChanged(tenant=t42, subject=u17, aclRev=55)
ViewerMembershipChanged(tenant=t42, viewer=u20, grantRev=79)
TenantPolicyChanged(tenant=t42, policyGeneration=104)
ProfileDeleted(tenant=t42, subject=u17, incarnation=2)
```

Mỗi event ảnh hưởng những thứ khác nhau:

- `ProfileContentChanged`: invalidates snapshots/projections có phụ thuộc trường đã đổi.
- `ProfileVisibilityChanged`: invalidates publicness/field visibility và mọi projection có thể đã cấp private fields.
- `ViewerMembershipChanged`: cần cập nhật authz floor của viewer và mọi viewer-scoped projections liên quan.
- `TenantPolicyChanged`: thay chính sách trên diện rộng, thích hợp dùng generation thay vì scan từng key trong Redis.
- `ProfileDeleted`: cần chặn old loaders hồi sinh, invalidate HTTP caches và negative/existence semantics.

**Một lệnh `redis.del("profile:"+userId)` không giải quyết mọi cache regions và mọi JVM.**

### Một chuỗi sau DB commit

```mermaid
flowchart TD
    T["DB transaction"] --> A["Update profile/ACL + revision"]
    T --> B["Insert outbox event"]
    A --> C["Commit"]
    B --> C
    C --> D["Durable consumer"]
    D --> E["Update generation/revision floor"]
    E --> F["Invalidate Redis and L1 caches"]
    F --> G["Revalidate/purge public HTTP response if needed"]
    G --> H["Observe state and reconcile"]
```

Thứ tự trong sơ đồ là định hướng; hệ thống thực có thể cập nhật revision floor trước khi invalidation hoàn tất để request không dùng dữ liệu cũ.

## 32. Transactional outbox: cần thiết khi không được mất sự kiện

Anti-pattern:

```text
BEGIN DB
 UPDATE permission SET revoked = true
 COMMIT
 send Redis DEL
 publish invalidate event
```

Nếu ứng dụng crash sau COMMIT nhưng trước invalidate, các caches có thể giữ quyền cũ tới khi hết TTL, vi phạm security SLO.

Một mẫu giảm nguy cơ mất event:

1. Trong cùng DB transaction, thay permission và lưu outbox event chứa `policyRevision`.
2. Commit.
3. Một worker claim event, retry khi lỗi và xử lý idempotent.
4. Update authoritative policy generation/floor nếu cơ chế này được dùng cho request guard.
5. Invalidate hoặc version-switch entries tại các cache tiers.
6. Ghi lại outcome/retry state, cảnh báo backlog quá độ trễ cho phép.
7. Reconcile định kỳ khi event out of order hoặc consumer offline.

**Outbox không tự làm authz an toàn trong mọi cửa sổ**. Sau commit, trước khi worker cập nhật version floor, một request mới có thể vẫn đọc positive ALLOW cached. Với yêu cầu revoke tức thời, authorization check/read path phải biết current revoke state qua nguồn có semantics đủ mạnh, hoặc có protocol barrier/quiescence được chứng minh.

### Event ordering

Hai thay đổi:

```text
Grant rev79: revoke viewer u20.
Grant rev80: grant lại với tập field hẹp hơn.
```

Worker có thể nhận rev80 trước rev79. Nếu handler của rev79 thực hiện “put state cũ” hoặc xóa marker mới hơn, sẽ làm sai quyền. Dùng revision monotonic, idempotent invalidation và không cho event cũ làm giảm generation.

## 33. Loader cũ hoàn tất sau revoke: tình huống TOCTOU

Ví dụ:

```text
t0  Request u20 được authorize theo policyRev53.
t1  Cache miss; loader đọc private profile rev218.
t2  Admin thu hồi quyền u20, DB COMMIT policyRev54.
t3  Hệ thống invalidate viewer-scoped cache.
t4  Loader t0 hoàn tất, put private projection theo policyRev53.
t5  Request mới hit value đó nếu không kiểm current policy.
```

Đây là một race khác với stale TTL. Việc xóa key tại t3 không ngăn writer cũ put lại t4.

### Guard phù hợp

- Mỗi loader nắm `policyGeneration` hoặc decision revision lúc bắt đầu.
- Trước khi publish, so với revision floor hiện hành theo cơ chế tin cậy.
- Redis conditional update có thể dùng Lua/script hoặc transaction logic trong phạm vi key/slot để không cho bản thấp hơn overwrite.
- Khi key bị DELETE/evict, revision floor cần được giữ độc lập nếu muốn fence old loader.
- Spring read path phải kiểm current authorization **trước khi trả**, không chỉ lúc loader bắt đầu.
- Với strict revoke, đảm bảo phiên bản policy không thể bị phục vụ cũ do replica read hoặc L1 lag.

### Ví dụ pseudocode

```java
public void publishIfCurrent(
        ProfileCacheKey key,
        ProfileEnvelope candidate) {

    long currentPolicyGeneration =
        policyFloorStore.currentGeneration(key.tenantId());

    if (candidate.policyGeneration()
            < currentPolicyGeneration) {
        return; // Không lưu projection từ chính sách cũ.
    }

    sharedCache.putConditionallyByRevisions(key, candidate);
}
```

Đây là **pseudocode**, chưa đủ cho một hệ thống permission phức tạp: global tenant generation có thể quá rộng, cần thêm viewer/subject ACL revision. Việc kiểm generation và put cần một giao thức đủ mạnh để không tạo race mới giữa hai bước; conditional Redis update trong cùng atomic operation hoặc versioned key/fencing có thể cần thiết.

**Cache không phải nơi tự phát minh nguồn revision**; authoritative policy/source phải là nơi cấp thứ tự thay đổi.

## 34. Time-of-check/time-of-use và strict revoke

Ngay cả khi gọi `authorization.requireCurrentGrant(...)` mỗi request, vẫn có cửa sổ:

```text
t0  Policy service trả ALLOW.
t1  Request bắt đầu đọc data.
t2  Admin revoke quyền.
t3  Request trả response đã chuẩn bị.
```

Nếu hợp đồng là “request bắt đầu trước revoke có thể hoàn tất”, trường hợp này có thể được cho phép. Nếu hợp đồng là “không byte nhạy cảm nào được trả sau commit revoke”, kiến trúc cần kiểm soát chặt hơn — ví dụ read/decision consistency protocol, validation ở response boundary hoặc cơ chế khóa/epoch barrier — và phải định nghĩa các request in-flight.

Không có một lời khẳng định **“authorize trước cache = 100% không có race”** đúng với mọi chuẩn bảo mật.

### Hỏi những câu này trước khi triển khai

1. Revoke có hiệu lực tính từ **DB commit**, từ policy generation publish hay từ nhận event?
2. Request bắt đầu trước commit được phép hoàn thành không?
3. Nếu authz service unavailable, trả lỗi hay cho degraded mode?
4. Cached positive decision có được dùng không, trong bao lâu?
5. Một role trong JWT đến khi hết hạn có bị xem là quyền hiện hành không?
6. Read replicas, CDN và Caffeine có thể chứa revision cũ trong bao lâu?
7. Cơ chế nào chứng minh bound? Benchmark/fault tests có kiểm tra được không?

**Nếu không có câu trả lời rõ**, hãy chọn chính sách bảo thủ: không cache quyết định ALLOW cho dữ liệu nhạy cảm và không phục vụ stale private projection khi không xác nhận quyền.

## 35. Stampede khi nhiều profile hoặc permission entries bị invalidate

Một đợt tenant policy update có thể làm hàng chục nghìn profile projections đổi generation. Nếu tất cả key cũ bị xóa hoặc không còn match, request đầu tiên tới mỗi profile có thể load nguồn cùng lúc.

Các bảo vệ:

| Lớp | Mục tiêu |
| --- | --- |
| Per-key single-flight trong JVM | Gom nhiều thread load cùng key |
| Distributed coalescing nếu cần | Giảm duplicate loads qua nhiều JVM |
| Global source QPS/concurrency limit | Chặn nhiều key khác nhau đổ vào DB |
| TTL jitter | Giảm đồng loạt hết hạn theo thời gian |
| Admission policy | Không cache những viewer-specific projection ít tái sử dụng |
| Warm-up giới hạn | Làm nóng các public hot profiles ưu tiên |
| Bounded retry/circuit breaker | Không nhân lỗi của Redis/authz service |
| Versioned generation | Chuyển policy mà không nhất thiết scan/xóa mọi key |

**Không dùng stale positive ALLOW chỉ để tránh DB/authz stampede** nếu quyền đã có thể bị revoke. Việc bảo vệ nguồn và bảo vệ privacy không được đánh đổi ngầm.

### Một distributed lock cũng không tự giải quyết

Lease có thể hết hạn trong khi loader chậm; process mới có thể load version mới rồi loader cũ put sau. Cần source revision fencing, cache admission guards và xử lý lỗi timeout rõ.

## 36. Phân biệt lỗi cache và lỗi authorization

Một result type ở tầng ứng dụng có thể phân biệt:

```text
CacheLookup:
  VALID_HIT
  MISS
  EXPIRED
  STALE_SOURCE_REVISION
  STALE_POLICY_GENERATION
  NEGATIVE_HIT
  DESERIALIZE_ERROR
  INFRASTRUCTURE_ERROR

Authorization:
  ALLOW_WITH_SCOPE
  DENY
  UNKNOWN_DEPENDENCY_FAILURE
```

Các trường hợp:

| Trạng thái | Đường xử lý an toàn |
| --- | --- |
| Cache MISS sau authz ALLOW | Source load có permit, project fields |
| Cache STALE sau authz ALLOW | Reject value, reload hợp lệ |
| Redis timeout, authz vẫn ALLOW | Fallback nguồn có budget hoặc lỗi tùy policy |
| Authz DENY, cache hit profile | **Không trả cached data** |
| Authz UNKNOWN vì service lỗi | Không biến UNKNOWN thành ALLOW |
| Cached 404 từ viewer khác | Không được tái dùng nếu scope khác |
| Deserialization lỗi | Cảnh báo/bypass có giới hạn, không cho 200 từ value sai |
| Principal token hết hạn | Authentication failure độc lập cache data |

### Fail closed không có nghĩa vô hạn requests

Khi policy service hoặc Redis lỗi, API có thể trả 503 cho những đường đọc cần current authorization. Cần:

- Fail-fast sau deadline.
- Circuit breaker theo dependency.
- Bounded queue, no retry storm.
- Rate limit anti-enumeration.
- Authz metrics và audit outcomes.
- Không log raw profile payload/tokens.
- Không biến 503 thành cacheable 404.

## 37. HTTP/browser/CDN: API private profile nên có no-store

Một route hồ sơ cá nhân:

```http
GET /api/me/profile HTTP/1.1
Authorization: Bearer <token>
```

Response có thể đặt:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
```

Theo HTTP semantics, `no-store` yêu cầu HTTP caches không lưu response. Nhưng:

- Nó không xóa Caffeine/Redis nội bộ.
- Nó không bảo đảm đã xóa mọi bản copy vốn có từ chính sách trước.
- Nó không thay access control, TLS hoặc data minimization.
- Nó không ngăn logs, snapshots hoặc client cố tình sao lưu.
- Nó không chứng minh session/permission revoke có hiệu lực.

### Spring MVC minh họa

```java
@GetMapping("/api/me/profile")
public ResponseEntity<MyProfileView> me() {
    MyProfileView view = authorizedProfileService
        .readOwnProfile(currentTrustedPrincipal());

    return ResponseEntity.ok()
        .cacheControl(CacheControl.noStore())
        .body(view);
}
```

Đoạn code là khung, cần Spring MVC imports và identity context hợp lệ. Spring Security có thể cấu hình cache headers mặc định, nhưng **phải kiểm HTTP response cuối** qua filter chain, gateway và CDN.

### Khi nào private thay no-store?

`Cache-Control: private, max-age=30` có thể cho phép browser private cache giữ response 30 giây, nhưng shared cache không được lưu. Dùng chỉ khi chính sách data/privacy và revocation cho phép; `private` không phải một cách diễn đạt “không lưu”.

**Không thêm `public`/`s-maxage` cho response cá nhân** chỉ để tăng CDN hit. Header Authorization/Cookie/Set-Cookie không tự là bảo đảm tất cả shared caches sẽ không lưu trong mọi cấu hình.

## 38. Bảo vệ dữ liệu cá nhân trong Redis và memory

Một backend cache hồ sơ có thể chứa PII trong:

- Redis key/value bytes.
- Caffeine heap của mỗi JVM.
- Redis snapshots/backups/AOF nếu bật.
- Client buffers, replication traffic.
- Logs, traces, profiler dumps, support exports.
- Monitoring dashboards và test fixtures.

Các nguyên tắc:

1. **Minimize:** không cache những fields không cần; dùng allowlisted DTO.
2. **Scope:** một cache region cho mỗi loại projection/classification thích hợp.
3. **Transport:** TLS/secure network theo topology.
4. **Access:** Redis ACL/credentials riêng, principle of least privilege.
5. **At rest:** mã hóa lưu trữ/backups nếu policy yêu cầu; kiểm tra cơ chế provider.
6. **Retention:** TTL và cleanup không vượt thời hạn được phép; bản sao/backup cần chính sách riêng.
7. **Secrets:** không đưa access token, refresh token, password hash, TOTP seed vào key/value cache nghiệp vụ.
8. **Deletion:** xóa subject cần tính cả L1, L2, negative/derived projections và HTTP caches nếu có.
9. **Observability:** mask/redact logs; không đưa profile ID/email vào labels high cardinality.
10. **Test/staging:** không dùng PII production không được phép hoặc Redis production endpoint.

**TTL/DEL chỉ là thao tác với live cache entry**, không tự bảo đảm dữ liệu đã bị xóa khỏi backups, logs hoặc thiết bị client. Quy trình xóa dữ liệu phải được thiết kế theo toàn bộ data lifecycle và chính sách áp dụng.

## 39. Serialization và versioning của DTO bảo mật

Caffeine thường giữ Java object; Redis thường giữ bytes serialized. Những điều phải xác minh:

- Chỉ serialize fields thuộc projection đã cho phép.
- Không phụ thuộc serializer tự động duyệt JPA relationships.
- Không mở dynamic polymorphic deserialization từ dữ liệu không tin cậy.
- Versioned envelope gồm `schemaVersion`, `dataRevision`, `policyGeneration`, `projectionType`, `tenantScope` khi cần.
- Rolling release A/B đọc được cache payload tương thích, hoặc dùng namespace khác.
- Deserialize failure là lỗi, không nên làm caller nhận default private data.
- Khả năng purge/cleanup schema cũ được tính capacity.
- Retention của security-sensitive payload được ghi nhận.

Ví dụ envelope:

```json
{
  "schemaVersion": 3,
  "tenantScope": "t42",
  "subjectId": "u17",
  "projection": "PUBLIC",
  "profileRevision": 219,
  "policyGeneration": 104,
  "payload": {
    "displayName": "An",
    "avatarUrl": "/avatars/u17.png"
  }
}
```

**Dữ liệu envelope tự nó không chứng minh quyền.** Caller phải kiểm policy hiện hành; một `policyGeneration` được ghi từ nguồn không đáng tin hoặc đọc từ replica chậm không bảo vệ revoke.

## 40. Metrics: đo hiệu quả mà không lộ người dùng

| Metric | Cách diễn giải |
| --- | --- |
| `profile_cache_lookup_total{tier,region,outcome}` | HIT/MISS/STALE/ERROR; không label theo user |
| `profile_cache_hit_ratio` | Hit rate theo public/directory/private |
| `authz_decision_total{outcome,actionClass}` | ALLOW/DENY/UNKNOWN, cardinality thấp |
| `authz_check_latency_p95_p99` | Chi phí xác thực quyền hiện hành |
| `authz_revocation_visibility_seconds` | DB revoke → request mới bị chặn |
| `profile_stale_rejected_total` | Version guard từ chối cached value |
| `cross_tenant_denied_total` | Số lần policy chặn đọc chéo scope, không log subject raw |
| `profile_source_reads_qps` | Tải nguồn khi cache miss |
| `cache_invalidation_lag_seconds` | Profile/ACL commit → cache đạt generation mới |
| `redis_error_total` | Timeout/connection/deserialize failures |
| `caffeine_eviction_total` | Memory pressure/hotset |
| `profile_response_latency_p95_p99` | Hiệu năng đường đọc end-to-end |
| `profile_sensitive_fields_leaked_total` | **Sự cố**; phải xử lý incident chứ không chỉ thống kê |

### Gợi ý tracing an toàn

- Trace span cho authn, authz, L1, L2, source và projection.
- Dùng route template/tenant tier thay raw tenant ID nếu metrics shared.
- Không log email, phone, subject list, cache key, token hoặc value.
- Audit access có thể cần subject ID theo policy riêng, với quyền truy cập/retention kiểm soát, khác với application debugging logs.
- Mọi permission DENY/UNKNOWN cần ghi lý do theo mã chính sách không gây lộ.
- Đo sourceRevision/policyGeneration mismatch trong hệ thống kiểm thử/probes có kiểm soát.

**Hit rate cao không là tiêu chí thành công nếu một người từng mất quyền vẫn đọc được hồ sơ.**


## 41. Sizing cache: private projections làm nổ cardinality

Giả sử một directory có:

- 100.000 profiles.
- 20.000 viewers.
- Mỗi viewer có thể xem trung bình 500 profiles.
- Private/directory projection payload trung bình 1,5 KiB, chưa gồm overhead.
- Public projection trung bình 0,5 KiB.
- Tạm bỏ qua fragmentation, metadata và compression.

Nếu cache **một directory projection riêng cho mỗi cặp viewer–subject**:

\[
N_{\text{viewer-subject}}
=20.000\times500
=10.000.000\ \text{entries}
\]

\[
M_{\text{payload}}
=10.000.000\times1{,}5\ \text{KiB}
\approx14{,}31\ \text{GiB}
\]

Đó chỉ là serialized payload trong mô hình lý tưởng; thêm key strings, object overhead, Redis metadata, replication, persistence buffers và headroom có thể tốn nhiều hơn.

Nếu chỉ cache **một public projection theo subject**:

\[
M_{\text{public}}
=100.000\times0{,}5\ \text{KiB}
\approx48{,}83\ \text{MiB}
\]

Khoảng cách về cardinality rất lớn. Dĩ nhiên public projection không chứa directory/private fields, nên không thể thay thế mọi query. Nhưng nó cho thấy vì sao **cache thứ được dùng chung an toàn** thường có lợi hơn cache mọi biến thể người xem.

### Đánh đổi

- Key quá rộng → rủi ro lộ dữ liệu.
- Key quá hẹp → cache rất nhiều bản trùng nhau, hit rate thấp, eviction cao.
- Cách đúng không phải cực đoan nào: chia dữ liệu thành public/shared và private/authorization-sensitive; đo access patterns và giữ boundary rõ.

## 42. Tính tải nguồn khi L1/L2 cache và authz đều có chi phí

Một hệ thống có:

- 15.000 profile GET/s.
- Mỗi request cần một authorization check hợp lệ.
- 70% đường đọc đủ điều kiện dùng public projection.
- Caffeine L1 hit 80% **trong nhóm public requests**.
- Redis L2 hit 90% **trong L1 misses của nhóm public**.
- 30% còn lại là private/directory projection cần đọc nguồn (giả định chưa cache phần riêng).
- Một source load tương ứng một database query trong mô hình đơn giản.

Số public lookups:

\[
Q_{\text{public}}=15.000\times0{,}7=10.500/s
\]

Số public L2 lookups:

\[
Q_{\text{L2}}=10.500(1-0{,}8)=2.100/s
\]

Public DB source reads:

\[
Q_{\text{DB,public}}=2.100(1-0{,}9)=210/s
\]

Private/directory source reads:

\[
Q_{\text{DB,private}}=15.000\times0{,}3=4.500/s
\]

Tổng theo giả định:

\[
Q_{\text{DB,total}}=210+4.500=4.710/s
\]

**Điểm quan trọng:** caching public projection không tự làm 15.000 authorization checks/s biến mất. Nếu authz là bottleneck, phải tối ưu authorization source/policy evaluation **mà không làm mất revoke semantics**, không chỉ tăng Redis size.

### Khi Redis outage

Nếu L1 vẫn hit 80% ở nhóm public nhưng L2 bị lỗi, các request public L1 miss lên tới 2.100/s muốn fallback nguồn. Nếu DB chỉ chịu thêm 500/s, phải có source budget, queue bound và degraded/fail-fast. Đối với private data, không được bỏ check quyền để tiết kiệm thời gian.

## 43. Ma trận test bảo mật bắt buộc

| Kịch bản | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Public cache hit | Hai viewers cùng xem public u17 | DTO chỉ có public fields |
| Admin→guest | Admin warm cache rồi guest đọc cùng subject | Guest không thấy admin fields |
| Cross-tenant | u17 ở t42; caller ở t77 | Không được dùng mapping t42 nếu policy deny |
| Viewer role change | Warm directory view rồi hạ role | Request sau revoke bị chặn/giới hạn đúng SLO |
| Relationship revoke | Manager u20 mất quan hệ với u17 | Không tiếp tục trả private fields |
| Subject privacy change | u17 chuyển PUBLIC→PRIVATE | Public cached view không bị phục vụ trái policy |
| Tenant policy change | Epoch tăng | Old policy projection không hợp lệ |
| Self profile | u17 xem bản của mình | Có đúng fields self-allowed, không admin fields |
| Impersonation | Support view-as kết thúc | Không reuse support projection trong user session |
| Disable viewer | Token cũ còn thời hạn | Policy revocation theo hợp đồng hoạt động |
| Subject DELETE | Warm profile rồi xóa | Không resurrect old profile |
| Subject RESTORE | Cached negative 404 trước đó | Viewer có quyền thấy dữ liệu mới |
| Authorization dependency down | Redis còn ALLOW cũ | Không trả private data theo stale ALLOW |
| Redis timeout | L1 miss | Không convert thành 404/ALLOW; fallback có budget |
| Redis replica lag | Revocation có trên primary, replica chậm | Không chấp nhận version thấp ở strict reads |
| Loader race | Loader rev218, commit rev219, invalidate, loader hoàn tất | Không publish/serve rev218 sai policy |
| Key schema migration | Pods v3/v4 song song | Không cross-type deserialize hoặc cross-scope leak |
| HTTP shared cache | User A và B GET API profile qua CDN | Không shared-cache private response |

**Test đầu tiên cần ưu tiên:** admin warm cache → guest đọc cùng profile. Nó dễ bắt lỗi chỉ-key-theo-subject và là một đường rò dữ liệu trực tiếp.

## 44. Spring Security integration test phải đi qua proxy

Một unit test gọi `new ProfileService(...)` không mô phỏng đầy đủ:

- Authentication filter.
- Method security advice.
- Spring caching proxy.
- Redis/CacheManager.
- Serialization.
- HTTP `Cache-Control`.

Do đó cần ít nhất một suite `@SpringBootTest` hoặc `@WebMvcTest` cộng infrastructure phù hợp để kiểm:

1. User A và user B được xác thực bằng identities/scopes khác nhau.
2. Gọi HTTP endpoint qua Spring MVC/Security pipeline.
3. Warm cache bằng user có quyền rộng hơn.
4. Gọi lại cùng subject bằng user có quyền hẹp hơn hoặc không được phép.
5. Assert response fields và status, không chỉ repository query count.
6. Kiểm tra HTTP no-store/private policy trên 200/403/404/5xx phù hợp.
7. Nếu có Redis, kiểm tra serialized value chỉ chứa expected public fields.
8. Kiểm tra after-commit invalidation qua đường update thật.

### Pseudocode test objective

```java
@Test
void adminCacheHitMustNotLeakPrivateFieldsToGuest() {
    // Arrange: tenant t42, subject u17, admin A, guest B.
    // Admin A reads u17; response contains only A-allowed fields.
    // Guest B reads same subject ID.
    // Assert: B sees public DTO only, or 403/404 per policy.
    // Assert: no phone, privateNotes, salaryBand in B response.
    // Assert: warm cache cannot bypass authorization.
}
```

**Tại sao cần response assertions?** Một cache có thể vẫn “hit đúng” theo metrics nhưng trả dữ liệu private. Đo hit rate hoặc đếm source loads không phát hiện lỗi privacy nếu không kiểm content.

### Đừng test role bằng header do người dùng tự đặt

Trừ khi hệ thống có trusted gateway đã chứng thực header và service verify nguồn, test nên dùng mock authentication được framework cung cấp, JWT test token hợp lệ hoặc security test context phù hợp. Không gửi `X-Role: ADMIN` để giả lập principal khi production không có cơ chế tin cậy tương ứng.

## 45. Test race xác định bằng latches, không dựa vào sleep

Một bài test race nên điều khiển chính xác thứ tự:

```text
Thread A: authorized at policyRev53
Thread A: starts source load; pauses before publish
Thread B: DB COMMIT revoke policyRev54
Thread B: invalidate/advance policyGeneration
Thread A: resumes and attempts cache put
Thread C: new GET by revoked viewer
Expected:
  A's stale private projection not published as current;
  C cannot see private fields.
```

Có thể dùng `CountDownLatch` và `CompletableFuture`:

```java
CountDownLatch loadedOldSnapshot = new CountDownLatch(1);
CountDownLatch releaseOldLoader = new CountDownLatch(1);

// Loader A:
//   oldSnapshot = repository.readAtRevision(218);
//   loadedOldSnapshot.countDown();
//   releaseOldLoader.await();
//   cache.publishIfCurrent(oldSnapshot, policyRev53);

// Test:
//   start loader A;
//   assertTrue(loadedOldSnapshot.await(testTimeout));
//   commitPolicyRevocation(54);
//   releaseOldLoader.countDown();
//   await completion;
//   assertRevokedViewerCannotReadPrivateFields();
```

Đây là **pseudocode test sketch**, chưa có harness cụ thể. Dùng timeout để tránh test treo; không tùy tiện sleep 100ms rồi kỳ vọng event delivery theo kịch bản đã định.

### Test với nhiều JVM/Redis

- L1 pod A đã giữ public/directory projection.
- Pod B commit privacy change.
- Pod A không nhận event trong một đoạn thời gian giả lập.
- Policy generation guard hoặc authoritative check vẫn chặn data leak.
- Restart pod A; key cũ trong Redis không được làm quyền quay ngược.
- Redis replica lag; strict authorization không lấy stale grant.
- DELETE/RECREATE cùng userId với incarnation mới, old loader không revive old projection.

**Nếu một test fail do race hiếm, đây là cảnh báo thiết kế chứ không phải chỉ là flaky test cần bỏ qua.**

## 46. Case study A: directory doanh nghiệp nhiều tenant

Bối cảnh:

- Một SaaS phục vụ 250 tenants.
- Mỗi tenant có hàng nghìn nhân viên.
- Public fields: displayName, avatar.
- Directory fields: team, workEmail.
- Sensitive fields: personalPhone, employeeId, privateNotes.
- Quyền directory phụ thuộc tenant membership và team relationship.
- Một nhân viên có thể chuyển team hoặc bị khóa tài khoản tức thời.
- Hệ thống có 20 Spring Boot pods, Redis L2 và Caffeine L1.
- Mỗi ngày có nhiều profile updates và permission changes.

### Thiết kế đề xuất để đánh giá

1. **Authenticated context:** tenant và viewer identity được xác minh.
2. **Current authorization:** kiểm action, relation và field visibility trước response.
3. **Public projection:** cache immutable DTO theo tenant+subject+schema version.
4. **Directory projection:** nếu cache, dùng scope/policy generation và thời gian sống hạn chế; đo cardinality.
5. **Sensitive fields:** load từ nguồn theo grant hiện hành; nhiều trường hợp không cache.
6. **After-commit changes:** DB update + durable outbox; consumer invalidates L1/L2 hoặc chuyển generation.
7. **Revocation:** request path có check đủ mạnh để không tin stale ALLOW ngay cả khi event chậm.
8. **HTTP:** `no-store` cho user/private API; public directory landing pages chỉ dùng HTTP shared cache nếu nội dung thật sự public.
9. **Failure:** Redis timeout không bỏ qua authz; global source load budget.
10. **Observability:** stale policy generation, revocation visibility, DB QPS, p99 và audit.

### Vì sao không chỉ dùng key `tenant:subject:role`?

Một role như `MANAGER` có thể được cấp ở tenant t42 nhưng chỉ cho phép xem reportees của chính mình. Hai managers khác nhau có role giống nhau nhưng quan hệ với subject khác nhau, nên `role=MANAGER` không đủ quyết định projection.

**Permission scope phải phản ánh quan hệ/resource và authorization hiện hành**, không chỉ tên role.


## 47. Case study B: trang hồ sơ mạng xã hội công khai và riêng tư

Một ứng dụng mạng xã hội cho phép người dùng:

- Đặt profile ở chế độ PUBLIC, FRIENDS_ONLY hoặc PRIVATE.
- Ẩn danh sách bạn bè và số điện thoại tùy consent.
- Chặn một viewer cụ thể.
- Đổi avatar, display name và mô tả ngắn.
- Hiển thị một phần public profile qua CDN cho người chưa đăng nhập.
- Cho phép đọc private details khi viewer là chủ hồ sơ hoặc người đã được cấp quyền.

### Những key có thể có

```text
public-profile:v3:subject=u17:profileRev218
friend-view:v3:viewer=u20:subject=u17:aclGen54
self-view:v3:viewer=u17:subject=u17:policyGen104
```

Đây chỉ là **logical keys**; production cần tenant/scope namespace khi có multi-tenancy, và không nên cache self-view nếu dữ liệu nhạy cảm.

### Thay đổi PUBLIC → PRIVATE

Giả sử:

```text
t0  CDN giữ /public/users/u17 với s-maxage=300.
t1  User u17 đổi PUBLIC -> PRIVATE, DB COMMIT.
t2  Origin Redis/Caffeine còn public DTO cũ.
t3  CDN purge được gửi.
t4  CDN fetch origin và có thể nhận public DTO cũ nếu origin chưa ready.
```

Thiết kế đúng:

1. Source privacy change tăng `visibilityGeneration`.
2. Sau commit, read path kiểm current publicness trước khi phục vụ public DTO.
3. Invalidate/version-switch các public L1/L2 snapshots bị ảnh hưởng.
4. Purge CDN public URL/tag nếu trước đó được cache.
5. Khi CDN refill, origin không được trả public DTO nếu current privacy PRIVATE.
6. Response private/no-store khi endpoint giờ yêu cầu auth.
7. Test cached 200 trước đó, 403/404 theo policy sau đó, cả với edge/browser đang giữ bản cũ.

**Thách thức:** một HTTP response public đã được cache ở browser hoặc CDN trước khi user chuyển PRIVATE không thể được “thu hồi khỏi mọi thiết bị” chỉ bằng Redis DEL hoặc CDN purge. Cần hợp đồng công khai rõ, TTL/retention hợp lý và chính sách privacy update, có thể tránh public-cache dữ liệu có thể cần thu hồi tức thời.

### Chặn viewer

Nếu u17 block u20, cache friend-view của u20 phải không còn được sử dụng theo revocation contract. Không thể chỉ tăng `profileRevision` nếu ACL/relationship thay đổi riêng.

## 48. Bài thực hành tổng hợp: thiết kế key, TTL và invalidation

Một hệ thống có:

- 12 Spring Boot pods.
- 50.000 user profiles trong một tenant.
- Mỗi profile có `displayName`, `avatar`, `workEmail`, `personalPhone`, `managerId`, `visibility`.
- Public DTO chứa tên và avatar, kích thước 0,8 KiB/entry theo giả định.
- Directory DTO chứa thêm workEmail/managerId, 1,6 KiB/entry.
- Một manager được xem directory của **trực tiếp reportees**, không phải toàn bộ tenant.
- Có 5.000 managers, mỗi người có trung bình 20 reportees.
- 10.000 profile read requests/s; 80% requests chỉ cần public DTO.
- Với public DTO, Caffeine L1 hit 75%, Redis L2 hit 90% trên L1 misses.
- Khi một người thay team, quan hệ manager–reportee thay đổi.
- Khi bị revoke quyền, request mới sau commit phải không dùng old ALLOW decision.
- Redis outage xảy ra cùng lúc với cập nhật nhiều ACLs.
- DB chỉ chịu thêm 300 public profile reads/s trong outage.

### Câu hỏi

1. Key `profile:{subjectId}` dùng cho cả public/directory có an toàn không? Vì sao?
2. Có nên dùng key `directory:{tenant}:{subject}:role=MANAGER` không, khi hai managers không quản lý cùng reportees?
3. Khi manager u20 mất quyền xem u17, cần invalidate hoặc kiểm tra những phần nào?
4. Dùng `@Cacheable` trực tiếp trên method chứa `requireAuthorization()` có nguy cơ gì?
5. Tính payload RAM cho 50.000 public DTOs trong Redis theo giả định 0,8 KiB/entry.
6. Nếu cache riêng 5.000×20 directory projections, serialized payload ước lượng bao nhiêu MiB?
7. Public requests/s và số requests/s đến Redis L2 ở điều kiện bình thường?
8. Public DB source reads/s lý tưởng là bao nhiêu?
9. Redis outage khiến bao nhiêu public L1 misses/s muốn xuống DB? Có vượt extra budget 300/s không?
10. Nếu quyền revoke ở t=1 nhưng cached ALLOW TTL=300 giây từ t=0, cửa sổ stale ALLOW có thể dài bao lâu?
11. Nếu event revoke đã invalidated Redis nhưng pod B chưa nhận invalidation L1, request tiếp theo có an toàn không?
12. Nếu old loader đọc ACL rev53 rồi publish sau DB commit rev54, cần cơ chế nào để chặn?
13. Public profile chuyển PRIVATE nhưng CDN còn response 200 cached, phải xử lý gì?
14. Khi authz service unavailable, có được trả directory DTO từ Redis đã warm không?
15. Nêu năm test quan trọng nhất trước khi triển khai.

### Đáp án và phân tích

**1. Không an toàn.** Cùng key có thể chứa private projection do một viewer rộng quyền đã populate, sau đó trả cho viewer khác. Tách public và directory regions/projections, authorize mỗi request.

**2. Không đủ.** Cùng role MANAGER nhưng quyền phụ thuộc quan hệ cụ thể manager→reportee, subject và tenant. Đừng đồng nhất role với một permission scope dùng chung.

**3.** Cần current authorization check, cập nhật relationship/ACL generation, invalidation các cached directory views/ALLOW decisions có liên quan, cùng outbox/reconciliation nếu policy yêu cầu. Không chỉ xóa public profile.

**4.** Cache hit có thể bypass method body, làm `requireAuthorization()` không chạy. Đặt guard trước cached method và test Spring proxy behavior.

**5. Public payload:**

\[
50.000 \times 0{,}8\ \mathrm{KiB}
=40.000\ \mathrm{KiB}
\approx39{,}06\ \mathrm{MiB}
\]

Không gồm Redis key/allocator metadata và replication.

**6. Directory projections:**

\[
5.000\times20=100.000\ \text{entries}
\]

\[
100.000\times1{,}6\ \mathrm{KiB}
=160.000\ \mathrm{KiB}
\approx156{,}25\ \mathrm{MiB}
\]

Chỉ là serialized payload; actual memory lớn hơn. Nhưng cardinality này ít hơn cache mọi viewer×mọi profile, tùy access pattern.

**7. Public requests và L2:**

\[
Q_{\text{public}}=10.000\times0{,}8=8.000/s
\]

\[
Q_{\text{L2}}=8.000(1-0{,}75)=2.000/s
\]

**8. Public source loads lý tưởng:**

\[
Q_{\text{DB,public}}=2.000(1-0{,}90)=200/s
\]

Bỏ qua refresh, duplicate loads và source revision checks.

**9. Redis outage:** 2.000 public L1 misses/s muốn fallback, trong khi extra budget chỉ 300/s; phải bounded fallback, circuit breaker và load shedding. Không được trả private data nếu authz unavailable.

**10.** Gần 299 giây trong mô hình không invalidation hoặc authoritative revision check. Không phù hợp strict revoke.

**11.** Chỉ an toàn nếu read path không phụ thuộc stale L1 để xác nhận quyền và current authorization/revision guard chặn; nếu cached projection trực tiếp được trả mà không guard thì có leak.

**12.** Dùng source revision/policy generation fencing và conditional publish, giữ revision floor đủ bền kể cả khi key bị xóa/evict.

**13.** Phải chặn origin trả public DTO ngay sau commit, invalidate L1/L2 và CDN public representations trong khả năng kiểm soát, cân nhắc browser-cache policy và cách user đã tải bản cũ trước đó.

**14.** Không nếu không thể xác nhận quyền hiện hành theo contract; fail closed/trả lỗi hạ tầng theo policy. Không biến outage thành ALLOW.

**15.** Admin→guest warm-cache leak test, cross-tenant test, revoke + L1 lag, old-loader race, Redis/authz outage. Bổ sung privacy change + CDN và negative 403/404 scope test khi có.

## 49. Runbook: có dấu hiệu dữ liệu hồ sơ bị lộ qua cache

Khi phát hiện user B thấy private data của user A, **ưu tiên chặn khả năng tiếp tục lộ** trước khi tối ưu hit rate.

### Giai đoạn 1 — Containment

1. Xác định route và cache region liên quan.
2. Bật bypass hoặc trả lỗi an toàn cho đường đọc bị ảnh hưởng nếu cần.
3. Ngừng shared caching cho response cá nhân hóa; đặt `no-store`/private policy đúng.
4. Xác định key collision do tenant/viewer/projection, authz bypass hay stale positive ALLOW.
5. Không log thêm raw PII để debug trong khi cố khắc phục.
6. Nếu có CDN/proxy caches, targeted purge các representations bị ảnh hưởng theo khả năng và chính sách incident.
7. Không purge-all các unrelated regions nếu không có lý do và source load budget.

### Giai đoạn 2 — Root cause

1. Reproduce bằng hai principals và cùng subject.
2. Xem `@Cacheable` advice có bỏ qua authorization method body không.
3. Kiểm tra CacheManager thực tế và serializer, cache key construction.
4. Đối chiếu source profile revision với policy/relation generation.
5. Kiểm tra DB commit/outbox/invalidation delivery và các L1 chưa nhận event.
6. Kiểm tra old-loader-after-revoke/DELETE/CREATE races.
7. Kiểm tra Redis replica read lag hoặc shared CDN key/Vary config.
8. Xác định phạm vi người dùng, dữ liệu, thời gian và các bản cache liên quan qua audit logs có quyền hạn.

### Giai đoạn 3 — Remediation

1. Chuyển authorization guard ra ngoài cache-hit path.
2. Chia immutable DTOs theo projection, bỏ fields không cần.
3. Sửa tenant/viewer/subject/policy scope trong cache key.
4. Implement version/generation fencing và after-commit invalidation đủ tin cậy.
5. Có controlled cache key schema migration và thời hạn old keys hết hiệu lực.
6. Kiểm tra source load budget khi số lượng cache misses tăng đột ngột.
7. Regression tests cho admin→guest, cross-tenant, revoke, false 404 và outage.
8. Thực hiện xử lý sự cố bảo mật, thông báo/điều tra theo chính sách tổ chức và nghĩa vụ áp dụng.

### Giai đoạn 4 — Xác minh

- User bị thu hồi quyền không còn đọc private fields trên cache hit hay miss.
- Hồ sơ cùng subject không bị lẫn projection giữa principals.
- Sau logout/disable, không tin quyền từ session/token cũ trái contract.
- Redis/Caffeine/CDN metrics cùng phản ánh trạng thái đã khắc phục.
- DB QPS và p99 ổn định sau targeted invalidation.
- Các cache mới chỉ chứa đúng fields và thời gian lưu cho phép.

**Không kết luận “đã xóa key Redis là xử lý xong”** khi còn browser/CDN caches, L1 trong nhiều JVM, backups, logs và code path có thể tái cache sai.

## 50. Anti-pattern cần loại bỏ

| Anti-pattern | Hậu quả | Giải pháp |
| --- | --- | --- |
| Cache `getProfile(subjectId)` tùy principal mà key chỉ theo subject | Cross-viewer disclosure | Tách policy guard và projection cache |
| Kiểm permission chỉ trong method `@Cacheable` | Cache hit bỏ qua method | Guard ngoài cached method |
| `role=ADMIN` nghĩa là quyền xem mọi tenant | IDOR/cross-tenant leak | Resource + tenant + field authorization |
| Thêm `viewerId` vào key rồi coi như đủ | Revocation không được cập nhật | Current authz + policy generation |
| Cache positive ALLOW 15 phút cho private data | Stale authorization | Không cache hoặc có protocol revoke mạnh |
| Dựa vào JWT role cũ mà bỏ qua revoke | Token chưa hết hạn vẫn có quyền cũ | Session/policy validation theo contract |
| Cache full JPA entity rồi blacklist fields | Field mới dễ lộ | Immutable allowlisted projection |
| Caffeine `expireAfterWrite=30s` nghĩa là revoke ngay | TTL còn cửa sổ | Authorization guard/invalidation |
| Chỉ Redis DEL mà bỏ qua JVM L1 | Stale projection còn trong pod | Multi-tier invalidation/versioning |
| Cache private profile vào CDN để tăng HIT | Shared cache leak | no-store/private, CDN bypass |
| Dùng `Vary: Cookie` thay cho privacy policy | Không đủ bảo mật | Không shared-cache personalized response |
| Coi Redis Cluster là strong consistency | Replication và DB còn race | Source revision/read guards |
| Đọc Redis replica để kiểm ALLOW mới nhất | Replica lag | Authoritative routing/version floor |
| Authz outage → dùng stale ALLOW | Tiếp tục truy cập sau revoke | Fail closed |
| Redis timeout → 404 global negative cache | Che lỗi và ảnh hưởng nhiều viewers | MISS/ERROR/DENY tách biệt |
| Key chứa email/token/PII | Lộ qua logs/monitoring | Opaque IDs, redaction |
| Ghi đè cache rev218 sau khi rev219 đã commit | Data rollback/permissions sai | Conditional publication/fencing |
| Cache publicness trong DTO TTL dài | Privacy change chưa tác động | Current policy guard |
| DELETE key xóa luôn revision floor | Loader cũ hồi sinh | Tombstone/incarnation |
| Một cache region cho public/admin DTOs | Type/visibility confusion | Region/schema isolation |
| Mọi test dùng NoOp CacheManager | Không thấy key/permission bypass | Integration tests cache thật |
| Chỉ đo hit rate, không đo denied-after-revoke | Lỗi privacy không phát hiện | Security freshness metrics |
| Invalidate toàn tenant khi một user đổi avatar | Avalanche và DB overload | Dependency-specific events |
| Purge-all để “bảo đảm an toàn” mà không có load budget | DB outage, vẫn có bản sao client | Targeted mitigation + policy fix |

## 51. Checklist nghiệm thu cache hồ sơ có phân quyền

### Dữ liệu và mô hình quyền

- [ ] Phân biệt viewer, subject và tenant ngay trong API contract.
- [ ] Đã xác định action, relationship, consent và field-level permissions.
- [ ] Đã phân loại public/directory/self/private/sensitive fields.
- [ ] Output DTOs là allowlisted immutable projections.
- [ ] Không lưu entity đầy đủ trong shared cache nếu không có nhu cầu và kiểm soát tương ứng.
- [ ] Một role không được xem là quyền cho mọi subjects/tenants.
- [ ] Source of truth của profile và ACL/policy có trách nhiệm rõ ràng.

### Authorization và cache key

- [ ] Authorization được thực thi trên cả cache HIT và MISS.
- [ ] Không phụ thuộc vào việc method body của `@Cacheable` chạy.
- [ ] Tenant/subject/projection/variant được đưa vào cache key đúng cách.
- [ ] Viewer-specific projection được tách hoặc không cache nếu reuse thấp.
- [ ] Policy/ACL/relation generation được kiểm tra khi permission scope thay đổi.
- [ ] Quyền không được lấy từ request header chưa được xác thực.
- [ ] Positive ALLOW không bị cache qua revocation window trái contract.
- [ ] Có định nghĩa rõ request in-flight khi revoke xảy ra.
- [ ] Không đưa password/token/email/phone/raw sensitive claims vào key.
- [ ] Negative 403/404 không bị dùng chung giữa viewer scopes sai.

### TTL, invalidation và versioning

- [ ] Có data revision và access/policy revision tách biệt.
- [ ] Profile UPDATE và ACL/relation UPDATE đều có event/guard thích hợp.
- [ ] Revoke, hide, DELETE, RESTORE và tenant change được test.
- [ ] After-commit invalidation hoặc outbox được dùng nếu độ tin cậy yêu cầu.
- [ ] Old-loader race bị chặn bằng generation/fencing.
- [ ] Redis key eviction không xóa luôn quyền lực của revision floor cần thiết.
- [ ] Caffeine L1 ở nhiều JVM không làm policy revoke bị bỏ lỡ.
- [ ] L1 không cấp lại TTL cho bản cũ từ L2 vượt freshness policy.
- [ ] Cache miss, stale, negative và infrastructure error được phân loại riêng.
- [ ] Không dùng TTL đơn lẻ làm chứng cứ strong revocation.

### Bảo mật và vận hành

- [ ] Redis có TLS/ACL/network isolation và secret rotation phù hợp.
- [ ] Serialization schema/version được kiểm tra trong rolling deployment.
- [ ] Private HTTP response có no-store/private policy đã được security review.
- [ ] CDN không shared-cache personalized profile responses.
- [ ] Cache entries/backups/logs có data retention policy.
- [ ] Permission service outage không mở quyền mặc định.
- [ ] DB fallback có global source-load QPS/concurrency budget.
- [ ] Không dùng cache stampede protection thay thế source revision guards.
- [ ] Metrics không chứa raw PII/token/high-cardinality user IDs.
- [ ] Có revocation visibility và cross-tenant security alerts.
- [ ] Có runbook privacy incident, targeted invalidation và rollback.

### Testing

- [ ] Test admin warm-cache → guest cùng subject.
- [ ] Test user A/tenant A → user B/tenant B.
- [ ] Test profile PUBLIC→PRIVATE khi Caffeine/Redis/CDN đang warm.
- [ ] Test role/group/membership/relationship revoke.
- [ ] Test authz service unavailable với Redis vẫn giữ old ALLOW.
- [ ] Test Redis timeout, replica lag và fail-closed behavior.
- [ ] Test loader hoàn tất sau invalidate hoặc DELETE.
- [ ] Test CREATE/RESTORE với cached 404.
- [ ] Test Spring proxy/self-invocation và CacheManager thật.
- [ ] Test serializer/schema migration giữa phiên bản ứng dụng.
- [ ] Test p95/p99, hit rate có điều kiện và source QPS khi invalidation burst.
- [ ] Test rằng DTO mới thêm field không tự xuất hiện trong public response.

## 52. Kết luận

**Cache hồ sơ người dùng có phân quyền là bài toán kết hợp hiệu năng, data modeling và security — không thể giải chỉ bằng chọn Redis, Caffeine hoặc TTL.** Cache key phải phản ánh danh tính và phạm vi dữ liệu, nhưng **key đúng không thay thế việc kiểm tra quyền hiện hành**. Cache hit phải không bao giờ là đường vòng qua authorization, và dữ liệu trả về phải là projection với trường được cho phép, không phải một ORM entity đầy đủ được lọc bằng blacklist.

Một thiết kế DATA_CACHING đáng tin nên **tách authorization khỏi data retrieval**, cache public/minimal immutable DTOs ở những tầng phù hợp, hạn chế hoặc tránh private decision caches, quản lý **profile revision và policy/relation generation riêng**, có invalidation sau DB commit với outbox khi cần, chống old-loader races, fail closed khi không thể xác nhận quyền, và đặt `no-store`/private HTTP policy cho response nhạy cảm. Đo đồng thời **hit rate, latency, DB QPS, revocation visibility và privacy outcomes** để chứng minh cache cải thiện vận hành mà không làm sai tính đúng đắn, độ mới hoặc ranh giới quyền truy cập.
