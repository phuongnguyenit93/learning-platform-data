# Chứng chỉ, CA, chuỗi tin cậy và xác minh tên máy chủ

## 1. Vì sao TLS cần chứng chỉ?

Khi một trình duyệt kết nối tới máy chủ qua HTTPS, hai bên cần thiết lập một kênh có tính bí mật và toàn vẹn. Nhưng trước khi gửi dữ liệu nhạy cảm, trình duyệt còn phải biết nó đang nói chuyện với đúng máy chủ dự định, chẳng hạn máy chủ của tên miền trong URL.

Mật mã khóa công khai giúp một bên chứng minh quyền kiểm soát khóa riêng tương ứng với khóa công khai. Tuy nhiên, chỉ nhận được một khóa công khai qua mạng chưa đủ để biết khóa đó thuộc về ai. Kẻ tấn công trung gian có thể thay khóa của máy chủ bằng khóa của chính mình.

**Chứng chỉ số (digital certificate)** giải quyết bài toán gắn khóa công khai với một danh tính hoặc tên dịch vụ. Trong TLS trên Web, chứng chỉ máy chủ thường là chứng chỉ X.509 có Subject Alternative Name (SAN) chứa tên DNS hoặc địa chỉ IP mà chứng chỉ đại diện. Một tổ chức phát hành chứng chỉ (Certificate Authority, CA) ký chứng chỉ để người dùng có thể kiểm tra nguồn gốc của thông tin đó.

Việc kiểm tra không dừng ở chữ ký của một CA bất kỳ. Client phải xây dựng và xác minh một đường dẫn chứng chỉ tới **trust anchor** mà nó đã tin cậy, kiểm tra mục đích sử dụng và xác minh tên máy chủ đang kết nối.

Trong môn **Computer Science System Foundations**, chủ đề này kết nối mật mã khóa công khai, chữ ký số, TLS, mạng, xác thực, quản lý khóa và mô hình tin cậy của hệ điều hành/trình duyệt.

## 2. Chứng chỉ số chứa những gì?

Chứng chỉ X.509 liên kết một khóa công khai với thông tin về chủ thể và các giới hạn sử dụng. Chứng chỉ không chứa khóa riêng của chủ thể.

Một chứng chỉ X.509 phiên bản 3 thường có các trường và extension quan trọng:

| Trường | Ý nghĩa |
|---|---|
| Version | Phiên bản cấu trúc X.509 |
| Serial Number | Số định danh do CA cấp trong phạm vi CA đó |
| Signature Algorithm | Thuật toán CA dùng để ký chứng chỉ |
| Issuer | Tên CA phát hành chứng chỉ |
| Validity | Thời điểm bắt đầu và kết thúc hiệu lực |
| Subject | Danh tính chủ thể theo cấu trúc tên X.509 |
| Subject Public Key Info | Thuật toán và khóa công khai của chủ thể |
| Subject Alternative Name | Tên DNS, địa chỉ IP hoặc định danh khác mà chứng chỉ đại diện |
| Basic Constraints | Cho biết chứng chỉ có phải chứng chỉ CA hay không và giới hạn đường dẫn |
| Key Usage / Extended Key Usage | Các mục đích khóa và mục đích sử dụng chứng chỉ được phép |
| Authority Key Identifier / Subject Key Identifier | Thông tin hỗ trợ nhận diện khóa của issuer và subject |
| Certificate Signature | Chữ ký của issuer trên phần dữ liệu chứng chỉ |

Trong X.509 v3, SAN, Basic Constraints, Key Usage và Extended Key Usage là các extension quan trọng. Một số extension có cờ critical; nếu client không hiểu extension critical thì phải từ chối chứng chỉ theo quy tắc X.509.

Chữ ký chứng chỉ bảo vệ nội dung chứng chỉ trước thay đổi trái phép. Nó không chứng minh rằng máy chủ hiện tại đang giữ khóa riêng; bước bắt tay TLS sẽ kiểm tra việc sở hữu khóa riêng đó.

## 3. Khóa riêng, khóa công khai và chứng chỉ khác nhau

Ba đối tượng thường bị nhầm lẫn:

- **Private key (khóa riêng):** bí mật, được chủ thể giữ và dùng cho thao tác mật mã như ký.
- **Public key (khóa công khai):** có thể phân phối công khai; bên khác dùng để xác minh chữ ký hoặc thực hiện thao tác mật mã phù hợp với thuật toán.
- **Certificate (chứng chỉ):** cấu trúc dữ liệu được CA ký, chứa khóa công khai cùng thông tin danh tính và giới hạn sử dụng.

~~~text
Chủ thể tạo cặp khóa:
  private key  -> giữ bí mật
  public key   -> đưa vào Certificate Signing Request (CSR)

CA xác minh yêu cầu và phát hành:
  certificate = thông tin chủ thể + public key + extensions + chữ ký CA
~~~

CSR thường chứa public key và thông tin chủ thể yêu cầu, được ký bằng private key tương ứng để chứng minh người yêu cầu kiểm soát khóa. CSR không phải chứng chỉ và chữ ký CSR không thay thế bước CA xác minh danh tính hoặc quyền kiểm soát tên miền.

Nếu private key bị lộ, người khác có thể giả mạo chủ thể trong phạm vi mà khóa đó được chấp nhận. Thu hồi chứng chỉ, cấp chứng chỉ mới và xử lý sự cố khóa vì thế là phần quan trọng của vận hành PKI.

## 4. CA là gì?

**Certificate Authority (CA)** là tổ chức hoặc hệ thống có thẩm quyền ký và phát hành chứng chỉ theo chính sách xác minh danh tính của nó.

CA thường thực hiện các công việc:

- Xác minh người yêu cầu có quyền sử dụng tên miền hoặc danh tính cần chứng nhận.
- Kiểm tra CSR và các thuộc tính yêu cầu.
- Phát hành chứng chỉ với thời hạn, SAN, Key Usage và EKU phù hợp.
- Ký chứng chỉ bằng khóa riêng của CA.
- Công bố thông tin thu hồi hoặc trạng thái chứng chỉ theo cơ chế được hỗ trợ.
- Bảo vệ khóa ký CA và ghi lại hoạt động phát hành.

CA không làm cho một chứng chỉ trở nên đáng tin chỉ vì nó có chữ ký. Client chỉ chấp nhận CA nếu CA đó, trực tiếp hoặc thông qua đường dẫn chứng chỉ hợp lệ, kết thúc tại một trust anchor được cấu hình trong môi trường của client và thỏa chính sách kiểm tra.

## 5. Root CA, Intermediate CA và chứng chỉ máy chủ

PKI công khai thường dùng mô hình phân cấp để giảm rủi ro đối với khóa gốc.

~~~mermaid
flowchart TD
    R["Root CA<br/>Trust anchor trong trust store"]
    I1["Intermediate CA"]
    I2["Intermediate CA chuyên dụng"]
    L1["Chứng chỉ máy chủ<br/>www.example.test"]
    L2["Chứng chỉ máy chủ<br/>api.example.test"]
    R --> I1
    I1 --> I2
    I2 --> L1
    I2 --> L2
~~~

- **Root CA:** CA gốc, thường tự ký trong cấu trúc X.509 và được phân phối vào trust store thông qua hệ điều hành, trình duyệt hoặc chính sách tổ chức. Khóa riêng root thường được bảo vệ ngoại tuyến hoặc bằng HSM.
- **Intermediate CA:** CA trung gian được một CA cấp trên ký. Khóa của nó có thể được dùng để phát hành chứng chỉ cấp dưới; việc tách intermediate giúp giới hạn phạm vi và giảm việc sử dụng khóa root.
- **Leaf / End-entity certificate:** chứng chỉ cuối cùng được cấp cho máy chủ, người dùng, thiết bị hoặc dịch vụ. Chứng chỉ máy chủ TLS thường là leaf certificate.

Root certificate thường không cần được máy chủ gửi trong TLS handshake nếu client đã có root tương ứng trong trust store. Máy chủ thường gửi leaf và các intermediate cần thiết để client xây dựng đường dẫn.

## 6. Chữ ký CA tạo ra chuỗi tin cậy như thế nào?

Giả sử CA trung gian phát hành chứng chỉ máy chủ:

1. Máy chủ tạo cặp khóa riêng/công khai.
2. Máy chủ hoặc hệ thống quản lý tạo CSR chứa public key và tên cần chứng nhận.
3. CA xác minh quyền kiểm soát tên miền theo chính sách của mình.
4. CA tạo nội dung chứng chỉ và ký phần dữ liệu chứng chỉ bằng private key của CA.
5. Máy chủ nhận leaf certificate cùng các intermediate certificate cần thiết.
6. Client dùng public key của issuer để xác minh chữ ký trên chứng chỉ con.
7. Quá trình tiếp tục qua các CA trung gian cho đến trust anchor phù hợp.

Chữ ký trên chứng chỉ con chứng minh rằng người giữ khóa riêng của issuer đã ký nội dung chứng chỉ. Client còn phải xác minh issuer đó được phép phát hành chứng chỉ CA và chính issuer có đường dẫn tin cậy hợp lệ.

~~~text
Root CA
  | ký
  v
Intermediate CA
  | ký
  v
Server certificate (leaf)
  |
  +-- SAN: www.example.test
  +-- Public key: khóa công khai máy chủ
  +-- EKU: serverAuth
~~~

Đường dẫn tin cậy (certification path) là chuỗi chứng chỉ từ chứng chỉ cần xác minh tới trust anchor. Trong thực tế có thể tồn tại nhiều đường dẫn hợp lệ, ví dụ do CA trung gian được cross-sign bởi nhiều root khác nhau. Vì vậy, chain building là quá trình tìm đường dẫn phù hợp; path validation là quá trình kiểm tra đường dẫn đó theo các quy tắc và chính sách.

## 7. Trust anchor và trust store

**Trust anchor** là điểm bắt đầu tin cậy do client cấu hình. Trong PKI Web phổ biến, đó thường là một root CA certificate hoặc thông tin khóa tương ứng được tin cậy.

**Trust store** là tập hợp trust anchor và có thể kèm chính sách tin cậy mà hệ điều hành, trình duyệt, runtime hoặc ứng dụng sử dụng.

Trust store có thể khác nhau giữa:

- Windows, macOS và các bản phân phối Linux.
- Trình duyệt dùng kho chứng chỉ riêng và trình duyệt dùng kho hệ điều hành.
- Java runtime, container image và ứng dụng native.
- Máy tính cá nhân và thiết bị được quản lý bởi doanh nghiệp.
- Môi trường thử nghiệm và môi trường sản xuất.

Vì thế, cùng một chứng chỉ có thể được chấp nhận trên máy này nhưng bị từ chối trên máy khác nếu trust store hoặc chính sách khác nhau.

Một root tự ký không tự động đáng tin. Chỉ khi root hoặc khóa của nó được đưa vào trust store bằng một quy trình tin cậy, client mới có cơ sở dùng nó làm trust anchor.

## 8. Chain building và path validation

Hai bước này có liên quan nhưng khác nhau:

- **Chain building:** tìm một chuỗi chứng chỉ có thể nối từ leaf qua issuer certificate tới một trust anchor.
- **Path validation:** xác minh chuỗi tìm được thỏa các quy tắc mật mã, thời hạn, mục đích, ràng buộc CA và chính sách tin cậy.

Một client thường kiểm tra các nội dung sau:

1. Chữ ký của mỗi chứng chỉ con xác minh được bằng public key của issuer kế tiếp.
2. Chứng chỉ nằm trong thời hạn hiệu lực tại thời điểm kiểm tra.
3. Các chứng chỉ CA trung gian có Basic Constraints cho phép làm CA.
4. Key Usage của CA cho phép ký chứng chỉ, nếu extension này hiện diện.
5. Path length constraint và Name Constraints được tuân thủ.
6. Leaf certificate có mục đích sử dụng phù hợp, chẳng hạn EKU serverAuth cho xác thực máy chủ TLS.
7. Thuật toán chữ ký, độ dài khóa và tham số mật mã đáp ứng chính sách của client.
8. Không có lỗi chính sách hoặc trạng thái thu hồi bị phát hiện theo cơ chế kiểm tra mà client áp dụng.
9. Đường dẫn kết thúc tại trust anchor được chấp nhận.

Trust anchor thường được xử lý như đầu vào tin cậy của quá trình xác minh; không nên giả định mọi chứng chỉ trong chain đều được kiểm tra giống một chứng chỉ CA thông thường. Chi tiết path validation còn phụ thuộc profile, chính sách và thư viện triển khai.

## 9. Basic Constraints, Key Usage và Extended Key Usage

Các extension này giới hạn vai trò của chứng chỉ.

### 9.1. Basic Constraints

- CA:TRUE cho biết chứng chỉ được phép đại diện cho CA trong đường dẫn.
- CA:FALSE hoặc không có cờ CA phù hợp thường được dùng cho chứng chỉ cuối.
- pathLenConstraint giới hạn số chứng chỉ CA trung gian không phải self-issued được phép xuất hiện bên dưới CA đó trong đường dẫn. Self-issued là khái niệm về tên issuer/subject, không đồng nghĩa với self-signed.

Một leaf certificate không được dùng làm CA để ký chứng chỉ khác chỉ vì nó có public key hợp lệ.

### 9.2. Key Usage

Key Usage giới hạn thao tác khóa được phép. Các bit có thể gồm digitalSignature, keyCertSign, cRLSign, keyEncipherment và một số mục đích khác.

CA ký chứng chỉ thường cần keyCertSign; CA phát hành CRL thường cần cRLSign. Nếu leaf certificate có khai báo Key Usage, chứng chỉ máy chủ TLS hiện đại thường cần digitalSignature để xác thực trong handshake. Key Usage cụ thể phải phù hợp thuật toán và phiên bản TLS.

### 9.3. Extended Key Usage

EKU diễn đạt mục đích sử dụng ở mức cao hơn, ví dụ:

- serverAuth: xác thực máy chủ TLS.
- clientAuth: xác thực client TLS.
- codeSigning: ký mã.
- emailProtection: bảo vệ email theo profile phù hợp.

Nếu chứng chỉ leaf chỉ cho clientAuth mà client đang xác minh nó như chứng chỉ máy chủ, path có thể hợp lệ về chữ ký nhưng không phù hợp mục đích sử dụng.

## 10. SAN là nơi khai báo danh tính máy chủ

Đối với TLS dịch vụ, **Subject Alternative Name (SAN)** là extension quan trọng để liệt kê các định danh mà chứng chỉ đại diện.

SAN có thể chứa:

- dNSName: tên DNS, ví dụ www.example.test.
- iPAddress: địa chỉ IPv4 hoặc IPv6.
- Các loại định danh khác theo profile X.509.

Một chứng chỉ có thể chứa nhiều SAN:

~~~text
X509v3 Subject Alternative Name:
    DNS:example.test
    DNS:www.example.test
    DNS:api.example.test
    IP Address:192.0.2.10
~~~

Client phải so khớp tên mà ứng dụng định kết nối với định danh thích hợp trong SAN. Chứng chỉ có SAN cho www.example.test không tự động hợp lệ cho api.example.test nếu tên đó không được SAN hoặc wildcard hợp lệ bao phủ.

Trong xác minh dịch vụ hiện đại, không nên dựa vào Common Name (CN) trong Subject như phương án thay thế cho SAN. Quy tắc xác minh danh tính dịch vụ hiện đại dựa trên Subject Alternative Name; client cũ có thể có hành vi tương thích khác, nhưng không nên thiết kế hệ thống mới dựa vào CN fallback.

## 11. Hostname verification là gì?

**Hostname verification (xác minh tên máy chủ)** là bước client kiểm tra chứng chỉ có đại diện cho đúng tên dịch vụ mà client định kết nối hay không.

Ví dụ, người dùng truy cập:

~~~text
https://shop.example.test
~~~

Client phải xác minh chứng chỉ có định danh DNS phù hợp với shop.example.test. Việc chứng chỉ được ký bởi một CA tin cậy chưa đủ: chứng chỉ hợp lệ của bank.example.test không chứng minh danh tính của shop.example.test.

Quy trình ở mức khái niệm:

1. Lấy reference identifier từ URL hoặc cấu hình kết nối.
2. Xác định đó là DNS name hay địa chỉ IP.
3. Đọc các định danh thích hợp trong SAN.
4. So khớp theo quy tắc tên dịch vụ.
5. Từ chối kết nối nếu không có định danh phù hợp.

Hostname verification và chain validation là hai phép kiểm tra riêng. Client cần cả hai: đường dẫn chứng chỉ tin cậy và danh tính leaf khớp với đích kết nối.

## 12. Quy tắc khớp tên DNS và wildcard

Tên DNS trong SAN được so khớp theo quy tắc xác minh tên dịch vụ của client.

Một wildcard phổ biến là wildcard ở nhãn ngoài cùng bên trái:

~~~text
*.example.test
~~~

Wildcard này có thể khớp:

- www.example.test
- api.example.test

Nó không khớp:

- example.test
- a.b.example.test

Wildcard không phải ký tự đại diện tùy ý cho mọi phần của tên. Không nên tự viết thuật toán so khớp chuỗi kiểu contains hoặc endsWith để thay thế thư viện TLS đã được kiểm thử.

Với tên miền quốc tế hóa (IDN), quá trình xử lý cần tuân theo quy tắc IDNA và biểu diễn A-label phù hợp. Việc chuẩn hóa Unicode tùy tiện có thể dẫn đến hai tên hiển thị giống nhau nhưng có biểu diễn khác nhau.

## 13. Xác minh địa chỉ IP khác xác minh tên DNS

Nếu URL dùng địa chỉ IP, client cần kiểm tra SAN kiểu iPAddress chứa đúng địa chỉ IP đó.

Ví dụ:

~~~text
https://192.0.2.10/
~~~

Chứng chỉ chỉ có dNSName: server.example.test không tự động hợp lệ cho URL dùng IP 192.0.2.10, dù tên DNS đó phân giải tới địa chỉ IP này. Client cần một iPAddress SAN tương ứng với địa chỉ IP được dùng làm reference identifier.

Ngược lại, nếu ứng dụng kết nối bằng tên DNS, client kiểm tra DNS SAN theo tên đó. Không nên coi kết quả DNS lookup là bằng chứng rằng chứng chỉ cho một tên khác cũng hợp lệ.

## 14. SNI và hostname verification không phải một việc

**Server Name Indication (SNI)** là extension trong TLS ClientHello cho phép client báo tên máy chủ mà nó muốn kết nối. Điều này hữu ích khi nhiều website dùng chung một địa chỉ IP; server có thể chọn chứng chỉ và cấu hình phù hợp với tên được yêu cầu.

SNI giúp server chọn virtual host, nhưng không xác minh server có đúng danh tính hay không.

~~~text
ClientHello:
  SNI = api.example.test
        |
        v
Server chọn virtual host và gửi certificate
        |
        v
Client kiểm tra chain + thời hạn + mục đích
        |
        v
Client kiểm tra SAN có khớp api.example.test
~~~

Một server có thể nhận SNI là api.example.test nhưng vẫn gửi nhầm chứng chỉ. Client phải tự xác minh tên trong chứng chỉ. Trong TLS thông thường, SNI có thể quan sát được trên đường truyền; Encrypted ClientHello (ECH), khi được hỗ trợ và triển khai, nhằm bảo vệ thêm thông tin ClientHello nhạy cảm này.

## 15. TLS handshake dùng chứng chỉ như thế nào?

Chứng chỉ không trực tiếp mã hóa toàn bộ dữ liệu ứng dụng. Nó giúp xác thực danh tính và khóa công khai của peer. TLS handshake sau đó thiết lập các khóa phiên đối xứng để bảo vệ dữ liệu.

Trong TLS 1.3, một handshake điển hình có thể diễn ra như sau:

Sau ServerHello, các thông điệp handshake tiếp theo trong luồng thông thường được bảo vệ bằng handshake traffic keys. Sơ đồ dưới đây lược giản phần mã hóa và một số thông điệp tùy chọn.

~~~mermaid
sequenceDiagram
    participant C as TLS Client
    participant S as TLS Server

    C->>S: ClientHello (versions, key share, SNI, ALPN)
    S-->>C: ServerHello (selected parameters, key share)
    S-->>C: EncryptedExtensions
    S-->>C: Certificate (leaf + intermediates)
    S-->>C: CertificateVerify (chứng minh sở hữu private key)
    S-->>C: Finished
    Note over C: Kiểm tra chain, SAN, thời hạn và chính sách
    C->>S: Finished
    C->>S: Application data đã mã hóa
    S-->>C: Application data đã mã hóa
~~~

Các điểm cần phân biệt:

- CA signature xác minh nội dung chứng chỉ được issuer ký.
- CertificateVerify trong TLS 1.3 chứng minh server đang nắm private key tương ứng với public key trong chứng chỉ bằng cách ký transcript handshake.
- Finished xác minh tính toàn vẹn của transcript handshake bằng khóa dẫn xuất.
- Khóa phiên đối xứng được dùng để mã hóa và xác thực dữ liệu ứng dụng.

Client phải kiểm tra chain và tên máy chủ trước khi coi server đã được xác thực. TLS 1.2 có cấu trúc handshake khác; không nên áp dụng nguyên thứ tự thông điệp TLS 1.3 cho mọi phiên bản TLS.

## 16. Chứng chỉ hợp lệ không đồng nghĩa ứng dụng được phép

Chứng chỉ trả lời câu hỏi về danh tính và khóa: peer có chứng minh được quyền kiểm soát private key gắn với một danh tính được tin cậy hay không?

**Authorization (phân quyền)** là câu hỏi khác: danh tính đó được phép làm gì?

Ví dụ, một chứng chỉ client có thể được CA nội bộ ký và chain hoàn toàn hợp lệ. Nhưng dịch vụ vẫn phải kiểm tra danh tính trong chứng chỉ được ánh xạ tới tài khoản hoặc vai trò nào, có quyền đọc tài nguyên đang yêu cầu hay không, và chứng chỉ có bị giới hạn bởi chính sách nội bộ không.

Không nên coi “TLS handshake thành công” là bằng chứng người dùng được quyền thực hiện mọi thao tác.

## 17. Thu hồi chứng chỉ: CRL và OCSP

Chứng chỉ có thể cần bị thu hồi trước ngày hết hạn, ví dụ private key bị lộ, CA phát hành nhầm hoặc chủ thể không còn quyền sử dụng tên miền.

Hai cơ chế phổ biến:

- **CRL (Certificate Revocation List):** CA phát hành danh sách chứng chỉ bị thu hồi, thường nhận diện bằng issuer và serial number.
- **OCSP (Online Certificate Status Protocol):** client hoặc thành phần kiểm tra gửi truy vấn trạng thái cho OCSP responder.

OCSP responder có thể trả trạng thái như good, revoked hoặc unknown cùng thời gian hiệu lực của phản hồi. Phản hồi cần được xác thực chữ ký và kiểm tra freshness theo chính sách.

Không phải client TLS nào cũng kiểm tra thu hồi theo cùng cách. Một số client có thể soft-fail khi không liên hệ được responder; client khác áp dụng chính sách chặt hơn. Vì vậy, không nên mặc định rằng mọi trình duyệt đều từ chối ngay khi OCSP responder không truy cập được.

## 18. OCSP stapling và giới hạn của kiểm tra thu hồi

Với **OCSP stapling**, máy chủ lấy phản hồi OCSP đã được ký từ responder rồi gửi kèm trong TLS handshake. Client có thể kiểm tra phản hồi mà không cần tự gửi truy vấn trực tiếp tới responder trong mỗi lần kết nối.

Lợi ích:

- Giảm số truy vấn trực tiếp từ client tới OCSP responder.
- Giảm độ trễ và tải cho responder.
- Hạn chế việc responder nhìn thấy từng client đang truy cập tên miền nào.

Tuy nhiên, stapling cần phản hồi còn mới và chữ ký hợp lệ. Client vẫn phải kiểm tra chain, SAN và các chính sách liên quan. OCSP stapling không thay thế xác minh hostname.

Việc kiểm tra thu hồi còn có các giới hạn: cập nhật trạng thái có độ trễ, responder có thể gián đoạn và chính sách soft-fail/hard-fail khác nhau. Hệ thống quan trọng cần thiết kế vòng đời chứng chỉ và phản ứng khi khóa bị lộ, thay vì chỉ trông chờ vào một truy vấn OCSP.

## 19. Thời hạn hiệu lực và đồng hồ hệ thống

Chứng chỉ X.509 có hai mốc thời gian:

- notBefore: thời điểm chứng chỉ bắt đầu có hiệu lực.
- notAfter: thời điểm chứng chỉ hết hiệu lực.

Client so sánh thời gian hiện tại với khoảng hiệu lực. Nếu đồng hồ hệ thống sai, một chứng chỉ hợp lệ có thể bị xem là chưa có hiệu lực hoặc đã hết hạn.

Các nguyên nhân phổ biến:

- Máy client chưa đồng bộ NTP.
- VM hoặc thiết bị nhúng khởi động với đồng hồ sai.
- Chứng chỉ đã hết hạn nhưng chưa được gia hạn.
- Chứng chỉ mới được triển khai trước thời điểm notBefore.

Vận hành PKI cần giám sát ngày hết hạn, tự động gia hạn, kiểm tra triển khai và bảo đảm đồng hồ hệ thống được đồng bộ đáng tin cậy.

## 20. Self-signed certificate và private CA

**Self-signed certificate** là chứng chỉ được ký bằng private key tương ứng với public key trong chính chứng chỉ đó. Root CA thường có dạng self-signed, nhưng việc tự ký không làm chứng chỉ tự động đáng tin.

Các tình huống:

- Chứng chỉ self-signed của một máy chủ không có trong trust store thường bị client không tin cậy.
- Nếu tổ chức chủ động cài root CA nội bộ vào thiết bị được quản lý, chứng chỉ do private CA đó phát hành có thể được xác minh trong môi trường tổ chức.
- Một chứng chỉ leaf self-signed có thể được chấp nhận nếu ứng dụng cấu hình trust/pinning trực tiếp cho khóa hoặc chứng chỉ đó, nhưng cách này cần quy trình xoay vòng và khôi phục rõ ràng.

Private CA hữu ích cho dịch vụ nội bộ, thiết bị, lab hoặc môi trường doanh nghiệp. Nó cần quản lý root/intermediate, phân quyền phát hành, bảo vệ khóa, thu hồi và phân phối trust anchor.

## 21. Mutual TLS (mTLS)

Trong TLS thông thường, server trình chứng chỉ để client xác minh danh tính server. Với **mutual TLS**, server cũng yêu cầu client trình chứng chỉ để xác thực client.

~~~text
TLS một chiều:
  Client xác minh certificate của Server

Mutual TLS:
  Client xác minh certificate của Server
  Server xác minh certificate của Client
~~~

mTLS thường dùng giữa service-to-service, thiết bị IoT, API nội bộ hoặc hệ thống yêu cầu danh tính thiết bị mạnh.

Khi xác minh client certificate, server cần kiểm tra:

- Chain dẫn tới trust anchor dành cho client.
- Thời hạn và trạng thái thu hồi theo chính sách.
- SAN hoặc danh tính thiết bị/người dùng.
- EKU clientAuth và Key Usage phù hợp.
- Ánh xạ danh tính tới quyền ứng dụng.

mTLS xác thực danh tính ở tầng kênh. Ứng dụng vẫn cần authorization, giới hạn phạm vi credential, quản lý vòng đời chứng chỉ và xử lý khi thiết bị bị mất hoặc khóa bị lộ.

## 22. Certificate Transparency và giám sát phát hành

Trong Web PKI công khai, **Certificate Transparency (CT)** là cơ chế ghi nhận chứng chỉ vào các log công khai có thể kiểm tra. Mục tiêu là giúp phát hiện chứng chỉ được phát hành sai hoặc không mong muốn cho một tên miền.

CT không thay thế:

- Chữ ký CA.
- Chain validation.
- Hostname verification.
- Thu hồi chứng chỉ.
- Bảo vệ private key.

CT cung cấp khả năng quan sát và kiểm toán phát hành. Chủ sở hữu tên miền có thể giám sát log để phát hiện chứng chỉ mới được cấp ngoài dự kiến và phản ứng theo quy trình sự cố.

## 23. Quy trình phát hành và gia hạn chứng chỉ máy chủ

Một quy trình PKI điển hình:

1. Tạo private key tại máy chủ hoặc hệ thống quản lý khóa an toàn.
2. Tạo CSR chứa public key và tên dịch vụ cần chứng nhận.
3. Gửi CSR tới CA.
4. CA xác minh quyền kiểm soát tên miền hoặc danh tính.
5. CA phát hành leaf certificate và chain trung gian.
6. Triển khai certificate cùng private key tới đúng dịch vụ.
7. Cấu hình server gửi leaf và intermediate cần thiết.
8. Kiểm tra chain, SAN, thời hạn, EKU và handshake từ client thực tế.
9. Giám sát ngày hết hạn và tự động gia hạn trước thời điểm cần thiết.
10. Khi thay khóa, triển khai certificate mới, xác minh hoạt động rồi thu hồi hoặc ngừng sử dụng khóa cũ theo quy trình.

ACME là một giao thức tự động hóa việc xác minh quyền kiểm soát tên miền và cấp/gia hạn chứng chỉ. Tự động hóa giảm lỗi do quên gia hạn, nhưng không loại bỏ nhu cầu bảo vệ private key, kiểm tra cấu hình và theo dõi phát hành.

## 24. Bảo vệ private key và vận hành CA

Khóa riêng của leaf certificate cần được bảo vệ khỏi truy cập trái phép. Khóa CA, đặc biệt root CA, cần mức bảo vệ cao hơn vì có thể ký nhiều chứng chỉ khác.

Biện pháp thường dùng:

- Giới hạn quyền đọc private key theo tài khoản dịch vụ.
- Lưu khóa CA trong HSM hoặc thiết bị bảo vệ khóa phù hợp.
- Giữ root CA offline khi mô hình vận hành cho phép.
- Tách nhiệm vụ phê duyệt và phát hành.
- Ghi audit log cho thao tác ký và thu hồi.
- Có backup khóa được mã hóa và kiểm soát truy cập.
- Lập kế hoạch thay khóa, thu hồi và ứng phó khi nghi ngờ compromise.
- Không đưa private key vào source code, image container hoặc kho Git.

Sao lưu private key cũng tạo rủi ro: bản sao có thể bị đánh cắp. Cần bảo vệ backup tương đương mức nhạy cảm của khóa gốc và thử quy trình khôi phục trong môi trường kiểm soát.

## 25. Lỗi chứng chỉ thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Unknown CA / unable to get local issuer | Thiếu intermediate hoặc root không có trong trust store | Kiểm tra chain server gửi và trust store client |
| Certificate expired | notAfter đã qua | Kiểm tra thời hạn và quy trình gia hạn |
| Not yet valid | notBefore ở tương lai hoặc đồng hồ sai | Kiểm tra thời gian máy và chứng chỉ |
| Hostname mismatch | SAN không khớp tên URL | Kiểm tra SAN và reference identifier |
| Wrong purpose | EKU hoặc Key Usage không phù hợp | Kiểm tra extension và mục đích TLS |
| Invalid signature | Chứng chỉ bị thay đổi, chain sai hoặc thuật toán/khóa không phù hợp | Kiểm tra issuer, signature và chain |
| Revoked | Chứng chỉ đã bị CA thu hồi | Kiểm tra CRL/OCSP và thay chứng chỉ |
| Incomplete chain | Server không gửi intermediate cần thiết | Cấu hình full chain đúng thứ tự |

Một lỗi chain không đồng nghĩa hostname mismatch. Một chứng chỉ có thể có chain tin cậy nhưng SAN sai; ngược lại SAN có thể đúng nhưng CA không được tin cậy. Cần đọc đúng loại lỗi để tránh sửa sai thành phần.

## 26. Dùng OpenSSL để kiểm tra chứng chỉ

Có thể dùng OpenSSL để xem nội dung chứng chỉ:

~~~sh
openssl x509 -in server-cert.pem -noout -text
~~~

Chỉ xem SAN:

~~~sh
openssl x509 -in server-cert.pem -noout -ext subjectAltName
~~~

Kiểm tra chain với root và intermediate được cung cấp:

~~~sh
openssl verify \
  -CAfile root-ca.pem \
  -untrusted intermediate-ca.pem \
  -purpose sslserver \
  -verify_hostname www.example.test \
  server-cert.pem
~~~

Kiểm tra kết nối TLS và tên máy chủ:

~~~sh
openssl s_client \
  -connect www.example.test:443 \
  -servername www.example.test \
  -verify 5 \
  -verify_hostname www.example.test \
  -verify_return_error \
  -showcerts
~~~

Nếu kết nối tới IP nhưng muốn xác minh DNS name, có thể dùng địa chỉ IP ở -connect, đồng thời truyền SNI và hostname cần kiểm tra riêng. Nếu URL dùng IP làm danh tính đích, cần kiểm tra iPAddress SAN bằng tùy chọn phù hợp như -verify_ip.

Các lệnh minh họa trên kiểm tra chain và tên theo cấu hình OpenSSL; chúng không mặc nhiên chứng minh mọi ứng dụng có cùng trust store hoặc chính sách. Lệnh verify thông thường cũng không tự động thực hiện đầy đủ mọi chính sách thu hồi. Hãy xem thông báo lỗi, phiên bản OpenSSL, trust store và tùy chọn kiểm tra thực tế.

## 27. Các sai lầm thường gặp

- **Tin mọi chứng chỉ tự ký:** self-signed chỉ mô tả cách ký; trust phải đến từ cấu hình trust anchor.
- **Chỉ kiểm tra chữ ký leaf:** cần xác minh toàn bộ path và chính sách.
- **Quên gửi intermediate:** client có thể không xây dựng được chain.
- **Dùng chứng chỉ đúng CA nhưng sai tên:** chain validation không thay hostname verification.
- **Dùng CN thay SAN:** client hiện đại xác minh danh tính dịch vụ bằng SAN.
- **Nhầm SNI với xác minh hostname:** SNI giúp server chọn chứng chỉ; client vẫn phải xác minh SAN.
- **Cho rằng chứng chỉ chứa private key:** certificate chỉ chứa public key và dữ liệu được ký.
- **Cho rằng CA signature chứng minh server đang giữ private key:** TLS CertificateVerify mới chứng minh quyền kiểm soát khóa trong handshake.
- **Cho rằng chứng chỉ hợp lệ đồng nghĩa được phép truy cập:** authentication và authorization là hai bước khác nhau.
- **Cho rằng mọi client đều hard-fail khi OCSP không truy cập được:** chính sách revocation checking khác nhau.
- **Quên gia hạn:** chứng chỉ hết hạn làm kết nối bị từ chối theo chính sách xác minh.
- **Đưa private key vào repository:** có thể làm lộ danh tính và cho phép giả mạo dịch vụ.

## 28. Quy trình xác minh chứng chỉ máy chủ

Khi chẩn đoán một kết nối TLS, hãy đi theo thứ tự:

1. Xác định chính xác hostname hoặc IP mà ứng dụng định kết nối.
2. Xem server gửi leaf certificate và intermediate nào.
3. Kiểm tra notBefore/notAfter và đồng hồ client.
4. Xây dựng chain tới trust anchor có trong trust store thực tế của ứng dụng.
5. Kiểm tra chữ ký, Basic Constraints, Key Usage, EKU và các chính sách liên quan.
6. Kiểm tra SAN khớp reference identifier theo quy tắc DNS/IP.
7. Kiểm tra SNI để xác nhận server đã chọn đúng virtual host và certificate.
8. Kiểm tra trạng thái thu hồi theo chính sách client.
9. Kiểm tra TLS handshake chứng minh server sở hữu private key.
10. Nếu TLS thành công nhưng request vẫn bị từ chối, kiểm tra authorization ở tầng ứng dụng.
11. Kiểm tra gia hạn, triển khai full chain và giám sát chứng chỉ sắp hết hạn.

## 29. Ghi nhớ

- Chứng chỉ X.509 gắn public key với danh tính và các giới hạn sử dụng; nó không chứa private key.
- CA ký chứng chỉ sau khi xác minh yêu cầu theo chính sách của CA.
- Root CA là trust anchor khi được đưa vào trust store đáng tin; self-signed không tự tạo ra sự tin cậy.
- Intermediate CA giúp phân cấp và giới hạn phạm vi sử dụng khóa root.
- Chain building tìm đường dẫn; path validation kiểm tra đường dẫn theo quy tắc và chính sách.
- Basic Constraints, Key Usage và EKU giới hạn vai trò của CA và leaf certificate.
- SAN chứa định danh DNS hoặc IP dùng để xác minh máy chủ.
- Hostname verification là bước riêng với chain validation; cần cả hai.
- Wildcard DNS thường chỉ bao phủ một nhãn ở bên trái, không phải mọi cấp tên miền.
- SNI giúp server chọn virtual host; nó không chứng minh server đúng danh tính.
- TLS CertificateVerify chứng minh server nắm private key tương ứng; TLS dùng khóa phiên đối xứng để bảo vệ dữ liệu.
- CRL, OCSP và OCSP stapling hỗ trợ kiểm tra thu hồi nhưng chính sách client có thể khác nhau.
- mTLS xác thực cả hai phía; authorization vẫn do ứng dụng quyết định.
- Certificate Transparency hỗ trợ giám sát phát hành, không thay thế xác minh chain hoặc hostname.
- Private key phải được bảo vệ, gia hạn và xoay vòng theo quy trình.
- Khi lỗi TLS, cần phân biệt lỗi chain, thời hạn, mục đích, SAN, thu hồi và quyền ứng dụng.

