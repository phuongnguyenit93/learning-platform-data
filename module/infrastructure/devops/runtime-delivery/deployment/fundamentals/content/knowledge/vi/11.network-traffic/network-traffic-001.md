# Đường đi của yêu cầu từ tên miền đến phiên bản ứng dụng

Khi người dùng mở một địa chỉ như **shop.example.com**, yêu cầu phải đi qua nhiều lớp trước khi đến được một tiến trình ứng dụng cụ thể. Tên miền cần được phân giải thành địa chỉ mạng; kết nối cần đi qua các lớp bảo vệ và cân bằng tải; proxy hoặc gateway cần chọn dịch vụ; nền tảng điều phối cần chọn một instance đang sẵn sàng. Nếu ứng dụng có nhiều phiên bản cùng chạy trong lúc rollout, một lớp định tuyến còn có thể quyết định yêu cầu đi đến phiên bản cũ hay phiên bản mới.

Hiểu đường đi này giúp đội triển khai biết một thay đổi tác động ở đâu, vì sao người dùng có thể gặp lỗi dù Pod vẫn Running, và cần kiểm tra thành phần nào khi lưu lượng chưa đến đúng phiên bản. Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nội dung này kết nối tên miền, mạng, load balancer, ingress/gateway, service discovery và trạng thái workload với việc điều phối lưu lượng trong quá trình phát hành.

## 1. Nhìn tổng thể đường đi của một yêu cầu

Một luồng phổ biến cho ứng dụng web chạy trên nền tảng container có thể gồm:

1. Trình duyệt hoặc client nhận URL và phân giải tên miền qua DNS.
2. Client thiết lập kết nối đến địa chỉ IP được trả về, thường qua TCP hoặc QUIC tùy giao thức.
3. TLS xác lập kênh mã hóa và xác minh danh tính máy chủ.
4. CDN, WAF hoặc lớp bảo vệ biên có thể kiểm tra, cache hoặc từ chối yêu cầu.
5. Load balancer phân phối kết nối hoặc yêu cầu đến proxy/gateway phù hợp.
6. Ingress controller, API gateway hoặc reverse proxy áp dụng quy tắc host, path, header và chính sách.
7. Service discovery tìm các endpoint của dịch vụ, thường chỉ gồm instance đủ điều kiện nhận lưu lượng.
8. Service hoặc service mesh chọn một endpoint, chẳng hạn một Pod thuộc phiên bản ứng dụng cụ thể.
9. Ứng dụng xử lý yêu cầu, gọi các dependency và trả response theo đường ngược lại.

~~~mermaid
flowchart TD
    U["Browser / Client"] --> DNS["DNS resolver"]
    DNS --> IP["IP của edge / load balancer"]
    IP --> TLS["TLS termination hoặc passthrough"]
    TLS --> EDGE["CDN / WAF"]
    EDGE --> LB["Load balancer"]
    LB --> GW["Ingress / API Gateway"]
    GW --> SD["Service discovery"]
    SD --> SVC["Service / routing policy"]
    SVC --> V1["Instance phiên bản v1"]
    SVC --> V2["Instance phiên bản v2"]
    V1 --> APP["Xử lý nghiệp vụ và dependency"]
    V2 --> APP
    APP --> RESP["Response theo đường ngược lại"]
~~~

Không phải hệ thống nào cũng có đủ mọi lớp. Một ứng dụng nhỏ có thể dùng DNS trỏ thẳng đến load balancer rồi đến một reverse proxy. Một hệ thống Kubernetes có thể dùng cloud load balancer, ingress controller, Service và nhiều Pod. Một nền tảng service mesh có thể thêm proxy ở mỗi workload. Cần đọc kiến trúc thực tế để xác định điểm nào đang thực hiện từng chức năng.

## 2. Bước đầu tiên: phân giải tên miền bằng DNS

Người dùng nhập tên miền thay vì địa chỉ IP. DNS (Domain Name System) chuyển tên miền thành thông tin định tuyến, thường là địa chỉ IPv4 hoặc IPv6.

### Resolver và bản ghi DNS

Client thường gửi truy vấn đến DNS resolver được cấu hình bởi hệ điều hành, mạng hoặc trình duyệt. Resolver có thể trả kết quả từ cache; nếu chưa có, nó truy vấn các máy chủ DNS theo cây phân cấp để tìm câu trả lời có thẩm quyền.

Các loại bản ghi thường gặp:

- **A:** ánh xạ tên miền đến địa chỉ IPv4.
- **AAAA:** ánh xạ tên miền đến địa chỉ IPv6.
- **CNAME:** tạo bí danh trỏ đến một tên miền khác.
- **ALIAS/ANAME:** cơ chế do một số nhà cung cấp DNS hỗ trợ để mô phỏng bí danh ở apex domain.
- **TXT:** chứa thông tin dạng văn bản, thường dùng cho xác minh domain và một số chính sách email.
- **SRV:** công bố host và port của một dịch vụ trong các hệ thống có sử dụng loại bản ghi này.

Ví dụ, một tên miền có thể trỏ đến CDN hoặc load balancer:

~~~text
shop.example.com.  300  IN  CNAME  storefront.edge.example.net.
storefront.edge.example.net.  60  IN  A  203.0.113.20
~~~

Địa chỉ IP trong ví dụ thuộc dải dành cho tài liệu, không phải endpoint thực tế. Khi DNS trả về IP, client biết nơi bắt đầu kết nối mạng; DNS thông thường chưa quyết định Pod hay phiên bản ứng dụng nào sẽ xử lý yêu cầu.

### TTL và cache DNS

TTL (Time To Live) xác định thời gian một câu trả lời DNS có thể được cache. TTL ngắn có thể giúp thay đổi bản ghi được quan sát sớm hơn, nhưng không đảm bảo mọi client chuyển sang địa chỉ mới ngay lập tức. Resolver, hệ điều hành, trình duyệt và ứng dụng có thể có cache hoặc hành vi riêng.

Vì vậy, thay đổi DNS không phải lúc nào cũng là cách phù hợp để điều phối từng đợt rollout ứng dụng. DNS thường phù hợp với định tuyến ở cấp domain, region hoặc edge. Việc phân phối lưu lượng giữa các phiên bản của cùng dịch vụ thường được thực hiện ở load balancer, gateway, service mesh hoặc lớp điều phối.

### DNS không kiểm tra sức khỏe ứng dụng

DNS có thể cung cấp nhiều địa chỉ hoặc dùng chính sách định tuyến theo vùng, trọng số hay trạng thái endpoint nếu nhà cung cấp hỗ trợ. Tuy nhiên, việc một bản ghi tồn tại không chứng minh ứng dụng phía sau đang healthy. Health check của DNS provider, nếu có, cũng có độ trễ và phạm vi riêng. Sau khi DNS phân giải thành công, các lớp tiếp theo vẫn cần kiểm tra kết nối và sức khỏe.

## 3. Thiết lập kết nối và TLS

Sau khi có địa chỉ IP, client thiết lập kết nối đến máy chủ. Với HTTPS truyền thống, luồng thường sử dụng TCP rồi thực hiện TLS handshake. HTTP/3 sử dụng QUIC trên UDP. Sau khi kênh truyền được thiết lập, client gửi yêu cầu HTTP hoặc giao thức ứng dụng tương ứng.

TLS cung cấp mã hóa, tính toàn vẹn dữ liệu và xác thực máy chủ thông qua chứng thư. Trong quá trình handshake:

- Client gửi thông tin cần thiết để thương lượng phiên TLS.
- Với HTTPS, SNI (Server Name Indication) có thể cho máy chủ biết tên miền client muốn truy cập để chọn chứng thư phù hợp.
- Máy chủ gửi certificate chain; client kiểm tra chữ ký, thời hạn, tên miền và chuỗi tin cậy.
- Hai bên thiết lập khóa phiên để bảo vệ dữ liệu.

TLS có thể kết thúc tại CDN, load balancer, ingress controller hoặc ngay tại ứng dụng. Nếu TLS kết thúc ở proxy, đoạn kết nối phía sau có thể dùng HTTP nội bộ hoặc thiết lập TLS/mTLS mới. Cần xác định rõ từng đoạn được mã hóa thế nào và nơi nào chịu trách nhiệm xác thực.

**TLS termination** giúp proxy đọc HTTP để định tuyến theo host, path hoặc header. **TLS passthrough** giữ nguyên kết nối mã hóa đến backend, nhưng hạn chế khả năng định tuyến theo nội dung HTTP tại lớp trung gian nếu proxy không giải mã yêu cầu.

Không nên tắt kiểm tra certificate để xử lý nhanh lỗi HTTPS. Cần xác minh hostname, SAN, thời hạn chứng thư, trust chain, SNI và cấu hình proxy giữa các chặng.

## 4. CDN và WAF ở lớp biên

CDN (Content Delivery Network) phân phối nội dung qua các điểm hiện diện gần người dùng. CDN có thể cache ảnh, CSS, JavaScript và một số response có thể cache, giúp giảm độ trễ và tải cho origin. Với nội dung động, CDN thường chuyển tiếp yêu cầu đến origin hoặc lớp gateway.

WAF (Web Application Firewall) kiểm tra lưu lượng HTTP theo quy tắc bảo mật, ví dụ phát hiện mẫu tấn công phổ biến, giới hạn request hoặc chặn nguồn đáng ngờ. Một số nền tảng kết hợp CDN, WAF, bot protection và DDoS protection trong cùng lớp edge.

Những điều cần lưu ý:

- Cache key có thể gồm host, path, query string và một số header. Cấu hình cache sai có thể khiến response dành cho người dùng này được phục vụ cho người dùng khác.
- Không cache response chứa dữ liệu cá nhân hoặc thông tin xác thực nếu chưa có chính sách rõ ràng.
- Khi phát hành frontend mới, cần xử lý cache invalidation hoặc dùng tên file có content hash để tránh client tải HTML mới nhưng asset cũ.
- WAF có thể chặn yêu cầu hợp lệ nếu rule quá rộng hoặc chưa được kiểm thử.
- Khi edge chuyển tiếp đến origin, cần kiểm soát header client gửi để tránh giả mạo IP hoặc thông tin host.

CDN và WAF không thay thế kiểm tra sức khỏe backend. Một trang tĩnh có thể được cache và vẫn tải được trong khi API origin đang lỗi; cần quan sát riêng trạng thái edge và origin.

## 5. Load balancer: phân phối kết nối và yêu cầu

Load balancer phân phối lưu lượng đến một nhóm backend để tăng khả năng chịu tải, tính sẵn sàng và khả năng mở rộng. Có hai nhóm chức năng thường gặp.

### Layer 4: cân bằng tải theo kết nối

Load balancer L4 hoạt động ở tầng vận chuyển, thường dựa trên IP, port và giao thức TCP/UDP. Nó không cần đọc nội dung HTTP để chọn backend. L4 phù hợp với nhiều loại giao thức và có thể giữ nguyên luồng kết nối đến backend.

### Layer 7: cân bằng tải theo nội dung ứng dụng

Load balancer L7 có thể đọc HTTP hoặc giao thức ứng dụng để định tuyến theo:

- Host hoặc domain, ví dụ api.example.com và shop.example.com.
- Path, ví dụ /api/orders và /api/catalog.
- Header, cookie hoặc phương thức HTTP.
- Trọng số backend hoặc chính sách theo phiên bản.
- Danh tính người dùng hoặc tenant nếu có cơ chế xác thực phù hợp.

L7 proxy thường có thể thực hiện TLS termination, rewrite path, giới hạn tốc độ, xác thực hoặc quan sát request. Vì nó hiểu giao thức ứng dụng, nó cũng cần được cấu hình cẩn thận để tránh làm sai header, timeout hoặc semantics của kết nối.

### Thuật toán phân phối

Một số thuật toán thường gặp:

- **Round robin:** lần lượt chọn backend theo thứ tự.
- **Weighted round robin:** phân phối theo trọng số, phù hợp khi backend có năng lực khác nhau.
- **Least connections:** ưu tiên backend có ít kết nối đang hoạt động hơn.
- **Least requests:** ưu tiên backend có ít yêu cầu đang xử lý hơn, nếu proxy hỗ trợ.
- **Consistent hashing:** ánh xạ một khóa như client ID đến backend tương đối ổn định, hữu ích cho một số trường hợp cần affinity.

Không có thuật toán nào luôn tối ưu. Round robin có thể không cân bằng nếu thời gian xử lý request khác nhau nhiều; least connections có thể không phản ánh chi phí của từng request; hashing có thể làm tải lệch nếu khóa phân bố không đều.

### Health check của backend

Load balancer thường kiểm tra backend để tránh gửi kết nối mới đến endpoint không khỏe. Cần phân biệt health check của load balancer với startup, liveness và readiness probe của container. Chúng có thể kiểm tra những tầng khác nhau và có chu kỳ, ngưỡng, nguồn mạng khác nhau.

Nếu load balancer không thể truy cập endpoint health do firewall hoặc cấu hình path sai, backend khỏe vẫn có thể bị đánh dấu unhealthy. Ngược lại, health check TCP thành công không chứng minh ứng dụng xử lý nghiệp vụ được.

## 6. Ingress, API gateway và reverse proxy

Reverse proxy nhận yêu cầu từ client rồi chuyển tiếp đến backend. Ingress controller và API gateway là những cách triển khai chức năng reverse proxy với quy tắc và khả năng quản lý bổ sung.

### Ingress controller

Trong Kubernetes, tài nguyên Ingress mô tả quy tắc HTTP/HTTPS theo host và path. Ingress controller quan sát tài nguyên đó và cấu hình proxy hoặc load balancer để thực hiện định tuyến. Chỉ tạo một Ingress object chưa đủ; cluster cần có controller tương ứng.

Ví dụ quy tắc:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: storefront
spec:
  ingressClassName: nginx
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: orders-api
                port:
                  number: 8080
          - path: /
            pathType: Prefix
            backend:
              service:
                name: storefront-web
                port:
                  number: 80
~~~

Ví dụ minh họa hai backend theo path. Cấu hình TLS, annotation và hành vi cụ thể phụ thuộc ingress controller đang dùng. Với những nhu cầu định tuyến và quản trị nâng cao, Gateway API có thể cung cấp mô hình tài nguyên phong phú hơn Ingress.

### API gateway

API gateway thường quản lý các API theo một lớp tập trung. Ngoài định tuyến, nó có thể thực hiện xác thực, authorization, quota, rate limiting, request transformation, API versioning và ghi nhận usage. Gateway không nên trở thành nơi chứa toàn bộ logic nghiệp vụ; nhiệm vụ chính là quản lý giao tiếp và chính sách ở ranh giới API.

### Forwarded headers và thông tin client

Khi proxy chuyển tiếp yêu cầu, nó có thể thêm các header như X-Forwarded-For, X-Forwarded-Proto và X-Forwarded-Host để backend biết thông tin kết nối ban đầu. Ứng dụng chỉ nên tin những header này khi chúng đến từ proxy được tin cậy và đã loại bỏ hoặc ghi đè giá trị do client tự gửi. Nếu tin mọi giá trị X-Forwarded-For, client có thể giả mạo IP nguồn trong log hoặc logic bảo mật.

## 7. Service discovery và Service trong Kubernetes

Sau khi gateway chọn một dịch vụ logic, nền tảng cần tìm instance có thể nhận yêu cầu. Đây là nhiệm vụ của service discovery.

### Tên dịch vụ và endpoint

Trong Kubernetes, Service cung cấp một địa chỉ logic ổn định cho một nhóm Pod. Client có thể gọi tên DNS nội bộ của Service thay vì phải biết IP Pod vốn có thể thay đổi khi Pod được tạo lại.

Service thường chọn Pod bằng label selector. EndpointSlice lưu danh sách endpoint tương ứng và các điều kiện trạng thái. Controller cập nhật danh sách này khi Pod thay đổi hoặc readiness thay đổi.

Ví dụ:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 8080
      targetPort: 8080
  type: ClusterIP
~~~

Service này cung cấp địa chỉ nội bộ ổn định và chọn Pod có label app=orders-api. Service không tự build hoặc chạy ứng dụng; nó tạo điểm truy cập logic đến những endpoint phù hợp.

### Readiness ảnh hưởng đến endpoint

Pod chưa ready thường không được đưa vào tập endpoint phục vụ thông thường của Service. Khi readiness probe thất bại, Pod có thể vẫn Running nhưng bị loại khỏi lưu lượng mới. Điều này kết nối trực tiếp health probe với đường đi của yêu cầu.

Khi điều tra, cần xem cả:

- Pod có Running và Ready không?
- Label của Pod có khớp selector của Service không?
- EndpointSlice có chứa địa chỉ Pod và trạng thái phù hợp không?
- Service port và targetPort có đúng không?
- Network policy có cho phép lưu lượng từ gateway đến Pod không?

### Cách lưu lượng đến Pod

Service ClusterIP là địa chỉ ảo. Trên nhiều cluster, kube-proxy hoặc cơ chế dataplane tương đương như eBPF thiết lập quy tắc chuyển lưu lượng đến endpoint. Cơ chế cụ thể tùy cấu hình cluster; không nên giả định mọi cluster đều dùng iptables.

Đường đi có thể là gateway → ClusterIP của Service → dataplane node → IP Pod. Trong một số kiến trúc, gateway hoặc service mesh có thể lấy endpoint và gửi trực tiếp đến Pod.

## 8. Từ service đến đúng phiên bản ứng dụng

Trong lúc rollout, phiên bản cũ và mới có thể cùng tồn tại. Yêu cầu đi đến phiên bản nào phụ thuộc vào nơi đặt quy tắc chọn backend.

Các cách phổ biến:

- **Rolling update:** Service chọn các Pod ready thuộc cả phiên bản cũ và mới trong giai đoạn chuyển tiếp. Tỷ lệ thực tế phụ thuộc số Pod ready và cách phân phối kết nối.
- **Blue-green:** gateway hoặc load balancer chuyển lưu lượng từ nhóm backend blue sang green sau khi nhóm mới được xác minh.
- **Canary:** gateway, service mesh hoặc load balancer phân phối một tỷ lệ yêu cầu đến phiên bản mới, rồi tăng dần nếu chỉ số đạt yêu cầu.
- **Header/cookie routing:** một nhóm người dùng hoặc request có header/cookie được định tuyến đến phiên bản thử nghiệm.
- **Tenant hoặc region routing:** một nhóm tenant, khu vực hoặc phân vùng được chuyển sang backend mới.

Không nên mặc định DNS là nơi lựa chọn phiên bản ứng dụng. DNS thường phân giải domain đến edge hoặc load balancer. Quyết định giữa v1 và v2 thường diễn ra ở lớp hiểu được backend hoặc endpoint.

### Ví dụ canary theo trọng số

Giả sử dịch vụ orders API có 10 Pod v1 và 2 Pod v2. Nếu Service chỉ phân phối đến mọi Pod ready theo cơ chế mặc định, lưu lượng không nhất thiết chính xác 90/10; số endpoint, kết nối dài hạn và thuật toán dataplane có thể làm tỷ lệ khác dự kiến.

Nếu muốn kiểm soát canary theo tỷ lệ, có thể cấu hình gateway hoặc service mesh với hai backend riêng:

~~~text
orders-v1: weight 90
orders-v2: weight 10
~~~

Sau khi theo dõi tỷ lệ lỗi, độ trễ p95/p99 và các chỉ số nghiệp vụ, nhóm triển khai có thể tăng trọng số v2 hoặc dừng rollout. Cần tính đến keep-alive, HTTP/2 multiplexing, sticky session và thời lượng kết nối: trọng số theo kết nối không nhất thiết bằng trọng số theo từng request.

### Phiên bản trong metadata

Ứng dụng nên cung cấp metadata an toàn để quan sát phiên bản đang xử lý request, ví dụ release ID hoặc build ID. Có thể ghi thông tin này vào log hoặc response header dành cho chẩn đoán nếu chính sách bảo mật cho phép. Không nên tiết lộ commit nội bộ, tên môi trường nhạy cảm hoặc thông tin hạ tầng không cần thiết cho client công khai.

## 9. Service mesh và định tuyến giữa các dịch vụ

Service mesh bổ sung một lớp điều khiển giao tiếp giữa các service. Thường có proxy sidecar hoặc proxy node-level nhận lưu lượng vào/ra workload, cùng control plane phân phối chính sách và cấu hình.

Các khả năng thường gặp:

- Định tuyến theo service, phiên bản, header hoặc trọng số.
- mTLS giữa các workload để xác thực danh tính và mã hóa lưu lượng.
- Retry, timeout, circuit breaker và giới hạn kết nối.
- Quan sát request, latency, lỗi và topology dịch vụ.
- Canary hoặc traffic shifting mà không cần sửa code ứng dụng cho mọi thay đổi.

Service mesh không loại bỏ nhu cầu hiểu DNS, gateway, Service và network policy. Nó thêm một lớp proxy và chính sách, vì vậy cần xác định proxy nào đang xử lý kết nối, nơi TLS kết thúc, retry được thực hiện ở lớp nào và metric nào phản ánh request gốc.

Retry ở nhiều lớp có thể nhân số lần gọi dependency. Ví dụ, client retry 3 lần, gateway retry 3 lần và service mesh retry 3 lần có thể tạo ra nhiều lần thử hơn dự kiến. Cần đặt ngân sách retry thống nhất và tránh retry thao tác không idempotent nếu không có cơ chế bảo vệ.

## 10. Kết nối dài, session affinity và lưu lượng WebSocket

Định tuyến không phải lúc nào cũng quyết định lại backend cho từng request.

- HTTP keep-alive có thể giữ kết nối để tái sử dụng cho nhiều request.
- HTTP/2 có thể multiplex nhiều stream trên cùng một kết nối.
- WebSocket giữ kết nối hai chiều lâu dài sau handshake.
- gRPC streaming có thể duy trì stream trong thời gian dài.
- Sticky session có thể giữ một client gắn với backend trong một khoảng thời gian.

Vì vậy, thay đổi trọng số canary hoặc loại một backend khỏi danh sách endpoint có thể không lập tức chuyển các kết nối đang tồn tại. Quá trình rollout cần drain connection, đặt timeout hợp lý và cho ứng dụng xử lý kết nối đang hoạt động trước khi dừng instance.

Với ứng dụng có session lưu trong bộ nhớ của một Pod, việc định tuyến lại có thể làm mất trạng thái hoặc khiến người dùng đăng nhập lại. Nên cân nhắc session store dùng chung, token stateless hoặc cơ chế affinity có chủ đích. Affinity chỉ giảm khả năng đổi backend; nó không thay thế lưu trữ trạng thái bền vững.

## 11. Bảo mật trên đường đi của yêu cầu

Mỗi lớp trong đường đi đều có thể là ranh giới bảo mật:

- DNS cần được quản lý quyền thay đổi và bảo vệ tài khoản registrar/DNS provider.
- TLS certificate và private key cần được cấp, lưu trữ và rotation an toàn.
- CDN/WAF cần có rule được kiểm thử và log không chứa dữ liệu nhạy cảm.
- Load balancer và gateway cần giới hạn cổng quản trị, xác thực control plane và kiểm soát cấu hình.
- Network policy cần giới hạn luồng giữa namespace, workload và dependency.
- Service account và workload identity cần quyền tối thiểu.
- Backend không nên được công khai trực tiếp nếu chỉ được phép nhận lưu lượng qua gateway.

Khi TLS kết thúc ở edge, cần xác định cách bảo vệ đoạn edge-to-origin. Nếu dùng HTTP nội bộ, phải chắc chắn mạng và ranh giới tin cậy phù hợp. Với hệ thống nhạy cảm, có thể dùng TLS hoặc mTLS giữa các chặng.

Header host và forwarded headers cần được chuẩn hóa tại proxy tin cậy. Nếu backend chấp nhận host tùy ý, có thể phát sinh host-header injection, tạo URL sai hoặc bypass một số chính sách. Cần giới hạn host hợp lệ và chỉ tin header từ proxy được xác định.

## 12. Quan sát và tìm điểm lỗi trên đường đi

Khi người dùng báo không truy cập được ứng dụng, nên kiểm tra từ ngoài vào trong và so sánh kết quả ở từng lớp.

| Lớp | Triệu chứng có thể gặp | Kiểm tra gợi ý |
| --- | --- | --- |
| DNS | NXDOMAIN, sai IP, phân giải không nhất quán | Bản ghi A/AAAA/CNAME, TTL, resolver cache |
| Kết nối/TLS | Timeout, connection refused, certificate error | IP/port, firewall, SNI, SAN, certificate chain |
| CDN/WAF | 403, 429, cache nội dung cũ | WAF event, cache key, origin health, cache status |
| Load balancer | 502/503/504, backend unhealthy | Listener, target group, health check, timeout |
| Ingress/Gateway | 404, route sai, upstream timeout | Host/path rule, ingress class, route config, upstream |
| Service discovery | Không có endpoint, DNS nội bộ lỗi | Service selector, EndpointSlice, CoreDNS |
| Pod/Ứng dụng | 5xx, restart, latency cao | Readiness/liveness, log, resource, dependency |
| Phiên bản | Một số request lỗi theo release | Image digest, release ID, traffic weight, config revision |

Một số lệnh hỗ trợ chẩn đoán:

~~~bash
dig shop.example.com
curl -v https://shop.example.com/health
kubectl get ingress,service,endpointslice
kubectl get pods -l app=orders-api -o wide
kubectl describe service orders-api
kubectl get endpointslice -l kubernetes.io/service-name=orders-api
~~~

Lệnh và tài nguyên cụ thể phụ thuộc môi trường. Với DNS, có thể so sánh kết quả từ resolver khác nhau; với TLS, kiểm tra chứng thư và SNI; với Kubernetes, đối chiếu selector, endpoint và trạng thái Pod. Không nên chỉ dựa vào một lệnh curl thành công từ máy quản trị vì đường mạng của máy đó có thể khác đường đi của người dùng.

### Correlation ID và distributed tracing

Một yêu cầu có thể đi qua nhiều proxy và service. Correlation ID hoặc trace ID giúp liên kết log và span giữa các lớp. Gateway nên tạo hoặc xác thực ID theo chính sách; không nên tin mù quáng giá trị client gửi nếu nó có thể gây xung đột hoặc giả mạo.

Trace có thể cho biết thời gian ở edge, gateway, service và dependency. Kết hợp trace với release ID, artifact digest và cấu hình triển khai giúp xác định lỗi chỉ xảy ra ở phiên bản hoặc nhóm endpoint nào.

## 13. Ví dụ: yêu cầu từ domain đến canary version

Người dùng truy cập shop.example.com và gọi API tạo đơn hàng:

1. DNS resolver trả địa chỉ edge của website.
2. Trình duyệt thiết lập HTTPS; TLS certificate được xác minh cho shop.example.com.
3. CDN xử lý asset tĩnh; request API được chuyển tiếp đến origin.
4. WAF kiểm tra request và cho phép tiếp tục.
5. Load balancer chuyển kết nối đến ingress controller.
6. Ingress định tuyến path /api/orders đến service logic orders-api.
7. Gateway hoặc service mesh áp dụng canary policy: phần lớn request đến backend v1, một phần nhỏ đến backend v2.
8. Mỗi backend chỉ gồm những Pod đã ready. Service discovery cung cấp endpoint tương ứng.
9. Pod được chọn xử lý request, ghi log kèm trace ID và release ID, sau đó gọi database và queue.
10. Response đi ngược qua proxy và edge về client.

Nếu v2 có tỷ lệ lỗi hoặc độ trễ vượt ngưỡng, nhóm triển khai có thể đưa trọng số v2 về 0, dừng rollout và điều tra. Việc này chỉ chuyển các request mới; kết nối dài đang gắn với v2 cần được drain hoặc kết thúc theo chính sách. Nếu lỗi xuất phát từ DNS hoặc WAF, thay đổi trọng số backend sẽ không giải quyết được nguyên nhân.

## 14. Những hiểu lầm thường gặp

**DNS chọn Pod hoặc phiên bản ứng dụng:** DNS thường chỉ đưa client đến edge hoặc địa chỉ mạng. Chọn phiên bản thường diễn ra ở gateway, load balancer, service mesh hoặc service endpoint.

**Pod Running nghĩa là nhận được lưu lượng:** Pod có thể Running nhưng chưa Ready, hoặc không khớp selector của Service.

**Service trong Kubernetes là một tiến trình proxy riêng:** Service là API abstraction; dataplane của cluster thực hiện chuyển tiếp theo cơ chế triển khai như kube-proxy hoặc eBPF.

**Load balancer chỉ phân phối đều:** thuật toán, trọng số, health check, kết nối dài và session affinity đều ảnh hưởng đến phân phối thực tế.

**Readiness probe kiểm tra toàn bộ dịch vụ từ góc nhìn người dùng:** probe thường chỉ kiểm tra instance từ một vị trí trong cluster. Cần synthetic check từ bên ngoài và theo dõi SLI/SLO.

**Đổi DNS sẽ chuyển traffic ngay lập tức:** TTL và cache ở nhiều lớp khiến thay đổi có thể lan truyền chậm và không đồng nhất.

**TLS kết thúc ở edge nghĩa là toàn bộ đường đi đã được bảo vệ:** cần kiểm tra riêng từng chặng edge-to-origin và proxy-to-workload.

**Tăng canary weight tương đương tăng đúng tỷ lệ request:** kết nối keep-alive, HTTP/2, WebSocket, sticky session và thời lượng request có thể làm tỷ lệ quan sát khác trọng số cấu hình.

## 15. Checklist xác minh đường đi của yêu cầu

- [ ] DNS trả về bản ghi và địa chỉ đúng cho domain, vùng và môi trường.
- [ ] TTL, CNAME và cache được hiểu rõ khi thay đổi định tuyến.
- [ ] TLS certificate đúng hostname, còn hạn và có trust chain hợp lệ.
- [ ] CDN/WAF chuyển request đúng origin và không cache nhầm dữ liệu động.
- [ ] Load balancer có listener, target và health check đúng.
- [ ] Ingress/API gateway có rule host, path, header và timeout chính xác.
- [ ] Forwarded headers chỉ được tin từ proxy đáng tin cậy.
- [ ] Service selector khớp Pod và EndpointSlice có endpoint ready.
- [ ] Network policy và firewall cho phép đúng luồng cần thiết.
- [ ] Traffic policy chọn đúng phiên bản và có ngưỡng dừng rollout.
- [ ] Kết nối dài, session affinity và graceful draining được tính đến.
- [ ] Log, metric và trace có thể liên kết request với release ID hoặc version.
- [ ] Có kiểm tra từ góc nhìn client bên ngoài sau khi triển khai.

## Kết luận

Yêu cầu từ tên miền đến phiên bản ứng dụng đi qua nhiều lớp: DNS, kết nối và TLS, edge/CDN/WAF, load balancer, ingress hoặc gateway, service discovery và endpoint của workload. Mỗi lớp giải quyết một nhiệm vụ riêng và có tín hiệu sức khỏe, cấu hình cùng cách quan sát khác nhau. Việc hiểu rõ điểm nào phân giải tên, điểm nào định tuyến dịch vụ và điểm nào chọn phiên bản giúp đội triển khai kiểm soát rollout, khoanh vùng sự cố và xác minh lưu lượng thực sự đến đúng instance đã được phê duyệt.
