# Realm role khác với client role

Keycloak hỗ trợ hai nơi định nghĩa role: ở cấp realm và ở cấp client. Khác biệt chính nằm ở phạm vi đặt tên và nơi quản lý ý nghĩa của role. Realm role được định nghĩa trong realm; client role thuộc một client cụ thể trong realm đó.

Cả hai đều có thể biểu diễn quyền hoặc vai trò nghiệp vụ, được gán cho người dùng trực tiếp hoặc gián tiếp, và được đưa vào token theo cấu hình. Chọn đúng loại role giúp tránh tên quyền mơ hồ, giảm phụ thuộc giữa ứng dụng và làm rõ ứng dụng nào chịu trách nhiệm diễn giải quyền.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích phạm vi của realm role và client role mà không đồng nhất phạm vi với quyền thực thi.
- Đọc các claim role thường gặp trong access token Keycloak.
- Chọn loại role phù hợp cho quyền dùng chung và quyền riêng của một ứng dụng.
- Phân biệt role được gán cho chủ thể, role được đưa vào token và quyền mà API thực sự cho phép.
- Nhận biết các sai lầm liên quan đến audience, client scope, service account và hệ thống đa tenant.

Các ví dụ sử dụng OIDC để minh họa token và API, nhưng cách phân chia realm role, client role là mô hình role của Keycloak. Nếu tích hợp bằng SAML, dữ liệu role được truyền qua mapper và assertion theo cấu hình tương ứng, không qua cấu trúc JWT minh họa trong bài.

## 2. Realm, client và role nằm ở đâu?

Giả sử tổ chức có realm `company`, trong đó có ba client:

- `employee-portal`: ứng dụng cổng nhân viên.
- `orders-api`: API quản lý đơn hàng.
- `billing-api`: API quản lý hóa đơn.

Realm là ranh giới quản lý danh tính và cấu hình bảo mật của tập ứng dụng này. Client biểu diễn một ứng dụng hoặc thành phần tham gia giao thức theo thiết kế triển khai; chẳng hạn ứng dụng web yêu cầu đăng nhập hoặc API được mô hình hóa để quản lý quyền và audience.

Role có thể được định nghĩa như sau:

```text
realm: company
|
+-- realm roles
|   +-- employee
|   +-- external-contractor
|   +-- finance-supervisor
|
+-- client: employee-portal
|   +-- client roles
|       +-- profile-editor
|       +-- announcement-publisher
|
+-- client: orders-api
|   +-- client roles
|       +-- order-reader
|       +-- order-editor
|
+-- client: billing-api
    +-- client roles
        +-- invoice-reader
        +-- invoice-approver
```

`employee` có danh tính thuộc phạm vi role của realm `company`. `order-reader` thuộc phạm vi client `orders-api`. Hai client khác nhau có thể cùng có role tên `reader` mà đó vẫn là hai role khác nhau.

Nếu `orders-api` và `billing-api` đều có role tên `admin`, việc chỉ lưu hoặc kiểm tra chuỗi `admin` sẽ làm mất thông tin quan trọng: quản trị ứng dụng nào? Với client role, danh tính đầy đủ cần bao gồm client sở hữu role.

Một realm khác cũng có thể định nghĩa realm role tên `employee`. Hai realm role cùng tên ở hai realm không phải một đối tượng role dùng chung.

## 3. Bảng so sánh trực tiếp

| Tiêu chí | Realm role | Client role |
|---|---|---|
| Nơi định nghĩa | Trong realm | Trong một client thuộc realm |
| Phạm vi tên | Phân biệt bằng realm và tên role | Phân biệt bằng realm, client và tên role |
| Ý nghĩa thường dùng | Vai trò hoặc phân loại có ý nghĩa chung cho nhiều ứng dụng | Quyền hoặc vai trò thuộc miền nghiệp vụ của một ứng dụng/API |
| Có thể gán cho người dùng | Có | Có |
| Có thể gán qua group | Có | Có |
| Có thể tham gia composite role | Có, theo cấu hình | Có, theo cấu hình |
| Vị trí claim thường gặp trong token OIDC | `realm_access.roles` | `resource_access.<client-id>.roles` |
| Có tự cấp quyền ở mọi ứng dụng không | Không | Không |
| Có tự bảo vệ endpoint của API không | Không | Không |
| Ai phải diễn giải quyền | Ứng dụng hoặc lớp thực thi chính sách | Ứng dụng hoặc lớp thực thi chính sách |
| Điểm cần quản trị | Tránh biến role dùng chung thành tập quyền ứng dụng khó kiểm soát | Tránh tạo quá nhiều role trùng ý nghĩa và tích hợp nhầm namespace |

Những vị trí claim trên là cấu trúc thường gặp khi sử dụng các mapper role tương ứng của Keycloak. Mapper, client scope và cấu hình phát token có thể làm token có cấu trúc khác. Không coi một ví dụ token là hợp đồng mặc định bất biến cho mọi realm.

## 4. Realm role: dùng chung về ý nghĩa, không tự dùng chung về quyền

Realm role phù hợp khi một khái niệm có cùng ý nghĩa trong nhiều ứng dụng và cần được quản lý ở cấp realm.

Ví dụ:

- `employee`: người có quan hệ nhân viên đã được xác nhận.
- `external-contractor`: cộng tác viên ngoài tổ chức.
- `finance-supervisor`: vai trò tổ chức được nhiều ứng dụng tài chính cùng sử dụng.

Một người dùng có realm role `employee` không vì thế tự động được đọc đơn hàng, phê duyệt hóa đơn hoặc quản trị cổng nhân viên. Mỗi ứng dụng phải có quy tắc cụ thể về việc nó chấp nhận role này để làm gì.

Ví dụ chính sách có thể là:

```text
employee-portal:
  employee -> được xem thông báo dành cho nhân viên

orders-api:
  employee -> chưa đủ để xem đơn hàng
  order-reader của orders-api -> có quyền đọc đơn hàng theo phạm vi dữ liệu

billing-api:
  employee -> chưa đủ để phê duyệt hóa đơn
  invoice-approver của billing-api -> có quyền phê duyệt theo chính sách nghiệp vụ
```

Cụm từ “realm role áp dụng cho toàn realm” nên được hiểu là role được định nghĩa và có thể được tham chiếu ở cấp realm. Nó không phải một quyền quản trị toàn realm, cũng không tự trở thành quyền ở mọi client.

### Khi realm role là lựa chọn hợp lý

Chọn realm role khi:

1. Khái niệm có một định nghĩa thống nhất giữa các ứng dụng tham gia.
2. Có chủ sở hữu rõ ràng cho việc cấp và thu hồi role.
3. Nhiều ứng dụng thực sự cần dùng chung khái niệm đó.
4. Việc thay đổi ý nghĩa role được phối hợp giữa các bên sử dụng.

Không nên tạo realm role `orders-read`, `orders-write`, `billing-read`, `billing-approve` chỉ vì việc chọn menu realm role thuận tiện hơn. Cách đó vẫn có thể hoạt động, nhưng đưa toàn bộ danh mục quyền riêng của nhiều ứng dụng lên cùng một namespace và làm tăng phụ thuộc quản trị.

### Không phải mọi thuộc tính dùng chung đều nên là role

Các dữ liệu như mã nhân viên, tên phòng ban hoặc quốc gia không tự nhiên trở thành role chỉ vì nhiều ứng dụng cần đọc chúng. Nếu đó là dữ liệu mô tả người dùng, thuộc tính hồ sơ có thể phù hợp hơn; nếu đó là một tập người cần quản lý chung, group có thể hữu ích.

Role nên thể hiện một khái niệm có ý nghĩa trong quyết định cấp quyền. Tránh tạo một role cho từng giá trị dữ liệu chỉ để mang dữ liệu đó trong token.

## 5. Client role: quyền thuộc về một ứng dụng hoặc API

Client role phù hợp cho những quyền mà một ứng dụng có quyền định nghĩa và thay đổi theo nhu cầu nghiệp vụ của nó.

Với `orders-api`:

| Client role | Ý nghĩa ví dụ |
|---|---|
| `order-reader` | Được thực hiện các thao tác đọc đơn hàng trong phạm vi được cấp |
| `order-editor` | Được thay đổi các trường đơn hàng mà chính sách cho phép |
| `order-canceller` | Được yêu cầu hủy đơn theo điều kiện nghiệp vụ |

Với `billing-api`:

| Client role | Ý nghĩa ví dụ |
|---|---|
| `invoice-reader` | Được đọc hóa đơn trong phạm vi được cấp |
| `invoice-approver` | Được thực hiện bước phê duyệt hóa đơn |

Tách client role làm rõ rằng `order-editor` là một phần hợp đồng phân quyền của `orders-api`. Nhóm phát triển API có thể thay đổi cách kiểm tra nghiệp vụ mà không phải định nghĩa lại một realm role chung cho mọi ứng dụng.

### Client role không phải role của bản thân client một cách tự động

Tên “client role” dễ tạo một hiểu nhầm: role thuộc client nào thì client đó tự có quyền ấy. Thực tế, đây là nơi định nghĩa role. Role còn phải được gán cho chủ thể phù hợp.

Chủ thể có thể là:

- Một người dùng đăng nhập tương tác.
- Người dùng nhận role qua group hoặc composite.
- Service account của một client được cấu hình để gọi dịch vụ.

Định nghĩa `invoice-reader` dưới `billing-api` không tự cấp quyền này cho `employee-portal` hoặc cho mọi người đăng nhập vào `billing-api`.

Một ứng dụng nền gọi bằng client credentials có tập quyền gắn với service account theo cấu hình. Việc client xác thực thành công chứng minh danh tính của client trong giao thức, không tự chứng minh nó được đọc tất cả hóa đơn.

## 6. Role được gán, role trong token và quyền thực tế

Ba khái niệm này có liên hệ nhưng không đồng nhất.

```text
Role có hiệu lực đối với chủ thể
    |
    | lọc theo cấu hình scope của client và yêu cầu cấp token
    v
Role được phép đưa vào token
    |
    | protocol mapper và cấu hình loại token
    v
Claim mà ứng dụng nhận được
    |
    | xác minh token + chính sách của ứng dụng + dữ liệu tài nguyên
    v
Quyết định cho phép hoặc từ chối
```

### 6.1. Role có hiệu lực đối với chủ thể

Tập role có hiệu lực có thể đến từ:

- Gán trực tiếp cho người dùng.
- Group mà người dùng tham gia và quan hệ kế thừa liên quan.
- Composite role chứa các role khác.
- Cơ chế ánh xạ được cấu hình khi liên kết nguồn danh tính hoặc thư mục.

Nếu chỉ nhìn danh sách gán trực tiếp, bạn có thể bỏ sót quyền nhận qua group hoặc composite.

### 6.2. Role được đưa vào token

Người dùng có role không bảo đảm role đó sẽ xuất hiện trong mọi token cấp cho mọi client. Những yếu tố cần kiểm tra gồm:

- Role scope mappings của client hoặc client scope có hiệu lực.
- Cấu hình Full Scope Allowed của client.
- Các client scope mặc định, tùy chọn và scope được yêu cầu.
- Protocol mapper đưa realm role hoặc client role vào claim nào.
- Mapper có được bật cho access token, ID token hoặc loại đầu ra đang kiểm tra hay không.

Khi Full Scope Allowed được bật, phạm vi role có thể rộng hơn cần thiết. Khi tắt, cần cấu hình role scope phù hợp để chỉ cho phép những role cần đưa vào token. Dù ở chế độ nào, mapper và loại token vẫn quyết định dữ liệu thực tế xuất hiện ở đâu.

Role scope mapping không tự cấp role cho người dùng. Nó tham gia xác định role nào được phép thể hiện trong token; chủ thể vẫn cần có role có hiệu lực tương ứng.

### 6.3. Quyền được thực thi ở ứng dụng

Token chứa `invoice-approver` không tự bảo vệ route HTTP nào. API phải xác minh token, đọc đúng claim và áp dụng chính sách tương ứng.

Ngay cả khi role hợp lệ, phê duyệt hóa đơn còn có thể yêu cầu:

- Người dùng thuộc cùng tenant với hóa đơn.
- Giá trị hóa đơn không vượt hạn mức được giao.
- Người phê duyệt không phải người tạo hóa đơn.
- Hóa đơn đang ở trạng thái cho phép phê duyệt.

Role là một phần đầu vào của quyết định phân quyền, không phải bản thay thế toàn bộ quy tắc nghiệp vụ.

## 7. Đọc realm role và client role trong access token

Một payload access token minh họa có thể như sau:

```json
{
  "iss": "https://sso.example.internal/realms/company",
  "sub": "user-8f42",
  "aud": ["orders-api"],
  "azp": "employee-portal",
  "exp": 1806568200,
  "scope": "openid profile",
  "realm_access": {
    "roles": ["employee"]
  },
  "resource_access": {
    "orders-api": {
      "roles": ["order-reader"]
    }
  }
}
```

Đây là dữ liệu minh họa để đọc cấu trúc, không phải token có thể sử dụng để gọi API.

### Diễn giải từng phần

- `realm_access.roles` chứa realm role `employee` theo mapper đang được sử dụng.
- `resource_access.orders-api.roles` chứa client role `order-reader` của `orders-api`.
- `aud` mô tả đối tượng nhận token; ở đây là `orders-api`.
- `azp` cho biết client liên quan đến việc yêu cầu token theo ngữ cảnh token; ở đây là `employee-portal`.
- `scope` là claim scope của giao thức theo cấu hình, không phải danh sách tất cả role của người dùng.

Ứng dụng phải kiểm tra đúng namespace. `resource_access.orders-api.roles` và `resource_access.billing-api.roles` có ý nghĩa khác nhau, dù trong cả hai mảng có cùng chuỗi `reader`.

Nếu API sử dụng một mapper tùy biến đưa role vào claim khác, ứng dụng cần đọc theo hợp đồng đó. Không nên thử đọc lần lượt mọi claim và cho phép truy cập ngay khi tìm thấy một chuỗi có vẻ phù hợp.

### Thiếu claim không có nghĩa là có quyền mặc định

Nếu token không có `resource_access.orders-api`, API phải xử lý như không có role cần thiết theo hợp đồng đang áp dụng. Không lấy role của một client khác để bù vào hoặc xem thiếu claim là trường hợp “người dùng nội bộ nên được cho phép”.

Trong một bước điều tra, việc thiếu claim có thể do chưa gán role, scope chưa cho phép, mapper chưa đưa claim vào loại token đó hoặc đang dùng token phát hành trước khi đổi cấu hình. Các nguyên nhân này cần được kiểm tra tại nguồn.

## 8. Audience và role là hai phép kiểm tra khác nhau

Một lỗi nghiêm trọng là chỉ kiểm tra token có chữ ký hợp lệ và có role cần thiết, nhưng không kiểm tra token có được phát hành cho API này hay không.

Ví dụ một token dùng cho `employee-portal` có thể chứa dữ liệu role do cấu hình phạm vi quá rộng. Nếu `orders-api` chỉ tìm chuỗi `order-reader` rồi cho phép, API có thể chấp nhận token không dành cho mình.

Ngược lại, `aud` có `orders-api` cũng không tự cấp quyền đọc đơn hàng. Nó xác định đối tượng nhận; API vẫn cần kiểm tra quyền cụ thể.

Một trình tự khái quát:

```text
1. Xác minh token bằng cơ chế tin cậy đã cấu hình.
2. Kiểm tra issuer và các điều kiện thời gian cần thiết.
3. Kiểm tra audience có cho phép orders-api nhận token này.
4. Đọc client role trong namespace orders-api.
5. Yêu cầu order-reader cho thao tác đọc đơn hàng.
6. Kiểm tra tenant, quyền sở hữu và điều kiện của từng tài nguyên.
```

Không dùng `azp` để thay thế kiểm tra `aud`. Biết ứng dụng nào đã yêu cầu token là thông tin khác với biết API nào được phép tiếp nhận token.

Trong Keycloak, cách thêm audience phụ thuộc các mapper và client scope được cấu hình. Việc tạo hoặc gán một client role không nên được coi là bằng chứng rằng token chắc chắn có audience mong muốn. Hãy kiểm tra token thực tế của từng luồng.

## 9. Chọn loại role bằng câu hỏi về chủ sở hữu ý nghĩa

Thay vì hỏi “role này có nhiều người dùng không”, hãy hỏi “ai sở hữu định nghĩa và khi thay đổi thì ứng dụng nào chịu ảnh hưởng?”.

| Nhu cầu | Lựa chọn khởi đầu hợp lý | Lý do |
|---|---|---|
| Xác định người thuộc lực lượng nhân viên trong nhiều ứng dụng | Realm role `employee`, nếu đây là điều kiện cấp quyền chung | Có ý nghĩa thống nhất trên nhiều ứng dụng |
| Cho phép sửa đơn hàng | Client role của `orders-api` | Quyền thuộc miền nghiệp vụ của API đơn hàng |
| Cho phép phê duyệt hóa đơn | Client role của `billing-api` | Quy tắc thay đổi theo ứng dụng hóa đơn |
| Gom người dùng theo phòng kế toán | Group, rồi gắn các role phù hợp | Đây là nhu cầu quản lý thành viên và cấp quyền theo tập |
| Lưu mã số nhân viên | Thuộc tính hồ sơ được bảo vệ quyền ghi | Là dữ liệu định danh nghiệp vụ, không tự là quyền |
| Ghi nhận thành viên tenant | Mô hình membership được thiết kế rõ ràng | Một role dùng chung chưa đủ biểu diễn phạm vi tenant |
| Cấp quyền quản trị Keycloak | Role quản trị tích hợp và cơ chế ủy quyền phù hợp | Khác với role nghiệp vụ chỉ trùng tên `admin` |

Đây là hướng thiết kế, không phải lệnh cấm dùng realm role cho quyền ứng dụng. Một hệ thống nhỏ có thể chủ động quản lý quyền ở realm nếu có lý do rõ ràng. Điều quan trọng là chấp nhận các hệ quả về phạm vi tên, quyền quản trị và phụ thuộc giữa ứng dụng.

### Dấu hiệu nên chuyển về client role

- Tên realm role phải luôn có tiền tố ứng dụng để tránh trùng.
- Mỗi nhóm ứng dụng muốn thay đổi danh mục role độc lập.
- Một role cùng tên đang bị hai ứng dụng diễn giải khác nhau.
- Client nhận quá nhiều role không liên quan trong token.
- Người vận hành khó biết ai chịu trách nhiệm phê duyệt việc cấp một role.

### Dấu hiệu realm role có thể phù hợp

- Nhiều ứng dụng đã thống nhất một khái niệm chung.
- Quyền cấp và thu hồi được sở hữu ở cấp tổ chức.
- Thay đổi vai trò cần được áp dụng nhất quán cho nhiều ứng dụng.
- Danh mục role chung đủ nhỏ và có tài liệu về ý nghĩa.

## 10. Kết hợp hai loại role bằng group và composite

Bạn không cần chọn một loại duy nhất cho toàn bộ realm. Một thiết kế thường có cả realm role, client role và group, mỗi thành phần giải quyết một vấn đề riêng.

Ví dụ:

```text
Group: /departments/finance
  realm role:
    employee
  client roles:
    billing-api: invoice-reader

Group: /departments/finance/approvers
  client role:
    billing-api: invoice-approver
```

Group giúp quản lý ai thuộc tập nào. Role mô tả quyền hoặc vai trò được cấp cho tập đó. Chính sách quản lý thành viên group cần được bảo vệ vì thay đổi membership có thể tương đương cấp quyền.

### Composite role

Một composite role có thể gom các role thành một gói. Chẳng hạn realm role `finance-supervisor` được thiết kế chứa:

```text
finance-supervisor
  -> billing-api: invoice-approver
  -> reporting-api: finance-report-reader
```

Khi được gán composite, chủ thể có thể nhận quyền hiệu lực từ các role thành phần. Việc các role nào xuất hiện trong token vẫn phụ thuộc scope và mapper của luồng cấp token.

Composite này tiện cho quản trị, nhưng tạo ra phụ thuộc: thêm một role thành phần có thể tăng quyền cho toàn bộ người đang có `finance-supervisor`. Vì vậy cần rà soát tác động trước khi thay đổi thành phần composite.

Không dùng composite chỉ để che giấu một tập quyền không có chủ sở hữu rõ ràng. Người phê duyệt role tổng cần hiểu những quyền quan trọng mà nó kéo theo.

### Cẩn thận khi thu hồi

Xóa một role gán trực tiếp chưa chắc đã thu hồi quyền nếu người dùng còn nhận cùng role qua group hoặc composite. Khi điều tra quyền, cần xem tập role có hiệu lực và nguồn cấp của từng role.

## 11. Các bước cấu hình và xác minh không phụ thuộc giao diện cụ thể

Tên mục và vị trí trong Admin Console có thể thay đổi giữa phiên bản. Quy trình dưới đây tập trung vào kết quả cấu hình cần đạt.

### Bước 1: định nghĩa hợp đồng quyền

Lập danh sách:

| Quyền hoặc vai trò | Nơi định nghĩa | Bên sở hữu | Nơi kiểm tra |
|---|---|---|---|
| `employee` | Realm `company` | Quản trị danh tính tổ chức | Cổng nhân viên và các ứng dụng có nhu cầu |
| `order-reader` | Client `orders-api` | Nhóm nghiệp vụ đơn hàng | API đơn hàng |
| `invoice-approver` | Client `billing-api` | Nhóm nghiệp vụ hóa đơn | API hóa đơn |

Tài liệu cần mô tả hành động được phép và phạm vi dữ liệu, thay vì chỉ ghi tên role.

### Bước 2: tạo role đúng nơi

Trong realm mục tiêu, tạo `employee` dưới danh mục realm role. Trong client `orders-api`, tạo `order-reader` dưới danh mục role của client. Trong `billing-api`, tạo `invoice-approver` tương tự.

Nếu dùng Admin REST API, không nhầm client ID hiển thị với định danh nội bộ của client. Một số đường dẫn quản trị nhận UUID nội bộ của client; trong claim `resource_access`, khóa thường là client ID theo cấu hình mapper. Sử dụng đúng loại định danh ở từng nơi.

### Bước 3: gán quyền cho chủ thể thử nghiệm

Tạo người dùng thử nghiệm và gán:

```text
realm role: employee
client role của orders-api: order-reader
```

Không gán `invoice-approver` để có thể kiểm tra một trường hợp bị từ chối. Nếu dùng group, ghi rõ role đến từ group nào.

### Bước 4: cấu hình phạm vi token

Với client yêu cầu token:

- Chọn các client scope cần có.
- Cấu hình role scope mappings phù hợp.
- Cấu hình mapper đưa realm role và client role vào claim được thỏa thuận.
- Cấu hình audience cho API mục tiêu bằng cơ chế phù hợp.
- Kiểm tra cấu hình loại token mà API sẽ nhận.

Mục tiêu là token mang đúng dữ liệu cần thiết cho API nhận token. Không cần đưa mọi role của mọi ứng dụng vào token chỉ để thuận tiện kiểm tra.

### Bước 5: lấy token mới và đối chiếu

Dùng luồng xác thực phù hợp cho client rồi kiểm tra payload của access token mới trong môi trường thử nghiệm. Không chia sẻ token thật qua công cụ giải mã công khai.

Đối chiếu ít nhất:

```text
issuer đúng realm?
audience có API mục tiêu?
realm_access chứa role chung được phép đưa vào?
resource_access chứa role của đúng client?
role không được cấp có vắng mặt?
token được phát hành sau khi cấu hình thay đổi?
```

Giải mã payload chỉ giúp quan sát nội dung. Ứng dụng vẫn phải xác minh token bằng cơ chế tin cậy trước khi dùng claim để ra quyết định.

### Bước 6: kiểm tra API thực tế

Cho người dùng gọi:

- Một endpoint đọc đơn hàng: được phép khi đủ điều kiện dữ liệu.
- Một endpoint sửa đơn hàng: bị từ chối nếu chỉ có `order-reader`.
- Một endpoint phê duyệt hóa đơn: bị từ chối khi không có role và audience phù hợp.

Phản hồi cụ thể theo hợp đồng API; trường hợp chưa xác thực và trường hợp đã xác thực nhưng thiếu quyền cần được phân biệt rõ trong thiết kế.

## 12. Ví dụ chính sách kiểm tra ở API

Đoạn giả mã dưới đây diễn tả yêu cầu, không gắn với thư viện hay ngôn ngữ lập trình:

```text
function mayReadOrder(request, order):
    token = verifyAccessToken(
        request.bearerToken,
        trustedIssuer = COMPANY_ISSUER,
        expectedAudience = "orders-api"
    )

    if token is invalid:
        return DENY

    roles = token.resource_access["orders-api"].roles or emptySet

    if "order-reader" not in roles:
        return DENY

    if not membershipService.isMember(token.subject, order.tenantId):
        return DENY

    return ALLOW
```

Hàm `verifyAccessToken` ở đây đại diện cho toàn bộ kiểm tra cần thiết theo cấu hình và giao thức của hệ thống, không phải chỉ thao tác giải mã JSON.

Không thay phép kiểm tra `orders-api` bằng cách quét toàn bộ `resource_access` để tìm `order-reader`. Một client không được quyền xác định chính sách cho API khác chỉ bằng cách có role trùng tên.

Nếu một endpoint chấp nhận cả realm role và client role theo những đường quyền khác nhau, hãy biểu diễn điều kiện rõ ràng và có chủ ý. Không sử dụng quy tắc mơ hồ như “có bất kỳ role nào thì được truy cập”.

## 13. Realm role và client role trong hệ thống đa tenant

Giả sử một realm phục vụ tenant A và tenant B. Người dùng có client role `invoice-approver` của `billing-api` và chỉ là người phê duyệt của tenant A.

Role đó cho biết loại hành động được phép, nhưng tự nó chưa cho biết tenant nào. Nếu API chỉ kiểm tra role rồi cho phê duyệt mọi hóa đơn, người dùng có thể truy cập chéo tenant.

Một quyết định đầy đủ cần ít nhất:

```text
có quyền thực hiện hành động
AND có quan hệ được phê duyệt với tenant của tài nguyên
AND thỏa điều kiện nghiệp vụ của tài nguyên
```

Bạn có thể thiết kế tenant bằng realm riêng, mô hình tổ chức được hỗ trợ, group, claim hoặc dịch vụ membership, tùy kiến trúc. Trong mọi trường hợp, cần xác định nguồn có thẩm quyền và quyền ghi đối với membership.

Không cho người dùng tự sửa thuộc tính `tenantId` rồi dùng trực tiếp nó để xác nhận quyền truy cập. Việc chuyển loại role từ realm sang client không tự sửa lỗ hổng phạm vi dữ liệu này.

## 14. Thu hồi, đổi tên và chuyển đổi loại role

### Thu hồi role có độ trễ tại token đã phát hành

Khi bỏ role khỏi người dùng, token mới có thể phản ánh tập quyền mới theo cấu hình. Access token cũ vẫn mang các claim đã được phát hành và có thể tiếp tục được API chấp nhận cho đến khi hết hiệu lực hoặc cơ chế thu hồi có tác dụng.

Vì vậy, thay đổi role nhạy cảm cần xem xét thời hạn token, phiên, cách API kiểm tra token và yêu cầu kết thúc hoặc làm mới phiên. Không đánh giá việc thu hồi chỉ bằng cách xem danh sách role hiện tại trong Admin Console.

### Đổi tên role là thay đổi hợp đồng

Nếu API đang kiểm tra `order-reader`, đổi tên thành `orders.read` mà không phối hợp có thể khiến người dùng hợp lệ bị từ chối. Ngược lại, cho phép đồng thời quá nhiều tên tương đương trong thời gian dài làm chính sách khó quản lý.

Một thay đổi tên hoặc chuyển từ realm role sang client role cần kế hoạch:

1. Xác định ứng dụng, group, composite, mapper và quy trình provisioning đang tham chiếu role.
2. Tạo role đích và cấu hình token cần thiết.
3. Triển khai chính sách chuyển tiếp có thời hạn nếu cần.
4. Chuyển các phép gán role và kiểm tra trường hợp cho phép, từ chối.
5. Chờ xử lý token cũ theo kế hoạch.
6. Gỡ đường chuyển tiếp và role cũ sau khi xác nhận không còn phụ thuộc.

Không coi hai role cùng tên nhưng ở hai phạm vi khác nhau là một phép chuyển đổi tự động. Ứng dụng và công cụ cấp quyền cần được cập nhật để hiểu đúng danh tính role mới.

## 15. Những nhầm lẫn cần tránh

| Nhầm lẫn | Thực tế |
|---|---|
| Realm role luôn mạnh hơn client role | Mức quyền phụ thuộc chính sách ứng dụng và ý nghĩa của role |
| Client role chỉ dùng cho client credentials | Người dùng đăng nhập tương tác cũng có thể được gán client role |
| Role tên `admin` tự cho phép quản trị Keycloak | Chỉ những quyền quản trị và cơ chế được Keycloak áp dụng mới có tác dụng quản trị tương ứng |
| Có role của API thì token chắc chắn có audience API đó | Audience phụ thuộc cấu hình; cần kiểm tra riêng |
| Role scope mapping cấp role cho người dùng | Nó giới hạn khả năng thể hiện role trong token; việc cấp role là bước khác |
| `scope` trong OAuth luôn chứa mọi role | Scope và role là khái niệm khác nhau, liên hệ theo cấu hình |
| Tạo role xong là endpoint đã được bảo vệ | API hoặc lớp thực thi chính sách vẫn phải kiểm tra quyền |
| Bỏ role trực tiếp là chắc chắn mất quyền | Role có thể còn được kế thừa qua group hoặc composite |
| Token được ký hợp lệ thì API nào cũng dùng được | Phải xác minh cả issuer, audience và điều kiện sử dụng tương ứng |
| Role đủ để phân tách tenant | Còn phải kiểm tra phạm vi tenant và tài nguyên |

## 16. Bài tập tự kiểm tra

### Bài tập 1: chọn nơi định nghĩa

Hệ thống có ba yêu cầu:

1. Mọi nhân viên được xem trang thông báo chung.
2. Chỉ nhân viên kho được thay đổi trạng thái đóng gói đơn hàng.
3. Một số kế toán được phê duyệt hóa đơn, nhưng chỉ trong tenant của họ.

Hãy đề xuất realm role, client role, group và điều kiện dữ liệu cần thiết. Giải thích bên nào được phép gán từng quyền.

Một hướng tiếp cận là dùng realm role chung cho quan hệ nhân viên, client role của API đơn hàng cho hành động đóng gói, client role của API hóa đơn cho hành động phê duyệt, rồi dùng group hoặc quy trình membership để quản lý người nhận. Phạm vi tenant phải được kiểm tra riêng tại API.

### Bài tập 2: hai role trùng tên

Token có:

```json
{
  "resource_access": {
    "orders-api": { "roles": ["reader"] },
    "billing-api": { "roles": ["admin"] }
  }
}
```

`orders-api` có được coi người dùng là quản trị viên không?

Không chỉ từ các role này. Role `admin` thuộc namespace `billing-api`; nó không tự là quyền quản trị đơn hàng. API đơn hàng cần dùng đúng hợp đồng role của mình và xác minh các điều kiện token còn lại.

### Bài tập 3: role không xuất hiện

Admin Console cho thấy người dùng có `orders-api:order-reader`, nhưng access token mới không có role đó. Hãy lập thứ tự kiểm tra.

Một trình tự hợp lý là xác nhận đúng người dùng và realm, kiểm tra token mới của đúng client và đúng luồng, kiểm tra role có hiệu lực, role scope mappings và Full Scope Allowed, client scopes, mapper và loại token đang được quan sát.

### Bài tập 4: role đã bị thu hồi nhưng API vẫn cho phép

Hãy phân biệt ba khả năng: token cũ còn hiệu lực, người dùng vẫn nhận role qua một nguồn kế thừa khác, hoặc API đang kiểm tra sai claim. Mỗi khả năng cần bằng chứng khác nhau; không nên sửa bằng cách tùy tiện thêm một role mới.

## 17. Các nguyên tắc cần ghi nhớ

Realm role đặt khái niệm ở cấp realm; client role đặt khái niệm trong phạm vi một client. Cả hai đều cần được cấp cho đúng chủ thể, được phát vào token theo cấu hình và được ứng dụng diễn giải một cách rõ ràng.

Dùng realm role khi ý nghĩa được sở hữu chung; dùng client role khi quyền thuộc một ứng dụng hoặc API. Sau đó kiểm tra riêng audience, phạm vi tenant, tài nguyên và hiệu lực thu hồi. Sự rõ ràng về chủ sở hữu và nơi thực thi quyền quan trọng hơn việc cố sử dụng một loại role cho mọi nhu cầu.