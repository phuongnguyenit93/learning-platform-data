# Lỗi liên kết tài khoản qua identity broker

Người dùng đăng nhập thành công ở nhà cung cấp danh tính bên ngoài nhưng quay về Keycloak lại gặp thông báo tài khoản đã tồn tại, không thể xác minh tài khoản hoặc liên kết với sai người dùng. Những triệu chứng này thường liên quan đến cách Keycloak nối một danh tính bên ngoài với tài khoản trong realm, nhưng cũng có thể xuất phát từ callback, dữ liệu hồ sơ hoặc luồng xác thực sau broker login.

Trong chương **Chẩn đoán và kiểm thử** của module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`, bài này trình bày cách phân loại lỗi, thu thập bằng chứng và khôi phục liên kết đúng chủ sở hữu. Phạm vi gồm cả broker OIDC lẫn SAML, tài khoản local, nguồn người dùng liên kết và môi trường nhiều tenant; không phụ thuộc ngôn ngữ hoặc framework của ứng dụng.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt lỗi xác thực ở IdP, lỗi tiếp nhận callback và lỗi liên kết tài khoản.
- Xác định đúng tài khoản Keycloak, IdP alias và định danh bên ngoài.
- Chẩn đoán xung đột email/username, first broker login flow và liên kết đã tồn tại.
- Sửa cấu hình mà vẫn giữ bằng chứng sở hữu tài khoản.
- Kiểm chứng lần đăng nhập tiếp theo, phiên đang tồn tại và quyền nghiệp vụ sau khi sửa.

Các tên tùy chọn và ví dụ trong bài tham chiếu tài liệu Keycloak 26.8.1. Hãy đối chiếu phiên bản thực tế, đặc biệt nếu ứng dụng đang dùng giao thức client initiated account linking cũ.

## 2. Liên kết tài khoản là quan hệ nào?

Một người có thể dùng nhiều cách xác thực nhưng vẫn cần đi vào cùng một tài khoản Keycloak. Ví dụ, `linh` có tài khoản local và sau đó liên kết tài khoản công ty tại IdP `corp-oidc`.

```text
Realm: workforce
Keycloak user ID: kc-user-017
Keycloak username: linh

Liên kết bên ngoài:
  IdP alias: corp-oidc
  External user ID: ext-8841
  External username: linh@corp.example
```

Các giá trị trên là dữ liệu giả. `kc-user-017` và `ext-8841` thuộc hai không gian định danh khác nhau, không được thay thế cho nhau.

| Dữ liệu | Mục đích khi chẩn đoán |
| --- | --- |
| Realm | Xác định nơi tài khoản và IdP được cấu hình |
| Keycloak user ID | Xác định tài khoản nội bộ cần liên kết |
| IdP alias | Xác định cấu hình broker nào tạo ra danh tính bên ngoài |
| External user ID | Xác định danh tính bên ngoài mà broker nhận được |
| Email/username | Dữ liệu hồ sơ hoặc đầu vào tìm ứng viên, có thể thay đổi |
| Organization/tenant | Phạm vi nghiệp vụ cần kiểm chứng riêng |

Với OIDC, hãy đối chiếu issuer và subject của bên phát hành. Chuẩn OIDC coi cặp `iss` và `sub` là định danh ổn định; email và `preferred_username` không có cùng bảo đảm về tính duy nhất hoặc ổn định. Xem [OpenID Connect Core, Claim Stability and Uniqueness](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

Với SAML, kiểm tra định danh mà cấu hình broker thực sự dùng, chẳng hạn NameID hoặc thuộc tính được chọn. Không mặc định một NameID kiểu transient sẽ ổn định qua nhiều lần đăng nhập.

Trong Keycloak, cần đối chiếu liên kết bên ngoài dưới đúng realm và đúng provider alias. Cùng một chuỗi external user ID đến từ hai IdP khác nhau không phải bằng chứng đó là cùng một người.

## 3. Khoanh vùng lỗi theo giai đoạn

```mermaid
flowchart TD
    A[Ứng dụng chuyển người dùng đến Keycloak] --> B[Chuyển tới IdP bên ngoài]
    B --> C[IdP xác thực và trả kết quả]
    C --> D[Keycloak kiểm tra phản hồi]
    D --> E{Đã có liên kết đúng?}
    E -->|Có| F[Chọn tài khoản đã liên kết]
    E -->|Chưa| G[First broker login flow]
    G --> H[Tạo tài khoản hoặc xác minh liên kết tài khoản cũ]
    H --> I[Post login và các bước bổ sung]
    F --> I
    I --> J[Keycloak trả kết quả cho ứng dụng]
```

Một lần xác thực thành công ở IdP mới chỉ chứng minh người dùng đã qua giai đoạn C. Hãy tìm giai đoạn cuối cùng đã thành công trước khi sửa cấu hình.

| Triệu chứng | Nhánh điều tra ưu tiên |
| --- | --- |
| IdP từ chối redirect URI | Cấu hình ứng dụng broker tại IdP, callback và hostname |
| Keycloak không chấp nhận phản hồi | Issuer, chữ ký, khóa, audience, thời hạn, state/phiên xác thực |
| Quay về trang bổ sung hồ sơ | Dữ liệu bắt buộc và mapper hồ sơ |
| Tài khoản cùng email/username đã tồn tại | First broker login và bằng chứng sở hữu tài khoản cũ |
| IdP báo đăng nhập được nhưng Keycloak chọn sai user | Phiên IdP hiện tại, external ID và liên kết đã lưu |
| Liên kết đúng nhưng bị yêu cầu MFA hoặc bị từ chối tiếp | Post login flow, required actions hoặc chính sách thành viên |
| Keycloak đã trả token nhưng ứng dụng vẫn lỗi | Callback ứng dụng, kiểm tra token hoặc quyền nghiệp vụ |

Tách lỗi ở giai đoạn D khỏi lỗi ở G/H giúp tránh thay first broker login flow khi nguyên nhân thật là cấu hình OIDC/SAML.

## 4. Thu thập bằng chứng đủ dùng

Trước một lần tái hiện có kiểm soát, ghi lại:

- Phiên bản Keycloak, realm, client ứng dụng và IdP alias.
- Người dùng đang thử tạo tài khoản mới, đăng nhập lại hay chủ động liên kết tài khoản.
- Keycloak user ID mong đợi, danh tính bên ngoài mong đợi và các liên kết hiện tại.
- First Login Flow và Post Login Flow đang được IdP sử dụng.
- Thời điểm xảy ra lỗi, bước cuối đã thành công và các sự kiện/log liên quan.
- Những thay đổi gần đây: mapper, alias, upstream client, issuer, NameID hoặc flow.

Trong trình duyệt, quan sát chuỗi redirect và nơi hiển thị lỗi. Hai callback cần được phân biệt:

1. Callback từ IdP về Keycloak, thường liên quan endpoint broker của alias.
2. Callback từ Keycloak về client ứng dụng sau khi hoàn tất đăng nhập.

Redirect URI đăng ký cho client ứng dụng không thay thế callback mà IdP cần dùng để trả về Keycloak. Lấy URI chính xác từ cấu hình broker của môi trường, không ghép thủ công bằng hostname nội bộ.

Khi cần thêm log trong lab, có thể đặt mức chi tiết cho đúng nhóm chức năng:

```text
bin/kc.[sh|bat] start --log-level="INFO,org.keycloak.broker:DEBUG,org.keycloak.authentication:DEBUG"
```

Đây là phần tùy chọn logging để ghép vào cấu hình khởi động phù hợp, không phải một cấu hình production hoàn chỉnh. Xem [hướng dẫn logging chính thức](https://www.keycloak.org/server/logging). Giới hạn thời gian bật DEBUG và kiểm soát quyền đọc log vì thông tin hồ sơ có thể xuất hiện trong dữ liệu chẩn đoán.

Không đính kèm authorization code, token, cookie phiên hoặc toàn bộ assertion còn hiệu lực vào báo cáo. Không phát lại URL callback cũ để thử liên tục: code và trạng thái xác thực có thể chỉ dùng một lần hoặc đã hết hạn. Hãy tạo một hành trình đăng nhập mới.

## 5. Nhánh lỗi trước khi liên kết: callback và phản hồi IdP

Nếu Keycloak chưa chấp nhận phản hồi bên ngoài, kiểm tra cấu hình giao thức trước:

| OIDC broker | SAML broker |
| --- | --- |
| Issuer và discovery đúng môi trường | Entity ID và metadata đúng bên |
| Client ID/credential của Keycloak đăng ký ở upstream | Chứng thư và cấu hình chữ ký phù hợp |
| Redirect URI của broker được upstream cho phép | ACS/Recipient/Destination phù hợp cấu hình |
| Khóa xác minh và thời hạn token | Thời hạn assertion và độ lệch đồng hồ |
| Subject và dữ liệu UserInfo nhất quán theo giao thức | NameID/thuộc tính định danh có đúng giá trị |

Một lỗi do đổi khóa IdP không được sửa bằng cách tắt kiểm tra chữ ký. Một lỗi issuer không được sửa bằng cách chấp nhận tùy ý nhiều nguồn. Hãy đối chiếu metadata, cấu hình môi trường và thời gian hệ thống.

Nếu lỗi xuất hiện sau khi đổi domain hoặc reverse proxy, kiểm tra URL công khai mà Keycloak tạo, scheme HTTPS và cấu hình proxy. Nếu chỉ xảy ra khi luân chuyển giữa các node, kiểm tra cấu hình cluster, tính nhất quán và trạng thái phiên; đừng vội quy nguyên nhân cho bản ghi liên kết.

Khi upstream đã xác thực và Keycloak đã chấp nhận phản hồi, mới chuyển sang phân tích first broker login hoặc liên kết hiện tại.

## 6. Nhánh lỗi tài khoản cùng email hoặc username đã tồn tại

### 6.1. Xung đột không tự động là lỗi cấu hình

Giả sử tài khoản local `linh` có email `linh@corp.example`, còn danh tính từ `corp-oidc` cũng trả về email đó nhưng chưa có liên kết. Keycloak cần quyết định đây là người sở hữu tài khoản cũ hay một danh tính khác chỉ có thông tin hồ sơ giống nhau.

Thông báo tài khoản đã tồn tại có thể là cơ chế ngăn chiếm tài khoản đang hoạt động đúng. Mục tiêu sửa là giúp chủ sở hữu hợp lệ chứng minh quyền sở hữu, không phải bỏ mọi bước kiểm chứng để luồng kết thúc nhanh hơn.

### 6.2. Kiểm tra First Login Flow thực sự được dùng

Trong **Identity Providers**, chọn đúng alias và xem **First Login Flow**. Sau đó kiểm tra flow trong phần **Authentication**, đặc biệt các execution và requirement.

Các thành phần thường cần đối chiếu:

| Thành phần | Ý nghĩa khi chẩn đoán |
| --- | --- |
| Review Profile | Thu thập hoặc rà soát hồ sơ đầu vào |
| Create User If Unique | Xử lý việc tạo user khi không xung đột username/email |
| Confirm Link Existing Account | Cho người dùng xác nhận ý định liên kết |
| Verify Existing Account By Email | Xác nhận liên kết qua kênh email theo cấu hình |
| Verify Existing Account By Re-authentication | Chứng minh sở hữu tài khoản hiện hữu bằng xác thực lại |

Đừng chỉ đọc tên flow. Kiểm tra requirement `REQUIRED`, `ALTERNATIVE`, `DISABLED` và vị trí subflow. Ví dụ, đặt Create User If Unique thành REQUIRED có thể làm xung đột kết thúc ở trang lỗi thay vì đi qua nhánh xử lý tài khoản có sẵn. Đây có thể là chính sách chủ động yêu cầu người dùng liên kết từ Account Console.

Khi cần điều chỉnh, sao chép flow để thử, giới hạn vào IdP thử và ghi lại binding trước đó. Sửa flow dùng chung có thể ảnh hưởng mọi IdP đang tham chiếu nó. Xem [First login flow](https://www.keycloak.org/docs/26.8.1/server_admin/#_identity_broker_first_login).

### 6.3. Xác nhận ý định khác với xác minh sở hữu

Một màn hình hỏi “bạn có muốn liên kết không?” chỉ ghi nhận lựa chọn. Nó không tự chứng minh người đang điều khiển danh tính bên ngoài sở hữu tài khoản Keycloak có sẵn.

Với xác minh qua email, kiểm tra SMTP, địa chỉ nhận thực tế, thời hạn và khả năng mở hành trình xác nhận đúng phiên. Với xác thực lại, kiểm tra người dùng có phương thức xác thực hợp lệ cho tài khoản cũ: mật khẩu, passkey, yếu tố bổ sung hoặc một IdP đã liên kết theo flow được hỗ trợ.

Nếu tài khoản cũ không có mật khẩu local vì trước giờ chỉ dùng IdP khác, yêu cầu nhập mật khẩu local có thể không phải đường phục hồi phù hợp. Cần dùng phương thức đã thiết lập hoặc quy trình hỗ trợ có xác minh, không tạo mật khẩu tùy ý cho người yêu cầu chỉ vì email trùng.

## 7. Không dùng email trùng làm bằng chứng tự liên kết

Tự liên kết theo email có thể nguy hiểm khi IdP cho phép tự khai báo email, tài khoản email bị tái sử dụng hoặc hai tổ chức có quy tắc định danh khác nhau. Ngay cả `email_verified=true` cũng phải được hiểu trong phạm vi tin cậy của bên phát hành và chính sách mà hai bên đã thống nhất.

Hãy phân biệt:

- **Trust Email:** cách Keycloak tin và xử lý trạng thái xác minh email từ IdP theo phiên bản/cấu hình.
- **First Login Flow:** cách tạo hoặc liên kết danh tính vào tài khoản hiện hữu.
- **Quyền nghiệp vụ:** những dữ liệu và thao tác tài khoản đó được phép truy cập.

Bật Trust Email không phải một kế hoạch xác minh sở hữu tài khoản local. Đổi Sync Mode thành `force` cũng không giải quyết bài toán này; sync mode chủ yếu điều khiển cập nhật thông tin được mapper đồng bộ.

Nếu phát hiện flow có **Automatically Set Existing User**, hãy đánh giá nguồn dữ liệu dùng để chọn tài khoản và các bằng chứng trước bước đó. Tài liệu Keycloak cảnh báo AutoLink nguy hiểm trong môi trường cho tự đăng ký với username/email tùy ý. Chỉ dùng thiết kế tự liên kết khi nguồn định danh và việc cấp tài khoản được kiểm soát theo một mô hình tin cậy rõ ràng.

Trong mô hình nhiều tenant, cùng domain email không tự chứng minh membership hoặc quyền vào tenant. Một tài khoản liên kết thành công vẫn phải trải qua các kiểm tra thành viên và quyền của ứng dụng.

## 8. Nhánh lỗi liên kết đã tồn tại hoặc định danh ngoài thay đổi

### 8.1. IdP đang trả về một người dùng khác

Nếu trình duyệt đã có phiên ở IdP, lần chuyển hướng có thể tiếp tục dùng tài khoản đó. Người dùng tưởng họ đang liên kết tài khoản công ty A nhưng IdP trả tài khoản B đang đăng nhập sẵn.

Đối chiếu external user ID và thông tin tài khoản hiển thị tại IdP. Dùng phiên trình duyệt thử tách biệt hoặc chức năng chọn tài khoản/xác thực lại mà IdP hỗ trợ để kiểm chứng. Không dựa riêng vào tên hiển thị trên trang ứng dụng.

### 8.2. Danh tính ngoài đã gắn với một Keycloak user khác

Nếu external ID đã thuộc một user khác trong realm, đừng xóa ngay liên kết đó để chuyển sang tài khoản người đang báo lỗi. Có thể bản ghi hiện tại là đúng, hoặc đã xảy ra một lần liên kết sai trước đó.

Lập bảng đối chiếu hai tài khoản:

```text
Tài khoản A:
  Keycloak user ID, nguồn tạo, role/group, liên kết hiện tại

Tài khoản B:
  Keycloak user ID, nguồn tạo, role/group, liên kết hiện tại

Danh tính ngoài:
  IdP alias, issuer/nguồn, external user ID, bằng chứng sở hữu
```

Trước quyết định chuyển liên kết, phải xác định tài khoản nào là tài khoản nghiệp vụ cần giữ và bằng chứng người dùng kiểm soát cả danh tính hiện hữu lẫn danh tính ngoài. Việc hai tài khoản có cùng email không thay thế bước xác minh đó.

### 8.3. Subject hoặc alias đã thay đổi

Các thay đổi như tạo lại upstream client, đổi cách cấp subject, dùng pairwise subject với cấu hình mới, đổi IdP tenant hoặc đổi NameID có thể khiến cùng một người được broker nhìn thấy như một danh tính mới.

Hãy so sánh external ID trước và sau thay đổi. Với OIDC pairwise subject, không mặc định subject của cùng người dùng giữ nguyên giữa mọi client. Nếu IdP alias được thay hoặc provider được tạo lại dưới alias khác, cũng cần đánh giá tác động đến các liên kết đã có.

Đây là bài toán migration danh tính. Cần kế hoạch mapping cũ–mới có bằng chứng và kiểm kê đầy đủ, không phải chỉ sửa email để flow tìm ra tài khoản cũ.

### 8.4. Thay tài khoản trong cùng một provider

Liên kết một tài khoản mới của cùng IdP vào user đã có liên kết cũ có thể là thao tác thay thế. Một số phiên bản/flow hỗ trợ bước **Confirm Override Existing Link** sau khi tài khoản Keycloak đã được xác định bằng cơ chế phù hợp.

Xác nhận thay thế không được đứng trước việc xác minh tài khoản đích. Cần đánh giá đường đăng nhập dự phòng, tác động của liên kết cũ và quyền truy cập còn tồn tại ở phiên đã phát hành trước đó.

## 9. Tài khoản từ LDAP và chính sách không tạo user mới

Nếu tổ chức chỉ cho người dùng đã được tạo sẵn ở nguồn quản trị đăng nhập, flow mặc định tạo tài khoản khi gặp danh tính mới có thể không phù hợp.

Kiểm tra ba điểm độc lập:

1. Tài khoản cần liên kết có tồn tại và được truy vấn đúng từ nguồn người dùng không?
2. Nguồn đó và cấu hình Keycloak cho phép ghi những dữ liệu nào?
3. First broker login được thiết kế để liên kết user có sẵn hay để tạo user mới?

Realm tắt **User Registration** không tự bảo đảm broker ngừng tạo user. Đăng ký tự phục vụ và tạo tài khoản qua IdP là hai đường cấu hình khác nhau.

Với LDAP read-only hoặc quy trình provisioning tập trung, hãy thiết kế flow dành cho tài khoản đã có và kiểm chứng phương thức xác thực lại thích hợp. Nếu log cho thấy thao tác ghi thuộc tính vào nguồn chỉ đọc thất bại, cần xác định mapper hoặc required action nào gây ghi; không kết luận mọi lỗi broker đều đến từ liên kết sai.

Một thay đổi sync mode có thể ảnh hưởng nhiều thuộc tính trên những lần đăng nhập sau. Vì vậy, thử với danh tính đại diện và kiểm tra dữ liệu trước/sau thay vì đổi hàng loạt để vượt qua một lỗi hồ sơ.

## 10. Người dùng chủ động liên kết từ Account Console hoặc ứng dụng

### 10.1. Đường liên kết khi tài khoản Keycloak đã được xác định

Một cách xử lý phù hợp cho chủ sở hữu tài khoản cũ là đăng nhập vào đúng tài khoản Keycloak bằng phương thức đã có, mở Account Console rồi thực hiện liên kết với IdP. Sau khi xác thực ở IdP, kiểm tra liên kết được ghi vào đúng Keycloak user ID.

Đường này giúp tách việc chọn tài khoản Keycloak khỏi việc xác thực danh tính ngoài. Tuy nhiên, vẫn phải kiểm chứng phiên Keycloak đang là tài khoản nào và tài khoản IdP đang được chọn là tài khoản nào.

### 10.2. Client initiated account linking theo AIA

Tài liệu 26.8.1 mô tả cơ chế Application-Initiated Action với tham số sau trong yêu cầu OIDC authentication:

```text
kc_action=idp_link:corp-oidc
```

Đây chỉ là tham số hành động, không phải một URL đăng nhập hoàn chỉnh. Ứng dụng phải dùng luồng OIDC với redirect URI và các bảo vệ tương ứng. User cần role phù hợp của client `account`, chẳng hạn `manage-account-links` hoặc `manage-account`, và client phải có phạm vi cho những role cần thiết. Xem [Client initiated account linking](https://www.keycloak.org/docs/26.8.1/server_development/#_client_initiated_account_linking).

Nếu Account Console liên kết được nhưng ứng dụng không làm được, hãy kiểm tra:

- Ứng dụng có gửi đúng `kc_action` và đúng provider alias không?
- IdP có được cấu hình và enable trong đúng realm không?
- User có role cần thiết và client có role scope mapping tương ứng không?
- Redirect URI và xử lý kết quả AIA của ứng dụng có đúng không?
- Ứng dụng có đang gọi API linking legacy thay vì cơ chế được tài liệu phiên bản khuyến nghị không?

Tài liệu 26.8.1 nêu cơ chế legacy linking bị tắt mặc định. Không áp dụng lại công thức nonce/hash của một bài hướng dẫn cũ mà chưa xác định phiên bản và lý do chọn giao thức đó.

`kc_idp_hint=corp-oidc` dùng để hướng luồng đăng nhập đến IdP, không đồng nghĩa một yêu cầu liên kết tài khoản chủ động. Nhầm hai ý định này có thể khiến ứng dụng chạy vào first broker login thay vì nối với tài khoản đang dùng.

### 10.3. Kiểm tra tùy chọn provider

**Hide on Login Page** và **Account Linking Only** có mục đích khác nhau. Nếu provider được cấu hình chỉ để liên kết, đừng dùng việc nó không hoạt động như một lựa chọn đăng nhập bình thường làm bằng chứng liên kết đã hỏng. Ngược lại, ẩn nút trên trang đăng nhập không phải cơ chế cô lập quyền quản trị hoặc giới hạn tenant.

## 11. Kiểm tra bản ghi liên kết bằng Admin REST API

Để đọc các liên kết của một user, API có endpoint:

```http
GET /admin/realms/workforce/users/kc-user-017/federated-identity
Authorization: Bearer <admin-access-token>
Accept: application/json
```

Các giá trị trên là ví dụ, cần thay bằng user ID và realm thực tế. `admin-access-token` phải thuộc danh tính được phép xem tài nguyên tương ứng.

Một bản ghi minh họa:

```json
[
  {
    "identityProvider": "corp-oidc",
    "userId": "ext-8841",
    "userName": "linh@corp.example"
  }
]
```

Trong ngữ cảnh bản ghi này, `userId` là định danh của danh tính ngoài. User ID nội bộ Keycloak nằm trong đường dẫn request. `userName` là dữ liệu khác; không dùng nó thay external ID khi sửa liên kết.

API cũng có thao tác thêm/xóa federated identity, nhưng quyền gọi API không thay thế việc xác minh chủ sở hữu. Nếu phải sửa thủ công, dùng endpoint được hỗ trợ và lưu bằng chứng trước/sau; không cập nhật trực tiếp bảng database đang chạy. Xem [Admin REST API](https://www.keycloak.org/docs-api/26.8.1/rest-api/index.html#_users).

Hủy liên kết không đồng nghĩa xóa tài khoản Keycloak. Nó cũng không phải một quy trình hợp nhất hai tài khoản, chuyển dữ liệu nghiệp vụ hoặc thu hồi tất cả phiên/token đã phát hành. Những tác động đó cần được xử lý và kiểm chứng riêng.

## 12. Ca chẩn đoán hoàn chỉnh

Triệu chứng: `linh` đăng nhập local được, đăng nhập qua `corp-oidc` thì gặp tài khoản cùng email đã tồn tại. Không có liên kết `corp-oidc` trong hồ sơ user.

Quy trình có thể thực hiện như sau:

1. Xác nhận phản hồi từ IdP được Keycloak chấp nhận; lỗi xảy ra ở first broker login.
2. Xác định Keycloak user ID của `linh`, external ID từ IdP và nguồn bằng chứng của hai phía.
3. Kiểm tra binding First Login Flow của `corp-oidc` và requirement của các execution.
4. Nếu cấu hình chủ động yêu cầu liên kết qua Account Console, giữ chính sách đó và hướng chủ sở hữu dùng đường liên kết đã xác thực.
5. Nếu flow đáng lẽ cho xác minh tài khoản có sẵn, sửa đúng nhánh bị thiếu hoặc cấu hình email/xác thực lại, thử trong phạm vi phù hợp.
6. Đọc lại federated identity của đúng user ID sau khi liên kết hoàn tất.
7. Bắt đầu một lần đăng nhập qua IdP mới và xác nhận vào cùng tài khoản Keycloak, không tạo user thứ hai.
8. Kiểm tra user có email giống nhau nhưng không chứng minh được sở hữu không thể nhận tài khoản đó.

Trong ca này, việc bật auto-link theo email hoặc gỡ bước xác minh sẽ đổi chính sách bảo mật. Một bản sửa tốt giải quyết đường liên kết cho đúng chủ sở hữu và vẫn từ chối người không đủ bằng chứng.

## 13. Ma trận kiểm chứng sau khi sửa

| Ca thử | Kết quả mong đợi |
| --- | --- |
| User mới, chưa có xung đột | Được tạo hoặc bị từ chối theo đúng chính sách provisioning |
| User local đã có, chủ sở hữu chứng minh được hai phía | Liên kết đúng Keycloak user ID |
| Email trùng nhưng không chứng minh được sở hữu tài khoản cũ | Không chiếm được tài khoản có sẵn |
| External ID đã liên kết | Đăng nhập lại vào đúng tài khoản, không tạo bản sao |
| Trình duyệt đang đăng nhập một tài khoản IdP khác | Không âm thầm chuyển liên kết ngoài ý định đã kiểm chứng |
| Provider hoặc subject thay đổi | Có đường migration rõ ràng, không tự hợp nhất dựa email |
| Tài khoản nguồn chỉ đọc | Không phát sinh thao tác ghi trái cấu hình |
| User thuộc tenant khác | Không nhận membership/quyền ngoài chính sách |
| Gỡ hoặc thay liên kết | Còn phương thức truy cập/khôi phục được phê duyệt và có xử lý phiên phù hợp |
| Liên kết đúng nhưng post login yêu cầu MFA | Vẫn phải hoàn tất chính sách xác thực bổ sung |

Không kết luận hoàn tất chỉ từ một lần quay về ứng dụng thành công. Cần xác nhận liên kết được lưu đúng, lần đăng nhập mới chọn đúng tài khoản, quyền nghiệp vụ không thay đổi ngoài ý định và các ca chiếm liên kết vẫn bị từ chối.

Báo cáo sự cố nên nêu nguyên nhân cụ thể: sai alias, external ID thay đổi, binding flow không đúng, thiếu phương thức xác minh hay ứng dụng dùng giao thức linking cũ. Kèm thay đổi đã áp dụng và bằng chứng trước/sau bằng các định danh đã được bảo vệ phù hợp. Điều quan trọng là giữ liên tục danh tính của đúng người, cùng ranh giới xác thực và phân quyền mà hệ thống đã cam kết.
