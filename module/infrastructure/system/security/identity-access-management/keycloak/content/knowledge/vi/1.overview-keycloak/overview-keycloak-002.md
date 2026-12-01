# Vai trò identity provider, authorization server và identity broker

Một lần đăng nhập có thể khiến Keycloak đảm nhận nhiều vai trò. Với ứng dụng, Keycloak là nơi xác nhận danh tính và cấp token. Với hệ thống danh tính doanh nghiệp bên ngoài, Keycloak có thể là bên yêu cầu xác thực. Hiểu từng vai trò giúp xác định đúng nơi quản lý tài khoản, nơi phát hành token và nơi quyết định quyền truy cập.

Xét một nền tảng đào tạo có cổng học viên `learning-portal`, API `course-api` và nhà cung cấp danh tính của doanh nghiệp `Corporate IdP`. Học viên cá nhân đăng nhập trực tiếp ở Keycloak; nhân viên công ty đăng nhập qua Corporate IdP. Cả hai nhóm đều sử dụng cùng cổng học viên và API. Bài học dùng tình huống này để phân biệt ba vai trò, độc lập với ngôn ngữ lập trình hoặc framework triển khai ứng dụng.

## 1. Ba vai trò trả lời ba câu hỏi

| Vai trò | Câu hỏi chính | Kết quả mà bên sử dụng nhận được |
|---|---|---|
| Identity provider — IdP | Người đang đăng nhập là ai? | Thông tin xác thực và các thuộc tính danh tính qua giao thức phù hợp |
| Authorization server — AS | Client được cấp phương tiện truy cập tài nguyên nào? | Access token theo phạm vi, audience và chính sách đã cấu hình |
| Identity broker | Làm sao dùng danh tính từ một IdP khác để đăng nhập vào hệ thống này? | Một quan hệ danh tính được liên kết và kết quả đăng nhập do broker cung cấp cho ứng dụng |

Các tên gọi mô tả trách nhiệm trong một quan hệ giao thức. Chúng không bắt buộc tương ứng với ba máy chủ riêng. Một Keycloak realm có thể cung cấp đồng thời nhiều trách nhiệm.

OpenID Connect đặt lớp danh tính lên OAuth 2.0. Trong thuật ngữ OIDC, Keycloak là **OpenID Provider — OP**, còn ứng dụng đăng nhập là **Relying Party — RP**. OP cũng thực hiện vai trò authorization server của luồng OAuth liên quan. Vì vậy, hai tên IdP và authorization server có thể cùng chỉ một hệ thống nhưng đang nhấn mạnh hai chức năng khác nhau. [OpenID Connect Core — phần giới thiệu và thuật ngữ](https://openid.net/specs/openid-connect-core-1_0.html#Introduction).

## 2. Keycloak là identity provider

Khi `learning-portal` cần đăng nhập người dùng, nó chuyển trình duyệt đến Keycloak. Keycloak thực hiện luồng xác thực được cấu hình, chẳng hạn mật khẩu và yếu tố thứ hai, hoặc tận dụng phiên đăng nhập hiện có. Ứng dụng nhận kết quả theo giao thức và kiểm tra kết quả đó trước khi tạo phiên ứng dụng.

Trong OIDC, **ID token** truyền thông tin về sự kiện xác thực và danh tính đến client. Trong SAML, vai trò tương tự được thể hiện bằng assertion và các điều kiện của giao thức SAML. Không nên diễn giải SAML assertion như một loại access token OIDC.

Ví dụ, sau đăng nhập, cổng học viên biết người dùng có định danh ổn định nào và tên hiển thị nào. Việc cổng cho phép người đó sửa khóa học vẫn cần một quyết định phân quyền riêng. “Đã đăng nhập” chỉ xác nhận một điều kiện ban đầu.

Một hệ thống cung cấp danh tính cũng không nhất thiết là nơi lưu mật khẩu gốc. Keycloak có thể sử dụng nguồn người dùng được liên kết hoặc ủy thác việc đăng nhập cho IdP ngoài. Khi xác định trách nhiệm, hãy hỏi rõ: “Keycloak đang cung cấp danh tính **cho bên nào**, và dựa vào nguồn xác thực nào?”.

## 3. Keycloak là authorization server

OAuth 2.0 phân biệt resource owner, client, authorization server và resource server. Trong ví dụ này:

| Thành phần ví dụ | Vai trò OAuth |
|---|---|
| Học viên có dữ liệu học tập | Resource owner trong tình huống truy cập thay mặt người dùng |
| `learning-portal` | Client |
| Keycloak | Authorization server |
| `course-api` | Resource server |

Authorization server cấp access token cho client theo grant và chính sách hợp lệ. Resource server tiếp nhận token khi client gọi API và thực thi việc bảo vệ tài nguyên. Đây là sự phân chia trách nhiệm được định nghĩa trong [RFC 6749 §1.1](https://www.rfc-editor.org/rfc/rfc6749#section-1.1).

Không phải token nào cũng biểu diễn người dùng cuối. Trong truy cập giữa các dịch vụ, client có thể hoạt động bằng danh tính của chính nó theo grant được phép. API phải hiểu chủ thể và quyền của từng loại token thay vì mặc định mọi lời gọi đều là thao tác của học viên.

### Access token và ID token có mục đích khác nhau

| Thành phần | Mục đích | Bên sử dụng chính |
|---|---|---|
| ID token | Cung cấp kết quả xác thực cho client OIDC | Client đã yêu cầu đăng nhập |
| Access token | Được trình khi truy cập tài nguyên được bảo vệ | Resource server tương ứng |
| Refresh token | Yêu cầu token mới khi được cấp quyền sử dụng | Client và token endpoint |

`learning-portal` dùng access token phù hợp để gọi `course-api`. API không chấp nhận ID token làm vé truy cập chỉ vì token đó có chữ ký hợp lệ. Với token dạng JWT, việc kiểm tra phải bao gồm các điều kiện phù hợp như issuer, audience, thời hạn và chữ ký; sau đó mới kiểm tra quyền cho thao tác cụ thể.

Trong Keycloak, các endpoint discovery, authorization, token và khóa công khai đều gắn với realm. Ứng dụng có thể lấy metadata từ đường dẫn discovery để biết endpoint thực tế thay vì tự đoán địa chỉ. [Keycloak — các endpoint OIDC](https://www.keycloak.org/securing-apps/oidc-layers).

```text
https://sso.example.com/realms/learning/.well-known/openid-configuration
```

Địa chỉ này là ví dụ minh họa. Khi cấu hình môi trường thật, issuer mà ứng dụng và API tin cậy phải khớp với issuer do môi trường Keycloak công bố.

### Quyền nghiệp vụ vẫn cần được thực thi

Giả sử một token cho biết người dùng có role `instructor`. Yêu cầu `DELETE /courses/123` vẫn có thể bị từ chối nếu khóa học 123 thuộc tổ chức khác hoặc người dùng không phải người quản lý khóa học đó. Cấp token và quyết định trên một tài nguyên cụ thể là hai bước khác nhau.

Keycloak có thể cung cấp role, scope và các khả năng quản lý chính sách để hỗ trợ phân quyền. Ứng dụng/API cần tích hợp và thực thi chính sách phù hợp; chỉ cài Keycloak không làm cho mọi endpoint tự được bảo vệ.

## 4. Keycloak là identity broker

Trong mô hình broker, ứng dụng tiếp tục tích hợp với Keycloak, còn Keycloak thiết lập quan hệ tin cậy với IdP ngoài. Người dùng có thể chọn đăng nhập doanh nghiệp, sau đó Keycloak chuyển họ đến Corporate IdP. Sau khi xử lý phản hồi hợp lệ, Keycloak liên kết hoặc tạo quan hệ tài khoản theo luồng đã cấu hình. [Keycloak — Integrating identity providers](https://www.keycloak.org/docs/latest/server_admin/#_identity_broker).

```mermaid
sequenceDiagram
    actor U as Nhân viên
    participant P as learning-portal
    participant K as Keycloak
    participant I as Corporate IdP
    participant A as course-api
    U->>P: Mở trang cần đăng nhập
    P->>K: Bắt đầu đăng nhập OIDC
    K->>I: Chuyển đến IdP doanh nghiệp
    I->>U: Xác thực theo chính sách doanh nghiệp
    I-->>K: Trả kết quả xác thực
    K->>K: Kiểm tra và xử lý liên kết danh tính
    K-->>P: Hoàn tất luồng OIDC của ứng dụng
    P->>A: Gọi API bằng access token của Keycloak
    A->>A: Kiểm tra token và quyền trên tài nguyên
```

Sơ đồ rút gọn các bước chuyển hướng và trao đổi code/token để thể hiện trách nhiệm. Trong luồng OIDC Authorization Code, phần nhận code và đổi code lấy token phải tuân thủ cấu hình client, PKCE và yêu cầu của giao thức.

### Hai quan hệ tin cậy riêng

Với Corporate IdP, Keycloak đóng vai trò bên tích hợp đăng nhập: OIDC client/RP nếu dùng OIDC, hoặc service provider nếu dùng SAML. Với `learning-portal`, Keycloak là bên cung cấp đăng nhập. Do đó một lần đăng nhập đi qua hai quan hệ:

```text
learning-portal  --tin cậy-->  Keycloak  --tin cậy-->  Corporate IdP
```

Thông thường, ứng dụng nhận token do Keycloak phát hành cho quan hệ phía ứng dụng. Token hoặc assertion mà Corporate IdP gửi cho Keycloak không tự trở thành token được `course-api` chấp nhận. Tính năng lấy token bên ngoài, nếu được cấu hình, là một khả năng riêng cần được thiết kế rõ ràng.

Broker cũng có thể làm cầu nối giao thức: ứng dụng dùng OIDC với Keycloak trong khi Keycloak dùng SAML với IdP doanh nghiệp. Cần cấu hình và ánh xạ thuộc tính cho cả hai phía; không có sự tương đương tự động giữa mọi claim hoặc role.

## 5. Phân biệt brokering và user federation

Hai khái niệm này đều có thể liên quan đến danh tính bên ngoài nhưng mô tả cơ chế khác nhau:

| Tình huống thiết kế | Cách hiểu |
|---|---|
| Trình duyệt được chuyển đến trang đăng nhập của IdP doanh nghiệp rồi quay lại Keycloak | Identity brokering |
| Keycloak tích hợp một kho người dùng, ví dụ LDAP, để tìm kiếm hoặc xác thực người dùng theo cấu hình provider | User federation |

Câu hỏi nhận diện hữu ích là: “Có một IdP độc lập trả kết quả xác thực qua giao thức đăng nhập không, hay Keycloak đang làm việc với nguồn lưu người dùng?”. Không nên dựa riêng vào việc dữ liệu nằm ở máy chủ khác để gọi mọi tích hợp là broker.

## 6. Áp dụng vào thiết kế cổng học viên

Giả sử có ba yêu cầu:

1. Học viên cá nhân đăng ký và đăng nhập trong hệ thống đào tạo.
2. Nhân viên doanh nghiệp dùng tài khoản do công ty quản lý.
3. `course-api` có một cơ chế kiểm tra token thống nhất.

Một thiết kế minh họa là cho cả hai nhóm đi qua Keycloak. Nhóm cá nhân sử dụng luồng xác thực do Keycloak điều phối; nhóm doanh nghiệp được chuyển tới IdP đã liên kết. `course-api` tin cậy issuer của realm Keycloak đã chọn và chỉ nhận access token có audience thích hợp.

Điểm cần quyết định trong thiết kế này là cách ánh xạ danh tính doanh nghiệp vào chủ thể nội bộ. Hai người có cùng email hiển thị chưa đủ chứng minh rằng họ là cùng một người. Khóa danh tính của bên ngoài cần xét cùng nhà cung cấp phát hành, đồng thời quy trình liên kết tài khoản phải có kiểm chứng phù hợp.

Tương tự, tên group `teachers` ở doanh nghiệp không tự mang nghĩa “được sửa mọi khóa học” trong nền tảng đào tạo. Có thể ánh xạ group đó thành tư cách giảng viên, rồi API tiếp tục giới hạn theo tổ chức và quan hệ sở hữu khóa học. Đây là lựa chọn chính sách của hệ thống ví dụ, không phải hành vi mặc định được bảo đảm bởi Keycloak.

## 7. Chẩn đoán theo đúng vai trò

| Hiện tượng | Câu hỏi cần kiểm tra trước |
|---|---|
| Không đăng nhập được ngay trên trang Keycloak | Luồng xác thực, tài khoản và chính sách xác thực có hợp lệ không? |
| Đăng nhập doanh nghiệp xong nhưng quay về Keycloak bị lỗi | Phản hồi IdP, callback, quan hệ tin cậy và liên kết tài khoản có đúng không? |
| Cổng đã đăng nhập nhưng API từ chối token | Có gửi đúng access token, đúng issuer/audience và còn hiệu lực không? |
| Token hợp lệ nhưng không sửa được khóa học | Chính sách role, scope, tenant và quyền trên khóa học quyết định thế nào? |

Khi mô tả một tích hợp, hãy chỉ ra rõ bốn điểm: ai xác thực người dùng, ai phát hành token cho ứng dụng, ứng dụng tin cậy issuer nào và ai thực thi quyền truy cập tài nguyên. Bốn câu trả lời đó cho biết chính xác Keycloak đang làm IdP, authorization server hay broker ở từng chặng.
