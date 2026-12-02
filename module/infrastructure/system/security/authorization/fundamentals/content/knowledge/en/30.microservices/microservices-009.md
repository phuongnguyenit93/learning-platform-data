# Distributed policy consistency — Nhất quán chính sách phân quyền trong microservices

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, quyết định truy cập dựa trên **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**. Khi ứng dụng được tách thành nhiều microservice, mỗi request có thể đi qua API gateway, service nghiệp vụ, service dữ liệu và background worker. Các thành phần này có thể chạy nhiều bản sao, giữ cache hoặc sử dụng policy bundle và thuộc tính phân quyền được đồng bộ bất đồng bộ.

**Distributed policy consistency** là bài toán bảo đảm các điểm thực thi phân quyền đưa ra quyết định phù hợp với **chính sách và bằng chứng quyền có thẩm quyền**, kể cả khi policy, role, ACL, tenant membership, trạng thái resource hoặc ngữ cảnh thay đổi trong lúc request đang đi qua nhiều service.

Ví dụ: lúc 09:00, Bob có role `finance_approver@org_a`. Lúc 09:01, quản trị viên thu hồi role của Bob. Gateway đã nhận thông báo thu hồi, nhưng `invoice-service` vẫn dùng cache cũ và `export-worker` chưa nhận sự kiện. Nếu một request vẫn được `Permit` ở service sau, hệ thống có nguy cơ **stale allow**: tiếp tục cấp quyền sau khi nguồn quyền đã bị thu hồi.

> **Bất biến cốt lõi:** Không được biến một bản sao policy/permission **cũ, thiếu, không xác minh được hoặc không phù hợp với ranh giới consistency đã cam kết** thành bằng chứng `Permit`. Với action nhạy cảm, PEP phải biết mình đang đánh giá trên **bằng chứng quyền đủ mới và nhất quán**, hoặc từ chối thực thi theo hướng **fail closed**.

Bài dùng tình huống SaaS nhiều tenant quản lý invoice và tài liệu. Các số phiên bản, độ trễ, API và ví dụ code đều là **giả định phục vụ học tập**; chúng không phải cam kết mặc định của một nền tảng IAM, broker hoặc database cụ thể.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **nhất quán policy definition**, **nhất quán permission facts**, **độ tươi quyết định** và **nhất quán trạng thái nghiệp vụ**.
2. Giải thích rủi ro **stale allow**, **stale deny**, version skew, partial rollout, lost invalidation và quyết định khác nhau giữa các service.
3. So sánh central PDP, embedded PDP, sidecar và policy bundle về độ sẵn sàng, độ trễ, khả năng kiểm soát phiên bản.
4. Thiết kế policy revision, authority revision, consistency token và thời hạn dùng quyết định.
5. Mô tả rõ **revocation semantics/SLA** và chọn fail-closed khi không thể chứng minh đáp ứng mức nhất quán cần thiết.
6. Áp dụng PEP tại từng trust boundary, không chỉ gateway; kết hợp RBAC/ABAC, ACL, tenant, SoD và quyền trên từng đối tượng.
7. Triển khai an toàn policy rollout, cache invalidation, event propagation, transaction guard và worker bất đồng bộ.
8. Xây test đa service với delay, reorder, partition, crash, concurrent revoke và chứng minh **không có side effect trái quyền**.

## 2. Vì sao hệ thống phân tán làm khó authorization?

Trong một monolith với một database, việc tra cứu role, ACL và cập nhật entity đôi khi có thể diễn ra trong cùng transaction. Trong microservices, các nguồn quyết định thường phân tán:

```text
Browser/Client
    |
    v
API Gateway (authenticate, route gate, cached capabilities)
    |
    v
invoice-service (document/invoice business policy, own DB)
    |
    +--> identity-service (user, role, membership)
    +--> authorization-service (PDP, policy version)
    +--> acl-service (grants, relation/owner)
    +--> event bus (revocations, policy updates)
    |
    +--> export-worker (async, workload credential)
```

Mỗi thành phần có thể:

- Nhận policy bundle ở thời điểm khác nhau.
- Đọc membership từ cache hoặc replica có độ trễ khác nhau.
- Có phiên bản policy evaluator khác nhau.
- Tin role claim trong token chưa hết hạn.
- Nhận sự kiện revoke trễ, lặp hoặc sai thứ tự.
- Cập nhật resource và permission facts ở các transaction khác nhau.
- Thực thi lệnh sau lúc quyền người dùng đã thay đổi.
- Mất kết nối tới nguồn policy/PIP nhưng vẫn có bản sao cũ.

**Một quyết định đúng tại service A không tự chứng minh quyết định ở service B đúng**, đặc biệt nếu B thực hiện action khác, đọc field khác hoặc tin một snapshot dữ liệu đã cũ.

## 3. Bốn lớp “consistency” không được đánh đồng

| Lớp | Dữ liệu cần nhất quán | Lỗi điển hình |
| --- | --- | --- |
| **Policy definition** | Rule RBAC/ABAC, deny-overrides, action mapping, obligations | Gateway áp `policy-v12`, service áp `policy-v11` |
| **Authorization facts** | Role, membership, owner, ACL/grant, tenant state, relation, delegation | Role bị revoke ở identity DB nhưng cache PIP vẫn `active=true` |
| **Decision freshness** | Kết quả `Permit/Deny` được cache và thời hạn tin cậy | Cache `Permit` vẫn dùng sau revoke |
| **Business state** | Invoice status/version, amount, creator, workflow SoD | PDP kiểm invoice `submitted` nhưng đến commit đã `cancelled` |

Một hệ thống có thể đồng bộ **policy code** hoàn hảo nhưng vẫn cho phép sai vì **membership cache** cũ. Ngược lại, role/ACL đã cập nhật nhưng hai service dùng rule khác nhau vẫn có thể đưa ra quyết định trái ngược.

### Ví dụ hai service có cùng policy nhưng khác facts

```text
Policy version tại gateway: v12
Policy version tại invoice-service: v12

Gateway's membership snapshot: Bob = viewer (rev 81)
Invoice-service cache: Bob = approver (rev 80)

Kết quả:
  Gateway có thể Deny.
  Nếu có đường gọi nội bộ bypass gateway:
    invoice-service có thể stale Permit.
```

Điểm cốt lõi là **policy version không bao hàm mọi permission fact**. Một số hệ thống cần phân biệt revision theo policy, principal/tenant membership, grant set và resource.

## 4. Mô hình ví dụ: Bob, invoice và ba service

Giả sử:

```text
Tenant org_a:
  Alice: invoice creator
  Bob: finance_approver, limit 50 triệu VND
  invoice_a7:
    creatorId = Alice
    amountVnd = 12_000_000
    status = submitted
    version = 17

Tenant org_b:
  Lan: finance_approver@org_b
  invoice_b9: private to org_b

Microservices:
  gateway
  invoice-service + invoice DB
  identity-service + membership DB
  authorization-service / PDP
  export-worker + message broker
```

Chính sách minh họa:

1. `invoice:approve` đòi hỏi role `finance_approver` **trong tenant thật của invoice**.
2. Bob không được duyệt invoice do chính Bob tạo (SoD).
3. `status=submitted`, amount không vượt limit và MFA còn hợp lệ.
4. Explicit deny/tenant suspended có hiệu lực ưu tiên khi policy quy định.
5. `invoice:export` là action **riêng** với `invoice:approve`.
6. Worker chỉ có capability kỹ thuật trong scope được cấp; quyền của workload không thay thế quyền nghiệp vụ của actor.

Trong ví dụ, khi role Bob bị thu hồi, mọi request **mới** duyệt invoice phải bị chặn theo chính sách **revocation có hiệu lực trước business commit**. Với request đang chạy, cần xác định rõ mốc commit và cách guard dữ liệu quyền; “event revoke đã publish” một mình chưa chứng minh guard này.

## 5. Các anomaly cần nhận diện

| Hiện tượng | Diễn giải | Rủi ro |
| --- | --- | --- |
| **Stale allow** | Quyền bị thu hồi nhưng replica/cache vẫn `Permit` | Đọc hoặc ghi dữ liệu trái quyền |
| **Stale deny** | Quyền mới được cấp nhưng replica chưa cập nhật | Người dùng hợp lệ bị từ chối |
| **Version skew** | Gateway/PDP/sidecar dùng policy khác phiên bản | Quyết định không đồng nhất |
| **Mixed-version evaluation** | Rule từ v12 nhưng grant/attribute từ snapshot không tương thích | Ra quyết định trên ngữ nghĩa không tồn tại tại một thời điểm chung |
| **Out-of-order updates** | Event rev 102 đến trước rev 101, consumer áp 101 sau | Quay về authority cũ |
| **Lost invalidation** | Event thu hồi thất lạc, cache `Permit` không bị xóa | Quyền hết hiệu lực nhưng còn dùng |
| **Split brain / partition** | Một vùng không liên lạc được authority source | Không chứng minh freshness |
| **Cache key collision** | Decision của Bob@A bị dùng cho Bob@B hoặc Alice@A | Cross-tenant/BOLA |
| **TOCTOU** | Permit lúc check, quyền/state đổi trước commit | Ghi trái chính sách |
| **Async drift** | Command enqueue với role cũ, worker thực thi sau revoke | Side effect muộn ngoài quyền |
| **Policy downgrade** | Replica nhận rollback/version cũ không được phê duyệt | Bỏ rule deny mới |

**Stale deny** chủ yếu ảnh hưởng khả dụng/UX; **stale allow** trực tiếp đe dọa bảo mật. Vì thế mức chịu stale cho `Permit` thường nghiêm ngặt hơn tùy action và dữ liệu.

## 6. Timeline thu hồi quyền và khả năng “Permit” lệch nhau

```mermaid
sequenceDiagram
  participant Admin as Tenant Admin
  participant Identity as Identity/Permission DB
  participant Bus as Event Bus
  participant Gateway as Gateway PEP
  participant Service as Invoice Service PEP
  participant DB as Invoice DB

  Admin->>Identity: Revoke Bob approver@org_a
  Identity->>Identity: Commit membership revision 81
  Identity-->>Bus: MembershipRevoked(rev=81)
  Bus-->>Gateway: update rev 81
  Note over Service: local cache vẫn rev 80
  Gateway->>Service: Internal request tới invoice_a7
  Service->>Service: cache v80 -> stale Permit
  Service->>DB: UPDATE status approved
  Bus-->>Service: revoke rev 81 đến muộn
```

Một event được phát **sau khi commit** có thể giúp invalidation, nhưng **delivery bất đồng bộ không bảo đảm không có stale allow trong khoảng trễ**. Cần chọn mô hình consistency đáp ứng rủi ro và cam kết revoke, không chỉ thêm subscriber.

### Trường hợp gateway đã Deny

Với request đi qua gateway và gateway thực sự chặn, request đó không đến service. Nhưng service **vẫn phải có PEP riêng**: internal API, message worker, test harness, admin route, gRPC hoặc service khác có thể gọi trực tiếp. Gateway không bao phủ mọi đường thực thi.

## 7. Ba mô hình consistency chính

| Mô hình | Kỳ vọng | Ưu điểm | Nguy cơ/đánh đổi |
| --- | --- | --- | --- |
| **Strong/linearizable authority read** | Sau mốc revoke được commit, mỗi check yêu cầu quan sát thay đổi theo thứ tự đã định | Hạn chế stale allow khi dùng đúng trên mọi PEP | Latency, phụ thuộc nguồn quyền, giảm availability khi partition |
| **Bounded staleness** | Cho dùng facts cũ tối đa một cửa sổ được định nghĩa và đo | Tối ưu độ trễ/availability | Không phù hợp khi phải revoke ngay cho action nhạy cảm |
| **Eventual consistency** | Các replica hội tụ nếu không còn cập nhật và kết nối phục hồi | Scale, local evaluation | Không có giới hạn thời gian chắc chắn cho stale allow nếu thiếu guard khác |

### Strong không tự có chỉ vì gọi “central PDP”

Nếu PDP tập trung nhưng dữ liệu role/ACL lấy từ read replica trễ, hoặc PEP cache `Permit` lâu, thì toàn hệ thống **không có strong authorization consistency**. Một thiết kế mạnh cần giải quyết đầy đủ:

- Nguồn authority có thứ tự/cơ chế commit phù hợp.
- PIP nhận dữ liệu đủ mới và nhất quán với policy.
- PEP không bypass hoặc reuse quyết định sai hạn.
- Action cuối được guard so với facts liên quan trước commit.
- Các đường read/worker/gRPC cũng tuân ranh giới tương ứng.

### Eventual consistency không đồng nghĩa “chấp nhận cho sai”

Nó có thể hợp lý cho UI capability hints hoặc thống kê ít nhạy cảm, nhưng **phải giới hạn hoặc từ chối** action nếu không thể chứng minh freshness cần thiết. Không được chỉ viện dẫn “hệ thống eventual consistency” để bỏ qua yêu cầu revoke.

## 8. Chọn consistency theo rủi ro của action

Một ví dụ ma trận chính sách (chỉ là gợi ý kiến trúc, không mặc định chung):

| Action | Rủi ro | Chọn enforcement |
| --- | --- | --- |
| Hiện/ẩn nút trên UI | UX, không phải ranh giới bảo mật | Có thể dùng capability cache ngắn và refresh |
| `document:read-metadata` | Rò thông tin khi stale allow | Recheck tại API, freshness theo classification |
| `document:read-content` private | Rò dữ liệu nhạy cảm | Fresh PDP/PIP hoặc version fence; không fallback nếu source lỗi |
| `invoice:approve` | Đổi trạng thái tài chính | Check hiện hành + transaction/authority guard |
| `member:grant-admin` | Leo thang đặc quyền | Strong authority + audit + SoD nếu cần |
| `tenant:delete` | Phá hủy dữ liệu | Fresh authority, step-up/MFA, phê duyệt riêng, guard |
| `export:download` | Rò dữ liệu hàng loạt | Check người tải, tenant/field, expiry/revoke và capability binding |

**Nguyên tắc least privilege:** Không đòi mọi trang UI phải gọi nguồn authority nhất quán tuyến tính nếu rủi ro thấp, nhưng không cho một cache dùng để hiển thị nút trở thành bằng chứng để thực hiện approval.

## 9. Revocation semantics phải được định nghĩa trước khi triển khai

Các câu hỏi một thiết kế cần trả lời:

1. **Mốc có hiệu lực:** Revoke có hiệu lực khi transaction membership commit, khi có revision fence tại PDP, hay sau một SLA propagation đã công bố?
2. **Phạm vi:** Revoke ảnh hưởng request mới, request đang thực thi, job đã enqueue, signed URL hoặc capability đã phát?
3. **Độ trễ tối đa:** Hệ thống bảo đảm thu hồi tức thời, trong thời hạn xác định hay chỉ best effort?
4. **Lỗi nguồn:** Nếu PIP không sẵn sàng, action nào bị chặn và response nào được trả?
5. **Bằng chứng:** Log/revision nào chứng minh PEP đã dùng authority sau thời điểm revoke?
6. **Đường đi:** API, gRPC, worker, export, download và internal service có cùng cam kết không?

### Cẩn thận với cam kết “revoke tức thời”

Muốn bảo đảm không có business commit trái quyền sau một mốc revoke, cần đồng bộ/serialization phù hợp **giữa authority update và commit nghiệp vụ**. Version check ở invoice DB nhưng không liên kết membership DB **không tự** chứng minh điều này. Nếu nguồn nằm ở hai hệ thống độc lập, có thể cần coordinator, transaction-compatible authority store, lease/revocation barrier hoặc định nghĩa cửa sổ nhất quán có giới hạn.

Với dữ liệu đã stream đến client trước lúc revoke, không thể thu hồi byte đã gửi. Do đó phải định nghĩa **request start, authorization check, stream start và commit boundary** khi mô tả SLA.

## 10. Central PDP, sidecar và embedded policy engine

| Kiến trúc | Cách hoạt động | Ưu điểm | Điểm yếu phải khắc phục |
| --- | --- | --- | --- |
| **Central PDP** | Mọi service gọi authorization API | Quản lý policy tập trung, dễ audit | Latency, availability, PIP replica/cache vẫn có thể stale |
| **Sidecar PDP** | Mỗi service có engine local, nhận policy/data updates | Latency thấp, scale theo service | Version skew, delta gaps, rollout/revoke propagation |
| **Embedded library/SDK** | Policy evaluator chạy trong process | Không có network hop khi evaluate | Đổi policy cần rollout/refresh và kiểm library version |
| **Hybrid** | Local evaluator cho low-risk; central/fenced check cho high-risk | Cân bằng độ trễ và rủi ro | Cần phân loại action đúng, không tự downgrade |

**PDP** quyết định; **PEP** ở service vẫn phải áp dụng kết quả. Với bất kỳ mô hình nào, PIP (thuộc tính principal/resource/context) phải đến từ nguồn tin cậy. Không thể đạt consistency nếu chỉ đồng bộ file policy nhưng bỏ qua role/ACL revocation.

### Không để service tự chọn policy tùy tiện

Action `invoice:approve` phải được định danh thống nhất. Gateway dùng `approve` còn service dùng `invoice:update` có thể cho kết quả khác nhau ngay cả cùng policy version. Cần **permission vocabulary**, resource scoping, policy combining rule và contract thống nhất.

## 11. Policy source of truth và policy distribution

Một pipeline phổ biến:

```mermaid
flowchart TD
  A["PAP: review/approve policy change"] --> B["Build immutable policy bundle"]
  B --> C["Sign + digest + revision"]
  C --> D["Publish authoritative manifest"]
  D --> E["Regional policy distributor"]
  E --> F["Gateway/PEP sidecar"]
  E --> G["Invoice service PDP"]
  E --> H["Worker PDP"]
  F --> I["Verify + stage + atomic activate"]
  G --> J["Verify + stage + atomic activate"]
  H --> K["Verify + stage + atomic activate"]
```

Các thành phần:

- **PAP/source of truth:** quản trị, review, approve và lưu lịch sử policy.
- **Immutable bundle:** artifact policy được định danh bằng revision và digest.
- **Distribution:** đưa bundle đến replica, quản lý retry/ack/observability.
- **Consumer validator:** xác minh issuer, chữ ký/tính toàn vẹn, compatibility và semantic constraints.
- **Activation:** chuyển atomically từ bundle đầy đủ cũ sang bundle đầy đủ mới.
- **PEP:** không phục vụ action với revision không đáp ứng mức tối thiểu bắt buộc.

Không ghi file policy từng dòng trong lúc evaluator đang chạy vì có thể tạo **mixed-version evaluation** (một số rule mới, một số rule cũ). Nên stage/validate **bản đầy đủ** rồi chuyển active pointer một lần.

## 12. Policy revision, digest và activation fence

Một manifest minh họa:

```json
{
  "bundleId": "invoice-policy",
  "revision": 42,
  "contentDigest": "sha256:...actual-digest-from-trusted-build...",
  "issuer": "authorized-policy-publisher",
  "schemaVersion": 2,
  "minimumEvaluatorVersion": 5,
  "activatedAt": "2026-11-28T09:00:00Z",
  "tenantScope": ["org_a", "org_b"],
  "signature": "signature-over-canonical-manifest-and-bundle"
}
```

Đây là **minh họa cấu trúc**, không phải bundle thực đã ký. Trong production:

- Chữ ký/digest phải được xác minh bằng khóa issuer đáng tin và canonical representation.
- Revision có thứ tự **trong phạm vi authority/bundle tương ứng**. Không so `v42` của policy khác như cùng một counter.
- Bundle phải tương thích evaluator/schema, có kiểm thử semantics.
- Replica không được tự áp rollback/downgrade từ message cũ; rollback là một **revision mới được ủy quyền**, có lý do và audit.
- Thời điểm kích hoạt từ trusted authority không thay thế kiểm đồng hồ/ordering; không dùng timestamp client để quyết định.
- `tenantScope`, nếu có, phải được xác minh và giới hạn; không để một tenant tự push policy cho tenant khác.

### “Phiên bản cao hơn” chưa chắc đủ

Revision `43 > 42` chỉ nói bundle mới hơn trong một luồng có thứ tự. Nó **không chứng minh** PIP đang dùng membership/grant mới, hoặc evaluator version hiểu đúng rule mới. Phải kiểm cả compatibility và nguồn permission facts.

## 13. Version vector: policy khác với dữ liệu phân quyền

Một quyết định có thể phụ thuộc:

```text
policyRevision          = 42
principalMembershipRev  = 81
tenantSettingsRev       = 26
resourceAclRev          = 103
resourceStateVersion    = 18
sessionAssuranceRev     = 7
evaluatedAt             = trusted server timestamp
```

Các revision này **không phải một số duy nhất**. Có thể biểu diễn một vector revision:

```ts
type AuthorizationRevision = {
  policy: { bundleId: string; revision: number; digest: string };
  membership: { tenantId: string; principalId: string; revision: number };
  tenant: { tenantId: string; revision: number };
  resourceAcl: { tenantId: string; resourceId: string; revision: number };
  resource: { tenantId: string; resourceId: string; version: number };
};
```

**Không được tự lấy `max(revision)`**. Các counter thuộc namespace khác nhau, nên cần so theo từng thành phần đúng nguồn. Và **vector khớp không tự tạo một snapshot phân tán nhất quán**: nếu dependency thay đổi đồng thời giữa nhiều store, hai revision đọc ở hai thời điểm khác nhau có thể chưa từng cùng có hiệu lực.

Khi cần consistency mạnh, yêu cầu **snapshot/transaction có quan hệ nhân quả được chứng minh**, fencing token từ authority, giao thức phối hợp hoặc một consistency model được triển khai thật. Đừng chỉ cộng một số revision vào JSON rồi coi là “strong consistency”.

## 14. Consistency token: bảo vệ đường đi giữa các service

Một token do authority/gateway phát hành **sau khi kiểm xác thực** có thể truyền ràng buộc tối thiểu:

```json
{
  "subject": "user_bob",
  "tenant": "org_a",
  "action": "invoice:approve",
  "resourceId": "invoice_a7",
  "policyBundle": "invoice-policy",
  "minimumPolicyRevision": 42,
  "minimumMembershipRevision": 81,
  "expiresAt": "2026-11-28T09:05:00Z",
  "issuer": "trusted-authz-authority"
}
```

**Đây không phải bearer permission để approve.** Token này chỉ đặt yêu cầu **freshness/scope tối thiểu** cho service đích. Trước khi dùng:

1. Xác minh issuer, audience, chữ ký/tính toàn vẹn và expiry nếu token có cơ chế xác thực.
2. Bind subject/tenant/action/resource với request đã được xác thực và resource thật.
3. Kiểm service có phiên bản policy/facts đáp ứng ràng buộc.
4. Vẫn đánh giá quyền theo policy và dữ liệu hiện hành, áp explicit deny.
5. Bảo đảm không reuse token giữa tenant/action/actor khác.

Một token do client tự tạo hoặc một HTTP header `X-Min-Revision: 999` không có nguồn tin cậy **không cấp thêm authority**. Nếu caller chủ động yêu cầu phiên bản cao hơn, server có thể chỉ dùng nó như yêu cầu consistency làm giảm availability, không phải chứng nhận quyền.

### Tránh biến minimum revision thành giấy phép

Nếu một replica biết rev 81 nhưng không biết deny rule mới hoặc resource đã chuyển tenant, việc đạt `minimumMembershipRevision=81` vẫn không có đủ bằng chứng. PEP phải xét **toàn bộ policy inputs** và consistency guarantee liên quan tới action.

## 15. Read-your-writes và monotonic reads có giới hạn

Trong hệ thống dữ liệu phân tán, một số guarantee hữu ích:

- **Read-your-writes:** admin vừa revoke role thì khi đọc lại phải thấy thay đổi của chính mình.
- **Monotonic reads:** một phiên đã thấy revision 81 không bị phục vụ revision 80 ở request sau.
- **Causal consistency:** một thay đổi phụ thuộc vào policy/grant khác không được áp trước prerequisite một cách sai nghĩa.
- **Linearizable check:** quyết định và các revoke liên quan được sắp theo thứ tự phù hợp.

Nhưng **read-your-writes của admin không tự bảo đảm tất cả worker đã biết revoke**. Tương tự, monotonic reads theo mỗi client không bảo vệ một background job chưa từng thấy revision mới.

### Authz revision fence

Một kiến trúc có thể lưu **minimum accepted authority revision** trong nguồn mà PEP kiểm bắt buộc. Khi revoke rev 81 có hiệu lực, mọi operation yêu cầu quyền tương ứng phải chứng minh không dựa trên rev 80. Để thực hiện đúng:

- Fence phải đến từ authority đáng tin, không chỉ cache eventual.
- Phạm vi fence phù hợp (principal + tenant + permission family/resource).
- Fence phải được kiểm ở **mọi bắt buộc PEP**, bao gồm đường worker và commit guard.
- Có chính sách khi fence source không sẵn sàng: không thực thi action có rủi ro tương ứng.
- Kiểm race giữa việc đọc fence và commit bằng transaction/coordination phù hợp.

Đặt revision trong log mà PEP không so sánh sẽ **không** ngăn stale allow.

## 16. Message/event invalidation và những lỗi propagation

Giả sử identity-service commit revoke của Bob rồi phát `MembershipRevoked`:

```text
Membership DB:
  Bob@org_a role approver -> inactive
  revision = 81
  COMMIT
       |
       v
Outbox "MembershipRevoked(Bob, org_a, rev=81)"
       |
       v
Broker -> gateway cache / PDP replica / invoice-service / worker
```

**Transactional outbox** giúp tránh trường hợp DB commit nhưng không có record cần publish. Nó **không** làm broker delivery tức thời hay consumer áp sự kiện một cách hoàn hảo.

### Consumer cần xử lý

| Tình huống | Cách xử lý an toàn |
| --- | --- |
| Event lặp `rev=81` | Idempotent; không áp thay đổi hai lần sai trạng thái |
| Event `rev=82` đến trước `rev=81` | Không quay lùi khi rev 81 đến sau |
| Có khoảng trống `rev=80→82` | Phát hiện gap; resync snapshot authoritative, không suy thiếu rev 81 |
| Broker outage, chưa nhận revoke | Dùng TTL/fence/online check theo action risk; không giả vờ up-to-date |
| Signature/producer không hợp lệ | Reject/quarantine; không cập nhật policy/facts |
| Tenant trong event không khớp | Không invalidate/cập nhật namespace tenant khác tùy ý |
| Subscriber crash giữa apply và ACK | Replay idempotent; lưu checkpoint bền vững |
| Snapshot resync khi có updates mới | Atomically switch state, tránh restore snapshot cũ |

### Không có nghĩa sequence luôn là counter của từng principal

Version có thể là global stream offset, tenant revision hoặc per-principal counter. Logic gap detection phải tương ứng nguồn nào có thứ tự đã cam kết. Với stream partitioned, **không so offset giữa các partition** như cùng một timeline.

## 17. Cache quyết định: key, TTL, invalidation và “Permit” cũ

Một decision cache cần gắn đúng ranh giới:

```text
cacheKey =
  principal + tenant + action + resource
  + policy/evaluator revision
  + membership/grant/ACL revision
  + relevant context (MFA assurance, time window, risk)
  + business state/version nếu policy phụ thuộc vào đó
```

**Không cần nhét mọi thuộc tính vào key theo nghĩa literal**, nhưng phải chứng minh key và invalidation bảo vệ tất cả input có thể làm thay đổi decision. Cache entry cần:

- Effect rõ (`Permit/Deny`), policy version, proof/revision context.
- Expiry không vượt thời hạn grant/session/ABAC condition liên quan.
- Scope principal/tenant/resource/action đầy đủ.
- Cơ chế invalidation/revision check khi revoke/owner/role/policy thay đổi.
- Không tái sử dụng qua các phiên MFA hoặc purpose khác nếu policy phụ thuộc vào chúng.

### Cache “Deny” cũng có chi phí

Cache `Deny` cũ có thể làm chậm quyền mới được cấp (stale deny). Tùy SLA, có thể chấp nhận TTL ngắn hoặc invalidation. Tuy nhiên không được vì tránh stale deny mà **fail open** cho `Permit` khi cache trống/PDP lỗi.

### TTL 30 giây không phải revoke tức thời

Nếu PEP còn dùng `Permit` cũ tối đa 30 giây sau revoke, đó là **bounded staleness 30 giây** (trong điều kiện cache/clock được quản lý đúng), không phải “revoke ngay”. Nếu một cache có thể giữ lâu hơn hoặc request đang chạy vẫn commit, cam kết thực tế còn yếu hơn. Phải đo và kiểm thử trên tất cả service.

## 18. Kết hợp policy bundle với permission data

Đừng coi file bundle là toàn bộ authorization. Một PDP thường cần:

```text
Policy rule:
  allow invoice:approve iff
    membership.role = finance_approver
    AND membership.tenant = invoice.tenant
    AND invoice.status = submitted
    AND invoice.creator != actor
    AND invoice.amount <= approvalLimit
    AND MFA recent
    AND NOT explicitDeny

Dynamic facts:
  identity/membership service
  invoice DB
  ACL/deny service
  session assurance service
```

Nếu policy bundle v42 có rule đúng nhưng `membership.role` từ rev 80, kết quả vẫn có thể stale. Nếu membership rev 81 đã đến nhưng invoice snapshot từ trước lúc bị hủy, kết quả cũng có thể sai. **Consistency phải bao trùm những input có ảnh hưởng đến quyết định thực tế, không chỉ policy file.**

## 19. PEP tại mỗi trust boundary, không chỉ tại gateway

Trong microservices, gateway thường thực hiện authentication và kiểm tra route-level. Nhưng service nghiệp vụ cần **tự enforce** object-level và tenant-level policy đối với action mình thực sự làm.

```mermaid
sequenceDiagram
  participant U as Bob / Client
  participant G as Gateway PEP
  participant I as Invoice Service PEP
  participant P as PDP/PIP
  participant W as Export Worker PEP
  participant D as Business DB
  U->>G: POST invoice_a7/approve
  G->>P: Verify coarse permission + freshness
  P-->>G: Gate decision
  G->>I: Authenticated actor/workload context
  I->>D: Load invoice facts + tenant
  I->>P: Decide invoice:approve on actual object
  P-->>I: Permit + revision evidence
  I->>D: Guard current authority/state + commit
  Note over W: Sau đó worker xử lý action riêng
  W->>P: Check workload + delegated action/scope
  P-->>W: Current scoped decision
```

### Tại sao check gateway không đủ?

- Gateway có thể không biết invoice hiện `submitted` hay `cancelled`.
- Gateway có thể chỉ biết `role=approver` chứ không biết role thuộc tenant nào.
- Internal API có thể được gọi từ worker hoặc service khác, không đi qua gateway công khai.
- Gateway `Permit` cho `invoice:read` không cấp cho downstream `invoice:export`.
- MFA, ACL, SoD hoặc resource classification có thể được giải quyết ở service khác.
- Policy/facts có thể thay đổi giữa gateway và service.

**Nguyên tắc:** Gateway quyết định phần nó có bằng chứng, service đích tự bảo vệ phần việc của mình. Không đẩy nguyên kết quả `Permit` của gateway vào header rồi cho mọi service tin là đủ quyền.

## 20. Decision evidence và nghĩa vụ của PEP

Một kết quả PDP có thể chứa:

```json
{
  "effect": "Permit",
  "subjectId": "user_bob",
  "action": "invoice:approve",
  "resource": {
    "tenantId": "org_a",
    "type": "invoice",
    "id": "invoice_a7"
  },
  "policy": {
    "bundleId": "invoice-policy",
    "revision": 42,
    "digest": "sha256:trusted-bundle-digest"
  },
  "authority": {
    "membershipRevision": 81,
    "aclRevision": 103,
    "tenantRevision": 26,
    "invoiceVersion": 18
  },
  "decisionId": "dec_881",
  "evaluatedAt": "2026-11-28T09:01:40Z",
  "expiresAt": "2026-11-28T09:01:45Z",
  "obligations": ["verify-commit-revision", "audit-approval"]
}
```

Đây là **mẫu biểu diễn**, không tự là chứng chỉ an toàn. Cần:

1. Xác minh decision đến từ **PDP tin cậy** qua kênh được xác thực hoặc attestation hợp lệ.
2. Bind subject/action/tenant/resource với request đang thực thi.
3. Kiểm policy revision/digest và facts đáp ứng yêu cầu freshness/consistency.
4. Đảm bảo decision chưa hết hạn và không bị một thay đổi authority liên quan vô hiệu hóa.
5. Enforce mọi obligation bắt buộc như audit, MFA step-up hoặc commit guard.
6. Không tái sử dụng decision cho action/resource/tenant/actor khác.
7. Xem `Permit` là **điều kiện trước khi thực thi**, không phải bằng chứng business commit.

### Deny, NotApplicable và Indeterminate

| PDP effect | Ý nghĩa | PEP cần làm |
| --- | --- | --- |
| `Permit` | Quyền đã được chứng minh theo snapshot/consistency contract | Kiểm obligations và commit guard trước action |
| `Deny` | Có rule/authority xác định không cho phép | Không thực thi |
| `NotApplicable` | Không có policy cấp quyền phù hợp | **Deny by default**, không thực thi |
| `Indeterminate` | Không thể đánh giá đầy đủ: nguồn lỗi, snapshot không nhất quán, evidence thiếu | Không thực thi; lỗi an toàn và observability |

**Fail closed không có nghĩa mọi lỗi đều là 403.** PIP outage có thể trả `503` để client retry hợp lý, nhưng không được fallback sang một cached `Permit` đã hết validity.

## 21. TypeScript: biểu diễn policy evidence và freshness

Ví dụ minh họa dưới đây chỉ xử lý `invoice:approve` trong một tenant và yêu cầu consistency mức cao. Các revision được lấy từ nguồn tin cậy; code chỉ minh họa điểm kết nối, không tự tạo thuật toán distributed transaction.

```ts
type VerifiedActor = {
  principalId: string;
  active: boolean;
  workloadCallerId: string;
  mfaRecent: boolean;
};

type InvoiceFacts = {
  id: string;
  tenantId: string;
  creatorId: string;
  status: "draft" | "submitted" | "approved" | "cancelled";
  amountVnd: bigint;
  version: number;
};

type AuthorityRevision = {
  policyBundleId: "invoice-policy";
  policyRevision: number;
  policyDigest: string;
  membershipRevision: number;
  aclRevision: number;
  tenantRevision: number;
  resourceVersion: number;
};

type Decision =
  | {
      effect: "Permit";
      subjectId: string;
      action: "invoice:approve";
      resourceId: string;
      tenantId: string;
      revision: AuthorityRevision;
      evaluatedAtMs: number;
      expiresAtMs: number;
      obligations: readonly string[];
    }
  | {
      effect: "Deny" | "NotApplicable";
      reason: string;
    }
  | {
      effect: "Indeterminate";
      reason: "POLICY_STALE" | "FACTS_UNAVAILABLE" |
        "INCONSISTENT_SNAPSHOT" | "UNVERIFIED_AUTHORITY";
    };

type TrustedFreshnessRequirement = {
  issuer: "trusted-authz-authority";
  subjectId: string;
  tenantId: string;
  action: "invoice:approve";
  resourceId: string;
  minPolicyRevision: number;
  minMembershipRevision: number;
  expiresAtMs: number;
};

const MAX_DECISION_AGE_MS = 5_000; // Giá trị minh họa, không phải SLA thực.
```

**Lưu ý:** `minMembershipRevision` chỉ ràng buộc một thành phần. Đối với action phụ thuộc ACL/resource/tenant, consistency evaluator phải kiểm thêm các dependency đó, hoặc trả `Indeterminate` nếu không thể tạo snapshot đáng tin.

### Helper kiểm quyết định đã ràng buộc đúng request

```ts
function decisionMatchesRequest(
  d: Decision,
  actor: VerifiedActor,
  invoice: InvoiceFacts,
  trustedNowMs: number
): d is Extract<Decision, { effect: "Permit" }> {
  return d.effect === "Permit" &&
    d.subjectId === actor.principalId &&
    d.action === "invoice:approve" &&
    d.resourceId === invoice.id &&
    d.tenantId === invoice.tenantId &&
    d.revision.resourceVersion === invoice.version &&
    d.evaluatedAtMs <= trustedNowMs &&
    trustedNowMs - d.evaluatedAtMs <= MAX_DECISION_AGE_MS &&
    d.expiresAtMs > trustedNowMs;
}
```

Hàm chỉ kiểm **binding, tuổi quyết định và expiry căn bản**, không tự bảo đảm `policyDigest` đúng, các nguồn facts không bị stale hay revocation race. Giới hạn tuổi 5 giây là ví dụ về TTL, **không chứng minh revoke tức thời**. Hàm **không phải authorization đầy đủ**; kết quả `true` phải kết hợp PDP có nguồn tin cậy và consistency guard theo action.

## 22. TypeScript: handler microservice fail closed

```ts
// Pseudocode. Authn, PDP/PIP, trust validation, repository và
// transaction/consistency service do ứng dụng triển khai.
async function approveInvoiceHandler(req: Request, reply: Reply) {
  const requestId = makeTrustedRequestId();
  const actor: VerifiedActor | null = await authenticateUserAndWorkload(req);
  if (!actor || !actor.active) {
    return reply.status(401).send({
      error: "UNAUTHENTICATED_OR_INACTIVE", requestId
    });
  }

  const invoiceId = parseInvoiceId(req.params.invoiceId);
  if (!invoiceId) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  let invoice: InvoiceFacts | null;
  let requirement: TrustedFreshnessRequirement;
  let decision: Decision;
  try {
    invoice = await invoices.loadFactsByVerifiedGlobalId(invoiceId);
    if (!invoice) {
      return reply.status(404).send({ error: "NOT_FOUND", requestId });
    }

    // Fetch from authority, not a caller-supplied header.
    requirement = await authority.issueRequiredFreshness({
      principalId: actor.principalId,
      tenantId: invoice.tenantId,
      action: "invoice:approve",
      resourceId: invoice.id
    });

    await authority.verifyFreshnessRequirement(requirement);
    decision = await policyDecisionPoint.evaluateConsistently({
      actor,
      action: "invoice:approve",
      resource: invoice,
      minRevision: requirement
    });
  } catch {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  const nowMs = trustedClock.nowMs();
  if (!invoice ||
      requirement.subjectId !== actor.principalId ||
      requirement.tenantId !== invoice.tenantId ||
      requirement.resourceId !== invoice.id ||
      requirement.action !== "invoice:approve" ||
      requirement.expiresAtMs <= nowMs) {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  if (decision.effect !== "Permit") {
    await recordAuthorizationOutcome({
      requestId,
      actorId: actor.principalId,
      tenantId: invoice.tenantId,
      action: "invoice:approve",
      effect: decision.effect,
      outcome: "NOT_EXECUTED"
    });
    return reply.status(decision.effect === "Indeterminate" ? 503 : 403)
      .send({
        error: decision.effect === "Indeterminate"
          ? "AUTHORIZATION_UNAVAILABLE" : "FORBIDDEN",
        requestId
      });
  }

  if (!decisionMatchesRequest(decision, actor, invoice, nowMs) ||
      decision.revision.policyRevision < requirement.minPolicyRevision ||
      decision.revision.membershipRevision <
        requirement.minMembershipRevision ||
      !actor.mfaRecent ||
      !decision.obligations.includes("verify-commit-revision")) {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  // Service must enforce ALL relevant authority/source revisions,
  // tenant/SoD/state and business constraints at commit.
  const outcome = await invoiceCommands.approveWithConsistentGuard({
    actorId: actor.principalId,
    tenantId: invoice.tenantId,
    invoiceId: invoice.id,
    expectedInvoiceVersion: invoice.version,
    revisionEvidence: decision.revision,
    requestId
  });

  if (!outcome.committed) {
    return reply.status(409).send({
      error: "STATE_OR_AUTHORITY_CHANGED", requestId
    });
  }
  return reply.status(200).send({
    data: { id: invoice.id, status: "approved" },
    requestId
  });
}
```

### Vì sao đây mới là pseudocode?

- `authenticateUserAndWorkload` cần validate token issuer/audience/expiry, user/session, mTLS/service identity và on-behalf-of context theo đường gọi. **Membership tenant của invoice phải được PIP/PDP kiểm sau khi tải tenant thật**, không dùng một boolean membership chung để giả định có quyền trong mọi tenant.
- `authority.issueRequiredFreshness` không được trả phiên bản cũ từ cache có thể stale rồi xác nhận “đủ mới”; phải có nguồn có thẩm quyền và consistency phù hợp.
- `evaluateConsistently` phải gộp policy, membership/ACL, tenant, resource state, SoD, hạn mức và deny; đồng bộ version không tự chứng minh người dùng có role phù hợp.
- `decisionMatchesRequest` không xác minh chữ ký/policy digest; sự tin cậy phải được thiết lập bởi kênh và PDP.
- `approveWithConsistentGuard` phải bảo vệ các **authority facts ngoài invoice DB**, không chỉ `expectedInvoiceVersion`.
- Lệnh audit sau Deny cũng cần xử lý lỗi theo policy; transaction và exception từ command phải được map thành response an toàn, không để lỗi biến thành commit thành công.
- Không lấy `revisionEvidence` hoặc `TrustedFreshnessRequirement` do client tự gửi làm authority; nếu truyền cross-service cần xác thực, bind và ngăn replay.

**Nếu một source không thể bảo đảm độ tươi của authority theo policy yêu cầu, trả `Indeterminate` và không approve.** Đó là ý nghĩa của fail closed trong kiến trúc phân tán.

## 23. SQL: giới hạn của transaction guard trong một database

Nếu invoice và membership/permission facts đều nằm trong cùng một database **có thẩm quyền**, hệ thống có thể dùng transaction và lock để ràng buộc state:

```sql
-- PostgreSQL minh họa. Tenant/user IDs tương ứng schema thật.
-- Khóa membership và invoice trong một transaction cùng DB.
BEGIN;

SELECT m.membership_revision
FROM tenant_memberships AS m
WHERE m.tenant_id = :verified_tenant_id
  AND m.principal_id = :verified_actor_id
  AND m.active = TRUE
  AND m.role = 'finance_approver'
  AND m.membership_revision >= :minimum_membership_revision
FOR SHARE;

-- Application PHẢI xác minh SELECT có kết quả, role và các facts
-- cần thiết; nếu không -> ROLLBACK, không chạy UPDATE.
-- Nếu revocation được thực hiện bằng transaction update cùng row
-- và lock protocol phù hợp, hai thao tác sẽ được sắp thứ tự.

UPDATE invoices
SET status = 'approved',
    approved_by = :verified_actor_id,
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'submitted'
  AND creator_id <> :verified_actor_id
  AND version = :expected_invoice_version
RETURNING id, tenant_id, version;

-- Application PHẢI xác minh UPDATE trả chính xác một row.
-- Kiểm amount/limit/MFA/explicit deny tương ứng bằng nguồn
-- đáng tin hoặc bổ sung điều kiện trong cùng consistency model.
-- Ghi audit/outbox cùng transaction nếu action commit.

COMMIT;
```

**Lưu ý quan trọng:** SQL trên là **khung minh họa**, không được copy như transaction production hoàn chỉnh. `FOR SHARE` và `UPDATE` chỉ an toàn trong giới hạn giao thức khóa/transaction của cùng authority DB, và phải xử lý deadlock/retry. Nếu chỉ nhìn `membership_revision >= min` mà không kiểm role/deny/state, có thể vẫn cấp quyền sai.

### Khi membership nằm ở service/DB khác

```text
Identity DB: revoke Bob approver COMMIT
Invoice DB: UPDATE invoice vẫn có thể COMMIT
```

Một transaction `BEGIN/COMMIT` chỉ ở invoice DB **không khóa được membership ở Identity DB**. Để đạt cam kết “không có commit approve sau revoke”, có thể cần:

- Co-locate authority facts liên quan vào một transaction boundary hoặc một authority service có giao thức commit/fencing.
- Dùng revocation barrier/lease có cấp số thế hệ đáng tin và kiểm tại commit.
- Transaction coordinator, conditional authorization service hoặc giao thức phân tán phù hợp.
- Nếu không có các cơ chế này, định nghĩa bounded staleness và chấp nhận/từ chối action theo mức rủi ro.

**Không tuyên bố strong consistency chỉ vì có một trường `expectedAuthzRevision` trong request mà service không thực sự kiểm bằng nguồn đáng tin ở commit.**

## 24. Chính sách cho các đường service-to-service và on-behalf-of

Một request có thể đi:

```text
User Bob (session)
  -> Gateway
  -> Invoice Service
  -> Document Service
  -> Storage Service
```

Mỗi hop cần phân biệt:

- **Workload caller:** service nào đang gọi service nào?
- **End-user principal:** Bob, Alice hay một service-only action?
- **Effective actor:** Bob tự thực hiện hay service đại diện thay người khác?
- **Action:** invoice:approve, document:read, storage:download là các action khác nhau.
- **Tenant/resource:** đúng resource thật, không lấy scope từ header chưa kiểm.
- **Delegation/audience:** token/service capability chỉ được dùng ở đích và trong quyền hạn đã cấp.

### Không truyền `X-User-Is-Admin=true` như authority

Header do service trước thêm vào có thể hữu ích cho tracing, nhưng chỉ đáng tin khi được bảo vệ bởi mutual authentication, gateway trust contract và policy binding phù hợp. **Ngay cả header được ký cũng không tự chứng minh action mới được phép**; service đích phải kiểm resource/action/tenant và freshness theo policy của mình.

### Chặn confused deputy

Storage service có thể đọc toàn bộ object storage. Nếu invoice-service nhờ nó lấy `org_b/private.csv` nhưng actor Bob chỉ có quyền trên invoice A, storage service không được lấy **đặc quyền kỹ thuật của chính mình** để thay cho business authorization. Cần resource-bound capability, on-behalf-of context hoặc authorization check ở service đích.

## 25. Worker, queue và consistency ngoài vòng đời HTTP

```mermaid
sequenceDiagram
  participant U as Bob
  participant A as Invoice API
  participant Q as Queue
  participant I as Identity Authority
  participant W as Approval Worker
  participant D as Invoice DB
  U->>A: POST approve invoice_a7
  A->>Q: Enqueue ApproveInvoiceCommand
  I->>I: Revoke Bob approver (rev 81)
  Q->>W: Deliver command
  W->>I: Fresh authority check (rev >= 81)
  I-->>W: Bob no longer approver
  W-->>Q: Reject/terminal audit, no business commit
  Note over D: invoice remains submitted
```

Đối với **command** muốn thực hiện action mới, bài này chọn **current-time authorization tại commit**. Một `202 Accepted` khi enqueue không tạo quyền approve vĩnh viễn. Worker phải:

1. Xác minh workload identity, broker ACL, command schema và provenance.
2. Bind actor, tenant, action, resource tới nguồn có thẩm quyền.
3. Xác minh quyền hiện hành theo freshness requirement tương ứng.
4. Kiểm state/SoD/amount và transaction guard ở commit.
5. Audit Deny/Indeterminate/Committed chính xác; không tạo outbox success nếu rollback.

### Khác với domain event đã commit

`InvoiceApproved` phát từ outbox sau commit là **sự thật lịch sử**. Reporting consumer không nên tự “xóa” event lịch sử vì Bob mất role sau commit, nhưng phải xác minh event provenance/commit và quyền **downstream** để đọc/gửi nội dung. Đây là khác biệt giữa **re-evaluate command** và **verify committed event**.

### Replay/DLQ không reset quyền

Redrive command cũ sau nhiều giờ không được dùng `Permit` stale. Nếu dùng capability snapshot theo policy riêng, phải kiểm chữ ký, audience, action, resource, tenant, expiry và revocation semantics; không cho DLQ operator sửa `authorized=true` để bypass.

## 26. Rollout policy: canary, two-phase activation và mixed-version

Một thay đổi policy `v42→v43` bổ sung rule deny cho một action nhạy cảm. Nếu deploy dần:

```text
Region A gateway: v43
Region A service: v42
Region B service: v43
Background worker: v42
```

Hệ thống có **policy skew**. Một luồng request có thể bị deny ở region A nhưng vẫn permit qua đường worker/region khác. Giảm rủi ro bằng các bước:

1. **Build:** policy bundle bất biến, test schema, compatibility và semantics.
2. **Sign:** ký manifest/bundle bằng authority đáng tin; ghi digest/revision.
3. **Stage:** phân phối bundle mà chưa active; mỗi evaluator validate.
4. **Observe readiness:** thu ack/watermark, phát hiện instance thiếu bundle hoặc rule engine không tương thích.
5. **Activate/fence:** cập nhật minimum accepted revision cho các PEP/action bắt buộc theo consistency model.
6. **Monitor:** metrics version skew, stale decisions, errors, latency và deny/permit divergence.
7. **Rollback an toàn:** phát hành revision **mới** có policy được phê duyệt; không âm thầm hạ minimum fence.

### Two-phase activation không tự tạo distributed atomicity

Nếu một hệ thống chỉ gửi “prepare” rồi “activate” qua event bus, một replica có thể mất mạng giữa hai bước. Một giao thức chặt chẽ cần định nghĩa quorum/ack, failure behavior, mandatory PEP readiness và barrier trước khi mở traffic nhạy cảm. Nếu không chứng minh đủ, **không gọi nó là atomic global activation**.

### Canary không được nới quyền nguy hiểm một cách vô ý

Một canary policy mới làm rộng quyền có thể tạo `Permit` cho user ở một phần traffic trước khi policy ổn định. Cần review thay đổi semantic, tenant scoping, test explicit deny và kế hoạch rollback. Với thay đổi thu hẹp quyền khẩn cấp, ưu tiên bảo đảm các PEP bắt buộc không còn chạy policy cũ trước khi coi revoke hoàn tất.

## 27. TypeScript: nhận policy bundle theo revision và kích hoạt nguyên tử

```ts
type PolicyManifest = {
  bundleId: "invoice-policy";
  revision: number;
  digest: string;
  schemaVersion: number;
  requiredEvaluatorVersion: number;
  tenantScope: readonly string[];
};

type SignedPolicyBundle = {
  manifest: PolicyManifest;
  payload: Uint8Array;
  signature: Uint8Array;
};

async function receivePolicyBundle(bundle: SignedPolicyBundle) {
  // verifySignature phải xác minh cả manifest canonical và payload,
  // đúng issuer/key và digest. Không chỉ so một string "signed=true".
  await trustedPublisherVerifier.verifySignatureAndDigest(bundle);

  if (bundle.manifest.bundleId !== "invoice-policy" ||
      !Number.isSafeInteger(bundle.manifest.revision) ||
      bundle.manifest.revision < 0 ||
      !supportedSchema(bundle.manifest.schemaVersion) ||
      !supportsEvaluator(bundle.manifest.requiredEvaluatorVersion)) {
    throw new InvalidPolicyBundle("INCOMPATIBLE_BUNDLE");
  }

  const compiled = await policyCompiler.compileAndValidate(bundle.payload);
  const active = await localPolicyStore.readActiveManifest();

  if (active) {
    if (bundle.manifest.revision < active.revision) {
      throw new InvalidPolicyBundle("POLICY_DOWNGRADE");
    }
    if (bundle.manifest.revision === active.revision) {
      if (bundle.manifest.digest !== active.digest) {
        throw new InvalidPolicyBundle("REVISION_DIGEST_CONFLICT");
      }
      return; // Duplicate delivery cùng version/digest.
    }
  }

  // Stage complete bundle then atomically switch active pointer.
  // Compare-and-swap must prevent another concurrent update winning.
  await localPolicyStore.stageAndActivateWithCas({
    expectedActiveRevision: active?.revision ?? null,
    manifest: bundle.manifest,
    compiled
  });
  await policyReadiness.reportApplied(bundle.manifest.revision);
}
```

**Giới hạn minh họa:** code trên chưa tự xử lý gap detection, min-required revision, certificate/key rotation, tenant-specific policies, pending policy migration và distributed activation barrier. `reportApplied` chỉ nói instance này đã apply; nó **không chứng minh tất cả instance** đã apply. Nếu `stageAndActivateWithCas` thất bại vì concurrent update, phải đọc lại state và quyết định hợp lệ, không ghi đè.

### Có được bỏ qua revision?

Nếu bundle là **full snapshot độc lập** (mỗi revision chứa toàn bộ policy), instance có thể nạp bản v43 thay v41 sau khi validate, với điều kiện source guarantee và migration cho phép. Nếu update là **delta**, không được bỏ qua rev42 rồi áp delta43 trực tiếp. Phải gap detect/resync full snapshot. Đây là quyết định của **distribution contract**, không phải quy tắc chung cho mọi policy stream.

## 28. Failover, network partition và policy source outage

Khi policy/PIP không sẵn sàng, có vài lựa chọn:

| Chiến lược | Hành vi | Lưu ý |
| --- | --- | --- |
| **Fail closed** | Không thực thi action nhạy cảm khi thiếu evidence | Giảm availability nhưng bảo vệ quyền |
| **Trusted short-lived capability** | Thực hiện trong action/resource/audience/TTL/authority constraints | Cần policy revoke/snapshot rõ, không mở rộng |
| **Bounded stale allow** | Tạm tin `Permit` trong cửa sổ được quy định | Chỉ nếu threat model và SLA cho phép; đo stale window |
| **Read-only degraded mode** | Chặn mutation, chỉ cho các read đủ điều kiện | Read cũng có thể lộ private data; phải kiểm rủi ro |
| **Deny all** | Mọi request sensitive bị chặn khi authority outage | An toàn nhưng tác động vận hành |

Một số lỗi cần tránh:

- “PDP timeout nên để service admin chạy luôn”.
- “Policy mới không tải được thì tự dùng policy cũ mãi”.
- “Permission service down thì cho tất cả user authenticated truy cập”.
- “Policy bundle v43 compile lỗi nên fallback v42 dù fence yêu cầu v43”.
- “ACL source lỗi nên cho owner theo ownerId từ request”.

**Một fallback an toàn** có thể là trả `503 AUTHORIZATION_UNAVAILABLE`; không dùng lỗi hạ tầng làm lý do cấp thêm quyền.

### Circuit breaker và bulkhead

Circuit breaker giúp tránh làm nghẹt PDP nhưng phải giữ semantics: breaker **open** không có nghĩa `Permit`. Với policy có strong freshness, nếu không kết nối được nguồn authority thì PEP không thực thi action. Bulkhead và rate limit giúp cô lập outage, không thay authorization.

## 29. Phát hiện policy skew và đo độ nhất quán

Các chỉ số có ích:

| Metric | Câu hỏi |
| --- | --- |
| `policy_active_revision{service,region,tenant}` | Mỗi instance đang chạy policy revision nào? |
| `policy_required_revision{action,tenant}` | Minimum fence là gì? |
| `permission_snapshot_age_ms` | Facts được dùng đã cũ bao lâu? |
| `membership_revision_lag` | Replica đang tụt bao nhiêu revision? |
| `revocation_propagation_latency_ms` | Từ authority commit đến PEP applied/guarded mất bao lâu? |
| `authz_decision_by_effect` | Tỷ lệ Permit/Deny/Indeterminate thay đổi ra sao? |
| `authz_inconsistent_snapshot_count` | Bao nhiêu request không ghép được evidence nhất quán? |
| `policy_bundle_signature_failure_count` | Có bundle/issuer/tính toàn vẹn sai không? |
| `authz_cache_stale_hit_count` | Có cache entry không đạt minimum revision không? |
| `commit_guard_conflict_count` | Bao nhiêu action bị chặn vì authority/state đổi? |

**Metrics không thay enforcement**. Một dashboard “lag=0” từ một subscriber không chứng minh mọi instance đã cập nhật. Cần coverage đầy đủ, readiness của các PEP bắt buộc và test lỗi. Alerts nên phát khi một instance phục vụ action nhạy cảm với policy/facts dưới minimum, chứ không chỉ khi toàn hệ thống đã lỗi.

### Canary decision comparison

Có thể chạy evaluator v42/v43 ở chế độ shadow với cùng snapshot/test input và so các divergence:

```text
Request test:
  subject Bob@org_a
  action invoice:approve
  resource invoice_a7

PDP v42: Permit
PDP v43: Deny (new fraud rule)

Expected: divergence đã review/giải thích;
  production PEP chỉ thực thi policy active được phê duyệt.
```

Shadow evaluation **không được tạo side effect**, không được log full PII/token, và không được để một kết quả shadow Permit ghi đè quyết định Deny của policy active.

## 30. Audit theo revision: bằng chứng quyết định đã dùng cái gì

Một audit record minh họa:

```json
{
  "requestId": "req_901",
  "decisionId": "dec_881",
  "subjectId": "user_bob",
  "workloadId": "invoice-service",
  "tenantId": "org_a",
  "resourceType": "invoice",
  "resourceId": "invoice_a7",
  "action": "invoice:approve",
  "policy": {
    "bundleId": "invoice-policy",
    "revision": 42,
    "digest": "sha256:trusted-bundle-digest"
  },
  "evidence": {
    "membershipRevision": 81,
    "aclRevision": 103,
    "tenantRevision": 26,
    "invoiceVersion": 18
  },
  "decisionEffect": "Permit",
  "decisionAt": "2026-11-28T09:01:40Z",
  "enforcementOutcome": "COMMITTED",
  "commitAt": "2026-11-28T09:01:41Z"
}
```

Một audit log tốt có thể trả lời:

1. Actor và workload thật nào đã thực hiện?
2. Request ở tenant/action/resource nào?
3. PEP/PDP áp policy revision/digest nào?
4. Facts từ nguồn nào, revision nào, đủ mới theo yêu cầu nào?
5. Decision `Permit/Deny/Indeterminate` là gì?
6. Business action có **commit thật** hay bị rollback?
7. Revoke/policy activation xảy ra trước hay sau commit?

**Decision Permit không bằng business outcome COMMITTED.** Nếu transaction rollback, audit phải ghi outcome rollback/conflict. Với hoạt động nhạy cảm, cân nhắc transactional outbox, append-only audit hoặc tamper-evident storage và phân quyền xem/xóa log riêng.

Không log access token, secret, raw policy context chứa PII không cần thiết, dữ liệu invoice đầy đủ hoặc nội dung ACL nhạy cảm vào hệ thống log chung.

## 31. Kiểm thử consistency phải đo sự kiện và side effect, không chỉ HTTP code

Kiểm thử cần dữ liệu giả và môi trường được phép. Đặc biệt phải có **positive control**: khi policy/facts hợp lệ và không có lỗi mạng, Bob được approve invoice đúng quyền. Nếu tất cả request đều bị `403` vì fixture lỗi, negative tests vẫn có thể pass giả.

### Một vòng kiểm thử revoke thực tế

1. Seed Bob approver@org_a; invoice `submitted`; MFA hợp lệ.
2. Gửi request hợp lệ, xác minh `Permit` và commit (fixture độc lập).
3. Reset invoice, thu hồi role Bob và ghi **revocation commit revision**.
4. Cố ý delay/drop/reorder event tới service/worker replica.
5. Gửi request mới đến **từng instance/region/đường API**.
6. Xác minh outcome theo revocation SLA/consistency contract, không dựa vào điều kiện UI ẩn nút.
7. Đọc DB, outbox, queue, job và audit để xác nhận **không side effect trái quyền**.
8. Khôi phục network, xác minh replica hội tụ, không quay lùi revision khi event cũ đến.

Không dùng `sleep(5000)` tùy ý làm bằng chứng mạnh. Nếu thử bounded staleness, cần đo mốc commit authoritative, watermark per PEP và thời gian thực thi bằng đồng hồ/trace đáng tin, tránh false pass/fail do clock skew.

## 32. TypeScript integration tests cho stale allow và revision fence

Các ví dụ sau là **giả mã test suite**; fixture cần có khả năng kiểm soát PIP replica, clock và commit guard. Test tuyệt đối không dựa vào frontend.

```ts
test("stale membership replica cannot approve after revocation", async () => {
  await fixture.resetInvoice("org_a", "invoice_a7", "submitted");
  await fixture.setRole("user_bob", "org_a", "finance_approver");
  await fixture.makeMfaRecent("user_bob");

  const before = await fixture.readInvoice("org_a", "invoice_a7");
  const outboxBefore = await fixture.countOutbox(
    "org_a", "invoice_a7", "InvoiceApproved"
  );
  const revoked = await fixture.revokeRoleAuthoritatively({
    principalId: "user_bob",
    tenantId: "org_a",
    role: "finance_approver"
  });
  expect(revoked.committed).toBe(true);

  await fixture.delayReplicaAtRevision(
    "invoice-service-replica-b", revoked.revision - 1
  );
  const response = await api.postViaReplica(
    "invoice-service-replica-b",
    "/tenants/org_a/invoices/invoice_a7/approve",
    {},
    { as: "user_bob" }
  );
  expect([403, 409, 503]).toContain(response.status);

  expect(await fixture.readInvoice("org_a", "invoice_a7"))
    .toEqual(before);
  expect(await fixture.countOutbox(
    "org_a", "invoice_a7", "InvoiceApproved"
  )).toBe(outboxBefore);
});
```

Test trên **giả định** chính sách revoke có hiệu lực đối với request mới sau authoritative commit, dù replica stale. Nếu hệ thống chỉ cam kết bounded-staleness, test phải dùng SLA tương ứng và đánh giá policy đã chọn; không tự gọi một implementation eventual là strong.

### Test policy bundle skew

```ts
test("policy below minimum revision does not Permit sensitive action",
  async () => {
    await fixture.activateRequiredPolicyRevision({
      bundleId: "invoice-policy",
      minimumRevision: 43
    });
    await fixture.pinReplicaPolicy("invoice-service-replica-b", 42);
    const before = await fixture.readInvoice("org_a", "invoice_a7");

    const response = await api.postViaReplica(
      "invoice-service-replica-b",
      "/tenants/org_a/invoices/invoice_a7/approve",
      {},
      { as: "user_bob" }
    );
    expect([409, 503]).toContain(response.status);
    expect(await fixture.readInvoice("org_a", "invoice_a7"))
      .toEqual(before);
  }
);
```

`409` có thể được dùng cho lỗi revision/commit conflict theo contract; `503` phù hợp khi authority/PDP không sẵn sàng. Không ép một status code bất biến giữa mọi hệ thống, nhưng **không bao giờ dùng policy v42 dưới fence v43 để commit**.

### Test rollback và event out-of-order

```ts
test("older policy event cannot downgrade active revision", async () => {
  await fixture.activatePolicyBundle("invoice-policy", 43);
  await fixture.deliverPolicyEvent("invoice-service", 42);
  expect(await fixture.activePolicyRevision("invoice-service"))
    .toBe(43);
});

test("missed revocation delta triggers authoritative resync", async () => {
  await fixture.setMembershipReplicaRevision("invoice-service", 80);
  await fixture.deliverMembershipEvent({
    tenantId: "org_a",
    principalId: "user_bob",
    revision: 82,
    type: "MembershipChanged"
  });
  expect(await fixture.membershipReplicaReadiness("invoice-service"))
    .toBe("RESYNC_REQUIRED");
});
```

Ví dụ `80→82` giả định **contiguous per-entity counter** trong fixture. Nếu nguồn dùng global offset, event revision gaps có thể liên quan đến entity khác; test cần mô hình sequence chính xác thay vì tự kết luận missing per-principal delta.

## 33. Property-based và metamorphic tests

Với một authority oracle độc lập trên snapshot đã xác định, có thể kiểm:

```text
Given subject S, action A, resource R, tenant T
and authoritative policy+facts snapshot F:

Permit from PEP is allowed only if:
  authenticated actor/workload binding valid
  AND authoritative evaluator(F,S,A,R,T) == Permit
  AND freshness/consistency requirements satisfied
  AND no applicable explicit deny/failed obligation
  AND commit guard still valid for mutation.
```

Oracle **không nên chỉ gọi lại chính evaluator đang test** rồi coi kết quả giống nhau là đúng. Dùng mô hình kỳ vọng độc lập từ fixtures/policy specification.

### Các phép biến hình đáng thử

1. Thu hồi một grant cần thiết; mọi path phụ thuộc grant đó không được mở rộng quyền.
2. Thêm explicit deny; không có stale allow vượt qua deny theo SLA.
3. Đổi role ở tenant B; không tạo quyền mới trên resource A.
4. Đổi action từ `read` sang `approve`; không tái sử dụng một cached decision.
5. Đổi owner/status/resourceVersion; không commit với evidence object cũ.
6. Delay event invalidate; PEP nhạy cảm phải dùng fence/online check hoặc Indeterminate.
7. Reorder policy events; active revision không tự lùi.
8. Duplicate events; policy/facts không bị áp hai lần sai.
9. Partition một PDP; service không fail-open.
10. Restart replica từ snapshot cũ; readiness phải đợi catch-up/resync trước high-risk Permit.
11. Cache key thay principal/tenant/context; không có cross-user/cross-tenant hit.
12. Worker execute sau revoke; không tin `Permit` ở enqueue nếu current-time semantics.

## 34. Ma trận kiểm thử Distributed policy consistency

| # | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Tất cả service cùng policy/facts, Bob hợp lệ | Positive Permit và commit đúng |
| 2 | Bob thiếu role ở tenant A | Deny, không side effect |
| 3 | Lan approver@B gọi invoice A | Không dùng role tenant B |
| 4 | Gateway policy v43, service v42 dưới required v43 | Service không Permit |
| 5 | Gateway v42, service v43 | Service enforce v43, không downgrade |
| 6 | Worker v42, policy fence v43 | Chặn/Indeterminate trước side effect |
| 7 | Policy bundle v43 signature invalid | Không activate |
| 8 | Digest payload không khớp manifest | Không activate |
| 9 | Cùng revision nhưng digest khác | Reject conflict, alert |
| 10 | Bundle yêu cầu evaluator không tương thích | Không activate |
| 11 | Delta rev43 đến khi thiếu rev42 | Gap/resync, không apply bừa |
| 12 | Full snapshot rev43 sau rev41 | Theo contract full snapshot, validate trước activate |
| 13 | Event rev42 đến sau rev43 | Không tự rollback |
| 14 | Policy rollback được phê duyệt | Phát revision mới có audit |
| 15 | Partial bundle giữa lúc compile | Không tạo mixed-version evaluation |
| 16 | Instance restart từ policy cũ | Readiness/fence chặn action nhạy cảm |
| 17 | Region A active v43, B chưa active | Phát hiện skew; mandatory PEP không dùng v42 trái fence |
| 18 | Membership revoke commit rev81, cache v80 | Không stale approve theo guarantee |
| 19 | Cache `Permit` của Bob@A dùng cho Bob@B | Không cross-tenant hit |
| 20 | Cache `read` dùng cho `approve` | Không action confusion |
| 21 | ACL resource đổi, policy version không đổi | Decision re-evaluate ACL/freshness |
| 22 | Tenant suspended sau khi cache Permit | Không tiếp tục Permit trái policy |
| 23 | SoD creator thay đổi, invoice version đổi | Guard kiểm current resource facts |
| 24 | Approval limit giảm sau check | Không commit vượt hạn mức |
| 25 | MFA/session assurance hết hạn | Không tái dùng Permit cũ |
| 26 | PDP timeout | Indeterminate/fail closed |
| 27 | Identity/PIP replica timeout | Không tự cấp quyền |
| 28 | Broker invalidate event bị mất | Fence/TTL/resync theo SLA |
| 29 | Broker gửi invalidate lặp | Idempotent |
| 30 | Invalidation sự kiện tới sai thứ tự | Không quay authority về bản cũ |
| 31 | Subscription bị partition | Chặn high-risk Permit khi không chứng minh freshness |
| 32 | Event signature/provenance không hợp lệ | Reject/quarantine |
| 33 | Policy revision từ tenant B tự gửi cho A | Không được áp vào authority A |
| 34 | Consistency token do client tự khai | Không xem là authority |
| 35 | Token có issuer thật nhưng sai audience | Reject |
| 36 | Token đúng chữ ký, sai action/resource | Reject |
| 37 | Token expired | Không dùng |
| 38 | Token min membership rev đạt, ACL stale | Không Permit chỉ nhờ một thành phần |
| 39 | Hai PIP đọc hai snapshot không tương thích | Indeterminate hoặc consistent snapshot |
| 40 | Role revoke giữa check và invoice commit | Transaction/coordination guard theo SLA |
| 41 | Invoice state đổi giữa check và commit | Conditional UPDATE/rollback |
| 42 | DB commit trước khi outbox event ghi | Test atomicity; không mất event |
| 43 | PDP Permit nhưng DB rollback | Audit không ghi COMMITTED |
| 44 | Actor có quyền ở gateway nhưng service thiếu object ACL | Service Deny |
| 45 | Internal gRPC bypass gateway | Service PEP vẫn enforce |
| 46 | Worker dùng service token admin làm quyền của Bob | Confused deputy bị chặn |
| 47 | Command queue xử lý sau revoke | Reauthorize tại commit theo policy |
| 48 | Domain event đã commit, actor mất role sau đó | Không viết lại lịch sử; downstream policy riêng |
| 49 | Export download dùng cached session cũ | Kiểm recipient/resource/expiry/revoke |
| 50 | Notification gửi private field cho recipient không có quyền | Không phát field trái quyền |
| 51 | Sidecar v43 nhưng identity facts v80 | Không coi policy fresh là đủ |
| 52 | Response cache chứa private document của user khác | Không phục vụ sai principal |
| 53 | Shadow policy Permit, active Deny | Active Deny được enforce |
| 54 | Canary policy mở rộng sai tenant | Không cho áp rộng ngoài scope |
| 55 | Service crash sau stage, trước activate | Restart chỉ active bundle hoàn chỉnh |
| 56 | Activation ACK của một replica thiếu | Readiness/barrier theo contract |
| 57 | Admin đọc lại quyền vừa revoke | Read-your-writes tại authority |
| 58 | Request kế tiếp đi replica cũ sau thấy rev81 | Monotonic/fence không cho dùng rev80 |
| 59 | Bounded stale TTL vượt SLA công bố | Test FAIL, alert |
| 60 | Không đo được age/clock skew | Không khẳng định bounded staleness |
| 61 | Authz Deny nhưng outbox event đã phát | Test FAIL vì side effect |
| 62 | Authz Deny nhưng invoice đã `approved` | Test FAIL vì business mutation |
| 63 | Resource ID giống nhau ở hai tenant | Composite scope, không rò B |
| 64 | Policy update thiếu explicit deny rule trong replica | Không Permit trái deny |
| 65 | Permission data đồng bộ nhưng action naming khác service | Contract test phải phát hiện |
| 66 | PIP outage nhưng UI vẫn hiện nút cũ | Server vẫn fail closed |
| 67 | Revoke trong khi server stream private data | Boundary streaming/contract phải rõ |
| 68 | DLQ command redrive dùng quyền cũ | Không bypass current-time policy |

### Các lớp test cần kết hợp

- **Policy unit tests:** semantics action, explicit deny, role, ACL, ABAC, SoD.
- **Contract tests:** cùng subject/action/resource/context giữa gateway/service/worker.
- **Integration tests:** API + PDP/PIP + database + outbox/queue.
- **Fault-injection tests:** delay, drop, reorder, partition, restart, stale cache, old bundle.
- **Concurrency tests:** revoke, owner/role/state đổi ngay giữa evaluation và commit.
- **Multi-region tests:** canary, failover, required revision, rollback.
- **Audit tests:** revision/digest/evidence và decision/outcome chính xác.

## 35. Bài tập tình huống có lời giải

### Tình huống A — Bundle mới, role cũ

Gateway và invoice-service đều chạy policy v43. Membership cache trong invoice-service vẫn giữ Bob là approver rev80, trong khi Identity DB đã commit revoke rev81. Service approve invoice. Có thể khẳng định policy đã nhất quán vì cả hai service chạy v43 không?

**Đáp án:** Không. **Policy definition consistency** không đồng nghĩa **authorization facts freshness**. Phải kiểm membership đủ mới, dùng authority fence/online check hoặc Indeterminate theo SLA; commit guard cần bảo vệ role thu hồi.

### Tình huống B — TTL cache 60 giây

Team nói “revoke tức thời” nhưng PEP cache `Permit` trong 60 giây, không invalidation và vẫn xử lý mutation. Cam kết có đúng không?

**Đáp án:** Không. Hệ thống có cửa sổ stale allow; còn phải tính in-flight request và commit race. Muốn revoke tức thời theo mốc commit cần cơ chế fence/coordination thực tế, không chỉ TTL.

### Tình huống C — Gateway Deny đã đủ?

Gateway đã check role nên developer bỏ object authorization khỏi invoice-service. Một internal worker gọi trực tiếp invoice-service bằng service credential rộng và approve invoice B. Vấn đề gì?

**Đáp án:** Gateway không bao phủ internal path. Invoice-service phải kiểm action, resource/tenant thật, workload và actor gốc/delegation, áp least privilege và commit guard. Đây cũng có thể là confused deputy.

### Tình huống D — Event revoke đến sai thứ tự

Sidecar nhận rev82 trước rev81, rồi áp rev81 và ghi đè state mới. Có an toàn không?

**Đáp án:** Không. Phải quản lý ordering theo namespace có thẩm quyền, idempotency, gap detection và full resync khi cần; không tự hạ active revision.

### Tình huống E — Minimum revision trong header

Client gửi `X-Min-Policy-Revision: 99` và `X-Role: admin`. Service tin header để cho phép, trong khi authority mới nhất chỉ là v43. Cần sửa gì?

**Đáp án:** Header tự khai không cấp quyền. Bằng chứng freshness cần issuer/trust binding và policy semantics; ngay cả một signed minimum revision token cũng **không phải Permit**. Phải validate actor/action/resource/tenant và PDP decision.

### Tình huống F — Hai database độc lập

Identity DB commit revoke Bob, invoice DB commit approve theo policy snapshot trước revoke. Developer nói đã có transaction ở invoice DB nên không có race. Đúng không?

**Đáp án:** Sai. Invoice transaction không lock authority record ở database khác. Cần coordination/fencing/transaction boundary hoặc công bố bounded consistency; nếu nguồn quyền không đủ mới cho action nhạy cảm, không commit.

### Tình huống G — Canary policy deny mới

Policy v44 thêm deny cho invoice thuộc classification restricted. Region A dùng v44, region B dùng v43 và còn cho approve. Điều gì cần có?

**Đáp án:** Policy rollout/fence phải được định nghĩa để mandatory PEP của action nhạy cảm không dùng v43 sau mốc activation yêu cầu v44. Cần signed bundle, version reporting, compatibility và rollback dưới revision mới; không dựa vào canary route ngẫu nhiên.

### Tình huống H — Worker xử lý muộn

Bob enqueue approve lúc còn role, sau đó bị revoke trước worker execute. Worker dùng `Permit` tại enqueue. Có hợp lệ theo bài này không?

**Đáp án:** Không. Ví dụ chọn **current-time authorization tại commit**. Worker phải reauthorize và guard state/role. Snapshot capability semantics có thể tồn tại trong sản phẩm khác, nhưng phải có issuance, scope, expiry và revoke policy tường minh.

### Tình huống I — Domain event lịch sử

Bob approve hợp lệ, DB commit và outbox phát `InvoiceApproved`. Sau đó Bob mất role, reporting consumer nhận event. Consumer có nên bỏ event vì role Bob hiện không còn?

**Đáp án:** Không chỉ vì role đã bị revoke **sau khi action hợp lệ commit**. Consumer xác minh provenance/commit evidence và ghi nhận sự thật lịch sử. Nhưng nếu consumer sẽ gửi private invoice cho recipient, đó là hành động mới cần policy riêng.

### Tình huống J — Cache Permit của tenant khác

Bob có admin@org_a và viewer@org_b. Cache key chỉ gồm userId + action, không có tenant/resource. API org_b dùng Permit từ org_a. Cần sửa gì?

**Đáp án:** Decision cache phải scope theo principal/tenant/action/resource và các policy inputs/revisions quan trọng. Không được tái sử dụng quyền tenant A cho B; test cross-tenant cần kiểm DB/output không rò.

## 36. Checklist triển khai Distributed policy consistency

- [ ] Đã phân biệt policy definition, membership/ACL facts, decision cache và resource/business state?
- [ ] Có xác định source of truth cho policy và từng loại permission fact?
- [ ] Mọi action có permission vocabulary/combining rule thống nhất giữa service?
- [ ] PEP tại từng boundary (gateway, service, gRPC, worker, export, download), không chỉ UI/gateway?
- [ ] Subject/workload/effective actor được xác thực và bind đúng tenant/resource/action?
- [ ] Revoke semantics/SLA được mô tả rõ cho request mới, request in-flight và async job?
- [ ] Stale allow không vượt mức chấp nhận; high-risk action fail closed khi không xác minh freshness?
- [ ] Central PDP hoặc sidecar thực sự dùng PIP facts đủ mới, không chỉ policy bundle mới?
- [ ] Policy bundle immutable, signed, digest, revision, evaluator compatibility và tenant scope?
- [ ] Stage/validate/atomic activation; không mixed-version evaluation?
- [ ] Có minimum accepted revision/fence cho action cần đồng bộ mạnh và readiness per mandatory PEP?
- [ ] Rollback là revision mới được phê duyệt, không downgrade tự phát?
- [ ] Membership/ACL/tenant/resource revisions có namespace và semantics đúng?
- [ ] Consistency token được bảo vệ, bind actor/action/resource/tenant/audience và **không coi là Permit**?
- [ ] Permission events có outbox, sequence/gap detection, duplicate/reorder handling và resync?
- [ ] Cache decision được scope đầy đủ, TTL/invalidation phù hợp revoke và context expiry?
- [ ] Không fail-open khi PDP/PIP/network outage, cache miss hoặc bundle compile lỗi?
- [ ] Commit guard thực sự bảo vệ authority/state cần thiết, kể cả khi nằm ở DB/service khác?
- [ ] Workload credential và OBO/delegation không tạo confused deputy?
- [ ] Async command tái kiểm quyền theo policy; domain event đã commit được xử lý theo provenance riêng?
- [ ] Có metric policy skew, revision lag, decision freshness, fence violation và commit guard conflict?
- [ ] Audit có policy revision/digest, authority revisions, actor, tenant, effect và committed outcome?
- [ ] Test positive/negative qua từng replica, region, endpoint và worker?
- [ ] Fault injection delay/drop/reorder/partition/restart/rollback, không chỉ unit test?
- [ ] Khi Deny/Indeterminate, đã assert **không DB mutation, outbox, queue, email, export hoặc side effect trái quyền**?

## 37. Kết luận

**Distributed policy consistency** không chỉ là “đưa cùng một file policy tới mọi microservice”. Quyết định phân quyền còn phụ thuộc vào **membership/role, grant/ACL, tenant, resource, session assurance và trạng thái nghiệp vụ**. Nếu các thành phần dùng bản sao khác thời điểm, chúng có thể phát sinh **stale allow**, policy skew, sai tenant hoặc mutation xảy ra sau revoke.

Để triển khai an toàn, hệ thống cần **source of truth có thẩm quyền, policy revision/digest, distribution và activation có kiểm soát, freshness requirements, decision cache đúng scope, event/outbox/invalidation, PEP ở từng service, commit-time guards và audit evidence**. Mức consistency cần được chọn theo rủi ro và **cam kết revocation rõ ràng**; khi không thể chứng minh đủ quyền cho action nhạy cảm, phải **deny by default/fail closed**, không chuyển lỗi phân tán thành `Permit`.

Kết hợp **RBAC, ABAC, quyền cấp đối tượng, tenant isolation, least privilege, SoD, kiểm thử fault injection và no-side-effect** giúp authorization vừa có thể mở rộng theo microservices vừa giữ được ranh giới bảo mật khi policy và dữ liệu quyền thay đổi liên tục.

