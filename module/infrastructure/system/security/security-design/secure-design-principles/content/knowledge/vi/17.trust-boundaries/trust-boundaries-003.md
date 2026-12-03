# Boundary giữa client và server

## 1. Một nút bị ẩn không phải là ranh giới bảo mật

Trong nền tảng học tập, học viên đăng nhập và xem điểm của mình. Giao diện chỉ hiển thị nút **Xuất bảng điểm lớp** cho giảng viên. Một học viên mở công cụ phát triển của trình duyệt, thấy yêu cầu HTTP dùng để tải báo cáo và tự gửi:

```http
POST /api/courses/course-42/exports HTTP/1.1
Content-Type: application/json

{"format":"csv","tenantId":"school-b","role":"teacher"}
```

Nếu server tin vào việc nút xuất chỉ được hiển thị cho giảng viên, hoặc tin hai trường `role` và `tenantId` do client gửi, học viên có thể yêu cầu hành động ngoài quyền. Lỗi không nằm ở việc người dùng “biết” API; **lỗi là server đã trao thẩm quyền bảo mật cho dữ liệu nằm ngoài miền tin cậy**.

**Boundary giữa client và server** là ranh giới tin cậy nơi dữ liệu, lệnh và thông tin xác thực chuyển từ ứng dụng/thiết bị dưới quyền điều khiển của người dùng sang hệ thống do server quản lý. Qua ranh giới đó, server phải xác định **ai đang gọi, muốn làm gì, trên tài nguyên nào, đầu vào có hợp lệ không, và hành động có được phép ở thời điểm này không**.

Điều này áp dụng cho trình duyệt, ứng dụng mobile, desktop, API client, script tự viết, thiết bị bị can thiệp và cả frontend do chính tổ chức phát hành. Giao diện hỗ trợ trải nghiệm người dùng, nhưng **server mới là nơi thực thi bất biến bảo mật của hệ thống**.

Bài học thuộc chương **Trust boundaries**, module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Chủ đề liên hệ trực tiếp với **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, giảm bề mặt tấn công và đánh giá thiết kế kiến trúc trước triển khai**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **client phải được xem là nguồn chưa tin cậy** đối với mọi quyết định bảo mật phía server.
2. Phân biệt **xác thực, phân quyền, kiểm tra đầu vào, chống CSRF, CORS và bảo vệ kênh TLS**.
3. Thiết kế request đi qua một chuỗi kiểm soát có thứ tự và không có đường bypass.
4. Xác minh quyền dựa trên **danh tính đã kiểm chứng – hành động – tài nguyên – tenant – ngữ cảnh**, không dựa vào trường tự khai.
5. Nhận diện rủi ro tại cookie, token, upload, URL, proxy, API nội bộ và phản hồi chứa dữ liệu nhạy cảm.
6. Lập ma trận kiểm thử cả đường cho phép, từ chối, lỗi phụ thuộc và tác dụng phụ khi vượt boundary.

## 2. Client được quyền điều khiển những gì?

Một giả định thực tế trong threat modeling là: **người dùng có thể thay đổi bất kỳ dữ liệu nào xuất phát từ thiết bị hoặc môi trường mà họ kiểm soát**.

Ví dụ:

- Sửa request body, query string, path parameter, header, phương thức HTTP và thứ tự gọi API.
- Bỏ qua hoàn toàn frontend, gửi HTTP trực tiếp bằng một chương trình riêng.
- Thay mã JavaScript đang chạy, sửa local storage, bộ nhớ ứng dụng hoặc dữ liệu cache.
- Tự bật một nút mà UI đã ẩn hoặc thay giá trị của trường `disabled`.
- Gửi lại request cũ, gửi trùng nhiều lần, gửi thiếu bước hoặc gọi endpoint theo thứ tự bất thường.
- Dùng một token/session còn hiệu lực để yêu cầu **hành động mà danh tính đó không được phép**.
- Gửi tệp, JSON, URL hoặc dữ liệu có định dạng khác những gì UI bình thường cho phép.

**Không nên mặc định** client có thể giả mạo mật mã hoặc biết secret server, nhưng cũng không nên giả định client trung thực chỉ vì phần mềm do tổ chức phát hành. Một thiết kế tốt vẫn kiểm soát được các hành động trái phép ngay cả khi client hoàn toàn có thể bị sửa.

### Nguồn dữ liệu và mức tin cậy

| Thông tin | Client có thể tự khai? | Cách dùng an toàn ở server |
| --- | --- | --- |
| `courseId`, `reportId`, `submissionId` | Có | Chỉ là **định danh được yêu cầu**; phải tìm tài nguyên và xác minh quyền |
| `tenantId`, `organizationId` | Có thể gửi | Không dùng làm bằng chứng thuộc tenant; xác định từ danh tính, quan hệ và dữ liệu đáng tin |
| `role`, `isAdmin`, `skipAuth` | Có thể giả mạo | Không chấp nhận làm quyết định quyền |
| `price`, `score`, `ownerId`, `status` | Có thể sửa | Chỉ nhận trường được phép; tính hoặc kiểm tra nghiệp vụ phía server |
| Cookie phiên hoặc bearer token | Client có thể mang hoặc đánh cắp | Phải kiểm tra tính hợp lệ, thời hạn, phạm vi và trạng thái theo chính sách |
| User-Agent, IP qua header tự khai | Có thể thay đổi/gián tiếp | Dùng cho quan sát/rate limit với nguồn chuẩn hóa; không coi là chứng minh danh tính |
| Tên file, loại MIME, kích thước tự khai | Có thể sửa | Kiểm tra độc lập tại server theo giới hạn và cách xử lý tệp an toàn |
| `Origin`, `Referer` | Có thể xuất hiện hoặc thiếu tùy client | Hữu ích cho kiểm tra request từ browser; không thay thế xác thực người gọi |
| Dữ liệu tra từ nguồn server có thẩm quyền | Không do client tự quyết định | Có thể dùng trong phân quyền sau khi xác minh nguồn và độ mới phù hợp |

**Dữ liệu đáng tin không đồng nghĩa dữ liệu luôn đúng.** Một bảng phân công ở server vẫn cần quản lý quyền thay đổi, tính nhất quán và trạng thái thu hồi. Nhưng nó có nguồn gốc thẩm quyền khác hẳn `role` do người gọi tự khai.

## 3. Vẽ trust boundary trước khi viết controller

### Sơ đồ luồng điển hình

```mermaid
flowchart LR
    C["Browser / Mobile / API client<br/>Miền không tin cậy"] -->|"HTTPS: bytes, cookie, token"| E["Edge / Reverse proxy"]
    E --> A["API: xác thực và kiểm tra đầu vào"]
    A --> P["PEP / PDP: quyền theo tài nguyên"]
    P --> D[("Nguồn danh tính, phân công, policy")]
    A --> U["Use case nghiệp vụ"]
    U --> R[("Dữ liệu theo tenant")]
    U --> Q[("Queue job")]
    Q --> W["Worker: kiểm tra phạm vi riêng"]
    W --> R
    W --> O[("Kho báo cáo private")]
    C --> T["API tải: kiểm tra quyền"]
    T --> O
```

Sơ đồ trên có nhiều ranh giới: **client → edge**, **edge → API**, **API → dữ liệu**, **API → queue → worker**, và **API tải → object storage**. Trong bài này, ranh giới chính là client–server, nhưng kiểm soát ở ranh giới đầu **không được thay thế** những kiểm soát khác.

### Một yêu cầu nhạy cảm nên đi qua đâu?

```text
Request từ client
   ↓
Giới hạn kích thước/tốc độ, bảo vệ kênh và định tuyến
   ↓
Giải mã request bằng parser có giới hạn; kiểm tra schema và định dạng
   ↓
Xác thực danh tính từ credential hợp lệ
   ↓
Nếu dùng cookie tự động gửi: kiểm soát CSRF cho thao tác thay đổi trạng thái
   ↓
Nạp tài nguyên từ nguồn tin cậy, ràng buộc tenant/bối cảnh
   ↓
Phân quyền trên actor + action + resource + context
   ↓
Kiểm tra bất biến nghiệp vụ và trạng thái hiện tại
   ↓
Thực thi với quyền hạ tầng tối thiểu
   ↓
Lọc response, ghi sự kiện phù hợp, không lộ dữ liệu ngoài scope
```

Trình tự là mô hình để review; chi tiết thứ tự middleware có thể thay đổi theo framework và đặc thù endpoint. Quan trọng là **không có đường nào chạm tới thao tác nhạy cảm trước khi các điều kiện bắt buộc được xác minh**.

## 4. Authentication khác authorization như thế nào?

**Authentication (xác thực)** trả lời “đây là danh tính nào?”. **Authorization (phân quyền)** trả lời “danh tính đó có được làm hành động này trên tài nguyên này trong bối cảnh này không?”.

Ví dụ, giảng viên An đã đăng nhập hợp lệ, nhưng chỉ được xem lớp X và không được sửa điểm lớp Y. Phiên đăng nhập hợp lệ **không tạo quyền** đối với mọi `courseId` mà An gửi.

| Câu hỏi | Bằng chứng cần | Kiểm soát |
| --- | --- | --- |
| Ai đang gọi? | Credential đã được xác minh và còn hiệu lực | Session/token validation |
| Đang thuộc tenant nào? | Quan hệ danh tính–tenant hoặc nguồn đáng tin | Tenant binding |
| Muốn làm gì? | Action xác định ở server từ route/use case | Policy/action mapping |
| Đang thao tác tài nguyên nào? | Record được tra cứu theo ID và scope | Object lookup |
| Có quyền không? | Vai trò, quan hệ sở hữu, phân công, trạng thái và policy | Object-level authorization |
| Khi nào? | Hiệu lực quyền, phiên, trạng thái và quy tắc thu hồi | Freshness/expiry checks |

### IDOR/BOLA: có ID không phải có quyền

Các lỗ hổng **Insecure Direct Object Reference (IDOR)** hoặc **Broken Object Level Authorization (BOLA)** xuất hiện khi API dùng `recordId` do người gọi cung cấp để đọc/sửa bản ghi nhưng thiếu kiểm tra quyền trên **chính bản ghi ấy**.

Ví dụ:

```http
GET /api/students/student-100/grades
GET /api/students/student-101/grades
```

Không được cho phép truy cập bản ghi thứ hai chỉ vì người gọi thay một số trong URL. Cần kiểm tra xem caller là chính học viên, giảng viên được phân công, hay người có quyền nghiệp vụ tương ứng.

Đường dẫn khó đoán, UUID ngẫu nhiên hoặc việc ẩn nút ở frontend không thay cho phân quyền theo đối tượng.

## 5. Xác định tenant từ nguồn có thẩm quyền

Nền tảng đa tenant là môi trường có rủi ro cao nếu client tự chọn ngữ cảnh bằng JSON:

```json
{
  "tenantId": "school-b",
  "courseId": "course-42",
  "action": "grades.export"
}
```

Server không được tự kết luận “đang ở school-b” chỉ vì request ghi vậy. Có nhiều cách thiết kế hợp lệ:

1. Phiên hoặc danh tính đã xác thực gắn với tenant được chọn theo quy tắc server.
2. Nếu người dùng thuộc nhiều tenant, server xác minh **tư cách thành viên và quyền trong tenant được yêu cầu** trước khi thiết lập ngữ cảnh.
3. Truy vấn tài nguyên phải bảo đảm resource thuộc tenant đã được xác minh.
4. Bất kỳ thao tác đọc/ghi nào cũng bị giới hạn theo quan hệ actor–action–resource.

### Ma trận ví dụ

| Người gọi | Resource | Hành động | Kỳ vọng |
| --- | --- | --- | --- |
| Học viên A | Bài nộp của chính mình ở tenant A | Xem | ALLOW có điều kiện |
| Học viên A | Bài nộp học viên khác ở tenant A | Xem | DENY nếu không có quyền |
| Giảng viên A | Lớp được phân công ở tenant A | Xuất điểm | ALLOW |
| Giảng viên A | Lớp khác cùng tenant A | Xuất điểm | DENY |
| Giảng viên A | Lớp ở tenant B | Xuất điểm | DENY |
| Quản trị được ủy quyền | Tài nguyên trong scope quản trị hợp lệ | Quản trị | ALLOW có điều kiện, kiểm toán |

**Tính đúng của truy vấn cần được kiểm chứng bằng fixture có dữ liệu thật của nhiều tenant.** Một request dùng ID không tồn tại và trả `404` không chứng minh hệ thống đã chặn truy cập chéo tenant.

## 6. Kiểm tra dữ liệu đầu vào tại đúng ranh giới

Client-side validation giúp nhập liệu thuận tiện, nhưng bất kỳ rule nào chỉ nằm trong JavaScript đều có thể bị bỏ qua. Server phải kiểm tra **cấu trúc, kiểu, phạm vi, độ dài và ràng buộc nghiệp vụ**.

### Hai mức kiểm tra khác nhau

**Kiểm tra cú pháp/cấu trúc:**

- JSON hợp lệ, field bắt buộc và field không được phép.
- Kiểu `string/number/boolean`, giới hạn chiều dài, giá trị enum.
- Kích thước body, số phần tử mảng, độ sâu nesting và encoding.
- Định dạng ngày, ID, tên tệp, giá trị số và giới hạn upload.

**Kiểm tra ngữ nghĩa/nghiệp vụ:**

- `courseId` có tồn tại, thuộc đúng tenant và lớp được phân công không?
- Bài tập có đang mở nhận bài hay đã khóa?
- Điểm số có thuộc phạm vi và trạng thái được phép sửa không?
- `fileId` có thuộc bài nộp của người gọi không?
- Có được xuất dữ liệu trong thời điểm/quy định hiện tại không?

Hai mức là bổ sung cho nhau. Một `courseId` đúng định dạng UUID **không chứng minh quyền**; ngược lại, phân quyền đúng cũng không làm parser JSON hoặc tệp upload tự an toàn.

### Mass assignment/overposting

Nếu server gán trực tiếp toàn bộ request body vào entity, người gọi có thể gửi field mà UI không hiển thị:

```json
{
  "displayName": "Giảng viên mới",
  "isAdmin": true,
  "tenantId": "other-school",
  "accountStatus": "APPROVED"
}
```

Thay vì tự động lưu mọi field, hãy **allowlist các thuộc tính được phép sửa theo action**. Các trường như `ownerId`, `role`, `scoreApproved`, `tenantId` cần được xác định bởi nghiệp vụ và nguồn có thẩm quyền.

### Injection và xử lý dữ liệu

Không ghép SQL từ input để tạo truy vấn; dùng tham số/binding và giới hạn quyền DB. Với dữ liệu hiển thị lại trên web, cần encode/escape phù hợp bối cảnh để giảm XSS. Với đường dẫn, URL và tên file, cần kiểm tra cấu trúc, canonicalization và quyền tài nguyên trước khi sử dụng.

**Không có một hàm `sanitize()` chung xử lý mọi loại tấn công.** Kiểu kiểm tra phải phù hợp từng ngữ cảnh: SQL, HTML, shell, path, URL, JSON hoặc tài liệu upload.

## 7. Vì sao TLS là cần nhưng chưa đủ?

**HTTPS/TLS** giúp bảo vệ kết nối giữa client và endpoint được xác thực, bao gồm tính bí mật và toàn vẹn trên kênh, khi được triển khai và kiểm tra chứng chỉ đúng. Nhưng TLS **không** chứng minh:

- Người dùng có quyền xuất bảng điểm lớp đang yêu cầu.
- JSON không chứa trường `isAdmin` giả.
- Tệp upload an toàn để parser mở.
- Mọi bước từ reverse proxy đến backend đều được bảo vệ phù hợp.
- Server không trả dữ liệu tenant khác do lỗi nghiệp vụ.

```text
HTTPS hợp lệ + request trái quyền
             ≠
Quyền nghiệp vụ hợp lệ
```

### Ranh giới có reverse proxy

Một hệ thống thường kết thúc TLS tại load balancer/reverse proxy rồi chuyển request vào API. Khi đó cần xác định:

1. Từ client đến proxy có bảo vệ kênh và chứng chỉ phù hợp không?
2. Từ proxy đến API có ranh giới mạng/danh tính khác cần bảo vệ không?
3. Backend có được phép nhận trực tiếp request bỏ qua proxy không?
4. Header như `X-Forwarded-For`, `X-Forwarded-Proto`, `Forwarded` hoặc `X-User-Id` có thể do client tự gửi không?
5. Proxy có xóa/ghi đè header nhạy cảm và backend chỉ tin **proxy đáng tin** trong cấu hình xác định không?

### Đừng tin header danh tính tự khai

```http
X-User-Id: administrator
X-Internal: true
X-Forwarded-For: 127.0.0.1
```

Những header này không tự tạo danh tính hoặc quyền. Nếu hệ thống dùng gateway để xác thực và truyền danh tính xuống backend, cần bảo vệ **nguồn gốc, tính toàn vẹn và đường đi** của thông tin đó, đồng thời ngăn client bypass gateway.

## 8. Cookie phiên, bearer token và thông tin xác thực

### Cookie phiên

Trình duyệt có thể tự gửi cookie phù hợp với domain, path và chính sách cookie. Với phiên web, thường cần cân nhắc:

- `Secure`: chỉ gửi cookie qua kết nối HTTPS phù hợp.
- `HttpOnly`: giảm khả năng JavaScript đọc giá trị cookie; không ngăn mọi tác động của XSS.
- `SameSite`: hạn chế một số trường hợp gửi cookie xuyên site; lựa chọn `Lax`, `Strict` hoặc `None` tùy luồng nghiệp vụ.
- Thời hạn, thu hồi, thay session sau chuyển trạng thái nhạy cảm và quy trình đăng xuất.
- Scope domain/path tối thiểu; không chia cookie vô tình cho ứng dụng khác.

Cookie mang session ID **không tự là quyền**: server vẫn cần kiểm tra session hợp lệ và phân quyền theo resource. Nếu session bị thu hồi, một cache `ALLOW` cũ không được duy trì quyền trái chính sách.

### Bearer token

Một bearer token được chấp nhận theo giao thức có thể trao quyền cho người giữ nó trong phạm vi đã cấp. Server cần kiểm tra chữ ký hoặc introspection đúng cách, thời hạn, issuer, audience, thuật toán được phép, scope và trạng thái thu hồi theo thiết kế.

**Không chấp nhận token chỉ vì payload có JSON đẹp** hoặc vì client tự khai `role=admin`. Không để client chọn thuật toán kiểm tra tùy ý; thư viện xác minh phải dùng cấu hình tin cậy.

### Lưu token ở đâu?

Không có một cách lưu áp dụng cho mọi ứng dụng. Token có thể bị lộ qua XSS nếu JavaScript có quyền đọc, hoặc cookie có thể bị gửi tự động trong một số request dẫn tới rủi ro CSRF. Lựa chọn cần dựa trên mô hình đe dọa, vòng đời token, phạm vi quyền, bảo vệ XSS/CSRF và khả năng thu hồi.

**Không đưa secret server vào mã frontend/mobile.** Một giá trị nhúng trong ứng dụng phân phối cho người dùng không phải bí mật mà server có thể dựa vào để xác thực mọi client.

## 9. CSRF và CORS: hai việc khác nhau

Hai cơ chế thường bị nhầm vì đều liên quan trình duyệt và origin.

### Cross-Site Request Forgery (CSRF)

Nếu xác thực dựa vào cookie mà trình duyệt tự đính kèm, một trang khác có thể tìm cách khiến trình duyệt của nạn nhân gửi request tới ứng dụng. Server cần kiểm soát những **thao tác thay đổi trạng thái** bằng cơ chế phù hợp, ví dụ:

- CSRF token được gắn với phiên/ngữ cảnh và được xác minh.
- Kiểm tra `Origin` hoặc nguồn request theo chính sách đáng tin.
- Thiết kế `SameSite` phù hợp và không dùng GET cho thao tác thay đổi trạng thái.
- Ràng buộc kiểm soát với các route thực sự nhận cookie tự động.

`SameSite` giúp giảm nhiều trường hợp nhưng không mặc nhiên thay thế toàn bộ đánh giá CSRF, đặc biệt khi có luồng cross-site hợp lệ hoặc các điều kiện cùng site phức tạp.

### Cross-Origin Resource Sharing (CORS)

CORS là cơ chế của **trình duyệt** kiểm soát việc trang web từ origin khác có thể đọc response hoặc dùng một số loại request qua browser API theo chính sách server. **CORS không phải authentication hoặc object-level authorization.**

Một API có cấu hình CORS chặt vẫn có thể bị truy cập bằng client không phải browser, hoặc bị người dùng đã đăng nhập lạm dụng quyền. Ngược lại, mở CORS sai với credential có thể tạo rủi ro đọc dữ liệu xuyên origin trong trình duyệt.

| Tình huống | CSRF liên quan? | CORS có giải quyết quyền không? |
| --- | --- | --- |
| Website khác khiến browser gửi thao tác đổi email với cookie | Có thể | Không thay thế chống CSRF |
| Học viên đổi `courseId` để xem điểm bạn khác | Không phải lỗi CSRF cốt lõi | Không; cần authorization |
| Client script tự gửi request trực tiếp tới API | Tùy cách xác thực | CORS của browser không ngăn client tùy ý |
| Ứng dụng web cần đọc API từ origin được phê duyệt | Có thể cần xem chính sách cookie | CORS hỗ trợ đọc response, vẫn cần authn/authz |

**XSS cũng là vấn đề riêng:** mã script độc hại chạy trong origin đáng tin có thể gọi API như người dùng. Cần output encoding, CSP theo thiết kế, xử lý dữ liệu an toàn và giảm đặc quyền; token `HttpOnly` không đủ để loại toàn bộ rủi ro XSS.

## 10. Kiểm tra quyền trên từng đối tượng: complete mediation

**Complete mediation** khuyến khích mọi truy cập tới tài sản được bảo vệ phải qua quyết định quyền tương ứng. Điều này quan trọng ở boundary client–server vì một ứng dụng có thể có nhiều cách truy cập cùng dữ liệu:

- `GET /grades/:id` đọc một bản ghi.
- `GET /courses/:id/grades` đọc cả lớp.
- `POST /courses/:id/exports` tạo job xuất CSV.
- `GET /reports/:id/download` tải tệp.
- `GET /search?q=...` tìm kiếm.
- WebSocket, GraphQL, batch hoặc API legacy.

Nếu chỉ đường thứ nhất có phân quyền, những đường còn lại có thể trở thành bypass.

### Một quyết định rõ ràng

```text
Input:
  subject: principal đã xác thực
  action: grades.view | grades.export | grades.edit | report.download
  resource: bản ghi/lớp/report được nạp từ nguồn tin cậy
  context: tenant, phân công, trạng thái, thời hạn và chính sách
Output:
  ALLOW | DENY | UNAVAILABLE
Enforcement:
  Chỉ ALLOW mới thực hiện thao tác cần quyền
```

Một chính sách thống nhất về ngữ nghĩa có thể được thực thi ở **nhiều PEP** (API, worker, đường tải). Không được nhầm “một cách định nghĩa chính sách” với “chỉ cần kiểm tra đúng một lần khi đăng nhập”.

## 11. Ví dụ TypeScript: kiểm tra server-side đúng hành động

### 11.1. Phản ví dụ tin dữ liệu do client kiểm soát

```ts
// PHẢN VÍ DỤ: không dùng trong production.
async function unsafeExport(req: Request, res: Response) {
  if (req.body.role === "teacher" || req.body.skipAuth === true) {
    const rows = await db.grades.findAll({
      tenantId: req.body.tenantId,
      courseId: req.params.courseId
    });
    return res.json({ rows });
  }
  return res.sendStatus(403);
}
```

Đoạn này sai vì:

1. Quyền dựa trên `role` và `skipAuth` do client gửi.
2. `tenantId` trong body được tin để chọn dữ liệu.
3. Trả dữ liệu bảng điểm trực tiếp cho caller, không giới hạn trường hoặc quyền.
4. Không có chứng cứ rằng người gọi được phân công đúng lớp.

### 11.2. Hướng triển khai có hợp đồng tin cậy rõ

```ts
// Pseudocode theo phong cách Express + schema validation.
// req.principal chỉ được middleware xác thực đáng tin gắn vào.
type Principal = Readonly<{ id: string; tenantId: string }>;
type Decision = "ALLOW" | "DENY" | "UNAVAILABLE";

const ExportBody = z.object({
  format: z.enum(["csv"])
}).strict(); // Không cho body tự thêm role, tenantId, skipAuth.

async function requestGradeExport(req: Request, res: Response) {
  const actor: Principal | undefined = req.principal;
  if (!actor) return res.sendStatus(401);

  const parsed = ExportBody.safeParse(req.body);
  if (!parsed.success) return res.sendStatus(400);

  let course: { id: string; tenantId: string } | null;
  try {
    course = await courses.findWithinTenant(
      actor.tenantId,
      req.params.courseId
    );
  } catch {
    return res.sendStatus(503); // Không bỏ bộ lọc tenant khi lỗi.
  }
  if (!course) return res.sendStatus(404);

  let decision: Decision;
  try {
    decision = await policy.evaluate({
      subjectId: actor.id,
      action: "grades.export",
      resourceId: course.id,
      tenantId: course.tenantId
    });
  } catch {
    return res.sendStatus(503);
  }

  if (decision === "DENY") return res.sendStatus(403);
  if (decision !== "ALLOW") return res.sendStatus(503);

  // ID, tenant và requester đều do server đã xác minh cung cấp.
  const job = await exportJobs.create({
    requestedBy: actor.id,
    tenantId: course.tenantId,
    courseId: course.id,
    format: parsed.data.format
  });
  return res.status(202).json({ jobId: job.id });
}
```

**Tiền điều kiện quan trọng:** `req.principal` phải được tạo **sau** khi server xác minh session/token qua middleware đáng tin, không được gán từ header `X-User-Id` của client. Với ứng dụng dùng cookie, route thay đổi trạng thái còn phải được bảo vệ CSRF theo hợp đồng. Cần kiểm tra `courseId` đúng định dạng và giới hạn request từ tầng trước.

### Điều ví dụ chưa giải quyết

Mã chỉ minh họa ranh giới của **API tạo job**. Triển khai thật vẫn cần:

- Bảo đảm transaction/idempotency khi tạo job và phát message để tránh trạng thái nửa vời.
- Kiểm tra trạng thái lớp và giới hạn tần suất xuất.
- Xử lý lỗi `exportJobs.create` mà không trả dữ liệu nhạy cảm qua exception.
- Worker xác minh job, tenant và quyền theo chính sách tại thời điểm thực thi.
- API tải xác minh quyền trên report, không dựa riêng vào `jobId`.
- Quyền IAM/DB/storage của workload hạn chế tác động nếu một layer ứng dụng bị lỗi.

**TypeScript type, schema và tên hàm không thay thế runtime authorization.** Chúng giúp làm hợp đồng rõ hơn, còn server và các lớp dữ liệu phải thực thi thật.

## 12. Frontend nên kiểm tra gì, server bắt buộc kiểm tra gì?

Không phải bỏ mọi validation phía frontend. Phân chia trách nhiệm đúng giúp vừa tốt về trải nghiệm vừa an toàn:

| Nhiệm vụ | Frontend | Server |
| --- | --- | --- |
| Ẩn/hiện chức năng theo quyền để người dùng dễ thao tác | Nên | **Bắt buộc** xác minh quyền thật khi gọi |
| Kiểm tra độ dài tên hoặc định dạng ngày | Nên để phản hồi nhanh | **Bắt buộc** kiểm tra lại |
| Xác định `tenantId` thực sự của phiên | Có thể hiển thị ngữ cảnh | **Bắt buộc** kiểm chứng nguồn và phạm vi |
| Kiểm tra file size/type trước upload | Nên giúp người dùng | **Bắt buộc** áp giới hạn tại server |
| Tính điểm hoặc trạng thái được phê duyệt | Có thể hiển thị bản dự kiến | **Bắt buộc** xác minh/thiết lập từ nghiệp vụ |
| Kiểm tra session/token | Hiển thị trạng thái đăng nhập | **Bắt buộc** xác thực credential |
| Bảo vệ CSRF ở form dùng cookie | Gửi token theo quy trình | **Bắt buộc** xác minh token/nguồn theo thiết kế |
| Chặn truy cập đường tải khi mất quyền | Có thể ẩn link | **Bắt buộc** kiểm tra khi tải |

**Quy tắc kiểm tra kiến trúc:** hãy thử gửi toàn bộ request **không qua frontend**. Nếu các bất biến vẫn được bảo vệ thì server đã giữ đúng vai trò thẩm quyền.

## 13. File upload: một boundary khác nằm bên trong HTTP

Tệp do client gửi không đáng tin, ngay cả khi phần mở rộng là `.pdf`, MIME là `application/pdf` và UI đã giới hạn kích thước.

### Những nguy cơ cần xem xét

- Payload không đúng định dạng, malformed hoặc kích thước lớn hơn ngưỡng.
- Parser có lỗ hổng khi xử lý tệp chưa tin cậy.
- Tên tệp/đường dẫn có thể gây lỗi nếu được dùng trực tiếp trên filesystem.
- File chứa nội dung nhạy cảm cần quyền đọc giới hạn sau khi tải lên.
- Upload sai tenant hoặc gắn vào assignment không được phép.
- Worker dùng quyền rộng và có thể truy cập secret/DB không liên quan.
- Tệp đã bị tải lên nhưng chưa kiểm tra lại được phục vụ công khai.

### Luồng thiết kế phù hợp

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Upload API
    participant P as Policy
    participant S as Kho tệp private
    participant W as Parser worker hạn chế
    participant D as Dịch vụ nghiệp vụ
    C->>A: Gửi tệp và assignmentId
    A->>A: Kiểm tra kích thước, schema, loại tệp và danh tính
    A->>P: Có quyền nộp vào assignment này không?
    P-->>A: ALLOW / DENY / UNAVAILABLE
    alt ALLOW
        A->>S: Lưu object private gắn job/tenant đáng tin
        A->>W: Giao job có phạm vi
        W->>S: Đọc đúng object được cấp
        W->>D: Trả kết quả trung gian
        D->>D: Xác minh job, trạng thái, tenant và quy tắc
    else Không đủ quyền
        A-->>C: Từ chối; không tạo tệp/job trái phép
    end
```

Đường lưu trực tiếp vào object storage bằng pre-signed URL cần được thiết kế riêng: quyền cấp URL phải gắn object, content và thời hạn phù hợp; không cấp khả năng ghi tùy ý và **không coi việc đã upload là kết quả đã được xác minh**. Server hoặc worker phải tiếp tục kiểm tra object và trạng thái khi xử lý.

## 14. Dữ liệu phản hồi cũng vượt trust boundary

Kiểm soát request đúng nhưng response sai vẫn có thể lộ dữ liệu:

- API trả toàn bộ entity, bao gồm `passwordHash`, token, secret hoặc trường nội bộ.
- `GET /reports/:id` trả metadata của tenant khác.
- Lỗi trả stack trace, truy vấn SQL hoặc cấu hình cloud.
- Cache/CDN lưu response riêng tư rồi trả cho người dùng khác.
- Response chứa dữ liệu người dùng mà không encode đúng bối cảnh, tạo rủi ro XSS.

### Lọc đầu ra theo hợp đồng

| Response | Nguyên tắc |
| --- | --- |
| Hồ sơ học viên | Chỉ trả những trường caller được phép xem |
| Bảng điểm | Ràng buộc tenant, lớp, chủ thể và trạng thái công bố |
| Báo cáo xuất | Kho private, quyền tải, không lộ URL quá thời hạn |
| Lỗi phân quyền | Thông báo đủ dùng, không tiết lộ secret hoặc cấu trúc nội bộ |
| Dữ liệu cache | Khóa và chính sách cache phù hợp danh tính/scope |
| Nội dung HTML | Encode theo ngữ cảnh; kết hợp kiểm soát XSS thích hợp |

Với nội dung cá nhân hóa, kiểm tra cấu hình cache như `Cache-Control` và hành vi của các tầng CDN/reverse proxy. Không được mặc định rằng chỉ vì response đến từ API có login thì cache ở giữa tự tách dữ liệu người dùng.

## 15. Rate limit, resource control và chống lạm dụng

Client có thể gửi lượng request khác xa luồng UI dự kiến. Việc có phân quyền đúng không ngăn một tài khoản hợp lệ gửi hàng nghìn job xuất báo cáo hoặc upload tệp lớn.

Thiết kế cần cân nhắc:

1. Giới hạn kích thước body, số phần tử, độ sâu JSON và thời gian xử lý.
2. Rate limit theo IP, danh tính và tenant phù hợp, tránh chỉ tin header IP do client tự khai.
3. Quota theo người dùng, lớp và tenant; hạn mức số job đồng thời.
4. Bounded retry, timeout và backpressure khi queue/DB chậm.
5. Giới hạn phạm vi dữ liệu xuất và phân trang cho danh sách lớn.
6. Giám sát hành vi bất thường, không ghi secret/dữ liệu cá nhân không cần thiết.

Rate limiting là lớp giảm lạm dụng, **không thay thế authentication/authorization**. Một request duy nhất không có quyền vẫn phải bị từ chối, dù chưa đạt bất kỳ ngưỡng giới hạn lưu lượng nào.

## 16. Những đường vòng qua boundary thường bị bỏ sót

### 16.1. API legacy và phiên bản thử nghiệm

Frontend chỉ gọi endpoint mới nhưng route cũ vẫn tồn tại, bỏ qua kiểm tra tenant hoặc dùng credential test. Cần kiểm kê các endpoint thực sự đang mở, tắt đường không còn cần và kiểm tra hành vi bảo mật của route cũ còn được hỗ trợ.

### 16.2. GraphQL, WebSocket và batch

Kiểm soát ở HTTP REST không bảo vệ tự động query GraphQL, message WebSocket hoặc batch endpoint. Chúng cũng cần xác thực, phân quyền theo đối tượng, giới hạn input và tác dụng phụ.

### 16.3. API download và pre-signed URL

Một URL đã được ký có thể là **capability**: ai giữ URL có thể tải object trong thời hạn và scope được cấp mà không quay lại kiểm tra quyền người dùng. Nếu nghiệp vụ yêu cầu thu hồi ngay, phải có giải pháp tương ứng như proxy tải có PEP hoặc cơ chế thu hồi phù hợp; giảm TTL chỉ thu hẹp, không loại bỏ cửa sổ rủi ro.

### 16.4. Queue và background worker

Một HTTP request hợp lệ lúc tạo job không tự cấp quyền vĩnh viễn cho worker xử lý sau đó. Worker phải kiểm tra message đáng tin, job scope, tenant và thời điểm theo chính sách. Không để client tự viết payload chứa `approved=true` hoặc `isAdmin=true` rồi consumer tin tưởng.

### 16.5. Webhook của đối tác

Webhook cũng là luồng **bên ngoài → server**, dù đầu bên kia được gọi là “đối tác tin cậy”. Cần xác minh nguồn bằng cơ chế thích hợp như chữ ký/HMAC, kiểm soát timestamp/replay và xác minh quyền nghiệp vụ trên tài nguyên. Chữ ký hợp lệ không tự chứng minh `submissionId` đúng tenant hay kết quả được phép công bố.

### 16.6. SSRF qua URL do client nhập

Nếu server nhận URL từ client rồi tự truy xuất, client có thể tìm cách khiến server tiếp cận tài nguyên nội bộ hoặc metadata ngoài phạm vi. Cần hạn chế đích theo mục đích nghiệp vụ, kiểm tra scheme/host, xử lý redirect và DNS, chặn mạng tới đích nhạy cảm, giới hạn tải/timeout. Một regex hostname đơn giản thường không đủ.

## 17. Fail-secure ở ranh giới client–server

Các hành vi “cứ cho qua khi có lỗi” có thể phá vỡ toàn bộ boundary:

| Sự cố | Hành vi không an toàn | Hướng bảo vệ |
| --- | --- | --- |
| Token không xác minh được | Gán guest có quyền ghi hoặc admin mặc định | Không tạo principal có quyền |
| Session hết hạn | Tiếp tục dùng `ALLOW` cache vô hạn | Thực thi chính sách hiệu lực/thu hồi |
| Policy service timeout | Cho phép xuất dữ liệu nhạy cảm để giữ uptime | Không thực hiện nếu không có bằng chứng `ALLOW` |
| Không tìm thấy tenant | Truy vấn toàn cục thử lại | Không bỏ giới hạn tenant |
| Body schema lỗi | Dùng giá trị mặc định mang quyền rộng | Từ chối hoặc dùng default thực sự an toàn |
| Kho private lỗi | Ghi tệp vào bucket public | Không phát hành dữ liệu ra đường không được phép |
| Queue gián đoạn | Chạy job bằng tài khoản admin thay thế | Giữ phạm vi quyền, phục hồi theo thiết kế |
| Anti-CSRF không khả dụng | Bỏ qua kiểm tra với cookie-auth unsafe request | Không thực hiện thao tác khi thiếu kiểm soát bắt buộc |

**DENY** (chính sách từ chối) và **UNAVAILABLE** (không thể quyết định) nên được phân biệt cho mục đích vận hành; nhưng cả hai đều không được biến thành quyền thực hiện thao tác nhạy cảm.

### Kiểm tra side effect

Không đủ nếu API trả `403` hoặc `503` sau khi đã:

- Tạo job xuất bảng điểm.
- Ghi một bản điểm mới.
- Phát message chấm bài.
- Lưu tệp vào vùng công khai.
- Cấp token hoặc pre-signed URL.

Kiểm thử phải quan sát **trạng thái trước và sau yêu cầu**, kể cả tác vụ bất đồng bộ đã được kích hoạt.

## 18. Time-of-check to time-of-use (TOCTOU)

Boundary có thể được kiểm tra đúng tại thời điểm `t1`, nhưng điều kiện quyền thay đổi trước thao tác `t2`:

```text
t1: giảng viên được phép xuất điểm lớp X -> API tạo job
t2: phân công giảng viên bị thu hồi
t3: worker thực hiện job và đọc dữ liệu lớp X
t4: người dùng tải báo cáo qua đường khác
```

Thiết kế cần xác định:

- Job đã được chấp nhận trước thu hồi có được tiếp tục thực hiện không?
- Quyền được đánh giá ở lúc tạo, lúc chạy hay lúc tải?
- Cache `ALLOW` được phép cũ bao lâu?
- Có yêu cầu commit thao tác cùng điều kiện quyền hiện hành không?

Một request `ALLOW` lúc đăng nhập hoặc tạo job không tự bảo đảm những lần truy cập sau. Với thao tác nhạy cảm, cần cơ chế đúng theo yêu cầu nhất quán, gồm kiểm tra lại, phiên bản quyền/tài nguyên hoặc thao tác có điều kiện khi thích hợp.

**Không thể giải quyết mọi TOCTOU chỉ bằng cách gọi PDP thường xuyên hơn.** Khi có nhiều hệ thống, điều kiện quyền và thao tác ghi cần được phối hợp theo hợp đồng nghiệp vụ xác định.

## 19. Threat modeling: biến boundary thành kịch bản rủi ro

Để review một thiết kế client–server, hãy mô tả ít nhất:

1. **Tài sản:** điểm số, tài liệu, quyền người dùng, dữ liệu tenant, secret.
2. **Điểm vào:** REST/GraphQL/WebSocket, upload, webhook, URL tải, endpoint legacy.
3. **Chủ thể:** học viên, giảng viên, quản trị viên, đối tác và chương trình gọi API tự viết.
4. **Năng lực attacker:** sửa request, gọi endpoint trực tiếp, phát lại, giữ token hợp lệ có scope hẹp.
5. **Bất biến:** người dùng không thể đọc/sửa dữ liệu ngoài quyền; input client không tự cấp thẩm quyền.
6. **Kiểm soát:** xác thực, object-level authorization, input schema, CSRF nếu cần, giới hạn tài nguyên, quyền DB/IAM.
7. **Hành vi lỗi:** không có quyết định đáng tin thì không thực hiện thao tác nhạy cảm.
8. **Bằng chứng:** test âm tính bằng danh tính và tài nguyên có thật, đối chiếu trạng thái DB/queue/storage.

### Ma trận risk → control → verification

| Risk | Kịch bản | Kiểm soát | Kiểm chứng |
| --- | --- | --- | --- |
| R-01 | Đổi `courseId` đọc lớp khác | Authorization theo resource/tenant | Request với ID lớp không được phân công bị từ chối |
| R-02 | Gửi `role=admin` trong JSON | Role từ danh tính đáng tin; allowlist field | Không thay quyền hoặc cấp role |
| R-03 | Dùng `jobId` của người khác | Check quyền tại API tải | Không trả tệp hoặc metadata nhạy cảm |
| R-04 | Form bị kích hoạt từ site khác | CSRF control cho cookie-auth | Request thiếu/không đúng token hoặc Origin bị chặn |
| R-05 | Dùng header `X-User-Id` giả | Gateway/middleware xác thực và nguồn đáng tin | Header tự khai không tạo principal |
| R-06 | Upload nội dung xấu hoặc tệp quá lớn | Giới hạn input và xử lý riêng | Từ chối/giới hạn, không ảnh hưởng thành phần khác |
| R-07 | API xuất tạo báo cáo công khai | Private storage và phân quyền download | Không đọc được bằng URL công khai |
| R-08 | PDP lỗi dẫn đến `ALLOW` | Fail-secure, không dùng stale ALLOW tùy ý | Fault injection không tạo job/tệp |
| R-09 | Token hết hạn nhưng cache quyền còn | Kiểm tra trạng thái credential/thu hồi | Không cấp quyền bằng token đã hết hiệu lực |
| R-10 | Consumer tin `tenantId` trong job | Xác minh job nguồn có thẩm quyền | Message giả tenant không thay đổi dữ liệu |

## 20. Case study: lộ bảng điểm qua API và đường download

### 20.1. Thiết kế ban đầu

Nền tảng triển khai `/courses/:id/exports` cho giảng viên. UI hiển thị nút theo `role` mà frontend lưu trong local storage. Backend chỉ kiểm tra session đã đăng nhập và dùng `tenantId` từ request. Export worker có quyền đọc mọi bảng điểm; khi xong, server trả một URL tải dài hạn.

Một học viên có phiên hợp lệ gửi request trực tiếp và đặt `role=teacher` trong JSON. Server tạo job đọc lớp khác, rồi URL được chia sẻ ra ngoài. Giao diện không bị hack, nhưng **quyết định bảo mật đã đặt sai phía của trust boundary**.

### 20.2. Thiết kế lại

1. **Frontend chỉ trình bày quyền:** vẫn có thể ẩn nút cho học viên, nhưng không dùng trạng thái UI làm bằng chứng cấp quyền.
2. **Session được xác minh ở server:** actor và tenant được xác định từ nguồn đáng tin.
3. **Resource được nạp theo tenant:** không dùng body tenant như bộ lọc tin cậy.
4. **Use case có policy rõ:** `grades.export` trên lớp cụ thể, xét quan hệ phân công và trạng thái.
5. **Worker có scope riêng:** chỉ đọc đúng lớp/job được cấp; không có quyền sửa điểm hoặc quản lý IAM.
6. **Report storage private:** không tạo URL public vô hạn; API tải kiểm tra quyền và thời hạn theo hợp đồng.
7. **Lỗi được xử lý an toàn:** PDP không khả dụng thì không tạo job, không dùng cached ALLOW quá hạn.
8. **Thử đường legacy và download:** ngăn việc chỉ sửa controller mới mà bỏ qua route cũ.

### 20.3. So sánh trước/sau

| Điểm | Trước | Sau |
| --- | --- | --- |
| Quyết định role | Local storage/frontend | Danh tính và policy được kiểm tra tại server |
| Tenant | JSON do client tự khai | Nguồn danh tính/tài nguyên có thẩm quyền |
| Quyền export | “Đã đăng nhập” | Actor–action–resource–tenant–state |
| Quyền worker | DB rộng, job không giới hạn | Workload identity và scope hẹp |
| Tải tệp | URL dài hạn, không tái kiểm tra | Storage private và kiểm soát theo mô hình quyền |
| Khi PDP lỗi | Fallback không rõ | Không tạo hành động nhạy cảm khi thiếu bằng chứng |
| Kiểm thử | Chỉ kiểm tra UI | Request trực tiếp, negative tests và side effects |

### 20.4. Rủi ro còn lại

Một tài khoản giảng viên có quyền thật vẫn có thể sử dụng chức năng xuất hợp lệ để thu thập nhiều dữ liệu. Cần xem xét giới hạn lưu lượng, audit, cảnh báo hành vi bất thường và chính sách dữ liệu. Token bị đánh cắp cũng có thể bị lạm dụng trong phạm vi hiệu lực, nên cần bảo vệ credential và cơ chế thu hồi phù hợp.

## 21. Viết kiểm thử cho đường vượt boundary

### Ma trận kiểm thử

| ID | Ca thử | Kết quả mong đợi |
| --- | --- | --- |
| T-01 | Giảng viên hợp lệ xuất lớp đang phụ trách | ALLOW; job đúng scope |
| T-02 | Học viên gọi trực tiếp API export | DENY; không tạo job |
| T-03 | Gửi `role=admin`, `skipAuth=true` | Không nâng quyền, không tạo job trái phép |
| T-04 | Giảng viên đổi ID sang lớp khác cùng tenant | DENY |
| T-05 | Giảng viên đổi ID sang lớp thuộc tenant khác | Không đọc/xuất dữ liệu |
| T-06 | Tạo request không có session/token hợp lệ | Không thực hiện thao tác cần xác thực |
| T-07 | Dùng token hết hạn hoặc sai audience | Không nhận là danh tính hợp lệ |
| T-08 | Form đổi trạng thái dùng cookie thiếu CSRF bằng chứng | Bị chặn theo chính sách |
| T-09 | Header `X-User-Id: admin` tự khai | Không thay đổi danh tính |
| T-10 | Request body chứa field nhạy cảm không thuộc allowlist | Không lưu/áp dụng field đó |
| T-11 | File quá lớn, sai schema, sai assignment | Không lưu/phát job trái phép |
| T-12 | Người khác biết `reportId` hoặc `jobId` | Không tải được báo cáo |
| T-13 | PDP timeout/không trả quyết định hợp lệ | Không tạo hoặc tải dữ liệu nhạy cảm |
| T-14 | Thu hồi quyền sau khi tạo job | Thực thi và tải theo hợp đồng thu hồi |
| T-15 | Gọi endpoint legacy hoặc API batch | Không bỏ qua cùng chính sách dữ liệu |
| T-16 | Query tìm kiếm hoặc cache dữ liệu theo user/tenant | Không trả dữ liệu của chủ thể khác |
| T-17 | Dùng URL đầu vào trỏ tới đích nội bộ cấm | Server không truy cập đích ngoài chính sách |
| T-18 | Phát lại request tạo job | Idempotency/quota ngăn tác dụng phụ ngoài thiết kế |

### Test phải dùng đối tượng có thật

Với kiểm thử chéo tenant, tạo fixture chứa lớp X ở tenant A, lớp Y ở tenant B và danh tính tương ứng. Xác nhận người được phép thực sự xem được dữ liệu của mình; sau đó mới thử người không được phép trên **cùng tài nguyên đang tồn tại**.

Một response `404` vì ID không tồn tại không đủ chứng minh hệ thống có object-level authorization.

### Kiểm chứng tác dụng phụ

Với ca bị từ chối, phải kiểm tra **không có**:

- Bản ghi điểm bị đổi.
- Job xuất dữ liệu được tạo hoặc message được phát.
- URL tải hoặc credential mới được cấp.
- Tệp private bị chuyển sang public.
- Dữ liệu từ tenant khác xuất hiện trong response, cache hoặc log ngoài chính sách.

## 22. Ví dụ kiểm thử tích hợp theo phong cách TypeScript

Đây là **pseudocode Jest/Vitest**; các helper và fixture phải được triển khai để chạy thật, bao gồm thời gian chờ job bất đồng bộ và kiểm tra DB/queue.

```ts
describe("Client-server trust boundary", () => {
  let fx: TestFixture;

  beforeEach(async () => {
    fx = await createTestFixture({
      tenants: ["school-a", "school-b"],
      courses: ["a-own", "a-other", "b-course"]
    });
  });

  afterEach(async () => {
    await fx.cleanup();
  });

  it("không chấp nhận role và tenant tự khai", async () => {
    const before = await fx.jobs.count();
    const response = await fx.requestAs(fx.studentA)
      .post("/api/courses/a-own/exports")
      .send({
        format: "csv",
        role: "admin",
        tenantId: "school-b",
        skipAuth: true
      });

    expect([400, 403]).toContain(response.status);
    expect(await fx.jobs.count()).toBe(before);
  });

  it("không xuất dữ liệu của lớp ngoài phân công", async () => {
    const before = await fx.jobs.count();
    const response = await fx.requestAs(fx.teacherA)
      .post("/api/courses/b-course/exports")
      .send({ format: "csv" });

    expect([403, 404]).toContain(response.status);
    expect(await fx.jobs.count()).toBe(before);
  });

  it("PDP lỗi không tạo job nhạy cảm", async () => {
    await fx.policy.simulateUnavailable();
    const before = await fx.jobs.count();

    const response = await fx.requestAs(fx.teacherA)
      .post("/api/courses/a-own/exports")
      .send({ format: "csv" });

    expect(response.status).toBe(503);
    expect(await fx.jobs.count()).toBe(before);
  });

  it("người khác biết reportId cũng không được tải", async () => {
    const response = await fx.requestAs(fx.studentB)
      .get("/api/reports/" + fx.reportA.id + "/download");

    expect([403, 404]).toContain(response.status);
    expect(response.body).not.toContain(fx.reportA.privateContents);
  });
});
```

**Giới hạn ví dụ:** API thực có thể trả status khác theo quy ước bảo mật, đặc biệt `403` hoặc `404` để không tiết lộ tài nguyên. Test cần theo hợp đồng của hệ thống. Khi có job/queue, phải kiểm tra không có side effect **sau khi worker có cơ hội xử lý**, tránh PASS giả vì test kết thúc quá sớm.

## 23. Phân biệt bằng chứng kiểm thử mạnh và yếu

| Bằng chứng yếu | Vấn đề | Bằng chứng mạnh hơn |
| --- | --- | --- |
| Nút export không hiển thị cho học viên | Client có thể gọi API trực tiếp | Gửi HTTP bằng session học viên và xác nhận server từ chối |
| Có middleware `authenticate` | Có danh tính không đồng nghĩa có quyền | Test object/action-level authorization |
| Request qua HTTPS | TLS không quyết định quyền tài nguyên | Test role/tenant/resource cùng cấu hình kênh |
| CORS không cho origin lạ | Client không phải browser không chịu cùng ràng buộc | Kiểm tra authn/authz và CSRF khi cần |
| API trả `403` | Có thể đã tạo job hoặc ghi DB | So DB/queue/storage trước–sau |
| `courseId` là UUID | UUID không chứng minh quyền | Dùng UUID hợp lệ của tenant khác |
| Token có chữ ký đúng | Scope hoặc quyền có thể không phù hợp | Kiểm tra audience, expiry, quyền và thu hồi |
| Test bằng mock policy | Không kiểm tra middleware, DB và worker thực tế | Integration test với identity và tài nguyên phù hợp |
| Chỉ test frontend | Không thấy API legacy, queue hay download | Kiểm kê mọi đường tới asset và test xuyên boundary |

Kết luận “server bảo vệ boundary” chỉ đáng tin khi có **bằng chứng từ hành vi thật**, với phạm vi môi trường và cấu hình được ghi rõ.

## 24. Quy trình review trước khi phát hành API mới

1. **Liệt kê tài sản:** dữ liệu, hành động, quyền và các trạng thái nhạy cảm.
2. **Xác định nguồn điều khiển:** field nào do client gửi, field nào từ nguồn tin cậy?
3. **Vẽ luồng:** client → proxy → API → use case → DB/queue/storage; đánh dấu trust boundaries.
4. **Viết ma trận action/resource:** ai được làm gì và khi nào?
5. **Đặt schema và giới hạn:** kiểu dữ liệu, field allowlist, độ dài, kích thước, tần suất.
6. **Thiết kế authn/authz:** middleware nhận danh tính; PEP quyết định theo tài nguyên.
7. **Xét cơ chế browser:** cookie, SameSite, CSRF, CORS, XSS và origin nếu có liên quan.
8. **Bảo vệ kết nối/proxy:** TLS, nguồn header tin cậy, đường bypass và service identity.
9. **Xem dữ liệu đầu ra:** field, cache, tệp, URL tải và thông báo lỗi.
10. **Xác định hành vi lỗi:** không có `ALLOW` thì không có thao tác nhạy cảm.
11. **Kiểm tra đường phụ:** upload, worker, queue, webhook, GraphQL, batch, legacy.
12. **Viết tests:** positive, negative, cross-tenant, fault, replay, TOCTOU và side effects.
13. **Xác minh runtime:** quyền DB/IAM/storage và cấu hình triển khai thực tế.
14. **Ghi quyết định:** đánh đổi, owner, rủi ro còn lại và trigger review sau thay đổi.

### Mẫu ghi nhận quyết định kiến trúc

```text
ADR ID: CLIENT-SERVER-003
Decision: Server là nguồn quyết định quyền xuất bảng điểm.

Trust boundary:
  Browser/Mobile/API client -> Reverse proxy -> Export API.

Untrusted inputs:
  courseId, format, body fields, request headers, jobId.

Trusted inputs:
  Principal đã xác thực, tenant membership, resource ownership,
  phân công hiện hành và policy được quản lý.

Security invariants:
  - Không actor hợp lệ -> không tạo job.
  - Không ALLOW trên course -> không xuất điểm.
  - Không truy cập hoặc tạo báo cáo khác tenant.
  - jobId không tự là quyền tải.
  - Không dùng fallback cho phép khi PDP lỗi.

Controls:
  - Schema allowlist, giới hạn request.
  - Session/token verification + CSRF cho cookie-auth khi cần.
  - Authorization theo actor/action/resource/tenant.
  - Worker scope, private storage, download PEP.
  - Audit và kiểm tra runtime DB/IAM/storage.

Verification:
  - HTTP direct negative tests; cross-tenant fixtures.
  - Fault injection PDP/queue/storage.
  - Side-effect checks ở DB/job/report.

Residual risks:
  - Credential bị chiếm khi còn hiệu lực.
  - Người có quyền hợp lệ lạm dụng chức năng xuất.
  - Độ trễ thu hồi ở job/url nếu chính sách cho phép.

Owner/review trigger:
  API + Security; review khi thêm route, field, tenant flow,
  role, proxy, auth method hoặc cách cấp URL tải.
```

## 25. Những ngộ nhận thường gặp

**“Frontend do công ty viết nên có thể tin.”** Người dùng kiểm soát môi trường chạy và request. Server phải tự thực thi chính sách.

**“Ẩn nút hoặc disable field là đã giới hạn quyền.”** Đó là hỗ trợ UI, không phải kiểm soát ở trust boundary.

**“Người dùng đã đăng nhập thì có thể xem mọi record bằng ID.”** Authentication không thay thế object-level authorization.

**“CORS là firewall cho API.”** CORS là cơ chế browser, không ngăn API client tùy ý hoặc thay thế kiểm tra quyền.

**“HTTPS đảm bảo request an toàn.”** TLS bảo vệ kênh theo phạm vi, không sửa lỗi role, tenant hoặc dữ liệu do client gửi.

**“Dùng JWT thì không cần kiểm tra lại quyền.”** Token có thể chứa claim cũ hoặc thiếu scope tài nguyên; phải xử lý hiệu lực, thu hồi và phân quyền theo action/resource.

**“Kiểm tra ở controller là đủ.”** Worker, download, batch, WebSocket, queue và đường lưu trữ có thể tiếp cận cùng tài sản.

**“Một header `X-Internal` cho phép bỏ qua auth.”** Header do client tự gửi không chứng minh danh tính workload đáng tin.

**“Dùng UUID tránh IDOR.”** ID khó đoán có thể giảm khả năng dò nhưng không thay thế kiểm tra quyền.

**“Client đã validate JSON nên server không cần.”** Client có thể gửi request khác hoàn toàn; schema và nghiệp vụ phải được xác minh trên server.

**“Trả `403` nghĩa là không có tác dụng phụ.”** Phải kiểm tra DB, queue, storage và sự kiện đã bị kích hoạt.

**“Có chữ ký webhook nghĩa là dữ liệu bên trong đúng.”** Chữ ký xác thực nguồn theo giao thức, không thay thế kiểm tra tenant, job và trạng thái nghiệp vụ.

## 26. Bài tập: kiểm tra boundary cho tính năng nộp bài và xuất điểm

Một nền tảng có các đường:

```text
POST /api/submissions          # gửi assignmentId, fileId, studentId, tenantId
POST /api/courses/:id/exports  # gửi format, role, tenantId
GET  /api/reports/:id/download # chỉ yêu cầu reportId
POST /api/grading/webhook      # đối tác trả score, tenantId, jobId
```

Hiện trạng:

- Frontend ẩn nút xuất điểm đối với học viên, backend chỉ kiểm tra session.
- `studentId` và `tenantId` được lấy trực tiếp từ body.
- API tải báo cáo tin `reportId`; bucket chứa report cho phép URL dài hạn.
- Webhook xác minh HMAC nhưng consumer tin job/tenant từ message.
- Khi policy service lỗi, export API dùng kết quả `ALLOW` cache không giới hạn.

**Yêu cầu:**

1. Xác định ít nhất **bốn trust boundaries** và các dữ liệu chưa tin cậy trên mỗi ranh giới.
2. Viết bốn bất biến bảo mật cho nộp bài, xuất điểm, tải báo cáo và cập nhật kết quả từ webhook.
3. Đề xuất giải pháp cho `studentId`, `tenantId`, HMAC, phân quyền report và cache `ALLOW`.
4. Thiết kế **hai positive tests và tám negative/fault tests**.
5. Ghi đánh đổi, rủi ro còn lại và cách kiểm chứng hạ tầng thực tế.

### Hướng giải tham khảo

**Trust boundaries:** client → API; đối tác → webhook; API → queue/worker; API tải → object storage; tenant A → tài nguyên tenant B.

**Bất biến:** bài nộp phải gắn với người dùng/lớp đã xác minh; chỉ giảng viên có quyền được xuất lớp tương ứng; không tải report khi thiếu quyền trên report và dữ liệu gốc; webhook chỉ được cập nhật job/tenant/trạng thái hợp lệ sau khi xác minh nguồn và nghiệp vụ.

**Controls:** không tin `studentId`/`tenantId` trong body, chỉ cho phép field định dạng cần thiết; lấy actor từ phiên đáng tin và tìm resource trong tenant hợp lệ; API download kiểm tra quyền; storage private và capability có thời hạn theo chính sách; webhook chống replay và xác minh job từ nguồn server; không dùng cached `ALLOW` vô hạn khi PDP lỗi.

**Positive tests:** học viên hợp lệ nộp bài của mình; giảng viên được phân công xuất điểm lớp mình. **Negative/fault tests:** học viên xuất điểm; tự khai `role=teacher`; sửa `studentId` để nộp hộ; gửi `tenantId` khác; dùng reportId của người khác; webhook HMAC sai; HMAC đúng nhưng job thuộc tenant khác; PDP timeout với cache `ALLOW` cũ; phát lại webhook; upload tệp sai phạm vi.

**Đánh đổi:** tăng số lượt kiểm tra quyền, cần thiết kế độ sẵn sàng PDP, hạn chế scope và quản lý URL/khóa. Rủi ro còn lại có thể là token bị lộ, người có quyền lạm dụng chức năng hợp lệ hoặc độ trễ thu hồi đã chấp nhận. Kiểm chứng runtime cần xem DB grants, IAM, bucket policy, cấu hình proxy và những đường API còn hoạt động.

## 27. Checklist review boundary giữa client và server

- [ ] Có xem mọi body/header/query/path và trạng thái phía client là chưa tin cậy?
- [ ] Server có xác thực session/token bằng cơ chế tin cậy và kiểm tra hiệu lực?
- [ ] Principal, role và tenant có được xác định từ nguồn đáng tin?
- [ ] Có kiểm tra quyền theo **actor–action–resource–context** cho từng endpoint nhạy cảm?
- [ ] Có fixture và tests cho người khác cùng tenant, khác tenant và tài nguyên có thật?
- [ ] Schema server có allowlist field, giới hạn kiểu, độ dài, số lượng và kích thước?
- [ ] Trường `role`, `isAdmin`, `tenantId`, `ownerId` tự khai có bị bỏ qua/từ chối đúng?
- [ ] Có kiểm soát chống injection, XSS, path/URL và upload theo từng ngữ cảnh?
- [ ] HTTPS/TLS, reverse proxy và header danh tính có chuỗi tin cậy rõ?
- [ ] Với cookie-auth và thao tác đổi trạng thái, CSRF đã được đánh giá và bảo vệ?
- [ ] CORS không bị dùng thay authn/authz, chính sách origin/credential đúng nhu cầu?
- [ ] Session, token và cookie có scope, thời hạn, thuộc tính bảo vệ và quy trình thu hồi?
- [ ] Không có secret server hardcode trong frontend/mobile?
- [ ] API legacy, batch, GraphQL, WebSocket, webhook và đường download có cùng bất biến?
- [ ] Job, queue và worker có xác minh scope/tenant/nguồn theo chính sách thực thi?
- [ ] URL tải, storage private, CDN/cache không mở đường lộ dữ liệu?
- [ ] Response chỉ chứa field được phép và thông báo lỗi không lộ secret?
- [ ] Rate limit/quota và giới hạn input không cho một client làm cạn tài nguyên dễ dàng?
- [ ] Lỗi PDP, token, storage hoặc queue không dẫn tới `ALLOW`/bypass nguy hiểm?
- [ ] Test âm tính xác minh không có side effect ở DB, job, queue, tệp và event?
- [ ] Đã kiểm tra TOCTOU, quyền bị thu hồi và quyết định cache cũ nếu liên quan?
- [ ] Kết quả review có owner, bằng chứng, rủi ro còn lại và điều kiện đánh giá lại?

## 28. Điểm cần ghi nhớ

**Boundary giữa client và server** là nơi dữ liệu và yêu cầu từ một môi trường người dùng có thể điều khiển đi vào hệ thống phải giữ thẩm quyền. Giao diện, header, tên route, `role`, `tenantId`, `jobId` hay UUID do client cung cấp **không tự là bằng chứng quyền**. Server cần xác thực danh tính, kiểm tra đầu vào, nạp tài nguyên từ nguồn đáng tin, thực thi phân quyền theo đối tượng và bối cảnh, bảo vệ cả đường tạo job lẫn tải kết quả và từ chối an toàn khi không xác minh được. TLS, cookie, CSRF/CORS và kiểm soát frontend là những thành phần bổ sung với vai trò riêng; không thành phần nào thay thế **object-level authorization**. Thiết kế chỉ đáng tin khi các hành vi trái quyền bị ngăn ngay cả với **client tự viết gửi request trực tiếp**, và bằng chứng kiểm thử xác nhận không có dữ liệu hay tác dụng phụ trái phép vượt qua ranh giới.
