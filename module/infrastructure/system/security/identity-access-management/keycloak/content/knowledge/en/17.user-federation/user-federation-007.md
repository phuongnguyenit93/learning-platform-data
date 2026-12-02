# LDAP mappers cho tên, email, nhóm và role

Một kết nối LDAP thành công chỉ chứng minh Keycloak truy cập được thư mục. Để ứng dụng nhận đúng danh tính và quyền, Keycloak còn phải biết thuộc tính nào là họ tên, thuộc tính nào là email, đối tượng nào biểu diễn nhóm và quan hệ thành viên nào được chuyển thành quyền. LDAP mapper đảm nhiệm việc diễn giải đó trong User federation.

Bài học này trình bày cách thiết kế và kiểm chứng các mapper cho tên, email, group và role trong Keycloak. Phạm vi áp dụng là quản lý danh tính tập trung, độc lập với ngôn ngữ lập trình hoặc nền tảng của ứng dụng sử dụng OIDC/SAML.

## 1. Xác định đúng vị trí của LDAP mapper

Một luồng dữ liệu điển hình có ba lớp:

```mermaid
flowchart LR
    L[(LDAP hoặc Active Directory)] -->|LDAP mapper| U[Người dùng, thuộc tính, group và role trong Keycloak]
    U -->|Protocol mapper và cấu hình client| T[Token OIDC hoặc assertion SAML]
    T --> A[Ứng dụng kiểm tra danh tính và quyền]
```

LDAP mapper thuộc provider User Federation. Nó ánh xạ mô hình thư mục vào mô hình người dùng của Keycloak, hoặc hỗ trợ ghi ngược khi cấu hình cho phép.

Protocol mapper thuộc cấu hình giao thức của client/client scope. Nó quyết định dữ liệu Keycloak nào được đưa vào token hoặc assertion. Vì vậy:

- Email đã xuất hiện trên hồ sơ Keycloak chưa chứng minh ứng dụng nhận được claim email trong mọi loại token.
- Group đã được đồng bộ chưa có nghĩa token mặc nhiên chứa toàn bộ đường dẫn group.
- Một role có trong realm chưa có nghĩa mọi client đều nhận role đó.
- Có claim role trong token chưa thay thế việc ứng dụng kiểm tra chữ ký, issuer, audience, thời hạn và quyền phù hợp.

Khi chẩn đoán lỗi, kiểm tra lần lượt từng lớp để biết dữ liệu sai từ LDAP, sai trong Keycloak hay chỉ thiếu ở token.

## 2. Thiết kế từ schema và quyền sở hữu dữ liệu

Không bắt đầu bằng cách sao chép mapper từ một môi trường khác. Trước hết, xác định schema thực tế và phạm vi được phép đồng bộ.

Một bảng thiết kế mẫu:

| Ý nghĩa nghiệp vụ | LDAP thông dụng | Trường đích tại Keycloak | Câu hỏi phải trả lời |
|---|---|---|---|
| Tên đăng nhập | `uid`, hoặc `sAMAccountName` với nhiều hệ thống AD | Username | Có duy nhất trong phạm vi provider/realm không? Có đổi được không? |
| Tên gọi | `givenName` | First name | Có bắt buộc, có hỗ trợ Unicode không? |
| Họ | `sn` | Last name | Dữ liệu có đúng theo quy ước tổ chức không? |
| Email | `mail` | Email | Có nhiều giá trị không? Ai có quyền sửa? |
| Tên nhóm | `cn` của đối tượng group | Group hoặc role được ánh xạ | Phạm vi tên có trùng nhau không? |
| Thành viên nhóm | `member`, `uniqueMember`, `memberUid` hoặc thông tin thành viên phía user | Quan hệ user–group/user–role | Giá trị là DN hay tên định danh? Có nhóm lồng nhau không? |

Đây là các ví dụ phổ biến, không phải schema bắt buộc. Một thư mục có thể dùng thuộc tính tùy biến hoặc quy ước tên khác.

Cũng cần phân biệt ba khái niệm:

- **Tên đăng nhập** là giá trị người dùng nhập và có thể thay đổi theo chính sách.
- **DN** là vị trí/tên phân biệt của đối tượng trong cây LDAP; chuyển OU hoặc đổi tên có thể làm DN đổi.
- **Định danh ổn định của đối tượng** giúp provider liên kết cùng người dùng qua các lần đọc. Keycloak có cấu hình định danh LDAP theo loại thư mục; không nên tự thay thế bằng email hoặc họ tên chỉ vì các giá trị này dễ đọc.

LDAP mapper cho họ tên không phải công cụ định nghĩa lại căn cước ổn định của người dùng.

## 3. Mapper thuộc tính cho họ tên và email

### 3.1. Cách đọc một user attribute mapper

Với mapper ánh xạ thuộc tính người dùng, các quyết định quan trọng thường gồm:

| Quyết định | Ý nghĩa |
|---|---|
| Thuộc tính LDAP | Tên trường nguồn, chẳng hạn `givenName` hoặc `mail` |
| Thuộc tính người dùng Keycloak | Trường đích, chẳng hạn first name, last name hoặc email |
| Chỉ đọc hay cho phép ghi | Mapper có tham gia cập nhật LDAP hay không |
| Luôn đọc giá trị từ LDAP | Khi đọc hồ sơ, có ưu tiên lấy giá trị trực tiếp từ LDAP thay vì chỉ dùng bản cục bộ không |
| Bắt buộc tại LDAP | Thư mục có yêu cầu thuộc tính đó tồn tại khi ghi/tạo đối tượng không |

Tên nhãn và lựa chọn cụ thể phụ thuộc phiên bản và loại mapper. Chúng phải được đọc cùng edit mode của provider, cấu hình import và schema LDAP. Không thể chỉ bật một ô trên mapper để vượt qua provider chỉ đọc hoặc quyền LDAP đang bị giới hạn.

### 3.2. Tách givenName và sn thay vì đoán từ cn

Giả sử LDAP có:

```ldif
 dn: uid=linh.nguyen,ou=people,dc=example,dc=org
 uid: linh.nguyen
 givenName: Linh
 sn: Nguyễn
 cn: Nguyễn Linh
 mail: linh.nguyen@example.org
```

Dấu cách đầu dòng trong ví dụ chỉ dùng để trình bày; đây là dữ liệu minh họa, không phải tệp import sẵn dùng.

Thiết kế ánh xạ mong muốn:

```text
LDAP givenName  → Keycloak first name = Linh
LDAP sn         → Keycloak last name  = Nguyễn
LDAP mail       → Keycloak email      = linh.nguyen@example.org
```

Không nên mặc nhiên tách `cn` theo dấu cách để suy ra họ và tên. Tên người có thể chứa nhiều phần, thứ tự khác nhau hoặc ký tự không phải ASCII. Nếu thư mục chỉ có full name, hãy quyết định một quy tắc rõ ràng; một full-name mapper cũng cần được kiểm chứng theo dữ liệu thực tế và chiều ghi dự kiến.

Sau khi tạo provider, hãy kiểm kê các mapper được tạo sẵn. Tạo thêm mapper cùng ghi vào một trường có thể gây hành vi khó dự đoán hoặc làm người vận hành không biết mapper nào đang quyết định giá trị cuối cùng.

### 3.3. Email cần chính sách về giá trị và độ tin cậy

Thuộc tính `mail` có thể thiếu, có nhiều giá trị hoặc không duy nhất tùy schema và chất lượng dữ liệu. Trước khi dùng email cho đăng nhập hoặc khôi phục tài khoản, cần xác định:

- Chọn giá trị nào nếu thuộc tính có nhiều giá trị.
- Có cho phép nhiều người dùng cùng email trong realm không.
- Email có thể bị sửa bởi chính người dùng hoặc một nhóm quản trị có phạm vi rộng không.
- Khi nhân viên đổi tên hoặc chuyển đơn vị, email thay đổi theo quy trình nào.
- Ứng dụng định danh người dùng bằng subject ổn định hay bằng email có thể đổi.

Email có nguồn từ LDAP không tự chứng minh địa chỉ đó đã được xác minh theo yêu cầu của mọi ứng dụng. Chính sách tin cậy email và trạng thái email verified phải dựa trên cách tổ chức cấp, kiểm soát và xác nhận địa chỉ đó. Không đặt trạng thái xác minh chỉ để vượt qua một luồng đăng nhập đang lỗi mà chưa xem xét nguồn dữ liệu.

### 3.4. Đường ghi phụ thuộc cả provider và mapper

Ví dụ, tổ chức muốn email luôn do hệ thống nhân sự quản lý:

```text
Nguồn có thẩm quyền: LDAP
Provider: READ_ONLY
Mapper mail: chỉ đọc; lựa chọn đọc phù hợp với yêu cầu cập nhật
Thao tác tại Keycloak: không cho sửa email LDAP qua luồng tự phục vụ
```

Nếu chuyển sang writable để cho sửa số điện thoại, không nên vì vậy mở luôn mọi trường hồ sơ cho phép ghi. Cần duy trì chính sách riêng cho email, tên đăng nhập và các thuộc tính nhạy cảm.

Nếu dùng unsynced, thay đổi cục bộ có thể khác LDAP. Tuy nhiên mapper ưu tiên đọc LDAP vẫn có thể ảnh hưởng đến giá trị hiển thị. Phải kiểm chứng kết hợp cấu hình thay vì suy từ tên edit mode.

## 4. Group LDAP mapper: ánh xạ quan hệ thành viên

Group mapper cần biết cả nơi tìm group và cách xác định thành viên. Chỉ biết tên nhóm `cn` là chưa đủ.

### 4.1. Hai mô hình thành viên thường gặp

**Nhóm lưu DN của thành viên:**

```text
Group DN: cn=finance,ou=groups,dc=example,dc=org
Object class: groupOfNames
Thuộc tính tên: cn
Thuộc tính thành viên: member
Giá trị thành viên:
  uid=linh.nguyen,ou=people,dc=example,dc=org
```

Ở đây, `member` chứa DN. Mapper phải hiểu đúng kiểu giá trị đó để liên kết với người dùng.

**Nhóm lưu tên định danh của thành viên:**

```text
Group DN: cn=linux-users,ou=groups,dc=example,dc=org
Object class: posixGroup
Thuộc tính thành viên: memberUid
Giá trị thành viên: linh.nguyen
Thuộc tính đối chiếu phía user: uid
```

Ở đây, `memberUid` chứa giá trị định danh, không phải DN. Nếu cấu hình mapper theo mô hình DN, người dùng có thể được import bình thường nhưng không nhận được group nào.

Một mô hình khác là `groupOfUniqueNames` với `uniqueMember`. Với Active Directory, quan hệ thường liên quan đến đối tượng group, thuộc tính `member` và thông tin `memberOf` phía user. Không thể đổi tên thuộc tính tùy ý rồi giả định ngữ nghĩa tương đương.

### 4.2. Những cấu hình cần khớp với nhau

| Thành phần | Ví dụ | Lỗi khi cấu hình sai |
|---|---|---|
| Groups DN | `ou=groups,dc=example,dc=org` | Không tìm thấy group hoặc quét quá rộng |
| Object class của group | `groupOfNames`, `posixGroup`, `group` | Tìm được đối tượng không đúng loại hoặc bỏ sót |
| Thuộc tính tên group | `cn` | Tên rỗng, sai tên hoặc va chạm |
| Thuộc tính thành viên | `member`, `uniqueMember`, `memberUid` | Có group nhưng không có thành viên |
| Kiểu giá trị thành viên | DN hoặc giá trị định danh | Không khớp người dùng với group |
| Thuộc tính đối chiếu phía user | Chẳng hạn `uid` khi thành viên lưu UID | Thành viên được nhận diện sai |
| Phạm vi/filter | Chỉ nhóm thuộc ứng dụng hoặc đơn vị cần dùng | Import thừa và tăng rủi ro cấp quyền |
| Vị trí group tại Keycloak | Một nhánh riêng, chẳng hạn `/directory` | Trùng với group do Keycloak quản lý |

Cấu hình minh họa về mặt logic:

```text
Mapper: ldap-corporate-groups
Nguồn group: ou=groups,dc=example,dc=org
Object class: groupOfNames
Tên group: cn
Thành viên: member
Kiểu thành viên: DN
Nhánh đích Keycloak: /directory
Quyền ghi LDAP: không cho phép
```

Đây không phải payload REST có thể gửi trực tiếp. Giá trị thực cần chọn theo schema, phiên bản và giao diện cấu hình đang dùng.

### 4.3. Nhóm lồng nhau cần định nghĩa ngữ nghĩa rõ ràng

Giả sử:

```text
finance-readers
└── thành viên là group finance
    └── thành viên là user linh.nguyen
```

Có ít nhất ba câu hỏi khác nhau:

1. Người dùng có phải thành viên trực tiếp của `finance-readers` không?
2. Có phải thành viên gián tiếp nếu xét quan hệ lồng nhau không?
3. Keycloak sẽ biểu diễn quan hệ đó bằng cây group hay bằng tập thành viên được suy ra?

Câu trả lời phụ thuộc cấu trúc LDAP, chiến lược truy vấn và lựa chọn mapper. Một thuộc tính `memberOf` không mặc nhiên cung cấp mọi quan hệ bắc cầu. Với AD, một số quan hệ như primary group cũng không được biểu diễn giống danh sách `memberOf` thông thường.

Nếu bật xử lý đệ quy hoặc bảo toàn quan hệ group lồng nhau, phải kiểm tra cả kết quả và chi phí truy vấn. Cấu trúc lồng quá sâu, quan hệ vòng hoặc group lớn có thể làm tăng độ trễ và số lần truy cập thư mục.

Không suy rằng việc một group nằm dưới OU nào đó trong LDAP đồng nghĩa group đó là con của OU tương ứng trong cây group Keycloak. Cấu trúc tổ chức đối tượng và quan hệ thành viên là hai khái niệm khác nhau.

## 5. Role LDAP mapper: chuyển dữ liệu thư mục thành quyền

Role mapper dùng dữ liệu LDAP để liên kết người dùng với role tại Keycloak. Một mẫu phổ biến là dùng nhóm LDAP biểu diễn quyền, sau đó ánh xạ các đối tượng hoặc quan hệ đó thành role.

Cần phân biệt:

- **Group Keycloak** dùng để tổ chức người dùng, có thể mang thuộc tính và role mapping.
- **Realm role** biểu diễn role ở phạm vi realm.
- **Client role** thuộc một client cụ thể, phù hợp khi quyền có ý nghĩa riêng đối với ứng dụng đó.

Việc import một LDAP group không tự tạo ra một role cùng tên. Có thể chọn một trong hai thiết kế rõ ràng.

### 5.1. Ánh xạ LDAP group → Keycloak group → role ứng dụng

Ví dụ:

```text
LDAP group: app-billing-viewers
        ↓ group mapper
Keycloak group: /directory/app-billing-viewers
        ↓ role mapping do quản trị quyền cấu hình
Client role của billing-api: invoice-view
```

Ưu điểm là tách mô hình tổ chức trong thư mục khỏi tên quyền cụ thể của ứng dụng. Một group có thể mang nhiều role theo chính sách được duyệt. Đổi tên role ứng dụng không nhất thiết phải đổi schema hoặc tên group LDAP.

Khi dùng mô hình này, phải quản lý cả hai mắt xích: thành viên LDAP và role mapping trên group Keycloak. Group có đúng thành viên nhưng thiếu role mapping thì ứng dụng vẫn không nhận quyền mong đợi.

### 5.2. Ánh xạ dữ liệu LDAP trực tiếp thành role

Ví dụ logic:

```text
Nguồn: các group thuộc ou=billing-access,ou=groups,dc=example,dc=org
Tên role nguồn: thuộc tính cn
Thành viên: member chứa DN
Đích: client role thuộc billing-api
```

Role mapper cần được cấu hình đúng phạm vi role: realm hoặc client đích. Không được nhầm client hiển thị trên giao diện với một tên role tự do. Tên role giống nhau ở hai client không làm chúng trở thành cùng một quyền.

Mô hình trực tiếp giảm một lớp ánh xạ nhưng có thể làm tên và quy trình quản lý LDAP gắn chặt với quyền ứng dụng. Nó cũng mở một đường cấp quyền quan trọng: ai sửa được thành viên nhóm nguồn có thể ảnh hưởng đến quyền mà Keycloak cấp.

### 5.3. Chặn đường cấp quyền ngoài dự kiến

Không ánh xạ toàn bộ group doanh nghiệp thành role ứng dụng chỉ vì thao tác đó thuận tiện. Đặc biệt, không để tên group không được kiểm soát quyết định tùy ý các quyền quản trị realm.

Ví dụ một thiết kế có phạm vi rõ:

| Nguồn LDAP | Đích Keycloak | Ai được quản lý thành viên |
|---|---|---|
| `app-billing-viewers` trong nhánh được chỉ định | `billing-api:invoice-view` | Nhóm quản trị truy cập billing |
| `app-billing-approvers` trong cùng nhánh | `billing-api:invoice-approve` | Quy trình phê duyệt quyền có trách nhiệm rõ ràng |
| Group phòng ban chung | Group tổ chức tại Keycloak, nếu cần | Quản trị danh bạ theo quy định |

Không suy ra thành viên phòng tài chính tự động có quyền duyệt hóa đơn nếu chưa có chính sách đó. Thuộc tính tổ chức và quyền thực hiện giao dịch cần được nối với nhau bằng quyết định có chủ đích.

## 6. Đọc chế độ của mapper cùng edit mode của provider

Group mapper và role mapper có thể cung cấp các chế độ như `LDAP_ONLY`, `READ_ONLY` hoặc `IMPORT`, tùy loại mapper và phiên bản. Đây là cấu hình ở mức mapper, không phải ba edit mode `READ_ONLY`, `WRITABLE`, `UNSYNCED` ở mức provider.

Ý nghĩa cần xem xét:

| Cách quản lý ở mức mapper | Mô hình hành vi cần hiểu |
|---|---|
| LDAP làm nơi lưu quan hệ thành viên | Quan hệ được đọc từ LDAP; đường sửa quan hệ có thể ghi về LDAP nếu toàn bộ cấu hình cho phép |
| Đọc LDAP cùng dữ liệu cục bộ | Có thể hợp nhất quan hệ nguồn ngoài với quan hệ tại Keycloak; thêm quyền cục bộ không có nghĩa LDAP đã thay đổi |
| Import quan hệ vào dữ liệu cục bộ | Quan hệ được đưa vào Keycloak theo luồng import/đồng bộ hỗ trợ; cần xác định khi nào dữ liệu nguồn được đọc lại |

Với chế độ chỉ đọc có hợp nhất, việc xóa một quan hệ cục bộ không thể bảo đảm gỡ được quyền vẫn đang đến từ LDAP. Ngược lại, bỏ một thành viên tại LDAP chưa chắc loại bỏ một role được gán thêm trực tiếp tại Keycloak.

Ví dụ:

```text
User có invoice-view từ:
  1. Group được ánh xạ từ LDAP
  2. Role gán trực tiếp tại Keycloak

Gỡ user khỏi LDAP group
→ nguồn cấp quyền số 1 có thể mất sau khi cập nhật được quan sát
→ nguồn cấp quyền số 2 vẫn còn
```

Khi cần thu hồi quyền, hãy kiểm kê toàn bộ nguồn cấp: role trực tiếp, group, composite role và mapper. Chỉ nhìn vào một nhóm LDAP có thể dẫn đến kết luận sai.

Không chọn các chế độ có đường ghi LDAP nếu provider, quyền bind hoặc quy trình quản trị không cho phép. Việc bật quyền ghi ở một lớp không bảo đảm các lớp còn lại tương thích.

## 7. Import, đồng bộ, cache và token tạo ra các mốc thời gian khác nhau

Một thay đổi tại LDAP đi qua nhiều mốc:

```text
T0: LDAP đổi thành viên nhóm
T1: Keycloak đọc hoặc đồng bộ được thay đổi
T2: Dữ liệu người dùng/quyền thực tế tại Keycloak phản ánh thay đổi
T3: Token mới được phát hành với claim tương ứng
T4: Ứng dụng tiếp nhận và kiểm tra token mới
```

Các mốc có thể gần nhau hoặc cách nhau đáng kể tùy cấu hình. Không đưa ra cam kết “gỡ group là quyền mất ngay” nếu chưa đo toàn bộ đường đi.

Một số điểm cần phân biệt:

- Đồng bộ danh sách group/role và cập nhật thành viên người dùng không phải lúc nào cũng là cùng một thao tác.
- Người dùng đã import có thể cần được đọc hoặc đồng bộ theo cơ chế phù hợp để thay đổi nguồn được phản ánh.
- Mapper có thể đọc LDAP khi truy vấn hoặc dùng dữ liệu cục bộ, tùy chế độ.
- Cache làm kết quả tạm thời khác với dữ liệu LDAP mới nhất.
- Token đã phát hành giữ claim tại thời điểm phát hành; chỉnh LDAP không sửa lại token đã ký.

Với quyền nhạy cảm, cần kết hợp chính sách token, phiên và quy trình thu hồi truy cập. Đồng bộ LDAP mapper là một phần của quy trình, không phải toàn bộ cơ chế thu hồi.

## 8. Quy trình triển khai từng bước

### Bước 1: chọn tài khoản thử nghiệm có dữ liệu đại diện

Chuẩn bị các trường hợp:

- Người dùng có tên tiếng Việt và đầy đủ họ tên.
- Người dùng thiếu email hoặc có dữ liệu email không hợp lệ theo chính sách.
- Người dùng thuộc một group trực tiếp.
- Người dùng thuộc group lồng nhau nếu tổ chức dùng mô hình đó.
- Người dùng không thuộc group quyền nào.
- Người dùng thuộc hai nhóm có tên giống nhau ở các nhánh LDAP khác nhau, nếu thư mục cho phép tình huống đó.

Không sử dụng tài khoản quản trị sản xuất để thử một ánh xạ quyền chưa được kiểm chứng.

### Bước 2: chốt hợp đồng ánh xạ

Ghi rõ cho từng mapper:

```text
Tên mapper:
Loại mapper:
DN/phạm vi nguồn:
Object class và filter:
Thuộc tính nguồn:
Trường hoặc phạm vi đích:
Quan hệ thành viên và kiểu giá trị:
Nguồn có thẩm quyền:
Được phép ghi hay không:
Cơ chế cập nhật và yêu cầu độ trễ:
```

Một hợp đồng ngắn như vậy giúp người quản trị LDAP và Keycloak trao đổi cùng một mô hình thay vì chỉ so sánh ảnh chụp giao diện.

### Bước 3: cấu hình thuộc tính trước, quyền sau

Bắt đầu với họ tên và email để xác minh tìm đúng người dùng. Sau đó thêm group trong một phạm vi hẹp. Chỉ ánh xạ role sau khi đã xác nhận đúng quan hệ thành viên.

Nếu dùng dữ liệu cục bộ cùng LDAP, dành một nhánh group rõ ràng cho nguồn thư mục để giảm nguy cơ trùng tên hoặc sửa nhầm group do Keycloak quản lý.

### Bước 4: kiểm tra dữ liệu bên trong Keycloak

Quan sát hồ sơ, group membership và role hiệu lực của tài khoản thử nghiệm. Không dừng ở việc thấy group hoặc role đã được tạo: phải kiểm tra đúng người dùng nhận đúng quan hệ.

Đối với role, phân biệt role được gán trực tiếp với role thừa hưởng qua group hoặc composite. Điều này đặc biệt quan trọng khi kiểm tra thu hồi quyền.

### Bước 5: kiểm tra giao thức và ứng dụng

Lấy token hoặc assertion mới qua một client thử nghiệm được cấu hình phù hợp. Kiểm tra claim theo mục đích thực tế:

```json
{
  "given_name": "Linh",
  "family_name": "Nguyễn",
  "email": "linh.nguyen@example.org",
  "resource_access": {
    "billing-api": {
      "roles": ["invoice-view"]
    }
  }
}
```

Đây là một phần payload minh họa của token OIDC. Các claim chỉ xuất hiện nếu client scope, protocol mapper và cấu hình phát hành token cho phép; không phải cấu trúc bảo đảm cho mọi token. SAML dùng cấu hình thuộc tính/assertion tương ứng.

Ứng dụng cần sử dụng đúng loại token và kiểm tra quyền thuộc đúng client, thay vì tìm một chuỗi tên role bất kỳ trong JSON.

### Bước 6: kiểm tra thay đổi và thu hồi

Đổi tên, thay email, thêm rồi gỡ thành viên LDAP. Đo thời gian đến khi Keycloak và token mới phản ánh thay đổi. Thử cả trường hợp LDAP tạm thời không truy cập được và quyền đọc không đủ để biết lỗi sẽ biểu hiện như thế nào.

## 9. Ma trận kiểm chứng mapper

Bảng dưới là kế hoạch kiểm chứng, không phải kết quả đã chạy:

| Tình huống | Kết quả cần kiểm tra |
|---|---|
| `givenName` và `sn` có Unicode | Họ tên trong hồ sơ và token không bị đảo hoặc mất ký tự |
| `mail` rỗng | Luồng import/đăng nhập/hồ sơ xử lý theo chính sách đã chọn |
| `mail` có nhiều giá trị | Giá trị được sử dụng là giá trị đã thống nhất, không dựa vào giả định thứ tự |
| Hai mapper cùng đích email | Phát hiện xung đột và giữ thiết kế nguồn rõ ràng |
| Group có `member` là DN | Đúng user nhận group; không nhận nhầm user cùng tên hiển thị |
| Group có `memberUid` | Thuộc tính đối chiếu đúng; không diễn giải UID như DN |
| Group lồng nhau | Quyền trực tiếp và gián tiếp đúng theo chính sách |
| Group tên giống nhau ở hai nhánh | Không cấp quyền ngoài phạm vi hoặc va chạm đích |
| Gỡ một thành viên LDAP | Quyền mất theo thời hạn đã đo; kiểm tra cả quyền gán cục bộ |
| Sửa hồ sơ trong read-only | Không phát sinh ghi LDAP trái chính sách |
| Sửa trong writable nhưng thiếu quyền LDAP | Lỗi rõ ràng, không báo cập nhật thành công giả |
| Group đã có tại Keycloak, token thiếu claim | Kiểm tra protocol mapper/client scope riêng |
| Token cũ vẫn có role | Phân biệt dữ liệu đã cập nhật với vòng đời token đã phát hành |

Nên lưu kết quả dưới dạng trường hợp, cấu hình liên quan, thời điểm thao tác và quan sát ở từng lớp. Không ghi mật khẩu, token còn hiệu lực hoặc dữ liệu cá nhân không cần thiết vào báo cáo kiểm thử.

## 10. Chẩn đoán theo triệu chứng

| Triệu chứng | Giả thuyết nên kiểm tra trước |
|---|---|
| Có user nhưng không có họ tên/email | Sai tên thuộc tính, dữ liệu nguồn thiếu, mapper trùng hoặc không đúng đích |
| Có group nhưng user không thuộc group | Sai membership attribute, sai kiểu DN/UID hoặc phạm vi truy vấn |
| Chỉ có group trực tiếp | Chiến lược truy vấn chưa xử lý quan hệ lồng nhau theo yêu cầu |
| Import quá nhiều group hoặc role | Groups/Roles DN và filter quá rộng |
| Sửa trong Keycloak rồi giá trị cũ xuất hiện lại | Nguồn LDAP vẫn ưu tiên, mapper chỉ đọc hoặc đồng bộ ghi lại dữ liệu nguồn |
| User vẫn có quyền sau khi rời LDAP group | Cache, thời điểm đồng bộ, token cũ hoặc một nguồn cấp quyền khác |
| Role có trong Keycloak nhưng thiếu trong token | Client scope, protocol mapper, phạm vi role hoặc loại token |
| Đổi tên/move đối tượng làm xuất hiện user mới | Kiểm tra cấu hình định danh ổn định và liên kết federation, không chỉ mapper tên |

Không sửa hàng loạt mapper cùng lúc khi chưa xác định lớp gây lỗi. Một thay đổi nhỏ có thể ảnh hưởng cả đăng nhập, thông tin hồ sơ và quyền của nhiều ứng dụng.

## 11. Nguyên tắc vận hành lâu dài

Mapper là một phần của cấu hình bảo mật, cần được quản lý như các quyết định cấp quyền khác:

- Giới hạn quyền của tài khoản bind theo phạm vi đọc/ghi thực sự cần dùng.
- Giới hạn nhánh và filter để không kéo toàn bộ danh bạ vào realm một cách vô tình.
- Theo dõi lỗi truy vấn, lỗi đồng bộ, độ trễ và thay đổi số lượng người dùng/group/role bất thường.
- Đánh giá hiệu năng với group lớn và cấu trúc lồng nhau trước khi mở rộng phạm vi.
- Kiểm tra lại mapper sau khi thay schema, thay vendor, đổi edit mode hoặc nâng cấp hệ thống.
- Giữ một bảng nguồn cấp quyền để việc thu hồi không phụ thuộc vào trí nhớ của người quản trị.

Một LDAP mapper đúng không chỉ làm xuất hiện vài trường trong hồ sơ. Nó bảo toàn ý nghĩa danh tính, mô tả chính xác quan hệ thành viên và đưa quyền đến đúng ứng dụng theo một nguồn có thẩm quyền đã được xác định.