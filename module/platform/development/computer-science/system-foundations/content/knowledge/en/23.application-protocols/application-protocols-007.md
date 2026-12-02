# Proxy xuôi, reverse proxy, gateway và cân bằng tải

Khi một ứng dụng gửi request qua mạng, request không nhất thiết đi thẳng từ client đến máy chủ cung cấp dịch vụ. Một thành phần trung gian có thể nhận request, kiểm tra, thay đổi một số thông tin, chọn đích đến, chuyển tiếp dữ liệu hoặc từ chối request. Thành phần đó có thể là proxy, gateway hoặc load balancer.

Ba vai trò thường gặp:

- **Proxy xuôi (forward proxy):** đại diện cho client khi truy cập dịch vụ bên ngoài. Máy chủ đích thường nhìn thấy proxy là bên kết nối trực tiếp.
- **Reverse proxy:** đứng trước một hoặc nhiều máy chủ backend, nhận request thay cho chúng rồi chuyển request đến backend phù hợp.
- **Gateway:** điểm trung gian thực hiện chính sách hoặc chuyển đổi giữa các dịch vụ, giao thức hay miền tin cậy. Trong hệ thống web, API gateway thường cung cấp định tuyến API, xác thực, giới hạn tốc độ và quan sát request.

**Cân bằng tải (load balancing)** phân phối request hoặc kết nối đến nhiều backend để tăng khả năng phục vụ, cải thiện độ sẵn sàng hoặc sử dụng tài nguyên hiệu quả. Load balancer thường được triển khai như một reverse proxy, nhưng khái niệm cân bằng tải mô tả chức năng phân phối tải; reverse proxy mô tả vị trí và vai trò trung gian trong đường đi request.

Bài học này đi từ mô hình proxy đến gateway, phân biệt cân bằng tải tầng 4 và tầng 7, các thuật toán chọn backend, health check, TLS termination, session affinity, retry/timeout và bảo vệ danh tính client. Người học sẽ phân tích một request từ Internet đến dịch vụ nội bộ, đọc cấu hình reverse proxy cơ bản và nhận diện các lỗi vận hành thường gặp.

## 1. Thành phần trung gian trong đường đi request

Một giao tiếp web đơn giản có thể gồm:

    Client / Browser
          |
          | HTTP request
          v
      Network
          |
          v
      Web Server
          |
          v
      Application

Trong triển khai thực tế, giữa client và application có thể có nhiều lớp:

    Browser / Mobile App
          |
          v
    DNS / CDN / Edge
          |
          v
    WAF / Reverse Proxy / Load Balancer
          |
          v
       API Gateway
          |
          v
    Service / Backend Pool
          |
          v
       Database

Không phải hệ thống nào cũng có tất cả các lớp. Một sản phẩm có thể kết hợp reverse proxy, WAF và load balancer trong cùng tiến trình hoặc thiết bị. Điều cần phân biệt là chức năng đang thực hiện:

- Nhận request thay cho backend.
- Đại diện client đi ra Internet.
- Chọn một backend trong pool.
- Áp dụng chính sách API hoặc bảo mật.
- Chuyển đổi giao thức hoặc định dạng.

### 1.1. Proxy là gì?

Proxy là một thành phần trung gian nhận yêu cầu từ một phía rồi thực hiện hoặc chuyển tiếp yêu cầu đến phía còn lại. Proxy có thể hoạt động ở nhiều tầng:

- TCP proxy chuyển tiếp kết nối hoặc byte stream.
- HTTP proxy hiểu request, method, URL, header và có thể xử lý nội dung.
- SOCKS proxy chuyển tiếp kết nối ở mức tổng quát hơn, không nhất thiết hiểu HTTP.
- Proxy ứng dụng có thể hiểu giao thức cụ thể như HTTP, gRPC hoặc giao thức database.

Proxy có thể kết thúc kết nối từ client rồi tạo một kết nối mới đến server. Vì vậy, client và server có thể không có một kết nối TCP trực tiếp với nhau.

### 1.2. Gateway là gì?

Gateway là điểm trung gian kết nối các hệ thống hoặc miền mạng và áp dụng quy tắc chuyển tiếp. Từ gateway có nhiều nghĩa:

- **Default network gateway:** router mà host gửi gói tin đến khi đích nằm ngoài subnet cục bộ.
- **Application gateway:** thành phần trung gian hiểu giao thức ứng dụng và chuyển request giữa các dịch vụ.
- **API gateway:** cổng vào cho API, thường định tuyến theo host/path/method, xác thực, giới hạn tốc độ, ghi log và chuyển đổi request/response.

Trong bài học này, gateway chủ yếu nói về application gateway và API gateway. Default network gateway là khái niệm định tuyến IP ở tầng mạng, không đồng nghĩa API gateway.

## 2. Proxy xuôi (forward proxy)

Forward proxy nằm về phía client. Client được cấu hình gửi request đến proxy; proxy thay mặt client kết nối đến máy chủ đích.

    Client A ----+
                |
    Client B ---+----> Forward Proxy ----> Internet / Origin Server
                |
    Client C ---+

Máy chủ đích thường thấy địa chỉ kết nối của proxy ở tầng mạng. Proxy có thể biết client gốc nếu client cung cấp thông tin phù hợp hoặc proxy thêm metadata theo một giao thức được tin cậy.

### 2.1. Các mục đích sử dụng

- **Kiểm soát truy cập Internet:** tổ chức có thể chỉ cho phép truy cập một số domain hoặc dịch vụ.
- **Lọc nội dung và chính sách:** chặn malware, domain độc hại hoặc nội dung không phù hợp với chính sách.
- **Ghi nhận hoạt động:** lưu log kết nối, thời điểm, user hoặc nhóm truy cập theo chính sách quyền riêng tư.
- **Ẩn địa chỉ client ở phía origin:** origin thấy kết nối đến từ proxy; điều này không bảo đảm ẩn danh hoàn toàn vì request có thể chứa metadata nhận dạng.
- **Cache nội dung:** proxy có thể lưu response có thể cache để giảm tải mạng hoặc origin.
- **Kết nối qua mạng trung gian:** client đi qua proxy để truy cập tài nguyên trong một mạng khác.

### 2.2. HTTP proxy và HTTPS CONNECT

Với HTTP proxy thông thường, client gửi request đến proxy và chỉ rõ đích đến theo quy tắc proxy.

Với HTTPS, một cách phổ biến là dùng phương thức CONNECT để yêu cầu proxy tạo tunnel TCP đến host và port đích. Sau khi tunnel được thiết lập, TLS handshake giữa client và origin diễn ra bên trong tunnel. Proxy chuyển tiếp byte TLS mà không cần giải mã nội dung.

Mô hình:

    Client -- CONNECT example.com:443 --> Proxy
    Client <-- 200 Connection Established -- Proxy
    Client ===== TLS tunnel through proxy ===== Origin

Nếu proxy thực hiện TLS inspection, nó có thể kết thúc TLS từ client rồi tạo TLS khác đến origin. Việc này cần certificate được client tin cậy, chính sách rõ ràng và cân nhắc quyền riêng tư, bảo mật đầu cuối.

### 2.3. SOCKS proxy

SOCKS proxy cung cấp cơ chế chuyển tiếp kết nối, thường không phân tích nội dung HTTP. Client yêu cầu proxy kết nối đến địa chỉ và port đích; proxy mở kết nối rồi chuyển dữ liệu hai chiều.

SOCKS có thể dùng cho nhiều ứng dụng TCP và, tùy phiên bản/cấu hình, UDP. Nó không tự cung cấp mã hóa nội dung; nếu cần bảo mật dữ liệu, ứng dụng vẫn cần TLS hoặc cơ chế mã hóa riêng.

### 2.4. Rủi ro của forward proxy

- Open proxy cho phép người ngoài lợi dụng hạ tầng để phát tán spam hoặc che giấu nguồn lưu lượng.
- Proxy có thể nhìn thấy metadata và, nếu TLS inspection được bật, nội dung giải mã.
- Cấu hình lọc sai có thể chặn nhầm dịch vụ hợp lệ.
- Proxy có thể trở thành điểm nghẽn hoặc điểm lỗi tập trung.
- Nếu thông tin xác thực proxy bị lộ, người khác có thể dùng tài nguyên hoặc truy cập mạng nội bộ qua proxy.

Forward proxy cần xác thực client, giới hạn đích đến, giới hạn tài nguyên, bảo vệ log và giám sát lưu lượng bất thường.

## 3. Reverse proxy

Reverse proxy nằm về phía server. Client gửi request đến reverse proxy như thể đó là website hoặc API đích. Proxy chọn backend rồi chuyển request đến backend đó.

    Client 1 ----+
                |
    Client 2 ---+----> Reverse Proxy ----+----> Backend A
                |                        +----> Backend B
    Client 3 ---+                        +----> Backend C

Client thường chỉ cần biết hostname công khai của reverse proxy. Địa chỉ và cấu trúc backend có thể được giữ kín trong mạng nội bộ.

### 3.1. Vì sao đặt reverse proxy trước backend?

- **Ẩn topology backend:** client không cần biết địa chỉ từng server nội bộ.
- **TLS termination:** xử lý TLS tại một điểm tập trung.
- **Routing:** chọn backend theo hostname, path, header hoặc thông tin request.
- **Load balancing:** phân phối kết nối hoặc request đến nhiều instance.
- **Caching:** lưu response phù hợp để giảm số lần gọi backend.
- **Compression:** nén response nếu phù hợp.
- **Security boundary:** giới hạn cổng backend, áp dụng allowlist, WAF hoặc rate limit.
- **Observability:** ghi access log, latency, status code và trace context.

### 3.2. Reverse proxy có thể chuyển tiếp nhiều giao thức

Reverse proxy có thể xử lý:

- HTTP/1.1 và HTTP/2.
- HTTP/3 qua QUIC/UDP nếu sản phẩm hỗ trợ.
- WebSocket với cơ chế nâng cấp kết nối.
- gRPC qua HTTP/2.
- TCP hoặc UDP proxy cho dịch vụ không phải HTTP.

Khả năng cụ thể phụ thuộc sản phẩm, phiên bản và cấu hình. Một reverse proxy chỉ hỗ trợ HTTP không tự động proxy được mọi giao thức TCP/UDP.

### 3.3. Reverse proxy và backend

Reverse proxy thường tạo kết nối riêng đến backend. Vì vậy:

- TCP connection từ client kết thúc tại proxy.
- Proxy tạo một kết nối upstream mới đến backend.
- Backend có thể thấy IP của proxy là peer ở tầng TCP.
- Proxy có thể chuyển tiếp IP client gốc trong header hoặc giao thức metadata riêng.
- Timeout và keep-alive giữa client-proxy có thể khác với proxy-backend.

Điều này quan trọng khi thiết kế giới hạn kết nối, logging, rate limit và xác thực danh tính client.

## 4. Forward proxy và reverse proxy khác nhau ra sao?

| Tiêu chí | Forward proxy | Reverse proxy |
|---|---|---|
| Đứng về phía | Client | Server |
| Đại diện cho | Một hoặc nhiều client | Một hoặc nhiều backend |
| Client biết gì? | Thường biết và cấu hình proxy | Thường chỉ biết hostname dịch vụ |
| Đích kết nối | Origin bên ngoài hoặc tài nguyên được phép | Backend do proxy chọn |
| Mục đích phổ biến | Kiểm soát truy cập outbound, lọc, cache | Routing inbound, TLS, bảo vệ và phân phối tải |
| Ví dụ | Proxy Internet của doanh nghiệp | Proxy trước web server hoặc API |

Tên gọi được xác định bởi vai trò trong đường đi request, không phải chỉ bởi phần mềm. Cùng một sản phẩm proxy có thể được cấu hình làm forward proxy hoặc reverse proxy.

## 5. API gateway và application gateway

API gateway là một dạng gateway ở tầng ứng dụng, thường là điểm vào chung cho nhiều API hoặc microservice. Nó có thể thực hiện nhiều chức năng trước khi chuyển request đến dịch vụ đích.

    Mobile App / Browser / Partner
                 |
                 v
             API Gateway
           /      |       \
          v       v        v
       Users    Orders   Payments
       Service  Service  Service

### 5.1. Chức năng thường có

- **Request routing:** định tuyến theo host, path, HTTP method, header hoặc version.
- **Authentication:** xác minh token, API key hoặc thông tin xác thực.
- **Authorization:** kiểm tra client/user có quyền gọi API hay không.
- **Rate limiting:** giới hạn số request theo user, key, IP hoặc tenant.
- **Quota:** giới hạn tổng mức sử dụng trong một khoảng thời gian.
- **Request/response transformation:** đổi header, path, payload hoặc định dạng khi cần.
- **Protocol translation:** chuyển đổi giữa các giao thức được hỗ trợ.
- **Aggregation:** gọi nhiều backend và tổng hợp kết quả cho một request client.
- **Observability:** ghi log, metrics và trace.
- **Version routing:** chuyển request đến phiên bản API hoặc service phù hợp.

### 5.2. API gateway không thay thế backend authorization

Gateway có thể xác minh token và chặn request không hợp lệ ở biên. Tuy nhiên, service vẫn cần kiểm tra quyền trên tài nguyên mà nó sở hữu. Ví dụ, gateway biết người dùng đã đăng nhập nhưng service đơn hàng phải xác minh người dùng có quyền xem đơn hàng cụ thể hay không.

Nếu chỉ dựa vào gateway, một request nội bộ hoặc đường gọi service-to-service có thể bỏ qua chính sách. Authorization nên được đặt tại ranh giới sở hữu dữ liệu, đồng thời gateway có thể áp dụng lớp kiểm soát chung.

### 5.3. Gateway aggregation

Một endpoint trên mobile app có thể cần thông tin hồ sơ, đơn hàng gần nhất và trạng thái thanh toán. Gateway có thể gọi nhiều service rồi kết hợp kết quả.

Ưu điểm:

- Client cần ít round trip hơn.
- Có thể giảm độ phức tạp điều phối ở client.
- Gateway có thể định dạng response theo nhu cầu từng client.

Chi phí:

- Gateway trở thành nơi có logic tổng hợp và dependency đến nhiều backend.
- Một backend chậm có thể kéo dài latency toàn request.
- Cần timeout riêng cho từng nhánh và quy tắc xử lý partial failure.
- Aggregation quá nhiều có thể biến gateway thành một monolith mới.

### 5.4. Gateway và default network gateway

API gateway hiểu request ứng dụng như HTTP method, path hoặc token. Default network gateway là next hop ở tầng IP để chuyển packet ra khỏi subnet. Một hệ thống có thể cần cả hai:

    Application request
          |
          v
       API Gateway
          |
          v
    IP routing / default gateway
          |
          v
       Network

Không nên dùng hai thuật ngữ thay thế nhau.

## 6. Load balancing là gì?

Load balancing phân phối công việc đến nhiều backend hoặc worker. Trong hệ thống web, load balancer thường nhận kết nối hoặc request rồi chọn một backend trong pool.

    Clients
       |
       v
    Load Balancer
       |
       +--------> Backend 1
       +--------> Backend 2
       +--------> Backend 3

Các mục tiêu:

- Tăng tổng throughput bằng cách sử dụng nhiều instance.
- Tránh một backend nhận quá nhiều request.
- Duy trì dịch vụ khi một instance lỗi hoặc cần bảo trì.
- Phân phối request theo năng lực khác nhau của backend.
- Hỗ trợ mở rộng ngang bằng cách thêm hoặc bớt instance.

Load balancing không tự động làm ứng dụng có khả năng mở rộng. Nếu mọi backend vẫn phụ thuộc một database đơn lẻ, một cache trung tâm hoặc một dịch vụ ngoài có giới hạn, nút thắt chỉ chuyển sang nơi khác.

### 6.1. Backend pool

Một backend pool là tập các đích mà load balancer có thể chọn. Mỗi backend có thể được mô tả bằng:

- Địa chỉ IP hoặc hostname và port.
- Trọng số hoặc capacity.
- Trạng thái health.
- Khu vực hoặc availability zone.
- Nhãn phiên bản hoặc nhóm dịch vụ.
- Giới hạn kết nối và chính sách timeout.

Pool có thể được cấu hình tĩnh hoặc cập nhật động từ service discovery/orchestrator.

### 6.2. Active-active và active-passive

**Active-active:** nhiều backend cùng nhận tải bình thường. Nếu một backend lỗi, tải có thể được phân phối sang những backend còn lại.

**Active-passive:** một backend chính nhận tải, backend dự phòng chờ tiếp quản khi chính gặp sự cố hoặc theo quy trình chuyển đổi.

Active-active thường khai thác tài nguyên tốt hơn nhưng đòi hỏi dữ liệu và trạng thái ứng dụng được thiết kế phù hợp. Active-passive có thể đơn giản hơn ở một số hệ thống nhưng tài nguyên dự phòng có thể ít được sử dụng và quá trình failover vẫn cần kiểm thử.

### 6.3. Load balancer không phải lúc nào cũng là reverse proxy

Một load balancer L4 có thể phân phối TCP/UDP flow mà không giải mã HTTP. Nó có thể dùng NAT, direct server return hoặc cơ chế mạng khác. Một reverse proxy L7 thường kết thúc giao thức ứng dụng rồi tạo kết nối upstream mới.

Hai vai trò có thể nằm trong cùng một sản phẩm, nhưng cách xử lý kết nối, TLS, header và request khác nhau.

## 7. Cân bằng tải tầng 4 và tầng 7

**Layer 4 (L4)** hoạt động dựa trên thông tin vận chuyển như địa chỉ IP, port và giao thức TCP/UDP. **Layer 7 (L7)** hiểu giao thức ứng dụng như HTTP và có thể định tuyến theo hostname, path, method, header hoặc cookie.

| Tiêu chí | L4 load balancing | L7 load balancing |
|---|---|---|
| Thông tin dùng để chọn đích | IP, port, protocol, flow | Host, path, method, header, cookie, nội dung ứng dụng được phép phân tích |
| Hiểu HTTP | Không cần | Có |
| Định tuyến theo URL | Không | Có |
| TLS | Có thể chuyển tiếp TLS hoặc xử lý theo chế độ hỗ trợ | Có thể kết thúc TLS để đọc HTTP, hoặc dùng passthrough theo cấu hình |
| Chi phí xử lý | Thường thấp hơn | Thường cao hơn do phân tích giao thức |
| Khả năng áp dụng chính sách API | Hạn chế | Phong phú hơn |
| Ví dụ | Chọn server TCP theo flow | Chuyển /api/orders đến Orders service |

### 7.1. L4 load balancing

L4 load balancer thường chọn backend khi một flow hoặc kết nối được thiết lập. Nó không cần đọc HTTP request body hay URL. Điều này phù hợp với:

- Dịch vụ TCP không phải HTTP.
- Database proxy ở mức kết nối.
- Một số workload game hoặc streaming.
- Phân phối kết nối TLS passthrough khi không cần giải mã tại load balancer.

Vì L4 thường không biết request nào đang nằm trong một kết nối HTTP keep-alive, nó không thể phân phối từng HTTP request độc lập nếu nhiều request dùng cùng một TCP connection.

### 7.2. L7 load balancing

L7 proxy có thể đọc HTTP request sau khi kết thúc TLS hoặc khi nhận HTTP không mã hóa. Nó có thể chọn backend theo:

- Hostname, ví dụ api.example.test.
- Path, ví dụ /orders hoặc /payments.
- HTTP method.
- Header hoặc cookie.
- Query parameter trong trường hợp chính sách cho phép.
- Phiên bản API hoặc thông tin tenant.

L7 routing linh hoạt nhưng cần bảo vệ parser, chuẩn hóa URL và xử lý các header không tin cậy. Việc giải mã TLS và phân tích request cũng tiêu tốn CPU, bộ nhớ và có thể tăng latency.

### 7.3. TLS passthrough và TLS termination

Với TLS passthrough, load balancer chuyển tiếp luồng TLS mà không giải mã nội dung. Nó có thể định tuyến dựa trên IP/port hoặc một số metadata handshake như SNI nếu sản phẩm hỗ trợ, nhưng không đọc được path HTTP bên trong TLS.

Với TLS termination, proxy kết thúc phiên TLS từ client, giải mã HTTP rồi có thể chọn backend theo nội dung request. Proxy có thể tạo kết nối TLS mới đến backend để mã hóa tiếp trên chặng nội bộ.

Không nên mặc định rằng mạng nội bộ luôn đáng tin cậy hoặc không cần TLS. Quyết định mã hóa upstream phụ thuộc threat model, yêu cầu compliance và cách quản lý certificate.

## 8. Thuật toán chọn backend

Load balancer có thể chọn backend bằng nhiều thuật toán. Không có thuật toán tối ưu cho mọi workload.

### 8.1. Round robin

Round robin chọn lần lượt từng backend theo vòng:

    Request 1 -> Backend A
    Request 2 -> Backend B
    Request 3 -> Backend C
    Request 4 -> Backend A

Ưu điểm:

- Đơn giản và dễ dự đoán.
- Phân phối số request tương đối đều nếu request có chi phí gần nhau.
- Ít cần trạng thái tải động.

Hạn chế:

- Không xét thời gian xử lý hoặc số request đang chạy.
- Backend có capacity khác nhau có thể bị phân phối không phù hợp.
- Request có thời lượng khác nhau có thể tạo imbalance dù số request bằng nhau.

### 8.2. Weighted round robin

Weighted round robin gán trọng số cho backend. Backend có capacity lớn hơn nhận nhiều request hơn.

Ví dụ:

| Backend | Weight | Tỷ lệ request mục tiêu gần đúng |
|---|---:|---:|
| A | 5 | 50% |
| B | 3 | 30% |
| C | 2 | 20% |

Trọng số có thể dựa trên CPU, RAM, cấu hình máy hoặc capacity đã đo. Nếu workload thay đổi hoặc backend bị giới hạn bởi tài nguyên khác, weight tĩnh có thể không còn phù hợp.

### 8.3. Least connections

Least connections chọn backend có ít kết nối đang hoạt động nhất. Cách này hữu ích khi thời gian sống của kết nối khác nhau, chẳng hạn WebSocket hoặc request dài.

Tuy nhiên, số kết nối không luôn phản ánh lượng công việc:

- Một kết nối có thể rất nhàn rỗi.
- Một kết nối có thể đang chạy truy vấn nặng.
- Backend có capacity khác nhau.
- HTTP/2 multiplex nhiều request trên một connection.

Do đó, least connections là tín hiệu gần đúng, không phải phép đo chính xác CPU load hoặc request cost.

### 8.4. Least response time

Least response time chọn backend dựa trên độ trễ quan sát được, có thể kết hợp số kết nối hoặc trọng số. Cần làm mượt số đo và tránh phản ứng quá mạnh với một vài request bất thường.

Nếu thuật toán chỉ chuyển tải sang backend vừa có response nhanh, nó có thể tạo vòng phản hồi khiến một backend nhận tải tăng đột ngột. Cần có smoothing, giới hạn và health signal phù hợp.

### 8.5. Random và power of two choices

Random chọn backend ngẫu nhiên. Một biến thể gọi là power of two choices lấy ngẫu nhiên hai backend rồi chọn backend có tải thấp hơn theo một metric. Cách này có thể đạt phân phối tốt với chi phí trạng thái thấp hơn việc tìm backend tốt nhất trong toàn pool.

### 8.6. IP hash và consistent hashing

IP hash dùng địa chỉ client hoặc một khóa khác để chọn backend ổn định. Consistent hashing ánh xạ khóa lên vòng hash để giảm số lượng key phải chuyển backend khi pool thay đổi.

Các cách này hữu ích khi muốn giữ cache locality hoặc affinity theo user/key. Tuy nhiên:

- Client sau NAT có thể có cùng địa chỉ IP.
- Địa chỉ client có thể thay đổi.
- Một key nóng có thể dồn tải vào một backend.
- Thêm/bớt backend vẫn làm một phần key được ánh xạ lại.
- Consistent hashing không bảo đảm backend luôn khỏe hoặc tải luôn cân bằng.

## 9. Session affinity và trạng thái ứng dụng

**Session affinity** (sticky session) cố gắng gửi request của cùng client/session đến cùng backend trong một khoảng thời gian. Cách thực hiện có thể dùng cookie, source IP hash hoặc token định tuyến.

Sticky session có thể cần thiết nếu ứng dụng giữ session state trong bộ nhớ cục bộ của backend. Nhưng nó làm giảm tính linh hoạt:

- Backend đó có thể quá tải trong khi backend khác rảnh.
- Nếu backend lỗi, session cục bộ có thể mất.
- Client đổi mạng hoặc cookie hết hạn có thể được đưa sang backend khác.
- Việc triển khai rolling update và scale-in phức tạp hơn.

Một thiết kế thường dễ mở rộng hơn là giữ ứng dụng stateless ở tầng web và lưu session trong kho dùng chung hoặc token có chữ ký. Dù vậy, kho session dùng chung lại trở thành dependency cần mở rộng và bảo vệ.

### 9.1. Sticky session không thay thế tính nhất quán

Nếu một người dùng gửi request đến hai backend khác nhau, dữ liệu nghiệp vụ vẫn cần được lưu ở hệ thống dữ liệu có quy tắc consistency rõ ràng. Affinity chỉ điều hướng request; nó không làm các bản sao dữ liệu tự đồng bộ.

## 10. Health check và loại backend khỏi pool

Load balancer cần biết backend nào có thể nhận request. **Health check** kiểm tra trạng thái backend và cập nhật pool.

### 10.1. Active health check

Load balancer chủ động gửi probe theo chu kỳ:

- TCP connect để kiểm tra cổng có nhận kết nối.
- HTTP GET đến endpoint health.
- Kiểm tra response status hoặc body.
- Kiểm tra một dependency quan trọng nếu endpoint được thiết kế phù hợp.

Health endpoint nên phản ánh khả năng phục vụ theo mục tiêu. Nếu kiểm tra mọi dependency bên ngoài trong một probe, một sự cố phụ thuộc có thể khiến toàn bộ instance bị đánh dấu unhealthy và tạo hiệu ứng dây chuyền.

### 10.2. Passive health check

Passive health check suy luận tình trạng từ request thật:

- Tỷ lệ lỗi tăng.
- Kết nối upstream bị reset.
- Timeout liên tục.
- Latency vượt ngưỡng.

Passive check phản ánh traffic thực nhưng có thể phát hiện lỗi sau khi một số client đã chịu ảnh hưởng. Nó thường được kết hợp với active check.

### 10.3. Threshold và recovery

Một probe thất bại đơn lẻ không nhất thiết phải loại backend ngay. Load balancer có thể dùng:

- Số lần lỗi liên tiếp để đánh dấu unhealthy.
- Số lần thành công liên tiếp để đưa backend trở lại.
- Khoảng thời gian giữa các probe.
- Timeout của probe.
- Slow start khi backend vừa phục hồi.

Nếu threshold quá nhạy, backend có thể bị loại và thêm lại liên tục (flapping). Nếu quá lỏng, request tiếp tục được gửi đến backend đã lỗi.

### 10.4. Draining và graceful shutdown

Khi triển khai phiên bản mới hoặc scale-in, backend nên được đưa vào trạng thái draining:

1. Ngừng nhận kết nối hoặc request mới.
2. Cho request đang chạy hoàn tất trong một khoảng thời gian.
3. Đóng kết nối còn lại theo chính sách.
4. Sau đó mới dừng tiến trình hoặc container.

Với WebSocket hoặc request streaming dài, thời gian draining cần được thiết kế riêng. Nếu dừng backend ngay lập tức, client có thể mất kết nối và phải kết nối lại.

## 11. TLS termination và bảo vệ kết nối upstream

Reverse proxy thường là nơi kết thúc TLS từ client. Proxy giữ certificate và private key cho hostname công khai, giải mã request rồi chuyển tiếp đến backend.

### 11.1. TLS termination

    Client
      |
      | HTTPS / TLS session 1
      v
    Reverse Proxy
      |
      | HTTP hoặc HTTPS / TLS session 2
      v
    Backend

Lợi ích:

- Tập trung quản lý certificate và cấu hình TLS.
- Giảm công việc TLS trên backend.
- Cho phép L7 routing, WAF, auth hoặc cache sau khi giải mã.
- Có thể dùng một hostname công khai cho nhiều backend.

Rủi ro:

- Proxy trở thành nơi xử lý dữ liệu plaintext.
- Private key tập trung cần được bảo vệ nghiêm ngặt.
- Nếu upstream dùng HTTP không mã hóa qua mạng không tin cậy, dữ liệu có thể bị nghe lén hoặc sửa đổi.
- Certificate hết hạn hoặc cấu hình cipher sai có thể làm dịch vụ không truy cập được.

### 11.2. Re-encryption

Với re-encryption, proxy kết thúc TLS từ client rồi tạo một phiên TLS mới đến backend. Cách này bảo vệ dữ liệu trên cả hai chặng.

Khi kết nối upstream bằng TLS, proxy nên xác minh certificate backend và hostname/SAN theo đúng cấu hình. Chỉ bật TLS mà bỏ qua xác minh certificate có thể mã hóa đường truyền nhưng không xác minh đúng danh tính server.

### 11.3. Mutual TLS

Mutual TLS (mTLS) yêu cầu cả client và server xác thực certificate. Trong kiến trúc proxy:

- Client có thể xác thực proxy bằng certificate server.
- Proxy có thể xác thực backend bằng certificate backend.
- Backend có thể xác thực proxy bằng certificate client.
- Proxy có thể xác thực client gốc nếu TLS đầu cuối hoặc cơ chế identity riêng được thiết kế phù hợp.

Nếu proxy kết thúc TLS từ client, backend thường không trực tiếp xác thực certificate của client ban đầu. Proxy phải chuyển identity đã xác minh qua một kênh đáng tin cậy, đồng thời backend chỉ tin header identity từ proxy đã xác thực.

## 12. Chuyển tiếp địa chỉ client gốc

Khi reverse proxy tạo kết nối mới đến backend, địa chỉ peer ở tầng TCP thường là địa chỉ của proxy. Nếu ứng dụng cần biết IP client gốc để ghi log, rate limit hoặc kiểm tra chính sách, proxy phải chuyển tiếp thông tin đó theo một cơ chế được tin cậy.

### 12.1. X-Forwarded-For

Header X-Forwarded-For thường mang danh sách địa chỉ IP qua các proxy:

    X-Forwarded-For: 198.51.100.24, 203.0.113.10

Địa chỉ đầu tiên có thể là client gốc; các địa chỉ tiếp theo được thêm bởi proxy tiếp theo. Cách diễn giải chính xác phụ thuộc topology và quy tắc tin cậy.

### 12.2. Forwarded

Header Forwarded được chuẩn hóa trong HTTP và có thể chứa các tham số như for, by, host và proto. Ví dụ minh họa:

~~~http
Forwarded: for=198.51.100.24;proto=https;host=app.example.test
~~~

Các header này là dữ liệu do request mang theo. Client có thể tự gửi một header giả nếu proxy biên không loại bỏ hoặc ghi đè header không đáng tin cậy.

### 12.3. Quy tắc trust proxy

Backend không nên tin mọi giá trị X-Forwarded-For hoặc Forwarded nhận được từ bất kỳ peer nào.

Một quy trình an toàn:

1. Chỉ cho phép backend nhận kết nối từ reverse proxy hoặc mạng proxy được kiểm soát.
2. Proxy biên xóa header forwarding do client tự gửi, rồi ghi giá trị client thực tế mà nó quan sát.
3. Mỗi proxy đáng tin cậy thêm metadata theo quy ước thống nhất.
4. Backend chỉ phân tích chuỗi từ số hop hoặc dải proxy đã cấu hình tin cậy.
5. Không dùng một header tùy ý làm căn cứ duy nhất cho quyết định bảo mật quan trọng.

Nếu ứng dụng tin nhầm IP giả, kẻ tấn công có thể vượt rate limit theo IP, giả mạo audit log hoặc bypass allowlist.

### 12.4. PROXY protocol

Một số load balancer dùng PROXY protocol để truyền metadata kết nối gốc ở đầu stream trước dữ liệu ứng dụng. Backend phải được cấu hình rõ ràng để đọc giao thức này; nếu backend không hỗ trợ mà vẫn nhận PROXY header, nó có thể phân tích nhầm byte đầu tiên thành dữ liệu ứng dụng.

PROXY protocol không phải HTTP header và không tự xác thực nguồn gửi. Chỉ bật trên listener được bảo vệ để tránh client giả metadata.

## 13. Timeout, retry và connection pooling

Proxy và gateway tạo thêm một chặng kết nối, nên cần xác định timeout cho từng giai đoạn:

- DNS resolution.
- TCP connect đến backend.
- TLS handshake.
- Chờ byte đầu tiên của response.
- Thời gian đọc response.
- Thời gian ghi request hoặc upload.
- Tổng deadline của request.

### 13.1. Vì sao timeout cần có?

Nếu backend treo mà proxy không đặt timeout, kết nối có thể chiếm socket, memory buffer và worker trong thời gian dài. Nhiều request như vậy có thể làm cạn tài nguyên dù backend không tạo ra kết quả.

Timeout phải phù hợp với loại request. Một API tra cứu ngắn có thể có deadline vài giây; một upload hoặc stream dài cần chính sách khác. Không nên đặt một timeout duy nhất cho mọi endpoint.

### 13.2. Retry

Proxy có thể thử backend khác khi kết nối thất bại hoặc gặp lỗi tạm thời. Nhưng retry có thể làm tình hình xấu hơn:

- Backend đã nhận và thực hiện request nhưng response bị mất; retry có thể tạo thao tác trùng.
- Nhiều tầng retry nhân số lần gọi lên backend.
- Khi backend quá tải, retry làm tăng tải và kéo dài sự cố.
- Retry request không idempotent có thể gây tạo đơn hàng hoặc thanh toán lặp.

Chỉ retry những lỗi được xác định là có thể thử lại, giới hạn số lần và thời gian tổng, dùng backoff cùng jitter khi phù hợp, và ưu tiên idempotent request hoặc idempotency key.

### 13.3. Timeout và deadline end-to-end

Giả sử client cho phép tổng cộng 3 giây. Nếu gateway chờ backend 3 giây rồi lại chờ thêm một service khác 3 giây, tổng latency có thể vượt deadline của client.

Deadline nên được truyền hoặc quản lý nhất quán qua các service. Mỗi tầng cần dành một phần ngân sách thời gian cho xử lý và trả response, tránh tiếp tục công việc khi client đã bỏ request.

### 13.4. Connection pooling và keep-alive

Proxy có thể giữ sẵn kết nối upstream để tái sử dụng, giảm chi phí TCP handshake và TLS handshake. Nhưng pool cần giới hạn:

- Số kết nối tối đa đến mỗi backend.
- Số request đồng thời trên mỗi connection theo giao thức.
- Thời gian idle trước khi đóng.
- Chính sách khi backend thay đổi địa chỉ hoặc certificate.

HTTP/2 có thể multiplex nhiều stream trên một TCP connection. Điều đó giảm số kết nối nhưng một số vấn đề của TCP hoặc connection-level congestion có thể ảnh hưởng nhiều stream cùng lúc.

## 14. Circuit breaker và outlier detection

**Circuit breaker** ngăn hệ thống tiếp tục gọi một dependency đang lỗi trong một khoảng thời gian. Một mô hình phổ biến có ba trạng thái:

- Closed: request được phép đi qua; bộ đếm lỗi được theo dõi.
- Open: tạm từ chối hoặc fail fast để bảo vệ hệ thống.
- Half-open: cho một số request thử đi qua để kiểm tra backend đã phục hồi chưa.

Circuit breaker thường được đặt ở client library, service mesh hoặc gateway tùy kiến trúc. Nó khác health check:

- Health check kiểm tra backend có đáp ứng probe hay không.
- Circuit breaker dựa trên kết quả gọi dependency để kiểm soát việc tiếp tục gửi request.

**Outlier detection** có thể tạm loại backend có tỷ lệ lỗi hoặc latency bất thường so với các backend khác. Cần đặt ngưỡng và thời gian ejection hợp lý; nếu quá nhạy, backend có thể bị loại liên tục và tải dồn lên số còn lại.

## 15. Caching ở reverse proxy và gateway

Reverse proxy có thể cache response để giảm tải backend và latency. Cache phù hợp với nội dung có thể dùng lại và có quy tắc freshness rõ ràng.

### 15.1. Cache key

Cache key thường được xây dựng từ URL và có thể gồm host, method hoặc một số request header. Nếu response thay đổi theo ngôn ngữ, encoding hoặc header khác, cache phải xét các biến thể phù hợp.

HTTP dùng header Vary để chỉ ra request header nào ảnh hưởng đến representation. Cache không tuân thủ đúng Vary có thể trả nội dung sai cho client.

### 15.2. Nội dung riêng tư

Không nên cache tùy tiện response chứa dữ liệu cá nhân hoặc dữ liệu theo quyền của người dùng. Cache cần tôn trọng Cache-Control, Authorization, Cookie và chính sách của ứng dụng.

Một lỗi nguy hiểm là dùng cache key không phân biệt user/tenant trong khi response phụ thuộc danh tính. Khi đó, dữ liệu của một người dùng có thể bị trả cho người khác.

### 15.3. Cache invalidation

Khi dữ liệu backend thay đổi, cache có thể còn bản cũ đến khi TTL hết hạn hoặc được invalidated. Thiết kế cần xác định:

- TTL theo loại dữ liệu.
- Cách purge hoặc cập nhật cache.
- Có chấp nhận stale response hay không.
- Cache stampede khi nhiều request cùng làm miss.
- Cách phân biệt cache hit, miss và bypass.

Cache tăng hiệu năng nhưng thêm một bản dữ liệu có vòng đời riêng; cần hiểu consistency và quyền truy cập.

## 16. Bảo mật tại proxy và gateway

Proxy là ranh giới quan trọng vì nó nhận dữ liệu từ client và chuyển dữ liệu vào backend. Một số rủi ro cần xử lý:

### 16.1. Open proxy và access control

Forward proxy không nên cho phép mọi địa chỉ Internet dùng tự do. Reverse proxy không nên để backend quản trị hoặc cổng nội bộ bị truy cập trực tiếp từ Internet nếu kiến trúc yêu cầu chỉ qua proxy.

Dùng firewall/security group, xác thực, allowlist, network policy và giới hạn tài nguyên để kiểm soát đường truy cập.

### 16.2. Host header injection

HTTP Host hoặc :authority có thể ảnh hưởng routing, URL tuyệt đối được tạo trong response và link reset password. Nếu ứng dụng tin host tùy ý, kẻ tấn công có thể tạo link độc hại hoặc route đến virtual host không mong muốn.

Proxy và backend nên xác thực hostname được phép, đặt canonical host rõ ràng và tránh xây dựng URL bảo mật từ header không đáng tin cậy.

### 16.3. Request smuggling

Request smuggling có thể xảy ra khi proxy và backend diễn giải ranh giới request khác nhau, ví dụ bất đồng về Content-Length và Transfer-Encoding hoặc xử lý header không nhất quán.

Biện pháp giảm rủi ro:

- Dùng phiên bản proxy/backend được cập nhật.
- Chuẩn hóa hoặc từ chối request có framing mơ hồ.
- Không chuyển tiếp header hop-by-hop sai cách.
- Cấu hình parser và protocol version nhất quán.
- Kiểm thử đường đi qua toàn bộ proxy chain, không chỉ backend riêng lẻ.

### 16.4. SSRF qua gateway

Nếu gateway nhận URL đích từ client rồi tự fetch, nó có thể trở thành điểm SSRF (Server-Side Request Forgery). Kẻ tấn công có thể thử khiến gateway truy cập metadata endpoint, localhost hoặc dịch vụ nội bộ.

Giới hạn scheme, hostname, IP range và redirect; kiểm tra lại địa chỉ sau DNS resolution; chặn private/link-local ranges khi không được phép; và kiểm soát egress ở tầng mạng.

### 16.5. Rate limiting và giới hạn tài nguyên

Rate limit có thể áp dụng theo IP, user, API key, tenant hoặc route. Nếu dùng IP client từ forwarding header mà không xác minh trust chain, client có thể giả IP để né giới hạn.

Ngoài request rate, cần giới hạn:

- Concurrent connections.
- Request body size.
- Header size.
- Upload duration.
- Response buffer.
- Số request đang chờ backend.
- Timeout và tổng thời gian xử lý.

Rate limit không thay thế xác thực và authorization. Một người dùng được xác thực vẫn có thể gửi request không được phép hoặc vượt quota.

## 17. Observability cho proxy, gateway và load balancer

Proxy là một chặng trong request path, vì vậy cần quan sát được thời gian và kết quả ở cả hai phía.

### 17.1. Access log

Một access log hữu ích có thể ghi:

- Thời điểm và request ID.
- Client IP đã xác minh và địa chỉ peer trực tiếp.
- Host, method, path đã chuẩn hóa.
- Status code trả cho client.
- Upstream/backend được chọn.
- Upstream status code.
- Request time và upstream response time.
- Bytes gửi/nhận.
- Cache status nếu có.
- TLS version hoặc thông tin kết nối cần thiết, không ghi secret.

Không nên ghi toàn bộ Authorization header, cookie, token hoặc payload nhạy cảm vào log. Log cần có retention, quyền truy cập và quy trình xóa phù hợp.

### 17.2. Metrics

Các metrics thường cần:

- Request rate theo route/status.
- Error rate ở proxy và upstream.
- p50/p95/p99 latency.
- Số kết nối active/idle.
- Queue depth và số request đang chờ.
- Số backend healthy/unhealthy.
- Retry count, timeout count và circuit breaker state.
- Cache hit/miss ratio.
- TLS handshake failures.
- CPU, memory và file descriptor của proxy.

Nếu chỉ nhìn CPU của proxy, có thể bỏ lỡ backend đang chậm hoặc queue đang tăng. Cần theo dõi cả proxy và backend.

### 17.3. Distributed tracing

Trace context cho phép theo dõi một request qua gateway và nhiều service. Gateway nên chuyển tiếp hoặc tạo trace context theo chuẩn đang dùng, đồng thời tránh tin các giá trị trace header tùy ý để làm quyết định bảo mật.

Một trace có thể cho thấy:

    Client -> Edge Proxy -> API Gateway
                         |-> User Service
                         |-> Order Service
                         |-> Payment Service

Nếu gateway mất 800 ms nhưng service chỉ xử lý 50 ms, phần còn lại có thể nằm ở queue, connection pool, DNS, TLS hoặc aggregation. Trace giúp tách các khoảng thời gian này.

## 18. Ví dụ cấu hình reverse proxy với Nginx

Ví dụ dưới đây minh họa HTTP reverse proxy đơn giản với hai backend. Đây là cấu hình học tập; triển khai thật cần điều chỉnh TLS, header, timeout, logging, health check và bảo mật theo môi trường.

~~~nginx
upstream app_backend {
    least_conn;
    server 10.0.1.11:8080;
    server 10.0.1.12:8080;
}

server {
    listen 80;
    server_name app.example.test;

    location / {
        proxy_pass http://app_backend;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 2s;
        proxy_send_timeout 10s;
        proxy_read_timeout 10s;
    }
}
~~~

### 18.1. Đọc cấu hình

- upstream định nghĩa nhóm backend có thể nhận request.
- least_conn chọn backend có ít kết nối đang hoạt động hơn theo thuật toán của Nginx.
- proxy_pass chuyển request đến nhóm upstream.
- proxy_set_header đặt metadata để backend biết host, IP client và scheme gốc theo cấu hình.
- Các timeout giới hạn thời gian cho những giai đoạn upstream tương ứng.

Trong cấu hình này, listener dùng HTTP để tập trung giải thích routing. Không dùng HTTP công khai cho dữ liệu nhạy cảm. Với HTTPS, cần cấu hình certificate, TLS protocol/cipher phù hợp và chuyển tiếp upstream bằng HTTPS nếu mạng backend cần mã hóa.

### 18.2. Cẩn trọng với X-Forwarded-For

Biến proxy_add_x_forwarded_for thường nối địa chỉ peer hiện tại vào chuỗi X-Forwarded-For đã có. Nếu Nginx là proxy biên trực tiếp nhận kết nối Internet, cần xác định cách loại bỏ header giả do client gửi hoặc cấu hình real IP chỉ tin các proxy phía trước đã biết.

Nếu Nginx nằm sau CDN hoặc load balancer khác, chỉ khai báo dải địa chỉ của lớp đó là trusted proxy. Không tin mọi nguồn gửi header forwarding.

### 18.3. WebSocket

WebSocket bắt đầu bằng HTTP Upgrade trong HTTP/1.1. Proxy cần chuyển tiếp các header Upgrade/Connection theo đúng cấu hình và giữ kết nối đủ lâu cho phiên WebSocket. Timeout idle, heartbeat và draining phải phù hợp với kết nối dài.

### 18.4. Health check

Khả năng active health check phụ thuộc phiên bản và module Nginx được dùng. Một số tính năng health check chủ động thuộc Nginx Plus hoặc module bên ngoài; không nên giả định mọi bản Nginx OSS đều có cùng chức năng. Có thể kết hợp orchestrator/service discovery hoặc công cụ giám sát để loại backend.

## 19. Ví dụ API gateway định tuyến theo path

Giả sử một hostname công khai có ba API:

| Path | Backend | Chính sách |
|---|---|---|
| /users/ | User Service | Xác thực token, giới hạn theo user |
| /orders/ | Order Service | Xác thực và kiểm tra quyền đơn hàng |
| /payments/ | Payment Service | Xác thực mạnh, idempotency key và audit |

Gateway có thể định tuyến theo path, nhưng service vẫn chịu trách nhiệm kiểm tra quyền trên dữ liệu của mình.

Một request:

    POST /orders/123/cancel
          |
          v
    API Gateway
      - kiểm tra token
      - áp dụng rate limit
      - gắn request ID
          |
          v
    Order Service
      - kiểm tra quyền sở hữu đơn 123
      - kiểm tra trạng thái đơn
      - thực hiện nghiệp vụ
          |
          v
    Response

Nếu gateway chỉ xác minh token mà không kiểm tra quyền sở hữu tài nguyên ở Order Service, người dùng có thể thử thay ID để truy cập đơn hàng của người khác. Đây là lỗi authorization ở cấp đối tượng.

## 20. Xử lý sự cố và failure scenarios

### 20.1. Một backend bị lỗi

1. Health check hoặc passive signal phát hiện lỗi.
2. Load balancer đánh dấu backend unhealthy.
3. Request mới được gửi đến backend còn khỏe.
4. Hệ thống cảnh báo nếu capacity còn lại không đủ.
5. Sau khi backend phục hồi, slow start hoặc threshold tránh đưa tải trở lại quá nhanh.

Nếu chỉ còn một backend khỏe, tải tăng có thể làm backend đó cũng quá tải. Failover không thay thế capacity planning.

### 20.2. Proxy bị lỗi

Nếu proxy là điểm vào duy nhất, proxy có thể trở thành single point of failure. Các cách giảm rủi ro:

- Chạy nhiều proxy instance ở các failure domain khác nhau.
- Dùng load balancer hoặc DNS/anycast phù hợp để đưa client đến instance khỏe.
- Giữ cấu hình và certificate đồng bộ.
- Kiểm thử failover và quá trình rollout.
- Theo dõi capacity khi một instance mất.

Nhiều proxy instance nhưng cùng phụ thuộc một control plane, một zone hoặc một certificate store lỗi vẫn có thể tạo failure domain chung.

### 20.3. Backend chậm nhưng chưa lỗi

Backend vẫn trả response nhưng latency tăng. Nếu load balancer chỉ kiểm tra TCP connect, nó có thể tiếp tục gửi request đến backend chậm.

Có thể kết hợp latency metrics, passive health, outlier detection, concurrency limit và circuit breaker. Cần tránh loại backend chỉ vì một spike ngắn.

### 20.4. Retry storm

Khi một backend lỗi, nhiều proxy hoặc client cùng retry, tạo thêm request vào backend còn lại. Tải tăng làm backend còn lại chậm, dẫn đến retry tiếp và có thể gây cascading failure.

Giảm rủi ro bằng:

- Giới hạn retry và tổng deadline.
- Exponential backoff cùng jitter.
- Retry budget theo tỷ lệ traffic.
- Circuit breaker và load shedding.
- Không retry request không an toàn nếu thiếu idempotency.

### 20.5. Gateway trở thành bottleneck

Gateway xử lý mọi request nên có thể bị giới hạn bởi CPU TLS, parsing, logging đồng bộ, policy engine hoặc aggregation.

Đo từng giai đoạn, scale gateway theo capacity, giảm công việc đồng bộ trên request path và tránh đưa logic nghiệp vụ nặng vào gateway.

## 21. Các mô hình triển khai phổ biến

### 21.1. Edge reverse proxy

Một nhóm reverse proxy nhận toàn bộ traffic Internet, kết thúc TLS, áp dụng WAF/rate limit rồi chuyển request vào mạng dịch vụ.

Phù hợp khi cần một điểm kiểm soát inbound tập trung. Cần bảo vệ proxy khỏi quá tải và tránh để backend bị truy cập trực tiếp ngoài chính sách.

### 21.2. API gateway trước microservices

Một API gateway nhận request từ web/mobile/partner rồi route đến nhiều microservice. Gateway có thể cung cấp auth chung, quota và version routing.

Phù hợp khi có nhiều API và cần chính sách truy cập nhất quán. Cần giữ gateway đủ mỏng, tránh biến nó thành nơi chứa toàn bộ logic nghiệp vụ.

### 21.3. Internal load balancing

Service A gọi Service B thông qua internal load balancer hoặc service discovery. Traffic không nhất thiết đi qua edge proxy công khai.

Mô hình này giúp phân phối tải nội bộ và triển khai service-to-service. Cần có identity, authorization và observability cho traffic nội bộ.

### 21.4. Service mesh

Service mesh thường dùng proxy sidecar hoặc ambient data plane để xử lý traffic service-to-service, mTLS, telemetry và policy. Control plane phân phối cấu hình và identity.

Service mesh có thể dùng các proxy như Envoy ở data plane, nhưng không đồng nghĩa mọi API gateway đều là service mesh. Gateway thường quản lý north-south traffic hoặc API entry point; mesh tập trung vào giao tiếp east-west giữa các service, dù ranh giới triển khai có thể chồng lấn.

## 22. Chọn giải pháp phù hợp

| Nhu cầu | Thành phần thường cân nhắc |
|---|---|
| Kiểm soát client truy cập Internet | Forward proxy |
| Ẩn backend và kết thúc TLS inbound | Reverse proxy |
| Chia request giữa nhiều backend HTTP | L7 load balancer / reverse proxy |
| Phân phối TCP/UDP flow không cần hiểu HTTP | L4 load balancer |
| Xác thực, quota, versioning và routing API | API gateway |
| Giao tiếp nội bộ có mTLS và telemetry nhất quán | Service mesh hoặc internal proxy |
| Cache nội dung công khai | CDN hoặc reverse proxy cache |

Khi lựa chọn, xem xét số lượng protocol, mức độ cần đọc nội dung request, latency budget, yêu cầu bảo mật, khả năng vận hành, health discovery, khả năng mở rộng và chi phí.

## 23. Thực hành: xây dựng đường đi request

Thiết kế một dịch vụ web có hostname công khai, hai instance backend và một API nội bộ.

### Phần A — Vẽ kiến trúc

1. Vẽ client, DNS, reverse proxy/load balancer và hai backend.
2. Thêm API gateway nếu có nhiều nhóm API.
3. Đánh dấu nơi kết thúc TLS và nơi tạo TLS upstream.
4. Đánh dấu ranh giới mạng công khai và mạng nội bộ.
5. Chỉ ra đường health check và đường metrics/logging.

### Phần B — Chọn thuật toán

1. Dùng round robin khi backend có capacity gần nhau và request tương tự.
2. Thử weighted round robin nếu một backend có capacity lớn hơn.
3. Thử least connections nếu workload có kết nối dài.
4. Thử consistent hashing nếu cần affinity hoặc cache locality.
5. Ghi rõ trade-off và trường hợp thuật toán không phù hợp.

### Phần C — Thiết kế failure handling

1. Đặt active health check và threshold.
2. Xác định thời gian timeout connect, response và tổng deadline.
3. Chỉ retry lỗi an toàn, giới hạn số lần và dùng backoff.
4. Định nghĩa draining khi rollout.
5. Xác định hành vi khi toàn bộ backend unhealthy.

### Phần D — Bảo mật và identity

1. Chỉ cho backend nhận traffic từ proxy được phép.
2. Xóa/ghi lại forwarding headers tại proxy biên.
3. Cấu hình trusted proxy chain.
4. Xác minh certificate upstream nếu dùng TLS.
5. Xác thực và authorization tại gateway và service theo trách nhiệm.
6. Giới hạn request body, header, connection và rate.

### Phần E — Kiểm thử

- Gửi request bình thường và xác nhận backend được chọn.
- Dừng một backend rồi quan sát health state và traffic.
- Tăng latency backend để quan sát timeout/outlier.
- Gửi header X-Forwarded-For giả và kiểm tra proxy có ghi đè đúng không.
- Kiểm tra request có thể retry mà không tạo thao tác trùng.
- Theo dõi access log, metrics và trace qua nhiều chặng.

## 24. Những nhầm lẫn thường gặp

- **Forward proxy và reverse proxy không được phân biệt bằng phần mềm.** Vai trò phụ thuộc proxy đại diện cho client hay backend.
- **API gateway không phải default network gateway.** Một bên hiểu giao thức ứng dụng, bên kia chuyển packet ở tầng IP.
- **Load balancer không nhất thiết là L7 reverse proxy.** L4 có thể phân phối TCP/UDP flow mà không giải mã HTTP.
- **L4 không thể route theo path HTTP khi không giải mã nội dung.** Nó thường chọn backend ở mức flow/connection.
- **Round robin không cân bằng thời gian xử lý.** Nó chỉ luân phiên lựa chọn backend.
- **Least connections không đo chính xác CPU.** Một connection có thể nhàn rỗi hoặc rất nặng.
- **Health check thành công không chứng minh mọi API hoạt động tốt.** Probe cần phản ánh đúng mục tiêu và không tạo dependency cascade.
- **TLS termination không đồng nghĩa TLS đầu cuối.** Có thể cần re-encryption hoặc mTLS ở chặng upstream.
- **X-Forwarded-For không tự đáng tin.** Backend chỉ nên tin metadata từ proxy chain được xác minh.
- **Sticky session không thay thế lưu trạng thái dùng chung.** Backend lỗi có thể làm mất session cục bộ.
- **Retry không phải lúc nào cũng an toàn.** Request đã được xử lý có thể bị thực hiện lặp.
- **Cache có thể làm lộ dữ liệu nếu cache key không xét danh tính.** Response riêng tư cần chính sách rõ ràng.
- **Thêm gateway không tự động tăng độ sẵn sàng.** Gateway có thể trở thành bottleneck hoặc single point of failure.
- **Proxy không thay thế authorization ở service.** Service phải kiểm tra quyền trên tài nguyên nó sở hữu.

## 25. Tự kiểm tra

1. Forward proxy đại diện cho ai và reverse proxy đại diện cho ai?
2. Vì sao client thường không cần biết địa chỉ backend khi dùng reverse proxy?
3. API gateway khác default network gateway như thế nào?
4. Load balancing khác reverse proxy ở bản chất chức năng nào?
5. L4 và L7 load balancing khác nhau về thông tin định tuyến ra sao?
6. Round robin và weighted round robin phù hợp với loại backend nào?
7. Vì sao least connections không phải metric hoàn hảo cho tải backend?
8. Consistent hashing hỗ trợ cache locality và affinity như thế nào?
9. Health check chủ động và thụ động khác nhau ra sao?
10. Draining giúp triển khai backend mới an toàn như thế nào?
11. TLS termination khác re-encryption và TLS passthrough ở đâu?
12. Vì sao backend không nên tin mọi giá trị X-Forwarded-For?
13. Retry có thể tạo duplicate operation và retry storm như thế nào?
14. Circuit breaker khác health check như thế nào?
15. Cache key và Vary ảnh hưởng tính riêng tư của response ra sao?
16. Request smuggling và SSRF có thể phát sinh ở proxy/gateway như thế nào?
17. Cần đo những metrics nào để xác định proxy hay backend là bottleneck?
18. Khi nào nên dùng API gateway, internal load balancer hoặc service mesh?

Khi trả lời được các câu hỏi này, người học có thể mô tả đường đi của request qua proxy và gateway, chọn cơ chế cân bằng tải theo đặc điểm workload, giải thích health check/TLS/trust proxy, và thiết kế timeout, retry, cache cùng chính sách bảo mật phù hợp cho một hệ thống dịch vụ.

