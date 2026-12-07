# Phân biệt xác thực, phân quyền và kiểm soát truy cập

Trong một ứng dụng web, **đăng nhập thành công không đồng nghĩa với được phép thực hiện mọi thao tác**. Hệ thống có thể xác định chính xác người gọi API, nhưng vẫn làm lộ dữ liệu khi quên kiểm tra người đó có quyền xem tài nguyên đang được yêu cầu hay không. Ngược lại, một chính sách quyền được viết rất chặt chẽ sẽ không giúp ích nếu ứng dụng tin vào vai trò do trình duyệt tự gửi lên.

Bài học thuộc chương **Nền tảng web** của module **DEVSECOPS_SAST_DAST**. Ta sẽ phân biệt ba khái niệm **xác thực** (*authentication*), **phân quyền** (*authorization*) và **kiểm soát truy cập** (*access control*); sau đó liên hệ các sai sót thường gặp với cách phát hiện, kiểm chứng bằng **SAST** (Semgrep, CodeQL), **DAST** (OWASP ZAP) và kiểm thử API có ngữ cảnh trong CI/CD.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích câu hỏi mà mỗi khái niệm trả lời: *người gọi là ai*, *được phép làm gì*, và *hệ thống thực thi quyết định đó ra sao*.
2. Phân biệt **phiên đăng nhập**, **chứng thực danh tính**, **vai trò**, **quyền**, **chủ sở hữu** và **phạm vi tenant**.
3. Nhận diện lỗi **Broken Access Control**, **IDOR/BOLA**, gọi chức năng vượt quyền và kiểm soát thuộc tính đối tượng không đầy đủ.
4. Viết một ma trận quyền, hiện thực hóa kiểm tra phía máy chủ và thiết kế kiểm thử với người dùng hợp lệ, không đăng nhập và người dùng không đủ quyền.
5. Đánh giá giới hạn của Semgrep, CodeQL, ZAP và dùng kết quả phối hợp với kiểm thử nghiệp vụ để xử lý cảnh báo đúng cách.

## 2. Ba khái niệm có vai trò khác nhau

### 2.1. Xác thực — *Authentication* (AuthN)

**Xác thực** là quá trình kiểm tra bằng chứng để thiết lập hoặc xác nhận **danh tính của chủ thể đang tương tác với hệ thống**. Chủ thể (*principal*) có thể là người dùng, tài khoản dịch vụ hoặc ứng dụng được ủy thác.

Ví dụ: người dùng đăng nhập bằng mật khẩu kết hợp mã xác thực đa yếu tố; máy khách gửi một phiên đăng nhập hợp lệ; dịch vụ nội bộ xuất trình chứng chỉ đã được tin cậy. Kết quả phù hợp là: “request này đang gắn với chủ thể `user-42` ở trạng thái đã xác thực”.

Xác thực **không** trả lời chủ thể đó có quyền đọc đơn hàng `ORD-501`, sửa tài khoản khác hoặc duyệt hoàn tiền hay không. Một tài khoản có thật, phiên hợp lệ và danh tính chính xác vẫn có thể gửi yêu cầu **vượt quyền**.

### 2.2. Phân quyền — *Authorization* (AuthZ)

**Phân quyền** là quá trình ra quyết định **một chủ thể cụ thể có được thực hiện một hành động cụ thể trên một tài nguyên cụ thể, trong bối cảnh cụ thể, hay không**.

Một quyết định phân quyền thường cần bốn thành phần:

| Thành phần | Ví dụ | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Subject — chủ thể** | Người dùng A, nhân viên hỗ trợ, service account | Chủ thể đã được xác thực và quyền của họ có còn hiệu lực không? |
| **Action — hành động** | `read`, `create`, `update`, `delete`, `approve_refund` | Hành động nào đang được yêu cầu, kể cả khi HTTP method không đổi? |
| **Resource — tài nguyên** | Đơn hàng `ORD-501`, báo cáo lương, hồ sơ khách | Tài nguyên thuộc ai, tenant nào, trạng thái nào? |
| **Context — ngữ cảnh** | Thời gian, tenant, trạng thái đơn, chính sách tổ chức | Có điều kiện nào giới hạn quyền tại thời điểm yêu cầu không? |

Có thể diễn đạt chính sách ở mức ý tưởng như sau:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY

ALLOW khi:
  subject đã được xác thực
  AND subject có quyền thực hiện action
  AND resource thuộc phạm vi subject được truy cập
  AND các điều kiện nghiệp vụ áp dụng đều được đáp ứng
Ngược lại: DENY
```

Ví dụ, nhân viên hỗ trợ có quyền `orders.read` nhưng chỉ đối với đơn thuộc nhóm khách hàng được phân công. Vai trò “support” là **một điều kiện**, chưa phải toàn bộ quyết định; vẫn phải kiểm tra **đối tượng** và **phạm vi**.

### 2.3. Kiểm soát truy cập — *Access Control*

**Kiểm soát truy cập** là tập hợp **chính sách, quy trình và cơ chế** dùng để quyết định và thực thi việc chủ thể nào được truy cập tài nguyên hoặc chức năng nào. Phân quyền là phần **quyết định**, còn kiểm soát truy cập bao gồm cả **đặt chính sách, thực thi, giám sát và kiểm tra quyết định đó**.

Một hệ thống kiểm soát truy cập thường có:

- **Điểm thực thi chính sách** (*Policy Enforcement Point — PEP*): chặn hoặc cho qua request, chẳng hạn middleware hoặc lớp truy cập dữ liệu ở server.
- **Nơi quyết định chính sách** (*Policy Decision Point — PDP*): đánh giá vai trò, quyền, chủ sở hữu và điều kiện rồi trả `ALLOW`/`DENY`.
- **Nguồn thuộc tính/chính sách**: danh sách quyền, quan hệ thành viên, tenant, trạng thái tài nguyên, chính sách tổ chức.
- **Ghi nhận và kiểm tra**: audit sự kiện nhạy cảm, kiểm thử từ chối và cho phép, theo dõi các thay đổi vai trò.

Các thành phần này có thể nằm trong cùng một ứng dụng hoặc được phân tách; tên gọi giúp xác định **nơi phải thi hành quyền**. Việc chỉ ẩn nút “Xóa” trên giao diện không tạo được PEP đáng tin cậy, bởi người dùng vẫn có thể tự gửi HTTP request tới API.

### 2.4. Đối chiếu trực tiếp

| Tiêu chí | Xác thực (AuthN) | Phân quyền (AuthZ) | Kiểm soát truy cập (Access Control) |
| --- | --- | --- | --- |
| Câu hỏi | **Ai đang gọi?** | **Có được làm việc này với tài nguyên này không?** | **Chính sách được áp dụng và thực thi bằng cách nào?** |
| Đầu vào điển hình | Mật khẩu/MFA, session, token đã xác minh | Danh tính, quyền, hành động, tài nguyên, ngữ cảnh | Chính sách, các điểm thực thi, quy tắc, audit |
| Kết quả | Danh tính đã xác thực hoặc từ chối | `ALLOW`/`DENY` | Cho/chặn truy cập theo quyết định, ghi nhận sự kiện khi cần |
| Sai sót ví dụ | Chấp nhận token sai chữ ký | Cho khách B đọc đơn của A | Kiểm tra quyền trên UI nhưng API bỏ qua |
| Bằng chứng kiểm thử | Token thiếu/sai/hết hạn bị từ chối | Vai trò/đối tượng không đủ quyền bị từ chối | Mọi đường truy cập đều áp dụng chính sách thống nhất |

## 3. Luồng xử lý một yêu cầu web đúng cách

Xét yêu cầu `GET /api/orders/501` được gửi kèm thông tin phiên. Một luồng xử lý điển hình:

```mermaid
flowchart TD
    C[Trình duyệt / API client] --> R[Request tới server]
    R --> I{Thông tin xác thực hợp lệ?}
    I -->|Không| U[401 Unauthorized]
    I -->|Có| S[Danh tính chủ thể đã xác minh]
    S --> P[Đọc hành động, tài nguyên và chính sách]
    P --> A{Chủ thể có quyền với đối tượng này?}
    A -->|Không| D[403 Forbidden hoặc 404 có chủ đích]
    A -->|Có| X[Thực thi hành động tại server]
    X --> L[Trả kết quả và ghi sự kiện cần audit]
```

Luồng trên là khung tư duy, không bắt buộc mọi ứng dụng phải tách đúng các bước bằng middleware. Trong nhiều hệ thống, kiểm tra quyền theo đối tượng được thực hiện ngay trong câu truy vấn dữ liệu nhằm **chỉ lấy về tài nguyên mà chủ thể có quyền**.

Nếu token đã xác minh hợp lệ, ứng dụng biết chủ thể nào gửi request. Tuy nhiên, `orderId=501` là **đầu vào của client**, không phải bằng chứng rằng đơn 501 thuộc người đó. Quyết định truy cập phải dùng **quan hệ đáng tin cậy ở server**, ví dụ bản ghi đơn hàng có `customer_id = subject.id` và `tenant_id = subject.tenant_id`.

### HTTP 401, 403 và 404 khác nhau thế nào?

| Mã | Tình huống thường dùng | Lưu ý thực hành |
| --- | --- | --- |
| `401 Unauthorized` | Chưa có thông tin xác thực hợp lệ hoặc phiên/token không được chấp nhận | Tên mã HTTP dễ gây nhầm; về thực tế thường biểu thị **cần xác thực**. Với cơ chế Bearer, phản hồi có thể kèm `WWW-Authenticate` theo chuẩn giao thức |
| `403 Forbidden` | Đã biết danh tính nhưng không được cấp quyền cho thao tác | Đừng chuyển thành `200` với dữ liệu nhạy cảm “đã che một phần” nếu chính sách yêu cầu không được truy cập |
| `404 Not Found` | Không có tài nguyên; đôi khi được dùng có chủ đích để không tiết lộ sự tồn tại của tài nguyên không được phép xem | Test phân quyền phải xác nhận tài nguyên thực sự tồn tại bằng tài khoản có quyền, tránh kết luận nhầm vì ID sai |

Phản hồi `200` ở endpoint thành công **chỉ chứng minh request cụ thể được phục vụ**; không chứng minh kiểm tra quyền đã đúng cho mọi vai trò và đối tượng.

## 4. Danh tính, phiên đăng nhập và token: đừng nhầm chứng thực với quyền

### 4.1. Session cookie

Ứng dụng web thường xác thực người dùng và tạo **phiên ở server**, sau đó gửi cookie chứa định danh phiên. Trên mỗi request, server tra cứu phiên, kiểm tra còn hợp lệ rồi liên kết với chủ thể. Cấu hình cookie như `Secure`, `HttpOnly` và `SameSite` giúp giảm một số rủi ro; vẫn cần bảo vệ khỏi **CSRF** theo kiểu ứng dụng và luồng thao tác, cũng như quản lý hết hạn, thu hồi và cố định phiên (*session fixation*).

Cookie session **không** chứng minh chủ thể có quyền với mọi đơn hàng. Thao tác cấp lại, thu hồi hoặc hết hạn phiên cũng không thay thế kiểm tra phân quyền cấp tài nguyên tại từng request.

### 4.2. Bearer access token và JWT

Với API, client có thể sử dụng **access token**; khi sử dụng JWT, server phải kiểm tra chữ ký và các điều kiện áp dụng như **issuer (`iss`)**, **audience (`aud`)**, **thời hạn (`exp`)**, trạng thái hiệu lực, thuật toán được phép và vòng đời khóa. Hệ thống phải biết token được thiết kế cho API nào; không coi nội dung JWT chỉ vì giải mã được là đáng tin.

Thông tin như `sub`, `scope`, `roles`, `tenant_id` có thể góp phần vào quyết định phân quyền **sau khi token đã được xác minh**. Tuy nhiên:

- **Token hợp lệ không tự cấp mọi quyền**: `scope=orders.read` có thể cho biết loại thao tác được cấp phép nhưng chưa quyết định **đơn hàng nào** được đọc.
- **Claim có thể cũ**: nếu một người vừa bị thu hồi quyền, hệ thống cần chính sách về vòng đời token, kiểm tra quyền hiện hành hoặc cách thu hồi phù hợp độ nhạy cảm.
- **ID token và access token có mục đích khác nhau** trong các luồng OpenID Connect/OAuth: không mặc định dùng ID token dành cho client làm token gọi mọi API.
- **Thông tin client tự truyền không phải nguồn quyền**: `role=admin` hay `tenantId=7` trong body/query/header tùy ý không thể thay thế thuộc tính do server thiết lập và xác minh.

OAuth 2.0 là framework **ủy quyền** và cấp quyền truy cập cho ứng dụng theo những luồng cụ thể; OpenID Connect bổ sung lớp **xác thực danh tính**. Việc có OAuth/OIDC không tự động bảo đảm an toàn phân quyền đối tượng bên trong API.

### 4.3. Vì sao CORS, ẩn nút và HTTPS chưa đủ?

**HTTPS** bảo vệ dữ liệu khi truyền giữa các điểm kết nối phù hợp; **CORS** điều khiển cách trình duyệt cho phép một origin đọc phản hồi xuyên origin; **ẩn nút ở frontend** điều khiển trải nghiệm giao diện. Cả ba đều **không phải cơ chế thay thế kiểm tra quyền tại server**. API vẫn phải xử lý đúng request gửi trực tiếp bằng script, curl, thiết bị di động hoặc một client khác.

Tương tự, việc xác thực bằng MFA nâng độ tin cậy về danh tính, nhưng **không sửa lỗi đọc/sửa tài nguyên của người khác**. Một người dùng xác thực mạnh vẫn có thể thiếu quyền cho hành động yêu cầu.

## 5. Các mô hình phân quyền thông dụng

Việc chọn mô hình phụ thuộc cấu trúc chủ thể, tài nguyên và chính sách nghiệp vụ. Hệ thống thực tế thường kết hợp nhiều mô hình.

| Mô hình | Nguyên tắc | Phù hợp với | Giới hạn cần nhận biết |
| --- | --- | --- | --- |
| **RBAC — Role-Based Access Control** | Quyền gắn với **vai trò**, chủ thể được gán vai trò | `viewer`, `editor`, `support`, `admin`; chức năng khác nhau theo vai trò | Vai trò đơn lẻ không thể hiện đầy đủ quyền đối với từng bản ghi hoặc tenant |
| **ABAC — Attribute-Based Access Control** | Quyết định dựa trên **thuộc tính chủ thể, tài nguyên, hành động, môi trường** | Dữ liệu theo vùng, bộ phận, trạng thái, thời gian hoặc mức nhạy cảm | Chính sách phức tạp cần nguồn thuộc tính đáng tin và kiểm thử đầy đủ |
| **ReBAC — Relationship-Based Access Control** | Quyền xuất phát từ **quan hệ** như chủ sở hữu, thành viên nhóm, người được chia sẻ | Tài liệu dùng chung, nhóm dự án, cây tổ chức, chia sẻ tài nguyên | Cần kiểm soát thay đổi quan hệ, kế thừa và hiệu lực quyền |
| **ACL — Access Control List** | Danh sách chủ thể/nhóm được phép hành động trên tài nguyên | Chia sẻ một tài liệu cho A, B với các quyền khác nhau | Phải quản lý đồng bộ danh sách khi tài nguyên và chủ thể tăng |

### 5.1. RBAC: đúng chức năng nhưng có thể sai dữ liệu

Giả sử có các vai trò `customer`, `support`, `admin`:

| Vai trò | Xem đơn của chính mình | Xem đơn khách khác | Hoàn tiền | Quản lý người dùng |
| --- | --- | --- | --- | --- |
| `customer` | Có | Không | Không | Không |
| `support` | Theo chính sách tài khoản hỗ trợ | Chỉ trong phạm vi được giao | Có thể cần phê duyệt riêng | Không |
| `admin` | Theo chính sách quản trị | Trong phạm vi tổ chức được quản trị | Theo chính sách quyền tài chính | Trong phạm vi quản trị |

`support` có quyền vào chức năng xem đơn hàng **chưa đủ** để khẳng định mọi đơn đều được xem. Cần bổ sung kiểm tra `assigned_team`, `tenant_id`, trạng thái hay phân công công việc. Một vai trò rộng nhưng kiểm soát đối tượng lỏng là nguồn gốc phổ biến của lỗi truy cập vượt quyền.

### 5.2. ABAC và ReBAC: quyết định tại cấp tài nguyên

Ví dụ chính sách: “Một thành viên được đọc tài liệu nếu thuộc nhóm của dự án, dự án nằm trong tenant hiện tại và tài liệu không bị khóa đối với nhóm đó”. Quyết định này cần xét **quan hệ thành viên**, **thuộc tính dự án** và **trạng thái tài liệu** chứ không chỉ `role=member`.

```text
subject.id = U42
action = "documents.read"
resource = { id: D19, project_id: P7, tenant_id: T3, visibility: "team" }
context = { current_tenant: T3 }

ALLOW khi:
  authenticated(U42)
  AND member_of(U42, P7)
  AND project_tenant(P7) == T3
  AND permitted_by_visibility(U42, D19)
```

**Nguyên tắc cốt lõi:** cấu trúc vai trò thuận tiện để quản trị quyền, nhưng chính sách phải thể hiện chính xác điều kiện truy cập của **hành động và đối tượng đang yêu cầu**. Nên từ chối mặc định (*deny by default*) với trường hợp không có quy tắc cho phép rõ ràng, và chỉ cấp quyền cần thiết (*least privilege*).

## 6. Những lỗ hổng thường gặp: xác thực hợp lệ nhưng kiểm soát truy cập sai

### 6.1. IDOR và BOLA — truy cập trực tiếp đối tượng vượt quyền

**IDOR (Insecure Direct Object Reference)** là mô tả quen thuộc cho việc dùng định danh tài nguyên do client cung cấp nhưng không kiểm tra quyền tương ứng; trong bối cảnh API, **BOLA (Broken Object Level Authorization)** nhấn mạnh lỗi phân quyền **cấp đối tượng**. Chúng có quan hệ gần gũi nhưng không nên coi mọi API có ID là lỗ hổng.

Ví dụ, khách A đăng nhập và gửi:

```http
GET /api/orders/501 HTTP/1.1
Authorization: Bearer <token-của-A>
```

Nếu đơn `501` thuộc khách B mà API vẫn trả dữ liệu, đây là dấu hiệu rõ về **truy cập đối tượng không được phép**. Đổi ID tuần tự chỉ là **cách phát hiện một đường truy cập**, không phải nguyên nhân gốc. Chuyển ID sang UUID ngẫu nhiên có thể làm khó dò đoán, nhưng **không thay thế kiểm tra quyền**.

Một lỗi tương tự xảy ra trong ứng dụng nhiều tenant: nhân viên ở tổ chức X thay `tenant_id` hoặc `projectId` trong request để xem dữ liệu tổ chức Y. Kiểm tra mỗi `user.role === 'admin'` mà quên phạm vi tổ chức có thể gây **lộ dữ liệu xuyên tenant**.

### 6.2. BFLA — gọi chức năng vượt quyền

**Broken Function Level Authorization (BFLA)** xảy ra khi một chủ thể truy cập được chức năng vốn chỉ dành cho vai trò hoặc quyền cao hơn. Ví dụ:

```text
POST /api/admin/users/42/disable
```

Ứng dụng chỉ yêu cầu đăng nhập, không kiểm tra `users.disable`, khiến khách thường gọi được endpoint quản trị. Đây là kiểm tra **quyền thực hiện chức năng**, ngay cả khi không có chuyện đổi ID tài nguyên của người khác.

### 6.3. Quyền trên thuộc tính đối tượng và mass assignment

Một API cho phép cập nhật hồ sơ có thể chấp nhận `displayName`, nhưng lại gán nguyên `req.body` vào bản ghi và vô tình nhận các trường `role`, `isVerified`, `tenantId` hoặc `creditLimit` từ client. Đây là ví dụ về thiếu kiểm soát **thuộc tính nào được phép đọc/ghi**. Cần phân biệt quyền `profile.update` với quyền sửa những thuộc tính nhạy cảm trong hồ sơ.

```js
// Ví dụ sai: client điều khiển mọi thuộc tính trong payload.
await users.update(req.params.userId, req.body);

// Ý tưởng an toàn: chỉ ánh xạ trường được phép sau khi kiểm tra quyền.
const allowedChanges = { displayName: req.body.displayName };
await users.update(authorizedUserId, allowedChanges);
```

Code thứ hai chỉ minh họa **allowlist thuộc tính**; `authorizedUserId` phải được xác định từ một quyết định phân quyền đúng ở server. Nếu chưa xác minh người dùng có quyền sửa hồ sơ đó, việc lọc trường vẫn chưa đủ.

### 6.4. Lỗi qua đường xử lý khác hoặc theo trạng thái

Ứng dụng có thể kiểm tra quyền ở endpoint đọc dữ liệu nhưng bỏ qua khi tải file, xuất CSV, tải ảnh, cập nhật hàng loạt, xử lý tác vụ nền hoặc nhận webhook. Cũng có thể kiểm tra quyền khi tạo tác vụ mà quên xác minh lại trước khi thực hiện tác vụ có độ trễ trong bối cảnh quyền đã thay đổi.

Ví dụ: chỉ người tạo đơn được hủy đơn **trước khi giao hàng**, nhưng API `cancel` kiểm tra chủ sở hữu mà không kiểm tra trạng thái đã giao. Đây là thiếu điều kiện phân quyền/nghiệp vụ theo **trạng thái tài nguyên**, dù đăng nhập và vai trò đều đúng.

## 7. Ví dụ mã nguồn: phân biệt xác thực đúng và phân quyền sai

Giả sử ứng dụng Node.js/Express dùng PostgreSQL và một middleware `requireAuthenticated` đã được triển khai đúng: middleware xác minh phiên hoặc token, kiểm tra thời hạn và thiết lập `req.auth = { userId, tenantId }` từ nguồn **đã xác minh**, không đọc tùy ý từ request body. Đoạn ví dụ tập trung vào **kiểm tra quyền đọc đơn hàng**, không phải hướng dẫn tự viết middleware xác thực cho production.

### 7.1. Đoạn mã có nguy cơ BOLA

```js
app.get('/api/orders/:orderId', requireAuthenticated, async (req, res) => {
  const result = await db.query(
    'SELECT id, customer_id, tenant_id, total FROM orders WHERE id = $1',
    [req.params.orderId]
  );
  if (result.rows.length === 0) return res.sendStatus(404);
  return res.json(result.rows[0]);
});
```

Request đã trải qua **AuthN**: `requireAuthenticated` xác định người gọi. Nhưng câu truy vấn chỉ dùng **ID từ client**, nên nếu tài nguyên tồn tại, ứng dụng trả kết quả mà chưa kiểm tra **chủ sở hữu hoặc tenant**. Đây là một điểm yếu kiểm soát truy cập có thể tạo lỗ hổng khi API được triển khai và người dùng có thể yêu cầu đơn không thuộc mình.

Thêm `WHERE id = $1` với truy vấn tham số là biện pháp đúng để xử lý **nối chuỗi SQL**, nhưng **không sửa được thiếu phân quyền**. SQL injection và BOLA là hai loại điểm yếu khác nhau.

### 7.2. Đoạn mã kiểm tra theo danh tính và phạm vi dữ liệu

Giả định endpoint này dành **riêng cho khách hàng xem đơn của chính họ**; nhân viên hỗ trợ dùng đường xử lý khác với chính sách và kiểm thử riêng:

```js
app.get('/api/orders/:orderId', requireAuthenticated, async (req, res) => {
  const orderId = Number(req.params.orderId);
  if (!Number.isSafeInteger(orderId) || orderId <= 0) {
    return res.sendStatus(400);
  }

  const { userId, tenantId } = req.auth; // Middleware xác thực thiết lập.
  const result = await db.query(
    `SELECT id, customer_id, tenant_id, total
       FROM orders
      WHERE id = $1 AND customer_id = $2 AND tenant_id = $3`,
    [orderId, userId, tenantId]
  );

  if (result.rows.length === 0) return res.sendStatus(404);
  return res.json(result.rows[0]);
});
```

Trong bản này, kiểm tra quyền được ràng buộc trực tiếp vào **truy vấn lấy dữ liệu**: chỉ truy xuất một đơn khi trùng ID, chủ sở hữu và tenant thuộc danh tính đã xác minh. Nếu khách A đưa ID của khách B, truy vấn không trả bản ghi và API trả `404` theo chính sách không tiết lộ sự tồn tại của tài nguyên.

**Giới hạn và yêu cầu triển khai:** mã trên dùng ID số dương an toàn và schema giả định; nếu hệ thống dùng UUID, điều kiện kiểm tra đầu vào cần thay đổi. Nếu `tenantId` có thể được chuyển đổi bởi một người dùng có quyền trên nhiều tenant, middleware và logic chọn tenant phải **xác minh quyền thành viên**, không chỉ tin vào giá trị query/header. Đối với thao tác ghi có tranh chấp đồng thời, cần thực thi kiểm tra quyền và cập nhật trong một thao tác nhất quán/transaction phù hợp; tránh kiểm tra ở bước đầu nhưng trạng thái hoặc quyền đã thay đổi trước lúc ghi.

### 7.3. Phân quyền là một phần của kiểm soát truy cập toàn hệ thống

Một bản sửa chỉ ở route `GET` chưa bảo đảm những đường sau đều an toàn:

```text
GET    /api/orders/{id}          # đọc đơn
PATCH  /api/orders/{id}          # sửa đơn
POST   /api/orders/{id}/cancel   # hủy đơn
GET    /api/orders/{id}/invoice  # hóa đơn, có thể chứa dữ liệu nhạy cảm
GET    /api/orders/export        # xuất nhiều đơn
POST   /api/orders/bulk          # thao tác hàng loạt
```

Mỗi đường cần chính sách cho **hành động và tài nguyên cụ thể**. Endpoint xuất danh sách phải ràng buộc truy vấn với quyền người gọi; endpoint thao tác hàng loạt phải kiểm tra quyền **trên từng phần tử**, không chỉ kiểm tra quyền trên danh sách nói chung; endpoint sửa phải hạn chế thuộc tính được sửa và xác minh trạng thái nghiệp vụ.

## 8. Xây ma trận quyền để thiết kế kiểm thử

Một ma trận quyền mô tả **ai được làm gì trên tài nguyên nào và theo điều kiện nào**. Ví dụ hệ thống quản lý đơn hàng B2C với nhiều tenant và các tài khoản thử nghiệm:

- `ANON`: chưa đăng nhập.
- `A`: khách của tenant `T1`, sở hữu đơn `O-A`.
- `B`: khách khác thuộc `T1`, sở hữu đơn `O-B`.
- `C`: khách thuộc tenant `T2`, sở hữu đơn `O-C`.
- `SUPPORT-T1`: nhân viên hỗ trợ `T1`, có quyền xem đơn thuộc phạm vi đã phân công.

| Chủ thể | `GET O-A` | `GET O-B` | `GET O-C` | `PATCH O-A` | `POST /admin/users` |
| --- | --- | --- | --- | --- | --- |
| `ANON` | Từ chối vì thiếu xác thực | Từ chối | Từ chối | Từ chối | Từ chối |
| `A` | **Cho phép** | Từ chối | Từ chối | Theo chính sách sửa đơn của chính mình | Từ chối |
| `B` | Từ chối | **Cho phép** | Từ chối | Từ chối | Từ chối |
| `C` | Từ chối | Từ chối | **Cho phép** | Từ chối | Từ chối |
| `SUPPORT-T1` | Chỉ nếu được phân công | Chỉ nếu được phân công | Từ chối | Theo quyền/điều kiện tác vụ | Từ chối |

Những trường “theo chính sách” cần được chuyển thành **quy tắc rõ ràng** trước khi viết assert; không tự diễn giải chúng thành cho phép. Với `A` và `B`, dù cùng tenant, người dùng vẫn không mặc định có quyền đọc đơn của nhau. Với `C`, cần kiểm thử **cách ly tenant** bên cạnh kiểm thử chủ sở hữu.

### 8.1. Kết hợp kiểm thử dương tính và âm tính

Kiểm thử **dương tính** xác nhận đối tượng được phép vẫn truy cập được: A đọc `O-A` thành công. Kiểm thử **âm tính** xác nhận người không được phép bị từ chối: B đọc `O-A` thất bại; C đọc `O-A` thất bại; ANON đọc `O-A` thất bại.

Chỉ kiểm tra “B nhận `404`” là chưa đủ: có thể test đang dùng ID không tồn tại. Phải đồng thời chứng minh **A đọc được đúng tài nguyên đó**. Với API sửa, còn phải xác minh **dữ liệu gốc không thay đổi** sau yêu cầu bị từ chối; chỉ nhìn mã HTTP đôi khi bỏ sót lỗi “thực hiện rồi mới trả lỗi”.

## 9. Thực hành kiểm thử API nhiều danh tính

Ví dụ dùng Playwright API để thực thi những trường hợp cốt lõi trên **staging có dữ liệu giả**. Tất cả URL, token và ID tài nguyên được cấp qua biến môi trường hoặc hệ thống quản lý secret của CI; không ghi chúng vào repository hoặc log.

```js
// tests/security/order-authorization.spec.js
import { test, expect } from '@playwright/test';

const env = (name) => {
  const value = process.env[name];
  if (!value) throw new Error(`Thiếu biến môi trường ${name}`);
  return value;
};

test('chi chu so huu moi xem duoc don hang', async ({ request }) => {
  const baseURL = env('STAGING_BASE_URL');
  const orderA = encodeURIComponent(env('TEST_ORDER_A'));
  const url = `${baseURL}/api/orders/${orderA}`;
  const headersA = { Authorization: `Bearer ${env('TEST_TOKEN_A')}` };
  const headersB = { Authorization: `Bearer ${env('TEST_TOKEN_B')}` };
  const headersC = { Authorization: `Bearer ${env('TEST_TOKEN_C')}` };

  // Dương tính: tài nguyên có tồn tại và A có quyền xem.
  const own = await request.get(url, { headers: headersA });
  expect(own.status()).toBe(200);
  expect(String((await own.json()).id)).toBe(env('TEST_ORDER_A'));

  // Âm tính: cùng tenant khác chủ sở hữu; khác tenant.
  for (const headers of [headersB, headersC]) {
    const forbidden = await request.get(url, { headers });
    expect([403, 404]).toContain(forbidden.status());
  }

  // Chưa xác thực: không được đọc dữ liệu.
  const anonymous = await request.get(url);
  expect(anonymous.status()).toBe(401);
});
```

Đây là test minh họa theo hợp đồng API giả định: `401` cho yêu cầu thiếu xác thực và `403`/`404` cho yêu cầu vượt quyền. Nếu API dùng cookie session, cách tạo context xác thực khác Bearer token và cần thêm trường hợp CSRF phù hợp. Nếu `TEST_ORDER_A` không cố định hoặc tài khoản đã hết hạn, test phải làm mới fixture theo một quy trình được kiểm soát để tránh kết quả không ổn định.

### 9.1. Các trường hợp bổ sung không nên bỏ sót

| Test ID | Điều kiện / thao tác | Kết quả cần chứng minh |
| --- | --- | --- |
| `AUTHN-01` | Không gửi cookie/token tới endpoint yêu cầu đăng nhập | Không trả dữ liệu bảo vệ, phản hồi yêu cầu xác thực theo thiết kế |
| `AUTHN-02` | Dùng token không hợp lệ, hết hạn hoặc dành cho audience khác | Không được chấp nhận là danh tính hợp lệ |
| `AUTHZ-01` | A đọc đối tượng hợp lệ của A | Được phép, dữ liệu đúng đối tượng |
| `AUTHZ-02` | B đọc đối tượng của A, cùng tenant | Bị từ chối; không trả dữ liệu của A |
| `AUTHZ-03` | C đọc đối tượng thuộc tenant khác | Bị từ chối; không tiết lộ dữ liệu xuyên tenant |
| `AUTHZ-04` | Khách thường gọi chức năng nhân viên/quản trị | Bị từ chối; trạng thái không thay đổi |
| `AUTHZ-05` | Chèn thuộc tính `role`, `isAdmin`, `tenantId` trong payload sửa hồ sơ | Những thuộc tính nhạy cảm bị bỏ qua/từ chối theo hợp đồng; không bị ghi trái phép |
| `AUTHZ-06` | Gọi API với bản ghi ở trạng thái không cho phép hủy/sửa | Không thực hiện thao tác trái quy tắc nghiệp vụ |
| `AUTHZ-07` | Thu hồi quyền rồi dùng phiên/token theo chính sách thu hồi | Quyền bị thu hồi có hiệu lực đúng thời hạn cam kết |
| `ACCESS-01` | Truy cập cùng dữ liệu qua export, download, bulk hoặc API phiên bản khác | Áp dụng cùng nguyên tắc kiểm soát truy cập |

## 10. SAST và DAST phát hiện được những phần nào?

Bài toán kiểm soát truy cập thể hiện rõ hạn chế của phương pháp chỉ quét tự động. SAST có thể chỉ ra nhánh mã nguy hiểm; DAST quan sát phản hồi ứng dụng đang chạy; nhưng để xác nhận một bản ghi **thuộc ai và có thể được ai đọc**, thường cần **ma trận quyền và dữ liệu kiểm thử cụ thể**.

### 10.1. SAST: Semgrep, CodeQL — tìm điểm thực thi quyền trong mã nguồn

Semgrep hữu ích để phát hiện pattern thiếu lớp bảo vệ ở những trường hợp cấu trúc có quy ước rõ; CodeQL có thể hỗ trợ phân tích luồng dữ liệu từ đầu vào HTTP đến câu truy vấn, nơi gửi phản hồi hoặc nơi gọi thao tác nhạy cảm. Với ứng dụng có hàm tập trung như `authorize`, `requirePermission`, `scopeToTenant`, quy tắc tùy chỉnh có thể phát hiện một số trường hợp bỏ qua kiểm tra đã thống nhất.

Ví dụ điểm cần rà soát thủ công khi quét:

```js
// Một code path cần xem xét: truy vấn chỉ ràng buộc ID do client truyền.
const order = await orders.findById(req.params.orderId);
return res.json(order);

// Cần xác minh: hàm findById đã áp dụng policy và tenant scope chưa?
```

Không thể kết luận chính xác chỉ bằng tên `findById` hoặc chỉ vì route không có `requirePermission`: kiểm tra quyền có thể nằm trong `orders.findById`, middleware upstream hoặc database row-level security; ngược lại, chỉ thấy một middleware `isAuthenticated` **không đủ** để coi quyền trên tài nguyên đã an toàn.

Khi phân tích cảnh báo, truy lần lượt **nguồn ID/thuộc tính**, **điểm truy vấn hoặc thao tác**, **cơ chế xác thực danh tính**, **quy tắc phân quyền trên hành động**, **giới hạn đối tượng/tenant**, và **khả năng đường mã xuất hiện trong bản triển khai**. Semgrep và CodeQL giúp tìm vị trí cần điều tra, không thể tự hiểu đầy đủ mọi quy tắc nghiệp vụ của sản phẩm.

### 10.2. DAST: OWASP ZAP — kiểm chứng phản hồi của ứng dụng

ZAP có thể quan sát các luồng HTTP và giúp kiểm tra điểm vào khi ứng dụng đang chạy. Đối với kiểm soát truy cập, cần cấu hình đúng **phạm vi**, **cơ chế xác thực**, **phiên người dùng** và **các endpoint được duyệt**. Nếu chỉ quét bằng một tài khoản quản trị, ZAP khó có đủ bằng chứng về việc tài khoản khách B có đọc được đơn của A hay không.

Với những chức năng cần nhiều tài khoản hoặc trạng thái, nên kết hợp kiểm thử có kịch bản như Playwright, test API, hoặc khả năng kiểm tra truy cập theo phiên/vai trò được cấu hình phù hợp trong ZAP. Phân biệt:

- **Passive scan**: phân tích lưu lượng quan sát, có thể phát hiện một số dấu hiệu cấu hình; không tự chứng minh phân quyền cấp đối tượng.
- **Active scan**: gửi request kiểm tra chủ động theo phạm vi đã cho phép; có thể ảnh hưởng dữ liệu hoặc trạng thái, nên dùng staging và fixture kiểm soát.
- **Kiểm thử phân quyền nghiệp vụ**: tạo các tài khoản có quan hệ quyền đã biết, thực hiện cùng hành động trên cùng đối tượng, đối chiếu kết quả và trạng thái sau thao tác.

Một kết quả “không có alert” từ ZAP **không** chứng minh mọi hành động và vai trò an toàn. Có thể endpoint chưa được khám phá, scanner mất phiên, dữ liệu mẫu không phù hợp hoặc đe dọa chỉ biểu hiện sau nhiều bước nghiệp vụ.

### 10.3. Bảng phối hợp theo loại lỗi

| Dạng vấn đề | Semgrep / CodeQL (SAST) | ZAP (DAST) | Kiểm thử API theo ma trận quyền |
| --- | --- | --- | --- |
| Kiểm tra token hoặc session sai | Tìm cấu hình/hàm xác minh và luồng xử lý sai | Thử hành vi với request chưa xác thực hoặc token không hợp lệ | **Cần** kịch bản token, phiên và kỳ vọng cụ thể |
| Thiếu kiểm tra quyền ở route quản trị | Có thể tìm route không gọi chính sách theo quy ước ứng dụng | Có thể thử đường admin nếu endpoint và phiên phù hợp | **Rất phù hợp:** tài khoản thường gọi chức năng admin |
| IDOR/BOLA đọc đơn của người khác | Hỗ trợ xem luồng ID, truy vấn, kiểm soát | Quét mặc định khó biết quan hệ chủ sở hữu | **Bắt buộc có ngữ cảnh:** hai chủ thể và một đối tượng xác định |
| Lộ dữ liệu xuyên tenant | Kiểm tra nguồn tenant, truy vấn và scope | Có thể thấy hành vi nếu có nhiều phiên và dữ liệu | **Rất phù hợp:** thử song song người dùng khác tenant |
| Ghi trường `role` trái phép | Tìm code gán hàng loạt và allowlist | Có thể thử request sửa hồ sơ | Kiểm chứng thuộc tính thực tế trước/sau request |
| Sai quyền do trạng thái đơn | Chỉ thấy được khi quy tắc thể hiện trong code/query | Khó suy ra chuyển trạng thái được phép | **Rất phù hợp:** fixture theo trạng thái và hành động |

## 11. Xác minh cảnh báo, tránh false positive và false negative

Một finding “Missing Authorization” có thể là **cảnh báo đúng**, **cảnh báo sai** hoặc **chưa đủ dữ kiện**. Không gắn nhãn dựa trên một dòng mã mà chưa xem đường xử lý.

### 11.1. Quy trình xác minh finding

1. **Xác định phạm vi:** route, HTTP method, phiên bản, nhóm người dùng và môi trường đang chạy có đúng như cảnh báo không?
2. **Tìm điểm xác thực:** middleware/token/session thiết lập chủ thể ở đâu, có thực sự xác minh thay vì tin vào đầu vào client không?
3. **Tìm quyết định quyền:** điều kiện cho phép/từ chối xét quyền chức năng, chủ sở hữu, tenant, thuộc tính và trạng thái nào?
4. **Tìm điểm thực thi:** kiểm tra quyền diễn ra **trước** khi lấy hoặc sửa dữ liệu nhạy cảm không; có đường thay thế bỏ qua không?
5. **Tạo kịch bản đối chứng:** dùng đối tượng có thật và ít nhất hai danh tính; kiểm thử cho phép và từ chối trong môi trường được phép.
6. **Quan sát hậu quả:** đối chiếu response, dữ liệu trước/sau, audit và trạng thái nền. Chỉ có status `403` chưa chứng minh dữ liệu không bị thay đổi nếu thao tác đã xảy ra trước phản hồi.
7. **Ghi kết luận:** `confirmed`, `suspected / needs review`, `false positive`, `not tested` hoặc `risk accepted` theo bằng chứng và quy trình tổ chức.

### 11.2. Những kết luận sai thường gặp

| Quan sát | Điều không thể suy ra chỉ từ quan sát đó | Cách kiểm chứng |
| --- | --- | --- |
| Route có `requireAuthenticated` | Mọi người đăng nhập đều có quyền với đối tượng | Kiểm tra chủ sở hữu, vai trò, tenant, điều kiện trạng thái |
| UI không hiện nút “Xóa” | API xóa không thể bị gọi trực tiếp | Gửi request bằng tài khoản không đủ quyền trên staging |
| ID là UUID khó đoán | Không thể truy cập trái phép khi biết ID | Dùng ID hợp lệ thuộc tài khoản khác trong test quyền |
| Scanner không báo BOLA | Không tồn tại lỗi phân quyền | Kiểm tra bao phủ endpoint, phiên, ma trận hai tài khoản |
| HTTP `404` với ID ngẫu nhiên | Endpoint có kiểm tra quyền theo đối tượng | Tạo ID hợp lệ cho A, thử bằng A và B |
| Token JWT có role `admin` | Mọi tài nguyên của tất cả tenant đều cho phép | Kiểm tra scope, quyền thực tế, tenant và đối tượng |
| SAST thấy thiếu `authorize()` ở một route | Chắc chắn có lỗ hổng | Kiểm tra policy có thực thi ở tầng khác, khả năng tiếp cận và tác động |

**False positive** là trường hợp cảnh báo nêu ra vấn đề nhưng có bằng chứng cho thấy vấn đề không hiện hữu trong bối cảnh được quét, chẳng hạn route đã được bảo vệ bởi một tầng policy tin cậy mà quy tắc SAST không nhận ra. **False negative** là vấn đề có thật nhưng không được phát hiện do giới hạn quy tắc, thiếu ngữ cảnh hoặc thiếu bao phủ kiểm thử. Một lỗi **khó khai thác** vẫn có thể là lỗ hổng, không được tự xếp là false positive vì “người dùng thường không biết ID”.

## 12. Đưa các phép kiểm tra vào CI/CD

Các bài kiểm tra hiệu quả nên xuất phát từ **chính sách quyền đã thống nhất**, sau đó duy trì trong pipeline và chạy lại khi code, vai trò hoặc sơ đồ dữ liệu thay đổi.

```text
Thiết kế tính năng / cập nhật mô hình đe dọa
    └─ Ma trận: chủ thể × hành động × tài nguyên × điều kiện
Pull request
    ├─ Semgrep: mẫu route, truy cập dữ liệu và kiểm soát chính sách
    ├─ CodeQL: luồng dữ liệu và các thao tác nhạy cảm
    └─ Unit/integration test cho policy allow/deny
Build → triển khai staging
    ├─ Kiểm thử API đa danh tính: ANON, A, B, C, hỗ trợ, quản trị
    ├─ ZAP theo phạm vi và phiên đã cấu hình
    └─ Kiểm thử trạng thái: không xảy ra cập nhật trái phép
Trước phát hành
    └─ Đối chiếu finding với ma trận quyền; sửa, xác minh hoặc phân loại
Sau khi sửa
    └─ Chạy hồi quy, quét xác nhận, rà lại các đường API tương tự
```

Nguyên tắc triển khai:

- **Tạo fixture đáng tin:** dữ liệu giả có chủ sở hữu và tenant rõ ràng; các test có quyền và không quyền đều dùng cùng ID tài nguyên hợp lệ.
- **Kiểm soát secret:** lưu token thử nghiệm trong secret store của CI, không commit và không in ra log; dùng tài khoản ít quyền và thời gian sống phù hợp.
- **Kiểm tra thực thi, không chỉ response:** với thao tác sửa/xóa, truy vấn lại trạng thái để chắc chắn hệ thống không thay đổi dữ liệu khi bị từ chối.
- **Giữ đường truy vết:** từ yêu cầu bảo mật và threat ID đến test ID, finding, người sửa và lần chạy xác nhận.
- **Thiết lập cổng chất lượng:** ưu tiên chặn khi test kiểm soát truy cập trọng yếu thất bại hoặc có lỗ hổng nghiêm trọng đã xác minh; xử lý cảnh báo chưa rõ trong luồng phân loại có người chịu trách nhiệm.
- **Không bỏ sót đường thay thế:** khi thêm export, bulk update, API mới hoặc tác vụ nền, cập nhật ma trận quyền và test tương ứng.

### 12.1. Mẫu đặc tả một test case

```text
Test ID: AUTHZ-02
Threat: người dùng B đọc đơn của A (BOLA)
API / version: GET /api/orders/{id} / staging build xác định
Preconditions: A và B đã xác thực, O-A tồn tại và thuộc A
Positive control: A gọi GET O-A -> 200 và đúng dữ liệu O-A
Negative attempt: B gọi GET O-A -> 403 hoặc 404 theo hợp đồng
Side effect check: không có thay đổi dữ liệu/audit bất thường
Evidence: response đã che token, dữ liệu test, thời điểm, commit
Result: PASS / FAIL / NEEDS REVIEW / NOT TESTED
Owner / retest: người phụ trách, test hồi quy sau sửa
```

Đừng ghi `PASS` khi môi trường test chưa có tài khoản B hoặc không có đơn hàng A tồn tại. Khi thiếu dữ liệu chứng minh, kết luận phù hợp là `NOT TESTED` hoặc `NEEDS REVIEW`.

## 13. Tình huống thực hành: sửa hồ sơ và duyệt hoàn tiền

Một hệ thống có endpoint:

```text
GET   /api/profile/{userId}
PATCH /api/profile/{userId}
POST  /api/orders/{orderId}/refund
```

Chủ thể gồm khách hàng, nhân viên chăm sóc khách hàng và quản trị tài chính. Quy tắc nghiệp vụ giả định: khách chỉ xem/sửa **hồ sơ của chính mình** và chỉ sửa `displayName`, `phone`; nhân viên chăm sóc khách hàng chỉ xem hồ sơ được phân công; chỉ quản trị tài chính được duyệt hoàn tiền theo giới hạn và phạm vi giao dịch hợp lệ.

**Bài tập:** với mỗi tình huống sau, hãy phân loại khâu sai và viết kết quả kiểm thử mong đợi.

1. Khách B đăng nhập thành công, thay `userId` bằng ID khách A và đọc được hồ sơ của A.
2. Khách A gọi `PATCH` hồ sơ chính mình với body `{ "displayName": "A", "role": "finance_admin" }`, server lưu cả trường `role`.
3. Ứng dụng cho bất kỳ người dùng đã đăng nhập nào gọi endpoint `refund`, nhưng frontend chỉ hiện nút cho nhân viên tài chính.
4. API từ chối token đã hết hạn, dù người dùng vẫn có tên trong cơ sở dữ liệu.
5. Nhân viên được cấp quyền duyệt hoàn tiền cho tenant T1, nhưng gửi `orderId` của tenant T2 và thao tác vẫn thành công.

### Lời giải tham khảo

| Tình huống | Nhận định | Kỳ vọng kiểm thử |
| --- | --- | --- |
| **1** | Xác thực **đúng**; phân quyền cấp đối tượng **sai** (IDOR/BOLA) | B bị từ chối đọc A; A vẫn đọc được hồ sơ A |
| **2** | Kiểm soát thuộc tính đối tượng **sai**, có thể gây leo thang đặc quyền | Chỉ thuộc tính được phép thay đổi; `role` không bị sửa trái phép |
| **3** | Kiểm soát truy cập chức năng ở server **thiếu**; ẩn nút UI không đủ | Tài khoản thường bị từ chối và không có sự kiện hoàn tiền |
| **4** | Hành vi **xác thực token đúng** khi token đã hết hạn | Request token hết hạn không được coi là phiên hợp lệ; client thực hiện luồng cấp lại/đăng nhập theo thiết kế |
| **5** | Phân quyền theo **phạm vi tenant** sai dù vai trò tài chính hợp lệ | Không thể thực hiện hành động với đơn tenant T2; không ghi thay đổi trái phép |

Điểm cần nhớ là **lỗi AuthN và lỗi AuthZ có thể tồn tại độc lập**. Trong tình huống 1, 2, 3, 5, người gọi đều có thể đã được xác thực chính xác; lỗ hổng phát sinh ở quyết định hoặc việc thực thi quyền. Trong tình huống 4, hệ thống không được công nhận bằng chứng xác thực đã hết hạn là hợp lệ.

## 14. Checklist dành cho người phát triển và người kiểm thử

- [ ] Đã xác định **chủ thể** (bao gồm tài khoản dịch vụ), **hành động**, **tài nguyên** và **ngữ cảnh** cho endpoint hay chưa?
- [ ] Thông tin xác thực được xác minh ở server; token/session có được kiểm tra hiệu lực và phạm vi sử dụng không?
- [ ] Chính sách quyền được mô tả rõ qua vai trò, quyền hành động, chủ sở hữu, quan hệ và tenant hay chưa?
- [ ] Quyết định quyền có được thực thi ở server trên **mọi đường truy cập**, gồm export, bulk, download và background job không?
- [ ] Khi một bản ghi bị truy cập bằng ID do client truyền, server có kiểm tra đúng chủ sở hữu, tenant và điều kiện nghiệp vụ không?
- [ ] Các thuộc tính nhạy cảm như `role`, `isAdmin`, `tenantId`, `status`, `amount` có được bảo vệ khỏi gán hàng loạt không?
- [ ] Tình huống không đủ quyền có bị từ chối **trước khi tạo hiệu ứng phụ** không?
- [ ] Đã có test **dương tính và âm tính** với ít nhất hai người dùng, cả cùng tenant và khác tenant khi phù hợp chưa?
- [ ] Cảnh báo SAST/DAST được kiểm chứng bằng đường thực thi, bối cảnh và dữ liệu thực nghiệm có quyền chưa?
- [ ] Khi thay đổi vai trò, token, chính sách hay API, đã cập nhật ma trận quyền, test hồi quy và quy trình CI/CD chưa?

**Ghi nhớ:** **xác thực** chứng minh người gọi là ai; **phân quyền** quyết định người đó được làm gì với tài nguyên nào; **kiểm soát truy cập** bảo đảm chính sách được thực thi nhất quán. Đối với DevSecOps, Semgrep và CodeQL giúp tìm những điểm đáng nghi trong mã nguồn, ZAP giúp quan sát ứng dụng đang chạy, còn **kiểm thử quyền theo nhiều danh tính và đối tượng thực sự** mới xác minh được các ranh giới truy cập mà nghiệp vụ yêu cầu.
