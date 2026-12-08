# Chọn biện pháp giảm ảnh hưởng dựa trên đoạn đường đã khoanh vùng

## Mục tiêu bài học

Bài thuộc chương **Khắc phục và xác minh** của mô-đun **NETWORK_TROUBLESHOOTING**. Mô-đun hướng dẫn chẩn đoán lỗi mạng từ xác định triệu chứng và phạm vi ảnh hưởng đến kiểm tra DNS, IP, định tuyến, TCP, TLS và HTTP; thực hành dùng công cụ đo đạc, log và phân tích gói để **khoanh vùng nguyên nhân thay vì thay đổi cấu hình theo phỏng đoán**.

Sau khi xác định được **đoạn đường (hop/segment/layer) đang làm request thất bại**, câu hỏi tiếp theo không đơn giản là “sửa cấu hình nào?”. Trong incident production, cần chọn biện pháp **giảm tác động trước mắt (mitigation)** đủ hẹp, có bằng chứng, được phê duyệt, có thể đảo ngược; sau đó xác minh và lập kế hoạch sửa **nguyên nhân gốc (remediation)**. Một hành động làm dashboard xanh nhưng bỏ qua TLS validation, mở firewall toàn Internet hoặc nhân đôi giao dịch POST không phải là khắc phục an toàn.

**Kết quả cần đạt:** người học có thể

- Diễn đạt một sự cố bằng **flow cụ thể, phạm vi ảnh hưởng, tầng lỗi, thời điểm, nguồn bằng chứng, mức chắc chắn** thay vì “mạng chập chờn”.
- Phân biệt **mitigation, containment, workaround, rollback, failover, remediation, recovery và validation**; chọn thứ tự phù hợp ưu tiên an toàn, tính khả dụng và tính đúng đắn.
- Xây bản đồ các chặng DNS → IP/ARP/ND → route → firewall/NAT → TCP → TLS → HTTP/gRPC → backend/dependency và chỉ ra **biện pháp nào thực sự ảnh hưởng chặng đã xác định**.
- So sánh các lựa chọn giảm thiểu theo **tốc độ, điều kiện tiền đề, blast radius, rủi ro an ninh, data consistency, khả năng hoàn tác và chất lượng kiểm chứng**.
- Chọn hành động có kiểm soát cho DNS sai/cache cũ, route bất đối xứng, MTU/PMTUD, SG/NACL, conntrack/SNAT cạn, LB target unhealthy, TCP idle timeout, TLS cert/SNI, HTTP 502/503/504, retry storms và sự cố theo AZ/region.
- Hiểu khi nào **không nên thay cấu hình** dù đã thấy một packet/lỗi; cần kiểm thêm capture point, clock skew, NAT tuple, response source và control/data planes.
- Thiết kế **canary/ramp/rollback**, quan sát metrics/logs/trace/PCAP đúng flow, giám sát bảo mật và ảnh hưởng tới khách hàng.
- Đánh giá mức thành công bằng **client-observed success, latency, correctness, saturation và negative security tests**, không chỉ `ping`, Pod Ready hoặc health endpoint 200.
- Áp dụng runbook 16 bước, ma trận quyết định, tình huống có phản chứng, bài thực hành tính capacity và bài tập có đáp án.

> **Nguyên tắc:** Chỉ đổi thứ đã có bằng chứng liên quan trực tiếp đến đoạn lỗi; ưu tiên **thu hẹp phạm vi, giảm hại, bảo toàn an ninh và hoàn tác được**. Tách rõ “đã khôi phục phục vụ” khỏi “đã loại bỏ nguyên nhân”.

## 1. Tình huống mở đầu: cùng HTTP 504 nhưng có ba hướng xử lý khác nhau

Ứng dụng `checkout.example.test` báo 504 sau khi một nhóm người dùng ở khu vực A gặp timeout. Dashboard tổng thể cho thấy máy chủ API vẫn Ready và CPU bình thường. Ba dữ kiện điều tra bổ sung:

- Client từ khu vực A kết nối frontend HTTPS thành công, gateway chọn `checkout-v2`, rồi upstream connect timeout đến một backend IP thuộc zone B.
- Client từ khu vực C đi cùng hostname nhưng route sang target group `checkout-v1`, nhận HTTP 200.
- Tại zone B, flow logs ghi những kết nối gateway→backend TCP/8080 bị chặn theo network policy mới; app `checkout-v2` không ghi request ID tương ứng.

**Hành động dễ sai:** tăng HTTP client timeout lên 60 giây, flush DNS toàn cụm hoặc restart toàn bộ gateway. Ba hành động này **không sửa lý do SYN không đến backend** và có thể tăng số connections giữ chỗ, che triệu chứng, làm gián đoạn nhóm người dùng đang tốt.

**Lựa chọn có cơ sở hơn, sau khi xác nhận bằng chứng:** giảm weight của target group lỗi hoặc rút riêng các targets bị ảnh hưởng nếu nhóm còn lại đủ capacity, đồng thời yêu cầu security/network owner rà policy chặn chính xác **gateway source → backend IP:8080**, đề xuất một thay đổi allow hẹp qua phê duyệt. Sau đó xác minh client path, target health, 5xx, latency, traffic distribution, security denials và rollback.

Nếu chỉ có đúng bằng chứng “gateway trả 504” mà không có flow logs/target mapping, không thể biết phải xử lý bằng DNS, routing, TLS hay tăng backend capacity.

## 2. Bản đồ đường đi quyết định phạm vi biện pháp

```mermaid
flowchart LR
  U["Người dùng / ứng dụng"] --> D["Resolver / DNS"]
  D --> F["Frontend LB / edge"]
  F --> N["IP, routing, ACL, NAT"]
  N --> T["TCP / UDP transport"]
  T --> S["TLS / mTLS"]
  S --> H["HTTP/2, gRPC / proxy rules"]
  H --> B["Backend / dependencies"]
  M["Metrics / logs / PCAP / tracing"] -. "chứng cứ từng chặng" .-> N
  M -. "chứng cứ từng chặng" .-> S
  M -. "chứng cứ từng chặng" .-> H
```

Sơ đồ chỉ là mô hình tư duy. Thực tế DNS, edge CDN/WAF, L4 LB, L7 reverse proxy, service mesh sidecar, NAT gateway, nhiều VPC/VNet, Kubernetes CNI và database có thể bổ sung các nhánh và **hai kết nối khác nhau** (frontend/upstream). HTTP/3/QUIC đi trên UDP, không phải mọi request đều có TCP.

### 2.1. Năm câu hỏi trước khi đề xuất thay đổi

1. **Request nào lỗi?** Host, path/route, protocol, source client/network, request ID/trace ID, time window và tần suất.
2. **Lỗi ở đâu?** Đã xác định bằng nguồn nào: DNS result, SYN/SYN-ACK, TLS alert, proxy upstream flags, backend logs?
3. **Ai bị ảnh hưởng?** Một client, một target, một subnet, node, availability zone, region, IPv4/IPv6 family hay toàn dịch vụ?
4. **Có thể đổi gì một cách hẹp?** Chỉ một listener/rule/target/policy entry, một zone, một deployment revision hay phải thay global routing?
5. **Làm sao biết thành công và hoàn tác?** Pre/post baselines, positive/negative tests, telemetry, giới hạn thời gian và rollback trigger.

### 2.2. Không nhầm “biết hop” với “biết root cause”

```text
Observed  : SYN từ gateway đến backend bị drop trong subnet X.
Inferred  : Network policy hoặc firewall trong hop X gây drop.
Unknown   : Rule cụ thể nào và thay đổi gần nhất có liên quan?
Mitigation candidate: tránh backend/subnet X nếu còn healthy capacity.
Root-cause change:   security owner sửa đúng policy, sau khi xác minh.
```

Đã khoanh vùng “subnet X” không đồng nghĩa được phép tắt firewall subnet đó. Nếu tất cả backends ở X là **database primary**, chuyển traffic sang zone khác có thể làm mất khả năng ghi hay consistency; cần biết dependency và failure mode.

## 3. Mitigation, remediation và recovery khác nhau

| Khái niệm | Câu hỏi | Ví dụ | Điều cần xác minh |
|---|---|---|---|
| **Containment** | Làm thế nào ngăn lỗi lan rộng? | Cô lập một canary, chặn retry storm có kiểm soát | Nhóm đang khỏe không bị ảnh hưởng |
| **Mitigation** | Giảm tác động hiện tại nhanh và an toàn? | Giảm traffic tới backend unhealthy, chuyển sang pool đã xác minh | Khách hàng thành công hơn, capacity đủ |
| **Workaround** | Có đường tạm thời khác không? | Route một chức năng đọc sang endpoint dự phòng | Chức năng/dữ liệu có giới hạn nào |
| **Rollback** | Hoàn tác thay đổi gần đây có khả năng gây lỗi? | Trả về cấu hình LB/route/policy version trước | Cấu hình cũ còn tương thích security/data |
| **Failover** | Chuyển phục vụ sang replica/zone/region khác? | Global steering sang region dự phòng | Dữ liệu/identity/quota/capacity hợp lệ |
| **Remediation** | Sửa căn nguyên để lỗi không lặp lại? | Sửa route table sai hoặc MTU mismatch | Bằng chứng nhân quả và kiểm thử dài hạn |
| **Recovery/validation** | Dịch vụ đã phục hồi theo SLO chưa? | Synthetic + real-user success, latency, integrity | Không có lỗi ngầm và rủi ro hồi quy |

Có trường hợp **rollback là mitigation nhanh nhất**, nhưng cũng có trường hợp rollback làm schema/database hoặc certificate trust không còn tương thích. Không áp “rollback mọi thay đổi gần nhất” như quy tắc máy móc.

### 3.1. Mitigation có thể thay đổi đường đi, chưa sửa nguyên nhân

Chuyển traffic khỏi một AZ có route lỗi có thể phục hồi HTTP 200, nhưng route lỗi còn đó. Khi mở lại AZ, lỗi tái diễn nếu chưa remediation và validation. Theo dõi issue còn tồn, owner, điều kiện re-entry và expiry của workaround.

### 3.2. Containment không có nghĩa chặn mọi request

Cắt mọi lưu lượng tới dịch vụ có thể giảm load nhưng tạo outage tự thân. Chọn **scope nhỏ nhất** theo tenant cohort, method, endpoint, target group, availability zone hoặc client region nếu platform hỗ trợ và quy tắc an ninh cho phép. Không giả định có khả năng điều hướng theo từng user trên một L4 LB.

### 3.3. Phục vụ 200 nhưng dữ liệu sai vẫn là sự cố

Một fallback từ primary database sang read replica không đồng bộ có thể trả 200 cho dữ liệu cũ; một retry POST hai lần có thể ghi hai giao dịch. Thành công cần kiểm **business correctness, freshness, idempotency, authorization** song song HTTP availability.

## 4. Chất lượng bằng chứng trước khi quyết định

### 4.1. Thang mức chắc chắn

| Mức | Ví dụ | Hành động phù hợp |
|---|---|---|
| **Chưa rõ (Unknown)** | “Người dùng báo chậm, không có timestamp/client scope.” | Thu thêm dữ liệu; chỉ áp bảo vệ an toàn đã có runbook |
| **Quan sát (Observed)** | “20% requests tới target B có upstream connect timeout; tcpdump thấy SYN retransmit.” | Cô lập cohort, xác minh counterparty/return path |
| **Suy luận (Inferred)** | “Có thể SG mới chặn gateway→B port 8080.” | Đọc policy/flow logs, kiểm capture phía B |
| **Xác nhận (Confirmed)** | “Rule ID X deny đúng 5-tuple/time; target B không thấy SYN; mở rule hẹp trong lab giải quyết.” | Đề xuất thay đổi đúng owner, canary, rollback, validation |

### 4.2. Bằng chứng phải có vị trí và thời gian

Ghi **capture point/interface/netns**, IPv4/IPv6, 5-tuple ở đúng chặng, NAT mapping, TCP flags, TLS leg, gateway route/selected upstream, clock uncertainty, logs sampling và health lifecycle. Một PCAP trên client không luôn có cùng TCP sequence với upstream leg của L7 proxy; packet absence trong capture không đồng nghĩa packet không tồn tại.

### 4.3. Bằng chứng âm có điều kiện

“Không có backend log” chỉ hữu ích nếu handler thực sẽ log khi nhận và collector không sampling/drop. “Không thấy SYN/ACK” phải xét filter/interface, capture loss, offloading, NAT và đúng time window. Đừng thay firewall hoặc TLS trust chỉ vì một nguồn không ghi gì.

### 4.4. Thứ tự diễn biến có thể đánh lừa

Một deploy lúc 09:10, 5xx alert lúc 09:15 chưa chứng minh deploy gây lỗi. Metrics có aggregation, DNS caches, circuit breaker trip, NTP skew và log ingestion lag. Dựng **timeline UTC có event semantics**, liên kết request/attempt IDs và **một phép thử phản chứng**.

## 5. Đo phạm vi ảnh hưởng để không chữa rộng hơn lỗi

### 5.1. Ma trận phân vùng

| Trục | Câu hỏi | Ví dụ |
|---|---|---|
| Client | Ai gặp lỗi? | Chỉ mobile ISP A, không phải toàn bộ Internet |
| DNS | Resolver/cached answer nào? | Chỉ AAAA record hoặc split-horizon view |
| Endpoint | VIP/hostname/port nào? | Public HTTPS 443 tốt, private ingress lỗi |
| Service route | Host/path/method nào? | `POST /checkout` lỗi, `GET /catalog` tốt |
| Backend | Target/Pod/revision nào? | `checkout-v2` ở AZ-b |
| Network | Subnet/VPC/VNet/rule nào? | Source subnet A→dest subnet B TCP/8080 |
| Transport | TCP/TLS/gRPC phase nào? | SYN timeout, TLS alert, HTTP 503 |
| Time | Bắt đầu/kết thúc, intermittency? | Chỉ sau idle 60 giây |
| Business | Tính năng/dữ liệu nào? | Payment write vs read-only catalog |

### 5.2. Denominator phải đúng

Nếu chỉ 1/10 target groups lỗi, tổng `HTTP_5xx/HTTP_requests` toàn LB có thể thấp nhưng route thanh toán 100% hỏng. Đo theo **affected user cohort/route/region/version**, không chỉ toàn hệ thống.

### 5.3. Ảnh hưởng phụ thuộc thời gian và capacity

Một vùng đang lỗi còn 0 eligible targets, chuyển traffic sang vùng khác chỉ an toàn khi vùng đích có headroom. Một mitigation tạo thêm 2.000 RPS lên pool chỉ chịu 1.500 RPS có thể làm outage lan rộng. Cần **mô hình N-1 capacity** và quan sát saturation/queue.

### 5.4. Sự cố về an ninh và integrity có mức ưu tiên riêng

Nếu nghi policy bypass, certificate compromise, data exfiltration hoặc access không được phép, không ưu tiên “khôi phục mọi request 200” bằng cách tắt bảo vệ. Kích hoạt chủ sở hữu security/incident response, bảo toàn bằng chứng, containment có kiểm soát và yêu cầu xác minh negative security tests.

## 6. Nguyên tắc chọn biện pháp giảm ảnh hưởng

Một biện pháp tốt thường thỏa các thuộc tính:

1. **Đúng chặng:** Tác động chính đến nơi lỗi đã quan sát, không đổi tầng không liên quan.
2. **Đúng cohort:** Giới hạn theo flow/client/target/policy hoặc zone đang hỏng.
3. **An toàn bảo mật:** Không bỏ TLS verify, không mở `0.0.0.0/0`, không bật debug tiết lộ token/PCAP toàn mạng.
4. **Có capacity và correctness:** Đường dự phòng chịu nổi tải, giữ auth/data semantics, không gây ghi lặp.
5. **Có thể hoàn tác:** Biết trạng thái trước, bản ghi change, cách restore và trigger dừng.
6. **Có bằng chứng trước/sau:** Baseline user SLO, target errors và negative controls.
7. **Được sở hữu/phê duyệt:** Chủ sở hữu route, DNS, PKI, LB, security, database hoặc application có trách nhiệm.
8. **Giới hạn thời gian:** Workaround có expiry/review và kế hoạch remediation.

### 6.1. Tại sao “thay ít biến nhất” là quan trọng?

Nếu đồng thời đổi DNS, retry count, firewall, MTU và TLS certificate, recovery dù xảy ra **không cho biết thay đổi nào có tác dụng**. Đặc biệt, một thay đổi có thể che tác dụng phụ của thay đổi khác (retry che packet loss, TLS skip verify che cert expired). Ưu tiên **một giả thuyết → một thay đổi hẹp → đo lại**, trừ khi incident command đã phê duyệt coordinated actions cho tình huống khẩn cấp.

### 6.2. Lựa chọn “không thay đổi ngay” có thể là đúng

Khi đã thu hẹp lỗi tới kết nối TCP nhưng chưa biết SYN mất trên forward hay return path, can thiệp route rộng là rủi ro lớn. Có thể tiếp tục nhận diện bằng read-only flow logs, targeted PCAP hai phía và conntrack metrics; chỉ dùng những mitigations phòng vệ đã có quy trình như shed load theo ngưỡng SLO nếu đang vượt capacity.

## 7. Ma trận định hướng theo đoạn đường lỗi

Bảng dưới đây **không phải danh sách lệnh phải chạy**. Mỗi biện pháp là *ứng viên*, cần owner, tiền đề, phê duyệt và xác minh. Khi dấu hiệu không đủ, nhiệm vụ là tăng chất lượng chứng cứ.

| Đoạn đã khoanh vùng | Bằng chứng phân biệt | Ứng viên giảm ảnh hưởng hẹp | Tránh làm |
|---|---|---|---|
| **DNS authoritative record sai** | Truy vấn authoritative trả A/AAAA/CNAME không đúng desired endpoint | Khôi phục record/weight theo phiên bản đã kiểm qua DNS owner | Flush DNS cache mọi máy, đổi cả domain |
| **DNS resolver/cached answer cũ** | Authoritative đúng nhưng một resolver/client khác answer, TTL còn | Điều hướng subset clients qua endpoint dự phòng đã hợp lệ; xử lý resolver/cache theo policy | Coi TTL thay là failover tức thời |
| **L2/ARP/IPv6 ND** | Host không resolve neighbor đúng VLAN/link; packet ARP/NS không có NA/response | Chuyển traffic khỏi một host/link nếu redundant path an toàn; sửa binding/port sau xác minh | Clear ARP toàn subnet hoặc đổi gateway theo phỏng đoán |
| **IP/prefix/source selection** | Source IP sai, prefix/route mismatch, IPv4 tốt IPv6 lỗi | Chọn endpoint/IP family được xác nhận chỉ cho cohort chịu ảnh hưởng, có rollback | Tắt IPv6 toàn fleet |
| **Routing/return path** | SYN tới đích nhưng SYN-ACK không về theo flow, route/flow telemetry có chặn | Dùng healthy alternative path/target nếu sẵn; sửa route chính xác qua network owner | Ghi default route toàn cluster, bypass firewall |
| **MTU/PMTUD** | Small payload OK, large TLS/HTTP stalls, ICMP PTB bị chặn hoặc drop do MTU | Traffic shift khỏi path lỗi; sửa PMTU/ICMP PTB handling trong scope | Set MTU 1200 trên mọi host không kiểm |
| **SG/NSG/NACL/NetworkPolicy** | Deny đúng 5-tuple và rule owner, response source | Thêm allow hẹp đúng source/destination/protocol/port/policy | Mở `0.0.0.0/0` hoặc disable policy |
| **NAT/SNAT port/conntrack** | Utilization/alloc failures, drops/tuple mapping tại NAT, high new connection rate | Giảm connection churn hoặc chia egress qua capacity/path đã phê duyệt | Flush conntrack, tăng retry vô hạn |
| **TCP connect timeout** | SYN retries, no SYN-ACK, failure theo target/zone | Rút target lỗi, chọn healthy path/capacity khác | Chỉ tăng timeout |
| **TCP idle RST / stale pool** | First call after idle fails, reused socket reset, fresh call OK | Giảm reuse lifetime/align idle policy một cohort, bounded safe retry | Restart mọi proxy |
| **TLS/SNI/trust** | TLS alert, cert SAN/chain/version/expiry mismatch đúng leg | Rollback cert/config revision hoặc route tới identity hợp lệ đã xác minh | `curl -k`/trust-all, bỏ mTLS |
| **L7 route/Host/path** | Gateway match sai listener/rule/target; backend khác 200 | Rollback đúng rule, giảm traffic tới pool sai | Đổi DNS/SG nếu frontend đã 404 |
| **LB target health** | HTTP probe/port/matcher mismatch, target not eligible | Khôi phục health contract hoặc rút target có bằng chứng | Chấp nhận mọi 4xx như healthy |
| **Backend overload / retry storm** | Queue/concurrency/CPU/timeout/retry rate cao | Rate limiting có kiểm soát, load shedding, circuit breaker; scale nếu đủ quota | Nhân retry/backoff sai, đẩy tải sang pool thiếu capacity |
| **Region/AZ mất** | Health + traffic/packet + capacity theo zone/region | Zonal shift/failover đã chuẩn bị và test | Chuyển toàn bộ traffic trước khi kiểm data/capacity |

### 7.1. Đọc bảng theo mô hình “phép thử phân biệt”

Một ứng viên chỉ hợp lý khi giải thích được **ít nhất một bằng chứng dương** (có gì chứng minh đoạn lỗi) và **một bằng chứng âm có kiểm soát** (quan sát nào bác bỏ giả thuyết?). Ví dụ: nếu lỗi là DNS cache ở client, ép VIP đúng bằng `curl --resolve` trong phép thử được phép có thể thành công trong khi DNS default fail. Nếu ép VIP cũng TCP timeout, phải điều tra path khác.

### 7.2. Không chuyển rủi ro từ availability sang security

Rà policy hoặc certificate là điều tra bình thường. Bỏ authentication, disabled WAF, disable mTLS/hostname validation chỉ để “HTTP 200” có thể khiến sự cố **nghiêm trọng hơn**. Security owner phải xác nhận tradeoff, thậm chí chọn giảm chức năng hoặc deny-by-default trong lúc khôi phục.

## 8. Chọn mitigation khi đoạn lỗi là DNS

### 8.1. Tách các lớp DNS

```text
Application hostname
 -> application/JVM/OS/cache
 -> recursive resolver/split-horizon view
 -> authoritative DNS zones (A/AAAA/CNAME)
 -> actual destination IP / CDN / LB
```

Đọc từng vị trí, không coi một `dig +short` từ laptop là answer của một Java Pod có custom DNS, `ndots`, search domain hoặc remote proxy. DNS có thể trả đáp án khác do geolocation/latency routing, IPv4/IPv6, private hosted zone, load balancing và TTL.

### 8.2. Authoritative sai, recursive đúng/cache cũ: cách phân biệt

| Quan sát | Phạm vi lỗi có thể | Hành động hợp lý hơn |
|---|---|---|
| Authoritative record trỏ IP endpoint đã xóa | Desired DNS source sai | DNS owner rollback record/traffic policy đã xác minh |
| Authoritative mới đúng, recursor còn record cũ trong TTL | Resolver/client cache | Chờ TTL hoặc route một cohort qua endpoint thay thế đã được cấp phép |
| Chỉ IPv6 AAAA dẫn tới broken path | IPv6 frontend/routing/SNI | Sửa IPv6 path hoặc scope chuyển riêng IPv6 clients theo chiến lược được duyệt |
| Chỉ internal names fail | Split DNS/search/ndots/resolver policy | Sửa đúng private zone/search policy; không đổi public DNS |
| DNSSEC validation fail ở một resolver | Chain/signatures/clock issues | DNSSEC/DNS owner kiểm trust/key/validity, không tắt validation toàn fleet |

### 8.3. TTL giảm không phải tức thì đổi người dùng

- Giảm authoritative TTL **sau khi** cache đã giữ TTL cũ không làm recursors đang cache record cũ xóa ngay.
- Ứng dụng có thể giữ DNS hoặc pooled TCP connection lâu hơn TTL.
- DNS-based multi-region failover có RTO bị chi phối bởi health detection, cache behavior, reconnect và backend readiness.
- `NXDOMAIN`/negative responses có negative caching, khác cache positive.
- CNAME chain có TTL riêng từng record; thay một CNAME không chắc mọi tầng refresh cùng lúc.

**Ứng viên mitigation:** giữ endpoint cũ hoạt động song song trong cache expiry window nếu an toàn; sử dụng L7/global steering đã chuẩn bị, hoặc rollback source DNS đúng record có kiểm chứng. Không xóa endpoint cũ ngay khi cập nhật DNS nếu kết nối cũ vẫn tồn tại.

### 8.4. Kiểm tra chỉ đọc

```bash
# Tên miền dùng trong tài liệu; chỉ truy vấn môi trường được phép.
dig +time=2 +tries=1 A api.example.test
dig +time=2 +tries=1 AAAA api.example.test
dig +trace api.example.test

# Thử một VIP đã biết mà giữ SNI/Host cho HTTPS:
curl -v --max-time 10 \
  --resolve api.example.test:443:198.51.100.80 \
  https://api.example.test/health
```

`dig +trace` phát sinh truy vấn tới nhiều authoritative servers và có thể bị network policy hạn chế; không dùng nếu không được phép. `--resolve` bypass DNS cho phép thử, **không chứng minh DNS sản xuất đã đúng**. Tránh synthetic test tới endpoint có side effect thực.

### 8.5. Điều kiện hoàn tác

Nếu sau DNS policy/canary change, tỷ lệ resolve failure, TLS hostname mismatch, stale endpoint connections hoặc 5xx ở các cohorts khác tăng, dừng rollout/rollback theo plan. Kiểm DNS ở **nhiều resolver/client locations**, A/AAAA và negative tests (hostname ngoài zone không bị đổi).

## 9. Chọn mitigation ở IP, subnet, L2 và PMTUD

### 9.1. IP, prefix, gateway và source address selection

Một máy có nhiều NIC/VLAN/VPC routes có thể chọn source address/gateway không phù hợp. Nếu packet rời interface sai hoặc reply bị firewall drop, đổi HTTP timeout không giải quyết. Kiểm:

```bash
# Read-only trên Linux host/netns đúng.
ip -br address
ip route show
ip -6 route show
ip rule show
ip route get 203.0.113.20
ip -6 route get 2001:db8::20
ip neigh show
```

`ip route get` cho kết quả tính từ routing state ở host hiện tại, **không chứng minh mọi packet của process dùng cùng route**, đặc biệt với marks, namespaces, VRFs, policy routing, tunnels hoặc thay đổi theo thời gian.

**Ứng viên mitigation:** đưa một cohort sang interface/target/IP đã biết hoạt động hoặc rollback rule/source policy mới trong scope hẹp, sau khi ghi intended egress path. Không đổi default gateway toàn host khi chỉ một namespace/route bị lỗi.

### 9.2. ARP và IPv6 Neighbor Discovery

Không phân giải được MAC của next hop trong một VLAN, ARP incomplete/stale hoặc IPv6 ND fail có thể khiến kết nối không rời L2 như mong đợi. Nhưng trên cloud VPC, ARP/ND được ảo hóa và không thể suy physical switch state từ ARP table đơn lẻ.

**Biện pháp:** nếu một interface/attachment hỏng, chuyển workload/lưu lượng sang node/segment có kết nối được kiểm chứng; owner mạng xử lý binding/neighbor route. Không gửi gratuitous ARP hoặc flush toàn bảng neighbor để “thử”.

### 9.3. PMTU blackhole và TCP segmentation

**Triệu chứng điển hình:** TCP SYN và TLS ClientHello nhỏ có thể đi qua; large TLS certificate/HTTP body stalls, retransmission của các segments lớn, ICMP Fragmentation Needed hoặc ICMPv6 Packet Too Big bị chặn. Không khẳng định mọi stalled TLS là MTU; có thể do proxy/TLS hoặc congestion.

Phép thử có kiểm soát:

```bash
# Linux: thay địa chỉ mục tiêu được phép; ping có thể bị chặn.
tracepath 203.0.113.20
tracepath6 2001:db8::20

# Kết quả phụ thuộc OS, firewall ICMP và đường đi thực.
```

Nếu MTU là lỗi đã được chứng minh, ứng viên mitigation là chuyển traffic tránh tunnel lỗi, sửa ICMP PTB/PMTUD theo policy, hoặc điều chỉnh MTU/MSS **ở đúng tunnel/interface** qua owner. Không đặt MTU thấp trên mọi interface; điều đó có thể tăng overhead, giảm throughput hoặc phá overlay khác.

### 9.4. Dual stack cần test cả hai đường

`curl -4` và `curl -6` từ client có thể giúp phân tách IPv4/IPv6, nhưng nhiều app sử dụng Happy Eyeballs/fallback, DNS proxy hoặc explicit proxy nên behavior có thể khác. Nếu chỉ IPv6 path lỗi, giải pháp hẹp có thể xử lý IPv6 listener/route/AAAA target, không tắt IPv6 trên mọi node.

## 10. Chọn mitigation ở routing, firewall và đường về

### 10.1. Đã định vị chặng nhưng vẫn phải phân biệt forward và return

```text
Client A           Firewall/route          Backend B
  SYN    ------------------------------->  SYN received?
  SYN/ACK <--------------------------------  reply leaves B?
  ACK    ------------------------------->  connection established?
```

- Nếu A thấy SYN retransmit, B **không** thấy SYN tại đúng netns/interface, kiểm forward path/NAT/firewall giữa hai điểm.
- Nếu B thấy SYN, gửi SYN-ACK nhưng A không nhận, kiểm **return route, security state, NACL egress, asymmetric routing**.
- Nếu B trả TCP RST rõ ràng, kiểm listener/port/process hoặc policy reset; không gọi đó là đơn thuần packet drop.
- Nếu TCP thành công nhưng TLS alert, không chỉnh route như giả thuyết chính.

### 10.2. Firewall rules: scope theo tuple, direction, identity

| Policy | Tính chất thường gặp | Cần chú ý |
|---|---|---|
| AWS Security Group | Stateful theo flow, dựa vào ENI/SG association | LB source/preserved client IP, direction, SG references |
| AWS NACL | Stateless theo subnet ACL | Ingress/egress + ephemeral return ports |
| Azure NSG | Stateful theo flow semantics | Effective rules, ASGs/service tags, UDR/firewall khác |
| GCP VPC firewall | Rules/policies theo firewall product | Tags, service accounts, hierarchical policies, priority |
| Kubernetes NetworkPolicy | Phụ thuộc CNI enforcement, Pod selectors/namespace | Ingress+egress, DNS/health probes, policies additive |
| WAF/L7 authorization | Quyết định HTTP/request fields, identity | HTTP 403/429 không phải TCP packet drop |

Các thuộc tính khác nhau theo cloud/product; đọc **effective policy tại đúng chặng**. Không sửa tất cả network policies cùng lúc, không mở dải all-ports/all-sources hoặc vô hiệu WAF để tăng success metric.

### 10.3. Đổi route/BGP có blast radius cao

Một prefix mới từ BGP, route table override hoặc UDR có thể tác động nhiều services và tạo asymmetric return, traffic trombone, DNS path change hoặc security bypass. Nếu cần thay route, yêu cầu network owner xác định advertised prefix, next hop, VRF/route priority, expected return path, blast radius và rollback.

**Giảm ảnh hưởng trước mắt** có thể là rút riêng một target/zone path lỗi nếu hệ thống đã có healthy alternative; thay route global chỉ sau khi xác nhận nguyên nhân và rủi ro.

### 10.4. Read-only evidence

```bash
ip route get 203.0.113.20
ip -6 route get 2001:db8::20
ss -tn
ss -s

# Một phép bắt gói đã được chủ sở hữu cho phép:
tcpdump -ni eth0 -p -s 128 -c 50 \
  'host 203.0.113.20 and tcp port 8443'
```

`tcpdump` là hoạt động capture dữ liệu, không phải thao tác thay route nhưng vẫn cần quyền và privacy. Managed LB có thể không cho packet capture; dùng flow/access logs đúng điểm. `ss` chỉ là snapshot, không thay retroactive packet history.

### 10.5. Bằng chứng xác nhận đã sửa đúng chặng

Sau mitigation/fix, target B phải thấy đúng SYN, phát SYN-ACK, client hoàn tất handshake, TLS và HTTP thành công; flow deny counters của rule cũ ngừng tăng cho **authorized flows**, trong khi **unauthorized flows vẫn bị chặn**. Một `ping` thành công không xác nhận TCP/8443 policy đã được sửa.

## 11. Chọn mitigation khi NAT, conntrack hoặc ports cạn

### 11.1. Triệu chứng thường quan sát

- Chỉ một nhóm outbound hosts/subnets bị TCP connect timeout khi số **new connections per second** cao.
- NAT gateway/egress proxy có port allocation failures, conntrack table saturation/drops, TCP resets hoặc ephemeral port exhaustion (theo product telemetry).
- Reuse long-lived connections thành công hơn tạo sockets mới.
- Flow logs cho thấy translation tuple failures hoặc một NAT IP gần giới hạn cụ thể.

Không suy mọi connect timeout là NAT exhaustion; upstream backend down, firewall deny và routing loss có cùng triệu chứng.

### 11.2. Các ứng viên mitigation

- **Giảm connection churn**: giữ HTTP keepalive/pooling hợp lý trong app/proxy, giảm burst/new connections nếu đã chứng minh bottleneck.
- **Giới hạn retry/concurrency** qua quotas/budgets, làm load shedding khi hệ thống không còn capacity.
- **Dàn trải egress capacity** sang NAT gateways/pools/IPs được thiết kế sẵn và xác minh routing/ACL/return path.
- **Tối ưu target fanout**: tránh hàng nghìn short TCP connections tới một (destination IP, port) tạo SNAT pressure.
- **Scale upstream/egress** nếu có capacity và cloud quotas hợp lệ, biết per-destination SNAT behavior.

Các lựa chọn tác động app throughput/reliability; phải có performance owner và traffic plan. Tăng pooling không nên làm số sockets idle vô hạn; scale NAT mà không thay subnet routes hiệu lực có thể **không giảm tải**.

### 11.3. Những hành động nguy hiểm

Không chạy `conntrack -F` để xóa state toàn node/firewall trong production; nó làm đứt kết nối hợp lệ và phá evidence. Không tăng kernel port range/conntrack max một cách vô căn cứ vì có thể chuyển bottleneck sang memory/CPU hoặc NAT upstream. Không tăng retry count khi ports đã cạn.

### 11.4. Xác minh theo tầng

Theo dõi NAT allocated/failed ports, conntrack occupancy, socket churn, retransmissions, connection success và user 5xx/p99 cùng time window. Nếu allocation failures giảm nhưng HTTP 503 tăng, mitigation chưa thành công về user outcome.

## 12. Chọn mitigation ở TCP, idle timeout và transport

### 12.1. Connect timeout khác request read timeout

- `Connect timeout` liên quan tạo connection; kiểm SYN/SYN-ACK, listener, route, port, NAT.
- `TLS handshake timeout` cần TCP đã có và kiểm SNI/cert/mTLS/TLS alerts.
- `Read/response timeout` có thể backend chậm, HTTP2 queueing, TLS application data stalled hoặc packets/retransmission.
- `Idle reset` sau một khoảng không hoạt động có thể do LB/NAT/proxy timeout không tương thích với client pool.
- `Retransmission` không tự chứng minh chính hop lỗi; offload, packet drops và reordering có thể tạo artifacts.

### 12.2. Ứng viên hẹp cho stale pooled connection

Nếu **first request sau idle** hay lỗi, fresh connection thành công, proxy connection close/FIN/RST đúng timeline, có thể cân nhắc phối hợp client pool max-idle/lifetime với server/proxy idle timeout theo owner. Retry **chỉ requests an toàn/idempotent**, giới hạn attempts và jitter, không replay POST mù.

Nếu fresh TCP SYN cũng timeout hoặc backend socket listener không phục vụ, sửa pool eviction **không** chạm nguyên nhân.

### 12.3. Congestion, loss và bufferbloat

Khi RTT tăng, queue drops/retransmissions và saturation xuất hiện theo interface/zone, ưu tiên giảm burst, rate-limit có chọn lọc, traffic steering đã được capacity-test hoặc nâng capacity/điều chỉnh QoS qua network owner. Đừng đổi TCP congestion control sysctl trên toàn fleet hay disable retransmission (TCP không có cách “tắt cho nhanh”) như phản xạ.

### 12.4. Các timeout liên tầng phải có budget

```text
Client outer deadline             = 3000 ms
Gateway per-try upstream timeout  = 2500 ms
Backend typical p99               = 1800 ms
Worst-case retry/backoff/queue    = cần tính trong remaining budget
```

Nếu gateway retry hai lần mỗi lần 2.500 ms nhưng client chỉ chờ 3.000 ms, backend work có thể tiếp tục **sau caller deadline** và gây load hoặc duplicate side effects. Điều chỉnh timeout chỉ khi có analysis về capacity/cancellation/retry budget; tăng tất cả thành 60 giây làm tài nguyên giữ lâu hơn.

### 12.5. Transport health phải đo cả hai chiều

Một phía ACK không xác nhận ứng dụng xử lý/commit. Sau mitigation, đối chiếu TCP handshake/RTT/reset/retransmission **và** HTTP/gRPC success, latency và business correctness. Không kết luận fix từ metric `ESTABLISHED` tăng trong khi request timeouts vẫn còn.

## 13. Chọn mitigation khi TLS/mTLS hoặc certificate lỗi

### 13.1. Xác định leg và owner

```text
Client --TLS #1--> Edge LB / API Gateway
Edge --TLS #2--> Java service (nếu configured)
Java --TLS #3--> Inventory backend
Mesh sidecar --mTLS #4--> Peer mesh proxy (nếu có)
```

Không thay frontend certificate khi `SSLHandshakeException` thực xảy ra trên Java outbound leg. Với mTLS mesh, Envoy/sidecar có thể terminate TLS mà Java không ghi SSL exception; cần proxy TLS logs/secret metadata.

### 13.2. Quan sát nguyên nhân trước hành động

| Bằng chứng | Ứng viên giảm ảnh hưởng | Cảnh báo |
|---|---|---|
| Cert mới thiếu SAN/chain, revision trước hợp lệ và chưa hết hạn | Rollback đúng cert binding hoặc dùng verified cert revision | Không rollback nếu cert cũ bị compromise/expired |
| Cert expired ở một backend target | Rút target lỗi khỏi pool nếu capacity đủ, rotate cert theo PKI owner | Đừng tắt validation hoặc bypass cert |
| SNI không khớp virtual host của upstream | Khôi phục hostname/SNI mapping đúng leg | Không thay tất cả vhost/default TLS |
| mTLS identity/trust bundle divergence | Rollback trust rollout hẹp hoặc sửa SDS/CA rotation | Không đổi mTLS sang plaintext |
| TLS version/cipher mismatch | Dùng supported compatible endpoint/config approved | Không bật legacy insecure ciphers toàn fleet |
| OCSP/CRL/trust validation issue | PKI owner xác minh chain/revocation/connectivity | Không bỏ revocation/security checks vô thời hạn |

### 13.3. Lệnh quan sát có giới hạn

```bash
openssl s_client \
  -connect 198.51.100.80:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error </dev/null

curl -v --max-time 10 \
  --resolve api.example.test:443:198.51.100.80 \
  https://api.example.test/health
```

`openssl s_client` với `-verify_return_error`/`-verify_hostname` hỗ trợ phát hiện chain/hostname problem theo trust store phiên bản tool; thành công trên OS trust store **không đảm bảo** Java/JVM/custom CA cũng thành công. Không dùng `-k/--insecure` làm phép xác minh thành công.

### 13.4. TLS recovery cần negative security tests

Ngoài positive request 200, thử bằng môi trường synthetic được phép để bảo đảm hostname sai vẫn bị từ chối, client không có mTLS identity không được phép, policy certificate trust không mở rộng ngoài dự kiến. Nếu fix phục hồi HTTP nhưng phá authentication, **rollback ngay theo security guardrail**.

## 14. Chọn mitigation khi HTTP, gRPC, proxy và route lỗi

### 14.1. Phân biệt nguồn trả status

| Triệu chứng | Cần xác minh | Hành động ứng viên |
|---|---|---|
| Frontend HTTP 404, backend không thấy request | L7 Host/path/default rule và rewrite | Khôi phục listener/route rule đúng scope |
| Proxy 502 và upstream reset/TLS error | Selected backend/target, TCP RST direction, TLS upstream | Rút target lỗi/rollback backend settings |
| Proxy 503 no eligible backend | Health of actual target group, capacity | Reroute đến pool Healthy đã kiểm/khôi phục health contract |
| Proxy 504 upstream timeout | Connect vs response wait, deadline, selected target | Loại path hỏng hoặc giảm overload; kiểm budget trước tăng timeout |
| Backend 503 overload | Queue/concurrency/CPU/saturation, retry rate | Shed load/rate-limit, scale/prewarm nếu có capacity |
| HTTP 200, `grpc-status=14` | gRPC trailers, backend health, protocol/ALPN | Chẩn đoán gRPC unavailable, không tuyên bố success |
| HTTP 429 | Ai áp limit: WAF/gateway/app? quota/tenant? | Điều chỉnh rate policy hẹp theo owner hoặc giảm upstream pressure |

**Lưu ý:** mã HTTP không tự chỉ ra lớp lỗi; `503` có thể do LB, gateway hoặc application trả. Cần `upstream_status`, response flags, selected upstream, request ID và logs từng chặng.

### 14.2. HTTP/2 và gRPC có connection reuse

Một connection HTTP/2 có thể mang nhiều streams, một gRPC stream kéo dài. Chuyển route weight ở LB **không buộc existing streams đổi backend ngay**; metrics request/connection có thể lệch tạm thời. Nếu dùng connection draining, kiểm graceful GOAWAY, server deadlines, retries và cancellation behavior tùy proxy implementation.

### 14.3. Route rollback phải giữ authorization và traffic isolation

Rollback một API gateway rule sai `Host/path` có thể là mitigation tốt nếu version trước còn hợp lệ. Nhưng route cũ có thể đưa traffic sang backend chưa nhận policy mới hoặc đọc nhầm tenant. Trước khi rollback, kiểm authn/authz, WAF policy, backend API compatibility và traffic match precedence.

### 14.4. Response compression/size không giống lỗi network đơn giản

Nếu request headers thành công nhưng response body lớn liên tục timeout, kiểm backend streaming/backpressure, L7 proxy max body/idle limits, response buffering, PMTUD và client read deadline. Chỉ giảm payload hay compression khi tác động nghiệp vụ được chấp nhận; không đổi global MTU nếu không có evidence PMTUD.

### 14.5. HTTP rollback không chữa DNS/route đã bị lỗi

Nếu client không connect được VIP vì DNS trả IP cũ, rollback application route phía backend thường không tác động gì. Xác định **đường mà request đã đi qua**: một mitigation chỉ có cơ hội nếu nó nằm trên đường điều khiển hoặc datapath thực.

## 15. Load balancer, health check và chuyển tải giữa zones

### 15.1. Healthy không có nghĩa backend xử lý nghiệp vụ đúng

Một LB TCP health check chỉ kiểm connect; HTTP health check có thể gọi `/ready` trả 200 trong khi API chính gọi DB bị timeout. Ngược lại một target Unhealthy có thể vì probe Host/path/port hoặc nguồn probe bị chặn, dù API business vẫn trả 200.

**Không** cho LB matcher chấp nhận toàn bộ 4xx, không disable health check để có green status; điều đó có thể đưa target thực không khả dụng vào pool và tăng lỗi.

### 15.2. Cô lập target lỗi là mitigation, không luôn remediation

Nếu chỉ một backend target có lỗi TCP reset sau deployment, có thể giảm weight/rút target đó theo cơ chế drained deregistration **nếu pool còn đủ capacity và no data locality problem**. Đọc trạng thái `registering/healthy/unhealthy/draining` và LB connection behavior.

**Điều kiện:** tất cả requests có thể đi qua targets khác, sticky sessions/grpc streams được xử lý, data consistent, không có một target giữ state không replicable. Nếu target là leader/primary, rút khỏi pool có thể làm hỏng writes.

### 15.3. Zonal failover: tính N-1 trước khi chuyển

Giả sử ba zones mỗi zone xử lý 1.000 RPS trong bình thường, tổng 3.000 RPS. Nếu một zone mất và tải giữ nguyên, hai zones còn lại phải xử lý 1.500 RPS/zone, tăng **50%**. Nếu capacity bền vững theo SLO chỉ 1.200 RPS/zone, tổng còn **2.400 RPS**, thiếu 600 RPS (20% nhu cầu).

**Bài học:** chuyển traffic khỏi AZ lỗi có thể thực hiện đúng routing nhưng vẫn làm p99/5xx tăng vì capacity thiếu. Mitigation phải kèm rate-limiting/queue control hoặc scale-out đã được xác minh, không chỉ flip zone switch.

### 15.4. Cross-zone balancing tùy sản phẩm

LB nodes ở zone A có thể được phép hoặc không được phép chọn backend zone B theo product/SKU/config. Frontend zone metrics khác backend zone metrics. Nếu local zone targets unhealthy và cross-zone disabled, tổng HealthyTargetCount trong region cao **không đảm bảo** mọi LB nodes có targets eligible.

### 15.5. Draining và restart behavior

Deregister target hoặc deploy version cũ không có nghĩa in-flight connections biến mất tức thì. Một gRPC long-lived stream có thể tiếp tục nhận request trên kết nối cũ; kill Pod sớm hơn drain timeout có thể gây RST/502. Kiểm connection draining/deregistration delay, readiness/startup, graceful shutdown và client retries.

### 15.6. Multi-region failover cần business readiness

Một region dự phòng có HTTPS 200 cho `/health` nhưng database replica chưa được promote, auth/secret trust chưa đồng bộ hoặc region quota nhỏ thì **chưa sẵn sàng cho production writes**. RTO không bằng DNS TTL; resolver/app cache và existing connections có thể tiếp tục tới region cũ.

## 16. Kubernetes, service mesh và cloud networking

### 16.1. Pod Ready, Service và LB/EndpointSlice là ba lớp

```text
Client -> Cloud LB -> Ingress/Gateway -> Service
                                     -> EndpointSlice / Pod IP
                                     -> sidecar / app listener
```

Một Pod Ready không chứng minh LB target đã đăng ký hoặc Cloud NetworkPolicy cho phép traffic; một EndpointSlice healthy không chứng minh service mesh EDS đã cập nhật. Phân biệt **desired state**, **controller observed state**, **proxy active config** và **request outcome**.

### 16.2. Các phép đọc có chủ đích

```bash
# Read-only: thay namespace/service đã được chủ sở hữu xác nhận.
kubectl -n shop get service checkout -o yaml
kubectl -n shop get endpointslice \
  -l kubernetes.io/service-name=checkout -o yaml
kubectl -n shop get pods -l app=checkout -o wide
kubectl -n shop get events --sort-by=.lastTimestamp
```

`kubectl get events` theo field sorting được API hỗ trợ và có thể giới hạn do retention; không xem thiếu events là không có lỗi. Tránh `kubectl delete pod` hoặc scale deployment làm bước chẩn đoán đầu tiên.

### 16.3. xDS stale khác data plane down

Trong Istio/Envoy hoặc mesh tương tự, khi control plane không available, proxy có thể giữ last-known-good LDS/RDS/CDS/EDS và tiếp tục phục vụ traffic cũ. Một routing policy mới không tới proxy sẽ không có hiệu lực dù HTTP 200 vẫn xuất hiện. Mitigation có thể là **giữ config đang chạy ổn định và ngừng rollout** thay vì restart toàn bộ sidecars, vì proxy mới cần bootstrap xDS.

### 16.4. Envoy SYNCED không chứng minh backend tốt

Proxy `SYNCED` ở LDS/RDS/CDS/EDS có thể vẫn chọn backend TCP listener lỗi, CNI drop, mTLS trust mismatch hoặc application 500. Nếu RDS NACK thì config cũ có thể còn active; cần kiểm NACK detail và active routes. Không scale control plane chỉ vì backend 503.

### 16.5. Ambient mesh không dùng sidecar path mặc định

Một workload trong ambient mode có thể đi qua ztunnel/waypoint thay vì container `istio-proxy`. Chẩn đoán và chọn rollback/traffic shift phải theo **component thực phục vụ flow**, không assume mọi Pod có sidecar. Với Linkerd/Consul/mesh khác, API và semantics khác Istio; không áp lệnh `istioctl` như chuẩn phổ quát.

### 16.6. CNI/kube-proxy/eBPF và NetworkPolicy

Nếu traffic drop giữa Pod A và Pod B, kiểm Pod IP/netns, Service translation, eBPF CNI flow/drop telemetry, NetworkPolicy ingress/egress và SNAT rules. Điều chỉnh selector/namespace/network policy **hẹp** sau khi xác nhận, không tắt CNI policy trên toàn cluster để sửa một Pod.

### 16.7. Hạ tầng cloud cần kiểm đúng scope

AWS SG/NACL/VPC route tables/NAT Gateway, GCP VPC firewall/routes/NEGs và Azure NSG/UDR/Load Balancer có semantics khác. Một rule sửa ở một region/subscription không đảm bảo apply sang region khác; kiểm resource ID, account/project, effective route, zone và owner. Không đoán cloud default cross-zone, preserve-client-IP hay fail-open.

## 17. Rate limiting, load shedding, circuit breaker và retry budgets

### 17.1. Giảm tải là một mitigation chủ động

Khi dịch vụ quá tải hoặc NAT/conntrack/DB pool bão hòa, từ chối có kiểm soát một phần traffic thường tốt hơn để tất cả requests treo tới deadline. Có thể dùng:

- **Rate limit theo cohort/route/tenant** với quota đã được phê duyệt.
- **Concurrency limit** để giảm concurrent in-flight calls và queue growth.
- **Circuit breaker** cho downstream lỗi đã được xác định, dùng half-open probes có cadence hợp lý.
- **Backpressure/load shedding** với response `429`/`503` hoặc gRPC status phù hợp, để client biết retry budget.
- **Retry budget, exponential backoff và jitter** cho lỗi transient, giới hạn bởi outer deadline và operation idempotency.

Biện pháp này **cố ý giảm số requests được phục vụ** để bảo vệ availability/tính đúng đắn cho phần còn lại. Cần có SLO theo priority và customer communication nếu ảnh hưởng chức năng.

### 17.2. Tránh retry storm

```text
Original user requests:   1000/s
Client retry 2 thêm lần:  up to 3000 attempts/s
Gateway retry 2 thêm lần: up to 9000 backend attempts/s
```

Phép nhân này giả định **mỗi tầng tối đa 3 attempts** và mỗi attempt đều thất bại trước khi retry, dùng để minh họa upper bound. Thực tế backoff/circuit limits có thể giảm. Tăng retry ở cả client và gateway có thể làm lỗi ban đầu nặng lên, đặc biệt khi backend saturated hoặc NAT ports exhausted.

### 17.3. POST và side effects

Một POST có thể đã commit ở backend nhưng caller timeout. Retry không có idempotency contract có thể tạo giao dịch đôi dù HTTP final 200. Nếu phải chuyển tải hoặc bật retry, đảm bảo **idempotency key**, deduplication/transaction semantics và audit đủ, theo application owner. Không xem “request failed at caller” là bằng chứng backend chưa xử lý.

### 17.4. Rate limit không phải chữa underlying loss

Nếu một link packet-loss do MTU, giảm 50% traffic có thể giảm timeout nhưng không chữa PMTUD blackhole. Ghi đây là **mitigation**, mở issue remediation với owner và exit criterion. Không đóng incident root cause khi chỉ traffic shedding làm 5xx giảm.

### 17.5. Các mẫu xác minh

| Hành động | Positive | Negative/guardrail |
|---|---|---|
| Thêm concurrency limit | p99 và backend queue giảm | High-priority users không bị deny sai |
| Circuit breaker pool B | Fewer hangs, fallback response hợp lệ | Không route write sang stale replica |
| Bounded retry GET | Tăng client success cho transient reset | Retry attempts và extra load dưới budget |
| Traffic shift khỏi AZ-b | Clients không còn tới broken targets | AZ-a/c không quá tải, data consistency giữ |
| Rate-limit expensive route | System-wide latency giảm | Không chặn login/critical operations ngoài scope |

## 18. Chọn phương án bằng risk/benefit thay vì đổi cấu hình thử

### 18.1. Bảng quyết định mẫu

Một incident khoanh vùng route lỗi **chỉ tới nhóm checkout-v2 ở zone B**. Có ba ứng viên:

| Phương án | Chạm đúng lỗi? | Blast radius | Reversibility | Rủi ro phụ | Quyết định sơ bộ |
|---|---|---|---|---|---|
| Giảm weight của v2/zone B nếu capacity còn | Cao, tránh path lỗi | Một target group/zone | Cao nếu weight policy versioned | Overload pool tốt, sticky clients | Ưu tiên *sau* precheck |
| Sửa SG allow hẹp đúng gateway→B:8080 | Cao nếu deny rule confirmed | Một tuple/policy set | Cao với versioned config | Security policy, traffic reentry | Sửa căn nguyên qua security owner |
| Tăng mọi HTTP timeout từ 3s lên 60s | Thấp, không chữa SYN drop | Toàn fleet | Có thể rollback nhưng tải tăng | Worker/socket exhaustion | Không ưu tiên |
| Tắt mTLS/SG để thử | Không có bằng chứng | Rộng | Rủi ro lớn | Security bypass | Không chấp nhận |

Bảng không tự chỉ định quyền thao tác. Nếu target group v2 giữ duy nhất dữ liệu/feature mới mà v1 không tương thích, phương án chuyển v1 có thể **không hợp lệ**; cần app owner xác minh API/data compatibility.

### 18.2. Ma trận đánh giá có trọng số để thảo luận

Có thể dùng score minh bạch trong meeting, ví dụ:

```text
Score = 0.25 * EvidenceFit
      + 0.20 * ExpectedImpactReduction
      + 0.20 * Reversibility
      + 0.15 * ScopeContainment
      + 0.10 * OperationalReadiness
      + 0.10 * VerificationQuality
```

Các trục giả định quy đổi 1–5, trọng số minh họa cộng thành 1; score **không thay** security/data safety gate hoặc approval. Một lựa chọn có score cao nhưng vi phạm compliance/authorization phải bị loại, không được “bù điểm” bằng triển khai nhanh.

### 18.3. Hard gates trước thay đổi

- Có **owner** và change authority.
- Có artifact chứa **current/desired state**, rollback/reversibility.
- Không vi phạm security guardrails hoặc data integrity.
- Có **capacity** ở pool/zone/region đích.
- Có target cohort và monitoring trong thời gian áp dụng.
- Có **stop/rollback conditions** được thống nhất.
- Có bằng chứng trước thay đổi; sau đó có thể đo effect chứ không chỉ “cảm giác nhanh hơn”.

### 18.4. Khi nào chọn failover thay vì sửa ngay?

Nếu nguyên nhân vật lý cần nhiều giờ để sửa (ví dụ AZ path outage) và có region/zone dự phòng **được kiểm chứng**, failover có thể giảm customer impact nhanh hơn. Nếu đường dự phòng chưa bảo đảm dữ liệu/identity/capacity, failover mù tạo outage lớn hơn; ưu tiên degradation an toàn hoặc containment với owner.

## 19. Quy trình triển khai mitigation có kiểm soát

### 19.1. Sáu giai đoạn

```mermaid
flowchart TD
  A["1. Khoanh vùng bằng chứng<br/>đúng flow/hop"] --> B["2. Đánh giá phương án<br/>security + data + capacity"]
  B --> C{"Có owner/approval<br/>rollback và metrics?"}
  C -->|Không| D["Giữ trạng thái, thu thêm bằng chứng<br/>hoặc dùng runbook an toàn"]
  C -->|Có| E["3. Lưu baseline & snapshot<br/>định nghĩa pass/fail"]
  E --> F["4. Canary hẹp, một biến<br/>phân cohort/control"]
  F --> G{"5. Guardrails đạt?"}
  G -->|Không| H["Rollback/dừng rollout<br/>đo lại và phân tích"]
  G -->|Có| I["Ramp theo bước đã duyệt<br/>theo dõi đủ window"]
  I --> J["6. End-to-end validation<br/>và kế hoạch remediation"]
```

### 19.2. Pha 1 — Bằng chứng chốt nguyên nhân/đoạn đường

Ghi exact request/flow/time, affected cohort, alternate hypotheses và một phép đo phản chứng. Snapshot trạng thái effective route/rule/backend/certificate/health trước canary. Không áp dụng thay đổi chỉ dựa vào một aggregated dashboard không có denominator.

### 19.3. Pha 2 — Thử trong phạm vi nhỏ nhất

Canary có thể là một Pod/target, một LB rule theo host test, một phần rất nhỏ requests theo traffic split đã có hoặc staging có topology tương tự. Không tự giả định có khả năng “1% client” ở hệ thống chưa hỗ trợ weighted routing. Nếu test production có write side effects, chỉ dùng synthetic account và idempotent operation đã được phê duyệt.

### 19.4. Pha 3 — Ramp có giám sát

Ví dụ một deployment đã được duyệt ramp 1% → 5% → 25% → 50% → 100%, **không phải cadence mặc định**. Mỗi bước cần đủ traffic volume và window để thấy lỗi (đặc biệt lỗi sau idle TTL/conntrack expiry hoặc DNS cache). Nếu user impact cấp bách, incident command có thể dùng chiến lược khác theo policy đã lập; không đánh đổi security/data consistency.

### 19.5. Pha 4 — Rollback theo trigger định trước

Rollback không chỉ khi 5xx tăng; cũng khi p99 vượt threshold, saturation vượt headroom, security negative tests fail, data integrity lệch, retry rate bùng nổ hoặc client ở vùng khác bị ảnh hưởng. Một rollback có thể cần thời gian do DNS TTL, deployment drain và existing TCP connections—phải kiểm thực trạng sau rollback, không tuyên bố tức thì.

### 19.6. Pha 5 — Giữ bằng chứng, giao owner

Ghi change ID, authorizer, timestamp, config diff, cohort, experiment result, observed secondary effects và rollback state. Nếu mitigation giải quyết symptom nhưng nguyên nhân chưa sửa, mở action item có deadline, owner và **điều kiện gỡ workaround**.

## 20. Xác minh rằng biện pháp thực sự giảm ảnh hưởng

### 20.1. Không đo một health endpoint duy nhất

Một `GET /ready → 200` có thể bỏ qua auth, upstream dependencies và code path đang lỗi. Một `kubectl get pods Ready` không chứng minh cloud LB đã đăng ký target; một TCP handshake không chứng minh TLS/HTTP, và HTTP/2 status 200 không chứng minh gRPC success nếu `grpc-status≠0`.

### 20.2. Phép thử positive theo đúng flow bị ảnh hưởng

- Test từ **client network/zone/IP family** đã bị lỗi, không chỉ bastion của operator.
- Giữ đúng Host/path/method/headers/identity (dùng synthetic identity) và SNI/TLS verification.
- So error rate/p50/p95/p99, timeout/connection resets, request completion, gRPC trailers và application business correctness.
- Nếu dùng traffic shift, xác minh **selected target/zone/region** thật qua access logs/trace, không chỉ DNS desired state.
- Với LB health, kiểm target registration → healthy eligible → selected in real requests.
- Với NAT/conntrack, kiểm allocation failures, success và connection churn **sau thời gian cần thiết**.

### 20.3. Phép thử negative bảo vệ an ninh và đúng chức năng

- Invalid TLS certificate/hostname/trust vẫn bị reject (không lưu secrets).
- Unauthenticated/unauthorized requests vẫn bị deny theo policy.
- Routes/tenants ngoài scope không bị chuyển traffic nhầm.
- Backend unhealthy không nhận traffic ngoài fail-open behavior được kiểm chứng.
- Read-only fallback không nhận ghi khi dữ liệu stale hoặc replica chưa promote.
- Idempotency ngăn tác dụng phụ lặp khi retry.
- Lỗi mới không xuất hiện ở neighboring route/region/IPv6 family.

### 20.4. Before/after cần cùng mẫu số và control group

```text
Trước canary:  cohort A (affected)  1000 requests, 300 failures = 30%
Sau canary:    cohort A (affected)  1000 requests,  20 failures =  2%
Control group: cohort B (healthy)   1000 requests,   5 failures =  0.5%
```

Đây là số giả định. Tỷ lệ lỗi A giảm 28 điểm phần trăm; **chưa chứng minh tuyệt đối nhân quả** nếu traffic mix, deployments hoặc upstream incidents thay đổi cùng lúc. Cần thời điểm, cùng rule/version, confidence và control group; tránh chọn ngẫu nhiên window “đẹp”.

### 20.5. Kết quả có thể hồi quy sau một khoảng trễ

DNS TTL/negative cache, conntrack timeouts, connection pool idle expiration, target draining, TLS cert rotation và autoscaling warm-up đều có **late effects**. Window xác minh phải bao trùm cơ chế liên quan, không dừng khi 5 phút đầu toàn 200 nếu sự cố chỉ xảy ra sau 60 phút idle/cert renew.

### 20.6. Theo dõi user outcome và resource outcome

Nếu HTTP 5xx giảm vì gateway bắt đầu trả stale cache 200 nhưng dữ liệu thanh toán không cập nhật, đó là **không đạt business correctness**. Nếu timeout giảm vì chuyển traffic sang pool khác nhưng pool đó CPU 99%, mitigation không bền. Recovery gate gồm availability, performance, data correctness, security và capacity.

## 21. Quy trình 16 bước: từ đoạn đường lỗi tới mitigation an toàn

### Bước 1 — Định nghĩa triệu chứng cụ thể

Ghi hostname, client source/network, resolved VIP/IP family, protocol/port, HTTP Host/path/method, TLS SNI, exact status/exception, request ID, UTC window và tần suất. Nếu chỉ biết “một số người dùng không vào được”, chưa đủ để định biện pháp.

### Bước 2 — Chốt mức ảnh hưởng và các nhóm còn hoạt động

Phân theo client location, IPv4/IPv6, zone/region, route, backend target, application revision và nghiệp vụ. Xác định ước lượng SLO burn/error budget và customer impact; chú ý payment/auth/write paths thường có correctness/risk cao hơn read-only endpoints.

### Bước 3 — Vẽ đường end-to-end và connection boundaries

DNS → LB/edge → firewall/NAT/route → TCP/UDP → TLS → HTTP/gRPC → backend/dependency. Với L7 proxy tách frontend/upstream sockets và TLS legs, với NAT ghi translation point, với K8s ghi netns/Service/EndpointSlice/CNI.

### Bước 4 — Liên kết log/trace/packet theo thời điểm và ID

Chuẩn hóa UTC, clock offset/uncertainty, request ID/trace ID, retry attempt và NAT tuple. “Request ID giống nhau” không bảo đảm cùng TCP connection; một `tcp.stream` cũng không đại diện nhiều HTTP2 streams một cách tách biệt.

### Bước 5 — Xác định đoạn hỏng bằng kiểm chứng độc lập

Ví dụ client SYN retries nhưng backend không thấy SYN đúng flow; TLS handshake alert trên một leg; L7 proxy route chọn target group lỗi; backend log 200 sau caller timeout. Ghi capture point, sampling/drop caveats và phân biệt Observed/Inferred.

### Bước 6 — Kiểm câu hỏi “đã đi tới hop tiếp theo chưa?”

Từ client DNS→TCP→TLS→HTTP; gateway chọn target có healthy/eligible không; backend đã nhận request ID chưa? Nếu không có log, xác nhận coverage trước khi tuyên bố absence. Thu hẹp tới **first failing boundary** thay vì sửa cả stack.

### Bước 7 — Viết ít nhất hai giả thuyết và phép thử bác bỏ

Ví dụ SYN timeout tới backend B có thể do policy deny **hoặc** return route lỗi. Nếu B không thấy SYN, tăng độ tin policy/forward path; nếu B thấy và gửi SYN-ACK, xem return path. Không gọi “chắc do firewall” chỉ từ symptom.

### Bước 8 — Liệt kê mitigations chỉ ảnh hưởng boundary đó

Rút target B, rollback một listener rule, phục hồi DNS record, thay một route/policy đã xác nhận, giảm concurrency/retries hoặc failover tới pool còn capacity. Mỗi lựa chọn phải có hành vi kỳ vọng và dấu hiệu sai.

### Bước 9 — Áp security/data safety hard gates

Không tắt TLS verification/mTLS/WAF/authorization, không mở all-ports/all-sources, không replay write API không idempotent, không chuyển writes sang stale replica. Nếu an ninh dữ liệu bị ảnh hưởng, gọi security/data owner.

### Bước 10 — Kiểm preconditions của đường thay thế

Healthy targets, capacity N-1, selected routing rule, session affinity, data/version compatibility, service identities, DNS TTL/cached connections, draining và cloud quota. Một đường bypass “tới được” chưa đủ nếu không đáp ứng nghiệp vụ.

### Bước 11 — Chọn phương án có scope/reversibility tốt nhất

Ghi owner, change ticket, diff/current state, estimated blast radius, expected benefit, fallback và rollback trigger. Ưu tiên reversible canary và một biến thay đổi mỗi bước.

### Bước 12 — Baseline và phân nhóm thử nghiệm

Đo error/latency/selected target/connection failures/queue/capacity trước thay đổi, cùng time window và matched route. Chọn canary cohort, control group, sample size có ý nghĩa, tính đến sampling/metrics delay.

### Bước 13 — Thực hiện qua quy trình đã duyệt

Operator có thẩm quyền áp change; người điều tra không dùng read-only diagnostics để lén sửa trạng thái. Ghi exact UTC time và version, tránh các changes song song không kiểm soát. Không ghi secrets hoặc raw customer payload vào ticket.

### Bước 14 — Xác minh positive và negative ngay

Client path bị lỗi phải thành công từ đúng source/zone/IP family, TLS/HTTP/gRPC/status/latency đạt SLO; backend/upstream logs match; security deny và idempotency vẫn đúng. Nếu guardrail fail, dừng/rollback.

### Bước 15 — Theo dõi đủ thời gian và theo thứ nguyên

Qua DNS TTL, autoscaling warm-up, idle timeout, connection draining, token/cert expiry window khi liên quan. Kiểm toàn bộ routes, zones và overload tại destinations, không dừng sau vài thành công cục bộ.

### Bước 16 — Bàn giao recovery, remediation và điều kiện tháo workaround

Báo observed post-change, customer impact, time to mitigate, còn rủi ro nào, root cause còn mở hay đã được xác nhận. Chỉ gỡ workaround khi fix đã được test đủ (kể cả negative tests), có rollback plan và owner.

## 22. Sơ đồ chọn hành động không vượt quá mức chứng cứ

```mermaid
flowchart TD
  A["Request lỗi: xác định flow/cohort"] --> B{"Có DNS đúng cho client?"}
  B -->|Không| C["Kiểm authoritative/recursive/cache<br/>rollback DNS hẹp nếu confirmed"]
  B -->|Có| D{"TCP/UDP path đến target?"}
  D -->|Không| E["Kiểm IP/route/NAT/firewall/PMTU<br/>chuyển path đã chứng minh khỏe"]
  D -->|Có| F{"TLS/mTLS hợp lệ?"}
  F -->|Không| G["Kiểm đúng TLS leg: SNI/CA/cert/SDS<br/>rollback identity config hợp lệ"]
  F -->|Có| H{"L7 route tới healthy backend?"}
  H -->|Không| I["Kiểm Host/path/target group/EDS<br/>rút target hoặc rollback route hẹp"]
  H -->|Có| J{"Backend đủ capacity + đúng nghiệp vụ?"}
  J -->|Không| K["Scale/prewarm/shed load/bounded retries<br/>kiểm database + auth + integrity"]
  J -->|Có| L["So request ID/attempt/capture<br/>timeout, pooling, late response"]
  C --> M["Owner/approval + canary + guardrails"]
  E --> M
  G --> M
  I --> M
  K --> M
  L --> M
  M --> N{"Client SLO + security + data OK?"}
  N -->|Không| O["Rollback, giữ bằng chứng, đổi giả thuyết"]
  N -->|Có| P["Theo dõi đủ window<br/>root-cause remediation"]
```

**Sơ đồ là hệ phân loại, không là quyết định tự động.** Một sự cố có thể có nhiều boundary lỗi cùng lúc (ví dụ DNS cache chưa hết và cert ở region đích sai). Khi đã có mitigation ở một lớp, vẫn cần xác minh các lớp phía sau.

## 23. Mười hai tình huống chẩn đoán và chọn mitigation

### Tình huống A — DNS trả IP backend cũ sau khi chuyển vùng

**Triệu chứng:** Chỉ khách hàng thuộc một resolver ở ISP A kết nối timeout. Authoritative DNS đã trỏ LB mới, nhưng clients ISP A vẫn nhận IP cũ; TLS/HTTP tới VIP mới thành công từ các clients khác.

**Bằng chứng:** Truy vấn từ resolver bị ảnh hưởng, authoritative record, TTL và connection lifecycle. Flow logs xác nhận timeout tới VIP cũ. **Giả thuyết:** cached answer không hết hạn, endpoint cũ bị tắt quá sớm.

**Phép thử bác bỏ:** Nếu ép VIP mới giữ Host/SNI cũng timeout từ ISP A, có thể là network path/geo route chứ không chỉ cache.

**Mitigation ứng viên:** Nếu hợp lệ và có owner, tạm giữ VIP cũ phục vụ/forward tới hệ thống mới trong cache window hoặc dùng mechanism chuyển traffic đã chuẩn bị; quản lý DNS cutover/TTL. **Không** flush DNS mọi clients hoặc xóa toàn bộ AAAA records không kiểm.

**Xác minh:** DNS answers across affected resolvers, TCP/TLS/HTTP real request, rate tới VIP cũ giảm, không có security regression.

### Tình huống B — IPv6 path lỗi, IPv4 khỏe

**Triệu chứng:** Mobile clients có IPv6 bị timeout, IPv4-only clients nhận HTTP 200. DNS A/AAAA đều tồn tại.

**Bằng chứng:** `curl -6` từ affected client thất bại TCP/TLS trong khi `curl -4` hợp lệ; capture cho thấy SYN IPv6 không đến target, flow policy/route theo IPv6 bất thường.

**Phản chứng:** Nếu IPv6 TCP/TLS thành công nhưng HTTP 403 do authorization, thay IPv6 route không giải quyết.

**Mitigation ứng viên:** Sửa đúng IPv6 listener/route/firewall hoặc chỉ điều hướng cohort IPv6 tới VIP được xác nhận trong phạm vi hỗ trợ; nếu phải thay DNS AAAA có kế hoạch về dual-stack support/cache và user impact.

**Không làm:** Tắt IPv6 trên toàn Kubernetes cluster hay đổi default v6 route khi chỉ một endpoint sai.

### Tình huống C — Route bất đối xứng ở site-to-site VPN

**Triệu chứng:** Client gửi SYN qua VPN đến backend; backend PCAP thấy SYN và phát SYN-ACK, client không nhận SYN-ACK. Một firewall stateful thấy đường về theo transit route khác.

**Giả thuyết:** Return route/state mismatch, không phải backend application timeout. **Bằng chứng:** packet pair, route tables/tunnels, NAT mapping và flow logs cùng UTC time.

**Phản chứng:** Nếu backend không gửi SYN-ACK và listener không hoạt động, route về chưa phải nguồn lỗi chính.

**Mitigation ứng viên:** Chuyển traffic sang tested symmetric tunnel hoặc rollback exact route advertisement/UDR theo network owner; giải quyết stateful appliance path.

**Không làm:** Mở tất cả firewall rules hay thay tất cả default gateways để “đường nào cũng tới”.

### Tình huống D — NACL chặn ephemeral response port

**Triệu chứng:** AWS subnet backend thấy TCP SYN tới 8080, gửi SYN-ACK, client phía ngoài tiếp tục retransmit SYN. Security Group inbound 8080 đã allow.

**Giả thuyết:** Stateless NACL hoặc return routing deny chiều về; SG stateful OK chưa chứng minh NACL cho reply traffic. **Bằng chứng:** effective NACL entries, flow logs deny, packet direction/ephemeral ports.

**Phản chứng:** Nếu SYN-ACK không rời backend OS hoặc app listen sai IP, cần kiểm host firewall/route trước.

**Mitigation ứng viên:** Network/security owner điều chỉnh **đúng chiều và port range cần thiết**, theo mô hình tuple và least privilege; có thể route tạm cohort qua subnet đã healthy nếu capacity đủ.

**Không làm:** Mở inbound/outbound all ports/all sources không giới hạn.

### Tình huống E — SNAT allocation failures ở egress

**Triệu chứng:** API gọi external payment provider thỉnh thoảng connect timeout khi traffic tăng. NAT metrics có port allocation errors/new connection bursts; existing keepalive connections vẫn hoạt động.

**Giả thuyết:** SNAT/conntrack capacity cạn, làm hỏng new outbound connections. **Bằng chứng:** effective egress NAT, per-destination limits, NAT allocation failures và socket churn cùng incident window.

**Phản chứng:** Nếu NAT allocation ổn, external provider TCP RST hoặc TLS failure trên mọi requests, xem provider/policy thay vì SNAT.

**Mitigation ứng viên:** Giảm connection churn, dùng bounded retries và rate control; phân tán egress theo NAT capacity/paths được phép, sau khi owner kiểm data/routing.

**Không làm:** Flush conntrack hoặc tăng global retry count vì sẽ phá nhiều flows hợp lệ.

### Tình huống F — PMTUD blackhole qua overlay

**Triệu chứng:** TCP handshake, tiny HTTP GET thành công, nhưng TLS certificate chain lớn hoặc response body lớn stalled. ICMP PTB bị drop ở tunnel edge.

**Bằng chứng:** Capture hai phía cho thấy retransmission trên byte ranges lớn, tunnel MTU nhỏ hơn path gửi, ICMPv6 Packet Too Big hoặc IPv4 Fragmentation Needed bị chặn; loại trừ server processing delay.

**Phản chứng:** Nếu large payload tới backend và backend log xử lý xong nhưng client mất response do rate limit, chưa đủ để gọi PMTU.

**Mitigation ứng viên:** Chuyển flow khỏi tunnel hỏng; network owner cho phép ICMP PTB phù hợp hoặc sửa MTU/MSS đúng interface/tunnel sau thử nghiệm.

**Không làm:** Đặt MTU 1200 mọi host hoặc block ICMP hoàn toàn vì lo bảo mật.

### Tình huống G — Proxy stale keepalive sau idle

**Triệu chứng:** Request đầu sau idle khoảng 65 giây bị RST/502, retry trên fresh socket thành công. Request liên tục trong cùng pool không lỗi.

**Bằng chứng:** FIN/RST của LB/proxy tại idle timeout trước Java/HTTP client pool reuse; matched connection IDs, end-to-end timing và controlled fresh-connection test.

**Phản chứng:** Nếu fresh connects cũng timeout và không có SYN-ACK, lỗi không do stale pooled socket đơn thuần.

**Mitigation ứng viên:** Điều chỉnh pool max-idle/eviction hoặc proxy/client idle policies ở một cohort, cho phép bounded retry chỉ với operation idempotent.

**Không làm:** Restart mọi proxy hoặc tăng mọi timeout lên vô hạn.

### Tình huống H — mTLS certificate rotation lỗi trên một nhóm Pod

**Triệu chứng:** Sidecars trong một namespace bắt đầu có TLS handshake failures khi workload cert hết hạn; HTTP/2 route configs vẫn SYNCED.

**Bằng chứng:** SDS/agent rotation logs, cert expiry metadata/trust bundle, peer TLS alert, đúng affected pods/revision/zone. HTTP 503 downstream là hệ quả, không chứng minh app backend chết.

**Phản chứng:** Nếu peer TLS handshake OK nhưng HTTP 403 bởi AuthorizationPolicy mới, không quy certificate expiry.

**Mitigation ứng viên:** PKI/mesh owner phục hồi rotation/CA/trust version phù hợp hoặc route khỏi pods không có identity hợp lệ nếu capacity đủ; giữ security guardrails.

**Không làm:** Tắt mTLS hoặc dùng certificate tự ký không nằm trong trust contract.

### Tình huống I — L7 route v2 sai làm 503, v1 khỏe

**Triệu chứng:** Chỉ `/api/v2/orders` lỗi; LB dashboard overall healthy, nhưng listener rule v2 chọn pool chưa có healthy eligible endpoints.

**Bằng chứng:** LB access log match `v2` target group, target registration/health, deployment events; `v1` target group Healthy nhưng không phục vụ v2 route.

**Phản chứng:** Nếu backend v2 nhận request và trả 503 do DB down, chỉ đổi route weight có thể không khôi phục đúng business semantics.

**Mitigation ứng viên:** Rollback v2 rule/weight hoặc chuyển tới phiên bản/API compatible đã kiểm, có canary và user-impact communication.

**Không làm:** Dùng health v1 để “chứng minh” LB v2 healthy hay mở firewall toàn cluster.

### Tình huống J — Một AZ mất, vùng còn lại không đủ capacity

**Triệu chứng:** Zone B unavailable; LB chuyển traffic tới zones A/C; target health xanh nhưng p99 và 5xx tăng.

**Bằng chứng:** Demand 3.000 RPS, capacity A/C chỉ 1.200 RPS mỗi zone, tổng 2.400 RPS; queue/concurrency errors tăng đồng thời.

**Phản chứng:** Nếu A/C mỗi zone thực còn nhiều CPU/queue headroom và 5xx chỉ một request path do app logic, không gọi chung là capacity deficit.

**Mitigation ứng viên:** Load shedding/rate limit có ưu tiên, prewarmed scale-out nếu được quota, degrade noncritical features, chọn alternative region chỉ nếu data/capacity hợp lệ.

**Không làm:** “Fix” bằng cách tăng health check timeout để backends trông xanh hơn.

### Tình huống K — Gọi POST bị retry lặp sau 504

**Triệu chứng:** Client thấy 504 nên tự retry POST; transaction ở backend đã commit hai lần. Một network timeout tạm thời đã biến thành data-integrity incident.

**Bằng chứng:** Parent request ID, per-attempt IDs, backend transaction IDs, gateway retry logs, timestamps và idempotency-key behavior.

**Phản chứng:** Nếu có hai log lines do collector duplicate nhưng chỉ một transaction, chưa đủ nói app thực xử lý hai lần.

**Mitigation ứng viên:** Giới hạn/restrict retry theo method và idempotency contract, áp deduplication/compensation do business owner phê duyệt; nếu cần, tạm hạn chế write path bị ảnh hưởng.

**Không làm:** Bật retry nhiều lần vì “tăng success rate” hoặc khôi phục traffic mà bỏ kiểm duplicated writes.

### Tình huống L — Firewall bị tắt làm 200 tăng nhưng mở lỗ hổng

**Triệu chứng:** Sau khi một operator disable WAF/auth policy để “test”, 403 giảm và HTTP 200 tăng, nhưng untrusted source có thể truy cập admin endpoint.

**Bằng chứng:** Config diff, WAF rule hit/log, forbidden identity synthetic test trước/sau, access logs và scope hiện tại.

**Giả thuyết:** Một security regression đã được đưa vào đường phục vụ; availability metric xanh **không phải recovery**.

**Phản chứng:** Nếu admin endpoint vẫn bị deny bởi auth ở chặng sau với điều kiện kiểm soát đáng tin và WAF thay đổi không tạo bypass, đánh giá risk cần bằng chứng đúng, không dựa vào giả định.

**Mitigation ứng viên:** Security/incident commander lập tức khôi phục policy đúng version qua procedure, đồng thời xử lý false-positive WAF rule **hẹp** và bảo toàn incident evidence.

**Không làm:** Giữ WAF disabled chỉ vì dashboard 5xx/403 “đẹp”.

## 24. Năm bài thực hành chọn biện pháp và đo hiệu quả

Các bài sau dùng **dữ liệu giả định**, không chỉ dẫn sửa production. Mọi thao tác trên LB, policy, routes, DNS hay traffic phải có owner/approval/rollback và môi trường đã được phép.

### 24.1. Bài A — Chọn giảm weight hay tăng timeout?

**Tình huống:** Service checkout có hai target groups:

```text
  checkout-v1: 80% routing weight, 8 targets healthy
  checkout-v2: 20% routing weight, 4 targets registered
  checkout-v2: 2/4 targets in zone B hit connect timeout
  client max response deadline: 3 seconds
  failed request trace: LB -> backend B SYN, no SYN-ACK
  unaffected v1 success rate: 99.95%
```

**Hai đề xuất:**

- P1: Tăng timeout gateway từ 3 giây lên 30 giây cho tất cả requests.
- P2: Giảm/loại v2 zone B targets không connect được và chỉ tăng traffic lên **pool đã xác minh đủ capacity/compatible**, có canary.

**Bước phân tích:**

1. SYN không được SYN-ACK là vấn đề transport, chưa có bằng chứng backend handler xử lý chậm; P1 có khả năng chỉ giữ sockets lâu hơn.
2. P2 liên quan trực tiếp selected path bị lỗi, nhưng không chắc an toàn nếu v1 thiếu feature/API/data compatibility.
3. Cần kiểm v2 healthy remaining targets có đủ capacity và sticky sessions không; tổng routing weight không bảo đảm thực request count.
4. Xem LB status source `502/503/504`, target health/cross-zone policy và per-target flow logs.
5. Với canary, đo cả v2 user-visible success và pool v1 p99 sau traffic shift; xác nhận negative routes vẫn đúng.

**Kết luận:** P2 có bằng chứng phù hợp hơn **nếu** pool thay thế đáp ứng correctness/capacity. P1 không được chọn làm mitigation chính; timeout chỉ có thể cân nhắc nếu thực đo response chậm nhưng eventual success và budget cho phép.

### 24.2. Bài B — Tính N-1 capacity và lượng tải cần giảm

**Dữ liệu:**

```text
Peak load                  = 3,600 RPS
AZ A sustainable capacity  = 1,500 RPS
AZ B sustainable capacity  = 1,500 RPS
AZ C sustainable capacity  = 1,500 RPS
AZ B lost completely
```

Khi mất B, capacity còn `1.500 + 1.500 = 3.000 RPS`, thiếu `600 RPS` hoặc **16,67%** nhu cầu. Nếu traffic được re-route đều, A/C phải nhận 1.800 RPS/zone, vượt công suất mỗi zone **20%**. N-1 failover **không đạt điều kiện đủ công suất**.

**Một mitigation giả định:** Nhóm sản phẩm đã cho phép tạm shed load tối đa 700 RPS từ chức năng không thiết yếu, ưu tiên payment và auth, giữ tổng demand khoảng 2.900 RPS. Thay đổi này cần đảm bảo rate control có thể áp theo route/cohort, có consumer signaling (429/503 semantics) và không tác động writes không an toàn. Nếu rate limit làm clients retry mạnh hơn, traffic backend thực có thể vẫn vượt 3.000.

**Điều cần đo:** actual backend attempts/s, request success theo critical route, queue depth, p99, scale capacity và dropped/denied requests; không gọi “thành công” khi backend khỏe nhưng 600 khách hàng bị silent timeout.

### 24.3. Bài C — Retry amplification làm mitigation phản tác dụng

Giả sử hệ thống nhận 800 logical client requests/s. HTTP client retry tối đa 2 lần thêm (3 attempts), gateway retry tối đa 1 lần thêm trên mỗi client attempt (2 upstream attempts). Upper-bound nếu các attempts đều fail và retry policy kích hoạt:

```text
800 requests/s * 3 client attempts * 2 gateway attempts
  = 4,800 backend attempts/s
Amplification factor = 6x
```

Nếu backend capacity là 2.000 attempts/s, retry storm có thể làm vấn đề nặng lên ngay cả khi input 800/s dưới capacity.

**Lựa chọn mitigation:** giảm retry attempts theo owner, deadline-aware backoff/jitter, circuit breaking cho target lỗi và fail-fast khi no healthy backend, nhưng phải tuân idempotency/priority. Không mặc định loại mọi retry: với một transient packet loss nhỏ, bounded retry GET có thể hữu ích.

**Phép kiểm phản chứng:** Nếu backend attempts/s chỉ 900 và 5xx vẫn cao do TLS SAN mismatch, retry amplification không giải thích nguyên nhân. Đọc per-attempt telemetry và selected upstream, không chỉ client request count.

### 24.4. Bài D — SG/NACL: xác định deny đúng chiều trước khi mở policy

```text
A: gateway 10.10.0.15:51234
B: backend 10.20.0.25:8080

Client/GW PCAP:   SYN A -> B, SYN retransmits
Backend PCAP:     SYN arrives, SYN-ACK leaves
Return flow log:  REJECT B:8080 -> A:51234
Policy:           backend subnet NACL egress deny matching return
```

**Bài tập:** Chặng nào cần xem trước?

**Giải:** Forward path A→B đủ tốt để SYN tới B. Trước mắt kiểm **return path** và NACL/stateless policy chính xác tại subnet/hop có REJECT; Security Group inbound đã allow không bảo đảm stateless NACL chiều về.

**Mitigation ứng viên:** Security/network owner sửa đúng egress rule theo least privilege và verified source/destination/ephemeral port policy, hoặc route traffic tới subnet có path tốt nếu được phép. Không đề xuất `ALLOW ALL`.

**Validation:** Sau fix SYN-ACK tới A, ACK hoàn tất, TLS/HTTP 200 theo đúng user route. **Negative test** đảm bảo các nguồn/cổng không được phép vẫn bị reject. Nếu chỉ `ping` thành công thì chưa đủ.

### 24.5. Bài E — DNS rollback và các kết nối cũ

**Tình huống:** `api.example.test` được chuyển từ VIP R1 sang R2. Authoritative TTL cũ 300 giây; ngay sau đổi, operator đặt TTL mới 30 giây và tắt R1, khiến nhiều clients còn cached R1 timeout.

**Phân tích:** Đổi TTL mới không xóa cached record có TTL 300 đã được nhận trước đó. Existing long-lived TCP/HTTP2 connections có thể tồn tại độc lập với DNS TTL. R2 cũng phải đủ certificate/SNI/data/capacity.

**Mitigation ứng viên:** Nếu R1 còn an toàn và route đến stack mới hợp lệ, duy trì R1 endpoint làm drain/forward trong cache expiry window; nếu không, dùng global traffic steering/client retry behavior đã chuẩn bị. Không nói “đợi 30 giây là mọi users chuyển”.

**Validation:** Theo resolver/client locations, A/AAAA, resolved VIP, new vs existing connections, R2 TLS/HTTP success, backlog writes/data consistency. Rollback/cutover plan cần tính negative cache/edge behavior theo thực tế.

## 25. Mẫu biên bản mitigation và validation dựa trên đoạn lỗi

Dưới đây là mẫu **điền giả định**, không phải dữ liệu production thật.

### 25.1. Incident record

```text
INCIDENT ID           : NT-MITIGATION-DEMO-001
Service/module        : NETWORK_TROUBLESHOOTING / checkout API
Severity/customer     : SEV-2 (minh họa); 20% POST checkout timeout
Window UTC            : 2026-12-08T02:10:00Z--02:35:00Z
Client cohort         : ISP A, IPv4, POST /v1/checkout
Client request ID     : req-f83 (trusted ingress-generated)
Transport             : HTTPS TCP/443 -> L7 LB -> TCP/8080 backend
Frontend result       : TLS OK, client HTTP 504 after ~3s
Selected route        : host checkout.example.test, checkout-v2 target B
Affected target       : backend B=10.20.0.25:8080, zone az-b
Capture point A       : Gateway netns eth0, SYN retries captured
Capture point B       : Backend eth0, no SYN seen in verified window
Flow log              : Deny A->B TCP/8080 at policy ID fw-045
Time quality          : Host offset within +/-20ms (minh họa)
Evidence quality      : Captures scoped, drop counters checked
Observed              : SYN does not reach B; policy denies same tuple/time
Inferred              : Firewall rule fw-045 causes connect timeout
Alternative           : A NAT tuple mismatch/capture filters (tested)
Mitigation chosen     : Reroute checkout-v2 from az-b to healthy pool az-c
Preconditions         : az-c capacity 1500 RPS with headroom, API compatible
Security guardrail    : Same auth/WAF/mTLS; forbidden routes remain denied
Data guardrail        : No write to stale replicas; idempotency preserved
Change owner          : Cloud LB owner, approved change CHG-123
Prechange snapshot    : Listener rule version/routing weights preserved
Canary scope          : 1% synthetic/read-safe tests before ramp
Expected result       : connect timeout on failed route declines
Rollback trigger      : p99>1.5s, 5xx>2% or security negative test fails
Postchange observed   : Affected cohort 5xx 20% -> 0.8% (minh họa)
Secondary effect      : az-c CPU 55% -> 70%, under SLO threshold
Unresolved root cause : fw-045 policy introduced in last rollout
Remediation owner     : Security/network team to fix narrow deny
Fix validation        : Positive TCP/TLS/HTTP + unauthorized deny tests
Workaround expiry     : Review at next approved maintenance window
Artifacts handling    : Sanitized logs, scoped PCAP, retention/ACL
```

**Chú ý tính nhất quán:** mẫu ghi backend B *không thấy SYN* và flow log deny đúng forward tuple; khác với tình huống `24.4`, nơi backend đã thấy SYN và return flow bị reject. Không trộn hai bằng chứng để tạo một root cause chung.

### 25.2. Checklist dành cho người phê duyệt

```text
[ ] Impact: exact cohort/path/region and affected user/business SLO
[ ] Evidence: flow, timestamp UTC, request ID, capture point/netns
[ ] First failing boundary: DNS/IP/route/TCP/TLS/L7/backend
[ ] Alternatives considered and falsifying tests recorded
[ ] Action influences that boundary, not unrelated global settings
[ ] Correct resource/account/region/namespace and effective scope
[ ] Security: no TLS/WAF/auth bypass; unauthorized negative tests planned
[ ] Data: idempotency, consistency, session/state compatibility checked
[ ] Capacity: alternate pool/zone/region headroom and quotas checked
[ ] Change owner/approval ID and before-state snapshot captured
[ ] Canary cohort, observation window and control group defined
[ ] Explicit stop/ramp/rollback thresholds agreed
[ ] Postchange user success, p95/p99, gRPC/business outcomes measured
[ ] NAT/conntrack/health/cert/TTL/idle delayed effects monitored
[ ] Residual root cause issue, owner, expiry and handback recorded
[ ] Artifacts redacted and retained with access control
```

### 25.3. Ba cấp kết luận khi báo cáo

| Cấp | Câu có bằng chứng | Chưa được phép suy |
|---|---|---|
| **Observed** | “20% checkout requests trong cohort A nhận 504, LB selected target B, flow log deny A→B:8080.” | “Mọi clients bị chặn bởi cùng rule.” |
| **Inferred** | “Deny trên chặng A→B là nguyên nhân hợp lý; traffic shift khỏi B có thể giảm lỗi.” | “Chắc chắn mọi 504 chỉ do firewall.” |
| **Confirmed** | “Packet/log/rule ID cùng tuple và thời điểm, canary bypass path lỗi phục hồi customer SLO; sửa rule hẹp khôi phục B và giữ negative security tests.” | “Nguyên nhân đã sửa bền vững chỉ vì traffic shift.” |

### 25.4. Mẫu thông báo tác động sau mitigation

```text
Tại 02:25Z, traffic từ cohort checkout-v2 ở AZ-b được điều hướng
sang pool AZ-c đã kiểm capacity/identity/API compatibility.
Client-visible HTTP 504 của cohort giảm từ 20% xuống dưới 1%
trong cửa sổ so sánh được gắn request IDs (số minh họa).
Không thấy vi phạm auth/mTLS negative tests trong scope đã thử.
Policy deny gốc tại chặng A->B vẫn được theo dõi bởi network owner.
Đường tạm thời sẽ chỉ được gỡ khi remediation và re-entry validation đạt.
```

Mẫu thông báo phải nói rõ **phạm vi đã quan sát**. Không dùng “100% recovered” nếu chưa test users/IPv6/regions khác hoặc hệ thống còn phụ thuộc vào workaround có expiry.

## 26. Những sai lầm thường gặp khi chọn và xác minh mitigation

- **“Có HTTP 504 thì cứ tăng timeout.”** 504 có thể do SYN drop, upstream dead, L7 deadline hoặc app queue; tăng timeout có thể làm cạn worker/socket.
- **“Một lần curl 200 là sự cố đã hết.”** Cần đúng client cohort/route/IP family, sample đủ và business correctness.
- **“Rollback luôn tốt hơn failover.”** Rollback có thể không tương thích database schema/identity/data.
- **“Failover luôn tốt hơn rollback.”** Destination có thể thiếu capacity, trust hoặc data consistency.
- **“Đã cô lập được hop là biết root cause.”** Phải phân biệt forward/return path và exact policy/resource.
- **“Không thấy packet là chắc firewall chặn.”** Cần đúng capture point, filter, drop counters, clock và NAT.
- **“Một TCP ACK nghĩa server đã xử lý request.”** ACK xác nhận bytes theo TCP, không xác nhận business commit.
- **“TLS handshake OK ở frontend nghĩa backend TLS OK.”** L7 proxy có upstream leg khác.
- **“DNS authoritative đúng nghĩa mọi clients đã đi đích mới.”** Recursive/JVM/OS caches và connections có thể dùng state cũ.
- **“Giảm TTL sau deploy sẽ xóa cached answers trước đó.”** TTL cũ đã được lưu ở resolvers.
- **“Một bản ghi A đúng nghĩa IPv6 khỏe.”** AAAA/dual-stack có path/route/firewall khác.
- **“Lỗi IPv6 thì tắt IPv6 mọi host.”** Blast radius rất rộng, có thể phá clients đang tốt.
- **“Ping thành công nghĩa HTTP/443 thành công.”** ICMP khác TCP/TLS/HTTP routing/policy.
- **“IP route get chứng minh mọi packet đi đúng route.”** Policy routing/VRF/netns/marks có thể khác.
- **“Firewall deny một chiều có thể sửa bằng mở inbound 0.0.0.0/0.”** Phải xác định tuple và return rules.
- **“Security Group allow nghĩa NACL/UDR cũng allow.”** Các policy khác scope/state.
- **“Chặn ICMPv6 Packet Too Big luôn vô hại.”** PMTUD có thể fail cho IPv6 path.
- **“TLS certificate sai thì tắt hostname verify.”** Đây là security regression, không phải mitigation hợp lệ.
- **“mTLS fail thì chuyển plaintext tạm.”** Có thể vượt qua ranh giới identity/authorization.
- **“WAF 403 giảm sau disable nghĩa fix xong.”** Có thể mở unauthorized access.
- **“LB Active nghĩa target group của route lỗi Healthy.”** L7 rules/pools khác nhau.
- **“Target Ready ở Kubernetes chứng minh Cloud LB chọn được.”** Controller, EndpointSlice, CNI, SG và LB health tách nhau.
- **“Envoy SYNCED nghĩa backend request thành công.”** Data path vẫn có thể lỗi TLS/CNI/HTTP.
- **“Istiod down nghĩa mọi request chết ngay.”** Proxy có thể giữ last-known-good config.
- **“Restart proxy trước khi đo sẽ giúp tìm nguyên nhân.”** Làm mất state và thay đổi nhiều biến.
- **“Một target healthy là đủ để chuyển toàn bộ traffic.”** Cần sustainable capacity và dependencies.
- **“Cross-zone bật nghĩa mọi path cross-zone reachable.”** Firewall/route/return path có thể chặn.
- **“Một zone mất, hai zone còn lại chắc đủ capacity.”** Cần N-1 model và SLO.
- **“DNS TTL bằng thời gian RTO multi-region.”** Existing sessions, caches và app/data readiness thêm delay.
- **“HTTP 200 tại region B nghĩa data recovery thành công.”** Replica có thể stale hoặc không ghi được.
- **“Tăng retry sẽ chữa packet loss mà không tốn tài nguyên.”** Retry amplification/queue collapse có thể nghiêm trọng.
- **“POST timeout nghĩa backend chưa commit.”** Retry có thể gây double transaction.
- **“HTTP/2 status 200 là gRPC success.”** Cần `grpc-status` trailers.
- **“Giảm 5xx bằng cache 200 chắc giải quyết nghiệp vụ.”** Cached data có thể cũ/sai.
- **“Circuit breaker mở là root cause fixed.”** Nó chặn lỗi lan rộng nhưng backend vẫn hỏng.
- **“Rate limit giống firewall deny.”** Application/gateway rate semantics khác network allow.
- **“Conntrack đầy thì flush để giải phóng.”** Mất flow state hợp lệ, kéo theo outage.
- **“Tăng kernel conntrack max luôn an toàn.”** Memory/NAT upstream và policy limits có thể tiếp tục nghẽn.
- **“Canary 1% không thể gây hại.”** Một request write không idempotent hoặc policy bypass vẫn có thể gây hại.
- **“Không cần control group nếu 5xx giảm.”** Traffic mix/deploy khác có thể ảnh hưởng.
- **“Các metric trước/sau không cần cùng mẫu số.”** Retry attempts, active connections, edge rejects và caching làm denominator khác.
- **“5 phút sau change 200 nghĩa đã ổn định.”** DNS TTL, TLS rotation, idle timeout và draining có delayed failures.
- **“Rollback lập tức đưa mọi clients về trước change.”** DNS caches/active connections/Pod lifecycle tồn tại.
- **“Sửa root cause chỉ cần cập nhật config, không cần test security.”** Negative tests và business correctness bắt buộc.
- **“Một biện pháp tạm thời không cần owner/expiry.”** Workaround vô thời hạn làm lỗi tái xuất và khó audit.
- **“Log đầy đủ cần thu Authorization/cookies/PCAP raw.”** Dùng metadata tối thiểu, ACL, redaction và retention.
- **“Thay nhiều thứ cùng lúc giúp nhanh hơn.”** Làm mất khả năng quy nguyên nhân và tăng blast radius.
- **“Không có quyền đổi config thì không thể giúp.”** Có thể thu bằng chứng/read-only metrics, đề xuất phương án/rollback và bàn giao đúng owner.

## 27. Bài tập tự đánh giá có đáp án

### Bài tập 1 — Mitigation khác remediation

Sau khi chuyển traffic tránh AZ lỗi, HTTP success phục hồi nhưng route table tại AZ ấy chưa sửa. Incident đã được remediation hoàn toàn chưa?

**Đáp án:** **Chưa.** Traffic shift là mitigation/containment. Root-cause route vẫn còn, cần owner sửa và xác minh trước khi cho AZ nhận traffic lại.

### Bài tập 2 — Chỉ biết 504

Gateway trả 504 và app backend không có request log. Đề xuất tăng timeout 60 giây có đủ bằng chứng không?

**Đáp án:** Không. Cần selected backend, proxy connect/response flags, packet SYN/SYN-ACK, logging coverage, firewall/route và TLS leg. Tăng timeout khi SYN drop chỉ giữ tài nguyên lâu hơn.

### Bài tập 3 — Điều kiện để rút một target

Một target có TLS errors, 9 targets khác Healthy. Có thể rút target lỗi ngay không?

**Đáp án:** Là ứng viên nếu chứng minh error gắn target đó và các targets khác đủ capacity, giữ data/session/identity compatibility, có draining/canary/rollback. Không thể mặc định vì target lỗi có thể là duy nhất giữ write state.

### Bài tập 4 — DNS cache và TTL

Authoritative DNS đã đổi sang R2, sau đó giảm TTL từ 300 xuống 30 giây. Mọi recursors đã cache R1 sẽ chuyển trong 30 giây không?

**Đáp án:** Không. Existing cache entries có TTL từ trước, applications cũng có cache/long-lived connections riêng. Cần đo resolvers và giữ endpoint cũ trong window nếu an toàn.

### Bài tập 5 — Sai kết luận ở IPv6

IPv4 curl 200, IPv6 SYN timeout; một kỹ sư đề xuất đổi DNS A record. Có hợp lý không?

**Đáp án:** Không dựa trên bằng chứng đó. Kiểm AAAA/IPv6 VIP/route/firewall/neighbor, và chọn mitigation hẹp cho IPv6 path, không đổi A đang khỏe.

### Bài tập 6 — Return path

Backend B thấy SYN và gửi SYN-ACK, client A không nhận; policy stateless ở chiều về REJECT. Chặng cần xử lý trước?

**Đáp án:** **Return path** và rule/route/NACL đúng tuple/chặng. Không chỉnh backend HTTP handler khi TCP còn chưa thiết lập ở client.

### Bài tập 7 — NACL và SG

AWS SG inbound cho phép TCP/8080. Có đủ chứng minh reply packet qua subnet NACL sẽ đi được không?

**Đáp án:** Không. NACL stateless và route/return ports cần được kiểm hai chiều; SG stateful không vô hiệu NACL.

### Bài tập 8 — PMTUD

Small TCP/TLS requests thành công, large responses stalls; tunnel MTU nhỏ và ICMP PTB bị chặn theo flow logs. Biện pháp hợp lý hơn?

**Đáp án:** Đưa traffic qua path tốt hoặc sửa PMTUD/ICMP PTB theo scope tunnel/network owner, kiểm large payload sau fix. Không giảm MTU toàn fleet khi chỉ một overlay path lỗi.

### Bài tập 9 — NAT exhaustion

NAT port allocation failures tăng cùng lúc new outbound TCP connections/s. Nên tăng client retries gấp ba không?

**Đáp án:** Không. Retries tăng áp lực SNAT. Ưu tiên giảm churn/concurrency/retries hoặc mở rộng egress capacity theo owner, theo dõi allocation failures và user outcomes.

### Bài tập 10 — TCP idle reset

Lỗi chỉ xảy ra khi reuse socket sau idle, fresh connection luôn OK. Hành động ưu tiên kiểm?

**Đáp án:** Pool idle lifetime, LB/NAT/proxy idle timeouts, FIN/RST timing và connection reuse. Có thể align pool eviction/keepalive theo owner và retry idempotent có giới hạn; không restart toàn fleet.

### Bài tập 11 — TLS SNI sai

Frontend cert hợp lệ nhưng upstream proxy TLS handshake báo SNI mismatch đến backend. Đổi frontend cert có đúng lớp không?

**Đáp án:** Không. Kiểm/chỉnh upstream SNI/trust/hostname policy đúng TLS leg; không tắt hostname verification.

### Bài tập 12 — Negative security test

Một fix làm HTTP 200 tăng nhưng synthetic unauthorized request cũng trở thành 200. Có thể đánh dấu recovery thành công không?

**Đáp án:** Không. Đây là security regression và rollback/containment trigger, báo security owner. Availability không được “đổi” bằng bỏ authorization.

### Bài tập 13 — LB group sai

`/v1` chạy qua TG-v1 Healthy, còn `/v2` lỗi 503. Một operator xem TG-v1 rồi nói tất cả backends khỏe. Sai ở đâu?

**Đáp án:** L7 routes có target groups khác; phải xem matched rule/selected TG-v2 và health/eligibility đúng pool, không khái quát từ TG-v1.

### Bài tập 14 — Envoy SYNCED

Istio sidecar báo RDS/EDS SYNCED nhưng HTTP 503 khi connect backend; có chứng minh control plane down không?

**Đáp án:** Không. XDS config có thể synced trong khi backend TCP listener, CNI, SG, mTLS hoặc app lỗi. Kiểm selected upstream/transport, không scale Istiod theo phỏng đoán.

### Bài tập 15 — N-1 capacity

Peak demand 3.000 RPS, mỗi AZ có sustainable capacity 1.200 RPS, ba AZ. Mất một AZ, thiếu bao nhiêu?

**Đáp án:** Hai AZ còn **2.400 RPS**, thiếu **600 RPS = 20%** demand. Health checks vẫn có thể xanh; cần reduce load hoặc thêm pre-warmed capacity an toàn.

### Bài tập 16 — Retry amplification

Client 800 logical requests/s, tối đa 3 attempts/client, gateway tối đa 2 attempts/each client attempt. Maximum backend attempts/s?

**Đáp án:** `800×3×2 = 4.800 attempts/s` nếu tất cả attempts kích hoạt đầy đủ; 6× amplification. Cần retry budget, capacity và idempotency.

### Bài tập 17 — POST timeout rồi backend commit

Caller nhận timeout, server có transaction commit nhưng không gửi response kịp. Client có nên retry POST ngay không?

**Đáp án:** Không mặc định. Kiểm idempotency contract, transaction outcome/deduplication key, status reconciliation và retry safety để tránh ghi lặp.

### Bài tập 18 — Circuit breaker

Circuit breaker mở làm tổng timeout giảm, nhưng backend bị cô lập vẫn không thể kết nối. Root cause đã hết chưa?

**Đáp án:** Chưa. Đây là mitigation chống lan truyền lỗi. Cần remediation cho backend/path và half-open/reentry test trước khi đóng breaker.

### Bài tập 19 — Canary success metric

Canary chỉ kiểm `GET /ready → 200` sau sửa policy; payment POST vẫn bị 504. Có đạt validation không?

**Đáp án:** Không. Test phải gồm **đúng affected route/method/source/identity**, TLS/HTTP/gRPC, business correctness và negative security tests; health endpoint 200 chưa đủ.

### Bài tập 20 — Control group

Cohort A 5xx giảm từ 30% xuống 2% sau mitigation, nhưng cùng lúc một backend khác cũng được deploy. Có thể tuyên bố thay đổi của bạn chắc chắn gây hiệu quả không?

**Đáp án:** Chưa tuyệt đối. Cần control group, selected target/request IDs, same denominators, timeline và loại trừ concurrent changes. Có thể báo observed improvement, causal attribution đang cần chứng minh.

### Bài tập 21 — Draining

Rút backend khỏi LB nhưng gRPC stream cũ vẫn đi backend ấy một thời gian. Có chắc config rollback không có hiệu lực?

**Đáp án:** Không. Existing connections/streams và draining có thể tiếp tục, tùy LB/proxy. Kiểm new connections/requests và effective selected target riêng, cùng graceful shutdown window.

### Bài tập 22 — Multi-region DNS

Region R2 trả HTTP 200 cho health nhưng dữ liệu chỉ là read replica chưa promote. Có thể chuyển mọi payment writes sang R2 không?

**Đáp án:** Không. Cần data ownership, transaction consistency, replication lag, promotion, identity/authorization và region capacity được xác minh. Network reachability không bảo đảm business readiness.

### Bài tập 23 — Rollback trigger

Sau traffic shift, original cohort 5xx giảm, nhưng AZ nhận traffic CPU 98%, p99 tăng và unauthorized test pass sai. Có rollback không?

**Đáp án:** **Có theo guardrail đã đặt**, đặc biệt security negative test fail. Dừng rollout/rollback hoặc dùng containment được owner duyệt; không giữ vì original 5xx đã giảm.

### Bài tập 24 — Kết thúc mitigation

Traffic đã ổn 20 phút, root-cause firewall rule chưa được sửa, không có owner/expiry. Có thể đóng toàn bộ incident và xóa follow-up không?

**Đáp án:** Không. Có thể báo customer impact tạm thời được giảm trong observed window, nhưng workaround có residual risk. Ghi remediation owner, re-entry criteria, expiry, capacity/security tests và cửa sổ theo dõi đủ lâu.

## 28. Tổng kết: chọn đúng đoạn hỏng, đổi hẹp, xác minh nhiều lớp

```mermaid
flowchart TD
  A["Xác định request/cohort lỗi"] --> B["Khoanh first failing boundary<br/>DNS/IP/route/TCP/TLS/L7/backend"]
  B --> C["Chứng cứ >= 2 nguồn<br/>logs/metrics/PCAP/traces"]
  C --> D{"Phương án có đúng đoạn lỗi?"}
  D -->|Không| E["Không đổi rộng, thu thêm bằng chứng"]
  D -->|Có| F{"Security, data, capacity<br/>và owner/rollback đạt?"}
  F -->|Không| G["Chọn phương án ít hại hơn<br/>hoặc containment đã duyệt"]
  F -->|Có| H["Canary hẹp / một biến<br/>baseline và control group"]
  H --> I{"Client SLO + business<br/>+ negative security tests đạt?"}
  I -->|Không| J["Dừng / rollback / đánh giá lại"]
  I -->|Có| K["Ramp có quan sát đủ thời gian"]
  K --> L["Mitigation confirmed in scope<br/>root cause issue còn mở nếu chưa sửa"]
  L --> M["Remediation và re-entry validation<br/>gỡ workaround có kiểm soát"]
```

**Sáu nguyên tắc vận dụng thực tế:**

1. **Đi theo gói tin và request thật.** DNS, TCP SYN/SYN-ACK, TLS alert, L7 route, target logs và status source giúp chỉ ra *đoạn đầu tiên thất bại*, không chỉ triệu chứng cuối.
2. **Mitigation không nhất thiết sửa root cause.** Traffic shift, rate-limit hoặc circuit breaker giảm hại nhưng cần owner, expiry và remediation plan.
3. **Hẹp hơn thường an toàn hơn.** Ưu tiên một target/group/cohort/policy entry được xác minh thay vì DNS/firewall/retry/timeouts toàn hệ thống.
4. **Bảo vệ security và correctness.** Không bỏ TLS/mTLS/WAF/auth; không chuyển write sang replica chưa sẵn sàng; không retry non-idempotent blindly.
5. **Có baseline/canary/rollback và đủ thời gian quan sát.** Lỗi có thể tái diễn sau DNS TTL, conntrack idle, cert rotation, scaling hoặc draining.
6. **Phục hồi phải được đo tại phía người dùng.** HTTP 200 của health endpoint chưa đủ; kiểm client-visible success, p95/p99, saturation, data integrity, gRPC status và các negative tests.

**Kết luận:** Để **chọn biện pháp giảm ảnh hưởng dựa trên đoạn đường đã khoanh vùng**, hãy giữ chuỗi quyết định **triệu chứng và request cụ thể → bằng chứng tại từng hop → đoạn lỗi và phản chứng → lựa chọn giảm ảnh hưởng hẹp, có capacity/an ninh và quyền phê duyệt → canary/rollback → xác minh end-to-end → remediation lâu dài**. Khi chưa có chứng cứ đủ, thu thập thêm dữ liệu và bảo toàn hiện trường thay vì thay đổi tùy tiện; **không sửa cấu hình theo phỏng đoán**.











