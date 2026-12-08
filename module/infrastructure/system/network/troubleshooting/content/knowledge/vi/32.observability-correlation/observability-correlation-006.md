# Đánh giá giới hạn lấy mẫu, khoảng thu thập và mức độ bao phủ

Một dịch vụ API báo khoảng **4 giây lỗi kết nối TCP** trong lúc chuyển tuyến mạng. Dashboard monitoring lấy metric mỗi 60 giây vẫn cho thấy mức độ sẵn sàng gần 100%; hệ thống tracing chỉ lưu 1% request và không có trace lỗi; log load balancer được tổng hợp theo cửa sổ nhiều phút; packet capture từ một Pod cũng không thấy SYN retransmission. Có thể kết luận «mạng không hề có vấn đề»? **Không.** Mỗi công cụ chỉ quan sát một phần sự kiện, một tập nguồn, một đoạn đường và một khoảng thời gian nhất định. Không thấy lỗi có thể do **lấy mẫu, trễ thu thập, thiếu coverage hoặc điều kiện kích hoạt quan sát**, chứ không phải lỗi chắc chắn không xảy ra.

Ngược lại, một công cụ ghi nhận 50 TCP retransmissions không đủ để kết luận 50 người dùng bị ảnh hưởng; nhiều packet retransmissions có thể thuộc cùng một socket, một network path, một điểm capture bị duplicate hoặc chỉ là hành vi phục hồi bình thường. Thống kê không có mẫu số (denominator) hay ngữ cảnh thường tạo ra kết luận sai cả về **mức độ** lẫn **nguyên nhân**.

Đây là bài thuộc chương **Liên kết dữ liệu quan sát** của mô-đun **NETWORK_TROUBLESHOOTING**. Mô-đun rèn quy trình chẩn đoán mạng từ triệu chứng/phạm vi đến DNS, IP, routing, TCP, TLS và HTTP, kết hợp công cụ đo, packet và logs thay vì thay cấu hình theo phỏng đoán. Trọng tâm bài này là **kiểm toán độ tin cậy của chứng cứ quan sát** trước khi dùng nó để chấp nhận hay bác bỏ một giả thuyết.

> **Quy ước và an toàn:** Mọi địa chỉ IP, log, metrics, sampling rates, latency và số sự cố đều là **ví dụ giả định**, trừ khi được định nghĩa là công thức toán học. Dùng `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` cho IP minh họa. Các câu lệnh/query là ví dụ để đọc hoặc phân tích, không phải cam kết tương thích mọi Prometheus, OpenTelemetry, cloud provider, kernel hay phiên bản. Chỉ đọc dữ liệu có quyền; trace, DNS query, IP, URL, pcap có thể chứa dữ liệu nhạy cảm. Không bật full capture, tắt sampling, tăng log toàn cluster hay thay retention/cấu hình production chỉ để hoàn thành bài thực hành.

## 1. Mục tiêu và bốn câu hỏi phản biện một biểu đồ

Sau khi học, người học có thể:

1. Phân biệt **sampling** (lấy mẫu), **collection/scrape interval** (chu kỳ thu), **aggregation window**, **ingestion delay**, **retention**, **downsampling** và **coverage**.
2. Giải thích vì sao một sự cố ngắn có thể bị metrics làm mờ, sampled traces bỏ lỡ hoặc flow logs chỉ quan sát gián tiếp.
3. Đọc **counter/gauge/histogram**, biết hạn chế của `rate()`, `increase()`, averages, percentile aggregation và missing data trong điều tra mạng.
4. Đánh giá **log sampling, head-based/tail-based trace sampling, packet sampling, span gaps, pcap drops** và điều kiện làm một sample không đại diện.
5. Xác định coverage theo **lớp mạng, vị trí/vantage point, chiều traffic, IP family, tenant/namespace, protocol, thời gian, outcome và phiên bản triển khai**.
6. Ghép DNS→IP→TCP→TLS→HTTP/gRPC cùng request ID/trace ID/5-tuple, có tính **NAT, LB, connection reuse, TLS termination và clock skew**.
7. Ước lượng độ bất định của quan sát có lấy mẫu; phân biệt **không thấy sự kiện**, **không đủ quyền/không có dữ liệu**, **thật sự xác nhận không có lỗi trong phạm vi đã đo**.
8. Thiết kế phép đo bổ sung **nhỏ nhất, có quyền và có khả năng bác bỏ giả thuyết**, không mở rộng log/capture mù quáng.

Trước bất kỳ kết luận nào từ một dashboard, hỏi:

| Câu hỏi | Ví dụ trả lời được | Nếu chưa biết |
| --- | --- | --- |
| **Đơn vị đo là gì?** Request, trace, span, flow, packet, connection, host hay 1 phút metric | Không chia số packet retries cho số requests |
| **Khoảng thời gian và độ phân giải là gì?** 15s scrape, 1m rate, 5m log aggregation, 2m ingestion lag | Không coi «điểm metric 14:05» là trạng thái mọi millisecond |
| **Tập nào đã được quan sát?** 2/3 AZ, IPv4 TCP/443, 1% traces, chỉ backend node A | Không suy từ mẫu đó sang AZ/IPv6/node B |
| **Ai/cơ chế nào quyết định được giữ lại?** Random head sample, errors-only tail, dynamic log threshold, tcpdump BPF | Không coi tập đã lọc là mẫu ngẫu nhiên không thiên lệch |

Một phát biểu đúng dạng:

> «Trong cửa sổ 14:00–14:05 UTC, từ synthetic probe IPv4 đặt tại region A, 100 lần gọi TCP/443 tới frontend X đều thành công; probe chạy mỗi 3 giây trong khoảng đã báo cáo. Chưa đo IPv6, các vùng khác, gRPC streaming hoặc những khoảng giữa hai probes».

Khác rất xa với phát biểu không có cơ sở: «Không có lỗi mạng».

## 2. Bảy tầng của khả năng quan sát: dữ liệu nào có thể mất?

Để điều tra một HTTP timeout, cần hiểu luồng **sự kiện thật → tín hiệu → instrument → collector → processor/sampler → storage/query → dashboard**. Một lỗi có thể biến mất ở bất kỳ tầng nào.

~~~mermaid
flowchart LR
    E["Sự kiện thực\nDNS/TCP/TLS/HTTP"] --> I["Nguồn đo\nSDK, host, LB, firewall"]
    I --> C["Collector/agent\nbuffer và export"]
    C --> S["Filter/sampler\nhead, tail, log, flow"]
    S --> A["Lưu trữ và tổng hợp\nrollup, retention"]
    A --> Q["Truy vấn/dashboard\nstep, time range, timezone"]
    Q --> H["Kết luận và quyết định"]
    M["Missing: quyền, crash,\nnetwork/collector backpressure"] -.-> I
    M -.-> C
    M -.-> S
    M -.-> A
~~~

Ví dụ:

~~~text
14:02:10  Router drop một TCP SYN trong 800 ms
14:02:11  Client retry tới cùng backend, request thành công
14:02:15  Agent chỉ xuất counter đã tổng hợp theo 15 s
14:03:00  Trace 1% sample, request lỗi không được chọn
14:06:00  Flow log của subnet vừa tới object storage
14:10:00  Dashboard 5 phút hiển thị average error rate rất thấp
~~~

Một dashboard khỏe tại 14:03 **không thể phủ định** sự kiện đã xảy ra nếu log có trễ 3 phút hoặc query rollup bỏ đi spike ngắn. Ngược lại, collector queue trễ có thể khiến event cũ vừa xuất hiện trong một bảng log mới: cần phân biệt **event time** và **ingest time**.

### 2.1. Khái niệm cốt lõi và đơn vị

| Khái niệm | Định nghĩa thực hành | Hệ quả |
| --- | --- | --- |
| **Population** | Tập tất cả sự kiện hoặc đối tượng cần kết luận, ví dụ 50.000 requests | Phải xác định mẫu số |
| **Sample** | Tập được chọn theo quy tắc, ví dụ 1% request traces | Không chắc đại diện nếu bị chọn theo lỗi/latency |
| **Sample unit** | Request, trace, span, packet, flow hoặc host | Không tráo đơn vị khi tính tỷ lệ |
| **Sampling probability** | Xác suất một đơn vị được giữ trong mô hình xác định | Dùng được để suy thống kê chỉ khi quy tắc sampling phù hợp |
| **Scrape/collection interval** | Khoảng cách giữa hai phép thu/đọc | Khoảng giữa lần đo có thể không được thấy |
| **Aggregation window** | Khoảng gom dữ liệu để tính sum/rate/average | Spike ngắn có thể bị pha loãng |
| **Ingestion delay** | Độ trễ đến lúc dữ liệu sẵn sàng truy vấn | Không có record «ngay bây giờ» chưa chắc không có event |
| **Coverage** | Phần không gian/vị trí/giao thức/trạng thái được instrument | Không quan sát một failure domain sẽ bỏ lỡ mọi lỗi riêng ở đó |
| **Retention/downsampling** | Giữ raw data được bao lâu và tổng hợp dữ liệu lịch sử ra sao | Một tháng sau có thể không tái hiện được spike 1 giây |
| **Telemetry loss** | Agent bị drop dữ liệu vì buffer, bandwidth, quota hoặc sink lỗi | Mẫu số quan sát không bằng mẫu số sự kiện thật |

### 2.2. Hai tỷ lệ không thể đánh đồng

- **Tỷ lệ lỗi thật**: số request lỗi trong toàn population chia tổng request thật.
- **Tỷ lệ lỗi trong mẫu**: số request lỗi **được lưu** chia tổng request **được lưu**.

Hai tỷ lệ chỉ ước lượng tương đương khi **cách chọn mẫu hợp lệ** (ví dụ random sampling độc lập với outcome, có tỷ lệ inclusion phù hợp), nguồn dữ liệu và phạm vi giống nhau. Nếu sampler ưu tiên error traces, tỷ lệ lỗi trong mẫu sẽ **cao hơn** population; nếu sampler chỉ giữ «fast requests» thì tỷ lệ lỗi có thể gần 0 dù lỗi thật tồn tại.

## 3. Sampling: lấy mẫu kiểu gì, từ đâu và có thiên lệch không?

### 3.1. Các chiến lược thường gặp

| Phương pháp | Ví dụ | Giá trị | Cạm bẫy |
| --- | --- | --- | --- |
| **Uniform random sampling** | Giữ ngẫu nhiên 1% requests | Có cơ sở suy thống kê khi biết cơ chế | Lỗi rất hiếm có thể không được chọn |
| **Deterministic hash-based** | Hash trace ID để quyết định giữ | Nhất quán giữa services nếu propagation đúng | Nếu trace IDs có lệch hoặc head decision không propagate, sample có thể khác giả định |
| **Head-based tracing** | Quyết định lúc trace bắt đầu | Giảm overhead từ sớm | Không biết trace sẽ lỗi hoặc chậm lúc quyết định |
| **Tail-based tracing** | Chờ kết quả rồi ưu tiên slow/error traces | Thu được nhiều sự cố quan trọng hơn | Phân bố traces đã lưu có **selection bias**, cần buffer/timeout |
| **Rate limiting / reservoir** | Mỗi giây giữ tối đa N events | Giới hạn chi phí/tải | Burst lớn bị giữ tỷ lệ nhỏ hơn burst nhẹ |
| **Adaptive sampling** | Giảm sampling khi volume cao | Bảo vệ collector/sink | Xác suất giữ thay đổi theo giờ, service, tenant |
| **Log level/condition filters** | Chỉ giữ ERROR hoặc status 5xx | Tập trung vấn đề | Thiếu các request thành công làm denominator |
| **Packet/flow sampling** | Mỗi N packet hoặc sFlow style | Thấy xu hướng lưu lượng | Không thể tự tái hiện mọi TCP handshake hay từng flow |

**Điểm khác nhau lớn:** sampled spans và sampled packets không chung một đơn vị. Một trace có 20 spans nhưng có thể được giữ toàn bộ ở head-sampling, trong khi một collector span-level sampling có thể lưu thiếu các spans của cùng trace. Một packet mẫu có thể thuộc một flow nhưng không đủ thấy SYN/SYN-ACK. Đừng dùng «1%» mà không nói **1% của cái gì**.

### 3.2. Xác suất bỏ lỡ các lỗi hiếm

Giả sử có đúng \(F\) request lỗi trong population và mỗi request lỗi có xác suất độc lập \(p\) được lấy mẫu. Xác suất **không giữ được request lỗi nào** là:

\[
P(\text{không quan sát lỗi}\mid F,p)=(1-p)^F
\]

Ví dụ \(F=20,\ p=0{,}01\):

\[
P(\text{bỏ lỡ hết})=0{,}99^{20}\approx 0{,}818.
\]

**Khoảng 81,8% khả năng không có trace lỗi** dù thực tế có 20 request lỗi, dưới **giả định lấy mẫu độc lập theo request ở tỷ lệ 1%**. Công thức **không đúng nguyên dạng** cho tail-based sampling có ưu tiên lỗi, sampling theo host, batch hoặc một rule cố định loại bỏ toàn bộ traffic của tenant.

### 3.3. Số kỳ vọng không bảo đảm sự kiện xuất hiện

Nếu 10.000 requests, tỷ lệ lỗi thật 0,1% thì có khoảng 10 requests lỗi. Head sample 1% kỳ vọng lưu \(10\times 0{,}01=0{,}1\) request lỗi; xác suất không lưu lỗi nào khoảng:

\[
0{,}99^{10}\approx 90{,}4\%.
\]

Vì vậy câu «tôi tìm trace 1% mà không thấy timeout» không phủ định timeout của khách hàng. Cần **request/error counters có coverage rộng hơn**, unsampled server logs có độ tin cậy phù hợp hoặc một diagnostic sampling policy riêng **được phê duyệt và giới hạn phạm vi**.

### 3.4. Khi nào có thể dùng sample để ước lượng tổng?

Với xác suất inclusion \(p\) không đổi và sampling độc lập hợp lệ, số sự kiện thật \(N\) có thể được ước lượng bằng:

\[
\widehat{N}=\frac{n_{\mathrm{sample}}}{p}.
\]

Ví dụ 200 sampled requests với \(p=0{,}1\) gợi ý khoảng 2.000 requests, **không phải con số chính xác**. Nếu sampler thay đổi 10%→1% giữa giờ cao điểm, việc lấy **tổng số mẫu chia một p duy nhất** là sai. Với xác suất giữ riêng \(p_i\) đã biết, một số thiết kế dùng ước lượng có trọng số \(\sum_{i\in sample}1/p_i\), nhưng độ đúng phụ thuộc **sampling mechanism, frame, independence/weighting và mục tiêu**. Với tail-based error-biased traces, không giả định có thể suy error rate thực bằng count trực tiếp.

## 4. Chu kỳ thu thập và «mù» trước spike ngắn

### 4.1. Sampling thời gian không giống sample request

Metrics scraping thường **đọc trạng thái tại các thời điểm rời rạc**. Một gauge về số TCP connections, queue depth hay DNS resolver errors có thể đạt đỉnh giữa hai lần scrape rồi trở lại bình thường trước lần đo tiếp theo. Khi đó dashboard **không có điểm nào cho thấy đỉnh**, dù gauge từng tăng thật.

~~~text
Time (s):  0          15          30          45          60
Scrape:    ●-----------●-----------●-----------●-----------●
Incident:            [====]
                     17–21 s

Gauge samples:
  t=15 s: 0 queued requests
  t=30 s: 0 queued requests

Queue thực tế:
  t=17–21 s: 500 requests đang chờ
~~~

**Hai gauge samples bằng 0 không chứng minh giữa chúng không có queue**. Nếu đây là một **counter** tăng dồn 500 rồi không giảm, lần scrape sau vẫn có thể thấy phần tăng (nếu không reset/telemetry mất), nhưng **thời điểm spike không thể suy chính xác**. Cần phân biệt loại metric.

### 4.2. Pha loãng theo cửa sổ trung bình

Giả sử dịch vụ có **100 requests/s đều đặn** trong 60 giây; outage kéo dài đúng 4 giây và **mọi request trong 4 giây đó thất bại**, còn 56 giây khác thành công:

~~~text
Total requests = 100 * 60 = 6,000
Failed requests = 100 * 4 = 400
Window error rate = 400 / 6,000 = 6.67%
Instantaneous error rate during outage = 100%
~~~

Một biểu đồ error rate theo **1 phút** chỉ thấy khoảng **6,67%**, không thấy mức đỉnh **100%** tại 4 giây. Nếu dịch vụ ít traffic, có retries, traffic burst hoặc denominator khác, không thể tính 6,67% theo cùng công thức. Nếu dashboard chỉ hiển thị **availability/percentile** và làm tròn mạnh, spike còn dễ bị hiểu sai.

### 4.3. Scrape interval, range selector và dashboard step khác nhau

- **Scrape interval:** server/agent đọc metric 15 giây/lần.
- **Range selector:** query tính `rate(x[5m])` trên cửa sổ 5 phút.
- **Evaluation interval:** alert rule chạy, ví dụ 30 giây/lần.
- **Dashboard step/resolution:** mỗi pixel điểm đồ thị đại diện một khoảng, có thể là 1 phút hoặc tự tăng theo time range.
- **Storage rollup:** raw points sau nhiều ngày bị giảm độ phân giải theo retention policy.

Thay `step=15s` trong dashboard **không tạo thêm raw samples** nếu exporter chỉ scrape mỗi 60s. Tương tự `rate(...[5m])` không phải «đo mỗi 5 phút»: đó là **ước lượng tốc độ tăng counter trên một cửa sổ** với các sample thực có trong khoảng, chịu reset và missing sample behavior.

### 4.4. Jitter, misalignment và aliasing

Hai hệ thống có nhịp thu khác nhau:

~~~text
Proxy metrics:     14:00:00, 14:00:15, 14:00:30, ...
Backend metrics:   14:00:07, 14:00:22, 14:00:37, ...
Packet capture:    Continuous only 14:00:12–14:00:20
Error spike:       14:00:18–14:00:19
~~~

Một biểu đồ proxy có thể bắt được sự kiện và backend gauge thì không, **không phải proxy và backend mâu thuẫn**. Chúng đo các biến/vị trí khác nhau và nhịp lấy mẫu lệch pha. Với sự kiện có tính chu kỳ gần nhịp scrape, hiện tượng **aliasing** có thể làm biểu đồ mô tả sai tần suất/pha của spike. Không áp công thức Nyquist một cách máy móc cho mọi request logs, nhưng hiểu nguyên tắc: cần **độ phân giải đủ nhỏ so với thời gian hiện tượng** và phương thức đo phù hợp.

## 5. Counter, gauge, histogram và percentile: số liệu mang ý nghĩa khác nhau

### 5.1. Counter và gauge khi mất một đợt scrape

| Loại | Ví dụ mạng/ứng dụng | Khi không thu kịp |
| --- | --- | --- |
| **Counter** | `tcp_retransmits_total`, `http_requests_total`, `dns_errors_total` | Nếu counter vẫn tăng đơn điệu và không reset, lần scrape sau có thể ghi **tổng tăng**; mất chi tiết thời điểm |
| **Gauge** | `tcp_established_connections`, `socket_recv_queue_bytes`, `pool_pending_requests` | Nếu spike đến rồi đi giữa hai scrapes, có thể **mất hẳn** dấu vết |
| **Histogram buckets** | Request duration `_bucket` cumulative counters | Giữ được phân bố **của những observations được instrument** theo bucket, nhưng không biết exact latency mỗi request |
| **Summary quantile** | `request_duration{quantile="0.99"}` theo instance/window | Percentile được tính tại nguồn; thường **không thể cộng/trung bình** quantiles qua instances để ra p99 tổng |
| **Event/log** | `TLS handshake failure at 14:02:10` | Còn phụ thuộc log policy, rate limit, delivery và timestamp |

**Counter không phải sự thật vĩnh viễn:** process restart làm counter reset; exporter/library có thể đổi label set; scrape gap và series disappearance làm thay đổi khả năng suy rate/increase. Một counter giữ nguyên có thể là **không có sự kiện**, cũng có thể là process/exporter không đo sự kiện đó, metric bị disable hoặc instance đã biến mất khỏi tập mục tiêu.

### 5.2. PromQL minh họa: tốc độ và tỷ lệ lỗi

~~~promql
# Các tên metric/labels chỉ là ví dụ; cần thay theo hệ thống.
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Query chỉ có ý nghĩa nếu **cả numerator và denominator** dùng cùng instrument/cửa sổ/scope và labels tương thích. Nếu không có request trong cửa sổ, denominator có thể bằng 0 hoặc absent; không coi kết quả NaN/không có time series là 0% lỗi. Đọc query thực sau recording rules/relabelling, kiểm status label có đúng semantics của service không (proxy 502 vs backend 500).

Ví dụ đếm ước lượng counter increments:

~~~promql
sum(increase(http_requests_total{service="checkout",status=~"5.."}[5m]))
~~~

`increase()` trên Prometheus counter xử lý reset theo thuật toán và có **extrapolation ở rìa cửa sổ**, có thể cho số thập phân mặc dù request count thực nguyên. **Không khẳng định** con số `12.37` là đúng 12,37 HTTP requests. Khi cần đếm exact events, dùng unsampled transactional records hoặc cơ chế đếm chuẩn có coverage/consistency đã xác minh.

### 5.3. Độ dài cửa sổ quyết định thứ ta nhìn thấy

~~~promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[1m]))
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
sum(rate(http_requests_total{service="checkout",status=~"5.."}[30m]))
~~~

Cửa sổ ngắn có thể **nhạy hơn với spike** nhưng nhiễu và thiếu samples; cửa sổ dài **ổn định hơn** nhưng làm mờ burst. Việc `rate()` có đủ điểm và cách hệ thống xử lý missing samples phụ thuộc scrape interval, hiện diện series và công cụ. **Không chọn cửa sổ 1 phút khi chỉ scrape 60 giây rồi diễn giải mỗi điểm là một ước lượng đáng tin**.

### 5.4. Vì sao histogram p99 vẫn có giới hạn?

Với Prometheus classic cumulative histogram, một ví dụ query p99 khi bucket labels nhất quán:

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

Các giả định quan trọng: metric là **classic histogram buckets** phù hợp, bucket boundaries hỗ trợ ước lượng, instances đã được cộng bằng bucket counts **không trộn đơn vị**, và toàn bộ requests cần quan sát đã được instrument. `histogram_quantile` nội suy trong bucket nên p99 là **ước lượng có độ phân giải bucket**; nếu bucket cao nhất quá rộng, sai số có thể lớn. Native histograms dùng dạng query/aggregation khác tùy phiên bản; không sao chép cú pháp classic histogram cho mọi metric.

**Không trung bình p99** của AZ A với p99 của AZ B rồi gọi là global p99: percentile không phải đại lượng cộng tuyến tính. Nếu một AZ lưu lượng nhiều gấp 100 lần AZ khác, trung bình không trọng số gây hiểu sai mức ảnh hưởng. Cần histogram distributions hoặc request-level observations có điều kiện đo và trọng số phù hợp.

### 5.5. Metric labels có thể che một failure domain

~~~text
http_requests_total{
  service="checkout",
  availability_zone="zone-a",
  ip_family="ipv4",
  protocol="http2",
  status="200"
}
~~~

Nếu query `sum(rate(http_requests_total[5m]))` gộp mọi `availability_zone`, một failure chỉ ở zone-c 1% traffic có thể gần như biến mất trên dashboard tổng. Cần so **per-zone, per-source, route, IP family và status** theo khả năng instrumentation thực. Tuy nhiên thêm mọi label bừa bãi có thể gây **cardinality explosion** (ví dụ label `user_id`, `request_id`, `src_port`), tăng chi phí/tải và làm monitoring mất ổn định. Dùng logs/traces cho high-cardinality correlation keys thay vì đưa vào mọi timeseries.

## 6. Log sampling, throttling, truncation và mất log trên đường vận chuyển

Một log line đến tay kỹ sư đã qua ứng dụng, formatter, stdout/file, agent, pipeline, filter, quota, ingestion và storage. Nếu một bước giới hạn dữ liệu, **search không ra không chứng minh event chưa từng xảy ra**.

### 6.1. Năm lý do phổ biến khiến log không có dấu vết

1. **Ứng dụng không log** ở code path đó hoặc log level không bật; ví dụ TCP SYN drop trước Java sẽ không tạo HTTP access log.
2. **Conditional/rate-limited logging:** chỉ 1 trong 100 lỗi cùng loại hoặc tối đa 10 dòng/giây.
3. **Collector buffer overflow/backpressure:** container stdout, journald, Fluent Bit/Vector/OpenTelemetry Collector exporters có queue/dropped records.
4. **Filter/redaction/truncation:** pipeline loại source IP, bỏ log body, cắt stack trace, drop theo service/tenant/namespace.
5. **Ingestion lag/retention/partition error:** dữ liệu đến muộn, ngoài time range, nằm index/region khác, hoặc đã hết retention.

**Logs của client, LB và backend không đồng nhất.** Một LB access log có thể ghi request dù backend không hề thấy nó; Java application access log có thể vắng nếu TCP handshake/TLS đã bị terminate/drop tại lớp trước. Ngược lại log 500 từ backend không chứng minh lỗi mạng, cần request ID/trace và backend dependency evidence.

### 6.2. Rate limiting gây selection bias trong burst

Giả sử logger giữ tối đa 10 lỗi/giây. Trong giây thứ nhất có 1.000 timeout, nhưng log chỉ lưu 10:

~~~text
True errors in one second:              1000
Logger rate limit:                        10 lines/s
Persisted matching error log records:    10
Observed/actual ratio:                   1%
~~~

Không được báo «chỉ có 10 timeout» dựa vào log volume. Đây là **censoring do rate limit**, không phải 1% random sampling: 10 events được giữ có thể là **những sự kiện đầu tiên của giây**, không đại diện phân bố clients/regions/ports. Muốn ước lượng số lỗi thật cần **counter trước bộ lọc** hoặc metric `dropped_log_records_total` theo pipeline nếu có, chứ không nhân 10 với 100 một cách tự động.

### 6.3. Độ phủ của structured logs

Một event log tối thiểu hữu ích để liên kết TCP/TLS/HTTP:

~~~json
{
  "timestamp": "2026-12-08T14:02:10.123+07:00",
  "service": "checkout-api",
  "instance": "checkout-b-3",
  "request_id": "req-example-17",
  "trace_id": "trace-example-17",
  "method": "GET",
  "route_template": "/orders/{id}",
  "status": 504,
  "duration_ms": 3200,
  "upstream": "inventory",
  "sampling_policy": "errors-retained"
}
~~~

Đây là JSON **minh họa**, không bắt buộc mọi hệ thống có field `sampling_policy`. Không log auth tokens, raw URLs chứa query PII, session cookies hoặc TLS keys. Khi request chưa tới backend, `request_id` của client/LB có thể không xuất hiện trong Java logs; cần log tại chặng gần nguồn hơn. Khi có retries, **một logical request** có thể tạo nhiều **attempt IDs**, dẫn tới double counting nếu không định nghĩa mẫu số.

### 6.4. Độ trễ ingest và hai loại timestamp

~~~text
event_time:   14:02:10.123    (sự kiện tại Java)
agent_time:   14:02:10.150    (collector nhận)
ingest_time:  14:06:45.200    (index sẵn sàng truy vấn)
query_time:   14:03:00.000    (người điều tra tìm log, chưa thấy)
~~~

Tại 14:03 không thấy event vốn chỉ indexed lúc 14:06:45 là **bình thường do ingest delay**. Query thực nên phân biệt **event timestamp** và **ingestion timestamp**, chọn time range có margin và kiểm liveness/backlog của pipeline; không mặc định dữ liệu vắng là lỗi ứng dụng không log.

### 6.5. Không có log có thể do chính outage

Nếu network outage khiến Java agents không gửi telemetry về collector, khoảng «không có logs» trùng đúng sự cố là một **dạng missing-not-at-random**: lỗi ảnh hưởng đến chính hệ thống đo. Log shipping phục hồi sẽ có backlog bursts; nếu queue giới hạn có thể mất records vĩnh viễn. Kiểm exporter retries, queue length, dropped count, storage backpressure và clock offsets trước khi suy dịch vụ khỏe từ log trống.

## 7. Distributed tracing: head/tail sampling và span coverage

Trace mô tả **đường đi logic một yêu cầu** qua services, không tự là packet capture. Với HTTP/gRPC, một trace có thể chứa ingress span, auth, DB, downstream services; trong khi SYN timeout **trước khi request đến ứng dụng** có thể **không tạo server span**. Sampling còn quyết định trace nào được giữ.

### 7.1. Head-based sampling

Quyết định lúc bắt đầu trace, thường dựa trên parent sampling decision hoặc trace ID/hash. Giá trị: chi phí thấp, trace được truyền nhất quán khi **context propagation** hoạt động. Giới hạn: lúc chọn chưa biết sẽ có **500/timeout/slow response**; lỗi hiếm có thể bị bỏ hoàn toàn. Một số thiết bị ở trước service (LB/firewall) không được instrument trong trace; head sample giữ trace cũng không thêm được missing spans đó.

### 7.2. Tail-based sampling

Collector có thể chờ spans một thời gian, rồi giữ traces theo **error status, duration, route hoặc service priority**. Hữu ích để điều tra lỗi hiếm, nhưng:

- Traces đã lưu thường **quá đại diện cho lỗi/chậm**; không dùng tỷ lệ trong trace store làm population error rate.
- Collector cần đủ **buffer, memory, sharding/trace affinity**; một trace có spans rơi vào nhiều collectors không đồng bộ có thể bị quyết định thiếu thông tin.
- Quyết định phải xảy ra sau một **decision wait**; spans đến muộn hoặc gRPC streams rất dài có thể bị xử lý không đầy đủ.
- Tập trace có thể bị bỏ vì **quota/capacity** ngay cả khi policy định giữ.
- Parent sampling flags và downstream SDK behavior có thể ảnh hưởng **span creation/export**, nên tail sampler không thể «cứu» những spans chưa từng được sinh.

**Một trace lỗi được giữ không chứng minh toàn bộ đường mạng đã được ghi**, còn trace «không có span DNS» không chứng minh không có DNS lookup; DNS có thể được cache, diễn ra trước span root hoặc đơn giản không được instrument.

### 7.3. Span sampling và partial traces

~~~text
Trace T:
  [Ingress HTTP span]       ✔
      [Auth service span]   ✔
      [Inventory HTTP]      ✘   (service chưa instrument / context mất)
      [DB query]            ✔
  [Response to client]      ✔
~~~

Thiếu Inventory span có ít nhất bốn khả năng: **không được instrument, context propagation lỗi, sampling/drop, hoặc call không hề xảy ra**. Chỉ dựa vào absence không phân biệt được. Xem server/client logs, correlation headers, downstream request metrics, app logic và trace sampling decisions.

### 7.4. Trace count không bằng request count

Một trace có thể chứa:

- Nhiều gRPC streams/operations hoặc nhiều attempts/retries.
- Nhiều spans trên cùng một HTTP request.
- Một span root cho batch job xử lý hàng nghìn records.
- Các child spans bị bỏ khi sampling/filtering.

Vì vậy `count(spans where status=ERROR)` **không phải** `count(failed requests)`. Muốn tính error budget/SLO, ưu tiên metric có **request-level denominator** đầy đủ, được định nghĩa rõ; dùng trace để khám phá path/root cause, không thay thế trực tiếp counter khi trace sampling thiên lệch.

### 7.5. Exemplars và liên kết metric→trace

Một histogram observation có thể mang **exemplar trace ID** để mở từ spike metric tới trace cụ thể. Hữu ích để chọn trường hợp đại diện, nhưng exemplars **cũng có sampling/retention/label policy riêng**; không có exemplar tại một bucket không nghĩa bucket không có request. Khi tracing lấy mẫu quá thấp, việc không có trace cùng spike metric là điều có thể dự đoán.

## 8. Packet capture: không phải lúc nào «đã bắt» là đã thấy mọi gói

Pcap có ưu điểm gần network data plane và giữ packet-level sequence/timing, nhưng coverage phụ thuộc **interface, namespace, capture hook, BPF filter, snaplen, buffer, NIC/host offload, tài nguyên CPU/disk và thời gian kích hoạt**.

### 8.1. Bốn kiểu thiếu packet rất khác nhau

| Kiểu mất/thiếu | Ví dụ | Điều cần kiểm |
| --- | --- | --- |
| **Không đi qua điểm đo** | Bắt trên worker A nhưng traffic vào worker B; LB proxy tạo connection khác | Flow path thật, node/ENI/namespace/VLAN/interface |
| **Filter không khớp** | BPF `host 198.51.100.40` ở backend sau SNAT/proxy; backend thấy `10.0.1.15` | Original vs translated IP:port, overlay/underlay, TLS frontend/backend |
| **Packet bị drop trong capture** | tcpdump/kernel ring buffer overflow khi 10 Gb/s burst | Tool `packets dropped by kernel`, ring size, CPU, sampler/sensor drops |
| **Capture bắt sau sự kiện** | pcap 14:02:15–14:03:00, outage 14:02:10–14:02:12 | Start/stop times, pre-trigger ring buffers nếu có |

Ngoài ra, `-s 96` chỉ giữ **96 bytes đầu**, đủ cho một số header nhưng không đủ xem full TLS records, HTTP payload hoặc một số encapsulations/extension headers. **Truncated capture** khác **missing packet**; phải ghi snaplen và captured length/original length.

### 8.2. Linux capture minh họa chỉ khi đã được phép

~~~bash
# Trên backend hoặc network namespace phù hợp, dùng filter hẹp:
sudo tcpdump -ni eth0 -s 160 -c 150 \
  'tcp and host 10.0.1.15 and port 8443'

# Nếu cần xem PMTUD/ICMP trong cùng cửa sổ:
sudo tcpdump -ni eth0 -s 160 -c 200 \
  'tcp port 8443 or icmp or icmp6'
~~~

Địa chỉ, port, interface đều cần thay theo **5-tuple đã xác minh**. Thời gian, dữ liệu pcap và quyền capture phải theo chính sách an toàn. `-c` giới hạn packets, `-s` giới hạn captured bytes; các tham số này không tự giảm tất cả chi phí nếu interface quá tải. **Không bắt toàn lưu lượng cả giờ hoặc bật full payload capture** vì yêu cầu học tập.

### 8.3. Offload, packet coalescing và duplicated packets

- **TSO/GSO** có thể khiến capture trên host nhìn thấy segment logic lớn trước khi NIC chia thành wire frames.
- **GRO/LRO** có thể gộp dữ liệu nhiều wire segments ở phía nhận.
- **Checksum offload** có thể làm pcap trước NIC hiển thị checksum «incorrect» dù frame thực hợp lệ.
- **SPAN/mirror** có thể drop hoặc duplicate packet khi mirror session oversubscribed hoặc nhận cả ingress/egress của cùng luồng.
- **NAT/encapsulation** làm 5-tuple thay đổi giữa overlay/underlay capture; TCP stream index trong Wireshark **không ổn định** giữa các file.

Không kết luận **network MTU vượt giới hạn** chỉ vì `frame.len > 1500` trên host capture khi TSO/GSO bật; cần actual wire-side evidence hoặc cấu hình offload/context phù hợp, không tự tắt offload production làm phép thử. Nếu pcap thiếu một hướng, Wireshark có thể gắn nhãn retransmission/spurious retransmission không chính xác; xem Seq/Ack và capture completeness.

### 8.4. Capture loss không phải network packet loss

~~~text
tcpdump:
  10000 packets captured
  13000 packets received by filter
  2500 packets dropped by kernel
~~~

Các counters của libpcap/tcpdump **có semantics phụ thuộc OS/capture implementation** và không nhất thiết thỏa một phép trừ đơn giản. Sự hiện diện `dropped by kernel` chứng minh **chính bộ thu bị mất quan sát**, không chứng minh router mất 2.500 packets. Muốn ước tính network loss, cần Seq/Ack hai đầu, device counters và flow evidence độc lập; khi capture drop, nêu rõ không thể tái dựng toàn bộ TCP stream.

### 8.5. eBPF/sidecar/host network và khoảng trống instrumentation

Một eBPF probe đặt ở socket syscall có thể thấy `sendmsg/recvmsg` nhưng bỏ qua một phần network stack/offload/native path; một TC/XDP probe có thể thấy packet tại hook cụ thể nhưng không thấy application parsing. Một service mesh sidecar có thể là đầu TCP connection riêng so với Java process. **Không gọi mọi probe «full network visibility»**; ghi hook location, kernel/version, namespace, privileges, protocol, byte counters và drop metrics. Với Kubernetes, PodIP, CNI overlay và node SNAT có thể khiến host pcap và Pod pcap trông khác nhau dù cả hai đúng tại vị trí của mình.

### 8.6. Socket queue sampling cũng có giới hạn coverage

Linux `ss -tn` có thể hiển thị **`Recv-Q` và `Send-Q`** cho TCP sockets trong **network namespace mà lệnh đang chạy**. Một connection `ESTABLISHED` có `Recv-Q` cao cho biết có bytes đang đợi application lấy ra khỏi kernel receive queue tại thời điểm snapshot; điều đó **không chứng minh packet bị mất trên mạng**. `Recv-Q=0` cũng **không chứng minh Java/Netty handler đã xử lý request**, vì reader có thể đã copy bytes vào userspace queue rồi bị kẹt downstream.

~~~bash
# Chỉ đọc và chạy trên đúng host/container namespace được cấp phép:
date -u -Is
ss -tn
ss -tin '( sport = :8443 )'
~~~

`ss` là **point-in-time sampling**, không giữ lịch sử queue spike giữa các lần chạy. Cần biết PID/socket ownership, proxy→backend translated tuple, TCP state và khoảng đo; không lấy `Recv-Q` từ sidecar proxy rồi gán cho socket của JVM. Để ghép kernel queue và packet capture, xem cùng TCP 5-tuple, timestamp, TCP receive window/ACK và application reader progress. `Send-Q` cao hoặc retransmission ở server có thể gợi ý **chậm gửi/peer không nhận** chứ không phải server không đọc.

## 9. Cloud flow logs, NetFlow/IPFIX và sampled network telemetry

Cloud flow logs thường mô tả **một tập flow/connection metadata** ở điểm mạng nhất định, được **tổng hợp trong khoảng thời gian**. Chúng không phải raw packet capture, không chứa HTTP request body và không tự tạo một record cho mọi IP packet. NetFlow/IPFIX, sFlow và hệ thống SD-WAN/firewall logging lại có **sampling/aggregation semantics khác nhau**.

### 9.1. Dòng flow log giả định

~~~text
window_start = 2026-12-08T14:00:00Z
window_end   = 2026-12-08T14:01:00Z
interface    = eni-app-a
srcaddr      = 198.51.100.40
srcport      = 52510
dstaddr      = 10.20.2.80
dstport      = 443
protocol     = 6 (TCP)
packets      = 24
bytes        = 13200
action       = ACCEPT
log_status   = OK
~~~

Với format giả định này, có thể nói **hệ thống log đã ghi một quan sát về traffic thuộc flow/interval đó**. Không thể tự kết luận 24 packets tạo thành một TCP handshake thành công, TLS xác thực đúng hoặc HTTP/200; cũng không được coi `ACCEPT` là bảo đảm không có host firewall, CNI, upstream LB hay return path drop ở chặng sau.

### 9.2. Các khác biệt mang tính sản phẩm

| Hệ thống | Mô hình nguồn quan sát thường gặp | Điều phải xác minh tại hệ thống thật |
| --- | --- | --- |
| **AWS VPC Flow Logs** | VPC/subnet/ENI-level records, aggregation windows và record fields | Resource attachment, aggregation, log status, traffic not captured, delivery latency, loại traffic được ghi |
| **Google Cloud VPC Flow Logs** | Flow records có sampling/aggregation và metadata enrichment tùy config | Sampling rate, aggregation interval, primary/secondary ranges, scope, filter/exclusion, subnet coverage |
| **Azure VNet/NSG flow telemetry** | Flow logs/Network Watcher hoặc dịch vụ thay thế theo sản phẩm/region | Loại resource đang dùng, tính sẵn có, format/version, sampling, collection/retention và rules |
| **NetFlow/IPFIX** | Active/inactive flow cache exports và khả năng sampled flow | Cache timeouts, 5-tuple fields, sampler config, exporters, loss |
| **sFlow** | Packet sampling + interface counters | Sampling rate cho từng interface, byte/packet extrapolation, không có full flow reconstruction |
| **Firewall traffic logs** | Session start/end, policy decision, byte counts | Log-at-start/end, missed short flows, rate limit, pre/post-NAT tuple, policy and zone |

**Không đồng nhất các cloud**: một trường «packets» có thể biểu thị traffic ghi nhận/đếm ở nguồn theo semantics riêng; sampling/aggregation/filters cần đọc trực tiếp. Một nhà cung cấp có thể đổi sản phẩm logs theo thời gian. Khi điều tra thực, dùng tài liệu/API **đúng loại flow log và phiên bản đang triển khai**, không lấy bảng này thay thế tài liệu sản phẩm.

### 9.3. Aggregation window làm mất thứ tự và thời điểm

Hai TCP connection attempts cách nhau 20 giây có thể cùng nằm trong một flow interval. Không thể đọc một record có `start=14:00:00, end=14:01:00` rồi nói «SYN bị drop chính xác lúc 14:00:00». Nếu cần đối chiếu một outage 3 giây, bổ sung **client-side connect logs, firewall counters theo thời gian gần hơn hoặc packet capture có giới hạn**.

Flow logs đôi khi có **lag nhiều phút**; cần xem time-to-available và query đầy đủ cửa sổ trước khi tuyên bố không thấy flow. Một flow record có thể bị mất vì sampling/delivery quota hoặc unsupported path; ghi status/coverage.

### 9.4. NAT/LB biến đổi 5-tuple và coverage

~~~text
Client Internet:
  198.51.100.40:52510 → 203.0.113.20:443

L7 proxy frontend:
  receives connection A

L7 proxy/backend:
  10.0.1.15:46320 → 10.20.2.80:8443

Backend VM:
  sees 10.0.1.15:46320 → 10.20.2.80:8443
~~~

Flow log tại backend ENI sẽ **không nhất thiết** chứa client public IP:port. Nếu so filter bằng client IP và nhận 0 records, đó có thể là **sai điểm quan sát**, không phải missing traffic. Với L4 load balancer hoặc preservation mode, semantics khác; phải kiểm loại LB/NAT và **original/translated tuples**. Một HTTP request ID có thể ghép hai TCP connections qua LB logs, nhưng 5-tuple không tự nối được khi proxy tạo socket mới.

### 9.5. Một tập sampled flows không phải mẫu số phiên

Nếu sampled 1/1.000 packets và thấy 10 packet samples liên quan TCP/443, không suy trực tiếp «có 10 connections» hay «có đúng 10.000 connections». Một flow có thể đóng góp nhiều samples, các flows nhỏ có xác suất không được chọn cao. Cần biết **đơn vị và xác suất sampling**, export counters, flow cache settings và lưu lượng trước/sau NAT; chỉ khi estimator và assumptions phù hợp mới có thể suy khối lượng traffic.

## 10. DNS, IP, routing, TCP, TLS, HTTP: coverage phải theo tầng

Một test healthcheck HTTP/200 chỉ chứng minh **một giao dịch đi hết một đường**. Nó không chứng minh mọi IP family, đường DNS, TCP retries, TLS identities, path MTU hoặc backend dependencies đều khỏe.

### 10.1. Ma trận tầng và tín hiệu

| Tầng | Sự kiện có thể xảy ra | Nguồn quan sát hữu ích | Khoảng trống phổ biến |
| --- | --- | --- | --- |
| **DNS** | NXDOMAIN, SERVFAIL, cache stale, split-horizon | Client resolver logs, DNS query counters, synthetic lookup | App DNS cache khiến không có query; log chỉ ở một recursive resolver |
| **IP/route** | Missing route, asymmetry, ECMP hash, NAT mismatch | Effective routes, forwarding/ACL counters, traceroute, packets | Route table configured không phản ánh FIB/PBR đúng source |
| **TCP connect** | SYN retransmit, RST, handshake timeout | Client connect timers, SYN/SYN-ACK pcap, LB/firewall flow logs | Server access log không tồn tại khi SYN bị drop trước app |
| **TCP data** | Retransmission, receive zero window, PMTU | TCP Seq/Ack/window, `ss`/stack stats, ICMP PTB | Sampled packet không đủ sequence hoặc capture sai chiều |
| **TLS** | SNI/cert/CA/ALPN failure, handshake stall | TLS/client logs, LB TLS metrics, packet handshake timings | TLS terminated ở LB nên Java logs không thấy client handshake |
| **HTTP/1.1/2/gRPC** | 5xx, stream deadline, upstream timeout | Access logs, request counters, traces, backend spans | Sampled traces bias; nhiều HTTP/2 streams trên một TCP socket |
| **Ứng dụng** | Lock, GC pause, DB pool, downstream slow | JVM/host metrics, GC logs/JFR, app spans | TCP healthy không chứng minh handler nhanh |

**Không dùng dữ liệu từ một tầng để phủ định lỗi của tầng trước nó.** Ví dụ app-side access logs không thấy timeout vì SYN bị chặn trước LB. Server logs trống ở thời điểm client DNS failure là hợp lý; không phải server «quên log».

### 10.2. IPv4 và IPv6 là hai tập population riêng

~~~text
Client A:
  DNS A   → 203.0.113.20
  curl -4 HTTPS/443 → success

Client B:
  DNS AAAA → 2001:db8:100::20
  curl -6 HTTPS/443 → TCP timeout

Dashboard:
  http_requests_total includes only requests reaching IPv4 backend
~~~

Dashboard backend có thể vẫn 100% success vì **IPv6 SYN chưa bao giờ tới application**. Muốn đánh giá end-to-end phải có **synthetic/probe v6 từ outside**, LB IPv6/route/security logs và chiều return. Nếu instrumentation chỉ lưu family sau LB dual-stack translation, label backend `ipv4` không cho biết client ban đầu dùng IPv4 hay IPv6.

### 10.3. Same-node, cross-node, AZ và region

Trong Kubernetes:

- Pod A→Pod B **cùng node** có thể đi veth/CNI local, không qua overlay underlay cross-node.
- Pod A→Pod B **khác node** đi CNI tunnel/route, có thể chịu MTU hoặc NetworkPolicy khác.
- Client→Service VIP có endpoint selection; traffic tới backend khỏe làm mất dấu backend lỗi nếu không phân tách target.
- Cùng cluster nhưng **node pool, zone, CNI mode, service mesh policy** khác nhau có thể tạo failure domain riêng.

Một probe ở **một node/zone** không đại diện toàn cluster. Mục tiêu coverage phải phản ánh luồng **thực sự gặp sự cố**, không chỉ probe dễ triển khai.

### 10.4. Bề mặt quan sát âm không có giá trị như nhau

| «Không thấy» ở đâu? | Có thể nói gì? | Không được nói gì? |
| --- | --- | --- |
| Không có **server access log** | Không có record được lưu theo policy server | Không có client TCP attempt |
| Không có **sampled error trace** | Mẫu trace không lưu được trace phù hợp | Không có request thất bại |
| Không có **flow log trên ENI A** | ENI A không có record phù hợp trong scope/window | Traffic chưa từng vào VPC hoặc backend B |
| Không có **SYN trong pcap** | Filter/hook/time scope chưa thấy SYN | Firewall chắc drop SYN |
| Không có **gauge queue spike** | Những thời điểm scrape ghi giá trị không cao | Queue không bao giờ tăng giữa scrapes |
| Không có **counter increase** | Metric ở samples đang hiển thị không tăng | Toàn hệ thống không có lỗi hoặc exporter không reset |

## 11. Đồng bộ thời gian: event time, monotonic time và clock skew

Điều tra mạng đòi so dữ liệu từ nhiều host, proxy, cloud và JVM. Nếu đồng hồ lệch, thứ tự sự kiện có thể **bị đảo** ngay cả khi packet path bình thường. Một lỗi của client xảy ra lúc 10:00:10 UTC, server log theo UTC+7 lúc 17:00:10; so raw text «10:00 và 17:00» sẽ sai hoàn toàn.

### 11.1. Bốn loại thời gian

| Loại | Dùng để làm gì | Cạm bẫy |
| --- | --- | --- |
| **Event wall time** | Đặt sự kiện lên timeline nhiều hệ thống | Timezone/NTP/clock jump |
| **Monotonic duration** | Đo elapsed time trong một process/host | Không so trực tiếp monotonic origins giữa hosts |
| **Collection/scrape time** | Biết metric/log được đọc khi nào | Không nhất thiết bằng lúc sự kiện xảy ra |
| **Ingestion/index time** | Biết khi nào có thể truy vấn | Có thể chậm hơn event nhiều phút |

Ví dụ:

~~~text
Client clock offset:       -150 ms so với nguồn tham chiếu
Proxy clock offset:         +30 ms
Backend clock offset:      +230 ms

Raw timestamp SYN:
  client 14:00:00.000
Raw timestamp server receive:
  backend 14:00:00.180
~~~

Không có nghĩa packet đi 180ms từ client→backend; **chênh lệch clocks đúng bằng 380ms** giữa client (-150ms) và backend (+230ms). Khi đã biết offsets đáng tin, có thể hiệu chỉnh, nhưng luôn nêu **uncertainty** của các offsets và capture timestamp sources.

### 11.2. Tính một khoảng trễ hợp lý

~~~text
Client event timestamp: 14:00:00.000 (clock -150ms)
→ corrected:            14:00:00.150

Backend event timestamp:14:00:00.180 (clock +230ms)
→ corrected:            13:59:59.950

Corrected ordering here is paradoxical.
→ Possible mismatched packet/event, offset estimate wrong,
   timestamp precision/measurement site khác hoặc clock changed.
~~~

Ví dụ minh họa có chủ đích để cho thấy **không được sửa time offsets rồi ép kết luận**. Nếu corrected receive lại trước send, hãy kiểm packet identity, NAT/proxy path, clock sync measurement time, capture timestamping và log interpretation; không thể tuyên bố latency âm. Một phép tính chính xác trên offsets sai vẫn dẫn đến kết luận sai.

### 11.3. Các thao tác đọc thời gian

~~~bash
# Linux host (read-only; không chỉnh đồng hồ):
date -Is
date -u -Is

# Nếu systemd/timedatectl hiện diện:
timedatectl status

# Trong container, đồng hồ wall time thường dùng đồng hồ host,
# nhưng metrics timestamp/collector/exporter có thể khác.
~~~

Không tự chạy `timedatectl set-time`, `chronyc makestep` hoặc đồng bộ cưỡng bức trong production làm phép thử. Đọc NTP status, offsets/uncertainty theo quyền và đưa vào incident timeline; nếu thiếu data, nêu giới hạn so time giữa các máy.

### 11.4. Retry làm timeline phức tạp

Một client request có thể phát:

~~~text
14:00:00.000  attempt 1 TCP connect → timeout 500ms
14:00:00.600  attempt 2 TCP connect → reset
14:00:00.850  attempt 3 → success
14:00:01.100  overall user request completed
~~~

Backend access log chỉ chứa **attempt 3**. Nếu điều tra chỉ join bằng request ID và không có attempt ID, sẽ bỏ lỡ 2 lỗi mạng trước đó, hoặc ngược lại đếm 3 attempts thành 3 user requests. Cần phân biệt **user operation, logical request, retry attempt, TCP connection và HTTP/2 stream** trong dữ liệu.

## 12. Định lượng sự bất định: confidence, denominator và missingness

### 12.1. Đừng dùng «0 lỗi» mà không có số mẫu

Quan sát **0 lỗi trong 10 requests** khác **0 lỗi trong 1.000.000 requests**. Khi sampling ngẫu nhiên độc lập, việc không thấy lỗi vẫn **không chứng minh** tỷ lệ lỗi thật bằng 0.

Quy tắc xấp xỉ «rule of three» thường dùng khi có **0 lỗi trên \(n\) phép thử Bernoulli độc lập, đại diện, cùng xác suất lỗi**:

\[
p_{\mathrm{upper},95\%}\approx\frac{3}{n}
\]

Ví dụ \(n=300\) kết quả thành công và 0 lỗi, một bound xấp xỉ một phía 95% cho tỷ lệ lỗi trong **population và điều kiện đo tương đương** là **1%**, không phải 0%. Đây **không phải** khoảng tin cậy áp được cho sampled traces tail-based, các requests có tương quan mạnh, thay đổi traffic pattern hoặc chỉ một AZ. Cần nêu rõ assumptions và cách thiết kế phép thử nếu sử dụng.

### 12.2. Không quan sát lỗi có hai nguyên nhân

Giả sử \(N=100.000\) requests, thực có \(F=100\) failures và head sample \(p=1\%\) độc lập:

\[
P(\text{0 sampled failures})=(0{,}99)^{100}\approx36{,}6\%.
\]

**Khoảng 36,6% khả năng không thấy một trace lỗi nào** trong tình huống giả định dù có 100 failures. Đây là **rủi ro do cơ chế chọn mẫu**, chưa tính mất collector, spans không instrument hoặc regions không được trace. Sampling 1% theo **request** thường khó bắt lỗi nhỏ; sampling mọi **packet thứ 100** có diễn giải hoàn toàn khác.

### 12.3. Missing completely at random khác missing not at random

| Mô hình thiếu | Ví dụ | Có thể làm gì? |
| --- | --- | --- |
| **Ngẫu nhiên tương đối độc lập (MCAR)** | Mỗi trace được giữ độc lập với latency/status | Có thể suy thống kê khi biết selection rule và sample frame |
| **Phụ thuộc quan sát được (MAR, có điều kiện)** | 10% zone-a, 1% zone-b; zone được lưu | Phân tầng/weight theo zone nếu biết probabilities và denominators |
| **Phụ thuộc chính sự cố (MNAR)** | Collector mất kết nối đúng lúc outage; slow requests bị drop bởi timeout buffer | Không thể suy đơn giản từ data được giữ; cần nguồn độc lập |

Thuật ngữ thống kê có nhiều điều kiện kỹ thuật; bảng là cách nhận diện rủi ro vận hành, không khẳng định mọi sampled telemetry đều dễ phân loại đúng một nhóm. Nếu lỗi làm collector **không nhận được packet/log**, một sampled success dataset có thể **lệch có hệ thống** về những requests khỏe.

### 12.4. Một phép chia sai nhưng nhìn thuyết phục

~~~text
Window 14:00–14:05
  Sampled traces:           1,000
  Error traces:               100  (tail policy ưu tiên ERROR)
  Unsampled request counter: 50,000
  Unsampled 5xx counter:        200

Trace-store error share:    100 / 1,000 = 10%
Metric-based 5xx rate:      200 / 50,000 = 0.4%
~~~

Hai tỷ lệ khác nhau **không tự chứng minh một nguồn sai**: traces đã được chọn theo error status. Nếu counter đo đúng population/không mất observation, **0,4%** mới là ứng viên error rate thực theo định nghĩa 5xx của metric, còn **10%** mô tả tập sampled traces được giữ. Cần kiểm retry behavior, status semantics, instrumentation coverage và metric labels trước khi ra báo cáo SLA.

### 12.5. Phân loại kết luận có thể bảo vệ

| Mức chứng cứ | Câu nên viết |
| --- | --- |
| **Verified in scope** | «Tất cả 100 external probes đã thực hiện từ site A dùng IPv4 TCP/443 đều thành công trong cửa sổ 5 phút; probe interval 3s, coverage site A only». |
| **Supported, chưa đầy đủ** | «GC pause và TCP zero window cùng thời điểm, nhưng pcap của một node bị drop 20% frames; cần xác minh ở peer». |
| **Not observed** | «Không có sampled error traces được lưu theo 1% head sampling trong khoảng này». |
| **Unavailable** | «Cloud flow logging chưa bật trước incident nên không thể kiểm tuple đó từ nguồn này». |
| **Contradictory** | «Proxy 5xx tăng nhưng backend 5xx flat; có thể lỗi trước backend, khác scopes hoặc backend telemetry thiếu». |

Hãy tránh câu chắc chắn «không có packet loss» nếu chỉ một sample, hoặc «kết nối chắc chết tại router X» nếu traceroute hop không trả ICMP. Mục tiêu là **mức khẳng định không vượt quá năng lực của cảm biến**.

## 13. Lập ma trận mức độ bao phủ trước khi diễn giải số liệu

Sampling trả lời **đơn vị nào trong tập có khả năng được giữ**, còn coverage trả lời **tập nào có thể được quan sát ngay từ đầu**. 100% logging của zone-a vẫn không nói gì về zone-b nếu zone-b không instrument. Khi sự cố phân mảnh theo tuyến, **coverage** thường quan trọng hơn việc tăng sample rate từ 1% lên 10%.

### 13.1. Sáu chiều cần kiểm

| Chiều | Các giá trị cần đối chiếu | Bẫy khi bỏ qua |
| --- | --- | --- |
| **Không gian/điểm đo** | Client, DNS resolver, CDN, LB, firewall, CNI, node, backend, DB | Packet bị drop trước backend nên backend logs trống |
| **Thời gian** | Start/end, scrape interval, window, retention, ingest lag, data gaps | Incident rơi giữa hai scrapes hoặc trước khi bật flow log |
| **Giao thức/lớp** | DNS, ICMP, IPv4/IPv6, TCP/UDP, TLS, HTTP/1.1/2/3, gRPC | Metrics TCP/443 không bao phủ QUIC UDP/443 |
| **Traffic population** | Tenant, route, client network/ASN, device, AZ/region, public/private IP | Healthcheck trong VPC không đo Internet ingress |
| **Outcome/status** | Success, timeout before request, rejected, reset, TLS fail, 5xx, retry | App access log thiếu mọi connect timeout trước HTTP |
| **Collector lifecycle** | Agent version, config, restart, instrumentation enabled, drop/backlog | Collector down trong đúng sự cố |

Các chiều này tạo một **coverage matrix đa chiều**; không nhất thiết phải tạo metric label cho từng tổ hợp. Trước tiên xác định **kỳ vọng quan sát** của incident, sau đó chọn những điểm đo có thông tin đủ để bác bỏ giả thuyết.

### 13.2. Ví dụ ma trận một API qua ba vùng

| Nguồn/chặng | Region/AZ | IPv4 | IPv6 | TCP | UDP/QUIC | Request logs | Trace coverage | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Synthetic client ngoài cloud | Region A | Có | Không | TCP/443 | Không | Kết quả mỗi probe | Không | **Partial** |
| Internet-facing LB | Zone A+B | Có | Có | TCP/443 | Không | Sampled access logs | Không | **Partial** |
| Backend Java | Zone A | Có | Có trên backend | TCP/8443 | Không | 100% 5xx, 10% success | 1% head | **Partial** |
| Backend Java | Zone B | Có | Chưa xác minh | TCP/8443 | Không | Agent mất kết nối | Không rõ | **Gap** |
| Firewall/tunnel cross-zone | A↔B | Flow metadata | Không chắc | Có | Có | Aggregated flow logs | Không | **Partial** |
| Cloud DNS resolver | Một VPC | Có | Có | DNS transport | UDP/TCP 53 | Query logs chỉ một subset | Không | **Partial** |

Nếu khách hàng **IPv6 ở Region C** gặp timeout, **không hàng nào ở bảng đủ chứng minh path đó khỏe**. Tăng sampling của Java Zone A lên 100% vẫn không sửa **coverage gap ở edge IPv6/Region C**. Cần phép đo từ đúng nguồn/điểm vào nếu được phép và bảo mật cho phép.

### 13.3. Tính tỷ lệ bao phủ thời gian, nhưng không đánh đồng với số requests

Giả sử probe được lên lịch quan sát 30 phút, nhưng trong đó collector không ghi dữ liệu 9 phút:

\[
\text{Time coverage}=\frac{30-9}{30}=70\%.
\]

**70% time coverage** không nghĩa là 70% requests được quan sát: traffic có thể dồn vào 9 phút mất dữ liệu. Nếu outage làm collector chết, phần thiếu có khả năng chứa **nhiều lỗi hơn bình thường**. Trong báo cáo ghi riêng **scheduled time, actual observed time, request volume coverage và unknown intervals**.

### 13.4. Một dạng coverage trọng số theo population

Ba AZ có tổng 100.000 requests trong cửa sổ: zone-a 70.000, zone-b 20.000, zone-c 10.000. Instrumentation nhận được request-level outcome cho **tất cả requests của A và B**, không có dữ liệu C.

~~~text
Covered request population = 70,000 + 20,000 = 90,000
Known total population      = 100,000
Traffic-weighted coverage   = 90%
AZ count coverage           = 2 / 3 = 66.7%
~~~

Đây là hai tỷ lệ **khác nhau**. Số 90% chỉ hợp lệ nếu tổng traffic per AZ thực sự có nguồn **độc lập/đáng tin**, không phải lấy từ cùng instrumentation thiếu zone-c. Không suy error rate toàn cụm từ A+B khi outage có thể nằm hoàn toàn ở C.

### 13.5. Coverage cho negative evidence

Một loại kết luận mạnh cần có **khả năng nhìn thấy sự kiện nếu nó xảy ra**. Ví dụ muốn nói «không có TCP SYN tới backend B», hãy kiểm: capture nằm **đúng backend B**, đúng interface/netns, trong cả cửa sổ connect, BPF theo translated tuple, không có capture drops, và server/backend target không đổi giữa chừng. Nếu một điều chưa xác nhận, ghi **«SYN chưa được quan sát»**, không ghi «SYN không tồn tại».

### 13.6. Đường điều khiển khác đường dữ liệu

SLO của control plane có thể tốt trong khi data plane lỗi:

- BGP `Established` nhưng prefix route chưa được cài vào effective table cho backend.
- IPsec tunnel `UP` nhưng ESP data/translated source không match hoặc return route sai.
- Kubernetes Pod `Ready` nhưng service mesh/NetworkPolicy cross-node drop.
- DNS resolver khỏe nhưng client bị split DNS/AAAA tới một frontend chưa mở.

Probe chỉ kiểm control-plane health **không bao phủ** application dataplane. Gắn mỗi kiểm tra với **đường thực của user flow**.

## 14. Liên kết metrics, logs, traces và packets: phép join có điều kiện

Một chuỗi điều tra thường đi từ **metric báo bất thường → log chỉ nguồn/đích → trace tìm dependency → packet/counter xác nhận nơi mất tiến triển**. Không có khóa join duy nhất chạy xuyên TCP, TLS, HTTP, cloud LB và application.

### 14.1. Các khóa thường dùng

| Nguồn | Khóa kết nối có thể dùng | Hạn chế |
| --- | --- | --- |
| Application logs | `request_id`, `trace_id`, service/instance ID | Request chưa tới app sẽ không có record |
| Trace spans | Trace ID, span ID, parent ID, service, timestamp | Sampling/partial spans, context propagation |
| LB/proxy logs | Request ID, frontend/client IP, backend target, listener | L7 proxy tạo TCP connection mới, target changes |
| TCP capture | 5-tuple, TCP Seq/Ack, relative timing, TCP options | NAT/SNAT/LB đổi tuple; ports tái sử dụng sau connection close |
| Cloud flow logs | Interface ID, IP:ports, protocol, aggregation interval | Không có stream/request ID, timestamp coarse |
| DNS logs | FQDN, source resolver/client, response IP, query time | Cache hits không tạo query; resolver source có thể khác client |
| JVM/host metrics | Instance, PID/start time, node/pod, scrape time | Aggregation mất request-level identity |

**Không join chỉ trên timestamp bằng giây** nếu cùng lúc có hàng nghìn connections. Tối thiểu cần **source/dest context, target instance và một correlation key đáng tin** hoặc một controlled probe duy nhất. Với NAT/LB, 5-tuple trước và sau dịch **không bằng nhau**, nên cần mapping/target selection từ proxy/firewall logs.

### 14.2. Trace context là dữ liệu ứng dụng, không tự có ở mạng IP

W3C Trace Context thường mang header `traceparent`/`tracestate` qua HTTP khi ứng dụng/proxy truyền đúng. Packet TCP SYN **không mang Trace ID**; router/firewall cũng thường không biết request ID ở tầng HTTP nếu TLS encrypted. Khi handshake fail trước HTTP, không yêu cầu trace mới được tạo ở backend; cần **client connect timers, LB/firewall/network probes** thay thế.

Không đưa `traceparent`, baggage hoặc raw headers chứa thông tin khách hàng vào dashboard công khai. Khi backend gọi HTTP downstream, **propagation** có thể bị chặn bởi framework, sidecar, gRPC metadata hoặc policy; missing child span không tự chỉ ra downstream call không xảy ra.

### 14.3. Ghép một request qua L7 proxy

~~~text
Client request: req-7
  198.51.100.40:52510 → LB 203.0.113.20:443
  TLS frontend success

LB access log:
  request_id=req-7
  target=10.20.2.80:8443
  target_status=504 (giả định semantics của LB)

Backend TCP connection:
  10.0.1.15:46320 → 10.20.2.80:8443

Backend app log:
  request_id=req-7 (nếu propagated đúng)
  downstream_timeout=inventory
~~~

Nếu app không ghi `req-7` vì LB timeout **trước backend HTTP dispatch**, cần xem backend socket/capture, target logs và proxy. Nếu connection pool reuse giữa LB/backend, một backend TCP socket có thể mang **nhiều logical requests theo thời gian**; matching 5-tuple một mình không đủ.

### 14.4. Retry khiến một sự kiện bị đếm nhiều lần

~~~text
Logical user request: operation-42
  attempt-1 → client TCP connect timeout
  attempt-2 → LB 502
  attempt-3 → backend 200, client nhận thành công
~~~

Một client SLI có thể coi operation-42 **thành công nhưng chậm**, trong khi attempt-level counter có **2 lỗi / 3 attempts**. Không báo «66,7% users lỗi» từ attempt counter; không dùng backend success rate của attempt-3 phủ định client từng retry. Ghi **đơn vị SLO**: operation, HTTP attempt, TCP connection hay gRPC stream.

### 14.5. Kiểm điểm gãy bằng «first divergence»

~~~mermaid
flowchart TD
    A["Client báo timeout"] --> B["DNS, route và frontend identity"]
    B --> C{"LB/client TCP metric ghi connect?"}
    C -- "Không / thiếu coverage" --> D["Client capture/probe,\nDNS/IP/firewall"]
    C -- "Có" --> E{"Proxy có request ID?"}
    E -- "Không" --> F["TLS/HTTP parse/proxy logs,\nverify logging gap"]
    E -- "Có" --> G{"Backend có cùng request ID?"}
    G -- "Không" --> H["LB target/path,\npacket + backend instrumentation"]
    G -- "Có" --> I["Trace spans + backend/JVM\nrequest/dependency timings"]
    I --> J["Đối chiếu packet/flow,\nGC/queue counters và clocks"]
    D --> K["Nêu giới hạn coverage"]
    F --> K
    H --> K
    J --> K
    K --> L["Phản chứng, next safe probe,\nkhông suy absence=health"]
~~~

Các nhánh «không thấy» **không tự bằng thất bại kỹ thuật**: có thể là instrumentation gap. Cây quyết định yêu cầu **kiểm coverage trước khi quy nguyên nhân**.

### 14.6. Tạo bằng chứng đủ để người khác lặp lại

Với mỗi số liệu trích dẫn, ghi rõ:

~~~text
Source / exporter / collector version / account / region:
Vantage point / interface / network namespace / endpoint:
Population and measurement unit:
Original/translated 5-tuple or request/trace/attempt ID:
Event time and timezone; scrape/collection time; ingest lag:
Sampling decision/rate/filter, retention and downsampling:
Aggregation window, query range, dashboard step:
Coverage dimensions and known gaps:
Dropped record/packet counters, queue backpressure:
Exact read-only query/filter and its output:
What this supports; what this cannot prove:
~~~

Nếu không biết sampling policy thực, hãy ghi **UNKNOWN** thay vì mặc định «random 1%». Trong hệ thống nhiều tầng, nên giữ **evidence provenance** (ai tạo dữ liệu, cách tạo, giới hạn) ngay cạnh kết luận.

## 15. Quy trình đánh giá dữ liệu quan sát trong 15 bước

1. **Định nghĩa incident và đơn vị kết luận:** service, affected clients, IP family, transport, request vs attempt, thời gian, mã lỗi nguyên văn.
2. **Đọc topology thật:** client→DNS→LB/proxy→firewall/VPN/CNI→backend→dependency và return path; chọn các vantage points cần thiết.
3. **Chốt population và mẫu số:** tất cả requests? active sockets? packets trong một interface? all zones hay một tenant?
4. **Kiểm nguồn metric/log/trace/pcap đang bật:** không được suy data absence khi instrumentation chưa tồn tại.
5. **Đọc sampling policy và đơn vị:** head/tail, random, adaptive, rate-limit, per packet/flow/request, thresholds.
6. **Đọc thời gian thu:** scrape interval, log aggregation, decision wait, JFR/event thresholds, pcap start/end và downsampling.
7. **Đọc data pipeline health:** exporter failures, collector queue/drop, ingest lag, storage quota, sampling decisions, retention.
8. **Chuẩn hóa clocks:** timezone, wall/monotonic/uptime, NTP offset, event vs ingestion timestamps, lệch đo.
9. **Lập coverage matrix:** client/zone/node, IPv4/IPv6, TCP/UDP, frontend/backend, success/error/retry, deploy versions.
10. **Kiểm query đúng semantics:** counter resets, absent series, denominator, histogram buckets, dashboard step, label aggregation.
11. **Tính rủi ro bỏ sót:** lỗi ngắn giữa scrape, rare errors trong sample, unsupported path, packet capture drops; ghi phương pháp/giả định.
12. **Ghép các nguồn độc lập:** request ID/trace ID, NAT maps, 5-tuple, TCP Seq/Ack, LB target, instance lifecycle.
13. **Tách fact/hypothesis/unknown:** điều chắc quan sát, điều chưa đủ, điều có thể phủ định bằng probe bổ sung.
14. **Chọn phép đo bổ sung nhỏ nhất được phép:** một synthetic probe từ source lỗi, targeted log query, 5-tuple capture giới hạn, scoped trace sample.
15. **Ra quyết định và theo dõi sau thay đổi:** bảo toàn security, cost/cardinality, SLO/error budget, error/latency by domain; có rollback và documented blind spots.

### 15.1. Bảng «kiểm chất lượng dữ liệu trước khi tin»

| Kiểm tra | PASS khi | Nếu FAIL |
| --- | --- | --- |
| **Đúng time** | Query bao trùm event và ingestion lag, timezone chuẩn | Mở rộng margin, kiểm clock/retention |
| **Đúng unit** | Request vs attempt/trace/packet/flow được nêu rõ | Không tính tỷ lệ/volume khi chưa biết đơn vị |
| **Đúng scope** | IP family, region, node, policy matches incident | Tách dashboards theo failure domain |
| **Sampling rõ** | Có policy/rate và biết selection bias | Chỉ báo quan sát mẫu, không suy population |
| **Source healthy** | Collector/exporters và queues không drop bất thường | Telemetry gap có thể đi cùng incident |
| **Query đúng** | Counter reset, histogram buckets, empty denominator được xử lý | Sửa diễn giải/query theo semantics |
| **Independent corroboration** | Có ít nhất một nguồn chứng minh packet/request progression khác | Ghi uncertainty và phép đo tiếp theo |

### 15.2. Ưu tiên thông tin trước việc tăng khối lượng logs

Nếu câu hỏi là «TCP SYN tới backend B có bị drop trước server không?», một **pcap có giới hạn 5-tuple ở backend B** (nếu được phép) và firewall decision counters có giá trị hơn việc tăng sampling **mọi Java traces**. Nếu câu hỏi là «vì sao p99 HTTP tăng dù TCP không loss?», **handler spans/DB metrics/JVM GC** hữu ích hơn outer ESP capture. Nếu lỗi chỉ ở IPv6, **một probe đúng family và source network** có thể có giá trị hơn tăng số lần scrape IPv4.

## 16. Cây quyết định: không thấy lỗi là do không xảy ra hay do không nhìn thấy?

~~~mermaid
flowchart TD
    A["Dashboard/log/trace không thấy sự cố"] --> B{"Nguồn đo đã bật tại đúng chặng?"}
    B -- "Không / unknown" --> C["GAP: chưa có dữ liệu tại failure domain"]
    B -- "Có" --> D{"Đã bao phủ đúng thời gian?"}
    D -- "Không" --> E["Scrape gap, capture late,\nretention/ingestion delay"]
    D -- "Có" --> F{"Sampling/filter có thể bỏ sự kiện?"}
    F -- "Có" --> G["Xác định unit, p, bias,\nrate limiting và collector loss"]
    F -- "Không / kiểm được" --> H{"Đúng source, family, protocol,\nnode và path thực?"}
    H -- "Không" --> I["Coverage gap:\nprobe sai vantage/failure domain"]
    H -- "Có" --> J{"Query có xử lý unit/reset,\nwindow/aggregation/missing?"}
    J -- "Không" --> K["Sửa query/denominator,\nkhông thay service"]
    J -- "Có" --> L["Phép đo âm có giá trị\ntrong phạm vi đã chứng minh"]
    C --> M["Bổ sung targeted measurement\ncó quyền và giới hạn"]
    E --> M
    G --> M
    I --> M
    K --> M
    L --> N["Đối chiếu client/proxy/backend\nvà phản chứng độc lập"]
    M --> N
~~~

**Điều kiện «không có sampling» cũng cần kiểm.** Một metric counter có thể là unsampled tại exporter nhưng **sample bị mất trong collector**; một proxy log có thể được lưu 100% nhưng **không nhìn thấy traffic bị drop ở firewall trước proxy**. Chỉ khi đã xác nhận **coverage, timestamp, instrument semantics và query**, absence mới có ý nghĩa trong scope đó.

### 16.1. Bốn câu phát biểu chuẩn trong ticket

| Trạng thái | Câu mẫu |
| --- | --- |
| **Quan sát dương** | «Client pcap cho thấy ba SYN gửi tới frontend v6 nhưng không thấy SYN-ACK trong capture 14:02:10–14:02:12, không có capture drops được báo». |
| **Quan sát âm có giới hạn** | «Backend B pcap bắt đúng netns và 5-tuple từ 14:02:08–14:02:20, chưa quan sát được SYN; chưa kiểm cloud firewall before backend». |
| **Khoảng trống dữ liệu** | «Collector của node C mất 120s telemetry đúng thời điểm spike, không suy được node C có/không lỗi». |
| **Giả thuyết có phản chứng** | «Nghi ingress firewall chặn SYN trước backend; sẽ so firewall decision/counters và client→LB capture, không thay SG/ACL khi chưa xác định rule». |

### 16.2. Bảng chọn phép đo tiếp theo

| Mâu thuẫn hiện tại | Chỉ số dễ gây ngộ nhận | Phép đo bổ sung ưu tiên |
| --- | --- | --- |
| Client TCP timeout, app logs sạch | 0 errors ở Java backend | Client connect log + LB SYN/flow counters |
| 1% traces không có error | 0 spans status ERROR | Unsampled error counters + head sampling policy |
| Proxy 502 tăng, backend 5xx flat | Backend metric «healthy» | LB target logs, backend network/handler coverage |
| IPv4 probe OK, users v6 lỗi | Dashboard chỉ `ip_family=ipv4` | Probe AAAA/TCPv6/ICMPv6 từ nguồn tương đương |
| Host pcap không thấy SYN | BPF lọc client public IP | Backend NAT/LB translated tuple + netns check |
| TCP retransmission spike trên one host | Mẫu pcap offload/capture drop | Two-sided Seq/Ack + device counters/clock |
| Dashboard p99 thấp, một tenant timeout | Global p99 5m | Per-tenant/zone route numerator+denominator hoặc targeted logs |
| Cloud flow log không có record mới | Query thời điểm incident ngay lúc diễn ra | Kiểm ingest delay, aggregation và data availability |

## 17. Mười hai ca sự cố để luyện đánh giá giới hạn quan sát

### Ca A — Outage 4 giây biến mất trong cửa sổ 60 giây

**Triệu chứng:** Một nhóm clients nhận TCP connect timeout trong 4 giây sau route update. Dashboards hiển thị availability 1 phút vẫn 93–99%; người trực ca cho rằng không có outage.

**Dữ kiện:** Trong một phút có 6.000 requests với tốc độ đồng đều 100/s; tất cả 400 requests trong 4 giây lỗi; mọi request còn lại thành công. Error ratio của phút là `400/6000≈6.67%`, thấp hơn mức **100% failures** ở 4 giây đó.

**Khoanh vùng:** Đây là **temporal averaging**. Nếu dashboard chỉ có gauge scrape 60s tại trước/sau 4 giây, spike có thể bị bỏ hẳn; nếu có unsampled counter và đúng denominator, vẫn thấy tổng lỗi dù không biết chính xác thời điểm từ 60s rollup.

**Kiểm tiếp:** Client attempt logs có timestamps đủ mịn, per-second counters nếu đã tồn tại, route change event, flow/drop counters tại chặng nghi ngờ; không vội thay scrape interval toàn fleet chỉ vì cần phân tích một incident.

### Ca B — 1% head traces không thấy request lỗi hiếm

**Triệu chứng:** Khách hàng cung cấp 20 request IDs đều lỗi HTTP/503, nhưng truy vấn trace store trong cửa sổ chỉ thấy traces thành công.

**Dữ kiện:** Head sampling ngẫu nhiên độc lập theo request với \(p=0{,}01\). Xác suất không có một trong 20 lỗi xuất hiện là \(0{,}99^{20}\approx81{,}8\%\).

**Khoanh vùng:** Absence hoàn toàn **không mâu thuẫn** với khách hàng. Kiểm trace context propagation, sampler configuration, exporters và error counters. Với quyền và phạm vi phù hợp, có thể thu **targeted traces cho một test request được phép** thay vì tăng 100% tracing toàn dịch vụ.

### Ca C — Tail sampler làm tỷ lệ lỗi trong trace cao gấp nhiều lần thực tế

**Triệu chứng:** Dashboard traces có 12% status ERROR; request counter ở gateway báo khoảng 0,5% 5xx; nhóm vận hành cáo buộc metric đã «che giấu lỗi».

**Dữ kiện:** Tail policy giữ phần lớn slow/error traces nhưng chỉ giữ ít traces thành công. Denominator của trace store là **selected traces**, không phải toàn requests.

**Khoanh vùng:** Trên cùng thời gian/scope, 12% trong sampled trace có thể cao hơn nhiều so với error rate thực. Kiểm policy, decision wait, drop metrics và metric labels/status definitions. Không so **span ERROR count** trực tiếp với **HTTP request 5xx count** nếu trace chứa nhiều spans/attempts.

### Ca D — Log collector bị đứt mạng đúng lúc app bị lỗi

**Triệu chứng:** Vùng B xuất hiện khoảng 90 giây không có application ERROR log. Sau đó log trở lại; proxy error counter tăng đúng cửa sổ trống.

**Dữ kiện:** Collector queue backpressure và `dropped_log_records_total` tăng khi network giữa node và log sink mất. Một số logs có event_time cũ nhưng ingest_time sau khi đường truyền phục hồi.

**Khoanh vùng:** Đây là **missing-not-at-random**: chính outage có thể chặn telemetry. Không ghi «trong 90 giây không có 5xx» từ backend log store. Kiểm client/proxy metrics, collector health, local app stdout logs nếu còn retention và đúng quyền; đừng tự flush buffers/clear queues.

### Ca E — Cloud flow log chưa sẵn có ngay sau TCP timeout

**Triệu chứng:** Khách hàng báo TCP timeout 14:02:10; engineer truy vấn flow log lúc 14:03 không thấy record và kết luận security group không nhận SYN.

**Dữ kiện:** Dịch vụ flow logging có aggregation/ingestion delay; record của traffic 14:02 có thể chỉ xuất hiện sau 14:06 tùy pipeline.

**Khoanh vùng:** **No record yet** khác **flow chắc không tới**. Ghi query time, event window, resource ID, log status, filters và latency; khi dữ liệu sẵn, ghép với client/host capture, SG/NACL decision và translated tuple. Flow `ACCEPT` cũng không chứng minh HTTP success.

### Ca F — Packet capture bị drop khi traffic burst

**Triệu chứng:** Pcap tại 10 Gb/s cho thấy nhiều sequence gaps và Wireshark báo retransmissions; engineer báo mạng mất 20% packets.

**Dữ kiện:** tcpdump/libpcap báo capture kernel drops cao; interface NIC counters không tăng tương ứng; pcap chỉ bắt một chiều do BPF sai. Host bật GRO/GSO.

**Khoanh vùng:** Không thể suy **network loss=pcap drop percentage**. Bản thân sensor thiếu packet và có offload. Cần two-sided Seq/Ack với capture đủ capacity, interface drops, TCP kernel stats; nếu làm lại capture phải có quyền, giới hạn filters/snaplen và risk.

### Ca G — Backend logs sạch vì chỉ IPv6 SYN bị chặn ở edge

**Triệu chứng:** Client `curl -4` thành công; `curl -6` connect timeout. Backend request metrics báo 100% success và không có 5xx.

**Dữ kiện:** Backend chỉ thấy connections được LB đưa tới; firewall/edge IPv6 policy có thể drop SYN trước L7 request. Dashboard có label backend `ip_family=ipv4` dù frontend dual-stack.

**Khoanh vùng:** **Coverage gap theo IP family và chặng edge**. Probe từ client IPv6 được phép, kiểm DNS AAAA/public frontend v6, inbound rules/return path/ICMPv6; không lấy backend success rate làm bằng chứng v6 healthy.

### Ca H — Một request retry ba lần nhưng hệ thống đếm ba failure events

**Triệu chứng:** Dashboard request attempt error rate tăng 60%; users báo chỉ khoảng 2% operations không thành công.

**Dữ kiện:** SDK retries connect timeout, proxy 502, sau đó backend 200. Attempts-level logs ghi hai lỗi và một success cho một operation. Một user operation có thể hoàn tất nhưng chậm.

**Khoanh vùng:** **Mẫu số khác nhau**: attempt count không phải user operation count. Phân tách operation ID/attempt ID, per-attempt TCP path, retry budget và resulting user latency. Không kết luận 2/3 users lỗi từ 2/3 attempts lỗi.

### Ca I — Kubernetes Pod mới làm mất một phần coverage

**Triệu chứng:** Sau rolling deployment, observability dashboard của service đột ngột giảm số HTTP requests nhưng LB traffic vẫn bình thường. Một số Pods mới không có metrics.

**Dữ kiện:** Instrumentation labels hoặc scrape discovery match Pod labels/ports của release cũ, không match release mới; agents có thể thiếu RBAC/target selector hoặc metrics endpoint đổi.

**Khoanh vùng:** **Sample frame/target discovery thay đổi**, không mặc định application traffic đã giảm. Kiểm `up`/target discovery, Pod UID/start time, selected labels, exporter errors và LB counters; không xóa deploy để làm metric xanh khi chưa xác nhận services thực.

### Ca J — Request large-body timeout nhưng 60s average throughput vẫn tốt

**Triệu chứng:** Upload 4 MiB qua VPN thường bị treo, request nhỏ pass. Dashboard throughput Mbps trung bình ổn định; error logs chỉ ghi một vài HTTP 504.

**Dữ kiện:** Throughput trung bình 1 phút không cho biết PMTU/fragment drops đối với một loại packet size/flow. Một HTTP 504 có thể do application processing hoặc TCP retransmissions; sampled traces có thể không chứa upload thất bại.

**Khoanh vùng:** Phân tầng theo **request size, path, VPN/MTU và transport**. Kiểm TCP Seq/Ack, ICMP Fragmentation Needed/IPv6 PTB, MSS, proxy buffering, app handler trace. Không thay MTU hay timeout chỉ vì thấy large-body correlation.

### Ca K — P99 toàn hệ thống đẹp nhưng zone-c có tail latency thảm họa

**Triệu chứng:** Global p99 HTTP vẫn 180ms; zone-c khách hàng báo p99 10 giây. Zone-c chỉ 0,5% traffic tổng và vừa chuyển route.

**Dữ kiện:** Global p99 có thể vẫn nằm trong phần traffic khỏe vì **toàn bộ zone-c chỉ chiếm 0,5% population**. Khi p99 chọn 99th percentile của tổng, **các 0,5% chậm nhất** có thể không quyết định ngưỡng p99 nếu phần lớn requests khác nhanh (phân bố cụ thể quyết định).

**Khoanh vùng:** Cần **per-zone/request path p95/p99**, denominator và request/attempt details. Đừng trung bình p99 từng zone để tính global p99; dùng aggregate histogram buckets hoặc raw request observations có coverage.

### Ca L — Đồng hồ backend lệch khiến timeline phản chứng giả

**Triệu chứng:** Backend access log ghi thời điểm **trước** TCP SYN của client trong pcap; điều tra viên nghi load balancer replay hoặc network ghi dữ liệu sai.

**Dữ kiện:** Host backend clock đang nhanh 400ms, client clock chậm 100ms; log event_time và collector ingest_time còn bị trộn trong query.

**Khoanh vùng:** Chuẩn hóa timezone/clock offset và xác minh cùng request/TCP tuple. Không lấy timestamp raw từ nhiều hosts để suy one-way latency. Khi clocks thiếu độ tin cậy, dùng **monotonic duration trong một host**, Seq/Ack ordering và trace spans có provenance rõ; đánh dấu uncertainty thay vì tạo root cause giả.

### Tổng hợp ca thực tế

| Ca | Hiện tượng «không thấy» hoặc bị bóp méo | Loại giới hạn chính |
| --- | --- | --- |
| A | Spike ngắn thành average thấp | Aggregation/temporal resolution |
| B | Trace lỗi bị bỏ trong 1% head sampling | Random omission |
| C | Traces đã chọn quá nhiều errors | Selection bias/tail sampling |
| D | Logs biến mất khi collector network down | MNAR/telemetry pipeline gap |
| E | Flow log đến sau lúc truy vấn | Ingestion lag/flow aggregation |
| F | Pcap thiếu packets nhưng gán là network loss | Sensor drop/offload |
| G | IPv6 edge SYN không vào backend logs | Spatial/protocol coverage |
| H | User operation vs TCP/HTTP attempts | Unit/denominator mismatch |
| I | Release mới không được exporter phát hiện | Lifecycle/target coverage |
| J | Large request lỗi dù throughput avg tốt | Missing dimension/size/PMTU |
| K | Zone-c nhỏ ẩn sau global p99 | Weighted population aggregation |
| L | Clock skew đảo thứ tự sự kiện | Time normalization/provenance |

## 18. Bài thực hành chỉ đọc: kiểm một dashboard «không có lỗi»

**Bối cảnh lab giả định:** API `checkout` có ba replicas trong hai AZ. Proxy báo 60 TCP connect timeouts vào 14:02:10–14:02:14 UTC. Prometheus scrape 30 giây, dashboard hiển thị 5-minute rate; trace store giữ 1% head traces; LB flow logs đến trễ vài phút; packet capture chỉ có trên backend A. Không được thay cấu hình production hay bật full capture.

Mục tiêu không phải ép các nguồn khớp nhau, mà làm rõ **population, coverage, sampling, độ phân giải và vị trí quan sát**, sau đó chọn một phép đo có khả năng làm rõ nhất.

### 18.1. Bước 1 — Viết hợp đồng quan sát

~~~text
Incident: client TCP connect timeout
Population cần kiểm: 60 failed connection attempts (theo proxy)
Vantage: client source region R, LB frontend v4/v6, backend A/B/C
Interval: 14:02:08–14:02:20 UTC (mở rộng theo clock uncertainty)
Transport: TCP/443 client→LB, TCP/8443 LB→backend
Trace sampling: head 1% eligible requests
Metric scrape: 30s; dashboard rate window 5m
Flow log: aggregation 1m, unknown ingest delay
Packet capture: only backend A, unknown drops and NAT tuple
~~~

Chưa thể dùng pcap backend A để bác bỏ lỗi ở backend B/C; sampled server trace thường **không gồm connect timeout trước lúc root span hình thành**. Cần kiểm connection attempts và target selection theo scope thực.

### 18.2. Bước 2 — Xem chất lượng Prometheus targets

~~~promql
# Targets đang được quản lý nhưng scrape thất bại có thể hiện up=0.
up{job="checkout"}

# Có thiếu một instance đã biết trong toàn cửa sổ không?
absent_over_time(up{job="checkout",instance="checkout-b:9090"}[10m])

# Đếm số samples của một time series, KHÔNG phải HTTP requests.
count_over_time(http_requests_total{service="checkout"}[10m])
~~~

Không thấy `up=0` không đồng nghĩa tất cả Pods được scrape: target bị loại khỏi service discovery có thể **không có series `up`**. `absent_over_time` cho instance đã biết hữu ích, nhưng Pod rollout có thể đổi instance label nên cần inventory/expected targets độc lập. Query khác nhau về label matching và semantics; đọc đúng exporter/Prometheus configuration.

### 18.3. Bước 3 — So cửa sổ rate

~~~promql
# 1 phút: nhạy spike hơn nếu đủ raw samples.
sum by (availability_zone) (
  rate(http_requests_total{service="checkout",status=~"5.."}[1m])
)

# 5 phút: ổn định hơn nhưng pha loãng burst.
sum by (availability_zone) (
  rate(http_requests_total{service="checkout",status=~"5.."}[5m])
)

# Denominator theo cùng AZ và cùng window:
sum by (availability_zone) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Chỉ so nếu exporter thực sự có **status, availability_zone labels**, không mất series và cửa sổ có đủ samples. Với scrape 30s, range 1 phút rất ít điểm; reset/missing có thể gây nhiễu. Đặc biệt, TCP connect timeout **trước khi tới HTTP** có thể không làm backend `http_requests_total` tăng; cần proxy/client connect-failure counters.

### 18.4. Bước 4 — Kiểm histogram và số observations

~~~promql
# Classic histogram p99 theo AZ, nếu bucket schema hợp lệ:
histogram_quantile(
  0.99,
  sum by (availability_zone, le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)

# Request observations cùng scope để biết sample count:
sum by (availability_zone) (
  increase(http_request_duration_seconds_count{service="checkout"}[5m])
)
~~~

P99 trong AZ có **n rất nhỏ** hoặc bucket quá rộng dễ gây ngộ nhận. Histogram **completed HTTP requests** có thể không chứa TCP connect timeout chưa vào HTTP. Không so p99 backend và client nếu hai nguồn bắt đầu/dừng timer ở mốc khác nhau.

### 18.5. Bước 5 — So log event time và ingest time

SQL sau là **pseudocode theo schema giả định**, không cam kết chạy nguyên văn trên mọi log store:

~~~sql
SELECT
  service,
  availability_zone,
  COUNT(*) AS retained_records,
  MIN(event_time) AS earliest_event,
  MAX(event_time) AS latest_event,
  MAX(ingest_time - event_time) AS max_ingest_lag
FROM observability_logs
WHERE event_time >= TIMESTAMP '2026-12-08 14:02:00'
  AND event_time <  TIMESTAMP '2026-12-08 14:03:00'
GROUP BY service, availability_zone;
~~~

`COUNT(*)` chỉ đếm **logs được giữ**, không phải request volume thật. Nếu timestamps được đồng hồ khác nhau tạo, `ingest_time-event_time` có thể bị skew; không giải thích mọi độ trễ bằng mạng collector khi timezone/clock chưa kiểm.

### 18.6. Bước 6 — Đọc tracing sample policy và missing spans

~~~text
Head or tail sampler, service-specific sampling fraction?
Are failed TCP connects instrumented at client side?
Root span begins before or after DNS/TCP/TLS?
Parent sampled flags/trace context propagation?
Collector dropped spans, decision wait, late-span behavior?
Logical request ID vs each retry attempt ID?
~~~

Nếu 60 failed attempts **độc lập** được head sampled 1% và **đều eligible** tạo trace, xác suất không giữ được failed attempt nào là:

\[
(0{,}99)^{60}\approx54{,}7\%.
\]

Nhưng nếu TCP timeout xảy ra **trước khi instrumentation tạo root span**, tỷ lệ eligible có thể bằng **0 theo thiết kế**; khi đó không thể áp công thức random 1% để giải thích vắng trace.

### 18.7. Bước 7 — Kiểm pcap point, filter và drops

Trên backend được phép:

~~~bash
# Xem socket state ở đúng network namespace:
date -u -Is
ss -tn
ss -lnt

# Chỉ nếu đã có quyền capture trên đúng interface:
sudo tcpdump -ni eth0 -s 160 -c 120 \
  'tcp and host 10.0.1.15 and port 8443'
~~~

Không dùng client public IP làm BPF ở backend khi proxy tạo TCP connection mới. `ss` không lưu packet history, còn pcap chỉ bao phủ một khoảng/interface và có thể bị drops. Nếu backend A không là target của failed attempts, thu ở A không thể chứng minh lỗi không tồn tại.

### 18.8. Bước 8 — Xem cloud flow logs sau khi dữ liệu sẵn

~~~text
Exact frontend/subnet/ENI/NIC and cloud region:
Log product/version, resource coverage and permissions:
Direction and translated 5-tuple:
Aggregation window start/end:
Sampling/filters and log status:
Actual first available/ingest time:
Packet/byte count semantics:
Firewall rule, route and return path evidence:
~~~

`ACCEPT` chỉ là quyết định/quan sát của nguồn log, không bảo đảm TCP/HTTP đã hoàn tất; một `REJECT` cần ghép flow đúng direction/tuple/policy. Nếu flow logging không bật **trước** incident, không thể tạo lại logs quá khứ chỉ bằng cách bật sau đó.

### 18.9. Bước 9 — Đối chiếu với external active probes

~~~text
Probe source region / public egress IP / network:
DNS A/AAAA and client actual selected family:
TCP/443 connect, TLS SNI/CA verification, HTTP path/body:
Probe cadence (3s), jitter, timeout and missed executions:
Destination LB/frontend/backend selection:
Retries, attempt vs logical request semantics:
Result timestamps, clock sync and retention:
~~~

Probe TCP pass không chứng minh TLS/HTTP pass; HTTP 200 từ một `/health` có thể không kiểm dependency hoặc payload lớn. Probe từ cùng VPC có thể đi đường khác external users; cần nguồn tương đương **được phép**. Không quét ports hay gửi tải lớn để làm lab.

### 18.10. Bước 10 — Viết một kết luận có thể bác bỏ

> «Trong interval 14:02:10–14:02:14 UTC, proxy connection-error counter (unsampled theo cấu hình đã xác minh) tăng 60 attempts ở frontend v4. Backend request metric không tăng lỗi tương ứng vì failures xảy ra trước HTTP dispatch. Trace store head-sampled 1% không giữ failed attempt nào; điều này không phủ định proxy counter. Backend A pcap thiếu coverage nếu không biết target của failed attempts. Tiếp theo cần kiểm LB/firewall decision logs hoặc phép thử external targeted đúng client path, chưa đủ bằng chứng quy cho router hay JVM».

Kết luận nêu fact, tại sao các nguồn khác nhau và phép đo tiếp theo; nó không đòi bật 100% tracing cả fleet hay thay route theo phỏng đoán.

## 19. Bài tập tự đánh giá có lời giải và phép tính

### Bài A — Một outage ngắn bị trung bình hóa

**Đề:** Dịch vụ nhận đúng 50 requests/s trong 120 giây. Có một outage dài 6 giây làm 100% request trong khoảng đó lỗi, mọi request còn lại thành công. Tính tỷ lệ lỗi trong cửa sổ 120s và tỷ lệ lỗi tức thời trong outage.

**Lời giải:**

~~~text
Total requests       = 50 * 120 = 6,000
Failed requests      = 50 * 6   =   300
120-second error rate = 300 / 6,000 = 5%
During 6-second outage: error rate = 100%
~~~

Dashboard 2 phút báo **5%** không phủ nhận outage **100%** kéo dài 6 giây. Giả định quan trọng là traffic **đồng đều** và không có retries/queued requests làm thay đổi denominator; khi traffic không đồng đều, phải dùng số requests thật.

### Bài B — Gauge bị mất spike giữa hai scrapes

**Đề:** Scrape gauge `pending_requests` tại 14:00:00, 14:00:30, 14:01:00 đều bằng 0. Queue thực đạt 1.000 requests từ 14:00:10–14:00:14, rồi trở lại 0. Có thể kết luận peak pending=0 dựa trên samples không?

**Lời giải:** **Không.** Các measurements rời rạc không trùng 4 giây queue spike. Gauge không tích lũy số lần từng xảy ra. Nếu có một **counter** đếm số requests queued hoặc một **histogram/max-in-period** được cập nhật ở nguồn, có thể có dấu vết sau spike. Không tự đổi dashboard step 30s thành 1s khi scrape thực chỉ 30s để kỳ vọng tái tạo spike.

### Bài C — Xác suất bỏ lỡ 20 request lỗi khi head sample 1%

**Đề:** Trong cùng một population, có 20 request lỗi. Sampler độc lập, chọn mỗi request với xác suất 1%, không phụ thuộc status. Tính xác suất không có lỗi nào được giữ.

**Lời giải:**

\[
P_0=(1-0{,}01)^{20}=0{,}99^{20}\approx0{,}818.
\]

Khoảng **81,8%**. Có thể không thấy một trace lỗi nào **mặc dù các lỗi đã xảy ra**. Phép tính **không áp** nếu sampler ưu tiên ERROR (tail sampling) hoặc failed requests không tạo span.

### Bài D — 100 request lỗi nhưng 1% trace vẫn có thể trống

**Đề:** Có 100 lỗi độc lập eligible được chọn với \(p=0{,}01\). Xác suất bỏ lỡ hoàn toàn? Kỳ vọng số failed traces giữ lại?

**Lời giải:**

\[
E[N_{\mathrm{kept}}]=100\times0{,}01=1.
\]

\[
P_0=0{,}99^{100}\approx0{,}366.
\]

**Kỳ vọng 1 trace lỗi** nhưng vẫn có khoảng **36,6% khả năng không thấy trace lỗi nào**. «Expected value» không là cam kết sự kiện sẽ xuất hiện.

### Bài E — Tỷ lệ lỗi trong tail sampling không là SLO

**Đề:** Tail sampler giữ 90 failed traces và 910 success traces, nên dashboard tracing báo 9% ERROR. Một request counter có coverage được kiểm cho 200.000 requests trong cùng scope, trong đó 1.000 requests trả 5xx. Hãy xác định tỷ lệ nào có thể dùng làm SLI 5xx.

**Lời giải:**

~~~text
Trace retained error share = 90 / 1,000 = 9%
Counter HTTP 5xx share     = 1,000 / 200,000 = 0.5%
~~~

**0,5%** là tỷ lệ 5xx theo **request counter** nếu counter có instrumentation coverage đầy đủ, denominator/status đúng và không double-count retries. **9%** là phân bố của tập trace được **chọn theo tail policy**, không trực tiếp là tỷ lệ lỗi của tất cả requests.

### Bài F — Tính coverage của ba vùng

**Đề:** Vùng A xử lý 50.000 requests, vùng B 30.000, vùng C 20.000. Có request-outcome instrumentation đầy đủ ở A+B, còn C bị mất metrics. Có bao nhiêu % traffic thuộc vùng có instrument? Có bao nhiêu % AZ được instrument?

**Lời giải:**

~~~text
Known traffic total: 50,000 + 30,000 + 20,000 = 100,000
Instrumented traffic:       50,000 + 30,000 = 80,000
Traffic-weighted coverage = 80%
AZ-count coverage         = 2 / 3 ≈ 66.7%
~~~

Các tỷ lệ khác nhau; **không** suy toàn hệ thống error rate từ A+B nếu lỗi tập trung ở C. Số requests C phải được biết từ một nguồn **không phụ thuộc telemetry đã mất** để phép tính 80% có ý nghĩa.

### Bài G — Dữ liệu âm và rule of three

**Đề:** Một synthetic probe từ đúng một client network thực hiện 500 lần kết nối độc lập, tất cả success; mỗi lần có cùng xác suất thất bại. Dùng xấp xỉ rule-of-three cho upper 95% bound của tỷ lệ lỗi trong điều kiện tương đương.

**Lời giải:**

\[
p_{\mathrm{upper}}\approx\frac{3}{500}=0{,}006=0{,}6\%.
\]

Ngay cả trong assumptions Bernoulli độc lập, không thể nói «tỷ lệ lỗi=0% chắc chắn». **0,6%** là **upper bound xấp xỉ một phía 95%** cho điều kiện đo tương đương, **không bao phủ các mạng/regions khác**. Nếu 500 probes chạy tuần tự cùng connection/one path nên có tương quan, rule-of-three không áp chính xác.

### Bài H — 2% sampling thay vì 1% có đủ để bắt sự cố?

**Đề:** Có 30 failed requests eligible và head sampling độc lập với \(p=0{,}02\). Tính xác suất không bắt được request lỗi nào.

**Lời giải:**

\[
P_0=(1-0{,}02)^{30}=0{,}98^{30}\approx0{,}545.
\]

Khoảng **54,5%**, vẫn quá cao để dùng absence của sampled traces phủ định báo cáo lỗi. Để xác nhận root cause, cần nguồn khác có coverage phù hợp hoặc **targeted sample** hợp lệ; tăng sample rate tự phát có thể ảnh hưởng chi phí/tải.

### Bài I — Flow log `ACCEPT` và TCP server không có SYN-ACK

**Đề:** Cloud flow log từ backend subnet ghi TCP `ACCEPT` cho client→server port 443 trong cửa sổ một phút; client ghi connect timeout. Backend `ss -lnt` không có listener TCP/443. Kết luận «mạng đã khỏe vì flow ACCEPT» có đúng?

**Lời giải:** **Không.** `ACCEPT` chỉ cho biết traffic được ghi/cho phép ở tầng và điểm quan sát của flow log, không có server listener. Nếu SYN đến Linux host mà không listener, có thể nhận RST hoặc hành vi khác tùy host firewall; client timeout vẫn có thể do packet/return path ở chặng khác hoặc log không gắn đúng attempt. Cần host capture, route/policy/port mapping, server listener và exact tuple/time. Không tự sửa firewall khi vấn đề có thể là ứng dụng listen sai port.

### Bài J — Một packet capture có gaps có chứng minh 30% network loss?

**Đề:** Pcap có 7.000 captured packets, tool báo 3.000 capture drops theo semantics của nền tảng. Một người tính 3.000/(7.000+3.000)=30% rồi gọi đó là network packet loss. Cần sửa nhận định thế nào?

**Lời giải:** Con số 30% nếu công thức phù hợp cũng chỉ có thể phản ánh **mức mất quan sát tại sensor/capture pipeline**, không phải 30% packets mất khi truyền trên mạng; hơn nữa counters `received by filter/dropped by kernel` có thể không dùng mẫu số đơn giản đó tùy OS/libpcap. Đo network loss cần Seq/Ack hai đầu, counters ở NIC/router và capture completeness, không đánh đồng mất dữ liệu chẩn đoán với mất dữ liệu ứng dụng.

### Bài K — Tìm đúng loại dữ liệu cho DNS và TLS

**Đề:** DNS query logs ở resolver nội bộ không có record cho một external client bị HTTPS timeout. Client dùng OS DNS cache, LB terminate TLS, backend Java không có handshake logs. Chọn các nguồn kiểm tiếp và giải thích vắng log hiện tại.

**Lời giải:** Client có thể dùng **cached A/AAAA** nên resolver không nhận query mới; client dùng resolver khác cũng có thể nằm ngoài coverage. TLS handshake diễn ra **ở LB**, không ở Java backend, nên Java TLS logs trống là hợp lý. Cần client DNS answer/cache/proxy configuration, external resolver/path nếu cần, LB frontend/TLS logs và TCP connect data từ client; ghi rõ điểm quan sát. Không bật packet capture full payload hoặc ép clear DNS caches trên hệ thống thật để lấy log.

### Bài L — So sánh percentile giữa hai vùng

**Đề:** Zone-a xử lý 99.500 requests có latency dưới 200ms. Zone-c xử lý 500 requests và **mọi request mất 8 giây**. Tất cả latencies đo đầy đủ trong cùng interval. Global p99 có bắt buộc bằng 8 giây không?

**Lời giải:** **Không.** Tổng 100.000 requests; 500 slow requests là **0,5% population**. Global p99 là ngưỡng mà khoảng 99% observations không vượt quá; vì **99,5% requests** thuộc zone-a và đều dưới 200ms, global p99 nằm trong phần nhanh (**không nhất thiết đúng bằng 200ms**), trong khi zone-c p99 khoảng 8s. Muốn phản ánh vùng lỗi cần **per-zone SLI hoặc tail-focused metrics** và denominator theo vùng. Không tính global p99 bằng trung bình p99 của hai vùng.

### Bài M — Event time, ingest time và clock offset

**Đề:** Một proxy log event ở 14:02:10.000 UTC, nhưng record chỉ có trong log search lúc 14:07:00.000. Backend event tương ứng có timestamp 14:02:10.200 UTC nhưng máy backend được biết chạy nhanh hơn chuẩn 500ms. Có thể nói backend nhận packet sau proxy 200ms không?

**Lời giải:** **Không.** Log proxy xuất hiện trong search muộn do **ingestion/index latency** khoảng 4 phút 50 giây (nếu clocks dùng cho hai timestamps đó phù hợp), không nghĩa packet đi 4 phút. Nếu backend clock nhanh 500ms, thời điểm chuẩn hóa backend có thể khoảng **14:02:09.700**, còn **trước** proxy event 14:02:10.000; thứ tự đảo là dấu hiệu **chưa chắc cùng event, clock offsets sai hoặc timestamp semantics khác**, không phải negative network latency. Cần packet IDs/tuples, clock offset uncertainty và điểm tạo event.

### Bài N — Retry attempts làm lệch error budget

**Đề:** 100 user operations, mỗi operation gọi HTTP client với tối đa ba attempts. Có 10 operations phải retry; trong đó 8 thành công ở attempt thứ hai, 2 thất bại cả ba lần. Các operations còn lại thành công ngay lần đầu. Tính số attempts và tỷ lệ failed operations; giả sử mỗi attempt không thành công đều được counter là failure.

**Lời giải:**

~~~text
90 operations success at first attempt: 90 attempts, 0 failures
8 operations fail first, succeed second: 16 attempts, 8 failed attempts
2 operations fail all three attempts:   6 attempts, 6 failed attempts

Total attempts = 90 + 16 + 6 = 112
Failed attempts = 8 + 6 = 14
Attempt-level failure rate = 14/112 = 12.5%
Failed user operations = 2 of 100 = 2%
~~~

**12,5% failed attempts** và **2% failed operations** đều có thể đúng nhưng trả lời **hai câu hỏi khác nhau**. Cần dùng đúng SLO unit và tránh double-count user impact. Nếu client chỉ log final result, có thể không thấy retry failures; nếu backend chỉ đếm successful attempts, sẽ không thấy toàn bộ client errors.

## 20. Mẫu biên bản kiểm toán chứng cứ và nguyên tắc kết luận

### 20.1. Mẫu biên bản sự cố có thể tái lập

Hãy điền mẫu trước khi quy trách nhiệm cho DNS, firewall, route, VPN, TCP, TLS, proxy, JVM hoặc một service cụ thể. Không cần một file mới: nội dung có thể đặt vào incident ticket được tổ chức phê duyệt.

~~~text
Incident ID, người phụ trách, severity, thời gian + timezone:
Triệu chứng nguyên văn của client, route/method, HTTP/gRPC code:
Nguồn client/network/region/ASN, IP family, DNS resolver/answer:
Topology thực: DNS → LB/proxy → firewall/NAT/VPN/CNI → backend:
Destination public/private IP, port/protocol, source IP/port:
Before/after NAT 5-tuples; TCP socket/HTTP2 stream/request ID:
Population và đơn vị SLO: operation/request/attempt/flow/packet:
Thời gian start/end của incident và độ chính xác biết được:
Nguồn metrics (exporter/collector/storage), cloud account/namespace:
Metric type: counter/gauge/histogram/summary and unit:
Metric labels, denominator/numerator, target inventory/coverage:
Scrape interval, rule evaluation, query range và dashboard step:
Rollup/downsampling, raw retention, series gaps/restarts:
Nguồn logs, filters/rate limits, event_time vs ingest_time:
Log collector queue/backpressure/dropped records/ingest delay:
Nguồn traces, head/tail sampler, inclusion probability/decision rule:
Span coverage, propagation gaps, trace/attempt ID, missing spans:
Nguồn network flow logs, resource/interface/aggregation interval:
Flow log sampling/filters, action/status/delivery latency:
Packet capture interface/netns/VLAN, BPF, snaplen, start/end:
Packet capture drops/offload/mirroring/one- vs two-sided coverage:
Clock sync/timezone/wall vs monotonic offset và uncertainty:
Coverage matrix: zone/node/tenant/client source/IP family/protocol:
Coverage matrix: DNS/TCP/TLS/HTTP/UDP/ICMP, inbound/return path:
Telemetry nào chưa bật? Nơi nào không đủ quyền đọc?
Sampling unit/rate/bias; missingness MAR/MNAR khi biết được:
Evidence dương/âm, nguồn và timestamp của mỗi phát biểu:
Conflicting evidence và lý do khác units/scopes/time windows:
Điều đã chứng minh; điều chưa biết; giả thuyết có thể kiểm:
Phép đo bổ sung nhỏ nhất được cho phép, cost/privacy/overhead:
Thay đổi đề xuất và owner/approval, blast radius và rollback:
Sau thay đổi: SLI theo đúng population, p95/p99, error budgets:
Phản chứng còn lại, acceptance criteria, security/PII controls:
~~~

### 20.2. Bảng mức độ tin cậy của từng nguồn

Thay vì một nhãn «có logs», ghi rõ **mức đo đã được kiểm**. Bảng sau là mẫu, không phải rating mặc định cho mọi công cụ.

| Nguồn | Quan sát dương | Quan sát âm | Giới hạn nên ghi |
| --- | --- | --- | --- |
| Client connect timer | Attempt từ client thật đã timeout | Một attempt đã success | Không đại diện mọi clients/ISP; retries/timeout definition |
| Proxy HTTP access log | Có HTTP request được proxy ghi | Không có log match | Có thể connection fail trước HTTP; log filters/latency |
| Backend metrics counter | Counter tăng trong interval | Counter không tăng ở samples đang có | Missing targets, counter reset, status labels, pre-HTTP failures |
| Sampled trace | Có một request path với spans cụ thể | Không tìm thấy trace | Selection bias, missing spans, sampling probability |
| Cloud flow log | Traffic/decision recorded tại resource đó | Không có record sau window | Aggregation, sampling, delivery, wrong ENI/NIC |
| One-sided pcap | Gói/flags được ghi tại capture hook | Không thấy packet trong filter/time scope | BPF/NAT, drops, offload, interface, capture direction |
| Two-sided pcap | Có thể ghép Seq/Ack và path-specific progression | Không thấy ở một phía | Clock alignment, SPAN drops, NAT/encapsulation |
| Synthetic probe | Path/protocol từ vantage đó hoạt động hay lỗi | Probe báo success | Cadence, coverage, test payload, route, retry |

**Một nguồn độc lập không luôn tồn tại.** Ví dụ counter và log cùng một process exporter có thể cùng mất dữ liệu khi process restart; gọi chúng «hai nguồn xác nhận độc lập» sẽ quá tự tin. Độ mạnh của bằng chứng tăng khi có các nguồn ở **nhiều chặng và cơ chế thu thập khác nhau**, với timestamps/5-tuples hợp lệ.

### 20.3. Quy tắc tính mức độ khẳng định

Một kết luận được bảo vệ thường có bốn phần:

1. **Fact:** «Kết nối TCP SYN từ client X được thấy ở firewall A lúc T; firewall A ghi drop theo rule R đúng tuple».
2. **Scope:** «Chỉ kiểm IPv4/TCP/443, source X, destination Y, đường VPN 1, thời gian T±clock uncertainty».
3. **Limit:** «Chưa có pcap phía sau firewall; flow logs aggregation 1 phút; 1% trace sample không áp cho connect timeout».
4. **Next test:** «Kiểm rule effective/return path và một external probe nhỏ được phê duyệt để xác nhận trước/ sau thay đổi».

Không gắn nhãn **«root cause confirmed»** nếu chỉ có correlation trùng thời gian và nguồn đo còn thiếu coverage. «Supported hypothesis» vẫn có giá trị: nó định hướng phép thử tiếp theo, không phải giấy phép sửa firewall theo phỏng đoán.

### 20.4. Một bảng đối chiếu sự cố hoàn chỉnh

| Mốc giả định | Nguồn | Điều đo được | Kết luận hợp lệ |
| --- | --- | --- | --- |
| **14:02:10–14:02:14 UTC** | Client connect logs | 60 attempts timeout TCP/443 IPv6 | Có client-side TCP failures đúng scope |
| **14:02:15 UTC** | Backend HTTP counter | Không tăng 5xx | Không chứng minh không có lỗi TCP trước HTTP |
| **14:03:00 UTC** | Head sampled tracing 1% | Không có error trace | Absence phù hợp sampling/pre-root-span gap |
| **14:04:00 UTC** | Backend A pcap | Không thấy SYN đúng BPF | Chưa xác minh LB đã chọn A hay B; giới hạn coverage |
| **14:06:00 UTC** | Cloud flow logs | Record liên quan client v6 hiện sau ingest | Cần so correct frontend resource và action |
| **14:07:00 UTC** | LB/firewall decision logs | Rule deny v6 source CIDR khớp tuple lỗi | Có bằng chứng ở edge; cần rule owner xác minh intended access |
| **Sau phê duyệt** | External client + LB metrics | TCPv6/HTTPS thành công cho source được phép | Phải kiểm source ngoài allowlist vẫn bị policy chặn |

Timeline là **mô phỏng**, không mặc định chính xác về thứ tự/độ trễ cloud log thực. Một nguyên nhân có thể là **deny đúng thiết kế** đối với source không thuộc allowlist; không tự mở IPv6 `::/0` chỉ để đạt probe xanh. Sự tồn tại của telemetry không thay thế việc kiểm **access contract**.

### 20.5. Checklist trước khi tuyên bố sự cố đã khắc phục

- **Phạm vi được đo:** cùng client network/tenant, IP family, protocol, route, backend hoặc failure domain đã lỗi, không chỉ một healthcheck thuận tiện.
- **Mẫu số đúng:** user operations, HTTP attempts, TCP connections hay UDP datagrams được định nghĩa và tách rõ; không cộng retries thành users.
- **Độ tin cậy telemetry:** sampling policy, log loss/queue, scrape interval, time range, retention, ingest lag và target coverage đã được kiểm.
- **Chứng cứ nhiều chặng:** quan sát request/response hoặc packet progression ở đúng interface/tunnel/frontend/backend; NAT và source-preservation được tính vào.
- **Quan sát âm có kiểm soát:** những điều «không thấy» được ghi kèm BPF, window, sample probability, counters và unknowns, không diễn giải vô điều kiện.
- **SLO/latency sau sửa:** kiểm theo zone/client class/IPv4/IPv6 nếu có nhu cầu; không chỉ global average/p99.
- **Chi phí và bảo mật:** không mở trace 100%, full pcap, logs PII, high-cardinality labels hay disable rate limiting không có approval và rollback.
- **Rủi ro còn lại:** missing data intervals/unsupported protocols được nêu cho người ra quyết định; monitoring rule có chủ sở hữu và mô tả giới hạn.

### 20.6. Tổng kết: đánh giá dữ liệu trước khi đánh giá mạng

**Không có dữ liệu lỗi không đồng nghĩa mạng không lỗi.** Một sampled trace có thể không chọn request lỗi; một gauge có thể bỏ lỡ spike giữa scrapes; log collector có thể mất kết nối đúng thời điểm outage; pcap có thể bị drop tại sensor; flow log có thể chưa ingest; một backend có thể không bao phủ DNS/TCP/TLS thất bại trước khi request đến ứng dụng.

**Sampling, thời gian và coverage là ba câu hỏi độc lập.** Sampling hỏi **sự kiện nào có cơ hội xuất hiện**, chu kỳ thu/aggregation hỏi **khi nào và ở độ phân giải nào**, còn coverage hỏi **những client, IP family, protocol, site, node và chặng nào được đo**. Cần thêm **đơn vị/mẫu số, retry semantics, clock alignment, pipeline loss và phương thức query** để kết luận có thể tái lập.

Trong **NETWORK_TROUBLESHOOTING**, quy trình chẩn đoán tốt là **định nghĩa triệu chứng và population → kiểm topology/điểm đo → đọc sampling/interval/coverage → kiểm exporter/collector/drop/clock/retention → so metrics/logs/traces/pcap bằng các khóa đúng → phân biệt fact và missing evidence → chọn phép đo nhỏ nhất có thể bác bỏ giả thuyết → thay đổi có phê duyệt → đo lại đúng SLO/failure domain**. Khi chưa có bằng chứng đủ độ phủ và đúng thời điểm, **không tuyên bố hệ thống khỏe, không quy lỗi cho một router/ứng dụng cụ thể, và không đổi route, firewall, DNS hay sampling toàn hệ thống theo phỏng đoán**.
