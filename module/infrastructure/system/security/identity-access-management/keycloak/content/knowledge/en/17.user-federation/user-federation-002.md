# Kết nối LDAP hoặc Active Directory

Một tổ chức đã quản lý nhân viên và mật khẩu trong LDAP hoặc Active Directory thường không muốn tạo thêm một kho tài khoản độc lập cho từng ứng dụng. Keycloak có thể kết nối kho người dùng đó qua **User Federation**, sau đó cung cấp đăng nhập OIDC hoặc SAML cho các ứng dụng.

Cấu hình thành công không chỉ là mở được cổng LDAP. Hệ thống cần tìm đúng người dùng, xác thực bằng cơ chế phù hợp, nhận diện ổn định khi tài khoản đổi tên, bảo vệ credential và xử lý thay đổi hoặc sự cố của directory.

Bài học thuộc chương **User federation** của `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`. Nội dung tập trung vào directory, giao thức và vận hành danh tính dùng chung, không phụ thuộc Java, Spring hay framework của ứng dụng.

## 1. Hiểu đúng quan hệ giữa LDAP, AD và Keycloak

**LDAP** là giao thức truy cập directory. **Active Directory Domain Services** là dịch vụ directory của Microsoft có hỗ trợ LDAP cùng nhiều khả năng khác. Vì vậy, kết nối AD bằng LDAP không đồng nghĩa đã cấu hình mọi khả năng đăng nhập Windows hoặc Kerberos.

Trong mô hình federation phổ biến:

```mermaid
flowchart LR
    U[Người dùng] --> A[Ứng dụng]
    A --> K[Keycloak]
    K --> L[LDAP hoặc Active Directory]
    L --> K
    K --> T[Kết quả OIDC hoặc SAML]
    T --> A
```

Keycloak tra cứu người dùng và phối hợp xác thực với directory. Ứng dụng tiếp tục tin cậy Keycloak theo OIDC/SAML; ứng dụng không cần tự biết Users DN, tài khoản bind hoặc mật khẩu dịch vụ LDAP.

Cần phân biệt với identity brokering:

| Mô hình | Keycloak kết nối tới đâu? | Hành trình điển hình |
|---|---|---|
| User federation LDAP/AD | Directory và dữ liệu người dùng | Người dùng tương tác với flow Keycloak, backend làm việc với LDAP |
| Identity brokering | IdP phát hành kết quả xác thực OIDC/SAML | Trình duyệt được chuyển đến IdP, kết quả quay về broker |

Nếu doanh nghiệp muốn toàn bộ việc xác thực diễn ra tại IdP hiện có, brokering có thể phù hợp hơn việc Keycloak trực tiếp nhận mật khẩu để xác thực LDAP. Chọn theo ranh giới trách nhiệm, yêu cầu MFA, phiên và chính sách của tổ chức.

## 2. Thống nhất quyền sở hữu dữ liệu trước khi kết nối

Trước khi nhập host và Bind DN, cần trả lời:

- LDAP/AD có phải nguồn có thẩm quyền cho username, email và trạng thái tài khoản không?
- Keycloak chỉ đọc hay được phép sửa hồ sơ và mật khẩu?
- Người dùng mới được tạo ở directory hay tại Keycloak?
- Group nào chỉ là dữ liệu tổ chức, group nào ảnh hưởng quyền ứng dụng?
- Tài khoản bị khóa, hết hạn hoặc bị xóa phải mất quyền trong thời gian nào?
- Có cho phép tài khoản local trùng username/email với tài khoản directory không?
- Khi directory không truy cập được, hành vi phiên và đăng nhập mới là gì?

Một bảng trách nhiệm đơn giản:

| Dữ liệu/chức năng | Nguồn đề xuất trong ví dụ đọc trước |
|---|---|
| Mật khẩu doanh nghiệp | Directory |
| Username và định danh directory | Directory |
| Tên, email công việc | Directory theo mapper |
| Role riêng của ứng dụng học tập | Quy trình phân quyền được quản trị |
| MFA bổ sung tại Keycloak | Authentication flow và credential theo thiết kế |
| Hồ sơ không có trong directory | Xác định có lưu local được không theo chế độ federation |

Không coi một lần import người dùng là đã chuyển toàn bộ quyền sở hữu sang Keycloak. Cũng không coi việc directory có group tên `admin` là lý do cấp quyền quản trị realm.

## 3. Các khái niệm LDAP cần biết

### 3.1. DN, RDN và phạm vi tìm kiếm

**Distinguished Name**, viết tắt DN, chỉ vị trí của entry trong cây directory. Ví dụ:

```text
CN=Linh Nguyen,OU=Learning,OU=People,DC=example,DC=com
```

Trong đó, phần đầu là một RDN của entry trong container cha. Một Users DN có thể là:

```text
OU=Learning,OU=People,DC=example,DC=com
```

Search scope quyết định tìm ở một mức hay cả cây con. Cấu hình subtree quá rộng có thể kéo vào tài khoản dịch vụ, tài khoản kiểm thử hoặc người dùng ngoài phạm vi ứng dụng. Cấu hình một mức quá hẹp có thể bỏ sót người nằm trong OU con.

### 3.2. Username không phải định danh bất biến

Username là cách người dùng được tìm hoặc đăng nhập theo cấu hình. RDN là thành phần tên trong cây. UUID attribute là cách nhận diện entry ổn định qua những thay đổi được directory hỗ trợ.

Với AD, `objectGUID` giữ nguyên khi một object được đổi tên hoặc di chuyển trong forest; DN có thể thay đổi theo vị trí. Nếu object bị xóa rồi tạo lại, không coi object mới là object cũ chỉ vì username giống nhau. [Microsoft: Object Names and Identities](https://learn.microsoft.com/en-us/windows/win32/ad/object-names-and-identities).

Một số lựa chọn thường gặp:

| Thuộc tính | AD trong một cấu hình thông dụng | LDAP khác, tùy schema |
|---|---|---|
| Username LDAP attribute | `sAMAccountName` hoặc thuộc tính đã chọn theo chính sách | Ví dụ `uid` |
| RDN LDAP attribute | Thường là `cn` với user AD | Có thể là `uid` hoặc `cn` |
| UUID LDAP attribute | `objectGUID` | Ví dụ `entryUUID` khi server cung cấp |
| Email | Thường là `mail` nếu được quản trị | Theo schema và mapper thực tế |

Bảng là ví dụ, không phải bộ giá trị dùng cho mọi directory. Chọn vendor phù hợp giúp Keycloak đề xuất một số cấu hình, nhưng vẫn cần đối chiếu schema và dữ liệu thực.

### 3.3. Bind dịch vụ và xác thực người dùng

Tài khoản **bind dịch vụ** giúp Keycloak đọc hoặc thực hiện thao tác directory trong phạm vi được cấp. Nó khác với tài khoản người dùng đang đăng nhập.

Một cơ chế xác thực mật khẩu thông dụng là dùng tài khoản dịch vụ để tìm entry, sau đó kiểm tra credential người dùng qua directory theo provider. Việc bind dịch vụ thành công chưa chứng minh người dùng cụ thể được tìm thấy hoặc mật khẩu của họ được chấp nhận.

Không dùng tài khoản quản trị toàn domain làm bind account chỉ vì một hướng dẫn thử nghiệm sử dụng nó. Cấp quyền đọc cần thiết cho phạm vi người dùng và thuộc tính; chỉ cấp quyền ghi khi thiết kế thực sự yêu cầu.

## 4. Bảo vệ đường kết nối bằng TLS

Có hai cách kết nối thường gặp:

- **LDAPS:** bắt đầu kết nối TLS trực tiếp, thường dùng URL `ldaps://...:636`.
- **LDAP với StartTLS:** bắt đầu bằng LDAP rồi nâng cấp kết nối sang TLS theo cấu hình hai bên.

Cần chọn đúng cơ chế server hỗ trợ. Không bật StartTLS trên một kết nối TLS trực tiếp chỉ vì muốn “mã hóa hai lần”. Port, giao thức và tùy chọn phải khớp.

Ví dụ URL cho một directory thử nghiệm:

```text
ldaps://dc1.example.com:636
```

Các kiểm tra cần có:

1. Node Keycloak phân giải được hostname và đi tới đúng endpoint.
2. Chứng thư hợp lệ cho hostname sử dụng.
3. Chuỗi chứng thư được tin cậy theo cấu hình Keycloak.
4. Cơ chế TLS và bind phù hợp với chính sách directory.
5. Mọi node có cùng khả năng kết nối và nguồn chứng thư cần thiết.

Keycloak cung cấp cơ chế cấu hình chứng thư tin cậy cho các kết nối ra ngoài; cần dùng cách phù hợp với phiên bản triển khai. [Configuring trusted certificates](https://www.keycloak.org/server/keycloak-truststore).

Không chữa lỗi trust bằng cách tắt kiểm tra hostname hoặc chấp nhận mọi chứng thư. Nếu dùng CA nội bộ, phân phối CA và quản lý vòng đời của nó theo quy trình vận hành.

Với AD, các chính sách LDAP signing và yêu cầu bảo mật liên quan có thể làm client dùng cơ chế không phù hợp bị từ chối. Đối chiếu chính sách domain controller và chọn cấu hình an toàn tương thích, thay vì nới lỏng chính sách của cả domain chỉ để kết nối được. [Microsoft: LDAP signing](https://learn.microsoft.com/en-us/troubleshoot/windows-server/active-directory/enable-ldap-signing-in-windows-server).

## 5. Tạo LDAP provider trong Keycloak

Trong realm thử nghiệm, vào **User Federation** và thêm provider LDAP. Tên hoặc cách nhóm trường trong Admin Console có thể khác giữa các phiên bản; các quyết định cấu hình vẫn cần được kiểm tra đầy đủ.

### 5.1. Nhóm kết nối và xác thực

| Trường | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| Vendor | Đặc điểm server để chọn hành vi phù hợp | Active Directory |
| Connection URL | Endpoint directory | `ldaps://dc1.example.com:636` |
| Bind Type | Cơ chế bind theo thiết kế | Simple khi dùng tài khoản/mật khẩu trên TLS |
| Bind DN | Tài khoản dịch vụ được cấp quyền | `CN=svc-keycloak-read,OU=ServiceAccounts,DC=example,DC=com` |
| Bind Credential | Credential của tài khoản dịch vụ | Nhập theo quy trình secret, không ghi vào tài liệu |
| Connection/Read Timeout | Giới hạn chờ kết nối hoặc đọc | Chọn theo độ trễ và yêu cầu vận hành |
| Connection Pooling | Tái sử dụng kết nối theo khả năng provider | Kiểm thử với hạ tầng và failover thực tế |

Khi thay secret, cần kiểm tra việc phân phối và vòng đời kết nối trên mọi node. Không coi việc ô mật khẩu vẫn hiển thị dấu che là bằng chứng credential mới đã được lưu hoặc sử dụng đúng.

### 5.2. Nhóm tìm kiếm và dữ liệu

Ví dụ cấu hình đọc trước cho một nhánh AD:

```text
Vendor: Active Directory
Edit Mode: READ_ONLY
Users DN: OU=Learning,OU=People,DC=example,DC=com
Username LDAP attribute: sAMAccountName
RDN LDAP attribute: cn
UUID LDAP attribute: objectGUID
Search Scope: Subtree
Import Users: chọn có chủ đích theo yêu cầu dữ liệu local
Sync Registrations: OFF trong ví dụ chỉ đọc
```

Đây là bảng giá trị minh họa để thảo luận, không phải file import cho Admin API. Users DN và thuộc tính phải khớp directory thực tế của môi trường thử nghiệm.

Cần kiểm tra User Object Classes theo schema. Một object tồn tại trong OU chưa chắc thuộc loại user mà provider đang tìm. Ngược lại, một filter quá rộng có thể bao gồm entry không nên đăng nhập vào realm.

### 5.3. Lọc tập người dùng

Nếu phạm vi cần dựa vào nhóm AD, một custom user filter có thể sử dụng thuộc tính phù hợp. Ví dụ chỉ minh họa điều kiện trực tiếp:

```text
(memberOf=CN=Learning-Users,OU=Groups,DC=example,DC=com)
```

Cần xác nhận group và thuộc tính tồn tại, quyền đọc đủ và ý nghĩa membership phù hợp. Điều kiện `memberOf` trực tiếp không tự chứng minh đã xử lý mọi loại nhóm lồng nhau. Với LDAP khác AD, thuộc tính và cơ chế membership có thể khác.

Filter cấu hình không thay cho role hoặc chính sách phân quyền đối với từng tài nguyên. Nó xác định tập entry mà provider xem xét trong phạm vi tích hợp.

Không nối trực tiếp giá trị người dùng vào filter tự viết. Cú pháp escape của LDAP filter khác với escape DN; các ký tự đặc biệt phải được xử lý đúng ngữ cảnh. [RFC 4515: LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html).

## 6. Chọn Edit Mode và Import Users ngay từ đầu

### 6.1. Edit Mode quyết định đường ghi

| Chế độ | Ý nghĩa thiết kế | Điều cần kiểm tra |
|---|---|---|
| `READ_ONLY` | Không cho sửa dữ liệu/credential được quản lý theo chế độ đọc của LDAP provider | Giao diện cập nhật hồ sơ hoặc mật khẩu không được tạo kỳ vọng sai |
| `WRITABLE` | Các thay đổi được hỗ trợ có thể ghi về LDAP | Quyền ghi, schema, chính sách mật khẩu và khả năng hoàn tác |
| `UNSYNCED` | Các thay đổi có thể được giữ ở local thay vì ghi về directory theo cấu hình | Nguồn dữ liệu tách nhau và hành vi credential local |

Trong triển khai mới, một cấu hình đọc trước thường giúp kiểm tra schema, phạm vi và xác thực trước khi thêm quyền ghi. Nếu yêu cầu sản phẩm cần ghi ngay, vẫn phải có môi trường và dữ liệu thử đủ để kiểm tra tác động.

Không coi `UNSYNCED` là lựa chọn chỉ ảnh hưởng tên hiển thị. Nó có thể thay đổi nơi quản lý dữ liệu và credential, vì vậy cần chính sách riêng thay vì vô tình tạo thêm đường xác thực cục bộ.

Keycloak tạo mapper ban đầu dựa trên vendor, edit mode và import setting. Đổi chế độ sau đó không tự bảo đảm mọi mapper cũ được chuyển sang ý nghĩa mới. [Edit mode và mapper của LDAP provider](https://www.keycloak.org/docs/latest/server_admin/#_ldap).

### 6.2. Import Users không phải sao chép mật khẩu

Import có thể tạo biểu diễn người dùng và liên kết trong kho local để Keycloak sử dụng các khả năng phù hợp. Trong mô hình xác thực mật khẩu bằng directory, việc import hồ sơ không có nghĩa Keycloak đã tải toàn bộ password hash về để đăng nhập ngoại tuyến.

Cần xem riêng các lựa chọn tạo hoặc thay credential local, đặc biệt khi dùng chế độ không đồng bộ. Không kết luận mọi tài khoản federation luôn có cùng hành vi chỉ từ một toggle import.

Khi tắt import, khả năng lưu thuộc tính không có trong LDAP và một số chức năng dựa vào dữ liệu local bị giới hạn theo provider và phiên bản. Kiểm tra yêu cầu thực tế của profile, required actions và credential thay vì coi đây chỉ là lựa chọn tiết kiệm dung lượng.

### 6.3. Sync Registrations là một quyết định riêng

Cho phép tạo người dùng tại Keycloak và ghi về LDAP là chức năng khác với cho phép sửa hồ sơ người dùng đã tồn tại. Cần biết entry mới sẽ được tạo ở nhánh nào, có thuộc tính bắt buộc nào và tài khoản bind có quyền gì.

Không bật Sync Registrations để làm nút đăng ký hiển thị đúng mà chưa có quy trình quản trị người dùng trong directory. Với AD doanh nghiệp, việc cấp tài khoản thường gắn với hệ thống nhân sự và quy trình ngoài Keycloak.

## 7. Kiểm tra theo lớp, không chỉ bấm Test Connection

### 7.1. Kết nối

Dùng **Test connection** như một tín hiệu chẩn đoán ban đầu theo khả năng của phiên bản. Không coi kết quả đó là bằng chứng đã kiểm tra toàn bộ TLS, quyền đọc, search filter và mật khẩu người dùng.

Nếu thất bại, kiểm tra từ đúng đường mạng của Keycloak: DNS, port, firewall, giao thức và endpoint. Một LDAP host truy cập được từ máy quản trị chưa chắc truy cập được từ container hoặc node chạy Keycloak.

### 7.2. Bind dịch vụ

Dùng **Test authentication** để kiểm tra cấu hình bind theo chức năng của phiên bản đang dùng. Khi thay đổi URL hoặc secret, bảo đảm trạng thái cấu hình được lưu và thử đúng theo giao diện của bản triển khai.

Bind dịch vụ thành công vẫn chưa chứng minh tài khoản dịch vụ đọc được đúng Users DN và mọi thuộc tính cần thiết. Cần tiếp tục tìm một tập người dùng kiểm thử đã biết.

### 7.3. Tìm người dùng và mapper

Kiểm tra một số tài khoản đại diện:

- Người dùng nằm trực tiếp trong Users DN.
- Người dùng trong OU con khi dùng subtree.
- Người ngoài phạm vi filter.
- Người thiếu email hoặc có ký tự quốc tế trong tên.
- Người bị đổi tên hoặc chuyển OU trong phạm vi được thiết kế.

Đối chiếu username, user ID liên kết, tên, email và dữ liệu cần thiết. Không tự gộp tài khoản local với tài khoản LDAP chỉ vì email trùng.

### 7.4. Đăng nhập bằng tài khoản người dùng

Thử đăng nhập đúng và sai mật khẩu qua một client thử nghiệm OIDC hoặc SAML. Kiểm tra cả trạng thái tài khoản tại directory và các bước MFA/required action của Keycloak nếu có.

Một lần bind dịch vụ thành công không thay thế ca này. Đồng thời, một lần đăng nhập thành công cũng chưa kiểm tra việc khóa tài khoản hoặc đổi mật khẩu tại directory.

### 7.5. Chỉ kiểm tra ghi khi được thiết kế cho phép

Với `WRITABLE`, dùng tài khoản thử để kiểm tra thay đổi từng thuộc tính và mật khẩu. Xác nhận dữ liệu tại directory sau thao tác, không chỉ nhìn màn hình Keycloak báo thành công.

Với AD, thay đổi mật khẩu và cập nhật thuộc tính có thể chịu quyền và chính sách khác nhau. Cần cấp đúng quyền được ủy nhiệm và dùng kết nối an toàn, không mở rộng tài khoản bind thành quản trị domain.

## 8. Đồng bộ, cache và vòng đời tài khoản

Đồng bộ toàn bộ hoặc đồng bộ thay đổi giúp cập nhật biểu diễn local theo cơ chế được hỗ trợ. Chúng không tự giải quyết mọi thay đổi group, xóa tài khoản hoặc thu hồi phiên theo cùng một thời hạn.

Trước khi đồng bộ diện rộng:

1. Xác minh Users DN, search scope và filter bằng tập nhỏ.
2. Kiểm tra key định danh ổn định và xung đột username/email.
3. Hiểu mapper đang đọc/ghi từ đâu.
4. Kiểm tra khả năng phân trang, giới hạn server và tải dự kiến.
5. Đánh giá cách xử lý người dùng không còn tìm thấy.
6. Có phương án đối chiếu số lượng và dữ liệu sau đồng bộ.

Đặc biệt thận trọng với tùy chọn xóa hoặc vô hiệu hóa người dùng không còn hợp lệ. Một Users DN gõ sai hoặc quyền đọc bị thay đổi có thể khiến nhiều tài khoản trông như biến mất dù directory vẫn còn dữ liệu.

Cache có thể làm việc kiểm thử thay đổi trạng thái cho kết quả khác nhau giữa các lần. Khi khóa hoặc xóa người dùng tại directory, đo thời điểm Keycloak và ứng dụng phản ánh thay đổi theo cấu hình, gồm cả phiên và token đã cấp.

Không mặc định tắt tài khoản tại AD sẽ ngay lập tức vô hiệu mọi access token đã được Keycloak ký. Nếu có yêu cầu thu hồi trong thời gian ngắn, cần thiết kế và kiểm thử quản trị phiên, vòng đời token và điểm thực thi API tương ứng.

## 9. Các lưu ý riêng khi kết nối Active Directory

### 9.1. Tên đăng nhập và nhiều domain

`sAMAccountName`, UPN và email có mục đích khác nhau. Không mặc định `linh`, `linh@corp.example` và địa chỉ email là các giá trị luôn tương đương.

Nếu kết nối nhiều domain hoặc nhiều provider, xác định trước cách xử lý trùng username. Priority tìm kiếm không nên trở thành cách ngẫu nhiên chọn tài khoản của người này thay cho người khác.

Không thêm domain controller của một directory độc lập làm “máy dự phòng” của provider khác chỉ vì nó có các username giống nhau. Định danh entry và chính sách có thể hoàn toàn khác.

### 9.2. Trạng thái tài khoản cần được kiểm thử

AD có các trạng thái như vô hiệu hóa, khóa, hết hạn mật khẩu hoặc yêu cầu đổi mật khẩu. Cần xem provider, mapper và authentication flow đang xử lý từng trường hợp thế nào.

Không suy ra chỉ cần map một cờ `enabled` là đã bao phủ toàn bộ vòng đời tài khoản. Cũng không sao chép một mã lỗi từ log rồi hiển thị trực tiếp mọi chi tiết directory cho người dùng công khai.

### 9.3. Group không tự là quyền ứng dụng

Group AD có thể phục vụ phân phối thư, cấu trúc tổ chức hoặc cấp quyền trong một hệ thống khác. Nếu dùng group mapper để đưa dữ liệu vào Keycloak, cần chọn phạm vi, quy tắc membership và tên đích.

Chỉ ánh xạ những group có hợp đồng phân quyền rõ ràng. Không biến mọi tên group thành realm role và không để một group của người dùng thông thường cấp quyền quản trị nền tảng.

### 9.4. Kerberos là một thiết kế bổ sung

Kết nối LDAP tới AD không tự tạo đăng nhập liền mạch từ phiên Windows. Nếu cần Kerberos/SPNEGO, phải có cấu hình, danh tính dịch vụ, môi trường client và bài kiểm thử riêng.

Không bật một tùy chọn Kerberos chỉ để xử lý lỗi bind LDAP mà chưa xác định cơ chế xác thực mong muốn.

## 10. Tính sẵn sàng cao và xử lý lỗi

Nếu phiên bản và thiết kế dùng nhiều URL LDAP để failover, các endpoint phải là replica của cùng directory và giữ nhất quán định danh entry. Không dùng các bản dữ liệu độc lập có UUID khác nhau làm đường dự phòng cho cùng tập người dùng.

Cần kiểm tra cả kết nối mới và kết nối đã tồn tại khi một server bị dừng. Một cơ chế failover ở lúc tạo kết nối không bảo đảm thao tác đang thực hiện sẽ tự chuyển và thành công.

Các nhóm lỗi thường gặp:

| Dấu hiệu | Nguyên nhân cần kiểm tra |
|---|---|
| Không kết nối được | DNS, port, firewall, timeout, host hoặc giao thức sai |
| TLS thất bại | Hostname, chứng thư, CA, trust hoặc cấu hình StartTLS/LDAPS |
| Bind dịch vụ thất bại | DN, secret, trạng thái tài khoản dịch vụ, chính sách LDAP |
| Bind được nhưng không thấy user | Users DN, scope, filter, object class hoặc quyền đọc |
| Tìm thấy user nhưng đăng nhập thất bại | Credential, trạng thái account, thuộc tính username và cơ chế xác thực |
| Đồng bộ thiếu hoặc chậm | Phân trang, giới hạn server, filter, tải và quyền đọc |
| Lúc được lúc không | Node, replica, cache, nguồn secret hoặc đường mạng khác nhau |
| Hồ sơ không sửa được | Edit mode, mapper, quyền ghi và schema |
| User đổi tên thành tài khoản mới ngoài ý muốn | UUID mapping hoặc quy tắc nhận diện sai |

Không khắc phục outage bằng cách bỏ TLS, mở anonymous bind rộng hơn hoặc tạo local password hàng loạt. Cơ chế dự phòng và tài khoản quản trị khẩn cấp cần được chuẩn bị, kiểm soát và thử trước.

Khi ghi log, tránh password, bind credential và dữ liệu directory vượt nhu cầu. Thông tin tìm kiếm hoặc DN có thể chứa dữ liệu cá nhân; giới hạn quyền xem và thời hạn lưu theo thiết kế vận hành.

## 11. Bộ ca kiểm thử trước khi mở rộng phạm vi

| Ca thử | Điều cần xác minh |
|---|---|
| Người dùng hợp lệ trong đúng nhánh | Được tìm và đăng nhập đúng tài khoản |
| Người ngoài filter hoặc OU | Không tự lọt vào tập federation đã thiết kế |
| Sai mật khẩu | Không đăng nhập và không thay đổi trạng thái tài khoản ngoài chính sách |
| Bind account hết hạn/đổi secret | Lỗi có thể chẩn đoán; khôi phục đúng trên các node |
| Chứng thư không hợp lệ | Kết nối bị từ chối, không tự hạ bảo mật |
| Email thiếu hoặc username có ký tự đặc biệt | Không gây ánh xạ sai hoặc lỗi filter không kiểm soát |
| Trùng email/username với local hoặc provider khác | Không gộp hoặc chọn nhầm tài khoản |
| Đổi tên hoặc chuyển OU | Giữ đúng quan hệ định danh trong phạm vi được hỗ trợ |
| Khóa/vô hiệu/xóa người dùng | Hành vi đăng nhập, cache và phiên đúng thời hạn yêu cầu |
| READ_ONLY | Không ghi dữ liệu LDAP ngoài thiết kế |
| WRITABLE khi có sử dụng | Chỉ thuộc tính và thao tác được cấp quyền mới được ghi |
| Đồng bộ diện rộng | Số lượng, phân trang và trạng thái thiếu người dùng được đối chiếu |
| Một replica hoặc node gặp lỗi | Failover không đổi danh tính hoặc tạo tài khoản trùng |
| Group thay đổi | Quyền được cập nhật theo cơ chế và thời hạn đã thống nhất |

Không chỉ xác minh “có token”. Đối chiếu subject, hồ sơ, quyền và tài khoản nội bộ của người đăng nhập. Đối với tác động tới directory, kiểm tra dữ liệu ở nguồn có thẩm quyền.

Bài thực hành là xây một provider chỉ đọc cho một nhánh nhỏ của LDAP/AD, kiểm tra một tài khoản hợp lệ, một tài khoản ngoài phạm vi và một tài khoản bị vô hiệu. Tiếp theo, lập bảng nguồn dữ liệu cho từng thuộc tính và mô tả điều gì xảy ra khi directory tạm mất kết nối. Chỉ mở rộng tới toàn bộ người dùng khi đã giải thích được cả đường đăng nhập thành công lẫn cách xử lý sai định danh, lỗi kết nối và thay đổi vòng đời tài khoản.