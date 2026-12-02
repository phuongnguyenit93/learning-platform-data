# Cơ sở dữ liệu, khóa, cấu hình, theme và vật liệu bí mật

Một bản sao lưu Keycloak có giá trị khi nó cho phép dựng lại hệ thống danh tính hoạt động đúng: người dùng đăng nhập được, ứng dụng xác minh token được, các nhà cung cấp danh tính vẫn kết nối được và quyền truy cập không bị thay đổi ngoài ý muốn. Một file export realm hoặc một bản dump cơ sở dữ liệu chưa tự chứng minh được điều đó.

Bài học này xác định những thành phần cần được bảo vệ trong một tập phục hồi Keycloak, cách liên kết chúng và cách kiểm chứng tính đầy đủ. Nội dung áp dụng cho Keycloak như một nền tảng quản lý danh tính tập trung, độc lập với ngôn ngữ hay framework của ứng dụng sử dụng nó.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt dữ liệu trong database với cấu hình triển khai, tài nguyên giao diện và vật liệu mật mã nằm ngoài database.
- Lập danh mục sao lưu cho realm, client, người dùng, role, group, phiên, nhà cung cấp danh tính và các phụ thuộc bên ngoài.
- Giải thích vì sao mất khóa ký, mật khẩu kho khóa hoặc quyền truy cập secret manager có thể làm bản sao database trở nên không đủ để phục hồi.
- Ghép database, cấu hình, theme, provider và phiên bản phần mềm thành một tập phục hồi có thể kiểm tra.
- Xây dựng quy trình kiểm thử phục hồi an toàn, bao gồm đăng nhập OIDC/SAML, MFA và các tích hợp danh tính.

## 2. Mô hình dữ liệu cần phục hồi

Có thể hình dung trạng thái vận hành của hệ thống như sau:

```mermaid
flowchart TD
    R[Tập phục hồi Keycloak] --> D[Cơ sở dữ liệu]
    R --> K[Khóa và vật liệu mật mã]
    R --> C[Cấu hình triển khai]
    R --> A[Theme, provider và tài nguyên]
    R --> V[Phiên bản phần mềm và schema]
    R --> E[Phụ thuộc bên ngoài]
    D --> D1[Realm, client, user, role, group]
    D --> D2[Cấu hình xác thực và dữ liệu bền vững khác]
    K --> K1[Khóa ký, TLS, truststore, HSM hoặc KMS]
    C --> C1[Hostname, proxy, database, cache, feature]
    E --> E1[LDAP, IdP, secret manager, DNS và ingress]
```

Các nhánh không độc lập. Ví dụ:

- Database chứa cấu hình một key provider, nhưng khóa riêng thực tế nằm trong một keystore hoặc hệ thống quản lý khóa bên ngoài.
- Cấu hình client còn nguyên, nhưng secret tương ứng mà ứng dụng đang dùng đã bị xoay sau thời điểm backup.
- Realm trỏ tới một theme tùy chỉnh, nhưng image phục hồi chỉ có theme mặc định.
- Database được lấy sau nâng cấp schema, trong khi image được giữ lại là phiên bản trước nâng cấp.
- Cấu hình LDAP còn nguyên, nhưng chứng thư tin cậy hoặc thông tin xác thực để bind LDAP không còn truy cập được.

Vì vậy, đơn vị phục hồi nên là một **tập phục hồi có định danh**, gồm các thành phần tương thích và bằng chứng kiểm tra của chúng. Không cần mọi thành phần được chụp đúng cùng một mili giây; cần xác định chúng có thể cùng tái tạo trạng thái mong muốn và có quy tắc xử lý chênh lệch thời điểm.

## 3. Cơ sở dữ liệu: phần lõi nhưng chưa phải toàn bộ

### 3.1 Những dữ liệu thường cần bảo vệ

Database là nguồn dữ liệu bền vững chủ yếu của Keycloak. Tùy phiên bản, tính năng và mô hình lưu trữ đang dùng, phạm vi cần kiểm kê thường bao gồm:

| Nhóm | Ví dụ | Hậu quả nếu phục hồi thiếu hoặc sai |
|---|---|---|
| Realm | Cấu hình token, session, password policy, luồng xác thực | Thay đổi hành vi đăng nhập hoặc thời hạn hiệu lực |
| Client | Redirect URI, giao thức, client scope, cấu hình xác thực client | Ứng dụng không đăng nhập được hoặc chấp nhận đích chuyển hướng sai |
| Người dùng | Hồ sơ, thuộc tính, liên kết danh tính, trạng thái tài khoản | Mất tài khoản hoặc phục hồi lại trạng thái đã lỗi thời |
| Phân quyền | Realm role, client role, group, role mapping | Cấp thiếu hoặc cấp lại quyền đã bị thu hồi |
| Credential | Dữ liệu băm mật khẩu, thông tin MFA và credential được lưu cục bộ | Người dùng không xác thực được hoặc lộ vật liệu nhạy cảm nếu backup bị đọc |
| Tích hợp | Identity provider, user federation, mapper, authentication flow | Liên kết ngoài hoặc quy tắc ánh xạ không còn đúng |
| Khóa lưu trong database | Dữ liệu của các key provider lưu khóa tại đó | Không thể ký hoặc xác minh theo trạng thái cần phục hồi |
| Dữ liệu phiên bền vững | Offline session và những loại session được lưu bền vững theo cấu hình | Mất khả năng tiếp tục một số phiên hoặc token làm mới |
| Dữ liệu sự kiện | Sự kiện quản trị và đăng nhập nếu có lưu vào database | Mất bằng chứng trong khoảng dữ liệu đã mất |

Không khẳng định mọi online session, cache hoặc dữ liệu vận hành đều nằm trong database. Cách lưu phiên thay đổi theo phiên bản và tùy chọn triển khai. Cần ghi rõ phiên nào được khôi phục, phiên nào sẽ bị mất và người dùng nào phải đăng nhập lại.

Dữ liệu audit cũng có thể đã được chuyển đến một nền tảng log riêng. Chính sách sao lưu Keycloak cần tham chiếu chính sách lưu trữ của nền tảng đó; khôi phục database không tái tạo được phần log vốn chưa từng nằm trong database.

### 3.2 Dữ liệu người dùng liên kết không nhất thiết nằm đầy đủ trong Keycloak

Với LDAP hoặc Active Directory, Keycloak có thể chỉ giữ cấu hình federation, ánh xạ, liên kết và một phần thông tin được nhập hoặc lưu cục bộ. Mật khẩu và trạng thái chính của người dùng có thể thuộc hệ thống bên ngoài.

Ví dụ, phục hồi Keycloak về 02:00 không đồng nghĩa LDAP cũng trở lại 02:00. Nếu một nhân viên bị khóa trong LDAP lúc 03:00, cần bảo đảm hệ thống sau phục hồi vẫn tuân theo trạng thái khóa hiện tại. Không được coi database Keycloak là bản sao đầy đủ của directory.

Đối với mỗi nguồn danh tính, ghi rõ:

1. Hệ thống nào sở hữu bản ghi gốc của người dùng và credential.
2. Dữ liệu nào được nhập, lưu cục bộ hoặc chỉ đọc từ bên ngoài.
3. Sau phục hồi có cần đồng bộ lại hay xóa cache có kiểm soát hay không.
4. Những thay đổi bảo mật nào phải được áp dụng lại, chẳng hạn khóa tài khoản và thu hồi quyền.

### 3.3 Đặc tính bắt buộc của một bản sao database

Một bản backup phải nhất quán theo cơ chế của hệ quản trị cơ sở dữ liệu. Dùng công cụ backup logic, backup vật lý hoặc snapshot được hệ quản trị hỗ trợ, và tuân thủ điều kiện của phương pháp đã chọn.

Snapshot đĩa không tự động đồng nghĩa với backup database nhất quán. Cần biết snapshot bao phủ những volume nào, cách hệ quản trị khôi phục sau sự cố và các file log giao dịch cần đi kèm. Sao chép một số file database đang được ghi bằng thao tác file thông thường có thể tạo một tập dữ liệu không dùng được.

Nếu sử dụng phục hồi đến một thời điểm, cần bảo vệ cả chuỗi phụ thuộc:

```text
Bản backup nền hợp lệ
        +
Chuỗi log giao dịch đầy đủ từ bản nền đến thời điểm đích
        +
Khóa hoặc credential cần để đọc và giải mã dữ liệu
        =
Khả năng phục hồi đến thời điểm đã chọn
```

Giữ một bản nền nhưng thiếu log giao dịch không đáp ứng được cam kết phục hồi đến bất kỳ thời điểm nào. Chuỗi log đầy đủ nhưng bị xóa khóa giải mã cũng không đáp ứng được cam kết đó.

### 3.4 Export realm có vai trò gì?

Export/import realm hữu ích cho di chuyển cấu hình, tạo môi trường, trao đổi cấu hình có chọn lọc hoặc một số quy trình phục hồi đã được kiểm chứng. Nó không phải mặc định thay thế cho backup đầy đủ của hệ thống đang vận hành.

Phạm vi export phụ thuộc phương thức, tùy chọn và phiên bản sử dụng. Không mặc định một bản export chứa mọi người dùng, credential, khóa, phiên, sự kiện và secret với khả năng phục hồi tương đương database. Cũng không mặc định dữ liệu export lấy trong khi hệ thống tiếp tục thay đổi là một ảnh chụp giao dịch đồng nhất của toàn hệ thống.

Có thể giữ export như một lớp hỗ trợ kiểm tra cấu hình hoặc phục dựng môi trường, nhưng chỉ công bố nó là phương án phục hồi chính khi đã chứng minh đầy đủ phạm vi dữ liệu và giới hạn chấp nhận được. Bảo vệ file export như dữ liệu nhạy cảm nếu nó chứa thông tin nhận dạng, secret hoặc cấu hình có giá trị bảo mật.

## 4. Khóa: phân biệt nơi cấu hình và nơi giữ khóa

### 4.1 Khóa ký token và assertion

Keycloak dùng khóa mật mã theo cấu hình realm để ký token hoặc thông điệp giao thức. Trong OIDC, ứng dụng có thể lấy khóa công khai từ JWKS để xác minh chữ ký. Trong SAML, chứng thư và khóa liên quan tham gia quan hệ tin cậy với các bên tích hợp.

Cần phân biệt:

- **Khóa riêng:** vật liệu cho phép ký; phải được bảo vệ và có khả năng phục hồi theo chính sách.
- **Khóa công khai hoặc chứng thư công khai:** dùng cho xác minh và phân phối tin cậy; không thể dùng để tái tạo khóa riêng.
- **Định danh khóa và metadata:** thuật toán, `kid`, trạng thái sử dụng, thứ tự ưu tiên hoặc cấu hình provider; chúng giúp bên phát hành và bên xác minh chọn khóa phù hợp.
- **Vị trí giữ khóa:** database, file keystore hoặc hệ thống bên ngoài như HSM hay dịch vụ quản lý khóa, tùy thiết kế và provider.

Nếu một key provider lưu khóa riêng trong database, backup database phù hợp là một phần quan trọng để giữ khóa đó. Nếu provider chỉ giữ tham chiếu tới file hoặc dịch vụ bên ngoài, backup database chỉ giữ lại tham chiếu. Phải có phương án phục hồi hoặc tiếp tục truy cập vật liệu thật.

Không sao lưu JWKS công khai rồi kết luận rằng đã sao lưu khóa ký. JWKS có thể giúp đối chiếu khóa và xác minh, nhưng bản công khai không thay thế khóa riêng.

### 4.2 Khóa ký khác với khóa TLS

Hai nhóm khóa phục vụ các quan hệ tin cậy khác nhau:

| Nhóm | Mục đích | Nơi có thể tồn tại |
|---|---|---|
| Khóa ký của realm | Ký token, assertion hoặc thông điệp theo giao thức | Database, keystore, provider bên ngoài |
| Khóa và chứng thư HTTPS | Bảo vệ kết nối mạng tới endpoint | Keycloak, ingress, reverse proxy, bộ cân bằng tải |
| Truststore hoặc CA tin cậy | Xác minh chứng thư của hệ thống kết nối | Image, file gắn vào container, secret store, cấu hình hệ thống |
| Khóa mã hóa của hạ tầng | Bảo vệ backup, volume hoặc database | KMS, HSM, kho quản lý khóa của nền tảng |

Một deployment kết thúc TLS tại ingress có thể không giữ khóa TLS trong container Keycloak. Khi lập danh mục, phải theo dõi tới nơi kết thúc TLS thực tế. Không dừng ở thư mục của Keycloak.

Chứng thư còn phải còn hiệu lực và phù hợp hostname khi dùng để phục hồi. Giữ file chứng thư cũ không bảo đảm nó còn sử dụng được vào ngày diễn tập hoặc ngày xảy ra sự cố.

### 4.3 Key rotation tạo ra yêu cầu về lịch sử

Xoay khóa ký tạo ra nhiều thế hệ khóa. Những token đã phát hành có thể vẫn cần khóa công khai của thế hệ cũ để xác minh trong phần thời gian còn hiệu lực.

Bản sao lưu cần giữ các thế hệ khóa theo chính sách, cùng metadata đủ để biết khóa nào đang dùng và khóa nào còn phục vụ xác minh. Không chỉ giữ một file mang tên `current-key` rồi thay thế nó sau mỗi lần xoay.

Khi phục hồi một bản cũ, có thể xuất hiện hai vấn đề:

1. Khóa mới được tạo sau thời điểm backup bị thiếu trong tập phục hồi. Token mang `kid` của khóa mới có thể không xác minh được qua metadata được phục hồi.
2. Khóa đã ngừng dùng hoặc bị thu hồi sau thời điểm backup xuất hiện trở lại trong trạng thái cũ.

Nếu nguyên nhân sự cố là lộ khóa, không phục hồi khóa bị lộ rồi đưa hệ thống trở lại phục vụ như bình thường. Kế hoạch cần kết hợp phục hồi dữ liệu với thao tác ứng phó sự cố: thay khóa, cập nhật quan hệ tin cậy, xử lý token còn hiệu lực và làm mới bộ nhớ đệm khóa ở các hệ thống liên quan theo thiết kế của chúng.

### 4.4 HSM và dịch vụ quản lý khóa

Với khóa không được phép xuất ra ngoài, không cố đưa khóa riêng vào một file backup thông thường. Phương án cần phù hợp cơ chế của hệ thống giữ khóa, chẳng hạn sao lưu bảo mật do thiết bị hỗ trợ, replication, giữ phiên bản khóa hoặc bảo đảm khả năng truy cập khóa ở vùng phục hồi.

Phải lưu được những thông tin phục hồi không phải khóa riêng, ví dụ định danh khóa, endpoint, chứng thư tin cậy, cơ chế xác thực, quyền cần thiết và người quản trị có thể mở quyền. Một khóa vẫn tồn tại trong HSM nhưng tài khoản dịch vụ phục hồi không có quyền dùng nó vẫn là một thất bại phục hồi.

## 5. Cấu hình: giữ cả giá trị, nguồn gốc và thứ tự áp dụng

### 5.1 Cấu hình tồn tại ở nhiều lớp

Không có một file cấu hình duy nhất bao phủ mọi deployment. Những nguồn thường cần kiểm kê gồm:

- File cấu hình của Keycloak và các file được nó tham chiếu.
- Biến môi trường, tham số khởi động và tham số dùng khi chuẩn bị hoặc xây dựng image.
- Manifest của nền tảng triển khai, cấu hình Helm hoặc công cụ quản lý hạ tầng nếu đang sử dụng.
- Cấu hình DNS, ingress, reverse proxy, TLS, kết nối database và mạng.
- Cấu hình cluster, cache, cơ chế phát hiện node và những tùy chọn có ảnh hưởng đến phiên.
- Cờ tính năng, cấu hình quan sát hệ thống, log, metrics và health endpoint.
- Quy tắc policy của secret manager, quyền truy cập KMS và tài khoản dịch vụ.

Realm settings và client settings phần lớn là dữ liệu ứng dụng trong database. Hostname, proxy và nhiều tùy chọn khởi động thuộc lớp triển khai. Giữ một lớp không thay thế lớp còn lại.

### 5.2 Phải khôi phục được cấu hình hiệu lực

Một file cấu hình có thể chứa đúng giá trị nhưng bị ghi đè bởi biến môi trường hoặc tham số khởi động. Vì vậy, danh mục không chỉ ghi “đã backup file cấu hình”; cần cho biết nguồn nào thắng khi có xung đột trong phiên bản và cách khởi chạy thực tế.

Ví dụ, cấu hình hostname ảnh hưởng đến issuer, redirect và metadata mà ứng dụng tin cậy. Database phục hồi thành công nhưng hệ thống khởi động với hostname nội bộ có thể làm ứng dụng từ chối token vì issuer không khớp hoặc làm luồng đăng nhập chuyển hướng sai.

Lưu một bản mô tả cấu hình hiệu lực đã được che secret là cách hỗ trợ đối chiếu. Bản mô tả này phục vụ kiểm tra; nó không thay thế nguồn cấu hình có thể triển khai lại và cũng không thay thế secret gốc được bảo quản riêng.

### 5.3 Phục dựng được hay phải sao lưu trực tiếp?

Có thể chia cấu hình và tài nguyên thành hai loại:

| Loại | Cách bảo vệ phù hợp | Điều cần chứng minh |
|---|---|---|
| Có thể tái tạo từ mã nguồn | Quản lý phiên bản, giữ dependency và quy trình build | Build vẫn tạo ra artifact tương thích, các nguồn phụ thuộc còn truy cập được |
| Phát sinh khi vận hành hoặc giữ bên ngoài mã nguồn | Backup hoặc snapshot phù hợp với hệ thống sở hữu | Phục hồi được dữ liệu và quyền truy cập tại môi trường đích |

Repository không tự động là một bản backup hoàn chỉnh. Registry có thể đã xóa image cũ; dependency có thể đổi hoặc biến mất; tài khoản phục hồi có thể không được phép đọc repository. Để rút ngắn thời gian phục hồi, thường cần giữ artifact triển khai đã xác định và thông tin nguồn tạo ra artifact đó.

## 6. Theme, provider và tài nguyên tùy chỉnh

### 6.1 Theme ảnh hưởng đến khả năng sử dụng hệ thống

Theme có thể bao gồm giao diện đăng nhập, trang tài khoản, email, thông điệp đa ngôn ngữ và tài nguyên tĩnh. Mất theme có thể gây lỗi trang, thiếu nội dung hướng dẫn MFA hoặc khiến email khôi phục tài khoản không hiển thị đúng.

Với theme tùy chỉnh, cần giữ:

- Mã nguồn hoặc gói tài nguyên đã phát hành.
- Phiên bản chính xác và checksum của artifact.
- Cách đóng gói vào image hoặc gắn vào môi trường chạy.
- Cấu hình realm chọn theme nào.
- Các tài nguyên ngoài mà theme phụ thuộc, chẳng hạn font, ảnh hoặc tên miền phục vụ tài nguyên.

Không nhúng credential vào theme hoặc mã chạy trên trình duyệt. Các tài nguyên được gửi tới trình duyệt phải được xem là có thể bị người dùng đọc. Nếu phát hiện secret trong theme, cần xử lý lộ secret chứ không chỉ mã hóa file backup.

### 6.2 Provider có thể quyết định logic xác thực

Provider tùy chỉnh có thể tham gia xác thực, xử lý sự kiện, liên kết dữ liệu người dùng hoặc xử lý khóa. Một database tham chiếu provider không có trong image phục hồi có thể làm một luồng xác thực không hoạt động.

Cần giữ artifact provider, metadata phiên bản, các phụ thuộc cần thiết và bằng chứng đã kiểm tra với phiên bản Keycloak đích. Không mặc định một provider hoạt động trên phiên bản mới chỉ vì file của nó vẫn sao chép được sang image mới.

Nếu có build image tùy chỉnh, image digest giúp xác định chính xác artifact đã chạy. Tag như `latest` không đủ để định danh một tập phục hồi, vì tag có thể trỏ đến nội dung khác theo thời gian.

### 6.3 Dữ liệu tạm và cache

Không cần backup mọi file trong một container. Cache, file tạm và một số dữ liệu sinh ra có thể được tái tạo hoặc có chính sách riêng. Sao chép toàn bộ thư mục runtime còn có thể mang theo trạng thái cũ không nên đưa vào cụm phục hồi.

Quyết định bỏ qua cần dựa trên vai trò của từng dữ liệu trong deployment thực tế. Đặc biệt, không suy luận rằng mọi dữ liệu phiên đều là cache có thể bỏ, hoặc mọi thứ trong thư mục dữ liệu đều là dữ liệu sản xuất bắt buộc sao lưu. Database phát triển nhúng trong một môi trường thử nghiệm có đặc tính khác với database sản xuất bên ngoài.

## 7. Vật liệu bí mật và quyền truy cập để phục hồi

### 7.1 Danh mục secret

Những nhóm cần được đánh giá thường gồm:

| Secret hoặc vật liệu nhạy cảm | Vì sao cần khi phục hồi | Lưu ý |
|---|---|---|
| Credential database | Kết nối tới database phục hồi | Có thể cấp credential mới nếu quy trình và quyền cho phép |
| Client secret | Cho client bí mật xác thực | Phải khớp với trạng thái mà ứng dụng và Keycloak đang dùng |
| Secret của identity provider | Kết nối với IdP bên ngoài | Phụ thuộc cả phía Keycloak và phía IdP |
| Tài khoản bind directory | Đọc hoặc đồng bộ LDAP/AD | Kiểm tra khóa tài khoản, chính sách mạng và TLS |
| Credential SMTP | Gửi email xác minh, đặt lại mật khẩu, thông báo | Kiểm thử trong kênh an toàn trước khi bật gửi thật |
| Private key, keystore và mật khẩu mở kho | Ký hoặc giải mã theo thiết kế | Cần đủ cả vật liệu và quyền mở hoặc sử dụng |
| Credential truy cập KMS/HSM/secret manager | Lấy secret hoặc sử dụng khóa | Tránh phụ thuộc vòng vào chính Keycloak đang hỏng |
| Dữ liệu credential người dùng | Phục hồi xác thực cục bộ và MFA | Có thể nhạy cảm ngay cả khi không phải mật khẩu dạng rõ |
| Tài khoản quản trị khẩn cấp | Thực hiện thao tác phục hồi có kiểm soát | Quản lý riêng, kiểm toán và giới hạn người tiếp cận |

Tùy loại secret và provider, dữ liệu thật có thể ở database, file gắn vào runtime hoặc hệ thống giữ secret bên ngoài. Không suy luận nơi lưu chỉ từ tên tham số cấu hình.

Password hash không phải mật khẩu dạng rõ, nhưng vẫn có thể bị tấn công đoán mật khẩu ngoại tuyến khi bị lấy cắp. Vật liệu OTP hoặc credential liên quan MFA cũng phải được coi là dữ liệu bảo mật cao. Đối với WebAuthn, khóa riêng của authenticator nằm ở phía thiết bị hoặc hệ thống của người dùng theo cơ chế tương ứng; backup Keycloak không sao lưu được authenticator vật lý đó.

### 7.2 Sao lưu secret hay giữ khả năng truy xuất?

Có hai mẫu thiết kế phổ biến:

1. **Secret được đưa vào gói backup đã mã hóa.** Cần quản lý khóa giải mã, người được phép mở, nhật ký truy cập và vòng đời bản sao.
2. **Backup chỉ giữ tham chiếu và phiên bản secret.** Cần bảo đảm secret manager vẫn giữ phiên bản tương ứng, có khả năng phục hồi độc lập và tài khoản phục hồi có quyền đọc.

Hai mẫu có thể kết hợp. Điều quan trọng là thử thao tác phục hồi thật. Một đường dẫn secret tồn tại trong manifest không chứng minh giá trị cũ còn tồn tại hoặc còn được phép truy cập.

Không viết secret dạng rõ vào manifest tổng hợp, báo cáo diễn tập, ticket hoặc log CI. Nếu cần đối chiếu, dùng định danh phiên bản và metadata phù hợp. Không đưa hash trực tiếp của một mật khẩu ngắn vào báo cáo để thay cho secret, vì nó vẫn có thể hỗ trợ đoán giá trị.

### 7.3 Tránh vòng phụ thuộc

Ví dụ vòng phụ thuộc gây bế tắc:

```text
Muốn phục hồi Keycloak
    -> phải lấy mật khẩu database từ secret manager
    -> đăng nhập secret manager cần Keycloak hoạt động
    -> chưa thể phục hồi Keycloak
```

Cần một đường truy cập phục hồi độc lập đã được kiểm tra, với quyền tối thiểu cần thiết và cơ chế kiểm toán. Tương tự, không đặt bản backup duy nhất và khóa giải mã duy nhất trong cùng một vùng lỗi mà không có khả năng phục hồi khác.

### 7.4 Khôi phục secret cũ có thể làm sống lại rủi ro cũ

Phục hồi database về thời điểm trước khi xoay client secret có thể làm trạng thái phía Keycloak trở lại secret cũ, trong khi ứng dụng đã dùng secret mới. Phục hồi secret manager riêng rẽ về một thời điểm khác cũng có thể tạo lỗi tương tự.

Nếu secret được xoay do nghi ngờ bị lộ, việc quay lại giá trị cũ là không chấp nhận được. Runbook cần phân biệt:

- Phục hồi kỹ thuật để dữ liệu đọc được.
- Đối chiếu trạng thái bảo mật hiện tại.
- Cấp hoặc xoay secret mới khi cần.
- Cập nhật các bên sử dụng và xác minh lại kết nối.

## 8. Ghép thành một tập phục hồi

### 8.1 Ma trận tối thiểu

Trước khi lên lịch backup, lập bảng cho từng thành phần:

| Thành phần | Chủ sở hữu | Nguồn dữ liệu chuẩn | Cơ chế bảo vệ | Bằng chứng phục hồi |
|---|---|---|---|---|
| Database Keycloak | Đội dữ liệu hoặc nền tảng | Database sản xuất | Backup và log giao dịch theo chính sách | Restore thành công, đọc dữ liệu và kiểm tra schema |
| Khóa realm | Đội IAM và quản lý khóa | Database hoặc key provider | Backup hoặc cơ chế bảo toàn khóa bên ngoài | Ký và xác minh theo khóa mong đợi |
| Cấu hình triển khai | Đội nền tảng | Repository và hệ thống triển khai | Giữ phiên bản, manifest, artifact | Khởi chạy với cấu hình hiệu lực đúng |
| Theme và provider | Đội phát triển IAM | Artifact đã phát hành | Giữ artifact, nguồn và checksum | Trang hiển thị đúng, luồng tùy chỉnh chạy được |
| Secret tích hợp | Chủ sở hữu tích hợp | Secret manager hoặc nơi lưu thực tế | Giữ phiên bản hoặc quy trình cấp lại | Kết nối thành công với bên liên quan |
| TLS và trust | Đội mạng hoặc bảo mật | Ingress, PKI, keystore | Gia hạn, cấp lại hoặc backup theo chính sách | HTTPS và xác minh chứng thư thành công |
| Nguồn danh tính ngoài | Đội directory hoặc IdP | LDAP, AD, IdP tương ứng | Chính sách riêng của hệ thống đó | Đăng nhập và ánh xạ trạng thái đúng |

Với nhiều tenant, cần ghi rõ tenant nào dùng realm nào và phụ thuộc tài nguyên chung nào. Nhiều realm nằm trong cùng một database có thể dùng chung đơn vị backup vật lý. Khả năng phục hồi toàn bộ database không mặc nhiên đem lại khả năng phục hồi riêng một tenant mà không ảnh hưởng tenant khác.

### 8.2 Manifest phục hồi

Có thể đặt một manifest cạnh tập backup để liên kết thành phần. Ví dụ dưới đây là **schema minh họa tự định nghĩa**, không phải cấu hình được Keycloak tự đọc:

```yaml
recovery_set_id: iam-prod-2026-11-30-0200
captured_at_utc: "2026-11-30T02:00:00Z"
environment: production

runtime:
  keycloak_version: "<exact-version>"
  image_digest: "sha256:<image-digest>"
  deployment_revision: "<deployment-revision>"
  provider_bundle: "<provider-bundle-version>"
  theme_bundle: "<theme-bundle-version>"

database:
  engine_version: "<database-engine-version>"
  backup_id: "<database-backup-id>"
  recovery_target_utc: "2026-11-30T02:00:00Z"
  transaction_log_chain: "<log-chain-reference>"

configuration:
  repository_revision: "<configuration-commit>"
  secret_references:
    - logical_name: database-credential
      version_reference: "<secret-version-reference>"
    - logical_name: realm-key-access
      version_reference: "<key-access-reference>"

integrity:
  artifact_checksums: "<checksum-manifest-reference>"
  backup_encryption_key_reference: "<encryption-key-reference>"

verification:
  last_restore_test: "<restore-test-reference>"
  owner: "<responsible-team>"
```

Manifest nên nằm trong phạm vi kiểm soát truy cập phù hợp. Dù không chứa secret dạng rõ, nó có thể tiết lộ cấu trúc hạ tầng, tên hệ thống, vị trí backup và định danh tài nguyên quan trọng.

Các placeholder phải được thay bằng dữ liệu thật trong hệ thống quản lý vận hành. Checksum giúp phát hiện artifact thay đổi hoặc hỏng; checksum không chứng minh dữ liệu có thể phục hồi và cũng không xác minh nguồn gốc nếu kẻ tấn công thay được cả artifact lẫn danh sách checksum. Cần bảo vệ tính toàn vẹn của manifest và dùng cơ chế xác thực nguồn gốc phù hợp với nền tảng.

### 8.3 Tính nhất quán giữa các thời điểm

Giả sử:

```text
01:00  Lưu cấu hình triển khai revision A
01:30  Xoay secret của một client
02:00  Backup database
02:15  Phát hành theme mới
```

Không thể chỉ ghi “backup lúc 02:00” và bỏ qua ba thành phần còn lại. Database 02:00 cần khớp secret sau 01:30. Theme mới lúc 02:15 có thể chưa cần cho trạng thái phục hồi 02:00, nhưng theme cũ phải còn artifact. Cấu hình A có thể vẫn hợp lệ hoặc đã thiếu một thay đổi cần thiết; cần bằng chứng từ lịch sử triển khai.

Một cửa sổ thay đổi có kiểm soát hoặc việc gắn backup với release giúp giảm mơ hồ. Nếu hệ thống phải ghi liên tục, dùng khả năng nhất quán và phục hồi của database, đồng thời ghi phiên bản các tài nguyên ngoài theo lịch sử. Không cần dừng mọi dịch vụ cho mọi phương pháp backup, nhưng không được gọi một tập thành phần là nhất quán khi chưa có cơ sở.

## 9. Bảo vệ chính các bản backup

Backup tập trung nhiều dữ liệu có giá trị: cấu hình phân quyền, dữ liệu người dùng, credential và có thể cả khóa ký. Một bản sao đầy đủ bị đánh cắp có thể tạo ra sự cố danh tính nghiêm trọng.

Các biện pháp cần gắn với hệ thống lưu trữ thực tế:

- Mã hóa khi truyền và khi lưu; quản lý khóa giải mã với vòng đời đáp ứng thời gian giữ backup.
- Tách quyền tạo backup, đọc nội dung, xóa backup và sử dụng khóa khi mô hình vận hành cho phép.
- Giữ bản sao ở vùng lỗi khác, có kiểm soát chống sửa hoặc xóa theo yêu cầu phục hồi.
- Ghi nhận truy cập và thay đổi chính sách; cảnh báo khi backup thất bại hoặc chuỗi log bị gián đoạn.
- Giới hạn thời gian lưu theo nhu cầu phục hồi và yêu cầu dữ liệu cá nhân; quản lý cả bản sao diễn tập và file export tạm.
- Kiểm tra khả năng lấy backup và mở khóa trong điều kiện tài khoản, cụm hoặc vùng sản xuất không còn hoạt động.

Không chỉ giữ khóa giải mã backup trong chính database đang được backup. Cũng không xóa khóa mã hóa cũ khi vẫn còn backup cần đọc bằng khóa đó. Thời gian giữ dữ liệu và thời gian giữ khả năng giải mã phải được thiết kế cùng nhau.

## 10. Kiểm thử tính đầy đủ bằng một lần phục hồi

### 10.1 Cô lập môi trường kiểm thử

Database khôi phục có thể chứa endpoint sản xuất, client secret, SMTP, webhook, liên kết IdP và dữ liệu thật. Trước khi cho hệ thống chạy, cần có rào chắn mạng và kế hoạch thay đổi cấu hình cho môi trường diễn tập.

Ví dụ, chặn gửi email ra ngoài, giới hạn truy cập endpoint của bên thứ ba, dùng client và người dùng kiểm thử phù hợp, đồng thời ngăn hệ thống diễn tập được truy cập như hệ thống sản xuất. Không chỉ đổi logo rồi giả định môi trường đã an toàn.

Nếu kiểm thử khả năng khôi phục khóa sản xuất, thực hiện trong môi trường được kiểm soát tương xứng. Đối với môi trường phát triển hoặc staging dùng thường xuyên, không sao chép nguyên khóa ký, secret và dữ liệu cá nhân sản xuất như một cách tạo dữ liệu thử tiện lợi.

### 10.2 Chuỗi kiểm tra đề xuất

1. **Lấy tập phục hồi:** người vận hành diễn tập truy cập được backup, manifest và tài nguyên giải mã bằng quy trình được phê duyệt.
2. **Xác minh artifact:** đối chiếu checksum, phiên bản runtime, cấu hình, theme và provider.
3. **Phục hồi database:** dùng quy trình của hệ quản trị, xác nhận thời điểm đích và tính đầy đủ của chuỗi dữ liệu.
4. **Chuẩn bị runtime tương thích:** kết hợp schema với phiên bản Keycloak phù hợp; không tự ý chạy một image mới hơn để thử mở dữ liệu.
5. **Khôi phục quyền dùng khóa và secret:** kiểm tra cả tham chiếu, phiên bản, quyền truy cập và hiệu lực của chứng thư.
6. **Khởi động với kết nối được kiểm soát:** đọc log lỗi, health và trạng thái migration trước khi kiểm tra chức năng.
7. **Thực hiện luồng danh tính:** đăng nhập, xác minh token, MFA, federation và các luồng quản trị cần thiết.
8. **Đối chiếu thay đổi bảo mật sau mốc phục hồi:** khóa tài khoản, thu hồi quyền, xoay secret, thay đổi khóa và cấu hình bị lộ.
9. **Ghi kết quả và dọn dữ liệu thử:** lưu thời gian từng bước, lỗi gặp phải, giới hạn còn lại và việc hủy các bản sao nhạy cảm.

Việc nâng cấp schema là một thay đổi riêng cần được chủ động kiểm soát. Trong một số cơ chế triển khai, chạy phiên bản mới có thể kích hoạt thay đổi database; một lần thử thiếu kiểm soát có thể làm tập dữ liệu diễn tập không còn phản ánh trạng thái trước nâng cấp. Giữ bản nguồn phục hồi bất biến để có thể bắt đầu lại.

### 10.3 Kiểm tra theo hành vi người dùng và ứng dụng

| Kiểm tra | Điều nó chứng minh | Giới hạn cần nhớ |
|---|---|---|
| Đăng nhập OIDC với client kiểm thử | Realm, user, client, luồng xác thực và redirect phối hợp được | Chưa chứng minh mọi client đều đúng |
| Lấy và xác minh token | Issuer, metadata, `kid`, khóa công khai và chữ ký nhất quán | Chữ ký hợp lệ chưa đủ để chứng minh quyền trong token đúng |
| Đăng nhập SAML nếu có sử dụng | Metadata và quan hệ tin cậy tương ứng hoạt động | Cần phối hợp endpoint và chứng thư của bên tích hợp |
| Kiểm tra role và group | Mapping và quyền của tài khoản mẫu đúng | Cần cả trường hợp được phép và bị từ chối |
| Đăng nhập bằng MFA | Credential và luồng xác thực cần thiết còn dùng được | Với WebAuthn còn phụ thuộc thiết bị hoặc authenticator |
| Đăng nhập qua LDAP hoặc IdP | Kết nối, trust và ánh xạ danh tính hoạt động | Hệ thống ngoài phải sẵn sàng và trạng thái phù hợp |
| Kiểm tra phiên theo thiết kế | Biết refresh token hoặc offline token nào còn tiếp tục được | Không mặc định mọi phiên sống qua phục hồi |
| Hiển thị theme và email mẫu | Tài nguyên và nội dung hỗ trợ người dùng đầy đủ | Email thật phải được chặn hoặc chuyển sang kênh kiểm thử |
| Thao tác quản trị khẩn cấp | Có đường điều khiển khi tích hợp ngoài lỗi | Không thay thế kiểm soát truy cập và audit |

Đối với token được phát hành trước thời điểm sự cố, không chỉ kiểm tra khả năng đăng nhập mới. Cần có chính sách rõ: loại token nào tiếp tục được chấp nhận, loại nào yêu cầu đăng nhập lại và trường hợp nào phải thu hồi. Một số ứng dụng xác minh access token tại chỗ; việc khôi phục hoặc đăng xuất ở Keycloak không tự động bảo đảm mọi access token cũ bị từ chối ngay tại mọi ứng dụng.

### 10.4 RPO và RTO phải phản ánh toàn bộ tập phục hồi

RPO thể hiện mức mất dữ liệu chấp nhận được theo thời gian; RTO thể hiện thời gian cần để khôi phục dịch vụ theo mục tiêu đã đặt. Hai chỉ tiêu này phải bao gồm phụ thuộc ngoài database.

Ví dụ, database có backup đáp ứng RPO 15 phút nhưng theme chỉ lưu trên một máy đã hỏng. Nếu không còn nguồn tái tạo theme, khả năng phục hồi giao diện có thể không đáp ứng bất kỳ mốc thời gian đã cam kết nào. Tương tự, database restore trong 20 phút nhưng phải chờ 4 giờ để được mở quyền KMS thì RTO thực tế phải tính cả 4 giờ đó.

Kết quả diễn tập nên ghi riêng thời gian lấy backup, giải mã, restore dữ liệu, dựng runtime, khôi phục tích hợp và xác minh nghiệp vụ. Cách đo này giúp tìm thành phần gây chậm thay vì chỉ báo “database đã phục hồi”.

## 11. Tình huống thực tế

Một tổ chức có ba realm cho nhân viên, đối tác và khách hàng. Hệ thống dùng một database bên ngoài, image Keycloak có theme tùy chỉnh, LDAP cho nhân viên và IdP bên ngoài cho một nhóm đối tác. TLS kết thúc tại ingress, còn một số secret được cấp từ secret manager.

Ban đầu đội vận hành chỉ giữ backup database hằng ngày. Trong lần diễn tập, database restore thành công nhưng gặp các lỗi sau:

- Realm khách hàng tham chiếu theme không có trong image mới dựng.
- Client của đối tác dùng secret đã xoay sau lần snapshot của secret manager.
- Kết nối LDAP thất bại vì truststore chưa được đưa vào môi trường phục hồi.
- Tài khoản vận hành muốn lấy secret phải đăng nhập qua Keycloak đang được phục hồi.
- Image được chọn qua tag có nội dung khác image đã chạy tại mốc backup.

Cách hoàn thiện thiết kế là gắn database backup với image digest và phiên bản theme, giữ lịch sử secret tương ứng hoặc có thủ tục cấp lại đồng bộ, bảo vệ truststore cùng cấu hình, và tạo đường truy cập khẩn cấp độc lập có kiểm toán. Sau đó diễn tập cả ba realm và ít nhất một luồng từ mỗi nguồn danh tính.

Không cần đưa mọi dữ liệu thành một file nén duy nhất. Có thể giữ chúng ở các hệ thống chuyên trách, miễn manifest liên kết được phiên bản, quyền truy cập thực tế tồn tại và phép thử phục hồi chứng minh các thành phần phối hợp đúng.

## 12. Các sai lầm thường gặp

| Sai lầm | Vì sao gây thất bại | Cách xử lý |
|---|---|---|
| Chỉ export realm rồi coi như đủ | Phạm vi dữ liệu và tính nhất quán có thể không đáp ứng phục hồi toàn hệ thống | Dùng backup database phù hợp và kiểm kê phần ngoài database |
| Chỉ giữ khóa công khai | Không thể ký bằng khóa công khai | Bảo vệ nơi giữ khóa riêng hoặc quyền dùng khóa tại dịch vụ ngoài |
| Chỉ backup file cấu hình | Bỏ sót biến môi trường, tham số, secret và nguồn ghi đè | Lưu cấu hình triển khai có phiên bản và mô tả cấu hình hiệu lực |
| Dùng tag image thay định danh bất biến | Không biết chính xác artifact sẽ khởi chạy | Giữ image digest và phiên bản provider/theme |
| Phục hồi database và secret theo hai mốc tùy ý | Secret của Keycloak và bên tích hợp có thể lệch nhau | Giữ liên kết phiên bản hoặc quy trình xoay lại đồng bộ |
| Khôi phục xong là mở mạng sản xuất ngay | Có thể gửi thông báo thật hoặc làm sống lại quyền và secret cũ | Kiểm tra trong môi trường cô lập rồi đối chiếu trạng thái bảo mật |
| Kiểm tra checksum thay cho restore | File nguyên vẹn vẫn có thể thiếu phụ thuộc hoặc không tương thích | Phục hồi và kiểm tra hành vi định kỳ |
| Bỏ qua khóa mã hóa backup | Backup còn nhưng không giải mã được | Kiểm thử truy xuất khóa và quản lý vòng đời khóa tương ứng |
| Đưa mọi tenant về một mốc mà không đánh giá tác động | Khôi phục chung có thể đảo ngược thay đổi của tenant không gặp sự cố | Thiết kế đơn vị phục hồi và quy trình hòa giải dữ liệu rõ ràng |

## 13. Bài tập áp dụng

Chọn một deployment Keycloak thực tế hoặc mô hình giả định có hai realm, một OIDC client, một SAML client, MFA và một nguồn danh tính ngoài. Lập một bản thiết kế gồm:

1. Bảng dữ liệu nằm trong database, dữ liệu bên ngoài và hệ thống sở hữu từng loại.
2. Danh sách khóa riêng, chứng thư, truststore, secret và quyền truy cập cần thiết khi phục hồi.
3. Manifest liên kết mốc backup với runtime, cấu hình, theme và provider.
4. Ba thay đổi xảy ra sau mốc backup: khóa một tài khoản, xoay client secret và xoay khóa ký. Mô tả cách bảo đảm phục hồi không vô tình hoàn tác các biện pháp bảo mật này.
5. Kịch bản kiểm thử cô lập, có cả trường hợp đăng nhập thành công và trường hợp bị từ chối vì thiếu quyền.
6. Cách đo RPO, RTO và tiêu chí quyết định hệ thống đã sẵn sàng phục vụ trở lại.

Một câu trả lời đạt yêu cầu phải giải thích được từng phụ thuộc lấy ở đâu, ai có quyền lấy, dùng với phiên bản nào và phép thử nào chứng minh nó hoạt động. “Đã có bản backup” chỉ là điểm bắt đầu; khả năng phục hồi được chứng minh bằng việc tái tạo đúng dữ liệu, quan hệ tin cậy và hành vi truy cập của toàn hệ thống danh tính.


