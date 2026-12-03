# Zero trust service boundary

> **Chương:** Secure architecture patterns  
> **Mô-đun:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Định hướng:** Áp dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, phân tích ranh giới tin cậy và giảm bề mặt tấn công vào kiến trúc dịch vụ phân tán.

## 1. Zero trust service boundary là gì?

**Zero trust service boundary** là cách thiết kế ranh giới bảo mật quanh mỗi dịch vụ, API, thao tác và tài nguyên: một lời gọi chỉ được thực hiện sau khi hệ thống xác minh được **danh tính**, **quyền**, **ngữ cảnh** và **điều kiện truy cập** cần thiết. Việc một request xuất phát từ VPC, cluster, mạng nội bộ, subnet hoặc service mesh không tự chứng minh rằng request đó đáng tin.

Ở đây, *zero trust* là nguyên tắc thiết kế hệ thống và mô hình vận hành; không phải một thư viện hoặc một tính năng bật lên là đủ. Mô hình này tập trung vào tài nguyên và yêu cầu truy cập, thay vì mặc định mọi thực thể bên trong một "vành đai mạng" đều có quyền.

Một **service boundary** là tập hợp những điểm mà một dịch vụ chấp nhận yêu cầu, dữ liệu hoặc quyền từ bên ngoài phạm vi kiểm soát của nó. Ranh giới có thể xuất hiện tại HTTP endpoint, RPC method, message consumer, event handler, batch job, điểm đọc dữ liệu, giao diện quản trị và cổng xuất dữ liệu.

### Ví dụ mở đầu

Một nền tảng học trực tuyến có các dịch vụ `course-api`, `enrollment` và `payment`. Khi người học gửi yêu cầu ghi danh, `enrollment` cần đọc trạng thái thanh toán. Thiết kế thiếu kiểm soát thường có suy luận:

> "Request đến từ dịch vụ bên trong Kubernetes nên cho phép mở khóa học."

Thiết kế theo zero trust đặt câu hỏi cụ thể:

- Kết nối hiện tại do **workload nào** thiết lập, được xác thực bằng cách nào?
- Workload đó được phép gọi **operation nào** trên `enrollment`?
- Thao tác được thực hiện **thay mặt người dùng nào**, thuộc tenant nào?
- Trạng thái thanh toán có xuất phát từ nguồn có thẩm quyền không?
- Request có vượt quyền, thay đổi đối tượng hoặc phát lại không?
- Khi không lấy được thông tin xác minh, dịch vụ sẽ từ chối hay cấp quyền?

### Sau bài học, người học có thể

1. Xác định mọi đường đi qua ranh giới tin cậy, bao gồm đường nội bộ và bất đồng bộ.
2. Phân biệt **workload authentication**, **end-user authentication** và **authorization**.
3. Thiết kế điểm thực thi chính sách (*Policy Enforcement Point*, PEP) cùng quyết định cấp quyền tối thiểu.
4. Đánh giá mTLS, service mesh, token, network policy và kiểm soát dữ liệu ở đúng vai trò của chúng.
5. Xử lý xác thực qua nhiều hop, chống confused deputy và ngăn truy cập chéo tenant.
6. Kiểm thử trường hợp thiếu danh tính, sai audience, lỗi chính sách, bypass và thay đổi trạng thái đồng thời.

## 2. Năm giả định cần loại bỏ

| Giả định dễ mắc | Vì sao không đủ an toàn | Cách thiết kế tốt hơn |
|---|---|---|
| "Trong mạng nội bộ thì an toàn" | Một workload bị chiếm có thể di chuyển ngang | Xác thực danh tính mỗi kết nối hoặc yêu cầu theo thiết kế; kiểm tra quyền theo thao tác |
| "mTLS nghĩa là đã được phép" | mTLS chứng minh danh tính peer, chưa chứng minh quyền trên resource | Policy theo principal, action, resource và ngữ cảnh |
| "Gateway kiểm tra rồi, backend khỏi cần" | Có thể tồn tại đường gọi trực tiếp, job, queue hoặc gateway sai cấu hình | Xác định trách nhiệm PEP ở các điểm vào và bảo đảm backend không nhận context giả |
| "Có JWT hợp lệ là đủ" | Token có thể sai audience, scope, tenant, issuer hoặc đã mất hiệu lực | Xác minh token chính xác và đánh giá quyền tại resource |
| "Một service tin cậy có thể gọi tất cả service khác" | Một service bị chiếm sẽ có phạm vi tác động rất rộng | Cấp quyền nhỏ nhất, phân tách chức năng và giới hạn đường egress |

**Mục tiêu bảo mật không phải là loại bỏ hoàn toàn sự tin cậy.** Mọi hệ thống đều cần trust roots như CA, identity provider, issuer, policy source và cơ chế cấp danh tính workload. Zero trust làm cho những giả định ấy **tường minh, có phạm vi, có bằng chứng và có thể thu hồi**.

## 3. Xác định tài sản và các ranh giới tin cậy

### Tài sản cần bảo vệ

- Thông tin người dùng, dữ liệu khóa học, kết quả học tập, quyền truy cập nội dung trả phí.
- Quyền thực hiện nghiệp vụ: thanh toán, hoàn tiền, thêm người vào lớp, sửa điểm, xuất dữ liệu.
- Danh tính người dùng và workload: access token, khóa riêng, service account, certificate, API key.
- Trạng thái kiểm soát truy cập: vai trò, quan hệ sở hữu, tenant, chính sách và quyết định cấp quyền.
- Luồng sự kiện: message topic, dead-letter queue, webhook và job nền.
- Kênh quản trị: control plane, CI/CD, secret store, service discovery, gateway và policy store.

### Bản đồ ranh giới tham khảo

```mermaid
flowchart LR
    U["Người dùng / browser"] -->|HTTPS| G["Public API gateway"]
    G -->|Verified caller context| B["Backend for frontend"]
    B -->|mTLS + scoped token| C["Course API"]
    B -->|mTLS + scoped token| E["Enrollment"]
    E -->|Scoped service call| P["Payment"]
    P -->|Signed event| Q["Message broker"]
    Q -->|Verified event + policy| E
    E --> D[("Enrollment DB")]
    C --> F[("Course DB")]
    I["Identity + policy services"] -.-> G
    I -.-> B
    I -.-> C
    I -.-> E
    I -.-> P
```

Mỗi mũi tên là một **bề mặt có thể bị khai thác**. Cần phân tích cả đường đi không vẽ ở sơ đồ chính: truy cập trực tiếp từ pod, cronjob, service debug, bảng điều khiển quản trị, webhook từ đối tác, backup/restore, công cụ migration và quyền can thiệp của operator.

Một endpoint chỉ dùng cho nhân viên vận hành vẫn là điểm vào bảo mật. Việc "không có trong tài liệu API" hoặc "chỉ nghe trên localhost" không đảm bảo rằng không ai có thể gọi tới nó trong mọi kịch bản triển khai.

## 4. Threat model: nếu một thành phần bị chiếm thì sao?

Một threat model thực dụng đặt giả định **một ranh giới có thể thất bại**, sau đó tìm tác động dây chuyền.

| Khả năng của attacker | Ví dụ tấn công | Kiểm soát kỳ vọng |
|---|---|---|
| Chiếm pod frontend | Gọi thẳng API nội bộ bằng identity frontend | Frontend chỉ có quyền operation cần thiết; backend vẫn kiểm tra resource |
| Đánh cắp access token | Gọi API khác bằng token có audience rộng | Token ngắn hạn, audience/scope cụ thể, cơ chế thu hồi và phát hiện |
| Tự tạo header | Gửi `X-User-Id: admin` hoặc `X-Tenant: school-b` | Xóa/ghi đè header tại biên, chỉ tin claims đã xác thực |
| Chiếm một producer | Phát event `payment.succeeded` giả | ACL topic, chứng cứ thông điệp, kiểm tra quyền producer và nghiệp vụ |
| Lợi dụng SSRF | Ép service tải URL nội bộ, metadata endpoint hoặc secret service | Egress control, URL policy, phân tách quyền của service |
| Sai cấu hình mTLS | Sidecar cho mọi peer truy cập cổng nội bộ | Authorization policy ở proxy và ứng dụng; kiểm tra đường bypass |
| Đánh cắp khóa workload | Giả danh workload được phép | Khóa ngắn hạn, bảo vệ khóa, rotate/revoke và giới hạn phạm vi |
| Chiếm tài khoản admin | Thay policy theo hướng cho phép tất cả | Phân quyền control plane, phê duyệt thay đổi và audit chống sửa đổi |

### Ba câu hỏi khi review thiết kế

1. Nếu workload `A` bị chiếm, nó có thể dùng chính danh tính `A` để thao tác gì trên `B`?
2. Nếu identity service hoặc policy decision point không sẵn sàng, các dịch vụ có tiếp tục cấp quyền ngoài chủ đích không?
3. Nếu người gọi thay resource ID hoặc tenant ID trong request, backend có kiểm tra quyền với đối tượng **thật sự được truy cập** không?

Đây là phần áp dụng trực tiếp nguyên tắc **assume breach**, giảm bề mặt tấn công và phòng vệ chiều sâu.

## 5. Phân biệt các danh tính trong một request

Một thao tác qua nhiều service có thể có **nhiều danh tính đồng thời**.

| Danh tính | Ý nghĩa | Ví dụ |
|---|---|---|
| **Human principal** | Người dùng cuối hoặc quản trị viên đã đăng nhập | `user:student-84` |
| **Workload principal** | Tiến trình/dịch vụ đang kết nối | `spiffe://prod.example/ns/commerce/sa/checkout` |
| **Client application** | Ứng dụng hoặc bên tích hợp được phép gọi | `client:school-connector` |
| **Delegated actor** | Dịch vụ được ủy quyền thực hiện một tập hành động thay người dùng | `enrollment` thay `student-84` đọc quyền ghi danh |
| **Resource owner/tenant** | Tổ chức hoặc thực thể sở hữu đối tượng dữ liệu | `tenant:school-42` |

**Xác thực workload không tự chứng minh người dùng.** Một kết nối mTLS cho biết request đến từ workload nào, nhưng nếu workload nhận input từ Internet thì backend còn phải đánh giá quyền của người dùng hoặc kiểm tra giao dịch đã được phép mà workload đang đại diện.

**Xác thực người dùng không tự chứng minh workload đáng tin.** Client có thể trình một token hợp lệ nhưng gọi từ ứng dụng không được phép với loại thao tác đặc biệt; điều này cần kiểm soát riêng khi threat model yêu cầu.

### Quy tắc kiến trúc

Khi `enrollment` gọi `payment`:

- **Peer identity:** workload `enrollment`; được xác thực ở kết nối hoặc thông điệp.
- **Actor/user context:** có thể có người dùng `student-84`, tùy operation có làm thay mặt người dùng hay không.
- **Audience:** token dành cho `payment`, không dùng nhầm token dành cho `course-api`.
- **Action:** `payments:read-status`, không phải `payments:refund`.
- **Resource:** giao dịch của tenant và order được yêu cầu, đối chiếu với dữ liệu nguồn đáng tin.

Nếu thiếu một loại danh tính cần cho chính sách, hệ thống không được tự điền bằng giá trị mặc định có đặc quyền rộng.

## 6. Xác thực workload: từ danh tính được cấp đến mTLS

Workload identity thường được cấp dựa trên bằng chứng chạy trong môi trường đã kiểm soát: service account, node/workload attestation, điều kiện cấp chứng chỉ và phạm vi namespace/cluster. Công nghệ như **SPIFFE/SPIRE** có thể biểu diễn danh tính workload bằng SPIFFE ID và phát hành tài liệu danh tính SVID; đây là ví dụ, không phải điều kiện bắt buộc cho mọi zero trust architecture.

### Chu trình tin cậy

1. **Bootstrap:** workload chứng minh với hệ thống cấp danh tính rằng nó thuộc một deployment và principal được phép.
2. **Issue:** cơ quan đáng tin cấp credential ngắn hạn với danh tính cụ thể, ví dụ chứng chỉ X.509 dùng cho mTLS.
3. **Establish:** khi thiết lập kết nối, hai bên xác minh chuỗi chứng chỉ, trust domain và peer identity theo policy.
4. **Authorize:** bên nhận kiểm tra identity được phép thực hiện operation này; danh tính hợp lệ chưa phải quyền.
5. **Rotate:** workload nhận chứng chỉ/khóa mới theo vòng đời tự động, không yêu cầu phát hành bí mật dài hạn vào image.
6. **Revoke/contain:** khi có sự cố, thu hồi/quarantine workload, hạn chế quyền và thay khóa theo khả năng của hệ thống.

### Lưu ý với chứng chỉ và trust domain

- Chỉ xác thực chứng chỉ bằng **CA/trust bundle** được chọn theo môi trường; không tin mọi root của toàn doanh nghiệp cho mọi dịch vụ.
- Danh tính phải được kiểm tra chính xác theo mô hình sử dụng (SPIFFE ID, SAN, certificate profile); không chỉ xem kết nối "đã có TLS".
- Trust domain `prod` và `dev` cần được phân cách rõ; workload test không được cấp quyền vào production chỉ vì chứng chỉ hợp lệ trong CA khác.
- Thời hạn ngắn giảm cửa sổ sử dụng khóa lộ, nhưng cần chính sách khi CA/issuer gián đoạn, chứng chỉ hết hạn hoặc đồng hồ lệch.
- Nếu proxy/sidecar kết thúc mTLS, ứng dụng phải nhận **authenticated peer context** qua kênh không thể bị người dùng giả mạo; không đọc một header tự khai từ Internet làm danh tính peer.

### mTLS không thay authorization

Hai workload có thể xác thực nhau qua mTLS nhưng yêu cầu vẫn sai. Ví dụ `reporting` có identity hợp lệ, nhưng không nên được gọi `POST /admin/refund` của payment service. PEP phải kiểm tra danh tính, method, route, hành động và resource.

## 7. Ủy quyền: service-to-service vẫn là kiểm soát theo tài nguyên

Policy cần kết hợp ít nhất bốn nhóm đầu vào:

```text
Decision = authorize(
    verified_principal,  // workload + user/actor khi phù hợp
    action,              // method/operation nghiệp vụ
    resource,            // ID, owner, tenant, trạng thái thực tế
    context              // environment, thời gian, mức bảo đảm, policy version
)
```

Mô hình RBAC dùng role; ABAC dùng thuộc tính; ReBAC dùng quan hệ giữa chủ thể và tài nguyên. Hệ thống thực tế thường phối hợp: role để phân lớp rộng, thuộc tính/quan hệ để kiểm tra tenant và quyền trên từng object.

### Ví dụ phân quyền cụ thể

| Caller đã xác thực | Operation | Resource | Quyết định |
|---|---|---|---|
| `course-api` | `GET /courses/{id}` | Khóa học công khai | Có thể ALLOW sau khi kiểm tra yêu cầu |
| `enrollment` | `GET /payments/{id}/status` | Thanh toán của tenant đã ràng buộc | ALLOW nếu caller và resource đều hợp lệ |
| `enrollment` | `POST /payments/{id}/refund` | Bất kỳ | DENY, không có đặc quyền hoàn tiền |
| `reporting` | `POST /enrollments/grant` | Bất kỳ | DENY, báo cáo không được cấp quyền học |
| `enrollment` từ `dev` | `GET /payments/{id}` | Dữ liệu production | DENY vì sai trust domain/môi trường |
| `enrollment` hợp lệ | `GET /payments/{id}` | Thanh toán tenant khác | DENY dù workload đúng |

**Chặn lỗi IDOR/BOLA:** bên nhận phải lấy quyền sở hữu và tenant từ dữ liệu đáng tin, không chỉ kiểm tra xem request có `tenantId` giống claim do client tự khai hay không. Truy vấn dữ liệu cũng nên ràng buộc tenant ở tầng truy cập:

```sql
SELECT id, payment_status, tenant_id
FROM payments
WHERE id = :payment_id
  AND tenant_id = :verified_tenant_id;
```

`verified_tenant_id` phải đến từ context đã xác thực và phù hợp chính sách, không lấy trực tiếp từ URL/header chưa kiểm tra. Với ứng dụng đa tenant, có thể bổ sung Row-Level Security hoặc lớp kiểm soát dữ liệu phù hợp để tránh việc thiếu một điều kiện truy vấn làm lộ dữ liệu.

## 8. Policy Enforcement Point và Policy Decision Point

Một thiết kế zero trust có thể sử dụng các vai trò sau:

- **PEP (Policy Enforcement Point):** nhận yêu cầu, xác thực các bằng chứng phù hợp, yêu cầu quyết định và **thực thi** cho phép/từ chối.
- **PDP (Policy Decision Point):** đánh giá chính sách với input đã xác thực và thông tin tài nguyên/ngữ cảnh cần thiết.
- **PAP (Policy Administration Point):** nơi chính sách được tạo, review, phê duyệt và phát hành.
- **Policy information source:** nguồn thuộc tính đáng tin, như hệ thống danh tính, quan hệ sở hữu, quyền tenant và trạng thái tài nguyên.

Các vai trò có thể nằm trong cùng một tiến trình hoặc tách ra. Điều quan trọng là **quyết định không thể bị client ghi đè** và điểm thực thi nằm trên mọi đường truy cập cần kiểm soát.

```mermaid
sequenceDiagram
    participant C as Caller
    participant P as Service PEP
    participant I as Identity verifier
    participant D as PDP
    participant R as Resource store
    C->>P: Request + credential
    P->>I: Verify mTLS/token + issuer/audience
    I-->>P: Verified principal/context
    P->>R: Load resource attributes safely
    R-->>P: Actual owner/tenant/state
    P->>D: Principal + action + resource + context
    D-->>P: ALLOW or DENY + policy version
    alt ALLOW
        P->>R: Execute constrained operation
        R-->>P: Result
        P-->>C: Response
    else DENY or verification failure
        P-->>C: Reject without side effect
    end
```

### Những câu hỏi review cần trả lời

1. PEP có thể bị bypass khi gọi qua job, RPC nội bộ, message queue hoặc cổng quản trị không?
2. PDP có đọc thuộc tính chưa được xác minh từ request không?
3. Khi policy thay đổi, các PEP cập nhật trong bao lâu; cache và quyền khẩn cấp xử lý ra sao?
4. Những operation nhạy cảm có bước kiểm tra trong transaction để tránh **time-of-check/time-of-use** không?
5. Ai có thể sửa policy, trust root hoặc quyết định cấp quyền; quyền đó có được kiểm toán không?

Khi triển khai qua gateway và sidecar, vẫn cần biết rõ lớp nào bảo vệ **hành động nghiệp vụ**. Gateway khó tự biết người dùng có quyền sửa điểm của lớp A khi thông tin về owner nằm trong cơ sở dữ liệu của service quản lý lớp.

## 9. Access token, audience và ủy quyền qua nhiều hop

Trong các API phân tán, một access token có thể chứa issuer, audience, subject, scopes, expiration và các claims cần thiết. Token có chữ ký hợp lệ vẫn phải được **kiểm tra toàn bộ điều kiện** trước khi sử dụng.

### Kiểm tra token tối thiểu

- Kiểm tra cấu trúc và thuật toán bằng allowlist, dùng thư viện được duy trì; từ chối thuật toán không cho phép.
- Xác minh chữ ký theo khóa/issuer tin cậy đã cấu hình; không lấy khóa từ URL tùy ý do token cung cấp.
- So `iss` chính xác với issuer cho phép, `aud` với dịch vụ nhận, kiểm tra `exp` và `nbf` với khoảng lệch đồng hồ giới hạn.
- Kiểm tra `sub`, tenant, client identity, scopes và loại token theo hợp đồng.
- Chỉ dùng **access token dành cho API**; không dùng ID token như bằng chứng truy cập tài nguyên.
- Xử lý revocation/token version hoặc introspection theo chính sách; token tự chứa còn hạn có thể khó thu hồi ngay.
- Giới hạn token vào đường truyền và log; không đưa bearer token vào query string, dashboard hoặc URL ngoài.

### Vấn đề chuyển tiếp token

Một token do người dùng nhận cho `course-api` thường không nên chuyển nguyên vẹn cho `payment`. Nếu `payment` chấp nhận token có audience `course-api`, attacker có thể dùng token ngoài mục đích ban đầu (*audience confusion*).

Với luồng **on-behalf-of**, có thể dùng token exchange hoặc cơ chế ủy quyền phù hợp: service đầu được chứng thực, nhận token mới có audience là service đích, scope nhỏ, hạn dùng ngắn và liên kết với actor/context khi cần.

```mermaid
flowchart LR
    U["Student token: aud=course-api"] --> C["course-api"]
    C --> X["Token exchange / STS"]
    X --> T["Delegated token: aud=enrollment, scoped"]
    T --> E["enrollment PEP"]
    E --> A["Resource-level authorization"]
```

Nếu service gọi vì công việc nền không gắn người dùng, dùng **workload principal** với quyền riêng cho operation đó. Không bịa user ID mặc định hoặc dùng một "service admin" token để đại diện mọi người.

### Tránh confused deputy

**Confused deputy** xảy ra khi dịch vụ có quyền rộng thực hiện thay người gọi một hành động mà người gọi không được phép. Ví dụ `report-export` có quyền đọc mọi tenant nhưng chấp nhận `tenantId` tùy ý từ người dùng. Workload identity của export service hợp lệ; vấn đề là dịch vụ không kiểm tra quyền của **người yêu cầu** trên tenant đích.

Cách phòng ngừa: gắn caller/user context đã xác minh, kiểm tra delegation và resource ownership, giới hạn audience/scope, và tránh trao token có quyền lớn hơn công việc thực tế.

## 10. Thiết kế PEP tại endpoint: ví dụ minh họa

Một API nội bộ chỉ nên nhận **authenticated context** do middleware đáng tin xây dựng. Không tin `X-User`, `X-Role`, `X-Workload` xuất phát từ request công khai.

```typescript
type VerifiedContext = {
  workloadId: string;         // lấy từ mTLS/peer authentication tin cậy
  actorUserId: string | null; // xác minh qua access token nếu có
  tenantId: string;
  audience: string;           // đã xác minh bởi token verifier
  scopes: ReadonlySet<string>;
  environment: "prod" | "staging";
};

type Enrollment = {
  id: string;
  tenantId: string;
  userId: string;
  status: "pending" | "active" | "cancelled";
};

// Minh họa: verifyAndBuildContext thực hiện ở middleware/PEP.
// Code này không tự chứng minh cách mTLS hoặc token được kiểm tra.
async function activateEnrollment(
  context: VerifiedContext,
  enrollmentId: string,
): Promise<void> {
  if (context.environment !== "prod" ||
      context.audience !== "enrollment-api" ||
      context.workloadId !== "spiffe://prod.example/ns/commerce/sa/payment" ||
      !context.scopes.has("enrollment:activate")) {
    throw new AccessDenied();
  }

  await db.transaction(async (tx) => {
    const enrollment: Enrollment | null =
      await tx.getEnrollmentForUpdate(enrollmentId);
    if (!enrollment ||
        enrollment.tenantId !== context.tenantId ||
        enrollment.status !== "pending") {
      throw new AccessDenied();
    }

    // Kiểm tra bằng chứng thanh toán đã được ghi nhận từ nguồn có thẩm quyền.
    const paid = await tx.hasSettledPayment(
      enrollment.id, enrollment.tenantId,
    );
    if (!paid) throw new AccessDenied();

    await tx.activateEnrollment(enrollment.id);
    await tx.appendOutboxEvent("enrollment.activated", enrollment.id);
  });
}
```

Đây là **pseudocode định hướng kiến trúc**, chưa gồm validation input, idempotency, rate limit, cách map trust domain, transaction isolation và xử lý đầy đủ dấu vết. Một triển khai thực tế cần tách policy ra thành cấu hình/quy tắc có version, thống nhất cách kiểm tra principal và đảm bảo service `payment` chỉ được gọi operation này bằng credential thích hợp.

**Điểm quan trọng:** quyền thao tác đến từ sự kết hợp **workload identity + scope + tenant + trạng thái thật của enrollment + thanh toán hợp lệ**, không chỉ từ một header "internal" hoặc một token được ký.

### Kiểm soát ở tầng dữ liệu

Đối với hành động có tính tài chính hoặc phân quyền, việc kiểm tra `status` rồi cập nhật ở hai giao dịch khác nhau có thể gặp race condition. Cần transaction hoặc điều kiện cập nhật nguyên tử; mỗi thao tác phải có idempotency và invariant nghiệp vụ phù hợp.

## 11. Network policy và microsegmentation

Kiểm soát mạng vẫn hữu ích trong zero trust: nó giảm những đường mà workload bị chiếm có thể tiếp cận, làm rõ topology và giảm khả năng di chuyển ngang. Nhưng **network allow không thay authentication/authorization** tại service.

### Ví dụ Kubernetes NetworkPolicy

Giả sử `payment` và `enrollment` cùng namespace `commerce`; chỉ pod có label `app: enrollment` được phép kết nối cổng `8443` của `payment`.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payment-allow-enrollment
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: payment
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: enrollment
      ports:
        - protocol: TCP
          port: 8443
```

Ý nghĩa và giới hạn:

- Policy chọn pod `app: payment` làm đích. Với ingress bị cô lập, những kết nối được mô tả bởi policy này được phép; các NetworkPolicy khác có thể **cộng thêm** đường được phép.
- Label pod **không phải** danh tính mật mã. Workload có quyền tạo/sửa pod label có thể ảnh hưởng phân đoạn mạng nếu không có admission/RBAC thích hợp.
- Kubernetes NetworkPolicy cần triển khai mạng (CNI) hỗ trợ thực thi. Quyền egress của nguồn có thể cần policy tương ứng; các luồng DNS, monitoring và dependency phải được thiết kế rõ.
- Chính sách ở ví dụ chỉ giới hạn **kết nối** đến port, không phân biệt `GET /payments` với `POST /refund`.
- Với traffic qua node, hostNetwork, proxy hoặc các trường hợp đặc biệt, phải kiểm tra đặc tính thực tế của môi trường thay vì giả định mọi đường đều được bảo vệ.

### Default deny có kiểm soát

Có thể bắt đầu từ chính sách **default deny ingress/egress** cho workload nhạy cảm, rồi mở chính xác những đường cần: service discovery, identity service, policy service, dependency và telemetry. Trước khi áp dụng production, kiểm tra khả năng cấp chứng chỉ, rotate khóa và vận hành khi network bị giới hạn. Không mở wildcard egress vô hạn chỉ để giải quyết một lỗi DNS chưa điều tra.

## 12. Service mesh, gateway và rủi ro bypass

Service mesh có thể hỗ trợ mTLS, nhận diện peer, route policy, observability và kiểm soát kết nối giữa các service. Gateway có thể xác thực request từ Internet, rate limit hoặc chuẩn hóa header. Tuy nhiên, cả hai đều có giới hạn:

| Lớp | Có thể làm tốt | Không nên mặc định thay thế |
|---|---|---|
| Public gateway | Chứng thực client/token, throttle, schema cơ bản, IP filtering | Resource ownership, state nghiệp vụ, quyền tenant thực tế |
| Service mesh / sidecar | mTLS workload, danh tính peer, policy L4/L7 được cấu hình | Kiểm tra hành động tài chính phụ thuộc DB, chống fraud, idempotency |
| Application PEP | Quyền operation, tenant, resource, business invariant | Bảo vệ mọi kết nối mạng khi bypass hoàn toàn ứng dụng |
| Data layer | Ràng buộc dữ liệu, transaction, RLS, audit | Chứng thực source mạng/issuer nếu chưa có lớp trên |
| CI/CD và control plane | Đảm bảo policy được review, phân phối, theo dõi | Tự chứng minh mọi instance đang thực thi đúng phiên bản |

### Những đường phải thử

- Truy cập qua service DNS thông thường và trực tiếp pod IP/port.
- Endpoint debug, health, metrics và admin có cổng riêng.
- Job nội bộ, batch worker, webhook adapter và event consumer.
- Lưu lượng đi qua ingress, service mesh proxy, egress gateway và NAT.
- Môi trường nơi proxy bị tắt hoặc workload không được sidecar injection.
- Truy cập từ node, hostNetwork hoặc thành phần có quyền cao.

Các endpoint health có thể cho trạng thái tổng quát nhưng không nên để lộ thông tin cấu hình hoặc cho phép thao tác quản trị. Khi mesh hoặc proxy chịu trách nhiệm cấp quyền, cấu hình để request **không được đi vòng** qua điểm thực thi đó; đồng thời thiết kế kiểm tra nghiệp vụ ở ứng dụng.

## 13. Ingress, egress và nguy cơ SSRF

**Ingress** là mọi đường thông tin đi vào ranh giới service. **Egress** là mọi đường service có thể gọi ra ngoài. Zero trust yêu cầu kiểm soát cả hai, vì một service bị attacker điều khiển có thể trở thành cầu nối đến tài nguyên bí mật.

### Ingress

- Xác thực transport và danh tính caller.
- Kiểm tra token/signature, audience, expiration, issuer và quyền tại resource.
- Giới hạn kích thước request, schema, số lần thử, tốc độ và nội dung nguy hiểm theo API.
- Ngăn client truyền header hệ thống giả; gateway phải xóa/ghi đè metadata đặc quyền trước khi chuyển tiếp.

### Egress

- Chỉ cho service gọi những đích cần thiết: API được phép, DNS, identity/policy endpoints, storage và dependency.
- Phân tách môi trường, tài khoản cloud và network segment để service ở vùng thấp không dễ truy cập tài nguyên nhạy cảm.
- Dùng egress proxy/allowlist, xác minh TLS server identity và yêu cầu mTLS khi cần.
- Với chức năng tải URL của người dùng, chống **SSRF**: giới hạn scheme, hostname, redirect, DNS resolution và dải địa chỉ nội bộ; kiểm tra lại đích sau redirect và trước connect theo mô hình hiện có.
- Hạn chế truy cập metadata service/credential endpoint của cloud, tránh đưa long-lived secret vào container.

Ví dụ `file-preview` nhận URL để tải tài liệu. Nếu service có quyền gọi `http://169.254.169.254` hoặc endpoint quản trị nội bộ, attacker có thể dùng nó để đọc metadata hoặc chiếm token. Một kiểm tra "URL bắt đầu bằng https" là chưa đủ; cần kiểm tra resolution, redirect, đích thực sự và egress network policy.

## 14. Message broker và zero trust ngoài HTTP

Một event được broker vận chuyển chưa mặc nhiên đáng tin. Broker có thể xác thực producer/consumer vào topic, nhưng consumer vẫn phải đánh giá **producer identity**, loại event, tenant, resource và tính hợp lệ nghiệp vụ.

### Ví dụ sự kiện kích hoạt quyền học

```json
{
  "eventId": "evt-8d94f0",
  "eventType": "payment.settled",
  "tenantId": "school-42",
  "orderId": "ord-901",
  "paymentId": "pay-202",
  "occurredAt": "2026-12-03T08:00:00Z",
  "schemaVersion": "1"
}
```

Đây là payload minh họa; **các trường trên do producer tự khai và chưa phải bằng chứng xác thực**. Một consumer an toàn cần:

1. Xác minh danh tính producer qua broker ACL và/hoặc bằng chứng cấp thông điệp (chữ ký/MAC) theo threat model.
2. Kiểm tra producer có quyền phát `payment.settled`, không chỉ có quyền ghi vào một topic chung.
3. Đối chiếu tenant, order và payment với hệ thống dữ liệu đáng tin; không mở quyền vì tên event nghe có vẻ đúng.
4. Kiểm tra replay/deduplication và idempotency bằng event ID, nguồn phát, payload digest hoặc khóa nghiệp vụ phù hợp.
5. Xử lý retry, redelivery, dead-letter queue và out-of-order event một cách nhất quán.
6. Giới hạn quyền của thao tác được thực thi, lưu audit event, kết quả và policy version.

### Không để consumer trở thành confused deputy

Nếu một producer ít quyền phát được `payment.settled` vào topic mà consumer tin, producer đó có thể khiến consumer dùng quyền cao để mở khóa học. Tách publisher quyền theo loại sự kiện, xác minh nguồn phát tại consumer và ràng buộc mọi thay đổi với chứng cứ thanh toán được xác nhận từ thành phần có thẩm quyền.

Nếu event đi qua nhiều broker/forwarder, cần rõ ai là **nguồn gốc** và ai chỉ vận chuyển. Chữ ký của forwarder chỉ chứng minh forwarder phát bản sao, không tự chứng minh nguồn gốc giao dịch.

## 15. Quản lý policy, khóa, token và quyền sống

Zero trust phải hoạt động được khi chứng chỉ, khóa, chính sách và workload liên tục thay đổi.

### Credential lifecycle

| Thành phần | Quản lý vòng đời | Rủi ro khi bỏ qua |
|---|---|---|
| Workload certificate | Cấp theo danh tính, rotate tự động, thời hạn ngắn, kiểm soát trust root | Service mạo danh, chứng chỉ hết hạn gây outage |
| Access token | Issuer/audience/scope cụ thể, ngắn hạn, kiểm soát thu hồi | Token bị lộ dùng rộng hơn mục đích |
| Signing key/JWKS | Thay khóa, pin issuer, giới hạn thuật toán, đồng bộ cache | Chấp nhận khóa cũ bị lộ hoặc từ chối khóa mới |
| Authorization policy | Version, review, phê duyệt, rollout và rollback có kiểm soát | Một rule lỗi cấp quyền quá rộng |
| Resource attributes | Cập nhật quyền sở hữu, tenant, trạng thái có tính nhất quán | PDP ra quyết định dựa trên trạng thái cũ |
| Service account/IAM | Quyền tối thiểu, đánh giá định kỳ, thu hồi khi service ngừng | Workload vô chủ còn quyền truy cập |

### Tránh service identity quá rộng

Một service có quyền `*:*` trên nhiều tài nguyên sẽ biến compromise nhỏ thành sự cố lớn. Cân nhắc tách workload theo chức năng nhạy cảm, dùng token/credential theo mục đích và giới hạn quyền egress.

Ví dụ tách `payment-readonly` dùng cho kiểm tra trạng thái khỏi `payment-refund-executor` có quyền hoàn tiền. Phần hoàn tiền cần kiểm soát điều kiện, ủy quyền và kiểm toán cao hơn; hai nhiệm vụ không nên mặc định dùng cùng credential.

### Thu hồi và cache

Token tự chứa và chứng chỉ ngắn hạn không nhất thiết bị thu hồi tức thì trên mọi instance. Cần quyết định TTL, cách cập nhật danh sách thu hồi/chính sách, cơ chế vô hiệu hóa phiên và ranh giới chấp nhận dữ liệu cũ. Với quyền tài chính/đặc quyền, có thể cần introspection hoặc nguồn policy/entitlement gần thời gian thực.

**Không có một chính sách TTL chung cho mọi hệ thống.** Rủi ro, tần suất thay quyền, độ trễ mạng và khả năng hoạt động lúc sự cố quyết định phạm vi cache chấp nhận được.

## 16. Fail securely và khả năng sẵn sàng

Một hệ thống có thể từ chối quá nhiều request hợp lệ khi identity/policy service ngừng hoạt động. Giải pháp không phải "tắt kiểm tra cho đến khi phục hồi", mà là xác định trước các trạng thái lỗi và phương án giảm thiểu.

| Điều kiện | Hành vi an toàn | Biện pháp duy trì dịch vụ |
|---|---|---|
| Không xác minh được peer identity | Từ chối kết nối/yêu cầu cần xác thực | Giám sát cấp chứng chỉ, rotate dự phòng |
| Token hết hạn/sai audience | DENY | Hướng dẫn token exchange/refresh hợp lệ |
| PDP không kết nối được | Không tự ALLOW thao tác chưa được phép | Dùng quyết định/cache đã được phê duyệt theo TTL, operation và policy |
| Cache policy đã quá hạn | Từ chối operation nhạy cảm | Phân nhóm độ rủi ro, ưu tiên khôi phục PDP |
| Sai tenant/resource | DENY và audit | Hướng dẫn caller sửa lỗi quyền, không đổi thành wildcard |
| Dịch vụ identity ngừng cấp chứng chỉ | Không nhận danh tính giả hoặc fallback ẩn danh | Cho chứng chỉ còn hiệu lực hoạt động trong chính sách, failover issuer được duyệt |
| Database không truy xuất được owner | Không suy đoán ownership từ header | Trả lỗi tạm thời an toàn, retry có giới hạn |
| Queue gửi trùng event | Không tạo side effect lặp | Inbox/dedupe và transaction idempotent |
| Phát hiện service bị chiếm | Thu hồi/hạn chế workload, chặn operation rủi ro | Điều phối traffic sang phiên bản được xác minh, khôi phục có kiểm soát |

### Phân biệt fail-closed và tự gây gián đoạn

**Fail securely** nghĩa là không cấp thêm quyền khi thiếu thông tin cần thiết. Nó không bắt buộc đóng mọi request vốn đã được xác thực và cho phép hợp lệ trong phạm vi một cache được định nghĩa trước. Ví dụ, một dịch vụ chỉ đọc danh mục công khai có thể hoạt động bằng bản cache được phê duyệt; việc hoàn tiền hoặc cấp quyền quản trị nên yêu cầu kiểm tra hiện thời hơn.

Cache quyết định phải gắn với **principal, action, resource, context, policy version và thời hạn**, không được dùng quyết định `ALLOW` từ đối tượng A cho đối tượng B. Chuyển đổi deployment hoặc trust root phải có cơ chế invalidation rõ ràng.

## 17. Vận hành và quan sát các ranh giới

Cần thấy được nơi nào bị từ chối, vì sao và liệu bất kỳ đường nào đang tránh được PEP.

### Telemetry nên có

- Danh tính workload/actor đã xác thực ở mức cần thiết, không lưu credential thô.
- Service nguồn/đích, action, resource class, tenant được pseudonymize/tổng hợp nếu phù hợp.
- Quyết định `ALLOW`/`DENY`, policy ID/version, mã lý do chuẩn hóa.
- Issuer/trust domain và loại bằng chứng xác thực; lỗi chứng chỉ, token, clock skew.
- Thời gian xử lý, cache hit/miss, độ trễ PDP và số lần retry.
- Dấu hiệu truy cập sai resource, sai tenant, gọi endpoint admin từ workload lạ.
- Sự kiện thay policy, trust root, role, service account và cơ chế break-glass.

Không log private key, bearer token, cookie, JWT đầy đủ, password, mã MFA hoặc nội dung nhạy cảm không cần thiết. Tránh đặt user ID, tenant ID dưới dạng nhãn metric có cardinality không kiểm soát; đồng thời giới hạn quyền xem nhật ký theo nguyên tắc tối thiểu.

### Một số chỉ số hữu ích

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ request có danh tính workload được xác thực | Phạm vi bao phủ peer authentication |
| Tỷ lệ operation qua PEP đã định nghĩa | Phát hiện đường bypass |
| Số DENY do sai audience/scope/tenant | Phát hiện lỗi tích hợp hoặc thử vượt quyền |
| Số quyền wildcard và service account vô chủ | Đo độ rộng đặc quyền |
| Số policy change không có review | Phát hiện drift quản trị |
| Độ trễ PDP và tuổi cache quyết định | Rủi ro cân bằng bảo mật/availability |
| Số sự kiện giao trùng nhưng side effect không lặp | Đánh giá idempotency |
| Thời gian cô lập workload khi có sự cố | Khả năng ngăn lan truyền sau compromise |

**Không coi số DENY cao tự động là thành công.** Một chính sách sai có thể ngăn người dùng hợp pháp; cần theo dõi cả false deny, thời gian khắc phục và ảnh hưởng trải nghiệm.

## 18. Kiểm thử ranh giới như kẻ tấn công

Kiểm thử zero trust cần bao gồm cả case hợp lệ và case không hợp lệ; một hệ thống từ chối mọi thứ không đáp ứng mục tiêu sản phẩm.

### Kiểm thử authentication

1. Workload có chứng chỉ hợp lệ, đúng trust domain và service identity được nhận biết.
2. Chứng chỉ sai trust root, hết hạn hoặc khai sai identity bị từ chối.
3. Token có chữ ký đúng nhưng sai `aud`, `iss`, `scope` hoặc `exp` không được chấp nhận.
4. Header `X-User-Id` / `X-Role` do Internet client tự thêm không tạo quyền.
5. Một service ở `staging` không thể truy cập endpoint production bằng credential của mình.
6. Sidecar/gateway bị tắt hoặc bỏ qua không tạo tuyến truy cập thẳng tới API nhạy cảm.

### Kiểm thử authorization

1. Service có quyền đọc trạng thái thanh toán không thể gọi thao tác hoàn tiền.
2. Người dùng A thay ID của enrollment người dùng B bị từ chối, kể cả cùng tenant nếu không có quan hệ quyền.
3. Danh tính hợp lệ thuộc tenant A không đọc/ghi tài nguyên tenant B.
4. Token dành cho service A không được service B chấp nhận qua đường gọi trực tiếp.
5. Service có quyền nền không thể dùng một user ID tự khai để nâng quyền của người dùng.
6. Role/quyền vừa bị thu hồi có hiệu lực đúng ngưỡng policy; cache không cho giữ quyền quá hạn.

### Kiểm thử độ bền và đường vòng

1. PDP/KMS/issuer mất kết nối, cache hết hạn và đồng hồ lệch đều tuân chính sách fail securely.
2. Tạo hai request đồng thời thay quyền trên một resource: transaction giữ invariant.
3. Gửi lại cùng event qua queue, DLQ hoặc consumer khác: side effect không lặp.
4. Service bị chiếm cố gọi mọi peer trong mesh: network policy và application authorization đều giới hạn.
5. SSRF tới IP nội bộ/metadata endpoint, redirect và DNS rebind được kiểm soát theo thiết kế egress.
6. Cập nhật policy phiên bản mới rồi rollback: quyết định không bất ngờ mở rộng quyền.
7. Cấu hình Kubernetes NetworkPolicy không tạo lỗ hổng do label, namespace hoặc policy khác cấp thêm đường.
8. Đường admin/debug/metrics không bypass danh tính và phân quyền.
9. Biến động tải lớn không khiến bộ xác minh tự động chuyển sang chế độ "allow all".

### Thử nghiệm end-to-end

Đặt một yêu cầu `student-84` ghi danh khóa `course-12`, sau đó đi qua gateway, course API, enrollment, payment, broker và database. Tại từng hop hãy ghi:

- Principal đã xác thực và bằng chứng đến từ đâu.
- Audience, scope, resource và tenant được kiểm tra.
- Chính sách nào ra quyết định và PEP nào thực thi.
- Thao tác nào có thể thực hiện khi một thành phần bị chiếm.
- Điều gì xảy ra nếu identity, policy, queue hoặc DB không sẵn sàng.

Làm tương tự với trường hợp người dùng chưa thanh toán, tenant khác, token bị lấy cắp, event được gửi lặp và service gọi sai đường.

## 19. Bài tập thiết kế: nền tảng học trực tuyến đa tenant

### Bối cảnh

Một ứng dụng phục vụ nhiều trường học. `school-42` và `school-99` lưu dữ liệu riêng. Người dùng đăng nhập qua identity provider, frontend gọi gateway, gateway gọi `course-api` và `enrollment`. Một worker `billing-report` đọc trạng thái thanh toán để xuất báo cáo; `payment` phát sự kiện mở quyền khi giao dịch đã được xác nhận.

Thiết kế hiện tại có các vấn đề:

- Tất cả service nằm trong cùng cluster và cho phép mọi traffic nội bộ.
- Gateway thêm header `X-User-Id`, nhưng không loại bỏ header do client gửi.
- Mọi service dùng chung một token có scope `*`.
- `enrollment` chỉ kiểm tra `tenantId` trong body, không đối chiếu với bản ghi.
- `billing-report` có thể gọi endpoint hoàn tiền.
- Consumer mở quyền khi thấy message `payment.succeeded` bất kể producer.
- Khi PDP mất kết nối, gateway chuyển sang chế độ cho phép tất cả trong 10 phút.

### Nhiệm vụ

1. Vẽ trust boundaries và xác định ít nhất sáu đường tấn công.
2. Định nghĩa workload identity và danh tính người dùng cần bảo vệ tại mỗi hop.
3. Thiết kế policy tối thiểu cho `course-api`, `enrollment`, `payment` và `billing-report`.
4. Tách identity và quyền của workload đọc báo cáo khỏi workload thực hiện hoàn tiền.
5. Mô tả cách chuyển token cho service đích mà không tạo audience confusion.
6. Chọn PEP và điểm kiểm tra resource-level authorization, xác định nguồn tenant đáng tin.
7. Thiết kế default-deny network và egress policy nhưng vẫn giữ hoạt động của identity/policy service.
8. Đề xuất quy tắc xử lý khi PDP ngừng hoạt động và khi worker nhận event trùng.
9. Đưa ra bộ kiểm thử âm tính để chứng minh dữ liệu `school-42` không lọt sang `school-99`.

### Một hướng giải tham khảo

- Gateway xác thực token, loại bỏ metadata do client có thể giả, chuyển context qua cơ chế được bảo vệ. Backend vẫn xác minh sự phù hợp của actor/resource cho operation.
- Mỗi workload có identity và credential riêng, được rotate; các service đích kiểm tra đúng peer, audience và scope.
- `billing-report` chỉ có quyền đọc dữ liệu được cho phép, không có endpoint refund; `payment-refund` là chức năng khác có phê duyệt phù hợp.
- `enrollment` lấy tenant/resource ownership từ DB và kiểm tra chính sách, không tin mỗi giá trị trong body.
- Chỉ producer có thẩm quyền được tạo event thanh toán; consumer kiểm tra danh tính và trạng thái giao dịch, xử lý idempotent.
- Phân đoạn mạng theo đường kết nối cần thiết, dùng application PEP cho quyền nghiệp vụ, giám sát bypass.
- PDP không hoạt động thì áp dụng cache quyết định đã được duyệt với thời hạn và ngữ cảnh thích hợp; thao tác rủi ro cao cần từ chối hoặc tạm dừng.
- Tài khoản/người dùng từ tenant A không truy cập tenant B trong unit test, integration test, multi-hop test và query thực tế.

## 20. Checklist review kiến trúc

- [ ] Đã mô tả rõ mọi service boundary, API, job, queue, ingress, egress và đường quản trị.
- [ ] Đã xác định tài sản, tác nhân đe dọa, trust roots và tình huống một workload bị chiếm.
- [ ] Có workload identity mạnh, vòng đời cấp/rotate/thu hồi và phân cách môi trường.
- [ ] Không coi IP, subnet, namespace, pod label hay vị trí mạng là bằng chứng quyền.
- [ ] mTLS hoặc transport authentication được cấu hình đúng; biết rõ ai kết thúc TLS.
- [ ] Mỗi operation có PEP và resource-level authorization khi cần.
- [ ] Phân biệt verified workload principal, end-user actor, delegation, tenant và resource owner.
- [ ] Access token được kiểm tra issuer, audience, thời hạn, thuật toán và scope thích hợp.
- [ ] Không tin header danh tính/tenant do caller tự khai; chống confused deputy.
- [ ] Có default-deny network/egress policy theo khả năng hạ tầng và giảm quyền wildcard.
- [ ] Consumer của broker xác thực nguồn thông điệp và kiểm tra quyền nghiệp vụ.
- [ ] State-changing operation xử lý race, idempotency và phát lại.
- [ ] Chính sách có version, review, audit; không service nào tự cấp quyền thay policy một cách tùy ý.
- [ ] Lỗi PDP/issuer/KMS/DB không tạo fallback allow-all; cache tuân điều kiện đã phê duyệt.
- [ ] Có test bypass sidecar/gateway, truy cập chéo tenant, sai scope và mất phụ thuộc.
- [ ] Telemetry phục vụ điều tra mà không ghi token, private key hoặc dữ liệu nhạy cảm không cần thiết.

## 21. Ghi nhớ

**Zero trust service boundary** yêu cầu mỗi thành phần phân tán chỉ chấp nhận một hành động sau khi có bằng chứng phù hợp về **ai gọi**, **gọi thay ai**, **muốn làm gì**, **trên tài nguyên nào** và **trong ngữ cảnh nào**. Danh tính workload, mTLS, token, network policy và service mesh hỗ trợ các lớp bảo vệ khác nhau; chúng chỉ tạo thành thiết kế an toàn khi được kết hợp với authorization theo tài nguyên, quyền tối thiểu, chính sách có thể kiểm chứng và xử lý lỗi an toàn.

Lợi ích lớn nhất của mẫu kiến trúc này là giới hạn hậu quả khi một mắt xích bị chiếm: attacker không được tự do đi ngang giữa các service hay sử dụng quyền của một thành phần để thay đổi tài nguyên ngoài phạm vi. Thiết kế tốt phải kiểm chứng được cả đường **được phép** lẫn đường **bị từ chối**, bao gồm kịch bản mất kết nối, thay khóa, sai policy, event lặp và truy cập qua đường vòng.
