# User federation khác với identity brokering

Một tổ chức nói rằng người dùng của họ “nằm trong Active Directory” và muốn đăng nhập vào các ứng dụng qua Keycloak. Thông tin đó chưa đủ để chọn kiến trúc. Keycloak có thể kết nối trực tiếp tới thư mục qua LDAP, hoặc chuyển người dùng tới một IdP doanh nghiệp đang sử dụng chính thư mục đó ở phía sau.

Hai cách đều có thể giúp người dùng dùng danh tính sẵn có, nhưng khác nhau ở nơi xác thực, đường credential đi qua, quyền cập nhật dữ liệu, cách áp dụng MFA và phụ thuộc vận hành.

Trong phạm vi Keycloak, **user federation** chủ yếu kết nối mô hình người dùng và khả năng xác thực với kho người dùng bên ngoài; **identity brokering** thiết lập quan hệ tin cậy với một nhà cung cấp danh tính để nhận kết quả xác thực qua giao thức. Bài này tập trung phân biệt hai cơ chế để thiết kế nền tảng quản lý danh tính tập trung, áp dụng chung cho các ứng dụng dùng OIDC/SAML và các hệ thống thư mục.

## 1. Nhìn vào giao diện tích hợp thực tế

Trong Admin Console của Keycloak:

| Nơi cấu hình | Đối tượng đang kết nối | Ví dụ |
|---|---|---|
| User Federation | Kho người dùng hoặc provider quản lý người dùng bên ngoài | LDAP/Active Directory theo provider được hỗ trợ |
| Identity Providers | Nhà cung cấp kết quả xác thực bên ngoài | IdP OIDC, IdP SAML, provider đăng nhập xã hội |
| Clients | Ứng dụng tin cậy Keycloak | Cổng học tập OIDC, cổng nội bộ SAML |

Tên từ “federation” trong tài liệu ngành có thể được dùng rộng cho cả quan hệ giữa các IdP. Vì vậy, khi làm việc với Keycloak, cần nói rõ đang dùng tính năng User Federation hay Identity Providers, đồng thời chỉ ra giao thức ở từng kết nối.

Không phân loại chỉ dựa vào thương hiệu sản phẩm. Một hạ tầng danh tính doanh nghiệp có thể cung cấp LDAP, Kerberos, OIDC hoặc SAML qua các thành phần khác nhau. Chính endpoint và hợp đồng tích hợp mà Keycloak dùng mới quyết định cách hệ thống hoạt động.

## 2. User federation: Keycloak làm việc với kho người dùng

Ví dụ phổ biến là Keycloak dùng LDAP provider để tìm người dùng, đọc thuộc tính và xác minh mật khẩu với thư mục.

```mermaid
flowchart LR
    U[Người dùng] --> A[Ứng dụng OIDC hoặc SAML]
    A --> K[Keycloak]
    K -->|Tra cứu và xác thực theo cấu hình| L[LDAP / Active Directory]
    K --> D[(Dữ liệu và phiên Keycloak)]
```

Đối với luồng mật khẩu LDAP thông thường:

1. Ứng dụng bắt đầu đăng nhập qua Keycloak bằng giao thức của ứng dụng.
2. Người dùng nhập credential tại giao diện đăng nhập của Keycloak.
3. Keycloak tìm người dùng qua mô hình người dùng/provider được cấu hình.
4. Phần xác thực liên quan LDAP được thực hiện với LDAP server theo cấu hình.
5. Keycloak thực hiện các bước bổ sung của luồng, tạo phiên phù hợp và phát hành kết quả cho ứng dụng.

Điểm đáng chú ý: ứng dụng vẫn dùng OIDC hoặc SAML với Keycloak. User federation không bắt ứng dụng nghiệp vụ tự kiểm tra mật khẩu LDAP.

Keycloak có provider LDAP/AD và các chế độ nhập, chỉnh sửa, đồng bộ được mô tả tại [LDAP and Active Directory](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/user-federation/ldap.adoc).

### Credential đi qua đâu?

Trong ví dụ mật khẩu ở trên, Keycloak tham gia tiếp nhận credential để thực hiện xác thực qua provider. Vì vậy, Keycloak, đường truyền HTTPS tới nó, kết nối LDAP bảo mật và quyền của tài khoản kết nối thư mục đều nằm trong phạm vi cần bảo vệ.

Đây là mô tả luồng mật khẩu LDAP, không phải khẳng định mọi cách user federation đều bắt người dùng nhập mật khẩu tại Keycloak. Một thiết kế dùng Kerberos/SPNEGO hoặc một cơ chế provider khác có đường xác thực riêng cần được đánh giá theo cấu hình thực tế.

### Nhập hồ sơ không phải nhập mật khẩu

Khi bật Import Users, dữ liệu người dùng LDAP có thể có bản biểu diễn trong cơ sở dữ liệu Keycloak. Không được suy rằng mật khẩu LDAP đã được sao chép sang đó để Keycloak tự xác minh độc lập về sau.

Cần phân biệt việc nhập thuộc tính với việc chủ động tạo hoặc thay credential cục bộ trong một chế độ cho phép. Một credential mới do Keycloak quản lý là quyết định kiến trúc khác với việc sao chép mật khẩu gốc từ thư mục.

## 3. Identity brokering: Keycloak nhận kết quả từ IdP ngoài

Với brokering, người dùng được chuyển tới một IdP bên ngoài. IdP đó thực hiện chính sách xác thực của mình rồi trả kết quả cho Keycloak.

```mermaid
flowchart LR
    U[Người dùng qua trình duyệt] --> A[Ứng dụng OIDC hoặc SAML]
    A --> K[Keycloak broker]
    K <-->|OIDC hoặc SAML| I[IdP doanh nghiệp]
    I --> L[Kho danh tính phía sau IdP]
    K --> D[(Người dùng liên kết và phiên Keycloak)]
```

Luồng khái niệm:

1. Ứng dụng bắt đầu đăng nhập qua Keycloak.
2. Keycloak chọn hoặc cho người dùng chọn provider phù hợp.
3. Trình duyệt đi tới IdP ngoài để xác thực.
4. Keycloak nhận và kiểm tra kết quả giao thức.
5. Danh tính ngoài được nhận diện qua liên kết hiện có, hoặc đi qua chính sách tạo mới/liên kết lần đầu.
6. Keycloak áp dụng các bước bổ sung và phát hành kết quả riêng cho ứng dụng.

Cơ chế broker được mô tả trong [Integrating identity providers](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker.adoc).

Trong luồng chuyển hướng thông thường, credential upstream được cung cấp tại IdP ngoài. Keycloak tin cậy một kết quả xác thực đã được kiểm tra theo giao thức, thay vì trực tiếp xác minh mật khẩu LDAP của người đó.

IdP ngoài có thể dùng LDAP ở phía sau. Điều đó không làm kết nối OIDC/SAML giữa Keycloak và IdP trở thành một LDAP federation. Đường đi thực tế là:

```text
Ứng dụng → Keycloak → IdP ngoài → thư mục của IdP
```

## 4. So sánh theo trách nhiệm

| Tiêu chí | User federation với LDAP | Identity brokering qua OIDC/SAML |
|---|---|---|
| Điểm tích hợp trực tiếp | Kho người dùng LDAP | IdP ngoài |
| Thứ Keycloak cần từ bên ngoài | Dữ liệu người dùng và khả năng xác thực/cập nhật được provider hỗ trợ | Kết quả xác thực, claim hoặc assertion theo quan hệ tin cậy |
| Luồng giao diện điển hình | Người dùng nhập credential tại Keycloak | Người dùng được chuyển tới IdP ngoài |
| Ai xác minh mật khẩu gốc trong ví dụ thông thường? | LDAP xác minh qua quá trình Keycloak điều phối | IdP ngoài theo chính sách của nó |
| Vai trò của Keycloak đối với ứng dụng | Phát hành token/assertion và quản lý phiên của mình | Phát hành token/assertion và quản lý phiên của mình |
| Dữ liệu trong Keycloak | Phụ thuộc Import Users, mapper và chế độ lưu trữ | Có biểu diễn/liên kết người dùng theo mô hình broker được dùng |
| Cập nhật thuộc tính bên ngoài | Phụ thuộc Edit Mode, mapper và quyền LDAP | Không tự có khả năng ghi ngược vào IdP |
| MFA phía ngoài | Kết nối LDAP riêng lẻ không mang kết quả MFA của một IdP | Có thể có tín hiệu mức xác thực nếu giao thức và cấu hình cung cấp |
| Phiên ngoài cần phối hợp logout | Không có thêm phiên web IdP chỉ vì dùng LDAP | Có thể có phiên tại upstream IdP |
| Điểm phụ thuộc khi xác thực mới | LDAP và các thành phần xác thực liên quan | Endpoint và chính sách của IdP ngoài |

Bảng dùng các trường hợp điển hình để so sánh. Các tính năng như Kerberos, credential cục bộ, provider tùy chỉnh hoặc chính sách phiên có thể làm thay đổi một phần hành vi, nhưng không xóa khác biệt cơ bản giữa giao tiếp với kho người dùng và giao tiếp với IdP.

## 5. Nguồn dữ liệu gốc và mô hình lưu trữ

### 5.1. User federation có thể có dữ liệu cục bộ

Nếu bật Import Users cho LDAP, Keycloak có thể nhập người dùng khi cần hoặc qua đồng bộ được cấu hình. Một số dữ liệu do Keycloak quản lý phục vụ tính năng có thể cần lưu cục bộ.

Nếu tắt nhập người dùng, provider cung cấp dữ liệu theo mô hình được hỗ trợ và có các giới hạn về khả năng lưu thuộc tính, metadata hoặc tính năng. Không nên chọn tắt nhập chỉ vì muốn cơ sở dữ liệu “sạch hơn” mà chưa kiểm tra nhu cầu của hệ thống.

Nhập người dùng và cache cũng khác nhau. Một bản ghi được nhập là trạng thái lưu trữ theo mô hình; cache là cơ chế tăng tốc có thời hạn hoặc quy tắc vô hiệu hóa. Cả hai đều không tự biến sự phụ thuộc xác thực bên ngoài thành một cơ chế offline an toàn.

### 5.2. Brokering cũng có thể tạo người dùng trong realm

Brokering không có nghĩa Keycloak chỉ chuyển tiếp token rồi quên người dùng. Hệ thống cần mô hình tài khoản và liên kết phù hợp để gắn danh tính ngoài với quyền, dữ liệu và phiên nội bộ.

First Broker Login Flow quyết định đường tạo mới hoặc xử lý tài khoản hiện hữu khi danh tính ngoài chưa được liên kết. Tài liệu cảnh báo việc tự gộp theo dữ liệu như email có thể gây rủi ro tại [First login flow](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/first-login-flow.adoc).

### 5.3. Tách chủ sở hữu từng trường

Ví dụ hợp đồng dữ liệu:

| Dữ liệu | Chủ sở hữu có thể chọn |
|---|---|
| Mã nhân viên | Hệ thống nhân sự/thư mục doanh nghiệp |
| Email doanh nghiệp | Nguồn doanh nghiệp được kiểm soát |
| Tên hiển thị cho cộng đồng | Người dùng, nếu chính sách cho phép |
| Role quản trị ứng dụng | Quy trình phê duyệt nội bộ |
| Trạng thái membership đối tác | Nguồn đối tác tin cậy kết hợp chính sách nội bộ |
| Phương thức bổ sung tại Keycloak | Keycloak và quy trình đăng ký/khôi phục của tổ chức |

Không cho hai nguồn cùng được xem là chủ sở hữu tuyệt đối mà không có quy tắc xung đột. Một đồng bộ LDAP hoặc lần đăng nhập broker có thể ghi đè chỉnh sửa được thực hiện ở nơi khác.

## 6. Đồng bộ và quyền ghi khác nhau

### Với LDAP federation

Edit Mode ảnh hưởng cách xử lý thay đổi. Có thể hiểu ở mức định hướng:

| Chế độ | Ý nghĩa cần kiểm chứng |
|---|---|
| READ_ONLY | Không cho Keycloak cập nhật những thuộc tính/credential LDAP được quản lý theo chế độ này |
| WRITABLE | Cho phép ghi các thay đổi được hỗ trợ về LDAP khi mapper và quyền thư mục cho phép |
| UNSYNCED | Một số thay đổi được giữ tại Keycloak, không tự ghi ngược LDAP; cần quản lý sự phân kỳ |

Import Users, Edit Mode và mapper phải được xem cùng nhau. Đổi một lựa chọn không có nghĩa tất cả mapper đang tồn tại tự được cấu hình lại đúng mục tiêu mới.

Quyền ghi còn phụ thuộc tài khoản kết nối và quy tắc của LDAP. Chọn WRITABLE trong giao diện không vượt được ACL của thư mục, chính sách mật khẩu hay ràng buộc schema.

### Với identity brokering

Identity provider mapper dùng dữ liệu từ kết quả ngoài để nhập hoặc cập nhật dữ liệu theo sync mode. Điều đó không mặc định tạo một kênh quản trị ghi hồ sơ ngược về IdP.

Mapper nhận dữ liệu và protocol mapper phát hành dữ liệu cho ứng dụng là hai tầng khác nhau. Claim đã được nhập vào user chưa chắc tự xuất hiện trong mọi token của mọi client.

Tham khảo [Mapping claims and assertions](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/mappers.adoc) để đối chiếu cơ chế mapper và sync mode của provider.

### Không nhầm thời điểm cập nhật với thời điểm thu hồi quyền

Một đồng bộ theo lịch có độ trễ. Một mapper chỉ cập nhật lúc người dùng đăng nhập cũng có độ trễ. Token đã phát hành còn có vòng đời riêng.

Nếu nhân viên bị loại khỏi một nhóm lúc 10:00, cần xác định khi nào dữ liệu Keycloak thay đổi, khi nào token mới phản ánh quyền mới và token cũ còn được API chấp nhận bao lâu. Câu trả lời không thể chỉ là “đã bật federation”.

## 7. SSO và MFA không tự giống nhau

### Kết nối thư mục không mang theo phiên web của IdP

LDAP federation có thể giúp Keycloak xác thực người dùng bằng credential doanh nghiệp. Sau khi Keycloak xác thực, các ứng dụng có thể hưởng SSO qua phiên Keycloak.

Nhưng LDAP riêng lẻ không tương đương việc sử dụng phiên đăng nhập ở một IdP doanh nghiệp khác. Người dùng đã đăng nhập vào cổng IdP ngoài không mặc nhiên làm Keycloak biết phiên đó nếu Keycloak chỉ có kết nối LDAP.

Một thiết kế Kerberos/SPNEGO có thể cung cấp trải nghiệm khác nhờ cơ chế tương ứng. Cần nêu rõ phần đó trong kiến trúc, không quy tất cả cho việc “dùng AD”.

### LDAP không tự mang MFA của IdP

Nếu IdP doanh nghiệp có chính sách MFA, nối thẳng Keycloak tới LDAP không tự sử dụng chính sách hay tín hiệu MFA đó. Keycloak phải có luồng xác thực phù hợp của mình hoặc một cơ chế tích hợp được hỗ trợ khác.

Nếu broker qua IdP, có thể tận dụng kết quả xác thực mà IdP cung cấp, nhưng vẫn phải xác minh mức bảo đảm, tenant, phương thức và độ mới theo hợp đồng. Tên provider hoặc claim chèn cố định không đủ làm bằng chứng.

### Bước bổ sung trong Keycloak

Keycloak có thể yêu cầu phương thức bổ sung theo luồng của nó khi khả năng lưu credential và cấu hình hỗ trợ. Với broker, Post Login Flow là một nơi cần xem xét để thêm kiểm tra sau provider; với federation LDAP, kiểm tra nằm trong luồng xác thực phù hợp của Keycloak.

Không suy rằng cấu hình một phương thức trong realm tự áp dụng cho mọi đường đăng nhập. Cần thử cả người chưa có phương thức, phiên SSO cũ và các provider khác.

## 8. Phiên, logout và vòng đời người dùng

### LDAP federation

Trong thiết kế LDAP thuần, không có thêm một phiên web upstream IdP chỉ vì Keycloak vừa xác thực với thư mục. Logout thường tập trung vào ứng dụng và Keycloak, cùng vòng đời token.

Việc người dùng bị khóa hoặc xóa trong LDAP phải được kiểm chứng qua provider, cache và chính sách xử lý user đã nhập. Nó không tự bảo đảm mọi phiên hoặc JWT đã cấp ở ứng dụng bị vô hiệu hóa ngay.

### Identity brokering

Có thể tồn tại phiên ứng dụng, phiên Keycloak và phiên upstream. Logout cần phối hợp các giao thức mà từng bên hỗ trợ. Thoát Keycloak nhưng upstream còn phiên có thể làm lần đăng nhập tiếp theo diễn ra rất nhanh.

Tương tự, người dùng bị vô hiệu hóa ở upstream chưa chắc làm phiên Keycloak hiện hữu tự biến mất nếu không có cơ chế và chính sách nối hai sự kiện. Cần xác định rõ độ trễ thu hồi cho phép.

### Câu hỏi chung về nghỉ việc và mất quyền

Dù dùng cơ chế nào, thiết kế cần trả lời:

- Sự kiện nào làm người dùng mất quyền?
- Nguồn nào phát hiện sự kiện đó và bằng chứng được truyền bằng cách nào?
- Dữ liệu user, role/group, phiên online và quyền offline được xử lý ra sao?
- API biết thay đổi khi nào?
- Có đường đăng nhập hoặc credential khác còn hoạt động không?

Tính năng kết nối danh tính giải quyết một phần đường dữ liệu/xác thực. Quy trình quản trị vòng đời cần giải quyết toàn bộ kết quả truy cập.

## 9. Phụ thuộc vận hành và sự cố

| Sự cố | Federation LDAP | Broker qua IdP |
|---|---|---|
| Nguồn ngoài không truy cập được | Xác thực/tra cứu cần LDAP có thể thất bại | Lần đăng nhập cần upstream có thể thất bại |
| Hồ sơ đã có trong Keycloak | Không chứng minh có thể xác minh mật khẩu khi LDAP mất kết nối | Không chứng minh được phép bỏ xác thực upstream |
| Phiên Keycloak còn hợp lệ | Có thể còn được tái sử dụng theo chính sách | Có thể còn được tái sử dụng mà chưa cần quay upstream |
| Credential tích hợp hết hạn | Bind account hoặc thông tin kết nối cần sửa | Client secret/chứng chỉ hoặc cấu hình tin cậy cần sửa |
| Cấu trúc nguồn thay đổi | DN, bộ lọc, thuộc tính và mapper có thể bị ảnh hưởng | Claim, issuer, subject hoặc metadata có thể bị ảnh hưởng |
| Thời gian hệ thống lệch | Có thể ảnh hưởng TLS/Kerberos/MFA theo thành phần | Có thể làm token/assertion và phiên bị từ chối |

Không biến sự cố nguồn ngoài thành đường tự đăng nhập bằng dữ liệu cache mà chưa có chính sách và thiết kế rõ. Một bản ghi hồ sơ còn lưu không phải bằng chứng người đang truy cập đã xác thực.

### Khả năng mở rộng

LDAP federation cần đánh giá tìm kiếm, filter, số lượng user, cache, đồng bộ và quyền kết nối. Một thao tác liệt kê lớn hoặc đồng bộ dồn dập có thể tạo tải lên thư mục.

Brokering cần đánh giá độ trễ chuyển hướng, token/user-info endpoint, giới hạn phía IdP, quản lý khóa và khả năng xử lý phiên. Nó giảm nhu cầu Keycloak trực tiếp truy cập thư mục nhưng không xóa sự phụ thuộc vào hạ tầng ngoài.

Ở cả hai mô hình, nhiều node Keycloak không tự sửa một nguồn LDAP hoặc IdP đang đơn điểm lỗi. Cần xem toàn bộ chuỗi phụ thuộc và thử lỗi thực tế.

## 10. Khi nào chọn cơ chế nào?

| Nhu cầu | Hướng nên đánh giá trước |
|---|---|
| Có thư mục LDAP, muốn Keycloak làm giao diện và điều phối xác thực cho ứng dụng | User federation với LDAP |
| Có IdP doanh nghiệp đã quản lý MFA, phiên và đăng nhập tổ chức | Brokering qua giao thức IdP hỗ trợ |
| Đối tác chỉ cho dùng OIDC/SAML, không cho truy cập thư mục | Identity brokering |
| Cần đọc/ghi thuộc tính thư mục trực tiếp theo quyền được cấp | Federation LDAP với mapper/edit mode phù hợp |
| Muốn đăng nhập xã hội | Identity Providers/brokering |
| Cần người dùng vẫn xác thực ở hệ thống của đối tác | Brokering, nếu đáp ứng hợp đồng cần thiết |
| Cần nhiều nguồn người dùng trong một realm | Có thể phối hợp, nhưng phải thiết kế định danh và xử lý trùng |

Đây là điểm xuất phát để đánh giá, không phải kết luận chỉ dựa vào một dòng nhu cầu. Các ràng buộc mạng, dữ liệu, mức bảo đảm, khả năng quản trị và trách nhiệm hỗ trợ đều có thể quyết định lựa chọn cuối cùng.

### Ví dụ A: thư mục nội bộ chưa có IdP phù hợp

Doanh nghiệp có LDAP quản lý nhân viên và muốn các ứng dụng dùng OIDC thống nhất qua Keycloak. Nhóm đánh giá federation LDAP, quyền đọc tối thiểu, kết nối bảo mật, Import Users, mapper và luồng MFA của Keycloak.

Không cần yêu cầu từng ứng dụng truy cập LDAP. Ứng dụng chỉ tin Keycloak, còn việc tìm và xác thực người dùng nằm ở lớp danh tính.

### Ví dụ B: IdP doanh nghiệp đã là nơi áp dụng chính sách xác thực

Doanh nghiệp có IdP hỗ trợ OIDC/SAML, MFA và chính sách truy cập cần giữ tập trung. Nhóm đánh giá brokering để Keycloak nhận kết quả của IdP rồi phục vụ các ứng dụng nội bộ.

Cần kiểm chứng dữ liệu và mức xác thực được truyền, first login/account linking, phân quyền nội bộ, logout và người dùng bị thu hồi quyền. Chọn brokering không làm những phần này tự hoàn tất.

### Ví dụ C: nhân viên và đối tác dùng nguồn khác nhau

Một realm có thể có nguồn LDAP cho một nhóm và IdP ngoài cho nhóm khác. Nhưng tên username, email, tenant và role phải có quy tắc rõ. Không giả định Keycloak sẽ tự gộp đúng mọi tài khoản trùng email từ nhiều nguồn.

Nếu cùng một người có cả tài khoản LDAP và danh tính broker, cần quy trình liên kết có bằng chứng và kiểm thử khả năng của mô hình user đang dùng. Không dùng thao tác xóa rồi tạo lại user để né xung đột nếu ứng dụng đang gắn dữ liệu nghiệp vụ với user cũ.

## 11. Nhận diện người dùng và di chuyển giữa hai mô hình

### Định danh phải có phạm vi

Một định danh ổn định của thư mục, username, email và subject OIDC có các thuộc tính khác nhau. Với OIDC, issuer và subject cần được xem cùng nhau; email không có bảo đảm tương đương về tính duy nhất và ổn định. Tham khảo [OpenID Connect Core: Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0-errata2.html#ClaimStability).

Ví dụ mô hình khái niệm:

```text
Nguồn LDAP:
  directory: corporate-directory
  stable-directory-id: GUID-EXAMPLE-001

Danh tính broker:
  provider-alias: corporate-oidc
  issuer: https://idp.example.org
  subject: EMP-EXAMPLE-001

Danh tính ứng dụng nhận:
  issuer: realm Keycloak được ứng dụng tin cậy
  subject: giá trị Keycloak phát hành cho ngữ cảnh client tương ứng
```

Không coi ba giá trị subject/ID này mặc định bằng nhau. Cũng không lấy một email có thể thay đổi làm khóa nối dữ liệu nghiệp vụ mà không có chính sách xử lý.

### Migration cần bảo vệ tính liên tục của tài khoản

Nếu chuyển từ LDAP federation sang broker qua IdP doanh nghiệp, cần lập bản đồ liên kết nguồn cũ–danh tính ngoài–tài khoản Keycloak. Cần giữ đúng quyền, dữ liệu ứng dụng và lịch sử audit theo yêu cầu.

Kế hoạch thử nghiệm phải có người trùng email, người đổi username, user thiếu thuộc tính, người đã bị vô hiệu hóa và người có nhiều phương thức đăng nhập. Đồng thời xác định đường cũ được tắt hoặc tiếp tục tồn tại thế nào; một đường cũ còn hoạt động có thể bỏ qua chính sách mới.

Không cam kết thay kiến trúc mà ứng dụng chắc chắn không thấy thay đổi danh tính. Nếu user bị tạo lại hoặc subject được phát hành khác, ứng dụng có thể coi đó là một người dùng mới.

## 12. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu cần dùng |
|---|---|
| Nhập user LDAP là nhập cả mật khẩu LDAP | Nhập hồ sơ và xác thực credential là hai phần khác nhau |
| Broker chỉ chuyển tiếp nguyên token upstream | Keycloak kiểm tra kết quả và phát hành kết quả của mình cho client |
| Có AD thì chắc chắn phải dùng LDAP | Cần xem các dịch vụ/giao thức mà hạ tầng danh tính thực sự cung cấp |
| Có LDAP thì tự có SSO từ mọi hệ thống doanh nghiệp | SSO phụ thuộc phiên và cơ chế xác thực được tích hợp |
| IdP ngoài có MFA thì đi thẳng LDAP cũng hưởng MFA đó | Kết nối LDAP không tự mang chính sách hay bằng chứng MFA của IdP |
| Hai nguồn cùng email thì là một người dùng | Cần chính sách định danh và bằng chứng liên kết |
| Dữ liệu user có ở Keycloak thì nguồn ngoài mất kết nối vẫn đăng nhập được | Hồ sơ lưu lại không thay bằng chứng xác thực |
| Federation hoặc broker tự giải quyết deprovisioning tức thì | Cần thiết kế đồng bộ, phiên, token và xử lý thu hồi |
| Một realm nhiều nguồn tự tạo cô lập tenant | Phân quyền tenant phải được thiết kế và thực thi riêng |

## 13. Bài kiểm tra thiết kế

Một tổ chức có thư mục nhân viên, một IdP doanh nghiệp dùng thư mục đó và một đối tác chỉ cung cấp SAML. Ứng dụng học tập cần dùng OIDC với Keycloak.

Hãy vẽ hai phương án cho nhân viên: Keycloak nối LDAP trực tiếp và Keycloak broker qua IdP. Trong mỗi phương án, đánh dấu nơi người dùng nhập credential, nơi thực thi MFA, nguồn của từng thuộc tính, các phiên được tạo và đường xử lý khi nhân viên nghỉ việc.

Sau đó bổ sung IdP SAML của đối tác và trả lời:

1. Ứng dụng có cần biết LDAP hoặc SAML upstream không?
2. IdP doanh nghiệp và thư mục LDAP quản lý những trách nhiệm nào khác nhau?
3. Dữ liệu nào được lưu trong Keycloak và dữ liệu nào chỉ được nhận lúc xác thực?
4. Nếu hai nguồn trả cùng email, ai được phép quyết định liên kết?
5. Khi một nguồn ngoài ngừng hoạt động, đường truy cập nào còn được phép theo chính sách?
6. Sau khi người dùng mất quyền ở nguồn, token và phiên cũ còn tác dụng trong bao lâu?

Một thiết kế rõ ràng phải chỉ ra được bốn yếu tố: Keycloak đang kết nối với kho người dùng hay IdP, bằng chứng xác thực đi theo đường nào, nguồn nào có quyền quyết định dữ liệu và quyền truy cập, và vòng đời phiên/token được quản lý ra sao. Đó là cơ sở để chọn user federation, identity brokering hoặc phối hợp cả hai một cách có kiểm soát.