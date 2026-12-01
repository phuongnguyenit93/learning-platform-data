# Keycloak làm cầu nối với nhà cung cấp danh tính bên ngoài

Một doanh nghiệp có cổng nhân sự, hệ thống học tập và ứng dụng đối tác. Nhân viên đã có tài khoản tại nhà cung cấp danh tính của doanh nghiệp; đối tác lại dùng hệ thống danh tính riêng. Nếu từng ứng dụng tự tích hợp với từng nhà cung cấp, số kết nối, cách ánh xạ quyền và quy trình xử lý lỗi sẽ tăng nhanh.

Identity brokering đặt Keycloak ở giữa. Ứng dụng tích hợp với Keycloak; Keycloak thiết lập quan hệ tin cậy với các nhà cung cấp danh tính bên ngoài. Người dùng có thể xác thực ở nơi đang quản lý danh tính của họ, còn hệ thống nội bộ nhận kết quả đăng nhập và quyền theo hợp đồng do Keycloak phát hành.

Bài này thuộc chương Identity brokering trong nền tảng quản lý danh tính tập trung Keycloak. Mục tiêu là hiểu các bên tham gia, vòng đời đăng nhập, tài khoản được liên kết và những quyết định bảo mật cần có trước khi đưa một IdP bên ngoài vào hệ thống. Kiến thức áp dụng chung cho OIDC, SAML và ứng dụng dùng các ngôn ngữ hoặc framework khác nhau.

## 1. Cầu nối nằm ở đâu trong kiến trúc?

```mermaid
flowchart LR
    A[Cổng nhân sự] --> K[Keycloak realm]
    B[Hệ thống học tập] --> K
    C[Ứng dụng đối tác] --> K
    K --> I1[IdP doanh nghiệp]
    K --> I2[IdP đối tác]
    K --> I3[Nhà cung cấp đăng nhập xã hội]
```

Các mũi tên biểu diễn quan hệ tích hợp, không có nghĩa mọi gói tin đều đi trực tiếp giữa hai máy chủ. Trình duyệt thường tham gia chuyển hướng; một số bước trao đổi token diễn ra giữa các máy chủ.

Trong ngữ cảnh này:

| Thuật ngữ | Ý nghĩa |
|---|---|
| Identity provider, hay IdP | Hệ thống cung cấp kết quả xác thực và thông tin danh tính |
| Identity broker | Thành phần trung gian chấp nhận danh tính từ IdP khác và phục vụ ứng dụng của mình |
| Upstream IdP | IdP bên ngoài mà Keycloak sử dụng để xác thực người dùng |
| Downstream client | Ứng dụng tin cậy Keycloak để đăng nhập |
| Realm | Phạm vi cấu hình người dùng, client, IdP, quyền và chính sách trong Keycloak |
| Federated identity link | Liên kết giữa tài khoản Keycloak với danh tính ở một IdP cụ thể |
| Claim/attribute | Thông tin được cung cấp trong kết quả xác thực hoặc hồ sơ danh tính |

Một Keycloak có thể vừa cung cấp danh tính cho ứng dụng, vừa dùng một Keycloak khác làm upstream IdP. Vai trò phải được đọc theo từng quan hệ tích hợp, không chỉ theo tên sản phẩm.

Mô hình broker và trình tự đăng nhập tổng quát được Keycloak mô tả trong [Server Administration Guide: Integrating identity providers](https://www.keycloak.org/docs/latest/server_admin/#_identity_broker).

### Giá trị và chi phí của lớp trung gian

Brokering giúp tập trung hợp đồng đăng nhập, quy tắc ánh xạ và chính sách truy cập. Một ứng dụng mới có thể tiếp tục dùng Keycloak thay vì tự tích hợp với mọi đối tác.

Đổi lại, Keycloak trở thành thành phần quan trọng của đường đăng nhập. Cấu hình ánh xạ sai có thể ảnh hưởng nhiều ứng dụng; sự cố ở Keycloak hoặc IdP ngoài có thể ngăn tạo phiên mới. Thiết kế sẵn sàng cao, giám sát và quyền quản trị vì thế là một phần của kiến trúc broker.

## 2. Hai phía có hai vai trò giao thức riêng

| Quan hệ | Keycloak đóng vai trò gì? | Bên còn lại |
|---|---|---|
| Ứng dụng OIDC → Keycloak | OpenID Provider | Ứng dụng là OIDC client/relying party |
| Keycloak → IdP OIDC bên ngoài | OIDC client/relying party | IdP ngoài là OpenID Provider |
| Ứng dụng SAML → Keycloak | SAML Identity Provider | Ứng dụng là SAML Service Provider |
| Keycloak → IdP SAML bên ngoài | SAML Service Provider | IdP ngoài là SAML Identity Provider |

Do hai quan hệ được thiết lập riêng, ứng dụng có thể dùng OIDC với Keycloak trong khi Keycloak dùng SAML với IdP ngoài. Điều đó không có nghĩa mọi thuộc tính hay mức bảo đảm xác thực tự chuyển đổi tương đương giữa hai giao thức.

Một lỗi cấu hình phổ biến là nhầm **client ứng dụng trong Keycloak** với **client đại diện Keycloak tại upstream IdP**. Chúng có client ID, redirect URI, credential và quyền riêng.

Ví dụ:

```text
Quan hệ phía ứng dụng:
  Client trong Keycloak: learning-web
  Callback của ứng dụng: https://learn.example.org/oidc/callback

Quan hệ phía nhà cung cấp bên ngoài:
  Client tại upstream IdP: keycloak-workforce-broker
  Callback: URI broker do Keycloak hiển thị cho IdP tương ứng
```

Không đăng ký callback của ứng dụng thay cho callback broker ở IdP ngoài. Không dùng lại một client secret cho hai quan hệ chỉ vì chúng cùng tham gia một lần đăng nhập.

### Brokering khác những cơ chế nào?

| Cơ chế | Vấn đề chính được giải quyết |
|---|---|
| Identity brokering | Chấp nhận kết quả xác thực từ IdP bên ngoài và liên kết vào miền danh tính của Keycloak |
| User federation với LDAP | Kết nối kho người dùng/credential theo mô hình federation được hỗ trợ |
| Protocol mapper | Quyết định dữ liệu được đưa vào token hoặc assertion gửi cho client |
| Token exchange | Đổi token trong một quan hệ và chính sách cấp quyền cụ thể |
| Reverse proxy | Chuyển tiếp lưu lượng mạng/HTTP theo cấu hình |

Brokering không đồng nghĩa sao chép mật khẩu từ IdP ngoài vào Keycloak. Trong luồng xác thực chuyển hướng thông thường, người dùng cung cấp credential cho IdP ngoài; ứng dụng nội bộ nhận kết quả do Keycloak phát hành.

## 3. Luồng đăng nhập OIDC qua broker

Sơ đồ sau minh họa trường hợp cả hai phía dùng Authorization Code Flow:

```mermaid
sequenceDiagram
    participant U as Trình duyệt
    participant A as Ứng dụng
    participant K as Keycloak
    participant I as Upstream IdP
    U->>A: Mở tài nguyên cần đăng nhập
    A-->>U: Chuyển hướng tới authorization endpoint của Keycloak
    U->>K: Authorization request cho client ứng dụng
    K-->>U: Chọn hoặc điều hướng tới IdP ngoài
    U->>I: Authorization request cho client broker
    I-->>U: Xác thực và chấp thuận theo chính sách IdP
    U->>K: Callback broker chứa authorization code phía upstream
    K->>I: Đổi code phía upstream và kiểm tra kết quả
    K->>K: Xác định tài khoản, áp dụng flow và mapper
    K-->>U: Redirect về ứng dụng với code phía Keycloak
    U->>A: Callback ứng dụng
    A->>K: Đổi code phía Keycloak
    K-->>A: Token do Keycloak phát hành
```

Hai authorization code trong sơ đồ khác nhau. Code từ upstream dùng cho quan hệ IdP ngoài–Keycloak; code trả về ứng dụng dùng cho quan hệ Keycloak–ứng dụng. Không đưa code upstream cho ứng dụng rồi yêu cầu ứng dụng đổi tại Keycloak.

Các tham số tương quan như `state`, và các kiểm tra giao thức khác, cũng thuộc ngữ cảnh tương ứng. Ứng dụng vẫn phải bảo vệ luồng đăng nhập của mình bằng các cơ chế phù hợp như PKCE và xác minh kết quả; có broker không làm các trách nhiệm đó biến mất.

Sau khi xác thực bên ngoài thành công, Keycloak còn phải quyết định:

1. Danh tính bên ngoài đã có liên kết với người dùng nào trong realm chưa?
2. Nếu chưa có, có được tạo người dùng mới hoặc liên kết tài khoản không?
3. Dữ liệu nào được nhập hoặc cập nhật?
4. Có bước xác thực, bổ sung hồ sơ, đồng ý hoặc required action nào cần hoàn tất?
5. Quyền và dữ liệu nào được phát hành cho client đang yêu cầu?

Vì vậy, **đăng nhập upstream thành công** chưa có nghĩa **đăng nhập ứng dụng chắc chắn thành công**.

### Ứng dụng bắt đầu bằng giao thức chuẩn

Ứng dụng phải khởi động OIDC/SAML qua endpoint giao thức được hỗ trợ. Không tạo liên kết thẳng đến một URL nội bộ dưới nhánh broker hoặc login-actions để thay thế authorization request. Cách đi tắt dễ mất client context, trạng thái xác thực và các kiểm tra mà luồng chuẩn cung cấp.

Nếu cần gợi ý một IdP, Keycloak hỗ trợ `kc_idp_hint` trong yêu cầu đăng nhập phù hợp. Đây là gợi ý định tuyến theo alias đã cấu hình, không phải bằng chứng người dùng thuộc tổ chức hay được cấp quyền.

## 4. Tài khoản cục bộ và danh tính bên ngoài

Một mô hình khái niệm có thể là:

```text
Người dùng trong realm workforce:
  Keycloak user: U-1001
  username: linh
  email: linh@example.org

Danh tính được liên kết:
  IdP alias: corporate-oidc
  External subject: EMP-84217

Danh tính thứ hai, nếu chính sách cho phép:
  IdP alias: partner-saml
  External identifier: PARTNER-229
```

Đây là mô hình giải thích, không phải schema import hoặc tên trường API bắt buộc. Một người dùng Keycloak có thể có nhiều liên kết tới các nhà cung cấp khác nhau, nhưng mỗi liên kết cần được thiết lập qua quy trình đáng tin cậy.

### Định danh không phải địa chỉ email

Trong OIDC, cặp issuer và subject là cơ sở định danh ổn định trong ngữ cảnh nhà phát hành; email và tên hiển thị không có bảo đảm tương đương. Xem [OpenID Connect Core: Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0-errata2.html#ClaimStability).

Ví dụ:

```text
IdP A: iss=https://idp-a.example.org, sub=12345
IdP B: iss=https://idp-b.example.org, sub=12345
```

Hai chuỗi `sub` giống nhau không làm hai người dùng thành cùng một danh tính. Tương tự, hai IdP cùng trả một email không đủ để tự động gộp tài khoản.

Đối với SAML, cần thống nhất định danh ngoài phù hợp, có tính ổn định theo hợp đồng với IdP. Một giá trị thay đổi mỗi lần đăng nhập hoặc một thuộc tính do người dùng tùy ý sửa không phải lựa chọn tốt để duy trì liên kết lâu dài.

### Danh tính mà ứng dụng nhìn thấy

Ứng dụng OIDC dùng danh tính do Keycloak phát hành cho mình, chẳng hạn cặp `iss` và `sub` ở phía Keycloak. Không mặc định `sub` này bằng `sub` của upstream. Nếu cấu hình subject theo client hoặc pairwise subject, cũng không suy rằng mọi client đều nhận cùng một chuỗi `sub`.

Một lần thay IdP có thể giữ nguyên tài khoản Keycloak nếu liên kết được chuyển đổi an toàn. Ngược lại, xóa và tạo lại người dùng có thể làm ứng dụng nhìn thấy một danh tính mới, ảnh hưởng dữ liệu nghiệp vụ gắn với tài khoản cũ. Cần có kế hoạch migration thay vì coi đây chỉ là đổi URL đăng nhập.

## 5. First Login Flow và Post Login Flow

### First Login Flow: xử lý danh tính chưa liên kết

Khi Keycloak nhận một danh tính ngoài chưa có liên kết tương ứng, first broker login flow quyết định cách giải quyết. Luồng có thể yêu cầu xem lại hồ sơ, tạo tài khoản mới theo điều kiện hoặc chứng minh quyền kiểm soát tài khoản hiện có trước khi liên kết.

Tài liệu Keycloak cảnh báo tự liên kết tài khoản theo dữ liệu ngoài có thể tạo lỗ hổng. Tham khảo [First login flow](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/first-login-flow.adoc).

Tình huống cần cân nhắc:

```text
Trong Keycloak đã có tài khoản quản trị dùng email admin@example.org.
Một IdP ngoài trả hồ sơ có cùng email.
Hệ thống tự liên kết mà không kiểm chứng phù hợp.
Kết quả: người đăng nhập từ IdP ngoài có thể nhận tài khoản quản trị đó.
```

Vấn đề không nằm ở việc hai chuỗi email có khớp hay không. Vấn đề là IdP ngoài được phép khẳng định điều gì, ai có thể tạo hoặc thay email ở đó, và bằng chứng nào xác nhận quyền kiểm soát tài khoản đích.

Cũng không coi tắt tự đăng ký trên trang đăng nhập là bằng chứng đã cấm tạo người dùng qua broker. Phải kiểm tra chính sách của first broker login flow và điều kiện chấp nhận người dùng ngoài.

### Post Login Flow: yêu cầu bổ sung sau xác thực ngoài

Có thể cần bước kiểm tra bổ sung sau khi đăng nhập qua một IdP, ví dụ xác thực mạnh hơn hoặc một bước kiểm tra phù hợp với miền tin cậy của hệ thống. Post login flow là nơi cần xem xét cho các yêu cầu áp dụng sau lần xác thực qua provider đó.

Phân biệt hai mục đích:

| Nhu cầu | Luồng cần đánh giá |
|---|---|
| Thiết lập liên kết lần đầu, xử lý trùng tài khoản | First Login Flow |
| Thực hiện kiểm tra bổ sung sau đăng nhập qua provider | Post Login Flow |
| Buộc người dùng hoàn tất một hành động trên tài khoản | Required action phù hợp |

Không đặt một bước chỉ trong first login rồi kỳ vọng nó sẽ được kiểm tra lại mỗi lần đăng nhập. Đồng thời, nếu người dùng đang có phiên SSO Keycloak và truy cập thêm ứng dụng, có thể không có lần chuyển hướng mới tới IdP; yêu cầu tái xác thực cần được thiết kế ở mức luồng và phiên tương ứng.

## 6. Ánh xạ dữ liệu qua hai ranh giới

Có hai phép ánh xạ cần phân biệt:

```text
Claim/attribute từ IdP ngoài
        ↓ Identity provider mapper
Thuộc tính, role hoặc thông tin người dùng trong Keycloak
        ↓ Protocol mapper và client scope phù hợp
Claim trong token hoặc attribute trong assertion cho ứng dụng
```

Một thuộc tính đã được nhập vào người dùng không có nghĩa mọi client tự nhận thuộc tính đó. Một claim có trong token ứng dụng cũng không nhất thiết được sao chép nguyên trạng từ IdP ngoài.

Ví dụ hợp đồng dữ liệu do tổ chức thiết kế:

| Dữ liệu ngoài | Quy tắc nội bộ đề xuất | Dữ liệu cho ứng dụng |
|---|---|---|
| `department=learning` từ IdP nhân sự tin cậy | Lưu phòng ban theo nguồn nhân sự được chỉ định | Chỉ cấp claim phòng ban cho client cần dùng |
| Nhóm đối tác `partner-reader` | Ánh xạ sang role giới hạn trong phạm vi đối tác | Client ứng dụng nhận quyền đọc phù hợp |
| `email` | Cập nhật theo chính sách nguồn và kiểm chứng | Email dùng để hiển thị hoặc liên hệ, không thay khóa danh tính |
| Chuỗi ngoài `admin=true` | Không tự cấp quyền quản trị chỉ vì có giá trị này | Không phát hành thành quyền đặc biệt nếu chưa có quy tắc được phê duyệt |

Mỗi thuộc tính cần có chủ sở hữu dữ liệu: IdP ngoài, quản trị viên Keycloak hay người dùng. Nếu nhiều nguồn cùng được phép ghi, lần đăng nhập có thể ghi đè một chỉnh sửa vừa được thực hiện trong Keycloak.

Keycloak hỗ trợ cấu hình mapper và sync mode như nhập dữ liệu lúc đầu hoặc cập nhật ở các lần đăng nhập sau theo khả năng mapper. Xem [Mapping claims and assertions](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/mappers.adoc).

Đồng bộ khi đăng nhập không phải đồng bộ liên tục. Nếu một người bị xóa nhóm ở upstream nhưng chưa đăng nhập lại, không được mặc định dữ liệu và token đã phát hành ở phía Keycloak đã cập nhật ngay.

### Nguyên tắc cấp quyền

Xác thực trả lời người dùng đã được bên nào xác thực. Phân quyền trả lời người đó được làm gì trong hệ thống này. Chỉ ánh xạ quyền từ những nguồn được phép khẳng định quyền tương ứng, giới hạn vào role/group cần thiết và kiểm thử cả việc thu hồi.

Một IdP đối tác có thể được tin cậy để xác nhận người dùng đối tác nhưng không được tin cậy để cấp role quản trị realm. Độ tin cậy không phải một lựa chọn bật/tắt cho mọi dữ liệu.

## 7. Thiết lập quan hệ tin cậy theo giao thức

### OIDC upstream

Các đầu vào chính thường gồm issuer hoặc metadata discovery tin cậy, authorization/token endpoint, thông tin xác thực client broker, redirect URI và nguồn khóa xác minh. Cần kiểm tra chữ ký, issuer, audience và các điều kiện giao thức tương ứng.

Chi tiết cấu hình provider OIDC nằm trong [OpenID Connect identity providers](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/oidc.adoc).

Không tắt kiểm tra chữ ký hoặc issuer để vượt lỗi tích hợp. Phải tìm nguyên nhân ở metadata, client, khóa, thời gian hoặc request. Cũng cần phân biệt chứng chỉ HTTPS với khóa ký token: chúng bảo vệ hai lớp khác nhau.

### SAML upstream

Hai bên cần thống nhất entity ID, endpoint SSO, endpoint nhận phản hồi, khóa/chứng chỉ ký, định danh người dùng và yêu cầu liên quan đến binding hoặc chữ ký. Metadata hỗ trợ trao đổi cấu hình nhưng vẫn phải đến từ một nguồn được tin cậy.

Tham khảo [SAML identity providers](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/saml.adoc) để đối chiếu các trường và hành vi của phiên bản sử dụng.

Không lấy một chứng chỉ xuất hiện trong phản hồi bất kỳ rồi coi đó là khóa tin cậy. Mối quan hệ tin cậy phải được thiết lập trước; phản hồi đăng nhập phải được kiểm tra theo quan hệ đó.

### Email và mức bảo đảm xác thực

Cấu hình Trust Email, thông tin `email_verified` và sync mode có thể ảnh hưởng trạng thái xác minh email trong Keycloak. Chỉ bật niềm tin này khi hiểu quy trình xác minh của provider và ai có quyền thay đổi dữ liệu. Các lựa chọn chung của provider được mô tả tại [General IdP configuration](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/configuration.adoc).

Không suy rằng email đã xác minh đồng nghĩa người dùng đã dùng MFA. Tương tự, tuyên bố của IdP rằng nó có MFA không bảo đảm mọi phiên đều đạt mức bảo đảm ứng dụng yêu cầu.

Nếu có yêu cầu về MFA, thời gian xác thực hoặc độ mạnh của phương thức, cần thiết lập hợp đồng tín hiệu giữa hai phía, kiểm tra các claim/context được hỗ trợ và cách Keycloak phát hành kết quả cho client. Việc sao chép một chuỗi `acr` hoặc `amr` vào token chưa tự chứng minh chính sách xác thực đã được thực thi.

## 8. Quy trình cấu hình một tích hợp đầu tiên

Ví dụ dùng realm thử nghiệm `workforce-lab`, client ứng dụng `learning-web` và provider alias `corporate-oidc`.

1. **Xác định hợp đồng.** Ghi rõ nhóm người dùng được vào, định danh ngoài ổn định, thuộc tính cần lấy, quy tắc liên kết và nơi quản lý credential.
2. **Chuẩn bị ứng dụng phía Keycloak.** Cấu hình client theo OIDC/SAML phù hợp, redirect URI hoặc endpoint ứng dụng chính xác và quyền cần thiết.
3. **Tạo provider trong đúng realm.** Tại Identity Providers, chọn loại provider phù hợp; nhập cấu hình từ nguồn tin cậy và chọn alias có chủ đích.
4. **Đăng ký quan hệ ở upstream.** Dùng chính URI broker mà Keycloak hiển thị cho provider, cùng các endpoint/metadata tương ứng. Không suy callback từ trí nhớ nếu môi trường có proxy hoặc context path.
5. **Thiết lập kiểm tra tin cậy.** Đối chiếu issuer/entity ID, khóa ký, endpoint HTTPS, credential client và quá trình thay khóa.
6. **Chọn flow và mapper.** Bắt đầu với quyền tối thiểu, quy tắc liên kết được kiểm chứng và chính sách đồng bộ dữ liệu rõ ràng.
7. **Thử người dùng mới và người dùng đã tồn tại.** Kiểm tra tài khoản được tạo/liên kết đúng, không sinh bản trùng ngoài ý muốn và không chiếm tài khoản cũ.
8. **Kiểm tra kết quả ở ứng dụng.** Xác minh issuer, audience, subject và quyền mà ứng dụng thực nhận; không chỉ nhìn trang báo đăng nhập thành công.
9. **Thử lỗi và vận hành.** Bao gồm callback sai, hết phiên, từ chối đăng nhập, thiếu claim, thay khóa, upstream không truy cập được và logout.

Giữ alias ổn định trong vòng đời tích hợp. Đổi alias có thể tác động URI, cấu hình định tuyến và liên kết đang có; đó là thay đổi cần có kế hoạch kiểm thử và migration.

Nếu mục tiêu chỉ là đăng nhập, không bật lưu token upstream một cách mặc định theo thói quen. Khả năng lưu hoặc cho đọc token ngoài cần một yêu cầu riêng, đánh giá quyền và thời hạn lưu. Token upstream không phải thứ ứng dụng tự động cần nhận để chứng minh nó đã đăng nhập qua Keycloak.

## 9. Phiên, đăng xuất và thu hồi có nhiều lớp

Sau một lần đăng nhập có thể tồn tại:

```text
Phiên ứng dụng
Phiên SSO Keycloak
Phiên tại upstream IdP
Token do Keycloak phát hành
Token upstream nếu được sử dụng hoặc lưu theo cấu hình
```

Đăng xuất khỏi ứng dụng chưa chắc kết thúc phiên Keycloak. Kết thúc phiên Keycloak chưa chắc kết thúc phiên upstream nếu giao thức hoặc cấu hình không hỗ trợ liên kết logout đầy đủ. Nếu phiên upstream còn sống, lần đăng nhập tiếp theo có thể diễn ra nhanh mà không yêu cầu nhập lại credential.

Cần lập bảng hành vi mong muốn cho từng hướng:

| Sự kiện | Câu hỏi phải trả lời bằng kiểm thử |
|---|---|
| Người dùng bấm đăng xuất ở ứng dụng | Những phiên nào bị kết thúc? |
| Quản trị viên thu hồi phiên Keycloak | Ứng dụng và API nhận biết khi nào? |
| Người dùng bị vô hiệu hóa ở upstream | Phiên hoặc token đang có ở Keycloak còn dùng được bao lâu? |
| Provider bị tắt hoặc liên kết bị gỡ | Đường đăng nhập mới và phiên cũ thay đổi thế nào? |
| Quyền bị thay đổi ở upstream | Khi nào thay đổi đến dữ liệu Keycloak và token ứng dụng? |

Không coi mỗi lần refresh token Keycloak là một lần bắt buộc kiểm tra lại upstream. Chính sách phiên, đồng bộ và thu hồi phải xác định độ trễ chấp nhận được, đặc biệt với tài khoản đặc quyền hoặc người rời tổ chức.

### Sẵn sàng cao không loại bỏ phụ thuộc upstream

Nhiều node Keycloak giúp giảm một số rủi ro hạ tầng của broker, nhưng đăng nhập mới vẫn có thể phụ thuộc DNS, TLS, endpoint của IdP và kết nối mạng. Khi upstream không khả dụng, không tự động chuyển sang mật khẩu yếu hơn hoặc tạo tài khoản mới để vượt lỗi.

Đường truy cập khẩn cấp cho quản trị viên, nếu cần, phải được thiết kế riêng, giới hạn quyền, giám sát và kiểm thử. Không biến nó thành đường vòng công khai cho mọi tài khoản.

## 10. Nhiều tenant và lựa chọn provider

Một realm có thể cấu hình nhiều IdP, nhưng cấu hình nhiều provider không tự tạo ranh giới phân quyền giữa các tenant. Cần xác định người dùng nào được dùng provider nào và được vào tài nguyên của tenant nào.

Một ví dụ:

```text
Provider partner-a xác thực thành công một người dùng.
Người dùng nhận một tài khoản trong realm chung.
Ứng dụng phải kiểm tra quyền vào tenant A.
Không được cho vào tenant B chỉ vì cả hai tenant dùng chung realm.
```

Email domain có thể hỗ trợ gợi ý định tuyến, nhưng người dùng nhập `@partner-a.example` không tự chứng minh họ là thành viên đối tác A. Quyền cần dựa trên dữ liệu được xác minh và chính sách của tổ chức.

Ẩn provider khỏi trang đăng nhập là thay đổi hiển thị. Không coi việc ẩn nút là chính sách cấm sử dụng nếu vẫn có đường yêu cầu provider. Các gợi ý định tuyến phải được kiểm tra cùng điều kiện chấp nhận danh tính và quyền tài nguyên.

Lựa chọn một realm cho mỗi tenant hay nhiều tenant trong một realm còn phụ thuộc yêu cầu cô lập, quản trị và vận hành. Dù chọn mô hình nào, cần lập rõ quan hệ tenant–provider–client–role thay vì suy từ tên hiển thị.

## 11. Chẩn đoán lỗi theo ranh giới

| Triệu chứng | Ranh giới nên kiểm tra |
|---|---|
| Upstream báo redirect URI không hợp lệ | Đăng ký client broker, hostname và URI callback thực tế |
| Upstream xác thực xong nhưng Keycloak từ chối | Chữ ký, issuer/entity ID, audience, thời gian và trạng thái luồng |
| Keycloak hỏi liên kết tài khoản | Danh tính ngoài chưa có liên kết và đang đi qua first login flow |
| Người dùng mới bị tạo trùng | Định danh ngoài, alias, quy tắc liên kết và lịch sử thay đổi |
| Ứng dụng nhận thiếu claim | Mapper phía IdP, dữ liệu người dùng, client scope và protocol mapper |
| Đăng nhập được nhưng không có quyền | Ánh xạ role/group và kiểm tra phân quyền ứng dụng |
| Thay quyền ở upstream chưa có hiệu lực | Sync mode, thời điểm đăng nhập, phiên và token đã phát hành |
| Logout xong đăng nhập lại ngay | Phiên Keycloak/upstream còn tồn tại hoặc hành vi SSO được thiết kế |
| Chỉ lỗi ở một node | Cấu hình triển khai, kết nối mạng, thời gian và trạng thái cụm |

Thu thập realm, provider alias, client, thời điểm, mã tương quan và loại lỗi từ nguồn được bảo vệ. Không đưa authorization code, token, assertion SAML đầy đủ hoặc client secret vào ticket công khai.

Giải mã một token chỉ giúp quan sát nội dung; nó không thay kiểm tra chữ ký và điều kiện giao thức. Khi thử nghiệm, chỉ dùng dữ liệu và công cụ được phép, không tải token thật lên trang phân tích công khai.

## 12. Bài thực hành thiết kế và tiêu chí hoàn thành

Hãy thiết kế tích hợp cho một hệ thống học tập có nhân viên và đối tác:

- Nhân viên dùng IdP doanh nghiệp, đối tác dùng IdP riêng.
- Hai nhóm cùng dùng ứng dụng OIDC `learning-web`.
- Quyền quản trị khóa học chỉ đến từ quy trình nội bộ được phê duyệt.
- Tài khoản có cùng email từ hai IdP không được tự động gộp chỉ vì email trùng.
- Người dùng không còn thuộc tổ chức phải mất quyền trong một thời gian đã được định nghĩa.

Tài liệu thiết kế cần trả lời được:

1. Keycloak đóng vai trò nào ở mỗi kết nối và ứng dụng tin issuer nào?
2. Callback của ứng dụng khác callback broker ở đâu?
3. Dùng định danh nào để duy trì liên kết với từng IdP?
4. Điều kiện tạo mới hoặc liên kết tài khoản hiện có là gì?
5. Nguồn nào được phép ghi từng thuộc tính và cấp từng role?
6. Bước MFA hoặc tái xác thực được thực thi ở đâu, với bằng chứng nào?
7. Đăng xuất, vô hiệu hóa người dùng và thay quyền có hiệu lực sau bao lâu?
8. Điều gì xảy ra khi một upstream bị lỗi hoặc thay khóa ký?

Kiểm thử ít nhất người dùng mới, người dùng đã liên kết, trùng email, thiếu thuộc tính, bị vô hiệu hóa, thay nhóm, truy cập sai tenant và logout nhiều lớp. Chỉ kiểm thử nút đăng nhập thành công chưa đủ để xác nhận một tích hợp broker an toàn.

Khi đọc một luồng brokering, hãy theo dõi riêng ba dòng thông tin: ai đã xác thực người dùng, danh tính đó được gắn với tài khoản nào trong Keycloak, và quyền nào được phát hành cho ứng dụng. Ba quyết định này phối hợp với nhau nhưng phải có căn cứ và chính sách riêng.