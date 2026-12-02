# Admin Console, Account Console và các endpoint giao thức

Trong kiến trúc Keycloak, một hostname có thể phục vụ nhiều mục đích rất khác nhau: quản trị realm, giúp người dùng quản lý tài khoản và xử lý thông điệp đăng nhập của ứng dụng. Nếu chỉ nhìn thấy “trang Keycloak”, đội triển khai dễ mở nhầm đường quản trị ra Internet, cấu hình callback sai hoặc gọi một trang HTML như thể đó là API.

Bài học này thuộc chương **Kiến trúc hệ thống**, tập trung vào ranh giới và mối liên hệ giữa các bề mặt trên. Ví dụ dùng realm `acme`, ứng dụng web `learning-web` và API `learning-api`. Các nguyên tắc áp dụng cho ứng dụng ở mọi nền tảng và ngôn ngữ có thư viện OIDC/SAML phù hợp.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Chọn đúng giao diện cho quản trị, tự phục vụ tài khoản hoặc tích hợp đăng nhập.
- Đọc một URL Keycloak để nhận ra realm, nhóm chức năng và chủ thể dự kiến sử dụng.
- Mô tả đường đi của trình duyệt và máy chủ trong Authorization Code Flow.
- Phân biệt endpoint Keycloak với callback, API nghiệp vụ và phiên cục bộ của ứng dụng.
- Thiết kế việc công bố endpoint qua reverse proxy mà vẫn giữ nguyên danh tính issuer của realm.
- Khoanh vùng sự cố theo giao thức, quyền truy cập và đường mạng thay vì thử đổi cấu hình ngẫu nhiên.

## 2. Ba bề mặt truy cập, ba loại công việc

| Bề mặt | Ai sử dụng? | Công việc điển hình | Có phải API đăng nhập cho ứng dụng? |
|---|---|---|---|
| Admin Console | Quản trị viên được phân quyền | Cấu hình realm, client, role, group, phiên và chính sách xác thực | Không; đây là giao diện quản trị |
| Admin REST API | Công cụ vận hành hoặc dịch vụ quản trị có quyền | Tự động hóa những thao tác quản trị được cấp phép | Không; đây là API quản trị |
| Account Console | Người dùng cuối | Quản lý thông tin và phương thức đăng nhập được cho phép | Không; đây là giao diện tự phục vụ |
| Endpoint OIDC/SAML | Trình duyệt, ứng dụng và thư viện giao thức | Đăng nhập, phát hành token/assertion và đăng xuất | Có; đây là hợp đồng tích hợp giao thức |

Một người có thể sử dụng nhiều bề mặt nhưng với quyền khác nhau. Nhân viên tên Lan được đăng nhập ứng dụng học tập không có nghĩa Lan được sửa client. Lan truy cập Account Console của mình cũng không có nghĩa Lan được chỉnh role hay xem tài khoản của người khác.

Có thể dùng hai khái niệm kiến trúc để đọc sơ đồ:

- **Luồng quản trị:** thay đổi cấu hình và vòng đời danh tính.
- **Luồng xác thực:** xử lý các phiên và thông điệp giao thức mà ứng dụng dựa vào.

Đây là cách phân tích trách nhiệm, không phải khẳng định rằng Keycloak chạy hai sản phẩm hoặc hai cụm máy chủ riêng biệt.

```mermaid
flowchart LR
    A[Quản trị viên] --> G[Cổng quản trị / VPN]
    G --> AC[Admin Console]
    AC --> AR[Admin REST API]
    T[Công cụ tự động hóa có quyền] --> AR
    U[Người dùng cuối] --> APP[Ứng dụng]
    APP --> P[Endpoint OIDC hoặc SAML]
    U --> ACCOUNT[Account Console]
    ACCOUNT --> P
    AR --> KC[Realm, client, người dùng và phiên]
    P --> KC
```

Sơ đồ thể hiện quan hệ chức năng. Trong triển khai thực tế, trang đăng nhập và các lời gọi giao thức còn đi qua trình duyệt hoặc kênh máy chủ tùy từng bước.

## 3. Đọc cấu trúc URL trước khi thao tác

Giả sử URL gốc công khai của Keycloak là:

```text
https://sso.example.com
```

Một bản đồ định hướng thường gặp:

```text
/admin/master/console/                         Giao diện quản trị
/admin/realms/acme/...                         Admin REST API cho realm acme
/realms/acme/account/                          Account Console của realm acme
/realms/acme/.well-known/openid-configuration  Tài liệu discovery OIDC
/realms/acme/protocol/openid-connect/...        Endpoint OIDC
/realms/acme/protocol/saml                      Endpoint SAML của realm
/realms/acme/protocol/saml/descriptor           Metadata SAML
```

Các đường dẫn đều tương đối với URL gốc đã cấu hình. Nếu hệ thống công bố Keycloak dưới một prefix như `/identity`, prefix đó phải xuất hiện nhất quán trong URL thực tế. Không tự thêm `/auth` chỉ vì một hướng dẫn cũ sử dụng đường dẫn đó.

Hai đoạn URL nhìn gần giống nhau nhưng phục vụ công việc khác nhau:

```text
/admin/acme/console/    Giao diện quản trị trong ngữ cảnh realm
/admin/realms/acme/     Tài nguyên của Admin REST API
```

Tên realm trong đường dẫn là một phần ngữ cảnh định tuyến và giao thức. Đổi chuỗi `acme` sang realm khác không tạo ra quyền quản trị mới. Máy chủ phải xác thực và kiểm tra quyền của người gọi trên tài nguyên đích.

Không sao chép nguyên URL điều hướng nội bộ của console để dùng làm API. Một đường dẫn giao diện có thể được xử lý bởi bộ định tuyến phía trình duyệt và trả về HTML, trong khi ứng dụng tích hợp cần JSON, XML hoặc phản hồi chuyển hướng đúng giao thức.

## 4. Admin Console: giao diện điều khiển danh tính

Admin Console là nơi quản trị viên tạo và điều chỉnh cấu hình ảnh hưởng đến các lần đăng nhập sau này. Những nhóm công việc thường gặp gồm:

- Đăng ký client, khai báo callback hợp lệ và cấu hình khả năng xác thực của client.
- Quản lý người dùng, nhóm, role và ánh xạ quyền.
- Điều chỉnh authentication flow, yêu cầu MFA và required action.
- Cấu hình identity provider bên ngoài hoặc nguồn người dùng liên kết.
- Quan sát và kết thúc phiên theo quyền được cấp.
- Thiết lập sự kiện để phục vụ điều tra và kiểm soát thay đổi.

Các khả năng cụ thể trên giao diện phụ thuộc phiên bản, cấu hình realm và quyền quản trị. Cần đối chiếu hướng dẫn quản trị của bản Keycloak đang vận hành. [Tài liệu quản trị Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

### 4.1. Ngữ cảnh realm và quyền quản trị

Khi một quản trị viên đang xem realm `acme`, các thay đổi client hoặc user phải được hiểu trong phạm vi realm đó. Trước thao tác có tác động lớn, cần xác nhận đồng thời:

1. Môi trường đang mở là development, staging hay production.
2. Realm đang chọn có đúng tenant hoặc phạm vi danh tính dự kiến không.
3. Tài nguyên đích là đúng client hoặc đúng người dùng.
4. Quyền thao tác đã được cấp cho nhiệm vụ này.

Ví dụ, cùng tên client `learning-web` có thể tồn tại ở staging và production. Tên client giống nhau không giúp phân biệt môi trường; hostname và realm phải được thể hiện rõ trong quy trình vận hành.

Không nên cho đội hỗ trợ tài khoản quyền quản trị toàn bộ hệ thống chỉ để thực hiện một nhóm tác vụ nhỏ. Thiết kế quyền theo nhiệm vụ, kiểm tra khả năng xem dữ liệu nhạy cảm và ghi lại các thay đổi cần truy vết.

### 4.2. Admin Console và Admin REST API

Console là một ứng dụng giao diện; các thao tác quản trị của nó cần được máy chủ kiểm tra quyền. Khi tự động hóa, sử dụng **Admin REST API được tài liệu hóa** thay vì mô phỏng click hoặc dựa vào chi tiết nội bộ của màn hình.

Ví dụ yêu cầu đọc thông tin realm, chỉ có tính minh họa:

```http
GET /admin/realms/acme HTTP/1.1
Host: admin.example.com
Authorization: Bearer <access-token-quan-tri-hop-le>
Accept: application/json
```

API này có cơ sở đường dẫn `/admin/realms`. Tham số `{realm}` là tên realm; ở nhiều API client, `{client-uuid}` là ID nội bộ, khác với chuỗi `client_id` mà ứng dụng sử dụng khi đăng nhập. Nhầm hai loại định danh có thể dẫn đến tìm sai tài nguyên hoặc nhận `404`. [Tham chiếu Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/).

Token quản trị cần có quyền phù hợp với tài nguyên đích. Không dùng việc “token còn hạn” làm kết luận rằng mọi API quản trị đều phải thành công. Một công cụ chỉ kiểm tra cấu hình client nên có quyền đọc cần thiết, thay vì quyền sửa realm hoặc xóa người dùng.

Client phục vụ tự động hóa quản trị cũng cần được tách khỏi client ứng dụng học tập. Nếu ứng dụng học tập bị xâm nhập, thông tin xác thực của nó không nên trở thành đường truy cập quản trị danh tính.

## 5. Account Console: người dùng tự quản lý tài khoản

Account Console thường được truy cập tại:

```text
https://sso.example.com/realms/acme/account/
```

Đây là giao diện dành cho người dùng đã xác thực trong realm. Tùy chính sách và tính năng được bật, người dùng có thể quản lý thông tin cá nhân, phương thức đăng nhập, các phiên hoặc liên kết tài khoản được cho phép. Không coi mọi mục giao diện là luôn hiện diện ở mọi phiên bản hoặc mọi realm. [Hướng dẫn quản trị và tài khoản Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

### 5.1. Tự phục vụ không có nghĩa là tự cấp quyền

Giả sử Lan là học viên trong `acme`. Có thể cho Lan cập nhật thông tin hồ sơ được phép chỉnh và thiết lập phương thức đăng nhập bổ sung. Điều đó không đồng nghĩa Lan được:

- Tự gán role `course-admin`.
- Thêm mình vào nhóm vận hành có đặc quyền.
- Sửa client hoặc đăng ký callback mới.
- Quản lý phiên của người dùng khác.

Phân quyền nghiệp vụ phải được bảo vệ phía máy chủ. Việc ẩn một nút trong giao diện ứng dụng không thay thế được kiểm tra quyền khi xử lý yêu cầu.

### 5.2. Ranh giới giữa tài khoản danh tính và hồ sơ nghiệp vụ

Keycloak có thể lưu các thuộc tính danh tính cần cho đăng nhập và phát hành claim. Ứng dụng học tập vẫn có dữ liệu riêng như tiến độ khóa học, bài nộp, lịch sử thanh toán hoặc tùy chọn học tập.

Một thiết kế dễ quản lý là quy định rõ hệ thống sở hữu từng nhóm dữ liệu:

| Dữ liệu | Nơi quản lý theo thiết kế ví dụ | Lý do |
|---|---|---|
| Phương thức đăng nhập và credential | Keycloak hoặc nguồn danh tính liên kết có thẩm quyền | Gắn với xác thực |
| Thuộc tính hồ sơ dùng chung được cho phép | Nguồn danh tính đã được quy định | Tránh nhiều nơi cùng ghi mà không có quy tắc |
| Tiến độ học và quyền truy cập tài nguyên khóa học | Hệ thống nghiệp vụ | Gắn với trạng thái nghiệp vụ |
| Định danh liên kết tài khoản | Ứng dụng lưu cặp issuer và subject | Liên kết rõ nguồn phát hành danh tính |

Không chọn email làm khóa bất biến chỉ vì email xuất hiện thuận tiện trên giao diện. Với OIDC, liên kết tài khoản ứng dụng cần cân nhắc cặp `(iss, sub)`; tên hiển thị và email có thể thay đổi.

### 5.3. Account Console cũng cần một vòng đăng nhập đúng

Người dùng có thể truy cập Account Console trực tiếp hoặc từ liên kết “Quản lý tài khoản” trong ứng dụng. Nếu chưa có phiên phù hợp, họ có thể được yêu cầu xác thực. Một phiên đăng nhập tồn tại trong ứng dụng không tự chứng minh rằng mọi cookie và phiên của Keycloak cũng đang hợp lệ.

Khi thiết kế liên kết trở về ứng dụng, chỉ chấp nhận đích điều hướng đã được kiểm soát. Không xây một URL chuyển hướng tùy ý từ tham số không tin cậy.

## 6. Endpoint OIDC: hợp đồng giữa ứng dụng và nhà cung cấp danh tính

OIDC bổ sung lớp danh tính trên OAuth 2.0. Ứng dụng không lấy một trang Admin Console rồi phân tích HTML để đăng nhập. Nó trao đổi các thông điệp theo giao thức với endpoint của realm.

### 6.1. Discovery là điểm xuất phát

Với realm `acme`:

```http
GET /realms/acme/.well-known/openid-configuration HTTP/1.1
Host: sso.example.com
Accept: application/json
```

Ví dụ rút gọn dưới đây chỉ minh họa cấu trúc, không phải toàn bộ phản hồi:

```json
{
  "issuer": "https://sso.example.com/realms/acme",
  "authorization_endpoint": "https://sso.example.com/realms/acme/protocol/openid-connect/auth",
  "token_endpoint": "https://sso.example.com/realms/acme/protocol/openid-connect/token",
  "jwks_uri": "https://sso.example.com/realms/acme/protocol/openid-connect/certs"
}
```

Ưu tiên để thư viện OIDC hỗ trợ discovery từ issuer tin cậy. Không nhận một URL issuer bất kỳ từ người dùng rồi tự động tin mọi endpoint nó quảng bá.

### 6.2. Bản đồ endpoint thường dùng

Các đường dẫn sau tương đối với `/realms/acme/protocol/openid-connect`:

| Đường dẫn | Vai trò |
|---|---|
| `/auth` | Bắt đầu yêu cầu xác thực qua trình duyệt |
| `/token` | Đổi authorization code hoặc refresh token theo grant được phép |
| `/certs` | Công bố khóa công khai dạng JWKS |
| `/userinfo` | Trả claim cho yêu cầu có access token phù hợp |
| `/logout` | Tham gia luồng đăng xuất theo giao thức |
| `/revoke` | Tiếp nhận yêu cầu thu hồi token theo chính sách |
| `/token/introspect` | Tra cứu trạng thái token với xác thực client phù hợp |

Phương thức HTTP, tham số và yêu cầu xác thực khác nhau giữa các endpoint; không mặc định tất cả đều là `GET`. Discovery và mô tả endpoint chính thức là cơ sở tích hợp. [Endpoint OpenID Connect của Keycloak](https://www.keycloak.org/securing-apps/oidc-layers).

### 6.3. Luồng trình duyệt và luồng máy chủ

Xét một ứng dụng web có backend giữ phiên và dùng Authorization Code Flow với PKCE:

```mermaid
sequenceDiagram
    participant U as Trình duyệt
    participant W as Ứng dụng web
    participant K as Keycloak
    participant API as API nghiệp vụ
    U->>W: Mở tài nguyên cần đăng nhập
    W-->>U: Chuyển hướng đến authorization endpoint
    U->>K: Authorization request + PKCE challenge
    K-->>U: Đăng nhập / MFA nếu cần
    K-->>U: Chuyển hướng về callback với code và state
    U->>W: Gọi callback của ứng dụng
    W->>W: Kiểm tra state và ngữ cảnh yêu cầu
    W->>K: Đổi code tại token endpoint + PKCE verifier
    K-->>W: Token response
    W->>W: Xác minh phản hồi OIDC, tạo phiên ứng dụng
    W->>API: Gọi API với access token phù hợp
    API-->>W: Kết quả sau kiểm tra token và quyền
    W-->>U: Nội dung ứng dụng
```

Đây là một mô hình triển khai cụ thể. Ứng dụng trình duyệt thuần hoặc ứng dụng di động có vị trí xử lý callback và giữ token khác, nhưng vẫn cần tuân thủ quy tắc của loại client và luồng giao thức tương ứng.

Ba URL phải được phân biệt:

```text
https://sso.example.com/.../auth       Endpoint của Keycloak
https://learn.example.com/oidc/callback Callback do ứng dụng sở hữu
https://api.example.com/courses       API nghiệp vụ
```

Callback của ứng dụng không phải endpoint Keycloak. API nghiệp vụ cũng không được thay thế bằng `/userinfo`; thông tin danh tính và dữ liệu khóa học là hai loại tài nguyên khác nhau.

### 6.4. Phân biệt token và phiên

- **ID token** phục vụ client xử lý kết quả xác thực; không lấy nó làm access token mặc định để gọi mọi API.
- **Access token** được gửi đến resource server phù hợp; resource server kiểm tra tính hợp lệ và quyền.
- **Refresh token** được dùng theo chính sách để yêu cầu token mới; không gửi nó đến API nghiệp vụ.
- **Phiên SSO tại Keycloak** và **phiên ứng dụng** có vòng đời và cơ chế kết thúc riêng.

Ví dụ, người dùng kết thúc phiên tại Keycloak nhưng ứng dụng vẫn giữ cookie phiên cục bộ. Nếu ứng dụng không xử lý đăng xuất và vòng đời phiên đúng, giao diện có thể còn hiển thị trạng thái đã đăng nhập. Ngược lại, xóa cookie ứng dụng không tự bảo đảm rằng phiên SSO đã kết thúc.

Khi API xác minh JWT bằng JWKS, nó còn phải kiểm tra các ràng buộc như issuer, audience dự kiến, thời gian hiệu lực và chính sách thuật toán. “Xác minh được chữ ký” chưa đủ để kết luận token được phép gọi API này.

Việc một API xác minh JWT cục bộ cũng có nghĩa nó không tự hỏi Keycloak về trạng thái phiên trong mỗi yêu cầu. Không hứa rằng mọi access token đã phát hành sẽ lập tức mất tác dụng ở mọi API chỉ vì người dùng nhấn đăng xuất.

## 7. SAML: cùng mục tiêu SSO, hợp đồng thông điệp khác

Khi Keycloak là SAML Identity Provider, ứng dụng đóng vai trò Service Provider. Thay vì xử lý các token OIDC qua cùng một bộ endpoint, hai bên trao đổi thông điệp SAML theo binding và cấu hình đã thống nhất.

Một URL metadata thường gặp:

```text
https://sso.example.com/realms/acme/protocol/saml/descriptor
```

Metadata giúp phía tích hợp lấy thông tin định danh và endpoint phù hợp. Keycloak công bố metadata này để hỗ trợ cấu hình SAML. [Tài liệu cấu hình SAML của Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/saml.adoc).

Khi kiểm tra tích hợp, xác định các điểm sau:

1. **Entity ID:** danh tính của IdP và SP có khớp cấu hình hai phía không.
2. **Binding:** thông điệp được truyền bằng cơ chế nào theo cấu hình.
3. **ACS của ứng dụng:** địa chỉ do SP sở hữu để nhận phản hồi SAML.
4. **Chữ ký và chứng thư:** bên nhận phải kiểm tra theo cấu hình tin cậy.
5. **Thời gian và ngữ cảnh:** assertion phải phù hợp bên nhận và yêu cầu đăng nhập.

Không dùng thuật ngữ “callback” như thể OIDC redirect URI và SAML ACS có cùng cấu trúc thông điệp. Chúng đều có thể là điểm trở về ứng dụng nhưng được kiểm tra theo hai giao thức khác nhau.

Nếu Keycloak liên kết với một IdP bên ngoài, Keycloak còn có vai trò ở phía nhận thông điệp từ IdP đó. Khi đọc log, cần biết đang điều tra chặng **ứng dụng ↔ Keycloak** hay **Keycloak ↔ IdP ngoài**. Hai chặng có client, metadata và callback tương ứng; sửa callback ở sai chặng thường không giải quyết lỗi.

## 8. Công bố endpoint và ranh giới tin cậy

### 8.1. Public không đồng nghĩa vô điều kiện

Người dùng bên ngoài thường cần truy cập trang đăng nhập và các endpoint giao thức liên quan. Một số tài nguyên như discovery hoặc khóa công khai được thiết kế để client lấy về mà không cần phiên người dùng. Tuy vậy, việc công bố đường dẫn không miễn yêu cầu HTTPS, kiểm tra tham số, kiểm soát tải hoặc quan sát sự kiện.

Ngược lại, endpoint `/token` có thể cần được ứng dụng di động hoặc trình duyệt truy cập tùy kiến trúc. Không áp dụng quy tắc “mọi token request chỉ được phép trong mạng nội bộ” nếu chưa kiểm tra các loại client thực tế.

Hãy xây ma trận truy cập từ luồng sử dụng:

| Nhóm truy cập | Ví dụ đường đi | Câu hỏi thiết kế |
|---|---|---|
| Người dùng cuối | Trang đăng nhập, Account Console | Người dùng ngoài mạng công ty có cần dùng không? |
| Client theo giao thức | Discovery, token, JWKS, metadata | Client chạy ở đâu và xác thực với endpoint như thế nào? |
| Quản trị viên | Admin Console | Có đi qua VPN, cổng quản trị và MFA không? |
| Công cụ quản trị | Admin REST API | Dịch vụ nào được gọi, đến realm nào, với quyền gì? |
| Hệ thống giám sát | Endpoint vận hành được cấu hình riêng | Đường giám sát có độc lập với đường đăng nhập không? |

Không coi endpoint kiểm tra sức khỏe hoặc metrics là một phần của hợp đồng OIDC/SAML. Vị trí và cách công bố các endpoint vận hành cần được xác định theo cấu hình triển khai cụ thể.

### 8.2. Hostname quản trị riêng chưa phải tường lửa

Có thể công bố giao diện quản trị bằng hostname riêng, ví dụ `admin.example.com`. Tuy nhiên, cấu hình `hostname-admin` không tự ngăn truy cập Admin REST API qua hostname frontend. Muốn giới hạn API quản trị, phải thực thi quy tắc phù hợp ở reverse proxy hoặc lớp mạng. [Tài liệu cấu hình hostname Keycloak](https://www.keycloak.org/server/hostname).

Từ đó có thể suy ra yêu cầu kiểm chứng khi triển khai: thử cả hostname công khai lẫn hostname quản trị với các đường quản trị cần bảo vệ. Kiểm tra riêng `/admin/.../console/` và `/admin/realms/...`; việc chặn giao diện chưa chứng minh API đã bị chặn.

Quy tắc định tuyến cần được kiểm thử sau các thay đổi ingress. Không mở lại toàn bộ đường quản trị để chữa một lỗi tài nguyên tĩnh mà chưa hiểu nguyên nhân.

### 8.3. Issuer là danh tính logic, không chỉ là địa chỉ mạng

Giả sử token chứa:

```json
{
  "iss": "https://sso.example.com/realms/acme",
  "sub": "subject-minh-hoa"
}
```

Ứng dụng đã cấu hình tin issuer này sẽ không nên chấp nhận tùy ý một issuer khác như:

```text
http://keycloak-internal:8080/realms/acme
```

Hai URL có thể trỏ về cùng cụm máy chủ, nhưng điều đó không khiến chúng trở thành cùng một giá trị issuer trong kiểm tra giao thức. Nếu cần đường mạng nội bộ cho một số lời gọi backend, phải thiết kế hostname, discovery và xác minh token nhất quán với khả năng được hỗ trợ; không giải quyết bằng cách bỏ kiểm tra issuer.

Reverse proxy cũng phải chuyển đúng thông tin scheme và host theo cấu hình đáng tin cậy. Nếu máy chủ tạo link đăng nhập hoặc callback bằng sai scheme/host, người dùng có thể gặp vòng lặp chuyển hướng, URL nội bộ hoặc lỗi callback không hợp lệ.

### 8.4. Giữ thông tin xác thực khỏi nơi không cần thiết

Các công việc cụ thể cần được thiết kế gồm:

- Không đưa client secret vào mã tải xuống trình duyệt.
- Không chuyển token qua query string tùy ý để tiện điều hướng.
- Không ghi access token, refresh token, authorization code hoặc cookie phiên vào log phân tích thông thường.
- Dùng callback đã đăng ký cụ thể; chỉ mở rộng phạm vi khi có nhu cầu và đánh giá rõ.
- Cấu hình CORS theo client thật; không dùng CORS như cơ chế phân quyền API.
- Bảo vệ tài khoản quản trị và đường tự động hóa quản trị tương xứng với tác động của chúng.

Những điểm trên áp dụng cho mọi nền tảng tích hợp; không phụ thuộc framework xử lý HTTP của ứng dụng.

## 9. Tình huống chẩn đoán theo bề mặt

| Hiện tượng | Kiểm tra đầu tiên | Cách diễn giải cần tránh |
|---|---|---|
| Console mở được nhưng gọi API quản trị nhận `403` | Token, quyền thực tế và realm đích | “Đăng nhập được nghĩa là có toàn quyền” |
| Discovery trả URL dùng hostname nội bộ | Cấu hình hostname, proxy và base path | “Ứng dụng cứ thay mọi URL bằng chuỗi khác là được” |
| Đăng nhập xong báo redirect URI không hợp lệ | Callback được gửi và danh sách cho phép của đúng client | “Mở wildcard toàn bộ domain để hết lỗi” |
| API từ chối token | Issuer, audience, loại token, thời hạn và chữ ký | “JWT đọc được bằng công cụ giải mã nên hợp lệ” |
| Account Console không hiện tính năng mong đợi | Quyền, chính sách và cấu hình tài khoản | “Người dùng phải được cấp quyền quản trị” |
| Người dùng đã logout nhưng ứng dụng còn phiên | Phiên cục bộ và luồng logout của ứng dụng | “Một thao tác logout luôn xóa mọi trạng thái ở mọi nơi” |
| Metadata SAML hợp lệ nhưng SP từ chối phản hồi | Entity ID, ACS, binding, chữ ký và thời gian | “Lấy được XML nghĩa là SSO đã hoạt động” |
| Admin Console bị chặn nhưng Admin REST vẫn truy cập được | Rule ingress cho từng đường dẫn và hostname | “Hostname quản trị riêng đã đủ giới hạn mạng” |

Mã HTTP chỉ là một tín hiệu. Ví dụ `404` có thể bắt nguồn từ đường dẫn sai, prefix sai hoặc tài nguyên không tồn tại. Cần xem phản hồi của đúng tầng: reverse proxy, Keycloak hay ứng dụng nghiệp vụ.

Khi dùng công cụ mạng của trình duyệt, hãy xác định request thuộc một trong ba nhóm: tài nguyên giao diện, thông điệp giao thức hoặc API quản trị. Từ đó mới chọn log và cấu hình cần xem. Trước khi chia sẻ ảnh chụp hoặc HAR, loại bỏ cookie, token và dữ liệu nhạy cảm.

## 10. Bài thực hành: lập bản đồ cho một realm thử nghiệm

Bài thực hành này chỉ cần môi trường thử nghiệm và các quyền đọc phù hợp. Không thay đổi cấu hình production để minh họa.

### Bước 1: Xác định URL gốc và issuer

Ghi lại từ cấu hình triển khai đã biết:

```text
URL gốc: https://sso.example.com
Realm: acme
Issuer dự kiến: https://sso.example.com/realms/acme
```

Nếu có base path, đưa nó vào cả ba giá trị tương ứng. Xác định các giá trị này từ nguồn tin cậy, không lấy từ một đường link người lạ cung cấp.

### Bước 2: Đọc discovery

Ví dụ PowerShell chỉ đọc discovery, không gửi credential:

```powershell
$issuer = 'https://sso.example.com/realms/acme'
$discovery = Invoke-RestMethod -Uri "$issuer/.well-known/openid-configuration"
$discovery | Select-Object issuer, authorization_endpoint, token_endpoint, jwks_uri
```

Đối chiếu:

- `issuer` có đúng giá trị mà ứng dụng sẽ tin không.
- Endpoint có dùng HTTPS và hostname dự kiến không.
- Có xuất hiện hostname nội bộ, cổng bất thường hoặc thiếu base path không.

Không sửa thủ công phản hồi discovery rồi coi cấu hình máy chủ đã đúng.

### Bước 3: Lập bảng quyền truy cập

Với từng bề mặt, ghi rõ ai cần truy cập và bằng đường mạng nào. Ví dụ:

```text
Người học ngoài Internet → giao thức đăng nhập và Account Console
Quản trị viên qua VPN → Admin Console
Công cụ đồng bộ nội bộ → Admin REST API, quyền hạn được giới hạn
Ứng dụng web → discovery, token và JWKS theo thiết kế tích hợp
```

Đây là dữ liệu đầu vào cho thiết kế ingress và phân quyền, không phải một cấu hình duy nhất phù hợp mọi hệ thống.

### Bước 4: Theo dõi một vòng đăng nhập

Dùng client thử nghiệm đã đăng ký đúng callback. Quan sát:

1. Request khởi tạo đến authorization endpoint.
2. Trang đăng nhập hoặc việc tái sử dụng phiên SSO.
3. Lần chuyển hướng về callback thuộc ứng dụng.
4. Việc ứng dụng hoàn tất vòng giao thức và tạo phiên của nó.
5. Request từ ứng dụng đến API nghiệp vụ.

Với mô hình backend đổi code, bước gọi token endpoint xảy ra giữa hai máy chủ; không kết luận “thiếu token request” chỉ vì trình duyệt không hiển thị request đó.

### Bước 5: Giải thích ranh giới đăng xuất

Mô tả riêng ba trạng thái: phiên ứng dụng, phiên SSO và token mà API có thể còn chấp nhận theo chính sách. Ghi rõ cơ chế nào làm từng trạng thái hết hiệu lực. Nếu chưa xác định được, đó là một điểm thiết kế cần làm rõ trước khi cam kết hành vi logout với người dùng.

## 11. Câu hỏi tự kiểm tra

1. Một người dùng mở được Account Console có được quyền gọi API sửa client không? Hãy nêu tầng phải kiểm tra quyền.
2. Tại sao callback OIDC phải thuộc ứng dụng mà không phải đường dẫn Admin Console?
3. Có thể dùng JWKS để biết một tài khoản vừa bị quản trị viên kết thúc phiên hay không?
4. Nếu `hostname-admin` đã cấu hình riêng, cần kiểm tra thêm điều gì ở hostname công khai?
5. Vì sao issuer nội bộ và issuer công khai không thể được hoán đổi tùy ý dù cùng trỏ về một cụm Keycloak?
6. Một ứng dụng SAML đã tải được metadata nhưng đăng nhập vẫn thất bại; cần phân biệt những hợp đồng nào giữa IdP và SP?

Một câu trả lời tốt cần nêu rõ chủ thể, endpoint, realm, loại thông điệp và nơi kiểm tra quyền. Chỉ nói “Keycloak xử lý đăng nhập” chưa đủ để thiết kế hoặc vận hành hệ thống danh tính tập trung.