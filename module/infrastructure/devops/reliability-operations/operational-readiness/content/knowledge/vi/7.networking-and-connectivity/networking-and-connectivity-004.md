# Đánh giá cân bằng tải, định tuyến và kiểm tra tình trạng đích

Trước khi đưa dịch vụ vào production, nhóm cần xác minh lưu lượng được đưa đến đúng đích, được phân phối theo cách phù hợp với năng lực hệ thống và có thể tránh những đích đang không phục vụ được. Cân bằng tải và định tuyến ảnh hưởng trực tiếp đến khả năng sẵn sàng, độ trễ, phạm vi lan truyền sự cố và khả năng phục hồi khi instance, node hoặc vùng triển khai gặp lỗi.

Trong Operational Readiness Review (ORR), không chỉ kiểm tra load balancer đã được tạo hay endpoint health check trả về thành công. Cần hiểu đường đi của request từ người dùng đến workload, chính sách chọn đích, cách xác định đích khỏe, thời gian loại bỏ và đưa đích trở lại, hành vi khi không còn đích khỏe, cũng như bằng chứng cho thấy các cơ chế đó hoạt động đúng trong tình huống lỗi.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, nội dung này giúp nhóm đánh giá kiến trúc mạng và kết nối theo góc nhìn vận hành: ai sở hữu từng lớp, lưu lượng được định tuyến ra sao, kiểm tra tình trạng đích có phản ánh khả năng phục vụ thực tế không và nhóm trực có thể chẩn đoán, xử lý, khôi phục khi đường đi của request bị gián đoạn hay không.

## 1. Phân biệt cân bằng tải, định tuyến và health check

Ba cơ chế phối hợp với nhau nhưng giải quyết các bài toán khác nhau:

- **Cân bằng tải (load balancing):** phân phối request hoặc connection đến một tập đích theo chính sách đã cấu hình, nhằm sử dụng tài nguyên, duy trì khả năng phục vụ và tránh tập trung tải vào một đích.
- **Định tuyến (routing):** quyết định request đi qua đường nào và đến dịch vụ hoặc đích nào dựa trên địa chỉ, giao thức, hostname, path, header, phiên bản, vùng hoặc chính sách khác.
- **Kiểm tra tình trạng đích (health check):** thu thập tín hiệu để xác định một đích có đủ điều kiện nhận lưu lượng hay không. Kết quả thường được dùng để đưa đích ra khỏi hoặc trở lại tập đích có thể nhận request.

Ví dụ, một request HTTPS có thể đi qua DNS, CDN, WAF, load balancer, ingress controller, service mesh và cuối cùng đến một pod. DNS chọn địa chỉ dịch vụ; load balancer chọn node hoặc target; ingress chọn backend theo hostname và path; service mesh có thể chọn endpoint trong cụm. Health check ở mỗi lớp có thể kiểm tra một khía cạnh khác nhau.

Một đích trả lời health check thành công chưa chắc đáp ứng được hành trình nghiệp vụ. Ngược lại, một endpoint health check lỗi không nhất thiết chứng minh toàn bộ dịch vụ đã hỏng. Cần xác định chính xác tín hiệu đang đo điều gì và quyết định nào sẽ dựa trên tín hiệu đó.

## 2. Vẽ đường đi của lưu lượng trước khi đánh giá

Bắt đầu bằng một luồng request thực tế từ người dùng hoặc hệ thống gọi API. Với mỗi hop, ghi tên thành phần, giao thức, điểm kết thúc TLS, chính sách định tuyến, đích tiếp theo và owner vận hành.

Ví dụ kiến trúc:

~~~mermaid
flowchart TD
    U["Người dùng / API client"] --> D["DNS"]
    D --> E["CDN / WAF / Edge"]
    E --> L["Load balancer"]
    L --> I["Ingress / API gateway"]
    I --> S["Service discovery / mesh"]
    S --> P1["Pod / instance A"]
    S --> P2["Pod / instance B"]
    S --> P3["Pod / instance C"]
    P1 --> DB["Database / dependency"]
    P2 --> DB
    P3 --> DB
    H["Health checker"] -. "Probe" .-> P1
    H -. "Probe" .-> P2
    H -. "Probe" .-> P3
~~~

Đường đi thực tế có thể khác. Một số môi trường dùng network load balancer trước ingress; một số dùng service mesh sidecar để cân bằng tải giữa các endpoint; một số dùng DNS-based routing để phân phối giữa các vùng. Không giả định có đủ mọi lớp. Hãy dựa trên cấu hình production và xác nhận cả đường đi của request lẫn đường đi của health probe.

Với từng hop, trả lời:

1. Thành phần nhận lưu lượng là gì và được triển khai ở đâu?
2. Nó chọn đích dựa trên thông tin nào?
3. Giao thức, port, TLS và timeout được cấu hình ra sao?
4. Health check được thực hiện bởi thành phần nào, từ mạng nào và đến endpoint nào?
5. Nếu hop hoặc đích lỗi, lưu lượng được chuyển hướng, retry, từ chối hay chờ?
6. Nhóm nào sở hữu cấu hình, cảnh báo và thao tác phục hồi?

Sơ đồ phải thể hiện các điểm kết thúc TLS, ranh giới mạng tin cậy, vùng triển khai và phụ thuộc quan trọng. Đây là cơ sở để phát hiện lỗi định tuyến, firewall, security group, certificate, DNS hoặc cấu hình health check.

## 3. Phân biệt các lớp cân bằng tải

### 3.1. Cân bằng tải Layer 4

Cân bằng tải Layer 4 hoạt động chủ yếu ở tầng transport, thường dựa trên địa chỉ IP, port và giao thức TCP/UDP. Nó phân phối connection hoặc luồng gói tin mà không cần hiểu nội dung HTTP.

Đặc điểm:

- Có thể xử lý lưu lượng TCP/UDP và các giao thức không phải HTTP.
- Thường có overhead thấp và phù hợp với lưu lượng lớn.
- Chính sách lựa chọn đích thường dựa trên connection, tuple mạng hoặc thuật toán phân phối.
- Không thể định tuyến theo path hoặc header HTTP nếu không có lớp ứng dụng bổ sung.
- Cần hiểu connection persistence, timeout, NAT và hành vi khi một connection đang tồn tại mà target bị loại.

Ví dụ, một TCP load balancer phân phối connection đến các instance của dịch vụ. Khi instance bị đánh dấu unhealthy, connection mới được chuyển đến các target còn khỏe. Connection đang mở có thể bị đóng hoặc tiếp tục tùy sản phẩm và cấu hình; nhóm phải kiểm tra hành vi thực tế.

### 3.2. Cân bằng tải Layer 7

Cân bằng tải Layer 7 hiểu giao thức ứng dụng, phổ biến là HTTP/HTTPS. Nó có thể chọn backend theo hostname, path, method, header, cookie hoặc thuộc tính request khác.

Đặc điểm:

- Có thể định tuyến nhiều dịch vụ qua một điểm vào.
- Hỗ trợ TLS termination, header rewrite, redirect, authentication integration hoặc policy ở tầng ứng dụng tùy sản phẩm.
- Có thể quan sát status code và một số thuộc tính HTTP để đánh giá đích.
- Cần quản lý timeout, request body, keep-alive, HTTP/2, WebSocket và giới hạn kích thước request.
- Cấu hình sai path, header hoặc rule ưu tiên có thể khiến request đến nhầm backend.

Ví dụ:

~~~text
api.example.com/orders/*   -> Order API
api.example.com/payments/* -> Payment API
admin.example.com/*        -> Admin API
~~~

Khi dùng Layer 7, hãy kiểm tra thứ tự rule, default backend, hành vi khi không có rule khớp, cách chuyển tiếp header và thông tin client IP. Đừng để một route mặc định vô tình chuyển request nhạy cảm đến dịch vụ không đúng.

### 3.3. DNS-based và global traffic routing

DNS hoặc global traffic manager có thể phân phối người dùng giữa nhiều vùng hoặc địa điểm dựa trên latency, địa lý, trọng số, tình trạng vùng hoặc chính sách failover.

Điểm cần lưu ý:

- DNS resolver và client có thể cache câu trả lời theo TTL; thay đổi record không lập tức chuyển toàn bộ người dùng.
- Health check của global routing có thể khác health check của load balancer trong từng vùng.
- Failover vùng cần kiểm tra cả dữ liệu, dependency, capacity và khả năng tiếp nhận tải tăng thêm.
- Geo-routing có thể chịu ảnh hưởng của vị trí resolver hoặc chính sách quyền riêng tư, không nhất thiết phản ánh chính xác vị trí người dùng.
- Một vùng khỏe về network vẫn có thể không đủ năng lực hoặc chưa có dữ liệu cần thiết để phục vụ.

Không coi việc đổi DNS là cơ chế failover tức thời. Cần đo thời gian thực tế từ lúc phát hiện lỗi đến khi phần lớn client chuyển sang vùng dự phòng.

## 4. Chọn chính sách phân phối lưu lượng

Thuật toán cân bằng tải ảnh hưởng đến độ trễ, mức sử dụng tài nguyên và khả năng cô lập đích có vấn đề. Chọn chính sách theo đặc điểm request và workload.

| Chính sách | Cách hoạt động | Phù hợp khi | Điểm cần kiểm tra |
|---|---|---|---|
| Round robin | Lần lượt phân phối request/connection qua các đích | Các đích tương đối đồng nhất, thời gian xử lý tương tự | Request dài/ngắn khác nhau có thể làm tải thực tế lệch |
| Weighted round robin | Phân phối theo trọng số cấu hình | Target có năng lực khác nhau hoặc rollout theo tỷ lệ | Trọng số phải phản ánh capacity và được cập nhật khi scale |
| Least connections | Ưu tiên đích có ít connection đang hoạt động | Connection có thời gian sống khác nhau | Số connection không luôn phản ánh CPU hoặc công việc thực tế |
| Least response time | Ưu tiên đích có thời gian phản hồi thấp theo cách đo của sản phẩm | Độ trễ giữa các đích khác biệt | Cần tránh phản ứng quá mức với biến động ngắn |
| Random | Chọn đích ngẫu nhiên | Tập target đồng nhất và cần chính sách đơn giản | Phân phối ngắn hạn có thể không đều |
| Consistent hashing | Ánh xạ key/client đến đích ổn định tương đối | Cần locality hoặc giảm thay đổi mapping khi thêm/bớt target | Phân phối lệch, hot key và xử lý khi target biến mất |
| Source-IP affinity | Giữ client IP gắn với một target | Ứng dụng cần affinity tạm thời và mô hình client phù hợp | NAT có thể gom nhiều người dùng vào một IP; không thay thế shared state |

Thuật toán chỉ là một phần của quyết định. Cần xem xét:

- Các target có cùng cấu hình và năng lực hay không.
- Request có thời gian xử lý đồng đều hay có request rất dài.
- Connection có được tái sử dụng lâu dài không.
- Có yêu cầu sticky session hoặc locality không.
- Target mới được thêm vào có nhận tải ngay hay warm-up trước.
- Khi target bị loại, connection và request đang xử lý được giải quyết ra sao.

Nếu workload có request dài, least connections có thể hữu ích hơn round robin, nhưng không phải lúc nào cũng phản ánh chính xác mức bận. Với ứng dụng stateless, thường nên tránh affinity không cần thiết để có thể phân phối linh hoạt và scale tốt hơn.

## 5. Định tuyến theo vùng, phiên bản và trạng thái rollout

Một dịch vụ có thể chạy nhiều phiên bản hoặc ở nhiều vùng. Định tuyến phải làm rõ request nào được gửi đến đâu và cách thay đổi chính sách khi triển khai.

### Định tuyến theo phiên bản

Các cách phổ biến:

- **Blue/green:** hai môi trường tồn tại song song; chuyển lưu lượng từ môi trường cũ sang môi trường mới sau khi kiểm chứng.
- **Canary:** chỉ gửi một tỷ lệ lưu lượng nhỏ đến phiên bản mới, theo dõi kết quả rồi tăng dần.
- **Weighted routing:** phân phối theo trọng số giữa nhiều backend hoặc phiên bản.
- **Header/cookie routing:** chọn phiên bản theo nhóm người dùng, request hoặc cookie trong phạm vi thử nghiệm.

Với mỗi chiến lược, xác định ai được thay đổi trọng số, điều kiện tăng/giảm lưu lượng, tiêu chí rollback và thời gian cần để chuyển toàn bộ request. Theo dõi cả chỉ số đầu cuối và chỉ số theo phiên bản; số liệu tổng hợp có thể che khuất lỗi chỉ xảy ra ở canary.

### Định tuyến giữa các vùng

Khi có nhiều vùng, cần xác định:

- Vùng chính và vùng dự phòng cho từng hành trình.
- Cơ chế chọn vùng: latency, địa lý, trọng số hay failover.
- Dữ liệu được replication theo hướng nào và độ trễ tối đa.
- Vùng dự phòng có đủ capacity khi nhận tải chuyển đến không.
- Các dependency dùng chung hoặc nhà cung cấp có còn truy cập được từ vùng dự phòng không.
- Điều kiện failback về vùng chính và cách tránh chuyển qua lại liên tục.

Một vùng không được xem là sẵn sàng chỉ vì endpoint health check trả thành công. Cần xác nhận dữ liệu, secret, chứng chỉ, quyền, queue, kết nối và năng lực của toàn bộ hành trình.

## 6. Health check: kiểm tra điều gì và ở lớp nào?

Health check là tín hiệu hỗ trợ quyết định vận hành. Cần thiết kế endpoint và probe sao cho phản ánh đúng trạng thái mà thành phần điều phối cần biết.

### 6.1. Liveness

Liveness trả lời câu hỏi: tiến trình có còn hoạt động theo cách cần thiết để tiếp tục chạy không? Nếu liveness thất bại liên tục, nền tảng có thể restart container hoặc process.

Liveness nên phát hiện tình trạng tiến trình bị treo hoặc không thể tiến triển. Nó thường không nên phụ thuộc trực tiếp vào mọi dịch vụ bên ngoài, vì một database tạm thời chậm có thể khiến tất cả instance bị restart đồng loạt, làm sự cố nặng hơn.

### 6.2. Readiness

Readiness trả lời câu hỏi: instance có sẵn sàng nhận request mới không? Nếu readiness thất bại, hệ thống điều phối hoặc load balancer có thể ngừng gửi lưu lượng đến instance, trong khi tiến trình vẫn tiếp tục chạy.

Readiness có thể xét:

- Ứng dụng đã khởi tạo xong và nạp cấu hình cần thiết.
- Listener và route quan trọng đã sẵn sàng.
- Kết nối đến dependency bắt buộc ở trạng thái phù hợp.
- Instance chưa trong quá trình shutdown hoặc draining.
- Workload có đủ tài nguyên hoặc khả năng xử lý theo chính sách.

Không đưa mọi dependency tùy chọn vào readiness. Nếu dịch vụ email không khả dụng nhưng API vẫn có thể tạo đơn và xếp email vào queue, đánh dấu toàn bộ API unready có thể gây gián đoạn không cần thiết.

### 6.3. Startup probe

Startup probe cho phép ứng dụng có thời gian khởi động lâu mà không bị liveness hoặc readiness đánh giá quá sớm. Trong Kubernetes, startup probe có thể trì hoãn việc thực hiện liveness và readiness cho đến khi quá trình khởi động được xác nhận.

Phải cấu hình ngưỡng và thời gian đủ để bao phủ cold start hợp lý, nhưng không quá dài đến mức che giấu instance khởi động thất bại.

### 6.4. Health check của load balancer

Health check ở load balancer thường dùng để xác định target có được nhận lưu lượng hay không. Nó có thể là TCP connect, HTTP GET, HTTPS request hoặc giao thức riêng tùy sản phẩm.

Một TCP check thành công chỉ chứng minh có thể thiết lập kết nối TCP đến port đó; nó không chứng minh ứng dụng đã sẵn sàng xử lý request. Một HTTP 200 ở endpoint tĩnh cũng không chứng minh database hoặc luồng nghiệp vụ hoạt động. Chọn loại probe theo điều mà load balancer cần quyết định.

### So sánh các loại health check

| Loại | Câu hỏi | Hành động thường liên quan | Rủi ro nếu thiết kế sai |
|---|---|---|---|
| Liveness | Tiến trình còn hoạt động không? | Restart process/container | Restart liên tục do phụ thuộc bên ngoài lỗi |
| Readiness | Instance có nhận request mới được không? | Đưa vào/ra khỏi endpoint pool | Nhận tải khi chưa sẵn sàng hoặc bị loại quá rộng |
| Startup | Ứng dụng đã khởi động xong chưa? | Cho phép các probe khác bắt đầu | Chờ quá lâu hoặc đánh giá sớm |
| Load balancer target health | Target có nhận lưu lượng từ lớp này được không? | Gửi hoặc ngừng gửi request/connection | Probe không đại diện cho khả năng phục vụ |
| Synthetic/end-to-end | Hành trình thực tế có hoàn tất không? | Cảnh báo, điều tra hoặc chuyển hướng theo chính sách | Probe gây tải hoặc tạo dữ liệu nghiệp vụ không kiểm soát |

## 7. Thiết kế health check đáng tin cậy

Một health check hữu ích phải có ngữ nghĩa rõ ràng, chi phí thấp, thời gian phản hồi ổn định và không tạo ra tác động phụ.

### Endpoint và nội dung phản hồi

Định nghĩa endpoint rõ ràng, ví dụ:

~~~text
/health/live
/health/ready
/health/startup
~~~

Các đường dẫn trên chỉ là quy ước minh họa. Tổ chức có thể dùng endpoint khác hoặc cơ chế probe riêng. Điều quan trọng là tài liệu mô tả rõ:

- Mã trạng thái khi khỏe, chưa sẵn sàng và khi kiểm tra thất bại.
- Các dependency được kiểm tra và mức độ bắt buộc.
- Thời gian timeout và tần suất gọi.
- Dữ liệu nhạy cảm không được tiết lộ trong response.
- Endpoint có được bảo vệ khỏi truy cập công khai hoặc lạm dụng hay không.

Response health check nên ngắn, không trả stack trace, connection string, hostname nội bộ nhạy cảm hoặc thông tin bí mật. Nếu cần chi tiết cho người vận hành, cung cấp qua dashboard hoặc endpoint quản trị được kiểm soát.

### Timeout, interval và threshold

Các tham số quan trọng:

- **Interval:** khoảng thời gian giữa các lần probe.
- **Timeout:** thời gian tối đa chờ một probe.
- **Healthy threshold:** số lần probe thành công cần thiết trước khi target được xem là khỏe trở lại.
- **Unhealthy threshold:** số lần probe thất bại liên tiếp trước khi target bị đánh dấu unhealthy.
- **Initial delay/grace period:** khoảng chờ trước khi bắt đầu probe, nếu nền tảng hỗ trợ.
- **Deregistration/drain delay:** khoảng thời gian cho request hoặc connection hiện tại hoàn tất khi target rời pool.

Ngưỡng quá nhạy có thể loại target vì một đợt GC pause hoặc network jitter ngắn. Ngưỡng quá lỏng có thể giữ target lỗi trong pool quá lâu. Hãy chọn dựa trên thời gian khởi động, độ trễ bình thường, thời gian phát hiện lỗi mà nghiệp vụ chấp nhận và thời gian chuyển hướng cần đạt.

Ví dụ minh họa: probe mỗi 10 giây, timeout 2 giây, cần 3 lần thất bại liên tiếp mới loại target và 2 lần thành công liên tiếp để đưa trở lại. Đây không phải cấu hình mặc định cho mọi dịch vụ. Cần tính cả độ trễ phát hiện, cơ chế probe của sản phẩm và hành vi khi có nhiều health checker.

### Tránh health check tạo hiệu ứng dây chuyền

- Không thực hiện truy vấn nặng hoặc thao tác ghi dữ liệu trong mỗi probe.
- Không để health check đồng thời khởi tạo hàng loạt kết nối mới đến dependency.
- Không restart mọi instance chỉ vì một dependency dùng chung đang lỗi.
- Tránh probe quá dày khiến dịch vụ nhỏ phải dành đáng kể tài nguyên cho việc tự kiểm tra.
- Không để endpoint health check bị chặn bởi xác thực người dùng thông thường nếu load balancer không thể cung cấp thông tin xác thực đó.
- Đảm bảo probe từ đúng network path và security policy mà target thực tế sử dụng.

## 8. Loại đích lỗi, phục hồi và draining

Khi target bị đánh dấu unhealthy, hệ thống thường ngừng gửi request mới đến target đó. Tuy nhiên, cần hiểu chính xác hành vi với request và connection đang tồn tại.

### Deregistration và connection draining

Khi scale down hoặc triển khai phiên bản mới, target cần được đưa ra khỏi pool theo trình tự an toàn:

1. Ngừng nhận request hoặc connection mới.
2. Đánh dấu instance đang draining để readiness không tiếp tục báo nhận lưu lượng.
3. Cho request đang xử lý hoàn tất trong giới hạn thời gian.
4. Xử lý connection dài hạn, WebSocket, streaming hoặc giao thức có trạng thái theo chính sách.
5. Sau thời gian drain, đóng connection còn lại và kết thúc instance.

Nếu shutdown quá sớm, request có thể bị reset giữa chừng. Nếu drain quá lâu, rollout hoặc scale down có thể bị chậm và giữ tài nguyên không cần thiết. Timeout của load balancer, ingress, application server và orchestrator cần tương thích với nhau.

### Đưa target trở lại

Một target vừa phục hồi không nên nhận toàn bộ tải ngay nếu cần warm-up cache, nạp dữ liệu hoặc khởi tạo connection pool. Xem xét slow start hoặc tăng trọng số dần nếu sản phẩm hỗ trợ. Theo dõi error rate và latency khi target trở lại.

Nếu health check dao động quanh ngưỡng, target có thể liên tục bị thêm vào rồi loại ra. Dùng threshold, hysteresis, cooldown hoặc chính sách tương đương để tránh flapping. Điều tra nguyên nhân gốc như quá tải, GC, dependency timeout hoặc network instability.

## 9. Retry, timeout và circuit breaker trong đường đi request

Cân bằng tải và định tuyến thường phối hợp với retry và timeout. Cấu hình không nhất quán có thể làm tăng tải và kéo dài thời gian lỗi.

### Timeout theo từng hop

Một request có thể đi qua client, edge, load balancer, gateway, service mesh, ứng dụng và dependency. Mỗi lớp có timeout riêng. Nếu timeout của lớp ngoài ngắn hơn lớp trong, client có thể bỏ request trong khi backend vẫn tiếp tục xử lý. Nếu lớp ngoài dài hơn nhiều, người dùng phải chờ lâu và tài nguyên bị giữ.

Thiết kế timeout theo ngân sách thời gian đầu cuối:

- Xác định thời gian tối đa người dùng hoặc caller chấp nhận.
- Chia ngân sách cho các hop và dependency.
- Đảm bảo deadline được truyền xuống hoặc các timeout tương thích.
- Có thời gian dành cho phản hồi lỗi, cleanup hoặc fallback.
- Không giữ request vô thời hạn khi dependency không phản hồi.

### Retry có kiểm soát

Retry có thể giúp vượt qua lỗi tạm thời, nhưng cũng có thể nhân tải khi hệ thống đang quá tải. Cần:

- Chỉ retry lỗi có khả năng tạm thời và thao tác có thể retry an toàn.
- Dùng giới hạn số lần, exponential backoff và jitter.
- Tôn trọng deadline đầu cuối.
- Tránh retry đồng thời ở nhiều lớp khiến số lần thử nhân lên.
- Dùng idempotency key hoặc cơ chế tương đương với thao tác tạo giao dịch.
- Ghi nhận retry count và tỷ lệ retry để phát hiện vòng lặp lỗi.

### Circuit breaker và outlier detection

Circuit breaker có thể tạm ngừng gửi request đến dependency hoặc target liên tục lỗi, cho phép hệ thống phục hồi và tránh làm tăng tải. Outlier detection có thể phát hiện endpoint có tỷ lệ lỗi hoặc độ trễ bất thường so với các endpoint khác.

Các cơ chế này cần ngưỡng, cửa sổ quan sát, thời gian mở circuit, cách thử lại và cách phục hồi rõ ràng. Không cấu hình để một lỗi ngắn khiến toàn bộ target bị loại; cũng không để circuit mở mãi mà không có cơ chế kiểm tra lại.

## 10. Các rủi ro mạng và cấu hình cần rà soát

### DNS và phân giải tên

- Record có đúng hostname, địa chỉ, TTL và môi trường không?
- Resolver có thể truy cập DNS server cần thiết không?
- Thay đổi record mất bao lâu mới có hiệu lực với client thực tế?
- Có split-horizon DNS hoặc private zone cần kiểm tra không?
- Khi vùng hoặc endpoint lỗi, DNS failover có thể bị cache giữ lại trong bao lâu?

### TLS và chứng chỉ

- TLS kết thúc tại edge, load balancer, ingress hay ứng dụng?
- Kết nối giữa các hop có được mã hóa theo yêu cầu không?
- Chứng chỉ có đúng hostname, chain và thời hạn không?
- Có quy trình gia hạn và cảnh báo hết hạn không?
- Health check HTTPS có xác minh certificate theo cách phù hợp không?
- Khi rotate certificate, các kết nối cũ và mới chuyển đổi thế nào?

### Firewall, security group và network policy

- Probe source có được phép kết nối đến target port không?
- Đường đi của request và health check có cùng chính sách mạng cần thiết không?
- Có rule nào vô tình cho phép truy cập rộng hoặc chặn traffic hợp lệ không?
- Network policy có được áp dụng nhất quán giữa các replica và vùng không?
- Có đường quản trị riêng và audit thay đổi rule không?

### Header và danh tính client

Với proxy hoặc load balancer, header như X-Forwarded-For, Forwarded và X-Forwarded-Proto cần được xử lý đúng. Chỉ tin header từ proxy đáng tin cậy; nếu chấp nhận giá trị do client tùy ý gửi, log, rate limit hoặc kiểm soát truy cập theo IP có thể bị giả mạo.

### Connection pool và giới hạn kết nối

Load balancer có thể phân phối request đều nhưng mỗi target vẫn có thể cạn connection đến database hoặc dependency. Kiểm tra:

- Số connection tối đa từ tất cả replica cộng lại.
- Keep-alive và idle timeout giữa các hop.
- Connection reuse, pool size và thời gian chờ lấy connection.
- Hành vi khi dependency đóng connection hoặc reset.
- Giới hạn file descriptor, ephemeral port và NAT connection tracking.

## 11. Kịch bản lỗi cần diễn tập

Một cấu hình chỉ được xem là đáng tin cậy khi nhóm đã kiểm tra hành vi trong điều kiện phù hợp. Nên chọn các kịch bản đại diện:

| Kịch bản | Hành vi mong đợi | Bằng chứng cần thu |
|---|---|---|
| Một target trả lỗi liên tục | Target bị loại khỏi pool trong thời gian chấp nhận được; request chuyển sang target khỏe | Probe timeline, target health transition, error rate |
| Một target phản hồi chậm | Outlier hoặc timeout policy giới hạn tác động; không làm nghẽn toàn pool | Latency theo target, timeout và retry count |
| Một target khởi động lại | Readiness ngăn nhận tải sớm; target trở lại sau khi khởi tạo | Probe status, log startup và request distribution |
| Scale down khi có request dài | Target drain; request được hoàn tất hoặc kết thúc theo chính sách | Active connection, termination log và client error |
| Cache hoặc dependency dùng chung lỗi | Health check không gây restart dây chuyền; fallback hoặc cảnh báo hoạt động | Readiness/liveness, dependency metrics và alert |
| Một vùng mất kết nối | Lưu lượng chuyển theo chính sách; vùng còn lại đủ capacity và dữ liệu | DNS/global routing, latency, capacity và kết quả nghiệp vụ |
| Canary có tỷ lệ lỗi cao | Trọng số không tăng; rollback được kích hoạt theo điều kiện | Metric theo version, routing weight và rollback record |
| Health check bị chặn bởi firewall | Cảnh báo chỉ ra lỗi probe/network; không nhầm với ứng dụng crash | Probe source, flow log, firewall rule và target log |

Diễn tập cần được thực hiện trong môi trường có kiểm soát hoặc theo kế hoạch được phê duyệt, với tiêu chí dừng rõ ràng. Không gây lỗi trên production chỉ để thử nếu chưa có kế hoạch, người điều phối và phương án khôi phục phù hợp.

## 12. Quan sát và cảnh báo cho load balancing

Nhóm vận hành cần có dashboard thể hiện cả trạng thái phân phối lưu lượng và tác động lên người dùng.

| Nhóm tín hiệu | Metric/log cần xem | Câu hỏi vận hành |
|---|---|---|
| Lưu lượng | Request rate, connection count, bytes in/out | Lưu lượng có phân phối đúng và có đột biến không? |
| Phân phối target | Request/connection theo target, weight, active target count | Có target bị quá tải hoặc không nhận traffic không? |
| Tình trạng đích | Healthy/unhealthy count, probe latency, reason code | Vì sao target bị loại hoặc chưa trở lại? |
| Chất lượng request | 4xx/5xx, timeout, reset, retry, latency p50/p95/p99 | Người dùng có gặp lỗi hoặc chậm không? |
| Kết nối | TLS handshake errors, connection failures, pool wait, idle timeout | Lỗi nằm ở network, TLS hay ứng dụng? |
| Định tuyến | Route match, backend selection, version/region distribution | Request có đến đúng dịch vụ, phiên bản và vùng không? |
| Khả năng phục hồi | Failover count, drain duration, target recovery time | Chuyển hướng và phục hồi mất bao lâu? |
| Năng lực | CPU, memory, queue depth, connection saturation theo target | Target còn đủ khả năng nhận thêm tải không? |

Dashboard nên hỗ trợ lọc theo vùng, backend, phiên bản, hostname hoặc route. Dữ liệu tổng hợp toàn dịch vụ có thể che khuất lỗi chỉ xảy ra ở một nhóm target hoặc một vùng.

### Cảnh báo nên gắn với hành động

Ví dụ cảnh báo:

- Số target healthy giảm dưới mức tối thiểu cần để phục vụ tải hiện tại.
- Tỷ lệ probe thất bại tăng hoặc target flapping.
- 5xx hoặc timeout đầu cuối tăng vượt ngưỡng.
- Một target nhận tải lệch bất thường hoặc có latency cao kéo dài.
- Tất cả target của một route hoặc vùng đều unhealthy.
- TLS certificate sắp hết hạn hoặc handshake error tăng.
- Connection pool hoặc NAT port tiến gần giới hạn.
- Failover đã xảy ra nhưng vùng dự phòng đang tiến đến ngưỡng capacity.

Mỗi cảnh báo cần owner, severity, điều kiện kích hoạt, cách xác nhận, runbook và tuyến chuyển cấp. Không cảnh báo chỉ vì một probe đơn lẻ thất bại nếu chưa có bằng chứng hoặc chính sách yêu cầu phản ứng tức thời.

## 13. Ví dụ: đánh giá đường vào của dịch vụ đặt hàng

Giả sử dịch vụ đặt hàng chạy ba replica trong một vùng, phía trước có HTTPS load balancer và ingress. Load balancer kiểm tra endpoint readiness của từng target; ingress định tuyến theo path đến Order API hoặc Payment API.

Nhóm cần xác nhận:

1. DNS trỏ đúng hostname production và TTL phù hợp với kế hoạch failover.
2. Chứng chỉ TLS còn hiệu lực, hostname khớp và gia hạn có cảnh báo.
3. Load balancer chỉ gửi traffic đến target đã đăng ký và healthy.
4. Readiness chỉ thành công sau khi ứng dụng đã nạp cấu hình và mở listener cần thiết.
5. Lỗi Payment API không khiến Order API bị đánh dấu unhealthy nếu Order API vẫn có thể lưu đơn chờ và xử lý theo thiết kế.
6. Ingress route phân biệt đúng path và không chuyển nhầm API quản trị ra public.
7. Khi một replica lỗi, hai replica còn lại chịu được tải và cảnh báo phản ánh số target giảm.
8. Khi deploy phiên bản mới, target cũ được drain; request đang xử lý không bị cắt đột ngột.
9. Khi cả vùng không phục vụ được, global routing chuyển sang vùng dự phòng theo chính sách đã kiểm chứng, với dữ liệu và capacity phù hợp.

Trong diễn tập, nhóm cố ý làm một target trả lỗi readiness. Load balancer ngừng gửi request mới đến target đó; metric cho thấy số healthy target giảm, nhưng tỷ lệ hoàn tất đơn vẫn nằm trong mục tiêu nhờ hai target còn lại. Runbook hướng dẫn kiểm tra log, probe, resource và dependency trước khi thay target. Sau khi khôi phục, target cần vượt qua healthy threshold và warm-up trước khi nhận đủ lưu lượng.

Nếu cả ba target cùng unhealthy do readiness kiểm tra một database dùng chung đang tạm thời mất kết nối, cần xem lại ngữ nghĩa readiness. Nếu dịch vụ có thể phục vụ một số thao tác an toàn hoặc xếp hàng công việc, việc loại toàn bộ target có thể làm tăng phạm vi gián đoạn. Quyết định này phải dựa trên yêu cầu nghiệp vụ và hành vi thực tế, không chỉ để probe “xanh”.

## 14. Hồ sơ và bằng chứng cần có cho ORR

Phần mạng và kết nối trong hồ sơ dịch vụ nên có:

| Hồ sơ | Nội dung |
|---|---|
| Traffic flow diagram | Đường đi request, hop, giao thức, port, TLS termination và vùng |
| Routing inventory | Hostname, path, rule, backend, weight, priority và owner |
| Load balancing policy | Thuật toán, affinity, connection handling, timeout và slow start |
| Target inventory | Danh sách target, vùng, port, capacity và cách đăng ký/loại bỏ |
| Health check specification | Endpoint, loại probe, interval, timeout, threshold và dependency được kiểm tra |
| Failover plan | Điều kiện chuyển hướng, vùng đích, capacity, dữ liệu và failback |
| Network/security rules | Firewall, security group, network policy và probe source |
| TLS/DNS record | Certificate, expiry, renewal, hostname, record và TTL |
| Observability | Dashboard, alert, log, probe result và metric theo target/route |
| Runbook | Chẩn đoán, loại target, drain, rollback, failover và phục hồi |
| Test evidence | Kết quả health check, load test, failover, draining và diễn tập lỗi |
| Ownership | Nhóm sở hữu load balancer, DNS, ingress, mạng, ứng dụng và lịch trực |

Với mỗi bằng chứng, ghi môi trường, phiên bản cấu hình, ngày kiểm tra, người xác nhận và liên kết đến nguồn. Ảnh chụp dashboard đơn lẻ không đủ nếu không biết thời điểm, bộ lọc và tình huống đã kiểm tra.

## 15. Checklist readiness

| Câu hỏi | Điều kiện có thể chấp nhận |
|---|---|
| Đường đi request production đã rõ chưa? | Có sơ đồ hop, vùng, giao thức và owner |
| Các lớp routing và load balancing có mục đích rõ không? | Biết rule, backend, thuật toán, weight và default behavior |
| Target có đủ capacity và phân phối hợp lý không? | Đã kiểm tra tải, số target tối thiểu và tải khi mất một target |
| Health check phản ánh đúng trạng thái cần quyết định không? | Liveness, readiness, startup và target health có ngữ nghĩa riêng |
| Timeout và threshold có phù hợp không? | Có lý do dựa trên startup, latency và thời gian phát hiện lỗi |
| Target có được drain an toàn không? | Request dài, keep-alive và shutdown đã được kiểm chứng |
| Retry và timeout có giới hạn không? | Không retry không kiểm soát; thao tác không idempotent được bảo vệ |
| DNS, TLS và network policy có đúng không? | Hostname, certificate, firewall và probe path được xác nhận |
| Failover vùng có thể thực hiện được không? | Có dữ liệu, capacity, runbook và kết quả thử |
| Có thể chẩn đoán sự cố định tuyến không? | Dashboard theo target/route/region và alert có owner |
| Nhóm trực có thể xử lý không? | Có runbook, quyền truy cập và tuyến escalation |

Các mục chưa đạt phải được ghi thành blocker hoặc rủi ro có owner, biện pháp giảm thiểu và thời hạn. Nếu số target khỏe không đủ để chịu tải dự kiến, hoặc không có cách phát hiện khi toàn bộ route mất khả năng phục vụ, không nên xem phần cân bằng tải và định tuyến là đã sẵn sàng.

## 16. Những sai lầm thường gặp

**Chỉ kiểm tra load balancer tồn tại.** Cần kiểm tra đường đi, rule, target, health check, timeout và hành vi khi lỗi.

**Dùng TCP check để kết luận ứng dụng khỏe.** TCP connect không chứng minh route HTTP hoặc dependency nghiệp vụ hoạt động. Chọn probe theo quyết định cần đưa ra.

**Để liveness phụ thuộc mọi dependency.** Dependency dùng chung lỗi có thể làm nhiều instance restart đồng loạt. Phân biệt khả năng tiến trình tiếp tục chạy với khả năng nhận request.

**Dùng một health endpoint cho mọi mục đích mà không định nghĩa ngữ nghĩa.** Liveness, readiness, startup và target health phục vụ các quyết định khác nhau. Tài liệu hóa điều gì làm probe thất bại.

**Không tính thời gian drain.** Scale down hoặc deploy có thể cắt request đang xử lý. Đồng bộ timeout giữa load balancer, gateway, ứng dụng và orchestrator.

**Retry ở nhiều lớp không giới hạn.** Một request có thể bị nhân lên nhiều lần khi client, gateway và service đều retry. Đặt deadline, giới hạn retry, backoff và idempotency.

**Dùng sticky session để che giấu trạng thái cục bộ.** Affinity có thể giảm chuyển instance nhưng không bảo vệ khi instance chết. Lưu trạng thái dùng chung khi hành trình yêu cầu.

**Giả định DNS failover tức thời.** Resolver và client có thể giữ cache. Đo thời gian chuyển hướng thực tế và xác minh vùng dự phòng.

**Không kiểm tra capacity khi mất target hoặc vùng.** Phần còn lại có thể bị quá tải ngay sau failover. Load test phải bao gồm tình huống mất một phần năng lực.

**Health check luôn xanh nhưng người dùng vẫn lỗi.** Probe hạ tầng có thể không đi qua hành trình thực tế. Kết hợp target health với synthetic và SLI đầu cuối.

## 17. Tiêu chí hoàn tất đánh giá cân bằng tải và định tuyến

Phần đánh giá có thể được xem là hoàn tất khi:

- Đường đi lưu lượng từ client đến workload và các phụ thuộc quan trọng đã được mô tả.
- Các lớp cân bằng tải và định tuyến, rule, thuật toán, backend, vùng và owner đã rõ.
- Chính sách phân phối tải phản ánh năng lực target, loại request và yêu cầu affinity.
- Liveness, readiness, startup và health check của load balancer có ngữ nghĩa, timeout và threshold được xác định.
- Hành vi khi target unhealthy, target phục hồi, draining, scale và rolling deployment đã được kiểm chứng.
- Timeout, retry, circuit breaker và connection handling không tạo retry storm hoặc cắt request ngoài dự kiến.
- DNS, TLS, firewall, network policy và đường đi của probe được xác nhận.
- Failover và failback có điều kiện, capacity, dữ liệu và runbook phù hợp.
- Dashboard, cảnh báo, log và metric cho target, route, version và region có thể hỗ trợ chẩn đoán.
- Nhóm trực có quyền truy cập, tài liệu và khả năng thực hiện các thao tác cần thiết.
- Bằng chứng kiểm thử được lưu và các rủi ro còn lại có owner cùng điều kiện xử lý.

Khi nhóm có thể giải thích request đi qua những lớp nào, vì sao một target được nhận hoặc bị loại, lưu lượng chuyển hướng ra sao khi lỗi và cách xác minh người dùng vẫn hoàn thành hành trình, cân bằng tải và định tuyến mới có đủ bằng chứng để được chấp nhận trong ORR.
