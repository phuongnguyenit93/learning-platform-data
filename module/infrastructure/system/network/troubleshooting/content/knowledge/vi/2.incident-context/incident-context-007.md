# Đối chiếu thay đổi triển khai, cấu hình, chứng thư và hạ tầng gần thời điểm lỗi

Trong vận hành mạng, câu hỏi “**có gì vừa thay đổi?**” thường giúp thu hẹp một sự cố nhanh hơn việc kiểm tra lại toàn bộ hệ thống. Tuy nhiên, một thay đổi diễn ra ngay trước lúc dịch vụ lỗi **chưa đủ để kết luận đó là nguyên nhân**. Có thể một bản triển khai mới làm lệch cấu hình DNS, nhưng cũng có thể một chứng thư cũ hết hạn đúng lúc triển khai, hoặc chỉ một nhóm người dùng đang đi qua tuyến mạng có vấn đề từ trước.

Bài thuộc chương **Bối cảnh sự cố** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là xây dựng quy trình chẩn đoán dựa trên triệu chứng và phạm vi ảnh hưởng, kết hợp kiểm tra **DNS, IP, routing, TCP, TLS, HTTP** với dữ liệu triển khai, thay đổi cấu hình, chứng thư và hạ tầng. Người học dùng log, phép đo, packet capture và so sánh đối chứng để **kiểm chứng giả thuyết**, không thay đổi cấu hình theo phỏng đoán.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Lập **dòng thời gian sự cố** (incident timeline) phân biệt thời điểm thay đổi được ghi nhận, thời điểm thay đổi thực sự có hiệu lực, lần lỗi đầu tiên được quan sát và thời điểm phát cảnh báo.
2. Thu thập bằng chứng thay đổi trên các lớp: phiên bản ứng dụng, cấu hình DNS/proxy/firewall/routing, vòng đời chứng thư TLS, node/network/cloud infrastructure.
3. Dùng **cùng phép đo** trên nhóm bị lỗi và nhóm đối chứng để nhận biết thay đổi có ảnh hưởng đến đường truy cập thực tế hay không.
4. Phân biệt **tương quan thời gian** với **quan hệ nhân quả**; đưa ra kết luận có điều kiện, đánh giá độ tin cậy và xác định phép thử tiếp theo.
5. Xây dựng cách xác minh an toàn sau khi rollback/sửa lỗi và ghi lại kết quả để phục vụ xử lý sự cố tiếp theo.

## 2. Tư duy cốt lõi: sự kiện thay đổi khác với nguyên nhân gây lỗi

Một sự cố mạng thường xuất hiện ở giao điểm của **thời gian**, **đối tượng bị ảnh hưởng** và **đường đi kỹ thuật**. Hãy xác định đầy đủ cả ba trước khi kết luận.

| Câu hỏi | Dữ kiện cần thu thập | Vì sao cần thiết? |
|---|---|---|
| **Khi nào?** | First-failure time, thời gian deploy, cấu hình có hiệu lực, chứng thư hết hạn, thời gian alarm | Xác định thứ tự và độ trễ giữa thay đổi và lỗi |
| **Ai/cái gì bị lỗi?** | Người dùng, VLAN, region, ISP, app version, thiết bị, hostname, IP, pod/node, tỷ lệ lỗi | Xác định mẫu ảnh hưởng; tránh kết luận từ một máy |
| **Lỗi ở chặng nào?** | DNS lookup, route, SYN/SYN-ACK, TLS handshake, HTTP status, proxy/upstream log | Kiểm tra thay đổi có liên quan **đúng chặng** gây lỗi hay không |
| **Đâu là đối chứng?** | Phiên bản cũ, node chưa đổi, zone khác, mạng khác, IPv4/IPv6, thời điểm trước thay đổi | Loại trừ nguyên nhân trùng thời điểm |
| **Đã kiểm chứng gì?** | Trace/request ID, log tương ứng, packet capture, config diff, phép thử tái hiện, kết quả sau khắc phục | Tăng độ tin cậy và tạo khả năng kiểm toán |

Ví dụ: HTTP `502` tăng từ 09:05, bản phát hành được ghi nhận lúc 09:00. Điều này tạo một **giả thuyết hợp lý** nhưng chưa khẳng định code mới sai. Bản phát hành có thể thay đổi endpoint upstream, trong khi thực tế DNS của upstream không phân giải được; hoặc lỗi nằm ở kết nối TLS giữa gateway với backend. Cần nhìn vào bản cấu hình và log **của chặng proxy → backend**, không chỉ nhìn thời gian deploy.

### 2.1. Phân biệt bốn mốc thời gian

- **Thay đổi được yêu cầu/ghi trong hệ thống:** PR merge, change ticket được phê duyệt, chứng thư được phát hành.
- **Thay đổi được áp dụng:** deploy hoàn thành, firewall rule đã kích hoạt, route được quảng bá, load balancer reload, pod mới nhận traffic.
- **Lỗi bắt đầu xảy ra:** lần đầu có metric/log/request thất bại đáng tin cậy; phải xem sự chậm trễ do sampling, gom log và người dùng truy cập thưa.
- **Lỗi được phát hiện:** monitor phát cảnh báo hoặc user lập ticket. Mốc này có thể **muộn đáng kể** so với lỗi thật.

Nhiều hệ thống có độ trễ: DNS cache hết TTL rồi mới thấy IP mới; canary chỉ nhận một phần traffic; thiết bị mạng áp rule theo đợt; chứng thư có hiệu lực tại thời điểm `notBefore` và hết hạn tại `notAfter`; pod cũ tiếp tục phục vụ trong khi pod mới đã được deploy. “Deploy lúc 09:00” không đảm bảo **toàn bộ request** chuyển sang phiên bản mới đúng 09:00.

### 2.2. Chuẩn hóa thời gian để tránh so sai

Ghi timestamp với **múi giờ/UTC offset**, nguồn và độ chính xác. Ví dụ `2026-12-08T09:15:12+07:00` tương đương `2026-12-08T02:15:12Z`. Đồng bộ đồng hồ NTP; nếu hệ thống có lệch clock, ghi rõ offset khi so log. Tránh xếp log theo chuỗi giờ địa phương nếu các máy ở nhiều timezone.

Tối thiểu cần phân biệt:
- `event_time`: hành động xảy ra tại hệ thống nguồn;
- `ingestion_time`: collector/SIEM nhận bản ghi;
- `reported_time`: hệ thống dashboard hoặc ticket hiển thị.

Nếu một log bị buffer rồi gửi muộn, `ingestion_time` có thể gây hiểu nhầm rằng lỗi xuất hiện sau một deployment khác.

## 3. Quy trình đối chiếu có bằng chứng

```text
1. Chốt triệu chứng và phạm vi (ai, ở đâu, đường truy cập nào?)
                       |
                       v
2. Lập timeline và xác định first failure khả tín
                       |
                       v
3. Liệt kê các thay đổi gần t0, có chủ sở hữu và thời gian hiệu lực
                       |
                       v
4. Ánh xạ thay đổi tới chặng DNS/IP/route/TCP/TLS/HTTP
                       |
                       v
5. Thử cùng một cách ở nhóm lỗi và nhóm hoạt động
                       |
                       v
6. Đối chiếu log, metric, packet capture và config/version thực tế
                       |
                       v
7. Xác nhận / bác bỏ giả thuyết; chọn can thiệp có kiểm soát
                       |
                       v
8. Đo lại, so sánh, lưu bằng chứng và cập nhật timeline
```

**Bước 1 — Cố định phép đo.** Viết ra đúng hostname, URL/path, protocol, port, IP nguồn, DNS resolver, VPN/proxy, IPv4/IPv6, thời điểm, mã lỗi và độ trễ. “Không truy cập được” cần được chuyển thành `NXDOMAIN`, TCP timeout, TLS verify failure, `HTTP 503`... để tránh đo sai đối tượng.

**Bước 2 — Tìm mốc lỗi sớm nhất có thể.** Dùng log server, error rate, synthetic probe, APM, access log và lịch sử người dùng. Nếu chỉ có alarm lúc 09:15 với chu kỳ 5 phút, đừng khẳng định lỗi bắt đầu chính xác 09:15; ghi khoảng tin cậy, ví dụ “khoảng 09:08–09:13”.

**Bước 3 — Gom thay đổi từ các hệ thống có thẩm quyền.** Sử dụng lịch deploy, CI/CD, Git commit/tag, version đang chạy, changelog, CMDB/config audit, hoạt động của firewall/router, DNS zone history, chứng thư, cloud/network audit, trạng thái node, maintenance event. Chỉ xem Git commit **không xác nhận** commit đã được deploy.

**Bước 4 — Lập giả thuyết có thể bị bác bỏ.** Ví dụ: “Chỉ node `edge-b` đang phục vụ chứng thư cũ nên người dùng được cân bằng tải tới node này nhận lỗi TLS”. Phép thử phân biệt: kiểm tra leaf certificate và log đến **từng node** với cùng hostname/SNI; nếu cả hai node dùng cùng cert hợp lệ thì giả thuyết này yếu đi.

**Bước 5 — So sánh có đối chứng.** Giữ nguyên URL, cổng, SNI, user role, thời điểm gần nhau; chỉ thay **một biến có chủ đích** như IP của load balancer, DNS resolver, zone, VLAN hoặc app version. Ghi cụ thể biến được thay đổi và biến vẫn chưa kiểm soát được, ví dụ đường proxy.

**Bước 6 — Kết luận theo mức chắc chắn.** Phân biệt “nghi vấn”, “bằng chứng ủng hộ mạnh” và “đã tái hiện/xác nhận qua can thiệp”. Khi dữ liệu chưa cho biết gói bị rơi tại hop nào, không viết “firewall chặn” chỉ vì thấy SYN retransmission.

## 4. Nhóm thay đổi thường tạo triệu chứng gì?

Đối chiếu sự thay đổi với dấu hiệu ở **đúng giao thức** sẽ giúp ưu tiên giả thuyết.

| Nhóm thay đổi | Ví dụ | Triệu chứng có thể gặp | Chứng cứ cần đối chiếu |
|---|---|---|---|
| **Triển khai ứng dụng** | Release, canary, đổi container image, schema, config startup, service port | HTTP `5xx`, health check fail, tăng latency, 502/504 từ proxy, chỉ phiên bản mới lỗi | Image digest/commit thực tế, pod revision, readiness, request trace, lỗi theo phiên bản |
| **Cấu hình dịch vụ/proxy** | Upstream URL, backend pool, listener, timeout, mTLS, header, rewrite | `502/503/504`, redirect loop, handshake thất bại ở chặng proxy → backend | Config diff, bản đang chạy, proxy access/error log, backend log |
| **DNS** | `A/AAAA/CNAME`, TTL, private zone, split DNS, resolver | Một số máy nhận IP cũ/khác, NXDOMAIN, chỉ mạng VPN lỗi | DNS answer kèm resolver, TTL, zone change audit, cache và IP ứng dụng thực dùng |
| **Routing/NAT/ACL** | Route, BGP, firewall policy, security group, VPN, SNAT | TCP timeout/ICMP unreachable, chỉ subnet/region/chiều kết nối nhất định lỗi | IP nguồn/đích, route hai chiều, rule hit/deny, NAT translation, capture hai đầu |
| **TLS/chứng thư** | Gia hạn, thay chain, CA, SNI mapping, key, thay trust store | Lỗi hostname mismatch, expired, unknown CA, TLS alert; chỉ một node/client lỗi | Cert serial/fingerprint, SAN, notBefore/notAfter, chain, mTLS policy, thời điểm reload |
| **Hạ tầng** | Node restart, thay NIC/switch, LB pool, DNS appliance, storage, AZ failover | Mất kết nối từng đợt, packet loss, 503, giảm capacity, tăng độ trễ | Event hạ tầng, health probes, interface errors, CPU/memory, load, LB target state |
| **Client/endpoint** | VPN client, OS trust store, proxy/PAC, DNS config, IPv6 policy | Chỉ một hệ điều hành/nhóm thiết bị lỗi | Client version, proxy settings, resolved IP, route, trust store, ứng dụng thực dùng |

**Cảnh báo về phân lớp:** HTTP `504` báo rằng một gateway hết thời gian chờ upstream; nguyên nhân ở chặng upstream có thể là TCP, TLS, DNS, tải cao hoặc ứng dụng xử lý chậm. Gán mã HTTP trực tiếp cho “lỗi ứng dụng” rồi bỏ kiểm tra những lớp dưới sẽ bỏ sót nguyên nhân.

## 5. Tìm thay đổi triển khai đúng cách

Một incident có thể bắt đầu ngay sau release nhưng nguyên nhân không chỉ là “code mới”. Deployment thường đồng thời thay **image, biến môi trường, secret mount, liveness/readiness, DNS service discovery, service port, TLS/mTLS, cấu hình proxy**.

### 5.1. Phân biệt “đã phát hành” và “đang phục vụ”

Hỏi:
1. **Artifact nào** thực sự chạy trên từng pod/VM? Chụp image digest/version, không chỉ tên tag `latest`.
2. **Tỷ lệ traffic** qua từng phiên bản là bao nhiêu? Canary, rolling update, blue/green có thể khiến chỉ 10% người dùng lỗi.
3. Readiness/health-check phản ánh **khả năng thực sự phục vụ request** hay chỉ chứng minh process đang sống?
4. Deploy có gây thay đổi ở **chặng mạng** (service target, port, proxy upstream, DNS endpoint, certificate mount) không?
5. Tất cả node nhận cấu hình mới chưa? Có node không restart/reload thành công không?

Ví dụ lệnh **chỉ đọc** trên Kubernetes (tên namespace/resource là minh họa; cần đủ quyền truy cập):

```bash
kubectl rollout history deployment/api -n production
kubectl get deployment api -n production -o wide
kubectl get pods -n production -l app=api -o wide
kubectl get events -n production --sort-by=.lastTimestamp
kubectl describe deployment api -n production
```

`kubectl rollout history` mô tả lịch sử revision rollout mà cluster còn giữ, **không thay thế** audit log chi tiết hay xác nhận từng request đã đi qua revision nào. Event Kubernetes có thời hạn lưu, có thể thiếu khi sự cố đã qua.

Với Git, để khoanh vùng commit liên quan:

```bash
git log --since="2026-12-08 01:30:00 +0000" \
        --until="2026-12-08 03:00:00 +0000" --oneline --decorate
git diff --stat <commit-cu> <commit-moi>
```

**Điểm cần nhớ:** timestamp commit/merge không đồng nhất với thời điểm deploy. Nguồn đáng tin cậy cho “có hiệu lực” thường là CI/CD job đã hoàn tất **kết hợp** trạng thái image/config trên node và log nhận traffic.

### 5.2. Tìm bằng chứng đúng theo lỗi

Giả sử sau deploy, proxy trả `502`. Thay vì lập tức rollback, hãy kiểm tra access log của proxy để lấy `upstream_addr`/`upstream_status`/request ID; tiếp tục kiểm tra backend log theo ID, cổng listener và TLS trên kênh proxy → backend. Nếu version cũ hoạt động, version mới lỗi **trong cùng điều kiện**, bằng chứng mạnh hơn nhiều so với chỉ nhìn đồng hồ.

Một lần rollback khôi phục dịch vụ có thể **ủng hộ** giả thuyết regression, nhưng vẫn cần xem yếu tố kèm theo: rollback cũng có thể restart process, làm mới connection pool, xóa cache hoặc khiến traffic chuyển sang node khác.

## 6. Tìm thay đổi cấu hình, DNS, routing và chính sách mạng

### 6.1. So sánh bản **đang chạy** với bản chuẩn

Đối với nginx, Envoy, HAProxy, firewall hay router, file được lưu trên đĩa chưa chắc phản ánh runtime nếu reload không thành công hoặc có cấu hình được generate động. Cần ghi rõ **config version**, thời điểm apply và kết quả kiểm tra/reload.

Nếu đã có hai snapshot hợp lệ, phép so sánh có thể là:

```bash
diff -u /tmp/config-before.conf /tmp/config-after.conf
sha256sum /tmp/config-before.conf /tmp/config-after.conf
```

Đây là ví dụ so sánh **bản sao được quản lý**, không khuyến khích tự tạo snapshot nhạy cảm hay hiển thị secret trong ticket. Hash chỉ giúp nhận biết hai file khác nhau; nó không giải thích khác biệt gây lỗi nào. Khi log cấu hình chứa credentials, phải loại/che thông tin nhạy cảm trước khi chia sẻ.

Các trường cần để ý: listen address/port, upstream address/port, timeout, TLS client CA, `Host`/SNI, proxy header, IP allowlist, DNS resolver, source NAT, thứ tự và độ ưu tiên rule, route specificity, IPv4/IPv6.

### 6.2. DNS có thể thay đổi “chậm”

Một record đổi lúc 09:00 không có nghĩa mọi client thấy IP mới lúc 09:00. Cache khác nhau và TTL khiến phân phối kết quả không đồng thời. Thu thập answer **từ resolver cụ thể** và so sánh với IP thực tế ứng dụng kết nối.

```bash
# Xem answer/TTL mà resolver đang dùng cung cấp
dig app.internal.test A +noall +answer
dig app.internal.test AAAA +noall +answer

# So sánh với DNS resolver nội bộ đã biết
dig @10.10.0.53 app.internal.test A +noall +answer

# Thử HTTPS tại một IP cụ thể nhưng giữ tên host cho SNI/Host
curl -v --connect-timeout 5 \
  --resolve app.internal.test:443:10.20.8.15 \
  https://app.internal.test/health
```

`dig` không nhất thiết dùng cùng cache, file hosts, DNS-over-HTTPS hay resolver với ứng dụng. `curl --resolve` giữ hostname trong URL và ép IP cho kết nối tương ứng; nếu đang dùng proxy, phải kiểm tra đường đi proxy trước khi diễn giải kết quả. Không truy cập trực tiếp IP/chặng mạng nếu chưa có quyền kiểm thử.

### 6.3. Route có thể đúng một chiều và sai chiều kia

**Linux** (đọc cấu hình địa phương):

```bash
ip -br addr
ip route
ip route get 10.20.8.15
ip -6 route
```

**Windows PowerShell:**

```powershell
Get-NetIPConfiguration
Get-NetRoute
Test-NetConnection -ComputerName app.internal.test -Port 443 -InformationLevel Detailed
```

So sánh đường đi từ mạng lỗi và mạng tốt, IP nguồn thực, subnet, VPN, NAT, policy route và firewall rule hit counter. Khi TCP SYN đi mà không thấy SYN-ACK ở client, giả thuyết gồm mất chiều đi, đích không phản hồi hoặc mất chiều về; cần log/capture phía firewall và đích để phân biệt. `traceroute` có dấu `*` không tự chứng minh router đó đang chặn traffic ứng dụng.

Ví dụ một rule mới chỉ áp cho `10.10.20.0/24` có thể tạo mẫu “VLAN 20 lỗi, VLAN 30 bình thường”. Khi đó **phạm vi ảnh hưởng** là bằng chứng hỗ trợ hơn là một dòng deploy có timestamp gần đó.

## 7. Đối chiếu thay đổi chứng thư và TLS

Chứng thư là nguồn sự cố dễ bị bỏ qua vì kết nối IP/TCP có thể vẫn hoàn toàn bình thường. Các loại thay đổi thường gặp:

- Chứng thư leaf hết hạn (`notAfter`) hoặc chưa có hiệu lực (`notBefore`), đồng hồ client/server lệch.
- Renew đúng nhưng một số node proxy/LB chưa reload, vẫn trả chứng thư cũ.
- Chứng thư mới thiếu `subjectAltName` cho hostname người dùng truy cập; mapping SNI trả sai certificate.
- Thay intermediate chain hoặc CA không được client tin cậy; trust store khác nhau theo OS/container.
- Backend yêu cầu **mTLS**, đổi client certificate/CA policy gây lỗi giữa gateway và upstream, dù TLS phía người dùng vẫn thành công.
- Thay bản TLS tối thiểu/cipher suite khiến một nhóm client cũ không thương lượng được.

Quan sát chứng thư được trình bày tại một endpoint, ví dụ trên Linux/macOS có OpenSSL:

```bash
echo | openssl s_client \
  -connect app.internal.test:443 \
  -servername app.internal.test \
  -showcerts 2>/dev/null | \
  openssl x509 -noout -subject -issuer -serial -dates -fingerprint -sha256

# Kiểm thử hành vi HTTPS và lỗi xác thực thực tế từ máy khách
curl -v --connect-timeout 5 https://app.internal.test/health
```

Lệnh OpenSSL đầu tiên lấy thông tin từ **leaf certificate được trình bày trong một lần kết nối**; nó **không thay thế** việc xác thực đủ chuỗi tin cậy. Kiểm tra cả SAN, chain, client trust store, SNI và cấu hình mTLS khi có nghi vấn. Kiểm tra **đúng cổng** và **đúng tên**; gọi thẳng `https://IP/` mà không giữ SNI/hostname có thể dẫn tới chứng thư mặc định.

Với nhiều node, ghi **fingerprint/serial + hostname/SNI + IP node + thời điểm**. Nếu phát hiện hai node đưa ra chứng thư khác nhau, kiểm tra điều đó có chủ đích hay là rollout chưa đồng bộ. Sự kiện “certificate renewed” trong hệ thống cấp phát **không chứng minh** chứng thư mới đã được tất cả TLS terminator sử dụng.

Để kiểm thử IP cụ thể nhưng giữ hostname:

```bash
curl -v --connect-timeout 5 \
  --resolve app.internal.test:443:10.20.8.11 \
  https://app.internal.test/health
```

Dùng `-k`/`--insecure` chỉ khi cần **so sánh để khoanh vùng** trong môi trường được phép: nó bỏ qua xác minh chứng thư và **không được coi là cách sửa hoặc bằng chứng kết nối an toàn**.

## 8. Đối chiếu thay đổi hạ tầng và trạng thái thực

Các thay đổi hạ tầng có thể đến từ con người hoặc hệ thống tự động: node bị evict/restart, auto scaling, LB bỏ target khỏi pool, chuyển AZ, reboot firewall, mất phiên BGP/VPN, thay uplink, nâng firmware hoặc thay bảng định tuyến.

Một số tín hiệu đáng đo:

| Thành phần | Thay đổi cần đối chiếu | Tín hiệu quan sát |
|---|---|---|
| **Load balancer** | Pool membership, health check, listener, TLS termination, thuật toán phân phối | Target healthy/unhealthy, `502/503/504` theo target, lưu lượng lệch |
| **Host/container** | Restart, evict, resource limit, DNS config, interface/port bind | Restart count, OOM, connection refused, error rate theo node |
| **Firewall/NAT** | Policy/zone, session table, SNAT pool, IPS | Deny/hit counter, NAT mapping, timeout, connection reset |
| **Router/VPN** | Route/prefix, adjacency, split tunneling, tunnel flap | Reachability chỉ một chiều/nhóm mạng, route diff, session reset |
| **Switch/NIC/Wi-Fi** | Port flap, lỗi vật lý, duplex/MTU, roaming | Link up/down, CRC/drop, packet loss, RTT dao động |
| **DNS service** | Resolver failover, zone/split DNS, forwarding | NXDOMAIN/SERVFAIL/timeouts hoặc câu trả lời khác theo mạng |
| **Thời gian hệ thống** | NTP lỗi, timezone hay clock skew | Lỗi TLS hoặc log timeline không khớp |

Trên Linux, khi được phép xem log của host:

```bash
date -Is
timedatectl status
journalctl --since "2026-12-08 08:40:00" \
           --until "2026-12-08 09:30:00" --no-pager
```

`journalctl` diễn giải thời gian đầu vào theo timezone của hệ thống nếu không chỉ rõ. Nên chuẩn hóa thời gian và thu hẹp đến service/unit liên quan để tránh log nhiễu. Trên Windows:

```powershell
Get-Date -Format o
Get-WinEvent -FilterHashtable @{
  LogName='System'
  StartTime=(Get-Date).AddHours(-2)
} -MaxEvents 100
```

Event ở máy và timeline trên cloud dashboard có thể dùng múi giờ khác nhau; nên quy đổi về một chuẩn trước khi so thứ tự. Khi log/metric thiếu dữ liệu, báo rõ khoảng trống; đừng suy ra “không có thay đổi”.

## 9. Tổ chức điều tra: bảng timeline và bảng giả thuyết

### 9.1. Một timeline có khả năng kiểm chứng

**Tình huống mô phỏng:** ứng dụng HTTPS nội bộ `app.internal.test` chạy trên hai edge node `10.20.8.11` và `10.20.8.12`. Chứng thư cũ sẽ hết hạn lúc **09:00 +07:00**. Hệ thống gia hạn đã cấp chứng thư mới và job triển khai dự kiến cập nhật cả hai node.

| Thời điểm (+07:00) | Sự kiện | Nguồn | Ý nghĩa/độ tin cậy |
|---|---|---|---|
| 08:48 | CA cấp chứng thư mới, serial `B204` | Certificate inventory | Chứng thư được cấp, **chưa chứng minh đã triển khai** |
| 08:52 | CI/CD báo job update edge pool thành công | Deployment log | Cần xác minh node nào reload thành công |
| 08:53 | `edge-a` reload TLS listener thành công | Edge-a config/service log | Có bằng chứng một node nhận config |
| 08:54 | `edge-b` báo reload failed do đường dẫn file chứng thư sai | Edge-b error log | Bằng chứng trực tiếp rollout thiếu đồng bộ |
| 09:00 | Chứng thư cũ serial `A103` hết hạn | Trường `notAfter` | Có thể bắt đầu lỗi tại node còn cert cũ |
| 09:02 | TLS verify errors tăng ở một phần client | Client telemetry | Phù hợp tỷ lệ traffic qua edge-b |
| 09:08 | Hệ thống cảnh báo tăng lỗi TLS | Monitoring | Là **thời điểm phát hiện**, không phải first failure |
| 09:15 | Capture thử nghiệm: edge-a trả `B204`, edge-b trả `A103` | TLS probe, cùng SNI | Bằng chứng đối chứng trực tiếp |

Đây là dữ liệu **giả lập để học tập**, không đại diện hệ thống thật. Giá trị của bảng là **khớp thời điểm có hiệu lực + phạm vi ảnh hưởng + quan sát thực tế**, chứ không chỉ “có deploy 8 phút trước khi alarm”.

### 9.2. Bảng giả thuyết, phân biệt và quyết định

| Giả thuyết | Bằng chứng ủng hộ | Cách bác bỏ/đối chứng |
|---|---|---|
| Đợt deploy code API làm lỗi | HTTP `5xx` tập trung vào revision mới | Kiểm tra cùng request trên revision cũ/mới; quan sát lỗi TLS có xảy ra trước HTTP không |
| DNS trỏ tới IP sai | Client lỗi resolve ra IP khác nhóm tốt | So resolver/answer/TTL, `curl --resolve` với hostname và IP từng endpoint |
| Rule firewall mới chặn một subnet | SYN timeout chỉ nguồn trong subnet; rule deny có hit | Capture ở hai đầu, kiểm tra đường về và policy; so nguồn ngoài subnet |
| Cert rollover không đồng đều | Chỉ một edge trả cert cũ, log reload thất bại | Kiểm tra SNI/cert fingerprint từ mỗi node, thời gian `notAfter` |
| Node mất tài nguyên, upstream chậm | `504`, backend latency/CPU tăng cùng thời điểm | So node đang khỏe và lỗi, request traces, queue và saturation |

Hãy ghi kết luận dưới dạng: **“Quan sát → giả thuyết → phép thử phân biệt → kết quả → kết luận có điều kiện.”** Nếu chỉ có tương quan thời gian mà không có phép thử phân biệt, giữ trạng thái “chưa xác nhận”.

## 10. Case study hoàn chỉnh: lỗi HTTPS sau một đợt gia hạn chứng thư

Tiếp tục tình huống `edge-a` và `edge-b` ở trên. Tất cả các IP, chứng thư, số liệu và log bên dưới là **minh họa**.

**Triệu chứng:** một số người dùng nhận `certificate has expired` sau 09:00; người khác cùng mạng vẫn truy cập được. DNS trả hai IP `10.20.8.11` và `10.20.8.12`; TCP/443 tới cả hai đều kết nối được. Điều này hướng ưu tiên sang **TLS tại endpoint**, không phải kiểm tra lại mọi đường route.

**Kiểm thử đối chứng đúng hostname/SNI:**

```bash
curl -v --connect-timeout 5 \
  --resolve app.internal.test:443:10.20.8.11 \
  https://app.internal.test/health

curl -v --connect-timeout 5 \
  --resolve app.internal.test:443:10.20.8.12 \
  https://app.internal.test/health
```

Quan sát minh họa:

```text
edge-a / 10.20.8.11:
  TCP connected; TLS certificate serial B204; TLS verify OK; HTTP 200

edge-b / 10.20.8.12:
  TCP connected; TLS certificate serial A103; certificate expired; TLS verify failed
```

**Chuỗi bằng chứng:**

1. Cùng URL và cùng hostname/SNI, thay duy nhất IP đích; edge-a thành công, edge-b lỗi. Như vậy sự khác biệt nằm tại endpoint/chặng gắn với endpoint, chưa phải lỗi chung mọi client.
2. Dữ liệu TLS trên edge-b cho thấy **serial cũ và `notAfter` trước thời điểm lỗi**; nguồn lỗi khớp với thông báo certificate expired.
3. Job CI/CD báo thành công nhưng log edge-b ghi reload failed. Kết hợp **trạng thái runtime** và log, có căn cứ xác định **khâu áp dụng chứng thư lên edge-b không hoàn tất**.
4. Kiểm tra DNS, cấu hình cân bằng tải và lỗi theo node giúp giải thích vì sao chỉ một phần người dùng bị ảnh hưởng. Nếu đi qua một LB duy nhất, cần xem mapping backend/edge thực tế; kiểm thử bằng `--resolve` chỉ hợp lệ khi mỗi IP là endpoint TLS cần phân biệt.

**Xử lý có kiểm soát:** người có quyền vận hành xác minh đường dẫn và quyền đọc file chứng thư, kiểm tra chain/SAN, cập nhật đúng cert/key và reload theo quy trình triển khai. Nếu cần giảm tác động ngay, cân nhắc tạm rút edge-b khỏi pool theo quy trình đã duyệt, đánh giá capacity trước khi làm. Không thay DNS hàng loạt và không hướng dẫn người dùng tắt xác thực TLS.

**Kiểm chứng:** sau khi người vận hành sửa lỗi, lặp lại kiểm tra cả hai IP và với hostname thông thường; đối chiếu serial/fingerprint, chain, xác thực TLS, HTTP status, error rate theo node và synthetic probe từ nhóm bị ảnh hưởng. Đảm bảo endpoint vẫn đúng khi hết TTL DNS/cache hoặc trong lần cân bằng tải khác. Lưu bản ghi “trước/sau” có timestamp.

### 10.1. Điều gì chứng minh được, điều gì vẫn phải hỏi?

Trong ví dụ, các quan sát hỗ trợ rất mạnh cho kết luận: **edge-b còn dùng chứng thư cũ đã hết hạn do rollout chứng thư không hoàn tất**, dẫn tới lỗi xác thực TLS với những client trúng edge-b. Tuy nhiên, nếu chưa đối chiếu được file/path trong runtime và log reload, không nên khẳng định chính xác lý do thất bại là “quyền file sai” chỉ vì đó là một khả năng thường gặp.

**Cải tiến phòng ngừa** có thể gồm: kiểm tra certificate fingerprint sau deploy trên **từng endpoint**, monitor thời hạn theo chính endpoint đang phục vụ traffic, bắt lỗi reload trong pipeline, canary verification và cảnh báo thất bại từng node. Những cải tiến này cần được xác nhận trong postmortem sau khi đã phục hồi dịch vụ.

## 11. Dùng packet capture, metric và log để kiểm chứng quan hệ nhân quả

Khi nghi thay đổi mạng làm lỗi, nên thu thập cùng khoảng thời gian từ **ít nhất hai điểm quan sát** nếu có thể: client và server/LB, hoặc client và firewall. Một phép thử TCP, một metric không đủ để xác định nơi gói mất.

```bash
# Quan sát TCP/443 tới endpoint đang điều tra trên interface đã xác định
sudo tcpdump -ni eth0 'host 10.20.8.12 and tcp port 443'

# Kiểm tra DNS truyền thống; DoH/DoT sẽ không lộ truy vấn theo cùng cách
sudo tcpdump -ni eth0 'port 53'
```

| Bằng chứng | Được phép kết luận | Chưa đủ để kết luận |
|---|---|---|
| Client phát SYN, không thấy SYN-ACK tại client | Bắt tay chưa hoàn tất tại điểm quan sát | Gói bị **firewall cụ thể** chặn |
| Server thấy SYN và phát SYN-ACK, client không nhận | Có vấn đề đáng điều tra ở đường về/thiết bị trung gian | Router/hop nào chắc chắn gây mất |
| TCP/TLS tới edge hoạt động, HTTP `502` | Có điểm kết thúc HTTP trả lỗi | Backend “chết” hay network/proxy/TLS nội bộ đang lỗi |
| Một edge có serial cert khác edge còn lại | TLS endpoint không đồng nhất hoặc có chủ đích phục vụ cert khác | Chắc chắn sai nếu chưa xét mapping hostname/nhóm client |
| Error rate tăng sau deploy | Có tương quan thời gian | Code deploy là nguyên nhân |
| Canary mới lỗi, stable không lỗi với cùng request/network | Giả thuyết thay đổi mới được củng cố đáng kể | Chính xác một dòng code/config nào gây lỗi |

Trước khi đối chiếu, đồng bộ múi giờ, kiểm tra clock skew, cặp IP/cổng, NAT, request ID và vị trí capture. Với HTTPS, payload được mã hóa nên capture ngoài endpoint TLS thường không cho thấy mã HTTP hay chi tiết app. Tập trung vào handshake, TCP flags, TLS alert và log ở điểm kết thúc TLS có quyền truy cập.

Một phép đo lặp lại để so sánh:

```bash
curl -sS -o /dev/null \
  --connect-timeout 5 --max-time 20 \
  -w 'ip=%{remote_ip} http=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  https://app.internal.test/health
```

Các `time_*` là mốc **tích lũy từ đầu yêu cầu**, không phải độ dài từng pha độc lập. Tùy phiên bản curl, proxy và giao thức, dữ liệu có thể khác; khi kết nối thất bại trước HTTP, mã HTTP có thể là `000`. Nên đo nhiều lần, giữ cùng điều kiện và so nhóm đối chứng.

## 12. Khi nào rollback hoặc sửa cấu hình?

Trong sự cố nghiêm trọng, có thể cần khôi phục dịch vụ nhanh, nhưng hành động vẫn phải dựa trên đánh giá ảnh hưởng và bằng chứng đủ dùng. Trước khi thay đổi, ghi:

1. **Biện pháp dự kiến** và phạm vi chính xác: rollback revision, revert config, rút node khỏi LB, sửa chứng thư, khôi phục route...
2. **Giả thuyết muốn kiểm chứng**, chỉ số thành công: TLS verify OK ở cả hai node, HTTP success rate phục hồi, giảm timeout cho subnet bị ảnh hưởng...
3. **Rủi ro phụ:** rollback có tương thích dữ liệu/schema không; rút target còn đủ capacity không; thay route có tác động mạng khác không?
4. **Cửa sổ quan sát và phương án trở lại**, ai phê duyệt/thực hiện theo quy trình vận hành.
5. **Bằng chứng trước/sau** bằng cùng công cụ, cùng URL, cùng đường đi; theo dõi cả nhóm đối chứng để tránh chuyển lỗi sang nơi khác.

Một rollback làm lỗi biến mất **chưa tự chứng minh** nguyên nhân code/config cụ thể; nó có thể đồng thời restart service, chuyển traffic hoặc làm mới cache. Đối chiếu tiếp các yếu tố này trước khi viết root cause cuối cùng.

## 13. Mẫu ghi chép cho incident review

Có thể dùng một mẫu ngắn giúp người nhận ca tiếp tục điều tra:

```text
Incident ID:
Triệu chứng đo được:
First failure quan sát (timezone, độ chính xác):
Thời điểm phát hiện:
Nhóm bị ảnh hưởng / đối chứng:
URL - protocol - port - IP nguồn/đích - proxy/VPN/DNS:
Timeline thay đổi:
  - time | nguồn | hành động | thời điểm hiệu lực | độ tin cậy
Bằng chứng lớp DNS/IP/route/TCP/TLS/HTTP:
  - time | điểm đo | lệnh/probe | kết quả
Giả thuyết và phép thử phân biệt:
  H1: ... | ủng hộ: ... | bác bỏ: ... | trạng thái: ...
  H2: ... | ủng hộ: ... | bác bỏ: ... | trạng thái: ...
Thay đổi khắc phục (nếu có): người thực hiện, phạm vi, kết quả:
Kiểm chứng sau thay đổi: cùng phép đo trước/sau và đối chứng:
Chưa biết / việc tiếp theo:
Liên kết log, trace, dashboard và ticket có phân quyền:
```

Khi có request ID hoặc correlation ID, liên kết từ gateway tới upstream; với môi trường NAT, kèm mapping IP/cổng phù hợp và thời điểm. Không sao chép payload, khóa riêng tư, secret hoặc dữ liệu người dùng nhạy cảm vào tài liệu chung.

## 14. Bài tập tự kiểm tra

**Bài 1 — Dấu thời gian dễ gây nhầm.** Alarm ở 10:00, CI/CD hoàn thành 09:57, nhưng log ứng dụng đã tăng `5xx` từ 09:45 và DNS change có hiệu lực 09:40. Có kết luận ngay deploy 09:57 là nguyên nhân được không?

*Đáp án gợi ý:* Không; lỗi đã xuất hiện trước deploy. Ưu tiên so DNS answer, traffic, log và ảnh hưởng ở các resolver từ 09:40. Deploy 09:57 có thể làm nặng hoặc giảm sự cố, cần bằng chứng độc lập.

**Bài 2 — Một node lỗi sau rollout.** Node A chạy revision mới và phản hồi `200`; node B cũng khai báo revision mới nhưng trả `502`. Tình huống nào đáng kiểm tra trước?

*Đáp án gợi ý:* Chụp trạng thái runtime của B: image digest, config, target port, readiness, proxy/upstream log, network route và TLS/mTLS. Cùng “revision label” chưa chắc cùng runtime/config hay cùng chặng backend.

**Bài 3 — Quyết định sau TCP timeout.** Sau thay rule firewall, chỉ VLAN 20 không kết nối được TCP/443. Capture client có SYN lặp; bạn cần thêm gì để báo kết luận?

*Đáp án gợi ý:* Rule audit/diff có thời điểm hiệu lực, hit/deny counter đúng 5-tuple, capture trước/sau firewall hoặc server, route hai chiều và phép thử từ VLAN tốt. Không kết luận cụ thể nơi chặn chỉ từ một capture client.

**Bài 4 — Gia hạn cert đã thành công?** Certificate inventory có serial mới và CI/CD job báo xanh; 20% người dùng vẫn gặp `certificate expired`. Hãy nêu phép thử phân biệt.

*Đáp án gợi ý:* Liệt kê các TLS terminator/edge và dùng cùng hostname/SNI để kiểm tra trực tiếp fingerprint, serial, `notAfter`, chain ở từng endpoint. Đối chiếu lỗi theo endpoint, reload log và LB routing. Inventory/CI status không thay thế trạng thái đang phục vụ.

**Bài 5 — Rollback khôi phục `200`.** Sau rollback, lỗi `502` hết. Có thể ghi root cause “code mới sai” ngay không?

*Đáp án gợi ý:* Chưa. Rollback có thể đổi config, restart process hoặc thay traffic. So request trace, version/image, upstream config, sự kiện connection pool và thử tái hiện an toàn khi có môi trường phù hợp.

## 15. Checklist trước khi đóng kết luận

- [ ] Đã ghi **first-failure time**, thời điểm phát hiện và độ chính xác của từng nguồn.
- [ ] Timeline dùng một chuẩn múi giờ, đã cân nhắc lệch đồng hồ và trễ thu thập log.
- [ ] Đã tách thời điểm commit/ban hành thay đổi khỏi thời điểm **có hiệu lực ở runtime**.
- [ ] Có danh sách thay đổi liên quan tới đúng client, VLAN, IP, hostname, proxy, node và đường truy cập.
- [ ] Có kết quả phép đo **cùng điều kiện** giữa đối tượng lỗi và đối chứng tốt.
- [ ] Đã đối chiếu ít nhất các lớp liên quan: DNS, IP/route, TCP/UDP, TLS, HTTP.
- [ ] Với TLS, kiểm tra chứng thư **đang được endpoint phục vụ**, tên/SNI, chain và hạn sử dụng.
- [ ] Có log/metric/capture hỗ trợ giả thuyết; nêu được dữ kiện nào sẽ bác bỏ nó.
- [ ] Mọi thao tác khắc phục có phạm vi, người chịu trách nhiệm, đánh giá tác động và kết quả trước/sau.
- [ ] Kiểm chứng cuối ở mức **người dùng thực hiện được chức năng cần thiết**, đồng thời theo dõi mạng/phiên bản đối chứng.

**Ghi nhớ:** “Có thay đổi gần lúc lỗi” là **đầu mối điều tra**, không phải root cause. Bằng chứng tốt nối được **thời điểm thay đổi có hiệu lực → nhóm và đường đi bị ảnh hưởng → phép đo tái hiện → xác nhận sau khắc phục**, đồng thời nói rõ các giả thuyết còn mở.
