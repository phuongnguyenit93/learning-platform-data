# Nguyên tắc quyền tối thiểu và từ chối khi thiếu thông tin cấp quyền

> **Chương:** Phân quyền, cô lập dữ liệu và quyền riêng tư  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Một hệ thống quản lý đào tạo gửi `GET /v1/certificates/cert_123` với access token còn hiệu lực. Token đủ quyền `certificates.read`, nhưng chứng chỉ này thuộc một tổ chức khác. **Có token hợp lệ không đồng nghĩa được xem chứng chỉ đó.** Ở một tình huống khác, gateway không tìm thấy thông tin tenant của người gọi vì hệ thống cấp quyền đang lỗi. Nếu API mặc định cho đọc mọi tenant khi thiếu tenant, một sự cố hạ tầng đã biến thành lỗ hổng rò rỉ dữ liệu.

Hai nguyên tắc phải được áp dụng cùng nhau:

- **Quyền tối thiểu (*least privilege*):** mỗi chủ thể, ứng dụng và thành phần chỉ nhận những quyền cần thiết, trong phạm vi đối tượng, thao tác và thời gian cần thiết.
- **Từ chối theo mặc định (*deny by default*) / thất bại theo hướng an toàn (*fail closed*):** chỉ cho phép thao tác khi có đủ bằng chứng và chính sách hợp lệ để đưa ra quyết định **Permit**; thiếu thông tin thiết yếu, thiếu quyền hoặc không xác minh được quyết định thì **không cấp quyền**.

Trong học phần `INTEGRATION_API_FUNDAMENTALS`, API được thiết kế như **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, biểu diễn dữ liệu và HTTP đến lỗi, phiên bản, khả năng tương thích, bảo mật, độ tin cậy và hiệu năng. Vì vậy, hợp đồng phân quyền phải nêu rõ **ai được phép làm gì trên tài nguyên nào, trong điều kiện nào, thông tin cấp quyền lấy ở đâu, hệ thống làm gì khi thông tin vắng mặt, và client nhận được phản hồi gì**.

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **authentication**, **authorization**, **least privilege**, **deny by default** và **fail closed**.
2. Xác định các thuộc tính tối thiểu cho quyết định cấp quyền: **subject, action, resource và context**, cùng nguồn dữ liệu tin cậy.
3. Phân biệt quyền ở mức API/scope với quyền của từng **object, tenant, trường dữ liệu và trạng thái nghiệp vụ**.
4. Đánh giá cách kết hợp **RBAC, ABAC, ReBAC** và điều kiện theo trạng thái tài nguyên mà không mặc định cấp quyền rộng.
5. Thiết kế đường kiểm tra quyền qua gateway, resource server, policy service và kho dữ liệu.
6. Chọn ngữ nghĩa `401`, `403`, `404` và lỗi hạ tầng phù hợp, không để lỗi xác minh quyền biến thành Permit.
7. Ngăn lộ dữ liệu qua collection, filter, pagination, batch, cache, export, job bất đồng bộ và webhook.
8. Viết test, log/audit và chính sách tương thích cho một API đa tenant.

## 1. Quyền tối thiểu là một bất biến của hợp đồng API

Quyền tối thiểu yêu cầu cấp **đúng khả năng tối thiểu**, thay vì giao toàn quyền rồi hy vọng client chỉ gọi những endpoint phù hợp.

Ví dụ các vai trò trong nền tảng học tập:

| Chủ thể | Nhu cầu thực tế | Quyền phù hợp theo hợp đồng minh họa | Quyền không nên mặc định có |
| --- | --- | --- | --- |
| **Học viên** | Xem chứng chỉ của mình | `certificates.read_self` trong tenant và phạm vi được cấp | Đọc chứng chỉ mọi học viên. |
| **Giảng viên** | Xem kết quả của học viên trong khóa học được phân công | `certificates.read_course` cùng quan hệ giảng dạy hợp lệ | Xem tất cả khóa học hoặc sửa chứng chỉ. |
| **Dịch vụ cấp chứng chỉ** | Tạo chứng chỉ cho bài hoàn thành đã được duyệt | `certificates.issue` với nguồn/tenant và điều kiện cụ thể | Cấp chứng chỉ cho bất kỳ ID tùy ý, hoặc quản lý người dùng. |
| **Bộ phận hỗ trợ** | Đối soát một sự cố cụ thể | Quyền xem hạn chế theo ticket, tenant, thời gian và nhật ký audit | Đọc thô toàn bộ hồ sơ/tokens ở production. |
| **Worker đồng bộ** | Đọc thay đổi cần đồng bộ | Quyền đọc trong phạm vi tích hợp và tenant đã đăng ký | Quyền admin hoặc xuất dữ liệu ngoài phạm vi. |

Tên scope/role trong bảng chỉ là **ví dụ**. API có thể dùng tên khác, nhưng **phạm vi quyền thực** cần được quyết định theo hành động và đối tượng, không chỉ dựa trên chuỗi ký tự.

### 1.1. Phân quyền không phải một cờ Boolean chung cho mọi thứ

Một phép kiểm tra kiểu:

```js
if (user.isAdmin) {
  // Cho phép mọi thao tác.
}
```

khó kiểm soát và dễ tạo “siêu quyền”. Thay vào đó, câu hỏi cần cụ thể:

> **Chủ thể S** có được thực hiện **hành động A** trên **tài nguyên R** tại **thời điểm và ngữ cảnh C**, theo **phiên bản chính sách P** hay không?

Cùng một giảng viên có thể xem chứng chỉ của lớp mình dạy, nhưng không được xem chứng chỉ lớp khác; có thể đọc kết quả nhưng không được hủy chứng chỉ đã phát hành.

### 1.2. Quyền tối thiểu xét cả thời gian và điều kiện

Một tài khoản hỗ trợ có thể được cấp quyền tạm trong thời gian xử lý ticket thay vì quyền truy cập vĩnh viễn. Một workflow cấp chứng chỉ có thể chỉ được thực hiện khi học viên **đã hoàn thành**, khóa học còn hiệu lực và tổ chức chưa thu hồi quyền cấp. Không nên hiểu least privilege chỉ là “ít scope”; nó còn bao gồm **object scope, thời hạn, điều kiện nghiệp vụ và phạm vi dữ liệu trả về**.

## 2. Phân biệt xác thực với phân quyền và quyền ở từng tầng

Một request:

```http
GET /v1/certificates/cert_123 HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Accept: application/json
```

Để trả dữ liệu, có những câu hỏi độc lập:

1. **Token có hợp lệ đối với API này không?** Kiểm issuer/audience, chữ ký hoặc introspection, thời hạn và trạng thái theo token profile.
2. **Token đại diện cho ai hoặc ứng dụng nào?** Subject/client identity có được xác định tin cậy không?
3. **Token/client có khả năng gọi loại thao tác này không?** Ví dụ `certificates.read`.
4. **Đối tượng `cert_123` thuộc tenant và người sở hữu nào?**
5. **Chủ thể có quan hệ hoặc quyền đọc đúng đối tượng đó không?**
6. **Dữ liệu nào trong response được phép trả?** Có trường nhạy cảm cần ẩn không?
7. **Chính sách có còn hiệu lực ở thời điểm thực hiện không?** Tài khoản bị khóa, quyền bị thu hồi hoặc tài nguyên đã đổi trạng thái?

Nếu câu hỏi thứ nhất đúng nhưng câu hỏi thứ năm sai, hệ thống vẫn phải **từ chối**. Đây là nguyên nhân phổ biến của lỗi **Broken Object Level Authorization (BOLA)** khi các API chỉ kiểm token rồi truy vấn trực tiếp tài nguyên theo ID do client cung cấp.

### 2.1. Scope là điều kiện cần, không phải quyền trên mọi bản ghi

`certificates.read` có thể cho phép sử dụng endpoint đọc, nhưng không có nghĩa caller được đọc **mọi** certificate. Resource-level authorization cần dùng nguồn dữ liệu có thẩm quyền: tenant, ownership, enrollment, course assignment, quan hệ tổ chức và trạng thái tài nguyên.

### 2.2. Không tin role/tenant do caller tự khai

Dữ liệu như:

```http
GET /v1/certificates/cert_123 HTTP/1.1
X-Tenant-Id: tenant_B
X-User-Role: ADMIN
Authorization: Bearer ACCESS_TOKEN_REDACTED
```

không tự chứng minh caller thuộc `tenant_B` hoặc có role ADMIN. Nếu API cho phép chọn tenant qua header, phải **kiểm tra caller có quyền chọn tenant đó** và ràng buộc phạm vi tương ứng. Header do người ngoài gửi không được dùng làm nguồn quyền chỉ vì tên giống header do gateway nội bộ tạo.

## 3. “Thiếu thông tin” phải được định nghĩa chính xác

Không phải mọi thông tin vắng mặt đều là lỗi. Một tham số lọc tùy chọn có thể được bỏ qua an toàn; **thông tin thiết yếu để chứng minh quyền** thì không.

| Thông tin đang thiếu | Ví dụ | Hành động an toàn |
| --- | --- | --- |
| **Access token** bắt buộc | Caller không gửi `Authorization`. | Không cấp quyền; thường `401` với challenge thích hợp. |
| **Danh tính tin cậy** | Token không có subject/client identity cần thiết theo profile. | Không cấp quyền; từ chối token không đáp ứng yêu cầu. |
| **Tenant scope** | API cần tenant nhưng identity context không xác định tenant hợp lệ. | Không truy vấn mọi tenant; từ chối hoặc trả lỗi phụ thuộc tùy nguyên nhân. |
| **Quan hệ với đối tượng** | Không tìm được enrollment/ownership đáng tin. | Không Permit nếu chính sách yêu cầu quan hệ đó. |
| **Role/scope cần thiết** | Caller không có `certificates.issue`. | Không Permit; thường `403` khi đã xác thực. |
| **Thuộc tính trạng thái** | Chính sách chỉ cho hủy khi `PENDING` nhưng trạng thái không xác minh được. | Không cho hủy cho đến khi biết trạng thái hợp lệ. |
| **Kết quả policy service** | Gọi PDP timeout hoặc hạ tầng lỗi. | Không tự cấp quyền; phân loại lỗi hạ tầng chính xác. |
| **Tùy chọn hiển thị** | Không gửi `includeDetails`. | Có thể dùng default giới hạn, theo contract. |
| **Bộ lọc không bắt buộc** | Không gửi `status` khi list. | Áp **phạm vi quyền bắt buộc**; chỉ bỏ lọc trạng thái nghiệp vụ nếu hợp đồng cho phép. |

**Quy tắc:** nếu không có đủ thông tin đáng tin để chứng minh điều kiện cho phép, kết quả **không phải Permit**. Điều đó khác với việc mọi thiếu sót đều phải báo cùng một HTTP status.

### 3.1. Không dùng default “toàn hệ thống” cho thuộc tính quyền

Đoạn logic sau là ví dụ không an toàn:

```js
const tenantId = request.headers["x-tenant-id"] || "*";
const records = await db.query("allCertificates", { tenantId });
```

Khi header thiếu, wildcard `*` có thể mở rộng dữ liệu. Nếu caller có vai trò quản trị đa tenant, phạm vi đó phải được **ủy quyền tường minh** từ nguồn đáng tin và thể hiện trong policy, không phải sản phẩm phụ của dữ liệu thiếu.

## 4. Deny by default, fail closed và least privilege khác nhau ở đâu?

| Nguyên tắc | Câu hỏi trọng tâm | Ví dụ |
| --- | --- | --- |
| **Least privilege** | Nên cấp **bao nhiêu** quyền để đủ làm việc? | Worker chỉ có scope đọc của một tenant. |
| **Deny by default** | Khi **không có policy cho phép**, kết quả là gì? | Endpoint mới chưa có permission mapping → từ chối. |
| **Fail closed** | Khi **hệ thống không kiểm tra được quyền** vì lỗi, có cấp quyền không? | PDP timeout → không cho đọc dữ liệu. |
| **Separation of duties** | Có cần tách người tạo khỏi người duyệt? | Nhân viên tạo yêu cầu hoàn tiền không tự phê duyệt khoản lớn. |
| **Defense in depth** | Nếu một lớp kiểm soát hỏng, lớp khác còn bảo vệ không? | Gateway kiểm token; service vẫn kiểm quyền đối tượng. |

Một ứng dụng có thể cấp quyền tối thiểu trong cấu hình nhưng lại **fail open** khi hệ thống quyền bị lỗi. Hoặc mặc định từ chối nhưng có một role ADMIN quá rộng, trái với least privilege. Phải áp dụng các nguyên tắc cùng nhau.

### 4.1. Fail closed không phải “trả 403 cho mọi lỗi”

Nếu policy engine không phản hồi, điều đúng là **không cho truy cập**, nhưng nguyên nhân là **hạ tầng không xác minh được**, không nhất thiết caller bị cấm. Một API có thể trả `503 Service Unavailable` theo hợp đồng, ghi log mã `AUTHORIZATION_DEPENDENCY_UNAVAILABLE`, và bảo đảm **không thực hiện thao tác được bảo vệ**.

Nếu luôn trả `403`, consumer và vận hành dễ hiểu nhầm đây là thiếu quyền vĩnh viễn, dẫn tới xin thêm scope không cần thiết. **HTTP status phản ánh loại sự cố; quyết định thực thi luôn không Permit khi thiếu bằng chứng quyền.**

### 4.2. Từ chối theo mặc định cần cho endpoint mới

Khi team thêm `DELETE /v1/certificates/{id}`, không nên vì endpoint chưa đăng ký vào policy map mà nó được tự động mở. Các endpoint và action chưa có policy nên **không được Permit**; quy trình triển khai cần kiểm thử mapping trước khi mở traffic. Điều này hữu ích trong môi trường nhiều microservice và API gateway có route tự động.

## 5. Bốn đầu vào của quyết định phân quyền

Một mô hình quyết định phổ biến:

\[
\operatorname{Decision} = f(\text{Subject},\text{Action},\text{Resource},\text{Context},\text{Policy})
\]

Trong đó:

| Đầu vào | Ví dụ | Nguồn đáng tin |
| --- | --- | --- |
| **Subject** | User `usr_71` hoặc service `certificate-issuer`, tenant membership đã xác minh. | Identity token/profile và kho danh tính được xác thực. |
| **Action** | `certificate.read`, `certificate.issue`, `certificate.revoke`. | Mapping route/method → permission có kiểm soát phiên bản. |
| **Resource** | Certificate `cert_123`, owner, courseId, tenantId, trạng thái. | Database/service sở hữu dữ liệu hoặc lớp resource lookup đã bảo vệ. |
| **Context** | Môi trường, thời điểm, loại client, mức đảm bảo xác thực, trạng thái tác vụ. | Nguồn dữ liệu đã kiểm chứng, không tin tùy tiện từ request. |
| **Policy** | Quy tắc role, relationship, tenant isolation, điều kiện nghiệp vụ. | Policy registry/config được quản trị và audit. |

Một policy minh họa:

> Cho phép đọc chứng chỉ khi caller đã xác thực, có scope `certificates.read`, certificate thuộc tenant caller được phép truy cập, và caller là học viên sở hữu chứng chỉ **hoặc** giảng viên được phân công đúng khóa học với quyền xem chứng chỉ.

Không viết quy tắc kiểu “user có token hoặc có role teacher” nếu ý muốn là **token và** role/quan hệ cần thiết. Sai toán tử Boolean có thể phá phân quyền.

### 5.1. Thiếu một thành phần thiết yếu không được suy thành “đúng”

Nếu không có `certificate.tenantId` vì lỗi load data, không thể suy ra certificate thuộc tenant của caller. Nếu không lấy được quan hệ giảng viên–khóa học, không được coi mọi giảng viên đều được xem. Chỉ có thể Permit khi **đủ chứng cứ** cho một nhánh của policy.

### 5.2. Những thông tin không được xem là bằng chứng quyền

Không tự tin vào:
- ID tài nguyên có vẻ “khó đoán”;
- Mã tenant trong URL/hostname chưa được xác minh;
- Header `X-User-Id` do Internet gửi;
- `Origin` hoặc CORS;
- `Referer` hoặc IP client;
- Vai trò ghi trong JSON body;
- Quyền được UI ẩn/hiện;
- Kết quả cached quá hạn hoặc sai scope;
- Việc endpoint không hiển thị trong tài liệu.

Những dấu hiệu này có thể hỗ trợ logging, UI hay policy **khi được xác minh đúng**, nhưng không thay thế kiểm tra quyền bắt buộc.

## 6. RBAC, ABAC và ReBAC trong API thực tế

### 6.1. RBAC — dựa trên vai trò

**Role-Based Access Control** gắn các quyền vào vai trò như LEARNER, INSTRUCTOR, TENANT_ADMIN.

Ưu điểm: dễ quản trị nhóm quyền thông dụng. Giới hạn: vai trò thường **quá rộng** nếu không gắn tenant hoặc đối tượng. `INSTRUCTOR` không có nghĩa giảng viên được xem học viên của mọi khóa.

### 6.2. ABAC — dựa trên thuộc tính

**Attribute-Based Access Control** xét thuộc tính của subject, resource và context. Ví dụ người gọi chỉ được phê duyệt yêu cầu khi `tenantId` khớp, `amount` trong hạn mức, `status=PENDING` và cấp quyền còn hiệu lực.

Ưu điểm: mô tả điều kiện tinh hơn. Giới hạn: cần nguồn thuộc tính đáng tin, phiên bản chính sách, latency và quan sát quyết định.

### 6.3. ReBAC — dựa trên quan hệ

**Relationship-Based Access Control** xét quan hệ như:
- `learner enrolled-in course`;
- `instructor teaches course`;
- `certificate belongs-to learner`;
- `user member-of tenant`.

Mạnh khi truy cập phụ thuộc quan hệ giữa nhiều đối tượng. Nhưng cần xử lý quan hệ bị thu hồi, độ mới dữ liệu và chuỗi kiểm tra; không coi “đã từng dạy khóa học” luôn bằng “còn quyền”.

### 6.4. Kết hợp các mô hình để đạt quyền tối thiểu

Một policy giả định cho `GET /v1/certificates/{id}` có thể là:

```text
PERMIT khi:
  token hợp lệ đối với Certificate API
  AND scope chứa certificates.read
  AND certificate.tenantId thuộc danh sách tenant đã cấp của caller
  AND (
        certificate.learnerId = caller.userId
        OR caller là giảng viên đang được phân công cho certificate.courseId
        OR caller có quyền hỗ trợ giới hạn đúng tenant + ticket hợp lệ
      )
  AND certificate chưa thuộc trạng thái cấm công bố theo policy

Nếu không chứng minh được các điều kiện trên: KHÔNG PERMIT.
```

Đây là **policy minh họa**, không phải quy định áp dụng cho mọi sản phẩm. Cần thảo luận với chủ nghiệp vụ xem học viên có quyền xem chứng chỉ đã thu hồi, giảng viên có quyền xem sau khi khóa kết thúc, và bộ phận hỗ trợ cần kiểm soát nào.

## 7. PEP, PDP và nơi lấy thuộc tính

Một kiến trúc có thể tách:

- **PEP — Policy Enforcement Point:** nơi chặn hoặc cho request thực thi theo quyết định, ví dụ gateway, middleware, service handler.
- **PDP — Policy Decision Point:** thành phần đánh giá policy và trả Permit/Deny hoặc trạng thái không quyết định được.
- **PIP — Policy Information Point:** nguồn thuộc tính cần để đánh giá, ví dụ tenant membership, course assignment, resource owner.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway / PEP
    participant S as Certificate API / PEP
    participant P as Policy Decision Point
    participant D as Resource / Attribute Sources
    C->>G: GET /v1/certificates/cert_123 + Bearer token
    G->>G: Xác minh token/route policy ở edge
    G->>S: Request + identity context được bảo vệ
    S->>D: Tải certificate và tenant/owner
    D-->>S: Resource attributes
    S->>P: Subject, Action, Resource, Context
    P->>D: Tra quan hệ/quyền nếu cần
    D-->>P: Các thuộc tính đã xác minh
    P-->>S: PERMIT / DENY / INDETERMINATE
    alt PERMIT
        S-->>G: Resource đã được lọc trường
        G-->>C: 200 OK
    else Không Permit
        S-->>G: 403/404 hoặc 5xx phù hợp
        G-->>C: Response lỗi không lộ dữ liệu
    end
```

Không bắt buộc sản phẩm nào cũng cần microservice PDP riêng: ứng dụng nhỏ có thể đánh giá policy trong cùng service. Quan trọng là **quyết định không Permit phải được thực thi tại nơi thật sự đọc/ghi dữ liệu**, không chỉ tại UI.

### 7.1. Gateway thường không biết đủ thông tin đối tượng

Gateway có thể kiểm token, scope và route, nhưng không biết `cert_123` thuộc tenant nào hoặc giảng viên có đang dạy khóa học không. Nếu gateway trả Permit dựa trên scope, resource server **vẫn phải** kiểm quyền đối tượng. Thông điệp “gateway đã xác thực” không thể thay thế kiểm tra business authorization.

### 7.2. Identity context chuyển giữa service phải có ranh giới tin cậy

Nếu gateway gửi `X-Authenticated-User` hoặc `X-Authorized-Tenants` cho service, cần bảo đảm:
- Header từ Internet bị loại bỏ/ghi đè trước khi gateway gắn giá trị tin cậy.
- Kênh gateway → service được bảo vệ, các thành phần chỉ nhận header từ nguồn tin cậy.
- Service không chấp nhận một đường đi trực tiếp ngoài gateway có thể giả mạo header.
- Thông tin identity/scope có phiên bản và phạm vi đúng với resource server.
- Nếu không xác minh được nguồn context, service **không tự tin cậy**.

## 8. Kết quả policy: Permit, Deny, NotApplicable và Indeterminate

Một số policy engine phân biệt bốn loại kết quả:

| Kết quả | Ý nghĩa khái niệm | Hành vi tại PEP |
| --- | --- | --- |
| **Permit** | Đã chứng minh được đủ điều kiện cho phép theo policy đang áp dụng. | Tiếp tục thực thi các bước cần thiết, không bỏ qua validation nghiệp vụ. |
| **Deny** | Policy đánh giá và kết luận không cho phép. | Không thực hiện thao tác bảo vệ; trả lỗi theo contract. |
| **NotApplicable** | Không có policy nào áp dụng cho request/action này. | **Không coi là Permit**; thường deny by default. |
| **Indeterminate** | Không thể quyết định do thiếu thuộc tính, lỗi cấu hình hoặc lỗi phụ thuộc. | **Không coi là Permit**; ghi rõ loại lỗi, chọn HTTP status thích hợp. |

Không có chuẩn bắt mọi ứng dụng dùng đúng bốn tên này; đây là **mô hình thiết kế** hữu ích để tránh lỗi `if (!deny) allow`.

### 8.1. Pseudocode an toàn

```ts
type Decision = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

async function enforceReadCertificate(
  principal: VerifiedPrincipal,
  certificate: Certificate
) {
  const decision: Decision = await policy.evaluate({
    principal,
    action: "certificate.read",
    resource: {
      certificateId: certificate.id,
      tenantId: certificate.tenantId,
      learnerId: certificate.learnerId,
      courseId: certificate.courseId
    }
  });

  if (decision === "PERMIT") {
    return projectAuthorizedFields(certificate, principal);
  }

  if (decision === "INDETERMINATE") {
    // Không cấp quyền; báo loại lỗi hạ tầng/policy theo taxonomy.
    throw new AuthorizationDependencyError();
  }

  // DENY và NOT_APPLICABLE đều không cấp quyền.
  throw new AccessDeniedError();
}
```

Ví dụ TypeScript là **pseudocode**, không đại diện một thư viện cụ thể. Việc ném exception phải được middleware chuyển thành response phù hợp, không log dữ liệu nhạy cảm.

### 8.2. Cẩn thận với giá trị rỗng và toán tử fallback

```js
// Sai: thiếu membership lại chuyển thành quyền rộng.
const allowedTenants = principal.allowedTenants || ["*"];

// Đúng về hướng an toàn: thiếu membership thì không Permit.
if (!Array.isArray(principal.allowedTenants)) {
  return "INDETERMINATE";  // hoặc deny tùy nguyên nhân có xác minh được.
}
if (!principal.allowedTenants.includes(resource.tenantId)) {
  return "DENY";
}
```

Nếu `allowedTenants=[]`, đó có thể là **không có tenant được phép**, không phải tín hiệu “lỗi cache, hãy dùng tất cả”. Cần phân biệt missing, null và danh sách rỗng theo domain contract.

## 9. HTTP status: từ chối truy cập nhưng không nhập nhằng nguyên nhân

| Tình huống | HTTP status thường phù hợp | Ghi chú |
| --- | --- | --- |
| Không gửi access token trong API yêu cầu Bearer | **`401 Unauthorized`** | Có `WWW-Authenticate` challenge thích hợp. |
| Token sai chữ ký, hết hạn, sai audience hoặc không được chấp nhận | **`401 Unauthorized`** | Có thể dùng `invalid_token` theo Bearer challenge. |
| Đã xác thực, token hợp lệ nhưng không đủ scope/action | **`403 Forbidden`** | Có thể báo `insufficient_scope`. |
| Đủ scope nhưng không được xem object thuộc tenant khác | **`403` hoặc `404 Not Found`** | `404` có thể tránh tiết lộ sự tồn tại của đối tượng. |
| Tài nguyên thật sự không tồn tại | **`404 Not Found`** | Không công bố nguyên nhân nội bộ vượt phạm vi quyền. |
| Policy service lỗi/timeout không xác minh được quyền | Thường **`503 Service Unavailable`** hoặc 5xx phù hợp | Không Permit; không giả làm thiếu scope vĩnh viễn. |
| Client yêu cầu thao tác trên trạng thái không hợp lệ dù đã được phép | **`409 Conflict`** hoặc lỗi nghiệp vụ khác | Tách quyền với bất biến trạng thái. |
| Request JSON sai cú pháp | **`400 Bad Request`** | Không cho parser exception biến thành bypass quyền. |

Việc chọn `403` hay `404` đối với tài nguyên không được phép cần **chính sách chống rò rỉ thông tin nhất quán**. Không giả định `404` là quyền truy cập hợp lệ, và không dùng response body tiết lộ tên/owner của tài nguyên bị ẩn.

### 9.1. Ví dụ thiếu token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="certificate-api"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/auth-required",
  "title": "Authentication required",
  "status": 401,
  "code": "AUTH_REQUIRED"
}
```

### 9.2. Ví dụ token đủ hợp lệ nhưng thiếu quyền

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="certificate-api", error="insufficient_scope", scope="certificates.issue"
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_denied_8245

{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Access denied",
  "status": 403,
  "code": "INSUFFICIENT_SCOPE",
  "requestId": "req_denied_8245"
}
```

### 9.3. Ví dụ lỗi không đánh giá được policy

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_pdp_8245

{
  "type": "https://api.example.test/problems/authorization-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "AUTHORIZATION_UNAVAILABLE",
  "requestId": "req_pdp_8245"
}
```

Các trường `code`, `requestId` là **extension của hợp đồng ứng dụng** trong ví dụ Problem Details; không phải bắt buộc với mọi API. **Không trả chi tiết role, policy nội bộ, certificate owner hoặc tenant của người khác** trong body.

## 10. Ngăn BOLA/IDOR: kiểm tra quyền ở từng tài nguyên

Một handler không an toàn:

```ts
// Không đủ: token có scope read nhưng không kiểm owner/tenant.
const cert = await certificates.findById(req.params.id);
return res.json(cert);
```

Một thiết kế tốt hơn:

```ts
const principal = requireVerifiedPrincipal(req);
const cert = await certificates.findVisibleToPrincipal({
  certificateId: req.params.id,
  principal
});
if (cert === null) {
  // Không tiết lộ có tồn tại chứng chỉ ở tenant khác hay không.
  return res.status(404).json(problem("RESOURCE_NOT_FOUND"));
}
return res.json(projectAuthorizedFields(cert, principal));
```

Ví dụ thứ hai dùng một **hàm khái niệm** mà implementation phải thực thi đúng phạm vi quyền. Việc đặt tên `findVisibleToPrincipal` **không tự bảo đảm bảo mật** nếu bên trong hàm chỉ lọc theo token scope mà bỏ tenant/ownership.

### 10.1. Đối tượng được tham chiếu bằng ID do caller chọn

Không chỉ `GET`, các thao tác như `PATCH /orders/{id}`, `DELETE /documents/{id}` và `POST /certificates/{id}/revoke` đều có nguy cơ BOLA. Không được để một caller thay path ID và sửa/xóa tài nguyên người khác.

### 10.2. Tránh rò sự tồn tại qua message và latency

Nếu khi ID đúng nhưng không có quyền API trả `403 "Certificate belongs to tenant_B"` còn ID không tồn tại trả `404`, response đã tiết lộ thông tin. Nếu yêu cầu ẩn sự tồn tại, response code/body và phần nào cả thời gian xử lý cần được xem xét. Không thể bảo đảm mọi timing side channel biến mất tuyệt đối, nhưng nên tránh khác biệt rõ ràng không cần thiết.

### 10.3. Kiểm quyền **trước** khi thực hiện tác dụng phụ

Không gọi `deleteCertificate(id)` rồi mới kiểm `canRevoke`. Với các thao tác có tác dụng phụ, cần bảo đảm không có side effect bên ngoài trước khi quyền được chứng minh. Trong hệ thống phân tán, điều này còn liên quan transaction và TOCTOU (điều kiện thay đổi giữa kiểm tra và ghi).

## 11. Cô lập tenant trong truy vấn tập hợp

Một lỗi nặng có thể xuất hiện khi API list chỉ lọc theo `status` nhưng không áp tenant scope:

```sql
-- KHÔNG AN TOÀN cho API đa tenant:
SELECT certificate_id, learner_id, status
FROM certificates
WHERE status = 'ISSUED'
ORDER BY issued_at DESC
LIMIT 20;
```

Truy vấn cần ràng buộc phạm vi quyền:

```sql
-- SQL minh họa, tenant ID phải đến từ identity context đã xác minh.
SELECT certificate_id, learner_id, status
FROM certificates
WHERE tenant_id = :authorized_tenant
  AND status = 'ISSUED'
ORDER BY issued_at DESC, certificate_id DESC
LIMIT :limit_plus_one;
```

Nếu principal được phép truy cập **nhiều tenant**, cần cơ chế đánh giá từng tenant/role và danh sách tenant có thẩm quyền, không đơn giản tin vào `?tenantId=all`.

### 11.1. Phân trang phải thực hiện trong tập **được phép đọc**

Một sai sót phổ biến:

1. Truy vấn 20 bản ghi đầu toàn hệ thống;
2. Dùng service lọc bỏ bản ghi người gọi không được xem;
3. Trả trang còn 3 bản ghi và cursor theo bản ghi thứ 20 toàn hệ thống.

Điều này có thể:
- Tạo trang “rỗng” dù phía sau còn dữ liệu được phép;
- Rò rỉ thông tin qua `totalCount`, `hasNextPage` hoặc thời gian;
- Làm cursor không nhất quán với tập được phép;
- Tăng tải và mở rộng rủi ro nếu lọc phía ứng dụng bị bỏ sót.

Ưu tiên đánh giá **phạm vi bắt buộc trước/đồng thời với filter, sort và pagination**, trong query hoặc một cơ chế tập kết quả đã được giới hạn quyền. Với policy quá phức tạp không đẩy được xuống DB, cần thiết kế thuật toán phân trang theo tập đã được cho phép, đồng thời kiểm thử giới hạn rò rỉ.

### 11.2. `COUNT(*)` và thống kê cũng là dữ liệu được bảo vệ

Không chỉ item list. `totalCount=120000` có thể tiết lộ quy mô giao dịch của tenant khác nếu count được tính trước khi lọc quyền. Các endpoint như summary, facets, autocomplete, search suggestion và aggregation phải dùng **cùng phạm vi authorization** theo hợp đồng.

### 11.3. Cursor không phải mã cấp quyền

Một cursor có chữ ký/HMAC hợp lệ chỉ cho biết token không bị sửa theo cơ chế đó. **Mỗi trang GET vẫn phải xác thực và kiểm quyền hiện tại**. Nếu quyền bị thu hồi giữa trang 1 và 2, token cũ không được tiếp tục cho phép xem dữ liệu không còn được ủy quyền.

## 12. Quyền trên trường dữ liệu: tránh Broken Object Property Level Authorization

Có thể caller được phép đọc một chứng chỉ nhưng **không được xem tất cả trường**. Ví dụ một API lưu:

```json
{
  "certificateId": "cert_123",
  "learnerId": "usr_71",
  "learnerName": "Người học A",
  "dateOfBirth": "2000-01-01",
  "contactEmail": "hidden@example.test",
  "internalReviewNotes": "Private review",
  "status": "ISSUED"
}
```

Giảng viên có quyền xem trạng thái cấp chứng chỉ nhưng có thể **không cần** ngày sinh, email liên hệ hoặc ghi chú nội bộ. Một response an toàn có thể chỉ gồm:

```json
{
  "certificateId": "cert_123",
  "learnerName": "Người học A",
  "status": "ISSUED"
}
```

Dữ liệu ở ví dụ là giả định. Quyền xem trường nào phụ thuộc chính sách quyền riêng tư, mục đích sử dụng và quan hệ với chủ thể dữ liệu.

### 12.1. Dùng whitelist/projection, không chỉ ẩn vài trường

Nếu model nội bộ thêm trường `taxIdentifier` sau một phiên bản, phép serialize toàn bộ object rồi xóa vài tên trường cũ có thể làm lộ trường mới. Nên xây **response projection được cho phép** theo role, tenant và purpose, và kiểm thử rằng các trường nhạy cảm không tự lọt ra sau khi schema tiến hóa.

### 12.2. Quyền ghi trường cần kiểm riêng

Một người dùng có thể sửa `displayName` nhưng không được sửa `tenantId`, `certificateStatus` hoặc `approvedBy`. API phải chống **mass assignment**:

```json
{
  "displayName": "Tên hiển thị mới",
  "tenantId": "tenant_other",
  "certificateStatus": "ISSUED",
  "isAdmin": true
}
```

Chỉ các trường nằm trong **write allowlist của operation** mới được áp dụng. Các trường ngoài phạm vi có thể bị từ chối (thường an toàn hơn việc lặng lẽ bỏ qua) theo contract đã công bố. `additionalProperties: false` ở schema giúp bắt một số trường không được khai báo, nhưng **không thay kiểm quyền** đối với trường hợp lệ về cú pháp mà caller không được phép sửa.

## 13. Tạo tài nguyên: tenant và owner không được do client tự quyết tùy ý

Ví dụ:

```http
POST /v1/certificate-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Content-Type: application/json

{
  "completionAttemptId": "cmp_123",
  "tenantId": "tenant_other",
  "issueAs": "admin"
}
```

Nếu client không được quyền chọn tenant hoặc `issueAs`, server phải từ chối hoặc bỏ trường theo một schema rõ; **không dùng các trường đó làm nguồn quyền**. Tenant/subject thường lấy từ identity context đã kiểm tra và liên kết dữ liệu nghiệp vụ.

### 13.1. Quyền tạo gồm cả kiểm tra quan hệ đầu vào

Ngay cả khi caller có scope `certificates.issue`, cần kiểm tra:
- `completionAttemptId` tồn tại và thuộc tenant nào;
- Đã hoàn thành đủ điều kiện cấp hay chưa;
- Người gọi có quyền cấp cho học viên/khóa học đó không;
- Có yêu cầu trùng hoặc chứng chỉ đã cấp theo idempotency/business rule không;
- Tài nguyên mới được gắn đúng tenant/owner lấy từ nguồn có thẩm quyền;
- Các trường server-managed được sinh ở phía server.

Không chỉ kiểm endpoint `POST` rồi chấp nhận mọi foreign key do client gửi.

### 13.2. Mặc định quyền mới phải an toàn

Trường `visibility` vắng mặt không được tự thành `PUBLIC` nếu chính sách yêu cầu private theo mặc định. Trường `role` vắng mặt không được tự thành ADMIN. Đặc biệt với API tạo tài nguyên, default của trường quyền cần được thiết kế cùng chủ nghiệp vụ, không dựa vào hành vi ngẫu nhiên của ORM.

## 14. Cập nhật và thu hồi: kiểm tra quyền trước từng chuyển trạng thái

Giả sử API hỗ trợ:

```text
PATCH /v1/certificate-requests/{id}
POST  /v1/certificates/{id}/revoke
```

Có thể có những quy tắc khác nhau:
- Học viên được sửa ghi chú riêng khi yêu cầu còn `DRAFT`.
- Giảng viên được xác nhận hoàn thành khi có phân công đúng khóa.
- Chỉ vai trò có quyền thu hồi mới được chuyển `ISSUED → REVOKED`.
- Một certificate thuộc tenant khác luôn không được sửa, bất kể trạng thái.

**Scope cho loại thao tác chưa đủ**; việc chuyển trạng thái cụ thể còn cần business authorization và concurrency handling.

### 14.1. TOCTOU: giữa kiểm tra và ghi, dữ liệu có thể đổi

Một cách thực hiện nguy hiểm:

```text
T1 Đọc certificate.status = PENDING và owner hợp lệ.
T2 Kiểm canIssue = true.
T3 Certificate bị chuyển tenant/thu hồi quyền hoặc đổi trạng thái.
T4 Ghi status = ISSUED mà không kiểm điều kiện hiện tại.
```

Nên bảo vệ bất biến trong cùng đơn vị nguyên tử phù hợp, chẳng hạn transaction, khóa phiên bản/ETag, conditional update, hoặc cơ chế chuyên biệt. Ví dụ SQL khái niệm:

```sql
UPDATE certificate_requests
SET status = 'ISSUED',
    version = version + 1
WHERE request_id = :request_id
  AND tenant_id = :authorized_tenant
  AND status = 'APPROVED'
  AND version = :expected_version;
```

Nếu ảnh hưởng 0 dòng, phải kiểm tra xung đột/trạng thái hoặc quyền theo policy **mà không tiết lộ dữ liệu ngoài phạm vi**. Đây không phải giải pháp toàn diện cho mọi quan hệ ABAC/ReBAC: nếu quyền phụ thuộc bảng khác, hệ thống còn cần cách bảo đảm quan hệ/quyền **không bị thay đổi trái với bất biến** trong khoảng chuyển trạng thái.

### 14.2. ETag/If-Match không phải phép kiểm phân quyền

`If-Match` giúp phát hiện update trên phiên bản cũ theo ngữ nghĩa HTTP. Nó **không chứng minh** caller có quyền sửa tài nguyên. Tài nguyên vừa đúng ETag nhưng thuộc tenant khác vẫn phải bị từ chối.

### 14.3. DELETE cũng cần kiểm quyền và side effects

Việc xóa có thể kéo theo event, notification, dữ liệu audit hoặc tác vụ bù trừ. Không được gọi tác dụng phụ trước rồi mới phát hiện không đủ quyền. Nếu tác vụ bất đồng bộ, cần lưu quyết định/nguồn quyền có thẩm quyền theo chính sách và xử lý trường hợp quyền bị thu hồi trước khi worker chạy.

## 15. Batch, bulk, export và search phải kiểm quyền theo **mọi phần tử**

Một API bulk minh họa:

```http
POST /v1/certificates/batch-export HTTP/1.1
Authorization: Bearer ACCESS_TOKEN_REDACTED
Content-Type: application/json

{
  "certificateIds": ["cert_own_1", "cert_other_2", "cert_own_3"]
}
```

Nếu có một ID ngoài phạm vi, server có các lựa chọn hợp lệ tùy hợp đồng:

1. **All-or-nothing:** từ chối toàn request, không xuất dữ liệu nào; đơn giản để tránh lộ thông tin và đối soát.
2. **Per-item result:** chỉ xử lý các phần tử đã chứng minh quyền; với phần tử không được phép, trả lỗi **không lộ sự tồn tại** theo policy. Cần định nghĩa transactional/partial-success semantics.
3. **Filtered authorized set:** dùng cho list/search, chỉ trả đối tượng được phép; không tiết lộ số lượng bản ghi bị ẩn nếu không cần.

Điều **không được** làm: chỉ kiểm quyền của phần tử đầu tiên rồi áp cho cả batch. Nếu 100 phần tử có 99 hợp lệ và 1 không hợp lệ, hệ thống vẫn phải giữ ranh giới quyền cho phần tử thứ 100.

### 15.1. Export kéo dài nhiều phút

Một yêu cầu export được nhận lúc 10:00 rồi worker chạy lúc 10:20. Nếu quyền bị thu hồi lúc 10:10, hệ thống phải có chính sách rõ:
- Kiểm quyền khi **tạo job**;
- Kiểm lại trước khi **đọc dữ liệu và tạo file** nếu cần;
- Kiểm quyền khi **tải file**;
- Có expiry và kiểm soát link truy cập;
- Không giữ dữ liệu đa tenant chỉ vì một lần xác thực cũ còn tồn tại trong queue.

Snapshot dữ liệu không đồng nghĩa snapshot quyền vĩnh viễn.

### 15.2. Presigned URL không được thay authorization chung

Một link tải tạm thời có chữ ký có thể là **capability** với phạm vi/thời hạn được thiết kế riêng, nhưng không nên nhầm nó với quyền truy cập không giới hạn. Cần xác định object, thời gian hết hạn, cách thu hồi, audit và bảo vệ URL khỏi chia sẻ ngoài ý muốn. Không đưa URL tải dữ liệu nhạy cảm vào log hoặc ticket công khai.

## 16. Worker, event và webhook: quyền phải đi qua bất đồng bộ đúng cách

Khi API trả `202 Accepted`, business job có thể chạy sau khi HTTP request ban đầu kết thúc:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Certificate API
    participant Q as Queue
    participant W as Worker
    participant D as Business Store
    C->>A: POST certificate request + token
    A->>A: Xác thực, kiểm quyền, validate
    A->>D: Ghi operationId + tenantId + actor/policy context
    A->>Q: Enqueue operationId
    A-->>C: 202 Accepted + operationId
    Q->>W: operationId
    W->>D: Load operation và quyền/chính sách hiện hành phù hợp
    W->>W: Kiểm điều kiện thao tác còn được phép
    alt Được phép
      W->>D: Commit cấp chứng chỉ có kiểm soát
    else Không đủ bằng chứng/quyền
      W->>D: Mark failed / await review theo contract
    end
```

Không nên sao chép nguyên **bearer access token của user** vào job kéo dài nhiều giờ, vì token có thể hết hạn hoặc lộ qua queue/log. Worker thường dùng **service identity được giới hạn quyền**, kết hợp một **operation record** cho biết actor gốc, tenant và hành động đã được yêu cầu/chấp nhận, cộng quy tắc kiểm lại quyền khi thực thi.

### 16.1. Quyết định lại hay dùng snapshot quyền?

Hai chính sách đều có ngữ cảnh:

- **Recheck quyền tại lúc thực thi** khi thao tác nhạy cảm và việc thu hồi quyền cần có hiệu lực trước tác dụng phụ.
- **Honor an already accepted commitment** khi nghiệp vụ định nghĩa rõ request đã được phê duyệt và trở thành một nghĩa vụ độc lập, với các bất biến được ghi/audit.

Điểm quan trọng không phải chọn một quy tắc cho mọi job, mà là **nêu chính sách, mốc chốt và phạm vi quyết định**. Không mặc định “đã có job trong queue thì worker có toàn quyền”, cũng không tạo thêm lỗi tính nhất quán do tự ý thay policy mà không quản lý.

### 16.2. Event và webhook không mặc nhiên đáng tin

Webhook nhận từ một đối tác cần xác minh nguồn/ chữ ký/credential theo giao thức đã thỏa thuận, kiểm tra event ID và idempotency. Một event có `tenantId` không phải chứng cứ tenant đó đáng tin nếu message chưa xác thực. Không để message `CertificateIssued` do người ngoài gửi tự cập nhật mọi chứng chỉ mà bỏ qua bảo vệ phía resource server.

## 17. Cache và thay đổi quyền: lỗi “đã từng được phép”

Caching có thể tăng hiệu năng nhưng nguy hiểm nếu key không đủ phạm vi.

| Loại cache | Rủi ro | Yêu cầu |
| --- | --- | --- |
| **Decision cache** | Quyền đã bị thu hồi nhưng kết quả Permit cũ còn hiệu lực. | TTL, invalidation, policy version, subject/resource/scope key và độ mới chấp nhận được. |
| **Identity cache** | Danh sách tenant của user đã đổi nhưng cache dùng bản cũ. | Xử lý thu hồi quyền, version hoặc revalidation theo mức rủi ro. |
| **HTTP response cache** | Tenant B nhận response nhạy cảm của tenant A. | Cache key gắn với quyền/tenant, `Vary` và chính sách `private/no-store` khi phù hợp. |
| **DB/query cache** | Query result không gồm tenant scope trong key. | Query key và kiểm quyền đầy đủ; không trả object chưa được lọc. |
| **Export artifact cache** | File được tạo khi user còn quyền nhưng tải sau khi mất quyền. | Kiểm tra quyền khi phân phối và cơ chế expiry/revoke. |

### 17.1. Cache của quyết định phải đúng ngữ cảnh

Một kết quả `PERMIT subject=usr_71, action=read, resource=cert_123` **không thể dùng** cho `cert_456` chỉ vì cùng role. Nếu dùng `policyVersion`, `tenantId` và trạng thái đối tượng trong key, vẫn cần kiểm tra liệu các thuộc tính có thay đổi không và mức staleness được chấp nhận.

### 17.2. CORS và cache không phải authorization

CORS kiểm soát JavaScript cross-origin trong browser, không thay thế token/tenant authorization. Một response mang `Access-Control-Allow-Origin` không có nghĩa mọi client được đọc dữ liệu. Ngược lại, cache server/CDN phải bảo vệ dữ liệu theo phạm vi quyền dù CORS có cấu hình đúng.

### 17.3. Từ chối khi policy cache không đáng tin

Nếu cache hết hạn và nguồn policy không truy cập được, **không mặc định dùng Permit cũ vô hạn**. Có thể có một quy tắc **stale-while-error** cho một số dữ liệu ít rủi ro, nhưng với quyền truy cập nhạy cảm cần quyết định rõ độ mới và chính sách thu hồi; một “fallback” không được phê duyệt có thể vi phạm fail closed.

## 18. Quan sát, audit và quyền riêng tư

Một log phân quyền hữu ích có thể ghi:

```json
{
  "timestamp": "2026-11-27T03:15:12Z",
  "requestId": "req_abc_123",
  "route": "GET /v1/certificates/{id}",
  "subjectId": "usr_71",
  "subjectType": "user",
  "tenantScope": "tenant_A",
  "action": "certificate.read",
  "resourceType": "certificate",
  "resourceId": "cert_123",
  "decision": "DENY",
  "reasonCode": "RESOURCE_SCOPE_MISMATCH",
  "policyVersion": "cert-policy-v4",
  "httpStatus": 404
}
```

Đây là ví dụ giả định. Khi log chứa ID người dùng, đối tượng hoặc tenant, phải có **kiểm soát truy cập, thời hạn lưu và giảm tối thiểu thông tin** phù hợp. Không log raw access token, refresh token, mật khẩu, địa chỉ riêng tư hoặc toàn bộ chứng chỉ chỉ để debug.

### 18.1. Mã lý do nội bộ không nhất thiết trả công khai

Một denial có thể có `reasonCode=RESOURCE_SCOPE_MISMATCH` trong log nội bộ, nhưng response công khai chỉ báo `RESOURCE_NOT_FOUND` để không tiết lộ sự tồn tại/tenant của đối tượng. Hai lớp thông tin khác nhau giúp vừa điều tra được vừa giữ quyền riêng tư.

### 18.2. Điều tra bằng request ID không cấp quyền xem dữ liệu

Bộ phận hỗ trợ có request ID cũng phải xác thực/được phân quyền để xem log giao dịch thuộc tenant đó. Không dùng mã tương quan như mật khẩu truy cập vào hệ thống log.

### 18.3. Đo tỷ lệ deny và lỗi dependency riêng

Metric nên phân tách:
- `authorization_denied_total` theo route/action/reason category;
- `authorization_indeterminate_total` do thiếu thuộc tính hoặc dependency;
- `policy_decision_latency`, cache hit/miss;
- `authn_failures_total`;
- Số lần chặn truy cập sai tenant, sai object hoặc trường bị cấm.

Không đưa request ID hay user ID vào **metric labels cardinality cao**. Thống kê aggregate không được làm lộ thông tin tenant nhỏ nếu chia sẻ ra ngoài.

## 19. Hiệu năng và độ tin cậy của đường kiểm tra quyền

Phân quyền có thể cần truy DB, cache hoặc policy engine. Tối ưu độ trễ là cần thiết nhưng không thể “bỏ kiểm quyền khi tải cao”.

### 19.1. Một ngân sách xử lý giả định

```text
Client → Gateway token validation
       → API load resource metadata
       → Policy evaluation
       → Resource query + projection
       → HTTP response
```

Các bước có thể gộp hoặc thay thứ tự nếu implementation giữ bất biến. Hệ thống nên đo p95/p99 thời gian xác thực, load thuộc tính, PDP và query để tìm cổ chai; dùng cache hợp lệ, precomputed membership hoặc predicate pushdown để giảm số lần truy vấn. Nhưng mỗi tối ưu phải trả lời: **khi role/tenant/quyền đổi, kết quả Permit cũ có thể tồn tại tối đa bao lâu?**

### 19.2. Policy service timeout

Nếu PDP timeout:
- Không gọi protected operation bằng cách giả định đã Permit.
- Không retry policy vô hạn trên request đang chờ vì có thể khuếch đại tải.
- Có total deadline, circuit breaker và backoff giới hạn theo thiết kế.
- Ghi request ID, category lỗi và dependency latency.
- Trả phản hồi phù hợp (ví dụ `503`) không lộ topology.

### 19.3. Deny có thể rẻ hơn Permit nhưng không được rò dữ liệu

Không nhất thiết phải load toàn bộ bản ghi trước khi biết caller không có scope cơ bản; có thể từ chối sớm. Với object-level policy, có thể dùng truy vấn có tenant scope để tránh đọc dữ liệu ngoài quyền ngay từ DB. Tuy nhiên tránh trả chi tiết khác nhau khiến caller phân biệt được tài nguyên tồn tại nhưng không thuộc quyền.

## 20. Thiết kế hợp đồng HTTP/OpenAPI cho least privilege

Một endpoint minh họa:

```http
GET /v1/certificates/cert_123 HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Accept: application/json
```

Một bản mô tả OpenAPI 3.1 rút gọn:

```yaml
openapi: 3.1.0
info:
  title: Certificate API
  version: 1.0.0
components:
  securitySchemes:
    certificateOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://auth.example.test/oauth2/token
          scopes:
            certificates.read: Đọc chứng chỉ trong phạm vi được cấp
            certificates.issue: Cấp chứng chỉ theo quyền ứng dụng
paths:
  /v1/certificates/{certificateId}:
    get:
      summary: Đọc chứng chỉ thuộc phạm vi người gọi được phép
      parameters:
        - name: certificateId
          in: path
          required: true
          schema:
            type: string
      security:
        - certificateOAuth: [certificates.read]
      responses:
        "200":
          description: Chứng chỉ được phép đọc
        "401":
          description: Không có token hợp lệ
        "403":
          description: Caller không đủ quyền
        "404":
          description: Chứng chỉ không tồn tại hoặc không được tiết lộ theo policy
        "503":
          description: Tạm không xác minh được quyền do phụ thuộc dịch vụ
```

Đây là **ví dụ mô tả một flow client credentials**, không có nghĩa API thật chỉ hỗ trợ client credentials hoặc mọi người dùng phải dùng flow này. OpenAPI security scheme khai báo scope cần thiết cho operation, nhưng **không tự triển khai** kiểm tra tenant/owner/field-level hay ranh giới tin cậy.

### 20.1. Public contract và internal policy cần hai tầng

Public contract nên mô tả:
- Cơ chế xác thực được chấp nhận;
- Scope hoặc khả năng cần có;
- Quyền trên đối tượng ở mức dễ hiểu;
- Ngữ nghĩa `401/403/404`, loại lỗi hạ tầng và request ID;
- Không tiết lộ dữ liệu nhạy cảm qua danh sách/response;
- Cách xử lý khi quyền bị thu hồi, idempotency/retry nếu có.

Internal policy mới chứa các rule và nguồn thuộc tính chi tiết, audit, exceptions, phiên bản, testing. Không cần công bố toàn bộ rule engine hoặc tên cơ sở dữ liệu nội bộ ra API công khai.

### 20.2. Thay đổi policy có thể phá tương thích dù JSON không đổi

Nếu trước đây giảng viên được xem chứng chỉ sau khi khóa học kết thúc, nhưng policy mới yêu cầu “đang được phân công”, client cũ có thể nhận `403`/`404` thay vì `200`. Đây là **thay đổi hành vi**; có thể cần thông báo, migration, rà soát quyền truy cập và hỗ trợ khách hàng. Không phải thay đổi quyền nào cũng nên giữ quyền cũ để tương thích: khi cần khắc phục rò rỉ, **an toàn ưu tiên**, nhưng vẫn cần quản lý tác động và truyền thông.

## 21. Bộ kiểm thử phân quyền theo từng ranh giới

Một bộ test chỉ dùng “admin đọc được, user không đọc được” là chưa đủ. Cần kiểm tra **các tổ hợp quyền/tenant/trạng thái/thiếu thông tin**.

### 21.1. Ma trận kịch bản

| Subject/context | Action/resource | Kỳ vọng |
| --- | --- | --- |
| Không có token | Đọc certificate bảo vệ | Không Permit; `401`. |
| Token sai audience | Đọc Certificate API | Không Permit; `401` hoặc lỗi token phù hợp. |
| Token hợp lệ, thiếu `certificates.read` | GET certificate | Không Permit; thường `403`. |
| Có `certificates.read`, đúng tenant, đúng ownership | GET certificate | Có thể Permit sau đủ policy. |
| Có scope read, sai tenant | GET certificate | Không Permit; `403/404` theo policy. |
| Giảng viên có role nhưng không dạy khóa liên quan | GET certificate của học viên khác | Không Permit. |
| Support agent có ticket hết hạn | GET dữ liệu hỗ trợ | Không Permit. |
| Thiếu tenant context bắt buộc | GET list | Không chuyển sang all tenants. |
| PDP timeout | GET hoặc DELETE | Không Permit; phản ánh lỗi hạ tầng. |
| Cursor được ký nhưng caller mất quyền | GET trang tiếp | Không Permit/giới hạn lại tập. |
| PATCH gửi `role=ADMIN` do caller không có quyền | Cập nhật hồ sơ | Từ chối field ngoài write rights. |
| Batch chứa 1 certificate của tenant khác | Export nhiều certificate | Không xuất certificate ngoài quyền. |
| Job được cấp trước khi quyền bị thu hồi | Worker thực thi sau đó | Theo chính sách mốc quyền đã công bố; không tự vượt quyền. |
| Cache Permit sai context | Đọc object khác | Không dùng lại quyết định không tương thích. |

### 21.2. Kiểm thử tiêu cực phải bao gồm bypass qua các tuyến khác

Cùng một tài nguyên có thể lộ qua:
- Endpoint trực tiếp `GET /certificates/{id}`;
- Danh sách `GET /certificates`;
- Search `GET /search?q=...`;
- Export `POST /exports`;
- Batch API;
- Webhook hoặc event consumer;
- Cache/CDN;
- Link tải đính kèm.

Kiểm tra quyền chỉ ở endpoint chi tiết mà bỏ các tuyến khác là không đủ. Kiểm thử nên chạy qua **từng đường truy cập thực sự**.

## 22. Tiêu chí chấp nhận Given–When–Then

### AC-01 — Không có token không được đọc tài nguyên

```gherkin
Given Certificate API yêu cầu Bearer token cho endpoint đọc
When client gọi GET /v1/certificates/cert_123 mà không có Authorization
Then API không trả nội dung chứng chỉ
And API trả 401 cùng Bearer challenge phù hợp
```

### AC-02 — Token đúng scope nhưng sai tenant vẫn bị từ chối

```gherkin
Given caller có token hợp lệ và scope certificates.read
And certificate X thuộc tenant B mà caller chỉ được quyền tenant A
When caller gọi GET /v1/certificates/X
Then API không trả dữ liệu X
And response dùng 403 hoặc 404 theo chính sách chống lộ tồn tại
```

### AC-03 — Thiếu tenant context không mở tất cả dữ liệu

```gherkin
Given API list yêu cầu phạm vi tenant được xác minh
And identity context không có tenant hợp lệ vì không xác minh được
When caller gọi GET /v1/certificates
Then API không tự áp tenant wildcard
And không trả certificate của tenant bất kỳ
And log ghi nguyên nhân không thể xác định phạm vi theo chính sách bảo vệ
```

### AC-04 — Không có policy phù hợp không thành Permit

```gherkin
Given API được triển khai thêm một action chưa có policy cho phép
When caller gửi request tới action đó
Then PEP không cho phép thực thi action
And không sử dụng kết quả NotApplicable làm Permit
```

### AC-05 — PDP không khả dụng phải fail closed

```gherkin
Given endpoint cần quyết định quyền từ policy service
And policy service timeout trước khi trả quyết định
When client gọi endpoint
Then hệ thống không thực thi thao tác được bảo vệ
And trả lỗi hạ tầng phù hợp theo hợp đồng, ví dụ 503
And không đánh tráo nguyên nhân thành caller chắc chắn thiếu quyền
```

### AC-06 — Giảng viên thiếu quan hệ với khóa học không được xem

```gherkin
Given caller có role INSTRUCTOR và scope certificates.read
And caller không được phân công giảng dạy khóa học liên quan certificate X
When caller đọc X
Then API không Permit chỉ dựa trên role INSTRUCTOR
And không tiết lộ thông tin học viên ngoài quyền
```

### AC-07 — Field-level authorization không rò ghi chú nội bộ

```gherkin
Given caller có quyền xem trạng thái certificate nhưng không được đọc internalReviewNotes
When API trả certificate cho caller
Then response không có internalReviewNotes
And serializer không tự thêm trường mới nhạy cảm khi domain model thay đổi
```

### AC-08 — Mass assignment không đổi quyền

```gherkin
Given caller chỉ được sửa displayName trên hồ sơ
When caller PATCH gửi cả displayName và isAdmin bằng true
Then API không ghi isAdmin từ input không có quyền
And báo lỗi field bị cấm theo schema/policy
```

### AC-09 — List và total count tuân thủ tenant scope

```gherkin
Given tenant A có 2 certificates và tenant B có 5 certificates
And caller chỉ được đọc tenant A
When caller gọi list có pagination và count
Then items chỉ chứa chứng chỉ của tenant A
And count/hasNextPage không được tính từ dữ liệu tenant B theo contract
```

### AC-10 — Cursor không mở quyền khi chuyển tenant

```gherkin
Given cursor C được phát cho tenant A
And caller tenant B không có quyền xem dữ liệu A
When caller B gửi C tới endpoint list
Then API kiểm tra quyền hiện tại và phạm vi cursor
And không trả dữ liệu tenant A
```

### AC-11 — Batch không áp quyền phần tử đầu cho cả danh sách

```gherkin
Given batch chứa certificate A1 thuộc tenant A và certificate B1 thuộc tenant B
And caller chỉ có quyền đọc tenant A
When caller yêu cầu export batch
Then hệ thống không xuất B1
And áp chính sách lỗi toàn batch hoặc per-item đã công bố
```

### AC-12 — Quyền bị thu hồi ảnh hưởng job theo policy

```gherkin
Given job cấp chứng chỉ được tiếp nhận lúc quyền còn hiệu lực
And quyền của actor bị thu hồi trước khi worker thực thi
And policy yêu cầu kiểm quyền lại tại thời điểm thực thi
When worker xử lý job
Then worker không cấp chứng chỉ chỉ dựa trên quyền snapshot cũ
And ghi trạng thái xử lý và nguyên nhân có thể đối soát
```

### AC-13 — Cập nhật có điều kiện không thay thế authorization

```gherkin
Given caller có ETag mới nhất của certificate thuộc tenant khác
When caller gửi PATCH kèm If-Match hợp lệ về phiên bản
Then API vẫn kiểm tra quyền theo tenant và action
And không ghi thay đổi lên certificate ngoài quyền
```

### AC-14 — Cache không dùng lại Permit sai đối tượng

```gherkin
Given caller được Permit đọc certificate X
And decision cache chứa kết quả này
When caller yêu cầu certificate Y mà chưa có quyền tương ứng
Then API không tái sử dụng Permit của X để mở Y
And quyết định được kiểm tra trong đúng phạm vi subject-action-resource-context
```

### AC-15 — Phản hồi lỗi không lộ thông tin đối tượng khác

```gherkin
Given X là certificate ngoài phạm vi của caller
When caller yêu cầu X
Then response công khai không ghi tenantId, owner hoặc trường dữ liệu của X
And log nội bộ có requestId để hỗ trợ theo quyền
```

## 23. Bài thực hành: API chứng chỉ đa tổ chức

**Bối cảnh:** Một nền tảng học trực tuyến phục vụ nhiều tổ chức. Mỗi tổ chức (tenant) có học viên, giảng viên, khóa học và chứng chỉ. API cho phép:

```text
GET   /v1/certificates
GET   /v1/certificates/{certificateId}
POST  /v1/certificate-requests
PATCH /v1/certificate-requests/{id}
POST  /v1/certificates/{id}/revoke
POST  /v1/certificates/batch-export
GET   /v1/exports/{jobId}/download
```

### 23.1. Các chủ thể

| Chủ thể | Quyền mong muốn |
| --- | --- |
| Học viên | Đọc chứng chỉ của chính mình trong tenant hiện có quyền. |
| Giảng viên | Đọc chứng chỉ của những học viên thuộc khóa mình đang phụ trách, trong phạm vi tenant. |
| Quản trị tenant | Quản lý một số workflow chứng chỉ **của tenant đó**, không có quyền mặc nhiên trên tenant khác. |
| Worker cấp chứng chỉ | Thực hiện những operation hợp lệ đã tiếp nhận, dưới service identity với phạm vi rõ. |
| Nhân viên hỗ trợ | Được cấp quyền tạm phục vụ điều tra ticket, giới hạn dữ liệu và có audit. |

### 23.2. Nhiệm vụ

1. Viết policy cho `certificate.read` theo **scope, tenant, sở hữu hoặc quan hệ giảng dạy**. Nêu điều kiện bắt buộc không được thiếu.
2. Thiết kế quy tắc khi principal không có tenant, khi certificate không tìm thấy, và khi PDP/nguồn quan hệ lỗi.
3. Viết hai truy vấn SQL: một truy vấn không an toàn, một truy vấn có tenant scope và sắp xếp xác định phục vụ pagination.
4. Tạo response schema công khai cho học viên và giảng viên; giải thích trường nào không nên lộ.
5. Chỉ ra lỗi mass assignment khi client PATCH `tenantId`, `status` hoặc `approvedBy`.
6. Chọn chính sách bulk export: all-or-nothing hoặc per-item, xử lý bản ghi ngoài phạm vi.
7. Thiết kế export bất đồng bộ và quy tắc kiểm quyền tại lúc tạo, thực thi và tải file.
8. Đề xuất decision-cache key và cách thu hồi khi role/tenant/assignment thay đổi.
9. Viết response `401`, `403`/`404` và `503` của lỗi authorization dependency theo contract.
10. Thiết kế audit record gồm request ID, action, resource, decision, policy version nhưng không lộ token.
11. Viết tối thiểu ba test phủ được **scope hợp lệ nhưng sai tenant**, **PDP timeout** và **tải export sau khi bị thu hồi quyền**.
12. Thảo luận thay đổi policy giảng viên từ “đã từng dạy” sang “đang dạy”: cần thông báo, version, migration hoặc ngoại lệ nào?

### 23.3. Lời giải định hướng

Một thiết kế tốt sẽ:
- Phân quyền theo **cùng tập thuộc tính đã được xác minh**, không tin tenant từ body;
- Có **Permit tường minh** cho thao tác được phép; mọi tình huống thiếu điều kiện bắt buộc không Permit;
- Phân biệt **Deny vì không đủ quyền** với **Indeterminate do lỗi hạ tầng**;
- Áp quyền ở list/search/batch/export/webhook, không chỉ GET theo ID;
- Kiểm tra quyền trong khoảng giao dịch phù hợp để tránh race condition;
- Dùng projection cho từng loại response và hạn chế thông tin cá nhân;
- Gắn request ID, operation ID và policy version để điều tra và đối soát.

Không có một thuật toán quyết định phân quyền tối ưu cho mọi nghiệp vụ. Điều cần đạt là **hợp đồng rõ, nguồn quyền có thẩm quyền, thất bại an toàn và kiểm thử toàn bộ các đường truy cập**.

## 24. Những hiểu lầm cần tránh

| Hiểu lầm | Hậu quả | Cách hiểu đúng |
| --- | --- | --- |
| “Token hợp lệ thì có thể xem mọi object.” | BOLA/IDOR. | Kiểm scope, tenant, ownership/relationship và điều kiện business. |
| “Role ADMIN ở một tenant là admin toàn hệ thống.” | Rò dữ liệu xuyên tenant. | Role luôn cần phạm vi và chính sách rõ. |
| “Thiếu tenant → dùng tất cả để tiện.” | Một request không đủ context trở thành truy cập rộng. | Không Permit khi thiếu tenant bắt buộc. |
| “Nếu policy service lỗi thì cho qua để giữ uptime.” | Fail open trên đường kiểm soát quan trọng nhất. | Fail closed; status hạ tầng đúng loại. |
| “Mọi lần không Permit đều là 403.” | Không phân biệt thiếu token, thiếu quyền và dependency outage. | Chọn HTTP status theo nguyên nhân, vẫn không cấp quyền. |
| “Gateway đã kiểm token nên service không cần kiểm object.” | Quyền object-level bị bỏ sót. | Chốt trách nhiệm PEP nhiều tầng. |
| “Bộ lọc tenant ở frontend là đủ.” | Caller có thể tự sửa request. | Ràng buộc ở backend/query. |
| “Đã dùng cursor ký số thì không cần kiểm quyền ở trang sau.” | Token bị dùng lại sau khi quyền mất. | Authorization mỗi trang và scope trong query. |
| “Danh sách không lộ object nhưng COUNT không sao.” | Lộ quy mô/hoạt động của tenant khác. | Áp quyền cho count, search, aggregate. |
| “Response model có thể serialize toàn bộ entity.” | Lộ field nhạy cảm khi schema mở rộng. | Projection/allowlist field theo policy. |
| “Có ETag là đủ an toàn cho PATCH.” | ETag không kiểm danh tính/quyền. | Authorization độc lập với optimistic concurrency. |
| “Batch chỉ cần kiểm phần tử đầu.” | Một ID lạ phá cô lập dữ liệu. | Kiểm quyền mỗi phần tử hoặc lọc qua tập được phép. |
| “Job đã vào queue thì worker có toàn quyền.” | Quyền bị thu hồi vẫn bị vượt qua. | Policy rõ về mốc chốt/quyền thực thi và service identity. |
| “Cache Permit có thể dùng cho mọi tài nguyên của role đó.” | Quyền sai object hoặc trạng thái. | Cache key đủ subject-action-resource-context, invalidation. |
| “CORS bảo vệ dữ liệu khỏi các client backend.” | CORS không áp cho mọi HTTP client. | Dùng xác thực và authorization độc lập. |
| “Request ID là bằng chứng người báo có quyền xem log.” | Support data leak. | Phân quyền tra cứu và audit. |
| “Đổi policy mà JSON không đổi thì không ảnh hưởng tích hợp.” | Client cũ bất ngờ gặp 403/404. | Quản trị thay đổi hành vi, ưu tiên khắc phục lỗ hổng. |
| “Không thấy log nghĩa là hành động chưa chạy.” | Kết luận sai về side effect sau timeout. | Đối soát trạng thái nguồn có thẩm quyền. |

## 25. Checklist trước khi công bố hợp đồng phân quyền

- [ ] Mỗi endpoint có **action/permission mapping** tường minh; action chưa có policy không tự được Permit.
- [ ] Đã xác định nguồn tin cậy của subject, client, tenant, role, scope và ownership.
- [ ] Quyền tối thiểu theo thao tác, đối tượng, trường, thời hạn và điều kiện nghiệp vụ.
- [ ] Tách xác thực token khỏi quyết định phân quyền tài nguyên cụ thể.
- [ ] Có kiểm tra tenant/owner/relationship ngay cả khi token và scope hợp lệ.
- [ ] Không tin `tenantId`, `role`, `X-User-Id` do caller tự gửi nếu chưa xác minh.
- [ ] Quy tắc missing/null/empty trên thuộc tính quyền được định nghĩa; thiếu điều kiện thiết yếu không Permit.
- [ ] Phân biệt Permit, Deny, NotApplicable và Indeterminate tại nơi thực thi.
- [ ] PDP/PIP timeout hoặc mất kết nối không dẫn tới fail open; status/log phản ánh lỗi hạ tầng.
- [ ] Có `401` với Bearer challenge cho trường hợp thiếu/không hợp lệ credential.
- [ ] Có `403`/`404` an toàn cho sai quyền đối tượng, không lộ dữ liệu tenant khác.
- [ ] Đã kiểm tra BOLA trên GET, PATCH, DELETE, action endpoint và các ID tham chiếu trong body.
- [ ] List, count, search, filter, pagination và export chỉ hoạt động trên tập được phép.
- [ ] Response sử dụng projection/field allowlist; dữ liệu nhạy cảm không tự xuất hiện khi model mở rộng.
- [ ] Input ghi có allowlist và quyền theo field, chống mass assignment.
- [ ] Với update có điều kiện, đã bảo vệ concurrency/TOCTOU; ETag không thay quyền.
- [ ] Batch/bulk kiểm tra mỗi phần tử hoặc áp toàn tập qua cơ chế đủ quyền.
- [ ] Export/job bất đồng bộ có mốc kiểm quyền và quy tắc quyền bị thu hồi rõ.
- [ ] Webhook/event được xác minh và không dùng tenant trong message chưa tin cậy.
- [ ] Cache Permit/identity/response có đủ scope, TTL và invalidation phù hợp.
- [ ] Mỗi request/page vẫn kiểm quyền hiện hành theo policy, kể cả khi có cursor/snapshot.
- [ ] Có log/audit quyết định, request ID, policy version và mã lý do nội bộ nhưng không ghi token.
- [ ] Kiểm thử cả trường hợp bị từ chối và lỗi dependency, không chỉ trường hợp được phép.
- [ ] Có negative tests xuyên tenant, role, object, field, list, count, batch, export, cache và job.
- [ ] Đã đánh giá thay đổi policy như thay đổi hành vi hợp đồng, với kế hoạch truyền thông/migration phù hợp.
- [ ] Bộ phận hỗ trợ có thể điều tra theo quyền mà không xem quá mức dữ liệu cá nhân.

**Ghi nhớ:** **quyền tối thiểu** quy định mức quyền cần cấp; **từ chối theo mặc định** yêu cầu không Permit nếu chưa có policy cho phép; **fail closed** bảo đảm việc không xác minh được quyền vì thiếu thông tin hoặc lỗi phụ thuộc **không biến thành quyền truy cập**. Token đúng scope vẫn cần được kiểm tra **tenant, quan hệ với đối tượng, trường dữ liệu và trạng thái nghiệp vụ**. Một API tích hợp đáng tin cậy phải duy trì những bất biến đó qua mọi con đường truy cập — từ GET và PATCH tới list, cache, queue và export — đồng thời phản ánh lỗi HTTP chính xác, bảo vệ quyền riêng tư và quản trị tương thích khi chính sách thay đổi.
