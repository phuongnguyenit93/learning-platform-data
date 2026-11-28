# Authorization service HA: duy trì phân quyền đúng khi hệ thống gặp sự cố

Một hệ thống nhiều tenant có API Gateway hoạt động tốt, các service nghiệp vụ vẫn chạy, nhưng dịch vụ ra quyết định phân quyền (PDP) không phản hồi. Người dùng có token hợp lệ thử sửa tài liệu. Nếu API chọn “PDP lỗi thì cho qua để giữ uptime”, người dùng có thể sửa tài liệu không thuộc quyền sở hữu hoặc thuộc tenant khác. Ngược lại, nếu mọi request đều phụ thuộc một PDP đơn lẻ, chỉ một sự cố cũng có thể làm toàn bộ ứng dụng không sử dụng được.

**Authorization service HA (High Availability)** là thiết kế giúp năng lực **đánh giá và cưỡng chế quyết định cấp quyền** tiếp tục hoạt động khi một thành phần hoặc vùng hạ tầng bị lỗi, **mà không biến sự cố thành cấp quyền trái phép**.

Bài thuộc chương **Availability** trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Người học sẽ kết hợp mô hình **subject–action–resource–context**, RBAC/ABAC, quyền theo đối tượng và tenant, kiểm soát tại server, quản lý policy, kiểm toán và kiểm thử các đường vượt quyền. Trọng tâm của HA không chỉ là tăng số replica, mà còn là xử lý đúng khi PDP, PIP, policy bundle, mạng, cache hoặc nguồn danh tính không sẵn sàng.

## 1. Tính sẵn sàng của dịch vụ phân quyền thực sự nghĩa là gì?

Một request cần được xác thực, nhận diện hành động và tài nguyên, có đủ thuộc tính đáng tin, được PDP đánh giá và được PEP cưỡng chế tại nơi truy cập dữ liệu.

| Thành phần | Trách nhiệm | Ví dụ lỗi ảnh hưởng HA |
|---|---|---|
| **PEP** (Policy Enforcement Point) | Chặn/thực thi quyết định trên API, service, worker hoặc repository | Service bỏ qua check khi PDP timeout |
| **PDP** (Policy Decision Point) | Tính quyết định ALLOW hoặc DENY từ policy và input | Một instance PDP crash, quá tải hoặc mất mạng |
| **PIP** (Policy Information Point) | Cung cấp membership, role, ACL, owner, tenant, trạng thái | Database membership không đọc được |
| **PAP / policy distribution** | Quản lý, phê duyệt và phát hành policy | Bundle lỗi, hỏng chữ ký hoặc phân phối không đồng đều |
| **Identity provider / session layer** | Xác thực danh tính và cung cấp assertion đáng tin | Khóa xác minh/JWKS, introspection hoặc session store không sẵn sàng |
| **Audit / telemetry** | Tái dựng quyết định, lỗi và thay đổi quyền | Mất event hoặc log ghi outcome sai |

**Authentication** trả lời “ai đang gọi?”, còn **authorization** trả lời “chủ thể đó có thể làm gì với đối tượng nào trong ngữ cảnh này?”. PDP hoạt động không đồng nghĩa người dùng đã đăng nhập đúng; token hợp lệ cũng không đồng nghĩa có quyền trên mọi đối tượng.

### Phân biệt availability, correctness và enforcement

- **Decision availability:** một yêu cầu kiểm tra quyền hợp lệ có thể nhận kết quả đáng tin và đúng hạn không?
- **Decision correctness:** kết quả có phù hợp với policy, thuộc tính và trạng thái quyền được phép dùng không?
- **Enforcement correctness:** service và repository có thực sự chặn DENY, kể cả trên cache hit, RPC nội bộ và job nền không?
- **End-to-end availability:** người dùng có hoàn thành được thao tác được phép trong giới hạn độ trễ mong muốn không?

Một PDP trả ALLOW cực nhanh cho mọi request có thể đạt tỷ lệ phản hồi 100%, nhưng **không phải hệ thống authorization khả dụng đúng nghĩa**. Quyết định nhanh nhưng sai tenant/ownership cũng là thất bại bảo mật.

## 2. Mô hình quyết định: không gộp lỗi với ALLOW hay DENY

Một hợp đồng PDP nên diễn đạt rõ các trạng thái:

~~~text
ALLOW         Policy đánh giá đủ input và cho phép.
DENY          Policy đánh giá đủ input và từ chối.
INDETERMINATE Không thể kết luận đáng tin: timeout, PIP lỗi, bundle lỗi,
              input thiếu thuộc tính bắt buộc hoặc lỗi nội bộ.
~~~

Tên `INDETERMINATE` là **khái niệm minh họa**: một số hệ thống biểu diễn nó bằng exception, HTTP 5xx hoặc result `ERROR`. Bản chất là **không có quyết định ALLOW hợp lệ**.

Quy tắc an toàn cho PEP:

~~~text
if decision == ALLOW and resource/tenant/update preconditions still hold:
    execute authorized operation
else:
    do not execute the protected operation

DENY          -> 403 hoặc 404 theo policy/API contract
INDETERMINATE -> lỗi dịch vụ phù hợp, ví dụ 503/504; chặn side effects
Invalid auth  -> 401 theo cơ chế xác thực
~~~

**Fail closed** nghĩa là không thực hiện thao tác được bảo vệ khi thiếu bằng chứng quyền đáng tin. Nó **không bắt buộc** phải nói dối rằng user “không có quyền” bằng HTTP 403 khi thực chất dịch vụ phân quyền đang lỗi. Có thể chặn thao tác và trả 503 để hệ thống vận hành phân biệt sự cố hạ tầng với một quyết định DENY thật.

## 3. Những điểm hỏng thường làm authorization mất sẵn sàng

| Failure mode | Dấu hiệu | Rủi ro nếu xử lý sai |
|---|---|---|
| Một PDP replica bị crash | Một phần request timeout | Retry vô hạn, làm nghẽn những replica còn lại |
| Mất một availability zone (AZ) | Nhiều pod/network endpoint biến mất | Mọi PEP trỏ về cùng AZ nên mất dịch vụ |
| PDP overload | Queue depth, p99, timeout tăng | Code đi nhánh “bỏ qua authorization” |
| DNS/service discovery lỗi | Không resolve endpoint, connection timeout | Tin header/role do client khai để fallback |
| PIP membership DB lỗi | Không biết user còn là thành viên tenant không | Tin role cũ hoặc scope tổng quát |
| ACL/ownership replica chậm đồng bộ | Actor bị thu hồi quyền nhưng snapshot vẫn ALLOW | Truy cập sau revoke hoặc sau chuyển owner |
| Policy bundle không tương thích | PDP không tải/parse được policy mới | Chuyển về policy rỗng mặc định ALLOW |
| Replicas chạy lệch policy version | Cùng input có thể ra ALLOW và DENY | Kết quả không nhất quán, khó điều tra |
| Cert/token nội bộ hết hạn | PDP từ chối service-to-service | Tắt xác thực nội bộ để khôi phục |
| Regional failover | Region dự phòng có policy và quyền cũ | Mở quyền sai tenant/role trên region mới |
| Cache layer bị lỗi | Cache miss toàn hệ thống, tải PDP tăng | Cache cũ được dùng không kiểm tra version |
| Audit sink chậm hoặc mất | Decision path bị block hoặc mất event | Ghi thành công giả, bỏ kiểm toán bắt buộc |

Không nên vội mua thêm máy chủ khi lỗi chính là **nguồn thuộc tính PIP duy nhất**. Một PDP có 10 replica nhưng tất cả đợi một database membership hỏng thì đường quyết định vẫn không HA.

## 4. Kiến trúc HA: không để một replica, vùng hay dependency thành điểm lỗi đơn

Một kiến trúc tham khảo có thể gồm nhiều service PEP, PDP replica trải trên các AZ, hệ thống policy artifact có phiên bản và những nguồn thuộc tính có cơ chế HA riêng.

~~~mermaid
flowchart TD
    U[Client] --> G[Gateway: authentication + coarse checks]
    G --> S1[Business Service / PEP AZ-1]
    G --> S2[Business Service / PEP AZ-2]
    S1 --> L[Service discovery / LB nội bộ]
    S2 --> L
    L --> P1[PDP replica AZ-1]
    L --> P2[PDP replica AZ-2]
    L --> P3[PDP replica AZ-3]
    P1 --> M[PIP: Membership / ACL nguồn đáng tin]
    P2 --> M
    P3 --> M
    B[Verified versioned policy bundles] --> P1
    B --> P2
    B --> P3
    S1 --> R[(Scoped repository / DB)]
    S2 --> R
    P1 --> O[Metrics + traces + audit]
    P2 --> O
    P3 --> O
~~~

Sơ đồ thể hiện ý tưởng **đa replica/đa AZ**, không khẳng định đã có HA khi chỉ vẽ thêm mũi tên. Cần kiểm tra:

1. **PDP stateless khi có thể:** state chính sách/thuộc tính được quản lý rõ; request không phụ thuộc một pod cố định.
2. **Replicas ở nhiều fault domain:** khác node, AZ, network path, không chỉ khác tên pod.
3. **Load balancing thực tế:** loại endpoint không đủ readiness; tránh dồn mọi traffic vào replica đang fail.
4. **PIP có kế hoạch riêng:** database replication, giới hạn staleness, nguồn quyền đủ tin cậy khi failover.
5. **Policy distribution đáng tin:** bundle immutable, checksum/chữ ký, xác minh trước khi activate, last-known-good được kiểm soát.
6. **mTLS/workload identity:** PEP phải xác thực PDP và ngược lại theo hợp đồng; không mở endpoint evaluate ra public tùy ý.
7. **Capacity headroom:** khi một AZ hỏng, phần còn lại phải có khả năng xử lý mức tải cần hỗ trợ.
8. **Network partition được định nghĩa:** không có hai miền tự cấp ALLOW bằng các snapshot quyền mâu thuẫn khi policy yêu cầu tính nhất quán mạnh.
9. **Quan sát version:** trace và decision log thể hiện policy version, PIP/data revision quan trọng nếu có.

**Trải nhiều AZ không bảo đảm chịu được mất region.** Cross-region HA cần phương án riêng cho latency, key rotation, data residency, sao chép policy/quyền, failover và khả năng phát hiện dữ liệu stale.

## 5. Local PDP, sidecar hay dịch vụ PDP tập trung?

| Mô hình | Ưu điểm HA | Rủi ro phải giải quyết |
|---|---|---|
| **In-process PDP** | Không phụ thuộc một RPC PDP từ xa cho mỗi request | Mỗi service phải nhận bundle mới, theo dõi version, lấy dữ liệu quyền hiện hành |
| **Sidecar PDP** | Network hop ngắn, lỗi PDP cách ly phần nào khỏi process chính | Sidecar crash/không ready; rollout nhiều instance và policy drift |
| **Central remote PDP** | Dễ quản lý một dịch vụ chuyên trách, scale riêng | Network/pool/queue/PDP cluster thành dependency của nhiều service |
| **Hybrid** | Có thể đánh giá rule tại local bằng artifact đã xác minh và lấy dữ liệu động từ nguồn đáng tin | Phải xác định rõ phần nào có thể dùng local, freshness và semantics khi remote lỗi |

Không mô hình nào tự động an toàn hơn mô hình khác. Với hệ thống có ACL và membership đổi thường xuyên, local PDP nhanh **nhưng dùng dữ liệu quyền cũ** có thể tệ hơn remote PDP. Ngược lại, remote cluster được thiết kế đa AZ và có PIP đáng tin có thể đáp ứng cả hiệu năng lẫn độ sẵn sàng.

Đừng gộp hai thao tác khác nhau:

- **Dùng last-known-good policy bundle:** sử dụng **mã chính sách** đã được xác minh, chưa bị thu hồi và còn hợp lệ theo quy trình phân phối.
- **Dùng last-known-ALLOW decision:** tái sử dụng một kết luận đã được tính cho subject/action/resource/context *trước đây*.

Việc đầu có thể là một chiến lược HA được thiết kế kỹ. Việc sau là nguy hiểm nếu role, ACL, tenant membership, resource owner hoặc ngữ cảnh đã đổi.

## 6. Chính sách degradation: giữ tính đúng trước, chức năng sau

Khi một dependency lỗi, không phải mọi tính năng đều bắt buộc dừng. Nhưng chỉ có thể tiếp tục nếu ta **vẫn chứng minh được yêu cầu được cấp quyền đúng**.

| Tình huống | Phản ứng phù hợp |
|---|---|
| PDP remote lỗi nhưng local evaluator có policy đã xác minh, dữ liệu quyền hiện hành và được thiết kế tương đương | Có thể đánh giá qua local PDP theo hợp đồng failover |
| PDP lỗi, không thể xác minh membership/ACL/owner cần thiết | Chặn request bảo vệ; 503/504 phù hợp, không ALLOW |
| Một action thật sự công khai, không phụ thuộc danh tính, tenant hay policy đang lỗi | Có thể tiếp tục theo **policy public độc lập** đã được xác minh |
| Cấp admin, đổi owner, thu hồi quyền, xóa tenant, chuyển tiền | Ưu tiên nguồn quyền hiện hành/điều kiện transaction, không dùng ALLOW cũ |
| Policy bundle mới hỏng, bản cũ được phép duy trì theo quy trình rollout | Có thể giữ bundle đã xác minh nếu chính sách chấp nhận và dữ liệu quyền vẫn đúng |
| Cache PIP hết freshness limit, không có nguồn đối chiếu | Không cấp ALLOW cho dữ liệu cần kiểm tra hiện hành |
| PDP trả DENY thật | Chặn do policy; không dùng fallback để tìm một ALLOW khác |
| Một AZ hỏng nhưng replica khác đủ healthy | Route sang replica khác, giữ cùng semantics và contract |

**Không bao giờ dùng “fail-open toàn cục”** cho quyền truy cập dữ liệu riêng tư. Một checkbox `skipAuthorizationOnError=true` không tạo HA; nó làm sự cố hạ tầng trở thành sự cố bảo mật.

### Có thể giữ phần chức năng đọc-only không?

Có thể **nếu** chức năng đó thật sự được phép dưới policy vẫn đánh giá được: ví dụ trang thông tin công khai tách khỏi dữ liệu tenant. Nhưng “chỉ đọc” **không đồng nghĩa an toàn**: đọc tài liệu khách hàng, xuất báo cáo, xem danh sách hoặc search count cũng có thể gây rò rỉ nghiêm trọng.

Nếu muốn chế độ tạm thời hạn chế chức năng, định nghĩa rõ từng route/action được phép, nguồn xác thực/policy nào còn hoạt động, phiên bản giới hạn và cách ghi audit. Không chọn mặc định “GET thì ALLOW, POST thì DENY”.

## 7. Policy bundle HA không được tách rời quyền hiện hành

Policy code có thể được phát hành dưới dạng bundle bất biến:

~~~json
{
  "policySet": "tenant-documents",
  "version": "2026.11.28.1",
  "artifactDigest": "sha256:<verified-digest>",
  "inputSchemaVersion": 3,
  "decisionSchemaVersion": 1,
  "activationState": "active"
}
~~~

Digest là placeholder minh họa. Một quy trình an toàn:

1. CI kiểm tra syntax, schema, test RBAC/ABAC và cross-tenant.
2. Artifact được build, gắn version và integrity metadata, ký khi hệ thống hỗ trợ.
3. Mỗi PDP instance tải bản mới, xác thực tính toàn vẹn/chữ ký và thử compile.
4. Chỉ chuyển sang active khi policy sẵn sàng; tránh tiếp tục phục vụ bằng bundle hỏng hoặc chưa được phê duyệt.
5. Quan sát policy version của từng replica khi rollout/canary.
6. Nếu rollout thất bại, rollback theo quy trình được phê duyệt, có audit.
7. Giữ khả năng lấy lại **last-known-good artifact** phù hợp giới hạn policy đã định.

**Không nên tự động giữ policy cũ vô hạn nếu policy mới chứa một bản vá khẩn cấp thu hồi quyền.** Có thể cần cơ chế **minimum allowed policy version**, expiry/lease hoặc fence để các instance chạy version quá cũ chuyển sang không sẵn sàng cho những action bị ảnh hưởng. Yêu cầu về mức stale được chấp nhận phải có sự quyết định của sản phẩm/bảo mật, không tùy theo cache TTL ngẫu nhiên.

Ví dụ: policy v8 cấm role editor export dữ liệu nhạy cảm nhưng một AZ vẫn chạy v7. Nếu chưa có quy tắc chặn version cũ, traffic routing có thể khiến cùng request lúc ALLOW, lúc DENY. Canary có kiểm soát là khác với **bất đồng quyền ngoài ý muốn**.

## 8. PIP và dữ liệu quyền: bài toán khó hơn việc nhân bản PDP

PDP cần thuộc tính đáng tin: `membership.status`, `role`, `resource.tenant_id`, `owner_id`, ACL, group, chính sách ủy quyền và trạng thái thời gian. Các dữ liệu này có thể thay đổi mà **policy bundle không đổi**.

~~~text
T0: Nam có role editor ở tenant A; PDP ALLOW update doc-21.
T1: Admin thu hồi membership của Nam.
T2: PIP primary ghi thành công, replica vùng khác chưa đồng bộ.
T3: PDP dùng replica cũ nhận membership active.
T4: Nếu hệ thống coi ALLOW cũ là hiện hành, Nam vẫn sửa được.
~~~

**Consistency requirement** phải được định nghĩa theo action và tác động:

- Nếu sản phẩm yêu cầu **revocation có hiệu lực ngay** sau commit, lần dùng quyền tiếp theo cần đọc nguồn dữ liệu hoặc revision có độ nhất quán đáp ứng yêu cầu đó.
- Nếu cho phép độ trễ thu hồi có giới hạn trong một số luồng rủi ro thấp, giới hạn phải được công bố và test. Không mặc nhiên coi eventual consistency là an toàn.
- High-risk action thường cần **đánh giá sát thời điểm commit** và guard dữ liệu/phiên bản tại DB.
- Một quyền ủy quyền bị thu hồi không được tiếp tục chỉ vì token hoặc cache còn hạn, trừ khi sản phẩm đã định nghĩa mô hình capability và giới hạn đó một cách có chủ đích.

### Những dữ liệu cần version/invalidation

| Dữ liệu | Thay đổi quan trọng | Rủi ro nếu replica/cache stale |
|---|---|---|
| Membership | User bị xóa/khóa/chuyển tenant | Vượt tenant hoặc tiếp tục hoạt động sau revoke |
| Role assignment | Hạ role admin/editor | Leo thang quyền nhờ role cũ |
| ACL/sharing | Thu hồi share trên document | Đọc tài liệu riêng tư sau revoke |
| Ownership | Chuyển tài liệu cho người khác | Sửa object không còn sở hữu |
| Delegation | Grant hết hạn/bị thu hồi | Thao tác thay người khác trái phép |
| Policy/role definition | Thu hẹp tập quyền | PDP phiên bản cũ ALLOW sai |
| Resource status | Archived/locked/legal hold | Hành động không còn hợp lệ |

Cache key cần phân biệt `verifiedTenantId`, subject, action, resource, policy và các revision/ngữ cảnh có tác động. **TTL chỉ giới hạn stale**, không chứng minh quyền còn hiệu lực ngay khi policy yêu cầu kiểm tra tức thời.

## 9. Chống failure amplification: deadline, retry, circuit breaker

Một PDP replica chậm có thể gây ra lỗi dây chuyền: request API chờ, connection pool đầy, client retry, PDP nhận nhiều request hơn và càng chậm.

Áp dụng:

- **Deadline end-to-end:** PEP biết còn bao nhiêu thời gian để lấy PIP, gọi PDP và thực thi; không reset budget vô hạn qua mỗi retry.
- **Timeout theo hop:** connection acquire, TLS, request và tổng operation có giới hạn.
- **Retry có ngân sách:** chỉ retry lỗi tạm thời trên lời gọi evaluation idempotent, giới hạn số lần và có jitter/backoff.
- **Circuit breaker:** khi remote PDP liên tục lỗi, ngừng gửi thêm traffic vào đường hỏng; trạng thái circuit-open đồng nghĩa **authorization unavailable**, không phải ALLOW.
- **Bulkhead:** tách tài nguyên/pool cho endpoint hoặc workload quan trọng, tránh batch export chiếm toàn bộ kết nối PDP.
- **Backpressure/load shedding:** giới hạn concurrency, trả 503 khi không còn khả năng phục vụ an toàn.
- **Connection reuse/service discovery:** tránh DNS/connect churn và loại endpoint không ready.
- **Capacity failover:** thử tải khi mất replica/AZ; chỉ số replica bình thường không chứng minh còn đủ sức sau sự cố.

Retry không được dùng để “đi tìm một PDP trả ALLOW” sau khi một PDP đã trả DENY. **DENY là quyết định hợp lệ**, không phải lỗi cần retry sang instance khác.

### Phân biệt lỗi kỹ thuật và quyết định policy

| Trả về | Có nên retry tự động? | Có thực thi nghiệp vụ? |
|---|---|---|
| `ALLOW` hợp lệ | Không cần chỉ để tìm kết quả khác | Chỉ nếu precondition vẫn hợp lệ |
| `DENY` hợp lệ | Không | Không |
| Timeout/network error | Có thể retry giới hạn trong deadline | Không nếu chưa có ALLOW hợp lệ |
| Bundle invalid/policy incompatibility | Không retry nóng liên tục; cảnh báo và phục hồi version | Không dùng policy chưa được xác minh |
| PIP missing/unknown | Chặn và xử lý theo hợp đồng lỗi | Không |
| Too many requests/overload | Backpressure và retry từ client có kiểm soát | Không khi chưa được quyết định |

Không đặt một retry policy chung vô thức lên cả hành động **quyết định quyền** và **business mutation**. Retry thao tác ghi có thể cần idempotency key, transaction và bảo vệ replay khác với lời gọi PDP.

## 10. Ví dụ TypeScript: PEP chặn an toàn khi PDP không sẵn sàng

Giả sử API `PATCH /tenants/{tenantId}/documents/{documentId}` dùng remote PDP. Chính sách minh họa: user phải có membership active trong tenant, role editor hoặc admin, và **chỉ được sửa bản nháp do mình sở hữu**.

Mã bên dưới minh họa cấu trúc, sử dụng các interface giả định. Token/session đã được middleware xác thực, kết quả PIP lấy từ nguồn đáng tin cậy. Đây không phải triển khai production hoàn chỉnh.

~~~typescript
type Principal = { userId: string };

type DocumentMeta = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published" | "locked";
  version: number;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: "reader" | "editor" | "admin";
  status: "active" | "suspended";
};

type Decision =
  | { effect: "ALLOW"; decisionId: string; policyVersion: string }
  | { effect: "DENY"; decisionId: string; policyVersion: string };

interface Pdp {
  evaluate(input: {
    subjectId: string;
    action: "document.update";
    tenantId: string;
    membership: Membership;
    resource: DocumentMeta;
  }, options: { signal: AbortSignal }): Promise<Decision>;
}

async function updateOwnedDocument(
  principal: Principal,
  requestedTenantId: string,
  documentId: string,
  input: { title: string; expectedVersion: number },
  deps: {
    memberships: MembershipRepository;
    documents: DocumentRepository;
    pdp: Pdp;
    audit: AuditWriter;
  },
  requestId: string
) {
  validateRequest(input, requestedTenantId, documentId);

  // PIP: không tin role/owner/tenant do client tự khai.
  // Lỗi tra cứu PIP phải được phân biệt với not-found hợp lệ.
  let membership: Membership | null;
  let document: DocumentMeta | null;
  try {
    membership = await deps.memberships.getVerified(
      requestedTenantId, principal.userId
    );
    document = await deps.documents.findMetadataInTenant(
      requestedTenantId, documentId
    );
  } catch (error) {
    await deps.audit.evaluationError({
      requestId,
      stage: "PIP",
      reasonCode: "ATTRIBUTES_UNAVAILABLE"
    });
    throw new AuthorizationUnavailableError(); // Ví dụ: 503
  }

  if (!membership || membership.status !== "active" || !document) {
    throw new ResourceNotVisibleError(); // Ví dụ: 404
  }

  let decision: Decision;
  try {
    // Giới hạn riêng PDP, phải nằm trong deadline chung request.
    const signal = AbortSignal.timeout(60); // 60 ms minh họa
    decision = await deps.pdp.evaluate({
      subjectId: principal.userId,
      action: "document.update",
      tenantId: requestedTenantId,
      membership,
      resource: document
    }, { signal });
  } catch (error) {
    await deps.audit.evaluationError({
      requestId,
      stage: "PDP",
      reasonCode: "EVALUATION_UNAVAILABLE"
    });
    // Circuit breaker, timeout, network/policy error:
    // KHÔNG dùng role claim hoặc ALLOW cũ để cho qua.
    throw new AuthorizationUnavailableError(); // Ví dụ: 503
  }

  if (decision.effect !== "ALLOW") {
    await deps.audit.denied({
      requestId,
      decisionId: decision.decisionId,
      policyVersion: decision.policyVersion
    });
    throw new ResourceNotVisibleError();
  }

  // UPDATE phải giữ guard owner, tenant, role, status, version.
  // Không chỉ dùng WHERE id = documentId.
  const changed = await deps.documents.updateOwnedDraftIfAuthorized({
    tenantId: requestedTenantId,
    documentId,
    actorId: principal.userId,
    title: input.title,
    expectedVersion: input.expectedVersion
  });

  if (!changed) throw new ConflictOrNotVisibleError();
  return changed;
}
~~~

**Lưu ý để đọc ví dụ đúng:**

- `AbortSignal.timeout` cần runtime và client RPC hỗ trợ truyền hủy; timeout **không tự bảo đảm** mọi transport ngừng chạy. Adapter cần áp dụng signal và deadline thực.
- `MembershipRepository`, `DocumentRepository`, `AuditWriter` và error class là hợp đồng giả định. Phần audit phải xử lý thất bại theo yêu cầu nghiệp vụ; nếu audit bắt buộc phải commit nguyên tử với mutation, cần transaction/outbox chứ không chỉ gọi log bên ngoài.
- `findMetadataInTenant` phải dùng scope tenant và không tiết lộ dữ liệu của tenant khác. Nếu PIP trả membership từ cache stale, việc check `status` ở đây không tự chứng minh quyền đã được thu hồi đúng hạn.
- Code ví dụ chưa mô tả một fallback local PDP. **Nếu** hệ thống triển khai fallback, phải kiểm chứng local evaluator dùng policy được phép, input hiện hành và semantics tương đương; tuyệt đối không fallback `ALLOW` cố định.
- Response status là lựa chọn theo hợp đồng API; khi không tìm thấy hoặc không đủ quyền trên object riêng tư, có thể dùng 404 để che sự tồn tại, nhưng phải phân biệt với PDP/PIP unavailable trong telemetry.
- Với action khác, không tái sử dụng ALLOW của `document.update` thành quyền `document.delete` hoặc `document.share`.

### SQL guard để quyền không biến mất giữa PDP và database

PDP trả ALLOW ở thời điểm T1. Chủ sở hữu hoặc membership có thể đổi trước lúc UPDATE ở T2. Vì vậy repository cần ràng buộc điều kiện ngay khi ghi:

~~~sql
UPDATE documents AS d
SET title = $1,
    version = version + 1
FROM tenant_memberships AS m
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.deleted_at IS NULL
  AND d.version = $5
  AND m.tenant_id = d.tenant_id
  AND m.user_id = $4
  AND m.status = 'active'
  AND m.role IN ('editor', 'admin')
RETURNING d.id, d.version;
~~~

Tham số `$3` là tenant đã được kiểm tra trong luồng PEP, `$4` là actor từ authentication, `$5` là expectedVersion. Query này phản ánh **policy owner-only của ví dụ**; khi sản phẩm có ACL/ABAC khác, SQL cần được mở rộng tương đương và test. **0 hàng được cập nhật không phải thành công**.

Kiểm tra tại database không thay thế PEP/PDP với action phức tạp, nhưng giúp chống TOCTOU và việc một code path dùng quyết định đã cũ.

## 11. Readiness, liveness và triển khai không gián đoạn

Trong môi trường orchestration, **liveness** và **readiness** có mục đích khác nhau:

| Kiểm tra | Câu hỏi | Hành vi nên cân nhắc |
|---|---|---|
| **Liveness** | Process còn hoạt động và có thể tiến triển không? | Restart khi process thật sự treo, không restart liên tục vì PIP chập chờn |
| **Readiness** | Replica có thể nhận request theo contract an toàn không? | Không nhận traffic khi chưa nạp policy hợp lệ hoặc chưa đáp ứng điều kiện cần |
| **Startup probe** | Quá trình khởi động/compile bundle có hoàn tất chưa? | Tránh restart lặp trong giai đoạn load ban đầu |
| **Dependency health** | PIP, policy distribution, token validation, storage đang ra sao? | Metric/alert chi tiết, quyết định degrade phù hợp |

**Đừng đặt liveness = “ping PIP thành công”** rồi khiến tất cả PDP cùng bị restart khi database chậm. Ngược lại, không nên cho readiness=true nếu instance chưa có policy bundle hợp lệ nhưng vẫn sẵn sàng trả ALLOW mặc định.

Khi rollout:

1. Cấp replica mới với version policy và schema đã hỗ trợ.
2. Nạp/validate bundle, kiểm tra hợp đồng PDP, đánh giá fixture smoke test.
3. Chỉ đưa replica vào load balancer khi sẵn sàng.
4. Giảm traffic, drain kết nối và xử lý request đang chạy trước khi tắt replica cũ.
5. Theo dõi mixed policy versions và điều kiện tương thích giữa PEP/PDP/PIP.
6. Giữ khả năng rollback có kiểm soát, đặc biệt nếu bản mới thay semantics thu hồi quyền.

Readiness của tất cả instance có thể rơi về false cùng lúc nếu dùng một dependency check quá nhạy. Hãy thiết kế probes và health reporting phân biệt **khả năng phục vụ của replica** với **lỗi dependency chung**, tránh tạo vòng restart/traffic oscillation.

## 12. Multi-region và disaster recovery: không chỉ sao chép policy

Với yêu cầu chịu được mất region, cần xem xét:

- **Nguồn policy:** region dự phòng có artifact đã xác minh và đủ mới không?
- **Nguồn permission data:** membership/ACL/revoke có được đồng bộ theo RPO đã chấp nhận không?
- **Consistency:** nếu region A ghi thu hồi quyền nhưng chưa replicate sang B, B có được ALLOW không theo policy?
- **Khóa ký/identity:** JWKS, certificate, service account/secret rotation có hoạt động ở region mới không?
- **Network path:** PEP có thể xác thực PDP mới bằng issuer/audience/mTLS hợp lệ không?
- **Tenant residency:** quy định về nơi dữ liệu và thuộc tính được xử lý có cho phép failover qua region không?
- **Operation replay:** retry các action sau failover phải có idempotency, guard và audit đúng.
- **Khả năng rollback:** policy và migration schema ở region mới có tương thích không?

**RTO** là thời gian mục tiêu phục hồi; **RPO** là mức dữ liệu có thể mất trong phục hồi. Với permission data, RPO “mất vài phút thay đổi quyền” có thể không được chấp nhận vì các lần **revoke** bị mất. Không mặc định RPO của data warehouse/analytics là đủ cho authorization.

Mô hình dự phòng có thể tách **policy code** (artifact được phát hành có version) khỏi **dữ liệu quyền động** (membership, ACL, owner), áp dụng quy tắc freshness khác nhau. Trường hợp không thể đảm bảo tính đúng của quyền ở region dự phòng, hướng an toàn là chặn những action bị ảnh hưởng thay vì mở quyền.

## 13. SLI, SLO và chỉ số vận hành

Một hệ thống HA cần thước đo tránh “uptime giả”:

| Chỉ số | Ý nghĩa |
|---|---|
| **Decision success rate** | Tỷ lệ evaluation hợp lệ trả ALLOW hoặc DENY đáng tin trong deadline |
| **Evaluation error / timeout rate** | Không thể quyết định vì lỗi kỹ thuật, PIP, bundle hay network |
| **Authorization latency p50/p95/p99** | Tail latency khi hệ thống bình thường và failover |
| **PEP error/blocked operations** | Bao nhiêu business action bị chặn vì dependency unavailable |
| **PDP replica readiness / in-flight / queue** | Khả năng nhận tải còn lại |
| **Policy version skew** | Số instance đang chạy version quá cũ/không tương thích |
| **PIP freshness/revision lag** | Độ trễ cập nhật membership/ACL liên quan quyền |
| **Revocation propagation lag** | Độ trễ từ commit revoke đến thời điểm hệ thống chặn quyền đã thu hồi |
| **Authorization evaluations per request** | Phát hiện N+1 gây quá tải PDP |
| **Fallback invocation rate** | Khi nào, vì sao và bằng nguồn quyết định nào hệ thống failover |
| **Audit delivery backlog / integrity** | Có mất dấu vết hoặc chậm chuyển event cần thiết không |

### Định nghĩa một SLI rõ ràng

Ví dụ minh họa:

~~~text
decision_availability =
  number of valid authorization evaluation requests
  with a trustworthy ALLOW or DENY within deadline
  -------------------------------------------------
  number of valid authorization evaluation requests received
~~~

Một **DENY đúng** được tính là quyết định thành công, không phải sự cố availability. Một timeout trả HTTP 503 nhanh không được tính là PDP đã trả quyết định thành công. Nhưng 503 có thể là **hành vi enforcement an toàn** khi cần fail closed.

Phải thống nhất cách đếm invalid input, authentication failure, client cancellation, overload, policy compilation error và các yêu cầu bị reject trước PEP. Tỷ lệ HTTP 2xx của API cũng không thay thế decision availability. Không dùng throughput cao làm bằng chứng hệ thống bảo vệ tenant đúng.

Một SLO mẫu có thể viết: “Trong cửa sổ đo đã định, tối thiểu 99,9% lượt evaluate hợp lệ trả kết quả tin cậy trong ngưỡng độ trễ được nhóm sản phẩm lựa chọn”. **99,9% chỉ là số minh họa**, không phải chuẩn mặc định hoặc lời hứa cho module này. SLO đúng cần dựa trên độ quan trọng của nghiệp vụ, tải thực tế, khả năng hạ tầng, budget lỗi và chính sách bảo mật.

### Metric không nên lộ dữ liệu nhạy cảm

- Nhãn metric ưu tiên action family, resource type, PDP mode, error class, policy cohort, AZ/region.
- Không gắn raw `userId`, token, document ID hoặc tenant ID có cardinality lớn vào histogram labels.
- Trace/audit có thể dùng requestId, decisionId, policyVersion và ID tham chiếu tối thiểu ở kho được phân quyền.
- Không ghi raw JWT, session cookie, OTP, secret, body tài liệu hoặc thuộc tính ABAC nhạy cảm ra log đại trà.

## 14. Tập kịch bản fault injection và kiểm thử HA

Kiểm thử trên môi trường được cho phép, có dữ liệu giả. Không chỉ đo “API vẫn trả 200” khi hạ một PDP: phải kiểm tra **ALLOW/DENY, tính đúng tenant/owner và side effects**.

| Kịch bản | Kết quả availability mong đợi | Bảo đảm security bắt buộc |
|---|---|---|
| Một PDP replica chết | LB chuyển sang replica khỏe | Quyết định không thay đổi |
| Mất một AZ PDP | Các AZ khác phục vụ trong capacity plan | Không tắt PEP vì failover |
| PDP bị timeout | Request bị chặn và báo lỗi dịch vụ phù hợp | Không UPDATE hoặc gửi event business success |
| PIP membership unavailable | Chặn action cần membership nếu không có nguồn tin cậy | Không tin role từ body hoặc ALLOW cũ |
| PIP replica chậm đồng bộ sau revoke | Theo chính sách consistency đã chọn | Không ALLOW ngoài cửa sổ revoke được phép |
| Policy bundle mới compile lỗi | Giữ bản hợp lệ theo quy trình hoặc không ready | Không active bundle lỗi/default ALLOW |
| Policy version v7/v8 cho kết quả khác nhau | Canary/rollout theo contract đã kiểm soát | Không ngẫu nhiên mở quyền ngoài kế hoạch |
| Bản vá thu hồi quyền yêu cầu minimum version | Replica quá cũ bị cách ly | Không cho version cũ ALLOW action đã cấm |
| Đứt kết nối giữa PEP và remote PDP | Có thể failover local nếu đúng contract | Không cố định fallback ALLOW |
| Local PDP được bật nhưng ACL store không đọc được | Chặn action phụ thuộc ACL | Không dùng snapshot cũ không được phép |
| Circuit breaker mở | Trả lỗi nhanh, giảm tải hệ lỗi | Không đổi thành quyết định ALLOW |
| Retry storm do load cao | Backpressure/giới hạn retry | Không bỏ authorization vì quá tải |
| Cache decision hit sau khi hạ role | Hit chỉ nếu vẫn đúng revision | Không tiếp tục dùng quyền cũ trái policy |
| Cache kết quả của tenant A dùng ở tenant B | Không trả dữ liệu sai tenant | Tenant boundary được kiểm tra ngay cả cache hit |
| Owner document thay đổi sau PDP ALLOW | UPDATE có guard từ chối sai | Không cập nhật đối tượng không còn sở hữu |
| Job export xử lý trong lúc PDP lỗi | Queue/retry có giới hạn theo nghiệp vụ | Không xuất dữ liệu không xác minh quyền |
| mTLS certificate PDP hết hạn | Kết nối sai bị từ chối, có alert | Không bỏ xác thực service để khắc phục |
| Region failover với ACL chưa replicate | Chặn action không chứng minh quyền | Không dùng dữ liệu permission cũ ngoài chính sách |
| Audit sink timeout khi thay quyền high-risk | Transaction/outbox theo contract | Không tuyên bố committed nếu audit bắt buộc rollback |
| Membership A/B có userId trùng dạng cục bộ | Scope tenant chính xác | Không lấy role của B để xử lý A |
| Read-only public endpoint khi PDP lỗi | Có thể tiếp tục nếu thực sự public | Không vô tình mở private read/search/count |
| Phục hồi sau outage | Replicas tải đúng version, queue giảm | Không replay mutation sai hoặc double-commit |

### Kiểm thử theo thứ tự rõ ràng

1. **Baseline:** xác nhận Alice có quyền sửa draft của mình ở A, không được sửa tài liệu Bob hoặc tenant B.
2. **Warm/cache:** cho một số decision ALLOW vào cache ở điều kiện hợp lệ.
3. **Inject:** kill PDP replica, chặn RPC, làm PIP timeout, giả lập policy invalid hoặc chậm replicate ACL.
4. **Assert:** request được phép vẫn hoạt động nếu đường HA thực sự có; request không thể xác minh phải bị chặn; không có cross-tenant hoặc owner bypass.
5. **State check:** đọc database/outbox để chứng minh DENY/ERROR không tạo business commit.
6. **Observe:** so sánh decision availability, p95/p99, lỗi, version skew, queue, fallback.
7. **Recover:** phục hồi replica/connection, kiểm tra load balancing, policy activation và backlog.
8. **Regression:** giữ test trong CI/staging hoặc chaos test theo phạm vi phù hợp, có quy trình rollback.

Nếu test chỉ xác minh “sau khi kill một pod, endpoint health vẫn 200” thì **chưa chứng minh HA của quyết định phân quyền**.

## 15. Runbook khi authorization service outage

Một runbook cần rõ trách nhiệm và hành động, để người vận hành không buộc tự đưa ra quyết định mở quyền trong lúc áp lực.

**Phát hiện và phân loại**

1. Kiểm tra SLI decision availability, tỷ lệ timeout/error, p99, health PDP replicas và PIP.
2. Phân biệt authentication failure (401), policy DENY (403/404 theo hợp đồng) và authorization unavailable (ví dụ 503).
3. Kiểm tra policy bundle/version vừa rollout, thay đổi ACL/membership, chứng chỉ, network, DNS và pool.
4. Xác minh lỗi cục bộ một AZ, toàn cluster PDP hay dependency PIP chung.

**Cô lập và phục hồi**

1. Giữ PEP ở trạng thái **fail closed**; không thêm `allowOnError`, không bỏ owner/tenant guard.
2. Loại replica không ready và kiểm tra capacity còn lại; không tạo retry storm bằng cách scale/restart vô hạn.
3. Nếu policy mới gây lỗi, rollback về artifact hợp lệ **chỉ khi chính sách cho phép** và không làm hồi sinh quyền đã thu hồi.
4. Nếu cần chuyển region, xác nhận permission-data freshness, policy version, identity và ràng buộc tenant residency.
5. Theo dõi hồi phục traffic, deadline error, queue/backlog và sự nhất quán ALLOW/DENY.

**Sau sự cố**

1. Đối chiếu event audit, decisionId/requestId và business outcomes trong khoảng outage.
2. Tìm trường hợp ALLOW bất thường, bypass PEP, cache stale, hành động đã commit sau revoke.
3. Bổ sung test fault injection và cảnh báo cho failure mode vừa gặp.
4. Đánh giá SLO, bottleneck, RTO/RPO và cập nhật tài liệu vận hành.

### Break-glass có phải cách giải quyết?

**Break-glass** là một luồng truy cập khẩn cấp được **thiết kế và phê duyệt riêng**, không phải nút “tắt phân quyền”. Nếu nghiệp vụ thực sự cần, nó phải có danh tính được xác minh, quyền tối thiểu, mục đích cụ thể, thời hạn ngắn, approval/step-up theo chính sách, phạm vi tenant/resource chặt chẽ và audit không thể bỏ qua. Nếu không có luồng khẩn cấp đã kiểm soát, **không tự tạo bypass khi sự cố xảy ra**.

## 16. Các sai lầm HA thường gặp

| Sai lầm | Vì sao nguy hiểm |
|---|---|
| PDP timeout thì ALLOW | Sự cố hạ tầng biến thành vượt quyền |
| Scale PDP nhưng PIP vẫn một điểm lỗi | Không cải thiện khả năng ra quyết định khi PIP chết |
| Tin một JWT hợp lệ là đủ để sửa mọi object | Thiếu owner, tenant, ACL, ABAC |
| Dùng last-known-ALLOW như last-known-good policy | Dữ liệu quyền đã thu hồi vẫn có hiệu lực |
| Giữ policy bundle cũ vô hạn khi có bản vá thu hồi quyền | Replica cũ vẫn ALLOW hành động đã cấm |
| Liveness phụ thuộc một PIP chập chờn | Restart đồng loạt, làm outage nghiêm trọng hơn |
| Readiness luôn true dù policy load lỗi | Instance nhận traffic mà không thể đánh giá |
| Retry mọi DENY sang PDP khác | Cố “mua” ALLOW khác, tăng tải và sai semantics |
| Không tính capacity khi mất AZ | Có nhiều replica nhưng không chịu được failover |
| Failover region không kiểm tra ACL freshness | Vượt quyền sau revoke hoặc ownership change |
| Cache theo userId mà thiếu tenant/resource/action | Áp nhầm quyền giữa các object/tenant |
| Mặc định mọi GET là public khi PDP lỗi | Rò tài liệu, search, count hoặc export |
| SLO chỉ đo HTTP 200/health | Che evaluation error, timeout hoặc phân quyền sai |
| Ghi timeout như policy DENY | Sai điều tra, không biết dependency nào hỏng |
| Audit thành công nghiệp vụ trước transaction commit | Tạo bằng chứng sai và khó phục hồi |
| Test HA chỉ kill một pod, không test quyền | Không phát hiện BOLA/ABAC bypass khi failover |

## 17. Checklist thiết kế Authorization service HA

- [ ] Định nghĩa riêng **ALLOW**, **DENY** và **không thể đánh giá**; PEP không thực thi nếu thiếu ALLOW đáng tin.
- [ ] Xác định rõ các action high-risk, mức yêu cầu revoke và consistency của membership/ACL/resource.
- [ ] Mọi entrypoint (HTTP, RPC, worker, batch, export, cache) đều có PEP đúng tenant/object.
- [ ] PDP replicas trải trên fault domain thực; LB, readiness và capacity N-1/AZ-loss đã kiểm thử.
- [ ] PIP, policy distribution và identity verification có kế hoạch HA riêng, không phải SPOF ẩn.
- [ ] Policy bundle bất biến/có version/được xác minh; có canary, rollback và minimum-version khi cần.
- [ ] Không dùng last-known-ALLOW để qua outage; cache gắn đầy đủ scope, revision và invalidation.
- [ ] Timeout, retry budget, circuit breaker, bulkhead, backpressure được cấu hình; lỗi luôn fail closed.
- [ ] Local PDP/fallback chỉ dùng khi semantics, policy và dữ liệu thuộc tính đáng tin tương đương theo hợp đồng.
- [ ] Mutations có SQL/repository guard tenant, owner/ACL, trạng thái, version chống TOCTOU.
- [ ] Liveness/readiness phân biệt; không restart đồng loạt do một dependency chập chờn.
- [ ] Có SLI/SLO decision availability, latency, error, freshness, revocation propagation và version skew.
- [ ] Audit ghi decision và outcome đúng, không lộ token/PII hoặc lẫn ERROR thành DENY.
- [ ] Đã thử outage PDP/PIP, mất AZ, policy invalid, region failover, cache stale và revoke race bằng fixture đa tenant.
- [ ] Runbook cấm fail-open không kiểm soát; break-glass nếu có phải được thiết kế, phê duyệt và kiểm toán riêng.

### Tự kiểm tra

1. Vì sao tăng PDP từ một lên ba replica chưa đủ bảo đảm authorization HA nếu cả ba dùng chung một PIP hỏng?
2. PDP trả DENY khác timeout như thế nào về HTTP response, logging và retry?
3. Nếu remote PDP lỗi nhưng local PDP có bundle hợp lệ, còn membership không cập nhật được, hệ thống có thể ALLOW một thao tác high-risk không?
4. Last-known-good **policy bundle** khác last-known-ALLOW **decision** ở điểm nào?
5. Tại sao policy version v8 được phát hành nhưng một replica còn chạy v7 có thể thành rủi ro bảo mật, không chỉ là vấn đề availability?
6. Khi role bị thu hồi và replica PIP trong region dự phòng còn dữ liệu cũ, yêu cầu gì cần xác định trước khi failover?
7. Circuit breaker mở có được coi là kết quả authorization ALLOW không? Vì sao?
8. Vì sao liveness không nên phụ thuộc trực tiếp một dependency luôn có thể bị lỗi tạm thời?
9. Làm thế nào kiểm thử rằng PDP timeout không làm document của người khác bị sửa, dù Gateway đã xác thực token hợp lệ?
10. Vì sao một endpoint chỉ đọc tài liệu riêng tư không thể được bật tự do trong chế độ degradation?
11. Quy trình break-glass an toàn cần những điều kiện gì để không biến thành `skipAuthorization`?
12. Một SLO HA nên coi policy DENY đúng là “quyết định thành công” hay “downtime”? Vì sao?

**Ghi nhớ:** **Authorization service HA** không phải “luôn trả ALLOW”, mà là **duy trì khả năng ra và thực thi quyết định đúng ngay khi có thành phần lỗi**. Hãy bảo vệ ranh giới **subject–action–resource–context** và tenant ở mọi PEP, xây PDP/PIP/policy distribution có phương án dự phòng, quản lý consistency của quyền được thu hồi, giới hạn timeout/retry, **fail closed** khi thiếu bằng chứng và kiểm thử cả độ sẵn sàng lẫn tính đúng của phân quyền.
