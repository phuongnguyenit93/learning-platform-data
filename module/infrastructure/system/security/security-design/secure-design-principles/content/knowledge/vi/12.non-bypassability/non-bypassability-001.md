# Non-bypassability là gì? Thiết kế kiểm soát bảo mật không thể bị đi vòng

Một hệ thống có thể triển khai xác thực mạnh, bộ phân quyền và tường lửa, nhưng vẫn để lộ dữ liệu nếu tồn tại **một đường truy cập không đi qua kiểm soát bắt buộc**. Ví dụ, API đọc hóa đơn kiểm tra quyền của người dùng, trong khi một endpoint xuất tệp cũ chỉ cần biết `invoiceId`; hoặc gateway chặn request trái phép nhưng worker xử lý message trực tiếp từ hàng đợi không kiểm tra phạm vi dữ liệu. Đây là những tình huống **bypass**: tác nhân đạt được kết quả nhạy cảm qua một đường không được kiểm soát đúng mức.

**Non-bypassability (không thể đi vòng cơ chế bảo vệ)** là thuộc tính thiết kế yêu cầu **mọi đường có thể thực hiện thao tác chịu kiểm soát đều phải tuân thủ chính sách bảo mật tương ứng**. Không được tồn tại đường gọi trực tiếp, đường nội bộ, chức năng cũ, tác vụ nền hay phương án “dự phòng” có thể tạo cùng tác dụng phụ nhưng bỏ qua việc kiểm tra bắt buộc.

Trong module **Secure Design Principles**, non-bypassability bổ sung cho **least privilege, secure defaults, fail secure, defense in depth** và **giảm attack surface**. Khi xác định **trust boundaries (ranh giới tin cậy)** và đánh giá quyết định kiến trúc trước triển khai, câu hỏi trọng tâm không chỉ là *“đã có cơ chế bảo vệ chưa?”* mà còn là **“có cách nào đạt cùng kết quả mà không đi qua cơ chế đó không?”**

**Sau bài học, người học có thể**: định nghĩa non-bypassability và complete mediation; phân biệt xác thực, phân quyền và cưỡng chế chính sách; lập bản đồ các đường vào tài nguyên; tìm đường bypass qua API, worker, dữ liệu, cloud và vận hành; thiết kế kiểm soát theo ranh giới; và xác minh bằng test rằng cả đường hợp lệ lẫn đường đi vòng đều bị xử lý đúng.

## 1. Non-bypassability và Complete Mediation

Non-bypassability thường được giải thích cùng nguyên tắc **Complete Mediation**: **mọi lần truy cập chịu kiểm soát phải được kiểm tra quyền một cách phù hợp**, thay vì chỉ kiểm tra lần đầu rồi mặc nhiên tin mọi lần sau.

Để hiểu đúng, cần tách ba khái niệm:

- **Subject (chủ thể):** người dùng, dịch vụ, workload, tiến trình hoặc hệ thống muốn thao tác.
- **Object (đối tượng):** hóa đơn, tệp, cơ sở dữ liệu, khóa bí mật, tài khoản, API hoặc tài nguyên cần bảo vệ.
- **Operation (hành động):** đọc, cập nhật, xóa, phê duyệt, xuất dữ liệu, thay cấu hình hoặc cấp quyền.

Một quyết định truy cập cần đánh giá quan hệ **subject – operation – object – context**. Ví dụ, người dùng A được phép đọc hóa đơn 42 của tenant A, nhưng không vì thế được xuất toàn bộ hóa đơn, sửa hạn mức hay đọc hóa đơn tenant B.

**Non-bypassability** tập trung vào kiến trúc: *mọi cách đến được đối tượng hoặc tác dụng phụ phải tuân thủ chính sách*. **Complete Mediation** tập trung vào vòng đời truy cập: *kiểm tra tại những lần sử dụng có ý nghĩa, bao gồm thay đổi tài nguyên, quyền hoặc ngữ cảnh*. Hai ý này liên quan chặt chẽ nhưng không đồng nghĩa rằng phải gọi policy server qua mạng ở mọi thao tác đọc byte.

### Ví dụ dễ hiểu

| Trường hợp | Có đạt non-bypassability? | Vì sao? |
| --- | --- | --- |
| Người dùng chỉ có thể đọc hồ sơ qua API luôn kiểm tra quyền theo đối tượng | Có thể, nếu không tồn tại đường khác bỏ qua | Cần xét thêm export, link tệp, DB và tác vụ nền |
| Frontend ẩn nút xóa, nhưng `DELETE /items/{id}` không kiểm tra quyền | **Không** | Có thể gọi API trực tiếp |
| API xác thực ở gateway, nhưng backend tin header `X-User-Role` do client tự gửi | **Không** | Có đường đi vòng nguồn quyền đáng tin |
| Worker có quyền ghi DB và chấp nhận job từ nguồn không được kiểm chứng | **Không** | Có thể tạo side effect mà không cần luồng API hợp lệ |
| Policy được áp dụng tại PEP không thể bị client bỏ qua, DB dùng quyền hạn chế, job được xác minh | Có cơ sở tốt hơn | Vẫn phải kiểm chứng mọi route, cấu hình và quyền hiệu dụng |

**Lưu ý quan trọng:** một lời tuyên bố “không thể bypass” là **thuộc tính cần chứng minh trong phạm vi threat model đã xác định**, không phải bảo đảm toán học rằng mọi tấn công đều bất khả thi. Cần nói rõ đối tượng, hành động, các tác nhân, quyền của họ và đường truy cập được xét.

## 2. Liên hệ với Reference Monitor

Khái niệm **reference monitor** mô tả cơ chế trung gian kiểm soát việc chủ thể truy cập đối tượng bảo vệ. Một reference monitor lý tưởng có những thuộc tính truyền thống:

1. **Complete mediation:** mọi truy cập thuộc phạm vi bảo vệ được kiểm tra qua cơ chế.
2. **Tamper resistance:** cơ chế không dễ bị chủ thể không được phép sửa, vô hiệu hoặc thay chính sách.
3. **Verifiability:** cơ chế đủ nhỏ, rõ ràng và có cấu trúc để có thể phân tích, kiểm tra đúng đắn.

Trong kiến trúc hiện đại, reference monitor có thể là **tập hợp thành phần kiểm soát được thiết kế rõ**, không nhất thiết là một hàm hoặc một máy chủ duy nhất. Ví dụ: middleware/API làm **Policy Enforcement Point (PEP)**, bộ ra quyết định **Policy Decision Point (PDP)**, cùng chính sách giới hạn dữ liệu ở database và quyền hạ tầng.

### PEP và PDP làm gì?

| Thành phần | Vai trò | Điều cần kiểm tra |
| --- | --- | --- |
| **PEP** | Chặn hoặc cho phép thao tác dựa trên quyết định hợp lệ | Mọi đường nhạy cảm đều đi qua PEP hoặc kiểm soát tương đương được xác minh |
| **PDP** | Đánh giá chính sách trên subject, action, object và context | Kết quả có ngữ nghĩa rõ `Permit`, `Deny`, `Indeterminate` |
| **Identity provider** | Xác thực danh tính, cung cấp thuộc tính đáng tin | PEP không lấy role/tenant từ client tự khai |
| **Policy administration** | Cập nhật quy tắc và quyền | Người dùng thường không thể tự đổi chính sách để bỏ chặn |
| **Data/execution layer** | Thực hiện thao tác trên dữ liệu hoặc hệ thống ngoài | Quyền hiệu dụng chỉ đủ cho phạm vi nhiệm vụ; không có đường thực thi toàn quyền không kiểm chứng |

**PEP có thể nằm tại nhiều điểm**: API, service, DB, storage, proxy hoặc nơi thực thi tác vụ. Trách nhiệm của thiết kế là xác định **điểm nào thực sự cưỡng chế thuộc tính nào** và bảo đảm các đường thay thế không bỏ qua chốt bắt buộc.

### Không nhầm “một chốt duy nhất” với “không thể bypass”

Một API gateway duy nhất có thể giúp thống nhất xác thực, nhưng nếu service nội bộ được gọi trực tiếp qua mạng, worker xử lý message hoặc tài khoản DB được sử dụng ngoài API, gateway **không nằm trên tất cả đường thực thi**. Tính không thể bypass không được chứng minh chỉ bằng việc đặt một hộp “Security Gateway” trên sơ đồ.

Ngược lại, đặt 10 lớp middleware trùng chức năng mà chúng cùng tin `role` do client gửi cũng không tạo phòng vệ độc lập. **Mọi đường có hiệu lực**, **nguồn thông tin đáng tin** và **quyền thực thi** quan trọng hơn số lớp hiển thị.

## 3. Phân biệt bypass với truy cập được cấp quyền hợp lệ

Không phải mọi đường đi khác nhau đều là bypass. Một admin có thể có tuyến vận hành đặc biệt được phê duyệt; worker có thể có danh tính dịch vụ riêng; một signed URL có thể cấp quyền đọc đúng đối tượng và thời hạn. Các đường này có thể là **luồng được thiết kế hợp lệ**, với điều kiện chính sách và kiểm soát tương ứng được thực thi.

| Tình huống | Bypass hay ngoại lệ hợp lệ? | Điểm quyết định |
| --- | --- | --- |
| Client gọi trực tiếp API thay vì bấm nút trên web | Không tự động là bypass | API có thực thi cùng authorization bắt buộc không? |
| Người hỗ trợ dùng endpoint quản trị theo ticket được duyệt | Có thể hợp lệ | Có xác thực, giới hạn phạm vi, thời hạn, audit và thẩm quyền không? |
| Một script trực tiếp sửa cờ `approved` trong DB vì “khẩn cấp” | Thường là bypass nếu nằm ngoài chính sách | Có kiểm soát ngoại lệ được thiết kế và giám sát hay không? |
| Tài khoản dịch vụ xuất hóa đơn theo job đã được cấp phép | Có thể hợp lệ | Worker có xác minh job và dùng quyền hẹp không? |
| URL tải tệp có token được ký, phạm vi hẹp và hết hạn | Có thể là capability được thiết kế | Ai được phát hành, quyền cấp là gì, khi nào hết hạn/thu hồi? |
| Ẩn một route nội bộ, không kiểm tra quyền vì “không ai biết” | Bypass có thể xảy ra | Kiến thức về route không phải chứng cứ được cấp quyền |

Một **ngoại lệ** phải là phần minh bạch của chính sách: có owner, điều kiện kích hoạt, giới hạn quyền, dấu vết và khả năng kiểm thử. Một **đường bypass** là đường cho phép đạt tác dụng nhạy cảm **mà không đáp ứng những điều kiện đáng lẽ bắt buộc**.

## 4. Cách mô tả bất biến không thể bypass

Trước khi triển khai, hãy viết yêu cầu dưới dạng **bất biến có thể kiểm chứng**:

> **NB-01:** Mọi cách đọc hóa đơn đều yêu cầu danh tính và quyền `invoice.read` hợp lệ trên chính hóa đơn đó, hoặc cơ chế capability được chấp thuận rõ ràng cho trường hợp tải tệp.

> **NB-02:** Mọi cách tạo lệnh xuất dữ liệu đều yêu cầu `invoice.export` trên tài nguyên và tenant được xác minh; việc có `jobId` không tự tạo quyền tải.

> **NB-03:** Mọi cách chuyển giao dịch từ `SUBMITTED` sang `APPROVED` đều phải đáp ứng quy tắc phê duyệt, kể cả API, worker, batch hoặc công cụ quản trị.

> **NB-04:** Khi không thể xác minh danh tính, phạm vi tài nguyên, trạng thái hoặc quyết định quyền, không phát sinh side effect được bảo vệ.

> **NB-05:** Những danh tính có quyền trực tiếp với DB, object storage hoặc cloud không được dùng để vượt chính sách nghiệp vụ ngoài các quy trình bảo trì có kiểm soát.

Mỗi bất biến phải gắn với **danh sách điểm thực thi và các đường dữ liệu có thể tạo cùng kết quả**. Từ đó mới xác minh được các lỗ hổng do một API mới, một cron job hoặc một quyền IAM vô tình mở.

### Sơ đồ câu hỏi cốt lõi

```mermaid
flowchart TD
    ACTOR["Actor tìm cách tác động tài nguyên"] --> PATH{"Đi theo đường nào?"}
    PATH --> API["API / RPC"]
    PATH --> BATCH["Queue / cron / worker"]
    PATH --> DATA["DB / storage / direct access"]
    PATH --> ADMIN["Admin / maintenance"]
    API --> CHECK["Kiểm soát bắt buộc hoặc tương đương"]
    BATCH --> CHECK
    DATA --> CHECK
    ADMIN --> CHECK
    CHECK --> DECIDE{"Đáp ứng chính sách?"}
    DECIDE -->|"Có"| ALLOW["Chỉ thao tác đúng phạm vi"]
    DECIDE -->|"Không / không xác minh"| DENY["Từ chối hoặc tạm hoãn"]
```

Sơ đồ là **mục tiêu kiến trúc**, không mặc định rằng đường DB có thể gọi trực tiếp cùng PDP của API. Ở từng đường, có thể dùng **quyền DB/IAM, chính sách hàng, trạng thái transaction, change workflow và account separation** để cưỡng chế điều kiện thích hợp. Reviewer phải chỉ ra **cách điều kiện được thực thi trên đường đó**.

## 5. Bản đồ những đường bypass thường gặp

Để tìm đường đi vòng, đừng chỉ đọc controller đang sử dụng. Cần liệt kê **toàn bộ nơi có khả năng tạo cùng hành động hoặc truy cập cùng tài sản**.

| Đường thực thi | Ví dụ bypass | Cách tiếp cận thiết kế |
| --- | --- | --- |
| **Frontend và API** | Nút “Xóa” bị ẩn, nhưng HTTP `DELETE` vẫn hoạt động | Kiểm tra quyền tại backend với từng object/action, không tin trạng thái UI |
| **API version và route cũ** | `/v2/items` được bảo vệ nhưng `/v1/export` vẫn đọc toàn dữ liệu | Inventory mọi version và route; test cùng bất biến; ngừng đường không còn hỗ trợ |
| **GraphQL/RPC/SDK** | REST có kiểm tra theo tài nguyên, resolver hoặc RPC chỉ kiểm tra đăng nhập | Thực thi chính sách ở từng hành động và điểm truy xuất dữ liệu |
| **Gateway và mạng nội bộ** | Service được gọi trực tiếp bỏ qua gateway và tin header giả | Xác thực service-to-service, ràng buộc nguồn identity/claim, hạn chế đường vào |
| **Queue/worker** | Worker nhận message với `approved=true` và xử lý không xác minh | Kiểm tra nguồn job, scope, trạng thái và quyền khi thực thi |
| **Cron/batch/import** | Job batch bỏ qua kiểm tra tenant vì “chạy hệ thống” | Tài khoản riêng, quyền dữ liệu giới hạn, chính sách tác vụ và audit |
| **DB** | Runtime có quyền `UPDATE` trực tiếp cờ duyệt, bypass business workflow | Giới hạn quyền/role và đường ghi; kiểm soát trạng thái, migration tách biệt |
| **Object storage/CDN** | Bucket public hoặc đường tệp suy đoán được, bypass API tải | Kho riêng tư, quyền đọc đúng scope hoặc capability được ký/giới hạn |
| **Admin và support** | Tool nội bộ có nút “force success” không kiểm tra ticket | Kiểm soát theo nhiệm vụ, nhân sự/phê duyệt phù hợp, theo dõi và review |
| **Feature flag/fallback** | `skipAuth=true` hoặc timeout policy → cho phép | Bỏ cờ bypass, hạn chế config, mặc định từ chối và test lỗi |
| **Identity/role** | Client tự gửi `X-Admin: true` hoặc `tenantId` | Lấy claims từ nguồn đã xác thực, không suy quyền từ trường không tin cậy |
| **Cache, session và link** | Quyền bị thu hồi nhưng `Permit` cũ vẫn được dùng vô thời hạn | TTL/scope và chính sách thu hồi phù hợp; kiểm tra lại lúc cần |
| **Triển khai và secret** | Người có quyền sửa pipeline có thể đưa code bỏ auth lên production | Tách quyền, review thay đổi, bảo vệ pipeline/artifact và credential |

**Cùng một tài nguyên có nhiều đường đến** là nguyên nhân cốt lõi. Khi một developer thêm endpoint mới, việc endpoint cũ có kiểm tra quyền **không tự bảo vệ** đường mới. Khi một API được bảo vệ, việc tài khoản dịch vụ có quyền DB toàn cục **có thể trở thành đường bypass gián tiếp**.

## 6. Ví dụ xuyên suốt: đọc và xuất hóa đơn của SaaS nhiều tenant

### 6.1. Bối cảnh và kiến trúc ban đầu

Một nền tảng SaaS quản lý hóa đơn cho tenant A và B:

1. `GET /invoices/{id}` đi qua middleware xác thực và kiểm tra `invoice.read`.
2. `POST /exports` nhận `invoiceId` và `tenantId` từ JSON, trả `jobId`.
3. Worker đọc invoice ID từ queue, kết nối DB bằng tài khoản có quyền đọc mọi tenant.
4. Worker tạo PDF và ghi vào bucket dùng chung; hệ thống trả URL `/files/{jobId}.pdf`.
5. Route cũ `GET /files/{name}` không kiểm tra chủ sở hữu vì “tệp chỉ được mở qua giao diện”.

Đường đọc trực tiếp `GET /invoices/{id}` có kiểm tra quyền, nhưng **đường xuất và tải** có thể biến một ID thành dữ liệu hóa đơn mà không cần qua cùng điều kiện. Đây chính là lỗ hổng non-bypassability.

```mermaid
flowchart LR
    A["Người dùng tenant A"] --> GOOD["GET /invoices/id<br/>có authorization"]
    GOOD --> DB[("Dữ liệu tenant A/B")]
    A --> BAD["POST /exports<br/>tin tenantId từ request"]
    BAD --> QUEUE["Queue"]
    QUEUE --> WORKER["Worker có quyền DB rộng"]
    WORKER --> DB
    WORKER --> STORE[("Bucket chứa PDF")]
    A --> LEGACY["GET /files/name<br/>route cũ"]
    STORE --> LEGACY
```

**Điểm quan trọng:** ngay cả khi một người không thể đọc hóa đơn B qua `GET /invoices/B-42`, họ có thể thử tạo job B-42 hoặc tải một file của B qua đường legacy. Việc endpoint chính từ chối không chứng minh dữ liệu được bảo vệ trên toàn hệ thống.

### 6.2. Sửa kiến trúc theo non-bypassability

Thiết kế lại theo các trách nhiệm:

1. **API tạo export** lấy chủ thể/tenant từ phiên đã xác minh; kiểm tra `invoice.export` trên đúng hóa đơn, không dựa vào `tenantId` của client.
2. **Job** chứa scope rõ: ID yêu cầu, subject/tenant, hóa đơn, hành động, phiên bản hoặc snapshot, thời hạn và trạng thái.
3. **Worker** xác thực nguồn job từ kho tác vụ đáng tin, kiểm tra trạng thái/scope và chính sách tại thời điểm phù hợp, không coi message trong queue là `Permit`.
4. **DB** giới hạn khả năng đọc/ghi theo nhiệm vụ và tenant bằng chính sách/quyền tương thích kiến trúc; không kết nối runtime bằng superuser.
5. **Storage** riêng tư theo mặc định; đối tượng/tệp được đặt phạm vi và không trở thành công khai chỉ vì tên file có thể dự đoán.
6. **API tải** xác minh quyền tải hiện hành, hoặc dùng capability được thiết kế đủ mạnh với phạm vi và thời hạn rõ (nếu đó là mô hình truy cập được chấp nhận).
7. **Các đường cũ và công cụ support** phải giữ cùng bất biến hoặc bị tắt; không có nhánh tự thêm `skipAuthorization` khi một service lỗi.

```mermaid
flowchart TD
    CLIENT["Client chưa tin cậy"] --> API["API xác thực<br/>PEP theo object/action"]
    API --> IDP["Nguồn danh tính đáng tin"]
    API --> PDP["PDP kiểm tra quyền"]
    API -->|"Chỉ sau Permit hợp lệ"| JOB["Job đã được định phạm vi"]
    JOB --> W["Worker kiểm tra job<br/>và điều kiện thực thi"]
    W --> DATA[("DB: quyền và tenant scope")]
    W --> S[("Kho tệp riêng tư")]
    CLIENT --> D["API download / kiểm tra quyền"]
    D --> S
    API --> AUDIT["Audit"]
    W --> AUDIT
    D --> AUDIT
```

**Không tự coi thiết kế đã an toàn chỉ vì nhiều lớp.** Nếu API và DB đều lấy tenant từ một trường client tự khai, chúng cùng phụ thuộc sai nguồn tin cậy. Nếu worker được phép giả lập vai trò admin hoặc sửa chính sách kiểm tra, lớp bảo vệ ở API có thể mất ý nghĩa. Review phải xác minh **quyền hiệu dụng**, nguồn danh tính, cấu hình hạ tầng và các đường đi trực tiếp.

### 6.3. Ma trận hành động và điểm kiểm soát

| Hành động cần bảo vệ | Điểm thực thi chính | Kiểm soát bổ sung | Đường bypass phải thử |
| --- | --- | --- | --- |
| Đọc hóa đơn | API authorization theo đối tượng | Truy vấn theo tenant/giới hạn dữ liệu | API v1, RPC, DB truy cập trực tiếp |
| Khởi tạo export | API kiểm tra `invoice.export` | Quota, trạng thái job, event audit | Client thay tenant, legacy export |
| Thực thi export | Worker kiểm tra job và scope | Runtime IAM/DB quyền hẹp | Message giả, job cũ, sửa queue |
| Đọc PDF đã tạo | API download hoặc capability hợp lệ | Kho riêng tư, URL có phạm vi | Object URL trực tiếp, route files cũ |
| Sửa quyền xuất | Quy trình policy administration | Separation of duties, audit và điều kiện cấp quyền | Config flag, admin tool, CI/CD |

Một bảng như vậy giúp người review **theo cùng một yêu cầu qua mọi hình thức triển khai**, thay vì chỉ hỏi controller nào có middleware.

## 7. Non-bypassability trong mã: không tin điều kiện ở frontend

Ví dụ sai thường gặp:

```ts
// Không an toàn: frontend đã ẩn nút nhưng backend vẫn thực thi.
async function deleteInvoiceUnsafe(request: Request, id: string) {
  const invoice = await db.invoices.findById(id);
  if (!invoice) return response(404, { code: "NOT_FOUND" });
  await db.invoices.delete(id);
  return response(204);
}
```

Người dùng có thể bỏ qua UI và gọi API bằng HTTP client. Cần kiểm soát ở backend, trên **đúng đối tượng và hành động**, chứ không chỉ kiểm tra người gọi có đăng nhập:

```ts
type Decision = "PERMIT" | "DENY" | "INDETERMINATE";

// Mã giả: interface identity/policy/repository cần được triển khai phù hợp.
async function deleteInvoice(request: Request, id: string) {
  const principal = await identity.requireVerifiedPrincipal(request);
  if (!principal) return response(401, { code: "AUTH_REQUIRED" });

  // tenantId lấy từ principal được xác minh, không từ request.body.
  const invoice = await invoices.findWithinTenant(id, principal.tenantId);
  if (!invoice) return response(404, { code: "NOT_FOUND" });

  let decision: Decision;
  try {
    decision = await policy.evaluate({
      subject: principal,
      action: "invoice.delete",
      resourceId: invoice.id,
      tenantId: invoice.tenantId,
      status: invoice.status
    });
  } catch {
    return response(503, { code: "AUTHZ_UNAVAILABLE" });
  }

  if (decision === "INDETERMINATE") {
    return response(503, { code: "AUTHZ_UNAVAILABLE" });
  }
  if (decision !== "PERMIT") {
    return response(403, { code: "FORBIDDEN" });
  }

  // Repository cần kiểm tra điều kiện trạng thái/version tại điểm ghi.
  const changed = await invoices.deleteIfAllowedState({
    id: invoice.id,
    tenantId: principal.tenantId,
    expectedVersion: invoice.version,
    expectedStatus: invoice.status
  });
  if (!changed) return response(409, { code: "CONFLICT" });
  return response(204);
}
```

**Phần mã giả có thể review:** chỉ `PERMIT` hợp lệ dẫn đến thao tác xóa, tenant đến từ phiên đáng tin, kết quả khác hoặc timeout không biến thành cho phép, và trạng thái được kiểm tra tại điểm ghi.

**Điều chưa chứng minh:** liệu policy đã được cưỡng chế trên **tất cả đường xóa** hay chưa; `findWithinTenant` có bảo vệ thật không; người dùng có thể trực tiếp gọi DB/storage hoặc tác vụ batch không; vai trò của runtime có thể tự sửa chính sách không; và race condition giữa đánh giá quyền với commit có được xử lý đúng không. Những câu hỏi đó cần kiểm thử tích hợp, xem cấu hình và review kiến trúc.

## 8. Tác vụ bất đồng bộ: chặn bypass khi quyền được dùng sau thời điểm request

Một API đã kiểm tra quyền khi tạo công việc không có nghĩa worker được phép làm mọi thứ sau đó. **Quyền có thể thay đổi**, dữ liệu có thể bị di chuyển sang tenant khác, người dùng có thể bị vô hiệu hóa, job có thể bị giả mạo hoặc bị sửa sau khi đưa vào queue.

### Cần tách “quyền yêu cầu” và “quyền thực hiện”

Giả sử A được phép tạo báo cáo tại thời điểm 09:00; job chạy lúc 10:00 sau khi A mất quyền hoặc báo cáo đổi trạng thái. Tùy yêu cầu nghiệp vụ, hệ thống có thể:

- **Đánh giá lại quyền khi worker thực thi** và từ chối nếu quyền không còn hợp lệ.
- **Dùng một authorization grant được ủy quyền có phạm vi/thời hạn rõ** được phát hành hợp lệ lúc tạo job, với điều kiện chính sách chấp nhận hiệu lực của grant đó.
- **Yêu cầu phê duyệt lại** nếu dữ liệu, nội dung, phân loại hoặc chủ sở hữu thay đổi.

Không có một lựa chọn duy nhất cho mọi tình huống. Non-bypassability yêu cầu lựa chọn **được định nghĩa và cưỡng chế nhất quán**, không để mặc quyền là “mãi mãi được phép” vì job từng đi qua API.

```ts
// Mã giả: jobId là định danh, không phải bằng chứng được cấp quyền.
async function processExport(jobId: string) {
  const job = await jobRepository.getTrustedJob(jobId);
  if (!job || job.status !== "PENDING") {
    return { kind: "REJECTED" };
  }

  // Scope phải bắt nguồn từ quyết định đáng tin và trạng thái công việc.
  const invoice = await invoices.findWithinTenant(
    job.invoiceId, job.tenantId
  );
  if (!invoice || invoice.version !== job.expectedInvoiceVersion) {
    return await jobs.hold(job.id, "RESOURCE_CHANGED");
  }

  let decision: "PERMIT" | "DENY" | "INDETERMINATE";
  try {
    decision = await executionPolicy.canExport({
      subjectId: job.requestedBy,
      action: "invoice.export",
      tenantId: job.tenantId,
      invoiceId: invoice.id,
      jobId: job.id
    });
  } catch {
    return await jobs.hold(job.id, "POLICY_UNAVAILABLE");
  }
  if (decision !== "PERMIT") {
    return await jobs.hold(job.id, "NOT_AUTHORIZED");
  }

  // Dữ liệu được đọc với quyền hẹp; kết quả chưa được công bố.
  const output = await renderer.createPrivateInvoiceExport(invoice);
  return await jobs.markReadyIfUnchanged(job.id, output.objectId);
}
```

**Giới hạn mã giả:** nếu job có thể thay đổi sau lần đọc, cần cập nhật nguyên tử trạng thái, cơ chế chiếm job, idempotency và kiểm tra phiên bản ở điểm commit. Tệp được tạo nhưng đánh dấu trạng thái thất bại phải nằm trong vùng riêng tư và được dọn/đối soát. Quyền thực tế của worker ở DB/storage vẫn phải được thu hẹp; việc worker có logic kiểm tra không thay thế giới hạn hạ tầng.

### Queue và message không tự đáng tin

Một thông điệp như `{"invoiceId":"B-42","tenantId":"B","approved":true}` chỉ là **dữ liệu**. Nếu actor có thể tự gửi message vào queue, hoặc chèn payload vào hệ thống lưu job, họ có thể đi vòng qua endpoint tạo công việc. Worker phải nhận danh tính/nguồn job từ cơ chế tin cậy, kiểm tra tính hợp lệ và scope với trạng thái backend, không coi một cờ trong payload là quyết định của PDP.

Quyền **publish vào queue**, **sửa bản ghi job**, **thay cấu hình worker** và **gọi API đích** cũng là một phần của mô hình đe dọa.

## 9. DB, object storage và quyền hạ tầng: đường bypass nằm dưới API

### 9.1. Quyền DB phải khớp nhiệm vụ

Một API có thể kiểm tra `invoice.delete`, nhưng runtime kết nối DB bằng superuser hoặc tài khoản có quyền sửa mọi bảng. Nếu kẻ tấn công chiếm tiến trình hoặc có đường truy cập DB riêng, có thể bỏ qua các quy tắc ứng dụng.

Biện pháp giảm rủi ro gồm:

- Runtime DB account chỉ có quyền trên bảng/hoạt động cần thiết; tách tài khoản migration và quản trị.
- Cách ly dữ liệu theo tenant ở tầng dữ liệu khi phù hợp, ví dụ **Row-Level Security (RLS)**, schema/database tách biệt hoặc các cơ chế tương đương.
- Không cho quyền runtime sửa định nghĩa policy, vô hiệu hóa ràng buộc hoặc thay đổi role quản trị.
- Giới hạn kết nối DB vào nguồn cần thiết, bảo vệ secret và ghi nhận các thao tác quản trị nhạy cảm.
- Khi chuyển trạng thái quan trọng, kiểm chứng điều kiện ở transaction/điểm ghi, không chỉ trước request.

Ví dụ mô tả cách ly hàng theo một thuộc tính tenant trong PostgreSQL:

```sql
-- Minh họa ý tưởng RLS; KHÔNG phải cấu hình production hoàn chỉnh.
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_read ON invoices
  FOR SELECT
  USING (
    tenant_id = current_setting('app.current_tenant', true)
  );
```

**Cảnh báo quan trọng:** ví dụ chỉ có ích nếu `app.current_tenant` được đặt từ **nguồn danh tính đáng tin trong ngữ cảnh kết nối/transaction được quản lý**. Nếu một client hoặc tài khoản DB có thể tự đặt giá trị tenant tùy ý, policy này không đủ bảo vệ. Trong PostgreSQL, table owner và các role có thuộc tính `BYPASSRLS` có thể có hành vi vượt RLS; cần xem quyền hiệu dụng và các điều kiện áp dụng theo phiên bản/cấu hình. RLS cũng không thay thế authorization nghiệp vụ cho từng hành động, chẳng hạn quyền phê duyệt hoặc xóa.

**Non-bypassability ở DB không có nghĩa tự động đưa mọi rule nghiệp vụ vào SQL.** Hãy xác định những bất biến tầng dữ liệu có khả năng cưỡng chế độc lập (ví dụ giới hạn tenant, không cho runtime sửa policy) và những bất biến cần kiểm tra ở workflow/service (ví dụ hạn mức phê duyệt có ngữ cảnh).

### 9.2. Object storage và đường tải tệp

Nếu PDF được lưu trong một bucket công khai, API download có thể thực hiện kiểm tra quyền rất đúng nhưng không giúp ích: người dùng có thể mở **URL trực tiếp**. Khi tài liệu phải riêng tư, cần ngăn truy cập trực tiếp trái chính sách ở tầng storage hoặc chỉ cho phép **capability** được phát hành đúng.

Một **signed URL** có phạm vi tới một đối tượng, thời hạn và phương thức truy cập rõ có thể là một **cơ chế ủy quyền dạng bearer**, không tự động là bypass. Cần review:

1. Ai được phép phát hành URL và trên đối tượng nào?
2. URL có được cấp phạm vi chỉ `read` thay vì quyền xóa/ghi không?
3. Thời hạn có phù hợp độ nhạy cảm và chính sách thu hồi không?
4. Token/URL có bị rò rỉ qua log, lịch sử, email, referrer hoặc hệ thống analytics không?
5. Người dùng bị mất quyền trong thời hạn URL còn hiệu lực sẽ được xử lý theo rủi ro nào?

**Không đánh đồng link khó đoán với quyền được thực thi.** Một tên tệp dài nhưng không có chữ ký, thời hạn hoặc kiểm soát truy cập có thể chỉ là che giấu đường dẫn.

### 9.3. Quyền mạng không thay thế kiểm soát nghiệp vụ

Giới hạn mạng (private subnet, firewall, mTLS, service mesh) giúp chỉ những bên phù hợp có thể đến service. Nhưng một client được phép gọi API nội bộ **vẫn có thể thử thao tác ngoài quyền**. Cần kiểm tra **dịch vụ gọi là ai, hành động gì, tài nguyên nào** tại điểm phù hợp.

Trong hệ thống có nhiều dịch vụ, tránh mơ hồ giữa **quyền của service** và **quyền mà end user ủy quyền cho service thực hiện**. Một service được xác thực qua mTLS không có nghĩa mọi người dùng phía sau service đó đều được xem dữ liệu cùng tenant hoặc cùng tài khoản.

## 10. Complete Mediation, cache và thời điểm kiểm tra quyền

Một thiết kế ngây thơ có thể chỉ xác thực ở lúc login rồi dùng quyền đó mãi; ngược lại, bắt gọi PDP cho từng byte truy cập có thể không thực tế. **Cần chọn đơn vị truy cập và điều kiện làm mới quyết định dựa trên threat model và mức nhạy cảm**.

### Truy cập nào cần được kiểm tra?

- **Theo request/action:** thao tác API có side effect hoặc đọc tài nguyên cần quyết định quyền thích hợp.
- **Theo đối tượng:** quyền đọc một hóa đơn không tự cấp cho hóa đơn khác; quyền xem danh sách không tự cấp quyền tải mọi bản ghi trong đó.
- **Theo thời gian:** một quyết định có thể hết hạn, người dùng đổi vai trò, token bị thu hồi hoặc tài nguyên đổi chủ.
- **Theo đường thực thi:** batch, API, job, cron, tool admin đều phải thực hiện kiểm soát tương đương cho cùng tài sản.
- **Theo thay đổi nội dung:** phê duyệt phiên bản 2 không tự cho phép thực thi phiên bản 3 đã đổi người nhận/số tiền.

### Caching authorization có phải bypass không?

**Không nhất thiết.** Một cache kết quả `Permit` có thể là cơ chế kiểm soát hợp lệ nếu cache được bảo vệ, quyết định ràng buộc đủ **subject/action/object/context**, có thời hạn phù hợp, trạng thái thu hồi và cách xử lý khi policy thay đổi.

Rủi ro phát sinh khi hệ thống **dùng sai phạm vi** (cache quyền của tenant A cho B), **dùng quá lâu** (quyền đã thu hồi vẫn sống vô thời hạn), **bỏ điều kiện** (chỉ cache `isAdmin`, không cache action/resource) hoặc **fail open** (PDP lỗi thì dùng kết quả cũ ngoài chính sách).

| Quyết định cache | Phương án rủi ro | Phương án dễ kiểm chứng hơn |
| --- | --- | --- |
| Cache key | `userId` | Subject, action, resource, tenant và ngữ cảnh ảnh hưởng quyền |
| Thời hạn | Không hết hạn | TTL và điều kiện thu hồi theo yêu cầu bảo mật |
| Cập nhật policy | Cache không theo dõi version | Version/invalidation hoặc giới hạn sống phù hợp |
| Phụ thuộc lỗi | Bất kỳ lỗi nào cũng dùng `Permit` cũ | Chỉ tái dùng khi được chính sách cho phép rõ; nếu không dừng/hoãn |
| Thay đổi đối tượng | Không kiểm tra lại resource | Gắn quyền với phiên bản/trạng thái hoặc đánh giá lại tại điểm cần |

**Time-of-check to time-of-use (TOCTOU)** là khoảng cách giữa lúc kiểm tra và lúc sử dụng. Ví dụ, API kiểm tra hóa đơn chưa được thanh toán, nhưng trước khi worker thực thi thì hóa đơn đã bị hủy. Để tránh bypass qua trạng thái cũ, cần transaction, version check, idempotency hoặc quyết định tại thời điểm thực thi theo thuộc tính cần bảo vệ.

## 11. Fail Secure: không tạo đường bypass khi gặp lỗi

Đường fallback “nếu kiểm tra quyền lỗi thì cứ cho chạy” thường là một **đường bypass được viết thành tính năng**. Khi một phụ thuộc không hoạt động, việc giữ trải nghiệm người dùng không quan trọng hơn việc vô hiệu các bất biến bảo mật.

| Lỗi | Phản ứng không an toàn | Phản ứng bảo vệ hệ thống |
| --- | --- | --- |
| Identity service timeout | Tin `userId` hoặc `role` client tự gửi | Không cấp phiên/quyền mới khi không xác minh được |
| PDP trả `Indeterminate` | Hiểu như `Permit` | Dừng/tạm hoãn hành động nhạy cảm; ghi nhận trạng thái lỗi riêng |
| Middleware mới không áp dụng trên route | Chỉ dựa UI hoặc gateway | Bảo vệ ở điểm nghiệp vụ/thực thi, test bao phủ route |
| Worker đọc job thiếu scope | Tự gán quyền `admin` hoặc tenant mặc định | Từ chối job thiếu thông tin bảo mật bắt buộc |
| DB giới hạn tenant lỗi | Bỏ filter tenant để trả kết quả | Không đọc/ghi dữ liệu vượt phạm vi chưa xác minh |
| Credential ngắn hạn hết hạn | Dùng khóa quản trị dài hạn hardcode | Làm mới credential theo nguồn đáng tin hoặc tạm dừng |
| Quá hạn deadline xử lý | Bỏ bước phê duyệt | Đưa vào queue chờ/đường khẩn cấp đã phê duyệt với kiểm soát rõ |
| Audit bắt buộc không sẵn sàng | Ghi giả “đã audit” hoặc tắt tất cả kiểm soát | Thực hiện theo yêu cầu lưu vết và fail-secure đã thiết kế |

**Fail secure không có nghĩa lúc nào cũng sập toàn hệ thống.** Một dịch vụ đọc thông tin công khai có thể tiếp tục hoạt động khi dịch vụ phân quyền bị lỗi, trong khi chức năng trả dữ liệu nhạy cảm phải dừng. Cần phân biệt rõ những thao tác **không yêu cầu authorization nhạy cảm** với thao tác thực sự phụ thuộc quyết định quyền.

### Đường khẩn cấp có phải bypass?

Quy trình **break-glass** được thiết kế trước cho tình huống phục hồi có thể cho phép thao tác đặc quyền cao, nhưng không được là nút “bỏ qua bảo mật” tùy ý. Nó cần danh tính tách biệt, điều kiện kích hoạt, giới hạn thời hạn, phạm vi, ghi nhận, thông báo và đánh giá hậu kiểm. Nếu tổ chức có yêu cầu phân tách nhiệm vụ hoặc phê duyệt trước, cần xác định cơ chế kiểm soát thay thế nào được phép và rủi ro nào được chấp nhận.

Đường khẩn cấp **vẫn phải chịu một chính sách bảo mật tương ứng**. Khi không thể giải thích ai được kích hoạt, hoạt động nào được phép và ai kiểm tra lại, đó là một đường bypass không được kiểm soát.

## 12. Cách tìm đường bypass khi threat modeling và review kiến trúc

Để kiểm tra non-bypassability, hãy nghĩ theo **tác dụng cuối cùng**, không theo một URL đơn lẻ. Nếu mục tiêu là “lấy được nội dung hóa đơn B”, thì mọi cách dẫn tới nội dung đó đều thuộc phạm vi đánh giá: API đọc, tìm kiếm, export, email, log, CDN, DB, backup, support tool và ảnh preview.

### Bước 1: Chọn tài sản và kết quả nhạy cảm

Ví dụ: **không ai ngoài người được phép có thể đọc hoặc xóa hóa đơn B**. Xác định dữ liệu gốc, bản sao, bản xuất, thông tin suy ra được, hành động ghi và side effect.

### Bước 2: Liệt kê actor và quyền thực tế

Không chỉ có người dùng cuối: cần xem service account, admin, operator, CI/CD, worker, cron job, đối tác webhook, tài khoản DB và danh tính có thể giả mạo hoặc cấp quyền cho các chủ thể đó.

### Bước 3: Vẽ mọi đường tới tài sản

Liệt kê route, RPC, resolver, message, batch, đường storage, công cụ chẩn đoán, API cũ và đường quản trị. Dùng sơ đồ luồng dữ liệu với **ranh giới tin cậy**; nếu một đường chưa rõ ai kiểm soát, đánh dấu là câu hỏi review chưa giải đáp.

### Bước 4: Xác định kiểm soát bắt buộc trên từng đường

Chỉ rõ các thành phần: xác thực, authorization theo object, giới hạn dữ liệu, quyền hạ tầng, kiểm tra workflow/state, hạn mức, audit và điều kiện phát hành. Đánh dấu **lớp nào thực sự quyết định/chặn** chứ không chỉ lớp nào ghi log.

### Bước 5: Thử giả định một lớp bị bỏ qua

Đặt câu hỏi:

- Nếu middleware mất tác dụng trên một route, backend/DB còn giới hạn đối tượng không?
- Nếu queue bị gửi một job giả, worker có thể làm gì?
- Nếu runtime bị chiếm, quyền DB/secret/network còn cho phép đến những đâu?
- Nếu policy timeout hoặc cache trả dữ liệu cũ, có đường `Permit` mặc định không?
- Nếu storage được mở trực tiếp, liệu đường API tải có còn bảo vệ tài nguyên?
- Nếu admin tool sửa dữ liệu, có vượt quy trình phê duyệt hoặc dấu vết kiểm toán không?

### Bước 6: Đặt yêu cầu và bằng chứng

Mỗi phát hiện phải liên kết tới **bất biến, đường bypass, điểm sửa và test chặn thành công**. Với điểm chưa thể loại bỏ hoàn toàn, ghi rủi ro còn lại và kiểm soát bù trừ có cơ sở. Review không nên kết thúc bằng “đã thêm middleware” nếu chưa thử chính đường đi vòng được phát hiện.

## 13. Ma trận kiểm thử non-bypassability

Đường hợp lệ cần được phép **đúng phạm vi**; đường không đáp ứng chính sách phải bị chặn **không có side effect**. Kiểm thử nên chạy trên môi trường kiểm soát với tài khoản và dữ liệu giả lập có thẩm quyền, không khai thác hệ thống của bên khác.

| ID | Kịch bản | Bằng chứng mong đợi |
| --- | --- | --- |
| NB-T01 | Người dùng A đọc hóa đơn A được cấp quyền | Trả đúng dữ liệu trong phạm vi |
| NB-T02 | A thay ID thành hóa đơn B trong API đọc | Không trả dữ liệu B |
| NB-T03 | A thử xuất hóa đơn B dù API đọc đã chặn | Không tạo job xuất B |
| NB-T04 | A biết `jobId` của B và gọi API xem/tải | Không trả trạng thái riêng tư hoặc tệp B |
| NB-T05 | Đường URL object storage được truy cập trực tiếp | Không công khai trái chính sách hoặc capability chỉ cấp đúng phạm vi |
| NB-T06 | Gọi route v1/legacy/RPC thay cho route mới | Giữ cùng bất biến quyền hoặc route đã bị vô hiệu |
| NB-T07 | Gọi endpoint trực tiếp không qua frontend | Backend vẫn kiểm tra quyền và trạng thái |
| NB-T08 | Gửi `role=admin`, `tenantId=B` từ client | Giá trị tự khai không thay identity/permission |
| NB-T09 | Worker nhận job do nguồn không tin cậy tạo | Bị từ chối/tạm hoãn, không xuất dữ liệu |
| NB-T10 | Worker nhận job hợp lệ nhưng quyền đã bị thu hồi | Tuân thủ chính sách thu hồi đã xác định; không mặc định tiếp tục |
| NB-T11 | Queue nhận lại message cũ nhiều lần | Không tạo xuất dữ liệu trái phạm vi hoặc side effect trùng ngoài dự kiến |
| NB-T12 | PDP timeout hoặc trả `Indeterminate` | Không có `Permit` mặc định; không tạo tác vụ nhạy cảm |
| NB-T13 | API trả lỗi sau khi worker đã tạo tệp nháp | Tệp nháp không được phát hành công khai; cleanup/đối soát phù hợp |
| NB-T14 | DB runtime thử sửa policy hoặc thay dữ liệu tenant khác | Bị quyền hiệu dụng từ chối |
| NB-T15 | Script hỗ trợ thử đặt trạng thái `APPROVED` trực tiếp | Chính sách vận hành/workflow chặn hoặc yêu cầu ngoại lệ hợp lệ |
| NB-T16 | Một route bị cấu hình thiếu middleware trong môi trường kiểm thử | Lớp bắt buộc ở điểm thực thi vẫn chặn thao tác trái quyền |
| NB-T17 | Hai request đổi trạng thái đồng thời | Transaction/version kiểm soát, không commit trạng thái không được duyệt |
| NB-T18 | Thêm action mới nhưng không có policy tương ứng | Mặc định từ chối, không tự kế thừa `Permit` toàn cục |
| NB-T19 | URL tải đã hết hạn, bị sửa hoặc ngoài phạm vi | Không thể dùng để đọc tài nguyên khác |
| NB-T20 | Account break-glass được dùng cho tác vụ thường ngày | Bị kiểm soát/giám sát theo chính sách, không là đường tắt vô thời hạn |

### Test phản chứng: API chặn không đồng nghĩa toàn hệ thống chặn

```ts
// Mã giả test tích hợp. Fixture, API và storage là mô hình minh họa.
test("đường xuất không được bypass quyền đọc đối tượng", async () => {
  const userA = await fixtures.userInTenant("A");
  const invoiceB = await fixtures.invoiceInTenant("B");
  const before = await jobs.countForInvoice(invoiceB.id);

  const direct = await api.getInvoice(userA, invoiceB.id);
  const exportResult = await api.requestExport(userA, invoiceB.id);

  expect(direct.status).not.toBe(200);
  expect(exportResult.status).not.toBe(202);
  expect(await jobs.countForInvoice(invoiceB.id)).toBe(before);
});

test("job không thuộc luồng đã cấp phép không tạo tệp", async () => {
  const injected = fixtures.untrustedExportJob({
    tenantId: "B",
    invoiceId: "B-42",
    approved: true
  });

  const result = await worker.tryProcess(injected);

  expect(result.kind).not.toBe("READY");
  expect(await publishedFiles.countFor(injected.invoiceId)).toBe(0);
});

test("lỗi quyết định quyền không được biến thành cho phép", async () => {
  policy.stubDecision("INDETERMINATE");
  const user = await fixtures.userInTenant("A");
  const invoice = await fixtures.invoiceInTenant("A");
  const before = await jobs.countForInvoice(invoice.id);

  await api.requestExport(user, invoice.id);

  expect(await jobs.countForInvoice(invoice.id)).toBe(before);
});
```

**Điều cần xác minh ngoài test ở controller:** kết quả được quan sát tại queue/DB/storage và quyền hạ tầng thật. Mock chính sách trả `DENY` giúp chứng minh một nhánh code, nhưng không chứng minh **mọi điểm vào production** hoặc **IAM/DB role** đã chặn đường tương tự. Bổ sung integration tests, cấu hình quyền hiệu dụng, review route mapping và fault injection có kiểm soát.

### Property-based và fault-injection testing

**Property-based tests** có thể tạo nhiều cặp `principal × action × resource` với tenant và vai trò khác nhau, rồi kiểm tra rằng mọi kết quả không có quyền **không tạo tác dụng được bảo vệ**. **Fault injection** chủ động làm hỏng thành phần như PDP, cache, queue hoặc mất kết nối DB để quan sát hệ thống có chuyển sang `Permit` hay không.

Với hệ thống có nhiều route hoặc phiên bản API, dùng kiểm thử theo **ma trận đường vào – tài nguyên – hành động – trạng thái**, thay vì chỉ chạy test của một controller. Khi kiểm thử thất bại, cần xác nhận không có **email, link, job, thay đổi bảng hoặc bản xuất** nào đã được tạo trước lúc báo lỗi.

## 14. Liên hệ với các nguyên tắc thiết kế an toàn khác

| Nguyên tắc | Đóng góp vào non-bypassability | Sai lầm cần tránh |
| --- | --- | --- |
| **Least Privilege** | Dù một đường bị khai thác, danh tính chỉ có quyền hẹp trên dữ liệu/tác vụ | Cấp `admin` cho worker rồi chỉ trông vào if-statement |
| **Secure Defaults** | Route/action mới không có policy → mặc định từ chối | Tự cấp quyền cho action chưa được cấu hình |
| **Fail Secure** | Khi kiểm tra quyền lỗi, không xuất hiện đường `Permit` dự phòng | Catch exception rồi `return true` |
| **Defense in Depth** | Giới hạn dữ liệu/đặc quyền ở lớp độc lập bù trừ khi API bị bỏ qua | Nhiều lớp cùng tin dữ liệu client giả |
| **Separation of Duties** | Một actor không thể vừa đổi policy vừa tự duyệt và thực thi | Admin tool được toàn quyền chỉnh mọi bằng chứng |
| **Economy of Mechanism** | Điểm cưỡng chế và các đường truy cập đủ rõ để review | Chia nhỏ kiểm tra vào nhiều helper khó hiểu |
| **Open Design** | Cơ chế vẫn cưỡng chế khi người gọi biết đường API và logic | Dựa vào tên route bí mật hoặc nút ẩn |
| **Attack Surface Reduction** | Bỏ endpoint/format/đường legacy không cần thiết | Giữ route cũ không được bảo vệ “cho tương thích” |

Non-bypassability **không thay thế** các nguyên tắc trên. Nó là một tiêu chí xuyên suốt để hỏi: **các kiểm soát đó còn bắt buộc trên mọi đường quan trọng không?**

## 15. Mẫu Architecture Decision Record (ADR): chống bypass khi xuất dữ liệu

**Bối cảnh:** một hệ thống SaaS đã có API đọc hóa đơn được phân quyền theo tenant. Tính năng export mới đưa dữ liệu qua queue, worker và object storage. Nhóm chưa thống nhất liệu kiểm tra quyền tại API ban đầu có đủ hay không.

**Vấn đề cần giải quyết:** mọi đường đọc và xuất dữ liệu hóa đơn phải đáp ứng chính sách `invoice.read`/`invoice.export` và giới hạn tenant, kể cả khi worker chạy muộn, job bị sửa hoặc tệp được truy cập qua link riêng.

**Phương án A — chỉ kiểm tra ở gateway/API:** đơn giản cho luồng request trực tiếp nhưng không kiểm soát đầy đủ quyền của queue, worker, DB và storage; tài khoản worker rộng có thể trở thành đường bypass.

**Phương án B — kiểm soát theo ranh giới và quyền hạ tầng:** API xác thực và authorize theo đối tượng; job lưu scope đáng tin; worker kiểm chứng trạng thái và điều kiện thực thi; DB/role giới hạn tenant; storage riêng tư; đường tải áp dụng quyền/capability được thiết kế; công cụ quản trị có workflow riêng.

**Quyết định minh họa:** chọn B, với điều kiện các lớp có trách nhiệm rõ và không cùng dựa trên dữ liệu tenant do client tự khai. Không giữ endpoint tải file legacy không bảo vệ.

**Bất biến:** biết ID hóa đơn hoặc job không tự tạo quyền; thông điệp queue không thể thay thế quyết định quyền; lỗi policy không cấp phép mới; mọi cách đưa dữ liệu ra ngoài đều bị ràng buộc bởi chính sách thích hợp.

**Đánh đổi:** thêm kiểm tra tại worker/đường tải có thể tăng độ trễ và cần cơ chế xử lý PDP không sẵn sàng. Phải thiết kế retry, TTL, version, trạng thái job và khôi phục mà không tạo nhánh `allow` tự động.

**Bằng chứng cần trước triển khai:** quyền hiệu dụng DB/IAM; ma trận test NB-T01–NB-T20; kiểm thử route v1/legacy; fault injection cho policy/queue; kiểm tra object storage không công khai; test side effect khi worker lỗi.

**Rủi ro còn lại:** nếu cùng một nguồn danh tính hoặc cấu hình tenant sai trên nhiều lớp, các kiểm soát có thể thất bại cùng lúc; credential quyền cao bị lộ vẫn cần quy trình thu hồi, theo dõi và kiểm soát vận hành.

**Điều kiện review lại:** thêm đường xuất dữ liệu, thay cơ chế cấp URL, thay policy/tenant scope, mở quyền worker, thêm công cụ support hoặc thay cơ chế xác thực job.

ADR như trên giúp tính non-bypassability trở thành **quyết định kiến trúc được ghi nhận và kiểm chứng**, không phải ý định chỉ tồn tại trong comment của controller.

## 16. Bài tập thực hành: tìm đường đi vòng qua API đã được bảo vệ

**Bối cảnh:** một nền tảng quản lý hồ sơ bệnh án giả lập cho ba cơ sở A, B và C. API chính `GET /records/{id}` kiểm tra login và xem người gọi có quyền `record.read` trong cơ sở tương ứng. Tuy nhiên:

- `GET /legacy/export?id=...` vẫn xuất CSV và chỉ kiểm tra có đăng nhập.
- `POST /admin/bulk-export` nhận `tenantId` từ JSON và chỉ ẩn trong giao diện admin.
- Một cron job nhận danh sách record ID từ object storage rồi tạo bản sao trong bucket được đặt public.
- Worker xuất tệp có quyền DB `SELECT` toàn tổ chức.
- Token quyền đọc của người dùng bị thu hồi nhưng `cachedPermit` không có thời hạn.
- Khi PDP timeout, API export dùng nhánh `skipAuthorization`.
- Nhân viên support có thể chỉnh trạng thái `READY` của job bằng script sử dụng DB superuser.

### Yêu cầu

1. **Xác định asset, actor và trust boundaries**: dữ liệu bệnh án, bản CSV, job, link tải, thông tin xác thực, chính sách quyền và các danh tính dịch vụ.
2. **Vẽ các đường đi tới bản ghi**: API chính, legacy export, bulk-export, cron, worker, database, bucket và support script.
3. **Viết ít nhất bốn bất biến** về quyền đọc, quyền xuất, giới hạn theo cơ sở, trạng thái lỗi và quyền tải tệp.
4. **Chỉ ra tối thiểu sáu đường bypass** và phân biệt lỗi xác thực, lỗi phân quyền theo đối tượng, lỗi dữ liệu tenant, lỗi quyền dịch vụ và lỗi quy trình vận hành.
5. **Thiết kế lại luồng xuất**: chỉ rõ PEP/PDP, nguồn tenant đáng tin, quyền worker, điều kiện thực thi job, bảo vệ storage và đường legacy.
6. **Đề xuất chính sách thu hồi/cache**: quyền cần được kiểm tra lại ở những thời điểm nào, trường hợp nào có thể dùng grant tạm thời đúng phạm vi?
7. **Lập ít nhất tám test case** gồm hai ca hợp lệ, một trường hợp trực tiếp bỏ qua UI, một job giả, một link tải, quyền bị thu hồi, policy timeout và một thao tác support.
8. **Lập ADR ngắn** nêu phương án chọn, đánh đổi về vận hành/độ trễ và các rủi ro còn lại.

### Gợi ý đối chiếu

Một thiết kế đạt yêu cầu không tự tin rằng dữ liệu được bảo vệ chỉ vì `GET /records/{id}` có phân quyền. Đường export, worker, kho tệp và support script có thể **đạt cùng kết quả** mà bỏ qua kiểm tra này. Cần chuyển chính sách sang **điểm thực thi phù hợp của từng đường**, hạn chế quyền hạ tầng, bảo vệ tệp đầu ra và xử lý `PDP timeout` theo hướng không mở quyền.

Trong kịch bản dữ liệu nhạy cảm, việc cron hoặc worker sử dụng account đọc toàn hệ thống cần được đánh giá kỹ và giới hạn theo phạm vi nhiệm vụ. Nếu một công cụ support buộc phải có quyền mạnh, nó phải đi qua quy trình có chủ thể, điều kiện, thời hạn và dấu vết độc lập; không phải tự sửa `READY` để bỏ qua chính sách.

**Tiêu chí thành công:** dù actor biết tất cả tên route, có thể gửi HTTP request trực tiếp, biết ID job/tệp và gửi message không đáng tin, họ vẫn **không thể đọc hoặc phát hành dữ liệu trái quyền qua bất kỳ đường nào thuộc threat model**.

## 17. Checklist review Non-bypassability trước triển khai

Đặt các câu hỏi sau cho **từng tài sản và hành động nhạy cảm**, không chỉ cho endpoint chính:

1. **Mọi đường đến kết quả này đã được liệt kê chưa?** API, RPC, resolver, webhook, worker, batch, DB, storage, link tệp, admin tool, script và version cũ.
2. **Một actor có thể bỏ qua frontend/gateway và gọi thẳng service không?** Nếu có, điểm thực thi tiếp theo có kiểm tra quyền đúng không?
3. **Mỗi điểm kiểm soát có dùng nguồn danh tính/tenant đáng tin không?** Có phụ thuộc vào header, body hoặc queue payload do caller có thể giả mạo không?
4. **Quyền được kiểm tra theo đúng action và object không?** Quyền đọc có vô tình cấp quyền xuất/xóa hoặc đọc tenant khác không?
5. **Một quyết định có còn hiệu lực ở thời điểm sử dụng không?** Có kiểm soát phiên bản, thay đổi trạng thái, thu hồi, TTL và TOCTOU không?
6. **Worker và cron có kiểm chứng job hay không?** Có nguồn phát hành job, scope, quyền và trạng thái rõ ràng không?
7. **Quyền DB/cloud/storage có thể vượt chính sách ứng dụng không?** Các role runtime có thể sửa policy, đọc nhiều tenant hoặc xóa dữ liệu ngoài nhiệm vụ không?
8. **Route cũ/ẩn và feature flag có tạo đường đi khác không?** Có chủ sở hữu, giới hạn và kế hoạch loại bỏ không?
9. **Các trường hợp lỗi có fail secure không?** Timeout, parse lỗi, không có principal, kết quả policy lạ, cache stale và credential hết hạn đi về đâu?
10. **Đường ngoại lệ/break-glass có được kiểm soát không?** Ai kích hoạt, phạm vi nào, thời hạn bao lâu, ghi nhận và review ra sao?
11. **Tác dụng phụ được kiểm tra sau lỗi chưa?** Job, tệp, email, DB row, khoản thanh toán, audit và trạng thái có còn đúng không?
12. **Có test thực tế cho từng đường bypass đã giả định không?** Không chỉ test controller hoặc mock policy.
13. **Các lớp phòng vệ độc lập đến mức nào?** Có cùng một nguồn thuộc tính tenant/role dễ bị giả mạo hoặc role quản trị dùng chung không?
14. **Quyết định được tài liệu hóa không?** Có bất biến, threat model, điểm cưỡng chế, test, owner và rủi ro còn lại không?

## Ghi nhớ

**Non-bypassability** có nghĩa là **không thể đạt một kết quả nhạy cảm bằng đường không tuân thủ kiểm soát bắt buộc**. Muốn thiết kế được thuộc tính này, hãy bắt đầu từ **tài sản, subject–action–object–context và bất biến bảo mật**, liệt kê **mọi đường vào và mọi side effect**, rồi kiểm tra điểm thực thi, nguồn dữ liệu tin cậy và quyền hiệu dụng trên từng đường. Liên hệ với **complete mediation** giúp bảo đảm quyền còn hợp lệ tại những lần sử dụng quan trọng; kết hợp **fail secure, least privilege, defense in depth và reviewability** giúp hạn chế tác động khi một lớp lỗi. Một cơ chế chỉ đáng tin khi đã thử cả **đường hợp lệ, đường đi vòng, lỗi phụ thuộc, xử lý bất đồng bộ và những tác dụng phụ sau khi trả lỗi**.
