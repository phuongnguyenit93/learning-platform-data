# Những trách nhiệm thuộc Keycloak và trách nhiệm thuộc ứng dụng

Keycloak tập trung việc quản lý danh tính và các luồng đăng nhập, nhưng ứng dụng vẫn phải bảo vệ dữ liệu và hành động nghiệp vụ của chính mình. Ranh giới hợp lý giúp tránh hai lỗi thiết kế: tự viết lại những chức năng danh tính đã có, hoặc cho rằng mọi yêu cầu gửi đến ứng dụng đều an toàn chỉ vì đã triển khai Keycloak.

Xét một nền tảng đào tạo có Keycloak, cổng học viên và API quản lý khóa học. Keycloak biết tài khoản nào vừa được xác thực. API biết khóa học nào thuộc tổ chức nào, ai sở hữu khóa học và trạng thái hiện tại có cho phép chỉnh sửa hay không. Hai loại thông tin này cần kết hợp khi xử lý yêu cầu.

## 1. Bảng phân chia trách nhiệm

| Mối quan tâm | Phía Keycloak và đội quản trị danh tính | Phía ứng dụng và đội phát triển |
|---|---|---|
| Đăng nhập | Điều phối luồng xác thực, yếu tố xác thực, SSO và IdP liên kết theo cấu hình | Khởi tạo và xử lý luồng giao thức bằng thư viện phù hợp; tạo phiên ứng dụng an toàn |
| Tài khoản | Quản lý hoặc liên kết danh tính, thông tin xác thực và trạng thái tài khoản | Liên kết chủ thể đăng nhập với hồ sơ nghiệp vụ cần thiết |
| Client và token | Cấu hình client, phát hành token, quản lý khóa ký và thời hạn | Cấu hình đúng client; sử dụng đúng loại token; kiểm tra token ở nơi nhận |
| Role và group | Quản lý các vai trò, nhóm và ánh xạ claim đã thống nhất | Diễn giải quyền trong ngữ cảnh chức năng và tài nguyên cụ thể |
| Phân quyền | Có thể lưu chính sách và đưa ra quyết định khi dùng Authorization Services | Bảo đảm quyết định được thực thi trên mọi đường truy cập liên quan |
| Phiên và logout | Quản lý phiên SSO và xử lý logout theo khả năng giao thức đã cấu hình | Hủy phiên/cookie cục bộ và xử lý thông báo logout nếu được tích hợp |
| Dữ liệu | Lưu hoặc liên kết dữ liệu danh tính phù hợp | Sở hữu khóa học, giao dịch, đơn hàng, tiến độ học và quy tắc nghiệp vụ |
| Nhật ký | Ghi các sự kiện danh tính/quản trị theo cấu hình | Ghi sự kiện nghiệp vụ và quyết định truy cập gắn với tài nguyên |
| Vận hành | Bảo vệ, giám sát, sao lưu và duy trì tính sẵn sàng của dịch vụ danh tính | Bảo vệ, giám sát và duy trì ứng dụng; xử lý đúng các lỗi tích hợp |

Đây là cách phân công cho hệ thống ví dụ. “Thuộc Keycloak” nghĩa là chức năng được đặt ở dịch vụ danh tính, đồng thời vẫn cần người cấu hình và vận hành đúng. Chức năng xuất hiện trong sản phẩm không có nghĩa là mọi chính sách cần thiết đã được bật hoặc chọn phù hợp.

## 2. Xác thực danh tính không hoàn tất phân quyền nghiệp vụ

**Authentication** xác minh danh tính hoặc thông tin xác thực. **Authorization** quyết định chủ thể có được thực hiện một hành động lên tài nguyên trong ngữ cảnh hiện tại hay không.

Ví dụ, giảng viên An đăng nhập thành công và có role `instructor`. Khi An gửi yêu cầu sửa khóa học 123, API còn phải trả lời:

- Khóa học 123 có thuộc tổ chức mà An được phép quản lý không?
- An có được phân công quản lý khóa học này không?
- Khóa học đã khóa nội dung hoặc đang trong quá trình xét duyệt chưa?
- Thao tác được yêu cầu là sửa bản nháp, xuất bản hay xóa dữ liệu?

Những điều kiện này phụ thuộc vào dữ liệu nghiệp vụ. Việc token có chữ ký hợp lệ và chứa một role chỉ cung cấp một phần đầu vào cho quyết định.

Một cách biểu diễn độc lập với ngôn ngữ lập trình:

```text
principal = validate_access_token(request.token)
course = load_course(request.course_id)

require(principal có quyền chỉnh sửa khóa học)
require(principal được phép truy cập tổ chức của course)
require(principal là người được phân công hoặc có quyền quản trị phù hợp)
require(course đang ở trạng thái được phép chỉnh sửa)

apply_change(course, request.change)
record_business_event(principal, course, "course.updated")
```

Đoạn giả mã là ví dụ về vị trí trách nhiệm, không phải một thư viện có thể chạy. Trong hệ thống thật, truy vấn và cập nhật còn cần bảo đảm tính nhất quán để trạng thái hoặc quyền không thay đổi bất lợi giữa lúc kiểm tra và lúc ghi.

## 3. Chính sách tập trung vẫn cần nơi thực thi

Keycloak Authorization Services có thể cung cấp nơi quản lý chính sách và đánh giá quyền. Tài liệu phân biệt **Policy Decision Point — PDP**, nơi ra quyết định, với **Policy Enforcement Point — PEP**, nơi chặn hoặc cho phép truy cập. Resource server phải có điểm thực thi thích hợp; chỉ tạo permission trong giao diện quản trị không tự bảo vệ endpoint của ứng dụng. [Keycloak Authorization Services — Architecture](https://www.keycloak.org/docs/latest/authorization_services/#_architecture).

Có thể chọn đánh giá một phần quyền ở Keycloak hoặc đánh giá trong ứng dụng. Dù chọn phương án nào, cần xác định rõ:

1. Chính sách được lưu ở đâu và ai được sửa?
2. Dữ liệu như tổ chức, chủ sở hữu và trạng thái tài nguyên được cung cấp từ đâu?
3. Quyết định cho phép/từ chối được thực thi tại điểm nào?
4. Điều gì xảy ra nếu không lấy được quyết định hoặc dữ liệu đầu vào?

Trong ví dụ đào tạo, role `instructor` có thể được quản lý tập trung, còn quan hệ “An được giao khóa học 123” nằm trong cơ sở dữ liệu ứng dụng. Nếu đưa quan hệ đó sang hệ thống chính sách, đội phát triển phải thiết kế đồng bộ và xử lý độ trễ. Không nên tạo hai nguồn chuẩn độc lập rồi mặc định chúng luôn giống nhau.

## 4. Token do Keycloak cấp phải được bên nhận kiểm tra

Token đi qua ranh giới mạng và có thể do một client bị lỗi hoặc một bên không đáng tin gửi tới. API chịu trách nhiệm kiểm tra token theo giao thức và cấu hình tin cậy của mình.

Với JWT access token, các kiểm tra nền tảng gồm chữ ký và thuật toán được chấp nhận, issuer mong đợi, audience phù hợp và thời hạn. API cũng cần kiểm tra scope/role/quyền cần cho yêu cầu. Các điều kiện cụ thể phải theo loại token và profile được triển khai; không được áp một header `typ` duy nhất cho mọi token của mọi nhà cung cấp. [RFC 9068 §4 — kiểm tra JWT access token trong profile của RFC](https://www.rfc-editor.org/rfc/rfc9068.html#section-4).

Ví dụ, API chỉ tin realm `learning` không nên nhận token từ realm `testing` chỉ vì hai realm chạy trên cùng tên miền. Tương tự, token dành cho API hồ sơ không mặc nhiên dùng được ở API thanh toán.

Phân chia đúng trách nhiệm ở đây là:

```mermaid
flowchart LR
    K[Keycloak phát hành access token] --> C[Client giữ và gửi token]
    C --> V[API kiểm tra tính hợp lệ]
    V --> P[Kiểm tra quyền và ngữ cảnh nghiệp vụ]
    P --> D[Đọc hoặc thay đổi dữ liệu]
```

Keycloak quản lý vòng đời khóa ký; API hoặc thư viện xác thực quản lý việc lấy/cache khóa công khai và xử lý thay đổi khóa theo thiết kế tích hợp. Giải mã phần payload để nhìn thấy JSON chưa phải là xác minh chữ ký.

Kiểm tra ở gateway có thể hỗ trợ bảo vệ chung. Nếu backend có đường truy cập khác, hoặc gateway không biết quyền trên khóa học cụ thể, hệ thống vẫn cần kiểm soát tại vị trí có đủ thông tin và không bị đi vòng.

## 5. Danh tính tập trung, dữ liệu nghiệp vụ có chủ sở hữu riêng

Ứng dụng nên có cách liên kết ổn định từ danh tính đã xác thực tới hồ sơ của mình. Với OIDC, cặp issuer và subject cung cấp ngữ cảnh định danh; email hoặc tên hiển thị có thể thay đổi và cần được xem theo mục đích sử dụng của chúng. OpenID Connect định nghĩa `sub` trong phạm vi issuer. [OpenID Connect Core — ID Token](https://openid.net/specs/openid-connect-core-1_0.html#IDToken).

Ví dụ minh họa trong cơ sở dữ liệu ứng dụng:

```text
external_identity
  issuer:  https://sso.example.com/realms/learning
  subject: user-7f3a
  learner_id: 8421

learner_profile
  id: 8421
  preferred_language: vi

course_enrollment
  learner_id: 8421
  course_id: 123
  progress_percent: 40
```

Tên bảng và định danh trên do ví dụ tự đặt. Mục đích là cho thấy tiến độ học thuộc mô hình dữ liệu đào tạo, trong khi liên kết danh tính giúp tìm đúng chủ thể.

Đưa toàn bộ tiến độ học, giao dịch hoặc danh sách tài nguyên sở hữu vào user attributes/token sẽ tạo sự phụ thuộc cập nhật và kích thước token không cần thiết. Hãy thống nhất dữ liệu nào phục vụ danh tính, dữ liệu nào phải đọc từ nguồn nghiệp vụ khi quyết định truy cập.

Việc xóa một tài khoản trong Keycloak cũng không tự quyết định phải xóa mọi giao dịch của ứng dụng. Vòng đời hồ sơ, ẩn danh hóa và lưu vết nghiệp vụ cần một quy trình phối hợp riêng theo yêu cầu thực tế của hệ thống.

## 6. Phiên SSO, phiên ứng dụng và token là các trạng thái khác nhau

Keycloak có phiên đăng nhập SSO. Một ứng dụng có thể có cookie và phiên cục bộ riêng. Access token đã phát hành lại có thời hạn và quy tắc kiểm tra của nó. Hành động trên một trạng thái không bảo đảm các trạng thái còn lại lập tức biến mất.

Keycloak hỗ trợ quản trị phiên và các cơ chế truyền logout tới client theo cấu hình. Ứng dụng phải tích hợp và xử lý cơ chế tương ứng nếu muốn phiên cục bộ kết thúc cùng SSO. [Keycloak Server Administration — Managing user sessions](https://www.keycloak.org/docs/latest/server_admin/#_user-session-management).

Xét tình huống quản trị viên khóa tài khoản An lúc 10:00. Một API chỉ xác minh JWT cục bộ không tự biết thay đổi vừa xảy ra trên máy chủ danh tính. Nếu token vẫn hợp lệ theo các điều kiện mà API kiểm tra, yêu cầu có thể vẫn được chấp nhận trong một khoảng thời gian.

Hệ thống cần định nghĩa rõ yêu cầu thu hồi: thời gian chấp nhận độ trễ, vòng đời token, việc kiểm tra trạng thái trực tuyến hoặc cơ chế thu hồi bổ sung nếu sử dụng. Không nên mô tả thao tác “logout” như cam kết mọi bản sao token ở mọi dịch vụ đều vô hiệu ngay lập tức.

Một ca kiểm thử phối hợp hữu ích là đăng nhập hai ứng dụng, thực hiện logout, rồi kiểm tra riêng phiên SSO, từng phiên ứng dụng và khả năng gọi API bằng token cũ. Kết quả mong đợi phải được ghi trước theo thiết kế đã chọn.

## 7. Các vấn đề ứng dụng vẫn phải giải quyết

Keycloak không xử lý thay ứng dụng những hành vi như truy vấn cơ sở dữ liệu an toàn, kiểm tra dữ liệu đầu vào, ngăn XSS, bảo vệ thao tác dùng cookie khỏi CSRF hoặc kiểm soát upload. Những vấn đề này nằm trên đường xử lý dữ liệu của ứng dụng.

Tương tự, giới hạn thử đăng nhập tại dịch vụ danh tính không thay thế giới hạn lạm dụng một API gửi email hoặc xuất báo cáo. Đó là các tài nguyên, chi phí và mô hình tấn công khác nhau.

Trong tích hợp đăng nhập, hai đội cần thống nhất callback, redirect URI, issuer, audience, loại client và cách bảo vệ thông tin xác thực của client. Secret chỉ có ý nghĩa bảo mật ở nơi có khả năng giữ kín nó; đóng gói một secret vào mã phân phối cho trình duyệt không tạo ra khả năng đó.

## 8. Phối hợp vận hành và xác định lỗi

| Tình huống | Trách nhiệm điều tra chính |
|---|---|
| Tài khoản không vượt qua bước xác thực | Kiểm tra luồng, trạng thái tài khoản và nguồn xác thực ở phía danh tính |
| Keycloak trả kết quả nhưng callback ứng dụng lỗi | Kiểm tra đồng thời cấu hình client và phần xử lý giao thức của ứng dụng |
| API từ chối token | So sánh token được gửi, issuer/audience mà API tin cậy, thời gian và khóa xác minh |
| Người dùng sửa nhầm dữ liệu tổ chức khác | Kiểm tra điểm thực thi quyền và cách truy vấn dữ liệu theo tổ chức |
| Đăng nhập thành công nhưng không có lịch sử sửa khóa học | Kiểm tra nhật ký nghiệp vụ; sự kiện đăng nhập không thay thế sự kiện thay đổi dữ liệu |

Đội vận hành cần biết Keycloak ngừng đáp ứng ảnh hưởng đến đăng nhập mới, refresh token và các quyết định quyền trực tuyến ra sao. Một API kiểm tra JWT cục bộ có thể tiếp tục phục vụ một số yêu cầu bằng token hợp lệ và khóa đã có; điều đó không bảo đảm mọi chức năng ứng dụng vẫn hoạt động.

Ranh giới trách nhiệm nên được ghi bằng hành vi có thể kiểm tra: ai cấp danh tính, ai xác minh thông điệp, ai quyết định quyền và ai chặn yêu cầu khi bị từ chối. Khi bốn việc này có chủ sở hữu rõ ràng, Keycloak và ứng dụng mới phối hợp thành một cơ chế bảo vệ hoàn chỉnh cho từng chức năng.
