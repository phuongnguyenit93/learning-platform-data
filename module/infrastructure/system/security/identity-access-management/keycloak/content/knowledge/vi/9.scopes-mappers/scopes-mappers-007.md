# Claims trong access token, ID token và userinfo

Trong một lần đăng nhập OIDC qua Keycloak, ứng dụng có thể nhận ID token, access token và sau đó gọi UserInfo. Cả ba có thể chứa thông tin về cùng một chủ thể, nhưng phục vụ các bên nhận và mục đích khác nhau. Chúng không phải ba bản sao có thể thay thế cho nhau.

**ID token** giúp OIDC client xác nhận kết quả xác thực người dùng. **Access token** được gửi tới tài nguyên để yêu cầu truy cập theo hợp đồng của tài nguyên đó. **UserInfo** là endpoint trả thông tin về chủ thể theo access token, scope và cấu hình tương ứng.

Bài học thuộc chương **Scopes và mappers**, tập trung vào cách thiết kế và kiểm tra claim trong Keycloak. Nội dung áp dụng cho ứng dụng web, SPA, mobile và API ở nhiều nền tảng, không phụ thuộc ngôn ngữ hay framework bảo mật.

## 1. Bản đồ trách nhiệm

| Thành phần | Bên sử dụng chính | Mục đích | Điều không nên làm |
|---|---|---|---|
| ID token | OIDC client đã thực hiện đăng nhập | Xác nhận kết quả xác thực và thông tin chủ thể cho client | Gửi thay access token để gọi API |
| Access token | API/resource server được nhắm tới | Làm bằng chứng cho yêu cầu truy cập tài nguyên | Coi mọi token đọc được là bằng chứng đăng nhập hợp lệ cho mọi client |
| UserInfo response | Client được phép lấy thông tin | Cung cấp dữ liệu hồ sơ theo hợp đồng | Coi là token cấp quyền hoặc cơ chế gia hạn phiên |

Refresh token có nhiệm vụ khác: xin token mới theo luồng được cấp phép. Không sử dụng refresh token làm hồ sơ người dùng hoặc gửi nó cho API nghiệp vụ.

## 2. Ba thành phần xuất hiện ở đâu trong luồng?

Ví dụ ứng dụng `learning-web` dùng Authorization Code với PKCE và phương thức xác thực client phù hợp:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as OIDC client
    participant K as Keycloak
    participant A as Course API
    U->>C: Bắt đầu đăng nhập
    C->>K: Yêu cầu xác thực OIDC
    K-->>C: Authorization code qua callback
    C->>K: Đổi code theo giao thức
    K-->>C: ID token và access token theo yêu cầu/cấu hình
    C->>C: Xác minh ID token và kết quả giao dịch
    C->>K: Gọi UserInfo bằng access token nếu cần
    K-->>C: Thông tin chủ thể được phép trả
    C->>A: Gọi API bằng access token
    A->>A: Xác minh token và kiểm tra quyền tài nguyên
```

Không phải mọi luồng đều có ID token. Ví dụ, client credentials thường phục vụ danh tính máy và không phải một lần xác thực người dùng theo cùng mô hình. Không ép một token máy thành bằng chứng một con người vừa đăng nhập.

## 3. Claim là dữ liệu có ngữ cảnh

Claim là một thông tin được biểu diễn trong token hoặc phản hồi giao thức. Có thể chia thành các nhóm:

| Nhóm | Ví dụ | Mục đích |
|---|---|---|
| Định danh và phát hành | `iss`, `sub`, `aud` | Ai phát, đại diện ai, dành cho ai |
| Thời gian và giao dịch | `iat`, `exp`, `nonce`, `auth_time` tùy loại token | Giới hạn hiệu lực và ràng buộc xác thực |
| Hồ sơ | `name`, `given_name`, `email` | Thông tin người dùng theo cấu hình |
| Quyền hoặc ngữ cảnh truy cập | Role, `scope`, permission theo hợp đồng | Đầu vào cho quyết định quyền |
| Thuộc tính tùy chỉnh | `preferred_language`, thông tin tổ chức | Yêu cầu riêng của hệ thống |

Không phải mọi claim đều bắt buộc có ở cả ba đích. Ý nghĩa của một claim còn phụ thuộc loại token, nguồn dữ liệu và chính sách phát hành.

## 4. ID token: bằng chứng xác thực dành cho OIDC client

### 4.1. Bên nhận là client đăng nhập

ID token có audience tương ứng với OIDC client theo quy tắc của giao thức. Ví dụ, một token dành cho `learning-web` không tự trở thành token truy cập hợp lệ của `course-api`.

Một phần payload minh họa:

```json
{
  "iss": "https://sso.example.com/realms/learning",
  "sub": "opaque-subject-for-this-client",
  "aud": "learning-web",
  "iat": 1800000000,
  "exp": 1800000300,
  "auth_time": 1799999970,
  "nonce": "nonce-bound-to-the-login-request",
  "name": "Nguyễn An",
  "email": "an@example.com"
}
```

Các số thời gian và giá trị trên chỉ để minh họa cấu trúc. Không phải ID token nào cũng có toàn bộ claim tùy chọn trong ví dụ.

### 4.2. Xác minh trước khi sử dụng

Client cần dùng thư viện OIDC phù hợp để kiểm tra:

- Chữ ký và thuật toán theo cấu hình tin cậy.
- Issuer mong đợi.
- Audience của chính client và các quy tắc liên quan khi có nhiều audience.
- Thời hạn, cùng độ lệch đồng hồ trong giới hạn được cấu hình.
- `nonce` khớp với giao dịch khi được dùng trong yêu cầu.
- Các điều kiện bổ sung của luồng, như yêu cầu về thời điểm xác thực nếu có.

Không chỉ giải mã payload rồi lấy `sub` để tạo phiên. Một JWT do hệ thống khác phát hoặc dành cho client khác có thể có các field trông giống nhau.

### 4.3. Claim hồ sơ là phần được cấu hình thêm

`name` hoặc `email` có thể xuất hiện khi scope và mapper phát dữ liệu vào ID token. Không mặc định mọi thuộc tính người dùng đều có ở đây.

ID token giúp client hiểu kết quả đăng nhập. Nếu API cần quyền `course.edit`, API vẫn phải nhận access token phù hợp và kiểm tra quyền theo hợp đồng của mình.

## 5. Access token: bằng chứng truy cập dành cho tài nguyên

### 5.1. API là bên xác minh chính

Access token được gửi tới API qua cơ chế bearer hoặc cơ chế tương ứng của triển khai. API phải xác minh token trước khi tin claim.

Một phần payload minh họa với mapper OIDC thường gặp:

```json
{
  "iss": "https://sso.example.com/realms/learning",
  "sub": "opaque-subject-for-this-client",
  "aud": "course-api",
  "azp": "learning-web",
  "iat": 1800000000,
  "exp": 1800000300,
  "scope": "openid profile email",
  "resource_access": {
    "course-api": {
      "roles": ["course.read", "course.edit"]
    }
  },
  "preferred_language": "vi"
}
```

Đây không phải hợp đồng bắt buộc cho mọi client. Claim và cấu trúc role phụ thuộc scope, mapper, phạm vi role và chế độ token đã cấu hình.

### 5.2. Audience và client khởi tạo không phải một khái niệm

Trong ví dụ:

```text
azp: learning-web
  → thông tin về client liên quan đến việc yêu cầu token

aud: course-api
  → tài nguyên dự kiến dùng token
```

API không nên chỉ thấy role `course.edit` rồi bỏ qua audience. Một token có cùng chuỗi role nhưng không dành cho API đó phải được xử lý theo chính sách xác minh đúng.

Audience có thể là chuỗi hoặc danh sách theo token. Cách kiểm tra phải xử lý đúng dạng mà hợp đồng cho phép.

### 5.3. Role không phải toàn bộ quyền tài nguyên

Token có thể cho biết chủ thể mang role chỉnh sửa, nhưng API còn cần kiểm tra:

- Khóa học thuộc tenant nào.
- Chủ thể có quan hệ với tài nguyên không.
- Trạng thái tài nguyên có cho phép sửa không.
- Có điều kiện xác thực hoặc phê duyệt bổ sung không.

Access token là đầu vào của quyết định quyền, không tự thực thi kiểm soát truy cập trong mọi API.

### 5.4. Không phải mọi access token đều cần nhiều dữ liệu hồ sơ

API có thể chỉ cần `sub`, audience và quyền liên quan. Email, họ tên, toàn bộ group hoặc thông tin tổ chức chi tiết có thể không cần thiết.

Dữ liệu càng nhiều thì token càng lớn và càng nhiều hệ thống nhận được bản sao hồ sơ. Chỉ phát các claim API thực sự sử dụng.

OAuth nói chung không yêu cầu mọi access token có thể được client giải mã như JWT. Keycloak thường phát JWT trong cấu hình quen thuộc, nhưng client nên sử dụng token theo hợp đồng giao thức, không xây phụ thuộc tùy tiện vào mọi claim nội bộ.

## 6. UserInfo: lấy thông tin chủ thể qua endpoint

### 6.1. Dùng access token để gọi

Với realm `learning`, URL thường có dạng sau, tùy hostname và context path của triển khai:

```http
GET /realms/learning/protocol/openid-connect/userinfo HTTP/1.1
Host: sso.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

Token và scope phải phù hợp với việc truy cập UserInfo, trong đó ngữ cảnh `openid` là yếu tố cần kiểm tra khi dùng OIDC. ID token không phải vật thay thế cho access token trong header này.

Một phản hồi minh họa:

```json
{
  "sub": "opaque-subject-for-this-client",
  "name": "Nguyễn An",
  "preferred_username": "an",
  "email": "an@example.com",
  "email_verified": true,
  "preferred_language": "vi"
}
```

Dữ liệu thực tế phụ thuộc mapper, scope, giá trị nguồn và quyền. Không mặc định UserInfo trả toàn bộ thuộc tính trong Admin API.

### 6.2. Phải đối chiếu subject

Khi client dùng UserInfo cùng kết quả đăng nhập OIDC, `sub` trong UserInfo phải khớp với subject trong ID token của giao dịch/ngữ cảnh tương ứng trước khi dùng dữ liệu hồ sơ.

Không ghép hai kết quả chỉ vì email giống nhau. Đối chiếu subject giúp tránh gắn thông tin của một chủ thể khác vào phiên hiện tại.

Cũng không mặc định subject luôn giống nhau giữa mọi client hoặc bằng mã người dùng trong Admin API. Cấu hình subject có thể tạo biểu diễn theo client.

### 6.3. Phản hồi JSON không phải một access token mới

UserInfo thường trả dữ liệu qua kênh HTTPS, hoặc có thể dùng dạng phản hồi ký/mã hóa khi được cấu hình và hỗ trợ. Client phải xử lý đúng kiểu phản hồi đã thỏa thuận.

Gọi UserInfo không tự gia hạn access token, không thay thế refresh token và không tự tạo thêm quyền. Đây là thao tác lấy thông tin, không phải một luồng xin phép tài nguyên nghiệp vụ mới.

### 6.4. Có thể giảm dữ liệu phải luôn mang theo

Nếu thông tin chỉ cần khi mở trang hồ sơ, lấy qua UserInfo theo thiết kế có thể hợp lý hơn việc đưa nó vào mọi access token. Tuy nhiên, phải xét thêm độ trễ, tính sẵn sàng, cache và thời điểm dữ liệu được đọc.

UserInfo không phải lời hứa mọi nguồn dữ liệu đều phản ánh tức thì. Provider, cache và mapper có thể ảnh hưởng kết quả; cần kiểm thử cấu hình thực tế.

## 7. Mapper quyết định claim xuất hiện ở đích nào

Một mapper thuộc tính thường có các lựa chọn phát dữ liệu vào access token, ID token và UserInfo theo khả năng của phiên bản.

Ví dụ hợp đồng:

| Claim | Access token | ID token | UserInfo | Lý do |
|---|---|---|---|---|
| `preferred_language` | Chỉ khi API cần | Có thể | Có thể | Phục vụ trải nghiệm ngôn ngữ |
| `organization.department_code` | Có nếu API cần ngữ cảnh | Theo nhu cầu client | Theo chính sách hồ sơ | Thông tin tổ chức có kiểm soát |
| Role của `course-api` | Có theo phạm vi và mapper | Không mặc định cần | Không mặc định cần | Phục vụ kiểm tra quyền API |
| Dữ liệu liên hệ chi tiết | Hạn chế | Hạn chế | Chỉ khi cần và được phép | Giảm phát tán dữ liệu |

Bảng là một ví dụ thiết kế, không phải cấu hình mặc định của Keycloak.

### 7.1. Bật một đích không tự bật các đích khác

Nếu mapper chỉ bật access token, việc không thấy claim trong ID token hoặc UserInfo có thể hoàn toàn đúng. Ngược lại, có claim trong UserInfo không chứng minh access token cũng chứa cùng trường.

Khi kiểm thử, ghi rõ đang xem loại phản hồi nào. Không đặt tên biến chung `token` rồi nhầm ID token với access token.

### 7.2. Client scope phải thực sự áp dụng

Mapper trong client scope chỉ đóng góp theo điều kiện scope được áp dụng. Cần kiểm tra:

- Scope đã gắn với đúng client chưa?
- Là default hay optional?
- Optional scope có được yêu cầu không?
- Có điều kiện role ảnh hưởng việc áp dụng không?
- Có mapper riêng hoặc scope khác cùng ghi claim đích không?

### 7.3. Chế độ token đặc thù cần hợp đồng riêng

Nếu dùng lightweight access token hoặc thiết lập liên quan tới introspection, một số dữ liệu có thể được giới hạn hoặc có tùy chọn phát riêng. Kiểm tra tính năng của phiên bản đang chạy thay vì suy ra mọi loại phản hồi có cùng claim.

Introspection cũng không đồng nghĩa UserInfo. Một endpoint giúp kiểm tra trạng thái/metadata token, endpoint kia phục vụ thông tin chủ thể theo hợp đồng OIDC.

## 8. Scope yêu cầu không đồng nghĩa mọi claim luôn có

Yêu cầu:

```text
scope=openid profile email
```

không có nghĩa token chắc chắn chứa mọi trường hồ sơ hoặc mọi địa chỉ email. Kết quả còn phụ thuộc dữ liệu nguồn, mapper, điều kiện áp dụng, consent khi sử dụng và các thiết lập đích.

Ứng dụng cần phân loại claim:

- **Bắt buộc theo giao thức/luồng:** thiếu hoặc không hợp lệ phải làm thất bại xác minh theo quy tắc tương ứng.
- **Bắt buộc theo hợp đồng ứng dụng:** ứng dụng xử lý thiếu dữ liệu theo chính sách được thiết kế.
- **Tùy chọn:** thiếu không làm tự cấp quyền hoặc tạo giá trị nhạy cảm mặc định.

Ví dụ, thiếu `name` có thể chỉ cần dùng cách hiển thị khác. Thiếu thông tin tenant bắt buộc cho một thao tác không nên làm ứng dụng mặc định truy cập mọi tenant.

Tên client scope cũng không nhất thiết xuất hiện trong claim `scope`, vì cấu hình có thể kiểm soát cách biểu diễn tên scope. Phải kiểm tra claim đích của mapper và scope hiệu lực, không chỉ đọc một chuỗi tên.

## 9. Định danh ổn định và dữ liệu có thể thay đổi

### 9.1. Dùng issuer và subject để liên kết danh tính OIDC

Trong ngữ cảnh phù hợp, cặp `iss` và `sub` giúp ứng dụng nhận diện chủ thể theo issuer. Email và username là dữ liệu có thể thay đổi hoặc được tái sử dụng, nên không nên coi là khóa bất biến chỉ vì chúng xuất hiện trong token có chữ ký.

Nếu client dùng UserInfo, issuer được xác định từ cấu hình giao thức tin cậy và kết quả đăng nhập; không mặc định phản hồi JSON UserInfo luôn có field `iss` như ID token.

### 9.2. Subject không phải khóa nghiệp vụ duy nhất của mọi hệ thống

Ứng dụng có thể có mã khách hàng hoặc mã học viên riêng. Cần quản lý quan hệ giữa thực thể nghiệp vụ và danh tính đăng nhập, đặc biệt khi có nhiều IdP, thay realm hoặc đăng ký lại.

Xóa người dùng rồi tạo lại cùng email không tự chứng minh đó là cùng danh tính trước đây. Không tự trả dữ liệu cũ chỉ nhờ một claim email trùng chuỗi.

### 9.3. email_verified có ý nghĩa trong nguồn và chính sách cụ thể

Một cờ xác minh giúp biểu diễn trạng thái theo cơ chế phát hành và nguồn được tin cậy. Nó không thay thế mọi bước liên kết danh tính, đánh giá IdP hoặc xác nhận quan hệ sở hữu tài nguyên.

Không phát cờ này từ một thuộc tính tự sửa rồi tin như bằng chứng đã qua xác minh độc lập.

## 10. Độ mới dữ liệu và token đã phát

Ví dụ:

```text
10:00  ID token và access token được phát với preferred_language = en
10:01  Người dùng đổi ngôn ngữ sang vi
10:02  Ứng dụng vẫn giữ token phát lúc 10:00
10:03  Ứng dụng gọi UserInfo theo thiết kế
10:04  Ứng dụng lấy token mới theo luồng phù hợp
```

Token phát lúc 10:00 không tự đổi thành `vi`. UserInfo có thể phản ánh dữ liệu theo nguồn và mapper tại thời điểm gọi; token mới phản ánh dữ liệu theo lần phát mới. Cần kiểm thử độ mới với provider và cache thực tế.

Ứng dụng cũng có thể giữ một bản sao hồ sơ riêng, tạo thêm một lớp dữ liệu cũ. Do đó, khi thấy tên hiển thị chưa đổi, cần xác định ứng dụng đang lấy từ ID token, access token, UserInfo hay cơ sở dữ liệu riêng.

Với role hoặc tenant claim ảnh hưởng quyền, độ trễ không chỉ là vấn đề giao diện. Phải thiết kế thời hạn token, cache và cơ chế cập nhật/thu hồi đáp ứng yêu cầu của tài nguyên.

## 11. Dùng sai token gây ra lỗi bảo mật như thế nào?

### 11.1. API chấp nhận ID token

Một API chỉ kiểm tra chữ ký rồi chấp nhận ID token dành cho `learning-web` sẽ bỏ qua ranh giới bên nhận. ID token không phải access token dành cho `course-api`.

API cần hợp đồng token rõ và kiểm tra audience cùng các điều kiện tương ứng. Không chấp nhận mọi JWT của realm chỉ vì cùng khóa ký.

### 11.2. Client tạo phiên chỉ từ access token bất kỳ

Một access token dành cho tài nguyên khác không tự chứng minh client đã hoàn tất giao dịch OIDC đúng. Client phải kiểm tra kết quả đăng nhập theo luồng và thư viện OIDC, gồm ID token khi luồng phát ID token.

### 11.3. Trộn UserInfo của một token khác

Nếu ứng dụng lấy UserInfo bằng token khác rồi ghép vào phiên hiện tại qua email, có thể gắn sai hồ sơ. Cần kiểm tra `sub` tương ứng và quản lý giao dịch/token rõ ràng.

### 11.4. Coi payload đã giải mã là dữ liệu tin cậy

Giải mã Base64URL không xác minh người phát, chữ ký hay thời hạn. Chỉ sử dụng claim để quyết định quyền sau khi các kiểm tra token đã thành công.

## 12. Dữ liệu trong claim không tự được giữ bí mật

JWT có chữ ký không mặc định là JWT được mã hóa. Bên cầm token có thể đọc payload trong cấu hình chỉ ký thông thường.

Không đưa password, client secret, OTP seed, khóa riêng hoặc dữ liệu không cần thiết vào bất kỳ claim nào. Hạn chế thông tin cá nhân và cấu trúc nội bộ tổ chức được phát cho client/API.

Việc để ít claim hơn trong access token không có nghĩa có thể ghi toàn bộ phản hồi UserInfo vào log. Cả token lẫn hồ sơ cần được bảo vệ trong lưu trữ, truyền tải và công cụ hỗ trợ.

Một access token là bearer credential theo thiết kế bearer: người cầm nó có thể thử sử dụng trong thời gian và phạm vi hợp lệ. Không chia sẻ token thật để người khác chỉ “xem thử claim” qua kênh không được kiểm soát.

## 13. Thiết kế hợp đồng cho một ứng dụng cụ thể

Ví dụ nền tảng học có thể xác định:

```text
ID token:
- dùng để xác minh đăng nhập cho learning-web;
- có dữ liệu hiển thị tối thiểu theo mapper;
- không gửi tới course-api thay access token.

Access token:
- audience phù hợp với course-api;
- có role hoặc permission mà API cần;
- có ngữ cảnh tenant từ nguồn có thẩm quyền nếu hợp đồng yêu cầu.

UserInfo:
- trả thông tin hồ sơ khi client cần;
- subject phải khớp kết quả đăng nhập;
- không thay thế quyết định quyền trên khóa học.
```

Với mỗi claim tùy chỉnh, ghi thêm tên, kiểu, nguồn, quyền sửa, đích phát, xử lý thiếu dữ liệu và yêu cầu về độ mới. Nếu claim được dùng để cấp quyền, phải ghi rõ kiểm tra tài nguyên đi kèm.

Không sao chép toàn bộ claim vào một đối tượng phiên rồi để mọi thành phần coi như dữ liệu đã được xác thực theo cùng một mức. Giữ rõ nguồn và mục đích sử dụng.

## 14. Quy trình kiểm tra và chẩn đoán

1. Xác nhận đúng realm, client, chủ thể và luồng đang dùng.
2. Ghi nhận tập scope được yêu cầu và các scope thực sự áp dụng.
3. Kiểm tra mapper và đích phát cho từng claim.
4. Phát token mới, phân biệt rõ access token và ID token.
5. Xác minh bằng thư viện/cơ chế tin cậy trước khi đọc dữ liệu để quyết định.
6. Gọi UserInfo bằng đúng access token khi cần.
7. Đối chiếu `sub` với ID token trong ngữ cảnh tương ứng.
8. Thử API với access token đúng và một token không phù hợp trong môi trường thử nghiệm.
9. Đối chiếu thời điểm dữ liệu nguồn, token và cache ứng dụng.

Các dấu hiệu thường gặp:

| Hiện tượng | Điểm cần kiểm tra |
|---|---|
| Claim có ở ID token nhưng thiếu trong access token | Cờ đích của mapper và loại token đang xem |
| UserInfo thiếu claim tùy chỉnh | Mapper UserInfo, scope áp dụng và dữ liệu nguồn |
| UserInfo từ chối yêu cầu | Token hợp lệ, ngữ cảnh OIDC/scope, endpoint và cấu hình phiên bản |
| API từ chối dù có role | Audience, issuer, loại token, namespace role và điều kiện tài nguyên |
| UserInfo và token khác tên hiển thị | Thời điểm phát, thay đổi hồ sơ và cache/provider |
| Ứng dụng tạo nhầm tài khoản | Cách liên kết qua `iss`/`sub` thay vì email hoặc username |
| Token sau thay đổi vẫn giống cũ | Có thực sự phát token mới, đúng client và đúng scope không? |
| Giải mã được token nhưng xác minh thất bại | Chữ ký, khóa, thuật toán, issuer, audience và thời hạn |

Không dùng một mã lỗi HTTP đơn lẻ để kết luận chính xác một nguyên nhân. Đối chiếu log đã được lọc dữ liệu nhạy cảm và cấu hình giao thức thực tế.

## 15. Bài thực hành

Dùng một realm và client thử nghiệm:

1. Tạo người dùng với ngôn ngữ ưu tiên và một thuộc tính không nhạy cảm.
2. Cấu hình mapper chỉ phát thuộc tính vào ID token, quan sát access token và UserInfo.
3. Đổi đích sang access token và phát token mới.
4. Bật UserInfo theo khả năng mapper và kiểm tra kết quả bằng access token.
5. Xác nhận `sub` khớp với ID token tương ứng.
6. Đổi dữ liệu nguồn và so sánh token cũ, UserInfo và token mới.
7. Thử gọi API bằng ID token để xác nhận API từ chối theo hợp đồng đúng.
8. Thử access token sai audience để xác nhận API không chỉ kiểm tra chữ ký.
9. Kiểm tra trường hợp claim thiếu hoặc sai kiểu bằng dữ liệu thử nghiệm.

Kết quả cần đạt là biết thành phần nào phải nhận thông tin nào, claim đến từ đâu và kiểm tra gì trước khi dùng. ID token phục vụ kết quả xác thực cho client, access token phục vụ truy cập tài nguyên, còn UserInfo phục vụ lấy thông tin chủ thể. Thiết kế mapper có giá trị khi ba trách nhiệm này được giữ rõ trong cả cấu hình lẫn mã ứng dụng.