# Gán role trực tiếp hoặc thông qua group

Trong Keycloak, một người dùng có thể nhận role bằng cách được gán trực tiếp hoặc trở thành thành viên của group có role tương ứng. Hai cách này cùng tạo ra quyền hiệu lực, nhưng khác nhau về cách quản lý, khả năng giải thích nguồn cấp và mức độ thuận tiện khi thu hồi quyền.

Bài học thuộc chương **Roles và groups**, tập trung vào cách chọn phương thức gán role, thực hiện đúng phạm vi realm/client, kiểm tra quyền sau khi gán và tránh giữ lại quyền ngoài dự kiến. Các nguyên tắc áp dụng cho ứng dụng web, API, ứng dụng di động và hệ thống dùng OIDC hoặc SAML, không phụ thuộc ngôn ngữ hay framework của ứng dụng.

## 1. Role, group và role mapping có trách nhiệm khác nhau

**Role** biểu diễn một vai trò hoặc khả năng mà hệ thống sử dụng khi quyết định quyền truy cập. Ví dụ: đọc khóa học, chỉnh sửa nội dung hoặc duyệt xuất bản.

**Group** tập hợp người dùng theo mục đích quản trị: tổ chức, bộ phận, chức năng công việc hoặc nhóm quyền. Group có thể mang role mapping và có cấu trúc cha–con.

**Role mapping** là quan hệ gán role cho một đối tượng, chẳng hạn người dùng hoặc group. Gán mapping không tạo ra role mới và không thay đổi định nghĩa chức năng của role trong ứng dụng.

Ví dụ:

```text
Role: course-api:course.read
Role: course-api:course.edit
Group: /workforce/course-authors
Người dùng: An
```

Có hai cách cấp khả năng đọc khóa học cho An:

```text
Cách 1: An → role course.read

Cách 2: An → group course-authors → role course.read
```

Trong cả hai trường hợp, An có thể có role `course.read` hiệu lực. Tuy nhiên, ứng dụng chỉ cho phép đọc khi nó thực sự kiểm tra role và các điều kiện liên quan. Keycloak không tự triển khai kiểm soát truy cập bên trong mọi API chỉ vì role đã được tạo.

## 2. Realm role và client role đều có thể được gán

| Loại role | Phạm vi định danh | Ví dụ | Trường hợp sử dụng |
|---|---|---|---|
| Realm role | Trong realm | `employee` | Khái niệm dùng chung ở phạm vi realm |
| Client role | Trong một client | `course-api:course.read` | Quyền gắn với một ứng dụng hoặc tài nguyên cụ thể |

Người dùng và group đều có thể nhận realm role hoặc client role theo quyền quản trị được cấp.

Hai client có thể cùng có role tên `admin` nhưng mang ý nghĩa khác nhau. Khi kiểm tra hoặc ghi nhận thay đổi, phải giữ đủ phạm vi:

```text
Đúng: realm learning, client course-api, role course.edit
Thiếu ngữ cảnh: thêm role editor cho An
```

Đặc biệt, role của client ứng dụng và role quản trị Keycloak là các quyền khác nhau. Không cấp quyền quản trị realm chỉ để ứng dụng nhận được một chuỗi role có tên gần giống.

## 3. Gán role trực tiếp cho người dùng

### 3.1. Cơ chế

Role được gán thẳng vào tài khoản:

```text
An
├── course-api:course.read
└── course-api:course.publish
```

Cách này dễ hiểu khi số người dùng và số quyền ít. Trong Admin Console, quản trị viên mở đúng realm, chọn người dùng, truy cập khu vực role mapping và gán role đã tồn tại. Tên nút hoặc vị trí giao diện có thể thay đổi theo phiên bản.

Trước khi gán, cần kiểm tra bộ lọc realm/client và đối chiếu đúng role. Tên role giống nhau không đủ để kết luận đó là cùng một quyền.

### 3.2. Khi nào phù hợp?

Gán trực tiếp có thể phù hợp với:

- Một ngoại lệ được phê duyệt cho một người cụ thể.
- Quyền tạm thời được quản lý bằng quy trình thu hồi rõ ràng.
- Bước khắc phục hoặc chuyển đổi có phạm vi nhỏ.
- Môi trường thực hành cần minh họa quan hệ đơn giản.

Tuy nhiên, role mapping thông thường không nên được coi là có thời hạn tự động. Nếu quy trình nói quyền chỉ tồn tại đến cuối ngày, phải có bộ điều phối, tác vụ hoặc quy trình quản trị thực sự thu hồi mapping vào thời điểm đó. Ghi ngày hết hạn trong một ghi chú không tự làm quyền mất hiệu lực.

### 3.3. Hạn chế khi dùng rộng rãi

Nếu mỗi người được gán hàng chục role riêng, tổ chức khó trả lời các câu hỏi:

- Người mới cùng chức năng cần bộ role nào?
- Ai còn quyền sau khi chuyển bộ phận?
- Quyền nào là ngoại lệ, quyền nào là tiêu chuẩn?
- Một role được gán do yêu cầu nào và cần rà soát khi nào?

Sự đơn giản của một lần gán có thể trở thành chi phí lớn khi quản lý hàng nghìn tài khoản. Khi nhiều người thường xuyên cần cùng một tập quyền, group thường tạo cấu trúc quản lý rõ hơn.

## 4. Gán role thông qua group

### 4.1. Cơ chế

Quản trị viên gán role cho group và đưa người dùng vào group:

```text
/workforce/course-authors
├── role course-api:course.read
└── role course-api:course.edit

An  → thành viên course-authors
Bình → thành viên course-authors
```

An và Bình nhận các role hiệu lực thông qua tư cách thành viên. Thay đổi role mapping của group ảnh hưởng tới những người nhận quyền qua group đó, do đó cần đánh giá phạm vi trước khi chỉnh sửa.

Group không cần tự xuất hiện trong token để role của group có thể trở thành role hiệu lực. Việc phát claim group là một cấu hình khác với việc người dùng kế thừa role từ group.

### 4.2. Kế thừa từ group cha

Người dùng thuộc group con có thể nhận role từ các group cha trong cây phân cấp.

```text
/workforce
│   role: employee
│
└── /course-authors
        role: course-api:course.read
        role: course-api:course.edit
```

An là thành viên `/workforce/course-authors` có thể nhận cả role `employee` từ group cha và các role của group con.

Điều đó không có nghĩa thành viên của group cha tự trở thành thành viên của mọi group con. Hướng kế thừa cần được hiểu đúng: quan hệ cha–con có thể mở rộng quyền của người thuộc nhánh con, không phải mọi người ở cha đều nhận mọi quyền của các nhánh dưới.

Đặt một role nhạy cảm ở group cha có thể làm tăng quyền của nhiều nhánh không liên quan. Cây tổ chức hành chính chưa chắc là cây quyền thích hợp.

### 4.3. Một người dùng có thể thuộc nhiều group

Ví dụ:

```text
An
├── /departments/content
├── /permissions/course-authors
└── /permissions/report-readers
```

Quyền đến từ các group được cộng lại. Việc thêm An vào một group có ít quyền hơn không làm mất quyền đang có từ group khác.

Nên phân biệt mục đích group trong quy ước quản trị. Group tổ chức có thể phục vụ đồng bộ nhân sự; group quyền có thể thể hiện chức năng được phê duyệt. Không nhất thiết phải tách thành hai cây, nhưng mọi group có role cần có mục đích và chủ sở hữu rõ ràng.

## 5. Quyền hiệu lực là tổng hợp từ nhiều đường cấp

### 5.1. Phải nhìn cả role trực tiếp, group và composite

Giả sử:

- An được gán trực tiếp `course.publish`.
- An thuộc group mang `course.author`.
- `course.author` là composite chứa `course.read` và `course.edit`.
- Group cha mang realm role `employee`.

Khi xét quyền, cần tính các role nhận được qua tất cả các quan hệ đó.

Có thể dùng mô hình khái niệm:

```text
D = tập role gán trực tiếp cho người dùng
G = tập role từ các group của người dùng và các group cha

Role hiệu lực = mở rộng composite(D ∪ G)
```

Các mapping có nguồn từ chính sách mặc định hoặc hệ thống đồng bộ vẫn phải được truy về quan hệ thực tế mà chúng tạo ra. Không coi công thức là mô tả duy nhất của mọi provider tùy chỉnh; mục đích là buộc việc rà soát xem xét toàn bộ đường cấp.

**Mở rộng composite** nghĩa là một role composite mang theo các role thành phần, kể cả qua nhiều mức. Composite có thể kết hợp role thuộc các phạm vi khác nhau, nên không chỉ xem tên của role ngoài cùng.

### 5.2. Trùng đường cấp không tạo quyền mạnh hơn, nhưng làm khó thu hồi

Ví dụ An có `course.read` theo hai đường:

```text
An → gán trực tiếp course.read
An → group course-authors → course.read
```

Role này vẫn chỉ là cùng một role hiệu lực. Nhưng nếu quản trị viên xóa mapping trực tiếp, An vẫn có `course.read` qua group.

Tương tự:

```text
An → group authors → composite course.author → course.read
An → group reviewers → course.read
```

Rời group `authors` chưa chắc làm mất `course.read`, vì group `reviewers` vẫn cấp role đó.

### 5.3. Không có quy tắc “deny thắng allow” trong role mapping cơ bản

Role mapping thông thường là mô hình cộng quyền. Tạo một role tên `deny-course-edit` hoặc đưa người dùng vào group tên `restricted` không tự làm Keycloak loại bỏ `course.edit` đang có.

Nếu hệ thống cần các điều kiện từ chối, giới hạn phạm vi hoặc phân tách nhiệm vụ, phải mô hình hóa và thực thi bằng cơ chế chính sách phù hợp. Ứng dụng hoặc điểm thực thi quyền cần hiểu điều kiện đó; đặt tên role không tự tạo ra ý nghĩa bảo mật.

## 6. Chọn gán trực tiếp hay thông qua group

| Tiêu chí | Gán trực tiếp | Gán qua group |
|---|---|---|
| Một ngoại lệ cá nhân | Dễ biểu diễn | Có thể cần group ngoại lệ riêng |
| Bộ quyền tiêu chuẩn cho nhiều người | Dễ bị lặp và lệch cấu hình | Thuận tiện cho chuẩn hóa |
| Onboarding và offboarding | Phải rà nhiều mapping trên từng người | Quản lý qua tư cách thành viên, vẫn cần rà ngoại lệ |
| Giải thích quyền | Đơn giản nếu ít mapping | Cần truy vết group cha và composite |
| Thay đổi đồng loạt | Có thể phải sửa nhiều tài khoản | Sửa một group có thể ảnh hưởng nhiều người |
| Thu hồi quyền | Dễ bỏ sót đường cấp khác | Dễ bỏ sót group khác hoặc role trực tiếp |
| Quyền có thời hạn | Cần cơ chế hết hạn bên ngoài mapping thông thường | Tư cách thành viên cũng cần cơ chế hết hạn nếu có yêu cầu |

Một quy ước thực tế là dùng group cho bộ quyền tiêu chuẩn và quản lý gán trực tiếp như ngoại lệ. Đây là lựa chọn quản trị, không phải quy tắc bắt buộc của Keycloak. Với hệ thống nhỏ, gán trực tiếp có thể đủ; với hệ thống lớn, group cũng cần được thiết kế để tránh hàng nghìn nhóm khó hiểu.

## 7. Thiết kế group để giảm cấp quyền ngoài ý muốn

### 7.1. Chọn group theo chức năng có thể giải thích

Thay vì một group rộng tên `all-staff` chứa mọi quyền, có thể dùng:

```text
/permissions/course-readers
/permissions/course-authors
/permissions/course-publishers
```

Mỗi group có chủ sở hữu, điều kiện gia nhập và tập role được duyệt. Nếu một người cần vừa biên soạn vừa xuất bản, chính sách có thể cho phép tham gia hai group hoặc yêu cầu kiểm tra phân tách nhiệm vụ.

Không đặt một người vào group quyền cao chỉ để lấy một role nhỏ mà group đó đang chứa. Nên tạo bộ quyền đúng nhu cầu hoặc gán ngoại lệ được ghi nhận.

### 7.2. Cẩn thận với role ở group cha

Ví dụ không phù hợp:

```text
/company
│   role: payroll-api:payroll.export
├── /engineering
└── /marketing
```

Nếu người dùng ở các nhánh dưới nhận role từ group cha, khả năng xuất dữ liệu lương sẽ lan ra ngoài đối tượng dự kiến. Role chung ở cha nên thực sự là quyền chung của toàn bộ nhánh.

### 7.3. Không dùng group làm ranh giới tenant duy nhất

Trong một realm dùng chung, group `/tenants/company-a` có thể hỗ trợ tổ chức thành viên nhưng không tự bảo đảm mọi API chỉ trả dữ liệu của công ty A.

Một role `invoice.read` chỉ nói về khả năng đọc hóa đơn ở mức trừu tượng. API còn phải kiểm tra người dùng được đọc hóa đơn của tenant nào, tài nguyên nào và trong điều kiện nào.

Nếu người dùng có thể sửa thuộc tính tenant hoặc tự tham gia group cấp quyền, ranh giới tenant có thể bị phá vỡ. Việc quản lý tư cách thành viên group có role nhạy cảm cũng là một hoạt động cấp quyền cần được kiểm soát.

## 8. Thực hiện qua Admin Console

### 8.1. Gán trực tiếp cho người dùng

Quy trình tham khảo:

1. Chọn đúng môi trường và realm.
2. Tìm người dùng và xác nhận mã định danh, không chỉ đối chiếu tên hiển thị.
3. Mở khu vực role mapping.
4. Lọc đúng realm role hoặc client role.
5. Chọn role, đối chiếu quyền composite nếu có rồi gán.
6. Kiểm tra role trực tiếp và role hiệu lực.
7. Kiểm tra token mới và hành vi của ứng dụng theo phạm vi yêu cầu.

Việc nhìn thấy một role trong danh sách hiệu lực chưa chứng minh nó được gán trực tiếp. Cần phân biệt chế độ hiển thị role đã gán với role kế thừa hoặc composite trong giao diện phiên bản đang dùng.

### 8.2. Gán thông qua group

Quy trình tham khảo:

1. Chọn hoặc tạo group theo mô hình đã phê duyệt.
2. Kiểm tra group cha và các role được kế thừa.
3. Gán role cho group trong khu vực role mapping.
4. Xác nhận những thành viên hiện tại sẽ bị ảnh hưởng.
5. Đưa người dùng vào group theo quy trình cấp quyền.
6. Kiểm tra quyền hiệu lực của tài khoản đại diện.

Thêm role vào một group đã có nhiều thành viên là thay đổi hàng loạt về quyền, ngay cả khi chỉ nhấn một lần trên giao diện. Quy mô tác động phải được tính theo người nhận quyền, không theo số thao tác quản trị.

## 9. Thực hiện qua Admin REST API

Các ví dụ dưới đây mô tả hình dạng yêu cầu. Địa chỉ và context path phải khớp triển khai thực tế. Các giá trị đặt trong dấu ngoặc nhọn là placeholder cần thay bằng định danh đã xác nhận.

### 9.1. Phân biệt client ID với mã nội bộ của client

Một client có thể có:

```text
clientId: course-api
id: mã định danh nội bộ do Keycloak quản lý
```

Các endpoint role mapping dành cho client sử dụng mã nội bộ ở vị trí `{client-uuid}`, không phải mặc định dùng chuỗi `course-api`.

Có thể tra cứu client theo `clientId`, sau đó xác nhận kết quả:

```http
GET /admin/realms/{realm}/clients?clientId=course-api HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Không lấy phần tử đầu tiên của một truy vấn không được kiểm tra rồi tiếp tục thay đổi quyền. Realm, client và role phải khớp yêu cầu ban đầu.

### 9.2. Lấy thông tin role cần gán

```http
GET /admin/realms/{realm}/clients/{client-uuid}/roles/course.read HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Accept: application/json
```

Dùng biểu diễn role do máy chủ trả về để xác định `id` và `name`. Role ID thuộc realm và kho cấu hình tương ứng; không tái sử dụng cứng ID từ môi trường thử nghiệm cho production. Tên role có ký tự đặc biệt cần được mã hóa đúng trong URL.

### 9.3. Gán client role trực tiếp cho người dùng

```http
POST /admin/realms/{realm}/users/{user-id}/role-mappings/clients/{client-uuid} HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Content-Type: application/json

[
  {
    "id": "<role-id-from-server>",
    "name": "course.read"
  }
]
```

### 9.4. Gán cùng role cho group

```http
POST /admin/realms/{realm}/groups/{group-id}/role-mappings/clients/{client-uuid} HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
Content-Type: application/json

[
  {
    "id": "<role-id-from-server>",
    "name": "course.read"
  }
]
```

Sau đó, thêm người dùng vào group:

```http
PUT /admin/realms/{realm}/users/{user-id}/groups/{group-id} HTTP/1.1
Host: sso.example.com
Authorization: Bearer <management-access-token>
```

### 9.5. Các thao tác thường dùng

| Nhu cầu | Hình dạng endpoint |
|---|---|
| Gán realm role cho người dùng | `POST /admin/realms/{realm}/users/{user-id}/role-mappings/realm` |
| Gán realm role cho group | `POST /admin/realms/{realm}/groups/{group-id}/role-mappings/realm` |
| Xóa một mapping client role khỏi người dùng | `DELETE /admin/realms/{realm}/users/{user-id}/role-mappings/clients/{client-uuid}` với danh sách role cần gỡ trong body |
| Xóa một mapping client role khỏi group | `DELETE /admin/realms/{realm}/groups/{group-id}/role-mappings/clients/{client-uuid}` với danh sách role cần gỡ trong body |
| Cho người dùng rời group | `DELETE /admin/realms/{realm}/users/{user-id}/groups/{group-id}` |

Gỡ mapping khác với xóa định nghĩa role. Không xóa role khỏi client để thu hồi quyền của một người, vì các người dùng và group khác có thể đang dùng cùng role đó.

Sau thao tác, đọc lại trạng thái bằng giao diện hoặc endpoint phù hợp và xác nhận quyền hiệu lực. Phản hồi thành công của một yêu cầu ghi không chứng minh token tại mọi ứng dụng đã được cập nhật.

Danh tính thực hiện API cần đúng quyền quản trị theo mô hình đang dùng. Không đặt management token vào mã frontend hoặc cấp quyền quản trị group rộng cho người không được phép thay đổi quyền của thành viên.

## 10. Role hiệu lực chưa chắc xuất hiện trong token

Một tình huống phổ biến là quản trị viên đã gán role nhưng API vẫn trả `403`. Cần phân biệt:

```text
Role được định nghĩa
        ↓
Role được cấp và có hiệu lực với người dùng
        ↓
Role nằm trong phạm vi được đưa vào token cho yêu cầu cụ thể
        ↓
Protocol mapper phát claim phù hợp
        ↓
Ứng dụng đọc claim và thực thi kiểm tra quyền
```

Các thiết lập role scope mapping, client scope, composite và protocol mapper tham gia vào quá trình lựa chọn và biểu diễn role. Cấu hình `Full Scope Allowed` liên quan đến phạm vi role có thể được đưa vào token; nó không tự gán thêm role mà người dùng chưa có.

Không nên bật rộng mọi scope chỉ để làm một kiểm tra `403` biến mất. Cần tìm đúng lớp đang thiếu và giới hạn token theo nhu cầu của client hoặc tài nguyên.

### 10.1. Ví dụ claim OIDC

Với mapper và scope phù hợp, một access token có thể chứa:

```json
{
  "iss": "https://sso.example.com/realms/learning",
  "sub": "opaque-user-subject",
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

Đây là ví dụ về kết quả có thể có, không phải cam kết mọi token luôn có cấu trúc hoặc danh sách role như vậy. Claim được phát phụ thuộc cấu hình và yêu cầu token.

API cần xác minh token, gồm chữ ký, issuer, audience, thời hạn và các điều kiện phù hợp trước khi tin claim. Sau đó nó mới kiểm tra role trong đúng phạm vi `course-api` và điều kiện tài nguyên. Không dùng ID token thay cho access token để gọi API.

Claim role thường cho biết người dùng có quyền gì, không giải thích đầy đủ quyền đến từ mapping trực tiếp, group cha hay composite nào. Muốn điều tra nguồn cấp, phải truy vết cấu hình và dữ liệu quản trị.

### 10.2. Với SAML

Role có thể được đưa vào assertion bằng mapper và chính sách tương ứng. Service Provider phải đọc đúng attribute, xác minh assertion và thực thi quyền. Các claim `realm_access` và `resource_access` trong ví dụ OIDC không tự xuất hiện dưới cùng hình thức trong SAML.

### 10.3. Group claim là một cấu hình riêng

Nếu ứng dụng cần nhận đường dẫn group, phải có mapper phù hợp. Không mặc định mọi group và group cha đều được phát vào token.

Nên cân nhắc trước khi dùng đường dẫn group làm quyền nghiệp vụ. Đổi tên hoặc di chuyển group có thể làm ứng dụng đổi hành vi nếu ứng dụng đang dựa vào chuỗi đường dẫn đó. Role ổn định, có ý nghĩa chức năng rõ thường giúp tách thay đổi tổ chức khỏi hợp đồng phân quyền của ứng dụng.

## 11. Thu hồi quyền phải xử lý tất cả đường cấp

### 11.1. Gỡ mapping trực tiếp có thể chưa đủ

Yêu cầu: An không còn được xuất bản khóa học.

Cần rà soát:

1. Role `course.publish` có được gán trực tiếp không?
2. Có group nào cấp role này không?
3. Group cha có cấp role này không?
4. Composite nào đang chứa role này?
5. Cơ chế mặc định, federation hoặc đồng bộ có gán lại không?
6. Token và quyết định cấp quyền đã cache tồn tại bao lâu?

Nếu chỉ gỡ một mapping trong khi còn đường khác, quyền hiệu lực vẫn tồn tại.

### 11.2. Thay đổi composite có phạm vi rộng

Nếu `course.author` chứa `course.publish`, bỏ `course.publish` khỏi composite có thể thu hồi quyền của tất cả đối tượng nhận composite đó, không chỉ An.

Ngược lại, thêm một role nhạy cảm vào composite đang dùng rộng rãi có thể nâng quyền hàng loạt. Composite là công cụ tái sử dụng bộ role, đồng thời là một điểm thay đổi có phạm vi ảnh hưởng lớn.

### 11.3. Token cũ và cache

Giả sử token được phát lúc 09:00 chứa `course.publish`, đến 09:01 quản trị viên gỡ mọi đường cấp role. Token cũ không tự bị viết lại. API chỉ xác minh JWT tại chỗ có thể tiếp tục chấp nhận quyền trong token cho tới khi token hết hạn hoặc cơ chế thu hồi bổ sung có hiệu lực.

Cần xác định yêu cầu của tổ chức:

- Thu hồi có thể chấp nhận độ trễ bằng thời hạn access token.
- Hay một thao tác nhạy cảm phải kiểm tra trạng thái gần thời gian thực.
- Hay cần kết thúc phiên, ngăn refresh và phân phối thông báo cập nhật quyền.

Không mặc định logout hoặc thay đổi role tự giải quyết đồng thời mọi lớp. Kiểm tra token mới, phiên, cache quyền tại ứng dụng và luồng refresh theo cấu hình thực tế.

## 12. Chuyển từ gán trực tiếp sang group

Mục tiêu chuyển đổi là giảm mapping riêng lẻ mà không làm tăng hoặc mất quyền ngoài dự kiến.

Quy trình tham khảo:

1. Kiểm kê mapping trực tiếp và quyền hiệu lực hiện tại.
2. Xác định tập role tiêu chuẩn cho từng chức năng.
3. Thiết kế group và kiểm tra cả role từ group cha, composite và quyền mặc định.
4. Tính tập quyền dự kiến trước và sau cho tài khoản đại diện.
5. Thử trên nhóm nhỏ với tài khoản kiểm thử hoặc người dùng được chọn.
6. Thêm tư cách thành viên group phù hợp.
7. Gỡ các mapping trực tiếp đã được group thay thế; giữ lại ngoại lệ còn hợp lệ.
8. So sánh quyền hiệu lực, token mới và hành vi ứng dụng.
9. Ghi nhận ngoại lệ và ngày rà soát tiếp theo.

Có thể thêm group trước rồi mới gỡ mapping trực tiếp để tránh gián đoạn, nhưng chỉ khi đã chứng minh group không cấp thêm quyền ngoài yêu cầu. Một group có vẻ mang đúng hai role có thể vẫn kế thừa role thứ ba từ cha.

Ví dụ trước chuyển đổi:

```text
An:   course.read, course.edit
Bình: course.read, course.edit
Chi:  course.read
```

Sau chuyển đổi:

```text
course-authors → course.read, course.edit
course-readers → course.read

An   → course-authors
Bình → course-authors
Chi  → course-readers
```

Nếu An còn một quyền xuất bản ngoại lệ, quyền đó cần được ghi rõ thay vì bị xóa theo quy tắc dọn toàn bộ mapping trực tiếp.

## 13. Quản lý quyền được đồng bộ từ bên ngoài

Group hoặc role có thể được duy trì bằng LDAP, IdP mapper, hệ thống nhân sự hoặc công cụ cấp phát tài khoản. Trong trường hợp này, thay đổi thủ công có thể bị đồng bộ ghi đè hoặc bị cấp lại sau lần đăng nhập kế tiếp.

Cần xác định cho mỗi quan hệ:

- Nguồn nào có thẩm quyền?
- Quan hệ được cập nhật vào thời điểm nào?
- Việc thêm hoặc gỡ thủ công có được phép không?
- Nếu người dùng rời tổ chức, hệ thống nào bảo đảm quyền không quay lại?

Ví dụ, người dùng bị gỡ khỏi group quyền trong Keycloak nhưng vẫn thuộc group tương ứng ở thư mục nguồn. Sau đồng bộ, tư cách thành viên được khôi phục và quyền xuất hiện lại. Cách sửa là xử lý đúng nguồn hoặc thay đổi chính sách đồng bộ đã được phê duyệt, không liên tục gỡ thủ công một bản sao.

## 14. Kiểm toán và phân quyền quản trị

Quản lý group có role là quản lý quyền truy cập. Một người được phép thêm thành viên vào group quản trị có thể gián tiếp cấp quyền cao, ngay cả khi họ không được mở trực tiếp màn hình gán role.

Cần kiểm soát cả:

- Ai được chỉnh định nghĩa role và composite.
- Ai được gán role cho group.
- Ai được thêm, xóa hoặc chuyển người dùng giữa các group.
- Ai được thay đổi group cha hoặc di chuyển một nhánh.
- Ai được chỉnh mapping từ nguồn ngoài.

Mỗi thay đổi quan trọng nên lưu người thực hiện, đối tượng đích, phạm vi role, lý do hoặc mã yêu cầu và kết quả. Nếu dùng cơ chế ghi admin event, phải cấu hình lưu giữ và quyền truy cập phù hợp; không mặc định mọi thay đổi luôn có lịch sử đầy đủ khi chưa bật chức năng liên quan.

Rà soát định kỳ nên tập trung vào quyền hiệu lực và nguồn cấp, không chỉ đếm số role trực tiếp. Một người không có role trực tiếp vẫn có thể có quyền rất cao qua group và composite.

## 15. Kiểm tra bằng các tình huống thực tế

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Gán trực tiếp `course.read` | Người dùng có role hiệu lực và token mới phản ánh cấu hình phù hợp |
| Gỡ mapping trực tiếp nhưng còn group cấp cùng role | Role vẫn hiệu lực; không báo thu hồi hoàn tất |
| Đưa người dùng vào group con | Xác nhận role từ group con và các group cha |
| Thêm role vào group cha | Đánh giá các nhánh và thành viên bị ảnh hưởng |
| Thêm role vào composite | Xác nhận toàn bộ người nhận composite có quyền dự kiến |
| Người dùng thuộc hai group quyền | Tập quyền được tổng hợp; group ít quyền không tự tạo phủ định |
| Role đã cấp nhưng token không có | Kiểm tra scope, mapper, token mới và đúng client |
| Token có role nhưng API vẫn từ chối | Kiểm tra audience, vị trí claim, tên role và điều kiện tài nguyên |
| Thu hồi role khi còn token cũ | Hành vi khớp với thiết kế thời hạn và thu hồi |
| Đồng bộ nguồn ngoài chạy lại | Quyền không xuất hiện lại trái với quyết định quản trị |
| Quản trị viên được ủy quyền thêm thành viên | Không thể dùng group để vượt phạm vi cấp quyền được cho phép |
| Người dùng có role ở tenant A | Không đọc được tài nguyên tenant B nếu không có quan hệ được cấp |

Bài thực hành nên tạo hai client thử nghiệm, một realm role, ba client role và một cây group nhỏ. Gán cùng role theo cả đường trực tiếp lẫn group, rồi lần lượt gỡ từng đường. Quan sát riêng mapping, quyền hiệu lực, token mới và token cũ. Sau đó thêm một composite để thấy một mapping có thể mở rộng thành nhiều role.

Điều cốt lõi là luôn trả lời được hai câu hỏi: **người dùng đang có quyền gì** và **quyền đó đến từ đâu**. Gán trực tiếp hay qua group chỉ là cách quản lý quan hệ; chất lượng phân quyền còn phụ thuộc cấu trúc role, kế thừa, scope token, kiểm soát quản trị và cách ứng dụng thực thi quyền trên tài nguyên thực tế.