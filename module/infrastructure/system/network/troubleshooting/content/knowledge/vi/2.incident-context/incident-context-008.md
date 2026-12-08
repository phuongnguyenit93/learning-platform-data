# Tạo ma trận so sánh nguồn hoặc đích đang hoạt động với nơi gặp lỗi

Một người dùng báo: “Ứng dụng nội bộ bị lỗi mạng.” Đồng nghiệp ở phòng bên vẫn truy cập bình thường; máy chủ A trả HTTP 200, còn máy chủ B timeout. Nếu chỉ chạy `ping` trên máy gặp lỗi rồi thay DNS hoặc firewall, ta chưa biết sự cố thực sự nằm ở đâu. **Ma trận so sánh nguồn × đích** giúp chuyển mô tả mơ hồ thành bằng chứng có cấu trúc: từ **nguồn nào**, tới **đích nào**, sử dụng **giao thức và điều kiện gì**, kết quả **thành công hay thất bại tại bước nào**.

Bài thuộc chương **Bối cảnh sự cố** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn quy trình điều tra lỗi mạng từ xác định triệu chứng, phạm vi ảnh hưởng đến kiểm tra DNS, IP, routing, TCP, TLS và HTTP; sử dụng phép đo, packet capture và log để khoanh vùng nguyên nhân **thay vì thay đổi cấu hình theo phỏng đoán**. Ma trận là công cụ lập giả thuyết và thiết kế đối chứng, không phải phép chứng minh tuyệt đối rằng một thiết bị đang lỗi.

> **Lưu ý về ví dụ:** Tên như `app.lab.test`, `api.lab.test` và các địa chỉ IP trong bài là dữ liệu mô phỏng/phòng lab; không phải hệ thống đã được đo thật. Chỉ kiểm tra host và dịch vụ trong phạm vi được cấp quyền. Không chạy quét cổng, phát tải hay sửa cấu hình hàng loạt để tự động điền ma trận.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa đúng **nguồn, đích, phép thử, thời điểm và tiêu chí thành công** trước khi gọi một ô ma trận là “tốt” hay “lỗi”.
2. Thiết kế ma trận **nguồn × đích** và mở rộng theo mạng/VLAN/VPN, giao thức, hostname/IP, tài khoản, phiên bản ứng dụng và thời gian mà vẫn kiểm soát biến nhiễu.
3. Nhận ra các mẫu theo **hàng**, **cột**, **nhóm ô giao nhau**, **đường chéo** và **toàn bộ ma trận**, đồng thời nêu được các giả thuyết phù hợp.
4. Chọn các cặp đối chứng sao cho chỉ khác **một biến quan trọng** để phân biệt lỗi theo nguồn, đích, đường đi, chính sách hoặc tầng ứng dụng.
5. Dùng các công cụ đọc và quan sát: `dig`, `ip route`, `ping`, `traceroute`, `curl`, `openssl s_client`, `tcpdump`, `Test-NetConnection` và log dịch vụ.
6. Viết kết luận kèm **bằng chứng ủng hộ, giới hạn, mức độ tin cậy và phép thử kế tiếp**; xác minh lại toàn ma trận sau thay đổi được duyệt.

## 2. Vì sao cần ma trận thay cho một phép thử đơn lẻ?

Hai phát biểu dưới đây không tương đương:

- “Máy A không truy cập được ứng dụng.” Đây là **một quan sát**, nhưng chưa tách nguồn, DNS, tuyến và endpoint.
- “Trong 5 lượt đo cùng phút, client A của VLAN20 kết nối TCP tới VIP `10.50.0.20:443` timeout, trong khi client B ở VLAN10 tới đúng VIP/cổng đó hoàn tất TLS và nhận HTTP 200.” Đây là **đối chứng có phạm vi**: sự khác biệt có liên quan tới nguồn/VLAN hoặc đường đi của chúng, nhưng chưa xác định chắc rule/hop gây lỗi.

Nếu chỉ thay đổi cấu hình rồi chạy lại một kết nối, có thể sự cố đã hết vì DNS cache, load balancer chọn backend khác hoặc client mở connection mới. Ma trận giữ lại các đối chứng để nhận biết khi nào hiệu ứng chỉ xuất hiện ở một chiều của hệ thống.

Ma trận hỗ trợ ba công việc thiết yếu:

1. **Khoanh vùng (scope):** chỉ một nguồn, cả subnet, một đích, một nhóm backend, hay một giao thức?
2. **Phân biệt giả thuyết (differential diagnosis):** khác gì giữa ô tốt và ô lỗi? Những điểm chung nào được giữ cố định?
3. **Ưu tiên kiểm tra (next test):** đo tiếp ở chặng nào để phân biệt hai nguyên nhân có cùng biểu hiện?

Ma trận **không thay thế** topology, log hay packet capture. Nó quyết định **nên dùng chúng ở đâu**.

## 3. Định nghĩa trục nguồn: “cùng mạng” không phải một thuộc tính đủ

Một “nguồn” không chỉ là tên máy. Khi có NAT, VPN hoặc proxy, **nguồn mà firewall/server nhìn thấy** có thể khác nguồn trên laptop. Phiếu nhận dạng nguồn nên ghi:

| Thuộc tính nguồn | Ví dụ mô phỏng | Vì sao quan trọng |
|---|---|---|
| Thiết bị/process | LAP-17, trình duyệt và phiên bản | Một app có proxy/cache khác terminal |
| IP nguồn nội bộ | `10.10.20.25` | ACL, route, NAT và subnet |
| VLAN/SSID/port | VLAN20 qua AP-A | L2/L3 policy và wireless issues |
| Gateway/VRF | `10.10.20.1`, VRF Corp | Route/policy routing khác |
| VPN/ZTNA | Bật, profile Corp-VPN | Tunnel, split route, DNS, MTU |
| IP nguồn sau NAT | `203.0.113.25` (giả lập) | Upstream firewall/server nhìn thấy địa chỉ này |
| Proxy/egress | Corp-Proxy-A hoặc direct | Kết nối tới đích có thể phát từ proxy |
| Người dùng/quyền | Tài khoản test được cấp quyền | HTTP 401/403 có thể theo identity |
| IPv4/IPv6 | IPv4 đang dùng, AAAA cũng tồn tại | Happy Eyeballs và route dual stack |
| Vị trí/thời gian | Chi nhánh 1, ca sáng | Congestion, DNS/CDN và lỗi theo thời gian |

Khi ghi `Source A = VLAN20`, đó là một **nhóm nguồn**, không phải một máy thử duy nhất. Nếu nhóm gồm nhiều model/driver hoặc proxy khác nhau, phải ghi số lượng mẫu và phân tách theo biến có ý nghĩa.

Ví dụ, hai máy cùng VLAN20 có thể vẫn đi khác đường vì một máy dùng VPN còn máy kia direct; kết luận “cả VLAN bị lỗi” khi mới đo một máy là quá mức.

## 4. Định nghĩa trục đích: FQDN, VIP, node và dịch vụ không đồng nhất

“Truy cập cùng ứng dụng” không nhất thiết là “truy cập cùng máy chủ”. Một FQDN có thể trả nhiều A/AAAA, load balancer chọn backend, DNS split-horizon và CDN/proxy có thể thay endpoint theo nguồn.

| Thuộc tính đích | Ví dụ mô phỏng | Câu hỏi |
|---|---|---|
| FQDN/URL | `https://app.lab.test/health` | Đúng tên ứng dụng không? |
| DNS resolver/view | Resolver của VLAN20 hoặc VPN | Hai nguồn hỏi cùng DNS không? |
| IP đích được chọn | `10.50.0.20` | Có thật cùng endpoint không? |
| Port/protocol | TCP/443; hoặc QUIC/UDP443 | Phép thử có cùng transport không? |
| TLS SNI/ALPN | `app.lab.test`, HTTP/2 | Có chọn đúng virtual host/cert không? |
| VIP/load balancer | VIP `10.50.0.20` | Có backend/pool member nào khác nhau? |
| Backend thực | APP-A hoặc APP-B | Lỗi ở node hay phía trước LB? |
| API path/request | `GET /health` | Có cùng nghiệp vụ/auth không? |
| Khu vực/zone | DC-A, DC-B | Route, firewall, availability zone khác? |

**Đừng so** `curl https://app.lab.test` từ A với `ping 10.50.0.21` từ B và gọi đó là hai ô của một ma trận “cùng phép thử”. Giao thức, đích và tiêu chí thành công khác nhau; kết quả không so sánh trực tiếp được.

Nếu cần cố định IP nhưng giữ hostname/SNI/HTTP Host trong lab, một phép thử có ích là:

```bash
# IP đích giả lập; vẫn giữ hostname để TLS SNI, Host và certificate check đúng
curl --resolve app.lab.test:443:10.50.0.20 \
  --connect-timeout 4 --max-time 15 \
  https://app.lab.test/health
```

Khi có **forward proxy**, lệnh `--resolve` có thể không ép IP origin trên chặng thực của client; phải xác nhận proxy và điểm TLS termination trước khi diễn giải.

## 5. Chuẩn hóa phép thử và cách ký hiệu ô

Một ô ma trận là kết quả của **một phép thử xác định**, không chỉ là nhãn “OK/Fail” mơ hồ. Bản ghi ô tối thiểu gồm:

```text
Source:       LAP-17, 10.10.20.25, VLAN20, no VPN
Destination:  app.lab.test -> 10.50.0.20, TCP/443, SNI=app.lab.test
Test:         curl GET /health, TLS verification enabled
Time:         2026-12-08T09:00:00+07:00
Samples:      5 requests over 60 s; new TCP connection per sample
Result:       0/5 HTTP 200; 5/5 TCP connect timeout
Evidence:     curl verbose + client packet trace + firewall ticket log
```

Các mẫu số, mã HTTP và khoảng thời gian phải được ghi **từ dữ liệu thực** trong ca điều tra; bảng ở đây hoàn toàn giả lập.

### 5.1. Trạng thái khuyến nghị

| Ký hiệu | Ý nghĩa | Điều phải ghi |
|---|---|---|
| **OK** | Đạt tiêu chí đã định của phép thử | Kết quả, thời điểm, số mẫu |
| **FAIL-DNS** | Không phân giải tên theo yêu cầu | Resolver, QNAME/QTYPE, RCODE/timeout |
| **FAIL-ROUTE** | Không có đường hoặc lỗi reachability được xác nhận | IP/VRF, gateway, ICMP/log/route |
| **FAIL-TCP** | TCP handshake không hoàn tất hoặc bị reset ở bước xác định | SYN/SYN-ACK/RST/capture, cổng |
| **FAIL-TLS** | Lỗi TLS/cert/ALPN trước HTTP | TLS alert, cert/verify code, SNI |
| **FAIL-HTTP** | TCP/TLS đã được kiểm nhưng request HTTP lỗi | HTTP status, request ID, upstream |
| **DEGRADED** | Có phản hồi nhưng chất lượng không đạt | Tiêu chí latency/loss/retry đã thống nhất |
| **UNKNOWN** | Chưa đo hoặc chứng cứ không đủ | Thiếu gì, kế hoạch thu thập |
| **N/A** | Phép thử không áp dụng | Vì sao ô không được đo |

Không dùng `FAIL` chung chung trong bảng cuối nếu có thể phân loại theo **bước đầu tiên hỏng**. **HTTP 503 không đồng nghĩa TCP connect fail**; HTTP 401/403 có thể đúng chính sách, không phải sự cố mạng. **Ping ICMP bị chặn** không chứng minh HTTPS không hoạt động.

### 5.2. Tiêu chí “thành công” phải theo nghiệp vụ

Một TCP handshake thành công là `OK-TCP`, **chưa phải** `OK-APP`. Một request `GET /health` trả 200 có thể không chạm database/đường auth mà nghiệp vụ thật dùng. Khi người dùng báo “thanh toán lỗi”, cần có tiêu chí đúng luồng thanh toán (request/response được phép thử hoặc log), không chỉ một endpoint health.

Với phép thử độ trễ, định nghĩa rõ ngưỡng từ SLO/SLA hoặc baseline nội bộ: ví dụ “p95 HTTP response time vượt ngưỡng SLO của hệ thống trong cửa sổ 15 phút” **chỉ khi SLO ấy tồn tại và được chủ ứng dụng cung cấp**. Không tự đặt ngưỡng 100 ms là “mạng tốt” cho mọi dịch vụ.

## 6. Ma trận 2 × 2 cơ bản: giữ đích và so nguồn

Tình huống giả lập có hai nhóm nguồn và hai IP đích. Hai đích cùng phục vụ cùng API theo thiết kế nhưng là hai endpoint thực khác nhau.

| Nguồn \ Đích | D1: APP-A `10.50.0.21:443` | D2: APP-B `10.50.0.22:443` |
|---|---|---|
| **S1: Client VLAN10 `10.10.10.25`** | OK (5/5 HTTP 200) | OK (5/5 HTTP 200) |
| **S2: Client VLAN20 `10.10.20.25`** | FAIL-TCP (0/5, SYN timeout) | FAIL-TCP (0/5, SYN timeout) |

Các phép thử được thực hiện với **cùng FQDN/SNI, HTTP path, tài khoản, source interface policy và khoảng thời gian**, cố định IP đích riêng cho từng cột.

**Đọc mẫu:** cả hàng S2 lỗi, trong khi S1 tốt tới cả D1 và D2. Điều này gợi ý khác biệt liên quan tới **nguồn S2, VLAN20, gateway, ACL, NAT, VRF, VPN hoặc đoạn đường chung của S2**. Chưa đủ chứng cứ nói “router VLAN20 hỏng” hay “firewall chặn” nếu không có log/capture.

**Phép thử tiếp theo:** thử một máy S3 cùng VLAN20 nhưng khác host/driver, hoặc thử S2 chuyển sang mạng nguồn đối chứng theo quy trình; capture SYN từ S2 ở client, firewall ingress/egress, server; so route và policy. Nếu S3 cũng lỗi, giả thuyết theo **VLAN/policy chung** mạnh hơn. Nếu S3 tốt, kiểm chính sách theo device/IP/account hoặc proxy cục bộ.

### 6.1. Biến thể: lỗi theo cột đích

| Nguồn \ Đích | D1: APP-A | D2: APP-B |
|---|---|---|
| S1: VLAN10 | OK | FAIL-TLS |
| S2: VLAN20 | OK | FAIL-TLS |

Khi **cùng cột D2 lỗi** ở nhiều nguồn và D1 tốt, ưu tiên **endpoint D2, TLS termination, cert/chain, policy đích, LB member hoặc đường chung tới D2**. Nếu `FAIL-TLS` là lỗi cert hết hạn, hãy kiểm **fingerprint và Not After thực sự nhận từ D2**, giờ của client, SNI và trust store; không kết luận đích hỏng chỉ từ dấu X trong bảng.

### 6.2. Biến thể: lỗi đường chéo

| Nguồn \ Đích | D1: APP-A | D2: APP-B |
|---|---|---|
| S1: VLAN10 | OK | FAIL-TCP |
| S2: VLAN20 | FAIL-TCP | OK |

Mẫu đường chéo **không phù hợp hoàn toàn** với giả thuyết “chỉ một nguồn lỗi” hoặc “chỉ một đích lỗi”. Khả năng là ACL theo **cặp source→destination**, policy routing/VRF, ECMP hash, NAT/firewall state, LB policy hoặc route về bất đối xứng. Cần kiểm **từng flow** và nơi hai đường đi khác nhau, không sửa cả VLAN hoặc cả server.

## 7. Đọc mẫu ma trận mà không lạm dụng suy luận

| Mẫu quan sát | Giả thuyết nên ưu tiên | Bằng chứng cần lấy |
|---|---|---|
| Một **hàng** lỗi trên nhiều đích | Nguồn, subnet, gateway, VPN, DNS/proxy chung, policy nguồn | Thêm nguồn cùng mạng, route, NAT, ingress ACL |
| Một **cột** lỗi từ nhiều nguồn | Endpoint/zone/backend, dịch vụ/port, policy đích | Thử IP đích, service logs, listener/LB |
| Chỉ **một ô** lỗi | Quy tắc theo cặp IP, một đường độc lập, context đặc thù | Capture từng chiều, firewall session, pbr/VRF |
| Lỗi **đường chéo** | Policy theo cặp, ECMP, route asymmetry, ACL/NAT | Flow 5-tuple, forwarding path, counters |
| **Mọi ô** lỗi cùng lúc | Hạ tầng chung, resolver dùng chung, thay đổi toàn hệ thống, đo sai | Đối chứng ngoài phạm vi, log hệ thống chung |
| Mọi ô **OK** nhưng app vẫn báo lỗi | Phép thử chưa đúng chức năng, cache/HTTP/identity/time | Request ID, user journey, temporal sample |
| Chỉ **IPv6** lỗi hoặc chỉ IPv4 tốt | Dual-stack routing, DNS AAAA, firewall IPv6 | Chốt IP family/route/ping6/TCP v6 |
| Chỉ **một khoảng giờ** lỗi | Congestion, batch job, renew cert, failover, DNS TTL hoặc rollout | Timeline, lưu lượng, sự kiện thay đổi, log |
| Chỉ **một tài khoản** lỗi | Auth/permission, token, SSO, policy identity | HTTP status, request ID, auth logs |
| Chỉ **một loại thiết bị/app** lỗi | TLS stack, proxy, driver, DNS cache, phiên bản app | So cùng mạng/đích với client khác |

**Ma trận biểu hiện phạm vi lỗi, không chứng minh nguyên nhân.** “Lỗi theo hàng” nghĩa là **các phép thử đã chọn** theo hàng đó lỗi trong cửa sổ đó; nếu không đo đủ các đích hoặc mẫu bị thiên lệch, vẫn có thể bỏ sót vấn đề ở đích.

## 8. Các biến nhiễu phá hỏng ma trận nếu không kiểm soát

### 8.1. DNS và endpoint không trùng

```text
S1: app.lab.test -> 10.50.0.21 (A)
S2: app.lab.test -> 10.50.0.22 (B)
```

Nếu S1 OK, S2 FAIL, bạn **chưa có đối chứng cùng đích**. Cần ghi resolver, A/AAAA, TTL/cache, split-horizon, CDN và thử cố định IP khi được phép. `DNS OK` cũng chỉ chứng minh một resolver trả đáp án, không chứng minh IP đích reachable.

### 8.2. VPN, NAT, proxy và mTLS

Cùng client có thể truy cập qua VPN hôm nay nhưng direct hôm qua. Một proxy có thể tự mở TLS tới backend; lúc đó “source” của backend là **proxy**, không phải laptop. Nếu endpoint áp ACL theo IP, kết quả chịu ảnh hưởng địa chỉ **sau SNAT**. Nếu dùng mTLS, thay tài khoản/thiết bị có thể thay **chứng thư client** và trust policy server.

Tài liệu phép thử nên ghi rõ **client→proxy** hay **proxy→backend** đang được đo, original/translated tuple và ai kết thúc TLS.

### 8.3. Connection pooling, cache, sticky routing

- HTTP/2 có thể gửi nhiều request trên **một TCP connection**. 100 request thành công không tương đương thử 100 hash flow ECMP.
- Trình duyệt cache DNS và HTTP response; “truy cập được” có thể không gửi lưu lượng mới tới backend.
- Load balancer có **session affinity/sticky cookie**; hai nguồn có thể được gán backend khác nhau.
- Retry của SDK có thể ẩn lỗi từng lần kết nối, nên người dùng chỉ thấy request chậm thay vì timeout.
- Các lần thử không cùng thời điểm có thể chịu thay đổi deployment, route hoặc tải.

Khi muốn kiểm **phân phối theo luồng**, phải ghi cổng nguồn, 5-tuple, có phải connection mới không và backend/next-hop được xác nhận; đừng chỉ đếm HTTP request.

### 8.4. Kết quả không rõ không được tự điền

Nếu chỉ có màn hình “site can't be reached” mà thiếu log DNS/TCP, hãy để ô **UNKNOWN** hoặc `FAIL-UNCLASSIFIED` và ghi phép thử cần bổ sung. Điền `FAIL-DNS` vì người dùng nói “không tìm thấy trang” có thể khiến cả nhóm đi sai hướng.

## 9. Quy trình sáu bước xây dựng ma trận có đối chứng

**Bước 1 — Chốt triệu chứng có thể đo.** Từ câu “thỉnh thoảng không vào được CRM”, xác định máy/nhóm người dùng, FQDN và URL, thời điểm, cổng/giao thức, thông báo lỗi, số mẫu và ảnh hưởng nghiệp vụ. Phân biệt DNS lỗi, TCP timeout, TLS verify lỗi, HTTP 5xx hay tác vụ nghiệp vụ không hoàn tất.

**Bước 2 — Vẽ topology tối thiểu.** Chỉ cần các nút có thể phân nhánh nguồn hoặc đích:

```text
S1: Client VLAN10 -- GW-10 --┐
                            +-- FW/NAT -- R1 -- VIP -- APP-A (D1)
S2: Client VLAN20 -- GW-20 --┘                    └-- APP-B (D2)
```

Đánh dấu đường chung, gateway, VRF, DNS, proxy, NAT, load balancer và đường về. Đường chiều đi và về không nhất thiết trùng nhau.

**Bước 3 — Chọn cặp đối chứng.** Lấy hai nguồn tới **cùng một đích** và cùng một nguồn tới **hai đích**, tạo bảng 2 × 2 có ô tốt và ô lỗi. Giữ cố định FQDN/SNI, method/path, payload, identity, IP family, giao thức và khoảng thời gian khi có thể.

**Bước 4 — Phân tầng kết quả.** Mỗi ô ghi DNS response, route, kết quả TCP, TLS và HTTP nếu phép thử đi tới được bước đó. Không đánh dấu `FAIL-TLS` nếu SYN chưa nhận được SYN-ACK.

**Bước 5 — Phát hiện mẫu, đặt giả thuyết.** Một hàng lỗi gợi ý biến nguồn; một cột lỗi gợi ý biến đích; mẫu đường chéo gợi ý policy theo cặp, NAT hoặc routing. Chọn một phép đo mới để **phân biệt hai giả thuyết cạnh tranh**, không đổi nhiều thông số một lúc.

**Bước 6 — Kiểm hồi quy.** Sau thay đổi được phê duyệt, đo lại các ô lỗi ban đầu, các ô đối chứng tốt và nhóm dễ bị ảnh hưởng. Kết quả từ một ô vừa chuyển sang OK chưa đủ để kết luận toàn bộ hệ thống đã phục hồi.

## 10. Ma trận nhiều chiều: dùng lát cắt để giảm biến nhiễu

Ngoài nguồn × đích, hệ thống còn khác IPv4/IPv6, VPN, tài khoản, phương thức HTTP, thời gian và loại client. Không cần lập một bảng khổng lồ chứa mọi tổ hợp. Dùng **ma trận lát cắt** (slice) và ghi điều kiện giữ cố định:

| Lát cắt | Hai trục so sánh | Điều kiện cần giữ cố định |
|---|---|---|
| M1 — TCP/443 | VLAN10/VLAN20 × VIP-A/VIP-B | Cùng IP family, port, cửa sổ thời gian |
| M2 — TLS | Nguồn A/B × node TLS A/B | Cùng SNI, trust policy và hostname |
| M3 — HTTP | Nguồn A/B × backend A/B | Cùng URL/path, method, token và request body |
| M4 — VPN | Cùng client có/không VPN × một VIP | Giữ app và đích; ghi source egress mới |
| M5 — IPv6 | Client A/B × địa chỉ v4/v6 của cùng app | Ghi route, DNS A/AAAA, policy riêng |
| M6 — Identity | User A/B × cùng API | Giữ thiết bị/đường, so auth và HTTP status |

Ví dụ pipeline cho mỗi ô:

```text
S1→D1: DNS OK | TCP OK | TLS OK | HTTP 200
S1→D2: DNS OK | TCP OK | TLS FAIL (cert expired)
S2→D1: DNS OK | TCP SYN timeout
S2→D2: DNS OK | TCP SYN timeout
```

Ở S2, lỗi TCP xảy ra **trước** bước kiểm chứng TLS; khi khôi phục TCP, lỗi TLS tại D2 có thể lộ ra. Không được tự điền S2→D2 là `FAIL-TLS` khi chưa kiểm được TLS. Mỗi ô có thể chứa nhiều vấn đề chưa biểu hiện do lỗi ở tầng trước.

**VPN là một biến tổng hợp**, có thể đồng thời đổi IP nguồn, route, DNS, MTU, proxy và policy. Bật/tắt VPN là phép thử khoanh vùng, **không** tự chứng minh riêng tunnel hay firewall đã hỏng.

## 11. Dùng công cụ trên Linux/macOS để thu kết quả cùng điều kiện

### 11.1. DNS và đường IP dự định

```bash
# Các địa chỉ hệ điều hành có thể dùng
getent ahosts app.lab.test

# Nếu phòng lab đã cấu hình resolver, thử chính xác IP resolver
dig @10.10.10.53 app.lab.test A +time=2 +tries=1
dig @10.10.20.53 app.lab.test AAAA +time=2 +tries=1

# Địa chỉ IP, bảng route, source-policy và neighbor
ip -br addr
ip -4 route
ip -4 rule
ip -4 route get 10.50.0.21
ip neigh show

# ICMP chỉ là probe riêng; cần kiểm endpoint cho phép ping không
ping -n -c 4 10.50.0.21
traceroute -n 10.50.0.21
```

Các IP/zone trên chỉ mang ý nghĩa trong lab đã dựng; nếu không có resolver ở địa chỉ ấy, timeout là bình thường. Ghi resolver trả kết quả, QNAME/QTYPE, RCODE, DNS A/AAAA, TTL và thời gian. `ip route get` cho biết đường chọn trên **máy chạy lệnh**, không chứng minh router downstream/FW/ECMP sẽ forwarding thành công. Traceroute probe có thể bị ICMP rate-limit hoặc đi nhánh hash khác ứng dụng; dấu sao ở một hop không chứng minh packet transit bị rơi.

### 11.2. Chốt IP đích nhưng giữ SNI và HTTP Host

```bash
# Chạy trên nguồn A rồi nguồn B, ghi lại môi trường proxy/VPN
curl -4 -v --connect-timeout 4 --max-time 15 \
  --resolve app.lab.test:443:10.50.0.21 \
  https://app.lab.test/health

curl -4 -v --connect-timeout 4 --max-time 15 \
  --resolve app.lab.test:443:10.50.0.22 \
  https://app.lab.test/health

# Ghi mốc thời gian của các giai đoạn; curl version có thể khác nhau
curl -4 -sS -o /dev/null \
  --connect-timeout 4 --max-time 15 \
  --resolve app.lab.test:443:10.50.0.21 \
  -w 'ip=%{remote_ip} code=%{http_code} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://app.lab.test/health
```

`curl` dùng phương thức và path cụ thể; nếu chỉ `/health` được, chưa chứng minh luồng nghiệp vụ đã được phục hồi. Các trường `time_*` là **mốc tích lũy từ lúc phép thử bắt đầu**, không phải thời lượng độc lập của mỗi giai đoạn. `--resolve` không chắc ép IP origin nếu ứng dụng đi qua forward proxy; xác minh kết nối thực.

**Không dùng `curl -k` để tạo ô OK-TLS**. Bỏ qua certificate validation là thay điều kiện bảo mật, không chứng minh TLS có chain và hostname hợp lệ.

### 11.3. Khi cần so chứng thư của hai đích TLS

```bash
openssl s_client -connect 10.50.0.21:443 \
  -servername app.lab.test -verify_hostname app.lab.test \
  -verify_return_error </dev/null

openssl s_client -connect 10.50.0.22:443 \
  -servername app.lab.test -verify_hostname app.lab.test \
  -verify_return_error </dev/null
```

Ghi fingerprint SHA-256, SAN, Not Before/Not After theo UTC, chain và verify error từ **endpoint đang phục vụ**. `CONNECTED` chỉ cho thấy TCP kết nối; chưa chứng minh hostname/chain verify thành công. Với TLS 1.3, capture không có session secrets có thể không nhìn thấy chi tiết Certificate.

## 12. Công cụ tương đương trên Windows

```powershell
# Địa chỉ, DNS resolver và route của nguồn
Get-NetIPConfiguration
Get-DnsClientServerAddress
Get-NetRoute
Resolve-DnsName -Name app.lab.test -Type A
Resolve-DnsName -Name app.lab.test -Type AAAA

# Chỉ kiểm TCP connect; không kiểm TLS/HTTP
Test-NetConnection -ComputerName 10.50.0.21 -Port 443 -InformationLevel Detailed
Test-NetConnection -ComputerName 10.50.0.22 -Port 443 -InformationLevel Detailed

# Nếu curl.exe hỗ trợ --resolve, kiểm TLS + HTTP cùng hostname
curl.exe -v --connect-timeout 4 --max-time 15 --resolve app.lab.test:443:10.50.0.21 https://app.lab.test/health

# Thời gian UTC để đối chiếu timestamp/log và certificate
(Get-Date).ToUniversalTime().ToString("o")
```

`Test-NetConnection -Port` là kiểm **TCP**, không phải UDP/443, TLS certificate hay HTTP. `Resolve-DnsName` có thể khác đường phân giải của trình duyệt có cache/DoH, proxy hoặc split DNS. TLS backend/trust store của `curl.exe` có thể khác browser/Java/.NET; ghi rõ client dùng gì khi so.

Nếu cần capture trên Windows, dùng Wireshark/Npcap, Packet Monitor hoặc giải pháp được doanh nghiệp phê duyệt; một số công cụ tạo file/thu dữ liệu nhạy cảm và cần quyền quản trị. Không restart adapter, flush DNS hay thay route trước khi lấy baseline, vì điều đó có thể làm mất hiện tượng cần điều tra.

## 13. Packet capture: từ ô FAIL tới chặng đầu tiên khác biệt

### 13.1. Chốt 5-tuple và mốc thời gian

Giả sử ô S2→D1 ghi `FAIL-TCP`:

```text
Client 10.10.20.25:53124 → VIP 10.50.0.21:443/TCP
Time: 2026-12-08T09:01:10+07:00
Result: SYN retransmission, no SYN-ACK observed at client
```

Trên client Linux, với quyền và interface thích hợp:

```bash
sudo tcpdump -ni eth0 -tttt -c 100 'tcp and host 10.50.0.21 and port 443'
```

Capture cho thấy client **quan sát SYN đi ra, chưa nhận phản hồi phù hợp**; nó không chứng minh server chết. Khi có NAT, 5-tuple sau firewall có thể khác source IP/port ban đầu. Đọc translation/session ID, không dùng cùng filter source-port ở mọi điểm nếu tuple đã bị dịch.

### 13.2. Đặt capture ở điểm phân nhánh

```text
S1 (OK) --- GW-10 ----┐
                      +--- FW/NAT ---- R1 ---- LB ---- D1 / D2
S2 (FAIL) -- GW-20 ---┘
```

Để tìm chặng lỗi, thu trong cùng cửa sổ ở:

1. Client S2 egress: SYN đúng tuple có rời giao diện thực không?
2. GW-20 ingress/egress: gói tới gateway và được chuyển tiếp không?
3. Firewall ingress/egress: policy allow/deny, NAT mapping, session state?
4. LB/VIP ingress: SYN tới VIP không, có bị chuyển tới backend khác?
5. Server ingress/egress: SYN có đến, trả SYN-ACK hoặc RST không?
6. Đường về: SYN-ACK từ server có qua thiết bị và tới client S2 không?

**SYN đến server nhưng SYN-ACK không đến client** gợi ý chiều về, stateful firewall, NAT, routing bất đối xứng hoặc packet loss. **SYN bị firewall deny** có log khớp tuple/time là bằng chứng mạnh hơn việc thiếu SYN ở server đơn lẻ.

Capture có thể thiếu gói do sai interface, SPAN quá tải, offload, filter sai, VRF khác hoặc đồng hồ lệch. Chỉ khi biết **ingress có gói và egress thiếu gói**, kết hợp log/counters phù hợp, mới có căn cứ khoanh rõ thiết bị gây drop.

### 13.3. Đã tới HTTP thì đổi tầng kiểm tra

Nếu cả hai ô cùng hoàn thành TCP và TLS nhưng D2 trả HTTP `503`, kiểm **request ID, load balancer pool, proxy/upstream và ứng dụng**. Không đi vòng nhiều lượt traceroute để giải thích `503` khi chưa có dấu hiệu vận chuyển mất gói.

Nếu app dùng **QUIC/HTTP3**, luồng trên UDP/443 không có TCP SYN; `Test-NetConnection -Port 443` chỉ thử TCP/443. Muốn so ma trận QUIC phải dùng phép thử QUIC thực và ghi rõ version, endpoint, kết quả handshake/HTTP3.

## 14. Timeline: ma trận phải gắn với cùng cửa sổ

Không gộp các ô thử **trước và sau rollout** hoặc lúc giờ cao điểm và lúc rảnh thành một trạng thái tĩnh.

| Thời điểm (GMT+7) | S1→D1 | S1→D2 | S2→D1 | S2→D2 | Sự kiện |
|---|---|---|---|---|---|
| 09:00 | OK | OK | FAIL-TCP | FAIL-TCP | Ticket được ghi |
| 09:05 | OK | OK | FAIL-TCP | FAIL-TCP | Thu log/capture |
| 09:12 | OK | OK | OK | OK | Thay đổi được phê duyệt áp dụng |
| 09:20 | OK | OK | OK | OK | Kiểm lại nghiệp vụ |

Bảng này hoàn toàn mô phỏng. **Hai mốc trùng thời gian không tự chứng minh nhân quả**; cần biết có change khác, failover tự động, cache hết hạn hay dịch vụ khôi phục tự nhiên.

### 14.1. Mẫu đo và trạng thái DEGRADED

Khi một ô có **8/10 kết nối mới thành công**, không nên gọi “OK” rồi bỏ qua hai lỗi hoặc gọi “FAIL hoàn toàn”. Ghi `8/10 success, 2/10 TCP timeout`, khoảng thời gian, client/port và có retry SDK không. Số mẫu nhỏ có độ bất định lớn; chọn số lần đo theo mức tải an toàn và tần suất lỗi thực.

Một ứng dụng dùng HTTP/2 keep-alive có thể đưa nhiều request lên **một TCP flow**. Nếu muốn tìm vấn đề ECMP per-flow, phải tạo và nhận dạng **nhiều connection thực**; không dùng số HTTP request thay cho số flow. Ghi rõ “new connection” hay “reused connection”.

### 14.2. Múi giờ và sai số đồng hồ

Dùng timestamp có offset như `2026-12-08T09:15:03.250+07:00`. Client, firewall, RADIUS, proxy và server có thể lưu UTC khác nhau; đối chiếu NTP và độ lệch clock. Nếu log hai máy lệch 5 giây trong khi lỗi 500 ms, thứ tự dòng chưa đủ để suy điểm đầu tiên lỗi. Không nhầm **thời điểm lỗi xuất hiện** với **thời điểm ứng dụng báo timeout** sau retry/heartbeat.

## 15. Case study A — Một hàng lỗi trên cả CRM và ERP

**Bối cảnh giả lập:** client VLAN10 vào CRM và ERP tốt, hai client VLAN20 không kết nối TCP/443 tới cả hai. DNS từ VLAN20 vẫn trả đúng IP.

| Nguồn \ Dịch vụ | CRM `10.50.0.21:443` | ERP `10.60.0.22:443` |
|---|---|---|
| LAP-A / VLAN10 | TCP/TLS/HTTP OK | TCP/TLS/HTTP OK |
| LAP-B / VLAN20 | FAIL-TCP: SYN timeout | FAIL-TCP: SYN timeout |
| LAP-C / VLAN20 | FAIL-TCP: SYN timeout | FAIL-TCP: SYN timeout |

**Phân tích:** mẫu theo hàng/nhóm nguồn gợi ý ACL, gateway VLAN20, policy route, VRF, NAT hoặc đường chung. Hai host VLAN20 cùng lỗi giúp giảm khả năng chỉ LAP-B có lỗi ứng dụng; vẫn phải xác nhận chúng dùng cùng VPN/proxy và IP family.

### Bằng chứng mở rộng

Giả sử capture client có SYN, GW-20 forward, firewall ingress nhận và log:

```text
2026-12-08T09:08:02Z src=10.10.20.25 dst=10.50.0.21 dport=443
protocol=tcp action=deny policy=VLAN20-INTERNAL-ACCESS

2026-12-08T09:08:03Z src=10.10.20.26 dst=10.60.0.22 dport=443
protocol=tcp action=deny policy=VLAN20-INTERNAL-ACCESS
```

Khi log khớp tuple/timestamp, có thể nói **rule đã deny hai flow đo được**. Muốn gọi là lỗi cấu hình, phải xác nhận **VLAN20 có được phép tới CRM/ERP theo thiết kế**. Một deny đúng chính sách không phải hạ tầng hỏng.

**Khắc phục minh họa:** sau phê duyệt, chủ sở hữu firewall điều chỉnh rule cụ thể nếu bị cấu hình sai; thử lại các ô VLAN20 và đối chứng VLAN10, kiểm TCP/TLS/HTTP và request nghiệp vụ. Không mở `any-any` hay thay DNS chỉ để thấy một phép thử thành công.

## 16. Case study B — Một cột lỗi vì node TLS phục vụ cert quá hạn

**Bối cảnh giả lập:** cùng FQDN `app.lab.test` có hai IP phía TLS termination. Cả hai nguồn đều tới IP-A được, nhưng IP-B hoàn tất TCP rồi TLS verification lỗi.

| Nguồn \ Node | D1: `10.50.0.21` | D2: `10.50.0.22` |
|---|---|---|
| VLAN10 | HTTP 200 | FAIL-TLS: expired |
| VPN VLAN30 | HTTP 200 | FAIL-TLS: expired |

Với **cùng SNI và giờ UTC tin cậy**, đầu ra minh họa:

```text
D1: leaf fingerprint SHA256-A, Not After=2027-02-01T00:00:00Z
D2: leaf fingerprint SHA256-B, Not After=2026-11-30T00:00:00Z
Client UTC reference=2026-12-08T09:00:00Z
```

**Suy luận:** D2 đang phục vụ chứng thư đã quá hạn **trong phép thử có điều kiện đã nêu**. Kiểm fingerprint trên network và chain thực, LB/CDN/ingress rollout, chứ không chỉ xem file cert được lưu ở một máy.

Nếu hai nguồn tới “cùng IP D2” nhưng nhận fingerprint khác nhau, phải xem TLS inspection, route tới backend khác hoặc SNI/proxy trước khi kết luận D2 là một node duy nhất.

**Hậu kiểm:** triển khai cert/chain đã được duyệt, xác nhận reload từng node; kiểm từ cả hai nguồn với `curl` không bỏ qua hostname/cert verification, sau đó HTTP 200 và nghiệp vụ thật.

## 17. Case study C — Lỗi một ô do chính sách theo cặp nguồn–đích

**Bối cảnh giả lập:** một gateway áp ACL theo source prefix và destination zone; không có mẫu lỗi toàn hàng hay toàn cột.

| Nguồn \ Đích | D1: `10.50.0.21` | D2: `10.60.0.22` |
|---|---|---|
| VLAN10 `10.10.10.0/24` | OK | OK |
| VLAN20 `10.10.20.0/24` | OK | FAIL-TCP |

Nếu chỉ một ô lỗi, phải kiểm **đúng cặp VLAN20→D2**: ACL object-group, destination port, rule priority, NAT translation, route về và đôi khi identity policy. Ma trận giúp tránh sửa cả VLAN20 hoặc cả D2.

**Đối chứng có ích:** thử thêm nguồn S3 cùng VLAN20 tới D2 và nguồn S4 ở VLAN10 tới D2, cùng đích IP/port, timestamp. Dùng firewall session log và capture. Nếu deny rule khớp cặp VLAN20→D2 còn các cặp khác allowed, đã có bằng chứng về policy; vẫn cần xác nhận rule có sai mục tiêu vận hành hay không.

**Không đồng nhất lỗi một ô với ACL.** Cũng có thể đường riêng, VRF, NAT session, ECMP hash hoặc backend yêu cầu chứng thư client từ một nhóm nguồn.

## 18. Case study D — Mẫu đường chéo do nhiều đường định tuyến

**Bối cảnh giả lập:** R1 có ECMP tới các prefix phía ứng dụng; chỉ một số flow đi qua next-hop bị sai policy hoặc thiếu route về. Ma trận 2 × 2:

| Nguồn \ Đích | D1 `10.50.0.21:443` | D2 `10.60.0.22:443` |
|---|---|---|
| S1 `10.10.10.25` | OK | FAIL-TCP: SYN timeout |
| S2 `10.10.20.25` | FAIL-TCP: SYN timeout | OK |

Điều này **không chứng minh ECMP chỉ từ hình dạng bảng**. Các 5-tuple nguồn/đích khác nhau có thể hash tới next-hop khác nhau, nhưng ACL theo cặp cũng tạo cùng mẫu.

### Kế hoạch phân biệt

1. Cố định IP đích, TCP/443, thời gian và phương thức kết nối; ghi **source port thực** từng TCP connection.
2. Kiểm FIB/route tại router, danh sách next-hop, VRF và policy route có áp dụng.
3. Dùng forwarding telemetry/counter/capture tại nhánh để xác nhận **flow nào thực sự đi next-hop nào**; đừng suy hash từ source port.
4. Nếu SYN tới server nhưng SYN-ACK không về, kiểm **route chiều về và stateful firewall**; ECMP có thể tạo đường bất đối xứng nhưng không phải mọi mạng bất đối xứng đều lỗi.
5. Nếu gói tới một next-hop rồi bị policy deny, ghi rule/session log khớp tuple; khắc phục policy theo thiết kế, không mặc định loại bỏ ECMP.

Nếu một router dùng hash chỉ IP nguồn/đích, việc đổi source port chưa chắc đổi đường. Nếu NAT ở phía trước, 5-tuple mà router hash có thể khác tuple client. Các phép thử phải phản ánh điều này.

**Bằng chứng tốt:** S1→D2 và S2→D1 chọn next-hop A (được telemetry xác nhận), firewall A có log deny đúng tuple; hai flow tốt đi next-hop B. Đây là bằng chứng về vấn đề trên **nhánh A**, không tự nói mọi luồng qua nhánh A đều sai chính sách.

## 19. Case study E — Ma trận “theo nguồn” thực ra do DNS split-view

**Bối cảnh giả lập:** người dùng nội bộ VLAN10 vào `app.lab.test` thành công, người dùng qua VPN VLAN30 timeout. Ban đầu ma trận một cột trông như lỗi nguồn:

| Nguồn | Thử theo FQDN `app.lab.test` |
|---|---|
| VLAN10 | OK |
| VPN VLAN30 | FAIL-TCP |

### Thu biến đã bỏ sót

```text
VLAN10 DNS:
  resolver=10.10.10.53
  app.lab.test -> 10.50.0.21

VPN VLAN30 DNS:
  resolver=10.30.0.53
  app.lab.test -> 10.50.0.22
```

Hai phép thử **không cùng IP đích**, nên chưa được gọi là “cùng đích chỉ khác nguồn”. Bổ sung ma trận cố định IP và giữ hostname/SNI:

| Nguồn \ IP đích | `10.50.0.21` | `10.50.0.22` |
|---|---|---|
| VLAN10 | OK | FAIL-TCP |
| VPN VLAN30 | OK | FAIL-TCP |

Mẫu sau điều khiển biến DNS cho thấy **cột IP D2 lỗi trên cả hai nguồn**. Khả năng nằm ở node D2/route tới D2 hoặc policy theo đích, không hẳn VPN. Cần kiểm tại D2, LB/policy và route hai chiều.

**Không kết luận split-view là cấu hình sai**: một tổ chức có thể cố ý cho các mạng nhận các IP khác nhau. Hãy kiểm yêu cầu thiết kế và xem D2 có được kỳ vọng hoạt động không. Tách hai vấn đề: (a) DNS có trả đúng IP theo view? (b) IP được trả có thực sự truy cập được?

Nếu hai đích có CDN hoặc backend khác nhau, khi ép IP phải giữ đúng hostname/SNI/Host; không bỏ qua TLS verification hay nói TCP OK là toàn bộ ứng dụng OK.

## 20. Case study F — Lỗi theo thời gian hoặc Wi-Fi roaming làm sai mẫu

**Bối cảnh giả lập:** một nhân viên di chuyển giữa AP-A và AP-B, cuộc gọi video gián đoạn. Nhân viên ở bàn làm việc không bị lỗi. Nếu so hai người ở hai thời điểm khác nhau, ta dễ ghi “chỉ nguồn S1 lỗi” dù thực tế S1 đang gặp chất lượng RF/roaming tạm thời.

### Ma trận có lát cắt thời gian

| Nguồn/điều kiện | Trước di chuyển | Trong di chuyển | Sau khi đứng yên |
|---|---|---|---|
| Laptop S1 qua Wi-Fi | Call OK | Audio dropout, packet gap | Call OK |
| Laptop S2 đứng yên cùng SSID | Call OK | Call OK | Call OK |
| Laptop S1 qua Ethernet (đối chứng nếu được phép) | Call OK | Không đo được trong di chuyển | Call OK |

Đây là ma trận **nguồn/điều kiện × thời gian**, không phải hoàn toàn ma trận source × destination. Nó là lát cắt phụ giúp giải thích vì sao ô theo nguồn không ổn định. Muốn trở lại bài toán nguồn × đích, hãy chọn hai đích (gateway và server cuộc gọi) rồi đo đồng bộ ở đúng thời điểm di chuyển.

Thu BSSID trước/sau, RSSI/SNR/retry, association/EAP log, packet loss gateway, route, VPN và **thời điểm app phát hiện timeout**. Roaming trùng thời gian lỗi có thể là nguyên nhân, phản ứng sau RF suy giảm, hoặc sự kiện trùng hợp; cần capture/log và đối chứng trước khi kết luận.

**Bẫy thời gian:** một app chỉ báo timeout sau 5 giây heartbeat dù packet bắt đầu mất trước đó. Không suy thời điểm packet đầu tiên mất từ đúng timestamp thông báo lỗi.

## 21. Khi nào phải đổi từ ma trận sang log nghiệp vụ?

Ma trận hữu ích để xác định vùng ảnh hưởng. Khi các ô TCP/TLS đều OK nhưng ứng dụng vẫn lỗi, cần chuyển trục từ **network endpoint** sang **request/backend/dependency**:

| Nguồn/đích | TCP | TLS | HTTP/ứng dụng | Bước điều tra |
|---|---|---|---|---|
| S1→API-A | OK | OK | HTTP 200 | Đối chứng tốt |
| S2→API-A | OK | OK | HTTP 403 | Kiểm identity/policy, token, WAF |
| S1→API-B | OK | OK | HTTP 503 | Kiểm upstream, deployment, backend health |
| S2→API-B | OK | OK | HTTP 503 | Củng cố giả thuyết theo backend/API-B |

Nếu chỉ một tài khoản nhận HTTP `403` từ cùng API nhưng người khác `200`, không nên chỉnh route hoặc firewall trước khi đọc log authorization/request ID. Nếu HTTP `503` xuất hiện cho nhiều nguồn tới API-B, kiểm backend/dependency; mã HTTP có thể do proxy trả, vì thế xác định **bên phát** dựa vào log/tracing.

Ở hệ thống microservices, một request người dùng có thể đi qua gateway → service A → service B → database. Mỗi chặng có IP, TLS, cổng và timeout riêng. Ma trận ban đầu client→gateway có thể **toàn OK**, còn ma trận **gateway/source service → backend destination** mới lộ lỗi. Hãy ghi rõ **mỗi ô thuộc chặng nào**, không lẫn việc browser vào được proxy với backend khỏe mạnh.

### 21.1. Dấu hiệu nên mở ma trận thứ cấp

- Client nhận HTTP `502/504` từ gateway, upstream TCP connect timeout theo log.
- API gateway trả 503 chỉ cho một upstream cluster.
- Chỉ các node application ở một AZ gọi DNS/database thất bại.
- Một service account bị `403` còn account khác thành công.
- Job chạy cùng worker nhưng chỉ lỗi khi đích object storage một vùng cụ thể.

Tạo ma trận mới **bằng cùng quy tắc đối chứng**, không mở rộng vô hạn ma trận cũ tới mức không còn xem được nguyên nhân.

## 22. Mẫu bảng điều tra sự cố có thể dùng lại

### 22.1. Ma trận kết quả tổng hợp

| Nguồn \ Đích (cùng điều kiện đo) | D1: IP1/TCP443 | D2: IP2/TCP443 | D3: DNS resolver/UDP53 |
|---|---|---|---|
| S1: VLAN10 / Client A | OK, 5/5 | OK, 5/5 | OK, 5/5 |
| S2: VLAN20 / Client B | FAIL-TCP, 0/5 | FAIL-TCP, 0/5 | OK, 5/5 |
| S3: VPN / Client C | UNKNOWN | OK, 5/5 | OK, 5/5 |

**Lưu ý:** cột D3 là **phép thử khác giao thức/đích**, chỉ giúp kiểm một phụ thuộc dùng chung, không được so trực tiếp với cột HTTP như cùng tiêu chí. Nếu không dùng phép thử DNS theo cột, nên tạo bảng phụ riêng về DNS để tránh lẫn đơn vị đo.

Các ô có `UNKNOWN` phải nêu lý do chưa đo. Không tự điền OK từ thông tin “máy khác chạy được” khi chưa biết IP/port/URL thực mà nó dùng. Một lần kiểm ping thành công có thể thêm chú thích `ICMP OK`, không đổi ô TCP/HTTPS thành OK.

### 22.2. Phiếu chi tiết cho mỗi ô

| Trường | Ví dụ giả lập |
|---|---|
| Ticket/cửa sổ đo | INC-NET-008; 2026-12-08 09:00–09:05 GMT+7 |
| Nguồn | LAP-B, `10.10.20.25`, VLAN20, không VPN |
| IP nguồn sau NAT | Chưa xác định (cần firewall session log) |
| Resolver/DNS answer | `10.10.20.53` → `app.lab.test A=10.50.0.21` |
| Đích | `10.50.0.21:443/TCP` |
| Tên/SNI | `app.lab.test` |
| HTTP test | `GET /health`, cùng account test, không bỏ TLS verify |
| Số mẫu và thời điểm | 5 connection mới trong 60 giây |
| Kết quả | 0/5 TCP handshake thành công |
| Client evidence | SYN retransmission, không SYN-ACK trong capture |
| Upstream evidence | Chưa có capture phía firewall/server |
| Phân loại | FAIL-TCP, chưa xác định điểm drop |
| Giả thuyết A | ACL/NAT theo VLAN20 |
| Giả thuyết B | Route chiều về không tới nguồn |
| Phép thử tiếp | Capture firewall ingress/egress, server và return route |
| Mức chắc chắn | Cao về triệu chứng TCP, thấp về root cause |

### 22.3. Mẫu kết luận có giới hạn rõ

> Trong cửa sổ đo, từ VLAN20 tới hai IP ứng dụng được chọn đều không hoàn tất TCP handshake, trong khi đối chứng VLAN10 tới cùng hai IP/cổng và cùng SNI thành công. DNS từ VLAN20 đã trả các IP dự kiến. Mẫu này thu hẹp sự cố tới đường/policy liên quan nguồn VLAN20 hoặc chặng chung của nó; **chưa đủ chứng cứ** xác định firewall hay gateway. Bước tiếp theo là đối chiếu SYN/SYN-ACK ở gateway/firewall và server, kèm route chiều về và translation NAT.

Một báo cáo tốt không chỉ có “Root cause: Firewall” khi chưa có log. Mức tin cậy phải tách **quan sát trực tiếp** và **giả thuyết**.

## 23. Sơ đồ quyết định từ ma trận tới phép thử tiếp theo

```mermaid
flowchart TD
    A["Người dùng báo ứng dụng kết nối lỗi"] --> B["Chốt nguồn/đích/URL, giao thức, thời điểm, tiêu chí thành công"]
    B --> C["Tạo ma trận S1/S2 × D1/D2, có OK và FAIL/UNKNOWN"]
    C --> D{"Phân bố lỗi theo mẫu nào?"}
    D -->|"Theo hàng nguồn"| E["Xem VLAN/GW/VRF/VPN/NAT/proxy/ACL nguồn"]
    D -->|"Theo cột đích"| F["Xem endpoint, backend, VIP, cert và policy đích"]
    D -->|"Một ô hoặc đường chéo"| G["Xem policy theo cặp, ECMP, route về, NAT state"]
    D -->|"Mọi ô hoặc không ổn định"| H["Kiểm thời điểm, DNS, hạ tầng chung, phép thử và sampling"]
    E --> I["Phân loại bước đầu tiên: DNS, TCP, TLS, HTTP"]
    F --> I
    G --> I
    H --> I
    I --> J{"Có capture/log chứng minh chặng lỗi?"}
    J -->|"Không"| K["Giữ nguyên UNKNOWN, đo cùng flow ở hai phía chặng nghi vấn"]
    J -->|"Có"| L["Lập kết luận và kiểm policy/thiết kế mong đợi"]
    K --> L
    L --> M["Thay đổi có duyệt, thử lại toàn ma trận và nghiệp vụ"]
```

Sơ đồ không tự phát hiện root cause. Một nguồn có thể dùng resolver riêng và đi tới IP khác, vì vậy **phân loại theo hàng phải kiểm lại biến đích** trước khi xem đó là lỗi nguồn. Một hệ thống có thể có nhiều nguyên nhân đồng thời; nếu sửa một lớp, tiếp tục đo lớp sau cho đúng cùng cặp.

## 24. Các lỗi suy luận thường gặp

1. **So nguồn A tới hostname với nguồn B tới IP khác.** Phải kiểm DNS A/AAAA, SNI và đích thực trước khi gọi “cùng đích”.
2. **So ping trên máy A với HTTPS trên máy B.** Giao thức, policy và ý nghĩa thành công khác nhau; cần phép thử đồng nhất.
3. **Kết luận “VLAN lỗi” sau một máy lỗi.** Kiểm thêm host cùng VLAN và một host đối chứng mạng khác.
4. **Gọi HTTP 403 là network timeout.** Có thể auth/WAF/permission, phải đọc status/log ứng dụng.
5. **Xem HTTP 200 của `/health` là toàn bộ nghiệp vụ tốt.** Health có thể bỏ qua DB, mTLS upstream hoặc auth.
6. **Bỏ qua cache, CDN, proxy và NAT.** Những lớp này thay IP nguồn/đích và điểm TLS termination.
7. **Trộn kết quả trước và sau change.** Giữ timeline; tránh so các ô thuộc trạng thái mạng khác nhau.
8. **Xem một dấu sao traceroute là router hỏng.** ICMP rate-limit và ECMP probe có thể đánh lừa.
9. **Đếm 100 HTTP/2 request như 100 connection.** Ma trận tìm lỗi per-flow cần số flow thực và 5-tuple.
10. **Cho rằng một cột lỗi luôn do server.** Có thể policy theo đích, network segment hoặc LB member.
11. **Cho rằng một hàng lỗi luôn do gateway.** Có thể DNS view, identity, proxy, client version.
12. **Sửa nhiều biến cùng lúc.** Không xác định được thay đổi nào giải quyết lỗi và khó rollback.
13. **Điền UNKNOWN thành FAIL theo cảm tính.** Thiếu đo là thiếu đo; kế hoạch thu thập quan trọng hơn màu của ô.
14. **Chỉ test ô đã sửa.** Bỏ qua regression ở các ô tốt có thể gây ảnh hưởng diện rộng.
15. **Không ghi đường về.** TCP SYN tới server nhưng SYN-ACK mất return path cũng làm client thấy timeout.
16. **Dùng một request làm tỷ lệ lỗi.** Mẫu quá ít hoặc sticky connection có thể tạo ấn tượng sai.
17. **Bỏ qua quyền truy cập.** Quét cổng hoặc phát tải không được phê duyệt có thể gây sự cố mới.
18. **Nhầm lỗi DNS do resolver trả RCODE với không có kết nối IP.** `SERVFAIL` là DNS response, không phải chứng minh UDP/TCP bị chặn.
19. **Ghi OK-TLS khi thử bằng `--insecure`.** Bỏ qua xác thực chứng thư thay đổi mục tiêu của phép thử.
20. **Không ghi ai phát HTTP response.** Mã `502/503/504` có thể do proxy trả trong khi backend lỗi ở chặng khác.

## 25. Bài luyện tập có đáp án

**Bài 1.** Ma trận S1/S2 × D1/D2 có S1→D1 OK, S1→D2 OK, S2→D1 timeout và S2→D2 timeout. Bạn điều tra hướng nào trước?

*Đáp án gợi ý:* Giả thuyết theo nguồn S2, gateway/subnet/ACL/NAT/VPN/proxy, nhưng phải chốt cùng IP/port/route và thử thêm máy S3 cùng mạng S2 trước khi kết luận cả VLAN lỗi. Capture SYN và so ingress/egress firewall.

**Bài 2.** Cả S1 và S2 tới D1 thành công, cả hai tới D2 báo `certificate expired`; UTC các máy đúng. Đâu là phép thử tốt?

*Đáp án:* Kiểm leaf/chain được phục vụ tại D2 với đúng SNI, fingerprint và Not After; so D1; đọc log triển khai từng node. Không tăng TCP timeout hoặc đổi DNS để sửa lỗi TLS.

**Bài 3.** Chỉ ô S2→D2 lỗi, ba ô còn lại tốt. Có thể tuyên bố toàn bộ D2 hỏng không?

*Đáp án:* Không. D2 vẫn hoạt động từ S1. Kiểm policy theo cặp nguồn/đích, NAT, VRF/policy route, return path và flow telemetry; thử thêm nguồn/đích để củng cố.

**Bài 4.** Nguồn S1 hỏi `app.lab.test` nhận IP A, S2 nhận IP B. S1 OK, S2 fail. Ma trận này đã cô lập biến nguồn chưa?

*Đáp án:* Chưa; hai nguồn tới **hai IP đích khác nhau**. Ghi resolver/view và cố định IP đích với hostname/SNI để tạo ma trận hoàn chỉnh, sau đó so các ô.

**Bài 5.** Traceroute từ S2 có `* * *` ở hop 4, nhưng TCP/443 tới D1 vẫn hoàn tất. Có chứng minh hop 4 làm rơi lưu lượng không?

*Đáp án:* Không. Router có thể giới hạn phản hồi ICMP và vẫn forward traffic. Đo kết quả end-to-end và capture/log chặng nghi vấn.

**Bài 6.** Từ S2, 10 phép thử `curl` có 8 trả HTTP 200, hai timeout. Bạn điền OK hay FAIL?

*Đáp án:* Ghi **DEGRADED/8/10**, định nghĩa failure từng giai đoạn và thời gian; nếu có SLO thì so SLO. Số mẫu nhỏ cần được ghi rõ, tránh khẳng định tỷ lệ lâu dài.

**Bài 7.** 100 request HTTP/2 thành công từ S1 tới D1. Điều đó chứng minh 100 ECMP flow đều tốt?

*Đáp án:* Không. Có thể 100 request dùng chung **một TCP connection**. Muốn đánh giá phân phối theo flow phải ghi số connection/5-tuple và next-hop thực sự.

**Bài 8.** Client→proxy TCP/TLS OK nhưng proxy trả HTTP 504. Ma trận tiếp theo nên đặt nguồn và đích ở đâu?

*Đáp án:* Ở chặng **proxy/source service → backend/upstream** theo request ID, không chỉ lặp lại client→proxy. Capture/log proxy và backend để xác định upstream TCP/TLS/HTTP failure.

**Bài 9.** Sau sửa một firewall rule, ô S2→D1 chuyển OK, nhưng S1→D2 từ OK thành fail. Có đóng ticket không?

*Đáp án:* Không. Cần kiểm thay đổi policy có ảnh hưởng ngoài ý muốn, rollback/chỉnh theo quy trình và chạy hồi quy cho các ô đối chứng.

**Bài 10.** Laptop Wi-Fi di chuyển gặp timeout, máy đứng yên cùng SSID tốt. Có thể kết luận roaming gây lỗi không?

*Đáp án:* Chưa. Thu BSSID trước/sau, RF/retry, packet loss gateway, log association, VPN và app heartbeat; roaming có thể là phản ứng trước RF kém, không nhất thiết nguyên nhân trực tiếp.

**Bài 11.** Cả hai nguồn tới một VIP đều TCP/TLS OK nhưng HTTP trả 403 chỉ với tài khoản người dùng A. Nên kiểm gì?

*Đáp án:* Identity/authorization, token, WAF và request ID; không ưu tiên đổi route khi lỗi phụ thuộc tài khoản và TCP/TLS đã tốt.

**Bài 12.** Một ô ma trận chưa có log hoặc phép thử, người dùng nói “hình như có lúc vẫn chạy”. Bạn điền gì?

*Đáp án:* **UNKNOWN**, ghi ai sẽ thu, thời điểm, giao thức và phép đo cần có. Không suy OK/FAIL từ lời nói chưa được kiểm chứng.

## 26. Checklist trước khi chốt phạm vi và bàn giao điều tra

- [ ] Đã ghi **triệu chứng nghiệp vụ**, thời gian, số người/thiết bị bị ảnh hưởng, mức độ ưu tiên.
- [ ] Đã xác định nguồn với IP/VLAN/SSID/VPN/VRF/gateway, proxy, NAT và khi cần là account/driver.
- [ ] Đã chốt **đích thực**: FQDN, resolver, IP v4/v6, port, protocol, SNI, VIP/backend và URL/path.
- [ ] Đã nêu **tiêu chí OK** theo từng loại test, không nhầm ICMP OK với TCP/TLS/HTTP OK.
- [ ] Có ít nhất **hai nguồn và hai đích** khi điều kiện cho phép, trong đó có đối chứng tốt và trường hợp lỗi.
- [ ] Mỗi ô ghi timestamp có múi giờ, phương pháp, số lần đo, outcome, **bước đầu tiên lỗi** hoặc UNKNOWN.
- [ ] Các cặp đối chứng dùng điều kiện tương đương; biến nhiễu DNS/proxy/cache/identity/IPv6 được ghi rõ.
- [ ] Kết quả **DEGRADED** thể hiện số mẫu và tỷ lệ/thời lượng quan sát, không bị làm tròn thành OK.
- [ ] Đã kiểm ma trận theo hàng, cột, một ô, đường chéo và thay đổi theo thời gian; không dùng mẫu làm kết luận nhân quả.
- [ ] Đã phân biệt những gì đã được **đo** với giả thuyết cần kiểm về ACL, NAT, route, ECMP, LB hay backend.
- [ ] Nếu nghi một chặng lỗi, có kế hoạch/capture ở hai phía, định danh 5-tuple và **đường về** khi cần.
- [ ] Nếu TCP/TLS tốt nhưng HTTP/app lỗi, đã chuyển sang request ID, gateway/upstream và auth/backend log.
- [ ] Không dùng `curl -k`, mở firewall tùy ý hoặc restart/flush cache trước khi lưu baseline và được phép.
- [ ] Sau thay đổi được duyệt, đã thử lại **tất cả ô liên quan**, đối chứng vốn tốt và chức năng người dùng báo lỗi.
- [ ] Báo cáo kết thúc có nguyên nhân được chứng minh, giới hạn của phép đo, mức tin cậy, người chịu trách nhiệm và dữ liệu cần theo dõi.

### Ghi nhớ bằng ba câu hỏi

1. **Điều gì giống nhau giữa những ô lỗi?** Chung nguồn, chung đích, chung gateway/proxy, cùng protocol, cùng tài khoản hay cùng cửa sổ thời gian?
2. **Điều gì khác nhau giữa ô lỗi và ô tốt gần nhất?** Một IP, một VLAN, một cổng, một backend, một tuyến trở về hay một bước xác thực?
3. **Phép đo nhỏ nhất nào phân biệt được hai giả thuyết?** Cố định DNS/IP, thử từ nguồn đối chứng, capture cùng flow ở hai phía, đọc log rule hoặc kiểm request ID?

**Kết luận:** Ma trận nguồn × đích là cách thực hành **chẩn đoán theo đối chứng**. Nó không tự nói firewall, DNS hay server nào đã hỏng, nhưng giúp xác định chính xác **ai lỗi, tới đâu, khi nào, bằng phép thử nào và ở tầng nào**. Khi các biến được kiểm soát, một bảng đơn giản có thể dẫn kỹ sư tới đúng capture/log, giảm việc chỉnh cấu hình mù và cho phép xác minh phục hồi theo cả **ô từng lỗi** lẫn **ô vốn hoạt động**.








