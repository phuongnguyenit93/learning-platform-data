# Attribute freshness: độ mới của thuộc tính trong ABAC

Một nhân viên vẫn có token đăng nhập hợp lệ và role Approver, nhưng quản trị viên vừa thu hồi membership của họ khỏi tenant. Một tài liệu vừa được đổi từ draft sang confidential, nhưng cache thuộc tính ở Policy Information Point (PIP) vẫn giữ classification cũ. Một hóa đơn vừa được chuyển sang paid, trong khi PDP đang đánh giá trên bản ghi pending được đọc trước đó vài giây. Trong cả ba tình huống, policy có thể viết đúng nhưng quyết định vẫn sai vì **thuộc tính đầu vào không còn phản ánh trạng thái hiện hành**.

Trong Attribute-Based Access Control (ABAC), quyết định phụ thuộc vào các thuộc tính của **subject, resource, action và environment/context**. Vì các thuộc tính thường đến từ nhiều nguồn dữ liệu và được cache hoặc truyền qua nhiều dịch vụ, chúng có thể thay đổi trước khi quyết định được sử dụng. **Attribute freshness (độ mới của thuộc tính)** mô tả mức độ dữ liệu thuộc tính phản ánh trạng thái có hiệu lực tại thời điểm policy cần đánh giá.

Bài thuộc chương **ABAC nền tảng** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Trọng tâm là cách PIP cung cấp thuộc tính đáng tin, PDP đánh giá độ mới, PEP thực thi quyết định; cách đặt giới hạn tuổi dữ liệu, version, cache invalidation, thu hồi quyền và xử lý thay đổi đồng thời. Mục tiêu là bảo đảm quyết định authorization phù hợp với dữ liệu **đúng nguồn, đúng phạm vi và đủ mới**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao thuộc tính ABAC có thể đúng về định dạng nhưng đã lỗi thời tại thời điểm quyết định.
2. Phân biệt **freshness**, correctness, validity, consistency và availability của thuộc tính.
3. Nhận diện nguồn dữ liệu, thời điểm hiệu lực, thời điểm quan sát, version và provenance của một attribute.
4. Đặt yêu cầu freshness khác nhau cho role, tenant membership, owner, resource status, classification và context thời gian.
5. Thiết kế TTL, cache key, invalidation, event-driven update và cơ chế bounded staleness.
6. Xác định khi nào cần đọc dữ liệu nhất quán mạnh hoặc kiểm tra lại tại thời điểm ghi.
7. Xử lý thuộc tính thiếu, quá cũ, không xác minh được hoặc mâu thuẫn theo hướng fail closed.
8. Kiểm thử các tình huống revoke, TOCTOU, cache stale, clock skew, event trễ và PDP/PIP unavailable.
9. Ghi audit đủ để giải thích quyết định được đưa ra dựa trên giá trị và phiên bản thuộc tính nào.

## 2. Attribute freshness là gì?

**Attribute freshness** là mức độ một giá trị thuộc tính phản ánh trạng thái có hiệu lực của thực thể tại thời điểm nó được dùng để quyết định quyền. Thuộc tính có thể được đọc từ database, identity provider, directory, service nghiệp vụ, cache, event stream hoặc token. Mỗi nguồn có độ trễ cập nhật và ngữ nghĩa thời gian khác nhau.

Ví dụ:

- U-17 vừa bị thu hồi role Approver nhưng PIP vẫn trả role từ cache cách đây 10 phút.
- Invoice I-500 vừa được thanh toán nhưng resource.status trong cache vẫn là pending.
- Document D-101 vừa chuyển sang classification confidential nhưng search index vẫn trả internal.
- U-29 vừa rời tenant T-BETA nhưng token cũ còn claim membership.
- Một request chạy qua nhiều service, mỗi service dùng snapshot thuộc tính ở một thời điểm khác nhau.

Trong những trường hợp này, policy engine có thể tính toán chính xác trên dữ liệu nhận được, nhưng kết quả vẫn không phù hợp với trạng thái hiện tại. **Freshness là một phần của chất lượng đầu vào cho authorization**, không phải một thuộc tính trang trí của cache.

### 2.1. Freshness không đồng nghĩa với correctness

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Correctness** | Giá trị có đúng với nguồn sự thật không? | ownerId có đúng người sở hữu tài liệu? |
| **Freshness** | Giá trị có phản ánh trạng thái đủ mới không? | ownerId vừa chuyển giao có được cập nhật chưa? |
| **Validity** | Giá trị có hợp lệ về kiểu, miền và thời hạn không? | classification thuộc một enum được hỗ trợ? |
| **Consistency** | Các nguồn/replica có quan sát cùng trạng thái theo hợp đồng không? | PDP-A và PDP-B có cùng membership version? |
| **Availability** | Có lấy được giá trị khi cần không? | PIP có trả lời trong deadline? |
| **Provenance** | Biết giá trị đến từ đâu và được xác minh thế nào? | membership từ IAM chính thức, không từ request body |

Một giá trị có thể đúng nhưng cũ; mới nhưng đến từ nguồn không đáng tin; có chữ ký hợp lệ nhưng đã bị thu hồi; hoặc được đọc nhanh nhưng chưa đồng bộ với nguồn khác.

### 2.2. Freshness luôn gắn với thời điểm và mục đích

Giá trị **department=Finance** có thể thay đổi ít khi; độ mới vài phút có thể chấp nhận trong một số ứng dụng. Ngược lại, **tenant membership**, **account disabled**, **admin permission**, **resource status** hoặc **classification** có thể cần hiệu lực gần như ngay lập tức.

Không có một TTL chung an toàn cho mọi thuộc tính. Yêu cầu freshness phải xuất phát từ **hậu quả nếu policy dùng giá trị cũ**.

## 3. Freshness trong mô hình ABAC

Một quyết định ABAC thường đánh giá các nhóm thuộc tính:

| Nhóm | Ví dụ thuộc tính | Nguồn thường gặp | Rủi ro nếu cũ |
|---|---|---|---|
| **Subject** | userId, enabled, department, clearance, role, tenant memberships | IAM, HR, directory, session | User đã bị khóa hoặc rời tenant vẫn được phép |
| **Resource** | tenantId, ownerId, status, classification, projectId | Database nghiệp vụ, metadata service | Tài liệu chuyển owner hoặc đã khóa vẫn được truy cập |
| **Action** | action name, sensitivity, destructive flag | API/action registry, policy metadata | Handler mới không được policy kiểm soát đúng |
| **Environment/context** | current time, network zone, device assurance, risk score | PEP, device service, risk engine | Context bảo mật không còn đúng |
| **Relationship** | membership, sharing, delegation, assignment | Relationship/ACL store | Quan hệ đã thu hồi vẫn được dùng |
| **Policy metadata** | policy version, minimum version, effective time | PAP/policy store | PDP dùng policy cũ hoặc chưa có hiệu lực |

Ví dụ policy:

~~~text
PERMIT document:read WHEN
  subject.enabled == true
  AND subject.tenantMembership[resource.tenantId] == active
  AND subject.clearance >= resource.classification
  AND resource.deleted == false
  AND environment.deviceAssurance >= requiredAssurance
ELSE DENY
~~~

Nếu subject.enabled, membership, clearance hoặc classification không đủ mới, PDP không thể chắc chắn policy vẫn cho phép. Một policy đúng về logic nhưng đọc attribute stale vẫn có thể trả Permit sai.

### 3.1. Thuộc tính nào cần freshness cao?

| Attribute | Mức rủi ro thường gặp | Cách tiếp cận |
|---|---|---|
| Account disabled/suspended | Cao | Nguồn authoritative, revoke signal nhanh, hạn chế cache Permit |
| Tenant membership | Cao | Version hoặc kiểm tra gần thời điểm truy cập |
| Role admin/permission nhạy cảm | Cao | TTL ngắn hoặc lookup trực tiếp; thu hồi có ưu tiên |
| Resource owner/ACL | Cao với dữ liệu riêng tư | Đọc hiện hành hoặc invalidation theo resource |
| Resource status | Cao với write/approve/delete | Kiểm tra tại điểm ghi, transaction/conditional update |
| Classification | Cao với dữ liệu mật | Versioned metadata, fail closed khi thiếu/cũ |
| Department/job title | Tùy policy | Có thể cache lâu hơn nếu rủi ro cho phép |
| Theme/language preference | Thường không ảnh hưởng quyền | Không cần freshness bảo mật cao |

Đây là gợi ý phân loại, không phải bảng TTL mặc định. Mỗi hệ thống phải định nghĩa mục tiêu thu hồi quyền, nguồn dữ liệu và hậu quả nghiệp vụ.

## 4. Ba mốc thời gian của một attribute

Để đánh giá freshness chính xác, cần phân biệt ít nhất ba thời điểm:

1. **Effective time (thời điểm có hiệu lực):** thời điểm thay đổi bắt đầu có ý nghĩa nghiệp vụ hoặc bảo mật.
2. **Observed/updated time (thời điểm nguồn ghi nhận):** khi nguồn dữ liệu ghi nhận giá trị mới.
3. **Fetched time (thời điểm PIP lấy được):** khi PIP hoặc cache đọc giá trị.

Có thể thêm **event time** và **ingestion time** khi dữ liệu đến qua message broker hoặc pipeline.

Ví dụ: nhân viên rời tenant có hiệu lực lúc 10:00:00; IAM ghi thay đổi lúc 10:00:02; event đến PIP lúc 10:00:04; PIP refresh cache lúc 10:00:05. Trong khoảng từ 10:00:00 đến khi cache được cập nhật, một request có thể thấy membership cũ.

~~~mermaid
sequenceDiagram
    participant IAM as IAM/source of truth
    participant E as Event bus
    participant PIP as PIP/cache
    participant PDP as PDP
    participant PEP as PEP/API

    Note over IAM: 10:00:00 membership có hiệu lực revoked
    IAM->>IAM: Ghi version 42 lúc 10:00:02
    IAM->>E: Phát MembershipRevoked
    E->>PIP: Event đến lúc 10:00:04
    PIP->>PIP: Invalidate cache / nạp version 42
    PEP->>PDP: Check request
    PDP->>PIP: Lấy membership hiện hành
    PIP-->>PDP: revoked, version 42
    PDP-->>PEP: Deny
~~~

**FetchedAt mới không tự chứng minh giá trị mới.** PIP có thể vừa đọc một replica đang lag và nhận lại version cũ. Do đó, freshness nên dựa trên **version/sequence hoặc watermark của nguồn**, không chỉ timestamp lúc cache được đọc.

### 4.1. Source timestamp và local timestamp

Timestamp của các service có thể bị lệch đồng hồ. Nếu so sánh updatedAt từ hai hệ thống mà không xét clock skew, có thể kết luận nhầm giá trị nào mới hơn.

Ưu tiên version tăng đơn điệu, transaction sequence, event offset hoặc watermark do nguồn authoritative phát hành. Timestamp vẫn hữu ích để đặt tuổi tối đa, nhưng cần biết nó được tạo ở đâu, có độ tin cậy nào và sai lệch tối đa ra sao.

## 5. Định nghĩa freshness contract cho từng thuộc tính

**Freshness contract** mô tả yêu cầu mà PIP/PDP phải đáp ứng trước khi sử dụng một attribute. Một contract tốt nêu:

- Tên thuộc tính và entity scope.
- Nguồn sự thật có thẩm quyền (authoritative source).
- Chủ sở hữu dữ liệu và quy trình cập nhật.
- Thời điểm có hiệu lực và version.
- Độ trễ tối đa chấp nhận được.
- Cách phát hiện stale hoặc mâu thuẫn.
- Hành vi khi không lấy được dữ liệu.
- Cơ chế invalidate/refresh/revoke.
- Các action được phép dùng cache và action phải đọc hiện hành.

Ví dụ:

| Attribute | Authoritative source | Freshness requirement minh họa | Hành vi khi stale |
|---|---|---|---|
| subject.enabled | IAM | Revoke phải được truyền trong vài giây theo SLO | Deny hoặc unavailable, không dùng Permit cũ |
| tenant membership | Membership service | Phải đạt minimum version sau khi revoke | Không cho truy cập nhạy cảm |
| invoice.status | Billing DB | Kiểm tra tại thời điểm ghi | Conditional update thất bại thì không thực thi |
| document.classification | Document metadata DB | Version mới phải có trước khi đọc nội dung mật | Không Permit nếu không xác minh |
| department | HR directory | Có thể chấp nhận cache theo SLA đã thống nhất | Dùng giá trị còn trong contract |
| current time | Trusted clock tại server | Lấy theo thời điểm đánh giá | Không dùng giờ do client tự khai |

Các con số cụ thể phải do hệ thống đặt theo threat model và SLA. Ví dụ “revoke trong vài giây” chỉ có ý nghĩa khi đo được từ thời điểm có hiệu lực đến lúc PEP/PDP ngừng chấp nhận quyền cũ.

### 5.1. Contract cần gắn với action

Cùng một attribute có thể có yêu cầu freshness khác nhau theo hành động. Department có thể được cache vài phút cho màn hình danh bạ, nhưng quyền phê duyệt thanh toán lớn có thể yêu cầu membership và approval authority mới hơn.

Hãy mô tả freshness theo **attribute × action × resource sensitivity**, không chỉ attribute riêng lẻ.

## 6. TTL: cách dùng và giới hạn

**Time To Live (TTL)** xác định khoảng thời gian một giá trị cache được phép tái sử dụng kể từ một mốc đã định. TTL đơn giản và hữu ích, nhưng không đảm bảo mọi thay đổi đều được phản ánh ngay.

Ví dụ: PIP cache tenant membership trong 60 giây. Nếu user bị revoke ngay sau lần cache refresh, cache có thể vẫn trả membership active gần 60 giây tiếp theo. Đó là **bounded staleness** nếu hệ thống thực sự bảo đảm giới hạn này; không phải consistency tức thời.

### 6.1. TTL theo rủi ro

| Dữ liệu | Ví dụ TTL minh họa | Ghi chú |
|---|---:|---|
| Permission admin nhạy cảm | 0–vài giây hoặc lookup hiện hành | Tùy khả năng revoke và yêu cầu rủi ro |
| Tenant membership | Vài giây đến ngắn | Cần event invalidation và fallback rõ |
| Resource status cho write | Không dựa vào cache để quyết định ghi cuối | Conditional update/transaction |
| Resource metadata cho list | Ngắn, có version | Query phải áp dụng scope hiện hành |
| Department ít nhạy cảm | Phút, theo SLA nguồn | Có thể chấp nhận trễ nếu policy cho phép |
| UI capability hint | Ngắn, theo tenant/version | Chỉ hỗ trợ UX; API vẫn re-authorize |

Không sao chép các con số này làm cấu hình production. Chọn TTL cần xem **maximum tolerated revocation delay**, số request, tải nguồn dữ liệu và khả năng invalidate.

### 6.2. TTL bắt đầu từ thời điểm nào?

Một cache entry có thể có:

- sourceUpdatedAt: thời điểm nguồn thay đổi;
- sourceVersion: version tại nguồn;
- fetchedAt: thời điểm PIP đọc;
- expiresAt: thời điểm cache không còn được dùng;
- effectiveAt: thời điểm giá trị bắt đầu có hiệu lực.

Không nên đặt TTL bằng cách đơn giản lấy **fetchedAt + 60s** nếu nguồn replica có thể lag không giới hạn. Cần bảo đảm nguồn đã đọc đạt freshness contract trước khi bắt đầu thời gian tái sử dụng.

### 6.3. Negative caching

Cache kết quả “không có membership” hoặc “không tìm thấy permission” cũng cần policy rõ. Negative cache quá lâu có thể giữ người dùng bị từ chối sau khi vừa được cấp quyền; ngược lại, cache một lỗi lookup như “không có dữ liệu” rồi diễn giải thành trạng thái mặc định có thể tạo quyết định sai.

Phân biệt **attribute value = absent** với **fetch failed** và **unknown**. Không biến lỗi kết nối thành “không có Deny nên Permit”.

## 7. Cache invalidation và event-driven freshness

TTL chỉ giới hạn tuổi dữ liệu theo thời gian. Với thay đổi nhạy cảm, hệ thống thường cần **invalidation chủ động**.

### 7.1. Event-driven invalidation

Khi membership bị thu hồi, nguồn IAM phát event **MembershipRevoked** kèm subjectId, tenantId và version. PIP dùng event để xóa cache hoặc đánh dấu version cũ không còn hợp lệ.

~~~mermaid
flowchart LR
    A["IAM / Membership source"] --> B["Transaction + Outbox"]
    B --> C["Event bus"]
    C --> D["PIP cache invalidator"]
    D --> E["Xóa entry / nâng minimum version"]
    E --> F["PDP đọc attribute mới"]
    F --> G["PEP thực thi quyết định mới"]
~~~

Để tránh mất event, một thiết kế phổ biến là ghi thay đổi dữ liệu và outbox event trong cùng transaction; publisher gửi event có retry. Consumer cần idempotent, xử lý duplicate và theo dõi lag.

### 7.2. Invalidation không đồng nghĩa mọi nơi đã cập nhật

Event có thể bị trễ, mất, xử lý lặp hoặc đến sai thứ tự. Nếu event version 41 đến sau version 42, consumer không được ghi đè cache mới bằng dữ liệu cũ. Dùng **monotonic version check**: chỉ chấp nhận version mới hơn version đang giữ.

Cũng cần một cơ chế reconciliation định kỳ để so sánh version/cache với authoritative source. Event-driven update giảm độ trễ nhưng không nên là bằng chứng duy nhất rằng mọi replica đều đồng bộ.

### 7.3. Versioned attributes

Một attribute có thể được biểu diễn cùng metadata:

~~~json
{
  "name": "tenantMembership",
  "subjectId": "U-17",
  "tenantId": "T-ALPHA",
  "value": "revoked",
  "source": "membership-service",
  "sourceVersion": 42,
  "effectiveAt": "2026-11-28T10:00:00Z",
  "observedAt": "2026-11-28T10:00:02Z",
  "fetchedAt": "2026-11-28T10:00:05Z"
}
~~~

Ví dụ JSON trên minh họa schema, timestamp không phải dữ liệu vận hành thật. Version 42 cho phép PDP/PIP so sánh trạng thái với version trước và phát hiện replica đang trả version 41.

## 8. Freshness của thuộc tính từ nhiều nguồn

ABAC thường kết hợp nhiều hệ thống:

- IAM cấp identity, role, enabled, tenant membership.
- HR cung cấp department, employment status, manager.
- Billing DB cung cấp invoice status, amount, creator.
- Document service cung cấp owner, classification, lifecycle status.
- Device/risk service cung cấp assurance, device posture, risk score.
- Policy store cung cấp policy version và thời điểm hiệu lực.

Một quyết định có thể nhận subject.enabled ở version 42, tenant membership ở version 40 và invoice.status ở version 91. **Một attribute mới không làm toàn bộ snapshot mới**.

### 8.1. Snapshot và consistency vector

PIP có thể tạo một **attribute snapshot** gắn requestId và metadata của từng nguồn. Ví dụ:

~~~json
{
  "snapshotId": "authz-snapshot-901",
  "subject": {
    "enabled": { "value": true, "sourceVersion": 42 },
    "tenantMembership": { "value": "active", "sourceVersion": 42 }
  },
  "resource": {
    "status": { "value": "pending", "sourceVersion": 91 },
    "createdBy": { "value": "U-29", "sourceVersion": 91 }
  },
  "context": {
    "evaluatedAt": "2026-11-28T10:05:00Z"
  }
}
~~~

Snapshot giúp audit và PDP biết các giá trị nào được dùng. Tuy nhiên, version từ hai nguồn khác nhau **không thể so sánh trực tiếp** nếu không có quan hệ version chung. Version 42 của IAM không mới hơn hay cũ hơn version 91 của Billing DB chỉ vì số lớn hơn.

Khi policy cần đồng bộ nhiều nguồn tại một mốc nghiệp vụ, cần correlation ID, transaction boundary, causal token hoặc quy trình phát hành trạng thái rõ ràng. Nếu không có cơ chế đó, đừng giả vờ rằng một snapshot là transaction nhất quán toàn hệ thống.

### 8.2. Bất đồng giữa các nguồn

Ví dụ IAM cho membership active nhưng Tenant service báo suspended. Trước tiên phải xác định **nguồn nào có thẩm quyền** cho thuộc tính cụ thể. Policy không nên tùy tiện chọn giá trị thuận lợi nhất. Nếu không thể phân giải mâu thuẫn trong contract, trả trạng thái không xác định và không Permit hành động nhạy cảm.

### 8.3. Derived attributes

Một thuộc tính dẫn xuất như **isFinanceApprover** có thể được tính từ department, role và tenant membership. Nếu cache derived attribute lâu hơn các thành phần đầu vào, nó có thể tiếp tục true sau khi role hoặc membership bị thu hồi.

Derived attribute nên mang version/dependency metadata hoặc được tính lại khi đầu vào thay đổi. Khi invalidation, cần biết dependency graph để xóa cả những giá trị dẫn xuất bị ảnh hưởng.

## 9. Độ mới của token và session claims

JWT có thể chứa role, tenant hoặc clearance. Chữ ký hợp lệ chứng minh token được issuer phát hành và chưa bị sửa; **không chứng minh mọi claim vẫn phản ánh trạng thái hiện hành**.

Ví dụ token chứa:

~~~json
{
  "sub": "U-17",
  "tenant": "T-ALPHA",
  "roles": ["InvoiceApprover"],
  "iat": 1795860000,
  "exp": 1795863600
}
~~~

Nếu U-17 bị loại khỏi T-ALPHA sau khi token phát hành, claim tenant có thể đã lỗi thời. Hệ thống phải định nghĩa cách xử lý:

- Access token có lifetime ngắn phù hợp rủi ro.
- Introspection hoặc role/membership lookup tại server cho action nhạy cảm.
- Permission version hoặc security stamp để phát hiện token cũ.
- Revocation list/event hoặc session invalidation.
- Kiểm tra lại tenant membership trước khi dùng claim làm scope.

**Token expiration không phải cơ chế revoke tức thời.** Nếu thời gian hiệu lực token là 60 phút, thay đổi membership có thể mất đến 60 phút mới phản ánh nếu không có cơ chế khác.

## 10. Freshness cho từng loại policy

### 10.1. Tenant membership

Khi user rời tenant, request mới không nên tiếp tục được cho phép dựa trên membership cache cũ ngoài giới hạn đã công bố. Cần xác định authoritative source, revoke event, maximum propagation delay và fallback khi PIP không đọc được.

### 10.2. Ownership và sharing

Khi Document D-101 chuyển owner từ U-17 sang U-29 hoặc chia sẻ bị thu hồi, PIP phải cập nhật relationship. Cached Permit của U-17 cần được invalidated hoặc giới hạn tuổi đủ ngắn theo sensitivity. Với file confidential, có thể cần đọc quan hệ hiện hành tại thời điểm tải nội dung.

### 10.3. Resource status

Đối với action write như approve/delete, không nên chỉ tin status từ cache. PDP có thể đánh giá invoice pending, nhưng invoice đã chuyển paid trước khi API ghi. Dùng transaction hoặc conditional update kiểm tra trạng thái tại database.

### 10.4. Classification và clearance

Classification tăng từ internal lên confidential phải được áp dụng theo yêu cầu hiệu lực bảo mật. Nếu PIP chưa nhận metadata mới, không dùng classification cũ để mở quyền. Clearance của subject cũng cần nguồn có thẩm quyền và cơ chế revoke phù hợp.

### 10.5. Environment attributes

Device posture, network zone hoặc risk score có thể biến đổi nhanh. Một đánh giá từ đầu session có thể không đủ cho hành động nhạy cảm vài giờ sau. Xác định attribute nào cần đánh giá lại theo request, session hoặc step-up action.

### 10.6. Time-based policy

Policy có thể dùng giờ làm việc, ngày hết hạn hoặc thời gian embargo. Phải dùng đồng hồ server đáng tin cậy, quy định timezone và boundary rõ. Không dùng timestamp do client gửi để chứng minh request nằm trong khung thời gian cho phép.

## 11. TOCTOU: thuộc tính có thể đổi sau khi PDP đánh giá

**TOCTOU (Time Of Check to Time Of Use)** xảy ra khi trạng thái được kiểm tra khác với trạng thái tại lúc thực thi.

Ví dụ:

1. 10:00:00 PIP đọc Invoice I-500 có status=pending, version 91.
2. 10:00:01 PDP Permit invoice:approve.
3. 10:00:02 Một request khác thanh toán invoice, status thành paid, version 92.
4. 10:00:03 API đầu tiên vẫn UPDATE invoice theo quyết định cũ nếu không kiểm tra lại.

~~~mermaid
sequenceDiagram
    participant A as Approve API
    participant P as PDP/PIP
    participant DB as Billing DB
    participant B as Payment API

    A->>P: Check invoice status
    P-->>A: pending, version 91
    A->>P: Permit approve
    B->>DB: Mark invoice paid
    DB-->>B: version 92
    A->>DB: Update based on version 91
    DB-->>A: Conflict / no row updated
~~~

Một thiết kế tốt dùng **optimistic concurrency** hoặc transaction để cập nhật chỉ khi version/status vẫn như lúc kiểm tra. Ví dụ:

~~~sql
UPDATE invoices
SET status = 'approved',
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'pending'
  AND version = :expected_version;
~~~

Nếu số hàng được cập nhật bằng 0, request không thành công và cần xử lý conflict. Tuy nhiên, câu SQL này chỉ khóa trạng thái invoice; nếu policy còn phụ thuộc membership/clearance vừa bị thu hồi, cần một chiến lược nhất quán quyền tương ứng (ví dụ version/lease hoặc kiểm tra lại trong transaction phù hợp).

### 11.1. Decision lease hoặc version fence

Với một số hệ thống, PDP có thể trả **decision metadata** gồm policyVersion, attribute versions và thời hạn hiệu lực. PEP chỉ thực thi nếu:

- Policy version đáp ứng mức tối thiểu yêu cầu.
- Các attribute quan trọng chưa vượt maximum age.
- Resource version chưa thay đổi.
- Decision chưa hết hạn và gắn đúng subject/action/resource/request.

Đây là một dạng **version fence**. Nó giúp PEP phát hiện quyết định cũ, nhưng chỉ hiệu quả nếu PEP có cách kiểm tra version hiện hành và nguồn phát hành version đáng tin.

Không nên gọi một Permit có thời hạn là “ủy quyền vĩnh viễn”. Khi lease hết hạn, phải kiểm tra lại.

## 12. PIP: thiết kế cache và refresh

PIP nên phân biệt các trạng thái của dữ liệu:

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| **Fresh** | Đáp ứng freshness contract | Có thể cung cấp cho PDP |
| **Stale but bounded** | Đã cũ nhưng vẫn trong giới hạn được policy cho phép | Chỉ dùng cho action/context được chấp thuận |
| **Expired** | Vượt maximum age | Refresh hoặc không cung cấp |
| **Unknown** | Chưa biết giá trị | Không suy đoán |
| **Unavailable** | Nguồn không truy cập được | Indeterminate/error theo contract |
| **Conflicting** | Nguồn có giá trị/version mâu thuẫn | Phân giải bằng source authority hoặc không Permit |

### 12.1. Stale-while-revalidate không phải mặc định an toàn

Cache có thể trả giá trị cũ ngay trong lúc làm mới nền để giảm latency. Cách này phù hợp với dữ liệu hiển thị ít nhạy cảm, nhưng nguy hiểm cho membership, permission admin, owner, classification hoặc resource status nếu policy yêu cầu giá trị hiện hành.

Nếu sử dụng stale-while-revalidate, phải chỉ rõ **attribute nào**, **action nào** và **maximum stale age** được chấp nhận. Không áp dụng chung cho mọi attribute.

### 12.2. Cache theo entity và version

Không cache một object permission tổng hợp thiếu metadata. Có thể cache:

- subject membership theo (subjectId, tenantId);
- resource metadata theo (resourceType, resourceId);
- role/permission theo (roleId, policyVersion);
- relationship theo (subjectId, resourceId, relation);
- environment risk theo session/device và thời hạn.

Mỗi entry nên có sourceVersion, observedAt/fetchedAt và expiresAt. Cache key phải bao gồm tenant hoặc scope khi giá trị phụ thuộc tenant. Nếu thiếu scope, một giá trị của T-ALPHA có thể bị dùng cho T-BETA.

### 12.3. Refresh on demand và prefetch

- **Refresh on demand:** Khi cần quyết định, PIP lấy giá trị mới nếu entry stale. Đảm bảo request nằm trong deadline.
- **Prefetch:** Nạp trước thuộc tính thường dùng để giảm latency. Cần quản lý version, invalidation và các subject/resource không còn hoạt động.
- **Push update:** Nguồn gửi event khi thay đổi. Consumer cập nhật cache theo version.
- **Periodic reconciliation:** Định kỳ so sánh cache với nguồn authoritative để phát hiện event bị mất.

Kết hợp các phương pháp thường phù hợp hơn chỉ dựa vào TTL, nhưng tăng độ phức tạp. Cần đo lag và đặt hành vi khi event bus hoặc source unavailable.

## 13. PDP: đánh giá freshness trước khi đánh giá policy

PDP có thể nhận attribute envelope thay vì chỉ nhận giá trị thô:

~~~json
{
  "attribute": "resource.classification",
  "value": "confidential",
  "source": "document-service",
  "sourceVersion": 118,
  "effectiveAt": "2026-11-28T09:58:00Z",
  "observedAt": "2026-11-28T09:58:01Z",
  "maxAgeMs": 5000
}
~~~

Ví dụ này chỉ minh họa cấu trúc. PDP cần xác minh metadata đến từ PIP đáng tin, version hợp lệ, thời gian trong giới hạn và attribute tương ứng đúng entity đang xét.

### 13.1. Pseudocode đánh giá freshness

~~~ts
type AttributeEnvelope<T> = {
  value: T;
  source: string;
  sourceVersion: number;
  effectiveAt: number;
  observedAt: number;
  fetchedAt: number;
};

type FreshnessRule = {
  maxObservedAgeMs: number;
  maxSourceLagMs: number;
  requiredSource: string;
};

type FreshnessResult =
  | { state: "fresh" }
  | { state: "stale"; reason: string };

function checkFreshness<T>(
  item: AttributeEnvelope<T>,
  rule: FreshnessRule,
  nowMs: number
): FreshnessResult {
  if (item.source !== rule.requiredSource) {
    return { state: "stale", reason: "UNTRUSTED_SOURCE" };
  }

  const observedAge = nowMs - item.observedAt;
  const sourceLag = item.fetchedAt - item.observedAt;

  if (observedAge < 0 || sourceLag < 0) {
    return { state: "stale", reason: "INVALID_CLOCK_ORDER" };
  }

  if (observedAge > rule.maxObservedAgeMs) {
    return { state: "stale", reason: "ATTRIBUTE_TOO_OLD" };
  }

  if (sourceLag > rule.maxSourceLagMs) {
    return { state: "stale", reason: "SOURCE_LAG_TOO_HIGH" };
  }

  return { state: "fresh" };
}
~~~

Đây là mã giả TypeScript để giải thích contract. Trong hệ thống thật, không tin **source**, version hay timestamp chỉ vì JSON có trường đó; envelope cần được tạo bởi PIP tin cậy hoặc xác minh chữ ký/transport identity. Đồng hồ giữa source và PIP có thể lệch; cần giới hạn clock skew hoặc ưu tiên sequence/version do nguồn phát hành.

### 13.2. Freshness check phải theo attribute và action

Một rule có thể yêu cầu:

- tenant membership không quá 2 giây cũ cho invoice:approve;
- department không quá 15 phút cũ cho dashboard:read;
- resource.status phải được kiểm tra tại DB khi update;
- classification phải đạt version tối thiểu khi mở nội dung confidential.

Các con số trên là ví dụ minh họa. Khi attribute stale, PDP có thể yêu cầu PIP refresh; nếu không lấy được giá trị đủ mới trước deadline, PDP trả Indeterminate hoặc lỗi tương đương. **Không hạ tiêu chuẩn freshness âm thầm để giữ availability**.

## 14. Fail closed khi freshness không đáp ứng

Khi thuộc tính bắt buộc quá cũ, thiếu hoặc không thể xác minh, hệ thống chưa có cơ sở để trả Permit. PEP cần chặn hành động nhạy cảm.

| Trạng thái attribute | Ví dụ | Kết quả phù hợp |
|---|---|---|
| Fresh và hợp lệ | membership active version mới | PDP tiếp tục đánh giá |
| Stale nhưng policy cho phép trong giới hạn | department cache còn trong SLA | Có thể tiếp tục |
| Stale vượt giới hạn | admin membership cache quá tuổi | Refresh; nếu không được thì không Permit |
| Unknown/missing | createdBy chưa có | Indeterminate/Deny theo policy; không giả định |
| Unavailable | IAM timeout | Không dùng Permit cũ ngoài contract |
| Conflicting | IAM active, tenant source suspended | Phân giải authority; nếu chưa rõ thì không Permit |
| Revoked version mới hơn cache | sourceVersion 42 revoked, cache version 41 active | Version fence/invalidation chặn version cũ |

### 14.1. Deny và Indeterminate có ngữ nghĩa khác nhau

- **Deny:** Policy có đủ dữ liệu và xác định chủ thể không được phép.
- **Indeterminate:** Không thể đánh giá vì thiếu hoặc không tin cậy thuộc tính, lỗi nguồn, lỗi policy hay quá hạn freshness.
- **NotApplicable:** Không có rule áp dụng; theo combining/default policy, không tự trở thành Permit.
- **Unavailable:** Không lấy được quyết định từ PDP/PIP trong thời hạn.

Tất cả trạng thái không tạo ra Permit hợp lệ đều phải ngăn thực thi, nhưng audit/HTTP response cần phân biệt. Deny có thể trả 403; lỗi phụ thuộc/freshness có thể trả 503 theo hợp đồng API. Không ghi lỗi nguồn thành “user không có quyền” nếu điều đó làm sai số liệu vận hành.

### 14.2. Không dùng stale value làm fallback tự động

Nếu PIP không kết nối được, không có nghĩa có thể lấy bất kỳ cache nào rồi dùng. Chỉ được dùng **last-known-good attribute** khi freshness contract của attribute và action cụ thể cho phép, nguồn/version đã xác minh và chưa có revoke/invalidating event mới hơn.

Với quyền admin, tenant membership, classification cao hoặc hành động ghi nhạy cảm, lựa chọn an toàn thường là không Permit khi không xác minh được độ mới cần thiết.

## 15. Freshness trong truy vấn collection và batch

Một màn hình list có thể đánh giá quyền trên hàng nghìn tài liệu. Nếu PIP lấy từng attribute riêng lẻ, độ trễ và nguy cơ snapshot không nhất quán tăng lên.

### 15.1. Batch fetch có version

PIP có thể đọc theo batch các owner, classification và tenant membership cần thiết, nhưng phải trả metadata cho từng giá trị. Không dùng một timestamp chung để tuyên bố mọi attribute đều fresh nếu chúng đến từ replica/nguồn khác nhau.

### 15.2. Lọc trước phân trang

Query phải lọc theo tenant/visibility trước khi tính total, facet hoặc trang kết quả. Nếu dữ liệu quyền thay đổi trong khi pagination, cursor nên gắn với scope/version thích hợp hoặc query phải re-evaluate. Không để total count tiết lộ các tài liệu đã bị thu hồi quyền.

### 15.3. Bulk action

Với bulk approve, mỗi invoice có thể có status/creator khác nhau. Một Permit ở cấp collection không đủ nếu policy phụ thuộc thuộc tính từng invoice. Có thể đánh giá từng item hoặc dùng batch decision có kết quả riêng và bảo đảm dữ liệu không đổi trước lúc ghi.

**Partial success** hay **all-or-nothing** phải được đặc tả. Nếu một phần item bị stale hoặc không đánh giá được, không âm thầm xử lý tất cả như được phép.

## 16. Event ordering, clock skew và distributed systems

Freshness phức tạp hơn khi có event bất đồng bộ, replica và nhiều vùng.

### 16.1. Event đến sai thứ tự

Giả sử membership version 42 là revoked, nhưng event version 41 active đến muộn. Consumer phải bỏ qua event cũ hơn current version. Dùng sequence/version tăng đơn điệu và xử lý idempotent.

### 16.2. Clock skew

Nếu source A ghi updatedAt 10:00:05 nhưng source B có đồng hồ nhanh hơn 4 giây, so timestamp trực tiếp có thể sai. Cần đồng bộ clock, chấp nhận clock-skew bound, hoặc dùng version/causal ordering thay vì chỉ timestamp.

### 16.3. Replica lag

PIP vừa refresh từ read replica nhưng replica chưa nhận transaction revoke. fetchedAt mới nhưng sourceVersion cũ. Contract có thể yêu cầu **minimum version** hoặc đọc từ primary/quorum cho action nhạy cảm.

### 16.4. Multi-region

Hai region có thể nhận event khác thời điểm. Một vùng đã revoke membership, vùng kia vẫn cache active. Nếu yêu cầu bảo mật đòi hiệu lực toàn cục nhanh, cần cơ chế revoke có ưu tiên, version fence toàn cục hoặc tạm chặn action nhạy cảm ở vùng chưa đồng bộ.

### 16.5. Event bus mất hoặc chậm

Event invalidation là tối ưu cập nhật, không nên là cơ chế duy nhất nếu mất event có thể mở quyền vô thời hạn. TTL tối đa, reconciliation và alert theo consumer lag giúp đặt giới hạn. Với revoke quan trọng, có thể cần synchronous path hoặc kill switch.

## 17. Ví dụ thực hành: kiểm tra freshness trước khi cho phép duyệt invoice

Giả sử policy yêu cầu:

- Subject đang enabled.
- Subject có invoice:approve trong tenant của invoice.
- Membership tenant phải còn hiệu lực và đủ mới.
- Invoice ở trạng thái pending.
- Người duyệt không phải creator.
- Các thuộc tính bắt buộc phải đến từ nguồn tin cậy.

~~~ts
type AttrState<T> = {
  value: T;
  sourceVersion: number;
  observedAtMs: number;
  source: string;
};

type SubjectAttrs = {
  userId: string;
  enabled: AttrState<boolean>;
  tenantMembership: AttrState<"active" | "revoked">;
  canApprove: AttrState<boolean>;
};

type InvoiceAttrs = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: AttrState<"pending" | "approved" | "paid">;
};

type Decision =
  | { effect: "Permit"; reason: string }
  | { effect: "Deny"; reason: string }
  | { effect: "Indeterminate"; reason: string };

function fresh<T>(
  attr: AttrState<T>,
  expectedSource: string,
  maxAgeMs: number,
  nowMs: number
): boolean {
  return (
    attr.source === expectedSource &&
    nowMs >= attr.observedAtMs &&
    nowMs - attr.observedAtMs <= maxAgeMs
  );
}

function decideInvoiceApproval(
  subject: SubjectAttrs,
  invoice: InvoiceAttrs,
  nowMs: number
): Decision {
  if (!fresh(subject.enabled, "iam", 3000, nowMs)) {
    return { effect: "Indeterminate", reason: "SUBJECT_ENABLED_STALE" };
  }
  if (!fresh(subject.tenantMembership, "membership", 2000, nowMs)) {
    return { effect: "Indeterminate", reason: "MEMBERSHIP_STALE" };
  }
  if (!fresh(subject.canApprove, "iam", 3000, nowMs)) {
    return { effect: "Indeterminate", reason: "PERMISSION_STALE" };
  }
  if (!fresh(invoice.status, "billing-db", 1000, nowMs)) {
    return { effect: "Indeterminate", reason: "INVOICE_STATUS_STALE" };
  }

  if (!subject.enabled.value) {
    return { effect: "Deny", reason: "SUBJECT_DISABLED" };
  }
  if (subject.tenantMembership.value !== "active") {
    return { effect: "Deny", reason: "TENANT_MEMBERSHIP_REVOKED" };
  }
  if (!subject.canApprove.value) {
    return { effect: "Deny", reason: "MISSING_APPROVE_PERMISSION" };
  }
  if (subject.userId === invoice.createdBy) {
    return { effect: "Deny", reason: "SELF_APPROVAL" };
  }
  if (invoice.status.value !== "pending") {
    return { effect: "Deny", reason: "INVOICE_NOT_PENDING" };
  }

  return { effect: "Permit", reason: "APPROVAL_ALLOWED" };
}
~~~

Đây là mã minh họa cho ý tưởng freshness contract, không phải policy engine hoàn chỉnh. Các giá trị TTL chỉ để diễn giải. Hệ thống thật phải xác minh **tenantId** của invoice trùng scope membership, source identity đáng tin, version có ý nghĩa và thuộc tính được ràng buộc với đúng user/resource. Mã trên không thể tự giải quyết race sau khi trả Permit; API vẫn cần cập nhật invoice có điều kiện và kiểm tra các version/điều kiện hiện hành ở thời điểm ghi.

### 17.1. Kiểm tra version ở điểm thực thi

PDP có thể trả metadata:

~~~json
{
  "effect": "Permit",
  "policyVersion": "v13",
  "attributeVersions": {
    "subject.enabled": 42,
    "subject.tenantMembership": 42,
    "subject.canApprove": 42,
    "resource.status": 91
  },
  "evaluatedAt": "2026-11-28T10:05:00Z",
  "decisionExpiresAt": "2026-11-28T10:05:02Z"
}
~~~

PEP có thể dùng version/resource version để phát hiện quyết định cũ. Tuy nhiên, nếu membership source đã lên version 43 revoked mà PEP không có cách biết, chỉ so snapshot với chính nó không đủ. Cần version fence hoặc kiểm tra nguồn authoritative phù hợp.

## 18. Kiểm thử attribute freshness

Test freshness cần chứng minh không chỉ rằng giá trị mới được đọc, mà cả **giá trị cũ không còn được dùng quá giới hạn**.

| # | Tình huống | Kết quả mong đợi |
|---|---|---|
| 1 | Attribute mới, đúng source, version hợp lệ | PDP có thể tiếp tục đánh giá |
| 2 | subject.enabled cache còn active sau revoke | Không Permit theo cache quá giới hạn |
| 3 | Tenant membership stale vượt contract | Indeterminate/blocked |
| 4 | Owner vừa chuyển từ U-17 sang U-29 | U-17 không tiếp tục được Permit ngoài giới hạn |
| 5 | Invoice pending chuyển paid trước UPDATE | Conditional update thất bại |
| 6 | Classification internal chuyển confidential | Không dùng metadata cũ để mở quyền |
| 7 | Token còn hạn nhưng membership bị revoke | Membership hiện hành chi phối theo policy |
| 8 | PIP timeout khi refresh attribute bắt buộc | Không dùng stale value ngoài contract |
| 9 | Attribute thiếu hoặc null | Không tự gán giá trị thuận lợi |
| 10 | Source không nằm trong allowlist | Không tin attribute |
| 11 | FetchedAt mới nhưng sourceVersion cũ do replica lag | Phát hiện stale qua version/watermark |
| 12 | Event revoke đến trước event active cũ | Bỏ qua event version thấp hơn |
| 13 | Event invalidation được phát hai lần | Consumer idempotent |
| 14 | Event bus mất kết nối | TTL/reconciliation vẫn giới hạn stale age |
| 15 | Clock của PIP nhanh hơn source | Clock skew được xử lý; không kết luận sai |
| 16 | Timestamp ở tương lai | Attribute bị coi là không hợp lệ |
| 17 | Department cache còn trong freshness contract | Được dùng cho action đã cho phép |
| 18 | Cùng department nhưng action nhạy cảm yêu cầu lookup mới | PDP yêu cầu refresh |
| 19 | Snapshot có version từ nhiều source | Không so sánh version không cùng namespace |
| 20 | Derived isApprover không invalidated sau revoke | Test phát hiện và chặn derived attribute stale |
| 21 | Cached Permit chỉ khóa theo URL | Không dùng cho principal/resource khác |
| 22 | Cached Deny sau khi role vừa được cấp | Làm mới theo TTL/invalidation, tránh từ chối vô hạn |
| 23 | List query có một số item stale | Không lộ item ngoài scope |
| 24 | Bulk approve có một invoice đã paid | Item đó không được xử lý |
| 25 | PDP đánh giá trên resource version 91, DB đã lên 92 | PEP/DB từ chối do version mismatch |
| 26 | Revoke event đến trễ hơn SLO | Cảnh báo propagation lag |
| 27 | Hai region có membership version khác nhau | Phát hiện drift; action nhạy cảm tuân theo fallback an toàn |
| 28 | Policy freshness threshold được thay đổi | Regression test xác minh action từng loại |
| 29 | Attribute envelope bị sửa sourceVersion | Integrity/authentication check phát hiện |
| 30 | Audit một quyết định Permit | Có attribute versions, source, policy version và evaluatedAt phù hợp |

### 18.1. Fault injection

Trong môi trường test, mô phỏng:

- PIP trả cache cũ;
- read replica lag;
- event revoke bị trì hoãn;
- event đến sai thứ tự;
- clock skew;
- IAM timeout;
- membership version tăng giữa check và use;
- resource status đổi giữa PDP Permit và DB update.

Với mọi trường hợp không có dữ liệu đủ mới theo contract, kiểm tra **số lần thực thi hành động nhạy cảm bằng 0**. Với TOCTOU, kiểm tra DB không bị cập nhật dựa trên version cũ.

## 19. Audit và vận hành freshness

Một quyết định ABAC cần đủ dấu vết để trả lời: **PDP đã dùng giá trị nào, từ nguồn nào, version nào và ở thời điểm nào?**

| Trường audit | Ý nghĩa |
|---|---|
| principalId / action / resourceId / tenantId | Request cụ thể |
| policyId / policyVersion | Quy tắc được đánh giá |
| attributeName / source | Thuộc tính và nguồn |
| sourceVersion | Version tại nguồn |
| observedAt / fetchedAt | Mốc thời gian liên quan |
| freshnessState / ageMs | Fresh, stale, unknown và tuổi |
| decision / reasonCode | Permit, Deny hoặc Indeterminate |
| snapshotId / requestId | Liên kết dữ liệu quyết định |
| enforcementOutcome | PEP có thực thi hay chặn |

Không nhất thiết log toàn bộ giá trị PII hoặc classification chi tiết nếu điều đó tạo rủi ro riêng. Có thể log hash, version hoặc reason code, và lưu dữ liệu chi tiết trong kho audit được kiểm soát truy cập.

### 19.1. Metric cần theo dõi

- P50/P95/P99 attribute age theo từng nguồn và loại attribute.
- PIP cache hit, miss, refresh failure và stale response rate.
- Event propagation lag, consumer lag, invalidation failure.
- Tỷ lệ PDP trả Indeterminate vì attribute freshness.
- Số Permit bị từ chối tại PEP do version fence/decision expiry.
- Thời gian từ revoke effectiveAt đến lúc không còn Permit cũ.
- Version drift giữa cache, replica và authoritative source.
- Tỷ lệ TOCTOU conflict khi resource đổi trạng thái.

**Revoke propagation latency** là metric bảo mật quan trọng: đo từ lúc thu hồi có hiệu lực đến khi các PEP/PDP ngừng chấp nhận quyền cũ. Trung bình thấp nhưng P99 cao vẫn có thể tạo cửa sổ rủi ro đáng kể.

### 19.2. Runbook khi freshness vi phạm

1. Xác định attribute và action bị ảnh hưởng.
2. Xác định authoritative source, current version và cache/replica version.
3. Kiểm tra event lag, lỗi consumer, read replica lag và clock.
4. Xác nhận PEP đang chặn action khi vượt freshness contract.
5. Invalidate hoặc refresh cache theo quy trình; không sửa tay dữ liệu quyền thiếu audit.
6. Kiểm tra các quyết định Permit trong cửa sổ stale và đánh giá truy cập đã xảy ra.
7. Khôi phục đồng bộ, chạy regression/fault-injection test và ghi post-incident review.

## 20. Những sai lầm thường gặp

### Lỗi 1: Cho rằng vừa fetch là fresh

PIP vừa đọc một replica đang lag và nhận lại giá trị cũ. **FetchedAt mới không thay thế sourceVersion/watermark**.

### Lỗi 2: Dùng cùng TTL cho mọi attribute

Department và admin membership có rủi ro khác nhau. **TTL cần theo attribute × action × sensitivity**, không theo tiện lợi của cache.

### Lỗi 3: Tin JWT còn hạn là role còn hiệu lực

JWT có thể vẫn hợp lệ sau khi user bị revoke. Cần token lifetime, lookup/version/revocation phù hợp.

### Lỗi 4: Dùng stale-while-revalidate cho mọi policy

Trả membership cũ để giảm latency có thể giữ quyền sau thu hồi. Chỉ dùng stale value khi contract cho phép cụ thể.

### Lỗi 5: Chỉ dựa vào event invalidation

Event bus có thể mất hoặc trễ. Cần version, TTL tối đa, reconciliation và cảnh báo.

### Lỗi 6: Không xử lý event sai thứ tự

Event active cũ đến sau revoke mới có thể làm sống lại quyền. Consumer phải kiểm tra monotonic version.

### Lỗi 7: Coi các timestamp từ nhiều service có thể so sánh trực tiếp

Clock skew và nguồn tạo timestamp khác nhau khiến kết luận freshness sai. Dùng version/sequence hoặc clock-skew bound.

### Lỗi 8: Kiểm tra quyền một lần rồi ghi tùy ý

Resource status/owner có thể đổi sau Permit. Cần conditional update/transaction và kiểm tra lại thuộc tính quan trọng.

### Lỗi 9: Gộp missing, false và unavailable

Không có membership, membership=false và không đọc được membership là ba trạng thái khác nhau. Không diễn giải lỗi fetch thành một giá trị hợp lệ.

### Lỗi 10: Audit chỉ lưu Permit/Deny

Không có source/version/age thì khó giải thích vì sao PDP dùng dữ liệu cũ. Lưu metadata freshness phù hợp.

### Lỗi 11: Derived attribute không có dependency tracking

isApprover có thể stale sau khi role thay đổi. Theo dõi nguồn đầu vào và invalidate các giá trị dẫn xuất.

### Lỗi 12: Không đặt SLO thu hồi

“Eventual consistency” không có giới hạn đo được khiến quyền cũ có thể tồn tại quá lâu. Xác định maximum revocation delay và giám sát P99.

## 21. Bài tập tình huống

Một SaaS có policy:

> User được đọc tài liệu nếu đang là thành viên tenant, clearance của user đủ cao so với classification của tài liệu, và tài liệu chưa bị thu hồi.

Các nguồn:

- IAM cung cấp enabled, clearance và membership.
- Document DB cung cấp classification và status.
- PIP cache IAM 30 giây, Document metadata 10 giây.
- Event bus phát MembershipRevoked và ClassificationChanged.
- Hai PDP replica ở hai region.

Một user bị xóa membership lúc 10:00:00. Event đến region A lúc 10:00:02, region B lúc 10:00:12. Trong khi đó user gọi API ở region B lúc 10:00:05. PIP region B còn membership active trong cache.

**Câu hỏi:**

1. Tại sao policy có thể đúng nhưng kết quả ở region B vẫn sai?
2. Cache 30 giây có đáp ứng yêu cầu thu hồi không? Cần thông tin nào để kết luận?
3. Làm sao phát hiện fetchedAt mới nhưng sourceVersion cũ?
4. Nên xử lý request nhạy cảm ở region B thế nào khi chưa nhận revoke event?
5. Nếu classification chuyển confidential mà event bị mất, hệ thống dự phòng nào phát hiện?
6. Audit cần ghi gì để điều tra một Permit trong cửa sổ stale?

**Gợi ý lời giải:**

1. PDP region B đánh giá bằng membership cache cũ; dữ liệu không còn phản ánh trạng thái effectiveAt.
2. Cần biết maximum tolerated revocation delay, nguồn cache, replica lag, event propagation và cách PEP kiểm tra version. TTL 30 giây có thể vượt SLO.
3. So sourceVersion với minimum version/watermark của authoritative source, không chỉ timestamp fetch.
4. Nếu action yêu cầu membership hiện hành và không thể xác minh, không Permit; refresh/đọc authoritative source hoặc trả lỗi tạm thời.
5. TTL tối đa, reconciliation, version comparison, event lag alert và truy vấn kiểm tra định kỳ.
6. Principal, action, resource, tenant, policy version, attribute value/state hoặc hash, source, sourceVersion, observedAt/fetchedAt, age, region, decision và requestId.

## 22. Checklist triển khai Attribute freshness

- [ ] Liệt kê mọi attribute subject/resource/action/context mà policy sử dụng.
- [ ] Xác định authoritative source và owner cho từng attribute.
- [ ] Phân biệt effectiveAt, source updatedAt, observedAt và fetchedAt.
- [ ] Gắn sourceVersion/sequence hoặc watermark có ý nghĩa.
- [ ] Đặt freshness contract theo attribute × action × resource sensitivity.
- [ ] TTL có giới hạn đo được và không vượt maximum revocation delay.
- [ ] Cache key bao gồm subject/resource/tenant scope khi cần.
- [ ] Event invalidation có outbox, retry, idempotency và monotonic version check.
- [ ] Có reconciliation để phát hiện event bị mất hoặc replica lag.
- [ ] Derived attributes có dependency tracking và invalidation.
- [ ] JWT/session claims có cơ chế xử lý revoke và version.
- [ ] PIP phân biệt fresh, stale, expired, unknown, unavailable và conflicting.
- [ ] PDP không dùng attribute quá cũ cho action nhạy cảm.
- [ ] PEP không thực thi khi thiếu Permit đáng tin cậy.
- [ ] Write action kiểm tra trạng thái/version tại điểm ghi để chống TOCTOU.
- [ ] Batch/list/export áp dụng freshness theo từng resource và không lộ count/facet.
- [ ] Multi-region có SLO propagation và cách xử lý version drift.
- [ ] Audit ghi policy version, attribute source/version/age và requestId phù hợp.
- [ ] Metric theo dõi stale rate, event lag, revoke latency và Indeterminate.
- [ ] Fault-injection test gồm cache stale, event mất/sai thứ tự, clock skew và replica lag.

## Ghi nhớ

**Attribute freshness là yêu cầu bảo đảm thuộc tính ABAC vẫn phản ánh trạng thái có hiệu lực khi PDP dùng nó để quyết định.** Một giá trị vừa được fetch chưa chắc mới nếu replica còn lag; một JWT hợp lệ chưa chắc membership còn hiệu lực; một Permit vừa được trả chưa chắc resource vẫn ở trạng thái cũ khi PEP ghi dữ liệu. Hãy xác định authoritative source, version và freshness contract theo từng attribute/action; kết hợp TTL, event invalidation, reconciliation và version fence; phân biệt stale với missing/unavailable; kiểm tra lại tại điểm ghi để chống TOCTOU. Khi không thể xác minh thuộc tính bắt buộc đủ mới, **không cấp Permit dựa trên dữ liệu cũ ngoài contract**.
