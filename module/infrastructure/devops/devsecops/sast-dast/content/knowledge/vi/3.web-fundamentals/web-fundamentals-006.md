# TLS, chứng thư và vị trí kết thúc mã hóa trong kiến trúc ứng dụng

Trong một hệ thống web hiện đại, người dùng thường truy cập `https://app.example.com`, nhưng yêu cầu có thể đi qua CDN, bộ cân bằng tải, API gateway, ingress controller, service mesh rồi mới tới ứng dụng. **Biểu tượng ổ khóa ở trình duyệt chỉ xác nhận phiên HTTPS mà trình duyệt thiết lập với điểm đầu cuối TLS của nó**; dấu hiệu đó không tự chứng minh tất cả kết nối phía sau đều được mã hóa và xác thực đúng.

Đối với module **DEVSECOPS_SAST_DAST**, hiểu TLS và chứng thư là nền tảng để xác định **đâu là đối tượng SAST kiểm tra được từ mã/cấu hình, đâu là hành vi DAST quan sát được ở ứng dụng đang chạy**, cách xác minh cảnh báo sai và cách đưa phép kiểm vào CI/CD. Bài học này thuộc chương **Nền tảng web**, tập trung vào ranh giới tin cậy từ trình duyệt đến backend.

## 1. TLS bảo vệ điều gì và không bảo vệ điều gì?

**TLS (Transport Layer Security)** là giao thức tạo kênh truyền bảo mật giữa hai đầu kết nối. Với HTTPS, HTTP được truyền bên trong kênh TLS.

| Thuộc tính | TLS cung cấp trong phạm vi phiên kết nối | Giới hạn cần nhớ |
|---|---|---|
| **Bảo mật nội dung (confidentiality)** | Mã hóa lưu lượng ứng dụng giữa hai đầu TLS | Bên kết thúc TLS xem được nội dung đã giải mã; không bảo vệ dữ liệu đã lưu hoặc log |
| **Toàn vẹn (integrity)** | Phát hiện việc sửa đổi dữ liệu trên đường truyền trong phiên TLS | Không ngăn bên đầu cuối đã xác thực gửi nội dung không an toàn |
| **Xác thực đầu cuối (authentication)** | Client thông thường xác thực danh tính server thông qua chứng thư và chuỗi tin cậy | Không chứng minh server được viết an toàn; không bảo đảm client đã được xác thực |
| **Chống nghe lén trên đường truyền** | Kẻ quan sát mạng khó đọc được HTTP body, cookie và token trong kênh TLS hợp lệ | Client bị nhiễm mã độc, server bị xâm nhập hoặc proxy kết thúc TLS vẫn có thể thấy dữ liệu |

**HTTPS không tự sửa** các lỗi SQL injection, XSS, Broken Access Control/IDOR hay lộ thông tin qua response. TLS bảo vệ *đường truyền*; SAST và DAST còn phải kiểm tra *logic và xử lý dữ liệu* ở các lớp khác.

### 1.1. TLS, HTTPS và HTTP là ba khái niệm liên quan nhưng khác nhau

- **HTTP** định nghĩa phương thức, URL, header, status và payload như `GET /api/orders` hay `Set-Cookie`.
- **TLS** cung cấp kênh mã hóa và xác thực đầu cuối khi cấu hình, chứng thư và quá trình kiểm tra danh tính đúng.
- **HTTPS** là HTTP được vận chuyển qua TLS. Trên web, kết nối HTTPS thường dùng cổng 443; cổng là quy ước triển khai, không phải đặc tính bảo mật tự thân.

Trong HTTP/2 qua TLS, ALPN được dùng để thương lượng giao thức ứng dụng như `h2`; HTTP/3 dùng QUIC và tích hợp cơ chế bắt tay TLS 1.3 theo cách riêng. Các điểm này ảnh hưởng cách proxy, scanner và công cụ bắt gói quan sát lưu lượng, nhưng không thay đổi nguyên tắc phải kiểm tra đúng điểm đầu cuối TLS.

### 1.2. Vai trò của bắt tay TLS

Mô tả đơn giản cho lần kết nối đầu tiên:

1. Client kết nối tới hostname và gửi thông tin thương lượng, có thể gồm **SNI** (Server Name Indication) để server chọn chứng thư phù hợp và **ALPN** để chọn HTTP/1.1 hoặc HTTP/2.
2. Server và client thống nhất phiên bản TLS/bộ thuật toán tương thích, trao đổi thông tin mật mã để tạo khóa phiên.
3. Server gửi thông tin xác thực phù hợp (thường là chuỗi chứng thư X.509) và chứng minh sở hữu khóa riêng; client kiểm tra danh tính và tin cậy.
4. Sau khi bắt tay thành công, hai bên gửi dữ liệu ứng dụng được bảo vệ bởi khóa phiên.

TLS 1.3 sử dụng cơ chế trao đổi khóa hiện đại cho các kết nối bắt tay thông thường. TLS 1.2 vẫn xuất hiện trong hệ thống còn tương thích; nên tuân theo baseline mật mã được tổ chức phê duyệt, tắt các phiên bản lỗi thời và cấu hình bộ mã phù hợp. **TLS 1.3 không làm chứng thư hết cần thiết** khi dùng xác thực server bằng chứng thư; các kết nối tái sử dụng phiên có thể khác luồng bắt tay ban đầu.

## 2. Chứng thư TLS: danh tính, chuỗi tin cậy và khóa riêng

**Chứng thư số (certificate)** công khai thông tin về một khóa công khai và danh tính mà tổ chức phát hành chứng nhận. Trong web PKI phổ biến, chứng thư được ký bởi **CA (Certificate Authority)**. Chứng thư không phải “mật khẩu của website”, và bản thân chứng thư công khai không phải dữ liệu bí mật.

Các phần người kiểm thử cần đọc:

| Thành phần | Ý nghĩa thực tế | Rủi ro hoặc sai lệch thường thấy |
|---|---|---|
| **Subject Alternative Name (SAN)** | Danh sách DNS name/IP được chứng thư bảo vệ; hostname cần khớp SAN theo quy tắc xác minh | Chứng thư hợp lệ nhưng không chứa hostname người dùng truy cập |
| **Validity (`notBefore`, `notAfter`)** | Khoảng thời gian chứng thư được cấp có hiệu lực | Hết hạn hoặc chưa tới ngày hiệu lực |
| **Issuer / chain** | CA phát hành và các chứng thư trung gian tạo đường tin cậy tới trust anchor được client chấp nhận | Thiếu intermediate, CA không được trust, chuỗi sai |
| **Public key / signature** | Khóa công khai và thuật toán chữ ký để kiểm tra danh tính | Thuật toán/khóa không đáp ứng chính sách bảo mật |
| **Key Usage / Extended Key Usage** | Giới hạn mục đích dùng khóa/chứng thư, ví dụ `serverAuth` | Dùng chứng thư sai mục đích hoặc không hợp lệ |
| **Private key tương ứng** | Server giữ khóa riêng để chứng minh sở hữu danh tính trong bắt tay | Lộ khóa riêng, phân quyền lưu khóa sai, không có kế hoạch thay khóa |

Ví dụ:

```text
URL người dùng: https://api.example.com
Chứng thư SAN: DNS:api.example.com, DNS:admin.example.com
Issuer: Intermediate CA được tin cậy qua chuỗi hợp lệ
notBefore: 2026-10-01T00:00:00Z
notAfter:  2027-01-01T23:59:59Z
```

Để xem HTTPS là hợp lệ, client còn phải kiểm tra tên host, thời gian, chuỗi tin cậy và các điều kiện xác minh khác theo chính sách triển khai. **Có chứng thư được CA ký chưa đủ** nếu SAN không khớp `api.example.com` hoặc chứng thư đã hết hạn. Wildcard như `*.example.com` có quy tắc đối sánh cụ thể và thường không bao phủ `example.com` hay tên có nhiều cấp như `a.b.example.com`.

### 2.1. Chuỗi chứng thư vận hành thế nào?

```mermaid
flowchart TB
    R["Root CA\nCó sẵn trong trust store của client"] --> I["Intermediate CA\nĐược root hoặc CA cấp trên ký"]
    I --> L["Leaf certificate\nSAN: api.example.com"]
    L --> S["Server TLS\nGiữ private key của leaf"]
```

Server thường gửi **leaf và các intermediate cần thiết**. Root CA thường đã được hệ điều hành/trình duyệt tin cậy; việc server gửi cả root không tự tạo ra niềm tin mới. Người kiểm thử nên xem chuỗi mà **client thực sự nhận được**, thay vì chỉ kiểm tra file chứng thư trong kho mã.

**Thu hồi chứng thư** có thể được xử lý qua OCSP, CRL và các cơ chế chính sách của client, nhưng hành vi kiểm tra khác nhau theo nền tảng. Do đó, không thể tuyên bố “chứng thư an toàn tuyệt đối” chỉ từ một bước kiểm tra ngày hết hạn. Cũng không được bỏ qua kiểm tra hostname/chứng thư bằng tùy chọn `-k` của curl trong phép kiểm chứng đạt chuẩn.

### 2.2. Chứng thư do ai quản lý?

Có ít nhất ba vùng trách nhiệm độc lập:

- **TLS bên ngoài:** chứng thư của `app.example.com` tại CDN, load balancer hoặc ingress; cần tự động cấp/đổi, cảnh báo trước hạn và kiểm soát khóa riêng.
- **TLS phía sau:** chứng thư từ gateway đến application hoặc giữa các service; có thể do PKI nội bộ cấp, cần SAN/trust store phù hợp.
- **Client certificate (mTLS):** ngoài server certificate, phía client cũng chứng minh danh tính bằng chứng thư; thường gặp giữa service với service.

**mTLS xác thực cả hai phía của một kết nối**, nhưng **không thay thế phân quyền**: một service có chứng thư hợp lệ vẫn phải bị giới hạn đúng API, tài nguyên và hành động được phép.

## 3. Vị trí TLS termination là gì?

**TLS termination** là nơi phiên TLS cụ thể kết thúc: thành phần đó giải mã dữ liệu để xử lý hoặc chuyển tiếp ở lớp ứng dụng. Mỗi chặng kết nối có thể thiết lập một phiên TLS riêng.

Một yêu cầu HTTPS đi qua CDN rồi load balancer không đồng nghĩa “một phiên TLS liên tục từ browser đến backend”. Có thể có **nhiều phiên TLS với nhiều bộ chứng thư và ranh giới tin cậy**.

### 3.1. Các mô hình phổ biến

| Mô hình | Đường truyền minh họa | Điểm kết thúc TLS | Điều cần xác minh |
|---|---|---|---|
| **Ứng dụng tự terminate** | Browser `—TLS→` App | App | Chứng thư, ciphers, cấu hình web server/framework tại app |
| **TLS tại reverse proxy / ingress** | Browser `—TLS→` Ingress `—HTTP→` App | Ingress | Chứng thư bên ngoài; chặng ingress→app là HTTP và phải được đánh giá rủi ro |
| **TLS offload rồi mã hóa lại (re-encryption)** | Browser `—TLS→` Ingress `—TLS→` App | Ingress **và** App, mỗi nơi một phiên | Chứng thư/trust/hostname của cả hai chặng; cấu hình xác minh upstream |
| **TLS passthrough** | Browser `—TLS→` L4 LB `—TLS→` App | App; LB chuyển tiếp lưu lượng TLS | LB không giải mã HTTP, app giữ chứng thư và xử lý TLS; khả năng routing phụ thuộc L4/SNI |
| **CDN + gateway + service mesh** | Browser `—TLS→` CDN `—TLS→` Gateway `—mTLS→` Service | CDN, Gateway và proxy/service ở các phiên riêng | Chứng thư ở từng hop, sự tin cậy giữa các hop, identity và policy mTLS |

**“End-to-end encryption” cần định nghĩa đầu cuối nào.** Trong thiết kế CDN terminate rồi mã hóa lại, đường truyền được mã hóa ở từng chặng nhưng **CDN vẫn có quyền đọc HTTP đã giải mã**. Nếu yêu cầu là nội dung chỉ ứng dụng đích đọc được, cần phân tích thiết kế bảo vệ ở lớp ứng dụng hoặc một phương án khác.

### 3.2. So sánh trực quan ba luồng

```mermaid
flowchart TB
    subgraph A["A. TLS offload"]
       A1["Client"] -->|"TLS / HTTPS"| A2["Ingress\nGiải mã"]
       A2 -->|"HTTP, không TLS"| A3["App"]
    end
    subgraph B["B. Re-encryption"]
       B1["Client"] -->|"TLS phiên 1"| B2["Ingress\nGiải mã và thiết lập phiên mới"]
       B2 -->|"TLS phiên 2"| B3["App"]
    end
    subgraph C["C. Passthrough"]
       C1["Client"] -->|"TLS"| C2["L4 Load Balancer\nChuyển tiếp TLS"]
       C2 -->|"Cùng kết nối TLS"| C3["App\nGiải mã"]
    end
```

**Hệ quả với kiểm thử:** khi chỉ gửi request đến `https://app.example.com`, DAST quan sát điều kiện TLS và HTTP do **điểm truy cập công khai** thể hiện. Nó không tự chứng minh gateway có xác minh chứng thư backend, hay traffic nội bộ được bảo vệ bằng mTLS. Muốn xác minh chặng sau phải có tài liệu kiến trúc, quyền truy cập/cấu hình tương ứng hoặc quan sát có kiểm soát từ đúng mạng.

### 3.3. TLS termination tác động đến tính năng bảo mật web

Khi ứng dụng chạy phía sau proxy, nó có thể nhận kết nối HTTP nội bộ dù người dùng bên ngoài dùng HTTPS. Điều này ảnh hưởng:

- **`Secure` cookie:** ứng dụng/framework có thể dựa vào khái niệm “request an toàn” để tạo cookie. Nếu không nhận biết đúng HTTPS ngoài biên, cookie phiên có thể thiếu `Secure`; ngược lại, đặt `Secure` rõ ràng theo chính sách thường an toàn hơn cho cookie nhạy cảm.
- **Redirect:** nếu app nhìn thấy `http` và tự chuyển sang HTTPS không đúng cách, có thể gây vòng lặp redirect hoặc sinh URL tuyệt đối sai scheme.
- **OAuth/OIDC callback và URL tuyệt đối:** sai scheme/host có thể khiến redirect URI không khớp hoặc làm hỏng luồng đăng nhập.
- **HSTS:** header cần xuất hiện trong **phản hồi HTTPS ở điểm client nhìn thấy** và phải phù hợp chính sách hostname/subdomain.
- **Log và truy vết:** header như `X-Forwarded-For`, `Forwarded`, `X-Forwarded-Proto` có thể giúp chuyển tiếp thông tin nguồn nhưng cũng có thể bị giả mạo nếu không giới hạn proxy đáng tin cậy.

Mã nguồn ứng dụng có thể hoàn toàn không cấu hình chứng thư; chúng nằm ở ingress/CDN. Vì vậy không nên kết luận “không triển khai HTTPS” chỉ vì SAST không tìm thấy cấu hình TLS trong repository ứng dụng.

## 4. Trust boundary: xác minh TLS ở từng hop

Ví dụ kiến trúc một hệ thống đặt hàng:

```text
[Browser]
   |  HTTPS (SAN: shop.example.com)
   v
[CDN / WAF]           TLS termination #1
   |  HTTPS đến origin (kiểm tra chứng thư origin?)
   v
[Ingress]             TLS termination #2
   |  HTTP nội bộ hoặc TLS/mTLS?
   v
[Order API]           Đọc cookie, xác thực, phân quyền
   |  TLS tới DB?
   v
[Database]
```

Đặt câu hỏi cụ thể tại mỗi đường nối:

1. **Browser → CDN:** chứng thư nào được browser nhận? SAN và ngày hết hạn ra sao? HSTS và redirect HTTP→HTTPS thế nào?
2. **CDN → origin:** thực sự dùng HTTP hay HTTPS? Nếu HTTPS, có **xác minh chứng thư origin và hostname** không, hay chỉ mã hóa mà chấp nhận chứng thư bất kỳ?
3. **Ingress → API:** có chặng HTTP nội bộ không? Nếu có, mạng/tenant nào truy cập được? Yêu cầu tổ chức có bắt buộc mã hóa nội bộ không?
4. **API → DB / service khác:** có TLS không? Ứng dụng có bỏ qua kiểm tra hostname hoặc CA không? Có phân quyền mạng và danh tính service không?
5. **TLS termination → ứng dụng:** proxy có thiết lập/loại bỏ header forwarding theo danh sách đáng tin cậy hay tin trực tiếp vào header client gửi?

Một mạng private hoặc cluster nội bộ **không tự động** bảo đảm lưu lượng không bị nghe lén, truy cập trái phép hoặc sửa đổi. Khi lựa chọn chấp nhận HTTP nội bộ, cần có cơ sở đánh giá rủi ro, vùng tin cậy, kiểm soát mạng và yêu cầu tuân thủ cụ thể.

### 4.1. HTTPS ở phía ngoài nhưng origin HTTP: hiểu đúng rủi ro

Một nhà cung cấp edge có thể cung cấp HTTPS cho client rồi nối HTTP tới origin. Trình duyệt vẫn hiển thị HTTPS vì **phiên browser→edge** là hợp lệ, nhưng nội dung không được TLS bảo vệ trên **edge→origin**. Nếu đánh giá chỉ từ trình duyệt sẽ bỏ sót chặng này.

Ngược lại, cùng một cấu hình có thể chấp nhận được theo một thiết kế và chính sách nhất định cho một đoạn mạng cô lập, nhưng **không nên suy ra mặc định an toàn**; phải ghi rõ chặng không mã hóa và người chịu trách nhiệm phê duyệt rủi ro.

### 4.2. Re-encryption không đủ nếu upstream bị tin sai

Một lỗi nghiêm trọng về cấu hình là mở HTTPS từ proxy tới backend nhưng **tắt kiểm tra chứng thư** hoặc bỏ qua hostname. Khi đó lưu lượng có thể được mã hóa, nhưng proxy khó xác thực đó đúng là backend dự kiến.

Minh họa các phần cấu hình Nginx cho chặng kết nối tới upstream (chỉ là đoạn tham khảo, chưa phải cấu hình production hoàn chỉnh):

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/public-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/public-key.pem;

    location / {
        proxy_pass https://app.internal.test:8443;
        proxy_ssl_server_name on;
        proxy_ssl_name app.internal.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Ý nghĩa các dòng liên quan:

- `proxy_pass https://...` mở **phiên TLS mới** tới upstream.
- `proxy_ssl_server_name on` và `proxy_ssl_name` xác định tên cho TLS/SNI và kiểm tra chứng thư theo cấu hình.
- `proxy_ssl_verify on` bật kiểm tra chứng thư upstream; `proxy_ssl_trusted_certificate` khai báo CA tin cậy ở phía proxy.
- `X-Forwarded-Proto` thông báo scheme ở phía proxy cho app **nếu ứng dụng chỉ tin header do proxy tin cậy tạo**.

Trong thực tế còn cần chính sách phiên bản TLS, thời hạn xác minh chuỗi, quản lý khóa và rotation, trust store, timeouts, header forwarding, chống spoofing, logging và các phần cấu hình HTTP khác. Không sao chép đoạn trên rồi mặc định đã đạt mọi tiêu chí bảo mật.

### 4.3. Chỉ tin header forwarding từ proxy tin cậy

**Tình huống sai:** ứng dụng cho phép bất kỳ client nào trực tiếp gửi `X-Forwarded-Proto: https` rồi coi request đó là HTTPS, tạo redirect/URL hoặc bỏ qua kiểm soát dựa trên scheme. Header HTTP do client gửi **không phải bằng chứng độc lập** rằng kết nối đã được TLS bảo vệ.

**Nguyên tắc đúng:** giới hạn nguồn truy cập ứng dụng qua các reverse proxy được tin cậy; proxy chịu trách nhiệm ghi đè hoặc làm sạch header forwarding không đáng tin cậy; framework chỉ bật `trust proxy` cho đúng IP/subnet/hop cần thiết và có thử nghiệm chống spoofing. Đồng thời xác minh đường vào trực tiếp không thể đi vòng qua chính sách gateway.

## 5. HTTPS có chứng thư hợp lệ vẫn có thể cấu hình chưa tốt

| Lớp cấu hình | Ví dụ lỗi | Dấu hiệu xác minh | Cách xử lý |
|---|---|---|---|
| Chứng thư | Hết hạn, SAN sai, chain thiếu intermediate | Kết nối qua client chuẩn thất bại xác minh; `openssl` báo lý do cụ thể | Cấp/triển khai chain đúng, đồng bộ SNI, tự động gia hạn |
| Phiên bản và thuật toán | Cho phép giao thức hoặc cipher suite yếu/lỗi thời | Công cụ kiểm tra TLS chuyên dụng hoặc probe theo baseline tổ chức | Cấu hình TLS 1.2/1.3, cipher phù hợp và kiểm tra tương thích |
| Mã hóa chặng trong | CDN→origin HTTP khi chính sách yêu cầu TLS | Kiểm tra cấu hình route/target, quan sát từ vantage point có quyền | Bật HTTPS tới origin, xác thực CA/hostname |
| Kiểm tra upstream | `insecureSkipVerify`/`verify=false` hoặc tương đương không có lý do hợp lệ | Review cấu hình và kiểm thử có kiểm soát | Sửa trust store, SAN, SNI; bật verify |
| HTTP→HTTPS | Trang đăng nhập vẫn phục vụ nội dung qua HTTP | Request HTTP và quan sát redirect/hành vi | Chuyển toàn bộ đường nhạy cảm sang HTTPS, kiểm tra redirect |
| HSTS | Header thiếu hoặc chính sách quá ngắn theo baseline | Quan sát phản hồi HTTPS, kiểm tra phạm vi host | Áp dụng `Strict-Transport-Security` có kiểm soát |
| Cookie phiên | Thiếu `Secure` ở phiên đăng nhập HTTPS | Quan sát `Set-Cookie` trên response hợp lệ | Đặt `Secure`, phối hợp `HttpOnly`, `SameSite` tùy luồng |
| Mixed content | Trang HTTPS tải script/css qua HTTP | Công cụ trình duyệt và network log báo chặn/nâng cấp/tải nội dung | Dùng HTTPS cho mọi tài nguyên và xác minh CSP phù hợp |
| Host/forwarded headers | Ứng dụng nhận scheme hoặc host giả mạo | Test qua proxy/direct path bằng request có header thay đổi | Chỉ tin các proxy được khai báo và làm sạch header |
| Certificate lifecycle | Gia hạn xong nhưng một POP/node vẫn trả chứng thư cũ | Kiểm tra nhiều đường định tuyến/điểm truy cập được phép | Triển khai đồng bộ, health check và cảnh báo hạn chứng thư |

Đừng gộp mọi cảnh báo trên vào “lỗi TLS”. Ví dụ **HSTS và cookie flags là chính sách HTTP ở tầng ứng dụng**, còn **chứng thư, thuật toán, SNI và handshake thuộc cấu hình TLS**. Chúng liên quan đến HTTPS nhưng có bằng chứng và nơi sửa khác nhau.

### 5.1. HSTS có vai trò gì?

Ví dụ header:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Header này yêu cầu trình duyệt tuân thủ HSTS ưu tiên dùng HTTPS cho hostname trong thời hạn; `includeSubDomains` mở rộng tới các subdomain. Chính sách cần được kiểm tra về phạm vi **trước** khi bật: nếu một subdomain chưa có HTTPS hợp lệ, cấu hình sai có thể làm gián đoạn truy cập. **Preload** yêu cầu đáp ứng các điều kiện riêng và cần kế hoạch triển khai/rollback kỹ lưỡng.

HSTS do trình duyệt xử lý theo phản hồi HTTPS; một header xuất hiện trên HTTP không tạo ra cùng bảo đảm. Việc không thấy header ở **một response HTTP 301** không tự động chứng minh thiếu HSTS trên endpoint HTTPS đích. Ngược lại, HSTS không thay thế việc triển khai HTTPS/chứng thư hợp lệ hoặc xác minh kết nối tới origin.

### 5.2. Cookie bảo mật trong hệ thống có proxy

Ví dụ một cookie phiên:

```http
Set-Cookie: session=opaque-value; Secure; HttpOnly; SameSite=Lax; Path=/
```

- `Secure`: browser chỉ gửi cookie trên kết nối bảo mật theo quy tắc của user agent, với ngoại lệ môi trường phát triển đặc thù như localhost.
- `HttpOnly`: hạn chế JavaScript truy cập cookie; không chống được tất cả kiểu XSS và không thay kiểm soát ở server.
- `SameSite`: giúp giảm một số tình huống gửi cookie cross-site, nhưng không phải giải pháp CSRF hoàn chỉnh cho mọi luồng.
- TLS mã hóa cookie **khi truyền trên chặng có TLS**, nhưng backend, log và proxy terminate vẫn có thể đọc dữ liệu sau giải mã.

Một cảnh báo cookie thiếu `Secure` cần được xác minh trên **response phát hành cookie thực tế** của ứng dụng, đúng hostname, đúng luồng đăng nhập và lớp proxy đang dùng. Nếu cookie chỉ là giá trị không nhạy cảm hoặc dùng mục đích riêng, mức độ rủi ro phải đánh giá theo dữ liệu và chức năng; không kết luận máy móc từ tên alert.

## 6. Công cụ nào nhìn được gì: SAST và DAST ở từng vị trí?

Mô-đun này tập trung vào SAST (như **Semgrep, CodeQL**) và DAST (như **OWASP ZAP**). Chọn công cụ theo **loại bằng chứng cần có**, đặc biệt khi TLS termination nằm ngoài source code của ứng dụng.

| Mục tiêu | SAST / review mã và cấu hình | DAST / runtime | Kết luận hợp lý |
|---|---|---|---|
| Xác minh chứng thư public cho `app.example.com` | Có thể xem cấu hình khai báo, nhưng không biết chắc leaf đang phục vụ | Dùng client TLS/`openssl`/probe bên ngoài; ZAP quan sát endpoint được kết nối | Cần kiểm tra chứng thư **thực tế ở edge** |
| App tắt xác minh TLS khi gọi service khác | Rule phân tích mã có thể tìm `verify=false`, `rejectUnauthorized: false`... theo ngôn ngữ/framework | Scanner HTTP từ bên ngoài thường không quan sát được nhánh gọi internal | SAST/review cấu hình và integration test là điểm khởi đầu |
| Ingress→app dùng HTTP hay mTLS | Review manifest/IaC, service mesh policy hoặc cấu hình ingress nếu trong scope | Probe từ đúng mạng/telemetry nếu được phép; scan public không đủ | Kết hợp cấu hình và bằng chứng runtime ở chặng nội bộ |
| Thiếu `Strict-Transport-Security` | Tìm cấu hình HTTP header trong mã/IaC | ZAP passive scan và `curl` trên HTTPS response | DAST thấy HTTP header thực được trả ở điểm quan sát |
| Cookie phiên thiếu `Secure` | Tìm chỗ tạo cookie và cách framework nhận biết proxy | ZAP hoặc trình duyệt thu thập `Set-Cookie` trên luồng thật | Cần xác minh đúng route, auth context và proxy |
| TLS 1.0/1.1 hoặc bộ mã lỗi thời | Cấu hình có thể cho thấy chính sách dự định | Công cụ TLS scanner chuyên biệt thử thương lượng với server | Không dựa riêng vào SAST hoặc ZAP baseline để kết luận tất cả ciphers |
| Hostname/`X-Forwarded-Proto` bị tin sai | Review cấu hình proxy/trust setting và logic tạo URL | Kiểm thử hành vi bằng request có kiểm soát, so sánh đường direct/proxy | Phải hiểu ranh giới tin cậy; yêu cầu thử nghiệm được ủy quyền |
| SQL injection trong handler HTTPS | SAST tìm source→sink trong mã | DAST kiểm thử API trên runtime có quyền | HTTPS hợp lệ không làm giảm rủi ro injection |

**Giới hạn quan trọng:** một scan ZAP thành công trên `https://app.example.com` không có nghĩa nó đã kiểm tra chứng thư cho `app.internal.test`. Mặt khác, một rule Semgrep “không tìm thấy SSL verification disabled” không chứng minh hệ thống cấu hình TLS chuẩn nếu cert/edge nằm ngoài repo hoặc rule chưa bao phủ framework đang dùng.

## 7. Thực hành đọc bằng chứng TLS và HTTPS

Chỉ thực hiện kiểm tra trên hostname và môi trường bạn được phép đánh giá. Các lệnh dưới đây minh họa cho terminal Linux/macOS hoặc runner có `curl` và `openssl`; thay hostname ví dụ bằng đích kiểm thử thực tế.

### 7.1. Kiểm tra phản hồi HTTPS và header

```bash
curl --verbose --head https://app.example.test/
```

Quan sát:

- Client có xác minh chứng thư và hostname thành công không?
- Đường truyền dùng phiên bản TLS nào, server certificate thuộc hostname nào?
- Response HTTPS có `Strict-Transport-Security` không?
- Có redirect không? Nếu có, `Location` dẫn tới hostname và scheme nào?
- Nếu endpoint tạo session, kiểm tra `Set-Cookie` trên request phù hợp; `HEAD` không nhất thiết tạo cùng cookie như luồng đăng nhập thật.

**Lưu ý:** tên `app.example.test` chỉ là hostname minh họa thuộc không gian `.test`, sẽ không hoạt động nếu không có DNS/test environment tương ứng. Đừng dùng `curl -k`/`--insecure` để tuyên bố kiểm chứng chứng thư thành công, vì tùy chọn đó bỏ qua phần xác thực cần đánh giá.

### 7.2. Kiểm tra chuỗi chứng thư và hostname

```bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error \
  -showcerts < /dev/null
```

Đọc:

1. **`-servername`** gửi SNI; nếu bỏ qua, server có thể trả chứng thư mặc định không đúng hostname.
2. **`-verify_hostname`** yêu cầu kiểm tra hostname với chứng thư.
3. **`-verify_return_error`** khiến lỗi xác minh có ý nghĩa đối với kết quả lệnh, thay vì chỉ in ra rồi tiếp tục bắt tay.
4. **`-showcerts`** hiển thị chuỗi mà peer gửi; từ đây kiểm tra leaf/intermediate. Cần trust store/CA phù hợp, đặc biệt với PKI nội bộ.

Với CA nội bộ, cung cấp file CA đã được phê duyệt cho phép thử, ví dụ `-CAfile /path/to/internal-ca.pem`. Không “sửa” lỗi trust bằng cách tắt kiểm tra chứng thư. So sánh nhiều điểm truy cập nếu CDN hoặc load balancer có nhiều node; một node cập nhật chậm vẫn có thể phục vụ chứng thư hết hạn.

### 7.3. Kiểm tra HTTP→HTTPS đúng cách

```bash
curl --head http://app.example.test/login
curl --head https://app.example.test/login
```

Trên HTTP, kiểm tra liệu endpoint có chuyển hướng thích hợp đến HTTPS và có bất kỳ nội dung nhạy cảm nào vẫn được phục vụ qua HTTP hay không. Trên HTTPS, kiểm tra header, cookie và chứng thư. Một response 301/308 không đủ bảo đảm **mọi** route đều dùng HTTPS; cần kiểm tra login/API và entry point được ưu tiên.

Một số client không áp dụng HSTS như browser; kết quả `curl` cần được diễn giải theo loại client. Với HSTS preload, tác động còn phụ thuộc danh sách preload và trình duyệt, không thể kiểm chứng chỉ bằng một request HTTP.

### 7.4. Kiểm tra chặng nội bộ sau termination

Với kiến trúc re-encryption, cần một runner/điểm thử có quyền tới backend và CA nội bộ:

```bash
openssl s_client \
  -connect app.internal.test:8443 \
  -servername app.internal.test \
  -verify_hostname app.internal.test \
  -verify_return_error \
  -CAfile /path/to/internal-ca.pem < /dev/null
```

Kết quả này chỉ chứng minh **runner** có thể tạo kết nối hợp lệ tới backend theo cấu hình và trust store được cung cấp. Nó **không tự chứng minh ingress đang bật xác minh upstream**; phần đó phải kiểm tra ở cấu hình ingress/proxy, deployment thực tế hoặc qua kiểm thử chuyên biệt được phép.

Nếu ingress kết nối backend bằng HTTP trên một đoạn mạng được thiết kế riêng, sẽ **không có TLS handshake ở chặng đó**. Ghi nhận điều này trong ma trận phạm vi thay vì tự tạo “cert finding” không liên quan.

### 7.5. Một bảng bằng chứng tối thiểu

| Mục | Giá trị minh họa | Loại bằng chứng |
|---|---|---|
| Target | `https://app.example.test` | Hostname, môi trường staging, ngày giờ kiểm tra |
| TLS endpoint | CDN edge | Sơ đồ architecture/config và điểm vantage point |
| Certificate | SAN khớp, chain hợp lệ, còn hạn | Kết quả client verify và thông tin cert |
| Client→edge | TLS 1.3 | Thông tin thương lượng từ client |
| Edge→origin | HTTPS, verify upstream = on | Cấu hình đang áp dụng + test từ mạng được phép |
| Origin→API | mTLS qua service mesh | Chính sách mTLS thực tế + bằng chứng telemetry/test |
| Response headers | HSTS, Set-Cookie được ghi nhận theo luồng | HTTP response đã lược dữ liệu nhạy cảm |
| Owner | Team platform + application | Người quản lý từng chặng và trách nhiệm khắc phục |

Khi lưu báo cáo, **che `Cookie`, `Authorization`, token, dữ liệu cá nhân và private key**. Chứng thư leaf công khai có thể chia sẻ để điều tra; private key tuyệt đối không đính kèm vào ticket hay artifact CI.

## 8. Tình huống phát hiện, cảnh báo sai và nguyên nhân gốc

### Tình huống A: ZAP báo thiếu HSTS nhưng ứng dụng có cấu hình header

Giả sử ứng dụng có middleware thêm HSTS, nhưng ZAP truy cập qua load balancer và chỉ thấy response lỗi `502` từ proxy, không có header đó.

**Cách triage:**

1. Ghi đúng URL, status, TLS endpoint, hostname và response bị cảnh báo.
2. Kiểm tra response 502 do thành phần nào phát ra và nó có thuộc phạm vi chính sách HSTS không.
3. Thử lại luồng thành công trên HTTPS, đồng thời review thiết kế đặt HSTS ở app hay edge.
4. Nếu chính sách yêu cầu toàn bộ HTTPS response phù hợp đều phải có header, xác định nơi phát response thiếu header và sửa đúng lớp.

Không tự đóng cảnh báo “false positive” chỉ vì mã ứng dụng có dòng cấu hình HSTS. Nhưng cũng không lấy một response lỗi bất thường để khẳng định toàn bộ site không có HSTS mà thiếu kiểm tra thêm.

### Tình huống B: Chứng thư public đúng, nhưng client nội bộ không tin origin

Một kiểm tra trình duyệt tới CDN đạt PASS, còn một service-to-service request thất bại vì thiếu intermediate/internal CA hoặc SAN không khớp tên backend.

**Nguyên nhân có thể:** mỗi hop dùng chứng thư và trust store riêng. Cần kiểm tra điểm kết thúc TLS, chuỗi cert được trả ở backend và cấu hình client nội bộ. Không tắt `verify` chỉ để request hoạt động, vì như vậy mất khả năng xác thực đúng backend.

### Tình huống C: URL redirect thành HTTP sau khi login

Ứng dụng đứng sau ingress TLS termination nhận request HTTP nội bộ, và code dựng redirect từ scheme mà app quan sát. Nếu proxy trust chưa cấu hình đúng, redirect có thể sinh `http://...`.

**Cách sửa:** thiết lập trusted proxy/forwarded headers đúng ranh giới, kiểm tra redirect trong luồng đăng nhập và đặt chính sách buộc HTTPS ở điểm phù hợp. Tránh tin `X-Forwarded-Proto` do client trực tiếp tự khai báo.

### Tình huống D: Kết quả scan TLS ngoài biên “PASS” nhưng traffic sau proxy không mã hóa

Đây là **khoảng trống phạm vi (coverage gap)**, không phải kết quả mâu thuẫn. Scanner đo browser→edge, còn yêu cầu nội bộ là edge→origin hoặc ingress→service. Phải bổ sung kiểm tra kiến trúc, cấu hình route và bằng chứng đúng hop.

### Tình huống E: Có cảnh báo self-signed certificate trên staging

Một chứng thư tự ký ở môi trường thử nghiệm không tự động là lỗ hổng nghiêm trọng nếu hệ thống dùng trust anchor có chủ đích, phân phối qua kênh kiểm soát và client xác minh chính xác. Tuy nhiên, “bỏ qua lỗi cert” là hành vi khác hẳn với “tin CA nội bộ đã phê duyệt”. Cần phân biệt:

- Trust store có đúng CA/leaf được ủy quyền không?
- Tên trong chứng thư có khớp host sử dụng không?
- Môi trường staging có bị truy cập từ Internet hoặc sử dụng dữ liệu thật không?
- Client có giữ nguyên kiểm tra chain và hostname không?

Đánh giá theo rủi ro thực tế và quy định tổ chức, ghi căn cứ nếu chấp nhận ngoại lệ có thời hạn.

## 9. Đưa phép kiểm tra TLS vào CI/CD

TLS liên quan đến **mã ứng dụng**, **cấu hình triển khai** và **ứng dụng đã chạy**, vì thế một pipeline có thể tách các bước:

```mermaid
flowchart LR
    C["Commit / PR"] --> S["SAST + rà soát IaC\nTLS verification, headers, trust proxy"]
    S --> D["Deploy vào staging\nIngress, cert, application"]
    D --> T["TLS probe\nSNI, SAN, chain, protocol"]
    T --> H["DAST thụ động\nHSTS, cookie, redirects"]
    H --> U["Kiểm tra upstream/mTLS\nTừ vị trí có quyền"]
    U --> G["Triage + policy gate\nLưu bằng chứng"]
```

### 9.1. Pipeline theo thời điểm

| Điểm chạy | Kiểm tra đề xuất | Trách nhiệm / giới hạn |
|---|---|---|
| **Pull request** | Semgrep/CodeQL tìm API tắt verify hoặc xây URL/redirect không an toàn; quét cấu hình IaC/ingress theo rule phù hợp | Rule dựa mã không xác minh được cert thật ngoài biên |
| **Sau deploy staging** | Client HTTPS xác minh SAN, chain, hạn; kiểm tra redirect, HSTS và cookie bằng ZAP/curl | Cần ghi hostname, build, environment và vantage point |
| **Sau cập nhật ingress/CDN/cert** | Kiểm tra lại từng điểm terminate và chứng thư có thể đang phục vụ | Đổi cert không nhất thiết trùng thời điểm đổi code |
| **Định kỳ** | Theo dõi ngày hết hạn, baseline cipher/protocol, các POP/node và chứng thư nội bộ | Cảnh báo trước khi hết hạn và phát hiện lệch cấu hình |
| **Trước release / review bảo mật** | Đối chiếu cả client→edge và edge→origin/service theo phạm vi; đánh giá ngoại lệ | Cần người phụ trách rõ ràng ở mỗi hop |

Một lệnh thăm dò trong CI có thể dùng logic kiểm tra exit code của `openssl s_client` và kết quả xác minh đúng hostname, nhưng nên xuất log có cấu trúc, dọn bí mật và kiểm soát trường hợp hạ tầng tạm thời chưa sẵn sàng. Không nên đánh PASS chỉ bằng cách kiểm tra cổng 443 đang mở hoặc HTTP status 200.

### 9.2. Ví dụ tiêu chí chất lượng

- **Certificate gate:** chứng thư ở hostname thuộc phạm vi có chain/SAN/validity hợp lệ; còn thời gian hiệu lực tối thiểu theo chính sách tổ chức; dữ liệu kiểm chứng từ chính endpoint được deploy.
- **Transport gate:** phiên bản giao thức và bộ mã đáp ứng baseline; không cố tình tắt xác minh chứng thư trên các chặng HTTPS bắt buộc.
- **HTTPS behavior gate:** route nhạy cảm không phục vụ nội dung qua HTTP; redirect đúng scheme/host; cookie phiên được cấu hình đúng; HSTS áp dụng phù hợp.
- **Internal hop gate:** tuyến origin/upstream có TLS hoặc ngoại lệ đã được đánh giá; nếu dùng mTLS, kiểm tra identity/trust và policy được triển khai thực tế.
- **Coverage gate:** các hostname, chặng, vai trò và môi trường chưa quan sát phải được ghi là **chưa kiểm chứng**, không coi là PASS.

Nên gắn kết quả với **commit/build, phiên bản cấu hình, hostname, SNI, thời điểm, điểm đo và người phụ trách**. Lỗi kết nối mạng thoáng qua cần được phân biệt với lỗi chứng thư; trạng thái **INCONCLUSIVE** thường chính xác hơn “FAIL chứng thư” khi không có handshake để đọc bằng chứng.

## 10. Bài tập thực hành có hướng dẫn

### Bài 1: Vẽ sơ đồ TLS termination

Cho kiến trúc:

```text
Browser --HTTPS--> CDN --HTTPS--> Ingress --HTTP--> API
                                          |
                                          +--HTTPS--> Auth service
```

Hãy trả lời:

1. Có bao nhiêu **phiên TLS riêng** trên đường Browser→API? Điểm terminate nằm ở đâu?
2. Trình duyệt có trực tiếp xác minh chứng thư Ingress không?
3. Chặng nào đi HTTP không mã hóa? Bằng chứng nào cần thu thập trước khi đánh giá rủi ro?
4. Nếu Auth service dùng HTTPS nhưng Ingress bỏ qua kiểm tra cert, có thể kết luận xác thực upstream đã an toàn không?

**Đáp án gợi ý:** Browser→CDN và CDN→Ingress là hai phiên TLS riêng; kết nối Ingress→API dùng HTTP. Browser trực tiếp xác minh chứng thư của CDN, không trực tiếp xác minh chứng thư của Ingress. Cần kiểm tra route/ingress config, phạm vi mạng và chính sách mã hóa nội bộ. Chặng Ingress→Auth dùng HTTPS nhưng phải bật xác minh cert/hostname mới có cơ sở bảo đảm xác thực đầu cuối.

### Bài 2: Gỡ một cảnh báo TLS trong CI

CI xuất hai kết quả:

```text
curl https://app.example.test:
  Certificate verified: OK
  TLS version: TLSv1.3

Configuration review:
  proxy_pass https://order.internal.test:8443
  proxy_ssl_verify off
```

Hỏi: hai kết quả có mâu thuẫn không? Cần sửa gì?

**Đáp án gợi ý:** Không mâu thuẫn. `curl` xác minh phiên TLS từ runner đến endpoint công khai; cấu hình proxy cho thấy phiên **proxy→order service** bỏ xác minh upstream. Kiểm tra trust store, chứng thư và SAN backend, bật verify, thử lại từ đúng vị trí mạng, lưu bằng chứng cho cả hai hop. Không xử lý bằng `curl -k` hoặc chỉ đổi chứng thư public.

### Bài 3: Đánh giá false positive hay coverage gap

Một nhóm báo: “ZAP không thấy lỗi TLS, nên mọi service đều dùng mTLS.” Nêu ít nhất bốn thông tin cần yêu cầu.

**Gợi ý:** sơ đồ các hop, vị trí termination, policy/manifest mTLS đang triển khai, danh tính peer và trust domain, kết quả probe/telemetry từ mạng service, danh sách endpoint/namespace chưa kiểm tra. **Không có cảnh báo từ public DAST không chứng minh mTLS nội bộ.**

### Bài 4: Xây ma trận kiểm thử

Tạo bảng cho dịch vụ có `web.example.test`, `api.example.test`, một ingress và hai service nội bộ. Mỗi dòng gồm:

| Trường bắt buộc | Nội dung |
|---|---|
| **Đường kết nối** | Ai kết nối ai, qua giao thức nào |
| **Vị trí TLS termination** | Thành phần giữ cert/private key hoặc kết thúc phiên |
| **Định danh / trust** | Hostname/SAN, CA/trust store, mTLS nếu có |
| **Phương pháp xác minh** | SAST, review IaC, TLS probe, ZAP, integration test |
| **Bằng chứng** | Cert chain, kết quả verify, response, cấu hình thực tế |
| **Owner / trạng thái** | Người phụ trách, PASS/FAIL/INCONCLUSIVE/N/A |

Chỉ đánh **PASS** cho kiểm soát đã có bằng chứng trên đúng hop, build và môi trường. Ghi **N/A** có lý do khi yêu cầu không áp dụng, ví dụ một tuyến không sử dụng TLS và đã được loại trừ theo chính sách; không dùng N/A vì không thể truy cập để kiểm tra.

## 11. Những lỗi tư duy cần tránh

1. **“Trình duyệt hiện ổ khóa nên mọi traffic đều mã hóa.”** Sai: trình duyệt chỉ kiểm tra phiên TLS do nó trực tiếp tham gia.
2. **“Đã có HTTPS tới backend nên không cần xem certificate verify.”** Sai: mã hóa không đồng nghĩa nhận diện đúng peer nếu bỏ xác minh.
3. **“Chứng thư do CA ký nghĩa là đúng hostname.”** Sai: phải đối chiếu SAN và điều kiện xác minh.
4. **“TLS termination tại ingress là một lỗ hổng.”** Không mặc định; đó là quyết định kiến trúc. Cần đánh giá ranh giới tin cậy, dữ liệu và yêu cầu mã hóa các chặng sau.
5. **“Bật mTLS là đã phân quyền đúng.”** Sai: xác thực service không thay thế authorization ở API/tài nguyên.
6. **“ZAP baseline không có alert TLS nên đã đạt mọi tiêu chí.”** Sai: công cụ thụ động kiểm tra từ một góc nhìn; cấu hình cert, cipher và các hop nội bộ cần phép thử bổ sung.
7. **“X-Forwarded-Proto: https chứng minh request từ client được mã hóa.”** Sai nếu header có thể được client tự cung cấp hoặc bị spoof.
8. **“HSTS giúp sửa chứng thư hết hạn.”** Sai: HSTS buộc dùng HTTPS theo chính sách browser, không hợp thức hóa chứng thư lỗi.

## 12. Checklist trước khi kết luận bảo mật TLS

- [ ] Đã vẽ tất cả chặng từ client đến backend và xác định **điểm TLS termination** của từng phiên.
- [ ] Đã xác minh **SAN/hostname, thời hạn, chuỗi tin cậy và chứng thư thực đang phục vụ** ở điểm cần kiểm tra.
- [ ] Đã đánh giá **phiên bản TLS, thuật toán và cấu hình xác minh upstream** theo baseline.
- [ ] Đã ghi rõ chặng HTTP nội bộ, lý do chấp nhận hoặc kế hoạch chuyển sang HTTPS/mTLS.
- [ ] Đã kiểm tra HTTPS redirect, HSTS, cookie `Secure`, mixed content và URL/headers sau reverse proxy.
- [ ] Đã giới hạn tin cậy của `Forwarded`, `X-Forwarded-Proto` và `X-Forwarded-For` theo proxy hợp lệ.
- [ ] Đã phân biệt kết quả SAST (mã/cấu hình dự định) với DAST/probe (hành vi của ứng dụng đang chạy).
- [ ] Đã ghi hostname, SNI, môi trường, build, ngày giờ và vị trí thực hiện phép kiểm tra.
- [ ] Đã xử lý alert bằng bằng chứng, phân loại false positive hoặc coverage gap; không coi “0 alert” là an toàn tuyệt đối.
- [ ] Đã đưa giám sát hết hạn chứng thư, hậu kiểm sau triển khai và trách nhiệm từng hop vào CI/CD/vận hành.

**Kết luận:** Để hiểu TLS trong kiến trúc web, hãy hỏi **“kết nối TLS bắt đầu ở đâu, kết thúc ở đâu, ai xác minh danh tính ai, và bằng chứng nào chứng minh điều đó?”**. Chứng thư giúp nhận diện đầu cuối, còn việc TLS kết thúc ở CDN, ingress hay ứng dụng quyết định phạm vi mã hóa thực tế. SAST giúp tìm cấu hình và cách dùng API TLS nguy hiểm trong mã; DAST và phép thăm dò TLS xác minh hành vi từ một điểm nhìn cụ thể. Kết hợp cả hai với sơ đồ ranh giới tin cậy mới đánh giá được đường truyền một cách có cơ sở.

## Tài liệu để đọc thêm

- [RFC 8446 – The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446).
- [RFC 6797 – HTTP Strict Transport Security (HSTS)](https://www.rfc-editor.org/rfc/rfc6797).
- [OWASP Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html).
- [OWASP HTTP Strict Transport Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Strict_Transport_Security_Cheat_Sheet.html).
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/).
- [Mozilla Server Side TLS – cấu hình TLS phía server](https://wiki.mozilla.org/Security/Server_Side_TLS).

