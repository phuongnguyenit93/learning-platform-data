# Theo dõi độ trễ, lỗi và tài nguyên dưới tải đại diện sau thay đổi

Một sự cố mất kết nối HTTPS giữa ứng dụng tại trung tâm dữ liệu A và API ở vùng B vừa được khoanh vùng: route dự phòng sai hoặc firewall chặn chiều trả về. Nhóm vận hành đã áp dụng thay đổi được phê duyệt. Lúc 02:00, một lệnh `curl` trả HTTP 200 trong 80 ms, dashboard báo các Pod đã `Ready`. Liệu sự cố đã được khắc phục? Chưa chắc. Trong giờ làm việc, kết nối mới có thể hết cổng NAT, bảng conntrack đầy, queue trên gateway tăng và 2% request mất 4–8 giây dù health endpoint vẫn 200. Việc thay routing cũng có thể sửa lưu lượng A→B nhưng làm hỏng một nhóm clients IPv6 hoặc phiên mTLS còn tồn tại.

**Xác minh sau thay đổi** cần chứng minh đồng thời: **đường đi ứng dụng đúng**, **tỷ lệ lỗi và độ trễ đạt mục tiêu dưới tải đại diện**, **tài nguyên không tiến sát ngưỡng bão hòa**, **không có hồi quy ở những luồng liên quan**, và **có đủ thời gian quan sát để bắt lỗi theo chu kỳ**. Kết quả một phép thử ngắn khi ít tải chỉ là bằng chứng chức năng ban đầu; nó không thay cho hậu kiểm vận hành.

Bài thuộc chương **Khắc phục và xác minh** của module **NETWORK_TROUBLESHOOTING**. Người học thực hành xác định triệu chứng và phạm vi, kiểm theo thứ tự DNS → IP/routing → TCP → TLS → HTTP/gRPC; kết hợp quan sát packet, logs, metrics, tài nguyên và ứng dụng để đưa ra quyết định giữ thay đổi, tiếp tục theo dõi, hoặc kích hoạt rollback theo **ngưỡng đã thống nhất trước**.

> **An toàn và giới hạn:** mọi địa chỉ, dịch vụ, số liệu, query và timeline dưới đây là ví dụ đào tạo. Không tự tiến hành load/stress test trên production, tắt bảo mật, tăng concurrency, sửa route/firewall/CA hoặc ép failover để xác minh. Ưu tiên quan sát **tải thật đã tồn tại**; nếu cần tạo tải, chỉ dùng môi trường staging/lab hoặc synthetic load với chủ sở hữu phê duyệt, endpoint an toàn, giới hạn request/giây, tổng request, duration, timeout, concurrency, data retention và stop rules. **Không dùng GET giả định vô hại** nếu endpoint thực tế có side effects. Giữ TLS hostname/certificate validation, mTLS, authz và tenant isolation trong mọi phép thử.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **smoke test**, **hậu kiểm chức năng**, **quan sát canary**, **kiểm tra tải đại diện**, **stress test** và **soak test**.
2. Lập **baseline trước thay đổi** và thiết kế phép đối chứng sau thay đổi tương đương nguồn, đích, loại giao dịch, thời điểm, IP family, proxy và mức tải.
3. Định nghĩa rõ **latency**, **error rate**, **throughput** và **resource saturation** theo luồng người dùng và theo từng ranh giới mạng.
4. Đọc p50, p95, p99, histogram, timeout/censored observations; tránh cộng các phân vị của nhiều hops hoặc loại lỗi khỏi mẫu.
5. Định nghĩa **tải đại diện** theo RPS, concurrent connections, new connection rate, request/response sizes, protocol mix, session reuse, zone/backend, giờ cao điểm và độ biến thiên.
6. Đo DNS, IP/routing, TCP, TLS, HTTP/gRPC và chiều trả về sau thay đổi, không chỉ `ping` hoặc HTTP 200.
7. Thu metric về CPU, memory, GC, heap, FD/socket, connection pool, ephemeral ports, conntrack, NAT, NIC/qdisc, packet loss, retransmissions, WAN và TLS gateway.
8. Diễn giải counters/gauges, percentile histograms, rate/increase, sampling gaps và label cardinality đúng cách.
9. Thiết kế canary theo nhóm, thời gian quan sát, ngưỡng dừng, rollback triggers và đối chứng không bị đồng thời nhiễu.
10. Ghép incidents/log/packet/tracing với thay đổi để khoanh lỗi hồi quy khi tải tăng.
11. Lập báo cáo với **trước–sau–ngưỡng–bằng chứng–phạm vi–không chắc chắn** và giao đúng owner.
12. Đề xuất hậu kiểm đầy đủ, không vượt quyền điều phối change/production và không đánh dấu “đã sửa” khi chỉ có tín hiệu một chiều.

## 2. “Khắc phục” và “xác minh” là hai bước khác nhau

**Khắc phục (remediation)** là hành động thay đổi điều kiện gây lỗi: chỉnh route, phân phối trusted CA, tăng quota được phê duyệt, sửa DNS, sửa pool hoặc policy, cập nhật timeout theo bằng chứng. **Xác minh (validation)** là đo xem mục tiêu đã đạt **và hệ thống không xuất hiện hồi quy ngoài dự kiến**.

| Loại kiểm | Điều chứng minh được | Chưa chứng minh được |
| --- | --- | --- |
| Config diff / applied | Thay đổi đã được triển khai theo change ID | Packet/app request đi đúng path |
| Health/readiness | Process và một probe cụ thể đang trả đúng | User transactions/large payloads khỏe |
| Một `curl` 200 | Một yêu cầu thành công tại một thời điểm | Error rate thấp dưới peak load |
| Canary dưới traffic thật | Nhóm bị ảnh hưởng có kết quả khi tải thực | Mọi vùng/backends nếu coverage hẹp |
| Tải đại diện | Hiệu năng và ổn định trong envelope đã định | Ngoài envelope; thảm họa/failover nếu chưa test |
| Soak test có kiểm soát | Memory/connection leak hoặc lỗi chu kỳ | Những path không được thử |
| Negative security regression | Các hành vi phải bị từ chối vẫn bị từ chối | Mọi policy được chứng minh an toàn tuyệt đối |

**Bẫy cần tránh:** “Đã sửa, không còn lỗi trong 5 phút” có thể sai nếu bug chỉ xuất hiện khi TTL cache hết, chứng thư rekey mỗi giờ hoặc RPS thực tăng gấp 20 lần sau ca đêm.

## 3. Định nghĩa mục tiêu trước và sau thay đổi

Một mục tiêu đo tốt phải cụ thể theo service/flow, tải, khoảng thời gian và loại kết quả.

Ví dụ **điều kiện chấp nhận minh họa** (không phải SLO mặc định cho mọi doanh nghiệp):

- Checkout→Payments `POST /authorize` qua gateway nội bộ, với authentication được giả lập hợp lệ trong staging, traffic mix tương đương baseline.
- Cửa sổ đo ít nhất 30 phút ở tải tương đương giờ cao điểm, sau khi warm-up và sau khi rollout ổn định.
- End-to-end successful-request p95 không quá 250 ms, p99 không quá 700 ms; đồng thời theo dõi tất cả timeouts và đo latency của requests thất bại.
- Tỷ lệ lỗi network/TLS/HTTP 5xx theo request denominator phù hợp không quá 0,5% trong các cửa sổ được định nghĩa.
- Không có increase đáng kể của TCP retransmission, conntrack `insert_failed`, NAT allocation failures, gateway drop queue, open FDs bất thường so với baseline ở cùng throughput.
- Không có hồi quy đối với IPv4/IPv6, site/tenant/backend quan trọng, connection mới/cũ và TLS/mTLS negative policy tests.
 
Ngưỡng này **phải do service owner/SRE/security/đơn vị quản lý change xác nhận**, không tự chọn từ một biểu đồ đẹp sau khi đã sửa.

### 3.1. SLO, SLI, KPI và acceptance criterion

- **SLI (Service Level Indicator):** cách đo một thuộc tính, ví dụ tỷ lệ requests thành công hoặc p99 request latency.
- **SLO (Service Level Objective):** mục tiêu cho SLI trong cửa sổ, ví dụ 99,9% requests trong 30 ngày.
- **KPI vận hành:** metric tham khảo như CPU, retransmissions, number of BGP flaps, queue depth.
- **Acceptance criterion sau change:** ngưỡng được chốt **trước hậu kiểm**, có thể hẹp hơn SLO dài hạn; kèm đủ điều kiện tải và coverage.

SLO 30 ngày **không** tự chuyển thành yêu cầu “100% success trong 5 phút”. Ngược lại, 5 phút success không chứng minh đạt SLO 30 ngày. Hãy ghi rõ **measurement window** và điều kiện đủ số mẫu.

## 4. Sơ đồ đường xác minh: ứng dụng, mạng, tài nguyên

```mermaid
flowchart LR
    C["Client / workload<br/>DNS, TCP, TLS, HTTP"] --> P["Proxy / LB / gateway<br/>routes, queues, TLS"]
    P --> B["Backend application<br/>CPU, threads, pool"]
    B --> D["DB / downstream dependency"]
    C -. "client timings + request ID" .-> O["Metrics / logs / traces"]
    P -. "upstream retries, drops, latency" .-> O
    B -. "GC, queue, error status" .-> O
    D -. "pool wait / query time" .-> O
```

Với VPN site-to-site, transit có thêm firewall, NAT, tunnel, WAN và return route. Với Kubernetes, có Node CNI, Service VIP, EndpointSlice, sidecar/service mesh. Với Java HTTPS, TLS validation/truststore còn thuộc client runtime. **Một đường HTTP 200** không kiểm tra toàn bộ các path này; cần chọn luồng và điểm đo tương ứng **vấn đề đã sửa**.

### 4.1. Bản đồ trách nhiệm dữ liệu

| Điểm quan sát | Thu gì | Giới hạn |
| --- | --- | --- |
| Client/application | DNS→connect→TLS→TTFB→total, status, request ID | Connection reuse/proxy làm mốc không có |
| Client node | FIB, interface errors, TCP retrans, socket/ephemeral port | Host namespace có thể khác Pod |
| Firewall/NAT/VPN | Matching rule, CT/NAT/SA counters, ESP drops, return path | Counters aggregate, SA rekey reset epoch |
| Proxy/ingress | Upstream host, response flags, retries, route, queue | Một client request nhiều upstream attempts |
| Backend | Handler duration, errors, thread/DB pool, GC | Backend timer không đo LAN/WAN RTT |
| Database/dependency | Connection wait, query latency, pool saturation | Lỗi có thể là network trên **một flow khác** |
| Monitoring | Timeseries, histograms, log events | Scrape/sample gaps, clock skew, ingestion lag |

## 5. Baseline: phải đo “trước” với cùng ý nghĩa

Baseline hợp lệ cần ghi:
 
1. **Khoảng UTC** trước thay đổi, workload version, host/node, network context, routing, firewall/NAT policy, proxy/ingress config revision.
2. **Traffic characteristics:** RPS, concurrency, new TCP/TLS connection rate, ratio GET/POST/gRPC, payload distribution, regions, client versions và percent requests qua cache.
3. **Error definitions** và denominator; status từ client vs upstream requests phải tách.
4. **Latency definitions:** client end-to-end vs server processing, timeout handling, percentiles/histogram buckets.
5. **Resource metrics:** CPU, memory, FD/sockets, conntrack, NAT ports, NIC/qdisc, queues, GC.
6. **Known confounders:** deploy, autoscale, certificate rotation, failover, cron, tải DB, marketing campaign, thời gian trong ngày.
 
Nếu baseline trước change thiếu, **không bịa baseline** bằng một screenshot sau sửa. Có thể dùng historical monitoring nếu đủ phù hợp, baseline từ canary/control cohort hoặc ghi rõ `NO_COMPARABLE_BASELINE` và chuyển kết luận sang kiểm ngưỡng tuyệt đối + coverage, không tuyên bố “giảm 80% latency” vô căn cứ.

### 5.1. Cạm bẫy trước–sau khi tải khác

Ví dụ trước thay đổi p95=320 ms tại 800 RPS; sau thay đổi p95=180 ms tại 90 RPS. Không đủ kết luận bản sửa làm p95 giảm 44%: **tải giảm mạnh** có thể giải thích toàn bộ khác biệt. So với cùng mức tải/hỗn hợp request hoặc dùng control cohort/analysis có phân tầng theo tải. Nếu không thể so, nêu giới hạn thay vì đưa ra tỷ lệ cải thiện chính xác.

## 6. Tải đại diện nghĩa là gì?

**Representative load** không đơn giản là “đạt 500 RPS”. Hai workload cùng RPS nhưng khác concurrency, TLS handshakes, kích thước body hoặc cache hit ratio có thể tạo áp lực tài nguyên rất khác.

| Chiều tải | Cần ghi | Tác động mạng/tài nguyên |
| --- | --- | --- |
| Request arrival rate | RPS/QPS theo 1m/5m và peak bursts | Queueing, CPU, rate limit |
| Concurrent requests | In-flight requests, HTTP/2 streams | Thread/DB pools, memory |
| New connections/s | TCP SYN, TLS handshakes, session resumption | SYN backlog, ephemeral ports, conntrack, crypto CPU |
| Persistent connections | Keep-alive duration, HTTP/2 multiplex | State memory, idle timeout |
| Protocol mix | HTTP/1.1, HTTP/2, gRPC, UDP/QUIC | Different flow control, retransmissions |
| Method and endpoint | GET/POST, cacheable vs noncacheable | Backend/DB and side effects |
| Request/response bytes | Small vs large, streaming | MTU/throughput/NIC queues |
| Client/source mix | Sites, AZs, tenants, versions, IPv4/IPv6 | Different routes, NAT/ACL/peers |
| Backend affinity | Sticky sessions, LB weights, canary ratio | Hotspots, tail latency |
| Time structure | Burst/cron/peak/trough, slow ramp | Periodic saturation and failover |
| Errors/retries | Retry/hedge policy, client timeouts | Amplification/load feedback |
| Security mode | TLS/mTLS, cert rotation, authz | Handshake cost and policy |

Thường cần **hai góc nhìn**: tải representative **hiện có trên production** qua passive telemetry và một **bài lab/staging** có test plan giới hạn để chứng minh một giả thuyết dưới tải đã mô hình hóa. Không biến production thành nơi tìm giới hạn phá vỡ.

## 7. Phân biệt functional, representative, stress và soak

| Cách thử | Mục tiêu | Khi nào phù hợp |
| --- | --- | --- |
| Smoke/functional | Đường chuẩn end-to-end còn hoạt động | Ngay sau change khi ít rủi ro |
| Canary under normal load | Quan sát một nhóm ở tải thực | Rollout có kiểm soát |
| Representative load | Xác minh tải/hỗn hợp gần kỳ vọng | Staging/lab; production passive |
| Capacity test | Mô tả throughput vs latency/error tới capacity envelope | Môi trường được cấp phép riêng |
| Stress test | Đi vượt capacity để thấy failure mode | Không tự chạy production |
| Soak/endurance | Lộ leaks, queue/states tăng qua thời gian | Test environment; hoặc passive production quan sát dài |
| Chaos/failover drill | Kiểm resilience khi cố ý phá hỏng dependency | Chỉ với phê duyệt change/rollback |

Một lần `hey -n 10000 -c 500` **không phải hậu kiểm mặc định**, có thể gây quá tải và làm sai mức tải đại diện. Không dùng công cụ tạo tải trước khi có budget và target đã phê duyệt.

## 8. Nhịp triển khai hậu kiểm an toàn

```mermaid
flowchart TD
    A["Pre-change baseline + acceptance/rollback criteria"] --> B["Approved change applied"]
    B --> C["Safety smoke + security negative checks"]
    C --> D{"Critical smoke passes?"}
    D -->|Không| R["Stop rollout / owner-approved rollback"]
    D -->|Có| E["Canary or observe existing real traffic"]
    E --> F["Measure latency + errors + resources<br/>at representative envelope"]
    F --> G{"Within thresholds and coverage?"}
    G -->|Không| H["Investigate cause; stop/rollback by predefined policy"]
    G -->|Có| I["Extend observation incl. peak/periodic risks"]
    H --> I
    I --> J["Document evidence and handoff"]
```

Sơ đồ là khung ra quyết định, không phải lệnh tự động rollback. Khi có tín hiệu bất thường, **quy tắc dừng/rollback** và người có quyền phải được định nghĩa trước. Có thể chọn **hold rollout** thay vì rollback ngay nếu metric không rõ hoặc traffic quá ít, tùy severity và impact đã quy định.

## 9. Trước khi đo: run manifest và phê duyệt

```yaml
run_id: RV-20261208-01
service: checkout-to-payments
change_id: CHG-EXAMPLE-042
objective: Verify return route/firewall fix under representative load
owner: net-sre-and-app
window_utc:
  start: '2026-12-08T09:00:00Z'
  end: '2026-12-08T09:45:00Z'
scope:
  source_sites: [dc-a]
  dest_service: payments.internal.example
  critical_protocols: [https, grpc]
  client_groups: [ipv4, ipv6, new_tcp, pooled]
traffic:
  production_load_generation: none
  mode: passive_plus_approved_canary
  expected_peak_rps_band: '600-900'
  request_mix_reference: baseline-window-01
acceptance:
  success_contract: app_result_and_tls_validation
  latency_slis: [client_p95, client_p99]
  error_slis: [client_5xx, timeout, tls_failures]
  resource_slis: [conntrack_pressure, nat_alloc_failure, retransmits, cpu]
stop_and_rollback:
  owner_approval_required: true
  thresholds: pre-agreed-change-runbook
observability:
  source: client_proxy_backend_gateway
  time_zone: UTC
  retain: approved-short-window
  sensitive_data: redact
```

Đây là **mẫu trong tài liệu**, không phải YAML bài học và không phải lệnh tạo job. `expected_peak_rps_band`, latency/error thresholds phải được thay bằng số liệu/tiêu chí **do owner xác nhận** ở hệ thống thực. Không tự biến khung mẫu thành cấu hình production.

## 10. Tiêu chí thành công và thất bại theo “request nào”

Một request đạt “success” không chỉ là `TCP established`:
 
- DNS chọn **đúng đích**/zone/record theo hợp đồng.
- IP/routing và return path tương thích firewall/NAT/VPN policy; không đi route trái thiết kế.
- TLS handshake hoàn tất, certificate/hostname verification vẫn bật, mTLS identity và ACL hợp lệ.
- HTTP status/gRPC trailers cùng **business response** đúng contract; gateway 200 chưa chắc backend đã làm công việc cần thiết.
- Latency nằm trong budget dành cho user experience, không chỉ server handler time.
- Không có retry amplification nguy hiểm hoặc resource pressure không bền vững.

**Thất bại có phân loại:** `dns_failure`, `tcp_connect_timeout`, `tls_validation_failure`, `http_5xx`, `grpc_unavailable`, `request_deadline`, `bad_response` và `unknown`. Không gán TCP timeout là HTTP 503. Nếu client nhận 503 từ proxy do backend fail, đây là **client-visible HTTP 503** và có thể kèm backend transport failure; lưu cả hai phân lớp thay vì trộn.




## 11. Độ trễ nào đang được đo?

Một request HTTPS có thể đi qua nhiều lớp. Chọn điểm đầu/điểm cuối trước khi viết `p95 < 250 ms`:

```text
Client starts request
  ├─ DNS / hostname lookup       (nếu cần)
  ├─ TCP connect / proxy CONNECT
  ├─ TLS handshake / cert verify (nếu connection mới)
  ├─ Request write + transit
  ├─ Proxy queue / upstream connect / backend processing
  ├─ First response byte (TTFB)
  └─ Read full response / streaming complete
Client reports complete or timeout
```

| SLI latency | Bắt đầu/kết thúc | Cần lưu ý |
| --- | --- | --- |
| Client end-to-end | App start→app result | Gồm retries, DNS, network, client processing |
| DNS lookup | Query initiation→answer | Có thể cache; app/runtime resolver khác |
| TCP connect | SYN→connection established | Happy Eyeballs, proxy, SYN retry, reuse |
| TLS handshake | ClientHello→verified secure channel | Chỉ khi handshake xảy ra, TLS 1.3/resumption |
| Time to first byte (TTFB) | Request start→first response byte | Kết hợp proxy wait, backend, network |
| Total HTTP | Request initiation→body hoàn tất | Phụ thuộc bytes/streaming; có thể không kết thúc |
| Upstream service | Gateway start→upstream result | Bao gồm hop proxy→backend, không phải end-to-end |
| Backend handler | App ingress→handler completion | Không gồm client DNS/connect và phần đường về |
| gRPC unary latency | RPC start→status/trailers cuối | HTTP 200 không đủ; cần grpc-status |
| Long-lived stream | Per-message latency hoặc stream duration | Không so raw stream duration với unary RPC |

**Không cộng các phân vị p99** của DNS, TCP, TLS, proxy và backend để suy p99 end-to-end. Phân vị của tổng không bằng tổng phân vị của các thành phần, vì các request chậm ở mỗi lớp có thể khác nhau. Muốn phân rã, sử dụng **per-request traces/timings có cùng ID** và phân bố tại từng stage; vẫn báo một **end-to-end SLI chính**.

## 12. p50, p95, p99: nhìn cả đuôi chậm

Trong 1.000 successful requests xếp thời gian từ nhỏ tới lớn, **p95** xấp xỉ giá trị mà 95% samples không vượt quá, còn **p99** gần ngưỡng 99% samples. Cách nội suy/tính quantile tùy thư viện/histogram, cần ghi nguồn dữ liệu/aggregation.

| Quan sát | Ý nghĩa | Không thể suy |
| --- | --- | --- |
| Median/p50 ~50 ms | Phần lớn requests nhanh | Không có một nhóm users timeout |
| p95 tăng 120→300 ms | Đuôi chậm hơn trong mẫu đo | Mạng là root cause nếu chưa phân lớp |
| p99 tăng mạnh, p50 giữ nguyên | Một subset bị queue/retry/route/GC | Tất cả backends đều hỏng |
| Average giảm | Trung bình theo mẫu thấp hơn | User experience tail đã tốt |
| p99 giảm vì bỏ timeouts | Histogram chỉ chứa success | Sự cố đã khắc phục |
| p99 ổn nhưng error rate tăng | Requests thất bại bị loại khỏi latency | Không có regression |

**Bắt buộc báo song song tỉ lệ lỗi**, vì một hệ thống bỏ mọi request chậm bằng timeout 1 giây có thể tạo histogram của các request thành công rất đẹp nhưng user impact nghiêm trọng.

### 12.1. “p99 của latency” thường là latency *điều kiện thành công*

Nếu chỉ đo successful response duration, hãy viết `p99_success=...` và báo `timeouts_total`, `failures_total`, timeout budget/censoring riêng. Một timeout ở 5 giây không có completion duration; **đừng tự gán nó 0 ms**. Với SLI dạng “request hoàn tất dưới 250ms và đúng kết quả”, có thể đo **good requests/eligible requests** thay vì chỉ p95 của successful requests.

### 12.2. Cửa sổ và sample size

p99 của 20 samples về mặt thống kê rất mong manh; một sample thay đổi có thể làm giá trị dao động lớn. Khi so trước–sau, ghi `n`, time window, source cohorts, cache/connection reuse, method/payload mix và timeout count. Nếu metrics missing hoặc scrape cadence thưa hơn burst, **không tuyên bố bình ổn** dựa trên một đường p99 phẳng.

## 13. Sai lầm khi gộp p99 của nhiều instance

Không lấy trung bình p99 của backend A và B để ra p99 toàn dịch vụ. Ví dụ:
 
- Backend A phục vụ 95% requests với p99=120 ms.
- Backend B phục vụ 5% requests với p99=2 giây.
 
Trung bình đơn giản `(120+2000)/2=1060 ms` không đại diện user distribution; ngay cả weighted average của percentiles cũng **không** là percentile của hỗn hợp. Khi dùng **Prometheus classic histogram**, tổng các `_bucket` theo cohort phù hợp **trước** rồi mới áp `histogram_quantile`. Cẩn thận buckets có cùng boundaries và được xuất đủ.

```promql
# Ví dụ classic histogram. Metric phải tồn tại và labels phù hợp deployment.
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{service="payments"}[5m])
  )
)
```

**Ghi rõ:** query này ước lượng phân vị trên **histogram events mà exporter thực ghi**, không mặc nhiên là tất cả client requests hoặc gồm timeouts. Với Prometheus native histograms, cú pháp khác, ví dụ dùng `histogram_quantile` với rate của native histogram samples; chọn đúng type/version. `le` cần giữ cho classic histogram, không loại nó khỏi aggregation.

## 14. Goodput, throughput, concurrency và connection rate

**Throughput** có thể đo requests/s hoặc bytes/s; **goodput** nên phản ánh công việc đáp ứng hợp đồng và **không double count retries**. Một client request được retry ba lần có thể:
 
- Tạo 3 upstream attempts.
- Tiêu tốn CPU, conntrack, TLS handshakes, connections ở backend.
- Chỉ trả một response cho user (thành công hoặc thất bại).
 
Vì vậy cần ít nhất các thước đo:
 
1. Incoming eligible client requests/s và completed good requests/s.
2. Proxy/upstream attempts/s và retry/hedge count.
3. TCP new connections/s, active sessions và TLS handshakes/s.
4. Bytes/s, packet/s, average/p95 payload sizes.
5. Concurrent requests/streams và queue wait.
 
Theo **Little's Law** trong điều kiện hệ thống tương đối ổn định, thời gian đo phù hợp và request flow cân bằng:
 
\[
L \approx \lambda W
\]

với \(L\) là số requests đang trong hệ thống, \(\lambda\) là arrival/completion rate (requests/s) và \(W\) là average response time (s). Đây là **quan hệ trung bình** dưới điều kiện áp dụng, không phải công thức xác định p99 hay giấy phép tăng concurrency production. Khi service bão hòa, arrivals lớn hơn departures, queue tăng, hệ thống không còn steady state; đo `inflight` và `queue depth` trực tiếp.

## 15. Mức sử dụng CPU: tỷ lệ bận không phải toàn bộ capacity

CPU 60% trên một node không đồng nghĩa không bão hòa:
 
- Một thread/single core ở 100%, các cores khác nhàn rỗi.
- Cgroup CPU quota throttling dù host total CPU còn dư.
- SoftIRQ/crypto CPU xử lý packets, NIC queues bị giới hạn.
- JVM garbage collection hoặc kernel scheduling latency tăng.
- CPU steal time trong VM, noisy neighbor, autoscaling trễ.
- Gateway/router ASIC dataplane bị bão hòa trong khi control-plane CPU thấp.

| Metric | Đo cái gì | Cách hiểu |
| --- | --- | --- |
| CPU usage / allocated cores | Tổng CPU consumption theo container/node | So với quota/requests, không chỉ host |
| Cgroup throttled periods/time | Bị quota CPU giới hạn | Throttle có thể làm p99 tăng dù avg CPU thấp |
| Per-core/softirq load | Workload nóng trên một core hoặc network path | Nhìn distribution, NIC IRQ affinity |
| Run queue/scheduler latency | Độ trễ được cấp CPU | Có thể kéo dài TLS/HTTP handler |
| Gateway crypto CPU | Chi phí ESP/TLS handshake | Có thể tăng khi new-connection rate cao |
| Autoscaler action/events | Pods/nodes scale và readiness | Tăng tải có thể gặp cold-start/rollout |

Kết luận tốt: “Trong cùng ~800 RPS, p99 tăng sau thay đổi cùng với quota throttling trên canary, trong khi control cohort không tăng” là **bằng chứng liên quan**; vẫn cần xác minh TLS/network path và config diff trước khi quy nguyên nhân tuyệt đối cho CPU.

## 16. Bộ nhớ và GC: leak hiện ra khi quan sát đủ lâu

Hậu kiểm 5 phút có thể không bắt được memory leak hoặc cache growth sau route change/cert rotation. Theo dõi:
 
- Container RSS/working set và OOMKill events, limit và headroom.
- Java heap used/committed, allocation rate và GC pause duration/frequency.
- Direct/off-heap buffers (Netty), native TLS memory, thread stacks.
- Open connections/sockets/FDs, queued requests và body buffers.
- Memory của proxies/gateways theo active connections/streams.
 
**Một đường memory tăng không tự là leak**: caches có thể warm lên rồi plateau, JVM heap committed có thể không giảm theo used. Phải xem xu hướng dưới tải tương đương, GC cycles, level sau ổn định và thời gian đo. Nếu production app có SLO liên quan long-lived connections, cần coverage đủ qua idle timeout và recycle intervals, hoặc ghi “chưa quan sát đủ” thay vì tự ghi PASS.

### 16.1. JVM metrics đặc biệt nên ghép với p99

| Metric | Câu hỏi |
| --- | --- |
| `jvm_gc_pause_seconds_bucket` | Các pauses có trùng request tail latency? |
| `jvm_memory_used_bytes` | Used heap tăng theo request volume hay ổn định? |
| `jvm_threads_live_threads` | Thread count/queues bất thường? |
| HTTP client pool leased/pending | Có request chờ kết nối không? |
| Reactor/Netty event loop pending tasks | Có backpressure/event-loop blocking? |
| Application request queue duration | Chậm trước backend business processing? |

Metric names khác nhau theo Micrometer/runtime/exporter. **Không giả chính xác tên nào tồn tại**; phải xem instrumentation đã bật theo quyền. GC pause ở cùng giây với timeout chỉ là đầu mối; cần per-request time correlation và check gateway/network errors.

## 17. Socket, file descriptors và ephemeral ports

Một thay đổi về gateway/NAT hoặc HTTP client timeout có thể làm **new connection rate** tăng khiến cạn cổng tạm thời/FDs trước khi RPS chạm peak. Theo dõi:
 
- Active TCP sockets, `SYN-SENT`, `ESTABLISHED`, `TIME-WAIT`, accept queue/`SYN-RECV`.
- Open FDs vs ulimit và process limits.
- Client ephemeral source-port range, local socket errors; NAT PAT translated ports/available capacity nếu có telemetry.
- HTTP client connection pool leased/idle/pending/timeouts.
- TCP retransmission, RTO, RST, listener backlog drops.
 
```bash
# Chỉ đọc trên đúng host/namespace được cấp quyền:
ss -s
ss -tn
ss -tin
cat /proc/sys/net/ipv4/ip_local_port_range
cat /proc/sys/fs/file-nr
```

`ss -s` là tổng hợp; `TIME-WAIT` nhiều **không tự là cạn ephemeral ports** nếu ranges/reuse/tuple capacity còn đủ. `file-nr` là system-wide allocation, không phải FD count của một process. Nếu Pod dùng namespace riêng, host-level socket stats có thể khác. **Không** chỉnh `ip_local_port_range`, `tcp_tw_reuse` hay client pool max trên production chỉ từ snapshot.

## 18. Conntrack, NAT/firewall state và chiều trả về dưới tải

Một route/firewall fix có thể khiến **những luồng mới** đi đúng tunnel nhưng tạo thêm state trên gateway chưa được capacity planning. Các failure modes:
 
- Conntrack table pressure/`insert_failed` hoặc state insertion errors.
- NAT port allocation failures/port exhaustion.
- Firewall state sync/HA không theo kịp CPS, chỉ lỗi khi active member đổi.
- Policy cho chiều đi nhưng reply bị stateful drop dưới asymmetric route.
- TCP SYN queue/conntrack GC saturation, UDP/QUIC idle timeout.
- Cloud network appliance throughput/pps/session quota đạt giới hạn.

```bash
# Linux host được phép, chỉ đọc; tool availability tùy máy.
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
sudo -n conntrack -S
ip -s link
```

`count/max` là gauges/snapshot; không biết peak giữa hai lần đo. `conntrack -S` cung cấp counters theo node/kernel backend; phải so **cùng counter epoch** và cùng gateway, không tự trừ sau reboot/HA move. Cũng không phải mọi environment đều dùng Linux nf_conntrack: hardware firewall, cloud NAT gateways và eBPF dataplanes có counters riêng. **Không flush conntrack** để test; có thể reset sessions của toàn site.

## 19. NIC, qdisc, packet loss, retransmissions và WAN

Khi throughput tăng, NIC hoặc queue có thể là bottleneck dù app CPU còn dư. Theo dõi:
 
- Interface `rx/tx_errors`, `rx/tx_dropped`, discards, ring/driver/IRQ bottlenecks.
- Qdisc backlog, drops, overlimits; egress shaping/policing.
- TCP retransmits/RTO, RTT và p95/p99 RTT nếu có instrumentation.
- VPN ESP encrypted/decrypted bytes/packets, replay/auth drops, rekey and SA epoch.
- Provider WAN bandwidth/latency/jitter/loss, BGP/BFD flap, route selection.
- MTU/MSS/ICMP Packet Too Big, small vs large response behavior.
 
```bash
ip -s link
ss -tin
# Nếu được phép xem qdisc, chỉ đọc:
tc -s qdisc show
```

**Không cộng drops của NIC, qdisc, firewall và TCP retrans để thành “tổng packet loss”**: đây là các stages khác nhau, một packet có thể bị đếm nhiều lần hoặc là dropped capture packet chứ không phải network packet. `tcpdump dropped by kernel` thường nói về khả năng thu của collector, **không** chứng minh WAN đã mất packet.

### 19.1. MTU trong hậu kiểm

Trên đường private, payload lớn có thể khỏe, còn sau khi chuyển IPsec over Internet, tunnel overhead làm PMTU giảm. Một smoke GET nhỏ trả 200 không loại lỗi large upload/stream. Kiểm **payload size cohorts**, TCP MSS, DF/ICMPv4 Fragmentation Needed, IPv6 ICMPv6 Packet Too Big, gateway/firewall ICMP policy và app timeouts. Không tạo large file transfers hoặc chỉnh MSS bừa bãi ở production.

## 20. DNS, TTL, TLS và HTTP dưới tải đại diện

Tỷ lệ timeout có thể tăng đúng lúc:
 
- DNS TTL hết hạn, resolver overload hoặc split DNS trả backend IP khác.
- New connections/s tăng, TLS handshakes/mTLS verification/OCSP chậm.
- SNI/LB chọn replica có certificate chain lỗi sau rotation.
- Client connection pool cạn, requests xếp hàng.
- Ingress proxy 503 do `no healthy upstream`, HTTP 504 do retry/deadline, app tự trả 500.
- WAF/rate limit 429 do canary tải vượt budget (đó có thể là test gây nhiễu).
 
**Mỗi tầng phải có SLI riêng nếu nghi vấn có thật**, nhưng tránh ngập metrics không liên quan. Ví dụ thay DNS policy nên đối chứng resolver A/AAAA answers, client actual peer, TTL/timeouts và result; thay firewall return route nên ưu tiên TCP connect, SYN/SYN-ACK, CT/NAT drops, TLS/HTTP outcomes dưới đúng source cohort.

### 20.1. Tầng HTTPS có thể thành công nhưng business fail

Nếu có HTTP status 200 ở proxy, backend gRPC `grpc-status=14` hoặc response business result không hợp lệ, **hậu kiểm không PASS** cho user transaction. Phải ghi expected body/result, source response và request ID khi được phép. Nếu chỉ được thử `/health`, kết luận giới hạn cho `/health`; dùng passive traces của business flows để bổ sung.



## 21. Chọn nguồn tải: quan sát traffic thật trước

Đối với production, **quan sát traffic thật** thường là nguồn chứng cứ tốt nhất và ít gây tác động:
 
- Metrics downstream client requests, success/error, duration distributions.
- Logs access của ingress/gateway và client, kèm request/trace ID.
- End-to-end distributed tracing có sampling tỷ lệ/route hợp lý.
- Real-user monitoring (RUM) với privacy controls.
- Passive host/network counters, proxy errors và packet drop counters.
- Canary traffic từ một nhóm thực, có thể dừng rollout.

Synthetic probes chỉ nên **bổ sung** để kiểm một flow cụ thể, không dùng thay toàn bộ user traffic. Nếu muốn tăng tải trong lab/staging để mô phỏng peak, phải biết **mức tải và phân bố thật** trước, tránh một chuỗi GET health đơn giản tạo ra cảm giác capacity cao giả.

### 21.1. Thiết kế mở/đóng và lỗi coordinated omission

**Closed-loop generator** thường gửi request tiếp sau khi request trước hoàn tất. Khi backend chậm, generator giảm số requests/s, khiến **tải giảm đúng lúc hệ thống bão hòa** và latency được báo có thể đẹp giả — một dạng *coordinated omission*. **Open-loop arrival schedule** cố mô phỏng arrivals độc lập với completion, nhưng có thể tạo backlog lớn nếu không giới hạn.

| Kiểu | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Closed-loop n clients | Đơn giản, giữ số outstanding ~n | Khi service chậm, arrival rate tụt, bỏ lỡ chờ đợi ngoài hàng |
| Open-loop fixed arrivals/s | Mô hình hóa demand peak tốt hơn | Nếu service không theo kịp, queue/concurrency tăng nhanh |
| Open-loop + hard caps | Có thể đo queueing/bão hòa có kiểm soát | Cần định nghĩa dropped/late scheduled arrivals |
| Passive real traffic | Không thêm load | Load mix biến đổi, sampling gaps |
| Canary traffic split | So phiên bản cũ/mới tại cùng thời gian | Selection bias nếu cohorts khác tenants/zones |

Không “sửa” coordinated omission bằng cách dồn request vô hạn lên production. Trong staging có owner approval, xác định **arrival process, maximum inflight, max attempts/time, timeout, stop threshold**, và ghi cả requests không thể dispatch đúng giờ.

## 22. Thiết kế quan sát canary và nhóm đối chứng

Khi thay đổi chỉ áp trên một nhóm gateway/Pod/zone, hậu kiểm nên so:
 
1. **Nhóm canary**: nhận thay đổi và traffic theo tỷ lệ/điều kiện được chọn.
2. **Nhóm control**: chưa nhận thay đổi, đo cùng khoảng thời gian và workload tương đồng.
3. **Cohort phân tầng**: tenants, regions, IP family, upstream backend, response sizes, new vs persistent connections.
4. **Baseline trước change**: giúp thấy trend dài hạn nhưng vẫn có time-of-day confounding.
 
Nếu canary chỉ nhận traffic nội bộ nhẹ còn control nhận khách hàng peak, so raw p99 là **không công bằng**. Cần so các cohorts có request mix/tải tương đương hoặc phân tích theo strata, ghi mọi chênh lệch lựa chọn.

### 22.1. Mở rộng theo từng giai đoạn, không tự ý tăng traffic

Ví dụ rollout do owner điều phối: 1% → 5% → 25% → 100%, mỗi giai đoạn có min observation window/sample count/acceptance criteria. Các tỷ lệ chỉ minh họa; **không có lịch canary phổ quát**. Nếu dữ liệu thiếu, load chưa đại diện hoặc error budget đang xấu, trạng thái phù hợp có thể là **HOLD** chứ không phải cứ tiếp tục. Một rollback tự động cần quyền/điều kiện được phê duyệt trước, không tự thêm vào script học tập.

## 23. Tách before/after bằng các cửa sổ UTC tương đương

Trước:
 
```text
Baseline period: 2026-12-08 08:00–08:30 UTC
Traffic: 720–850 client requests/s
Peak concurrent requests: 950
Request mix: 60% GET /lookup, 30% POST /authorize, 10% gRPC
Sources: 80% dc-a IPv4, 20% dc-b dual-stack
p95_success: 290ms; p99_success: 870ms
Client failures: 1.8% (eligible requests)
Gateway CT insert_failed: rising during peak
```

Sau thay đổi (dữ liệu minh họa):
 
```text
Validation period: 2026-12-08 09:00–09:30 UTC
Traffic: 710–860 client requests/s
Peak concurrent requests: 970
Request mix/sources: near baseline within agreed tolerance
p95_success: 180ms; p99_success: 410ms
Client failures: 0.3%
Gateway CT insert_failed: no increase across same node/counter epoch
```

Có thể báo **cải thiện gắn với thời điểm thay đổi** trong điều kiện mẫu này, nhưng để gọi **causal fix** cần thêm route/firewall/CT/per-request evidence cho lỗi gốc, kiểm không có upstream changes đồng thời và nhóm đối chứng. Nếu sau đó traffic cao tới 1.500 RPS, các số ở 800 RPS **không bảo đảm** hệ thống còn đạt.

### 23.1. Khi cả baseline và load đều dao động

Thay vì so hai con số p99 chọn lọc, dùng time series:
 
- Binning theo mức RPS và request mix.
- Same-hour/day cohorts nếu có chu kỳ tải.
- Canary vs control trong cùng phút.
- Nhiều cửa sổ liên tiếp để thấy sustained behavior.
- Chú ý timezone và scrape intervals.
 
Không dùng `p95 5 phút` và `p95 30 phút` như hai mẫu trực tiếp tương đương mà không ghi rõ cửa sổ. Với incident phục hồi sau thay đổi, cân nhắc **warm-up period** tách khỏi measurement window để tránh cache cold-start/connection warmup làm bias.

## 24. Thu client timing bằng curl một lần, không bỏ TLS validation

```bash
# Một GET read-only được owner phê duyệt, từ đúng source path.
# Không tự thêm --insecure hoặc bypass proxy/auth.
curl --silent --show-error --output /dev/null \
  --connect-timeout 2 --max-time 8 --retry 0 \
  --write-out 'remote=%{remote_ip} local=%{local_ip} code=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://payments.internal.example/health'
```

Kiểm exit code riêng. `http_code=000` chỉ là **không có HTTP status**, không phải mã HTTP thực. `time_connect`, `time_appconnect` và `time_starttransfer` là **mốc tích lũy**, không phải từng đoạn để cộng lại. Proxy/HTTP CONNECT, TLS reuse, DNS cache, IPv6 Happy Eyeballs có thể khiến stage timings khác với mô hình đơn giản.

Khi muốn **đúng ứng dụng Java/gRPC**, `curl` không thay thế TLS provider/truststore/mTLS/retry/connection pool của app. Dùng passive app/client metrics, library-level tracing hoặc test harness hợp lệ của service. Nếu probe không có auth, 401/403 có thể là đúng chính sách, không là regression transport.

## 25. Bash synthetic lab: số request và thời lượng cứng

Đây là ví dụ **chỉ để chạy trong lab/staging đã được cấp phép**. Tối đa 12 GETs tuần tự, cách nhau 10 giây sau khi lần trước hoàn tất, mỗi lần tối đa 5 giây, không retry. Trong production ưu tiên passive metrics, không tự chạy vòng lặp này.

```bash
#!/usr/bin/env bash
set -u
url='https://payments.example/health'
run_id='RV-LAB-001'
n=12

printf '%s\n' 'run_id,attempt,start_utc,end_utc,remote_ip,http_code,exit_code,dns_s,connect_s,tls_s,ttfb_s,total_s,result'
for ((i=1; i<=n; i++)); do
  start=$(date -u '+%Y-%m-%dT%H:%M:%SZ')
  data=$(curl --silent --output /dev/null \
      --connect-timeout 2 --max-time 5 --retry 0 \
      --write-out '%{remote_ip},%{http_code},%{time_namelookup},%{time_connect},%{time_appconnect},%{time_starttransfer},%{time_total}' \
      "$url" 2>/dev/null)
  rc=$?
  end=$(date -u '+%Y-%m-%dT%H:%M:%SZ')
  IFS=, read -r peer code dns connect tls ttfb total <<< "$data"
  if [[ "$rc" -eq 0 && "$code" == '200' ]]; then outcome=success
  else outcome=fail; fi
  printf '%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s\n' \
      "$run_id" "$i" "$start" "$end" "$peer" "$code" "$rc" \
      "$dns" "$connect" "$tls" "$ttfb" "$total" "$outcome"
  if (( i < n )); then sleep 10; fi
done
```

**Giới hạn của script:**
 
- Lịch **gap-after-completion**, không phải fixed starts cách nhau 10 giây.
- `date` ghi giây; không phù hợp tương quan sub-second nếu chưa dùng clock tốt hơn.
- Script chỉ xem HTTP 200 là success theo **định nghĩa lab**, không tự áp cho service có hợp đồng HTTP 204.
- Stderr bị bỏ để tránh vô tình in URL/headers nhạy cảm; trong incident thật phải lưu **reason đã được redact** ở nơi cấp phép, không chỉ exit code.
- Trường timing rỗng/0 có thể nghĩa stage không hoàn tất hoặc không được đo. Không gán 0ms cho handshake failed.
- Khi có proxy, `remote_ip` là peer proxy chứ không phải backend.
- Bash loop không phải POSIX `sh`; lệnh phụ thuộc curl version và tool environment.
- Script không tạo file và không có quyền thay đổi production; việc ghi log/retention phải do owner điều phối.
 
Một script 12 GETs **không tạo tải đại diện** cho production 800 RPS. Nó chỉ minh họa **probe có kiểm soát** và smoke signal; đừng nâng tần suất thành stress test bằng cách sửa một biến `n` bừa bãi.

## 26. PowerShell đo thời gian tổng với Stopwatch

Trong Windows lab, có thể đo elapsed duration mà không nhầm clock wall-time:

```powershell
# Lab only; endpoint GET is approved read-only.
$Uri = 'https://payments.example/health'
$RunId = 'RV-WIN-LAB-001'
$MaxAttempts = 8

'run,attempt,start_utc,end_utc,elapsed_ms,http_status,result'
for ($i=1; $i -le $MaxAttempts; $i++) {
    $start = [DateTimeOffset]::UtcNow.ToString('o')
    $watch = [System.Diagnostics.Stopwatch]::StartNew()
    $status = ''
    $result = 'fail'
    try {
        $response = Invoke-WebRequest -Uri $Uri -Method GET -TimeoutSec 5 -UseBasicParsing
        $status = [string][int]$response.StatusCode
        if ($status -eq '200') { $result = 'success' }
    } catch {
        # Avoid logging tokens/URL or raw exception without redaction.
        $result = 'fail'
    } finally { $watch.Stop() }

    $end = [DateTimeOffset]::UtcNow.ToString('o')
    '{0},{1},{2},{3},{4},{5},{6}' -f $RunId,$i,$start,$end,$watch.ElapsedMilliseconds,$status,$result
    if ($i -lt $MaxAttempts) { Start-Sleep -Seconds 10 }
}
```

Đây không phải stage timing. Windows PowerShell 5.1 và PowerShell 7 có hành vi khác về HTTP 4xx/5xx/TLS và `-UseBasicParsing`; code catch trên **không giữ được HTTP status khi lệnh throw**. Dùng `curl.exe -w` hoặc parser exception có kiểm soát nếu mục tiêu phải tách 503 khỏi connect timeout. Tuyệt đối không đặt global certificate validation callback tin mọi chứng thư.

## 27. Công cụ tạo tải: cách chọn mà không tạo rủi ro

Các hệ thống có thể dùng k6, JMeter, Gatling, Locust, wrk, vegeta, hey hoặc native load harness. Bài **không yêu cầu cài hay chạy** công cụ nào trên production. Khi được cấp môi trường test:

| Yêu cầu test plan | Cần thể hiện trong cấu hình công cụ |
| --- | --- |
| Phép thử được phép | Host, source, method/path, test identities/tokens qua secrets manager |
| Arrival schedule | RPS, burst pattern, ramp, jitter, max duration |
| Concurrency hard cap | Max inflight, max virtual users, no unbounded queue |
| Client behavior | Keep-alive/HTTP2, retries, DNS, TLS validation, mTLS, cache, redirect |
| Request mix | Weighted endpoints, payload sizes, protocol mix, think time |
| Result definitions | HTTP/gRPC app status, timeout and TLS failure classifications |
| Measurement | p50/p95/p99, error rate, target RPS achieved, dropped iterations |
| Stop rules | 429/overload, response time, resource saturation, owner request |
| Context | Test origin/region, load generator CPU/network limitations |
| Artifacts | Time sync, raw summary redacted, run ID and version |

Nếu load generator CPU/network bão hòa trước target, measurements có thể phản ánh **client bottleneck**, không phải service capacity. Kiểm tool-side CPU, actual dispatched RPS, late/aborted iterations và network path. Không dùng “target VUs” làm bằng chứng actual completed RPS.

## 28. Metric PromQL: availability và timeout phải có mẫu số đúng

Giả sử instrumentation có counter `client_requests_total` được gắn `result=success|http_error|timeout|tls_error` (tên metric/labels chỉ minh họa). Tính tỷ lệ lỗi theo 5 phút:

```promql
sum(rate(client_requests_total{service="payments",result!="success"}[5m]))
/
clamp_min(sum(rate(client_requests_total{service="payments"}[5m])), 1e-9)
```

**Điều kiện:** exporter phải ghi **mỗi client request đúng một lần**, kể cả timeouts. Nếu chỉ đếm requests **đến server**, các connect timeouts trước server không có trong denominator, chỉ số sẽ đẹp giả. Nếu dùng HTTP status 5xx, `HTTP 503` ở proxy cần được tính theo client outcome, không double count upstream retry attempts.

### 28.1. Giao thức gRPC

Với gRPC, HTTP status 200 có thể đi kèm `grpc-status!=0` trong trailers. Khi service dùng gRPC, metric result nên dựa **RPC status** thay vì chỉ HTTP status. Một stream dài có nhiều message failures nhưng chưa đóng phải được đo bằng per-message hoặc per-RPC semantics đã định nghĩa.

### 28.2. Query trong downtime và missing data

Khi không có data, biểu thức có thể trả rỗng. **Rỗng không phải 0% lỗi**. Nếu sample count nhỏ, denominator gần 0, clamp chỉ tránh chia 0 về mặt kỹ thuật, không tạo bằng chứng “đạt SLO”. Hậu kiểm phải kiểm sample coverage, targets up, scrape gaps và minimum eligible requests.

## 29. Metric PromQL: p95/p99 trên classic histogram

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(client_request_duration_seconds_bucket{service="payments"}[5m])
  )
)
```

```promql
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(client_request_duration_seconds_bucket{service="payments"}[5m])
  )
)
```

**Không mặc định metric tồn tại**; cần đúng tên/labels/histogram implementation, cùng `le` buckets, và biết histogram đó đo successful only hay all completed. Histogram_quantile là **ước lượng dựa trên buckets**, không trả chính xác latency sample 99% của mọi user nếu buckets thô, số mẫu thấp hoặc sampling thiếu.

### 29.1. Viết song song throughput và kết quả

```promql
# Overall client request rate
sum(rate(client_requests_total{service="payments"}[5m]))

# Successful client request rate
sum(rate(client_requests_total{service="payments",result="success"}[5m]))

# Example upstream retry ratio: only if retries counter and source align
sum(rate(proxy_upstream_retries_total{service="payments"}[5m]))
/
clamp_min(sum(rate(client_requests_total{service="payments"}[5m])), 1e-9)
```

Proxy retries counter và client requests có thể từ hai scopes/exporters với sampling khác nhau; chỉ diễn giải nếu metrics semantics khớp. Histogram p99 nên đi kèm throughput, success/error rate, timeout count và min sample count.

## 30. Tài nguyên dưới tải: cùng counter epoch và cùng node

Các counters phải đọc theo **delta cùng node/interface/SA epoch**, nhất là ngay sau thay đổi có restart hoặc HA migration:
 
- `node_network_receive_drop_total`/`transmit_drop_total` tăng phải gắn interface và thời gian.
- `nf_conntrack_insert_failed` (tên có thể khác) phải gắn gateway/node/namespace, không trộn nhiều nodes.
- IPsec SA encrypted/decrypted/replay counters **reset khi rekey** hoặc chuyển active HA member.
- Proxy `upstream_rq_retry`, `upstream_cx_connect_fail` counters có thể reset khi process restart.
- JVM GC cumulative count/reset khi restart và runtime version đổi.
 
Ví dụ: trước change gateway A1 có `ct_drops=10000`, sau HA failover active A2 có `ct_drops=50`. Không báo “giảm 99,5% drops” nếu là **hai counter epochs khác nhau**. Tương tự, hai snapshots `conntrack_count=2000` không loại được peak 200.000 giữa chúng vì đây là gauge.

### 30.1. Headroom và ngưỡng dừng

Không có một “CPU dưới 80%” phù hợp mọi hệ thống. Với service yêu cầu latency rất thấp, per-core CPU 70%, max event-loop queue hay conntrack 90% có thể đã nguy hiểm; với batch tasks CPU 95% có thể chấp nhận. **Ngưỡng resource headroom** phải dựa trên capacity model, SLO, autoscale/queue behavior và risk tolerance đã duyệt. Một resource metric vượt ngưỡng có thể kích hoạt **HOLD** ngay cả khi HTTP 200, vì chưa có đủ headroom cho traffic spike.



## 31. Nhiều cửa sổ quan sát: warm-up, steady state và peak

Hậu kiểm chỉ ở một thời điểm dễ bỏ lỡ **sự cố theo tải hoặc chu kỳ**. Chia cửa sổ rõ:
 
1. **T0 – Pre-change baseline:** lấy dữ liệu trong điều kiện còn lỗi, nếu an toàn và có sẵn.
2. **T1 – Deployment/transition:** ghi timestamps route/config/CA/Pod/HA, đánh dấu metric “transition”; không lấy làm steady-state baseline.
3. **T2 – Safety smoke:** số ít synthetic checks an toàn, TLS/mTLS/security negative tests, stop nếu lỗi nghiêm trọng.
4. **T3 – Warm-up:** cache/JIT/JVM/connection pools, DNS/TLS sessions ổn định; vẫn ghi errors, không cố bỏ qua outage thật.
5. **T4 – Representative load:** xác nhận RPS/hỗn hợp requests/connection rate nằm trong envelope, quan sát liên tục các SLI và nguồn lực.
6. **T5 – Peak or risk-trigger:** nếu peak không có trong thời gian change, chờ quan sát thụ động thời điểm thích hợp theo owner runbook, không tự ép tải.
7. **T6 – Extended follow-up:** TLS cert rotation, BGP/SA rekey, idle connection timeout, GC cycles, daily cron; kết luận giới hạn nếu chưa bao phủ.
 
**Không được tự đánh dấu PASS rồi bỏ qua T5/T6** nếu incident gốc chỉ xảy ra trong giờ cao điểm hoặc mỗi giờ. Có thể báo `FUNCTIONAL_VALIDATION_PASS, REPRESENTATIVE_LOAD_PENDING`; đó là báo cáo trung thực hơn `FIXED` khi chưa đủ coverage.

## 32. Ghi event timeline đồng bộ để đọc biểu đồ

Các events dễ gây sai kết luận:
 
- Route/BGP/BFD/SD-WAN preference đổi khi failover/failback.
- Firewall/NAT rule được deploy và session state migration.
- Cập nhật CA/truststore, cert rotation/rekey/mTLS policy.
- Kubernetes rollout, EndpointSlice/Service health, sidecar/xDS updates.
- Autoscaling, JVM GC pause và client pool/retry changes.
- Traffic peak, batch job/cron, DB failover.
 
```text
09:00:00Z  Baseline ends; 800 RPS, 1.9% failure
09:02:10Z  Change CHG-042 applied to canary gateway
09:02:50Z  Canary proxy config ACK observed
09:03:20Z  Smoke accepted, security negative test still rejects
09:05:00Z  Representative window begins at 790 RPS
09:12:00Z  Large response latency rises; backend pool pending grows
09:16:00Z  Canary HTTP 504 rate exceeds predefined guardrail
09:16:10Z  Rollout HOLD, incident owner investigates/initiates planned response
```

Đây là **timeline giả định**, không phải quy trình tự rollback. Các timestamps từ nhiều nodes cần NTP/clock offset; không đo one-way network latency bằng cách trừ clock khác host chưa đồng bộ. Event “HTTP 504 tăng sau change” cho thấy thời gian liên quan, nhưng cần request ID/upstream reason/queue/route để chứng minh change là nguyên nhân.

## 33. Ngưỡng dừng và rollback: quy định trước, không chọn sau

Ngưỡng phải có **đối tượng, cửa sổ, mẫu số, mức độ và người có thẩm quyền**:

| Guardrail minh họa | Phạm vi | Hành động quản trị |
| --- | --- | --- |
| TLS/PKIX validation errors > 0 từ đúng canary cohort | Any critical auth flow | HOLD ngay, owner kiểm trust/CA/SNI |
| Network connect timeout > 1% trong 5 phút và n đủ | Canary eligible attempts | HOLD, owner điều tra route/NAT |
| Client request error > 0,5% trong hai 5m windows | Request contract | Đánh giá/rollback theo change policy |
| Successful p99 > 700ms trong 2 cửa sổ có đủ samples | Load 600–900 RPS equivalent | HOLD hoặc rollback theo runbook |
| Conntrack insert_failed tăng cùng flow/scope | Gateway critical path | HOLD và network owner kiểm capacity |
| CPU throttling/queue tăng liên tục tới ngưỡng capacity | Canary tier | STOP expansion, review resource |
| Không đủ telemetry/traffic đại diện | Low n hoặc exporter down | INCONCLUSIVE/HOLD, không PASS |
 
**Tất cả ngưỡng chỉ là ví dụ.** Việc đòi “0 TLS failures” có thể khác thực tế production có khách hàng chưa tin CA; scope cần là **canary requests được kỳ vọng hợp lệ**. Tín hiệu lẻ có thể là false alert; severity và stop/rollback decision khác nhau theo business risk. Hành động thay đổi vẫn phải theo change owner/on-call.

### 33.1. Ba trạng thái quyết định

- **PASS:** đạt guardrails với coverage/độ tin cậy đủ, không có hồi quy bảo mật và các flow quan trọng.
- **HOLD/INCONCLUSIVE:** dữ liệu quá ít, tải chưa đại diện, metrics missing, nhiều thay đổi cùng lúc hoặc kết quả trái nhau.
- **FAIL/ROLLBACK_REQUIRED:** có bằng chứng và trigger đã chốt trước cho sự cố nghiêm trọng hoặc vượt guardrail; owner thực hiện rollback theo quy trình.

Không ghi `PASS` chỉ vì dashboard thiếu data hoặc log stream im lặng; một `up=0` cho exporter không phải 0 failures.

## 34. Security regression cần đi cùng performance validation

Một thay đổi firewall/VPN/TLS/CA có thể giảm lỗi đơn giản bằng cách **mở rộng quyền không cần thiết**. Thành công kỹ thuật phải đi kèm “negative tests” an toàn:
 
- Đúng source subnet/protocol được phép vẫn thông.
- Source/port không được phép **vẫn bị deny** theo policy (dùng logs/rule review hoặc lab, không dò quét production trái phép).
- TLS certificate/hostname verification vẫn bật; không `curl -k` hoặc TrustAll.
- mTLS client certificate còn được yêu cầu/validate, expired/untrusted cert không được chấp nhận (chỉ test âm tính trong lab).
- Proxy/WAF/NetworkPolicy giữ tenant/zone isolation.
- DNS không chuyển traffic đáng lẽ private qua public Internet.
- Return path không bypass stateful security hoặc gây asymmetric flow ngoài thiết kế.

**Phân biệt functional vs security:** HTTP 200 từ client đúng không nói client không được phép đã bị chặn. Nếu security evidence chưa đủ quyền, ghi `SECURITY_VALIDATION_PENDING`, không tự “tạm disable policy để test”.

## 35. Phân tầng dữ liệu tránh Simpson’s paradox

Một thay đổi có thể làm **tổng p95 tốt lên** chỉ vì nhiều traffic chuyển sang endpoint rẻ hơn, trong khi mọi backend quan trọng lại xấu đi. Ví dụ:
 
- Trước: 30% lightweight GET, 70% expensive POST.
- Sau: 80% GET, 20% POST.
 
Average/p95 chung có thể cải thiện dù **p95 POST** tăng, do request mix đổi. Vì vậy:
 
1. Phân tầng theo **endpoint/method**, response size, auth/tenant class.
2. Phân tầng theo **source region/site, IP family, backend zone, proxy route**.
3. Phân biệt **new vs pooled TCP/TLS connections**.
4. Dùng traffic weighting nhất quán khi so before/after nếu cần tính tổng chuẩn hóa.
5. Không chọn cohort theo outcome (“chỉ những requests thành công”) rồi gọi effect toàn bộ.
 
Simpson’s paradox là lý do kỹ thuật để giữ **request mix** làm một phần của validation contract, không chỉ nhìn đường tổng.

## 36. Confidence intervals, n và lỗi theo burst

Tỷ lệ lỗi đo được \(\widehat p=x/n\) có bất định. Ví dụ 2 failures/100 requests = 2%, nhưng với mẫu nhỏ, khoảng tin cậy có thể rộng, không chứng minh error budget “chắc chắn dưới 0,5%”. Nếu 0 failures trên 300 independent Bernoulli trials, **rule of three** cho cận trên 95% một phía xấp xỉ 1%, chưa đủ để chứng minh SLO 99,9% trong dài hạn.

**Giả định độc lập thường sai:** failures theo deploy/rekey, GC, burst load, backend hotspot; samples cùng 10 giây có thể tương quan. Cần phân tích **error episodes/run lengths**, thời gian bao phủ, traffic cohorts, không dùng n lớn từ 1 giây để khẳng định ổn định một ngày.

### 36.1. Đừng nhìn đi nhìn lại đến khi biểu đồ đẹp

Nếu liên tục thử rồi dừng vào lúc tìm được một 5-minute window không lỗi, có thể tạo **optional stopping/cherry-picking**. Định nghĩa trước minimum time, minimum sample counts, max observation, guardrails và run IDs. Khi n chưa đủ, trạng thái là inconclusive, không ép “PASS” chỉ vì hết giờ bàn giao.

## 37. Capture hai đầu khi hậu kiểm lỗi mạng còn xảy ra

Sau khi chỉnh return route, có thể cần chứng minh SYN/SYN-ACK đi đúng path trong một **đợt lỗi còn xảy ra**. Dùng read-only firewall flow logs và capture bounded tại:
 
1. Client/source: SYN, SYN-ACK, TLS records, HTTP timing (không giải mã payload).
2. Site A gateway: ingress, chosen egress, NAT/SA counters.
3. Site B gateway: WAN ingress/ESP decrypt, post-decrypt/ACL route.
4. Backend: ingress request, reply egress.
5. Return path: policy/state/route đến client.
 
```bash
# Chỉ trong lab hoặc cửa sổ capture được owner duyệt.
sudo timeout -s INT 12s tcpdump -i eth0 -nn -s 160 -c 50 \
  'host 198.51.100.20 and tcp port 443'
```

Trong thực tế, NAT/proxy làm 5-tuple đổi ở các ranh giới; ghi mapped tuples và exact interface/hook. Không nhìn thấy SYN-ACK trong pcap A **chưa chứng minh** server B không gửi. Kiểm capture drops, filters, offload, timestamps và capture coverage. Không bắt full packet vô hạn hay log body/tokens.

## 38. Các phép đối chứng read-only về routing và DNS

Sau khi sửa route/firewall, ngoài HTTP 200 cần kiểm chính luồng ứng dụng:
 
```bash
# Đúng source namespace/host theo quyền và IP ví dụ.
getent ahosts payments.internal.example
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8::20
ip -4 rule show
ip -4 route show table all
ss -s
```

`ip route get` là lookup tại local host, **không tự chứng minh packet đã đi qua WAN/VRF/PBR/firewall hoặc return path**. Route trong container Pod khác node host; IPv4 success không chứng minh IPv6 route đúng. Đối chiếu **DNS resolver/actual peer IP**, proxy path, BGP/failover state và app logs theo cùng UTC window.

**Nếu mới sửa DNS:** kiểm A/AAAA answer, TTL/cache, selected peer, TLS SNI/SAN và thực tế connection reuse. Đừng flush DNS caches toàn production để tạo phép thử đẹp; quá trình cache expiry chính là một điều kiện cần hậu kiểm.

## 39. Hậu kiểm lỗi gián đoạn: quan sát đủ chu kỳ

Nếu lỗi gốc xảy ra mỗi 60 phút khi VPN SA rekey, việc đo 15 phút ngay sau change **không bao phủ trigger**. Nếu lỗi chỉ ở giờ 800–1000 RPS, việc hậu kiểm 200 RPS không chứng minh peak đã khỏe.

Thiết kế theo nguyên nhân:
 
| Trigger cũ | Điều kiện bắt buộc hậu kiểm |
| --- | --- |
| DNS TTL/refresh | Bao phủ ít nhất một chu kỳ refresh thích hợp và actual client cache behavior |
| TLS cert/CA rotation | New handshakes và relevant rollout phases, không chỉ pooled connections |
| VPN SA rekey | Telemetry qua event rekey được phép quan sát, cùng SA epoch |
| BGP failover/failback | Route event có sẵn/passive; drills nếu được duyệt riêng |
| GC/DB pool under peak | Cửa sổ RPS/concurrency đại diện |
| NAT port exhaustion | New connection rate, max concurrent flows và available ports |
| Wi-Fi roaming | Client tại source/AP liên quan, log roam events trong thời gian đo |
| Kubernetes rolling deploy | Endpoint readiness, config propagation và reconnect behavior |
| Long-lived gRPC | Existing streams + new streams, idle timeout/deadline |

Không tự kích hoạt failover, rekey, restart gateway hay deploy lặp trên production để “bao phủ chu kỳ” nếu chưa có change approval. Có thể đánh dấu `PENDING_TRIGGER_OBSERVATION` và chủ động bàn giao follow-up monitoring.

## 40. Báo cáo “đã sửa” phải phân biệt ba loại bằng chứng

**A. Bằng chứng cấu hình:** rule/route/policy đã áp dụng đúng đối tượng, trạng thái active member và propagation event.

**B. Bằng chứng dataplane:** cùng source/5-tuple, gói đi và về qua path mong muốn; NAT/conntrack/SA/drop counters không còn triệu chứng ở cửa sổ đo.

**C. Bằng chứng trải nghiệm:** client thành công theo **business contract**, latency/error/resource guardrails trong tải đại diện, không có hồi quy khác.

Nếu chỉ có **A**, tình trạng là `CHANGE_APPLIED, NOT_VALIDATED`. Có **A+B** và một smoke test nhưng chưa có tải, tình trạng có thể là `FUNCTIONAL_PASS, LOAD_VALIDATION_PENDING`. Khi có **A+B+C** với coverage đủ và không bị security regression, mới báo **validation pass trong scope/time window**. Không tuyên bố “hệ thống sẽ không bao giờ lỗi” hoặc “sửa hết mọi tuyến” nếu dữ liệu chỉ bao phủ một vài cohorts.



## 41. Tình huống A — Một GET thành công sau sửa firewall, nhưng peak vẫn lỗi

**Bối cảnh:** Firewall stateful ở site B được chỉnh để cho phản hồi TCP/443 từ Payments về Checkout. 02:00 smoke GET 200; operator đề nghị đóng incident ngay.

**Dữ liệu giả định:**
 
```text
02:00Z: 50 RPS, HTTP 200, p95_success 110ms, CT insert_failed=0
09:00Z: 850 RPS, new connections 3,200/min,
        p95_success 210ms, p99_success 1,200ms,
        1.9% TCP connect timeout, CT insert_failed increases
Control site: 830 RPS, 0.2% timeout, no CT insert_failed increase
```

**Lập luận:** Smoke test chỉ xác minh một flow tại tải thấp. Khi tải và **connection creation rate** tăng, firewall/conntrack có dấu hiệu không đủ state capacity, nhưng counter aggregate cần gắn đúng gateway/epoch/5-tuple. Không đồng nhất p99 lớn với lỗi firewall nếu có backend queue/GC khác.

**Đo cần thêm:** source cohort, new vs pooled connection, NAT allocation failures, rule/session counters cùng gateway, CPU/qdisc, SYN/SYN-ACK hai bên, return route, app error IDs. **Kết luận:** `LOAD_VALIDATION_FAIL/HOLD` trong tải peak minh họa, không phải “đã sửa”.

**Bài học:** luôn đặt tải đại diện và guardrails cho **CPS/conntrack**, không chỉ RPS/HTTP status.

## 42. Tình huống B — p99 giảm nhưng error rate tăng vì timeout bị loại

**Bối cảnh:** Sau khi giảm application deadline từ 8 giây xuống 1 giây, dashboard p99 “successful requests” từ 1.800 ms xuống 450 ms.

**Dữ liệu:**
 
| Giai đoạn | p99 trên success | Timed-out requests | Eligible client requests |
| --- | ---: | ---: | ---: |
| Trước | 1.800 ms | 15 | 10.000 |
| Sau | 450 ms | 350 | 10.000 |

**Lập luận:** Hệ thống mới **loại bỏ những request chậm khỏi tập success sớm hơn**, khiến p99_success đẹp hơn nhưng tỷ lệ timeout tăng từ 0,15% lên 3,5%. Nếu business deadline yêu cầu trả response hợp lệ, thay đổi có thể làm **user experience tệ hơn**.

**Đo cần thêm:** request good-within-budget ratio, total error rate, actual service processing/queue, client retries, abandoned work và risk of retries. **Không** báo “p99 cải thiện 75%” như kết luận tổng thể, vì **mẫu thành công đã bị chọn lọc**.

**Bài học:** báo latency + failure distribution cùng denominator; timeout không được gán 0ms và không bị “ẩn” trong histogram.

## 43. Tình huống C — CPU 45% nhưng một core bị bão hòa bởi TLS handshake

**Bối cảnh:** Network gateway mới xử lý mTLS, average CPU toàn node ~45%. Tuy nhiên p99 của new connections tăng 10 lần lúc peak, trong khi existing keep-alive connections khỏe.

**Dữ liệu:**
 
```text
Gateway host CPU average: 45%
One crypto/softirq core: 100% sustained
New TLS handshakes: 450/s (vs 80/s baseline)
TLS handshake p99: 700ms (vs 65ms)
Pooled HTTP requests p99: 105ms
Handshake queue length: rising
```

**Lập luận:** Average CPU không phản ánh per-core/crypto bottleneck. Có thể TLS termination, security policy hoặc session-resumption regression làm CPU tăng. Không xác định ngay “sửa bằng tăng CPU” khi client library có thể đã tắt pooling hoặc NAT đổi đường.

**Đo cần thêm:** TLS versions/resumption, new connection rate, per-core/softirq, crypto queue, cgroup throttle, source/client pool config, gateway logs. **Hậu kiểm:** phân tầng theo new/pooled, không chỉ p99 tổng.

## 44. Tình huống D — Tải sau thấp hơn trước, p95 đẹp giả

**Bối cảnh:** Thay route giúp giảm p95 từ 300 ms xuống 160 ms, nhưng RPS thay đổi mạnh.

**Dữ liệu:**
 
```text
Before: 880 RPS, 70% expensive POST, p95=300ms
After:  190 RPS, 20% expensive POST, p95=160ms
No control cohort, no matching load window
```

**Lập luận:** Không đủ bằng chứng **change gây cải thiện latency**. Cả throughput và request mix cùng thay đổi; có thể p95 sẽ quay lại 300 ms khi giờ cao điểm. So trễ theo method và cùng load bucket; nếu chưa có đại diện peak, trạng thái **INCONCLUSIVE/PENDING_PEAK**.

**Đo cần thêm:** before/after matching RPS, endpoints, payloads, source region, TLS new connections, canary/control cùng giờ, app backend traces. Không tự tạo 880 RPS vào production; chờ tải tự nhiên hoặc dùng staging load được duyệt.

## 45. Tình huống E — HTTP 200 dưới canary nhưng return route sai cho IPv6

**Bối cảnh:** Site-to-site firewall được sửa cho `10.10.0.0/16→10.30.0.0/16`, mọi smoke test IPv4 đều qua. Client dual-stack ở site khác vẫn thỉnh thoảng timeout khi DNS trả AAAA.

**Dữ liệu:**
 
```text
Canary IPv4 GET: 1,000/1,000 success
Canary IPv6 GET: 23/100 connect timeouts
Destination server IPv6 SYN received; SYN-ACK return missing at client
IPv6 route/FW policy not included in change
```

**Lập luận:** Fix đúng **IPv4 scope** nhưng không giải quyết IPv6. Không tắt IPv6 toàn mạng để báo canary pass; cần kiểm expected IPv6 support, AAAA, source policy/return FIB, ICMPv6 PTB/ACL và endpoint SNI. Nếu IPv6 ngoài phạm vi thiết kế thì client selection/config vẫn phải được làm rõ.

**Hậu kiểm:** cohort theo IP family, actual peer IP, route/5-tuple và mixed-family fallback; ghi scope cụ thể thay vì “mọi kết nối site-to-site tốt”.

## 46. Tình huống F — NAT/conntrack tăng không tương xứng vì retry amplification

**Bối cảnh:** Sau fix packet loss, HTTP client được cấu hình retry nhiều hơn để “chắc chắn”. User-visible 5xx giảm, nhưng gateway NAT ports và backend CPU tăng đột biến dưới peak.

**Dữ liệu:**
 
| Metric | Trước | Sau |
| --- | ---: | ---: |
| Eligible client requests/s | 800 | 810 |
| Upstream attempts/s | 840 | 1.700 |
| New outbound connections/s | 190 | 820 |
| User-visible error rate | 0,7% | 0,3% |
| NAT port allocation failures | 0/min | 25/min |

**Lập luận:** Retry/connection amplification có thể tạo **bottleneck mới** dù error rate tạm giảm. Không tính 1.700 upstream attempts như 1.700 user requests. Cần kiểm retry budgets, timeouts, idempotency, backend saturation, actual NAT port consumption và peer connection reuse.

**Quyết định:** dựa guardrails/resource headroom đã duyệt, có thể **HOLD** rollout để ngăn regression khi peak hơn, không đơn giản gắn “PASS vì 0,3% thấp hơn 0,7%”.

## 47. Tình huống G — LB canary có request mix dễ hơn control

**Bối cảnh:** Gateway canary nhận 5% traffic nhưng hầu hết là `GET /health`/cache hit, control có nhiều `POST /authorize` qua DB.

**Dữ liệu:**
 
```text
Canary: 90% GET, 10% POST, 400 RPS, p99 90ms
Control:  30% GET, 70% POST, 790 RPS, p99 500ms
```

**Lập luận:** p99 canary thấp hơn **không chứng minh** gateway fix thành công; request mix và RPS khác. Cần so một cohort như `POST /authorize` từ cùng source/zone/payload, hoặc dùng traffic-mix-weighted comparison sau khi đảm bảo đủ số mẫu.

**Bài học:** canary không tương đương randomized controlled trial nếu LB policy/tenant routing làm chọn khác nhau. Không tự tăng canary tới 100% chỉ để “lấy số đẹp”.

## 48. Tình huống H — Dashboard phẳng vì exporter chết, không phải lỗi biến mất

**Bối cảnh:** Một thay đổi proxy config làm exporter metrics mất kết nối với Prometheus. Dashboard HTTP 5xx hiển thị đường 0%, operator tưởng fix đã đạt.

**Dữ liệu:**
 
```text
09:04Z: exporter scrape failed (up=0)
09:04Z–09:12Z: no request-duration/error samples
09:07Z: application logs report 503 from some requests
09:13Z: exporter restored; metrics appear again
```

**Lập luận:** Absence of metric khi exporter down **không phải 0 errors**. Một query PromQL trả empty vector hoặc UI “0” do dashboard fallback chưa chứng minh tình trạng khỏe.

**Đo cần thêm:** target `up`, scrape duration/gaps, missing telemetry fraction, client/app access logs và tracing. **Quyết định:** `INCONCLUSIVE/HOLD` cho cửa sổ thiếu dữ liệu; không cộng khoảng trống vào denominator success.



## 49. Tình huống I — TLS 200 qua pooled connections, new handshakes gặp PKIX lỗi

**Bối cảnh:** Gateway phục vụ cert mới sau change. Probe keep-alive được tạo trước rollout tiếp tục trả 200, nhưng Java services tạo connection mới có `SSLHandshakeException: PKIX path building failed` ở một số requests.

**Dữ liệu giả định:**
 
```text
Existing TLS sessions: 500 HTTP requests, 500 success
New TLS sessions to ingress A: 80/80 success
New TLS sessions to ingress B: 25/100 PKIX failures
Ingress B: served chain missing new intermediate
Client Java runtime: approved root trusted; SNI correct
```

**Lập luận:** Smoke test dựa vào sessions tái sử dụng không kích hoạt certificate validation handshake mới. Điều tra **server-sent chain per replica**, Java TrustManager/truststore và SNI, không nhập leaf bừa bãi hoặc tắt hostname verification.

**Hậu kiểm:** cùng client JDK/SSLContext, new và pooled connection cohorts, đúng Host/SNI, TLS errors/handshake p99, active LB backends, trust anchors và negative mTLS tests. Chỉ `PASS` khi những paths phải hoạt động đã được kiểm đủ.

## 50. Tình huống J — GET nhỏ khỏe, file lớn lỗi vì PMTU trên VPN backup

**Bối cảnh:** Route đã được chuyển từ private circuit sang IPsec backup, health GET trả 200. Khách hàng báo xuất báo cáo 2 MiB thỉnh thoảng treo và p99 download latency tăng.

**Dữ liệu:**
 
```text
GET /health 512B response: 600/600 success, p99 130ms
GET /report 2MiB response: 28/50 success, 22 timeouts
IPsec route selected for affected site
TCP data retransmissions spike after initial TLS success
ICMPv4 fragmentation-needed blocked on return policy (hypothesis)
```

**Lập luận:** Pattern theo **size/path** phù hợp PMTU/MSS/ICMP black hole, nhưng cũng có thể do backend streaming, gateway buffer hoặc traffic policing. Không suy từ smoke GET rằng toàn tuyến khỏe. **Không** tải file nhiều lần để tái hiện trên production; dùng passive size cohorts và bounded lab transfers.

**Hậu kiểm:** kiểm SYN MSS, effective MTU, DF/PTB evidence, server send/ACK, qdisc drops, response-size latency và đúng IPv4/IPv6 policy. Chỉ thay MSS clamp/ICMP/firewall theo change approval.

## 51. Tình huống K — Counters “giảm mạnh” do HA node chuyển active

**Bối cảnh:** Sau change, active gateway chuyển từ A1 sang A2. Dashboard “retransmission/drop total” giảm từ 2.000.000 xuống 250, operator tính tỷ lệ giảm 99,99%.

**Dữ liệu:**
 
```text
Before: device=A1, uptime=35d, counter_epoch=A1-boot
After:  device=A2, uptime=3d,  counter_epoch=A2-boot
App error rate: still 1.2% for one tenant
Route/SA members: changed
```

**Lập luận:** Đây là **hai nguồn counters khác nhau**, không thể trừ trực tiếp. Sau HA event, TCP/conntrack/SA counters có thể reset hoặc chuyển nơi lưu. Kết luận cải thiện 99,99% là sai.

**Bước đúng:** ghép node/member/SA SPI/epoch, lấy rate theo cửa sổ và đối chiếu client errors cùng traffic. Quan sát state sync và return route sau HA; không clear statistics để làm chỉ số “khởi đầu đẹp”.

## 52. Tình huống L — Gateway 504 vì backend DB queue, không phải đường mạng đã sửa

**Bối cảnh:** Sau khi sửa NAT, TCP connect và TLS tốt, nhưng p99 client total vẫn 9 giây trong giờ peak, gateway HTTP 504 tăng. Nhóm mạng dự định tiếp tục đổi route.

**Dữ liệu:**
 
```text
DNS p95 2ms; TCP connect p95 14ms; TLS p95 27ms
Gateway upstream connect: fast
Backend request processing p99: >8s at 900 RPS
DB connection pool pending: 1,500
Gateway HTTP 504 deadline: 8s
```

**Lập luận:** Path DNS/TCP/TLS tới gateway tốt trong mẫu; backend pool/DB là hướng chính. Cần xác minh gateway upstream response code details và backend trace, không mặc định mọi HTTP 504 là WAN packet loss.

**Hậu kiểm:** phân riêng **network remediation validation** và **service end-to-end validation**. Có thể route fix đã giải quyết lỗi TCP nhưng overall user SLO vẫn FAIL vì dependency khác; báo rõ hai sự thật thay vì sửa route theo cảm tính.

## 53. Tình huống M — “Cải thiện” nhờ vô hiệu certificate verification

**Bối cảnh:** Client có PKIX failures sau đổi CA. Một kỹ sư đổi HTTP client sang all-trusting TrustManager trong canary, TLS errors giảm về 0, p99 thành công.

**Lập luận:** Đây là **security regression nghiêm trọng**: client không còn xác minh danh tính/chuỗi PKI, dễ bị MITM. Không được gọi thành công, dù p99/5xx metrics đẹp.

**Kết luận:** `SECURITY_VALIDATION_FAIL` theo guardrails, owner cần khôi phục verification theo change policy rồi xác định root cause thật: missing intermediate, wrong truststore, SAN/SNI, expired cert hoặc mTLS. Không được dùng `curl -k`, `verify=false` hay disable authz như cách vá production.

**Hậu kiểm đúng:** TLS chain, approved truststore/SSLContext, SAN, hostname verification, client cert validation; kiểm negative tests trong lab và xác nhận policy không mở rộng ngoài scope.

## 54. Tình huống N — Failback sau một giờ gây lỗi dù cửa sổ 30 phút PASS

**Bối cảnh:** Route correction được kiểm trong 30 phút ngay sau failover từ private sang VPN. Một giờ sau, private circuit phục hồi, route failback; chỉ các long-lived TCP/gRPC sessions bắt đầu lỗi.

**Dữ liệu:**
 
```text
09:00–09:30Z: VPN active, p99_success=280ms, errors=0.1%
10:00Z: BGP preferred route moves back to private at A
10:00:08Z: B return FIB still VPN; stateful firewall drops replies
10:00–10:01Z: gRPC stream resets and connect timeouts
```

**Lập luận:** Validation ban đầu **đúng trong trạng thái VPN active**, nhưng chưa bao phủ **failback transition và existing sessions**. Không coi lần đo đầu sai; báo scope/time limitations và bổ sung trigger theo sau.

**Bước đúng:** route/return policy cả hai sites, BGP/BFD timeline, firewall/NAT/conntrack state, old/new connection cohorts, gRPC deadlines. Không tự tạo failback production khi chưa được phép; dùng passive event data hoặc drill có phê duyệt.

## 55. Tình huống O — Load generator bão hòa nhưng lỗi bị quy backend

**Bối cảnh:** Trong staging, load tool được đặt target 1.000 RPS. Tool báo chỉ đạt 650 RPS, latency p99 tăng và connect timeouts. Backend CPU 30%, gateway queue bình thường.

**Dữ liệu:**
 
```text
Generator CPU single core: 100%
Generator open file handles: near limit
Actual dispatched RPS: 650 (target: 1,000)
Generator local ephemeral ports: high TIME_WAIT
Backend ingress: 640 RPS, low error rate
```

**Lập luận:** bottleneck **nằm ở client load generator**, chưa có bằng chứng backend không chịu 1.000 RPS. “Target RPS” không đồng nghĩa actual arrival rate; thời gian đo của client có thể gồm chờ scheduling local. Cần kiểm generator CPU, FDs, socket availability, queues, dropped scheduled arrivals và path network tới target.

**Hậu kiểm:** ghi đạt hay không đạt traffic envelope. Nếu tool không tạo được 1.000 RPS, trạng thái `INCONCLUSIVE – LOAD_NOT_ACHIEVED`, không FAIL backend hoặc PASS capacity. Mở rộng load generators cũng phải theo approval/staging resource budget.

## 56. Tình huống P — Rò rỉ connection state chỉ xuất hiện sau soak

**Bối cảnh:** Sau khi tăng client read timeout, HTTP error và latency tốt trong 10 phút. Nhưng 2 giờ sau gateway mở quá nhiều idle connections và memory tăng, p99/503 xuất hiện.

**Dữ liệu giả định:**
 
```text
00:10 after change: p99 240ms, errors 0.2%, RSS 2.2GiB
01:00 after change: p99 270ms, errors 0.3%, RSS 3.0GiB
02:00 after change: p99 1.6s, errors 2.4%, RSS 5.8GiB
Open sockets: 8k → 19k → 42k under similar RPS
Connection pool idle eviction failures observed
```

**Lập luận:** 10 phút đầu không đại diện **long-lived resource accumulation**; nghi connection leak/idle timeout mismatch, buffer retention, server/client pool hoặc periodic cleanup, nhưng còn phải kiểm caches/GC/autoscale changes trước khi gọi leak.

**Bước đúng:** phân tách heap used/committed/native memory, per-connection lifetime, idle vs active sockets, GC/FD quotas, process uptime/restarts, request mix và long-run RPS. Không tự tăng memory limit/chỉnh kernel keepalive để che leak khi chưa rõ nguyên nhân. Run soak ở môi trường kiểm soát hoặc passive production follow-up có guardrails.

### 56.1. Tóm tắt 16 tình huống A–P

| Ca | Mẫu lỗi hậu kiểm | Dấu hiệu không được bỏ qua |
| --- | --- | --- |
| A | Smoke 200 nhưng peak CT fail | Connect timeout, new CPS, CT errors |
| B | p99 đẹp do deadline ngắn | Timeout rate tăng |
| C | CPU avg thấp, crypto core full | Per-core/handshake queue |
| D | RPS thấp hơn nên p95 đẹp | Matched load/request mix |
| E | IPv4 PASS, IPv6 fail | Family-specific route/ACL |
| F | Retry che errors nhưng NAT cạn | Client vs upstream attempts |
| G | Canary nhận traffic dễ | Stratified comparison |
| H | Metrics 0 do exporter down | Scrape coverage và logs |
| I | Pooled TLS tốt, new handshake PKIX | Per-replica certificate chain |
| J | GET nhỏ tốt, payload lớn fail | PMTU/MSS/packet trace |
| K | Drop counter “giảm” sau HA | Node/counter epoch |
| L | Network fix tốt, DB queue 504 | Per-hop latency/provenance |
| M | TLS success nhờ TrustAll | Security regression |
| N | Failback trễ mới lỗi | Long-lived sessions/return path |
| O | Generator không đạt target RPS | Actual dispatched rate/tool bottleneck |
| P | Resource leak sau nhiều giờ | Connections/RSS vs duration |



## 57. Lab tổng hợp: xác minh một thay đổi return-route/firewall dưới tải đại diện

### 57.1. Môi trường, mục tiêu và giới hạn

**Lab này dùng dữ liệu giả lập; không cần chạy load test production.**

Giả định một hệ thống:
 
- **Client:** `checkout` ở site A gọi `https://payments.internal.example/authorize` qua TLS/mTLS và gateway.
- **Transit:** site-to-site private WAN primary, IPsec VPN backup, firewall stateful/NAT ở hai site.
- **Backend:** `payments-api` ở site B, proxy terminates TLS, handler gọi DB.
- **Lỗi gốc:** trong giờ peak, sau route flip một số TCP SYN-ACK về interface sai và bị drop.
- **Thay đổi:** network owner cập nhật return-route tracking và firewall stateful policy theo change ID được duyệt.
- **Mục tiêu:** giảm connect timeouts và end-to-end tail latency **mà không mở rộng security boundary**, với traffic và resource envelope tương đương baseline.

Nếu muốn chạy trong môi trường thực hành riêng, cần service owner cấp endpoint read-only/synthetic an toàn, test identities, giới hạn RPS/concurrency/duration và owner giám sát. **Không thực hiện payment authorization thật** bằng script gửi nhiều POST, và không cưỡng ép VPN failover trên production.

### 57.2. Điều kiện chấp nhận minh họa

```text
RUN_ID=RV-LAB-20261208
Change ID=CHG-EXAMPLE-042
Source=checkout site A, same version/source VLAN/VRF/tenant
Target=payments.internal.example:443, same SNI, TLS verification ON
Traffic envelope: 750–850 client requests/s, mix 60% GET, 30% POST, 10% gRPC
Window: 30min at representative steady state after transition
Success contract: business response OK; TLS/mTLS and authz valid
Guardrails (illustrative only):
  client failure ratio <=0.5% with adequate denominator/coverage
  successful request p95 <=250ms, p99 <=700ms
  no sustained CT insert_failed/NAT port allocation errors
  no significant NIC/qdisc loss/retrans spike vs matched baseline
  CPU/GC/socket/FD/DB queue retain pre-agreed headroom
  unauthorized flows remain denied; TLS verification not bypassed
Rollback/HOLD owner: network SRE and application on-call
```

Các giá trị này thuộc bài tập, không tự làm thành company SLO. Trong bài lab, `POST` và gRPC chỉ là **passive traffic metrics được cung cấp sẵn**, không phải yêu cầu người học gửi transactions.

### 57.3. Sơ đồ luồng đo

```mermaid
flowchart LR
    A["Checkout A<br/>client SLI"] --> G1["Firewall/NAT A<br/>FIB, conntrack"]
    G1 --> W["Private or VPN WAN<br/>loss/RTT/MTU"]
    W --> G2["Firewall/NAT B<br/>reply state"]
    G2 --> P["Payments ingress<br/>TLS/503/504"]
    P --> B["Payment app<br/>CPU/GC/pools"]
    B --> D["DB dependency"]
    A -. "request ID/timings" .-> O["Observability"]
    G1 -. "state/drop counters" .-> O
    G2 -. "reply path/SA counters" .-> O
    P -. "upstream latency/status" .-> O
    B -. "queue and business outcome" .-> O
```

Nguồn truth chính cho client-visible failures là **client/proxy downstream SLI**, không phải `HTTP requests completed at backend`, vì các kết nối thất bại trước backend có thể không tạo backend metric. Gateway counters có thể aggregate; không tự gán toàn bộ drop count cho `checkout`.

### 57.4. Dataset A — Before/after ở tải tương đương

| Chỉ số | Before 08:00–08:30 UTC | After 09:00–09:30 UTC |
| --- | ---: | ---: |
| Client eligible requests | 1.440.000 | 1.440.000 |
| Average RPS | 800 | 800 |
| Request mix | 60/30/10 | 60/30/10 |
| Client failures | 25.920 | 4.320 |
| Client error rate | 1,8% | 0,3% |
| p95 successful end-to-end | 310 ms | 190 ms |
| p99 successful end-to-end | 880 ms | 420 ms |
| Client connect timeouts | 18.000 | 800 |
| Gateway CT insert_failed increase | 420 | 0 |
| NAT allocation failure increase | 110 | 0 |
| Gateway CPU p95 | 66% | 65% |
| TCP retransmit rate | 2,4% | 0,8% |
| Security negative controls | PASS | PASS |

**Đáp án câu 1 — mức cải thiện quan sát:** failures giảm từ 1,8% còn 0,3%, giảm **1,5 điểm phần trăm** và xấp xỉ **83,3% relative**. p95_success giảm 120 ms, p99_success giảm 460 ms. Tuy nhiên đây chỉ là **so sánh quan sát**, chưa tự chứng minh đổi route là nguyên nhân duy nhất: phải đối chiếu control cohort, version/config changes và dataplane evidence.

**Đáp án câu 2 — mẫu số:** 4.320/1.440.000 = 0,3%, gồm các client failures theo hợp đồng; không tính HTTP upstream retries như client attempts. `1.440.000/1.800s = 800 RPS` phù hợp với average RPS.

**Đáp án câu 3 — tài nguyên:** CT insertion errors và NAT allocation errors không tăng trong counter epoch được so; CPU p95 gần như không đổi. Đây là dữ liệu hỗ trợ, nhưng vẫn cần peak transient, queue/concurrency và node/epoch checks. Không nói “không có network loss” chỉ vì interface drops thấp; TCP retrans vẫn 0,8% theo cách đo đã định.

**Đáp án câu 4 — quyết định:** nếu canary/control, sample coverage và negative security tests đầy đủ, các SLI đạt ngưỡng minh họa thì **PASS trong cohort/load/window này**. Nếu không có kiểm path/return route hoặc có thay đổi đồng thời chưa giải thích, nên báo **FUNCTIONAL_PASS, CAUSAL_ATTRIBUTION_LIMITED** thay vì root cause chắc chắn.

### 57.5. Dataset B — Sau đổi route, workload mix lệch nên không so được

```text
Before:
  800 RPS, 70% POST /authorize, 30% GET /lookup
  p95_success=300ms, p99_success=880ms, errors=1.1%

After:
  190 RPS, 15% POST /authorize, 85% GET /lookup
  p95_success=170ms, p99_success=330ms, errors=0.1%
No matched control cohort; no peak observation
```

**Lời giải:** sau có vẻ tốt hơn, nhưng tải thấp và phân bố request nhẹ hơn. Không thể gán improvement cho change. **HOLD/INCONCLUSIVE về representative-load validation**, dù smoke/security functional có thể PASS. Chờ passive peak traffic hoặc phân tích theo per-endpoint load buckets; không chủ động gửi 800 RPS production để lấp thiếu dữ liệu.

### 57.6. Dataset C — Timeout sớm làm p99_success đẹp nhưng user error tệ

```text
Before: 20,000 eligible requests
        30 timeouts, p99_success=1,400ms, timeout budget=8s
After:  20,000 eligible requests
        500 timeouts, p99_success=350ms, timeout budget=1s
Backend queue work continues despite client timeout
```

**Lời giải:** before timeout ratio = 0,15%; after = 2,5%. Tỷ lệ lỗi tăng 2,35 điểm phần trăm trong khi p99_success giảm 1.050 ms do **slow requests bị cắt sớm**, không phải dịch vụ trở nên nhanh. Nếu acceptance failure <=0,5%, **FAIL**. Cần kiểm deadline/client retries/backend queue và resource waste, không chỉ latency histogram.

### 57.7. Dataset D — Canary tốt nhưng thiếu metrics trong cửa sổ peak

```text
09:00–09:10Z: 800 RPS, errors=0.2%, p99_success=440ms
09:10–09:20Z: exporter up=0, request metric missing
09:13–09:18Z: app logs mention TLS timeout and 503 bursts
09:20–09:30Z: 820 RPS, errors=0.3%, p99_success=420ms
```

**Lời giải:** không thể dùng 2 cửa sổ 10 phút là “30 phút không có lỗi”. Cửa sổ giữa **UNKNOWN**, lại có evidence app errors. Kết luận là **HOLD/INCONCLUSIVE**, phục hồi telemetry/đối chiếu logs và xác nhận workload coverage. Không ghi missing metrics = zero errors.

### 57.8. Dataset E — Resource saturation ngay khi mở rộng canary

| Chỉ số | Canary 5% | Canary 25% |
| --- | ---: | ---: |
| Effective RPS tới canary | 40 | 200 |
| Successful p99 | 210 ms | 620 ms |
| Client error ratio | 0,1% | 0,4% |
| CPU average | 35% | 57% |
| Crypto-core busy | 48% | 98% |
| TLS handshake queue depth | 4 | 280 |
| Connection pool pending | 0 | 75 |
| Conntrack insert_failed delta | 0 | 0 |

**Lời giải:** error ratio và p99 **có thể chưa vượt thresholds minh họa** (p99 620<700, errors 0,4%<0,5%), nhưng crypto core gần 100%, queue đang tích lũy; **không đủ headroom** để mở canary lên 100% an toàn. Hành động hợp lý: **HOLD expansion** theo resource guardrail và owner capacity review. Nếu không có quota/threshold được chốt trước, không tự tạo một rule “98% CPU ⇒ rollback ngay” sau khi xem data; ghi risk assessment và quyết định owner.

### 57.9. Bảng quyết định thực hành

| Run | Functionality | Representative load | Error/latency | Resource | Coverage | Kết luận |
| --- | --- | --- | --- | --- | --- | --- |
| Dataset A | PASS | PASS | PASS | PASS | Giả sử đầy đủ | PASS có phạm vi |
| Dataset B | PASS | **Không** | Chưa so được | Không đủ | Peak thiếu | HOLD/INCONCLUSIVE |
| Dataset C | Partial | PASS | **FAIL** | Queue risk | Đầy đủ | FAIL/owner rollback evaluation |
| Dataset D | Chưa chắc | PASS một phần | Missing middle window | Missing | **FAIL coverage** | HOLD |
| Dataset E | PASS | Canary 25% | Trong ngưỡng | **Headroom thấp** | Cần thêm | HOLD expansion |

Đây là **bài tập quyết định dựa trên runbook giả định**, không phải policy tự động cho production.

### 57.10. Worksheet bàn giao lab

```text
RUN_ID / CHANGE_ID / approved scope / owner:
Before baseline period and source cohorts:
After validation window, warm-up and peak coverage:
Actual RPS / concurrency / new connections / protocol mix:
Eligible request denominator, retries and upstream attempts:
Client success/error/timeout counts by source/backend/family:
p50/p95/p99_success and completion-budget SLI:
Request duration histogram instrumentation and bucket layout:
DNS/TCP/TLS/TTFB/stage measurements and limitations:
CPU per-core/quota throttling, memory/GC, FDs/pools:
NAT/conntrack and firewall counters with device/epoch:
NIC/qdisc/TCP retrans/MTU, gateway/VPN route changes:
Control cohort and simultaneous confounders:
Clock sync/UTC events and scrape gaps:
Security negative controls and authz/mTLS integrity:
Which guardrail passed/failed/not measurable:
Observed cause boundary, counterexamples and unknowns:
Decision PASS / HOLD / FAIL within scope; who approved:
Rollback or follow-up observations; retention and cleanup:
```

**Tiêu chí đạt lab:** không kết luận PASS khi tải so sánh sai, không cộng các p99 của hops, không biến timeouts thành latency 0, không coi missing telemetry là 0, không dùng all-trusting TLS manager và có ngưỡng/hành động được chốt trước. Người học phải giải thích **vì sao số liệu cho phép hoặc chưa cho phép kết luận**.



## 58. Bài tập tự kiểm tra có đáp án

### Bài 1 — Một HTTP 200 chứng minh đã sửa xong?

**Đáp án:** không. Nó chứng minh một client request thành công ở một thời điểm/đường đi. Cần tải đại diện, error rate, latency, resource headroom, nguồn/đích liên quan và security regression checks.

### Bài 2 — “Change applied” khác “validated” ở đâu?

**Đáp án:** applied là cấu hình đã có; validated cần bằng chứng dataplane cho flow và user-visible SLI trong điều kiện được định nghĩa. Config diff không bảo đảm route/firewall phản hồi đúng.

### Bài 3 — Lỗi gốc chỉ xảy ra giờ cao điểm, kiểm 3 giờ sáng được không?

**Đáp án:** có thể làm smoke test trước, nhưng chưa thể kết luận tải đại diện. Dùng passive peak window hoặc staging load đã duyệt; ghi `LOAD_VALIDATION_PENDING`.

### Bài 4 — Trước 800 RPS p95=320ms, sau 100 RPS p95=150ms

**Đáp án:** không kết luận change giúp p95 giảm 170ms một cách nhân quả vì RPS/mix khác. Cần same-load cohorts/control hoặc nêu inconclusive.

### Bài 5 — Tải đại diện chỉ cần cùng RPS?

**Đáp án:** chưa. Cần concurrency, new-connection/TLS handshake rates, request mix, payload sizes, cache ratio, IP family, regions và retries.

### Bài 6 — Goodput khác throughput?

**Đáp án:** throughput đếm work/bytes/attempts; goodput đếm công việc **thành công theo hợp đồng**. Retries có thể tăng upstream throughput nhưng không tăng user goodput.

### Bài 7 — Một client request bị proxy retry 3 lần được đếm thế nào?

**Đáp án:** client denominator vẫn 1 eligible request; upstream attempts là 3, ghi riêng retries/latency/resource cost.

### Bài 8 — p99 của từng hop cộng lại có ra p99 end-to-end?

**Đáp án:** không. Percentile của tổng không bằng tổng percentiles, vì các tail events có thể xảy ra trên các requests khác. Dùng end-to-end distribution và per-request trace.

### Bài 9 — Một HTTP timeout được gán 0ms trong histogram được không?

**Đáp án:** không. Timeout có thể chưa hoàn thành nên duration bị censored; báo error/timeout ratio và measurement budget riêng, không làm p99 đẹp giả.

### Bài 10 — Vì sao p99_success giảm sau giảm deadline?

**Đáp án:** các requests chậm có thể bị timeout sớm và biến mất khỏi successful set. Nếu timeout rate tăng, user experience có thể xấu đi.

### Bài 11 — p99 của hai backends có thể lấy trung bình?

**Đáp án:** không. Cần aggregate histogram/raw samples với weights đúng; average of percentiles không là percentile của hỗn hợp.

### Bài 12 — Prometheus classic histogram cần giữ label nào?

**Đáp án:** giữ `le` trong `sum by (le,...)` khi muốn `histogram_quantile`; các buckets phải tương thích và metric thực có sample coverage.

### Bài 13 — Prometheus query trả rỗng khi exporter down

**Đáp án:** rỗng không phải 0 errors. Kiểm `up`, scrape gaps, app logs và minimum eligible sample count; trạng thái thường HOLD/INCONCLUSIVE.

### Bài 14 — HTTP 200 có luôn nghĩa gRPC OK?

**Đáp án:** không. gRPC HTTP/2 có thể trả HTTP 200 nhưng `grpc-status` nonzero trong trailers. Ghi service-level RPC outcome.

### Bài 15 — Cần đo CPU trung bình hay per-core?

**Đáp án:** cả hai tùy bottleneck. Per-core/crypto/softirq và cgroup throttling có thể bão hòa khi host avg CPU thấp.

### Bài 16 — Container CPU 50% nhưng p99 tăng

**Đáp án:** kiểm quota throttling, event-loop queue, GC pauses, TLS crypto core, DB queues và network; 50% host average không loại saturation.

### Bài 17 — Heap committed tăng có chắc memory leak?

**Đáp án:** không. JVM/cache có thể warm và committed memory không giảm. Kiểm used heap qua GC, native RSS, connection lifetime, steady traffic và xu hướng đủ lâu.

### Bài 18 — `TIME-WAIT` tăng có chắc cạn ephemeral ports?

**Đáp án:** không. Cần local source-port range, 5-tuples, reuse rules, actual allocation failures, connection rate, NAT translation capacity.

### Bài 19 — Conntrack `count/max` thấp sau incident

**Đáp án:** snapshot gauge có thể bỏ lỡ peak. Kiểm per-time-series count, insert_failed/drop counters theo đúng node/epoch và new-flow outcomes.

### Bài 20 — Counter drops giảm sau HA failover

**Đáp án:** có thể chuyển sang node/counter epoch khác; không trừ across members. Ghép device/member/SPI/boot/rekey epoch và normalized rate.

### Bài 21 — `tcpdump dropped by kernel` có phải WAN loss?

**Đáp án:** thường đó là capture path packet loss, không tự là WAN loss. Kiểm capture buffer/filter/CPU và two-point network evidence.

### Bài 22 — NIC errors = 0 có chứng minh network không lỗi?

**Đáp án:** không. Lỗi có thể ở upstream ISP, firewall policy, NAT, tunnel, TCP, TLS hay backend. Cần đúng dataplane boundary and flow.

### Bài 23 — GET nhỏ khỏe, large response fail

**Đáp án:** nghi PMTU/MSS/ICMP PTB, queue/streaming và tải size-specific. Đo packet size/ACK/retrans/tunnel MTU, không thay MTU bừa bãi.

### Bài 24 — Tại sao phải phân IPv4 và IPv6?

**Đáp án:** DNS A/AAAA, route, ACL và PMTU khác nhau. Hậu kiểm chỉ IPv4 không tự bảo đảm dual-stack traffic khỏe.

### Bài 25 — New TLS sessions fail, pooled sessions vẫn 200

**Đáp án:** nghi certificate chain/CA/SNI/rotation/TLS handshake hoặc new connection resource; phân cohort, giữ verification, đọc JSSE/ingress logs.

### Bài 26 — Có nên `curl -k` để “xanh” smoke test?

**Đáp án:** không. Bypass certificate/hostname validation thay đổi security contract; success không là validation PASS. Fix đúng chain/trust/SAN với owner.

### Bài 27 — Tại sao cần negative security controls?

**Đáp án:** để chứng minh thay firewall/PKI không vô tình cho phép source/protocol không được phép hoặc bỏ mTLS/authz. Nếu chưa có quyền test, ghi pending, không tự scan production.

### Bài 28 — Canary 5% có ít requests hơn control

**Đáp án:** cần đủ sample size/time và cohorts cùng request mix, load, regions. Không so p99 raw hai nhóm khác workloads để tuyên bố fix.

### Bài 29 — Simpson’s paradox trong performance?

**Đáp án:** tổng p95 có thể cải thiện do tỷ trọng requests nhẹ tăng, dù p95 của nhóm POST nặng xấu đi. Phân tầng theo endpoint/method và chuẩn hóa mix.

### Bài 30 — Giai đoạn warm-up có phải xóa errors khỏi log?

**Đáp án:** không. Có thể tách nó khỏi steady-state summary theo plan định trước, nhưng vẫn báo error impacts; không giấu outage trong warm-up.

### Bài 31 — Khi nào rollout HOLD?

**Đáp án:** khi telemetry thiếu, load chưa đại diện, mẫu quá ít, security pending hoặc resource headroom thấp dù latency còn trong ngưỡng. Ngưỡng và owner phải được chốt trước.

### Bài 32 — Một request 503 từ proxy và 503 từ backend khác nhau?

**Đáp án:** đều là HTTP 503 client-visible nhưng nguồn gây lỗi khác. Cần response flags/details, upstream host/retries và backend logs/request ID để khoanh.

### Bài 33 — Hậu kiểm có cần chờ BGP failback không?

**Đáp án:** nếu lỗi gốc xảy ra khi failback, cần coverage event đó bằng passive monitoring hoặc drill được phê duyệt; nếu chưa có, ghi `PENDING_TRIGGER_OBSERVATION`.

### Bài 34 — Một exporter down giữa peak, có thể tính time window đó 0% errors?

**Đáp án:** không. Đây là missing data, có thể có errors trong app logs. Ghi coverage gaps và chuyển status inconclusive.

### Bài 35 — Open-loop generator có rủi ro gì?

**Đáp án:** khi hệ thống chậm, arrivals vẫn đến, backlog và concurrency có thể tăng; cần hard caps/timeouts/stops. Không tự tạo tải production để khắc phục coordinated omission.

### Bài 36 — Closed-loop generator luôn đủ cho peak capacity?

**Đáp án:** không. Khi latency tăng, arrival rate của generator giảm (coordinated omission), có thể che bottleneck. Đo achieved vs target RPS, dispatched/late/skipped iterations.

### Bài 37 — 0 failures trong 300 requests chứng minh error rate <0,1%?

**Đáp án:** không. Với Bernoulli trials độc lập, cận trên 95% một phía xấp xỉ 3/300 = 1%; giả định này còn có thể sai khi lỗi theo burst.

### Bài 38 — Sau change có p99 tốt nhưng TLS bypass verification

**Đáp án:** security regression **FAIL**, không được công bố PASS. Khôi phục kiểm certificate/hostname theo approved PKI policy rồi hậu kiểm lại.

### Bài 39 — Một gateway CT insert_failed counter tăng nhưng errors không tăng

**Đáp án:** đây là early capacity warning đáng điều tra; có thể liên quan background flows/counter epoch. Kiểm same gateway, traffic group, drop semantics và headroom; HOLD nếu guardrail đã định bị vượt.

### Bài 40 — Làm sao viết kết luận khi chưa có peak load?

**Đáp án:** “Config applied, functional smoke and security controls PASS trong tải thấp; representative-load validation chưa đủ vì peak envelope chưa xảy ra. Chưa kết luận latency/error/resource dưới peak; tiếp tục passive monitoring theo runbook, owner và stop criteria.” Không viết “đã sửa triệt để”.



## 59. Hỏi–đáp vận hành khi theo dõi sau thay đổi

### 59.1. Nếu một HTTP GET 200 thì sao còn phải đo nữa?

Một GET 200 chỉ chứng minh một request theo path hiện tại. Một số failures chỉ hiện ở peak CPS/RPS, new TLS sessions, IPv6, large payload, conntrack/port pressure hoặc rekey/failback. Hậu kiểm phải theo **scope của incident gốc** và khả năng hồi quy, không chỉ health endpoint.

### 59.2. Lấy ngưỡng p95/p99 từ đâu?

Ưu tiên **SLO/service contract, historical baseline tại tải tương đương, capacity model và change risk acceptance** do chủ sở hữu thống nhất trước. Không tự chọn threshold vừa cao hơn số vừa đo để tuyên bố PASS.

### 59.3. Có nên xem trung bình hay percentile?

Cả trung bình và percentiles đều có giá trị, nhưng lỗi tail thường cần p95/p99; phải giữ **error/timeout rate và sample count**. p99_success thấp trong khi 5% requests timeout không phải hệ thống nhanh.

### 59.4. Một p99 trên 30 samples có đáng tin?

Rất yếu cho suy rộng. Một điểm dữ liệu có thể quyết định đuôi; cần n, histogram bucket resolution, data completeness, cohort và thời gian quan sát đủ dài. Không kết luận đạt p99 SLO dài hạn từ 30 health probes.

### 59.5. Có nên chạy stress test production để “chắc chắn”?

Không như bước mặc định. Stress test có thể làm quá tải dịch vụ/DB/NAT và tạo outage mới. Production ưu tiên **passive real traffic/canary**, còn load generation phải có môi trường/giới hạn/approval/stop rules rõ ràng.

### 59.6. 5 phút không lỗi có chứng minh đạt 99,99% SLO?

Không. Cần yêu cầu measurement window, số eligible requests, sample independence/selection, long-term trigger coverage. Với zero failures trong mẫu nhỏ, cận trên error rate vẫn có thể lớn hơn mục tiêu.

### 59.7. Làm sao so latency khi request mix thay?

Phân tầng theo endpoint/method/payload/region/backend/connection reuse và cùng load buckets; hoặc chuẩn hóa weights có giải thích. Không lấy raw p95 tổng rồi quy improvement cho change nếu cohorts đổi.

### 59.8. Khi response 504 có phải network fix thất bại?

Không tự động. Có thể gateway upstream/backend DB chậm dù TCP/TLS đã khỏe. Tuy nhiên **end-to-end acceptance** vẫn có thể FAIL nếu 504 vượt ngưỡng. Ghi tách **network remediation validated** với **application SLA still failing**, giao owner xử lý flow có lỗi.

### 59.9. Vì sao phải đo resource sau change nếu error rate đã thấp?

Resource headroom báo trước nguy cơ bão hòa ở tải cao hơn hoặc kéo dài: CPU crypto, CT/NAT ports, FD/pools, memory leak, queue backlog. Tỷ lệ lỗi thấp trong 10 phút không chứng minh không có instability trong 2 giờ.

### 59.10. Cần đo bao lâu cho lỗi theo chu kỳ?

Phụ thuộc trigger: DNS TTL, VPN rekey, BGP failback, cron, GC hoặc autoscale. Nếu cửa sổ hậu kiểm chưa bao phủ trigger quan trọng, ghi rõ **pending observation**, không tự giả chu kỳ đã khỏe.

### 59.11. Tại sao HTTP status ở gateway khác client status?

Gateway có thể retry, local reply, timeout hoặc biến đổi response. Client request một lần có thể tạo nhiều upstream attempts; đo client-visible status và origin details riêng.

### 59.12. CPU tổng thấp thì sao bị TLS latency cao?

Single hot core, CPU throttling, crypto acceleration/queue, handshakes/s hoặc client connection churn có thể bão hòa trước khi host average CPU cao. Phân tầng new/pooled connections và kiểm per-core/resource.

### 59.13. `conntrack_count` giảm sau restart có nghĩa hết lỗi?

Không. Count là gauge và restart/HA có thể reset state, làm rớt sessions. Cần đúng node/epoch, insert_failed/drop trend, app flow outcomes và representative load.

### 59.14. Hậu kiểm thay firewall có cần test những flow phải bị chặn?

Có, trong phạm vi/biện pháp **được bảo mật phê duyệt**. Ít nhất phải chứng minh policy không mở rộng quyền ngoài ý muốn qua config/rule review, logs hoặc negative lab tests. Không dùng việc disable firewall làm “đối chứng”.

### 59.15. Nếu không có baseline trước thay đổi?

Không bịa ra before–after improvement. Dùng SLO/ngưỡng đã phê duyệt, historical data phù hợp nếu có, canary/control cohort và ghi `NO_COMPARABLE_BASELINE`. Kết luận khi ấy giới hạn ở acceptance hiện tại, không phải phần trăm cải thiện causal.

### 59.16. Khi nào được báo hoàn tất?

Khi cấu hình đúng, dataplane đúng, user contract đạt dưới tải/cửa sổ đại diện, resource không vi phạm guardrails, security constraints vẫn nguyên và dữ liệu đủ coverage. Nếu thiếu peak/rekey/failback, báo partial pass/pending theo runbook; “hoàn thành tài liệu” khác hoàn toàn “đã khắc phục production”.



## 60. Mẫu báo cáo xác minh sau thay đổi và bàn giao

Báo cáo phải cho reviewer thấy **trước khi sửa là gì, sau sửa đo gì, tải có tương đương không, có đủ bằng chứng PASS/HOLD/FAIL không, và ai chịu trách nhiệm khi chỉ số xấu trở lại**.

```text
INCIDENT_ID / CHANGE_ID / RUN_ID:
SERVICE_NAME=NETWORK_TROUBLESHOOTING
Business symptom and affected cohorts:
Change objective, exact scope and approved owner:
UTC before baseline and after windows; clock uncertainty:
Change activation and route/config propagation timestamps:
Rollback plan and authorized decision-maker:
Source site/node/Pod/VRF, expected and observed route:
Destination DNS A/AAAA/peer, service port/protocol, TLS SNI:
Proxy/mesh/gateway route and backend selection:
Security contract: TLS verification/mTLS/ACL negative controls:
Traffic envelope: eligible client RPS / peak / concurrency:
New TCP/TLS handshakes, pooled sessions, retry/hedge behavior:
Method/endpoint/payload/family/source/tenant request mix:
Controls: canary vs unchanged cohort; confounders:
Warm-up/measurement/peak/follow-up/periodic trigger coverage:
SLI definitions, eligible request denominator and sample n:
Before vs after: goodput, HTTP/gRPC errors, timeouts, TLS failures:
Before vs after: p50/p95/p99 successful end-to-end latency:
Timeout/censored latency treatment, histogram/source details:
Client DNS/TCP/TLS/TTFB and gateway/backend durations:
Resources: per-core CPU/quota, GC, RSS, FDs, pools/queues:
NAT/conntrack/ephemeral ports and insertion/allocation failures:
NIC/qdisc/TCP retransmissions/MTU/WAN/SA counters:
Metric source/labels/epoch/member and scrape coverage:
Request IDs/proxy response details/packet points/clock sync:
What changed vs what remained constant:
Guardrail threshold, measured value, pass/fail/missing:
Missing evidence/unsupported paths/uncertainty:
Security regression assessment/PKI-owner confirmation:
Decision: PASS / HOLD / FAIL / PENDING_TRIGGER_OBSERVATION:
Owner signature/change ticket and next scheduled checkpoint:
Rollback triggers, follow-up monitoring and data retention:
```

### 60.1. Ví dụ kết luận có giới hạn, đủ chứng cứ

> “Sau change `CHG-EXAMPLE-042` cập nhật return-route/firewall, đã so hai cửa sổ 30 phút tại **800 eligible client requests/s**, cùng source site/VRF và request mix 60/30/10. Tỷ lệ lỗi client giảm **1,8%→0,3%**, `p99_success` giảm **880→420 ms**, số TCP connect timeouts giảm, CT `insert_failed` không tăng theo cùng gateway/counter epoch và không có hồi quy TLS/mTLS/ACL ở những checks được duyệt. Gateway A/B flow logs và packet evidence cho thấy SYN/SYN-ACK đi/về qua route dự kiến. **Hậu kiểm PASS trong cohort, tải và cửa sổ 30 phút đã đo**, không khẳng định failback hoặc tải trên 850 RPS đã được kiểm. Network owner tiếp tục theo dõi event failback và thực hiện rollback nếu các guardrails đã thống nhất bị vượt.”

Báo cáo nói được **mức cải thiện, sample scopes, nguồn dataplane và giới hạn**. Nó không suy “vĩnh viễn hết lỗi” hoặc “mọi users đã được kiểm” chỉ vì 30 phút đạt.

### 60.2. Ví dụ báo cáo không đạt

> “Đã update firewall, curl /health 200. Dashboard p99 100 ms, nên xong. Có ai lỗi thì restart tất cả gateway.”

Thiếu baseline, representative load, error denominator, end-to-end outcome, security regressions và resource headroom. “Restart tất cả gateway” không phải hành động chẩn đoán có căn cứ; có thể làm mất connection/state và tạo outage.

### 60.3. Bàn giao owner theo ranh giới

| Chứng cứ hoặc nguy cơ còn mở | Owner phù hợp | Gói dữ liệu cần gửi |
| --- | --- | --- |
| DNS/actual peer/TTL khác | DNS/platform | A/AAAA, source resolver, timestamps |
| Route/BGP/failback chưa xác minh | Hybrid network/ISP | FIB A+B, BGP/BFD timeline, return path |
| Firewall/NAT/conntrack pressure | Network security/firewall | Tuples, rule IDs, member/epoch/counters |
| TCP retrans/MTU/queue | Network transport/host | SYN/ACK, MTU/PTB, NIC/qdisc metrics |
| TLS certificate/handshakes | PKI/Java/gateway | SNI/SAN, truststore path, chain/alert, success cohorts |
| Proxy retries/upstream 5xx | Edge/service mesh | Request ID, upstream host/reason, retry budget |
| App p99/DB queue/GC | App SRE/DB | Handler/GC/DB waits, per-transaction traces |
| Canary bias/low sample | Release owner/data/SRE | Cohorts, sample n, request mix, coverage |
| Missing telemetry/clock skew | Observability/platform | `up`, scrape gaps, clock offsets, collector logs |
| Security negative check failed | Security owner | Policy diff, affected identities, controlled test result |

Một owner không được quyền đọc raw packet/secrets phải yêu cầu nguồn evidence được **redact** từ người có quyền, không tự nâng quyền hoặc copy certificates/private keys/production tokens.



## 61. Checklist hoàn thành hậu kiểm và thông điệp cốt lõi

Một thay đổi mạng liên quan DNS, routing, firewall/NAT, VPN, TCP, TLS hoặc HTTP chỉ nên được xác nhận trong phạm vi đã đo khi:

1. **Ghi triệu chứng gốc và nguyên nhân đã xác minh:** source/dest/port/protocol, ảnh hưởng, last-seen boundary, change ID và hypothesis sửa.
2. **Có baseline phù hợp** hoặc ghi rõ không có baseline so sánh; không tự tạo before data.
3. **Chốt tải đại diện:** RPS, concurrency, new connections/s, payload/method, source/site/IP family, retry/cache/pool.
4. **Chốt acceptance SLI/SLO và ngưỡng hành động trước khi xem kết quả:** error ratio, p95/p99, resource headroom, security constraints.
5. **Giữ traffic hợp đồng:** TLS hostname/certificate validation, mTLS, authorization và tenant isolation; không dùng kết quả từ bypass policy.
6. **Định nghĩa mẫu số đúng:** eligible client requests khác proxy upstream retries, errors/timeout không bị mất.
7. **Đo end-to-end user latency cùng error rate:** p50/p95/p99_success, timeouts/censored data, business outcome và gRPC trailers.
8. **Đo các tầng liên quan:** DNS, IP/FIB, TCP SYN/ACK, TLS, HTTP/proxy, return path theo failure mode đã sửa.
9. **Đọc tài nguyên trong tải:** per-core/quota CPU, memory/GC, FD/sockets/ports, conntrack/NAT, NIC/qdisc, TCP retrans, gateway/DB queues.
10. **Cẩn thận với counters/gauges/epoch:** cùng device, HA member, SA SPI, process uptime, sample intervals; không trừ counters qua reset.
11. **So before/after tương đương:** cùng source, destination, load bins, request mix, peak/warm-up và thời gian/canary control.
12. **Phân tầng tránh thiên lệch:** backend, endpoint/method, region, IPv4/IPv6, large payloads, new/pooled connections.
13. **Không suy từ metrics thiếu:** kiểm `up`/scrape coverage, log sampling, clock sync và sample n; đánh dấu unknown đúng.
14. **Quan sát chu kỳ gốc:** DNS TTL, SA rekey, BGP failback, certificate rotation, long-lived sessions, soak và peak nếu phù hợp.
15. **Giới hạn synthetic load:** chỉ owner-approved endpoint, max attempts/RPS/concurrency/timeouts, không stress production ngoài change plan.
16. **Có canary/rollback policy:** PASS/HOLD/FAIL, risk threshold, owner quyết định và kế hoạch khôi phục được duyệt.
17. **Kiểm hồi quy bảo mật:** unauthorized traffic vẫn bị chặn, PKIX/mTLS/ACL không bị bỏ qua, không mở quá rộng NAT/route.
18. **Đối chiếu bằng chứng đa tầng:** config diff + dataplane path + client SLI + resource metrics + app/proxy logs.
19. **Báo giới hạn kết luận:** cohort, tải, cửa sổ, trigger chưa quan sát, confidence và missing evidence.
20. **Bàn giao rõ:** change/incident/run IDs, owner, remaining risks, observation checkpoint và retention/cleanup.

**Điểm cốt lõi:** **Một HTTP 200 sau thay đổi chỉ là dấu hiệu ban đầu.** Xác minh vững chắc đòi hỏi **cùng luồng ứng dụng và điều kiện tải đại diện**, đo **độ trễ p95/p99 cùng tỷ lệ lỗi có mẫu số đúng**, quan sát **tài nguyên và các dấu hiệu bão hòa**, đối chiếu **đường đi–đường về, TLS/HTTP và log/packet** theo thời gian, rồi kiểm cả các policy bảo mật không được mở rộng. Đó là phương pháp **NETWORK_TROUBLESHOOTING**: có baseline, có giả thuyết và ngưỡng chấp nhận, **đo trước khi kết luận**, và chỉ duy trì hoặc hoàn tác thay đổi theo bằng chứng cùng phê duyệt của chủ sở hữu.