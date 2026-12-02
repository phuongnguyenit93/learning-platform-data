# Xử lý HTTP, gRPC, WebSocket và các kết nối tồn tại lâu

## 1. Vì sao traffic routing phải hiểu giao thức?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Khi triển khai các chiến lược này, một câu hỏi quan trọng là request hoặc kết nối đang đi qua hệ thống sẽ được xử lý ra sao nếu backend thay đổi trong lúc phát hành.

HTTP request ngắn, gRPC unary call, gRPC streaming và WebSocket có vòng đời khác nhau. Một proxy có thể chọn backend khi mở kết nối TCP, khi nhận từng HTTP request hoặc khi tạo từng stream. Nếu nhóm chỉ thay đổi danh sách Pod mà không hiểu điểm chọn backend, kết nối cũ có thể tiếp tục dùng phiên bản cũ sau cutover; kết nối mới có thể bị lỗi trong lúc backend đang drain; retry có thể gửi một thao tác tới backend khác và gây side effect lặp.

Bài học này tập trung vào cách định tuyến và quản lý vòng đời của:

- HTTP/1.1 với connection reuse và keep-alive.
- HTTP/2 với nhiều stream trên một kết nối.
- gRPC unary và streaming dựa trên HTTP/2.
- WebSocket sau HTTP Upgrade hoặc cơ chế tương đương được hỗ trợ.
- TCP connection pool và các tác vụ có thời gian xử lý dài.

Sau bài học, người học có thể:

1. Phân biệt định tuyến ở Layer 4 và Layer 7.
2. Giải thích sự khác nhau giữa TCP keepalive, HTTP persistent connection và HTTP/2 multiplexing.
3. Xác định khi nào load balancing diễn ra theo kết nối, request hoặc stream.
4. Thiết kế timeout, connection pool, retry và session affinity phù hợp với từng giao thức.
5. Drain HTTP, gRPC và WebSocket an toàn khi rollout hoặc rollback.
6. Quan sát backend/version thực tế bằng log, metric và trace.
7. Kiểm thử hành vi của kết nối đang mở khi traffic chuyển từ stable sang candidate.

## 2. Định tuyến Layer 4 và Layer 7

### 2.1. Layer 4: chọn đường theo kết nối mạng

Layer 4 routing hoạt động dựa trên thông tin tầng vận chuyển như địa chỉ IP, port và giao thức TCP/UDP. Một load balancer Layer 4 thường chọn backend khi thiết lập luồng kết nối. Sau khi kết nối được gắn với backend, các byte tiếp theo của kết nối tiếp tục đi tới backend đó cho đến khi kết nối đóng hoặc bị ngắt.

Ví dụ, Kubernetes Service kiểu ClusterIP thường cung cấp một địa chỉ ảo và chuyển tiếp kết nối tới một Pod endpoint phù hợp. Cơ chế cụ thể có thể là kube-proxy iptables, IPVS hoặc một data plane thay thế. Với luồng TCP thông thường, việc chọn Pod diễn ra ở cấp kết nối; Service không tự hiểu từng HTTP request bên trong một kết nối keep-alive.

Layer 4 phù hợp khi:

- Cần chuyển tiếp TCP/UDP mà không cần phân tích HTTP.
- Muốn giữ TLS passthrough và để backend tự kết thúc TLS.
- Ứng dụng dùng giao thức riêng trên TCP.
- Cần giảm chi phí xử lý ở proxy hoặc muốn tránh giải mã TLS tại điểm vào.

Giới hạn là Layer 4 không thể tự định tuyến theo HTTP path, method, header, cookie hoặc nội dung gRPC. Nó cũng không thể phân phối từng HTTP request trên cùng một TCP connection tới các backend khác nhau.

### 2.2. Layer 7: chọn backend theo ngữ nghĩa ứng dụng

Layer 7 proxy hiểu giao thức ứng dụng. Với HTTP, proxy có thể đọc host, path, method, header, cookie và một số thuộc tính khác để quyết định backend. Khi kết thúc TLS tại proxy, proxy có thể phân tích HTTP rồi mở kết nối upstream riêng tới ứng dụng.

Ví dụ:

- `/api/catalog` tới nhóm catalog.
- `/api/payment` tới nhóm payment.
- Request có header `X-Release: canary` hoặc cookie cohort tới candidate.
- Một tỷ lệ request được chia giữa stable và canary.
- gRPC được định tuyến theo authority hoặc service/method khi proxy hỗ trợ hiểu gRPC.

Layer 7 có thể ra quyết định ở cấp request hoặc stream, nhưng điều này phụ thuộc giao thức và cách cấu hình proxy. Với HTTP/2, proxy có thể nhận nhiều stream trên một kết nối client và định tuyến từng stream tới upstream. Tuy nhiên, một proxy chỉ hoạt động như TCP pass-through vẫn giữ hành vi chọn backend theo kết nối.

| Đặc điểm | Layer 4 | Layer 7 |
|---|---|---|
| Đơn vị thường chọn backend | Kết nối TCP/UDP | HTTP request, HTTP/2 stream hoặc kết nối tùy proxy |
| Hiểu HTTP path/header | Không | Có khi proxy kết thúc và phân tích HTTP |
| TLS passthrough | Có | Không thể phân tích nội dung HTTP được mã hóa nếu không kết thúc TLS |
| Traffic splitting theo request | Không trực tiếp | Có thể hỗ trợ |
| Sticky session theo cookie | Không | Có thể hỗ trợ |
| WebSocket | Chuyển tiếp luồng TCP sau khi kết nối được thiết lập | Có thể xử lý HTTP Upgrade rồi giữ tunnel |
| gRPC | Chuyển tiếp TCP; thường chọn backend theo connection | Có thể định tuyến theo HTTP/2 stream nếu hỗ trợ |

Không nên mặc định mọi Ingress hoặc load balancer đều có đầy đủ khả năng Layer 7. Cần xác minh loại controller, chế độ TLS, giao thức upstream, cấu hình timeout và khả năng drain cụ thể.

### 2.3. TLS termination ảnh hưởng tới routing

Nếu TLS được kết thúc ở load balancer hoặc gateway, thành phần đó có thể đọc HTTP và định tuyến theo path/header. Nếu TLS được chuyển tiếp nguyên vẹn tới backend, proxy trung gian chỉ thấy metadata mạng hoặc một phần metadata handshake như SNI, không thấy nội dung HTTP đã mã hóa.

Một số hệ thống dùng TLS passthrough để giữ xác thực đầu cuối; đổi lại, routing theo HTTP path hoặc gRPC method ở điểm trung gian sẽ không khả dụng nếu không có một lớp giải mã khác.

Cần ghi rõ TLS được kết thúc ở đâu:

1. Client → cloud load balancer.
2. Cloud load balancer → ingress/gateway.
3. Ingress/gateway → Pod.
4. Pod → dependency nội bộ.

Mỗi chặng có thể dùng TLS riêng. Khi cấu hình HTTP/2 hoặc gRPC, phải bảo đảm giao thức ALPN, TLS và HTTP version được hỗ trợ nhất quán trên từng chặng.

## 3. HTTP/1.1: request ngắn và persistent connection

### 3.1. Một TCP connection có thể phục vụ nhiều request

HTTP/1.1 thường dùng persistent connection để tái sử dụng TCP connection cho nhiều request tuần tự. Client không cần bắt tay TCP và TLS lại cho mỗi request. Đây là cách giảm độ trễ và tải trên server.

Một trình duyệt hoặc HTTP client có thể mở connection tới gateway; gateway mở connection upstream tới một Pod. Nhiều request tiếp theo có thể dùng lại cặp connection đó. Nếu gateway định tuyến ở cấp kết nối upstream, các request trên connection có thể tiếp tục tới cùng Pod dù tỷ lệ backend đã thay đổi.

Điều này tạo ra một khác biệt quan trọng:

- **Đổi backend cho kết nối mới:** ảnh hưởng tới connection được mở sau khi route mới có hiệu lực.
- **Đổi backend cho request mới:** cần proxy có khả năng chọn upstream cho từng request hoặc đóng/drain connection cũ theo chính sách.
- **Kết nối đang xử lý request:** không nên bị ngắt giữa chừng nếu có thể để request hoàn tất trong giới hạn timeout.

Header `Connection: keep-alive` thường không cần khai báo trong HTTP/1.1 vì persistent connection là mặc định. `Connection: close` có thể yêu cầu đóng kết nối sau response. Các proxy có thể quản lý connection pooling riêng và không nhất thiết giữ nguyên mọi header connection hop-by-hop.

### 3.2. Phân biệt HTTP keep-alive và TCP keepalive

Hai khái niệm này thường bị nhầm:

| Cơ chế | Mục đích | Lớp hoạt động |
|---|---|---|
| HTTP persistent connection / keep-alive | Tái sử dụng một kết nối cho nhiều HTTP request | HTTP |
| TCP keepalive probes | Kiểm tra một TCP connection lâu không có dữ liệu có còn tồn tại hay không | TCP / hệ điều hành |

TCP keepalive không đồng nghĩa với việc gửi HTTP request định kỳ và không bảo đảm ứng dụng vẫn khỏe. Một TCP connection có thể còn sống trong khi tiến trình phía server bị treo hoặc không xử lý request. Ngược lại, HTTP client có thể đóng persistent connection dù TCP keepalive chưa từng được sử dụng.

Vì vậy, health check ứng dụng, HTTP idle timeout và TCP keepalive cần được thiết kế riêng theo mục đích.

### 3.3. Timeout cho HTTP request

Một request có thể chịu nhiều loại timeout khác nhau:

- **Connect timeout:** thời gian tối đa để thiết lập kết nối tới upstream.
- **TLS handshake timeout:** thời gian tối đa cho quá trình bắt tay TLS.
- **Request/header timeout:** thời gian chờ client gửi đủ request hoặc header.
- **Response/header timeout:** thời gian chờ backend bắt đầu trả response.
- **Request timeout:** giới hạn tổng thời gian xử lý request.
- **Idle timeout:** thời gian một connection không có hoạt động trước khi bị đóng.
- **Keep-alive timeout:** thời gian giữ connection chờ request tiếp theo.

Các timeout nằm ở nhiều tầng: client, gateway, load balancer, service mesh, server và dependency. Nếu timeout của proxy ngắn hơn thời gian xử lý hợp lệ của ứng dụng, request có thể bị cắt dù backend vẫn đang làm việc. Nếu timeout quá dài, connection treo có thể chiếm socket và tài nguyên.

Nên xây dựng ngân sách timeout từ ngoài vào trong. Ví dụ, client timeout cần đủ dài để nhận phản hồi hợp lệ, gateway timeout phải tương thích với thời gian xử lý được phép, còn dependency timeout cần ngắn hơn deadline còn lại của request. Đặt một timeout duy nhất cho tất cả loại request thường không phù hợp.

## 4. HTTP/2: nhiều stream trên một kết nối

### 4.1. Multiplexing thay đổi cách hiểu về load balancing

HTTP/2 cho phép nhiều stream đồng thời trên cùng một TCP connection. Mỗi stream có thể đại diện cho một request/response độc lập. Client có thể gửi nhiều request song song mà không cần mở một TCP connection riêng cho mỗi request.

Khi client kết nối tới một Layer 7 proxy, proxy có thể nhận nhiều stream và định tuyến từng stream tới backend. Nhưng nếu Layer 4 load balancer chọn một Pod cho TCP connection trước khi HTTP/2 được phân tích, tất cả stream trên connection đó đều đi qua cùng backend.

Điều này đặc biệt quan trọng với gRPC vì một channel có thể giữ HTTP/2 connection lâu và phát nhiều RPC qua connection đó. Tăng số replica không bảo đảm mọi Pod nhận request đều nhau nếu phần lớn client chỉ mở một vài connection dài.

### 4.2. HTTP/2 connection coalescing và connection reuse

Client có thể tái sử dụng connection theo các quy tắc của HTTP/2 và TLS. Vì thế, số TCP connection không nhất thiết tương đương số request, số user hoặc số RPC. Một metric chỉ đếm connection có thể che khuất mức tải request thực tế.

Khi đánh giá traffic splitting, cần theo dõi ít nhất:

- Số connection đang mở.
- Số stream đang hoạt động.
- Request/RPC trên mỗi backend.
- Thời gian xử lý stream.
- Số stream bị reset hoặc lỗi.
- Phân bố theo release/version.

### 4.3. GOAWAY và graceful connection drain

Khi server HTTP/2 cần ngừng nhận công việc mới, cơ chế GOAWAY cho phép server báo cho peer rằng connection đang được đóng một cách có kiểm soát. Client có thể ngừng mở stream mới trên connection đó và thiết lập connection khác nếu cần.

GOAWAY không tự hoàn tất mọi RPC hoặc bảo đảm client retry mọi request. Stream đang hoạt động cần được xử lý theo deadline. Retry còn phụ thuộc chính sách client, loại RPC và tính an toàn của thao tác.

Với proxy, cần xác minh hành vi drain của cả hai phía:

- Client connection tới proxy.
- Proxy upstream connection tới backend.
- Các stream đang hoạt động ở từng chặng.
- Timeout tối đa trước khi proxy đóng connection.

Không phải mọi load balancer đều phát GOAWAY hoặc drain HTTP/2 giống nhau. Hãy kiểm tra tài liệu và log của proxy/controller thực tế.

## 5. gRPC: unary, server streaming, client streaming và bidirectional streaming

gRPC thường chạy trên HTTP/2. Mỗi RPC được truyền trong một HTTP/2 stream và có metadata riêng. Có bốn kiểu giao tiếp phổ biến:

| Kiểu RPC | Mô tả | Đặc điểm routing |
|---|---|---|
| Unary | Một request, một response | Thường có thời lượng ngắn; có thể retry nếu hợp đồng cho phép |
| Server streaming | Client gửi một request, server gửi nhiều message | Stream có thể tồn tại lâu và gắn với một backend |
| Client streaming | Client gửi nhiều message, server trả một response | Backend phải giữ trạng thái stream tới khi kết thúc |
| Bidirectional streaming | Hai phía gửi message độc lập trong cùng RPC | Kết nối và stream có thể kéo dài; cần drain có kiểm soát |

### 5.1. Vì sao gRPC có thể bị dồn tải vào ít Pod?

Một gRPC client thường tạo channel, channel quản lý một hoặc nhiều HTTP/2 connection. Nếu load balancer Layer 4 chọn backend khi connection được tạo, mọi RPC trên connection đó có thể đi tới cùng Pod. Một số client tạo nhiều subchannel hoặc connection; phân bố phụ thuộc resolver, load balancing policy và cấu hình client.

Nếu một số ít client có lưu lượng lớn, một Pod có thể nhận nhiều RPC hơn các Pod khác. Cách xử lý có thể gồm:

- Dùng L7 proxy hiểu HTTP/2 và cân bằng theo stream/RPC.
- Cấu hình client-side load balancing nếu kiến trúc cho phép.
- Quản lý số connection/channel hợp lý.
- Theo dõi request/RPC count và thời gian xử lý thay vì chỉ đếm TCP connection.
- Tránh mở quá nhiều connection một cách thiếu kiểm soát, vì điều đó làm tăng socket, TLS handshake và tải proxy.

### 5.2. Deadline, cancellation và retry

gRPC client có thể đặt deadline cho RPC. Deadline giới hạn thời gian client chờ kết quả; khi hết hạn, client nhận trạng thái deadline exceeded. Server nên quan sát cancellation/deadline và dừng công việc không còn cần thiết nếu có thể.

Retry cần thận trọng:

- Retry chỉ phù hợp khi lỗi thuộc loại có thể retry và còn ngân sách deadline.
- Không tự động retry thao tác có side effect nếu chưa có idempotency key hoặc cơ chế deduplication.
- Retry nhiều lần ở client, proxy và service có thể khuếch đại tải khi backend đang lỗi.
- Streaming RPC thường không thể retry toàn bộ một cách trong suốt sau khi đã trao đổi message; ứng dụng cần thiết kế resume hoặc checkpoint nếu nghiệp vụ yêu cầu.

Hãy phân biệt lỗi transport, lỗi HTTP và gRPC status. Một proxy có thể trả HTTP 503 trước khi request được xử lý bởi ứng dụng; một ứng dụng có thể trả gRPC status trong HTTP response hợp lệ. Dashboard chỉ nhìn HTTP status có thể không phản ánh đầy đủ lỗi RPC.

### 5.3. Drain gRPC server

Khi một Pod gRPC chuẩn bị kết thúc, server nên ngừng nhận RPC mới và cho RPC đang hoạt động hoàn tất trong thời hạn. Nhiều thư viện gRPC có API graceful shutdown/stop để bắt đầu quá trình này; tên API và hành vi cụ thể phụ thuộc ngôn ngữ/runtime.

Một trình tự hợp lý:

1. Đánh dấu Pod không còn nhận traffic mới bằng readiness/drain state.
2. Cho EndpointSlice và proxy có thời gian hội tụ.
3. Gọi cơ chế graceful stop của gRPC server để từ chối RPC mới trên listener.
4. Chờ RPC đang chạy hoàn tất trong deadline.
5. Nếu hết thời gian, đóng các RPC còn lại theo chính sách.
6. Thoát tiến trình trước khi hết termination grace period.

Không chỉ dựa vào readiness. Readiness giúp loại endpoint khỏi đường định tuyến mới, nhưng client hoặc proxy có thể vẫn giữ connection HTTP/2 cũ. Graceful stop và GOAWAY ở lớp giao thức giúp xử lý connection/stream đang tồn tại.

## 6. WebSocket: HTTP Upgrade rồi trở thành kết nối hai chiều

### 6.1. Handshake và vòng đời kết nối

Trong WebSocket truyền thống trên HTTP/1.1, client gửi request Upgrade. Server chấp nhận bằng response `101 Switching Protocols`, sau đó kết nối trở thành kênh hai chiều lâu dài. Các message tiếp theo không còn là những HTTP request độc lập theo cách thông thường.

Điều này có nghĩa là backend được chọn trong quá trình handshake thường tiếp tục giữ WebSocket cho tới khi kết nối đóng. Thay đổi routing rule sau handshake không tự di chuyển một WebSocket đang mở sang Pod khác.

Một WebSocket có thể sống vài phút hoặc nhiều giờ. Nếu backend bị xóa trong rollout, client có thể nhận close frame bất ngờ hoặc connection reset. Ứng dụng cần có chiến lược reconnect và khôi phục trạng thái phù hợp.

HTTP/2 có cơ chế mở rộng để chạy WebSocket qua extended CONNECT, nhưng khả năng hỗ trợ phụ thuộc client, proxy và server. Không nên giả định mọi ingress hoặc load balancer hỗ trợ WebSocket trên HTTP/2 chỉ vì nó hỗ trợ HTTP/2 cho request thông thường.

### 6.2. Idle timeout và heartbeat

Một kết nối không truyền dữ liệu trong thời gian dài có thể bị đóng bởi proxy, NAT, firewall hoặc load balancer. Các lớp này có thể có idle timeout khác nhau.

Ứng dụng có thể gửi WebSocket Ping/Pong hoặc heartbeat ở tầng ứng dụng để phát hiện kết nối mất và giữ kết nối hoạt động nếu hạ tầng cho phép. Chu kỳ heartbeat phải ngắn hơn idle timeout nhỏ nhất trên đường đi, có biên an toàn; nhưng không nên quá dày vì sẽ tạo tải không cần thiết.

Cần phân biệt:

- WebSocket Ping/Pong: frame của giao thức WebSocket.
- TCP keepalive: probe ở tầng TCP do hệ điều hành quản lý.
- Heartbeat ứng dụng: message do ứng dụng định nghĩa, có thể chứa trạng thái hoặc sequence number.

Một heartbeat thành công chứng minh kết nối có thể trao đổi dữ liệu, nhưng không nhất thiết chứng minh backend hoàn thành được mọi tác vụ nghiệp vụ.

### 6.3. Drain và reconnect WebSocket

Một cách triển khai an toàn là thông báo trước cho client rằng server sắp bảo trì hoặc kết thúc kết nối. Client có thể kết thúc có kiểm soát, chờ một khoảng ngẫu nhiên rồi kết nối lại. Backend cần hỗ trợ resume hoặc đồng bộ lại trạng thái nếu người dùng không được phép mất message.

Quy trình drain có thể gồm:

1. Đánh dấu backend không nhận WebSocket mới.
2. Gửi thông báo ứng dụng tới client về thời điểm reconnect.
3. Cho client đóng kết nối sạch bằng close frame phù hợp.
4. Theo dõi số connection còn lại và thời gian sống của connection.
5. Sau deadline, đóng connection còn lại.
6. Client reconnect tới endpoint và backend hiện tại.
7. Xác minh session, subscription và trạng thái message được khôi phục.

Không nên dựa vào việc đổi Service selector để chuyển WebSocket đang mở. Cần thiết kế reconnect hoặc một lớp session/broker dùng chung để client có thể tiếp tục ở backend khác.

## 7. Connection pool, session affinity và phân phối tải

### 7.1. Connection pool phía client và proxy

Connection pool giảm chi phí tạo kết nối nhưng cũng làm backend selection kéo dài. Một pool có thể giữ nhiều connection tới Pod cũ và tiếp tục sử dụng chúng sau khi routing rule thay đổi.

Cần cân nhắc:

- Max connections: số connection tối đa tới mỗi upstream.
- Max requests per connection: giới hạn số request được gửi trên một connection.
- Max connection age: tuổi tối đa trước khi chủ động thay connection.
- Idle timeout: thời gian connection không hoạt động trước khi đóng.
- Connection drain: ngừng cấp request mới và chờ request hiện tại hoàn tất.
- Pool warm-up: cách tạo connection mới mà không gây đột biến tải.

Nếu đặt max connection age quá ngắn, hệ thống có thể tạo nhiều TLS handshake và connection churn. Nếu quá dài, traffic có thể tiếp tục bám vào một backend trong thời gian dài. Chọn giá trị dựa trên lưu lượng, giới hạn proxy và yêu cầu cutover.

### 7.2. Session affinity khác connection stickiness

Session affinity gắn một người dùng hoặc session với backend dựa trên cookie, source IP hoặc key. Connection stickiness giữ các request trên một kết nối đi tới cùng backend. Hai cơ chế có thể cùng tồn tại nhưng không đồng nhất.

| Cơ chế | Khóa định danh | Tác động |
|---|---|---|
| Source IP affinity | IP nguồn | Nhiều người dùng sau NAT có thể bị gom vào cùng backend |
| Cookie affinity | Cookie do gateway/server cấp | Có thể giữ một session ở backend qua nhiều connection |
| Header/token routing | Header hoặc thuộc tính request | Có thể chọn cohort hoặc tenant nếu được cấu hình an toàn |
| Connection stickiness | TCP/HTTP2 connection | Các request/stream trên connection có thể cùng đi tới backend |

Sticky session giúp ứng dụng lưu state trong bộ nhớ dễ hoạt động hơn nhưng làm giảm khả năng phân phối đều và có thể khiến người dùng tiếp tục ở phiên bản cũ sau cutover. Nếu cần chuyển phiên bản, phải xác định affinity có bị xóa, hết hạn hoặc bỏ qua trong giai đoạn release không.

### 7.3. Retry và tải trùng

Retry có thể giúp request vượt qua một backend lỗi, nhưng cần phân biệt request chưa được xử lý với request đã commit side effect nhưng response bị mất. Ví dụ, client gửi lệnh tạo đơn; server tạo đơn thành công rồi connection reset trước khi trả response. Client retry có thể tạo đơn thứ hai nếu không có idempotency key.

Các nguyên tắc:

- Chỉ retry các lỗi và phương thức được định nghĩa an toàn.
- Đặt retry budget và giới hạn số lần retry.
- Dùng exponential backoff cùng jitter.
- Không retry vô hạn hoặc retry đồng thời ở nhiều tầng mà không có tổng ngân sách.
- Dùng idempotency key/deduplication cho thao tác tạo giao dịch hoặc thay đổi trạng thái.
- Ghi nhận attempt number và request ID để phân biệt request gốc với retry.

Khi rollout, retry storm có thể làm candidate hoặc stable quá tải. Theo dõi retry rate và upstream connection error như guardrail.

## 8. Quản lý kết nối dài trong Kubernetes

### 8.1. Service không tự chuyển kết nối đang mở

Kubernetes Service cung cấp địa chỉ ổn định và chọn endpoint cho lưu lượng. Với TCP, lựa chọn backend thường gắn với connection. Khi selector thay đổi hoặc Pod bị loại khỏi EndpointSlice, connection mới sẽ dần dùng endpoint phù hợp theo data plane; connection đã được thiết lập không tự di chuyển sang Pod khác.

Điều này có các hệ quả:

- Request HTTP mới qua connection cũ có thể vẫn tới Pod cũ.
- gRPC stream và WebSocket có thể tiếp tục tồn tại trên Pod cũ.
- Xóa Pod có thể làm các connection này bị reset.
- Chỉ kiểm tra số endpoint mới không cho biết số connection cũ còn tồn tại.

### 8.2. Readiness, EndpointSlice và termination

Readiness probe xác định Pod có được xem là sẵn sàng nhận traffic mới hay không. Khi Pod bị xóa hoặc readiness thất bại, EndpointSlice được cập nhật theo trạng thái endpoint; proxy và node cần thời gian nhận thay đổi. Trong quá trình kết thúc, các trường `ready`, `serving` và `terminating` có ý nghĩa riêng; hành vi sử dụng chúng phụ thuộc consumer và phiên bản Kubernetes.

Readiness không đóng socket đang mở. Vì thế, cần kết hợp:

- Readiness để ngừng chọn endpoint cho traffic mới.
- Cơ chế drain ở ứng dụng/proxy để xử lý connection hiện tại.
- `terminationGracePeriodSeconds` để cấp thời gian thoát sạch.
- Shutdown handler để ngừng nhận việc mới và hoàn tất công việc đang chạy.
- Observability để xác nhận số request/stream/connection còn lại.

### 8.3. Ví dụ Deployment có thời gian graceful termination

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: realtime-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: realtime-api
  template:
    metadata:
      labels:
        app: realtime-api
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: app
          image: registry.example.com/realtime-api@sha256:REPLACE_WITH_FULL_DIGEST
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 1
~~~

Ví dụ đặt grace period 90 giây để minh họa một dịch vụ có kết nối lâu. Giá trị này phải dựa trên thời gian drain p95/p99 và giới hạn hạ tầng. Ứng dụng cần có shutdown handler để chuyển readiness sang false, ngừng nhận connection/request mới và chờ công việc đang chạy. Manifest này chưa tự tạo cơ chế drain; logic phải được triển khai trong ứng dụng hoặc proxy.

Khi Pod kết thúc, Kubernetes chạy lifecycle hook `preStop` nếu có trước khi gửi tín hiệu dừng thông thường tới container. Thời gian chạy hook nằm trong `terminationGracePeriodSeconds`, không phải khoảng thời gian cộng thêm. Nếu hook và graceful shutdown tiêu thụ hết grace period, container có thể bị kill trước khi connection dài hoàn tất.

Có thể dùng hook để gọi endpoint drain nội bộ hoặc chờ proxy hội tụ, nhưng cần đảm bảo endpoint/hành động có thật, idempotent và có timeout rõ ràng. Một lệnh sleep cố định không thay thế được việc đo propagation và connection drain.

### 8.4. Trình tự shutdown đề xuất

Một shutdown handler cho service có HTTP/gRPC/WebSocket có thể thực hiện theo trình tự:

1. Chuyển trạng thái readiness sang không sẵn sàng.
2. Ngừng nhận kết nối mới ở listener hoặc proxy theo cơ chế hỗ trợ.
3. Chờ EndpointSlice và routing layer có thời gian loại endpoint khỏi đường đi.
4. HTTP/1.1: ngừng nhận request mới trên connection cũ, hoàn tất response đang xử lý và đóng connection.
5. HTTP/2/gRPC: phát tín hiệu drain/GOAWAY, ngừng nhận stream mới và chờ RPC đang chạy.
6. WebSocket: thông báo client, chờ close/reconnect hoặc hết deadline.
7. Dừng worker và flush dữ liệu cần thiết.
8. Thoát tiến trình trước khi hết grace period.

Thứ tự chi tiết phụ thuộc framework và proxy. Nếu ứng dụng đóng listener quá sớm trước khi readiness/routing hội tụ, request mới có thể bị reset. Nếu giữ listener quá lâu mà không đánh dấu drain, proxy có thể tiếp tục gửi request tới Pod đang kết thúc.

## 9. Cấu hình timeout xuyên suốt đường đi

Một request có thể đi qua client, CDN, cloud load balancer, ingress/gateway, service mesh, Service và Pod. Mỗi lớp có timeout và giới hạn connection riêng.

| Tham số | Cần xác định | Rủi ro khi cấu hình sai |
|---|---|---|
| Connect timeout | Thời gian thiết lập upstream | Quá dài làm request treo; quá ngắn gây lỗi giả khi tải cao |
| Request/response timeout | Tổng hoặc một phần thời gian xử lý | Cắt request hợp lệ hoặc giữ tài nguyên quá lâu |
| Idle timeout | Khoảng không hoạt động tối đa | Đóng WebSocket/gRPC stream nếu heartbeat không phù hợp |
| Max connection age | Tuổi tối đa của connection | Quá dài gây bám backend; quá ngắn tạo churn |
| Drain timeout | Thời gian chờ connection/request cũ hoàn tất | Quá ngắn làm rớt request; quá dài kéo dài rollout |
| Keepalive interval | Khoảng giữa probe/heartbeat | Quá dày tạo tải; quá thưa không phát hiện connection chết kịp |
| Max concurrent streams | Số stream đồng thời trên HTTP/2 connection | Quá cao làm một backend bị dồn tải; quá thấp tăng connection |
| Max requests per connection | Số request trước khi đóng connection | Cần cân bằng giữa phân phối tải và chi phí tạo connection |

Nguyên tắc đặt timeout:

- Timeout ở lớp ngoài phải cho client đủ thời gian nhận kết quả, nhưng không nên dài vô hạn.
- Deadline của request nên được truyền hoặc suy giảm hợp lý qua các service call.
- Idle timeout của proxy không được ngắn hơn heartbeat cần thiết cho kết nối dài.
- Drain timeout phải phù hợp với thời gian xử lý hợp lệ dài nhất hoặc chính sách ngắt có kiểm soát.
- Grace period của Pod phải đủ cho hook, shutdown handler và drain; nhớ rằng các khoảng này dùng chung một ngân sách.
- Với nhiều lớp proxy, kiểm tra timeout nhỏ nhất trên toàn đường đi vì lớp đó có thể đóng connection trước các lớp còn lại.

Không có một con số timeout chung cho mọi HTTP, gRPC và WebSocket. Hãy phân nhóm endpoint theo đặc tính: API tương tác ngắn, upload/download dài, server streaming, WebSocket realtime và background RPC.

## 10. Quan sát và chẩn đoán traffic theo giao thức

### 10.1. Gắn phiên bản vào response và telemetry

Trong môi trường thử nghiệm, có thể trả về header hoặc metadata để nhận biết backend:

~~~text
X-Service-Version: 2.1.0
X-Release-Track: canary
~~~

Với gRPC, có thể gắn release/version vào response metadata hoặc log phía server. Với WebSocket, có thể ghi version trong handshake response hoặc message chào đầu tiên nếu hợp đồng ứng dụng cho phép.

Không dùng header chứa thông tin nhạy cảm. Không đưa user ID hoặc token vào metric label có cardinality cao.

### 10.2. Các chỉ số cần theo dõi

| Nhóm | HTTP | gRPC | WebSocket/kết nối dài |
|---|---|---|---|
| Traffic | Request/s, status code, bytes | RPC/s, method, status | Connection count, message/s |
| Latency | p50/p95/p99, TTFB | RPC duration, stream age | Connection age, message latency |
| Lỗi | 4xx/5xx, timeout, reset | gRPC status, deadline, cancel | Abnormal close, reconnect, heartbeat timeout |
| Drain | Request đang xử lý, keep-alive connection | Active RPC/stream, GOAWAY | Active socket, close reason |
| Tài nguyên | Socket, worker, CPU/memory | Concurrent streams, queue, memory | Connection memory, file descriptor, buffer |
| Routing | Backend/version, route | Backend per RPC/stream | Backend được chọn khi handshake |

### 10.3. Logs và traces

Một access log hữu ích nên có:

- Timestamp và request/trace ID.
- Protocol và HTTP version.
- Route, upstream cluster/backend.
- Release ID hoặc version của backend.
- Response status hoặc gRPC status.
- Duration, upstream connect time và response time.
- Retry attempt, reset reason hoặc termination reason nếu có.

Với kết nối dài, cần thêm connection ID, stream ID hoặc session ID đã được làm giả danh phù hợp để nối các sự kiện handshake, message, drain và close. Một log chỉ ghi thời điểm mở WebSocket sẽ không đủ để xác định vì sao connection bị đóng nhiều phút sau đó.

### 10.4. Dấu hiệu lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| HTTP request mới vẫn tới Pod cũ | Keep-alive hoặc upstream pool tái sử dụng connection | Xem backend theo request và tuổi connection |
| gRPC traffic lệch giữa Pod | Layer 4 cân bằng theo connection; ít channel dài | Đếm RPC theo backend, xem channel/subchannel và proxy mode |
| gRPC stream bị reset khi rollout | Pod bị kết thúc trước khi stream hoàn tất | Kiểm tra GOAWAY, graceful stop, drain timeout |
| WebSocket rớt hàng loạt | Pod bị xóa hoặc idle timeout của một lớp quá ngắn | Xem close code, reset, heartbeat và termination timeline |
| 502/503 khi rollout | Endpoint không sẵn sàng, proxy chưa hội tụ hoặc backend đóng listener sớm | Đối chiếu EndpointSlice, proxy log và readiness |
| Request bị thực hiện hai lần | Retry sau khi response mất nhưng side effect đã commit | Kiểm tra idempotency key và attempt log |
| Client reconnect liên tục | Timeout không khớp hoặc reconnect đồng loạt | Dùng backoff/jitter và điều chỉnh idle timeout |
| Một Pod quá tải dù replica đủ | Sticky session, connection pinning hoặc stream dài | Phân tích theo connection, stream và request |

## 11. Bài thực hành: drain HTTP, gRPC và WebSocket khi rollout

### Mục tiêu

Dựng một service thử nghiệm có endpoint HTTP, một gRPC method và một WebSocket endpoint. Chạy stable và candidate trên Kubernetes hoặc môi trường container tương đương. Trong khi client giữ kết nối và gửi request liên tục, thực hiện rollout để quan sát cách routing, drain và graceful shutdown ảnh hưởng từng giao thức.

### Chuẩn bị

- Một service trả về release/version ở response hoặc metadata.
- Một HTTP endpoint có thể gọi lặp.
- Một gRPC unary method và một streaming method.
- Một WebSocket endpoint có ping/pong hoặc heartbeat.
- Hai phiên bản stable và candidate có log phân biệt.
- Một Service hoặc gateway làm điểm vào ổn định.
- Công cụ quan sát Pod, EndpointSlice, request, stream và connection.
- Một chính sách timeout/grace period được ghi lại trước khi thử.

### Các bước

1. Deploy stable với ít nhất hai replica; xác nhận readiness và gửi request HTTP, gRPC, WebSocket.
2. Tạo HTTP client dùng persistent connection; gửi nhiều request liên tiếp qua cùng client.
3. Tạo gRPC channel và gọi unary RPC liên tục; mở thêm một streaming RPC kéo dài.
4. Mở WebSocket và gửi heartbeat định kỳ; ghi nhận backend/version của handshake.
5. Deploy candidate và xác nhận Pod Ready.
6. Thay route hoặc thực hiện rollout theo cơ chế đang thử; ghi thời điểm cấu hình được cập nhật.
7. Theo dõi HTTP request mới, RPC mới, stream đang mở và WebSocket hiện tại.
8. Kích hoạt shutdown một Pod stable; quan sát readiness, EndpointSlice, GOAWAY/graceful stop và connection close.
9. Ghi nhận request nào hoàn tất, request nào bị retry, stream nào bị reset và WebSocket client reconnect ra sao.
10. Thử một timeout ngắn hơn thời lượng stream để thấy tác động, sau đó điều chỉnh drain/grace period.
11. Diễn tập rollback về stable và xác nhận client có thể reconnect hoặc tiếp tục luồng nghiệp vụ.
12. Tổng hợp thời gian drain và đề xuất timeout phù hợp.

### Bảng ghi số liệu

| Chỉ số | HTTP | gRPC | WebSocket |
|---|---:|---:|---:|
| Connection mở trước rollout |  |  |  |
| Request/stream đang chạy lúc drain |  |  |  |
| Thời gian từ readiness false đến route ngừng chọn Pod |  |  |  |
| Thời gian request/stream cuối cùng hoàn tất |  |  |  |
| Số request/stream bị reset hoặc timeout |  |  |  |
| Số lần retry/reconnect |  |  |  |
| Backend/version sau reconnect |  |  |  |

### Câu hỏi phân tích

- HTTP request mới có tiếp tục tới Pod cũ qua connection keep-alive không?
- Một gRPC channel có thể dồn nhiều RPC tới một Pod trong trường hợp nào?
- GOAWAY ảnh hưởng tới stream hiện tại và RPC mới như thế nào?
- WebSocket có thể chuyển backend ngay sau khi Service selector đổi không?
- Idle timeout nào nhỏ nhất trên đường đi?
- Grace period có đủ cho hook và graceful shutdown không?
- Retry có thể tạo side effect trùng trong tình huống nào?
- Nếu một stream kéo dài lâu hơn drain deadline, chính sách xử lý nên là gì?
- Sau rollback, session và trạng thái ứng dụng có được khôi phục không?

### Tiêu chí hoàn thành

- Phân biệt được routing theo connection và routing theo request/stream.
- Có số liệu HTTP, gRPC và WebSocket trong cùng một rollout.
- Xác định được thời gian drain thực tế và nguyên nhân connection bị đóng.
- Có log hoặc trace nối được backend/version với từng request/stream.
- Diễn tập graceful shutdown, reconnect và rollback mà không tạo side effect trùng.
- Đề xuất được timeout và grace period dựa trên số đo, không chỉ dựa vào giá trị mặc định.

## 12. Checklist vận hành

### Trước rollout

- [ ] Xác định giao thức và loại connection của từng endpoint.
- [ ] Xác định load balancing diễn ra ở Layer 4, Layer 7, request hay stream.
- [ ] Xác định vị trí TLS termination và HTTP/2/gRPC support trên từng chặng.
- [ ] Ghi lại connect, request, idle, max-age và drain timeout.
- [ ] Kiểm tra session affinity và connection pool.
- [ ] Ứng dụng có readiness và shutdown handler phù hợp.
- [ ] gRPC server có cơ chế graceful stop/GOAWAY phù hợp runtime.
- [ ] WebSocket có heartbeat, close và reconnect strategy.
- [ ] Retry có giới hạn và thao tác có side effect được bảo vệ bằng idempotency.
- [ ] `terminationGracePeriodSeconds` đủ cho hook và drain.

### Trong rollout

- [ ] Theo dõi EndpointSlice và trạng thái backend.
- [ ] Quan sát request mới theo version/backend.
- [ ] Theo dõi active HTTP request, gRPC RPC/stream và WebSocket connection.
- [ ] Kiểm tra reset, timeout, retry, reconnect và status theo giao thức.
- [ ] Không kết thúc Pod khi còn công việc quan trọng chưa được xử lý.
- [ ] Nếu guardrail vi phạm, pause hoặc rollback theo runbook.

### Sau rollout

- [ ] Request mới tới phiên bản mục tiêu.
- [ ] Connection cũ đã drain hoặc đóng theo chính sách.
- [ ] Không có retry storm hoặc reconnect storm.
- [ ] Session, message và side effect được bảo toàn.
- [ ] p95/p99 latency, error rate và tài nguyên ổn định.
- [ ] Log/trace có thể xác định backend/version.
- [ ] Cửa sổ rollback và khả năng tương thích dữ liệu còn được bảo đảm.

## 13. Tự đánh giá

Người học hoàn thành bài khi có thể giải thích vì sao một HTTP request mới có thể vẫn đi tới Pod cũ qua kết nối persistent, vì sao gRPC channel có thể giữ nhiều RPC trên một HTTP/2 connection và vì sao WebSocket không thể tự chuyển backend sau handshake. Người học cần biết dùng readiness để điều khiển traffic mới, graceful shutdown để xử lý connection đang tồn tại và timeout phù hợp để tránh cắt request hợp lệ.

**Sai lầm cần tránh:** coi TCP keepalive và HTTP keep-alive là một; giả định Kubernetes Service cân bằng từng HTTP request; chỉ đếm TCP connection để đánh giá gRPC; xóa Pod ngay khi selector thay đổi; dùng idle timeout ngắn cho WebSocket; retry thao tác có side effect mà không có idempotency; hoặc cộng thời gian preStop ngoài termination grace period.

Kết quả cuối cùng là một kế hoạch routing và drain theo giao thức, có timeout, telemetry, hành vi retry/reconnect và tiêu chí hoàn tất. Khi những điều kiện này được kiểm soát, nhóm có thể phát hành phiên bản mới mà vẫn hiểu request, RPC và kết nối dài đang được xử lý ở đâu và khi nào có thể kết thúc backend cũ.

