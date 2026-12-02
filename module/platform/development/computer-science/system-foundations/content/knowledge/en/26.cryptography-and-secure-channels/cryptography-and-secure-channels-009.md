# TLS: bắt tay, xác thực đối tác và bảo vệ dữ liệu ứng dụng

Khi trình duyệt gửi mật khẩu hoặc thông tin thanh toán đến một máy chủ, dữ liệu đi qua nhiều thành phần mạng mà ứng dụng không trực tiếp kiểm soát. Nếu dữ liệu được truyền dưới dạng rõ, người có khả năng quan sát hoặc sửa lưu lượng có thể đọc nội dung, thay đổi thông điệp hoặc giả mạo máy chủ. **TLS (Transport Layer Security)** tạo một kênh truyền được mã hóa và xác thực giữa hai đầu kết nối để giảm những rủi ro đó.

TLS được dùng trong HTTPS, API, email, cơ sở dữ liệu, VPN dạng TLS và nhiều giao thức ứng dụng khác. Nó cung cấp cơ chế bắt tay để hai bên thống nhất thuật toán và khóa phiên, xác thực danh tính bằng chứng chỉ khi cấu hình yêu cầu, rồi bảo vệ dữ liệu ứng dụng bằng mã hóa có xác thực. Hiểu TLS giúp giải thích vì sao một kết nối có thể mã hóa nhưng vẫn thất bại xác thực, vì sao chứng chỉ hợp lệ không đồng nghĩa người dùng đã đăng nhập, và vì sao lỗi cấu hình TLS có thể làm giảm cả bảo mật lẫn độ tin cậy của hệ thống.

## 1. TLS bảo vệ điều gì?

TLS được thiết kế để bảo vệ dữ liệu trên một kết nối giữa các đầu cuối đã thiết lập kênh. Ba thuộc tính cốt lõi là:

- **Bí mật (confidentiality):** người quan sát mạng không đọc được nội dung dữ liệu ứng dụng khi không có khóa phiên.
- **Toàn vẹn (integrity):** thay đổi dữ liệu trên đường truyền bị phát hiện.
- **Xác thực đối tác (peer authentication):** mỗi bên có thể kiểm tra danh tính của đối tác theo cơ chế được cấu hình. Trong HTTPS thông thường, máy khách xác thực máy chủ; xác thực máy khách bằng chứng chỉ là tùy chọn.

TLS không tự xác thực người dùng của ứng dụng. Chứng chỉ máy chủ liên kết khóa công khai với tên miền và chuỗi tin cậy được máy khách chấp nhận; chữ ký `CertificateVerify` trong handshake chứng minh đầu kết nối nắm khóa riêng tương ứng. Ứng dụng vẫn cần cơ chế đăng nhập, phân quyền và kiểm tra quyền trên từng tài nguyên.

TLS cũng không che giấu mọi thông tin về giao tiếp. Địa chỉ IP, cổng, thời điểm, kích thước và nhịp lưu lượng thường vẫn có thể quan sát. Tên máy chủ có thể xuất hiện trong SNI của ClientHello nếu không dùng cơ chế bảo vệ tương ứng như Encrypted ClientHello. TLS bảo vệ nội dung kênh, không bảo đảm máy chủ đầu cuối không bị xâm nhập, không ngăn ứng dụng ghi dữ liệu nhạy cảm vào log và không chứng minh nội dung nghiệp vụ là đúng.

## 2. Vị trí của TLS trong đường truyền

TLS nằm giữa giao thức ứng dụng và giao vận. Với HTTPS, HTTP được truyền bên trong TLS; TLS thường chạy trên TCP. TLS 1.3 cũng được dùng làm nền tảng mật mã cho QUIC, nhưng QUIC tích hợp bắt tay TLS với giao thức vận chuyển riêng thay vì đặt TLS record layer trực tiếp trên TCP.

```mermaid
flowchart TD
    A[Ứng dụng: HTTP, API, giao thức cơ sở dữ liệu] --> B[TLS: bắt tay, khóa phiên, record]
    B --> C[TCP: luồng byte tin cậy]
    C --> D[IP và mạng]
    D --> E[Liên kết vật lý hoặc không dây]
```

Ứng dụng gửi dữ liệu rõ cho thư viện TLS ở đầu gửi. Thư viện đóng gói dữ liệu thành các TLS record, mã hóa và xác thực từng record, sau đó chuyển byte đã bảo vệ xuống TCP. Ở đầu nhận, TLS kiểm tra tính xác thực của record, giải mã rồi đưa dữ liệu rõ trở lại ứng dụng.

Ranh giới tin cậy thường kết thúc tại điểm TLS bị giải mã. Nếu một load balancer hoặc reverse proxy kết thúc TLS, dữ liệu từ proxy đến máy chủ phía sau cần được bảo vệ riêng nếu mạng nội bộ không nằm trong cùng ranh giới tin cậy. Mã hóa từ trình duyệt đến proxy không tự động bảo vệ chặng proxy đến dịch vụ ứng dụng.

## 3. Những thành phần mật mã trong TLS

TLS kết hợp nhiều cơ chế mật mã vì mỗi cơ chế giải quyết một phần khác nhau của bài toán:

| Thành phần | Vai trò trong TLS |
|---|---|
| Mật mã khóa công khai | Chứng minh quyền sở hữu khóa riêng qua chữ ký số; chứng chỉ công khai khóa xác thực |
| Trao đổi khóa (EC)DHE | Hai bên tạo bí mật chung qua kênh công khai mà không gửi bí mật đó trực tiếp |
| Hàm băm mật mã | Tạo dấu vết thông điệp bắt tay và làm đầu vào cho dẫn xuất khóa |
| HKDF | Dẫn xuất nhiều khóa độc lập từ bí mật chung và ngữ cảnh bắt tay |
| AEAD | Mã hóa dữ liệu và xác thực nội dung cùng dữ liệu phụ trong một thao tác |
| Chứng chỉ X.509 và PKI | Liên kết khóa công khai với danh tính như tên DNS thông qua chữ ký của tổ chức phát hành |

TLS 1.3 thường dùng trao đổi khóa Diffie-Hellman trên đường cong elliptic (ECDHE) hoặc nhóm Diffie-Hellman hữu hạn (DHE), HKDF để dẫn xuất khóa và thuật toán AEAD như AES-GCM hoặc ChaCha20-Poly1305 để bảo vệ dữ liệu. Chữ ký số như RSA-PSS hoặc ECDSA có thể được dùng để xác thực bắt tay; thuật toán chữ ký cụ thể được thương lượng riêng.

Không nên nhầm **trao đổi khóa** với **xác thực**. ECDHE tạo bí mật chung nhưng tự nó không chứng minh đối tác là ai. Chữ ký bằng khóa riêng của chứng chỉ giúp xác thực máy chủ trong bắt tay TLS có chứng chỉ. Hai chức năng kết hợp để chống kẻ trung gian tự thiết lập hai khóa riêng với hai đầu kết nối.

## 4. Bắt tay TLS 1.3

Handshake là giai đoạn hai bên thương lượng tham số, tạo khóa và xác thực đối tác trước khi truyền dữ liệu ứng dụng thông thường. TLS 1.3 đã rút gọn bắt tay so với các phiên bản cũ và mã hóa phần lớn thông điệp bắt tay sau ServerHello.

```mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ
    C->>S: ClientHello (phiên bản, cipher suites, SNI, ALPN, key share)
    S->>C: ServerHello (lựa chọn và key share)
    Note over C,S: Hai bên dẫn xuất handshake traffic keys
    S->>C: EncryptedExtensions
    S->>C: Certificate (nếu dùng xác thực chứng chỉ)
    S->>C: CertificateVerify (nếu xác thực bằng chứng chỉ)
    S->>C: Finished
    Note over C,S: Máy khách kiểm tra chuỗi chứng chỉ, chữ ký và Finished
    C->>S: Finished
    Note over C,S: Kênh sẵn sàng cho dữ liệu ứng dụng
    C->>S: Application Data (được mã hóa và xác thực)
    S->>C: Application Data (được mã hóa và xác thực)
```

Sơ đồ thể hiện một full handshake TLS 1.3 với xác thực máy chủ bằng chứng chỉ, không dùng xác thực máy khách. Một số thông điệp có thể xuất hiện hoặc vắng mặt tùy cấu hình, chẳng hạn `CertificateRequest` khi máy chủ yêu cầu chứng chỉ máy khách. Thông điệp `NewSessionTicket` có thể được gửi sau khi bắt tay hoàn tất để hỗ trợ kết nối sau.

### 4.1. ClientHello

Máy khách gửi `ClientHello` để thông báo khả năng và tham số của nó. Các trường hoặc extension quan trọng gồm:

- `supported_versions`: các phiên bản TLS máy khách hỗ trợ.
- `cipher_suites`: các bộ thuật toán mã hóa được hỗ trợ.
- `supported_groups` và `key_share`: nhóm trao đổi khóa và giá trị công khai tạm thời mà máy khách đề xuất.
- `signature_algorithms`: các thuật toán chữ ký máy khách có thể xác minh.
- `server_name` (SNI): tên máy chủ mà máy khách muốn kết nối, giúp máy chủ chọn chứng chỉ và cấu hình phù hợp khi dùng chung địa chỉ IP.
- `application_layer_protocol_negotiation` (ALPN): các giao thức ứng dụng máy khách có thể dùng, chẳng hạn HTTP/2 hoặc HTTP/1.1.

`ClientHello` thường được gửi trước khi hai bên có khóa phiên. Vì vậy, trong TLS 1.3 thông thường, nội dung ClientHello không được mã hóa. SNI truyền thống cũng có thể nhìn thấy trên đường truyền nếu không dùng ECH.

### 4.2. ServerHello và dẫn xuất khóa bắt tay

Máy chủ chọn phiên bản, cipher suite, nhóm và key share phù hợp rồi gửi `ServerHello`. Với trao đổi khóa ECDHE/DHE, mỗi bên kết hợp khóa riêng tạm thời của mình với giá trị công khai của bên kia để tạo ra cùng một bí mật chung. Khóa riêng tạm thời không được gửi qua mạng.

Bí mật chung không được dùng trực tiếp làm khóa mã hóa record. TLS 1.3 đưa bí mật và transcript của handshake qua HKDF để dẫn xuất các secret và traffic key riêng cho từng hướng, từng giai đoạn. Việc tách khóa giúp tránh dùng lại cùng một khóa cho nhiều mục đích.

Sau `ServerHello`, hai bên đã có đủ thông tin để dẫn xuất handshake traffic keys. Vì vậy, các thông điệp tiếp theo trong server flight, bao gồm chứng chỉ và chữ ký xác thực, được bảo vệ bằng khóa bắt tay.

### 4.3. EncryptedExtensions và chứng chỉ máy chủ

`EncryptedExtensions` mang các tham số mở rộng mà máy chủ đã chọn, ví dụ giao thức ứng dụng được ALPN thương lượng. Nếu dùng xác thực chứng chỉ, máy chủ gửi `Certificate` chứa chuỗi chứng chỉ cần thiết để máy khách kiểm tra.

Máy khách phải kiểm tra chứng chỉ trước khi tin danh tính máy chủ. Các kiểm tra thường gồm:

1. Chuỗi chữ ký dẫn đến một trust anchor có trong kho tin cậy của máy khách.
2. Chứng chỉ còn trong thời hạn hiệu lực và có mục đích sử dụng phù hợp.
3. Tên máy chủ yêu cầu khớp với Subject Alternative Name (SAN) trong chứng chỉ.
4. Thuật toán, kích thước khóa và chữ ký đáp ứng chính sách bảo mật.
5. Các chính sách thu hồi hoặc trạng thái chứng chỉ được xử lý theo cấu hình và môi trường triển khai.

Chứng chỉ máy chủ cho tên DNS phải chứa tên đó trong SAN. Nếu kết nối bằng địa chỉ IP, chứng chỉ cần có SAN dạng IP tương ứng. Sự hiện diện của một tên trong Common Name cũ không nên được dùng thay cho việc kiểm tra SAN hiện đại.

### 4.4. CertificateVerify và Finished

`CertificateVerify` là chữ ký số được tạo bằng khóa riêng tương ứng với chứng chỉ. Chữ ký bao phủ ngữ cảnh và transcript handshake theo quy định TLS 1.3. Máy khách xác minh chữ ký bằng khóa công khai trong chứng chỉ. Điều này chứng minh đầu bên kia sở hữu khóa riêng và ràng buộc khóa đó với đúng phiên bắt tay hiện tại.

`Finished` chứa giá trị xác thực dựa trên khóa bắt tay và transcript. Máy nhận kiểm tra để xác nhận thông điệp bắt tay không bị thay đổi và bên gửi nắm được bí mật cần thiết. Chỉ sau khi xác minh các bước tương ứng, máy khách mới coi máy chủ đã được xác thực và hai bên hoàn tất việc thiết lập kênh.

### 4.5. Máy khách hoàn tất bắt tay

Trong trường hợp xác thực máy khách được yêu cầu, máy chủ gửi `CertificateRequest` trong server flight. Máy khách có thể trả `Certificate` và `CertificateVerify` để chứng minh quyền sở hữu khóa riêng của chứng chỉ máy khách. Nếu không yêu cầu hoặc không dùng chứng chỉ máy khách, máy khách bỏ qua các thông điệp này và gửi `Finished`.

Khi cả hai bên đã kiểm tra `Finished` hợp lệ, handshake hoàn tất. Dữ liệu ứng dụng thông thường có thể được truyền bằng application traffic keys. Máy chủ có thể gửi vé phiên để máy khách sử dụng cho việc tiếp tục phiên sau.

## 5. Xác thực máy chủ bằng chứng chỉ số

### 5.1. Chứng chỉ X.509 và chuỗi tin cậy

Chứng chỉ X.509 chứa khóa công khai, danh tính, thời hạn, thông tin tổ chức phát hành, mục đích sử dụng và chữ ký số của CA. Mô hình PKI thường tạo một chuỗi:

```mermaid
flowchart TD
    R[Root CA: trust anchor trong kho tin cậy]
    I[Intermediate CA]
    L[Leaf certificate: api.example.com]
    R -->|ký| I
    I -->|ký| L
    C[Máy khách] -->|xây dựng và kiểm tra chuỗi| R
    C -->|kiểm tra SAN và thời hạn| L
```

Máy chủ thường gửi chứng chỉ leaf và các intermediate cần thiết. Root CA thường đã có sẵn trong trust store của hệ điều hành, trình duyệt hoặc ứng dụng, nên máy chủ thường không cần gửi root. Máy khách xác minh chữ ký theo chuỗi cho đến một trust anchor mà nó tin cậy.

Một chứng chỉ được ký đúng về mặt toán học chưa chắc được chấp nhận. Máy khách còn phải kiểm tra tên, thời hạn, mục đích sử dụng, chính sách thuật toán và các ràng buộc khác. Chứng chỉ tự ký có thể dùng trong môi trường kiểm thử hoặc PKI riêng nếu trust anchor được cài đặt có chủ đích; nó không tự động được công chúng tin cậy.

### 5.2. SNI, SAN và ALPN

SNI cho phép một máy chủ phục vụ nhiều tên miền trên cùng địa chỉ IP biết tên nào được yêu cầu trước khi gửi chứng chỉ. SNI là tên do máy khách khai báo, không phải bằng chứng xác thực. Bằng chứng danh tính đến từ việc kiểm tra chứng chỉ và chữ ký trong handshake.

SAN xác định các tên hoặc địa chỉ mà chứng chỉ có hiệu lực. Máy khách phải so sánh danh tính mà ứng dụng định kết nối với SAN theo quy tắc phù hợp. Nếu ứng dụng kết nối `api.example.com` nhưng chứng chỉ chỉ có `www.example.com`, handshake phải thất bại ở bước xác minh danh tính dù chứng chỉ còn hạn và được CA tin cậy.

ALPN thương lượng giao thức ứng dụng trong quá trình bắt tay TLS. Ví dụ, máy khách có thể đề xuất `h2` và `http/1.1`; hai bên chọn một giao thức chung. ALPN không thay thế xác thực chứng chỉ, cũng không mã hóa dữ liệu độc lập với TLS.

### 5.3. Thu hồi chứng chỉ

Chứng chỉ có thể cần bị thu hồi trước ngày hết hạn nếu khóa riêng bị lộ, tên miền thay đổi quyền kiểm soát hoặc CA phát hiện sai sót. PKI có thể dùng Certificate Revocation List (CRL), Online Certificate Status Protocol (OCSP) hoặc OCSP stapling để cung cấp trạng thái thu hồi.

Trong thực tế, cách xử lý trạng thái thu hồi khác nhau giữa trình duyệt, hệ điều hành và thư viện. Một số môi trường có cơ chế kiểm tra trực tuyến, cache hoặc chính sách soft-fail khi dịch vụ trạng thái không truy cập được. Vì vậy, vận hành chứng chỉ cần kết hợp bảo vệ khóa riêng, tự động gia hạn, giám sát hạn dùng, quy trình thu hồi và kiểm tra cấu hình trust store.

## 6. Xác thực hai chiều bằng mTLS

Trong HTTPS thông thường, máy khách xác thực máy chủ bằng chứng chỉ, còn người dùng hoặc dịch vụ máy khách thường được xác thực ở tầng ứng dụng bằng mật khẩu, token hoặc cơ chế khác. **Mutual TLS (mTLS)** yêu cầu cả máy chủ và máy khách trình chứng chỉ để xác thực danh tính ở tầng TLS.

mTLS thường dùng trong giao tiếp service-to-service, API nội bộ, hệ thống quản trị và môi trường zero-trust. Máy chủ gửi `CertificateRequest`; máy khách trả chứng chỉ cùng `CertificateVerify`. Máy chủ xác minh chuỗi chứng chỉ, mục đích sử dụng và danh tính máy khách theo chính sách riêng.

Ví dụ, một dịch vụ thanh toán chỉ chấp nhận kết nối từ dịch vụ hóa đơn có chứng chỉ do CA nội bộ cấp. Sau khi TLS xác thực chứng chỉ máy khách, ứng dụng vẫn cần ánh xạ danh tính chứng chỉ sang quyền nghiệp vụ: chứng chỉ có thể đại diện cho một workload, nhưng không tự động được phép gọi mọi API.

| Tiêu chí | TLS xác thực máy chủ | mTLS |
|---|---|---|
| Máy khách xác minh máy chủ | Có | Có |
| Máy chủ xác minh máy khách bằng chứng chỉ | Không bắt buộc | Có |
| Cách nhận diện máy khách | Thường ở tầng ứng dụng | Chứng chỉ máy khách, thường kết hợp định danh ứng dụng |
| Vận hành | Quản lý chứng chỉ máy chủ và trust store phía máy khách | Quản lý thêm cấp phát, luân chuyển, thu hồi và trust policy cho chứng chỉ máy khách |

mTLS không loại bỏ nhu cầu phân quyền. Nếu một chứng chỉ máy khách bị sao chép hoặc cấp quá rộng, kẻ tấn công có thể sử dụng danh tính đó cho đến khi chứng chỉ hoặc khóa bị thu hồi và hệ thống chặn truy cập.

## 7. Bảo vệ dữ liệu ứng dụng bằng TLS record

Sau handshake, TLS chia luồng dữ liệu thành các record. Mỗi record có loại nội dung, độ dài và dữ liệu được bảo vệ bằng traffic key phù hợp. Trong TLS 1.3, dữ liệu ứng dụng được mã hóa bằng thuật toán AEAD.

AEAD thực hiện đồng thời hai việc:

- Mã hóa plaintext để người không có khóa không đọc được nội dung.
- Tạo thẻ xác thực để phát hiện dữ liệu hoặc thông tin phụ bị sửa đổi.

TLS sử dụng số thứ tự record ngầm định để tạo nonce cho AEAD cùng với IV của traffic key. Máy nhận duy trì trạng thái tương ứng và xác minh thẻ trước khi chấp nhận plaintext. Khi xác thực thất bại, record không được chuyển cho ứng dụng như dữ liệu hợp lệ.

TLS record layer còn có cơ chế quản lý kích thước record và cập nhật khóa. Trong TLS 1.3, `KeyUpdate` cho phép một bên yêu cầu cập nhật application traffic keys mà không cần bắt tay lại toàn bộ. Khóa mới được dẫn xuất từ secret hiện tại theo quy tắc của giao thức.

TLS chạy trên TCP nên TCP cung cấp thứ tự và truyền lại byte bị mất. TLS không thay thế cơ chế truyền tin cậy của TCP. Trên QUIC, TLS 1.3 cung cấp handshake và khóa mã hóa, còn QUIC đảm nhiệm truyền dữ liệu, đánh số packet và xử lý mất gói theo cơ chế riêng.

## 8. Phiên bản, cipher suite và forward secrecy

### 8.1. TLS 1.2 và TLS 1.3

TLS 1.3 đơn giản hóa các lựa chọn mật mã, loại bỏ nhiều cơ chế cũ và rút ngắn handshake. Trong TLS 1.3, cipher suite chủ yếu chỉ định thuật toán AEAD và hàm băm dùng cho HKDF; nhóm trao đổi khóa và thuật toán chữ ký được thương lượng qua các extension riêng.

TLS 1.2 có cấu trúc cipher suite gắn nhiều thành phần hơn, bao gồm phương thức trao đổi khóa, xác thực, mã hóa và hàm băm. Khi phải hỗ trợ TLS 1.2 vì tương thích, nên dùng bộ cấu hình hiện đại dựa trên ECDHE/DHE và AEAD, đồng thời tắt các lựa chọn lỗi thời theo hướng dẫn của nền tảng triển khai.

TLS 1.0 và TLS 1.1 đã lỗi thời và không nên được bật cho hệ thống mới. Khả năng hỗ trợ phiên bản cụ thể phụ thuộc thư viện TLS, hệ điều hành và yêu cầu tương thích của khách hàng.

### 8.2. Ví dụ cipher suite TLS 1.3

Một số cipher suite phổ biến trong TLS 1.3:

- `TLS_AES_128_GCM_SHA256`
- `TLS_AES_256_GCM_SHA384`
- `TLS_CHACHA20_POLY1305_SHA256`

Tên cipher suite không mô tả toàn bộ handshake. Ví dụ, `TLS_AES_128_GCM_SHA256` chỉ định AES-128-GCM cho record và SHA-256 cho các thao tác dẫn xuất khóa/transcript. Nhóm ECDHE và thuật toán chữ ký vẫn được thương lượng riêng.

### 8.3. Forward secrecy

Forward secrecy (bí mật chuyển tiếp) nghĩa là việc lộ khóa riêng dài hạn của máy chủ sau này không cho phép giải mã các phiên trước đó đã ghi lại, với điều kiện các khóa tạm thời đã bị xóa và phiên dùng trao đổi khóa tạm thời phù hợp. ECDHE/DHE tạo bí mật phiên riêng biệt cho mỗi lần bắt tay.

TLS 1.3 không còn RSA key transport tĩnh. Tuy nhiên, với kết nối tiếp tục phiên dựa trên PSK, chế độ PSK-only không tạo bí mật DH tạm thời mới cho lần kết nối đó; chế độ PSK kết hợp (EC)DHE có thể cung cấp forward secrecy cho dữ liệu phiên mới. Việc lựa chọn resumption mode và bảo vệ ticket key vẫn cần được cân nhắc.

## 9. Tiếp tục phiên và dữ liệu 0-RTT

Handshake đầy đủ có chi phí độ trễ và CPU. TLS hỗ trợ tiếp tục phiên để giảm công việc khi máy khách kết nối lại. Trong TLS 1.3, máy chủ có thể cấp session ticket; máy khách dùng thông tin này như một pre-shared key (PSK) trong lần bắt tay tiếp theo.

Tiếp tục phiên có thể giảm số bước trao đổi và chi phí xác thực lại bằng chứng chỉ. Máy chủ cần bảo vệ khóa mã hóa ticket, giới hạn vòng đời ticket, hỗ trợ luân chuyển khóa và xử lý ticket bị lộ hoặc bị thu hồi theo thiết kế.

### 9.1. 0-RTT early data

TLS 1.3 có thể cho phép máy khách gửi một phần dữ liệu ứng dụng ngay trong lần tiếp tục phiên trước khi handshake mới hoàn tất. Cơ chế này gọi là early data hoặc 0-RTT. Nó giảm độ trễ, nhưng dữ liệu early data có thể bị phát lại (replay) trong một số mô hình tấn công.

Do nguy cơ replay, không nên dùng 0-RTT cho thao tác không idempotent như chuyển tiền, tạo đơn hàng, cấp quyền hoặc thay đổi trạng thái mà việc thực hiện lặp lại gây hậu quả. Nếu dùng early data, máy chủ phải có chính sách chống replay phù hợp với kiến trúc triển khai và chỉ chấp nhận các thao tác an toàn khi bị lặp. Một ứng dụng có thể từ chối early data cho endpoint nhạy cảm hoặc yêu cầu máy khách gửi lại sau khi handshake hoàn tất.

0-RTT cũng có đặc tính bảo mật khác với application data sau handshake hoàn tất: nó được bảo vệ bằng khóa dẫn xuất từ PSK và không có trao đổi DH tạm thời mới trong chính phần early data. Vì vậy, cần cân nhắc cả replay và forward secrecy khi quyết định bật tính năng.

## 10. Ví dụ kiểm tra một kết nối TLS

### 10.1. Dùng OpenSSL quan sát handshake

Lệnh sau kết nối đến máy chủ HTTPS, gửi SNI, yêu cầu TLS 1.3 và hiển thị chứng chỉ:

```bash
openssl s_client \
  -connect example.com:443 \
  -servername example.com \
  -tls1_3 \
  -alpn h2 \
  -verify_hostname example.com \
  -verify_return_error \
  -showcerts
```

Khi đọc kết quả, chú ý:

- Phiên bản giao thức và cipher suite đã thương lượng.
- Chứng chỉ leaf, issuer và chuỗi intermediate.
- Kết quả xác minh chuỗi tin cậy và tên máy chủ.
- ALPN đã chọn, nếu có.
- Thông tin session và handshake được thư viện hiển thị.

Để xem SAN và thời hạn của một chứng chỉ đã lưu:

```bash
openssl x509 -in server.crt -noout \
  -subject -issuer -dates -ext subjectAltName -ext extendedKeyUsage
```

Kết quả từ `openssl s_client` phụ thuộc trust store và phiên bản OpenSSL đang dùng. Một kết nối thành công từ máy phát triển chưa chứng minh mọi máy khách trong môi trường triển khai đều có cùng trust store hoặc chính sách xác minh.

### 10.2. Dùng Python xác minh máy chủ

Module `ssl` của Python có thể tạo context với cấu hình xác minh chứng chỉ mặc định của hệ điều hành hoặc môi trường Python:

```python
import socket
import ssl

hostname = "example.com"
context = ssl.create_default_context()

with socket.create_connection((hostname, 443), timeout=5) as raw_socket:
    with context.wrap_socket(raw_socket, server_hostname=hostname) as tls_socket:
        print("TLS version:", tls_socket.version())
        print("Cipher:", tls_socket.cipher())
        print("Peer certificate:", tls_socket.getpeercert())
```

`create_default_context()` bật xác minh chứng chỉ và kiểm tra hostname theo mặc định. Tham số `server_hostname` vừa cung cấp tên cho SNI vừa cho phép kiểm tra danh tính DNS của chứng chỉ. Trong mã sản xuất, cần xử lý timeout, lỗi chứng chỉ, lỗi kết nối và vòng đời socket phù hợp.

Không tắt `CERT_REQUIRED` hoặc `check_hostname` để làm cho kết nối lỗi trở nên “thành công”. Cách làm đó loại bỏ bước xác minh danh tính và khiến ứng dụng có thể mã hóa một kết nối đến nhầm máy chủ.

## 11. Cấu hình và vận hành TLS an toàn

Một triển khai TLS tốt cần chính sách nhất quán từ cấp phát chứng chỉ đến giám sát kết nối. Các thực hành thường dùng gồm:

1. Ưu tiên TLS 1.3; chỉ bật TLS 1.2 khi cần tương thích và cấu hình các bộ thuật toán hiện đại.
2. Tắt SSL cũ, TLS 1.0/1.1 và các thuật toán yếu hoặc đã bị loại khỏi chính sách bảo mật.
3. Bật xác minh chứng chỉ và hostname ở mọi máy khách; quản lý trust store rõ ràng.
4. Bảo vệ khóa riêng bằng quyền truy cập tối thiểu, secret manager, HSM hoặc cơ chế phù hợp với mức độ nhạy cảm.
5. Tự động gia hạn chứng chỉ trước ngày hết hạn và giám sát lỗi gia hạn.
6. Gửi đủ intermediate certificate để máy khách xây dựng chuỗi tin cậy.
7. Dùng SNI và ALPN đúng cách khi phục vụ nhiều tên miền hoặc giao thức.
8. Cân nhắc mTLS cho giao tiếp workload-to-workload và quản lý danh tính máy khách theo vòng đời.
9. Đánh giá 0-RTT theo rủi ro replay của từng thao tác ứng dụng.
10. Kiểm tra cả hai chặng khi TLS kết thúc tại load balancer hoặc reverse proxy.

Không nên tự viết thuật toán mật mã hoặc tự tạo quy trình bắt tay riêng. Hãy dùng thư viện TLS được duy trì, cập nhật bản vá và cấu hình theo khuyến nghị của nhà cung cấp thư viện, hệ điều hành và nền tảng triển khai.

### 11.1. Hiệu năng và độ trễ

TLS thêm công việc mã hóa/giải mã và trao đổi bắt tay. Các yếu tố ảnh hưởng gồm số round trip, chi phí tính toán khóa, kích thước chứng chỉ, khả năng tăng tốc AES của CPU, số kết nối mới, thời gian sống của kết nối và việc tiếp tục phiên.

Các biện pháp cải thiện thường là tái sử dụng kết nối, dùng keep-alive, bật session resumption phù hợp, giảm chuỗi chứng chỉ dư thừa và chọn thuật toán được thư viện cùng phần cứng hỗ trợ hiệu quả. Không nên tắt xác minh chứng chỉ hoặc giảm mức bảo vệ để tối ưu vài mili giây mà không đánh giá rủi ro.

TLS 1.3 full handshake thường cần một round trip TLS sau khi kết nối TCP đã được thiết lập. Resumption và 0-RTT có thể giảm thêm độ trễ, nhưng 0-RTT có giới hạn replay đã nêu ở trên. Kết quả thực tế cần đo trong môi trường có mạng, CPU và tải tương tự môi trường vận hành.

### 11.2. Gia hạn và luân chuyển chứng chỉ

Chứng chỉ máy chủ thường có thời hạn hữu hạn. Quy trình vận hành cần theo dõi ngày hết hạn, tự động yêu cầu chứng chỉ mới, xác minh SAN và chuỗi intermediate, triển khai chứng chỉ và kiểm tra kết nối sau thay đổi. Khóa riêng có thể được giữ nguyên hoặc luân chuyển tùy chính sách; nếu khóa có dấu hiệu bị lộ, cần tạo khóa mới, cấp chứng chỉ mới và thu hồi chứng chỉ cũ theo quy trình ứng phó.

Với mTLS, việc luân chuyển còn liên quan đến chứng chỉ của từng workload, trust bundle và thời gian chồng lấp để các dịch vụ chuyển đổi mà không gây gián đoạn. Danh tính chứng chỉ nên được ánh xạ đến một định danh workload rõ ràng và có quyền tối thiểu.

## 12. Chẩn đoán lỗi TLS

Handshake có thể thất bại vì nhiều lý do. Cần phân biệt lỗi thương lượng, lỗi xác minh chứng chỉ và lỗi ở tầng ứng dụng.

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Không có phiên bản chung | Máy khách và máy chủ không có TLS version giao nhau | Kiểm tra cấu hình phiên bản ở cả hai đầu |
| Không có cipher suite chung | Chính sách cipher hoặc thư viện không tương thích | Xem cipher suites và phiên bản thư viện TLS |
| Certificate expired | Chứng chỉ hết hạn hoặc đồng hồ hệ thống sai | Kiểm tra `notBefore`, `notAfter` và thời gian hệ thống |
| Hostname mismatch | SAN không chứa tên máy khách đang truy cập | Kiểm tra hostname, SNI và SAN |
| Unknown CA / unable to get issuer | Thiếu intermediate hoặc trust anchor không được tin cậy | Kiểm tra chuỗi chứng chỉ và trust store |
| Certificate required | Máy chủ yêu cầu chứng chỉ máy khách nhưng client không gửi hoặc gửi sai | Kiểm tra cấu hình mTLS và client certificate |
| Handshake failure | Tham số, thuật toán chữ ký, nhóm trao đổi khóa hoặc chính sách không tương thích | Thu thập log ở hai đầu và kiểm tra extension đã thương lượng |
| TLS thành công nhưng HTTP lỗi | Lỗi ở ứng dụng, định tuyến, quyền hoặc giao thức được chọn | Kiểm tra ALPN, HTTP status, log proxy và ứng dụng |

Một quy trình điều tra thực tế:

1. Xác nhận hostname và địa chỉ mà ứng dụng thật sự kết nối.
2. Kiểm tra thời gian hệ thống, DNS, SNI và chứng chỉ máy chủ.
3. Kiểm tra phiên bản TLS, cipher suite, nhóm và ALPN được thương lượng.
4. Kiểm tra trust store, intermediate certificate và SAN.
5. Với mTLS, xác minh chứng chỉ máy khách, chuỗi tin cậy và ánh xạ danh tính.
6. Đối chiếu log hai đầu cùng thời điểm; tránh ghi khóa riêng, token hoặc dữ liệu nhạy cảm vào log.
7. Sau khi sửa, kiểm tra lại từ các loại máy khách và môi trường triển khai đại diện.

## 13. Các giới hạn và hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Có biểu tượng HTTPS nghĩa là website an toàn tuyệt đối | TLS bảo vệ kênh và xác thực tên máy chủ; ứng dụng vẫn có thể có lỗ hổng hoặc lừa đảo |
| Chứng chỉ hợp lệ nghĩa là người dùng đã được xác thực | Chứng chỉ máy chủ xác thực đầu cuối; đăng nhập người dùng là cơ chế khác |
| Dùng HTTPS là mọi chặng đều được mã hóa | TLS chỉ bảo vệ đến điểm kết thúc TLS; chặng phía sau cần bảo vệ riêng |
| ECDHE tự xác thực máy chủ | ECDHE tạo bí mật chung; chứng chỉ và chữ ký mới ràng buộc bí mật với danh tính |
| Chứng chỉ có chữ ký CA là đủ | Còn phải kiểm tra chuỗi, SAN, thời hạn, mục đích và chính sách tin cậy |
| 0-RTT luôn an toàn vì đã mã hóa | Early data có thể bị replay; thao tác không idempotent cần tránh |
| mTLS thay thế phân quyền | mTLS xác thực danh tính workload; ứng dụng vẫn phải quyết định quyền truy cập |
| TLS che giấu mọi metadata | IP, thời gian, kích thước và một số tên giao thức vẫn có thể lộ |

TLS cũng không bảo vệ dữ liệu sau khi đã giải mã ở tiến trình đầu cuối. Nếu máy chủ bị xâm nhập, khóa riêng bị đánh cắp, bộ nhớ bị đọc hoặc ứng dụng ghi dữ liệu nhạy cảm ra log, mã hóa trên đường truyền không giải quyết được các vấn đề đó.

## 14. Tình huống tổng hợp: bảo vệ API giữa các dịch vụ

Một hệ thống gồm gateway, dịch vụ đơn hàng và dịch vụ thanh toán. Người dùng kết nối HTTPS đến gateway. Gateway gọi dịch vụ đơn hàng, rồi dịch vụ đơn hàng gọi dịch vụ thanh toán.

Thiết kế có thể gồm:

- Trình duyệt xác thực gateway bằng chứng chỉ máy chủ có SAN khớp tên miền công khai.
- Gateway và dịch vụ đơn hàng dùng mTLS để xác thực danh tính workload nội bộ.
- Dịch vụ đơn hàng và dịch vụ thanh toán tiếp tục dùng mTLS với trust policy riêng.
- Ứng dụng ánh xạ danh tính chứng chỉ sang quyền gọi API cụ thể; dịch vụ thanh toán chỉ chấp nhận lời gọi từ workload được cấp quyền.
- Mỗi chặng có log kết nối, phiên bản TLS, kết quả xác minh và mã lỗi mà không ghi dữ liệu bí mật.
- Chứng chỉ và trust bundle được tự động luân chuyển; hệ thống cảnh báo trước khi chứng chỉ hết hạn.
- 0-RTT bị tắt cho endpoint tạo giao dịch và thay đổi trạng thái thanh toán.

```mermaid
flowchart LR
    U[Trình duyệt] -->|HTTPS: xác thực gateway| G[API Gateway]
    G -->|mTLS: workload identity| O[Dịch vụ đơn hàng]
    O -->|mTLS: workload identity| P[Dịch vụ thanh toán]
    G -.->|Chính sách chứng chỉ và trust| T[PKI / Trust Store]
    O -.-> T
    P -.-> T
```

Thiết kế này bảo vệ từng chặng và cho phép mỗi dịch vụ xác minh danh tính của đối tác trực tiếp. Nó vẫn cần phân quyền ở tầng ứng dụng, quản lý secret, bảo vệ máy chủ, giám sát và kiểm soát truy cập mạng. Nếu gateway kết thúc TLS công khai rồi gọi dịch vụ phía sau bằng HTTP rõ, nội dung có thể bị lộ trên chặng nội bộ dù trình duyệt đã dùng HTTPS.

## 15. Những điểm cần ghi nhớ

- TLS thiết lập kênh truyền có bí mật và toàn vẹn; xác thực máy chủ thường dựa trên chứng chỉ và chữ ký trong handshake.
- TLS 1.3 dùng ClientHello và ServerHello để thương lượng, dẫn xuất khóa bắt tay, xác minh chứng chỉ và Finished rồi mới truyền application data thông thường.
- ECDHE/DHE tạo bí mật chung; HKDF dẫn xuất khóa; AEAD bảo vệ từng record.
- Máy khách phải kiểm tra chuỗi tin cậy, SAN, thời hạn, mục đích sử dụng và chính sách thuật toán của chứng chỉ.
- mTLS xác thực cả hai đầu bằng chứng chỉ, nhưng không thay thế phân quyền ứng dụng.
- Session resumption giảm chi phí bắt tay; 0-RTT có nguy cơ replay và cần giới hạn theo ngữ nghĩa thao tác.
- TLS chỉ bảo vệ đến điểm kết thúc TLS; các chặng tiếp theo và dữ liệu sau giải mã cần biện pháp bảo vệ riêng.
- Vận hành TLS đòi hỏi quản lý khóa riêng, gia hạn chứng chỉ, trust store, cấu hình phiên bản và giám sát lỗi.

Khi điều tra một kết nối an toàn, hãy lần theo ba câu hỏi: hai bên đã thương lượng khóa như thế nào, mỗi bên xác minh danh tính đối tác ra sao, và dữ liệu ứng dụng được bảo vệ đến đâu. Trả lời được ba câu hỏi này sẽ giúp phân biệt lỗi mật mã, lỗi chứng chỉ, lỗi cấu hình và lỗi ở tầng ứng dụng.
