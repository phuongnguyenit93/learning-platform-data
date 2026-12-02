# Client scope, protocol mapper và claims

Một user có nhiều thuộc tính và role, nhưng mỗi client chỉ nên nhận những thông tin cần cho mục đích của nó. Trong Keycloak, **client scope** tổ chức cấu hình dùng chung, **protocol mapper** quyết định cách ánh xạ dữ liệu ra thông điệp giao thức, còn **claim** là thông tin thực sự xuất hiện trong token hoặc phản hồi.

Ví dụ, `learning-portal` cần biết tên và ngôn ngữ ưu tiên để hiển thị giao diện. `course-api` cần định danh chủ thể, audience và quyền phục vụ việc truy cập khóa học. Một ứng dụng báo cáo khác có thể cần mã phòng ban. Không nên mặc định cả ba bên đều nhận toàn bộ hồ sơ và toàn bộ role của người dùng.

## 1. Ba khái niệm nằm ở các bước khác nhau

| Khái niệm | Bản chất | Ví dụ |
|---|---|---|
| Client scope | Đối tượng cấu hình ở realm có thể liên kết với client, chứa mapper và role scope mapping | `training_context` |
| Protocol mapper | Quy tắc tạo hoặc chuyển thông tin sang đầu ra giao thức | Đọc user attribute `department` và đưa vào claim `department` |
| Claim | Một thông tin trong thông điệp/token đã tạo | `"department": "engineering"` |

```mermaid
flowchart LR
    U[Thuộc tính và role của user] --> M[Protocol mapper có hiệu lực]
    C[Client và các client scope áp dụng] --> M
    M --> AT[Claims trong access token]
    M --> IT[Claims trong ID token]
    M --> UI[Thông tin trong UserInfo]
```

Sơ đồ biểu diễn các đầu ra có thể có. Một mapper không mặc nhiên ghi vào cả ba nơi; đầu ra phụ thuộc loại mapper, cấu hình và loại token được phát hành.

Một claim JWT là cặp tên/giá trị. Các tên như `iss`, `sub`, `aud`, `exp` có nghĩa được chuẩn hóa; claim tùy biến cần có hợp đồng rõ ràng giữa bên phát hành và bên sử dụng. [RFC 7519 §4 — JWT Claims](https://www.rfc-editor.org/rfc/rfc7519.html#section-4).

## 2. Client scope khác tham số scope của một yêu cầu

Trong Keycloak, client scope là một đối tượng quản trị có thể dùng chung cho nhiều client. Trong OAuth/OIDC, tham số `scope` là chuỗi các giá trị được client gửi trong một yêu cầu giao thức. Hai khái niệm liên quan nhưng không đồng nhất.

Ví dụ yêu cầu đăng nhập OIDC có phần tham số:

```text
scope=openid profile training_context
```

Khi truyền trên URL, các dấu cách phải được mã hóa đúng bởi thư viện giao thức. `openid` đánh dấu yêu cầu OIDC; `profile` là scope chuẩn để yêu cầu một nhóm thông tin hồ sơ. Nó không có nghĩa “đưa mọi thuộc tính tùy biến của user vào mọi token”. [OpenID Connect Core — Requesting Claims using Scope Values](https://openid.net/specs/openid-connect-core-1_0.html#ScopeClaims).

`training_context` trong ví dụ là client scope do hệ thống tự thiết kế. Để nó có tác dụng, cần tạo cấu hình phù hợp, liên kết đúng client và đáp ứng các điều kiện áp dụng. Chỉ thêm một chuỗi vào URL không tự tạo mapper, không tự đọc database và không tự cấp quyền nghiệp vụ.

## 3. Default, optional và cấu hình riêng của client

### Default client scope

Default client scope được áp dụng khi phát hành thông điệp tương ứng cho client mà nó đã được liên kết, theo điều kiện áp dụng. Với OIDC, việc áp dụng mapper của default scope không phụ thuộc client có ghi tên scope đó trong yêu cầu hay không.

### Optional client scope

Optional client scope dành cho OIDC, được áp dụng khi client yêu cầu nó qua tham số `scope` và các điều kiện cho phép được đáp ứng. “Optional” mô tả cách kích hoạt cấu hình, không có nghĩa mọi client hay mọi user đều được sử dụng scope đó.

### Dedicated client scope

Giao diện Keycloak cũng trình bày phần dedicated scope cho mapper và role scope mapping gắn trực tiếp với một client. Đây là cấu hình riêng của client, khác với một client scope dùng chung được nhiều client liên kết. Các khác biệt và cơ chế liên kết được mô tả trong [Keycloak — Client scopes](https://www.keycloak.org/docs/latest/server_admin/#_client_scopes).

Ví dụ cấu hình do bài học giả định:

| Cấu hình của `learning-portal` | Kiểu liên kết | Ý định thiết kế |
|---|---|---|
| `profile` | Default | Cung cấp nhóm thông tin hồ sơ đã thống nhất |
| `training_context` | Optional | Chỉ đưa ngữ cảnh đào tạo khi client có yêu cầu |
| Mapper riêng cho client | Dedicated | Cung cấp một thông tin chỉ client này cần |

Nếu yêu cầu không có `training_context`, mapper chỉ nằm trong optional scope đó không được áp dụng vì yêu cầu ấy. Nếu cùng một claim vẫn xuất hiện, cần kiểm tra mapper khác ở dedicated/default scope trước khi kết luận optional scope bị lỗi.

Việc một scope được chọn làm realm default để gắn cho client mới cũng khác với việc nó đã được gắn cho mọi client hiện có. Khi khảo sát một client cụ thể, hãy kiểm tra liên kết thực tế của chính client đó.

## 4. Protocol mapper là một quy tắc chuyển dữ liệu có chủ đích

Một mapper cần trả lời ít nhất các câu hỏi sau:

| Câu hỏi | Ví dụ trong hệ thống đào tạo |
|---|---|
| Nguồn dữ liệu là gì? | User attribute `department` do hệ thống nhân sự quản lý |
| Tên đầu ra là gì? | Claim `department` |
| Kiểu dữ liệu nào? | Chuỗi đơn, không phải mảng |
| Đưa vào đâu? | Access token cho API cần dữ liệu này |
| Bên nào cần và được phép nhận? | Client được liên kết với scope phù hợp |
| Khi thiếu dữ liệu thì sao? | Claim có thể không xuất hiện; API xử lý theo hợp đồng đã chọn |

Các kiểu ánh xạ có thể đọc thuộc tính người dùng, role hoặc tạo thông tin cố định/audience theo loại mapper được hỗ trợ. Không nên dùng mapper cố định để biểu diễn một điều kiện nghiệp vụ thay đổi theo user nếu mọi token đều nhận cùng giá trị.

### Tên và kiểu dữ liệu là hợp đồng

Hai payload sau khác nhau:

```json
{"department": "engineering"}
```

```json
{"department": ["engineering"]}
```

Nếu API chờ mảng mà nhận chuỗi, nó có thể từ chối hoặc diễn giải sai dữ liệu. Tương tự, `employeeCode`, `employee_code` và `employee.code` có thể được hiểu theo các cấu trúc khác nhau. Đừng sửa tên claim hoặc kiểu dữ liệu dùng chung mà không kiểm tra các bên tiêu thụ.

### Các đầu ra không thay thế nhau

ID token phục vụ client OIDC xử lý kết quả xác thực. Access token phục vụ truy cập tài nguyên được bảo vệ. UserInfo là phản hồi của endpoint tương ứng. Thấy claim trong ID token không chứng minh API sẽ nhận nó trong access token.

Ví dụ, mapper có thể được cấu hình để gửi tên hiển thị cho client nhưng không gửi tên đó trong access token. Đây có thể là lựa chọn có chủ đích, không phải dữ liệu hồ sơ bị mất.

## 5. Role scope mapping không cấp role mới cho user

Role mapping của user thể hiện user có những role nào. Role scope mapping giới hạn các role được đưa vào token trong ngữ cảnh client/scope tương ứng. Nó không tự cấp cho user một role mà user chưa có.

Để hình dung, giả sử:

```text
Role có hiệu lực của An:             learner, instructor, billing-admin
Role client đào tạo được phép nhận:  learner, instructor
Kết quả mong muốn trong token:       learner, instructor
```

Đây là mô hình rút gọn. Kết quả thực tế còn phụ thuộc role composite, các scope có hiệu lực, mapper role và cấu hình giới hạn của client. Cần đánh giá cấu hình thực tế; không chỉ nhìn một danh sách role riêng lẻ. [Keycloak — Role scope mappings](https://www.keycloak.org/docs/latest/server_admin/#_role_scope_mappings).

Một điểm dễ bỏ sót là điều kiện dùng client scope: nếu scope có role scope mappings, quyền áp dụng scope có thể phụ thuộc giao của các role đó với role của user, có xét composite. Vì vậy, hai user dùng cùng client và cùng chuỗi `scope` vẫn có thể nhận kết quả khác nhau theo cấu hình.

Các thiết lập cho phép phạm vi role rộng, chẳng hạn `Full Scope Allowed` ở những phiên bản còn cung cấp, phải được đọc đúng theo tài liệu phiên bản triển khai. Không nên coi token chứa toàn bộ role của user là kết quả mong muốn mặc định cho mọi client.

## 6. Ví dụ trọn vẹn với optional scope

Giả sử hệ thống thống nhất:

1. An có user attribute `department=engineering` từ một nguồn được quản lý.
2. `training_context` chứa mapper đọc thuộc tính đó.
3. Mapper xuất `department` dạng chuỗi vào access token.
4. Scope được liên kết dưới dạng optional với `learning-portal` và An được phép sử dụng.
5. Audience cho `course-api` và các mapper role được cấu hình riêng đúng yêu cầu.

Khi client yêu cầu `openid profile training_context`, một phần payload access token **minh họa** có thể là:

```json
{
  "iss": "https://sso.example.com/realms/learning",
  "sub": "user-7f3a",
  "aud": ["course-api"],
  "scope": "openid profile training_context",
  "department": "engineering",
  "resource_access": {
    "course-api": {
      "roles": ["course-editor"]
    }
  }
}
```

Đây là phần payload giả định đã lược bỏ các trường khác, không phải token có chữ ký hoặc một mẫu token hoàn chỉnh dùng để gọi API. Claim role dạng lồng nhau phụ thuộc mapper thực tế; role `course-editor` không tự sinh từ `department`.

Nếu `training_context` không được yêu cầu và không có mapper khác tạo `department`, claim này không xuất hiện do optional scope đó. Nếu mapper chỉ xuất vào ID token, access token cũng không có claim như ví dụ.

Tên scope có xuất hiện trong claim `scope` còn phụ thuộc cấu hình **Include in token scope**. Vì thế, “không thấy tên scope trong payload” và “mapper của scope không chạy” không phải hai kết luận tương đương. [Keycloak — Include in token scope](https://www.keycloak.org/docs/26.5.7/server_admin/index.html#_client_scopes).

## 7. Claims là thông tin có phạm vi tin cậy và thời điểm

Một claim có chữ ký hợp lệ cho biết bên phát hành đã đưa giá trị đó vào token. Bên nhận vẫn phải kiểm tra issuer, audience, thời hạn và các điều kiện xác minh phù hợp trước khi sử dụng.

Mức tin cậy của giá trị còn phụ thuộc nguồn. Nếu An tự sửa được thuộc tính `department`, ứng dụng không nên dùng nó làm căn cứ duy nhất để cấp quyền quản lý phòng ban. Mapper đưa dữ liệu vào token không tự biến dữ liệu tự khai báo thành dữ liệu được kiểm chứng.

Token đã phát hành cũng là ảnh chụp thông tin tại một thời điểm. Sửa role hoặc thuộc tính sau đó không viết lại payload của token cũ. Ứng dụng cần hiểu độ trễ có thể chấp nhận của dữ liệu dùng để phân quyền và cơ chế làm mới/thu hồi mà hệ thống thực sự áp dụng.

Không đưa password, OTP secret hoặc dữ liệu không cần cho bên nhận vào claim. Token thường được chuyển qua nhiều thành phần, nên mỗi claim mới đều làm tăng số nơi phải bảo vệ dữ liệu đó.

## 8. Cách kiểm tra khi claim thiếu hoặc sai

Keycloak có chức năng Evaluate ở cấu hình client scope để quan sát mapper và role scope mapping có hiệu lực, đồng thời mô phỏng đầu ra cho user/ngữ cảnh được chọn. Kết quả mô phỏng cần được đối chiếu với yêu cầu và token thực tế của ứng dụng. [Keycloak — Evaluating Client Scopes](https://www.keycloak.org/docs/latest/server_admin/#_client_scopes).

Một thứ tự điều tra hữu ích:

| Bước | Câu hỏi |
|---|---|
| Xác định đầu ra | Đang nhìn ID token, access token hay UserInfo? |
| Xác định client/realm | Có đang kiểm tra đúng nơi phát hành và client thực tế không? |
| Kiểm tra liên kết | Scope là default, optional hay cấu hình dedicated? |
| Kiểm tra yêu cầu | Optional scope có được gửi đúng trong yêu cầu đăng nhập không? |
| Kiểm tra dữ liệu | User được chọn có thuộc tính/role cần thiết và có quyền dùng scope không? |
| Kiểm tra mapper | Nguồn, tên claim, kiểu dữ liệu và đầu ra đã đúng chưa? |
| Kiểm tra hiệu lực | Có mapper khác ghi cùng claim hoặc token cũ từ trước khi thay cấu hình không? |

Với SAML, client scope và mapper cũng có thể tổ chức cấu hình dùng chung cho thông điệp SAML, nhưng không nên áp cơ chế optional scope của yêu cầu OIDC sang SAML như thể hai giao thức giống nhau.

Khi thiết kế một claim, hãy đi từ nhu cầu của bên nhận về nguồn dữ liệu: bên nào cần thông tin, dữ liệu do ai quản lý, mapper nào tạo đầu ra và client scope nào làm cấu hình đó có hiệu lực. Cách làm này giữ hợp đồng token rõ ràng và tránh nhầm việc yêu cầu một scope với việc được cấp quyền thực hiện một hành động nghiệp vụ.
