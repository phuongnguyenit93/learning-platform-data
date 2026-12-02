# Import user cùng ánh xạ định danh và thuộc tính

Trong user federation, Keycloak có thể sử dụng người dùng nằm trong LDAP hoặc Active Directory mà không biến Keycloak thành nơi quản lý gốc của mọi dữ liệu. Tùy cấu hình, Keycloak tạo một bản ghi người dùng cục bộ được liên kết với nguồn thư mục, hoặc truy cập người dùng thông qua provider mà không nhập thành bản ghi người dùng cục bộ theo cách đó.

Quyết định bật import chỉ là bước đầu. Thiết kế đúng còn phải giữ được mối liên hệ ổn định với tài khoản thư mục, xác định thuộc tính nào do hệ thống nào quản lý và ngăn việc ánh xạ nhầm dẫn đến nhận sai danh tính hoặc cấp sai quyền. Bài học trình bày các nguyên tắc đó trong Keycloak, độc lập với ngôn ngữ và framework của ứng dụng sử dụng đăng nhập tập trung.

## 1. Import user thực sự có nghĩa là gì?

Với LDAP federation, khi bật khả năng nhập người dùng, Keycloak có thể tạo bản ghi cục bộ khi truy cập người dùng hoặc khi chạy đồng bộ theo cấu hình. Bản ghi này vẫn liên kết với LDAP provider và định danh của đối tượng ở nguồn.

```mermaid
flowchart LR
    L[Đối tượng người dùng trong LDAP] -->|Định danh nguồn và thuộc tính| P[LDAP federation provider]
    P -->|Import và ánh xạ| K[Bản ghi người dùng trong Keycloak]
    K -->|Thông tin xác thực và claim theo cấu hình| A[Ứng dụng]
    K -.->|Liên kết về đối tượng nguồn| L
```

Không hiểu import là xuất toàn bộ tài khoản khỏi LDAP rồi chuyển quyền sở hữu sang Keycloak. Cũng không hiểu import là sao chép mật khẩu từ thư mục vào cơ sở dữ liệu Keycloak. Trong cấu hình federation thông thường, việc kiểm tra mật khẩu vẫn có thể được ủy quyền cho LDAP; nơi lưu và kiểm tra từng loại credential phụ thuộc provider, chế độ chỉnh sửa cùng luồng xác thực được cấu hình.

Ví dụ, Keycloak có thể giữ hồ sơ được nhập từ LDAP và đồng thời quản lý một yếu tố MFA cục bộ được bổ sung cho người dùng. Mật khẩu thư mục và credential MFA là hai loại dữ liệu với vòng đời khác nhau.

### 1.1. Có import và không import

| Khía cạnh | Bật import | Không import |
|---|---|---|
| Biểu diễn người dùng | Có bản ghi cục bộ liên kết với nguồn theo cơ chế federation | Provider cung cấp biểu diễn người dùng mà không nhập thành bản ghi cục bộ theo cùng cơ chế |
| Dữ liệu hồ sơ | Có thể được lưu cục bộ và cập nhật theo mapper, truy cập hoặc đồng bộ | Phụ thuộc khả năng truy cập và cung cấp dữ liệu của provider |
| Khả năng quản lý cục bộ | Có thể thuận lợi hơn cho dữ liệu bổ sung và một số thao tác quản trị | Phải kiểm tra các khả năng và hạn chế cụ thể của provider |
| Phụ thuộc LDAP | Vẫn có thể cần LDAP cho tìm kiếm, kiểm tra mật khẩu hoặc đọc thuộc tính | Vẫn phụ thuộc provider và chính sách cache; thường phải đánh giá kỹ tải truy vấn |
| Rủi ro cần quản lý | Hồ sơ cũ, liên kết sai, dữ liệu cục bộ khác nguồn | Hiệu năng, tính sẵn sàng và khả năng tương thích chức năng |

Không dùng bảng này như cam kết rằng mọi tính năng của Keycloak đều hoạt động giống nhau ở hai chế độ. Những chức năng như tìm kiếm, đếm người dùng, chỉnh sửa hồ sơ, lưu thuộc tính bổ sung hoặc các credential cần được kiểm tra trên phiên bản và provider thực tế.

## 2. Có nhiều lớp định danh khác nhau

Một người có thể xuất hiện dưới nhiều giá trị định danh:

| Lớp | Ví dụ minh họa | Vai trò |
|---|---|---|
| Định danh đối tượng thư mục | `entryUUID` trong một số LDAP hoặc `objectGUID` trong Active Directory | Nhận diện ổn định một đối tượng ở nguồn |
| Distinguished Name, viết tắt DN | `uid=linh,ou=employees,dc=corp,dc=example` | Vị trí hiện tại của đối tượng trong cây thư mục |
| Tên đăng nhập | `linh.nguyen` | Giá trị con người dùng để tìm hoặc đăng nhập tài khoản |
| Email | `linh.nguyen@corp.example` | Địa chỉ liên lạc và có thể là giá trị đăng nhập tùy chính sách |
| Định danh người dùng trong Keycloak | Một ID do Keycloak quản lý | Nhận diện người dùng trong realm và liên kết dữ liệu cục bộ |
| Subject trong token | Claim `sub` của token OIDC | Định danh mà ứng dụng nhận theo cấu hình phát hành token |

Các giá trị này không có cùng tính ổn định và không nên bị thay thế cho nhau một cách ngầm định.

### 2.1. Tên đăng nhập và email có thể thay đổi

Một nhân viên đổi họ, chuyển đơn vị hoặc được đổi tên đăng nhập. Nếu liên kết chỉ dựa vào username hoặc email, hệ thống có thể tạo tài khoản mới, gắn nhầm vào tài khoản cũ hoặc mất quyền liên quan đến bản ghi hiện tại.

Email còn có thể được tái sử dụng cho người khác sau khi nhân viên nghỉ việc. Vì vậy, trùng email không đủ để kết luận hai bản ghi là cùng một người.

### 2.2. DN là địa chỉ trong cây, không nhất thiết là định danh bất biến

Một đối tượng LDAP có thể được chuyển từ OU này sang OU khác hoặc đổi RDN. Khi đó DN thay đổi, dù đối tượng vẫn là tài khoản cũ.

Ví dụ:

```text
Trước: uid=linh,ou=engineering,dc=corp,dc=example
Sau:   uid=linh,ou=platform,dc=corp,dc=example
```

Nếu directory giữ nguyên UUID của đối tượng, đây có thể vẫn là cùng một danh tính. Thiết kế chỉ lấy toàn bộ DN làm khóa liên kết sẽ khó xử lý việc di chuyển này.

### 2.3. Định danh nguồn cần được hiểu trong phạm vi provider

Một khóa liên kết hợp lý về mặt thiết kế thường có cấu trúc:

```text
(nguồn thư mục / federation provider, định danh bất biến ở nguồn)
```

Không chỉ dùng một chuỗi UUID rời rạc mà bỏ qua nguồn cấp nó. Hai thư mục độc lập hoặc hai vùng dữ liệu có thể có quy tắc định danh và quy trình tái sử dụng khác nhau.

Keycloak quản lý liên kết của người dùng được nhập với federation provider cùng thông tin nhận diện đối tượng nguồn. Những trường nội bộ biểu diễn liên kết không nên bị sửa trực tiếp trong cơ sở dữ liệu hoặc bị coi là API ổn định cho ứng dụng.

### 2.4. `sub` không phải username LDAP

Ứng dụng không nên suy diễn rằng `sub` luôn bằng UUID thư mục, username hay email. Giá trị subject do Keycloak phát hành phụ thuộc danh tính người dùng và cấu hình liên quan; cần có hợp đồng rõ ràng cho client.

Trong ứng dụng OIDC, khóa nhận diện tài khoản thường dựa vào cặp issuer và subject, tức `(iss, sub)`, đã được xác thực đúng. Nếu muốn cấp thêm mã nhân sự hoặc định danh nghiệp vụ, ánh xạ thành claim riêng với chính sách truy cập phù hợp. Không thay subject bằng email chỉ để dễ đọc.

## 3. Chọn thuộc tính nhận diện người dùng trong LDAP

LDAP provider cần biết thuộc tính nào dùng làm username và thuộc tính nào dùng làm định danh đối tượng nguồn. Hai lựa chọn này giải quyết hai bài toán khác nhau.

Ví dụ minh họa:

| Loại nguồn | Thuộc tính đăng nhập có thể dùng | Thuộc tính định danh đối tượng có thể dùng |
|---|---|---|
| Một LDAP sử dụng schema phổ biến | `uid` | `entryUUID` nếu nguồn cung cấp và duy trì ổn định |
| Active Directory | `sAMAccountName` hoặc `userPrincipalName` theo thiết kế | `objectGUID` |

Không sao chép các giá trị trên mà bỏ qua schema thực tế. Cần kiểm chứng thuộc tính tồn tại, có quyền đọc, có định dạng provider hỗ trợ và giữ được tính ổn định mong muốn.

Đặc biệt, `objectGUID` có biểu diễn nhị phân và cách hiển thị riêng. Dùng khả năng hỗ trợ phù hợp của provider cho Active Directory thay vì tự lấy chuỗi hiển thị ở một công cụ rồi biến đổi tùy ý thành khóa. Các biểu diễn khác nhau của cùng dữ liệu có thể gây sai liên kết nếu được xử lý không nhất quán.

### 3.1. Bốn câu hỏi trước khi chọn khóa

1. Giá trị có duy nhất trong phạm vi tìm kiếm của provider không?
2. Giá trị có giữ nguyên khi đổi username, email hoặc chuyển OU không?
3. Khi xóa rồi tạo lại tài khoản, giá trị có phản ánh đó là một đối tượng mới không?
4. Các cơ chế sao lưu, khôi phục và di chuyển thư mục ảnh hưởng thế nào đến giá trị đó?

Một thuộc tính tên là `employeeId` không tự động đáp ứng các điều kiện trên. Mã nhân sự có thể do hệ thống khác quản lý, thiếu ở một số tài khoản hoặc được tái sử dụng theo quy trình tổ chức.

## 4. Thiết kế bảng ánh xạ thuộc tính

Trước khi tạo mapper, lập bảng xác định dữ liệu đến từ đâu, dùng để làm gì và ai được sửa.

| Dữ liệu đích | Nguồn minh họa | Nơi quản lý gốc | Quy tắc cần quyết định |
|---|---|---|---|
| Username | `uid` hoặc thuộc tính AD đã chọn | Thư mục | Có cho đổi tên không; xử lý trùng như thế nào |
| Email | `mail` | Thư mục hoặc hệ thống hồ sơ đã phê duyệt | Thiếu, nhiều giá trị và trạng thái xác minh |
| First name | `givenName` | Thư mục | Chuẩn hóa khoảng trắng và Unicode |
| Last name | `sn` | Thư mục | Có thể thiếu theo chính sách tên người dùng |
| Mã nhân sự | Thuộc tính nội bộ đã thống nhất | Hệ thống nhân sự thông qua thư mục | Độ nhạy cảm, tính duy nhất và nhu cầu đưa vào token |
| Phòng ban | `department` hoặc thuộc tính tương đương | Thư mục | Một hay nhiều giá trị; có được dùng cho phân quyền không |
| Tùy chọn giao diện | Thuộc tính cục bộ | Keycloak hoặc ứng dụng | Không bị đồng bộ nguồn ghi đè |

Tên thuộc tính LDAP phải dựa trên schema thực tế. `department` trong một thư mục không có nghĩa mọi LDAP đều sử dụng hoặc hiểu nó giống nhau.

### 4.1. Mapper cần có trách nhiệm rõ ràng

Một mapper không chỉ là phép đổi tên cột. Cần xác định:

- Thuộc tính nào được đọc từ LDAP.
- Dữ liệu được đọc ở thời điểm import, đồng bộ hay khi truy cập người dùng.
- Giá trị có được lưu ở Keycloak không.
- Có luôn ưu tiên đọc lại từ LDAP hay dùng giá trị cục bộ trong một số tình huống.
- Thay đổi ở Keycloak có được phép ghi ngược về LDAP không.
- Nếu nguồn thiếu hoặc không đọc được thuộc tính, có xóa giá trị cũ hay giữ lại.

Keycloak cung cấp các loại mapper và tùy chọn liên quan đến thuộc tính LDAP, chế độ đọc hoặc ghi. Tên tùy chọn và sự kết hợp hợp lệ phải được đối chiếu với phiên bản đang dùng. Không giả định rằng mọi mapper đều có cùng hành vi đồng bộ hoặc cùng hỗ trợ ghi ngược.

### 4.2. Tránh nhiều mapper cùng sở hữu một giá trị

Nếu hai mapper cùng ghi `email`, kết quả có thể phụ thuộc cấu hình hoặc thứ tự xử lý mà quản trị viên không dự định sử dụng làm chính sách.

Ví dụ không rõ ràng:

```text
Mapper A: LDAP mail          → Keycloak email
Mapper B: LDAP alternateMail → Keycloak email
```

Thiết kế tốt hơn là chọn một nguồn chuẩn, quy tắc ưu tiên tường minh hoặc lưu các địa chỉ thay thế vào thuộc tính riêng khi có nhu cầu. Đừng dùng xung đột mapper để thực hiện quy tắc nghiệp vụ.

## 5. Xử lý giá trị thiếu, nhiều giá trị và chuẩn hóa

### 5.1. Thiếu khác với rỗng và khác với không đọc được

Có ít nhất ba tình huống:

```text
Nguồn không có thuộc tính
Nguồn có thuộc tính nhưng giá trị không phù hợp
Client không có quyền đọc thuộc tính
```

Nếu cùng xử lý cả ba thành chuỗi rỗng, hệ thống có thể xóa email của người dùng chỉ vì tài khoản bind vừa bị thay ACL.

Chính sách cần phân biệt lỗi vận hành với dữ liệu thực sự thiếu. Tại bước triển khai, dùng tài khoản bind thực tế để xác nhận quyền đọc thuộc tính và quan sát hành vi mapper khi dữ liệu vắng mặt.

### 5.2. Thuộc tính đa trị cần một quy tắc chọn

LDAP có thể cung cấp nhiều giá trị cho một thuộc tính. Đích đến trong Keycloak hoặc claim của ứng dụng có thể chỉ nhận một giá trị.

Không coi “phần tử đầu tiên nhận được” là địa chỉ chính nếu schema không đảm bảo điều đó. Cần một quy tắc nguồn rõ ràng hoặc một thuộc tính chuyên dụng cho giá trị chính. Với claim mảng, xác định cách chuẩn hóa, loại trùng, độ dài tối đa và độ nhạy cảm trước khi phát hành.

### 5.3. Chuẩn hóa không được làm gộp hai người

Các thao tác như chuyển chữ thường, bỏ dấu, cắt phần miền hoặc bỏ ký tự đặc biệt có thể làm hai giá trị khác nhau trở thành một.

Ví dụ:

```text
an@tenant-a.example
an@tenant-b.example
```

Nếu mapper bỏ phần sau `@`, cả hai thành `an`. Trong hệ thống dùng một realm cho nhiều nguồn, điều này có thể gây xung đột hoặc nhập nhầm người dùng.

Xác định chính sách username phù hợp trước khi import hàng loạt. Kiểm tra tính duy nhất của giá trị sau chuẩn hóa, không chỉ tính duy nhất của dữ liệu gốc.

## 6. Chế độ chỉnh sửa và quyền sở hữu dữ liệu

Chế độ chỉnh sửa của LDAP provider ảnh hưởng đến nơi thay đổi dữ liệu được xử lý. Những chế độ thường gặp trong Keycloak là `READ_ONLY`, `WRITABLE` và `UNSYNCED`, nhưng tác động cụ thể còn phụ thuộc mapper, credential và khả năng của nguồn.

| Chế độ | Ý nghĩa định hướng | Điểm cần kiểm chứng |
|---|---|---|
| `READ_ONLY` | Dữ liệu thuộc nguồn được đối xử theo hướng chỉ đọc | Thuộc tính nào bị khóa, dữ liệu cục bộ nào vẫn quản lý được |
| `WRITABLE` | Một số thay đổi có thể được ghi về LDAP | ACL thực tế, schema, mapper và hỗ trợ thao tác ghi |
| `UNSYNCED` | Cho phép giữ một số thay đổi cục bộ mà không đồng bộ ngược về LDAP | Dữ liệu nào trở thành khác nguồn và việc đồng bộ sau đó ảnh hưởng thế nào |

Không diễn giải `READ_ONLY` là toàn bộ tài khoản không thể có bất kỳ dữ liệu cục bộ nào. Cũng không diễn giải `WRITABLE` là Keycloak mặc nhiên có quyền ghi mọi thuộc tính: phía LDAP vẫn phải cấp quyền và hỗ trợ thao tác đó.

Cần đặc biệt thận trọng với mật khẩu. Không suy ra nơi kiểm tra hoặc lưu mật khẩu chỉ từ hành vi của một mapper hồ sơ. Khi thay đổi chế độ provider, phải kiểm thử riêng các luồng đăng nhập, đổi mật khẩu, đặt lại mật khẩu và credential cục bộ đang dùng.

### 6.1. Ví dụ phân công quyền sở hữu

Một tổ chức có thể chọn:

```text
LDAP quản lý:
  - username
  - họ tên
  - email công việc
  - mã nhân sự

Keycloak quản lý:
  - credential MFA được đăng ký tại Keycloak
  - một số thiết lập tài khoản cục bộ đã phê duyệt

Ứng dụng quản lý:
  - tùy chọn giao diện của ứng dụng
  - dữ liệu nghiệp vụ riêng
```

Với cách phân công này, người dùng không được tự sửa mã nhân sự qua hồ sơ rồi dùng mã đó để nhận quyền ứng dụng. Cấu hình User Profile, quyền quản trị và mapper cần cùng bảo vệ quy tắc sở hữu dữ liệu.

## 7. Import và đồng bộ diễn ra theo những đường nào?

### 7.1. Import khi truy cập người dùng

Tùy luồng và cấu hình, Keycloak có thể tìm người dùng qua provider khi đăng nhập hoặc khi thực hiện thao tác truy cập người dùng, rồi tạo bản ghi cục bộ nếu import được bật.

Cần thử bằng tài khoản chưa từng xuất hiện trong Keycloak để quan sát đúng hành vi. Một tài khoản đã được import trước đó có thể che đi lỗi quyền đọc, mapper hoặc bước tạo người dùng mới.

### 7.2. Đồng bộ toàn bộ

Đồng bộ toàn bộ có thể được dùng để đưa tập người dùng trong phạm vi provider vào Keycloak và cập nhật dữ liệu theo cấu hình.

Trước khi chạy trên dữ liệu lớn:

- Kiểm tra Users DN, bộ lọc và search scope.
- Ước lượng số lượng người dùng và khả năng phân trang của thư mục.
- Kiểm tra giá trị trùng hoặc thiếu thuộc tính bắt buộc.
- Chọn thời điểm phù hợp và giám sát tải LDAP cùng cơ sở dữ liệu Keycloak.
- Xác định cách ghi nhận kết quả tạo mới, cập nhật và lỗi.

Không mở rộng base DN từ một OU thử nghiệm sang gốc miền chỉ để import đủ một vài người còn thiếu. Điều đó có thể kéo vào tài khoản dịch vụ, tài khoản hệ thống và người dùng ngoài phạm vi realm.

### 7.3. Đồng bộ người dùng thay đổi

Đồng bộ thay đổi thường dựa trên thông tin thời điểm cập nhật hoặc cơ chế mà provider hỗ trợ. Cần kiểm tra thuộc tính theo dõi thay đổi, quyền đọc và cách xác định mốc đồng bộ.

Không coi đồng bộ thay đổi là nhật ký đầy đủ của mọi sự kiện vòng đời. Việc xóa đối tượng, chuyển ra ngoài phạm vi tìm kiếm hoặc thay ACL có thể không được phản ánh giống một bản ghi được chỉnh sửa trong phạm vi. Cần kiểm thử riêng và có cơ chế đối soát.

### 7.4. Đọc lại thuộc tính và cache

Ngay cả khi dữ liệu đã được cập nhật ở LDAP, người dùng, phiên hoặc token đang tồn tại có thể vẫn phản ánh dữ liệu cũ theo vòng đời riêng.

```text
Thay đổi ở LDAP
  → Provider hoặc đồng bộ nhìn thấy thay đổi
  → Hồ sơ Keycloak và cache phản ánh thay đổi
  → Token mới được phát hành theo cấu hình
  → Ứng dụng nhận và sử dụng dữ liệu mới
```

Một access token đã phát hành không tự sửa nội dung khi LDAP thay đổi. Với thuộc tính có tác động phân quyền, phải thiết kế thời gian chấp nhận dữ liệu cũ và cơ chế thu hồi hoặc đánh giá quyền bổ sung khi cần.

## 8. Xử lý trùng lặp và nhiều nguồn người dùng

Một realm có thể có người dùng cục bộ và nhiều federation provider. Điều này làm tăng khả năng trùng username hoặc email.

Giả sử:

```text
Nguồn nhân viên:   username = minh
Nguồn đối tác:     username = minh
Tài khoản cục bộ:  username = minh
```

Thứ tự ưu tiên tìm kiếm của provider có thể ảnh hưởng đến cách Keycloak tìm thấy người dùng, nhưng không phải quy tắc chứng minh ba tài khoản này là cùng một người. Không dùng thay đổi thứ tự provider như phương án gộp tài khoản.

Có thể chọn một trong các chiến lược theo nhu cầu:

- Dùng namespace username có phân biệt nguồn một cách ổn định.
- Dùng realm riêng khi cần ranh giới quản trị và danh tính tách biệt.
- Giữ một nguồn danh tính chuẩn và loại bỏ sự chồng lấn bằng quy trình dữ liệu nguồn.

Mỗi cách có ảnh hưởng đến trải nghiệm đăng nhập, URL issuer, client và mô hình vận hành. Cần quyết định trước khi phát hành nhiều tài khoản cho ứng dụng.

### 8.1. Không tự nối tài khoản bằng email

Một người quản trị thấy email LDAP trùng với email của tài khoản Keycloak cục bộ không có nghĩa họ được phép sửa liên kết nguồn trực tiếp để hợp nhất.

Việc nối hoặc di chuyển tài khoản cần quy trình xác minh người sở hữu, tác động đến credential, phiên, group, role và dữ liệu ứng dụng. Với tài khoản nhạy cảm, mức chứng minh danh tính phải tương xứng với quyền mà tài khoản đã có.

### 8.2. Người dùng bị xóa rồi tạo lại

Giả sử tài khoản cũ có username `linh.nguyen` và UUID nguồn `U1`. Sau khi bị xóa, một đối tượng mới được tạo với cùng username nhưng UUID `U2`.

```text
Cũ: (provider-A, U1) → bản ghi Keycloak K1
Mới: (provider-A, U2) → đối tượng nguồn khác
```

Đây phải được xem là một thay đổi danh tính cần xử lý có chủ đích, không phải tiếp tục tài khoản cũ chỉ vì username giống nhau. Nếu gắn tự động vào `K1`, tài khoản mới có thể nhận lại role, credential cục bộ hoặc quyền nghiệp vụ của chủ cũ.

Hành vi thực tế khi gặp xung đột cần được kiểm thử. Không giả định Keycloak sẽ tự giải quyết theo quy tắc nhân sự của tổ chức.

## 9. Ánh xạ thuộc tính không đồng nghĩa đưa thuộc tính vào token

Có hai tầng cấu hình khác nhau:

```text
LDAP attribute
    ↓ LDAP federation mapper
Thuộc tính người dùng trong Keycloak
    ↓ Protocol mapper và client scope
Claim gửi đến ứng dụng
```

Một thuộc tính được import không có nghĩa mọi client tự nhận nó trong token. Ngược lại, mapper token có thể đọc dữ liệu theo cấu hình mà người thiết kế cần hiểu rõ.

Ví dụ, `employeeNumber` có thể cần cho một ứng dụng nội bộ nhưng không cần cho cổng đối tác. Chỉ cấp claim cho client và scope có nhu cầu; không đưa mọi thuộc tính LDAP vào token để thuận tiện cho việc phát triển.

### 9.1. Dữ liệu định danh và dữ liệu cấp quyền cần tiêu chuẩn khác nhau

Tên hiển thị dùng cho giao diện có thể chấp nhận cập nhật chậm trong một khoảng ngắn. Một thuộc tính cho biết quyền phê duyệt thanh toán cần chính sách chặt hơn về nguồn quản lý, quyền sửa, độ mới và kiểm toán.

Không ánh xạ một thuộc tính người dùng tự sửa thành role hoặc claim đặc quyền. Khi dùng thuộc tính cho quyết định truy cập, cần xác định ai có thể sửa nó ở LDAP, tại Keycloak và qua mọi giao diện hồ sơ liên quan.

### 9.2. Email hợp lệ về định dạng không có nghĩa đã được xác minh

Việc nhập một địa chỉ từ thuộc tính `mail` không tự chứng minh người dùng kiểm soát hộp thư đó. Nếu tổ chức coi email trong LDAP là đã được xác minh, cần chính sách và quy trình nguồn đảm bảo điều này trước khi phát hành trạng thái xác minh tương ứng.

Không tự đặt `email_verified` thành đúng chỉ vì địa chỉ có hậu tố công ty. Một hậu tố đúng không thay thế kiểm soát việc tạo hoặc thay đổi thuộc tính ở thư mục.

## 10. Quy trình triển khai thử trước khi mở rộng

### Bước 1: Chọn tập người dùng thử nghiệm

Dùng một OU hoặc bộ lọc giới hạn có đủ các tình huống:

- Người dùng có hồ sơ đầy đủ.
- Người dùng thiếu một thuộc tính tùy chọn.
- Người dùng có ký tự Unicode trong họ tên.
- Người dùng có nhiều giá trị ở thuộc tính cần ánh xạ.
- Người dùng có username gần giống hoặc trùng với nguồn khác.
- Người dùng sẽ được đổi tên hoặc chuyển OU trong kiểm thử.

### Bước 2: Chốt hợp đồng định danh và quyền sở hữu

Ghi nhận provider, thuộc tính UUID, username, chính sách chuẩn hóa và bảng ánh xạ. Xác định trường nào chỉ nguồn LDAP được sửa và trường nào được bổ sung cục bộ.

Không nhập hàng loạt trước rồi mới chọn khóa liên kết lâu dài. Sửa quyết định này khi tài khoản đã có credential, phiên và dữ liệu ứng dụng sẽ khó hơn nhiều.

### Bước 3: Kiểm tra import lần đầu

Với một người dùng chưa có bản ghi cục bộ, xác nhận:

1. Chỉ đúng đối tượng nguồn được tìm thấy.
2. Bản ghi Keycloak được tạo theo thiết kế.
3. Liên kết provider và đối tượng nguồn đúng.
4. Thuộc tính đích có giá trị và định dạng mong đợi.
5. Người dùng không nhận role hoặc group ngoài phạm vi.
6. Đăng nhập cùng các yếu tố xác thực cần thiết hoạt động đúng.

### Bước 4: Kiểm tra cập nhật và tình huống âm

| Tình huống | Điều cần quan sát |
|---|---|
| Đổi tên hiển thị ở LDAP | Khi nào Keycloak và token mới phản ánh thay đổi |
| Đổi username nhưng giữ UUID nguồn | Có giữ đúng liên kết hay xuất hiện xung đột, bản ghi mới |
| Chuyển OU nhưng giữ đối tượng | Provider còn tìm được không; phạm vi DN ảnh hưởng thế nào |
| Xóa thuộc tính email | Giá trị cũ được giữ hay xóa theo chính sách nào |
| Mất quyền đọc một thuộc tính | Có báo lỗi đủ rõ hay bị hiểu thành dữ liệu trống |
| Tạo mới tài khoản cùng username sau khi xóa tài khoản cũ | Không nhận nhầm liên kết và quyền của chủ cũ |
| Sửa thuộc tính nguồn từ giao diện Keycloak | Bị chặn, ghi cục bộ hay ghi LDAP đúng chế độ đã chọn |
| Chạy lại cùng một đợt đồng bộ | Không tạo thêm người dùng vì sai khóa hoặc chuẩn hóa |
| LDAP tạm thời không sẵn sàng | Hành vi đăng nhập và đọc hồ sơ phù hợp với cấu hình thực tế |

Đổi username hoặc chuyển OU là yêu cầu kiểm thử, không phải bảo đảm mọi cấu hình mapper đều tự xử lý đúng. Kết quả phải được quan sát trên cấu hình triển khai cụ thể.

### Bước 5: Mở rộng và đối soát

Sau khi thử nghiệm đạt yêu cầu, mở rộng phạm vi từng bước. So sánh số người dùng dự kiến với số tạo mới, cập nhật và lỗi; kiểm tra mẫu theo định danh nguồn, không chỉ dựa vào số lượng tổng.

Hai tập dữ liệu có cùng số bản ghi vẫn có thể chứa những người khác nhau. Đối soát cần có khóa ổn định, phạm vi tìm kiếm và những ngoại lệ đã biết.

## 11. Thay đổi cấu hình sau khi đã import

Các thay đổi sau có thể tác động lớn:

- Đổi thuộc tính UUID hoặc username của provider.
- Thay provider bằng một provider mới dù cùng trỏ tới một máy chủ.
- Di chuyển người dùng sang thư mục khác.
- Thay cách chuẩn hóa username.
- Chuyển chế độ import hoặc chế độ chỉnh sửa.
- Đổi mapper từ dùng dữ liệu cục bộ sang luôn đọc nguồn.

Không giả định bật hoặc tắt một tùy chọn sẽ chuyển đổi an toàn mọi người dùng đã tồn tại. Provider mới có thể là một nguồn khác về mặt liên kết dù URL giống cũ.

Một quy trình thay đổi cần có:

1. Danh sách đối tượng và liên kết hiện tại trong phạm vi cần di chuyển, được thu thập qua cơ chế quản trị hỗ trợ.
2. Bản sao lưu và kế hoạch khôi phục phù hợp với môi trường.
3. Kiểm thử với tập đại diện, bao gồm tài khoản có MFA, role, group và phiên đang tồn tại.
4. Quy tắc xử lý xung đột, tài khoản bị thiếu và tài khoản được tạo lại.
5. Bằng chứng rằng ứng dụng vẫn nhận đúng danh tính và không tạo hồ sơ nghiệp vụ ngoài ý muốn.

Tránh xóa toàn bộ người dùng đã import rồi đồng bộ lại như một cách sửa mapper. Xóa và tạo lại có thể làm thay đổi ID, mất dữ liệu cục bộ hoặc để lại liên kết hỏng ở ứng dụng. Dùng quy trình quản trị hoặc di chuyển được hỗ trợ và kiểm tra tác động trước.

## 12. Tình huống thực tế

Một tổ chức bật import cho 8.000 nhân viên. Username được lấy từ `sAMAccountName`, còn định danh nguồn dùng `objectGUID`. Họ tên và email do Active Directory quản lý; Keycloak quản lý thêm credential MFA.

Một nhân viên đổi họ nên username và email được đổi, nhưng đối tượng Active Directory vẫn giữ nguyên GUID. Yêu cầu nghiệp vụ là giữ nguyên tài khoản Keycloak và liên kết ứng dụng, đồng thời cập nhật hồ sơ theo chính sách đồng bộ. Nhóm triển khai kiểm thử luồng đổi tên để bảo đảm cấu hình thực tế đáp ứng yêu cầu này.

Sau đó, một tài khoản cũ bị xóa và một người mới được cấp cùng username. GUID mới khác GUID cũ. Nhóm vận hành xử lý như tài khoản nguồn mới, kiểm tra xung đột và vòng đời tài khoản cũ, không tự chuyển role hoặc credential MFA sang người mới.

Trong cùng đợt triển khai, ứng dụng kế toán cần mã nhân sự nhưng cổng hỗ trợ bên ngoài chỉ cần tên hiển thị. Thuộc tính mã nhân sự được import có kiểm soát vào Keycloak, rồi chỉ được phát hành cho client kế toán qua cấu hình claim phù hợp.

Tình huống này cho thấy ba quyết định phải đi cùng nhau: liên kết theo đối tượng nguồn ổn định, quản lý thuộc tính theo nơi chịu trách nhiệm và phát hành dữ liệu đúng phạm vi ứng dụng.

## 13. Tiêu chí hoàn thành

Một cấu hình import và ánh xạ đã sẵn sàng cần có các bằng chứng sau:

- Định danh nguồn được chọn có tính duy nhất và vòng đời được hiểu rõ.
- Username, email, DN và ID cục bộ không bị coi là cùng một loại khóa.
- Mỗi thuộc tính có nguồn chuẩn, quy tắc đọc hoặc ghi và cách xử lý giá trị thiếu.
- Các mapper không tranh nhau ghi cùng một trường mà thiếu chính sách rõ ràng.
- Tài khoản từ nhiều nguồn có chiến lược tránh trùng lặp.
- Đổi tên, chuyển OU và xóa rồi tạo lại đã được kiểm thử.
- Dữ liệu đưa vào token được giới hạn theo client và nhu cầu sử dụng.
- Có đối soát đồng bộ và quy trình thay đổi cấu hình cho người dùng đã import.

Import đúng giúp Keycloak làm cầu nối giữa nguồn danh tính tập trung và ứng dụng mà vẫn giữ được danh tính liên tục, quyền sở hữu dữ liệu rõ ràng và khả năng kiểm soát những thay đổi trong vòng đời tài khoản.