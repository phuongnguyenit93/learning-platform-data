# TLS, chứng chỉ và thiết lập kênh truyền được bảo vệ

Khi học viên mở `https://learn.example.com` để nộp bài, trình duyệt cần gửi tài khoản, cookie phiên và nội dung bài nộp qua những mạng mà người dùng không kiểm soát. Nếu chỉ truyền dữ liệu rõ (*plaintext*), người nghe lén trên đường đi có thể đọc nội dung; kẻ đứng giữa có thể sửa kết quả hoặc giả làm máy chủ. Tuy nhiên, nhìn thấy biểu tượng khóa trong trình duyệt **không** tự chứng minh máy chủ đáng tin về mặt nghiệp vụ, cũng không có nghĩa tất cả metadata của kết nối đã được ẩn.

**TLS (*Transport Layer Security*)** là giao thức mật mã thiết lập **kênh truyền được bảo vệ** giữa các thực thể giao tiếp. Trong mô hình dùng phổ biến trên web, TLS cung cấp:

- **Bảo mật nội dung (confidentiality):** người ngoài không đọc được dữ liệu ứng dụng trong bản ghi TLS được mã hóa, nếu thuật toán và khóa được bảo vệ.
- **Toàn vẹn và xác thực bản ghi (integrity/authenticity):** phát hiện sửa đổi, giả mạo các bản ghi được bảo vệ theo cơ chế của TLS.
- **Xác thực điểm cuối (authentication):** client kiểm chứng máy chủ theo chứng chỉ, tên miền và chuỗi tin cậy; xác thực client chỉ có khi có cơ chế bổ sung như mTLS.
- **Thiết lập khóa phiên:** các bên xác lập khóa đối xứng dùng cho phiên mà không gửi khóa phiên bí mật dưới dạng rõ trên mạng.

TLS là nền tảng cho **HTTPS**, nhiều kết nối tới cơ sở dữ liệu, email, API nội bộ và những giao thức khác. Bài thuộc chương **Mạng và Internet** của module **COMPUTER_SCIENCE_FUNDAMENTALS**, hướng tới xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp, rồi kết nối với hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế. Các ví dụ thực hành sử dụng **Python 3** và lệnh kiểm tra TLS; chúng chỉ là mẫu tham khảo, **không phải kết quả đã chạy**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt rõ **HTTP, HTTPS, TLS, TCP, QUIC và DNS** theo nhiệm vụ của từng tầng.
2. Nêu được mục tiêu và **giới hạn bảo vệ** của TLS trước nghe lén, sửa dữ liệu và giả mạo điểm cuối.
3. Giải thích vai trò của **mã hóa đối xứng, AEAD, khóa công khai/riêng, chữ ký số, ECDHE và HKDF** ở mức khái niệm.
4. Mô tả trình tự **TLS 1.3 full handshake** phổ biến và các thông điệp `ClientHello`, `ServerHello`, `Certificate`, `CertificateVerify`, `Finished`.
5. Hiểu thế nào là **chứng chỉ X.509**, danh tính trong **Subject Alternative Name (SAN)**, **CA**, **chain of trust** và **trust store**.
6. Phân biệt **xác thực chữ ký/chứng chỉ** với **khớp tên máy chủ**; nhận diện lỗi tên miền, hạn hiệu lực, CA và chain.
7. Giải thích **forward secrecy**, session resumption, **0-RTT** và nguy cơ **replay**.
8. Hiểu vai trò **SNI, ALPN, mTLS, HSTS**, và những gì TLS **không bảo vệ** như máy chủ đã bị xâm nhập hoặc logic nghiệp vụ sai.
9. Viết client Python sử dụng `ssl.create_default_context()` đúng cách, tránh vô hiệu hóa kiểm tra chứng chỉ.
10. Đọc dấu hiệu lỗi TLS và thực hiện quy trình chẩn đoán có hệ thống mà không bỏ qua xác thực để “chạy được”.
11. Áp dụng TLS trong kiến trúc reverse proxy, microservice và kết nối cơ sở dữ liệu, bảo vệ cả những đoạn kết nối bên trong.
12. Phân biệt điều TLS bảo đảm ở **tầng truyền tải** với authentication, authorization và bảo vệ dữ liệu **ở tầng ứng dụng**.

## 2. Bài toán an ninh: đường mạng không mặc định đáng tin

Một yêu cầu từ trình duyệt có thể đi qua router gia đình, điểm truy cập Wi-Fi, ISP, các mạng trung gian và thiết bị phân phối tải trước khi tới ứng dụng. Những thành phần trung gian không nhất thiết thuộc quyền kiểm soát của hai điểm cuối.

### 2.1. Ba kiểu rủi ro cơ bản

| Rủi ro | Ví dụ | TLS xử lý trong phạm vi nào? |
| --- | --- | --- |
| **Nghe lén thụ động** | Đọc token và bài nộp từ gói tin | Mã hóa nội dung bản ghi TLS |
| **Sửa dữ liệu trên đường** | Đổi giá trị điểm hoặc nội dung request | Xác thực và phát hiện chỉnh sửa bản ghi |
| **Giả mạo máy chủ / MITM** | Dẫn người dùng tới endpoint giả | Xác minh chứng chỉ, danh tính tên miền và transcript handshake |

**MITM (*man-in-the-middle*)** là bên trung gian chủ động xen vào giao tiếp. Để chống MITM, **mã hóa một mình là chưa đủ**: client còn phải xác nhận khóa và danh tính của máy chủ mà nó đang giao tiếp.

### 2.2. Không bảo vệ được mọi thứ

TLS không tự:

- Ngăn một máy chủ hợp lệ cố tình cung cấp nội dung độc hại.
- Chữa lỗi SQL injection, XSS, CSRF, phân quyền sai hoặc mật khẩu yếu.
- Mã hóa nội dung sau khi nó đã **được giải mã tại điểm kết thúc TLS**.
- Ẩn hoàn toàn địa chỉ IP đích, thời điểm/kích cỡ lưu lượng và mọi metadata mạng.
- Bảo đảm dữ liệu đã được ghi bền vững vào cơ sở dữ liệu.
- Chứng minh người dùng đang truy cập đúng *tổ chức về mặt pháp lý* chỉ từ biểu tượng khóa.

Nói cách khác, **TLS bảo vệ một kênh truyền theo hợp đồng mật mã**, còn ứng dụng cần thêm các lớp an ninh và kiểm soát dữ liệu khác.

### 2.3. Threat model

Trước khi lựa chọn biện pháp, hãy xác định:

1. **Tài sản cần bảo vệ:** mật khẩu, cookie phiên, bài nộp, API key, dữ liệu điểm.
2. **Đối thủ có quyền gì:** nghe lén mạng, sửa DNS, điều khiển proxy, truy cập thiết bị client hay đánh cắp khóa server?
3. **Ranh giới tin cậy:** trình duyệt, reverse proxy, service, DB, CA, hệ điều hành và kho khóa.
4. **Cam kết cần có:** bí mật nội dung, xác thực máy chủ, xác thực client, chống replay hay audit?

TLS 1.3 mạnh vẫn không bù được tình huống **private key và máy chủ đều bị chiếm quyền**, hoặc client đã bị cài phần mềm đánh cắp dữ liệu trước khi mã hóa.

## 3. TLS nằm ở đâu trong ngăn xếp mạng?

Với HTTPS qua TCP, cách hình dung đơn giản:

```text
┌──────────────────────────────────┐
│ HTTP: request, response, headers │
├──────────────────────────────────┤
│ TLS: handshake + protected data  │
├──────────────────────────────────┤
│ TCP: luồng byte tin cậy          │
├──────────────────────────────────┤
│ IP: chuyển gói, định tuyến       │
├──────────────────────────────────┤
│ Liên kết: Ethernet / Wi-Fi ...   │
└──────────────────────────────────┘
```

Trong HTTPS, phần HTTP được mã hóa trong **TLS application data**. TCP bên dưới chỉ chuyển các byte; nó không tự biết các byte đó là HTTP hay nội dung đã mã hóa.

### 3.1. HTTP khác HTTPS

- **HTTP** định nghĩa giao thức ứng dụng: method, URL path, header, status code và body.
- **HTTPS** dùng HTTP trên một kênh bảo vệ bằng TLS (hoặc cơ chế tích hợp TLS tương ứng như trong HTTP/3/QUIC).
- **TLS** không quyết định người dùng được phép xem điểm học viên nào; đây là việc của ứng dụng.

Port **443** là mặc định thông dụng của HTTPS nhưng **không phải điều kiện tạo nên TLS**. TLS cũng có thể chạy trên port khác, tùy giao thức và cấu hình.

### 3.2. TLS 1.3 và QUIC/HTTP/3

HTTP/3 chạy trên **QUIC**, vốn dùng **UDP ở tầng chuyển gói**, tích hợp handshake **TLS 1.3** vào cơ chế thiết lập khóa và xác thực của QUIC. Nó **không** đóng gói các TLS record y hệt HTTPS qua TCP.

Do đó câu “HTTPS luôn là TLS trên TCP” không còn đúng cho mọi phiên bản HTTP; cần phân biệt **HTTP/1.1 hoặc HTTP/2 qua TCP+TLS** với **HTTP/3 qua QUIC**.

### 3.3. Một kết nối có thể có nhiều đoạn TLS

```text
Browser --TLS A--> CDN/Reverse proxy --TLS B--> App server --TLS C--> DB
                          |
                          +-- nếu HTTP plaintext ở đoạn giữa:
                              dữ liệu không được TLS bảo vệ trên đoạn đó
```

TLS thường bảo vệ **giữa từng cặp endpoint nơi TLS được kết thúc**. Nếu CDN/proxy giải mã rồi mở một kết nối mới tới backend, dữ liệu ở proxy tồn tại ở dạng rõ trong bộ nhớ và quyền kiểm soát của proxy. Không nên gọi đó là mã hóa đầu cuối tuyệt đối từ trình duyệt tới DB.

## 4. Những thành phần mật mã cần hiểu trước

TLS kết hợp nhiều thành phần mật mã với **vai trò khác nhau**. Nhầm chúng dễ dẫn tới hiểu sai về chứng chỉ và cách thiết lập khóa.

| Thành phần | Công dụng chính | Ví dụ khái niệm |
| --- | --- | --- |
| **Mã hóa đối xứng** | Dùng khóa bí mật chung để mã hóa dữ liệu hiệu quả | AES |
| **AEAD** | Mã hóa kèm kiểm tra tính toàn vẹn/xác thực bản ghi | AES-GCM, ChaCha20-Poly1305 |
| **Mật mã bất đối xứng** | Cặp khóa công khai/riêng với các phép toán đặc thù | RSA, khóa đường cong elliptic |
| **Chữ ký số** | Chứng minh dữ liệu được ký bởi khóa riêng phù hợp | RSA-PSS, ECDSA, EdDSA tùy hỗ trợ |
| **Trao đổi khóa ECDHE** | Thỏa thuận bí mật chung từ khóa tạm thời | X25519 hoặc nhóm elliptic phù hợp |
| **KDF/HKDF** | Dẫn xuất các khóa cụ thể từ shared secret và transcript | HKDF trong key schedule TLS 1.3 |
| **Hash mật mã** | Tạo bản tóm tắt chống va chạm theo giả định thuật toán | SHA-256, SHA-384 |

### 4.1. Tại sao dùng mã hóa đối xứng cho dữ liệu?

Sau handshake, hai bên có thể mã hóa các bản ghi bằng **khóa đối xứng phiên**, vốn phù hợp cho lượng dữ liệu lớn. Chứng chỉ của máy chủ **không phải khóa trực tiếp dùng mã hóa từng byte HTTP response**.

Trong TLS 1.3, các cipher suite thường chọn **AEAD và hash**; cơ chế trao đổi khóa và thuật toán chữ ký được thương lượng bằng các tham số/extension riêng, chứ không ghép tất cả thành cùng tên cipher suite kiểu TLS cũ.

### 4.2. AEAD bảo vệ cả nội dung và tính toàn vẹn

**Authenticated Encryption with Associated Data (AEAD)** vừa mã hóa nội dung vừa tạo **authentication tag**. Bên nhận xác minh tag trước khi tin dữ liệu. Một bit ciphertext bị sửa theo đường đi có xác suất rất cao làm kiểm tra thất bại theo mức bảo mật của thuật toán.

AEAD còn có thể xác thực **associated data** không được mã hóa nhưng phải giữ nguyên; cách TLS dựng nonce, số thứ tự bản ghi và associated data do đặc tả TLS quy định. **Không tự chế cách dùng nonce** khi triển khai giao thức.

### 4.3. Khóa công khai và riêng không thể hoán đổi vai trò tùy tiện

Máy chủ sở hữu một **private key** cho danh tính chứng chỉ; certificate công bố **public key**. Client kiểm chứng máy chủ có quyền dùng private key phù hợp thông qua **chữ ký trên handshake transcript** theo giao thức.

Private key phải được bảo vệ và không bao giờ xuất hiện trong response hay bản thân file chứng chỉ công khai. Việc công khai certificate là bình thường.

### 4.4. ECDHE dùng để tạo shared secret

Trong một full TLS 1.3 handshake thông dụng, client và server trao đổi **khóa công khai ECDHE tạm thời**. Mỗi bên giữ phần bí mật riêng, thực hiện phép toán để thu được shared secret tương ứng. Kẻ nghe lén các khóa công khai không thể dễ dàng suy ra secret nếu giả định mật mã được bảo đảm.

**Không gửi “khóa phiên chung” dưới dạng plaintext.** Khóa thực dùng bảo vệ bản ghi được **dẫn xuất** từ những secret và transcript qua key schedule.

### 4.5. Chữ ký và ECDHE làm hai việc khác nhau

- **Chữ ký của server:** chứng minh sự hiện diện của private key danh tính đã được tin cậy.
- **Trao đổi khóa ECDHE:** giúp tạo bí mật chung dùng bảo vệ phiên và hỗ trợ forward secrecy.

Một chữ ký hợp lệ từ một **chứng chỉ không được tin cậy hoặc sai hostname** vẫn không đủ để xác thực server mà client định kết nối.

## 5. TLS 1.2 và TLS 1.3: cần xác định phiên bản

Tên “TLS” bao gồm các phiên bản có thiết kế handshake khác nhau. Với hệ thống mới, **TLS 1.3** là lựa chọn hiện đại khi cả hai đầu hỗ trợ; TLS 1.2 vẫn được nhiều hệ thống sử dụng với cấu hình an toàn phù hợp. Các phiên bản SSL cũ, TLS 1.0 và TLS 1.1 không nên được chọn cho hệ thống web mới.

### 5.1. Khác biệt khái quát

| Đặc điểm | TLS 1.2 | TLS 1.3 |
| --- | --- | --- |
| Full handshake phổ biến | Thường có nhiều lượt trao đổi hơn | Full handshake thường thiết lập bảo vệ trong ~1 RTT |
| Bộ thuật toán | Có nhiều kiểu trao đổi khóa/cipher suite lịch sử | Tập thuật toán gọn hơn, AEAD hiện đại |
| Static RSA key transport | Có trong một số cấu hình TLS 1.2 lịch sử; không nên dùng | Không có kiểu trao khóa static RSA đó |
| Forward secrecy | Phụ thuộc trao đổi khóa được chọn | Full handshake ECDHE thông dụng có forward secrecy |
| Chứng chỉ server | Truyền trước khi hoàn tất bảo vệ handshake theo dạng TLS 1.2 điển hình | Certificate được gửi trong **handshake đã mã hóa** sau ServerHello |
| Resumption | Session ID/ticket và biến thể theo giao thức | PSK/ticket và key schedule TLS 1.3 |
| 0-RTT application data | Không theo cùng cơ chế TLS 1.3 | Có thể hỗ trợ khi PSK và chính sách cho phép; có replay risk |

### 5.2. Không trộn thông điệp từ hai phiên bản

Ví dụ **`ServerKeyExchange`** là một tên thông điệp của các luồng handshake TLS 1.2 nhất định; **TLS 1.3** tổ chức key share vào `ClientHello`/`ServerHello` và có transcript/key schedule khác. Không nên mô tả TLS 1.3 bằng cách chép nguyên trình tự TLS 1.2 rồi thay số phiên bản.

### 5.3. Chuyện gì khi hai đầu hỗ trợ khác nhau?

Client gửi khả năng phiên bản/thuật toán và server lựa chọn phương án phù hợp theo giao thức và chính sách. Nếu **không có tổ hợp tương thích và được phép**, handshake thất bại; việc “bật mọi phiên bản cũ” để tránh lỗi có thể làm giảm bảo mật.

## 6. Bắt tay TLS 1.3: nhìn toàn cảnh

Một full handshake TLS 1.3 **không dùng PSK, không có client authentication và không cần HelloRetryRequest** có thể được mô tả như sau:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: ClientHello: phiên bản, thuật toán, key_share, SNI, ALPN ...
    S-->>C: ServerHello: lựa chọn, key_share
    Note over C,S: Hai bên dẫn xuất handshake traffic secrets
    S-->>C: {EncryptedExtensions}
    S-->>C: {Certificate: chain}
    S-->>C: {CertificateVerify: signature}
    S-->>C: {Finished}
    Note over C: Kiểm chứng chain, tên, chữ ký, Finished
    C->>S: {Finished}
    Note over C,S: Hoàn tất xác thực/kỹ thuật khóa theo trình tự
    C->>S: [Encrypted Application Data]
    S-->>C: [Encrypted Application Data]
```

Trong sơ đồ, dấu **`{...}`** diễn đạt các thông điệp handshake được bảo vệ sau `ServerHello`; dấu **`[...]`** diễn đạt dữ liệu ứng dụng được mã hóa/xác thực. Đây là mô hình giáo khoa: key schedule thực tế có nhiều loại secret, và khả năng một phía gửi dữ liệu phụ thuộc **trạng thái handshake và API**.

### 6.1. “1-RTT” nghĩa là gì?

Trong mô hình mạng, **round-trip time (RTT)** là khoảng trao đổi đi-về. Full TLS 1.3 handshake có thể thiết lập kết nối sau khoảng một RTT ở tầng TLS khi không có lần thử lại đặc biệt. Nhưng **TCP connection establishment**, DNS, HTTP, proxy, packet loss và thời gian xử lý server có thể làm tổng thời gian của lần truy cập HTTPS lớn hơn nhiều.

Không kết luận trang web phản hồi sau đúng một RTT chỉ vì dùng TLS 1.3.

### 6.2. HelloRetryRequest

Nếu client chưa đưa `key_share` phù hợp lựa chọn của server trong một số trường hợp, server có thể dùng **`HelloRetryRequest`** theo giao thức để yêu cầu ClientHello khác. Luồng handshake và latency khi đó khác ví dụ đơn giản.

### 6.3. Kết nối được mã hóa chưa đồng nghĩa hostname đã đúng

Sau `ServerHello`, hai phía có thể dẫn xuất khóa handshake, nhưng client vẫn phải **kiểm tra chứng chỉ và danh tính** trước khi chấp nhận server làm điểm cuối đáng tin cậy. **Khóa dùng được** khác với **khóa thuộc đúng bên mong muốn**.

## 7. `ClientHello`: client đề xuất khả năng

Client bắt đầu handshake bằng `ClientHello` với các trường/extension theo phiên bản:

- Random và những dữ liệu handshake cần thiết.
- Danh sách cipher suite được hỗ trợ.
- `supported_versions`, trong đó có TLS 1.3 nếu hỗ trợ.
- `supported_groups` và `key_share` dùng cho trao đổi khóa.
- **SNI** (*Server Name Indication*) khi thích hợp.
- **ALPN** (*Application-Layer Protocol Negotiation*) cho giao thức ứng dụng như HTTP/2.
- Các extension khác, ví dụ cơ chế PSK/resumption nếu được sử dụng.

### 7.1. Tại sao cần key share?

Client gửi một giá trị công khai của trao đổi khóa tạm thời để server có thể phối hợp tạo shared secret mà **không biết trước bí mật riêng của client**.

### 7.2. Tại sao cần SNI?

Một IP có thể phục vụ nhiều hostname. SNI giúp server hoặc reverse proxy chọn **chứng chỉ/cấu hình virtual host** phù hợp, ví dụ `learn.example.com` và `api.example.com` cùng một địa chỉ IP.

**SNI là gợi ý để server lựa chọn cấu hình, không thay thế kiểm tra hostname.** Client vẫn phải xác minh certificate trả về khớp với hostname định truy cập.

### 7.3. SNI có luôn được mã hóa không?

Trong TLS truyền thống, tên máy chủ trong SNI của `ClientHello` thường có thể bị quan sát trên đường mạng. **Encrypted ClientHello (ECH)** là cơ chế hiện đại giúp bảo vệ thêm phần thông tin ClientHello, bao gồm tên riêng được che, trong những triển khai có hỗ trợ và cấu hình phù hợp.

**Không được khẳng định mọi TLS 1.3 mặc định đã ẩn SNI.** Ngay cả khi có ECH, metadata khác như địa chỉ IP, timing và traffic patterns vẫn có thể bị quan sát.

## 8. `ServerHello` và dẫn xuất khóa handshake

Server chọn tham số phù hợp, gửi `ServerHello` kèm key share của mình trong trường hợp ECDHE phổ biến. Hai phía dùng bí mật riêng của mình và thông tin công khai của phía kia để tạo **shared secret**.

### 8.1. Khóa traffic không gửi trên dây

Thay vì gửi `server_write_key` hay `client_write_key` trực tiếp, TLS 1.3 sử dụng **HKDF-based key schedule** để dẫn xuất nhiều secret/khóa từ những nguồn đầu vào của handshake.

Sơ đồ trực giác:

```text
Client ephemeral secret + server public share
Server ephemeral secret + client public share
                 |
            Shared secret
                 |
  HKDF / transcript context / key schedule
                 |
        Handshake traffic secrets
                 |
          Application traffic secrets
                 |
     Khóa và IV theo từng hướng truyền
```

Sơ đồ là **đơn giản hóa**: TLS 1.3 còn có early secret, handshake secret, master secret, các nhãn HKDF và transcript hashes theo đặc tả. Cũng có thể có PSK, hoặc chế độ trao đổi khóa khác theo những extension/cấu hình phù hợp.

### 8.2. Vì sao cần transcript hash?

TLS ràng buộc quá trình xác thực và dẫn xuất khóa với **chuỗi thông điệp handshake** mà hai bên đã thấy. Nếu kẻ tấn công sửa các tham số quan trọng trên đường đi, bước kiểm tra transcript và chữ ký/Finished có thể phát hiện sự không nhất quán theo cơ chế bảo mật.

**Không phải chỉ cần dùng cùng phép toán ECDHE là chống được mọi MITM.** Xác thực bằng certificate và kiểm tra transcript là phần thiết yếu để gắn khóa với đúng server.

## 9. `EncryptedExtensions`, certificate và xác thực server

Sau `ServerHello`, server gửi các thông điệp handshake đã mã hóa theo khóa handshake trong full TLS 1.3 thông dụng.

### 9.1. `EncryptedExtensions`

Thông điệp này chứa một số thông số mở rộng được thương lượng sau `ServerHello`. Ví dụ **ALPN selection** có thể nằm ở đây, giúp hai bên nhất trí giao thức ứng dụng sẽ dùng trong kết nối TLS.

### 9.2. `Certificate`

Server gửi thông tin chứng chỉ (thường là certificate của chính nó và các **intermediate certificates** cần thiết). Chứng chỉ chứa **public key danh tính** và những thuộc tính được CA/chủ thể chứng thực theo cơ chế X.509.

Không phải server phải gửi mọi root CA: **root** thường đã có trong trust store của client. Chuỗi có thể được xây từ chứng chỉ server gửi cộng chứng chỉ client đã biết hoặc tải theo chính sách, nên không thể mặc định mọi client sẽ tự động tìm được intermediate còn thiếu.

### 9.3. `CertificateVerify`

Server ký thông tin handshake theo định dạng giao thức bằng **private key tương ứng với chứng chỉ**. Client xác minh chữ ký qua public key của certificate đã nhận.

Việc này chứng minh server có khả năng sử dụng private key phù hợp **trong handshake hiện tại**, nhưng không thay thế yêu cầu **certificate chain hợp lệ và hostname đúng**.

### 9.4. `Finished`

Thông điệp `Finished` cung cấp kiểm tra mật mã đối với transcript handshake dưới khóa được dẫn xuất thích hợp, giúp phát hiện thay đổi hoặc sự không nhất quán của quá trình bắt tay.

Client cũng gửi `Finished` sau khi xử lý các bước cần thiết. **Các bên phải hoàn thành những bước xác minh bắt buộc trước khi tin kết nối để gửi dữ liệu nhạy cảm.**

## 10. Từ khóa handshake sang application data

Sau những bước xác thực và dẫn xuất khóa theo state machine của TLS 1.3, các bên trao đổi **application data** được bảo vệ bằng **application traffic keys**, phân biệt với handshake traffic keys.

### 10.1. Khóa theo từng hướng

TLS dẫn xuất material riêng cho luồng **client → server** và **server → client**. Việc dùng khóa/IV theo hướng và trình tự bản ghi giúp bảo vệ thông điệp theo cơ chế AEAD; cách xây nonce và quản lý số thứ tự do thư viện TLS thực hiện.

### 10.2. Record là gì?

**TLS record layer** chia dữ liệu thành các bản ghi được bảo vệ. Ranh giới record TLS **không nhất thiết trùng** ranh giới lệnh `send` của ứng dụng hoặc ranh giới HTTP message.

Một `recv(4096)` ở API socket bảo vệ TLS vẫn có thể nhận **ít dữ liệu hơn mong đợi**. Ứng dụng phải đọc theo đúng giao thức framing (Content-Length, chunked framing, HTTP/2 frames v.v.) thay vì suy “mỗi lần đọc là một thông điệp hoàn chỉnh”.

### 10.3. Không tự viết lại TLS crypto

Thư viện TLS đã xử lý trạng thái handshake, key schedule, số thứ tự record, nonce, authentication tag, phát hiện lỗi và tương thích phiên bản. Tự ghép các hàm AES, ECDHE và chữ ký để tạo “TLS rút gọn” là nguy cơ lớn vì rất dễ sai **xác thực danh tính, replay, nonce và thông điệp lỗi**.

## 11. Chứng chỉ X.509 là gì?

**Chứng chỉ số** trong TLS dựa trên định dạng X.509 là một cấu trúc dữ liệu được ký số, dùng để liên kết **khóa công khai** với **danh tính và những thuộc tính được chứng thực** theo một chính sách tin cậy.

Nó không phải:

- Một mật khẩu bí mật mà client cần giữ kín.
- Khóa riêng của server.
- Bằng chứng chắc chắn ứng dụng không bị xâm nhập.
- Giấy phép tự động cho mọi URL hoặc mọi mục đích sử dụng.

### 11.1. Các trường thường gặp

| Trường hoặc extension | Vai trò |
| --- | --- |
| **Subject** | Thông tin chủ thể của certificate |
| **Issuer** | Tên chủ thể phát hành/ký certificate |
| **Subject Public Key Info** | Khóa công khai và thông tin thuật toán |
| **Serial Number** | Số định danh certificate trong phạm vi CA phát hành |
| **Not Before / Not After** | Khoảng hiệu lực được ghi trong certificate |
| **Subject Alternative Name (SAN)** | Danh tính được phép, thường là DNS names hoặc IP addresses |
| **Key Usage** | Những cách dùng khóa được phép theo extension |
| **Extended Key Usage (EKU)** | Mục đích mở rộng, ví dụ server authentication |
| **Basic Constraints** | Certificate có được dùng như CA hay không, và giới hạn đường CA |
| **Authority/Subject Key Identifier** | Gợi ý liên kết khóa, hỗ trợ xây dựng chain |
| **Signature Algorithm / Signature** | Thuật toán và chữ ký của bên phát hành |

Tên và nghĩa chính xác do đặc tả/profile của X.509 và cách client kiểm chứng quy định. Không phải mọi trường đều bắt buộc có trong mọi certificate hoặc được mọi ứng dụng sử dụng giống nhau.

### 11.2. Chứng chỉ máy chủ và khóa riêng

```text
certificate.pem (public):
  SAN=learn.example.com
  Public key = K_pub
  Issuer, validity, extensions
  CA signature

private-key.pem (secret):
  Private key = K_priv
  Chỉ người/chương trình có thẩm quyền được dùng
```

Tên tệp ở đây chỉ minh họa. Một hệ thống có thể dùng PEM, DER, PKCS#12, keystore hoặc HSM. **Không đưa private key vào kho mã nguồn công khai, log, ticket hỗ trợ hoặc tài liệu học tập.**

### 11.3. Chứng chỉ khác certificate request

**CSR (*Certificate Signing Request*)** là yêu cầu chứa public key và những thuộc tính cần chứng thực, kèm cơ chế chứng minh kiểm soát khóa. CSR **không tự là certificate được một CA tin cậy cấp**.

Khi phát hành, CA có thể xác minh quyền kiểm soát tên miền và áp chính sách trước khi ký certificate. Certificate có hạn sử dụng và cần được cấp/đổi theo quy trình vận hành.

## 12. SAN, hostname và cách xác thực đích cần kết nối

Giả sử client mở `https://learn.example.com`. **Danh tính mà client muốn xác minh** thông thường là `learn.example.com`, không chỉ là địa chỉ IP vừa được DNS trả về hoặc tên của server trong một log.

### 12.1. SAN là nguồn danh tính tên miền quan trọng

Ví dụ certificate có:

```text
Subject Alternative Name:
    DNS: learn.example.com
    DNS: api.example.com
```

Client kết nối tới `learn.example.com` có thể khớp SAN phù hợp; kết nối tới `grades.example.com` **không được tự coi là hợp lệ** nếu tên đó không thuộc danh sách hoặc mẫu SAN hợp lệ.

**Common Name (CN) trong Subject không phải thay thế chung đáng tin cậy cho SAN** trong kiểm chứng hostname HTTPS hiện đại. Hãy phát hành certificate có SAN đúng, thay vì trông chờ cơ chế fallback của client cũ.

### 12.2. Wildcard không khớp vô hạn cấp tên miền

Một mẫu:

```text
DNS: *.example.com
```

thường có thể khớp `api.example.com` và `learn.example.com` theo quy tắc kiểm chứng hostname tương ứng, nhưng **không có nghĩa** khớp `example.com` hoặc `a.b.example.com`. Những trường hợp wildcard còn có ràng buộc đối với vị trí wildcard và IDN theo thư viện/profile áp dụng.

Không tự xây bộ so tên miền bằng cách kiểm tra `hostname.endswith("example.com")`. Biểu thức đó có thể chấp nhận `attackerexample.com` hoặc tên nguy hiểm khác.

### 12.3. Truy cập bằng IP

Nếu ứng dụng truy cập trực tiếp `https://192.0.2.10`, danh tính đích có thể là **địa chỉ IP**. Certificate cần có SAN kiểu **IP address** phù hợp theo quy tắc client; một SAN kiểu DNS cho `server.example.com` không tự khớp địa chỉ IP đó.

Địa chỉ `192.0.2.10` thuộc khối tài liệu minh họa, không phải đích mạng để thử kết nối thực. Có thể chọn truy cập bằng hostname hợp lệ thay vì IP khi thiết kế dịch vụ.

### 12.4. IDN và chuẩn hóa tên

Tên miền quốc tế hóa có thể có dạng Unicode hiển thị và biểu diễn ASCII tương ứng (IDNA). Trình duyệt/thư viện TLS xử lý chuẩn hóa và so khớp theo chính sách. **Không tự thay thế chuẩn hostname validation bằng so chuỗi Unicode tự viết**, đặc biệt với tên gần giống nhau về hình dạng (*homograph*).

## 13. CA, intermediate và chuỗi tin cậy

**Certificate Authority (CA)** là thực thể có quyền phát hành/ký certificate theo một chính sách. Trong hệ PKI thường gặp, certificate server không đứng độc lập mà có **certificate chain** dẫn tới một **trust anchor** mà client đã chấp nhận.

```mermaid
flowchart TB
    ROOT["Root CA: trust anchor trong client store"]
    INT["Intermediate CA: được Root hoặc CA cao hơn ký"]
    LEAF["Leaf certificate: learn.example.com"]
    ROOT -->|Chứng thực khả năng phát hành| INT
    INT -->|Ký leaf| LEAF
    LEAF --> APP["Kênh TLS của dịch vụ"]
```

Sơ đồ là chuỗi đơn giản; PKI thực có thể có cross-signing, nhiều đường xây chain và chính sách tin cậy khác nhau. **Một self-signed root chỉ đáng tin nếu client thực sự tin trust anchor đó**.

### 13.1. Root CA

Root certificate thường tự ký và được **cấu hình là trust anchor** trong hệ điều hành, trình duyệt hoặc ứng dụng. Tính tin cậy của root **đến từ chính sách tin cậy của client**, không phải vì chữ ký tự ký có phép màu.

Một certificate tự ký của kẻ tấn công vẫn có thể có chữ ký toán học hoàn toàn hợp lệ nhưng **không** đáng tin trên máy client.

### 13.2. Intermediate CA

Nhiều hệ thống không dùng trực tiếp root key để ký mọi leaf certificate; thay vào đó có **intermediate CA** được root hoặc CA khác ký. Intermediate thường cần có các extension CA phù hợp như `CA:TRUE`, key usage cho ký certificate và những ràng buộc đường chain.

### 13.3. Leaf certificate

Certificate máy chủ (*end-entity/leaf*) thường gắn public key với hostname. Trong web PKI, nó phải đáp ứng các điều kiện về **SAN, hiệu lực, mục đích sử dụng và chuỗi hợp lệ**.

Không nên đem một certificate CA với quyền cấp phát quá rộng gắn làm certificate phục vụ web chỉ vì “cũng có public key”.

### 13.4. Tại sao server thường gửi intermediate?

Client có root trust anchor nhưng có thể **không lưu mọi intermediate**. Server gửi intermediate cần thiết giúp client xây chain. Nếu thiếu intermediate, một số client có thể thất bại dù leaf và root có vẻ bình thường.

Một số hệ có thể tải intermediate qua URI hoặc cache, nhưng **không thể dựa vào khả năng đó cho mọi client**.

## 14. Kiểm chứng certificate là một chuỗi bước, không phải một phép so chữ ký

Một client được cấu hình an toàn thông thường cần:

1. Xác định **hostname/danh tính đích** mà chương trình muốn liên lạc.
2. Nhận certificate và chứng chỉ trung gian khi có.
3. Xây **đường chứng thực hợp lệ tới trust anchor** được cấu hình.
4. Kiểm tra **chữ ký, basic constraints, key usage/EKU**, chính sách và những ràng buộc đường chain theo profile.
5. Kiểm tra **thời hạn hiệu lực** tại thời điểm và chính sách tương ứng.
6. Kiểm tra **SAN khớp danh tính đích**, với quy tắc hostname/IP chuẩn.
7. Thực hiện kiểm tra **revocation/CT** nếu client và môi trường yêu cầu; cách xử lý khác nhau theo stack.
8. Xác minh các thông điệp handshake gắn public key với private key và transcript, rồi mới dùng kết nối như điểm cuối được tin cậy.

**Không tự cài lại certificate path validation trong mã ứng dụng** chỉ bằng so `issuer == subject`, so một chuỗi PEM hoặc “xác nhận signature là đủ”. Hãy dùng thư viện TLS/X.509 đáng tin cậy cùng chính sách được kiểm chứng.

### 14.1. Đúng chữ ký nhưng sai hostname

Một server có certificate hợp lệ cho `api.example.com`, còn client đang cần `learn.example.com`. **CA signature hợp lệ chưa đủ**: client phải từ chối nếu certificate không có SAN phù hợp với `learn.example.com`.

### 14.2. Đúng hostname nhưng CA không đáng tin

Một kẻ tấn công có thể tự tạo certificate chứa SAN `learn.example.com` và tự ký. Tên đúng **chưa đủ**; client phải tìm được đường tin cậy tới trust anchor được phép. Không được “sửa” lỗi bằng cách tắt verify.

### 14.3. Certificate hết hạn

Ngay cả khi tên và chữ ký đúng, certificate ngoài khoảng hiệu lực có thể bị từ chối. Cần xem thời gian hệ thống của client, hạn certificate, cách triển khai và điều kiện phát hành/gia hạn.

**Không chỉnh lùi đồng hồ hệ thống để dùng certificate hết hạn**, vì có thể gây rối loạn những kiểm tra thời gian khác.

### 14.4. Thuật toán và cấu hình

Certificate còn có yêu cầu về thuật toán/chỉ số an ninh theo chính sách của client và phiên bản TLS. Một certificate dùng thuật toán đã bị cấm hoặc cấu hình server không có thuật toán giao tiếp tương thích có thể thất bại dù tên đúng.

## 15. Trust store: tại sao hai thiết bị có thể quyết định khác nhau?

**Trust store** là tập trust anchor và chính sách mà client sử dụng để xác minh certificate chain. Nó có thể do:

- Hệ điều hành quản lý.
- Trình duyệt có bộ tin cậy riêng hoặc phối hợp với hệ điều hành.
- Runtime/ứng dụng đóng gói CA bundle riêng.
- Tổ chức cấp thêm internal CA theo chính sách.

### 15.1. Một server, hai kết quả

Giả sử certificate của máy chủ được ký bởi **CA nội bộ của doanh nghiệp**:

- Laptop doanh nghiệp đã cài internal root CA → có thể xây chain tin cậy.
- Máy cá nhân không tin root nội bộ → xác minh thất bại.

Đây không nhất thiết là lỗi kỹ thuật TLS ở server; có thể là **mô hình tin cậy khác nhau**. Để khắc phục, cần triển khai trust anchor bằng quy trình có kiểm soát hoặc dùng CA phù hợp với đối tượng client, **không tắt certificate validation**.

### 15.2. Root CA trong máy là một quyết định bảo mật

Thêm một root CA vào trust store có thể trao cho thực thể đó khả năng phát hành certificate mà client tin cho những tên và mục đích tương ứng theo chính sách. Đây là thao tác **nhạy cảm**, cần phân phối qua quản trị cấu hình và giới hạn phạm vi tin cậy khi có thể.

### 15.3. Trust store lỗi thời

Thiết bị không cập nhật có thể không biết root mới, vẫn tin root đã bị loại khỏi chương trình tin cậy hoặc thiếu những chính sách xác thực hiện đại. Vì vậy **cập nhật CA bundle/runtime/OS** có thể quan trọng khi khắc phục lỗi, nhưng cần làm đúng quy trình thay vì chấp nhận mọi certificate.

## 16. Certificate tự ký và CA riêng: sử dụng đúng phạm vi

**Self-signed certificate** là certificate tự ký bằng khóa riêng của chính nó. Điều này **không tự nghĩa “không mã hóa”**: TLS vẫn có thể tạo kênh mã hóa. Vấn đề là **client có lý do xác thực danh tính đó không**.

### 16.1. Phòng thí nghiệm nội bộ

Trong môi trường thử nghiệm, có thể tạo một certificate tự ký và **cấu hình client tin trực tiếp certificate/CA được biết trước**. Khi ấy việc xác thực có thể đúng theo mô hình tin cậy hẹp đó, miễn danh tính và điều kiện khác đều được kiểm tra.

Không nên gửi người dùng đại trà hướng dẫn “bỏ qua cảnh báo chứng chỉ” như một giải pháp triển khai sản phẩm.

### 16.2. Private PKI cho mạng nội bộ

Tổ chức có thể vận hành **private CA** để cấp certificate cho những hostname nội bộ, máy chủ DB hoặc service mTLS. Cần chính sách:

- Ai được yêu cầu certificate cho tên nào.
- Bảo vệ khóa root/intermediate.
- Phát hành, gia hạn, thu hồi và audit.
- Phân phối trust anchor tới đúng client.
- Tách mục đích sử dụng giữa serverAuth và clientAuth khi cần.

### 16.3. Self-signed khác certificate public CA phát hành

Certificate public CA được phát hành theo quy trình xác minh và root policy được nhiều client phổ thông tin cậy. Điều đó giúp tương tác rộng, nhưng **không bảo đảm ứng dụng an toàn về nghiệp vụ**. Certificate riêng phù hợp với internal trust domain nhưng không tự được mọi trình duyệt trên Internet chấp nhận.

## 17. Thu hồi chứng chỉ: CRL, OCSP và giới hạn thực tế

Một certificate có thể vẫn còn hạn nhưng **không còn nên được tin** vì khóa riêng bị lộ, tên miền đổi chủ hoặc lý do vận hành khác. PKI có cơ chế biểu diễn **revocation**.

### 17.1. CRL

**Certificate Revocation List (CRL)** là danh sách certificate bị thu hồi do CA ký, thường dựa vào số serial và các thuộc tính. Client có thể cần tải hoặc dùng thông tin CRL đã cache theo chính sách.

### 17.2. OCSP

**Online Certificate Status Protocol (OCSP)** cho phép hỏi trạng thái certificate; **OCSP stapling** có thể để server gửi chứng cứ trạng thái được ký trong handshake theo khả năng giao thức/stack.

### 17.3. Không giả định mọi client kiểm tra revocation theo cùng cách

Chính sách và triển khai khác nhau:

- Có client dùng CRL/OCSP, có client dùng cơ chế hoặc danh sách khác.
- Có client **soft-fail** khi không truy vấn trạng thái được.
- Có client hoặc môi trường không kiểm tra online trong mọi kết nối.
- TLS 1.3 và các tầng chứng chỉ/trình duyệt có thể dùng cách phân phối dữ liệu trạng thái khác.

Vì vậy “certificate chưa hết hạn” không bảo đảm nó **chưa bị thu hồi**, nhưng cũng không thể khẳng định **mọi client chắc chắn từ chối ngay certificate bị thu hồi** trong mọi tình huống mạng.

### 17.4. Khi private key bị lộ

Chỉ thu hồi certificate **không đủ** nếu ứng dụng hoặc client không dùng chính sách kiểm tra thu hồi đáng tin cậy. Quy trình cần bao gồm:

1. Cô lập và điều tra phạm vi sự cố.
2. Tạo **khóa riêng mới**, không dùng lại khóa bị lộ.
3. Phát hành certificate mới và triển khai.
4. Thu hồi certificate cũ khi phù hợp.
5. Thu hồi những phiên/token hoặc credential khác có thể đã bị ảnh hưởng.
6. Kiểm tra log, certificate deployment và client trust policy.

## 18. Certificate Transparency (CT)

**Certificate Transparency** là một hệ thống nhật ký có thể kiểm toán việc phát hành certificate công khai, giúp người sở hữu tên miền và cộng đồng phát hiện những certificate được phát hành ngoài mong đợi.

### 18.1. CT cung cấp điều gì?

Nhật ký CT lưu các cam kết/bằng chứng về việc certificate đã được đưa vào log theo cấu trúc có thể kiểm toán. Một số chương trình tin cậy/trình duyệt yêu cầu **bằng chứng CT** thích hợp cho certificate public TLS.

CT **không** thay thế việc kiểm tra chữ ký, SAN, chain hoặc quyền truy cập. Một certificate xuất hiện trong CT log **không tự chứng minh** website thực sự đáng tin hoặc không có hành vi lừa đảo.

### 18.2. CT và CA phát hành sai

Giả sử CA phát hành certificate cho tên không đúng chủ thể mong muốn. CT giúp tăng khả năng **phát hiện** khi giám sát nhật ký, nhưng không tự ngăn một client đã tin certificate chấp nhận kết nối trong mọi điều kiện. Cần kết hợp chính sách CA, kiểm tra chứng chỉ, giám sát và xử lý sự cố.

### 18.3. Chứng chỉ nội bộ

Private PKI nội bộ có thể dùng một mô hình transparency/audit riêng; **không mặc định certificate nội bộ sẽ xuất hiện trong CT công khai**.

## 19. Vòng đời certificate: phát hành, gia hạn và thay khóa

Certificate có thời hạn. Một hệ thống hoạt động tốt hôm nay có thể mất kết nối vào ngày certificate hết hạn nếu thiếu quy trình tự động hóa.

### 19.1. Chu trình cơ bản

```mermaid
flowchart LR
    K["Tạo cặp khóa phù hợp"] --> CSR["Tạo CSR / yêu cầu cấp"]
    CSR --> V["Xác minh quyền kiểm soát tên"]
    V --> ISSUE["CA phát hành certificate"]
    ISSUE --> DEPLOY["Triển khai chain và khóa đúng"]
    DEPLOY --> MON["Giám sát thời hạn/chứng chỉ đang phục vụ"]
    MON --> RENEW["Gia hạn/đổi khóa trước hạn"]
    RENEW --> DEPLOY
```

### 19.2. ACME

**Automated Certificate Management Environment (ACME)** là giao thức tự động hóa phát hành/quản lý certificate từ CA hỗ trợ. Nó có thể dùng các **challenge** để xác minh quyền kiểm soát tên miền theo phương thức được CA cho phép.

Không nên tự động gửi private key của server cho dịch vụ bên ngoài; luồng chuẩn thường sử dụng khóa riêng tại phía requester và chứng minh quyền kiểm soát theo giao thức.

### 19.3. Gia hạn không bằng thay file bất kỳ

Khi thay certificate, cần kiểm tra:

- Certificate mới khớp **private key** được cấu hình.
- SAN bao phủ đúng danh tính đang phục vụ.
- Intermediate chain hợp lệ và đúng thứ tự/định dạng theo server.
- Process thật đã **reload** hoặc nhận cấu hình mới, không chỉ có tệp mới trên đĩa.
- Load balancer/CDN/ingress và backend có thể dùng certificate **khác nhau**.
- Không còn instance cũ phục vụ certificate hết hạn.

### 19.4. Giám sát cả “certificate đang phục vụ”

Giám sát chỉ một file `server.crt` trên đĩa không chứng minh proxy đã nạp file đó. Cần có phép kiểm tra **qua endpoint và SNI thực tế**, theo từng host hoặc tuyến dịch vụ, đồng thời giám sát hạn, chain, hostname và các cảnh báo xác thực.

## 20. SNI và ALPN: một IP, nhiều hostname và nhiều giao thức

### 20.1. SNI để chọn virtual host

```text
IP công khai 203.0.113.10:443
   |
   +-- SNI learn.example.com -> certificate learn.example.com
   |
   +-- SNI api.example.com   -> certificate api.example.com
```

`203.0.113.10` là địa chỉ tài liệu, không phải endpoint được yêu cầu thử. Máy chủ cũng có thể dùng một certificate chứa nhiều SAN thay vì một certificate riêng cho từng tên.

### 20.2. SNI và Host/:authority là hai tầng

SNI nằm trong giao thức TLS; HTTP `Host` hoặc HTTP/2/3 `:authority` là thông tin định tuyến **ở tầng ứng dụng**. Một server/proxy cần xử lý sự không nhất quán giữa SNI và host header theo chính sách an toàn; không được đồng nhất hai trường.

### 20.3. ALPN chọn giao thức ứng dụng

ALPN cho phép thương lượng giao thức ứng dụng trên một kết nối, ví dụ các giá trị thông dụng:

- `http/1.1`
- `h2` cho HTTP/2 qua TLS.

HTTP/3 dùng cơ chế QUIC/TLS và ALPN tương ứng như `h3`; nó không “thêm HTTP/3 vào chính kết nối TLS/TCP h2” theo cách đơn giản.

ALPN **không xác thực danh tính**. Nó chỉ thương lượng giao thức mà hai phía dự kiến dùng sau khi thiết lập bảo vệ.

## 21. TLS resumption: kết nối lại mà không làm mọi thứ từ đầu

Một client có thể kết nối nhiều lần tới cùng dịch vụ. Thay vì full handshake độc lập cho từng lần, TLS có cơ chế **session resumption** để giảm chi phí latency/crypto.

### 21.1. PSK và session ticket

Trong TLS 1.3, server có thể gửi **session ticket** để client tái sử dụng thông tin thích hợp ở lần sau theo chính sách. Lần kết nối mới sử dụng **pre-shared key (PSK)** được thiết lập theo cơ chế resumption, thay vì nhất thiết phải lặp lại chứng chỉ và trao đổi khóa y hệt lần đầu.

Resumption vẫn đòi hỏi xử lý **trạng thái, tuổi thọ ticket, ràng buộc tham số và bảo mật kho khóa**. Ticket không phải “certificate mới” và không tự cho phép bỏ qua mọi điều kiện chính sách.

### 21.2. Resumption với ECDHE và PSK-only

TLS 1.3 có khả năng dùng PSK kết hợp **ECDHE** hoặc theo chế độ chỉ PSK khi được thương lượng và cho phép. Khả năng **forward secrecy của phiên được nối lại** phụ thuộc phương án và giả thiết bảo mật, nên không tuyên bố mọi dạng resumption đều có tính chất giống full ECDHE handshake.

### 21.3. Ticket keys là tài sản nhạy cảm

Nếu hệ thống dùng session tickets, cần quản lý **khóa và vòng đời ticket**, đặc biệt khi nhiều node chia sẻ khả năng resumption. Việc rò rỉ bí mật liên quan ticket có thể ảnh hưởng đến bảo mật các phiên, tùy cơ chế và loại dữ liệu.

## 22. 0-RTT early data: nhanh hơn nhưng có rủi ro replay

Trong một số lần resumption TLS 1.3, client có thể gửi **early application data (0-RTT)** trước khi full handshake mới hoàn tất. Đây là một tối ưu latency có **giới hạn bảo mật đặc thù**.

### 22.1. 0-RTT không giống dữ liệu ứng dụng sau full handshake

0-RTT có thể được mã hóa, nhưng **dữ liệu early có nguy cơ bị replay** theo mô hình tấn công của giao thức và không có cùng tính chất forward secrecy như application data sau một full ECDHE handshake. Server cũng có thể **từ chối early data**, buộc client gửi lại ở thời điểm phù hợp theo API/giao thức.

### 22.2. Replay nghĩa là gì?

Giả sử client gửi sớm:

```http
POST /api/submit
Idempotency-Key: request-123

{"lesson":"net-010","action":"award-point"}
```

Nếu cùng thông điệp bị xử lý hai lần, một thao tác kiểu “cộng 10 điểm” có thể cộng điểm trùng, dù nội dung vẫn **được mã hóa**.

**Mã hóa không tự là chống phát lại ở tầng nghiệp vụ.**

### 22.3. Cách giảm rủi ro

- Chỉ cho 0-RTT đối với những thao tác **an toàn trước replay** theo chính sách ứng dụng/giao thức.
- Cấu hình cơ chế anti-replay của TLS stack/server nếu hỗ trợ, hiểu giới hạn khi nhiều node và cache phân tán.
- Đối với thao tác có side effect, thường **tắt/không chấp nhận 0-RTT** hoặc yêu cầu cơ chế idempotency và chống replay đủ mạnh.
- Kiểm tra cách HTTP server/proxy truyền thông tin early data tới ứng dụng để không xử lý nhầm.

### 22.4. Đừng đồng nhất idempotent với “không cần nghĩ về replay”

Ngay cả một yêu cầu đọc cũng có thể tạo side effect gián tiếp như ghi log, đo quota hoặc kích hoạt hoạt động tốn chi phí. Phải đánh giá **hợp đồng thực tế** và replay risk, không chỉ nhìn HTTP method.

## 23. Forward secrecy: bảo vệ các phiên quá khứ trước rò khóa danh tính về sau

**Forward secrecy (FS)** là tính chất theo đó việc **lộ khóa dài hạn của danh tính** ở thời điểm sau không đủ để giải mã những phiên đã ghi lại trước đó trong mô hình bảo mật tương ứng, giả sử secret tạm thời đã được hủy và những giả định khác giữ đúng.

### 23.1. ECDHE và khóa tạm thời

```text
Ngày 1:
  Client A  <--- ECDHE ephemeral ---> Server
  Hai phía tạo traffic keys cho phiên ngày 1
  Kẻ nghe lén ghi lại ciphertext

Ngày 30:
  Khóa riêng của certificate server bị lộ

Nếu phiên ngày 1 dùng ECDHE phù hợp, ephemeral secret đã được
bảo vệ/hủy, thì chỉ có khóa certificate bị lộ không đủ
để tái tạo khóa giải mã ciphertext ngày 1.
```

### 23.2. FS không chống lại mọi loại lộ bí mật

Nếu kẻ tấn công đã chiếm máy chủ **trong lúc phiên hoạt động**, lấy được traffic secret, dữ liệu plaintext hoặc kho session/resumption secrets, FS **không** che giấu những dữ liệu đã bị lấy. Nếu phía client bị kiểm soát, dữ liệu có thể lộ trước hoặc sau TLS.

### 23.3. Static RSA và bài học lịch sử

Một số cấu hình TLS 1.2 cũ dùng cơ chế **RSA key transport** không có FS theo cùng cách: lộ private key server có thể tạo nguy cơ cho các phiên đã ghi trong điều kiện phù hợp. **TLS 1.3 loại bỏ static RSA key transport** và full ECDHE handshake hiện đại hướng tới FS.

Nên phân biệt **RSA chữ ký certificate** với **RSA key transport**: TLS 1.3 vẫn có thể dùng khóa RSA cho chữ ký phù hợp trong certificate authentication, dù không dùng RSA để trực tiếp chuyển premaster secret kiểu cũ.

## 24. Mutual TLS (mTLS): xác thực cả client

Trong HTTPS thông dụng, **client xác thực server**, còn người dùng đăng nhập qua tài khoản/token/cookie ở tầng ứng dụng. Với **mutual TLS (mTLS)**, server còn yêu cầu và xác minh **certificate phía client**.

### 24.1. Luồng khái quát

```mermaid
sequenceDiagram
    participant C as Client service
    participant S as Server service
    C->>S: ClientHello
    S-->>C: ServerHello, EncryptedExtensions
    S-->>C: CertificateRequest
    S-->>C: Certificate, CertificateVerify, Finished
    Note over C: Xác thực server
    C->>S: Client Certificate, CertificateVerify, Finished
    Note over S: Xác minh certificate client và chính sách
    C->>S: Application Data
    S-->>C: Application Data
```

Sơ đồ chỉ nêu **các bước khái niệm**; trong TLS 1.3 full handshake, `CertificateRequest` thông thường được gửi trong phần handshake được mã hóa **trước `Certificate` của server**, và client trả lời theo state machine sau flight phía server. Không dùng vị trí sơ đồ thay cho thứ tự gói chính xác trong đặc tả.

### 24.2. Khi nào dùng mTLS?

- Service-to-service nội bộ khi muốn xác thực danh tính workload.
- Client doanh nghiệp/thiết bị được cấp certificate bởi private CA.
- Môi trường cần ràng buộc danh tính máy/ứng dụng trước khi chấp nhận kết nối.

### 24.3. mTLS không tự hoàn tất phân quyền nghiệp vụ

Certificate client có thể chứng minh **service A** đang kết nối, nhưng API vẫn cần quyết định service A có được đọc điểm lớp B hay không. Nếu mTLS kết thúc ở reverse proxy, backend còn phải tin và kiểm tra **thông tin danh tính được chuyển tiếp qua kênh đáng tin**; không tin tùy tiện header do client tự gửi.

### 24.4. Vòng đời certificate client

Client certificate cũng cần phát hành, gia hạn, bảo vệ private key, thu hồi và xác minh chain/usage. Nếu một private key client bị lộ, phải xử lý **thu hồi quyền truy cập** chứ không chỉ đổi tên người dùng trong log.

## 25. TLS bảo vệ kết nối, ứng dụng vẫn phải bảo vệ phiên người dùng

Ví dụ người dùng mở trang nộp bài:

```text
Trình duyệt
  ├── TLS: xác thực hostname và bảo vệ byte trên kênh
  └── HTTP:
       Cookie phiên / Authorization header
       Kiểm tra CSRF, quyền học viên, input và transaction
              |
              v
Web server / reverse proxy / app
```

**Server certificate** giúp trình duyệt xác thực máy chủ theo hostname và hệ CA/trust của nó; certificate đó **không tự xác thực học viên**. Ứng dụng thường dùng mật khẩu/MFA và cookie/token để xác định người dùng.

### 25.1. Cookie cần thuộc tính bảo vệ riêng

Với session cookie quan trọng:

- **`Secure`:** browser chỉ gửi cookie qua những kết nối phù hợp cơ chế bảo mật theo chính sách.
- **`HttpOnly`:** ngăn JavaScript thông thường đọc giá trị cookie; không ngăn mọi hình thức XSS gây tác động.
- **`SameSite`:** một lớp giảm rủi ro gửi cookie trong một số request chéo site; không thay thế mọi bảo vệ CSRF.
- **Scope Domain/Path và thời hạn:** giới hạn nơi cookie được gửi/lưu theo hợp đồng trình duyệt.

Đặt thuộc tính cookie phải phù hợp kiến trúc domain, SSO và luồng đăng nhập; TLS **không** tự thêm các thuộc tính này.

### 25.2. XSS có thể vượt qua bảo vệ của TLS

Nếu một trang HTTPS chứa lỗi XSS, script độc hại có thể chạy **trong origin hợp lệ** và phát request với quyền của người dùng theo cơ chế browser, dù TLS bảo vệ mọi byte trên đường.

TLS chống nghe lén/sửa thông điệp **trên mạng**, không chứng minh mã JavaScript tại endpoint là an toàn.

### 25.3. DNS và TLS có nhiệm vụ khác

**DNS** ánh xạ hostname tới địa chỉ hoặc dữ liệu định tuyến cần thiết, nhưng địa chỉ IP trả về không tự là chứng minh danh tính TLS. Ngay cả khi kẻ tấn công thao túng DNS, client xác minh certificate đúng hostname có thể **phát hiện và chặn** một endpoint không có chứng chỉ hợp lệ tương ứng.

**DNSSEC** giúp xác thực dữ liệu DNS trong những tình huống hỗ trợ; nó không thay thế mặc định certificate validation của HTTPS. **CAA** là chính sách DNS hạn chế CA được phép phát hành theo cơ chế web PKI, không tự bảo đảm kết nối tới đúng host. **DANE/TLSA** có mô hình ràng buộc khác và cần client/giao thức hỗ trợ riêng.

## 26. HTTP Strict Transport Security (HSTS)

**HSTS** là cơ chế trong trình duyệt cho phép một origin HTTPS khai báo rằng browser nên truy cập qua HTTPS trong khoảng thời gian quy định, giúp hạn chế một số tình huống **downgrade sang HTTP**.

Ví dụ header:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

### 26.1. HSTS giải quyết bài toán nào?

Nếu người dùng gõ URL dạng `http://...`, kẻ tấn công có thể thử giữ kết nối ở HTTP để nghe lén hoặc đổi hướng. Khi browser đã có HSTS policy hợp lệ cho hostname đó, browser sẽ áp dụng quy tắc HTTPS theo chính sách.

### 26.2. First-visit problem

Nếu browser **chưa từng nhận HSTS qua HTTPS và hostname không có trong preload list**, lần truy cập HTTP đầu tiên vẫn có nguy cơ bị can thiệp. **HSTS preload** có thể giải quyết một phần vấn đề đó đối với các hostname được browser phân phối chính sách sẵn, nhưng cần đáp ứng điều kiện và vận hành cẩn thận.

### 26.3. Cảnh báo `includeSubDomains` và preload

Việc áp `includeSubDomains` yêu cầu các subdomain liên quan được cấu hình HTTPS hợp lệ. Thiết lập quá rộng rồi mất khả năng triển khai certificate cho một subdomain có thể khiến nó không truy cập được từ trình duyệt tuân thủ chính sách.

Không bật HSTS/preload cho một miền tổ chức khi chưa có **kế hoạch vòng đời certificate và khả năng hỗ trợ mọi subdomain liên quan**.

### 26.4. Redirect HTTP sang HTTPS

Một reverse proxy thường redirect HTTP sang HTTPS, nhưng **redirect đơn lẻ không bảo vệ nội dung request đầu tiên gửi bằng HTTP** trước mọi kiểu MITM. Với dữ liệu nhạy cảm, client nên dùng URL HTTPS ngay từ đầu và trình duyệt nên áp chính sách HSTS thích hợp.

## 27. Mixed content, HTTP resources và giới hạn toàn trang

Một trang HTTPS có thể cố tải một số resource qua HTTP. Trình duyệt hiện đại có chính sách **mixed content** để chặn hoặc nâng cấp những request nhất định, nhưng cách xử lý khác nhau theo loại resource và phiên bản browser.

### 27.1. Vì sao một ảnh HTTP cũng đáng quan tâm?

Những resource không được bảo vệ có thể bị đổi trên đường; tùy loại resource và cách nó được sử dụng, điều này ảnh hưởng tính toàn vẹn trang hoặc trải nghiệm người dùng. Script tải không an toàn đặc biệt nguy hiểm vì có thể thực thi trong bối cảnh trang.

### 27.2. Kiểm tra dependency ngoài domain

HTTPS của trang chính **không tự bảo đảm** mọi request từ:

- CDN tải script.
- API phân tích.
- Widget bên thứ ba.
- Font/ảnh hoặc dữ liệu media.
- WebSocket.

đều được cấu hình an toàn. Cần kiểm soát endpoint và origin policy, Content Security Policy (CSP) khi phù hợp, Subresource Integrity (SRI) cho một số tài nguyên tĩnh và giảm dependency không cần thiết.

TLS bảo vệ **đường truyền của từng request**, không phải chứng thực toàn bộ chuỗi cung ứng phần mềm.

## 28. Reverse proxy, CDN và TLS termination

Trong hệ thống web thực tế, client thường không kết nối trực tiếp tới application process.

```mermaid
flowchart LR
    B["Browser / Mobile"] -->|TLS public| CDN["CDN / Edge / Load balancer"]
    CDN -->|TLS nội bộ hoặc plaintext theo kiến trúc| PX["Reverse proxy / ingress"]
    PX -->|TLS hoặc plaintext theo chính sách| APP["App service"]
    APP -->|TLS DB protocol| DB["Database"]
```

### 28.1. TLS termination nghĩa là gì?

**Termination** là nơi kênh TLS đến đó được giải mã và kết thúc. Proxy có thể xem HTTP path, header và body để định tuyến hoặc kiểm tra rồi gửi lại trên một kết nối khác.

Nếu người dùng thấy certificate của CDN, nó xác thực **endpoint TLS phía client** theo trust policy; không chứng minh tự động kết nối CDN→origin hoặc origin→DB được mã hóa.

### 28.2. Re-encryption

Trong mô hình **TLS re-encryption**, proxy mở TLS mới tới backend và **xác minh danh tính backend**. Nếu proxy cấu hình `verify=false` ở chặng sau, kênh vẫn có thể mã hóa nhưng **dễ bị MITM trên mạng phía backend**.

Cần xác định rõ:

- Hostname/identity nào được kiểm tra ở từng chặng.
- Trust store nào được dùng (public CA hay private CA).
- Quyền và certificate client nếu dùng mTLS.
- Proxy có cơ chế định tuyến dựa trên SNI/ALPN/HTTP host như thế nào.

### 28.3. Forwarded headers và danh tính client

Proxy có thể chuyển metadata như IP client hoặc thông tin xác thực mTLS qua header. **Backend không được tin những header mà client Internet tự có thể đặt vào request**. Chỉ chấp nhận header sau khi proxy đáng tin đã **xóa/ghi đè và truyền qua chặng được bảo vệ** theo kiến trúc.

### 28.4. Chứng chỉ có thể khác nhau ở các chặng

Certificate công khai của `learn.example.com` không nhất thiết dùng cho tên nội bộ `api.svc.cluster.local`. Nội bộ có thể dùng private CA và SAN tương ứng; mỗi client phải xác minh **tên thực mà nó yêu cầu** theo policy nội bộ.

## 29. Client Python: kết nối HTTPS/TLS với kiểm chứng mặc định

Module chuẩn `ssl` của Python bọc thư viện TLS của nền tảng/build. Với client, cách khởi đầu phù hợp là **`ssl.create_default_context()`**, vốn thiết lập chính sách kiểm chứng phù hợp cho mục đích server authentication.

### 29.1. Ví dụ kết nối tới một hostname

```python
import socket
import ssl


def inspect_https_server(
    hostname: str,
    port: int = 443,
    timeout_seconds: float = 5.0,
) -> dict[str, object]:
    # Dùng trust store/cấu hình mặc định của Python/OpenSSL build.
    context = ssl.create_default_context()

    # Chỉ thương lượng HTTP/1.1 trong ví dụ; không bắt buộc cho mọi TLS.
    context.set_alpn_protocols(["http/1.1"])

    # Không gửi mật khẩu/secret trong lời gọi thăm dò.
    with socket.create_connection(
        (hostname, port), timeout=timeout_seconds
    ) as tcp_socket:
        with context.wrap_socket(
            tcp_socket,
            server_hostname=hostname,  # SNI + tên cần kiểm chứng.
        ) as tls_socket:
            peer_certificate = tls_socket.getpeercert()
            return {
                "tls_version": tls_socket.version(),
                "cipher": tls_socket.cipher(),
                "alpn": tls_socket.selected_alpn_protocol(),
                "peer_subject": peer_certificate.get("subject"),
                "peer_san": peer_certificate.get("subjectAltName"),
            }


if __name__ == "__main__":
    # Ví dụ có truy cập mạng; chỉ chạy khi có quyền và kết nối phù hợp.
    result = inspect_https_server("example.com")
    print(result)
```

**Quan trọng:**

- `server_hostname` giúp TLS stack gửi SNI (khi thích hợp) và kiểm tra tên server theo cấu hình context.
- `ssl.create_default_context()` cho client thường bật **`CERT_REQUIRED`** và **`check_hostname=True`**.
- `getpeercert()` trả về thông tin certificate sau handshake đã qua xác minh của context; dữ liệu trả có cấu trúc phụ thuộc phiên bản Python/SSL.
- Ví dụ không thực hiện một **HTTP request**; nó chỉ thiết lập TLS rồi đọc thông tin kết nối.
- `example.com` là domain minh họa công khai, không hứa dịch vụ lúc nào cũng hỗ trợ cùng cipher/ALPN hoặc mạng hiện tại cho phép truy cập.

### 29.2. Vì sao không dùng `ssl._create_unverified_context()`?

Một context không xác minh certificate có thể tạo **kênh được mã hóa tới nhầm máy chủ**. Kẻ đứng giữa có thể đưa certificate do mình tạo và client vẫn kết nối, làm mất mục tiêu server authentication.

**Không dùng unverified context để sửa lỗi TLS trong sản phẩm.** Cần sửa chain, SAN, thời hạn, trust store hoặc proxy phù hợp nguyên nhân.

### 29.3. Đặt phiên bản thấp nhất phù hợp chính sách

Ở một số dịch vụ có chính sách chỉ chấp nhận TLS 1.2+:

```python
import ssl

context = ssl.create_default_context()
context.minimum_version = ssl.TLSVersion.TLSv1_2
# Nếu hạ tầng chính sách hỗ trợ TLS 1.3 đầy đủ:
# context.minimum_version = ssl.TLSVersion.TLSv1_3
```

**Không chủ động ép mọi ứng dụng TLS 1.3 chỉ bằng một dòng** khi chưa đánh giá tương thích và yêu cầu triển khai. Thư viện/OS còn có chính sách phiên bản an toàn mặc định; quản trị môi trường cần biết chính sách thực tế của build.

### 29.4. Không cần tự chọn cipher suite khi không có lý do

Các thư viện TLS hiện đại thường cung cấp lựa chọn cipher an toàn phù hợp. Cố tự viết danh sách cipher bằng tên cấu hình cũ có thể gây lỗi tương thích hoặc làm yếu chính sách.

Trong Python/OpenSSL, cấu hình cipher suite của TLS 1.3 và TLS 1.2 **không nhất thiết đi qua cùng API**. `SSLContext.set_ciphers()` không phải cách tổng quát để đặt trực tiếp toàn bộ TLS 1.3 cipher suites.

## 30. Python: dùng CA nội bộ đúng cách

Khi dịch vụ có certificate được ký bởi CA nội bộ, client cần được cung cấp **trust anchor phù hợp**.

```python
import socket
import ssl


def connect_private_service(
    hostname: str,
    ca_bundle_path: str,
    port: int = 443,
) -> str | None:
    # Cấu hình mặc định vẫn xác minh certificate và hostname.
    context = ssl.create_default_context(cafile=ca_bundle_path)

    with socket.create_connection((hostname, port), timeout=5.0) as raw:
        with context.wrap_socket(raw, server_hostname=hostname) as tls:
            return tls.version()
```

### 30.1. Trust thêm đúng CA, không bỏ xác thực

File `ca_bundle_path` phải chứa CA certificate được cấp phép dùng trong môi trường tin cậy. Không nên lấy **leaf certificate tùy ý** từ kết nối đang bị cảnh báo rồi thêm làm trust anchor mà không kiểm tra nguồn gốc và phạm vi tin cậy.

### 30.2. Không nhầm private CA với private key

`cafile` chứa certificate công khai của CA được tin, **không phải file private key của CA**. Giao private key CA cho client là vi phạm nghiêm trọng mô hình an toàn của PKI.

### 30.3. Khi service dùng mTLS

Client mTLS có thể dùng certificate và private key riêng của nó:

```python
import ssl

context = ssl.create_default_context(cafile="trusted-server-ca.pem")
context.load_cert_chain(
    certfile="client-certificate.pem",
    keyfile="client-private-key.pem",
)

# Sau đó wrap_socket(..., server_hostname="service.internal")
# và để context xác minh chứng chỉ server.
```

Đoạn mã **chỉ mô tả cấu hình**, chưa thực hiện kết nối; hai đường dẫn phải trỏ tới tài sản đã được cấp/kiểm soát quyền trong môi trường thử. Việc client tải certificate không có nghĩa server tự động yêu cầu hoặc xác minh nó; server còn phải được **cấu hình mTLS và client CA policy** tương ứng.

## 31. Python: phía server cần certificate và private key phù hợp

Một server TLS cần nạp chain và private key danh tính theo policy:

```python
import ssl

server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
server_context.minimum_version = ssl.TLSVersion.TLSv1_2
server_context.load_cert_chain(
    certfile="server-fullchain.pem",
    keyfile="server-private-key.pem",
)

# Đây chỉ là SSLContext config.
# Server thực tế cần bind/listen, wrap_socket/accept,
# timeout, xử lý handshake errors và dọn resource.
```

### 31.1. Quyền file private key

File private key cần có quyền truy cập tối thiểu cho process server hoặc được quản lý qua keystore/HSM/secret manager. Không lưu khóa trong cấu hình được commit công khai hoặc bật log nội dung khóa.

### 31.2. Server mTLS

Trong trường hợp yêu cầu certificate client:

```python
import ssl

server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
server_context.load_cert_chain(
    certfile="server-fullchain.pem",
    keyfile="server-private-key.pem",
)
server_context.load_verify_locations(cafile="trusted-client-ca.pem")
server_context.verify_mode = ssl.CERT_REQUIRED

# Sau handshake phải xác định và phân quyền danh tính
# client theo certificate/policy ứng dụng, không chỉ
# dựa vào việc handshake hoàn thành.
```

**Cảnh báo:** tin một CA client có phạm vi rất rộng có thể cho nhiều certificate không mong muốn vượt qua bước xác thực chain. Ứng dụng/proxy cần thêm **policy xác định service identity**, EKU, SAN và quyền truy cập phù hợp; cấu hình mTLS hoàn chỉnh phụ thuộc sản phẩm.

### 31.3. Ngăn mTLS thành “mọi ai có certificate đều là admin”

Xác thực client qua certificate chỉ xác định một danh tính theo chính sách, không tự gán quyền xóa điểm/đăng bài. **Authorization** vẫn phải kiểm tra role, service account và tài nguyên đích.

## 32. OpenSSL: kiểm tra certificate và handshake từ dòng lệnh

Các lệnh sau là **công cụ chẩn đoán minh họa**. Chúng chỉ nên được chạy đối với hệ thống mà người học được phép kiểm tra; ví dụ đọc từ mạng/certificate, **không** tạo hoặc ghi khóa riêng.

### 32.1. Kết nối với SNI và yêu cầu hostname verification

```bash
openssl s_client \
  -connect example.com:443 \
  -servername example.com \
  -verify_hostname example.com \
  -verify_return_error \
  -showcerts </dev/null
```

Giải thích:

- `-connect` chọn host/port ở tầng TCP.
- `-servername` cung cấp SNI để máy chủ chọn cấu hình/certificate.
- `-verify_hostname` yêu cầu kiểm tra hostname theo chức năng OpenSSL hỗ trợ.
- `-verify_return_error` yêu cầu xử lý lỗi kiểm chứng chain thay vì cứ tiếp tục để hiện thông tin.
- `-showcerts` hiển thị certificates được phía server gửi, **không tự chứng minh đó là một chain đã xác thực hợp lệ**.

**Tùy phiên bản OpenSSL, trust store, build và flags, kết quả hiển thị và mã thoát có thể khác.** Hãy đọc **trạng thái xác minh và lỗi cụ thể**, không chỉ thấy một connection được mở rồi tuyên bố tất cả an toàn.

### 32.2. Xem thông tin một certificate được cung cấp sẵn

```bash
openssl x509 -in leaf.pem -noout -text
openssl x509 -in leaf.pem -noout -dates -subject -issuer
```

Các lệnh trên chỉ đọc file `leaf.pem` người học đã có và **không chứng minh file đã được cấp bởi CA tin cậy**, vì xem text khác với xây và kiểm tra chain.

### 32.3. Kiểm tra chain với trust anchor được chọn

Ví dụ một môi trường thử đã có đúng ba certificate:

```bash
openssl verify \
  -CAfile trusted-root.pem \
  -untrusted intermediate.pem \
  -verify_hostname learn.example.com \
  leaf.pem
```

Ý nghĩa:

- `-CAfile` là trust anchor theo **quyết định chủ động của người kiểm thử**.
- `-untrusted` cung cấp intermediate cho quá trình xây chain, không có nghĩa tự tin intermediate như root.
- `-verify_hostname` xác minh danh tính theo tên được yêu cầu.

Để kết luận phù hợp môi trường triển khai, còn cần xét policy extension, mục đích sử dụng, thời gian/revocation và hành vi TLS stack thực tế.

### 32.4. Điều cần nhìn thay vì chỉ tìm chuỗi “Verify return code: 0”

- Hostname mà client yêu cầu là gì?
- Server trả đúng certificate theo SNI không?
- Chain dẫn tới đúng CA được phép không?
- Certificate đang ở trong thời gian hiệu lực không?
- Thuật toán, key usage/EKU và phiên bản TLS có phù hợp không?
- Có proxy đang thay endpoint TLS không?

**Một kết quả “OK” ở một công cụ và một thời điểm không thay thế việc xác minh kết nối thực của ứng dụng** có trust store hoặc policy khác.

## 33. Lỗi TLS thường gặp: triệu chứng và hướng điều tra

| Triệu chứng khái quát | Những nguyên nhân cần kiểm tra | Không nên làm |
| --- | --- | --- |
| **Certificate verify failed: unable to get local issuer** | Thiếu intermediate hoặc trust anchor, CA bundle sai | Tắt verify |
| **Hostname mismatch** | SAN thiếu tên, kết nối bằng IP thay vì DNS, SNI sai | Bỏ `check_hostname` |
| **Certificate expired/not yet valid** | Hết hạn, chưa tới ngày hiệu lực, đồng hồ sai | Đổi lùi đồng hồ hoặc bỏ qua lỗi |
| **Unknown CA** | Private CA chưa được cấp tin cậy cho client | Tin bừa certificate lấy từ mạng |
| **No shared cipher / protocol version** | Chính sách phiên bản, cấu hình TLS không giao nhau | Bật vô điều kiện TLS cũ |
| **Handshake failure** | Nhiều khả năng: mTLS, SNI, extension, cipher, proxy | Kết luận chỉ từ một mã lỗi chung |
| **Client certificate required** | Server cấu hình mTLS nhưng client không có credential phù hợp | Gửi private key vào log hoặc URL |
| **Connection reset / timeout** | Network, firewall, proxy, dịch vụ, middlebox, policy | Tự kết luận certificate lỗi |
| **Kết nối OK nhưng HTTP 401/403** | Xác thực hoặc phân quyền ứng dụng | Thay TLS certificate để sửa logic auth |
| **Kết nối TLS thành công, dữ liệu vẫn lộ** | Endpoint bị xâm nhập, logging, proxy termination, client malware | Xem TLS như bảo mật toàn hệ |

### 33.1. Những tín hiệu gợi ý khi debug

1. **Tên đích và port** thực tế ứng dụng dùng.
2. Kết quả DNS và route, nhưng không đồng nhất DNS với identity.
3. **SNI** được gửi nếu có.
4. Certificate server **thực sự trả trong handshake**.
5. **Trust store của ứng dụng**, không chỉ của laptop kỹ sư.
6. TLS phiên bản/ALPN đã thương lượng.
7. Thời gian hiệu lực, intermediate chain.
8. Proxy, VPN, TLS interception và mTLS policy.
9. Log lỗi chi tiết và phiên bản thư viện TLS/runtime.

### 33.2. Vì sao máy dev chạy được nhưng container thất bại?

Một số nguyên nhân thường gặp:

- Container thiếu hoặc có CA bundle khác host.
- Đồng hồ/môi trường khác hoặc image rất cũ.
- Proxy và biến cấu hình mạng khác.
- Client gọi hostname nội bộ không có SAN trong cert.
- Có trust anchor doanh nghiệp chỉ cài trên máy dev.
- Runtime/OpenSSL khác version và chính sách thuật toán.

Giải pháp là **làm rõ trust và cấu hình ở container** hoặc cấp certificate đúng phạm vi, không tắt xác thực cho toàn bộ image.

### 33.3. Mã lỗi và vị trí lỗi

TLS handshake failure thường xảy ra **trước khi có HTTP request**. HTTP 401/403/404/500 chỉ xuất hiện khi tầng HTTP đã được trao đổi theo cách phù hợp; nó không tự là lỗi certificate.

Một kết nối TLS hợp lệ tới **máy chủ giả đang được CA client tin do root bị chèn** vẫn có thể bị MITM theo trust model đó. Vì vậy an toàn của **trust store và thiết bị đầu cuối** là một phần của mô hình bảo vệ.

## 34. TLS interception ở môi trường doanh nghiệp

Một số mạng doanh nghiệp có proxy được cấu hình để **giải mã HTTPS và mã hóa lại** với certificate do CA doanh nghiệp cấp. Client được quản trị có thể tin CA đó, khiến kết nối đi qua proxy hoàn thành kiểm chứng theo trust store hiện tại.

### 34.1. Điều đó ảnh hưởng gì?

```text
Ứng dụng --TLS 1--> Proxy doanh nghiệp --TLS 2--> Website
                   ^ có thể xem plaintext tại proxy
```

Đây không phải **end-to-end cryptographic confidentiality** giữa client và website. Nó có thể là một chính sách quản trị được tổ chức cho phép, nhưng quyền truy cập dữ liệu tại proxy và niềm tin vào root CA cần được đánh giá.

### 34.2. Vì sao phải phân biệt proxy và kẻ tấn công?

Về kỹ thuật, cả hai có thể kết thúc một kênh TLS và mở kênh khác; khác biệt nằm ở **ủy quyền, trust store, chính sách, minh bạch, kiểm soát và mục đích**. Khi client tin CA proxy, thư viện TLS có thể xác minh certificate của proxy theo chính sách đó mà **không tự biết** người dùng có mong muốn giám sát hay không.

### 34.3. Đừng chấp nhận certificate lạ theo cảm tính

Nếu certificate đang thấy khác certificate công khai dự kiến, cần đối chiếu cấu hình proxy và tài liệu quản trị. **Không đưa root CA không rõ nguồn vào trust store chỉ để làm cảnh báo biến mất.**

## 35. Certificate pinning: đánh đổi giữa bảo mật và khả năng vận hành

**Certificate/public-key pinning** là cơ chế bổ sung mà ứng dụng ràng buộc những khóa/certificate cụ thể dự kiến, thay vì chỉ dựa hoàn toàn vào hệ CA rộng. Nó có thể giảm một số rủi ro trust anchor bị lạm dụng, nhưng đi kèm **chi phí vận hành và khả năng tự làm gián đoạn dịch vụ**.

### 35.1. Nguy cơ triển khai sai

- Pin một leaf cert duy nhất rồi quên kế hoạch thay/rotate → hết hạn hoặc đổi key khiến ứng dụng không kết nối được.
- Ứng dụng không có đường cập nhật pin khi đổi hạ tầng/CDN.
- Pin vào thứ không đúng phạm vi hostname/dịch vụ.
- Phát hành bản cập nhật ứng dụng chậm hơn nhu cầu đổi certificate khi có sự cố.

### 35.2. Pinning không phải yêu cầu mặc định cho mọi ứng dụng

Với browser web phổ thông, các cơ chế như **HTTP Public Key Pinning (HPKP)** từng tồn tại nhưng đã bị loại khỏi trình duyệt lớn vì rủi ro vận hành và lạm dụng. Ứng dụng mobile/desktop có thể áp pinning theo mô hình riêng khi có **kênh cập nhật, backup pins và quy trình xử lý sự cố**, nhưng không thay thế hostname/chain validation.

### 35.3. Không dùng pinning để che sai cấu hình PKI

Chứng chỉ hết hạn, sai SAN hoặc chain thiếu vẫn nên được sửa đúng. Một thiết kế pinning cần có chủ đích và hiểu đầy đủ **rủi ro mất khả năng truy cập**, không phải workaround cho trust store sai.

## 36. Case study: bảo vệ hệ thống học tập có CDN, API và database

Xét một nền tảng học tập có kiến trúc:

```text
Browser
   |
   | HTTPS: learn.example.com
   v
CDN / WAF / Edge
   |
   | TLS hoặc một chặng được bảo vệ khác theo policy
   v
API gateway (api.internal)
   |
   | TLS + optional mTLS
   v
Grade service
   |
   | TLS cho kết nối database
   v
Database
```

Học viên đăng nhập, lấy danh sách bài và nộp câu trả lời. TLS cần được **định nghĩa riêng cho mỗi chặng**.

### 36.1. Browser → CDN

- Người dùng mở hostname `learn.example.com` bằng HTTPS.
- CDN phục vụ certificate có SAN phù hợp, được browser tin qua PKI.
- Trình duyệt xác thực hostname và handshake, sau đó truyền cookie/token trong kênh TLS.
- CDN có quyền truy cập plaintext HTTP khi TLS kết thúc tại đó.

**Rủi ro:** certificate hết hạn, gửi sai certificate do SNI/vhost, trust store client lỗi hoặc domain gần giống bị phishing.

### 36.2. CDN → API gateway

Nếu CDN mở chặng **TLS mới** tới gateway, CDN phải xác minh certificate của gateway theo **tên phù hợp và CA được phép**, không chỉ mã hóa. Nếu chặng này là HTTP plaintext, dữ liệu nội bộ ở đoạn đó không có TLS; phải chấp nhận rủi ro theo kiến trúc hoặc sửa thiết kế.

**Rủi ro:** một tùy chọn “ignore origin certificate errors” có thể che tình trạng sai hostname hoặc chứng chỉ giả mạo.

### 36.3. API gateway → Grade service

Mạng nội bộ không mặc định đáng tin. Có thể dùng mTLS để:

1. Gateway xác thực service bằng certificate server.
2. Grade service xác thực gateway qua certificate client được phép.
3. Phân quyền **API nào gateway được gọi** theo workload identity và policy.

Một certificate hợp lệ của một workload không tự cho nó quyền gọi **mọi endpoint**.

### 36.4. Grade service → Database

Driver DB có thể hỗ trợ TLS và hostname verification, nhưng cách cấu hình phụ thuộc loại database. Cần đảm bảo:

- Driver thực sự yêu cầu TLS, không âm thầm fallback sang plaintext.
- Certificate DB khớp hostname server theo quy tắc driver.
- CA nội bộ/khóa trust được phân phối đúng.
- Nếu dùng client certificate, DB kiểm tra danh tính và phân quyền DB riêng.

**Kênh TLS tới DB không thay thế SQL parameterization, quyền tài khoản DB hoặc transaction.**

### 36.5. Khi một chặng bị lỗi chứng chỉ

Nếu browser→CDN hợp lệ nhưng CDN→gateway có certificate sai SAN, browser có thể chỉ thấy **HTTP 502/503** từ CDN; việc handshake thất bại ở đoạn sau xuất hiện trong log của CDN/gateway, không phải warning certificate của browser.

Đây là lý do chẩn đoán TLS phải xác định **cặp endpoint gây lỗi**, thay vì kiểm tra ngẫu nhiên certificate của trang đầu tiên.

### 36.6. Khi private key CDN bị lộ

Cần thay private key và certificate, xử lý điều kiện thu hồi/rotation, kiểm tra log và hệ thống phân phối secret. Đối với **phiên TLS 1.3 ECDHE trước đó**, lộ riêng private key danh tính về sau không đủ giải mã nếu secret tạm thời và các giả định FS được bảo vệ; nhưng nếu kẻ tấn công đã chiếm CDN hoặc lưu session secrets thì thông tin có thể đã lộ.

## 37. Một phòng thực hành kiểm tra TLS có kiểm soát

Mục tiêu là phân biệt **mã hóa, xác thực danh tính và trạng thái chứng chỉ**, không thực hiện thử nghiệm tấn công hay vô hiệu hóa bảo mật trên máy thật.

### 37.1. Thí nghiệm A — Client kiểm tra certificate thật

Sử dụng hàm `inspect_https_server` ở mục 29 với một hostname HTTPS công khai mà bạn được phép kết nối, hoặc một service thử nghiệm được cấp sẵn.

Ghi lại:

| Quan sát | Cần điền |
| --- | --- |
| Hostname được yêu cầu | Tên cụ thể đã dùng |
| TLS version | Theo `SSLSocket.version()` |
| Cipher | Theo `SSLSocket.cipher()` |
| ALPN | Theo `selected_alpn_protocol()` |
| SAN | Danh tính trả về từ certificate |
| Kết quả hostname validation | Thành công hoặc exception |

**Không có kết quả đã được đo sẵn trong bài.** Những giá trị này thay đổi theo server, OS và phiên bản thư viện. Chỉ chạy trên endpoint hợp lệ mà bạn được phép thử.

### 37.2. Thí nghiệm B — Thay tên yêu cầu nhưng giữ đích kết nối

Trong phòng lab sở hữu nhiều hostname/certificate, cấu hình client yêu cầu **hostname không nằm trong SAN** của certificate được trình bày. Với client kiểm chứng đúng, kết nối phải **thất bại xác thực danh tính**, dù server có certificate còn hạn và chữ ký hợp lệ.

Không cần dùng certificate giả hoặc mạng của bên thứ ba để rút ra nguyên tắc. Có thể kiểm chứng bằng **unit test giả lập** với API hostname validation của thư viện hoặc endpoint lab nội bộ.

### 37.3. Thí nghiệm C — So sánh trust store

Với một CA nội bộ do lớp học quản lý:

1. Cấu hình service thử có certificate do CA đó cấp.
2. Client mặc định chưa được cấp trust anchor sẽ từ chối theo chính sách phù hợp.
3. Client được cấu hình đúng CA và hostname có thể kiểm chứng thành công.
4. Kiểm tra rằng **không** cần tắt `check_hostname` hay `verify_mode`.

**Không cài root CA lab vào trust store toàn hệ thống trên thiết bị dùng chung**, trừ khi có quyền và kế hoạch gỡ bỏ được quản trị chấp thuận. Cấu hình CA theo **từng process/test context** giúp giới hạn phạm vi.

### 37.4. Thí nghiệm D — Dò nguyên nhân trên các tầng

Giả sử trình duyệt hiển thị lỗi certificate, hãy xếp những giả thuyết theo cách kiểm tra:

```text
1. URL và hostname chính xác?
2. DNS/proxy có dẫn tới endpoint bất ngờ?
3. Server gửi certificate nào theo SNI này?
4. SAN có khớp?
5. Chain tới trust anchor của client?
6. NotBefore/NotAfter, giờ hệ thống?
7. Thuật toán / mục đích sử dụng?
8. Revocation / policy trình duyệt nếu có?
9. Chặng nào thực sự lỗi?
```

Đừng nhảy thẳng tới “disable verify”; đó là **thay đổi mục tiêu bảo vệ**, không phải chẩn đoán.

## 38. Bài tập vận dụng có đáp án

### Bài 1 — Mục tiêu của TLS

**Đề:** TLS thường cung cấp ba nhóm bảo đảm quan trọng nào cho dữ liệu truyền qua kênh?

**Đáp án:** **Bí mật nội dung**, **toàn vẹn/xác thực bản ghi** và **xác thực điểm cuối** theo chứng chỉ/chính sách khi được cấu hình đúng. Xác thực client có thể không xảy ra trong HTTPS thông thường.

### Bài 2 — HTTPS khác HTTP

**Đề:** Vì sao một request HTTP chứa mật khẩu qua Wi-Fi công cộng nguy hiểm hơn HTTPS được kiểm chứng đúng?

**Đáp án:** HTTP plaintext dễ bị nghe lén/sửa trên đường. HTTPS dùng TLS mã hóa, xác thực bản ghi và xác thực hostname của server theo chính sách, giảm những rủi ro đó. **HTTPS không chữa lỗi ứng dụng**.

### Bài 3 — TLS và TCP

**Đề:** HTTP/3 luôn chạy TLS record trên TCP không?

**Đáp án:** **Không.** HTTP/3 sử dụng **QUIC trên UDP** với TLS 1.3 tích hợp cho handshake và khóa, không phải dạng TLS record chạy trên TCP như HTTPS truyền thống.

### Bài 4 — Mã hóa nhưng sai máy chủ

**Đề:** Một client mã hóa dữ liệu thành công nhưng bỏ qua hostname validation. Có đủ chống MITM không?

**Đáp án:** Không. Có thể tạo kênh mã hóa tới kẻ tấn công; cần **xác thực certificate chain và tên server**.

### Bài 5 — Chứng chỉ chứa khóa nào?

**Đề:** Certificate web được phép công bố khóa riêng của server không?

**Đáp án:** Không. Certificate chứa **public key** và dữ liệu chứng thực; **private key** là bí mật phải được bảo vệ, không nằm trong certificate công khai.

### Bài 6 — Vai trò của AEAD

**Đề:** Vì sao không dùng mã hóa không xác thực để chống cả sửa nội dung trên đường?

**Đáp án:** Mã hóa chỉ để giấu dữ liệu chưa đủ phát hiện sửa đổi theo hợp đồng an toàn. TLS dùng **AEAD** để kiểm tra authentication tag và tính toàn vẹn/xác thực bản ghi.

### Bài 7 — ECDHE và chữ ký

**Đề:** ECDHE và CertificateVerify làm cùng một việc không?

**Đáp án:** **Không.** ECDHE tạo secret chung tạm thời; **CertificateVerify** cung cấp chữ ký chứng minh quyền dùng private key danh tính và gắn vào transcript. Cả hai phối hợp để tạo kênh vừa bí mật vừa xác thực.

### Bài 8 — Khóa phiên có gửi rõ không?

**Đề:** Trong TLS 1.3 full handshake thông dụng, server có gửi trực tiếp traffic key bí mật tới client bằng plaintext không?

**Đáp án:** Không. Hai bên dẫn xuất traffic keys từ secret trao đổi khóa và key schedule HKDF; những giá trị công khai trong `key_share` không tự là traffic key.

### Bài 9 — ClientHello

**Đề:** Kể ba thông tin ClientHello có thể chứa?

**Đáp án:** Chẳng hạn **supported_versions**, **cipher_suites**, **key_share**, **SNI**, **ALPN**. Chúng phục vụ thương lượng/định tuyến và thiết lập khóa theo giao thức.

### Bài 10 — ServerHello

**Đề:** ServerHello có ý nghĩa gì trong TLS 1.3?

**Đáp án:** Server lựa chọn các tham số handshake phù hợp và cung cấp key share khi dùng ECDHE; sau đó hai phía có thể dẫn xuất handshake traffic secrets. **Client còn phải xác thực server**.

### Bài 11 — Chứng chỉ được gửi khi nào?

**Đề:** Certificate trong full TLS 1.3 thông dụng có được gửi ở dạng plaintext như ClientHello không?

**Đáp án:** Không. **Certificate của server** thường nằm trong các thông điệp handshake **được mã hóa** sau `ServerHello`. Những khác biệt với TLS 1.2 cần phân biệt theo phiên bản.

### Bài 12 — SAN

**Đề:** Client mở `learn.example.com`, certificate chỉ có SAN `DNS:api.example.com`. Có hợp lệ cho hostname client yêu cầu không?

**Đáp án:** **Không**, nếu không có SAN khác khớp theo quy tắc. Chữ ký CA hợp lệ không sửa được **hostname mismatch**.

### Bài 13 — Wildcard

**Đề:** Certificate `*.example.com` có tự bao phủ `example.com` và `a.b.example.com` không?

**Đáp án:** Theo quy tắc wildcard DNS hostname phổ biến, **không**. Mẫu thường bao phủ một cấp label như `api.example.com`, không tự bao phủ apex hoặc nhiều cấp label.

### Bài 14 — IP address

**Đề:** Truy cập TLS bằng địa chỉ IP nhưng certificate chỉ có DNS SAN, không có IP SAN tương ứng. Phải kiểm tra gì?

**Đáp án:** Phải xác minh **danh tính đích theo IP SAN** khi địa chỉ IP là identity cần kiểm tra; DNS SAN không tự khớp IP. Có thể thiết kế client truy cập hostname phù hợp nếu hợp đồng dịch vụ cho phép.

### Bài 15 — CA chain

**Đề:** Leaf certificate do intermediate CA ký, intermediate do root CA ký. Client phải tìm yếu tố tin cậy nào?

**Đáp án:** Đường chứng thực hợp lệ tới **trust anchor** mà client tin, cùng ràng buộc chữ ký, thời hạn, key usage và hostname. Root không cần xuất hiện trong mọi chuỗi server gửi nếu client đã có nó.

### Bài 16 — Chữ ký hợp lệ nhưng CA sai

**Đề:** Một certificate tự ký có chữ ký toán học đúng và SAN khớp tên. Trình duyệt công khai có bắt buộc tin không?

**Đáp án:** **Không.** Thiếu trust anchor/cấu hình tin cậy phù hợp. Chữ ký đúng không tự tạo chính sách tin cậy.

### Bài 17 — Certificate hết hạn

**Đề:** Chữ ký đúng, SAN đúng, nhưng `NotAfter` đã qua. Có nên bỏ qua lỗi cho người dùng truy cập?

**Đáp án:** Không. Cần **gia hạn và triển khai certificate hợp lệ**, xác minh giờ và chain; bỏ qua lỗi làm suy yếu kiểm chứng server.

### Bài 18 — Trust store

**Đề:** Máy doanh nghiệp tin private CA, máy cá nhân không tin. Tại sao cùng một server có kết quả khác?

**Đáp án:** Hai client có **trust store khác nhau**. Client chỉ chấp nhận chain đến trust anchor được policy của nó cho phép.

### Bài 19 — Thiếu intermediate

**Đề:** Server có leaf và root trust anchor tồn tại trên client, nhưng quên gửi intermediate cần thiết. Mọi client vẫn chắc chắn kết nối được không?

**Đáp án:** Không. Một số client không tải được intermediate thiếu; cần cấu hình server cung cấp **chain đầy đủ thích hợp**.

### Bài 20 — SNI

**Đề:** Hai hostname cùng trỏ về một IP nhưng server trả sai certificate cho một hostname. SNI giúp gì?

**Đáp án:** Client gửi **server name** để server/proxy chọn vhost/certificate; sau đó client vẫn phải **kiểm tra SAN**. SNI không thay thế hostname validation.

### Bài 21 — ALPN

**Đề:** ALPN dùng để xác định CA có đáng tin không?

**Đáp án:** Không. ALPN thương lượng **giao thức ứng dụng** như `h2`/`http/1.1`, không xác thực CA.

### Bài 22 — Forward secrecy

**Đề:** Kẻ tấn công ghi lại TLS 1.3 full ECDHE ciphertext ngày 1; tới ngày 30 lấy được private key certificate của server. Có chắc giải mã được traffic ngày 1 không?

**Đáp án:** **Không.** Nếu ECDHE và FS được bảo vệ đúng, chỉ có private key danh tính bị lộ sau đó **không đủ** tái tạo traffic keys quá khứ. Nếu traffic/ephemeral secrets từng bị lộ, kết luận khác.

### Bài 23 — Resumption

**Đề:** Ticket resumption có đồng nghĩa một certificate mới do CA phát hành không?

**Đáp án:** Không. Ticket/PSK là cơ chế khôi phục khả năng kết nối với chi phí handshake giảm theo policy; nó không phải leaf certificate hoặc root trust anchor.

### Bài 24 — 0-RTT

**Đề:** Một lệnh cộng điểm được gửi qua TLS 1.3 0-RTT. Vì sao vẫn phải lo bảo mật dù bytes đã mã hóa?

**Đáp án:** Early data có **replay risk**; kẻ tấn công có thể khiến một yêu cầu được xử lý lặp trong các điều kiện phù hợp. Không gửi tác động không an toàn qua 0-RTT nếu thiếu chính sách chống replay/idempotency đúng.

### Bài 25 — mTLS

**Đề:** mTLS xác thực thành công client service A. Có tự cho A quyền xóa toàn bộ kết quả học viên không?

**Đáp án:** Không. mTLS xác thực danh tính kết nối; **authorization ứng dụng** còn phải kiểm tra role/phạm vi truy cập.

### Bài 26 — Kết thúc TLS tại CDN

**Đề:** Browser→CDN có TLS hợp lệ. Có thể kết luận CDN→backend cũng được mã hóa không?

**Đáp án:** Không. Cần xem **TLS termination và origin protocol** cho từng chặng. Có thể là TLS mới hoặc plaintext tùy cấu hình.

### Bài 27 — HSTS

**Đề:** Chỉ redirect HTTP sang HTTPS có luôn bảo vệ lần truy cập HTTP đầu tiên khỏi MITM không?

**Đáp án:** Không. Redirect trên kết nối HTTP đầu có thể bị can thiệp; HSTS đã biết hoặc preload khi phù hợp giảm một số rủi ro downgrade.

### Bài 28 — Revocation

**Đề:** Certificate còn hạn thì có chắc chưa bị thu hồi không?

**Đáp án:** Không. Revocation và validity là hai điều kiện khác; client policy quyết định cách kiểm tra/ứng xử với CRL, OCSP hoặc dữ liệu khác.

### Bài 29 — CT

**Đề:** Một certificate được ghi trong Certificate Transparency log có chứng minh website đó không phải phishing không?

**Đáp án:** Không. CT hỗ trợ **khả năng phát hiện/kiểm toán phát hành**, không chứng minh nội dung website hoặc dịch vụ nghiệp vụ an toàn.

### Bài 30 — Sửa lỗi `CERTIFICATE_VERIFY_FAILED`

**Đề:** Ứng dụng Python kết nối nội bộ thất bại vì CA không được tin. Cách sửa tốt hơn `verify=False`?

**Đáp án:** Xác nhận nguồn gốc CA nội bộ, phân phối **trust anchor đúng phạm vi**, cấu hình `ssl.create_default_context(cafile=...)` và kiểm chứng **server_hostname/SAN**, không tắt verify.

## 39. Hiệu năng: TLS handshake có chi phí nhưng không nên bỏ bảo mật để tăng tốc

TLS cần các phép toán mật mã, thông điệp handshake và kiểm tra certificate. Chi phí có thể gồm:

- **Latency mạng** khi gửi ClientHello, nhận ServerHello và hoàn thành xác thực.
- **CPU** cho ECDHE, chữ ký, kiểm chứng chain và xử lý AEAD.
- **Truyền dữ liệu** certificate chain, extensions và các thông điệp TLS.
- **Phân bổ/bộ nhớ** của thư viện TLS, buffer socket và trạng thái phiên.
- **Vận hành** certificate, secret rotation, health check và các proxy trên đường.

### 39.1. Mô hình tổng thời gian mở kết nối HTTPS mới

Một sơ đồ khái niệm:

```text
Phân giải hostname (nếu chưa cache)
     |
     v
Thiết lập kết nối transport (TCP hoặc QUIC)
     |
     v
TLS handshake / xác thực
     |
     v
Gửi HTTP request -> server xử lý -> nhận response
```

Với một kết nối HTTPS **TCP mới** không có thông tin đã cache, có thể hình dung tổng thời gian chịu ảnh hưởng:

\[
T_{\text{first response}}\approx
T_{\text{DNS}}+T_{\text{TCP setup}}+
T_{\text{TLS handshake}}+
T_{\text{server work}}+T_{\text{response delivery}}.
\]

Đây là **mô hình cộng đơn giản** để lập ngân sách; trong triển khai thật các giai đoạn có thể overlap, có cache, reuse, proxy, packet loss hoặc QUIC, nên **không dùng công thức này như phép đo chính xác cho mọi request**.

### 39.2. Giảm chi phí bằng tái sử dụng kết nối

Một client HTTP có connection pool có thể gửi nhiều request trên **kết nối TLS đã xác thực**, tránh lặp full handshake cho từng request. Với HTTP/2 và HTTP/3, nhiều stream/request có thể dùng chung một kết nối theo hợp đồng giao thức; điều này giảm overhead so với tạo vô số kết nối mới.

Không đồng nghĩa một kết nối dùng chung sẽ luôn tối ưu: có ảnh hưởng từ flow control, multiplexing, giới hạn server/proxy và tình huống network loss.

### 39.3. Resumption và 0-RTT là tối ưu có điều kiện

- **Resumption** giúp giảm một số chi phí handshake.
- **0-RTT** có thể giảm latency gửi dữ liệu sớm cho những thao tác đủ an toàn.
- **Tắt xác minh certificate** có thể làm việc kiểm tra nhanh hơn trong một số thí nghiệm nhưng đánh đổi mất thuộc tính bảo mật cốt lõi, nên **không phải tối ưu hợp lệ** cho ứng dụng cần xác thực server.

### 39.4. TLS không bảo đảm HTTP request hoàn thành đúng một lần

Khi TLS đã gửi bytes thành công, server vẫn có thể crash trước khi commit, hoặc commit xong nhưng client timeout. Hệ thống cần **idempotency, trạng thái yêu cầu và transaction** nếu muốn xử lý lại an toàn.

### 39.5. Benchmark có kiểm soát

Để đánh giá ảnh hưởng của TLS:

1. Xác định phép đo: **full handshake latency**, request trên kết nối đang mở hay throughput nhiều kết nối?
2. Ghi phiên bản TLS, cipher, nhóm ECDHE, certificate chain và phần cứng.
3. Tách thời gian **DNS, TCP/QUIC, TLS, server, DB** nếu công cụ hỗ trợ.
4. So sánh **kết nối mới** với **kết nối được tái sử dụng**.
5. Đo nhiều lần, báo phân vị và độ biến động; kiểm soát cache/resumption.
6. Không tắt certificate/hostname verification để “so sánh công bằng” nếu như vậy làm thay đổi hợp đồng bảo mật.
7. Đo cả CPU, bộ nhớ và latency khi tải cao.

Kết quả benchmark nên chỉ nói **hiệu năng trong cấu hình đã đo**, không kết luận chung “TLS luôn tăng độ trễ X ms” trên mọi mạng.

## 40. Các hiểu nhầm thường gặp

| Hiểu nhầm | Vì sao chưa đúng? | Cách hiểu đúng |
| --- | --- | --- |
| HTTPS nghĩa là website uy tín | Certificate chỉ gắn danh tính theo CA policy | Phải xét nội dung, chủ thể và bảo mật ứng dụng |
| Có biểu tượng khóa là không thể bị lừa | Phishing site cũng có thể dùng HTTPS hợp lệ | Kiểm tra hostname thực và nguồn đáng tin |
| TLS mã hóa mọi thứ trên Internet | Metadata IP/timing vẫn có thể lộ | TLS bảo vệ nội dung theo scope, không ẩn mọi metadata |
| TLS 1.3 mặc định giấu SNI | Không phải mọi client/server có ECH | SNI truyền thống thường lộ; ECH có điều kiện |
| HTTP/3 chạy trên TLS/TCP | HTTP/3 dựa trên QUIC/UDP | TLS 1.3 được tích hợp theo cơ chế QUIC |
| Chỉ có AES là đủ chống MITM | Thiếu xác thực danh tính và key exchange | Cần certificate chain, hostname và transcript |
| Certificate chứa private key | Certificate công khai chứa public key | Private key phải giữ bí mật |
| Chữ ký certificate hợp lệ là đủ | Có thể sai SAN hoặc CA không được tin | Cần đầy đủ path/hostname validation |
| Self-signed không thể mã hóa | Có thể thiết lập mã hóa với khóa đó | Vấn đề là trust anchor và danh tính |
| Trust root tự ký vì vậy luôn đáng tin | Tự ký không tự cấp niềm tin | Trust store/client policy quyết định |
| Có `CN=learn.example.com` thì đủ | HTTPS hiện đại dựa vào SAN | Phát hành SAN đúng hostname |
| Wildcard bao trùm mọi subdomain | Quy tắc wildcard có giới hạn | `*.example.com` không tự khớp nhiều cấp |
| Truy cập bằng IP dùng DNS SAN là đủ | IP cần identity match theo quy tắc riêng | Cần IP SAN phù hợp hoặc dùng hostname |
| Server luôn gửi root CA | Root thường đã ở client store | Server thường gửi leaf + intermediate cần thiết |
| Certificate còn hạn thì chưa bị thu hồi | Validity và revocation khác nhau | Xét CRL/OCSP/policy khi cần |
| CT chứng minh website an toàn | CT giúp phát hiện/kiểm toán phát hành | Không thay kiểm tra identity và ứng dụng |
| TLS 1.3 không có RSA ở đâu cả | Có thể dùng RSA **để ký** | TLS 1.3 loại bỏ **static RSA key transport** |
| Dùng ECDHE là khỏi cần certificate | ECDHE một mình không xác thực peer | Cần ký/chứng chỉ hoặc cơ chế auth khác |
| Forward secrecy bảo vệ mọi dữ liệu sau khi server bị hack | Nếu endpoint/plaintext/traffic secrets bị lấy thì vẫn lộ | FS có threat model cụ thể |
| Resumption chính là full handshake mới | PSK/ticket và bước khác | Đánh giá FS và policy theo mode |
| 0-RTT đã mã hóa nên không replay | Early data có replay risk | Chỉ dùng với thao tác an toàn/phòng replay |
| mTLS tự cho phép mọi hành động | mTLS xác thực client | Authorization nghiệp vụ là bước riêng |
| HSTS là certificate hoặc mã hóa | HSTS là chính sách browser dùng HTTPS | Vẫn cần TLS certificate hợp lệ |
| Redirect HTTP là đủ chống mọi downgrade | Lần đầu HTTP có thể bị sửa | HSTS đã biết hoặc preload hỗ trợ |
| CDN HTTPS làm mọi đoạn backend an toàn | CDN có thể kết thúc TLS | Bảo vệ và verify từng chặng |
| Dữ liệu HTTPS không thể thấy ở proxy | Điểm termination thấy plaintext | Xác định trust boundary và quyền proxy |
| `verify=False` chỉ bỏ cảnh báo | Bỏ xác thực server, tăng MITM risk | Sửa root, intermediate, SAN hoặc thời hạn |
| `-showcerts` chứng minh chain hợp lệ | Nó hiển thị chain được gửi | Cần chạy validation và hostname checking |
| OpenSSL OK trên máy dev nên mọi client OK | Trust store và policy có thể khác | Kiểm tra tại runtime/container thực |
| TLS bảo đảm API request chỉ xử lý một lần | Timeout/retry ở ứng dụng vẫn có thể trùng | Idempotency và transaction |
| Thêm root CA vào máy luôn vô hại | Trao thêm phạm vi tin cậy lớn | Quản trị root với quyền tối thiểu |
| Pinning lúc nào cũng cần | Có nguy cơ outage khi rotate | Chỉ dùng khi có threat model và vận hành tốt |
| TLS luôn quá chậm nên bỏ cho nội bộ | Nhiều tối ưu reuse/acceleration tồn tại | Đo hiệu năng; bảo vệ chặng nội bộ theo rủi ro |

## 41. Checklist triển khai và chẩn đoán TLS

### 41.1. Thiết kế

1. Đã xác định **đúng endpoint/hostname** muốn xác thực ở từng chặng chưa?
2. Có những chặng nào: browser→edge, edge→origin, service→service, service→DB?
3. Chặng nào TLS **kết thúc và được giải mã**?
4. Client dùng **trust store** nào và root nào được phép?
5. Server certificate có **SAN đúng** với hostname/IP mà client yêu cầu?
6. Server có gửi **intermediate chain** thích hợp?
7. Certificate có **key usage/EKU và thời hạn** phù hợp không?
8. Private key có được giữ bí mật, phân quyền, rotate và backup theo policy?
9. Server/client có dùng **phiên bản TLS hiện đại** và thuật toán an toàn?
10. Có chính sách **gia hạn tự động, cảnh báo hết hạn và kiểm tra endpoint đang phục vụ**?
11. Nếu có mTLS, **client CA trust và service identity** được giới hạn đủ hẹp chưa?
12. Ứng dụng còn có authentication, authorization, CSRF/validation và transaction cần thiết?
13. Nếu dùng 0-RTT, đã phân loại replay-safe operations và chính sách anti-replay?
14. Nếu dùng HSTS/preload, tất cả subdomain liên quan có sẵn HTTPS hợp lệ?
15. Có điểm giao tiếp plaintext hoặc header truyền danh tính qua chặng không đáng tin?

### 41.2. Khi kết nối thất bại

1. Xác định lỗi xảy ra ở **DNS/TCP/QUIC/TLS/HTTP** hay tầng ứng dụng.
2. Lấy hostname, SNI, port và thông điệp lỗi chính xác.
3. Kiểm tra certificate **đang được trả về** theo hostname đó.
4. Kiểm tra **SAN, chain, thời hạn, trust anchor, hostname verification**.
5. Xem client có CA bundle khác server/máy dev/container không.
6. Kiểm tra mTLS, TLS version, ALPN và cipher compatibility.
7. Tìm proxy/TLS interception hoặc load balancer cấp certificate khác.
8. Phân biệt HTTP 401/403/502 và lỗi handshake trước HTTP.
9. **Không** tắt `verify_mode`/`check_hostname` để che lỗi.
10. Chỉ triển khai lại sau khi xác định nguyên nhân và kiểm tra cả kết nối thực lẫn policy.

### 41.3. Khi đánh giá bảo mật và vận hành lâu dài

1. Giám sát chứng chỉ sắp hết hạn và certificate lạ được phát hành (theo CT khi phù hợp).
2. Xác minh quy trình cấp, đổi khóa, thu hồi và ứng phó rò private key.
3. Giới hạn quyền đọc private key và quyền thay cấu hình TLS.
4. Không ghi password, cookie, traffic keys hoặc private key vào log.
5. Đo **full handshake** và **reused connection** riêng để tối ưu hiệu năng.
6. Kiểm tra chính sách resumption/ticket và rotation.
7. Đảm bảo endpoint/proxy không chấp nhận fallback giao thức yếu ngoài policy.
8. Tách kết quả “mã hóa hợp lệ” khỏi “dịch vụ/người dùng được phân quyền”.
9. Kiểm tra mỗi thay đổi bằng kết nối client thật, không chỉ kiểm tra file certificate.
10. Ghi rõ những **bảo đảm đã kiểm chứng** và những threat model nằm ngoài phạm vi TLS.

### Bảng ghi nhớ

| Khái niệm | Ý nghĩa cốt lõi |
| --- | --- |
| **TLS** | Giao thức thiết lập kênh truyền mã hóa, toàn vẹn và xác thực theo policy |
| **HTTPS** | HTTP được bảo vệ bởi TLS/QUIC+TLS theo giao thức |
| **AEAD** | Mã hóa và xác thực bản ghi |
| **ECDHE** | Thỏa thuận bí mật chung tạm thời |
| **HKDF** | Dẫn xuất các khóa/secret cho từng mục đích |
| **Certificate (X.509)** | Public key, danh tính và thuộc tính được chứng thực |
| **SAN** | Danh tính DNS/IP mà certificate bao phủ |
| **CA** | Thực thể phát hành/ký certificate theo policy |
| **Trust anchor** | Gốc tin cậy do client cấu hình/chấp nhận |
| **Certificate chain** | Đường chứng thực từ leaf tới trust anchor |
| **Hostname verification** | So danh tính yêu cầu với certificate theo quy tắc |
| **SNI** | Tên gợi ý để server chọn vhost/certificate |
| **ALPN** | Thương lượng giao thức ứng dụng |
| **CertificateVerify** | Chứng minh dùng private key danh tính trong handshake |
| **Finished** | Kiểm tra tính nhất quán/xác thực transcript handshake |
| **Forward secrecy** | Rò khóa dài hạn về sau không đủ giải mã các phiên cũ theo giả định |
| **PSK/resumption** | Tái sử dụng bí mật/phiên theo cơ chế TLS để giảm chi phí |
| **0-RTT** | Gửi dữ liệu sớm với nguy cơ replay |
| **mTLS** | Hai phía xác thực bằng certificate theo chính sách |
| **HSTS** | Chính sách browser ưu tiên/bắt buộc HTTPS cho hostname |
| **CT** | Nhật ký minh bạch hỗ trợ giám sát certificate public |
| **OCSP/CRL** | Một số cơ chế tra cứu/biểu diễn thu hồi certificate |
| **TLS termination** | Điểm giải mã và kết thúc một chặng TLS |

## 42. Kết luận

**TLS tạo một kênh truyền được bảo vệ, nhưng độ an toàn của kênh phụ thuộc cả mã hóa lẫn xác thực đúng điểm cuối.** Trong TLS 1.3, các bên dùng những thành phần như **ECDHE, HKDF, AEAD và chữ ký số**, kết hợp quá trình bắt tay và kiểm tra transcript để thiết lập khóa và xác nhận máy chủ. **Chứng chỉ X.509** liên kết public key với danh tính; client cần xây **chuỗi tin cậy tới CA được phép**, kiểm tra hiệu lực, ràng buộc sử dụng và đặc biệt là **SAN/hostname** mà người dùng thực sự muốn truy cập.

Những cơ chế như **SNI, ALPN, session resumption, 0-RTT, forward secrecy, mTLS, HSTS, revocation và CT** giải quyết những vấn đề khác nhau, không thể thay thế nhau. Ví dụ SNI giúp chọn certificate nhưng không xác thực hostname; 0-RTT giảm latency nhưng có replay risk; mTLS nhận diện workload nhưng không tự trao quyền nghiệp vụ; CT tăng khả năng giám sát phát hành nhưng không chứng minh nội dung website đáng tin.

Khi triển khai, hãy dùng **thư viện TLS đã được kiểm chứng**, giữ certificate/private key đúng vòng đời, **không tắt xác minh để che lỗi**, và bảo vệ **từng chặng thực sự** từ trình duyệt qua proxy tới service/database. Đồng thời phân biệt rõ **bảo mật đường truyền** với bảo mật ứng dụng, giao dịch và quản lý dữ liệu sau khi giải mã. Đó là nền tảng để xây dựng các hệ thống mạng và Internet vừa có tính bảo mật, vừa vận hành được trong điều kiện thực tế.
