# Thiết kế phép kiểm tra lặp có ghi thời điểm và điều kiện thực hiện

Một người dùng báo: “Ứng dụng thỉnh thoảng lỗi kết nối, cứ khoảng vài phút lại có một yêu cầu thất bại”. Kỹ sư chạy `ping` một lần, nhận trả lời, rồi kết luận mạng bình thường. Hai giờ sau, sự cố lặp lại đúng lúc một backend vừa được thay thế, route BGP đảo chiều hoặc bộ cân bằng tải chọn một địa chỉ IP khác. Vì **lỗi gián đoạn** có thể chỉ tồn tại trong cửa sổ rất ngắn hoặc dưới một tập điều kiện cụ thể, một phép thử đơn lẻ rất khó cung cấp bằng chứng đủ mạnh.

Bài này hướng dẫn **thiết kế phép kiểm tra lặp có ghi thời điểm và điều kiện thực hiện**: đo đúng luồng ứng dụng, có mốc thời gian đáng tin, ghi trạng thái mạng và cấu hình cùng mỗi mẫu, phân biệt lỗi thực với lỗi của công cụ đo, và giới hạn tác động đến hệ thống. Thay vì chạy lệnh liên tục theo cảm tính, người học sẽ hình thành một **thí nghiệm đo có giả thuyết, mẫu đối chứng, tiêu chí kết quả, lịch lấy mẫu, ngân sách request và quy tắc dừng**.

Đây là một bài thuộc chương **Lỗi gián đoạn** của module **NETWORK_TROUBLESHOOTING**. Phạm vi thực hành đi từ xác định triệu chứng, nguồn/đích và ảnh hưởng, qua DNS, IP/routing, TCP, TLS và HTTP/gRPC; kết hợp log, packet capture và metrics để khoanh vùng. Nguyên tắc xuyên suốt: **đo đạc và kiểm chứng trước, không thay cấu hình theo phỏng đoán**.

> **An toàn vận hành:** chỉ thử với dịch vụ, nguồn và endpoint đã được cấp quyền. Ưu tiên `GET /health` hoặc hành động **được chủ sở hữu xác nhận không gây side effect**. Đặt số lần, thời gian, concurrency, timeout và tổng lưu lượng tối đa; không quét cổng/subnet, không tải file lớn, không tạo đơn hàng/giao dịch lặp, không flood dịch vụ production, không làm phép thử phá hoại tuyến đường. Log chỉ lưu metadata cần thiết; tránh URL có token, header Authorization, cookie, thông tin cá nhân, private IP/hostname chưa được phép công bố. Các IP ví dụ dùng dải dành cho tài liệu và kết quả minh họa, không phải hệ thống thật.

## 1. Kết quả học tập

Sau bài, bạn có thể:

1. Diễn giải “lỗi gián đoạn” thành **định nghĩa quan sát được**, có nguồn, đích, giao thức, điều kiện và cửa sổ thời gian.
2. Đặt **giả thuyết có thể bác bỏ** và chọn phép đo lặp nhằm phân biệt DNS, IP/routing, TCP, TLS, HTTP và ứng dụng.
3. Lập **traffic matrix** và bảng điều kiện thực hiện: source IP/node/namespace, destination hostname/IP, IPv4/IPv6, proxy, interface, route, Wi-Fi/VPN, tải, version, backend.
4. Thiết kế lịch đo theo **chu kỳ, thời gian ngẫu nhiên có giới hạn, kiểm theo sự kiện** và lấy mẫu phân tầng, có timeout và quy tắc dừng.
5. Ghi **UTC wall-clock**, thời gian đơn điệu để đo duration, timezone, đồng bộ đồng hồ và độ chính xác của timestamps.
6. Xây log dạng CSV/JSONL theo **một record mỗi attempt**, phân biệt exit code, DNS time, TCP connect, TLS, TTFB, HTTP status, peer IP và network context.
7. Sử dụng `curl`, `getent`/`dig`, `ip`, `ss`, `ping`, `tcpdump` hoặc PowerShell theo quyền và hiểu giới hạn từng công cụ.
8. Đặt **đối chứng** cùng thời gian ở nhiều nguồn/đích, so sánh resolved IP/backend, new vs reused connections, IPv4/IPv6, proxy path và các lớp khác nhau.
9. Phân tích tỉ lệ lỗi, confidence interval, burst/run length, mẫu theo thời gian, latency percentiles và cảnh báo về sai lệch mẫu.
10. Ghép chuỗi phép thử với server/proxy logs, DNS records, route changes, conntrack, packet capture, deployments và incident timeline.
11. Trình bày kết luận có **mức chứng cứ và giới hạn**, tránh suy “không có lỗi” chỉ vì chưa bắt gặp một mẫu lỗi.
12. Bàn giao một kế hoạch đo có thể lặp lại, được phê duyệt, có thời hạn, chi phí và rollback/cleanup phù hợp.

## 2. Lỗi gián đoạn khác lỗi liên tục như thế nào?

**Lỗi liên tục:** gần như mọi thử nghiệm tương đương đều thất bại; một capture tại thời điểm sự cố có nhiều khả năng quan sát được. **Lỗi gián đoạn:** thành công/thất bại thay đổi theo thời gian, theo flow hoặc theo trạng thái hệ thống. Một người dùng có thể trải nghiệm tỷ lệ lỗi nhỏ nhưng rất khó chịu: cứ 1/50 giao dịch lỗi, hoặc 10 giây timeout sau mỗi lần leader election.

| Mẫu lỗi | Ví dụ | Cần thiết kế đo gì? |
| --- | --- | --- |
| Ngẫu nhiên/hiếm | 1–2% TCP connect timeout | Nhiều mẫu, mẫu số và confidence interval |
| Burst | Mỗi 15 phút lỗi 20 giây | Quan sát đủ dài, timestamps chi tiết, cửa sổ quanh sự kiện |
| Theo endpoint | Chỉ backend B có TLS cert sai | Log `remote_ip`, backend identity, load balancer decision |
| Theo source | Chỉ Pod ở node X hoặc Wi-Fi AP Y | Test đồng bộ nhiều vantage points |
| Theo family | IPv6 thất bại, IPv4 tốt | Ghi A/AAAA, `-4`/`-6` khi được phép |
| Theo kích thước | GET nhỏ thành công, response lớn treo | MTU/PMTUD, TCP retransmit, đúng body size |
| Theo phiên | New TLS handshake fail, pooled connection tốt | New vs existing connections, cert/CA rotation |
| Theo tải | Giờ cao điểm 503/504, bình thường 200 | Concurrency/backend queues, request rate |
| Theo thay đổi | Lỗi lúc deploy, failover, rekey | Gắn timeline event với attempt |
| Theo DNS/cache | Chỉ sau TTL hết, resolver khác trả IP xấu | Resolver/TTL/answer, query vs connection behavior |

**Một kết quả 200 hoặc ping tốt không phủ nhận sự cố có tỷ lệ thấp.** Ngược lại, một lần 503 chưa chứng minh mạng truyền tải lỗi: đó có thể là upstream app hoặc gateway có lỗi.

## 3. Sơ đồ suy luận: từ một lời báo lỗi đến chuỗi bằng chứng

```mermaid
flowchart TD
    S["Lời báo: thỉnh thoảng timeout"] --> O["Khóa flow, symptom và cửa sổ"]
    O --> H["Các giả thuyết phân biệt được"]
    H --> D["Thiết kế lịch đo + đối chứng + ngân sách"]
    D --> R["Mỗi attempt: timestamp + context + kết quả"]
    R --> C["Ghép metrics, logs, route/DNS/deploy events"]
    C --> E{"Lỗi xuất hiện có pattern?"}
    E -->|Có| P["Khoanh layer/hop/condition có bằng chứng"]
    E -->|Chưa| L["Nêu giới hạn, điều chỉnh thiết kế an toàn"]
    P --> A["Bàn giao owner + xác minh sau thay đổi"]
    L --> A
```

**Đường suy luận đúng:** “Trong 120 lần GET read-only từ Pod A, 8 lần TCP connect timeout, cả 8 đều trùng lúc DNS resolve sang IP backend B, trong khi Pod B gọi IP A thành công” là một bằng chứng cụ thể; vẫn phải loại trừ proxy/route và kiểm log backend B để gọi nguyên nhân. Câu “mạng lúc được lúc không” không đủ tái hiện.

## 4. Khóa đơn vị quan sát: một attempt nghĩa là gì?

Một **attempt** là một phép thử có identity, điều kiện ban đầu, mốc bắt đầu, kết quả kết thúc và ngân sách timeout riêng. Tránh gọi “một lệnh” là “một attempt” khi lệnh có redirect hoặc retry bên trong.

Ví dụ:
 
- Một lần `curl` có thể tạo DNS query (hoặc dùng cache), TCP connection, TLS handshake, HTTP request và redirects nếu bật `-L`.
- HTTP client có retry tự động; một app request có thể tạo **nhiều upstream attempts**.
- HTTP/2 một TCP/TLS session có thể chở nhiều streams; new request không đồng nghĩa new connection.
- Proxy/gateway có thể tạo HTTP response thay app.
- Java/Go/curl DNS cache behavior khác; nếu cố test new DNS lookup phải thực sự dùng resolver/tool và ghi cache state.
 
Định nghĩa thực nghiệm nên tách:
 
1. **Probe run**: một lần thực hiện script/quan sát có `run_id` duy nhất.
2. **Scheduled slot**: thời điểm dự kiến chạy.
3. **Client attempt**: lần gọi API/lệnh có `attempt_id` riêng.
4. **Network connection attempt**: mỗi SYN/TLS handshake nếu client tạo mới.
5. **HTTP upstream attempt**: số lần proxy/client retry tới backend nếu có.
6. **Response observation**: kết quả cuối cùng mà client thấy.
 
Một record per client attempt không tự biểu diễn toàn bộ retry chain; ghi retry config/attempt counts nếu biết.

## 5. Traffic matrix: đo đúng luồng đã hỏng

| Trường | Ví dụ | Vì sao quan trọng |
| --- | --- | --- |
| Run ID | `IF-TEST-001` | Tách đợt đo và dữ liệu đối chứng |
| Client/source | `checkout-0`, namespace `shop` | Vantage point cố định |
| Source node/interface | `worker-a/eth0` | Phân biệt lỗi node/path |
| Source IP / VRF | `10.244.1.20` / tenant-VRF | Route/policy/source selectors |
| Destination DNS | `payments.shop.svc.cluster.local` | Cần biết resolver/answer |
| Actual destination IP | `10.96.5.17` hoặc `10.244.9.31` | Service VIP, proxy, selected peer |
| Port/protocol | TCP/443/HTTPS | Không đồng nhất ping với HTTPS |
| HTTP method/path | `GET /health` | Endpoint read-only được duyệt |
| IP family | IPv4, IPv6 | Happy Eyeballs/AAAA/route khác |
| Proxy path | Direct/egress proxy/mesh sidecar | TLS peer và route khác |
| Expected backend | v2, zone B | Phát hiện misrouting |
| Retry/pool | Disabled in probe / unknown | Mẫu số HTTP attempt có ý nghĩa |
| Test trigger | 10 giây/đúng event | Cách chọn mẫu |
| Success criterion | HTTP 200 + body/expected result | Không chỉ TCP “open” |
| Time window | UTC begin/end | Ghép route/deploy/log events |

**Nếu chỉ test từ jump host trong khi người dùng lỗi ở Pod**, kết quả không tương đương. Vantage point, DNS resolver, source IP, proxy variables, policy và route phải được ghi rõ.

## 6. Thiết lập giả thuyết có thể kiểm chứng

Mỗi giả thuyết tốt dự đoán **một quan sát khác biệt**:

| Giả thuyết | Dự đoán nếu đúng | Đối chứng loại trừ |
| --- | --- | --- |
| H1: DNS trả một IP lỗi | Fail tập trung khi resolved IP = B | Query từng IP với Host/SNI đúng; app log B |
| H2: IPv6 route chập chờn | IPv6 attempts lỗi, IPv4 tốt cùng cửa sổ | `curl -4` / `-6` khi được phép |
| H3: LB chọn backend không khỏe | 5xx/RST theo upstream host hoặc zone | Logs LB, direct backend test đã phê duyệt |
| H4: Stateful firewall/conntrack full | New TCP SYN fail khi insert_failed/counter tăng | Existing connections tốt, firewall logs/CT |
| H5: TLS cert renew lệch replica | New handshakes tới replica B PKIX fail | Cert fingerprint/SNI per peer, pooled vs new |
| H6: MTU black hole | Small GET OK, large response fail | Packet size/MSS/ICMP PTB, server logs |
| H7: BGP/failover convergence | Fail trùng route change/next hop | Time-correlated FIB/BFD/BGP/pcaps |
| H8: App queue/DB | TCP/TLS thành công; TTFB tăng trước 504 | Backend traces, queue/CPU/database metrics |

Không cố nhồi nhiều biến thay đổi trong cùng một phép thử rồi coi kết quả là nhân quả. Khi cần chứng minh một yếu tố, cố **giữ cố định** các điều kiện còn lại hoặc ghi chúng để phân tầng dữ liệu.

## 7. Điều kiện thực hiện phải được ghi cùng thời điểm

“Điều kiện mạng” không chỉ là IP của server. Những yếu tố sau có thể thay ngay trước mỗi attempt:
 
- Node/Pod/container version và network namespace, interface, Wi-Fi SSID/BSSID, VPN connected state (nếu phù hợp).
- Resolver đang dùng, A/AAAA answer, DNS TTL/cache, search domain.
- Source/destination IP, cổng, IP family, route next hop, VRF/table, proxy variables đã redact.
- TLS SNI/ALPN/version, certificate fingerprint/serial, mTLS identity (chỉ metadata được phép).
- Backend instance/pod/zone/load balancer target, upstream pool version.
- Connection reuse/new connection và HTTP/2 multiplexing, retry policy.
- Application release/config revision, feature flag, rolling deploy.
- Host CPU, memory, GC pause, file descriptors, conntrack counts nếu liên quan.
- Network loss/RTT/queue, BGP/BFD/SD-WAN route, firewall deny counters.
- Time of day, traffic peak/off-peak, cron jobs, certificate refresh, DHCP/lease expiry.
 
Không thể thu mọi thứ **mỗi giây** mà không làm công cụ đo ảnh hưởng workload. Chia thành **context cố định theo run**, **context có thể biến theo attempt** và **sự kiện chỉ thu khi thay đổi**. Nếu context không quan sát được, ghi `unknown`, không đoán.

## 8. Mẫu log chuẩn: một dòng mỗi attempt

Để so sánh, mỗi record nên có schema nhất quán và đơn vị rõ ràng:

```json
{
  "schema_version": 1,
  "run_id": "IF-TEST-001",
  "attempt_id": 17,
  "scheduled_at_utc": "2026-12-08T09:15:00.000Z",
  "start_at_utc": "2026-12-08T09:15:00.042Z",
  "end_at_utc": "2026-12-08T09:15:02.058Z",
  "duration_ms_monotonic": 2016,
  "source_id": "checkout-0@worker-a",
  "destination_name": "payments.shop.svc.cluster.local",
  "destination_port": 443,
  "protocol": "https",
  "ip_family": "ipv4",
  "resolver_answer": "10.96.5.17",
  "actual_remote_ip": "10.96.5.17",
  "connection_mode": "new",
  "proxy_mode": "direct",
  "http_status": null,
  "tool_exit_code": 28,
  "failure_stage": "tcp_connect_timeout",
  "dns_ms": 6,
  "tcp_connect_ms": null,
  "tls_handshake_ms": null,
  "ttfb_ms": null,
  "result": "fail",
  "context_revision": "netctx-09",
  "notes": "connect timeout; not an HTTP status"
}
```

Đây là **schema minh họa**, không phải output mặc định của `curl`. Thực tế một số fields không đo được: dùng `null`/`unknown` thay vì `0`. `duration_ms_monotonic` cần đo bằng clock đơn điệu nếu công cụ hỗ trợ; timestamps UTC dùng để so với log khác. `tool_exit_code=28` trong `curl` thường biểu thị timeout, nhưng **không phải mọi timeout đều là TCP connect timeout**; nếu không có stage evidence, gán `timeout_stage_unknown`. `http_status=null` khi chưa nhận HTTP response, không gán `500`.

## 9. Thiết kế bảng CSV nhỏ và yêu cầu log JSONL

Với log giản đơn, CSV vẫn đủ khi fields rõ ràng:

```csv
run_id,attempt_id,start_utc,source,host,remote_ip,exit_code,http_code,time_dns_s,time_connect_s,time_appconnect_s,time_starttransfer_s,time_total_s,result
IF-TEST-001,1,2026-12-08T09:15:00.042Z,checkout-0,payments.shop.svc.cluster.local,10.96.5.17,0,200,0.006,0.015,0.052,0.140,0.145,success
IF-TEST-001,2,2026-12-08T09:15:10.036Z,checkout-0,payments.shop.svc.cluster.local,,28,000,0.005,0.000,0.000,0.000,2.001,fail
```

**Ý nghĩa thời gian của `curl -w`:**
 
- `time_namelookup`: thời điểm DNS/name lookup hoàn tất tính từ đầu attempt.
- `time_connect`: thời điểm kết nối TCP (hoặc tương đương transport) hoàn tất.
- `time_appconnect`: thời điểm TLS/SSH application-level handshake hoàn tất, nếu có.
- `time_starttransfer`: thời điểm byte đầu phản hồi bắt đầu tới (TTFB theo curl).
- `time_total`: tổng thời gian.
 
Chúng là **các mốc tích lũy từ đầu**, không phải mỗi số là một đoạn thời gian độc lập. Nếu cần tách “TLS duration”, tính `time_appconnect - time_connect` khi hai mốc thực tồn tại và path không có nhiều proxy/hops gây nhập nhằng. Giá trị 0 có thể là “không có dữ liệu/mốc chưa tới” tùy trường và phiên bản curl, **không xem 0 ms là TCP/TLS thành công tức thời**. Ghi `curl --version` và platform khi so giữa hosts.

**JSONL** thuận tiện cho nhiều context fields: mỗi dòng phải là **một JSON object hoàn chỉnh**, append có newline, không thêm multiline stack traces trực tiếp. Tránh high-cardinality Prometheus labels cho `attempt_id`/`request_id`; lưu những khóa đó trong logs/tracing, còn metrics dùng dimensions hữu hạn.

## 10. Đồng hồ: thời gian tuyệt đối và thời lượng không giống nhau

Để tương quan hai hosts, cần **UTC wall-clock time**. Để đo thời gian thực thi trong một process, ưu tiên **monotonic clock**, vì wall clock có thể nhảy khi NTP adjust, VM suspend hoặc người vận hành đổi giờ. Không tính latency bằng cách trừ hai UTC timestamps trên hai máy nếu chưa chứng minh đồng bộ thời gian/clock offset.

| Loại thời gian | Dùng cho | Rủi ro |
| --- | --- | --- |
| UTC wall-clock `2026-12-08T09:15:00Z` | Ghép incident, logs, deploy/BGP events | NTP step, clock skew, timezone |
| Monotonic elapsed ms | Thời gian một attempt tại cùng process | Không so epoch giữa processes/reboots |
| Scheduled slot timestamp | Thời điểm đáng lẽ bắt đầu | Scheduler trễ khi CPU tải hoặc probe trước chưa xong |
| Actual start/end UTC | Thời điểm thực đã đo | Có sai lệch nếu clock đổi giữa chừng |
| Server log timestamp | Ghép request/trace | Clock server khác, log pipeline trễ |

**Vì sao cần cả `scheduled_at` và `actual_start`?** Nếu đặt interval 5 giây nhưng một attempt timeout 8 giây, script tuần tự có thể chạy muộn. Nếu không ghi scheduling drift, kỹ sư sẽ tưởng lỗi rơi vào nhịp 5 giây đều và đoán sai chu kỳ.

### 10.1. Đồng bộ đồng hồ là điều kiện đo

Trên Linux, nếu hệ thống dùng các công cụ tương ứng, owner có thể quan sát:
 
```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
timedatectl status
# Nếu dùng chrony và được phép:
chronyc tracking
```

Không phải máy nào cũng có `timedatectl`/`chronyc`; trong container clock thường chia sẻ kernel host. Không tự thay giờ/NTP config production để phục vụ phép thử. Ghi `clock_sync_status`, offset estimate và mức không chắc chắn. Ví dụ client nhanh hơn server 480 ms: một packet ở client `09:15:00.100Z` và server `09:14:59.700Z` vẫn có thể cùng flow.

## 11. Định nghĩa outcome: “fail” là gì?

Cần định nghĩa **trước khi chạy**, tránh đổi tiêu chí sau khi xem dữ liệu.

| Stage | Success | Failure được định danh | Trạng thái không chắc |
| --- | --- | --- | --- |
| DNS | Đúng A/AAAA answer theo expected contract | NXDOMAIN/SERVFAIL/timeout | DNS response bị cache, resolver không xác minh |
| IP/routing | Route tới expected next hop và peer flow đúng | Network unreachable/blackhole có bằng chứng | Ping không trả nhưng ICMP bị chặn |
| TCP | SYN/SYN-ACK/ACK hoàn tất | Connect refused, SYN timeout | Tool timeout không rõ stage |
| TLS | Handshake và cert/hostname verification hoàn tất | TLS alert, PKIX, no cipher | Capture mã hóa thiếu logs |
| HTTP | Status/body đáp ứng hợp đồng | 5xx/4xx hoặc body sai theo contract | 302 redirect chưa phân loại |
| gRPC | `grpc-status=0` và business response đúng | Nonzero gRPC status/deadline | HTTP 200 nhưng trailers chưa kiểm |
| Dữ liệu/performance | Latency dưới ngưỡng SLO đã định | Latency vượt threshold, body hash sai | Một lần chậm do cold start |

**Hai khái niệm cần tách:** `availability failure` (timeout/mã lỗi) và `latency degradation` (chậm nhưng hoàn thành). Với failover có thể cả hai. Một HTTP 200 nhưng response đến từ **sai backend/version** cũng là failure nếu contract đòi backend cụ thể; cần ghi backend identity/route evidence.

## 12. Chọn khoảng lặp, thời hạn và số mẫu có giới hạn

Không có một interval đúng cho mọi incident. Chọn theo **thời gian biến thiên của lỗi**, SLO và giới hạn production:
 
- Lỗi kéo dài 20 giây theo event mỗi 15 phút: phép thử 10 giây có cơ hội thấy vài mẫu trong burst nếu lịch không bị đồng bộ sai.
- Lỗi rất ngắn 200 ms: probe 10 giây có thể bỏ lỡ; ưu tiên existing app request logs, telemetry high-resolution, event-triggered trace hoặc capture thay vì tăng `curl` lên hàng nghìn RPS.
- Lỗi phụ thuộc backend: test từ các nguồn/đích khác nhau có thể hữu ích hơn tăng tần suất từ một nguồn.
- Lỗi tại kỳ deploy: lịch cần bao phủ trước/trong/sau deploy và lưu version/events; không cần đo vô thời hạn.
 
### 12.1. Ngân sách mẫu minh họa

Giả sử một GET read-only được phép chạy **mỗi 10 giây**, tối đa 30 phút, timeout 4 giây, 1 concurrency, không retry:

- Số scheduled attempts tối đa: \(30\times 60/10=180\).
- Nếu mỗi response tối đa 2 KiB, response body data tối đa ~360 KiB; còn có TLS/TCP/DNS/log overhead cần xem.
- Nếu HTTP health endpoint thực hiện DB calls hoặc billing side effects, chi phí backend vẫn có thể đáng kể dù body nhỏ.
- Nếu 30 phút không gặp lỗi, **không thể kết luận tỷ lệ lỗi bằng 0** hoặc “dịch vụ luôn khỏe”; mẫu có thể lệch thời điểm.

Timeout phải ngắn hơn interval nếu muốn một attempt mỗi slot tuần tự. Nếu một attempt vượt interval, chọn **skip missed slots** hoặc log drift, không tạo backlog/concurrency vô hạn để “bù”. Với production, cần rate budget theo **tổng số probes của toàn nhóm**, không chỉ một script.




## 13. Chu kỳ cố định, jitter và hiện tượng aliasing

Lịch `10:00:00, 10:01:00, 10:02:00...` có thể **luôn bỏ lỡ** một lỗi 5 giây xảy ra ở `hh:mm:30`. Đây là **aliasing trong lấy mẫu theo thời gian**: tần suất đủ lâu hoặc đồng pha với lỗi có thể khiến quan sát lệch nghiêm trọng.

| Cách lấy mẫu | Ưu điểm | Bẫy và giới hạn |
| --- | --- | --- |
| Fixed interval | So sánh dễ, chi phí dự đoán | Đồng pha với cron/failover; bỏ qua burst ngắn |
| Interval có jitter | Giảm nguy cơ trùng pha một chu kỳ cố định | Không còn các mốc chính xác; phải ghi actual start |
| Theo sự kiện | Tập trung lúc deploy/BGP flap/dns change | Không có baseline trước sự kiện nếu chưa chuẩn bị |
| Lấy mẫu phân tầng | So giờ cao điểm/thấp điểm, các nodes/versions | Tỷ lệ tổng thể cần trọng số của từng tầng |
| Đo theo traffic thực (passive) | Ít tạo tải và bao phủ request thực | Sampling, proxy retries, cardinality, khó chứng minh cause |
| Burst capture có giới hạn | Phân tích packet lúc anomaly | Có overhead/privacy, dễ bỏ lỡ nếu trigger chậm |

**Jitter** nghĩa khoảng cách lặp dao động quanh giá trị mục tiêu, chẳng hạn 8–12 giây cho mục tiêu ~10 giây. Không dùng random jitter để che hoặc vượt request budget: quy tắc max requests, min gap và timeout vẫn cố định. Nếu muốn so các công cụ/vantage points **đồng thời**, cần đồng bộ mốc được chủ động định nghĩa; còn nếu muốn tìm chu kỳ lặp, dùng jitter giúp tránh lấy mẫu cùng một pha.

### 13.1. Quy tắc tránh backlog

Khi một attempt chưa hoàn tất mà đến slot mới, lựa chọn an toàn:
 
1. **Skip slot và log `skipped_due_to_previous_attempt`**, giữ concurrency 1.
2. Hoặc **kết thúc attempt bởi timeout đã định**, rồi chạy slot sau nếu còn thời gian.
3. Không tự khởi tạo nhiều requests song song để bù khoảng thiếu.
 
Phân biệt `scheduled`, `started`, `completed` và `skipped`. Nếu chỉ lưu những attempts hoàn tất, mất record của những slot bị skip có thể tạo **survivorship bias**: các thời điểm tệ nhất lại biến mất khỏi mẫu.

## 14. Cơ hội phát hiện lỗi hiếm: xác suất không phải bảo đảm

Giả sử mỗi lần thử tương đương, độc lập, xác suất lỗi \(p\), có \(n\) attempts. Xác suất **thấy ít nhất một lỗi** là:

\[
P(\text{phát hiện ≥1 lỗi}) = 1-(1-p)^n.
\]

Ví dụ \(p=0{,}01\), \(n=100\), xác suất thấy ít nhất một failure xấp xỉ \(1-0{,}99^{100}\approx 63{,}4\%\). Muốn xấp xỉ 95% xác suất phát hiện một lỗi 1% **nếu độc lập và phân phối ổn định**, cần khoảng 299 attempts. Đây chỉ là **mô hình chọn mẫu**, không phải hướng dẫn chạy 299 HTTP requests trên production khi chưa được phép.

**Giả định thường sai trong mạng:** failures có thể gom thành burst, chịu ảnh hưởng route, backend, GC pause, traffic, time of day. Khi đó các attempts **không độc lập**, nên công thức trên đánh giá quá lạc quan hoặc quá bi quan. Việc không thấy lỗi sau 100 lần chỉ nói “chưa thấy lỗi trong mẫu/điều kiện này”, không chứng minh hệ thống không có lỗi.

### 14.1. “Không thấy lỗi” không tương đương xác suất lỗi bằng 0

Với **0 failures trên \(n\) Bernoulli trials độc lập, cùng xác suất**, ước lượng cận trên 95% một phía theo “rule of three” khoảng \(3/n\). Với 300 mẫu độc lập không lỗi, cận trên gần 1%. Không áp quy tắc này khi traffic không độc lập, sample bị chọn lọc, probes khác flows thực, hoặc dữ liệu bị mất đúng lúc lỗi.

### 14.2. Tương quan trong cùng burst

100 samples trong **một phút outage** khác hẳn 100 samples trải qua **một tuần** về khả năng phát hiện lỗi theo giờ và chứng minh ổn định. Ghi cụm lỗi theo timestamp, nguồn/backend/route. Để đo tỷ lệ lỗi đại diện cho users, ưu tiên **observability của traffic thực** và thiết kế lấy mẫu theo giờ/nodes, không chỉ tăng số attempts từ một host.

## 15. Đối chứng cần đồng thời hoặc được phân tầng đúng

Nếu nghi lỗi theo **site, node, backend, family, resolver hoặc proxy**, hãy chọn **mẫu đối chứng** với một biến thay đổi cụ thể:

| Nhóm A | Nhóm B | Biến được kiểm |
| --- | --- | --- |
| Client ở worker-a | Client ở worker-b | Source node/path |
| IPv4 | IPv6 | Address family |
| Resolver A | Resolver B | DNS view/cache |
| FQDN với SNI đúng qua LB | Fixed backend IP với hostname được giữ | LB/backend selection |
| New TLS connection | Existing pooled connection | Handshake/CA rotation |
| Direct service IP | Service mesh/gateway path | Proxy selection (nếu quyền cho phép) |
| Thấp điểm | Cao điểm | Load/time-of-day |
| Payload nhỏ | Payload lớn được duyệt | MTU/body handling |
| Region A | Region B | WAN/provider path |
| Read-only endpoint A | Read-only endpoint B | Application/backends, khác endpoint |

**Đối chứng đúng phải cùng cửa sổ**, nếu có thể. Một source chạy lúc 09:00 và source khác lúc 13:00 chưa tách được yếu tố node khỏi thời gian/traffic. Đồng thời đừng để hai probes làm tăng tải vượt ngân sách tổng. “Direct backend IP” có thể **bypass chính sách Service/mesh và khác TLS SNI**, chỉ được dùng nếu owner cho phép và vẫn giữ hostname validation.

## 16. Các chỉ số tách từng lớp: DNS → TCP → TLS → HTTP

Một synthetic HTTPS probe có thể thu bốn mốc:
 
```text
t0: client attempt started
t1: DNS/address resolution complete
t2: TCP connect complete to actual peer
t3: TLS handshake complete (verification enabled)
t4: first response byte
t5: request completed
```

Lý thuyết:
 
- DNS segment ≈ `t1-t0`.
- TCP segment ≈ `t2-t1` khi name lookup/connection thực sự có ở attempt.
- TLS segment ≈ `t3-t2` nếu connection mới và TLS trực tiếp.
- Server/proxy processing + wait ≈ `t4-t3` nhưng cũng có network latency.
- Download/stream segment ≈ `t5-t4`.
 
**Cẩn thận:** connection reuse làm DNS/TCP/TLS mốc không tồn tại; proxy `CONNECT`, Happy Eyeballs, redirects, HTTP/2 multiplexing và TLS resumption khiến cách tách khác. Dùng `curl -w` fields như **tín hiệu** chứ không giả chúng luôn là thời lượng riêng của từng layer.

### 16.1. Curl timing snapshot trong đúng nguồn

```bash
# GET read-only do owner cho phép, một lần, hạn tối đa 5 giây.
curl --silent --show-error --output /dev/null \
  --connect-timeout 2 --max-time 5 --retry 0 \
  --write-out 'peer=%{remote_ip} source=%{local_ip} http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://payments.shop.svc.cluster.local/health'
```

Đọc **exit code của tiến trình** ngoài output, không coi `http=000` là HTTP 000 thực. Theo mặc định, `curl` có thể trả exit code 0 ngay cả HTTP 500 vì HTTP được vận chuyển thành công; cần **tách transport success và app success** theo `http_code` hoặc dùng flag phù hợp như `--fail-with-body` khi được hỗ trợ và chủ đích định nghĩa fail theo 4xx/5xx. Nếu chỉ cần đo mã và không tải payload, dùng `-o /dev/null` nhưng server vẫn có thể gửi body qua mạng; endpoint phải nhẹ.

## 17. Phương pháp đo DNS lặp mà không làm sai kết luận về cache

DNS intermittent có thể xuất hiện ở resolver cụ thể, A/AAAA answer, TTL refresh, search domains hoặc DNS policy. `getent ahosts` trên Linux mô phỏng **system resolver** của host, nhưng application có thể cache riêng (JVM, runtime HTTP pool, nscd/systemd-resolved, browser) và dùng resolver trong Pod khác.

```bash
# Một lần đọc, không quét domain:
getent ahosts payments.shop.svc.cluster.local

# Nếu dig có sẵn và được phép, đọc TTL/answer:
dig +time=2 +tries=1 payments.shop.svc.cluster.local A
dig +time=2 +tries=1 payments.shop.svc.cluster.local AAAA
```

**Lưu ý:** chạy `dig` trực tiếp tới DNS server có thể không đi qua cùng NSS/search/caching path của Java/curl. Ghi resolver IP (đã redact), answer, type A/AAAA, TTL, `rcode`, query duration và source namespace. `NXDOMAIN`, `SERVFAIL` và DNS timeout là **ba nguyên nhân khác nhau**; kết quả DNS cache trả nhanh không chứng minh upstream DNS khỏe.

### 17.1. DNS A/AAAA và “một hostname, nhiều backends”

Khi `payments.example` trả nhiều IPs, synthetic client có thể chọn A/B theo thuật toán, source, cache và proxy. Nếu một IP có certificate hoặc route lỗi:
 
- Ghi tất cả answers/actual selected peer nếu công cụ có.
- Phân tích outcome theo `remote_ip` và `ip_family`.
- So TLS SAN/cert chain/backends với cùng Host/SNI.
- Không “fix” bằng static hosts override trên production mà không xác minh expected DNS/LB design.

**TTL không bảo đảm client làm lookup lại đúng mỗi TTL giây**; cache implementation và connection pooling có thể kéo dài reuse. Vì vậy DNS probe và application request probe là hai quan sát khác nhau, nên đồng bộ timestamp.

## 18. IPv4/IPv6 và Happy Eyeballs: chọn một luồng có nghĩa

Một client dual-stack có thể thử IPv6 rồi fallback IPv4, hoặc chạy kết nối cạnh tranh theo Happy Eyeballs. Thành công cuối cùng có thể che lỗi IPv6, nhưng timeout/latency tăng do thử path lỗi trước. Khi phép thử tổng hợp cho thấy intermittent:
 
```bash
# Chỉ với endpoint được phép:
curl -4 --silent --show-error --output /dev/null \
  --connect-timeout 2 --max-time 5 \
  --write-out 'ip4 peer=%{remote_ip} http=%{http_code} total=%{time_total}\n' \
  'https://payments.shop.svc.cluster.local/health'

curl -6 --silent --show-error --output /dev/null \
  --connect-timeout 2 --max-time 5 \
  --write-out 'ip6 peer=%{remote_ip} http=%{http_code} total=%{time_total}\n' \
  'https://payments.shop.svc.cluster.local/health'
```

Nếu IPv6 không được hỗ trợ hoặc host không có AAAA, failure ở `-6` có thể là **expected unsupported path**, không tự là incident. Không chạy đồng thời số lượng lớn; hai calls trong lab nhỏ là đối chứng. Mặc định `curl` và app Java/Go có thể chọn/fallback khác, nên ghi client stack/version.

## 19. Routing và điểm chuyển tuyến theo thời gian

Khi một lỗi trùng BGP/BFD/SD-WAN failover, cần biết **flow từng attempt thực dùng đường nào**; không chỉ đọc route table một lần sau outage.

```bash
# Read-only tại đúng nguồn/host/router Linux nếu có quyền:
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8::20
ip -4 rule show
ip -4 route show table all
```

Các địa chỉ chỉ là ví dụ. `ip route get` là **lookup dự kiến ở hệ thống local**, không chứng minh packet qua provider/ACL, và có thể khác forwarded traffic do VRF, ingress interface, mark/PBR, NAT. Nếu source là Pod/Kubernetes, route lookup trên node host khác namespace net của Pod. Ghi `route_context_id` theo event và update khi route changes thay vì chạy hàng nghìn route dumps làm tăng IO/log.

### 19.1. Ghép với BGP/overlay changes

Tạo event log riêng:

```json
{"at_utc":"2026-12-08T09:14:20.100Z","type":"route_change","source":"gateway-a","prefix":"10.30.40.0/24","old_next_hop":"private","new_next_hop":"ipsec"}
{"at_utc":"2026-12-08T09:14:23.000Z","type":"vpn_rekey","source":"gateway-a","sa_id":"redacted-ref","result":"complete"}
```

Không suy “route change gây timeout” chỉ vì hai dòng gần nhau. Cần **flow timestamps**, next-hop path đúng source, packet loss/return route/SA state và phản chứng (nếu route đổi nhưng các flows đối chứng vẫn thành công).

## 20. TCP: new connection, reused connection và client pool

Lỗi liên quan **NAT/conntrack exhaustion, SYN drops, LB backend selection** thường khác giữa new và existing sessions:

| Cách thử | Quan sát | Cạm bẫy |
| --- | --- | --- |
| Một `curl` process mỗi attempt | Thường tạo TCP/TLS session mới | DNS/library cache bên ngoài vẫn có; redirect/proxy |
| Một HTTP client process dùng keep-alive | Tương tự client thực dùng pool | Một connection chứa nhiều requests |
| TCP connect-only | Phân biệt kết nối trước HTTP | Không chứng minh TLS/HTTP |
| App transaction thật với tracing | Gần user impact | Có side effects, retries, queueing |
| Passive `ss -tin`/metrics | RTT, retrans, sockets đang dùng | Không thấy mọi namespace/process |

### 20.1. Kiểm TCP metadata khi có sự cố

```bash
# Linux host/process được cấp quyền, không sửa state.
ss -tn
ss -tin
ip -s link
```

Packet capture giới hạn nếu cần xác nhận SYN/SYN-ACK/RST/FIN:
 
```bash
sudo timeout -s INT 15s tcpdump -i eth0 -nn -s 160 -c 60 \
  'host 198.51.100.20 and tcp port 443'
```

Phải ghi interface, packet filter, capture dropped count, offload/timestamps và **điểm bắt**. Nếu TCP capture chỉ thấy SYN ra mà không có SYN-ACK, chưa đủ biết mất ở firewall, provider hay peer; đặt two-point capture hoặc firewall flow logs. Tránh bắt toàn interface/unbounded payload và lưu raw packet chứa thông tin nhạy cảm.

## 21. TLS: đo intermittent handshake nhưng vẫn kiểm danh tính

Một endpoint có thể thỉnh thoảng lỗi TLS do:
 
- LB replica A/B phục vụ certificate chains khác nhau.
- New connection handshake lỗi khi cert rotate, pooled sessions vẫn tốt.
- SNI/ALPN khác tùy client/proxy path.
- mTLS trust bundle/cert hết hạn ở một subset Pods.
- OCSP/CRL responder chậm, hoặc security policy không đồng nhất.
- TLS interception proxy thay cert trên một đường egress.
 
Ghi `tls_provider`, `SNI`, `ALPN`, peer IP, certificate serial/fingerprint khi được phép và **TLS alert/exception reason**, thay vì chỉ `SSLHandshakeException`. Java `javax.net.debug`/`java.security.debug` có thể gây log lớn; chỉ bật targeted trong lab/replica được phê duyệt. **Không** dùng `curl -k` làm success criterion; nếu bỏ xác minh TLS, phép thử không còn phản ánh an toàn của client thật.

## 22. HTTP/gRPC: phân biệt responder với đường mạng

Nếu synthetic probe nhận HTTP 502/503/504, phải ghi **mã HTTP và nguồn tạo response**:
 
- 503 do ingress/gateway không có healthy upstream.
- 503 do backend app trả thật.
- 504 gateway deadline sau upstream retry.
- 429 rate limit bị kích hoạt bởi chính probe.
- 403 WAF/authz vì header/proxy/client identity của probe khác app.
- HTTP 200 với gRPC `grpc-status=14` (UNAVAILABLE) hoặc deadline `grpc-status=4`.
 
Một GET `/health` có thể trả 200 trong khi route nghiệp vụ `/checkout` lỗi do DB, tenant, authentication. Cần **chọn endpoint đại diện nhưng an toàn**: nếu không thể thử giao dịch thật, kết luận phải giới hạn cho health endpoint và dựa passive production traces/logs để xác nhận nghiệp vụ.

### 22.1. Synthetic probe có thể tự gây false positive

- Probe thiếu authentication bị 401/403 dù app thực có token.
- Rate limit/WAF nhận diện probe khác, chặn 429.
- GET cache/CDN trả nhanh, bypass backend lỗi.
- Endpoint chỉ kiểm process liveness, không kiểm dependency readiness.
- Probe chạy từ region/node khác, không qua mTLS/proxy path ứng dụng.
 
Không cấp token production vào script/log để tiện chẩn đoán. Thay bằng **endpoint synthetic riêng** có scope/credential được owner cấp hoặc dùng passive trace.

## 23. Điều kiện hệ thống: CPU/GC/queue/load, không chỉ đường truyền

Một ứng dụng bị timeout ngẫu nhiên có thể do:
 
- JVM stop-the-world GC pause hoặc thread pool exhaustion.
- Database connection pool saturation, DNS thread starvation.
- File descriptor/ephemeral port exhaustion.
- Linux conntrack table pressure, TCP SYN backlog/accept queue overflow.
- NIC/qdisc drops, crypto CPU, Wi-Fi roaming, ISP microbursts.
- Kubernetes rolling deploy, readiness flips, sidecar xDS sync.
 
Các metrics có thể dùng:
 
| Nguồn | Dữ liệu | Chú ý |
| --- | --- | --- |
| JVM | GC pause times, thread pool queue, heap pressure | Pause cùng timestamp request, không đoán mọi timeout là GC |
| Host | CPU steal/iowait, NIC drops, `ss` states | Counters cumulative vs gauges |
| Firewall | CT insert_failed/drops, rule hit counters | Same device/epoch, đúng flow |
| Kubernetes | Pod restarts, readiness changes, EndpointSlice state | API status chưa chứng minh dataplane |
| LB/proxy | Upstream host, retries, 5xx, queued requests | One client request có nhiều upstream attempts |
| WAN | RTT/loss/jitter, BGP/BFD events | Probe scope có khác app flow |
| Database | Connection wait/query tail latency | HTTP timeout có thể là app dependency |

**Thứ tự suy luận:** Nếu TCP/TLS hoàn tất và `time_starttransfer` tăng lên hàng giây cùng JVM GC pause, nghi app processing; nhưng phải đối chiếu server/proxy logs, không quy từ correlation duy nhất. Nếu TCP SYN bị drop trước backend, đừng sửa DB pool.

## 24. Tương quan với log và trace: ghi cùng một khóa, không chỉ cùng giây

**Request ID/trace ID** là bằng chứng mạnh nếu được truyền xuyên hop, nhưng không mặc định mọi hệ thống giữ nguyên. Với retries, nhiều upstream attempts có thể dùng cùng client ID.

Ví dụ:

```text
Synthetic client:
  09:15:10.042Z attempt=17 client_request_id=if-001-017
  remote_ip=10.96.5.17 result=timeout

Source proxy:
  09:15:10.048Z if-001-017 upstream_cluster=payments-v2
  upstream_host=10.244.9.31:8443 flags=UF status=503

Destination proxy:
  no matching ID observed in sampled access log

Firewall:
  09:15:10.050Z denied TCP SYN toward 10.244.9.31:8443
```

Đây là **dataset giả định**, cần kiểm log coverage/time sync, route/proxy transformation. Đừng kết luận firewall drop nếu rule match chung nhiều flows mà không có same 5-tuple/ID/time; và đừng coi “không có destination log” là proof nếu logging sampling thấp. Ghi **mức chắc chắn** của mapping logs→attempt.

## 25. Lưu dữ liệu có kiểm soát và bảo vệ thông tin

Một phép thử lặp có thể tạo hàng nghìn dòng chứa địa chỉ nội bộ và TLS metadata. Trước khi chạy:
 
1. Xác định thư mục lưu **được phép và có retention TTL**, không chia sẻ raw artifact rộng rãi.
2. Không ghi raw URL query chứa session tokens, không ghi cookies/Authorization/body/PII.
3. Dùng `request_id` ngẫu nhiên/unique trong namespace đã duyệt; không giả mạo trace IDs hoặc user identity.
4. Chỉ lưu public certificate fingerprint/serial khi cần, **không lưu private key/cert secrets**.
5. Đặt max size, max lines, end time; không để script chạy qua đêm không có owner.
6. Ghi tool version/flags, source Pod/node, timezone và config revision trong **run metadata**.
7. Nếu ghi CSV, escape đúng giá trị chứa dấu phẩy/newline; nếu không cần free-text, dùng fields định kiểu hẹp.
8. Nếu ghi JSONL, schema version rõ, mỗi record một line và log failure của collector riêng.
9. Phân biệt **client exit code**, HTTP status và app business result.
10. Dừng/cleanup theo quy trình; bản thân việc chạy capture hoặc bật debug có thể tạo rủi ro tài nguyên.

Không gửi font, passwords hay các file log nội bộ chứa secrets cho người ngoài. Bài học chỉ hướng dẫn **thiết kế và cách đọc dữ liệu**, không tạo job chạy liên tục ngoài phạm vi người học được cấp quyền.

## 26. Dừng phép thử khi dữ liệu có thể gây hại hoặc không hợp lệ

Quy tắc dừng phải được xác định **trước khi bắt đầu**:
 
- Đủ max attempts hoặc vượt max elapsed time.
- 429/rate-limit response, WAF block hoặc cảnh báo SRE về tải do probes.
- Target/endpoint trả về payload bất thường/đã thay contract.
- Nguồn test có CPU/memory/network overhead vượt budget.
- Đồng hồ không đồng bộ đáng kể khiến correlation cần dừng để hiệu chỉnh bằng owner.
- Network/path thay vượt scope đã duyệt; source chuyển tenant/VRF.
- Phát hiện credential/PII trong log: ngừng và xử lý theo quy trình.
- Người vận hành yêu cầu dừng, production incident severity tăng.
 
Khi dừng sớm, ghi **stop_reason và số scheduled slots không chạy**, không âm thầm xóa failed attempts. Trạng thái `aborted` khác `success` và `failed`; muốn phân tích tỷ lệ lỗi cần mẫu số chính xác.



## 27. Script Bash minh họa: 12 GET tuần tự có timeout

Script chỉ dùng trên **lab hoặc endpoint read-only được chủ sở hữu phê duyệt**. Không chạy theo cron production. Mỗi attempt in một dòng CSV; tối đa 12 GETs, không retry, không song song.

```bash
#!/usr/bin/env bash
set -u
url='https://payments.shop.svc.cluster.local/health'
run_id='IF-LAB-001'
count=12
gap_seconds=10

printf '%s\n' 'run_id,attempt,start_utc,end_utc,remote_ip,http_code,curl_exit,dns_s,tcp_s,tls_s,ttfb_s,total_s,result'
for ((i=1; i<=count; i++)); do
  started=$(date -u '+%Y-%m-%dT%H:%M:%SZ')
  output=$(curl --silent --output /dev/null \
    --connect-timeout 2 --max-time 5 --retry 0 \
    --write-out '%{remote_ip},%{http_code},%{time_namelookup},%{time_connect},%{time_appconnect},%{time_starttransfer},%{time_total}' \
    "$url" 2>/dev/null)
  rc=$?
  ended=$(date -u '+%Y-%m-%dT%H:%M:%SZ')
  IFS=, read -r peer code dns tcp tls ttfb total <<< "$output"
  if [[ "$rc" -eq 0 && "$code" == "200" ]]; then
    outcome='success'
  else
    outcome='fail'
  fi
  printf '%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s\n' \
    "$run_id" "$i" "$started" "$ended" "$peer" "$code" "$rc" \
    "$dns" "$tcp" "$tls" "$ttfb" "$total" "$outcome"
  if (( i < count )); then sleep "$gap_seconds"; fi
done
```

### 27.1. Giới hạn và cách đọc

- Khoảng cách là **10 giây sau khi attempt trước kết thúc**, không phải các slot cách đúng 10 giây. Ghi actual timestamps.
- `date` ở đây có độ phân giải giây; `time_total` là duration riêng của curl với độ phân giải cao hơn. Với timeout, output fields có thể rỗng hoặc 0 vì mốc chưa hoàn thành.
- HTTP 503 có thể trả `curl exit=0`; script chủ động chỉ coi **HTTP 200** là success theo hợp đồng health endpoint. Nếu 204 là success trong hệ thống, định nghĩa lại trước run.
- Stderr bị loại để tránh ghi secrets/URLs; khi cần stage details, chạy **một phép thử được phê duyệt** với stderr đã redact trong log sink an toàn.
- Proxy env có thể khiến `remote_ip` là proxy. `curl -w` fields phụ thuộc version. Bash loop yêu cầu Bash, không phải POSIX `sh`.
- Script không tự ghi file; người vận hành chỉ lưu output vào nơi được cấp quyền với retention. Tránh `while true` không giới hạn, làm đầy đĩa hoặc tự tạo tải.

## 28. PowerShell: UTC và elapsed time, không giả đo từng tầng

Trên Windows lab, dùng `Invoke-WebRequest` và `Stopwatch` để có thời lượng đo cùng process. **Không suy thời gian DNS/TCP/TLS riêng từ elapsed_ms**.

```powershell
# Lab only; 8 safe GETs; no credentials.
$Uri = 'https://payments.example/health'
$RunId = 'IF-WIN-LAB-001'
$Count = 8
$GapSeconds = 10

'run_id,attempt,start_utc,end_utc,elapsed_ms,http_status,result'
for ($i = 1; $i -le $Count; $i++) {
    $start = [DateTimeOffset]::UtcNow.ToString('o')
    $watch = [System.Diagnostics.Stopwatch]::StartNew()
    $status = ''
    $result = 'fail'
    try {
        $response = Invoke-WebRequest -Uri $Uri -Method Get -TimeoutSec 5 -UseBasicParsing
        $status = [string][int]$response.StatusCode
        if ($status -eq '200') { $result = 'success' }
    }
    catch {
        # Do not log unredacted exception, proxy or credentials.
        $status = ''
        $result = 'fail'
    }
    finally { $watch.Stop() }
    $end = [DateTimeOffset]::UtcNow.ToString('o')
    '{0},{1},{2},{3},{4},{5},{6}' -f $RunId, $i, $start, $end, $watch.ElapsedMilliseconds, $status, $result
    if ($i -lt $Count) { Start-Sleep -Seconds $GapSeconds }
}
```

**Lưu ý:** Windows PowerShell 5.1 và PowerShell 7 khác nhau; `Invoke-WebRequest` có thể throw trên HTTP 4xx/5xx, mẫu ở đây sẽ ghi status rỗng. Muốn phân biệt HTTP 503 với TCP/TLS error cần thêm xử lý `WebException.Response` tương thích phiên bản hoặc `curl.exe -w`. Không bypass certificate verification bằng global callback.

## 29. Run manifest cần được chốt trước khi thấy outcomes

```yaml
run_id: IF-TEST-001
objective: Phân biệt DNS, TCP, TLS và HTTP failures
owner: platform-network
approved_window_utc:
  start: '2026-12-08T09:00:00Z'
  end: '2026-12-08T09:30:00Z'
source:
  namespace: shop
  workload: checkout
  node_group: worker-a
target:
  hostname: payments.shop.svc.cluster.local
  protocol: HTTPS
  port: 443
  path: /health
  method: GET
  safe_read_only_approved: true
schedule:
  mode: after_completion
  gap_seconds: 10
  max_attempts: 180
  max_concurrency: 1
  max_connect_timeout_seconds: 2
  max_total_timeout_seconds: 5
  retries: 0
expected_result:
  allowed_http_statuses: [200]
data_policy:
  log_bodies: false
  log_credentials: false
  retention: approved-short-window
stop_on:
  - owner_request
  - observed_429
  - resource_budget_exceeded
  - max_attempts_or_window
```

Đây là **minh họa run manifest**, không phải YAML trạng thái bài học. Không tạo file khác trong nhiệm vụ worker. Chọn **hypotheses, success criterion, sampling cadence, max samples và stop rules trước khi thấy kết quả**. Nếu phải sửa tiêu chí, tạo run mới và ghi nguyên nhân; không sửa định nghĩa “fail” hồi tố.

## 30. Metrics, counters, gauges và histograms

| Nguồn | Ví dụ | Cách đọc đúng |
| --- | --- | --- |
| Counter | `probe_attempts_total` | Cộng dồn, phải xem rate/increase/counter reset |
| Counter | `http_requests_total` | Requests phía app/proxy có thể khác client attempts do retries |
| Histogram | `request_duration_seconds_bucket` | Phân bố latency theo buckets/cửa sổ |
| Gauge | `tcp_connections_active`, `conntrack_count` | Snapshot hiện tại, không phải số attempt |
| Access log | Request ID, backend host, response flags | Có thể sampling, missing hoặc ở sai proxy |
| Trace | Client→gateway→backend spans | Sampled, thiếu span không chứng minh không có packet |
| Packet | TCP SYN/ACK/RST và timing | Điểm capture/hook, không đọc HTTPS đã mã hóa |

Không biến `attempt_id`/`request_id` thành Prometheus labels vì cardinality vô hạn. Các dimensions hữu hạn như site/family/stage/result thường phù hợp hơn.

```promql
sum by (source_site, result) (
  increase(probe_attempts_total{job="approved-network-probes"}[15m])
)
```

Metric/query **chỉ minh họa**. `increase` trên counter ước tính increments qua scraped samples và xử lý reset trong điều kiện chuẩn; query rỗng có thể do exporter/labels/scrape issues, **không đồng nghĩa 0 failures**. P95 trên 12 samples không ổn định; báo cáo n, error rate và latency conditional on success riêng.

## 31. Tỷ lệ lỗi, mẫu số và confidence interval

Với \(n\) attempts được phân loại hợp lệ, \(x\) failures theo tiêu chí định nghĩa trước:

\[
\widehat p=x/n.
\]

Ví dụ **7 failures trên 100 attempts** là 7% trong nhóm probe. Nếu là các Bernoulli trials độc lập cùng xác suất, khoảng tin cậy Wilson 95% hai phía xấp xỉ **3,4%–13,8%**. Trong thực tế lỗi mạng có burst, time-of-day và backend correlation khiến CI theo độc lập có thể quá hẹp.

### 31.1. Ba mẫu số

- **Scheduled slots**: tất cả mốc được lên lịch, bao gồm skipped.
- **Executed attempts**: lệnh thật sự bắt đầu.
- **Classified attempts**: kết quả success/fail đủ dữ liệu.

Ví dụ 180 slots, 170 executed, 160 classified, 10 tool errors và 10 skipped slots. Nếu 8 failures trong 160 classified, tỷ lệ failure của **mẫu được phân loại** là 5%. Không báo 8/180 là failure rate của users. Ghi missingness và lý do dừng.

### 31.2. Confidence interval không chữa selection bias

Probes chỉ từ node khỏe, giờ thấp điểm hoặc endpoint `/health` không đại diện user path có thể có CI đẹp nhưng sai phạm vi. Muốn suy rộng cần sampling frame theo nodes, regions, backends, time windows, user class và authentication. Đừng tăng requests để che sampling bias.


## 32. Burst analysis: thất bại nối tiếp và tính liên tục

Tỷ lệ trung bình có thể che outage: 6 lỗi **liên tiếp** trong 60 lần đo tạo trải nghiệm khác 6 lỗi rải rác. Cần giữ **thứ tự thời gian thật**, không chỉ sort theo attempt ID nếu probes chạy song song hoặc scheduler bị trễ.

Các chỉ số phụ:
 
1. **Failure run length:** số kết quả fail liên tiếp trong các attempts đã phân loại, kèm khoảng thời gian thực.
2. **Time to recovery:** thời điểm từ failure đầu tiên của một episode tới mốc hồi phục đã định; phải ghi quy tắc “hồi phục” (ví dụ 3 success liên tiếp).
3. **Failure episodes per hour:** nhóm failures theo gap đã định trước, tránh gộp các vụ riêng.
4. **Time coverage:** những khoảng không có probes, scheduler skipped slots, collector errors.
5. **Peer/backend concentration:** failures theo `remote_ip`, AZ/zone hoặc LB upstream host.
6. **Lag theo event:** thất bại xảy ra bao lâu trước/sau BGP flap, deploy, DNS TTL, key rotation.

```text
09:14:50 attempt 101 success 0.12s peer A
09:15:00 attempt 102 fail    tcp connect timeout
09:15:10 attempt 103 fail    tcp connect timeout
09:15:20 attempt 104 fail    tcp connect timeout
09:15:30 attempt 105 success 0.13s peer A
09:15:31 event: gateway B route update complete
```

Sự kiện `09:15:31` **không tự chứng minh** nó đã khắc phục sự cố tại `09:15:30`. Clock skew, pipeline delay và những route changes trước đó có thể thay thứ tự. Điều tra causal chain thay vì gắn nhãn vì gần timestamp.

## 33. Điều tra giả thuyết bằng đối chứng, không chỉ tương quan

Nếu kết quả lỗi tập trung khi backend IP = B:
 
- B có thật sự nhận request không, có trả lỗi không?
- Có bao nhiêu requests tới A/B **trong cùng phút, cùng source**?
- B có bị chọn vào giờ peak hay chỉ nằm ở một region có network loss?
- IP B có certificate khác, DNS TTL khác, route khác?
- Proxy/sidecar có retry sang A sau khi B fail khiến client thấy 200?
- B có request IDs trong backend logs hoặc network capture, và A có traffic đối chứng?
 
**Thiết kế test bác bỏ:** giữ nguyên Host/SNI, method/path, source, time, auth context; thay **một biến** được phép như backend IP. Nếu không được phép bypass LB/mesh, dùng **traffic logs có upstream_host** để phân tích thay vì tự tạo direct-to-pod traffic.

Đừng dùng “failures có sau deploy” làm root cause nếu lúc đó BGP flap/CA rotation cũng xảy ra. Tạo event timeline với **mốc có độ tin cậy** và thu evidence ở chặng gần nguyên nhân nhất.

## 34. Kích hoạt bắt gói khi lỗi xuất hiện mà không bắt vô hạn

Một chiến lược an toàn (cần approval nếu trên production):
 
1. Đặt trigger cố định: ví dụ 2 timeouts trong 3 attempts, hoặc proxy `UF` tăng khi new connections fail.
2. Snapshot route/DNS/peer, source node, relevant proxy logs và counters (read-only).
3. Chạy **bounded capture** đúng interface/5-tuple: max duration 12 giây, max 50 packets, snaplen 160.
4. Ghi `capture_start/end_utc`, interface, filter, packet drops, offload flags, timestamp precision.
5. Thu packet ở **hai phía** khi có thể, nếu một bên thiếu quyền ghi unknown/owner.
6. Kết thúc capture/debug và giữ bản đã redact theo retention.

```bash
# Ví dụ một trace ngắn trong lab; không tự áp filter cho production khác.
sudo timeout -s INT 12s tcpdump -i eth0 -nn -s 160 -c 50 \
  'host 198.51.100.20 and tcp port 443'
```

Packet pcap trên TLS/IPsec thường không hiển thị HTTP payload. “Không thấy SYN-ACK” ở một capture chưa kết luận peer không trả: kiểm capture filter, interface, kernel drop count, NAT/tunnel path và clock trước. Không dùng unlimited full-packet capture có thể thu token/cookie/PII.

## 35. Log điều kiện bằng context revision, không dump mọi giây

Chụp full `ip route show`, `kubectl get pods`, `ss` hoặc firewall rules trước mỗi HTTP attempt có thể tạo overhead và high-cardinality logs. Thay bằng:
 
- **Run start:** snapshot `ctx-001`: source identity, tool versions, resolver/proxy, route/VRF, workload version, sampling plan và clock sync.
- **Per attempt:** log `context_revision`, actual peer IP, ip family, status/exit code, stage/timings.
- **When changed:** snapshot `ctx-002` khi phát hiện DNS answer/route/backend/pod revision đổi.
- **Unknown context:** ghi `ctx-stale` hoặc null và lý do thiếu; không dùng snapshot cũ như state mới.
 
Một run có thể tạo 180 attempts nhưng chỉ 4 context revisions, đủ để nhóm lỗi theo mạng/policy version nếu revisions được ghi đúng lúc. Điều này **không bảo đảm** bối cảnh không đổi giữa hai lần snapshot; cần event telemetry hoặc nêu giới hạn temporal resolution.

### 35.1. Lưu nguyên nhân “not measured”

| Field | Giá trị hợp lệ | Không nên ghi |
| --- | --- | --- |
| `dns_answer` | `10.96.5.17`, `null`, `unknown` | 0.0.0.0 khi chưa đo |
| `http_status` | 200, 503, null | 500 cho TCP timeout |
| `tls_duration` | duration nếu có handshake mới, null | 0 ms cho reused connection |
| `packet_seen` | true/false/**unknown coverage** | false khi capture không chạy |
| `remote_ip` | IP thực được quan sát, null | Service VIP dự kiến khi chưa có |
| `capture_dropped` | Counter có nguồn/epoch, null | 0 nếu tool không báo |
| `clock_sync` | synchronized/degraded/unknown | “NTP OK” nếu chỉ thấy giờ đúng một lần |

## 36. Timestamps phân tán: đừng đảo thứ tự vì lệch đồng hồ

Một client có wall-clock nhanh hơn server 500 ms và central log pipeline trễ 3 giây. Nếu sort by ingestion time hoặc timestamps mà không có offset, server có thể “trả phản hồi trước khi client gửi”. Những mốc khác nhau:
 
| Mốc | Dùng để làm gì | Hạn chế |
| --- | --- | --- |
| Client event timestamp | Khi client bắt đầu request | Theo clock client |
| Server event timestamp | Khi server nhận/xử lý | Theo clock server |
| Ingestion timestamp | Khi log tới collector | Batching/transport delay |
| Monotonic duration | Elapsed time trong một process | Không trực tiếp đối chiếu epoch process khác |
| Packet capture timestamp | Packet quan sát tại interface | Host clock và capture engine |
 
Để nối sự kiện, dùng request ID/trace IDs/connection 5-tuple, TCP sequence, same-process durations và clock-offset estimates. Nếu chỉ biết ±1s alignment, kết luận “cùng cửa sổ một giây”, không giả chính xác đến microseconds. Với TLS 1.3, packet capture không tự nhìn thấy toàn bộ certificate/HTTP; phải dùng TLS/app logs.



## 37. Tình huống A — DNS trả luân phiên một IP lỗi

**Báo cáo:** khoảng 10% HTTPS requests fail, nhưng ping Service VIP và một lần `curl` đều thành công.

**Thiết kế phép thử:** 2 source Pods, mỗi Pod gửi tối đa 60 GETs read-only với gap 10 giây và timeout 5 giây, không retries; ghi DNS A/AAAA theo cửa sổ, `remote_ip` thực, URL Host/SNI, HTTP status và latency. Đồng thời dùng LB access logs để biết upstream backend, không bypass production gateway.

**Dữ liệu mô phỏng:**
 
```text
remote_ip=198.51.100.21: 52 attempts, 52 HTTP 200
remote_ip=198.51.100.22:  8 attempts,  8 TCP connect timeouts
DNS answers: both IPs in A RRset; cache behavior varies per Pod
```

**Kết luận có giới hạn:** failure **tập trung vào peer IP B**, gợi ý node/path/firewall của B, không tự chứng minh DNS server sai. Nếu DNS trả B như một endpoint khỏe trên danh sách, vấn đề có thể là health selection hoặc peer path. Đối chiếu TCP SYN at source, ingress B, LB health and backend logs. Nếu một source có proxy, `remote_ip` có thể là proxy; cần xác minh thực sự định danh backend nào trước khi kết luận.

**Bẫy thiết kế:** chỉ query `dig` mỗi lần nhưng `curl` dùng cached connection tới A sẽ không kiểm IP B; phải ghi actual peer của attempt.

## 38. Tình huống B — IPv6 fail nhưng Happy Eyeballs che lỗi

**Báo cáo:** người dùng đôi lúc bị delay thêm 1–2 giây, cuối cùng HTTP 200. Một số apps dùng IPv6-preferred, apps khác không.

**Thiết kế:** từ cùng source node/time window, làm một số ít probes `curl -4` và `curl -6` với cùng hostname/SSL verification; ghi A/AAAA answer, family, connect time, TCP retransmit, route lookup per family. Lấy thụ động app timings để so client implementations.

```text
IPv4: 30/30 success, median connect 15ms
IPv6: 12/30 connect timeout, 18/30 success
Default dual stack: 30/30 HTTP 200, 12 runs >1s
```

**Diễn giải:** IPv6 path có vấn đề đáng điều tra, dù dual-stack requests thành công nhờ fallback. Không suy chính xác implementation của Happy Eyeballs từ tổng duration; cần trace/address family selection. Không tắt IPv6 trên toàn production để “fix” nếu IPv6 path được yêu cầu; giao owner kiểm IPv6 route/ACL/PMTUD.

## 39. Tình huống C — Burst 20 giây sau BGP route flap

**Báo cáo:** cứ vài giờ người dùng thấy liên tiếp 2–4 connection timeouts.

**Thiết kế:** probe nhẹ 10 giây/lần trong cửa sổ có approval, gắn route event logs từ gateways và BGP/BFD telemetry; thu source/dest IP family và return route snapshots. Đặt event-trigger packet metadata capture tối đa 12 giây ở hai gateways nếu được phép.

```text
09:15:00 BFD down
09:15:03 A FIB switched to backup
09:15:05 attempt 18 connect timeout
09:15:15 attempt 19 connect timeout
09:15:18 B return FIB switched to backup
09:15:25 attempt 20 HTTP 200
```

**Diễn giải:** các failures trùng khoảng **forward/return convergence mismatch**; nhưng chưa chứng minh packet bị drop bởi thiết bị nào nếu không có two-end capture/ACL log. Không thay BGP metric/hold-down theo đoán; owner đưa ra route timeline và thay đổi được kiểm soát.

**Bẫy:** đo `ip route get` một lần lúc 09:15:30 rồi ghi “đã vào backup từ đầu” là hindsight bias.

## 40. Tình huống D — Một backend LB trả TLS chain cũ sau rotation

**Báo cáo:** sau certificate renewal, Java PKIX fail ngẫu nhiên dù `curl` trên laptop OK.

**Thiết kế:** không tạo hàng trăm handshakes nếu chưa được phép. Thu passive Java SSLHandshakeException có timestamps, peer IP/SNI, JDK/runtime, TLS provider, new-vs-pooled connections; từ đúng source container dùng `keytool`/`openssl s_client` read-only có giới hạn tới từng peer được owner phê duyệt.

```text
Backend A, certificate serial 0A2: 30 new handshakes, 30 success
Backend B, certificate serial 098: 12 new handshakes, 12 PKIX fail
Pooled connections created pre-rotation: still process HTTP 200
```

**Diễn giải:** per-backend certificate chain drift/rollout là giả thuyết mạnh. Cần so served intermediates, actual truststore/SNI/chain và LB config. Không import leaf cũ để "chữa" hoặc tắt hostname verification. Probe dùng keepalive có thể không tạo new handshake nên bỏ lỡ failure.

## 41. Tình huống E — MTU black hole chỉ xuất hiện với response lớn

**Báo cáo:** GET `/health` luôn 200, nhưng download ~200 KiB qua VPN thỉnh thoảng treo.

**Thiết kế:** không tải file lớn lặp trên production. Thu thụ động per-request sizes, TCP MSS/retransmission, tunnel MTU/ESP overhead và ICMPv4 Fragmentation Needed/ICMPv6 Packet Too Big. Nếu owner có lab/endpoint tải nhỏ an toàn, chọn **một số ít kích thước** được duyệt để kiểm ngưỡng.

**Bằng chứng giả định:** 25 responses dưới 1 KiB đều tốt; 8/12 responses trên 64 KiB timeout khi active path=IPsec backup; TCP data retransmits, ICMP PTB không tới sender theo firewall log.

**Diễn giải:** tương quan theo size và backup path phù hợp **PMTUD/MTU issue**, không phải DNS. Cần xác minh actual packet sizes/PMTU, app streaming/queue và path. Không chỉnh MSS/MTU toàn cluster theo một điểm đo hoặc tăng load để ép thất bại.

## 42. Tình huống F — New TCP fail, pooled HTTP/2 tốt

**Báo cáo:** API dùng long-lived gRPC connections chạy ổn, nhưng một số new clients không thiết lập được session.

**Thiết kế:** phân hai cohorts **new connection** và **existing connection**, cùng source/backend/time; ghi TCP SYN outcomes, TLS handshake, conntrack insert_failed, NAT port allocation, client pool age và retries. Không mở quá nhiều new connections trong test.

```text
Pooled HTTP/2 streams: 40/40 success
New TLS connections: 7/25 fail on TCP SYN timeout
Gateway conntrack insert_failed counter: increases in same window
```

**Diễn giải:** nghi state/resource áp dụng cho **new flows** (conntrack/SYN backlog/NAT port pressure), nhưng counter aggregate cần gắn đúng gateway/epoch và flow trước khi kết luận. Việc giảm keepalive hoặc restart all clients để test có thể khuếch đại outage.

## 43. Tình huống G — DNS TTL và cache đồng pha với cron

**Báo cáo:** gần đầu mỗi phút user báo timeout ngắn, nhưng probe mỗi phút luôn 200.

**Thiết kế:** ghi `scheduled_at` và `actual_start`, dùng jitter nhẹ (được duyệt) quanh 10 giây, thu resolver answer/TTL và backend selection. Đối chiếu với cron update `hh:mm:30` và DNS refresh behavior. Không ép flush DNS caches để tái hiện production.

**Dữ liệu:** probe fixed chạy mỗi phút `:00`, tất cả 200; passive app metrics cho thấy timeout ở `:30–:35`; jittered probes bắt được 3 failures trong cùng cửa sổ; DNS logs cho thấy resolver refresh/answer đổi.

**Diễn giải:** thiết kế fixed schedule bị **aliasing**. Cần kiểm DNS backend/route/time correlation trước khi nói DNS refresh gây lỗi. Không được biến “phát hiện khi jitter” thành “jitter gây lỗi”.

## 44. Tình huống H — Source node chỉ lỗi khi Wi-Fi roaming

**Báo cáo:** nhân viên trên laptop gặp reconnect liên tục nhưng kiểm từ máy chủ DC không tái hiện.

**Thiết kế:** chọn probe nhẹ từ chính laptop với permission, ghi Wi-Fi SSID/BSSID, RSSI/roaming events, DHCP/IPv4/IPv6, local gateway RTT, DNS and HTTPS timing; đặt đối chứng từ một laptop cùng mạng và một nguồn wired. Không scan wireless channels hoặc gửi packets công suất cao.

**Dữ liệu:** 6 TCP timeouts trong 80 probes; 5 xảy ra trong ±3 giây của BSSID change; gateway ICMP và Wi-Fi adapter logs ghi 2–3 giây disassociation; wired laptop cùng thời điểm tốt.

**Diễn giải:** có bằng chứng kết nối Wi-Fi/access roaming góp phần lỗi, nhưng còn kiểm captive portal/DHCP renewal/VPN rekey/proxy settings. Không kết luận AP Y là root cause chỉ từ cùng timestamp nếu hệ thống đồng hồ lệch.



## 45. Tình huống I — Deploy rolling khiến EndpointSlice đổi đúng lúc timeout

**Báo cáo:** trong 3 phút deploy, lỗi 503 hoặc connect timeout tăng ngắn rồi hết.

**Thiết kế:** ghi Pod/deployment revision, readiness and EndpointSlice events, per-request backend IP, source node, proxy routing config/health counters và request IDs. Dùng passive logs chính; nếu active test được phép, thử read-only GET ở tần suất thấp cùng trước/trong/sau rollout.

```text
10:02:10 deployment begins, Pod v1 terminating
10:02:12 EndpointSlice ready=false for v1
10:02:13 source proxy on worker-a still chooses old endpoint
10:02:13–10:02:18 six requests: 503 UF
10:02:19 proxy endpoint update acknowledged
10:02:20 requests: 200 via v2
```

**Diễn giải:** nghi **endpoint programming/route sync lag** hoặc termination/drain race, cần chứng minh proxy thực chọn endpoint đã removed và backend/proxy state. Không sửa Service selectors hoặc restart toàn mesh nếu chưa có xDS/EndpointSlice timeline. “Deployment cùng lúc lỗi” chưa tự là nhân quả khi có hạ tầng đổi cùng lúc.

## 46. Tình huống J — HTTP 503 do chính phép thử làm quá tải rate limit

**Báo cáo:** ban đầu các probes tốt, sau tăng từ 1/min lên 10/s xuất hiện 429 rồi 503; người dùng thực trước đó không báo lỗi.

**Thiết kế:** dừng ngay synthetic load, lưu schedule/config đã thay, request rate/429/WAF rule counters, so production error rate và server queue. **Không tái tạo bằng flood**.

**Diễn giải:** chính test trở thành **nguồn gây nhiễu** hoặc làm hỏng hệ thống. 429 có thể là response **đúng policy**, không phải network failure. Bài học: quy tắc dừng, max concurrency và sum-of-all-probes budget phải có trước; khi phát hiện effect of observation, đánh dấu run invalid/suspect.

## 47. Tình huống K — VPN site-to-site rekey và packet loss ngắn

**Báo cáo:** khoảng mỗi giờ có vài gRPC deadline exceeded cho chỉ một site.

**Thiết kế:** từ app client site A và đối chứng site B chạy telemetry nhẹ, ghi tunnel peer/CHILD SA SPI, DPD/rekey events, encrypted/decrypted packet counters per SA epoch, route/BGP events và app deadlines. Không reset SA để “có bằng chứng”.

**Dataset:** failures từ site A xảy ra 4–7 giây quanh SA rekey; site B không fail. A tunnel counters chuyển sang SPI mới, B decrypt lag hoặc replay errors tăng cùng window; app TCP retransmits.

**Diễn giải:** có bằng chứng rekey/data-plane transition **liên quan**, nhưng phải loại đường về/asymmetry, sampling gap và counter epoch differences. Không trừ counters qua SPI rekey rồi gọi packet loss định lượng; so **cùng SA epoch** và per-flow trace.

## 48. Tình huống L — Giờ cao điểm: app backend chậm, TCP vẫn tốt

**Báo cáo:** HTTPS occasionally 504 sau 8 giây, trong khi `ping` không mất gói.

**Thiết kế:** synthetic GET đọc-only nhẹ với client timing stages, cộng passive app request traces, upstream proxy timeouts, JVM GC, worker queues, DB pool wait time và CPU. Đo giờ thấp điểm/cao điểm và đúng backend ID; không thêm stress load.

```text
Successful request: DNS 2ms, TCP 10ms, TLS 22ms, TTFB 100ms
Failed request:    DNS 2ms, TCP 11ms, TLS 25ms, TTFB not received, total 8s
Proxy: upstream request timeout; DB pool wait peaked at 7s
```

**Diễn giải:** packet transport/connect and TLS phases ổn trong dataset, **backend queue/DB** là hướng ưu tiên. Tuy nhiên nếu lỗi backend gọi downstream dependency qua mạng khác, phải khoanh **flow mới** đó. Không suy HTTP 504 do WAN chỉ dựa vào mã status.

## 49. Tình huống M — Mất log đúng lúc lỗi: survivorship bias

**Báo cáo:** thống kê chỉ thấy 2 failures trong 100 CSV records, nhưng users ghi nhiều timeout hơn.

**Thiết kế:** kiểm script scheduled slots, actual attempts, collector CPU/disc/permission, buffer flush and log pipeline drops. Ghi separate `collector_error` và `skipped_due_to_previous_attempt` records, không chỉ successful command outputs.

**Dataset:** 120 scheduled slots; 100 completed CSV rows; 12 attempts không ghi vì script killed khi timeout, 8 skipped do backpressure. Tính 2/100 = 2% **trên records có được**, không đại diện 120 slots.

**Diễn giải:** không biết số failures thật của 20 slots/attempts thiếu. Trước khi kết luận “tỷ lệ lỗi 2%”, sửa **hệ thống đo** trong lab hoặc dựa passive app telemetry; không biến missing thành success.

## 50. Tình huống N — HTTP/2 multiplex và retries che lỗi backend

**Báo cáo:** client logs ghi 100 requests, tất cả 200, trong khi gateway upstream 5xx counter tăng 40.

**Thiết kế:** đọc request IDs, upstream request attempt count/retry reasons, response origin, backend host/zone và pooling; không assume một request = một TCP connection. Đặt controlled read-only synthetic client không retry (nếu cần) làm đối chứng với app có retries.

**Dữ liệu:** 100 downstream requests, 140 upstream attempts do 40 retries, 40 upstream 503 nhưng cuối cùng 100 HTTP 200. Những backend requests vẫn có thể tạo side effects nếu method không idempotent.

**Diễn giải:** **downstream user success** và **upstream instability/retry amplification** có thể đồng thời đúng. Không cộng upstream 5xx như 40 user-visible failures; cũng không nói hệ thống hoàn toàn khỏe vì retries làm tăng load/latency.

## 51. Tình huống O — Container node conntrack đầy theo cụm

**Báo cáo:** chỉ các Pods trên worker-a bị connect timeout mỗi khi batch job chạy, worker-b không bị.

**Thiết kế:** đồng thời lấy lightweight measurements từ A và B, conntrack `count/max` snapshots, `insert_failed`/drop counters theo đúng node/epoch, host qdisc/NIC and SYN outcomes, container/Pod version. Nếu dùng managed CNI/eBPF CT, đọc counters tương ứng, không giả Linux nf_conntrack phản ánh toàn bộ traffic.

**Dữ liệu:** 8/80 new TCP attempts fail trên worker-a đúng lúc CT insert_failed tăng; worker-b 0/80; existing TCP streams ở A vẫn truyền data.

**Diễn giải:** **new-flow state exhaustion** là giả thuyết mạnh, cần firewall/kernel flow counters and packet evidence. Không `conntrack -F` hoặc tăng max conntrack theo đoán: có thể ảnh hưởng cả host, memory và tenants.

## 52. Tình huống P — Scheduled probe lệch đồng hồ nên chẩn đoán sai

**Báo cáo:** client attempt log lúc 09:10:00.500, backend log ghi request 09:09:59.900; nhóm kết luận backend log là request cũ, request mới không tới.

**Thiết kế:** thu NTP/chrony status, client/server clock offset estimate, request ID/trace ID và TCP 5-tuple; đo elapsed time với process monotonic clock, không dùng cross-host wall-clock subtraction để tính one-way latency.

**Dữ liệu:** client clock nhanh +700 ms, server clock chậm −100 ms, cùng request ID ở cả hai logs; centralized ingestion trễ 2 giây.

**Diễn giải:** backend có thể đã nhận đúng request; thứ tự timestamps tuyệt đối bị **clock skew** làm đảo. Không lập incident “backend không nhận” chỉ vì timestamp order. Report correlation với uncertainty interval, và owner time sync xử lý clock drift nếu vượt chuẩn vận hành.

### 52.1. Tóm tắt 16 tình huống A–P

| Ca | Lỗi/hiện tượng chính | Thứ phải ghi trong test lặp |
| --- | --- | --- |
| A | Một IP DNS/LB lỗi | A/AAAA answers, actual peer IP, backend |
| B | IPv6 lỗi, fallback IPv4 | Family, connect time, AAAA, route |
| C | Route/BGP failover ngắn | UTC event, FIB hai chiều, packet |
| D | Cert rotation lệch replica | SNI, cert serial/chain, new connections |
| E | MTU/PMTUD theo payload | Size, active path, TCP retransmit/PTB |
| F | Conntrack/new TCP lỗi | New vs pooled, CT errors, SYN |
| G | Lịch cố định bỏ lỡ burst | Scheduled/actual, jitter, cron/DNS TTL |
| H | Wi-Fi roaming | SSID/BSSID, source/clock, WLAN logs |
| I | Deploy/EndpointSlice đổi | Revision, endpoint readiness, proxy sync |
| J | Probe gây rate limit | Rate budget, 429/WAF, stop reason |
| K | IPsec rekey | SPI/counter epoch, clocks, app errors |
| L | Backend queue cao | DNS/TCP/TLS/TTFB, app traces |
| M | Log mất dữ liệu | Scheduled/executed/classified denominator |
| N | Retries che upstream 503 | Client/downstream vs upstream attempts |
| O | Host conntrack pressure | Source node, new flows, CT insert_failed |
| P | Clock skew | UTC offsets, trace IDs, monotonic elapsed |



## 53. Lab tổng hợp: thiết kế và phân tích phép kiểm tra lặp

### 53.1. Mục tiêu và giới hạn

**Bài tập không yêu cầu truy cập production.** Dữ liệu dưới đây giả lập một dịch vụ `payments` có hai backends. Người học được cấp một endpoint `GET /health` **read-only** trong môi trường lab; không tạo payment/order, không dùng production credentials, không sửa DNS/route hoặc load balancer để “ép lỗi”.

Mục tiêu:
 
1. Đăng ký một run trước khi biết outcome.
2. Lấy mẫu theo lịch có giới hạn và ghi actual start/stop.
3. Ghi **điều kiện**: source node, IP family, DNS answer, actual peer, proxy, backend version, run context revision.
4. Phân biệt HTTP 200, HTTP 503, TCP timeout và lỗi collector.
5. Xác định **tỷ lệ lỗi theo backend và theo thời gian**, không gộp thiếu dữ liệu thành success.
6. Đối chứng với proxy/route logs, nêu giả thuyết và giới hạn.
7. Viết báo cáo cho owner có thể tái hiện phép đo mà không phải đoán.

### 53.2. Topology giả lập

```mermaid
flowchart LR
    A["Source checkout<br/>worker-a"] --> D["DNS payments.svc"]
    D --> L["Service VIP / gateway"]
    L --> B1["Backend v2-A<br/>10.244.8.17"]
    L --> B2["Backend v2-B<br/>10.244.9.31"]
    W["Source checkout<br/>worker-b"] --> D
    L -. "logs include upstream_host" .-> O["Observability"]
```

Cả A/B đều chạy TCP/443, certificate/host validation bình thường theo thiết kế. Nếu traffic đi qua mesh sidecar/ingress, `remote_ip` của client có thể là gateway/Service VIP; **backend host** phải lấy từ proxy `upstream_host` hoặc traces. Trước khi phân tích, phân biệt `remote_ip` với `upstream_host`.

### 53.3. Run manifest mẫu

```text
run_id=IF-LAB-20261208-01
window=2026-12-08T09:00:00Z..09:05:00Z
source=checkout on worker-a
target=payments.shop.svc.cluster.local:443
method=GET /health; approved read-only; expected HTTP 200
expected family=IPv4; proxy=mesh sidecar
schedule=fixed 10s planned slots, max 30 slots
connect_timeout=2s; max_total_timeout=5s; retries=0
concurrency=1; no redirects; no cache bypass; request ID per slot
context revision=ctx-001; app version=checkout-v7
log schema=one row per scheduled slot, including skips/errors
stop_on=max_slots,owner_request,429,resource_budget
```

Để **mô phỏng kết quả** không cần thực thi 30 requests thật. Nếu muốn chạy trên lab được phép, dùng công cụ phù hợp trong mục 27/28 và hiểu rằng script “gap-after-completion” **khác lịch fixed slots** ở manifest này. Không đánh đồng chúng trong báo cáo.

### 53.4. Dataset A — 12 attempts, có HTTP lỗi và TCP timeout

```csv
attempt,start_utc,source,backend,ip_family,exit_code,http_status,tcp_s,total_s,result
1,2026-12-08T09:00:00Z,worker-a,A,ipv4,0,200,0.016,0.145,success
2,2026-12-08T09:00:10Z,worker-a,B,ipv4,0,503,0.015,0.080,fail
3,2026-12-08T09:00:20Z,worker-a,A,ipv4,0,200,0.017,0.152,success
4,2026-12-08T09:00:30Z,worker-a,B,ipv4,28,, ,2.001,fail
5,2026-12-08T09:00:40Z,worker-a,A,ipv4,0,200,0.014,0.144,success
6,2026-12-08T09:00:50Z,worker-a,B,ipv4,0,503,0.017,0.079,fail
7,2026-12-08T09:01:00Z,worker-a,A,ipv4,0,200,0.016,0.149,success
8,2026-12-08T09:01:10Z,worker-a,B,ipv4,0,200,0.016,0.160,success
9,2026-12-08T09:01:20Z,worker-a,A,ipv4,0,200,0.014,0.143,success
10,2026-12-08T09:01:30Z,worker-a,B,ipv4,0,503,0.014,0.078,fail
11,2026-12-08T09:01:40Z,worker-a,A,ipv4,0,200,0.015,0.148,success
12,2026-12-08T09:01:50Z,worker-a,B,ipv4,0,200,0.016,0.158,success
```

**Chú ý chủ đích:** dòng 4 có `exit_code=28` và `http_status` rỗng; `tcp_s` không có dữ liệu, không mặc định connect time 0. Trong CSV minh họa có một ô chứa dấu cách; trong dữ liệu thật cần chuẩn hóa thành rỗng hoặc null và kiểm schema. Các upstream host A/B được cho sẵn ở lab; một kết nối TCP timeout có thể chưa chọn backend, nên dòng 4 `backend=B` là **assignment dự kiến theo proxy route log/attempt**, chưa chứng minh B đã nhận packet.

### 53.5. Câu hỏi và lời giải Dataset A

**Câu 1. Có bao nhiêu attempts, failures và HTTP responses?**

Có 12 attempts; failures tại 2, 4, 6, 10 = **4/12 = 33,3% failure rate trong mẫu synthetic**. Trong đó 3 HTTP 503 (attempts 2, 6, 10) và 1 curl timeout (attempt 4). Có 11 attempts đã nhận HTTP response (HTTP 200 hoặc 503). Không gán timeout thành HTTP 503.

**Câu 2. Failures có liên hệ backend B không?**

6 attempts được gắn backend B, trong đó 4 failures và 2 successes; backend A có 6/6 success. Đây là **bất cân xứng mạnh trong mẫu nhỏ**, nhưng chưa khẳng định “backend B lỗi”: một HTTP 503 có thể do gateway tự sinh, và backend B của timeout là assignment chứ không phải packet ingress đã xác nhận. Cần `response_flags/details`, upstream host actual và backend log.

**Câu 3. `HTTP 503` có nghĩa TCP lỗi không?**

Không. Attempts 2, 6, 10 có `exit_code=0` và HTTP 503, chứng minh client đã nhận HTTP responder; phải xác định proxy-local 503 hay upstream app-generated 503. Attempt 4 có `exit=28`, chưa có HTTP; để gọi TCP connect timeout cần curl stderr/verbose sanitized hoặc packet evidence.

**Câu 4. Tại sao không gọi kết quả “user failure rate 33,3%”?**

Vì đây là **12 probes nhân tạo** từ worker-a, trong hai phút và cố tình xen kẽ A/B ở lab. Traffic user có thể có backend weighting, retries, auth, response paths khác. Hơn nữa mẫu quá nhỏ và không phân bố theo thời gian/nodes.

### 53.6. Dataset B — Cùng phút, nhiều sources

```text
09:05:00Z..09:10:00Z:
  worker-a → backend A: 30 attempts, 0 failures
  worker-a → backend B: 30 attempts, 8 failures
  worker-b → backend A: 30 attempts, 0 failures
  worker-b → backend B: 30 attempts, 1 failure

Backend B HTTP errors:
  worker-a: 6 local proxy 503 / 2 TCP timeouts
  worker-b: 1 backend HTTP 503
```

**Lời giải:** lỗi **khác nhau theo cả source và backend**, gợi ý một tương tác như source-node route/proxy/NetworkPolicy → backend B, chứ không đủ để tuyên bố B hoàn toàn hỏng. Muốn làm rõ, so source proxy config/logs ở worker-a vs worker-b, backend B ingress, return path/conntrack và telemetry theo đúng request IDs. Nếu hai sources chạy không đồng thời, còn time-of-day confounder.

### 53.7. Dataset C — Đồng hồ lệch và kết nối lại sau failover

```text
Client clock offset relative to UTC: +700ms (estimate ±100ms)
Gateway clock offset relative to UTC: -100ms (estimate ±50ms)

Client:
  09:10:02.700Z attempt 41: TCP connect timeout (monotonic elapsed 2000ms)
Gateway:
  09:10:01.950Z route changed private→VPN
  09:10:02.050Z incoming SYN forwarded (same flow tuple)
Server:
  09:10:02.100Z SYN received, SYN-ACK sent
Client:
  no SYN-ACK observed at its capture point
```

**Lời giải:** không thể tính one-way latency bằng chênh `09:10:02.100−09:10:02.700` vì đồng hồ lệch. Bằng chứng quan trọng: server **đã nhận SYN và phát SYN-ACK**, client không thấy reply tại điểm capture; khoanh **return path/NAT/state/firewall/route after failover** và xem gateway egress/peer capture. Không kết luận “server không nhận” chỉ vì log server có timestamp nhỏ hơn client.

### 53.8. Dataset D — Collector lỗi đúng lúc production outage

```text
Scheduled slots: 30
Started probes: 26
Received classified outcomes: 22
  successes: 19
  failures: 3
Collector errors: 4
Skipped due to prior slow attempt: 4
Observation time coverage: missing during peak traffic
```

**Lời giải:** failure rate trên **classified synthetic attempts** là `3/22≈13,6%`. Không báo 3/30 = 10% “tỉ lệ lỗi thực” và cũng không gọi 4 collector errors là network failures. Missingness trùng peak traffic có thể **không ngẫu nhiên**, nên mẫu còn có selection bias. Phải cải thiện collector/observability trong lab, tăng timeout công cụ **chỉ khi** được owner cho phép và không phá request budget.

### 53.9. Worksheet để giao cho người học

```text
RUN_ID:
Incident question / affected population:
Hypothesis H1/H2/H3 with predicted observations:
Expected source(s), IP family, route, proxy:
Approved target, method, side-effect assessment:
Scheduled slots vs executed vs classified counts:
Actual UTC start/end and timing precision:
Clock synchronization/offset uncertainty:
Expected HTTP status and app body contract:
Timeouts, retries, concurrency, redirects:
Per attempt: peer IP / response code / exit / timings:
Run context revisions (route/DNS/deploy/CA/proxy changes):
First failure / last failure / cluster length:
Two-sided packet/log evidence available or missing:
Competing explanations and counterexamples:
Request budget, stop reason and data retention:
Claim confidence and owner for next measurement:
```

### 53.10. Tiêu chí đạt của lab

Một báo cáo đạt phải:
 
1. Không đồng nhất timeout với HTTP 503.
2. Ghi đúng mẫu số và phân biệt classified/unknown/skipped.
3. Có actual UTC timestamp, nguồn/đích, peer/backend và connection mode.
4. Nhận diện H1 backend-dependent khác H2 source-dependent; không kết luận nhân quả từ tập nhỏ.
5. Nêu giới hạn của counter aggregate, proxy retry/HTTP 503 provenance và clock skew.
6. Đề xuất một phép đo **an toàn, có khả năng bác bỏ** cho giả thuyết còn mở.
7. Có stop rules, max time/requests, owner approval, retention và không bỏ TLS/security checks.



## 54. Bài tập tự kiểm tra có đáp án

### Bài 1 — Vì sao một lần `ping` thành công chưa kết luận mạng khỏe?

**Đáp án:** lỗi có thể gián đoạn, chỉ ảnh hưởng TCP/443 hoặc một backend/source và không xuất hiện đúng thời gian ping. Thiết kế phép thử cùng flow ứng dụng, lặp có giới hạn, ghi time/context và đối chứng.

### Bài 2 — Chọn đơn vị quan sát

Một lần `curl` có ba redirects và một retry do proxy. **Đáp án:** một client attempt chưa chắc một upstream request. Ghi client attempt ID, redirect/retry policy và upstream attempt count nếu biết; không dùng số lần backend log làm số client requests.

### Bài 3 — Scheduled slot khác actual start thế nào?

Attempt trước timeout 8 giây trong lịch 5 giây. **Đáp án:** scheduler có thể trễ/skip; phải ghi slot dự kiến và actual start. Không tạo backlog song song không giới hạn để “bù”.

### Bài 4 — Vì sao phải dùng UTC?

**Đáp án:** giúp ghép logs nhiều timezones và events. Vẫn cần clock sync/offset; UTC không tự bảo đảm các host đồng hồ khớp.

### Bài 5 — Monotonic clock dùng để làm gì?

**Đáp án:** đo elapsed duration trong cùng process ít bị wall-clock step. Không dùng monotonic timestamps của hai máy khác nhau như một common epoch.

### Bài 6 — Khi nào ghi `http_status=null`?

**Đáp án:** khi chưa nhận HTTP response, ví dụ connect timeout hoặc TLS failure. Không gán HTTP 500/503 khi thực tế server chưa trả status.

### Bài 7 — Curl exit code 0 nhưng HTTP 503

**Đáp án:** `curl` có thể coi vận chuyển HTTP response thành công. Theo hợp đồng chỉ 200 là success thì attempt này **app/http failure**, không phải TCP failure; cần log source của HTTP 503.

### Bài 8 — `time_connect=0` luôn là TCP cực nhanh?

**Đáp án:** không. Có thể field không được đo vì reuse, không hoàn tất connect, version/tool behavior. Ghi stage unknown/null nếu không có bằng chứng hợp lệ.

### Bài 9 — Mốc `time_appconnect`

**Đáp án:** thường là thời điểm TLS/app connect hoàn tất tính từ đầu curl attempt, không phải TLS-only duration. Nếu đã có new TCP và mốc hợp lệ, TLS duration có thể xấp xỉ `time_appconnect-time_connect`.

### Bài 10 — Vì sao không cộng DNS + TCP + TLS + TTFB + total?

**Đáp án:** đó thường là **các mốc tích lũy**, cộng sẽ đếm chồng thời gian. So các mốc hợp lệ theo cùng request.

### Bài 11 — `curl -4` tốt nhưng `-6` fail

**Đáp án:** nghi IPv6-specific DNS/routing/firewall/TLS path nếu IPv6 được hệ thống hỗ trợ. Nếu endpoint không có AAAA hoặc không yêu cầu IPv6, failure có thể expected; ghi contract và family.

### Bài 12 — DNS `SERVFAIL` khác `NXDOMAIN`?

**Đáp án:** `SERVFAIL` báo resolver thất bại xử lý; `NXDOMAIN` nói tên không tồn tại trong response view. DNS timeout là không nhận answer; ba outcome không nên gộp “DNS sai”.

### Bài 13 — `dig` trả IP mới nhưng app vẫn gọi IP cũ

**Đáp án:** app có thể cache DNS hoặc reuse TCP/TLS connection. Cần actual peer IP trong app/trace, resolver/cache behavior và connection age; `dig` không đại diện mọi stacks.

### Bài 14 — Nếu một backend có toàn bộ failures thì sao?

**Đáp án:** đó là correlation mạnh trong mẫu, nhưng xác minh actual upstream host, cùng time/source và counterexamples. Proxy có thể trả local 503 trước backend, nên phải xem response flags/details và backend logs.

### Bài 15 — Random jitter có ích gì?

**Đáp án:** giảm nguy cơ fixed sampling trùng pha với periodic error, nhưng không bảo đảm phát hiện lỗi hiếm. Vẫn ghi actual starts và giữ rate budget.

### Bài 16 — Lỗi xảy ra 5 giây ở `:30`, probe mỗi phút ở `:00`

**Đáp án:** fixed schedule có thể bỏ lỡ toàn bộ lỗi (temporal aliasing). Dùng jitter/đổi phase hoặc passive logs/event trigger thay vì khẳng định dịch vụ khỏe.

### Bài 17 — 100 probes không lỗi nghĩa failure rate = 0?

**Đáp án:** không. Nếu độc lập với p=1%, xác suất không bắt gặp lỗi sau 100 lần vẫn khoảng 36,6%. Không suy mọi thời điểm/nodes đều khỏe.

### Bài 18 — Phép tính xác suất phát hiện

Với p=1% độc lập, n=100, xác suất thấy ≥1 lỗi? **Đáp án:** \(1-(0{,}99)^{100}\approx63{,}4\%\); giả định độc lập/đồng xác suất cần được ghi rõ.

### Bài 19 — “Rule of three” áp dụng ra sao?

**Đáp án:** 0 failures/300 independent Bernoulli trials cho cận trên 95% một phía khoảng 3/300=1%. Không áp cho burst/correlated samples hoặc missingness.

### Bài 20 — 7 failures/100 probes

**Đáp án:** failure rate quan sát 7%; Wilson 95% xấp xỉ 3,4–13,8% nếu các Bernoulli trials độc lập/ổn định. Không gọi đó là toàn hệ thống nếu probes không đại diện user traffic.

### Bài 21 — 180 slots, 170 started, 160 classified, 8 classified failures

**Đáp án:** rate trong mẫu classified là 8/160=5%. Báo riêng 10 skips và 10 unknown/tool errors, không tự tính 8/180 là “user failure rate”.

### Bài 22 — Vì sao cần đối chứng cùng thời gian?

**Đáp án:** nếu worker-a đo 09:00 và worker-b 13:00, không tách được source-node effect khỏi traffic/time-of-day. Đo đồng thời trong ngân sách hoặc phân tầng rõ.

### Bài 23 — Một HTTP request có nhiều upstream attempts

**Đáp án:** retries/hedging có thể tạo nhiều backend logs với cùng ID. Ghi client/downstream vs proxy/upstream counters riêng; không double-count user failures.

### Bài 24 — HTTP 200, gRPC status = 14

**Đáp án:** gRPC vẫn UNAVAILABLE theo trailers; HTTP 200 không bảo đảm RPC thành công. Dùng gRPC-aware client/telemetry phù hợp.

### Bài 25 — 429 xuất hiện sau khi probe tăng tần suất

**Đáp án:** rate limit có thể bảo vệ hệ thống đúng chính sách, probe đã gây nhiễu. Dừng theo stop rule, ghi change in probe rate và WAF/proxy counters; không tăng concurrency để thắng rate limit.

### Bài 26 — Health endpoint 200 nhưng business transaction fail

**Đáp án:** health check có thể không kiểm dependencies/auth/tenant/large bodies. Giới hạn kết luận cho `/health`, dùng passive production traces cho business flows hoặc endpoint synthetic riêng đã phê duyệt.

### Bài 27 — New TLS sessions fail, existing HTTP/2 streams khỏe

**Đáp án:** nghi new connection path, cert rotation/mTLS, conntrack/NAT/SYN backlog; phân cohort theo connection age và collect peer/cert/context. Không phá pool trên production để tạo lỗi.

### Bài 28 — Server certificate chain khác nhau giữa replicas

**Đáp án:** ghi per-peer IP/SNI/cert serial/issuer/chain and JDK trust mode, không chỉ FQDN. Owner TLS terminator phải xác minh triển khai đồng nhất.

### Bài 29 — Small GET tốt, large response treo

**Đáp án:** nghi PMTU/MSS, fragmentation/ICMP PTB, queueing hoặc app streaming; cần size-correlated TCP traces. Không flood file download production để ép lỗi.

### Bài 30 — Failure trùng BGP flap

**Đáp án:** đây là giả thuyết cần kiểm: source/return FIB, route event order, two-point packets/ACL, clock offsets. Không tự đổi metric/BFD timer khi chưa có dữ liệu hai chiều.

### Bài 31 — Proxy `UF` tăng cùng connect timeouts

**Đáp án:** nghi upstream connection failure, nhưng `UF` counter aggregate có thể liên quan nhiều flows. Ghép request ID, upstream host, peer, timestamp, TCP capture và proxy logs.

### Bài 32 — Không thấy request trong backend log

**Đáp án:** có thể request chưa tới hoặc logging sampling/retention sai. Kiểm log coverage và proxy/packet evidence trước khi khẳng định network dropped packet.

### Bài 33 — Packet capture không thấy SYN-ACK

**Đáp án:** chỉ có nghĩa chưa quan sát ở điểm/hook/filter/cửa sổ đó. Kiểm capture drops/offload/interface/timestamps, kết hợp backend egress và return route.

### Bài 34 — Pcap báo `dropped by kernel=100`

**Đáp án:** thường chỉ phản ánh mất packet ở capture path, không tự là WAN loss. Giảm capture scope/overhead, xem kernel capture counters, đối chiếu two-end sequence.

### Bài 35 — Conntrack count thấp sau outage

**Đáp án:** gauge hiện tại không loại peak table full giữa probes. Kiểm time series/`insert_failed`/drop counters đúng node/epoch; không flush conntrack để test.

### Bài 36 — Collector bị kill khi timeout

**Đáp án:** có missing-not-at-random; failed attempts có thể biến mất khỏi log. Ghi slot/attempt outcome unknown, collector errors, stop reason, và không tính thiếu dữ liệu thành success.

### Bài 37 — Đồng hồ client nhanh +700 ms

**Đáp án:** không trừ client UTC và server UTC để tính one-way latency, cần clock offset estimate/request IDs/trace/tcp tuple và same-process monotonic timings.

### Bài 38 — Why log context revision?

**Đáp án:** tránh dump route/DNS/proxy state trên từng request nhưng vẫn biết thời điểm config/route/node/version thay. Nếu context snapshot stale phải ghi unknown thay vì mặc định không đổi.

### Bài 39 — Khi nào dừng đo?

**Đáp án:** max attempts/time, 429, overload/resource budget, credential exposure, unexpected side effects, owner request hoặc incident priority change. Log stop reason và skipped slots.

### Bài 40 — Sau owner fix, một run không có failures đủ chưa?

**Đáp án:** chưa. Cần so cùng source/target/Host/SNI/family/proxy/time/load, cả high-risk cohorts và negative security tests, error rates/latency, active vs pooled connections, remaining missingness và rollout/rollback. Kết luận chỉ trong điều kiện/cửa sổ được kiểm.



## 55. Câu hỏi thường gặp khi thiết kế kiểm tra lặp

### 55.1. Bao lâu kiểm tra một lần là đủ?

Không có một interval cố định cho mọi sự cố. Cần biết **lỗi kéo dài bao lâu, xảy ra theo chu kỳ nào, endpoint có chịu probe được không** và mức độ cần chứng minh. Lỗi 200 ms có thể không phù hợp với `curl` 10 giây/lần; dùng passive traces/high-resolution metrics hoặc event-triggered capture tốt hơn tạo hàng trăm request/s.

### 55.2. Nên chạy 24 giờ liên tục để bắt lỗi hiếm?

Chỉ khi có **approval, rate/impact budget, retention, stop rules và phương án vận hành**. Trong nhiều môi trường, telemetry của traffic thực và event-based sampling hiệu quả hơn một vòng `while true`, đồng thời ít làm méo hệ thống. Kết luận cho từng run phải ghi coverage và missed windows.

### 55.3. Không có lỗi trong 100 lần kiểm thử nghĩa là dịch vụ khỏe?

Không. Nếu mỗi lần độc lập có xác suất lỗi 1%, xác suất bỏ lỡ toàn bộ lỗi trong 100 lần vẫn khoảng 36,6%. Hơn nữa synthetic probes có thể không bao phủ production load, session reuse, node/backend/region và real-user transaction.

### 55.4. Có nên disable proxy/TLS verification để tách lỗi?

Không trên production khi không được owner/security cho phép. Bypass proxy/mesh hoặc certificate verification làm thay đường mạng và security contract; một kết quả “thành công” như vậy không chứng minh luồng thật khỏe. Ưu tiên metadata từ actual route/SSLContext/proxy logs và so đối chứng có kiểm soát.

### 55.5. Tôi nên lưu HTTP status hay tool exit code?

**Cả hai**, nhưng hiểu khác nhau: exit code phản ánh tool/protocol/connect error, HTTP status phản ánh HTTP responder. `curl exit=0, HTTP 503` vẫn là HTTP-level failure theo endpoint contract; `exit=28, status=null` chưa chứng minh server tạo HTTP status.

### 55.6. Thời gian `time_total` đủ khoanh TCP/TLS không?

Không. `time_total` cho tổng attempt, có thể gồm DNS, proxy, TCP, TLS, server processing, redirects/download. Dùng stage timestamps hợp lệ, connection reuse/retry metadata và server logs. Trừ mốc không hợp lệ sẽ tạo kết luận sai.

### 55.7. Vì sao cần cả scheduled và actual start?

Vì scheduler, CPU overload và previous timeouts làm probe **chạy lệch slot**. Nếu ghi mỗi attempt ID và giả mọi lần cách 10 giây, có thể chẩn đoán sai chu kỳ BGP/DNS/certificate rotation.

### 55.8. Có nên log DNS answer tại mỗi attempt?

Tùy mục tiêu và chi phí. Nếu nghi DNS theo thời gian, lưu answer/rcode/resolver của các probes thích hợp, nhưng `dig` có thể bypass app DNS caching. Ghi **actual peer IP** và context revision của resolver/TTL mới liên kết được với request thật.

### 55.9. Proxy retries có làm sai failure rate không?

Có thể: upstream attempts 503 vẫn xảy ra trong khi downstream request cuối cùng 200. Báo cáo **user-visible success** và **upstream error/retry amplification** riêng, không đếm double source/destination reporters.

### 55.10. Một probe 429 có nên được coi là lỗi mạng?

Thường đây là **HTTP rate limiting**, có thể là hành vi bảo vệ đúng theo policy. Nếu chính probe tăng tải khiến 429, nên dừng và đánh dấu experiment interference, không tiếp tục tăng rate để “vượt rate limit”.

### 55.11. Lúc lỗi không có packet trong `tcpdump` là packet mất ở đâu?

Chưa thể biết. Có thể packet đi interface/namespace khác, filter sai, capture đã drop, TLS/IPsec/middlebox rewrite, hoặc client chưa phát request. Hai-point captures và logs/counters xác nhận last-seen boundary tốt hơn absence ở một capture.

### 55.12. Timestamp UTC có loại hoàn toàn sai lệch đồng hồ?

Không. UTC là cách biểu diễn nhất quán, nhưng local wall clocks có thể lệch NTP/step; log ingestion delay còn gây đảo thứ tự. Ghi clock offset/uncertainty, dùng request ID và same-process monotonic duration.

### 55.13. Lỗi chỉ có ở người dùng nhưng synthetic probe không gặp?

Probe có thể khác nguồn/node, proxy, auth, URL/path, payload size, cache, request rate, backend selection hoặc connection pooling. Đối chiếu **mẫu đối chứng có cùng điều kiện** và passive user traces. Đừng phủ nhận sự cố vì một health endpoint trả 200.

### 55.14. Bao nhiêu logs là đủ kết luận nguyên nhân?

Không có số dòng cố định. Cần chuỗi chứng cứ hợp lý từ **attempt cụ thể → condition/peer → ranh giới hỏng → downstream logs/packet** và loại trừ giả thuyết cạnh tranh quan trọng. Một request ID correlated qua nhiều hops có thể giá trị hơn 10.000 dòng console không có source/time.

### 55.15. Khi nào chuyển việc sang chủ sở hữu khác?

Khi ranh giới được khoanh đủ rõ: DNS resolver, CNI/route, firewall, LB/proxy, TLS/PKI, app/JVM/DB hay Wi-Fi/VPN provider. Báo cáo **last observed point, next unknown, UTC, source/dest và phép đo cụ thể owner cần thực hiện**, không chuyển ticket chỉ ghi “mạng chập chờn”.

## 56. Mẫu báo cáo và bàn giao một thí nghiệm đo

Mẫu này giúp đồng nghiệp kiểm tra **đã đo cái gì, khi nào, trong điều kiện nào, có bỏ lỡ mẫu không, và nguyên nhân nào được hỗ trợ**:

```text
INCIDENT_ID / RUN_ID:
SERVICE_NAME=NETWORK_TROUBLESHOOTING
Problem statement / user impact / affected percentage:
Hypothesis H1/H2/H3 and predictions to falsify:
Approved scope, endpoint owner, change/control ticket:
Source workload/Pod/host, namespace, node, site, source IP:
Destination name, intended service/port/protocol and method/path:
Proxy/service mesh/egress settings, TLS/mTLS/SNI/ALPN:
DNS resolver/view and A/AAAA answers, actual peer IP family:
Expected backend/zone vs observed upstream host:
Run UTC start/end, timezone, clock sync/offset/uncertainty:
Tool name/version, command/flags (secrets redacted):
Scheduled cadence and jitter, actual attempt start/end:
Max attempts, max duration, timeout, retries, max concurrency:
Success criterion and stage-specific failure classification:
Scheduled slots / executed attempts / classified outcomes:
Success, HTTP errors, network errors, skipped, collector errors:
Confidence interval assumptions and sampling frame:
Run context revisions (routes, DNS, deployments, versions):
Result distribution by source/peer/family/backend/time window:
Latency p50/p95/p99 with n and treatment of timeouts:
Burst/episode times, consecutive failure lengths:
Backend/proxy logs/trace IDs and response provenance:
Packet capture points/filter/time/size/dropped counts:
BGP/BFD/NAT/conntrack/firewall/CPU/GC/queue event overlay:
Observed facts vs supported hypotheses vs counterexamples:
Missing telemetry, sample-selection bias, probe-induced effects:
Stop reason, data handling, retention and cleanup:
Owner of suspected boundary, next bounded measurement:
Approved fix/change ID, rollback and post-change validation:
Overall claim confidence and population/time limitations:
```

### 56.1. Ví dụ báo cáo đạt: lỗi phụ thuộc source và upstream

> “Run `IF-LAB-20261208-01` theo dõi HTTPS `GET /health` từ `worker-a` và `worker-b` qua Service `payments`, bắt đầu và kết thúc theo UTC, timeout tổng 5 giây, mỗi nguồn 60 attempts được phê duyệt. Trong 120 classified attempts, `worker-a→backend B` có 8/30 failures, `worker-b→B` có 1/30 failures, hai nhóm tới backend A đều 0/30. Source proxy logs gắn actual upstream host B với phần lớn errors; một số failures là proxy-local 503 còn một số là TCP timeout chưa đủ dữ liệu xác định stage. Như vậy có bằng chứng **source-path × backend interaction**, chưa chứng minh backend B hoặc firewall là nguyên nhân duy nhất. Cần owner mạng/mesh cung cấp read-only route/ACL/conntrack và captures hai đầu cho một flow lỗi; không thay Service selector hay disable TLS. Lưu ý sample là synthetic health endpoint trong cửa sổ này, không phải failure rate toàn bộ users.”

### 56.2. Báo cáo không đạt

> “Chạy `curl` 500 lần thì có 3 lỗi, vậy mạng 99,4% ổn. Restart gateway để thử.”

Sai vì không nêu nguồn, đích, thời điểm, success criterion, collector gaps, proxy retries, conditions, traffic impact/budget hay root cause. Tỷ lệ “99,4%” không đại diện hệ thống nếu chọn mẫu sai; restart gateway là thay đổi nguy hiểm có thể làm mất state.

### 56.3. Bàn giao theo ranh giới

| Ranh giới có bằng chứng | Owner | Bằng chứng tối thiểu |
| --- | --- | --- |
| DNS answer/rcode/TTL | DNS/platform | Resolver/source, A/AAAA, per-attempt answer/time |
| Source IPv4/IPv6 route | CNI/network | Source IP/VRF, FIB changes, captures |
| Gateway firewall/conntrack | Security/network | Tuple, rule/state, drop counters/epoch |
| LB/backend selection | Edge/platform/app | Upstream host, response flags, request ID |
| TLS chain/SNI/PKIX | PKI/gateway/Java team | SNI/SAN, chain, truststore runtime, cert timing |
| Wi-Fi roaming/DHCP | Workplace/network | BSSID/SSID, link events, traffic loss time |
| VPN/BGP failover | Hybrid network/ISP | Route events, SA/return path, two-end packets |
| JVM/DB queues | App/SRE | TCP/TLS success, TTFB, trace/GC/DB pool |
| Observability gaps | Telemetry/platform | Skipped/collector errors, time-sync/retention |

Nếu không được quyền xem bảng firewall hoặc DNS resolver logs, ghi rõ **UNKNOWN**, owner có thể thu hẹp thêm. Không tự cấp quyền, thay routes hay tắt policy để đạt báo cáo “đẹp”.

## 57. Checklist hoàn thành và nguyên tắc cuối

Một phép kiểm tra lặp cho **lỗi mạng gián đoạn** được thiết kế đầy đủ khi:

1. **Chốt triệu chứng và phạm vi:** nguồn, đích, protocol/port, business symptom, cohort ảnh hưởng và giả thuyết có thể kiểm chứng.
2. **Xác định đúng đơn vị attempt:** client attempt, connection, upstream retries và response outcome không bị đếm lẫn.
3. **Chốt endpoint và success contract** từ trước: read-only action, HTTP/gRPC result mong đợi, TLS hostname validation, timeout policy.
4. **Ghi run manifest trước outcomes:** owner, UTC window, max attempts/duration/concurrency, tool version và phương án cleanup.
5. **Ghi thời điểm mỗi attempt:** scheduled, actual start/end UTC và elapsed monotonic khi có; không trừ đồng hồ máy khác tùy tiện.
6. **Chụp context tương ứng:** source node/IP/namespace, resolver, A/AAAA, actual peer, family, route/VRF/proxy, backend, TLS/HTTP client mode.
7. **Thiết kế lịch đúng mục tiêu:** fixed interval/jitter/event trigger, đánh giá aliasing, xác suất bắt lỗi hiếm và overhead.
8. **Giới hạn tác động:** tổng request budget, timeouts, retry=0 trong synthetic lab, bounded concurrency, stop-on-429/overload.
9. **Tách outcome theo tầng:** DNS, IP/routing, TCP, TLS, HTTP/gRPC, user contract; không biến timeout thành HTTP code.
10. **Ghi kết quả thiếu dữ liệu:** skipped slots, collector errors, context stale, pcap drops; không tự coi unknown là success.
11. **Đối chứng đúng thời gian và traffic path:** source A/B, IPv4/IPv6, backend, new/pooled connection, off-peak/peak, payload size nếu được phép.
12. **Ghép logs/metrics/trace/capture:** request ID, upstream host, route events, packet boundary, backend response provenance.
13. **Đọc số liệu đúng:** counter vs gauge, retries vs client requests, rate/error ratio với mẫu số và sample coverage.
14. **Xem burst và latency tail:** failure run length, event windows, p95/p99 kèm sample n và timeout treatment.
15. **Không suy nhân quả từ correlation:** tìm phản ví dụ, clock skew, selection bias, workload/proxy changes và telemetry gaps.
16. **Không làm giảm an ninh:** không bypass TLS/mesh/firewall/PKI, không scan/flood production, không log token/password/PII.
17. **Kết luận theo bằng chứng:** last point observed, next boundary unknown, confidence, population/time limitations, đúng owner.
18. **Hậu kiểm sau thay đổi được duyệt:** so cùng conditions/run design, cả positive/negative security tests, source/backends/families và rollback, không chỉ một HTTP 200.

**Điểm cốt lõi:** một phép kiểm tra lặp chỉ có giá trị khi **mỗi attempt biết đã chạy vào lúc nào, từ đâu tới đâu, qua đường nào, trong điều kiện gì, kết quả thuộc lớp nào và có thể ghép với chứng cứ nào khác**. Không thấy lỗi không có nghĩa lỗi không tồn tại; thấy một lần timeout cũng chưa chứng minh mạng truyền tải hỏng. Với module **NETWORK_TROUBLESHOOTING**, hãy **thiết kế phép đo an toàn, giữ đúng UTC và context, tách DNS → IP/routing → TCP → TLS → HTTP, đối chứng và loại trừ giả thuyết**, rồi chỉ thay cấu hình khi đã có đủ bằng chứng và phê duyệt.
