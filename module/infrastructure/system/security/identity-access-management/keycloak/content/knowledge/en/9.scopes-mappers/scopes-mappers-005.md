# Ánh xạ role, group và thuộc tính người dùng

Protocol mapper là cầu nối giữa mô hình dữ liệu trong Keycloak và hợp đồng dữ liệu mà ứng dụng nhận được. Một người dùng có role, tham gia group hoặc có thuộc tính hồ sơ không có nghĩa mọi thông tin đó tự động xuất hiện trong mọi token.

Ánh xạ đúng cần trả lời bốn câu hỏi: dữ liệu lấy từ đâu, ai có quyền thay đổi dữ liệu đó, nó được biểu diễn bằng claim nào và ứng dụng được phép dùng claim ấy để quyết định điều gì.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt mapper đầu ra với thao tác cấp role, thêm group và đồng bộ dữ liệu đầu vào.
- Chọn mapper phù hợp cho realm role, client role, group membership và thuộc tính người dùng.
- Thiết kế tên claim, kiểu dữ liệu và tính đa trị nhất quán.
- Kiểm soát nguồn ghi cho những thuộc tính ảnh hưởng quyền.
- Kiểm tra mapper trong client scope, loại token và ngữ cảnh người dùng hoặc service account.
- Nhận diện rủi ro từ claim trùng tên, dữ liệu tenant tự khai báo và token đã phát hành trước khi quyền thay đổi.

Các ví dụ tập trung vào OIDC và JWT trong Keycloak, không phụ thuộc ngôn ngữ hay framework của ứng dụng. Với SAML, dữ liệu được ánh xạ thành attribute và thành phần assertion theo mapper tương ứng; không áp dụng nguyên cấu trúc JSON trong bài cho SAML.

## 2. Phân biệt dữ liệu nguồn và dữ liệu đầu ra

Một luồng dữ liệu có thể gồm:

```text
Nguồn có thẩm quyền
  -> người dùng, role, group và thuộc tính trong Keycloak
  -> client scope và điều kiện áp dụng
  -> protocol mapper
  -> claim trong token hoặc đầu ra được chọn
  -> ứng dụng xác minh và diễn giải
```

Các thao tác ở những lớp khác nhau:

| Thao tác | Ví dụ | Tác động chính |
|---|---|---|
| Cấp quyền | Gán `orders-api:order-reader` | Thay đổi role có hiệu lực của chủ thể |
| Quản lý membership | Thêm vào `/departments/finance` | Thay đổi quan hệ group và quyền liên quan |
| Quản lý hồ sơ | Cập nhật `employeeId` | Thay đổi dữ liệu người dùng |
| Đồng bộ đầu vào | Mapper từ IdP ngoài hoặc nguồn federation | Đưa dữ liệu vào mô hình danh tính theo cấu hình |
| Ánh xạ đầu ra | User Attribute Mapper tạo `employee_id` | Biểu diễn dữ liệu trong kết quả giao thức |

Các protocol mapper đầu ra được đề cập trong bài không thay thế thao tác gán role hoặc thêm group. Việc đưa một chuỗi vào claim tên `roles` không tự làm chuỗi đó trở thành một role đã được quản lý đúng trong Keycloak.

Cũng cần phân biệt protocol mapper với identity provider mapper. Một bên phục vụ dữ liệu gửi từ Keycloak tới client; bên còn lại có thể tham gia tiếp nhận hoặc liên kết dữ liệu từ nhà cung cấp danh tính vào Keycloak.

## 3. Hợp đồng claim phải được định nghĩa trước

Giả sử API cần nhận:

```text
Danh tính: issuer và subject theo hợp đồng OIDC
Quyền đọc đơn hàng: client role của orders-api
Group phục vụ trải nghiệm: đường dẫn group được chấp nhận
Mã nhân viên: chuỗi có thể có số 0 ở đầu
Tenant membership: chỉ từ nguồn quản lý có thẩm quyền, nếu thực sự cần trong token
```

Một bảng hợp đồng minh họa:

| Claim | Nguồn | Kiểu | Ứng dụng dùng để làm gì? |
|---|---|---|---|
| `resource_access.orders-api.roles` | Client role có hiệu lực và phạm vi cho phép | Mảng chuỗi | Kiểm tra quyền hành động |
| `groups` | Membership được mapper chọn | Mảng chuỗi đường dẫn | Hiển thị hoặc chính sách đã thống nhất |
| `employee_id` | Thuộc tính `employeeId` được bảo vệ quyền ghi | Chuỗi | Tham chiếu nghiệp vụ theo quy tắc liên kết |
| `tenant_ids` | Membership do hệ thống có thẩm quyền quản lý | Mảng chuỗi | Một đầu vào của kiểm tra phạm vi tenant |

Tên claim không tự xác định độ tin cậy. Claim `tenant_ids` lấy từ thuộc tính người dùng tự sửa không tương đương với claim cùng tên lấy từ hệ thống quản trị membership.

Ưu tiên không ghi đè các claim giao thức như `iss`, `sub`, `aud`, `exp` bằng thuộc tính hồ sơ tùy ý. Nếu cần thay đổi audience hoặc cơ chế định danh, dùng cấu hình chuyên biệt và đánh giá như một thay đổi hợp đồng bảo mật.

## 4. Ánh xạ realm role

Realm role được định nghĩa ở cấp realm. Với mapper role tương ứng, cấu trúc thường gặp là:

```json
{
  "realm_access": {
    "roles": ["employee", "finance-reviewer"]
  }
}
```

Những role này phải có hiệu lực đối với chủ thể, và việc xuất hiện trong token phụ thuộc phạm vi role cùng cấu hình mapper liên quan.

Nguồn role có thể gồm:

- Phép gán trực tiếp.
- Role nhận qua group.
- Role thành phần của composite.
- Ánh xạ hoặc đồng bộ được cấu hình từ nguồn danh tính.

Không kết luận role không tồn tại chỉ vì nó không được gán trực tiếp. Cũng không kết luận role chắc chắn xuất hiện trong mọi token chỉ vì nó có hiệu lực trong Keycloak.

### Giữ ý nghĩa role ở cấp realm rõ ràng

Realm role `employee` có thể là một phân loại được nhiều ứng dụng sử dụng. Nó không tự có nghĩa người dùng được đọc mọi dữ liệu nội bộ.

Nếu API diễn giải `employee` thành quyền truy cập, chính sách đó phải được xác định cụ thể. Mapper chỉ chuyển thông tin, không tự đưa ra toàn bộ quyết định nghiệp vụ.

## 5. Ánh xạ client role và giữ đúng namespace

Client role thuộc về một client cụ thể trong realm. Cấu trúc claim thường gặp:

```json
{
  "resource_access": {
    "orders-api": {
      "roles": ["order-reader"]
    },
    "billing-api": {
      "roles": ["invoice-reader"]
    }
  }
}
```

Trong ví dụ, quyền của `orders-api` và `billing-api` nằm trong hai namespace khác nhau. API đơn hàng không được coi một role dưới `billing-api` là quyền của mình chỉ vì tên role có vẻ tương tự.

### Hai role trùng tên vẫn có thể khác nhau

```json
{
  "resource_access": {
    "orders-api": { "roles": ["reader"] },
    "billing-api": { "roles": ["reader"] }
  }
}
```

Nếu một mapper tùy biến gom thành:

```json
{
  "roles": ["reader"]
}
```

thông tin client sở hữu role đã bị mất. Muốn dùng một cấu trúc phẳng, cần quy tắc namespace rõ ràng, chẳng hạn những tên không mơ hồ được thỏa thuận với ứng dụng. Không chỉ gộp rồi để mỗi API tự đoán.

### Mapper, role scope và audience là các lớp riêng

Để một client role xuất hiện và được API sử dụng đúng, cần kiểm tra:

1. Chủ thể có role có hiệu lực.
2. Role nằm trong phạm vi được phép của ngữ cảnh client khi giới hạn scope áp dụng.
3. Mapper tạo claim ở đúng loại đầu ra.
4. Token có audience phù hợp với API.
5. API đọc đúng namespace và kiểm tra tài nguyên.

Có role trong payload không thay thế kiểm tra audience. Chữ ký hợp lệ cũng không có nghĩa token dành cho mọi API.

## 6. Ánh xạ group membership

Group Membership Mapper có thể biểu diễn group của người dùng trong một claim, thường dưới dạng mảng chuỗi.

Ví dụ:

```json
{
  "groups": [
    "/departments/finance/reviewers",
    "/projects/inventory"
  ]
}
```

Một lựa chọn quan trọng là sử dụng đường dẫn đầy đủ hay chỉ tên group.

### Vì sao đường dẫn đầy đủ hữu ích?

Giả sử có:

```text
/departments/finance/reviewers
/departments/legal/reviewers
```

Nếu chỉ phát:

```json
{
  "groups": ["reviewers"]
}
```

ứng dụng không phân biệt được người rà soát tài chính với người rà soát pháp lý. Full path giữ thêm ngữ cảnh tổ chức, nhưng đồng thời cũng làm lộ cấu trúc group mà ứng dụng có thể không cần biết.

### Đường dẫn không phải định danh bất biến

Đổi tên hoặc chuyển group sang cha khác có thể thay đổi đường dẫn được phát. Nếu ứng dụng kiểm tra chuỗi đường dẫn, thao tác tổ chức lại group trở thành thay đổi hợp đồng với ứng dụng.

Không giả định đường dẫn chứa group cha đồng nghĩa claim cũng có một phần tử riêng cho group cha. Cần kiểm tra chính xác danh sách mà mapper phát ra và cách ứng dụng diễn giải nó.

### Group claim không đồng nghĩa toàn bộ quyền được kế thừa

Người dùng có thể nhận role từ group và composite. Mapper group thể hiện membership theo cấu hình; mapper role thể hiện role theo cơ chế khác.

Một API cần quyền `invoice-approver` thường nên kiểm tra hợp đồng quyền đó, thay vì suy từ tên một phòng ban nếu đây không phải chính sách đã được lựa chọn rõ ràng.

## 7. Ví dụ cấu hình Group Membership Mapper

Một protocol mapper minh họa trong representation cấu hình Keycloak:

```json
{
  "name": "application-groups",
  "protocol": "openid-connect",
  "protocolMapper": "oidc-group-membership-mapper",
  "config": {
    "claim.name": "groups",
    "full.path": "true",
    "access.token.claim": "true",
    "id.token.claim": "false",
    "userinfo.token.claim": "false"
  }
}
```

Đây là trích đoạn mapper, không phải toàn bộ client hoặc client scope. Kiểm tra schema và các tùy chọn được phiên bản đang dùng hỗ trợ trước khi áp dụng bằng công cụ quản trị.

Trong ví dụ, dữ liệu được yêu cầu đưa vào access token, không đưa vào ID token hoặc UserInfo bằng các cờ đó. Nếu ứng dụng chỉ cần group cho giao diện, cần cân nhắc đầu ra thực sự cần thiết thay vì phát ở mọi nơi.

### Full Scope Allowed không phải bộ lọc group

Tắt Full Scope Allowed không tự loại các group không liên quan khỏi mapper group. Đây là cơ chế giới hạn role, không phải một bộ lọc chung cho mọi claim.

Nếu cần chỉ phát một phần membership, phải dùng thiết kế mapper hoặc nguồn dữ liệu được hỗ trợ và kiểm tra phù hợp. Không mặc định mapper group sẽ chỉ đưa các group có role nằm trong role scope.

## 8. Ánh xạ thuộc tính người dùng

Thuộc tính tùy chỉnh thường được quản lý dưới dạng một hoặc nhiều giá trị. Một representation minh họa:

```json
{
  "attributes": {
    "employeeId": ["000042"],
    "costCenter": ["FIN-02"],
    "tenantIds": ["tenant-a", "tenant-b"]
  }
}
```

Ứng dụng có thể cần claim:

```json
{
  "employee_id": "000042",
  "cost_center": "FIN-02",
  "tenant_ids": ["tenant-a", "tenant-b"]
}
```

Các quyết định cần có:

| Thiết lập | Câu hỏi |
|---|---|
| Thuộc tính nguồn | Mapper đọc đúng tên và đúng loại dữ liệu trong Keycloak chưa? |
| Tên claim | Ứng dụng mong claim tên gì? Có trùng claim khác không? |
| Kiểu JSON | Chuỗi, số, boolean hay cấu trúc khác? |
| Đa trị | Dù chỉ có một giá trị, ứng dụng có cần mảng không? |
| Đầu ra | Access token, ID token hay UserInfo? |
| Scope áp dụng | Dữ liệu được phát mặc định hay theo yêu cầu? |
| Quyền ghi | Ai có thể thay đổi dữ liệu nguồn? |

### User Property và User Attribute không phải cùng nguồn

Những trường như username, email hoặc một số thuộc tính cơ bản của mô hình người dùng có mapper chuyên biệt hoặc cơ chế property tương ứng. Thuộc tính tùy chỉnh như `employeeId` thường được đọc bằng User Attribute Mapper.

Không giả định một khóa trong bản đồ attributes có cùng ý nghĩa với trường gốc của người dùng. Cần chọn đúng nguồn để tránh phát email hoặc trạng thái xác minh sai.

## 9. Ví dụ User Attribute Mapper

```json
{
  "name": "employee-id",
  "protocol": "openid-connect",
  "protocolMapper": "oidc-usermodel-attribute-mapper",
  "config": {
    "user.attribute": "employeeId",
    "claim.name": "employee_id",
    "jsonType.label": "String",
    "multivalued": "false",
    "access.token.claim": "true",
    "id.token.claim": "false",
    "userinfo.token.claim": "false"
  }
}
```

Đây là mapper minh họa cho một mã nhân viên được giữ dưới dạng chuỗi. Việc chọn chuỗi bảo toàn số 0 ở đầu và tránh coi mã nghiệp vụ là một đại lượng số học.

Không dùng đoạn cấu hình để suy rằng `employeeId` tự có thẩm quyền. Nguồn tạo và quyền sửa thuộc tính vẫn phải được thiết kế riêng.

### Thuộc tính đa trị

Với `tenantIds`, nếu hợp đồng yêu cầu mảng, bật cấu hình đa trị phù hợp và kiểm tra kết quả khi có:

- Không có giá trị.
- Một giá trị.
- Nhiều giá trị.
- Giá trị trùng hoặc không hợp lệ trong nguồn.

Không để cùng một claim lúc là chuỗi, lúc là mảng chỉ vì số phần tử thay đổi. Ứng dụng nên xác thực schema và từ chối dữ liệu sai hợp đồng trong những quyết định nhạy cảm.

### Kiểu boolean và số cần được kiểm tra

Chuỗi `"false"` khác giá trị JSON `false`. Một ứng dụng chỉ kiểm tra claim có tồn tại hoặc chuyển chuỗi không rỗng thành đúng có thể cấp quyền ngoài ý muốn.

Tương tự, một mã như `000042` không nên đổi thành số `42` nếu ý nghĩa nghiệp vụ cần giữ nguyên biểu diễn. Không dùng một phép chuyển kiểu để thay thế validation dữ liệu nguồn.

## 10. Quyền ghi thuộc tính quan trọng hơn tên claim

Giả sử mapper tạo:

```json
{
  "tenant_ids": ["tenant-a"],
  "is_tenant_admin": true
}
```

Nếu người dùng tự sửa `tenantIds` và `isTenantAdmin` trong hồ sơ, họ có thể ảnh hưởng trực tiếp đến claim mà API tin cậy.

Token có chữ ký chỉ chứng minh nội dung được Keycloak phát hành theo cơ chế tin cậy. Nó không tự chứng minh mọi giá trị nguồn đã được một bên có thẩm quyền xác nhận.

### Phân loại nguồn ghi

| Dữ liệu | Nguồn ghi có thể phù hợp |
|---|---|
| Tên hiển thị, ngôn ngữ giao diện | Người dùng trong phạm vi validation |
| Mã nhân viên, đơn vị được xác nhận | Hệ thống nhân sự hoặc dịch vụ provisioning có quyền |
| Membership tenant | Hệ thống quản trị tenant hoặc quy trình lời mời được xác minh |
| Quyền quản trị | Cơ chế cấp quyền được bảo vệ và phê duyệt |
| Thông tin tự khai báo | Lưu riêng và không dùng trực tiếp làm bằng chứng đặc quyền |

Cấu hình User Profile cần thể hiện quyền xem, sửa và validation phù hợp. Đồng thời kiểm tra các đường Admin REST, federation và broker có thể ghi dữ liệu, không chỉ biểu mẫu người dùng tự phục vụ.

### Nguồn bên ngoài cũng cần phân quyền theo trường

Một IdP đối tác được tin cậy để xác thực người dùng chưa chắc được tin cậy để khẳng định người đó là quản trị viên tenant nội bộ.

Mapper đầu vào phải có quy tắc riêng cho mỗi loại dữ liệu. Không truyền thẳng một thuộc tính từ đối tác sang claim quyền chỉ vì cả hai cùng tên `role`.

## 11. Tránh claim trùng tên và cấu trúc mơ hồ

Hai mapper cùng ghi một claim có thể tạo kết quả phụ thuộc cấu hình hoặc hành vi mapper, khiến ứng dụng không còn một hợp đồng rõ ràng.

Ví dụ:

```text
Mapper A:
  realm roles -> claim roles

Mapper B:
  thuộc tính tự khai báo roles -> claim roles
```

Một claim lúc chứa role được quản lý, lúc chứa dữ liệu hồ sơ là một thiết kế không nên chấp nhận.

### Quy tắc thực tế

- Mỗi claim có một nguồn và chủ sở hữu rõ ràng.
- Không dùng một tên cho cả dữ liệu mô tả và dữ liệu cấp quyền.
- Không dựa vào thứ tự mapper để quyết định giá trị nào thắng.
- Với claim lồng nhau, thống nhất schema thay vì để các mapper tự tạo những cấu trúc có thể xung đột.
- Không ghi đè claim giao thức bằng dữ liệu tùy ý.

Nếu cần đổi schema, xem đó là thay đổi hợp đồng với các ứng dụng nhận token. Không âm thầm chuyển `groups` từ mảng sang một chuỗi phân tách bằng dấu phẩy.

## 12. Vị trí mapper và phạm vi áp dụng

Mapper có thể được quản lý qua client scope dùng chung hoặc cấu hình riêng của client theo cơ chế phiên bản đang dùng.

```text
Client scope dùng chung
  -> mapper employee_id
  -> liên kết với ứng dụng A
  -> liên kết với ứng dụng B
```

Sửa mapper dùng chung có thể thay đổi dữ liệu của cả A và B. Cần tìm những client đang liên kết trước khi sửa.

### Default và optional

- Default client scope có thể áp dụng mà client không gửi riêng tên scope trong yêu cầu.
- Optional client scope thường cần được yêu cầu và chấp nhận theo cấu hình OIDC tương ứng.
- Điều kiện sử dụng client scope, role scope và consent nếu áp dụng vẫn cần được kiểm tra.

Không phải mọi mapper đều nên nằm trong scope mặc định. Dữ liệu ít dùng hoặc nhạy cảm nên được cấp theo hợp đồng tối thiểu phù hợp, thay vì luôn phát cho mọi phiên.

### Loại đầu ra

Cần kiểm tra mapper được bật cho access token, ID token hay UserInfo. Ứng dụng đang đọc access token sẽ không tự thấy một claim chỉ được cấu hình cho UserInfo.

Ngược lại, phát claim ở tất cả đầu ra chỉ để tránh phân biệt có thể làm dữ liệu lan rộng không cần thiết.

## 13. Ví dụ payload tổng hợp và cách đọc

Giả sử các mapper và phạm vi cho phép tạo access token minh họa:

```json
{
  "iss": "https://sso.example.internal/realms/company",
  "sub": "user-8f42",
  "aud": ["orders-api"],
  "realm_access": {
    "roles": ["employee"]
  },
  "resource_access": {
    "orders-api": {
      "roles": ["order-reader"]
    }
  },
  "groups": ["/departments/operations"],
  "employee_id": "000042",
  "tenant_ids": ["tenant-a"]
}
```

Ứng dụng cần diễn giải theo hợp đồng:

| Dữ liệu | Kết luận có thể rút ra | Kết luận không tự có |
|---|---|---|
| `employee` | Chủ thể có role realm tương ứng trong token này | Được làm mọi việc của nhân viên |
| `order-reader` dưới `orders-api` | Có quyền hành động đọc theo chính sách API | Đọc được mọi đơn hàng của mọi tenant |
| Group vận hành | Membership được mapper biểu diễn | Có mọi quyền của bất kỳ group tên gần giống |
| `employee_id` | Mã nghiệp vụ theo nguồn được cấu hình | Là khóa duy nhất toàn cầu không bao giờ thay đổi |
| `tenant_ids` | Một đầu vào membership nếu nguồn có thẩm quyền | Tài nguyên nào cũng thuộc tenant-a hoặc mọi hành động đều được phép |

API phải xác minh token trước khi sử dụng claim, bao gồm issuer, audience và những điều kiện liên quan. Giải mã JSON để quan sát không phải xác minh.

Danh tính nên được liên kết bằng cơ chế ổn định theo hợp đồng, thường dựa vào issuer và subject trong OIDC, có xem xét cấu hình subject thực tế. Không dùng tên hiển thị hoặc email làm khóa bất biến chỉ vì chúng dễ đọc.

## 14. Không đưa toàn bộ mô hình tổ chức vào token

Một người dùng có thể thuộc nhiều group, giữ nhiều role hoặc có membership ở hàng trăm tenant. Phát toàn bộ dữ liệu có thể làm token lớn, tiết lộ cấu trúc tổ chức và tạo chi phí ở các proxy hoặc ứng dụng nhận token.

Hãy hỏi từng claim có cần cho client và API nhận token không. Một API chỉ cần quyền đọc đơn hàng không nhất thiết cần biết các group tuyển dụng, mã phòng ban cũ hoặc role ở hệ thống tài chính.

Nếu membership lớn hoặc thay đổi nhanh, có thể cần tra cứu tại một dịch vụ có thẩm quyền hoặc mô hình quyền khác phù hợp kiến trúc, thay vì cố nhét mọi dữ liệu vào một JWT dài hạn.

### JWT ký không đồng nghĩa nội dung bí mật

Payload JWT thông thường có thể được bên giữ token đọc. Chữ ký bảo vệ tính toàn vẹn, không tự mã hóa dữ liệu.

Không đưa mật khẩu, token khác, mã OTP, dữ liệu cá nhân không cần thiết hoặc lý do kỷ luật vào claim. Cũng không ghi token thật vào repository hoặc công cụ giải mã công khai.

## 15. Quy trình cấu hình có thể kiểm tra

### Bước 1: chốt schema với ứng dụng

Ghi tên claim, kiểu, trường hợp thiếu dữ liệu, nguồn ghi và mục đích sử dụng. Xác định rõ claim nào ảnh hưởng quyết định quyền.

### Bước 2: chuẩn bị dữ liệu thử nghiệm

Tạo những người dùng có role, group và thuộc tính khác nhau. Dùng dữ liệu giả, tránh phải lưu token chứa hồ sơ thật vào bằng chứng thử nghiệm.

### Bước 3: chọn mapper và nơi quản lý

Dùng mapper realm role, client role, group membership, user property hoặc user attribute phù hợp. Chọn client scope dùng chung hoặc cấu hình riêng theo phạm vi cần thiết.

### Bước 4: giới hạn phạm vi và đầu ra

Kiểm tra liên kết default/optional, role scope mappings, Full Scope Allowed, mapper audience và loại token. Không coi một mapper đơn lẻ là toàn bộ cấu hình token.

### Bước 5: lấy token mới

Dùng đúng luồng thực tế của client, đúng chủ thể và đúng scope. Với service account, kiểm tra dữ liệu của danh tính dịch vụ thay vì mong nó có toàn bộ hồ sơ của một nhân viên.

### Bước 6: kiểm tra schema và hành vi

Xác minh claim có đúng kiểu, đúng namespace và chỉ có dữ liệu được phép. Sau đó thử API với trường hợp được phép và bị từ chối, gồm tenant khác và tài nguyên không thuộc quyền sở hữu.

### Bước 7: đọc lại cấu hình hiệu lực

Nếu cấu hình được tạo bằng Admin REST hoặc công cụ import, kiểm tra mapper thực tế sau áp dụng. Không chỉ nhìn payload đầu vào rồi kết luận máy chủ đã sử dụng đúng mọi trường.

## 16. Ma trận kiểm tra nên có

| Trường hợp | Điều cần xác minh |
|---|---|
| Role gán trực tiếp | Claim role đúng phạm vi và namespace |
| Role qua group | Không bỏ sót nguồn quyền gián tiếp |
| Role qua composite | Mở rộng quyền theo thiết kế, scope không vô tình quá rộng |
| Hai client có role trùng tên | API không nhận nhầm namespace |
| Hai group trùng tên ở nhánh khác nhau | Full path hoặc quy tắc định danh phân biệt đúng |
| Thuộc tính một giá trị | Claim có kiểu đúng hợp đồng |
| Thuộc tính đa trị có một phần tử | Vẫn là mảng nếu schema yêu cầu mảng |
| Thuộc tính không tồn tại | Không có giá trị mặc định làm tăng quyền |
| Chuỗi `false` và boolean `false` | Ứng dụng không nhầm kiểu để cho phép |
| Người dùng thử sửa thuộc tính đặc quyền | Không có đường ghi ngoài thẩm quyền |
| Optional scope không được yêu cầu | Không tự phát dữ liệu theo giả định sai |
| Mapper chỉ bật cho UserInfo | Không kỳ vọng claim trong loại token khác |
| Service account | Claim và role phù hợp danh tính dịch vụ |
| Token cũ sau thu hồi role | Hiểu độ trễ tại API và cơ chế xử lý |

Kiểm tra quyền không nên chỉ dùng một tài khoản quản trị có nhiều role sẵn. Tài khoản tối thiểu giúp thấy rõ mapper hoặc nguồn quyền nào đang tạo kết quả.

## 17. Chẩn đoán claim bị thiếu hoặc sai

### Claim bị thiếu

Kiểm tra lần lượt:

1. Đang xem đúng token hoặc đầu ra chưa?
2. Token có được phát hành sau thay đổi không?
3. Mapper nằm ở đâu và có hiệu lực với client này không?
4. Scope đã được liên kết và áp dụng đúng không?
5. Dữ liệu nguồn có tồn tại, đúng tên và đúng kiểu không?
6. Nếu là role, role có hiệu lực và được phép trong phạm vi token không?
7. Nếu là group, đang quan sát membership thực tế hay chỉ suy từ role kế thừa?
8. Có chính sách hoặc chế độ phát token nào thay đổi dữ liệu đầu ra không?

### Claim sai hoặc quá rộng

Tìm mapper trùng tên claim, client scope mặc định ngoài dự kiến, nguồn broker/federation ghi dữ liệu, thuộc tính người dùng tự sửa và cấu hình Full Scope Allowed hoặc composite role rộng.

Không sửa bằng cách gom mọi role/group/attribute vào cùng một claim để ứng dụng “đọc đâu cũng thấy”. Cách đó làm mất ngữ nghĩa và tăng nguy cơ diễn giải sai quyền.

## 18. Thay đổi dữ liệu và thu hồi quyền

Đổi role, membership hoặc thuộc tính trong Keycloak không sửa trực tiếp payload JWT đã phát hành.

Ví dụ:

```text
09:00  Token có tenant_ids = [tenant-a].
09:05  Membership tenant-a bị thu hồi tại nguồn.
09:06  API vẫn nhận token cũ.
```

Nếu API chỉ xác minh cục bộ chữ ký và thời hạn, dữ liệu cũ có thể tiếp tục được sử dụng trong thời gian token còn hiệu lực. Chính sách cần tính đến độ trễ này, nhất là với quyền đặc biệt hoặc membership thay đổi nhanh.

Cần kiểm tra token mới, refresh, phiên, cơ chế thu hồi và khả năng tra cứu trạng thái tại nơi thực thi quyền theo kiến trúc. Không coi việc claim đã biến mất khỏi token mới là bằng chứng mọi token cũ đã ngừng hiệu lực.

Nếu thay đổi tên hoặc kiểu claim, có thể cần giai đoạn chuyển tiếp có thời hạn. Không cho ứng dụng chấp nhận quá nhiều biến thể vô thời hạn vì sẽ khó biết nguồn nào đang có thẩm quyền.

## 19. Quản trị mapper dùng chung

Một thay đổi mapper có thể ảnh hưởng nhiều ứng dụng mà không thay đổi role của bất kỳ người dùng nào. Ví dụ, chuyển `tenant_ids` sang kiểu chuỗi thay vì mảng có thể làm các API diễn giải khác nhau.

Mỗi mapper hoặc client scope dùng chung cần có:

- Chủ sở hữu hợp đồng dữ liệu.
- Danh sách client và đầu ra phụ thuộc.
- Nguồn dữ liệu cùng quyền ghi.
- Schema đã thống nhất.
- Kiểm tra trường hợp thiếu, một và nhiều giá trị.
- Quy trình thay đổi, quay lại và xử lý token cũ.

Cấu hình tự động, template và thay đổi trên Admin Console phải nhất quán với nguồn quản trị chính thức. Bằng chứng nên ghi cấu hình cùng kết quả đã che dữ liệu nhạy cảm, không lưu credential hoặc token thật để tiện đối chiếu.

## 20. Sai lầm thường gặp

| Sai lầm | Cách điều chỉnh |
|---|---|
| Có role trong Keycloak thì mọi token đều có | Kiểm tra scope, mapper và loại đầu ra |
| Role trùng tên ở hai client là cùng quyền | Giữ namespace client và kiểm tra đúng claim |
| Group path là định danh không bao giờ đổi | Quản lý thay đổi cấu trúc group như thay đổi hợp đồng |
| Full Scope Allowed lọc cả group và thuộc tính | Kiểm soát từng mapper và nguồn dữ liệu riêng |
| Thuộc tính tự khai báo có chữ ký nên đủ tin cậy | Bảo vệ quyền ghi và xác nhận nguồn có thẩm quyền |
| Một giá trị thì đổi mảng thành chuỗi | Giữ schema ổn định và kiểm tra kiểu |
| Chuỗi `false` được coi như boolean an toàn | Phân biệt kiểu JSON và xác thực dữ liệu |
| Nhiều mapper cùng ghi claim để dự phòng | Dùng một nguồn rõ ràng, không dựa vào thứ tự ghi đè |
| Claim tenant tự giải quyết phân tách dữ liệu | API kiểm tra tenant của tài nguyên và quyền hành động |
| Gỡ mapper là dữ liệu đã phát biến mất | Xử lý token cũ và bản sao tại ứng dụng riêng |

## 21. Câu hỏi tự đánh giá

1. Protocol mapper đầu ra khác với phép gán role và identity provider mapper ở điểm nào?
2. Vì sao nên giữ client ID trong namespace của client role?
3. Full path giúp giải quyết vấn đề gì khi nhiều group cùng tên?
4. Nếu đổi tên group, những ứng dụng nào có thể bị ảnh hưởng dù role không đổi?
5. Tại sao mã nhân viên có thể cần kiểu chuỗi thay vì số?
6. Một claim `tenant_ids` cần những điều kiện gì để trở thành đầu vào đáng tin cậy cho phân quyền?
7. Tắt Full Scope Allowed có tự giới hạn claim group không?
8. Khi một mapper chỉ áp dụng cho UserInfo, phải kiểm tra dữ liệu ở đâu?
9. API cần làm gì ngoài việc nhìn thấy `order-reader` trong payload?
10. Vì sao thay đổi mapper dùng chung cần kiểm tra token cũ và tất cả client liên kết?

Ánh xạ tốt giữ nguyên ý nghĩa và phạm vi tin cậy của dữ liệu từ nguồn đến ứng dụng. Role cần namespace rõ ràng, group cần cách định danh được thống nhất, thuộc tính cần kiểu ổn định và quyền ghi đúng thẩm quyền. Sau khi phát claim, ứng dụng vẫn phải xác minh token và thực thi quyền trên tài nguyên cụ thể.