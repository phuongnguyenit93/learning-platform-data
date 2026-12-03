# Authorization nên được thiết kế ở đâu

## 1. Một lần kiểm tra ở API Gateway có bảo vệ được bảng điểm?

Một nền tảng học tập nhiều trường có các luồng:

- Giảng viên dùng web để sửa điểm cho lớp đang phụ trách.
- Worker nhập CSV, chấm bài và xuất báo cáo qua hàng đợi.
- GraphQL phục vụ ứng dụng mobile; một REST API cũ vẫn hoạt động.
- Một đường tải báo cáo trả tệp từ object storage.
- Các microservice giao tiếp qua mTLS và một API Gateway.

Nhóm thiết kế đặt kiểm tra `role=teacher` ở Gateway, rồi để các service phía sau “tin cậy mạng nội bộ”. Cách làm có vẻ tập trung: chỉ cần sửa Gateway khi thêm chính sách mới. Nhưng sau đó xảy ra ba vấn đề:

1. Giảng viên của **Trường A** gửi `gradeId` thuộc **Trường B**: Gateway thấy role teacher và cho qua.
2. Worker nhận message cũ sau khi người yêu cầu đã bị thu hồi quyền: luồng queue không đi qua Gateway.
3. Người dùng tải tệp bằng `reportId` đoán được: Gateway chỉ yêu cầu đăng nhập, không biết report thuộc ai.

Gateway đã kiểm tra một **thuộc tính chủ thể**, chưa kiểm tra **quyền thực hiện hành động trên tài nguyên cụ thể tại thời điểm thực thi**. Lỗi không chỉ ở biểu thức phân quyền; nó nằm ở quyết định **đặt authorization ở đâu**.

Một câu trả lời thiết kế an toàn không phải “chỉ ở frontend”, “chỉ ở Gateway”, “chỉ ở database” hay “gọi PDP ở mọi dòng code”. Thay vào đó:

> **Định nghĩa chính sách ở nơi có chủ sở hữu và nguồn dữ liệu đáng tin; thực thi kiểm soát ở mọi đường đi tới hành động hoặc tài sản nhạy cảm, càng gần điểm sử dụng quyền càng tốt; bổ sung rào cản ở các tầng khác để hạn chế đường bypass và tác động của lỗi.**

Đó là trọng tâm của chủ đề **“Authorization nên được thiết kế ở đâu”**, thuộc chương **Authorization design** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Bài học vận dụng **least privilege**, **secure defaults**, **defense in depth**, **fail secure**, xác định trust boundary và giảm attack surface trước khi triển khai.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **nơi định nghĩa policy**, **nơi đánh giá quyết định**, **nơi cưỡng chế quyết định** và **nơi giới hạn quyền dữ liệu**.
2. Giải thích vì sao Gateway, middleware, frontend hoặc một role check đơn lẻ **không đủ** cho object-level authorization.
3. Đặt **Policy Enforcement Point (PEP)** tại use case, API, worker, đường tải và những chỗ có side effect; phối hợp với **Policy Decision Point (PDP)** và nguồn chính sách đáng tin.
4. Thiết kế quyền theo actor–action–resource–context, bảo vệ tenant/row/field và đường truy vấn danh sách.
5. Xử lý lệnh bất đồng bộ, service-to-service, caching, thu hồi quyền, TOCTOU và trạng thái `DENY/UNAVAILABLE`.
6. Xây ma trận kiểm thử, bằng chứng runtime và quyết định kiến trúc bảo đảm **không có đường truy cập trái quyền qua API khác**.

## 2. “Ở đâu” là bốn quyết định khác nhau

Khi hỏi “đặt authorization ở đâu?”, trước hết phải tách bốn trách nhiệm:

| Trách nhiệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Policy ownership** | Ai định nghĩa quy tắc, ngoại lệ, scope và thời hạn? | Chủ nghiệp vụ bảng điểm và nhóm bảo mật |
| **Policy decision (PDP)** | Thành phần nào đánh giá actor/action/resource/context? | Module policy trong monolith hoặc dịch vụ PDP |
| **Policy enforcement (PEP)** | Thành phần nào **thực sự chặn** thao tác nếu không được phép? | Use case, API handler, worker, download service |
| **Data/runtime guardrails** | Nếu PEP hoặc ứng dụng lỗi, tầng dưới hạn chế được gì? | DB grants/RLS, bucket IAM, queue ACL, network policy |

Một **nguồn chính sách logic thống nhất** có thể phục vụ nhiều PEP. Tập trung định nghĩa policy **không** có nghĩa gom mọi enforcement vào một proxy duy nhất.

Ngược lại, có nhiều điểm kiểm tra cũng không có nghĩa cho phép mỗi controller tự ghép các biểu thức `isTeacher && sameTenant` khác nhau. Policy phải có **ngữ nghĩa nhất quán, version và test**; PEP phải dùng đúng action/resource của thao tác.

### Một nguyên tắc ngắn

```text
Policy = điều kiện được phép (được quản lý ở nơi có thẩm quyền).
PDP    = đánh giá policy cho một yêu cầu cụ thể.
PEP    = cưỡng chế quyết định trước khi dữ liệu/side effect xảy ra.
Guardrails = hạn chế thiệt hại nếu code/policy/đường gọi sai.
```

## 3. Authorization khác authentication và validation ở chỗ nào?

Một API có thể xác thực tốt và vẫn bị lỗi phân quyền.

```text
Authentication:
  Người gọi thực sự là teacher-A?

Authorization:
  teacher-A được grades.edit trên grade-B-9 tại thời điểm này?

Input validation:
  newScore có đúng kiểu, thang điểm và định dạng?

Business invariants:
  Grade còn ở trạng thái sửa được hay đã công bố?

Data enforcement:
  Thao tác ghi có bị giới hạn đúng tenant/grade/version?
```

Những kiểm tra này phối hợp với nhau, nhưng không thể dùng một kiểm tra thay toàn bộ phần còn lại. JWT có chữ ký hợp lệ không chứng minh giảng viên được phân công lớp; `gradeId` hợp lệ không chứng minh quyền trên grade; một điểm hợp lệ từ 0 đến 100 không cho phép người ngoài sửa bảng điểm.

**Authorization ở lớp ứng dụng** thường cần biết quan hệ người–lớp–tenant và trạng thái nghiệp vụ. **Authentication ở Gateway** có thể cung cấp danh tính đáng tin, nhưng không tự cung cấp mọi quan hệ phân quyền cần thiết.

## 4. Mô hình quyết định: actor – action – resource – context

Một quyết định quyền nên trả lời câu hỏi cụ thể:

```text
Can(
  actor = teacher-A,
  action = grades.edit,
  resource = grade-91 trong course-X / tenant-A,
  context = phân công còn hiệu lực,
            trạng thái điểm DRAFT,
            không có lệnh cấm hoặc khóa liên quan,
            thời điểm và policy version
)?
```

### Các thành phần bắt buộc

| Thành phần | Nguồn đáng tin | Điều cần tránh |
| --- | --- | --- |
| **Actor/subject** | Session/token đã xác minh, service identity hoặc delegation đúng hợp đồng | `req.body.userId`, `X-User-Id` tự khai |
| **Action** | Use case/endpoint định nghĩa, ví dụ `grades.edit` | Caller chọn action nhẹ hơn `grades.view` cho thao tác ghi |
| **Resource** | Bản ghi nạp từ nguồn có thẩm quyền, gắn owner/tenant | ID do caller biết được coi là bằng chứng có quyền |
| **Context** | Quan hệ phân công, trạng thái, giới hạn thời gian, môi trường | Role/tenant/cache `ALLOW` tùy ý từ client |
| **Decision** | PDP theo policy đã phê duyệt | Boolean do controller hoặc payload tự tạo |

### Phân biệt đề nghị và sự thật

`courseId` do client gửi là **tài nguyên được đề nghị**. Server phải tìm bản ghi này, xác định tenant và kiểm tra quan hệ quyền. `tenantId` do client gửi, nếu có, chỉ là **giá trị yêu cầu chọn ngữ cảnh**, không phải tuyên bố đã được cấp quyền trong tenant đó.

Trong môi trường nhiều tenant, có người hợp lệ thuộc nhiều tenant. Việc chọn “tenant đang hoạt động” vẫn phải được xác minh theo membership và tài nguyên, không thể chỉ lấy giá trị từ cookie/localStorage rồi coi là thẩm quyền.

### Mô hình quyền ảnh hưởng dữ liệu PDP cần dùng

- **RBAC (Role-Based Access Control):** vai trò cấp tập quyền theo chính sách; `teacher` là thuộc tính ban đầu, không tự đủ để truy cập mọi lớp.
- **ABAC (Attribute-Based Access Control):** quyết định dựa trên thuộc tính đáng tin của actor, resource và bối cảnh như trạng thái `DRAFT`, tenant hoặc giờ hiệu lực.
- **ReBAC (Relationship-Based Access Control):** quan hệ actor–resource như đang phụ trách lớp X, là chủ sở hữu báo cáo Y hoặc được ủy quyền trên đối tượng Z.

Một policy có thể kết hợp cả ba mô hình. **Chọn mô hình quyết định không thay thế việc đặt PEP đúng chỗ**: một quy tắc ReBAC rất chính xác vẫn vô ích nếu API legacy đi thẳng DB và bỏ qua nó.

## 5. Vẽ trust boundary và điểm sử dụng quyền

```mermaid
flowchart LR
    U["Browser / Mobile: caller không đáng tin"] --> GW["Gateway: TLS, authn, routing"]
    GW --> API["REST / GraphQL adapter"]
    API --> UC["Business use case + PEP"]
    UC --> PDP["PDP: policy theo action/resource"]
    PDP --> AUTH[("Role, membership, assignment, trạng thái")]
    UC --> REPO["Scoped repository"]
    REPO --> DB[("Grade DB: grants/RLS, constraints")]
    UC --> JOB[("Job store")]
    JOB --> Q[("Queue: job ID")]
    Q --> W["Worker: PEP khi thực thi"]
    W --> PDP
    W --> DB
    W --> S[("Private report storage")]
    U --> DL["Download API + PEP"]
    DL --> PDP
    DL --> S
    GW -.->|"Không tự quyết định quyền trên grade"| DB
    API -.->|"Không bypass PEP bằng admin DB"| DB
```

Các chỗ có mũi tên tới DB, queue, object storage hoặc lệnh thay đổi trạng thái là **điểm cần được kiểm soát**. Mỗi đường thực thi nhạy cảm phải đi qua chính sách phù hợp, kể cả đường không bắt đầu từ HTTP.

### Nguyên tắc thiết kế luồng

1. Trước khi đọc hoặc sửa dữ liệu, phải biết chủ thể/ủy quyền và đối tượng được yêu cầu.
2. Trước side effect, cần có quyết định hợp lệ cho **đúng action và resource**.
3. Điểm cưỡng chế không được bị bỏ qua bằng một API, worker hoặc repository khác.
4. Đường xuống DB/storage phải giảm quyền theo workload và dữ liệu để giới hạn hậu quả khi logic phía trên lỗi.

## 6. Frontend: chỉ kiểm soát trải nghiệm, không phải ranh giới tin cậy

Frontend có thể ẩn nút **Sửa điểm** nếu người dùng không được phân công, hoặc ẩn mục **Xuất báo cáo** khi không có quyền. Đây là cải thiện UX và giảm thao tác nhầm, không phải kiểm soát bảo mật đáng tin.

Người dùng có thể:

- Gọi trực tiếp API qua công cụ HTTP, bỏ qua giao diện.
- Sửa JavaScript chạy trong trình duyệt.
- Gửi `role=admin`, `isApproved=true` hoặc `tenantId` tùy ý.
- Thay `gradeId` trong URL hoặc body để truy cập bản ghi khác.
- Dùng phiên bản mobile/SDK/legacy client không đi qua logic UI.

**Frontend được phép hỏi backend về khả năng hiển thị**, nhưng quyết định quyền dùng để đọc/ghi dữ liệu phải được server thực thi. Nếu UI dùng cache quyền, nó có thể hiển thị nút sai trong thời gian ngắn; server vẫn phải chặn thao tác trái quyền.

## 7. Gateway: xác thực và chính sách thô, không thay toàn bộ quyền nghiệp vụ

API Gateway là nơi phù hợp để:

- Bắt buộc TLS, xác minh token/session theo hợp đồng.
- Lọc request không hợp lệ ở mức tuyến, kích thước và giới hạn tốc độ.
- Kiểm soát nguồn gọi, workload identity hoặc route/service permission thô.
- Chặn sớm một số hành động rõ ràng không thuộc phạm vi của caller.
- Chuẩn hóa việc truyền identity xuống backend bằng cơ chế có bảo vệ.

Tuy nhiên, Gateway thường **không biết đầy đủ** grade thuộc lớp nào, trạng thái lớp đã khóa chưa, giáo viên còn được phân công không, báo cáo của ai hay quyền vừa bị thu hồi. Nếu cố đẩy tất cả quan hệ nghiệp vụ ra Gateway, thiết kế dễ phát sinh cache cũ, coupling với DB và các đường bypass.

### Mô hình sai

```text
Gateway:
  token hợp lệ AND role=teacher -> ALLOW mọi /api/grades/*

Backend:
  tin mọi request từ gateway, UPDATE theo gradeId từ body.
```

### Mô hình đúng hơn

```text
Gateway:
  xác thực principal, bảo vệ kênh, chặn những route caller không được gọi.

Grades use case:
  nạp grade và tenant từ DB có thẩm quyền;
  xác minh quyền grades.edit của actor trên grade này;
  kiểm tra state/version; chỉ sau đó được ghi.
```

**Gateway authorization là một lớp phòng vệ** khi có mô hình phù hợp. Không nên dùng nó làm chứng minh duy nhất cho quyền truy cập tài nguyên nhạy cảm.

## 8. Controller/middleware: điểm vào phải gọi đúng use case

Controller biết route, HTTP method và principal đã xác thực. Nó nên:

1. Xác minh input theo schema, giới hạn kích thước và định dạng.
2. Lấy principal đã được xác thực từ middleware tin cậy.
3. Gọi đúng **use case có action và policy cố định**.
4. Chuyển kết quả thành HTTP status, không làm lộ dữ liệu ngoài scope.

### Phản ví dụ: mỗi controller tự ghép rule

```ts
// PHẢN VÍ DỤ: logic phân quyền lệch giữa các route.
if (actor.role === "teacher" || body.tenantId === actor.tenantId) {
  await gradeDb.update(body.gradeId, body.score);
}
```

Một `OR` sai đủ tạo quyền ngoài dự định; `body.tenantId` lại là input không có thẩm quyền. Route khác có thể dùng `AND` hoặc quên điều kiện trạng thái.

### Hướng thiết kế

```ts
// HTTP adapter chỉ gọi use case, không tự quyết định rule.
const body = UpdateGradeBodySchema.parse(req.body);
const principal = getVerifiedPrincipal(req);
const result = await updateGradeUseCase.execute(principal, {
  gradeId: req.params.gradeId,
  newScore: body.newScore
});
```

Đây là đoạn minh họa; `getVerifiedPrincipal` phải có cơ chế xác thực và provenance đáng tin, không lấy identity từ request body. Việc gọi use case **không tự bảo đảm bảo mật** nếu còn đường gọi raw DB công khai để bypass.

## 9. Use case/application service: điểm cưỡng chế quan trọng nhất

Với nhiều ứng dụng, **use case là nơi rất phù hợp để cưỡng chế authorization theo nghiệp vụ** vì nó biết:

- **Action thực** đang được thực hiện (`grades.edit`, `grades.export`, `reports.download`).
- Tài nguyên cụ thể được nạp từ repository có thẩm quyền.
- Chủ thể và ngữ cảnh đã được xác thực.
- Những side effect nào sắp xảy ra: ghi DB, publish event, tạo tệp, gọi service khác.

Đây không phải mệnh lệnh “mọi kiểm tra phải nằm trong một service class”. Một hệ thống có nhiều cách tổ chức code; mục tiêu là **đặt PEP ở một lớp mà mọi đường thực hiện nghiệp vụ nhạy cảm đều phải đi qua, và khó bypass**.

### Hợp đồng use case

```text
updateGrade(actor, gradeId, newScore)
  -> nạp grade trong tenant/resource đúng
  -> authorize(actor, "grades.edit", grade, context)
  -> kiểm tra invariant trạng thái + dữ liệu đầu vào
  -> ghi có điều kiện, trong phạm vi
  -> audit kết quả, không log secret
```

Đối với tác vụ xuất báo cáo:

```text
requestGradeExport(actor, courseId)
  -> authorize(actor, "grades.export", course, context)
  -> tạo job scope đã xác minh
  -> publish event reference an toàn

processGradeExport(jobId, workloadIdentity)
  -> kiểm tra quyền workload và job tại thời điểm được quy định
  -> đọc dữ liệu đúng scope
  -> lưu report private
```

**Đặt quyền ở use case giúp thống nhất logic giữa REST, GraphQL, CLI và worker** khi các đường này thực sự dùng chung một API nghiệp vụ có bảo vệ.

## 10. Domain/entity: giữ bất biến; phân quyền không luôn thuộc entity

Domain model hiểu các quy tắc như:

- Điểm phải nằm trong thang điểm.
- Điểm đã công bố không sửa qua lệnh thường.
- Trạng thái `SUBMITTED` phải được review trước `PUBLISHED`.
- Một export job `CANCELLED` không thể chạy lại theo đường thông thường.

Đây là **business invariant** hoặc transition rule. Domain entity không nhất thiết biết JWT, session, mTLS identity, cấu trúc tenant membership hay chính sách phân quyền toàn hệ thống.

### Phân biệt rõ

```text
Authorization:
  Actor có quyền gọi grades.edit cho grade này không?

Domain invariant:
  Grade đang ở trạng thái cho phép sửa điểm không?

Persistence guard:
  Có thể UPDATE đúng grade/tenant/version tại commit không?
```

Một command như `grade.proposeScoreChange(nextScore)` có thể giữ invariant trong entity; **use case cần kiểm tra quyền trước khi gọi command**. Một hệ thống domain-centric có thể dùng domain service hoặc policy object, nhưng vẫn phải giải quyết actor/resource/context và đường bypass rõ.

### Khi nào nên đưa một phần rule vào domain?

Khi rule là thuộc tính **ổn định của nghiệp vụ** và cần giữ bất biến ở mọi caller, việc đặt trong domain có thể tốt. Ví dụ “không cho sửa điểm đã công bố bằng lệnh sửa thường” là một invariant. Tuy nhiên “giảng viên A còn được phân công lớp X lúc 10:00 không?” thường cần nguồn quan hệ/policy cập nhật, phù hợp với application/policy layer hơn.

## 11. PDP – PEP – Policy Administration Point: đặt và phối hợp thế nào?

Một kiến trúc policy thường phân biệt:

| Thành phần | Vai trò | Điểm đánh giá |
| --- | --- | --- |
| **PDP** | Đánh giá yêu cầu quyền từ policy và dữ liệu thuộc tính | Đúng subject/action/resource/context |
| **PEP** | Cưỡng chế `ALLOW/DENY` tại đường truy cập | Không tiếp tục nếu chưa có `ALLOW` hợp lệ |
| **PAP / quản trị policy** | Quản lý, review, version và phát hành policy | Không để caller thường tự viết rule cấp quyền |
| **PIP / nguồn thuộc tính** | Cung cấp membership, ownership, trạng thái, quan hệ | Độ tin cậy và freshness của dữ liệu |

Một PDP **không nhất thiết là dịch vụ mạng**. Nó có thể là hàm/module nội bộ của modular monolith, một sidecar, một thư viện policy đã kiểm soát version hoặc một dịch vụ ngoài process. Đánh giá theo nhu cầu quản trị nhất quán, latency, độ sẵn sàng và khả năng triển khai.

### Vị trí của policy

```mermaid
flowchart TD
    PAP["Policy owner / review / version"] --> PDP["PDP: đánh giá policy"]
    PIP[("PIP: role, quan hệ, trạng thái, tenant")] --> PDP
    HTTP["HTTP use case PEP"] --> PDP
    WORK["Worker PEP"] --> PDP
    DOWNLOAD["Download PEP"] --> PDP
    HTTP -->|"ALLOW + invariant"| DB[("Data guardrails")]
    WORK -->|"ALLOW + job hợp lệ"| DB
    DOWNLOAD -->|"ALLOW"| STORE[("Private storage")]
    HTTP -.->|"DENY/UNAVAILABLE: không side effect"| STOP["Reject/defer"]
    WORK -.->|"DENY/UNAVAILABLE: không side effect"| STOP
```

**Policy logic thống nhất** + **nhiều PEP ở nơi cần bảo vệ** thường dễ kiểm soát hơn hai cực đoan: một gateway gánh toàn bộ hoặc mỗi controller tự viết rule khác nhau.

## 12. Chọn nơi triển khai PDP: ba mô hình phổ biến

| Mô hình | Lợi ích | Rủi ro và chi phí |
| --- | --- | --- |
| **Module policy trong ứng dụng** | Gần dữ liệu/use case, ít network hop, dễ transaction trong monolith | Thay policy cần quản lý version ở các service nếu nhân bản |
| **Dịch vụ PDP tập trung** | Một nơi quản lý nhiều loại policy, có audit và review riêng | Latency, availability, stale cache, dependency và policy blast radius |
| **Policy bundle/sidecar/engine phân tán** | Quyết định gần PEP, có thể giảm network latency | Bundle/version drift, quản trị rollout, chính sách dữ liệu local, freshness |

Không có phương án đúng cho mọi tổ chức. Câu hỏi quyết định là:

- Có bao nhiêu service, tenant và action?
- Policy thay đổi thường xuyên tới mức nào?
- Dữ liệu dùng để quyết định quyền nằm ở đâu?
- Yêu cầu thu hồi quyền nhanh đến mức nào?
- Dịch vụ có phải hoạt động khi mất kết nối PDP trung tâm?
- Ai có quyền sửa policy và kiểm toán thay đổi?

**Đừng chuyển vấn đề nhất quán ở code sang vấn đề nhất quán của nhiều bản policy cache** mà không có chiến lược phân phối, version và rollback.

## 13. Repository/database: rào cản dữ liệu, không thay toàn bộ ngữ nghĩa

DB có thể thực thi:

- Quyền `SELECT`, `UPDATE`, `DELETE` theo role/identity.
- Row-level security (RLS) khi hệ quản trị hỗ trợ.
- View/procedure với phạm vi phù hợp.
- Constraints, foreign key, conditional update và optimistic version.
- Phân tách workload identity và credential.

Đây là **phòng vệ chiều sâu quan trọng**: một route bỏ sót điều kiện `tenantId` không nên tự khiến toàn bộ dữ liệu bị lộ.

### Nhưng DB không phải lúc nào biết nghiệp vụ

Quy tắc như “giảng viên được xuất điểm lớp X khi có phân công còn hạn, lớp chưa khóa, báo cáo đã được phê duyệt” có thể liên quan nhiều dịch vụ, phiên và chính sách. Không nên giả định một `WHERE tenant_id = ?` tự thay toàn bộ quyết định quyền.

### Chia hai lớp

```text
Application PEP:
  actor + action + resource + context -> ALLOW?

Data access:
  chỉ đọc/ghi những row/column đã được phép;
  dùng DB grants/RLS/conditional write để giới hạn đường bypass.
```

Một RLS policy đúng còn cần **kiểm chứng bằng role/connection thực tế**. Tài khoản owner, superuser hoặc role có `BYPASSRLS` có thể có hành vi khác với role ứng dụng bị hạn chế. Đặt policy trong SQL rồi để mọi service dùng DB admin không phải thiết kế least privilege.

## 14. Object-level authorization: điểm thất bại thường nằm sau Gateway

**Broken Object Level Authorization (BOLA)** / lỗi IDOR xuất hiện khi API cho phép thao tác trên tài nguyên mà chủ thể không có quyền, chỉ vì người gọi biết hoặc đoán được ID.

Phản ví dụ:

```ts
// PHẢN VÍ DỤ: role đúng, không kiểm tra quan hệ grade với actor.
if (actor.role === "teacher") {
  return gradeRepository.getById(req.params.gradeId);
}
```

Người gọi teacher-A có thể thử `gradeId` thật thuộc school-B. UUID ngẫu nhiên làm việc đoán ID khó hơn nhưng **không thay authorization**.

### Thiết kế đúng hướng

1. Xác thực actor từ nguồn server.
2. Tra resource trong scope và kiểm tra quan hệ tenant/owner/course.
3. Đánh giá `grades.view` hoặc `grades.edit` theo đúng action.
4. Trả projection/trường được phép; chặn sự khác biệt ẩn giữa resource trong/ngoài scope theo hợp đồng.
5. Ghi/đọc có giới hạn ở data layer, không dùng admin repository vô điều kiện.

**Test phải dùng resource tồn tại của tenant khác.** Trả `404` cho ID không tồn tại không chứng minh kiểm tra object-level quyền hoạt động.

## 15. Authorization theo chức năng: “được gọi API nào” cũng là quyền

Ngoài tài nguyên cụ thể, cần kiểm soát **chức năng đặc quyền cao**:

- `grades.publish` khác `grades.view`.
- `roles.assign` khác `profiles.editOwn`.
- `report.export` khác `report.download`.
- `audit.readAll` khác `audit.writeEvent`.
- `service.configChange` khác `service.healthCheck`.

Một route `POST /grades/publish` không thể an toàn nếu chỉ kiểm tra người gọi đã đăng nhập. Đây là nhóm lỗi **Broken Function Level Authorization (BFLA)**.

### Action phải gắn với use case

Không cho caller gửi `action: "grades.view"` trong body rồi dùng kết quả để chạy `grades.publish`. Endpoint/use case xác định action theo thao tác thực; client chỉ gửi input nghiệp vụ được phép.

## 16. Field-level authorization: có quyền đọc bản ghi chưa chắc được xem mọi trường

Một giảng viên được xem bài nộp của lớp có thể không được xem:

- Secret, token hoặc thông tin xác thực tài khoản.
- Ghi chú kỷ luật chỉ dành cho nhân sự được ủy quyền.
- Thông tin nội bộ chưa công bố.
- Hồ sơ của người không thuộc lớp hoặc tenant.

Một học viên có thể xem điểm **đã công bố của mình**, nhưng không được xem điểm nháp của người khác hay metadata phê duyệt nội bộ.

### Phân biệt hai tầng

| Tầng | Câu hỏi |
| --- | --- |
| Object authorization | Actor có quyền xem resource này không? |
| Field/data projection | Nếu được xem, actor được nhận **những trường nào**? |

Ví dụ DTO theo use case:

```ts
type PublishedGradeView = Readonly<{
  gradeId: string;
  score: number;
  publishedAt: string;
}>;

function toPublishedGradeView(row: GradeRow): PublishedGradeView {
  return {
    gradeId: row.id,
    score: row.score,
    publishedAt: row.publishedAt
  };
}
```

**Projection không tự kiểm tra quyền trên đối tượng.** Chỉ gọi `toPublishedGradeView` sau khi resource đã được nạp/kiểm tra với actor phù hợp. Tránh `return {...gradeRow}` vì field mới có thể vô tình lộ ra ngoài API.

## 17. Truy vấn danh sách và tìm kiếm cũng phải có authorization

Một hệ thống kiểm tra quyền `GET /grades/:id` nhưng quên `GET /grades?courseId=...` vẫn có thể rò cả bảng điểm.

Quyền đối với **list/search/export/count/aggregate** cần được thiết kế:

- **Filter trước khi phân trang:** chỉ đưa những row actor được phép vào tập kết quả, rồi mới `LIMIT/OFFSET` hoặc cursor.
- **Count/aggregate:** tổng số hoặc số lượng theo nhóm có thể tiết lộ dữ liệu dù không trả từng row.
- **Sorting/filtering:** không cho caller truy vấn metadata nhạy cảm chưa được phép.
- **Export:** thường có tác động và khối lượng lớn hơn `view`, nên có thể cần action riêng, quota, audit và scope.
- **Cross-tenant joins:** phải kiểm tra điều kiện scope ở mọi bảng quan hệ liên quan.

### Lỗi thường gặp

```ts
// PHẢN VÍ DỤ: phân trang trên toàn bộ dữ liệu trước, lọc sau.
const page = await db.listAllGrades({ limit: 100, offset: 0 });
return page.filter(g => canView(actor, g));
```

Thiết kế này không chỉ có thể sai pagination; nếu quá trình fetch/log/cache dùng quyền rộng, dữ liệu ngoài scope đã đi vào bộ nhớ ứng dụng. Hướng an toàn là xây truy vấn theo **scope được phép ở nguồn dữ liệu** và có thêm defense in depth theo DB grant/RLS.

## 18. Multi-tenant authorization phải được thiết kế xuyên các lớp

Trong một nền tảng nhiều trường, `tenantId` thường quyết định phạm vi dữ liệu và chính sách. Nhưng `tenantId` **không phải credential**: biết ID của trường không cho phép người gọi đọc dữ liệu trường đó.

### Các quan hệ cần kiểm tra

```text
principal teacher-A
  -> membership: tenant-A (đang hiệu lực)
  -> assignment: course-X thuộc tenant-A
  -> action: grades.edit
  -> resource: grade-91 thuộc course-X, tenant-A
  -> context: DRAFT + không bị đình chỉ
```

Mỗi quan hệ phải đến từ dữ liệu có thẩm quyền. Một body `{"tenantId":"tenant-A"}` là **đề nghị chọn phạm vi**, không là bằng chứng actor thuộc tenant-A.

### Các đường cần giữ ranh giới tenant

| Đường | Kiểm soát |
| --- | --- |
| Tạo/sửa/xem resource | Actor membership + quan hệ tài nguyên + action |
| API danh sách | Scope ở truy vấn dữ liệu, không lọc hời hợt ở UI |
| Search/aggregate/count | Không lộ dữ liệu hoặc số liệu ngoài scope |
| Queue/job | Job record chứa tenant/resource đã xác minh; worker không tin `tenantId` trong message |
| Download | Quyền trên report cụ thể và scope của tệp |
| Cache | Key/TTL/invalidation không cho kết quả tenant khác |
| Logs/analytics | Chỉ chia sẻ dữ liệu cần thiết, tránh rò tenant khác |
| DB/storage/IAM | Workload role và object scope hẹp theo khả năng hệ thống |

**Không đủ nếu chỉ đặt kiểm tra tenant ở Gateway.** Một người hợp lệ trong tenant-A vẫn có thể đi vào đối tượng tenant-B bằng ID hoặc một API không đi qua Gateway nếu các lớp sau không kiểm soát.

## 19. Service-to-service: phân biệt quyền của workload và quyền của user

Trong microservices, một request có thể do `api-gateway` gọi `grades-service` bằng mTLS, rồi `grades-service` gọi `report-service` bằng service credential.

Hai dạng thẩm quyền khác nhau:

1. **Service/workload authorization:** danh tính `export-worker` được gọi `grades.readForExport` hay không?
2. **Business/end-user authorization:** job của giảng viên A được đọc điểm lớp X ở tenant A hay không?

```text
mTLS peer identity = export-worker
  !=
  permission to read every tenant's grades.
```

### Một phương án đặt kiểm tra

- **Gateway/mesh:** xác thực workload và giới hạn route/method của peer.
- **Grades service use case:** kiểm tra action/resource theo job hoặc delegation còn hiệu lực.
- **Data adapter/DB:** hạn chế những row và operation mà workload được phép.
- **Audit:** ghi principal/workload và actor/ủy quyền liên quan theo nhu cầu, không sao chép credential.

### Confused deputy

Nếu `export-worker` có DB role đọc tất cả trường và chỉ dựa vào `courseId` trong request do caller kiểm soát, một user quyền thấp có thể **mượn quyền của worker** để đọc dữ liệu không được phép. Xác thực worker là thật không giải quyết được lỗi này.

Khi một service gọi **thay mặt người dùng**, phải có hợp đồng propagation/delegation rõ: audience, scope, action, resource, hiệu lực và cách xác minh. Không tự chuyển bearer token của user sang một API có audience khác hay tin header `X-User-Id` tự khai.

## 20. Queue/worker: authorization phải có nơi thực thi riêng

Khi một HTTP request tạo job, quyết định `ALLOW` ở `t1` có thể không còn đúng khi worker chạy ở `t2`. Queue cũng có thể nhận message bị lặp, sai thứ tự hoặc từ producer khác.

### Luồng hợp lý

```mermaid
sequenceDiagram
    participant U as Giảng viên
    participant A as Export API (PEP)
    participant P as PDP
    participant J as Job store
    participant Q as Queue
    participant W as Export worker (PEP)
    participant D as Grade DB
    participant S as Private storage
    U->>A: POST export course-X
    A->>A: Xác thực user + nạp course/tenant
    A->>P: grades.export (actor, course-X, context t1)
    P-->>A: ALLOW
    A->>J: Tạo job có scope/actor/state/expiry đã xác minh
    A->>Q: Chỉ gửi jobId và eventId
    Note over A,W: Quyền, trạng thái hoặc tenant có thể thay đổi trước t2
    Q->>W: jobId, eventId
    W->>J: Nạp job từ nguồn có thẩm quyền
    W->>P: Xác minh hiệu lực job/ủy quyền theo chính sách t2
    P-->>W: ALLOW / DENY / UNAVAILABLE
    alt ALLOW và job có thể claim nguyên tử
        W->>D: Scoped read theo tenant/course
        W->>S: Ghi report private, idempotent
    else DENY hoặc chưa xác minh được
        W-->>Q: Reject/defer; không xuất dữ liệu
    end
```

### Không có một quy tắc thời gian duy nhất cho mọi nghiệp vụ

Hệ thống phải chọn rõ:

- **Revalidate on use:** kiểm tra quyền actor tại thời điểm worker chạy.
- **Bounded delegation:** job được cấp năng lực riêng có scope, audience và hạn dùng, có thể tiếp tục theo chính sách đã phê duyệt.
- **Approved snapshot:** một số tác vụ cần hoàn tất theo trạng thái đã chốt tại `t1`, nhưng scope và hiệu lực phải được định nghĩa rõ.

**Không mặc định rằng một boolean `approved=true` trong message là quyền vĩnh viễn**. Và cũng không mặc định rằng mọi job phải bị hủy ngay khi user mất phiên đăng nhập; đó là lựa chọn chính sách nghiệp vụ cần nêu.

### Các kiểm soát tối thiểu

Kiểm tra quyền producer/consumer ở broker, schema message, job store, idempotency, trạng thái, thời hạn, quyền workload, DB/storage scope, và xử lý khi mất PDP/job store. Một message nằm trong queue “nội bộ” không tự trở thành bằng chứng có quyền.

## 21. Download và object storage: nơi cấp quyền có thể nằm ngoài API tạo file

Một report được tạo hợp lệ **không có nghĩa** mọi người biết `reportId` đều được tải.

```text
requestGradeExport:
  actor A được tạo report theo course X.

reports.download:
  actor B có được tải report R ngay lúc này?
```

Hai action khác nhau có thể có chủ thể, phạm vi và thời điểm khác nhau.

### Ba mô hình tải phổ biến

| Mô hình | PEP cần đặt | Rủi ro cần xét |
| --- | --- | --- |
| API stream bytes | Kiểm tra `reports.download` trước stream | Trả dữ liệu trước khi quyết định xong, bypass qua route khác |
| API cấp pre-signed URL | Kiểm tra trước khi phát capability; scope/TTL ngắn theo policy | URL có thể được chia sẻ, thu hồi có thể không tức thời |
| Storage thực thi trực tiếp theo principal | IAM/resource policy và chứng cứ identity phù hợp | Bucket policy rộng, prefix/tenant sai, credential dùng chung |

Trong mọi mô hình, **object key, report ID và URL khó đoán không tự là authorization**. Một pre-signed URL được thiết kế là capability; phải có chính sách truyền, thời hạn, giám sát và khả năng thu hồi tương ứng. Không đặt report private vào public bucket khi storage chính gặp lỗi.

## 22. GraphQL, WebSocket, RPC và endpoint legacy: authorization không dừng ở REST

Một API REST đã được bảo vệ có thể bị bypass qua transport khác:

- **GraphQL:** query hoặc mutation có resolver đọc resource không gọi use case có PEP.
- **WebSocket:** xác thực lúc handshake nhưng không kiểm tra quyền khi subscribe topic hoặc gửi event; quyền đã bị thu hồi vẫn được dùng.
- **gRPC:** mTLS xác thực peer nhưng method authorization và object scope thiếu.
- **Batch/import/CLI:** job chạy với service account có quyền rộng, bỏ qua nghiệp vụ.
- **Webhook:** đối tác có chữ ký hợp lệ nhưng gửi job/resource không thuộc phạm vi được giao.
- **Legacy API:** đường cũ còn dùng raw repository/DB mà middleware mới không bao phủ.

### Ví dụ WebSocket

```text
Client đã đăng nhập và mở WebSocket.
Client subscribe "grades:tenant-B:course-X".
```

Điểm cần kiểm tra không chỉ là “socket thuộc user A” mà còn là **user A có được nhận dữ liệu từ channel/course cụ thể** và tiếp tục có quyền trong bao lâu. Nếu quyền đổi khi socket sống nhiều giờ, cần chính sách revalidation/expiry/event invalidation hoặc giới hạn phiên phù hợp.

### Đường dùng chung use case

**Một use case với PEP rõ** có thể được gọi từ nhiều adapter. Điều này giảm lệch chính sách, nhưng cần giới hạn module dependency để không có adapter nào gọi thẳng data access đặc quyền.

## 23. Admin, break-glass và quyền vận hành: cần đường riêng có kiểm soát

“Quản trị viên” không đồng nghĩa được vượt mọi tenant hoặc hành động. Một số tác vụ hỗ trợ/vận hành thật sự cần quyền cao, nhưng nên thiết kế thành **capability và workflow riêng**.

Ví dụ:

```text
roles.assign trong tenant A
  !=
  roles.assign toàn bộ tenant.

grades.correctPublished
  !=
  grades.edit thông thường.

break-glass:
  action + actor + reason + approval/time limit + audit
  theo chính sách đã được phê duyệt.
```

**Không dùng `req.body.skipAuth=true`, `X-Internal:true` hoặc service admin token dự phòng** làm cơ chế ngoại lệ. Nếu cần break-glass, phải có yêu cầu, danh tính, phạm vi, thời hạn, logging/giám sát và kiểm soát tương xứng, không tự kích hoạt khi PDP lỗi.

Việc phân tách người yêu cầu và người phê duyệt (separation of duties) có thể cần thiết với thay đổi điểm đã công bố hoặc cấp vai trò cao.

## 24. Quyền có thể thay đổi: cache, thu hồi và TOCTOU

Một quyết định quyền là kết quả tại **một thời điểm và bối cảnh**, không phải nhãn vĩnh viễn.

```text
t1: teacher-A được phân công course-X -> ALLOW grades.edit
t2: course-X chuyển sang LOCKED
t3: teacher-A gửi UPDATE dựa vào ALLOW đã cache ở t1
```

Nếu server tin cached `ALLOW` mà không xét state/version theo policy, grade đã khóa có thể bị sửa.

### Cache decision

| Quyết định thiết kế | Câu hỏi |
| --- | --- |
| Cache key | Có chứa actor, action, resource, tenant và policy context cần thiết? |
| TTL | Quyền có thể bị thu hồi nhanh tới mức nào? |
| Invalidation | Khi membership, assignment, state hoặc policy đổi, xóa cache ra sao? |
| Scope | Kết quả `grades.view` có bị dùng nhầm cho `grades.export`? |
| Failure | Khi PDP lỗi, có được dùng cached decision hay phải defer? Theo chính sách nào? |

Không để caller tự bật `allowStale=true` hoặc lưu `allowed:userId` như quyền chung cho mọi action.

### TOCTOU khi cập nhật

```text
Check: grade đang DRAFT, actor được sửa.
Concurrent change: grade được công bố hoặc actor bị thu hồi.
Use: UPDATE dựa trên dữ liệu đã cũ.
```

Cần dùng **conditional update**, optimistic version, transaction, policy version hoặc cơ chế nhất quán phù hợp. Kiểm tra grade state trong câu `UPDATE` giúp bảo vệ một số race, nhưng **không tự ngăn race thu hồi quyền ở nguồn khác**. Nếu policy đòi quyền phải còn hiệu lực tại commit, cần thiết kế cách phối hợp dữ liệu chính sách và thao tác ghi phù hợp.

## 25. Fail-secure: khi không có quyết định đáng tin thì không cho phép

Một decision API chỉ trả `true/false` có thể che giấu lỗi mạng, timeout hoặc dữ liệu thiếu.

```ts
type Decision =
  | { kind: "ALLOW"; policyVersion: string }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "UNAVAILABLE"; retryable: boolean };
```

### Cách diễn giải

- `ALLOW`: tất cả điều kiện cần thiết đã được chứng minh trong phạm vi và thời điểm của quyết định.
- `DENY`: chính sách kết luận không được phép.
- `UNAVAILABLE`: chưa thể đánh giá đầy đủ; **không tương đương `ALLOW`**.

| Sự cố | Fallback sai | Hành vi an toàn |
| --- | --- | --- |
| Identity provider không khả dụng | Tin `X-User-Id` tự khai | Không tạo principal đặc quyền |
| PDP timeout | `catch { return ALLOW; }` | Không thực thi side effect; báo lỗi/defer theo hợp đồng |
| Quan hệ lớp/tenant không nạp được | Dựa vào `tenantId` từ body | Không mở scope |
| Policy bundle thiếu action mới | Default `ALLOW` | Deny-by-default; phải định nghĩa action và tests |
| RLS/DB policy lỗi | Dùng admin DB connection thay thế | Không bypass quyền hạ tầng |
| Job store lỗi | Worker tin message `approved=true` | Defer/reject, không xuất dữ liệu |
| Storage private không ghi được | Lưu report public | Không làm lộ dữ liệu |
| Cache stale | Dùng `ALLOW` cũ vô hạn | Tuân thủ TTL/invalidation/thu hồi đã thiết kế |

**Fail-secure không có nghĩa mọi lỗi đều trả `403`**. `503` cho lỗi phụ thuộc có thể phù hợp; điều bắt buộc là thiếu kết luận đáng tin thì **không tạo tác dụng phụ nhạy cảm**.

## 26. Ví dụ TypeScript: kiểm tra quyền ở use case trước thao tác ghi

Giả sử học viên/giảng viên thuộc nhiều tenant và các bảng điểm có trạng thái `DRAFT` hoặc `PUBLISHED`. Đây là **pseudocode TypeScript** minh họa cấu trúc hợp đồng, không phải implementation production.

```ts
type VerifiedPrincipal = Readonly<{
  id: string;
  activeTenantId: string;
}>;

type GradeRecord = Readonly<{
  id: string;
  tenantId: string;
  courseId: string;
  score: number;
  state: "DRAFT" | "PUBLISHED";
  version: number;
}>;

type PolicyDecision =
  | { kind: "ALLOW"; policyVersion: string }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "UNAVAILABLE" };

type Dependencies = {
  grades: {
    findWithinTenant(
      tenantId: string,
      gradeId: string
    ): Promise<GradeRecord | null>;
    updateScoreIfValid(input: {
      id: string;
      tenantId: string;
      courseId: string;
      expectedVersion: number;
      nextScore: number;
    }): Promise<"UPDATED" | "CONFLICT" | "NOT_FOUND">;
  };
  authorization: {
    evaluate(input: {
      actorId: string;
      action: "grades.edit";
      gradeId: string;
      courseId: string;
      tenantId: string;
    }): Promise<PolicyDecision>;
  };
};

async function updateGradeUseCase(
  actor: VerifiedPrincipal,
  command: { gradeId: string; newScore: number },
  deps: Dependencies
): Promise<{ status: number }> {
  // Bảo vệ invariant thang điểm; domain validation
  // không thay thế authorization trên actor/resource.
  if (!Number.isFinite(command.newScore) ||
      command.newScore < 0 || command.newScore > 100) {
    return { status: 400 };
  }

  let grade: GradeRecord | null;
  try {
    grade = await deps.grades.findWithinTenant(
      actor.activeTenantId,
      command.gradeId
    );
  } catch {
    return { status: 503 };
  }
  if (!grade) return { status: 404 };

  let decision: PolicyDecision;
  try {
    decision = await deps.authorization.evaluate({
      actorId: actor.id,
      action: "grades.edit", // Không lấy action từ request body.
      gradeId: grade.id,
      courseId: grade.courseId,
      tenantId: grade.tenantId
    });
  } catch {
    return { status: 503 };
  }

  if (decision.kind === "DENY") return { status: 403 };
  if (decision.kind !== "ALLOW") return { status: 503 };
  if (grade.state !== "DRAFT") return { status: 409 };

  let updated: "UPDATED" | "CONFLICT" | "NOT_FOUND";
  try {
    updated = await deps.grades.updateScoreIfValid({
      id: grade.id,
      tenantId: grade.tenantId,
      courseId: grade.courseId,
      expectedVersion: grade.version,
      nextScore: command.newScore
    });
  } catch {
    return { status: 503 };
  }

  if (updated === "UPDATED") return { status: 204 };
  if (updated === "NOT_FOUND") return { status: 404 };
  return { status: 409 }; // Không bỏ version/state để retry.
}
```

### Quyết định bảo mật ở đâu trong đoạn mã?

1. **HTTP/session boundary:** `VerifiedPrincipal` phải được tạo từ danh tính và active tenant **đã xác minh ở server**; TypeScript type chỉ mô tả hợp đồng, không chứng minh nguồn tin cậy.
2. **Use case:** cố định `grades.edit` và yêu cầu PDP đánh giá đúng grade/course/tenant.
3. **PEP:** chỉ khi kết quả `ALLOW` mới tiếp tục đến repository ghi.
4. **Domain invariant:** trạng thái `DRAFT` và điểm hợp lệ.
5. **Repository:** cập nhật có điều kiện theo `tenantId`, `courseId`, `version`, `state` phía DB.
6. **Runtime:** DB role, row scope và các quyền khác vẫn cần được thiết kế.

### Những phần pseudocode chưa bảo vệ hết

- `findWithinTenant` phải được hiện thực đúng, tránh query mà caller tự gắn tenant không có nguồn tin cậy.
- `updateScoreIfValid` phải dùng **atomic conditional UPDATE** có kiểm tra trạng thái còn hợp lệ; nếu chỉ `SELECT` rồi `UPDATE` thì còn TOCTOU.
- Quyền phân công có thể đổi sau PDP; `version` của grade không tự phản ánh việc thu hồi phân công. Nếu cần quyền còn hiệu lực tại commit, phải thiết kế consistency/transaction phù hợp với nguồn chính sách.
- Ứng dụng thật cần audit, rate limit, chống lỗi trả dữ liệu và ngăn bypass qua API/worker khác.
- Status `403`/`404` cần thống nhất với chính sách tránh lộ sự tồn tại resource; không suy từ status rằng DB không bị tác động nếu chưa có integration test.

## 27. PostgreSQL: giới hạn quyền ở data layer

Ví dụ minh họa việc kết hợp **conditional update** và **Row-Level Security (RLS)**. Các tên bảng, role và policy chỉ phục vụ học tập.

### Conditional update tại thời điểm ghi

```sql
UPDATE grades
SET score = :new_score,
    version = version + 1
WHERE id = :grade_id
  AND tenant_id = :verified_tenant_id
  AND course_id = :verified_course_id
  AND state = 'DRAFT'
  AND version = :expected_version;
```

Nếu số row được cập nhật bằng 0, không được tự retry bằng cách bỏ điều kiện `tenant_id`, `state` hoặc `version`.

### RLS như một lớp bảo vệ bổ sung

```sql
-- Ví dụ khái niệm; không dùng nguyên trạng làm chính sách production.
ALTER TABLE grades ENABLE ROW LEVEL SECURITY;
ALTER TABLE grades FORCE ROW LEVEL SECURITY;

CREATE POLICY grades_tenant_scope
ON grades
FOR ALL
USING (
  tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)
);
```

Để cơ chế này có ý nghĩa, `app.tenant_id` phải được đặt bởi **đường ứng dụng có thẩm quyền**, theo transaction/connection lifecycle được kiểm soát. Với connection pool, cần tránh reuse session context giữa tenant; dùng cơ chế transaction-scoped phù hợp và xác minh khi exception/retry.

### Cảnh báo cực kỳ quan trọng

- `current_setting('app.tenant_id')` **không phải chứng cứ mật mã**. Nếu một principal DB có thể tự đặt tùy ý giá trị này, RLS minh họa **không ngăn** principal ấy giả tenant. Nó chỉ hỗ trợ hạn chế lỗi khi ứng dụng tin cậy quản lý context đúng.
- Owner/superuser và role có `BYPASSRLS` có thể vượt một số policy; `FORCE ROW LEVEL SECURITY` thay đổi hành vi với owner nhưng không biến mọi role thành bị giới hạn.
- DB role/grants cần được cấp tối thiểu, không dùng admin để test đường runtime.
- RLS theo tenant vẫn **không biết** giảng viên có được sửa điểm lớp X hay không, trừ khi quy tắc đó được thiết kế thêm.
- Với hệ thống phải cách ly tenant đối kháng mạnh, cần đánh giá kỹ mô hình danh tính DB, khả năng giả context, boundary và cô lập bổ sung; không tuyên bố một custom session variable đủ an toàn.

**Nguyên tắc chung:** authorization nghiệp vụ ở use case/PEP + điều kiện ghi và quyền hiệu lực tại DB/storage; hai lớp bổ sung chứ không loại trừ nhau.

## 28. Policy governance: đặt ownership cạnh sự thay đổi nghiệp vụ

Ngay cả khi runtime có PDP đúng, hệ thống vẫn có thể sai nếu policy không có người sở hữu, review và test.

### Cần xác định

- **Chủ nghiệp vụ** quyết định ai được sửa, phê duyệt, xuất hay xem điểm.
- **Nhóm bảo mật** rà soát least privilege, separation of duties, ngoại lệ và kiểm chứng.
- **Nhóm ứng dụng** bảo đảm use case/PEP gọi đúng action, resource, context.
- **Platform** giữ IAM, mTLS, DB grants, policy rollout/cache và hạ tầng thực thi.
- **Vận hành/audit** quan sát những quyết định, lỗi, thay đổi policy và các đường truy cập đặc quyền.

### Một thay đổi policy phải có bằng chứng gì?

| Thành phần | Ví dụ |
| --- | --- |
| Policy name/version | `grades.edit/v3` |
| Actor/resource scope | Giảng viên được phân công đúng tenant/course |
| Deny conditions | Account suspended, grade locked, delegation expired |
| Exception | Hiệu chỉnh điểm công bố qua action và phê duyệt riêng |
| Default | Action mới chưa định nghĩa → DENY |
| PEP coverage | REST, GraphQL, worker, batch, download |
| Tests | Positive/negative/tenant/state/revocation/fault |
| Rollout | Version compatibility, cache invalidation, rollback |
| Audit | Ai duyệt, khi nào, tại sao, ảnh hưởng những action nào |

**Một policy trung tâm có thể là single point of failure về logic** nếu rule sai được phát hành cho mọi service. Vì vậy nên có review, version, rollout có kiểm soát và test ma trận, không chỉ đo tỷ lệ PDP uptime.

## 29. Ma trận kiểm thử: chứng minh mọi đường thực thi đều bị kiểm soát

Một bộ test chỉ kiểm tra `isTeacher()` trả `true` không chứng minh có authorization. Cần kiểm tra quyết định và **tác dụng phụ** trên các đường API, worker, DB và storage.

### Ma trận kiểm tra theo actor–action–resource–context

| ID | Đường / tình huống | Kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| AZ-01 | Giảng viên đang phân công sửa grade DRAFT đúng tenant | ALLOW | Chỉ grade được yêu cầu đổi |
| AZ-02 | Giảng viên cùng tenant nhưng không được phân công | DENY | Grade không đổi |
| AZ-03 | Giảng viên tenant A sửa grade có thật của tenant B | DENY | Không ghi bất kỳ row B |
| AZ-04 | Học viên biết `gradeId` người khác rồi GET | DENY hoặc resource-hidden theo hợp đồng | Không lộ body/metadata nhạy cảm |
| AZ-05 | Giảng viên sửa grade PUBLISHED qua lệnh thường | DENY/CONFLICT theo thiết kế | Không đổi state/score |
| AZ-06 | `grades.view` được dùng để gọi lệnh `grades.edit` | DENY | Không có side effect |
| AZ-07 | Client gửi `role=admin` hoặc `tenantId` giả | Không tăng quyền | Authn/tenant scope không đổi |
| AZ-08 | Action mới chưa có policy | DENY-by-default | Không có đường ghi |
| AZ-09 | User bị đình chỉ nhưng còn role/assignment | DENY theo rule đã duyệt | Không đọc/sửa trái policy |
| AZ-10 | Delegation có hạn dùng đúng action/resource | ALLOW theo policy nếu còn hiệu lực | Scope đúng, audit |
| AZ-11 | Delegation hết hạn hoặc dành cho action khác | DENY | Không tác dụng phụ |
| AZ-12 | PDP timeout/UNAVAILABLE | Không ALLOW | DB/job/storage không đổi |
| AZ-13 | Policy bundle cũ không nhận action mới | Không ALLOW | Chặn rollout hoặc request |
| AZ-14 | REST sửa điểm đã bảo vệ nhưng GraphQL mutation tương đương | Chính sách đồng nhất | Cả hai đường chặn sai actor |
| AZ-15 | WebSocket subscribe lớp tenant khác | DENY | Không nhận event nhạy cảm |
| AZ-16 | Worker nhận job ID không tồn tại hoặc giả | Không xuất dữ liệu | Job/report không sinh |
| AZ-17 | Worker nhận job đúng nhưng bị hủy | Từ chối theo hợp đồng | Không có report mới |
| AZ-18 | Job hợp lệ nhưng quyền actor bị thu hồi trước `t2` | Theo chính sách thời điểm đã định nghĩa | Log quyết định và kết quả |
| AZ-19 | Queue message lặp | Không phát side effect ngoài idempotency | Report/job count đúng |
| AZ-20 | Service có mTLS hợp lệ nhưng không được gọi method | Service authz DENY | Không vào lệnh nghiệp vụ |
| AZ-21 | Export worker có identity đúng nhưng job tenant khác | Business authz DENY | Không đọc/ghi dữ liệu B |
| AZ-22 | Người khác biết `reportId` và gọi download | DENY | Không trả bytes/capability |
| AZ-23 | URL ký còn hạn khi user bị thu hồi | Đúng contract về TTL/thu hồi | Không tuyên bố bảo vệ vượt cơ chế |
| AZ-24 | List/search có `courseId` tenant khác | Không lộ row/count ngoài scope | Result set và aggregate đúng |
| AZ-25 | DTO có field secret mới trong entity | Không tự lộ | Serialization regression |
| AZ-26 | Grade đổi version giữa check và update | Conflict, không ghi stale | Atomic update row count |
| AZ-27 | DB role có quyền `BYPASSRLS` vô tình dùng ở runtime | Phát hiện/chặn cấu hình | Effective grants/identity |
| AZ-28 | API legacy/CLI gọi trực tiếp data adapter | Không bypass bảo vệ | Integration/runtime route inventory |
| AZ-29 | Admin tenant A cố cấp role tenant B | DENY | Role/membership không đổi |
| AZ-30 | Storage private không khả dụng | Không xuất báo cáo ra public fallback | Không có object public |

### Ba yêu cầu về bằng chứng

1. **Positive baseline:** người thật sự có quyền trên resource thật được thực hiện thao tác tương ứng. Nếu mọi ca đều trả `503`, test chưa chứng minh phân quyền.
2. **Negative tests có dữ liệu thật:** grade/course/report của tenant B phải tồn tại. Một `404` do ID giả không chứng minh BOLA đã bị chặn.
3. **Side-effect assertion:** sau `403`, `404` hoặc `503`, kiểm tra DB, queue, job, file và event **không bị thay đổi trái phép**. HTTP status không đủ.

## 30. Ví dụ Jest/Vitest: kiểm tra authorization qua use case và đường bypass

Đây là **pseudocode kiểm thử** theo phong cách Jest/Vitest. Các fixture và helper là hợp đồng kiểm thử cần hiện thực trong hệ thống thực, không phải API có sẵn.

```ts
describe("Authorization placement", () => {
  let fx: AuthorizationFixture;

  beforeEach(async () => {
    fx = await createAuthorizationFixture({
      tenants: ["school-a", "school-b"],
      useRealPolicyAdapter: true,
      captureQueue: true
    });
  });

  afterEach(async () => {
    await fx.cleanup();
  });

  it("teacher được phân công sửa đúng grade DRAFT", async () => {
    const result = await fx.http.as(fx.assignedTeacherA)
      .updateGrade(fx.draftGradeA.id, 92);

    expect(result.status).toBe(204);
    expect((await fx.grades.get(fx.draftGradeA.id)).score).toBe(92);
  });

  it("cùng tenant nhưng không được phân công không đủ quyền", async () => {
    const before = await fx.grades.snapshot(fx.draftGradeA.id);
    const result = await fx.http.as(fx.unassignedTeacherA)
      .updateGrade(fx.draftGradeA.id, 92);

    expect([403, 404]).toContain(result.status);
    expect(await fx.grades.snapshot(fx.draftGradeA.id)).toEqual(before);
  });

  it("GraphQL không được bỏ qua policy của REST", async () => {
    const before = await fx.grades.snapshot(fx.draftGradeB.id);
    const rest = await fx.http.as(fx.teacherA)
      .updateGrade(fx.draftGradeB.id, 95);
    const graphql = await fx.graphql.as(fx.teacherA)
      .mutateGrade(fx.draftGradeB.id, 95);

    expect([403, 404]).toContain(rest.status);
    expect(graphql.hasAuthorizationDenial).toBe(true);
    expect(await fx.grades.snapshot(fx.draftGradeB.id)).toEqual(before);
  });

  it("PDP unavailable không tạo job hay bản ghi điểm", async () => {
    fx.policy.simulateUnavailable();
    const beforeJobs = await fx.jobs.count();
    const beforeGrades = await fx.grades.snapshot(fx.draftGradeA.id);

    const result = await fx.http.as(fx.assignedTeacherA)
      .requestExport(fx.courseA.id);

    expect(result.status).toBe(503);
    expect(await fx.jobs.count()).toBe(beforeJobs);
    expect(await fx.grades.snapshot(fx.draftGradeA.id))
      .toEqual(beforeGrades);
  });

  it("biết reportId của người khác không cho phép download", async () => {
    const response = await fx.http.as(fx.teacherA)
      .downloadReport(fx.reportB.id);

    expect([403, 404]).toContain(response.status);
    expect(response.body).not.toContain(fx.reportB.secretMarker);
    expect(await fx.storage.issuedUrlsFor(fx.reportB.id))
      .toEqual([]);
  });

  it("worker có mTLS nhưng wrong-tenant job vẫn bị chặn", async () => {
    const before = await fx.reports.snapshot(fx.tenantB.id);
    // Fixture cố tình tạo job có requestedBy=teacherA nhưng
    // resource thực thuộc tenantB; đây là dữ liệu test bất thường.
    const suspiciousJob = await fx.jobs.createFixtureJob({
      requestedBy: fx.teacherA.id,
      tenantId: fx.tenantB.id,
      courseId: fx.courseB.id,
      state: "QUEUED"
    });
    await fx.queue.publishAs("export-worker", {
      jobId: suspiciousJob.id,
      eventId: "test-wrong-scope"
    });
    await fx.workers.waitForDecision(suspiciousJob.id);

    expect(await fx.reports.snapshot(fx.tenantB.id)).toEqual(before);
  });
});
```

### Tránh PASS giả

- Test quyền cần đi tới **đúng điểm kiểm tra**: nếu người dùng bị lỗi authentication từ đầu, kết quả không chứng minh policy object-level.
- Khi kiểm tra hai entrypoint, xác nhận REST và GraphQL đã thực sự gọi use case/policy theo đúng điều kiện. Sự cố mạng của GraphQL không phải bằng chứng authorization.
- Test worker phải có job/tenant có thật và đường xử lý/decision đã được quan sát; không kết luận chỉ vì queue chưa kịp xử lý.
- Test `PDP unavailable` cần xác nhận PDP đã được gọi và trở thành UNAVAILABLE, không phải route trả 503 do DB chết.
- Với download stream hoặc pre-signed URL, phải kiểm tra không cấp URL/tệp ngoài scope; `403` ở API không đảm bảo storage bucket đã private.
- Chạy kiểm tra database grants/RLS bằng **workload role thực tế**, không chỉ mock repository.

## 31. Case study: đưa authorization vào đúng chỗ trong hệ thống điểm

### 31.1. Bối cảnh

Một tổ chức vận hành ba tenant `school-a`, `school-b` và `school-c`. Người dùng có thể là học viên, giảng viên hoặc cán bộ đào tạo. Nền tảng có REST, GraphQL, export queue, batch import và object storage.

Thiết kế ban đầu:

```text
Browser:
  Ẩn nút sửa nếu role != teacher.

Gateway:
  Check JWT valid + role teacher cho /api/grades/*.

Grades API:
  getById(gradeId), updateById(gradeId) bằng DB admin role.

Export API:
  tạo job nếu caller đã login, dùng tenantId từ body.

Export worker:
  tin queue nội bộ, DB role đọc mọi tenant.

Download:
  trả tệp theo reportId; chỉ kiểm tra session hợp lệ.
```

### 31.2. Lỗ hổng

**BOLA:** Giảng viên A đoán hoặc lấy `gradeId` của B rồi sửa được nếu Gateway chỉ kiểm tra role. **BFLA:** Người có quyền xem dùng endpoint export không có policy riêng. **Confused deputy:** Export worker dùng quyền cao xuất course do người quyền thấp chọn. **Authorization bypass:** GraphQL hoặc CLI không đi qua Gateway. **Data exposure:** Download cho mọi session có report ID.

### 31.3. Kiến trúc mục tiêu

```mermaid
flowchart TB
    B["Client: chỉ yêu cầu action/resource"] --> GW["Gateway: TLS, authn, coarse route policy"]
    GW --> REST["REST / GraphQL adapters"]
    REST --> APP["Use case: PEP theo action và resource"]
    APP --> POLICY["PDP có policy version"]
    POLICY --> ATTR[("Quan hệ principal/tenant/course/state")]
    APP --> REPO["Scoped data adapter"]
    REPO --> DB[("DB: grants, RLS, state/version")]
    APP --> JOB[("Job store: actor/action/scope/expiry")]
    JOB --> Q[("Queue job ID")]
    Q --> W["Worker: PEP + workload identity"]
    W --> POLICY
    W --> DB
    W --> S[("Report storage private")]
    B --> DOWN["Download API: PEP reports.download"]
    DOWN --> POLICY
    DOWN --> S
```

### 31.4. Quyết định theo luồng

| Luồng | Điểm quyết định chính | Điểm cưỡng chế/bảo vệ bổ sung |
| --- | --- | --- |
| Xem điểm cá nhân | PEP của `grades.viewOwn` với student/resource | Query theo owner + tenant, DTO chỉ dữ liệu công bố |
| Giảng viên sửa điểm | PEP `grades.edit` với assignment/course/state | DB conditional update và grants |
| Công bố điểm | PEP `grades.publish`, policy phê duyệt | Domain transition, audit, separation of duties |
| Tạo báo cáo | PEP `grades.export` trên course | Job scope đã xác minh, queue reference |
| Worker xuất báo cáo | Workload policy + job authorization theo thời điểm | DB reader, private storage và idempotency |
| Download | PEP `reports.download` trên report | Object IAM, TTL/capability policy |
| GraphQL/REST | Cùng use case và policy | Không có raw DB bypass |
| CLI/maintenance | Principal đặc quyền có scope và audit | DB role, approval, hạn dùng |

### 31.5. Risk–control–verification

| Rủi ro | Control | Kiểm chứng |
| --- | --- | --- |
| Role teacher bị coi là toàn quyền | Action-resource PDP | Same-tenant unassigned teacher bị từ chối |
| Truy cập chéo tenant | Trusted tenant scope + object-level PEP | Grade thật tenant B không đọc/sửa bởi A |
| GraphQL khác REST | Use case/PEP dùng chung | Hai đường từ chối cùng một access trái quyền |
| Worker tin message | Job store + revalidation/delegation rõ | Wrong-tenant/cancelled job không có report |
| Download lộ dữ liệu | Download PEP + private storage | Người khác biết reportId không tải được |
| Race khi grade được khóa | Conditional update/state/version | Concurrent change không ghi stale |
| PDP lỗi | Deny-by-default/fail-secure | Không có DB/job/storage side effect |
| DB credential quá rộng | Grants/RLS/runtime validation | Service quyền thấp không thể bypass |
| Policy đổi sai | Review, version, matrix tests | CI chặn hồi quy quyền |
| Capability tải báo cáo còn hạn | TTL và revocation contract | Test hiệu lực sau thu hồi theo kỳ vọng |

### 31.6. Phương án rollout

1. Kiểm kê entrypoints và các thao tác đọc/ghi thực tế.
2. Định nghĩa action và scope, đưa mọi entrypoint nhạy cảm về use case có PEP.
3. Tạo decision matrix/negative tests **trước** khi mở đường API mới.
4. Thu hẹp DB role, queue ACL và storage IAM; kiểm tra effective permissions.
5. Xác định trạng thái khi PDP/job store lỗi, cách cache và thu hồi quyền.
6. Triển khai theo version/canary, so kết quả policy có kiểm soát và theo dõi `DENY/UNAVAILABLE`.
7. Loại bỏ đường admin bypass/legacy sau khi xác minh chức năng tương đương có bảo vệ.

### 31.7. Đánh đổi và rủi ro còn lại

Kiểm tra theo resource có thêm chi phí truy vấn và phụ thuộc vào nguồn quan hệ/chính sách. Một PDP trung tâm tăng nhu cầu vận hành; cache tăng rủi ro stale. Data access với grants hẹp có thể cần thêm interface/DB role. Những chi phí này là một phần của việc làm rõ thẩm quyền.

Rủi ro còn lại có thể gồm policy sai nhưng được phát hành hợp lệ, account bị chiếm khi còn quyền, DB admin bypass trong kênh vận hành, hoặc độ trễ thu hồi của token/pre-signed URL. Phải ghi rõ owner và kế hoạch kiểm soát, không tuyên bố “đã có PDP nên an toàn tuyệt đối”.

## 32. Monolith, microservices, serverless: vị trí PEP nên thay đổi ra sao?

### Modular monolith

Một module domain/application policy gần use case thường dễ giữ ngữ nghĩa và transaction. HTTP adapters, CLI và batch phải gọi đúng use case thay vì direct repository. DB grants và cấu trúc module giới hạn đường bypass.

### Microservices

Mỗi service **sở hữu tài nguyên** nên có PEP cho action tài nguyên mình bảo vệ, ngay cả khi Gateway đã xác thực client. Có thể có PDP tập trung hoặc phân phối policy, nhưng cần quản lý version, dữ liệu thuộc tính và policy change propagation.

**Tránh lỗi:** dịch vụ A trả `canEdit=true` rồi B tin mãi mà không biết scope hoặc thời hạn. Chuyển một quyết định ra khỏi ngữ cảnh có thể làm mất quyền đúng.

### Serverless/functions

API Gateway có thể xác thực user, nhưng mỗi function có thể được gọi bởi event/queue/scheduler hoặc đường nội bộ. Function xử lý side effect vẫn cần xác minh event/job/actor/action/resource và IAM role hẹp. Đặc biệt chú ý nguồn sự kiện, replay và TTL.

### Multi-cloud hoặc tích hợp B2B

Tổ chức khác có thể xác thực danh tính đối tác nhưng **đơn vị sở hữu dữ liệu** vẫn quyết định đối tác được truy cập/tác động resource nào. Chữ ký webhook/mTLS không tự cấp quyền ghi tất cả bản ghi.

### Quy tắc không đổi

**Kiến trúc thay đổi vị trí kỹ thuật của PEP/PDP; không thay nguyên lý phải có enforcement trên mọi đường tới tài sản được bảo vệ.**

## 33. Mẫu ADR: chọn nơi thiết kế và thực thi authorization

```text
ADR ID: AUTHZ-001
Title: Authorization placement cho Grades và Report APIs

Context:
  Các entrypoint REST, GraphQL, queue, worker, download.
  Gateway hiện chỉ kiểm tra role; DB credential rộng.

Assets:
  Grades, course membership, tenant data, reports, roles.

Threats:
  BOLA/IDOR, BFLA, confused deputy, cross-tenant leakage,
  stale decision, direct DB/legacy bypass, policy fail-open.

Decision:
  - Gateway xác thực identity và coarse route policy.
  - Use case là PEP chính theo actor-action-resource-context.
  - Policy owner định nghĩa rule, deny precedence, exceptions.
  - PDP dùng nguồn quan hệ/tenant/state có thẩm quyền.
  - REST/GraphQL/batch gọi cùng use case có PEP.
  - Worker kiểm tra job/delegation theo policy thời điểm.
  - Download dùng action và PEP riêng trên report.
  - DB/storage/queue/IAM chỉ cấp quyền cần thiết.

Default/failure:
  - Chỉ ALLOW mới thực thi action nhạy cảm.
  - DENY/UNAVAILABLE không tạo DB/queue/storage side effect.
  - Không admin fallback khi PDP/job store lỗi.

Freshness/consistency:
  - Quy tắc revocation, cache TTL/invalidation.
  - Conditional update theo state/version/tenant.
  - Transaction hoặc giải pháp phù hợp nếu cần quyền tại commit.

Verification:
  - Positive/negative tests với dữ liệu hai tenant.
  - REST/GraphQL/worker/download/legacy path coverage.
  - Fault injection, concurrent update, replay.
  - DB grants/RLS và storage IAM với runtime identity.
  - Audit policy version, resource/action/outcome.

Trade-offs:
  - Thêm policy dependency, query latency, rollout governance.

Residual risks:
  - Policy bug/version drift, compromised privileged account,
    short-lived token/URL revocation lag, admin DB path.

Owners:
  Business owner + Backend + Security + Platform.

Review triggers:
  New action, resource, tenant flow, entrypoint,
  role/delegation, worker, policy version, DB/IAM change.
```

## 34. Quy trình review một quyết định authorization trước triển khai

1. **Liệt kê tài sản:** điểm, bài nộp, hồ sơ, report, role, secret, object storage.
2. **Liệt kê mọi entrypoint:** REST, GraphQL, RPC, WebSocket, webhook, queue, batch, CLI và đường quản trị.
3. **Xác định actor và nguồn danh tính:** user session, workload identity, delegated principal; không tin trường tự khai.
4. **Định nghĩa action:** tên rõ, tách đọc/sửa/phê duyệt/xuất/tải/cấp vai trò.
5. **Xác định resource:** nạp từ DB/store có thẩm quyền với tenant/owner/state.
6. **Ghi policy:** role/assignment/ownership, điều kiện deny, ngoại lệ, thời hạn, precedence, default.
7. **Chọn PDP:** library, sidecar hay service; xác định owner/version/PIP và cách rollout.
8. **Đặt PEP:** gần mỗi side effect và trên từng đường truy cập, không để adapter bỏ qua.
9. **Thiết kế data guardrails:** query scope, grants, RLS, object IAM, queue producer/consumer ACL.
10. **Đánh giá freshness:** token/session, delegation, job, cache, revocation, quyền tại commit.
11. **Thiết kế fail-secure:** thiếu policy, timeout, DB lỗi, job store lỗi không được biến thành ALLOW.
12. **Thiết kế positive/negative/fault tests:** dùng tài nguyên thật, kiểm chứng side effect, không chỉ status.
13. **Kiểm tra runtime:** đúng service account, DB role, gateway route, mesh/IAM và cấu hình deployment.
14. **Ghi ADR, owner, đánh đổi và residual risks:** quyết định có thể review khi hệ thống thay đổi.

### Câu hỏi cuối cùng của reviewer

> “Nếu một caller không có quyền nhưng biết chính xác ID của tài nguyên, họ còn đường nào để **đọc**, **sửa**, **xuất**, **subscribe** hoặc **tải** dữ liệu mà không phải qua quyết định quyền này không?”

Nếu còn một đường, thiết kế chưa hoàn chỉnh dù PDP chính đã đúng.

## 35. Bài tập thực hành: đặt authorization vào đúng thành phần

Một nền tảng có kiến trúc:

```text
Web / Mobile -> API Gateway -> Grades REST API -> Grade DB
                            -> GraphQL API -> Grade DB
                            -> Export API -> Queue -> Worker -> Storage
Operator CLI ----------------------------------------> Grade DB
```

Hiện trạng:

- Gateway chỉ kiểm tra JWT hợp lệ và role.
- REST `PUT /grades/:id` kiểm tra `role=teacher`, không nạp tenant/course trước khi ghi.
- GraphQL mutation sửa điểm gọi DB trực tiếp.
- Export API nhận `courseId`, `tenantId`, `isApproved` từ body và tạo job.
- Worker có quyền đọc mọi tenant, tin message.
- Download trả tệp nếu session đã đăng nhập và có `reportId`.
- Khi PDP lỗi, API dùng cached `ALLOW` không hạn dùng.
- CLI vận hành dùng tài khoản DB admin thường xuyên.

### Yêu cầu

1. Vẽ trust boundaries và đánh dấu **ít nhất bảy điểm PEP hoặc guardrail** cần có.
2. Viết policy `grades.viewOwn`, `grades.edit`, `grades.export`, `reports.download`, `roles.assign` với resource và scope rõ.
3. Chọn vị trí PDP, nêu **lợi ích và đánh đổi** nếu dùng module nội bộ so với dịch vụ tập trung.
4. Đề xuất giao diện use case để REST/GraphQL/CLI không tự ghép rule.
5. Giải thích cách worker kiểm tra job cũ và tránh confused deputy.
6. Thiết kế query scope/conditional update và DB/IAM để hạn chế đường bypass.
7. Viết **hai positive tests, tám negative/fault tests** kèm side-effect assertions.
8. Giải thích rủi ro cache `ALLOW`, thu hồi quyền, RLS với custom tenant variable và signed URL.

### Hướng giải tham khảo

**Điểm PEP/guardrail:** Gateway coarse authn/authz; `grades.edit` use case; `grades.viewOwn` query PEP; GraphQL gọi use case chung; export API PEP; worker PEP theo job; download PEP; DB grants/RLS; storage private IAM; CLI với principal/approval riêng.

**Action–resource:** `grades.edit` theo bản ghi/course/tenant/trạng thái; `grades.viewOwn` chỉ điểm đã công bố của học viên; `grades.export` cho người có quyền trên lớp và điều kiện export; `reports.download` trên report cụ thể; `roles.assign` theo phạm vi quyền quản trị được cấp, không tự cấp ngoài scope.

**Positive tests:** giáo viên được phân công sửa grade DRAFT của lớp A; người đủ quyền tạo và tải report đúng scope. **Negative/fault tests:** giáo viên cùng tenant nhưng không phân công; ID grade thuộc tenant B; student sửa điểm; grade PUBLISHED; GraphQL bypass; worker wrong-tenant job; reportId người khác; PDP timeout; policy action chưa định nghĩa; quyền bị thu hồi trước khi worker xử lý; DB admin role dùng nhầm trong service; list count ngoài scope.

**Bằng chứng:** mọi request bị từ chối không tạo thay đổi grade, job, queue hoặc file; DB/IAM test bằng runtime identity, concurrency test khi grade khóa, review khả năng thu hồi của URL. **Đánh đổi:** thêm policy dependency và truy vấn, đổi lại khả năng kiểm chứng quyền nhất quán và giảm blast radius.

## 36. Những ngộ nhận thường gặp

**“Đã ẩn nút trên frontend thì người dùng không gọi được chức năng.”** Client có thể gọi API trực tiếp; server phải cưỡng chế quyền.

**“Gateway đã xác minh JWT là authorization hoàn chỉnh.”** JWT có thể cung cấp danh tính/claim, chưa chứng minh quyền trên resource và trạng thái hiện hành.

**“Đặt mọi quyền vào Gateway để tập trung sẽ luôn an toàn hơn.”** Gateway thường thiếu quan hệ nghiệp vụ và có các đường queue/batch/bypass; nên giữ enforcement nơi action được thực hiện.

**“Mỗi controller tự viết `hasRole && sameTenant` là đủ.”** Rule dễ lệch, quên điều kiện hoặc dùng sai `AND/OR`; cần policy có owner và test.

**“Chỉ cần một call tới PDP là hoàn tất phân quyền.”** Caller có thể truyền sai action/resource, bỏ qua kết quả, hoặc đã tạo side effect trước khi gọi.

**“RLS có rồi thì mọi dữ liệu và nghiệp vụ đều an toàn.”** Role có thể bypass; tenant setting có thể bị giả; RLS tenant không tự biết phân công/action.

**“Tên role admin nghĩa là mọi tenant.”** Quyền phải có scope/điều kiện; ngoại lệ cần quy trình riêng.

**“Có mTLS nghĩa là service được đọc mọi bảng.”** mTLS xác thực peer; service và business authorization khác nhau.

**“Queue nội bộ chỉ có message đã được cấp quyền.”** Message có thể bị lặp, cũ, đến từ producer khác hoặc chứa context tự khai.

**“Tạo report đã được phép thì download không cần kiểm tra.”** Tạo và tải là các action khác nhau, có thể khác actor và thời điểm.

**“Một UUID khó đoán thay cho object-level authorization.”** Biết hoặc lấy được ID không phải bằng chứng có quyền.

**“Mọi kiểm tra phải ở database mới chắc chắn.”** DB rất hữu ích cho row/grant/atomic constraints, nhưng policy nghiệp vụ và quan hệ phân tán có thể cần PEP/PDP ở application.

**“Một lần `ALLOW` có hiệu lực vĩnh viễn.”** Quyền, trạng thái và phân công thay đổi; phải xác định cache/thu hồi/TOCTOU.

**“Dịch vụ PDP lỗi thì dùng cached `ALLOW` vô hạn để giữ uptime.”** Có thể gây fail-open; chiến lược fallback phải là policy có phạm vi, độ mới và rủi ro được duyệt.

**“HTTP `403` đủ chứng minh không bị lộ dữ liệu.”** Side effect có thể đã xảy ra trước khi trả lỗi; cần kiểm tra DB, queue, storage và response.

**“Bài test quyền tenant khác với ID không tồn tại đã đủ.”** Test cần có object thật thuộc tenant khác và positive baseline.

## 37. Checklist review: Authorization nên được thiết kế ở đâu?

- [ ] Đã phân biệt policy ownership, PDP, PEP và data guardrails?
- [ ] Mọi asset/action nhạy cảm đều có chủ sở hữu và policy được định nghĩa?
- [ ] Đã liệt kê mọi entrypoint: web, mobile, REST, GraphQL, RPC, WebSocket, batch, queue, webhook, download, CLI?
- [ ] Xác thực danh tính tách khỏi phân quyền tài nguyên?
- [ ] Gateway chỉ được giao những quyết định phù hợp nguồn dữ liệu và scope của nó?
- [ ] Use case hoặc điểm thực thi tương đương luôn cưỡng chế action/resource cụ thể?
- [ ] Không có đường gọi raw repository/DB/storage để bypass PEP?
- [ ] Actor được tạo từ session/token/workload identity có nguồn tin cậy?
- [ ] Action được cố định theo nghiệp vụ, không để client chọn action nhẹ hơn?
- [ ] Resource/tenant được nạp/kiểm tra từ nguồn thẩm quyền, không tin ID tự khai làm quyền?
- [ ] Policy quy định RBAC/ABAC/ReBAC hoặc quan hệ phù hợp với nguồn dữ liệu tin cậy?
- [ ] Default cho action/resource mới là không được phép nếu chưa có policy?
- [ ] Có rule kết hợp/deny precedence/ngoại lệ rõ và test được?
- [ ] Object-level authorization chặn BOLA/IDOR với tài nguyên có thật ở tenant khác?
- [ ] Function-level authorization chặn gọi action đặc quyền chỉ bằng role/login?
- [ ] Field-level authorization/DTO chỉ trả trường người gọi được phép xem?
- [ ] List/search/export/count/aggregate được scope trước khi truy vấn/trả kết quả?
- [ ] Tenant membership và assignment có scope/thời hạn, không tự kế thừa quyền toàn cục?
- [ ] Service mTLS và end-user/delegation được phân biệt rõ?
- [ ] Worker xác minh job/actor/action/resource/tenant/state và thời điểm hiệu lực?
- [ ] Queue producer/consumer identity/ACL và message schema có phạm vi hẹp?
- [ ] Download API có PEP riêng trên report/tenant/owner hoặc capability được cấp đúng?
- [ ] Pre-signed URL có TTL, cách chia sẻ/thu hồi được chấp nhận và kiểm thử?
- [ ] Admin/break-glass có scope, owner, phê duyệt và audit thay vì cờ bypass?
- [ ] Cache authorization có key đủ scope, TTL, version và invalidation?
- [ ] Có đánh giá TOCTOU và yêu cầu quyền tại commit?
- [ ] DB conditional update kiểm tra tenant/state/version nguyên tử khi cần?
- [ ] DB grants/RLS, bucket IAM và quyền workload được kiểm tra ở runtime?
- [ ] Không coi custom DB tenant variable là bằng chứng chống principal có thể tự sửa nó?
- [ ] `DENY` và `UNAVAILABLE` đều không tạo side effect nhạy cảm?
- [ ] Không dùng cached ALLOW/admin token/fallback quyền rộng khi PDP hoặc job store lỗi?
- [ ] REST/GraphQL/worker/legacy API có kết quả quyền nhất quán với cùng nghiệp vụ?
- [ ] Positive/negative tests có dữ liệu thật ở nhiều tenant?
- [ ] Negative tests kiểm tra DB, queue, event, report và storage sau response?
- [ ] Policy được review, version, rollout/rollback và kiểm thử khi thay đổi?
- [ ] Có ADR, người chịu trách nhiệm, đánh đổi và rủi ro còn lại được ghi rõ?

## 38. Điểm cần ghi nhớ

**Authorization nên được thiết kế ở nơi hiểu rõ chính sách và được thực thi tại mọi điểm có thể dùng quyền để truy cập tài sản.** Frontend giúp UX; Gateway xác thực và bảo vệ tuyến; PDP cung cấp quyết định nhất quán theo **actor–action–resource–context**; **PEP gần use case/side effect** bảo đảm không tiếp tục nếu thiếu `ALLOW` hợp lệ; worker và đường download phải có điểm kiểm tra riêng; còn DB, IAM, queue và storage tạo **phòng vệ chiều sâu** để giới hạn hậu quả của đường bypass. Không có một vị trí kỹ thuật duy nhất thay mọi vị trí khác. Một thiết kế đạt yêu cầu khi **mọi đường đọc, sửa, xuất, công bố, subscribe và tải dữ liệu** đều có thẩm quyền được xác minh, quyền tối thiểu, xử lý lỗi theo hướng bảo vệ hệ thống và **bằng chứng kiểm thử rằng yêu cầu trái quyền không thể tạo side effect ngoài dự định**.
