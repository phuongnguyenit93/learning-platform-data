# Phiên TLS, tái sử dụng phiên và tác động đến hiệu năng trong Nginx

## 1. Vì sao một kết nối HTTPS mới có chi phí?

Khi trình duyệt mở `https://app.example.test`, HTTP không được gửi ngay dưới dạng văn bản rõ trên mạng. Client và máy chủ cần thiết lập kênh TLS: thỏa thuận phiên bản và thuật toán mật mã, xác thực chứng chỉ, trao đổi thông tin tạo khóa rồi mới bảo vệ dữ liệu ứng dụng.

Trong kiến trúc Nginx reverse proxy, máy chủ **kết thúc TLS ở Nginx** thường đảm nhận nhiều công việc:

1. Nhận kết nối TCP hoặc kết nối QUIC phù hợp với giao thức.
2. Thực hiện TLS handshake cho các kết nối HTTPS mới.
3. Chọn chứng chỉ theo SNI, nếu cấu hình nhiều virtual host TLS.
4. Thương lượng giao thức ứng dụng qua ALPN, chẳng hạn HTTP/1.1 hoặc HTTP/2.
5. Giải mã HTTP request, chọn `location` và chuyển request đến `upstream`.
6. Mã hóa response trước khi trả về client.

TLS cung cấp tính bí mật, toàn vẹn và xác thực đầu cuối của chặng TLS được thiết lập, nhưng thao tác handshake tiêu tốn lượt trao đổi mạng và tài nguyên tính toán. Khi rất nhiều client thường xuyên tạo kết nối mới, chi phí này có thể làm tăng độ trễ và tải CPU.

**TLS session resumption** (tái sử dụng phiên TLS) cho phép client và server đã có quan hệ TLS hợp lệ trước đó thiết lập **một kết nối TLS mới** với ít công việc hơn so với handshake đầy đủ, tùy phiên bản TLS và cơ chế hỗ trợ.

Trong module **NETWORK_PROXY_NGINX**, kiến thức này liên quan trực tiếp tới HTTPS virtual host, cân bằng tải nhiều máy Nginx, upstream HTTPS, latency, CPU, logging và các quyết định triển khai an toàn.

**Mục tiêu học tập:** sau bài này, người học có thể phân biệt kết nối TCP/HTTP keepalive với TLS session resumption, hiểu session ID, session ticket và PSK, giải thích TLS 1.2/TLS 1.3, cấu hình Nginx đúng mục đích, nhận diện rủi ro 0-RTT và đo tỷ lệ resumed handshake cùng tác động hiệu năng.

## 2. Bốn khái niệm không được đánh đồng

| Khái niệm | Điều được giữ lại | Có bắt đầu một TLS handshake mới? |
| --- | --- | --- |
| **HTTP keepalive / connection reuse** | Kết nối mạng hiện có giữa client và Nginx | **Không**, nếu vẫn dùng đúng kết nối TLS đang mở |
| **TLS session resumption** | Thông tin phiên TLS từ một lần kết nối trước | **Có**, nhưng có thể là resumed handshake ngắn hơn |
| **HTTP/2 multiplexing** | Nhiều stream HTTP đồng thời trên một kết nối HTTP/2 | Không bắt đầu handshake mới cho từng stream |
| **Cookie/session đăng nhập của ứng dụng** | Danh tính hoặc trạng thái đăng nhập ở lớp HTTP/ứng dụng | Không quyết định cơ chế TLS handshake |

Ví dụ người dùng tải trang web có 30 tài nguyên:

- Nếu trình duyệt gửi nhiều request trên **một kết nối HTTPS còn mở**, thường không cần 30 TLS handshake.
- Nếu kết nối đó đóng và trình duyệt mở một kết nối HTTPS khác, client có thể **resume một phiên TLS** nếu các điều kiện phù hợp.
- Nếu session TLS không thể resume, kết nối mới phải thực hiện một full handshake.
- Người dùng vẫn có thể còn đăng nhập nhờ cookie ngay cả khi kết nối TLS mới không được resume; ngược lại, resumption thành công **không phải bằng chứng người dùng có quyền truy cập ứng dụng**.

Sơ đồ phân biệt:

~~~mermaid
flowchart TD
    A["Client muốn gửi HTTP request"] --> B{"Có kết nối TLS đang mở và dùng được?"}
    B -->|"Có"| C["Tái sử dụng kết nối: không handshake mới"]
    B -->|"Không"| D["Mở kết nối mới"]
    D --> E{"Có trạng thái resumption hợp lệ và server chấp nhận?"}
    E -->|"Có"| F["Resumed TLS handshake"]
    E -->|"Không"| G["Full TLS handshake"]
    C --> H["HTTP request / response"]
    F --> H
    G --> H
~~~

**Trọng tâm:** bật TLS session resumption không thay thế các tối ưu tái sử dụng kết nối HTTP. Ngược lại, HTTP/2 và HTTP keepalive tốt có thể khiến số handshake mới giảm, từ đó giảm cả cơ hội và nhu cầu session resumption.

## 3. Full TLS handshake diễn ra ra sao?

### 3.1. Bản chất của TLS handshake

Trong handshake, client và server thỏa thuận tham số giao thức, xác thực máy chủ bằng certificate chain, tạo khóa bí mật cho kết nối và xác nhận hai bên đã sẵn sàng trao đổi dữ liệu được bảo vệ.

Một kết nối TLS thông thường không chỉ phụ thuộc vào CPU Nginx:

- **RTT mạng:** thời gian một vòng trao đổi thông điệp giữa client và server.
- **DNS:** client cần tìm IP đích trước khi kết nối nếu chưa có thông tin.
- **TCP connection establishment:** thêm chi phí khi dùng HTTPS qua TCP.
- **Chứng chỉ:** chain dài, chữ ký, thuật toán, thiết bị và khả năng cache có thể ảnh hưởng thời gian.
- **TLS library / phần cứng:** xử lý handshake và bảo vệ dữ liệu.
- **ALPN và giao thức HTTP:** ảnh hưởng khả năng dùng HTTP/2 multiplex và số kết nối mới.

Nếu Nginx đứng sau CDN/load balancer kết thúc TLS, browser sẽ handshake với **thiết bị kết thúc TLS thật sự**, không nhất thiết với Nginx phía sau.

### 3.2. TLS 1.2 và TLS 1.3 khác nhau về vòng trao đổi

| Trường hợp | Số RTT TLS handshake theo mô hình phổ biến | Ý nghĩa |
| --- | --- | --- |
| TLS 1.2 full handshake | Khoảng 2 RTT cho phần TLS | Client/server phải trao đổi nhiều bước hơn |
| TLS 1.2 resumed handshake | Khoảng 1 RTT cho phần TLS | Giảm lượt trao đổi và công việc handshake |
| TLS 1.3 full handshake | Khoảng 1 RTT cho phần TLS | Giảm latency handshake so với TLS 1.2 full |
| TLS 1.3 resumed handshake | Thông thường vẫn khoảng 1 RTT nếu **không dùng 0-RTT** | Có thể giảm công việc mật mã, nhưng không mặc định bỏ thêm một RTT |
| TLS 1.3 0-RTT early data | Có thể gửi một phần application data trước khi handshake hoàn tất | Có rủi ro replay; phải được cho phép và xử lý riêng |

Đây là mô hình **RTT của phần TLS**, chưa tính đầy đủ DNS, TCP, độ trễ ứng dụng, proxy trung gian và đặc tính transport. Không suy từ bảng rằng mọi request TLS 1.3 resume đều nhanh hơn chính xác một RTT.

### 3.3. Minh họa full handshake TLS 1.3

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx TLS
    C->>N: ClientHello (TLS version, key share, SNI, ALPN)
    N-->>C: ServerHello + tham số xác thực/khóa
    N-->>C: Certificate, CertificateVerify, Finished
    C->>N: Xác minh chứng chỉ và gửi Finished
    C->>N: HTTP request được TLS bảo vệ
    N-->>C: HTTP response được TLS bảo vệ
~~~

Sơ đồ chỉ nêu các thông điệp chính. TLS 1.3 mã hóa nhiều handshake message sau ServerHello; thứ tự chi tiết và việc gửi dữ liệu ứng dụng có thể thay đổi theo cách đóng gói/phân đoạn.

## 4. Tái sử dụng phiên TLS hoạt động theo ý tưởng nào?

Sau một handshake thành công, client và server có thể lưu hoặc trao đổi **thông tin cho phép resumption**. Ở kết nối TLS mới:

1. Client trình bày dấu hiệu/trạng thái phiên có thể tiếp tục, ví dụ session ID hoặc ticket tùy phiên bản.
2. Server quyết định thông tin đó còn hợp lệ và có thể được chấp nhận hay không.
3. Nếu chấp nhận, hai bên thực hiện resumed handshake thay vì full handshake.
4. Nếu không chấp nhận, client có thể tiếp tục bằng full handshake hợp lệ; việc resumption thất bại **không nhất thiết** khiến HTTPS thất bại.

Những điều kiện ảnh hưởng gồm:

- Phiên chưa hết hạn và client còn giữ thông tin phù hợp.
- Phiên bản TLS, thuật toán và chính sách bảo mật hai phía tương thích.
- Server còn trạng thái phiên trong cache hoặc có khóa giải mã/xác minh session ticket phù hợp.
- Client quay lại đúng hệ thống/nhóm máy có thể chấp nhận trạng thái resumption.
- Server có thể từ chối resumption khi certificate/policy/config thay đổi theo yêu cầu triển khai.

**Không nhầm với tái sử dụng khóa mã hóa của mọi connection.** TLS xây dựng khóa bảo vệ traffic theo kết nối; resumption tận dụng trạng thái đã thiết lập để giảm chi phí handshake chứ không có nghĩa dùng lại vô hạn khóa truyền dữ liệu của một TCP connection cũ.

## 5. Session ID, session ticket và TLS 1.3 PSK

### 5.1. TLS 1.2 session ID: server nhớ phiên

Ở mô hình resumption dựa trên **session ID**, server duy trì trạng thái phiên trong session cache. Client giữ định danh phiên và có thể đề xuất dùng lại ở kết nối mới.

~~~text
Lần 1:
Client --full handshake--> Nginx
Nginx lưu session state vào cache
Client lưu session ID

Lần 2:
Client --session ID--> Nginx
Nginx tra session cache
Nếu có và hợp lệ -> resumed handshake
~~~

Hệ quả vận hành:

- Nếu cache đầy, phiên bị loại hoặc hết hạn, resumption có thể không xảy ra.
- Nếu có nhiều worker Nginx, cần thiết kế cách chia sẻ session state trong phạm vi server cho phù hợp.
- Nếu có nhiều **máy Nginx độc lập**, cache cục bộ của mỗi máy không tự đồng bộ trạng thái phiên với các máy khác.

### 5.2. TLS 1.2 session ticket: server không cần giữ toàn bộ state theo session ID

Với cơ chế **session ticket**, server phát một ticket được bảo vệ mật mã chứa/tham chiếu trạng thái cần để resume. Client giữ ticket và gửi lại khi có kết nối mới; server cần khóa ticket tương ứng để xử lý.

~~~text
Lần 1: Full handshake -> Nginx phát session ticket cho client
Lần 2: Client gửi ticket -> Nginx kiểm tra/giải mã -> resume nếu hợp lệ
~~~

Ưu điểm có thể bao gồm giảm phụ thuộc vào session cache theo từng client. Đổi lại, **quản lý khóa ticket** trở nên rất quan trọng. Khóa bị chia sẻ quá rộng, không được xoay vòng hoặc bị rò rỉ có thể làm suy yếu bảo mật; các triển khai cần chính sách tạo, phân phối, lưu trữ và loại bỏ khóa cũ.

### 5.3. TLS 1.3: resumption dựa trên PSK/ticket

TLS 1.3 sử dụng cơ chế **pre-shared key (PSK) cho resumption**, thường được phân phối qua `NewSessionTicket` sau handshake. Client có thể dùng ticket tương ứng để đề xuất resumed handshake cho một kết nối mới.

Các điểm cần nhớ:

- TLS 1.3 không vận hành theo cơ chế resumption session ID của TLS 1.2 như một lựa chọn tương đương.
- Client cần **nhận được ticket**; chỉ vì handshake lần đầu thành công không có nghĩa client đã có đủ thông tin để thử resume lần sau.
- Resumed TLS 1.3 handshake có thể dùng trao đổi khóa mới (chẳng hạn PSK + ephemeral Diffie–Hellman) để duy trì đặc tính bảo mật mong muốn.
- Một resumed TLS 1.3 handshake **không tự động là 0-RTT**. 0-RTT là chức năng riêng, thường không cần bật để hưởng lợi từ resumption.
- Việc tắt session tickets có thể làm mất khả năng resumption dựa trên ticket của TLS 1.3, tùy stack và chính sách đang dùng.

### 5.4. Bảng đối chiếu

| Cơ chế | Trạng thái quan trọng nằm ở đâu? | Vấn đề vận hành |
| --- | --- | --- |
| TLS 1.2 session ID | Cache phía server và ID phía client | Dung lượng, thời hạn, chia sẻ giữa worker/server |
| TLS 1.2 session ticket | Ticket ở client, khóa xử lý ticket ở server | Quản lý/luân chuyển khóa, phạm vi tin cậy |
| TLS 1.3 PSK từ ticket | Ticket/PSK phía client và cơ chế xử lý phía server | Phát hành ticket, key rotation, TTL, hỗ trợ resumption |

Đừng dùng từ "TLS session" để chỉ cookie đăng nhập: hai loại trạng thái này không thay thế nhau và do các tầng khác nhau quản lý.

## 6. Nginx: `ssl_session_cache` và `ssl_session_timeout`

### 6.1. Cấu hình cơ sở cho HTTPS virtual host

Ví dụ Nginx kết thúc TLS ở cổng 443 rồi chuyển HTTP tới một backend nội bộ:

~~~nginx
# Đặt trong http; đường dẫn chứng chỉ và backend là ví dụ lab.
upstream web_backend {
    server 127.0.0.1:8080;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_session_cache shared:TLSCache:20m;
    ssl_session_timeout 30m;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://web_backend;
    }
}
~~~

Đây là ví dụ cấu hình, **không thể chạy nguyên vẹn** nếu chưa có chứng chỉ hợp lệ, thư mục TLS phù hợp và backend thật sự lắng nghe ở cổng 8080. `ssl_protocols TLSv1.2 TLSv1.3;` yêu cầu Nginx/OpenSSL build hỗ trợ cả hai phiên bản; kiểm tra trước khi triển khai.

Trong ví dụ:

- `ssl_session_cache shared:TLSCache:20m;` tạo vùng nhớ chia sẻ cho thông tin session được Nginx hỗ trợ cache. Nhiều worker trên **cùng một Nginx instance** có thể sử dụng vùng này.
- `ssl_session_timeout 30m;` xác định thời gian sống cấu hình cho các session TLS có thể được tái sử dụng. Chính sách ticket/PSK và client vẫn có thể đặt thêm giới hạn riêng.
- Các directive ảnh hưởng **kết nối HTTPS client → Nginx**. Chúng không tự điều khiển kết nối HTTP/HTTPS từ Nginx đến backend.

### 6.2. Các giá trị thường gặp của `ssl_session_cache`

| Cấu hình | Ý nghĩa khái quát | Điều cần cân nhắc |
| --- | --- | --- |
| `ssl_session_cache off;` | Không dùng cơ chế session cache và ngăn tái sử dụng theo ngữ nghĩa cấu hình này | Có thể ảnh hưởng resumption; không nên bật chỉ vì nghĩ an toàn hơn |
| `ssl_session_cache none;` | Không lưu session trong cache theo cơ chế này | Khác `off` ở hành vi thông báo hỗ trợ resumption; cần đọc tài liệu phiên bản |
| `ssl_session_cache builtin:...` | Dùng cache tích hợp từ thư viện TLS theo kiểu cục bộ | Phạm vi theo worker/process và hiệu năng có thể khác |
| `ssl_session_cache shared:NAME:SIZE;` | Vùng cache chia sẻ giữa worker thuộc Nginx instance | Thường phù hợp để nhiều worker có thể resume bằng cache chung |

Cơ chế triển khai có thể thay đổi theo phiên bản Nginx, OpenSSL và ticket configuration. Không suy luận rằng **có `shared` cache** là mọi TLS connection mới chắc chắn được resume.

### 6.3. Shared cache có phải cache chung giữa nhiều máy?

**Không.** Tên `shared:TLSCache:20m` chỉ định vùng bộ nhớ chia sẻ của một Nginx instance, không tự tạo cache phân tán giữa:

~~~text
Nginx Edge A: shared:TLSCache:20m
Nginx Edge B: shared:TLSCache:20m
~~~

Nếu client full handshake ở A rồi kết nối mới được load balancer đưa đến B, B có thể không có session state tương ứng để resume bằng cơ chế session ID. Với tickets, việc resume giữa A/B còn phụ thuộc hai máy có thể xử lý ticket với **khóa và chính sách phù hợp** hay không.

Thiết kế TLS termination nhiều node cần cân nhắc cả độ an toàn khóa ticket và khả năng người dùng chuyển node, không chỉ ghi cùng tên cache trong hai file `nginx.conf`.

### 6.4. Thời gian sống bao nhiêu là hợp lý?

Không có một `ssl_session_timeout` tối ưu cho mọi ứng dụng:

- Thời gian ngắn hơn giới hạn thời gian session có thể được resume nhưng tăng khả năng phải full handshake khi người dùng quay lại.
- Thời gian dài hơn tăng cơ hội resume, nhưng cũng kéo dài thời gian trạng thái liên quan được chấp nhận nếu các điều kiện khác còn hợp lệ.
- Client có thể đóng trình duyệt, xóa state, làm mới ticket hoặc giới hạn thời gian cache độc lập với Nginx.
- Thay chứng chỉ, chính sách bảo mật hoặc ticket key có thể làm một số session không còn resume được trước khi hết timeout.

Nên đo **tỷ lệ resumption và tải CPU thực tế**, sau đó chọn thời gian sống theo nhu cầu truy cập, chính sách khóa và mức rủi ro chấp nhận được.

## 7. `ssl_session_tickets` và bài toán xoay vòng khóa

### 7.1. Session ticket giúp gì?

Session ticket hỗ trợ client trình bày trạng thái resumption khi quay lại. Về vận hành, một Nginx có thể phục vụ nhiều kết nối mới mà không cần lưu toàn bộ phiên theo cách giống session ID.

Nginx có directive:

~~~nginx
ssl_session_tickets on;
~~~

Hoặc:

~~~nginx
ssl_session_tickets off;
~~~

Hai dòng là **hai lựa chọn thay thế**, không phải cấu hình nên đặt cạnh nhau. Quyết định bật/tắt cần xét TLS 1.2, TLS 1.3, phiên bản Nginx/OpenSSL, cách ticket keys được quản lý và chính sách bảo mật.

**Không có quy tắc đơn giản “tắt tickets luôn tốt nhất”.** Trong TLS 1.3, resumption thường sử dụng ticket/PSK; vô hiệu hóa tickets có thể làm giảm đáng kể khả năng TLS 1.3 resume. Ngược lại, dùng khóa ticket tĩnh lâu dài hoặc bảo vệ kém là một rủi ro an ninh nghiêm trọng.

### 7.2. `ssl_session_ticket_key` là tài liệu nhạy cảm

Nginx cho phép một số cấu hình cung cấp khóa ticket qua các file:

~~~nginx
# Chỉ minh họa cú pháp, KHÔNG dùng các đường dẫn/key giả định
# làm cấu hình production hoặc tạo khóa từ chuỗi dễ đoán.
ssl_session_ticket_key /etc/nginx/secret/ticket-current.key;
ssl_session_ticket_key /etc/nginx/secret/ticket-previous.key;
~~~

Đây là **cấu hình minh họa**: file khóa không được tạo trong bài này. Việc sử dụng nhiều khóa có thể hỗ trợ quá trình chuyển đổi khóa trong những phiên bản/cơ chế Nginx phù hợp; cần xác minh **thứ tự khóa đang dùng để mã hóa ticket mới và giải mã ticket cũ** theo tài liệu của bản Nginx.

Những nguyên tắc quan trọng:

1. Khóa cần được tạo bằng nguồn ngẫu nhiên mật mã và đúng định dạng/độ dài mà Nginx yêu cầu.
2. File khóa chỉ được đọc bởi tiến trình cần thiết, không đưa vào Git, container image public, log hoặc bản sao lưu không được bảo vệ.
3. Cần quy trình rotate khóa có kiểm soát, giới hạn thời gian chấp nhận khóa cũ và bảo đảm khả năng rollback phù hợp.
4. Nhiều TLS terminator có thể cần cơ chế phân phối/đồng bộ khóa được thiết kế an toàn nếu muốn resume ticket xuyên node.
5. Thay đổi khóa có thể làm resumption thất bại và yêu cầu full handshake; đây là trade-off cần dự kiến, không nhất thiết là outage HTTPS.

### 7.3. Khóa ticket tự động và phiên bản Nginx

Ở các dòng Nginx hiện đại, khi dùng shared TLS session cache và không khai báo khóa ticket tùy chỉnh, Nginx có thể **tự tạo, lưu và xoay vòng session ticket keys** theo cơ chế được hỗ trợ; cơ chế này đã được bổ sung từ Nginx 1.23.2. Vì vậy không nên áp dụng máy móc cấu hình khóa tĩnh cũ mà bỏ qua hành vi mới của bản đang chạy.

Đối với môi trường nhiều máy Nginx, khóa tạo tự động ở từng instance không mặc nhiên được chia sẻ với các máy khác. Chọn khả năng resume xuyên node hay sự độc lập của ticket keys phải gắn với kiến trúc, mức bảo mật và khả năng quản lý bí mật thực tế.

## 8. TLS 1.3 0-RTT: giảm độ trễ nhưng có nguy cơ replay

### 8.1. 0-RTT là gì?

Với TLS 1.3 resumption, client có thể có một PSK/ticket hợp lệ. Nếu cả hai bên hỗ trợ và cho phép **0-RTT early data**, client có thể gửi application data rất sớm, trước khi handshake mới hoàn tất.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx TLS 1.3
    Note over C,N: Client đã có ticket/PSK từ kết nối trước
    C->>N: ClientHello + early data
    N->>N: Kiểm tra khả năng chấp nhận 0-RTT
    N-->>C: Handshake response
    Note over C,N: Kênh mới hoàn tất handshake
    C->>N: Dữ liệu ứng dụng tiếp theo
~~~

0-RTT không đảm bảo ứng dụng luôn nhận early data: server có thể từ chối hoặc yêu cầu client gửi lại sau handshake. Quan trọng hơn, **early data có thể bị phát lại (replay)** trong mô hình tấn công nhất định; TLS không cung cấp bảo đảm chống replay như dữ liệu sau handshake.

### 8.2. Rủi ro nghiệp vụ

| Request | Hệ quả nếu early data bị replay | Nhận định |
| --- | --- | --- |
| `GET /assets/logo.svg` | Đọc lại một tệp công khai | Có thể ít rủi ro hơn nếu thực sự không có side effect |
| `GET /api/export` | Có thể tạo report hoặc tiêu thụ quota | Không được coi là an toàn chỉ vì dùng GET |
| `POST /api/orders` | Có thể tạo đơn hàng trùng | Rủi ro cao |
| `POST /api/payments` | Có thể gây xử lý thanh toán trùng | Rủi ro rất cao |
| `POST /api/login` | Có thể ảnh hưởng trạng thái xác thực và chính sách chống brute force | Cần đánh giá rõ |

Nếu ứng dụng cần bảo vệ tác dụng phụ, phải áp dụng idempotency/anti-replay và kiểm soát trạng thái phù hợp. Tuy nhiên, **phương án khởi đầu an toàn cho phần lớn API là không bật 0-RTT** cho tới khi có nhu cầu đo được và chính sách riêng.

### 8.3. Nginx và `ssl_early_data`

Nginx có directive `ssl_early_data` ở những phiên bản và bản build TLS thích hợp. Theo mặc định, không cần bật 0-RTT chỉ để sử dụng session resumption:

~~~nginx
# Bật có chủ đích nếu ứng dụng đã được thiết kế để xử lý replay.
# Không coi đây là cấu hình khuyến nghị phổ quát:
ssl_early_data on;
~~~

Đối với một hệ thống chấp nhận early data, application/gateway phải biết request nào là early data để có chính sách cho phép, từ chối hoặc yêu cầu thử lại. Trong một số cấu hình Nginx, biến `$ssl_early_data` giúp chuyển dấu hiệu này về backend, nhưng **chỉ thêm header rồi vẫn xử lý POST như thường là không đủ an toàn**.

Trong các bài thực hành HTTPS cơ bản, nên để 0-RTT không bật và tập trung vào TLS 1.3 + session resumption thông thường. Việc nâng cao 0-RTT cần review bảo mật chuyên biệt.

## 9. Session resumption ở chặng Nginx → HTTPS upstream

Một hệ thống có thể có **hai phiên TLS độc lập**:

~~~text
Client -- TLS A --> Nginx -- TLS B --> Backend
~~~

TLS A bảo vệ client ↔ Nginx. TLS B bảo vệ Nginx ↔ backend. Resumption của TLS A không tự động đồng nghĩa TLS B được resume.

### 9.1. Directive dành cho upstream HTTPS

Trong HTTP proxy module, Nginx có `proxy_ssl_session_reuse` để điều khiển việc tái sử dụng phiên TLS khi kết nối tới HTTPS upstream:

~~~nginx
upstream secure_api_pool {
    server 10.42.0.11:8443;
    server 10.42.0.12:8443;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    ssl_session_cache shared:TLSCache:20m;

    location /api/ {
        proxy_ssl_server_name on;
        proxy_ssl_name api.internal.example;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls/backend-ca.pem;

        proxy_ssl_session_reuse on;
        proxy_pass https://secure_api_pool;
    }
}
~~~

Ở ví dụ trên:

- Hai backend phải **thật sự hỗ trợ TLS** trên cổng 8443.
- Chứng chỉ upstream phải hợp lệ đối với tên `api.internal.example`, và CA tin cậy phải tồn tại.
- `proxy_ssl_server_name on` gửi SNI phù hợp theo cấu hình.
- `proxy_ssl_session_reuse on` là cơ chế cho phép reuse session của **outgoing TLS connection**, không phải phép thay thế `ssl_session_cache` ở chặng client.
- `proxy_pass https://secure_api_pool;` không có URI kèm theo, giữ URI theo quy tắc prefix location thông thường.

Việc session thực sự được reuse ở upstream còn phụ thuộc TLS library, backend, cân bằng tải, tickets và kết nối có thể tái sử dụng.

### 9.2. Phân biệt upstream TLS session reuse với upstream TCP keepalive

| Cơ chế | Cần một kết nối TCP mới? | Tác động chính |
| --- | --- | --- |
| Upstream TCP keepalive | Không, nếu còn một socket đang mở phù hợp | Không phải tạo TCP/TLS connection mới |
| `proxy_ssl_session_reuse` | Có thể có, khi cần TLS connection mới | Có thể rút ngắn TLS handshake giữa Nginx và backend |
| HTTP load balancing | Có thể chọn backend khác | Quyết định máy xử lý request, không tự đảm bảo TLS resumption |

Tối ưu hợp lý thường đánh giá **giảm số kết nối mới trước**, sau đó mới tăng tỷ lệ resumed handshake của những kết nối thực sự phải mở mới.

Nếu nhiều backend HTTPS không có cùng ticket-key state, việc nối tới backend khác có thể không resume được; full handshake hợp lệ vẫn có thể thành công. Không tắt xác minh chứng chỉ hoặc chia sẻ khóa bí mật bừa bãi chỉ để cải thiện chỉ số resumption.

## 10. Nhiều Nginx TLS terminator phía sau load balancer

Giả sử người dùng truy cập một hostname nhưng có hai node:

~~~mermaid
flowchart TB
    C["Client HTTPS"] --> LB["Load balancer L4"]
    LB --> A["Nginx Edge A"]
    LB --> B["Nginx Edge B"]
    A --> UA["Session cache A / ticket keys A"]
    B --> UB["Session cache B / ticket keys B"]
    A --> API["API upstream"]
    B --> API
~~~

Một lần handshake ở Edge A không tự làm Edge B biết trạng thái phiên:

- Session ID cache thuộc phạm vi tiến trình/instance phù hợp, **không phải cache dùng chung xuyên máy**.
- Session ticket có thể được chấp nhận tại node B nếu key-management và chính sách cho phép. Nếu hai node có keys riêng, B có thể từ chối resume rồi làm full handshake.
- Nếu load balancer có connection affinity, tỷ lệ resume có thể khác với khi client thường xuyên đi qua nhiều node; nhưng affinity cũng có các trade-off về phân phối tải và failover.
- Cấu hình TLS/certificate/chính sách giữa các node cần tương thích. Việc dùng cùng tên hostname không tự làm mọi chính sách giống nhau.

Thiết kế nên đặt **ưu tiên bảo mật của key management và khả dụng** cao hơn việc đạt tỷ lệ resumption tuyệt đối. Trạng thái không resume thường được xử lý bằng full handshake; lỗi chỉ xuất hiện nếu có vấn đề khác về chứng chỉ, giao thức, kết nối hoặc backend.

## 11. Quan hệ giữa TLS session resumption và hiệu năng

### 11.1. Những thành phần chi phí cần phân biệt

Có thể phân tích thời gian phía client ở mức khái niệm:

~~~text
Thời gian hoàn tất request
  ≈ DNS + thiết lập đường truyền
    + TLS handshake (nếu có kết nối mới)
    + gửi HTTP request
    + xử lý Nginx/backend
    + truyền HTTP response
~~~

Đây là mô hình tư duy, không phải phương trình cộng chính xác trong mọi giao thức: DNS có thể được cache, các bước có thể chồng lấn, HTTP/2 multiplex và TLS 1.3 có các điểm tối ưu.

TLS resumption **có thể giảm**:

- Công việc mật mã cần để khởi tạo một TLS connection mới.
- Số lượt trao đổi cần thiết cho một số kiểu handshake, nổi bật là TLS 1.2 resumed so với TLS 1.2 full.
- Một phần độ trễ trước khi truyền dữ liệu ứng dụng, nhất là khi RTT cao.

TLS resumption **không tự giảm**:

- Thời gian truy vấn database chậm, lock hoặc logic nghiệp vụ.
- Thời gian download một file lớn trên đường truyền có băng thông thấp.
- Tình trạng upstream không có backend sẵn sàng.
- Số request phải xác thực/phân quyền ứng dụng.
- Chi phí TLS record encryption của mọi byte dữ liệu ứng dụng.

### 11.2. Tải CPU và số connection mới

Giả sử hệ thống có 10.000 HTTP request trong một phút:

- Phương án A: nhiều request đi qua một số ít kết nối keepalive/HTTP/2.
- Phương án B: client/proxy tạo hàng nghìn kết nối TLS mới do đóng kết nối quá sớm.

Dù request count bằng nhau, **handshake rate** ở B có thể cao hơn rất nhiều. TLS resumption có thể giúp giảm chi phí của handshake ở B, nhưng **không nên cố tạo connection mới rồi kỳ vọng resumption bù mọi chi phí**.

Không có tỷ lệ cải thiện CPU hay latency cố định như “resumption làm nhanh gấp đôi”. Kết quả phụ thuộc RTT, phiên bản TLS, mật mã, số node, browser, kết nối đồng thời và tỷ lệ cache/ticket hợp lệ.

### 11.3. Khi nào TLS resumption ít có tác dụng quan sát được?

- Khách hàng thường duy trì một HTTP/2 connection lâu, hiếm khi mở connection mới.
- Backend xử lý request mất nhiều giây, áp đảo phần handshake tính bằng mili giây.
- Client có RTT thấp và CPU server dư dả.
- Các connection mới thường đi đến hostname khác, edge node khác hoặc client không lưu ticket.
- Session cache/ticket config không phù hợp, nên phần lớn handshake vẫn full.

Với trường hợp đó, tối ưu connection reuse, hiệu năng backend, giảm chi phí query hoặc caching response có thể tạo tác động lớn hơn.

## 12. Đo lường: session có thực sự được resume không?

### 12.1. Biến Nginx `$ssl_session_reused`

Nginx cung cấp biến:

~~~text
$ssl_protocol
$ssl_cipher
$ssl_session_reused
~~~

Giá trị `$ssl_session_reused` thường là **`r`** khi một TLS session được tái sử dụng và **`.`** khi không. Có thể tạo log format ở context `http`:

~~~nginx
log_format tls_trace
    '$remote_addr "$request" status=$status '
    'tls=$ssl_protocol cipher=$ssl_cipher '
    'reused=$ssl_session_reused '
    'request_time=$request_time upstream_time=$upstream_response_time';

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_session_cache shared:TLSCache:20m;
    ssl_session_timeout 30m;

    access_log /var/log/nginx/tls-trace.log tls_trace;

    location / {
        proxy_pass http://127.0.0.1:8080;
    }
}
~~~

Nếu Nginx đã có server HTTPS, chỉ cần khai báo `log_format` ở `http` và thêm `access_log` vào đúng server để tránh định nghĩa virtual host trùng nhau. Đây là **ví dụ độc lập**, không phải đoạn phải thêm nguyên vẹn bên cạnh mọi ví dụ trước.

### 12.2. Cách đọc log đúng

Ví dụ minh họa:

~~~text
GET / HTTP/1.1 status=200 tls=TLSv1.3 cipher=TLS_AES_256_GCM_SHA384 reused=.
GET / HTTP/1.1 status=200 tls=TLSv1.3 cipher=TLS_AES_256_GCM_SHA384 reused=r
~~~

Dấu `r` giúp quan sát trạng thái reuse của TLS session, nhưng **access log ghi theo request, không phải luôn theo mỗi handshake duy nhất**. Một kết nối keepalive có thể chứa nhiều request và các request đó cùng mang giá trị `$ssl_session_reused` của connection.

Vì thế:

- Không lấy số dòng có `reused=r` chia số dòng access log để tuyên bố chắc chắn tỷ lệ **TLS handshake resumed**.
- Khi đo resumption ratio, cần đếm **các kết nối TLS mới**, hoặc dùng dữ liệu handshake chuyên biệt từ edge/monitoring.
- Tách TLS 1.2 và TLS 1.3, đồng thời lưu ý client/proxy khác nhau có hành vi ticket khác nhau.
- Chỉ số `$request_time` **không đo trực tiếp toàn bộ TLS handshake**; nó đo xử lý HTTP request trong Nginx theo định nghĩa biến. Không dùng riêng giá trị này để kết luận TLS handshake giảm bao nhiêu.

### 12.3. Các chỉ số nên đặt cạnh nhau

| Chỉ số | Mục đích |
| --- | --- |
| Số TLS connection mới/giây | Biết chi phí handshake có đáng chú ý không |
| Tỷ lệ full/resumed handshake theo connection | Biết khả năng resumption đang được dùng tới mức nào |
| CPU của edge và CPU ứng dụng | Phân biệt tải mật mã với tải nghiệp vụ |
| Độ trễ thiết lập kết nối/TLS handshake phía client | Đo tác động trực tiếp đến trải nghiệm |
| TTFB và p95/p99 request latency | Đo cảm nhận cuối, nhưng không quy tất cả cho TLS |
| Thời gian/lỗi upstream | Kiểm tra backend có đang là nút thắt không |
| Tỷ lệ handshake failure/certificate alerts | Bảo đảm cải thiện resumption không phá hỏng HTTPS |

**Tối ưu cần so sánh cùng tải, cùng đường mạng và cùng client behavior**, tránh thay cùng lúc DNS, keepalive, TLS config và số worker rồi không biết yếu tố nào làm chỉ số thay đổi.

## 13. Thực hành kiểm tra TLS resumption bằng OpenSSL và curl

### 13.1. Xác minh HTTPS và certificate trước

Trong lab có hostname `app.example.test`, Nginx cổng 443 và chứng chỉ do CA lab tin cậy cấp:

~~~bash
curl -v --resolve app.example.test:443:127.0.0.1 \
  --cacert /path/to/lab-ca.pem \
  https://app.example.test/
~~~

Lệnh chỉ chạy nếu người học đã tạo Nginx server và CA/chứng chỉ lab thực tế. **Không dùng `curl -k` theo thói quen** để bỏ qua kiểm tra chứng chỉ trong bài học về bảo mật TLS. Nếu Nginx ở máy khác, địa chỉ `127.0.0.1` phải được thay bằng IP của môi trường test phù hợp.

`curl -v` có thể cho biết phiên bản TLS và kết nối được tái sử dụng cho nhiều request khi dùng cùng process, nhưng **nhiều request trên một connection** không tương đương với phép thử TLS session resumption trên những connection mới.

### 13.2. TLS 1.2: kiểm tra kết nối mới có thể resume

Ví dụ trên hệ có OpenSSL CLI phù hợp:

~~~bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_2 \
  -reconnect \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile /path/to/lab-ca.pem
~~~

Tùy phiên bản OpenSSL, công cụ có thể in trạng thái **`New`** hoặc **`Reused`** cho các lần kết nối trong phép thử. Cần đọc cả thông báo xác minh chứng chỉ và lỗi handshake. Trạng thái resumed chỉ có ý nghĩa nếu lần kết nối đầu đã thiết lập session và các lần sau được máy chủ chấp nhận.

`-reconnect` được dùng cho phép thử kết nối lại ở công cụ, không phải minh chứng rằng mọi client/browser production sẽ tái sử dụng phiên đúng cùng tỷ lệ.

### 13.3. TLS 1.3: ticket thường đến sau handshake

Đối với TLS 1.3, `NewSessionTicket` có thể được gửi **sau khi handshake ban đầu kết thúc**, nên nếu công cụ đóng socket quá sớm, file session có thể chưa chứa ticket dùng cho lần tiếp theo.

Ví dụ quy trình mang tính hướng dẫn:

~~~bash
# Kết nối đầu: duy trì kết nối đủ lâu để nhận NewSessionTicket.
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_3 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile /path/to/lab-ca.pem \
  -sess_out tls13-session.pem

# Kết nối tiếp theo, sau khi file session đã được tạo hợp lệ:
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_3 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile /path/to/lab-ca.pem \
  -sess_in tls13-session.pem
~~~

Khi chạy thực tế, giữ connection đầu cho tới khi thấy thông báo nhận ticket và file session có dữ liệu phù hợp; cách hoạt động của stdin và post-handshake ticket khác nhau giữa các phiên bản `openssl s_client`. Nếu cần có thể sử dụng chế độ tương tác thích hợp để tránh kết nối bị đóng trước khi ticket đến.

Kiểm tra thông tin `Reused` hoặc bằng log `$ssl_session_reused` tại Nginx. Đừng coi một phép thử trả `New` là bằng chứng Nginx hỏng: ticket chưa được phát, đã hết hạn, bị từ chối hoặc client/edge không đồng bộ chính sách đều có thể là nguyên nhân.

### 13.4. Kiểm tra đúng cấu hình Nginx

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -T
~~~

- `nginx -V`: kiểm tra binary, phiên bản, module và thư viện liên quan.
- `nginx -t`: xác minh cấu hình có cú pháp/hệ thống tệp phù hợp.
- `nginx -T`: xem cấu hình đã include và effective location/server ở mức văn bản.

Nếu Nginx chạy trong container hoặc với `-p`, `-c` riêng, phải dùng **đúng binary và tệp config của tiến trình đó**. `nginx -T` có thể chứa đường dẫn khóa/chứng chỉ và bí mật cấu hình, không chia sẻ nguyên vẹn ra nơi công khai.

Kiểm tra cú pháp PASS **không chứng minh** TLS sessions đang được resume. Cần thử kết nối mới và quan sát log/metric.

## 14. Các trường hợp dễ chẩn đoán nhầm

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| HTTPS vẫn 200 nhưng `reused=.` nhiều | Client mới, cache/ticket hết hạn, node khác hoặc ticket chưa có | Kiểm tra số TLS connection mới, ticket, cache và thời gian sống |
| Nhiều request nhưng CPU TLS thấp | HTTP/2/keepalive đang tái sử dụng connection hiệu quả | Đếm connection/handshake thay vì chỉ request |
| Đổi `ssl_session_cache` nhưng latency không thay đổi | Backend/network/RTT không bị handshake chi phối | Phân tách handshake latency và request latency |
| Resumption thấp sau khi scale Nginx | Client thường chuyển node; session cache/ticket key khác | Kiểm tra đường đi load balancer và key-management |
| TLS 1.3 test không có resumption | Client chưa nhận ticket, ticket hết hạn hoặc bị vô hiệu | Giữ kết nối đủ lâu, xem NewSessionTicket, log và tickets config |
| Bật `ssl_session_tickets off` rồi TLS 1.3 resume giảm | TLS 1.3 resumption thường phụ thuộc ticket/PSK | Đánh giá lại chính sách ticket và key rotation an toàn |
| Browser đăng xuất sau TLS session hết hạn | Thường không phải do TTL TLS trực tiếp | Điều tra cookie, session store, auth/token |
| SSL upstream lỗi dù TLS client thành công | TLS client–Nginx khác TLS Nginx–backend | Kiểm tra `proxy_ssl_*`, SNI, CA/cert, cổng backend |
| Một backend HTTPS không resume được | Backend có ticket keys/policy khác | Xem SSL session reuse outbound và sự đồng nhất triển khai |
| TTFB tăng sau bật 0-RTT | Backend từ chối early data, replay policy hoặc yếu tố khác | Không mặc định 0-RTT luôn nhanh; đo và đánh giá an toàn |
| Mất resumption sau reload | State/key thay đổi hoặc phiên không còn được chấp nhận | Xác minh phạm vi shared cache, ticket key rotation và worker lifecycle |
| HTTP 502 sau thay đổi TLS | Lỗi chứng chỉ, thư viện hoặc handshake upstream | Xem error log Nginx, SNI, trust chain và backend listener |

Một hệ thống có **tỷ lệ resumption thấp nhưng an toàn và latency tốt** vẫn có thể vận hành tốt. Ngược lại, tỷ lệ resumption cao không bù được lỗi session ứng dụng, thiếu HTTPS upstream hoặc key ticket quản lý kém.

## 15. Bài tập áp dụng và lời giải

### Bài 1 — HTTP keepalive hay TLS resumption?

Một trình duyệt gửi 12 request trên cùng kết nối HTTPS. Sau đó đóng connection rồi mở một kết nối HTTPS mới và sử dụng ticket cũ thành công.

**Câu hỏi:** có bao nhiêu lần sử dụng TLS session resumption trong quá trình này?

**Đáp án:** 12 request đầu dùng lại cùng **kết nối HTTPS**, không thực hiện resumed handshake cho mỗi request. Khi trình duyệt mở **kết nối HTTPS mới** và ticket được chấp nhận, lúc đó xảy ra một **TLS session resumption**. Hai khái niệm khác nhau.

### Bài 2 — Phân biệt session ID và ticket

Cho hai mô tả:

1. Server lưu trạng thái phiên trong cache; client gửi một ID để tìm lại.
2. Client giữ ticket do server phát; server dùng khóa ticket phù hợp để chấp nhận resumption.

**Đáp án:** (1) session ID resumption kiểu TLS 1.2; (2) session ticket. Với TLS 1.3, cơ chế resumption thông dụng dựa trên PSK và ticket.

### Bài 3 — Hai node cùng tên cache

Hai máy Nginx Edge A/B cùng cấu hình:

~~~nginx
ssl_session_cache shared:TLSCache:20m;
ssl_session_timeout 30m;
~~~

Client full handshake với A rồi mở một connection mới đến B.

**Hỏi:** B có chắc resume phiên này không?

**Đáp án:** không. Shared cache ở đây là vùng nhớ chia sẻ **trong từng Nginx instance**, không phải cache phân tán giữa các máy. Nếu là ticket, việc B chấp nhận còn tùy ticket keys/chính sách có tương thích; nếu không, B có thể làm full handshake.

### Bài 4 — Vì sao không bật 0-RTT cho API thanh toán?

Một đề xuất cấu hình `ssl_early_data on` cho mọi HTTPS request nhằm giảm một RTT.

**Đáp án:** early data có rủi ro replay; các request thay đổi trạng thái như tạo thanh toán/đơn hàng có thể gây tác dụng phụ trùng. 0-RTT không mặc định an toàn và không cần bật để sử dụng TLS 1.3 resumption thông thường. Cần chính sách chống replay và ứng dụng nhận biết early data trước khi cân nhắc.

### Bài 5 — Chặng TLS nào đang được tối ưu?

Một deployment:

~~~text
Browser --HTTPS--> Nginx --HTTPS--> API
~~~

Người vận hành đặt `ssl_session_cache shared:SSL:20m;` và cho rằng session reuse với API đã được bật.

**Đáp án:** kết luận chưa đúng. `ssl_session_cache` áp dụng phía **Nginx nhận TLS client**. Ở chặng Nginx → HTTPS API cần xem `proxy_ssl_session_reuse` và TLS library/backend policy riêng; còn cần HTTPS upstream verification và kết nối keepalive phù hợp.

### Bài 6 — Tỷ lệ resumption tính từ access log có đáng tin?

Nginx có 9.000 dòng HTTP request trong access log; 6.000 dòng ghi `reused=r`. Một báo cáo nói “66,7% TLS handshakes được resume”.

**Đáp án:** báo cáo chưa đủ căn cứ. Access log có thể có **nhiều request trên một TLS connection**, nên tỷ lệ dòng log không bằng tỷ lệ handshake. Cần thống kê theo kết nối mới hoặc hệ metric TLS handshake phù hợp.

### Bài 7 — Tăng timeout có luôn tốt?

Một đội muốn nâng `ssl_session_timeout` từ 10 phút lên nhiều giờ để giảm CPU.

**Gợi ý phân tích:** cần đo thời gian giữa các kết nối của cùng client, tỷ lệ resume hiện có, tải CPU handshake và chính sách ticket key rotation. Thời gian dài có thể tăng cơ hội resume nhưng kéo dài khoảng trạng thái session/ticket được chấp nhận; client vẫn có thể tự bỏ ticket và các lần kết nối có thể đến node khác. Không nâng timeout chỉ dựa vào kỳ vọng không có số đo.

### Bài 8 — Thử TLS 1.3 nhưng không thấy `Reused`

Một người dùng chạy `openssl s_client -tls1_3`, ngắt kết nối ngay sau khi nhìn thấy certificate, rồi dùng `-sess_in` nhưng không resume được.

**Đáp án:** TLS 1.3 ticket có thể được phát sau handshake; người kiểm thử đã thoát trước khi nhận/lưu `NewSessionTicket`. Cần giữ kết nối đầu đủ lâu để nhận ticket, xác minh session file, sau đó mới thử lại trên cùng hostname và cấu hình tương thích.

## 16. Checklist khi triển khai HTTPS và tổng kết

Trước khi điều chỉnh cơ chế session resumption, kiểm tra:

1. **TLS ở chặng nào?** Client kết thúc TLS tại CDN, load balancer hay Nginx? Upstream có dùng HTTPS độc lập không?
2. **Có nhiều kết nối mới không?** Nếu HTTP keepalive/HTTP/2 tốt, handshake rate có thể đã thấp.
3. **Hỗ trợ TLS nào?** TLS 1.2, TLS 1.3, OpenSSL và chính sách certificate tương thích với client không?
4. **Cơ chế resumption nào?** Session ID cache, ticket hay TLS 1.3 PSK; `ssl_session_cache` và `ssl_session_timeout` có tác dụng theo bản Nginx hiện tại không?
5. **Ticket keys được bảo vệ và xoay vòng thế nào?** Có khai báo khóa tùy chỉnh không, multi-node có quản lý keys đúng và tránh rò rỉ không?
6. **Có vô tình bật 0-RTT không?** Nếu có, ứng dụng đã được thiết kế để xử lý replay và request có tác dụng phụ chưa?
7. **Đo lường đúng chưa?** Phân biệt request log với connection/handshake metrics; quan sát CPU, latency và full/resumed rate.
8. **Có duy trì bảo mật TLS không?** Không tắt xác minh chứng chỉ, không dùng giao thức yếu hay chia sẻ ticket key quá rộng chỉ để đạt tỷ lệ resume cao.
9. **Khi scale/reload thì sao?** Session cache và ticket keys có phạm vi đúng, kết nối hiện hữu được xử lý ra sao và client có fallback full handshake hợp lệ không?

**Kết luận:** TLS session resumption giúp giảm chi phí thiết lập **kết nối TLS mới** nhờ tái sử dụng trạng thái mật mã thích hợp. Trong Nginx, cần hiểu rõ session cache, session tickets/PSK, timeout và phạm vi giữa worker/nhiều máy. HTTP keepalive và HTTP/2 giúp **tránh mở kết nối mới**, còn TLS resumption giúp **giảm chi phí khi vẫn phải mở kết nối mới**. Thiết kế tốt đo được hiệu năng thực tế, giữ certificate verification và ticket-key rotation an toàn, và không bật 0-RTT cho những thao tác nghiệp vụ chưa có cơ chế chống replay.
