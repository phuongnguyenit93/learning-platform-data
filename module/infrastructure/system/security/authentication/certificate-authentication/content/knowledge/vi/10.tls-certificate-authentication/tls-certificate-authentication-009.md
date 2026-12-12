# Khác biệt quan trọng giữa cơ chế bắt tay TLS 1.2 và TLS 1.3

TLS (Transport Layer Security) thiết lập một kênh giao tiếp được bảo vệ giữa hai đầu cuối. Trong quá trình bắt tay (handshake), hai bên thương lượng phiên bản giao thức và thuật toán, thiết lập bí mật dùng để tạo khóa phiên, đồng thời có thể xác thực máy chủ và xác thực lẫn nhau bằng chứng chỉ số.

TLS 1.2 và TLS 1.3 cùng sử dụng chứng chỉ X.509 trong xác thực, nhưng cách tổ chức handshake, trao đổi khóa, bảo vệ thông điệp và thương lượng thuật toán khác nhau đáng kể. TLS 1.3 loại bỏ nhiều cơ chế cũ, mã hóa phần lớn thông điệp handshake sớm hơn và dùng cấu trúc key schedule mới. Vì vậy, không thể đọc một bản ghi handshake TLS 1.3 bằng cách áp dụng nguyên xi trình tự hoặc ý nghĩa thông điệp của TLS 1.2.

Bài học tập trung vào những khác biệt quan trọng giữa cơ chế bắt tay TLS 1.2 và TLS 1.3, đặc biệt là vị trí và vai trò của chứng chỉ, chữ ký xác thực, thông điệp Finished, trao đổi khóa, xác thực máy khách và tiếp tục phiên. Nội dung thuộc phạm vi bảo mật và PKI tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Mục tiêu của handshake TLS

Handshake TLS thực hiện một số nhiệm vụ liên quan:

- Thương lượng phiên bản TLS, bộ mật mã và các tham số cần thiết.
- Thiết lập bí mật chung để tạo khóa mã hóa và xác thực dữ liệu.
- Xác thực máy chủ bằng chứng chỉ hoặc bằng một cơ chế đã thiết lập trước như PSK.
- Có thể xác thực máy khách bằng chứng chỉ khi dịch vụ yêu cầu.
- Xác nhận hai bên đã tính toán cùng các bí mật và không có thông điệp handshake bị sửa đổi.
- Chuyển sang trao đổi dữ liệu ứng dụng bằng các khóa phiên.

Cần phân biệt ba khái niệm:

1. **Trao đổi khóa:** tạo hoặc thiết lập bí mật chung dùng để sinh khóa phiên.
2. **Xác thực danh tính:** xác định đầu bên kia có đúng là thực thể mà ứng dụng mong đợi hay không.
3. **Bảo vệ tính toàn vẹn handshake:** xác nhận các thông điệp đã thương lượng không bị sửa đổi và hai bên có cùng trạng thái mật mã.

Chứng chỉ thường hỗ trợ xác thực danh tính và liên kết khóa công khai với chủ thể. Nó không tự tạo bí mật phiên. Trong các handshake dùng (EC)DHE, bí mật phiên được hình thành từ trao đổi khóa tạm thời; khóa riêng của chứng chỉ được dùng để chứng minh quyền kiểm soát khóa ký.

## 2. Tổng quan khác biệt giữa TLS 1.2 và TLS 1.3

| Khía cạnh | TLS 1.2 | TLS 1.3 |
|---|---|---|
| Cấu trúc handshake | Có các thông điệp như ServerHelloDone, ClientKeyExchange và ChangeCipherSpec | Trình tự gọn hơn; không còn ServerHelloDone và ChangeCipherSpec dùng để chuyển trạng thái mật mã |
| Trao đổi khóa | Hỗ trợ nhiều kiểu cũ, gồm RSA key transport và DHE/ECDHE | Dùng (EC)DHE hoặc PSK; loại bỏ RSA key transport tĩnh |
| Xác thực bằng chứng chỉ | Máy chủ có thể dùng ServerKeyExchange có chữ ký khi dùng DHE/ECDHE; chứng chỉ và thông điệp xác thực có vai trò theo bộ mật mã | Certificate thường đi cùng CertificateVerify để chứng minh quyền kiểm soát khóa riêng |
| Thời điểm mã hóa handshake | Phần lớn handshake ban đầu được gửi trước khi ChangeCipherSpec | Sau ServerHello, các thông điệp handshake tiếp theo được mã hóa |
| Thương lượng bộ mật mã | Cipher suite thường gộp thuật toán trao đổi khóa, xác thực, mã hóa và hàm băm | Cipher suite chủ yếu chỉ định AEAD và hàm băm của key schedule; nhóm khóa và thuật toán chữ ký được thương lượng riêng |
| Xác thực máy khách | CertificateRequest trong handshake; CertificateVerify chứng minh quyền kiểm soát khóa khi cần | CertificateRequest và Certificate/CertificateVerify; có thể hỗ trợ post-handshake authentication |
| Tiếp tục phiên | Session ID hoặc session ticket với abbreviated handshake | PSK và session ticket; có thể hỗ trợ 0-RTT early data |
| Renegotiation | Có cơ chế renegotiation, cần bảo vệ theo quy tắc an toàn | Không hỗ trợ renegotiation; có các cơ chế post-handshake riêng |
| Độ trễ handshake đầy đủ | Thường cần thêm một lượt trao đổi so với TLS 1.3 | Thường hoàn tất trong một RTT nếu không cần HelloRetryRequest |
| Bộ mật mã | Còn nhiều lựa chọn cũ tùy triển khai | Chỉ giữ các lựa chọn hiện đại được TLS 1.3 định nghĩa |

Bảng này mô tả khác biệt ở cấp giao thức. Hành vi thực tế còn phụ thuộc cipher suite được chọn, việc có yêu cầu chứng chỉ máy khách hay không, có dùng PSK/session resumption hay không và cấu hình của hai đầu cuối.

## 3. Handshake đầy đủ TLS 1.2 với ECDHE

Một cấu hình TLS 1.2 hiện đại thường sử dụng ECDHE hoặc DHE để trao đổi khóa tạm thời và dùng chứng chỉ máy chủ để xác thực. Trình tự khái quát:

~~~text
Client                                      Server
  |                                           |
  | -------- ClientHello -------------------> |
  |                                           |
  | <------- ServerHello -------------------- |
  | <------- Certificate -------------------- |
  | <------- ServerKeyExchange -------------- |
  | <------- [CertificateRequest] ----------- |
  | <------- ServerHelloDone ---------------- |
  |                                           |
  | -------- [Certificate] ----------------> |
  | -------- ClientKeyExchange ------------> |
  | -------- [CertificateVerify] ----------> |
  | -------- ChangeCipherSpec -------------> |
  | -------- Finished ---------------------> |
  |                                           |
  | <------- ChangeCipherSpec --------------- |
  | <------- Finished ----------------------- |
  |                                           |
  | <======= Application Data =============> |
~~~

Các thông điệp trong ngoặc vuông là tùy chọn, tùy máy chủ có yêu cầu xác thực máy khách hay không.

### 3.1. ClientHello

Máy khách gửi ClientHello, thường bao gồm:

- Phiên bản TLS cao nhất mà máy khách đề xuất theo cách thương lượng của TLS 1.2.
- Client Random.
- Danh sách cipher suite được hỗ trợ.
- Các extension như supported groups, signature algorithms, server name indication (SNI) và ALPN.
- Tham số hoặc dữ liệu cần thiết cho thương lượng tiếp theo.

ClientHello cho máy chủ biết các lựa chọn và khả năng của máy khách. Nó chưa chứng minh danh tính máy khách.

### 3.2. ServerHello

Máy chủ chọn phiên bản, cipher suite và các tham số thương lượng phù hợp rồi gửi ServerHello cùng Server Random. Hai giá trị random tham gia vào quá trình tạo bí mật và khóa phiên của TLS 1.2.

### 3.3. Certificate

Máy chủ gửi chứng chỉ X.509 của mình, thường kèm các chứng chỉ CA trung gian cần thiết để bên nhận xây dựng đường dẫn chứng thực. Chứng chỉ gốc thường đã được cấu hình trong trust store nên thường không cần gửi như một chứng chỉ trung gian.

Máy khách phải xác minh đường dẫn, thời hạn, trạng thái thu hồi theo chính sách, mục đích sử dụng và tên máy chủ tham chiếu. Chỉ nhận được một chứng chỉ có chữ ký CA hợp lệ chưa đủ để chấp nhận máy chủ.

### 3.4. ServerKeyExchange

Với bộ mật mã DHE/ECDHE, máy chủ gửi tham số trao đổi khóa tạm thời trong ServerKeyExchange. Thông điệp này được ký bằng khóa riêng tương ứng với chứng chỉ máy chủ để ràng buộc tham số trao đổi khóa với handshake hiện tại.

Chữ ký ServerKeyExchange giúp máy khách phát hiện việc một bên trung gian thay tham số trao đổi khóa. Máy khách xác minh chữ ký bằng khóa công khai trong chứng chỉ máy chủ sau khi đã kiểm tra chứng chỉ.

Không phải mọi cipher suite TLS 1.2 đều có ServerKeyExchange. Trong RSA key transport tĩnh, máy chủ thường không gửi thông điệp này vì khóa công khai RSA trong chứng chỉ được dùng để mã hóa premaster secret.

### 3.5. CertificateRequest và ServerHelloDone

Nếu cần xác thực máy khách bằng chứng chỉ, máy chủ gửi CertificateRequest để yêu cầu chứng chỉ và thông tin thuật toán chữ ký được chấp nhận. ServerHelloDone kết thúc phần thông điệp handshake của máy chủ trong full handshake TLS 1.2 kiểu này.

### 3.6. ClientKeyExchange

Máy khách gửi dữ liệu trao đổi khóa. Với ECDHE, thông điệp chứa phần khóa công khai tạm thời của máy khách. Hai bên dùng khóa riêng tạm thời của mình và khóa công khai tạm thời của bên kia để tính cùng một bí mật chung.

Bí mật chung này được dùng cùng các giá trị random và quy tắc key derivation của TLS 1.2 để tạo master secret, rồi sinh các khóa bảo vệ bản ghi.

### 3.7. CertificateVerify của máy khách

Nếu máy chủ yêu cầu chứng chỉ máy khách và loại khóa được dùng cần chứng minh quyền kiểm soát khóa riêng bằng chữ ký, máy khách gửi CertificateVerify. Chữ ký ràng buộc với các thông điệp handshake đã trao đổi trước đó, chứng minh bên gửi có quyền sử dụng khóa riêng tương ứng với chứng chỉ máy khách.

Việc gửi Certificate đơn thuần chỉ cung cấp khóa công khai và thông tin chứng chỉ. CertificateVerify mới là bằng chứng chữ ký của máy khách trong luồng xác thực chứng chỉ thông thường.

### 3.8. ChangeCipherSpec và Finished

Sau khi hai bên đã có các bí mật cần thiết, ChangeCipherSpec báo hiệu chuyển sang trạng thái bảo vệ bản ghi đã thương lượng. Máy khách gửi Finished được bảo vệ bằng các khóa mới. Máy chủ kiểm tra Finished rồi gửi ChangeCipherSpec và Finished của mình.

Finished xác nhận tính toàn vẹn của transcript handshake và việc hai bên có cùng trạng thái bí mật. Nó không thay thế kiểm tra danh tính trong chứng chỉ.

## 4. RSA key transport trong TLS 1.2

TLS 1.2 từng hỗ trợ RSA key transport, trong đó máy khách tạo premaster secret rồi mã hóa nó bằng khóa công khai RSA trong chứng chỉ máy chủ. Máy chủ dùng khóa riêng RSA để giải mã.

Trình tự rút gọn:

~~~text
Client                                      Server
  | -------- ClientHello -------------------> |
  | <------- ServerHello -------------------- |
  | <------- Certificate (RSA) -------------- |
  | <------- ServerHelloDone ---------------- |
  | -------- ClientKeyExchange ------------> |
  |          encrypted premaster secret      |
  | -------- ChangeCipherSpec -------------> |
  | -------- Finished ---------------------> |
  | <------- ChangeCipherSpec --------------- |
  | <------- Finished ----------------------- |
~~~

Trong cơ chế này, ClientKeyExchange mang premaster secret đã được mã hóa bằng RSA. Không có trao đổi khóa tạm thời DHE/ECDHE như ví dụ trước.

Hạn chế quan trọng là thiếu forward secrecy đối với dữ liệu phiên: nếu kẻ tấn công ghi lại lưu lượng và sau này lấy được khóa riêng RSA dài hạn của máy chủ, họ có thể có khả năng giải mã các phiên RSA key transport đã ghi lại. Đây là một lý do quan trọng khiến RSA key transport đã bị loại khỏi TLS 1.3 và các triển khai hiện đại ưu tiên trao đổi khóa tạm thời.

Cần phân biệt RSA dùng để ký với RSA dùng để vận chuyển khóa. Một chứng chỉ RSA có thể được dùng cho chữ ký trong một cấu hình phù hợp; điều đó không đồng nghĩa handshake đang dùng RSA key transport.

## 5. Handshake đầy đủ TLS 1.3

TLS 1.3 tổ chức lại handshake và đưa phần lớn thông điệp sau ServerHello vào kênh đã mã hóa. Với full handshake dùng chứng chỉ và (EC)DHE, trình tự cơ bản:

~~~text
Client                                      Server
  |                                           |
  | -------- ClientHello -------------------> |
  |          supported_versions              |
  |          key_share                       |
  |          signature_algorithms             |
  |                                           |
  | <------- ServerHello -------------------- |
  |          selected key_share              |
  |                                           |
  | <======= EncryptedExtensions ============ |
  | <======= [CertificateRequest] =========== |
  | <======= Certificate ==================== |
  | <======= CertificateVerify ============== |
  | <======= Finished ======================== |
  |                                           |
  | -------- [Certificate] ----------------> |
  | -------- [CertificateVerify] ----------> |
  | -------- Finished ---------------------> |
  |                                           |
  | <======= Application Data =============> |
~~~

Các thông điệp trong ngoặc vuông chỉ xuất hiện khi máy chủ yêu cầu xác thực máy khách và máy khách có chứng chỉ phù hợp. Máy chủ có thể gửi dữ liệu ứng dụng sau Finished của mình trong khi chờ phần kết thúc handshake từ máy khách, theo các quy tắc TLS 1.3.

### 5.1. ClientHello và key_share

ClientHello TLS 1.3 dùng extension supported_versions để đề xuất phiên bản và key_share để gửi phần khóa công khai tạm thời cho một hoặc nhiều nhóm trao đổi khóa được hỗ trợ. Máy khách cũng gửi signature_algorithms để nêu các thuật toán chữ ký mà nó có thể xác minh.

Việc gửi key_share cho phép máy chủ thường chọn một nhóm phù hợp mà không cần thêm một vòng thương lượng. Nếu không có key share phù hợp, máy chủ có thể gửi HelloRetryRequest để yêu cầu máy khách gửi ClientHello mới với nhóm hoặc dữ liệu cần thiết.

### 5.2. ServerHello

ServerHello chọn phiên bản TLS 1.3, cipher suite và dữ liệu trao đổi khóa hoặc PSK tương ứng. Với full handshake dùng (EC)DHE, hai bên tính bí mật chung từ khóa riêng tạm thời của mình và key share của bên kia.

Sau ServerHello, hai bên có đủ thông tin để dẫn xuất các handshake traffic keys. Vì vậy, các thông điệp handshake tiếp theo được bảo vệ bằng mã hóa và xác thực.

### 5.3. EncryptedExtensions

EncryptedExtensions mang các extension được máy chủ chọn hoặc phản hồi mà không nằm trong ServerHello. Ví dụ có thể gồm thông tin ALPN hoặc các tham số mở rộng khác theo giao thức.

Thông điệp này đã được mã hóa trong TLS 1.3. Điều đó khác với nhiều thông điệp handshake tương ứng trong TLS 1.2 vốn được gửi trước ChangeCipherSpec.

### 5.4. CertificateRequest

Nếu máy chủ muốn xác thực máy khách bằng chứng chỉ trong handshake hiện tại, nó gửi CertificateRequest. Yêu cầu này nêu các loại chứng chỉ hoặc thuật toán chữ ký được chấp nhận theo quy tắc giao thức.

### 5.5. Certificate

Máy chủ gửi Certificate chứa chứng chỉ đầu cuối và thường cả chuỗi chứng chỉ cần thiết. Nếu dùng xác thực chứng chỉ, máy khách kiểm tra chứng chỉ theo PKI: xây dựng đường dẫn đến trust anchor, xác minh chữ ký, thời hạn, trạng thái thu hồi theo chính sách, tên dịch vụ, mục đích sử dụng và các ràng buộc khác.

Trong TLS 1.3, thông điệp Certificate được mã hóa bằng handshake traffic keys. Người quan sát thụ động trên mạng không thể đọc trực tiếp danh tính chứng chỉ từ phần handshake này nếu không có khóa giải mã phù hợp.

### 5.6. CertificateVerify

Sau Certificate, máy chủ gửi CertificateVerify. Thông điệp này chứa chữ ký tạo bằng khóa riêng tương ứng với khóa công khai trong chứng chỉ. Chữ ký được tính theo quy tắc TLS 1.3 trên transcript handshake cùng ngữ cảnh xác thực được quy định.

CertificateVerify chứng minh máy chủ kiểm soát khóa riêng và ràng buộc bằng chứng đó với handshake hiện tại. Nếu thiếu hoặc sai chữ ký khi xác thực bằng chứng chỉ, máy khách phải từ chối handshake.

### 5.7. Finished

Máy chủ gửi Finished để xác nhận transcript và các bí mật handshake. Máy khách xác minh Finished trước khi tin rằng phần handshake phía máy chủ đã hoàn tất.

Nếu máy chủ yêu cầu xác thực máy khách, máy khách tiếp tục gửi Certificate, CertificateVerify khi cần, rồi Finished. Máy chủ xác minh chứng chỉ và chữ ký máy khách theo chính sách trước khi chấp nhận danh tính máy khách.

## 6. Certificate và CertificateVerify khác nhau thế nào?

Hai thông điệp này có liên hệ nhưng không thể thay thế nhau.

| Thông điệp | Nội dung hoặc bằng chứng | Mục đích |
|---|---|---|
| Certificate | Chứng chỉ X.509 và có thể gồm chuỗi chứng chỉ | Cung cấp khóa công khai và danh tính được CA chứng thực |
| CertificateVerify | Chữ ký bằng khóa riêng tương ứng với chứng chỉ trên transcript theo ngữ cảnh TLS | Chứng minh quyền kiểm soát khóa riêng và ràng buộc với handshake hiện tại |
| Finished | Giá trị xác thực dựa trên handshake traffic secret và transcript | Xác nhận tính toàn vẹn handshake và việc hai bên có cùng bí mật phiên |

Một chứng chỉ có thể hoàn toàn hợp lệ nhưng bên gửi không có khóa riêng tương ứng. Khi đó, việc chỉ gửi Certificate không chứng minh bên gửi đang kiểm soát danh tính được ghi trong chứng chỉ.

CertificateVerify cung cấp bằng chứng sở hữu khóa trong phiên. Finished xác nhận trạng thái mật mã của toàn bộ handshake theo quy tắc giao thức. Ba thông điệp thực hiện các vai trò bổ sung cho nhau.

### Khác biệt vai trò giữa hai phiên bản

- Trong TLS 1.2 với ECDHE/DHE, máy chủ thường dùng chữ ký trong ServerKeyExchange để xác thực các tham số trao đổi khóa; CertificateVerify thường xuất hiện ở phía máy khách khi xác thực chứng chỉ máy khách cần chữ ký.
- Trong TLS 1.3, CertificateVerify được dùng sau Certificate để chứng minh quyền kiểm soát khóa riêng trong xác thực chứng chỉ của bên gửi, gồm máy chủ và máy khách khi có yêu cầu.

Vì vậy, khi phân tích trace, không nên tìm một thông điệp ServerKeyExchange trong TLS 1.3. Vai trò xác thực tham số trao đổi khóa và transcript được tổ chức theo cấu trúc mới.

## 7. Khi nào các thông điệp handshake được mã hóa?

Một khác biệt lớn là thời điểm bắt đầu bảo vệ các thông điệp handshake.

### TLS 1.2

Trong full handshake thông thường, ClientHello, ServerHello, Certificate và các thông điệp handshake ban đầu được gửi trước khi ChangeCipherSpec chuyển trạng thái bảo vệ bản ghi. Sau khi gửi ChangeCipherSpec, Finished và dữ liệu tiếp theo được bảo vệ bằng các khóa phiên đã thiết lập.

### TLS 1.3

Sau ServerHello, các handshake traffic keys được dẫn xuất. Các thông điệp tiếp theo như EncryptedExtensions, CertificateRequest, Certificate, CertificateVerify và Finished được mã hóa.

Điều này giúp bảo vệ riêng tư tốt hơn cho các thông tin handshake, bao gồm chứng chỉ máy chủ trong full handshake thông thường. ClientHello và ServerHello vẫn có các phần hiển thị trên mạng; TLS 1.3 không có nghĩa toàn bộ handshake đều được che giấu.

| Thông điệp | TLS 1.2 full handshake điển hình | TLS 1.3 full handshake điển hình |
|---|---|---|
| ClientHello | Không mã hóa | Không mã hóa trong handshake cơ bản |
| ServerHello | Không mã hóa | Không mã hóa |
| Certificate của máy chủ | Thường không mã hóa trước ChangeCipherSpec | Được mã hóa sau ServerHello |
| Tham số trao đổi khóa | ServerKeyExchange thường trước ChangeCipherSpec | Key share được thương lượng trong ClientHello/ServerHello |
| CertificateVerify | Tùy vị trí và vai trò; trong luồng client auth gửi trước ChangeCipherSpec | Được mã hóa trong handshake |
| Finished | Được bảo vệ bằng khóa mới sau ChangeCipherSpec | Được mã hóa bằng handshake traffic key |
| Application Data | Sau khi hoàn tất chuyển trạng thái bảo vệ | Sau khi có khóa ứng dụng; có thể có early data trong resumption 0-RTT |

Trong TLS 1.3, máy chủ có thể gửi dữ liệu ứng dụng sau flight đầu tiên (sau Finished của máy chủ) và trước khi nhận Finished từ máy khách. Ở thời điểm đó, máy chủ chưa có bảo đảm về danh tính hoặc tính sống của máy khách vì ClientHello có thể bị phát lại. Nếu ứng dụng yêu cầu xác thực máy khách, chỉ xử lý dữ liệu cần danh tính đó sau khi hoàn tất xác thực máy khách; dữ liệu gửi sớm phải được giới hạn theo mô hình rủi ro. Ứng dụng cũng cần hiểu đúng thời điểm handshake hoàn tất theo vai trò của từng đầu cuối.

## 8. Trao đổi khóa và forward secrecy

TLS 1.2 hỗ trợ nhiều phương pháp trao đổi khóa. Trong đó, ECDHE và DHE dùng khóa tạm thời để tạo bí mật chung, còn RSA key transport dùng khóa công khai RSA dài hạn của máy chủ để mã hóa premaster secret.

TLS 1.3 loại bỏ RSA key transport tĩnh và các phương pháp trao đổi khóa tĩnh cũ. Full handshake thông thường sử dụng (EC)DHE; handshake tiếp tục phiên có thể sử dụng PSK, có hoặc không kết hợp trao đổi khóa Diffie-Hellman tạm thời.

### Forward secrecy

Forward secrecy (FS) là thuộc tính giúp bảo vệ bí mật của các phiên trong quá khứ ngay cả khi khóa riêng dài hạn dùng để xác thực bị lộ về sau, với điều kiện khóa tạm thời đã được tạo và xóa đúng cách.

- TLS 1.2 dùng ECDHE/DHE có thể đạt forward secrecy.
- TLS 1.2 dùng RSA key transport không có forward secrecy đối với dữ liệu đã ghi lại theo mô hình tấn công nêu trên.
- TLS 1.3 full handshake dùng (EC)DHE có forward secrecy nếu triển khai đúng.
- TLS 1.3 resumption dùng PSK kết hợp DHE có thể duy trì forward secrecy cho dữ liệu ứng dụng theo mô hình tương ứng.
- PSK-only resumption không có cùng bảo đảm như trao đổi khóa tạm thời mới; 0-RTT early data có các giới hạn bảo vệ riêng.

Forward secrecy không thay thế xác thực danh tính. Nó bảo vệ bí mật phiên trước việc khóa dài hạn bị lộ, trong khi chứng chỉ và chữ ký xác thực giúp xác định bên giao tiếp.

## 9. Cipher suite và cách thương lượng thuật toán

Trong TLS 1.2, tên cipher suite thường thể hiện nhiều thành phần: phương pháp trao đổi khóa, cơ chế xác thực, thuật toán mã hóa và hàm băm. Ví dụ, một suite ECDHE_RSA kết hợp trao đổi khóa ECDHE với xác thực chữ ký RSA, rồi dùng một cơ chế mã hóa và hàm băm được chỉ định trong tên suite.

Trong TLS 1.3, cipher suite chỉ xác định thuật toán bảo vệ bản ghi AEAD và hàm băm dùng trong key schedule. Nhóm trao đổi khóa được thương lượng qua supported_groups/key_share; thuật toán chữ ký được thương lượng qua signature_algorithms.

Ví dụ minh họa:

| TLS 1.2 | Ý nghĩa khái quát |
|---|---|
| ECDHE_RSA_WITH_AES_128_GCM_SHA256 | ECDHE trao đổi khóa, RSA xác thực chữ ký, AES-GCM bảo vệ bản ghi, SHA-256 tham gia dẫn xuất khóa |

| TLS 1.3 | Ý nghĩa khái quát |
|---|---|
| TLS_AES_128_GCM_SHA256 | AES-128-GCM bảo vệ bản ghi; SHA-256 dùng trong key schedule |

Tên cipher suite TLS 1.3 không cho biết chứng chỉ dùng RSA hay ECDSA, và cũng không chỉ định nhóm ECDHE. Cần đọc các extension thương lượng tương ứng để biết những lựa chọn đó.

TLS 1.3 cũng loại bỏ nhiều thuật toán và chế độ cũ, chẳng hạn RSA key transport, các suite CBC, RC4 và 3DES khỏi bộ cipher suite TLS 1.3. Việc loại bỏ giúp giảm số lựa chọn yếu và đơn giản hóa cấu trúc giao thức.

## 10. Xác thực máy khách bằng chứng chỉ

TLS chủ yếu cần máy khách xác thực máy chủ. Một số môi trường yêu cầu xác thực hai chiều (mutual TLS, mTLS), trong đó máy chủ cũng xác minh chứng chỉ máy khách.

### Trong TLS 1.2

Máy chủ gửi CertificateRequest trong handshake. Máy khách trả Certificate nếu có chứng chỉ phù hợp, thực hiện ClientKeyExchange và thường gửi CertificateVerify để chứng minh quyền kiểm soát khóa riêng. Sau đó hai bên hoàn tất ChangeCipherSpec và Finished.

Máy chủ cần kiểm tra đường dẫn chứng chỉ máy khách, danh tính, mục đích sử dụng, trạng thái thu hồi và chính sách ủy quyền. Chứng chỉ hợp lệ không tự động có nghĩa chủ thể được phép truy cập mọi tài nguyên.

### Trong TLS 1.3

Máy chủ gửi CertificateRequest đã được mã hóa sau ServerHello. Máy khách gửi Certificate và CertificateVerify khi cần, rồi gửi Finished. Máy chủ xác minh chứng chỉ và chữ ký máy khách trước khi chấp nhận danh tính.

TLS 1.3 có thể hỗ trợ post-handshake client authentication nếu được thương lượng và cấu hình phù hợp. Cơ chế này cho phép máy chủ yêu cầu xác thực máy khách sau khi handshake chính đã hoàn tất, theo các quy tắc riêng của TLS 1.3.

### Key Usage và mục đích chứng chỉ

Khi chứng chỉ được dùng để ký CertificateVerify, khóa cần có quyền ký số phù hợp. Nếu Key Usage hiện diện, bit digitalSignature phải đáp ứng hồ sơ áp dụng. Với TLS 1.2 RSA key transport cũ, chứng chỉ máy chủ có thể cần keyEncipherment; yêu cầu này không áp dụng theo cách đó cho TLS 1.3 vì TLS 1.3 không dùng RSA key transport.

Extended Key Usage cũng cần phù hợp với vai trò, ví dụ serverAuth hoặc clientAuth theo mục đích chứng chỉ và hồ sơ áp dụng.

## 11. Tiếp tục phiên trong TLS 1.2 và TLS 1.3

Tiếp tục phiên (session resumption) giúp giảm chi phí handshake khi hai bên đã có trạng thái hoặc bí mật phiên được thiết lập trước đó.

### TLS 1.2

TLS 1.2 có thể dùng Session ID hoặc session ticket. Handshake rút gọn (abbreviated handshake) thường bỏ qua việc gửi lại toàn bộ chuỗi chứng chỉ và trao đổi khóa đầy đủ. Hai bên dùng trạng thái phiên đã lưu để tạo khóa mới hoặc tiếp tục theo cơ chế được định nghĩa.

### TLS 1.3

TLS 1.3 dùng Pre-Shared Key (PSK) thường được hình thành từ session ticket đã cấp trong phiên trước. ClientHello có thể chứa PSK identity và binder để chứng minh khả năng sử dụng PSK. Máy chủ chọn PSK phù hợp và có thể kết hợp với key share mới.

Vì handshake resumption có thể không gửi lại Certificate, bên vận hành cần hiểu chính sách thời hạn ticket, phạm vi danh tính được tiếp tục và cách xử lý khi chứng chỉ hoặc tài khoản ban đầu bị thu hồi. Việc tiếp tục phiên không nên được hiểu là một lần xác thực danh tính mới hoàn toàn.

## 12. TLS 1.3 0-RTT early data

TLS 1.3 có thể cho phép máy khách gửi early data ngay sau ClientHello khi tiếp tục phiên bằng PSK và đã báo hiệu extension early_data trong ClientHello. Cơ chế này được gọi là 0-RTT vì dữ liệu ứng dụng có thể được gửi trước khi hoàn tất handshake mới.

Lợi ích là giảm độ trễ cho các yêu cầu phù hợp. Tuy nhiên, early data có nguy cơ bị phát lại (replay). Kẻ tấn công có thể ghi lại và gửi lại dữ liệu early data trong những điều kiện nhất định, tùy cơ chế chống replay và triển khai của máy chủ.

Vì vậy:

- Chỉ cho phép early data cho thao tác có thể xử lý an toàn khi bị phát lại.
- Tránh gửi yêu cầu thay đổi trạng thái không idempotent, như chuyển tiền hoặc tạo giao dịch không có khóa chống trùng lặp.
- Không gửi bí mật hoặc dữ liệu nhạy cảm nếu mô hình bảo vệ không đáp ứng yêu cầu.
- Máy chủ cần có chính sách chống replay phù hợp và không giả định mọi triển khai có thể loại bỏ hoàn toàn nguy cơ.
- Ứng dụng phải phân biệt early data với dữ liệu gửi sau khi handshake hoàn tất.

0-RTT không phải đặc tính của TLS 1.2. Đây cũng không phải một chế độ xác thực chứng chỉ mới; nó là cơ chế tối ưu độ trễ dựa trên PSK đã thiết lập trước. Vì early traffic keys được dẫn xuất từ PSK trước khi có trao đổi khóa tạm thời mới, early data 0-RTT không có forward secrecy như dữ liệu ứng dụng được bảo vệ sau handshake dùng PSK kết hợp DHE.

## 13. Renegotiation và các cơ chế sau handshake

TLS 1.2 có renegotiation, cho phép hai bên thực hiện một handshake mới bên trong kết nối đã tồn tại để thương lượng lại tham số hoặc yêu cầu xác thực bổ sung. Renegotiation cần được bảo vệ theo các quy tắc an toàn, vì cơ chế cũ từng có nguy cơ bị lợi dụng nếu không ràng buộc đúng với handshake trước.

TLS 1.3 loại bỏ renegotiation. Thay vào đó, giao thức có các cơ chế riêng sau handshake:

- **Post-handshake authentication:** máy chủ có thể yêu cầu chứng chỉ máy khách sau handshake chính khi điều kiện giao thức và cấu hình cho phép.
- **KeyUpdate:** hai bên cập nhật traffic keys cho dữ liệu ứng dụng mà không thực hiện lại toàn bộ handshake.
- **NewSessionTicket:** máy chủ cấp thông tin ticket để hỗ trợ tiếp tục phiên trong tương lai.

Các cơ chế này có mục đích riêng. KeyUpdate không xác thực lại danh tính; NewSessionTicket không phải chứng chỉ mới; post-handshake authentication không phải renegotiation theo mô hình TLS 1.2.

## 14. Thương lượng phiên bản và bảo vệ downgrade

TLS 1.2 và TLS 1.3 dùng cách thương lượng phiên bản khác nhau. TLS 1.3 sử dụng extension supported_versions trong ClientHello để nêu các phiên bản được hỗ trợ. ServerHello xác định phiên bản được chọn theo quy tắc giao thức.

TLS 1.3 còn có cơ chế downgrade protection trong trường hợp máy chủ hỗ trợ phiên bản mới nhưng phải thương lượng xuống phiên bản cũ. Máy chủ có thể đặt giá trị nhận diện đặc biệt trong ServerHello random để máy khách TLS 1.3 phát hiện một số tình huống downgrade bất thường.

Máy khách và máy chủ cần:
- Bật các phiên bản TLS được tổ chức chấp nhận.
- Tắt các phiên bản cũ không còn phù hợp.
- Không tự động hạ phiên bản chỉ để vượt qua lỗi kết nối mà không có chính sách.
- Kiểm tra supported_versions và kết quả thương lượng trong trace.
- Cảnh báo khi có dấu hiệu downgrade hoặc cấu hình phiên bản không nhất quán.

Không nên suy ra phiên bản TLS chỉ từ một cipher suite hoặc một trường legacy_version. Cần đọc các trường thương lượng theo đúng quy tắc của từng phiên bản.

## 15. Kiểm tra chứng chỉ: phần chung và phần khác biệt

Dù dùng TLS 1.2 hay TLS 1.3, bên nhận vẫn cần xác minh chứng chỉ theo các nguyên tắc PKI cơ bản:

1. Xây dựng đường dẫn chứng thực đến trust anchor được chấp nhận.
2. Xác minh chữ ký trên các chứng chỉ con.
3. Kiểm tra thời hạn notBefore và notAfter.
4. Kiểm tra trạng thái thu hồi theo chính sách.
5. So khớp tên máy chủ hoặc danh tính tham chiếu với SAN theo hồ sơ xác thực.
6. Kiểm tra Basic Constraints, Key Usage, EKU và Name Constraints.
7. Đánh giá thuật toán, tham số và kích thước khóa.
8. Kiểm tra chính sách chứng chỉ và extension critical.

Điểm khác biệt nằm ở cách khóa của chứng chỉ được dùng trong handshake:

- TLS 1.2 với ECDHE/DHE dùng khóa chứng chỉ máy chủ để xác minh chữ ký ServerKeyExchange.
- TLS 1.2 RSA key transport dùng khóa công khai RSA để mã hóa premaster secret trong cơ chế cũ.
- TLS 1.3 dùng CertificateVerify để chứng minh quyền kiểm soát khóa riêng trên transcript; chứng chỉ không được dùng để mã hóa premaster secret theo RSA key transport.

Do đó, cấu hình Key Usage và loại khóa phù hợp phụ thuộc phiên bản, bộ mật mã và vai trò chứng chỉ. Không nên tái sử dụng một profile chứng chỉ cũ mà không đánh giá lại khi chuyển sang TLS 1.3.

## 16. Phân tích trace: nhận biết thông điệp theo phiên bản

Khi đọc packet capture hoặc log handshake, trước tiên hãy xác định phiên bản được thương lượng và loại handshake. Sau đó mới diễn giải thông điệp.

| Dấu hiệu | TLS 1.2 | TLS 1.3 |
|---|---|---|
| ServerHelloDone | Có trong full handshake kiểu truyền thống | Không có |
| ServerKeyExchange | Có trong các suite DHE/ECDHE | Không có thông điệp riêng này |
| ClientKeyExchange | Có trong full handshake | Không có thông điệp này |
| ChangeCipherSpec | Dùng để chuyển trạng thái bảo vệ bản ghi | Không dùng theo vai trò chuyển trạng thái như TLS 1.2 |
| EncryptedExtensions | Không có | Có |
| CertificateVerify phía máy chủ | Không phải thông điệp xác thực máy chủ tương ứng theo cách TLS 1.3 | Dùng để chứng minh quyền kiểm soát khóa riêng |
| CertificateRequest | Có thể xuất hiện trong handshake | Có thể xuất hiện sau ServerHello và được mã hóa |
| NewSessionTicket | Có cơ chế ticket theo TLS 1.2 | Có thông điệp NewSessionTicket theo TLS 1.3 |
| 0-RTT early data | Không có | Có thể có trong PSK resumption |

TLS 1.3 có thể dùng một số giá trị tương thích với middlebox. Ví dụ, một số triển khai gửi ChangeCipherSpec giả (compatibility mode) trong những vị trí nhất định. Thông điệp này không có nghĩa TLS 1.3 đang chuyển trạng thái mã hóa theo cách TLS 1.2. Cần diễn giải theo ngữ cảnh giao thức, không chỉ dựa trên tên thông điệp.

## 17. Lỗi thường gặp khi chuyển từ TLS 1.2 sang TLS 1.3

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chờ ServerKeyExchange trong TLS 1.3 | Phân tích handshake sai hoặc coi kết nối lỗi | Dùng key_share và CertificateVerify theo cấu trúc TLS 1.3 |
| Nghĩ Certificate tự chứng minh quyền sở hữu khóa | Có thể chấp nhận bên gửi không kiểm soát khóa riêng | Kiểm tra CertificateVerify và Finished |
| Coi Finished là chữ ký chứng chỉ | Nhầm cơ chế xác thực transcript với chữ ký danh tính | Phân biệt Finished với CertificateVerify |
| Dùng RSA key transport trong TLS 1.3 | Cấu hình không tương thích giao thức | Chọn (EC)DHE hoặc PSK theo chính sách |
| Nghĩ cipher suite TLS 1.3 chỉ ra loại chứng chỉ | Chọn sai khóa hoặc thuật toán xác thực | Kiểm tra signature_algorithms và chứng chỉ riêng |
| Bỏ kiểm tra SAN vì CertificateVerify hợp lệ | Xác thực đúng khóa nhưng sai danh tính dịch vụ | So khớp danh tính tham chiếu với SAN |
| Coi 0-RTT như dữ liệu sau xác thực đầy đủ | Có thể phát sinh replay hoặc xử lý giao dịch trùng | Giới hạn early data cho thao tác replay-safe |
| Cho rằng session resumption luôn gửi lại chứng chỉ | Bỏ sót chính sách vòng đời PSK/ticket | Quản lý ticket và thời hạn theo chính sách |
| Dùng renegotiation trong TLS 1.3 | Cấu hình hoặc ứng dụng không tương thích | Dùng cơ chế post-handshake phù hợp |
| Cho rằng handshake TLS 1.3 luôn không lộ mọi metadata | Đánh giá sai quyền riêng tư | Hiểu ClientHello/ServerHello và giới hạn bảo vệ metadata |

## 18. Quy trình kiểm tra handshake theo phiên bản

Một quy trình phân tích hoặc vận hành có thể thực hiện theo thứ tự:

1. **Xác định phiên bản:** đọc kết quả thương lượng và extension supported_versions.
2. **Xác định loại handshake:** full handshake, resumption, PSK, có hay không có 0-RTT.
3. **Đọc ClientHello:** kiểm tra cipher suites, key_share, supported_groups, signature_algorithms và các extension liên quan.
4. **Đọc ServerHello:** xác định phiên bản, cipher suite, key share hoặc PSK được chọn.
5. **Xác định điểm bắt đầu mã hóa:** với TLS 1.2 theo ChangeCipherSpec; với TLS 1.3 sau ServerHello đối với handshake messages tiếp theo.
6. **Đọc thông điệp chứng chỉ:** xác định Certificate có được gửi hay không và chuỗi nào được cung cấp.
7. **Xác minh chữ ký xác thực:** TLS 1.2 kiểm tra chữ ký ServerKeyExchange khi dùng DHE/ECDHE; TLS 1.3 kiểm tra CertificateVerify.
8. **Kiểm tra danh tính và đường dẫn:** xác minh X.509, SAN, thời hạn, thu hồi, mục đích và trust anchor.
9. **Kiểm tra Finished:** xác nhận transcript và trạng thái bí mật handshake.
10. **Đánh giá dữ liệu ứng dụng:** xác định dữ liệu chỉ được gửi sau handshake hay có early data 0-RTT.
11. **Kiểm tra chính sách phiên:** resumption ticket, thời hạn, xác thực máy khách và cơ chế kết thúc phiên.
12. **Ghi nhận kết quả:** lưu phiên bản, suite, nhóm khóa, thuật toán chữ ký, kết quả xác minh và lý do thất bại.

## 19. Kiểm thử khác biệt TLS 1.2 và TLS 1.3

Kiểm thử cần bao gồm cả handshake thành công, thương lượng thất bại và trường hợp chứng chỉ không đáp ứng chính sách.

| Trường hợp | Kết quả mong đợi |
|---|---|
| TLS 1.2 với ECDHE và chứng chỉ máy chủ hợp lệ | Xác minh chữ ký ServerKeyExchange và đường dẫn chứng chỉ thành công |
| TLS 1.2 với RSA key transport bị vô hiệu hóa | Không thương lượng suite RSA key transport |
| TLS 1.3 full handshake với key_share phù hợp | Hoàn tất handshake và xác minh CertificateVerify |
| TLS 1.3 cần HelloRetryRequest | Máy khách gửi ClientHello tiếp theo theo yêu cầu |
| TLS 1.3 nhận Certificate nhưng thiếu CertificateVerify trong luồng xác thực chứng chỉ | Từ chối handshake |
| Chứng chỉ có chữ ký CA hợp lệ nhưng SAN sai | Từ chối xác thực danh tính máy chủ |
| Chứng chỉ hết hạn hoặc bị thu hồi | Từ chối theo chính sách |
| Máy chủ yêu cầu client certificate | Máy khách gửi chứng chỉ phù hợp và chứng minh quyền kiểm soát khóa |
| Client certificate sai mục đích | Từ chối xác thực máy khách |
| TLS 1.3 PSK resumption | Xác minh binder và chính sách ticket |
| TLS 1.3 0-RTT | Chỉ xử lý early data theo chính sách chống replay |
| Máy chủ hỗ trợ TLS 1.3 nhưng kết nối bị downgrade bất thường | Phát hiện và xử lý theo cơ chế downgrade protection |
| Máy khách chỉ hỗ trợ phiên bản bị cấm | Không thiết lập kết nối |
| TLS 1.3 compatibility ChangeCipherSpec | Không diễn giải nhầm thành chuyển trạng thái TLS 1.2 |

Nên kiểm tra trên các thiết bị và phiên bản thư viện khác nhau để phát hiện khác biệt cấu hình. Không chỉ dựa vào việc kết nối thành công; cần xác nhận phiên bản, nhóm khóa, thuật toán chữ ký và chính sách chứng chỉ thực sự được dùng.

## 20. Tình huống luyện tập

**Tình huống 1: Không tìm thấy ServerKeyExchange trong TLS 1.3**

Một người phân tích trace TLS 1.3 thấy ServerHello, EncryptedExtensions, Certificate, CertificateVerify và Finished, nhưng không có ServerKeyExchange. Họ kết luận máy chủ bỏ qua trao đổi khóa. Kết luận này đúng không?

Không. TLS 1.3 không có thông điệp ServerKeyExchange riêng như TLS 1.2. Dữ liệu trao đổi khóa nằm trong key_share của ClientHello và ServerHello hoặc handshake có thể sử dụng PSK.

**Tình huống 2: Chứng chỉ hợp lệ nhưng CertificateVerify sai**

Máy chủ gửi chứng chỉ có đường dẫn hợp lệ, tên SAN đúng và còn hạn. Tuy nhiên, chữ ký CertificateVerify không xác minh được. Máy khách có nên tiếp tục không?

Không. Chứng chỉ chỉ liên kết khóa công khai với danh tính. CertificateVerify chứng minh máy chủ hiện tại kiểm soát khóa riêng tương ứng và ràng buộc bằng chứng với handshake. Nếu chữ ký sai, handshake phải bị từ chối.

**Tình huống 3: TLS 1.2 dùng ECDHE**

Trong trace TLS 1.2, máy chủ gửi Certificate và ServerKeyExchange có chữ ký. Máy khách cần kiểm tra những gì?

Máy khách cần xác minh đường dẫn chứng chỉ, tên máy chủ, thời hạn, trạng thái thu hồi và mục đích. Sau đó xác minh chữ ký ServerKeyExchange bằng khóa công khai trong chứng chỉ để bảo đảm tham số ECDHE gắn với máy chủ đang được xác thực.

**Tình huống 4: TLS 1.3 không mã hóa Certificate?**

Một người vận hành cho rằng Certificate trong TLS 1.3 vẫn hiển thị rõ vì nó là chứng chỉ X.509. Điều này có chính xác không?

Không trong full handshake TLS 1.3 thông thường. Certificate được gửi sau ServerHello và được bảo vệ bằng handshake traffic keys. ClientHello và ServerHello vẫn có các phần hiển thị, nhưng thông điệp chứng chỉ sau ServerHello được mã hóa.

**Tình huống 5: Dùng 0-RTT cho thao tác chuyển tiền**

Một ứng dụng muốn gửi yêu cầu chuyển tiền bằng TLS 1.3 early data để giảm độ trễ. Có nên bật không?

Không nên dùng early data cho thao tác có thể bị phát lại và tạo thay đổi trạng thái. Nếu cần tối ưu độ trễ, ứng dụng phải thiết kế khóa chống trùng lặp hoặc đợi handshake hoàn tất trước khi gửi thao tác nhạy cảm.

**Tình huống 6: Chứng chỉ máy khách không có quyền ký số**

Máy chủ yêu cầu mTLS trong TLS 1.3. Máy khách gửi chứng chỉ nhưng Key Usage hiện diện và không cho phép digitalSignature. Có thể tiếp tục không?

Không theo hồ sơ xác thực dùng CertificateVerify. Khóa cần được phép ký bằng chứng xác thực handshake. Cần cấp chứng chỉ có Key Usage phù hợp và đúng EKU clientAuth theo chính sách.

**Tình huống 7: Cipher suite TLS 1.3 không nói rõ loại chứng chỉ**

Một người vận hành thấy TLS_AES_128_GCM_SHA256 và kết luận máy chủ phải dùng chứng chỉ RSA. Có đúng không?

Không. Cipher suite TLS 1.3 xác định AEAD và hàm băm cho key schedule. Loại khóa và thuật toán chữ ký được thương lượng riêng qua các extension và thông điệp chứng chỉ.

**Tình huống 8: Session resumption sau khi chứng chỉ bị thu hồi**

Một phiên TLS 1.3 được tiếp tục bằng PSK ticket và không gửi lại Certificate. Chứng chỉ ban đầu của máy chủ vừa bị thu hồi. Có thể mặc định phiên tiếp tục vẫn hợp lệ không?

Không nên mặc định. Chính sách cần xác định vòng đời ticket, thời điểm cấp, thời hạn và cách liên kết PSK với danh tính ban đầu. Nếu sự cố yêu cầu chặn credential ngay, cần có cơ chế thu hồi ticket hoặc trạng thái phiên theo thiết kế của hệ thống.

## 21. Checklist khi triển khai TLS 1.2 và TLS 1.3

Trước khi đưa cấu hình TLS vào vận hành, hãy kiểm tra:

- Chỉ bật phiên bản TLS được tổ chức chấp nhận.
- Cipher suite TLS 1.2 có ưu tiên DHE/ECDHE và thuật toán bảo vệ hiện đại không?
- Có loại bỏ RSA key transport và các suite cũ không còn được chấp nhận không?
- TLS 1.3 có cấu hình supported_groups và key_share phù hợp không?
- signature_algorithms có tương thích với chứng chỉ và chính sách không?
- Chứng chỉ máy chủ có SAN đúng, EKU serverAuth phù hợp và chuỗi chứng thực hợp lệ không?
- Máy chủ TLS 1.3 có chứng minh quyền kiểm soát khóa bằng CertificateVerify không?
- Máy khách có kiểm tra CertificateVerify, Finished và danh tính máy chủ không?
- Nếu dùng mTLS, client certificate có đúng EKU và Key Usage không?
- Chính sách thu hồi và thời hạn chứng chỉ có được áp dụng không?
- Session ticket và PSK có thời hạn và phạm vi phù hợp không?
- 0-RTT có bị giới hạn cho thao tác replay-safe không?
- Có vô hiệu hóa hoặc thay thế các phụ thuộc renegotiation khi chuyển sang TLS 1.3 không?
- Trace và log có được diễn giải đúng theo phiên bản giao thức không?
- Có kiểm thử downgrade, HelloRetryRequest, resumption và lỗi chứng chỉ không?

## 22. Quy trình ra quyết định

Khi phân tích một handshake TLS hoặc lựa chọn cấu hình, hãy đi theo trình tự:

1. **Xác định phiên bản:** phân biệt TLS 1.2 và TLS 1.3 bằng thông tin thương lượng chính xác.
2. **Xác định loại handshake:** full handshake, session resumption, PSK hay 0-RTT.
3. **Đọc trao đổi khóa:** TLS 1.2 có thể dùng ServerKeyExchange/ClientKeyExchange; TLS 1.3 dùng key_share hoặc PSK.
4. **Xác định cơ chế xác thực:** chứng chỉ, CertificateVerify, chữ ký ServerKeyExchange hoặc PSK theo loại handshake.
5. **Xác minh chứng chỉ:** kiểm tra đường dẫn, SAN, thời hạn, thu hồi, Key Usage, EKU và trust anchor.
6. **Kiểm tra bảo vệ transcript:** xác minh Finished và các thông điệp xác thực liên quan.
7. **Đánh giá thời điểm mã hóa:** hiểu thông điệp nào đã được bảo vệ tại từng giai đoạn.
8. **Kiểm tra chính sách phiên:** resumption, ticket, 0-RTT, post-handshake authentication và KeyUpdate.
9. **Đánh giá khả năng tương thích:** kiểm tra nhóm khóa, thuật toán chữ ký, cipher suite và phiên bản được phép.
10. **Ghi nhận quyết định:** lưu kết quả xác minh, cấu hình thương lượng và lý do từ chối nếu có.

TLS 1.2 và TLS 1.3 cùng dựa vào chứng chỉ X.509 để xác thực danh tính trong các handshake dùng chứng chỉ, nhưng tổ chức việc xác thực và trao đổi khóa theo cách khác nhau. TLS 1.2 có các cơ chế lịch sử như RSA key transport và ServerKeyExchange; TLS 1.3 dùng key_share/PSK, CertificateVerify và mã hóa handshake sớm hơn. Hiểu đúng các khác biệt này giúp phân tích trace chính xác, chọn profile chứng chỉ phù hợp và tránh nhầm lẫn giữa bằng chứng danh tính, quyền kiểm soát khóa và xác nhận trạng thái mật mã của phiên.
