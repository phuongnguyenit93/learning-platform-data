# Tài khoản kết nối thư mục và quyền tối thiểu

Trong user federation, Keycloak sử dụng thư mục như LDAP hoặc Microsoft Active Directory làm nguồn người dùng. Để tìm tài khoản, đọc thuộc tính và thực hiện một số thao tác được cho phép, Keycloak thường cần một **tài khoản kết nối thư mục**, còn gọi là bind account hoặc service account LDAP.

Tài khoản này là một ranh giới tin cậy quan trọng: nếu cấp quá nhiều quyền, một sự cố tại Keycloak có thể trở thành sự cố quản trị toàn bộ thư mục. Nếu cấp thiếu quyền, đăng nhập hoặc đồng bộ có thể thất bại theo những cách khó nhận biết, chẳng hạn tìm được người dùng nhưng không đọc được nhóm.

Bài học này trình bày cách xác định danh tính kết nối, thiết kế quyền tối thiểu, bảo vệ thông tin xác thực và vận hành việc thay đổi quyền trong một nền tảng quản lý danh tính tập trung. Các nguyên tắc áp dụng cho hệ thống nói chung, không phụ thuộc ngôn ngữ lập trình hay framework ứng dụng.

## 1. Phân biệt những loại tài khoản dễ bị nhầm lẫn

Trong một luồng đăng nhập có Keycloak và LDAP, nhiều danh tính có thể cùng xuất hiện nhưng giữ các vai trò khác nhau.

| Danh tính | Nơi tồn tại | Vai trò chính | Quyền không nên tự động có |
|---|---|---|---|
| Người quản trị Keycloak | Keycloak hoặc nguồn danh tính được liên kết | Cấu hình realm, client, federation provider | Quản trị miền hoặc thư mục |
| Tài khoản kết nối thư mục | LDAP hoặc Active Directory | Tìm người dùng, đọc thuộc tính, có thể thực hiện thao tác ghi được ủy quyền | Domain Admin, sửa mọi người dùng, đọc mọi dữ liệu nhạy cảm |
| Người dùng cuối | LDAP hoặc Active Directory | Đăng nhập với danh tính của chính mình | Quyền của tài khoản kết nối |
| Service account của một client Keycloak | Keycloak | Lấy token theo cấu hình của client và gọi dịch vụ | Quyền bind LDAP chỉ vì cùng có tên “service account” |
| Tài khoản vận hành máy chủ | Hệ điều hành hoặc nền tảng triển khai | Chạy tiến trình và quản trị hạ tầng | Đăng nhập vào thư mục thay cho bind account |

Một tài khoản có thể được tổ chức gán nhiều nhiệm vụ, nhưng cách gán đó làm tăng phạm vi ảnh hưởng khi bị lộ. Thiết kế nên tách danh tính theo trách nhiệm và môi trường.

Ví dụ, `svc-keycloak-prod` và `svc-keycloak-test` nên là hai danh tính khác nhau. Chúng có thể truy cập những nhánh dữ liệu khác nhau và được thay mật khẩu độc lập.

## 2. Bind account xuất hiện ở đâu trong quá trình đăng nhập?

Với cấu hình LDAP dùng simple bind phổ biến, luồng xử lý có thể được hình dung như sau:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant K as Keycloak
    participant D as LDAP hoặc Active Directory
    U->>K: Tên đăng nhập và mật khẩu
    K->>D: Bind bằng tài khoản kết nối qua TLS
    K->>D: Tìm người dùng trong phạm vi đã cấu hình
    D-->>K: DN và các thuộc tính được phép đọc
    K->>D: Kiểm tra thông tin xác thực của người dùng
    D-->>K: Kết quả xác thực
    K->>D: Đọc dữ liệu nhóm hoặc thuộc tính khi cần
    K-->>U: Hoàn tất luồng xác thực hoặc báo lỗi
```

Sơ đồ mô tả trách nhiệm logic. Thứ tự truy vấn cụ thể, việc tái sử dụng kết nối và thời điểm đọc nhóm có thể thay đổi theo provider, mapper và bộ nhớ đệm.

Cần rút ra ba điểm:

1. **Quyền tìm và đọc người dùng khác với quyền xác thực người dùng.** Bind account có thể được phép đọc DN và email mà không có quyền đổi mật khẩu của người đó.
2. **Keycloak không cần đọc mật khẩu dạng rõ từ thư mục để kiểm tra đăng nhập.** Trong luồng LDAP mật khẩu thông thường, thông tin xác thực được kiểm tra với thư mục; không nên cấp quyền đọc thuộc tính mật khẩu hay dữ liệu băm mật khẩu cho bind account.
3. **Một lần bind thành công chưa chứng minh cấu hình federation hoạt động.** Sau đó vẫn có thể lỗi tìm kiếm, đọc thuộc tính, đọc nhóm hoặc ánh xạ dữ liệu.

Tài khoản người dùng dùng để xác thực có thể chịu chính sách khóa tài khoản và hết hạn mật khẩu của thư mục. Tài khoản kết nối cũng có vòng đời riêng; việc nó bị khóa có thể ảnh hưởng đồng thời đến nhiều người dùng.

## 3. Xác định nhu cầu trước khi xin quyền

Quyền tối thiểu phải được suy ra từ các chức năng thật sự cần dùng. Không nên bắt đầu bằng yêu cầu “cấp quyền đủ cho Keycloak” vì mô tả đó không xác định được đối tượng, thao tác và phạm vi.

Hãy lập bảng nhu cầu trước khi cấu hình ACL:

| Chức năng dự kiến | Dữ liệu cần truy cập | Thao tác thư mục cần xem xét |
|---|---|---|
| Tìm người dùng theo tên đăng nhập | Nhánh người dùng, thuộc tính định danh | Duyệt hoặc liệt kê theo mô hình ACL của thư mục; tìm kiếm; đọc thuộc tính cần thiết |
| Đọc hồ sơ cơ bản | Họ tên, email và định danh ổn định | Đọc các thuộc tính đã chọn |
| Đồng bộ hoặc ánh xạ nhóm | Nhánh nhóm, thuộc tính thành viên, định danh nhóm | Tìm nhóm và đọc quan hệ thành viên theo cách mapper sử dụng |
| Kiểm tra đăng nhập | Danh tính người dùng được tìm thấy | Cho phép phương thức xác thực tương ứng theo chính sách thư mục |
| Cập nhật hồ sơ | Một tập thuộc tính được cho phép | Ghi riêng các thuộc tính đó |
| Đặt lại hoặc đổi mật khẩu | Tài khoản người dùng thuộc phạm vi cho phép | Quyền và điều kiện riêng của thư mục cho thao tác mật khẩu |
| Đăng ký người dùng vào LDAP | Nhánh đích và lớp đối tượng cần tạo | Tạo đối tượng với các thuộc tính bắt buộc |

Quyền cần cho thao tác đổi mật khẩu của chính người dùng và quyền đặt lại mật khẩu cho người khác có thể khác nhau. Phải xác định hành vi mà provider thực hiện và chính sách thư mục tương ứng; không nên gộp cả hai thành một quyền “quản lý mật khẩu”.

Nếu mục tiêu chỉ là đăng nhập và đọc nhóm, tập quyền hợp lý thường xoay quanh tìm kiếm và đọc. Việc quản lý tài khoản vẫn có thể do hệ thống nhân sự hoặc công cụ quản trị thư mục phụ trách.

## 4. Thiết kế phạm vi theo đối tượng, thuộc tính và thao tác

### 4.1. Giới hạn đối tượng có thể truy cập

Ví dụ thư mục chứa:

```text
dc=example,dc=org
├── ou=workforce
│   ├── ou=employees
│   └── ou=contractors
├── ou=application-groups
├── ou=privileged-accounts
└── ou=service-accounts
```

Realm nhân viên có thể chỉ cần tìm trong `ou=employees,ou=workforce,dc=example,dc=org` và đọc nhóm trong `ou=application-groups,dc=example,dc=org`.

Trong thiết kế này:

- Nhánh tài khoản đặc quyền không thuộc nhu cầu federation.
- Nhánh service account không phải tập người dùng đăng nhập của ứng dụng.
- Nhà thầu được đưa vào phạm vi chỉ khi có yêu cầu rõ ràng.

`Users DN`, base DN, search scope và bộ lọc người dùng giúp giới hạn truy vấn mà Keycloak gửi. **Chúng không thay thế ACL của thư mục.** Nếu một người có quyền thay cấu hình provider hoặc lấy được mật khẩu bind account, người đó có thể thử truy vấn một DN khác. ACL ở phía thư mục mới là giới hạn quyền của danh tính kết nối.

Phạm vi dữ liệu phải được thiết kế ở cả hai phía: Keycloak truy vấn đúng phần dữ liệu cần dùng, còn thư mục từ chối các thao tác ngoài quyền đã cấp.

### 4.2. Giới hạn thuộc tính

Danh sách thuộc tính đọc phải bao phủ dữ liệu mà provider và mapper thực sự dùng. Ngoài tên hiển thị và email, có thể cần:

- Thuộc tính dùng làm tên đăng nhập.
- Thuộc tính định danh ổn định của đối tượng, chẳng hạn `entryUUID` hoặc `objectGUID`, tùy loại thư mục và cấu hình.
- DN hoặc dữ liệu dùng xác định vị trí đối tượng.
- Thuộc tính quan hệ nhóm, như `member`, `uniqueMember` hoặc `memberOf`, tùy mô hình nhóm.
- Thuộc tính trạng thái tài khoản nếu có mapper hoặc chức năng dùng đến.

Không có một danh sách thuộc tính tối thiểu áp dụng cho mọi thư mục. Quyền đọc tên đăng nhập nhưng chặn thuộc tính định danh ổn định có thể làm việc import hoặc liên kết người dùng không hoạt động đúng.

Ngược lại, không nên mở quyền đọc toàn bộ hồ sơ nhân sự, thông tin riêng tư hoặc thuộc tính phục vụ quản trị chỉ vì chúng nằm trên cùng đối tượng người dùng.

### 4.3. Giới hạn thao tác

Quyền đọc, tạo, sửa, xóa và thay đổi ACL là những năng lực khác nhau. Với federation chỉ đọc, bind account không cần quyền xóa người dùng, tạo nhóm, thay đổi thành viên nhóm hoặc sửa quyền truy cập của chính nó.

Đối với Active Directory, tránh cấp các quyền rộng như `GenericAll`, `WriteDACL`, quyền sửa chủ sở hữu hoặc các nhóm quản trị cấp miền cho mục tiêu đăng nhập thông thường. Nếu phải ủy quyền cập nhật một thuộc tính, hãy giới hạn đúng thuộc tính và đúng nhóm đối tượng.

Không nên đặt mật khẩu lại được cho tài khoản quản trị đặc quyền chỉ vì bind account cần đặt lại mật khẩu người dùng nhân viên. Quyền đặt lại mật khẩu cũng là một dạng quyền chiếm dụng danh tính cần giới hạn chặt.

### 4.4. Kiểm tra quyền có sẵn và quyền kế thừa

Tạo một tài khoản mới không đồng nghĩa tài khoản đó chỉ đọc được dữ liệu trong OU đã chọn. Nhiều triển khai Active Directory cho phép tài khoản miền đã xác thực đọc nhiều dữ liệu qua quyền mặc định. LDAP khác cũng có thể áp dụng ACL kế thừa hoặc quyền theo nhóm.

Do đó, cần đánh giá **quyền hiệu lực** của bind account, bao gồm:

- Quyền cấp trực tiếp.
- Quyền do thành viên nhóm, kể cả nhóm lồng nhau.
- Quyền kế thừa từ đối tượng cha.
- Quyền mặc định dành cho mọi người dùng đã xác thực hoặc truy cập ẩn danh.

Nếu môi trường yêu cầu cách ly dữ liệu nghiêm ngặt, việc tạo thêm OU và service account riêng chưa đủ để chứng minh cách ly. Cần rà soát mô hình ACL, quyền mặc định và ranh giới thư mục phù hợp với yêu cầu đó.

## 5. Cấu hình Keycloak phải phù hợp với quyền đã cấp

Các tên trường cụ thể có thể thay đổi giữa các phiên bản. Khi triển khai, đối chiếu giao diện và tài liệu của phiên bản đang vận hành.

| Thành phần cấu hình | Ý nghĩa đối với quyền tối thiểu |
|---|---|
| Địa chỉ kết nối và cơ chế TLS | Chỉ đến endpoint tin cậy, dùng kênh mã hóa và xác minh chứng chỉ |
| Bind DN hoặc danh tính bind | Chỉ định chính xác tài khoản dịch vụ có quyền được duyệt |
| Bind credential | Bí mật của tài khoản đó, phải có cơ chế bảo vệ và thay đổi |
| Users DN và search scope | Giới hạn truy vấn người dùng theo thiết kế |
| Bộ lọc tìm người dùng | Loại trừ những đối tượng không thuộc mục đích đăng nhập |
| Thuộc tính tên đăng nhập và định danh | Phải khớp dữ liệu được phép đọc |
| Edit mode | Xác định hành vi đọc hoặc ghi của provider |
| Cấu hình đăng ký và mapper | Có thể phát sinh nhu cầu đọc hoặc ghi bổ sung |
| Group mapper | Quyết định nhánh nhóm, mô hình thành viên và các thuộc tính cần đọc |

### 5.1. Bắt đầu với chế độ chỉ đọc khi phù hợp

Nếu thư mục là nguồn danh tính do hệ thống khác quản lý, `READ_ONLY` thường là điểm xuất phát phù hợp. Chỉ mở nhu cầu ghi sau khi có trường hợp sử dụng cụ thể.

Cần phân biệt hai lớp bảo vệ:

- Edit mode và cấu hình provider quy định hành vi Keycloak sẽ thực hiện.
- ACL thư mục quy định những thao tác bind account được phép thực hiện kể cả khi có cấu hình sai hoặc thông tin xác thực bị lộ.

`READ_ONLY` không thể thu hồi quyền quản trị đã cấp sẵn cho tài khoản thư mục. Tương tự, chọn chế độ có ghi không làm xuất hiện quyền mà thư mục chưa cấp.

### 5.2. Import người dùng không phải là sao chép mọi quyền

Khi bật import, Keycloak có thể giữ bản ghi người dùng và dữ liệu được ánh xạ trong cơ sở dữ liệu của mình. Điều này không có nghĩa bind account cần quyền ghi vào LDAP hoặc được đọc mật khẩu.

Tuy nhiên, dữ liệu import tạo thêm một nơi lưu thông tin cá nhân. Chỉ ánh xạ các thuộc tính có mục đích sử dụng rõ ràng. Một bind account có quyền đọc rộng vẫn có thể bị cấu hình để đưa quá nhiều dữ liệu vào Keycloak.

### 5.3. Không đồng nhất quyền LDAP với role ứng dụng

Bind account được đọc nhóm trong LDAP không có nghĩa người dùng thuộc nhóm đó phải được cấp mọi quyền ứng dụng. Việc ánh xạ group sang role là một quyết định phân quyền riêng trong Keycloak.

Đặc biệt, không ánh xạ tự động mọi nhóm quản trị thư mục thành role quản trị realm. Mỗi ánh xạ cần có chủ sở hữu, phạm vi và tiêu chí phê duyệt rõ ràng.

## 6. Bảo vệ kênh kết nối và bí mật

### 6.1. Simple bind phải đi qua kết nối được bảo vệ

Simple bind gửi thông tin xác thực theo cơ chế cần kênh bảo vệ thích hợp. Dùng LDAPS hoặc LDAP với StartTLS theo thiết kế của môi trường. Không vận hành simple bind trên kết nối mạng không mã hóa.

Hai lựa chọn cần phân biệt:

- **LDAPS:** kết nối được bảo vệ bằng TLS ngay từ đầu; cổng thông dụng là 636.
- **LDAP với StartTLS:** bắt đầu bằng LDAP rồi nâng cấp sang TLS; cổng thông dụng là 389. Việc bind phải diễn ra sau khi nâng cấp TLS thành công.

Mã hóa phải đi cùng xác minh máy chủ:

- Chuỗi chứng chỉ phải được tin cậy.
- Tên endpoint phải phù hợp với chứng chỉ theo cơ chế xác minh được sử dụng.
- Chứng chỉ phải còn hiệu lực.
- Khi StartTLS thất bại, cấu hình cần làm kết nối thất bại thay vì tiếp tục gửi thông tin xác thực không được bảo vệ.

Không tắt xác minh chứng chỉ để “sửa nhanh” lỗi kết nối. Cần sửa endpoint, chứng chỉ hoặc cấu hình tin cậy.

Active Directory có thể áp dụng chính sách LDAP signing và channel binding. Không nên xem việc chọn một giao thức hoặc một cổng là bằng chứng đã đáp ứng tất cả các chính sách đó. Cần kiểm tra với chính sách thực tế và khả năng tương thích của phiên bản đang dùng.

### 6.2. Tài khoản riêng, bí mật riêng

Không dùng tài khoản cá nhân của quản trị viên làm bind account. Người đổi vị trí hoặc đổi mật khẩu cá nhân không nên làm gián đoạn toàn bộ đăng nhập của hệ thống.

Tài khoản dịch vụ cần có:

- Chủ sở hữu chịu trách nhiệm và đầu mối vận hành.
- Mục đích sử dụng duy nhất hoặc phạm vi được ghi nhận rõ.
- Mật khẩu đủ mạnh, không trùng môi trường khác.
- Cơ chế lưu và phân phối bí mật được nền tảng hỗ trợ.
- Chính sách hết hạn, khóa tài khoản và luân chuyển phù hợp với vận hành.

Không mặc định gắn cờ mật khẩu không bao giờ hết hạn để tránh sự cố. Nếu tổ chức cho phép một ngoại lệ, ngoại lệ đó phải có lý do và cơ chế luân chuyển bù đắp rõ ràng.

Khả năng dùng tài khoản dịch vụ được quản lý hoặc phương thức xác thực khác phụ thuộc vào sản phẩm thư mục và tích hợp LDAP thực tế. Không giả định rằng một loại tài khoản được Active Directory hỗ trợ sẽ tự động hoạt động với provider đang yêu cầu bind credential.

### 6.3. Bảo vệ toàn bộ nơi có thể chứa bí mật

Mật khẩu bị che trên màn hình cấu hình chỉ là hành vi giao diện, không chứng minh rằng mọi bản sao của bí mật đều được mã hóa hoặc không thể lấy lại.

Cần kiểm soát truy cập đến:

- Cấu hình federation và quyền quản trị có thể thay đổi cấu hình đó.
- Cơ sở dữ liệu, bản sao lưu và các bản xuất có thể chứa cấu hình nhạy cảm.
- Secret store, cấu hình triển khai và hệ thống CI/CD.
- Log gỡ lỗi, bản chụp màn hình và gói dữ liệu hỗ trợ.

Không đưa mật khẩu thật vào bài hướng dẫn, repository, ticket hoặc tham số dòng lệnh có thể xuất hiện trong lịch sử và danh sách tiến trình.

## 7. Ví dụ thiết kế cho một realm nhân viên

Giả sử tổ chức cần:

- Nhân viên đăng nhập vào các ứng dụng bằng Keycloak.
- LDAP quản lý tên đăng nhập, email và thông tin nhóm.
- Hệ thống nhân sự quản lý tạo và vô hiệu hóa tài khoản.
- Người dùng đổi mật khẩu qua cổng chuyên dụng của tổ chức.

Thiết kế quyền có thể là:

| Thành phần | Giá trị minh họa |
|---|---|
| Realm | `workforce` |
| Tài khoản kết nối | `uid=svc-keycloak-prod,ou=service-accounts,dc=example,dc=org` |
| Nhánh người dùng | `ou=employees,ou=workforce,dc=example,dc=org` |
| Nhánh nhóm | `ou=application-groups,dc=example,dc=org` |
| Chế độ chỉnh sửa | `READ_ONLY` |
| Dữ liệu đọc | Thuộc tính định danh, tên đăng nhập, hồ sơ cơ bản, quan hệ nhóm cần thiết |
| Quyền ghi | Không cấp cho mục tiêu này |
| Kênh kết nối | LDAPS hoặc StartTLS có xác minh chứng chỉ |

Bảng này là thiết kế minh họa, không phải một ACL có thể dán nguyên vào mọi thư mục. Tên thuộc tính, object class, quyền tìm kiếm và cách biểu diễn nhóm phải được chỉnh theo schema thực tế.

Nếu sử dụng Active Directory, bind identity có thể có dạng DN hoặc dạng đăng nhập mà máy chủ chấp nhận, chẳng hạn UPN. Dù biểu diễn khác nhau, đó vẫn phải là cùng danh tính dịch vụ đã được cấp quyền rõ ràng.

Trong môi trường nhiều tenant, cần xác định ranh giới tenant trước khi dùng chung tài khoản kết nối. Realm riêng với bộ lọc riêng giúp tách cấu hình, nhưng không làm một bind account có quyền rộng trở thành danh tính được cách ly ở tầng thư mục. Tài khoản riêng theo phạm vi giúp thu hồi và kiểm toán độc lập, trong giới hạn ACL thực tế của thư mục.

## 8. Kiểm tra bằng công cụ LDAP trước khi kiểm tra luồng ứng dụng

Có thể dùng công cụ LDAP để phân biệt lỗi mạng, TLS, bind và quyền đọc. Ví dụ sau dành cho shell có `ldapsearch` và một thư mục LDAP sử dụng `uid`.

```sh
LDAP_URI='ldaps://directory.example.org:636'
BIND_DN='uid=svc-keycloak-prod,ou=service-accounts,dc=example,dc=org'
USER_BASE='ou=employees,ou=workforce,dc=example,dc=org'

ldapsearch -LLL -x \
  -H "$LDAP_URI" \
  -D "$BIND_DN" -W \
  -b "$USER_BASE" -s sub \
  '(&(objectClass=person)(uid=alice))' \
  dn uid cn mail entryUUID
```

`-W` yêu cầu nhập mật khẩu tương tác thay vì đặt mật khẩu trong tham số dòng lệnh. Công cụ cần được cấu hình CA tin cậy; không vô hiệu hóa kiểm tra chứng chỉ để làm ví dụ chạy được.

Nếu kiểm tra StartTLS, dùng URI `ldap://...` và tùy chọn yêu cầu nâng cấp thành công của công cụ, chẳng hạn `-ZZ` trong OpenLDAP `ldapsearch`, thay cho kết nối LDAPS ở ví dụ trên.

Với Active Directory, bộ lọc và thuộc tính thường khác. Ví dụ một truy vấn tìm người dùng:

```sh
ldapsearch -LLL -x \
  -H 'ldaps://ad.example.org:636' \
  -D 'svc-keycloak-prod@example.org' -W \
  -b 'OU=Employees,DC=example,DC=org' -s sub \
  '(&(objectCategory=person)(objectClass=user)(sAMAccountName=alice))' \
  distinguishedName sAMAccountName displayName mail objectGUID memberOf
```

Thuộc tính nhị phân có thể được công cụ biểu diễn ở dạng mã hóa; không coi cách hiển thị đó là lỗi quyền truy cập. `memberOf` cũng không phải bằng chứng rằng truy vấn đã phản ánh đầy đủ mọi quan hệ nhóm, nhất là nhóm lồng nhau hoặc nhóm chính trong Active Directory. Cần kiểm thử đúng cách group mapper sẽ dùng.

Không đưa tên người dùng do người dùng cuối nhập trực tiếp vào chuỗi LDAP filter mà không escape. Ví dụ trên dùng bộ lọc hằng để kiểm tra vận hành; nếu viết công cụ tự động, phải dùng cách tạo và escape bộ lọc đúng chuẩn LDAP.

Một truy vấn trả về rỗng không luôn đồng nghĩa không có người dùng. Một số quyền truy cập khiến đối tượng hoặc thuộc tính bị che đi. Hãy dùng dữ liệu thử đã biết trước và nhờ quản trị thư mục xác nhận khi cần.

## 9. Xác minh quyền bằng cả trường hợp được phép và bị từ chối

Kiểm thử thành công chỉ chứng minh hệ thống làm được việc cần làm. Quyền tối thiểu còn cần chứng minh các thao tác ngoài phạm vi bị chặn.

Thực hiện kiểm thử trên dữ liệu thử, với kế hoạch rõ ràng; không thử thay mật khẩu hoặc xóa tài khoản thật để kiểm tra quyền.

| Kiểm thử | Kết quả mong đợi trong thiết kế chỉ đọc |
|---|---|
| Bind bằng tài khoản kết nối và mật khẩu đúng | Thành công qua kênh TLS được xác minh |
| Tìm người dùng thử trong nhánh cho phép | Trả về đối tượng và các thuộc tính cần thiết |
| Đọc nhóm cần ánh xạ | Trả về đúng dữ liệu mà mapper yêu cầu |
| Đăng nhập bằng người dùng hợp lệ | Luồng xác thực hoàn tất |
| Đăng nhập với mật khẩu sai | Thất bại đúng chính sách, không tạo đường vòng xác thực |
| Ghi một thuộc tính thử được xác định là không cho phép | Thư mục từ chối |
| Tạo hoặc xóa đối tượng thử ngoài quyền | Thư mục từ chối |
| Đặt lại mật khẩu tài khoản thử ngoài phạm vi | Thư mục từ chối |
| Đọc dữ liệu nằm ngoài ranh giới đã cam kết | Bị từ chối hoặc không được tiết lộ theo mô hình ACL được duyệt |

Các thử nghiệm phủ định ở tầng LDAP phải dùng chính bind account và được tiến hành trong phạm vi đã được quản trị thư mục cho phép. Keycloak từ chối thao tác ở giao diện chưa chứng minh thư mục sẽ từ chối cùng thao tác nếu tài khoản bị dùng trực tiếp.

Sau bước LDAP, kiểm tra trong Keycloak:

1. Kiểm tra kết nối và xác thực bind theo công cụ sẵn có của provider.
2. Tìm hoặc đồng bộ một tập nhỏ người dùng thử.
3. Xác minh tên đăng nhập, định danh, email và nhóm được ánh xạ đúng.
4. Đăng nhập qua một client thử với tài khoản hợp lệ và không hợp lệ.
5. Kiểm tra hành vi khi tài khoản bị vô hiệu hóa, bị khóa hoặc hết hạn theo chính sách dự kiến.
6. Xác nhận người dùng không được đưa vào những role vượt quá ánh xạ đã duyệt.

Bộ nhớ đệm và phiên đã tồn tại có thể làm kết quả kiểm thử không phản ánh một lần truy cập LDAP mới. Cần dùng luồng đăng nhập mới và cách làm mới dữ liệu phù hợp với phiên bản, đồng thời phân biệt phiên Keycloak, phiên ứng dụng và truy vấn thư mục.

## 10. Thay đổi hoặc luân chuyển thông tin xác thực

Luân chuyển bind credential là thay đổi có thể ảnh hưởng toàn bộ đăng nhập LDAP. Với cụm Keycloak có nhiều node, một node còn dùng kết nối cũ thành công không chứng minh mọi node đã sử dụng bí mật mới.

Một quy trình thực tế gồm:

1. **Xác nhận phạm vi:** liệt kê realm, provider, môi trường và cụm đang sử dụng danh tính đó. Tài khoản dùng chung làm tăng số nơi cần phối hợp.
2. **Chuẩn bị bí mật mới:** lưu trong hệ thống quản lý bí mật được duyệt và xác định cách cập nhật cấu hình provider thực tế.
3. **Lên kế hoạch chuyển đổi:** nếu cần thời gian chồng lấn, có thể dùng danh tính dịch vụ thứ hai với cùng tập quyền đã được kiểm tra. Không mặc định thư mục chấp nhận đồng thời hai mật khẩu cho một tài khoản.
4. **Cập nhật cấu hình:** thay bind identity hoặc credential theo phương án đã chọn, bảo đảm các node nạp cấu hình mới theo cơ chế của phiên bản triển khai.
5. **Xác minh kết nối mới:** kiểm tra bind mới và luồng đăng nhập trên các node liên quan; xử lý pool kết nối hoặc khởi tạo lại thành phần theo tài liệu vận hành khi cần.
6. **Thu hồi bí mật cũ:** vô hiệu hóa tài khoản cũ hoặc kết thúc khả năng sử dụng credential cũ sau khi xác nhận chuyển đổi thành công.
7. **Ghi nhận:** lưu thời điểm, người thực hiện, kết quả và các bất thường mà không lưu giá trị bí mật.

Nếu dùng một tài khoản và chỉ đổi mật khẩu một lần, phải dự kiến khoảng thời gian cấu hình giữa thư mục và Keycloak chưa khớp. Cần có cửa sổ vận hành và phương án khôi phục hợp lệ, thay vì dựa vào kết nối cũ còn sống để che khoảng gián đoạn.

Sau khi luân chuyển, đăng nhập bằng một người dùng đã có phiên có thể bỏ qua bước xác thực LDAP. Phép kiểm tra cần buộc phát sinh bind hoặc truy vấn mới phù hợp, không chỉ mở một trang ứng dụng đang đăng nhập.

## 11. Quan sát và xử lý lỗi theo từng lớp

| Biểu hiện | Nhóm nguyên nhân cần kiểm tra | Cách tiếp cận |
|---|---|---|
| Không mở được kết nối | DNS, mạng, firewall, endpoint, máy chủ LDAP | Kiểm tra đường đi từ nơi Keycloak thực sự chạy |
| Kết nối lỗi TLS | CA tin cậy, tên máy chủ, hạn chứng chỉ, giao thức | Sửa cấu hình tin cậy hoặc chứng chỉ |
| Bind thất bại | Sai danh tính hoặc mật khẩu, tài khoản khóa hoặc hết hạn, chính sách xác thực | Kiểm tra trạng thái tài khoản và sự kiện phía thư mục |
| Bind được nhưng không thấy người dùng | Base DN, filter, search scope, quyền hiệu lực | Truy vấn một tài khoản thử đã biết với cùng danh tính bind |
| Đọc hồ sơ được nhưng thiếu nhóm | DN nhóm, schema, mapper, quyền thuộc tính hoặc nhóm lồng nhau | Kiểm tra đúng truy vấn và mô hình nhóm |
| Đăng nhập được nhưng ghi hồ sơ lỗi | Chế độ provider, mapper, ACL ghi, ràng buộc schema | Đối chiếu nhu cầu ghi được duyệt |
| Lỗi tăng sau đổi mật khẩu dịch vụ | Cấu hình chưa đồng bộ, node còn dùng credential cũ, kết nối tái tạo thất bại | Kiểm tra theo node và theo kết nối mới |

Mã lỗi LDAP có ích, nhưng không nên dựa vào một mã chung để kết luận duy nhất nguyên nhân. Máy chủ và chính sách bảo mật có thể giới hạn chi tiết được trả về cho client.

Các tín hiệu vận hành nên bao gồm tỷ lệ lỗi bind, lỗi kết nối, độ trễ truy vấn, lỗi đọc nhóm và sự kiện khóa bind account. Cảnh báo cần giúp phân biệt lỗi tài khoản dịch vụ với việc một người dùng đơn lẻ nhập sai mật khẩu.

Khi cần tăng mức log, giới hạn thời gian, bảo vệ nơi lưu và kiểm tra dữ liệu nhạy cảm có thể xuất hiện. Mật khẩu, token và dữ liệu cá nhân không nên bị ghi lại để phục vụ chẩn đoán thông thường.

## 12. Những sai lầm thường gặp

### Dùng tài khoản quản trị miền vì “test là chạy”

Cách này làm mất giá trị của kiểm thử quyền: cấu hình sai vẫn có thể chạy nhờ đặc quyền quá rộng. Hãy thử với tài khoản dịch vụ dự kiến dùng ở production ngay từ đầu.

### Chỉ giới hạn Users DN

Giới hạn này giúp Keycloak tìm đúng người dùng nhưng không thu hẹp quyền hiệu lực của bind account. Cần cấu hình và kiểm chứng ACL thư mục riêng.

### Cấp quyền đọc toàn bộ thuộc tính để tránh lỗi mapper

Nên xác định thuộc tính thiếu qua truy vấn và nhu cầu mapper, rồi bổ sung có mục đích. Việc mở toàn bộ có thể tiết lộ dữ liệu không liên quan đến đăng nhập.

### Cho rằng mọi tài khoản dịch vụ đều cần quyền đổi mật khẩu

Đọc dữ liệu để đăng nhập và đặt lại mật khẩu là hai nhu cầu khác nhau. Nếu quy trình đổi mật khẩu nằm ở hệ thống khác, bind account của Keycloak không cần nhận quyền đó.

### Dùng chung tài khoản giữa nhiều môi trường

Một lỗi cấu hình ở môi trường thử có thể khóa tài khoản dùng cho production. Tách danh tính, bí mật và phạm vi truy cập giúp giảm phụ thuộc này.

### Xem phiên còn hoạt động là bằng chứng thư mục không có sự cố

Phiên Keycloak hoặc phiên ứng dụng có thể tiếp tục tồn tại trong khi bind mới đã lỗi. Cần kiểm tra đường xác thực và truy vấn LDAP mới để đánh giá tình trạng thực tế.

## 13. Bài tập thiết kế

Một tổ chức có ba nhánh: nhân viên, nhà thầu và tài khoản quản trị. Keycloak chỉ phục vụ nhân viên, cần đọc nhóm ứng dụng và email. Tài khoản được tạo bởi hệ thống nhân sự; việc đổi mật khẩu do cổng nội bộ xử lý.

Hãy lập đề xuất gồm:

1. Danh tính bind account và người chịu trách nhiệm.
2. Base DN người dùng và nhóm cần truy cập.
3. Danh sách thuộc tính cần đọc cùng lý do của từng thuộc tính.
4. Những thao tác ghi không được cấp.
5. Cấu hình chỉ đọc và quy tắc ánh xạ group sang role.
6. Cách bảo vệ TLS và bind credential.
7. Hai kiểm thử thành công và hai kiểm thử bị từ chối ở tầng thư mục.
8. Cách kiểm tra credential mới trên toàn cụm khi luân chuyển.

Một đề xuất tốt phải giải thích được vì sao Keycloak có đủ dữ liệu để đăng nhập và phân quyền, đồng thời chỉ ra bằng chứng rằng bind account không có năng lực quản trị vượt nhu cầu. Tiêu chí chấp nhận là quyền hiệu lực và hành vi đã quan sát được, không chỉ là tên nhóm hoặc ảnh chụp cấu hình.