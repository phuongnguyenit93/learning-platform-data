# Tạo, tìm kiếm, cập nhật và vô hiệu hóa người dùng

Quản lý người dùng trong Keycloak là quản lý một phần vòng đời danh tính: tiếp nhận tài khoản, tìm đúng chủ thể, thay đổi dữ liệu và ngừng khả năng sử dụng khi cần. Các thao tác tưởng như đơn giản có thể ảnh hưởng đăng nhập, khôi phục tài khoản, đồng bộ nguồn bên ngoài và quyền truy cập những ứng dụng đang giữ token.

Bài học trình bày quy trình qua Admin Console và hình thức tương ứng của Admin REST API. Nội dung áp dụng cho mọi ứng dụng sử dụng Keycloak, không phụ thuộc ngôn ngữ hay framework.

## 1. Xác định realm và nguồn dữ liệu trước tiên

Người dùng được quản lý trong ngữ cảnh realm. Trước khi thao tác, cần xác định:

- Realm nào chứa tài khoản?
- Tài khoản được lưu cục bộ hay liên kết với nguồn như LDAP?
- Ai có quyền tạo, xem, sửa hoặc vô hiệu hóa tài khoản đó?
- Thuộc tính nào do Keycloak quản lý, thuộc tính nào do nguồn khác quyết định?
- Khi ngừng tài khoản, những ứng dụng và phiên nào cần bị ảnh hưởng?

Ví dụ của bài dùng realm `workforce-lab` và một tài khoản giả:

```text
Username: learner01
Tên: Minh
Họ: Nguyen
Email: learner01@lab-mail.example
Mục đích: người dùng thử nghiệm của bài lab
```

Thay email bằng một hộp thư lab thực sự kiểm soát nếu sẽ gửi thư. Không dùng mật khẩu hoặc dữ liệu cá nhân thật để kiểm tra thao tác hàng loạt.

## 2. Phân biệt các định danh của người dùng

| Giá trị | Vai trò | Điều không nên giả định |
| --- | --- | --- |
| User ID trong Admin API | Xác định đối tượng để quản trị | Không tự phân tích cấu trúc hoặc coi nó luôn là UUID |
| Username | Định danh đăng nhập theo chính sách realm | Không coi là bất biến trong mọi cấu hình |
| Email | Liên lạc, đăng nhập hoặc khôi phục theo cấu hình | Không mặc định duy nhất hoặc đã xác minh |
| Tên hiển thị | Giúp con người nhận diện tài khoản | Không dùng như khóa tra cứu đáng tin cậy duy nhất |
| `(iss, sub)` trong token | Định danh chủ thể theo issuer và hợp đồng token | Không tự thay bằng email hoặc username |

Đối tượng quản trị và chủ thể trong token có quan hệ theo cấu hình Keycloak, nhưng hệ thống tích hợp không nên mặc định mọi giá trị có thể thay thế cho nhau. Một số cơ chế ánh xạ có thể làm cách biểu diễn chủ thể khác với ID mà công cụ quản trị đang dùng.

Sau khi tìm được đúng tài khoản, giữ User ID để gọi các thao tác tiếp theo. Không liên tục tìm bằng một email có thể thay đổi rồi cập nhật kết quả đầu tiên.

Nếu xóa user rồi tạo lại cùng username, đó có thể là một đối tượng danh tính mới. Ứng dụng không nên tự kế thừa mọi dữ liệu và quyền cũ chỉ vì tên đăng nhập giống nhau.

## 3. Quyền quản trị phải phù hợp với thao tác

Quyền xem danh sách, tìm kiếm và sửa user không nhất thiết giống nhau. Những role quản trị như `query-users`, `view-users` hoặc `manage-users` có phạm vi và quan hệ cần được kiểm tra theo phiên bản và mô hình quản trị đang dùng.

Không cấp toàn quyền quản trị realm hoặc nền tảng chỉ để một công cụ có thể tìm một tài khoản. Ngược lại, không suy rằng một role có tên liên quan người dùng chỉ cho phép thay đúng một trường dữ liệu.

Với công cụ tự động:

- Dùng danh tính riêng cho tác vụ.
- Cấp quyền trong realm đích theo nhu cầu.
- Bảo vệ credential và token quản trị.
- Có khả năng truy vết công cụ nào thực hiện thay đổi.

Danh sách trả về có thể chịu giới hạn quyền. Không thấy user trong kết quả chưa đủ để kết luận tài khoản không tồn tại.

## 4. Tạo người dùng qua Admin Console

### 4.1. Các bước cơ bản

1. Đăng nhập Admin Console bằng tài khoản được cấp quyền.
2. Chọn realm `workforce-lab`.
3. Mở chức năng quản lý người dùng.
4. Chọn tạo user.
5. Nhập username và những thuộc tính bắt buộc của user profile.
6. Đặt trạng thái bật hoặc tắt theo giai đoạn tiếp nhận tài khoản.
7. Lưu rồi mở lại chi tiết user để xác nhận.

Không tạo người dùng ứng dụng trong `master` chỉ vì giao diện đang mở ở realm đó. Kiểm tra bộ chọn realm trước khi lưu.

### 4.2. Đang bật không đồng nghĩa đã sẵn sàng đăng nhập

Một user có `enabled = true` vẫn có thể chưa đăng nhập được vì:

- Chưa có credential phù hợp.
- Có required action cần hoàn thành.
- Dữ liệu hồ sơ bắt buộc còn thiếu.
- Chính sách đăng nhập hoặc nguồn danh tính không cho phép.
- Bị cơ chế bảo vệ tạm thời chặn sau các lần thử sai.

Sau khi tạo, chọn cách thiết lập credential: đặt mật khẩu tạm, gửi hành động để người dùng thiết lập hoặc dùng nguồn xác thực liên kết theo quy trình của tổ chức.

Không đánh dấu email đã xác minh chỉ để làm cho tài khoản có vẻ hoàn tất. Trạng thái đó cần có bằng chứng hoặc nguồn tin cậy tương ứng.

### 4.3. Thêm role và group theo nhiệm vụ riêng

Tạo user không mặc nhiên có nghĩa cấp quyền nghiệp vụ. Nếu quy trình có group hoặc role, thực hiện bằng một bước rõ ràng và kiểm tra quyền được kế thừa.

Không gán role quản trị để giải quyết lỗi đăng nhập thông thường. Một tài khoản có credential chưa đúng sẽ không được sửa đúng nguyên nhân bằng cách cấp thêm đặc quyền.

## 5. Tạo người dùng qua Admin REST API

Đường dẫn quản trị có dạng:

```text
POST /admin/realms/{realm}/users
```

Một request minh họa:

```http
POST /admin/realms/workforce-lab/users HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{
  "username": "learner01",
  "enabled": true,
  "firstName": "Minh",
  "lastName": "Nguyen",
  "email": "learner01@lab-mail.example",
  "emailVerified": false
}
```

Đây là hình thức giao tiếp để đọc hiểu, không chứa credential có thể dùng thật. Những trường bắt buộc phụ thuộc chính sách user profile và realm.

Khi tạo thành công, API thường trả `201 Created` cùng header `Location` chứa địa chỉ đối tượng mới. Công cụ nên thu nhận và giữ User ID từ phản hồi hợp lệ thay vì ngay lập tức tìm mơ hồ bằng tên hiển thị.

### 5.1. Xử lý xung đột

Nếu username hoặc một thuộc tính có ràng buộc duy nhất bị trùng, yêu cầu có thể bị từ chối. Không coi mọi lỗi xung đột là bằng chứng rằng tài khoản hiện có thuộc về đúng người đang tiếp nhận.

Cách xử lý hợp lý:

1. Đọc mã HTTP và thông báo lỗi được phép xử lý.
2. Tra cứu đúng phạm vi bằng các định danh đã biết.
3. Đối chiếu nguồn tiếp nhận và chính sách của tổ chức.
4. Chỉ cập nhật khi đã xác nhận đúng chủ thể.

Không dùng quy tắc “tạo lỗi thì cập nhật tài khoản đầu tiên có cùng email”. Email trùng hoặc dữ liệu nguồn không chính xác có thể làm thao tác tác động sang người khác.

### 5.2. Credential không phải một trường hồ sơ thông thường

Đặt lại mật khẩu và gửi hành động tài khoản có các thao tác quản trị riêng được hỗ trợ. Không thiết kế mã tích hợp lấy password ra như một trường dữ liệu của user.

Nếu cần đặt một mật khẩu tạm bằng API, bảo vệ request và log như đang xử lý secret. Với quy trình phù hợp, có thể để người dùng tự thiết lập qua hành động có thời hạn, khi SMTP và các kiểm soát liên quan đã được chuẩn bị.

## 6. Tìm kiếm đúng đối tượng

### 6.1. Tìm trong Admin Console

Chọn realm rồi tìm theo username, email hoặc điều kiện mà giao diện hỗ trợ. Mở chi tiết và đối chiếu thêm thông tin trước khi thay đổi.

Tên hiển thị hoặc email gần giống nhau không đủ cho thao tác nhạy cảm. Đặc biệt, cần cẩn thận với ký tự nhìn giống nhau, khoảng trắng hoặc dữ liệu được đồng bộ từ nhiều nguồn.

### 6.2. Tìm theo username bằng API

Ví dụ:

```http
GET /admin/realms/workforce-lab/users?username=learner01&exact=true&first=0&max=20 HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-access-token>
```

Tham số phải được URL encode đúng. `exact=true` giúp yêu cầu đối sánh chính xác theo khả năng endpoint, nhưng vẫn cần hiểu quy tắc chuẩn hóa hoặc đối sánh của nguồn dữ liệu đang dùng.

Một kết quả tìm kiếm thường là một danh sách, không phải một đối tượng duy nhất. Công cụ phải kiểm tra số lượng và danh tính kết quả thay vì lấy phần tử đầu tiên theo thói quen.

Nếu đã biết User ID, đọc trực tiếp:

```http
GET /admin/realms/workforce-lab/users/<user-id> HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-access-token>
```

User ID cần được xử lý như một định danh opaque và được đưa vào đường dẫn bằng cách encode phù hợp.

### 6.3. Phân trang và sự thay đổi dữ liệu

Khi duyệt nhiều tài khoản, dùng các tham số phân trang theo endpoint được hỗ trợ, chẳng hạn `first` và `max`. Không mặc định một lần gọi trả toàn bộ người dùng.

Danh sách có thể thay đổi trong khi đang phân trang. Một tiến trình quản trị hàng loạt nên:

- Đối soát theo User ID.
- Có cách tránh xử lý trùng.
- Nhận biết dữ liệu đã thay đổi hoặc tài khoản không còn tồn tại.
- Không coi các trang đọc ở nhiều thời điểm là một snapshot bất biến nếu endpoint không cung cấp bảo đảm đó.

Tìm kiếm trong nguồn liên kết cũng có thể có đặc điểm khác tài khoản cục bộ. Giới hạn quyền hoặc khả năng tìm kiếm của provider phải được đưa vào chẩn đoán.

## 7. Cập nhật dữ liệu người dùng

### 7.1. Cập nhật qua giao diện

1. Chọn đúng realm và user.
2. Đối chiếu User ID hoặc các dấu hiệu định danh đã được quy trình chấp nhận.
3. Xem nguồn quản lý của thuộc tính cần sửa.
4. Thay đúng những trường thuộc phạm vi công việc.
5. Lưu và đọc lại chi tiết.
6. Kiểm tra hành vi liên quan nếu thay đổi tác động đăng nhập hoặc khôi phục.

Ví dụ, đổi họ tên có thể chủ yếu ảnh hưởng hiển thị. Đổi email có thể tác động đăng nhập, xác minh hoặc gửi hành động. Đổi username có thể ảnh hưởng các hệ thống đang phụ thuộc nó.

### 7.2. Cập nhật qua API

Endpoint đối tượng có dạng:

```text
PUT /admin/realms/{realm}/users/{user-id}
```

Một phần biểu diễn cập nhật có thể gồm:

```json
{
  "firstName": "Minh An",
  "lastName": "Nguyen"
}
```

Cần dùng API theo hợp đồng của phiên bản đang triển khai. Không tự coi `PUT` là một JSON Patch tùy ý hoặc giả định mọi trường vắng mặt đều được xử lý giống nhau trong mọi loại dữ liệu.

Đối với automation:

- Đọc trạng thái hiện tại cần thiết trước khi thay đổi.
- Chỉ đưa các trường được phép sửa vào logic cập nhật.
- Giữ các dữ liệu liên quan theo quy tắc của API và user profile.
- Đọc lại sau khi cập nhật.
- Kiểm tra và xử lý thay đổi đồng thời theo khả năng của hệ thống.

Không lấy một bản user representation đã cũ, sửa một trường rồi gửi lại toàn bộ để ghi đè mà không xem có dữ liệu nào khác vừa thay đổi.

### 7.3. Thuộc tính tùy chỉnh phải đi cùng user profile

Nếu cần thêm mã nhân viên hoặc thuộc tính tổ chức, xác định trước schema, kiểu dữ liệu, kiểm tra hợp lệ và ai được sửa.

Tùy cấu hình, một thuộc tính không được quản lý hoặc không được khai báo có thể không được chấp nhận hoặc không xuất hiện như người học mong muốn. Không thêm dữ liệu vào `attributes` rồi mặc định giao diện, token và nguồn liên kết sẽ tự sử dụng đúng.

Đưa thuộc tính vào token cần mapper và phạm vi phát hành phù hợp. Dữ liệu có trong hồ sơ không đồng nghĩa mọi client phải nhận dữ liệu đó.

## 8. Khi người dùng đến từ LDAP hoặc nguồn liên kết

Tài khoản liên kết có thể có trường chỉ đọc hoặc có dữ liệu được đồng bộ theo một chiều nhất định. Việc sửa trong Admin Console có thể bị từ chối, được chuyển tới nguồn ngoài hoặc bị lần đồng bộ sau thay thế, tùy provider và cấu hình.

Trước khi sửa:

```text
Thuộc tính này do nguồn nào quyết định?
Keycloak có được phép ghi ngược không?
Nếu sửa cục bộ, lần đồng bộ sau sẽ làm gì?
Trạng thái enabled ở Keycloak và trạng thái nguồn ngoài liên hệ thế nào?
```

Không dùng thao tác thủ công lặp lại để chống lại một nguồn đồng bộ đang được thiết kế làm nguồn chuẩn. Cần sửa dữ liệu hoặc chính sách ở đúng nơi sở hữu nó.

Tương tự, ngừng một tài khoản doanh nghiệp có thể cần tác động cả Keycloak và nguồn danh tính bên ngoài. Thực hiện theo quy trình được tổ chức lựa chọn và kiểm tra các đường đăng nhập liên quan.

## 9. Vô hiệu hóa khác với xóa và khóa tạm

| Trạng thái hoặc thao tác | Ý nghĩa | Điều cần lưu ý |
| --- | --- | --- |
| `enabled = false` | User bị vô hiệu hóa theo trạng thái tài khoản | Đối tượng và dữ liệu vẫn còn để quản trị |
| Khóa tạm do bảo vệ brute force | Chính sách ngăn tiếp tục thử trong điều kiện cụ thể | Không đồng nghĩa đã đổi trường enabled |
| Required action | Cần hoàn tất bước như đổi mật khẩu | Không nhất thiết là tài khoản bị vô hiệu hóa |
| Xóa user | Loại bỏ đối tượng theo thao tác xóa | Có thể ảnh hưởng liên kết dữ liệu và khó phục hồi |
| Kết thúc phiên | Hủy trạng thái phiên theo phạm vi hỗ trợ | Không tự thay thế trạng thái enabled hoặc mọi kiểm tra token ở API |

Khi một user không đăng nhập được, hãy xác định trạng thái thật trước khi sửa. Bật lại `enabled` không nhất thiết giải quyết khóa tạm hoặc required action, và có thể làm ngược ý định ngừng tài khoản.

## 10. Quy trình vô hiệu hóa người dùng

### 10.1. Qua Admin Console

1. Xác định đúng realm, user và lý do ngừng tài khoản.
2. Tắt trạng thái enabled của user.
3. Lưu và đọc lại để xác nhận.
4. Xử lý các phiên đang tồn tại theo yêu cầu thu hồi truy cập.
5. Kiểm tra các đường truy cập quan trọng.
6. Ghi nhận tác vụ và thời điểm theo quy trình vận hành.

Thực hành bằng user lab, giữ nguyên các tài khoản đang phục vụ khả năng quản trị và phục hồi môi trường.

### 10.2. Qua Admin REST API

Hình thức cập nhật trạng thái thường dùng:

```http
PUT /admin/realms/workforce-lab/users/<user-id> HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{
  "enabled": false
}
```

Sau đó đọc lại chính User ID và xác nhận `enabled` là `false`. Đồng thời xử lý các kiểm tra hồ sơ hoặc provider theo phản hồi thực tế của phiên bản đang dùng.

Nếu quy trình cần kết thúc các phiên của user, Keycloak có thao tác quản trị dạng:

```http
POST /admin/realms/workforce-lab/users/<user-id>/logout HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-access-token>
```

Tác động đến ứng dụng phụ thuộc các phiên liên quan và cơ chế logout đã được cấu hình. Cần kiểm tra cả client có backchannel logout, phiên ứng dụng riêng và những loại phiên hoặc token offline nếu có trong kiến trúc.

### 10.3. Vô hiệu hóa không bảo đảm API dừng ngay mọi token cũ

Một API xác minh JWT cục bộ có thể vẫn chấp nhận access token còn hiệu lực nếu nó chưa có cách nhận hoặc truy vấn trạng thái ngừng tài khoản.

```mermaid
flowchart TB
    Disable[Vô hiệu hóa user trong Keycloak]
    NewLogin[Đăng nhập hoặc lấy token theo các kiểm tra trạng thái của Keycloak]
    Existing[Access token đã cấp]
    LocalAPI[API xác minh JWT cục bộ]
    Policy[Thời hạn và cơ chế thu hồi mà API thực thi]
    Disable --> NewLogin
    Existing --> LocalAPI
    Policy --> LocalAPI
```

Vì vậy, một yêu cầu như “chặn toàn bộ truy cập trong hai phút” cần thiết kế cụ thể: thời hạn token, cách kiểm tra trạng thái, cache introspection nếu sử dụng và chính sách tại tài nguyên. Không chỉ dựa vào một ô trạng thái trong giao diện.

Refresh, introspection và các luồng khác cũng cần được kiểm chứng với cấu hình thực tế. Đừng suy rằng tất cả đường đi có cùng thời điểm quan sát thay đổi.

## 11. Bật lại tài khoản cần xem xét điều kiện

Có thể bật lại user bằng quy trình được cho phép, nhưng cần biết lý do bị vô hiệu hóa trước đó. Một tài khoản ngừng do nghỉ việc khác với một user lab được tắt để thử nghiệm.

Khi khôi phục quyền sử dụng:

- Kiểm tra chủ sở hữu và căn cứ kích hoạt lại.
- Xem credential có cần thay hoặc thu hồi không.
- Kiểm tra group, role và quyền gián tiếp còn phù hợp không.
- Đồng bộ trạng thái nguồn liên kết nếu có.
- Thử một lần đăng nhập mới và xác nhận đúng phạm vi truy cập.

Bật lại `enabled` không có nghĩa khôi phục nguyên trạng mọi phiên cũ, và cũng không bảo đảm quyền được giữ lại từ trước vẫn còn phù hợp với nhiệm vụ hiện tại.

## 12. Xử lý lỗi và thao tác lặp lại

| Tình huống | Hướng xử lý |
| --- | --- |
| `401` từ Admin API | Kiểm tra credential hoặc token quản trị và hiệu lực của nó |
| `403` | Kiểm tra phạm vi quyền, realm và giới hạn quản trị |
| Không tìm thấy user | Kiểm tra realm, ID, quyền nhìn thấy và thay đổi đồng thời |
| Xung đột khi tạo hoặc sửa | Đối chiếu định danh và ràng buộc dữ liệu; không tự chuyển sang user khác |
| Thuộc tính bị từ chối | Xem user profile, validation và nguồn quản lý |
| Timeout khi tạo user | Kiểm tra kết quả thực tế trước khi tạo lại để tránh trùng |
| Cập nhật xong dữ liệu quay về giá trị cũ | Kiểm tra đồng bộ nguồn ngoài hoặc tác vụ khác ghi đè |

Một timeout không chứng minh server chưa thực hiện thao tác. Automation cần đối soát theo định danh nguồn và User ID trước khi retry.

Đối với tác vụ nhiều user, có báo cáo từng đối tượng đã thành công, thất bại hoặc cần đối chiếu. Không đánh dấu cả đợt thành công chỉ vì request cuối cùng không lỗi.

## 13. Nhật ký và bảo vệ dữ liệu cá nhân

Admin events và hệ thống quan sát có thể hỗ trợ xác định ai tạo, sửa hoặc ngừng một tài khoản. Cần cấu hình việc ghi nhận phù hợp; không giả định mọi sự kiện đã tự được lưu với thời hạn mong muốn.

Thông tin hữu ích gồm:

```text
Chủ thể hoặc công cụ thực hiện
Realm và User ID đích
Loại thao tác
Thời điểm
Kết quả và mã truy vết
Lý do nghiệp vụ nếu hệ thống quản trị cần
```

Không ghi password, token quản trị, cookie hoặc toàn bộ dữ liệu hồ sơ một cách không cần thiết. Nếu lưu chi tiết representation để điều tra, phải xét quyền truy cập, thời hạn lưu và dữ liệu cá nhân nằm trong đó.

Các báo cáo xuất danh sách user cũng là dữ liệu cần bảo vệ. Quyền đọc nhiều tài khoản có thể nhạy cảm ngay cả khi không cho phép sửa.

## 14. Bài thực hành và tiêu chí hoàn thành

Trên realm lab:

1. Tạo `learner01` và ghi nhận User ID.
2. Đọc lại user bằng ID và bằng tìm kiếm chính xác.
3. Cập nhật tên hiển thị theo trường được phép.
4. Đọc lại để xác nhận đúng user, các dữ liệu liên quan không bị thay ngoài ý định.
5. Hoàn tất thiết lập credential và thử một lần đăng nhập.
6. Vô hiệu hóa user rồi xác nhận trạng thái.
7. Kiểm tra lần đăng nhập mới, refresh và API theo kiến trúc đang có.
8. Xử lý phiên nếu mục tiêu thu hồi yêu cầu.
9. Bật lại chỉ khi đó là bước đã định của lab, rồi kiểm tra quyền hiện tại.

| Hạng mục | Bằng chứng đạt |
| --- | --- |
| Tạo | Có User ID và dữ liệu đúng trong realm lab |
| Tìm kiếm | Đối chiếu đúng đối tượng, xử lý kết quả danh sách |
| Cập nhật | Đọc lại đúng thay đổi và không nhầm chủ thể |
| Credential | User hoàn tất được luồng xác thực theo kế hoạch |
| Vô hiệu hóa | Trạng thái được lưu và hành vi mới bị giới hạn đúng chính sách |
| Phiên và token | Hiểu đường nào ngừng ngay, đường nào theo thời hạn hoặc cơ chế thu hồi |
| Truy vết | Có thông tin thao tác cần thiết mà không làm lộ secret |

Quản lý user hiệu quả bắt đầu từ việc tìm đúng người trong đúng realm và đúng nguồn dữ liệu. Khi tạo, cập nhật và vô hiệu hóa được thực hiện như những bước có thể đối soát, vòng đời danh tính sẽ gắn với hành vi truy cập thực tế của các ứng dụng thay vì chỉ phản ánh trạng thái của một bản ghi quản trị.