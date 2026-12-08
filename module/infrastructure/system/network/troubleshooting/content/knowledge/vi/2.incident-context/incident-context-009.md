# Thiết lập mốc đo bình thường và đồng bộ thời gian giữa các nguồn bằng chứng

Một hệ thống thỉnh thoảng trả HTTP 504. Log ứng dụng ghi lỗi lúc `10:14:08`, firewall ghi một lần drop lúc `10:14:11`, còn packet capture trên load balancer hiển thị SYN lúc `10:14:09`. Có thể kết luận firewall drop là nguyên nhân của HTTP 504 không? **Chưa thể.** Nếu các máy dùng múi giờ khác nhau, đồng hồ lệch vài giây hoặc log được xuất theo *thời gian tiếp nhận* thay vì *thời gian xảy ra sự kiện*, thứ tự nhìn trên màn hình có thể không phải thứ tự thực. Kể cả khi đã sắp đúng thời gian, hai sự kiện cùng lúc chỉ là **tương quan**, chưa tự chứng minh quan hệ nhân quả.

Bài thuộc chương **Bối cảnh sự cố** của module `NETWORK_TROUBLESHOOTING`. Để chẩn đoán mạng từ DNS, IP, routing đến TCP, TLS và HTTP, chúng ta cần hai nền tảng: **mốc đo bình thường (baseline)** trả lời “hệ thống thường hoạt động thế nào trong điều kiện tương đương?” và **trục thời gian đáng tin cậy** trả lời “sự kiện nào xảy ra trước, sau, trên chặng nào?”. Cả hai phải được thiết lập **trước khi** vội thay cấu hình vì một số đo bất thường.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

- Thiết kế baseline có **nguồn/đích, đường mạng, thời gian, điều kiện tải và kích thước mẫu** rõ ràng; tách mức bình thường của từng site, IP family, endpoint và khung giờ.
- Chọn những chỉ số đủ để phân biệt lỗi DNS, TCP handshake, TLS handshake, thời gian phản hồi HTTP và mất gói thay vì dựa vào một phép `ping`.
- Đọc và chuẩn hóa các mốc **UTC, offset, timezone, NTP/chrony/Windows Time**, phân biệt wall clock với monotonic clock.
- Kiểm tra tình trạng đồng bộ thời gian **chỉ đọc**, nhận diện giới hạn của `chronyc`, `timedatectl`, `w32tm` và thời gian trong packet capture.
- Hiệu chỉnh timeline nhiều máy bằng một **định nghĩa offset có dấu**, giữ lại sai số/độ không chắc chắn, không sắp sự kiện quá chính xác khi đồng hồ chưa đủ tin cậy.
- Đối chiếu log app, reverse proxy, firewall/NAT, routing, DNS và pcap bằng **request ID, 4-tuple và packet sequence**, viết kết luận có bằng chứng và giới hạn rõ ràng.

## 2. “Bình thường” phải được định nghĩa theo bối cảnh

Baseline không phải một con số cố định như “ping dưới 10 ms là tốt” hoặc “HTTP dưới 200 ms là bình thường”. Đó là **tập dữ liệu về hành vi kỳ vọng của một dịch vụ theo điều kiện đã xác định**. Với cùng một API, một client ở cùng datacenter có thể có RTT 1–3 ms, còn client đi qua VPN liên vùng có RTT 50–90 ms; cả hai có thể bình thường.

Một định nghĩa baseline hữu ích phải trả lời:

| Chiều bối cảnh | Cần ghi | Vì sao quan trọng? |
| --- | --- | --- |
| **Nguồn** | Host/pod, network namespace, subnet/VLAN, site, VPN/proxy, IPv4/IPv6 | Hai nguồn có thể đi route, firewall và DNS khác nhau |
| **Đích** | URL/hostname, IP thực, port, cluster/backend, SNI, health endpoint | Hostname có thể phân giải nhiều A/AAAA và load balancer chọn node khác |
| **Đường đi** | Default gateway, VRF/route table, NAT, firewall, LB, peering | RTT hoặc policy của các đường khác nhau không thể gom tùy tiện |
| **Khung thời gian** | Múi giờ, ngày thường/cuối tuần, giờ cao điểm, cửa sổ bảo trì | Traffic theo chu kỳ có thể làm baseline thay đổi |
| **Khối lượng** | Requests/giây, concurrency, payload size, kích thước mẫu | 10 request rảnh rỗi không đại diện 10.000 request giờ cao điểm |
| **Phương pháp đo** | Công cụ/phiên bản, probe/real request, timeout, interval, TLS verify, proxy | Đổi cách đo có thể làm thay chỉ số dù hệ thống không đổi |
| **Phiên bản triển khai** | App/LB/firewall policy, DNS records, cert, routing change | Một change hợp lệ có thể làm baseline cũ không còn phù hợp |

**Phạm vi là đơn vị so sánh.** Một baseline của “tất cả request từ mọi client” có thể che giấu sự cố chỉ ở IPv6, một AZ hoặc một VPN exit. Hãy phân nhóm trước khi tính percentile: `source_site × service × protocol/IP family × path/region × time_window`; không nhất thiết dùng mọi chiều nếu lưu lượng quá ít, nhưng phải biết nhóm nào đã gộp.

### 2.1. Baseline khác SLA, SLO và ngưỡng cảnh báo

- **Baseline**: dữ liệu đo thực tế trong điều kiện được xem là bình thường; có phân bố và độ biến thiên.
- **SLO**: mục tiêu chất lượng dịch vụ mà tổ chức cam kết hướng đến, ví dụ tỷ lệ thành công hay latency trong một kỳ.
- **SLA**: cam kết dịch vụ có điều khoản với khách hàng/đối tác, nếu có.
- **Ngưỡng cảnh báo**: quy tắc phát hiện bất thường, có thể dựa vào baseline, SLO, tốc độ thay đổi hoặc các sự kiện hệ thống.

Một p95 HTTP là 500 ms trong tuần qua **không có nghĩa 500 ms đạt SLO**; đó có thể là baseline của một hệ thống vốn đang chậm. Ngược lại, một mức p95 tăng từ 30 lên 60 ms có thể là bất thường quan trọng dù vẫn dưới SLO.

### 2.2. Khi chưa có lịch sử thì làm thế nào?

Không tự bịa “giá trị chuẩn”. Thu mẫu ngắn có kiểm soát, ghi rõ **baseline tạm thời**, rồi đối chiếu với nhóm nguồn/đường khỏe và khung thời gian tương đương. Nếu có dữ liệu giám sát nhiều ngày, ưu tiên **nhiều chu kỳ tải** (ví dụ cả giờ cao điểm và thấp điểm). Độ dài như 24 giờ hay 7 ngày là **gợi ý thiết kế**, không phải tiêu chuẩn áp cho mọi dịch vụ: phụ thuộc chu kỳ lưu lượng và khả năng lấy dữ liệu sạch.

## 3. Chọn chỉ số giúp phân lớp nguyên nhân

Muốn khoanh vùng thay vì sửa sai tầng, thu số liệu từ **các chặng liên tiếp**:

~~~mermaid
flowchart LR
    S["Nguồn thực<br/>app/pod/VM"] --> DNS["DNS<br/>A/AAAA, latency"]
    DNS --> IP["IP/Route/NAT<br/>source, next hop, loss"]
    IP --> TCP["TCP<br/>connect, retrans, RST"]
    TCP --> TLS["TLS<br/>handshake, verify"]
    TLS --> HTTP["HTTP<br/>TTFB, total, status"]
    HTTP --> BE["Backend<br/>queue, app/database"]
~~~

| Tầng | Baseline tối thiểu | Câu hỏi khi sai lệch |
| --- | --- | --- |
| **DNS** | Lookup success rate, thời gian tra cứu, A/AAAA trả về, TTL/caching context | Resolver timeout hay đổi IP/region? DNS thật của ứng dụng có giống phép thử? |
| **IP/route** | Source IP, route/next hop, NAT egress, interface counters, gateway/path | Đường có đổi, chặn ở ACL, L2/MTU hoặc đường về khác không? |
| **ICMP (phụ trợ)** | Echo loss %, RTT min/median/p95, số mẫu, interval | ICMP có bị lọc/rate-limit? Có tương quan với lỗi TCP thực? |
| **TCP** | Connect success/fail, thời gian handshake, SYN retransmit, RST, timeout | SYN mất chiều đi, SYN/ACK mất chiều về, listener hay firewall? |
| **TLS** | Handshake success, thời gian handshake, SNI, chứng thư/issuer/expiry, verify errors | Sai SAN/chain/clock hay chỉ một TLS termination node? |
| **HTTP/app** | Status code, 5xx rate, TTFB, total latency, request ID, upstream/backend time | TCP/TLS nhanh nhưng backend hàng đợi, proxy timeout hay payload lớn? |
| **Tải và thay đổi** | Request rate, concurrency, CPU, queue, deploy/change events | Sự cố chỉ xuất hiện khi tải cao hoặc sau một rollout? |

**Không lấy ping thay thế TCP/TLS/HTTP.** Ping đo ICMP Echo khứ hồi, có thể bị ưu tiên khác. **TCP established không có nghĩa HTTP thành công**; TLS handshake PASS không chứng minh database đáp ứng nhanh.

### 3.1. Phân biệt thời gian tích lũy và thời gian riêng của từng pha

Ví dụ nhiều biến thời gian của `curl -w` là **mốc tích lũy tính từ đầu request**, không phải độ dài của từng pha:

| Biến curl | Ý nghĩa khái quát |
| --- | --- |
| `time_namelookup` | Từ bắt đầu tới lúc tra cứu tên hoàn tất |
| `time_connect` | Từ bắt đầu tới lúc TCP connect hoàn tất |
| `time_appconnect` | Từ bắt đầu tới khi handshake TLS/SSL hoàn tất, nếu có |
| `time_pretransfer` | Từ bắt đầu tới thời điểm có thể bắt đầu transfer |
| `time_starttransfer` | Từ bắt đầu tới byte đầu tiên của response |
| `time_total` | Từ bắt đầu tới khi hoàn tất phép chuyển dữ liệu |

Nếu cần **ước lượng thời gian riêng từng pha** trong một kết nối trực tiếp, mới:

~~~text
DNS                 ≈ time_namelookup
TCP sau DNS         ≈ time_connect - time_namelookup
TLS sau TCP         ≈ time_appconnect - time_connect
Chờ byte đầu        ≈ time_starttransfer - time_pretransfer
Tổng hoàn tất       = time_total
~~~

Đây là cách phân rã **theo mốc curl**, không phải công thức phản ánh hoàn hảo mọi kết nối. Proxy, redirect, Happy Eyeballs, connection reuse, HTTP/2 multiplexing và app-side retries có thể làm các khoảng này không tương đương một phiên TCP/TLS mới. Luôn ghi cấu hình đo; nếu cần kiểm soát route tới IP cụ thể nhưng giữ hostname/SNI, dùng `curl --resolve` trên endpoint được phép đo.

## 4. Chọn thống kê và độ dài cửa sổ đo

### 4.1. Đừng chỉ báo mỗi giá trị trung bình

Ví dụ một nhóm có 10 request với latency (ms):

~~~text
31, 32, 33, 33, 34, 35, 36, 37, 38, 480
~~~

- **Trung bình:** `(31+32+33+33+34+35+36+37+38+480)/10 = 78.9 ms`.
- **Median/p50 gần đúng:** trung bình hai số giữa `(34+35)/2 = 34.5 ms`.
- **Max:** `480 ms`, biểu hiện đuôi latency khác hẳn phần lớn request.

Với chỉ **10 mẫu**, p99 ít ý nghĩa và phụ thuộc phương pháp nội suy; không báo một con số p99 như thể đã đo được “đuôi 1%” tin cậy. Ở quy mô lớn, có thể dùng p50, p95, p99 và tỷ lệ quá ngưỡng nhưng phải kèm **số mẫu** và cách tính tương thích giữa hệ thống.

**Tỷ lệ lỗi** trong một cửa sổ được tính:

\[
\mathrm{Error\ Rate} = \frac{N_{\mathrm{failed}}}{N_{\mathrm{total}}}\times100\%.
\]

Ví dụ 18 request lỗi trên 600 request là `3%`. Nhưng 1 request lỗi/4 request cũng là 25% mà **không đủ căn cứ** kết luận dịch vụ hỏng ở tỷ lệ 25% lâu dài. Bổ sung số lượng và khoảng tin cậy khi phân tích thống kê chính thức.

### 4.2. Đừng gộp các kiểu request khác bản chất

| Chỉ số | Nên phân nhóm theo | Tránh so sánh sai |
| --- | --- | --- |
| HTTP p95/p99 | Endpoint/operation, kích thước payload, site/region, code/loại client | `GET /health` rất nhanh với `POST /report` tải dữ liệu lớn |
| TCP connect | IP đích/port, source site, IPv4/IPv6, proxy/direct | Client qua VPN với client trong cùng LAN |
| DNS | Resolver path, A vs AAAA, cache-hit/cache-miss | Thời gian tra cache với lookup tới authoritative |
| ICMP RTT/loss | Source/destination pair, payload/interval, thời gian | Trộn router rate-limit ICMP với dữ liệu TCP |
| TLS | SNI, TLS termination point, client/library, resumption/new connection | Handshake đầy đủ với resumed session |
| Log events | Loại event, điểm ghi, event time vs ingestion time | Sắp thứ tự log app và firewall chỉ theo string thời gian |

### 4.3. Kế hoạch lấy mẫu baseline

Một kế hoạch thực tế có thể là:

1. **Chọn flow chuẩn** tương ứng lỗi: client/pod A gọi `https://api.internal.example.test/health` qua VPN exit X, TCP/443, IPv4, có/không proxy như ứng dụng.
2. **Ghi cấu hình đo**: URL, timeout, interval, số lần, TLS verify bật, IP được chọn, request ID nếu có; chỉ gửi mức lưu lượng cho phép.
3. **Thu các cửa sổ** bình thường trong ngày và khi tải tăng; so giờ tương đương qua nhiều chu kỳ khi đủ dữ liệu.
4. **Báo phân phối** số lượng request, success/error, p50/p95/p99 phù hợp, outlier, request rate/concurrency.
5. **Lưu các biến làm thay đổi đường**: DNS record, deploy, ingress/policy, cert, VPN/route, phiên bản client.
6. **Đánh dấu dữ liệu bất thường** (bảo trì, incident trước đó) thay vì lặng lẽ xóa; nếu loại khỏi baseline phải ghi tiêu chí loại.

**Mốc baseline phải có ngày bắt đầu, ngày kết thúc, dữ liệu gốc hoặc nơi truy vết**, không chỉ một bảng giá trị trong runbook. Không thể có so sánh chính xác nếu không biết số liệu được đo trước hay sau khi bật proxy, di chuyển region hoặc đổi công cụ.

## 5. Bộ phép đo ít xâm lấn trên Linux

Các lệnh ví dụ dưới đây chỉ đọc hoặc tạo **lưu lượng thăm dò nhỏ**, dùng trên máy/lab được phép. Tên miền `.test`, dải IP tài liệu hay IP nội bộ chỉ minh họa; thay bằng đích thực do bạn được quyền kiểm tra.

### 5.1. Định danh nguồn, DNS, route và thời gian tại nguồn

~~~bash
# Thời gian UTC có offset rõ ràng và thời gian theo timezone hệ thống
date -u '+%Y-%m-%dT%H:%M:%S%z'
date '+%Y-%m-%dT%H:%M:%S%z %Z'

# IP, route, neighbor và chặng tới đích
ip -br address
ip route get 10.60.20.15
ip neigh show

# Phân giải hostname theo resolver hệ thống (nếu có)
getent ahosts api.internal.example.test

# Trạng thái DNS với dig nếu đã cài; không coi một query = resolver của mọi app
dig +time=2 +tries=1 api.internal.example.test A
dig +time=2 +tries=1 api.internal.example.test AAAA
~~~

`getent` phản ánh cơ chế resolver của hệ thống Linux ở nơi chạy lệnh, nhưng ứng dụng có thể dùng DNS library/cache riêng. `dig` có thể truy vấn theo hành vi của chương trình dig và cấu hình resolver; kết quả cũng không nhất thiết giống cache của JVM/browser. Nếu hostname trả nhiều IP, phải ghi **IP thực sự được request chọn**, không chỉ record đầu tiên.

### 5.2. Đo từng mốc của một request HTTPS

~~~bash
# Không dùng -k/--insecure: chứng thư phải được xác minh
curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 15 \
  --write-out 'remote=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} pre=%{time_pretransfer} first=%{time_starttransfer} total=%{time_total} http=%{http_code}\n' \
  https://api.internal.example.test/health

# Phép thử có SNI/hostname giữ nguyên nhưng ép đúng IP node đang điều tra
curl --silent --show-error --output /dev/null \
  --resolve api.internal.example.test:443:10.60.20.15 \
  --write-out 'remote=%{remote_ip} total=%{time_total} http=%{http_code}\n' \
  https://api.internal.example.test/health
~~~

Để có thời điểm của lần thử, ghi `date` **trước và sau** curl. Thời gian trong `-w` là duration nội bộ phép thử; không được gán toàn bộ duration vào thời điểm cuối và gọi đó là thời gian bắt đầu TCP. Khi cần so ứng dụng thật, dùng request ID/tracing của ứng dụng; curl chỉ là một **probe độc lập**.

Ví dụ một vòng thử nhỏ, có hạn chế tải và dễ dừng:

~~~bash
# 5 yêu cầu, mỗi lần nghỉ khoảng 2 giây; Ctrl+C nếu cần
for n in 1 2 3 4 5; do
  date -u '+start_utc=%Y-%m-%dT%H:%M:%S%z'
  curl -sS --output /dev/null --connect-timeout 3 --max-time 15 \
    --write-out 'remote=%{remote_ip} total=%{time_total} code=%{http_code}\n' \
    https://api.internal.example.test/health
  echo "curl_exit=$?"
  sleep 2
done
~~~

**Phép thử này chưa phải baseline sản xuất.** 5 mẫu chỉ giúp xác minh công cụ và đường mạng. Muốn có baseline thống kê, ưu tiên telemetry đã thu thập hoặc lấy đủ mẫu đại diện; cần giới hạn tải, định danh flow và lưu result theo time window.

### 5.3. Khi cần bằng chứng TCP và gói tin

~~~bash
# Xem socket TCP cùng retransmission/RTT trong lúc đo
ss -tinp

# Thống kê lỗi link: drops/errors theo interface thật
ip -s link show dev eth0

# Giới hạn capture 100 gói, chỉ TCP/443 tới IP cụ thể
# Chọn interface thực và thu trong phạm vi được cấp quyền
sudo tcpdump -i eth0 -nn -tttt -c 100 \
  'host 10.60.20.15 and tcp port 443'
~~~

`tcpdump -tttt` hiển thị timestamp dạng ngày giờ **theo cách công cụ/hệ thống cấu hình**, thường không kèm timezone offset trong từng dòng. Ghi riêng timezone và kiểu nguồn timestamp của capture, hoặc lưu PCAP kèm metadata và chuẩn hóa khi phân tích. Timestamp packet capture thường dựa trên clock ở nơi capture, không phải “thời gian gói thực đến đích” và có sai số do NIC/timestamping, buffering, offload hoặc đặt điểm bắt.

Nếu chưa thấy SYN tại capture, kiểm tra đúng interface/namespace và có proxy/NAT hay không trước khi kết luận không có traffic. Các phép đo chỉ đọc như `ss`, `ip`, `tcpdump` vẫn cần phân quyền và có thể hiển thị IP/port nhạy cảm; lọc đúng phạm vi và bảo vệ log.

## 6. Đồng bộ thời gian: không chỉ “cùng múi giờ”

**Múi giờ** quyết định cách trình bày thời điểm; **đồng bộ đồng hồ** quyết định hai hệ thống có cùng nhận thức về *thời điểm thực* hay không. Hai máy đều hiển thị `+07:00` vẫn có thể lệch nhau 3 giây. Hai máy một dùng UTC và một dùng `+07:00` có thể hoàn toàn đồng bộ nếu chuyển đổi đúng.

### 6.1. Wall clock và monotonic clock

| Đồng hồ | Mục đích | Nguy cơ khi phân tích |
| --- | --- | --- |
| **Wall clock** (ngày/giờ hệ thống) | Gắn event với mốc UTC, hiển thị log giữa nhiều máy | Có thể bị step/slew khi NTP hiệu chỉnh, chỉnh thủ công, lệch timezone |
| **Monotonic clock** | Đo duration trong **cùng hệ thống/process** mà không phụ thuộc chỉnh giờ lịch | Không có gốc UTC dùng chung giữa host; không được so raw monotonic timestamp giữa máy |
| **Thời gian event** | Lúc sự kiện xảy ra hoặc được quan sát tại nguồn | Cần biết nguồn ghi event bằng clock nào và tại bước nào |
| **Thời gian ingestion** | Lúc collector/queue/index nhận bản ghi | Có thể chậm hơn event vài giây/phút, phụ thuộc buffering và backlog |
| **Thời gian packet capture** | Lúc thiết bị/host capture timestamp gói | Phụ thuộc clock nguồn capture và điểm đo; có thể khác event app |

Nhiều thư viện dùng **monotonic clock** để đo elapsed time/retry timeout và **wall clock** để ghi thời điểm log. Đây là thiết kế tốt: điều chỉnh NTP sẽ không làm trôi duration đo bằng monotonic theo cách wall clock có thể gây ra. **Đừng lấy timestamp `monotonic_ns` của process A trừ trực tiếp của process B** để tính độ trễ giữa máy.

### 6.2. Dùng UTC ISO 8601 có offset và độ chính xác rõ

Trong báo cáo, ưu tiên một chuẩn như:

~~~text
2026-12-08T03:14:08.250Z
2026-12-08T10:14:08.250+07:00  (cùng một thời điểm)
~~~

Hai dòng trên là **cùng một thời điểm** khi đổi `+07:00` về UTC bằng cách trừ 7 giờ. Nếu log chỉ ghi `10:14:08` không có ngày, timezone hoặc timezone chuyển đổi (DST), chưa đủ dữ kiện so với log hệ thống khác. Có hệ thống ghi microsecond/nanosecond nhưng **độ chính xác hiển thị không tương đương độ chính xác đồng hồ thực tế**.

Nên giữ các trường tách biệt:

- `event_time_utc` (nếu nguồn cung cấp), `raw_timestamp` nguyên gốc.
- `timezone/offset` đã dùng để parse.
- `observed_clock_offset` và `uncertainty` theo phương pháp đo.
- `ingest_time_utc` nếu pipeline ghi.
- `source_host`, `clock_source` và `measurement_method`.

### 6.3. NTP, chrony, Windows Time và PTP

**NTP** giúp host tham chiếu nguồn thời gian qua mạng; `chronyd`, `systemd-timesyncd`, Windows Time Service là những cách triển khai đồng bộ có cơ chế và mức chính xác khác nhau. **PTP** thường được dùng khi cần mức đồng bộ cao hơn và có hạ tầng hỗ trợ timestamping. Không có một lựa chọn bắt buộc cho mọi bài chẩn đoán; hãy kiểm tra **nguồn thời gian thực đang dùng**, chất lượng đồng bộ, drift/offset và chính sách tổ chức.

NTP có thể đo sai tạm thời do độ trễ bất đối xứng, mất gói, đồng hồ bị step, VM host time drift hoặc source upstream không ổn định. `synchronized=yes` là một tín hiệu tốt nhưng không phải lời hứa “mọi timestamp có sai số dưới 1 ms”.

## 7. Kiểm tra đồng bộ thời gian trên Linux (chỉ đọc)

Không sửa ngày/giờ, `chronyc makestep` hoặc restart dịch vụ trong lúc đang thu bằng chứng trừ khi được phê duyệt; thay đồng hồ có thể làm log cũ/mới khó ghép hơn.

~~~bash
# Ngày giờ, timezone, tình trạng NTP theo hệ thống
date -u '+%Y-%m-%dT%H:%M:%S.%NZ'
date '+%Y-%m-%dT%H:%M:%S%z %Z'
timedatectl status

# Nếu host sử dụng chrony
chronyc tracking
chronyc sources -v

# Nếu host sử dụng systemd-timesyncd; có thể không hỗ trợ ở bản cài này
timedatectl timesync-status
~~~

Trong output `timedatectl`, tìm `NTP service` hoặc `System clock synchronized` nếu bản phân phối hỗ trợ. Dịch vụ NTP chạy không có nghĩa nó đang nhận mẫu đủ tin cậy. `chronyc tracking` thường có các trường như:

| Trường chrony | Cách đọc thực tế |
| --- | --- |
| `Reference ID / Reference time` | Source/time mà chronyd đang tham chiếu; cần xem có cập nhật gần không |
| `System time` | Ước lượng mức đồng hồ hệ thống khác đồng hồ NTP theo quy ước hiển thị của chrony |
| `Last offset` | Ước lượng offset của lần cập nhật gần; **không mặc định** đây là sai số tuyệt đối của mọi log |
| `RMS offset` | Ước lượng mức biến thiên offset của các mẫu theo cách công cụ tính |
| `Frequency / Residual freq` | Điều chỉnh/ước lượng tốc độ clock drift, không trực tiếp là độ lệch thời điểm |
| `Root delay / Root dispersion` | Thông tin về đường tới nguồn tham chiếu và độ bất định tích lũy |
| `Leap status` | Tín hiệu về tình trạng leap/synchronization theo chronyd |

**Quy ước dấu phải lấy từ tài liệu/cách hiển thị của công cụ**, không sao chép dấu từ ví dụ bừa bãi. `chronyc tracking` dùng wording như “system clock is X seconds fast/slow of NTP time”; để áp dụng công thức hiệu chỉnh ở phần sau, hãy chuyển thành định nghĩa thống nhất `Δ = clock − reference`.

Nếu `chronyc` báo `506 Cannot talk to daemon`, có thể host không dùng chronyd hoặc tiến trình chưa chạy; điều đó **không tự chứng minh thời gian sai**. Trong Kubernetes thông thường, container dùng wall clock kernel từ node, nhưng log có thể được định dạng theo timezone/process và nhận ở collector muộn hơn; phải kiểm tra **node và môi trường runtime thật**.

### Khi host là VM/container/cloud node

- **VM:** đồng bộ thời gian có thể do agent hypervisor, NTP guest hoặc cơ chế cloud; nếu có nhiều cơ chế chỉnh clock, cần nắm chính sách để không gán nhầm step/drift.
- **Container:** các container Linux thông thường chia sẻ kernel wall clock của node; nhưng timezone file/môi trường và hành vi log/process khác nhau. Không coi `date` trong một pod là chứng cứ tất cả node Kubernetes đồng bộ.
- **Appliance/LB/firewall:** có thể có NTP riêng và log buffer; kiểm tra health đồng hồ trên **chính thiết bị** qua giao diện chỉ đọc được cung cấp.
- **Capture TAP/sensor:** timestamp có thể lấy từ clock sensor/hardware khác với clock của router, kể cả khi đặt trên cùng tuyến.

## 8. Kiểm tra đồng bộ trên Windows (chỉ đọc)

Chạy trong PowerShell trên **host Windows chứa ứng dụng hoặc thu log**:

~~~powershell
# Wall clock địa phương và UTC theo định dạng có timezone offset
(Get-Date).ToString('o')
(Get-Date).ToUniversalTime().ToString('o')

# Trạng thái nguồn thời gian Windows Time
w32tm /query /status
w32tm /query /source
w32tm /query /peers

# Nếu được phép đo với time server của tổ chức (tên ví dụ)
w32tm /stripchart /computer:time.internal.example.test /samples:5 /dataonly
~~~

`w32tm /stripchart` thực hiện mẫu đo mạng đến server được chỉ định, **không đặt lại đồng hồ**. Mốc đo/offset phản ánh đường mạng và server mà lệnh dùng; không đủ để chứng minh độ chính xác đến từng mili giây giữa mọi thành viên cluster. Máy Windows trong domain có thể dùng chuỗi hierarchy thời gian khác máy độc lập.

**Không chạy** `w32tm /resync`, thay service time source hay sửa registry NTP trong pha thu chứng cứ nếu không được giao thay đổi: đây là **thao tác thay trạng thái**. Khi thấy offset lớn, ghi nguyên trạng, chụp log liên quan rồi mở nhánh xử lý time sync theo quy trình phê duyệt.

## 9. Chuẩn hóa timeline giữa các nguồn bằng chứng

Giả sử cần ghép log từ **ứng dụng (APP)**, **gateway packet capture (GW)** và **reverse proxy (PROXY)**. Các hệ thống đã dùng UTC trong dữ liệu minh họa nhưng vẫn có **clock offset**. Định nghĩa:

\[
\Delta_i = C_i - T
\]

Trong đó `C_i` là thời gian wall clock mà nguồn `i` ghi và `T` là mốc tham chiếu (ước lượng UTC đúng). Do đó:

\[
T_{\mathrm{estimated}} = C_i - \Delta_i
\]

- **`Δ > 0` (clock chạy nhanh):** timestamp raw **lớn hơn** giờ tham chiếu, phải **trừ offset** khi hiệu chỉnh.
- **`Δ < 0` (clock chạy chậm):** timestamp raw **nhỏ hơn** giờ tham chiếu, phải **cộng lại độ lệch** khi hiệu chỉnh.
- Offset là **ước lượng có độ không chắc chắn**, không phải hằng số đúng cho cả ngày; nếu clock drift/step cần đo gần đúng cửa sổ sự kiện.

### 9.1. Ví dụ tương quan APP – GW – PROXY

Giả sử ba offset được đo đủ gần thời điểm sự cố:

| Nguồn | Offset theo định nghĩa `C−T` | Độ không chắc chắn giả định |
| --- | ---: | ---: |
| APP | **−800 ms** (đồng hồ chậm) | ±20 ms |
| GW | **+250 ms** (đồng hồ nhanh) | ±10 ms |
| PROXY | **+1.300 ms** (đồng hồ nhanh) | ±30 ms |

Các giá trị bên dưới là **số liệu mô phỏng** để luyện kỹ năng, **không được suy từ một cấu hình NTP cụ thể**:

| Log/event | Timestamp raw (UTC theo nguồn) | Hiệu chỉnh | Thời gian ước lượng UTC |
| --- | --- | --- | --- |
| APP: bắt đầu request `r-701` | `12:00:09.200` | `+0.800 s` | **12:00:10.000** |
| GW: thấy SYN tới proxy | `12:00:10.270` | `−0.250 s` | **12:00:10.020** |
| PROXY: thấy SYN ingress | `12:00:11.330` | `−1.300 s` | **12:00:10.030** |
| PROXY: phát HTTP 504 sau upstream timeout | `12:00:13.400` | `−1.300 s` | **12:00:12.100** |
| APP: nhận HTTP 504 | `12:00:11.340` | `+0.800 s` | **12:00:12.140** |

Nếu chỉ sắp log raw, bạn có thể tưởng APP nhận 504 **trước** khi PROXY tạo 504 vì `11.340 < 13.400`. Sau hiệu chỉnh theo nguồn, thứ tự dự kiến hợp lý hơn: proxy phát lỗi lúc `12:00:12.100`, client nhận lúc `12:00:12.140`.

**Kết luận đúng từ bộ dữ liệu này:** có thể ghép request bắt đầu, SYN và HTTP 504 trong một timeline **phù hợp về thời gian**. **Chưa thể kết luận** nguyên nhân là route, firewall hay backend chỉ từ bảng trên; cần upstream log, packet flow, mã kết quả và request ID.

### 9.2. Đừng biến ước lượng thành sự thật chính xác tuyệt đối

Nếu APP có độ không chắc chắn ±20 ms, event hiệu chỉnh `12:00:10.000` nên hiểu như khoảng gần đúng từ `12:00:09.980` đến `12:00:10.020` theo mô hình sai số đã giả định. Một event ở GW `12:00:10.020 ±10 ms` có vùng giao nhau với khoảng APP; không thể từ hai timestamp này **chứng minh tuyệt đối** cái nào xảy ra trước nếu không có bằng chứng thứ tự gói/ID khác.

Nếu lệch clock là **1,3 giây** còn sự cố kéo dài **50 ms**, bỏ qua offset có thể đảo hoàn toàn thứ tự sự kiện. Ngược lại, nếu cả hai nguồn được đồng bộ cẩn thận nhưng một log có **độ trễ ghi do queue 200 ms**, đồng hồ chuẩn cũng không đủ: phải biết timestamp lấy **khi event xảy ra** hay **khi batch log flush**.

### 9.3. Khi không thể hiệu chỉnh đủ tin cậy

Không gán `Δ=0` cho máy không có dữ kiện. Thay vào đó:

1. Giữ **raw timestamp** và timezone ban đầu.
2. Ghi nguồn không có time sync evidence, ước lượng bound thận trọng nếu có, hoặc ghi “unknown”.
3. Dùng **thứ tự causal nội tại** như cùng TCP 4-tuple, sequence/ACK, request/trace ID, kết nối HTTP và log tại **cùng host**.
4. So các cửa sổ thời gian **rộng hơn** thay vì kết luận đến từng mili giây.
5. Ghi “có tương quan trong cửa sổ X; chưa xác minh thứ tự giữa hai nguồn” khi phù hợp.

## 10. Liên kết event đúng dòng giao dịch, không chỉ đúng giây

Kể cả khi đồng hồ hoàn toàn chính xác, một proxy có thể xử lý hàng nghìn request/giây. **Hai log cùng timestamp không đảm bảo cùng flow.**

~~~mermaid
flowchart LR
    C["App request ID r-701<br/>source IP:ephemeral port"] --> F["Firewall/NAT<br/>4-tuple trước/sau NAT"]
    F --> P["Ingress/Proxy<br/>request ID, connection ID"]
    P --> B["Backend<br/>trace/span ID"]
    C -. "Đối chiếu event UTC + uncertainty" .-> P
    F -. "TCP seq/ACK, timestamp" .-> B
~~~

Các khóa ghép theo độ mạnh thực tế:

| Nguồn | Khóa liên kết | Cảnh báo |
| --- | --- | --- |
| App/HTTP | Request ID, trace ID/span ID, URL/operation, remote peer | Một request có thể retry, tạo nhiều TCP connection |
| TCP/pcap | IP nguồn:port ↔ IP đích:port, protocol, TCP sequence/ACK, TCP timestamps nếu có | NAT/LB làm đổi tuple; port tái sử dụng ở thời điểm khác |
| Firewall/NAT | Session/connection ID, original/reply tuple, NAT mapping, rule ID | Log phiên **đóng** có thể ghi tại thời điểm đóng nhưng tóm tắt packet trước đó |
| DNS | Query ID, qname/qtype, resolver, TTL, answer, client | Cache DNS có thể làm request không có query tương ứng tại thời điểm gọi |
| Routing | Prefix, VRF, next hop, neighbor, event add/delete/replace | Một route change trên RIB chưa chắc làm thay FIB |
| TLS | SNI, cert fingerprint, handshake outcome, connection ID/endpoint | TLS 1.3 mã hóa nhiều thông tin handshake; capture không tự đủ để xác minh chain |
| HTTP proxy/LB | Upstream address, request ID, upstream_time, status, retry count | Có thể nhiều upstream attempt cho một request, cần ghép từng attempt |
| Logs tập trung | Source host + event timestamp + ingestion timestamp | Index time không tự thay thế thời gian event |

**Ghép theo luồng rồi mới đối chiếu thời gian.** Ví dụ một dòng firewall `DROP tcp src 10.50.1.22:52346 dst 10.60.20.15:443` có liên quan mạnh hơn dòng `DROP tcp dst 10.60.20.15:443` thiếu source port nếu có 2.000 kết nối đồng thời. Khi NAT làm đổi source IP:port, cần mapping đúng khoảng thời gian; không được ghép tuple trước NAT với sau NAT như thể chúng giống nhau.

### Đừng quên đồng hồ của chuỗi giám sát

Metric từ Prometheus/collector có timestamp của **mẫu thu** hoặc event exporter, có thể khác thời điểm packet thực. Alert được bắn muộn vì evaluation interval không đồng nghĩa sự cố bắt đầu đúng lúc alert. Logs shipper có thể buffer vài phút; tracing có thể lưu thời gian start/end theo đồng hồ mỗi process và bị ảnh hưởng khi các node lệch clock. Ghi rõ nguồn thời gian và **sampling interval**, không kéo mọi điểm dữ liệu về một mốc đồng nhất giả tạo.

## 11. Ví dụ điều tra: baseline giúp tránh quy sai lỗi mạng

Một API có telemetry theo nhóm **app client tại site A → VIP cụ thể qua VPN X**, cùng phiên bản và cùng loại request. Bảng sau **hoàn toàn mô phỏng**:

| Chỉ số | Baseline cùng khung giờ (p95) | Cửa sổ sự cố (p95) | Ghi chú |
| --- | ---: | ---: | --- |
| DNS lookup | 18 ms | 20 ms | Không thay đổi đáng kể trong mẫu |
| TCP connect phase | 35 ms | 40 ms | Tương tự baseline; chưa thấy vấn đề bắt tay rõ |
| TLS phase | 70 ms | 75 ms | Số đo đã trừ mốc TCP theo phép thử quy định |
| HTTP chờ byte đầu | 150 ms | 3.500 ms | Tăng mạnh |
| HTTP 5xx rate | 0,1% | 8,0% | Bất thường rõ |
| Request rate | 120 req/s | 130 req/s | Tải gần tương đương nhưng vẫn cần kiểm tra concurrency |

Diễn giải:

1. Các mốc **DNS/TCP/TLS chưa có dấu hiệu tăng lớn**, nên không nên đổi DNS record, firewall hay cert chỉ vì HTTP chậm.
2. **TTFB/HTTP lỗi tăng mạnh** → ưu tiên điều tra proxy/backend queue, upstream timeout, retries, DB và resource counters; vẫn cần xem packet loss/data retransmission có xảy ra **sau TCP handshake** không.
3. Nếu proxy 504 lúc `12:00:12.100Z` nhưng backend log một query chậm lúc `12:00:13.000Z`, cần **đồng bộ clock** rồi mới sắp thứ tự. Một log backend có timestamp muộn vì ingestion hoặc clock offset có thể thực sự xảy ra sớm hơn.
4. Nếu cùng thời điểm một site B khỏe, so source/route/proxy và backend selection của A vs B. Không kết luận mọi site cùng lỗi từ một nhóm.

**Nhớ:** p95 pha HTTP được tính trên một tập request và thời gian tương ứng; nếu các percentile từng pha lấy từ **những request khác nhau**, không được cộng chúng để suy ra p95 tổng request. Percentile **không có tính cộng** theo cách đó.

## 12. Thực hành: dựng baseline và hiệu chỉnh ba nguồn log

### Phần A — baseline ngắn từ dữ liệu mô phỏng

Giả sử có 10 giá trị tổng thời gian HTTP (ms) trong cửa sổ được coi là bình thường:

~~~text
90, 95, 96, 97, 98, 99, 102, 104, 110, 390
~~~

Trong cửa sổ xảy ra sự cố:

~~~text
95, 96, 98, 100, 110, 280, 310, 330, 2_800, 3_600
~~~

Hãy trả lời:

1. Median của baseline và cửa sổ sự cố là bao nhiêu? Có nên coi một lần 390 ms là baseline “luôn 390 ms” không?
2. Có thể báo p99 cho hai nhóm 10 mẫu như một ngưỡng đáng tin cậy không?
3. Nếu `GET /health` và `POST /report` nằm lẫn trong hai danh sách, kết luận “mạng chậm” có đáng tin không?

**Đáp án gợi ý:**

- Baseline median = `(98+99)/2 = 98,5 ms`; incident median = `(110+280)/2 = 195 ms`. Phân bố có vẻ dịch chuyển; cần thêm số mẫu/nhóm cùng loại để xác minh.
- 390 ms là một outlier trong danh sách baseline; cần ghi max/tail và bối cảnh, không chọn nó làm “giá trị bình thường duy nhất”.
- Với 10 mẫu, p99 không đủ ổn định; tách operation/payload/site trước khi tính và xác nhận trên tập dữ liệu đại diện.

### Phần B — sửa thứ tự log bằng clock offset

Giả sử:

~~~text
APP clock chậm 0,800s (Delta_APP = -0.800s), uncertainty ±20ms
GW clock nhanh 0,250s (Delta_GW = +0.250s), uncertainty ±10ms
PROXY clock nhanh 1,300s (Delta_PROXY = +1.300s), uncertainty ±30ms

APP    12:00:09.200  request r-701 started
GW     12:00:10.270  SYN seen
PROXY  12:00:11.330  SYN seen
APP    12:00:11.340  HTTP 504 observed
PROXY  12:00:13.400  HTTP 504 emitted
~~~

Hỏi:

1. Sắp lại thứ tự theo thời gian đã hiệu chỉnh.
2. Vì sao `APP 12:00:11.340` raw không có nghĩa client nhận HTTP 504 trước proxy gửi?
3. Có thể kết luận SYN đã di chuyển từ APP → GW → PROXY chỉ từ ba timestamp nếu chưa ghép 4-tuple không?
4. Nếu gateway timestamp uncertainty là ±400 ms thay vì ±10 ms, có thể khẳng định chính xác GW thấy SYN trước PROXY không?

**Đáp án gợi ý:**

- APP bắt đầu `12:00:10.000Z` → GW thấy SYN `12:00:10.020Z` → PROXY thấy SYN `12:00:10.030Z` → PROXY gửi 504 `12:00:12.100Z` → APP nhận 504 `12:00:12.140Z`.
- APP chậm 0,8 giây; PROXY nhanh 1,3 giây. Mốc raw chưa cùng trục tham chiếu.
- Muốn kết luận là **cùng SYN**, cần 4-tuple/sequence/packet hoặc NAT mapping và request ID. Đồng thời thời gian 20–30 ms với uncertainty có thể chồng lấn, nên thứ tự chi tiết còn cần dữ kiện luồng.
- Với uncertainty ±400 ms ở GW, **không** chứng minh thứ tự GW/PROXY ở mức 10 ms chỉ nhờ timestamp; cần capture/link causal evidence và nguồn thời gian đáng tin cậy.

### Phần C — dựng biên bản incident

Viết 5–8 câu gồm: *quan sát*, *mức bình thường*, *thay đổi trong incident*, *độ tin cậy clock*, *giả thuyết cạnh tranh*, *phép thử tiếp*. Một câu kết luận hợp lý:

> **Quan sát:** Tại site A, nhóm request cùng endpoint có median tăng từ 98,5 ms lên 195 ms trong hai cửa sổ 10 mẫu. Ba nguồn log đã được hiệu chỉnh theo offset giả định; HTTP 504 được proxy ghi nhận trước khi client nhận. **Giới hạn:** số mẫu ít, uncertainty của clock cho các sự kiện gần nhau còn chồng lấn, chưa ghép đủ 4-tuple/trace ID. **Hướng điều tra:** đối chiếu request ID với upstream log, TCP retransmission và queue/backend timing trước khi thay đổi network policy.

## 13. Những lỗi phân tích thường gặp

| Sai lầm | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| “RTT 30 ms cao hơn 10 ms thì mạng hỏng” | Không có baseline cùng nguồn/đích/path và chu kỳ tải | So phân bố của cùng flow/site/time window |
| “Năm request thành công là baseline” | Mẫu quá ít, bỏ sót tail và burst | Báo `n=5`, xem là smoke test; lấy dữ liệu đủ đại diện |
| “Tất cả máy ghi `+07:00` nên đã đồng bộ” | Timezone không phản ánh clock offset | Kiểm tra NTP/chrony/Windows Time và sai số |
| “Chỉ cần convert UTC là sắp được thứ tự” | Clock drift và event-vs-ingest delay có thể vẫn đảo thứ tự | Ghi offset/uncertainty, event-time semantics và causal keys |
| “chronyc báo synchronized nghĩa là lệch 0 ms” | NTP đo/điều chỉnh có uncertainty, nguồn/lần lấy mẫu khác nhau | Đọc tracking/source health và bound sai số gần thời điểm lỗi |
| “Log timestamp có 6 chữ số thập phân là chính xác microsecond” | Resolution hiển thị không đảm bảo độ chính xác hệ thống | Đo/ghi uncertainty và nguồn timestamp |
| “p95 DNS + p95 TCP + p95 TLS = p95 total” | Percentile khác request và không cộng như mean | Tính total trên từng request, percentile trên cùng tập |
| “Hai sự kiện cùng phút tức là một gây ra cái kia” | Thiếu flow correlation, clock sync, evidence ở ranh giới | Ghép request ID, 4-tuple/NAT, packet sequence và log các chặng |
| “Log firewall lúc đóng phiên là lúc packet đầu tiên bị drop” | Một số log là summary/close event | Đọc event type/time fields, rule/counter và pcap |
| “Không thấy SYN trong capture nên SYN không được gửi” | Có thể sai NIC, namespace, filter, offload, time window | Kiểm tra điểm bắt/route/proxy và bắt đồng thời |
| “Có HTTP 200 nên mọi tầng mạng đều tốt” | Chỉ một request, có thể qua IP/proxy khác | Ghi remote IP, SNI, source, route và mở rộng test có kiểm soát |
| “Chỉnh giờ khi đang điều tra để dễ ghép log” | Làm đổi dữ kiện thời gian và có thể ảnh hưởng ứng dụng | Thu hiện trạng trước; điều chỉnh theo change process và xác nhận lại |

## 14. Checklist và mẫu thu thập bằng chứng

### Checklist trước khi kết luận

1. **Scope:** xác định chính xác source host/pod/namespace, hostname, IP đích thực, port, IPv4/IPv6, proxy/VPN, site và nhóm request.
2. **Baseline:** có cửa sổ tham chiếu tương đương, `n`, request rate, p50/p95/p99 khi đủ mẫu, error rate, RTT/loss và tình trạng DNS/TCP/TLS.
3. **Thời gian:** ghi UTC ISO 8601 có offset; nguồn time sync và trạng thái trên tất cả host/thiết bị liên quan.
4. **Ý nghĩa timestamp:** event time hay log ingestion time? Packet capture timestamp ở thiết bị nào? Request duration dùng monotonic hay wall clock?
5. **Độ không chắc chắn:** có offset/uncertainty cho từng nguồn; sự kiện sát nhau có thể chồng lấn trong khoảng sai số?
6. **Định danh luồng:** request ID/trace ID, TCP 4-tuple, NAT translation, SNI, DNS answer, backend node.
7. **Tầng lỗi:** DNS/route/TCP/TLS/HTTP; đã chứng minh gói đi qua chặng cuối nào và thất bại bắt đầu từ đâu?
8. **So sánh sau xử lý:** kiểm tra lại cùng phương pháp và bối cảnh, không đổi điều kiện thử mà quên ghi.

### Mẫu incident timeline có thể dùng lại

~~~text
Incident ID / chủ sở hữu / mốc mở-đóng (UTC):
Triệu chứng, phạm vi client/site/VPN/protocol:
Endpoint: hostname/URL, IP remote, port, SNI, backend/region:
Baseline period (UTC), phương pháp đo, số mẫu, loại workload:
Baseline DNS / TCP / TLS / HTTP / loss / route / error rate:
Incident measurement period (UTC), n, p50/p95/p99, error rate:
Source host/node, timezone, NTP source/status, offset và uncertainty:
Ứng dụng: raw event time, event vs ingestion, request ID:
Proxy/LB: raw time, UTC-normalized, upstream IP, status, retry:
Firewall/NAT: session ID, original/reply tuple, rule, event time:
Router: prefix, next hop, VRF, route/BFD event, source clock:
Packet capture: interface, host clock, raw timestamp, 4-tuple, TCP seq:
Timeline normalized, thứ tự chắc chắn và thứ tự còn bất định:
Chặng cuối có bằng chứng thành công; chặng đầu bị lỗi:
Giả thuyết và dấu hiệu bác bỏ/ủng hộ từng giả thuyết:
Thay đổi được phê duyệt, cách xác minh sau xử lý, rollback:
Điểm thiếu dữ liệu, người phụ trách, kết luận với mức chắc chắn:
~~~

### Mẫu báo cáo kết luận minh bạch

> **Baseline:** Trong 7 ngày được xem là bình thường, cùng endpoint/site/time-of-day và kiểu request, p95 HTTP total là 180 ms, tỷ lệ HTTP 5xx là 0,1%; cần lưu `n` và nguồn dashboard gốc.
>
> **Sự cố:** Từ `2026-12-08T03:12:00Z` đến `03:17:00Z`, p95 tăng lên 3,5 giây và 5xx tăng lên 8%. DNS/TCP/TLS phase không tăng tương ứng trong số liệu cùng nhóm; route và TLS không bị loại trừ tuyệt đối nhưng chưa có bằng chứng là nguyên nhân chính.
>
> **Tương quan thời gian:** APP, GW và PROXY có clock offset khác nhau. Timeline đã chuẩn hóa theo offset/uncertainty gần cửa sổ sự cố, cho thấy proxy ghi HTTP 504 trước khi app nhận lỗi. Các sự kiện gần nhau hơn uncertainty chưa được xếp thứ tự chắc chắn.
>
> **Bước tiếp:** Dùng request/trace ID nối proxy 504 với backend queue, retries và TCP capture; kiểm tra counter retransmission/route nếu giả thuyết data loss còn phù hợp. Chỉ sau khi xác định ranh giới lỗi mới đề xuất chỉnh routing, firewall hoặc timeout.

## 15. Ghi nhớ

**Baseline đáng tin cậy** phải là phân bố số liệu trong **đúng bối cảnh**: nguồn, đích, đường, tải, khung giờ, công cụ và cỡ mẫu. **Timeline đáng tin cậy** phải có **timestamp, timezone, tình trạng clock sync, định nghĩa offset, độ không chắc chắn và khóa liên kết giao dịch**. Nếu thiếu một trong hai, người vận hành có thể “tìm thấy nguyên nhân” chỉ vì đã so sai nhóm hoặc sắp sai thứ tự log.

Quy trình thực hành ngắn gọn: **chốt flow và scope → dựng baseline DNS/IP/TCP/TLS/HTTP → kiểm tra đồng hồ NTP/chrony/Windows trên từng nguồn → lưu raw và chuẩn hóa UTC/offset → ghép request ID/4-tuple/packet → đánh dấu các khoảng thời gian bất định → so với số liệu bình thường → kết luận có bằng chứng, kiểm tra lại sau xử lý**. Đây là nền tảng để khoanh vùng lỗi mạng thay vì thay đổi cấu hình theo phỏng đoán.
