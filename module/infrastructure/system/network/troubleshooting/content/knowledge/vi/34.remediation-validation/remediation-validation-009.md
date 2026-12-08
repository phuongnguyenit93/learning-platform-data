# Cập nhật runbook cùng phép kiểm tra phát hiện tái diễn

Một lỗi API trong hệ thống đặt hàng vừa được xử lý: khoảng 08:10, khách hàng báo HTTPS chập chờn; đội vận hành phát hiện một nhóm Ingress chỉ trình certificate cũ, còn client chạy qua vùng mạng dự phòng có lúc nhận lỗi TLS. Sau khi controller reload chứng thư và mọi request kiểm thử đều HTTP 200, nhóm đóng incident với ghi chú: “Đã sửa certificate, theo dõi thêm”. Hai tuần sau lỗi quay lại đúng phiên bản khác: Secret mới được cập nhật nhưng một proxy replica chưa reload, và lần này alert chỉ hiển thị HTTP 5xx tổng hợp nên người trực phải điều tra lại từ đầu.

Sự cố đầu tiên được **khắc phục**, nhưng tổ chức chưa xây dựng khả năng **phát hiện tái diễn**. Một runbook chỉ ghi “kiểm tra certificate và restart ingress” không đủ: nó thiếu điều kiện xác định đúng proxy, chứng cứ phân biệt lỗi TLS với lỗi TCP/HTTP, phép thử trên **tất cả endpoint dự kiến**, giới hạn an toàn, dấu hiệu rollback và cách xác minh sau khi sửa. Một check định kỳ chỉ gọi `curl -k https://api.example.invalid` cũng vô dụng cho lỗi chứng thư: `-k` bỏ kiểm tra thứ cần giám sát. Đầu ra đúng phải là **runbook có thể thực thi bởi người trực** gắn với **probe đáng tin, có thể đo lường và báo động khi tình huống lỗi cũ xuất hiện lại**.

Bài học thuộc chương **Khắc phục và xác minh** của module `NETWORK_TROUBLESHOOTING`. Module rèn quy trình chẩn đoán từ triệu chứng, phạm vi ảnh hưởng tới DNS, IP, routing, TCP, TLS và HTTP, dùng đo đạc, packet capture và log để tìm ranh giới lỗi thay vì đổi cấu hình theo phỏng đoán. Trọng tâm ở đây là chuyển **bằng chứng của incident → biện pháp khắc phục có hậu kiểm → runbook được cập nhật → phép kiểm tra phát hiện tái diễn → quy trình bảo trì và phản ứng**.

> **An toàn và dữ liệu:** Hostname, request ID, IP trong các dải tài liệu `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, số liệu và lệnh đều là ví dụ. Chỉ kiểm thử trên môi trường, endpoint và tài khoản được cấp quyền; mọi HTTP request, DNS query hoặc packet probe đều tạo traffic thật. Không đưa token, cookie, private key, client certificate key, body khách hàng hoặc output chứa secret vào runbook/log/check alert. Không dùng `curl -k`, bypass proxy, allow-all firewall, ép VPN/BGP failover, restart dịch vụ, force rekey hoặc thay route production để làm PASS. Các thay đổi operational cần owner, phê duyệt, change window, rollback và đánh giá khả năng gây ảnh hưởng.

---

## 1. Mục tiêu học tập

Hoàn thành bài học, bạn có thể:

1. Phân biệt **khắc phục**, **xác minh một lần**, **giám sát phát hiện tái diễn** và **kiểm tra an toàn của thay đổi**.
2. Biến một post-incident review thành các bước runbook có mục đích, input, phép đo, expected output, điều kiện dừng và người phụ trách.
3. Gắn mỗi lỗi đã thấy với **dấu hiệu đặc trưng** thay vì chỉ tạo một alert HTTP 5xx tổng hợp.
4. Chọn phép thử tối thiểu cho DNS, IP/route, TCP, TLS/mTLS, HTTP/gRPC, proxy và multi-hop paths.
5. Thiết kế **positive checks, negative controls, regression checks** mà không làm suy yếu firewall, TLS hoặc identity.
6. Hiểu tại sao HTTP 200 đơn lẻ, ping, BGP session Established hoặc VPN tunnel UP không chứng minh toàn bộ hệ thống đã ổn.
7. Chọn đúng **vị trí chạy probe** (cùng Pod/netns/AZ/ISP/tenant/proxy) và target (hostname/IP/port/instance).
8. Xác định baseline, frequency, timeout, retry, success rate, sample size, SLO/SLI và cảnh báo có ý nghĩa.
9. Tránh false positive/negative khi DNS cache, connection pool, TLS resumption, HTTP/2/HTTP/3 hoặc SDK retry che lỗi.
10. Bảo đảm runbook versioning, review, ownership, access control, audit trail và liên kết incident/change ID.
11. Định nghĩa rollback trigger độc lập với thành công của một smoke test và kiểm tra blast radius/canary.
12. Cấu trúc checklist phản ứng cho trực ca: *alert → verify scope → gather evidence → escalate → approved remediation → validate*.
13. Biết giới hạn của synthetic probes, metric sampling, log ingestion và network observability trong phát hiện lỗi hiếm.
14. Viết báo cáo bàn giao có bằng chứng “lỗi cũ đã được nhận diện lại” trong lab/staging hoặc phép thử kiểm soát, không phải tuyên bố suông.
15. Tối ưu alert theo tính hành động, giảm alert fatigue và giữ an toàn dữ liệu.

## 2. Bốn sản phẩm khác nhau sau một incident

| Đầu ra | Câu hỏi nó trả lời | Bằng chứng phải có |
|---|---|---|
| **Fix/remediation** | Lỗi được sửa bằng thay đổi nào? | Change ID, diff được duyệt, owner, scope |
| **Immediate verification** | Đường đi từng lỗi đã hoạt động ngay sau fix chưa? | Per-layer DNS/TCP/TLS/HTTP checks, đúng cohort |
| **Regression detection** | Nếu lỗi đó tái diễn ngày/tuần sau, hệ thống có phát hiện không? | Recurring probe/alert/query, failure signature, runbook link |
| **Runbook update** | Người trực sẽ làm gì khi alert xuất hiện lần nữa? | Steps, expected output, safety, escalation, rollback |

Không thay một sản phẩm cho sản phẩm khác. Một `kubectl rollout status` báo thành công là bằng chứng orchestration, chưa là xác minh nghiệp vụ. Một runbook “cách restart Ingress” chưa có detector. Một dashboard có SLO lại chưa cho người trực biết **mở log nào** hoặc **khi nào dừng**.

### 2.1. Hai loại “PASS” dễ nhầm

- **PASS của hậu kiểm một lần:** Phép thử chạy đúng ngay sau khắc phục.
- **PASS của detector:** Phép thử/alert có khả năng báo FAIL khi đúng sự cố cũ tái diễn, với độ trễ và noise được chấp nhận.

Detector luôn xanh có thể vì nó quá nông, sai vị trí, bypass lớp bảo mật hoặc không lấy đủ mẫu. Kiểm chứng detector cần cả trạng thái bình thường và **một trạng thái lỗi mô phỏng có kiểm soát**, không làm hỏng production.

## 3. Chu trình evidence-to-runbook-to-detection

```text
Incident symptom & affected cohort
              |
              v
       Evidence & root-cause confidence
              |
              v
       Remediation/change with owner
              |
              v
       Verification on original failing path
              |
              +------> Fix fails? rollback/escalation
              |
              v
       Extract failure signature and predictors
              |
              v
       Versioned runbook with safe checks
              |
              v
       Scheduled synthetic / telemetry alert
              |
              v
       Test alarm path and rehearsal in safe scope
              |
              v
       On-call owns, reviews and updates runbook
              |
              +------> New incident feeds revised evidence
```

Nếu root cause vẫn ở mức hypothesis vì không có peer-side logs, detector nên theo dõi **triệu chứng có thể đo** và ghi rõ giả thuyết, không đưa một giả thuyết chưa kiểm chứng thành lệnh restart bắt buộc.

## 4. Một runbook tốt phải bắt đầu từ triệu chứng cụ thể

Ví dụ lỗi đã xác minh:

```text
Incident: API external TLS errors for clients routed to edge-B
Failure signature:
  Fresh TLS handshakes to edge-B with SNI api.example.invalid
  are rejected due to peer leaf certificate mismatch/expiry.
Healthy control:
  New full TLS handshake to edge-A verifies certificate;
  backend HTTP /health returns 200 for approved test client.
Not in scope:
  TCP path loss before TLS; HTTP 503 after TLS; client app bug.
Affected cohorts:
  External IPv4 clients in zone-west, edge-B/standby route.
Remediation:
  Correct cert mapping and verify hot reload across all edges.
Detection:
  Scheduled TLS handshake with hostname verification per edge,
  plus request-level HTTPS synthetic for backend.
```

Một detector `curl https://api.example.invalid/health` từ office có thể chỉ đến edge-A do DNS/anycast và bỏ sót edge-B. Runbook phải chỉ rõ **cách xác định/kiểm tra tất cả các endpoint dự kiến**, qua provider-supported route/test identity, không bắt buộc thao tác đổi route production.

## 5. Bản đồ tác động và nguồn bằng chứng

| Lớp | Symptom cần ghi | Nguồn kiểm chứng |
|---|---|---|
| Client/app | Request timeout, retries, request IDs | App logs, tracing, monotonic duration |
| DNS | NXDOMAIN/SERVFAIL/stale A/AAAA | Resolver queries, cache, authoritative/recursive views |
| IP/route | Wrong next hop/no return path | OS route lookup, BGP selected routes, flow logs |
| TCP | SYN timeout/RST/retransmits | Socket state, bounded packet captures, firewall drops |
| TLS | SAN/chain/expiry/mTLS validation | TLS terminator logs, peer public certificate, client trust |
| HTTP/gRPC | 401/403/502/503/504, grpc-status | Proxy access/upstream logs, app request IDs |
| Deploy | Unready Pod/stale endpoint/port | Deployment revision, EndpointSlice, LB target states |
| VPN/NAT | Tunnel/SA mismatch, conntrack drops | Per-tunnel counters, peer logs, NAT map, allowed captures |
| Observability | Missing trace/logs, biased sampling | Telemetry pipeline status, sampling/ingestion metrics |

Runbook chỉ bảo “mở dashboard” không đủ. Nó cần trả lời **dashboard nào, filter nào, trường nào, phạm vi và điều kiện PASS/FAIL nào**, có đường thay thế nếu thiếu quyền hoặc retention hết.

## 6. Cấu trúc bằng chứng từ incident sang detector

Mỗi failure signature phải có ít nhất:

1. **Exact scope:** source environment/namespace/region, destination FQDN/IP, protocol/port.
2. **Precondition:** phải có route, DNS, proxy, identity, test tenant hay certificate nào.
3. **Trigger:** tình huống khiến lỗi biểu hiện (new TLS handshake, Pod rollover, route failover, traffic peak).
4. **Observation:** exception/log/packet/metric có thể đo, với expected value.
5. **Failure threshold:** bao nhiêu lần trong cửa sổ nào thì báo động.
6. **Falsifier:** tình huống nào bác bỏ nguyên nhân ban đầu.
7. **Remediation authority:** vai trò nào được phép thay đổi gì.
8. **Post-fix validation:** đo lại cùng source/path, cả hai chiều, security controls.
9. **Recurring detector:** probe/query/alert owner và cadence, lịch bảo trì.
10. **Limitations:** loại lỗi nào detector không nhìn thấy, sampling/cache/retries.
11. **Runbook version & references:** incident ID, change ID, last tested date.

Nếu một trong các trường quan trọng bị thiếu, detector có thể báo sai hoặc chỉ đo một hệ thống khác.

## 7. Xác minh phải đối chiếu chính cohort từng thất bại

Một sự cố chỉ ảnh hưởng Pod revision R12 ở zone west; hậu kiểm chỉ từ laptop developer ở zone east được HTTP 200 chưa đủ. Cần khớp những biến quyết định:

- Cùng source network/AZ/ISP/namespace/proxy policy như cohort lỗi.
- Actual destination IP/edge/tunnel/backend revision nếu lỗi phụ thuộc path.
- Cùng HTTP method, hostname, SNI, Host và identity cần thiết.
- So fresh connection với connection reuse nếu liên quan TLS cert/routing.
- So IPv4 với IPv6 nếu dual-stack route/edge khác.
- Đánh giá retries/attempts; final success không xóa lỗi attempt.
- Nếu lỗi chỉ khi tải cao, bảo đảm hậu kiểm không chỉ chạy một request nhỏ ở thời điểm yên tĩnh.

**Không** gây production traffic lớn để tái hiện performance regressions. Dùng synthetic canary đã cấp quota, staging/lab hoặc observation của real traffic theo policy.

## 8. Phân biệt smoke test, synthetic, canary và giám sát thực

| Phương pháp | Ưu điểm | Hạn chế |
|---|---|---|
| **Smoke test sau fix** | Nhanh, có thể kiểm chứng exact flow | Chỉ một thời điểm |
| **Synthetic probe định kỳ** | Cảnh báo trước khách hàng nếu đúng path | Có thể chỉ dùng identity, route, size riêng |
| **Canary deployment validation** | Phát hiện regression theo revision | Cần representative traffic và traffic weights |
| **Real-user/application SLI** | Phản ánh ảnh hưởng người dùng | Trễ, có sampling/retry, khó biết root cause |
| **Packet/flow metrics** | Chỉ ra TCP/route/loss/trust failure | Không chứng minh full business workflow |
| **Certificate inventory expiry alert** | Phát hiện sớm chứng thư sắp hết hạn | Cert store valid không chứng minh edge đang trình cert đó |
| **Runbook tabletop/lab rehearsal** | Kiểm chứng thao tác operator | Không mô phỏng được mọi đặc điểm production |

Các phương pháp **bổ sung** cho nhau. Chỉ giám sát expired date trên Secret không phát hiện cert đúng nhưng một Ingress replica không reload; cần active TLS probes vào các endpoint thật.

## 9. Phép kiểm tra phải có cấu trúc trước khi triển khai

Mẫu thiết kế:

```yaml
# Contract minh họa, KHÔNG phải manifest tool cụ thể.
check_id: network-api-tls-edge-b
purpose: Phát hiện cert sai hoặc handshake fail tại edge-B
owner: platform-oncall
runbook: KB-NET-34-009
environment: staging
source: synthetic-prober-zone-west
target_host: api.example.invalid
target_port: 443
endpoint_identity: edge-b
protocol: tls
tls:
  sni: api.example.invalid
  verify_hostname: true
  verify_trust_chain: true
timeout_seconds: 5
interval_seconds: 60
attempts_per_interval: 1
fail_condition: 3 failed windows in 5 minutes
alert_severity: warning
maintenance_policy: explicit_silence_with_expiry_and_owner
labels:
  dependency: external-api
  failure_class: tls-peer-validation
```

**Lưu ý:** Schema này chỉ là bản đặc tả có thể review, **không** tự là cấu hình Prometheus, Blackbox Exporter, Datadog hay một service cụ thể. Trước khi chuyển thành code, xác minh công cụ, version, syntax và permission của organization. Không đưa token, private key hay client cert vào YAML runbook.

## 10. Các thuộc tính bắt buộc của một probe an toàn

Một probe thật phải xác định:

- **Điểm xuất phát:** Pod/region/namespace/ISP/account, proxy policy và network identity.
- **Đích:** hostname/port, cách resolve, actual remote IP, edge/tunnel và expected owner.
- **Giao thức:** ICMP, DNS UDP/TCP, TCP, TLS, HTTP/2, gRPC, QUIC — không thay cái nọ bằng cái kia.
- **Trust:** SNI/certificate verify/CA/mTLS theo security policy.
- **Độ tải:** request method/path, không ghi dữ liệu, payload nhỏ, idempotent.
- **Timeout:** connect, TLS/handshake, total; tổng thời gian không vượt ngân sách giám sát.
- **Cadence:** interval, number of attempts, burst budget, jitter tránh thundering herd.
- **Threshold:** bao nhiêu failures/lỗi trong bao lâu; event-driven và real-traffic bổ sung.
- **Output:** trạng thái, duration, failure class, endpoint, timestamp, check version.
- **Thông báo:** alert owner, mức nghiêm trọng, runbook link, dedup, escalation.
- **Stop conditions:** permission denied/health endpoint có side effect/traffic vượt quota → dừng, báo blocker.
- **Mức bao phủ:** cái check đo được và **không** đo được.

Không thiết kế phép thử dùng `POST /charge` với tài khoản khách hàng thật; health/test API phải có hợp đồng không gây side effects.

## 11. Khởi điểm trước fix: lưu baseline có thể so sánh

Trước khi can thiệp, nếu phép đo hợp lệ và quyền cho phép, ghi:

```text
2026-12-08T03:50:00Z baseline:
  60 one-minute windows over previous hour
  client TLS fresh handshake fail ratio (edge B) = 8/60 checks
  edge A healthy = 60/60
  backend R12 503 among same-path successful TLS = 6/120
  DNS A/AAAA and chosen remote IP distribution recorded
  route edge preference: primary=80%, backup=20%
  app p95 duration = 350 ms, 5xx rate = 1.2%
  telemetry sampling/clock uncertainty noted
```

Đây là dữ liệu giả định; thời gian giám sát đủ để phản ánh failure cycle (chu kỳ certificate renew, DNS TTL, rolling rollout, network failover). Một baseline 5 phút có thể bỏ sót lỗi mỗi ngày, một average che short spikes. Khi không có dữ liệu trước fix, nói rõ **baseline missing**, không dựng các số liệu ước tính như số đo lịch sử.

## 12. Hậu kiểm ngay sau fix: ba tầng độc lập

1. **Configuration effective:** cert/route/Deployment config đã áp tới đúng instance và đúng revision chưa?
2. **Transport/security functional:** DNS/route/TCP/TLS/mTLS đã PASS với đúng source/target, không bypass?
3. **User-level functional:** HTTP/gRPC nghiệp vụ và SLI real traffic có cải thiện, không chỉ probe?

Ví dụ:

```text
Config:
  edge-A/edge-B both report fingerprint NEW and valid SAN/chain
Transport:
  direct, approved-proxy, v4/v6 where applicable: TCP connected,
  fresh TLS handshake verifies with real client trust
Application:
  synthetic GET /health returns expected status/schema;
  R12 /checkout test with test tenant verifies without writes
Monitoring:
  active probes green across primary/backup, failure rate declines
Security:
  mTLS verification and egress restrictions remain enforced
```

Một `curl 200` có thể đi edge A và che lỗi edge B; một lệnh `openssl s_client` verified không chứng minh handler HTTP. Ghi từng PASS **theo ranh giới**.

## 13. Phép kiểm tra DNS: đo câu hỏi nào?

Tùy incident, cần phân biệt:

- Resolver trả **A/AAAA** đúng với zone/region/service discovery.
- DNSSEC, TTL, NXDOMAIN/SERVFAIL nếu policy yêu cầu.
- Split-horizon/private DNS view có đúng từ source network.
- Authoritative và recursive answers có nhất quán theo TTL/cache.
- Endpoint sau resolution có thật sự reachable via TCP/TLS/HTTP.
- Client cache/connection pool có đang dùng IP đã loại khỏi serving pool.

Lệnh minh họa chỉ đọc:

```bash
# Trên một resolver/ngữ cảnh được phép, không ép public DNS tùy ý.
dig +time=2 +tries=1 A api.example.invalid
dig +time=2 +tries=1 AAAA api.example.invalid

# OS resolver view có thể khác dig:
getent ahosts api.example.invalid
```

**Dải .invalid chỉ dành minh họa**, không có nghĩa query phải trả IP thật. Đổi thành hostname được phê duyệt khi áp dụng. Kết quả `dig` trong shell không chứng minh Java/netty/proxy dùng cùng resolver/cache; check thực phải chạy ở **đúng runtime/path** hoặc nêu giới hạn.

### 13.1. DNS positive check có thể bỏ sót lỗi application

Một A record chính xác nhưng app reuse pooled connection tới IP cũ: DNS probe PASS, HTTPS app FAIL. Sau DNS remediation cần đo **actual remote socket** và HTTP client retries/cache policy. Không đổi toàn hệ thống TTL hay flush resolver chỉ vì một kết quả bất thường.

## 14. Phép kiểm tra IP/routing: route có không bằng route đúng

Trên đúng host/netns có quyền:

```bash
# Thay dải tài liệu bằng địa chỉ đích hợp lệ trong môi trường thật.
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:abcd::20
ip -4 rule show
ip -4 route show
ip -6 route show

# Read-only packet/byte counters của interface.
ip -s link show
```

Route lookup hiện tại là một ảnh chụp, không chứng minh đường đi lúc incident hoặc packet đã qua firewall/return path. Nếu policy routing/VRF/Pod netns khác, cần dùng source interface/IP và namespace của app. Không sửa route với `ip route add/replace` như phép thử “chẩn đoán”.

### 14.1. Route failover cần đo cả chiều trả lời

Nếu thay BGP preference chuyển forward path từ VPN-A sang VPN-B, nhưng return path tới NAT state ở A, TCP SYN-ACK có thể bị firewall drop. Detector chỉ xem `BGP Established` hoặc IP route tồn tại sẽ **false green**. Một per-region TLS/HTTPS synthetic (có quota) cùng flow logs tại cả hai phía là đối chứng tốt hơn.

### 14.2. Vì sao traceroute không thay phép thử dịch vụ?

Các công cụ `traceroute`, `tracepath` hoặc `mtr` có thể giúp nhận diện vài hop/đường MTU, nhưng ICMP/UDP/TCP probes của chúng **không nhất thiết cùng protocol, 5-tuple, policy route hay ECMP hash** với HTTPS/gRPC production. Router trung gian có thể rate-limit TTL-exceeded, cho ra dấu `* * *` dù data plane của ứng dụng hoạt động. Kết quả sau incident cũng không tái tạo route lịch sử. Trong runbook, chỉ dùng chúng khi được phép để bổ sung giả thuyết, không đặt “mỗi hop phải trả ICMP” thành regression acceptance criterion.

## 15. Phép kiểm tra TCP: handshake và policy

Ví dụ cho một endpoint được phép:

```bash
# Chỉ kiểm tra TCP connect, không phải TLS/HTTP.
nc -vz -w 3 198.51.100.20 443

# Kiểm tra socket/listener khi host thuộc quyền quản trị:
ss -ltnp
ss -tnp
```

TCP connect PASS chứng minh ba bước SYN/SYN-ACK/ACK theo semantics client và đúng endpoint, không chứng minh certificate/HTTP. TCP connect FAIL cần phân biệt DNS (nếu dùng hostname), route, firewall REJECT/DROP, listener, NAT/return path, conntrack và proxy. Không mặc định `ping` PASS thay TCP test; ICMP có thể bị chặn khác TCP.

### 15.1. UDP không có “TCP connect” tương đương

Đối với DNS/QUIC/UDP-based protocols, một UDP socket `connect()` thường chỉ đặt default peer local, không tạo handshake bảo đảm dịch vụ remote reachable. Detector phải có **application-level response** hoặc transport-specific telemetry. Không coi UDP send success là QUIC/DNS service PASS.

## 16. Phép kiểm tra TLS: phải giữ hostname và trust validation

Với một dịch vụ HTTPS được phép, kiểm tra đúng TLS peer và xác minh hostname:

```bash
# api.example.invalid và 192.0.2.20 là placeholder tài liệu.
# Yêu cầu full handshake mới để quan sát cert ở một endpoint.
openssl s_client \
  -connect 192.0.2.20:443 \
  -servername api.example.invalid \
  -verify_hostname api.example.invalid \
  -verify_return_error \
  -showcerts </dev/null
```

Phải xác định:

- `-connect` dùng actual endpoint IP/port; `-servername` giữ SNI để server chọn virtual host/certificate.
- `-verify_hostname` so SAN/hostname theo khả năng OpenSSL version; không dựa vào Common Name nếu SAN mismatch.
- `-verify_return_error` cho biết verification errors được xử lý nghiêm thay vì bỏ qua; check cần kiểm tra cả exit status/log theo tool/version.
- Chain cần đúng intermediates và trust anchor của **client cần bảo vệ**; OpenSSL trust store không mặc nhiên trùng JVM/browser.
- Fingerprint SHA-256 của leaf là cách phân biệt cert trên edge A/B; **fingerprint khác nhau không tự là lỗi** nếu cả hai valid/trusted.
- Cert còn hạn trong inventory không chứng minh listener thật đã reload.
- TLS handshake PASS không chứng minh HTTP handler/upstream hoạt động.
- Nếu có TLS resumption, cần phân biệt full handshake với resume; chỉ handshake kiểm chứng peer cert mới mới phát hiện stale cert.
- Với **mTLS**, cả phía server xác minh client cert/trust và phía client xác minh server cert, mỗi hướng có thể có CA/identity rotation khác.

### 16.1. Kiểm tra thời hạn và SAN của public cert

Khi có **public certificate PEM** từ kênh được phép:

```bash
openssl x509 -in public-leaf.pem -noout \
  -subject -issuer -serial -dates -fingerprint -sha256

openssl x509 -in public-leaf.pem -noout -ext subjectAltName
```

Không đưa private key vào runbook, không dùng `openssl pkey` để dump key, không in raw TLS traffic/headers khi có credentials. Một expiry alert nên có **lead time** dựa vào lịch rotation (ví dụ 30/14/7 ngày theo chính sách), nhưng active TLS validation mới biết listener đang trình cert nào.

### 16.2. Giới hạn kiểm tra mTLS

Nếu cần client cert trong probe, nó phải được quản lý bởi secret manager/workload identity được duyệt; không nhúng private key/PSK vào command lines, ConfigMap, alert labels hoặc Git. Probe cũng cần giới hạn quyền và expiry/revocation như client thật. Một “probe không có mTLS mà báo FAIL” là false alarm nếu chính sách yêu cầu cert; một probe dùng identity mạnh hơn client thật có thể false green.

## 17. Phép kiểm tra HTTP: status và nội dung có nghĩa

Một endpoint kiểm tra hiệu quả hơn chỉ TCP port:

```bash
# Ví dụ gửi request GET tới endpoint không có side effect, giới hạn thời gian.
curl --silent --show-error --fail-with-body \
  --connect-timeout 3 --max-time 10 \
  --output /dev/null \
  --write-out 'http=%{http_code} ip=%{remote_ip} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  'https://api.example.invalid/health'
```

Cú pháp `--fail-with-body` có trên các phiên bản curl phù hợp, không nên áp khi tooling không hỗ trợ. Một probe production nên đọc **exit code + HTTP status + response contract**. `--fail-with-body` tạo nonzero exit code cho nhiều HTTP 4xx/5xx, nhưng response body nếu dùng cách thu khác có thể chứa thông tin nội bộ; mặc định không lưu body và kiểm soát diagnostic verbosity.

**Phân tách status và response:**

| Kết quả | Giải thích tối đa |
|---|---|
| DNS fail | Chưa tới TCP/TLS; kiểm tra resolver/path |
| TCP connect fail | Route/listener/firewall/proxy; chưa chứng minh cert fail |
| TLS verify fail | SNI/SAN/chain/trust/time/mTLS đúng hop cần điều tra |
| HTTP 200 với expected schema | Health endpoint đủ contract đã khai báo |
| HTTP 200 nhưng body/schema sai | Có thể route tới phiên bản/ứng dụng lỗi |
| HTTP 301/302 | Redirect; đừng coi là PASS khi target contract đòi 200 |
| HTTP 401/403 | Có thể synthetic identity hoặc policy sai; không tự mở quyền |
| HTTP 502/503/504 | Proxy/upstream/backend, cần owner và request ID |
| Latency vượt ngưỡng | Có thể queue/retry/GC/network; cần phase timings |

### 17.1. Đừng dùng health endpoint quá nông

`GET /health` trả 200 trên một sidecar có thể không kiểm tra `POST /checkout` hoặc mTLS upstream; ngược lại, health probe đụng DB với tốc độ cao có thể gây tải. Thiết kế **hợp đồng health riêng**: lightweight liveness, readiness phụ thuộc cần thiết và synthetic transaction đã cấp quota/idempotent; không dùng customer data.

## 18. Giữ Host/SNI khi kiểm tra nhiều IP/edge

Ví dụ chỉ khi được phép gọi trực tiếp:

```bash
# Cùng FQDN/SNI, hai IP hợp lệ trong phạm vi kiểm thử.
curl --resolve 'api.example.invalid:443:192.0.2.20' \
  --connect-timeout 3 --max-time 10 --fail-with-body \
  'https://api.example.invalid/health'

curl --resolve 'api.example.invalid:443:192.0.2.21' \
  --connect-timeout 3 --max-time 10 --fail-with-body \
  'https://api.example.invalid/health'
```

`--resolve` giúp curl giữ URL hostname/SNI/Host khi quyết định DNS mapping ở **direct path**. Nếu curl đang dùng explicit forward proxy, proxy có thể tự resolve/connect origin và `--resolve` ở client không đảm bảo được edge đằng sau proxy; ghi actual remote socket và proxy logs. **Không bypass proxy bắt buộc** để ép probe trực tiếp. Nếu edge là anycast, cùng VIP cũng chưa bảo đảm cùng PoP; cần provider-supported edge identity/logs.

### 18.1. Probe per-edge không đồng nghĩa monitor tất cả

Một LB có 50 worker replicas, hai public VIP và ba zones. Kiểm tra hai VIP có thể đủ cho routing external level nhưng **không** đảm bảo từng worker reload certificate. Kết hợp active probes theo public-facing endpoints với config/metrics trên từng proxy/target instance; nêu rõ coverage, không tự nhận toàn bộ fleet khỏe từ một mẫu.

## 19. Kiểm tra gRPC, HTTP/2 và HTTP/3 theo đúng protocol

- **gRPC:** HTTP/2 status 200 có thể kèm `grpc-status` khác zero; phải kiểm tra RPC outcome ở trailers hoặc client RPC status/deadline, không chỉ HTTP status.
- **HTTP/2:** nhiều requests multiplex trên một TLS/TCP connection; health monitor dùng existing connection không kiểm tra new handshakes/cert.
- **HTTP/3/QUIC:** thường UDP/443, có TLS 1.3 integrated vào QUIC và không có TCP SYN; TCP port check có thể xanh dù UDP/443 bị chặn làm H3 fallback.
- **WebSocket/SSE:** một 101 hoặc long-lived stream cần xác minh handshake, heartbeat/message delivery, không xem long duration là latency fail.
- **DNS-over-TLS/HTTPS:** endpoint TLS/HTTP có thể khỏe trong khi resolver logic/nội dung câu trả lời sai; cần kiểm tra application semantics.

Chọn probe/client thực sự hỗ trợ giao thức production. Khi fallback hợp lệ theo thiết kế, cần phân biệt **degraded protocol** với **service down**; không dùng một `curl HTTP/1.1 200` để gọi HTTP/3 healthy.

## 20. Test correctness: điều kiện PASS, FAIL, UNKNOWN, SKIP

Một detector có ít nhất bốn trạng thái:

| Trạng thái | Ý nghĩa | Xử lý |
|---|---|---|
| **PASS** | Probe đã chạy đúng source/target/config và thỏa contract | Ghi result/time/labels |
| **FAIL** | Probe hoàn tất và phát hiện sai contract hoặc transport lỗi | Đánh giá thresholds/corroboration |
| **UNKNOWN** | Probe thiếu quyền/config/source/netns hoặc telemetry không đủ | Alert tới owner monitoring, không báo origin down |
| **SKIP** | Có maintenance window hợp lệ, endpoint chưa thuộc scope | Có thời hạn/lý do, không che lỗi vĩnh viễn |

**Không** ghi PASS khi job không chạy, thời gian dữ liệu quá cũ, DNS không resolve test hostname giả định, hoặc health check tự động bỏ xác minh cert. Nếu mất dữ liệu (no data), hãy có nhánh riêng cho **monitoring failure** để không tạo false green.

### 20.1. Timeout cần tách connect và total

Một probe có `connect_timeout=3s` và `total_timeout=10s` có thể báo:
- TCP connect 3s vượt: nghi DNS, proxy, route, listener.
- TLS handshake kéo dài: TCP đã kết nối nhưng TLS/CA/proxy khó khăn.
- HTTP response 8s: TCP/TLS có thể khỏe, backend/proxy queue.
- Total 10s: cần xét body size, retries, server app behavior.

Không chỉ dùng một “timeout=10s” và gán mọi FAIL cho mạng.

## 21. Test design theo failure signature, không theo lệnh quen

Ví dụ ba incidents có cùng triệu chứng “API chậm”:

| Root cause đã biết | Regression signature | Probe mục tiêu |
|---|---|---|
| Expired cert trên edge B | Fresh TLS với SNI tại B verify fail | Per-edge TLS handshake + full HTTPS |
| BGP failover làm mất return path | TCP SYN-ACK missing khi backup selected | Per-AZ/route TCP+TLS synthetic, route and flow metrics |
| Pod readiness quá sớm | HTTP 503 tăng riêng revision mới | Canary revision-specific HTTP semantics + target readiness |

Nếu chỉ ping chung một VIP, cả ba regression có thể không bị phát hiện. Nếu detector khó triển khai từ exact source/path, ghi hạn chế và bổ sung metric producer ở điểm phù hợp, không đánh tráo bằng test ở laptop.

## 22. Phân bố lỗi gián đoạn và xác suất bỏ sót

Giả sử lỗi xảy ra độc lập với xác suất `p` trên mỗi probe, thực hiện `n` phép thử độc lập. Xác suất thấy ít nhất một FAIL là:

\[
P(\text{phát hiện ít nhất một lỗi}) = 1-(1-p)^n
\]

Với `p=1%` và `n=100`, kết quả gần `1-0.99^{100} \approx 63.4\%`; **100 probes vẫn có ~36.6% khả năng không thấy lỗi**, dưới giả định độc lập. Nếu lỗi xảy ra theo burst/zone/connection affinity, các phép thử **không độc lập**, con số trên không dùng trực tiếp.

### 22.1. Vì sao một probe mỗi phút có thể bỏ qua outage 3 giây

Một detector chạy đúng mỗi phút và lỗi ngẫu nhiên kéo dài ba giây có thể bỏ sót nhiều lần nếu pha probe không rơi vào cửa sổ đó. Các cách bù:
- Instrument error counters từ real traffic.
- Bắt request attempts và retries trong client telemetry.
- Tăng coverage giữa zones/sources **theo ngân sách tải**.
- Ghi event-driven changes/rekey/deploy alerts.
- Dùng probe jitter/sampling hợp lý để giảm correlation của job schedulers.
- Khi cần xác nhận, scoped temporary elevated diagnostics có owner.

Đừng tăng tần suất đến mức gây DDoS cho dependency hoặc phát sinh chi phí không được phê duyệt.

## 23. Ngưỡng alert: tránh một lần timeout báo sự cố toàn hệ thống

Một ví dụ signal:

```text
Probe interval: 60 s, one request per region
Critical: at least 3 failures in last 5 attempts
AND corroborated real-user 5xx/error budget burn
Warning: one region's TLS certificate verify failures >0 in 2 windows
No-data: expected probe missing for 3 minutes -> monitoring alert
Maintenance: explicit owner + expiration, still log outcomes
```

Ngưỡng là **minh họa**, cần tinh chỉnh bằng baseline, SLO, impact, traffic volume, receiver expectations và failure class. Với sự cố security-critical như chứng thư sai, có thể cần alert nhanh hơn nhiều so với latency variance; với 1/1000 failures không đại diện, cần cohort và confidence.

### 23.1. Alert không có tác vụ tiếp theo là alert kém

Mỗi alert phải chứa:
- Tên check, symptom/failure class, severity.
- Source region/netns và destination, protocol, resolved/actual remote IP.
- Timestamps/last_success/last_failure, number of attempts trong window.
- Error class (DNS/TCP/TLS/HTTP/no data) và recent changes.
- Link tới **runbook version ổn định**, dashboard/log/capture query.
- Owner, escalation, maintenance state và correlation/incident ID.
- Action đầu tiên an toàn, ví dụ “kiểm tra 2 failure signatures tại edge A/B”, không “restart all pods”.

Không nhúng credential hoặc customer identifiers vào alert labels/Slack payload.

## 24. SLO và error budget: cần đúng denominator

Ví dụ SLO availability là `99.9%` của **logical valid requests** trên 30 ngày, error budget là `0.1%`. Trong 5 phút có tỉ lệ lỗi 2% trên cohort đủ mẫu, đó là burn-rate xấp xỉ `2% / 0.1% = 20×` đối với cách định nghĩa lỗi/denominator cùng SLO. Nhưng:

- 20× chỉ có ý nghĩa nếu SLI/error budget defined correctly.
- Synthetic attempts không tự bằng user logical requests.
- HTTP 200 sau retry có thể che attempt-level TLS fail.
- Percentile p95 client không phải network RTT.
- Tỉ lệ từ 10 synthetic probes có variance lớn hơn từ 10,000 valid requests; phải xem count.
- Multi-window burn rate/duration và alert severity cần có chiến lược riêng.

### 24.1. Latency SLO thường phải đo application, không chỉ ping

Một SLO “95% checkout responses hoàn tất dưới 500 ms” cần monotonic end-to-end client/server semantics rõ ràng, có thể bao gồm proxy/queue/retries. Nó không thể được chứng minh bằng ICMP ping 5ms. Network latency checks có ích để khoanh vùng nhưng chỉ là **contributing signal**, không thay SLO.

## 25. Những nhãn metric nên có và không nên có

| Nên giữ | Vì sao | Cẩn trọng |
|---|---|---|
| service, environment, region/zone | Khoanh vùng | Giá trị chuẩn hóa, cardinality thấp |
| protocol, IP family, probe class | Tách TCP/TLS/HTTP | Không nhầm QUIC và TCP |
| endpoint group, tunnel ID | So primary/backup | Không để secret topology lộ public |
| failure_class | Alert có hành động | Chuẩn hóa DNS/TCP/TLS/HTTP |
| client library/version class | Tách trust/reuse khác nhau | Tránh labels tự do không kiểm soát |
| instance/revision giới hạn | Tìm canary regression | Tùy số lượng Pod/ephemeral IDs |

Không dùng request ID, customer ID, TCP source port hay raw full URL query làm **Prometheus labels**: tạo cardinality explosion, chi phí, rủi ro privacy. Chi tiết per-request nên giữ trong logs/traces với retention/RBAC thích hợp, dùng exemplars/links khi hạ tầng hỗ trợ.

## 26. Dashboard và cảnh báo khác một bản tổng hợp sự cố

Một dashboard tốt trả lời:
- Phép thử chạy gần nhất lúc nào? Có **no data** không?
- Failures theo layer/cohort? Có bị retries che?
- Chứng thư đang được trình ở **mọi intended endpoints** có valid chain/SAN không?
- Route primary/backup, selected nexthop, BGP/VPN health ra sao?
- App error rate và latency có đổi theo release/region?
- Synthetic pass rate với confidence/sample count?
- Alert có link runbook và owner không?

Dashboard không tự làm remediation. Runbook phải hướng dẫn **truy vấn/cách đọc** và nêu điều kiện không được thực hiện hành động khi thiếu bằng chứng. Đừng tự động rollback chỉ vì một dashboard panel đỏ mà không có guardrails.

## 27. Canary validation với ngưỡng dừng và rollback

Một thay đổi sửa TLS/route/app nên có kế hoạch:

1. Scope rõ: một Ingress replica/zone/traffic cohort được phép.
2. Baseline: same cohort trước change, error/latency/handshake/version metrics.
3. Canary: triển khai nhỏ, xác nhận updated config effective.
4. Probe đúng path: DNS/TCP/TLS/HTTP/mTLS nếu áp dụng.
5. Guardrails: threshold, data freshness, min request count, timeout.
6. Pause/wait: đủ window để thấy lỗi ngẫu nhiên và cache propagation.
7. Expand chỉ khi PASS và monitoring reliable.
8. Abort/rollback nếu pre-defined trigger xảy ra, theo authority.
9. Hậu kiểm all paths cùng security policy và fallbacks.
10. Ghi change ID, rollback decision, artifacts và owner.

**Điều kiện rollback** có thể gồm TLS cert verify failures, 5xx tăng vượt ngưỡng, dependency unavailable hoặc route loss. Nhưng rollback cần xét certificate expiry, DB schema migration, compatibility và network state; không có nút “revert everything” an toàn mặc định.

### 27.1. Khi metrics chưa đủ số mẫu

Không phán PASS nếu canary chỉ nhận 2 requests/5 phút nhưng regression rate hiếm 1%. Chờ/thu additional **approved** traffic hoặc giữ trạng thái “insufficient evidence”; không ép production load test ngoài SLO/traffic budget để đạt sample count.

## 28. Detector phải kiểm tra security regression

Một fix “giúp HTTP PASS” có thể là mở hết firewall hoặc tắt verify certificate, nhưng tạo security incident. Cần negative controls được phép:

- Request thiếu client mTLS identity **vẫn bị từ chối** ở lab/staging theo chính sách.
- TLS hostname mismatch **vẫn FAIL** ở một endpoint giả định thuộc lab.
- Egress forbidden destination **vẫn bị chặn**, không probe ngoài danh sách được phép.
- NetworkPolicy segmentation giữa namespaces/tenants vẫn được giữ.
- Proxy auth 407 cho identity không hợp lệ theo policy test, không dùng secret thật.
- Unauthorized HTTP request nhận expected 401/403, không chuyển thành 200.
- Public listener không tự mở cổng management/admin.

**Negative security tests chỉ chạy trong lab/staging hoặc environment được cấp quyền**, với danh tính thử nghiệm và phạm vi được duyệt. Không gửi traffic không được phép hoặc cố vượt segmentation ở production để “chứng minh policy”.

## 29. Tái hiện lỗi để xác minh detector: không phá production

Để kiểm tra logic alert, có ba mức:

| Mức | Cách an toàn | Giới hạn |
|---|---|---|
| Unit/config test | Feed synthetic monitor input FAIL/PASS/no-data | Không kiểm tra network path thật |
| Staging fault injection | Staging cert mismatch, blocked test route hoặc backend 503 được kiểm soát | Cần parity/owner, tránh dùng secret thật |
| Production shadow observe | So telemetry/checks với real incidents và canary an toàn | Không cố gây lỗi để test |

Một runbook chỉ được gọi là **“đã kiểm chứng khả năng phát hiện”** khi detector đã có bằng chứng nhận đúng failure signature ở mức phù hợp, không tạo false green/no data. Nếu chưa test fault path, ghi “detector configured; sensitivity not yet verified” thay vì PASS.

### 29.1. Test kịch bản rollback và escalation

Có thể tabletop:
- Nếu TLS active probe báo leaf expired ở edge B: ai chịu trách nhiệm CA/Ingress?
- Nếu TCP fails trước TLS: đội network nhận ticket, có log/capture nào?
- Nếu probe engine mất token/permission: cảnh báo monitoring-no-data tới ai?
- Nếu rollback cert khiến mTLS client CA cũ bị reject: dừng ra sao?
- Nếu BGP failover route đã chọn backup nhưng HTTPS fail: có runbook riêng cho return path không?

Một bài diễn tập như vậy kiểm tra **con người, quyền và thông tin** mà không gây lỗi thật.

## 30. Runbook không chỉ là danh sách lệnh

Một runbook đạt chuẩn cần giúp người trực ca không từng tham gia incident cũ vẫn xác định được:

| Trường | Nội dung tối thiểu | Lý do |
|---|---|---|
| ID, tiêu đề và phiên bản | `NET-RUN-009 v1.2`, repo/review date | Có thể truy xuất và rollback tài liệu |
| Mục đích/phạm vi | Lỗi nào, source/destination/path nào | Tránh dùng nhầm lỗi khác |
| Trigger | Alert name, query, threshold và link | Biết vì sao runbook được mở |
| Impact & severity | User cohorts, business impact, SLO | Ưu tiên phản ứng |
| Prerequisite & access | RBAC, context, host/netns, owner | Không chạy nhầm cluster/tenant |
| Sơ đồ path | Client→DNS/proxy→edge→backend/return | Biết điểm đo nào cần xem |
| First-safe-check | Read-only commands, expected observations | Tránh phá evidence |
| Decision tree | DNS/TCP/TLS/HTTP branches | Không restart chung |
| Diagnosis evidence | Request/flow/trace ID, timestamps, uncertainty | Đủ căn cứ nâng độ tin cậy |
| Remediation | Người duyệt, approved change, điều kiện | Tách quan sát khỏi chỉnh cấu hình |
| Rollback | Ngưỡng, người thực hiện, dependencies | Giới hạn blast radius |
| Validation | Trước/sau, exact cohort + negative controls | Đảm bảo sửa đúng và an toàn |
| Recurrence detector | Check ID, interval, threshold, owner | Không để lỗi tái diễn âm thầm |
| Escalation | Khi nào gọi Network/PKI/App/SRE | Không mất thời gian tranh trách nhiệm |
| Known limitations | Sampling, unavailable logs, path not covered | Không kết luận quá mức |

Một file tài liệu không có người chịu trách nhiệm hoặc link từ alert thường không được dùng trong áp lực on-call. Tạo artifact có đường dẫn ổn định, review định kỳ và trạng thái **active/deprecated**; không để hai runbook mâu thuẫn cùng tồn tại mà không có ưu tiên.

### 30.1. Mẫu runbook dạng Markdown

```markdown
# NET-RUN-009 — TLS handshake fails after edge cert rotation

Owner: Platform On-call / PKI
Reviewed: YYYY-MM-DD
Incident: INC-EXAMPLE
Change: CHG-EXAMPLE
Detector: network-api-tls-edge-b
Source cohort: synthetic-prober-zone-west
Target: api.example.invalid:443, edge-B
Severity: Warning unless user error budget burn confirms critical

## Trigger
- 3 failed TLS validation windows in 5 minutes; fresh handshakes.
- No-data alert is separate; do not treat missing samples as success.

## Safe triage (read-only)
1. Confirm alert freshness, source, target and maintenance state.
2. Check DNS/route/TCP from approved source. If TCP fails, go network.
3. If TCP passes, compare SNI+SAN+chain on intended edges.
4. Compare effective proxy cert fingerprint with PKI release record.
5. Check backend HTTP contract separately from TLS success.
6. Keep request ID, timestamp UTC and redacted evidence.

## Escalation and change
- PKI owns certificate, Platform owns proxy reload, Network owns path.
- No certificate verification bypass; no unapproved restart.
- Any configuration change requires existing change-control process.

## Validate
- New verified TLS handshakes across affected edges.
- HTTPS application synthetic and user-facing error SLI.
- mTLS/egress negative controls remain enforced.
- Monitor multiple windows and record exact results.
```

Đây là mẫu giáo trình, không tự là lệnh production hoặc ticket thật. Khi viết runbook nội bộ, thay placeholders bằng tài nguyên có chủ quyền, không đưa credentials/private keys vào file.

## 31. Decision tree nên bắt đầu bằng lỗi quan sát

```text
Alert fires / synthetic FAIL
    |
    +--> Probe missing/no data?
    |      -> Monitoring job, credentials, permissions, collector
    |
    +--> DNS error?
    |      -> Resolver/QNAME/QTYPE/cache/source view
    |
    +--> TCP connect error?
    |      -> Actual IP, route, firewall, listener, NAT, reply
    |
    +--> TLS verification error?
    |      -> SNI/SAN/chain/expiry/client trust/mTLS
    |
    +--> HTTP 4xx/5xx or slow?
    |      -> Proxy upstream, revision/ready state, backend/logs
    |
    +--> Synthetic PASS, user SLI FAIL?
           -> Coverage gap, identity, method, payload, region,
              retry/connection reuse, real-user cohort
```

Ở mỗi nhánh, ghi **điều kiện dừng**. Nếu TCP chưa kết nối, không ép người trực kiểm tra chứng thư tại hostname khác rồi sửa CA. Nếu nguồn test thiếu egress permission, đó có thể là monitoring misconfiguration; kiểm tra chủ sở hữu và policy trước khi định nghĩa service down.

## 32. Lệnh trong runbook phải có ngữ cảnh và kỳ vọng

**Không đạt:**

```text
Step: Run curl, ip route and tcpdump. If still broken restart gateway.
```

**Đạt hơn:**

```text
Step: On affected Pod network namespace, note actual remote IP/port.
Command: ip -4 route get <approved destination IPv4>
Expected: route via approved egress gateway for source subnet.
If not: record table, source, time and escalate Network owner;
do NOT modify route in read-only triage.

Step: Use authorized synthetic identity to make one HTTPS request.
Expected: TLS verify=true, HTTP 200 with health response contract.
If TLS fail: stop HTTP conclusions; collect peer cert/SNI and PKI owner.
If HTTP 503 after TLS: collect proxy upstream target and App owner.

Stop: endpoint may mutate customer state or synthetic authorization
has expired; report BLOCKED rather than retrying indefinitely.
```

Lệnh có chỗ chứa `<...>` là template; thay bằng giá trị được phê duyệt trước khi thực hiện. Không đặt placeholder shell nguyên văn rồi nghĩ đã test thành công. **Không** yêu cầu operator copy/chạy một command chứa mật khẩu dính vào process arguments/history.

## 33. Một Bash probe an toàn tối thiểu và giới hạn của nó

Đoạn sau chỉ là **mẫu giảng dạy để chạy trên endpoint staging đã cấp quyền**. Nó không lên lịch, không sửa network và không chứa credential. Curl phải có hỗ trợ `--fail-with-body` nếu chọn sử dụng tùy chọn đó; ở đây kiểm tra HTTP status riêng.

```bash
#!/usr/bin/env bash
# Example: one staging-only HTTP check, no writes to target.
set -u

url="https://api.example.invalid/health"
tmp="$(curl --silent --show-error \
  --connect-timeout 3 --max-time 10 \
  --output /dev/null \
  --write-out '%{http_code}' "$url")"
rc=$?

if [ "$rc" -eq 0 ] && [ "$tmp" = "200" ]; then
  printf 'PASS layer=http status=%s\n' "$tmp"
  exit 0
fi

printf 'FAIL layer=http curl_exit=%s status=%s\n' "$rc" "$tmp"
exit 1
```

Lưu ý quan trọng:

1. Đây chỉ là **một HTTP status probe**; không tự kiểm tra body schema, certificate expiry margin, mọi edges, gRPC statuses hoặc mTLS nếu không cấu hình.
2. Curl mặc định thực hiện TLS verification theo trust options/runtime; không thêm `-k`.
3. Nếu system proxy/env khác app thật, probe có thể chọn đường khác; ghi effective proxy và actual remote IP.
4. `curl --silent --show-error` có thể in error text/hostnames ra stderr; production logs phải có RBAC và không in secrets.
5. Chạy script bằng công cụ scheduler được phê duyệt, giới hạn frequency/concurrency và dẫn output về monitoring; không tự dùng vòng lặp vô hạn.
6. Response status 200 có thể đến từ cache/proxy/health endpoint quá nông; cần kiểm tra nơi tạo response và contract.
7. Nếu DNS của `.invalid` trả failure trong ví dụ, đó là expected vì hostname minh họa không tồn tại; không coi bài mẫu đã kiểm tra service thật.

### 33.1. Kết quả rc=0 không phải toàn bộ SLO

Một script PASS trong staging chưa chứng minh production path; một check production HTTP 200 không chứng minh every customer workflow. Thiết kế checks riêng **transport security + app semantics + user SLIs**, rồi ghép signals khi alert.

## 34. Checklist kỹ thuật cho runbook pull request

Trước khi merge thay đổi tài liệu/monitor:

- Có incident/change ID và dẫn chứng root-cause confidence?
- Tên alert, probe source/target và owner có khớp system hiện tại?
- Từng command là read-only hay action có mutation? Có gắn nhãn rõ?
- Input placeholders có được định nghĩa và lấy từ nguồn nào?
- Có ví dụ expected output/pass/fail và hướng xử lý khác nhau?
- Có rollback trigger và quyền phê duyệt, không mặc định restart?
- Có lộ secret, private topology hoặc dữ liệu khách hàng?
- Mốc thời gian có timezone, event-vs-ingest semantics?
- Có kiểm chứng A/AAAA, proxy/noProxy, source netns phù hợp?
- Negative controls về security sau fix vẫn hiệu lực?
- Alert/runbook links ổn định và có người nhận escalation?
- Chạy static lint/schema tests theo pipeline hiện có (do Prime/owner tổ chức), không yêu cầu người trực manually chạy builds khi incident.

Runbook có thể được lưu dưới version control và review giống code. Nhưng **text thay đổi không đủ**: định kỳ phải diễn tập khả năng truy cập dashboards/permissions và phép đo.

## 35. Quản trị quyền, trạng thái và vòng đời runbook

Mỗi runbook cần:

- **Owner:** một team chịu trách nhiệm cập nhật, không chỉ người viết đầu.
- **Reviewer:** network/PKI/security/app tùy hop và mức ảnh hưởng.
- **Last verified:** ngày test tại staging/observed incident, version tool.
- **Active/deprecated:** khi endpoint/architecture thay đổi phải archive/redirect.
- **Change history:** lý do đổi threshold, detector/query, expected output.
- **Escalation path:** on-call rota và backup owner hợp lệ.
- **Access prerequisites:** read-only dashboards/logs trước; privileged changes chỉ qua owner.
- **Runbook dependency:** sự thay đổi DNS/LB/CNI/PKI/monitor backend làm detector lỗi.
- **Security/privacy:** minimize data and retention theo policy, tránh secrets trong Git/chat.

Một runbook cũ ghi IP hardcoded trước migration có thể đưa operator kiểm tra nhầm edge đã retired và kết luận “healthy” dù khách hàng fail trên edge mới. Review phải xác minh dynamic inventory hoặc nguồn-of-truth phù hợp; đừng dựa vào stale diagrams.

## 36. Một detector cần được quản trị như dịch vụ

Detector cũng có outage:
- Prober Pod crash/evicted/scheduled vào zone khác source intent.
- Credentials/monitoring token hết hạn.
- Truststore ở prober stale tạo false positive TLS fail.
- Service discovery target list không cập nhật edge mới.
- New environment không có probe/owner.
- Job/collector sampling hoặc log shipping chậm.
- Alertmanager notification receiver/silence configuration sai.
- Firewall thay đổi làm probe nguồn bị chặn riêng, trong khi user path khác.
- Probe luôn dùng connection reuse, bỏ sót fresh handshake expiry.
- Probe còn chạy nhưng data quá cũ và dashboard hiển thị last PASS.

Do đó cần **meta-monitoring**: job uptime, last-successful-run timestamp, target inventory freshness, no-data alerts, notification delivery test và periodic review. Tách “service down” khỏi “probe unhealthy” bằng failure class/owner; **mất probe không đồng nghĩa hệ thống khỏe**.

### 36.1. Tránh vòng phụ thuộc

Nếu alert system cần đúng API đang được probe để gửi cảnh báo, khi API chết thì notification cũng chết. Cần đường quan sát/notification đủ độc lập theo kiến trúc được duyệt. Không thể bảo đảm tuyệt đối độc lập nhưng phải nêu dependency và kế hoạch fallback cho major outage.

## 37. Đo hiệu quả của runbook và detector sau vận hành

Một số chỉ số:

| Chỉ số | Ý nghĩa | Cạm bẫy |
|---|---|---|
| Time to detect (TTD) | Từ failure onset đến alert actionable | Onset time khó xác định, clock/sampling |
| Time to acknowledge | Alert→on-call ack | Ack không là remediation |
| Time to mitigation | Incident start→user impact giảm | Retry có thể che user impact |
| Mean time to recover (MTTR) | Thời gian từ failure đến recovery theo định nghĩa | Mean bị outliers, cohort khác nhau |
| Detection coverage | % failure modes có detector | Đếm detector không thay test sensitivity |
| Alert precision | % alerts actionable, true positive | Không được bỏ qua false negatives |
| Alert recall/sensitivity | % incidents cần phát hiện được cảnh báo | Nhiều lỗi không có ground truth |
| Runbook execution success | Người trực hoàn thành safe triage/validation | Dùng metrics và review, không ép speed |
| False-negative count | Lỗi quay lại nhưng detector không báo | Phải liên kết customer incident và logs |
| Security regressions | Có bypass/privilege widening sau fix? | HTTP success có thể che vi phạm |

Một detector quá nhạy spam 500 cảnh báo/ngày khiến on-call mất niềm tin; detector quá “im” có thể bỏ sót lỗi. Tối ưu theo impact, tính đặc hiệu, khả năng hành động và chất lượng mẫu, không tối ưu riêng số lượng alerts.

## 38. Checklist hậu kiểm sau rollout và trước đóng incident

Một sự cố chỉ nên đóng ở mức technical validation khi:

1. Biện pháp đã thực hiện có change ID/owner.
2. Đã đọc **effective state** ở đúng instance/hop, không chỉ desired config.
3. Đã thử **failing cohort ban đầu** và các dependencies liên quan.
4. DNS, IP/route, TCP, TLS/mTLS, HTTP/gRPC được tách theo lỗi thực.
5. Negative security controls vẫn đạt.
6. App SLI/SLO và error-rate/latency cải thiện qua đủ window.
7. HA/failover/backup path được xác minh theo điều kiện an toàn/phê duyệt, không ép fault.
8. Alert/query detecting recurrence đã có owner, schedule và check version.
9. Monitor no-data/permissions và alert delivery được test.
10. Runbook có steps, output, rollback, escalation và limitation.
11. Chưa có unknown blockers có thể gây tái diễn mà không được chấp nhận rủi ro.
12. Đã chuyển post-incident learning sang backlog với deadline/owner nếu check chưa thể triển khai.

Khi điều kiện 8–10 chưa đạt, có thể **khắc phục tác động người dùng** nhưng chưa hoàn tất action item “prevent recurrence”. Báo đúng trạng thái, không dùng chữ “closed forever”.

## 39. Ca thực hành A — Chứng thư mới được cập nhật nhưng một edge chưa reload

**Sự cố ban đầu:** TLS handshake trên edge-B fail vì leaf cert SAN thiếu hostname; đội PKI sửa Secret và edge-A trả HTTPS 200.

**Runbook sai:** “Sau rotation kiểm tra Secret NotAfter và curl một lần tới hostname”. Điều này không quan sát leaf mà B đang trình.

**Thiết kế đúng:** Ghi các endpoint/instance cần phục vụ, kiểm tra fresh TLS handshake có SNI/hostname verification qua source phù hợp tới edge-A/B, đọc SHA-256 fingerprint/chain và health HTTP trên từng edge. Detector alert khi một edge FAIL qua nhiều windows hoặc khi inventory/listener cert khác approved state, kèm no-data.

**Phản chứng:** Edge B trình đúng cert nhưng client vẫn FAIL mTLS do client CA riêng; không được tự báo cert hot-reload là nguyên nhân. Negative control là invalid hostname vẫn bị reject ở staging.

## 40. Ca thực hành B — Detector dùng curl insecure luôn báo xanh

**Sự cố:** Certificate expired, khách hàng nhận browser/Java TLS errors; synthetic chạy `curl --insecure -I` nhận HTTP 200.

**Lý do:** Check bỏ qua đúng điều kiện client cần: certificate validation. `-I` còn thay GET thành HEAD nên có thể đo endpoint khác.

**Hành động:** Sửa monitor để giữ hostname/SNI, trust verification và đúng method/path; staging fault injection với cert hết hạn giả định phải khiến monitor FAIL. Không dùng cert giả lên production. Runbook phải ghi mẫu lệnh an toàn và giải thích `--insecure` là **không hợp lệ** làm acceptance check.

## 41. Ca thực hành C — Ping xanh, TCP/443 bị egress firewall chặn

**Triệu chứng:** Một firewall change làm ứng dụng không mở được TCP/443 tới partner. Ping tới một IP công khai vẫn PASS.

**Runbook cải tiến:** Trên cùng application namespace, đọc actual resolved/remote IP, TCP SYN/route/firewall counters, test TCP connect và full HTTPS theo approved proxy design. Detector phải sử dụng app-like TCP/HTTPS path, không chỉ ICMP reachability.

**Phản chứng:** TCP established và TLS verification fail; lúc đó firewall TCP deny chưa giải thích lỗi. Không mở allow-all egress như remediation.

## 42. Ca thực hành D — BGP backup up nhưng return path vẫn mất

**Sự cố:** Sau failover backup tunnel có BGP Established nhưng HTTPS SYN timeout. Flow logs cho thấy SYN tới backend, SYN-ACK mất trên đường về qua stateful gateway khác.

**Detector phù hợp:** Synthetics từ hai source zones theo route primary/backup, đo TCP+TLS và, khi có thể, per-tunnel route/flow state; alert khi backup được chọn mà new TCP không hoàn tất. Runbook đưa sơ đồ forward/return, NAT mapping và các lệnh chỉ đọc.

**Giới hạn:** Một probe từ office chỉ dùng primary không kiểm chứng backup. Không ép BGP failover trên production để thử detector.

## 43. Ca thực hành E — Deploy R12 Ready nhưng business endpoint 503

**Sự cố:** R12 `/health` trả 200, nhưng `/checkout` trả 503 vì connection pool tới DB chưa sẵn sàng.

**Check sai:** Readiness và synthetic GET `/health` làm tất cả xanh.

**Check tốt hơn:** Canary traffic ở endpoint nghiệp vụ thử nghiệm không gây ghi dữ liệu thật, có request ID, kiểm tra backend revision, 503 rate và latency; app owner định nghĩa readiness dependency theo design.

**Phản chứng:** Cùng revision R12 lỗi chỉ AZ west nhưng R12 east khỏe, cần kiểm tra route/DB zone và confounding trước khi chốt bug deployment.

## 44. Ca thực hành F — HTTP/2 pooled connections che stale certificate

**Sự cố:** Cert mới ở proxy-A đúng; proxy-B vẫn cert cũ. Một synthetic HTTP/2 lâu sống chỉ dùng kết nối A được tạo trước rotation nên luôn HTTP 200.

**Runbook và detector:** Có hai checks độc lập: (1) fresh TLS handshake đến mọi intended TLS endpoints, (2) HTTP/gRPC request-level SLI theo client thật. Ghi connection age/resumption/peer certificate context khi telemetry hỗ trợ.

**Không làm:** Close toàn bộ production connections để “thử vòng rotate”; nếu cần full-handshake validation dùng prober được cấp quota hoặc staging.

## 45. Ca thực hành G — mTLS được “sửa” bằng tắt yêu cầu client cert

**Sự cố:** Client CA rotation thiếu overlap, mTLS handshake fail. Một hotfix tạm biến clientAuth từ required thành optional khiến HTTP probe báo PASS.

**Vấn đề:** Service trở nên accessible bằng identity không được phép; PASS về availability nhưng **FAIL về security**.

**Runbook yêu cầu:** Positive mTLS validation bằng test identity có quyền và negative control staging với missing/untrusted client certificate phải bị reject. Chủ PKI thực hiện planned CA overlap và revocation phù hợp; cảnh báo security regression độc lập với HTTP health.

## 46. Ca thực hành H — Alert error rate đếm request attempts sai

**Dữ liệu:** 1.000 logical requests, 1.200 attempts do retries, 80 attempts gặp connect timeout, nhưng final logical failures chỉ 10.

**Nhận định:** Attempt-level transport regression đáng chú ý, nhưng không được gọi 80/1.000 là user-visible failure rate nếu các lần retry thuộc cùng logical request. Detector nên đo cả attempts failure và logical SLI error rate, kèm denominator rõ.

**Phép thử:** Ghép request ID/attempt number, app client retries/target changes. Không thay timeout/retry production để làm số liệu đẹp trước khi phân tích.

## 47. Ca thực hành I — Probe thiếu quyền nhưng dashboard hiển thị lần PASS cũ

**Sự cố:** Prober identity hết hạn; job không chạy từ 09:00. Dashboard lúc 10:00 vẫn hiển thị giá trị `probe_success=1` của lần cuối, trong khi backend đang lỗi.

**Khắc phục detector:** Có metric timestamp/last-run age và alert **no data/collector unhealthy**; chart không được coi last green là current PASS. Runbook chỉ rõ việc kiểm tra prober service account, network source, scheduler, exporter/notification path và owner monitoring.

**Phản chứng:** Probe chạy đủ và kết quả mới PASS, nhưng real-user requests fail ở cohort khác: coverage gap chứ không nhất thiết monitoring job down.

## 48. Ca thực hành J — Một probe/phút bỏ sót outage 3 giây

**Sự cố:** BGP route flap kéo dài ba giây mỗi vài giờ, real-user TCP timeouts tăng trong các bursts. Probe chạy ở giây 00 mỗi phút, luôn PASS.

**Giải thích:** Tần suất/phase sampling không phủ cửa sổ lỗi. Một check chạy quá thưa hoặc cùng pha với lịch route change có thể false green. Tăng cadence có giới hạn, bổ sung real-user attempt-level error counters, selected route/forwarding telemetry và alert correlation với BGP transitions; không dùng mỗi SYN RTT probe đơn lẻ.

**Phép thử:** Dùng lịch sự kiện đã biết và phát lại event data cho detector trong test environment; không force route flap production. Đánh giá time-to-detect và tỷ lệ missed incidents theo từng cohort.

## 49. Ca thực hành K — Certificate expiry inventory xanh nhưng listener vẫn dùng cert cũ

**Bối cảnh:** Secret mới sẽ hết hạn trong 300 ngày, inventory checker PASS. Một Ingress instance chưa reload, trình cert cũ còn 2 ngày sẽ hết hạn.

**Nguyên nhân detector bỏ sót:** Check đọc **desired certificate object**, không kiểm tra **peer-presented certificate**. Runbook cập nhật hai mốc: cert in store và cert actually served từ new handshake tại endpoint. Alert sớm khi mỗi edge cert expiry margin thấp hơn policy và khi version/fingerprint không nằm trong allowed rollout overlap.

**Lưu ý:** Fingerprint khác giữa hai edge trong transition không tự là FAIL nếu cả hai valid/approved; đừng alert chỉ vì khác mà không đọc policy/window.

## 50. Ca thực hành L — Negative security control bị bỏ quên sau firewall fix

**Sự cố:** Network owner mở outbound HTTPS để khắc phục TCP timeout. App synthetic nhận HTTP 200, nhưng chính rule mới cho phép truy cập một admin endpoint ngoài phạm vi.

**Runbook điều chỉnh:** Hậu kiểm availability **và** segmentation. Ở lab/staging hoặc synthetic identity được duyệt, forbidden path vẫn deny, allowed partner API PASS; so exact firewall rule/source IP/dest port, ghi regression security nếu rule nới quá mức.

**Không làm:** Chủ động truy cập admin endpoint chưa được phép trên production để test; không sửa ACL bằng một `allow all` hoặc xóa NAT state tùy tiện.

## 51. Ca thực hành M — Canary báo PASS sau hai request

**Sự cố:** Regression chỉ xảy ra khoảng 1% khi dùng new TLS connection; canary R14 nhận đúng hai requests đều HTTP 200, pipeline tự động mở 100% traffic.

**Phân tích:** Với p=1%, hai samples rất dễ không gặp lỗi. Cần minimum count/window, fresh connection test, real-user attempt-level TLS errors, guardrail route/edge cohorts và trạng thái **insufficient evidence** thay vì PASS. Tăng traffic cần theo giới hạn và owner, không chạy load test ồ ạt để đủ mẫu.

**Phản chứng:** Có đủ new-handshake samples trên mọi targeted edges và zero TLS errors với confidence phù hợp; deployment có thể tiếp tục theo planned progressive rollout.

## 52. Ca thực hành N — DNS check xanh nhưng Java vẫn nối VIP cũ

**Bối cảnh:** Sau DNS cutover, `dig` từ prober nhận VIP B đúng; Java client trong Kubernetes giữ pooled socket tới VIP A đã rút backend và nhận 503.

**Phân tích:** Shell DNS resolver + DNS record correctness không chứng minh in-app resolver/connection pool state. Detector bổ sung per-client actual remote socket/connection age và HTTP attempts tới đúng path; runbook liên kết DNS TTL, cache, resolver và app pool metrics. Không rollout restart toàn bộ để flush cache trước khi xác minh và có owner.

## 53. Ca thực hành O — HTTP/3 giảm cấp sang HTTP/2 nhưng monitor vẫn HTTP 200

**Sự cố:** UDP/443 bị firewall giới hạn ở một source ISP; browser/client fallback HTTP/2/TCP và nhận HTTP 200, nhưng latency cao và H3 usage mất.

**Detector:** Ghi negotiated protocol/ALPN và QUIC handshake/fallback/error rate nếu HTTP/3 là requirement; kiểm thử protocol-capable client từ impacted ISP với source identity phù hợp. Một curl HTTP/1.1 200 chỉ chứng minh chức năng fallback, không chứng minh QUIC path.

**Runbook:** Tách protocol degradation khỏi availability outage; phối hợp network/security, không mở UDP/443 toàn Internet khi chưa biết policy.

## 54. Ca thực hành P — Runbook ghi restart gateway, người trực gây outage rộng

**Bối cảnh:** Trong incident cũ đội xử lý bằng restart proxy gateway sau khi tìm được misloaded cert. Runbook sau đó chỉ ghi `restart gateway when TLS fails`. Khi DNS NXDOMAIN tái diễn, người trực restart toàn bộ gateways dù lỗi ở resolver.

**Sai lầm:** Biến **remediation theo điều kiện cụ thể** thành lệnh tự động cho mọi triệu chứng TLS/HTTP. Cập nhật tree DNS→TCP→TLS→HTTP, required evidence, approvals, service owner, blast radius, rollback và stop conditions. Triển khai tài liệu versioned với review/security, huấn luyện tabletop; không tự động restart từ alert mà chưa có validation predicate.

## 55. Ca thực hành Q — Alert tạo 500 sự kiện/ngày từ timeout giả

**Dữ liệu:** Một prober Pod có CPU throttling và không đồng bộ DNS cache; single-check 1-second timeout gây 500 alerts/ngày, trong khi user SLI ổn.

**Khắc phục detector:** Đo probe execution delay, resource limits, connect/TLS/total phases, sample count, label source; thêm threshold/sustained windows và corroboration theo impact, hoặc di chuyển prober có owner nếu nguồn hiện tại không đại diện. Không đơn giản tăng timeout lên 120s để che outage ngắn có thật.

**Điều kiện dừng:** Nếu prober không tin cậy, phát monitoring-health alert và tạm hạ độ tin của service signal theo policy; không gán mọi FAIL cho backend.

## 56. Ca thực hành R — Detector có nhưng on-call không thể thực thi runbook

**Bối cảnh:** Một alert TLS verify failure hoạt động, liên kết runbook của team cũ. On-call mới không được cấp quyền xem cloud VPN logs, probe secret đã expired và trang hướng dẫn nói dùng CLI không còn tồn tại.

**Phân tích:** Kỹ thuật phát hiện đã hoạt động nhưng **response chain** bị gãy. Sửa owner/escalation, link/doc version, RBAC read-only, fallback evidence path, tool version/commands, maintenance/no-data policy; diễn tập tabletop dưới vai trò on-call mới. Runbook không được tuyên bố “ready” chỉ vì markdown có tồn tại.

**Hậu kiểm:** Cho người trực không tham gia incident cũ hoàn thành triage trong môi trường được phép, ghi gaps/assumptions và cập nhật tài liệu. Không gửi shared admin credentials để vượt quyền trong ca trực.

## 57. Bài tập tự luyện có đáp án

### Bài 1 — Vì sao một fix được xác minh bằng HTTP 200 chưa đủ để đóng action item “chống tái diễn”?

**Đáp án:** HTTP 200 chỉ phản ánh một phép thử tại một thời điểm, một nguồn và một path. Action item chống tái diễn còn cần failure signature có detector, alert/owner, runbook và bằng chứng detector nhận được trạng thái FAIL theo đúng lỗi cũ trong phạm vi an toàn. Nếu chưa kiểm tra được fault condition, trạng thái là `configured, not validated`.

### Bài 2 — Runbook khác dashboard ở đâu?

**Đáp án:** Dashboard trình bày signals; runbook hướng dẫn người trực chọn filters/đọc results, phân loại lỗi theo tầng, thu chứng cứ, xác định stop conditions, escalation, authority và hậu kiểm. Link “mở dashboard” không đủ nếu không có expected output và phản ứng theo từng nhánh.

### Bài 3 — Secret mới đã có certificate NotAfter xa trong tương lai, vậy monitor expiry nên PASS mọi edge?

**Đáp án:** Không. Secret là desired-state; Ingress proxy có thể chưa reload và vẫn trình public cert cũ. Cần active new TLS handshake có SNI/hostname verification đến những endpoint thực và metadata per-instance; expiry inventory bổ sung, không thay thế.

### Bài 4 — Tại sao `curl -k` không phù hợp làm acceptance test cho chứng thư?

**Đáp án:** `-k` bỏ kiểm tra peer certificate/trust/hostname và có thể báo HTTP 200 khi user thật thất bại TLS. Hậu kiểm phải giữ đúng SNI, truststore/certificate validation, CA chain và mTLS policy; negative-control test an toàn nên chứng minh hostname sai vẫn bị từ chối.

### Bài 5 — BGP neighbor Established có chứng minh dịch vụ HTTPS qua VPN dự phòng khỏe?

**Đáp án:** Không. Có thể route prefix sai/không được chọn, return path đi qua firewall không có state, backend không listen hoặc TLS fail ở edge mới. Phải dùng selected route/forwarding observations và TCP/TLS/HTTP synthetic từ cohort dự kiến, cả hai chiều nếu cần.

### Bài 6 — DNS trả A đúng nhưng app vẫn dùng IP cũ thì detector DNS sai không?

**Đáp án:** Chưa chắc. DNS lookup mới có thể đúng, nhưng Java/client HTTP pool reuse connection cũ, app DNS cache có TTL khác hoặc proxy resolve origin. Giám sát thêm actual remote IP/connection age và request outcome, không xem `dig` một mình là validation đủ.

### Bài 7 — `nc -vz host 443` PASS chứng minh điều gì?

**Đáp án:** TCP connection tới một remote IP:port đã hoàn tất theo semantics công cụ/path hiện tại. Nó không chứng minh certificate SAN/trust, mTLS, HTTP status, user authorization hay backend processing. Ngược lại, UDP không có handshake tương đương chỉ bằng gọi `connect()`.

### Bài 8 — Một prober không chạy ba phút, dashboard còn last green, nên đánh giá thế nào?

**Đáp án:** Trạng thái phải là `UNKNOWN/NO-DATA` hoặc monitoring unhealthy, không phải service PASS. Cần last-run timestamp, collector/exporter health, prober RBAC, target inventory freshness và đường gửi notification, cùng alert độc lập cho monitor failure.

### Bài 9 — Probe TLS xanh nhưng một nhóm khách hàng dùng Java còn PKIX fail?

**Đáp án:** OpenSSL/prober có thể dùng truststore khác JVM; client cũng có CA chain, intermediate cache, mTLS identity hoặc SNI khác. Tách client versions/trust cohorts, xác minh actual TLS endpoint/certificate và bổ sung kiểm tra đại diện từ Java client thật.

### Bài 10 — HTTP/2 reuse làm lỗi chứng thư khó thấy bằng synthetic như thế nào?

**Đáp án:** Nhiều requests dùng một TLS connection đã tạo trước rotation nên không có full handshake/certificate verification mới. Detector cần new TLS handshake có kiểm tra SAN/chain tại intended edges, bên cạnh application SLI trên pooled traffic.

### Bài 11 — Một probe mỗi phút có luôn thấy outage kéo dài 3 giây không?

**Đáp án:** Không. Nếu outage ngắn và nằm giữa hai lần chạy, có thể không bị phát hiện. Cần xét coverage/tần suất, event-driven route change metrics, attempt-level errors và source locations; tăng cadence phải theo load budget, không lặp vô hạn.

### Bài 12 — Với p=1% và 100 probes độc lập, xác suất ít nhất một FAIL là bao nhiêu?

**Đáp án:** `1−(1−0.01)^100 ≈ 63.4%`; vẫn khoảng `36.6%` bỏ sót. Đây chỉ là mô hình độc lập và đồng phân phối; lỗi theo burst/affinity không tuân trực tiếp giả định nên không dùng kết quả làm cam kết detection coverage.

### Bài 13 — Canary 2 request đều PASS có xác minh regression hiếm 1% đã hết không?

**Đáp án:** Không. Mẫu quá nhỏ và có thể không chạm trigger như fresh handshake, zone dự phòng hoặc tải cao. Định nghĩa minimum sample/window, probes theo cohorts, real-user SLI và trạng thái `insufficient evidence`; không ép traffic production vượt quota.

### Bài 14 — SLO error budget 0.1%, rate lỗi 2% có burn-rate bao nhiêu?

**Đáp án:** Với cùng định nghĩa error/valid request denominator, `2% / 0.1% = 20×`. Nhưng một synthetic sample count nhỏ hoặc attempt errors không tương đương logical user SLI; không công bố burn-rate SLO nếu definitions khác nhau.

### Bài 15 — Vì sao không trừ p95 client − p95 backend để suy p95 network?

**Đáp án:** Percentiles có thể đến từ các requests khác nhau và không cộng/trừ tuyến tính; client duration còn DNS/pool/proxy/retries và body transfer. Muốn tách phải ghép per-request phase timings/trace IDs với timebase và source path phù hợp.

### Bài 16 — Một GET health PASS, nhưng gRPC business RPC thất bại: cần sửa detector gì?

**Đáp án:** Contract synthetic chưa đại diện: gRPC HTTP/2 200 có thể có `grpc-status` lỗi ở trailers, hoặc service cần client mTLS/protobuf message. Thiết kế gRPC-specific probe có identity/test method được duyệt, đo RPC status/deadline và giữ lightweight check cho dependency.

### Bài 17 — Khi nào dùng FAIL, khi nào dùng UNKNOWN?

**Đáp án:** FAIL khi phép thử hợp lệ trên đúng source/target đã chạy và contract sai (TCP timeout, TLS invalid, HTTP status sai). UNKNOWN khi prober hết quyền, thiếu source namespace, lỗi scheduler hoặc không đủ evidence; không coi monitoring outage là service outage cũng không coi là PASS.

### Bài 18 — Alert nào nên link runbook và có nội dung gì?

**Đáp án:** Mỗi alert actionable phải có link runbook version ổn định, check ID, source/destination/remote IP, protocol, failure class, window/count, severity, last success, owner, escalation và safe first step. Không gửi token, private key, customer ID hoặc raw headers.

### Bài 19 — Runbook ghi “restart gateway khi TLS fail”; có nguy cơ gì?

**Đáp án:** TLS exception có thể do DNS, TCP reset, certificate, client trust hoặc upstream mTLS, trong khi restart có blast radius lớn, làm mất evidence và gây outage. Runbook phải có decision tree, điều kiện đủ, quyền phê duyệt, rollback, kiểm chứng và câu lệnh an toàn chỉ đọc trước.

### Bài 20 — Tại sao negative security tests quan trọng sau remediation?

**Đáp án:** Một thay đổi mở firewall hoặc tắt mTLS có thể làm HTTP PASS nhưng phá segmentation, authorization hoặc certificate validation. Kiểm tra trong staging/identity được duyệt rằng forbidden access vẫn DENY, invalid cert bị reject, đồng thời allowed flow PASS; không cố vượt policy production.

### Bài 21 — Có thể gọi một detector “đã kiểm chứng” chỉ vì tạo alert rule thành công không?

**Đáp án:** Không. Cần test PASS/FAIL/no-data paths và routing notification qua unit/config replay hoặc staging fault injection, với đúng failure signature và người nhận. Nếu chưa chứng minh detection under failure, ghi `configured; sensitivity unverified`.

### Bài 22 — Một probe trực tiếp tới origin PASS, trong khi app phải dùng proxy và FAIL: đánh giá thế nào?

**Đáp án:** Probe đi sai network path, có thể false green và vi phạm policy nếu bypass proxy. Phải chọn source/proxy/identity tương đương ứng dụng thật, ghi TCP remote là proxy hay origin và tách proxy CONNECT/auth khỏi origin TLS/HTTP.

### Bài 23 — Khi nào dùng synthetic check, khi nào dùng real-user SLI?

**Đáp án:** Synthetic phù hợp đường đi xác định, kiểm tra sớm và regression của failure signature; real-user SLI phản ánh tác động rộng nhưng có sampling/retry và phát hiện trễ. Kết hợp cả hai cùng app/proxy/route metrics; không dùng synthetic riêng thay đại diện khách hàng.

### Bài 24 — Những yếu tố nào làm runbook lỗi thời dù lệnh vẫn chạy được?

**Đáp án:** Endpoint/hostname/edge đã đổi, client proxy policy mới, tool version, cloud provider APIs, RBAC, topology NAT/VRF mới, owning team đổi, alert thresholds hoặc dashboard moved. Cần owner, review cadence, versioning, tabletop và link từ alert; không hardcode IP retired làm source of truth.

### Bài 25 — Tiêu chí hoàn tất việc “cập nhật runbook cùng phép kiểm tra phát hiện tái diễn” là gì?

**Đáp án:** Có evidence/root-cause confidence, exact symptom/cohort, fix và hậu kiểm theo DNS→TCP→TLS→HTTP đúng path; runbook versioned với safe commands, expected output, decision tree, stop/rollback/escalation; detector có source/target/identity/cadence/threshold/no-data/owner, đã thử PASS và failure recognition trong scope được phép, alert delivery/links hoạt động; security controls vẫn đúng và mọi coverage gaps có owner/action item. Nếu chưa đủ, mô tả phần thiếu thay vì ghi hoàn tất vô điều kiện.

## 58. Mẫu biên bản cập nhật runbook, kiểm chứng detector và checklist

### 58.1. Biên bản từ incident tới action item

```text
Incident:
  INC-EXAMPLE-2026-12-08, API intermittent TLS failures after rotation
Affected service:
  checkout -> api.example.invalid:443 HTTPS
  Network path: synthetic zone-west -> approved egress -> edge-B
  Other paths: edge-A, zone-east, IPv4/IPv6 as applicable

Original failure:
  New TLS handshake to edge-B fails hostname/cert validation
  Existing pooled TLS connections sometimes remain healthy
  Distinguish from TCP connect timeout and upstream HTTP 503
  Root-cause confidence: confirmed by peer leaf/SNI/log and request mapping

Fix and authority:
  PKI owner: approved certificate mapping/chain
  Platform owner: approved Ingress reload and config propagation
  Change ID: CHG-EXAMPLE
  Risk: in-flight TLS/HTTP2 connections, mTLS client trust, region failover
  Rollback: authorized by owner; precondition and dependency documented

Before-fix evidence:
  event_time_utc; probe source; actual edge; SNI and leaf fingerprint
  TCP connect result, TLS verification error, HTTP not reached
  App/client attempt IDs and correlation with routed edge
  Clock offset, DNS/cache, telemetry sampling/retention limitations

After-fix immediate verification:
  edge-A: approved leaf, chain/hostname trusted, fresh TLS PASS
  edge-B: approved leaf, chain/hostname trusted, fresh TLS PASS
  approved proxy path: CONNECT/auth then origin TLS/HTTP PASS
  application synthetic: expected HTTP status and response contract
  backend readiness / correct revision and request logs PASS
  backup route: inspected without forcing production failover
  forbidden access and invalid-cert controls remain DENY in staging

Runbook update:
  ID: NET-RUN-009
  Version: v1.2
  Owner: platform-oncall
  Reviewers: PKI, Network, Security, Application
  Last reviewed: YYYY-MM-DD
  Link: owned documentation path, not an expiring attachment
  Change history: new per-edge TLS branch and no-data classification
  Required access: read-only dashboards + approved synthetic identity
  Stop/escalation/rollback conditions explicitly recorded

Recurring detector:
  Check ID: network-api-tls-edge-b
  Owner: platform-oncall
  Source: approved synthetic prober zone-west
  Destination: edge-B via approved egress, SNI api.example.invalid
  Cadence: 60 seconds, bounded timeout and request rate
  Contract: peer cert chain+hostname trusted; separate HTTP contract
  Alert: illustrative 3 FAIL in 5 checks; security errors may alert sooner
  No-data: if expected results missing beyond 3 minutes, notify monitor owner
  Maintenance: time-bounded/approved silences with owner and expiry
  Data: timestamp, outcome, protocol, endpoint cohort and failure_class
  Secret policy: no private key/token/body in monitor metrics/logs

Detector validation:
  Test 1 normal state -> PASS on both intended edges
  Test 2 staging expired/mismatched cert -> FAIL, alert route correct
  Test 3 monitoring job disabled in staging -> UNKNOWN/no-data alert
  Test 4 wrong HTTP status/body contract -> FAIL
  Test 5 invalid mTLS identity (staging) -> rejected per policy
  Test 6 post-change app SLI -> trend returns within agreed threshold
  Tests carried out only under approved staging/change authority

Unverified and limitations:
  Edge choice via global anycast may be incomplete from one prober
  Real-user truststores and long-lived sessions differ from synthetic
  Rare failures may be missed by one-minute probes
  Traffic outside approved probes not used as fault injection

Acceptance / owner signoff:
  Incident user impact mitigated: YES / NO / UNKNOWN
  Fix validated on original cohort: YES / NO / UNKNOWN
  Runbook reviewed and accessible: YES / NO / UNKNOWN
  Detector configured: YES / NO / UNKNOWN
  Detector recognition tested: YES / NO / UNKNOWN
  No-data and notification delivery tested: YES / NO / UNKNOWN
  Security negative controls still enforced: YES / NO / UNKNOWN
  Residual risks and follow-up owners: ticket / owner / due date
```

**Quan trọng:** Đây là mẫu giả định. Không điền “detector validation PASS” chỉ vì một alert rule tồn tại; không tự suy edge-B đã được kiểm tra nếu probe đi qua anycast/LB tới edge khác. Trạng thái `UNKNOWN` là thông tin vận hành hợp lệ và phải được lưu cùng phần thiếu bằng chứng.

### 58.2. Checklist dành cho người vừa xử lý sự cố

- [ ] Đã ghi symptom và error class thực, gồm request/attempt ID nếu có.
- [ ] Đã xác định affected source/destination, namespace, IP family, proxy, zone và đường đi.
- [ ] Có baseline trước fix, hoặc ghi rõ không có số liệu lịch sử.
- [ ] Root cause được phân biệt với temporal correlation và giả thuyết.
- [ ] Biện pháp khắc phục có owner/change ID và scope được duyệt.
- [ ] Đã xác minh desired state **và** effective state trên endpoints thực.
- [ ] Đã kiểm chứng flow từng lỗi từ source/network cohort đã từng thất bại.
- [ ] DNS/cache được phân biệt với actual remote IP và connection pooling.
- [ ] Route lookup/forward/return, NAT/VRF/BGP khi liên quan đã được xem.
- [ ] TCP SYN/SYN-ACK/RST/timeout được tách với TLS handshake errors.
- [ ] TLS certificate hostname/SAN, chain, truststore, expiry và SNI không bị bỏ xác minh.
- [ ] mTLS client identity/trust được giữ và negative control không suy giảm.
- [ ] HTTP/gRPC kiểm tra đúng status, body/contract/trailers và backend identity.
- [ ] Probe có timeout, nguồn, protocol, request rate, owner và lỗi rõ ràng.
- [ ] HTTP/2 connection reuse hoặc TLS session resumption không che phép thử fresh handshake.
- [ ] HTTP/3/QUIC có kiểm tra riêng nếu là phạm vi requirement.
- [ ] Test vẫn dùng approved proxy/egress path, không bypass policy để PASS.
- [ ] Lỗi hiếm có coverage theo tần suất/cohort; giới hạn detection probability đã được nêu.
- [ ] Security regression test trong lab/staging cho forbidden flows vẫn DENY.
- [ ] Hậu kiểm sau fix có ít nhất một window đủ mẫu, không chỉ một HTTP 200.
- [ ] App user-visible SLI và attempts/transport SLI có denominator rõ.
- [ ] Synthetic healthy và real-user error trends được đối chiếu, không dùng một bên thay bên kia.
- [ ] Đã xác định các failure modes detector **không** quan sát được.
- [ ] Có alert riêng cho no-data/probe unhealthy, không coi thiếu dữ liệu là PASS.
- [ ] Đã ghi severity, threshold, suppression/maintenance có thời hạn và escalation.
- [ ] Dashboard/alert liên kết tới đúng runbook version, source of truth ổn định.
- [ ] Runbook có trigger, environment, prerequisites, safe commands và expected outputs.
- [ ] Runbook có decision tree DNS→route→TCP→TLS→HTTP, không đề nghị restart tùy tiện.
- [ ] Những bước thay đổi cấu hình được đánh dấu rõ, có owner, rollback và stop conditions.
- [ ] Không in token, private key, session ticket, user data hoặc secret YAML trong tài liệu.
- [ ] Lệnh trong runbook được kiểm tra version/syntax và quyền truy cập trong môi trường được phép.
- [ ] On-call mới có thể đọc evidence và làm triage bằng quyền read-only sẵn có.
- [ ] Detector có owner và lịch review; target inventory cập nhật theo kiến trúc.
- [ ] Đã thử alert notification path/no-data trong staging hoặc qua kiểm thử an toàn được duyệt.
- [ ] Có bằng chứng detector FAIL khi failure signature được tái hiện **trong scope an toàn**.
- [ ] Những bằng chứng còn thiếu/coverage gaps có ticket, owner và acceptance date.
- [ ] Có tiêu chí đóng action item và lịch đánh giá lại sau release/PKI/routing changes.

### 58.3. Checklist dành cho người trực khi alert tái diễn

1. **Xác nhận alert có dữ liệu mới:** timestamps, số mẫu, source/target, check version, maintenance/no-data.
2. **Chốt scope:** cùng service/zone/edge/revision/path như incident cũ hay khác?
3. **Chạy phân tầng an toàn:** DNS/route/TCP/TLS/HTTP, kiểm tra mTLS/proxy nếu có.
4. **Ghép bằng chứng:** 5-tuple/remote IP, request ID, handshake/certificate, backend revision và log/capture window.
5. **Bác bỏ nguyên nhân cũ nếu dữ liệu không khớp:** chẳng hạn TCP SYN không tới thì không tuyên bố CA bị lỗi.
6. **Xác định người chịu trách nhiệm:** Network, PKI, Platform, App hoặc Monitoring.
7. **Không tự gây biến đổi:** không restart, flush cache, tắt TLS verify hay thay route để “check” nếu chưa được cấp quyền.
8. **Nếu hành động được duyệt:** lưu before evidence, thực hiện change, kiểm tra rollback conditions và kết quả end-to-end.
9. **Hậu kiểm:** lặp đúng original failing path, đảm bảo negative security controls và user SLI.
10. **Cập nhật runbook:** thêm failure signature mới/giới hạn đo, phản hồi owner để tránh lần tới lại điều tra từ đầu.

### 58.4. Ví dụ phát biểu đóng action item đúng mức độ

> “Runbook NET-RUN-009 đã cập nhật với nhánh phân biệt TCP, TLS certificate verification và HTTP upstream errors, có owner và điều kiện escalation/rollback. Synthetic TLS từ zone-west tới hai intended edges được triển khai, giữ SNI/hostname validation, tách kết quả no-data và alert theo cửa sổ. Trong staging, detector đã báo FAIL với chứng thư SAN sai và báo PASS khi endpoint hợp lệ; notification route được xác nhận. Hậu kiểm production của cohort từng lỗi cho kết quả ổn định qua số window đã thỏa thuận, không có bypass security. Vẫn còn giới hạn về một nhóm clients dùng truststore khác và traffic qua anycast PoP chưa có prober; các giới hạn này đã được giao owner với ticket theo dõi.”

Đây là cách ghi **đã làm gì, đã kiểm chứng gì, chưa bao phủ gì**, không hứa một alert có thể phát hiện mọi outage hoặc mọi người sẽ không bao giờ gặp sự cố nữa.

### 58.5. Năm câu hỏi chốt kiến thức

1. Lỗi cũ xuất hiện ở **bước DNS, IP/route, TCP, TLS hay HTTP** và trong cohort nào?
2. Sau remediation, người vận hành đã **đo đúng ranh giới từng lỗi** hay chỉ thấy dashboard tổng hợp xanh?
3. Phép kiểm tra định kỳ có source/target/trust/tần suất/threshold đúng để **thấy cùng failure signature** không?
4. Khi detector FAIL hoặc UNKNOWN, người trực có **runbook an toàn và quyền phù hợp** để kiểm chứng và chuyển owner không?
5. Khi hệ thống PASS, **security controls, rollback conditions và coverage limits** có được ghi nhận và xác minh không?

**Kết luận:** Khắc phục một lỗi mạng không kết thúc ở lệnh đổi cấu hình hay một lần HTTP 200. Một cách làm có thể tái sử dụng cần chuyển nguyên nhân và bằng chứng của incident thành runbook chỉ rõ điều kiện, nguồn đo, lệnh an toàn, phân nhánh DNS–IP–routing–TCP–TLS–HTTP, chủ sở hữu và rollback. Đồng thời, phải triển khai hoặc cải tiến phép kiểm tra định kỳ đủ đặc hiệu để phát hiện **lỗi ấy tái diễn**, biết phân biệt FAIL với UNKNOWN/no-data, tránh false green do cache, proxy, session reuse hoặc sampling, và luôn giữ kiểm tra bảo mật. Khi runbook và detector được diễn tập, đo coverage, bảo trì phiên bản và gắn với người trực thực sự, mỗi incident sẽ để lại khả năng ứng phó tốt hơn thay vì chỉ là một ghi chú “đã sửa”. Đó là cách duy trì khả năng khắc phục và phát hiện tái diễn dựa trên bằng chứng của module `NETWORK_TROUBLESHOOTING`.
