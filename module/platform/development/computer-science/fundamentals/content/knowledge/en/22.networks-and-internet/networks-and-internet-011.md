# Proxy, cân bằng tải, cache và các thành phần trung gian

> **Chương:** Mạng và Internet  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Khi bạn mở `https://shop.example/products/42`, một máy chủ ứng dụng có thể không trực tiếp nhận kết nối từ trình duyệt. Yêu cầu có thể đi qua **mạng phân phối nội dung (CDN)**, **proxy ngược**, **bộ cân bằng tải**, **API gateway** và một hoặc nhiều lớp **cache**, trước khi đến tiến trình thực thi mã nghiệp vụ. Trên đường về, một thành phần trung gian có thể nén nội dung, thêm header, ghi metric, hoặc trả luôn nội dung đã được cache mà **không cần gọi máy chủ gốc**.

Sơ đồ minh họa (không phải mọi hệ thống đều có đủ các khối):

~~~text
Người dùng / trình duyệt
          |
          | HTTPS request
          v
    [CDN / edge]
     |        |
     | cache  +-- hit: phản hồi ngay
     v
 [Reverse proxy / WAF / API gateway]
          |
    [Load balancer]
       /       \
      v         v
 [App A]      [App B]      <-- nhiều backend
      \         /
       v       v
      [Cache dữ liệu]
             |
             v
       [Database / storage]
~~~

Không nên xem proxy, load balancer và cache là **cùng một khái niệm**: mỗi thứ giải quyết một nhóm vấn đề. Một sản phẩm hoặc phần mềm thực tế có thể kết hợp nhiều chức năng trong **cùng một tiến trình hoặc dịch vụ**, nhưng ta vẫn cần phân biệt vai trò để đánh giá đúng tính năng và giới hạn.

**Mục tiêu bài học**

1. Phân biệt **forward proxy** và **reverse proxy**, cùng vai trò của các thành phần trung gian HTTP/TCP.
2. Giải thích đường đi **client → edge → backend → response**, bao gồm DNS, kết nối, TLS và header.
3. Phân biệt cân bằng tải **tầng 4 (L4)** và **tầng 7 (L7)** theo khả năng quan sát, định tuyến và những đánh đổi.
4. Mô tả round-robin, weighted round-robin, least-connections, hashing và những điều kiện ảnh hưởng phân phối tải.
5. Hiểu **health check, failover, connection draining, timeout, retry** và cách tránh khuếch đại sự cố.
6. Phân biệt **browser cache, shared HTTP cache, CDN cache và application/data cache**.
7. Phân tích `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, TTL, cache key và cơ chế revalidation.
8. Nhận ra rủi ro **cache poisoning, lộ dữ liệu cá nhân, tin nhầm proxy headers, SSRF, TLS termination**.
9. Thiết kế sơ bộ một hệ web/API có quan sát, chịu lỗi và chính sách cache phù hợp.
10. Truy vết kết quả qua ví dụ mã, tính toán độ trễ/hit ratio và giải bài tập vận dụng.

## 1. Trước tiên: một HTTP request thật sự đi qua những gì?

Giả sử người dùng mở URL:

~~~text
https://shop.example/products/42?currency=VND
~~~

Trong một mô hình phổ biến:

1. Trình duyệt xác định **scheme** `https`, tên host `shop.example`, đường dẫn và query.
2. Cơ chế phân giải tên cung cấp **địa chỉ hoặc thông tin định tuyến** cho endpoint phù hợp; DNS **không nhất thiết trả một địa chỉ duy nhất hoặc chỉ về origin**.
3. Client thiết lập đường truyền tới endpoint; với HTTPS cần có **TLS** (trên TCP đối với HTTP/1.1, HTTP/2 phổ biến; HTTP/3 dùng QUIC trên UDP).
4. Client gửi HTTP request theo phiên bản giao thức đã thương lượng.
5. Một edge/proxy quyết định **trả cache, từ chối, chuyển hướng, định tuyến hoặc chuyển tiếp**.
6. Nếu phải tới origin, một bộ cân bằng tải chọn backend phù hợp; backend thực hiện logic, có thể truy vấn cache dữ liệu hoặc database.
7. Response đi ngược hoặc theo một đường phù hợp với kết nối/giao thức; các thành phần có thể thêm thông tin hợp lệ, lưu cache hoặc biến đổi được cho phép.

### 1.1. Các lớp địa chỉ và định danh

| Thứ người dùng thấy hoặc phần mềm dùng | Ý nghĩa | Ví dụ |
|---|---|---|
| **URL** | Địa chỉ tài nguyên ở cấp ứng dụng | `https://shop.example/products/42` |
| **Hostname** | Tên được phân giải/định tuyến | `shop.example` |
| **IP address** | Địa chỉ mạng của endpoint hoặc hạ tầng | `192.0.2.10` (địa chỉ ví dụ) |
| **Port** | Định danh điểm giao tiếp tầng truyền tải | `443` |
| **TCP connection/QUIC connection** | Ngữ cảnh kết nối truyền thông | Kết nối client–edge |
| **HTTP request** | Thao tác ứng dụng với method/path/headers/body | `GET /products/42` |
| **Backend instance** | Một tiến trình/đơn vị phục vụ có thể được chọn | `app-A`, `app-B` |

**Một kết nối không đồng nghĩa một request.** HTTP/1.1 có thể tái sử dụng kết nối theo mô hình keep-alive; HTTP/2 và HTTP/3 cho phép nhiều stream đồng thời trên một kết nối phù hợp. Vì vậy, thuật toán cân bằng tải **theo kết nối** và **theo request** có thể cho kết quả rất khác nhau.

### 1.2. “Origin” là gì?

Trong bối cảnh web, *origin server* thường chỉ **máy chủ cuối có thẩm quyền tạo nội dung ứng dụng**, trái với cache/proxy trung gian. Còn **web origin** trong mô hình bảo mật trình duyệt được xác định bởi bộ `(scheme, host, port)`. Hai cách dùng từ “origin” có liên quan nhưng không đồng nhất; cần nêu rõ khi bàn về **cache** hay **same-origin policy**.

### 1.3. Nhiều vai trò có thể trùng chỗ

Một reverse proxy có thể đồng thời:

- Chấm dứt TLS.
- Chọn backend.
- Thêm chính sách rate limit.
- Lưu cache một số response.
- Ghi log/tracing.
- Chuyển header theo chính sách.

Việc tích hợp tính năng **không xóa sự khác nhau về trách nhiệm**. Khi debug, hãy hỏi: **thành phần nào tạo response, thành phần nào giữ cache, thành phần nào chọn backend?**

## 2. Proxy là gì?

**Proxy** là thành phần đứng giữa hai phía, nhận yêu cầu hoặc luồng truyền thông từ một phía, rồi phục vụ trực tiếp hoặc chuyển tiếp tới phía còn lại theo một chính sách.

~~~text
Client  ---->  Proxy  ---->  Server
             (trung gian)
~~~

Proxy có thể tồn tại ở nhiều lớp:

- **HTTP proxy** hiểu request/response HTTP theo phạm vi chức năng.
- **TCP proxy** chuyển tiếp kết nối/luồng byte; không nhất thiết biết path HTTP.
- **SOCKS proxy** chuyển tiếp kết nối theo một giao thức proxy riêng.
- **Transparent/intercepting proxy** can thiệp vào đường truyền theo môi trường mạng; có những yêu cầu bảo mật/quyền riêng tư đáng lưu ý.

Một proxy **không mặc định ẩn danh** cho người dùng. Mức độ ẩn danh phụ thuộc proxy, mạng, DNS, thông tin ứng dụng, header, chính sách log và đối tượng quan sát.

### 2.1. Câu hỏi “Proxy đại diện cho ai?”

Điểm khác biệt nổi bật giữa hai vai trò thường gặp:

| Tiêu chí | Forward proxy | Reverse proxy |
|---|---|---|
| Đại diện chủ yếu cho | **Client/nhóm client** | **Server/dịch vụ phía sau** |
| Thường nằm ở đâu | Phía mạng người dùng/doanh nghiệp | Phía hạ tầng của website/API |
| Bên nào thường cấu hình | Client hoặc quản trị mạng client | Người vận hành dịch vụ |
| Đích cuối | Có thể là nhiều website ngoài | Tập backend thuộc dịch vụ |
| Ứng dụng | Egress policy, lọc truy cập, cache truy cập web | TLS, routing, bảo vệ origin, load balancing, cache |

Đây là sự phân loại **theo vai trò và vị trí logic**, không chỉ dựa vào sản phẩm hoặc tên tiến trình. Cùng một phần mềm có thể triển khai ở cả hai vai trò.

## 3. Forward proxy: thành phần trung gian ở phía client

Một tổ chức có thể yêu cầu thiết bị nội bộ truy cập Internet thông qua một **forward proxy**:

~~~text
Laptop A ─┐
Laptop B ─┼──> Forward proxy ──> Internet / nhiều website
Laptop C ─┘
~~~

Forward proxy có thể áp dụng chính sách truy cập, giới hạn điểm thoát mạng, ghi log theo quy định, kiểm tra nội dung được phép và cache những phản hồi có thể chia sẻ.

### 3.1. Ví dụ request HTTP tới forward proxy

Trong HTTP proxy cổ điển, client có thể gửi **absolute-form request target** để proxy biết đích:

~~~http
GET http://example.test/articles/1 HTTP/1.1
Host: example.test
~~~

Với kết nối trực tiếp origin, request target thường là dạng đường dẫn:

~~~http
GET /articles/1 HTTP/1.1
Host: example.test
~~~

Ví dụ mang tính minh họa HTTP/1.1, không áp đặt cú pháp y hệt cho HTTP/2/3 vốn dùng các trường pseudo-header và định dạng khung riêng.

### 3.2. HTTPS và phương thức CONNECT

Một forward proxy hỗ trợ HTTPS có thể nhận yêu cầu `CONNECT` để thiết lập một **tunnel**:

~~~http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443
~~~

Sau khi tunnel được chấp nhận và thiết lập, client thường thực hiện TLS **bên trong tunnel** với đích. Trong mô hình **tunnel không giải mã**, proxy không tự xem được nội dung HTTP đã mã hóa bên trong chỉ vì nó chuyển tiếp byte, nhưng vẫn có thể quan sát thông tin kết nối/mục tiêu, thời điểm, lưu lượng và metadata tùy triển khai.

**Lưu ý:** môi trường doanh nghiệp có thể triển khai **TLS inspection/interception** với chứng chỉ được thiết bị tin cậy; đó là một trường hợp khác, có tác động tới quyền riêng tư và mô hình tin cậy. Không đồng nhất mọi CONNECT tunnel với giải mã nội dung HTTPS.

### 3.3. Forward proxy so với VPN

Forward proxy thường phục vụ **một tập giao thức/ứng dụng được cấu hình**. VPN định tuyến hoặc bao bọc lưu lượng theo cơ chế đường hầm mạng riêng và chính sách định tuyến, có phạm vi khác. Cả hai đều có thể trở thành điểm trung gian tin cậy; không nên gọi hai thứ là “y hệt nhau chỉ khác tên”.

### 3.4. Forward proxy so với NAT

**NAT** thay đổi thông tin địa chỉ/cổng trong gói mạng theo quy tắc thiết bị. **Application proxy** có thể hiểu protocol và tạo kết nối thay mặt ứng dụng. NAT có thể tồn tại mà không đọc nội dung HTTP, và proxy có thể tồn tại mà không cần là thiết bị NAT. Hai cơ chế đôi khi cùng xuất hiện trong một gateway nhưng khác trách nhiệm.

## 4. Reverse proxy: cổng phía trước dịch vụ

**Reverse proxy** nhận kết nối/request từ client và làm việc với các server phía sau:

~~~text
             Internet
                |
                v
    api.example.test:443
        [Reverse proxy]
          /    |    \
         v     v     v
      App A  App B  App C
~~~

Client có thể chỉ biết một tên public `api.example.test`, không biết địa chỉ riêng của các app instance. Proxy quyết định backend theo các quy tắc **host, path, method, header, trạng thái backend, khả năng chịu tải** hoặc cấu hình khác.

### 4.1. Reverse proxy làm được những gì?

- **TLS termination**: nhận HTTPS, giải mã trong một ranh giới tin cậy để xử lý HTTP.
- **Routing**: chuyển `/api/*` tới API service, `/assets/*` tới nơi phục vụ tài nguyên tĩnh.
- **Load balancing**: phân phối request hoặc connection tới nhiều instance.
- **Caching**: lưu một phần response có thể tái sử dụng.
- **Authentication gateway**: xác thực hoặc chuyển thông tin danh tính theo hợp đồng.
- **Rate limiting**: giới hạn yêu cầu theo key/chính sách.
- **Observability**: metrics, request ID, tracing, log.

Mỗi tính năng đều cần **cấu hình đúng**; chỉ thêm reverse proxy không có nghĩa hệ thống tự an toàn hoặc chịu lỗi.

### 4.2. Một request qua reverse proxy

~~~text
Client              Proxy                  App A
   | GET /products/42 |                       |
   |----------------->|                       |
   |                  | chọn backend App A     |
   |                  |---------------------->|
   |                  |          200 JSON     |
   |                  |<----------------------|
   |   200 JSON       |                       |
   |<-----------------|                       |
~~~

Nếu proxy có cache phù hợp và response còn dùng được, nó có thể trả từ cache **không gửi request tới App A**. Nếu proxy không giải mã HTTP (ví dụ pass-through TLS tầng 4), nó không thể dùng path HTTP cho routing nếu không có một nguồn thông tin khác.

### 4.3. Ví dụ quy tắc routing

~~~text
Host: shop.example.test
Path: /assets/logo.svg
  → static asset origin hoặc CDN cache

Host: shop.example.test
Path: /api/orders
  → order-service

Host: admin.example.test
Path: /dashboard
  → admin-service, với chính sách xác thực riêng
~~~

Đây là quy tắc **logic**, không phải cấu hình chạy được trên một sản phẩm cụ thể. Nếu triển khai thực, phải chọn cú pháp, thứ tự match, bảo mật và xử lý path normalization theo tài liệu sản phẩm.

### 4.4. Reverse proxy không mặc nhiên bảo vệ origin

Nếu origin còn có IP public và cho kết nối trực tiếp, client có thể **bỏ qua proxy** trừ khi firewall, security group hoặc kiểm soát mạng buộc lưu lượng hợp lệ đi qua edge. Vì vậy chính sách bảo mật ở proxy chỉ là một phần; **origin phải biết mình tin những nguồn lưu lượng nào**.

## 5. Proxy, gateway, API gateway và service mesh

Một số tên thường bị sử dụng lẫn nhau.

| Khái niệm | Vai trò chính | Ví dụ trách nhiệm |
|---|---|---|
| **Reverse proxy** | Đầu vào phía server | TLS, routing, cache, LB |
| **API gateway** | Cổng quản lý API, thường ở ingress | Authn/authz policy, quota, API routing, transformation |
| **Ingress controller/gateway** | Điều phối inbound traffic vào cụm dịch vụ | Quản lý routes/tls/backend theo tài nguyên điều khiển |
| **Service mesh data plane** | Trung gian giữa các service, thường east–west | Identity, mTLS, routing, retries, telemetry |
| **WAF** | Lọc một số kiểu request ứng dụng web theo chính sách | Chặn một số lớp tấn công web, phát hiện bất thường |
| **CDN edge** | Đưa nội dung/chức năng gần client | Cache, TLS, routing, edge compute |

Một sản phẩm có thể có **tất cả hoặc một phần** các chức năng trên. API gateway không đồng nghĩa WAF; service mesh không đồng nghĩa một giải pháp mạng duy nhất; CDN không bảo đảm mọi trang động đều được cache.

### 5.1. North–south và east–west

Trong kiến trúc microservices:

- **North–south traffic** thường là lưu lượng đi **vào/ra** hạ tầng từ client hoặc hệ thống ngoài.
- **East–west traffic** thường là lưu lượng **giữa các dịch vụ nội bộ**.

Một ingress reverse proxy thường ở đường north–south; service mesh có thể kiểm soát nhiều luồng east–west. Nhưng cách đặt tên chỉ là **quy ước kiến trúc**, không phải một ranh giới mạng luôn giống nhau.

### 5.2. Sidecar proxy và gateway tập trung

~~~text
Service A ── Sidecar A ── mạng ── Sidecar B ── Service B
~~~

Một số service mesh dùng sidecar; một số dùng mô hình node proxy hoặc ambient/không sidecar. Mục tiêu có thể là đưa **mTLS, policy, telemetry và routing** ra khỏi code nghiệp vụ. Đổi lại, hệ thống có thêm **data plane, control plane và độ phức tạp vận hành**.

### 5.3. Cơ chế trung gian không thay thế logic ứng dụng

Một gateway có thể kiểm tra token theo một chính sách, nhưng **quyền truy cập từng đơn hàng cụ thể** vẫn có thể phụ thuộc dữ liệu nghiệp vụ của ứng dụng. Một proxy lọc request không tự xác nhận các bất biến của giao dịch CSDL. **Kiểm tra bảo mật và đúng đắn phải đặt ở ranh giới có đủ thông tin và thẩm quyền.**

## 6. Cân bằng tải là gì?

**Load balancing** là việc phân phối một tập kết nối/yêu cầu/công việc tới nhiều backend theo mục tiêu:

- Giảm quá tải một instance.
- Tăng thông lượng.
- Cải thiện khả năng tiếp tục phục vụ khi một instance gặp lỗi.
- Duy trì độ trễ hợp lý và khai thác tài nguyên hiệu quả.

~~~text
              [Load balancer]
                /    |    \
               /     |     \
            App 1  App 2  App 3
~~~

**Cân bằng tải không tự tạo năng lực vô hạn.** Nếu cả ba backend cùng phụ thuộc một database chậm, tăng số app instance có thể chỉ chuyển nút cổ chai xuống database. Nếu phiên đăng nhập gắn trong RAM của từng app, việc chuyển request sang instance khác có thể gây lỗi dù thuật toán chia tải hoạt động đúng.

### 6.1. Các đơn vị để cân bằng

Load balancer có thể chọn backend theo:

- **Kết nối TCP/QUIC**: một kết nối có thể chứa nhiều request.
- **Request HTTP**: có thể chọn backend riêng cho mỗi request ở tầng ứng dụng.
- **Stream**: một số proxy xử lý riêng các stream trong kết nối multiplexed.
- **Tác vụ**: đưa một job từ queue tới worker.

Khi nói “chia đều”, phải nêu **chia đều cái gì**: số request, số connection, tổng byte, thời gian CPU hay mức tải? Mỗi đại lượng cho kết luận khác.

### 6.2. Không phải mọi request tốn chi phí bằng nhau

~~~text
GET /health       → 1 ms CPU
GET /report       → 900 ms CPU + nhiều I/O
~~~

Chia 50–50 **số lượng request** có thể không chia 50–50 **thời gian xử lý**. Vì vậy còn có thuật toán dựa trên kết nối đang hoạt động, thời gian đáp ứng, tải backend hoặc trọng số năng lực.

### 6.3. Hai chiều quản lý

- **Data plane**: nhận và chuyển tiếp lưu lượng thật, thực thi thuật toán chọn backend.
- **Control plane**: cấu hình upstream, service discovery, trọng số, health policy, chứng chỉ và routes.

Việc phân chia này giúp hiểu sự khác nhau giữa “backend đang sống nhưng chưa có trong cấu hình” và “backend đã được đăng ký nhưng health check chưa cho nhận lưu lượng”.

## 7. Load balancing tầng 4 và tầng 7

Trong mô hình khái quát:

| Tiêu chí | L4 (transport-aware) | L7 (application-aware) |
|---|---|---|
| Dữ liệu dùng để chọn đường | Địa chỉ IP, cổng, giao thức, trạng thái kết nối | Host/path/method/header, nội dung ứng dụng theo phạm vi đọc được |
| Hiểu HTTP path `/api` | Không nhất thiết | Có thể, nếu quan sát được HTTP |
| TLS | Có thể chuyển pass-through; hoặc kết hợp cơ chế khác | Thường cần termination/giải mã nếu định tuyến theo HTTP |
| Mục tiêu thường gặp | Chuyển tiếp kết nối hiệu quả | Routing tinh, auth/rate limit/cache HTTP |
| Chi phí | Có thể ít xử lý ứng dụng hơn | Có thêm chi phí phân tích giao thức, buffer/policy |
| Ví dụ logic | Kết nối tới `IP:443` chọn server | `/api/*` → API, `/images/*` → images |

“L4 nhanh hơn L7” là **một trực giác có điều kiện**, không phải định luật. Hiệu năng phụ thuộc triển khai, phần cứng, TLS, keep-alive, buffering, thuật toán và workload thực tế.

### 7.1. TLS termination và routing

Nếu một thiết bị chỉ chuyển **byte TLS mã hóa** mà không giải mã, nó thường không nhìn thấy path HTTP nằm bên trong dữ liệu mã hóa. Một số thông tin bắt tay như **SNI** có thể hỗ trợ routing theo tên trong những cấu hình phù hợp, nhưng mức độ hiển thị phụ thuộc phiên bản TLS và các cơ chế như **Encrypted ClientHello (ECH)**.

Không suy rằng thiết bị L4 có thể đọc mọi header ứng dụng chỉ vì lưu lượng chạy trên cổng 443.

### 7.2. L4 thường gắn backend theo kết nối

Giả sử 10 kết nối:

- 9 kết nối ngắn, mỗi kết nối 1 request.
- 1 kết nối dài, chứa 1.000 request.

Nếu một L4 balancer chia **5 kết nối cho mỗi backend**, tải request có thể lệch lớn vì một kết nối chứa phần lớn công việc. L7 có khả năng ra quyết định theo request trong những trường hợp phù hợp, nhưng vẫn cần xét session affinity, HTTP/2 multiplexing và giới hạn về cách proxy tổ chức upstream connection.

### 7.3. TLS end-to-end theo nghĩa nào?

Có nhiều kiến trúc:

~~~text
Client ==TLS==> Edge  ----HTTP nội bộ----> App

Client ==TLS==> Edge ==TLS/mTLS==> App

Client ==TLS pass-through==> App
~~~

**TLS termination tại edge** nghĩa là edge có quyền đọc nội dung HTTP. Mã hóa lại từ edge tới app giúp bảo vệ đoạn sau theo cấu hình, nhưng vẫn có một điểm trung gian được tin cậy. Không nên gọi đoạn đầu tiên là **TLS trực tiếp client tới app** khi edge đã giải mã.

## 8. Các thuật toán chọn backend

Thuật toán cân bằng tải trả lời câu hỏi: **Với request/kết nối mới và tập backend đủ điều kiện, chọn backend nào?** Không nên xét thuật toán riêng lẻ mà quên health check, năng lực khác nhau và những tác vụ dài/ngắn không đồng đều.

### 8.1. Round-robin

**Round-robin** đi lần lượt qua các backend đủ điều kiện:

~~~text
Backends: A, B, C
Request 1 → A
Request 2 → B
Request 3 → C
Request 4 → A
Request 5 → B
Request 6 → C
~~~

Ưu điểm: dễ hiểu, ít trạng thái. Giới hạn: không xét một request mất **1 ms** hay **5 s**; nếu A yếu hơn B nhưng chia số request bằng nhau, A có thể quá tải.

### 8.2. Weighted round-robin

Khi backend có năng lực khác nhau, có thể gán **trọng số**:

~~~text
A: weight = 3
B: weight = 1

Trong một chu kỳ lý tưởng gồm 4 lượt:
A, A, A, B
~~~

Đây là **một lịch minh họa**, không phải lịch bắt buộc của mọi triển khai weighted round-robin. Một số thuật toán dùng **smooth weighted round-robin** hoặc những cách khác để trải đều lượt chọn. Trọng số cần phản ánh **năng lực và tải quan sát**, không tự chọn vì tên server.

### 8.3. Least connections

**Least connections** chọn backend có **ít kết nối đang hoạt động hơn** (theo metric mà bộ cân bằng tải quản lý). Ý tưởng hợp lý khi thời gian sống kết nối liên hệ đáng kể với tải:

~~~text
A: 12 active connections
B:  4 active connections
C:  9 active connections

Kết nối mới → B, nếu tất cả backend đều khỏe và điều kiện khác ngang nhau.
~~~

Nhưng trong HTTP/2, một kết nối có thể chứa **nhiều stream/request**, và với keep-alive một kết nối có thể rảnh trong phần lớn thời gian. **Số connection không nhất thiết là số công việc đang thực thi**.

### 8.4. Least requests / least outstanding

Một số hệ thống cân bằng dựa trên **số yêu cầu còn đang xử lý** thay vì số kết nối. Phương án này có thể hợp hơn khi độ dài kết nối khác nhau, nhưng cần proxy quan sát được request ở tầng ứng dụng.

### 8.5. Weighted least connections

Nếu A có năng lực mạnh gấp đôi B, cân nhắc **số kết nối đã chuẩn hóa theo trọng số** thay vì số tuyệt đối:

\[
score_i=\frac{activeConnections_i}{weight_i}.
\]

Ví dụ:

| Backend | Connections | Weight | Điểm số |
|---|---:|---:|---:|
| A | 10 | 5 | 2 |
| B | 6 | 2 | 3 |
| C | 4 | 1 | 4 |

Theo mô hình điểm số đơn giản, A là lựa chọn có tỷ lệ tải trên trọng số thấp nhất. Đây là **cách minh họa**, không phải công thức chuẩn bắt buộc của từng sản phẩm.

### 8.6. Random và “power of two choices”

Chọn ngẫu nhiên giúp phân tán tải trong những điều kiện nhất định. **Power of two choices** lấy ngẫu nhiên hai backend đủ điều kiện, rồi chọn nơi có metric tải thấp hơn. Phương pháp này thường giảm tình trạng lựa chọn quá nhiều về một backend so với chọn ngẫu nhiên đơn thuần trong các mô hình tải phù hợp, mà không cần so toàn bộ backend mỗi lần.

Tuy nhiên, hiệu quả phụ thuộc **metric, phân phối workload, số backend và độ mới của thông tin tải**.

### 8.7. Hash-based / consistent hashing

Khi muốn một khóa (ví dụ user ID, session ID, cache key) thường hướng tới **cùng một backend**, có thể dùng hashing:

~~~text
hash(customer_id) → vị trí/partition/backend
~~~

**Hash modulo N** đơn giản nhưng khi đổi N, rất nhiều khóa có thể chuyển nơi. **Consistent hashing** và các biến thể như rendezvous hashing có thể giảm số khóa phải di chuyển khi thêm/bớt backend, theo giả định thuật toán và cấu hình.

Không suy rằng consistent hashing bảo đảm “không có khóa nào di chuyển” hoặc tự cung cấp replication/failover. Khi một node hỏng, cần quyết định khóa chuyển tới đâu và **trạng thái tương ứng có sẵn không**.

### 8.8. Session affinity (sticky sessions)

Một dịch vụ lưu session trong RAM từng backend có thể yêu cầu một user thường đi đến cùng backend:

~~~text
User U → Backend B (theo cookie hoặc khóa gắn phiên)
~~~

Nhược điểm:

- Backend B hỏng → session trong RAM có thể mất.
- Một nhóm user nặng khiến tải lệch.
- Scale up/down thay đổi ánh xạ.
- Cookie/khóa dùng để điều hướng có rủi ro spoofing hoặc cần ký xác thực theo thiết kế.

Thiết kế **stateless app** với session trong kho chung hoặc token có hợp đồng rõ thường giúp tự do định tuyến hơn, nhưng kho session chung cũng là một phụ thuộc cần bảo vệ.

### 8.9. Khi nào chọn thuật toán nào?

| Tình huống | Thuật toán đáng cân nhắc | Cần kiểm tra |
|---|---|---|
| Request tương đối đều | Round-robin | Backend có sức tương đương không? |
| Backend khác cấu hình | Weighted algorithm | Weight có phản ánh năng lực thực không? |
| Connection có độ dài khác nhau | Least connections | Connection có phản ánh workload không? |
| Request đa dạng, proxy hiểu HTTP | Least outstanding requests | Đo được request đang hoạt động không? |
| Cần locality theo key | Hash/consistent hashing | Handoff khi scale, trạng thái và hotspot |
| Cần gắn phiên | Sticky sessions | Năng lực failover và lệch tải |

## 9. Mô phỏng cân bằng tải bằng Python

Để thấy hành vi định tuyến mà không phụ thuộc sản phẩm cụ thể, ta xây một mô phỏng **định tuyến logic**, không mở socket và không phát HTTP thật.

### 9.1. Round-robin có lọc backend khỏe

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Backend:
    name: str
    healthy: bool = True
    weight: int = 1

def round_robin(backends: list[Backend], count: int) -> list[str]:
    eligible = [b.name for b in backends if b.healthy]
    if not eligible:
        raise RuntimeError("No eligible backends")
    return [eligible[i % len(eligible)] for i in range(count)]

backends = [
    Backend("A"),
    Backend("B", healthy=False),
    Backend("C"),
]

assert round_robin(backends, 6) == ["A", "C", "A", "C", "A", "C"]
~~~

Mô phỏng coi `healthy` là **trạng thái đã được health subsystem cung cấp**. Trong hệ thống thật, trạng thái có thể thay đổi trong khi chọn; phải có đồng bộ/cập nhật thành viên và chính sách cho request đã gửi tới backend cũ.

### 9.2. Weighted selection tuần tự đơn giản

~~~python
def weighted_cycle(backends: list[Backend]) -> list[str]:
    cycle: list[str] = []
    for b in backends:
        if b.healthy and b.weight > 0:
            cycle.extend([b.name] * b.weight)
    if not cycle:
        raise RuntimeError("No eligible backends")
    return cycle

cycle = weighted_cycle([Backend("A", weight=3), Backend("B", weight=1)])
assert cycle == ["A", "A", "A", "B"]
~~~

Thuật toán mẫu này mở rộng danh sách theo weight và có thể dùng nhiều RAM nếu weight rất lớn; chỉ dùng để minh họa **tỷ lệ lựa chọn**, không phải triển khai production.

### 9.3. Least connections theo ảnh chụp

~~~python
def least_connections(active: dict[str, int]) -> str:
    if not active:
        raise RuntimeError("No backends")
    return min(active, key=lambda name: (active[name], name))

assert least_connections({"A": 12, "B": 4, "C": 9}) == "B"
~~~

Một snapshot của số kết nối có thể **đã cũ** ngay khi hàm trả về, vì request khác cũng đang chọn. Bộ cân bằng tải thật cần xử lý cập nhật đồng thời và có thể chấp nhận một độ xấp xỉ, thay vì bắt toàn bộ hệ thống dừng để lấy một con số tuyệt đối nhất quán.

### 9.4. Phân phối request khác phân phối byte

Giả sử A nhận 5 request, mỗi request 1 KiB; B nhận 5 request, mỗi request 20 MiB. **Số request bằng nhau**, nhưng lượng dữ liệu khác hàng nghìn lần. Vì vậy metric nên bao gồm **request rate, active requests, latency, bytes, CPU và lỗi** theo workload.

## 10. Health checks: biết backend có nên nhận lưu lượng không

Load balancer thường duy trì tập backend **eligible**. Một cách xác định là **health check**, bao gồm:

- **Active checks**: bộ cân bằng tải chủ động gọi endpoint hoặc kết nối kiểm tra định kỳ.
- **Passive checks**: quan sát lỗi/timeout của lưu lượng thực để đánh giá backend.

### 10.1. Liveness, readiness và startup

Những mục tiêu khác nhau:

| Loại kiểm tra | Câu hỏi | Ví dụ |
|---|---|---|
| **Liveness** | Tiến trình còn hoạt động hợp lý không? | Event loop không bị chết |
| **Readiness** | Instance có thể **nhận request mới** không? | Đã nạp cấu hình, kết nối tới phụ thuộc cần thiết |
| **Startup** | Ứng dụng đã hoàn tất khởi động chưa? | Nạp model hoặc migrate state ban đầu |

Không phải mọi load balancer hay nền tảng đều dùng ba tên gọi này, nhưng **phân biệt mục đích** rất quan trọng. Nếu endpoint readiness chỉ trả `200` vì tiến trình vẫn sống dù DB bắt buộc đã hỏng, bộ cân bằng tải có thể gửi lưu lượng tới nơi không phục vụ được.

### 10.2. Quá nghiêm khắc cũng nguy hiểm

Nếu **mọi backend cùng phụ thuộc database** và tất cả readiness check đánh dấu unhealthy khi DB chậm trong vài giây, balancer có thể loại **toàn bộ** backend cùng lúc. Điều này không khắc phục lỗi DB; có thể tạo thêm sự cố dịch vụ.

Chính sách readiness phải phản ánh **khả năng phục vụ thực** và hành vi khi **không còn backend nào khỏe**. Một số hệ thống cho phép fail-open hoặc degraded mode theo điều kiện, nhưng đó phải là quyết định rõ về **độ an toàn và tính khả dụng**, không phải giá trị mặc định tùy ý.

### 10.3. Ngưỡng để tránh flapping

Một kết nối kiểm tra lỗi một lần có thể do jitter. Có thể dùng:

~~~text
3 lần kiểm tra lỗi liên tục → đánh dấu unhealthy
2 lần kiểm tra thành công → đánh dấu healthy trở lại
~~~

Số lần và khoảng cách kiểm tra phụ thuộc **thời gian phát hiện mong muốn** và độ ổn định backend. Nếu check mỗi 10 giây và cần 3 lỗi liên tục, thời gian phát hiện không đơn giản “ngay lập tức sau request đầu lỗi”.

### 10.4. Failover và in-flight request

Khi một backend hỏng:

1. Load balancer ngừng chọn nó cho **lưu lượng mới** sau khi phát hiện/chính sách có hiệu lực.
2. Những request đang thực hiện có thể hoàn tất, lỗi hoặc timeout.
3. Một số request có thể được **retry** tới backend khác nếu an toàn theo method/nghiệp vụ và chính sách.

**Cân bằng tải không bảo đảm zero downtime trong mọi sự cố.** Đặc biệt với in-flight write, không thể biết đã commit hay chưa chỉ từ một connection reset.

## 11. Connection draining, rolling deploy và gỡ backend

Khi cập nhật ứng dụng, cần tránh cắt những request đang chạy.

~~~text
Backend A đang phục vụ
    |
    v
Đặt A ở trạng thái draining
    |
    +-- Không nhận request/kết nối mới theo policy
    +-- Cho phép request đang xử lý hoàn tất
    |
    v
Hết thời hạn hoặc hết in-flight
    |
    v
Đóng/thu hồi A an toàn
~~~

### 11.1. Draining khác health check thất bại

- **Unhealthy**: hệ thống phát hiện instance không đáng tin để phục vụ.
- **Draining**: instance có thể vẫn khỏe, nhưng **chủ động ngừng nhận công việc mới** để bảo trì hoặc triển khai.

Đây là hai lý do riêng để loại khỏi lựa chọn backend mới.

### 11.2. Kết nối dài làm draining khó hơn

WebSocket, streaming response, HTTP/2 gRPC stream hoặc long polling có thể kéo dài rất lâu. Nếu muốn deploy không chờ vô hạn, cần chính sách **graceful shutdown và deadline**, như:

- Dừng chấp nhận kết nối mới.
- Thông báo đóng stream hoặc dùng giao thức cho client reconnect.
- Đợi một khoảng hợp lý.
- Hủy cưỡng bức sau deadline có kiểm soát.

Không thể đảm bảo mọi kết nối kéo dài vô hạn đều tiếp tục không gián đoạn qua việc dừng một tiến trình.

### 11.3. Rolling update

Một chu trình rollout:

~~~text
N backend cũ đang ready
  → đưa một backend mới vào
  → đợi startup/readiness thực
  → chuyển một phần lưu lượng
  → drain một backend cũ
  → lặp lại
~~~

Cần xem **số replica tối thiểu, giới hạn surge/unavailable, thời gian khởi động và khả năng tương thích dữ liệu** giữa phiên bản. Rolling deploy không tự giải quyết lỗi schema DB hoặc lỗi API client/server.

## 12. Timeout, retry và retry storm

Một reverse proxy có thể có nhiều loại timeout:

- **Connect timeout**: thời gian tối đa chờ thiết lập kết nối tới upstream.
- **Read/response timeout**: thời gian chờ dữ liệu phản hồi hoặc điều kiện nhận dữ liệu theo định nghĩa sản phẩm.
- **Idle timeout**: thời gian kết nối/stream không có hoạt động theo chính sách.
- **Overall deadline**: ngân sách thời gian tổng cho request end-to-end.

**Không nhầm:** một `read timeout=5 s` có thể là “5 giây không nhận byte nào” chứ không phải toàn bộ request bắt buộc xong trong 5 giây; phải kiểm tra hợp đồng của thư viện/proxy.

### 12.1. Tại sao retry giúp trong một số lỗi?

Nếu backend A ngắt kết nối **trước khi nhận request** hoặc một request `GET` an toàn thất bại do lỗi tạm thời, retry có thể giúp phục hồi. Nhưng với `POST /charge-card`, nếu backend đã ghi nhận khoản thu trước khi response mất, retry **mà không có idempotency** có thể thu phí hai lần.

### 12.2. Idempotent vs safe method

Trong ngữ nghĩa HTTP:

- **Safe method** như `GET` nhằm **không yêu cầu thay đổi trạng thái theo ý nghĩa nghiệp vụ**; điều này không cấm server ghi log, metric.
- **Idempotent method** có ý nghĩa rằng **lặp cùng một request nhiều lần có cùng hiệu ứng dự định lên server** như một lần theo ngữ nghĩa method. `GET`, `PUT`, `DELETE` được định nghĩa idempotent ở mức phương thức HTTP; `POST` **không được mặc định idempotent**.

Tuy nhiên, một `GET` gửi tới API viết sai có thể vẫn gây side effect; ngữ nghĩa giao thức và **thực thi ứng dụng** phải tương thích. Một `POST` có **idempotency key** và giao thức transaction đúng có thể hỗ trợ retry an toàn trong một phạm vi được công bố.

### 12.3. Retry storm

Giả sử 100 request/giây tới backend đang quá tải. Nếu mỗi layer retry tối đa **3 lần**, số thử có thể tăng mạnh, đặc biệt khi client, gateway và service client **đều retry**.

~~~text
Client retry 3 lượt
   × gateway retry 3 lượt
       × service client retry 3 lượt
   → trong giới hạn xấu có thể thành 27 upstream attempts
      cho một công việc logic, nếu mọi tầng cùng thử đủ.
~~~

Đây là **ví dụ nhân ngân sách**, không phải hứa rằng mọi request luôn tạo đúng 27 lượt. Khi backend lỗi, lưu lượng retry tăng có thể làm backend **khó hồi phục hơn**.

### 12.4. Chính sách retry có kiểm soát

- Có **deadline tổng** và **retry budget**.
- Chỉ retry những lỗi có ý nghĩa tạm thời và **request an toàn để lặp**.
- Dùng **exponential backoff + jitter** để tránh đồng bộ làn sóng retry.
- Giới hạn **số tầng được phép retry**; có thể đặt một tầng làm chủ quyết định retry.
- Kết hợp **circuit breaker** hoặc cơ chế shed load khi backend quá tải.
- Phân biệt **lỗi trước khi gửi** và **trạng thái commit không rõ**.

### 12.5. Ví dụ deadline

Client có deadline tổng **2 giây**; proxy tiêu tốn 1,4 giây với lần thử đầu. Lần thử tiếp theo **không nên có lại toàn bộ ngân sách 2 giây** nếu mục tiêu end-to-end là 2 giây. Phải truyền/khấu trừ ngân sách còn lại hoặc chấm dứt đúng hạn.

## 13. Circuit breaker, bulkhead và rate limiting

Các kỹ thuật này thường xuất hiện cùng proxy và hệ thống phân tán nhưng không phải một thuật toán cân bằng tải.

### 13.1. Circuit breaker

Ý tưởng **cầu dao lỗi**: khi liên tục thấy thất bại theo policy, hệ thống tạm **ngừng gửi thêm** tới phụ thuộc có vẻ lỗi; sau thời gian hoặc điều kiện nhất định, nó cho một lượng request thử nghiệm để đánh giá phục hồi.

~~~text
CLOSED (cho request)
  | quá nhiều lỗi
  v
OPEN (từ chối nhanh / fallback)
  | tới thời điểm thử lại
  v
HALF-OPEN (thử giới hạn)
  +-- thành công → CLOSED
  +-- thất bại → OPEN
~~~

Không dùng circuit breaker để “nuốt lỗi”: client vẫn cần nhận thông tin thất bại hoặc fallback có nghĩa. Một fallback trả dữ liệu cũ/không đầy đủ phải tuân theo **độ tươi, bảo mật và yêu cầu nghiệp vụ**.

### 13.2. Bulkhead

**Bulkhead** chia tài nguyên (queue, thread pool, semaphore, connection pool) để **một loại công việc lỗi hoặc quá tải không chiếm toàn bộ hệ thống**.

~~~text
User API      → pool A (giới hạn riêng)
Batch export  → pool B (giới hạn riêng)
Admin API     → pool C (giới hạn riêng)
~~~

Giới hạn công việc nguy hiểm không phải để chậm toàn bộ hệ thống mà để có **khả năng cách ly lỗi**.

### 13.3. Rate limiting

**Rate limiter** quyết định số request được phép tới theo một cửa sổ, tốc độ hoặc trạng thái token. Ví dụ quy tắc **100 request/phút per API key** có thể bảo vệ backend khỏi một client gửi quá nhiều.

Một số thuật toán:

- **Fixed window**: đếm trong từng cửa sổ; có thể có burst tại ranh giới cửa sổ.
- **Sliding window**: tính số request trong cửa sổ trượt hoặc xấp xỉ.
- **Token bucket**: token được bổ sung theo tốc độ, có dung lượng cho burst.
- **Leaky bucket**: điều tiết đầu ra/tốc độ theo một mô hình đệm.

Việc dùng nhiều edge proxy đòi hỏi quyết định **rate limit per-instance hay toàn hệ**, có chia sẻ bộ đếm không và độ chính xác cần thiết đến đâu.

### 13.4. Rate limiting khác load shedding

- **Rate limiting** thường áp chính sách **lượng request được phép** trên client/key.
- **Load shedding** từ chối bớt công việc khi hệ thống thực tế **không đủ năng lực**, dù client chưa vượt quota.

Hai cơ chế có thể cùng trả `429 Too Many Requests`, `503 Service Unavailable` hoặc phản hồi khác tùy giao thức/chính sách; cần hiểu ý nghĩa status và header, không đoán từ số lỗi duy nhất.

## 14. Cache: giữ kết quả để tránh làm lại công việc

**Cache** là một nơi lưu **bản sao hoặc kết quả tính toán có thể tái sử dụng** nhằm giảm độ trễ, tải nguồn hoặc chi phí.

~~~text
Client yêu cầu tài nguyên K
        |
        v
    Cache lookup
      /      \
     / hit    \ miss
    v          v
 Trả bản     Origin tạo kết quả
 sao có         |
 hợp đồng        v
              Có thể ghi cache
                  |
                  v
              Trả response
~~~

Không phải mọi dữ liệu đều nên cache. Một kết quả có thể chứa **dữ liệu cá nhân, số dư thay đổi liên tục hoặc thông tin chịu quyền truy cập**. Muốn cache đúng phải trả lời ba câu hỏi:

1. **Khóa cache (*cache key*) là gì?**
2. **Dữ liệu này còn hợp lệ trong điều kiện nào?**
3. **Những ai được phép nhận bản sao ấy?**

### 14.1. Cache là bản sao, không phải nguồn sự thật mặc định

Nếu cache lưu `stock=10` nhưng database đã cập nhật `stock=4`, phục vụ `stock=10` cho thao tác quyết định mua hàng có thể gây lỗi. Phân biệt:

- **Cache cho hiển thị:** có thể chấp nhận cũ vài giây theo giao diện.
- **Nguồn quyết định nghiệp vụ:** nơi xác nhận tồn kho và commit giao dịch phải có dữ liệu/điều kiện nhất quán theo yêu cầu.

**Một cache hit nhanh không tự có nghĩa response đúng**. Nó chỉ đúng khi đáp ứng **quy tắc freshness, authorization và biến thể nội dung**.

### 14.2. Những loại cache thường gặp

| Loại | Thường ở đâu | Khóa thường dùng | Mục tiêu |
|---|---|---|---|
| **Browser/private HTTP cache** | Thiết bị client | URL + metadata biến thể | Giảm tải mạng, load nhanh |
| **Shared HTTP cache** | Proxy doanh nghiệp hoặc edge | Request target + `Vary`/policy | Dùng lại response cho nhiều client được phép |
| **CDN edge cache** | Điểm phân phối nội dung gần người dùng | URL/host/headers cấu hình | Giảm độ trễ và tải origin |
| **Reverse proxy cache** | Trước web backend | HTTP cache key | Giảm lần gọi app |
| **Application cache** | Trong process hoặc cache server | ID nghiệp vụ, query key | Giảm DB/compute |
| **Database buffer/page cache** | DB/OS | Page/khối dữ liệu | Giảm I/O lưu trữ |

Các loại này có **giao thức vô hiệu hóa và mô hình bảo mật khác nhau**. Một TTL trong Redis không tự là header `Cache-Control` của HTTP.

### 14.3. Cache hit, miss và stale

- **Hit:** tìm thấy entry phù hợp có thể sử dụng theo policy.
- **Miss:** không có entry phù hợp hoặc buộc đi lấy lại từ nguồn.
- **Fresh:** entry có thể dùng trực tiếp theo quy tắc tuổi/TTL.
- **Stale:** entry đã hết độ tươi; có thể cần revalidate, làm mới hoặc chỉ được phục vụ trong một ngoại lệ được phép.
- **Eviction:** loại entry do dung lượng hoặc chính sách thay thế, **không nhất thiết vì TTL hết**.

**Entry còn tồn tại trong RAM** không tự đồng nghĩa **được phép trả cho request hiện tại**.

## 15. Caching HTTP và các chỉ dẫn Cache-Control

HTTP định nghĩa những header điều khiển **khả năng lưu trữ, thời gian dùng lại và xác thực lại** của response. Cách triển khai cụ thể của proxy/CDN còn có chính sách riêng, nhưng cần nắm ngữ nghĩa cốt lõi.

### 15.1. Ví dụ tài nguyên công khai

~~~http
HTTP/1.1 200 OK
Content-Type: image/svg+xml
Cache-Control: public, max-age=3600
ETag: "asset-v3"

<svg>...</svg>
~~~

`public` cho biết response **được phép lưu bởi shared cache theo quy tắc HTTP** (nhưng không bắt buộc cache phải lưu); `max-age=3600` nêu thời gian độ tươi **3600 giây** từ mốc tuổi của response theo giao thức, không đơn giản là “3600 giây từ lúc một proxy bất kỳ nhìn thấy nó” nếu response đã có tuổi.

### 15.2. Bảng các chỉ dẫn quan trọng

| Chỉ dẫn | Ý nghĩa khái quát | Cảnh báo |
|---|---|---|
| `max-age=N` | Độ tươi tối đa N giây theo HTTP | Không buộc cache phải lưu |
| `s-maxage=N` | Độ tươi cho **shared caches** theo quy tắc ưu tiên | Thường khác chính sách browser |
| `public` | Cho phép shared cache lưu trong phạm vi quy tắc HTTP | Không biến dữ liệu riêng tư thành an toàn để chia sẻ |
| `private` | Không được shared cache lưu response như tài nguyên chia sẻ theo semantics | Private/browser cache vẫn có thể lưu nếu không có ràng buộc khác |
| `no-store` | Cache tuân thủ không lưu response/request theo phạm vi chỉ dẫn | Không thể hoàn tác bản sao đã bị ghi bởi hệ không tuân thủ |
| `no-cache` | Có thể lưu nhưng **phải xác thực lại trước khi dùng** theo giao thức | **Không có nghĩa tuyệt đối không lưu** |
| `must-revalidate` | Khi stale, không được dùng lại mà không xác thực thành công trong những điều kiện được chuẩn định nghĩa | Không đồng nghĩa response luôn phải revalidate khi fresh |
| `stale-while-revalidate=N` | Có thể phục vụ stale trong khoảng được phép khi đồng thời làm mới | Phụ thuộc hỗ trợ và tính đúng ngữ nghĩa |
| `stale-if-error=N` | Cho phép dùng stale trong điều kiện lỗi theo giới hạn | Không thích hợp cho mọi dữ liệu nghiệp vụ |
| `immutable` | Tín hiệu tài nguyên khó thay đổi trong thời gian fresh | Phải phối hợp URL fingerprint/versioning |

**Đặc biệt quan trọng:** `no-cache` và `no-store` **khác nhau**. Nếu muốn hạn chế lưu dữ liệu nhạy cảm, thường cần xem `private`, `no-store`, chính sách browser và tính chất tài nguyên. Đừng chỉ viết `no-cache` rồi nghĩ nội dung không bao giờ hiện diện trong cache.

### 15.3. Public, private và Authorization

Ví dụ endpoint:

~~~text
GET /me/profile
Authorization: Bearer <token>
~~~

Response chứa thông tin riêng của user A. Nếu proxy cache nó dưới key chỉ là `/me/profile`, rồi trả cho user B, đó là **lộ dữ liệu**.

Theo semantics HTTP, shared caches có **những hạn chế đặc biệt** với response cho request có `Authorization`, trừ khi response chứa chỉ dẫn phù hợp cho phép tái sử dụng theo chuẩn. Nhưng **không nên dựa riêng vào một mặc định bất kỳ** nếu cấu hình CDN/proxy tùy chỉnh có thể override. Tài nguyên riêng nên có chính sách rõ như `Cache-Control: private` hoặc `no-store` tùy yêu cầu, cùng kiểm tra quyền ở nơi thích hợp.

### 15.4. Cookie và khả năng cache

Có `Cookie` không phải luôn có nghĩa mọi response HTTP **tuyệt đối không thể cache**, cũng như không có cookie không có nghĩa response chắc chắn public. Điều quyết định gồm **header, policy, authorization, cache key và nội dung thực**.

Một trang trả giá theo **hạng thành viên** nhưng key không gồm yếu tố hạng có thể bị phục vụ sai phiên bản. Với nội dung riêng hoặc phức tạp, an toàn hơn thường là **không dùng shared cache** trừ khi chứng minh đầy đủ biến thể và bảo vệ.

### 15.5. `s-maxage` khác `max-age`

~~~http
Cache-Control: public, max-age=60, s-maxage=300
~~~

Theo semantics HTTP, private cache dùng `max-age=60` làm chỉ dẫn độ tươi liên quan; shared cache có thể ưu tiên `s-maxage=300`. Như vậy edge có thể giữ response fresh lâu hơn browser trong ví dụ, **nếu cache lưu và không có điều kiện khác**.

### 15.6. Cache directive không phải lời hứa origin không đổi

`max-age=3600` không làm dữ liệu origin **không thể thay đổi** trong 1 giờ. Nó là **chính sách cho phép cache tiếp tục dùng một bản trong thời gian đó**. Nếu origin đổi giá sau 10 phút, cache có thể vẫn phục vụ bản cũ trong thời gian fresh theo hợp đồng. Đây là **đánh đổi freshness–hiệu năng** cần được sản phẩm chấp nhận.

## 16. Validator: ETag và Last-Modified

Khi cache entry stale, client hoặc cache có thể gửi một **conditional request** để hỏi origin: “Bản tôi giữ còn dùng được không?”

### 16.1. ETag và If-None-Match

Lượt đầu:

~~~http
GET /articles/42 HTTP/1.1
Host: content.example.test

HTTP/1.1 200 OK
ETag: "article-42-v7"
Cache-Control: public, max-age=60
Content-Type: application/json

{"id":42,"title":"Networks"}
~~~

Sau khi entry cần revalidation:

~~~http
GET /articles/42 HTTP/1.1
Host: content.example.test
If-None-Match: "article-42-v7"
~~~

Nếu representation chưa thay đổi theo điều kiện, server có thể trả:

~~~http
HTTP/1.1 304 Not Modified
ETag: "article-42-v7"
Cache-Control: public, max-age=60
~~~

Cache kết hợp metadata được cập nhật theo quy tắc HTTP với **body đã lưu**, thay vì tải lại toàn bộ body từ origin.

### 16.2. `304` không phải response “không có tài nguyên”

`304 Not Modified` là câu trả lời cho **conditional retrieval**: biểu diễn cache đang có vẫn phù hợp theo điều kiện; nó **không phải 404** và không chứa body representation như response `200` thông thường.

### 16.3. ETag mạnh và yếu

- **Strong ETag** như `"v7"` được dùng cho những so sánh cần đồng nhất mạnh về representation theo chuẩn.
- **Weak ETag** có tiền tố `W/`, ví dụ `W/"v7"`, có thể biểu thị tương đương **về ngữ nghĩa** dù byte representation khác ở những chỗ được phép.

Không tự giả định `ETag` luôn là **hash mật mã của file**; đó là một validator do server tạo theo chính sách và yêu cầu giao thức.

### 16.4. Last-Modified và If-Modified-Since

Một cặp khác:

~~~http
Last-Modified: Wed, 21 Oct 2015 07:28:00 GMT
~~~

Sau đó client gửi:

~~~http
If-Modified-Since: Wed, 21 Oct 2015 07:28:00 GMT
~~~

Server đánh giá điều kiện và có thể trả `304`. Nhưng thời điểm sửa có **độ phân giải và độ chính xác** hữu hạn; nếu một tài nguyên đổi nhiều lần quá nhanh, `Last-Modified` không phải lúc nào phân biệt được mọi phiên bản. ETag thích hợp có thể mạnh hơn cho revalidation trong nhiều trường hợp.

### 16.5. Conditional request và lost update

`If-Match` có thể được dùng trong **cập nhật có điều kiện**:

~~~http
PUT /documents/7 HTTP/1.1
Host: api.example.test
If-Match: "doc-v5"
Content-Type: application/json

{"title":"Revised"}
~~~

Theo semantics HTTP, server có thể chỉ chấp nhận thay đổi nếu representation hiện tại phù hợp validator và từ chối với `412 Precondition Failed` khi không phù hợp. Đây là mô hình **optimistic concurrency control**, khác `If-None-Match` dùng cho việc revalidate GET.

## 17. Cache key và header Vary

Cache key trả lời: **Hai request nào được coi là yêu cầu cùng một representation để dùng lại?**

Trong một shared HTTP cache, URI/method cùng các yếu tố từ `Vary` và chính sách cache có thể quyết định lựa chọn entry. Một CDN cụ thể có thể thêm custom key, bỏ query parameter hoặc chuẩn hóa path — những lựa chọn đó phải được xác minh theo dữ liệu ứng dụng.

### 17.1. Cache key sai có thể trả nhầm dữ liệu

Giả sử:

~~~text
GET /products/42?currency=VND → 200 "100.000 ₫"
GET /products/42?currency=USD → 200 "$4"
~~~

Nếu custom cache key bỏ qua query `currency`, cả hai request có thể dùng chung một entry → **nội dung sai loại tiền**. Tương tự với `lang`, region, A/B variant hoặc phiên bản API.

### 17.2. Vary: yêu cầu phản hồi phụ thuộc header

Ví dụ origin nén gzip khi client hỗ trợ:

~~~http
HTTP/1.1 200 OK
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: public, max-age=600
~~~

`Vary: Accept-Encoding` báo rằng representation được chọn phụ thuộc request header `Accept-Encoding`. Cache tuân thủ cần đối chiếu trường request này khi chọn bản sao phù hợp, tránh trả một representation nén mà client không hỗ trợ.

### 17.3. Vary và ngôn ngữ

~~~http
Vary: Accept-Language
~~~

Có thể dùng khi origin chọn bản tiếng Việt/Anh theo header. Tuy vậy, **phân mảnh cache key** theo nhiều giá trị `Accept-Language` có thể làm hit ratio giảm mạnh; nếu sản phẩm có URL riêng `/vi/` và `/en/`, biến thể theo path có thể dễ quản lý hơn trong một số hệ thống.

### 17.4. Vary không phải giải pháp tự động cho dữ liệu user

Đưa `Vary: Cookie` hoặc `Vary: Authorization` vào response có thể làm cache phân biệt request theo những trường đó, nhưng không đủ để bảo đảm **quyền truy cập, bí mật token, bộ nhớ cache chứa dữ liệu cá nhân và logic dùng lại được an toàn**. Với nội dung riêng tư, thường cần **cấm shared caching** hoặc một thiết kế được kiểm chứng chặt chẽ.

### 17.5. Cache key fragmentation

Hai URL:

~~~text
/assets/app.js?utm_source=a
/assets/app.js?utm_source=b
~~~

có thể trả cùng nội dung, nhưng tạo hai key nếu query được giữ nguyên. Một CDN có thể cấu hình loại bỏ **tham số tracking chắc chắn không ảnh hưởng representation** để tăng hit ratio. Tuy nhiên **không bỏ các tham số ảnh hưởng dữ liệu, quyền truy cập hoặc bảo mật**, nếu không tạo lỗi cache key collision.

## 18. Tuổi response, Age và TTL

Giả sử edge giữ response được phép fresh trong 120 giây. Một request tới sau 20 giây có thể dùng entry fresh; request tới sau 150 giây có thể phải revalidate hoặc lấy lại.

### 18.1. Mô hình tuổi đơn giản

\[
remainingFreshness\approx\max(0,\ TTL-age).
\]

Nếu `TTL=120` và entry tuổi 45 giây, còn khoảng **75 giây fresh** trong mô hình đơn giản. Tuy nhiên HTTP có cách tính **current_age** với `Date`, `Age`, thời gian truyền và các yếu tố khác; không suy rằng mọi cache chỉ cần `time.now()-received_at` là đã tuân chuẩn.

### 18.2. Header Age

Shared cache có thể thêm:

~~~http
Age: 45
~~~

để cho biết tuổi ước lượng của response theo giao thức tại thời điểm gửi. `Age` không phải con số “số giây từ lúc object được origin tạo” theo mọi nghĩa nghiệp vụ; nó phục vụ **tính toán tuổi của response trong hệ cache HTTP**.

### 18.3. Heuristic caching

Một số cache có thể sử dụng **heuristic freshness** cho response được phép cache mà không có explicit freshness, theo quy tắc chuẩn và chính sách. Nhưng với API có dữ liệu thay đổi nhanh hoặc nhạy cảm, **không dựa vào heuristic**; hãy cấp chỉ dẫn Cache-Control rõ ràng.

### 18.4. Cache evicted trước TTL

Một entry với `max-age=3600` có thể bị đẩy khỏi cache sau 20 giây vì thiếu dung lượng hoặc chính sách eviction. `max-age` là **giới hạn độ tươi**, không phải cam kết giữ entry trong bộ nhớ tối thiểu 3600 giây.

### 18.5. Stale-while-revalidate

Một response:

~~~http
Cache-Control: public, max-age=60, stale-while-revalidate=30
~~~

có thể cho phép cache hỗ trợ phục vụ bản stale trong khoảng **30 giây sau khi hết fresh** đồng thời kiểm tra/cập nhật bản mới theo semantics áp dụng. Đây là cách giảm độ trễ lúc hết TTL nhưng người dùng có thể thấy **dữ liệu cũ ngắn hạn**.

**Không áp dụng máy móc** cho giá thanh toán, quyết định quyền, số dư hoặc trạng thái đặt hàng nếu stale data có thể tạo quyết định sai.

## 19. CDN: đưa nội dung gần người dùng

**Content Delivery Network (CDN)** là mạng hạ tầng phân phối nội dung hoặc xử lý yêu cầu qua các điểm **edge**, nhằm giảm độ trễ, tải origin và có thể cải thiện khả năng chịu tải.

~~~text
User Hà Nội ──> Edge gần Hà Nội ────┐
                                   |
User Singapore ──> Edge Singapore ─┼──> Origin / central service
                                   |
User Paris ──> Edge Paris ─────────┘
~~~

Hình trên chỉ thể hiện **vị trí logic**, không bảo đảm một yêu cầu luôn tới edge gần nhất về khoảng cách địa lý. Đường đi còn phụ thuộc DNS, anycast, định tuyến BGP, mạng ISP, tải POP và chính sách CDN.

### 19.1. Những nội dung dễ cache tại CDN

- Hình ảnh và biểu tượng có **URL phiên bản**.
- CSS, JavaScript đã bundle/fingerprint.
- Font/tài nguyên tĩnh công khai.
- Tài liệu công khai được cập nhật có kiểm soát.
- Những GET API công khai có policy freshness rõ ràng.

Những nội dung đòi tính đúng theo user/session hoặc thay đổi tức thì cần thiết kế thận trọng; **có CDN không có nghĩa mọi response tự được cache**.

### 19.2. URL fingerprinting

Ví dụ:

~~~text
/assets/app.7ac491.js
/assets/app.e8102f.js
~~~

Nếu mỗi lần nội dung đổi, URL mới được sinh và tên cũ **không bị tái sử dụng cho nội dung khác**, ta có thể dùng cache dài hơn:

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

Nhưng phải giữ quy tắc **nội dung của URL đã công bố không đổi**; nếu vẫn ghi đè byte tại cùng URL, client có thể giữ bản cũ lâu theo policy. Một số tài nguyên HTML trỏ tới asset mới có thể cần TTL ngắn hơn hoặc revalidation.

### 19.3. Edge và origin shield

Một số CDN có tầng **origin shield/tiered cache**: nhiều edge miss có thể hỏi một cache trung gian thay vì tất cả đánh thẳng origin:

~~~text
Edge A ─┐
Edge B ─┼──> Shield cache ──> Origin
Edge C ─┘
~~~

Điều này có thể giảm số truy cập origin, nhưng cũng thêm một điểm trung gian và những chính sách **TTL, cache key, revalidation và failover** cần hiểu.

### 19.4. CDN không mặc định giải quyết dữ liệu phân tán

CDN edge cache thường không phải nơi quyết định **transaction CSDL**. Một trang thương mại có thể cache ảnh sản phẩm ở edge trong khi vẫn hỏi backend/database để xác nhận **tồn kho thật** và giá áp dụng khi thanh toán.

Không được lấy một snapshot hiển thị cũ ở edge làm cơ sở duy nhất để cam kết giao dịch vượt ràng buộc nghiệp vụ.

## 20. Cache dữ liệu ứng dụng: khác HTTP cache như thế nào?

Một service có thể đọc dữ liệu từ cache như Redis hoặc một in-memory map:

~~~text
GET /products/42
     |
     v
App backend
  | lookup key product:42
  v
Data cache ── hit ──> object sản phẩm
  |
  +-- miss --> Database --> set cache --> trả object
~~~

**HTTP cache** lưu representation và metadata HTTP theo semantics HTTP; **data cache** có thể lưu object, record, kết quả query hoặc phép tính nghiệp vụ theo giao thức do ứng dụng quyết định. Data cache không tự hiểu `Cache-Control` và `Vary` trừ khi người lập trình xây dựng sự tương thích.

### 20.1. Cache-aside (*lazy loading*)

Một chiến lược phổ biến:

~~~python
def get_product(product_id):
    key = f"product:{product_id}"
    cached = cache.get(key)
    if cached is not None:
        return cached

    product = database.read_product(product_id)
    if product is not None:
        cache.set(key, product, ttl_seconds=30)
    return product
~~~

`cache` và `database` ở đây là **các giao diện giả định**, không phải một API thư viện cụ thể. Chưa xử lý đồng thời, serialization, lỗi backend cache, negative caching hay consistency. `None` được dùng như **miss marker** trong mô hình; với dữ liệu có thể thực sự là `None`, cần sentinel riêng.

### 20.2. Cache-aside và cập nhật

Giả sử ghi sản phẩm mới:

1. Transaction cập nhật database thành công.
2. Ứng dụng **xóa/invalidate** cache key liên quan.
3. Request sau đọc DB và tái tạo cache.

Nhưng giữa các bước có thể có race:

~~~text
Reader A: cache miss
Reader A: đọc DB phiên bản cũ
Writer B: cập nhật DB phiên bản mới
Writer B: invalidate cache
Reader A: set lại cache bằng phiên bản cũ
~~~

Kết quả là **giá trị cũ bị tái đưa vào cache** dù writer đã invalidate. Cần chọn giao thức phù hợp với mức nhất quán: versioned keys, atomic compare/version check, invalidation event theo thứ tự, TTL ngắn hoặc đọc authoritative khi ra quyết định.

### 20.3. Write-through và write-behind

| Chiến lược | Ý tưởng | Điểm cần cẩn trọng |
|---|---|---|
| **Cache-aside** | App tự đọc và điền cache khi miss | Stale/race invalidate |
| **Read-through** | Cache layer tải từ source khi miss | Phụ thuộc availability/failure của layer |
| **Write-through** | Ghi được phối hợp qua cache và tầng nguồn | Cần xác định commit, tính nhất quán khi một bước lỗi |
| **Write-behind/write-back** | Ghi cache rồi đẩy xuống nguồn muộn hơn | Có thể mất dữ liệu nếu cache lỗi trước khi flush bền vững |

Không đồng nhất write-through/write-back của **CPU cache** với cơ chế cache ứng dụng trên mạng; tên gần nhau nhưng phạm vi và yêu cầu khác.

### 20.4. Negative caching

Nếu một ID không tồn tại và origin nhận lượng lớn yêu cầu lặp lại, có thể cache ngắn hạn một kết quả **not found** theo policy. Trong HTTP, một số response như `404` có thể cache khi điều kiện chuẩn cho phép; trong application cache, cần quy ước riêng.

**Rủi ro:** tài nguyên vừa được tạo có thể tiếp tục bị báo 404 nếu negative cache chưa invalidated; do đó TTL/thời điểm công bố phải được cân nhắc.

### 20.5. Cache nội bộ và nhiều app instances

Nếu App A giữ một map cache trong RAM và App B giữ map khác, sau khi A cập nhật:

~~~text
App A cache: product 42 v2
App B cache: product 42 v1
~~~

Hai request tới hai backend có thể trả **khác nhau**. Một distributed cache giúp chia sẻ một nơi lưu trữ dữ liệu nhưng vẫn cần **invalidation, replication, fault handling và serialization**, không phải cứ “cùng dùng Redis” là mọi update tức thì nhất quán theo mọi yêu cầu.

## 21. Cache invalidation: khi dữ liệu thay đổi

Tính hữu ích của cache phụ thuộc vào quy tắc **khi nào bản sao phải mất hiệu lực**.

### 21.1. TTL-based invalidation

Entry có thời hạn:

~~~text
set(key="product:42", value=..., TTL=60s)
~~~

Sau 60 giây, hệ thống có thể coi entry đã hết hạn và cần tải lại. Điều này dễ triển khai, nhưng trong 60 giây **có thể vẫn có stale data** nếu source thay đổi ngay sau khi cache được tạo.

### 21.2. Event-driven invalidation

Khi sản phẩm thay đổi, một event:

~~~text
ProductUpdated(id=42, version=19)
~~~

có thể khiến các cache liên quan xóa key hoặc thay phiên bản. Cần xử lý **trễ, mất event, event lặp và đảo thứ tự**; nếu nhận `version=19` rồi sau đó nhận event cũ `version=18`, không được vô tình đưa dữ liệu lùi về v18.

### 21.3. Versioned keys

Thay vì giữ key cố định `product:42`, có thể dùng:

~~~text
product:42:v18
product:42:v19
~~~

Nếu pointer/current-version được công bố an toàn, reader có thể dùng key v19 mà không sửa nội dung v18. Cách này giảm ghi đè bản cũ nhưng cần **cơ chế biết version mới và dọn entry cũ**; không tự giải quyết consistency ở điểm chỉ định phiên bản hiện tại.

### 21.4. Purge và cache busting

CDN có thể hỗ trợ **purge theo URL, tag, prefix hoặc API** tùy nhà cung cấp. Một cách khác là đổi URL khi asset đổi, ví dụ `app.abcd.js` sang `app.efgh.js`.

Purge có thể mất thời gian lan truyền tới nhiều POP; **không giả định hiệu lực toàn thế giới đồng thời tuyệt đối** nếu dịch vụ không có bảo đảm như vậy.

### 21.5. TTL theo tính chất dữ liệu

| Dữ liệu | Mức stale thường có thể chấp nhận | Thiết kế gợi ý |
|---|---|---|
| Logo có URL hash | Lâu | Cache dài với URL bất biến |
| Bài viết công khai | Vài phút tùy chính sách biên tập | TTL + revalidate/ETag |
| Danh sách sản phẩm | Vài giây/phút tùy sản phẩm | Cache có kiểm soát |
| Giá thanh toán cuối | Thường cần xác minh hiện hành | Validate ở giao dịch/nguồn có thẩm quyền |
| Tồn kho khi đặt mua | Không được dùng stale để commit vượt kho | Conditional transaction |
| Thông tin tài khoản cá nhân | Phụ thuộc bảo mật và yêu cầu | Không shared-cache nếu không chứng minh an toàn |
| Quyết định phân quyền | Thường cần freshness/chính sách đặc biệt | Authz ở boundary tin cậy, invalidation đúng |

Đây là **hướng suy nghĩ**, không phải quy định TTL áp dụng cho mọi doanh nghiệp.

## 22. Cache stampede và thundering herd

Khi nhiều request cùng gặp cache miss hoặc cùng hết hạn một key phổ biến, chúng có thể **đồng loạt truy cập origin/database**:

~~~text
Cache key "homepage" hết hạn
  ├── Request 1 ──> DB
  ├── Request 2 ──> DB
  ├── Request 3 ──> DB
  ...
  └── Request 1000 ──> DB
~~~

Đây là **cache stampede** hoặc một dạng thundering herd. Cache bình thường giảm tải, nhưng lúc miss đồng loạt có thể **khuếch đại tải đột ngột**.

### 22.1. Request coalescing / single-flight

Một cơ chế **single-flight** cho phép chỉ một tác vụ tải giá trị cho một key tại một thời điểm, những tác vụ khác **đợi cùng kết quả**:

~~~text
100 requests cùng miss key K
        |
        +--> 1 loader tới origin
        |
        +--> 99 waiter chờ kết quả
~~~

Tình huống thành công có thể giảm 100 lượt origin thành 1 trong phạm vi phối hợp. Nhưng khi loader bị lỗi, cần quy định **timeout, hủy, retry và trả lỗi cho waiter** để tránh tất cả cùng bị giữ vô hạn.

### 22.2. TTL jitter

Nếu 10.000 key được cache cùng thời điểm, có cùng TTL chính xác 300 giây, chúng có thể cùng hết hạn. Thêm một độ lệch nhỏ **ngẫu nhiên có kiểm soát** vào TTL có thể giảm hiện tượng đồng bộ thời điểm hết hạn.

Tuy nhiên, jitter không bảo đảm giảm stampede cho **một hot key duy nhất**; với hot key vẫn cần single-flight, stale serving, prefetch hoặc giải pháp tương đương.

### 22.3. Stale-while-revalidate và stale-if-error

Một cache có thể phục vụ **bản cũ còn được phép** trong lúc làm mới hoặc khi origin lỗi, theo header/chính sách và phạm vi áp dụng. Lợi ích là tránh tất cả request phải chờ origin; đánh đổi là **độ tươi**.

Không chọn phục vụ stale cho **phản hồi chứa dữ liệu user khác** hoặc một quyết định thanh toán/ủy quyền chỉ vì nó giúp giảm latency.

### 22.4. Hot key và sharding

Một key được đọc quá nhiều có thể tạo hotspot ngay cả khi cache hit. Có thể dùng replication, local caches hoặc phân vùng/read scaling, nhưng phải xét **invalidation fan-out** và tính nhất quán. Dữ liệu rất nóng không tự biến thành dễ scale nếu mọi reader phải chờ một điểm đồng bộ chung.

### 22.5. Cache penetration

Kẻ gửi nhiều key không tồn tại có thể khiến cache liên tục miss và chọc vào DB. Negative caching, validation đầu vào, rate limiting và cơ chế chống abuse có thể giảm tải. Không nên lưu **phản hồi nhạy cảm/không hợp lệ** vô hạn chỉ để tăng hit ratio.

## 23. Đo lợi ích cache bằng hit ratio và độ trễ

**Hit ratio** theo request:

\[
H=\frac{N_{hit}}{N_{hit}+N_{miss}}.
\]

Ví dụ 8.000 hit và 2.000 miss trong một cửa sổ:

\[
H=\frac{8000}{10000}=0{,}8=80\%.
\]

### 23.1. Thời gian trung bình trong mô hình đơn giản

Nếu cache hit mất \(t_h\) và miss mất \(t_m\), bỏ qua overlap và tải thay đổi:

\[
E[T]\approx H\,t_h+(1-H)\,t_m.
\]

Với \(H=0{,}8\), \(t_h=10\,ms\), \(t_m=200\,ms\):

\[
E[T]\approx0{,}8\cdot10+0{,}2\cdot200=48\,ms.
\]

Nếu không có cache và mọi request đều mất 200 ms trong mô hình so sánh, mức giảm thời gian trung bình là đáng kể. Nhưng trong thực tế, miss có thể chậm hơn khi **1000 request cùng tới DB**, và cache có thể tăng overhead khi không hữu ích.

### 23.2. Hit ratio theo byte

Nếu 90% request hit nhưng 10% miss là **video lớn**, lưu lượng origin vẫn có thể cao. Hãy phân biệt:

- **Request hit ratio**: tỷ lệ số request được cache xử lý.
- **Byte hit ratio**: tỷ lệ byte giao cho client được phục vụ từ cache theo định nghĩa metric.
- **Origin fetch rate**: số lần/byte đi tới nguồn.

Không dùng một tỷ lệ hit “90%” không có định nghĩa để kết luận tiết kiệm 90% chi phí origin.

### 23.3. P95/p99 và tail latency

Mean latency có thể giảm trong khi **1% request chậm nhất** vẫn gặp miss, revalidation hoặc timeout dài. Cần đo **median, p95, p99**, phân loại hit/miss/stale, và xem retry đang làm tăng tail latency hay không.

### 23.4. Cache hit rate không phải tỷ lệ đúng

Một hệ thống cache sai key có thể đạt **99,9% hit** nhưng liên tục phục vụ dữ liệu **sai user hoặc sai currency**. Do đó cần đánh giá đồng thời **correctness, freshness, error rate và bảo mật**, không chỉ tối ưu một metric hiệu năng.

## 24. Mô phỏng TTL cache bằng Python

Ta dùng một cache đơn giản theo thời gian **được truyền vào**, giúp tái hiện kết quả mà không chờ đồng hồ hệ thống và không tạo kết nối mạng.

### 24.1. Cache tối giản

~~~python
from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")

@dataclass(frozen=True)
class CacheEntry(Generic[T]):
    value: T
    expires_at: float

class TtlCache(Generic[T]):
    def __init__(self):
        self._items: dict[str, CacheEntry[T]] = {}

    def get(self, key: str, now: float) -> T | None:
        entry = self._items.get(key)
        if entry is None:
            return None
        if now >= entry.expires_at:
            self._items.pop(key, None)
            return None
        return entry.value

    def set(self, key: str, value: T, now: float, ttl: float) -> None:
        if ttl <= 0:
            raise ValueError("TTL must be positive")
        self._items[key] = CacheEntry(value, now + ttl)

    def invalidate(self, key: str) -> None:
        self._items.pop(key, None)
~~~

### 24.2. Truy vết TTL

~~~python
cache = TtlCache[str]()
cache.set("product:42", "Version 1", now=100.0, ttl=60.0)

assert cache.get("product:42", now=120.0) == "Version 1"
assert cache.get("product:42", now=159.9) == "Version 1"
assert cache.get("product:42", now=160.0) is None

cache.set("product:42", "Version 2", now=161.0, ttl=30.0)
cache.invalidate("product:42")
assert cache.get("product:42", now=162.0) is None
~~~

Các `assert` là **kết quả kỳ vọng của ví dụ**, không phải báo cáo đã chạy mã. Mô hình này không phải HTTP cache chuẩn và chưa xử lý:

- Đồng bộ giữa nhiều thread.
- Negative cache và trường hợp giá trị thực là `None`.
- LRU/eviction vì giới hạn bộ nhớ.
- TTL tính từ wall-clock hay monotonic clock.
- Cache stampede.
- `ETag`, `Age`, `Vary` hoặc `Cache-Control`.
- Các yêu cầu bảo mật, tenant isolation và cache key canonicalization.

### 24.3. Từ khóa string tới typed key

Một thiết kế có thể dùng key dạng:

~~~text
product:<tenant>:<product_id>:<locale>:<currency>:<version>
~~~

Nhưng phải kiểm chứng **mỗi yếu tố ảnh hưởng nội dung hoặc quyền** đều được phản ánh trong key hoặc ràng buộc kiểm tra khác. Ngược lại, thêm quá nhiều yếu tố ngẫu nhiên khiến cache bị **phân mảnh**, giảm hit ratio và gây tăng bộ nhớ.

### 24.4. Thử nghiệm cache key bug

~~~python
def bad_key(product_id: str) -> str:
    return f"product:{product_id}"

assert bad_key("42") == bad_key("42")
~~~

Đoạn trên không cố mô phỏng một request có currency; nó chỉ cho thấy key chỉ phụ thuộc ID nên **không thể phân biệt** hai phiên bản VND/USD nếu cùng ID. Muốn key đúng, cần thiết kế:

~~~python
def price_key(product_id: str, currency: str) -> str:
    return f"price:{product_id}:{currency}"

assert price_key("42", "VND") != price_key("42", "USD")
~~~

Trong hệ thống thật, có thể còn các yếu tố **store, region, pricing tier, authorization** và phiên bản giá; hai dòng code không tự xác nhận đầy đủ yêu cầu nghiệp vụ.

## 25. Bảo mật tại proxy và cache: ranh giới tin cậy

Proxy đứng trước ứng dụng thường là **điểm đầu vào dữ liệu không tin cậy**. Nó có thể giảm bề mặt tấn công bằng chính sách phù hợp, nhưng cũng tạo thêm **nơi xử lý URL, header, TLS và trạng thái cache**. Các rủi ro thường gặp:

### 25.1. Tin nhầm địa chỉ IP client

Khi client đi qua proxy:

~~~text
Client (IP C) → Reverse proxy (IP P) → App
~~~

App nhìn thấy TCP peer là **proxy P**, không nhất thiết là IP C. Để chuyển thông tin client ban đầu, proxy có thể dùng header như:

~~~http
X-Forwarded-For: 198.51.100.10
X-Forwarded-Proto: https
X-Forwarded-Host: shop.example.test
~~~

Đây là những tên header phổ biến, nhưng **giá trị chỉ đáng tin nếu được thiết lập/kiểm soát bởi proxy đáng tin cậy và áp chính sách đúng**. Một client trực tiếp có thể tự gửi header cùng tên. Nếu app đọc `X-Forwarded-For` do user tự cung cấp làm căn cứ **cho phép admin, rate limit hoặc chặn địa lý**, ứng dụng có thể bị spoofing.

### 25.2. Trust chain của `X-Forwarded-For`

Trong môi trường nhiều proxy, trường `X-Forwarded-For` có thể có **danh sách địa chỉ** được các proxy nối thêm. Cần cấu hình **known trusted proxies** và thuật toán lấy client IP theo chuỗi tin cậy, không đơn giản “lấy phần tử đầu” trong mọi kiến trúc.

~~~text
Untrusted client → Trusted edge → Trusted internal proxy → App
~~~

Tại ranh giới Internet, edge thường nên **xóa/chuẩn hóa các forwarded headers không đáng tin** trước khi thêm dữ liệu do nó xác minh. Ở downstream, chỉ tin các header từ đúng mạng/proxy đã được thỏa thuận.

### 25.3. `Forwarded` và `Via`

HTTP còn có trường chuẩn `Forwarded` nhằm truyền metadata liên quan hop, và `Via` để mô tả một số proxy/gateway trung gian theo semantics giao thức. Không nên tự gộp chúng thành một giá trị “IP thật đã được xác minh”; mỗi header có mục đích và quy tắc xử lý riêng.

### 25.4. Host header và URL dùng để sinh link

Nếu ứng dụng lấy `Host` hoặc `X-Forwarded-Host` không tin cậy để tạo **link đặt lại mật khẩu, redirect hoặc URL callback**, có thể sinh ra địa chỉ do kẻ tấn công kiểm soát. Cần:

- Kiểm tra **hostname hợp lệ** theo danh sách/domain đã cấu hình.
- Tin forwarded host chỉ từ proxy đáng tin.
- Không xây URL nhạy cảm dựa trên input chưa kiểm tra.

Đây là ví dụ cho thấy việc **thêm header ở proxy** có thể ảnh hưởng **bảo mật ở tầng ứng dụng**.

### 25.5. Cache poisoning

**Cache poisoning** xảy ra khi attacker làm cache lưu một response hoặc một biến thể **không nên được dùng cho những request khác**, rồi phục vụ nó cho nhiều người.

Một nguyên nhân khái niệm: origin tạo nội dung dựa vào header `X-Theme`, nhưng CDN cache key **không phân biệt header ấy**. Nếu nội dung được đưa vào cache từ request do attacker điều khiển, người dùng khác có thể thấy bản không mong muốn.

Giảm thiểu:

- Chỉ cache response phù hợp **policy và phạm vi chia sẻ**.
- Khai báo/cache key hóa đúng mọi yếu tố ảnh hưởng representation.
- Chuẩn hóa/kiểm tra header, host, query và request target.
- Không cache response có nội dung phụ thuộc dữ liệu user mà thiếu phân tách/quyền.
- Quan sát cache HIT/MISS và thử nghiệm **request khác nhau nhưng cùng key**.

### 25.6. Web cache deception

Một tình huống rủi ro là URL trông giống static asset nhưng ứng dụng thực sự trả **nội dung riêng của user**, trong khi một cache trung gian quyết định cache dựa trên pattern URL/extension không khớp với semantics tài nguyên.

Không được chỉ dựa vào “đường dẫn có đuôi `.css` hoặc `.jpg`” để kết luận response công khai. **Quyền, loại dữ liệu, header và cache policy** phải thống nhất qua các tầng.

### 25.7. Request smuggling và parsing khác nhau

Khi các HTTP intermediary **diễn giải ranh giới request khác nhau**, dữ liệu có thể bị gán nhầm giữa request/connection, tạo lỗi bảo mật nghiêm trọng. Nguyên tắc phòng ngừa là:

- Dùng implementation HTTP đã được cập nhật.
- Tuân thủ quy tắc framing, không chuyển tiếp request mơ hồ.
- Chuẩn hóa hoặc từ chối request không hợp lệ.
- Kiểm thử sự tương thích giữa các proxy/backend.
- Giới hạn độ tin cậy của mọi header từ client.

Không cần nắm các chuỗi tấn công cụ thể để hiểu nguyên lý: **hai thành phần liên tiếp phải thống nhất cách xác định ranh giới dữ liệu**.

### 25.8. SSRF qua proxy và gateway

Nếu ứng dụng hoặc proxy được phép lấy URL do người dùng cung cấp, nó có thể bị lợi dụng để yêu cầu tới **địa chỉ nội bộ, metadata service hoặc tài nguyên không dành cho client**. Đây là rủi ro *server-side request forgery* (**SSRF**).

Biện pháp theo thiết kế:

- Tránh mở tùy ý URL người dùng cung cấp; dùng allowlist đích thực sự cần.
- Phân giải DNS và kiểm tra đích kết nối theo chính sách, xét **DNS rebinding/redirect**.
- Chặn truy cập mạng nội bộ nhạy cảm tại **network boundary**.
- Giới hạn scheme, port, protocol và kích thước response.
- Không coi một regex URL đơn giản là sandbox mạng hoàn chỉnh.

### 25.9. TLS termination và bí mật

Tại nơi giải mã TLS, request body/token có thể xuất hiện **dưới dạng plaintext trong bộ nhớ tiến trình**. Log/access tracing phải tránh ghi **Authorization, cookie phiên, số thẻ hoặc dữ liệu riêng** theo mặc định. TLS trên đường truyền không tự bảo đảm **log, bộ nhớ, cache hoặc backend** được bảo vệ đúng.

### 25.10. WAF và giới hạn

WAF có thể nhận diện một số dạng request nguy hiểm, nhưng **không thể biết toàn bộ quyền của từng đối tượng nghiệp vụ** trong mọi ứng dụng. Một `GET /orders/100` có cú pháp hợp lệ vẫn có thể là truy cập trái phép nếu chủ user không sở hữu order 100. **Authorization ở backend vẫn bắt buộc**.

## 26. Quan sát hệ thống nhiều lớp: log, metrics và distributed tracing

Khi request trả lỗi, có thể **rất khó biết lỗi xảy ra ở đâu**:

~~~text
Browser → CDN → Gateway → LB → Service → Data cache → DB
                      ↑          ↑               ↑
                   timeout?   backend?        DB slow?
~~~

Các lớp quan sát bổ trợ nhau:

### 26.1. Access log

Một request log có thể ghi:

~~~text
request_id=7f31
method=GET
path=/products/42
status=504
duration_ms=1200
upstream=app-B
upstream_duration_ms=1000
cache_status=MISS
~~~

Đây là **ví dụ cấu trúc**, không phải log lấy từ sản phẩm cụ thể. Khi ghi log cần tránh chứa token, cookie, query nhạy cảm hoặc dữ liệu khách hàng ngoài nhu cầu và quyền cho phép.

### 26.2. Metrics quan trọng

| Metric | Giúp trả lời |
|---|---|
| Request rate (RPS) | Có bao nhiêu request tới? |
| Error rate theo status | Lỗi đang tăng ở đâu? |
| Latency p50/p95/p99 | Độ trễ thường và tail latency? |
| Active connections/requests | Backend nào đang gánh tải? |
| Queue depth | Có backlog do quá tải? |
| Health check state | Backend nào bị loại khỏi pool? |
| Retry count | Sự cố có bị retry khuếch đại? |
| Cache hit/miss/stale/revalidate | Cache có giúp hay sai policy? |
| Origin fetch rate/bytes | Có thực sự giảm tải origin? |
| TLS handshake failures | Có lỗi chứng chỉ/giao thức/đường truyền? |

**Một metric không đủ để kết luận nguyên nhân.** RPS giảm có thể do CDN hit nhiều hơn, client ngừng gửi hoặc gateway từ chối request; cần kết hợp nhiều lớp.

### 26.3. Request ID

Một **request ID** giúp tìm dấu vết của một yêu cầu qua các service. Gateway có thể tạo một ID mới và chuyển tiếp theo chính sách; backend ghi ID vào log. Phải bảo vệ khỏi việc client giả mạo ID có thể gây nhầm log hoặc làm hỏng định dạng; có thể cần tạo/chuẩn hóa tại ranh giới đáng tin.

### 26.4. Distributed tracing

Tracing liên kết **span** của các hoạt động theo một trace:

~~~text
Trace T
  ├─ Edge request:            140 ms
  ├─ Gateway → order API:     125 ms
  │    ├─ Validate token:     10 ms
  │    ├─ App logic:           8 ms
  │    └─ DB query:           90 ms
  └─ Send response:            5 ms
~~~

Sơ đồ minh họa **các khoảng thời gian**; không được cộng tùy tiện các span lồng nhau thành tổng vì thời gian có thể **chồng lấp**. Tracing giúp định vị độ trễ nhưng chịu **sampling, clock, instrumentation overhead và mất span**.

### 26.5. Trace context qua proxy

Có những định dạng header để lan truyền trace context qua HTTP, ví dụ `traceparent` theo W3C Trace Context trong hệ tương thích. Một reverse proxy có thể giữ hoặc thiết lập trace context theo chính sách tin cậy.

Không được xem mọi trace ID từ client là dữ liệu **đã xác thực**; cần giới hạn cách nó ảnh hưởng log, sampling và tương quan dữ liệu.

### 26.6. Khi cache hit không có backend span

Một request được CDN trả từ cache có thể **không xuất hiện trong access log của origin**, vì origin **không nhận request ấy**. Khi phân tích lưu lượng toàn hệ, cần lấy metrics ở **client/edge và origin** theo đúng phạm vi thay vì chỉ nhìn backend.

## 27. Các mã trạng thái liên quan proxy và upstream

Một số HTTP status thường gặp:

| Mã | Ý nghĩa khái quát | Gợi ý điều tra |
|---:|---|---|
| **200** | Phản hồi thành công với representation | Có từ cache hay origin? |
| **301/302/307/308** | Chuyển hướng theo semantics mã | Ai tạo redirect, URL có đúng scheme/host? |
| **304** | Representation chưa đổi theo điều kiện | Có body cache để dùng và validator hợp lệ? |
| **401** | Chưa xác thực phù hợp | Chính sách auth và header truyền đi đúng? |
| **403** | Từ chối truy cập | Proxy/WAF hay backend quyết định? |
| **404** | Không tìm thấy tài nguyên | Route sai, origin trả 404 hay negative cache? |
| **408** | Request timeout theo semantics server | Phân biệt timeout client/proxy |
| **429** | Quá nhiều yêu cầu | Rate limiting ở tầng nào? |
| **500** | Server error chung | Origin exception hay intermediary? |
| **502** | Bad Gateway | Proxy/gateway nhận phản hồi không hợp lệ từ upstream hoặc lỗi tương đương theo triển khai |
| **503** | Service Unavailable | Hết backend khỏe, quá tải, bảo trì hoặc lý do khác |
| **504** | Gateway Timeout | Gateway/proxy không nhận phản hồi upstream kịp thời |

Các mã HTTP có **semantics chuẩn**, còn cách một proxy **chọn mã cho lỗi nội bộ cụ thể** phụ thuộc cấu hình/triển khai. **Không thể chỉ từ 502 kết luận “backend đã chết”** — có thể sai giao thức, TLS mismatch, lỗi kết nối hoặc phần mềm trung gian khác.

### 27.1. Các timeout khác nhau có thể tạo mã khác

Client timeout có thể hiện ra ở client mà **không hề có response HTTP status**. Trong khi proxy chủ động trả 504 là **một response HTTP** nó tạo. Vì vậy cần phân biệt:

~~~text
Client tự bỏ cuộc: không nhất thiết có HTTP 504.
Proxy chờ upstream quá hạn: có thể trả HTTP 504.
Backend trả 503: proxy có thể chuyển tiếp nguyên 503.
~~~

### 27.2. `Retry-After`

Một response như 429 hoặc 503 có thể đi kèm `Retry-After` để chỉ ra thời gian chờ gợi ý theo semantics HTTP. Client nên tôn trọng **ngân sách retry, deadline, idempotency và jitter**, không coi header ấy là đảm bảo chắc chắn request tiếp theo sẽ thành công.

### 27.3. Redirect loop

Nếu proxy không truyền đúng `X-Forwarded-Proto`/Forwarded theo chain tin cậy, backend có thể tưởng request đến bằng HTTP và liên tục redirect sang HTTPS, trong khi edge đã dùng HTTPS với client:

~~~text
Client HTTPS → Proxy TLS termination → Backend HTTP
Backend nhầm scheme → 301 HTTPS
Client HTTPS → Proxy ... lặp lại
~~~

Đây là lỗi cấu hình **nhận biết scheme ở ranh giới proxy**, không tự có nghĩa DNS sai. Sửa bằng chính sách forwarded headers từ proxy đáng tin, cấu hình external URL/canonical scheme ở ứng dụng và kiểm tra luồng redirect.

## 28. HTTP/1.1, HTTP/2, HTTP/3 và proxy

Mô hình HTTP ở tầng ứng dụng có nhiều phiên bản truyền tải khác nhau:

| Đặc tính | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Truyền tải phổ biến | TCP | TCP | QUIC trên UDP |
| Multiplexing stream trong một kết nối | Không theo mô hình tiêu chuẩn tương đương H2 | Có | Có |
| Biểu diễn header | Dòng văn bản | Framing nhị phân, nén header | Framing trên QUIC, nén header theo H3 |
| TLS trong triển khai web phổ biến | HTTPS qua TLS | HTTPS qua TLS | QUIC tích hợp TLS 1.3 |
| Head-of-line blocking ở transport khi mất gói | TCP stream bị ảnh hưởng | TCP ảnh hưởng các stream cùng kết nối | Các stream QUIC có thể tránh ảnh hưởng HOL liên stream ở tầng transport trong các trường hợp |

**Không nên suy rằng HTTP/3 luôn nhanh hơn HTTP/2 trong mọi mạng**. Hiệu quả phụ thuộc RTT, loss, kết nối tái sử dụng, middlebox, hỗ trợ hạ tầng và workload.

### 28.1. Proxy chuyển đổi phiên bản được không?

Một proxy có thể nhận client qua HTTP/2 hoặc HTTP/3, rồi kết nối tới upstream bằng HTTP/1.1 hoặc HTTP/2 tùy sản phẩm và cấu hình. Client và backend **không nhất thiết dùng cùng một phiên bản HTTP**, vì có **hai đoạn kết nối riêng**.

### 28.2. Multiplexing ảnh hưởng load balancing thế nào?

HTTP/2 có thể có nhiều request đồng thời trên **một kết nối client–proxy**. Một L4 balancer quyết định theo kết nối có thể giữ toàn bộ các stream ở cùng endpoint, trong khi L7 proxy có thể phân bổ request/stream tới các backend theo mô hình riêng.

Đánh giá “số kết nối cân bằng” vì thế đặc biệt dễ sai khi có **HTTP/2, gRPC hoặc WebSocket**.

### 28.3. Hop-by-hop và end-to-end headers

Một số HTTP headers áp dụng cho **một kết nối/hop**, không được chuyển tiếp bừa bãi giữa các proxy; những trường khác biểu diễn thông tin đầu cuối theo semantics HTTP. Intermediary phải tuân thủ quy tắc xử lý, đặc biệt khi chuyển đổi HTTP versions.

Nếu proxy giữ nguyên những header **chỉ dành cho một hop** và gửi sang hop khác, giao thức có thể lỗi, gây nhầm connection handling hoặc rủi ro bảo mật. Không dùng “copy mọi header” như một chiến lược proxy chung an toàn.

### 28.4. WebSocket và gRPC

- **WebSocket** thường cần xử lý đúng quá trình nâng cấp giao thức hoặc cơ chế hỗ trợ tương ứng, connection lifetime và idle timeout.
- **gRPC** phổ biến qua HTTP/2, có stream và các metadata/trailers đặc thù.

Một reverse proxy chỉ được kiểm tra bằng các GET ngắn có thể **không hoạt động tốt** cho stream dài nếu timeout, buffering, h2 support và draining không được cấu hình thích hợp.

## 29. Case study: trang thương mại điện tử nhiều người truy cập

Một hệ thống bán hàng cần:

- Trả hình ảnh và CSS/JS nhanh cho người dùng ở nhiều vùng địa lý.
- Hiển thị danh sách sản phẩm công khai, cập nhật theo đợt.
- Cho khách xem giỏ hàng cá nhân.
- Xác nhận tồn kho và thanh toán an toàn.
- Tiếp tục phục vụ phần lớn request khi một app instance gặp lỗi.
- Không để database quá tải khi có đợt khuyến mại.

### 29.1. Kiến trúc logic đề xuất

~~~text
                           +---------------+
Browser ------------------>| CDN / Edge    |
                           | static cache  |
                           +-------+-------+
                                   |
                                cache miss
                                   |
                                   v
                           +---------------+
                           | Reverse proxy |
                           | + WAF policy  |
                           | + routing     |
                           +-------+-------+
                                   |
                 +-----------------+------------------+
                 |                                    |
          /api/products                         /api/orders
                 |                                    |
         +-------v--------+                    +-------v-------+
         | Load balancer  |                    | API gateway / |
         +--+----------+--+                    | order route   |
            |          |                       +-------+-------+
            v          v                               |
        Catalog A   Catalog B                          v
            |          |                        Order service
            +-----+----+                               |
                  |                             transaction DB
             Data cache                        + idempotency key
                  |
               Catalog DB
~~~

Đây là **kiến trúc minh họa**, không phải yêu cầu phải dùng từng công nghệ hoặc số tầng proxy như sơ đồ. Trong hệ thống nhỏ, một reverse proxy có thể gộp routing/LB và ứng dụng có thể chỉ có một DB; trong hệ thống lớn, có thể có nhiều cụm và vùng dự phòng.

### 29.2. Policy cho từng loại endpoint

| Endpoint | Dữ liệu | Chính sách gợi ý | Tại sao |
|---|---|---|---|
| `/assets/app.<hash>.js` | File phiên bản công khai | Shared cache dài, URL bất biến | Giảm truy cập origin |
| `/images/product-42.webp` | Ảnh công khai có version | CDN cache theo URL/version | Gần người dùng |
| `/api/products/42` | Thông tin công khai | TTL ngắn/ETag nếu phù hợp | Cân bằng tươi và tốc độ |
| `/api/me/cart` | Giỏ hàng cá nhân | Không lưu ở shared cache; authz chặt | Ngăn lộ dữ liệu |
| `/api/orders` (POST) | Tạo đơn hàng | Không dùng response cache chia sẻ; idempotency | Tránh tạo trùng |
| `/api/checkout` | Thanh toán | Transaction/validation nguồn dữ liệu thật | Bất biến nghiệp vụ |
| `/health/ready` | Trạng thái phục vụ | Không cache theo cách che lỗi | LB phải thấy trạng thái hiện hành |

Đây là **ví dụ policy**, không phải một cấu hình sẵn có trên CDN. Header, cache key, route và quyền phải được thiết kế theo dữ liệu thật.

### 29.3. Đợt khuyến mại gây tăng tải

Giả sử request tới endpoint catalog tăng từ 300 lên 3.000 request/giây. Nếu cache có hit ratio 90% trong điều kiện đơn giản, chỉ khoảng 300 request/giây cần tới origin (không tính revalidation, coalescing và các yếu tố khác).

\[
R_{origin}\approx R_{total}(1-H)
=3000(1-0{,}9)=300.
\]

**Nhưng nếu key catalog đồng loạt hết TTL**, 3.000 request có thể cùng miss trong một khoảng ngắn và vẫn tạo đột biến origin. Cần kết hợp TTL jitter, revalidation có kiểm soát, single-flight hoặc stale policy thích hợp.

### 29.4. Giá trên trang và giá tại checkout

Giá hiển thị có thể chịu TTL ngắn. Nhưng khi **đặt hàng**, backend phải xác định **giá thực tế được áp dụng theo hợp đồng nghiệp vụ** và có thể yêu cầu người dùng xác nhận nếu giá thay đổi. Không dùng giá từ cache của browser như dữ liệu authoritative.

### 29.5. Một app catalog mất kết nối

Khi Catalog A không còn healthy:

1. Health subsystem phát hiện tình trạng.
2. LB loại A khỏi lựa chọn backend mới theo policy.
3. Các request đang thực thi ở A có thể fail hoặc hoàn thành.
4. B nhận phần lớn tải mới nếu đủ năng lực.
5. Nếu B quá tải, hệ thống phải dùng backpressure/rate limit hoặc mở rộng thêm instance, không chỉ retry vô hạn.

### 29.6. Database gián đoạn

Catalog cache có thể tiếp tục phục vụ một số **nội dung công khai stale được phép**. Tuy nhiên Order service không được báo **đặt hàng thành công** nếu transaction chưa commit hoặc trạng thái commit không được xác minh.

Đây là một minh họa của **degraded mode có giới hạn**: giữ hoạt động đọc ít rủi ro, nhưng không đánh đổi bất biến đặt hàng để lấy response 200 nhanh.

## 30. Điều tra sự cố: lần theo một request từ ngoài vào trong

Giả sử user báo:

> “Mở danh sách sản phẩm lúc nhanh lúc chậm; thỉnh thoảng nhận lỗi 504.”

Không đoán ngay “database chậm” chỉ vì thấy 504. Quy trình:

### 30.1. Phân biệt lỗi từ client và edge

Xác định:

- URL, method, thời gian, vùng mạng.
- Có **HTTP response 504** thực sự không, hay client tự timeout?
- Cache status: HIT, MISS, BYPASS, STALE, REVALIDATED?
- Request ID/trace ID, endpoint/edge được chọn.

### 30.2. Tìm đoạn chậm

~~~text
Client → Edge           20 ms
Edge → Gateway           5 ms
Gateway → Catalog App   40 ms
App → DB              1120 ms
Response                 ... 
~~~

Nếu trace đáng tin cho thấy DB mất 1120 ms, tập trung vào truy vấn và connection pool. Nếu request **HIT ở edge** mà vẫn chậm, xem **edge/client network, TLS, compression hoặc queue ở edge**, không mặc định DB được gọi.

### 30.3. Kiểm tra LB và health

- Có backend nào **unhealthy/flapping**?
- Trọng số có hợp với năng lực không?
- Có **hot backend** vì sticky session/long connection?
- Có retry storm làm RPS upstream tăng vượt RPS client?
- Pool kết nối tới DB hoặc upstream đã đầy?

### 30.4. Kiểm tra cache

- Hit ratio giảm khi deploy không?
- Có thay đổi cache key hoặc `Vary` khiến cache phân mảnh?
- Có đồng loạt purge/TTL hết?
- Có request `Authorization` đang bị bypass cache đúng policy không?
- Có negative cache gây 404 lâu sau khi nội dung được tạo?

### 30.5. Kiểm tra nguồn dữ liệu và quyền

- DB có chậm, deadlock, connection exhaustion hoặc disk I/O cao?
- Có request lớn do query thiếu index?
- Có thay đổi security group/firewall khiến upstream không thể kết nối?
- TLS giữa proxy và backend có lỗi chứng chỉ/hết hạn?

### 30.6. Kiểm tra hiệu lực sau sửa

Đừng chỉ thấy một request thành công. Xem:

1. Error rate trở về mức chấp nhận.
2. P95/p99 latency giảm.
3. Retry/queue depth không tăng.
4. Origin traffic không vượt năng lực.
5. Cache correctness và bảo mật không bị làm yếu.

Nếu tạm thời mở cache cho dữ liệu cá nhân để “cải thiện latency”, hệ thống có thể nhanh hơn nhưng **sai nghiêm trọng**. Khắc phục hiệu năng phải giữ bất biến bảo mật và nghiệp vụ.

## 31. Một kế hoạch thiết kế proxy/cache/LB theo từng bước

**Bước 1 — Xác định người dùng và SLA/SLO.** Đặt mục tiêu latency, availability, throughput và freshness theo từng endpoint. Không thiết kế một policy chung cho mọi request.

**Bước 2 — Phân loại dữ liệu.** Public static, public dynamic, private authenticated, transactional writes, stream dài. Ghi rõ **dữ liệu nào có thể stale bao lâu**.

**Bước 3 — Xác định ranh giới TLS/tin cậy.** TLS termination ở đâu? Có re-encryption/mTLS? Backend chỉ nhận lưu lượng từ proxy tin cậy không?

**Bước 4 — Xác định điểm routing.** Host/path nào tới backend nào, và cách canonicalize URL. Cần kiểm soát `Host` và forwarded headers.

**Bước 5 — Chọn L4 hay L7 theo yêu cầu.** Có cần định tuyến HTTP path, auth/rate limit, cache hay chỉ cần chuyển tiếp kết nối?

**Bước 6 — Chọn thuật toán cân bằng.** RPS/connection/CPU khác nhau thế nào? Các backend có khác sức không? Có state cục bộ cần affinity không?

**Bước 7 — Thiết kế health và draining.** Readiness phản ánh khả năng phục vụ; có ngưỡng chống flapping; graceful shutdown xử lý request/stream đang chạy.

**Bước 8 — Phân biệt timeout và retry.** Có deadline end-to-end; retry hạn chế theo request semantics; backoff+jitter; tránh retry đồng thời ở mọi tầng.

**Bước 9 — Thiết kế cache key và freshness.** Key gồm yếu tố ảnh hưởng representation/quyền; `Cache-Control`, `ETag`, `Vary`, TTL được đặt theo loại dữ liệu.

**Bước 10 — Quy định invalidation.** TTL, purge, versioned URL, event-driven updates; kiểm tra cache stampede và bản cũ bị ghi lại sau invalidate.

**Bước 11 — Bảo vệ dữ liệu riêng.** Shared cache không được làm lộ response của user khác; origin vẫn thực thi authorization; chỉ tin header từ proxy đúng chain.

**Bước 12 — Quan sát ở mọi hop.** Metrics, request ID, tracing, cache status, backend health, upstream latency, error codes; không ghi secret vào log.

**Bước 13 — Kiểm thử tình huống lỗi.** Một backend mất, DB chậm, cache lạnh, edge purge hàng loạt, rolling deploy, TLS lỗi, client timeout và retry trùng.

**Bước 14 — Đo lường rồi tinh chỉnh.** Benchmark RPS/latency theo hit/miss và payload; theo dõi chi phí và quyền truy cập, không tối ưu một metric mà bỏ qua các bất biến.

### 31.1. Bảng quyết định nhanh

| Nhu cầu | Giải pháp có thể phù hợp | Hạn chế cần kiểm chứng |
|---|---|---|
| Dùng một hostname cho nhiều backend | Reverse proxy/LB | Health, routing, TLS, retry |
| Chia theo path HTTP | L7 proxy/gateway | Cần xem được HTTP |
| Chuyển tiếp TCP không đọc app protocol | L4 load balancer | Không thể route theo path HTTP thông thường |
| Ảnh/CSS/JS công khai toàn cầu | CDN + immutable URL | TTL/purge và content version |
| API GET công khai thay đổi chậm | HTTP cache + ETag/TTL | Vary, dữ liệu stale |
| Dữ liệu phiên cá nhân | Tránh shared cache hoặc thiết kế cô lập được chứng minh | Authentication, key, policy |
| Bảo vệ backend khỏi burst | Bounded queues/rate limit/load shed | Từ chối có ý nghĩa, bảo vệ user |
| Một backend hay lỗi | Health/failover/circuit breaker | In-flight requests, retry safety |
| Client cần ít request duplicate | Idempotency key/transaction | Phạm vi commit và dedup |
| Thêm service mới trong cụm | Service discovery + routing | Config/control plane consistency |

## 32. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai | Cách nghĩ đúng |
|---|---|---|
| “Proxy và load balancer là một.” | Proxy có thể chỉ chuyển tiếp; LB là chức năng phân tải | Phân biệt vai trò và chức năng |
| “Forward proxy là reverse proxy đặt ngược mũi tên.” | Chúng đại diện các phía khác nhau | Hỏi proxy phục vụ client hay server |
| “Có proxy là client ẩn danh.” | Proxy/log/header/DNS còn có thể lộ danh tính | Phải xác định mô hình riêng tư |
| “CONNECT luôn giải mã HTTPS.” | CONNECT có thể chỉ tạo tunnel | Xem TLS endpoint |
| “NAT là HTTP proxy.” | NAT làm việc ở gói/địa chỉ, proxy có thể hiểu giao thức | Phân biệt tầng xử lý |
| “L4 có thể route theo path HTTP đã mã hóa.” | Path nằm trong HTTP được TLS bảo vệ | L7 cần xem HTTP hoặc cơ chế khác |
| “TLS tới edge là TLS tới app.” | Edge có thể giải mã, rồi dùng HTTP nội bộ | Xác định hop và trust boundary |
| “Round-robin chia đều CPU.” | Request tốn chi phí khác nhau | Đo RPS/CPU/latency và chọn thuật toán |
| “Least connections luôn công bằng với HTTP/2.” | Một connection có nhiều stream | Xét active requests |
| “Hashing giữ mọi user cố định khi scale.” | Thêm/bớt node có thể remap | Có plan handoff/sticky state |
| “Health check `200` nghĩa dịch vụ chắc chắn đúng.” | Endpoint kiểm tra có thể quá nông | Readiness phản ánh khả năng phục vụ |
| “Unhealthy backend không thể còn in-flight request.” | Detection và draining có trễ | Xét request đang chạy |
| “Retry mọi POST là an toàn.” | Có thể tạo side effect trùng | Idempotency/transaction |
| “Nhiều tầng retry làm hệ luôn khỏe hơn.” | Retry storm làm tăng tải | Retry budget và deadline |
| “Cache hit tức là dữ liệu chính xác.” | Key/TTL/authorization có thể sai | Correctness trước hit ratio |
| “`no-cache` nghĩa là không lưu.” | Nó thường yêu cầu revalidate | `no-store` mới chỉ việc không lưu |
| “`max-age` buộc cache phải giữ entry.” | Cache có thể evict sớm | TTL là freshness, không phải retention |
| “Mọi API GET đều nên shared-cache.” | GET có thể chứa dữ liệu riêng | Phân loại dữ liệu trước |
| “`Vary` làm authorization tự an toàn.” | Vary chỉ là một phần key/selection | Bảo vệ quyền và policy riêng |
| “Dùng cookie là cache chắc chắn tắt.” | Cache policy/provider có thể khác | Xem header và cấu hình thực |
| “CDN lưu mọi response giống nhau.” | Cấu hình, key, status, headers khác nhau | Kiểm tra cache status |
| “304 là lỗi không tìm thấy file.” | 304 là revalidation thành công theo điều kiện | Phân biệt 304 và 404 |
| “ETag luôn là hash SHA-256.” | Server tự tạo validator theo ngữ nghĩa | Dựa vào protocol, không suy implementation |
| “TTL dài làm origin không thể đổi dữ liệu.” | Origin vẫn có thể đổi | Chấp nhận stale theo policy |
| “Purge CDN chắc chắn có hiệu lực mọi nơi tức thì.” | Propagation và POP có thể khác | Kiểm chứng ràng buộc provider |
| “Cache-aside invalidate là không còn race.” | Reader cũ có thể set lại giá trị stale | Version/fencing hoặc protocol đúng |
| “Cache stampede chỉ xảy ra khi cache bị lỗi.” | Hot key hết TTL cũng đủ | Single-flight/jitter/stale policy |
| “Có CDN thì database không bao giờ quá tải.” | Cache miss/ghi động vẫn gọi DB | Đo origin traffic |
| “Chỉ cần đọc XFF đầu tiên là biết IP thật.” | Client có thể giả mạo header | Cấu hình trusted proxies |
| “WAF thay được kiểm tra quyền nghiệp vụ.” | WAF không biết toàn bộ ownership của dữ liệu | Authorization tại backend |
| “502 luôn là backend chết.” | Có thể lỗi giao thức/TLS/upstream response | Phân tích hop và log |
| “504 nghĩa client đã timeout.” | Proxy có thể tự tạo 504 | Tách client deadline và upstream timeout |
| “HTTP/3 nhanh hơn mọi kết nối HTTP/2.” | Tùy mạng và triển khai | Đo theo workload |
| “Một TCP connection luôn có một HTTP request.” | Keep-alive/H2 multiplexing | Đếm request riêng |
| “Log origin ghi được mọi request của website.” | Cache HIT có thể không tới origin | Quan sát edge và origin |
| “Proxy copy mọi header là an toàn.” | Có hop-by-hop fields và header không tin cậy | Tuân thủ HTTP framing/trust |
| “Cấu hình LB tốt đồng nghĩa hết lỗi giao dịch.” | DB/queue/authorization còn là nút thắt | Kiểm chứng xuyên tầng |

## 33. Bài tập vận dụng

Hãy giải trước khi đọc đáp án. Các tình huống và con số được xem là **giả định của bài**, không phải số đo của hệ thống thật. Khi hỏi về RFC/HTTP, trả lời theo **ngữ nghĩa giao thức tổng quát** và chú ý các ngoại lệ/chính sách đã được nêu.

**Bài 1 — Phân biệt proxy.** Công ty cấu hình laptop nhân viên truy cập nhiều website thông qua một điểm thoát chung. Đó thường là forward hay reverse proxy? Nếu một website đặt proxy trước ba ứng dụng của mình thì đó là loại gì?

**Bài 2 — Các lớp trung gian.** Kể tên bốn thành phần có thể xuất hiện trên đường từ browser tới database và nêu nhiệm vụ chính của từng thành phần.

**Bài 3 — CONNECT.** Một client yêu cầu `CONNECT api.example.test:443` qua forward proxy. Proxy có mặc định giải mã toàn bộ HTTP bên trong HTTPS tunnel không?

**Bài 4 — Proxy hay NAT.** NAT và HTTP proxy khác nhau chủ yếu ở tầng thông tin nào mà chúng xử lý? Chúng có thể cùng xuất hiện không?

**Bài 5 — Reverse proxy và origin.** Client chỉ biết `api.example.test`. Nếu proxy chọn App B, client có cần biết IP riêng của App B không? Vì sao?

**Bài 6 — L4/L7.** Dịch vụ muốn định tuyến `/images/*` tới image service và `/api/*` tới API service theo path HTTP. Nên dùng loại cân bằng tải hiểu lớp nào, trong giả định request được xem dưới dạng HTTP đã giải mã?

**Bài 7 — TLS.** Edge nhận TLS từ client rồi chuyển HTTP thuần tới app trong mạng riêng. Có thể khẳng định dữ liệu vẫn được mã hóa bằng TLS ở đoạn edge–app không? Nêu một thay đổi nếu bắt buộc mã hóa đoạn này.

**Bài 8 — Kết nối và request.** Một client dùng HTTP/2 có một connection chứa 800 request, trong khi 9 client khác mỗi client có một connection chứa 1 request. L4 chia đều **5 connection** cho hai backend có chứng minh chia đều số request không?

**Bài 9 — Round-robin.** Backend A, B, C đều healthy, mỗi request chọn backend tiếp theo. Với 8 request bắt đầu từ A, thứ tự backend nào được chọn?

**Bài 10 — Weighted round-robin.** A có weight 3 và B weight 1. Trong mô hình tỷ lệ lý tưởng gồm 40 request, A và B dự kiến nhận bao nhiêu request?

**Bài 11 — Least connections.** A có 8 active connections, B có 3, C có 5; đều healthy. Least-connections đơn giản chọn ai? Vì sao cách này có thể chưa tối ưu với stream dài?

**Bài 12 — Weighted least connections.** A: 12 connections, weight 4; B: 8, weight 2; C: 5, weight 1. Nếu điểm số là `connections / weight`, ai có điểm thấp nhất?

**Bài 13 — Hashing.** Vì sao `hash(key) % N` có thể làm nhiều khóa đổi backend khi tăng N? Consistent hashing cải thiện điều gì và không tự cung cấp điều gì?

**Bài 14 — Sticky session.** User U luôn được gửi đến App B vì session trong RAM ở B. Khi B hỏng, chuyện gì có thể xảy ra? Nêu một thiết kế giảm phụ thuộc vào sticky session.

**Bài 15 — Health check.** Một endpoint `/health` luôn trả 200 dù kết nối DB bắt buộc đã hỏng. Load balancer có đủ thông tin để kết luận instance ready xử lý đặt hàng không?

**Bài 16 — Draining.** Khi deploy phiên bản mới, vì sao cần ngừng nhận request mới trên instance cũ nhưng cho request đang chạy một khoảng thời gian hoàn tất? WebSocket làm việc này phức tạp ra sao?

**Bài 17 — Retry an toàn.** `POST /charge` đã trừ tiền thành công nhưng response bị mất. Gateway retry tự động request đó mà không có idempotency key có thể gây hậu quả gì?

**Bài 18 — Retry khuếch đại.** Client, gateway và service client mỗi tầng có thể thử tối đa 3 lần. Trong tình huống xấu mỗi lượt kích hoạt đủ lượt ở tầng dưới, số upstream attempts tối đa theo phép nhân là bao nhiêu?

**Bài 19 — Deadline.** Tổng ngân sách của caller là 2 giây. Sau lần thử đầu đã dùng 1,6 giây, có nên cho retry tiếp theo một timeout độc lập 2 giây mà vẫn coi là giữ deadline tổng không?

**Bài 20 — Circuit breaker.** Khi upstream liên tục lỗi, circuit breaker chuyển sang OPEN. Hệ thống có phải vẫn gửi mọi request tới upstream rồi chờ timeout không? State HALF-OPEN nhằm làm gì?

**Bài 21 — Rate limit.** Một key được phép 100 request/phút. Đó là biện pháp chia backend hay giới hạn tốc độ client? Tại sao đặt giới hạn riêng tại 10 proxy có thể khác giới hạn toàn hệ?

**Bài 22 — Phân loại cache.** Hãy phân biệt browser cache, CDN/shared HTTP cache và data cache ứng dụng theo vị trí, dạng dữ liệu lưu và rủi ro chính.

**Bài 23 — no-cache/no-store.** `Cache-Control: no-cache` có nghĩa response không được lưu ở cache trong mọi trường hợp không? Nếu muốn chỉ thị không lưu thì dùng chỉ dẫn nào?

**Bài 24 — max-age/s-maxage.** Với `Cache-Control: public, max-age=60, s-maxage=300`, shared HTTP cache được chỉ dẫn độ tươi khác private cache như thế nào?

**Bài 25 — ETag.** Browser có bản `ETag: "v5"`. Sau khi hết fresh, browser gửi header điều kiện nào để hỏi origin có thay đổi không? Nếu không đổi, server có thể trả mã gì?

**Bài 26 — 304.** Vì sao `304 Not Modified` không phải kết quả tương đương `404 Not Found`? Cache có thể dùng gì khi nhận 304 hợp lệ?

**Bài 27 — Vary.** Origin trả bản gzip nếu client hỗ trợ, bản chưa nén nếu không. Vì sao cần `Vary: Accept-Encoding` trong hệ cache HTTP?

**Bài 28 — Cache key sai.** `/prices/42?currency=VND` và `/prices/42?currency=USD` trả nội dung khác nhưng CDN bỏ `currency` khỏi cache key. Lỗi gì có thể xảy ra?

**Bài 29 — Dữ liệu riêng.** `GET /me/profile` trả profile của người đã đăng nhập. Một shared cache dùng key chỉ là `/me/profile`. Mối nguy chính là gì và nên thiết kế policy ra sao?

**Bài 30 — TTL.** TTL là 120 giây, tuổi entry 45 giây trong mô hình đơn giản. Còn bao nhiêu giây được xem fresh? Nếu entry bị evict sau 20 giây, TTL có ngăn việc evict không?

**Bài 31 — Cache hit ratio.** Trong 12.000 request, có 9.000 hit và 3.000 miss. Hit ratio theo request là bao nhiêu?

**Bài 32 — Cache latency.** Hit ratio 75%, hit mất 8 ms, miss mất 168 ms. Theo mô hình trung bình đơn giản, latency kỳ vọng bằng bao nhiêu?

**Bài 33 — Origin RPS.** Tổng request tới CDN 5.000 RPS, hit ratio theo request 92%, mọi miss sinh đúng một origin request trong giả định bài. Origin nhận bao nhiêu RPS?

**Bài 34 — Cache stampede.** Một hot key hết TTL và 500 request cùng miss. Nêu ba kỹ thuật để giảm lượt truy cập origin đồng loạt, cùng một giới hạn của mỗi kỹ thuật.

**Bài 35 — Cache-aside race.** Reader miss và đọc DB giá trị cũ; writer cập nhật DB và xóa cache; reader set lại cache giá trị cũ. Tại sao invalidate đơn lẻ không đủ? Nêu một hướng giảm lỗi.

**Bài 36 — Versioned assets.** Vì sao URL `app.7ac491.js` với nội dung không thay đổi thích hợp với cache dài hơn URL `app.js` bị ghi đè sau mỗi lần deploy?

**Bài 37 — Cache poisoning.** Nếu response thay đổi theo header `X-Variant` nhưng cache key không phân biệt biến thể, tại sao một client có thể ảnh hưởng nội dung phục vụ client khác?

**Bài 38 — Trusted proxy.** Một client trực tiếp có thể gửi `X-Forwarded-For`. Tại sao backend không được mặc định giá trị đầu tiên trong header là IP đã được xác minh của client?

**Bài 39 — Proxy có WAF.** Một request có cú pháp đúng nhưng user A cố đọc order chỉ thuộc user B. WAF có chắc chắn thay backend kiểm tra authorization được không?

**Bài 40 — Các mã lỗi.** Phân biệt khái quát `502`, `503`, `504`; vì sao chỉ nhìn status chưa đủ để biết lỗi phát sinh ở backend hay intermediary nào?

**Bài 41 — Redirect loop.** Edge nhận HTTPS và dùng HTTP nội bộ tới app; app không biết scheme bên ngoài nên liên tục redirect sang HTTPS. Có thể sửa bằng cách làm rõ thông tin gì giữa proxy và app?

**Bài 42 — CDN cache HIT.** Một request được edge trả từ cache và origin không thấy request. Điều này có nghĩa origin log đang thiếu yêu cầu do lỗi ghi log không? Nên quan sát tại đâu?

**Bài 43 — HTTP/2.** HTTP/2 có thể phục vụ nhiều stream trên một TCP connection. Vì sao nhìn số connection không còn phản ánh chính xác số HTTP request đang xử lý?

**Bài 44 — Cache dữ liệu thiếu key.** Application cache lưu giá sản phẩm theo `product_id` nhưng giá phụ thuộc thêm `region` và `customer_tier`. Cần thay đổi thiết kế key/policy như thế nào?

**Bài 45 — Thiết kế tổng hợp.** Một API bán hàng có nhiều backend, catalog công khai, giỏ hàng cá nhân, API thanh toán và đợt sale 10 lần tải bình thường. Hãy đề xuất kiến trúc dùng **reverse proxy, load balancing, cache/CDN, health/draining, retry, backpressure và tracing**. Nêu ít nhất ba rủi ro vẫn phải xử lý ở ứng dụng/DB.

## 34. Đáp án và giải thích

### 34.1. Proxy và cân bằng tải (Bài 1–21)

1. Công ty đứng về phía nhiều **client**, dùng **forward proxy** để kiểm soát truy cập ra ngoài. Website đứng trước ba app của mình dùng **reverse proxy**; nó có thể kiêm cân bằng tải nhưng proxy không mặc định là LB.
2. Ví dụ **CDN** lưu nội dung công khai gần client; **reverse proxy** nhận HTTPS và route; **load balancer** chọn app instance; **application server** xử lý nghiệp vụ; **data cache** giảm DB reads; **database** lưu/cập nhật dữ liệu có thẩm quyền. Chỉ cần nêu bốn nhưng phải phân biệt trách nhiệm.
3. **Không.** `CONNECT` có thể tạo tunnel để client thiết lập TLS với đích và proxy chuyển byte mã hóa. Proxy chỉ đọc plaintext bên trong nếu kiến trúc thực sự cho phép/chủ động giải mã theo mô hình tin cậy khác; nó vẫn có thể thấy metadata về tunnel.
4. **NAT** chủ yếu biến đổi thông tin địa chỉ/cổng ở các lớp mạng/truyền tải theo chính sách, trong khi **HTTP proxy** có thể hiểu và xử lý request/response ở tầng ứng dụng. Một gateway có thể vừa NAT vừa chạy proxy; chúng không đồng nghĩa.
5. **Không cần.** Reverse proxy là endpoint public nhận request, biết nhóm backend và tạo/duy trì kết nối tới App B. Client vẫn giao tiếp qua endpoint công khai; backend IP có thể riêng tư, thay đổi khi scale.
6. Cần **L7/application-aware routing**, vì phải kiểm tra **path HTTP**. Với HTTPS, proxy cần xem HTTP đã giải mã hoặc được cung cấp thông tin tương đương một cách đáng tin; L4 forwarding thuần không biết path.
7. **Không.** TLS client–edge đã kết thúc tại edge; đoạn edge–app là HTTP thuần trong giả định. Có thể dùng **TLS/mTLS ở hop edge–app** để bảo vệ đoạn sau, với chứng chỉ, trust boundary và cấu hình phù hợp.
8. **Không.** Một kết nối chứa **800 request**; nếu backend A được gán kết nối đó, A có thể nhận lượng request vượt xa backend B dù cả hai có **5 kết nối**. Phải xét active requests/streams và chi phí thực tế.
9. Thứ tự là **A, B, C, A, B, C, A, B**. Đây là round-robin theo mỗi request, giả định cả ba healthy và không có yếu tố trọng số.
10. Tỷ lệ weight \(3:1\). Với 40 lượt trong mô hình tỷ lệ lý tưởng, A nhận **30 request**, B nhận **10 request**. Lịch cụ thể có thể khác theo thuật toán weighted RR.
11. Chọn **B** vì có **3 active connections**, nhỏ nhất. Connection dài hoặc HTTP/2 có thể chứa nhiều request/stream, nên số connection không nhất thiết phản ánh CPU hoặc request load.
12. Điểm A \(12/4=3\), B \(8/2=4\), C \(5/1=5\). **A** có điểm thấp nhất trong mô hình weighted least-connections đã quy định.
13. Khi đổi \(N\), phép modulo làm **nhiều giá trị hash đổi phần dư**, nên nhiều khóa được định tuyến sang backend khác. Consistent hashing có thể **giảm số khóa remap** khi thay đổi thành viên; nó không tự copy state, bảo đảm affinity tuyệt đối hoặc phục hồi dữ liệu node hỏng.
14. Session trong RAM tại **B** có thể không truy cập được sau failover, dẫn tới mất trạng thái hoặc buộc đăng nhập lại. Có thể dùng **session store dùng chung** hoặc một thiết kế stateless thích hợp (vẫn phải bảo vệ token và trạng thái cần thu hồi), để request có thể đến nhiều backend.
15. **Không.** Endpoint chỉ kiểm tra “process còn chạy” có thể là **liveness** chứ chưa phải readiness. Nếu DB bắt buộc cho đặt hàng đã lỗi, phải xét liệu instance **thực sự có thể phục vụ** loại request ấy, thiết kế health/độ suy giảm theo policy.
16. **Draining** ngừng nhận công việc mới nhưng cho in-flight requests có thời gian hoàn tất, giảm lỗi khi rolling update. WebSocket/stream dài có thể không kết thúc sớm nên cần **deadline, thông báo đóng/reconnect và graceful shutdown** phù hợp.
17. Có thể **thu tiền hai lần**, vì request đầu đã commit nhưng response bị mất; retry được xem là lệnh mới nếu không có idempotency/transaction. Cần **idempotency key, kết quả được lưu và xử lý retry theo trạng thái commit**.
18. Trong mô hình khuếch đại xấu: \(3\times3\times3=\boxed{27}\) upstream attempts cho một yêu cầu logic. Chính sách thực có thể giới hạn số attempts, deadline và điều kiện retry nên không phải mọi request tạo 27 lần.
19. **Không.** Ngân sách tổng còn khoảng **0,4 giây** nếu đã dùng 1,6 giây từ deadline 2 giây, chưa kể overhead. Retry phải nhận **deadline còn lại** hoặc bị từ chối nếu không đủ thời gian; cấp lại 2 giây sẽ phá mục tiêu end-to-end.
20. Khi OPEN, breaker có thể **từ chối nhanh hoặc dùng fallback được cho phép**, không tiếp tục chờ mọi upstream timeout. **HALF-OPEN** cho một số request thử nghiệm để xác định upstream đã phục hồi đủ để đóng breaker chưa.
21. Đây là **rate limiting theo client/key**, khác phân phối request tới backend. Nếu 10 proxy mỗi nơi áp 100/phút mà không chia sẻ counter, một key có thể được phép **nhiều hơn 100/phút trên toàn hệ**, tùy cách định tuyến; cần thống nhất phạm vi/quy tắc đếm.

### 34.2. HTTP cache, CDN và độ tươi (Bài 22–37)

22. **Browser cache** lưu bản HTTP cho client theo policy; **CDN/shared HTTP cache** có thể phục vụ nhiều client nên phải rất chú ý chia sẻ dữ liệu và `Vary`; **data cache ứng dụng** giữ object/query result theo khóa nghiệp vụ và logic invalidation riêng, không tự hiểu HTTP cache semantics.
23. **Không.** `no-cache` thường cho phép lưu nhưng yêu cầu **revalidate trước khi dùng** theo semantics HTTP. Chỉ dẫn **`no-store`** yêu cầu cache tuân thủ **không lưu** theo phạm vi quy định.
24. Private cache có thể dùng `max-age=60`; shared cache được chỉ dẫn **`s-maxage=300`** cho độ tươi và semantics ưu tiên phù hợp. Các chính sách và điều kiện khác vẫn có thể hạn chế lưu hoặc dùng response.
25. Browser gửi **`If-None-Match: "v5"`**. Nếu validator vẫn phù hợp, origin có thể trả **`304 Not Modified`**, cho phép tái sử dụng body đã lưu cùng metadata được cập nhật.
26. `304` là kết quả **xác thực lại representation chưa thay đổi** khi có conditional request; `404` nghĩa là không tìm thấy tài nguyên theo semantics. Với 304 hợp lệ, cache có thể dùng **body đã lưu** và cập nhật thông tin đáp ứng theo quy tắc HTTP.
27. `Vary: Accept-Encoding` yêu cầu cache phân biệt representation theo **request header Accept-Encoding** để không trả bản gzip cho client không hỗ trợ cách mã hóa ấy hoặc trả nhầm variant.
28. CDN có thể trả **giá VND cho người hỏi USD** hoặc ngược lại vì **hai representation khác nhau va chạm trong cache key**. Key cần giữ thành phần currency hoặc một chính sách khác được chứng minh tương đương.
29. Nguy cơ là **user B nhận profile của user A**, vi phạm bí mật và quyền. Nên **không lưu response riêng vào shared cache** (ví dụ `Cache-Control: private` hoặc `no-store` tùy nhu cầu), bảo vệ Authorization/Cookie và luôn kiểm tra quyền ở backend. Không chỉ thêm Vary rồi coi là xong.
30. Còn \(120-45=\boxed{75}\) giây trong mô hình đơn giản. **Không**, entry có thể bị evict trước TTL vì memory pressure hoặc chính sách; TTL giới hạn độ tươi, không bắt buộc cache giữ entry.
31. \(\frac{9000}{12000}=0{,}75=\boxed{75\%}\) hit ratio theo số request.
32. \(0{,}75\times8+0{,}25\times168=6+42=\boxed{48\text{ ms}}\) theo mô hình trung bình đơn giản, bỏ qua thay đổi tải và cache overhead khác.
33. Miss ratio \(1-0{,}92=0{,}08\); origin nhận \(5000\times0{,}08=\boxed{400\text{ RPS}}\) theo giả định **mỗi miss tạo đúng một origin request**.
34. Có thể dùng **single-flight/coalescing** (giới hạn: loader lỗi khiến nhiều waiter cùng chờ/lỗi), **stale-while-revalidate** (giới hạn: response stale, không hợp cho dữ liệu cần tươi tuyệt đối), **TTL jitter** (giới hạn: không giải quyết stampede trên một hot key đơn lẻ). Có thể thêm prewarming nhưng nó cũng phải kiểm soát tải.
35. Reader có thể **đọc phiên bản cũ trước khi writer cập nhật**, rồi set lại sau khi writer invalidate, làm cache chứa dữ liệu cũ. Hướng xử lý: **versioned cache keys**, CAS theo version, invalidation có thứ tự hoặc một giao thức update/read được bảo vệ tại điểm commit; TTL chỉ giới hạn một phần thời gian stale.
36. URL chứa fingerprint có thể dùng chính sách **URL bất biến**: mỗi lần nội dung đổi tạo URL mới, nên bản cache cũ vẫn đúng với tên cũ. URL `app.js` bị ghi đè làm cùng key có hai nội dung theo thời gian; cần TTL/revalidation/invalidation thận trọng.
37. Nếu response phụ thuộc `X-Variant` nhưng cache key không phản ánh biến thể, một client có thể làm cache lưu **response dành cho variant của mình**, rồi client khác nhận nhầm variant đó. Cần kiểm soát input, **key/`Vary` phù hợp** và policy chỉ cache nội dung được phép chia sẻ.

### 34.3. Bảo mật, chẩn đoán và kiến trúc (Bài 38–45)

38. Header đó có thể được **client tự cung cấp**, nên không phải chứng cứ IP thật. Backend chỉ nên tin metadata được **proxy đáng tin cậy** chuẩn hóa qua một trust chain được cấu hình, chứ không đơn giản lấy địa chỉ đầu.
39. **Không.** WAF có thể lọc dạng request, nhưng một request đúng cú pháp vẫn có thể vi phạm **quyền sở hữu tài nguyên**. Backend cần kiểm tra user A có quyền với order được yêu cầu không.
40. **502 Bad Gateway** thường liên quan proxy/gateway nhận phản hồi upstream không hợp lệ hoặc lỗi tương đương; **503 Service Unavailable** thường báo dịch vụ tạm không sẵn sàng/quá tải; **504 Gateway Timeout** thường báo gateway không nhận phản hồi upstream kịp hạn. **Một status không xác định duy nhất hop gây lỗi**; cần log, trace và health metrics.
41. Cần đưa **scheme bên ngoài** tới ứng dụng một cách đáng tin, ví dụ thông qua `Forwarded` hoặc `X-Forwarded-Proto` do proxy tin cậy thiết lập, và cấu hình canonical external URL. Backend không được tin header scheme do bất kỳ client tự gửi.
42. **Không nhất thiết là lỗi log.** Cache HIT có thể **không gửi request tới origin**, nên origin log không thấy là đúng. Muốn quan sát tổng request cần **edge/CDN metrics và logs**, kết hợp origin logs theo phạm vi.
43. Một TCP connection HTTP/2 có thể chứa **nhiều stream**, mỗi stream có request riêng và lịch xử lý độc lập. Do đó “một connection” không nghĩa “một request đang hoạt động”; thuật toán LB/metric phải xét active stream/request hoặc workload thích hợp.
44. Key chỉ `product_id` sẽ va chạm giữa các region và tier. Cần phân biệt các yếu tố như **`product_id + region + customer_tier`**, cùng version/authorization nếu ảnh hưởng nội dung; hoặc **bypass shared caching** với dữ liệu không thể phân loại an toàn. Cân nhắc tránh lộ quyền/tier giữa user.
45. Một phương án:

    - **CDN** phục vụ asset có URL fingerprint và catalog công khai có TTL/ETag thích hợp, phân biệt biến thể bằng cache key/`Vary`.
    - **Reverse proxy L7** chấm dứt TLS, kiểm soát host/header tin cậy, route theo path và áp WAF/rate limit phù hợp.
    - **Load balancer** phân request tới nhiều stateless backend bằng thuật toán theo năng lực, dùng readiness, draining khi rolling deploy.
    - **Giỏ hàng cá nhân và thanh toán** không dùng shared cache sai quyền; authn/authz được thực thi ở backend, transaction xác nhận giá/tồn kho hiện hành.
    - **Retry** chỉ cho request được phép/idempotent, có deadline, budget, backoff và idempotency key cho tạo đơn/thanh toán.
    - **Backpressure** bằng bounded queues, pool limits và load shedding khi hết năng lực, tránh retry storm.
    - **Observability** từ edge tới origin: request ID, trace, p95/p99, cache HIT/MISS, retries, health và DB latency.
    - **Rủi ro còn lại** gồm: lost update/overselling nếu DB transaction sai; thanh toán trùng khi ack mất; cache key sai làm lộ dữ liệu; ứng dụng tin nhầm forwarded headers; DB là single point of failure; race cache invalidation; tính nhất quán khi nhiều region.

## 35. Checklist tự đánh giá

- [ ] Tôi mô tả được đường đi client → DNS/edge/proxy → backend → response.
- [ ] Tôi biết một kết nối có thể chứa nhiều HTTP request/stream.
- [ ] Tôi phân biệt **forward proxy** và **reverse proxy** theo phía mà chúng đại diện.
- [ ] Tôi giải thích được `CONNECT` là gì và khi nào HTTPS tunnel không bị proxy giải mã.
- [ ] Tôi không đồng nhất **proxy, VPN và NAT**.
- [ ] Tôi biết reverse proxy có thể route, terminate TLS, cache và phân tải.
- [ ] Tôi phân biệt **API gateway, WAF, CDN, ingress và service mesh** theo trách nhiệm.
- [ ] Tôi phân biệt **L4** với **L7**, đặc biệt khi cần route theo HTTP path.
- [ ] Tôi giải thích được **TLS termination, re-encryption, TLS pass-through**.
- [ ] Tôi biết round-robin, weighted round-robin và least-connections chọn backend thế nào.
- [ ] Tôi hiểu giới hạn của thuật toán chọn theo số connection khi dùng HTTP/2.
- [ ] Tôi biết consistent hashing giảm remapping chứ không tự chuyển state.
- [ ] Tôi hiểu **session affinity** và rủi ro lưu session trong RAM backend.
- [ ] Tôi phân biệt **liveness/readiness/startup checks** về mục tiêu.
- [ ] Tôi biết **health checks** có thể gây flapping hoặc loại toàn bộ backend nếu thiết kế sai.
- [ ] Tôi giải thích được **draining/graceful shutdown** khi rolling deploy.
- [ ] Tôi phân biệt **connect/read/idle timeout** với deadline end-to-end.
- [ ] Tôi hiểu vì sao **retry một POST có side effect** cần idempotency hoặc giao thức riêng.
- [ ] Tôi tính được sự khuếch đại retry từ nhiều tầng.
- [ ] Tôi hiểu **circuit breaker, bulkhead, rate limiting và load shedding**.
- [ ] Tôi biết cache là **bản sao** và phải xác định key/freshness/quyền.
- [ ] Tôi phân biệt **browser cache, shared HTTP cache, CDN và application cache**.
- [ ] Tôi hiểu **hit/miss/fresh/stale/eviction**.
- [ ] Tôi phân biệt `Cache-Control: no-cache` với `no-store`.
- [ ] Tôi hiểu `public`, `private`, `max-age`, `s-maxage` và `must-revalidate`.
- [ ] Tôi nắm ý nghĩa `stale-while-revalidate` và những hạn chế của dữ liệu stale.
- [ ] Tôi giải thích được **ETag/If-None-Match** và `304 Not Modified`.
- [ ] Tôi hiểu `If-Match` có thể hỗ trợ cập nhật có điều kiện.
- [ ] Tôi biết `Vary` và cache key ảnh hưởng chọn biến thể của response.
- [ ] Tôi nhận ra nguy cơ **lộ profile cá nhân qua shared cache**.
- [ ] Tôi biết TTL không phải bảo đảm entry được giữ đủ lâu hoặc origin không đổi.
- [ ] Tôi tính được **hit ratio, origin RPS và latency trung bình** theo mô hình đơn giản.
- [ ] Tôi phân biệt **request hit ratio** với **byte hit ratio**.
- [ ] Tôi biết CDN giảm tải origin nhưng không tự giải quyết mọi transaction.
- [ ] Tôi giải thích được **cache-aside, invalidation, versioned key và race set lại dữ liệu cũ**.
- [ ] Tôi nhận diện **cache stampede** và các hướng single-flight/jitter/stale policy.
- [ ] Tôi hiểu vì sao **X-Forwarded-For/Host/Proto** chỉ đáng tin từ proxy được cấu hình.
- [ ] Tôi biết các rủi ro **cache poisoning, web cache deception và SSRF** ở mức nguyên lý.
- [ ] Tôi không xem WAF là thay thế kiểm tra phân quyền trong ứng dụng.
- [ ] Tôi phân biệt khái quát `502`, `503`, `504`, `429` và `304`.
- [ ] Tôi biết cache HIT không nhất thiết tạo log ở origin.
- [ ] Tôi hiểu vai trò metrics, request ID và distributed tracing qua nhiều hop.
- [ ] Tôi biết HTTP/2 multiplexing và HTTP/3 QUIC ảnh hưởng kết nối và proxy.
- [ ] Tôi có thể thiết kế một đường request có **LB, CDN, policy cache, TLS, bảo mật và quan sát** phù hợp.
- [ ] Tôi hiểu lớp trung gian **không tự chứng minh** bất biến nghiệp vụ, transaction hay authorization đã đúng.

**Điểm cốt lõi:** **Proxy** là thành phần đại diện/chuyển tiếp và có thể thực thi chính sách theo ranh giới tin cậy; **cân bằng tải** quyết định phân phối kết nối hoặc yêu cầu tới các backend; **cache** giữ kết quả được phép dùng lại để giảm độ trễ và tải nguồn. Ba cơ chế thường kết hợp trong reverse proxy, CDN, gateway và service mesh, nhưng phải được thiết kế với **phạm vi rõ, health đúng, timeout/retry có giới hạn, cache key và freshness chính xác, authorization đầy đủ, và khả năng quan sát qua mọi hop**. Một hệ thống nhanh nhưng trả **dữ liệu sai người**, gửi **giao dịch hai lần** hoặc đưa **hàng nghìn cache miss đồng loạt tới database** vẫn là một hệ thống thiết kế sai. Hiểu rõ trách nhiệm của mỗi tầng là bước nền tảng để xây dịch vụ mạng đáng tin cậy.
