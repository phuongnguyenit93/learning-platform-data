# Tích hợp thư mục người dùng và kiểm tra đồng bộ

Bài thực hành này kết nối Keycloak với một thư mục LDAP thử nghiệm, nhập thông tin người dùng, ánh xạ thuộc tính và kiểm tra cách thay đổi ở thư mục xuất hiện trong Keycloak. Bạn sẽ kiểm tra cả trường hợp thêm mới, sửa thông tin, thay đổi group, đổi tên và xóa người dùng, thay vì chỉ dừng ở thông báo kết nối thành công.

Ví dụ sử dụng OpenLDAP và mô hình một chiều: thư mục là nguồn chính cho danh tính và mật khẩu; Keycloak cung cấp đăng nhập OIDC/SAML, quản lý phiên và phân phối thông tin cho ứng dụng. Nội dung áp dụng độc lập với ngôn ngữ lập trình của ứng dụng.

## 1. Mục tiêu và phạm vi của lab

Sau bài thực hành, bạn cần chứng minh được:

- Tài khoản bind chỉ có quyền cần thiết để tìm và đọc thuộc tính phục vụ tích hợp.
- Keycloak tìm thấy đúng tập người dùng, không nhập tài khoản dịch vụ ngoài phạm vi.
- Người dùng đăng nhập bằng mật khẩu do LDAP quản lý.
- Các thuộc tính được đồng bộ theo đúng nguồn và đúng chiều.
- Một định danh LDAP ổn định được dùng để giữ liên kết khi tên hoặc DN thay đổi.
- Thay đổi membership được phản ánh vào quyền sau đúng thao tác và thời điểm đã xác định.
- Việc ngừng hoạt động hoặc xóa người dùng không bị nhầm với thu hồi mọi phiên và token ngay lập tức.
- Có bằng chứng để phân biệt lỗi mạng, TLS, bind, search, mapper và cache.

Lab không sử dụng dữ liệu thật. Các lệnh LDAP dưới đây dùng công cụ dòng lệnh OpenLDAP, chạy trong môi trường Bash có `ldapsearch`, `ldapadd`, `ldapmodify`, `ldappasswd` và `ldapwhoami`. Khi chạy công cụ từ container hoặc máy hỗ trợ, cần bảo đảm chúng dùng cùng đường mạng và CA phù hợp với môi trường Keycloak.

## 2. Hiểu mô hình trước khi cấu hình

```mermaid
flowchart LR
    A[LDAP: người dùng, mật khẩu, group] -->|Search và đọc thuộc tính qua TLS| B[LDAP provider của Keycloak]
    B -->|Import và mapper| C[Bản ghi người dùng tại Keycloak]
    D[Người dùng đăng nhập] --> B
    B -->|Xác thực credential theo provider| A
    C --> E[Phiên SSO và access token]
    E --> F[Ứng dụng hoặc API]
```

Trong cấu hình nhập người dùng thường dùng, Keycloak có bản ghi cục bộ liên kết tới LDAP. Điều đó không có nghĩa Keycloak sao chép mật khẩu LDAP thành credential cục bộ. Thiết kế của bài tiếp tục dựa vào LDAP để xác minh mật khẩu.

Có ít nhất bốn loại trạng thái khác nhau:

| Trạng thái | Nơi tồn tại | Vì sao cần phân biệt |
|---|---|---|
| Thuộc tính và credential gốc | LDAP | Nguồn chính cho thông tin được chọn |
| Bản ghi người dùng liên kết | Database Keycloak | Chứa định danh nội bộ và thông tin nhập hoặc bổ sung |
| Cache người dùng và membership | Keycloak và cơ chế provider | Có thể khiến thay đổi chưa được thấy ngay |
| Phiên, refresh token, access token | Keycloak và ứng dụng | Có vòng đời riêng, không tự biến mất khi sửa một thuộc tính LDAP |

Một lần đồng bộ thành công không bảo đảm cả bốn lớp đã thay đổi đồng thời.

## 3. Chuẩn bị thư mục thử nghiệm

Chuẩn bị một OpenLDAP riêng có suffix `dc=lab,dc=example`, tài khoản quản trị thư mục và TLS đã hoạt động. Chọn phiên bản cụ thể của Keycloak và LDAP, ghi lại cấu hình và cơ chế triển khai để tái lập. Không dùng bản sao dữ liệu nhân sự thật cho lab.

Quy ước của bài:

| Thành phần | Giá trị |
|---|---|
| Realm Keycloak | `directory-lab` |
| LDAP URL | `ldap://ldap.lab.example:389` với StartTLS bắt buộc |
| Base DN | `dc=lab,dc=example` |
| Users DN | `ou=people,dc=lab,dc=example` |
| Groups DN | `ou=groups,dc=lab,dc=example` |
| Bind DN | `uid=keycloak-reader,ou=services,dc=lab,dc=example` |
| Thuộc tính đăng nhập | `uid` |
| Thuộc tính UUID | `entryUUID` |
| User object class | `inetOrgPerson` |

`ldap.lab.example` là tên minh họa. Phải cấu hình phân giải tên và chứng chỉ có tên phù hợp trong môi trường của bạn. Không đổi sang địa chỉ IP nếu chứng chỉ không bao gồm IP đó rồi tắt kiểm tra chứng chỉ để vượt lỗi.

Nếu dùng LDAPS thay cho StartTLS, dùng URI và cổng tương ứng, cấu hình trust đúng và không áp dụng các tùy chọn StartTLS một cách máy móc. Bài chọn StartTLS để thống nhất các lệnh.

### 3.1. Tạo OU, người dùng và group

Giả sử suffix gốc đã tồn tại, tạo `seed.ldif`:

```ldif
dn: ou=people,dc=lab,dc=example
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=lab,dc=example
objectClass: organizationalUnit
ou: groups

dn: ou=services,dc=lab,dc=example
objectClass: organizationalUnit
ou: services

dn: uid=keycloak-reader,ou=services,dc=lab,dc=example
objectClass: inetOrgPerson
uid: keycloak-reader
cn: Keycloak Reader
sn: Reader

dn: uid=alice,ou=people,dc=lab,dc=example
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
givenName: Alice
mail: alice@lab.example

dn: uid=bob,ou=people,dc=lab,dc=example
objectClass: inetOrgPerson
uid: bob
cn: Bob Tran
sn: Tran
givenName: Bob
mail: bob@lab.example

dn: uid=carol,ou=people,dc=lab,dc=example
objectClass: inetOrgPerson
uid: carol
cn: Carol Le
sn: Le
givenName: Carol
mail: carol@lab.example

dn: cn=expense-readers,ou=groups,dc=lab,dc=example
objectClass: groupOfNames
cn: expense-readers
member: uid=alice,ou=people,dc=lab,dc=example
member: uid=bob,ou=people,dc=lab,dc=example

dn: cn=expense-reviewers,ou=groups,dc=lab,dc=example
objectClass: groupOfNames
cn: expense-reviewers
member: uid=carol,ou=people,dc=lab,dc=example
```

Không có mật khẩu rõ trong LDIF. Dùng cơ chế đặt mật khẩu của thư mục để máy chủ lưu theo chính sách hash được cấu hình.

Khai báo biến cho công cụ, thay đường dẫn CA bằng đường dẫn thực:

```bash
export LAB_LDAP_URI='ldap://ldap.lab.example:389'
export LAB_LDAP_BASE='dc=lab,dc=example'
export LAB_LDAP_ADMIN='cn=admin,dc=lab,dc=example'
export LAB_LDAP_READER='uid=keycloak-reader,ou=services,dc=lab,dc=example'
export LDAPTLS_CACERT='/path/to/lab-ca.pem'
```

Nạp dữ liệu bằng tài khoản quản trị của thư mục thử nghiệm:

```bash
ldapadd -x -H "$LAB_LDAP_URI" -ZZ \
  -D "$LAB_LDAP_ADMIN" -W -f seed.ldif
```

Nếu một entry đã tồn tại, kiểm tra trạng thái trước khi chạy lại; không xóa dữ liệu một cách tự động để làm lệnh thành công.

Đặt mật khẩu cho từng tài khoản bằng chế độ nhập tương tác. Ví dụ:

```bash
ldappasswd -x -H "$LAB_LDAP_URI" -ZZ \
  -D "$LAB_LDAP_ADMIN" -W -S \
  'uid=alice,ou=people,dc=lab,dc=example'
```

Lặp lại cho `bob`, `carol` và tài khoản `keycloak-reader`, sử dụng mật khẩu riêng. `-W` yêu cầu nhập mật khẩu bind; `-S` yêu cầu nhập mật khẩu mới. Không dùng tham số chứa mật khẩu rõ nếu nó có thể xuất hiện trong lịch sử shell hoặc danh sách tiến trình.

### 3.2. Cấp quyền tối thiểu cho bind account

Cấu hình ACL tại thư mục để tài khoản `keycloak-reader` được tìm kiếm người dùng dưới `ou=people`, đọc những thuộc tính cần thiết và đọc group dưới `ou=groups`. Tài khoản này không cần quyền quản trị toàn thư mục, ghi thuộc tính hoặc đọc nội dung `userPassword` trong thiết kế xác thực của bài.

ACL cụ thể phụ thuộc cách thư mục đã được triển khai, thứ tự rule và chính sách password. Không áp dụng một đoạn ACL cắt rời vào production mà chưa kiểm tra tác động tới các rule hiện có.

Kiểm tra cả hai chiều:

- Bind account đọc được `uid`, tên, email, UUID và thuộc tính thời điểm cần cho đồng bộ.
- Bind account không sửa được người dùng, không thêm group và không đọc được thông tin mật khẩu bị cấm.

Các phép thử ghi trái phép chỉ thực hiện trên entry lab được chỉ định. Nếu phép ghi không được phép lại thành công, đó là lỗi ACL cần sửa trước khi tích hợp Keycloak.

### 3.3. Kiểm tra từ đúng đường mạng

Dùng bind account thực hiện search:

```bash
ldapsearch -x -H "$LAB_LDAP_URI" -ZZ \
  -D "$LAB_LDAP_READER" -W \
  -b 'ou=people,dc=lab,dc=example' \
  '(objectClass=inetOrgPerson)' \
  uid cn sn givenName mail entryUUID modifyTimestamp
```

Kết quả mong đợi có ba người dùng nghiệp vụ và các thuộc tính cần đọc. `entryUUID` và `modifyTimestamp` là thuộc tính vận hành; cần yêu cầu rõ khi tìm kiếm và bảo đảm ACL cho phép đọc chúng.

Kiểm tra bind bằng người dùng:

```bash
ldapwhoami -x -H "$LAB_LDAP_URI" -ZZ \
  -D 'uid=alice,ou=people,dc=lab,dc=example' -W
```

Thử thêm một lần với mật khẩu sai, kết quả phải bị từ chối. Việc reader bind thành công không chứng minh mật khẩu của `alice` đã được thiết lập hoặc xác thực được.

Nếu Keycloak chạy trong container, `localhost` bên trong container không phải máy LDAP hoặc máy host. Kiểm tra DNS, đường mạng và CA từ môi trường có điều kiện tương đương tiến trình Keycloak.

## 4. Tạo LDAP provider trong Keycloak

Tạo realm `directory-lab`, sau đó thêm LDAP user federation provider trong realm đó. Không tích hợp dữ liệu ứng dụng vào `master`.

Cấu hình theo ý nghĩa sau; tên trường có thể khác giữa các phiên bản:

| Thiết lập | Giá trị hoặc yêu cầu |
|---|---|
| Vendor | Loại phù hợp OpenLDAP hoặc Other theo phiên bản |
| Connection URL | `ldap://ldap.lab.example:389` |
| StartTLS | Bật và bắt buộc dùng TLS cho đường kết nối này |
| Bind DN | `uid=keycloak-reader,ou=services,dc=lab,dc=example` |
| Bind credential | Lấy từ bí mật đã chuẩn bị, không đưa vào ảnh chụp hoặc repo |
| Users DN | `ou=people,dc=lab,dc=example` |
| Search scope | Subtree nếu cần bao gồm các OU con |
| Username LDAP attribute | `uid` |
| RDN LDAP attribute | `uid` |
| UUID LDAP attribute | `entryUUID` |
| User object classes | `inetOrgPerson` |
| Import Users | Bật |
| Edit Mode | `READ_ONLY` |
| Sync Registrations | Tắt |

Cấu hình trust của Keycloak để tin CA của LDAP theo cơ chế được hỗ trợ ở phiên bản đang chạy. Không giả định CA được tin trên máy vận hành thì tự được tin bên trong container Keycloak.

### 4.1. Kiểm tra kết nối và xác thực riêng

Dùng chức năng kiểm tra connection, rồi kiểm tra authentication của provider. Hai bước này xác nhận những điều khác nhau: có thể mở kết nối nhưng bind sai mật khẩu, hoặc bind đúng nhưng search base và ACL không cho thấy người dùng.

Sau đó vẫn phải thử search/import và đăng nhập người dùng. Một kết quả “Test authentication successful” cho bind account không chứng minh toàn bộ luồng người dùng đã hoạt động.

### 4.2. Vì sao chọn READ_ONLY và Import Users?

`READ_ONLY` thể hiện thư mục là nguồn chính và không cho phép lab ghi ngược những thay đổi thuộc phạm vi provider. `Import Users` tạo bản ghi liên kết tại Keycloak, giúp quản lý các thuộc tính và chức năng liên quan theo mô hình federation.

Không suy ra rằng mọi thông tin ở bản ghi Keycloak đều được LDAP quản lý. Role gán cục bộ, required action, membership hoặc thuộc tính khác có thể có nguồn khác tùy mapper và thiết kế. Cần xác định nguồn theo từng loại dữ liệu.

Không chuyển sang `UNSYNCED` hoặc `WRITABLE` chỉ để làm một thao tác chỉnh sửa hết báo lỗi. Mỗi mode thay đổi kỳ vọng về nơi lưu dữ liệu và cách xác thực; phải thiết kế riêng nếu thật sự cần ghi ngược.

## 5. Kiểm tra mapper và hợp đồng thuộc tính

Provider thường tạo một số mapper mặc định. Kiểm tra chúng trước khi thêm mapper mới để tránh trùng hoặc xung đột.

| Thuộc tính Keycloak | Nguồn LDAP | Hướng của bài |
|---|---|---|
| Username | `uid` | LDAP sang Keycloak |
| First name | `givenName` | LDAP sang Keycloak |
| Last name | `sn` | LDAP sang Keycloak |
| Email | `mail` | LDAP sang Keycloak |
| Liên kết định danh | `entryUUID` qua cơ chế provider | Ổn định theo entry |
| Thời điểm sửa đổi | `modifyTimestamp` hoặc cơ chế tương ứng của provider | Phục vụ đồng bộ thay đổi |

Với từng mapper, ghi rõ hành vi khi nhập ban đầu, khi đồng bộ và khi người dùng được tra cứu lại. Những tùy chọn như luôn đọc từ LDAP hoặc bắt buộc giá trị có thể ảnh hưởng việc dữ liệu cục bộ bị ghi đè và kết quả khi thuộc tính thiếu.

Không tự động đánh dấu email là đã được xác minh chỉ vì LDAP có trường `mail`. Quyết định tin cậy email cần dựa trên quy trình quản lý thuộc tính tại nguồn và rủi ro của ứng dụng.

### 5.1. UUID khác username và DN

`uid=alice` là tên đăng nhập, DN là vị trí entry, còn `entryUUID` là định danh ổn định được máy chủ LDAP duy trì cho entry đó. Đổi tên hoặc chuyển OU có thể thay DN mà không đổi UUID. Xóa entry rồi tạo entry mới cùng tên thường tạo UUID mới.

Trong bài, không dùng `mail` hoặc `uid` làm UUID. Email và tên đăng nhập có thể được đổi hoặc tái sử dụng. Việc một người mới có cùng email không phải căn cứ để liên kết họ với danh tính cũ và các quyền còn sót.

Nếu có nhiều provider hoặc tài khoản cục bộ trùng username, phải xác định quy tắc ưu tiên và xử lý xung đột trước khi đưa vào sử dụng. Không liên kết tài khoản dựa trên suy đoán từ một lần import báo lỗi.

## 6. Đồng bộ đầy đủ lần đầu và lưu baseline

Chạy thao tác đồng bộ tất cả người dùng của provider. Ghi lại thời điểm, provider, phạm vi, thời lượng và kết quả thêm/cập nhật/thất bại do công cụ thực tế trả về.

Baseline kỳ vọng:

| Kiểm tra | Kết quả |
|---|---|
| Người dùng nghiệp vụ | Có alice, bob, carol |
| Bind account | Không được nhập vì nằm ngoài Users DN |
| Liên kết federation | Người dùng trỏ đúng LDAP provider |
| Tên và email | Khớp dữ liệu LDAP |
| Người dùng trùng | Không phát sinh tài khoản thứ hai ngoài dự kiến |
| Quyền quản trị | Không tự cấp quyền quản trị nền tảng |

Ghi lại ID người dùng Keycloak và UUID LDAP để phục vụ kiểm tra đổi tên. Không chỉnh thủ công những thuộc tính liên kết nội bộ để làm hai tài khoản “khớp nhau”.

Đăng nhập bằng `alice` qua một client OIDC thử nghiệm đã được cấu hình Authorization Code với PKCE hoặc một ứng dụng kiểm thử hợp lệ. Dùng mật khẩu LDAP đúng và sai để phân biệt import hồ sơ với xác thực thật.

Để kiểm tra mật khẩu mới thực sự được hỏi, sử dụng phiên sạch hoặc buộc luồng tái xác thực phù hợp. Một phiên SSO đã tồn tại có thể cho người dùng vào ứng dụng mà không thực hiện LDAP bind mới.

## 7. Kiểm tra sửa đổi và đồng bộ thay đổi

Tạo `change-alice-mail.ldif`:

```ldif
dn: uid=alice,ou=people,dc=lab,dc=example
changetype: modify
replace: mail
mail: alice.updated@lab.example
```

Thực hiện bằng tài khoản quản trị thư mục:

```bash
ldapmodify -x -H "$LAB_LDAP_URI" -ZZ \
  -D "$LAB_LDAP_ADMIN" -W -f change-alice-mail.ldif
```

Trình tự kiểm chứng:

1. Search LDAP xác nhận giá trị mới và `modifyTimestamp` đã thay đổi.
2. Chưa chạy đồng bộ, quan sát dữ liệu Keycloak để nhận biết ảnh hưởng của cache và mapper đọc trực tiếp.
3. Chạy đồng bộ người dùng thay đổi theo provider.
4. Kiểm tra lại người dùng ở Keycloak.
5. Lấy token mới từ ứng dụng để kiểm tra claim nếu client có mapper email tương ứng.

Không dùng một access token cũ để kết luận đồng bộ email thất bại. JWT đã phát hành chứa bản chụp claim tại thời điểm cấp và không tự sửa khi hồ sơ thay đổi.

Đồng bộ thay đổi phụ thuộc thuộc tính thời gian, khả năng truy vấn, ACL và cơ chế của provider. Nếu trường thời gian không đọc được hoặc bị ánh xạ sai, cần sửa nguyên nhân; chạy full sync liên tục chỉ có thể che bớt lỗi chứ không chứng minh incremental sync đã đúng.

## 8. Kiểm tra thêm người dùng mới

Tạo `add-dan.ldif`:

```ldif
dn: uid=dan,ou=people,dc=lab,dc=example
objectClass: inetOrgPerson
uid: dan
cn: Dan Pham
sn: Pham
givenName: Dan
mail: dan@lab.example
```

Nạp entry, đặt mật khẩu riêng, rồi chạy đồng bộ thích hợp:

```bash
ldapadd -x -H "$LAB_LDAP_URI" -ZZ \
  -D "$LAB_LDAP_ADMIN" -W -f add-dan.ldif
```

Kiểm tra chỉ có một bản ghi liên kết cho `dan`, không tự có role đặc quyền, và người dùng đăng nhập được bằng mật khẩu LDAP. Nếu cấu hình cho phép tra cứu và nhập theo nhu cầu khi người dùng đăng nhập lần đầu, ghi rõ người dùng xuất hiện vì lần đăng nhập hay vì job đồng bộ; hai đường này không phải cùng một bằng chứng.

## 9. Ánh xạ group và kiểm tra quyền

Đồng bộ hồ sơ người dùng và đồng bộ group là các luồng liên quan nhưng không được mặc định là một thao tác. Thêm LDAP group mapper theo mô hình:

| Thuộc tính mapper | Giá trị hoặc yêu cầu |
|---|---|
| LDAP groups DN | `ou=groups,dc=lab,dc=example` |
| Group name attribute | `cn` |
| Group object class | `groupOfNames` |
| Membership attribute | `member` |
| Membership value type | DN |
| Hướng dữ liệu | LDAP sang Keycloak, không ghi ngược trong lab |

Các mode của group mapper có thể quyết định nhập membership một lần, đọc lại từ LDAP hoặc kết hợp với dữ liệu cục bộ. Chọn mode phù hợp phiên bản và yêu cầu đọc từ LDAP; ghi lại hành vi đã kiểm thử. Không cho rằng `READ_ONLY` của provider tự định nghĩa đầy đủ cách group mapper đồng bộ membership.

Dùng thao tác đồng bộ LDAP groups sang Keycloak nếu mapper cung cấp. Không dùng chiều đồng bộ Keycloak groups sang LDAP trong bài này.

Tạo một client nghiệp vụ mẫu `expense-api`, với client role `expense-read` và `expense-approve`. Gán:

- Group nhập từ `expense-readers`: `expense-read`.
- Group nhập từ `expense-reviewers`: `expense-read`, `expense-approve`.

Rà soát group cha và role cục bộ để bảo đảm không có nguồn quyền khác. Kiểm tra kết quả ban đầu: `alice` và `bob` được đọc; `carol` được đọc và duyệt.

### 9.1. Thu hồi membership

Tạo `remove-alice-membership.ldif`:

```ldif
dn: cn=expense-readers,ou=groups,dc=lab,dc=example
changetype: modify
delete: member
member: uid=alice,ou=people,dc=lab,dc=example
```

Nhóm vẫn còn `bob`, phù hợp yêu cầu `groupOfNames` có member. Nếu xóa member cuối cùng, cần xử lý theo schema thư mục, không suy ra mọi server cho phép một group rỗng.

Sau khi sửa LDAP:

1. Search group xác nhận member đã mất ở nguồn.
2. Thực hiện bước đồng bộ hoặc tra cứu membership đúng với mode mapper.
3. Kiểm tra membership hiệu lực ở Keycloak, xử lý cache theo quy trình lab khi cần.
4. Lấy token mới và kiểm tra không còn role đọc do group đó cấp.
5. Gọi API được bảo vệ và xác nhận yêu cầu không còn được cho phép.

Nếu role vẫn còn, kiểm tra role trực tiếp, group khác, composite role và default role trước khi kết luận LDAP mapper hỏng. Đừng chữa bằng cách xóa ngẫu nhiên role trong Keycloak khi LDAP vẫn là nguồn quyền theo thiết kế.

## 10. Kiểm tra đổi tên và tính liên tục của danh tính

Ghi lại ID Keycloak và `entryUUID` hiện tại của `alice`. Tạo `rename-alice.ldif`:

```ldif
dn: uid=alice,ou=people,dc=lab,dc=example
changetype: modrdn
newrdn: uid=alice.renamed
deleteoldrdn: 1
```

Chạy bằng `ldapmodify` với tài khoản quản trị lab. Sau đó kiểm tra LDAP để xác nhận DN và `uid` mới, còn `entryUUID` không thay đổi.

Nếu thư mục không có cơ chế cập nhật tham chiếu khi rename, các giá trị `member` chứa DN cũ có thể không tự thay đổi. Cần sửa tham chiếu theo quy trình thư mục và kiểm tra lại. Lỗi group do DN cũ không phải bằng chứng UUID của người dùng bị thay đổi.

Sau thao tác đồng bộ và tra cứu phù hợp, kiểm tra:

- Bản ghi Keycloak có tiếp tục liên kết với cùng entry LDAP không?
- Có phát sinh người dùng trùng không?
- Tên đăng nhập hiển thị có được cập nhật theo mapper và chính sách username không?
- Đăng nhập bằng tên nào được chấp nhận sau thay đổi?
- Role và group có bị giữ sai hoặc mất ngoài dự kiến không?

Không mặc định mọi cấu hình sẽ đổi username cục bộ ngay khi LDAP đổi `uid`. Việc đồng bộ username còn phụ thuộc mapper, chế độ nhập và khả năng thay đổi username của triển khai. Nếu yêu cầu tổ chức là giữ định danh ổn định nhưng cho phép đổi tên đăng nhập, phải xác nhận rõ đường hỗ trợ và kết quả trên phiên bản đang chạy.

Nếu không đạt kết quả mong muốn, dừng thí nghiệm và ghi nhận khác biệt. Không xóa người dùng Keycloak rồi tạo lại chỉ để màn hình hết hiển thị tên cũ, vì làm vậy có thể thay định danh và quan hệ dữ liệu ứng dụng.

## 11. Kiểm tra khóa, xóa và thu hồi

### 11.1. Không giả định LDAP có trường enabled thống nhất

`inetOrgPerson` không tự quy định một trường khóa tài khoản chung cho mọi thư mục. OpenLDAP có thể dùng password policy hoặc cơ chế riêng; Active Directory có các thuộc tính và mapper liên quan tới trạng thái tài khoản khác.

Vì vậy, không thêm tùy ý `enabled: false` vào LDAP rồi coi như Keycloak phải hiểu. Xác định cơ chế khóa thực của thư mục, cách nó ảnh hưởng LDAP bind và mapper nào phản ánh trạng thái cần thiết.

### 11.2. Xóa entry không đồng nghĩa xóa mọi trạng thái liên quan

Trên dữ liệu lab, chọn `dan` làm người dùng thử xóa sau khi đã lưu ID và baseline. Xóa bằng công cụ quản trị thư mục theo quy trình của bạn, rồi kiểm tra riêng:

| Lớp | Điều phải kiểm tra |
|---|---|
| LDAP | Entry không còn, bind bằng credential cũ không thành công |
| Keycloak user | Người dùng liên kết còn được liệt kê hay đã bị loại bỏ theo cấu hình? |
| Đồng bộ | Job báo kết quả gì và có xử lý tình huống nguồn không còn entry không? |
| Đăng nhập mới | Một lần xác thực mật khẩu thực sự phải không cho người dùng đã xóa đăng nhập |
| Phiên hiện có | Có tiếp tục dùng được theo chính sách phiên không? |
| API | Access token cũ còn được chấp nhận tới lúc nào? |

Không mặc định full sync sẽ đối chiếu và xóa mọi bản ghi không còn thấy tại LDAP. Cơ chế phát hiện người dùng không còn hợp lệ, tùy chọn loại bỏ trong lúc tra cứu và hành vi sync phụ thuộc phiên bản và cấu hình provider. Cần ghi lại kết quả thật.

Người dùng còn một phiên SSO hợp lệ có thể không thực hiện LDAP bind mới khi vào ứng dụng. Access token đã ký được API xác minh cục bộ có thể còn hiệu lực tới `exp`. Thao tác xóa entry không tự chứng minh đã thu hồi phiên, refresh token, offline session hoặc phiên riêng của ứng dụng.

### 11.3. Quy trình offboarding cần nhiều bước

Một quy trình thực tế phải phối hợp trạng thái ở nguồn, việc chặn xác thực mới, cập nhật bản ghi liên kết, thu hồi phiên cần thiết và xử lý quyền cục bộ còn tồn tại. Nếu cần chặn truy cập gấp, không chờ job đồng bộ hồ sơ định kỳ mà không có biện pháp kiểm soát bổ sung.

Không chuyển người dùng federation thành tài khoản cục bộ hoặc đặt mật khẩu cục bộ để vượt trạng thái bị khóa tại LDAP. Việc unlink hoặc chuyển nguồn danh tính là một thay đổi riêng cần đánh giá quyền còn sót và lịch sử định danh.

## 12. Cache, lịch đồng bộ và tải hệ thống

Sau khi các bước thủ công hoạt động, cấu hình lịch full sync và changed sync theo nhu cầu. Ví dụ lab có thể chọn một chu kỳ thay đổi ngắn để quan sát, còn full sync dài hơn; phải kiểm tra đơn vị thời gian của từng trường.

Lựa chọn cache có thể làm thay đổi thời gian quan sát. Nếu dùng cache với max lifespan khoảng một phút trong lab, ghi lại giá trị và đơn vị thực. Khi làm thử nghiệm có kiểm soát, có thể sử dụng cơ chế làm sạch cache được phiên bản hỗ trợ; không coi việc làm sạch cache liên tục là chiến lược vận hành lâu dài.

Cần ghi các mốc riêng:

```text
T0: LDAP nhận thay đổi
T1: Job hoặc lượt tra cứu đọc thấy thay đổi
T2: Bản ghi hoặc membership Keycloak phản ánh thay đổi
T3: Token mới mang claim tương ứng
T4: API hoặc ứng dụng thực thi quyền mới
```

Độ trễ giữa các mốc có nguyên nhân khác nhau. Nếu chỉ đo từ T0 tới job báo thành công, chưa biết người dùng còn sử dụng token cũ được bao lâu.

Khi tăng quy mô, theo dõi số entry, kích thước trang tìm kiếm, timeout, giới hạn thư mục, thời lượng job, mức lỗi và khả năng chồng lấn lịch. Trong cụm Keycloak, xác nhận cách job được điều phối; không tự chạy cùng một job thủ công ở mọi replica để “đồng bộ nhanh hơn”.

## 13. Thử lỗi để kiểm tra đường chẩn đoán

Thực hiện trên lab, từng thay đổi một và có bước hoàn nguyên:

| Tình huống thử | Điều mong đợi và cách chẩn đoán |
|---|---|
| Sai mật khẩu bind account | Authentication test hoặc search thất bại; không mở rộng ACL để chữa |
| CA không được Keycloak tin | Lỗi TLS; sửa trust và hostname, không tắt kiểm tra chứng chỉ |
| Users DN sai | Search không thấy người dùng hoặc trả lỗi base; kiểm tra cùng bind account |
| ACL chặn entryUUID | Thiếu định danh ổn định; dừng trước khi nhập dữ liệu hàng loạt |
| ACL chặn modifyTimestamp | Kiểm tra incremental sync không hoạt động như kỳ vọng |
| LDAP tạm ngừng hoạt động | Phân biệt đăng nhập mới với phiên còn tồn tại; quan sát log và timeout |
| Username trùng với tài khoản cục bộ | Phát hiện xung đột và xử lý theo quy tắc đã định |
| Membership đổi nhưng role còn | Kiểm tra mapper, cache, role cấp trực tiếp và token cũ |

Trong thử nghiệm LDAP mất kết nối, không mặc định mọi người bị đăng xuất ngay hoặc mọi đăng nhập đều tiếp tục nhờ cache. Kết quả tùy luồng, phiên và provider. Tuy nhiên không được cho phép một đường fallback làm tài khoản bị thu hồi ở thư mục vẫn đăng nhập như người dùng cục bộ ngoài thiết kế.

Không ghi bind credential, mật khẩu người dùng hoặc token vào log chẩn đoán. Khi cần tăng mức log, giới hạn thời gian, nơi lưu và quyền truy cập; kiểm tra nội dung trước khi chia sẻ.

## 14. Ma trận nghiệm thu

| Ca kiểm tra | Bằng chứng cần lưu |
|---|---|
| Kết nối TLS và bind reader | Thời điểm, endpoint, kết quả đã lọc bí mật |
| ACL tối thiểu | Search thành công và phép ghi bị từ chối |
| Full sync đầu tiên | Số người dùng, lỗi và liên kết provider |
| Xác thực người dùng | Mật khẩu đúng được chấp nhận, sai bị từ chối trong phiên sạch |
| Sửa email | Giá trị ở LDAP, ở Keycloak và trong token mới |
| Thêm người dùng | Không trùng, đúng nguồn và không tự có quyền đặc biệt |
| Thu hồi group | Membership nguồn, quyền hiệu lực và token mới không còn role |
| Đổi tên | UUID giữ nguyên, liên kết và hành vi username được giải thích |
| Xóa hoặc khóa | Đăng nhập mới bị chặn, trạng thái phiên và token cũ được đo riêng |
| Lỗi LDAP hoặc TLS | Không phát sinh fallback ngoài thiết kế, có thông tin chẩn đoán phù hợp |

Báo cáo cuối nên ghi phiên bản, cấu hình provider và mapper đã lọc bí mật, lịch sync, chính sách cache, kết quả từng ca cùng các khác biệt quan sát được. Không trình bày kết quả dự kiến như thể đã được kiểm thử trên hệ thống thật.

Một tích hợp thư mục đạt yêu cầu khi bạn giải thích được không chỉ người dùng xuất hiện bằng cách nào, mà cả dữ liệu nào thuộc nguồn nào, thay đổi đi qua những lớp trạng thái nào và quyền truy cập bị thu hồi trong thời gian bao lâu.