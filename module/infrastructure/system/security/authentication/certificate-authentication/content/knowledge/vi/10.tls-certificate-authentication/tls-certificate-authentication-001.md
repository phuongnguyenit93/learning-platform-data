# Xác thực máy chủ bằng chứng chỉ trong bắt tay TLS

Khi truy cập một dịch vụ qua TLS, máy khách cần xác minh rằng đầu bên kia thực sự là máy chủ mà nó định kết nối. Mã hóa kênh giao tiếp chỉ có ý nghĩa khi máy khách biết khóa đang dùng thuộc về đúng máy chủ. Nếu kẻ tấn công có thể đứng giữa kết nối và đưa ra khóa của chính mình, hai bên có thể thiết lập một kênh mã hóa nhưng máy khách lại đang trao đổi với sai đối tượng.

Trong chế độ xác thực máy chủ bằng chứng chỉ, TLS sử dụng chứng chỉ số để liên kết khóa công khai với danh tính máy chủ. Trong quá trình bắt tay, máy khách kiểm tra chứng chỉ và đường dẫn tin cậy, đối chiếu danh tính máy chủ với tên đích, sau đó xác minh bằng chứng mật mã cho thấy máy chủ có thể sử dụng khóa riêng tương ứng. Các thông điệp bắt tay tiếp theo bảo vệ tính toàn vẹn của quá trình thương lượng.

Bài học thuộc module `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`, chương `Xác thực trong TLS`. Nội dung trình bày cơ chế xác thực TLS và PKI ở mức bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

Sau bài học, người học có thể:

- Giải thích vai trò của chứng chỉ máy chủ trong bắt tay TLS.
- Phân biệt xác minh đường dẫn chứng chỉ, xác minh tên máy chủ và bằng chứng sở hữu khóa riêng.
- Mô tả vai trò của các thông điệp Certificate, CertificateVerify và Finished trong TLS 1.3.
- Giải thích cách máy khách lựa chọn trust anchor và kiểm tra mục đích chứng chỉ.
- Nhận diện các lỗi cấu hình và tấn công có thể làm suy yếu xác thực máy chủ.
- Xây dựng ca kiểm thử cho chứng chỉ hợp lệ, sai tên, hết hạn, không tin cậy và chữ ký bắt tay không hợp lệ.

## 1. Mục tiêu của xác thực máy chủ

TLS (Transport Layer Security) cung cấp cơ chế thiết lập kênh giao tiếp có bảo vệ giữa hai đầu kết nối. Trong kết nối thông thường tới một dịch vụ HTTPS, máy khách cần xác minh máy chủ trước khi gửi dữ liệu nhạy cảm. Chứng chỉ máy chủ là một phần của cơ chế đó.

Xác thực máy chủ bằng chứng chỉ giải quyết các câu hỏi:

1. Chứng chỉ có được phát hành bởi CA nằm trong miền tin cậy của máy khách không?
2. Chứng chỉ có còn hiệu lực và phù hợp với mục đích xác thực máy chủ không?
3. Danh tính trong chứng chỉ có khớp với tên máy chủ mà máy khách muốn truy cập không?
4. Đầu bên kia có thể chứng minh quyền sử dụng khóa riêng tương ứng với khóa công khai trong chứng chỉ không?
5. Các thông điệp bắt tay có được bảo vệ để kẻ trung gian không thể thay đổi hoặc ghép nối phiên khác không?

Các câu hỏi này bổ sung cho nhau. Chỉ xác minh chữ ký CA không đủ nếu chứng chỉ thuộc một tên miền khác. Chỉ so khớp tên cũng không đủ nếu chứng chỉ do CA không được tin cậy cấp. Chứng chỉ và đường dẫn hợp lệ vẫn chưa đủ nếu đầu bên kia không chứng minh được quyền sử dụng khóa riêng.

Khi tất cả điều kiện cần thiết được đáp ứng, máy khách có cơ sở xác thực danh tính máy chủ trong phạm vi chính sách tin cậy của mình và tiếp tục sử dụng các khóa phiên đã thương lượng.

## 2. Chứng chỉ máy chủ chứa những gì?

Chứng chỉ máy chủ thường là chứng chỉ X.509. Nó liên kết một hoặc nhiều tên định danh với khóa công khai và được CA ký. Các trường và extension quan trọng gồm:

| Thành phần | Ý nghĩa đối với xác thực máy chủ |
|---|---|
| Subject | Thông tin chủ thể; có thể chứa tên phân biệt nhưng không nên mặc định dùng CN thay cho quy tắc kiểm tra tên hiện đại. |
| Subject Alternative Name (SAN) | Chứa tên DNS, địa chỉ IP hoặc định danh khác mà chứng chỉ đại diện. Đây thường là nơi kiểm tra tên máy chủ. |
| SubjectPublicKeyInfo | Chứa khóa công khai và thuật toán/ tham số để diễn giải khóa đó. |
| Issuer | Tổ chức phát hành chứng chỉ. |
| Validity | Khoảng thời gian chứng chỉ có hiệu lực, gồm notBefore và notAfter. |
| Basic Constraints | Xác định chứng chỉ có phải CA hay không; chứng chỉ máy chủ đầu cuối thông thường không được dùng làm CA. |
| Key Usage | Giới hạn các thao tác mật mã được phép đối với khóa. |
| Extended Key Usage (EKU) | Có thể chỉ rõ mục đích như TLS Web Server Authentication. |
| Signature Algorithm | Thuật toán CA dùng để ký chứng chỉ. |
| Signature Value | Chữ ký bảo vệ phần dữ liệu chứng chỉ được ký. |

Khóa riêng tương ứng không nằm trong chứng chỉ. Máy chủ phải bảo vệ khóa riêng trong thiết bị, kho khóa hoặc môi trường quản lý khóa được kiểm soát. Máy chủ chỉ gửi chứng chỉ và tạo bằng chứng chữ ký trong bắt tay; không gửi khóa riêng cho máy khách.

Một máy chủ có thể phục vụ nhiều tên miền hoặc nhiều dịch vụ ảo. Chứng chỉ có thể chứa nhiều SAN, hoặc máy chủ có thể chọn một chứng chỉ thích hợp dựa trên thông tin tên dịch vụ mà máy khách cung cấp trong quá trình bắt tay. Dù máy chủ chọn chứng chỉ nào, máy khách vẫn phải kiểm tra tên đích mà chính nó yêu cầu.

## 3. Luồng xác thực máy chủ trong TLS 1.3

Trong TLS 1.3 dùng xác thực máy chủ bằng chứng chỉ, các thông điệp chính liên quan gồm Certificate, CertificateVerify và Finished. Trình tự khái quát trong một lần bắt tay đầy đủ như sau:

```text
Máy khách                                      Máy chủ
   |                                               |
   |---------------- ClientHello ----------------->|
   |                                               |
   |<--------------- ServerHello ------------------|
   |<---------- EncryptedExtensions ---------------|
   |<--------------- Certificate -----------------|
   |<------------ CertificateVerify ---------------|
   |<---------------- Finished --------------------|
   |                                               |
   | Kiểm tra chuỗi, tên, thời hạn, mục đích,       |
   | thuật toán và trạng thái chứng chỉ            |
   | Xác minh chữ ký CertificateVerify             |
   | Xác minh Finished và transcript bắt tay       |
   |                                               |
   |---------------- Finished -------------------->|
   |                                               |
   |========== Dữ liệu ứng dụng được bảo vệ =======|
```

Sơ đồ là luồng khái quát cho bắt tay TLS 1.3 đầy đủ có xác thực máy chủ bằng chứng chỉ. Các thông điệp và chi tiết có thể thay đổi theo chế độ bắt tay, tính năng được thương lượng và việc có yêu cầu xác thực máy khách hay không.

### ClientHello

Máy khách gửi thông tin bắt đầu bắt tay, gồm các phiên bản TLS hỗ trợ, nhóm trao đổi khóa, thuật toán chữ ký, phần mở rộng và có thể có tên máy chủ đích qua Server Name Indication (SNI).

SNI giúp máy chủ chọn cấu hình hoặc chứng chỉ phù hợp khi một địa chỉ mạng phục vụ nhiều tên miền. SNI không thay thế bước máy khách kiểm tra tên trong chứng chỉ. Máy khách phải tự đối chiếu chứng chỉ với tên đích mà ứng dụng yêu cầu.

### ServerHello và các thông số bắt tay

Máy chủ chọn các thông số phù hợp với khả năng đã được thương lượng, bao gồm phiên bản và nhóm trao đổi khóa. Các thông số này góp phần thiết lập bí mật phiên. Việc thương lượng thành công không tự xác thực danh tính máy chủ; xác thực chứng chỉ và bằng chứng sở hữu khóa vẫn cần được kiểm tra.

### Certificate

Máy chủ gửi chứng chỉ đầu cuối và có thể gửi kèm các chứng chỉ CA trung gian cần thiết để xây dựng đường dẫn. Chứng chỉ gốc thường không cần gửi vì máy khách phải có trust anchor được cấu hình độc lập.

Máy khách phân tích chứng chỉ, xác định issuer, khóa công khai, SAN, thời hạn và các extension. Sau đó máy khách xây dựng và xác minh đường dẫn tới trust anchor được chấp nhận.

### CertificateVerify

Máy chủ dùng khóa riêng tương ứng với khóa công khai trong chứng chỉ để ký dữ liệu gắn với transcript bắt tay. Máy khách xác minh chữ ký bằng khóa công khai trong chứng chỉ máy chủ.

Trong TLS 1.3, dữ liệu được ký có ngữ cảnh xác thực riêng và gắn với transcript của phiên bắt tay. Cách ràng buộc này giúp chứng minh máy chủ có thể sử dụng khóa riêng trong đúng phiên và vai trò hiện tại, đồng thời ngăn việc lấy một chữ ký ở ngữ cảnh khác để dùng lại tùy tiện.

CertificateVerify là bằng chứng sở hữu khóa riêng trong phiên. Nó không thay thế xác minh chứng chỉ: nếu chứng chỉ không được tin cậy hoặc tên máy chủ không khớp, chữ ký CertificateVerify hợp lệ vẫn không làm kết nối trở nên đáng tin.

### Finished

Finished xác minh tính toàn vẹn của transcript bắt tay bằng dữ liệu xác thực được tạo từ bí mật phiên. Máy khách kiểm tra Finished của máy chủ để phát hiện việc thông điệp bắt tay bị sửa đổi hoặc không nhất quán với khóa phiên đã thiết lập.

Finished và CertificateVerify có vai trò khác nhau. CertificateVerify chứng minh khả năng sử dụng khóa riêng gắn với chứng chỉ; Finished bảo vệ tính toàn vẹn bắt tay và xác nhận bên gửi có bí mật bắt tay tương ứng. Không nên coi một trong hai là thay thế cho bước còn lại.

## 4. Ba lớp kiểm tra máy khách phải thực hiện

Một quyết định xác thực máy chủ đúng cần kết hợp ba lớp chính.

### 4.1. Xác minh đường dẫn chứng chỉ

Máy khách cần xây dựng đường dẫn từ chứng chỉ máy chủ qua các CA trung gian tới trust anchor được cấu hình. Các kiểm tra bao gồm:

- Chữ ký trên từng chứng chỉ được xác minh bằng khóa công khai của issuer tương ứng.
- Chứng chỉ trong đường dẫn còn hiệu lực tại thời điểm kiểm tra.
- CA trung gian có Basic Constraints và Key Usage phù hợp với vai trò phát hành.
- Path length và Name Constraints được tuân thủ.
- Extension critical được nhận biết và xử lý đúng.
- Thuật toán, kích thước khóa và tham số đáp ứng chính sách.
- Trạng thái thu hồi được kiểm tra theo chính sách áp dụng.

Chứng chỉ trung gian có thể được máy chủ gửi kèm nhưng điều đó không khiến nó tự động được tin cậy. Trust anchor phải đến từ kho tin cậy hoặc cơ chế quản trị được máy khách chấp nhận. Một chứng chỉ tự ký do máy chủ gửi không tự trở thành điểm tin cậy.

### 4.2. Xác minh danh tính máy chủ

Sau khi hoặc trong quá trình xác minh đường dẫn, máy khách phải kiểm tra danh tính trong chứng chỉ có khớp với tên đích mà ứng dụng yêu cầu hay không.

Với tên DNS, máy khách áp dụng quy tắc so khớp tên DNS theo chuẩn và chính sách hiện hành, thường dựa vào SAN dạng dNSName. Với địa chỉ IP, cần kiểm tra SAN dạng iPAddress tương ứng; không nên coi một chuỗi IP trong trường DNS name là tương đương. Không được chỉ dựa vào tên CA, địa chỉ IP mà kết nối thực tế đi qua hoặc tên do máy chủ tự khai trong thông điệp bắt tay.

Ví dụ, ứng dụng truy cập `api.example.test` nhưng chứng chỉ chỉ chứa `admin.example.test`. Dù chuỗi chứng chỉ hợp lệ và chữ ký CA đúng, máy khách phải từ chối vì danh tính không khớp.

Wildcard certificate có quy tắc so khớp riêng và cần tuân theo chuẩn hiện hành. Không nên tự triển khai quy tắc wildcard rộng hơn quy tắc được phép, chẳng hạn cho phép wildcard bao phủ nhiều cấp tên không được hỗ trợ.

### 4.3. Xác minh quyền sử dụng khóa riêng trong phiên

Máy khách xác minh CertificateVerify bằng khóa công khai trong chứng chỉ. Thành công cho thấy đầu bên kia có khả năng sử dụng khóa riêng tương ứng trong phiên bắt tay hiện tại, theo giả định an toàn của thuật toán và giao thức.

Điều này quan trọng vì chứng chỉ và khóa công khai có thể được sao chép công khai. Kẻ tấn công chỉ có bản sao chứng chỉ không thể tạo chữ ký CertificateVerify hợp lệ nếu không có khả năng sử dụng khóa riêng tương ứng.

Tuy nhiên, bằng chứng này không chứng minh con người cụ thể đang vận hành máy chủ, khóa chưa từng bị đánh cắp hoặc máy chủ không bị xâm nhập. Nếu kẻ tấn công chiếm được khóa riêng hoặc quyền gọi thiết bị ký, họ có thể tạo bằng chứng hợp lệ. Việc bảo vệ khóa và hệ thống máy chủ vẫn là yêu cầu riêng.

## 5. So khớp tên máy chủ và vai trò của SNI

SNI và kiểm tra tên chứng chỉ thường bị nhầm là cùng một chức năng:

- **SNI** là thông tin máy khách gửi để máy chủ biết tên dịch vụ mà máy khách muốn truy cập, hỗ trợ chọn virtual host hoặc chứng chỉ.
- **Hostname verification** là bước máy khách kiểm tra chứng chỉ được nhận có đại diện cho tên đích mà nó định truy cập hay không.

Máy chủ có thể bỏ qua SNI, chọn sai chứng chỉ hoặc cấu hình nhầm virtual host. Máy khách vẫn phải kiểm tra tên. Không được coi việc máy chủ trả về chứng chỉ sau khi nhận SNI là bằng chứng rằng tên đã được xác thực.

Ví dụ:

1. Máy khách muốn kết nối tới `payments.example.test`.
2. ClientHello gửi SNI là `payments.example.test`.
3. Máy chủ chọn chứng chỉ có SAN là `portal.example.test`.
4. Đường dẫn chứng chỉ có thể hợp lệ, nhưng tên không khớp.
5. Máy khách từ chối kết nối do xác thực danh tính thất bại.

Nếu dịch vụ được truy cập bằng địa chỉ IP, chứng chỉ cần chứa định danh IP phù hợp trong SAN theo quy tắc áp dụng. Nếu ứng dụng dùng tên nội bộ, tên đó phải được quản lý trong namespace và profile chứng chỉ phù hợp. Không nên tắt hostname verification chỉ vì môi trường dùng tên riêng hoặc địa chỉ không công khai.

## 6. Thuật toán chữ ký và khả năng tương thích

TLS thương lượng các thuật toán chữ ký mà hai bên hỗ trợ. Trong TLS 1.3, extension `signature_algorithms` cho biết các scheme chữ ký mà máy khách có thể xác minh. Máy chủ chọn một scheme phù hợp với khóa và chứng chỉ của mình.

Các họ thuật toán có thể gặp gồm RSA-PSS, ECDSA và Ed25519, tùy phiên bản giao thức, profile và khả năng hỗ trợ của hai bên. Cần phân biệt:

- Thuật toán khóa công khai trong SubjectPublicKeyInfo.
- Thuật toán CA dùng ký chứng chỉ.
- Signature scheme dùng trong CertificateVerify.

Ba thông tin này liên quan nhưng không nhất thiết giống nhau. Ví dụ, CA có thể dùng RSA để ký chứng chỉ chứa khóa EC của máy chủ; trong bắt tay, máy chủ có thể dùng ECDSA với khóa EC của mình để tạo CertificateVerify.

Máy khách cần kiểm tra scheme và tham số đúng với khóa trong chứng chỉ và chính sách bảo mật. Không nên hạ cấp sang thuật toán yếu hơn chỉ để hoàn tất kết nối. Nếu không có scheme tương thích và được phép, bắt tay phải thất bại.

Khả năng tương thích không được đặt cao hơn việc xác thực. Khi cần chuyển đổi thuật toán, tổ chức cần cập nhật máy chủ, chứng chỉ và máy khách theo kế hoạch, đồng thời giám sát các lỗi do cấu hình cũ.

## 7. Kiểm tra mục đích và trạng thái chứng chỉ

Một chứng chỉ có chữ ký CA hợp lệ và tên đúng vẫn có thể không phù hợp để xác thực máy chủ. Máy khách cần áp dụng các ràng buộc sau:

**Thời hạn hiệu lực.** Thời điểm hiện tại phải nằm trong khoảng notBefore và notAfter theo quy tắc áp dụng. Đồng hồ hệ thống cần được đồng bộ để tránh đánh giá sai.

**Extended Key Usage.** Chứng chỉ cần cho phép mục đích xác thực máy chủ theo profile phù hợp, thường được biểu diễn bằng serverAuth. Nếu EKU giới hạn chứng chỉ vào mục đích khác, không được sử dụng nó cho vai trò máy chủ.

**Key Usage.** Các thao tác khóa phải phù hợp với thuật toán và cách TLS sử dụng khóa. Không được giả định mọi chứng chỉ có khóa ký đều tự động phù hợp.

**Trạng thái thu hồi.** Máy khách có thể dùng CRL, OCSP hoặc cơ chế khác theo chính sách. Nếu trạng thái là revoked, chứng chỉ phải bị từ chối. Nếu không thể kiểm tra hoặc nhận unknown, áp dụng chính sách được xác định trước; không âm thầm coi lỗi là good.

**Thuật toán và tham số.** Khóa, hàm băm, scheme và tham số cần nằm trong danh sách được chấp nhận.

**Chính sách và ràng buộc CA.** Các extension như Basic Constraints, Name Constraints và Certificate Policies cần được áp dụng theo đường dẫn và profile.

Các kiểm tra này là một phần của quyết định tổng thể. Không được coi một kết quả OCSP good hoặc một chữ ký CertificateVerify thành công là đủ để bỏ qua các điều kiện còn lại.

## 8. TLS 1.2 và TLS 1.3: khác biệt cần nhận biết

Cả TLS 1.2 và TLS 1.3 đều có thể sử dụng chứng chỉ để xác thực máy chủ, nhưng cách tổ chức thông điệp và bằng chứng mật mã khác nhau.

Trong TLS 1.3, luồng xác thực máy chủ bằng chứng chỉ sử dụng Certificate và CertificateVerify, sau đó Finished bảo vệ tính toàn vẹn bắt tay. CertificateVerify ký dữ liệu gắn với transcript và ngữ cảnh vai trò của máy chủ.

Trong TLS 1.2, máy chủ gửi Certificate. Với các bộ mã dùng trao đổi khóa tạm thời như (EC)DHE, ServerKeyExchange có thể chứa chữ ký của máy chủ trên các tham số trao đổi khóa và dữ liệu bắt tay liên quan. Máy khách xác minh chữ ký đó bằng khóa công khai trong chứng chỉ. Cách chứng minh sở hữu khóa phụ thuộc bộ mã và phương thức trao đổi khóa được thương lượng.

Không nên trộn lẫn tên thông điệp hoặc giả định của hai phiên bản. Khi phân tích log hoặc điều tra lỗi, cần xác định phiên bản TLS và chế độ bắt tay thực tế. Các cấu hình hiện đại nên ưu tiên phiên bản và bộ thuật toán được khuyến nghị, đồng thời loại bỏ các cơ chế cũ không còn đáp ứng chính sách.

TLS cũng có thể dùng xác thực dựa trên PSK hoặc các chế độ không gửi chứng chỉ. Những chế độ đó nằm ngoài luồng xác thực máy chủ bằng chứng chỉ được trình bày ở đây và có quy tắc xác thực riêng.

## 9. Chứng chỉ máy chủ và xác thực máy khách

Xác thực máy chủ là việc máy khách xác minh danh tính máy chủ. TLS cũng có thể hỗ trợ xác thực máy khách bằng chứng chỉ (mutual TLS hoặc mTLS), nhưng đây là một yêu cầu riêng.

Trong mTLS:

- Máy chủ yêu cầu chứng chỉ máy khách.
- Máy khách gửi chứng chỉ và bằng chứng sở hữu khóa riêng theo giao thức.
- Máy chủ xác minh đường dẫn, danh tính, mục đích và trạng thái chứng chỉ máy khách.
- Máy chủ áp dụng chính sách phân quyền riêng cho danh tính đã xác thực.

Việc máy chủ được xác thực thành công không có nghĩa máy khách cũng đã được xác thực. Tương tự, chứng chỉ máy khách hợp lệ không thay thế việc máy khách xác minh chứng chỉ máy chủ. Hai chiều xác thực có thể dùng CA, namespace, profile và chính sách khác nhau.

Trong nhiều dịch vụ công khai, máy chủ xác thực bằng chứng chỉ còn máy khách xác thực bằng cơ chế ứng dụng như tài khoản hoặc token. Trong hệ thống nội bộ giữa các dịch vụ, mTLS có thể được dùng để xác thực cả hai phía. Dù mô hình nào, cần xác định rõ bên nào được xác thực ở bước nào và quyền truy cập được quyết định ở đâu.

## 10. Lỗi thường gặp và rủi ro bảo mật

| Lỗi | Hậu quả | Cách xử lý đúng |
|---|---|---|
| Tắt kiểm tra chứng chỉ | Máy khách có thể kết nối tới máy chủ giả mạo | Luôn xác minh chuỗi và chính sách |
| Tắt hostname verification | Chứng chỉ hợp lệ cho tên khác vẫn được chấp nhận | So khớp SAN với tên đích |
| Tin chứng chỉ do máy chủ gửi | Bên gửi có thể tự đưa CA hoặc chứng chỉ không được tin cậy | Chỉ dùng trust anchor được quản trị |
| Chỉ kiểm tra chữ ký CA | Bỏ qua danh tính, mục đích và thời hạn | Thực hiện đầy đủ path validation và identity check |
| Bỏ qua CertificateVerify | Không chứng minh được bên kia sử dụng khóa riêng tương ứng | Xác minh bằng chứng chữ ký bắt tay |
| Bỏ qua Finished | Không xác minh đầy đủ tính toàn vẹn bắt tay | Xác minh thông điệp Finished theo giao thức |
| Chấp nhận chứng chỉ hết hạn | Tiếp tục tin cậy chứng chỉ ngoài thời hạn | Kiểm tra notBefore/notAfter và đồng hồ |
| Bỏ qua EKU/Key Usage | Chứng chỉ được dùng ngoài mục đích cấp phát | Kiểm tra mục đích phù hợp vai trò |
| Chấp nhận OCSP unknown như good | Chứng chỉ không rõ trạng thái có thể vượt qua kiểm tra | Áp dụng chính sách unknown riêng |
| Hạ cấp thuật toán | Có thể làm giảm mức bảo vệ của xác thực | Chỉ chấp nhận scheme và tham số được phê duyệt |
| Dùng SNI làm bằng chứng danh tính | Chọn đúng virtual host nhưng không kiểm tra chứng chỉ | Máy khách tự kiểm tra tên trong SAN |
| Thêm CA tùy tiện để sửa lỗi | Mở rộng miền tin cậy ngoài kiểm soát | Quản trị trust store qua quy trình phê duyệt |

Một số thư viện hoặc thiết bị có tùy chọn “bỏ qua lỗi chứng chỉ” phục vụ thử nghiệm. Không được để cấu hình này đi vào môi trường thật. Kiểm thử nội bộ nên dùng CA thử nghiệm được cấu hình có chủ đích và chứng chỉ đúng profile, thay vì tắt xác thực.

## 11. Tình huống thực tế

### Tình huống A: chứng chỉ hợp lệ nhưng sai tên

Một ứng dụng truy cập `api.example.test`. Máy chủ gửi chứng chỉ có chuỗi tin cậy hợp lệ, chữ ký đúng và còn hạn, nhưng SAN chỉ chứa `www.example.test`.

Kết quả: máy khách từ chối vì danh tính không khớp. Việc CA tin cậy không chứng minh chứng chỉ đại diện cho tên đích cụ thể.

### Tình huống B: đúng tên nhưng CA không được tin cậy

Máy chủ gửi chứng chỉ có SAN khớp tên dịch vụ, nhưng chứng chỉ được ký bởi CA nội bộ chưa được cài đặt trong trust store của máy khách.

Kết quả: máy khách từ chối đường dẫn. Nếu đây là dịch vụ nội bộ hợp lệ, CA cần được phân phối qua quy trình quản trị tin cậy. Không chấp nhận CA chỉ vì tên chứng chỉ đúng.

### Tình huống C: chứng chỉ và đường dẫn hợp lệ nhưng khóa riêng không sẵn sàng

Máy chủ có chứng chỉ hợp lệ nhưng không thể truy cập khóa riêng tương ứng hoặc thiết bị ký không thực hiện được thao tác.

Kết quả: máy chủ không tạo được CertificateVerify hợp lệ và bắt tay thất bại. Chứng chỉ công khai không đủ để chứng minh quyền sử dụng khóa.

### Tình huống D: chứng chỉ đúng nhưng OCSP không khả dụng

Máy khách xác minh được đường dẫn và tên, nhưng không thể lấy trạng thái mới từ OCSP responder.

Kết quả: xử lý theo chính sách trạng thái đã phê duyệt. Có thể dùng phản hồi cache còn hợp lệ hoặc CRL phù hợp nếu được phép; nếu không có bằng chứng đủ tin cậy, áp dụng fail-closed hoặc phương án dự phòng giới hạn. Không tự coi lỗi kết nối là good.

### Tình huống E: máy chủ chọn nhầm chứng chỉ do SNI

Một địa chỉ phục vụ nhiều tên miền. Máy khách gửi SNI cho tên A, nhưng máy chủ cấu hình sai và gửi chứng chỉ cho tên B.

Kết quả: máy khách từ chối vì hostname verification thất bại. Máy chủ cần sửa cấu hình chọn chứng chỉ; không yêu cầu máy khách bỏ qua kiểm tra tên.

### Tình huống F: kẻ trung gian có chứng chỉ riêng

Kẻ tấn công chặn kết nối và gửi chứng chỉ do CA của kẻ tấn công cấp cho một tên miền khác. Nếu máy khách kiểm tra đúng trust chain và tên đích, chứng chỉ sẽ bị từ chối. Nếu máy khách tắt xác minh hoặc chấp nhận chứng chỉ tùy ý, kẻ tấn công có thể thiết lập hai kênh riêng biệt và chuyển tiếp dữ liệu.

## 12. Kiểm thử xác thực máy chủ bằng chứng chỉ

Bộ kiểm thử cần xác minh từng lớp độc lập và kết quả bắt tay tổng thể.

| Ca kiểm thử | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Chứng chỉ hợp lệ | Đường dẫn tin cậy, SAN đúng, còn hạn, mục đích và thuật toán hợp lệ | Bắt tay thành công |
| CA không được tin cậy | Chuỗi kết thúc ở CA ngoài trust store | Từ chối |
| Thiếu CA trung gian | Không xây dựng được đường dẫn đầy đủ | Từ chối hoặc chỉ tiếp tục sau khi lấy issuer từ nguồn được phép và xác minh đầy đủ |
| Sai tên DNS | SAN không khớp hostname đích | Từ chối |
| Sai địa chỉ IP | SAN không có iPAddress phù hợp | Từ chối |
| Chứng chỉ hết hạn | notAfter đã qua | Từ chối |
| Chứng chỉ chưa có hiệu lực | Thời điểm kiểm tra trước notBefore | Từ chối |
| EKU không phù hợp | Không cho phép server authentication | Từ chối |
| Key Usage không phù hợp | Khóa không được phép dùng theo yêu cầu | Từ chối |
| Chứng chỉ bị thu hồi | CRL/OCSP báo revoked | Từ chối theo chính sách |
| Trạng thái unknown | Responder không xác định được trạng thái | Áp dụng chính sách unknown; không coi là good |
| Extension critical không hỗ trợ | Chứng chỉ chứa extension critical lạ | Từ chối đường dẫn |
| Thuật toán không được phép | Chứng chỉ hoặc chữ ký dùng scheme bị cấm | Từ chối |
| CertificateVerify sai | Chữ ký bắt tay không xác minh được bằng khóa trong chứng chỉ | Bắt tay thất bại |
| CertificateVerify thiếu | Máy chủ không cung cấp bằng chứng bắt buộc trong chế độ chứng chỉ | Bắt tay thất bại |
| Finished sai | Transcript hoặc xác thực thông điệp Finished không khớp | Bắt tay thất bại |
| SNI chọn nhầm chứng chỉ | Máy chủ gửi chứng chỉ không đại diện tên yêu cầu | Máy khách từ chối |
| CA tự ký không được cấu hình | Máy chủ gửi chứng chỉ tự ký không nằm trong miền tin cậy | Từ chối |
| OCSP response quá cũ | Phản hồi vượt giới hạn độ mới | Không sử dụng như trạng thái hiện tại |
| Máy chủ không có khóa riêng | Không thể tạo chữ ký CertificateVerify hợp lệ | Bắt tay thất bại |

Ngoài kết quả thành công/thất bại, cần kiểm tra:

- Máy khách không gửi dữ liệu ứng dụng nhạy cảm trước khi xác thực máy chủ hoàn tất theo giao thức.
- Không có chế độ retry tự động bỏ qua lỗi chứng chỉ.
- Log phân biệt lỗi trust chain, hostname, thời hạn, trạng thái thu hồi và chữ ký bắt tay.
- Không ghi khóa riêng hoặc bí mật phiên vào log.
- Cấu hình trust store được quản trị và không tự mở rộng khi gặp lỗi.
- Máy chủ luân chuyển chứng chỉ và khóa không làm các máy khách hợp lệ mất khả năng xác thực ngoài cửa sổ thay đổi đã định.
- Các phiên bản TLS được hỗ trợ áp dụng đúng quy tắc xác thực tương ứng.

## 13. Quy trình đánh giá một kết nối TLS

Khi điều tra hoặc thiết kế xác thực máy chủ, có thể dùng trình tự đánh giá sau:

1. Xác định tên đích mà ứng dụng muốn kết nối và thông tin SNI được gửi.
2. Xác định phiên bản TLS và chế độ bắt tay đã thương lượng.
3. Nhận chứng chỉ máy chủ và các chứng chỉ trung gian được gửi kèm.
4. Xây dựng đường dẫn tới trust anchor đã được cấu hình.
5. Kiểm tra chữ ký, thời hạn, ràng buộc CA, extension, thuật toán và trạng thái thu hồi.
6. So khớp SAN với tên DNS hoặc địa chỉ IP đích theo quy tắc hiện hành.
7. Kiểm tra Key Usage, EKU và mục đích xác thực máy chủ.
8. Xác minh CertificateVerify bằng khóa công khai trong chứng chỉ máy chủ.
9. Xác minh Finished và tính toàn vẹn transcript bắt tay.
10. Chỉ sau khi các điều kiện bắt buộc đạt, tiếp tục sử dụng kênh cho dữ liệu ứng dụng.

Thứ tự triển khai chi tiết có thể khác theo phiên bản TLS và thành phần xác thực, nhưng quyết định cuối cùng phải bao gồm đầy đủ các điều kiện bắt buộc. Không được thay thế một bước bằng bước khác chỉ vì một chữ ký hoặc một trạng thái riêng lẻ đã hợp lệ.

## 14. Checklist thiết kế và vận hành

Trước khi đưa xác thực máy chủ bằng chứng chỉ vào hoạt động, hãy kiểm tra:

1. Chứng chỉ được cấp bởi CA nào và trust anchor được phân phối qua kênh quản trị nào?
2. Máy chủ gửi đủ chứng chỉ trung gian để máy khách xây dựng đường dẫn không?
3. Máy khách có kiểm tra đầy đủ chữ ký và ràng buộc của mọi chứng chỉ trong đường dẫn không?
4. SAN có chứa đúng tên DNS hoặc địa chỉ IP mà ứng dụng yêu cầu không?
5. SNI có được dùng để chọn chứng chỉ phù hợp nhưng không thay thế hostname verification không?
6. Chứng chỉ có còn hiệu lực và có Key Usage/EKU phù hợp không?
7. Thuật toán khóa, chữ ký CA và scheme CertificateVerify có nằm trong chính sách không?
8. Máy chủ có thể tạo CertificateVerify bằng khóa riêng tương ứng không?
9. Máy khách có xác minh Finished và transcript bắt tay không?
10. CRL/OCSP hoặc cơ chế trạng thái khác được xử lý theo chính sách nào?
11. Có cơ chế nào vô hiệu hóa xác minh chứng chỉ hoặc hostname trong môi trường thật không?
12. Lỗi xác minh có bị bỏ qua qua retry, fallback hoặc downgrade không?
13. Nhật ký có phân biệt nguyên nhân lỗi mà không làm lộ bí mật không?
14. Có kiểm thử chứng chỉ sai tên, CA lạ, hết hạn, revoked, CertificateVerify sai và Finished sai không?
15. Quy trình thay chứng chỉ, luân chuyển khóa và cập nhật trust store có được diễn tập không?

## Kết luận

Xác thực máy chủ bằng chứng chỉ trong TLS là một chuỗi kiểm tra phối hợp. Máy khách xác minh đường dẫn chứng chỉ tới trust anchor được chấp nhận, kiểm tra thời hạn và mục đích, so khớp danh tính trong SAN với tên đích, rồi xác minh bằng chứng máy chủ có thể sử dụng khóa riêng tương ứng. Trong TLS 1.3, CertificateVerify ràng buộc chữ ký với transcript và vai trò máy chủ; Finished bảo vệ tính toàn vẹn của quá trình bắt tay.

SNI giúp máy chủ chọn chứng chỉ nhưng không xác minh danh tính thay cho máy khách. Trạng thái OCSP good cũng không thay thế kiểm tra đường dẫn hoặc hostname. Nếu chứng chỉ không được tin cậy, sai tên, hết hạn, không đúng mục đích hoặc bằng chứng bắt tay không hợp lệ, kết nối phải thất bại theo chính sách. Duy trì xác minh đầy đủ, quản lý trust store và kiểm thử các trường hợp lỗi giúp ngăn kết nối tới máy chủ giả mạo và bảo vệ dữ liệu ứng dụng.
