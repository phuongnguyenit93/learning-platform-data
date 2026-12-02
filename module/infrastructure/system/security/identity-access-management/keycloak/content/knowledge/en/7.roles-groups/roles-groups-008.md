# Phân biệt người dùng có role với client được phép nhận role

Một người dùng có role trong Keycloak không có nghĩa mọi client mà người đó đăng nhập đều nhận role ấy trong token. Ngược lại, một client được cấu hình để nhận role cũng không có nghĩa mọi người dùng của client tự được cấp role đó.

Đây là hai quyết định khác nhau: **quyền của chủ thể** và **phạm vi quyền được biểu diễn cho một client**. Hiểu rõ sự khác biệt giúp thiết kế token tối thiểu cần thiết, giải thích tình huống role đã gán nhưng không xuất hiện trong token và tránh cấp quyền rộng chỉ để làm một ứng dụng hoạt động.

Bài học thuộc chương **Roles và groups**, trong phạm vi Keycloak như nền tảng danh tính tập trung. Nội dung áp dụng cho nhiều loại ứng dụng và giao thức, không phụ thuộc ngôn ngữ hay framework bảo mật của ứng dụng.

## 1. Hai câu hỏi cần trả lời riêng

### 1.1. Người dùng có role nào?

Keycloak xác định role hiệu lực của người dùng từ các quan hệ như:

- Role được gán trực tiếp cho tài khoản.
- Role được nhận qua group và group cha.
- Role thành phần của các composite role liên quan.
- Các mapping được duy trì theo chính sách mặc định, nguồn liên bang hoặc hệ thống cấp phát.

Ví dụ, An có ba role của client `course-api`:

```text
course.read
course.edit
course.publish
```

Điều này mô tả An có những role nào trong mô hình phân quyền của realm. Nó chưa mô tả token cho từng ứng dụng sẽ chứa gì.

### 1.2. Client được phép nhận role nào?

Client có thể được giới hạn phạm vi role được đưa vào token thông qua **role scope mapping**, cấu hình phạm vi toàn bộ và các client scope áp dụng cho yêu cầu cụ thể.

Ví dụ:

```text
reader-web  → được nhận course.read
editor-web  → được nhận course.read và course.edit
```

Nếu An đăng nhập `reader-web`, token có thể chỉ biểu diễn khả năng đọc. Nếu An đăng nhập `editor-web`, token có thể biểu diễn cả đọc và sửa. Quyền gốc của An không bị xóa chỉ vì một token được phát với phạm vi hẹp.

### 1.3. Được phép nhận không đồng nghĩa được cấp role

Giả sử Bình chỉ có `course.read`, còn `editor-web` được phép nhận cả `course.read` và `course.edit`.

Token của Bình không tự có `course.edit` chỉ vì client được phép nhận role này. Role scope mapping là giới hạn phạm vi biểu diễn, không phải thao tác gán role cho người dùng.

| Người dùng có role? | Client cho role nằm trong phạm vi token? | Kết quả trong luồng mapper role thông thường |
|---|---|---|
| Có | Có | Role có thể được phát nếu mapper và cấu hình token phù hợp |
| Có | Không | Role bị loại khỏi phạm vi được phát cho client đó |
| Không | Có | Không tạo thêm role cho người dùng |
| Không | Không | Không có role để phát |

Bảng mô tả đường cấp role thông thường. Các mapper đặc biệt hoặc tùy biến có thể trực tiếp tạo claim; cần kiểm tra chúng riêng, không coi mọi chuỗi mang tên role trong token đều được tạo bằng cùng một thuật toán.

## 2. Phân biệt bốn khái niệm thường bị trộn lẫn

| Khái niệm | Câu hỏi mà nó trả lời | Ví dụ |
|---|---|---|
| User role mapping | Ai có role nào? | An được gán `course.edit` |
| Role scope mapping | Client hoặc client scope cho phép những role nào tham gia token? | `reader-web` chỉ cho `course.read` |
| Client scope | Nhóm cấu hình có thể áp dụng cho client và yêu cầu | Scope chứa mapper, role scope mapping và các thiết lập liên quan |
| Protocol mapper | Dữ liệu được chuyển thành claim hoặc attribute như thế nào? | Đưa client role vào `resource_access` |

Từ `scope` được dùng trong nhiều ngữ cảnh. Một chuỗi trong tham số OAuth `scope` không phải tự động là tên của một role và cũng không phải bằng chứng người dùng được cấp quyền tương ứng.

Ví dụ:

```text
scope=openid profile
```

Yêu cầu này không có nghĩa người dùng có role tên `profile`. Tương tự, client yêu cầu một optional scope mang tên `course-publish` không tự cấp cho người dùng role `course.publish`.

## 3. Mô hình tập hợp để suy luận

Có thể dùng mô hình khái niệm sau cho đường phát role tiêu chuẩn:

```text
U = các role hiệu lực của người dùng, đã xét composite
A = các role nằm trong phạm vi được phép của client và client scope áp dụng

Các role đủ điều kiện để phát ≈ U ∩ A
```

Ký hiệu gần bằng nhắc rằng token thực tế còn phụ thuộc mapper, loại token, cách biểu diễn claim và các tính năng đang dùng. Đây là mô hình để suy luận, không phải mã triển khai đầy đủ của mọi provider hoặc mapper.

Ví dụ:

```text
U = {course.read, course.edit, course.publish}
A_reader = {course.read}
A_editor = {course.read, course.edit}

Token cho reader-web: {course.read}
Token cho editor-web: {course.read, course.edit}
```

Cả hai token có thể đại diện cùng một người dùng, nhưng được phát cho hai client với phạm vi khác nhau. Điều này hỗ trợ nguyên tắc cấp tối thiểu: ứng dụng đọc nội dung không cần mang quyền xuất bản của người đang đăng nhập.

```mermaid
flowchart LR
    D[Role trực tiếp] --> U[Role hiệu lực của người dùng]
    G[Group và kế thừa] --> U
    C[Composite] --> U
    S[Scope của client và client scope áp dụng] --> F[Lựa chọn role đủ điều kiện]
    U --> F
    F --> M[Protocol mapper]
    M --> T[Token hoặc assertion]
    T --> A[Ứng dụng xác minh và thực thi quyền]
```

Không có bước nào trong sơ đồ thay thế việc kiểm tra quyền tại ứng dụng. Role trong token là dữ liệu đầu vào cho quyết định, không tự điều khiển mọi hành động nghiệp vụ.

## 4. Full Scope Allowed có tác dụng gì?

Cấu hình `Full Scope Allowed` quyết định client có bị giới hạn bởi danh sách role scope mapping theo cách thông thường hay không.

### 4.1. Khi bật

Client có thể nhận phạm vi role rộng của người dùng theo cơ chế phát role và mapper đang áp dụng. Nó không bị giới hạn chỉ còn các role được liệt kê riêng trong một danh sách allowlist hẹp.

Tuy nhiên, bật cấu hình này không có nghĩa:

- Người dùng được cấp thêm các role chưa có.
- Mọi claim luôn xuất hiện trong mọi loại token.
- Audience của mọi API tự được thêm đúng nhu cầu.
- Ứng dụng tự có quyền gọi mọi tài nguyên.

Một người dùng có nhiều role ở nhiều hệ thống có thể tạo token chứa nhiều thông tin hơn mức client cần. Điều này làm tăng phạm vi lộ thông tin và có thể gây rủi ro nếu ứng dụng phía sau chấp nhận token quá rộng hoặc kiểm tra audience không đúng.

### 4.2. Khi tắt

Cần cấu hình rõ những role nằm trong phạm vi của client, bao gồm các đóng góp từ client scope áp dụng. Đây là cách xây allowlist role cho từng mục đích sử dụng.

Nếu tắt mà không bổ sung mapping phù hợp, người dùng vẫn có thể có role trong realm nhưng token không chứa role ứng dụng đang đợi. Cách sửa là kiểm tra phạm vi cần thiết, không tự động bật lại phạm vi toàn bộ.

### 4.3. Không dùng như công tắc sửa mọi lỗi 403

Giả sử API từ chối vì đang đọc sai claim. Bật `Full Scope Allowed` có thể làm token thay đổi và che lấp lỗi, nhưng không sửa mô hình kiểm tra quyền.

Cần xác định lỗi thuộc lớp nào:

```text
Người dùng chưa có role?
Client chưa cho role vào phạm vi?
Client scope chưa được áp dụng?
Mapper không phát claim?
Token đang kiểm tra là token cũ?
API đọc sai role hoặc sai audience?
```

Mỗi nguyên nhân cần một thay đổi đúng phạm vi.

## 5. Client scope đóng góp vào phạm vi role như thế nào?

Client scope có thể chứa protocol mapper và role scope mapping. Khi scope được áp dụng cho một yêu cầu, cấu hình của nó tham gia quá trình xây token theo chính sách của Keycloak.

### 5.1. Default client scope

Default client scope được áp dụng mặc định cho client theo cấu hình, không cần người gọi liệt kê nó như một optional scope trong mỗi yêu cầu.

Cần kiểm tra nội dung của các default scope. Một scope dùng chung được mở rộng role hoặc thêm mapper có thể tác động tới nhiều client cùng sử dụng nó.

### 5.2. Optional client scope

Optional client scope được áp dụng khi client yêu cầu phù hợp và đáp ứng điều kiện sử dụng scope.

Ví dụ, `editor-web` có optional scope `course-publish`. Khi cần chức năng xuất bản, yêu cầu có thể bao gồm:

```text
scope=openid profile course-publish
```

Điều này chỉ yêu cầu áp dụng cấu hình scope. Người dùng vẫn phải có role thích hợp và toàn bộ điều kiện cấp token vẫn phải được đáp ứng.

Nếu client không được gắn optional scope đó, việc tự gõ thêm tên scope vào URL không tạo quyền mới. Tương tự, một scope đã gắn nhưng có điều kiện role không phù hợp với người dùng cũng không nên được coi là chắc chắn áp dụng chỉ vì đã được yêu cầu.

### 5.3. Role scope mapping còn có thể giới hạn ai sử dụng client scope

Khi một client scope có role scope mapping, Keycloak còn xét quan hệ giữa role hiệu lực của người dùng và role của scope để xác định scope có được phép áp dụng hay không. Vì vậy, cần kiểm tra cả hai câu hỏi:

1. Scope này có hiệu lực trong yêu cầu của người dùng hiện tại không?
2. Nếu có, các role nào trở thành đủ điều kiện để mapper phát?

Một scope không có role scope mapping không vì thế trở thành scope không có tác dụng; nó vẫn có thể cung cấp mapper hoặc thiết lập khác. Ngược lại, thêm role scope mapping vào scope dùng chung có thể thay đổi cả khả năng scope được áp dụng cho người dùng.

### 5.4. Dedicated client scope và cấu hình dùng chung

Tùy phiên bản, giao diện có thể trình bày cấu hình riêng của client trong dedicated client scope hoặc khu vực scope/mapper tương ứng. Cần phân biệt:

- Cấu hình chỉ dành cho một client.
- Client scope được chia sẻ giữa nhiều client.
- Default scope và optional scope thực sự gắn với client đó.

Không sửa một scope dùng chung chỉ để giải quyết nhu cầu riêng của một ứng dụng nếu thay đổi sẽ làm token của các ứng dụng khác rộng hơn dự kiến.

## 6. Realm role, client role và composite

### 6.1. Phạm vi role không bị giới hạn bởi client đang đăng nhập

Client `learning-web` có thể cần nhận role của client tài nguyên `course-api`. Client role của `course-api` không bắt buộc chỉ xuất hiện trong token khi chính `course-api` là bên khởi tạo đăng nhập.

Đây là mô hình thông thường khi frontend hoặc ứng dụng gọi API:

```text
Client khởi tạo đăng nhập: learning-web
Client biểu diễn API: course-api
Role cần phát: course-api:course.read
```

Vì vậy, kiểm tra đúng namespace của role rất quan trọng. Một role `read` của client `report-api` không phải role `read` của `course-api`.

### 6.2. Composite cần được mở rộng khi đánh giá

Giả sử role composite `course.author` chứa:

```text
course.read
course.edit
```

Nếu người dùng nhận composite, họ có thể có các role thành phần hiệu lực. Nếu phạm vi client cho phép một composite, cần đánh giá cả tác động của các thành phần mà composite mang theo, thay vì chỉ xem tên ngoài cùng.

Ví dụ thay đổi:

```text
Trước: course.author → course.read, course.edit
Sau:   course.author → course.read, course.edit, course.publish
```

Thêm `course.publish` có thể làm tăng quyền hiệu lực của nhiều người và làm thay đổi role xuất hiện trong token của các client cho phép phạm vi liên quan. Mức độ tác động phụ thuộc mapping thực tế, nhưng không thể coi đây là thay đổi tên gọi đơn thuần.

Để giữ phạm vi token hẹp, có thể chọn những role chức năng cụ thể cho client thay vì đưa vào một composite rộng mà thành phần thay đổi thường xuyên.

## 7. Mapper quyết định cách role được biểu diễn

Ngay cả khi role đủ điều kiện, mapper vẫn cần phát dữ liệu theo định dạng mà ứng dụng hiểu.

### 7.1. Ví dụ OIDC

Với cấu hình phù hợp, token cho `reader-web` có thể chứa:

```json
{
  "iss": "https://sso.example.com/realms/learning",
  "sub": "opaque-user-subject",
  "azp": "reader-web",
  "aud": "course-api",
  "scope": "openid profile",
  "resource_access": {
    "course-api": {
      "roles": ["course.read"]
    }
  }
}
```

Token cho cùng người dùng qua `editor-web` có thể chứa:

```json
{
  "iss": "https://sso.example.com/realms/learning",
  "sub": "opaque-user-subject",
  "azp": "editor-web",
  "aud": "course-api",
  "scope": "openid profile",
  "resource_access": {
    "course-api": {
      "roles": ["course.read", "course.edit"]
    }
  }
}
```

Hai đoạn JSON chỉ minh họa phần claim liên quan; chúng không phải JWT hoàn chỉnh. Giá trị thực tế và dạng chuỗi hay danh sách của một số claim phụ thuộc token được phát.

Các role không nhất thiết được liệt kê dưới claim `scope`. Claim `scope` và claim role là hai cơ chế biểu diễn khác nhau.

### 7.2. Realm role và client role thường ở vị trí khác nhau

Trong cấu hình mapper OIDC thường gặp:

```text
realm_access.roles
resource_access.<client-id>.roles
```

Ứng dụng đang tìm `course.edit` trong `realm_access.roles` có thể từ chối dù role đó nằm đúng trong `resource_access.course-api.roles`.

Nếu hệ thống dùng mapper đổi tên claim hoặc thay cấu trúc dữ liệu, ứng dụng phải dựa vào hợp đồng token của hệ thống đó. Không mặc định cấu trúc ví dụ luôn là cấu trúc của mọi realm.

### 7.3. Mapper đặc biệt cần được rà soát riêng

Mapper hardcoded hoặc tùy biến có thể tạo role/claim theo quy tắc khác. Một mapper đọc thuộc tính người dùng rồi phát thành quyền cũng tạo ranh giới tin cậy riêng.

Ví dụ, nếu người dùng tự sửa thuộc tính `accessLevel`, còn mapper biến giá trị đó thành role quản trị, allowlist role thông thường có thể không bảo vệ được mô hình như người thiết kế kỳ vọng. Phải kiểm soát nguồn dữ liệu và toàn bộ đường tạo claim.

### 7.4. Với SAML

Role có thể được ánh xạ thành attribute trong assertion theo cấu hình SAML mapper. Các khái niệm quyền hiệu lực, phạm vi được phép và biểu diễn dữ liệu vẫn cần tách biệt, nhưng không áp dụng nguyên dạng claim OIDC cho Service Provider SAML.

Service Provider phải xác minh assertion và đọc đúng attribute đã thỏa thuận. Có role trong Keycloak không tự động làm ứng dụng SAML nhận hoặc sử dụng role đó.

## 8. Role, audience và client khởi tạo là ba thông tin khác nhau

Trong ví dụ OIDC:

```text
azp = reader-web
  → client được gắn với việc yêu cầu token theo ngữ cảnh phát hành

aud = course-api
  → tài nguyên dự kiến sử dụng token

resource_access.course-api.roles = [course.read]
  → role được biểu diễn trong phạm vi course-api
```

Ứng dụng không nên chỉ tìm chuỗi `course.read` rồi chấp nhận token. API cần xác minh chữ ký, issuer, thời hạn, audience và các điều kiện phù hợp trước khi tin claim.

Role của `course-api` xuất hiện trong token không phải lý do bỏ qua kiểm tra `aud`. Ngược lại, có `course-api` trong `aud` không tự cấp role `course.edit` cho người dùng.

Keycloak có thể dùng mapper để xác định hoặc bổ sung audience, bao gồm cách suy ra audience từ role trong một số cấu hình. Tuy nhiên, audience là cấu hình cần kiểm tra rõ ràng, không phải điều được bảo đảm chỉ bằng việc tạo role hoặc role scope mapping.

Một API bỏ qua audience có thể chấp nhận token được phát trong ngữ cảnh khác và làm suy yếu mục tiêu giới hạn quyền theo client.

## 9. Ví dụ thiết kế hoàn chỉnh

### 9.1. Yêu cầu

Nền tảng đào tạo có:

- `reader-web`: đọc khóa học.
- `editor-web`: đọc và biên soạn nội dung.
- `publisher-web`: hỗ trợ quy trình xuất bản.
- `course-api`: API kiểm tra quyền trên khóa học.

Role của `course-api`:

```text
course.read
course.edit
course.publish
```

Người dùng:

```text
An:   course.read, course.edit, course.publish
Bình: course.read, course.edit
Chi:  course.read
```

### 9.2. Phạm vi client mong muốn

| Client | Role được phép nhận trong mô hình này |
|---|---|
| `reader-web` | `course.read` |
| `editor-web` | `course.read`, `course.edit` |
| `publisher-web` | `course.read`, `course.publish` |

Thiết lập phạm vi hẹp cần được kết hợp với mapper và audience phù hợp cho `course-api`.

### 9.3. Kết quả dự kiến

| Người dùng | `reader-web` | `editor-web` | `publisher-web` |
|---|---|---|---|
| An | read | read, edit | read, publish |
| Bình | read | read, edit | read |
| Chi | read | read | read |

Bảng viết ngắn tên role cho dễ so sánh. Nó giả định các client đều có thể được người dùng truy cập theo chính sách đăng nhập và mapper hoạt động như thiết kế.

Client `publisher-web` được nhận role xuất bản không có nghĩa Bình và Chi được xuất bản. Giao diện có thể cho họ đăng nhập rồi hiển thị trạng thái thiếu quyền; nếu sản phẩm muốn cấm vào client ngay từ đầu, cần chính sách truy cập client riêng. Role scope mapping không tự là một danh sách người được phép đăng nhập.

### 9.4. Giới hạn ở phía tài nguyên

Dù An có `course.edit`, API vẫn cần kiểm tra An được sửa khóa học cụ thể nào. Role không tự biểu diễn đầy đủ tenant, quyền sở hữu, trạng thái tài liệu hoặc yêu cầu phê duyệt.

Một token có phạm vi role đúng vẫn có thể bị sử dụng sai nếu API chỉ kiểm tra role mà bỏ qua quyền trên tài nguyên.

## 10. Cấu hình theo trình tự có thể kiểm chứng

### Bước 1: Xác định hợp đồng phân quyền

Liệt kê role nào có ý nghĩa đối với từng API, client nào cần mang role nào và ứng dụng sẽ đọc claim ở đâu. Xác định riêng audience và điều kiện tài nguyên.

### Bước 2: Gán role cho người dùng theo chính sách

Dùng mapping trực tiếp, group hoặc composite phù hợp. Kiểm tra quyền hiệu lực trước khi xử lý phạm vi token. Nếu người dùng không có role, chỉnh role scope mapping của client sẽ không giải quyết việc thiếu quyền gốc.

### Bước 3: Giới hạn phạm vi client

Trong cấu hình scope của client, tắt `Full Scope Allowed` khi thiết kế yêu cầu allowlist rõ ràng và thêm các role cần thiết. Kiểm tra cả role đến từ dedicated scope và client scope dùng chung.

Tên menu có thể thay đổi theo phiên bản. Điều quan trọng là xác định đúng nơi cấu hình role scope mapping, không nhầm sang role mapping của người dùng hoặc phần định nghĩa role.

### Bước 4: Kiểm tra default và optional client scope

Xác nhận scope nào được gắn, scope nào áp dụng mặc định và scope nào cần yêu cầu. Nếu scope có điều kiện role, kiểm tra tài khoản thử nghiệm có được sử dụng scope đó không.

### Bước 5: Kiểm tra mapper và loại token

Xác nhận mapper phát role vào access token hoặc assertion mà tài nguyên thực sự sử dụng. Không kiểm tra ID token rồi kết luận access token có cùng dữ liệu.

Nếu API cần token truy cập, không thay bằng ID token chỉ vì ID token tình cờ có role mà frontend đang nhìn thấy.

### Bước 6: Đánh giá và phát token thật

Dùng chức năng đánh giá client scope/token nếu phiên bản cung cấp để xem cấu hình dự kiến. Sau đó thực hiện luồng đăng nhập hoặc cấp token thật với đúng client, đúng người dùng và đúng tập scope.

Công cụ đánh giá giúp giải thích cấu hình nhưng không thay thế việc kiểm tra hành vi end-to-end của ứng dụng. Request thực tế có thể dùng scope, phiên hoặc luồng khác với lựa chọn trong màn hình đánh giá.

### Bước 7: Xác nhận tại API

Thử một thao tác được phép và một thao tác bị từ chối. Nếu mọi thao tác đều thành công, chưa đủ bằng chứng rằng mô hình giới hạn role đang hoạt động.

## 11. Chẩn đoán lỗi “người dùng có role nhưng token không có”

Nên đi theo thứ tự từ nguồn quyền đến nơi thực thi:

1. **Đúng realm và tài khoản chưa?** Email giống nhau có thể xuất hiện trong nhiều realm.
2. **Đúng role và namespace chưa?** `admin` của hai client là hai role khác nhau.
3. **Role có hiệu lực không?** Kiểm tra mapping trực tiếp, group cha, composite và nguồn đồng bộ.
4. **Client nào đang yêu cầu token?** Đừng chỉ nhìn API đích mà bỏ qua client khởi tạo.
5. **Full Scope Allowed và role scope mapping đang thế nào?** Xem phạm vi thực sự áp dụng.
6. **Client scope có được gắn, yêu cầu và cho phép áp dụng không?** Phân biệt default và optional.
7. **Mapper có phát vào loại token đang kiểm tra không?** Xem đúng access token hoặc assertion.
8. **Có đang xem token cũ không?** Token đã ký không thay đổi khi cấu hình được sửa.
9. **Ứng dụng có đọc đúng claim không?** Kiểm tra đường dẫn, namespace và cách xử lý danh sách role.
10. **Lỗi thực sự có phải thiếu role không?** Audience, chữ ký, issuer, thời hạn hoặc quyền tài nguyên đều có thể gây từ chối.

Không gửi token production lên trang giải mã bên ngoài để chẩn đoán. Có thể kiểm tra claim bằng công cụ nội bộ hoặc môi trường thử nghiệm, giữ token và dữ liệu cá nhân trong phạm vi kiểm soát.

## 12. Vì sao role không mong muốn lại xuất hiện?

Nếu token rộng hơn dự kiến, kiểm tra:

- Client vẫn bật `Full Scope Allowed`.
- Default client scope dùng chung có role scope mapping hoặc mapper rộng.
- Optional scope nhạy cảm đã được yêu cầu trong luồng đang kiểm tra.
- Composite được mở rộng sau lần cấu hình gần nhất.
- Người dùng nhận role qua group khác hoặc group cha.
- Mapper hardcoded hoặc tùy biến phát claim ngoài đường role tiêu chuẩn.
- Người kiểm tra đang xem token của client khác.
- Ứng dụng đang hợp nhất quyền từ một nguồn riêng ngoài Keycloak.

Đừng gỡ role gốc của người dùng chỉ để làm token của một client hẹp hơn, nếu role đó vẫn hợp lệ với client khác. Cần sửa đúng phạm vi biểu diễn của client hoặc hợp đồng token.

## 13. Thay đổi scope không viết lại token cũ

Ví dụ:

```text
11:00  An nhận token chứa course.read và course.edit
11:01  Quản trị viên bỏ course.edit khỏi phạm vi của reader-web
11:02  An vẫn giữ token được phát lúc 11:00
```

Token cũ không tự mất claim `course.edit`. Hiệu lực truy cập còn phụ thuộc thời hạn token, kiểm tra trạng thái và cơ chế thu hồi của tài nguyên.

Khi thay đổi scope để giảm quyền, cần có kế hoạch áp dụng cho token mới và xử lý token cũ nếu yêu cầu có tính khẩn cấp. Không mặc định bấm lưu cấu hình đã thu hồi tức thì mọi quyền đang lưu trong JWT ở các thiết bị.

Tương tự, thêm role vào scope không làm token cũ tự có role mới. Khi kiểm thử, phải kiểm tra thời điểm phát hành và bảo đảm đang dùng token được cấp sau thay đổi.

## 14. Trường hợp machine-to-machine

Với client credentials, cần phân biệt:

- Role được gán cho service account của client.
- Phạm vi role mà client được phép nhận.
- Mapper và audience của token được phát.

Việc client có thông tin xác thực hợp lệ không tự cấp mọi role trong realm. Trong đường cấp token tiêu chuẩn, service account phải có role thích hợp và phạm vi của client phải cho phép biểu diễn role đó.

Không dùng role của một người quản trị realm làm mẫu rồi sao chép toàn bộ sang service account chỉ để một API hết báo thiếu quyền. Xác định quyền máy cần dùng và giới hạn cả mapping lẫn phạm vi token.

Service account cũng không phải bằng chứng người dùng cuối đã phê duyệt một thao tác. Nếu hệ thống cần phân biệt thao tác nhân danh máy với thao tác nhân danh con người, hợp đồng token và kiểm toán phải thể hiện đúng ngữ cảnh đó.

## 15. Rà soát và kiểm thử trước khi vận hành

Một ma trận kiểm thử hữu ích gồm cả người có và người không có role, kết hợp với client có và không có scope tương ứng.

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Người có role, client cho phép role, mapper đúng | Token có role trong đúng claim |
| Người có role, client loại role khỏi phạm vi | Token không phát role đó qua mapper tiêu chuẩn |
| Người không có role, client cho phép role | Không tự tạo quyền cho người dùng |
| Optional scope không được yêu cầu | Không áp dụng như một optional scope đã được yêu cầu |
| Optional scope được yêu cầu nhưng không gắn cho client | Không phát sinh quyền chỉ từ tên scope |
| Client scope có điều kiện role không phù hợp | Không giả định scope vẫn áp dụng |
| Composite thay đổi | Phát hiện thay đổi quyền và phạm vi token liên quan |
| Mapper thay vị trí claim | Ứng dụng xử lý đúng hợp đồng hoặc từ chối rõ ràng |
| Token có role nhưng sai audience | API từ chối token |
| Thu hẹp scope khi còn token cũ | Hành vi phù hợp với chính sách thời hạn và thu hồi |
| Service account thiếu role | Client credentials không tự cấp quyền thiếu |
| Hai tenant dùng chung role chức năng | API vẫn bảo vệ phạm vi dữ liệu theo tenant |

Khi rà soát định kỳ, nên kiểm tra cả quyền hiệu lực của người dùng lẫn phạm vi token của các client. Chỉ kiểm tra một phía có thể bỏ sót việc client nhận quá nhiều thông tin hoặc việc người dùng vẫn giữ quyền qua đường cấp khác.

Người dùng có role trả lời câu hỏi về quyền của danh tính. Client được phép nhận role trả lời câu hỏi về quyền nào được mang theo trong ngữ cảnh sử dụng cụ thể. Token chỉ trở thành cơ sở đáng tin cho truy cập khi tài nguyên xác minh đúng token và tiếp tục kiểm tra quyền trên dữ liệu mà yêu cầu đang tác động.