# Lựa chọn phiên bản TLS và bộ mã hóa theo yêu cầu tương thích

## 1. Bài toán: HTTPS hoạt động với trình duyệt mới nhưng thất bại trên một số client

Một nhóm vận hành nâng cấu hình Nginx từ việc chấp nhận nhiều phiên bản TLS lên chính sách chỉ hỗ trợ TLS 1.2 và TLS 1.3. Trình duyệt mới truy cập bình thường, nhưng một số thiết bị cũ, thư viện Java, máy quét API hoặc đối tác tích hợp báo lỗi:

~~~text
SSL handshake failed
protocol version alert
no shared cipher
handshake failure
~~~

Có ba câu hỏi cần tách biệt:

1. **Client và Nginx có hỗ trợ cùng một phiên bản TLS không?**
2. **Trong phiên bản TLS đã chọn, hai bên có thống nhất được bộ mã hóa và các thuật toán liên quan không?**
3. **Chứng chỉ và tên máy chủ (SNI/hostname) có phù hợp, tin cậy không?**

Một lần handshake thất bại không nhất thiết do `ssl_ciphers`. Nó có thể đến từ phiên bản giao thức, chứng chỉ, thuật toán chữ ký, nhóm trao đổi khóa, SNI, chính sách CA hoặc trung gian mạng.

Bài học nằm trong chương **TLS và HTTPS** của mô-đun **NETWORK_PROXY_NGINX**, tập trung thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS. Những quyết định TLS còn liên quan đến truy cập backend qua HTTPS, WebSocket, gRPC, cache, kiểm soát truy cập, rate limit, logging và chẩn đoán lỗi trước các backend.

**Mục tiêu học tập**

- Chọn tập phiên bản TLS phù hợp cho dịch vụ công khai và các hệ thống tích hợp có yêu cầu tương thích riêng.
- Hiểu TLS 1.2 và TLS 1.3 khác nhau ở cách chọn cipher suite, trao đổi khóa và thuật toán chữ ký.
- Dùng đúng `ssl_protocols`, `ssl_ciphers`, `ssl_prefer_server_ciphers` và biết giới hạn của chúng đối với TLS 1.3.
- Phân biệt ảnh hưởng của chứng chỉ RSA/ECDSA, SNI, chain CA và thư viện TLS trên client.
- Thiết lập chính sách độc lập cho kết nối **client → Nginx** và **Nginx → HTTPS upstream**.
- Kiểm tra negotiated TLS version/cipher bằng `openssl s_client`, `curl` và access/error log trước khi triển khai.
- Lập kế hoạch thay đổi tương thích mà không vô tình đưa những giao thức yếu trở lại production.

## 2. TLS nằm ở đâu trong đường đi request?

Xét hệ thống:

~~~text
Browser / Mobile / API client
             │
             │ HTTPS: TLS client <-> Nginx
             ▼
       Nginx public
       ├── SNI chọn server/certificate
       ├── Thỏa thuận TLS version/cipher
       ├── Giải mã HTTP request
       ├── Chọn location
       └── proxy_pass
             │
             ├── HTTP nội bộ: không có TLS trên chặng này
             │
             └── HTTPS: TLS client Nginx <-> Backend
                                  │
                                  ▼
                         App / upstream
~~~

Nginx là **TLS server** ở chặng client → Nginx. Nếu `proxy_pass https://...`, Nginx lại đóng vai trò **TLS client** khi kết nối đến backend.

Hai chặng có thể có **chính sách TLS khác nhau**:

- Inbound: `ssl_protocols` và các chỉ thị `ssl_*` cho listener Nginx công khai.
- Outbound: `proxy_ssl_protocols`, `proxy_ssl_ciphers`, `proxy_ssl_server_name`, `proxy_ssl_verify` cho HTTPS upstream.
- Nếu Nginx đứng sau CDN kết thúc TLS, client Internet có thể thỏa thuận TLS với **CDN**, không trực tiếp với Nginx origin. Chính sách Nginx chỉ điều khiển chặng TLS mà Nginx thực sự tham gia.

Ví dụ: client dùng TLS 1.3 tới Nginx, trong khi Nginx dùng TLS 1.2 tới backend là **có thể xảy ra**; hai phiên TLS không phải cùng một kết nối, và Nginx không chuyển tiếp nguyên handshake đầu vào sang backend trong chế độ HTTP reverse proxy thông thường.

## 3. TLS handshake thỏa thuận những gì?

### 3.1. Các bước khái quát

Một handshake TLS hiện đại có thể được hình dung như sau:

~~~text
Client                                    Nginx HTTPS server
  │ ClientHello: versions, cipher suites, groups, SNI,
  │              signature algorithms, ALPN ...
  ├───────────────────────────────────────────────>│
  │                                                │
  │ ServerHello: selected version, cipher,
  │              key-share / tham số liên quan
  │<───────────────────────────────────────────────┤
  │                                                │
  │ Certificate + chứng minh sở hữu khóa
  │<───────────────────────────────────────────────┤
  │                                                │
  │ Kiểm tra CA, hostname, thời hạn chứng chỉ
  │ Tính khóa phiên và hoàn tất handshake
  │<══════════ traffic mã hóa hai chiều ══════════>│
  │                                                │
  │ GET / HTTP/1.1 hoặc HTTP/2 request
  ├───────────────────────────────────────────────>│
~~~

Đây là **sơ đồ khái quát**; thứ tự và cấu trúc bản tin cụ thể khác giữa TLS 1.2 và TLS 1.3. HTTP chỉ được xử lý sau khi các điều kiện TLS cần thiết đã hoàn thành.

### 3.2. Bốn nhóm thông tin cần tách biệt

| Thành phần | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| **Protocol version** | Dùng TLS phiên bản nào? | TLS 1.2, TLS 1.3 |
| **Cipher suite** | Dùng thuật toán bảo vệ bản ghi và thành phần liên quan nào? | TLS_AES_128_GCM_SHA256 |
| **Key exchange / supported groups** | Thiết lập khóa chung qua thuật toán, nhóm nào? | X25519, secp256r1 |
| **Certificate / signature** | Server chứng minh danh tính và ký handshake bằng gì? | Chứng chỉ RSA hoặc ECDSA, CA chain |

Ở TLS 1.2, tên bộ mã hóa thường gắn cả thông tin trao đổi khóa/chứng thực, ví dụ `ECDHE-RSA-AES128-GCM-SHA256`. Ở TLS 1.3, tên cipher suite chủ yếu mô tả AEAD và hash; trao đổi khóa và thuật toán chữ ký được thương lượng **riêng**, không còn diễn giải từ tên suite theo cách của TLS 1.2.

Vì thế, không thể “chỉ chọn vài cipher mạnh” là xong nếu client không hỗ trợ nhóm key exchange hoặc không chấp nhận chữ ký/chứng chỉ của server.

### 3.3. SNI và ALPN không phải cipher suite

- **SNI** (*Server Name Indication*) cho server biết hostname client muốn truy cập trong TLS handshake, giúp Nginx chọn virtual host/certificate phù hợp.
- **ALPN** thỏa thuận giao thức ứng dụng trên TLS, ví dụ `http/1.1` hoặc `h2`.
- **HTTP Host**/HTTP/2 `:authority` là thông tin định tuyến HTTP, xuất hiện ở tầng ứng dụng sau handshake.

TLS version, cipher, SNI, ALPN và Host là những cơ chế liên quan nhưng khác nhau. Handshake có thể thành công dù HTTP request sau đó nhận 404 vì Host không khớp virtual host/backend.

## 4. Lựa chọn phiên bản TLS

### 4.1. Chính sách nền tảng cho website/API hiện đại

Đối với nhiều dịch vụ public hiện nay, lựa chọn nền tảng hợp lý là:

~~~nginx
ssl_protocols TLSv1.2 TLSv1.3;
~~~

Ý nghĩa:

- **TLS 1.3** được ưu tiên khi client và Nginx/TLS library cùng hỗ trợ. Giao thức loại bỏ nhiều lựa chọn cũ, giảm số bước handshake trong một số tình huống và dùng tập thuật toán bảo vệ hiện đại.
- **TLS 1.2** giữ khả năng tương thích với nhiều client chưa hỗ trợ TLS 1.3, miễn chúng vẫn hỗ trợ những cipher suite/thuật toán an toàn mà server cho phép.
- Những phiên bản cũ như TLS 1.0, TLS 1.1 và các giao thức SSL cũ không được đưa vào danh sách.

Đây là **điểm xuất phát để kiểm thử**, không phải bảo đảm rằng mọi client của hệ thống đều tương thích hoặc mọi tiêu chuẩn ngành chấp nhận cùng một chính sách.

### 4.2. Vì sao không mở lại TLS 1.0/1.1 để “cứu” client cũ?

TLS 1.0 và TLS 1.1 đã bị các tiêu chuẩn bảo mật hiện đại ngừng khuyến nghị; cho phép chúng chỉ để phục vụ một thiết bị cũ có thể làm tăng bề mặt tấn công và tạo vấn đề tuân thủ.

Khi phát hiện client không hỗ trợ TLS 1.2, nên:

1. Xác minh thật sự client không hỗ trợ TLS 1.2, hay chỉ thiếu cipher/CA/SNI.
2. Ưu tiên cập nhật hệ điều hành, trình duyệt, SDK, Java runtime hoặc TLS library của client.
3. Nếu cần hỗ trợ tạm thời vì hệ thống không thể thay ngay, đánh giá **một cổng kết nối hoặc gateway riêng biệt, giới hạn nguồn và thời gian**, theo quy trình ngoại lệ bảo mật của tổ chức.
4. Lập kế hoạch loại bỏ compatibility exception và theo dõi lưu lượng sử dụng.

Không hạ chính sách TLS của toàn bộ website công khai chỉ vì một tích hợp legacy chưa được kiểm chứng nguyên nhân.

### 4.3. Vì sao chỉ bật TLS 1.3 cũng có đánh đổi?

~~~nginx
ssl_protocols TLSv1.3;
~~~

Chế độ này phù hợp khi **toàn bộ client đã được kiểm chứng hỗ trợ TLS 1.3** và yêu cầu sản phẩm/chính sách cho phép. Tuy nhiên nhiều thiết bị cũ, Java runtime hoặc thư viện HTTPS nhúng chỉ hỗ trợ TLS 1.2.

Nếu chọn TLS 1.3 only mà không kiểm tra ma trận client, bạn có thể làm gián đoạn ứng dụng mobile đời cũ, đối tác B2B và thiết bị nhúng ngay cả khi trình duyệt trên máy phát triển vẫn chạy tốt.

### 4.4. Bảng chính sách theo đối tượng

| Nhóm hệ thống | Chính sách khởi đầu nên đánh giá | Điều cần kiểm chứng |
|---|---|---|
| Website public và API thông thường | TLS 1.2 + 1.3 | Browser/mobile thực, API clients, scanner |
| Microservice nội bộ đã kiểm soát phiên bản runtime | TLS 1.2 + 1.3 hoặc 1.3 only | Chính sách tổ chức, thư viện, mTLS, certificate |
| B2B với client nhiều thế hệ | TLS 1.2 + 1.3, bộ TLS 1.2 đã kiểm tra | Danh sách SDK/Java/OpenSSL do đối tác dùng |
| Hệ thống legacy không nâng cấp được | Ngoại lệ có phạm vi và thời hạn, nếu được phê duyệt | Rủi ro bảo mật, phân tách mạng, kế hoạch chuyển đổi |
| Yêu cầu tuân thủ đặc thù | Theo tiêu chuẩn/phê duyệt cụ thể | Cipher, thuật toán chữ ký, CA, module mật mã/FIPS |

Không có “danh sách cipher tương thích mọi thứ và vẫn mạnh nhất” cho mọi hoàn cảnh. Tương thích phải được **đo trên client thật** và đối chiếu chính sách bảo mật.

## 5. Cipher suite trong TLS 1.2

### 5.1. Đọc một tên cipher kiểu OpenSSL

Ví dụ:

~~~text
ECDHE-RSA-AES128-GCM-SHA256
│     │   │       │   │
│     │   │       │   └─ Hash liên quan tới TLS 1.2 PRF
│     │   │       └───── Chế độ AEAD GCM
│     │   └───────────── AES khóa 128 bit
│     └───────────────── Xác thực dùng chứng chỉ/khóa RSA
└─────────────────────── Trao đổi khóa ECDHE (ephemeral)
~~~

Đối với TLS 1.2:

- **ECDHE** giúp tạo khóa phiên tạm thời, cung cấp tính chất *forward secrecy* trong điều kiện giao thức được triển khai đúng.
- **RSA/ECDSA** trong tên suite thường liên quan đến loại chữ ký/xác thực server, không đồng nghĩa dùng RSA để mã hóa mọi bản tin ứng dụng.
- **AES-GCM** và **ChaCha20-Poly1305** là những thuật toán bảo vệ dữ liệu theo mô hình AEAD, kết hợp xác thực tính toàn vẹn và bảo mật bản ghi.
- **CBC** là lựa chọn cũ hơn, có lịch sử rủi ro và yêu cầu vận hành cẩn trọng; không mở lại chỉ để tối đa hóa tương thích mà không có đánh giá an toàn.

**Điểm cần phân biệt:** Bộ TLS 1.2 có tên bắt đầu `RSA-...` theo cách đặt tên OpenSSL có thể dùng **RSA key exchange tĩnh**, không cung cấp forward secrecy như ECDHE. Đừng nhầm nó với `ECDHE-RSA-...`, vốn dùng ECDHE cho trao đổi khóa và RSA cho xác thực.

### 5.2. Bộ mã hóa TLS 1.2 minh họa

| Tên OpenSSL của TLS 1.2 suite | Đặc tính chính | Khi nào dùng |
|---|---|---|
| `ECDHE-RSA-AES128-GCM-SHA256` | ECDHE, RSA, AES-128-GCM | Server có chứng chỉ RSA, client hỗ trợ AEAD |
| `ECDHE-ECDSA-AES128-GCM-SHA256` | ECDHE, ECDSA, AES-128-GCM | Server có chứng chỉ ECDSA thích hợp |
| `ECDHE-RSA-AES256-GCM-SHA384` | ECDHE, RSA, AES-256-GCM | Khi client và chính sách hỗ trợ |
| `ECDHE-ECDSA-AES256-GCM-SHA384` | ECDHE, ECDSA, AES-256-GCM | Tương tự với chứng chỉ ECDSA |
| `ECDHE-RSA-CHACHA20-POLY1305` | ECDHE, RSA, ChaCha20-Poly1305 | Hữu ích trên client không có tăng tốc AES, nếu thư viện hỗ trợ |
| `ECDHE-ECDSA-CHACHA20-POLY1305` | ECDHE, ECDSA, ChaCha20-Poly1305 | Tương tự với chứng chỉ ECDSA |

Không phải mọi binary Nginx/OpenSSL đều nhận tất cả những tên này. Ví dụ bản OpenSSL cũ có thể thiếu ChaCha20-Poly1305; khi đó cấu hình có tên cipher không được hỗ trợ có thể làm `nginx -t` thất bại hoặc không mang lại suite như mong đợi.

### 5.3. Chọn chính sách thay vì chấp nhận mọi suite “HIGH”

Một cấu hình cũ thường gặp:

~~~nginx
ssl_ciphers HIGH:!aNULL:!MD5;
~~~

Biểu thức này mang tính nhóm, để thư viện TLS chọn nhiều suite theo định nghĩa `HIGH` của thư viện đang dùng. Tập kết quả có thể thay đổi theo OpenSSL version, security level và chính sách của hệ điều hành. Nó **không nói rõ** người vận hành muốn ECDHE + AEAD nào.

Với TLS 1.2 có client đủ mới, một allowlist dễ kiểm toán hơn là:

~~~nginx
ssl_ciphers 'ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384';
~~~

**Lưu ý về cú pháp:** Nginx nhận `ssl_ciphers` là **một tham số chuỗi**, các tên cipher trong đó ngăn cách bằng dấu `:`. Không chia danh sách thành nhiều tham số chuỗi được đặt cạnh nhau rồi coi đó là phép nối string; hãy viết một chuỗi duy nhất như ví dụ trên và ví dụ hoàn chỉnh ở mục 7.

Thao tác đúng với allowlist phải vừa đảm bảo những bộ mã hóa yếu không được đưa vào, vừa có ít nhất một cipher tương thích với loại chứng chỉ RSA/ECDSA mà server đang cài.

### 5.4. Bảo mật không chỉ là số bit lớn hơn

Không phải “AES-256 luôn nhanh và tốt hơn AES-128 trong mọi hoàn cảnh”, hay “ChaCha20 luôn tốt hơn AES-GCM”. Các yếu tố gồm:

- Chính sách bảo mật và tiêu chuẩn tuân thủ;
- Tăng tốc AES phần cứng trên client/server;
- Hiệu năng CPU, latency, throughput;
- Loại certificate và signature algorithms;
- Hỗ trợ OpenSSL/TLS library, hệ điều hành, trình duyệt;
- Yêu cầu FIPS hoặc giới hạn thuật toán theo ngành.

Với nhiều workload, AES-128-GCM và ChaCha20-Poly1305 đều có thể là lựa chọn hợp lý. Không tự hạ an toàn để tối ưu vài mili giây nếu chưa đo.

## 6. TLS 1.3: khác biệt quan trọng về cipher và thuật toán

### 6.1. Tên cipher suite TLS 1.3

Ví dụ những TLS 1.3 suites thường gặp:

~~~text
TLS_AES_128_GCM_SHA256
TLS_AES_256_GCM_SHA384
TLS_CHACHA20_POLY1305_SHA256
~~~

TLS 1.3 không dùng cùng cách biểu diễn `ECDHE-RSA-AES128-GCM-SHA256` như TLS 1.2. Trao đổi khóa/nhóm và chữ ký được thương lượng ở các trường khác của handshake.

Đặc điểm thiết kế quan trọng:

- TLS 1.3 loại bỏ nhiều cơ chế legacy, tập trung vào thuật toán AEAD.
- Không còn sử dụng static RSA key exchange như một lựa chọn trong cipher suite.
- Các biến thể PSK/session resumption và key exchange có quy tắc riêng; không coi mọi phiên nối lại là một full handshake mới.
- Thuật toán chữ ký/chứng chỉ vẫn phải được hai đầu hỗ trợ, nhưng không được quyết định chỉ bằng tên TLS 1.3 cipher suite.

### 6.2. ssl_ciphers không điều khiển TLS 1.3 theo cùng cách

Đây là một lỗi cấu hình rất thường gặp:

~~~nginx
ssl_protocols TLSv1.2 TLSv1.3;
ssl_ciphers 'ECDHE-RSA-AES128-GCM-SHA256';
~~~

Câu lệnh `ssl_ciphers` được dùng để cấu hình cipher suites ở TLS 1.2 và cũ hơn theo cơ chế thư viện TLS. **Không nên suy ra rằng TLS 1.3 chỉ cho phép suite TLS 1.2 vừa liệt kê**.

TLS 1.3 sử dụng nhóm cipher suites và cơ chế cấu hình riêng của thư viện TLS. Trong môi trường có Nginx/OpenSSL hỗ trợ, có thể dùng tùy chọn mở rộng thông qua `ssl_conf_command` để truyền lệnh cấu hình TLS tới OpenSSL; nhưng việc hỗ trợ phụ thuộc phiên bản Nginx, phiên bản/build OpenSSL và policy hệ thống.

Ví dụ **chỉ khi đã xác minh khả năng hỗ trợ**, không phải yêu cầu phải đặt trên mọi server:

~~~nginx
# Cần Nginx/OpenSSL hỗ trợ ssl_conf_command và Ciphersuites.
ssl_conf_command Ciphersuites
    TLS_AES_128_GCM_SHA256:TLS_AES_256_GCM_SHA384:TLS_CHACHA20_POLY1305_SHA256;
~~~

Nếu môi trường không hỗ trợ hoặc điều kiện tuân thủ khác, đừng sao chép nguyên. Trong nhiều triển khai, giữ **TLS 1.3 defaults của thư viện hiện đại, đã được kiểm soát** là cách đơn giản và dễ duy trì hơn việc tùy chỉnh từng suite. Test bằng handshake thật để biết server đã cho phép gì.

### 6.3. Supported groups và chữ ký vẫn có thể làm handshake thất bại

TLS 1.3 có thể hỗ trợ các nhóm như `X25519` hoặc `secp256r1`, tùy TLS library và policy. Không phải mọi client đều hỗ trợ mọi nhóm.

Nginx có chỉ thị `ssl_ecdh_curve` để điều khiển tập nhóm/đường cong trong những môi trường thích hợp. Tuy nhiên, cấu hình sai danh sách có thể loại bỏ giao điểm với client. **Không giới hạn supported groups theo một danh sách tùy tiện** khi không có yêu cầu cụ thể và ma trận thử nghiệm.

Ví dụ:

~~~nginx
# Không bắt buộc nếu default của thư viện đáp ứng chính sách.
ssl_ecdh_curve auto;
~~~

Cũng cần xét chứng chỉ RSA/ECDSA, thuật toán chữ ký, chuỗi chứng chỉ, thời gian hiệu lực và danh sách CA. Có hỗ trợ TLS 1.3 ở cả client/server **không tự chứng minh** handshake sẽ hoàn tất.

## 7. Cấu hình HTTPS Nginx hoàn chỉnh cho môi trường lab

Đây là **một cấu hình độc lập** minh họa HTTPS public với TLS 1.2 và TLS 1.3, lựa chọn TLS 1.2 AEAD/ECDHE và reverse proxy tới backend HTTP nội bộ. Không chèn nguyên khối vào `http` của Nginx hiện có.

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    upstream app_backend {
        server 127.0.0.1:9000;
    }

    # HTTP canonical redirect: dùng hostname đích cố định.
    server {
        listen 80;
        server_name app.example.test;
        return 301 https://app.example.test$request_uri;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        # Chứng chỉ và private key tương ứng, đường dẫn cần thay.
        ssl_certificate     /etc/nginx/tls/app.example.test/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app.example.test/privkey.pem;

        # Phiên bản TLS phía client -> Nginx.
        ssl_protocols TLSv1.2 TLSv1.3;

        # TLS 1.2: một giá trị chuỗi chứa các suites ECDHE + AEAD.
        ssl_ciphers 'ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384:ECDHE-ECDSA-CHACHA20-POLY1305:ECDHE-RSA-CHACHA20-POLY1305';

        # Ảnh hưởng ưu tiên cipher của TLS 1.2, không phải cách chọn TLS 1.3.
        ssl_prefer_server_ciphers off;

        ssl_session_cache shared:SSL:10m;
        ssl_session_timeout 10m;
        ssl_session_tickets off;

        # Không dùng 0-RTT khi chưa đánh giá rủi ro replay.
        ssl_early_data off;

        location / {
            proxy_pass http://app_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        }
    }
}
~~~

### 7.1. Điều kiện để cấu hình hoạt động

1. Thay `app.example.test` bằng hostname thật, bản ghi DNS phù hợp và chứng chỉ có SAN cho hostname đó.
2. Cập nhật đường dẫn `fullchain.pem` và `privkey.pem` thành file thực, quản lý private key an toàn. Không dùng chứng chỉ self-signed ở public production nếu client không tin CA đó.
3. Backend phải có service lắng nghe `127.0.0.1:9000` và phục vụ Host mà Nginx gửi; nếu không, TLS vẫn có thể hoạt động nhưng request nhận `502` hoặc `404`.
4. Phải có quyền dùng cổng 80/443 và tránh xung đột listener/vhost trong cấu hình hiện có.
5. OpenSSL/Nginx đang chạy phải hỗ trợ TLS 1.3 và các TLS 1.2 suites được liệt kê. Nếu chưa hỗ trợ ChaCha20-Poly1305 hoặc TLS 1.3, không cố giữ nguyên danh sách rồi bỏ qua lỗi `nginx -t`.
6. Cấu hình sử dụng certificate đơn. Nếu chỉ có certificate RSA, những suites `ECDHE-ECDSA-*` không được chọn cho phiên tương ứng; với certificate ECDSA thì ngược lại. Hai nhóm được liệt kê để làm rõ khả năng cung cấp nhiều loại chứng chỉ.
7. Đoạn `ssl_session_tickets off` là một lựa chọn giảm phụ thuộc vào quản lý khóa ticket; nó cũng ảnh hưởng khả năng session resumption tùy giao thức và phiên bản. Cần cân nhắc hiệu năng/đồng bộ cấu hình ở hệ thống nhiều replica.

**Phạm vi:** Đây là cấu hình minh họa chính sách TLS, chưa bao gồm các yêu cầu vận hành riêng như OCSP, mTLS, HTTP/2, HTTP/3, HSTS, kiểm soát quyền truy cập và reload certificate tự động. Không xem nó là bản hardening hoàn chỉnh cho mọi hệ thống.

### 7.2. Vì sao redirect dùng hostname cố định?

~~~nginx
return 301 https://app.example.test$request_uri;
~~~

Đích cố định tránh lấy Host tùy ý từ client để tạo redirect canonical. Nếu dùng `https://$http_host$request_uri` thiếu kiểm soát, attacker có thể lợi dụng Host header để tạo URL ngoài ý muốn. Khi hệ thống có nhiều hostname hợp lệ, phải thiết kế mapping cho từng hostname hoặc virtual host riêng.

### 7.3. Có cần ssl_prefer_server_ciphers on không?

~~~nginx
ssl_prefer_server_ciphers on;
~~~

Với TLS 1.2, cấu hình này hướng ưu tiên chọn cipher theo thứ tự phía server trong những điều kiện áp dụng. Đặt `off` để sử dụng ưu tiên của client là một lựa chọn khác.

Không có đáp án duy nhất cho mọi hệ thống. Nếu bạn ép thứ tự server ưu tiên AES-GCM trước ChaCha20, một số client không có tăng tốc AES phần cứng có thể hoạt động kém hơn lựa chọn của chúng. Quyết định dựa trên chính sách, benchmark và danh sách client, thay vì xem `on` tự động an toàn hơn.

## 8. RSA, ECDSA và khả năng tương thích chứng chỉ

### 8.1. Vì sao hai client TLS 1.2 có thể chọn cipher khác nhau?

Giả sử Nginx chỉ có certificate ECDSA. Client cũ chỉ chấp nhận certificate RSA với bộ mã hóa TLS 1.2 loại `ECDHE-RSA-*`. Dù cả hai hỗ trợ TLS 1.2, chúng có thể **không có cấu hình xác thực/chữ ký chung**, dẫn đến handshake thất bại.

Ngược lại, certificate RSA có thể phù hợp với nhiều client TLS 1.2 còn được hỗ trợ, trong khi một certificate ECDSA có thể có hiệu năng/chữ ký nhỏ hơn trong một số trường hợp nhưng bị giới hạn bởi hỗ trợ của client.

### 8.2. Cấp cả RSA và ECDSA khi cần

Nginx hỗ trợ khai báo nhiều cặp certificate/key thuộc các loại tương ứng trong những phiên bản/thư viện thích hợp:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/rsa-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/rsa-privkey.pem;

    ssl_certificate     /etc/nginx/tls/ecdsa-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/ecdsa-privkey.pem;

    ssl_protocols TLSv1.2 TLSv1.3;

    # Cấu hình cipher/route ứng dụng theo chính sách chung.
}
~~~

Nginx/TLS library có thể chọn loại certificate phù hợp với khả năng client, SNI và thuật toán được thỏa thuận. Tuy nhiên cần kiểm tra **cả hai chuỗi chứng chỉ**, quyền key, thời hạn và tên SAN; không chỉ thử trình duyệt mới.

Hỗ trợ nhiều certificate khác loại của Nginx có các yêu cầu phiên bản OpenSSL. Nếu bản dựng quá cũ, hãy kiểm tra khả năng hỗ trợ và cập nhật thay vì giả định mọi binary đều có chức năng giống nhau.

### 8.3. Không nhầm chữ ký certificate và TLS cipher

- Certificate RSA không có nghĩa TLS 1.3 dùng “static RSA key exchange”.
- TLS 1.3 có thể dùng certificate RSA để xác thực, trong khi trao đổi khóa bảo mật vẫn theo cơ chế TLS 1.3.
- Với TLS 1.2, lựa chọn `ECDHE-RSA-*` nghĩa là trao đổi khóa ECDHE và xác thực RSA; không đồng nghĩa `RSA-*` kiểu key exchange tĩnh.
- Các chính sách CA, RSA key length, ECDSA curves, signature algorithms cần được đánh giá riêng theo tiêu chuẩn bảo mật của tổ chức.

## 9. Virtual host, SNI và ssl_protocols: nơi đặt cấu hình cũng quan trọng

### 9.1. Một IP có thể phục vụ nhiều hostname

Ví dụ:

~~~text
198.51.100.10:443
       ├── SNI app.example.test   → certificate/app config A
       ├── SNI api.example.test   → certificate/app config B
       └── SNI thiếu/khác         → default TLS server
~~~

TLS handshake bắt đầu **trước** khi Nginx đọc HTTP Host. Vì vậy, các thuộc tính của listener/default TLS server có thể ảnh hưởng đến handshake trước thời điểm SNI được xử lý đầy đủ.

Với `ssl_protocols`, tài liệu Nginx nhấn mạnh cần cân nhắc đặt danh sách protocol trên **default server** của listener, vì danh sách phiên bản giao thức được TLS library xem xét rất sớm trong handshake. Đừng giả định mỗi virtual host trên cùng IP:port hoàn toàn độc lập về mọi quyết định protocol từ byte đầu tiên.

### 9.2. Phân biệt default_server và server_name

~~~nginx
server {
    listen 443 ssl default_server;
    server_name _;
    ssl_certificate     /etc/nginx/tls/default-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/default-privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
}

server {
    listen 443 ssl;
    server_name app.example.test;
    ssl_certificate     /etc/nginx/tls/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app-privkey.pem;
}
~~~

Đây là ví dụ cấu trúc, chưa đủ để triển khai như một website hoàn chỉnh; cần location/response và chính sách TLS đồng bộ.

- `default_server` chọn server mặc định trên một listener cụ thể.
- `server_name _;` là một tên quy ước, **không phải wildcard bắt tất cả hostname**.
- Client không gửi SNI có thể được trình bày certificate mặc định hoặc bị xử lý theo chính sách riêng.
- Những client SNI cũ/không hỗ trợ SNI có thể không chọn đúng certificate trên một IP dùng chung, dù cùng hỗ trợ TLS 1.2.

Với nhu cầu từ chối handshake cho host không hợp lệ, có thể xem `ssl_reject_handshake` trong phiên bản Nginx hỗ trợ và thiết kế default server phù hợp. Không sao chép chỉ thị này vào hệ thống cũ mà chưa thử `nginx -t`.

### 9.3. SNI đúng chưa đủ cho HTTP route

Giả sử SNI và certificate là `app.example.test`, nhưng request HTTP bên trong TLS có `Host: other.example.test`. Backend/virtual host có thể trả 400/404/421 tùy cấu hình và chính sách authority. Không sửa bằng cách hạ TLS version.

Khi gỡ lỗi, tách:
1. Kết nối TCP được mở tới đâu?
2. SNI nào được gửi?
3. Nginx trình certificate nào?
4. Protocol/cipher nào được chọn?
5. HTTP Host/authority và location nào được xử lý?

## 10. HTTPS giữa Nginx và upstream là chính sách độc lập

### 10.1. Chỉ thị proxy_ssl_* thay vì ssl_* inbound

Giả sử frontend nhận TLS 1.2/1.3 ở cổng 443, nhưng phải proxy tới backend HTTPS tại cổng 8443.

Khai báo ở ngữ cảnh `http`:

~~~nginx
upstream secure_backend {
    server 10.20.0.11:8443;
    server 10.20.0.12:8443;
}
~~~

Trong virtual host frontend:

~~~nginx
location /api/ {
    proxy_pass https://secure_backend;

    # HTTP Host để backend chọn virtual host.
    proxy_set_header Host app.internal.test;
    proxy_set_header X-Forwarded-Proto $scheme;

    # TLS dành cho kết nối Nginx -> backend.
    proxy_ssl_protocols TLSv1.2 TLSv1.3;
    proxy_ssl_ciphers 'ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384';

    proxy_ssl_server_name on;
    proxy_ssl_name app.internal.test;

    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
    proxy_ssl_verify_depth 2;
}
~~~

Các chỉ thị phục vụ những nhiệm vụ riêng:

| Chỉ thị | Mục đích |
|---|---|
| `ssl_protocols` | Phiên bản TLS trên kết nối client → Nginx |
| `proxy_ssl_protocols` | Phiên bản TLS trên kết nối Nginx → upstream |
| `ssl_ciphers` | Chính sách cipher TLS 1.2 và cũ hơn ở inbound theo cơ chế SSL module |
| `proxy_ssl_ciphers` | Chính sách cipher ở upstream theo cơ chế HTTP proxy SSL |
| `proxy_ssl_server_name on` | Gửi SNI khi Nginx kết nối HTTPS upstream |
| `proxy_ssl_name` | Tên dùng cho SNI/xác minh hostname upstream |
| `proxy_ssl_verify on` | Bật xác minh certificate của backend |
| `proxy_ssl_trusted_certificate` | Cung cấp CA tin cậy cho xác minh upstream |
| `proxy_set_header Host` | HTTP Host dùng để chọn virtual host của backend |

**Lưu ý:** `proxy_ssl_ciphers` không phải cách đặt lại toàn bộ TLS 1.3 cipher suite một cách tương đương `proxy_ssl_protocols`. TLS 1.3 vẫn chịu cơ chế ciphersuite của TLS library. Nếu cần điều khiển đặc thù, kiểm tra rõ tính năng/bản dựng và xác minh bằng TLS handshake đến upstream.

### 10.2. Vì sao HTTPS upstream vẫn có thể lỗi dù client vào được frontend?

Các nguyên nhân:

- Nginx outbound chỉ chấp nhận TLS 1.3 nhưng backend chỉ hỗ trợ TLS 1.2.
- Backend dùng certificate cho `app.internal.test` còn SNI/tên verify bị đặt thành `secure_backend`.
- CA nội bộ không được khai báo hoặc certificate chain sai.
- Một replica backend dùng certificate RSA/ECDSA khác và không tương thích với TLS policy.
- Backend chỉ chấp nhận một nhóm cipher TLS 1.2 khác với `proxy_ssl_ciphers`.
- Cả hai phía TLS đều thành công nhưng Host HTTP sai, khiến backend trả 404.

Không giải quyết tất cả các lỗi này bằng cách hạ `ssl_protocols` của listener public: đó là **chặng TLS khác**.

### 10.3. Chứng chỉ client (mTLS) là chiều bổ sung

Nếu backend yêu cầu mTLS, Nginx có thể cần `proxy_ssl_certificate` và `proxy_ssl_certificate_key` để trình certificate client của chính Nginx. Đây là chính sách **xác thực Nginx với backend**, khác với `ssl_client_certificate` và `ssl_verify_client` khi Nginx yêu cầu client public trình chứng chỉ.

Mở TLS 1.2/1.3 không tự cung cấp mTLS. Cần phối hợp CA, certificate identity, rotation và quyền truy cập theo thiết kế.

## 11. Kiểm tra môi trường trước khi chỉnh TLS

### 11.1. Xem bản Nginx và thư viện TLS

~~~bash
nginx -V
openssl version -a
~~~

`nginx -V` giúp biết phiên bản Nginx, build flags và thông tin TLS library liên quan. `openssl version -a` cho biết phiên bản của công cụ OpenSSL đang gọi trong shell.

**Hai giá trị có thể khác nhau:** Một binary Nginx có thể được build/link với thư viện TLS khác bản OpenSSL command line mà máy đang sử dụng. Không suy khả năng TLS 1.3 của Nginx chỉ từ việc CLI `openssl` có tùy chọn `-tls1_3`.

Nên kiểm tra tài liệu cho **bản Nginx và thư viện TLS thực đang chạy**, kể cả chính sách mật mã/FIPS của hệ điều hành. Những bản Nginx/OpenSSL cũ có thể không hỗ trợ TLS 1.3 hoặc chỉ thị mới.

### 11.2. Xem các TLS 1.2 cipher mà OpenSSL CLI biết

~~~bash
openssl ciphers -v 'ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES128-GCM-SHA256'
~~~

Lệnh này hữu ích để biết **CLI OpenSSL** nhận các cipher names và thông tin tương ứng. Nó không thay thế handshake với Nginx và không chứng minh certificate/cipher đã được negotiated trong runtime server.

Không nhầm danh sách `openssl ciphers` theo TLS 1.2 với danh sách TLS 1.3 thực sự được bật; tùy phiên bản OpenSSL, công cụ có tham số riêng và có thể hiển thị nhiều giao thức khác nhau.

### 11.3. Kiểm tra cú pháp và bản cấu hình đọc từ đĩa

~~~bash
sudo nginx -t
sudo nginx -T
~~~

- `nginx -t` kiểm tra syntax, cipher string được chấp nhận theo cấu hình/bản dựng và khả năng đọc một số file.
- `nginx -T` hiển thị các tệp `include` đã đọc và nội dung cấu hình có hiệu lực ở cấp khai báo.

**Không coi `nginx -t` thành công là đủ chứng minh mọi client kết nối được.** Nó không tự kiểm tra ma trận TLS client, SNI, chain CA, ALPN hay TLS handshake đến backend thật.

`nginx -T` có thể in đường dẫn secret và giá trị nhạy cảm, không đăng nguyên dump lên kênh công khai.

## 12. Test TLS version, cipher suite và certificate bằng OpenSSL

### 12.1. Thử đúng SNI và hostname

Nếu Nginx đang lắng nghe cổng 443 trên máy thử:

~~~bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error \
  -brief
~~~

Ý nghĩa:

- `-connect` quyết định nơi kết nối TCP.
- `-servername` gửi SNI đúng hostname.
- `-verify_hostname` yêu cầu kiểm tra certificate đúng hostname (khi phiên bản CLI hỗ trợ).
- `-verify_return_error` khiến lỗi xác minh certificate không bị bỏ qua.
- `-brief` hiển thị thông tin handshake rút gọn trên các bản OpenSSL hỗ trợ.

Nếu certificate do CA nội bộ ký, thêm `-CAfile /path/to/trusted-ca.pem` để công cụ biết CA tin cậy. Với certificate công khai, hệ thống cần trust store đầy đủ.

### 12.2. Ép TLS 1.2

~~~bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername app.example.test \
  -tls1_2 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -brief
~~~

Kiểm tra negotiated protocol thực tế là TLS 1.2 và cipher thuộc allowlist tương ứng. Nếu thất bại, kiểm tra OpenSSL CLI, certificate, SNI, suite và error log, không kết luận ngay “TLS 1.2 bị tắt”.

### 12.3. Ép TLS 1.3

~~~bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername app.example.test \
  -tls1_3 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -brief
~~~

`-tls1_3` yêu cầu OpenSSL CLI có hỗ trợ TLS 1.3. Nếu CLI không nhận tham số, phải dùng client thử hiện đại hơn; lỗi `unknown option` không chứng minh Nginx không hỗ trợ TLS 1.3.

Với mục tiêu kiểm tra TLS 1.3 chỉ cho phép một suite cụ thể, trên các bản OpenSSL hỗ trợ có thể dùng `-ciphersuites`:

~~~bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername app.example.test \
  -tls1_3 \
  -ciphersuites TLS_AES_128_GCM_SHA256 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -brief
~~~

Một suite không thỏa thuận được có thể do Nginx, OpenSSL policy, nhóm trao đổi khóa/chữ ký hoặc cấu hình certificate; xem error chi tiết trước khi kết luận.

### 12.4. Thử TLS 1.2 với một cipher cụ thể

Với server có chứng chỉ RSA tương thích:

~~~bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername app.example.test \
  -tls1_2 \
  -cipher ECDHE-RSA-AES128-GCM-SHA256 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -brief
~~~

Nếu server chỉ có ECDSA cert hoặc client bị policy chặn suite đó, handshake có thể thất bại dù TLS 1.2 vẫn được bật. Đừng test cipher RSA rồi quy kết toàn bộ TLS 1.2 không hoạt động.

### 12.5. Test âm: giao thức cũ phải bị từ chối

Nếu CLI OpenSSL vẫn có khả năng thử TLS 1.1:

~~~bash
openssl s_client \
  -connect 127.0.0.1:443 \
  -servername app.example.test \
  -tls1_1
~~~

Với chính sách chỉ `TLSv1.2 TLSv1.3`, handshake TLS 1.1 **được kỳ vọng thất bại**. Tuy nhiên, nếu OpenSSL CLI tự chặn TLS 1.1 trước khi gửi request, kết quả đó chưa chứng minh server đã từ chối; cần dùng công cụ kiểm tra tương thích có khả năng thử giao thức cũ một cách được phép và an toàn trên staging.

Không bật lại TLS 1.1 production chỉ để “thử được lệnh”.

### 12.6. Không coi -k là bằng chứng HTTPS an toàn

Một lệnh kiểu:

~~~bash
curl -k https://app.example.test/
~~~

có thể giúp phân biệt lỗi verify certificate với lỗi khác trong **lab có kiểm soát**, nhưng `-k` bỏ qua xác minh certificate và không chứng minh server có danh tính đúng. Phép kiểm tra đạt yêu cầu phải có certificate/hostname/trust chain hợp lệ, không dựa vào bypass.

## 13. Kiểm tra từ phía client bằng curl

Khi DNS public chưa trỏ về máy thử, `curl --resolve` giúp đặt IP kết nối nhưng giữ hostname/SNI của URL:

~~~bash
curl -v --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/
~~~

Nếu dùng private CA, có thể bổ sung `--cacert /path/to/trusted-ca.pem`.

### 13.1. Ép TLS 1.2 đúng một phiên bản

~~~bash
curl -v \
  --resolve app.example.test:443:127.0.0.1 \
  --tlsv1.2 --tls-max 1.2 \
  https://app.example.test/
~~~

### 13.2. Ép TLS 1.3 đúng một phiên bản

~~~bash
curl -v \
  --resolve app.example.test:443:127.0.0.1 \
  --tlsv1.3 --tls-max 1.3 \
  https://app.example.test/
~~~

Một số bản curl/libcurl cũ không có `--tls-max` hoặc không hỗ trợ TLS 1.3. **`--tlsv1.2` một mình có thể chỉ đặt phiên bản tối thiểu**, không nhất thiết ép phiên bản đúng 1.2; muốn kiểm tra chính xác thì dùng giới hạn tối đa phù hợp, nếu client hỗ trợ.

Đọc output verbose để xác nhận protocol/cipher thực được negotiated, certificate verify và HTTP response. Nếu nhận 502 sau khi TLS inbound thành công, chuyển sang kiểm tra HTTPS/HTTP upstream và backend; không đổ lỗi cho cipher inbound.

### 13.3. Kiểm tra ALPN khi cần HTTP/2

Trình duyệt dùng HTTP/2 qua HTTPS cần ALPN và cấu hình HTTP/2 phù hợp. TLS 1.3 **không tự bật HTTP/2**; TLS 1.2 cũng có thể vận chuyển HTTP/2 trong những điều kiện giao thức/cipher tương ứng.

Cấu hình HTTP/2 của Nginx thay đổi theo phiên bản: các bản hiện đại có thể dùng `http2 on;` trong `server`, trong khi cấu hình cũ dùng tham số `http2` ở `listen`. Luôn đối chiếu bản Nginx trước khi chỉnh, tránh lẫn lỗi ALPN với lỗi cipher.

## 14. Ghi log TLS đã thỏa thuận

Một log format cho môi trường kiểm thử, đặt trong `http`:

~~~nginx
log_format tls_audit
    'time=$time_iso8601 client=$remote_addr '
    'server=$server_name sni="$ssl_server_name" '
    'protocol=$ssl_protocol cipher="$ssl_cipher" '
    'session_reused=$ssl_session_reused '
    'status=$status upstream="$upstream_addr" '
    'request="$request" rt=$request_time';
~~~

Và đặt trong `server` hoặc `location`:

~~~nginx
access_log /var/log/nginx/tls-audit.log tls_audit;
~~~

Các giá trị đáng chú ý:

| Biến | Ý nghĩa |
|---|---|
| `$ssl_protocol` | TLS version của **kết nối client → Nginx** |
| `$ssl_cipher` | Cipher suite được negotiated ở inbound TLS |
| `$ssl_server_name` | Tên SNI mà client cung cấp, nếu có |
| `$ssl_session_reused` | Thông tin session reuse theo triển khai |
| `$upstream_addr` | Địa chỉ backend mà request HTTP được proxy tới |
| `$status` | Mã HTTP cuối cho request được log |

**Quan trọng:** Nếu TLS handshake thất bại **trước khi Nginx nhận được HTTP request**, bạn có thể không thấy dòng access log ứng với kết nối đó. Lúc này cần `error_log`, metric tầng TLS/load balancer và log phía client. Không suy “không có access log” thành “không ai đã thử kết nối”.

Không ghi toàn bộ query/cookie/token nhạy cảm vào log chỉ để kiểm tra TLS. Nếu dùng `$request`, hãy bảo vệ log và cân nhắc ẩn thông tin nếu URL có secret.

### 14.1. Mẫu đọc log

~~~text
sni="app.example.test" protocol=TLSv1.3 cipher="TLS_AES_128_GCM_SHA256" status=200
sni="app.example.test" protocol=TLSv1.2 cipher="ECDHE-RSA-AES128-GCM-SHA256" status=200
~~~

Các dòng minh họa cho biết **handshake inbound hoàn tất** và có request HTTP được xử lý. Không thể suy ra backend cũng dùng TLS 1.3 từ `$ssl_protocol` ở frontend. Muốn biết outbound TLS, cần phép thử kết nối riêng đến backend hoặc telemetry hỗ trợ ở tầng liên quan.

## 15. Ma trận lỗi và cách phân biệt nguyên nhân

| Triệu chứng | Khả năng | Cách xác minh |
|---|---|---|
| Client báo `protocol version` | Hai bên không có TLS version chung | Ép TLS 1.2/1.3 bằng client phù hợp; xem `ssl_protocols` |
| `no shared cipher` | Không có TLS 1.2 cipher chung hoặc ràng buộc chứng chỉ/thuật toán | Kiểm tra `ssl_ciphers`, RSA/ECDSA, OpenSSL capabilities |
| TLS 1.2 chạy, TLS 1.3 lỗi | Thư viện Nginx/client thiếu TLS 1.3, cấu hình hoặc policy | `nginx -V`, `openssl s_client -tls1_3` |
| TLS 1.3 chạy, client legacy lỗi | Client chỉ hỗ trợ TLS 1.2/1.1 hoặc suite khác | Kiểm tra runtime client, supported versions và cipher |
| Chứng chỉ không đúng hostname | SNI sai, certificate SAN không khớp | `-servername`, `-verify_hostname`, chain/cert của vhost |
| `unknown CA` / certificate verify failed | CA chain thiếu, client chưa tin CA, cert hết hạn | Test verify đúng CA và hostname |
| Nginx `nginx -t` lỗi cipher string | OpenSSL build không nhận cipher/tên suite hoặc syntax sai | Kiểm tra một tham số `ssl_ciphers` và bản TLS library |
| Browser HTTPS tốt, Java cũ lỗi | Java trust store, protocol/cipher, SNI hoặc thuật toán chữ ký | Test chính Java runtime và log TLS client |
| SNI đúng nhưng HTTP 404/421 | HTTP Host/authority/location/backend không khớp | Kiểm tra request HTTP sau handshake |
| Inbound TLS tốt nhưng 502 | Upstream TCP/TLS/Host/timeout lỗi | `error_log`, `proxy_ssl_*` và kiểm tra backend |
| Chỉ một replica Nginx lỗi | Config/cert/OpenSSL khác nhau giữa các node | So binary, cert chain, config và kết quả handshake |
| TLS 1.2 cipher không đạt policy dù đã đặt `ssl_ciphers` | Một vhost/default server khác, policy của thư viện, proxy ở trước | So SNI, negotiated cipher và tầng TLS thực |
| Không thấy access log cho client lỗi TLS | Handshake bị dừng trước HTTP request | Xem error log, CDN/LB và phép thử `s_client` |
| Một số HTTP/2 client lỗi | ALPN/HTTP2 policy, cipher restrictions, thư viện | Kiểm tra negotiated ALPN, protocol và server config |
| Client tải chậm sau thay cipher | Hiệu năng thuật toán trên client/CPU, session resumption, mạng | Benchmark với nhóm client và metric CPU/handshake |

### 15.1. Quy trình điều tra tuần tự

1. Xác định TLS được kết thúc ở **CDN, load balancer hay Nginx**.
2. Ghi nhận client type/version, IP, hostname, thời điểm và thông điệp lỗi không có secret.
3. Kiểm tra Nginx version/TLS library và `nginx -T` ở đúng replica.
4. Test SNI và hostname/certificate bằng `openssl s_client` có verify.
5. Test TLS 1.2 riêng, TLS 1.3 riêng; sau đó kiểm tra từng cipher khi cần.
6. Đọc error log và access log có `$ssl_protocol`, `$ssl_cipher`.
7. Nếu handshake inbound OK nhưng HTTP lỗi, chuyển sang Host, location, upstream TCP/TLS hoặc ứng dụng.
8. Áp dụng thay đổi nhỏ trên staging/canary và lặp lại cùng ma trận thử nghiệm.

Đừng thay đồng thời TLS version, cipher, certificate, HTTP/2 và backend cùng một lần nếu chưa có lý do; như vậy sẽ khó xác định thay đổi nào sửa được lỗi.

## 16. Thiết kế chính sách tương thích và triển khai an toàn

### 16.1. Lập ma trận client trước khi đổi

Ít nhất cần thu thập:

| Nhóm client | Thông tin cần biết | Cách xác minh |
|---|---|---|
| Browser desktop/mobile | OS, browser version, TLS support | Test trên thiết bị/client thật |
| Ứng dụng mobile | SDK/HTTP stack, phiên bản OS tối thiểu | Test trên các release đang có người dùng |
| Java/.NET/Python/Go API client | TLS library/runtime, trust store | Test đúng image hoặc runtime sản xuất |
| Thiết bị IoT/embedded | Protocol/cipher cố định, cert trust | Test thiết bị hoặc firmware thật |
| Đối tác B2B | Endpoint, TLS policy, certificate requirements | Kế hoạch kiểm thử tích hợp cùng đối tác |
| CDN/LB | TLS edge policy và origin policy | Kiểm tra cả hai kết nối |
| Backend nội bộ | TLS server/client, mTLS, SNI/cert | Probe trực tiếp từ môi trường Nginx |

Đối với client cũ, phải xác minh lỗi thuộc **phiên bản TLS**, **cipher**, **certificate**, **SNI** hay **CA**. Tùy nhóm, phương án sửa có thể là cập nhật client trust store thay vì hạ giao thức.

### 16.2. Các bước rollout

1. **Inventory:** liệt kê các client thực đang kết nối và tỷ lệ TLS 1.2/1.3 nếu có telemetry, tách theo hostname/đối tác.
2. **Chính sách:** chọn phiên bản TLS và cipher phù hợp yêu cầu bảo mật; có phê duyệt cho ngoại lệ.
3. **Staging:** kiểm tra full handshake/resumption, RSA/ECDSA, SNI, CA, TLS 1.2/1.3, HTTP/1.1 và HTTP/2.
4. **Canary:** triển khai một nhóm replica hoặc domain thử nghiệm, không áp dụng toàn bộ trước khi có tín hiệu.
5. **Theo dõi:** error log TLS handshake, kết nối thành công, 4xx/5xx HTTP, sự cố client và CPU/latency.
6. **Chuyển tiếp:** tăng phạm vi triển khai khi chỉ số phù hợp; có tiêu chí dừng và cách khôi phục cấu hình/certificate trước đó.
7. **Hoàn tất:** cập nhật tài liệu client minimum requirements, cảnh báo các tích hợp legacy và kế hoạch loại bỏ ngoại lệ.

**Điểm cần nhớ:** rollback chính sách bảo mật không phải là “mở tất cả cipher cũ càng nhanh càng tốt”. Phương án khôi phục phải có phạm vi và sự chấp thuận; ưu tiên sửa client/CA hoặc cô lập gateway legacy.

### 16.3. HSTS và trình duyệt không thể dùng HTTP để cứu HTTPS lỗi

Header:

~~~nginx
add_header Strict-Transport-Security "max-age=300" always;
~~~

chỉ nên bật trên HTTPS khi đã kiểm tra domain/chứng chỉ và chính sách chuyển hướng. HSTS khiến browser ghi nhớ yêu cầu dùng HTTPS trong thời hạn tương ứng; nó **không sửa lỗi TLS handshake**. Nếu HTTPS sai, browser có thể không cho dùng HTTP như đường vòng khi HSTS còn hiệu lực.

Không bật `includeSubDomains`, thời hạn dài hoặc đăng ký preload chỉ vì thấy một cấu hình mẫu, khi chưa kiểm tra tất cả subdomain và quy trình vận hành. Giá trị `300` ở trên chỉ để minh họa rollout thận trọng, không phải chính sách bảo mật lâu dài.

### 16.4. TLS 1.3 0-RTT và replay

TLS 1.3 có cơ chế gửi dữ liệu ứng dụng sớm trong những tình huống nối lại session được cấu hình. **Early data/0-RTT có nguy cơ replay**, nhất là request tạo tác vụ không lũy đẳng như POST thanh toán.

Không bật `ssl_early_data on;` chỉ để giảm latency khi chưa có chính sách xử lý replay, nhận diện `$ssl_early_data` và giới hạn phương thức/tác vụ phù hợp. Trong nhiều ứng dụng, giữ 0-RTT tắt đơn giản và an toàn hơn.

TLS 1.3 **không đồng nghĩa** mọi HTTP POST có thể retry an toàn hoặc data replay không thể xảy ra ở tầng ứng dụng.

### 16.5. HTTP/3 và QUIC

HTTP/3 sử dụng QUIC, dựa trên cơ chế bảo mật của TLS 1.3. Tuy nhiên **bật TLS 1.3 cho HTTPS/TCP không tự bật HTTP/3/QUIC**. HTTP/3 đòi hỏi hỗ trợ build, listener/protocol riêng, UDP/network và kiểm thử client phù hợp.

Nếu triển khai gRPC hoặc WebSocket, cũng phải quan sát ALPN, HTTP version, backend route và timeout; không xem việc cipher mạnh hơn là đủ để bảo đảm luồng ứng dụng hoạt động.

## 17. Bài tập thực hành và đáp án gợi ý

### Bài 1 — Chọn TLS cho website công khai

Một website phục vụ browser hiện đại và một số app mobile vẫn chỉ hỗ trợ TLS 1.2. Nhóm muốn ưu tiên TLS 1.3 nhưng không làm hỏng các app này.

**Gợi ý:** Bắt đầu với `ssl_protocols TLSv1.2 TLSv1.3;`, chọn bộ TLS 1.2 AEAD/ECDHE phù hợp certificate, đo client thật và kiểm tra CA/SNI. Không bật lại TLS 1.0/1.1 chỉ để tăng số client kết nối.

### Bài 2 — TLS 1.2 và TLS 1.3 cipher list

Cấu hình:

~~~nginx
ssl_protocols TLSv1.2 TLSv1.3;
ssl_ciphers 'ECDHE-RSA-AES128-GCM-SHA256';
~~~

**Hỏi:** Có thể kết luận TLS 1.3 chỉ bật duy nhất suite trên không?

**Gợi ý:** Không. `ssl_ciphers` không điều khiển TLS 1.3 theo cơ chế tương đương; TLS 1.3 có nhóm suite và cấu hình của TLS library riêng. Test handshake TLS 1.3 thực tế.

### Bài 3 — RSA và ECDSA

Một server chỉ cài certificate ECDSA; client legacy chỉ chấp nhận RSA certificate/TLS 1.2 suite `ECDHE-RSA-...`.

**Hỏi:** Hai bên đều hỗ trợ TLS 1.2 thì có chắc kết nối được không?

**Gợi ý:** Không. Phải có giao điểm ở thuật toán xác thực/chữ ký và cipher suite. Có thể cân nhắc bổ sung certificate RSA trong Nginx/bản TLS library hỗ trợ sau khi kiểm tra chain và security policy.

### Bài 4 — Chọn cipher suite có forward secrecy

So sánh `ECDHE-RSA-AES128-GCM-SHA256` với một TLS 1.2 suite dùng RSA key exchange tĩnh.

**Gợi ý:** ECDHE cung cấp forward secrecy theo thiết kế; static RSA key exchange không có cùng tính chất. Chọn ECDHE + AEAD thay vì chỉ nhìn chữ RSA xuất hiện trong tên.

### Bài 5 — Đọc cấu hình outbound

~~~nginx
ssl_protocols TLSv1.2 TLSv1.3;

location / {
    proxy_pass https://backend_pool;
}
~~~

**Hỏi:** Có thể khẳng định kết nối Nginx → backend chỉ dùng TLS 1.2/1.3, đã có SNI và xác minh chứng chỉ đúng không?

**Gợi ý:** Không. `ssl_protocols` nói về TLS inbound. Outbound cần xét `proxy_ssl_protocols`, `proxy_ssl_server_name`, `proxy_ssl_name`, `proxy_ssl_verify` và CA phù hợp.

### Bài 6 — Handshake với SNI thiếu

Nginx phục vụ `api.example.test` và `shop.example.test` trên cùng IP:443; client cũ không gửi SNI, báo certificate mismatch.

**Gợi ý:** Client có thể nhận certificate của default TLS server. Kiểm tra SNI, default_server, SAN và phương án hostname/IP riêng nếu bắt buộc hỗ trợ client không SNI; không hạ cipher để chữa lỗi tên chứng chỉ.

### Bài 7 — Dùng curl ép đúng phiên bản

Nhóm chạy:

~~~bash
curl --tlsv1.2 https://app.example.test/
~~~

và kết luận TLS 1.2 hoạt động vì request trả 200.

**Gợi ý:** Trong nhiều phiên bản curl, `--tlsv1.2` đặt mức tối thiểu nên có thể negotiated TLS 1.3. Để thử đúng 1.2, dùng thêm `--tls-max 1.2` khi được hỗ trợ và xác minh verbose output.

### Bài 8 — TLS 1.1 test thất bại

Một công cụ OpenSSL hiện đại từ chối dùng tham số `-tls1_1` vì policy của chính công cụ.

**Hỏi:** Đã đủ chứng minh Nginx không cho TLS 1.1 chưa?

**Gợi ý:** Chưa. Lỗi có thể xảy ra trước khi phát ClientHello. Cần kiểm tra cấu hình thật và phép thử âm từ client có khả năng phát handshake TLS 1.1 trên staging được phép.

### Bài 9 — No shared cipher chỉ trên Java cũ

Nginx hỗ trợ TLS 1.2/1.3, TLS 1.2 chỉ cho phép ECDHE + AES-GCM/ChaCha20. Java runtime cũ báo handshake failure.

**Gợi ý:** Xác minh cipher suites, CA trust store, signature algorithms và JSSE/security policy của runtime đó. Ưu tiên cập nhật Java/thư viện; không tự thêm cipher CBC/static RSA vào toàn bộ website public khi chưa có đánh giá.

### Bài 10 — HSTS bật trước khi HTTPS ổn định

Đội ngũ đặt HSTS một năm với `includeSubDomains` và preload khi một subdomain chưa có certificate hợp lệ.

**Gợi ý:** Đây là rủi ro vận hành lớn. Kiểm tra tất cả subdomain, certificate/redirect, áp dụng HSTS theo từng bước và chỉ mở rộng khi đã xác minh hoàn chỉnh.

### Bài 11 — Lỗi 502 sau khi nâng inbound TLS

Client bắt tay TLS 1.3 thành công với Nginx, nhưng ứng dụng trả 502. Nginx proxy tới backend HTTPS chỉ hỗ trợ TLS 1.2.

**Gợi ý:** Kiểm tra `proxy_ssl_protocols`, SNI, certificate verification và error log upstream. Không hạ `ssl_protocols` của client listener để giải quyết chặng TLS Nginx → backend.

### Bài 12 — Lập ma trận thử tương thích trước rollout

Một API có browser, app Android cũ, đối tác Java 8, backend HTTPS nội bộ và Nginx nhiều replica.

**Yêu cầu:** liệt kê ít nhất tám phép thử trước triển khai.

**Gợi ý:** TLS 1.2 thành công; TLS 1.3 thành công; TLS 1.1 bị từ chối; RSA client TLS 1.2; ECDSA client; SAN/CA chain; SNI đúng/sai; session resumption; ALPN HTTP/2; đúng cipher negotiated; bản Java thực; backend HTTPS version/SNI/cert; cert expiry; một replica khác cấu hình; client qua CDN; HSTS; 0-RTT không bị bật ngoài ý muốn. Đo success/failure và giải thích từng lỗi theo tầng.

## 18. Checklist triển khai

- **Client thật:** đã biết browser, mobile, Java/SDK/thiết bị nào cần TLS 1.2? Có client còn TLS 1.0/1.1 không?
- **Giao thức:** `ssl_protocols TLSv1.2 TLSv1.3;` có được Nginx và TLS library hỗ trợ không?
- **TLS 1.2 suites:** `ssl_ciphers` có chọn ECDHE + AEAD phù hợp RSA/ECDSA certificate và requirements không?
- **TLS 1.3 suites:** đã hiểu chúng không bị giới hạn như TLS 1.2 bằng `ssl_ciphers` và đã test negotiated suite chưa?
- **Thuật toán khác:** nhóm key exchange, signature algorithms, RSA/ECDSA cert có giao điểm với client không?
- **Danh tính:** SNI, hostname SAN, chuỗi CA, certificate validity và private key đã đúng chưa?
- **Virtual host:** default TLS server và phạm vi `ssl_protocols` trên listener đã được rà soát chưa?
- **Upstream:** `proxy_ssl_protocols`, SNI, name verification, CA và Host backend đã được cấu hình riêng chưa?
- **Các giao thức:** HTTP/1.1, HTTP/2, gRPC, WebSocket và CDN origin đã được kiểm tra nếu áp dụng chưa?
- **Bảo mật bổ trợ:** HSTS, session tickets, resumption, 0-RTT và mTLS có chính sách rõ ràng chưa?
- **Observability:** error log handshake, negotiated `$ssl_protocol`/`$ssl_cipher`, thống kê lỗi client đã sẵn chưa?
- **Triển khai:** đã chạy `nginx -t`/`nginx -T`, thử bằng `openssl s_client`/`curl` và có canary/rollback chưa?

## 19. Tổng kết

1. **TLS 1.2 + TLS 1.3** là chính sách khởi đầu phù hợp cho nhiều website/API hiện đại; TLS 1.3 only chỉ nên chọn khi toàn bộ client mục tiêu đã được kiểm chứng. Không mở lại TLS 1.0/1.1 như cách sửa tương thích mặc định.
2. **`ssl_protocols` chọn phiên bản inbound TLS**; `ssl_ciphers` chủ yếu điều khiển TLS 1.2 và cũ hơn. TLS 1.3 có tập cipher suite và cơ chế cấu hình riêng của thư viện TLS.
3. **TLS 1.2 nên ưu tiên ECDHE + AEAD** theo chính sách, cân nhắc loại certificate RSA/ECDSA và đặc tính client; tránh đánh đồng ECDHE-RSA với static RSA key exchange.
4. **Protocol, cipher, supported groups, chữ ký, CA và SNI đều phải tương thích.** Chỉ thấy handshake failure không đủ để kết luận lỗi ở cipher.
5. **HTTPS frontend và HTTPS upstream là hai chặng TLS riêng.** Dùng các chỉ thị `proxy_ssl_*` để bảo đảm protocol, SNI và xác minh certificate ở outbound.
6. **Thử nghiệm bằng negotiated result chứ không chỉ nhìn cấu hình.** `nginx -t` kiểm tra cú pháp; `openssl s_client`, `curl` và log cho biết handshake thật và phạm vi ảnh hưởng.
7. **Tương thích phải được quản lý như một thay đổi sản phẩm.** Inventory client, test matrix, canary, giám sát và rollback có kiểm soát quan trọng hơn việc thêm mọi cipher cũ vào một chuỗi cấu hình.

Chọn TLS version và cipher suite là bài toán cân bằng giữa **mức bảo vệ, khả năng tương thích và tính vận hành**. Một chính sách tốt nêu rõ nhóm client được hỗ trợ, những thuật toán được phép và cách chứng minh bằng handshake thực tế; chính sách đó phải được áp dụng nhất quán trên từng chặng TLS của Nginx, CDN và backend.

**Tài liệu tham khảo chính thức để đối chiếu theo phiên bản Nginx/OpenSSL đang chạy:**

- [Nginx HTTP SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html)
- [Nginx HTTP proxy SSL directives](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_protocols)
- [TLS 1.3 — RFC 8446](https://www.rfc-editor.org/rfc/rfc8446)
- [Deprecating TLS 1.0 and TLS 1.1 — RFC 8996](https://www.rfc-editor.org/rfc/rfc8996)
- [Recommendations for Secure Use of TLS and DTLS — RFC 9325](https://www.rfc-editor.org/rfc/rfc9325)
