# LDAP lỗi, đồng bộ chậm hoặc mapper không đúng

## 1. Mục tiêu và phạm vi

Keycloak có thể liên kết LDAP hoặc Active Directory để sử dụng danh tính đã có của tổ chức, đồng thời cung cấp đăng nhập tập trung cho các ứng dụng. Khi tích hợp gặp sự cố, biểu hiện bên ngoài có thể giống nhau: người dùng không đăng nhập được, thuộc tính bị cũ, nhóm bị thiếu hoặc lần đồng bộ kéo dài. Tuy nhiên, nguyên nhân có thể nằm ở mạng, TLS, tài khoản bind, phạm vi tìm kiếm, mapper, bộ nhớ đệm hoặc chính token mà ứng dụng đang giữ.

Bài học hướng dẫn chẩn đoán theo từng lớp và dựa vào dữ liệu thực tế. Ví dụ dùng LDAP với cấu trúc gần OpenLDAP; khi áp dụng Active Directory phải đối chiếu schema, chính sách bảo mật và thuộc tính tương ứng của AD. Nội dung áp dụng cho hệ thống Keycloak nói chung, không phụ thuộc ngôn ngữ hay framework của ứng dụng.

Sau bài học, người học có thể:

- Phân biệt lỗi kết nối, bind, search, xác thực mật khẩu, đồng bộ và ánh xạ dữ liệu.
- Đọc cấu hình federation theo đúng Users DN, filter, định danh và chế độ lưu/chỉnh sửa.
- Kiểm tra một user và một group trước khi chạy đồng bộ diện rộng.
- Đo nguyên nhân đồng bộ chậm thay vì chỉ tăng timeout hoặc tài nguyên.
- Xác minh dữ liệu từ LDAP qua Keycloak tới token và quyền tại ứng dụng.

Tên tùy chọn và khả năng của provider có thể thay đổi theo phiên bản. Dùng tài liệu tương ứng với Keycloak và directory đang chạy; ghi lại phiên bản, vendor, mapper và cấu hình hiệu lực khi lập hồ sơ sự cố.

## 2. Tách các bước của tích hợp

```mermaid
flowchart LR
    N[DNS và đường mạng] --> T[TLS hoặc StartTLS]
    T --> B[Bind bằng tài khoản dịch vụ]
    B --> Q[Search theo base DN, scope và filter]
    Q --> U[Nhận diện và liên kết user]
    U --> M[LDAP mapper]
    M --> K[Mô hình user, group, role của Keycloak]
    K --> P[Protocol mapper và client scope]
    P --> J[Token hoặc assertion mới]
    J --> A[Kiểm tra quyền tại ứng dụng]
```

Xác thực mật khẩu người dùng là một nhánh riêng liên quan đến directory. Tài khoản dịch vụ bind được không tự chứng minh mật khẩu của user hợp lệ; đồng bộ user thành công không chứng minh mọi user đăng nhập được.

| Lớp | Câu hỏi cần trả lời | Ví dụ lỗi |
| --- | --- | --- |
| Mạng/TLS | Keycloak có kết nối bảo mật tới đúng máy chủ không? | DNS sai, firewall, certificate không được tin cậy |
| Bind | Danh tính dùng để truy vấn có xác thực được không? | Bind DN hoặc mật khẩu sai, tài khoản dịch vụ bị khóa |
| Search | Tài khoản đó có tìm thấy đúng entry không? | Sai Users DN, filter loại user, thiếu quyền đọc |
| Nhận diện | Entry tương ứng với user Keycloak nào? | Trùng username, sai thuộc tính ID, liên kết nhầm provider |
| LDAP mapper | Thuộc tính và membership được đọc/ghi ra sao? | `mail` không ánh xạ đúng, member DN bị hiểu như username |
| Đồng bộ/cache | Khi nào thay đổi được nhìn thấy? | Lịch sync chưa chạy, cache cũ, sync thất bại từng phần |
| Token | Dữ liệu đã có trong user có được phát hành không? | Thiếu protocol mapper, client scope chưa áp dụng |
| Ứng dụng | Claim đã phát hành được dùng như thế nào? | Ứng dụng giữ token cũ hoặc kiểm tra sai role |

Không nhảy thẳng từ “claim thiếu” sang sửa LDAP filter. Trước hết xác định dữ liệu còn đúng tới lớp nào.

## 3. Hiểu nguồn dữ liệu và các chế độ

### 3.1. Import Users không phải sao lưu toàn bộ danh tính

Import Users cho phép Keycloak lưu một biểu diễn user từ LDAP trong cơ sở dữ liệu cục bộ. User có thể được nhập khi truy vấn/đăng nhập hoặc thông qua đồng bộ theo cấu hình. Việc import không sao chép mật khẩu LDAP sang Keycloak. [Storage và synchronization của LDAP provider](https://www.keycloak.org/docs/latest/server_admin/index.html#_ldap)

Không suy rằng đã nhìn thấy user trong Admin Console nghĩa là LDAP không còn cần thiết. Đường đọc và xác thực có thể vẫn gọi LDAP; cache, mappers và các chế độ credentials ảnh hưởng hành vi thực tế.

Trong một hệ thống có mật khẩu cục bộ hoặc chế độ chỉnh sửa cho phép lưu thay đổi cục bộ, cần xác định credentials nào đang được dùng. Không dùng việc một user còn đăng nhập được sau khi directory gặp lỗi để kết luận mọi mật khẩu đã được import.

### 3.2. Edit Mode và nguồn có thẩm quyền

| Chế độ | Ý nghĩa cần xét khi chẩn đoán |
| --- | --- |
| Read only, thường hiển thị `READ_ONLY` hoặc tên tương ứng theo phiên bản | Các thuộc tính được ánh xạ không được sửa như dữ liệu cục bộ tự do |
| `WRITABLE` | Có thể ghi các thay đổi được hỗ trợ về LDAP nếu quyền và schema cho phép |
| `UNSYNCED` | Những thay đổi có thể được giữ cục bộ theo thiết kế; không giả định chúng sẽ tự được đẩy về LDAP |

Provider và mapper phải được đọc cùng nhau. Khi đổi Edit Mode hoặc Import Users sau khi tạo provider, không giả định các mapper sẵn có tự thay đổi để phù hợp. Tài liệu Keycloak nhấn mạnh mappers ban đầu phụ thuộc cấu hình lúc tạo. [Edit mode và cấu hình mapper ban đầu](https://www.keycloak.org/docs/latest/server_admin/index.html#_ldap)

Trước khi sửa, ghi rõ nguồn có thẩm quyền cho từng trường:

```text
username           -> LDAP
email              -> LDAP
department         -> LDAP
thuộc tính ứng dụng -> Keycloak hoặc hệ thống khác theo thiết kế
membership         -> LDAP mapper đã được chọn
role nghiệp vụ     -> quy tắc ánh xạ và quản trị của tổ chức
```

Nếu hai hệ thống đều được phép ghi cùng một trường mà chưa có quy tắc giải quyết xung đột, “giá trị tự đổi lại” có thể là hệ quả của thiết kế nguồn dữ liệu chứ không phải lỗi ngẫu nhiên.

## 4. Tạo một bộ dữ liệu đối chiếu nhỏ

Giả sử directory mẫu có:

```text
dc=example,dc=com
├── ou=people
│   ├── uid=alice
│   └── uid=bob
└── ou=groups
    └── cn=support
```

Một kết quả đọc user rút gọn:

```ldif
dn: uid=alice,ou=people,dc=example,dc=com
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
givenName: Alice
mail: alice@example.com
departmentNumber: support
employeeType: active
```

Group mẫu:

```ldif
dn: cn=support,ou=groups,dc=example,dc=com
objectClass: groupOfNames
cn: support
member: uid=alice,ou=people,dc=example,dc=com
```

Đây là dữ liệu minh họa để đọc kết quả, không phải yêu cầu import vào production. Định danh ổn định do directory cung cấp, ví dụ `entryUUID` hoặc thuộc tính tương ứng của vendor, cũng cần được kiểm tra khi đối chiếu liên kết user.

Bảng cấu hình mong đợi của provider:

| Thuộc tính | Giá trị mẫu |
| --- | --- |
| Connection URL | `ldaps://ldap.example.com:636` |
| Users DN | `ou=people,dc=example,dc=com` |
| Username LDAP attribute | `uid` |
| User object classes | Phù hợp schema `inetOrgPerson` của ví dụ |
| Filter bổ sung | `(employeeType=active)` nếu đó là chính sách chủ định |
| Bind DN | Tài khoản dịch vụ có quyền đọc trong phạm vi được giao |
| Group branch | `ou=groups,dc=example,dc=com` |
| Membership attribute | `member`, với giá trị là DN trong ví dụ |

Không dùng các giá trị này làm mặc định cho Active Directory. AD có schema và các lựa chọn username/định danh riêng; cần kiểm tra điều tổ chức thực sự dùng, chẳng hạn đăng nhập bằng tên ngắn hay tên dạng UPN.

## 5. Chẩn đoán mạng, TLS và bind

### 5.1. Kiểm tra từ môi trường gần Keycloak nhất

Một lệnh thành công trên laptop không chứng minh container hoặc node Keycloak có cùng DNS, network policy, truststore và tuyến mạng. Khi được phép, kiểm tra từ môi trường chẩn đoán có đường mạng tương đương; đối chiếu các node nếu chỉ một phần request lỗi.

Theo dõi từng mốc:

```text
Phân giải DNS
    -> mở kết nối tới host:port
        -> thiết lập TLS nếu được dùng
            -> bind
                -> search
```

Ping hoặc kết nối TCP chỉ kiểm tra một phần chuỗi. Directory có thể nhận kết nối nhưng từ chối TLS hoặc bind sau đó.

### 5.2. Phân biệt LDAPS và StartTLS

LDAPS bắt đầu phiên TLS ngay khi kết nối; StartTLS nâng cấp một kết nối LDAP sang TLS bằng thao tác giao thức. Chọn URL, port và tùy chọn nhất quán với directory. Không kết hợp tùy ý chế độ TLS chỉ vì thấy cả hai tùy chọn trong giao diện.

Kiểm tra tên máy trong certificate, chuỗi CA, hạn certificate và chính sách tin cậy. TLS của URL đăng nhập Keycloak phục vụ trình duyệt khác với TLS outbound từ Keycloak tới LDAP. [TLS trong OpenLDAP](https://www.openldap.org/doc/admin26/tls.html)

Với CA nội bộ, cấu hình certificate được tin cậy theo hướng dẫn Keycloak phiên bản đang chạy. Không bỏ xác minh certificate để biến một lỗi trust thành kết nối “thành công”. [Cấu hình trusted certificates của Keycloak](https://www.keycloak.org/server/keycloak-truststore)

Lỗi chỉ xảy ra sau khi xoay certificate thường cần đối chiếu CA chain được directory gửi, trust ở từng node và thời điểm cấu hình mới được nạp. Không mặc định mật khẩu bind đã sai chỉ vì tích hợp vừa ngừng hoạt động.

### 5.3. Bind thành công vẫn chưa đủ

Phân biệt:

- **Kết nối được:** transport hoạt động tới mức công cụ kiểm tra xác nhận.
- **Tài khoản dịch vụ bind được:** credentials dùng để truy vấn được chấp nhận.
- **Tìm được user:** base DN, scope, filter và quyền đọc phù hợp.
- **User đăng nhập được:** đường xác thực của người dùng và các chính sách liên quan đạt yêu cầu.

Nếu dùng nút Test connection/Test authentication trong Admin Console, đọc đúng phạm vi của từng kiểm tra ở phiên bản đang dùng. Không coi chúng là bài kiểm thử đầy đủ của tất cả mappers và user.

Bind DN của tài khoản dịch vụ có thể đúng cú pháp nhưng không có quyền đọc những nhánh hoặc thuộc tính cần thiết. Tài khoản đó cũng có thể bị hết hạn, khóa hoặc thay mật khẩu mà secret reference của Keycloak chưa được cập nhật.

## 6. Đọc mã lỗi LDAP theo đúng thao tác

| Mã LDAP điển hình | Ý nghĩa giao thức | Hướng điều tra |
| --- | --- | --- |
| `49 invalidCredentials` | Credentials bị từ chối | Bind nào đang thất bại: tài khoản dịch vụ hay user? |
| `50 insufficientAccessRights` | Không đủ quyền cho thao tác | Quyền search/read/write trên đúng entry và attribute |
| `32 noSuchObject` | Đối tượng không tồn tại trong thao tác | Base DN, DN entry và việc di chuyển/xóa |
| `34 invalidDNSyntax` | DN không đúng cú pháp | Cách dựng hoặc escape DN |
| `3 timeLimitExceeded` | Vượt giới hạn thời gian tìm kiếm | Filter, index, tải và giới hạn directory |
| `4 sizeLimitExceeded` | Vượt giới hạn số kết quả | Phạm vi search, pagination và chính sách server |
| `51 busy` hoặc `52 unavailable` | Directory không phục vụ được theo điều kiện hiện tại | Sức khỏe server, tải, bảo trì và failover |

Các mã trên được định nghĩa trong LDAP; diagnostic message là dữ liệu phụ thuộc server và không có định dạng chung bắt buộc. Một vendor có thể trả thêm thông tin về tài khoản hoặc chính sách. Đọc tài liệu và log directory tương ứng trước khi kết luận từ một chuỗi lỗi ngắn. [LDAP result codes, RFC 4511](https://www.rfc-editor.org/rfc/rfc4511.html)

Không thử đăng nhập lặp vô hạn với credentials sai. Điều đó có thể khóa tài khoản dịch vụ hoặc user và làm thêm một nguyên nhân lỗi vào sự cố ban đầu.

## 7. Không tìm thấy user: kiểm tra search trước mapper

### 7.1. Tái hiện một truy vấn hẹp

Ví dụ lệnh đọc bằng công cụ `ldapsearch` trong môi trường đã được cấu hình tin cậy CA:

```bash
ldapsearch -x \
  -H 'ldaps://ldap.example.com:636' \
  -D 'cn=keycloak-reader,ou=services,dc=example,dc=com' \
  -W \
  -b 'ou=people,dc=example,dc=com' \
  -s sub \
  '(&(objectClass=inetOrgPerson)(uid=alice)(employeeType=active))' \
  dn uid cn sn givenName mail departmentNumber entryUUID modifyTimestamp
```

Lệnh chỉ minh họa cách đối chiếu tham số đọc. `-W` yêu cầu nhập mật khẩu tương tác, tránh ghi mật khẩu trực tiếp trong command. Không yêu cầu trả thuộc tính mật khẩu. Việc công cụ LDAP dùng CA đúng không tự cấu hình truststore của Keycloak.

Kỳ vọng là tìm đúng entry của Alice, không có entry trùng trong phạm vi tìm kiếm. Với vendor khác, thay schema, thuộc tính định danh và thuộc tính theo dõi thay đổi bằng giá trị được hỗ trợ.

### 7.2. Đối chiếu bốn thành phần

1. **Base DN:** user có nằm dưới Users DN đã cấu hình không?
2. **Search scope:** chỉ một cấp hay cả subtree phù hợp với cây thư mục?
3. **Filter hiệu lực:** kết hợp object classes, username lookup và filter bổ sung có loại user không?
4. **Quyền đọc:** tài khoản bind có nhìn thấy entry và các attribute cần thiết không?

Ví dụ Alice đã chuyển sang `ou=contractors`, nhưng provider chỉ tìm dưới `ou=people`. Đây là vấn đề phạm vi tìm kiếm; sửa mapper email không làm user xuất hiện trở lại.

Một filter `(employeeType=active)` cũng có thể chủ động loại user mới vì quy trình nhân sự chưa điền thuộc tính. Cần quyết định đó là lỗi dữ liệu nguồn hay filter chưa phù hợp chính sách, thay vì xóa filter mà chưa đánh giá phạm vi user được đưa vào realm.

### 7.3. Filter và DN có quy tắc escape khác nhau

LDAP search filter có cú pháp riêng; các ký tự đặc biệt trong giá trị cần được escape theo quy tắc filter. DN cũng có cú pháp và quy tắc riêng. Không nối username từ dữ liệu ngoài trực tiếp vào filter hoặc dùng một hàm escape DN để thay hàm escape filter. [LDAP filter string, RFC 4515](https://www.rfc-editor.org/rfc/rfc4515.html)

Nếu user có dấu, khoảng trắng hoặc ký tự đặc biệt, kiểm tra dữ liệu nhận vào và truy vấn thực tế. Không đổi tên hàng loạt user để né một lỗi encode hoặc dựng filter.

### 7.4. User trùng và liên kết provider

Kiểm tra user cục bộ hoặc user từ provider khác có cùng username/email hay không. Xác định đối tượng thực sự được tìm thấy và provider liên kết với nó; không chỉ so tên trên màn hình.

Đừng giả định một provider lỗi sẽ tự chuyển sang provider khác như cơ chế dự phòng cho cùng danh tính. Việc nhiều directory có tên user trùng có thể dẫn tới kết quả không đúng kỳ vọng. Thiết kế thứ tự tìm kiếm và ranh giới danh tính phải rõ ràng.

Đặc biệt, không sửa thuộc tính định danh ổn định hoặc xóa rồi nhập lại hàng loạt user chỉ để “làm mới” dữ liệu. Các user Keycloak có thể đang gắn với role, group, phiên và dữ liệu ứng dụng; thay đổi liên kết cần kế hoạch và kiểm thử riêng.

## 8. Chẩn đoán mapper không đúng

### 8.1. Phân biệt LDAP mapper và protocol mapper

```text
LDAP attribute
    -> LDAP mapper
        -> thuộc tính/membership trong mô hình Keycloak
            -> protocol mapper + client scope
                -> claim trong token hoặc attribute trong SAML assertion
```

Nếu `departmentNumber` đã có trong LDAP nhưng user Keycloak chưa có `department`, xem LDAP mapper. Nếu `department` đã đúng trong user nhưng token mới không có claim, xem protocol mapper và client scope. Hai loại mapper giải quyết hai chặng khác nhau.

### 8.2. Lập bảng ánh xạ rõ ràng

| Dữ liệu LDAP mẫu | Đích Keycloak dự kiến | Điều cần kiểm tra |
| --- | --- | --- |
| `uid` | Username | Tính duy nhất, chuẩn hóa và thuộc tính lookup |
| `mail` | Email | Có dữ liệu, đúng kiểu, có nhiều giá trị hay không |
| `givenName` | First name | Mapper đọc đúng attribute |
| `sn` | Last name | Không nhầm với `cn` đầy đủ |
| `departmentNumber` | Thuộc tính `department` | Tên đích và nguồn có thẩm quyền |
| Group `member` | Group membership | Giá trị DN và chiến lược lấy membership |

Đây là hợp đồng của dữ liệu mẫu, không phải ánh xạ tự động bắt buộc. Kiểm tra mappers đang tồn tại, không chỉ mappers dự kiến được tạo.

Với một mapper thuộc tính, kiểm tra tối thiểu:

- Tên LDAP attribute và tên thuộc tính đích có chính xác không?
- Attribute có tồn tại và tài khoản bind có quyền đọc không?
- Cách xử lý giá trị thiếu, nhiều giá trị hoặc kiểu dữ liệu có phù hợp không?
- Mapper đọc trực tiếp LDAP hay dùng giá trị đã lưu, và khi nào cập nhật?
- Có mapper khác cùng ghi vào thuộc tính đích không?
- Quy tắc read-only/write và chế độ provider có thống nhất không?

Không coi một giá trị cũ trong cơ sở dữ liệu cục bộ là bằng chứng mapper hiện tại vẫn đúng. Nó có thể được tạo từ lần import trước khi đổi cấu hình.

### 8.3. Group membership dễ sai vì schema

Group mẫu dùng:

```text
member = uid=alice,ou=people,dc=example,dc=com
```

Giá trị là DN, không phải chuỗi username `alice`. Nếu mapper hiểu membership như username hoặc tìm ở nhánh group khác, kết quả sẽ thiếu thành viên dù LDAP có dữ liệu.

Các điểm cần đối chiếu:

| Thành phần | Câu hỏi |
| --- | --- |
| Groups DN | Group có nằm trong nhánh đang tìm không? |
| Object class của group | Có khớp schema thật không? |
| Group name attribute | Tên Keycloak được lấy từ attribute nào? |
| Membership attribute | Dữ liệu nằm ở group như `member`, hay dùng cơ chế khác? |
| Loại giá trị membership | DN, username hay kiểu do vendor quy định? |
| Group lồng nhau | Hệ thống cần direct membership hay cả quan hệ kế thừa? |
| Chế độ mapper | Membership được đọc trực tiếp, import hoặc quản lý theo chế độ nào? |

Không coi `memberOf` là luôn có ở mọi LDAP server. Đó có thể là thuộc tính được tạo bởi cấu hình/vendor, và cách xử lý nhóm lồng nhau cũng khác. Dùng một user trực tiếp trong một group nhỏ để kiểm tra trước khi thử group nhiều tầng.

### 8.4. Quyền bị thiếu hoặc thừa

Group mapper, role mapper và protocol mapper không phải cùng một bước. User có group trong Keycloak chưa chắc token sẽ có claim group; group có tên đúng chưa chắc đã mang role nghiệp vụ mong đợi.

Ngược lại, một hardcoded mapper hoặc role gán cục bộ có thể làm user vẫn có quyền dù membership LDAP đã đổi. Kiểm tra tất cả nguồn role hiệu lực, kể cả group kế thừa và composite role, trước khi kết luận LDAP đã cấp quyền sai.

Với dữ liệu mới, lấy token/assertion mới để kiểm chứng. Token cũ không tự thay đổi nội dung khi mapper hoặc membership được sửa.

## 9. Đồng bộ chậm: phân biệt độ trễ và thời gian chạy

Hai câu hỏi khác nhau:

```text
Thay đổi LDAP mất bao lâu mới được ứng dụng nhìn thấy?
Một lần chạy synchronization mất bao lâu để hoàn tất?
```

Một job chạy nhanh nhưng chỉ chạy mỗi giờ vẫn có độ trễ lớn. Một job được gọi thường xuyên nhưng chạy lâu hơn chu kỳ cũng không tạo ra dữ liệu gần thời gian thực.

Có thể mô hình hóa độ trễ quan sát:

```text
Độ trễ tới ứng dụng
≈ chờ lịch sync hoặc lần đọc phù hợp
+ thời gian truy vấn và xử lý
+ độ trễ cache
+ thời gian tới lần phát hành token/assertion mới
+ cache của ứng dụng nếu có
```

Công thức dùng để phân tích, không phải bảo đảm của Keycloak. Từng mapper và chế độ có thể đọc dữ liệu ở thời điểm khác nhau.

### 9.1. Full sync và changed-users sync

Full sync xét toàn bộ user thuộc phạm vi đã cấu hình. Changed-users sync chỉ xử lý tập user được cơ chế phát hiện thay đổi xác định. Không coi changed sync như một sự kiện thay đổi thời gian thực cho mọi quan hệ và mọi kiểu dữ liệu.

Cần xác định:

- Thuộc tính hoặc cơ chế directory nào được dùng để phát hiện user thay đổi?
- Tài khoản bind có đọc được dữ liệu đó không?
- Directory replica mà Keycloak đọc đã nhận thay đổi chưa?
- Một thay đổi chỉ ở group có làm user được chọn vào tập changed-users hay không?
- Lần sync trước thành công toàn bộ hay có lỗi một phần?

Ví dụ sửa `member` trên group không nhất thiết làm thuộc tính thời gian sửa của user thay đổi theo cách job chọn user đang chờ. Khi membership không cập nhật, cần kiểm tra cơ chế và thao tác đồng bộ của mapper group, không chỉ lặp lại changed-users sync.

Không suy full sync sẽ tự giải quyết mọi trường hợp xóa, di chuyển, unlink hoặc thu hồi membership. Đọc đúng hành vi của provider/mapper và các tùy chọn xử lý dữ liệu không còn tồn tại, rồi kiểm thử bằng user mẫu trước.

### 9.2. Đo thời gian theo từng phần

| Phần cần đo | Dấu hiệu có thể quan sát |
| --- | --- |
| Kết nối/TLS/bind | Tốn nhiều thời gian trước truy vấn đầu tiên |
| Search user | Filter trả chậm, directory quét nhiều entry |
| Search membership | User ít group nhanh, user nhiều group rất chậm |
| Xử lý mapper | Truy vấn tăng theo số user hoặc group |
| Ghi cơ sở dữ liệu Keycloak | Directory nhanh nhưng job vẫn chậm, DB có chờ/khóa |
| Pagination/batch | Dừng ở ngưỡng kết quả hoặc tăng tải theo batch |
| Cạnh tranh tài nguyên | Sync trùng thời điểm tải đăng nhập hoặc backup |

Một bảng trước/sau hữu ích gồm số user xét, số user tạo/cập nhật, số lỗi, tổng thời gian, tốc độ xử lý và ảnh hưởng tới độ trễ đăng nhập. Không chỉ nhìn thông báo “sync hoàn tất”.

## 10. Tối ưu theo nguyên nhân đã đo

### 10.1. Filter, phạm vi và index

Search toàn bộ cây thư mục với điều kiện khó dùng index có thể tốn kém. Thu hẹp base DN và filter theo chính sách đúng; phối hợp nhóm directory để xem truy vấn thực tế có dùng index phù hợp không.

Không thêm index tùy tiện trên hệ thống directory đang vận hành hoặc đổi filter chỉ để số lượng kết quả nhỏ đi. Mỗi tối ưu phải giữ đúng tập danh tính được phép sử dụng realm.

### 10.2. Pagination và batch size

Pagination giúp truy vấn tập kết quả lớn theo từng trang; LDAP có control Simple Paged Results cho mục đích này. Nó không tự bỏ qua mọi giới hạn server hoặc làm một filter chậm trở nên nhanh. [LDAP paged results, RFC 2696](https://www.rfc-editor.org/rfc/rfc2696.html)

Phân biệt kích thước trang kết quả của LDAP với batch xử lý/ghi của công việc đồng bộ nếu phiên bản cung cấp cả hai. Batch lớn hơn có thể tăng bộ nhớ và thời gian giao dịch; batch nhỏ hơn có thể tăng số lượt đi về. Chọn bằng đo đạc trong môi trường đại diện.

### 10.3. Connection pooling và timeout

Tái sử dụng kết nối có thể giảm chi phí mở kết nối và TLS. Tuy nhiên, cần xem giới hạn kết nối của directory, idle timeout của thiết bị mạng và việc kết nối cũ bị đóng. Pooling không sửa được filter hoặc mapper tạo quá nhiều truy vấn.

Phân biệt timeout thiết lập kết nối, timeout đọc và giới hạn thời gian search của directory. Tăng timeout chỉ cho phép chờ lâu hơn; không chứng minh throughput hoặc sức khỏe đã được cải thiện.

Nếu lỗi chỉ xuất hiện sau khoảng idle, đối chiếu thời điểm directory/proxy đóng kết nối và cách client phát hiện kết nối không còn dùng được. Nếu chỉ một node lỗi, xem cấu hình mạng, CA và cấu hình provider ở node đó trước.

### 10.4. Lịch chạy và tải đồng thời

Không chạy nhiều full sync liên tiếp để “thúc” dữ liệu khi job đang gây tải. Đo thời gian một lần chạy, mức cạnh tranh với đăng nhập và cách phiên bản phối hợp lịch sync trong cluster.

Chọn lịch dựa trên yêu cầu độ mới của từng trường. Email hoặc phòng ban có thể có yêu cầu khác với thu hồi quyền nhạy cảm. Nếu yêu cầu thu hồi quyền nhanh hơn chu kỳ sync và vòng đời token, cần một thiết kế bổ sung thay vì giả định LDAP sync đã đáp ứng.

## 11. Đăng nhập được nhưng dữ liệu vẫn cũ

Theo dấu một thay đổi cụ thể, ví dụ đổi `departmentNumber` của Alice từ `support` sang `finance`:

| Điểm kiểm tra | Kỳ vọng |
| --- | --- |
| LDAP replica mà Keycloak đọc | Trả `finance` |
| Truy vấn bằng tài khoản bind của provider | Nhìn thấy attribute và giá trị mới |
| User model của Keycloak sau đường cập nhật phù hợp | Thuộc tính đích là `finance` |
| Token/assertion mới của đúng client | Claim/attribute đích có `finance` |
| Ứng dụng nhận token mới | Áp dụng đúng chính sách theo dữ liệu mới |

Nếu LDAP đã đúng nhưng Keycloak còn cũ, kiểm tra mode, mapper, cache và synchronization. Nếu Keycloak đã đúng nhưng token mới thiếu, kiểm tra protocol mapper/client scope. Nếu token mới đã đúng nhưng ứng dụng vẫn hiển thị cũ, xem cache hoặc phiên ứng dụng.

Không xóa toàn bộ cache hay restart cluster ngay từ đầu. Trước hết ghi lại lớp dữ liệu cũ và thử đường làm mới có phạm vi phù hợp. Cache có thể giải thích độ trễ, nhưng việc xóa cache không sửa một mapper đọc nhầm nguồn.

Khi directory khóa user hoặc xóa membership, người dùng có thể vẫn giữ phiên SSO hoặc token đã phát hành. Đồng bộ dữ liệu và thu hồi phiên/token là các công việc liên quan nhưng khác nhau. Đo hành vi đăng nhập mới, token mới và request dùng token cũ riêng biệt.

## 12. Quy trình xử lý sự cố có kiểm soát

### Bước 1: Chọn một user và một thao tác

Ghi realm, provider, user mẫu, thời điểm, node và thao tác lỗi: login, search, sync, đổi thông tin hay lấy token. Không bắt đầu bằng cách tải cả cây directory về máy.

### Bước 2: Phân loại lớp đầu tiên hỏng

Từ log và truy vấn đọc, xác định đang lỗi transport, bind, search, mapper, sync hay phát hành claim. Một lần sync thất bại do TLS không cần chỉnh mapping email.

### Bước 3: Tái hiện truy vấn tối thiểu

Dùng đúng server, tài khoản bind, base, scope, filter và tập attribute liên quan. Nếu đường đọc độc lập đã chậm hoặc thiếu dữ liệu, xử lý với nhóm directory trước khi tăng tài nguyên Keycloak.

### Bước 4: Đối chiếu provider và mapper

Kiểm tra nguồn có thẩm quyền, Import Users, Edit Mode, định danh ổn định, group schema và những thay đổi gần đây. Nhìn mappers hiện có thay vì giả định chúng đã được tạo lại theo mode mới.

### Bước 5: Thay đổi một nguyên nhân đã có bằng chứng

Ví dụ sửa CA chain, cập nhật secret bind reference, sửa base DN chủ định hoặc chỉnh membership type. Kiểm tra user mẫu rồi mới mở rộng phạm vi.

### Bước 6: Kiểm tra tới ứng dụng

Không dừng ở việc Admin Console hiển thị đúng email. Đăng nhập phù hợp, lấy token mới và kiểm tra chính sách tại dịch vụ sử dụng danh tính.

### Bước 7: Ghi nguyên nhân và giới hạn

Kết luận cần nêu lỗi bắt đầu ở lớp nào, bằng chứng, thay đổi đã thực hiện và phần còn chưa kiểm chứng. Nếu chỉ chạy thử một user, không báo toàn bộ directory đã được đối soát.

Không dùng Remove imported users, Unlink users, xóa provider hoặc import lại hàng loạt như bước làm mới mặc định. Đây là thao tác ảnh hưởng liên kết danh tính và dữ liệu; cần phương án riêng với tác động và khả năng khôi phục được xác định.

## 13. Log và hồ sơ bằng chứng

Một hồ sơ tối thiểu nên có:

- Phiên bản Keycloak và vendor directory.
- Realm, provider, node và thời điểm kèm timezone.
- Thao tác, mã kết quả và thời gian từng chặng đã đo.
- Base DN/filter/schema đã làm sạch dữ liệu nhạy cảm.
- Mapper liên quan, mode và nguồn thuộc tính.
- Số user/group trong phạm vi thử, kết quả sync và lỗi từng phần.
- Kết quả đối chiếu LDAP, user model và token mới.

Có thể tăng log LDAP có phạm vi để thấy truy vấn và cấu hình mapper khi cần; các log chi tiết có thể chứa DN, filter, thuộc tính và dữ liệu cá nhân. Chỉ bật trong thời gian ngắn, giới hạn người truy cập và làm sạch trước khi chia sẻ. Không đưa bind credential, mật khẩu người dùng hoặc token vào hồ sơ.

Không cần log toàn bộ group membership của mọi người để chứng minh một truy vấn chậm. Số lượng group, độ sâu lồng nhau và một ví dụ đã ẩn danh thường là chứng cứ ban đầu phù hợp hơn.

## 14. Tình huống minh họa

### Tình huống A: Test authentication thành công nhưng không thấy user mới

Bind account hợp lệ, nhưng user mới nằm trong nhánh `ou=contractors` ngoài Users DN. Lệnh search đúng base hiện tại cũng không trả user.

Cách sửa phụ thuộc chính sách: bổ sung phạm vi được phép hoặc cấu hình provider phù hợp với nhánh mới. Không mở toàn bộ cây nếu chỉ một nhánh đã được phê duyệt cần tham gia realm.

### Tình huống B: Đồng bộ membership không cập nhật dù changed-users sync báo thành công

Nhóm directory chỉ sửa danh sách `member` trên group. Cơ chế chọn changed users không chọn Alice như dự kiến, còn mapper group có đường đồng bộ hoặc đọc riêng.

Cần kiểm tra thay đổi nào được detector thấy và mapper đang chạy lúc nào. Thử một group/user mẫu theo đúng cơ chế mapper, sau đó xác minh membership và token mới. Chạy changed-users sync nhiều lần không bổ sung sự kiện mà cơ chế chọn user không nhìn thấy.

### Tình huống C: Full sync chậm sau khi thêm group mapper

Đăng nhập user có ít group vẫn nhanh, nhưng user thuộc nhiều group và nhiều tầng kế thừa chậm rõ rệt. Số truy vấn membership tăng mạnh.

Cần đo truy vấn của mapper và topology group, kiểm tra index/filter/chiến lược membership phù hợp schema. Tăng batch user hoặc thêm node Keycloak có thể làm directory nhận thêm tải mà chưa giảm chi phí của một user.

### Tình huống D: Sửa department trong Keycloak rồi tự trở lại giá trị cũ

Nguồn có thẩm quyền thực tế vẫn là LDAP và mapper đọc giá trị từ directory. Thay đổi cục bộ không phù hợp hợp đồng nguồn dữ liệu.

Cần sửa ở hệ thống có thẩm quyền hoặc chủ định thay đổi thiết kế quản trị trường đó. Chuyển toàn bộ provider sang `UNSYNCED` chỉ để một trường không bị ghi đè có thể gây sai lệch rộng hơn.

## 15. Bài thực hành và tiêu chí hoàn thành

Dùng directory thử nghiệm có hai user và một group, không dùng dữ liệu sản xuất. Thiết kế bảng ánh xạ và xác định nguồn có thẩm quyền trước khi chạy.

Thực hiện:

1. Đọc Alice bằng đúng tài khoản bind và filter của provider.
2. Kiểm tra dữ liệu cơ bản được ánh xạ sang Keycloak và token mới.
3. Sửa một thuộc tính trong LDAP rồi đo thời gian từng lớp nhìn thấy thay đổi.
4. Thêm/bỏ Alice khỏi group và xác định cơ chế cập nhật membership.
5. Cố ý dùng filter loại Alice để phân biệt search không trả kết quả với lỗi mật khẩu.
6. Tạo một lỗi mapper có phạm vi, xác định chặng dữ liệu sai rồi sửa đúng mapper.
7. Đo một lần sync trên tập thử và ghi số lượng, thời gian, lỗi cùng ảnh hưởng tới login.

Bài thực hành đạt yêu cầu khi người học chỉ ra được dữ liệu đúng tới lớp nào, truy vấn nào chứng minh điều đó và thay đổi nào giải quyết nguyên nhân. Kết quả phải bao gồm cả những giới hạn chưa kiểm chứng, đặc biệt là xóa user, nested groups, failover directory và thời gian thu hồi quyền trên token đã phát hành.
