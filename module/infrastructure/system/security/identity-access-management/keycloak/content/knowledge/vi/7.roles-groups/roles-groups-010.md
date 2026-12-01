# Kiểm tra quyền hiệu lực của người dùng

Một người dùng có thể không được gán role trực tiếp nhưng vẫn nhận quyền qua group, group cha và composite role. Ngược lại, người dùng có role trong Keycloak nhưng token cho một client cụ thể có thể không chứa role đó. Ngay cả khi token chứa role, ứng dụng vẫn có thể từ chối vì tài nguyên thuộc tenant khác hoặc chưa đáp ứng điều kiện nghiệp vụ.

Vì vậy, kiểm tra quyền hiệu lực cần đi từ **nguồn cấp quyền**, qua **bằng chứng xác thực được phát hành**, tới **quyết định truy cập trên một tài nguyên cụ thể**. Chỉ nhìn một màn hình role mapping hoặc giải mã một token chưa đủ để kết luận người dùng được làm gì.

Bài học thuộc chương **Roles và groups**, hướng dẫn một quy trình kiểm tra có thể giải thích và kiểm chứng trong hệ thống dùng Keycloak làm nền tảng danh tính tập trung. Nội dung áp dụng cho OIDC, SAML và các ứng dụng ở nhiều nền tảng, không phụ thuộc ngôn ngữ hay framework bảo mật của ứng dụng.

## 1. Quyền hiệu lực phải được đặt trong ngữ cảnh

Câu hỏi `An có quyền sửa không?` còn thiếu thông tin. Câu hỏi đầy đủ hơn là:

> Tại thời điểm kiểm tra, An dùng client nào, với token hoặc phiên nào, để sửa khóa học nào, trong tenant nào và ở trạng thái nghiệp vụ nào?

Có ít nhất ba lớp cần phân biệt:

| Lớp kiểm tra | Câu hỏi | Bằng chứng phù hợp |
|---|---|---|
| Role hiệu lực trong Keycloak | Danh tính nhận role nào từ các quan hệ cấp quyền? | Role mapping trực tiếp, group, kế thừa, composite, dữ liệu provider |
| Quyền được biểu diễn cho client | Token hoặc assertion hiện tại mang role, scope hoặc permission nào? | Token đã được xác minh, client scope, mapper, audience, thời điểm phát hành |
| Quyết định tại tài nguyên | Với ngữ cảnh yêu cầu này, hành động có được cho phép không? | Chính sách và log quyết định, dữ liệu tài nguyên, kết quả yêu cầu thực tế |

Ba lớp phải liên kết được với nhau. Nếu không, một bản kiểm tra có thể kết luận quyền đã thu hồi trong khi API vẫn đang tin token cũ, hoặc kết luận thiếu quyền trong khi ứng dụng còn cấp quyền từ cơ sở dữ liệu riêng.

## 2. Xác định đúng danh tính trước khi truy vấn

### 2.1. Chốt môi trường, realm và mã tài khoản

Trước khi kiểm tra, ghi nhận:

- Môi trường: production, staging hay phòng thực hành.
- Realm và quan hệ tenant nếu có.
- Mã người dùng trong Admin API.
- Client khởi tạo đăng nhập hoặc yêu cầu token.
- API hoặc Service Provider đích.
- Hành động và tài nguyên cần kiểm tra.
- Thời điểm quan sát và mã yêu cầu để đối chiếu log.

Không chỉ tìm bằng tên hiển thị. Email hoặc username có thể thay đổi, xuất hiện ở nhiều realm hoặc được tái sử dụng sau khi tài khoản cũ bị xóa.

### 2.2. Định danh quản trị và subject có thể khác nhau

Trong OIDC, ứng dụng thường liên kết danh tính bằng cặp `iss` và `sub`. Không mặc định `sub` luôn bằng `user-id` trong Admin API: cấu hình mapper hoặc subject có thể tạo biểu diễn khác cho client.

Với SAML, cần xem issuer, `NameID`, định dạng và chính sách ánh xạ mà Service Provider sử dụng. Không ghép tài khoản chỉ vì một attribute email giống nhau.

Ví dụ hồ sơ kiểm tra:

```text
Môi trường: staging
Realm: learning
Admin user-id: <confirmed-user-id>
OIDC issuer: https://sso.example.com/realms/learning
OIDC subject: <subject-observed-for-this-client>
Client đăng nhập: editor-web
API đích: course-api
Hành động: sửa khóa học course-417
Tenant tài nguyên: company-a
```

Việc kiểm tra phải giữ nguyên đối tượng đích từ đầu đến cuối. Không lấy token của một người khác có cùng nhóm quyền rồi coi đó là bằng chứng cho người dùng đang điều tra.

## 3. Lập bản đồ toàn bộ nguồn role

### 3.1. Role trực tiếp

Đây là role được gán thẳng cho người dùng. Cần giữ đầy đủ namespace:

```text
Realm role: employee
Client role: course-api:course.read
```

Hai client cùng có role tên `admin` không có nghĩa hai role tương đương. Tên role riêng lẻ không đủ để kiểm toán.

### 3.2. Role qua group và group cha

Một người dùng có thể thuộc nhiều group. Role được cấp từ các group và các group cha liên quan có thể trở thành role hiệu lực của người đó.

```text
/company
│   role: employee
└── /content-team
        role: course-api:course.edit
```

Nếu An thuộc `/company/content-team`, cần kiểm tra cả role tại group con lẫn group cha. Chỉ xem mapping trên hồ sơ người dùng có thể bỏ sót hai nguồn này.

### 3.3. Composite role

Composite mở rộng một role thành các role thành phần:

```text
course-api:course.author
├── course-api:course.read
└── course-api:course.edit
```

Nếu An nhận `course.author`, cần tính cả `course.read` và `course.edit`. Composite lồng nhiều mức cần được mở rộng tới khi không còn role mới.

Khi xây công cụ phân tích, dùng tập đã thăm để tránh duyệt lặp và phân biệt role bằng định danh có phạm vi, không chỉ bằng tên.

### 3.4. Mặc định, federation và đồng bộ

Role mặc định, group mặc định và nguồn cấp phát có thể tạo hoặc duy trì các quan hệ cấp quyền. Cần truy vết chúng về mapping cụ thể đang tồn tại.

Với tài khoản liên bang hoặc mapper từ IdP, kiểm tra thêm:

- Nguồn nào có thẩm quyền đối với quan hệ này?
- Khi nào đồng bộ hoặc đăng nhập cập nhật lại mapping?
- Một thay đổi thủ công có bị ghi đè không?
- Có provider tùy chỉnh tham gia tính quyền không?

Một role vừa bị gỡ rồi xuất hiện lại có thể do đồng bộ nguồn, không phải do thao tác xóa không được lưu.

## 4. Tính tập role và giữ lại nguồn cấp

Đối với mô hình role mapping thông thường, có thể suy luận:

```text
D = role trực tiếp của người dùng
G = role từ các group của người dùng và các group cha
R = mở rộng composite(D ∪ G)
```

`R` là tập role hiệu lực theo mô hình đó. Công thức không mô tả toàn bộ quyền nghiệp vụ hay mọi provider tùy chỉnh, nhưng giúp tránh bỏ sót các nguồn cấp phổ biến.

Chỉ tính tập role là chưa đủ khi cần thu hồi quyền. Nên lưu cả đường cấp:

| Role hiệu lực | Đường cấp thứ nhất | Đường cấp khác |
|---|---|---|
| `employee` | Group cha `/company` | Có thể còn mapping khác |
| `course.read` | Role trực tiếp | Composite từ group `course-authors` |
| `course.edit` | Composite từ group `course-authors` | Không có trong ví dụ |
| `course.publish` | Group `course-publishers` | Không có trong ví dụ |

Nếu gỡ role trực tiếp `course.read`, role vẫn còn qua composite. Một báo cáo chỉ ghi `đã xóa mapping thành công` sẽ không giải thích được việc An tiếp tục đọc khóa học.

Logic khái niệm cho công cụ truy vết:

```text
roots = directUserRoles
      + rolesOfUserGroupsAndAncestors

queue = roots with provenance
visited = empty set

while queue is not empty:
    role, sourcePath = take(queue)
    recordProvenance(role, sourcePath)
    if role.id has not been expanded:
        mark role.id as expanded
        add composite children to queue with extended sourcePath
```

Công cụ cần ghi nhận nhiều nguồn của cùng một role, kể cả khi chỉ mở rộng định nghĩa role một lần. Một tập kết quả không trùng lặp giúp đếm role, còn bản đồ nguồn cấp giúp giải thích và thu hồi.

## 5. Kiểm tra qua Admin Console

Quy trình tham khảo:

1. Chọn đúng realm và xác nhận người dùng bằng mã định danh.
2. Mở khu vực role mapping để xem role được gán.
3. Dùng chế độ hiển thị role kế thừa hoặc hiệu lực mà phiên bản cung cấp.
4. Kiểm tra tư cách thành viên group và các group cha.
5. Mở định nghĩa các composite liên quan khi cần giải thích nguồn.
6. Đối chiếu role realm và role của từng client.

Tên menu, bộ lọc và cách hiển thị có thể khác giữa các phiên bản. Cần phân biệt danh sách role trực tiếp với danh sách đã mở rộng; một role xuất hiện ở danh sách hiệu lực không có nghĩa nó được gán trực tiếp.

Không thay đổi cấu hình chỉ để xem điều gì sẽ xảy ra khi đang điều tra production. Trước hết thu thập trạng thái hiện tại và tái hiện trong môi trường kiểm soát nếu cần.

## 6. Kiểm tra qua Admin REST API

Các ví dụ sau dùng placeholder và chỉ thực hiện truy vấn. Địa chỉ thực tế cần đúng hostname, context path và realm. Danh tính gọi API phải có quyền đọc phù hợp với mô hình quản trị đang dùng.

### 6.1. Đọc người dùng và role mapping

```http
GET /admin/realms/{realm}/users/{user-id} HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

```http
GET /admin/realms/{realm}/users/{user-id}/role-mappings HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Endpoint mapping giúp kiểm tra các quan hệ gán role mà nó trả về. Không coi một danh sách mapping trực tiếp là bản liệt kê đầy đủ mọi role nhận qua group và composite.

### 6.2. Đọc realm role hiệu lực

```http
GET /admin/realms/{realm}/users/{user-id}/role-mappings/realm/composite HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Endpoint dạng `composite` phục vụ xem tập role hiệu lực có xét mở rộng composite. Khi cần giải thích tại sao role xuất hiện, vẫn phải đối chiếu nguồn gán và group, vì tập kết quả không thay thế một sơ đồ nguồn cấp.

### 6.3. Đọc client role hiệu lực

Trước hết xác định mã nội bộ của client:

```http
GET /admin/realms/{realm}/clients?clientId=course-api HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Sau khi xác nhận kết quả, dùng mã `id` nội bộ của client ở `{client-uuid}`:

```http
GET /admin/realms/{realm}/users/{user-id}/role-mappings/clients/{client-uuid}/composite HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Không thay `{client-uuid}` bằng chuỗi `course-api` nếu endpoint yêu cầu mã nội bộ. Cũng không dùng mã client lấy từ realm hoặc môi trường khác.

### 6.4. Đọc tư cách thành viên group

```http
GET /admin/realms/{realm}/users/{user-id}/groups HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Khi hệ thống có nhiều kết quả, công cụ kiểm tra phải xử lý phân trang theo API của phiên bản đang dùng. Sau đó truy vết group cha và role mapping liên quan bằng giao diện hoặc endpoint phù hợp.

### 6.5. Diễn giải lỗi đúng cách

- `401` cho thấy yêu cầu chưa được xác thực hợp lệ.
- `403` cho thấy danh tính quản trị không được phép thực hiện thao tác tương ứng.
- `404` cần được đối chiếu với realm, định danh và đường dẫn, không mặc định là người dùng không có quyền.
- Danh sách rỗng từ một endpoint chỉ trả lời phạm vi mà endpoint đó biểu diễn.

Không nâng công cụ kiểm tra thành quản trị viên toàn quyền chỉ vì thiếu một quyền đọc. Xác định đúng phạm vi quan sát cần thiết và phân quyền theo mô hình quản trị của triển khai.

## 7. Kiểm tra quyền thực sự xuất hiện trong token

### 7.1. Dùng đúng client, người dùng và thời điểm

Sau khi xác nhận role hiệu lực trong Keycloak, phát token theo luồng thật của client đang gặp vấn đề. Ghi nhận thời điểm phát hành để phân biệt token trước và sau một thay đổi.

Một token đã ký không tự được cập nhật khi role mapping hoặc client scope thay đổi. Dùng token cũ để kiểm tra cấu hình mới có thể tạo kết luận sai theo cả hai hướng.

### 7.2. Giải mã không đồng nghĩa xác minh

Đọc payload của JWT chỉ cho biết chuỗi token đang chứa gì. Trước khi tin dữ liệu, bên sử dụng cần xác minh chữ ký và những điều kiện phù hợp như:

- Issuer có đúng hệ thống được tin cậy không?
- Audience có bao gồm API đích không?
- Token còn trong thời gian hiệu lực không?
- Loại token có phù hợp để gọi tài nguyên không?
- Thuật toán và khóa xác minh có tuân theo cấu hình tin cậy không?

Không dùng ID token thay access token để gọi API chỉ vì ID token có thông tin người dùng dễ đọc. Không gửi token thật lên công cụ giải mã công khai khi chẩn đoán.

### 7.3. Đọc đúng namespace role

Một cấu trúc OIDC thường gặp, khi mapper được cấu hình tương ứng:

```json
{
  "iss": "https://sso.example.com/realms/learning",
  "sub": "opaque-user-subject",
  "azp": "editor-web",
  "aud": "course-api",
  "realm_access": {
    "roles": ["employee"]
  },
  "resource_access": {
    "course-api": {
      "roles": ["course.read", "course.edit"]
    }
  }
}
```

Đây là phần claim minh họa, không phải JWT hoàn chỉnh hay cấu trúc bắt buộc cho mọi realm. Với hợp đồng này, `course.edit` phải được tìm trong `resource_access.course-api.roles`, không phải tùy ý tìm chuỗi ở bất kỳ vị trí nào.

Client khởi tạo `editor-web`, audience `course-api` và namespace role `course-api` có ý nghĩa khác nhau. Cùng một role của người dùng có thể được phát cho client này nhưng bị loại khỏi token của client khác.

### 7.4. Kiểm tra phạm vi và mapper

Nếu role có hiệu lực nhưng không có trong token, kiểm tra:

1. `Full Scope Allowed` và role scope mapping của client.
2. Dedicated scope và client scope dùng chung.
3. Default scope và optional scope thực sự áp dụng trong yêu cầu.
4. Điều kiện role để scope được sử dụng nếu có.
5. Protocol mapper và loại token mà mapper phát dữ liệu vào.
6. Mapper tùy biến hoặc hardcoded ảnh hưởng tới claim.

Client được phép nhận một role không tự cấp role đó cho người dùng. Ngược lại, người dùng có role không buộc mọi client phải nhận nó.

### 7.5. Với SAML

Kiểm tra assertion được phát cho đúng Service Provider, đúng người dùng và đúng thời điểm. Xác minh chữ ký, issuer, audience, thời gian và điều kiện theo cấu hình SAML của hệ thống.

Role có thể được ánh xạ vào attribute với tên và định dạng riêng. Không áp dụng đường dẫn claim OIDC như `resource_access` cho một assertion SAML nếu hợp đồng thực tế không dùng cách biểu diễn đó.

## 8. Kiểm tra quyết định trên tài nguyên

Có role `course.edit` chưa trả lời đầy đủ câu hỏi An được sửa khóa học nào.

Ví dụ chính sách:

```text
Cho sửa khóa học nếu:
- token hợp lệ cho course-api;
- người dùng có course.edit;
- người dùng thuộc tenant sở hữu khóa học;
- tài nguyên đang ở trạng thái cho phép chỉnh sửa;
- đáp ứng điều kiện xác thực bổ sung nếu đây là thao tác nhạy cảm.
```

Nếu khóa học thuộc tenant B còn An chỉ được tham gia tenant A, API cần từ chối dù role chức năng đúng.

### 8.1. Nguồn quyền có thể nằm ngoài role Keycloak

Ứng dụng có thể còn dùng:

- Quan hệ chủ sở hữu trong cơ sở dữ liệu.
- Danh sách thành viên dự án hoặc tổ chức.
- Chính sách theo trạng thái giao dịch.
- Cấp độ xác thực hoặc độ mới của lần xác thực.
- Dịch vụ quyết định quyền riêng.

Cần kiểm kê các nguồn này. Nếu ứng dụng cấp quyền từ một bảng riêng, gỡ role trong Keycloak không nhất thiết đủ để thu hồi toàn bộ khả năng truy cập.

### 8.2. Khi dùng Keycloak Authorization Services

Nếu resource server được cấu hình dùng Authorization Services, quyết định có thể kết hợp resource, scope và các policy theo cấu hình. Công cụ đánh giá chính sách của phiên bản đang dùng có thể hỗ trợ giải thích một tình huống.

Tuy nhiên, đánh giá mô phỏng cần đúng người dùng, resource, scope và ngữ cảnh. Kết quả mô phỏng không chứng minh mọi yêu cầu thực tế đều sử dụng cùng đầu vào hoặc cùng cơ chế thực thi.

Nếu token chứa permission, chẳng hạn trong cấu trúc `authorization.permissions` theo luồng được triển khai, cần kiểm tra permission đó đối với đúng resource và scope. Không quy đổi mọi permission thành một role chung, và không mặc định mọi token Keycloak đều là token có permission kiểu này.

### 8.3. Introspection không phải câu trả lời đầy đủ về quyền

Kết quả `active: true` từ introspection không đồng nghĩa được phép sửa mọi tài nguyên. Nó là dữ liệu về trạng thái token theo endpoint và cấu hình tương ứng; ứng dụng vẫn phải kiểm tra audience, quyền và ngữ cảnh cần thiết.

Nếu có cache introspection hoặc cache quyết định quyền, thời gian cache cũng ảnh hưởng độ mới của kết quả kiểm tra.

## 9. Quy trình điều tra khi người dùng bị từ chối

Ví dụ: An đáng lẽ được sửa khóa học nhưng nhận `403`.

### Bước 1: Tái hiện đúng yêu cầu

Dùng đúng client, người dùng và tài nguyên. Ghi mã tương quan để đối chiếu log. Không chỉ gọi một endpoint bất kỳ rồi suy luận cho toàn bộ ứng dụng.

### Bước 2: Xác định điểm từ chối

Kiểm tra yêu cầu bị từ chối ở gateway, API, bộ kiểm tra token hay chính sách nghiệp vụ. Mã HTTP là dấu hiệu hữu ích nhưng không đủ để xác định nguyên nhân; một số hệ thống có thể cố ý trả mã khác để hạn chế lộ thông tin tài nguyên.

### Bước 3: Kiểm tra role hiệu lực

Nếu thiếu `course.edit`, truy vết mapping, group, composite và nguồn cấp phát. Xác định quyền thiếu là cấu hình sai hay người dùng thực sự chưa được phê duyệt.

### Bước 4: Kiểm tra token

Nếu role hiệu lực có, xem scope và mapper. Kiểm tra token mới và vị trí claim. Đối chiếu issuer, audience, thời hạn và loại token.

### Bước 5: Kiểm tra điều kiện tài nguyên

Nếu token đúng, kiểm tra tenant, chủ sở hữu, trạng thái khóa học và các policy bổ sung. Không mở rộng role để vượt qua một điều kiện tài nguyên đang hoạt động đúng.

### Bước 6: Sửa đúng lớp và thử lại

Sau thay đổi, thử một thao tác được phép và một thao tác cần tiếp tục bị chặn. Nếu chỉ thử trường hợp thành công, có thể đã giải quyết lỗi bằng cách cấp quyền quá rộng.

## 10. Quy trình điều tra khi người dùng được phép ngoài dự kiến

Ví dụ: đã gỡ role trực tiếp `course.publish`, nhưng An vẫn xuất bản được.

Cần kiểm tra theo các nhánh:

```text
An còn role hiệu lực không?
├── Có → truy đường cấp còn lại: group, cha, composite, mặc định, đồng bộ
└── Không
    ├── Token cũ còn role?
    ├── Ứng dụng dùng cache hoặc phiên quyền cũ?
    ├── Nguồn quyền khác còn cho phép?
    ├── API kiểm tra sai claim hoặc sai audience?
    └── Có đường xử lý bỏ qua kiểm tra quyền?
```

Thêm một role tên `deny-publish` không tự phủ định `course.publish` trong mô hình role mapping cộng quyền thông thường. Nếu cần từ chối theo điều kiện, phải có chính sách được thực thi thực sự.

Nếu yêu cầu thu hồi có tính khẩn cấp, cần xử lý truy cập đang tồn tại theo thiết kế của hệ thống, bao gồm phiên, refresh token, access token cũ và cache ứng dụng. Không chờ một cuộc rà soát mapping hoàn tất mới thực hiện các bước ngăn truy cập đã được quy trình ứng phó cho phép.

## 11. So sánh trước và sau thay đổi

Nên lưu snapshot tối thiểu phục vụ yêu cầu kiểm tra:

```text
Định danh đích và ngữ cảnh client
Role hiệu lực trước thay đổi
Nguồn của các role liên quan
Thay đổi được thực hiện
Role hiệu lực sau thay đổi
Claim từ token phát sau thay đổi
Kết quả yêu cầu được phép và bị từ chối
Thời điểm và mã tương quan
```

Không cần lưu toàn bộ token hoặc toàn bộ hồ sơ cá nhân vào biên bản để chứng minh một role đã thay đổi. Có thể ghi dữ liệu đã chọn lọc, thời điểm và tham chiếu log trong hệ thống được bảo vệ.

Đối với thay đổi group cha hoặc composite, snapshot một người dùng có thể không đủ. Cần đánh giá các thành viên và client bị ảnh hưởng, thử tài khoản đại diện và có cách phát hiện chênh lệch ngoài dự kiến.

## 12. Phiên, cache và môi trường nhiều node

Trong hệ thống phân tán, có nhiều trạng thái với thời điểm cập nhật khác nhau:

- Dữ liệu role và group trong kho danh tính.
- Dữ liệu từ provider liên bang hoặc đồng bộ ngoài.
- Cache tại các thành phần IAM.
- Token đang nằm trên client.
- Cookie và quyền được cache trong ứng dụng.
- Cache quyết định ở gateway hoặc dịch vụ phân quyền.

Khi kiểm tra qua load balancer, cần dùng đường truy cập mà người dùng thật đang sử dụng. Nếu cùng điều kiện nhưng kết quả thay đổi giữa các yêu cầu, điều tra node xử lý, cache, thời điểm token và phiên bản cấu hình trước khi kết luận do role.

Đọc lại quyền ở Keycloak không viết lại token cũ. Đăng xuất cũng không phải cam kết mọi API xác minh JWT cục bộ sẽ từ chối access token đang còn hạn. Mức thu hồi cần được thiết kế và kiểm chứng theo yêu cầu của từng tài nguyên.

Không sửa trực tiếp cơ sở dữ liệu Keycloak để làm kết quả kiểm tra khớp mong muốn. Cách này có thể bỏ qua logic provider, cache và cơ chế quản trị được hỗ trợ.

## 13. Kiểm tra service account

Trong luồng machine-to-machine, principal đang sử dụng có thể là service account của client thay vì một người dùng cuối.

Cần xác nhận:

1. Token thực sự được phát theo client credentials hay một luồng khác.
2. Service account nào tương ứng với client đó.
3. Role hiệu lực được gán cho service account.
4. Role scope mapping và mapper của client.
5. Audience và điều kiện truy cập tại API.

Một tài khoản quản trị con người có quyền gọi API không chứng minh service account cũng có quyền đó. Ngược lại, token của máy có quyền thao tác không phải bằng chứng người dùng cuối đã được cấp hoặc đã phê duyệt cùng hành động.

## 14. Ma trận kiểm tra thực hành

Một bộ kiểm tra nên có cả trường hợp được phép và bị từ chối, đồng thời xét nhiều đường cấp.

| Tình huống | Điều cần chứng minh |
|---|---|
| Người dùng chỉ có role trực tiếp | Nguồn cấp và claim đúng như thiết kế |
| Không có role trực tiếp nhưng nhận qua group | Quyền hiệu lực vẫn được nhận diện |
| Nhận role từ group cha | Không bỏ sót ảnh hưởng của cấu trúc group |
| Nhận role qua composite lồng | Tập role được mở rộng đầy đủ |
| Cùng role được cấp bằng hai đường | Gỡ một đường chưa làm mất role |
| Người dùng có role nhưng client giới hạn scope | Token hẹp hơn tập role gốc đúng chủ đích |
| Client cho phép nhận role nhưng người dùng không có | Không tự tạo quyền |
| Token có role nhưng sai audience | API từ chối |
| Token mới không còn role, token cũ còn role | Hành vi truy cập khớp chính sách thời hạn và thu hồi |
| Role chức năng đúng nhưng tenant sai | API bảo vệ đúng phạm vi dữ liệu |
| Đồng bộ nguồn ngoài chạy lại | Quyền không xuất hiện lại ngoài quyết định đã phê duyệt |
| Service account có tập quyền khác người dùng | Kiểm tra đúng principal của yêu cầu |
| Tài khoản bị hạn chế nhưng còn token đã phát | Xác nhận tác động thực tế theo thiết kế thu hồi |
| Đánh giá policy khác yêu cầu thật | Phát hiện khác biệt đầu vào hoặc điểm thực thi |

Bài thực hành có thể dùng một realm thử nghiệm, hai client đăng nhập và một client API. Tạo ba người dùng: một người nhận role trực tiếp, một người qua group/composite và một người không có role. Phát token cho từng client, so sánh kết quả và thử cùng hành động trên tài nguyên được phép lẫn tài nguyên thuộc tenant khác.

Sau đó gỡ một đường cấp, phát token mới và thử lại token cũ trong môi trường kiểm soát. Mục tiêu là quan sát sự khác nhau giữa dữ liệu danh tính hiện tại, nội dung token đã phát và quyết định của ứng dụng.

## 15. Kết quả của một bản kiểm tra tốt

Một bản kiểm tra quyền hiệu lực cần giải thích được:

- Chủ thể và ngữ cảnh nào đã được kiểm tra.
- Role hoặc permission liên quan đến từ đâu.
- Quyền nào được mang trong token hiện tại và vì sao.
- Tài nguyên cho phép hoặc từ chối dựa trên điều kiện nào.
- Những trạng thái cũ hoặc cache nào còn ảnh hưởng.
- Thay đổi nào cần thực hiện nếu kết quả không đúng yêu cầu.

Không nên kết luận `người dùng là editor` rồi coi mọi hành động đều đã được kiểm chứng. Kết luận có giá trị vận hành phải gắn với role có phạm vi, client, token, tài nguyên và thời điểm. Khi các bằng chứng đó khớp nhau, đội IAM và đội ứng dụng mới có thể xác nhận quyền đã được cấp đúng hoặc thu hồi đúng.