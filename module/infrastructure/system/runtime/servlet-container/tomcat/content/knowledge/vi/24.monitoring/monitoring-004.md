# Thông lượng request, độ trễ và tỷ lệ lỗi

Một Apache Tomcat vẫn có thể khởi động thành công, `/health` trả HTTP 200 và JVM chưa hết bộ nhớ, nhưng người dùng đang chờ rất lâu khi đăng nhập hoặc liên tục gặp HTTP 503. Ngược lại, CPU tăng không nhất thiết là sự cố: đó có thể là kết quả của một chiến dịch hợp lệ với lưu lượng truy cập lớn. Để biết dịch vụ web Java thực sự hoạt động tốt hay không, cần quan sát tối thiểu **thông lượng request, phân phối độ trễ và tỷ lệ lỗi**, rồi đối chiếu chúng với khả năng chịu tải của Connector, thread pool, downstream và các hop proxy.

Bài học thuộc chương **Giám sát** của module `RUNTIME_SERVLET_CONTAINER_TOMCAT`. Trọng tâm là cách định nghĩa, đo, tổng hợp, hiển thị và cảnh báo ba chỉ số này trong một hệ thống chạy Apache Tomcat, chứ không chỉ là tìm một số trên màn hình Server Status. Ta sẽ kết hợp **JMX MBeans**, **AccessLogValve**, metrics ứng dụng (Prometheus/OpenTelemetry hoặc công cụ tương đương), logs/traces và góc nhìn của load balancer. Các ví dụ hướng tới Tomcat 11.0.x; khi dùng nhánh khác, tên thuộc tính, đơn vị và phạm vi đếm phải được kiểm chứng lại.

**Nguyên tắc cốt lõi:** chỉ số phải có hợp đồng đo rõ ràng: **đo ở đâu, đếm những request nào, bắt đầu/kết thúc khi nào, đơn vị là gì, cửa sổ thời gian bao lâu và nhãn nào được phép dùng**. Nếu không, dashboard đẹp nhưng các số không có nghĩa tương đương và rất dễ dẫn đến quyết định vận hành sai.

## 1. Ba chỉ số trả lời ba câu hỏi khác nhau

### 1.1. Thông lượng request (throughput)

**Thông lượng** là số request hoàn thành hoặc được nhận trong một đơn vị thời gian, thường thể hiện dưới dạng **requests/second (RPS)**. Hai định nghĩa cần tách:

- **Arrival rate / offered load:** số request tới ranh giới hệ thống, ví dụ CDN/LB.
- **Completion rate / served throughput:** số request đã hoàn thành ở một tầng, ví dụ Tomcat Connector.

Khi hệ thống khỏe và ổn định, hai đại lượng có thể gần nhau. Khi queue tăng, requests bị từ chối hoặc client timeout, chúng có thể lệch mạnh.

### 1.2. Độ trễ (latency)

**Độ trễ** là thời gian từ một mốc bắt đầu tới một mốc kết thúc, ví dụ từ khi edge nhận HTTP request cho tới khi edge gửi xong response. Cần phân biệt:

- Thời gian client nhìn thấy (**end-to-end user-perceived latency**).
- Thời gian proxy chờ/giao tiếp với upstream.
- Thời gian xử lý request ở Tomcat.
- Thời gian logic nghiệp vụ gọi database, cache, service.
- Thời gian tới byte đầu tiên (**TTFB**) so với thời gian hoàn tất response.

Cùng một request có thể có nhiều con số hợp lệ nếu mỗi con số đo một đoạn khác nhau.

### 1.3. Tỷ lệ lỗi (error rate)

**Tỷ lệ lỗi** là tỷ trọng request không đạt tiêu chí thành công trong tổng request thuộc phạm vi SLI. Ví dụ: tỷ lệ 5xx, tỷ lệ timeout ở edge, hoặc tỷ lệ giao dịch thanh toán thất bại. Không phải mọi HTTP 4xx đều là lỗi hệ thống, cũng không phải mọi HTTP 200 đều là giao dịch thành công.

### 1.4. Ba chỉ số phải được đọc cùng nhau

| Hiện tượng | RPS | Latency | Error rate | Gợi ý điều tra |
|---|---|---|---|---|
| Traffic tăng, dịch vụ còn khỏe | Tăng | Gần baseline | Ổn định | Kiểm tra headroom |
| Hàng đợi nghẽn | Arrival tăng, completion chững | Tăng, nhất là p95/p99 | Có thể tăng sau | Thread/executor/DB pool |
| Backend sập | Completion giảm | Có thể giảm giả do thiếu mẫu | 502/503 tăng ở LB | Health và upstream |
| Một endpoint chậm | Toàn dịch vụ có thể ít đổi | Endpoint p99 tăng | Có thể giữ 0 | Phân nhóm route |
| Retry storm | RPS tại backend tăng | Tăng | 5xx/timeout tăng | Retry/backoff và downstream |
| Lỗi xác thực do bot | RPS tăng | Có thể thấp | 401/403 tăng | Security, không mặc nhiên là outage |

Không đánh giá dịch vụ chỉ bằng một con số trung bình trên toàn cluster.

## 2. Xác định phạm vi đo: client → edge → Tomcat → ứng dụng

### 2.1. Các mốc đo khác nhau

```mermaid
flowchart LR
    C[Client] --> E[CDN / WAF]
    E --> L[Load balancer]
    L --> P[Reverse proxy]
    P --> T[Tomcat Connector]
    T --> F[Filter / Servlet]
    F --> D[DB / cache / API]
    D --> F
    F --> T
    T --> P
    P --> L
    L --> C
```

Khi client thấy lỗi 504 từ gateway, Tomcat có thể **chưa bao giờ nhận được request**. Khi Tomcat trả 500 nhưng proxy tự thay response, mã lỗi public có thể khác mã mà ứng dụng nhìn thấy. Khi client mất kết nối và retry, backend có thể đã thực hiện công việc dù client chưa nhận kết quả.

### 2.2. Ba điểm nhìn nên triển khai

| Điểm đo | Phạm vi đếm | Thế mạnh | Không thấy |
|---|---|---|---|
| **CDN/LB/edge** | Request và kết quả ở gần người dùng | 502/504, reject trước Tomcat, end-to-end theo edge | Chi tiết Java method/SQL |
| **Tomcat Connector/AccessLog** | Request đã đến instance | Cấu hình Connector, mã response, processing time | Request bị edge chặn, thời gian ở mạng trước Connector |
| **Ứng dụng/trace** | Route/giao dịch được instrument | Route, business result, downstream spans | Lỗi trước khi vào ứng dụng, TCP/TLS ngoài Tomcat |

Nên đặt **SLI trải nghiệm khách hàng** ở điểm đo sát người dùng (thường edge), rồi dùng Tomcat và ứng dụng để chẩn đoán nguyên nhân.

### 2.3. Cùng tên “request” nhưng khác mẫu số

Một dashboard có thể đếm:

- HTTP 200 ở edge trong một phút.
- Request hoàn thành tại Connector 8080.
- Các lần gọi Controller `GET /orders/{id}`.
- HTTP request được gửi lại bởi client retry.
- Internal health probes, synthetic checks.
- WebSocket HTTP Upgrade 101.
- HTTP/2 streams trên cùng một TCP connection.

Không lấy số đếm từ những nguồn khác nhau rồi tính tỷ lệ mà chưa thống nhất **population**.

### 2.4. Quy ước SLI nên ghi thành tài liệu

Ví dụ hợp đồng SLI:

```text
Service: orders-api
Source: public HTTPS load balancer
Request population: customer HTTP API requests
Exclude: /health/live, /health/ready, internal metrics endpoints
Window: rolling 5m for operations; 28d for SLO
Latency: edge request start -> edge response completion
Availability failure: HTTP 5xx + gateway timeout + selected network failures
Route label: normalized route template, not raw URI
Unit: requests/second, seconds, fraction (0..1)
```

Các dòng trên là **lựa chọn thiết kế minh họa**, không phải default Tomcat. Mỗi tổ chức cần quyết định chính xác có tính 429, 499/client abort, timeout, cancelled request và 4xx nghiệp vụ vào SLO hay không.

## 3. Toán học của throughput

### 3.1. Từ counter sang RPS

Giả sử metric tăng đơn điệu `requests_total` ghi số request **đã hoàn thành**. Với một khoảng thời gian:

\[
\mathrm{RPS}=\frac{N(t_2)-N(t_1)}{t_2-t_1}
\]

Ví dụ:

```text
12:00:00  requests_total = 120000
12:01:00  requests_total = 126000

Delta       = 6000 completed requests
Time window = 60 seconds
RPS         = 100 requests/second
```

Cần phân biệt **counter** với **gauge**: `requestCount`/`requests_total` là bộ đếm tích lũy; `currentThreadsBusy` là gauge tại một thời điểm. Không dùng `rate()` cho gauge threads.

### 3.2. Prometheus `rate()` và `increase()`

Khi một exporter đã expose counter:

```promql
# Ví dụ metric do ứng dụng/collector tự cung cấp:
rate(http_requests_total[5m])

# Requests/second toàn service nhiều instances:
sum(rate(http_requests_total{service="orders"}[5m]))

# Số request tăng trong 5 phút (ước lượng có xử lý missing scrapes):
sum(increase(http_requests_total{service="orders"}[5m]))
```

**`http_requests_total` là tên metric minh họa**, không phải MBean hoặc metric có sẵn mặc định của Tomcat. Phải kiểm tra exporter/instrumentation thực tế.

`rate()` xử lý các lần counter reset thường gặp khi process restart. Theo tài liệu Prometheus, áp `rate()` lên **từng series trước** rồi mới `sum()` để không làm mất thông tin reset của từng instance.

### 3.3. RPS trung bình không phản ánh đỉnh

Nếu một phút đầu có 20 RPS, 10 giây tiếp theo tăng 3.000 RPS và sau đó traffic giảm, lấy average 15 phút có thể che mất burst gây nghẽn.

Nên xem:

- RPS theo các cửa sổ ngắn (1–5 phút) và dài (30–60 phút).
- Max arrival rate theo các bucket có độ phân giải phù hợp.
- Theo node/zone và theo route.
- Concurrency, connection backlog và rejection trong burst.
- Traffic patterns theo giờ/ngày, event đặc biệt.

Một cửa sổ quá ngắn có thể nhiễu; một cửa sổ quá dài có thể phát hiện sự cố quá muộn.

### 3.4. Đếm request hay đếm người dùng?

`100 RPS` có thể đến từ 100 người mỗi người gửi 1 request/giây, hoặc một bot gửi 100 request/giây. RPS **không** bằng số người dùng đang hoạt động, số login, số order hoặc số business transaction.

Hãy tạo metric nghiệp vụ riêng như `orders_created_total` nếu cần theo dõi số giao dịch hoàn tất. Retry có thể làm RPS tăng mà số order thực không tăng.

### 3.5. Little's Law — mối quan hệ với concurrency

Trong hệ thống ổn định với đơn vị và ranh giới đo nhất quán:

\[
L \approx \lambda W
\]

Trong đó:

- `L`: số request đang ở trong hệ thống trung bình.
- `λ`: throughput hoàn thành (request/giây) trong trạng thái ổn định.
- `W`: thời gian request ở trong hệ thống (giây).

Ví dụ khi phục vụ 200 RPS với mean time 0,05 giây, concurrency trung bình xấp xỉ **10 request**. Nếu latency tăng thành 0,5 giây ở cùng throughput, concurrency xấp xỉ **100 request**.

**Không áp máy móc** cho một hệ thống đang nghẽn/không ổn định, một queue nằm ngoài phạm vi đo, hoặc WebSocket connections kéo dài hàng giờ. Với hệ thống có nhiều giai đoạn, chọn phạm vi `L` và `W` tương ứng.

## 4. Độ trễ: chọn đúng điểm bắt đầu và kết thúc

### 4.1. Một request có thể có nhiều khoảng thời gian

```text
t0  Client bắt đầu gửi request
    |
    +---- DNS/TCP/TLS (nếu cần)
    |
t1  Edge nhận request
    |
    +---- Edge queue, WAF, routing
    |
t2  Tomcat bắt đầu xử lý request
    |
    +---- Filter, Servlet, DB/service calls, response writing
    |
t3  Tomcat commit response / byte đầu sẵn sàng
    |
t4  Tomcat hoàn thành xử lý/response
    |
t5  Edge gửi xong response
    |
t6  Client nhận xong response
```

Mỗi công cụ có thể gọi một khoảng trong sơ đồ là “latency”:

- Client end-to-end: `t6 - t0`.
- Edge request duration: gần `t5 - t1`.
- Tomcat processing time: khoảng thời gian Tomcat đo theo request lifecycle.
- Time until response commit: gần `t3 - t2`.
- Một span nghiệp vụ: ví dụ thời gian `OrderService.placeOrder()`.

Không so trực tiếp thời gian JVM method 20 ms với 95th percentile client 400 ms rồi kết luận “phần còn lại là lỗi mạng”; còn có proxy queue, SSL, payload size, backpressure và các giai đoạn không được instrument.

### 4.2. TTFB và total latency

**Time to first byte (TTFB)** hữu ích cho tác vụ render/stream: người dùng có thể thấy byte đầu nhanh nhưng tiếp tục chờ rất lâu để tải hết response.

Ví dụ:

```text
Response A: TTFB  20 ms, full response 2500 ms
Response B: TTFB 300 ms, full response  350 ms
```

Response A nhanh ở byte đầu nhưng có thể chậm hơn nhiều về thời gian hoàn tất. Vì vậy dashboard có streaming/download cần cả hai.

### 4.3. Dữ liệu duration nên dùng đơn vị chuẩn

Khi tạo histogram bằng Prometheus, ưu tiên **giây**:

```text
0.005  = 5 ms
0.050  = 50 ms
0.300  = 300 ms
1.000  = 1 s
```

Tomcat AccessLogValve lại có token dùng **microseconds, milliseconds và seconds**. Khi chuyển từ log sang metric cần đổi đơn vị chính xác, chẳng hạn `125000 µs = 0,125 s`.

### 4.4. Đo bằng đồng hồ monotonic trong Java

Nếu instrument thời gian bên trong một Servlet synchronous, nên dùng `System.nanoTime()` thay vì lấy chênh lệch wall-clock:

```java
long startNanos = System.nanoTime();
try {
    executeRequestWork();
} finally {
    long elapsedNanos = System.nanoTime() - startNanos;
    double seconds = elapsedNanos / 1_000_000_000.0;

    // Ghi histogram qua thư viện metrics đã được chuẩn hóa.
    // Ví dụ: requestDuration.record(seconds);
}
```

Đây là **đo một đoạn mã cụ thể**, không mặc nhiên bằng toàn bộ HTTP request latency. Nếu dùng Servlet async, callback này có thể kết thúc **trước khi response thực sự hoàn thành**; cần instrument lifecycle hoàn tất của async request hoặc dùng instrumentation có hỗ trợ tương ứng.

## 5. Vì sao mean chưa đủ: p50, p95 và p99

### 5.1. Trường hợp trung bình đánh lừa

Giả sử 100 request:

- 99 request hoàn thành trong 50 ms.
- 1 request hoàn thành trong 5.000 ms.

Mean:

\[
\frac{99\times50 + 1\times5000}{100}=99{,}5\text{ ms}
\]

Mean gần 100 ms nghe có vẻ tốt, nhưng một người dùng đã phải chờ **5 giây**. Phân phối độ trễ, đặc biệt tail latency, giúp phát hiện điều đó.

### 5.2. Các percentile là gì?

| Chỉ số | Cách diễn giải |
|---|---|
| p50 | 50% request có duration không vượt quá ngưỡng này |
| p90 | 90% request có duration không vượt quá ngưỡng |
| p95 | 95% request có duration không vượt quá ngưỡng |
| p99 | 99% request có duration không vượt quá ngưỡng |
| max | Request chậm nhất trong tập đo |
| mean | Tổng duration / số request |

Percentile là thống kê của **tập request trong một cửa sổ**, không phải giá trị một request đơn lẻ. Với volume rất thấp, p99 có thể bất ổn; dashboard cần hiển thị count/sample size bên cạnh.

### 5.3. Không lấy trung bình p95 của các node

Giả sử node A và B có tải khác nhau. Phép tính:

```text
(p95_node_A + p95_node_B) / 2
```

**không** cho p95 toàn dịch vụ. Percentile không cộng gộp tuyến tính, vì mỗi node có phân phối và số request riêng.

Để lấy p95 toàn service, nên dùng histogram buckets đã tổng hợp (hoặc giải pháp phân phối thống kê có tính hợp nhất được), rồi tính percentile sau khi gộp.

### 5.4. Histogram vs Summary

| Cách đo | Thế mạnh | Hạn chế |
|---|---|---|
| **Classic histogram** | Cộng các bucket giữa nodes/routes; tính quantile bằng PromQL | Sai số theo độ rộng bucket, nhiều time series |
| **Native histogram** | Gộp phân phối linh hoạt và cấu hình resolution | Phụ thuộc hỗ trợ của client/collector/backend |
| **Summary tính quantile tại client** | Có thể lấy quantile theo một cửa sổ local | Không cộng p95 giữa nhiều instances |
| **Access log từng request** | Có duration nguyên bản để phân tích offline | Chi phí lưu/ingest, phải parse và kiểm soát PII |
| **JMX processingTime/requestCount** | Mean đơn giản với overhead thấp | Không cho biết p95/p99 |

Cần xác định công cụ metrics đang dùng classic hay native histogram; các ví dụ PromQL ở bài này sẽ **ghi rõ loại**.

### 5.5. Chọn buckets theo SLO

Nếu latency SLO là 99% request dưới 300 ms, classic histogram cần bucket đủ gần `0.300` giây. Ví dụ minh họa:

```text
le=0.010
le=0.025
le=0.050
le=0.100
le=0.200
le=0.300
le=0.500
le=1.000
le=2.500
le=5.000
le=+Inf
```

Nhiều buckets tăng cardinality và chi phí lưu metrics. Chọn khoảng bao phủ thực tế route và mục tiêu SLO, tránh thêm hàng trăm bucket chỉ để có độ chính xác rất nhỏ mà không ai sử dụng.

## 6. Định nghĩa tỷ lệ lỗi đúng theo người dùng

### 6.1. HTTP status classes

| Status | Ý nghĩa tổng quát | Có tính vào lỗi của service không? |
|---|---|---|
| 2xx | Thành công HTTP | Thường có, trừ khi payload báo lỗi nghiệp vụ |
| 3xx | Chuyển hướng | Thường không phải outage, nhưng redirect loop là lỗi trải nghiệm |
| 400 | Request sai theo contract | Thường không tính availability 5xx |
| 401 / 403 | Không xác thực/không đủ quyền | Thường là hành vi đúng; có thể là sự cố auth nếu tăng bất thường |
| 404 | Tài nguyên không có | Có thể là bình thường hoặc lỗi routing/deploy |
| 408 / 499 tương đương ở proxy | Timeout/client closed | Phải định nghĩa theo điểm quan sát, không đồng nhất |
| 429 | Rate limit | Có thể là đáp ứng policy đúng hoặc dịch vụ đang quá tải |
| 500 | Lỗi server không mong đợi | Thường tính lỗi |
| 502 / 503 / 504 | Gateway failure, unavailable, timeout | Thường tính lỗi ở edge |

`499` không phải mã status chuẩn do Tomcat luôn phát; một số proxy (chẳng hạn Nginx) dùng nó trong access log để mô tả client đóng kết nối. Không cộng 499 vào 5xx theo cách tùy tiện.

### 6.2. Công thức tỷ lệ lỗi

Với cùng tập request, cùng cửa sổ:

\[
\mathrm{ErrorRate}=\frac{N_{\mathrm{bad}}}{N_{\mathrm{eligible}}}
\]

Ví dụ trong 5 phút:

```text
Eligible requests  = 50,000
5xx at public edge = 200
Error rate          = 200 / 50,000 = 0.004 = 0.4%
Success fraction    = 99.6%
```

Không trộn 200 lỗi tại CDN với 48.000 request hoàn thành ở Tomcat rồi coi đó là một tỷ lệ hợp lệ: hai con số có thể có phạm vi, retry và điểm quan sát khác nhau.

### 6.3. 4xx không phải mặc nhiên là lỗi máy chủ

Một API dùng authentication chuẩn có thể trả nhiều 401 cho client thiếu token. Nếu đem toàn bộ 4xx tính vào outage, dashboard có thể báo lỗi do bot scan thay vì sự cố production.

Ngược lại, 404 tăng sau khi deploy có thể báo route mapping/WAR bị hỏng. Hãy theo dõi **4xx theo status riêng** như dấu hiệu vận hành, dù availability SLI chính chỉ tính selected 5xx.

### 6.4. HTTP 200 vẫn có thể là thất bại nghiệp vụ

Một API trả 200 với payload:

```json
{"ok": false, "errorCode": "PAYMENT_PROVIDER_TIMEOUT"}
```

về mặt HTTP là 2xx nhưng giao dịch đã thất bại. Với flow quan trọng như đặt hàng/thanh toán, cần SLI theo **business outcome**: tỷ lệ hoàn tất giao dịch, thời gian từ đầu đến cuối flow, timeout và duplicate.

Không dùng một SLI dựa vào HTTP status làm thay thế toàn bộ việc theo dõi correctness.

### 6.5. “Lỗi trong Tomcat” khác “lỗi người dùng thấy”

Ví dụ:

```text
Client -> CDN -> Nginx -> Tomcat
          |
          +-> Nginx không kết nối được Tomcat
              -> Client thấy 502
              -> Tomcat requestCount không tăng
```

Khi đó error rate từ `GlobalRequestProcessor.errorCount / requestCount` có thể **bằng 0** trong khi public outage rất nghiêm trọng. Vì vậy phải đo cả edge-facing error rate và backend diagnostics.

## 7. Chỉ số JMX của Tomcat: hiểu đúng GlobalRequestProcessor

### 7.1. Tomcat có sẵn những số nào?

Tomcat đăng ký JMX MBeans; tại domain Catalina, một nhóm quan trọng là `GlobalRequestProcessor` theo Connector. Tên thường có dạng tương tự:

```text
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"
```

Đây là **minh họa ObjectName**. Tên chính xác có thể khác theo protocol, port, address binding, phiên bản hoặc cấu hình. Hãy truy vấn các ObjectName hiện có thay vì hardcode một cái chưa kiểm chứng.

### 7.2. Các attribute chính

| Attribute JMX | Loại thông tin | Diễn giải |
|---|---|---|
| `requestCount` | Counter | Tổng request đã được processor đếm |
| `errorCount` | Counter | Tổng response lỗi theo quy tắc Tomcat, **không chỉ 5xx** |
| `processingTime` | Counter duration | Tổng thời gian xử lý các request, dùng để tính mean theo delta |
| `maxTime` | Maximum | Thời gian xử lý request lớn nhất từ khi thống kê bắt đầu/reset |
| `bytesReceived` | Counter | Tổng byte đã nhận |
| `bytesSent` | Counter | Tổng byte đã gửi |

Theo mã xử lý `org.apache.coyote.RequestInfo` của Tomcat, `errorCount` được tăng khi HTTP response status **từ 400 trở lên**; điều này đặc biệt quan trọng khi chọn metric để làm availability SLO.

`RequestGroupInfo` gom số liệu từ các request processors. Có thể reset các counters, nên việc suy ra rate phải xử lý cả reset do restart và reset hành chính.

### 7.3. Dùng counter để tính thông lượng

Giả sử tại một Connector:

```text
t1: requestCount = 150000
t2: requestCount = 156000
t2 - t1 = 60 seconds
RPS = 6000 / 60 = 100
```

Với nhiều Connectors, phải xác định liệu cùng một traffic có thể qua nhiều Connector trong cùng service hay không. Khi tổng hợp, tránh **double count** (ví dụ vừa AJP vừa HTTP nhận request từ hai hop của cùng một đường đi) và phân biệt metrics của connector phục vụ request public với connector admin/health.

### 7.4. Dùng processingTime để tính mean có trọng số

Nếu `processingTime` cộng dồn thời gian xử lý theo **milliseconds** và `requestCount` là request đã xử lý:

\[
\mathrm{MeanLatency}_{\mathrm{window}} =
\frac{\Delta\,\mathrm{processingTime}}{\Delta\,\mathrm{requestCount}}
\]

Ví dụ:

```text
processingTime delta = 300,000 ms
requestCount delta   = 6,000 requests
mean processing time = 50 ms/request
```

Đây là **trung bình của request đã được Tomcat thống kê trong khoảng**, không phải percentile hay thời gian client end-to-end. Khi delta count bằng 0, phép chia không có nghĩa; dashboard phải thể hiện no-data thay vì 0 ms giả.

Nếu exporter chuyển unit sang seconds, áp công thức tương ứng. Không nhìn tên metric exporter rồi tự nhân/chia 1.000 mà chưa xác minh unit.

### 7.5. Không dùng maxTime thay cho p99

`maxTime` là giá trị max tích lũy từ lần reset của bộ thống kê, không phải p99 trong 5 phút. Một outlier xảy ra ba ngày trước có thể giữ maxTime rất cao dù hôm nay hệ thống đã ổn.

Muốn p95/p99 theo cửa sổ thời gian, cần histogram/trace/access log từng request hoặc công cụ tổng hợp phân phối, không thể suy chúng từ tổng, số lượng và maximum.

### 7.6. Không dùng errorCount làm 5xx SLO

Vì errorCount của RequestInfo tăng với status `>=400`, tỷ lệ:

```text
GlobalRequestProcessor.errorCount / requestCount
```

là **tỷ lệ response 4xx + 5xx** theo phạm vi và semantics của Tomcat, không phải tỷ lệ 5xx công khai. Nên dùng số đếm theo status từ edge/access log hoặc metrics ứng dụng để tính 5xx/availability đúng.

## 8. ThreadPool, Executor và saturation: những tín hiệu liên quan

### 8.1. ThreadPool MBeans

Tomcat cung cấp nhóm MBean `ThreadPool` và thông tin Connector trong trang Server Status, có thể gồm:

- `currentThreadCount`.
- `currentThreadsBusy`.
- `maxThreads`.
- `connectionCount` (tùy endpoint và cách đếm).
- Các chỉ số khác theo NIO/NIO2 hoặc executor.

Ví dụ ObjectName có thể là:

```text
Catalina:type=ThreadPool,name="http-nio-8080"
```

Phải kiểm tra instance thực tế để biết tên và attribute nào tồn tại.

### 8.2. Vì sao thread busy ảnh hưởng latency?

Với request synchronous, một thread có thể bận trong suốt thời gian Servlet xử lý. Khi số thread bận đạt mức trần, request tiếp theo phải chờ hoặc bị từ chối theo cơ chế connection/queue/OS.

Tomcat HTTP Connector Reference mô tả `maxThreads`, `maxConnections` và `acceptCount` có quan hệ với request thread, connection limit và OS listen queue. Đừng coi một chỉ số threads tự chứng minh nơi queue đang nằm.

### 8.3. Executor và virtual threads cần xem riêng

Nếu Connector dùng shared Executor, thuộc tính `maxThreads` của Connector không còn trực tiếp điều khiển pool như khi dùng thread pool riêng; Tomcat có thể báo giá trị `-1` qua JMX cho thuộc tính không dùng. Một số môi trường có virtual threads.

Khi đó hãy theo dõi **Executor thực tế** và resource limits tương ứng thay vì kết luận `maxThreads=-1` nghĩa là vô hạn hoặc lỗi metric.

### 8.4. Saturation không đồng nghĩa CPU 100%

Một instance có thể bị nghẽn khi:

- Database connection pool hết slot.
- Downstream service timeout.
- Executor queue dài.
- Disk I/O/GC pause lớn.
- Lock contention.
- Hàng đợi ở LB/Ingress đầy.

CPU có thể thấp nhưng p99 rất cao. Cần kết hợp metric hệ điều hành, JVM/GC, JDBC pool, outbound HTTP client và distributed traces.

## 9. AccessLogValve: đo status và duration từng request

### 9.1. Các pattern token chính xác trong Tomcat 11

Apache Tomcat 11 AccessLogValve hỗ trợ:

| Token | Dữ liệu | Đơn vị |
|---|---|---|
| `%s` | HTTP status code | Số nguyên |
| `%m` | HTTP method | Chuỗi |
| `%U` | URL path (không gồm query) | Chuỗi |
| `%a` | Remote address theo request/trust config | Chuỗi |
| `%D` | Thời gian xử lý request | **microseconds (µs)** |
| `%T` | Thời gian xử lý request | **seconds** |
| `%{ms}T` | Thời gian xử lý theo đơn vị tùy chọn | **milliseconds** |
| `%F` | Thời gian đến khi response được commit | **milliseconds** |
| `%B` | Bytes gửi đi, không tính HTTP headers | Bytes |
| `%{begin:...}t` | Mốc thời gian bắt đầu có format chỉ định | Time |
| `%X` | Trạng thái connection khi response hoàn tất | X / + / - |

**Bẫy theo phiên bản:** Tomcat 9 dùng `%D` theo milliseconds; từ Tomcat 10 trở đi nó được đưa về **microseconds**. Nếu parser log vẫn nghĩ `%D` là ms sau nâng cấp, dashboard latency sẽ lệch **1.000 lần**.

### 9.2. Cấu hình AccessLogValve cho latency

Ví dụ thêm vào `Host` trong `$CATALINA_BASE/conf/server.xml`:

```xml
<Host name="localhost" appBase="webapps">
    <Valve className="org.apache.catalina.valves.AccessLogValve"
           directory="logs"
           prefix="localhost_access_log"
           suffix=".txt"
           rotatable="true"
           requestAttributesEnabled="true"
           pattern="%{begin:yyyy-MM-dd'T'HH:mm:ss.SSSXXX}t %a %m %U %s %{ms}T %F %B %X" />
</Host>
```

Đây là **fragment minh họa**, không phải một Host hoàn chỉnh có thể dùng thay file hiện tại. Các timestamp pattern tuân theo format được Tomcat hỗ trợ; cần thử ở runtime vì timezone/configuration có thể khác. Với môi trường đã có AccessLogValve, chỉnh chính Valve đó thay vì thêm một cái khác gây duplicate.

Nếu upstream có `RemoteIpValve`, `requestAttributesEnabled=true` cho AccessLogValve giúp dùng thuộc tính client đã được xử lý khi RemoteIpValve cũng ghi chúng, với trust boundary đúng. Không tự lấy phần tử đầu tiên của raw `X-Forwarded-For` để làm dữ liệu bảo mật.

### 9.3. Ví dụ đọc một dòng

Nếu output (minh họa) là:

```text
2026-11-28T13:22:00.200+07:00 203.0.113.42 GET /orders/123 200 125 35 2048 +
```

Với pattern ở trên:

- `status=200`.
- `duration=125 ms` (vì dùng `%{ms}T`).
- `time_to_commit=35 ms` (`%F`).
- `body_bytes_sent=2048` (`%B`).
- `connection_status=+` có thể tiếp tục keep-alive.

Không lấy giá trị `125` rồi gán đơn vị **µs** trong trường hợp đã chủ động chọn `%{ms}T`. Tên trường log pipeline nên kèm unit hoặc chuyển sang seconds chuẩn trước khi tạo metric.

### 9.4. Nếu sử dụng `%D` thay vì `%{ms}T`

Ví dụ:

```text
%D = 125000
```

trong Tomcat 11 tương đương **125.000 microseconds = 125 milliseconds = 0,125 seconds**.

Khi cần duration chi tiết hơn mức ms, dùng `%D` và convert. Với hệ thống nhiều Tomcat 9/10/11, tốt nhất chuẩn hóa unit ở parser theo version hoặc dùng pattern `%{ms}T` được hỗ trợ ở nhánh tương ứng đã kiểm chứng.

### 9.5. `%F` là commit time, không bảo đảm trùng browser TTFB

Tomcat định nghĩa `%F` là **thời gian đến lúc commit response** ở tầng container. Nó rất hữu ích để xác định khi nào header/byte đầu được bắt đầu phát từ Tomcat, nhưng còn buffering, proxy, mạng và client. Đừng quảng bá `%F` là “TTFB người dùng nhìn thấy” nếu chưa có phép đo phía ngoài.

### 9.6. Khi nào dùng `JsonAccessLogValve`?

Tomcat hỗ trợ `JsonAccessLogValve` để ghi các trường được chọn ở dạng JSON, giảm rủi ro parse lỗi whitespace và hỗ trợ ingest có cấu trúc.

Ưu điểm: dùng các field duration/status được định nghĩa rõ và dễ map sang metric. Nhược điểm: cần xác nhận key/kiểu dữ liệu đúng phiên bản, tránh đưa raw URL, headers và session/cookie vào log ngoài nhu cầu.

Đừng vừa bật AccessLogValve text vừa bật JsonAccessLogValve trên cùng traffic nếu collector sẽ đếm cả hai mà không deduplicate.

## 10. Prometheus hoặc OpenTelemetry: tạo request metrics theo status và route

### 10.1. Tomcat JMX không tự có full request histogram

JMX GlobalRequestProcessor cho counter request/error, total processing time và max; nó **không phải** một bộ histogram latency phân theo status/route.

Muốn tính p95/p99 theo API endpoint và tỷ lệ 5xx chính xác, thường cần:

- Instrument ứng dụng/framework bằng Micrometer, OpenTelemetry Metrics hoặc thư viện tương đương.
- Thu thập metric có sẵn tại reverse proxy/ingress nếu chúng expose histogram/request counters.
- Parse access logs thành metrics, với quy tắc sampling và độ trễ ingest rõ ràng.
- Kết hợp tracing để điều tra request cụ thể.

Không bắt buộc mọi hệ thống phải dùng Prometheus. Các khái niệm counter, histogram, SLI và cardinality vẫn áp dụng với telemetry stack khác.

### 10.2. Bộ metric minh họa do ta tự thiết kế

```text
http_requests_total{
    service="orders",
    method="GET",
    route="/orders/{id}",
    status="200",
    instance="tomcat-a"
}

http_request_duration_seconds_bucket{
    service="orders",
    route="/orders/{id}",
    method="GET",
    le="0.3",
    instance="tomcat-a"
}

http_request_duration_seconds_sum{...}
http_request_duration_seconds_count{...}
```

**Đây là tên và schema ví dụ**, không khẳng định Tomcat hoặc exporter cài sẵn sinh đúng các metric này. Trong framework tự instrument, có thể dùng tên khác; trước khi copy PromQL phải xem output thực tế của `/metrics` hoặc exporter.

### 10.3. Route label phải là template, không phải path thật

Sai:

```text
route="/orders/123"
route="/orders/124"
route="/users/987/profile"
```

Mỗi ID tạo một time series; hệ thống metric có thể nổ cardinality và vô tình lưu dữ liệu cá nhân.

Đúng:

```text
route="/orders/{id}"
route="/users/{id}/profile"
```

Tốt nhất lấy route template từ router/framework thay vì viết regex tùy tiện trên URL raw. Các request không match route có thể gom vào một giá trị ổn định như `"UNKNOWN"`/`"NOT_FOUND"` theo contract. Không dùng query string, session ID, email, IP client hay exception message làm label.

### 10.4. Counter vs histogram vs gauge

| Loại | Ví dụ | Cách query |
|---|---|---|
| Counter | `http_requests_total`, `http_5xx_total` | `rate()`, `increase()` |
| Histogram (classic) | `http_request_duration_seconds_bucket` | `rate(bucket)` rồi `histogram_quantile()` |
| Histogram (native) | `http_request_duration_seconds` | `rate(histogram)` rồi aggregate/quantile |
| Gauge | `tomcat_threads_busy`, `inflight_requests` | Giá trị hiện tại, `avg_over_time()` khi cần |
| Event log/trace | Một request exception | Truy vấn/trace, không tự thay histogram |

Không dùng `rate()` cho gauge, không tính mean bằng trung bình các per-node quantiles.

## 11. PromQL thực tế: RPS, 5xx, mean và p95

### 11.1. Ví dụ metric được tạo bởi instrumentation

Để ví dụ đơn giản, giả định ta có:

```text
http_requests_total{service, instance, method, route, status}
http_request_duration_seconds_bucket{service, instance, method, route, le}
http_request_duration_seconds_sum{service, instance, method, route}
http_request_duration_seconds_count{service, instance, method, route}
```

Các câu query dưới đây chỉ dùng được khi **đúng tên/labels này tồn tại** và metric được cập nhật cho mỗi request đã hoàn thành.

### 11.2. Throughput toàn service

```promql
sum(
  rate(http_requests_total{service="orders"}[5m])
)
```

Đây là **completed RPS theo instrumentation**. Nếu tính request đến edge, thay bằng counter của ingress với cùng hợp đồng đo.

### 11.3. Throughput theo route

```promql
sum by (method, route) (
  rate(http_requests_total{service="orders"}[5m])
)
```

Kết quả giúp tìm route nóng khi load tăng. Đừng nhóm theo raw URL/path ID.

### 11.4. 5xx RPS và 5xx ratio

```promql
# Số response 5xx mỗi giây:
sum(
  rate(http_requests_total{
    service="orders",
    status=~"5.."
  }[5m])
)

# 5xx fraction trong số request có status:
sum(rate(http_requests_total{service="orders",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="orders"}[5m]))
```

Nếu không có traffic trong cửa sổ, mẫu số có thể bằng 0 hoặc vắng mặt. Dashboard/alert cần xử lý **no traffic và no metrics** riêng; không tự coi NaN/no-data là 0% error.

### 11.5. Mean latency từ histogram sum/count

```promql
sum(rate(http_request_duration_seconds_sum{service="orders"}[5m]))
/
sum(rate(http_request_duration_seconds_count{service="orders"}[5m]))
```

Kết quả là **giây/request**. Cách này có trọng số đúng theo số request mỗi instance, không phải average của các mean node nếu traffic chênh lệch.

### 11.6. p95 toàn dịch vụ từ classic histogram

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="orders"}[5m])
  )
)
```

Do classic histogram cần nhãn `le` để xác định ngưỡng bucket, phải giữ nó khi tổng hợp. Percentile ước lượng phụ thuộc kích thước bucket.

### 11.7. p99 theo route từ classic histogram

```promql
histogram_quantile(
  0.99,
  sum by (route, le) (
    rate(http_request_duration_seconds_bucket{service="orders"}[5m])
  )
)
```

Khi chia theo route, cần xem sample count. Nếu route chỉ có vài request trong 5 phút, p99 dao động mạnh và không phù hợp để báo động độc lập.

### 11.8. Native histogram dùng query khác

Nếu instrumentation và Prometheus thực sự dùng **native histogram** tên `http_request_duration_seconds`, cú pháp có thể là:

```promql
histogram_quantile(
  0.95,
  sum(
    rate(http_request_duration_seconds{service="orders"}[5m])
  )
)
```

Đừng áp query native lên classic `_bucket` (hoặc ngược lại) và mong hai kết quả giống nhau. Xác minh backend/client version và representation trước khi sử dụng.

### 11.9. Tỷ lệ dưới ngưỡng 300 ms (latency SLI)

Nếu classic histogram có bucket `le="0.3"`:

```promql
sum(rate(http_request_duration_seconds_bucket{
    service="orders",le="0.3"
}[5m]))
/
sum(rate(http_request_duration_seconds_count{
    service="orders"
}[5m]))
```

Đây là tỷ lệ request đo được hoàn thành trong không quá 300 ms. Trong production có thể cần loại health probes và phân loại lỗi theo hợp đồng latency SLO; numerator và denominator phải cùng population.

## 12. SLI, SLO và error budget

### 12.1. SLI là phép đo, SLO là mục tiêu

- **SLI (Service Level Indicator):** đại lượng thực đo, ví dụ tỷ lệ HTTP request hoàn tất không bị 5xx.
- **SLO (Service Level Objective):** mục tiêu trên một khoảng thời gian, ví dụ ít nhất 99,9% request hợp lệ thành công trong 28 ngày.
- **Error budget:** phần thất bại được phép theo mục tiêu, ví dụ 0,1% request với SLO 99,9%.

Không gọi một giá trị trên dashboard là “SLO” nếu chưa định nghĩa population, window và cách đánh giá đạt/không đạt.

### 12.2. Ví dụ availability SLO

Giả sử:

```text
SLO target:          99.9% eligible HTTP requests
SLO window:          rolling 28 days
Eligible requests:   1,000,000
Allowed bad requests: 0.1% x 1,000,000 = 1,000
Actual bad requests: 1,300
Budget overspend:    300 requests
```

Đây là ví dụ tính toán, không phải mục tiêu chuẩn cho mọi Tomcat service. Nếu traffic rất thấp, có thể cần SLO kết hợp synthetic checks hoặc request population phù hợp để không che giấu outage.

### 12.3. Latency SLO theo tỷ lệ dưới threshold

Ví dụ:

```text
98% of eligible GET /orders/{id} requests complete within 300 ms
Measurement point: public ingress
Evaluation window: rolling 28 days
Exclude: health checks and internal probes
```

Ưu điểm của threshold SLI là trực tiếp diễn đạt trải nghiệm mục tiêu. p95/p99 vẫn hữu ích để **chẩn đoán xu hướng**, nhưng “p95 ≤ 300 ms” và “98% ≤ 300 ms” không phải cùng mục tiêu.

### 12.4. Burn rate

Nếu error budget dài hạn là `0.1%`, nhưng 5 phút gần đây bad fraction là `2%` thì:

\[
\mathrm{BurnRate}=\frac{0.02}{0.001}=20
\]

Burn rate 20 có nghĩa đang tiêu error budget với tốc độ **20 lần** mức trung bình cho phép. Alerting kiểu multi-window/multi-burn-rate có thể kết hợp cửa sổ ngắn để phát hiện nhanh và dài để giảm nhiễu, với ngưỡng phải phù hợp SLO thật của dịch vụ.

### 12.5. SLO không nên chỉ lấy từ một endpoint health

Một health check trả 200 trong khi checkout timeout là hệ thống **khỏe theo health probe nhưng không khỏe theo người dùng**. SLO nên bám vào các flow tạo giá trị như login, tìm sản phẩm, đặt hàng và thanh toán nếu đó là chức năng chính.

## 13. Dashboard “Golden Signals” cho Tomcat

### 13.1. Bộ bốn tín hiệu

Bốn tín hiệu vận hành thường dùng:

1. **Traffic:** RPS, bytes/s, số request theo route.
2. **Latency:** mean, p50/p95/p99, threshold compliance, upstream/client breakdown.
3. **Errors:** 5xx ratio, timeout rate, business errors, 4xx diagnostic.
4. **Saturation:** threads busy, connection pools, queue, CPU/GC, disk/network.

Người vận hành Tomcat cần nhìn cả bốn vì một lỗi saturation có thể xuất hiện trong threads/queue trước khi 5xx tăng.

### 13.2. Tầng dashboard khuyến nghị

| Dashboard | Chủ đề | Người dùng |
|---|---|---|
| Service overview | RPS, p95/p99, 5xx, SLO burn, availability | On-call/product operations |
| Tomcat per-node | Connector requestCount/errorCount, busy threads, maxConnections, JVM/GC | Platform engineer |
| Route/API | RPS và latency/status theo normalized route | Backend engineer |
| Proxy/edge | Incoming RPS, 502/504, upstream timing, retries, TLS | Infra/network engineer |
| Dependencies | JDBC pool, DB queries, outbound calls, queue/broker | App + SRE |
| Releases | Lưu lượng/error/latency theo release, node, canary | Release owner |

Không cần nhiều dashboard riêng nếu tổ chức nhỏ; nguyên tắc là có thể **drill down từ triệu chứng công khai tới node/route/downstream**.

### 13.3. Các nhãn có ích và nguy hiểm

Nhãn thường hữu ích (với cardinality được quản lý):

```text
service, environment, region, zone,
instance, connector, route_template,
method, status_class, release
```

Nhãn nguy hiểm nếu có vô hạn giá trị:

```text
userId, sessionId, rawUri, fullQuery,
clientIp, requestId, exceptionMessage,
SQL, JWT, productId, UUID
```

Raw thông tin request có thể được lưu ở trace/log đã bảo vệ nếu thật sự cần, không đẩy vào Prometheus labels cho mỗi request.

### 13.4. So sánh “trước/sau deploy”

Gắn `release`/`build version` ở metadata số lượng giới hạn; có thể xem:

- p95 trước và sau canary.
- 5xx mới xuất hiện ở một release.
- RPS redistribution khi thêm/bớt node.
- GC pause và thread busy theo version.
- Có phải traffic mix (route nặng hơn) đã thay đổi hay không.

Đừng quy mọi tăng latency cho code mới nếu upstream/network hoặc request mix thay đổi cùng lúc.

## 14. Cảnh báo: tín hiệu hành động thay vì tiếng ồn

### 14.1. Cảnh báo availability ở edge

Một alert hợp lệ thường xem **5xx ratio và volume tối thiểu**, đôi khi kết hợp burn rate. Ví dụ mục tiêu: báo khi 5xx tăng vượt ngưỡng có ý nghĩa trong 5 phút và duy trì ở cửa sổ dài hơn.

Không copy một ngưỡng cố định như “5xx > 1%” cho mọi service. Với 10 RPS hoặc 50.000 RPS, tác động khác nhau; cần xem SLO, số request và các tình huống low-traffic.

### 14.2. Cảnh báo latency

Cách đặt alert:

- Latency SLI dưới threshold giảm quá mức.
- p95/p99 tăng **có đủ sample size**.
- Upstream latency tại edge tăng đồng thời với Tomcat processing time.
- Một route quan trọng vượt budget latency trong thời gian liên tục.

Không alert theo p99 1 phút của route chỉ có 2 request vì kết quả rất nhiễu.

### 14.3. Cảnh báo saturation

Tín hiệu điển hình:

- Busy thread ratio tăng gần trần liên tục.
- Executor queue backlog kéo dài.
- Connection count gần maxConnections.
- JDBC pool acquisition wait và pending requests tăng.
- JVM GC pause dài hoặc heap pressure.
- Disk/network saturation.
- Proxy upstream queue/retries tăng.

Những tín hiệu này nên được liên kết với ảnh hưởng lên request latency/error rate. CPU cao nhưng không có lỗi/latency tăng có thể chưa cần page on-call.

### 14.4. Cảnh báo “không có metric”

Exporter bị chết hoặc scrape lỗi không phải là “RPS bằng 0”. Thiết kế monitoring phải có chỉ báo **target up/down**, missing metrics, stale series và ingestion lag.

Nếu đang có traffic tại edge nhưng Connector RPS đột nhiên bằng 0, đó có thể là outage routing hoặc exporter mất, không phải dịch vụ hết người dùng.

### 14.5. Đừng tạo alert loop khi sự cố monitoring

Monitoring stack có thể tự gặp outage; phải phân biệt:

- Ứng dụng lỗi thật.
- Metrics exporter lỗi.
- Collector scrape thất bại.
- Dashboard query lỗi.
- Hệ thống cảnh báo không gửi được thông báo.

Một synthetic probe từ ngoài vùng lỗi và kiểm tra status tại edge giúp xác nhận tác động thật.

## 15. JMX, Server Status và cách thu thập an toàn

### 15.1. Nguồn dữ liệu có sẵn của Tomcat

Tomcat Monitoring and Managing How-To mô tả JMX MBeans và cách dùng JMX remote; Manager Server Status có thể hiển thị:

- Thread count và busy threads.
- Request count và error count.
- Processing time và maximum processing time.
- Bytes received/sent.
- Một số thông tin process/JVM.

Các con số này phù hợp với **diagnostics và capacity**, nhưng muốn tính p95/p99 theo route và 5xx ratio theo service phải bổ sung dữ liệu.

### 15.2. Xem qua JConsole/JMX local

Nếu có quyền trên host và dùng cùng OS user với Tomcat, JMX local có thể được dùng mà không cần mở remote JMX port. Quy trình:

1. Xác định đúng Tomcat Java process.
2. Kết nối bằng công cụ JMX được tổ chức cho phép.
3. Tìm MBeans domain `Catalina`.
4. Lọc `type=GlobalRequestProcessor` và `type=ThreadPool`.
5. Xem names/attributes thực tế, xác minh unit và counter behavior.
6. Ghi mẫu trước/sau một khoảng thời gian để tính delta.

**Không vô tình thực hiện operation `resetCounters` trong quá trình giám sát**; nó có thể làm dashboard đứt chuỗi thống kê.

### 15.3. JMX remote là bề mặt quản trị nhạy cảm

Không đưa remote JMX port ra public Internet. Nếu cần JMX remote:

- Chỉ bind tới interface quản trị hoặc qua mạng/agent hạn chế.
- Bật authentication và TLS phù hợp.
- Giới hạn firewall/security group.
- Bảo vệ JMX password/access files bằng quyền tối thiểu.
- Cân nhắc port RMI cố định để kiểm soát kết nối mạng.
- Phân quyền chỉ đọc đối với collector.

Tài liệu Tomcat có ví dụ thử nghiệm tắt authentication/SSL để mô tả cách bật JMX; **không sao chép mô hình không bảo vệ này vào production**.

### 15.4. Manager Server Status

Tomcat Manager hỗ trợ trang status ở đường tương tự:

```text
/manager/status
/manager/status?XML=true
/manager/status?JSON=true
```

Các endpoint này cần quyền `manager-status` hoặc role phù hợp và phải giới hạn mạng/identity. Không mở trang Manager ra Internet chỉ để Prometheus đọc số liệu. Endpoint JSON dễ dùng để thử/giám sát nhưng có schema và phạm vi khác metrics histogram; không mặc nhiên nó hỗ trợ Prometheus format.

### 15.5. JMX exporter / Java agent

Một JMX exporter có thể đọc MBean và chuyển attribute sang metrics. Tuy nhiên:

- Tên metric sau export phụ thuộc cấu hình rule và exporter version.
- Counter có thể cần rename/convert đúng semantics.
- Labels phải lấy từ thông tin có cardinality ổn định.
- Exporter/HTTP metrics endpoint cần được giới hạn truy cập.
- Bộ đếm JMX có thể reset khi restart hoặc operation resetCounters.

Không tuyên bố một metric `tomcat_globalrequestprocessor_requestcount_total` luôn hiện hữu ở mọi Tomcat; nó chỉ có nếu exporter mapping tạo đúng tên đó.

## 16. Cộng gộp across nodes: tránh double counting và lệch mẫu

### 16.1. Rate trước, sum sau

Đúng:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Không nên cộng counter từng node thành một chuỗi rồi `rate` chung nếu nodes restart khác lúc nhau: việc reset counter có thể bị che mất.

### 16.2. Không cộng edge và backend request counts

Nếu một request đi qua Nginx rồi Tomcat, edge ghi một lần và Connector ghi một lần. Tổng hai tầng bằng **2 request metrics events**, nhưng chỉ là **một request người dùng**.

Đặt source label rõ ràng hoặc tách metric names. Chỉ gộp instances cùng một loại điểm đo vào RPS của source đó.

### 16.3. Loại health checks khi tính business SLI

Health probe có thể chiếm tỷ trọng lớn nếu traffic thật thấp. Nếu toàn bộ probe đều 200, chúng làm availability ratio đẹp giả dù API dành cho người dùng đang lỗi.

Ví dụ một hệ thống có:

```text
Customer requests:  100 / minute, 20 failures
Health probes:      900 / minute, 0 failures
Raw global error:    20 / 1000 = 2%
Customer error:      20 / 100  = 20%
```

Một availability SLO cho khách hàng nên xác định có loại health probes hay không. Nếu chỉ có JMX GlobalRequestProcessor, khó tách riêng; cần metrics theo route/edge hoặc access logs.

### 16.4. Retry làm tăng backend RPS

Một request client bị timeout có thể bị proxy/client retry 3 lần. Khi đó:

```text
1 user operation -> 3 backend HTTP attempts
```

Backend throughput tăng nhưng số business operations không tăng. Khi điều tra retry storm, xem cả original user operations, retry count, request attempts, HTTP errors và tải downstream.

### 16.5. Node chết gây survivorship bias

Khi một Tomcat node bị kill, nó có thể dừng phát metrics. Dashboard trung bình p95 trên các node còn sống có thể **đẹp hơn** vì node chậm đã biến mất, trong khi edge 502 tăng.

Cần kiểm tra target health và tỷ lệ request phân phối qua LB; không chỉ xem những node đang còn export dữ liệu.

## 17. HTTP/2, Servlet async, streaming và WebSocket

### 17.1. HTTP/2 multiplexing

HTTP/2 cho phép nhiều request streams trên cùng connection. Vì vậy:

```text
connections != requests != concurrent streams
```

Không sử dụng current connection count làm throughput. Khi muốn hiểu tải, cần request rate, active processing, streams/queues và các giới hạn Connector/proxy phù hợp.

### 17.2. Servlet async

Với Servlet async, request có thể được suspend/resume. Một interceptor đo từ khi method Servlet return sẽ bỏ sót phần thời gian chờ async completion.

Cần instrument theo lifecycle hoàn tất của request (ví dụ Servlet async listener, framework instrumentation) và kiểm tra error/timeout callbacks. Nếu một request phát ra nhiều async dispatches, tránh ghi nhiều duration events cho cùng một logical HTTP request ngoài ý muốn.

### 17.3. Streaming và Server-Sent Events (SSE)

Một SSE response có thể giữ mở hàng phút/hàng giờ. Nếu tính toàn bộ thời gian mở stream vào latency p95 của một endpoint REST ngắn, giá trị p95 bị lệch và không hữu ích.

Thiết kế metric riêng:

- Time-to-first-event/first-byte.
- Stream duration.
- Messages/events per second.
- Active streams.
- Disconnect/error rate.

Khi có endpoint streaming, nên tách route class khỏi latency SLO request/response thông thường.

### 17.4. WebSocket

WebSocket thường bắt đầu bằng HTTP 101 Upgrade. Sau đó message WebSocket **không** trở thành các HTTP request mới mà JMX `requestCount` sẽ tăng theo từng message.

Với WebSocket, theo dõi:

- Handshake success/failure.
- Active connections và connection age.
- Message throughput.
- Per-message latency, send queue, slow consumers.
- Reconnect count, abnormal close, event replay gaps.

Không so một WebSocket connection sống 30 phút với một HTTP GET 50 ms như thể đó là cùng một latency metric.

### 17.5. Client disconnect và proxy abort

Một client có thể hủy request trước khi server hoàn tất; backend đôi khi vẫn xử lý đến xong hoặc chỉ biết socket đã đóng lúc ghi response. Khi tính SLI, cần định nghĩa cách ghi nhận:

- Client aborted ở edge.
- Tomcat response status và connection status.
- Cancellation/timeout trong ứng dụng.
- Business operation đã commit hay chưa.

Không mặc nhiên tính mọi client cancellation thành 500, cũng không mặc nhiên xóa chúng khỏi dữ liệu trải nghiệm.

## 18. Ví dụ dashboard kết hợp Tomcat, proxy và ứng dụng

### 18.1. Bối cảnh

Dịch vụ `orders-api` có:

```text
Internet clients
   |
HTTPS Load Balancer
   |
Nginx reverse proxy
   |
   +---- Tomcat A :8080 ----> orders.war
   |
   +---- Tomcat B :8080 ----> orders.war
                          |
                          +---- JDBC pool -> PostgreSQL
                          +---- HTTP client -> payment service
```

Mục tiêu: tìm nguyên nhân khi p99 tăng từ 300 ms lên 2.500 ms mà service chưa báo nhiều 5xx.

### 18.2. Những metric cần đặt cạnh nhau

| Tầng | Chỉ số | Ý nghĩa |
|---|---|---|
| LB | Incoming RPS, 5xx/502/504 ratio, request duration | Người dùng thực sự thấy gì |
| Nginx | Upstream response time, connect time, retries | Chậm trước hay sau khi connect backend |
| Tomcat JMX | requestCount delta, processingTime delta, busy threads | Tải và mức nghẽn container |
| WAR | p50/p95/p99 theo route, in-flight, exception count | Route nào chậm |
| JDBC pool | Active/idle/waiting, acquisition time | Có chờ connection hay không |
| DB | Query duration, locks, CPU | Database có phải nút nghẽn |
| JVM | GC pauses, heap/CPU | Có pause/CPU pressure |
| Service ngoài | Timeout/latency/5xx | Có phụ thuộc xuống cấp |

### 18.3. Ví dụ diễn giải

Trước sự cố:

```text
RPS at LB:        300
Tomcat p95:       180 ms
Tomcat threads:   45/200 busy
DB pool waiting:  0
5xx at edge:      0.1%
```

Khi sự cố:

```text
RPS at LB:        300
Tomcat p95:       1200 ms
Tomcat threads:   180/200 busy
DB pool waiting:  120
5xx at edge:      0.5%
```

Diễn giải hợp lý là bottleneck ở nơi liên quan tới **DB pool acquisition**, không phải request volume tăng. Tuy nhiên cần trace/query timing để xác nhận: pool wait có thể do DB quá chậm, connection leak, lock contention hoặc downstream workload thay đổi. Đừng tăng `maxThreads` vô điều kiện vì có thể làm số request chờ DB càng nhiều.

## 19. Kiểm thử thực hành: đo RPS, latency và 5xx trên staging

### 19.1. Mục tiêu

Trên môi trường staging do tổ chức quản lý:

1. Có một Tomcat Connector và ứng dụng thử nghiệm.
2. Thu metrics GlobalRequestProcessor qua JMX/Manager được bảo vệ.
3. Bật AccessLogValve có status và duration.
4. Có metrics theo route/status từ ứng dụng hoặc proxy.
5. Chạy tải có giới hạn rồi quan sát ba chỉ số.

Không thực hiện stress test ngoài production scope hoặc trên hệ thống của bên thứ ba không được phép.

### 19.2. Bước 1 — Chuẩn hóa access log

Dùng pattern:

```xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="requests"
       suffix=".log"
       pattern="%t %m %U %s %{ms}T %F %B" />
```

Kết quả có thể phân tích theo status và latency. **Không** mặc định thêm query string `%q` hoặc full headers, vì có thể chứa token/PII.

### 19.3. Bước 2 — Xác minh một request

Gửi request bình thường:

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code} total=%{time_total}s\n' \
  'https://staging.orders.example.test/api/orders/health'
```

Giá trị `curl time_total` đo từ góc client, bao gồm các phần của kết nối mà access log Tomcat không đo. Chạy nhiều lần và so xu hướng, không so một request đơn lẻ rồi kết luận sai vì connection reuse/TLS/DNS khác nhau.

### 19.4. Bước 3 — Tạo traffic hợp lệ

Dùng một load generator được phê duyệt và một tập URL/methods đại diện:

```text
GET /api/catalog                60% traffic
GET /api/orders/{id}           25% traffic
POST /api/orders               10% traffic
GET /api/profile                5% traffic
```

Các tỷ lệ là **workload mẫu**. Dữ liệu giả lập phải có quyền đọc/ghi phù hợp; không tạo đơn hàng hoặc thanh toán thật ngoài ý muốn. Nên có ramp-up, giới hạn concurrency, abort condition nếu latency/error vượt giới hạn.

### 19.5. Bước 4 — So requestCount với load tool

Ví dụ:

```text
Load generator sent:            12,000 attempts
LB completed:                  11,800 responses
Tomcat A requestCount delta:    5,900
Tomcat B requestCount delta:    5,850
Tomcat cluster total:          11,750
```

Không mặc nhiên gọi 250 request chênh lệch là “mất request”: có thể là timeout tại LB, retries, health probes, measurement windows lệch, aborted requests, hoặc counter semantics. Đồng bộ cửa sổ thời gian và phân tích từng nguồn.

### 19.6. Bước 5 — So latency

- Từ AccessLogValve lấy duration từng request hoặc histogram đã ingest.
- Từ metrics app lấy p50/p95/p99 theo route.
- Từ LB lấy end-to-end proxy perspective.
- Xác minh unit: `%D` µs, `%{ms}T` ms, Prometheus seconds.
- Kiểm tra sample count tương ứng trước khi tin p99.

### 19.7. Bước 6 — Sinh lỗi có kiểm soát

Trong **staging riêng**, tạo một endpoint thử nghiệm (được bảo vệ) trả HTTP 500 ở một tỷ lệ nhất định, hoặc giả lập dependency timeout có ngưỡng. Kiểm tra:

- App metrics đếm đúng status/exception.
- Access log ghi status.
- Tomcat `errorCount` tăng với status 500, nhưng cũng tăng với 4xx.
- LB có thể ghi 502/504 khi backend unavailable, dù Tomcat không đếm request đó.
- Alert 5xx phân biệt 500 do app với 502/504 do gateway.

### 19.8. Bước 7 — Kiểm tra reset và missing metrics

Restart một Tomcat instance trong staging:

- JMX counters có thể reset theo process.
- Prometheus `rate()` phải diễn giải reset theo từng series.
- Dashboard không gộp counter thô trước rate.
- Không coi mất target là 0 RPS.
- Đảm bảo SLO từ edge vẫn quan sát được trong thời gian rollout.

## 20. Một runbook production khi latency và lỗi tăng

### 20.1. Tình huống: p99 tăng, RPS không tăng

1. Xác nhận sự cố từ public edge và synthetic checks.
2. Xem route nào tăng latency, có đủ samples không.
3. So p50 với p95/p99 để xác định chỉ tail hay toàn bộ.
4. Xem Tomcat busy threads, Executor queue, JDBC acquisition wait.
5. Xem JVM GC pauses, CPU và thread dumps nếu được phép.
6. Đối chiếu distributed traces chậm để tìm DB/API/lock.
7. Xem release/change gần thời điểm bắt đầu.
8. Khắc phục tại nút nghẽn; không tăng thread pool mù quáng.
9. Kiểm chứng latency SLI và error rate hồi phục.

### 20.2. Tình huống: RPS Tomcat giảm, 502 edge tăng

1. Xác nhận LB/edge còn traffic từ client.
2. Xem upstream health, connection failures và pool member availability.
3. Xem Tomcat process liveness/readiness và Connector port.
4. Kiểm tra log start/stop/deployment và CPU/memory/disk.
5. Xem firewall, TLS backend, DNS service discovery.
6. Kiểm tra exporter có mất hay Tomcat thật sự không nhận request.
7. Cập nhật LB membership/rollback release theo quy trình.
8. Xem retry storm có làm tăng áp lực các node còn lại không.

### 20.3. Tình huống: RPS tăng, 429 tăng

1. Phân biệt traffic hợp lệ với bot/abuse và đợt marketing.
2. Xem rate-limit source: edge, gateway, application.
3. Xác minh 429 có phải policy mong muốn hay dấu hiệu thiếu capacity.
4. Kiểm tra retry behavior và `Retry-After` nếu dùng.
5. Không tăng hạn mức vô điều kiện trước khi biết downstream headroom.
6. Theo dõi business success và latency của khách hàng hợp lệ.

### 20.4. Tình huống: 5xx Tomcat thấp, public 5xx cao

1. Kiểm tra nguồn metric và mẫu số có cùng population không.
2. Xem LB/ingress 502/504/503, timeout và TLS handshake failures.
3. Kiểm tra request có vào Tomcat không.
4. Kiểm tra proxy access log và upstream timing.
5. Kiểm tra node vừa bị loại khỏi pool, pod terminating và readiness.
6. Dùng distributed tracing/edge request ID để ghép vụ việc.
7. Giữ SLI public ở edge để không che khuất outage.

### 20.5. Tình huống: 4xx tăng nhưng không phải outage

1. Phân loại 400, 401, 403, 404, 429.
2. So với deploy/authentication changes.
3. Xem security scanning và user agents ở log đã sanitize.
4. Kiểm tra endpoint mới bị thiếu quyền hoặc route sai.
5. Chỉ page on-call nếu có tác động lên trải nghiệm/SLO/security policy.
6. Không xóa 4xx khỏi mọi dashboard; chỉ tách chúng khỏi availability definition phù hợp.

## 21. Những sai lầm phổ biến

| Sai lầm | Vì sao sai? | Cách đúng |
|---|---|---|
| Coi `requestCount` là RPS | Là counter tích lũy | Lấy delta theo thời gian hoặc `rate()` |
| Lấy `errorCount` làm số 5xx | Tomcat RequestInfo tăng với status >= 400 | Dùng metrics có status breakdown |
| Chia 5xx edge cho requestCount Tomcat | Mẫu số/numerator khác ranh giới | Dùng cùng source và population |
| Dùng `maxTime` thay p99 | Max tích lũy không phải percentile | Histogram/Access log per-request |
| Cộng p95 các node rồi chia trung bình | Percentile không cộng tuyến tính | Gộp buckets rồi tính percentile |
| Gọi `%D` trong Tomcat 11 là ms | Đơn vị là microseconds | Convert chính xác |
| Coi `%F` là browser TTFB | Chỉ là response commit time tại Tomcat | Đo từ client/edge riêng |
| Đếm HTTP/2 connections như requests | Nhiều streams trên một connection | Dùng request counters |
| Đếm WebSocket frames như HTTP requests | Frame sau Upgrade không là HTTP request mới | Dùng WS message metrics |
| Gộp health probes vào user SLO | Có thể làm tỷ lệ đẹp giả | Xác định eligibility |
| Coi mọi 401/404 là outage | Có thể là lỗi của client/route bình thường | Theo dõi status riêng |
| Coi HTTP 200 là business success | Payload có thể báo nghiệp vụ thất bại | Business SLI riêng |
| Dùng raw URL làm Prometheus label | High cardinality, có thể chứa PII | Route template |
| Không phân biệt retry với user operation | Một thao tác tạo nhiều attempts | Theo dõi attempts và outcomes |
| Dùng `rate(sum(counters))` | Che reset theo node | `sum(rate(counter))` |
| Coi no-data là 0 error | Che monitoring outage | Alert target missing |
| Chỉ nhìn CPU/heap | DB pool/queue có thể nghẽn trước | Kết hợp Golden Signals |
| Bật JMX remote không auth | Bề mặt quản trị nguy hiểm | TLS, auth, network ACL |
| Chạy load test không giới hạn | Có thể làm hỏng staging/shared services | Ramp-up và abort condition |
| Không gắn release label | Khó tương quan regression | Metadata stable, cardinality thấp |

## 22. Checklist production

### Định nghĩa metric

- [ ] Throughput được định nghĩa là arrival hay completion rate.
- [ ] Nguồn RPS và điểm đo được ghi rõ.
- [ ] Độ trễ có mốc bắt đầu/kết thúc và đơn vị cụ thể.
- [ ] Có mean cùng p50/p95/p99 hoặc threshold latency SLI.
- [ ] Có số lượng samples đi kèm percentile.
- [ ] Tỷ lệ lỗi có cùng numerator/denominator population.
- [ ] Đã xác định 4xx, 5xx, timeout, aborted request và retry semantics.
- [ ] Health probes/internal traffic có quy tắc inclusion/exclusion.
- [ ] Business success SLI không bị thay bằng HTTP 200.

### Tomcat và instrumentation

- [ ] JMX GlobalRequestProcessor thực sự expose các attributes mong muốn.
- [ ] `requestCount/errorCount/processingTime/maxTime` được dùng đúng semantics.
- [ ] Không coi JMX errorCount là chỉ 5xx.
- [ ] Access log có status và duration với đúng unit cho phiên bản Tomcat.
- [ ] `%D` của Tomcat 11 được hiểu là microseconds.
- [ ] Có Histogram/trace phù hợp để tính p95/p99 theo route.
- [ ] ThreadPool/Executor gauges và JDBC pool metrics được quan sát.
- [ ] Async, streaming, WebSocket được tách phân loại metric phù hợp.
- [ ] Không bật JMX remote ra Internet, có TLS/auth/ACL nếu dùng.
- [ ] Không xuất token, raw URI hoặc PII thành metrics labels.

### Dashboard và alerting

- [ ] Dashboard service overview có RPS, p95/p99, 5xx và saturation.
- [ ] Có nguồn metric public edge ngoài Tomcat.
- [ ] Có per-node, per-Connector và per-route breakdown.
- [ ] Có release metadata để so sánh trước/sau rollout.
- [ ] Query áp rate trước rồi sum cho counters.
- [ ] Histogram quantiles được tổng hợp đúng cách.
- [ ] Có SLO/error budget và alert burn-rate/threshold hợp lý.
- [ ] Có alert missing metrics/target down và scrape failures.
- [ ] Có bảo vệ cardinality, retention và quyền truy cập.
- [ ] Có runbook để điều tra latency, error và traffic anomalies.

### Kiểm thử và vận hành

- [ ] Đã kiểm tra một request và xác minh status/unit ở access log.
- [ ] Đã so đo client, edge và Tomcat cho request mẫu.
- [ ] Đã load test ramp-up, peak, burst và failover trên staging.
- [ ] Đã thử counter reset khi restart node.
- [ ] Đã thử backend unavailable và đo 502/504 tại edge.
- [ ] Đã kiểm tra 4xx và 5xx được phân loại đúng.
- [ ] Đã kiểm tra retry storm/concurrency/backpressure.
- [ ] Có rollback/mitigation khi p99 và error budget xấu đi.
- [ ] Log/trace đi kèm metrics để điều tra nguyên nhân.

## 23. Những điểm cần nhớ

- **RPS** là tốc độ request theo cửa sổ thời gian, không phải tổng requestCount; phải phân biệt request đến hệ thống với request hoàn tất.
- **Latency** phải nói rõ đo ở client, proxy, Tomcat hay ứng dụng; mean không thay p95/p99.
- **Error rate** phải có population và policy cho status/timeout; lỗi edge có thể không đến Tomcat.
- Bộ đếm `GlobalRequestProcessor.requestCount` và `errorCount` hữu ích nhưng **errorCount trong Tomcat tăng với HTTP status >= 400**, không chỉ 5xx.
- JMX `processingTime / requestCount` theo delta cho mean, không thể suy p95 từ `maxTime`.
- Tomcat 11 AccessLogValve dùng `%D` **microseconds**, `%F` **milliseconds** tới response commit, và `%{ms}T` cho duration milliseconds.
- Histogram cho phép gộp phân phối qua các node; **không average các p95/p99 đã tính riêng**.
- Khi dùng Prometheus, `rate()` xử lý counter reset và phải áp trước `sum()`.
- Các metric Prometheus trong ví dụ phải được ứng dụng/exporter tạo; Tomcat không mặc định expose chính xác những tên này.
- Không dùng raw URI, user ID, IP hoặc request ID làm nhãn có cardinality vô hạn.
- Nếu public 502 tăng mà Tomcat errorCount không tăng, điều tra proxy/LB và những request không tới backend.
- HTTP/2, async, streaming và WebSocket cần ngữ nghĩa đo phù hợp; connection count không phải request throughput.
- SLO đo trải nghiệm khách hàng nên dựa trên nguồn phù hợp và có error budget; health probe không thay business SLI.
- Kết hợp **traffic, latency, errors và saturation** với logs/traces để tìm nguyên nhân.
- Monitoring phải có bảo vệ truy cập, quan sát chính hệ thống metrics và kiểm thử sau mỗi rollout.

## Tài liệu tham chiếu chính thức

Bài học được đối chiếu với **Apache Tomcat 11.0.29 (09/11/2026)** và tài liệu Prometheus/Google SRE, truy cập **28/11/2026**. Khi dùng nhánh Tomcat hoặc monitoring exporter khác, cần xác minh lại metric names, units, labels và collector behavior trước khi áp dụng dashboard/alert.

- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — Manager App / Server Status](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — Valve Component / AccessLogValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — HTTP Connector Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — RequestGroupInfo Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/coyote/RequestGroupInfo.html)
- [Apache Tomcat 11 — RequestInfo Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/coyote/RequestInfo.html)
- [Apache Tomcat 11 — AbstractEndpoint Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/tomcat/util/net/AbstractEndpoint.html)
- [Apache Tomcat 11 — Proxy Support](https://tomcat.apache.org/tomcat-11.0-doc/proxy-howto.html)
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Query Functions: rate and histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Instrumentation Best Practices](https://prometheus.io/docs/practices/instrumentation/)
- [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/)
- [Google SRE Workbook — Error Budget Policy](https://sre.google/workbook/error-budget-policy/)
- [OpenTelemetry — Semantic Conventions for HTTP Metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/)
