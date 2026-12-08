# Phân biệt thời gian ứng dụng ghi nhận với thời gian truyền trên đường

Một ứng dụng thương mại điện tử ghi: `2026-12-08T10:00:00.100+07:00 — bắt đầu gọi API`. Bản packet capture ở máy khách cho thấy TCP SYN gửi lúc `10:00:00.146`; server access log ghi request bắt đầu lúc `10:00:00.170`. Khoảng **46 ms** giữa application log và SYN không nhất thiết là **46 ms mạng chậm**. Trong quãng đó, ứng dụng có thể đợi thread/event loop, tra DNS, chờ connection pool, qua proxy, hoặc chuẩn bị TLS; nếu client đã có một connection được tái sử dụng, thời điểm xuất hiện TCP SYN thậm chí thuộc **request khác từ trước**, không được đem ghép một cách máy móc.

Một ví dụ tinh vi hơn: bản ghi ở server dường như cho thấy nhận gói lúc `10:00:00.098`, **sớm hơn** client ghi gửi lúc `10:00:00.100`. Đó không phải gói tin đi ngược thời gian. Hai host có đồng hồ khác nhau, log có độ phân giải/độ trễ khác nhau, còn dấu thời gian từ `tcpdump` thường là dấu ở ngăn xếp thu thập gói chứ không phải khoảnh khắc tín hiệu điện/quang xuất hiện trên dây. Nếu không đo offset, drift và độ không chắc chắn, phép trừ hai timestamp trên hai máy không đáng tin để kết luận one-way latency.

Bài học thuộc chương **Liên kết dữ liệu quan sát** của module `NETWORK_TROUBLESHOOTING`. Mục đích module là rèn quy trình nhận diện triệu chứng và phạm vi ảnh hưởng, kiểm tra DNS, IP, routing, TCP, TLS và HTTP, dùng công cụ đo, phân tích gói tin và log để khoanh vùng nguyên nhân thay vì đổi cấu hình theo phỏng đoán. Trọng tâm bài này là **phân biệt mốc thời gian ứng dụng quan sát được với mốc dữ liệu đi qua các ranh giới mạng**, từ đó ghép logs, metrics, distributed traces và packet captures thành một chuỗi bằng chứng có giới hạn sai số rõ ràng.

> **Phạm vi và an toàn:** Tất cả địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, hostname, request ID và timestamps trong bài là dữ liệu giả định. Chỉ quan sát host, ứng dụng, network namespace và endpoint được phép. Captures, access logs, distributed traces, HTTP headers và định danh người dùng có thể chứa dữ liệu nhạy cảm. Ưu tiên timestamp/header metadata, filter theo flow và giới hạn số gói; không thu body, token, cookies, khóa TLS hoặc nội dung khách hàng. Không sửa NTP/PTP, tắt NIC offload, đổi firewall, proxy, sampling, retry hay timeout production chỉ để “đo cho dễ” nếu chưa có owner, change plan và rollback. Lệnh tạo kết nối chỉ sử dụng với hệ thống được phép.

---

## 1. Mục tiêu học tập

Hoàn thành bài học, người học có thể:

1. Phân biệt **thời điểm nghiệp vụ/application**, thời điểm thực thi code, socket call, kernel networking, NIC/packet capture, peer receive và thời điểm log được ingest.
2. Chỉ ra vì sao application request duration không thể xem bằng network propagation latency hoặc wire RTT.
3. Dùng **monotonic clock** cho duration trên cùng process/host và wall-clock UTC cho tương quan sự kiện liên máy, hiểu giới hạn của mỗi loại.
4. Đọc NTP/PTP offset, clock skew, drift, timestamp precision và uncertainty trước khi tính one-way delay.
5. Vẽ timeline DNS → queue/pool → TCP → TLS → HTTP → backend → response, bao gồm reused connections.
6. Hiểu kernel/NIC capture timestamps, offloading, queues và lý do `tcpdump send time` không đồng nhất tuyệt đối với “on-the-wire time”.
7. Phân biệt TCP SYN/SYN-ACK RTT, TCP ACK, TLS response, HTTP TTFB và ứng dụng hoàn tất xử lý.
8. Ghép request ID/trace ID, 5-tuple, NAT translation, TCP sequence numbers và hostname để tương quan log với packet.
9. Phân biệt mốc sự kiện ở reverse proxy/LB, service mesh, egress gateway với mốc ở process gốc và backend cuối.
10. Tránh tính sai giữa HTTP/2 multiplexing, gRPC streaming, HTTP/3/QUIC và TCP retransmissions.
11. Dùng các lệnh đọc-only trên Linux/Windows để đo tình trạng đồng hồ, route, socket, packet capture và thời điểm ứng dụng.
12. Ước lượng upper/lower bounds cho latency trong điều kiện clock uncertainty thay vì công bố số one-way tuyệt đối.
13. Phân tích flow logs sampled/aggregated và metrics histogram mà không nhầm ingestion time với packet time.
14. Xây phép thử đối chứng có khả năng bác bỏ các giả thuyết “mạng chậm”, “app chậm”, “proxy queue”, “DNS delay”.
15. Viết biên bản điều tra có timestamps, nguồn đồng hồ, định danh flow, công cụ, sai số, gaps và kết luận có mức tin cậy.

## 2. Một request có nhiều “thời điểm” khác nhau

Với một yêu cầu HTTP, có thể thấy các sự kiện sau:

| Ký hiệu | Vị trí | Mốc đo | Điều **không** chứng minh |
|---|---|---|---|
| `T0` | App client | Code bắt đầu request hoặc log bắt đầu | Không chứng minh TCP đã gửi |
| `T1` | DNS resolver | Tra hostname/nhận A/AAAA | Không chắc socket dùng IP nào |
| `T2` | HTTP client | Bắt đầu lấy connection từ pool | Không chắc socket mới được tạo |
| `T3` | Host kernel | TCP SYN được xử lý/capture | Không phải timestamp trên dây tuyệt đối |
| `T4` | NIC/đường truyền | Khung ra wire tại điểm đo | Chỉ chính xác nếu có HW timestamp thích hợp |
| `T5` | Server host | Capture SYN/TLS/application bytes đến | Chưa chắc server app đã đọc |
| `T6` | Server app | Handler được gọi/bắt đầu xử lý | Có thể đã xếp hàng trước handler |
| `T7` | Server app | Handler tạo response hoặc ghi socket | Chưa chắc response đã ra khỏi NIC |
| `T8` | Client host | Nhận TCP response bytes | Chưa chắc app đọc/giải mã xong |
| `T9` | Client app | Completion callback/HTTP body consumed | Không đồng nhất với thời điểm packet đến |
| `T10` | Log platform | Log/trace được thu nhận và index | Không phải event time gốc |

Các hệ thống có thể chèn thêm DNS, proxy, TLS, queue, retry, LB, service mesh và các lớp transport khác. Không cần đo đủ 11 mốc cho mọi incident, nhưng phải **nói rõ mốc đang có**, không gọi chung là “thời gian network”.

### 2.1. Phân biệt dấu thời gian và khoảng thời gian

- **Timestamp:** một mốc trên trục thời gian do một đồng hồ tạo ra, ví dụ `2026-12-08T03:00:00.123Z`.
- **Duration:** chênh lệch giữa hai mốc cùng cơ sở đo, ví dụ elapsed `23.4 ms`.
- **Latency:** khoảng trễ của một công đoạn được định nghĩa rõ: DNS, connect, handshake, request, queuing, processing hoặc network.
- **Round-trip time (RTT):** thời gian từ sự kiện gửi một phần và nhận phản hồi tương ứng tại cùng điểm đo.
- **One-way delay (OWD):** khoảng từ một điểm gửi tới một điểm nhận, cần đồng hồ/thu thập được hiệu chuẩn để tính chính xác.

Gọi mọi số đo trong log là “latency” mà không chỉ rõ bắt đầu/kết thúc là nguồn sai số quan trọng nhất.

## 3. Sơ đồ các đồng hồ và ranh giới

```text
Client JVM/App                     Network                  Server/Service
  |                                  |                            |
  | t_app_begin                      |                            |
  | (queue / DNS / pool)             |                            |
  | socket write/connect             |                            |
  | kernel TCP/UDP stack             |                            |
  | TX capture (software stamp)      |                            |
  | NIC TX ---- wire --------------->|---- wire ---- NIC RX      |
  |                                  |               RX capture   |
  |                                  |             kernel socket  |
  |                                  |             app read       |
  |                                  |             handler start  |
  |                                  |             app processing |
  |                                  |             response write |
  | RX capture <---- wire -----------|---- wire <---- NIC TX      |
  | app read / callback              |                            |
  | t_app_complete                   |                            |
  |                                  |                            |
  +---- client clock A ----+         +--------- server clock B ---+
         not necessarily same UTC offset / sampling / resolution
```

Một điểm bắt gói ở switch/router/firewall trung gian lại sử dụng **đồng hồ C** và timestamp semantics khác. Nếu thấy gói tại A, C và B, phải biết mỗi timestamp đến từ **đâu** trước khi trừ.

### 3.1. Không có một “đồng hồ mạng” chung tự nhiên

NTP hoặc PTP giúp các thiết bị đồng bộ, nhưng luôn có **sai số đo còn lại**. Cloud VM thường không thể coi millisecond UTC hai hosts là chính xác tuyệt đối chỉ vì đều hiển thị cùng múi giờ. PTP và hardware timestamping có thể giảm sai số khi phần cứng, network và calibration hỗ trợ; chúng không tự biến mọi application log thành wire timestamp.

## 4. Phân rã thời gian end-to-end đúng bản chất

Với một request không reuse connection, một mô hình khái niệm:

```text
T_total =
  T_app_queue
+ T_DNS
+ T_connection_pool_or_socket
+ T_TCP_connect
+ T_TLS_handshake
+ T_request_write_and_upload
+ T_server_queue_and_processing
+ T_response_first_byte_and_download
+ T_app_read_and_callback
+ T_retries_and_backoff_if_any
```

Đây là **mô hình logic**; các công đoạn có thể chồng lấn (pipelining, Happy Eyeballs, concurrent streams), nên không phải mọi metric library cộng tuyến tính được. Một khoảng thường đã bao gồm khoảng khác, ví dụ client “connection acquisition” có thể gồm DNS+TCP+TLS trong một thư viện.

### 4.1. Độ trễ mạng khác tổng thời gian ứng dụng

Giả sử người dùng thấy `850 ms`:

| Công đoạn | Số ví dụ |
|---|---:|
| Chờ thread + connection pool | 210 ms |
| DNS từ cache | 0 ms |
| TCP connect | 45 ms |
| TLS handshake | 90 ms |
| Gửi request và chờ server | 360 ms |
| Nhận body/deserialize/callback | 145 ms |
| **Tổng theo phép đo ví dụ** | **850 ms** |

Không có căn cứ để nói “mạng latency 850 ms”. Trong `360 ms` chờ server còn có propagation, server queue, handler và proxy; cần đo điểm khác mới chia được.

### 4.2. Thời gian ở client có thể bao gồm retries

Một request có retry hai lần, mỗi lần timeout 200 ms, backoff 100 ms, lần cuối thành công 50 ms có thể thành tổng khoảng 550 ms, dù **một transaction cuối** chỉ mất 50 ms. Đo request attempt IDs/span links và số retries, không lấy total duration so một SYN/SYN-ACK đơn lẻ.

## 5. Wall clock và monotonic clock

Wall clock dùng để gắn event với lịch, timezone và đối chiếu host; monotonic clock dùng để đo khoảng thời gian không bị tác động như một wall-clock jump. Trên Linux/Java và đa số môi trường:

- `System.currentTimeMillis()`, `Instant.now()`, Python `datetime.now(timezone.utc)` trả wall time; có thể chịu bước điều chỉnh đồng hồ, leap-handling hoặc clock synchronization.
- `System.nanoTime()`, Python `time.monotonic_ns()`/`perf_counter_ns()` phù hợp đo elapsed **trong cùng process/time domain**. Chúng không cung cấp UTC timestamp có thể so trực tiếp giữa hosts.
- Trên các OS hiện đại, monotonic clocks thường không đi lùi, nhưng độ dốc có thể chịu clock frequency adjustments; suspend/resume semantics có thể khác clock source.
- Độ phân giải được hiển thị (nanosecond API) **không đồng nghĩa accuracy nanosecond**.

### 5.1. Java: ghi cả wall timestamp và monotonic elapsed

```java
import java.time.Instant;
import java.util.concurrent.TimeUnit;

public final class DurationExample {
    public static void main(String[] args) {
        Instant wallStartUtc = Instant.now();
        long t0 = System.nanoTime();
        try {
            // Một công việc đo trong cùng JVM, không có network call.
            Thread.sleep(30);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            long elapsedNs = System.nanoTime() - t0;
            System.out.println("wallStartUtc=" + wallStartUtc);
            System.out.println("elapsedMs=" +
                TimeUnit.NANOSECONDS.toMillis(elapsedNs));
        }
    }
}
```

Mẫu này chỉ minh họa cách lấy elapsed; `Thread.sleep(30)` không bảo đảm chính xác 30 ms vì scheduler. Trong code sản phẩm, gắn cùng request/attempt ID và tránh log quá nhiều dữ liệu người dùng.

### 5.2. Python: chống phép trừ wall clock khi NTP step

```python
from datetime import datetime, timezone
from time import monotonic_ns

request_id = "req-example-001"
start_utc = datetime.now(timezone.utc).isoformat()
start_ns = monotonic_ns()

# Một khoảng công việc có sẵn trong ứng dụng.
elapsed_ms = (monotonic_ns() - start_ns) / 1_000_000
print({"request_id": request_id,
       "start_utc": start_utc,
       "elapsed_ms": round(elapsed_ms, 3)})
```

Đừng đem `monotonic_ns()` của server B trừ `monotonic_ns()` của client A; các giá trị không có gốc thời gian chung.

## 6. Đồng hồ lệch, trôi và bị điều chỉnh

Các khái niệm:

| Thuật ngữ | Ý nghĩa | Rủi ro |
|---|---|---|
| **Offset** | Chênh giữa đồng hồ cục bộ với tham chiếu tại một thời điểm | Timestamp B có thể “đến trước” A |
| **Skew** | Khác biệt định thời/đồng hồ giữa hai máy | OWD âm hoặc lớn giả |
| **Drift** | Tốc độ lệch thay đổi theo thời gian | Offset đầu incident không đúng cuối incident |
| **NTP slew** | Đồng hồ chạy nhanh/chậm dần để chỉnh | Wall clock duration có thể sai so monotonic |
| **NTP step** | Đồng hồ bị nhảy mốc UTC | Phép trừ hai log cùng host có thể âm |
| **Timestamp granularity** | Làm tròn/mức chính xác biểu diễn, ví dụ 1 ms | Hai event nhìn bằng nhau nhưng thứ tự khác |
| **Accuracy/uncertainty** | Khoảng sai số so với thời gian thực/chuẩn | Không thể tuyên bố OWD 1 ms với sai số ±10 ms |
| **Ingestion delay** | Thời gian vận chuyển log tới backend | Search order khác event order |

Một clock hiển thị sáu chữ số sau dấu thập phân chỉ chứng minh **format có microsecond fields**, không đảm bảo host đồng bộ microsecond.

## 7. Đọc trạng thái đồng bộ thời gian trước khi tính một chiều

Các lệnh **chỉ đọc** trên Linux, tùy runtime/time daemon:

```bash
date -u '+%Y-%m-%dT%H:%M:%S.%NZ'
timedatectl status

# Nếu sử dụng chrony; có thể không cài trong container
chronyc tracking
chronyc sources -v

# Nếu dùng ntpd hoặc systemd-timesyncd, chọn công cụ tương ứng
# Lệnh chỉ đọc; không thực hiện makestep hay đổi NTP source.
```

Chú ý:

- `date` chứng minh **wall-clock value hiện tại**, không đo độ chính xác tương đối giữa A và B.
- `chronyc tracking` cho thông tin offset, frequency, leap status, reference và sai số ước lượng tùy bản chrony. Đây là snapshot, không thay offset lịch sử của incident nếu đồng hồ đã thay.
- VM/container có thể kế thừa clock host nhưng log formatting/timezone từ container khác; một container thiếu `chronyc` không chứng minh host chưa sync.
- `timedatectl` báo NTP service active không có nghĩa offset nhỏ ở mức microsecond.
- Một số PTP deployments sử dụng PHC/NIC hardware clock và dịch vụ đồng bộ riêng; đo application wall clock, PHC và NIC timestamps cần biết domain và conversion.

### 7.1. Windows: chỉ đọc thời gian và nguồn đồng bộ

```powershell
Get-Date -Format o
w32tm /query /status
w32tm /query /peers
```

Các lệnh này không sửa clock. Windows có nhiều loại đồng bộ/domain/hypervisor integration; trạng thái peers không phải số cam kết tuyệt đối cho timestamp accuracy của một capture. Không chạy `w32tm /resync` hoặc đổi time source trên máy production trong nhiệm vụ quan sát không được duyệt.

## 8. PTP/hardware timestamp và software timestamp

Một timestamp có thể được lấy ở:

1. Application API khi callback/log event.
2. Kernel khi TCP/IP processing hoặc packet enters capture path.
3. NIC driver khi device giao/nhận packet.
4. NIC hardware timestamping/PHC gần điểm khung được truyền hoặc nhận.
5. Network tap/switch hardware ở một vị trí vật lý riêng.

**Hardware timestamp** có thể chính xác gần đường truyền hơn software timestamp khi NIC, driver, đồng bộ PTP/PHC và tooling hỗ trợ. Tuy nhiên nó vẫn xác định sự kiện ở **điểm đo đó**, không phải mọi router hops hoặc thời gian code application.

### 8.1. Biết khả năng mà không bật tính năng

```bash
# Quan sát NIC timestamping capability, không bật HWTSTAMP mode
ethtool -T eth0
```

Output có thể cho biết software/hardware TX/RX timestamping, raw hardware clock và PTP index. Nó **không chứng minh capture hiện tại đang sử dụng hardware timestamps**. Cần đọc cấu hình capture và source của từng timestamp; `tcpdump` mặc định thường sử dụng software timestamps theo platform.

### 8.2. Không gọi mọi timestamp là “trên dây”

Một kernel TX capture có thể xảy ra trước NIC queueing, qdisc shaping, TSO và serialization. Một RX software capture có thể xảy ra sau khi NIC nhận frame và driver xử lý. Chênh `TX capture A → RX capture B` chứa propagation, queueing, NIC/driver effects và skew; không phải phép đo propagation thuần.

## 9. Bất định khi trừ timestamp của hai host

Gọi:

- `A_send`: thời gian A ghi gói được gửi.
- `B_recv`: thời gian B ghi gói được nhận.
- `δ_A`: offset đồng hồ A so UTC thực.
- `δ_B`: offset đồng hồ B so UTC thực.
- `ε_A, ε_B`: sai số capture/clock và độ không chắc chắn.

Công thức khái niệm:

```text
True delay ≈ (B_recv - A_send) - (δ_B - δ_A)
             - capture_timestamp_bias_correction

Uncertainty must include:
  A clock error + B clock error
  A/B capture-point timestamp error
  timestamp resolution + calibration uncertainty
```

Đừng dùng công thức như thể luôn biết chính xác mọi `δ` và capture bias; nếu thiếu, chỉ báo **khoảng khả dĩ** hoặc tránh tính one-way tuyệt đối.

### 9.1. Ví dụ có offset rõ

```text
A capture TX:                03:00:00.100 UTC-like
B capture RX:                03:00:00.111 UTC-like
Estimated A clock offset:    +0 ms
Estimated B clock offset:    +8 ms
Capture bias:                ignore only for this teaching example

Raw B - A:                  11 ms
After clock offset:         11 - (8 - 0) = 3 ms
```

Nếu độ không chắc chắn kết hợp của clocks/capture là ±5 ms, kết luận hợp lý là **ước lượng trung tâm 3 ms trong sai số lớn** (đơn giản hóa có thể bao gồm giá trị 0). Không được báo “network delay = 3.000 ms” như phép đo chính xác.

### 9.2. Kết quả âm không phải packet đi ngược thời gian

```text
A transmit timestamp:        03:00:00.100
B receive timestamp:         03:00:00.098
Raw B-A:                     -2 ms
Actual A->B path delay:      positive
Possible cause:              B clock behind A by > actual delay
```

Trước khi quy lỗi cho packet capture, kiểm tra UTC conversion, offset, capture point và packet matching. Một kết quả âm cho thấy **không được trừ trực tiếp**, không chứng minh dữ liệu đã được log sai thứ tự bởi chương trình.

## 10. RTT có thể đo trên một đồng hồ nhưng vẫn cần hiểu sự kiện

Một host A gửi TCP SYN lúc `t0` và nhận SYN-ACK lúc `t1`. Chênh lệch `t1 - t0` dùng **cùng đồng hồ A**, nên tránh vấn đề clock offset giữa hai máy. Nhưng số đo không chỉ là propagation:

```text
RTT observed at A =
  A TX stack/queue portion
+ A->B network/path delay
+ B SYN processing/queue
+ B->A network/path delay
+ A RX stack/capture processing
```

TCP SYN-ACK timing còn bị ảnh hưởng SYN cookies, firewall, TCP fast-open/transport implementation và OS scheduling; một **application handler** thường không trực tiếp xử lý SYN. RTT từ một TCP ACK khác cũng không thể tự xem là app đã nhận/commit request.

### 10.1. RTT/2 không phải OWD có bảo đảm

Nếu RTT là 40 ms, việc nói “mỗi chiều 20 ms” ngầm giả định hai hướng đối xứng và không có queue/processing. Trong các mạng asymmetric route, VPN, egress NAT hoặc congestion một chiều, OWD đi và về khác nhau. Có thể dùng 20 ms như ước lượng **dưới giả định rõ ràng**, không phải số đo độc lập.

## 11. Tại sao log “write completed” không chứng minh packet đã ra NIC?

Trong nhiều socket APIs, thao tác write/send hoàn tất có thể chỉ có nghĩa dữ liệu đã được **copy vào kernel socket buffer** hoặc được transport chấp nhận để gửi. Sau đó còn:

- TCP segmentation và congestion window.
- Nagle/transport pacing hoặc socket corking.
- qdisc/traffic shaping, kernel send queue.
- TLS library encryption/record assembly.
- NIC driver queue và hardware transmission.
- Retransmission nếu ACK không tới.
- Proxies/gateways nếu kết nối ứng dụng thực đến proxy.

Ví dụ:

```text
12:00:00.100 app logs write() completed
12:00:00.105 TLS record made available to TCP
12:00:00.113 kernel capture observes outgoing TCP segment
12:00:00.117 NIC actually transmits on wire (hypothetical)
```

Không có instrumentation riêng ở các ranh giới thì không tự điền bốn mốc. Trong request HTTP/2, app tạo stream DATA frames rồi library còn scheduling giữa các streams.

## 12. Log “received” không nhất thiết là lúc packet tới máy

Một server log `request received 03:00:00.200Z` có thể là:

- reverse proxy đã parse full HTTP headers;
- framework middleware sau authentication/filters;
- handler được event loop dispatch sau queue;
- app đã đọc hết body;
- access log ghi **khi response hoàn tất**, nhưng nhãn hiển thị start time;
- log platform gán timestamp lúc ingest thay vì event.

Nếu NIC nhận packet lúc `03:00:00.150Z` mà handler ghi nhận lúc `03:00:00.200Z`, khoảng 50 ms có thể gồm RX stack, accept queue, TLS parse, HTTP parse, runtime scheduler và connection admission. Chưa chứng minh network path đã mất 50 ms.

### 12.1. Phải đọc semantic của field trong log

Các field `timestamp`, `request_time`, `upstream_response_time`, `duration`, `start_time` không đồng nhất giữa Envoy, NGINX, HAProxy, Java frameworks, OpenTelemetry và cloud load balancers. Đọc chính định nghĩa event source/version/config, rồi chọn điểm đối chiếu thích hợp.

## 13. Application event time khác log ingestion time

Một pipeline logs thường gồm:

```text
Application event (T_event)
  -> application logger queue
  -> stdout/file/socket
  -> log agent buffer/batch
  -> network transport
  -> log collector
  -> indexing
  -> dashboard ingestion (T_ingest)
```

Nếu event xảy ra 03:00:00Z nhưng index lúc 03:00:15Z, hệ thống giám sát có thể cho hai timestamp. Cần phân biệt **event timestamp** từ source với **receive/ingestion timestamp**. Sắp xếp theo ingestion order dễ đảo thứ tự giữa nhiều hosts vì batching và retries.

### 13.1. Trễ log không đồng nghĩa trễ packet ứng dụng

Một log shipper lỗi queue/backpressure 30 giây có thể làm một batch events xuất hiện trễ, trong khi request trên wire chỉ mất 10 ms. Không lấy thời điểm dashboard “vừa thấy lỗi” làm giây network outage bắt đầu.

## 14. Distributed trace: span start/end không là wire capture

Một distributed trace có:

```text
TraceId: example (redacted)
Client span:
  start=03:00:00.100Z; duration=250 ms
Service gateway span:
  start=03:00:00.142Z; duration=178 ms
Server handler span:
  start=03:00:00.165Z; duration=120 ms
```

Các spans chứa instrumentation boundaries: client span có thể bao gồm scheduling/connection pool/retry; server span có thể bắt đầu sau network/TLS/proxy queue. Bên cạnh đó **cross-host wall clock offset** có thể khiến parent/child spans nhìn đảo thứ tự. Dùng per-span monotonic duration/SDK semantics và đồng hồ synchronization metadata trước khi suy “network gap” từ khoảng cách trên waterfall.

### 14.1. Trace context không phải packet ID

Headers `traceparent`/`tracestate` hoặc request ID giúp nối log giữa HTTP services, nhưng thường **không đọc được từ packet capture TLS mã hóa**. Nếu không có authorized TLS-aware proxy/access logs, ghép trace→packet qua socket addresses, request timing, connection IDs, stream IDs và per-flow metadata, với mức tin cậy phù hợp. Không giải mã TLS traffic để lấy secret trong nhiệm vụ troubleshooting thông thường.

## 15. DNS timestamp là sự kiện tra cứu, không phải gửi HTTP

Một request có thể không tạo DNS packet: thư viện dùng DNS cache, connection pool, cached IP/service discovery, proxy resolve hostname, hoặc resolver đã làm lookup trước. Ngược lại, `dig`/`getent` đo resolver của shell có thể khác Java `InetAddress`, Netty DNS client hoặc proxy.

| Sự kiện | Timestamp có thể đo | Bẫy |
|---|---|---|
| App gọi resolver | Method entry/trace span | Có thể trả cache ngay |
| DNS request rời client | UDP/TCP DNS capture | Không xuất hiện nếu cached |
| DNS response tới client | Capture inbound | Chưa chắc app đã đọc |
| Resolver trả A/AAAA | App library log | Không chắc socket dùng IP đầu tiên |
| Proxy lookup origin | Proxy-side log/DNS | Client không thấy DNS origin |
| HTTP connection reused | Socket metadata | Không có DNS/TCP/TLS mới cho request |

**Nguyên tắc:** ghi QNAME, QTYPE, DNS resolver, TTL/cache, actual socket remote IP, proxy decision và time. Không lấy một DNS answer hiện tại để suy request quá khứ dùng đúng IP đó.

## 16. TCP handshake thuộc connection, không thuộc từng request

Một TCP connection mới có `SYN → SYN-ACK → ACK`; đo `SYN→SYN-ACK` tại **một máy** có thể ước lượng round trip của handshake, nhưng không chứng minh HTTP request đã tới ứng dụng. LB/SYN proxy có thể trả SYN-ACK, listener backlog/host firewall có thể ảnh hưởng; socket ACK chỉ là transport, không phải application commit.

Với HTTP keepalive hoặc HTTP/2, nhiều HTTP requests dùng lại một TCP/TLS connection. Ghép một application request vào SYN vừa thấy ở capture có thể **sai transaction**. Một request 500 ms không nhất thiết có một SYN/TLS ClientHello cùng thời điểm.

### 16.1. SYN retransmission gây phép đo RTT sai

```text
A TX SYN #1: 03:00:00.100  (lost)
A TX SYN #2: 03:00:01.100  (received by B)
A RX SYN-ACK: 03:00:01.130

From retransmitted SYN #2: observed 30 ms
From original SYN #1: observed 1030 ms including retransmit timer
```

Hai kết quả trả lời **hai câu hỏi khác nhau**. Nếu điều tra timeout ứng dụng phải giữ cả hai mốc và nhận diện bản sao packet (5-tuple, TCP seq/options, capture time).

## 17. TCP retransmission, ACK và thứ tự gói

Một segment TCP `seq=1000,len=1200` có thể bị drop rồi phát lại với cùng sequence range. Nếu B nhận bản sao phát lại, `B_recv − A_first_send` chứa **thời gian chờ RTO/fast retransmit**, không phải propagation one-way.

Khi ghép hai packet captures, dùng:
- 5-tuple (sau NAT), TCP flags, sequence/ACK numbers, payload length, TCP timestamp options và thời gian;
- dấu hiệu retransmission, fast retransmit, SACK/DSACK và reordering;
- bối cảnh offload: TSO/GRO có thể đổi packet segmentation;
- thông tin về proxy/LB TCP termination: hai legs **không dùng cùng TCP sequence space**.

TCP ACK có thể cumulative/delayed; ACK cho biết transport đã ghi nhận dữ liệu tương ứng theo TCP state, **không xác nhận server handler đọc xong, lưu DB hay trả HTTP 200**.

### 17.1. Không đồng nhất packet loss với Wireshark warning

Wireshark có thể tô màu "TCP Retransmission", "Out-of-Order" hoặc "Dup ACK" theo góc nhìn capture. Capture mất packet do sampling/dropped frames cũng gây suy luận retransmission sai. So nhiều điểm đo, packet drop counters của capture, NIC/OS counters và app symptoms; một màu đỏ trên GUI không tự là root cause mạng.

## 18. TLS handshake là một phase khác TCP connect

Sau TCP có thể có TLS 1.2/1.3 handshake, resumption, client certificate/mTLS, trust validation, ALPN và proxy interception. Cùng URL nhưng lần đầu cần TCP+TLS, các lần sau reuse connection có thể chỉ cần HTTP exchange; timing khác hẳn.

```text
Client socket established
   -> TLS ClientHello (SNI/ALPN)
   -> server handshake messages
   -> cert validation / optional client auth
   -> TLS ready
   -> HTTP request/response
```

Không giả định TLS luôn mất đúng một hoặc hai RTT. Phiên bản/mode và nơi đo quyết định. Nếu HTTPS qua HTTP CONNECT, phải đo riêng client→proxy connect, CONNECT, proxy→origin connect và TLS origin; có thể còn hai phiên TLS khi TLS inspection đã được tổ chức cho phép.

### 18.1. Clock sai có thể gây TLS validation fail

Chứng thư X.509 có validity window. Wall clock của client lệch ngày có thể gây lỗi “certificate not yet valid/expired” dù network path nhanh. Đây là **lỗi thời gian hệ thống ảnh hưởng security**, không phải network latency. Xác minh truststore, SNI, validity, clock; không tắt certificate verification để chữa.

## 19. HTTP TTFB, total time và server handler time

- **Client duration**: khoảng app/HTTP library định nghĩa; có thể gồm DNS, pool, TCP/TLS, retries, send, server wait, response read.
- **TTFB** (*time to first byte*): từ start point của công cụ đến byte response đầu; có thể tính cả DNS/TCP/TLS.
- **Server handler duration**: khoảng thực thi handler instrumented; thường không gồm inbound queue, TLS parse, outbound proxy.
- **Proxy upstream time**: từ proxy gọi upstream đến phản hồi theo semantics của reverse proxy, không đồng nghĩa backend handler.
- **Full transfer duration**: bao gồm response body bytes/flow control và client deserialization, rất khác request header TTFB.

### 19.1. curl timing là mốc tích lũy, không cộng dồn

```bash
# Chỉ với endpoint được cho phép; lệnh này tạo một HTTPS request thật.
curl --silent --show-error --output /dev/null \
  --connect-timeout 5 --max-time 15 \
  --write-out 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.partner.example/health'
```

Ví dụ không có proxy/retry, new connection:

```text
dns=0.015 connect=0.045 tls=0.100 ttfb=0.520 total=0.650 (seconds)
DNS ≈ 15 ms
TCP incremental ≈ 45 - 15 = 30 ms
TLS incremental ≈ 100 - 45 = 55 ms
TLS ready -> first response byte ≈ 520 - 100 = 420 ms
Response body drain ≈ 650 - 520 = 130 ms
```

Không cộng `15+45+100+520+650`, vì các giá trị là các mốc đã **bao gồm** phần trước. Nếu dùng forward proxy, connection reuse hoặc HTTP/3, phải đọc semantics của client/phase thay vì áp công thức vô điều kiện.

## 20. HTTP/2 và gRPC: nhiều logical requests trên một TCP connection

HTTP/2 multiplexes nhiều streams qua TCP/TLS; một gRPC call có thể gồm HEADERS/DATA/trailers, flow control, retries hoặc streaming kéo dài. Một TCP segment mã hóa có thể chứa dữ liệu của nhiều logical streams, nên không tự ghép một TCP seq/ACK với một gRPC request bằng cách chọn “timestamp gần nhất”.

Dùng client/server trace ID, RPC method/stream labels, transport metrics, HTTP/2/gRPC telemetry và proxy logs ở ranh giới được phép. TCP packet loss trên một connection có thể tạo **head-of-line blocking** ảnh hưởng nhiều streams; một span chậm không khẳng định TCP path của riêng nó đã bị mất gói.

### 20.1. Streaming duration không phải một network latency

Một gRPC stream sống 5 phút vì nghiệp vụ, total span 300 s là hợp lệ. Muốn đo độ trễ phải định nghĩa *per-message* send/read event, sequence/request ID, flow-control wait, heartbeat và deadline. Không lấy tổng lifespan gọi là “one-way delay 300 giây”.

## 21. HTTP/3/QUIC không dùng TCP SYN

QUIC thường chạy trên UDP và có cơ chế kết nối, mã hóa, retransmission/loss recovery, streams riêng; HTTP/3 không xuất hiện TCP SYN/SYN-ACK ở cùng path. QUIC Connection ID có thể giữ nhận diện logical connection qua NAT rebinding/migration; UDP 5-tuple có thể thay đổi.

- Không lọc chỉ `tcp port 443` rồi kết luận HTTP/3 chưa phát gói.
- UDP capture thụ động thường không đọc được HTTP request/stream metadata do mã hóa.
- Client/server QUIC transport traces/counters có thể cho RTT, handshake, PTO, packet loss, stream timing; packet numbers/encryption và tooling phụ thuộc version.
- Một browser có thể fallback sang HTTP/2/TCP nên cần ghi ALPN/protocol thực.
- One-way timestamps vẫn cần đồng bộ clocks và điểm capture chính xác.

## 22. Proxy/LB/service mesh tạo nhiều legs với đồng hồ khác nhau

```text
Client A -- TCP leg 1 --> Forward proxy P
       P -- TCP leg 2 --> LB L
       L -- TCP leg 3 --> Mesh ingress M
       M -- TCP leg 4 --> Backend B
```

Mỗi leg có thể có NAT, TLS termination, connection pooling, TCP sequence space và timestamp source khác. Nếu app A báo duration 300 ms còn backend handler B 40 ms, **260 ms là thời gian chưa phân bổ**, không phải network transit 260 ms. Có thể là DNS, pool, proxy authentication, gateway queue, retries, TLS, response transfer hoặc scheduling.

### 22.1. NAT và correlation ID

A gửi `10.10.4.20:51872 → 203.0.113.25:443`, firewall SNAT thành `198.51.100.10:40123`. Nếu capture server filter theo original source sẽ không thấy packet dù network khỏe. Ghép NAT mapping/session logs, connection time và 5-tuple tại từng hop; với L7 proxy, ghép qua request/trace IDs vì TCP seq thay đổi.

## 23. Dấu thời gian kernel capture khác lúc packet ra dây

Linux software capture tại TX có thể xảy ra **trước qdisc/driver/NIC queues và segmentation**, còn RX software timestamp có thể xảy ra **sau NIC/driver/NAPI/interrupt moderation**. Do đó `TX capture A→RX capture B` chứa cả delays tại host/capture hooks, không thuần propagation.

### 23.1. Offloads làm packet view khác wire

| Tính năng | Hiệu ứng trên capture | Không nên suy |
|---|---|---|
| TSO | TX capture thấy TCP payload rất lớn trước NIC segmentation | “Ethernet MTU đang là 64 KiB” |
| GSO | Segmentation bị dời về sau | Wire có một segment như capture |
| GRO/LRO | RX capture có thể gộp nhiều segments | Một packet khổng lồ trên wire |
| Checksum offload | TX capture báo checksum chưa tính/incorrect | Mọi gói bị corrupt |
| Interrupt coalescing | RX processing thành batch | Trễ wire tuyệt đối bằng timestamp CPU |
| Tunnel offload | Inner/outer headers hiện ở hook khác | Packet chắc đi qua tunnel đúng |

Lệnh chỉ đọc:

```bash
ethtool -k eth0
ethtool -S eth0
ethtool -T eth0
```

**Không tắt offloads** trên production cho PCAP dễ nhìn. Ghi khả năng timestamp/offload và dùng captures từ điểm đo phù hợp; NIC `ethtool -T` có khả năng hardware timestamp **không chứng minh** capture hiện tại đã dùng nó.

## 24. Queueing/scheduling giữa app và wire

Trong host có thể có:
- thread pool/HTTP client connection pool wait;
- JVM GC pause, runtime scheduling, CPU throttling;
- TLS encryption/record buffering;
- socket send queue, TCP congestion window/pacing;
- qdisc shaping, driver/NIC TX ring;
- server kernel accept queue, reverse proxy admission queue;
- client read callback/deserialization sau khi RX.

| Quan sát | Nên ưu tiên |
|---|---|
| App begin→write 80 ms, TX capture gần write | App/queue/GC/pool |
| App write hoàn tất rồi TX capture trễ | Kernel send queue/qdisc/NIC (điểm capture còn sai số) |
| A TX→B RX cao, clocks được calibration | Network/middleboxes hoặc capture biases |
| B RX→handler start cao | Proxy/TLS parse/accept queue/scheduler |
| Handler end→B TX cao | Response queue/serialization/flow control |
| A RX→client complete cao | Callback/deserialization/processing |

Lưu ý: socket `write()` hoàn tất thường nghĩa bytes được chấp nhận vào buffer, không bảo đảm packet đã ra NIC; TCP ACK được nhận cũng không đồng nghĩa backend app đã xử lý xong.

## 25. Kích thước payload, serialization và throughput

Một transfer lớn có thể mất thời gian vì **đưa đủ bits lên link**, không phải vì one-way propagation cao:

```text
Serialization time (ideal) = bits / line rate
1500 bytes at 100 Mb/s:
  (1500 * 8) / 100,000,000 ≈ 0.00012 s = 0.12 ms

16 MiB at 10 Mb/s:
  (16 * 2^20 * 8) / 10,000,000 ≈ 13.42 s
  (before Ethernet/IP/TCP/TLS overhead, queueing, retransmission)
```

Nếu một HTTP POST 16 MiB mất 14 giây còn SYN RTT 5 ms, không được gọi “mạng latency 14 giây”. Đó có thể gần throughput lower bound hoặc server/proxy buffering. So bytes, bandwidth, retransmission, TCP receive window, congestion control và app body processing.

## 26. Cách ghép packet ở hai điểm đo

Ví dụ từ A và B:

```text
A TX candidate:
  src=10.10.4.20:51872 dst=10.40.8.15:443
  TCP seq=1219920, ack=88550, len=1200
  capture=03:00:00.100

B RX candidate:
  src=10.10.4.20:51872 dst=10.40.8.15:443
  TCP seq=1219920, ack=88550, len=1200
  capture=03:00:00.109
```

Đây là **ứng viên cùng segment**, chưa mặc nhiên là đúng một occurrence. Hãy kiểm tra TCP retransmission, TSO/GRO split/merge, options, NAT/connection reuse và packet loss trong capture. Nếu qua L7 proxy, hai legs có TCP sequence spaces độc lập; ghép qua request/trace ID + proxy logs/NAT logs.

### 26.1. Matching tiêu chí theo mức độ tin cậy

| Mức | Bằng chứng | Hạn chế |
|---|---|---|
| Thấp | Cùng timestamp và TCP port | Nhiều connections cùng port |
| Trung bình | 5-tuple và timestamps tương thích | NAT/reuse/retransmits |
| Cao hơn | 5-tuple + seq/ack/flags/len/options + NAT mapping | Offloads và proxy termination |
| Mạnh | Nhiều điểm bắt gói, synchronized clocks, matching packet occurrence + app/trace ID | Vẫn cần đo clock/capture uncertainty |

Không nói “đã ghép chính xác từng byte của request” nếu TLS mã hóa và transport multiplexing che phần ứng dụng.

## 27. IPv4, IPv6 và các route khác nhau làm sai đối chứng

Một hostname có A/AAAA, client chọn IPv6 trong khi operator chỉ filter IPv4 `host 203.0.113.25`. Không thấy packet IPv4 không chứng minh app chưa connect. Khi qua VPN/NAT64/proxy, IP family của client→proxy có thể khác proxy→origin.

Checklist mini:
- Actual remote IP:port và family của **socket ứng dụng**.
- Source IP và interface/network namespace.
- Các routes IPv4/IPv6 và NetworkPolicy/SG tương ứng.
- Return path có đối xứng không, ECMP/overlay/VPN segments.
- Capture filter có bao phủ TCP/UDP, v4/v6 và NAT translations?
- Timestamp nào thuộc inner TCP và timestamp nào thuộc outer tunnel packet?

RTT/2 chỉ ước lượng one-way khi giả định hai hướng tương đối đối xứng; không phải phép đo OWD thật.

## 28. Thu packet capture an toàn và đúng thời gian

Lệnh Linux minh họa chỉ dành host/flow được phép:

```bash
# Một điểm đo, giới hạn 100 packets và 128 bytes mỗi packet.
# Đổi eth0/IP theo source interface và source after NAT phù hợp.
sudo tcpdump -ni eth0 -tttt -s 128 -c 100 \
  'host 198.51.100.20 and tcp port 443'
```

- `-nn` (nếu dùng) tránh DNS/service-name resolution gây thêm delay/traffic khi hiển thị; ví dụ `-n` đã không resolve hostname.
- `-tttt` hiển thị ngày giờ theo timezone của host, không phải bảo đảm UTC hoặc wire timestamp. Ghi timezone cùng log.
- `-tt` thường in Unix epoch seconds có phần thập phân, thuận tiện chuyển UTC; timestamp source vẫn là capture platform.
- `-s 128` giới hạn snap length, nhưng IP/TCP header/extensions và một phần payload vẫn có thể nhạy cảm; `-c 100` giới hạn số packet chứ không giới hạn wall time (nếu traffic không tới, command có thể chờ).
- Với PCAP lưu file, phải có secure storage, retention, RBAC và redaction. Không thu full HTTP payload/token hoặc TLS key logs.
- `tcpdump` đòi quyền/capabilities; thiếu quyền là blocker phép đo, **không** chứng minh network không hoạt động.
- Bản capture host TX/RX có thể sai khác NIC wire vì offload và driver; ghi cả packet drops của tool.

### 28.1. Một capture không thấy packet có nhiều lý do

| Khả năng | Phép đối chiếu |
|---|---|
| Filter sai IP vì NAT/proxy | Socket/NAT/session logs |
| Sai netns/NIC/VLAN/tunnel layer | Interface list, route, Pod/host topology |
| DNS chọn IPv6/QUIC thay IPv4/TCP | Actual socket protocol/family |
| Capture chạy sau lúc gói đã đi | App request time/clock |
| Sampling/offload/kernel drop | Capture statistics/NIC counters |
| App chưa gọi socket (queued) | App event/connection pool metrics |
| Packet bị drop ở hop trước capture | Capture tại điểm trước đó nếu được phép |

Không đổi firewall/route chỉ vì `tcpdump` rỗng khi chưa chứng minh đây là **điểm đo đúng**.

## 29. Linux diagnostics: đọc clock, TCP và route cùng lúc

```bash
# Clocks (không chỉnh NTP):
date -u '+%Y-%m-%dT%H:%M:%S.%NZ'
timedatectl status
chronyc tracking

# Listen/established sockets:
ss -tnpi
ss -ltnp

# Chọn route cho IP đúng:
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:abcd::20

# Các counter TCP/kernel/NIC, đọc snapshot hai lần:
nstat -az
ip -s link show dev eth0
ethtool -S eth0
```

Nếu `chronyc`, `nstat`, `ethtool` hoặc `ss` không cài trong image, dùng công cụ được platform hỗ trợ; không tự cài package hoặc xin privileged container chỉ để quan sát. `ss -ti` có thể cho RTT/retransmission state ước lượng của một socket, nhưng không phải packet-by-packet historical transcript và có thể không còn socket lúc xem.

### 29.1. CPU, GC và scheduler là dữ liệu đối chứng

Quan sát JVM GC pause logs, process CPU, container CPU throttling, event loop lag và connection pool pending. Một pause 250 ms trùng thời gian client span chậm trong khi TCP RTT ổn định gợi ý **runtime delay**; không được tự restart JVM/tắt GC hoặc thay node resource quota trước khi xác minh với app/platform owner.

## 30. Windows diagnostics và clock context

PowerShell read-only:

```powershell
Get-Date -Format o
w32tm /query /status
Get-NetTCPConnection -State Established |
    Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
```

`Test-NetConnection` tới một host/port là **phép thử tạo traffic**, chỉ dùng với endpoint cho phép. Windows Performance Monitor/ETW/network tracing có khả năng đo sâu hơn nhưng bật collection, retention và payload capture cần approval. Timestamp Windows event log, ETW/QPC, PowerShell wall time và packet capture không tự chia sẻ cùng độ chính xác.

## 31. Cloud flow logs và firewall logs thường đã aggregate

Một VPC flow log có thể biểu diễn một **khoảng 1–10 phút**, 5-tuple, action, bytes, packets, start/end times. Không nhất thiết có record cho mỗi SYN, mỗi HTTP request hoặc từng retransmission. Provider có thể sampling/aggregation/delivery lag; field semantics cần đọc theo loại log thực.

Ví dụ:

```text
Flow log:
  start=03:00:00Z end=03:01:00Z
  src=10.10.4.20:51872 dst=10.40.8.15:443
  packets=48 bytes=60000 action=ACCEPT

Application:
  request start=03:00:22.100Z
  request timeout=03:00:22.900Z
```

**Không** phát biểu “network accepted đúng request ở 03:00:22.100” chỉ từ một record tổng hợp 60 giây; ACCEPT ở logging hook là verdict lớp đó, chưa chứng minh backend nhận full data/response. Cần packet/app/proxy evidence đúng window.

### 31.1. Log ingestion order có thể khác event order

Firewall log sau 30 giây, application log sau 2 giây, packet capture upload sau 5 phút: thứ tự dashboard hiển thị phụ thuộc pipeline. Sắp xếp theo **event time đã chuẩn hóa**, đồng thời ghi `ingestion_time` để giải thích data late/missing.

## 32. Metrics percentile/histogram không chỉ ra packet nào chậm

Prometheus histogram cổ điển có thể trả p95 client request latency:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_client_request_duration_seconds_bucket[5m])
  )
)
```

Chỉ minh họa: tên metric/bucket và labels phải tồn tại trong môi trường thực. Đây là **phân bố thời gian request ứng dụng trên cửa sổ 5 phút** theo instrumented start/end, không phải one-way wire delay và không phải một trace cụ thể.

Không:
- Trừ p95 client − p95 server rồi khẳng định “p95 network latency”; percentiles của các tập khác nhau không có tính chất cộng/trừ tuyến tính.
- Dùng percentile từ hai clusters khác sample rate/traffic mix để so packet.
- Gọi histogram `request_duration` là RTT nếu nó gồm server processing/retries.
- Dùng bucket 5 phút để giải thích outage 200 ms theo đúng giây.

Hãy kết hợp high-cardinality request IDs trong logs/traces (có kiểm soát) với aggregate metrics để xác định cohort, không nhồi trace ID vào nhãn Prometheus gây cardinality explosion.

## 33. Sampling và selection bias trong logs/traces

Nếu tracing lấy mẫu 1%, một flow bị mất packet có thể không có trace; không nên suy “không có trace lỗi → mạng khỏe”. Head-based sampling có thể mất các rare failure; tail-based sampling có thể thu preferentially slow/error traces, làm sample không đại diện cho toàn request population.

Các trường cần ghi:
- Sampling rate/method ở client, proxy và server.
- Có bị drops/backpressure từ collector/exporter không?
- Traceparent có bị gateway strip/rewrite không?
- Có log-level sampling theo lỗi, retries hay size không?
- Event time vs ingest time của các sample.
- Metric histogram denominator/trafﬁc mix, endpoint/zone/protocol.

**Không tăng tracing toàn fleet lên 100%** hoặc dump full headers để tìm một lỗi ngẫu nhiên nếu chưa có owner và privacy/performance budget. Ưu tiên scoped sampling của một cohort/endpoint sau khi được duyệt.

## 34. Ví dụ tính timeline và sai số hoàn chỉnh

Giả định một lần trao đổi ngắn:

```text
Client app wall start (A):         03:00:00.080Z
A kernel TCP data TX capture:      03:00:00.100Z
B kernel TCP data RX capture:      03:00:00.108Z
B handler start log:               03:00:00.118Z
B handler end log:                 03:00:00.158Z
B kernel response TX capture:      03:00:00.162Z
A kernel response RX capture:      03:00:00.173Z
Client app completion:             03:00:00.190Z

Measured clock offset B minus A: +5 ms
Estimated total cross-host capture uncertainty: +/- 4 ms
```

Tách có điều kiện:

1. App A start→A TX capture = `20 ms`: **client-side pre-wire path**, gồm queue/socket/capture bias; không mặc nhiên DNS.
2. A TX→B RX raw = `8 ms`; trừ offset B−A = `8−5 = 3 ms` estimated. Với uncertainty ±4 ms, không công bố đây là propagation chính xác 3 ms.
3. B RX capture→handler start: raw `10 ms` trên B clock, có thể gồm TLS/proxy/runtime scheduling/capture effects.
4. B handler start→end = `40 ms` trên B clock (nếu timestamp cùng timebase và wall clock không step; monotonic duration đáng tin hơn).
5. B handler end→B TX capture = `4 ms`: output/scheduler/stack.
6. B TX→A RX raw = `11 ms`, nhưng chiều này `A_recv − B_send`; do B ahead 5 ms, corrected ~`11+5=16 ms`. Khác A→B có thể do asymmetric path/queues hoặc capture uncertainty.
7. A RX→client completion = `17 ms`: client read/deserialization/callback.
8. Total A app start→complete = `110 ms` trên cùng host (nên instrument bằng monotonic duration).

**Lưu ý toán học:** các khoảng ở trên chỉ là mô hình giả định cùng packet occurrences, cùng request, không có retransmissions, mỗi boundary có semantics nhất quán. Với offset uncertainty, không được cộng các ước lượng trung tâm rồi phủ nhận sai số. Tại sao return corrected 16 ms khác forward 3 ms là **giả thuyết cần kiểm tra**, không tự kết luận một router lỗi.

## 35. Ví dụ cấu trúc log để tránh nhầm timestamp

```json
{
  "event_time_utc": "2026-12-08T03:00:00.100Z",
  "event_name": "http_client_request_start",
  "service": "checkout",
  "instance": "pod-checkout-example",
  "trace_id": "example-redacted",
  "span_id": "example-redacted",
  "request_attempt": 1,
  "target_host": "api.partner.example",
  "remote_ip": "198.51.100.20",
  "remote_port": 443,
  "protocol": "TCP",
  "clock_source": "wall_utc_for_event",
  "elapsed_ms_from_monotonic": 0,
  "sampled": true
}
```

Trong production, trace IDs cần random/opaque và kiểm soát retention; không đưa customer IDs, Authorization headers hoặc body. Đừng khẳng định raw Unix/wall time trong log là UTC chuẩn nếu logger thực sự dùng timezone local; schema phải có timezone/offset hoặc format xác định.

### 35.1. Log nhiều pha có cùng attempt ID

```text
trace=t1 attempt=1 +0.0ms  start
trace=t1 attempt=1 +8.5ms  pool_acquired
trace=t1 attempt=1 +9.1ms  connect_start remote=198.51.100.20:443
trace=t1 attempt=1 +22.2ms tcp_connected
trace=t1 attempt=1 +47.9ms tls_connected
trace=t1 attempt=1 +55.0ms request_body_enqueued
trace=t1 attempt=1 +172ms response_headers_received
trace=t1 attempt=1 +184ms response_body_complete
```

Các dấu `+...ms` đo từ monotonic start của **cùng process/attempt**, nên có thể trừ duration mà không bị clock skew giữa hosts. Để đối chiếu server, vẫn cần absolute event time và trace/request ID với clock uncertainty.

## 36. Quy trình điều tra có hệ thống theo 17 bước

1. **Chốt triệu chứng:** request/flow, timestamp, source/destination, HTTP/TLS/TCP error, phạm vi.
2. **Xác định event semantics:** app log ghi start, finish, send, queue hay ingestion?
3. **Chọn timebase:** wall UTC cho correlation; monotonic cho per-process duration.
4. **Đồng bộ bối cảnh thời gian:** timezone, offset/skew/drift, NTP/PTP status và precision.
5. **Ghi request identity:** trace ID/span ID, attempt ID, connection ID và retries.
6. **Xác định actual path:** DNS A/AAAA, proxy/LB/mesh, NAT, protocol family, TCP/UDP.
7. **Lấy app/client phase timings:** queue, DNS, connect, TLS, send, TTFB, response drain.
8. **Lấy server/proxy timings:** ingress/queue/handler/upstream/read/write theo semantics.
9. **Đọc sockets/route trên đúng host/netns:** 5-tuples, active connections, selected IP.
10. **Đo clock/capture limitations:** NTP tracking, software/hardware timestamp source, NIC offloads.
11. **Bắt gói có phạm vi:** đúng interface/filter/time window, bounded snaplen/count và quyền.
12. **Ghép packet occurrences:** seq/ack/len, retransmits, NAT maps, direction.
13. **Tính chênh lệch an toàn:** same-clock deltas trước; cross-host chỉ khi biết offset/uncertainty.
14. **Đọc flow logs/metrics như aggregate:** không nội suy trực tiếp event từng packet.
15. **Lập các giả thuyết có phản chứng:** app scheduler, proxy queue, TCP loss, DNS, server load...
16. **Đối chứng phạm vi:** một Pod/zone, direct vs proxy, v4 vs v6, nhỏ vs lớn, có/không retry.
17. **Báo cáo và chuyển owner:** evidence, uncertainty, change/rollback nếu cần, hậu kiểm theo đúng ranh giới.

Mỗi bước nên trả lời: “Sự kiện nào được đo?”, “Đồng hồ nào?”, “Đúng flow nào?” và “Dữ liệu nào bác bỏ suy luận hiện tại?”.

## 37. Ma trận giả thuyết → bằng chứng phản chứng

| Giả thuyết | Dự đoán kiểm chứng | Phản chứng quan trọng |
|---|---|---|
| App queue làm chậm | App begin→socket write gap tăng | Monotonic gap nhỏ, packet đã ra sớm |
| DNS chậm | Client DNS phase lớn, DNS packets/retries | Không DNS trên request vì cache/reuse |
| TCP network loss | Retransmits/capture drops matched two sides | No packet loss, delay trước socket |
| Proxy queue | P ingress→P upstream connect gap lớn | Proxy forwarding ngay, backend xử lý chậm |
| TLS negotiation chậm | Connect→TLS-ready lớn, handshake flights delayed | Connection reused, TLS không chạy lại |
| Server handler chậm | Monotonic handler duration lớn | Handler nhanh, queue trước handler |
| Clock skew tạo OWD âm | NTP offset/uncertainty giải thích âm | Synchronized hardware timestamps vẫn mâu thuẫn |
| Capture TX trước wire | Offload/qdisc/NIC queue khác hook | HW timestamp có thể định ranh giới TX |
| Logs ingest trễ | Event time đúng, ingest time muộn | App event time thực cũng trễ |
| Flow log ACCEPT chứng minh app nhận | Chưa đủ, cần B RX/HTTP log | B không nhận hoặc app không parse |
| Retry tăng total request | Multiple attempts/backoff spans | Chỉ một attempt, không backoff |
| IPv6 route chậm | App chọn AAAA, v6 SYN/retries | App socket IPv4 hoặc proxy path |
| Response download lớn | TTFB thấp, total/body time cao | TTFB cũng chậm và body rất nhỏ |
| BGP/VPN failover | Route transition đúng thời gian | Route và tunnel state ổn định, chỉ app pause |

## 38. Cách diễn đạt mức độ chắc chắn và giới hạn

| Mức | Được phép phát biểu | Chưa nên nói |
|---|---|---|
| **Quan sát đơn** | “A capture thấy TX candidate 03:00:00.100” | “Packet ra wire chính xác lúc đó” |
| **Tương quan** | “Request chậm trùng thời gian TCP retransmit” | “Retransmit chắc là nguyên nhân” |
| **Giả thuyết mạnh** | “A TX, B không RX và capture valid cùng window” | “Hỏng đúng firewall X” khi thiếu logs |
| **Ước lượng có sai số** | “OWD trung tâm ~3 ms, uncertainty ±4 ms” | “OWD chính xác 3.000 ms” |
| **Nguyên nhân được xác minh** | Có chain app→socket→packet→peer và phản chứng, hậu kiểm | Khẳng định khi chỉ nhìn p95 |
| **Chưa kiểm tra** | “Peer B không có packet capture/logs” | Tự điền B ACCEPT hoặc time=0 |

Nêu “cùng khoảng” khi timestamps độ phân giải phút; chỉ phát biểu “xảy ra trước” nếu chênh lớn hơn uncertainty và bằng chứng order/causality đủ. Không gọi every unknown gap là “network latency”.

## 39. Ca thực hành A — App ghi 250 ms trước khi xuất hiện SYN

**Triệu chứng:** Java client ghi `request_start=03:00:00.100Z`; TCP SYN xuất hiện trên source capture lúc `03:00:00.350Z`, SYN→SYN-ACK RTT chỉ 8 ms.

**Giả thuyết:** 250 ms trễ tại client trước network (pool, DNS, scheduler, event loop). Nhưng có thể capture không bắt SYN đầu, hoặc request dùng connection đã tồn tại và SYN 03:00:00.350 thuộc request khác.

**Phép thử:** Ghép exact attempt ID, socket creation/start, client monotonic spans, pool wait/GC logs, capture 5-tuple và DNS phase. Nếu SYN thực là của request khác, phép trừ không hợp lệ.

**Kết luận:** Chỉ khi biết cùng connection/attempt mới ghi “client-side pre-connect gap ~250 ms”; **không** ghi “mạng chậm 250 ms” từ hai timestamp.

## 40. Ca thực hành B — One-way delay âm vì clock skew

**Dữ liệu:**

```text
A TX capture:              03:00:00.100Z
B RX capture:              03:00:00.097Z
Raw B-A:                   -3 ms
A clock offset:            +2 ms
B clock offset:            -6 ms
Assumed capture bias:      negligible only in this exercise
```

**Tính:** Offset B−A = `−6−(+2)=−8 ms`; corrected OWD = `−3−(−8)=5 ms`.

**Giới hạn:** Nếu mỗi offset có uncertainty ±4 ms, không công bố 5 ms là chính xác; combined uncertainty còn capture bias. Xác minh UTC conversion và same packet occurrence. Không tự sửa NTP production để làm graph đẹp.

## 41. Ca thực hành C — Log collector “đến muộn” dù mạng không chậm

**Triệu chứng:** 03:00:01 app ghi HTTP 200, dashboard đến 03:01:05 mới hiển thị event và báo “65 giây network delay”.

**Bằng chứng:** Event timestamp trong JSON vẫn 03:00:01, log agent batch queue bị đầy, collector ingest_time 03:01:05; client monotonic request duration 42 ms, TCP packet capture bình thường.

**Phân tích:** Đây là log ingestion lag, không phải 65 giây truyền HTTP data. Đọc logging pipeline/backpressure, phân biệt event/ingestion time và có bị log sampling drops không.

## 42. Ca thực hành D — Proxy queue làm app latency cao, TCP RTT thấp

**Triệu chứng:** Client HTTP duration 420 ms, TCP SYN RTT client→proxy 4 ms, backend handler 30 ms. Người vận hành gán 386 ms còn lại cho đường truyền WAN.

**Bằng chứng:** Proxy ingress nhận request lúc 03:00:00.100, nhưng bắt đầu upstream connect lúc 03:00:00.370 vì admission queue. Backend nhận sau đó và xử lý nhanh.

**Phân tích:** 270 ms queue nằm tại proxy, không phải packet propagation. So proxy request/queue metrics và connection pool/circuit breaker, giữ request ID; không tắt rate limit security để đo.

## 43. Ca thực hành E — SYN retransmission bị hiểu là OWD > 1 giây

**Dữ liệu:** A SYN đầu lúc `03:00:00.100` bị drop, A retransmit SYN lúc `03:00:01.100`; B bắt SYN retransmit lúc `03:00:01.103`. Operator trừ B recv − A first send ≈ 1003 ms và gọi propagation.

**Phân tích:** Khoảng này bao gồm ~1000 ms chờ retransmission. Nếu clocks có thể so và cùng retransmitted packet, A retransmit→B RX ≈3 ms chưa kể capture biases. Phải ghép **packet occurrence** bằng seq/time/counters; không xem ACK của bản retransmit như phản hồi gói đầu.

## 44. Ca thực hành F — TSO làm capture thấy TCP payload lớn hơn MTU

**Triệu chứng:** Source capture `tcpdump` thấy “TCP packet len=48000 bytes” ở NIC MTU 1500. Nghi mạng đang truyền một jumbo packet sai MTU, khiến delay.

**Phân tích:** TX capture có thể thấy super-segment trước TSO/GSO chia thành wire frames. Trước khi kết luận MTU mismatch, xem `ethtool -k`, điểm capture, peer capture/GRO và ICMP PTB/retransmission evidence.

**An toàn:** Không tắt TSO/GRO/CPU offload production để “sửa” bản capture; cần approved lab hoặc capture ngoài host nếu phải biết wire frame sizes chính xác.

## 45. Ca thực hành G — Đọc sai `curl time_appconnect` là TLS-only

**Dữ liệu:** curl hiển thị `dns=0.015, connect=0.045, tls=0.100, ttfb=0.520, total=0.650` (giây). Báo cáo viết: “TLS handshake tốn 100 ms, DNS 15 ms, TCP 45 ms”.

**Phân tích:** Đây là milestones tích lũy. Trong điều kiện một kết nối mới không proxy, TLS incremental khoảng `0.100−0.045 = 0.055 s`, TCP incremental 30 ms. Nhưng nếu có proxy/connection reuse, interpretation phải thay theo tool semantics. Không cộng các milestones như các duration độc lập.

## 46. Ca thực hành H — HTTP/2 có request chậm nhưng không có SYN mới

**Triệu chứng:** gRPC call bắt đầu 03:00:00.100, span 800 ms, packet capture không thấy SYN hay TLS ClientHello gần đó; có TCP packets trên connection được lập 20 phút trước.

**Phân tích:** HTTP/2 multiplexing/keepalive: request được gửi qua stream trên existing TCP/TLS socket. Cần gRPC request/stream ID, client queue, flow control, upstream server handler và TCP packet loss của connection; không chốt “app chưa gửi” vì không có SYN.

## 47. Ca thực hành I — HTTP/3 QUIC chạy UDP, filter TCP rỗng

**Triệu chứng:** Browser báo HTTP/3 request 200 ms, operator `tcpdump 'tcp port 443'` không thấy packets và gọi “packet capture bị lỗi”.

**Phân tích:** QUIC trên UDP; đúng BPF cần quan sát UDP/443 và actual 5-tuple/ALPN, đồng thời QUIC endpoint telemetry cho handshake/loss/stream. UDP packet capture mã hóa không tự liên hệ stream HTTP cụ thể; ghi connection ID nếu telemetry cho phép. Không chuyển toàn hệ thống về HTTP/2 chỉ để dễ capture.

## 48. Ca thực hành J — NTP step khiến duration tính từ wall clock âm

**Dữ liệu:** Java application log wall start `03:00:00.500Z` và wall finish `03:00:00.420Z` sau một lần clock step lùi 150 ms. Trong cùng request, `System.nanoTime()` elapsed đo 70 ms, response HTTP 200.

**Phân tích:** Phép trừ wall finish − wall start = −80 ms sai để biểu diễn elapsed; code không gửi request “ngược thời gian”. Ghi NTP step event, monotonic duration, clock source; tránh thay clock service để che lỗi instrumentation. Khuyến nghị app owner dùng monotonic clock cho duration và wall UTC cho correlation.

## 49. Ca thực hành K — NTP synchronized nhưng uncertainty lớn hơn OWD

**Dữ liệu:** `chronyc tracking` A/B báo synchronized; đo cross-host A TX→B RX raw 2 ms. Tổng uncertainty clock/capture theo runbook ±8 ms.

**Phân tích:** Không thể khẳng định propagation đúng 2 ms hay so với SLO 3 ms. Giới hạn cho phép kết luận “one-way chưa được đo đủ chính xác”; dùng synchronized hardware timestamps/PTP được phê duyệt hoặc same-host RTT và bounds. NTP status xanh không là chứng nhận microsecond.

## 50. Ca thực hành L — NAT làm hai captures tưởng không cùng flow

**Bối cảnh:** Client capture A thấy `10.10.4.20:51872 → 10.40.8.15:443`; capture ở cloud gateway B thấy `198.51.100.10:40123 → 10.40.8.15:443`. Team bảo request không đi đến B vì source khác.

**Phân tích:** Firewall SNAT chuyển source IP và ephemeral port. Đọc NAT/session map, exact time, TCP seq/ACK và destination. Nếu middlebox terminate TCP, còn cần proxy request ID và separate legs; không ghép hai TCP seq spaces khi có termination.

## 51. Ca thực hành M — p95 client trừ p95 server bị gọi là p95 mạng

**Dữ liệu:** p95 client duration = 350 ms, p95 backend handler = 80 ms. Báo cáo kết luận “p95 network = 270 ms”.

**Phân tích:** Percentiles không trừ tuyến tính; hai p95 có thể từ **các requests khác nhau** và client span chứa proxy/retries/DNS. Ghép cùng request IDs cho một cohort, so phân bố component durations hoặc trace spans tương ứng với clock semantics đã biết. Chỉ gọi 270 ms là **hiệu hai thống kê**, không phải p95 network latency.

## 52. Ca thực hành N — JVM GC pause trùng lúc HTTP timeout

**Triệu chứng:** Client span 480 ms; network TCP handshake chỉ 6 ms và server handler 25 ms. App GC log ghi stop-the-world 320 ms giữa request start và client write.

**Phân tích:** Runtime pause/queue là giả thuyết mạnh cho pre-wire delay. Cần monotonic spans, GC event/clock correlation và socket capture; không khẳng định toàn bộ 320 ms cộng trực tiếp vào request nếu events overlap hoặc khác threads. Chuyển app/GC owner, không thay network route theo suy đoán.

## 53. Ca thực hành O — Server handler nhanh nhưng reverse proxy đợi body

**Bối cảnh:** Backend handler log 20 ms. Client POST 16 MiB mất 18 s; reverse proxy cấu hình request-body buffering và internet uplink 10 Mb/s.

**Phân tích:** Client transfer/serialization và proxy buffering xảy ra **trước khi handler bắt đầu**, nên server 20 ms không chứng minh toàn bộ 18 s là đường truyền propagation. Thu body bytes/transfer rate, ingress timeline/queue, backpressure; so throughput lower bound, không suy từ ping RTT.

## 54. Ca thực hành P — Flow log ACCEPT trong cửa sổ 60 giây

**Dữ liệu:** Cloud flow log `03:00:00–03:01:00, packets=120, ACCEPT`; một Java request timeout tại `03:00:22.100–03:00:23.100`. Nhóm bảo “flow log chứng minh request đó được accept lúc 22.1”.

**Phân tích:** Record aggregate không chứng minh từng request/packet, và ACCEPT ở hook không nói server app nhận. Cần finer-grained proxy/app log hoặc bounded captures cùng 5-tuple/attempt, ghi sampling/granularity. Không biến flow-level window thành per-packet timestamp.

## 55. Ca thực hành Q — Dual-stack khiến capture IPv4 trống

**Triệu chứng:** A/AAAA đều tồn tại; operator capture IPv4 `203.0.113.25:443` không thấy SYN. JVM log cho biết connect tới IPv6 `[2001:db8:abcd::25]:443` rồi timeout.

**Phân tích:** Đúng là capture IPv4 rỗng, nhưng không chứng minh client chưa gửi. Kiểm tra actual remote socket, `ip -6 route get`, IPv6 firewall/NetworkPolicy và capture v6 tại đúng interface. Không xóa AAAA toàn vùng hay ép JVM IPv4 production nếu chưa được duyệt.

## 56. Ca thực hành R — Hai chiều route bất đối xứng, RTT/2 gây ước lượng sai

**Dữ liệu:** Same-host TCP RTT tại A ~38 ms. Hai captures được hardware timestamp synchronized theo runbook cho thấy A→B ~7 ms, B→A ~29 ms, còn khoảng processing/capture ~2 ms (đã tính giới hạn sai số).

**Phân tích:** Lấy RTT/2 =19 ms cho mỗi hướng sai khi route/queuing bất đối xứng. Xác minh correct packet pairing, offset, routes/NAT/ECMP và capture uncertainty; nếu cần one-way SLO, dùng phép đo hai điểm đã hiệu chuẩn thay vì chia đôi RTT. Không đổi route production chỉ vì một sample có chênh.

## 57. Bài tập tự luyện có đáp án

### Bài 1 — Application log ghi “request started”; đã có packet ra NIC chưa?

**Đáp án:** Chưa chắc. Log có thể xuất hiện trước queue, DNS, connection pool, TCP/TLS establishment và socket write. Phải so request attempt, socket event, capture tại source và NIC timestamp semantics.

### Bài 2 — Vì sao `write()` trả về thành công không chứng minh server nhận bytes?

**Đáp án:** Write có thể chỉ đưa dữ liệu vào kernel/socket buffer. TCP congestion/pacing/queue, offload, retransmit hoặc proxy còn ở phía sau. Cần matching TX/RX captures và ACK/peer app evidence, không lấy write return làm wire TX.

### Bài 3 — Nên dùng `Instant.now()` hay `System.nanoTime()` để đo elapsed trong Java?

**Đáp án:** Dùng monotonic `System.nanoTime()` cho duration trong cùng JVM; wall UTC `Instant.now()` để tương quan event liên máy. Monotonic values từ hai machines không trừ trực tiếp được.

### Bài 4 — Bằng chứng nào cho thấy wall time bị NTP step?

**Đáp án:** Event timestamps bất thường/đảo thời gian trùng đồng bộ/clock adjustment logs, trong khi monotonic elapsed vẫn hợp lý. Cần ghi NTP time source/offset và không đổi service đồng hồ trước khi xác minh.

### Bài 5 — A TX tại 03:00:00.100, B RX 03:00:00.111; B ahead A 8 ms. OWD trung tâm là bao nhiêu?

**Đáp án:** Raw =11 ms; corrected =`11−8=3 ms` nếu offset và capture biases được biết/đơn giản hóa. Phải báo uncertainty. Không khẳng định chính xác 3.000 ms chỉ từ format timestamps.

### Bài 6 — A TX 03:00:00.100, B RX 03:00:00.098; network có truyền ngược thời gian không?

**Đáp án:** Không. Raw −2 ms gợi ý skew/clock offset, timezone error, mismatched packet/capture point hoặc incorrect interpretation. Phải đo time domains và source before computing OWD.

### Bài 7 — RTT=40 ms: có chứng minh 20 ms mỗi chiều?

**Đáp án:** Không. Chia đôi RTT cần giả định đối xứng và bỏ qua queue/server processing/capture effects. Một chiều có thể 5 ms, chiều về 33 ms và các phần khác.

### Bài 8 — SYN-ACK có nghĩa backend handler đã nhận HTTP request?

**Đáp án:** Không. TCP SYN-ACK có thể do kernel, LB hoặc SYN proxy. HTTP request data/parse/handler xảy ra sau TCP (với HTTPS còn TLS). Cần app/proxy logs/request IDs.

### Bài 9 — TCP ACK cho data có nghĩa DB transaction đã commit?

**Đáp án:** Không. ACK xác nhận transport reception semantics, không phải application-level success. Cần HTTP response và backend transaction/commit logs để xác minh.

### Bài 10 — Server thấy retransmitted segment 1 giây sau client gửi lần đầu; đó là 1 giây propagation?

**Đáp án:** Chưa. Khoảng gồm thời gian chờ retransmit/RTO; phải ghép bản gửi lại tương ứng ở client với bản nhận server và loại bỏ clock skew. Đọc seq/ACK, SACK và loss evidence.

### Bài 11 — Không có DNS packet ở Pod khi request bắt đầu: DNS latency có bằng 0 không?

**Đáp án:** Không chắc. DNS cache/connection pool/service discovery/proxy-side DNS có thể đã resolve từ trước. Phải biết app resolver, cache TTL và actual destination socket.

### Bài 12 — Một hostname có A và AAAA, nên ghép capture với IP nào?

**Đáp án:** Với **remote IP thực** của socket/request attempt. App có thể chọn IPv4/IPv6 khác thứ tự DNS, hoặc nối tới proxy và proxy resolve origin. Ghi 5-tuple/family sau NAT.

### Bài 13 — Vì sao `curl time_connect=0.050, time_appconnect=0.120` không đồng nghĩa TCP=50ms và TLS=120ms?

**Đáp án:** Đây là milestones tích lũy từ transfer start theo semantics curl. Trong điều kiện kết nối mới đơn giản, incremental TLS ≈70 ms; TCP incremental cần trừ DNS milestone. Proxy/reuse có thể thay phép tách.

### Bài 14 — HTTP/2 request chậm nhưng không có SYN trong time window: đây là lỗi capture?

**Đáp án:** Không mặc định. Nhiều HTTP/2 streams reuse TCP/TLS connection đã lập trước đó; cần stream/request ID, pool metrics, application spans và matching TCP data của connection cũ.

### Bài 15 — Với HTTP/3, tại sao chỉ capture TCP/443 là sai?

**Đáp án:** QUIC thường chạy UDP/443, không có TCP handshake. Cần xác định protocol thực, capture UDP đúng 5-tuple và dùng QUIC endpoint telemetry để ghép encrypted streams.

### Bài 16 — Proxy P nhận request lúc 10:00:00.100, gửi upstream lúc 10:00:00.370; gap này thuộc đâu?

**Đáp án:** Khoảng 270 ms ở **proxy-side pre-upstream** theo hai mốc P cùng clock, có thể do queue, auth, connection pool, routing/processing. Nó không tự là network propagation tới backend.

### Bài 17 — Client duration 300 ms, backend handler 40 ms: nói network 260 ms được không?

**Đáp án:** Không. 260 ms chỉ là phần chênh chưa phân bổ, có thể chứa DNS, proxy queue, retries, TCP/TLS và response delivery; cross-host spans còn skew. Cần đo ranh giới mới.

### Bài 18 — NIC TX capture hiển thị TCP payload 48 KiB trên MTU 1500: kết luận gì?

**Đáp án:** Có thể do TSO/GSO trước segmentation; không thể tuyên bố jumbo packet thực đã qua link. So offload settings, RX capture/hardware tap và PMTU evidence. Không tắt TSO production để test mù.

### Bài 19 — Flow log ACCEPT trong cửa sổ 1 phút chứng minh request cụ thể đã thành công?

**Đáp án:** Không. Aggregate verdict tại logging hook không phải per-request/per-packet app delivery. Cần 5-tuple/time với capture hoặc proxy/app response và biết sampling/aggregation semantics.

### Bài 20 — Một log xuất hiện sau 40 giây trong dashboard: mạng mất 40 giây để gửi HTTP data?

**Đáp án:** Không chắc. Phân biệt event_time với ingestion_time, batch/retry của log agent/collector. Dùng application monotonic duration và packet evidence để đo data path.

### Bài 21 — Có thể tính `p95(client)-p95(server)` để được `p95(network)`?

**Đáp án:** Không. Percentile của hai populations không trừ tuyến tính, có thể từ requests khác nhau; instrumentation ranges có thể chồng lấn. Dùng paired request traces/component durations và distributions đúng cohort.

### Bài 22 — TSO/GRO hoặc kernel capture có ảnh hưởng độ chính xác on-wire timestamp?

**Đáp án:** Có. TX/RX software timestamps, segmentation/aggregation, NIC queues, interrupt coalescing có thể khác thời điểm frame trên wire. Hardware timestamps được hiệu chuẩn giúp hơn nhưng không mặc nhiên có.

### Bài 23 — Nếu packet capture không có gói, có thể kết luận app không gửi không?

**Đáp án:** Chưa. Kiểm tra netns/interface, BPF filter, IPv4/IPv6, TCP/UDP, NAT/proxy, capture window/drops/offload và app socket state. Chỉ kết luận sau khi điểm đo và coverage được xác nhận.

### Bài 24 — Trước khi so hai timestamps ở A/B, cần ghi những gì?

**Đáp án:** Source clock/timezone, NTP/PTP synchronization state, offset/drift và uncertainty, capture timestamp type/hook, resolution, 5-tuple/packet occurrence và event semantics. Nếu thiếu, chỉ báo “cùng khoảng” thay OWD tuyệt đối.

### Bài 25 — Khi nào đủ cơ sở kết luận bottleneck thuộc đường truyền mạng?

**Đáp án:** Khi app/client request identity và attempt đã được ghép với socket/proxy/NAT/TCP flow, timeline được hiệu chuẩn, client pre-wire queue và server handler được loại trừ hợp lý, có evidence queue/drop/retransmit/latency tại network hop cùng hướng đúng flow, và các giả thuyết DNS/TLS/HTTP/ingestion bị phản chứng. Báo phạm vi/sai số, không gọi root cause nếu còn thiếu điểm đo quan trọng.

## 58. Mẫu báo cáo điều tra và checklist đóng sự cố

### 58.1. Biên bản correlation chuẩn

```text
Incident:
  Checkout -> partner API intermittently slow, staging example only
Observed window:
  2026-12-08T03:00:00.000Z to 03:10:00.000Z
User-visible symptom:
  P95 client request duration 400 ms; selected attempt timeout
Scope/cohort:
  Cluster/namespace/Pod UID, service/version, source AZ/region
  Destination hostname/IP, DNS view, protocol and TCP/UDP family
Request identity:
  trace_id=redacted, span_id=redacted, request_id=example-001
  logical request vs attempt/retry identifiers differentiated
App client instrumentation:
  event_time_utc=03:00:00.080Z
  monotonic elapsed_ms=110
  queue/DNS/connect/TLS/TTFB/body stages where measured
  actual remote socket=10.10.4.20:51872 -> 10.40.8.15:443/TCP
Network path:
  Client -> proxy/NAT/mesh/LB -> backend, each leg named
  NAT translation map and source after NAT, if present
  IP family, route/overlay/tunnel and return path identified
Clock sources:
  Client A wall UTC/NTP offset +0 ms (illustrative)
  Server B wall UTC/NTP offset +5 ms (illustrative)
  Offset measurement time, uncertainty and drift recorded
  Capture timestamps: software/kernel, not verified NIC wire stamp
App/client:
  03:00:00.080Z app request start (client wall clock)
A:
  03:00:00.100Z TX candidate seq/ack/len recorded
B:
  03:00:00.108Z RX matching segment (server wall clock)
  03:00:00.118Z server handler start
  03:00:00.158Z handler end; monotonic 40 ms
  03:00:00.162Z TX response candidate
A:
  03:00:00.173Z RX response candidate
  03:00:00.190Z app request complete (monotonic 110 ms)
Calculations:
  A TX -> B RX raw 8 ms; corrected estimate 8-5=3 ms
  Estimated combined uncertainty +/-4 ms (illustrative)
  B TX -> A RX raw 11 ms; corrected estimate 11+5=16 ms
  App start -> A TX =20 ms; A RX -> app complete =17 ms
  All values bounded by capture/clock assumptions
Data quality:
  Captures both sides, loss counters, sampling, offloads, resolution
  Confirm same packet occurrence, no unmatched retransmission
  Cloud flow logs may be aggregated and arrive later
Alternative causes:
  App pool, server queue, asymmetric routing, proxy, retransmission
  DNS, TLS, HTTP/backend and log ingestion checked separately
Assessment:
  Observed vs inferred facts explicitly labeled
  OWD estimate subject to clock/capture uncertainty
  No conclusively isolated physical hop from these data alone
Owner:
  Application/network/platform/on-call roles and review authority
Action:
  Read-only evidence, follow-up tests, approved change/rollback
Post-change:
  Verify same client/flow/packet paths; app monotonic duration
  Check DNS/TCP/TLS/HTTP, retries and error rates, not just packet RTT
```

**Giới hạn của biên bản:** Đây là **dữ liệu giả định** để luyện kỹ năng ghép nhiều nguồn; các mốc ứng dụng và capture được đặt sao cho phép phân rã có thể tính được trong bài. Đừng sao chép những dòng “offset +5 ms” hoặc “packet matching confirmed” vào báo cáo thật nếu chưa đo. Nếu không có quyền tại peer B, phải ghi **B side not observed**, không tự điền B RX theo suy luận từ server HTTP status.

### 58.2. Mẫu câu kết luận có chứng cứ và mức chắc chắn

> “Yêu cầu checkout attempt 1 có duration 110 ms đo bằng monotonic clock của client. Source capture thấy TCP data candidate lúc 03:00:00.100Z, peer capture thấy segment tương ứng lúc 03:00:00.108Z. B đồng hồ nhanh hơn A khoảng 5 ms, vì vậy one-way capture delta trung tâm ~3 ms, với uncertainty ±4 ms và không đại diện hoàn toàn thời gian trên dây. Server handler elapsed ~40 ms, còn pre-TX app/capture gap và response-side interval chiếm phần khác. Chưa đủ dữ liệu để khẳng định một router hay transit link nào gây trễ; cần kiểm tra queue/offload và repeat samples trước khi kết luận.”

Kết luận này **hữu ích dù chưa tìm được root cause**, vì nó phân biệt điều đo được và điều còn là giả thuyết. Câu “network mất 110 ms” không phù hợp dữ liệu trên.

### 58.3. Checklist trước khi tuyên bố một latency thuộc mạng

- [ ] Đúng incident time window, cluster/context, host/Pod/network namespace và service version.
- [ ] Chốt source/destination actual IP:port, TCP/UDP, IPv4/IPv6 và route/return path.
- [ ] Không dùng hostname DNS hay application URL thay **actual remote socket address**.
- [ ] Đã nhận diện client/proxy/LB/service mesh/backend thành các network legs riêng.
- [ ] Đã ghép logical request với request attempts/retries, trace ID, span ID và connection ID.
- [ ] Biết application timestamp đánh dấu **trước/sau** queue, DNS, TCP, TLS, write, read hay handler.
- [ ] Biết timestamp log là event time của producer hay ingestion time của collector.
- [ ] Đã ghi timezone chính xác và quy đổi về UTC khi so các host.
- [ ] Có trạng thái đồng hồ NTP/PTP và đo/ước lượng offset, drift, measurement time, precision.
- [ ] Không coi hai host cùng timezone hoặc NTP “synchronized” là chính xác không sai số.
- [ ] Khi đo duration trong một process, ưu tiên monotonic clock, không trừ wall time khi có step.
- [ ] Không trừ hai monotonic timestamps của các host khác nhau.
- [ ] Với phép đo one-way, đã hiệu chỉnh offset và báo kết quả cùng **uncertainty/capture bias**.
- [ ] Không báo OWD âm là network đi ngược thời gian; kiểm tra skew và packet match.
- [ ] Không lấy RTT/2 làm OWD thật nếu thiếu giả định đối xứng.
- [ ] Biết capture timestamp software/kernel hay hardware/NIC và đường conversion.
- [ ] Đã kiểm tra TSO/GSO/GRO/LRO/checksum/tunnel offloads trước khi suy wire-frame sizes.
- [ ] Đã ghi capture interface, BPF filter, snaplen, packet cap, drop statistics và quyền truy cập.
- [ ] Không tăng full-payload capture hoặc tắt NIC offload ở production thiếu phê duyệt.
- [ ] Đã ghép packet 5-tuple, seq/ack/flags/len và NAT mapping, không chỉ timestamps gần nhau.
- [ ] Đã tách original TCP segment khỏi retransmission hoặc nêu mismatch/candidate ambiguity.
- [ ] Không lấy TCP ACK làm bằng chứng application đã xử lý/commit một request.
- [ ] Đã xét DNS cache, connection pool và absence of new SYN/TLS trên reused HTTP connection.
- [ ] Với HTTP/2/gRPC, có stream/request identifiers và không gán một TCP packet cho một RPC nếu thiếu proof.
- [ ] Với HTTP/3/QUIC, đo đúng UDP/QUIC path và dùng endpoint telemetry thay vì tìm TCP SYN.
- [ ] Với proxy/LB, đã xác định CONNECT/upstream/downstream timestamp semantics và multiple legs.
- [ ] Đã tách connect, TLS, TTFB, server handler, body transfer và client callback durations.
- [ ] Không cộng các milestones tích lũy của curl như những duration độc lập.
- [ ] Đã kiểm tra app scheduler, GC, thread/connection pool, socket buffers, qdisc và NIC queues.
- [ ] Đã xét payload size/bandwidth/serialization với transfers lớn, không gọi toàn bộ là propagation.
- [ ] Đọc flow logs như aggregate theo windows/sampling, không tự xem là packet-specific ACK.
- [ ] Không lấy p95 client trừ p95 server để gọi p95 network latency.
- [ ] Trace sampling/collector backpressure và missing spans được ghi rõ.
- [ ] Không coi “không có log/packet” là không có traffic nếu chưa xác minh coverage.
- [ ] Đã có bảng **quan sát → giả thuyết → bằng chứng bác bỏ → phần chưa xác minh**.
- [ ] Không sửa clock, route, firewall, proxy, sampling, GC policy, NIC offloads trong lúc thu bằng chứng thiếu approval.
- [ ] Có owner, change control, rollback và hậu kiểm đầy đủ từ TCP/TLS/HTTP tới application latency/SLO.
- [ ] Báo cáo cuối phân biệt per-request measured values, cohort metrics và giả thuyết về bottleneck.

### 58.4. Tiêu chí hoàn thành bài học

Một bài phân tích đạt yêu cầu khi người học có thể giải thích:
1. **Ứng dụng đã làm gì** trong khoảng pre-send/post-receive, kể cả những khoảng chưa đo.
2. **Gói thực đã được quan sát tại đâu**, với filter, TCP/UDP, điểm capture và packet occurrence nào.
3. **Đồng hồ có thể so được tới mức nào**, kèm offset và uncertainty.
4. **Khoảng chênh thực chứa gì**, từ queue, serialization, network, proxy, handler, retry tới ingestion.
5. **Vì sao giả thuyết được chọn**, dữ liệu nào sẽ bác bỏ nó và những gì vẫn chưa kiểm tra.

**Kết luận:** Thời điểm ứng dụng ghi nhận một yêu cầu, lúc socket write hoàn tất, lúc kernel capture thấy packet, lúc NIC thực gửi frame, lúc peer nhận và lúc log collector index event là **những ranh giới thời gian khác nhau**. Phân biệt wall clock và monotonic duration, hiệu chỉnh clock skew trước khi trừ timestamps liên host, ghép đúng flow/packet qua NAT và proxy, đồng thời tách DNS, TCP, TLS, HTTP, application queue và backend processing. Chỉ khi có điểm đo đúng cùng sai số rõ ràng mới có thể kết luận phần trễ nào thuộc đường truyền thay vì phỏng đoán từ một request log hoặc TCP capture đơn lẻ. Đây là kỹ năng liên kết dữ liệu quan sát dựa trên bằng chứng của module `NETWORK_TROUBLESHOOTING`.



