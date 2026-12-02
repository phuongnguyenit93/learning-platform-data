# DNS, bộ cân bằng tải, proxy và cổng vào dịch vụ

Khi triển khai một ứng dụng, việc khởi chạy thành công các instance mới chưa đủ để người dùng truy cập được phiên bản đó. Request còn phải tìm đúng địa chỉ dịch vụ, đi qua các lớp mạng, được định tuyến đến backend phù hợp và chỉ đến những instance đủ điều kiện nhận traffic. DNS, bộ cân bằng tải, proxy và cổng vào dịch vụ phối hợp để thực hiện chuỗi công việc này.

Các thành phần này cũng quyết định cách chuyển traffic trong quá trình phát hành. Một lần đổi DNS có thể mất thời gian mới phản ánh đến mọi client do cache và kết nối đang mở. Một load balancer có thể chuyển một tỷ lệ request sang phiên bản mới, trong khi reverse proxy hoặc ingress gateway có thể định tuyến theo hostname, path, header hoặc chính sách xác thực. Hiểu rõ vai trò của từng lớp giúp thiết kế rollout, kiểm tra sau phát hành và phục hồi khi có lỗi.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, bài học này kết nối đường đi của request với vòng đời triển khai: từ tên miền và endpoint, qua lớp tiếp nhận traffic, đến service và instance đang chạy. Trọng tâm là cách DNS, load balancing, proxy và ingress/gateway định tuyến lưu lượng, kiểm tra sức khỏe backend, bảo vệ kết nối và hỗ trợ chuyển đổi phiên bản an toàn.

## 1. Đường đi của một request

Một request từ trình duyệt hoặc client thường đi qua nhiều lớp. Tùy kiến trúc, một số lớp có thể được gộp vào cùng dịch vụ hoặc bỏ qua:

1. Client tra cứu DNS để chuyển hostname thành địa chỉ IP hoặc thông tin dịch vụ.
2. Client thiết lập kết nối đến địa chỉ được chọn, có thể qua CDN, firewall hoặc network edge.
3. Load balancer phân phối kết nối hoặc request đến một backend.
4. Reverse proxy hoặc ingress gateway áp dụng chính sách TLS, routing, xác thực và giới hạn lưu lượng.
5. Service discovery hoặc lớp mạng nội bộ chuyển request đến một instance/Pod phù hợp.
6. Ứng dụng xử lý request và gọi các dependency cần thiết.
7. Response quay lại client qua các lớp trung gian.

~~~mermaid
flowchart LR
    C["Client"] --> DNS["DNS resolver"]
    DNS --> EDGE["Địa chỉ edge / load balancer"]
    EDGE --> GW["Reverse proxy / ingress gateway"]
    GW --> SVC["Service discovery / service"]
    SVC --> APP1["Backend A"]
    SVC --> APP2["Backend B"]
    APP1 --> DEP["Database / dependency"]
    APP2 --> DEP
    APP1 --> GW
    APP2 --> GW
    GW --> C
~~~

Đây là sơ đồ khái niệm. Một cloud load balancer có thể đồng thời thực hiện TLS termination và routing L7; ingress controller có thể cấu hình load balancer; service mesh có thể bổ sung proxy ở từng workload. Cần xác định ranh giới trách nhiệm trong kiến trúc thực tế để tránh cấu hình trùng lặp hoặc không rõ nơi áp dụng chính sách.

## 2. DNS: tìm địa chỉ của dịch vụ

DNS (Domain Name System) ánh xạ tên miền hoặc tên dịch vụ sang thông tin cần thiết để client kết nối. Người dùng thường nhập hostname như **shop.example.com**, còn DNS giúp tìm địa chỉ IP hoặc alias tương ứng.

### 2.1. Resolver và authoritative DNS

Khi client cần phân giải một hostname, thư viện mạng hoặc hệ điều hành thường hỏi recursive resolver. Resolver có thể trả kết quả từ cache; nếu chưa có, nó truy vấn các DNS server theo hệ thống phân cấp để tìm câu trả lời từ authoritative name server của zone.

Các vai trò chính:

- **Stub resolver:** thành phần trên thiết bị hoặc hệ điều hành gửi truy vấn đến recursive resolver.
- **Recursive resolver:** thay mặt client thực hiện truy vấn, cache kết quả theo TTL và trả câu trả lời.
- **Root server:** hướng resolver đến máy chủ quản lý TLD.
- **TLD name server:** hướng resolver đến authoritative server của tên miền cụ thể.
- **Authoritative name server:** cung cấp bản ghi có thẩm quyền cho zone mà nó quản lý.

Resolver có thể là của ISP, doanh nghiệp, public DNS provider hoặc dịch vụ DNS nội bộ. Đường phân giải thực tế có thể được rút gọn nhờ cache.

### 2.2. Các loại DNS record thường gặp

| Record | Mục đích | Ví dụ sử dụng |
|---|---|---|
| A | Ánh xạ hostname sang IPv4 | api.example.com → 203.0.113.10 |
| AAAA | Ánh xạ hostname sang IPv6 | api.example.com → địa chỉ IPv6 |
| CNAME | Tạo alias từ hostname này sang hostname khác | www.example.com → edge.provider.net |
| TXT | Lưu dữ liệu dạng text theo quy ước | Domain verification, SPF, một số chính sách email |
| MX | Chỉ định mail exchanger | Định tuyến email đến domain |
| NS | Chỉ định name server có thẩm quyền cho zone | Delegation DNS |
| SRV | Công bố hostname, port và priority/weight của dịch vụ | Một số giao thức service discovery |

Không phải record nào cũng dùng để định tuyến traffic web. A/AAAA và CNAME thường liên quan trực tiếp đến phân giải hostname của HTTP(S). CNAME cũng có giới hạn tại zone apex trong nhiều hệ thống DNS chuẩn; một số nhà cung cấp có cơ chế alias/flattening riêng để xử lý tên miền gốc.

### 2.3. TTL và cache DNS

TTL (Time To Live) quy định khoảng thời gian một bản ghi có thể được cache theo thông tin DNS. TTL thấp có thể giúp thay đổi record được resolver làm mới sớm hơn; TTL cao giảm số truy vấn và có thể cải thiện hiệu quả cache.

TTL không phải cam kết mọi client sẽ chuyển sang địa chỉ mới chính xác sau từng ấy giây. Một số resolver hoặc ứng dụng có thể có hành vi cache riêng; client có thể giữ kết nối TCP/HTTP hiện tại; connection pool có thể tiếp tục dùng backend cũ dù DNS đã đổi.

Khi chuẩn bị chuyển endpoint:

- Kiểm tra TTL hiện tại trước khi thay đổi.
- Nếu cần giảm TTL, thực hiện đủ sớm để bản ghi TTL cũ hết hạn theo hành vi cache thông thường.
- Xác minh authoritative record và kết quả qua nhiều recursive resolver.
- Duy trì backend cũ trong thời gian chuyển tiếp phù hợp.
- Theo dõi traffic đến cả địa chỉ cũ và mới.
- Chỉ gỡ backend cũ sau khi có bằng chứng traffic đã chuyển và kết nối cũ đã được xử lý.

### 2.4. DNS trong triển khai và phục hồi

DNS có thể hỗ trợ chuyển dịch vụ giữa hai endpoint, ví dụ chuyển hostname từ load balancer blue sang green. Tuy nhiên, DNS thường không phải công cụ phù hợp để điều khiển canary theo tỷ lệ request chính xác vì:

- Resolver cache kết quả theo TTL.
- Client và thư viện có thể cache lâu hơn dự kiến.
- Kết nối đang mở không tự chuyển theo record mới.
- Một số resolver có thể phân phối hoặc cache câu trả lời khác nhau.
- DNS weighted routing thường phân phối theo truy vấn hoặc cơ chế nhà cung cấp, không đảm bảo tỷ lệ request thực tế.

Vì vậy, DNS phù hợp với chuyển đổi endpoint ở mức tương đối rộng; load balancer, gateway hoặc service mesh thường phù hợp hơn cho canary theo request, header, cookie hoặc tỷ lệ traffic có kiểm soát.

## 3. Bộ cân bằng tải (load balancer)

Load balancer nhận kết nối hoặc request từ client và phân phối đến một nhóm backend. Mục tiêu là sử dụng tài nguyên hợp lý, tăng khả năng sẵn sàng và tránh để một instance nhận toàn bộ tải.

### 3.1. Layer 4 và Layer 7

Load balancer thường hoạt động ở Layer 4 hoặc Layer 7 của mô hình mạng:

| Loại | Thông tin thường dùng | Ví dụ |
|---|---|---|
| L4 load balancer | IP, protocol, port và thông tin kết nối | TCP/UDP forwarding |
| L7 load balancer | HTTP method, host, path, header, cookie và thuộc tính ứng dụng | Định tuyến /api đến API backend, /images đến static service |

L4 thường có ít hiểu biết hơn về nội dung ứng dụng và phù hợp với nhiều giao thức TCP/UDP. L7 có thể áp dụng routing theo HTTP và chính sách ở mức request, nhưng cần xử lý giao thức ứng dụng và thường tiêu thụ thêm tài nguyên.

Một sản phẩm có thể hỗ trợ cả L4 và L7. Cần đọc đúng chế độ listener, protocol và tính năng của nền tảng thay vì suy ra chỉ từ tên dịch vụ.

### 3.2. Các thuật toán phân phối phổ biến

- **Round robin:** lần lượt gửi request/kết nối đến các backend theo thứ tự.
- **Weighted round robin:** phân phối theo trọng số cấu hình; backend có trọng số cao nhận nhiều phần hơn.
- **Least connections:** ưu tiên backend đang có ít kết nối hoạt động hơn.
- **Least requests:** ưu tiên backend đang xử lý ít request hơn, nếu hệ thống hỗ trợ.
- **Consistent hashing:** ánh xạ theo key như client ID để tăng khả năng cùng key đến cùng backend.
- **Random hoặc power of two choices:** chọn backend theo cơ chế ngẫu nhiên có kiểm soát.

Không có thuật toán tối ưu cho mọi ứng dụng. Round robin đơn giản nhưng có thể không cân bằng nếu request có thời gian xử lý rất khác nhau. Least connections hữu ích khi kết nối tồn tại lâu, nhưng số kết nối không luôn phản ánh CPU hoặc độ nặng của request. Consistent hashing hỗ trợ locality nhưng có thể tạo hotspot nếu key phân bố lệch.

### 3.3. Health check và backend eligibility

Load balancer thường kiểm tra backend để quyết định có gửi traffic đến đó hay không. Health check có thể gồm:

- TCP connect: xác minh port có chấp nhận kết nối.
- HTTP check: gọi một path và kiểm tra status code hoặc nội dung phản hồi.
- HTTPS check: kiểm tra endpoint qua TLS.
- Active check: load balancer chủ động gửi probe theo chu kỳ.
- Passive check: đánh giá lỗi quan sát từ traffic thực tế.

Một backend nên chỉ nhận traffic khi đáp ứng điều kiện phù hợp. Health endpoint cần phản ánh đúng khả năng phục vụ. Nếu endpoint chỉ xác nhận process còn chạy, nó có thể trả healthy trong khi ứng dụng không truy cập được database hoặc không xử lý được nghiệp vụ.

Readiness và liveness có mục tiêu khác nhau. Readiness xác định instance có đủ điều kiện nhận traffic; liveness phát hiện tiến trình cần được khởi động lại. Không nên dùng liveness check quá sâu vào dependency không ổn định, vì một sự cố dependency có thể làm toàn bộ instance restart liên tục.

### 3.4. Connection draining và graceful shutdown

Khi loại một backend khỏi pool, load balancer có thể ngừng gửi kết nối mới nhưng cho kết nối đang hoạt động hoàn tất trong một khoảng thời gian. Cơ chế này thường được gọi là connection draining hoặc deregistration delay.

Ứng dụng cũng cần xử lý tín hiệu dừng một cách graceful:

1. Đánh dấu instance không còn nhận request mới.
2. Chờ load balancer/service discovery cập nhật endpoint.
3. Hoàn tất request đang xử lý trong giới hạn thời gian.
4. Đóng kết nối database, queue consumer và tài nguyên.
5. Thoát trước khi hết termination grace period.

Nếu instance dừng ngay lập tức, request đang xử lý có thể bị reset hoặc thất bại. Nếu thời gian drain quá dài, rollout và scale-in có thể bị chậm. Cần đặt timeout theo đặc tính request và phối hợp giữa load balancer, orchestrator và ứng dụng.

## 4. Proxy: trung gian nhận và chuyển tiếp request

Proxy là thành phần trung gian đứng giữa client và server hoặc giữa các dịch vụ. Hai kiểu phổ biến là forward proxy và reverse proxy.

### 4.1. Forward proxy

Forward proxy đại diện cho client khi truy cập tài nguyên bên ngoài. Nó thường được dùng để:

- Kiểm soát truy cập Internet từ mạng doanh nghiệp.
- Áp dụng chính sách lọc URL hoặc domain.
- Ghi log và kiểm tra lưu lượng theo chính sách.
- Cache nội dung phù hợp.
- Ẩn địa chỉ mạng nội bộ của client khỏi server đích trong một số mô hình.

Client thường được cấu hình rõ ràng để gửi request qua forward proxy hoặc sử dụng cơ chế proxy của hệ điều hành/mạng.

### 4.2. Reverse proxy

Reverse proxy đứng trước một hoặc nhiều backend và đại diện cho server đối với client. Client kết nối đến reverse proxy, còn proxy chọn backend và chuyển tiếp request.

Các chức năng thường gặp:

- TLS termination hoặc TLS passthrough.
- Routing theo hostname, path hoặc header.
- Load balancing giữa backend.
- Authentication và authorization ở lớp edge.
- Rate limiting, request size limit và timeout.
- Nén response, cache hoặc chuyển đổi header.
- Ghi access log và metric.
- Ẩn topology nội bộ của backend.

Nhiều hệ thống như NGINX, Envoy, HAProxy và các cloud application load balancer có thể đảm nhiệm vai trò reverse proxy với các tính năng khác nhau.

### 4.3. Proxy và header chuyển tiếp

Khi reverse proxy chuyển request đến backend, địa chỉ peer mà backend nhìn thấy có thể là địa chỉ của proxy. Để giữ thông tin nguồn, proxy có thể thêm các header như:

- Forwarded
- X-Forwarded-For
- X-Forwarded-Proto
- X-Forwarded-Host

Backend chỉ nên tin các header này khi request đến từ proxy đáng tin cậy và proxy đã loại bỏ hoặc chuẩn hóa giá trị do client tự gửi. Nếu ứng dụng tin bất kỳ X-Forwarded-For nào từ Internet, client có thể giả mạo địa chỉ IP nguồn, ảnh hưởng đến audit, rate limiting hoặc chính sách truy cập.

Một số hệ thống dùng PROXY protocol để truyền thông tin kết nối ở cấp transport. Proxy và backend phải được cấu hình đồng nhất; nếu một bên mong đợi PROXY protocol còn bên kia gửi HTTP thuần, kết nối có thể lỗi.

## 5. Ingress và gateway: cổng vào của dịch vụ

Ingress hoặc gateway là lớp quản lý đường vào từ bên ngoài hoặc giữa các miền mạng đến các service bên trong. Nó thường kết hợp reverse proxy, routing, TLS và chính sách truy cập.

### 5.1. Ingress controller trong Kubernetes

Trong Kubernetes, đối tượng Ingress mô tả quy tắc định tuyến HTTP/HTTPS theo host và path. Một Ingress resource cần có Ingress controller thực thi các quy tắc đó. Chỉ tạo object Ingress mà không có controller phù hợp thì traffic sẽ không tự động được định tuyến.

Ingress controller thường:

- Quan sát Ingress resource và các Service/Endpoint liên quan.
- Tạo hoặc cập nhật cấu hình proxy/load balancer.
- Định tuyến theo hostname và path.
- Kết thúc TLS dựa trên certificate được cấu hình.
- Cập nhật backend khi Pod thay đổi readiness.

Ingress API hiện vẫn được hỗ trợ trong Kubernetes nhưng mô hình Ingress tương đối đơn giản và ít mở rộng. Gateway API cung cấp mô hình phong phú hơn cho nhiều vai trò và loại route; với thiết kế mới, nên đánh giá Gateway API và khả năng hỗ trợ của implementation đang dùng.

### 5.2. Gateway API

Gateway API tách trách nhiệm rõ hơn giữa hạ tầng, người quản lý gateway và người định nghĩa route. Các tài nguyên thường gặp:

- **GatewayClass:** chỉ định loại gateway controller/implementation.
- **Gateway:** mô tả listener, port, protocol, hostname và cấu hình TLS.
- **HTTPRoute:** định tuyến HTTP theo host, path, header hoặc query tùy implementation.
- **GRPCRoute/TLSRoute/TCPRoute:** hỗ trợ các loại traffic khác theo mức độ triển khai của controller.

Mô hình này hỗ trợ phân quyền theo namespace và cho phép nhiều nhóm cùng khai báo route trên gateway được quản lý tập trung. Khả năng thực tế phụ thuộc controller; cần xác minh tính năng weighted backend, header matching, retry, timeout và policy trước khi thiết kế rollout.

### 5.3. Ingress/gateway so với Service

Service trong Kubernetes cung cấp điểm truy cập ổn định cho một tập Pod trong cụm. Ingress hoặc Gateway thường xử lý traffic HTTP(S) đi vào từ bên ngoài và định tuyến đến Service. Chúng là các lớp khác nhau:

| Thành phần | Phạm vi | Vai trò |
|---|---|---|
| Pod | Workload instance | Chạy container ứng dụng |
| Service | Kết nối nội bộ trong cluster | Cung cấp địa chỉ ổn định và tập endpoint |
| Ingress/Gateway | Cổng vào L7 hoặc nhiều protocol | Routing từ client/miền mạng vào service |
| External load balancer | Edge hoặc network boundary | Đưa traffic từ mạng ngoài đến gateway/backend |

Một nền tảng có thể kết hợp external load balancer với ingress controller. Cần hiểu rõ lớp nào sở hữu IP công khai, TLS certificate, health check và routing rule.

## 6. TLS termination và bảo vệ kết nối

TLS bảo vệ tính bí mật và toàn vẹn dữ liệu trên đường truyền, đồng thời xác thực server qua certificate. Với một reverse proxy hoặc gateway, có một số mô hình:

- **TLS termination tại edge:** client tạo TLS đến gateway; gateway giải mã và chuyển request đến backend bằng kết nối nội bộ.
- **TLS re-encryption:** gateway kết thúc TLS từ client rồi thiết lập TLS mới đến backend.
- **TLS passthrough:** gateway chuyển tiếp luồng TLS đến backend mà không giải mã nội dung ứng dụng, thường dựa trên thông tin như SNI nếu hỗ trợ.

TLS termination đơn giản hóa quản lý certificate ở edge nhưng cần bảo vệ đường truyền từ gateway đến backend. Nếu dữ liệu nhạy cảm hoặc yêu cầu bảo mật bắt buộc mã hóa end-to-end, cần TLS re-encryption hoặc mô hình phù hợp khác.

### 6.1. Certificate và SNI

Server Name Indication (SNI) cho phép client gửi hostname trong quá trình TLS handshake để server chọn certificate phù hợp khi nhiều domain dùng chung một IP/listener. Gateway cần certificate còn hạn, đúng hostname và có chain tin cậy.

Trước khi triển khai, kiểm tra:

- Certificate có đúng SAN/hostname không?
- Chain có đầy đủ và được client tin cậy không?
- Certificate còn hạn và có kế hoạch gia hạn không?
- Private key được lưu và truy cập an toàn không?
- Gateway có phục vụ đúng certificate theo SNI không?
- Backend TLS có xác minh certificate của server không?

### 6.2. TLS và rollout

Đổi certificate, cipher policy hoặc TLS version có thể ảnh hưởng client cũ và backend. Nên kiểm tra handshake từ nhóm client đại diện, xác minh certificate chain và theo dõi lỗi TLS sau khi triển khai. Nếu gateway và backend dùng hai kết nối TLS riêng, cần kiểm tra cả hai đoạn.

## 7. Routing, traffic policy và phân phối phiên bản

Gateway và load balancer có thể định tuyến traffic theo nhiều thuộc tính:

- Hostname: api.example.com hoặc admin.example.com.
- Path: /v1, /v2, /checkout.
- HTTP method hoặc header.
- Cookie hoặc session key.
- Source network hoặc identity đã xác thực.
- Trọng số backend hoặc chính sách locality.

### 7.1. Weighted routing

Weighted routing phân phối traffic theo trọng số cấu hình giữa các backend. Ví dụ, phiên bản cũ nhận 90% và phiên bản mới nhận 10%. Cơ chế này phù hợp với canary khi gateway có thể áp dụng trọng số ở mức request.

Tỷ lệ thực tế có thể không chính xác tuyệt đối trong cửa sổ ngắn do:

- Lưu lượng thấp hoặc phân bố request không đồng đều.
- Session affinity giữ client ở một backend.
- Một số request bị retry hoặc bị loại khỏi phép đo.
- Routing theo connection thay vì từng request.
- Cache hoặc client reuse kết nối.

Vì vậy, cần đo tỷ lệ request thực tế theo version label hoặc deployment metadata thay vì chỉ dựa vào cấu hình weight.

### 7.2. Session affinity và sticky sessions

Sticky session giữ client hoặc session gắn với một backend trong một khoảng thời gian. Nó có thể hữu ích với ứng dụng lưu session trong bộ nhớ instance, nhưng gây khó khăn khi rollout:

- Một nhóm client có thể tiếp tục đến phiên bản cũ lâu hơn.
- Backend cũ khó được drain hoàn toàn.
- Tăng/giảm replica có thể làm mất session.
- Tải có thể phân bố không đều.

Nếu có thể, nên lưu session ở nơi dùng chung hoặc dùng token stateless để giảm phụ thuộc vào một instance. Nếu vẫn cần affinity, cần xác định thời hạn session, cách chuyển phiên bản và cách xử lý khi backend bị loại khỏi pool.

### 7.3. Retry, timeout và circuit breaker

Proxy/gateway có thể hỗ trợ retry, timeout và circuit breaker. Các tính năng này giúp giảm tác động của lỗi tạm thời nhưng có thể khuếch đại tải nếu cấu hình không phù hợp.

- Timeout cần ngắn hơn giới hạn tổng của request nhưng đủ cho luồng hợp lệ.
- Retry nên giới hạn số lần, dùng backoff và chỉ áp dụng cho lỗi có thể retry.
- Không retry thao tác ghi không idempotent nếu không có idempotency key hoặc cơ chế chống ghi trùng.
- Circuit breaker có thể ngừng gửi request đến backend đang lỗi trong một khoảng thời gian.
- Cần theo dõi retry rate, timeout rate và số circuit mở.

Không nên đặt retry ở nhiều lớp mà không tính tổng số lần thử. Nếu client, gateway và service đều retry ba lần, một request ban đầu có thể tạo ra nhiều lần gọi backend hơn dự kiến.

## 8. DNS, load balancer và gateway phối hợp trong rollout

Mỗi lớp có mức điều khiển traffic khác nhau:

| Lớp | Cách thay đổi | Độ hạt điều khiển | Điểm cần chú ý |
|---|---|---|---|
| DNS | Đổi A/AAAA/CNAME hoặc weighted record | Theo resolver/client lookup | Cache, TTL và kết nối hiện tại |
| L4 load balancer | Thay backend pool hoặc weight theo kết nối | Theo kết nối | Kết nối dài và protocol |
| L7 load balancer/proxy | Route theo request, host, path, header, cookie hoặc weight | Theo request hoặc session tùy cấu hình | Retry, affinity và metric theo backend |
| Ingress/Gateway | Cập nhật route, listener, policy và backend | Theo rule và khả năng implementation | Thứ tự rule, propagation và controller status |
| Service mesh | Route nội bộ, subset, weight và policy giữa service | Theo request/connection tùy proxy | Sidecar/ambient config propagation và telemetry |

Một chiến lược rollout có thể phối hợp nhiều lớp. Ví dụ, DNS đưa hostname đến edge load balancer; gateway chuyển 5% request đến canary service; service discovery chọn Pod sẵn sàng. Khi tăng traffic, chỉ cần điều chỉnh weight tại gateway nếu kiến trúc hỗ trợ, trong khi DNS giữ nguyên.

### 8.1. Blue-green bằng gateway

Với blue-green, hai nhóm backend được chuẩn bị song song:

- Blue: phiên bản đang phục vụ.
- Green: phiên bản mới đã triển khai và qua kiểm tra.

Gateway ban đầu định tuyến toàn bộ traffic đến blue. Sau khi green đạt health check và smoke test, có thể chuyển traffic sang green. Nếu có lỗi và dữ liệu tương thích, gateway có thể chuyển traffic về blue.

Chuyển traffic nhanh không đồng nghĩa mọi request đang xử lý đều chuyển tức thì. Cần connection draining, session strategy và xác minh dữ liệu ghi trong thời gian chuyển đổi.

### 8.2. Canary bằng gateway

Canary có thể cấu hình một phần request đến backend mới:

~~~yaml
# Pseudocode minh họa weighted backend routing
route:
  host: api.example.com
  path_prefix: /v1
  backends:
    - service: api-stable
      weight: 95
    - service: api-canary
      weight: 5
~~~

Đây là cấu trúc minh họa, không phải schema chung của Ingress, Gateway API hay một proxy cụ thể. Cần dùng đúng API của implementation đang triển khai và xác minh controller đã nhận cấu hình.

Khi canary bắt đầu, cần theo dõi error rate, latency, business success, dependency load và tỷ lệ traffic thực tế đến từng backend. Nếu gate đạt, tăng weight theo từng bước. Nếu metric bất thường, giữ weight hoặc chuyển về stable, đồng thời lưu decision record.

### 8.3. DNS cutover và thời gian chuyển tiếp

Nếu cần chuyển domain từ load balancer cũ sang mới:

1. Chuẩn bị endpoint mới và xác minh health.
2. Kiểm tra certificate, listener, firewall và route.
3. Giảm TTL trước thời điểm cutover nếu chính sách DNS cho phép.
4. Cập nhật record theo change plan.
5. Theo dõi truy vấn DNS và traffic đến cả endpoint cũ/mới.
6. Giữ endpoint cũ trong thời gian chuyển tiếp đã xác định.
7. Xác minh client không còn phụ thuộc endpoint cũ trước khi gỡ.

Nếu cần rollback DNS, cũng phải tính đến cache và kết nối hiện tại. Đổi record về địa chỉ cũ không làm mọi client chuyển ngay lập tức.

## 9. Quan sát và xử lý sự cố ở lớp traffic

Khi request thất bại, cần xác định lỗi xảy ra ở DNS, kết nối, load balancer, gateway hay backend.

### 9.1. Tín hiệu cần thu thập

- DNS query result, response code, latency và resolver được sử dụng.
- TLS handshake error, certificate expiry và SNI mismatch.
- Load balancer target health, connection count và reset.
- Gateway route match, upstream status, timeout và retry.
- Backend selection, request count và latency theo version.
- HTTP status code, error rate và response size.
- Network error, connection refused, packet loss và DNS failure.
- Correlation ID hoặc trace ID xuyên suốt các lớp.

Log nên chứa hostname, route, backend identity, release/version label, status, duration và request/trace ID khi phù hợp. Không ghi token, cookie nhạy cảm, authorization header hoặc dữ liệu cá nhân không cần thiết.

### 9.2. Phân biệt lỗi theo lớp

| Triệu chứng | Lớp cần kiểm tra trước | Hướng điều tra |
|---|---|---|
| Hostname không phân giải được | DNS | Record, delegation, resolver cache, NXDOMAIN/SERVFAIL |
| Phân giải đúng nhưng không kết nối được | Network/LB | Route, firewall, listener, port, target health |
| TLS handshake thất bại | TLS/gateway | Certificate, SNI, chain, protocol và clock |
| Trả 404 hoặc route không khớp | Proxy/Ingress/Gateway | Host/path rule, precedence, controller status |
| Trả 502/503/504 | Gateway/LB/backend | Upstream health, connection, timeout, capacity |
| Chỉ một nhóm người dùng lỗi | Routing/session/DNS | Sticky session, resolver, region, cookie/header rule |
| Tỷ lệ lỗi tăng khi tăng canary | Gateway/backend | Weight thực tế, metric theo version và dependency |

HTTP 502 thường cho thấy gateway/proxy nhận phản hồi không hợp lệ từ upstream; 503 cho biết dịch vụ tạm thời không sẵn sàng; 504 thường liên quan timeout khi chờ upstream. Đây là dấu hiệu định hướng, không phải kết luận nguyên nhân duy nhất.

### 9.3. Quy trình xử lý sự cố

1. Xác định hostname, client/region, route và thời điểm bắt đầu.
2. Kiểm tra DNS resolution và địa chỉ client thực sự đang kết nối.
3. Kiểm tra listener, certificate, load balancer target health và gateway route.
4. Lần theo request/trace ID đến backend.
5. So sánh lỗi theo backend version và tỷ lệ traffic.
6. Nếu rollout liên quan, pause tăng traffic và áp dụng biện pháp giảm tác động.
7. Chọn rollback route/weight hoặc roll-forward tùy tương thích và trạng thái dữ liệu.
8. Xác minh traffic, health và nghiệp vụ sau hành động.
9. Lưu event, cấu hình trước/sau và kết quả điều tra.

## 10. Bảo mật tại lớp DNS, load balancer và gateway

Các thành phần traffic nằm ở ranh giới giữa client và ứng dụng, nên thường là mục tiêu quan trọng của kiểm soát bảo mật.

### 10.1. DNS security

- Giới hạn quyền sửa zone và bật audit cho thay đổi record.
- Bảo vệ tài khoản registrar và DNS provider bằng MFA, quyền tối thiểu và credential riêng.
- Dùng DNSSEC khi phù hợp để hỗ trợ xác thực tính toàn vẹn dữ liệu DNS trên đường phân giải.
- Kiểm tra CAA record nếu tổ chức muốn giới hạn CA nào được phép cấp certificate cho domain.
- Theo dõi thay đổi bất thường của A/AAAA/CNAME, NS và MX.
- Có kế hoạch phục hồi zone và kiểm tra quyền truy cập.

DNSSEC không mã hóa truy vấn DNS và không thay thế TLS. Nó giúp resolver xác minh chữ ký dữ liệu DNS trong chuỗi tin cậy khi được triển khai và xác thực đúng.

### 10.2. Load balancer và gateway security

- Chỉ mở listener và port cần thiết.
- Áp dụng TLS policy và certificate lifecycle phù hợp.
- Dùng WAF hoặc request filtering khi yêu cầu hệ thống cần.
- Giới hạn request size, rate và connection theo năng lực backend.
- Bảo vệ management/admin endpoint khỏi truy cập công khai.
- Xác thực nguồn của forwarding header và chỉ tin proxy đã được chỉ định.
- Dùng identity, mTLS hoặc cơ chế xác thực service-to-service khi phù hợp.
- Cập nhật proxy/controller và kiểm tra cấu hình bảo mật.

### 10.3. Giới hạn quyền thay đổi route

Một thay đổi route có thể đưa traffic đến backend ngoài dự kiến hoặc bỏ qua lớp kiểm soát. Cần quản lý quyền tạo/sửa listener, gateway, route, certificate và backend pool. Với Kubernetes, RBAC và admission policy có thể giới hạn ai được tạo route đến service nào; tổ chức cũng có thể tách quyền quản trị Gateway khỏi quyền khai báo HTTPRoute.

## 11. Ví dụ triển khai: đưa phiên bản mới vào sau gateway

Giả sử **orders.example.com** trỏ đến một public load balancer. Load balancer chuyển HTTPS đến ingress gateway. Gateway định tuyến /api/orders đến Kubernetes Service **orders-api**, service chọn các Pod readiness đạt.

Phiên bản hiện tại **orders-api:4.1.0** đang nhận toàn bộ traffic. Pipeline triển khai **4.2.0** thành một nhóm Pod riêng và kiểm tra readiness cùng smoke test. Sau đó:

1. Gateway được cấu hình route 95% đến stable và 5% đến canary.
2. Metric theo version cho thấy error rate và latency canary trong ngưỡng.
3. Sau cửa sổ quan sát đủ dài, weight tăng lên 20%, rồi 50%.
4. Ở mức 50%, database connection và tỷ lệ lỗi tăng bất thường.
5. Release controller pause rollout, giữ weight ở mức hiện tại và điều tra backend metric.
6. Nếu lỗi do phiên bản mới và stable vẫn tương thích với schema hiện tại, gateway chuyển weight về stable.
7. Đội ngũ xác minh request mới đến stable, drain kết nối canary và đối soát các thao tác ghi.
8. Bản sửa được phát hành theo digest mới và canary lại sau khi test đạt.

DNS không cần thay đổi trong ví dụ này vì hostname vẫn trỏ đến cùng load balancer. Gateway điều khiển traffic ở mức request, cho phép phản ứng nhanh và có độ hạt phù hợp hơn với canary.

## 12. Những lỗi cấu hình thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Thay DNS và gỡ endpoint cũ ngay | Client cache hoặc kết nối cũ bị lỗi | Duy trì thời gian chuyển tiếp và theo dõi traffic |
| Dùng DNS weighted record để canary chính xác | Tỷ lệ request lệch do cache và resolver | Dùng L7 routing hoặc service mesh nếu cần tỷ lệ theo request |
| Health check chỉ kiểm tra port | Backend nhận traffic dù ứng dụng chưa phục vụ được | Dùng readiness và kiểm tra phù hợp với khả năng nhận request |
| Không cấu hình connection draining | Request đang xử lý bị reset khi rollout | Phối hợp deregistration delay và graceful shutdown |
| Tin mọi X-Forwarded-For | Có thể bị giả mạo IP nguồn | Chỉ tin header từ proxy đáng tin cậy và chuẩn hóa header |
| Sai host/path rule | Request đi nhầm service hoặc trả 404 | Kiểm tra rule precedence và test route trước phát hành |
| Certificate hết hạn hoặc sai SNI | Client không thiết lập được TLS | Theo dõi expiry, SAN, chain và kiểm tra handshake |
| Retry không giới hạn | Khuếch đại tải khi backend đang lỗi | Giới hạn retry, backoff và chỉ retry thao tác phù hợp |
| Sticky session không được tính đến | Một nhóm client tiếp tục vào backend cũ | Quản lý session, affinity và thời gian drain |
| Không quan sát traffic theo version | Không biết canary thực sự nhận bao nhiêu request | Gắn version/release label vào metric và log |

## 13. Checklist trước khi thay đổi đường đi của traffic

### DNS và endpoint

- [ ] Hostname, zone, record type và target đã được xác minh.
- [ ] TTL hiện tại và hành vi cache đã được tính đến.
- [ ] Resolver và authoritative record được kiểm tra.
- [ ] Endpoint cũ được giữ trong thời gian chuyển tiếp phù hợp.
- [ ] Có kế hoạch cutover và phục hồi DNS.

### Load balancer và backend

- [ ] Listener, protocol, port và target group đúng.
- [ ] Health check phản ánh đúng khả năng phục vụ.
- [ ] Backend đủ capacity cho traffic dự kiến.
- [ ] Connection draining và graceful shutdown được phối hợp.
- [ ] Thuật toán, weight và session affinity phù hợp.

### Proxy, ingress và gateway

- [ ] Host/path/header rule được kiểm tra và không xung đột.
- [ ] Controller đã nhận cấu hình và route status đạt.
- [ ] TLS certificate, SNI, chain và expiry hợp lệ.
- [ ] Forwarding header chỉ được tin từ proxy đã xác định.
- [ ] Rate limit, timeout, retry và request size có giới hạn phù hợp.
- [ ] Quyền thay đổi route và listener được kiểm soát.

### Rollout và xác minh

- [ ] Artifact digest và backend version được ghi nhận.
- [ ] Có thể đo traffic thực tế theo backend/version.
- [ ] Canary/blue-green có metric gate và điều kiện pause.
- [ ] Có phương án chuyển traffic về backend ổn định.
- [ ] Sau thay đổi, kiểm tra DNS, TLS, route, health và luồng nghiệp vụ.
- [ ] Log, metric, trace và decision event có thể truy xuất.

## 14. Đo lường chất lượng lớp traffic

Một số chỉ số giúp đánh giá hiệu quả DNS, load balancer và gateway:

- DNS resolution success rate, NXDOMAIN/SERVFAIL rate và lookup latency.
- TLS handshake success rate và certificate expiry horizon.
- Load balancer healthy target count, connection count và reset rate.
- Gateway request rate, route distribution và upstream error rate.
- Latency theo từng hop và backend.
- Retry, timeout, circuit breaker open và rate-limit rejection.
- Tỷ lệ traffic thực tế đến từng version trong rollout.
- Thời gian drain backend và số request bị gián đoạn khi thay phiên bản.

Các chỉ số nên được gắn với service, environment, region, route và release ID. Không nên chỉ nhìn metric tổng của gateway nếu cần đánh giá riêng canary hoặc một endpoint nghiệp vụ.

## 15. Kết luận

DNS giúp client tìm endpoint; load balancer phân phối kết nối hoặc request; proxy làm trung gian để áp dụng routing và chính sách; ingress/gateway cung cấp cổng vào có quản lý cho các service. Các lớp này có thể được triển khai tách biệt hoặc kết hợp, nhưng cần xác định rõ nơi sở hữu DNS, TLS, health check, routing và traffic policy.

Trong triển khai, DNS phù hợp với chuyển đổi endpoint có tính chuyển tiếp và chịu ảnh hưởng bởi cache; load balancer và gateway phù hợp hơn khi cần điều khiển traffic theo backend hoặc request. Kết hợp health check, connection draining, metric theo version, audit route và kế hoạch phục hồi giúp đội ngũ chuyển traffic có kiểm soát, phát hiện lỗi đúng lớp và giảm gián đoạn cho người dùng.
