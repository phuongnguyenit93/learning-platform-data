# Phân biệt tên hiển thị với mã định danh kỹ thuật

Một quản trị viên thấy ứng dụng “Cổng nhân viên” trong giao diện nhưng cấu hình OIDC dùng `employee-portal`, còn Admin REST API yêu cầu một giá trị `id` khác. Cả ba đều liên quan tới cùng client nhưng không thể thay thế nhau tùy ý.

Bài học phân biệt ba lớp: **nhãn dành cho con người**, **tên kỹ thuật trong giao thức hoặc cấu hình** và **ID của đối tượng trong hệ thống quản trị**. Hiểu đúng lớp nào đang được dùng giúp tránh sửa nhầm đối tượng, mất liên kết tài khoản hoặc gây gián đoạn khi đổi tên.

## 1. Ba lớp định danh

| Lớp | Mục đích | Ví dụ với một client |
| --- | --- | --- |
| Tên hiển thị | Giúp người dùng nhận biết ứng dụng | `Cổng nhân viên` |
| Tên kỹ thuật trong hợp đồng tích hợp | Được ứng dụng dùng khi giao tiếp giao thức | `clientId = employee-portal` |
| ID đối tượng quản trị | Tham chiếu chính xác bản ghi trong Admin API và quan hệ nội bộ | `id = 7c4e3d91-0c9a-4d13-9444-cd3fa21d07ad` |

Tên hiển thị có thể được viết bằng ngôn ngữ của người dùng và có thể thay đổi theo nhu cầu thương hiệu. Tên kỹ thuật thường được đưa vào cấu hình ứng dụng, thông điệp hoặc URL. ID đối tượng thường được phần mềm dùng để tham chiếu bản ghi cụ thể.

Đừng kết luận một trường là “chỉ hiển thị” vì nó có tên `name`. Với một loại đối tượng khác, `name` có thể là tên role được phát hành trong token. Luôn đọc schema của đúng loại đối tượng và tham số của đúng endpoint.

## 2. Client: `name`, `clientId` và `id`

Một biểu diễn rút gọn minh họa:

```json
{
  "id": "7c4e3d91-0c9a-4d13-9444-cd3fa21d07ad",
  "clientId": "employee-portal",
  "name": "Cổng nhân viên",
  "description": "Ứng dụng nhân sự nội bộ"
}
```

- `name` giúp người dùng và quản trị viên nhận biết client trên giao diện sử dụng nó.
- `clientId` định danh client trong hợp đồng giao thức, chẳng hạn tham số `client_id` của một yêu cầu OIDC.
- `id` định danh đối tượng client trong Admin REST API.

Ví dụ giao thức:

```text
client_id=employee-portal
```

Ví dụ endpoint quản trị:

```http
GET /admin/realms/workforce/clients/7c4e3d91-0c9a-4d13-9444-cd3fa21d07ad
```

Admin REST API phân biệt rõ `{client-uuid}` là ID của client, không phải `clientId`; đồng thời `{realm}` trong các endpoint này là tên realm. Xem [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

Nếu đưa `employee-portal` vào vị trí yêu cầu ID đối tượng, request có thể không tìm thấy client. Không “sửa” bằng cách tạo thêm một client cùng ý nghĩa trước khi xác minh loại định danh đang dùng.

## 3. Realm: tên trong URL và tên hiển thị

Một realm có thể mang tên kỹ thuật `workforce` nhưng hiển thị cho người dùng là “Đăng nhập công ty”. Tên kỹ thuật tham gia các đường dẫn như:

```text
https://login.example.test/realms/workforce
https://login.example.test/realms/workforce/.well-known/openid-configuration
```

Tên hiển thị có vai trò giao diện; nó không thay thế `workforce` trong những URL trên.

Điểm đặc biệt cần nhớ: nhiều endpoint Admin API dùng tên realm trong đường dẫn dù realm representation cũng có trường `id`. Không áp dụng quy tắc “mọi path parameter đều là UUID”.

Đổi tên kỹ thuật realm có thể ảnh hưởng issuer và các URL tích hợp. Vì issuer là một phần hợp đồng tin cậy của OIDC, thay đổi này cần được xem như thay đổi tích hợp có kế hoạch. Đổi nhãn hiển thị cũng cần kiểm tra trải nghiệm, nhưng phạm vi tác động khác với đổi tên trong URL.

## 4. Người dùng: tên thật, username, email, ID và subject

Một người dùng có nhiều thuộc tính cùng có vẻ dùng để “nhận diện”:

| Thuộc tính | Dùng cho việc gì? | Giới hạn cần hiểu |
| --- | --- | --- |
| Họ tên | Hiển thị và giao tiếp với người dùng | Có thể trùng hoặc thay đổi |
| Username | Tên đăng nhập theo chính sách realm | Không nên coi là bất biến qua mọi quy trình |
| Email | Liên hệ, đăng nhập hoặc claim theo cấu hình | Có thể đổi, chưa xác minh hoặc trùng giữa các phạm vi |
| User `id` | Tham chiếu đối tượng người dùng trong quản trị | Có phạm vi và vòng đời của hệ thống lưu danh tính |
| OIDC `sub` | Subject do issuer phát hành cho client theo giao thức | Không được giả định bằng email hoặc luôn bằng user ID nội bộ |

Với ứng dụng OIDC, cặp `iss` và `sub` là nền tảng để liên kết tài khoản theo contract danh tính. OpenID Connect phân biệt subject public và pairwise; một subject có thể được thiết kế khác nhau theo phạm vi client. Xem [Subject Identifier Types trong OIDC Core](https://openid.net/specs/openid-connect-core-1_0.html#SubjectIDTypes).

Ví dụ hai tài khoản đều hiển thị là “Nguyễn Văn An” không đồng nghĩa cùng danh tính. Cùng email ở hai issuer khác nhau cũng không đủ căn cứ tự gộp tài khoản.

Nếu một nhân viên đổi họ tên hoặc địa chỉ email, dữ liệu đơn hàng của ứng dụng không nên bị chuyển sang một người khác chỉ vì khóa liên kết được xây bằng nhãn hiển thị. Việc nối danh tính giữa các issuer, realm hoặc hệ thống cần quy trình liên kết được kiểm chứng.

## 5. Role và group: tên dễ đọc vẫn có thể là hợp đồng kỹ thuật

### Role

Một role có thể có ID đối tượng và tên như `approve-invoice`. Tên role có thể xuất hiện trong claim mà API dùng để ra quyết định. Do đó đổi tên role có thể làm API không tìm thấy quyền dự kiến dù người dùng vẫn được gán đúng bản ghi role trong Keycloak.

Đổi mô tả role để người quản trị hiểu rõ hơn khác với đổi tên role được API sử dụng. Trước khi đổi tên, cần tìm nơi tiêu thụ role: token mapper, policy, mã ứng dụng, tài liệu tích hợp và các công cụ provisioning.

Ngoài tên role, còn phải giữ phạm vi của nó:

```text
Realm role: employee
Client role thuộc invoice-api: approve
Client role thuộc inventory-api: approve
```

Hai client role cùng tên `approve` là hai đối tượng và hai ý nghĩa khác nhau. Tên đơn lẻ không đủ để chọn role khi gán quyền tự động.

### Group

Group có tên, ID và vị trí trong cây. Một đường dẫn như `/employees/finance` giúp con người thấy quan hệ phân cấp, nhưng có thể thay đổi khi đổi tên hoặc chuyển group.

Nếu ứng dụng dùng group path trong claim để quyết định quyền, thao tác chuyển nhánh là thay đổi hợp đồng quyền. Nếu automation dùng group ID, nó vẫn cần kiểm tra quan hệ và quyền kế thừa sau thay đổi; ID không thay thế việc hiểu nội dung đối tượng.

## 6. Bản đồ tham chiếu khi làm việc với Keycloak

| Đối tượng | Nhãn/tên thường thấy | Định danh cần đối chiếu trong kỹ thuật |
| --- | --- | --- |
| Realm | Tên hiển thị của màn hình đăng nhập | Realm name trong URL/issuer; ID theo schema quản trị |
| Client | Tên ứng dụng | `clientId` cho giao thức; `id` cho các endpoint yêu cầu client UUID |
| Người dùng | Họ tên, username, email | User ID trong quản trị; issuer–subject trong OIDC |
| Role | Tên và mô tả role | ID hoặc tên theo endpoint, kèm phạm vi realm/client |
| Group | Tên và path | Group ID trong endpoint tương ứng; path có thể được mapper phát hành |
| Identity provider | Nhãn nhà cung cấp để người dùng chọn | Alias và các tham chiếu kỹ thuật theo cấu hình |

Bảng là cách đặt câu hỏi, không phải quy tắc thay thế tài liệu API. Một endpoint có thể nhận tên role, endpoint khác nhận ID. Trước thao tác, xác định schema và đọc lại đối tượng đã được resolve.

## 7. Resolve đúng đối tượng trước khi thao tác

Giả sử automation nhận cấu hình:

```text
realmName = workforce
clientId  = employee-portal
```

Quy trình đọc an toàn về mặt định danh:

1. Xác định đúng môi trường và hostname quản trị.
2. Dùng `realmName` theo contract endpoint.
3. Tìm client theo `clientId` trong đúng realm.
4. Kiểm tra kết quả khớp chính xác và có đúng một đối tượng dự kiến.
5. Lấy `id` của đối tượng đó cho endpoint yêu cầu client UUID.
6. Đọc lại đối tượng qua ID và đối chiếu `clientId` cùng các thuộc tính quan trọng.
7. Mới thực hiện thay đổi trong phạm vi đã xác định.

Ví dụ các request đọc minh họa, chưa bao gồm xác thực quản trị:

```http
GET /admin/realms/workforce/clients?clientId=employee-portal

GET /admin/realms/workforce/clients/7c4e3d91-0c9a-4d13-9444-cd3fa21d07ad
```

Không chọn phần tử đầu tiên của một kết quả tìm kiếm mơ hồ rồi sửa nó. Tên hiển thị giống nhau, kết quả phân trang hoặc bộ lọc tìm kiếm khác kỳ vọng đều có thể khiến thao tác trúng sai đối tượng.

## 8. Định danh kỹ thuật cũng có vòng đời

### Đổi nhãn hiển thị

Thông thường nhằm cập nhật thương hiệu hoặc cách trình bày. Cần kiểm tra màn hình đăng nhập, account console hoặc nơi hiển thị có liên quan. Không mặc định phải đổi `clientId` chỉ để nhãn người dùng dễ hiểu hơn.

### Đổi tên kỹ thuật

Có thể ảnh hưởng cấu hình client, role claim, URL hoặc issuer. Cần kiểm kê các bên tiêu thụ và thử cả đăng nhập, refresh, logout, API cùng tác vụ quản trị.

### Xóa rồi tạo lại

Một đối tượng được tạo lại có thể mang cùng tên nhưng có ID khác. Những tham chiếu cũ hoặc liên kết dữ liệu không tự được sửa chỉ vì nhãn mới nhìn giống nhãn cũ.

### Import, di chuyển hoặc phục hồi

Việc giữ hay thay ID phụ thuộc công cụ, dữ liệu đầu vào và quy trình. Không giả định mọi import đều bảo toàn định danh. Phải đối chiếu sau thao tác, đặc biệt với user ID/subject, client ID và các role/group được ứng dụng tham chiếu.

Độ ổn định của một định danh cần được xem trong phạm vi cụ thể: cùng đối tượng, cùng hệ thống và quy trình nào. UUID không có nghĩa là “toàn cầu, bất biến và tự liên kết giữa mọi môi trường”.

## 9. Ví dụ thay thương hiệu ứng dụng

Công ty đổi “Cổng nhân viên” thành “Không gian làm việc”. Nhu cầu thực sự chỉ là người dùng thấy nhãn mới khi đăng nhập.

| Giá trị | Trước | Sau dự kiến |
| --- | --- | --- |
| Tên hiển thị client | Cổng nhân viên | Không gian làm việc |
| `clientId` | `employee-portal` | Giữ theo hợp đồng tích hợp hiện tại |
| ID đối tượng | `7c4e...07ad` | Vẫn là cùng đối tượng |
| Callback của ứng dụng | Địa chỉ đã đăng ký | Chỉ đổi nếu ứng dụng thực sự đổi URL |

ID ở bảng được rút gọn cho dễ đọc; khi gọi API phải dùng giá trị đầy đủ đã được xác minh.

Nếu nhóm triển khai đồng thời đổi `clientId`, xóa client cũ và tạo client mới chỉ để thay nhãn, phạm vi công việc đã rộng hơn nhu cầu hiển thị. Cần đánh giá tác động tới secret, cấu hình ứng dụng, quyền, mapper và liên kết quản trị như một migration thực sự.

## 10. Tên hiển thị không phải dữ liệu đáng tin để cấp quyền

Một nhãn có thể giống tên ứng dụng nội bộ đáng tin, nhưng không chứng minh quan hệ tin cậy. Một client có `name` là “Quản trị công ty” không tự được cấp quyền quản trị; một người dùng đặt họ tên thành “Administrator” không có quyền đặc biệt.

Các quyết định truy cập phải dựa trên bằng chứng đã kiểm chứng và hợp đồng phân quyền:

```text
Không dùng:
    displayName == "Quản trị viên"

Cần kiểm tra theo thiết kế:
    token hợp lệ từ issuer được tin cậy
    audience phù hợp
    role/permission đúng phạm vi
    điều kiện đối với tài nguyên hiện tại
```

ID cũng không phải bí mật hay bằng chứng quyền sở hữu. Biết user ID hoặc group ID của người khác không cho phép đọc/sửa đối tượng. Endpoint vẫn cần xác thực và phân quyền thích hợp.

## 11. Cách ghi log và tài liệu để tránh mơ hồ

Một dòng sự kiện hữu ích nên phân biệt trường:

```json
{
  "environment": "lab",
  "realmName": "workforce",
  "clientId": "employee-portal",
  "clientObjectId": "7c4e3d91-0c9a-4d13-9444-cd3fa21d07ad",
  "clientDisplayName": "Cổng nhân viên",
  "action": "configuration-read"
}
```

Không đặt mọi giá trị vào một field chung tên `client`. Khi sự cố xảy ra, người đọc cần biết đó là tên giao thức hay ID đối tượng.

Với người dùng, log phải tuân theo nhu cầu và chính sách bảo vệ dữ liệu: định danh kỹ thuật vẫn có thể là dữ liệu cá nhân. Không ghi token, mật khẩu hoặc secret để bổ sung ngữ cảnh định danh. Dùng mã tương quan và tập thuộc tính tối thiểu phù hợp với hệ thống quan sát.

## 12. Bài thực hành kiểm tra hiểu biết

Trong lab với dữ liệu giả:

1. Tạo client có `clientId` dễ nhận diện và tên hiển thị bằng tiếng Việt.
2. Đọc representation để phân biệt `id`, `clientId` và `name`.
3. Đổi tên hiển thị, kiểm tra đăng nhập vẫn dùng `client_id` nào.
4. Thực hiện hai request đọc: tìm theo `clientId`, sau đó đọc lại bằng client object ID.
5. Tạo hai người có tên hiển thị giống nhau; chứng minh không được nối tài khoản bằng tên đó.
6. Đổi email một người dùng giả và quan sát định danh mà ứng dụng dùng để liên kết tài khoản.
7. Với role/group trong lab, chỉ ra tên nào được đưa vào token và tác động dự kiến nếu đổi tên.

Khi đọc một giá trị như “Cổng nhân viên”, `employee-portal` hoặc một chuỗi UUID, hãy luôn trả lời ba câu: **đây là loại định danh nào, có hiệu lực trong phạm vi nào và bên tiêu thụ nào phụ thuộc vào nó**. Trả lời rõ ba câu này giúp những thay đổi tưởng đơn giản về tên không trở thành lỗi danh tính và quyền truy cập.