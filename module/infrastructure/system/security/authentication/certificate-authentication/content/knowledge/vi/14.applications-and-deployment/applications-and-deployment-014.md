# Phân biệt VPN IKE, EAP-TLS và xác thực bằng chứng chỉ của SSH

VPN dùng IKE, truy cập mạng dùng EAP-TLS và đăng nhập SSH có thể cùng dựa trên chứng chỉ hoặc khóa công khai, nhưng chúng giải quyết các bài toán ở những lớp khác nhau. IKE thương lượng và xác thực các liên kết bảo mật IPsec; EAP-TLS là một phương thức xác thực thuộc khung EAP, thường dùng trong kiểm soát truy cập mạng và cũng có thể được mang bên trong IKEv2; SSH xác thực máy chủ hoặc người dùng trong một phiên quản trị từ xa. Các cơ chế này không phải ba cách gọi khác nhau của cùng một giao thức.

Điểm dễ nhầm là cả ba đều có thể sử dụng chữ ký số và khóa công khai. Tuy vậy, định dạng chứng chỉ, dữ liệu được ký, bên xác minh, cách ánh xạ danh tính và chính sách cấp quyền khác nhau. Chứng chỉ X.509 dùng trong IKE hoặc EAP-TLS không tự động tương thích với chứng chỉ SSH. Một CA được tin cậy cho VPN cũng không mặc nhiên được tin cậy để xác thực người dùng SSH.

Bài học này so sánh vai trò, luồng xác thực, mô hình tin cậy và rủi ro triển khai của VPN IKE, EAP-TLS và xác thực chứng chỉ SSH. Nội dung tập trung vào nguyên tắc giao thức và bảo mật tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Ba cơ chế giải quyết ba phạm vi khác nhau

Trước khi so sánh chi tiết, cần xác định lớp mà mỗi cơ chế bảo vệ.

| Cơ chế | Phạm vi chính | Bên thường được xác thực | Kết quả trực tiếp |
|---|---|---|---|
| IKE cho VPN IPsec | Thiết lập và quản lý Security Association cho IPsec | Hai peer IKE, chẳng hạn gateway với gateway hoặc thiết bị người dùng với gateway | IKE SA và một hoặc nhiều Child SA được thương lượng |
| EAP-TLS | Xác thực một peer qua phương thức EAP dùng TLS | EAP peer và EAP server; mức xác thực hai chiều phụ thuộc profile và luồng TLS | Kết quả EAP và vật liệu khóa phục vụ kiểm soát truy cập mạng |
| SSH certificate authentication | Xác thực máy chủ SSH hoặc người dùng SSH trong một phiên SSH | SSH client xác minh host; SSH server xác minh user | Danh tính host/user được chấp nhận trong phiên SSH |

IKE là giao thức quản lý khóa cho IPsec. Nó xác thực các peer và thương lượng tham số để tạo các SA bảo vệ lưu lượng IP. EAP là một khung mang phương thức xác thực; EAP-TLS là một phương thức trong đó TLS cung cấp xác thực và thiết lập vật liệu khóa. SSH là giao thức truy cập từ xa, trong đó xác thực host và user là các bước riêng của phiên SSH.

### Một kiến trúc có thể kết hợp IKE và EAP-TLS

Trong VPN truy cập từ xa, IKEv2 có thể thiết lập phiên với gateway, trong khi người dùng được xác thực bằng EAP-TLS bên trong trao đổi IKEv2. Gateway có thể chứng minh danh tính của nó bằng chứng chỉ IKE; người dùng có thể được xác thực bởi EAP-TLS thông qua máy chủ xác thực phía sau. Vì vậy, IKE và EAP-TLS có thể là các thành phần phối hợp trong một giải pháp VPN.

SSH thường là một kênh truy cập quản trị khác, ví dụ người vận hành đăng nhập vào máy chủ sau khi mạng đã được kết nối. Chứng chỉ SSH của người dùng không thay thế chứng chỉ IKE hoặc chứng chỉ EAP-TLS chỉ vì cùng một cá nhân sử dụng chúng.

## 2. IKE trong VPN IPsec

IKE (Internet Key Exchange) thương lượng các tham số mật mã, xác thực các peer và thiết lập Security Association để IPsec bảo vệ lưu lượng. Trong triển khai mới, IKEv2 là phiên bản thường được dùng; chi tiết thông điệp và xác thực của IKEv1 khác, vì vậy không nên áp dụng nguyên trạng sơ đồ IKEv2 cho IKEv1.

### IKEv2 làm những việc gì?

- Thương lượng phiên bản, thuật toán và tham số trao đổi khóa.
- Thiết lập bí mật chung và khóa phiên thông qua trao đổi Diffie-Hellman cùng các giá trị ngẫu nhiên.
- Xác thực danh tính hai peer theo phương thức được cấu hình.
- Thương lượng Child SA, traffic selector và tham số bảo vệ lưu lượng IPsec.
- Hỗ trợ tạo lại, cập nhật và xóa SA trong vòng đời kết nối.

IKEv2 thường có hai giai đoạn trao đổi chính. IKE_SA_INIT thương lượng các tham số ban đầu và thực hiện trao đổi khóa. IKE_AUTH xác thực các peer, thương lượng cấu hình và thiết lập Child SA ban đầu. Các thông điệp sau đó có thể quản lý hoặc thay đổi SA theo vòng đời.

### Xác thực bằng chứng chỉ trong IKEv2

Một peer có thể dùng chữ ký số để chứng minh quyền kiểm soát khóa riêng tương ứng với chứng chỉ. Trong luồng xác thực, peer gửi thông tin định danh, chứng chỉ cần thiết và dữ liệu xác thực AUTH. Bên kia xác minh chữ ký theo phương thức IKE, kiểm tra chứng chỉ và ánh xạ danh tính theo chính sách.

Với xác thực chữ ký, chứng chỉ thường được truyền trong payload CERT; CERTREQ có thể nêu CA mà peer yêu cầu hoặc chấp nhận để hỗ trợ lựa chọn chuỗi chứng chỉ. Danh sách CA trong CERTREQ là tín hiệu giao thức cho việc lựa chọn chứng chỉ. Nó không tự thay thế trust store, không tự chứng minh đường dẫn hợp lệ và không cấp quyền truy cập.

Bên xác minh cần kiểm tra:

- Đường dẫn chứng chỉ đến trust anchor được cấu hình.
- Thời hạn, chữ ký, thuật toán và ràng buộc CA.
- Key Usage, Extended Key Usage và profile phù hợp với xác thực IKE.
- Trạng thái thu hồi theo chính sách.
- Danh tính IKE trong payload ID có khớp với danh tính được chứng chỉ đại diện không.
- Chữ ký AUTH có hợp lệ với khóa công khai và ngữ cảnh IKE hiện tại không.

### IKE ID và danh tính trong chứng chỉ

IKE có các loại định danh như địa chỉ IP, FQDN, user FQDN hoặc định danh khác theo giao thức. Bên nhận phải kiểm tra quan hệ giữa ID được khai báo trong trao đổi IKE và thuộc tính trong chứng chỉ theo quy tắc cấu hình. Không nên chỉ kiểm tra CA rồi bỏ qua sự phù hợp của ID.

Ví dụ, gateway có thể được xác thực bằng chứng chỉ chứa tên vpn.partner.example. Nếu peer khai một ID không phù hợp hoặc chứng chỉ không đại diện cho gateway mong đợi, đường dẫn CA hợp lệ vẫn chưa đủ để chấp nhận danh tính.

### Xác thực trực tiếp và EAP trong IKEv2

IKEv2 hỗ trợ nhiều phương thức xác thực. Trong một cấu hình, cả hai peer có thể xác thực bằng chữ ký dựa trên chứng chỉ. Trong một cấu hình truy cập từ xa khác, gateway có thể xác thực bằng chứng chỉ trong khi initiator được xác thực qua EAP. EAP-TLS có thể là phương thức EAP được dùng cho người dùng.

Cần đọc cấu hình và luồng xác thực thực tế để xác định ai được xác thực bởi IKE AUTH và ai được xác thực bởi EAP. Không nên suy ra rằng cứ có chứng chỉ trong kết nối VPN thì chứng chỉ đó đang được dùng theo cùng một cơ chế.

## 3. EAP-TLS trong kiểm soát truy cập mạng

EAP (Extensible Authentication Protocol) là khung cho phép các phương thức xác thực khác nhau trao đổi thông điệp giữa peer, authenticator và authentication server. EAP-TLS là phương thức sử dụng TLS để thực hiện xác thực và thiết lập vật liệu khóa.

EAP-TLS thường xuất hiện trong kiểm soát truy cập mạng như truy cập mạng có dây/không dây qua 802.1X. Nó cũng có thể được sử dụng trong một số kiến trúc truy cập từ xa, bao gồm EAP được mang trong IKEv2.

### Ba vai trò trong EAP

| Vai trò | Trách nhiệm |
|---|---|
| EAP peer | Thiết bị hoặc người dùng yêu cầu truy cập mạng và tham gia phương thức EAP |
| Authenticator | Điểm thực thi kiểm soát truy cập, chuyển tiếp thông điệp EAP và quyết định mở quyền truy cập mạng theo kết quả nhận được |
| EAP server | Thực hiện phương thức EAP, xác minh chứng chỉ và quyết định kết quả xác thực theo chính sách; thường kết nối với hệ thống AAA |

Trong mô hình 802.1X, authenticator có thể là điểm truy cập hoặc thiết bị mạng. Nó thường chuyển tiếp EAP đến máy chủ xác thực qua một giao thức backend như RADIUS. Authenticator không nhất thiết là nơi trực tiếp xây dựng và xác minh toàn bộ chuỗi chứng chỉ của peer.

### Luồng EAP-TLS tổng quát

    EAP peer  <---- EAP ---->  Authenticator  <---- Backend ---->  EAP server
       |                          |                                  |
       +--------- TLS handshake bên trong EAP-TLS ------------------+
       |<---- xác minh chứng chỉ server / chứng minh danh tính ----->|
                                  |
                           EAP Success/Failure
                                  |
                         Quyết định truy cập mạng

Sơ đồ rút gọn vai trò chuyển tiếp. Các thông điệp EAP đi qua authenticator đến EAP server; TLS handshake được thực hiện giữa peer và EAP server theo phương thức EAP-TLS.

### Chứng chỉ trong EAP-TLS

Trong EAP-TLS, EAP server trình chứng chỉ TLS để peer xác minh danh tính máy chủ; peer trình chứng chỉ client theo phương thức xác thực để EAP server xác minh danh tính peer. Cả hai phía cần kiểm tra chứng chỉ và chứng minh quyền kiểm soát khóa riêng theo profile và phiên bản EAP-TLS được sử dụng.

Peer cần xác minh danh tính EAP server, bao gồm chuỗi tin cậy và tên máy chủ mong đợi. Nếu peer chỉ chấp nhận bất kỳ chứng chỉ nào từ một CA rộng mà không kiểm tra danh tính server, kẻ tấn công có thể lợi dụng cấu hình tin cậy quá rộng để giả mạo máy chủ xác thực.

EAP server cần xác minh chứng chỉ client theo profile: CA được chấp nhận, thời hạn, mục đích, trạng thái thu hồi, thuộc tính định danh và quyền kiểm soát khóa. Sau khi xác thực, hệ thống AAA có thể ánh xạ danh tính đến tài khoản, nhóm hoặc chính sách mạng.

### EAP Success không phải quyền truy cập vô hạn

Kết quả EAP thành công cho biết phương thức xác thực đã đạt theo chính sách. Authenticator và hệ thống AAA vẫn cần áp dụng quyết định truy cập, ví dụ gán VLAN, vai trò mạng, ACL hoặc phạm vi dịch vụ. Quyền có thể bị giới hạn theo người dùng, thiết bị, trạng thái quản lý, vị trí và mức rủi ro.

Một người dùng có thể xác thực EAP-TLS thành công nhưng chỉ được truy cập mạng cách ly hoặc một nhóm dịch vụ nhất định. Không nên xem EAP-Success là quyền truy cập mọi tài nguyên.

## 4. Xác thực bằng chứng chỉ trong SSH

SSH (Secure Shell) thiết lập một kênh bảo mật để truy cập từ xa, thực thi lệnh hoặc chuyển dữ liệu. SSH có xác thực máy chủ và xác thực người dùng. Chứng chỉ SSH có thể được dùng cho cả hai vai trò, nhưng cần phân biệt chúng.

Trong nhiều hệ thống SSH có hỗ trợ chứng chỉ, chứng chỉ được CA SSH ký theo định dạng chứng chỉ của SSH. Ví dụ phổ biến là định dạng chứng chỉ của OpenSSH. Chúng không mặc nhiên là chứng chỉ X.509 và không thể đưa trực tiếp vào quy trình xác minh X.509 của IKE hoặc EAP-TLS.

### Chứng chỉ host và chứng chỉ user

| Loại chứng chỉ SSH | Ai kiểm tra? | Chứng minh điều gì? |
|---|---|---|
| Host certificate | SSH client | Máy chủ đang kết nối đại diện cho principal host được CA SSH xác nhận |
| User certificate | SSH server | Người dùng đang đăng nhập có chứng chỉ user được CA SSH chấp nhận và chứng minh quyền sử dụng khóa riêng |

Chứng chỉ host giúp quản lý tin cậy máy chủ mà không cần phân phối khóa host riêng lẻ cho mọi client. Chứng chỉ user giúp quản lý quyền đăng nhập qua CA và principal thay vì thêm từng khóa công khai vào từng tài khoản.

### Xác minh host certificate

Client cần kiểm tra CA host có được tin cậy cho miền host tương ứng không, chứng chỉ còn hiệu lực không và principal trong chứng chỉ có khớp tên host mà người dùng yêu cầu không. Nếu host certificate hợp lệ nhưng principal không khớp hostname đích, client phải từ chối.

Cấu hình tin cậy CA host cần có phạm vi rõ. Không nên chấp nhận mọi host certificate từ một CA nếu CA đó phát hành cho nhiều môi trường hoặc nhiều miền không liên quan.

### Xác minh user certificate

SSH server kiểm tra CA user được tin cậy, chữ ký chứng chỉ, thời hạn, principal, các critical option và chính sách áp dụng. Principal trong chứng chỉ cần được phép cho tài khoản đích. Server cũng xác minh chữ ký của client trong quá trình public-key authentication để chứng minh client kiểm soát khóa riêng tương ứng.

Các thuộc tính hoặc ràng buộc trong chứng chỉ SSH có thể giới hạn cách sử dụng, ví dụ giới hạn nguồn địa chỉ, lệnh bắt buộc hoặc khả năng chuyển tiếp. Các ràng buộc này phải được xác minh và thực thi theo đúng định dạng chứng chỉ SSH.

### Chứng chỉ SSH khác X.509

Chứng chỉ SSH thường mang cấu trúc và trường riêng, chẳng hạn loại chứng chỉ, key ID, principals, thời điểm hiệu lực, serial, critical options, extensions và chữ ký CA SSH. Cơ chế tin cậy thường được cấu hình riêng cho host CA và user CA. Các trường này không phải là SAN, EKU hoặc CRL/OCSP theo X.509.

Một tổ chức có thể dùng cùng một khóa CA về mặt tổ chức cho nhiều hệ thống, nhưng không nên giả định chứng chỉ X.509 và SSH có thể thay thế nhau. Việc cấp, xác minh, thu hồi và ánh xạ danh tính phải tuân thủ định dạng và chính sách của giao thức tương ứng.

## 5. So sánh luồng xác thực và dữ liệu được ký

Cả ba cơ chế có thể dựa trên chữ ký, nhưng dữ liệu được ký và ngữ cảnh xác thực khác nhau.

| Thuộc tính | IKEv2 với chứng chỉ | EAP-TLS | SSH certificate authentication |
|---|---|---|---|
| Mục tiêu | Xác thực peer và thiết lập IPsec SA | Xác thực peer truy cập mạng qua EAP | Xác thực host hoặc user trong phiên SSH |
| Dữ liệu chứng chỉ thường dùng | X.509 | X.509 | Chứng chỉ theo định dạng SSH được hỗ trợ |
| Bằng chứng khóa | IKE AUTH dựa trên chữ ký và ngữ cảnh IKE | TLS handshake và chữ ký trong TLS | Chữ ký public-key authentication gắn với phiên SSH |
| Bên xác minh | Peer IKE còn lại | EAP server và peer theo hướng xác thực | SSH client xác minh host; SSH server xác minh user |
| Định danh cần so khớp | IKE ID với danh tính trong chứng chỉ/chính sách | Danh tính EAP và chứng chỉ với hồ sơ/realm | Host principal hoặc user principal với tên đích/tài khoản |
| Kết quả sau xác thực | IKE SA/Child SA và chính sách traffic | EAP result, keying material và chính sách mạng | Phiên SSH với quyền tài khoản và các ràng buộc SSH |
| Cấp quyền | Chính sách VPN, traffic selector, route và ACL | AAA, VLAN, vai trò hoặc chính sách theo ngữ cảnh | Tài khoản, nhóm, lệnh, shell và hạn chế phiên |

Không được lấy một giá trị chữ ký từ giao thức này để xác minh trong giao thức khác. Mỗi giao thức có cách xây dựng transcript, nonce, ngữ cảnh và định dạng thông điệp riêng.

## 6. Phân biệt xác thực chứng chỉ với cấp quyền trong từng cơ chế

### Với VPN IKE

Chứng chỉ và AUTH giúp xác thực peer IKE. Sau đó, chính sách VPN quyết định peer được phép thiết lập Child SA với traffic selector nào, truy cập subnet nào và dùng tài nguyên nào. Một gateway được xác thực không có nghĩa mọi mạng nội bộ đều được phép đi qua tunnel.

### Với EAP-TLS

Chứng chỉ client giúp EAP server xác định peer. Hệ thống AAA ánh xạ danh tính đến hồ sơ người dùng hoặc thiết bị và quyết định chính sách truy cập mạng. EAP thành công có thể chỉ cấp mạng hạn chế, yêu cầu kiểm tra tư thế thiết bị hoặc gán vai trò cụ thể.

### Với SSH

Chứng chỉ user giúp server xác minh danh tính người đăng nhập. Quyền thực tế còn phụ thuộc tài khoản hệ điều hành, nhóm, cấu hình SSH, lệnh được phép, quyền sudo hoặc các giới hạn phiên. Chứng chỉ user hợp lệ không nên tự động trở thành quyền quản trị.

### Quy tắc chung

Xác thực trả lời “bên này là ai và có chứng minh được khóa không?”. Cấp quyền trả lời “bên này được làm gì, ở đâu và trong bao lâu?”. Hai quyết định cần được ghi nhận và kiểm tra riêng.

## 7. Mô hình tin cậy và quản lý CA

Các cơ chế sử dụng những kho tin cậy khác nhau. Cần quản lý CA theo mục đích, loại chủ thể và phạm vi.

| Cơ chế | Nơi cấu hình tin cậy | Phạm vi cần giới hạn |
|---|---|---|
| IKEv2 | Trust store hoặc cấu hình CA/certificate policy của peer IKE | Gateway, user, site-to-site, ID và profile được phép |
| EAP-TLS | Trust store phía peer để xác minh EAP server; trust store phía EAP server để xác minh client | Server identity, realm, client profile, tổ chức và loại thiết bị |
| SSH | CA host phía client và CA user phía server theo cấu hình SSH | Host principal, user principal, tài khoản và critical options |

Không nên dùng một CA rộng cho mọi mục đích nếu có thể tách CA hoặc profile. Nếu dùng chung CA, phải có profile và chính sách xác minh phân biệt rõ. Một CA có thể phát hành cho người dùng, thiết bị và máy chủ; chỉ tin CA mà không kiểm tra mục đích và thuộc tính sẽ mở rộng phạm vi tin cậy ngoài dự kiến.

### Rủi ro khi dùng chung CA

- Chứng chỉ máy chủ có thể bị dùng trong ngữ cảnh client nếu profile không được kiểm tra.
- Chứng chỉ từ môi trường thử nghiệm có thể bị chấp nhận trong production.
- Danh tính trùng giữa các tổ chức có thể bị ánh xạ nhầm.
- Một sự cố khóa CA có thể ảnh hưởng đồng thời VPN, mạng truy cập và SSH.
- Quy trình thu hồi khác nhau có thể khiến một hệ thống tiếp tục tin chứng chỉ mà hệ thống khác đã từ chối.

### Tách CA host và user trong SSH

Trong SSH certificate authority model, việc tách CA host và CA user giúp giới hạn tác động và làm rõ mục đích. CA host ký chứng chỉ đại diện cho máy chủ; CA user ký chứng chỉ đại diện cho người dùng. Không nên đưa CA user vào nơi tin cậy host hoặc ngược lại nếu không có thiết kế và kiểm soát cụ thể.

## 8. Thu hồi và vòng đời chứng chỉ

Mỗi hệ thống có cách biểu diễn và phân phối trạng thái khác nhau.

### IKE và EAP-TLS với X.509

IKEv2 và EAP-TLS thường dùng chứng chỉ X.509. Bên xác thực có thể dùng CRL, OCSP hoặc cơ chế trạng thái khác theo profile và chính sách. Cần kiểm tra đúng CA, đúng chứng chỉ, chữ ký phản hồi và độ mới dữ liệu. Một phản hồi good cũ không phải bằng chứng rằng chứng chỉ chưa bị thu hồi ở thời điểm hiện tại.

### SSH certificate

SSH certificate có trường thời hạn và số serial theo định dạng SSH. Với một số triển khai, danh sách thu hồi khóa/chứng chỉ (ví dụ Key Revocation List trong hệ sinh thái OpenSSH) có thể được dùng để từ chối chứng chỉ hoặc khóa đã bị thu hồi. Không nên giả định CRL/OCSP X.509 sẽ tự động áp dụng cho SSH certificate.

### Vòng đời chung

- Cấp chứng chỉ sau khi xác minh danh tính và quyền yêu cầu.
- Bảo vệ khóa riêng tương ứng với mức độ nhạy cảm của quyền truy cập.
- Gia hạn trước khi hết hạn và kiểm tra lại trạng thái chủ thể.
- Luân chuyển khóa khi có thay đổi hoặc nghi ngờ xâm phạm.
- Thu hồi chứng chỉ và vô hiệu hóa principal khi cần.
- Chấm dứt phiên, tunnel hoặc token đã được thiết lập nếu chính sách yêu cầu.
- Lưu lịch sử phát hành, sử dụng, thay thế và thu hồi.

Việc thu hồi chứng chỉ không phải lúc nào cũng tự động chấm dứt phiên đang mở. Hệ thống cần cơ chế riêng để chấm dứt IKE SA/Child SA, phiên truy cập mạng hoặc phiên SSH nếu trạng thái chủ thể thay đổi trong lúc kết nối còn hoạt động.

## 9. Các lỗi cấu hình thường gặp

| Lỗi | Cơ chế có thể bị ảnh hưởng | Hậu quả | Kiểm soát |
|---|---|---|---|
| Chỉ tin CA mà không so khớp danh tính | IKE, EAP-TLS, SSH | Chấp nhận nhầm peer, server hoặc user | So khớp IKE ID, server name, EAP identity hoặc SSH principal |
| Dùng một CA rộng cho mọi mục đích | Cả ba | Mở rộng phạm vi phát hành và chấp nhận | Tách CA/profile hoặc giới hạn mục đích và namespace |
| Coi CERTREQ là trust store | IKEv2 | Chọn chứng chỉ dựa trên gợi ý nhưng bỏ qua xác minh thật | Xác minh chuỗi và trust anchor độc lập |
| Authenticator tự được coi là EAP server | EAP-TLS | Hiểu sai nơi thực hiện TLS và xác minh chứng chỉ | Phân biệt peer, authenticator và EAP server |
| Không xác minh danh tính EAP server | EAP-TLS | Peer có thể kết nối đến máy chủ xác thực giả | Kiểm tra chain và tên server mong đợi |
| Coi EAP Success là quyền toàn mạng | EAP-TLS | Cấp quyền rộng hơn chính sách | Áp dụng AAA và phân đoạn mạng |
| Dùng CA user để xác minh host SSH | SSH | Sai mục đích và tăng phạm vi tin cậy | Tách CA host/user và principal |
| Không kiểm tra SSH principal | SSH | Chứng chỉ hợp lệ nhưng dùng cho sai host hoặc tài khoản | So khớp principal với hostname hoặc user đích |
| Bỏ qua trạng thái thu hồi | Cả ba | Khóa hoặc chứng chỉ bị xâm phạm vẫn được chấp nhận | Kiểm tra trạng thái và độ mới theo từng cơ chế |
| Chỉ thu hồi mà không kết thúc phiên | Cả ba | Kết nối cũ tiếp tục hoạt động | Có quy trình chấm dứt SA, network session hoặc SSH session |
| Coi chứng chỉ hợp lệ là quyền quản trị | Cả ba | Chủ thể được cấp quyền quá rộng | Tách xác thực và cấp quyền theo tài nguyên/hành động |

## 10. Chọn cơ chế theo yêu cầu

Việc chọn cơ chế nên bắt đầu từ tài nguyên cần bảo vệ và loại kết nối, sau đó mới xác định phương thức xác thực.

| Nhu cầu | Cơ chế thường phù hợp | Câu hỏi thiết kế chính |
|---|---|---|
| Kết nối bảo mật giữa hai gateway hoặc hai mạng IP | IKE/IPsec | Peer nào được phép tạo tunnel và traffic selector nào được phép? |
| Truy cập mạng có dây/không dây theo danh tính người dùng hoặc thiết bị | EAP-TLS qua EAP/802.1X | EAP server nào được tin cậy, client certificate nào được chấp nhận và mạng nào được cấp? |
| Xác thực người dùng đăng nhập máy chủ từ xa | SSH user certificate hoặc public-key authentication | User principal nào được phép vào tài khoản nào và với lệnh/quyền gì? |
| Xác thực máy chủ SSH | SSH host certificate | Host principal nào phải khớp tên máy đích và CA host nào được tin cậy? |
| VPN truy cập từ xa có xác thực người dùng qua EAP | IKEv2 kết hợp EAP-TLS nếu kiến trúc hỗ trợ | Gateway được xác thực thế nào, người dùng được xác thực thế nào và AAA cấp quyền ra sao? |

Không nên chọn EAP-TLS chỉ vì nó dùng TLS hoặc chọn SSH certificate chỉ vì đã có CA X.509. Giao thức cần phù hợp với lớp kết nối, định dạng thông tin xác thực và mô hình vận hành.

## 11. Ví dụ tích hợp: VPN truy cập từ xa bằng IKEv2 và EAP-TLS

Một tổ chức cho phép nhân viên truy cập từ xa vào mạng nội bộ. Gateway VPN dùng IKEv2; nhân viên xác thực bằng EAP-TLS qua máy chủ xác thực của tổ chức.

Luồng khái quát:

1. Thiết bị và gateway thực hiện IKE_SA_INIT, thương lượng thuật toán và trao đổi khóa.
2. Trong IKE_AUTH, gateway trình chứng chỉ và bằng chứng xác thực để thiết bị xác minh danh tính gateway.
3. Gateway yêu cầu xác thực người dùng qua EAP.
4. EAP-TLS thực hiện TLS handshake giữa peer và EAP server; peer xác minh chứng chỉ server, EAP server xác minh chứng chỉ client theo profile.
5. EAP server ánh xạ chứng chỉ client đến tài khoản, kiểm tra trạng thái và gửi kết quả xác thực cùng thuộc tính chính sách qua hệ thống AAA.
6. Gateway nhận kết quả và áp dụng chính sách VPN, chẳng hạn nhóm truy cập hoặc phạm vi mạng.
7. IKEv2 hoàn tất xác thực và thương lượng Child SA/traffic selector theo chính sách.
8. Khi tài khoản bị khóa hoặc chứng chỉ bị thu hồi, hệ thống có quy trình chấm dứt phiên và cập nhật trạng thái truy cập.

Trong thiết kế này, chứng chỉ gateway và chứng chỉ người dùng phục vụ các vai trò khác nhau. IKEv2 thiết lập tunnel IPsec; EAP-TLS xác thực người dùng; AAA và chính sách VPN quyết định người dùng được truy cập mạng nào. Không nên gộp ba kết quả thành một cờ certificate-valid.

## 12. Ví dụ: CA SSH cho người dùng và máy chủ

Một tổ chức có nhiều máy chủ quản trị. Thay vì phân phối khóa host riêng lẻ đến mọi client và khóa user đến mọi máy chủ, tổ chức sử dụng CA SSH có phạm vi rõ.

- CA host ký chứng chỉ cho hostname của máy chủ.
- SSH client tin cậy CA host trong phạm vi miền máy chủ được quản lý và kiểm tra principal khớp hostname đích.
- CA user ký chứng chỉ cho principal người dùng.
- SSH server tin cậy CA user và kiểm tra principal chứng chỉ được phép cho tài khoản đích.
- Chứng chỉ có thời hạn ngắn hoặc phù hợp với chính sách, cùng critical options và giới hạn cần thiết.
- Khi nhân viên rời tổ chức hoặc khóa bị lộ, tổ chức thu hồi chứng chỉ, cập nhật danh sách thu hồi và chấm dứt phiên đang hoạt động nếu cần.

Một chứng chỉ user hợp lệ chỉ xác thực người dùng theo CA và principal. Quyền chạy lệnh quản trị vẫn phụ thuộc tài khoản, nhóm, chính sách lệnh, phân quyền hệ điều hành và quy trình phê duyệt. Tương tự, host certificate hợp lệ xác thực máy chủ với client nhưng không cấp quyền đăng nhập cho người dùng.

## 13. Kiểm thử và xác minh an toàn

Kiểm thử cần xác minh đúng cơ chế, đúng vai trò, đúng danh tính và đúng chính sách sau xác thực.

| Trường hợp | IKE/VPN | EAP-TLS | SSH certificate |
|---|---|---|---|
| CA không được tin cậy | Từ chối peer IKE | Từ chối chứng chỉ server/client theo phía xác minh | Từ chối CA host hoặc user không được cấu hình |
| Chứng chỉ hợp lệ nhưng sai danh tính | Từ chối nếu IKE ID không khớp | Từ chối nếu server/client identity không khớp policy | Từ chối nếu host/user principal không khớp |
| Bằng chứng khóa riêng sai | Từ chối AUTH | TLS handshake thất bại | Public-key authentication thất bại |
| Chứng chỉ hết hạn hoặc bị thu hồi | Từ chối theo policy trạng thái | Từ chối theo policy trạng thái | Từ chối theo validity/revocation policy SSH |
| Danh tính đúng nhưng thiếu quyền | Không cấp traffic selector hoặc quyền VPN tương ứng | Không cấp VLAN/role hoặc network access tương ứng | Không cấp quyền tài khoản/lệnh tương ứng |
| Trạng thái nguồn xác thực không khả dụng | Áp dụng fail policy đã định | Áp dụng policy EAP/AAA đã định | Áp dụng policy CA/identity đã định |
| Chủ thể bị vô hiệu hóa khi phiên đang mở | Kiểm tra chấm dứt SA/tunnel | Kiểm tra ngắt phiên truy cập mạng | Kiểm tra chấm dứt phiên SSH |

### Kiểm thử âm cần có

- Chứng chỉ được phát hành bởi CA đúng nhưng dùng sai profile.
- Danh tính trùng giữa hai tổ chức hoặc tenant.
- CA có tên giống nhau nhưng khóa công khai khác nhau.
- Chứng chỉ host được trình như chứng chỉ user hoặc ngược lại.
- EAP peer tin nhầm máy chủ xác thực do bỏ qua kiểm tra tên server.
- IKE peer gửi ID không khớp chứng chỉ.
- SSH certificate có principal không khớp hostname hoặc tài khoản đích.
- Chứng chỉ bị thu hồi nhưng dữ liệu trạng thái cũ vẫn còn trong cache.
- Chủ thể xác thực thành công nhưng yêu cầu hành động vượt quyền.
- CA bị loại bỏ nhưng phiên hoặc quyền cũ chưa được thu hồi.

Kiểm thử nên chạy trong môi trường cô lập với CA và khóa thử nghiệm. Không thử thay đổi trust store, thu hồi chứng chỉ hoặc ngắt phiên trên hệ thống sản xuất khi chưa có kế hoạch được phê duyệt.

## 14. Bảng kiểm triển khai

Trước khi triển khai, hãy xác nhận các điểm tương ứng với từng cơ chế:

### IKE/IPsec

1. Xác định rõ IKEv1 hay IKEv2 và phương thức xác thực được dùng.
2. Xác định peer ID mong đợi và cách so khớp với chứng chỉ.
3. Trust anchor, CA, profile và thuật toán được giới hạn.
4. CERTREQ chỉ được xem là tín hiệu hỗ trợ lựa chọn, không thay thế xác minh.
5. CRL/OCSP hoặc cơ chế trạng thái được cấu hình với độ mới phù hợp.
6. Traffic selector, route và quyền truy cập mạng được giới hạn theo peer.
7. Có quy trình chấm dứt SA khi danh tính hoặc quyền bị thu hồi.

### EAP-TLS

1. Xác định peer, authenticator và EAP server trong kiến trúc.
2. Peer xác minh chứng chỉ và danh tính EAP server.
3. EAP server xác minh client certificate và proof-of-possession theo profile.
4. Danh tính client được ánh xạ đến tài khoản/thiết bị có namespace rõ.
5. AAA quyết định VLAN, role hoặc phạm vi truy cập; EAP Success không cấp quyền vô hạn.
6. Trạng thái chứng chỉ và tài khoản có chính sách cache/failure rõ.
7. Có cơ chế ngắt phiên khi chủ thể bị khóa hoặc thu hồi.

### SSH certificate

1. Phân biệt host certificate và user certificate.
2. CA host và CA user có phạm vi tin cậy rõ.
3. Principal được kiểm tra với hostname hoặc tài khoản đích.
4. Thời hạn, critical options, extensions và trạng thái thu hồi được kiểm tra.
5. Quyền tài khoản, lệnh và phiên được giới hạn riêng.
6. Có quy trình phát hành, gia hạn, thu hồi và thay CA.
7. Không dùng CA SSH như thể nó là CA X.509 nếu không có cơ chế chuyển đổi được thiết kế rõ.

## 15. Những điều cần ghi nhớ

IKE, EAP-TLS và SSH certificate authentication có thể cùng dùng chứng chỉ hoặc chữ ký số, nhưng phục vụ các lớp khác nhau. IKE quản lý khóa và xác thực peer để thiết lập IPsec SA. EAP-TLS là phương thức EAP dùng TLS để xác thực peer qua một authenticator đến EAP server. SSH certificate authentication xác thực host hoặc user trong phiên SSH bằng định dạng chứng chỉ SSH được hệ thống hỗ trợ.

IKEv2 có thể kết hợp EAP-TLS trong luồng xác thực VPN truy cập từ xa. Vì vậy, hai cơ chế không loại trừ nhau. Trong mọi trường hợp, cần xác định rõ bên nào xác thực ai, chứng chỉ thuộc định dạng nào, dữ liệu nào được ký, danh tính nào phải khớp và ai ra quyết định cấp quyền.

Một CA được tin cậy không tự động cấp quyền. Chứng chỉ hợp lệ không thay thế kiểm tra trạng thái, ánh xạ principal hoặc chính sách tài nguyên. Triển khai an toàn cần tách trust store và profile theo mục đích, kiểm tra danh tính server/peer/principal, xử lý thu hồi, giới hạn quyền và có quy trình chấm dứt phiên khi trạng thái thay đổi.
