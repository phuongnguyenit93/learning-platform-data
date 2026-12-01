# Phát hiện lỗi mạng, DNS và cân bằng tải ảnh hưởng dịch vụ

Một request thành công phụ thuộc vào nhiều thành phần hạ tầng: client phải phân giải được tên dịch vụ, thiết lập kết nối qua mạng, hoàn tất TLS, đi qua VIP hoặc load balancer và đến được backend khỏe mạnh. Một lỗi ở bất kỳ lớp nào cũng có thể biểu hiện ra ngoài bằng timeout, latency tăng hoặc HTTP 5xx. Nếu chỉ theo dõi trạng thái ứng dụng, đội vận hành có thể phát hiện tác động nhưng không biết cần điều tra DNS, đường mạng, load balancer hay backend.

Trong **DEVOPS_ALERTING_STRATEGY**, cảnh báo hạ tầng cần chỉ ra lớp đang gặp vấn đề và phạm vi dịch vụ bị ảnh hưởng. Bài này hướng dẫn xây dựng tín hiệu cho DNS, kết nối mạng và load balancing; phân biệt các loại lỗi; kết hợp telemetry từ client, resolver, network path và backend; đặt ngưỡng có thể hành động; và xây runbook để người trực xác minh, giảm thiểu và kiểm thử đường truyền.

## 1. Nhìn request theo toàn bộ đường đi

Khi người dùng gọi một API bằng hostname, request thường đi qua chuỗi thành phần sau:

~~~mermaid
flowchart LR
    A[Client or workload] --> B[Local stub resolver]
    B --> C[Recursive DNS resolver]
    C --> D[Authoritative DNS]
    A --> E[Network path]
    E --> F[VIP or Load Balancer]
    F --> G[Healthy backend pool]
    G --> H[Application and dependencies]
~~~

Các lớp có thể tạo ra triệu chứng tương tự nhưng nguyên nhân khác nhau:

| Lớp | Lỗi thường gặp | Biểu hiện phía client |
|---|---|---|
| DNS | NXDOMAIN ngoài dự kiến, SERVFAIL, timeout, record sai hoặc stale | Không tìm được IP, resolve chậm, kết nối đến endpoint cũ |
| Network | Packet loss, route lỗi, firewall drop, NAT/conntrack cạn, MTU mismatch | Connect timeout, reset, latency dao động |
| TLS | Certificate hết hạn, SNI sai, handshake lỗi, protocol/cipher không tương thích | TLS error, handshake timeout |
| Load balancer | VIP không reachable, listener lỗi, target unhealthy, phân phối lệch | 502/503/504, connection reset, request timeout |
| Backend | Process lỗi, thread pool cạn, dependency chậm, queue backlog | HTTP 5xx, response chậm, health check fail |

Cần quan sát từ nhiều điểm:

- **Client-side probe:** kiểm tra hành trình mà ứng dụng hoặc người dùng thực sự sử dụng.
- **Resolver telemetry:** cho biết DNS server nhận request, trả response code gì và mất bao lâu.
- **Network/node telemetry:** phát hiện drop, retransmission, RTT và giới hạn tài nguyên mạng.
- **Load balancer telemetry:** cho biết listener, connection, target health, queue và lỗi upstream.
- **Backend telemetry:** xác nhận ứng dụng có nhận request, xử lý và trả response hay không.

Không một nguồn telemetry riêng lẻ nào đủ để kết luận nguyên nhân. Tương quan nhiều lớp giúp tránh page sai đội.

## 2. Xây dựng tín hiệu DNS có thể chẩn đoán

DNS cần được kiểm tra ở cả kết quả phân giải và thời gian phân giải. Một hostname quan trọng có thể gặp các tình huống:

- **NOERROR:** truy vấn thành công; cần kiểm tra record có đúng IP và đúng loại record không.
- **NXDOMAIN:** tên không tồn tại. Với hostname production đang hoạt động, đây có thể là lỗi cấu hình zone, record bị xóa hoặc truy vấn sai tên. Với tên không tồn tại có chủ đích, NXDOMAIN là kết quả bình thường.
- **SERVFAIL:** resolver không thể hoàn tất truy vấn, có thể do lỗi upstream, DNSSEC validation, authoritative server hoặc cấu hình resolver.
- **REFUSED:** server từ chối truy vấn do policy hoặc ACL.
- **Timeout:** không nhận response trong thời hạn; có thể do mất gói, resolver quá tải, firewall hoặc upstream không phản hồi.
- **Response sai hoặc stale:** DNS trả lời thành công nhưng địa chỉ không còn hợp lệ, sai region hoặc trỏ đến endpoint cũ.

Không nên xem mọi NXDOMAIN là sự cố. Cần biết hostname nào được kỳ vọng tồn tại, loại truy vấn nào đang được kiểm tra và query được thực hiện từ đâu.

### Các tín hiệu DNS cần thu thập

| Tín hiệu | Điều cần quan sát |
|---|---|
| Query rate | Lưu lượng truy vấn tăng/giảm bất thường |
| Response code | Tỷ lệ NOERROR, NXDOMAIN, SERVFAIL, REFUSED |
| Lookup latency | p50/p95/p99 thời gian resolver trả lời |
| Timeout rate | Tỷ lệ truy vấn không có response |
| Upstream health | Khả năng recursive resolver liên lạc authoritative/upstream |
| Cache behavior | Cache hit/miss, TTL và negative caching |
| Record correctness | Hostname trả về địa chỉ mong đợi theo môi trường/region |
| Probe success | Kết quả resolve từ nhiều client hoặc vantage point |

Với CoreDNS, các metric thường gặp gồm **coredns_dns_requests_total**, **coredns_dns_responses_total** và histogram **coredns_dns_request_duration_seconds_bucket**. Tên metric, label và khả năng có mặt tùy phiên bản/plugin/cấu hình; cần xác nhận từ endpoint metrics thực tế trước khi dùng trong rule.

Ví dụ tỷ lệ response lỗi DNS trong 5 phút:

~~~promql
sum by (instance) (
  rate(coredns_dns_responses_total{
    rcode=~"SERVFAIL|REFUSED|FORMERR"
  }[5m])
)
/
sum by (instance) (
  rate(coredns_dns_requests_total[5m])
)
~~~

Tỷ lệ này phản ánh response lỗi tại resolver. Không đưa NXDOMAIN vào nhóm lỗi chung nếu chưa lọc theo hostname hoặc workload vì nhiều truy vấn NXDOMAIN có thể hợp lệ. Nếu cần theo dõi một hostname quan trọng, dùng synthetic DNS probe riêng thay vì thêm query name có cardinality cao vào mọi metric.

Ví dụ p95 thời gian xử lý DNS từ histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, instance) (
    rate(coredns_dns_request_duration_seconds_bucket[5m])
  )
)
~~~

Đơn vị của kết quả phụ thuộc đơn vị histogram được exporter công bố. Xác nhận đơn vị và bucket trước khi đặt ngưỡng.

## 3. Kiểm tra DNS từ góc nhìn client

Resolver có thể khỏe nhưng workload vẫn không resolve được do cấu hình search domain, ndots, local stub, NetworkPolicy hoặc DNS cache ở runtime. Ngược lại, một probe chạy trên node có thể thành công trong khi pod hoặc client ở region khác bị lỗi.

Nên đặt probe ở các vị trí đại diện:

- Bên trong từng cluster hoặc network segment quan trọng.
- Trong cùng namespace hoặc runtime context với workload cần bảo vệ.
- Từ một điểm bên ngoài để kiểm tra public DNS và public endpoint.
- Từ mỗi region nếu dịch vụ có active-active hoặc failover theo vùng.

Với Prometheus Blackbox Exporter, DNS module có thể kiểm tra phân giải hostname và xuất các tín hiệu như **probe_success**, **probe_duration_seconds** và **probe_dns_lookup_time_seconds** tùy phiên bản/module. Một probe thành công chỉ chứng minh truy vấn cụ thể từ vantage point đó thành công tại thời điểm kiểm tra.

Ví dụ alert khi DNS probe thất bại liên tục:

~~~yaml
groups:
  - name: infrastructure-dns-alerts
    rules:
      - alert: CriticalServiceDnsProbeFailed
        expr: probe_success{job="critical-dns-probe"} == 0
        for: 2m
        labels:
          severity: page
          team: platform-network
        annotations:
          summary: "Không phân giải được hostname dịch vụ quan trọng"
          description: "Kiểm tra resolver, DNS response code và vantage point của probe."
          runbook_url: "https://runbooks.example/network/dns"
~~~

Nếu chỉ một probe thất bại, cần xác định phạm vi trước khi page. Có thể yêu cầu nhiều vantage point cùng thất bại, hoặc kết hợp với tỷ lệ lỗi từ client thật. Với một hostname thiết yếu, một probe duy nhất có thể đủ để tạo cảnh báo ticket hoặc page theo chính sách dịch vụ; quyết định phải dựa trên tác động và độ tin cậy của probe.

### TTL và negative caching

TTL quyết định thời gian resolver có thể giữ record trong cache. Khi đổi IP hoặc failover, client vẫn có thể sử dụng địa chỉ cũ cho đến khi cache hết TTL. Negative caching có thể giữ kết quả NXDOMAIN trong một khoảng thời gian, khiến record vừa được tạo vẫn chưa được một số client nhìn thấy.

Khi điều tra sự cố sau thay đổi DNS, kiểm tra:

- TTL của record trước và sau thay đổi.
- Negative TTL của zone/SOA theo cấu hình.
- Cache ở recursive resolver, node-local cache và runtime.
- Sự khác biệt câu trả lời giữa resolver nội bộ và public resolver.
- Thời điểm record được cập nhật so với thời điểm client bắt đầu resolve lại.

Không giả định việc cập nhật authoritative DNS có hiệu lực tức thì ở mọi client. Runbook cần tính đến thời gian cache và cách kiểm tra câu trả lời từ đúng resolver mà workload đang sử dụng.

## 4. Phát hiện lỗi kết nối TCP và TLS

Nếu DNS trả về địa chỉ đúng nhưng client không kết nối được, cần phân biệt lỗi TCP với lỗi TLS và lỗi HTTP.

Một phép kiểm tra kết nối thường có các giai đoạn:

1. Resolve hostname thành IP.
2. Thiết lập TCP connection tới địa chỉ và port.
3. Thực hiện TLS handshake nếu dùng HTTPS.
4. Gửi HTTP request.
5. Nhận response và đo thời gian xử lý.

Các metric HTTP probe của Blackbox Exporter có thể chia thời gian theo phase như resolve, connect, tls, processing và transfer. Tên/label cụ thể cần xác nhận với phiên bản đang triển khai.

| Giai đoạn | Tín hiệu | Nguyên nhân cần xem |
|---|---|---|
| Resolve | DNS lookup time, probe success | Resolver, record, cache, upstream |
| Connect | TCP connect time, timeout, reset | Route, firewall, security group, listener, SYN backlog |
| TLS | TLS handshake duration, certificate validity, handshake error | Certificate, SNI, protocol, cipher, trust chain |
| Processing | Time to first byte, response latency | Load balancer, backend, dependency |
| Transfer | Response transfer time, bytes, reset | Network throughput, connection close, payload lớn |

Nếu probe DNS thành công nhưng TCP connect thất bại, không nên mở incident DNS. Nếu TCP connect thành công nhưng TLS handshake thất bại, hãy kiểm tra certificate, SNI và cấu hình listener. Nếu TLS hoàn tất nhưng HTTP trả 502/503/504, cần đi sâu vào load balancer và backend.

Một alert tổng hợp có thể theo dõi probe không thành công:

~~~promql
probe_success{job="critical-service-https"} == 0
~~~

Không nên chỉ dùng biểu thức này để xác định root cause. Cần hiển thị phase timings và kết quả probe chi tiết trong dashboard hoặc runbook.

## 5. Theo dõi packet loss, retransmission và độ trễ mạng

Lỗi mạng có thể không làm kết nối thất bại hoàn toàn. Packet loss và retransmission thường làm latency tăng, throughput giảm và timeout xuất hiện rải rác.

Các tín hiệu quan trọng:

- **RTT/latency:** thời gian round-trip giữa các điểm kiểm tra.
- **Packet loss:** tỷ lệ gói không đến được đích hoặc không nhận được phản hồi.
- **TCP retransmission:** số segment phải gửi lại.
- **Connection reset:** kết nối bị đóng bất thường.
- **Interface drops/errors:** gói bị drop hoặc lỗi tại NIC/interface.
- **Route changes:** thay đổi next hop, BGP path hoặc route table.
- **MTU/fragmentation:** gói lớn không truyền được do path MTU hoặc ICMP bị chặn.
- **NAT/conntrack pressure:** bảng kết nối hoặc cổng nguồn cạn.
- **Firewall/ACL drops:** policy chặn traffic hoặc health check.

Node Exporter trên Linux thường cung cấp các metric như **node_network_receive_drop_total**, **node_network_transmit_drop_total**, **node_netstat_Tcp_RetransSegs** và **node_netstat_Tcp_OutSegs** nếu collector tương ứng được bật. Xác nhận collector và metric thực tế trước khi sử dụng.

Ví dụ tỷ lệ TCP retransmission gần đúng:

~~~promql
sum by (instance) (
  rate(node_netstat_Tcp_RetransSegs[5m])
)
/
clamp_min(
  sum by (instance) (
    rate(node_netstat_Tcp_OutSegs[5m])
  ),
  1
)
~~~

Đây là chỉ báo ở mức host, không phải phép đo packet loss chính xác cho một dịch vụ hoặc một đường đi cụ thể. Nó có thể bị ảnh hưởng bởi traffic mix và hành vi retransmission. Cần kết hợp với probe giữa các điểm, interface drops và client latency.

Ví dụ theo dõi interface drops:

~~~promql
sum by (instance, device) (
  rate(node_network_receive_drop_total[5m])
  +
  rate(node_network_transmit_drop_total[5m])
)
~~~

Giá trị tăng có thể chỉ ra vấn đề ở interface nhưng chưa đủ để kết luận người dùng bị ảnh hưởng. Kiểm tra traffic, error counters, NIC saturation và các probe của dịch vụ trên cùng node.

### Phân biệt lỗi một node và lỗi toàn đường mạng

Nếu nhiều workload trên cùng node đều tăng retransmission, drop hoặc timeout, nghi ngờ node, NIC, kernel hoặc network path của node. Nếu chỉ một service gặp lỗi trong khi các workload khác bình thường, kiểm tra policy, port, destination, security group hoặc backend cụ thể.

Nếu nhiều node trong một region cùng thất bại nhưng region khác bình thường, kiểm tra route, firewall, NAT gateway, peering hoặc network fabric của vùng đó. Nếu chỉ một client network gặp vấn đề, xem DNS resolver, proxy hoặc ISP path từ phía client.

## 6. Phát hiện cạn tài nguyên mạng

Một số lỗi không xuất phát từ route hay packet loss mà do tài nguyên kết nối đã đạt giới hạn:

- Conntrack table gần đầy, khiến kết nối mới bị drop.
- NAT gateway hết port hoặc có tỷ lệ allocation failure tăng.
- Ephemeral port ở client bị cạn do quá nhiều kết nối ngắn hoặc TIME_WAIT.
- SYN backlog hoặc accept queue đầy.
- File descriptor hoặc socket limit chạm ngưỡng.
- Connection pool ở proxy/load balancer cạn.
- TLS handshake CPU cao hoặc số kết nối mới tăng đột biến.

Các tín hiệu cần theo dõi gồm current entries so với limit, allocation errors, connection states, active/idle connections, accept queue overflow, socket errors và connection creation rate. Tên metric phụ thuộc kernel, exporter, cloud provider hoặc thiết bị mạng; chuẩn hóa thành dashboard theo dịch vụ và node.

Không page chỉ vì số connection cao. Cần xác định tỷ lệ sử dụng so với giới hạn, tốc độ tăng, lỗi cấp phát và tác động đến request mới. Một bảng conntrack ở 90% nhưng ổn định có thể là ticket; nếu đang tăng nhanh và kết nối mới thất bại, cần page.

## 7. Quan sát load balancer và target pool

Load balancer là điểm nối giữa client và backend. Cần theo dõi cả listener/front-end lẫn target/backend pool.

Các tín hiệu nên có:

| Tín hiệu | Ý nghĩa |
|---|---|
| Healthy target count | Số backend đủ điều kiện nhận traffic |
| Unhealthy target count | Backend bị loại khỏi pool hoặc health check fail |
| Request rate | Lưu lượng vào listener |
| 4xx/5xx response rate | Tỷ lệ response lỗi; phân biệt lỗi do client, LB hay backend |
| Target response time | Thời gian backend xử lý |
| LB processing/queue time | Thời gian xử lý tại LB hoặc chờ kết nối |
| Active/new connections | Tải kết nối và tốc độ tạo connection |
| Connection errors/resets | Lỗi thiết lập hoặc duy trì kết nối upstream |
| TLS handshake errors | Lỗi TLS ở listener hoặc target side |
| Backend distribution | Mức phân phối request giữa các target |
| Health check latency/failure | Khả năng LB kiểm tra backend |

Metric cụ thể thay đổi theo NGINX, Envoy, HAProxy, cloud load balancer hoặc appliance. Nên chuẩn hóa các khái niệm trên thành dashboard/recording rule nội bộ và giữ metric gốc để điều tra.

### Health check cần phản ánh khả năng phục vụ

Một health check chỉ kiểm tra process đang chạy có thể trả success dù backend không thể xử lý request thật. Ngược lại, health check quá sâu, phụ thuộc mọi downstream có thể đánh dấu toàn bộ backend unhealthy khi một dependency phụ gặp lỗi.

Nên phân biệt:

- **Liveness:** process có còn hoạt động và cần được restart không?
- **Readiness:** instance có sẵn sàng nhận traffic không?
- **Dependency health:** database, cache hoặc upstream có khỏe không?
- **Synthetic user journey:** hành trình thực tế qua DNS, LB và backend có thành công không?

Health check cần nhanh, ổn định, có timeout hợp lý và kiểm tra đúng khả năng phục vụ mà LB cần quyết định. Không để một dependency không thiết yếu làm toàn bộ target pool bị loại bỏ.

## 8. Phân biệt lỗi load balancer với lỗi backend

Một HTTP 5xx không tự động có nghĩa load balancer bị lỗi. Cần xem nguồn response và các metric liên quan.

| Triệu chứng | Khả năng ở LB | Khả năng ở backend |
|---|---|---|
| 502 tăng | Không kết nối được upstream, response upstream không hợp lệ, reset | Process đóng connection, crash hoặc protocol mismatch |
| 503 tăng | Không còn healthy target, listener/pool không có capacity | Tất cả backend từ chối hoặc không sẵn sàng |
| 504 tăng | LB timeout khi chờ upstream | Backend hoặc dependency xử lý quá chậm |
| Connection reset | LB đóng connection, idle timeout hoặc config mismatch | Backend reset socket hoặc restart |
| Latency tăng nhưng 5xx thấp | Queue/connection saturation ở LB | CPU, thread pool, database hoặc dependency chậm |
| Chỉ một target lỗi | Health check hoặc route tới target đó | Instance lỗi, cấu hình lệch hoặc resource exhaustion |

Đối chiếu access log của LB, target health, upstream connect time, response time và application logs theo cùng request ID hoặc trace ID. Không đưa request ID vào alert labels; dùng nó trong log/trace để truy nguyên từng request.

Nếu LB báo 503 và healthy target count bằng 0, ưu tiên kiểm tra health check, listener, target registration và khả năng kết nối từ LB đến backend. Nếu target vẫn healthy nhưng application 5xx tăng, điều tra ứng dụng và dependency.

## 9. Phát hiện phân phối traffic lệch giữa các backend

Một pool có nhiều target healthy nhưng một vài target nhận phần lớn traffic có thể tạo hot spot. Nguyên nhân có thể là thuật toán load balancing, sticky session, connection reuse, weight sai, target mới chưa nhận traffic hoặc health check không đồng nhất.

Nên so sánh theo target:

- Request rate hoặc active connections.
- Response latency và 5xx rate.
- CPU/memory và queue depth.
- Health check status và thời điểm đăng ký target.
- Session persistence/stickiness.
- Weight hoặc priority của target.

Một chỉ số đơn giản là so sánh request rate cao nhất với median hoặc tổng request rate giữa các target. Không dùng ngưỡng tuyệt đối chung cho mọi pool vì traffic và thuật toán phân phối khác nhau. Xem phân phối cùng latency, saturation và tỷ lệ lỗi để tránh cảnh báo khi chênh lệch là hành vi có chủ đích.

Nếu một target nóng trong khi các target khác nhàn rỗi, kiểm tra sticky session, connection draining, weight và thuật toán cân bằng tải. Nếu tất cả target cùng nóng, vấn đề có thể là capacity toàn pool hoặc traffic tăng.

## 10. Kết hợp synthetic probe và telemetry traffic thật

Synthetic probe kiểm tra một hành trình có kiểm soát từ một vantage point. Real user monitoring hoặc telemetry từ ứng dụng phản ánh request thực tế. Cả hai có ưu và nhược điểm:

| Nguồn | Ưu điểm | Giới hạn |
|---|---|---|
| Synthetic DNS/TCP/HTTP probe | Chủ động kiểm tra ngay cả khi không có traffic | Chỉ đại diện cho điểm chạy probe và kịch bản đã định |
| Client-side telemetry | Thể hiện trải nghiệm thực từ workload/người dùng | Có thể thiếu dữ liệu khi client không gửi telemetry |
| Resolver metrics | Phân biệt response code, latency và resolver saturation | Không cho biết toàn bộ hành trình sau DNS |
| Network/node metrics | Phát hiện lỗi interface, retransmission, resource pressure | Có thể không chỉ ra request cụ thể bị ảnh hưởng |
| Load balancer metrics | Thấy target health, connection và lỗi upstream | Phụ thuộc metric/label của sản phẩm |
| Application metrics | Thấy request được xử lý, status code và latency | Có thể không quan sát được request chưa tới app |

Nên chạy probe qua đúng hostname, port, TLS SNI và đường đi mà client thật sử dụng. Probe nội bộ tới IP backend không thể thay thế probe qua public hostname và load balancer. Ngược lại, probe public không đủ để xác định lỗi ở một cluster nội bộ.

Khi probe thất bại nhưng traffic thật vẫn tốt, kiểm tra probe location, firewall, DNS view, credential hoặc cấu hình probe. Khi traffic thật lỗi nhưng probe thành công, có thể vấn đề chỉ ảnh hưởng một nhóm client, route hoặc vùng mạng.

## 11. Tương quan tín hiệu để xác định lớp lỗi

Một dashboard điều tra nên đặt các tín hiệu trên cùng timeline và cùng chiều phân đoạn:

- Service, environment, region và cluster.
- DNS response code, lookup latency và probe result.
- TCP connect time, retransmission, packet drops và RTT.
- TLS handshake result và certificate status.
- LB healthy/unhealthy targets, 5xx, queue, active connections và upstream latency.
- Backend request rate, error ratio, latency và saturation.
- Deployment, DNS change, route/firewall change và LB configuration change.

Bảng suy luận nhanh:

| DNS probe | TCP connect | TLS | LB/backend | Hướng điều tra |
|---|---|---|---|---|
| Fail | Chưa thực hiện | Chưa thực hiện | Chưa có request | DNS, resolver, record, cache |
| Pass | Fail | Chưa thực hiện | Không thấy request ở LB | Route, firewall, NAT, listener/VIP |
| Pass | Pass | Fail | TLS error ở listener/client | Certificate, SNI, protocol, trust |
| Pass | Pass | Pass | LB không có healthy target | Target registration, health check, backend reachability |
| Pass | Pass | Pass | LB nhận request, upstream timeout | Backend, dependency, pool saturation |
| Pass | Pass | Pass | LB và backend tốt, client vẫn lỗi | Client-specific path, proxy, DNS view hoặc region |

Bảng này giúp định hướng ban đầu, không thay thế việc kiểm tra log và bằng chứng. Một sự cố có thể đồng thời ảnh hưởng nhiều lớp, ví dụ route lỗi khiến health check fail rồi LB loại toàn bộ target.

## 12. Thiết kế alert theo tác động và phạm vi

Alert hạ tầng nên chỉ rõ:

- Lớp nào có vấn đề: DNS, network, TLS, load balancer hay backend.
- Dịch vụ, environment, region hoặc cluster nào bị ảnh hưởng.
- Tín hiệu nào vượt ngưỡng và kéo dài bao lâu.
- Có bao nhiêu vantage point hoặc target bị ảnh hưởng.
- Có traffic thật bị tác động hay chỉ probe thất bại.
- Owner nào cần tiếp nhận và runbook nào hướng dẫn xử lý.

Ví dụ alert cho tỷ lệ SERVFAIL cao ở CoreDNS:

~~~yaml
groups:
  - name: dns-alerts
    rules:
      - alert: CoreDnsServfailRatioHigh
        expr: |
          (
            (
              sum by (instance) (
                rate(coredns_dns_responses_total{rcode="SERVFAIL"}[5m])
              )
              /
              sum by (instance) (
                rate(coredns_dns_requests_total[5m])
              )
            ) > 0.05
          )
          and on (instance)
          (
            sum by (instance) (
              increase(coredns_dns_requests_total[5m])
            ) > 100
          )
        for: 5m
        labels:
          severity: ticket
          team: platform-network
        annotations:
          summary: "Tỷ lệ DNS SERVFAIL cao trên resolver"
          description: "Kiểm tra upstream resolver, authoritative DNS và DNSSEC."
          runbook_url: "https://runbooks.example/network/dns"
~~~

Ngưỡng 5% và tối thiểu 100 truy vấn trong 5 phút chỉ là ví dụ. Điều kiện volume tránh kết luận từ mẫu quá nhỏ; tử số và mẫu số dùng cùng cửa sổ và cùng tập instance. Cần điều chỉnh ngưỡng theo lưu lượng nền và phạm vi client bị ảnh hưởng. Với hostname thiết yếu không resolve được từ nhiều cluster hoặc region, có thể dùng page theo SLO và tác động người dùng.

Ví dụ alert khi không còn backend healthy:

~~~yaml
groups:
  - name: load-balancer-alerts
    rules:
      - alert: LoadBalancerNoHealthyTargets
        expr: lb_healthy_targets{service="checkout", environment="production"} == 0
        for: 1m
        labels:
          severity: page
          team: commerce-platform
        annotations:
          summary: "Load balancer không còn backend khỏe cho checkout"
          description: "Kiểm tra target registration, health check và kết nối LB tới backend."
          runbook_url: "https://runbooks.example/network/load-balancer"
~~~

Metric lb_healthy_targets là tên chuẩn hóa minh họa, không phải metric mặc định của mọi load balancer. Thay bằng metric thực tế và xác nhận label, đơn vị, semantics trước khi triển khai.

Không page chỉ vì một target unhealthy nếu pool còn đủ capacity và SLI ổn định. Ngược lại, khi toàn pool không có target healthy hoặc request thật bị 503/504 diện rộng, cần page ngay theo chính sách.

## 13. Tránh cảnh báo nhiễu từ probe và telemetry thiếu

Probe có thể thất bại vì chính môi trường chạy probe, DNS view khác, firewall chặn nguồn probe hoặc endpoint yêu cầu authentication. Cần phân biệt probe failure với user impact.

Các biện pháp:

- Có nhiều vantage point phù hợp với các network path quan trọng.
- Xác nhận probe dùng cùng hostname, SNI, port và protocol như client.
- Dùng timeout phù hợp với SLO, không quá ngắn đến mức tạo false positive.
- Theo dõi scrape success và probe freshness riêng.
- Dùng request volume tối thiểu cho các tỷ lệ.
- Phân biệt no data với giá trị 0.
- Không dùng một probe duy nhất để kết luận toàn bộ dịch vụ down nếu chưa có policy rõ.
- Kiểm tra thay đổi cấu hình probe, credential và firewall.

Nếu probe không có dữ liệu, không được diễn giải là probe thành công. Tạo alert riêng cho telemetry missing hoặc scrape failure nếu probe là một phần quan trọng của phát hiện sự cố.

## 14. Runbook điều tra DNS

Khi nhận alert DNS, người trực có thể đi theo trình tự:

1. Xác định hostname, record type, resolver, client vantage point và thời điểm bắt đầu.
2. Kiểm tra probe success và DNS response code: NXDOMAIN, SERVFAIL, REFUSED hay timeout.
3. Truy vấn hostname từ đúng resolver mà workload sử dụng; so sánh với resolver khác nếu phù hợp.
4. Kiểm tra authoritative record, zone, delegation, DNSSEC và TTL.
5. Kiểm tra CoreDNS/recursive resolver logs, upstream health, CPU, memory và request rate.
6. Kiểm tra node-local cache, negative cache và search domain trong workload.
7. Xác định thay đổi gần đây: record, zone, resolver config, NetworkPolicy hoặc deployment.
8. Nếu có record sai, thực hiện rollback hoặc sửa DNS theo quy trình phê duyệt.
9. Xác minh lại từ nhiều vantage point và chờ cache hết hạn theo TTL.
10. Theo dõi request thật và SLI sau khi khôi phục.

Không xóa cache diện rộng khi chưa hiểu tác động; việc đó có thể làm tăng truy vấn đột ngột và gây quá tải resolver.

## 15. Runbook điều tra network path và load balancer

Khi DNS đã đúng nhưng request vẫn thất bại:

1. Kiểm tra TCP connect tới VIP/port từ client hoặc probe cùng network segment.
2. So sánh RTT, packet loss, retransmission và interface drops trên các node liên quan.
3. Kiểm tra route table, next hop, firewall/ACL, security group, NAT và conntrack.
4. Kiểm tra MTU/path MTU nếu chỉ payload lớn hoặc một số luồng bị treo.
5. Kiểm tra TLS certificate, SNI, handshake và listener configuration.
6. Xem LB access log, connection errors, active connections, queue và healthy target count.
7. Kiểm tra health check path, timeout, expected status và target registration.
8. So sánh response code do LB tạo với response từ backend.
9. Kiểm tra backend saturation, application logs, dependency latency và connection pool.
10. Đối chiếu deployment hoặc thay đổi route/LB/firewall gần thời điểm bắt đầu.
11. Thực hiện rollback hoặc failover theo runbook được phê duyệt.
12. Xác minh bằng probe và traffic thật từ các vantage point bị ảnh hưởng.

Nếu cần cô lập lỗi, thay đổi từng yếu tố một và ghi nhận kết quả. Không thay đồng thời DNS, firewall và LB policy vì sẽ khó xác định thay đổi nào đã khôi phục dịch vụ.

## 16. Kiểm thử đường truyền và tình huống lỗi

Một chiến lược cảnh báo hạ tầng cần được diễn tập, không chỉ kiểm tra bằng cách nhìn dashboard.

| Kịch bản | Kết quả mong đợi | Điều cần xác minh |
|---|---|---|
| Hostname quan trọng trả SERVFAIL | DNS alert firing theo ngưỡng và volume | Resolver, upstream và receiver |
| Hostname không tồn tại có chủ đích trả NXDOMAIN | Không page nhầm | Policy phân biệt expected NXDOMAIN |
| DNS record đổi nhưng cache còn TTL cũ | Có thể quan sát câu trả lời khác nhau trong thời gian cache | TTL và cache behavior |
| DNS probe fail ở một vantage point | Chỉ cảnh báo phạm vi tương ứng theo policy | Không kết luận toàn hệ thống down |
| DNS pass nhưng TCP connect timeout | Alert network/connectivity | DNS không bị gán nhầm owner |
| TCP pass nhưng TLS handshake fail | Cảnh báo TLS/certificate | SNI, chain, expiry và listener |
| LB không còn healthy target | Page owner dịch vụ | Target health và health check |
| Một target unhealthy nhưng pool đủ capacity | Ticket hoặc cảnh báo theo dõi | Không page không cần thiết |
| LB trả 504, backend response time tăng | Alert upstream/backend latency | Log LB và application trace tương quan |
| Interface drops/retransmission tăng trên một node | Cảnh báo phạm vi node/network | Có traffic thật bị ảnh hưởng không |
| Conntrack/NAT gần cạn và connect errors tăng | Page nếu request mới thất bại | Utilization, allocation errors, fallback |
| Probe scrape bị mất | Telemetry missing alert riêng | Không hiểu no data là healthy |
| Route hoặc LB config rollback | Probe và traffic phục hồi | Thời gian khôi phục và SLI |

Có thể dùng staging, test endpoint hoặc fault injection có kiểm soát. Không gây packet loss, DNS outage hoặc loại toàn bộ target khỏi production chỉ để thử alert nếu chưa có phê duyệt và phạm vi diễn tập rõ ràng.

## 17. Dashboard và thông tin cần có trong notification

Dashboard hạ tầng nên cho phép người trực đi từ triệu chứng đến lớp nghi ngờ mà không phải tự tìm từng panel.

Một bố cục hữu ích:

- **Service impact:** request rate, error ratio, latency, SLO burn.
- **DNS:** query rate, response code, lookup latency, probe result theo resolver/vantage point.
- **Network:** RTT, loss, retransmission, interface drops, connection failures.
- **TLS:** handshake errors, certificate expiry, negotiated protocol.
- **Load balancer:** listener health, healthy targets, 4xx/5xx, active connections, queue và upstream latency.
- **Backend:** target-level request rate, latency, error, CPU, memory và connection pool.
- **Change timeline:** deployment, DNS record, route, firewall và LB config changes.

Notification nên gồm alert name, service, environment, region, severity, triệu chứng chính, thời gian bắt đầu, phạm vi probe/target và liên kết dashboard/runbook. Đừng đưa toàn bộ log hoặc hàng trăm target vào nội dung page; giữ thông báo ngắn và dẫn tới nơi có chi tiết.

## 18. Checklist trước khi đưa cảnh báo hạ tầng vào vận hành

- [ ] Đã mô tả đường request từ client qua DNS, network, TLS, load balancer tới backend.
- [ ] Có probe DNS từ các vantage point quan trọng.
- [ ] Phân biệt NOERROR, NXDOMAIN, SERVFAIL, REFUSED và timeout.
- [ ] Theo dõi DNS latency, TTL/cache và upstream resolver health.
- [ ] Có tín hiệu TCP connect, TLS handshake và HTTP phase timings.
- [ ] Theo dõi packet loss, RTT, retransmission và interface drops.
- [ ] Kiểm tra NAT/conntrack, ephemeral port và connection saturation.
- [ ] Có metric healthy/unhealthy targets, LB 5xx, upstream latency và connection errors.
- [ ] Health check phản ánh readiness phù hợp, không phụ thuộc quá sâu vào dependency không thiết yếu.
- [ ] Tương quan probe với traffic thật và backend telemetry.
- [ ] Alert có ngưỡng, volume guard, owner, severity và runbook.
- [ ] No data và scrape failure được xử lý riêng với giá trị 0.
- [ ] Grouping/inhibition không che các lỗi độc lập hoặc gộp sai phạm vi.
- [ ] Đã thử các kịch bản DNS, TCP, TLS, network path, LB target và backend.
- [ ] Có dashboard và change timeline để người trực khoanh vùng nhanh.

Phát hiện lỗi mạng, DNS và cân bằng tải hiệu quả đòi hỏi nhìn xuyên suốt đường request. Khi phân biệt được lỗi resolve, connect, TLS, listener, target health và backend processing; kết hợp probe với telemetry thực; và gắn alert với đúng owner cùng runbook, đội vận hành có thể khoanh vùng nhanh hơn, giảm page sai đội và bảo vệ SLO của dịch vụ.
