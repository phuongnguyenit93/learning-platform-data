# Quản trị toàn hệ thống khác với quản trị một realm

## 1. “Admin” phải luôn đi cùng một phạm vi

Trong Keycloak, một người có thể quản lý toàn bộ môi trường, quản lý một realm hoặc chỉ thực hiện một nghiệp vụ giới hạn. Nếu mọi danh tính đó đều được gọi chung là “admin”, nhóm vận hành dễ cấp quyền quá rộng hoặc hiểu sai tác động của một thao tác.

Cần phân biệt ít nhất bốn lớp:

| Lớp | Đối tượng được quản lý | Ví dụ |
| --- | --- | --- |
| Quản trị hạ tầng chạy Keycloak | Tiến trình, container, máy chủ, mạng, cơ sở dữ liệu, cấu hình triển khai | Nâng cấp, cấu hình TLS, sao lưu cơ sở dữ liệu |
| Quản trị Keycloak trên nhiều realm | Các realm và quyền quản trị tương ứng trong hệ thống | Tạo realm, cấp quyền quản trị realm đích |
| Quản trị một realm | Danh tính và cấu hình IAM trong realm được giao | Quản lý client, người dùng, role, IdP của realm |
| Quản trị nghiệp vụ ứng dụng | Dữ liệu và chức năng của ứng dụng | Quản trị kho hàng hoặc phê duyệt hóa đơn |

Các lớp này có thể liên quan nhưng không tự thay thế nhau. Một người có role quản trị ứng dụng chưa chắc được gọi Admin REST API. Một admin realm cũng không tự có quyền thay cổng lắng nghe, truy cập hệ điều hành hoặc sửa cấu hình cơ sở dữ liệu của máy chủ.

Ngược lại, người có quyền đọc cơ sở dữ liệu, secret hoặc tệp triển khai có thể gây ảnh hưởng rất lớn dù không có một role quản trị trong Keycloak. Phải quản lý cả quyền trong sản phẩm lẫn quyền hạ tầng.

## 2. Realm là ranh giới quản trị logic

Realm chứa các tài nguyên danh tính và cấu hình liên quan như:

- Người dùng và các thuộc tính được quản lý trong mô hình tương ứng.
- Client, client scope và protocol mapper.
- Role, group và role mapping.
- Identity provider, user federation và authentication flow.
- Chính sách token, phiên, sự kiện và các khả năng IAM của realm.

Ví dụ:

```text
Keycloak deployment
  master
  workforce
  customer-a
  customer-b
```

Quản trị `customer-a` không mặc định có quyền quản trị `customer-b`. Cùng một tên username hoặc role trong hai realm cũng không làm hai danh tính hay hai quyền trở thành một.

Mỗi realm OIDC có issuer riêng theo cấu hình URL, ví dụ:

```text
https://sso.example.com/realms/customer-a
https://sso.example.com/realms/customer-b
```

Tuy nhiên, nhiều realm có thể dùng chung tiến trình, cluster, cơ sở dữ liệu, mạng và tài nguyên vận hành. Realm không tự là cách ly vật lý hoặc một máy chủ độc lập.

Một cấu hình federation hoặc IdP có thể còn truy cập hệ thống bên ngoài dùng chung. Khi cấp quyền sửa cấu hình đó, cần xem cả quyền của thông tin xác thực bên ngoài mà cấu hình sử dụng.

## 3. Vai trò đặc biệt của master realm

`master` là realm có vai trò đặc biệt trong quản trị Keycloak. Các danh tính được cấp quyền thích hợp tại đây có thể quản trị nhiều realm hoặc thực hiện những năng lực quản trị hệ thống được hỗ trợ.

Hai role thường cần phân biệt trong master là:

| Role | Ý nghĩa khái quát |
| --- | --- |
| `admin` | Quyền quản trị Keycloak rất rộng trên các realm |
| `create-realm` | Cho phép tạo realm theo cơ chế được hỗ trợ |

Quyền tạo realm không phải một năng lực vô hại: nó liên quan vòng đời realm mới, quyền quản lý realm được tạo và tài nguyên dùng chung. Chỉ cấp khi thực sự có nhu cầu.

Không phải mọi tài khoản trong master đều tự có quyền toàn hệ thống. Quyền đến từ role và các cơ chế cấp quyền liên quan, không chỉ từ việc tài khoản tồn tại trong master.

Cũng không phải tài khoản có username `admin` ở một realm bất kỳ đều là admin toàn hệ thống. Tên người dùng không định nghĩa đặc quyền.

Master nên được quản lý như miền quản trị đặc quyền. Không dùng nó làm lựa chọn mặc định cho danh tính ứng dụng nghiệp vụ chỉ vì realm này có sẵn khi cài đặt.

## 4. Realm admin nằm ở đâu và có thể làm gì?

Trong một realm thông thường, các quyền quản trị thường được biểu diễn bằng client role thuộc client dựng sẵn `realm-management`.

Ví dụ:

```text
Realm: customer-a
Client chứa role quản trị: realm-management
Role rộng trong realm: realm-admin
```

`realm-admin` là composite role quản trị rất rộng trong phạm vi realm theo mô hình Keycloak. Nó không tự là quyền quản trị máy chủ hoặc mọi realm khác.

Các role nhỏ hơn có thể cho phép xem hoặc quản lý những nhóm tài nguyên nhất định, ví dụ người dùng, client hoặc cấu hình realm. Phải chọn theo tác vụ thay vì mặc định dùng `realm-admin` cho mọi tích hợp.

Một realm admin có quyền rộng vẫn có thể gây ảnh hưởng nghiêm trọng trong realm của mình: thay nguồn đăng nhập, sửa mapper, thêm quản trị viên, thay flow hoặc tác động tài khoản. “Chỉ một realm” không đồng nghĩa rủi ro thấp.

Nếu dùng quyền quản trị chi tiết, cần đối chiếu phiên bản, phạm vi endpoint và cách đánh giá. Không suy rằng mọi role quản trị rộng sẽ tự bị một policy hẹp tước bỏ.

## 5. Có thể quản trị realm đích từ master mà không cấp toàn hệ thống

Danh tính tại master có thể được cấp những quyền quản trị tương ứng với realm đích theo mô hình quản trị của Keycloak. Điều đó cho phép thiết kế một danh tính được quản trị một số realm mà không có toàn bộ quyền của `admin`.

Cần phân biệt:

```text
Danh tính nằm ở master
        không tự đồng nghĩa
Có quyền quản trị tất cả realm
```

Và:

```text
Danh tính nằm ở customer-a
        không tự đồng nghĩa
Có quyền quản trị customer-a
```

Phải xem role hiệu lực và nơi role được cấp. Trong master, các tài nguyên hoặc client quản trị tương ứng realm đích có cơ chế khác với việc nhìn role `realm-management` trong realm thông thường. Kiểm tra đúng cấu hình thực tế thay vì chọn một role cùng tên ở nơi khác.

Mô hình phù hợp phụ thuộc tổ chức vận hành:

- Đội khách hàng quản lý một realm có thể dùng danh tính trong realm đó.
- Đội vận hành tập trung có thể cần danh tính được giới hạn trên tập realm được giao.
- Một số ít người hoặc workload đặc biệt mới cần quyền rộng toàn hệ thống.

Không dùng danh tính rộng chỉ để tránh phải cấu hình quyền đúng phạm vi.

## 6. Bảng so sánh những tác vụ phổ biến

| Tác vụ | Phạm vi cần xem xét | Điều không được suy luận |
| --- | --- | --- |
| Quản lý người dùng `customer-a` | Quyền quản trị người dùng của realm đích | Admin ứng dụng hoặc admin realm khác không tự được phép |
| Sửa client trong `customer-a` | Quyền quản lý client tương ứng | Có quyền xem người dùng chưa chắc có quyền sửa client |
| Sửa authentication flow của `customer-a` | Quyền cấu hình xác thực realm được giao | Không tự ảnh hưởng hợp lệ tới mọi realm khác |
| Tạo realm mới | Quyền vòng đời realm tại phạm vi được Keycloak hỗ trợ | `realm-admin` của một realm thường không tự cho quyền tạo realm khác |
| Quản trị nhiều realm | Tập quyền tương ứng các realm đích hoặc quyền toàn hệ thống | Nằm trong master chưa đủ nếu chưa được cấp quyền |
| Thay cấu hình cluster hoặc cơ sở dữ liệu | Quyền vận hành triển khai | Role trong Admin Console không tự là quyền hệ điều hành |
| Quản trị dữ liệu ứng dụng | Policy và quyền nghiệp vụ của ứng dụng | Role nghiệp vụ không tự trở thành quyền Keycloak |
| Xóa hoặc phục hồi realm | Thao tác vòng đời có tác động lớn, cần đúng quyền và giới hạn nền tảng | Không suy từ quyền sửa một tài nguyên rằng được làm mọi thao tác vòng đời realm |

Với các thao tác phá hủy, cần xác định rõ điều kiện endpoint và hành vi của phiên bản đang triển khai. Không dùng môi trường sản xuất để thử xem một role có xóa được realm hay không.

## 7. Token được cấp ở đâu, API đang quản trị realm nào?

Hai đường dẫn có vai trò khác nhau:

```text
/realms/<issuer-realm>/protocol/openid-connect/token
/admin/realms/<target-realm>/...
```

Đường dẫn thứ nhất liên quan realm phát hành token. Đường dẫn thứ hai chỉ rõ realm đích của thao tác quản trị.

Ví dụ cho một service account quản trị giới hạn tại `customer-a`:

```http
POST /realms/customer-a/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=customer-a-directory-reader&client_secret=<secret>
```

Sau đó:

```http
GET /admin/realms/customer-a/users?first=0&max=20 HTTP/1.1
Host: sso.example.com
Authorization: Bearer <access-token>
```

Lấy token thành công chưa chứng minh có quyền đọc danh sách người dùng. Service account phải được cấp đúng role và token phải phản ánh những quyền cần thiết theo cấu hình.

Nếu thay realm đích thành `customer-b`, API phải kiểm tra lại quyền đối với `customer-b`. Không được phép suy rằng caller đã gọi được một realm thì được gọi mọi realm.

Một token từ master có thể quản trị realm đích nếu được cấp quyền phù hợp. Vì vậy, cũng không thể áp dụng quy tắc đơn giản rằng issuer realm luôn phải bằng target realm cho mọi luồng quản trị. Cần dùng cơ chế quyền mà Keycloak hỗ trợ thay vì tự đặt một giả định sai.

## 8. Admin Console là giao diện; Admin REST API là một đường thực thi khác

Admin Console giúp người dùng thao tác và có thể chỉ hiển thị những realm hoặc chức năng phù hợp với quyền. Nhưng bảo vệ không thể chỉ nằm ở việc ẩn menu.

Một caller có thể gọi trực tiếp:

```http
GET /admin/realms/customer-b/users HTTP/1.1
Host: sso.example.com
Authorization: Bearer <token-of-a-limited-admin>
```

Keycloak phải từ chối nếu danh tính không có quyền trên realm hoặc tài nguyên đó. Kiểm thử trực tiếp API giúp chứng minh ranh giới này.

Tương tự, một portal quản trị tự xây dựng không nên giữ một token toàn hệ thống rồi chuyển tiếp mọi path do người dùng yêu cầu. Portal phải kiểm tra actor, target realm, hành động và dữ liệu trước khi sử dụng danh tính dịch vụ.

Đổi realm trong một dropdown chỉ là lựa chọn ngữ cảnh. Quyền phải được kiểm tra với realm thật trong mỗi thao tác, không phụ thuộc người dùng đã chọn màn hình nào trước đó.

## 9. Cấp quyền tối thiểu theo công việc

Một thiết kế vận hành có thể tách các danh tính:

| Danh tính | Nhu cầu | Định hướng quyền |
| --- | --- | --- |
| Nhân sự hỗ trợ | Xem tài khoản trong một realm | Quyền đọc cần thiết, không dùng realm-admin mặc định |
| Tiến trình đồng bộ | Đọc hoặc cập nhật một tập nghiệp vụ | Service account riêng, giới hạn endpoint và dữ liệu phù hợp |
| Đội tích hợp ứng dụng | Quản lý client được giao | Phạm vi client theo khả năng phân quyền hỗ trợ |
| Realm owner | Quản lý IAM của một realm | Quyền realm tương ứng, vẫn cần kiểm soát thao tác nhạy cảm |
| Đội quản trị nền tảng | Vòng đời nhiều realm | Tập quyền đa realm cần thiết hoặc quyền rộng được quản lý chặt |
| Đội hạ tầng | Triển khai và phục hồi | Quyền trên công cụ vận hành, secret và hạ tầng phù hợp |

Không chia sẻ một tài khoản quản trị chung cho mọi người. Tách danh tính cá nhân và workload để truy vết, thu hồi và luân chuyển thông tin xác thực riêng.

Một người có thể có tài khoản sử dụng hằng ngày và một danh tính đặc quyền cho công việc quản trị. Quy trình và cơ chế xác thực cần phù hợp với mức rủi ro.

Đối với automation, ưu tiên danh tính máy được cấp quyền rõ thay vì lưu mật khẩu của admin toàn hệ thống trong script. Secret hoặc khóa của client phải nằm trong hệ thống quản lý bí mật, không trong source code, lịch sử terminal hoặc log.

## 10. Bảo vệ miền quản trị và đường khôi phục

Danh tính có quyền rộng cần chính sách xác thực và quản trị vòng đời tương xứng, chẳng hạn MFA, quản lý role chặt và rà soát định kỳ.

Cần thiết kế đường khôi phục khi một cấu hình IdP, federation hoặc authentication flow làm quản trị viên không thể đăng nhập. Nếu tất cả danh tính quản trị phụ thuộc cùng một nguồn danh tính vừa bị cấu hình sai, quyền vận hành có thể bị khóa khỏi chính hệ thống.

Một cơ chế khẩn cấp phải có chủ sở hữu, cách bảo vệ thông tin xác thực và quy trình kiểm thử. Không để nó trở thành tài khoản được dùng thường ngày mà không có audit.

Tài khoản bootstrap ban đầu chỉ phục vụ đưa hệ thống vào trạng thái có thể quản trị theo quy trình triển khai. Sau khi thiết lập danh tính vận hành phù hợp, xử lý vòng đời và đặc quyền bootstrap theo cơ chế của phiên bản, không để thông tin xác thực ban đầu bị dùng lại vô hạn.

Tên realm hoặc tài khoản quen thuộc không thay thế việc kiểm tra role thật. Khi đánh giá quyền, phải xem cả role trực tiếp, composite, group và những đường cấp quyền liên quan.

## 11. Quản trị ứng dụng khác quản trị Keycloak

Một token có thể chứa:

```json
{
  "resource_access": {
    "inventory-api": {
      "roles": ["admin"]
    }
  }
}
```

Role `admin` này thuộc miền nghiệp vụ của `inventory-api`. Nó không tự cho phép tạo realm, sửa người dùng hoặc quản lý Keycloak.

Nếu ứng dụng cần thực hiện thao tác IAM, phải có thiết kế riêng:

1. Xác định người dùng được yêu cầu nghiệp vụ nào.
2. Kiểm tra quyền và phạm vi dữ liệu của người đó.
3. Thực hiện thao tác bằng danh tính hoặc luồng được cấp quyền quản trị phù hợp.
4. Ghi nhận cả actor lẫn danh tính thực thi.

Không ánh xạ mọi admin ứng dụng thành `realm-admin` chỉ để một chức năng quản lý thành viên hoạt động. Một nghiệp vụ như mời thành viên có thể hẹp hơn rất nhiều so với quản trị toàn bộ realm.

Nếu nhiều tenant cùng một realm, realm admin thường là phạm vi rộng hơn admin của một organization. Có claim organization không tự thu hẹp các role quản trị realm đã được cấp.

## 12. Audit phải ghi đúng actor và target realm

Với quản trị đa realm, cần phân biệt realm chứa danh tính quản trị với realm bị tác động.

Ví dụ:

```text
Actor realm: master
Actor: platform-operator
Target realm: customer-a
Action: cập nhật client được giao
```

Dấu vết cần đủ để xác định ai làm gì, trên realm nào, bằng danh tính nào và kết quả ra sao.

Nếu một portal hoặc job dùng service account, audit ở tầng portal cần giữ actor khởi tạo. Không chỉ nhìn thấy một service account cho mọi thao tác mà không biết yêu cầu đến từ đâu.

Admin Events có thể hỗ trợ theo dõi hoạt động quản trị, nhưng phải kiểm tra phạm vi sự kiện thực tế. Không mặc định mọi lần đọc hoặc mọi hành động hạ tầng đều xuất hiện trong cùng một nguồn log.

Log vận hành, thay đổi cấu hình triển khai, truy cập kho secret và hoạt động cơ sở dữ liệu thuộc các lớp quan sát khác. Cần kết hợp theo nhu cầu điều tra mà không ghi token, mật khẩu hoặc dữ liệu nhạy cảm không cần thiết.

## 13. Sao lưu và phục hồi cũng có phạm vi riêng

Một sự cố trong một realm không tự đồng nghĩa cần khôi phục toàn bộ cơ sở dữ liệu dùng chung. Khôi phục rộng có thể ảnh hưởng những realm đang hoạt động bình thường.

Ngược lại, một bản export cấu hình realm không tự là bản sao lưu hoàn chỉnh của toàn bộ môi trường, hạ tầng, dữ liệu phiên và mọi phụ thuộc bên ngoài.

Khi thiết kế khôi phục, cần biết:

- Dữ liệu nào có phạm vi realm, dữ liệu nào dùng chung.
- Những secret, khóa và cấu hình nào cần được bảo vệ và khôi phục.
- Ảnh hưởng của thay đổi ID, issuer, client và liên kết danh tính.
- Cách kiểm tra lại ứng dụng sau khôi phục.
- Ai có quyền thực hiện thao tác và ai chịu trách nhiệm xác nhận kết quả.

Đối xử với export và backup như dữ liệu có thể chứa thông tin nhạy cảm. Quyền tải chúng cũng là một năng lực cần quản trị, không chỉ là thao tác đọc thông thường.

## 14. Ma trận kiểm thử ranh giới quyền

Chuẩn bị trong môi trường thử nghiệm ít nhất hai realm thường và các danh tính có quyền khác nhau.

| Ca thử | Kết quả mong muốn |
| --- | --- |
| Admin giới hạn `customer-a` gọi API được phép tại `customer-a` | Thành công đúng phạm vi |
| Cùng token gọi tài nguyên `customer-b` | Không truy cập hoặc thay đổi trái phép |
| Tài khoản thường trong master gọi API quản trị | Không tự có quyền vì nằm trong master |
| Người có role admin nghiệp vụ gọi Admin REST API | Không tự có quyền quản trị Keycloak |
| Service account chỉ đọc thử thao tác ghi | Bị từ chối, không có tác dụng phụ |
| Danh tính được giao một tập realm | Chỉ quản trị những realm được cấp |
| Danh tính có quyền toàn hệ thống trong lab | Có năng lực dự kiến nhưng vẫn không là quyền hệ điều hành |
| Thu hồi role quản trị | Hiệu lực thực tế khớp cơ chế token và cache đã thiết kế |
| Gọi API trực tiếp, bỏ qua Admin Console hoặc portal | Cùng giới hạn quyền được áp dụng |
| Role qua composite hoặc group thay đổi | Quyền hiệu lực được rà soát và kiểm thử lại |

Dùng token mới sau thay đổi role để kiểm tra cấu hình cấp quyền hiện tại. Nếu cần đánh giá thu hồi, thử thêm token đã tồn tại và đo hành vi thực tế; không trộn hai mục tiêu này.

Kiểm tra dữ liệu và tác dụng phụ trước/sau. Một lỗi HTTP không đủ chứng minh thao tác không xảy ra nếu server đã thay đổi trạng thái trước khi trả lỗi.

## 15. Câu hỏi cần trả lời trước khi cấp quyền

1. Danh tính này quản lý hạ tầng, nhiều realm, một realm hay chỉ một nghiệp vụ ứng dụng?
2. Realm chứa danh tính và realm đích có phải cùng một realm không?
3. Quyền rộng nhất đến từ đâu, kể cả composite và kế thừa?
4. Có thể dùng quyền hẹp hơn hoặc danh tính riêng cho automation không?
5. Thao tác nào tác động nguồn đăng nhập, token hoặc tài nguyên dùng chung?
6. Có bằng chứng API từ chối realm và tài nguyên ngoài phạm vi không?
7. Thu hồi quyền, audit và khôi phục được thực hiện như thế nào?

Ranh giới quản trị cần được mô tả bằng tài nguyên và năng lực thực tế. Master hỗ trợ quản trị Keycloak ở phạm vi đặc biệt; role của realm quản lý miền IAM tương ứng; quyền hạ tầng và quyền nghiệp vụ ứng dụng là những lớp riêng. Giữ rõ các lớp này giúp cấp quyền chính xác và đánh giá đúng ảnh hưởng của từng thay đổi.