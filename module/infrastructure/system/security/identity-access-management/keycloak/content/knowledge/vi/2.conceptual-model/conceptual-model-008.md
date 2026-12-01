# Identity provider khác với user federation

Trong Keycloak, **Identity Providers** và **User Federation** giải quyết hai kiểu tích hợp khác nhau. Identity provider được cấu hình để Keycloak nhận kết quả đăng nhập từ một nhà cung cấp danh tính bên ngoài. User federation kết nối Keycloak với một nguồn lưu người dùng, thường gặp là LDAP hoặc Active Directory, để truy vấn và xử lý danh tính qua provider phù hợp.

Điểm phân biệt chính là **Keycloak đang tin một kết quả xác thực qua giao thức đăng nhập, hay đang truy cập một nguồn dữ liệu người dùng**. Cả hai có thể khiến tài khoản bên ngoài xuất hiện trong Keycloak, nên chỉ nhìn danh sách Users chưa đủ để nhận diện cơ chế.

## 1. Làm rõ nghĩa của tên gọi

“Identity provider” là một vai trò rộng trong quản lý danh tính. Keycloak tự nó cũng có thể là IdP đối với các ứng dụng. Trong bài này, khi so sánh với User Federation, “IdP” chỉ **nhà cung cấp bên ngoài được cấu hình trong mục Identity Providers**, còn Keycloak đóng vai trò **identity broker**.

User federation là tên nhóm chức năng tích hợp nguồn người dùng của Keycloak. Nó không đồng nghĩa với mọi loại liên kết danh tính ở nghĩa rộng. Đặc biệt, một đối tượng mang tên “federated identity” trong API hoặc dữ liệu liên kết có thể đang nói đến tài khoản IdP được broker, không có nghĩa cơ chế đó là LDAP User Federation.

| Câu hỏi | Identity provider qua brokering | User federation với LDAP trong ví dụ |
|---|---|---|
| Keycloak tích hợp với gì? | Một hệ thống cung cấp kết quả đăng nhập | Một kho/directory người dùng |
| Kênh điển hình | OIDC hoặc SAML với IdP ngoài | LDAP/LDAPS và cơ chế provider liên quan |
| Người dùng đăng nhập ở đâu? | Thường được chuyển tới IdP ngoài | Với luồng mật khẩu thông thường, nhập tại Keycloak rồi được xác thực dựa vào LDAP |
| Keycloak tin điều gì? | Phản hồi giao thức hợp lệ từ IdP đã cấu hình | Kết quả truy vấn/kiểm tra từ nguồn người dùng đã cấu hình |
| Điều cần quản lý | Trust, callback, ánh xạ và liên kết tài khoản | Kết nối directory, định danh bản ghi, mapper, chế độ import/sửa/đồng bộ |

Các cột mô tả trường hợp phổ biến để so sánh. User federation có thể có cơ chế như Kerberos; không nên suy ra rằng mọi phương thức federation đều bắt người dùng gửi mật khẩu vào biểu mẫu Keycloak.

## 2. Identity brokering: nhận kết quả xác thực từ một IdP khác

Giả sử cổng đào tạo cho nhân viên đăng nhập bằng hệ thống danh tính của doanh nghiệp. Ứng dụng chỉ tích hợp OIDC với Keycloak. Keycloak có quan hệ OIDC hoặc SAML riêng với IdP doanh nghiệp.

```mermaid
sequenceDiagram
    actor U as Nhân viên
    participant A as Cổng đào tạo
    participant K as Keycloak
    participant I as IdP doanh nghiệp
    U->>A: Truy cập trang cần đăng nhập
    A->>K: Bắt đầu đăng nhập
    K->>I: Chuyển người dùng đến IdP
    I->>U: Thực hiện xác thực
    I-->>K: Kết quả xác thực theo giao thức
    K->>K: Kiểm tra và xử lý liên kết danh tính
    K-->>A: Hoàn tất đăng nhập phía ứng dụng
```

Sơ đồ rút gọn các bước redirect và trao đổi thông điệp để làm rõ trách nhiệm. Trong cách đăng nhập chuyển hướng này, mật khẩu doanh nghiệp được nhập và kiểm tra tại IdP doanh nghiệp; Keycloak xử lý kết quả xác thực được trả về theo giao thức.

Keycloak phải kiểm tra quan hệ tin cậy và thông điệp phù hợp, sau đó xử lý danh tính trong realm của mình. Cách tạo hoặc liên kết user lần đầu phụ thuộc First Login Flow; cách cập nhật thuộc tính phụ thuộc mapper và chế độ đồng bộ. [Keycloak — Integrating identity providers](https://www.keycloak.org/docs/latest/server_admin/#_identity_broker).

### Có hai quan hệ giao thức

```text
Ứng dụng  <---- OIDC ---->  Keycloak  <---- OIDC hoặc SAML ---->  IdP ngoài
```

Keycloak cung cấp đăng nhập cho ứng dụng, đồng thời sử dụng dịch vụ đăng nhập của IdP ngoài. Ứng dụng thường nhận token do Keycloak phát hành cho quan hệ phía ứng dụng. Token/assertion từ IdP ngoài không tự trở thành token được mọi API nội bộ chấp nhận.

### Liên kết tài khoản là một quyết định bảo mật

Giả sử user `an` đã có trong Keycloak, sau đó một IdP trả về email giống tài khoản đó. Email trùng không đủ để cho phép ghép hai danh tính mà không kiểm chứng. Nếu nguồn ngoài cho phép tự khai email, liên kết tự động thiếu kiểm soát có thể chuyển quyền truy cập của tài khoản đã tồn tại sang người khác.

Thiết kế cần xác định nguồn IdP nào được tin, thuộc tính nào đã được kiểm chứng và bước nào chứng minh quyền kiểm soát tài khoản hiện có. Hành vi của các bước liên kết có thể thay đổi giữa phiên bản, nên phải đối chiếu flow triển khai thực tế. [Keycloak Upgrading Guide — xác minh tài khoản trong First Login Flow](https://www.keycloak.org/docs/latest/upgrading/index.html).

## 3. User federation: dùng một nguồn người dùng bên ngoài

Giả sử doanh nghiệp có directory LDAP chứa tài khoản nhân viên và muốn Keycloak dùng nguồn đó để xử lý đăng nhập. Keycloak cấu hình LDAP provider, xác định phạm vi tìm kiếm user, định danh bản ghi và cách ánh xạ thuộc tính.

Trong luồng mật khẩu LDAP thông thường:

```mermaid
sequenceDiagram
    actor U as Nhân viên
    participant A as Cổng đào tạo
    participant K as Keycloak
    participant L as LDAP directory
    U->>A: Truy cập trang cần đăng nhập
    A->>K: Bắt đầu đăng nhập
    K->>U: Hiển thị bước xác thực
    U->>K: Cung cấp thông tin đăng nhập
    K->>L: Truy vấn và kiểm tra theo cấu hình provider
    L-->>K: Kết quả từ nguồn người dùng
    K->>K: Hoàn tất các bước xác thực còn lại
    K-->>A: Hoàn tất đăng nhập phía ứng dụng
```

LDAP không cần tự cung cấp một trang OIDC/SAML cho trình duyệt trong mô hình này. Kết nối chủ yếu là từ máy chủ Keycloak tới directory. Keycloak vẫn phát hành kết quả đăng nhập/token cho client theo giao thức của client.

LDAP provider hỗ trợ ánh xạ dữ liệu directory vào mô hình user của Keycloak. Những chi tiết như user tìm ở đâu, thuộc tính nào làm username, định danh ổn định nào liên kết bản ghi và quyền ghi dữ liệu đều ảnh hưởng hành vi. [Keycloak — LDAP and Active Directory](https://www.keycloak.org/docs/latest/server_admin/#_ldap).

### Import Users không phải sao chép mật khẩu

Khi bật import, Keycloak có thể giữ bản ghi người dùng cục bộ liên kết với nguồn LDAP và đồng bộ dữ liệu theo cấu hình. Điều này không có nghĩa Keycloak đã sao chép mật khẩu LDAP sang database của mình. Trong mô hình xác thực LDAP thông thường, mật khẩu vẫn được kiểm tra dựa vào directory.

Nếu không import user, khả năng lưu thêm dữ liệu cục bộ và sử dụng một số chức năng phụ thuộc vào provider/mapping. Vì vậy, lựa chọn import không chỉ là một nút tăng hoặc giảm hiệu năng; nó liên quan đến mô hình lưu trữ và tính năng cần dùng.

### Edit mode và mapper quyết định chiều cập nhật

| Edit mode LDAP | Ý nghĩa cần nắm |
|---|---|
| `READ_ONLY` | Không cho cập nhật các thuộc tính đã ánh xạ và mật khẩu qua cách quản lý được mô tả bởi chế độ này |
| `WRITABLE` | Cho phép ghi những thay đổi được hỗ trợ về LDAP khi quyền và cấu hình cho phép |
| `UNSYNCED` | Một số thay đổi được giữ ở local storage Keycloak, có thể làm dữ liệu khác với LDAP |

Phải đọc mode cùng cấu hình mapper và phiên bản triển khai. Đặc biệt, không nên khẳng định mọi thay đổi mật khẩu luôn đi về LDAP trong mọi mode; local override có thể thay đổi cách tài khoản xác thực. [Keycloak Server Administration — LDAP edit mode](https://www.keycloak.org/docs/26.8.0/server_admin/#_ldap).

## 4. Mapper ở hai bên có đối tượng khác nhau

Tên “mapper” xuất hiện trong nhiều nơi nên dễ gây nhầm:

| Loại mapper | Nguồn và đích khái niệm |
|---|---|
| LDAP mapper | Thuộc tính/quan hệ trong directory → mô hình người dùng và quan hệ tương ứng trong Keycloak |
| Identity provider mapper | Thông tin từ IdP bên ngoài → dữ liệu hoặc ánh xạ trong realm theo cấu hình |
| Protocol mapper của client | Dữ liệu có hiệu lực trong Keycloak → claim/attribute trong đầu ra giao thức cho client |

Ví dụ, group LDAP `TrainingAuthors` không tự trở thành role `course-editor` trong access token. Cần có cấu hình biểu diễn/ánh xạ quan hệ thích hợp, rồi token cần được phát hành với mapper và phạm vi role phù hợp. Cuối cùng, API còn phải thực thi quyền sửa khóa học.

Tương tự, claim `department` từ IdP không tự chứng minh đây là thuộc tính quản trị đáng tin nếu nguồn ngoài hoặc người dùng có thể thay đổi tùy ý. Phải xác định nguồn chuẩn và quyền sửa trước khi dùng dữ liệu đó để phân quyền.

## 5. Chọn cơ chế theo điểm tích hợp sẵn có

### Tình huống A: doanh nghiệp đã có IdP với chính sách đăng nhập riêng

Nhân viên đã dùng SSO và MFA ở IdP doanh nghiệp; đội tích hợp được cung cấp metadata OIDC/SAML nhưng không được truy cập directory trực tiếp. Brokering là cơ chế phù hợp để nhận kết quả xác thực từ hệ thống đó.

Câu hỏi thiết kế tiếp theo là mức tin cậy của kết quả MFA, cách liên kết tài khoản và dữ liệu được đồng bộ. Việc IdP “có hỗ trợ MFA” chưa chứng minh lần đăng nhập hiện tại đã đạt yêu cầu xác thực của ứng dụng.

### Tình huống B: có LDAP, muốn Keycloak điều phối trải nghiệm đăng nhập

Đội vận hành có quyền truy cập directory và muốn giữ tài khoản ở đó, còn Keycloak cung cấp OIDC/SAML cho ứng dụng. User federation là cơ chế để dùng directory làm nguồn user.

Cần xác định quyền truy vấn/ghi, bảo vệ kết nối, chế độ import và cách thay đổi dữ liệu. Tài khoản dùng để kết nối directory nên được cấp quyền đúng nhu cầu thay vì mặc định dùng tài khoản quản trị toàn bộ directory.

### Tình huống C: cùng doanh nghiệp có cả directory và IdP

Sự tồn tại của LDAP không buộc phải chọn federation. Sự tồn tại của IdP cũng không có nghĩa phải broker mọi tài khoản. Hãy chọn đường tích hợp theo nguồn xác thực và trách nhiệm muốn duy trì.

Nếu triển khai cả hai cho cùng tập người dùng, cần có chiến lược định danh và liên kết rõ ràng để tránh tạo hai tài khoản cho cùng một người hoặc ghép nhầm hai người. Không nên dựa vào tên hiển thị hoặc email trùng để tự xử lý vấn đề này.

## 6. Vòng đời tài khoản và ảnh hưởng khi nguồn ngoài thay đổi

Đăng nhập thành công chỉ là một điểm trong vòng đời. Hệ thống còn phải xử lý người dùng đổi tên, chuyển bộ phận, nghỉ việc hoặc bị khóa tài khoản.

| Sự kiện | Với brokering cần xác định | Với LDAP federation cần xác định |
|---|---|---|
| Thuộc tính thay đổi | Khi nào mapper cập nhật, có giữ thay đổi local không? | Thuộc tính đọc trực tiếp hay dùng bản local, đồng bộ khi nào? |
| Tài khoản bị khóa ở nguồn | Lần đăng nhập mới và phiên đã có bị ảnh hưởng thế nào? | Provider kiểm tra trạng thái khóa ra sao, cache ảnh hưởng thế nào? |
| Nguồn ngoài gián đoạn | Luồng đăng nhập qua IdP nào thất bại? | Các truy vấn và kiểm tra nào cần directory đang hoạt động? |
| Người dùng rời tổ chức | Ai hủy quyền và liên kết tại Keycloak/ứng dụng? | Ai đồng bộ trạng thái và dọn dữ liệu liên quan? |

User đã xuất hiện trong database Keycloak không bảo đảm họ đăng nhập mới được khi nguồn ngoài ngừng đáp ứng. Đồng thời, một sự cố ở nguồn không đồng nghĩa mọi access token đã phát hành lập tức mất hiệu lực ở API. Cần kiểm tra riêng đăng nhập mới, refresh, phiên SSO và token đã có theo thiết kế thực tế.

Logout giữa Keycloak và IdP ngoài cũng là vấn đề tích hợp giao thức; không phải hệ quả tự động của việc hai tài khoản đã liên kết.

## 7. Nhận diện và điều tra đúng cơ chế

| Hiện tượng | Vùng cần khảo sát trước |
|---|---|
| Bấm nút đăng nhập doanh nghiệp rồi lỗi khi quay về | Metadata, callback, trust và First Login Flow của IdP |
| Keycloak không tìm được nhân viên trong directory | Kết nối, phạm vi tìm kiếm, filter và mapping LDAP |
| Nhìn thấy user đã import nhưng mật khẩu không xác thực được | Nguồn credential, provider, edit mode và trạng thái tại directory |
| Hồ sơ bị ghi đè sau mỗi lần đăng nhập ngoài | Chế độ đồng bộ và mapper của IdP |
| Có hai tài khoản giống email | Chiến lược định danh, đường tạo user và quy trình liên kết |

Một cách kiểm tra nhanh khi đọc thiết kế là vẽ mũi tên kết nối. Nếu Keycloak chuyển người dùng đến một IdP và nhận phản hồi OIDC/SAML, đó là brokering trong phạm vi bài học. Nếu Keycloak truy cập một nguồn lưu người dùng qua federation provider, đó là user federation. Sau đó mới xác định dữ liệu nào được giữ local, nguồn nào kiểm tra credential và ai chịu trách nhiệm quản lý vòng đời tài khoản.
