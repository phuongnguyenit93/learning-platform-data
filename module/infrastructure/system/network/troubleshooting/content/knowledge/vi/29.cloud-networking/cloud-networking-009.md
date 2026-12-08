# Đánh giá load balancer, health check và phân phối giữa các vùng

## Mục tiêu bài học

Bài học thuộc chương **Mạng đám mây** của mô-đun **NETWORK_TROUBLESHOOTING**. Trọng tâm là **đánh giá trạng thái và cách hoạt động thực tế của load balancer (LB), health check, sự phân phối traffic giữa các availability zones/vùng và cơ chế failover**, từ đó xác định điểm lỗi dựa trên bằng chứng. Một HTTP 503, một target báo `Unhealthy` hoặc lưu lượng lệch giữa các zone chưa đủ để kết luận nguyên nhân.

Định hướng của mô-đun **NETWORK_TROUBLESHOOTING** là rèn quy trình từ triệu chứng, phạm vi tác động tới DNS, IP, routing, TCP, TLS, HTTP/gRPC; dùng đo đạc, logs và packet capture để khoanh vùng thay vì sửa hạ tầng theo phỏng đoán. Các ví dụ dùng thuật ngữ chung cùng một số lệnh quan sát cho **AWS, Google Cloud và Azure**; cụ thể về thuật toán cân bằng, chính sách zone, status code, địa chỉ nguồn probe, log schema và khả năng fail-open **phụ thuộc loại LB, tier, phiên bản và nhà cung cấp**. Không xem các ví dụ như thuộc tính mặc định của mọi dịch vụ đám mây.

Sau bài học, người học có thể:

- Phân biệt LB **L4 TCP/UDP** với **L7 HTTP/HTTPS/gRPC**, frontend listener, routing rules, backend pools/target groups, target health và các chân kết nối.
- Vẽ đường DNS/GSLB/CDN/WAF → frontend LB → backend qua VPC/VNet/subnet/route/security policy, và định vị một timeout hoặc response code ở đúng hop.
- Phân biệt **LB health check**, readiness/liveness của ứng dụng, synthetic probe từ người dùng, monitoring/canary và khả năng xử lý request thực.
- Đọc `protocol/port/path/Host/SNI/expected status`, ngưỡng healthy/unhealthy, probe interval, timeout, grace/draining, target registration.
- Đánh giá sự phân phối giữa **zone trong một region** khác với **điều hướng giữa các regions**, cross-zone balancing, zonal endpoints, region evacuation và DNS TTL.
- Hiểu weighted routing, affinity/stickiness, connection pooling, HTTP/2 multiplexing, long-lived connections, slow start và tác động của thay đổi capacity đến tỷ lệ traffic.
- Tính toán sơ bộ **thời gian phát hiện target unhealthy, khả năng chịu mất một zone, tải dồn lên các zone còn lại và sai số kỳ vọng theo trọng số**.
- So metrics/logs theo **LB, listener/rule, target/backend, availability zone, region, HTTP status source và time window**.
- Dùng CLI quan sát chỉ đọc cùng `dig`/`curl --resolve`/`openssl s_client`/`tcpdump` khi được cấp quyền; không nhầm hoạt động của probe với datapath client.
- Phân biệt các lỗi do Security Group/NSG/NACL, NAT, WAF, routing, TLS frontend/upstream, backend readiness và return path.
- Lập biên bản **Observed / Inferred / Unknown**, phép thử phân biệt, chủ sở hữu thay đổi, rollback và xác minh cả positive/negative cases.

> **Nguyên tắc:** Một target báo Healthy **không có nghĩa mọi request của người dùng sẽ thành công**; một target Unhealthy **không chứng minh ứng dụng đã chết**; một region còn 200 OK **không chứng minh hệ thống đã failover đúng và đủ dung lượng**.

## 1. Tình huống mở đầu: cùng một DNS nhưng người dùng ở hai khu vực gặp kết quả khác nhau

Một hệ thống `api.example.test` chạy qua load balancer công khai, phía sau có các backends ở ba availability zones trong một cloud region. Gần thời điểm triển khai phiên bản mới:

- Client ở mạng A nhận HTTPS 200 với latency 80 ms.
- Client ở mạng B đôi khi nhận 502/503 hoặc timeout.
- Cloud console tổng hợp báo LB đang hoạt động; 2/3 nhóm target Healthy.
- Ở zone `az-b`, phần lớn targets bị Unhealthy do health check trả 404.
- Dashboard toàn region thể hiện tổng số 200 vẫn rất cao; nhưng backend `az-a` đang quá tải.
- Kỹ sư thấy số request vào `az-c` cao hơn `az-a` và kết luận LB “chia không đều”.

Có thể có nhiều hiện tượng đồng thời:

1. LB có listener/health check khác nhau theo target group/rule.
2. Probe gọi `/healthz` không còn tồn tại sau deploy; app xử lý `/v1` vẫn tốt.
3. Backend target đúng nhưng health check dùng sai port, HTTP Host hoặc TLS SNI.
4. Client DNS/IPv6/edge route tới **LB/region khác**.
5. Cross-zone routing bị giới hạn hoặc một zone bị loại khỏi việc nhận traffic.
6. Một số targets bị deregister/drain, auto scaling hoặc readiness chưa hoàn tất.
7. Thuật toán cân bằng và keepalive phân phối **connection** khác với **HTTP request**.
8. Session affinity hoặc HTTP/2 streams tập trung traffic vào một nhóm targets.
9. Một zone bị unhealthy, hai zone còn lại chưa đủ capacity; 5xx là hệ quả tải dồn.
10. HTTP 502/503 do LB, reverse proxy hay app trả; chỉ status code không phân biệt được.
11. LB là regional nhưng ứng dụng phụ thuộc database/global DNS nằm ở region khác.
12. Security rules cho phép client traffic nhưng **chặn health-check sources**, tạo false unhealthy.

**Mục tiêu điều tra:** xác định **client nào → frontend/VIP nào → listener/rule nào → target/backend nào/zone nào → protocol/port thực → response/timeout ở đâu**, đồng thời kiểm trạng thái health tại đúng thời điểm.

## 2. Kiến trúc LB: L4, L7, control state và datapath

### 2.1. Khái niệm và tên gọi

| Khái niệm | Định nghĩa thực dụng | Điểm cần nhớ |
|---|---|---|
| **Frontend** | VIP/hostname/anycast endpoint và listener port/protocol mà client gọi | DNS trả hostname/IP không chứng minh TCP/TLS listener đang phục vụ |
| **L4 LB** | Chuyển tiếp theo TCP/UDP/flow và các thuộc tính network | Có thể không đọc HTTP Host/path/status; hành vi source-IP khác theo loại |
| **L7 LB** | Reverse proxy hiểu HTTP/HTTPS, có thể xét Host/path/header, TLS, HTTP/2/gRPC | Client→LB và LB→backend thường là **hai kết nối** |
| **Target group/backend pool/backend service** | Tập địa chỉ/instance/Pod endpoints mà LB có thể chọn | Backend đăng ký không đồng nghĩa Healthy/eligible |
| **Health check/probe** | Test từ vị trí do provider triển khai tới target/endpoint | Không giống một request thật của khách hàng |
| **Routing rule** | Chọn backend pool theo port/host/path/method/header hoặc điều kiện được hỗ trợ | Trước khi xem target health phải biết **rule thực sự match** |
| **Control state** | Cấu hình/status từ API, controller, policies | “Object có trong console” không chứng minh dataplane đã nhận cập nhật |
| **Data path** | Gói tin/client request qua hệ thống thật | Cần logs/flow/packet để xác nhận đường đi |

Ví dụ phổ biến: **AWS Application Load Balancer (ALB)** cung cấp L7, **AWS Network Load Balancer (NLB)** cung cấp L4; **Google Cloud Application Load Balancer** và **Network Load Balancer** có những chế độ triển khai khác nhau; **Azure Standard Load Balancer** thiên về L4, **Azure Application Gateway** là L7 và **Azure Front Door** có vai trò edge/global routing. Cùng nhãn “LB” không đồng nghĩa chức năng health check, cross-zone, NAT, TLS hay affinity giống nhau.

### 2.2. Sơ đồ đường đi khái niệm

```mermaid
flowchart LR
    C["Client<br/>DNS / IPv4-IPv6 / SNI"] --> G["DNS / Global traffic steering<br/>CDN / WAF nếu có"]
    G --> F["LB frontend / VIP<br/>Listener TCP / TLS / HTTP"]
    F --> R["Listener rule / routing<br/>Target group / backend pool"]
    R --> B1["Backend AZ-a<br/>Service / Pod / VM"]
    R --> B2["Backend AZ-b<br/>Service / Pod / VM"]
    R --> B3["Backend AZ-c<br/>Service / Pod / VM"]
    H["LB health-check agents"] -. "Probe độc lập" .-> B1
    H -. "Probe độc lập" .-> B2
    H -. "Probe độc lập" .-> B3
    M["Control API / Monitoring"] -. "State & logs" .-> F
```

Sơ đồ chỉ mô tả quan hệ logic. Có LB nhiều nodes per-zone, managed proxy pools, anycast edge, software dataplane hoặc direct server return; không mặc định mọi request đi qua một proxy instance duy nhất. Health checks có thể chạy từ các điểm phân tán khác và chính sách LB chọn backend khi không có Healthy targets **phụ thuộc provider**.

### 2.3. Ba câu hỏi không được gộp

- **Cấu hình có hiệu lực?** LB listener/rule/backend association, target registration, zone settings, policies đã reconcile chưa?
- **Health checker thấy gì?** Probe đến địa chỉ/port nào, nhận gì, tại thời điểm nào và với status reason gì?
- **Client request trải qua gì?** DNS/VIP, TCP/TLS/HTTP, target selection, upstream outcome, request ID và return path.

LB API `Active` và target Healthy không chứng minh cả ba đều đạt.

## 3. Hai kết nối, bốn địa chỉ và khác biệt source IP

### 3.1. L7 reverse proxy có hai legs

```text
Client 10.10.1.15:51500 -> LB VIP 198.51.100.80:443
                            [frontend TCP/TLS/HTTP]
                       LB -> Backend 10.30.2.15:8080
                            [upstream TCP hoặc TLS/HTTP]
```

Tại LB L7, TCP sequence numbers, source IP/port, TLS SNI/trust và timeout có thể khác giữa hai legs. Client `TcpTestSucceeded=True` hoặc TLS handshake OK chỉ cho thấy frontend leg thành công **trong phép thử đó**; backend vẫn có thể bị NetworkPolicy/NSG/SG chặn, thiếu listener hoặc trả 503.

### 3.2. L4 có thể bảo toàn nguồn hoặc dùng SNAT

Một L4 LB có thể forward flow tới target theo cách **preserve original client source IP** hoặc source translation tùy sản phẩm/configuration, backend type, protocol và đường đi. Không quy mọi L4 LB là “TCP proxy hai legs” hoặc “luôn giữ source IP”; nhiều datapaths dùng flow forwarding, kernel/network virtualization hoặc proxy semantics khác nhau.

**Dữ liệu nên ghi ở từng điểm:**

```text
Client seen : clientIP:ephemeral -> frontendIP:443
LB front    : clientIP:ephemeral -> VIP:443
LB back L7  : proxySourceIP:ephemeral -> backendIP:8080
LB back L4  : clientIP hoặc translatedIP -> backendIP:port
Target log  : actual TCP peer IP, XFF/Forwarded nếu được trust
```

Header `X-Forwarded-For`, `Forwarded` và PROXY protocol (nếu LB/backend hỗ trợ, đã cấu hình) có thể mang original client info, **nhưng chúng không phải địa chỉ nguồn IP thực của socket**. Backend chỉ tin các headers từ proxy đáng tin; client có thể giả mạo nếu chuỗi trust không được kiểm soát.

### 3.3. NAT, ports và stateful return path

NLB/VIP, reverse proxy, NAT Gateway, firewall giữa zones hoặc return routing có thể đổi source/dest tuple. Khi bắt gói hai phía, không dùng một BPF filter theo client IP/port nguyên bản cho mọi điểm. Với stateful firewall/conntrack, response đi ngược qua đường không giữ state có thể bị drop dù forward SYN đã tới target.

### 3.4. Không nhầm client-IP metric và backend target address

Metric “RequestCount theo client source” và “backend request count” có thể khác do retries, WAF, 4xx phát tại edge hoặc response cache. Một HTTP 200 do CDN trả có thể **không đi vào LB/backend**. Một request có nhiều upstream retry attempts nhưng client chỉ thấy một status cuối cùng.

## 4. Phân biệt Availability Zone, Region và Global Edge

### 4.1. Các miền lỗi khác nhau

- **Availability Zone (AZ/zone):** miền triển khai tương đối độc lập trong một cloud region. Tùy cloud, region có số zones và mapping tên khác nhau theo account.
- **Region:** khu vực triển khai lớn hơn với các zones. Một regional LB có thể dùng nhiều zones, nhưng không mặc định dự phòng **giữa các regions**.
- **Global/edge LB, CDN hoặc DNS steering:** có thể định tuyến người dùng đến nhiều regions/backends dựa trên health/policy/địa lý/latency, tùy dịch vụ.
- **Node/instance/Pod:** miền lỗi hẹp hơn zone, có thể ảnh hưởng một target dù zone còn khỏe.

Không dùng “vùng” mơ hồ khi báo cáo: ghi rõ **zone mất** hay **region mất**, và LB có scope regional hay global.

### 4.2. Vùng (region) khác zone

```text
Region R1:
  LB regional
    Zone R1-A: targets A1, A2
    Zone R1-B: targets B1, B2
    Zone R1-C: targets C1, C2

Region R2:
  LB regional riêng + targets riêng

Global DNS/edge traffic steering (nếu có):
  chọn R1 hoặc R2 theo policy/health
```

Một regional LB khỏe trên R1 không bảo đảm R2 hoạt động, cũng không chứng minh global DNS đã chuyển traffic. Thất bại một zone có thể cần LB re-route trong R1; thất bại cả region có thể cần thay địa chỉ DNS/edge steering, dữ liệu và capacity ở R2.

### 4.3. Cùng một hostname có thể phục vụ qua nhiều đường

Geo DNS, anycast, regional edge, IPv4/IPv6, recursive resolver cache và CDN có thể khiến hai clients nhận IP/backend khác nhau. Khi báo “tôi thử cùng hostname và thấy 200”, cần ghi **resolved IP thực, IP family, client region/network và thời điểm**.

### 4.4. Zone naming không mang ý nghĩa chung giữa providers

Tên `us-east-1a`, `europe-west1-b`, `zone 1` là cách provider biểu diễn zone; không suy chúng có chung topology hay thứ tự. Thậm chí cùng tên AZ label có thể ánh xạ khác physical AZ giữa AWS accounts. Trong tài liệu điều tra, dùng **region ID, zone ID và target IDs do provider trả** khi cần correlation; không lấy chuỗi tên làm quan hệ vật lý chắc chắn.

## 5. Health check: phép thử của LB, không phải user request

### 5.1. Active vs passive health

**Active health check:** LB/probe service gửi yêu cầu định kỳ tới target theo protocol/port/path; so kết quả với ngưỡng. Một số hệ thống dùng **passive/outlier detection** dựa vào lỗi traffic thật. Các cơ chế có thể phối hợp hoặc khác nhau tùy provider/loại LB.

Một target Healthy theo active probe không khẳng định mọi request đều thành công, vì health endpoint có thể chỉ trả 200 mà không dùng database, authorization, TLS downstream hoặc workload thực. Một target Unhealthy có thể do **probe path, Host, TLS, SG/firewall hoặc threshold** sai, dù app vẫn trả request khác.

### 5.2. Health probe cần hỏi gì?

| Trường | Ví dụ minh họa | Nếu sai có thể gây |
|---|---|---|
| Protocol | TCP, HTTP, HTTPS, gRPC | TCP OK nhưng HTTPS handshake/HTTP endpoint fail |
| Destination IP/port | target IP:8080, host listener:443 | Probe tới port không có process listen |
| Request path | `/ready` hoặc `/healthz` | HTTP 404 thay vì 200 sau deploy |
| Method | GET/HEAD theo provider/tool | Endpoint chỉ hỗ trợ GET, HEAD trả 405 |
| HTTP Host/:authority | expected hostname hoặc IP | Virtual host trả 404/421; app rejects |
| TLS SNI | backend hostname | Certificate/virtual host sai nếu SNI absent/different |
| Certificate validation | Trust/SAN theo provider feature | Không mặc định health checker verify như browser |
| Expected matcher | 200 hoặc dải status được cho phép | App 204 nhưng matcher chỉ 200 |
| Interval/timeout | 10 s / 3 s | Timeout quá ngắn khi startup/GC/queue |
| Healthy/unhealthy thresholds | 2 thành công / 3 thất bại liên tiếp | Flapping, chậm phát hiện hoặc lâu phục hồi |
| Probe source/network | Provider probe IP ranges/security tags | SG/NSG/NACL/firewall chỉ cho client, chặn probe |
| Draining/registration | Target mới, deregistering | Nhận request trong thời gian lifecycle khác nhau |

**Lưu ý:** Không phải LB nào cho cấu hình đủ các trường trên. Ví dụ TCP-only check chỉ xác nhận khả năng thiết lập kết nối TCP (với semantics theo provider), không chứng minh API route/TLS/application đã khỏe. HTTP/HTTPS checks có thể xử lý Host, SNI hoặc certificate trust theo cách khác một client bình thường. Phải đọc **probe requests thật hoặc tài liệu cấu hình product/version** nếu nghi mismatch.

### 5.3. Health endpoint tốt là gì?

Health endpoint dùng cho **được phép nhận traffic** nên phản ánh khả năng phục vụ thiết yếu nhưng phải đủ nhanh và nhẹ, không kéo theo truy vấn database nặng cho mọi probe:

- **Liveness:** process còn nên được restart không (trong nền tảng có liveness probes).
- **Readiness:** instance có khả năng phục vụ request theo tiêu chuẩn được thiết kế không.
- **Deep/synthetic check:** thực hiện hành trình nghiệp vụ để đánh giá end-to-end, nên chạy với cadence và quyền phù hợp.
- **LB health check:** cần chọn mục tiêu mà LB có thể gọi, phù hợp readiness semantics nhưng không mặc nhiên trùng liveness hoặc full business check.

Phụ thuộc database: kiểm mọi phụ thuộc trong `/ready` có thể làm toàn fleet rơi khỏi LB khi một dependency lỗi, khiến outage lan rộng. Chỉ app/availability owner mới quyết định mức sâu của readiness và phương án degrade.

### 5.4. Đừng mở health endpoint cho công cộng chỉ để LB probe

Probe có thể đi từ mạng/bộ IP, service tag hoặc health checker nội bộ của provider, khác client. Security Group/NSG/firewall cần cho đúng **trusted probe sources** theo loại dịch vụ và hướng dẫn hiện hành; không mở 0.0.0.0/0 hay bypass WAF trên toàn listener để “cho health check pass”.

### 5.5. Probe result cần cả reason và timeline

```text
target              = 10.30.2.15:8080
zone                = az-b
probe_protocol      = HTTP
probe_path          = /healthz
probe_host          = 10.30.2.15:8080 (minh họa)
expected_status     = 200
observed            = 404
status              = Unhealthy
reason              = HealthCheckResponseCodeMismatch (minh họa)
last_transition     = 09:10:35 ICT
deployment_version  = api-v2
```

Không lấy reason code minh họa làm schema chung giữa AWS/GCP/Azure. Một probe status được cập nhật muộn so với request; ghi **thời điểm trạng thái**, thời điểm rollout và interval/timeout.

## 6. Health thresholds, interval và thời gian phát hiện lỗi

### 6.1. Định nghĩa

- **Interval `I`:** khoảng cách lịch probe theo cấu hình implementation.
- **Timeout `T`:** giới hạn chờ một probe hoàn thành.
- **Unhealthy threshold `U`:** số lần không đạt theo cơ chế đếm của provider trước khi target bị loại.
- **Healthy threshold `H`:** số lần probe đạt để target quay lại phục vụ hoặc được coi healthy.
- **Propagation lag:** thời gian control/data plane của LB cập nhật trạng thái và phân phối, có thể không cố định.
- **Initial state/warm-up:** target mới có thể có cách đánh giá riêng, không nhất thiết đợi đủ H chu kỳ như recovery.

### 6.2. Ví dụ tính gần đúng

Giả sử:

```text
Probe interval:  I = 10 seconds
Timeout:         T = 3 seconds
Unhealthy count: U = 3 consecutive failed checks
Healthy count:   H = 2 consecutive successful checks
```

Với lịch đều, không có probe song song và thất bại được phát hiện ở lần probe kế tiếp, ba kết quả fail cần khoảng **hai interval giữa lần fail thứ nhất và thứ ba**. Từ lúc sự cố thực bắt đầu, thời gian phát hiện có thể xấp xỉ **20–30 giây cộng thời gian chờ kết quả probe và propagation**, tùy pha đầu và cách provider xử lý timeout/lịch chạy.

Không dùng công thức cố định `I × U` như SLA chính thức. Probe có thể chạy từ nhiều nodes, concurrent, timeout khác cách đếm, initial states, interval jitter và control-plane propagation; provider không bảo đảm target bị loại trong chính xác một mốc tính tay.

### 6.3. Tradeoff threshold

| Cấu hình | Ưu điểm | Rủi ro |
|---|---|---|
| Interval ngắn, U thấp | Phát hiện backend lỗi nhanh | Flapping do GC/latency spike/transient |
| Interval dài, U cao | Ổn định với lỗi ngắn | LB có thể tiếp tục chọn backend lỗi lâu |
| H thấp | Đưa backend phục hồi lại nhanh | Traffic trở lại trước khi warm-up đủ |
| H cao | Tránh nhận target không ổn định | Tăng thời gian capacity bị thiếu |
| Timeout ngắn | Phản hồi nhanh khi endpoint treo | Sai false-unhealthy khi hệ thống quá tải |
| Timeout dài | Chịu latency tăng nhất thời | Chậm nhận diện partial failure |

Điều chỉnh interval/threshold có thể tăng số probe requests đáng kể trên hàng nghìn targets. Không chỉnh production chỉ vì dashboard “health flapping” mà chưa phân tích actual latency/error distribution.

### 6.4. Nhiều LB nodes có thể đo health khác nhau

Health checker phân tán giữa zones/nodes có thể thấy backend theo đường mạng khác nhau. Một target có thể reachable từ probe A nhưng không từ probe B; aggregate healthy count và target status có thể phản ánh quyết định khác nhau theo product. Tìm **probe source/location, failure reason và backend logs** khi có hỗ trợ, không suy từ một lệnh curl chạy trên bastion.

## 7. “Healthy”, “Unhealthy”, “Draining”, “Unused”: hiểu theo lifecycle

### 7.1. Các trạng thái không đồng nhất giữa provider

| Nhóm trạng thái | Ý nghĩa thường gặp | Không được suy |
|---|---|---|
| **Healthy/Available** | Probe/policy hợp lệ theo LB để nhận traffic | Ứng dụng mọi path/identity đều khỏe |
| **Unhealthy** | Health failure threshold/matcher đạt điều kiện | VM/Pod chết hoặc DNS hỏng |
| **Initial/Registering** | Target đang đăng ký/warm-up/awaiting probes | Target sẽ sớm Healthy chắc chắn |
| **Draining/Deregistering** | LB đang rút target khỏi traffic hoặc duy trì kết nối cũ | Không còn connection nào đang hoạt động |
| **Unused/Disabled/Not in use** | Target group/zone/listener registration không eligible | Backend unhealthy |
| **Unknown** | Chưa có đủ state/visibility hoặc resource mode khác | Có thể kết luận healthy hay unhealthy |

Mỗi nhà cung cấp có mã riêng và có thể gộp/khác states. Quan trọng là phân biệt **target được đăng ký**, **target eligible**, **target healthy**, **target được chọn bởi rule thực**.

### 7.2. Target mới chưa được phục vụ ngay

Một instance scale-out vừa đăng ký nhưng chưa bootstrap config, warm caches hoặc qua health checks có thể ở Initial. Một endpoint được coi ready trước khi tải thực được warm-up gây latency/5xx khi tăng traffic đột ngột. Một số LB hỗ trợ **slow start/ramp-up** hoặc các cơ chế tương đương; các tùy chọn và thuật toán phụ thuộc product/target type.

### 7.3. Draining không phải “tắt ngay”

Trong deployment/cutover, một backend bị deregister có thể tiếp tục phục vụ **in-flight requests/long-lived connections** tới hết drain timeout, tùy tính năng LB. Không định nghĩa thời điểm target Unhealthy giống thời điểm không còn packet. Nếu target bị terminate trước khi drain, client có thể thấy reset/502. Đọc `deregistration delay`/connection draining behavior và logs theo thời gian.

### 7.4. Fail-open và fallback khi tất cả targets Unhealthy

Đây là bẫy quan trọng: **không phải mọi LB đều trả 503 khi 0 healthy targets**. Một số loại/implementation có **fail-open**: khi tất cả targets trong phạm vi đánh giá đều unhealthy, LB có thể vẫn gửi traffic tới targets đó. Các sản phẩm khác có thể trả 503, chọn fallback pool, dùng healthy targets khác zone hoặc đóng kết nối.

Vì vậy:

- “Có 0 healthy targets nhưng backend vẫn nhận requests” **không tự chứng minh cloud console sai**.
- “Không có healthy targets” chưa đủ để khẳng định LB sẽ trả một status cụ thể.
- Chỉ dùng hướng dẫn của **đúng provider/product, enabled zones, target groups và failover policies** để diễn giải.
- Không thử cố ý làm mọi targets unhealthy trên production để khám phá hành vi fail-open.

## 8. Backend registration, Service readiness, deployment và Auto Scaling

### 8.1. Registration không đồng nghĩa readiness

Một VM/Pod/instance có thể đã được thêm vào backend pool nhưng:

- Process chưa listen đúng IP/port.
- Health endpoint/Host hoặc TLS SNI chưa đúng.
- DB migration, startup tasks, cache warm-up chưa hoàn tất.
- Security rule chỉ chặn probe hoặc upstream leg.
- Target bị disabled theo zone/rule/feature.
- Scale set/Auto Scaling Group thêm instance nhưng bootstrap fail.
- Pod readiness không đúng với LB health check.

Cần biết **ai đăng ký backend**: instance group, target group, NEG, Kubernetes cloud controller/Ingress, container platform hoặc tự quản lý. Không sửa health check ở LB nếu nguyên nhân là ứng dụng chỉ listen loopback.

### 8.2. Named ports và targetPort khi dùng containers/Kubernetes

Một backend service có thể trỏ node port/instance port hoặc trực tiếp Pod IP:port qua endpoint integration. Nếu Service port `8080` chuyển tới container port `9000`, LB health check phải dùng đúng **port thực mà endpoint đang tiếp nhận** theo cấu hình đã triển khai; không mặc định probes gọi cùng port public `443`.

Nếu dùng Kubernetes, cần đối chiếu:

```bash
# Đọc nếu cluster và namespace đã được cấp phép.
kubectl -n shop get service orders-api -o yaml
kubectl -n shop get endpointslice \
  -l kubernetes.io/service-name=orders-api -o yaml
kubectl -n shop get pods -l app=orders-api -o wide
```

Những tên `shop`/`orders-api` chỉ để minh họa. Cloud LB health check có thể nhìn node/Pod khác liveness/readiness trong cluster; đừng coi `kubectl get pods Ready` là chứng nhận LB target Healthy.

### 8.3. Rollout và deregistration cùng timeline

```text
T0 Deployment thêm backend mới
T1 Target registered (Initial)
T2 Ứng dụng bắt đầu listen /ready
T3 Health checker đạt H/initial criteria
T4 LB chọn target nhận traffic; cần ramp-up
T5 Backend cũ bắt đầu Draining
T6 Existing connections/requests rút dần
T7 Backend cũ được terminate
```

Thứ tự là một **mẫu lý tưởng**, không phải guarantee của orchestrator. Một lỗi như terminate ở T5 khi long-lived connections chưa drain có thể gây 502/RST mà backend health sau T7 vẫn xanh. Cần event timeline từ deployment/controller/LB/target.

### 8.4. Graceful shutdown phải tương thích timeout

Đối chiếu: app shutdown grace period, LB deregistration delay, reverse proxy upstream idle timeout, HTTP keepalive, gRPC stream duration. Nếu application kill nhanh hơn LB drain, sẽ mất in-flight requests. Nếu drain quá dài, cluster không giải phóng capacity đủ nhanh; cần đo chứ không đặt giá trị “càng dài càng tốt”.

## 9. L4: TCP/UDP flow balancing và giới hạn của health check

### 9.1. Flow-based distribution

Nhiều L4 load balancers phân phối theo **connection/flow** dựa trên 5-tuple (source/dest IP, ports, protocol) hoặc hash/policy khác; một gRPC/TCP connection có thể mang nhiều calls, nhưng thuật toán L4 có thể vẫn giữ nó trên cùng backend. Chênh request count theo backend **không chứng minh L4 LB cân sai** nếu số connections/bytes mỗi connection khác nhau.

```text
Client A -> 1 TCP connection -> 10,000 HTTP/2 RPCs -> Backend B1
Client B -> 500 TCP connections -> 500 short requests -> Backends B2/B3
```

Một phân phối “50/50 connections” không tạo “50/50 requests” trong ví dụ. Ghi cả **connections, active flows, bytes, requests và duration**.

### 9.2. UDP khác TCP

UDP không có handshake SYN/SYN-ACK; health check của một L4 LB có thể không dùng cùng protocol với actual backend traffic (tùy tính năng), và UDP flow tracking/timeout khác TCP. Không dùng `Test-NetConnection TCP/443` để khẳng định QUIC/UDP/443 healthy.

### 9.3. Source IP và Proxy Protocol

Một số NLB modes giữ client source; một số dùng SNAT hoặc PROXY protocol. PROXY protocol thêm metadata ở đầu kết nối nếu LB và backend đều hỗ trợ, nhưng ứng dụng không hiểu PROXY header có thể xử lý bytes đầu như HTTP/TLS không hợp lệ → reset/400/handshake error. Không bật Proxy Protocol production chỉ để “xem client IP” khi chưa xác minh backend listener.

### 9.4. Health check TCP chỉ kiểm được mức kết nối

Nếu target accept TCP/443 nhưng:
- trả TLS certificate expired,
- yêu cầu mTLS mà LB probe không cung cấp identity,
- trả HTTP 500 cho API chính,
- gửi gRPC UNAVAILABLE do dependency,

thì **TCP check vẫn có thể Healthy**. Đó không phải contradiction: probe không kiểm cùng layer.

### 9.5. NLB pass-through và TLS termination

Các L4-oriented LB có thể hỗ trợ TCP passthrough, TLS listener termination hoặc proxy protocols tùy loại. Nếu client bắt tay TLS trực tiếp với backend qua passthrough, certificate frontend thực là backend cert; nếu LB terminate TLS, backend có upstream leg riêng hoặc plaintext tùy config. Không áp L7 ALB TLS assumptions cho tất cả NLB.

## 10. L7: Host/path rules, TLS, upstream protocol và HTTP/gRPC

### 10.1. Một hostname không đủ để xác định backend

```text
https://api.example.test/v1/orders -> orders-target-group
https://api.example.test/v1/admin  -> admin-target-group
https://api.example.test/health    -> edge-generated 200 (tùy service)
```

Các đường chỉ minh họa. Health check `/health` có thể phục vụ ở default backend, không phải target group của `/v1/orders`; client probe cùng host nhận 200 nhưng API thật vẫn 503. Cần đọc **matched listener rule/priority, host/path/header conditions và target group được chọn**.

### 10.2. Frontend TLS và backend TLS là hai chân khác

```text
Client --TLS (SNI api.example.test)--> LB:443
LB --HTTP:8080 hoặc TLS:8443--> Backend
```

Frontend trust chain/SAN/cert expiry/ALPN khác backend SNI/CA/mTLS. Client handshake OK không loại lỗi upstream TLS. Một backend HTTPS health check có thể được provider cấu hình để **không validate cert giống client production**, tùy sản phẩm; không suy Health=green nghĩa backend chain trust chuẩn.

### 10.3. Kiểm đúng SNI và Host khi ép IP

```bash
# VIP dành cho tài liệu; chỉ thay bằng IP được phép thử.
curl -v --max-time 10 \
  --resolve api.example.test:443:198.51.100.80 \
  https://api.example.test/v1/orders

openssl s_client \
  -connect 198.51.100.80:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error </dev/null
```

`--resolve` chỉ thay resolver cho phép thử, nhưng giữ **URL hostname** để dùng Host/SNI và hostname verification. `curl -H "Host: api.example.test" https://198.51.100.80` **không tương đương** khi TLS SNI/validation phụ thuộc URL hostname. `openssl -verify_hostname`/trust behavior phụ thuộc phiên bản và trust store; ghi tool version và error type, không mặc định dùng `curl -k` để bỏ qua xác thực.

### 10.4. HTTP status và nguồn phát sinh

- **404:** LB default rule, WAF/routing, backend application hoặc rewrite path.
- **421:** Misdirected Request khi authority/SNI/connection context không tương thích.
- **429:** Rate limit ở edge/WAF/app.
- **502:** Thường là LB/proxy gặp upstream reset, TLS/protocol error hoặc invalid response.
- **503:** No eligible healthy targets theo một số implementations, overload hoặc backend tự trả 503.
- **504:** Proxy/backend timeout ở một chặng, có thể kết nối được nhưng response chậm.

Không dùng mã HTTP duy nhất để gán root cause. Đọc **LB-generated vs target-generated status metrics**, matched rule/target group, upstream target status, access/error logs và request ID nếu provider có trường tương ứng.

### 10.5. HTTP/2, gRPC và idle timeout

HTTP/2 multiplexing nhiều requests trên một connection; routing có thể theo request hoặc connection tùy LB/proxy. gRPC status nằm ở trailers (ví dụ `grpc-status=14`) và deadline metadata; **HTTP/2 status 200 không bảo đảm RPC thành công**. Lỗi sau idle có thể do LB/backend keepalive timeout hoặc NAT state expiration, không phải health check threshold. Một backend có HTTP health 200 có thể không hỗ trợ gRPC/h2c/ALPN cần thiết.

## 11. Thuật toán phân phối và sự khác nhau của phép đếm

### 11.1. Một số thuật toán thường gặp

- **Round robin:** luân phiên targets eligible theo quy tắc LB, chịu ảnh hưởng connection reuse/retries/targets.
- **Least outstanding requests/connections:** chọn nơi đang ít pending/active hơn theo định nghĩa provider.
- **Weighted round robin/weighted target groups:** nhóm/backend nhận tỷ lệ dự kiến, không bảo đảm đúng từng request.
- **Random/consistent hash:** phân phối theo hash hoặc random; phụ thuộc stickiness, keys, target membership.
- **Latency/locality based:** ưu tiên endpoint gần/latency tốt theo policy và region/zone awareness.
- **Affinity/stickiness:** giữ một client/session trên backend, dẫn tới số request lệch khi clients có traffic không đồng đều.

Không gán mặc định một thuật toán cho mọi AWS ALB/NLB/GCP/Azure SKU; cần đọc **effective algorithm, stickiness state, cross-zone policy và health eligibility**.

### 11.2. Một kết quả 0% canary trong 20 requests có bất thường?

Giả sử router chọn v2 độc lập với xác suất 10% cho mỗi request thực sự thuộc rule:

```text
p(v2) = 0.10
n = 20 independent requests
P(no request to v2) = 0.90 ^ 20 ≈ 0.1216 = 12.16%
```

Vậy 20 requests không thấy v2 vẫn có xác suất khoảng 12%, **chưa đủ bằng chứng** canary weight bị bỏ qua. Nhưng công thức chỉ đúng khi mỗi request là một lựa chọn độc lập có p=0.1; session stickiness, connection-pool routing, retries, sticky cookies và một rule khác match sẽ phá giả định.

### 11.3. Không đồng nhất tỷ lệ requests, connections và bytes

| Metric | Nếu lệch, có thể vì |
|---|---|
| RequestCount | Một client tạo rất nhiều requests; retries |
| ActiveConnections | HTTP/2/gRPC stream reuse, long-lived TCP |
| NewConnections | Keepalive, NAT flows, sticky clients |
| ProcessedBytes | Streaming/download lớn, video/file |
| TargetResponseTime | Backend saturation/cache warm-up |
| HealthyTargetCount | Target lifecycle/zone/probe, không phải traffic weight |
| 4xx/5xx count | LB/WAF-generated vs target-generated, retries |
| SelectedTarget/UpstreamAddr | Routing rule, affinity, health eligible targets |

So cùng **time window**, cùng listener/target group, cùng **eligible pool** và **số requests thực eligible**. Không lấy tổng requests của LB làm denominator cho một target group chỉ nhận `/v1/orders`.

### 11.4. Weighted target groups có thể làm zone split khác kỳ vọng

Một LB có thể cân bằng trước theo listener rule và target group weights, sau đó mới chọn backend trong target group. Nếu các target groups có độ phân bố theo zone khác nhau, **traffic zone tổng** sẽ không nhất thiết là 1/3 mỗi zone dù group-level weights chính xác. Cần tách **rule → group → target → zone**.

## 12. Đánh giá phân phối giữa các Availability Zones

### 12.1. Đo capacity đủ điều kiện trước khi đo tỷ lệ

Một LB cấu hình ba zones không nhất thiết có ba nhóm backends đồng đều:

```text
AZ-a: 3 targets; 500 RPS/target theo SLO -> 1500 RPS
AZ-b: 2 targets; 500 RPS/target theo SLO -> 1000 RPS
AZ-c: 1 target ; 500 RPS/target theo SLO ->  500 RPS
```

Tổng công suất minh họa 3.000 RPS, nhưng capacity theo zones là **1.500 / 1.000 / 500**. Nếu request được chia 1/3 theo zone khi không cho phép cross-zone forwarding, `az-c` quá tải dù traffic “cân đều”. Nếu chia theo từng target cùng capacity, phân phối zone có thể xấp xỉ **50%/33%/17%** và phù hợp hơn.

Trong thực tế phải tính cost mỗi request, latency, CPU/concurrency, retries, cache locality, quotas và bandwidth. “500 RPS/target” ở đây chỉ là một mức sustainable throughput theo SLO cho bài toán mẫu, không phải khả năng cố định của mọi VM/Pod.

### 12.2. Cross-zone load balancing phải được xác minh theo sản phẩm

- **Cross-zone enabled:** node/frontend LB ở zone A có thể chọn eligible targets thuộc zone B/C, trong giới hạn datapath/config.
- **Cross-zone disabled/giới hạn:** có thể chỉ phân phối vào local-zone targets hoặc ưu tiên zone riêng theo implementation.
- **Cả khi enabled vẫn lệch:** sticky affinity, weighted pool, locality routing, backend health, capacity và HTTP/2/connection reuse.
- **Cross-zone có thể thêm latency/chi phí truyền dữ liệu**, phụ thuộc cloud, pricing và cấu hình; không mặc định bằng 0 hay một con số cố định.

Đừng kết luận “cross-zone on” từ `HealthyTargetCount` hoặc “cross-zone off” từ biểu đồ request. Đọc **effective load-balancer attributes**, target group/backend selection và nơi thực sự xử lý traffic.

### 12.3. Frontend zone không phải backend zone

Một request tới LB node `az-a` có thể được chuyển đến backend `az-c`. Metric “requests trên frontend zone A” và “requests xử lý bởi backends zone A” khác mẫu số.

```text
frontend_zone | selected_backend_zone | listener/rule
target_group  | target_id/IP          | request_count
connections   | bytes                 | healthy_eligible_capacity
time_window   | response_source       | backend_latency
```

Nếu provider không cung cấp backend zone trong access logs, ghép target ID/IP với inventory có timestamp. Không suy từ IP prefix rằng backend chắc thuộc một zone nếu network address planning không bảo đảm điều đó.

### 12.4. Cross-zone cần cả đường đi và đường về

Cấu hình cho phép chọn backend zone B không bảo đảm TCP connect thực tới được. Kiểm route tables/peering/firewall trong datapath, SG/NSG/NACL/NetworkPolicy, source IP thực của LB, NAT/conntrack và return path. Health probe có thể kiểm từ vị trí khác client-facing LB node; probe Healthy không chứng minh mọi cross-zone paths tới endpoint đó đều khỏe.

## 13. Tính năng lực khi mất một zone

### 13.1. Ba zones đồng đều ở 3.000 RPS

```text
Bình thường:
  AZ-a: 1000 RPS
  AZ-b: 1000 RPS
  AZ-c: 1000 RPS
  Tổng: 3000 RPS

Mất AZ-b, tải không đổi và re-route thành công:
  AZ-a: 1500 RPS
  AZ-b:    0 RPS
  AZ-c: 1500 RPS
```

Mỗi zone còn lại cần nhận **thêm 50%** so với tải lúc bình thường. Nếu capacity mỗi zone đúng bằng 1.500 RPS và không có điểm nghẽn khác, ở tình huống cân đối hệ thống chỉ có thể chịu mất một zone khi bình thường mỗi zone chạy không quá **2/3 công suất**.

### 13.2. Công thức điều kiện cần

Đặt `L` là tổng peak load, `C_i` là capacity theo SLO từng zone. Để chịu mất **bất kỳ** zone `k`, điều kiện cần trong mô hình cộng công suất là:

```text
For every zone k:
    SUM(C_i for i != k) >= L

Example:
  L=3000 RPS
  C_a=C_b=C_c=1500 RPS
  Remaining after any one-zone loss = 3000 RPS
```

Đây **chưa phải điều kiện đủ**: LB phải chuyển được traffic, dependency/database có capacity tương ứng, app replicas được phân bố và cache/identity/storage/quota/network cùng hoạt động. Nếu cross-zone forwarding bị giới hạn, tổng capacity còn lại không tự chuyển thành available capacity cho mọi frontend zone.

### 13.3. Ví dụ health xanh nhưng vẫn thiếu capacity

Nếu capacity per-zone chỉ **1.200 RPS**, khi mất AZ-b:

```text
Remaining capacity = 1,200 + 1,200 = 2,400 RPS
Incoming demand    = 3,000 RPS
Deficit            = 600 RPS (20% requested capacity)
```

Health endpoint nhẹ có thể tiếp tục trả 200 trong khi application requests bị queue, timeout hoặc trả 5xx vì overload. **Hai zones Healthy không đồng nghĩa failover đạt SLO**.

### 13.4. Autoscaling không tức thời

Việc thêm targets thường phải trải qua phát hiện tải, provisioning, startup, pull image, warm cache, readiness/health probes và LB registration. Khi traffic dồn đột ngột sau mất zone, hệ thống có thể quá tải trước khi scale-out xong. Kiểm pre-warmed headroom, scaling quotas, số zones còn có thể provision và độ trễ bootstrapping.

### 13.5. Phân phối lệch có thể đúng thiết kế

Nếu zones có instance sizes khác nhau, weighted groups, session affinity hoặc zone-aware cache, tỉ lệ request không cân 1/3 chưa phải lỗi. Đánh giá **eligible capacity × load × latency/error** cho cùng listener/rule, không đánh giá tính “công bằng” chỉ bằng hình dạng biểu đồ.

## 14. Mất zone và zone evacuation: tránh đổi sai lớp

### 14.1. Ba kiểu “một zone lỗi”

1. **Backend application lỗi:** một nhóm targets trả 500/timeout, nhưng host/network zone vẫn hoạt động.
2. **Backend path lỗi:** probe/LB node không tới target dù ứng dụng đang lắng nghe.
3. **Frontend zone/network lỗi:** clients có thể bị điều hướng tới LB endpoint/node thuộc zone gặp sự cố, dù targets ở zone khác khỏe.

Mỗi kiểu có phép thử riêng. Một direct curl từ bastion tới Pod không tương đương LB active health check từ location khác.

### 14.2. Snapshot theo zone

```text
LB enabled AZs          : az-a, az-b, az-c
Registered targets      : 2, 2, 2
Healthy eligible        : 2, 0, 2
Frontend request split  : 30%, 40%, 30%  (if reported)
Backend request split   : 50%,  0%, 50%  (if steering works)
Backend p95             : 90ms, N/A, 150ms
Error rate              : 0.2%, N/A, 2.5%
```

Đây là số liệu giả định. Nếu request backend đã chuyển 50/0/50 nhưng p95/error tăng ở zones còn lại, **điều hướng traffic có thể thành công nhưng N-1 capacity không đủ**. Không đánh dấu “failover OK” chỉ vì request đến zone lỗi đã giảm về 0.

### 14.3. Evacuation cần owner và negative tests

Một số nền tảng có zone shift/zone evacuation, disable targets hoặc thay LB enablement. Trước khi chủ động dùng:

- Xác minh zone failure bằng backend health, traffic success và network path.
- Kiểm N-1 capacity, cache, database và phụ thuộc liên vùng.
- Hiểu tác động lên DNS frontend, in-flight connections và LB cross-zone behavior.
- Có thời điểm, giới hạn blast radius, approval/rollback và kế hoạch re-introduction.
- Đo user success, p95/p99, 5xx và tình trạng của zones còn lại.

Không tự disable AZ/target groups khi chỉ có một dashboard đỏ; một health-check path sai toàn bộ fleet có thể giả làm lỗi zone.

### 14.4. Đường về và flow state

Target zone C có thể nhận SYN nhưng SYN-ACK/HTTP response không về client qua đường có state. Nếu probe và user traffic dùng source IP/path khác nhau, target Healthy vẫn có thể phục vụ request không ổn định. Kiểm NAT, routing, stateful firewalls, asymmetric paths cùng packet/flow logs trước khi thay health thresholds.

## 15. Multi-region khác failover giữa Availability Zones

### 15.1. Regional vs global

- **Regional LB:** phục vụ targets/zones trong một region theo loại dịch vụ; không mặc định tự failover sang region khác.
- **Global anycast/edge LB, DNS-based traffic manager hoặc CDN:** có thể điều hướng clients giữa nhiều regions/backends theo policy, health, location, latency/weight.
- **Hai regional LBs tồn tại:** chưa đủ để nói có global failover nếu DNS/edge không được cấu hình tương ứng và region dự phòng không có app/data readiness.

### 15.2. Mất nguyên region là bài toán khác

```text
api.example.test
      |
Global steering (DNS hoặc global proxy)
      +---- Region R1: regional LB + API + primary database
      |
      +---- Region R2: regional LB + API + standby/replica database
```

Chuyển HTTPS requests sang R2 không có nghĩa R2 có quyền ghi dữ liệu, session/auth chạy đúng hoặc external dependencies sẵn. Cần kiểm RPO/RTO, replication, primary election, data consistency, secrets/CA, quotas và application behavior. Networking có thể xác nhận **đường đến R2**, không tự xác nhận business recovery.

### 15.3. DNS TTL không phải RTO

Khi failover bằng DNS:

- Authoritative TTL là hướng dẫn caching, nhưng recursive resolvers/OS/app có chính sách riêng.
- Existing TCP/HTTP/2/gRPC connections có thể tiếp tục tới endpoint R1 cũ.
- Multiple A/AAAA, split DNS, geo-DNS, negative caching và IPv6 ảnh hưởng các clients khác nhau.
- TTL ngắn có thể giúp một phần clients chuyển nhanh hơn, **không bảo đảm tất cả kết nối mới sẽ chuyển trong đúng TTL**.

Anycast/global proxy có semantics failover khác DNS; không áp một công thức TTL cho mọi dịch vụ.

### 15.4. Timeline đo phục hồi

```text
T_failure  : Region R1 không còn đạt yêu cầu
T_detect   : Health/global traffic manager phát hiện
T_steer    : Backend/region routing policy thay đổi
T_client   : Nhóm clients thực kết nối R2
T_tls      : TLS/HTTP/gRPC thành công tại R2
T_business : Auth/session/data/transaction thỏa yêu cầu
T_recover  : R1 được kiểm đủ điều kiện rồi nhận lại traffic
```

**RTO nghiệp vụ** phải đo tới `T_business` theo thỏa thuận SLO, không dừng ở `T_detect`. Cần ghi tỉ lệ clients còn đi R1 và tình trạng chuyển traffic trở lại khi R1 hồi phục.

### 15.5. Kiểm health của region theo nghiệp vụ nhưng không quá nặng

Chỉ TCP/443 accept ở R2 chưa đủ nếu API không nói chuyện được database writer. Ngược lại health check gọi tất cả dependencies mỗi 2 giây từ hàng trăm nodes có thể tự tạo tải hoặc cascade. Thiết kế health contract theo mức sẵn sàng được chủ sở hữu duyệt, có synthetic E2E checks độc lập và quy tắc degrade rõ.

### 15.6. Không tự tắt R1 production để “test failover”

Global traffic steering, DNS records, regional target membership và app/data failover là hạng mục thay đổi có blast radius lớn. Thử nghiệm chỉ trong lab/game-day đã được duyệt, có precheck capacity, rollback và kiểm tra data consistency/negative clients.

## 16. Metrics theo từng chiều để tránh biểu đồ tổng đánh lừa

### 16.1. Nhóm tín hiệu cần ghép

| Nhóm | Tín hiệu điển hình | Câu hỏi |
|---|---|---|
| Frontend | TCP errors, rejected connections, TLS errors | Client có vào được VIP/listener? |
| Request/flow | Requests, new/active connections, processed bytes | Tải được tính theo đơn vị nào? |
| Health | Healthy/Unhealthy eligible targets, reason | Probe đã loại endpoint nào? |
| HTTP status | LB-generated vs target-generated 4xx/5xx | Ai trả status? |
| Upstream | Connection errors, resets, target response time | LB→backend có khỏe không? |
| Performance | Client latency, p95/p99, backend latency | Chặng nào đang chậm? |
| Capacity | CPU/queue/concurrency, autoscale capacity | Zones còn gánh được tải? |
| Routing | Listener rule/group/target/backend zone | Request nào được chọn theo route nào? |
| Health probe | RTT, code, source, transition time | Vì sao target bị xem unhealthy? |
| Global | Regional selection, edge traffic/DNS steering | Clients đã chuyển region thật chưa? |

Metric names, scope, availability, sampling và phân chiều **phụ thuộc provider/tier**. Một metric aggregate theo phút không phải snapshot của một target tại giây request lỗi.

### 16.2. Tổng 5xx thấp có thể che zone lỗi nặng

```text
AZ-a: 2,000 requests,  2 failures -> 0.1%
AZ-b:   100 requests, 20 failures -> 20.0%
Total: 2,100 requests, 22 failures -> ~1.05%
```

Error rate toàn region 1% không có nghĩa mọi zones đều khỏe: `az-b` lỗi 20%. Cần phân tách **zone × target group × listener rule × source of response × client network × IPv4/IPv6**, với cùng time window.

### 16.3. Mẫu số và retries

Một request frontend có thể bị WAF chặn trước backend, được CDN trả từ cache, hoặc LB retry nhiều targets. Vì vậy backend request attempts và frontend request count không luôn bằng nhau. Cần đo tỷ lệ lỗi theo **user-visible requests** cho SLO, cùng upstream attempts để chẩn đoán, không lấy denominator bất kỳ.

### 16.4. Metrics lag và timestamp

Health counts/5xx metrics có delay/sampling và aggregation (min/max/avg/sum). `HealthyTargetCount=2` hiển thị trong ô 1 phút không chứng minh target cụ thể trạng thái đó tại giây request fail. Kết hợp raw target health timestamps, LB access logs và deploy events; kiểm timezone/clock.

### 16.5. Target latency khác end-to-end latency

L7 total latency bao gồm DNS/client TCP/TLS, edge/WAF, LB routing, backend connect/response và client transfer. Provider `TargetResponseTime` hoặc tương đương thường đo **một đoạn**, không phải tất cả. Không cộng các metrics có phạm vi chồng lấp; cần client-side timing + LB logs + target traces.

## 17. Access logs, flow logs và correlation: tìm ai trả 503

### 17.1. Hai dòng cùng status, hai nguồn lỗi khác nhau

```text
2026-12-08T09:10:05+07:00 request_id=abc1
 host=api.example.test rule=orders target_group=orders-v2
 selected_target=- lb_status=503 target_status=-
 reason=no_eligible_targets

2026-12-08T09:10:06+07:00 request_id=abc2
 host=api.example.test rule=orders target_group=orders-v1
 selected_target=10.30.2.15:8080 lb_status=503 target_status=503
 reason=upstream_application_response
```

Đây là **format mô phỏng**, không phải log schema của AWS/GCP/Azure. Dòng đầu gợi ý LB tự trả 503 vì không chọn được target; dòng sau gợi ý backend trả 503. Cần đọc response flags, selected upstream và app logs/request ID thực để xác nhận; product có thể không log các field này.

### 17.2. Metadata cần ghi để tái hiện

- Timestamp có timezone và request/correlation ID.
- Client IP/port thực, resolved IP, IPv4/IPv6, source region/network.
- Host/path/method, frontend listener/rule, TLS SNI/ALPN.
- Target group/backend service, selected target ID/IP:port/zone.
- Health status và last transition, registration/draining.
- LB-generated vs target-generated status, reset/retry reason.
- Backend connect/handshake/response timings và app latency.
- WAF/security deny reason nếu có, cùng thời điểm.

Logs có thể chứa client IP, cookies, Authorization, URL query tokens, account metadata hoặc PII. Chỉ giữ trường cần cho incident và dùng ACL/retention theo chính sách; không đăng raw access logs lên kênh công khai.

### 17.3. VPC/VNet flow logs không chứng minh HTTP success

Flow logs thường ghi IP:port/protocol/bytes/action/time window, có thể aggregate hoặc sample. `ACCEPT` không chứng minh TCP handshake, TLS, HTTP hoặc gRPC đã thành công. `REJECT` cần đối chiếu policy tại điểm đo; không tự gán rule ID nếu provider không trả. Một TCP flow có `ACCEPT` nhưng đích không listen có thể nhận RST.

### 17.4. Managed LB có thể không cho packet capture trực tiếp

Nếu không bắt được PCAP trên managed LB, dùng **client PCAP + LB access/flow logs + backend PCAP/logs**:

```text
Client:  SYN tới VIP? SYN-ACK? TLS ClientHello/SNI?
LB:      Listener/rule match? Selected target? Source of 5xx?
Backend: SYN từ LB/client translated source? SYN-ACK?
App:     Request ID và status/timing?
Reply:   Backend response có về LB và client không?
```

Đừng tuyên bố “packet chưa tới LB” chỉ vì service managed không hỗ trợ `tcpdump`. Ở L7, frontend/upstream là hai connections và có thể có retry; ghép bằng request ID + target/time/tracing thay vì bắt cùng một TCP sequence number ở hai phía.

### 17.5. Scope của packet capture

Nếu được cấp quyền capture ở backend/client, dùng filter theo **tuple tại điểm đo**, không chép IP của frontend VIP vào backend khi SNAT/proxy đã đổi nguồn. Chụp số packets/time window tối thiểu, ghi dropped packets và offloading; hạn chế payload để bảo vệ dữ liệu.

## 18. Network controls, probe sources và return path

### 18.1. Đường health probe khác đường user traffic

```text
External client -> Public LB frontend:443 -> Private backend:8080
Provider probe ------------------------> Private backend:/ready
Internal client -> Private LB ----------> Private backend:8080
```

Health check có thể xuất phát từ provider source ranges, service tags hoặc network nodes khác client/LB proxy, tùy loại dịch vụ. Nếu SG/NSG/NACL cho client traffic nhưng chặn probe, target Unhealthy dù app vẫn xử lý direct requests. Ngược lại probe thành công không chứng minh WAF/auth/app path cho request thật.

### 18.2. Stateful và stateless firewall

- **AWS Security Groups:** thường stateful; **Network ACLs:** stateless, phải xét cả chiều về với ephemeral ports đúng tuple.
- **Azure NSG:** có stateful flow semantics; UDR/Azure Firewall/thiết bị khác có thể làm reply path bất đối xứng.
- **Google Cloud VPC firewall:** policy/state theo loại firewall/LB; health checker/proxy source ranges phụ thuộc LB mode.

Không mở 0.0.0.0/0 cho backend chỉ để thấy health xanh. Xác định IP/source tags của health checker theo **đúng product/version**, LB data source IP và security owner. Một health probe có thể cần network allow vào cổng probe trong khi application port/routing có chính sách khác.

### 18.3. WAF/CDN, LB, backend và Security Group trả lỗi khác nhau

HTTP 403/429 có thể được tạo tại CDN, WAF, API gateway hoặc app. SG/NACL chủ yếu ảnh hưởng packet, không thông thường chủ động tạo HTTP 403 tùy Host/path. Một WAF deny request hợp lệ theo policy sẽ khiến backend logs rỗng; không quy “DNS hoặc target down”. Đọc response source theo LB/WAF logs.

### 18.4. Auth và virtual host của health check

Nếu probe gọi `/v1/orders` không có bearer token và app trả HTTP 401, backend không nhất thiết down. Health endpoint có contract riêng và access giới hạn theo nguồn tin cậy; không bỏ authentication của cả API chỉ vì health check fail.

Nếu HTTP Host do health checker gửi là IP:port mà app yêu cầu hostname khác, target có thể trả 404. Nhưng không phải product nào cho chỉnh Host/SNI tùy ý; phải kiểm probe request thực hoặc product semantics. Không tự đổi toàn bộ default vhost vì một target health mismatch.

### 18.5. Phân biệt route rule với network route

LB có thể accept TCP/443 nhưng Host `admin.example.test` không match API Host, trả default 404 mà không chọn target. Ngược lại listener rule đúng nhưng SG/NSG từ LB→backend TCP/8080 bị deny, có thể tạo connect timeout/reset/5xx tùy LB. Không sửa firewall cho một 404 chưa match rule, cũng không sửa HTTP path cho packet SYN bị chặn trước backend.

## 19. Đối chiếu thuật ngữ giữa các nhà cung cấp

### 19.1. Bảng định hướng, không phải cấu hình mặc định

| Phạm vi | AWS (ví dụ) | Google Cloud (ví dụ) | Azure (ví dụ) |
|---|---|---|---|
| HTTP(S) L7 routing | Application Load Balancer | Application Load Balancer + URL map | Application Gateway; Front Door cho edge/global |
| TCP/UDP L4 | Network Load Balancer | Network Load Balancer variants | Standard Load Balancer |
| Backend pool | Target group | Backend service + instance group/NEG | Backend pool |
| Health | Target health/health checks | Health checks/backend health | LB probes / App Gateway backend health |
| Global steering | Route 53 policies, Global Accelerator | Global LB, DNS steering theo sản phẩm | Front Door, Traffic Manager |
| Zone behavior | Theo LB type/target group/attributes | Theo global/regional scheme/backend placement | Theo SKU, zone redundancy, frontend/backend scope |
| Network control | SG, NACL, route tables | VPC firewall/policies/routes | NSG, UDR, Azure Firewall |
| Telemetry | CloudWatch/ELB access logs/flow logs | Cloud Monitoring/Logging/VPC Flow Logs | Azure Monitor/diagnostics/flow telemetry |

**Đây là bảng dịch thuật khái niệm**. Standard LB L4 không có URL host/path routing như App Gateway; một regional Application Gateway không tự biến thành global active-active; một L4 NLB không tự hiểu HTTP URL rules. Product/tier/version có thể thay đổi defaults và cách kiểm health.

### 19.2. Những thuộc tính cần xác minh theo product

- **AWS ALB/NLB:** enabled AZs, cross-zone and target-group attributes, health-check matcher, target type, source IP preservation, fail-open/fallback, draining/slow-start và stickiness.
- **Google Cloud:** external/internal, proxy/passthrough, global/regional backend services, instance groups/NEGs và health-check source ranges; một loại backend serverless có health semantics khác VM targets.
- **Azure:** Standard LB probe/rules khác Application Gateway HTTP settings, Host/SNI và custom probe; Azure Front Door origin health và Traffic Manager DNS steering là những hệ thống khác nhau.

Không khẳng định “tất cả targets unhealthy luôn khiến LB trả 503”, “mọi health checker xác thực TLS CA y như browser” hoặc “tất cả cloud LBs always cross-zone”. Muốn kết luận phải có **effective configuration và tài liệu product/version thực của hệ thống**.

### 19.3. Read-only metadata cũng có rủi ro

Các lệnh chỉ đọc vẫn có thể tiết lộ VPC/subnet/IP, account IDs, certificate metadata, backend names. Dùng credential được owner cấp, đúng cloud account/project/subscription/region, hạn chế fields/log scope và không xuất secrets hay toàn bộ inventory không cần thiết.

## 20. Công cụ kiểm tra cloud state và TCP/TLS/HTTP

### 20.1. AWS ELBv2: LB, listeners, target group và health

```bash
# Tên/ARN chỉ minh họa: thay bằng resource thực do owner xác minh.
# Account/profile/region phải đúng quyền điều tra.
aws elbv2 describe-load-balancers \
  --names "orders-public-lb" --region "ap-southeast-1"

aws elbv2 describe-target-groups \
  --load-balancer-arn "$LB_ARN" --region "ap-southeast-1"

aws elbv2 describe-listeners \
  --load-balancer-arn "$LB_ARN" --region "ap-southeast-1"

aws elbv2 describe-rules \
  --listener-arn "$LISTENER_ARN" --region "ap-southeast-1"

aws elbv2 describe-target-health \
  --target-group-arn "$TG_ARN" --region "ap-southeast-1"

aws elbv2 describe-load-balancer-attributes \
  --load-balancer-arn "$LB_ARN" --region "ap-southeast-1"

aws elbv2 describe-target-group-attributes \
  --target-group-arn "$TG_ARN" --region "ap-southeast-1"
```

Các lệnh `describe-*` là read-only API operations trong phạm vi AWS; IAM có thể deny. `describe-rules` phải phù hợp listener type/capabilities; nếu unsupported không có nghĩa target group không tồn tại. Health reason/status cần đọc trong ngữ cảnh enabled AZs, target type và LB type.

Khi điều tra network policy đúng ID:

```bash
aws ec2 describe-security-groups \
  --group-ids "$SG_ID" --region "ap-southeast-1"

aws ec2 describe-route-tables \
  --route-table-ids "$ROUTE_TABLE_ID" --region "ap-southeast-1"

aws ec2 describe-network-acls \
  --network-acl-ids "$NACL_ID" --region "ap-southeast-1"
```

### 20.2. Google Cloud: global và regional phải đúng scope

```bash
# Ví dụ cho global backend service; resource tên là placeholder.
gcloud compute backend-services describe "$BACKEND_SERVICE" \
  --global --project="$PROJECT_ID"

gcloud compute backend-services get-health "$BACKEND_SERVICE" \
  --global --project="$PROJECT_ID"

gcloud compute health-checks describe "$HEALTH_CHECK" \
  --global --project="$PROJECT_ID"

gcloud compute forwarding-rules list --project="$PROJECT_ID"
```

Nếu backend service thực là **regional**, chọn `--region="$REGION"` theo loại resource và CLI; chạy `--global` rồi nhận Not Found không chứng minh backend không có. `get-health` hỗ trợ khác nhau theo backend type (ví dụ serverless), không suy “missing health” là unhealthy khi method không áp được. Muốn điều tra Host/path routing còn phải đọc forwarding rule/target proxy/URL map tương ứng, không chỉ backend health.

### 20.3. Azure: Standard Load Balancer khác Application Gateway

```bash
az network lb show \
  --resource-group "$RG" --name "$LB_NAME"

az network lb probe list \
  --resource-group "$RG" --lb-name "$LB_NAME"

az network lb rule list \
  --resource-group "$RG" --lb-name "$LB_NAME"

az network application-gateway show-backend-health \
  --resource-group "$RG" --name "$APP_GATEWAY_NAME"
```

Application Gateway L7 có probes/Host/cert/SNI/backend HTTP settings khác Standard LB L4. Front Door/Traffic Manager có telemetry/commands riêng. Không dùng `az network lb probe list` để suy tình trạng origins của Front Door. RBAC và scope subscription/resource group có thể giới hạn; ghi rõ nếu bị Forbidden.

### 20.4. DNS và TLS/HTTP frontend cùng một VIP

```bash
# Quan sát DNS ở vị trí client lỗi; kiểm cả A và AAAA.
dig +short A api.example.test
dig +short AAAA api.example.test

# Test đúng SNI và HTTP Host nhưng ép VIP cụ thể, không tắt TLS verify.
curl -v --max-time 10 \
  --resolve api.example.test:443:198.51.100.80 \
  https://api.example.test/v1/orders

openssl s_client \
  -connect 198.51.100.80:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error </dev/null
```

`--resolve` bypass DNS trong phép thử này nên **không chứng minh DNS public đúng**. Dùng synthetic URL/account và thời lượng probe được duyệt; không đưa secrets vào terminal history hoặc chia sẻ raw outputs. Phân biệt IPv4/IPv6 và trust store của client thật.

### 20.5. Packet capture chỉ khi được cấp phép

```bash
# Chỉ trên client VM hoặc backend VM có quyền capture.
# IP này chỉ phục vụ ví dụ; filter phải chỉnh theo actual 5-tuple.
tcpdump -ni eth0 -p -s 128 -c 50 \
  'host 198.51.100.80 and tcp port 443'
```

Managed LB không nhất thiết cho raw PCAP tại dataplane. Backend L7 thường nhìn source là proxy IP và destination là target IP:port, vì vậy phải **đổi filter tại backend** thay vì sao chép frontend VIP. `-s 128` vẫn có thể chứa metadata nhạy cảm; ghi dropped packets/clock/point-of-view khi thu file.

## 21. Runbook 16 bước: LB, health check và zone distribution

### Bước 1 — Định nghĩa symptom bằng một flow

Ghi client location/network, time window/timezone, hostname, resolved IP, IPv4/IPv6, TCP/UDP, Host/path/method, observed TLS/HTTP/gRPC error, request ID. “Cloud LB chập chờn” không đủ cụ thể.

### Bước 2 — Chốt cấu trúc triển khai thực

LB loại L4/L7? Public/internal? Regional/global? Có CDN/WAF/DNS steering/Gateway trước LB không? Cụm hoạt động ở những regions/zones nào? Tránh áp một sơ đồ giả định cho mọi cloud.

### Bước 3 — Xác định DNS và frontend endpoint

DNS A/AAAA từ vị trí client, TTL/resolver cache, LB VIP/certificate, TLS SNI, listener health và public/private path. Nếu TCP SYN chưa tới endpoint, chưa bắt đầu từ target `/ready`.

### Bước 4 — Tách TCP/TLS/HTTP ở frontend

TCP connect timeout/refused, TLS handshake/verify error, HTTP response hay gRPC trailer? Test `curl --resolve` giữ SNI/Host để so từng VIP; không dùng `--insecure` làm kết luận TLS tốt.

### Bước 5 — Xác định listener/rule/target group của request thật

HTTP Host/path/method, listener port/protocol, priority, WAF/policy, default rule. Không lấy health của target group A để kết luận request thực match target group B đang khỏe.

### Bước 6 — Đọc registration, eligibility và health reason

Target group/backend service, IP:port/instance identity/zone, Healthy/Unhealthy/Initial/Draining/Unused, last transition và probe matcher. Nếu code mismatch, ghi actual HTTP status/Host/path/protocol.

### Bước 7 — Kiểm probe từ điểm nhìn của LB

Source ranges/tags, route/security policy, probe protocol/port/path, SNI/Host, expected status, interval/timeout/U/H. Một curl từ bastion không thay LB probe. Nếu provider có distributed health checks, chú ý reachability theo zone/location.

### Bước 8 — Đối chiếu readiness thực của backend

Process listener, Pod readiness/EndpointSlice hoặc VM process health, app logs, deployment version, service dependency và graceful shutdown. Healthy không tự chứng minh tất cả API/mTLS/gRPC methods khỏe.

### Bước 9 — So hướng client→LB với LB→backend

L7 thường hai TCP/TLS legs; L4 source IP preservation/SNAT tùy mode. Dùng actual tuples, cloud flow logs, target TCP logs và packet captures đã được cấp quyền. Kiểm route/firewall/return path.

### Bước 10 — Đọc cross-zone policy và backend zone membership

Enabled AZs, cross-zone attributes, target eligible counts và backend capacity theo zone. Không nhầm frontend zone metrics với backend zone metrics.

### Bước 11 — Đo traffic distribution đúng mẫu số

So request/connection/bytes per rule/target group/zone, cùng timestamp, health eligibility, stickiness, weights, HTTP/2 pooling và retries. Không suy load balancer lỗi từ “không 1/3 mỗi AZ”.

### Bước 12 — Kiểm N-1 zone capacity

Đo peak load, sustainable per-zone capacity, autoscaling warm-up, quotas, database/queue/network dependencies. Nếu mất một zone, hai zone còn lại có giữ được latency/error SLO không?

### Bước 13 — Nếu multi-region, đọc global steering riêng

Global LB/anycast/DNS records/routing policies và region health, active sessions, IPv4/IPv6, RPO/RTO dependencies. DNS TTL không là RTO; cần đo clients thực kết nối R2 và outcomes.

### Bước 14 — Ghép LB access log, target app log và monitoring

Cùng request ID, listener rule, target, timestamp, LB vs target 5xx, upstream connect/response times, health transitions và deployment events. Một aggregate metric chưa đủ root cause.

### Bước 15 — Viết giả thuyết có thể bác bỏ

Ví dụ “Target ở zone B bị loại vì probe HTTP path sai”: dự đoán probe 404 từ B cùng deployment timestamp, target health reason code mismatch, actual business endpoint vẫn 200 khi gọi đúng Host/path từ vị trí hợp lệ. Nếu probe 200 và status Unhealthy do TCP timeout, phải xem lại giả thuyết.

### Bước 16 — Đề xuất thay đổi đúng owner, kiểm lại toàn bộ

Sửa health path/expected codes, application readiness, backend port, SG/NSG, LB rule, cross-zone config, capacity hoặc global failover chỉ sau approval, blast radius, rollback. Đo lại TCP/TLS/HTTP/gRPC, target healthy transition, error rate/p95, capacity khi mất zone và negative security cases.

## 22. Mười hai tình huống chẩn đoán có phản chứng

### Tình huống A — Health check trả 404 sau deployment

**Triệu chứng:** Backend instances ở AZ-b được deploy phiên bản v2. LB console chuyển Unhealthy, client nhận 503; direct `GET /v1/orders` từ hệ thống debug đã được phép vẫn trả 200.

**Bằng chứng:** LB HTTP probe đang gọi `/healthz` port 8080, matcher 200, backend logs sau deploy ghi `GET /healthz -> 404`. Phiên bản v2 chỉ còn `/ready`.

**Giả thuyết:** Health check path không còn phù hợp contract của ứng dụng; LB loại targets còn phục vụ API.

**Phản chứng:** Nếu backend không listen port 8080 hoặc probe SYN bị SG deny trước HTTP, sẽ không có 404 thật tại app; tìm listener/firewall trước.

**Bước xử lý:** App/health-policy owner xác nhận readiness endpoint mới, cập nhật đồng bộ theo change process, kiểm targets chuyển Healthy và request thật thành công. Không chỉ mở matcher chấp nhận mọi 4xx để “xanh”.

### Tình huống B — Probe source bị firewall chặn, app còn khỏe

**Triệu chứng:** Sau cập nhật SG/NSG, target Unhealthy trên LB mặc dù curl từ bastion trong VPC tới endpoint đúng nhận 200.

**Bằng chứng:** Provider health probe timeout, cloud flow/firewall logs cho thấy source từ health-check network bị deny trên port probe, còn bastion IP được allow.

**Giả thuyết:** Policy chặn health checker; bastion có đường khác.

**Phản chứng:** Nếu health-check packet tới backend và app trả HTTP 404/500 thì network deny không phải nguyên nhân duy nhất.

**Bước xử lý:** Network/security owner xác minh trusted source ranges/service tags và cấp quyền tối thiểu cho probe port/path; không mở mọi nguồn vào backend.

### Tình huống C — L4 TCP health xanh, HTTPS/gRPC thật lỗi

**Triệu chứng:** L4 backend `Healthy` theo TCP check tới port 443, nhưng clients báo certificate hostname mismatch hoặc gRPC UNAVAILABLE.

**Bằng chứng:** TCP connect thành công, TLS cert thiếu SAN phù hợp hoặc backend không hỗ trợ ALPN/HTTP2. Probe chỉ kiểm TCP.

**Giả thuyết:** Health kiểm tầng thấp hơn ứng dụng, nên phản ánh khả năng mở socket chứ không bảo đảm TLS/HTTP/gRPC.

**Phản chứng:** Nếu client không hoàn thành TCP SYN/SYN-ACK, phải chuyển sang route/firewall/LB listener.

**Bước xử lý:** Điều tra TLS endpoint/cert/SNI/protocol/backend contract; xem lại health strategy theo khả năng LB, không sửa threshold để che lỗi.

### Tình huống D — Traffic hai zone Healthy nhưng 5xx tăng sau mất zone thứ ba

**Triệu chứng:** AZ-b unavailable; LB chuyển traffic sang AZ-a/az-c, cả hai vẫn Healthy. 5xx và p99 tăng lên cao trong 10 phút.

**Bằng chứng:** Trước sự cố mỗi AZ nhận 1.000 RPS, hiện mỗi zone còn lại 1.500 RPS nhưng sustainable capacity chỉ 1.200 RPS/zone.

**Giả thuyết:** Zonal failover đã điều hướng được traffic nhưng N-1 capacity không đủ, queue/latency tăng.

**Phản chứng:** Nếu mỗi zone còn lại có headroom dồi dào, CPU/concurrency bình thường và lỗi chỉ gắn một backend version, capacity thiếu không phải giải thích chính.

**Bước xử lý:** Capacity/autoscaling owner xem pre-warm/provisioning, reduce load có kiểm soát; không chỉ chỉnh health interval.

### Tình huống E — Cross-zone routing không như người vận hành tưởng

**Triệu chứng:** LB nodes của zone A không phục vụ được clients ở A sau khi local-zone targets bị unhealthy, dù zone B có nhiều healthy targets.

**Bằng chứng:** Effective LB/target group setting không cho/chưa triển khai cross-zone target selection theo sản phẩm; access/network logs cho thấy no eligible local targets hoặc backend zone khác không được chọn.

**Giả thuyết:** Frontend A bị giới hạn lựa chọn local-zone; tổng healthy count toàn region che thiếu backend tại zone A.

**Phản chứng:** Nếu LB từ zone A thực chọn targets B nhưng SYN timeout, lỗi là cross-zone reachability/network path chứ không phải thiếu permission chọn zone.

**Bước xử lý:** LB architecture owner đánh giá cross-zone enablement, capacity/latency/chi phí và an ninh rồi mới thay.

### Tình huống F — Lệch requests vì HTTP/2 connection reuse

**Triệu chứng:** L4 LB chia gần đều 100 connections lên hai targets, nhưng requests là 95% vào backend A và 5% vào backend B.

**Bằng chứng:** Một client mở HTTP/2/gRPC TCP connection rất lâu trên backend A và phát hàng nghìn RPCs; các connections khác chỉ có vài requests.

**Giả thuyết:** LB cân theo flows/connections, không cân mỗi RPC; request counts không tương ứng connection counts.

**Phản chứng:** Nếu loại LB thực route mỗi HTTP request theo policy khác và không có affinity, cần kiểm active algorithm, backend readiness, weights hoặc telemetry labels.

**Bước xử lý:** Đánh giá behavior theo sản phẩm, pooling và client fanout; không vội đổi hash/weights toàn production.

### Tình huống G — Weighted 10% canary không xuất hiện trong 20 samples

**Triệu chứng:** Canary v2 weight 10%; chạy 20 requests từ cùng client không gặp v2, kỹ sư bảo LB không áp cấu hình.

**Bằng chứng:** Nếu requests độc lập với p=0.1, xác suất không gặp v2 là 0.9^20 ≈ 12.16%; nếu có session cookie/sticky, mẫu còn ít độc lập hơn.

**Giả thuyết:** Số mẫu nhỏ/affinity tạo hiện tượng bình thường, không đủ để chứng minh config stale.

**Phản chứng:** Nếu active rule áp cho 100% traffic v1, hoặc target group v2 không eligible, weight thực không đúng; cần đọc attributes/logs.

**Bước xử lý:** Thử synthetic sampling theo rule và client cohorts đã duyệt, đọc selected target, không tăng traffic lớn gây tải.

### Tình huống H — Multi-region failover nhưng DNS cache giữ region cũ

**Triệu chứng:** Region R1 lỗi, global traffic manager báo chuyển sang R2; một nhóm clients vẫn timeout tại R1, nhóm khác hoạt động tại R2.

**Bằng chứng:** Recursive/OS/app DNS cache ở clients lỗi còn IP của R1, existing connections vẫn tới R1; DNS authoritative đã chuyển nhưng resolver behavior khác nhau.

**Giả thuyết:** Client traffic chuyển theo cache/connection lifecycle, không đồng thời với steering policy.

**Phản chứng:** Nếu clients đã resolve R2 và gửi SYN tới R2 nhưng TLS/HTTP lỗi, phải kiểm R2 backend/data/TLS, không đổ cho TTL.

**Bước xử lý:** DNS/edge owner đo resolved IP per client và retry behavior, tune cache/reconnection ở phạm vi phù hợp; không khẳng định RTO bằng TTL.

### Tình huống I — Health check xanh nhưng chọn sai listener rule/target group

**Triệu chứng:** Health dashboard của `orders-v1` toàn Healthy, nhưng client request `/v2/orders` trả 503.

**Bằng chứng:** L7 route `/v2/*` chọn target group `orders-v2`, nhóm này không có eligible targets; health dashboard được chụp chỉ từ `orders-v1`.

**Giả thuyết:** Người điều tra nhìn sai group/rule; actual request route chọn một pool khác.

**Phản chứng:** Nếu access log cho thấy request thực chọn `orders-v1` và target phản hồi 503, không thể quy no endpoints ở v2.

**Bước xử lý:** So Host/path/matched rule/group và target health đúng mục tiêu, không đổi health checker của nhóm không liên quan.

### Tình huống J — Backend có cert đúng nhưng upstream TLS sai SNI

**Triệu chứng:** Client TLS frontend valid, LB L7 trả 502 khi proxy kết nối HTTPS backend; backend app health TCP OK.

**Bằng chứng:** Proxy upstream TLS handshake error; backend virtual host yêu cầu SNI `backend.internal.test`, nhưng upstream settings gửi hostname/IP khác hoặc không tin CA backend.

**Giả thuyết:** Hai TLS legs có trust/SNI khác, upstream bị lỗi.

**Phản chứng:** Nếu upstream TLS hoàn tất, backend app log nhận request và trả 502, phải kiểm app/upstream dependency khác.

**Bước xử lý:** TLS/backend settings owner xác minh SNI, trust chain, mTLS identity; không thay public frontend certificate nếu nó đã hợp lệ.

### Tình huống K — Draining chậm và backend terminate quá sớm

**Triệu chứng:** Sau deployment, có các TCP reset/502 trong vài giây, trong khi targets sau cùng đều Healthy. Lỗi dính các long-lived streams vào version cũ.

**Bằng chứng:** Backend cũ được deregister nhưng app process bị kill trước khi in-flight requests/streams thoát; LB draining và app termination grace period không tương thích.

**Giả thuyết:** Lifecycle/connection draining race, không phải overall health check failure.

**Phản chứng:** Nếu reset xuất hiện trên fresh connections tới targets mới và không gắn deployment, phải kiểm LB→backend network hoặc TLS.

**Bước xử lý:** Deployment/platform owner điều chỉnh graceful shutdown/deregistration/connection lifecycle theo tải thực; kiểm cùng request IDs.

### Tình huống L — Tất cả targets Unhealthy nhưng vẫn thấy backend requests

**Triệu chứng:** Console báo toàn targets Unhealthy, nhưng access logs của backend vẫn có traffic do LB gửi.

**Bằng chứng:** Product/target group được cấu hình hoặc có documented **fail-open/fallback** khi không còn healthy targets trong phạm vi; packet/logs có selected targets dù health state đỏ.

**Giả thuyết:** Đây có thể là behavior của implementation, không phải monitoring sai.

**Phản chứng:** Nếu target logs là request cũ đang drain, hoặc do nguồn ngoài LB gửi, chưa thể kết luận fail-open; cần xác minh source, timestamp và product semantics.

**Bước xử lý:** Tra policy đúng LB/product và đảm bảo runbook không nói “0 Healthy chắc chắn không có request”. Không tạo outage thử fail-open trên production.

## 23. Ba bài thực hành phân tích bằng chứng không thay hạ tầng

### 23.1. Bài thực hành A — Từ 503 đến đúng target group

**Đề bài:** Nhóm hỗ trợ báo 503 cho `https://api.example.test/v2/orders`. Inventory cho thấy LB L7 có hai rules:

```text
Rule 10: Host=api.example.test, Path=/v1/* -> TG-ORDERS-V1
Rule 20: Host=api.example.test, Path=/v2/* -> TG-ORDERS-V2

TG-ORDERS-V1: 6/6 Healthy
TG-ORDERS-V2: 0/4 Healthy
Backend /v2/ready: có 200 khi gọi từ bastion
LB probe cho TG-ORDERS-V2: HTTP GET /healthz -> 404
```

**Cách phân tích:**

1. Xác minh request thực match rule 20, không dùng dashboard v1 làm bằng chứng.
2. Đọc health reason của v2: HTTP code mismatch hay TCP timeout?
3. Kiểm backend logs cho `/healthz` và kiểm phiên bản app có `/v2/ready` không.
4. So nguồn probe và source bastion; 200 direct không chứng minh LB probe match.
5. Lập giả thuyết: health path sai có thể loại toàn bộ v2.
6. Đưa ra **phép kiểm phản bác**: nếu probe vẫn 404 dù sửa app để hỗ trợ `/healthz` trên môi trường thử, cần đọc Host/SNI/route matcher.

**Kết luận dự kiến:** Trước mắt chứng minh **v2 target group health-check mismatch**, không được tuyên bố chắc LB sẽ trả 503 khi toàn bộ unhealthy nếu chưa xác minh product fail-open. Hướng thay đổi phải có owner và verify cả `/v2/orders`, health state, negative requests ngoài path.

### 23.2. Bài thực hành B — Zone failover đạt định tuyến nhưng hụt capacity

**Dữ liệu giả định:**

```text
Total demand:             3600 RPS
Three zones:              A, B, C
Normal per-zone load:     1200 RPS
Sustainable capacity/AZ:  1500 RPS
Zone B fails completely.
```

**Câu hỏi:** Hai zones còn lại có thể giữ 3.600 RPS ở SLO nếu re-route đều không?

**Tính toán:** Hai zones còn lại mỗi zone phải nhận 1.800 RPS, vượt capacity 1.500 **20% so với công suất mỗi zone**, tổng capacity 3.000 RPS, thiếu 600 RPS (**16,7% tổng nhu cầu**). Một health check nhanh có thể vẫn xanh, nhưng latency/5xx tăng là điều có thể dự đoán.

**Bằng chứng phân biệt:** Nếu cloud metrics cho thấy backend traffic A/C ~1.800 RPS mỗi zone nhưng CPU/concurrency/queue chạm giới hạn, đây là overload sau steering. Nếu A/C chỉ nhận 1.200 RPS còn nhiều clients vẫn tới B, còn lỗi global steering/frontend reachability. Nếu A/C có capacity đủ nhưng 503 gắn riêng TG mới, phải xem route/health chứ không quy thiếu capacity.

**Kết luận:** Đừng dùng `HealthyTargetCount` thay mô hình capacity N-1. Đề xuất pre-warmed capacity/auto scaling và throttling strategy qua owner, không tự tăng replicas quá quota hay kích hoạt zone shift.

### 23.3. Bài thực hành C — Phân biệt DNS region failover với lỗi TLS ở region dự phòng

**Dữ liệu giả định:**

```text
DNS authoritative: api.example.test -> R2 VIP
Client X resolver:                   -> R1 VIP (cached)
Client Y resolver:                   -> R2 VIP
R2 TCP connect:                      OK
R2 TLS:                              certificate SAN missing api.example.test
R1 TCP connect:                      timeout
```

**Phân tích:**

- Với client X, trước hết lỗi là vẫn dùng endpoint R1 cũ; TTL/cache/connection lifecycle cần đo.
- Với client Y, **đã tới R2** nên không thể đổ lỗi cache R1; vấn đề TLS frontend của R2 rõ ràng.
- Chỉnh DNS thêm lần nữa không làm cert SAN của R2 tự đúng.
- Giảm TTL không bảo đảm mọi clients chuyển ngay; cần kiểm SNI Host bằng `--resolve`.

**Phép thử:** So DNS A/AAAA theo resolver client, curl ép VIP R2 giữ URL hostname, OpenSSL `-servername`, certificate SAN/trust, LB logs. Dùng synthetic endpoint, không tắt cert verification rồi gọi failover khỏe.

**Kết luận:** Một “multi-region outage” có thể có **hai lỗi ở hai tầng**: DNS cache ở nhóm client X và TLS binding sai ở R2. Báo owner DNS/edge và PKI riêng, theo timeline.

## 24. Mẫu biên bản Cloud LB troubleshooting

Dữ liệu dưới đây **chỉ để học**, không phải kết quả đo có thật:

```text
INCIDENT ID            : CLOUD-LB-DEMO-009
Service                : orders API / HTTPS
Time window            : 2026-12-08 09:10-09:40 ICT (UTC+07)
Client symptom         : GET /v2/orders -> HTTP 503
Client network         : corporate VPN, region/client ISP đã xác minh
DNS result             : api.example.test -> 198.51.100.80 (IPv4)
Client 5-tuple         : 10.10.1.15:51500 -> 198.51.100.80:443
Cloud/provider         : provider/SKU thực phải điền
LB scope               : Regional L7, region R1, AZ-a/b/c
Frontend               : HTTPS:443, SNI api.example.test
Listener rule          : Host api.example.test + Path /v2/* -> TG-V2
Target group           : TG-V2, port 8080, HTTP probe
LB health config       : GET /healthz, expect HTTP 200
Health summary         : az-a 2/2, az-b 0/2, az-c 2/2 Healthy
Health reason az-b     : HTTP code mismatch, actual 404 (minh họa)
Target registration    : 6 targets, 2 Unhealthy, 0 Draining
Target lifecycle       : v2 deployed 09:09 ICT, start/ready timings
Cross-zone attribute   : Chưa xác minh / owner cần đọc
Backend source-IP view : LB proxy private IP, not client original
LB status source       : LB-generated 503 hoặc backend 503 -> cần xem logs
Frontend TLS           : Cert SAN/chain OK đối với client test
Upstream TLS           : Không có; HTTP:8080 (minh họa)
LB logs                : req-id abc1, selected_target -, error 503
App logs               : health /healthz returns 404 on az-b
Network check          : Probe source SG/NSG chưa có deny cùng window
User load              : 3000 RPS peak, per-zone capacity đang đo
Observed               : az-b targets fail HTTP probe, other AZs eligible
Inferred               : Health path/version mismatch có thể loại az-b
Unknown                : Cross-zone backend choice, retry/fail-open semantics
Next discriminator     : Probe request logs and target group attributes
Change owner           : App + cloud LB team
Not performed          : Không sửa health check/SG, không đổi DNS/zone
Proposed action        : Kiểm lại readiness contract, update qua change
Post-fix positive      : Probe Healthy; real HTTPS /v2/orders 200
Post-fix negative      : Unallowed source/Host/path vẫn bị chặn đúng
SLO verification       : Error rate, p95/p99, N-1 capacity, region steering
Data handling          : Logs/flow/PCAP scoped, ACL/retention được duyệt
```

### 24.1. Phát biểu đúng mức chắc chắn

| Mức | Ví dụ | Không nên nói |
|---|---|---|
| **Observed** | “LB health checker nhận HTTP 404 cho `/healthz` ở hai targets az-b.” | “LB thuật toán cân bị hỏng.” |
| **Inferred** | “Probe path mismatch sau deploy có thể làm targets az-b ineligible.” | “Mọi request 503 chắc do 404 health.” |
| **Confirmed** | “Target logs và probe logs/time/rule khớp, target bị loại đúng health reason; fix được duyệt khôi phục traffic/SLO.” | “Không cần kiểm zone capacity và backend business path.” |

### 24.2. Checklist handoff

```text
[ ] Client DNS, resolved VIP, IPv4/IPv6, Host/SNI/path/port/time
[ ] LB product/SKU/scope regional/global, listener/protocol/rule
[ ] Target group/backend service, eligible target IDs/IP:port/zones
[ ] Health probe: protocol/port/path/Host/SNI/matcher/timeout/I/U/H
[ ] Health reason/last transition, backend logs, deployment timeline
[ ] Source ranges/tags, SG/NSG/NACL/routing/NAT/return path
[ ] LB vs target 4xx/5xx, selected upstream, request ID, retries
[ ] Cross-zone attributes, enabled zones, frontend vs backend zone
[ ] Request/connection/bytes distribution, affinity/weights, per-AZ capacity
[ ] N-1 capacity, scaling warm-up, target draining
[ ] If multi-region: edge/DNS steering, TTL/caches, RPO/RTO dependencies
[ ] User-centric TCP/TLS/HTTP/gRPC success + latency and error rate
[ ] Observed/Inferred/Unknown and next discriminating experiment
[ ] Change owner, approval, rollback, positive and negative checks
[ ] Logs/PCAP/flow metadata privacy, access controls and retention
```

## 25. Những sai lầm cần tránh

- **“LB có trạng thái Active nghĩa API khỏe.”** Resource/control state không bảo đảm listener, routes và backend traffic.
- **“Target Healthy là mọi HTTP request đều 200.”** Probe có thể chỉ là TCP hoặc `/ready`, khác workload thực.
- **“Target Unhealthy nghĩa VM/Pod chết.”** Probe path, port, matcher, source firewall, Host hoặc SNI có thể sai.
- **“App curl trực tiếp OK thì health checker cũng thấy OK.”** Nguồn IP, Host, TLS và đường mạng có thể khác.
- **“TCP health check 443 xanh nghĩa HTTPS certificate chuẩn.”** TCP connect không kiểm SAN/CA/gRPC.
- **“Health HTTP 200 nghĩa database writer healthy.”** Health contract có thể không gọi database/identity.
- **“Probe phải gọi toàn bộ nghiệp vụ thật mỗi giây.”** Có thể tạo tải/cascade và lộ secrets.
- **“Cứ matcher chấp nhận 200–499 để hết unhealthy.”** Có thể coi 401/403/404 của health endpoint là Healthy sai.
- **“Tăng unhealthy threshold sẽ chữa route lỗi.”** Chỉ đổi thời gian đánh giá, không sửa lỗi backend/path.
- **“Timeout=3s, I=10s, U=3 thì đúng 30s chắc chắn phát hiện.”** Probe scheduling/propagation và timeout khác.
- **“0 healthy nghĩa chắc chắn LB ngừng forward.”** Một số products có fail-open/fallback.
- **“0 healthy nhưng thấy request nghĩa console sai.”** Có thể fail-open, draining, traffic ngoài LB.
- **“Target Draining không còn kết nối.”** In-flight/keepalive/gRPC streams có thể tồn tại.
- **“Target group có 6 targets thì 6 targets đều eligible.”** Registered khác healthy/usable và zone enablement.
- **“Client connect frontend TLS OK thì backend TLS OK.”** L7 có upstream TLS leg khác.
- **“L4 luôn giữ source IP khách hàng.”** Phụ thuộc product/mode/NAT/PROXY protocol.
- **“X-Forwarded-For là TCP source IP và luôn đáng tin.”** Header có thể spoof nếu trust chain sai.
- **“Chỉ sửa SG inbound, không cần đường về.”** NACL stateless, NAT/route/conntrack và proxy source cần xét.
- **“Một LB được triển khai 3 AZ nghĩa request phải 1/3 từng AZ.”** Capacity/weights/affinity/zone policies làm lệch.
- **“Cross-zone enabled chắc toàn bộ AZs reachable.”** Network/firewall/return path vẫn có thể lỗi.
- **“Frontend zone traffic bằng backend zone traffic.”** Cross-zone selection tạo khác biệt.
- **“Hai zones Healthy còn lại chắc chịu được một zone mất.”** N-1 capacity và phụ thuộc có thể thiếu.
- **“Auto scaling sẽ có capacity tức thì.”** Provision/startup/warm-up/probe có latency.
- **“Mỗi HTTP request được L4 LB cân lại.”** Long-lived TCP/HTTP2/gRPC có thể giữ cùng backend.
- **“20 requests không thấy canary 10% nghĩa LB config stale.”** Sampling ngẫu nhiên và stickiness.
- **“Backend nhiều requests hơn chứng minh được nhiều connections hơn.”** HTTP/2 streams/retries khác.
- **“Cùng hostname nghĩa mọi client tới cùng LB.”** Geo DNS, CDN, A/AAAA và caching.
- **“Regional LB tự failover giữa hai regions.”** Cần global steering/data readiness được cấu hình.
- **“DNS TTL=30s nghĩa RTO=30s.”** Cache và existing connections làm clients chuyển không đồng thời.
- **“Kết nối R2 HTTPS được là business recovery xong.”** Database consistency/identity/state có thể lỗi.
- **“HTTP 404 luôn backend route lỗi.”** Có thể listener default rule/CDN/WAF.
- **“HTTP 503 luôn vì không có targets.”** Ứng dụng cũng có thể trả 503.
- **“HTTP 504 luôn do server CPU.”** Upstream connect/response/network timeouts khác nhau.
- **“HTTP/2 200 nghĩa gRPC thành công.”** Cần `grpc-status` trailers.
- **“WAF 403 nghĩa SG đang drop TCP.”** L7 denial khác network drop.
- **“Flow log ACCEPT nghĩa TLS/HTTP OK.”** Chỉ là luồng được cho phép theo nguồn đo.
- **“LB 5xx metric và backend 5xx metric có chung mẫu số.”** Retry/cache/edge rejects làm khác.
- **“Provider health metrics thời gian thực tuyệt đối.”** Có sampling, aggregation và lag.
- **“Bật packet capture ở managed LB bất cứ lúc nào.”** Có thể không hỗ trợ, phải dùng logs và captures endpoint.
- **“Chỉnh LB health, AZ membership hoặc DNS ngay để thử.”** Thay cấu hình production có blast radius và làm mất hiện trường.
- **“Gửi raw LB logs và PCAP ra ngoài không nhạy cảm.”** Có thể lộ token, IP, topology và dữ liệu khách hàng.

## 26. Bài tập tự đánh giá có đáp án

### Bài tập 1 — Phân biệt L4 và L7

Một hệ thống cần route theo HTTP Host và path `/v1/orders`. Một TCP/UDP L4 load balancer thuần túy có thể đọc path để chọn target không?

**Đáp án:** Không theo chức năng L4 thuần. Cần L7 proxy/HTTP routing component hoặc kiến trúc có routing ở tầng khác. Không gán HTTP Host/path rule cho L4 flow hash.

### Bài tập 2 — Health TCP xanh nhưng TLS không hợp lệ

Target TCP/443 Healthy, browser báo certificate SAN mismatch. Lỗi health status hay TLS?

**Đáp án:** TCP probe chỉ chứng minh một kết nối TCP có thể thiết lập theo probe. Điều tra certificate presented/SNI/SAN/CA ở đúng TLS termination, không sửa probe threshold để che TLS failure.

### Bài tập 3 — Probe 404, API 200

LB health probe `GET /healthz` trả 404, direct `GET /v1/orders` trả 200. Đâu là giả thuyết đầu?

**Đáp án:** Probe path/Host/version contract không phù hợp. Cần log probe request thật, target health reason, security/path/scheme trước khi nói app down; direct test dùng nguồn khác nên chỉ là đối chứng một phần.

### Bài tập 4 — HTTP 401 trên probe

Endpoint được health checker gọi yêu cầu Authorization và trả 401. Giải pháp có phải bỏ auth của mọi business API?

**Đáp án:** Không. Thiết kế readiness endpoint đủ an toàn, phạm vi nguồn probe giới hạn, phản ánh khả năng phục vụ; chỉnh đúng app/health policy qua owner.

### Bài tập 5 — Health 3 lần thất bại

Interval=10s, Unhealthy threshold=3, timeout=3s. Có thể tuyên bố LB chắc loại target đúng 30 giây sau sự cố không?

**Đáp án:** Không. Trong mô hình lịch đều, ba kết quả fail thường cách nhau hai intervals từ lần đầu, thời gian từ thời điểm lỗi còn phụ thuộc pha probe, timeout và propagation. Dùng provider health events/timestamps thay vì công thức như SLA.

### Bài tập 6 — 0 Healthy nhưng có requests

LB console báo 0 targets Healthy, app logs vẫn nhận requests từ LB source. Có chắc console sai không?

**Đáp án:** Không. Một số LB có fail-open/fallback khi toàn bộ targets unhealthy; cũng có thể là draining/external traffic. Xác minh product behavior, logs/source và thời gian.

### Bài tập 7 — Registered ≠ eligible

Target group có 8 instances, chỉ 5 Healthy, 2 Unhealthy, 1 Draining. Có thể dùng 8 để tính effective serving capacity ngay không?

**Đáp án:** Không. Phải xác định các targets eligible và cách LB xử lý Draining/fail-open. Effective capacity phụ thuộc trạng thái, zone, per-target capacity và policy thực.

### Bài tập 8 — Hai TLS legs

Client TLS handshake với LB thành công nhưng L7 LB trả 502 do upstream HTTPS handshake failure. Nên đổi public certificate trước không?

**Đáp án:** Không nếu frontend cert đã được verify. Kiểm backend TLS SNI/trust/CA/mTLS/port/protocol, LB error logs và target listener.

### Bài tập 9 — Sai mẫu số theo rule

`TG-orders-v1` Healthy, client `/v2/orders` lỗi 503. Bước kiểm đầu?

**Đáp án:** Xem Host/path listener rule thực chọn target group nào. Phải kiểm health của `TG-orders-v2` và upstream logs, không lấy v1 làm đại diện.

### Bài tập 10 — Cross-zone có phải luôn miễn phí?

Tổ chức định bật cross-zone routing khi local AZ thiếu targets. Có được khẳng định không làm tăng latency/chi phí không?

**Đáp án:** Không. Tùy cloud/product/billing, network path và distance giữa zones có thể tác động. Cần kiểm routing feasibility, data transfer cost, latency và N-1 capacity qua owner.

### Bài tập 11 — Capacity N-1 từ ba zones

Tổng peak load 3.000 RPS, ba zones đang xử lý 1.000 RPS/zone. Khi mất một zone và cân đều, tải zone còn lại?

**Đáp án:** 1.500 RPS/zone, tăng **50%** so với bình thường. Phải có capacity tương ứng và khả năng steering.

### Bài tập 12 — Có đủ capacity nếu mỗi zone 1.200?

Tiếp tục bài 11, mỗi zone có sustainable capacity 1.200 RPS. Hệ thống đủ N-1 không?

**Đáp án:** Không. Hai zones còn lại chịu tối đa 2.400 RPS, thiếu 600 RPS so với 3.000, tức 20% nhu cầu. Health check có thể vẫn xanh khi overload.

### Bài tập 13 — Frontend zone khác backend zone

Cloud metrics cho frontend `az-a` 70% request, nhưng target logs của `az-a` chỉ 35%. Đó luôn là bug?

**Đáp án:** Không. Cross-zone selection có thể đưa request tới backends ở AZ khác. Xác định dimensions, source logs và backend zone mapping trước khi kết luận.

### Bài tập 14 — Traffic cân theo connections nhưng không cân requests

L4 LB có hai targets, mỗi target nhận 50 TCP connections; backend A nhận 10.000 gRPC requests, B nhận 200. Có mâu thuẫn không?

**Đáp án:** Không. Một TCP/HTTP2 connection có thể mang nhiều RPCs; L4 flow-level balancing không cam kết request-level distribution. So active connections, bytes, lifetime và request counts.

### Bài tập 15 — Canary p=10%

Nếu mỗi request lựa chọn độc lập v2 với xác suất 0,1, có bao nhiêu khả năng 20 requests liên tục không tới v2?

**Đáp án:** `0.9^20 ≈ 0.1216`, tức khoảng **12.16%**. Stickiness hoặc pooling làm giả định độc lập không phù hợp nên không dùng công thức cho mọi LB.

### Bài tập 16 — Client source sau LB

Backend logs thấy source là LB proxy IP, còn header `X-Forwarded-For` có IP khác. Địa chỉ nào là source TCP socket?

**Đáp án:** IP mà backend TCP peer quan sát là source của upstream socket, thường LB proxy. XFF là metadata về client mà chỉ nên tin khi proxy chain đã xác thực; không nhầm chúng.

### Bài tập 17 — Stateless NACL

LB→backend TCP SYN tới được target nhưng SYN-ACK không quay lại qua một subnet NACL. Có thể chỉ cần kiểm inbound 8080 không?

**Đáp án:** Không. Với NACL stateless phải xem outbound/return source-dest/ephemeral ports, route/NAT/stateful devices và đúng 5-tuple; đồng thời phân biệt SG stateful.

### Bài tập 18 — HTTP 503 do LB hay app?

LB access log `selected_target=-`, `lb_status=503`, target_status trống. Điều gì đáng nghi hơn?

**Đáp án:** LB/proxy tự tạo 503 vì không chọn target, rule/health/policy. Nhưng log schema cụ thể cần được xác minh; đối chiếu target health/route và backend logs trước khi khẳng định.

### Bài tập 19 — Target trả 503

LB log ghi target `10.30.2.15:8080` và target_status=503; app log cùng request ID xác nhận 503. Có gọi đó là “LB không có healthy targets” không?

**Đáp án:** Không. Có bằng chứng backend đã nhận và trả HTTP 503; điều tra application/dependency/saturation, không sửa DNS/health matcher tùy tiện.

### Bài tập 20 — DNS TTL và RTO

Authoritative DNS failover sang region R2 với TTL 30 giây nhưng một số clients vẫn tới R1 sau 2 phút. Có phải impossible?

**Đáp án:** Không. Recursive/OS/app caches, retained connections và behavior riêng của clients có thể giữ R1; đo resolved IP thực và connection lifecycle, không xem TTL là RTO bảo đảm.

### Bài tập 21 — Region dự phòng TLS fail

Client sau failover đã tới R2 VIP, TCP connect OK nhưng certificate SAN không có `api.example.test`. Có nên tiếp tục sửa DNS routing?

**Đáp án:** Trước tiên xác minh correct SNI/certificate của R2. Routing tới R2 đã xảy ra trong phép thử; còn TLS frontend sai cần PKI/LB owner xử lý. Cũng phải kiểm những clients khác chưa chuyển.

### Bài tập 22 — gRPC status

gRPC response có HTTP/2 200 và trailers `grpc-status=14`. Đó là request thành công?

**Đáp án:** Không; gRPC 14 = UNAVAILABLE. Kiểm routing/protocol/upstream/backend và deadline, không dùng HTTP code duy nhất.

### Bài tập 23 — Flow log ACCEPT

VPC Flow Logs báo ACCEPT đối với LB→backend TCP flow. Có chứng minh app đã gửi HTTP response không?

**Đáp án:** Không. ACCEPT chỉ nói một lớp network filtering/flow telemetry cho thấy flow được phép, chưa xác nhận SYN/SYN-ACK, TLS, HTTP. Cần proxy/backend logs và packet/path evidence.

### Bài tập 24 — Đề xuất thay đổi khi probe đỏ

Một kỹ sư đề xuất mở backend SG inbound 0.0.0.0/0, tăng matcher 200–499 và disable zone B cùng lúc để “thử có hết lỗi”. Có nên chấp nhận không?

**Đáp án:** Không. Ba thay đổi tăng rủi ro an ninh và xóa khả năng quy nguyên nhân. Đo probe source/path/status, network policy, health reason, zone capacity trước; nếu fix cần, chọn **một thay đổi hẹp** với owner/approval/rollback và positive/negative verification.

## 27. Tổng kết bằng sơ đồ phân tầng

```mermaid
flowchart TD
  A["Client gặp timeout / 5xx"] --> B{"DNS/VIP đúng?"}
  B -->|Không| C["Kiểm DNS cache, IPv4/IPv6, global steering"]
  B -->|Có| D{"Frontend TCP/TLS OK?"}
  D -->|Không| E["Kiểm listener, route/firewall, SNI/cert"]
  D -->|Có| F{"Đúng listener rule/target group?"}
  F -->|Không| G["Kiểm Host/path/default routing, WAF"]
  F -->|Có| H{"Targets eligible và health reason?"}
  H -->|Không| I["Probe path/port/Host, source, U/H, registration"]
  H -->|Có| J{"Upstream TCP/TLS/HTTP OK?"}
  J -->|Không| K["Backend listener, network path, TLS, app logs"]
  J -->|Có| L{"Phân phối theo zone/region và SLO OK?"}
  L -->|Không| M["Cross-zone, affinity, N-1 capacity, global DNS"]
  L -->|Có| N["Xác nhận user outcome và giám sát liên tục"]
```

**Năm nguyên tắc mang về hiện trường:**

1. **Kiểm đúng flow và đúng target group.** Tên LB, status Active hoặc health của nhóm khác không nói gì chắc chắn về Host/path đang lỗi.
2. **Health check chỉ là một thước đo có cấu hình.** Ghi protocol, port, path, Host/SNI, matcher, probe source, threshold, trạng thái và timestamp; không đồng nhất với readiness/business outcome.
3. **Cân bằng theo zone cần đánh giá cùng capacity.** Cross-zone policy và source of metrics quan trọng; một zone mất có thể khiến hai zone Healthy còn lại không chịu nổi tải.
4. **Failover giữa regions cần cả steering và ứng dụng/dữ liệu.** DNS TTL không phải RTO; TLS, auth, sessions, RPO/RTO và dependencies của region dự phòng cần kiểm.
5. **Ghép logs và metrics nhiều lớp để viết kết luận.** Client TCP/TLS, LB listener/rule/target health, backend request ID/status, selected target/zone và return path; phân biệt Observed, Inferred và Unknown.

**Kết luận:** Để **đánh giá load balancer, health check và phân phối giữa các vùng**, hãy bắt đầu bằng **client và DNS/VIP thực → frontend TCP/TLS → listener/rule → backend eligibility/health probe → upstream TCP/TLS/HTTP/gRPC → target zone/capacity → regional/global steering**, kết hợp health reasons, access/flow logs và kiểm chứng hai chiều. Chỉ đề xuất thay đổi khi đã xác định đúng lớp, chủ sở hữu, tác động, phê duyệt và rollback; **không thay cấu hình mạng theo phỏng đoán**.













