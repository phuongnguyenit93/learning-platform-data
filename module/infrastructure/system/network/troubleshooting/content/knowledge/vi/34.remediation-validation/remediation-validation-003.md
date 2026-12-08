# Phân biệt phục hồi tạm thời với sửa nguyên nhân gốc

Một dịch vụ thanh toán báo `HTTP 504` liên tục. Kỹ sư khởi động lại reverse proxy, các yêu cầu mới trả `HTTP 200` và dashboard chuyển xanh. Sự cố đã được sửa chưa? **Chưa đủ bằng chứng.** Restart có thể làm rỗng bảng connection, tái tạo kết nối tới backend khỏe, xóa một hàng đợi quá tải hoặc tạm tránh một tiến trình lỗi; nguyên nhân ban đầu như **route trả về bất đối xứng, NAT conntrack cạn, DNS stale, backend không xử lý request, sai TCP MSS hoặc TLS certificate sắp hết hạn** vẫn còn. Khi lưu lượng hoặc thời điểm chuyển tuyến lặp lại, dịch vụ có thể lỗi tiếp.

Ngược lại, không phải lúc nào người trực ca cũng nên trì hoãn phục hồi cho tới khi xác định được nguyên nhân gốc. Trong sự cố lớn, **giảm tác động ngay** bằng rollback, chuyển traffic sang tuyến khỏe hoặc ngừng một tính năng mới có thể là quyết định đúng. Điều bắt buộc là **ghi rõ đó là biện pháp khôi phục/giảm thiểu**, theo dõi giới hạn, giữ bằng chứng và tiếp tục điều tra, thay vì tuyên bố «đã xử lý triệt để» từ một phép thử thành công.

Bài học thuộc chương **Khắc phục và xác minh** của mô-đun **NETWORK_TROUBLESHOOTING**. Mô-đun rèn quy trình chẩn đoán lỗi mạng từ triệu chứng/phạm vi tới DNS, IP, routing, TCP, TLS và HTTP, sử dụng đo đạc, packet capture và log để khoanh vùng nguyên nhân **thay vì đổi cấu hình theo phỏng đoán**. Bài này tập trung trả lời ba câu hỏi độc lập:

1. **Hệ thống đã phục vụ được ai, tại đâu, từ lúc nào?** Đây là đánh giá trạng thái phục hồi.
2. **Cơ chế nào thực sự tạo ra lỗi và bằng chứng có đủ thuyết phục không?** Đây là điều tra nguyên nhân.
3. **Thay đổi nào loại bỏ cơ chế đó, với tiêu chí kiểm chứng và phương án quay lui rõ ràng?** Đây là sửa gốc và xác minh bền vững.

> **An toàn vận hành:** Các IP/hostnames, sự kiện, metric và timestamps trong bài là **ví dụ giả định**. Dải `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` dành cho tài liệu. Không thực thi restart, flush conntrack, đổi route/BGP, xóa cache DNS, tắt firewall/WAF, thay timeout, thay MTU, scale toàn cụm hoặc sửa certificate trên production chỉ để kiểm thử bài học. Phép đo, canary và thay đổi thật cần **đúng quyền, chủ sở hữu, phê duyệt, giới hạn ảnh hưởng và rollback**. Mỗi lệnh đọc-only cũng cần xem tác động, quyền và dữ liệu nhạy cảm.

## 1. Mục tiêu học tập và tiêu chí phân biệt

Sau bài này, bạn có thể:

1. Phân biệt **mitigation (giảm thiểu)**, **workaround (đường tránh)**, **service restoration (phục hồi dịch vụ)**, **root-cause remediation (sửa cơ chế gốc)**, **corrective action** và **preventive action**.
2. Diễn giải **triệu chứng → cơ chế lỗi → yếu tố góp phần → nguyên nhân gốc có bằng chứng → thay đổi → kiểm chứng** mà không quy toàn bộ sự cố cho một nhãn chung như «mạng chập chờn».
3. Viết tiêu chí phục hồi **tại đúng client/route/IP family/protocol/request size**, không chỉ dựa vào chữ `UP`, ping hoặc một health check.
4. Nhận diện **false recovery** do cache, retry, failover, tự hồi phục, routing convergence, DNS TTL, session recreation hoặc thiếu coverage telemetry.
5. Lập kế hoạch canary/rollback và đối chứng thay đổi, nêu rõ các biến không được kiểm soát.
6. Xác minh **DNS, IP/routing, NAT/firewall, TCP, TLS, HTTP/gRPC, ứng dụng và dependency** theo dữ liệu hai chiều.
7. Đo hiệu quả thay đổi bằng **SLI/SLO, error rate, p95/p99, packet drops, retransmissions, connection state** và thời gian theo dõi ổn định.
8. Đóng incident theo **trạng thái thực**, không che các giả thuyết chưa xác minh hoặc tác động bảo mật do biện pháp tạm.

**Quy tắc:** «Hết triệu chứng» là **quan sát trạng thái**. «Đã sửa gốc» là **khẳng định nhân quả**, đòi thêm chứng cứ phù hợp.

## 2. Bộ thuật ngữ: phục hồi, giảm thiểu và sửa gốc

| Thuật ngữ | Mục tiêu | Ví dụ mạng | Trạng thái nên báo |
| --- | --- | --- | --- |
| **Mitigation / containment** | Giảm nhanh phạm vi/tác động | Giới hạn traffic xấu, tạm ngừng route tính năng gây quá tải theo phê duyệt | `IMPACT_REDUCED` |
| **Workaround** | Đi vòng cơ chế lỗi nhưng chưa loại bỏ nó | Client dùng tuyến VPN phụ hoặc backend pool khác | `WORKAROUND_ACTIVE` |
| **Service restoration** | Khôi phục giao dịch trong phạm vi định nghĩa | Rollback thay đổi LB khiến TLS/HTTP hoạt động lại | `SERVICE_RESTORED` |
| **Remediation** | Loại bỏ hoặc sửa cơ chế gây lỗi đã xác minh | Sửa routing policy trả về đúng prefix thay vì chỉ failover | `FIX_APPLIED_PENDING_VALIDATION` |
| **Root-cause validation** | Kiểm bằng chứng rằng cơ chế lỗi không còn | Mô phỏng điều kiện failover/route trước đó trong cửa sổ được phép | `FIX_VALIDATED` |
| **Prevention / hardening** | Giảm xác suất hoặc giới hạn tác động tái diễn | Alert cho NAT table saturation, test route policy trong CI/lab | `FOLLOW_UP_ACTION` |
| **Rollback** | Trả thay đổi về cấu hình/phiên bản trước theo kế hoạch | Revert rule/canary nếu error rate vượt ngưỡng | `ROLLED_BACK` |

Các tên trạng thái trên **minh họa cho báo cáo**, không phải chuẩn bắt buộc của công cụ quản lý incident. Trong thực tế, nhiều tổ chức chỉ dùng «Mitigated», «Resolved», «Monitoring» hoặc «Postmortem pending». Điều quan trọng là ghi rõ **điều gì đã phục hồi và điều gì vẫn chưa được chứng minh**.

### 2.1. Biện pháp tạm vẫn có thể là hành động đúng

Ví dụ tuyến chính có lỗi nhưng tuyến phụ khỏe, chuyển traffic theo kế hoạch HA làm SLO được bảo vệ. Đó có thể là **mitigation hoàn toàn hợp lệ**, thậm chí là thiết kế chống lỗi mong muốn. Nhưng nếu tuyến chính vẫn sai BGP advertisement, **failover không sửa cấu hình gốc của tuyến chính**. Kết thúc incident phục vụ khách hàng có thể diễn ra **trước** khi corrective action được triển khai.

**Không phải mọi sự cố đều có một «root cause» duy nhất.** Một outage có thể cần đồng thời: (a) một route cụ thể hơn đi nhầm; (b) thiếu kiểm thử đường trả về trong quy trình change; (c) alert chỉ quan sát TCP connect từ trong VPC; (d) retry storm khuếch đại lỗi. Báo cáo tốt phân biệt **trigger**, **technical failure mechanism**, **contributing factors** và **detectability gaps** thay vì ép một thủ phạm.

### 2.2. «Đã khắc phục» có hai nghĩa cần tách

- **Operationally restored:** Với một phạm vi client/path/transaction, dịch vụ đã đáp ứng trở lại trong cửa sổ quan sát và biện pháp tạm được biết. Có thể đóng kênh ứng cứu khẩn nếu chính sách cho phép, nhưng mở follow-up.
- **Root cause corrected and validated:** Có bằng chứng cơ chế từng tạo lỗi đã được loại bỏ, và phép kiểm **bao phủ điều kiện kích hoạt, đường đi/đường về và an toàn** cho kết quả mong đợi. Không có nghĩa đảm bảo lỗi không bao giờ tái diễn trên mọi môi trường.

### 2.3. Phục hồi và độ bền phục hồi không giống nhau

~~~text
14:00   Incident: 40% TCP connect timeout
14:04   Roll back LB listener change → new requests pass
14:05   Incident impact giảm nhưng 2 AZ chưa được kiểm
14:10   External affected client probes TCP/TLS/HTTP pass
14:40   Monitoring ổn định qua window có traffic thực
15:00   Root-cause investigation còn mở:
        listener default cert/SNI rule + change test gap
Ngày sau Corrective change và regression tests được phê duyệt
~~~

Phần «Ngày sau» không phải tiến trình tự động phải xảy ra trong bài; nó minh họa **work item tiếp theo có chủ sở hữu**. Không tuyên bố một root-cause fix đã được làm nếu mới xác minh rollback phục hồi traffic.

## 3. Chuỗi nhân quả: từ triệu chứng tới nguyên nhân có thể kiểm

Một sự cố nên được mô tả bằng **chuỗi sự kiện có thể đo**, không chỉ nhãn sự cố.

~~~mermaid
flowchart LR
    C["Thay đổi / điều kiện kích hoạt\nroute, load, cert, failover"] --> M["Cơ chế lỗi\nforward/return, state, timeout"]
    M --> P["Gói/request không tiến triển\nSYN, TLS, HTTP, dependency"]
    P --> U["Tác động khách hàng\ntimeout, 5xx, latency"]
    A["Giới hạn quan sát\nsampling, thiếu node/IPv6"] -. "Che hoặc làm chậm phát hiện" .-> U
    R["Biện pháp tạm\nrollback, reroute, drain"] -. "Cắt đường gây tác động" .-> M
    F["Sửa nguyên nhân gốc\nroute rule, code/policy, tests"] --> M
~~~

Ví dụ một dòng giả thuyết kiểm được:

> «Sau khi thêm static route `10.20.2.0/24` tới appliance C, SYN-ACK từ backend `10.20.2.80` trả về client `10.10.1.25` không đi qua VPN gateway có firewall state. Client connect timeout. Rút traffic tạm sang đường dự phòng làm phiên mới thành công, nhưng route policy sai vẫn tồn tại khi quay về C».

Để gọi đây là root cause, phải có **route lookup thực, packet/flow observations hai chiều, time correlation** và bằng chứng route mới thực sự chọn C. Một route đổi **cùng thời điểm** outage chưa đủ; còn có ACL, NAT state và LB target changes có thể tác động.

### 3.1. Bằng chứng cho từng mắt xích

| Mắt xích | Loại chứng cứ cần | Phát biểu không đủ |
| --- | --- | --- |
| **Trigger** | Change ID, diff, thời gian deployment, BGP/route/health events | «Lúc ấy có deploy» |
| **Cơ chế** | Effective route, NAT mapping, firewall state, TLS validation, TCP Seq/Ack | «VPN xanh/đỏ» |
| **Tác động** | Client error/SLO/attempt logs, request IDs, ảnh hưởng zone/client | «Dashboard có một điểm đỏ» |
| **Giảm thiểu** | Before/after đúng source/transaction, thời gian triển khai, các biến thay đổi khác | «Restart xong thấy một ping OK» |
| **Sửa gốc** | Change nhắm đúng cơ chế, có phản chứng/hồi quy/tái thử điều kiện trigger | «Đã tăng timeout» |
| **Độ bền** | Theo dõi tải/failover/GC/TTL/route convergence theo chu kỳ rủi ro | «5 phút không có lỗi log» |

### 3.2. «Five whys» không thay bằng chứng mạng

Có thể hỏi «Tại sao client timeout? → SYN-ACK không về → return route sai → route policy ưu tiên prefix /24 → change review không có bidirectional test». Nhưng mỗi dấu `→` cần được **kiểm bằng facts** hoặc ghi là hypothesis. Nếu app gọi DB timeout vì connection pool exhausted, hỏi tiếp **vì sao pool cạn**: DB slow, leak, retry storm hay connection limit. «Do thiết kế kém» là kết luận quá trừu tượng nếu không chỉ ra điều kiện, cơ chế và phép kiểm.

## 4. Timeline phục hồi: phân biệt tương quan và tác động của một thay đổi

Khi nhiều hành động liên tiếp xảy ra, rất dễ gán thành công cho hành động gần nhất. Ví dụ 14:02 restart proxy, 14:03 BGP tự hội tụ, 14:04 traffic phục hồi: **không có bằng chứng restart là nguyên nhân phục hồi** nếu không ghép route/BGP/connection events.

### 4.1. Bảng timeline đủ để điều tra nhân quả

| Thời điểm giả định | Thực tế đo được | Hành động | Cần loại trừ |
| --- | --- | --- | --- |
| **10:00:00** | Client site A TCP timeouts tăng | Chưa | DNS/IP/path/client selection |
| **10:01:00** | Cloud BGP neighbor flaps | Chưa | Có liên quan tới prefix đích/đường về không? |
| **10:02:00** | Proxy queue lớn | Restart proxy (được duyệt) | Có reset sessions và giảm tải tạm thời? |
| **10:02:45** | Proxy new requests bắt đầu pass | Không | BGP cũng vừa converged? |
| **10:05:00** | External probes HTTP/200 | Không | Chỉ một source/zone hay tất cả affected paths? |
| **10:15:00** | Traffic thực trở lại mức baseline | Không | Mất log ở thời điểm tắc? |
| **Ngày kế tiếp** | Controlled lab reproduces route mismatch | Fix policy theo change | Test cả chiều đi và về sau fix |

**Cần giữ thứ tự và độ bất định thời gian.** NTP skew, log ingest delay, scrape interval 60s và flow log aggregation có thể khiến sự kiện trông sai thứ tự. Dùng event time, clock offsets và packet anchors; không dựng nhân quả từ thứ tự UI dashboard một cách máy móc.

### 4.2. Điểm đổi và biến nhiễu

Nếu sau restart có **giảm tải, DNS TTL hết hạn, auto-healing thay backend, cert được cache lại hoặc congestion tự tan**, kết quả trước/sau bị **confounded**. Một canary với traffic tương đương hoặc phép thử trigger trong lab giúp củng cố kết luận. Không cố đưa sự cố trở lại production chỉ để tạo A/B test nếu rủi ro không chấp nhận được.

### 4.3. Thời điểm quan sát khác thời điểm xảy ra

- **Metric scrape time** có thể cách sự kiện hàng chục giây.
- **Log ingestion time** có thể muộn hơn event vài phút.
- **Trace sampling** có thể bỏ hẳn request lỗi.
- **Flow log** có thể tổng hợp cả phút và chỉ ghi ở ENI/zone cụ thể.
- **Packet capture** có thể bắt sau khi biến cố đã kết thúc hoặc rơi packet vì filter/drops.

Do đó, một khoảng «không có lỗi» chỉ có ý nghĩa trong **population và coverage được đo**, không phải phủ định mọi lỗi.

## 5. Phân loại triệu chứng và cơ chế trên từng lớp mạng

**Không có một «thao tác fix mạng» dùng cho mọi timeout.** Cùng một lỗi ngoài client có thể bắt nguồn ở DNS, một chiều TCP, TLS authentication, HTTP proxy hoặc downstream application.

| Lớp / triệu chứng | Biện pháp tạm có thể gặp | Cơ chế gốc cần kiểm | Xác minh một thay đổi gốc |
| --- | --- | --- | --- |
| **DNS SERVFAIL/NXDOMAIN** | Dùng resolver phụ, bypass một cache hỏng theo quy trình | Zone/record sai, forwarding loop, resolver overload, negative caching | Correct answers từ **các resolvers/regions và TTL** liên quan; theo dõi sau cache expiry |
| **IP/routing blackhole** | Failover sang tunnel/route dự phòng | Static route sai, missing BGP prefix, VRF/PBR, next hop unreachable | Effective FIB hai chiều qua trigger/change và sau convergence |
| **Firewall/NACL deny** | Route traffic qua permitted path | Sai source CIDR, stateless reply ephemeral, wrong zone/policy order | Exact 5-tuple allowed **và** unauthorized sources vẫn denied |
| **NAT/conntrack cạn** | Drain/restart để tạo state mới hoặc giảm tải hợp lệ | Session leak, timeout mismatch, port exhaustion, retry storm, capacity | Session utilization ổn dưới sustained load, không cần reset lặp lại |
| **TCP retransmission** | Chuyển sang tuyến khỏe | Loss/congestion, asymmetric return, PMTU, receiver window/backpressure | Seq/Ack, retransmits, RTT, drops và end-to-end requests dưới cùng traffic profile |
| **TLS handshake fail** | Rollback certificate/route mới | SAN/SNI/CA, missing chain, expired cert, mTLS trust, LB listener | Verify TLS với FQDN thật, client trust store/ALPN và cert renewal path |
| **HTTP 502/503/504** | Drain backend xấu, rollback deploy hoặc giảm concurrency | Target health, proxy timeout, thread/DB pool, external dependency | Request/response logs và traces khớp backend; latency/errors khi traffic trở lại |
| **gRPC deadline** | Retry với ngân sách kiểm soát / tạm chuyển instance khỏe | HTTP/2 flow control, server blocking, downstream latency, deadline propagation | Per-method end-to-end deadline, streaming longevity, upstream health |
| **IPv6-only outage** | Giữ traffic IPv4 tạm nếu sản phẩm cho phép | AAAA stale, ::/0 route, IPv6 firewall, ICMPv6 PTB | Probe `-4` và `-6` riêng từ affected sources; không tắt v6 là «sửa» |

Các cột là **khả năng**, không phải khuyến nghị triển khai ngay. Ví dụ thay resolver không đúng nếu mọi clients đều nhận record chính xác nhưng TLS SNI bị sai; thêm NAT capacity không sửa route bất đối xứng; tăng timeout có thể làm lỗi bị phát hiện muộn và giữ threads/sockets lâu hơn.

### 5.1. Chẩn đoán từ vị trí gói dừng

~~~text
Client A → DNS resolver → LB frontend → firewall/VPN/cloud route
                                      → backend socket → app handler
                                                        → dependency

Return: dependency → backend response → LB → client A
~~~

Một **SYN không tới backend** khác **SYN tới, SYN-ACK mất trên đường về**; khác **TCP kết nối nhưng TLS reject**; và khác **TLS thành công, backend gọi DB chậm**. Biện pháp «restart gateway» có thể tác động tất cả các trường hợp theo nhiều cơ chế, nên **kết quả sau restart không chỉ định được root cause**.

## 6. Phục hồi giả và những chỉ số dễ gây hiểu nhầm

Một tín hiệu khỏe thường trả lời một câu hỏi hẹp. Muốn nói «đã phục hồi cho người dùng», cần xác minh **đường và giao dịch mà họ thực sự sử dụng**.

### 6.1. So sánh bằng chứng

| Tín hiệu xanh | Điều chứng minh | Điều chưa chứng minh |
| --- | --- | --- |
| Link/interface `UP` | Interface đang có trạng thái operational theo nguồn đo | BGP/FIB/return route/TCP/TLS/HTTP đều khỏe |
| IKE/Child SA `established` | Peer thương lượng SA thành công ở mức đó | Selectors bao phủ flow, ESP data và reply qua tunnel |
| BGP `Established` | Adjacency BGP hoạt động | Prefix đúng đã được selected/imported vào effective route |
| ICMP Echo reply | Probe ICMP từ source đó được nhận phản hồi | TCP/443, TLS cert, payload lớn, mọi IP family khỏe |
| TCP `ESTABLISHED` | Một TCP handshake hoàn tất | Request body đã đọc, TLS/HTTP response được gửi |
| TLS handshake completed | TLS với endpoint/cert/config đó thành công | Backend app/DB khỏe, các client trust stores đều tin |
| Health check HTTP 200 | Endpoint/route health đã đáp ứng từ đúng vantage | Business transaction, streaming, dependency và tải thật |
| Một `curl` thành công | Một transaction cụ thể trong thời điểm và đường đó | Phạm vi khách hàng toàn cầu hồi phục |
| Dashboard error rate về 0 | Metric/source theo nhịp và scope đang không thấy lỗi | Không có lỗi trong sample bị bỏ, những vùng khác hoặc trước HTTP |
| Restart làm lỗi hết | Hành động có tương quan với phục hồi | Cơ chế lỗi là memory leak/connection state hay route tự hội tụ |

### 6.2. Cạm bẫy «một request thành công»

Giả sử lỗi chỉ xuất hiện sau khi **NAT giữ 50.000 sessions**, hoặc khi DNS cache hết TTL, hoặc sau failover BGP, hoặc ở **zone C** chiếm 1% lưu lượng. Một request thành công ngay sau restart có thể thử **đường lạnh với state trống**; nó không kiểm các điều kiện làm lỗi xuất hiện. Một endpoint `/health` trả 200 vì không gọi database; user transaction `POST /orders` vẫn timeout. **Chọn phép kiểm phải kích hoạt/đi qua cơ chế liên quan** mà không đặt khách hàng vào rủi ro.

### 6.3. «Không thấy lỗi» vì ít traffic

Khi outage kéo traffic về 0, counter failures cũng có thể về 0; điều này **không phải phục hồi**. Báo cáo error rate luôn kèm **denominator, request volume, per-source/zone breakdown**.

~~~text
Window A: 1000 requests, 100 failed → 10% failure
Window B:    0 requests,   0 failed → rate không xác định
Window C: 1000 requests,   0 failed → 0% failure
~~~

Đừng hiển thị Window B thành 100% availability mà không chú thích «không có quan sát». Mất logs khi collector/network outage cũng có thể tạo khoảng trống y hệt; xem `up`/target discovery, ingestion lag và telemetry dropped counters.

### 6.4. Thời gian chờ và retry có thể che triệu chứng

- **Tăng client timeout:** Có thể giảm số lần `deadline exceeded` nhưng tăng p99, thread occupancy và thời gian người dùng phải chờ; server vẫn bị nghẽn.
- **Retry tự động:** Có thể phục hồi một operation nhưng tạo **nhiều failed attempts**, tăng tải lên thiết bị lỗi; cần retry budget, exponential backoff/jitter, idempotency.
- **Circuit breaker:** Giảm cascade failure, nhưng user vẫn có thể nhận fallback/stale response; cần đo functional correctness.
- **Caching:** Giảm yêu cầu tới backend lỗi, nhưng cache miss/TTL hết lại tái hiện lỗi; kiểm stale-data policy và invalidation.
- **Connection pool reset:** Có thể loại bỏ pooled connections stale; root cause có thể là idle timeout mismatch của LB/NAT.

**Thay đổi symptom không tự làm thay đổi cơ chế.** Ví dụ trả HTTP 200 với dữ liệu stale có thể đáp ứng một «availability SLI» kỹ thuật nhưng vi phạm **nghiệp vụ thanh toán**; acceptance cần xét correctness.

## 7. Routing, BGP và VPN: failover khác sửa đường đi sai

### 7.1. Ví dụ mất chiều phản hồi

Client `10.10.1.25:52000` gọi backend `10.20.2.80:443` qua site-to-site VPN:

~~~text
Forward:
  10.10.1.25:52000 → Tunnel-A → 10.20.2.80:443  (SYN tới backend)

Return expected:
  10.20.2.80:443 → Tunnel-A → 10.10.1.25:52000

Return observed:
  10.20.2.80:443 → Firewall-C (route more-specific) → DROP

Client:
  TCP connect timeout dù VPN Tunnel-A status UP.
~~~

Chuyển traffic tạm qua Tunnel-B hoặc firewall path mới có thể khôi phục kết nối. **Root cause** vẫn cần điều tra route priority/propagation, NAT session ownership và firewall state của path A/C.

### 7.2. Một phép đo route đúng câu hỏi

~~~bash
# Các lệnh đọc-only trên Linux đúng host/namespace/VRF:
date -Is
ip -4 route show table all
ip -4 rule show
ip -4 route get 10.20.2.80

# Trên backend kiểm destination của reply:
ip -4 route get 10.10.1.25
~~~

Nếu có SNAT, backend thấy nguồn **`172.30.10.25`** và reply phải route về **translated source**, không chỉ nguồn gốc:

~~~bash
ip -4 route get 172.30.10.25
~~~

Lưu ý route lookup của guest có thể chỉ thấy default cloud gateway; cần kiểm **effective subnet/VPC/VNet route, TGW/attachment/UDR, PBR/VRF và BGP selected route** tại dataplane thật. Một `ip route get` thành công trên VM không đủ chứng minh cloud VPN attachment đưa reply đúng peer.

### 7.3. Khi nào gọi routing remediation là đủ?

1. Có **bằng chứng** route thật đã chọn next hop sai hoặc thiếu prefix đúng **tại thời điểm lỗi**.
2. Change được đề xuất chỉnh **đúng policy/route propagation/priority**, không tạo default route quá rộng làm lộ traffic.
3. Kiểm **forward và return FIB**, NAT/stateful appliance, IPv4/IPv6 tương ứng, ECMP/HA nếu đó là trigger.
4. Dùng **client/source bị ảnh hưởng** thực hiện TCP/TLS/HTTP transaction, không chỉ ping từ router.
5. Theo dõi sau route convergence và dưới traffic/tải/tình huống failover liên quan; giữ rollback.

### 7.4. Những trigger dễ bị bỏ sót

- **BGP flap/reconvergence:** old sessions có thể đứt dù new sessions khỏe; một lần failover không chứng minh route policy gốc đã sửa.
- **ECMP hashing:** chỉ một nhóm 5-tuples đi qua next hop lỗi; probe với một source port có thể luôn chọn path khỏe.
- **Policy routing/VRF:** probe từ gateway-local source có thể khác forwarded LAN source.
- **Route import/advertise:** BGP peer established nhưng cloud subnet không nhận prefix, hoặc prefix /24 ưu tiên hơn /16.
- **Asymmetric stateful firewall:** flow đi và về qua firewall khác không có conntrack/NAT mapping.
- **Overlay/underlay:** IPsec peers reachable nhưng inner selectors hoặc tunnel MTU không phù hợp.

Nếu chỉ chuyển tuyến và chặn traffic vào đường lỗi, báo đúng **mitigation by reroute**; đừng đóng corrective ticket sửa route/failover ở path cũ khi chưa có validation.

## 8. DNS: cache bypass có thể khôi phục nhưng zone vẫn sai

DNS gây nhiều «sửa xong rồi» giả vì **record, resolver cache, negative cache, split-horizon, TTL và client pinning** không thay đổi đồng thời.

### 8.1. Ví dụ record sai rồi hết cache

~~~text
FQDN: api.example.test
Authoritative A expected: 203.0.113.20
Bad cached A at resolver R1: 203.0.113.21 (retired frontend)
Resolver R2: 203.0.113.20

Client-A uses R1 → TCP timeout
Client-B uses R2 → HTTPS/200
Operator changes local resolver from R1 to R2 → Client-A works
~~~

Việc Client-A hoạt động khi dùng R2 chứng minh **đường dùng resolver R2** khỏe tại thời điểm test; không chứng minh R1 hết stale cache, không chứng minh authoritative record không sai hay tất cả clients dùng R2. Nếu public DNS còn AAAA trỏ IPv6 frontend lỗi, IPv4 pass cũng chưa đủ.

### 8.2. Kiểm riêng authoritative, recursive và client

~~~bash
# Ví dụ các lệnh đọc DNS; thay DNS names/resolvers được phép:
dig +time=2 +tries=1 api.example.test A
dig +time=2 +tries=1 api.example.test AAAA
dig +time=2 +tries=1 @192.0.2.53 api.example.test A
dig +time=2 +tries=1 @192.0.2.54 api.example.test A
~~~

`dig` có thể không cài, một số resolver không cho truy vấn từ network đó. Kết quả `dig @resolver` không tự là thứ **ứng dụng** đã nhận nếu OS/JVM/browser cache hoặc DoH/proxy dùng resolver khác. Ghi **client source, queried resolver, answer, TTL, timestamp, DNSSEC/negative response nếu liên quan**, và đối chiếu actual destination IP của TCP connection. Không dùng «flush DNS cache tất cả clients» làm giải pháp thường trực.

### 8.3. Corrective change và thời gian xác minh

Với DNS, root cause fix có thể là **zone data/automation/provisioning** sai, resolver forwarding loop, split-horizon mapping sai hoặc TTL quá lớn so với vòng quay public endpoint. Corrective action cần sửa source-of-truth và quy trình rollout; test từ **nhiều resolvers/caches** qua ít nhất các mốc TTL/caching dự kiến. Thay TTL thấp chỉ hỗ trợ một số quá trình chuyển đổi, **không làm mọi cache lập tức quên record** và có thể tăng query load. Với negative caching, cần xét SOA TTL và resolver behavior đúng giao thức; không suy hết hạn từ một con số TTL chung.

## 9. NAT, firewall và conntrack: reset bảng trạng thái khác sửa cơ chế

### 9.1. NAT state exhaustion và chuỗi khắc phục

Một gateway xử lý nhiều outbound connections có **giới hạn NAT mappings, ephemeral ports, conntrack entries và timeout/state tracking**, phụ thuộc kiến trúc. Khi gần giới hạn, client có thể thấy TCP connect timeout, một số requests thành công do reuse/mapping cũ, và số failures tăng theo **concurrency/connection churn**, không nhất thiết theo băng thông Mbps.

~~~text
T0  NAT utilization 96%, NEW TCP SYN mapping failures ↑
T1  Engineer drains connections to backup gateway (approved)
T2  New TCP connects succeed, NAT utilization at active gateway ↓
T3  Backup gateway reaches same saturation after traffic grows

Mitigation:
  Chuyển/giảm traffic tạm, tạo headroom.

Possible root mechanisms:
  Application opens unnecessary short-lived connections,
  TIME_WAIT/state timeout mismatch, retries amplifier,
  too small NAT IP/port pool for expected concurrency,
  orphaned sessions/bug, unexpected client traffic.
~~~

**Không mặc định** NAT saturation chỉ vì conntrack count cao; đọc **fail-to-allocate counters, NAT mapping usage theo IP/protocol, table limit, timeouts, drops và traffic profile**. Conntrack entries có thể bao gồm connections hợp lệ; vendor có cấu trúc state và semantics khác nhau.

### 9.2. Lệnh chỉ đọc trên Linux đúng thiết bị

~~~bash
# Kiểm route và socket state trên đúng namespace:
date -Is
ip -4 route show table all
ss -s

# Trên hệ thống Linux có conntrack và được cấp quyền:
sudo conntrack -S

# Đọc nếu đường /proc/cgroup/kernel hỗ trợ:
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
~~~

Các lệnh có thể không có hoặc không đại diện NAT pool nằm ở cloud-managed gateway; counters snapshot cần so **delta theo time window**. `nf_conntrack_count/max` mô tả Linux conntrack table, không chứng minh SNAT ephemeral ports bị hết. `conntrack -S` hiển thị counters theo namespace/cpu/tool version và cần giải nghĩa đúng source. Không chạy `conntrack -F`, `iptables -F`, `nft flush ruleset` hoặc restart firewall để thử vô điều kiện: chúng có thể ngắt vô số sessions và xóa bằng chứng.

### 9.3. Stateful firewall và chiều trả về

Ví dụ:

~~~text
Client:  10.10.1.25:53000 → 10.20.2.80:443
Server:  10.20.2.80:443  → 10.10.1.25:53000

Forward through Firewall-A (state created)
Return through Firewall-B (no shared state)
→ Firewall-B may drop SYN-ACK as unsolicited/invalid.
~~~

Tạm «cho phép all traffic từ VPN» có thể làm response đi qua và giảm timeout, nhưng **không chứng minh** đúng root cause, đồng thời tăng bề mặt tấn công. Corrective route/state synchronization có thể là hướng hợp lý khi đã chứng minh **asymmetric return**. Với stateless ACL/NACL, phải kiểm cả chiều đi **destination service port 443** và chiều về **destination ephemeral port 53000**; không lấy semantics stateful SG áp cho NACL.

### 9.4. NAT translation và scope thay đổi

~~~text
Original:
  10.10.1.25:53000 → 10.20.2.80:443

After SNAT on Gateway-A:
  172.30.10.25:61000 → 10.20.2.80:443

Reply destination at backend:
  172.30.10.25:61000
~~~

Server/cloud phải route **source sau SNAT `172.30.10.25`** về đúng NAT state. Failover tạm sang gateway khác có thể làm new flows khỏe nhưng old flows mất mapping. Một thay đổi gốc cần kiểm **original/translated tuples, route, SA selectors, firewall zones/priority và reply path**. Không phán «firewall đã sửa» chỉ vì backend nhận SYN.

### 9.5. Tiêu chuẩn xác minh NAT/firewall correction

- Exact 5-tuples của **flows mới và flows duy trì dài** hoạt động trong scope cần thiết.
- NAT allocations không tiếp tục lỗi dưới **tải/churn tương đương hoặc cao hơn** giai đoạn xảy ra sự cố, trong giới hạn test được phép.
- Firewall **rule hit và deny reasons** đúng; traffic ngoài allowlist vẫn bị chặn, không mở `0.0.0.0/0` hay `::/0` không có thiết kế.
- **Return path** qua thiết bị giữ state (hoặc mô hình không yêu cầu state) trong topology thật, kể cả failover khi đây là trigger.
- Bảng NAT/conntrack và port utilization có headroom, không chỉ thấp ngay sau restart; monitor **sustained period** phù hợp thời gian tích tụ trước đây.

## 10. TCP, PMTU và cửa sổ nhận: mở lại kết nối không sửa truyền dữ liệu

Một thay đổi mạng có thể làm **TCP SYN/ACK bình thường** nhưng data packets lớn bị mất, TCP receiver không đọc, hoặc sender bị retransmission. Phép test chỉ mở TCP connection sẽ cho false recovery.

### 10.1. Khác biệt giữa connect, data và HTTP transaction

| Mốc | Thấy được gì? | Chưa chứng minh |
| --- | --- | --- |
| TCP SYN/SYN-ACK/ACK | Handshake established | TLS record/payload lớn sẽ qua |
| TLS handshake | Identity/cryptographic session trong context đó | HTTP handler/backend khỏe |
| HTTP HEAD/GET nhỏ | Giao dịch nhỏ được đáp ứng | POST body lớn, stream dài, download 10 MiB |
| HTTP/2 PING | Một connection HTTP/2 còn phản hồi control frames | Mọi stream/handler deadline đều đạt |
| TCP receive-window update | Peer TCP tiếp tục nhận được ở cấp kernel | Ứng dụng đã xử lý dữ liệu đúng nghiệp vụ |

### 10.2. PMTU black hole và MSS clamp chỉ là một phần

Giả sử VPN thêm ESP/NAT-T overhead và underlay path MTU thấp hơn. Sau failover, TCP small request OK; upload/download lớn treo vì ICMPv4 Fragmentation Needed/IPv6 Packet Too Big bị chặn hoặc sender dùng segment quá lớn.

~~~text
Underlay PMTU giả định: 1500 B
Encapsulation overhead giả định: 80 B
Simplified inner IP payload ceiling: 1500 - 80 = 1420 B
~~~

**80 B chỉ là số minh họa**; overhead phụ thuộc ESP padding, ICV, outer IPv4/IPv6, UDP/4500, CNI/VXLAN và tunnel mode. Không đặt MTU/MSS bằng phép trừ chung cho mọi hệ thống. MSS clamp có thể hỗ trợ **TCP segmentation** nhưng không tự sửa **UDP/QUIC** hoặc PMTUD IPv6; sửa ICMP policy/underlay/encapsulation theo thiết kế có thể cần thiết. Muốn gọi fix gốc, xác minh **packet size threshold, ICMP feedback, retransmissions, app transaction lớn** và test đúng route/vantage.

### 10.3. Linux packet/transport evidence an toàn

~~~bash
# Kiểm socket TCP internals trên host được phép:
ss -tin

# Capture ngắn, hẹp trong đúng network namespace:
sudo tcpdump -ni eth0 -s 160 -c 120 \
  'tcp port 443 or icmp or icmp6'
~~~

Capture có thể có **TSO/GSO/GRO/LRO**, checksum offload hoặc packet drops; host packet lớn hơn MTU không tự chứng minh wire packet vượt MTU. Wireshark retransmission labels có thể sai nếu thiếu một hướng. Với TCP receiver `Recv-Q` tăng và server quảng bá **Zero Window**, vấn đề có thể là Java/NIO/event loop không đọc, không phải PMTU. Với server `Send-Q` tăng và remote peer không ACK, ưu tiên sender/receiver path, congestion và return route.

### 10.4. Sửa socket buffer có thể che lỗi

Tăng `SO_RCVBUF`/kernel rmem giúp lưu nhiều bytes hơn trước khi window về 0, nhưng nếu event loop bị block 10 giây, chỉ làm chậm thời điểm backpressure và tăng memory footprint. Tăng TCP timeout cũng có thể làm clients ít báo lỗi hơn trong khi SLO latency xấu đi. Root correction phải giải **reader scheduling, lock/DB pool, CPU throttling** hoặc network loss thật được đo.

### 10.5. Tiêu chí test cho lỗi phụ thuộc kích thước

Đặt test matrix **nhỏ/lớn/streaming** với cùng source/client path:

~~~text
GET /health (tiny response):          expected status, TTFB
POST /upload (authorized sample):      controlled request-body size
GET /download (authorized fixture):    controlled response-body size
gRPC streaming (if used):              idle, resume, cancel, deadline
TCP retransmits/RTT/window:            source & destination pcap
IPv4 vs IPv6:                          independently if both supported
~~~

Không dùng payload production chứa PII hoặc tạo load không được phép. Một «fix» pass GET 1 KiB nhưng fail POST 2 MiB **chưa đủ** nếu incident từng phụ thuộc kích thước.

## 11. TLS và chứng chỉ: retry/rollback khác sửa quy trình cấp phát

Các lỗi TLS có thể tạm biến mất khi chuyển frontend, dùng phiên keepalive cũ, fallback protocol hoặc rollback certificate. Việc một connection TLS thành công **không chứng minh** mọi hostname, chain, client trust store và mTLS peer policy hợp lệ.

### 11.1. Một lỗi SAN/SNI cụ thể

~~~text
Client URL: https://api.example.test/
DNS: A=203.0.113.20
LB frontend certificate SAN: api-old.example.test (sai hostname)

Affected clients: TLS hostname verification fails
Temporary: Route to old LB with correct cert
Root change: Correct certificate selection/renewal automation,
             SNI listener binding and rollout validation
~~~

**Không dùng `curl -k`/`--insecure` để gọi là phục hồi**: nó bỏ qua certificate identity/trust verification, làm yếu kết nối và có thể che MITM/routing nhầm đích.

### 11.2. Kiểm bằng hostname thật

~~~bash
# Cú pháp ví dụ, hostname/IP chỉ để minh họa:
curl -v --connect-timeout 3 --max-time 10 \
  https://api.example.test/

# Xem cert chain mà server trả (chỉ đọc, xác minh peer đúng):
openssl s_client -connect 203.0.113.20:443 \
  -servername api.example.test -showcerts
~~~

`openssl s_client` in chain không tự **xác nhận mọi điều kiện identity** theo đúng trình duyệt/client app; version/options khác nhau, và private CA có thể cần trust store của client. Đối chiếu **SAN, expiry, chain/intermediate, algorithm, SNI/ALPN, mTLS trust** với client thật; không trộn SSL offload ở LB với mTLS chặng LB→backend.

### 11.3. Thế nào mới là sửa gốc?

Nếu cert hết hạn do automation không renew/redeploy, **thay cert hôm nay** phục hồi dịch vụ nhưng khả năng tái diễn còn nếu automation/alert/ownership không sửa. Corrective action có thể gồm renewal job, validation before deploy, canary theo từng LB zone, expiry alert và rollback; xác minh trên **từng frontend endpoint/SNI family** và sau vòng rotation thử trong lab. Không khẳng định «TLS đã sửa vĩnh viễn» chỉ sau một handshake thành công.

## 12. HTTP/gRPC, load balancer và dependency: đổi backend không chữa root cause

### 12.1. Proxy 504 là triệu chứng trung gian

Một `HTTP 504 Gateway Timeout` có thể do proxy đợi backend quá lâu; cơ chế bên dưới có thể là:

- Backend TCP connect timeout do IP route/firewall.
- TLS/mTLS giữa proxy và backend lỗi/handshake timeout.
- Backend request vào nhưng thread/connection pool bão hòa, DB chậm, JVM GC pause.
- HTTP/2/gRPC stream blocked bởi flow control hoặc request deadline.
- Proxy idle/read timeout ngắn hơn response time thật, hoặc giữ stale keepalive connections.

**Không chọn «tăng proxy_timeout» làm root correction** trước khi xác định backend có xử lý request hay không và thời gian nào biến mất. Tăng deadline có thể hợp lý nếu **contract đã xác minh** cho phép response dài và tài nguyên đủ, nhưng vẫn phải đo tail latency và bảo vệ capacity.

### 12.2. LB drain và canary có thể tạo phục hồi tạm

~~~text
LB targets:
  B1 healthy / request error rate ~0.1%
  B2 unhealthy / request error rate ~40%
  B3 healthy / request error rate ~0.1%

Mitigation: Drain B2 from target group (approved).
Outcome: Aggregate errors fall.
Open questions:
  Why B2 bad? node CNI route? JVM GC? local DNS? conntrack?
  Will replacement B4 have same problem after uptime/load?
~~~

Draining B2 là **giảm tác động**, không tự là root fix. Nếu root là container image version chỉ trên B2, rollback đúng image và regression test có thể sửa gốc; nếu root là node network policy, redeploy Pod sang node khác chỉ **tránh điểm lỗi**. Cần phân biệt lỗi theo **instance, node, zone, release, route, client group và thời gian tích tụ**.

### 12.3. Retry làm đẹp tỷ lệ cuối nhưng tăng tải

~~~text
Logical operation: order-42
  attempt 1 → TCP connect timeout
  attempt 2 → HTTP 502
  attempt 3 → HTTP 200
User sees success after 1.8s
~~~

Một dashboard đếm **final operation success** có thể 100% trong khi attempt-level failures cao. Retry còn có thể tăng tải **NAT mappings, backend connections, queue depth và downstream DB**. Cần theo dõi success theo **operation**, failures theo **attempt** và time-to-success; retry phải có **jitter/backoff, deadline budget và idempotency** để tránh tạo thêm sự cố. Không coi «errors biến mất nhờ retries» là bằng chứng root cause không còn.

### 12.4. Điều kiện xác minh gRPC/streaming

Với gRPC, `UNAVAILABLE` và `DEADLINE_EXCEEDED` có nhiều nguyên nhân. Một health unary call success không đủ để kiểm **long-lived streams, keepalive policy, load balancer idle timeout, HTTP/2 per-stream/connection flow control, backpressure và transparent retries**. Cần end-to-end operation dưới thời gian/tần suất tương đương incident và phân tích **client, proxy, backend traces**. Nếu reconnect thành công nhưng stream cứ đứt sau **một idle threshold cố định**, workaround reconnect không sửa **idle timeout mismatch** nếu mismatch đó là nguyên nhân đã được chứng minh.

## 13. Kubernetes, cloud và tự hồi phục: reschedule khác chữa tận gốc

Một Pod restart, một VM thay node hoặc một cloud load balancer loại backend unhealthy có thể mang lại **kết quả tức thời tích cực** nhờ **thay instance, làm sạch local state, chọn node/AZ khác hoặc chuyển route**. Nhưng cần xác định vì sao instance/path cũ lỗi và liệu điều kiện gây lỗi có thể tái diễn trên instance mới.

### 13.1. Phân biệt readiness, liveness và request thành công

| Tín hiệu | Phạm vi quan sát | Điều không tự chứng minh |
| --- | --- | --- |
| Kubernetes Pod `Running` | Container/process state đang chạy theo control plane | Ingress DNS, CNI, TCP/443 hay app HTTP khỏe |
| Pod `Ready` | Readiness probe theo cấu hình đã pass | Mọi endpoints/dependencies/regions khỏe |
| Liveness restart | Process bị restart theo policy | Root cause memory leak/GC/deadlock đã sửa |
| LB target healthy | Health-check path từ LB tới target pass | Business route có authorization/DB hoạt động |
| VM/NIC `UP` | Device/attachment state | Cloud SG/NSG/UDR/NAT/return route đúng |
| HPA scale-out | Một metric đã kích hoạt thêm replicas | DB/NAT/conntrack/egress capacity mở rộng tương ứng |

Ví dụ **HPA scale từ 4 lên 12 Pods** khiến HTTP 503 biến mất. Nếu nguyên nhân là **blocking handler** không có concurrency bound hoặc DB connection leak, các Pods mới có thể lại cạn pool sau 30 phút; phần tăng replicas chỉ phân tán tải/điểm lỗi. Corrective change có thể là code/connection lifecycle và load test, còn scaling là mitigation hợp lệ với budget.

### 13.2. Quy trình đọc Kubernetes hẹp, không thay đổi

~~~bash
# Lệnh chỉ đọc trong namespace và context được phép:
kubectl config current-context
kubectl -n shop get pods -o wide
kubectl -n shop get endpointslices
kubectl -n shop describe pod java-api-abc
kubectl -n shop get events --sort-by=.lastTimestamp
~~~

Đây là tên lab minh họa; resource versions, RBAC và kubectl options có thể khác. `describe`/events có thể chứa metadata nhạy cảm; bảo vệ log. Không chạy `kubectl rollout restart`, `kubectl delete pod` hoặc scale lên 100 replicas để kiểm «nó có tự hồi phục không» trên production khi chưa có change.

### 13.3. Kiểm cùng node và khác node

Một Pod-to-Pod probe cùng node không kiểm **cross-node overlay/VXLAN MTU, NetworkPolicy, BGP CNI routes**. Một Pod được reschedule từ node hỏng sang node khỏe thì request pass; root vẫn có thể là **node-local route/iptables/eBPF programming bug**. Cần test matrix **source node, destination node, CNI path, service VIP vs Pod IP, zone**, ghi pre/post NAT IP và chỉ probe trong phạm vi được phép.

### 13.4. Cloud NAT / managed services có thể che thay đổi đường

Một cloud-managed NAT Gateway hoặc LB tự chuyển **instance/zone/route** mà guest VM không thấy. Việc guest `curl` pass sau giờ lỗi không khẳng định security policy không thay; kiểm effective route, LB target health, cloud flow logs, NAT utilization, service events và actual source IP. Với multi-AZ, đừng quy phục hồi cho một restart Pod nếu cùng lúc provider status/route thay đổi. Không suy «cloud tự sửa rồi» khi chưa có evidence.

## 14. Quản trị thay đổi: hypothesis, canary, rollback và blast radius

Trong remediation, **an toàn và khả năng đảo ngược** quan trọng không kém tốc độ. Một thay đổi giảm timeout nhưng vô tình mở firewall cho mọi nguồn không phải thành công.

### 14.1. Change card tối thiểu

~~~text
Incident / Change ID và owner:
Symptoms, affected users/traffic classes, severity:
Technical hypothesis và evidence phù hợp:
Target root cause mechanism (đang confirmed hay suspected?):
Change dự kiến trên đúng resource/prefix/rule/version:
Expected positive effect và đo ở nguồn nào:
Expected negative/side effects (latency, load, security):
Traffic segmentation/canary percentage, zone/client:
Pre-change snapshot/diff và rollback procedure:
Rollback trigger (quantitative + time window):
Authorization, on-call owner và communication path:
Start/end time; observed metrics, packet/log samples:
Decision: keep/rollback/monitor; unresolved hypotheses:
~~~

**Không dùng «chưa có số liệu nhưng thấy ổn»** làm tiêu chí rollback. Hãy xác định **trước khi deploy** điều gì sẽ khiến thay đổi dừng lại hoặc quay lui, nhưng tránh ngưỡng tuyệt đối sao chép giữa các services.

### 14.2. Rollback trước khi thay đổi

Một phương án rollback hợp lệ phải trả lời:

1. **Tài nguyên chính xác:** route table, firewall rule ID, LB target group, DNS record, cert reference, config version, application image.
2. **Tính phục hồi:** hoàn nguyên có khôi phục được trạng thái hay có **state/caches/sessions** không thể hoàn nguyên tức thì?
3. **Chiều ảnh hưởng:** route/ACL hai chiều, stateful firewall, active vs existing connections, TLS trust và traffic outside canary.
4. **Phân quyền/phê duyệt:** ai có quyền thực thi khi cần và ai quan sát.
5. **Chứng cứ sau rollback:** không chỉ «lệnh hoàn tất», mà test client/SLI theo mục tiêu.

Ví dụ **rollback DNS** không thể xóa đồng bộ mọi cache đã nhận record; rollback BGP có **convergence time**; rollback cert có thể làm hỏng clients đã cập nhật trust store; rollback NAT pool làm mất mappings hiện tại. «Có lệnh revert» **không tự bằng rollback an toàn**.

### 14.3. Canary theo failure domain

Thay đổi 5% traffic qua một LB target khỏe có thể là canary tốt cho application handler, nhưng **không** kiểm lỗi chỉ xảy ra ở **IPv6, zone-c, VPN path B, large payload hay gRPC stream dài** nếu canary chọn path khác. Canary phải cố gắng **bao phủ điều kiện trigger và rủi ro** theo từng client cohort/zone/source/protocol, với số requests đủ để có ý nghĩa.

Một canary thành công khi traffic ít có thể vẫn thất bại dưới NAT state saturation hoặc HPA scale threshold. Cần cân bằng tính đại diện với **không cố tạo outage**: dùng load test/lab/preproduction hoặc controlled production canary theo giới hạn được phép.

### 14.4. Mỗi lần chỉ đổi ít biến để giữ suy luận nhân quả

Đổi cùng lúc **DNS TTL, BGP route, NACL, proxy timeout và JVM thread pool** có thể làm incident biến mất nhưng không biết thay đổi nào giải quyết cơ chế nào. Khi rủi ro cho phép, chia nhỏ change và giữ test/evidence trước-sau cho từng bước. Trong trường hợp khẩn cấp buộc phải làm nhiều hành động, ghi rõ **causal attribution bị hạn chế** và lập post-incident tests độc lập.

### 14.5. Không hạ tiêu chuẩn bảo mật để có kiểm tra xanh

| Hành động tạm dễ bị lạm dụng | Rủi ro | Định hướng đúng |
| --- | --- | --- |
| Mở `0.0.0.0/0` hoặc `::/0` vào backend | Public exposure, bypass access contract | Kiểm exact source CIDR, SG/NSG/NACL/return path và least privilege |
| Tắt TLS verification (`-k`/trust-all) | Mất xác minh server identity | Sửa SNI/SAN/CA/chain/trust store đúng |
| Tắt WAF/IDS toàn cục | Mở rộng attack surface | Phân tích rule hit, false positive và exception tối thiểu có owner/expiry |
| Tắt firewall/flush conntrack | Mất state và che nguyên nhân | Captures/counters trước; change có phê duyệt khi thật cần |
| Bỏ retries/backpressure vô điều kiện | Retry storm/overload | Sửa hợp đồng deadline và giới hạn tải |
| Bật logs/pcap 100% toàn fleet | PII, storage/CPU và outage telemetry | Targeted diagnostic theo flow/zone/time |

Một temporary exception nếu thực sự cần phải có **scope, người phê duyệt, thời hạn hết hiệu lực, giám sát và plan loại bỏ**; không để workaround kéo dài thành policy mặc định không kiểm soát.

## 15. Ma trận xác minh: đúng người dùng, đúng đường, đúng giao thức và bảo mật

Một kiểm tra không có **mẫu số và phạm vi** không đủ xác nhận khôi phục. Hãy thiết kế validation theo **user journey**, **failure domain** và **lớp mạng**, tránh test chỉ những đường thuận tiện.

### 15.1. Ma trận căn bản

| Chiều xác minh | Cần kiểm | Ví dụ phản chứng |
| --- | --- | --- |
| **Nguồn khách hàng** | Site/VPN/client ISP, allowed partner, source IP/CIDR | Probe từ trong VPC OK nhưng partner Internet timeout |
| **Địa chỉ / DNS** | A/AAAA/CNAME, split DNS, TTL/cache, destination IP thực | IPv4 pass, AAAA stale tới v6 frontend chết |
| **Tuyến** | Forward and return, next hop, NAT/VRF/ECMP, VPN tunnel | SYN tới server nhưng SYN-ACK về firewall khác |
| **Giao thức** | ICMP vs TCP/UDP, service port, TLS/mTLS, HTTP/gRPC | Ping pass nhưng TCP/443 bị NACL drop |
| **Kích thước** | Headers nhỏ, upload/download lớn, streaming, idle | Healthcheck pass, 2 MiB body treo vì PMTU |
| **Tải và session age** | Idle/new connections, connection churn, sustained concurrency | Restart conntrack pass 5 phút, cạn sau 1 giờ |
| **Backend và khu vực** | Replica/node/AZ/region/version/target pool | LB chọn backend A khỏe; B lỗi không được test |
| **Bảo mật** | Allowed source pass, denied source fail đúng thiết kế, TLS identity | Mở all CIDR làm test xanh nhưng mất kiểm soát |
| **Nghiệp vụ** | HTTP status **và** nội dung đúng, DB/queue/update | HTTP 200 nhưng giao dịch không được ghi |
| **Telemetry** | Counter coverage, logs/traces/pcap health, missing data | Dashboard xanh do exporter down |

Một hàng test nên có **expected, observed, timestamp, evidence link/reference, owner, result PASS/FAIL/UNKNOWN**. Không chọn `PASS` khi lệnh không chạy do thiếu quyền; dùng `UNKNOWN` và ghi phép đo còn thiếu.

### 15.2. Bộ lệnh quan sát nhỏ được phép

~~~bash
# Chỉ trên host/client được phép, ví dụ minh họa:
date -Is
ip -4 route get 203.0.113.20
ip -6 route get 2001:db8:100::20
ss -tin

# Ví dụ kiểm DNS cho FQDN lab:
dig +time=2 +tries=1 api.example.test A
dig +time=2 +tries=1 api.example.test AAAA

# Kiểm giao dịch có xác thực TLS bình thường:
curl -v --connect-timeout 3 --max-time 10 \
  https://api.example.test/health
~~~

Các lệnh có thể thiếu trên máy, bị policy chặn hoặc **thử từ source khác affected client**; không kết luận từ lỗi công cụ. `-v` có thể in headers/metadata nhạy cảm; redact trước khi lưu incident. Không dùng `curl -k`, không gọi host/port ngoài phạm vi cho phép. Với HTTP/2/gRPC/streaming, cần công cụ và phép thử tương ứng (deadline/ALPN/stream) chứ không lấy một curl HTTP/1.1 làm đại diện.

### 15.3. Test bảo mật âm (negative test)

Ngoài việc client **được phép** kết nối đúng service, cần chứng minh client **không được phép** vẫn bị từ chối theo thiết kế. Test này phải được **phê duyệt** từ identity/source giả lập hợp lệ, không dò quét hay làm phiền người dùng thật.

~~~text
Positive test:
  Partner 198.51.100.40 → private API via VPN:443 → expected success

Negative test:
  Source không nằm trong allowlist → expected denied / no route,
  theo access contract và phương thức test được phê duyệt
~~~

Không coi `timeout` trong negative test luôn tốt: nó có thể do service chết. So **firewall decision logs/rule hits, allowed traffic success và security posture** để chứng minh deny là có chủ đích. Một all-allow rule tạm tạo HTTP/200 nhưng **làm thất bại tiêu chí remediation an toàn**.

### 15.4. Kế hoạch test theo đặc tính lỗi

| Cơ chế đã nghi/xác minh | Test trước thay đổi | Test sau thay đổi gốc |
| --- | --- | --- |
| BGP/route ưu tiên sai | Effective route/packet return qua wrong next hop | Forward/return path qua controlled failover/reconvergence |
| DNS stale/negative cache | Record answers tại impacted resolvers, client destination | Answers/SNI/HTTPS đúng qua TTL/caching window liên quan |
| NAT saturation | Allocation failure vs session count/port utilization dưới load | Counters không tăng lỗi dưới sustained churn tương đương |
| Idle timeout mismatch | Duy trì connection vượt idle threshold cũ | Connection reuse/reconnect behavior và correct timeout contract |
| PMTU | Large payload lost, ICMP/PTB không được xử lý | Same payload sizes/IPv4/IPv6 + TCP/UDP đúng app |
| TLS cert chain/expiry | Reproduce verification error bằng client chuẩn | SAN/chain/renewal validation trên mọi frontend |
| App/DB pool | Queue grows/HTTP 504 under load | Queue/throughput/latency ổn sau corrective code/config |

Không nhất thiết tái tạo production outage để kiểm sửa; có thể dùng lab có topology/timing tương ứng và **production canary ít tác động**. Báo rõ nơi thử và khác biệt so với incident thật.

## 16. Thời gian theo dõi ổn định: không chọn một con số tùy tiện

**Một cửa sổ 5 phút không đủ** nếu lỗi chỉ xuất hiện khi idle 30 phút, sau failover một lần/tuần hoặc khi NAT state tích tụ 3 giờ. Ngược lại không cần giữ incident SEV1 mở vô thời hạn chỉ vì postmortem chưa viết; tách **impact resolved**, **monitoring** và **root cause follow-up**.

### 16.1. Xác định observation window từ cơ chế

| Cơ chế/rủi ro | Cửa sổ hoặc điều kiện cần bao phủ |
| --- | --- |
| **Traffic burst/peak load** | Ít nhất giai đoạn tải có tính đại diện hoặc controlled load profile |
| **NAT/conntrack exhaustion** | Đủ thời gian session/churn tích tụ như trước incident |
| **DNS TTL/negative cache** | Các cache clients/resolvers liên quan đã có cơ hội cập nhật |
| **BGP/HA failover** | Trạng thái sau hội tụ và phép failover được phê duyệt |
| **Idle TCP/LB timeout** | Idle threshold và thời điểm reconnect/read/write |
| **GC/DB pool leak** | Số requests, memory/session lifetime đủ kích hoạt trước đây |
| **Certificate renewal** | Test rotation/renewal workflow trong lab và production binding |
| **Rolling deploy** | Ít nhất các replicas/AZ/version có liên quan đã nhận traffic |

Nếu chưa đủ thời gian quan sát, dùng trạng thái **«restored, monitoring; permanent fix not yet validated»**, không tuyên bố khỏi tái diễn.

### 16.2. Một lỗi hiếm cần mẫu số đủ lớn

Giả sử 0 thất bại trong **100** independent test requests. Điều này **không chứng minh** failure probability bằng 0; quy tắc xấp xỉ «rule of three» cho upper bound một phía 95% (trong mô hình Bernoulli độc lập, cùng điều kiện) là khoảng \(3/100=3\%\). Với 1.000 requests độc lập, bound xấp xỉ \(0{,}3\%\). **Không áp** bound này cho traffic không đại diện, requests tương quan mạnh, head/tail sampling thiên lệch hoặc probes cùng một path trong khi lỗi ở AZ khác.

### 16.3. Error rate và traffic volume phải đi cùng nhau

~~~text
Window 1: 500 failed / 5,000 requests = 10% errors
Window 2:   0 failed /     0 requests = undefined (không có traffic)
Window 3:   2 failed / 6,000 requests = 0.033% errors
~~~

**Window 2 không phải 0% errors**, nên không là bằng chứng phục hồi. Khi metric `up=0`, stale series, log sampling hoặc collector drop, dashboard có thể «xanh» giả. Phải kiểm **request-volume denominator**, source/region target inventory, telemetry pipeline và retry attempt counts.

### 16.4. Đừng chỉ dùng average và global p99

Nếu một route ở zone C chỉ chiếm 0,5% requests và **toàn bộ zone C timeout 8 giây**, global p99 vẫn có thể nằm trong 99,5% traffic khỏe. Cần **per-zone/per-client-network/IP family/route p95/p99**, numerator/denominator và status. Không **trung bình p99 từng zone** thành global p99; dùng histogram distributions/raw observations có coverage phù hợp.

### 16.5. Monitoring thành công nhưng còn residual risk

Một thay đổi đã pass test nhưng chỉ áp trên 2/3 AZ, hoặc chưa thể thử HA failover, nên báo:

> «Dịch vụ đã phục hồi cho các traffic classes được đo và các counters trở về baseline. Root-cause fix đã triển khai, nhưng validation chưa bao phủ zone C hoặc phiên sống trên 2 giờ; còn follow-up có owner/điều kiện hoàn thành».

Đây là phát biểu chính xác hơn «vĩnh viễn không tái diễn». Người ra quyết định có thể đóng impact incident theo policy nhưng vẫn giữ **risk register/action item**, không cần gọi kỹ thuật viên thiếu trách nhiệm vì không thể chứng minh điều chưa đo.

## 17. Quy trình 15 bước: từ khôi phục khẩn cấp tới xác minh sửa gốc

Quy trình dưới đây phân biệt **đánh giá ảnh hưởng**, **giảm thiểu**, **chứng minh cơ chế**, **sửa gốc**, **xác minh** và **rút kinh nghiệm**. Mỗi bước tạo một kết quả có thể kiểm, không phải chỉ một lệnh phải chạy.

1. **Định nghĩa triệu chứng và tác động:** client cohort/site, thời gian, DNS/FQDN, IP family, protocol/port, transaction, status/error nguyên văn, mẫu số request/attempt, ảnh hưởng nghiệp vụ.
2. **Chọn nguồn bằng chứng an toàn:** client logs, LB/frontend, firewall/VPN, cloud route, backend socket, JVM/app, downstream; ghi clock sync, sampling, thiếu coverage.
3. **Xây timeline trước-sau:** trigger/change/route/BGP/GC/resource event, error-rate onset và các hành động đã làm; không gán causal attribution chỉ từ tương quan.
4. **Đánh giá nhu cầu giảm thiểu:** error budget/SLI, độ khẩn, blast radius, security, chủ sở hữu; dùng mitigation đã có runbook và quyền phù hợp nếu cần.
5. **Ghi rõ trạng thái sau mitigation:** traffic nào phục hồi, lỗi nào còn, workaround/exception nào còn hoạt động, hiệu lực đến khi nào; không đóng root-cause action.
6. **Định vị chặng đầu tiên request/packet không tiến triển:** DNS, route forward, firewall/NAT, TCP reply, TLS, HTTP handler, backend dependency; dùng exact 5-tuple/request ID.
7. **Liệt kê giả thuyết có thể bác bỏ:** ví dụ missing return route, conntrack exhaustion, cert SAN mismatch, PMTU black hole; với mỗi giả thuyết ghi evidence/counter-evidence/test ít tác động.
8. **Xác minh cơ chế với dữ liệu đa điểm:** forward/return paths, counters/packet captures/logs, đúng source/zone, NAT translations, time window; nếu chưa đủ, báo mức uncertainty.
9. **Thiết kế thay đổi sửa đúng cơ chế:** smallest viable change, source-of-truth, config test, owner/review, security invariants, capacity impact và version.
10. **Chuẩn bị rollback trước khi deploy:** snapshots/diffs, checkpoints, reverse procedure, người thực hiện, trigger ngưỡng, lưu ý states/TTL/convergence không phục hồi tức thì.
11. **Áp dụng change có canary/scope:** đúng change window/approval, hạn chế AZ/client/path, tránh đổi nhiều biến không cần thiết.
12. **Xác minh chức năng ngay:** DNS/forward/return/TCP/TLS/HTTP/gRPC, upload/large response/long-lived theo lỗi thực; test từ affected clients và backend targets.
13. **Xác minh tính an toàn và không hồi quy:** allowlist/deny, mTLS/cert validation, các tenant/AZ/IP family không ảnh hưởng, resource usage, new/old connections và retries.
14. **Theo dõi đủ điều kiện trigger:** sustained load, cache TTL, NAT state accumulation, HA, renewal, streaming idle hoặc deployment cycle; ghi rõ nếu không thể kiểm hết.
15. **Báo trạng thái trung thực và bàn giao:** `restored`, `mitigated`, `fix applied`, `validated`, `remaining risks`; root cause evidence, action items, owner/date, rollback và lessons learned.

### 17.1. Cây quyết định vận hành

~~~mermaid
flowchart TD
    A["User-facing outage"] --> B["Tác động / phạm vi / bảo mật"]
    B --> C{"Có mitigation đã biết\nđược phép và ít rủi ro?"}
    C -- "Có" --> D["Mitigate + ghi workaround/rollback"]
    C -- "Không" --> E["Targeted diagnostics / escalation"]
    D --> F{"Affected transactions\nthực đã phục hồi?"}
    F -- "Không" --> E
    F -- "Có" --> G["Báo SERVICE_RESTORED,\nroot cause vẫn mở"]
    E --> H["Ghép evidence DNS→TCP→TLS→HTTP,\nforward/return"]
    G --> H
    H --> I{"Cơ chế lỗi đã có\nbằng chứng và phản chứng?"}
    I -- "Chưa" --> J["Giả thuyết + test an toàn,\nkhông gọi root fixed"]
    J --> H
    I -- "Rồi" --> K["Thiết kế smallest corrective change,\ncanary + rollback"]
    K --> L["Thay đổi được phê duyệt"]
    L --> M{"Positive/negative matrix\nđúng client/route/load?"}
    M -- "Fail" --> N["Rollback/escalate,\nthu evidence"]
    N --> H
    M -- "Pass" --> O["Monitor đủ trigger window\nvà telemetry coverage"]
    O --> P{"Đủ bằng chứng về tính bền\nvà security?"}
    P -- "Chưa" --> Q["Restored/monitoring,\nfollow-up owner + gap"]
    P -- "Có" --> R["Root fix validated,\nđóng corrective action theo policy"]
~~~

### 17.2. Phát hiện root cause vẫn đang UNKNOWN

Giả sử hết lỗi sau rollback nhưng không còn packet capture đúng incident window. Hãy ghi:

~~~text
SERVICE IMPACT: RESTORED for affected partner site (observed)
MITIGATION: rollback route change (approved and documented)
ROOT CAUSE: SUSPECTED more-specific route causing return asymmetry
EVIDENCE: timing, route diff, after-rollback SYN-ACK path
GAP: no pre-rollback packet capture or FIB snapshot at failing hop
FOLLOW-UP: reproduce route selection in lab + peer review route tests
CORRECTIVE STATUS: NOT YET VALIDATED
~~~

**Không nâng suspected thành confirmed vì root-cause narrative nghe hợp lý.** Điều này đặc biệt quan trọng khi nhiều route/ACL/versions đổi gần nhau và có khách hàng ảnh hưởng nặng; bản báo cáo trung thực cho phép người sau biết cần đo gì nếu tái diễn.

### 17.3. Tính chất của một kết luận sửa gốc đáng tin

Một kết luận **«root cause fix validated»** có sức nặng khi có:

- **Failure mechanism phù hợp với chứng cứ trước** và tái hiện/khôi phục được trong một môi trường thử phù hợp, hoặc có kiểm chứng tương đương không gây sự cố.
- **Corrective change nhắm vào cơ chế**, không chỉ làm nhẹ symptoms.
- **Positive tests** đúng traffic classes bị lỗi và **negative tests** bảo đảm không mở security policy ngoài ý muốn.
- **Sustained tests/monitoring** bao phủ trigger: tải, TTL, idle threshold, failover, memory/state accumulation hoặc renewal.
- **Regression tests** cho những đường không lỗi trước đó, có owner và rollback.
- **Giới hạn** được nêu rõ cho những gì chưa thể thử; không cam kết «bảo đảm 100% không tái diễn».

## 18. Mười hai ca tình huống: phục hồi được nhưng đã sửa tận gốc chưa?

### Ca A — Restart DNS resolver làm NXDOMAIN biến mất

**Tình huống:** Một office DNS resolver trả NXDOMAIN cho `api.example.test`; đổi tạm sang resolver dự phòng khiến client gọi API thành công. Resolver gốc được restart và sau đó trả bản ghi A đúng.

**Mitigation/Restoration:** Đổi resolver hoặc restart đã phục hồi **một phần client lookups**, nhưng không tự xác định NXDOMAIN do **negative cache, zone forwarding, configuration reload, DNSSEC validation hoặc authoritative data**.

**Root-cause evidence:** Query traces tới upstream/authoritative, answers từ đúng client/resolver, SOA/negative TTL, resolver cache diagnostics/logs trước restart, config diff và thời điểm zone update. Nếu không có pre-restart evidence, kết luận nguyên nhân có thể vẫn **UNCONFIRMED**.

**Fix và validation:** Sửa zone/forwarding/automation nếu được chứng minh, test A/AAAA và negative/positive answers từ **các resolvers/caches/site thực** sau TTL/caching window; giữ nguyên security DNS policy. Một `dig` trực tiếp tới authoritative pass không xác nhận cache của mọi client.

### Ca B — Thay route qua VPN phụ khôi phục TCP

**Tình huống:** On-prem site A gọi cloud backend được SYN nhưng không nhận SYN-ACK. Chuyển `10.20.0.0/16` sang Tunnel-B khiến new TCP connections pass; Tunnel-A vẫn UP theo control plane.

**Mitigation:** Reroute làm gián đoạn ít nhất trong phạm vi client được đo và tránh path nghi lỗi.

**Root hypothesis:** Tunnel-A return FIB/VRF sai, asymmetric firewall hoặc IPsec selectors không bao phủ translated prefix; không biết chỉ từ trạng thái IKE/BGP.

**Evidence:** TCP capture forward/return, gateway NAT mapping, effective route từ backend tới source sau SNAT, Child SA byte counters, BGP prefix selected/propagated. Nếu route return /24 cụ thể hơn đi firewall khác, đây là cơ chế cần xử lý.

**Permanent validation:** Route policy/propagation sửa có review, test TCP/TLS/HTTP từ đúng site A **qua path A có kiểm soát**, cả failover/return và negative policy. Không coi hoạt động trên Tunnel-B là bằng chứng Tunnel-A đã được sửa.

### Ca C — Flush conntrack khiến egress hoạt động một giờ

**Tình huống:** NAT gateway không cấp mappings cho nhiều short-lived connections. Sau thao tác xóa state do đội có quyền thực hiện, new connections thành công; một giờ sau lỗi trở lại khi tải tăng.

**Mitigation:** Xóa bảng state đã tạo headroom tạm nhưng có thể làm rớt existing flows và phá evidence; không thực hiện như phép thử routine.

**Root hypothesis:** Retry storm, ứng dụng không reuse connections, session leak, NAT port exhaustion hoặc table sizing không phù hợp traffic.

**Evidence:** Allocation error counters, table occupancy vs max, NAT pool/ephemeral port pressure, connection churn/timeouts, HTTP client pool metrics và packet drops. Phân biệt **Linux nf_conntrack fullness** với **per-public-IP port exhaustion** ở NAT managed.

**Fix và validation:** Điều chỉnh nguyên nhân churn/connection lifecycle và capacity theo dữ liệu, theo dõi **sustained load và session age** đủ lâu qua ngưỡng từng xảy ra; kiểm không có lặp lại allocation failures. Không ghi «fix root» chỉ vì ngay sau reset CPU/conntrack thấp.

### Ca D — Mở rộng firewall source CIDR chữa timeout nhưng sai bảo mật

**Tình huống:** Kết nối partner `198.51.100.40` tới backend TCP/443 bị deny. Một rule tạm allow `0.0.0.0/0` làm HTTPS pass.

**Mitigation:** Đường request đã có thể kết nối, nhưng việc mở toàn Internet là **security regression** nghiêm trọng và có thể vi phạm access contract.

**Root hypothesis:** Source IP thực sau NAT khác allowlist, NACL return ephemeral deny, wrong rule priority/zone hoặc policy source CIDR bị cấu hình sai.

**Evidence:** Firewall decision logs đúng tuple trước/sau NAT, rule ID/priority và return route; LB/packet captures xác minh packet đi qua chặng nào. Không từ «allow-all pass» suy duy nhất «source CIDR hẹp» là nguyên nhân.

**Corrective validation:** Allow tối thiểu đúng source/service với phê duyệt; **authorized positive** pass và **unauthorized negative** deny; không làm lỏng TLS/WAF. Đặt expiry và owner cho exception tạm nếu đã tồn tại.

### Ca E — Tăng HTTP proxy timeout giảm 504

**Tình huống:** Backend gRPC/HTTP request mất 5–8 giây khi DB pool cạn. Proxy timeout tăng 3→12 giây, tỷ lệ 504 giảm nhưng client p99 tăng và server vẫn pending nhiều.

**Mitigation:** Timeout tăng có thể cho một số requests đủ thời gian hoàn tất, nhưng **không sửa nghẽn backend**; có thể gây tốn sockets/threads hơn và vượt client deadline.

**Root hypothesis:** DB slow, lock, connection leak, retry storm, pool capacity hoặc event-loop blocking.

**Evidence:** Client deadline, proxy upstream timing, backend queue/active workers, Hikari/DB pool pending, traces và TCP data path; phân biệt actual slow work với idle timeout mismatch.

**Fix và validation:** Sửa code/query/pool lifecycle/concurrency budget theo nguyên nhân có bằng chứng; test p95/p99, error rate, throughput, queue growth và memory dưới tải tương đương. Timeout contract có thể điều chỉnh **phù hợp nghiệp vụ** nhưng không phải giấy chứng nhận root cause đã biến mất.

### Ca F — Healthcheck xanh sau khi drain một backend

**Tình huống:** LB target B2 trả 502/503, B1/B3 khỏe. Drain B2 và dashboard global trở về 0% errors. B2 được replace trên node khác, tiếp tục khỏe.

**Mitigation:** Loại B2 khỏi đường user traffic làm giảm lỗi; chưa phân biệt **Pod/process bug, node CNI/iptables, AZ network policy hay runtime resource exhaustion**.

**Evidence:** Target-specific latency/status, per-node/Pod route/policy, backend socket/process logs, version/restart correlation, source/target selection và packet capture đúng B2. Nếu B2 đã bị xóa, đánh dấu evidence gap.

**Fix và validation:** Nếu root node-specific, sửa CNI/firewall/route tại node group và test cross-node; nếu version-specific, rollback/patch code và kiểm tất cả replicas sau rollout; nếu leak, đợi uptime/load đủ. **Reschedule sang node khỏe là workaround** trừ khi chứng minh lỗi cũ đã được loại bỏ.

### Ca G — TCP SYN thành công nhưng upload qua VPN treo

**Tình huống:** Health GET 1 KiB trả 200, còn POST 3 MiB timeout sau khi bật IPsec NAT-T. Ops tạm tắt upload lớn và giữ chức năng nhỏ hoạt động.

**Mitigation:** Giới hạn kích thước/tuyến upload có thể giảm tác động, nhưng **chức năng upload vẫn chưa phục hồi** theo yêu cầu nghiệp vụ.

**Root hypothesis:** Underlay PMTU/ICMP black hole, encapsulation overhead, TCP MSS không phù hợp, hoặc application upload/body limit.

**Evidence:** Inner/outer packet size, TCP DF/MSS/Seq/Ack/retransmits, ICMPv4 Fragmentation Needed hoặc IPv6 PTB, request processing logs và symptom phụ thuộc size. Không kết luận MTU từ một ping timeout nếu ICMP Echo bị lọc.

**Fix và validation:** Sửa PMTUD/encapsulation/allowed ICMP hoặc config tương ứng nếu đã xác minh; kiểm cả **TCP data lớn, UDP/QUIC nếu ứng dụng dùng**, HTTPS upload/download và IPv4/v6 đúng path. MSS clamp có thể hỗ trợ TCP, **không giải quyết UDP/QUIC**.

### Ca H — Chứng chỉ được rollback và HTTPS phục hồi

**Tình huống:** Deploy cert mới làm khách hàng Java báo `PKIX path building failed`; rollback cert cũ khiến requests pass. Hóa ra automation chọn thiếu intermediate chain trên một LB listener ở zone C.

**Mitigation:** Rollback cert đã khôi phục client trust trong lúc khẩn cấp; cert cũ vẫn có thể **sắp hết hạn**.

**Root evidence:** SNI/ALPN, chain từ đúng LB frontend và certificate SAN, client trust behavior, deployment manifest/config diff; so zone C với zones khỏe.

**Fix và validation:** Sửa chain packaging/selection và kiểm cert rotation pipeline/canary/expiry alerts, test bằng **client Java/browser trust stores thực** trên tất cả listeners/zones. Không tắt hostname/CA validation hoặc coi một `openssl s_client` output có chain là đủ cho mọi client.

### Ca I — gRPC stream reconnect sau restart LB

**Tình huống:** gRPC bidirectional stream bị đóng khoảng mỗi 60 giây idle. Restart LB tạm làm stream chạy lại; một giờ sau vấn đề lặp lại.

**Mitigation:** Reconnect có thể khôi phục workflow, nhưng còn ngắt/quãng theo chu kỳ; operation success cuối không phản ánh latency/retries hoặc mất streaming continuity.

**Root hypothesis:** Idle timeout mismatch giữa LB/proxy/client/server, keepalive policy không tương thích hoặc stream backpressure; cần xác minh stream/connection logs.

**Evidence:** Connection duration/FIN/RST/GOAWAY/gRPC status, HTTP/2 PING, proxy idle/read timeouts, client/server keepalive và actual packet timeline. Không thay đồng loạt mọi timeout.

**Fix và validation:** Tương thích idle/keepalive/deadline contract với capacity/security, test streaming **qua nhiều chu kỳ idle threshold**, cancellation/reconnect và leak-free connections, error/latency theo method. Một unary healthcheck thành công chưa đủ.

### Ca J — DNS public đã đúng nhưng clients còn cache sai

**Tình huống:** Record A tại authoritative đã sửa về `203.0.113.20`; một số customers vẫn nối `203.0.113.21` cũ trong 30 phút. Đội vận hành nhìn authoritative answer đúng và đóng ticket.

**Mitigation:** Giữ frontend cũ hoạt động hoặc route traffic tạm (nếu an toàn/được duyệt) để bảo vệ clients còn stale cache.

**Root hypothesis:** TTL/negative caching hoặc cached DNS trong app/browser/recursive resolvers, chứ không phải authoritative data tiếp tục sai.

**Evidence:** DNS answer/TTL từ đúng client/resolver, actual destination IP trong TCP connects, split-horizon, time-to-expiry, errors theo region/client stack.

**Fix và validation:** Sửa publication/rollover runbook và overlapping endpoint availability, kiểm **qua các mốc TTL/cache** cùng actual HTTPS; không đòi mọi clients flush cache ngay. «Authoritative đúng» là một phần fix, **không đồng nghĩa users phục hồi**.

### Ca K — NAT/firewall HA chuyển node nhưng sessions cũ đứt

**Tình huống:** Sau failover F1→F2, các TCP sessions mới thành công, nhưng long-lived HTTP/2/TLS connections cũ bị reset. Dashboard connect success phục hồi nhưng streaming clients tiếp tục thấy errors.

**Mitigation:** Client reconnect có thể làm ứng dụng hoạt động trở lại, nhưng **không chứng minh HA giữ state**, và retries có thể làm tăng load.

**Root hypothesis:** NAT translation/session state chưa sync, return path đi qua firewall không giữ connection hoặc failover convergence không có session preservation.

**Evidence:** Pre/post original/translated tuple, conntrack/session ownership, TCP RST/FIN, HA sync metrics, BGP/route changes và surviving/reconnected sessions.

**Fix và validation:** Thiết kế session sync hoặc graceful reconnect behavior theo yêu cầu SLA, test HA event được phê duyệt với **existing và new connections**, gRPC streaming, return path và unauthorized-source deny. Không gọi HA «đã sửa» chỉ vì new TCP connections pass.

### Ca L — Error rate về 0 vì collector chết trong outage

**Tình huống:** Trong 90 giây cao điểm, backend metrics và logs bỗng vắng; dashboard báo không có errors. Client và LB vẫn báo timeouts. Sau đó logs đổ về muộn hoặc mất do agent queue overflow.

**Mitigation:** Một số apps được reroute và clients tiếp tục phục vụ; observability pipeline cũng cần phục hồi nếu nó là điều kiện phát hiện incident.

**Root evidence:** Client/LB counters độc lập, agent/exporter queue/drop, scrape `up`/target inventory, log `event_time` vs `ingest_time`, flow log coverage và missing samples.

**Fix và validation:** Khắc phục **mạng ứng dụng** theo failure mechanism riêng; khắc phục **monitoring blindness** bằng pipeline resilience/alerting cho missing data. Không kết luận sự cố hết khi numerator biến mất và denominator cũng bằng 0.

### Bảng quyết định: hành động tạm và bằng chứng còn thiếu

| Ca | Điều làm dịch vụ «có vẻ khỏi» | Điều kiện để nói sửa gốc |
| --- | --- | --- |
| A | Đổi resolver/restart cache | Sửa zone/forwarding/negative cache và test qua TTL |
| B | Reroute Tunnel-B | Cơ chế path A/return được sửa và test |
| C | Reset conntrack | Không còn allocation failure dưới sustained churn |
| D | Allow firewall toàn mạng | Least-privilege allow + negative security pass |
| E | Tăng proxy timeout | Root backend/DB/queue được xử lý, p99 đạt mục tiêu |
| F | Drain backend B2 | Cấu hình/version/node failure được xác minh/sửa |
| G | Chỉ phục vụ payload nhỏ | Payload lớn/TCP và UDP cần thiết qua PMTU |
| H | Cert rollback | Renewal/chain/SNI pipeline và tất cả clients pass |
| I | LB restart | Stream idle/keepalive contract được test dài hạn |
| J | Authoritative A đúng | Client/resolver caches và actual connections đúng |
| K | HA có new sessions | Old/new sessions/failover/SYN-ACK state validated |
| L | Dashboard không ghi 5xx | Cả telemetry lẫn application SLI đầy đủ |

## 19. Bài tập phân tích và thiết kế xác minh có lời giải

### Bài A — Restart có phải root-cause fix?

**Đề:** NAT gateway ghi 180 allocation failures/s khi có 40.000 active mappings. Đội ứng cứu khởi động lại gateway theo quy trình, failures trở về 0 và 10 request TCP mới pass. Sau 45 phút, mapping count trở lại 40.000 và errors tái xuất. Hãy phân loại hành động và chỉ ra ít nhất hai phép kiểm để tìm nguyên nhân gốc.

**Lời giải:** Restart là **temporary restoration/mitigation**, không phải root fix vì cùng failure mechanism **tái diễn ở điều kiện state accumulation**. Cần kiểm allocation failures theo NAT pool/IP/port/protocol, connection churn và session age, client retry/reuse patterns, connection lifecycle và giới hạn tài nguyên. Corrective action có thể là sửa connection leak/timeout mismatch hoặc capacity/sizing đã được chứng minh. Validation phải bao phủ **thời gian/tải từng tạo 40.000 mappings**, không chỉ 10 SYN sau restart.

### Bài B — BGP tunnel mới hoạt động, tuyến cũ đã được sửa?

**Đề:** Site A bị TCP timeout khi sử dụng Tunnel-1; chuyển sang Tunnel-2 thì HTTPS/200. Cả hai IKE SA established, BGP peer đều `Established`. Người trực ca báo «root cause VPN đã sửa». Đúng hay sai?

**Lời giải:** **Chưa đủ.** Tunnel-2 chứng minh một **đường tránh** phục vụ transaction cụ thể. Cần kiểm effective FIB/route selection của Tunnel-1, return source sau NAT, SA selectors, firewall states và dataplane counters, cùng điều kiện failover. Nếu tunnel-1 vẫn sai, chỉ được gọi **mitigated by reroute**. Root correction được công nhận khi giải được mechanism của Tunnel-1 và kiểm forward/return path bằng test được phép.

### Bài C — Một phép ping có đủ để đóng incident?

**Đề:** Sau khi sửa NACL, engineer ping `10.20.2.80` thành công từ VPN gateway. Partner client `10.10.1.25` trước đó gọi HTTPS/443 timeout. Bài kiểm tối thiểu nào phù hợp?

**Lời giải:** Ping chỉ là ICMP từ **source gateway**, khác forwarded client/zone/TCP port. Cần thử **đúng partner client** tới FQDN/IP và TCP/443, xác nhận TLS SNI/cert/HTTP business request; capture/flow logs kiểm SYN/SYN-ACK/return and original/translated tuples. Với stateless NACL, kiểm egress reply tới client **ephemeral destination port**. Đồng thời negative security test giữ denied sources bị chặn. Ping pass là bằng chứng hẹp, không đủ đóng incident.

### Bài D — HTTP 504 giảm nhờ tăng timeout

**Đề:** Proxy timeout là 3s, backend DB query p99 6s. Đổi timeout thành 10s làm HTTP 504 giảm từ 15% còn 1%, nhưng end-to-end p99 tăng từ 3s lên 8s. Có thể gọi root fixed?

**Lời giải:** **Không** nếu root là DB slow/pool exhaustion. Timeout thay đổi **điểm xảy ra error**, có thể giảm số 504 nhưng làm user chờ lâu hơn và giữ resources. Cần xác định request budget/DB performance, slow queries, active/pending pool, queue time, deadline và retries. Fix gốc nhắm vào query/resource contention và validation đo **correctness, latency, error rate, throughput/capacity**, không chỉ HTTP status.

### Bài E — Phân loại ba trạng thái theo timeline

**Đề:** (1) 10:00 outage BGP; (2) 10:05 traffic chuyển sang backup, khách hàng được phục vụ; (3) 11:00 sửa route policy trên primary; (4) 11:10 route lookup ở primary đúng; (5) chưa thử traffic thật qua primary vì test window chưa được phê duyệt. Gán trạng thái.

**Lời giải:**

~~~text
10:00  IMPACT_ACTIVE
10:05  SERVICE_RESTORED via WORKAROUND_ACTIVE
11:00  FIX_APPLIED_PENDING_VALIDATION
11:10  ROUTING_CONFIG_VERIFIED (một lớp)
       ROOT_CAUSE_FIX_NOT_YET_END_TO_END_VALIDATED
~~~

Effective route đúng là tín hiệu cần nhưng chưa đủ cho **TCP/TLS/HTTP** và return/firewall state; có thể đóng impact incident theo policy khi backup ổn và giữ corrective follow-up có owner, thay vì ghi «permanent fix confirmed».

### Bài F — Một sửa firewall thành công về chức năng nhưng thất bại bảo mật

**Đề:** Trong incident, NACL được đổi từ allow partner `198.51.100.0/24` sang allow `0.0.0.0/0` trên TCP/443; các phép HTTP từ partner đều pass. Chuyên viên bảo «xác minh PASS» vì users truy cập lại.

**Lời giải:** Chỉ **functional positive test** pass; **security acceptance FAIL** vì mở inbound vượt hợp đồng. Cần kiểm actual source CIDR sau NAT/LB, NACL/SG/firewall rule priorities và route reply; đề xuất least-privilege change có phê duyệt. Thực hiện authorized positive và negative tests, kiểm không mở backend ngoài ý muốn, và ghi/remove temporary exception với owner/expiry. Không đổi «không thấy abuse» thành bằng chứng policy an toàn.

### Bài G — DNS TTL và thời gian theo dõi

**Đề:** Sau khi authoritative DNS record được sửa, resolver R1 vẫn trả IP cũ thêm 20 phút; resolver R2 trả IP mới. Team xác nhận một `curl` từ máy dùng R2 thành công rồi đóng ticket. Cần kiểm gì để nói khách hàng đã phục hồi?

**Lời giải:** Xác minh DNS answer/TTL của **R1 và các resolver/client bị ảnh hưởng**, actual TCP destination IP, A/AAAA/split DNS, SNI/TLS/HTTP khi cache cập nhật; nếu còn clients sử dụng IP cũ, giữ workaround frontend/route cũ hợp lệ nếu thiết kế cho phép. Corrective action là sửa **record publication/rollover/TTL strategy** và theo dõi qua caching horizon liên quan; một R2 success chỉ chứng minh R2 path.

### Bài H — Error rate về 0 khi không còn requests

**Đề:** Trước failover, proxy ghi 600 requests/giây và 60 lỗi/giây (10%). Sau khi cô lập backend, dashboard ghi 0 lỗi/giây nhưng cùng lúc traffic về 0 request/giây; khách hàng vẫn timeout ở client. Kết luận «phục hồi 100%» đúng không?

**Lời giải:** **Sai.** Tỷ lệ lỗi `failed/total` tại proxy có mẫu số **0**, nên không thể coi là 0% hoặc 100% availability. Traffic có thể bị drop **trước proxy** hoặc telemetry/source bị mất. Kiểm client connect attempts, LB/firewall data, target selection, exporter `up` và DNS. Chỉ khi **số user operations đủ đại diện** lại thành công mới có evidence phục hồi theo scope.

### Bài I — So sánh 5-minute average với outage 4 giây

**Đề:** Dịch vụ nhận đều 100 requests/s trong 60 giây. Có outage hoàn toàn 4 giây; các request khác đều pass. Tính failure rate một phút. Có được dùng tỷ lệ này phủ định việc khách hàng gặp 100% outage trong 4 giây?

**Lời giải:**

~~~text
Total requests  = 100 * 60 = 6,000
Failed requests = 100 *  4 =   400
One-minute error rate = 400/6,000 = 6.67%
Within the 4-second outage = 100% error rate
~~~

Hai số mô tả hai **temporal scopes** khác nhau. Một dashboard average cho 60 giây có thể cho mức ~6,67% dù **toàn bộ requests trong 4 giây** thất bại. Khi đánh giá sau sửa, xem đúng **thời gian và lớp giao dịch**; không gọi «xanh» chỉ vì cửa sổ lớn pha loãng spike.

### Bài J — 0 lỗi trong 100 probes chứng minh gì?

**Đề:** Sau đổi route, chỉ một synthetic source thực hiện 100 TCP/HTTPS requests và không lỗi. Có thể nói xác suất lỗi bằng 0% với mọi clients không?

**Lời giải:** **Không.** Theo mô hình Bernoulli độc lập, các phép thử đại diện và đồng điều kiện, upper bound một phía 95% xấp xỉ bằng **3/100=3%** (rule of three), không bằng 0. Vì mọi probes đến từ **một source/path**, assumptions về đại diện cho ISP/AZ/IPv6/long-lived sessions có thể không đúng; không nên dùng bound này cho toàn population. Cần coverage matrix và lưu lượng thực/monitoring dài hơn theo trigger.

### Bài K — Rollback route nhưng sessions cũ không hồi phục

**Đề:** Một thay đổi PBR khiến reply qua firewall F2 không có state. Rollback PBR làm new TCP connections pass, nhưng các HTTP/2 sessions cũ bị reset và một số clients chưa reconnect. Root cause đã sửa? Impact đã kết thúc?

**Lời giải:** PBR rollback **có thể** đã sửa forwarding mechanism cho **new connections**, nhưng **user impact chưa kết thúc hoàn toàn** nếu existing sessions không phục hồi hoặc users chưa reconnect. Báo tách: `ROUTE_POLICY_RESTORED`, `NEW_CONNECTIONS_PASS`, `LONG_LIVED_SESSIONS_IMPACTED`. Xác minh NAT/conntrack sync, session recovery/keepalive behavior, reconnect, request correctness và monitor. Nếu PBR change chưa có review/prevention, follow-up cải thiện quy trình vẫn mở.

### Bài L — Một thay đổi ảnh hưởng DNS, TLS và HTTP cùng lúc

**Đề:** Cùng deploy thay DNS A, LB certificate và backend image; outage TLS handshake bắt đầu ngay sau đó. Rollback cả ba khiến lỗi hết. Có thể quy root cause cho certificate không?

**Lời giải:** **Chưa thể quy duy nhất.** Rollback đồng thời làm thay đổi nhiều biến. Cần client TLS error/alert/handshake trace, SNI/SAN/chain/trust store, actual DNS destination, LB listener/target selection và config diffs. Có thể dùng staging/canary kiểm từng thành phần được phê duyệt để xác định mechanism; không tái triển khai cấu hình lỗi trực tiếp cho mọi clients để thỏa mãn tính nhân quả. Ghi **root cause suspected** khi chỉ có correlation.

### Bài M — Biện pháp tạm hết hạn vào lúc nào?

**Đề:** Incident được mitigate bằng firewall exception allow thêm `198.51.100.40/32`. Owner phát hiện IP đó chỉ là temporary NAT egress, có thể đổi sau 48 giờ. Team muốn giữ rule vô thời hạn vì «không có lỗi nữa».

**Lời giải:** Một exception cần **owner, justification, authorized source identity, expiry, review trigger, monitoring, least privilege**; không giữ dựa vào silence của errors. Cần kiểm hợp đồng partner IP egress, certificate/mTLS/API authentication nếu dùng, NAT changes và security logs, rồi thay bằng policy đúng thiết kế có phê duyệt. Nếu exception hết hạn trước fix, cần **kế hoạch tiếp nối/rollback hợp lệ**, không tự mở CIDR toàn mạng.

### Bài N — Từ khôi phục tạm đến xác minh sửa gốc hoàn chỉnh

**Đề:** Một service gRPC bị disconnect sau 60 giây idle khi qua L7 proxy. Reconnect tự động giúp người dùng tiếp tục thao tác. Sau điều tra, kỹ sư xác nhận proxy idle timeout 60 giây không khớp hợp đồng keepalive/stream, và triển khai cấu hình mới có phê duyệt. Hãy lập bộ test kết luận.

**Lời giải:** Cần tách **(a) giảm tác động bằng reconnect** khỏi **(b) sửa timeout contract**. Bộ test gồm:

1. Một stream idle **lâu hơn threshold cũ** mà vẫn theo policy keepalive hợp lệ, đo HTTP/2 PING/GOAWAY/FIN/RST/deadline nếu có.
2. Streaming với **messages thực, backpressure và resume**, không chỉ unary healthcheck.
3. **New connections và existing connections** qua các proxy targets/AZs thực; không chỉ một instance.
4. Client retries/reconnects, operation correctness và resource usage/socket count dưới sustained traffic.
5. TLS/mTLS/security identity vẫn được xác minh, không bypass authentication.
6. Rollback criteria, coverage/time window, monitoring p95/p99, disconnect rate và pending requests; đánh dấu hạn chế nếu chưa thể test failover thật.

Nếu tất cả điều kiện được chứng minh trong phạm vi đã chọn và không còn chu kỳ disconnect cũ, có cơ sở gọi **corrective change validated for that scope**, không bảo đảm mọi kiểu stream trên toàn thế giới đều không thể lỗi.

### 19.1. Tự kiểm tra tư duy qua mười khẳng định

| Khẳng định | Đúng/Sai và lý do |
| --- | --- |
| «Sau restart request đầu tiên thành công, đã sửa root cause» | **Sai**; chưa kiểm cơ chế/tải/TTL/session age |
| «Mitigation sớm có thể đúng dù RCA chưa hoàn tất» | **Đúng**, nếu được phép, cân bằng rủi ro và lưu chứng cứ |
| «BGP peer Established chứng minh return path đúng» | **Sai**, route propagation/FIB/ACL/state có thể sai |
| «Một HTTP/200 ở /health đủ cho POST business endpoint» | **Sai**, workload/side effects/dependencies khác |
| «Change được phê duyệt vẫn cần rollback» | **Đúng**, thay đổi tốt vẫn có rủi ro ngoài dự kiến |
| «Tăng retry có thể giảm final failures nhưng tăng attempts/tải» | **Đúng**, cần denominator và retry budget |
| «Nếu không có requests, tỷ lệ lỗi chắc là 0%» | **Sai**, denominator bằng 0 không xác định |
| «MSS clamp xử lý mọi UDP/QUIC PMTU» | **Sai**, MSS chỉ thuộc TCP |
| «Phục hồi dịch vụ có thể được báo riêng với xác minh root cause» | **Đúng**, trạng thái và evidence khác nhau |
| «Negative security test là một phần xác minh correction firewall» | **Đúng**, phải giữ quyền truy cập theo hợp đồng |

## 20. Biên bản xác minh, điều kiện đóng incident và ghi nhớ

Một biên bản tốt không chỉ có «lệnh đã chạy» mà cho người khác biết **ai bị ảnh hưởng, cơ chế nào đã kiểm, trạng thái phục hồi và biện pháp tạm còn tồn tại**, kể cả khi nguyên nhân chưa được xác minh hoàn toàn.

### 20.1. Mẫu biên bản điều tra và khắc phục

~~~text
Incident ID / severity / incident commander / owner / timezone:
Thời điểm bắt đầu, phát hiện, mitigation, restoration, validation:
Triệu chứng khách hàng: nguyên văn error/status/deadline/latency:
Business transaction affected: URL/route/method, correctness:
Traffic population: user operation vs attempt, counts, SLI:
Client cohort/ISP/site/partner, source/egress IP, IPv4/IPv6:
Topology: DNS → LB → firewall/NAT/VPN/CNI → backend → dependency:
Frontend FQDN, A/AAAA, TTL/caches, real/virtual destination IP:
Original/translated TCP or UDP 5-tuple at relevant hops:
Forward/return FIB/route/PBR/BGP, tunnel/attachment, firewall state:
TLS SNI/SAN/CA/ALPN/mTLS and HTTP/gRPC request or stream IDs:
Packet and log evidence: source/hook/interface, time, sampling/drop:
Metric evidence: request volume, error numerator/denominator:
Latency: p50/p95/p99 and method/region/backend breakdown:
Change history: IDs/diffs, time, rollout, unrelated concurrent changes:
Technical failure mechanism: CONFIRMED / SUPPORTED / UNKNOWN:
Trigger vs contributing factors vs observability gaps:
Evidence for each causal link; counter-evidence and uncertainty:
Mitigation/workaround performed; approval; security implications:
Restoration scope: which clients/flows and timestamp proven:
Temporary exception owner/expiry/monitoring and removal criteria:
Corrective change ID/owner, exact resource, version, approval:
Pre-change snapshot, rollback procedure and quantitative triggers:
Canary cohort, affected-source positive tests, negative security tests:
Coverage matrix: zone/node/ISP/IP family/protocol/payload/idle/load:
Monitoring window and why sufficient for incident trigger:
Post-change metrics, packet captures and functional outcomes:
Uncovered conditions and residual risks:
Final impact status and permanent correction validation status:
Follow-up tickets, named owners, test/automation/alert work:
Date/time of next reassessment or scheduled operational review:
~~~

### 20.2. Gợi ý phân tách mốc phục hồi và sửa gốc

Các chỉ số thời gian như **MTTR/MTTD/RTO** cần định nghĩa theo quy trình tổ chức; «time to restore» và «time to repair» đôi khi được cùng gọi MTTR nhưng **không nhất thiết cùng thời điểm kết thúc**.

~~~text
T0 = 09:00  User impact begins
T1 = 09:03  On-call detects incident
T2 = 09:08  Mitigation enabled (reroute approved)
T3 = 09:10  Affected clients end-to-end restored
T4 = 11:00  Root cause evidence confirmed
T5 = 15:00  Corrective route/policy change deployed
T6 = 17:00  Validation window complete for chosen scope

Impact duration as observed = T3 - T0 = 10 minutes.
Time from detection to restoration = T3 - T1 = 7 minutes.
Root-cause correction time ≠ initial service restoration time.
~~~

Đây là timeline minh họa. **RTO** thường là mục tiêu thời gian phục hồi được xác định trước theo khả năng nghiệp vụ; số thực đo để so sánh phải theo đúng định nghĩa của SLO/incident policy. Không trộn **mục tiêu** với **kết quả thực**. **RPO** liên quan mức mất dữ liệu có thể chấp nhận trong disaster recovery; không phải chỉ số mặc định để xác minh mọi lỗi kết nối TCP.

### 20.3. Checklist đóng ảnh hưởng người dùng

- Phạm vi impacted clients/routes/IP family được mô tả, không chỉ «service xanh».
- Request volume và client success/failure evidence đáng tin; không bị **mẫu số bằng 0** hoặc telemetry collector down.
- **Positive probes** từ đúng affected source và giao dịch nghiệp vụ pass, cùng response correctness nếu giao dịch có tác dụng.
- Những đường **không được phép** vẫn bị chặn, certificate verification/mTLS đúng, không còn temporary exposure ngoài hợp đồng.
- Các vùng/backend/versions được phục vụ và đường trả về tương ứng hoạt động; những vùng chưa kiểm được đánh dấu.
- Workaround/reroute/exception đang áp dụng được ghi chính xác với owner, expiry và monitoring.
- Không có active error trend đủ nghiêm trọng theo SLO/incident policy trong thời gian đã định, có lưu ý ingestion lag và sampling.
- Stakeholders biết **impact restored** không đồng nghĩa corrective action đã được xác minh nếu vẫn còn work.

### 20.4. Checklist công nhận sửa nguyên nhân gốc

- Cơ chế được mô tả ở **đúng lớp và chặng**: DNS cache/record, effective route, firewall/NAT state, PMTU, TCP, TLS, LB, JVM/app/DB.
- Có dữ liệu **trước đổi** hoặc reproduction/lab/counter-evidence đủ mạnh để liên kết symptom→mechanism.
- Thay đổi nhắm vào cơ chế đã chứng minh, không chỉ reset state, tăng timeout hoặc chuyển backend tránh lỗi.
- **Same trigger** được kiểm bằng phương án an toàn: TTL/idle timeout, NAT session churn, route failover, payload lớn, scaling hoặc certificate rotation.
- Positive/negative security tests và regression tests cho những luồng không lỗi trước đó đạt mục tiêu.
- Monitoring window đủ **thời gian/lưu lượng** cho cơ chế cũ tái xuất và có bằng chứng chỉ số/traces/captures tương ứng.
- Rollback được kiểm về mặt thủ tục; trạng thái existing connections/caches không bị giả định sẽ phục hồi tức thì.
- Mức tự tin, residual risks, gaps và người chịu trách nhiệm được ghi rõ, không hứa tuyệt đối «không bao giờ tái diễn».

### 20.5. Mẫu báo cáo tách ba trạng thái

~~~text
STATUS=SERVICE_RESTORED
  Affected partner source 198.51.100.40/32:
  DNS A/AAAA, TCP/443, TLS and HTTP/200 business request pass
  from 10:10 UTC; actual client error rate/denominator recorded.

MITIGATION=ACTIVE
  Traffic rerouted from VPN Tunnel-A to Tunnel-B by approved change.
  Tunnel-A remains excluded; owner and expiry/review documented.

ROOT_CAUSE=SUPPORTED_HYPOTHESIS
  Suspected more-specific return route via stateful Firewall-C.
  Evidence: route diff + after-reroute two-way TCP pcap.
  Missing: failing-hop packet/flow capture before reroute.

CORRECTIVE_CHANGE=PENDING_VALIDATION
  Route policy fix reviewed; no approved path-A test yet.
  Requires controlled end-to-end test + return route/state checks.

RISK=KNOWN
  Existing long-lived sessions may need reconnect on failback.
  Negative security tests and IPv6 were not yet covered.

FOLLOW_UP
  Owner, exact change ID, rollback, next permitted test window.
~~~

Các nhãn trạng thái là **ví dụ**, không nhất thiết là enum của công cụ incident trong tổ chức. Điều quan trọng là **có thể đồng thời báo service restored và root correction still pending** mà không tạo mâu thuẫn.

### 20.6. Năm câu hỏi trước khi nhấn «Resolved»

1. **Khách hàng nào thật sự đã phục hồi?** Có request/connection evidence từ đúng path và đủ tải, hay chỉ probe từ nội bộ?
2. **Bằng chứng nào chỉ ra cơ chế gốc?** Có counter/packet/log phù hợp trước và sau, hay chỉ correlation sau restart?
3. **Điều gì còn tạm?** Route backup, NAT reset, allow firewall, DNS bypass, cache fallback, retries, long-lived session recovery?
4. **Làm thế nào biết không tái diễn trong điều kiện cũ?** Đã kiểm TTL, idle, load, payload, failover, certificate renewal hoặc thread/state accumulation chưa?
5. **Bảo mật và nghiệp vụ có còn đúng?** HTTPS identity, unauthorized-source deny, data correctness, p99/SLI, resource capacity, risk owner?

Nếu thiếu câu trả lời thứ hai hoặc thứ tư, có thể vẫn **đóng phần ứng cứu khách hàng theo policy** nhưng phải giữ ticket sửa gốc/follow-up; không đánh dấu permanent fix validated.

### 20.7. Điều cần ghi nhớ

**Phục hồi tạm thời trả lời «dịch vụ đã có thể chạy trở lại trong phạm vi nào?»; sửa nguyên nhân gốc trả lời «cơ chế nào tạo lỗi đã được loại bỏ và chứng minh bằng cách nào?»**. Một restart, failover, bypass DNS, đổi LB target, tăng timeout, mở firewall hoặc tăng resource pool có thể **giảm tác động ngay**, nhưng cũng có thể chỉ reset state, chuyển traffic khỏi đường lỗi hoặc che triệu chứng. Tác động giảm không tự chứng minh causal mechanism đã được sửa.

**Xác minh phải vừa tích cực vừa giới hạn đúng phạm vi.** TCP handshake pass không chứng minh TLS/HTTP; HTTP healthcheck pass không kiểm business transaction; IPv4 pass không chứng minh IPv6; metrics không ghi 5xx khi không có traffic không phải dấu hiệu khỏe; route forward đúng không bảo đảm return path qua firewall/NAT state. Với mỗi kết luận, nêu **client source, đích, protocol, packet/request identity, timestamp, sampling, điều kiện test và rủi ro còn lại**.

Trong **NETWORK_TROUBLESHOOTING**, hãy **giảm thiểu có phê duyệt khi cần → giữ bằng chứng → khoanh vùng chặng lỗi bằng DNS/IP/route/TCP/TLS/HTTP và log/pcap → xác định cơ chế có phản chứng → sửa nhỏ với canary/rollback → đo lại đúng traffic, tải và bảo mật → theo dõi đủ thời gian trigger có thể tái diễn → báo riêng service restoration và permanent remediation**. Khi chưa có chứng cứ nhân quả và phép xác minh bao phủ đúng đường, **không gọi một lần restart thành công hay một dashboard xanh là đã sửa nguyên nhân gốc**.
