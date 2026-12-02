# Kết nối tên miền, DNS, TCP hoặc QUIC, TLS và HTTP trong một lần truy cập

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học kết nối cách máy tính biểu diễn dữ liệu, thực thi chương trình, quản lý bộ nhớ, lưu trữ và truyền thông tin qua mạng để giải thích hiệu năng, độ tin cậy của hệ thống. Bài này thuộc chương **Giao thức ứng dụng** và lần theo một lần truy cập địa chỉ HTTPS từ lúc trình duyệt nhận URL đến khi nội dung HTTP được trả về. Qua đó, người học thấy vai trò của DNS, TCP hoặc QUIC, TLS và HTTP, cũng như lý do một lần truy cập có thể cần nhiều bước bắt tay và tra cứu.

## 1. Nhìn toàn bộ hành trình

Khi nhập `https://www.example.com/products?id=42` vào trình duyệt, ứng dụng cần xác định máy chủ đích, thiết lập kênh truyền an toàn, gửi yêu cầu HTTP và xử lý phản hồi. Một luồng điển hình có thể tóm tắt như sau:

```mermaid
flowchart TD
    A[Người dùng mở URL HTTPS] --> B[Phân tích scheme, hostname, port, path]
    B --> C{Có kết nối phù hợp còn dùng được?}
    C -->|Có| H[Gửi yêu cầu HTTP qua kết nối hiện có]
    C -->|Chưa có| D[Tra cứu DNS hoặc dùng cache]
    D --> E[Nhận địa chỉ IP và thông tin dịch vụ]
    E --> F{Chọn giao thức truyền}
    F -->|HTTP/1.1 hoặc HTTP/2| G[TCP handshake rồi TLS handshake]
    F -->|HTTP/3| I[QUIC handshake dùng TLS 1.3]
    G --> J[Thương lượng ALPN và xác minh chứng thư]
    I --> K[Thương lượng ALPN và xác minh chứng thư]
    J --> L[Gửi yêu cầu HTTP]
    K --> L
    H --> M[Máy chủ trả phản hồi HTTP]
    L --> M
    M --> N[Trình duyệt xử lý status, header và body]
```

Đây là mô hình khái quát. Thứ tự thực tế có thể thay đổi vì trình duyệt dùng cache, phân giải DNS bất đồng bộ, mở nhiều kết nối song song, dùng proxy hoặc tái sử dụng kết nối đã có. Không phải mỗi lần nhấn Enter đều phải thực hiện lại tất cả các bước.

## 2. Phân tích URL trước khi kết nối

URL cho biết tài nguyên cần truy cập và cách truy cập. Với ví dụ:

```text
https://www.example.com:443/products?id=42#details
```

| Thành phần | Giá trị | Vai trò |
|---|---|---|
| Scheme | `https` | Chọn cách truy cập HTTP có bảo vệ TLS |
| Hostname | `www.example.com` | Tên máy chủ cần phân giải hoặc đối chiếu với kết nối hiện có |
| Port | `443` | Cổng đích; đây là cổng mặc định của HTTPS nên thường có thể lược bỏ |
| Path | `/products` | Đường dẫn tài nguyên trên máy chủ |
| Query | `id=42` | Tham số truy vấn được gửi cùng yêu cầu HTTP |
| Fragment | `details` | Phần định vị ở phía client; thông thường không được gửi trong HTTP request |

Trình duyệt chuẩn hóa URL, xác định origin và kiểm tra các chính sách liên quan như HSTS, cache, service worker và proxy. Origin thường được xác định bởi bộ ba scheme, hostname và port. Hai URL có cùng hostname nhưng khác scheme hoặc port có thể thuộc hai origin khác nhau.

Với HTTPS, trình duyệt cần bảo vệ dữ liệu bằng TLS. Nếu URL dùng HTTP không mã hóa, các bước TLS không xuất hiện, dù trình duyệt vẫn phải xác định địa chỉ đích và thiết lập kết nối truyền tải phù hợp.

## 3. DNS: đổi tên miền thành thông tin định tuyến

Con người thường nhớ tên như `www.example.com`, trong khi IP là địa chỉ được dùng để định tuyến gói tin tới máy đích. **DNS (Domain Name System)** cung cấp hệ thống phân tán để tra cứu tên miền và các bản ghi liên quan.

Trình duyệt hoặc hệ điều hành thường kiểm tra cache trước. Nếu không có câu trả lời còn hiệu lực, ứng dụng gửi yêu cầu tới bộ phân giải DNS (resolver) đã cấu hình. Resolver có thể trả lời từ cache hoặc thực hiện truy vấn đệ quy/đi lặp tới các máy chủ DNS khác để tìm dữ liệu có thẩm quyền.

Một quá trình phân giải đệ quy điển hình có thể gồm:

1. Stub resolver trên thiết bị gửi câu hỏi tới recursive resolver, thường do mạng, nhà cung cấp dịch vụ hoặc tổ chức cấu hình.
2. Nếu cache chưa có dữ liệu, recursive resolver hỏi máy chủ gốc (root) để biết máy chủ quản lý miền cấp cao nhất như `.com`.
3. Resolver hỏi máy chủ TLD để tìm máy chủ DNS có thẩm quyền của `example.com`.
4. Resolver hỏi authoritative name server để lấy bản ghi của `www.example.com`.
5. Resolver trả câu trả lời cho thiết bị và có thể lưu cache theo TTL.

Trong thực tế, một số bước thường đã được cache nên resolver không phải truy vấn từ root mỗi lần. DNS cũng có thể được truy vấn qua UDP, TCP, DNS over TLS (DoT) hoặc DNS over HTTPS (DoH), tùy cấu hình. DNS qua UDP cổng 53 là cách phổ biến; TCP có thể được dùng cho câu trả lời lớn, khi bị cắt ngắn hoặc theo yêu cầu của giao thức.

### Các bản ghi DNS thường gặp

| Loại bản ghi | Thông tin cung cấp | Liên quan tới truy cập web |
|---|---|---|
| `A` | Địa chỉ IPv4 | Cho biết địa chỉ IPv4 của hostname |
| `AAAA` | Địa chỉ IPv6 | Cho biết địa chỉ IPv6 của hostname |
| `CNAME` | Bí danh trỏ tới tên khác | Resolver tiếp tục tra cứu tên đích của bí danh |
| `NS` | Máy chủ tên có thẩm quyền cho vùng | Hỗ trợ tìm nơi quản lý dữ liệu DNS |
| `HTTPS` / `SVCB` | Thông tin dịch vụ, endpoint và gợi ý tham số kết nối | Có thể quảng bá lựa chọn dịch vụ hoặc giao thức như HTTP/3 |
| `TXT` | Dữ liệu văn bản tùy mục đích | Thường dùng cho xác minh, chính sách và cấu hình; không trực tiếp cung cấp IP web |

Trình duyệt có thể yêu cầu cả bản ghi A và AAAA để tìm địa chỉ IPv4 và IPv6. Nếu hostname là CNAME, resolver tiếp tục lần theo bí danh để lấy địa chỉ. Khi có nhiều địa chỉ, client có thể thử các địa chỉ theo chiến lược riêng; thuật toán Happy Eyeballs giúp tránh chờ quá lâu khi một họ địa chỉ hoặc đường mạng hoạt động kém.

**TTL (Time to Live)** cho biết thời gian một bản ghi có thể được cache theo quy tắc DNS. TTL thấp giúp thay đổi địa chỉ được nhìn thấy sớm hơn nhưng có thể làm tăng số lượt truy vấn; TTL cao giảm tải DNS nhưng thông tin cũ có thể tồn tại lâu hơn. TTL DNS không phải thời gian sống của kết nối TCP hay TLS.

DNSSEC giúp xác thực tính toàn vẹn và nguồn gốc dữ liệu DNS thông qua chữ ký số; nó không mã hóa nội dung truy vấn. DoT và DoH mã hóa kênh giữa client và resolver, nhưng bản thân việc mã hóa kênh không thay thế xác thực dữ liệu DNS theo DNSSEC.

## 4. Chọn địa chỉ và giao thức truyền tải

Sau khi có một hoặc nhiều địa chỉ IP, trình duyệt cần chọn cách kết nối. Với HTTP/1.1 và HTTP/2, giao thức ứng dụng thường chạy trên TCP. HTTP/3 chạy trên QUIC, mà QUIC sử dụng UDP làm phương tiện truyền tải và tích hợp cơ chế bảo mật dựa trên TLS 1.3.

Việc lựa chọn có thể dựa vào thông tin đã biết từ lần truy cập trước, bản ghi HTTPS/SVCB, header `Alt-Svc`, chính sách của trình duyệt và khả năng của máy chủ. Nếu HTTP/3 chưa được quảng bá hoặc đường QUIC không hoạt động, client có thể dùng HTTP/2 hoặc HTTP/1.1 qua TCP tùy khả năng thương lượng và chính sách fallback.

| Giao thức HTTP | Giao thức truyền tải thường dùng | Cơ chế bảo mật |
|---|---|---|
| HTTP/1.1 | TCP | TLS khi dùng HTTPS |
| HTTP/2 | TCP | TLS trong hầu hết triển khai web hiện đại |
| HTTP/3 | QUIC trên UDP | TLS 1.3 được tích hợp vào quá trình bắt tay QUIC |

TCP và QUIC đều cung cấp truyền dữ liệu tin cậy theo luồng, nhưng có thiết kế khác nhau. TCP cung cấp một luồng byte có thứ tự; TLS tạo lớp bảo mật phía trên TCP. QUIC quản lý các luồng độc lập, kiểm soát tắc nghẽn và bảo mật trong cùng giao thức vận chuyển chạy trên UDP.

## 5. TCP: bắt tay trước khi gửi dữ liệu ứng dụng

Khi dùng TCP, hai đầu cần thiết lập kết nối bằng bắt tay ba bước (three-way handshake):

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN (seq = x)
    S-->>C: SYN-ACK (seq = y, ack = x+1)
    C->>S: ACK (ack = y+1)
    Note over C,S: Kết nối TCP đã thiết lập
```

Ba bước giúp hai phía đồng bộ số thứ tự ban đầu và xác nhận khả năng gửi/nhận. Sau khi TCP được thiết lập, client mới thực hiện TLS handshake nếu truy cập HTTPS trên TCP.

TCP cung cấp:

- Truyền luồng byte tin cậy và có thứ tự.
- Phát hiện mất gói và truyền lại dữ liệu cần thiết.
- Điều khiển luồng để bên gửi không làm tràn bộ đệm bên nhận.
- Điều khiển tắc nghẽn để điều chỉnh tốc độ gửi theo trạng thái mạng.

TCP không hiểu ranh giới thông điệp HTTP. Một lần gọi `send()` ở phía ứng dụng không bảo đảm tương ứng với một lần `recv()` ở phía nhận. HTTP hoặc TLS phải tự xác định ranh giới dữ liệu trong luồng byte.

## 6. QUIC: truyền tải hiện đại cho HTTP/3

QUIC được thiết kế để giảm một số hạn chế của việc xây dựng HTTP/3 trên TCP. QUIC chạy trên UDP nhưng tự cung cấp các cơ chế như truyền tin cậy, điều khiển tắc nghẽn, mã hóa, định danh kết nối và quản lý nhiều luồng.

Khác với TCP, QUIC không cần một bắt tay TCP riêng trước khi bắt tay bảo mật. QUIC sử dụng TLS 1.3 để xác thực và thiết lập khóa; các thông điệp TLS được mang trong quá trình bắt tay QUIC. Vì vậy, không nên mô tả HTTP/3 như một phiên TCP rồi mới chạy TLS ở phía trên.

Các đặc điểm chính:

- **Nhiều luồng độc lập:** dữ liệu của một stream bị mất không bắt buộc chặn việc giao dữ liệu đã sẵn sàng của các stream khác. Tuy nhiên, các stream vẫn chia sẻ tài nguyên và cơ chế điều khiển tắc nghẽn của kết nối QUIC.
- **Bảo mật tích hợp:** QUIC yêu cầu mã hóa dữ liệu truyền tải và dùng TLS 1.3 trong handshake.
- **Connection ID:** định danh kết nối có thể giúp duy trì kết nối khi địa chỉ IP hoặc cổng của client thay đổi, tùy chính sách và khả năng của endpoint.
- **Khởi tạo nhanh:** QUIC có thể hoàn tất handshake trong ít lượt trao đổi hơn so với TCP handshake rồi TLS handshake riêng biệt.
- **0-RTT khi nối lại:** client có thể gửi một số dữ liệu sớm khi có thông tin phiên phù hợp từ lần trước. Dữ liệu 0-RTT có rủi ro bị phát lại (replay), vì vậy máy chủ và ứng dụng phải giới hạn loại thao tác được phép gửi theo cơ chế này.

UDP bản thân không bảo đảm giao hàng, thứ tự hay truyền lại. Những chức năng đó do QUIC triển khai ở phía trên UDP. Nếu mạng chặn hoặc làm giảm chất lượng UDP, client có thể phải fallback sang TCP với HTTP/2 hoặc HTTP/1.1.

## 7. TLS: xác thực máy chủ và mã hóa dữ liệu

TLS (Transport Layer Security) bảo vệ dữ liệu giữa client và server khỏi việc nghe lén hoặc sửa đổi trên đường truyền, đồng thời xác thực danh tính máy chủ theo chứng thư số. Với HTTPS chạy trên TCP, TLS nằm phía trên TCP. Với HTTP/3, TLS 1.3 được tích hợp vào handshake QUIC.

Trong một TLS 1.3 handshake thông thường, các bước khái quát gồm:

1. Client gửi `ClientHello`, nêu phiên bản và bộ thuật toán hỗ trợ, tham số trao đổi khóa, cùng thông tin như SNI (Server Name Indication) và ALPN.
2. Server chọn tham số phù hợp, gửi `ServerHello` và các thông điệp handshake cần thiết, bao gồm chứng thư và bằng chứng sở hữu khóa riêng theo cấu hình.
3. Client kiểm tra chuỗi chứng thư, thời hạn, chữ ký, tên máy chủ và các chính sách tin cậy; hai phía hoàn tất trao đổi khóa và xác nhận handshake.
4. Hai phía dùng khóa phiên để mã hóa, xác thực dữ liệu truyền tải.

Sơ đồ đơn giản cho HTTPS trên TCP:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: TCP SYN
    S-->>C: TCP SYN-ACK
    C->>S: TCP ACK
    Note over C,S: TCP connected
    C->>S: TLS ClientHello (SNI, ALPN, key share)
    S-->>C: ServerHello, EncryptedExtensions, Certificate, CertificateVerify, Finished
    C->>S: Client Finished
    Note over C,S: Kênh TLS sẵn sàng
    C->>S: HTTP request được mã hóa
    S-->>C: HTTP response được mã hóa
```

Đây là sơ đồ rút gọn; số thông điệp và thứ tự chi tiết phụ thuộc TLS version, resumption và lựa chọn thuật toán. Với TLS 1.3 đầy đủ trên TCP, thường cần một lượt trao đổi sau khi TCP kết nối; TCP handshake đã tiêu tốn một lượt trước đó. Với QUIC, phần thiết lập vận chuyển và bảo mật được phối hợp nên không có TCP handshake riêng.

### Chứng thư số xác minh điều gì?

Chứng thư máy chủ thường gắn khóa công khai với một hoặc nhiều tên miền. Client kiểm tra chứng thư có chuỗi tin cậy dẫn tới CA được tin cậy, còn hiệu lực, phù hợp hostname yêu cầu và đáp ứng các điều kiện xác minh. Nếu hostname không khớp, chứng thư hết hạn hoặc chuỗi không đáng tin cậy, trình duyệt có thể cảnh báo hoặc từ chối kết nối.

TLS mã hóa nội dung HTTP, nhưng không làm mọi thông tin mạng biến mất. Địa chỉ IP đích, kích thước và thời điểm gói tin vẫn có thể quan sát được. Một số thông tin bắt tay có thể được bảo vệ tùy phiên bản và phần mở rộng; SNI truyền thống có thể tiết lộ hostname, trong khi ECH (Encrypted ClientHello) là cơ chế mới nhằm bảo vệ thêm một phần thông tin ClientHello khi được hỗ trợ.

## 8. ALPN: thương lượng giao thức ứng dụng

Một máy chủ có thể hỗ trợ nhiều phiên bản HTTP trên cùng cổng HTTPS. **ALPN (Application-Layer Protocol Negotiation)** cho phép client đề xuất các giao thức ứng dụng mà nó hỗ trợ trong quá trình bắt tay bảo mật, để hai bên thống nhất cách trao đổi sau đó.

Các định danh ALPN thường gặp:

| ALPN | Giao thức ứng dụng |
|---|---|
| `http/1.1` | HTTP/1.1 |
| `h2` | HTTP/2 |
| `h3` | HTTP/3, thương lượng trong QUIC |

Với HTTPS trên TCP, ALPN thường được thương lượng trong TLS handshake. Với HTTP/3, ALPN được thương lượng trong TLS 1.3 handshake tích hợp với QUIC. Client và server phải chọn giao thức phù hợp với transport đang dùng; `h3` không chạy trên một kết nối TCP thông thường.

ALPN không phải là DNS và cũng không phải là lựa chọn cổng. Nó là cơ chế để hai đầu thống nhất giao thức ứng dụng trong lúc thiết lập kênh bảo mật. DNS HTTPS/SVCB và `Alt-Svc` có thể cung cấp gợi ý về khả năng dịch vụ, còn ALPN xác nhận giao thức được chọn trong kết nối.

## 9. HTTP: gửi yêu cầu và nhận phản hồi

Khi kết nối bảo mật sẵn sàng và giao thức HTTP được thống nhất, client gửi yêu cầu tới máy chủ. Với HTTP/1.1, một request đơn giản có thể có dạng:

```http
GET /products?id=42 HTTP/1.1
Host: www.example.com
Accept: text/html
User-Agent: ExampleBrowser/1.0
```

Server có thể trả về:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: max-age=60

<!doctype html>
<html>
  <body>Product page</body>
</html>
```

Trong HTTP/1.1, dòng đầu chứa method, request target và phiên bản; các header cung cấp thông tin về nội dung, cache, xác thực hoặc khả năng xử lý. Phản hồi có status code, header và có thể có body. Với HTTP/2 và HTTP/3, thông điệp được biểu diễn dưới dạng frame trên các stream, không dùng nguyên dạng văn bản dòng như HTTP/1.1 trên đường truyền.

Một số status code thường gặp:

| Mã | Ý nghĩa khái quát | Ví dụ |
|---|---|---|
| `200 OK` | Yêu cầu thành công | Trả về trang hoặc dữ liệu |
| `301` / `308` | Chuyển hướng lâu dài | Địa chỉ tài nguyên đã chuyển |
| `302` / `307` | Chuyển hướng tạm thời | Client được hướng tới URL khác |
| `304 Not Modified` | Tài nguyên chưa thay đổi theo điều kiện cache | Client có thể dùng bản cache |
| `400 Bad Request` | Yêu cầu không hợp lệ | Cú pháp hoặc dữ liệu yêu cầu sai |
| `401 Unauthorized` | Cần xác thực | Thiếu hoặc sai thông tin xác thực |
| `403 Forbidden` | Máy chủ từ chối quyền truy cập | Người dùng không được phép truy cập |
| `404 Not Found` | Không tìm thấy tài nguyên | Đường dẫn không tồn tại |
| `429 Too Many Requests` | Client gửi quá nhiều yêu cầu | Cần giảm tốc hoặc chờ theo chính sách |
| `500 Internal Server Error` | Lỗi xử lý phía máy chủ | Ứng dụng server gặp lỗi không dự kiến |
| `503 Service Unavailable` | Dịch vụ tạm thời không thể đáp ứng | Quá tải hoặc đang bảo trì |

HTTP là giao thức không lưu trạng thái ứng dụng giữa các request theo mặc định. Server không tự động biết hai request liên tiếp thuộc cùng một phiên người dùng nếu ứng dụng không dùng cookie, token hoặc cơ chế trạng thái khác.

## 10. HTTP/1.1, HTTP/2 và HTTP/3 khác nhau ra sao?

Các phiên bản HTTP giữ mô hình yêu cầu/phản hồi ở tầng ứng dụng nhưng khác cách mã hóa và ghép kênh dữ liệu.

| Đặc điểm | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Transport phổ biến | TCP | TCP | QUIC trên UDP |
| Cách biểu diễn | Văn bản và body | Binary frames | Binary frames trên QUIC streams |
| Ghép kênh | Có thể dùng nhiều kết nối; pipelining ít được dùng rộng rãi | Nhiều stream trên một kết nối TCP | Nhiều stream độc lập trên một kết nối QUIC |
| Nén header | Không có cơ chế nén header chuẩn như HTTP/2 | HPACK | QPACK |
| Ảnh hưởng mất gói | TCP truyền lại làm luồng byte chờ dữ liệu thiếu | Mất gói TCP có thể chặn dữ liệu các stream khác | Mất dữ liệu ở một stream không nhất thiết chặn stream khác |

HTTP/1.1 hỗ trợ persistent connection để nhiều request có thể dùng lại cùng kết nối. Nếu đóng kết nối sau mỗi request, hệ thống phải trả thêm chi phí thiết lập TCP và TLS. Trình duyệt thường mở một số kết nối song song để tải nhiều tài nguyên.

HTTP/2 đưa nhiều stream logic vào một kết nối TCP. Nhờ vậy, nhiều request và response có thể xen kẽ frame trên cùng kết nối, giảm nhu cầu mở nhiều socket. Tuy nhiên, TCP vẫn cung cấp một luồng byte có thứ tự; khi một đoạn dữ liệu TCP bị mất, dữ liệu phía sau trên cùng kết nối có thể phải chờ truyền lại. Đây là hiện tượng head-of-line blocking ở tầng transport.

HTTP/3 dùng QUIC streams để giảm tình trạng một stream bị mất dữ liệu làm chặn các stream khác ở tầng giao vận. Dẫu vậy, các stream vẫn chia sẻ băng thông và điều khiển tắc nghẽn của kết nối; mất gói vẫn có thể làm chậm stream liên quan và ảnh hưởng hiệu năng tổng thể.

Không nên hiểu rằng HTTP/3 luôn nhanh hơn trong mọi mạng. Hiệu năng phụ thuộc độ trễ, mất gói, chất lượng UDP, máy chủ, client, nội dung, cache và cách triển khai. QUIC có thể cải thiện thời gian bắt tay và ghép kênh trong một số điều kiện, nhưng vẫn cần đo trên tải thực tế.

## 11. Kết nối lâu dài, tái sử dụng và chuyển hướng

Sau khi đã thiết lập TCP/TLS hoặc QUIC, trình duyệt thường giữ kết nối để sử dụng lại cho các request tiếp theo cùng origin hoặc trong một số điều kiện cho origin khác. Tái sử dụng tránh lặp lại DNS, bắt tay TCP và TLS, giúp giảm độ trễ cũng như công việc máy chủ.

Khi server trả redirect như `301`, `302`, `307` hoặc `308`, trình duyệt đọc header `Location` rồi xử lý URL đích. Nếu hostname hoặc origin thay đổi, có thể cần tra cứu DNS và thiết lập kết nối mới. Nếu redirect vẫn cùng origin và kết nối hiện tại còn phù hợp, trình duyệt có thể tái sử dụng kết nối.

Trang HTML cũng thường tham chiếu CSS, JavaScript, ảnh, font và API. Mỗi tài nguyên có thể tạo thêm HTTP request. Nếu tài nguyên nằm trên hostname khác, trình duyệt có thể phải phân giải DNS và kết nối tới origin đó. Vì thế, một lần mở trang có thể tạo ra nhiều request và nhiều kết nối, dù người dùng chỉ nhập một URL.

DNS cache và connection reuse là hai cơ chế riêng. DNS cache giữ câu trả lời tên miền trong thời hạn phù hợp; connection reuse giữ một kênh truyền đã thiết lập. Một hostname có thể đã có IP trong cache nhưng trình duyệt vẫn cần mở kết nối mới nếu không có kết nối phù hợp. Ngược lại, khi đã có kết nối dùng được, trình duyệt có thể gửi request mà không cần phân giải DNS lại.

## 12. Đọc thời gian tải trang theo từng giai đoạn

Khi điều tra một trang tải chậm, cần phân tách các giai đoạn thay vì chỉ nhìn tổng thời gian. Trong công cụ Developer Tools của trình duyệt, tab Network thường hiển thị các mốc như:

- **Queueing / Stalled:** thời gian chờ tài nguyên, giới hạn kết nối, proxy hoặc công việc nội bộ của trình duyệt.
- **DNS Lookup:** thời gian phân giải tên miền, nếu cần tra cứu mới.
- **Initial connection:** thời gian thiết lập kết nối transport như TCP hoặc QUIC.
- **SSL/TLS:** thời gian bắt tay bảo mật khi có giai đoạn riêng được hiển thị.
- **Request sent:** thời gian gửi yêu cầu lên máy chủ.
- **Waiting for server response (TTFB):** thời gian từ lúc gửi request đến byte phản hồi đầu tiên; bao gồm mạng chiều đi, xử lý server và mạng chiều về.
- **Content download:** thời gian tải phần còn lại của response body.

Các mốc hiển thị phụ thuộc trình duyệt, giao thức và việc có tái sử dụng kết nối hay không. Khi kết nối đã được dùng lại, DNS, TCP và TLS có thể không xuất hiện như các giai đoạn mới cho request đó. Với HTTP/3, phần QUIC handshake có thể được hiển thị khác với TLS trên TCP.

Một cách diễn giải sơ bộ:

| Dấu hiệu | Khu vực cần điều tra |
|---|---|
| DNS Lookup kéo dài | Resolver, cache DNS, cấu hình mạng, độ trễ tới DNS server |
| Initial connection kéo dài | RTT, mất gói, firewall, proxy, TCP/QUIC handshake |
| TLS kéo dài hoặc lỗi chứng thư | Chứng thư, chuỗi CA, đồng hồ hệ thống, cấu hình TLS và thiết bị trung gian |
| TTFB cao | Xử lý ứng dụng, truy vấn DB, hàng đợi, cache server hoặc mạng |
| Content download lâu | Kích thước response, nén, băng thông, mất gói hoặc tốc độ client |
| Nhiều request chờ Stalled | Giới hạn socket/stream, ưu tiên tài nguyên hoặc nghẽn phía client |

TTFB không chỉ đo thời gian xử lý ở server. Nó còn bao gồm độ trễ truyền mạng và thời gian các lớp trung gian xử lý. Muốn xác định nguyên nhân cần ghép dữ liệu browser timing với log, trace và metric phía server.

## 13. Thực hành quan sát từng lớp

Các công cụ dòng lệnh giúp quan sát DNS, kết nối và TLS. Các ví dụ sau dùng hostname `www.example.com`; thay bằng tên miền được phép kiểm tra trong môi trường thực hành.

### Tra cứu DNS

```bash
# Tra cứu IPv4
dig A www.example.com

# Tra cứu IPv6
dig AAAA www.example.com

# Tra cứu bản ghi HTTPS nếu resolver và máy chủ hỗ trợ
dig HTTPS www.example.com
```

Quan sát phần answer, CNAME nếu có, TTL và thời gian truy vấn. Nếu kết quả khác nhau giữa các lần, hãy xem cache, TTL, vị trí resolver, cân bằng tải DNS và cấu hình split-horizon.

### Kiểm tra TCP

```bash
# Xem đường đi và thời gian phản hồi mạng ở mức cơ bản
ping www.example.com

# Kiểm tra cổng HTTPS có thể kết nối bằng công cụ netcat nếu được cài đặt
nc -vz www.example.com 443
```

`ping` dùng ICMP nên không chứng minh cổng TCP 443 hoạt động; firewall có thể chặn ICMP trong khi HTTPS vẫn dùng được. `nc` kiểm tra khả năng thiết lập kết nối TCP tới cổng, nhưng không xác minh TLS hay HTTP.

### Kiểm tra TLS và chứng thư

```bash
openssl s_client -connect www.example.com:443 \
  -servername www.example.com -alpn h2
```

`-servername` gửi SNI để server chọn cấu hình chứng thư phù hợp; `-alpn h2` đề xuất HTTP/2. Có thể xem chuỗi chứng thư, thông tin giao thức TLS và kết quả thương lượng ALPN. Kết quả phụ thuộc phiên bản OpenSSL, cấu hình server và đường mạng.

### Quan sát HTTP

```bash
# Hiển thị header và thông tin kết nối ở chế độ verbose
curl -v https://www.example.com/

# Hiển thị thời gian DNS, TCP, TLS, TTFB và tổng thời gian
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  https://www.example.com/

# Yêu cầu HTTP/2 nếu curl được build với hỗ trợ tương ứng
curl --http2 -I https://www.example.com/

# Yêu cầu HTTP/3 nếu curl được build với hỗ trợ QUIC/HTTP3
curl --http3 -I https://www.example.com/
```

`curl` có thể tái sử dụng kết nối trong cùng một tiến trình khi thực hiện nhiều request phù hợp. Các trường thời gian là mốc tích lũy của quá trình truy cập; ví dụ `time_appconnect` thường đo thời điểm hoàn tất bắt tay TLS trên đường TCP, còn với HTTP/3 cách diễn giải phụ thuộc bản build và phiên bản curl. Không phải bản curl nào cũng hỗ trợ `--http3`.

## 14. Vì sao một lần truy cập có thể thất bại?

Lỗi truy cập có thể phát sinh ở nhiều tầng. Xác định đúng tầng giúp chọn cách điều tra phù hợp:

| Biểu hiện | Tầng có thể liên quan | Ví dụ nguyên nhân |
|---|---|---|
| `NXDOMAIN` | DNS | Tên miền không tồn tại theo dữ liệu DNS được resolver trả về |
| `SERVFAIL` | DNS | Resolver không hoàn tất được truy vấn hoặc xác thực dữ liệu thất bại |
| Timeout phân giải | DNS/mạng | Resolver không phản hồi, mạng chặn hoặc mất gói |
| Connection refused | TCP/đích | Không có dịch vụ lắng nghe ở cổng hoặc thiết bị đích chủ động từ chối |
| Connection timeout | Mạng/TCP/QUIC | Gói tin bị lọc, đường mạng lỗi hoặc máy chủ không phản hồi |
| Certificate name mismatch | TLS | Tên trong chứng thư không khớp hostname URL |
| Certificate expired / untrusted | TLS | Chứng thư hết hạn, chuỗi CA không được tin cậy hoặc đồng hồ hệ thống sai |
| ALPN negotiation failure | TLS/QUIC | Hai phía không thống nhất được giao thức ứng dụng phù hợp |
| HTTP `404` | HTTP/ứng dụng | Máy chủ nhận request nhưng không tìm thấy tài nguyên |
| HTTP `429` hoặc `503` | HTTP/ứng dụng | Giới hạn tốc độ, quá tải hoặc dịch vụ tạm thời không sẵn sàng |

Một lỗi hiển thị ở trình duyệt đôi khi chỉ là thông báo tổng quát. Cần xem chi tiết Network, log resolver, log TLS hoặc mã trạng thái HTTP để biết yêu cầu đã đi tới tầng nào.

## 15. Tình huống tổng hợp: mở một trang HTTPS lần đầu

Giả sử người dùng lần đầu truy cập `https://shop.example.net/items/7` và trình duyệt chưa có kết nối phù hợp:

1. Trình duyệt phân tích URL: scheme là HTTPS, hostname là `shop.example.net`, cổng mặc định là 443, path là `/items/7`.
2. Trình duyệt kiểm tra cache DNS. Nếu chưa có câu trả lời hợp lệ, resolver tìm bản ghi cần thiết và trả về địa chỉ IPv4/IPv6 cùng thông tin dịch vụ nếu có.
3. Client chọn địa chỉ đích và giao thức khả dụng. Nếu có thể dùng HTTP/3, client có thể khởi tạo QUIC trên UDP; nếu dùng HTTP/2 hoặc HTTP/1.1, client mở TCP.
4. Với TCP, client và server thực hiện bắt tay ba bước. Sau đó TLS 1.3 handshake xác thực server, thiết lập khóa và thương lượng ALPN như `h2` hoặc `http/1.1`.
5. Với QUIC, handshake vận chuyển và TLS 1.3 được phối hợp; ALPN có thể chọn `h3`. Không có bước TCP handshake riêng.
6. Client gửi HTTP request chứa method, path, authority/host và các header phù hợp. Dữ liệu được mã hóa trên kênh HTTPS.
7. Server hoặc hệ thống phía sau xử lý request, có thể truy vấn cache hay DBMS, rồi trả status, header và body.
8. Trình duyệt nhận response, kiểm tra chính sách cache và hiển thị HTML. Nó có thể tiếp tục tải CSS, JavaScript, ảnh hoặc gọi API, tạo thêm request trên các kết nối hiện có hoặc mở kết nối khác.

Ở lần truy cập tiếp theo, trình duyệt có thể dùng DNS cache, tái sử dụng kết nối hoặc nối lại TLS/QUIC bằng thông tin phiên. Khi đó, thời gian tải có thể giảm vì một số bước đã được thực hiện trước đó.

## 16. Những nhầm lẫn thường gặp

- **Cho rằng DNS luôn phải hỏi root server:** recursive resolver thường trả lời từ cache; các bước truy vấn có thể đã được thực hiện trước đó.
- **Cho rằng DNS trả về một địa chỉ IP duy nhất:** hostname có thể có nhiều bản ghi A/AAAA, CNAME hoặc thông tin dịch vụ khác.
- **Cho rằng DNSSEC mã hóa truy vấn:** DNSSEC xác thực dữ liệu; DoT/DoH mới mã hóa kênh tới resolver.
- **Cho rằng HTTPS luôn dùng TCP:** HTTP/3 chạy trên QUIC qua UDP; HTTP/1.1 và HTTP/2 thường chạy trên TCP.
- **Cho rằng QUIC chỉ là UDP:** UDP chỉ là nền vận chuyển datagram; QUIC bổ sung truyền tin cậy, stream, điều khiển tắc nghẽn và bảo mật.
- **Cho rằng TLS luôn diễn ra sau TCP:** với HTTP/3, TLS 1.3 handshake được tích hợp vào QUIC, không có TCP handshake trước đó.
- **Cho rằng chứng thư hợp lệ nghĩa là nội dung trang an toàn:** chứng thư giúp xác thực danh tính máy chủ theo tên miền và thiết lập kênh mã hóa; nó không chứng minh nội dung hay ứng dụng không có lỗi.
- **Cho rằng HTTP/2 loại bỏ mọi head-of-line blocking:** HTTP/2 ghép nhiều stream nhưng vẫn chạy trên một luồng byte TCP; mất gói TCP có thể chặn dữ liệu phía sau.
- **Cho rằng HTTP/3 không bị ảnh hưởng bởi mất gói:** QUIC giảm chặn chéo giữa các stream, nhưng stream bị mất dữ liệu vẫn phải chờ truyền lại và các stream chia sẻ điều khiển tắc nghẽn.
- **Cho rằng mỗi request đều tạo kết nối mới:** trình duyệt thường tái sử dụng kết nối phù hợp để giảm chi phí.
- **Cho rằng fragment được gửi lên server:** phần sau dấu `#` thường chỉ được trình duyệt dùng ở phía client và không nằm trong HTTP request target.

## 17. Tự kiểm tra

**Tình huống 1:** Trình duyệt đã có địa chỉ IP của `api.example.com` trong DNS cache nhưng vẫn mất thời gian thiết lập kết nối HTTPS. Vì sao?

**Gợi ý:** DNS cache chỉ tránh tra cứu tên. Client vẫn có thể phải mở TCP hoặc QUIC và hoàn tất TLS/QUIC handshake nếu chưa có kết nối phù hợp.

**Tình huống 2:** Một trang dùng HTTP/2 trên TCP có nhiều request đang truyền. Một segment TCP bị mất. Vì sao dữ liệu của những stream khác cũng có thể bị chậm?

**Gợi ý:** TCP cung cấp một luồng byte có thứ tự. Dữ liệu phía sau đoạn bị mất không được giao lên tầng trên cho đến khi phần thiếu được truyền lại, dù HTTP/2 có nhiều stream logic.

**Tình huống 3:** Máy chủ hỗ trợ HTTP/3 nhưng một số client vẫn dùng HTTP/2. Điều gì có thể giải thích?

**Gợi ý:** Client có thể chưa biết endpoint hỗ trợ HTTP/3, DNS/Alt-Svc chưa cung cấp gợi ý, mạng chặn UDP hoặc client không hỗ trợ QUIC. Client có thể fallback sang TCP.

**Tình huống 4:** Chứng thư TLS có chuỗi CA hợp lệ nhưng trình duyệt báo hostname không khớp. Kết nối có nên được xem là đã xác thực đúng máy chủ không?

**Gợi ý:** Chưa. Client còn phải kiểm tra tên máy chủ trong chứng thư khớp hostname của URL. Chuỗi CA hợp lệ không thay thế bước kiểm tra hostname.

Khi lần theo được các bước phân giải tên, chọn transport, bắt tay bảo mật, thương lượng HTTP và xử lý phản hồi, người học có thể giải thích độ trễ và lỗi của một lần truy cập web theo từng tầng. Đây là nền tảng để phân tích mạng ứng dụng, bảo mật kênh truyền và hiệu năng của các dịch vụ phân tán.
