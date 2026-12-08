# Dùng mô tả ngắn để giải thích công thức và giới hạn diễn giải

## 1. Mục tiêu bài học

Trong chương **Thiết kế giao diện** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học xây dựng dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Dashboard không chỉ cần **hiển thị đúng số** mà còn phải giúp người xem **hiểu số đó được tính như thế nào, áp dụng cho đối tượng nào và không thể kết luận điều gì từ nó**.

Một panel ghi “Error rate: 2%” có thể khiến người đọc nghĩ rằng 2% khách hàng gặp lỗi. Nhưng truy vấn có thể đang đếm *HTTP 5xx responses*, tính trên *một nhóm route*, trong *cửa sổ 5 phút*, từ *các instances đã được scrape*. Nếu panel không giải thích, hai người có thể diễn giải cùng một con số theo hai nghĩa khác nhau.

Bài học tập trung vào **panel Description** và những câu chú giải ngắn đi kèm title, subtitle, legend và runbook link. Những mô tả này giúp người đọc hiểu biểu đồ ngay trong quá trình giám sát mà không phải mở query editor hoặc tài liệu dài.

Sau bài học, người học có thể:

1. Giải thích vì sao panel cần mô tả công thức và giới hạn diễn giải, ngay cả khi title đã rõ.
2. Dùng khung mô tả ngắn: **Đo gì → Tính ra sao → Phạm vi/đơn vị → Giới hạn**.
3. Phân biệt công thức PromQL với ý nghĩa nghiệp vụ mà công thức *thực sự* đo được.
4. Mô tả đúng counter rate, tỷ lệ lỗi, percentile, utilization, log count và TraceQL metrics.
5. Phân biệt time range dashboard, cửa sổ tính của query và reduction của Stat panel.
6. Làm rõ aggregation, labels, dashboard variables và nguồn dữ liệu để tránh nhầm host, service, request và user.
7. Nêu giới hạn từ sampling, scrape, retention, thiếu dữ liệu, histogram buckets, logging volume và instrumentation.
8. Cấu hình Description dưới dạng tooltip hoặc subtitle và kiểm thử với người xem thật.
9. Viết mô tả đủ ngắn cho giao diện nhưng vẫn liên kết được tới runbook hoặc tài liệu metric khi cần.
10. Rà soát dashboard trước khi chia sẻ để tránh trình bày sai lệch hoặc lộ dữ liệu nhạy cảm.

> **Phạm vi:** menu và tùy chọn Grafana có thể thay đổi theo phiên bản. Các ví dụ dùng metric và labels giả lập như `service`, `route`, `status`; phải kiểm tra schema thực tế trước khi áp dụng.

## 2. Mô tả ngắn là một phần của tính đúng đắn

Người xem dashboard thường lướt nhanh qua nhiều panels, chuyển environment hoặc time range, rồi chia sẻ screenshot trong kênh ứng cứu sự cố. Trong bối cảnh đó:

- **Title** cho biết câu hỏi: “Checkout — tỷ lệ HTTP 5xx”.
- **Value/visualization** cho biết kết quả và xu hướng.
- **Description** cho biết chính xác kết quả được tính từ đâu, theo quy tắc nào và giới hạn nào cần nhớ.
- **Panel link/runbook** dẫn đến hướng dẫn chi tiết hoặc truy vấn kiểm chứng.

Không có mô tả, một công thức đúng về toán học vẫn có thể tạo kết luận sai về vận hành.

### 2.1. Những lỗi diễn giải phổ biến

| Panel hiển thị | Người xem có thể hiểu sai | Điều cần giải thích |
|---|---|---|
| “Error rate 2%” | 2% người dùng không mua được hàng | Đếm HTTP 5xx responses hay requests lỗi? Có tính retry? |
| “p95 latency 800 ms” | 95% khách hàng mất dưới 800 ms | Histogram ở endpoint nào? Gateway hay end-to-end? |
| “CPU 90%” | Node quá tải và chắc chắn gây chậm | 90% logical CPU time theo cách tính nào? Có queue/PSI không? |
| “Logs: 3.000” | 3.000 requests lỗi | Log entries có thể nhiều dòng/request, bị sampling hoặc thiếu ingest |
| “Trace error rate” | Tỷ lệ lỗi của toàn traffic | TraceQL metrics chỉ tính trên spans được lưu, có thể chịu sampling |

### 2.2. Quan sát khác với suy luận

~~~text
Quan sát: 1,7% HTTP responses có mã 5xx trong 5 phút.
Suy luận cần kiểm chứng: 1,7% người dùng bị ảnh hưởng.
~~~

Một người dùng có thể gửi nhiều requests, retry hoặc chỉ gặp lỗi ở một endpoint. Mô tả phải nói rõ **điều quan sát được**, không biến giả thuyết thành kết luận chắc chắn.

## 3. Công thức bốn vế cho một Description hữu ích

Mô tả panel nên trả lời lần lượt:

1. **Đo gì?** Đại lượng hoặc sự kiện được đếm/tính.
2. **Tính ra sao?** Tử số/mẫu số, hàm, aggregation và cửa sổ tính.
3. **Phạm vi và đơn vị?** Service/route/environment, theo host hay toàn cụm, phần trăm hay requests/giây.
4. **Giới hạn?** Dữ liệu thiếu, sampling, định nghĩa “error”, percentile xấp xỉ hay quan hệ nhân quả chưa được chứng minh.

Khung gợi ý:

> **Đo:** [đại lượng]. **Tính:** [công thức bằng lời, cửa sổ]. **Phạm vi:** [đối tượng/nhóm], [đơn vị]. **Lưu ý:** [giới hạn chính].

Không nhất thiết phải hiện nguyên code PromQL trong tooltip; thường **diễn đạt bằng lời dễ hiểu** quan trọng hơn. Truy vấn đầy đủ vẫn nằm trong panel editor và có thể dẫn tới runbook/query specification.

### 3.1. Bản rút gọn cho dashboard dày đặc

| Thành phần | Ví dụ cho HTTP 5xx ratio |
|---|---|
| Title | Checkout — HTTP 5xx (%) |
| Description | 5xx responses ÷ tất cả HTTP responses × 100; rate trong cửa sổ 5 phút, trên các instances được chọn. Không phải tỷ lệ khách hàng lỗi; không có traffic thì tỷ lệ không xác định. |
| Unit | Percent (0–100) |
| Link | Runbook “Điều tra tăng HTTP 5xx” |

Đây chỉ là hai câu nhưng đủ nói metric đo gì và giới hạn chính. Nếu title đã có đơn vị, không cần lặp nguyên tên metric ở câu đầu.

### 3.2. Mô tả dài bao nhiêu?

- Một đến ba câu ngắn, thường khoảng 30–80 từ tiếng Việt.
- Một caveat chính thay vì liệt kê mọi giả thuyết có thể xảy ra.
- Nếu có nhiều caveats quan trọng, giữ một caveat trong Description và liên kết tài liệu chi tiết.
- Dùng từ nhất quán: “requests”, “responses”, “spans”, “log entries”, “hosts” không thay thế cho nhau.
- Viết theo người xem: SRE cần windows/aggregation; stakeholder cần phân biệt customer impact với technical failures.

## 4. Đặt Description ở đâu trong Grafana?

Theo tài liệu Grafana, **Panel options → Description** cho phép thêm nội dung giải thích panel. Mô tả có thể xuất hiện dưới dạng **tooltip** ở góc panel; khi bật tùy chọn **As subtitle**, nội dung hiển thị bên dưới title trong phiên bản hỗ trợ.

### 4.1. Các bước thao tác

1. Mở dashboard, chọn panel rồi vào **Edit**.
2. Trong panel editor, tìm **Panel options**.
3. Đặt **Title** ngắn gọn, thể hiện đối tượng và đại lượng.
4. Nhập **Description** bằng một đến ba câu theo khung bốn vế.
5. Nếu thông tin phải luôn nhìn thấy, bật **As subtitle** (hoặc tên tương đương theo phiên bản); nếu chỉ cần khi người xem muốn hiểu thêm, giữ tooltip.
6. Kiểm tra **Standard options → Unit**, **Decimals**, **Min/Max** và **Overrides** để giá trị hiển thị khớp mô tả.
7. **Save** dashboard, mở lại bằng tài khoản Viewer để xác minh tooltip/subtitle và quyền truy cập link.

Grafana hỗ trợ GitHub Flavored Markdown trong Description, nhưng tooltip nhỏ nên ưu tiên văn bản ngắn, **bold** nhẹ hoặc một link. Đừng chèn bảng dài, ảnh lớn hoặc raw log.

### 4.2. Khi nào dùng subtitle?

| Trường hợp | Cách thể hiện phù hợp |
|---|---|
| Cảnh báo dễ gây hiểu nhầm: “Không phải % khách hàng” | Subtitle để thấy ngay |
| Giải thích công thức đơn giản ít thay đổi | Tooltip mặc định |
| Dashboard điều phối sự cố, cần luôn thấy caveat | Subtitle với một câu ngắn |
| Công thức nhiều nhánh, nhiều assumptions | Tooltip tóm tắt + link runbook |
| Điều kiện No data quan trọng | Subtitle hoặc chú thích nhìn thấy được |

Subtitle quá dài chiếm chỗ biểu đồ. Hãy kiểm tra panel ở độ rộng desktop và màn hình nhỏ để text không lấn át dữ liệu.

### 4.3. Variable interpolation trong Description

Description có thể dùng dashboard variables và một số built-in variables ở phạm vi dashboard. Tài liệu Grafana lưu ý **query-scoped** built-in variables như `$__interval` và `$__interval_ms` không có sẵn trong Description. Không viết câu trông như thể nó luôn nội suy ra bước query thực tế.

Ví dụ mô tả:

~~~text
Đếm requests lỗi cho service $service trong environment $environment.
Tính từ các time series phù hợp với dashboard variables hiện tại.
~~~

Kiểm tra nội dung khi variable là multi-value/All; tên lựa chọn All không nhất thiết diễn đạt chính xác phạm vi thực tế. Không đưa email, token, tên khách hàng hay giá trị do người dùng nhập tự do vào title/description.

## 5. Từ PromQL sang câu giải thích dễ hiểu

Người đọc Description không nên phải phân tích cú pháp PromQL để biết công thức. Hãy chuyển biểu thức thành một câu.

| PromQL | Cách diễn đạt chính xác |
|---|---|
| `rate(counter[5m])` | Tốc độ tăng trung bình mỗi giây của counter, dựa trên mẫu trong 5 phút; có xử lý counter reset |
| `increase(counter[15m])` | Mức tăng ước lượng trong 15 phút, dựa trên counter có thể reset |
| `sum by (service) (...)` | Cộng các series cùng service, bỏ các dimension khác |
| `avg by (instance) (...)` | Trung bình các series theo instance |
| `histogram_quantile(0.95, ...)` | Ước lượng phân vị p95 từ histogram buckets, không phải số đo chính xác của từng request |
| `max_over_time(gauge[1h])` | Giá trị gauge lớn nhất trong một giờ |
| `$__rate_interval` | Cửa sổ rate Grafana chọn thích ứng theo scrape interval và ngữ cảnh query |
| `$__interval` | Bước nhóm/độ phân giải query, không tự động là cửa sổ rate |

### 5.1. Hai khoảng thời gian dễ bị nhầm

Dashboard đang xem **Last 6 hours**, nhưng query:

~~~promql
rate(http_requests_total[5m])
~~~

Grafana hiển thị chuỗi trải qua 6 giờ; **mỗi điểm** tính từ counter trong cửa sổ 5 phút kết thúc tại thời điểm tương ứng. Không mô tả “request rate được tính trên toàn 6 giờ”.

Nếu dùng `[$__rate_interval]`, cửa sổ rate có thể thay đổi khi zoom hoặc khi scrape interval/cấu hình ảnh hưởng. Trong Description hãy viết “cửa sổ rate động theo Grafana” thay vì khẳng định cố định “5 phút”.

### 5.2. Aggregation phải chỉ rõ đối tượng

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

~~~promql
sum by (instance) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Query đầu trả **một giá trị tổng** cho series checkout phù hợp; query sau trả **mỗi instance một series**. Cùng tên “Request rate” nhưng phạm vi khác nhau. Title/Description cần nêu sự khác biệt.

### 5.3. Phân biệt counter, gauge, percentile và ratio

- **Counter:** tăng tích lũy; dùng rate/increase thay vì raw total để đọc tốc độ.
- **Gauge:** giá trị tức thời như memory available; không dùng rate như request counter.
- **Percentile:** mô tả phân bố observations, không phải tỷ lệ requests lỗi.
- **Ratio:** cần mẫu số rõ ràng, cùng population với tử số.
- **Score:** phải nêu cách chuẩn hóa và ý nghĩa threshold; không gọi là % nếu không đúng.

## 6. Ví dụ 1 — HTTP 5xx error ratio

Giả sử exporter phát counter `http_requests_total` với labels `service` và `status`. Truy vấn tỷ lệ 5xx của checkout:

~~~promql
100 *
sum(
  rate(http_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service="checkout"
  }[5m])
)
~~~

### 6.1. Giải thích công thức

- **Tử số:** tốc độ HTTP 5xx responses/giây trong 5 phút.
- **Mẫu số:** tốc độ tất cả HTTP responses/giây của cùng service trong 5 phút.
- **Phép toán:** chia tử số cho mẫu số, nhân 100.
- **Đơn vị:** %, phạm vi 0–100 nếu dữ liệu và instrumentation nhất quán.
- **Population:** HTTP responses được đếm, không nhất thiết là người dùng hay order.

**Title:** Checkout — HTTP 5xx (%)

**Description:**

> 5xx responses ÷ tất cả HTTP responses × 100; tính từ counter rate trong cửa sổ 5 phút của checkout. Không phải tỷ lệ khách hàng lỗi; thiếu traffic hoặc thiếu mẫu khiến tỷ lệ không xác định.

**Visualization:** Time series hoặc Stat. **Unit:** Percent (0–100).

### 6.2. Giới hạn quan trọng

1. Một người dùng có thể tạo nhiều responses, retry hoặc gọi nhiều endpoints.
2. HTTP 4xx không nằm trong tử số; “error” cần được nhóm thống nhất định nghĩa.
3. Nếu app và proxy đều ghi cùng một request, counter gộp có thể double count.
4. Instance mất scrape có thể không còn góp vào kết quả.
5. Traffic = 0 làm tỷ lệ không xác định; không tự biến No data/NaN thành 0% lỗi.
6. Khi 5xx counter vắng series vì không có lỗi, query có thể trả No data nếu tử số vắng; phải kiểm tra semantics trước khi gọi là 0%.

Đặt **request rate** cạnh error ratio và thêm **scrape health**. Nếu cần tỷ lệ khách hàng lỗi, thiết kế metric theo customer/session population; không chỉ đổi tên panel.

## 7. Ví dụ 2 — p95 latency từ histogram

Panel hiển thị p95 latency của HTTP requests checkout theo route:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket{
      service="checkout"
    }[5m])
  )
)
~~~

### 7.1. Diễn giải

- **Đo:** độ trễ observations thuộc HTTP request histogram.
- **Tính:** ước lượng phân vị 95% từ histogram buckets trong 5 phút.
- **Nhóm:** mỗi route một series.
- **Đơn vị:** seconds nếu metric duration theo seconds; Grafana có thể định dạng ms.
- **Giới hạn:** phụ thuộc ranh giới buckets, chất lượng instrumentation và số observations.

**Title:** Checkout — p95 request duration theo route

**Description:**

> p95 duration ước lượng từ histogram buckets của checkout theo route, dùng rate 5 phút; đơn vị thời gian. Kết quả phụ thuộc bucket boundaries và số requests, đặc biệt không ổn định khi traffic ít; không phải latency end-to-end của người dùng nếu metric chỉ đo tại server.

### 7.2. Những điều không nên khẳng định

- “95% người dùng có latency tốt” nếu metric đếm requests chứ không đếm users.
- “p95 chính xác tuyệt đối” khi dùng classic histogram bucket interpolation.
- “Service không chậm” chỉ vì average thấp.
- “p95 của tất cả routes” nếu biểu đồ đang group theo route hoặc lọc routes.

Nếu panel dùng native histogram hoặc summary, công thức và giới hạn có thể khác; Description phải cập nhật theo metric thực.

### 7.3. Percentile khác percent

p95 = 0,82 seconds không phải 95%. Nó là **giá trị ngưỡng tại phân vị 95**, với đơn vị seconds. Không chọn Unit Percent cho p95 duration.

## 8. Ví dụ 3 — CPU và memory: utilization không phải saturation

### 8.1. CPU non-idle percentage

~~~promql
100 * (
  1 -
  avg by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
)
~~~

Query tính phần trăm CPU time ở các modes khác idle, trung bình qua logical CPUs theo instance. Trên Linux nó **bao gồm** thời gian hạch toán vào iowait hoặc steal, không có nghĩa toàn bộ non-idle là CPU đang thực thi compute.

**Description:**

> CPU non-idle = 100 × (1 − idle CPU time rate), trung bình theo logical CPUs mỗi instance trong 5 phút. Bao gồm các modes khác idle như iowait/steal; không chứng minh CPU bị bão hòa nếu thiếu queue, PSI hoặc throttling.

Nếu muốn đo CPU compute busy loại iowait/steal, phải điều chỉnh công thức và **đổi tên/mô tả** tương ứng.

### 8.2. Memory available và memory used

~~~promql
100 * (
  1 -
  node_memory_MemAvailable_bytes
  /
  node_memory_MemTotal_bytes
)
~~~

**Description:**

> Memory used estimate = 100 × (1 − MemAvailable/MemTotal) trên Linux host; đơn vị %. MemAvailable tính đến bộ nhớ có thể reclaim, nên khác MemTotal − MemFree; không phản ánh trực tiếp giới hạn RAM của một container.

Với Kubernetes workload, bổ sung container working set/limits và OOM/pressure; host memory used không nên đổi tên thành “Pod RAM usage”.

### 8.3. Disk busy và disk full

~~~promql
100 * rate(node_disk_io_time_seconds_total[5m])
~~~

**Description:**

> Disk busy time (%): phần thời gian có I/O theo thống kê thiết bị, tính từ counter trong 5 phút. Không phải % dung lượng filesystem đã dùng; trên thiết bị multi-queue/NVMe cần đọc cùng I/O latency và queue.

“Disk usage (%)” quá mơ hồ. Chỉnh title thành **Filesystem capacity used (%)** hoặc **Disk I/O busy time (%)**.

## 9. Ví dụ 4 — Mô tả kết quả Logs/LogQL

Grafana Logs và các biểu đồ từ Loki có thể đếm events hoặc log entries. Nhưng **log entry không tương đương request**.

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name=~"checkout|payment"} |= "ERROR" [5m]
  )
)
~~~

**Title:** Error log entries (5m) theo service

**Description:**

> Số dòng log chứa chuỗi ERROR trong 5 phút gần nhất, cộng theo service_name từ Loki. Đây là số log entries đã ingest, không phải số requests lỗi; một request có thể ghi nhiều dòng hoặc không ghi dòng nào.

### 9.1. Giới hạn cần nói đúng

- Text filter `|= "ERROR"` tìm literal substring, không phải severity chuẩn của mọi nguồn.
- Log shipping có thể trễ, drop hoặc bị rate limit.
- Retention và time range giới hạn các dòng còn tìm được.
- Sampling và log templates có thể khiến một incident tạo số entries khác requests.
- Label `service_name` có thể thiếu; query chỉ đếm streams khớp selector.

Nếu dùng JSON parser và filter `level="error"`, hãy viết “level error theo field đã parse”, không gọi đó là HTTP 5xx. Nếu ingest chỉ từ một subset instances, mô tả cần nêu phạm vi.

## 10. Ví dụ 5 — Mô tả TraceQL metrics

TraceQL metrics trong Tempo có thể tổng hợp spans thành rate, count hoặc quantiles ở thời điểm query. Ví dụ:

~~~traceql
{
  resource.service.name = "checkout"
  && span:kind = server
}
| quantile_over_time(span:duration, .95)
~~~

**Title:** Checkout server span duration p95

**Description:**

> p95 duration của server spans checkout được lưu trong Tempo, tính từ TraceQL metrics theo cửa sổ/bước query hiện tại. Chỉ đo spans được giữ lại, có thể không đại diện toàn bộ requests nếu tracing chịu sampling hoặc thiếu instrumentation.

### 10.1. Span khác request

Một request có thể sinh nhiều internal/client spans; `{} | rate()` là **span rate**, không phải request rate. Ngay cả khi chỉ chọn `span:kind = server`, cần xác minh instrumentation tạo server spans đại diện cho requests trước khi diễn giải.

### 10.2. Sampling và retention

Head/tail sampling có thể thay đổi population; p95 từ stored traces có thể khác p95 đo bằng request histogram của Prometheus. Trace retention giới hạn dữ liệu; không thể khẳng định “không có request lỗi” nếu traces hết hạn hoặc chưa ingest.

### 10.3. Khi đặt cạnh Prometheus panel

Nếu panel A lấy p95 từ Prometheus histogram còn panel B lấy p95 từ spans Tempo, title và Description phải nêu rõ nguồn/population. Hai giá trị không nhất thiết bằng nhau, nhất là khi tracing sampled.

## 11. Variables, transformations và expressions làm đổi nghĩa số

Description phải phản ánh **toàn bộ phép biến đổi trước khi render**, không chỉ query đầu tiên.

### 11.1. Variables thay đổi population

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[5m])
)
~~~

Khi chọn All services, query trả nhiều series group by service. Nếu bỏ `by (service)`, kết quả có thể là một tổng của tất cả services được chọn. Description nên nói “theo từng service” hoặc “tổng các services được chọn”, không viết chung chung “requests của service”.

Multi-value/All variable có thể khiến phạm vi mở rộng. Nếu trộn staging và production, kết quả tổng hợp có thể che incident chỉ xảy ra ở một môi trường; phải chỉ rõ environment và chính sách lọc.

### 11.2. Transformations

Panel có thể lấy từ hai queries A, B rồi dùng transformations để join, add field from calculation, reduce hoặc filter. Nếu value hiển thị là `A/B×100` nhưng Description chỉ ghi “A”, mô tả đã sai.

~~~text
Query A: số requests lỗi
Query B: tổng requests
Transformation: A / B * 100
Reduction: Last non-null
Visualization: Stat
~~~

**Description:**

> Tỷ lệ lỗi = A/B × 100 trên requests thuộc cùng population; Stat hiển thị giá trị không null cuối cùng sau transformation. Không có mẫu số hợp lệ thì không được kết luận 0% lỗi.

Khi join A/B, cần bảo đảm hai queries có timestamp, labels, population và unit tương thích. Nếu join/matching khác nhau, kiểm tra bằng **Inspect → Data**.

### 11.3. Expressions và recording rules

Nếu dùng Grafana expressions hoặc Prometheus recording rules, công thức thực tế có thể nằm ngoài panel query nhìn thấy ngay. Description nên nêu tên metric dẫn xuất và dẫn tới nguồn định nghĩa:

~~~text
SLI availability = good_requests / eligible_requests × 100.
Chi tiết eligibility, exclusions và window: Runbook SLI-Checkout.
~~~

Không cần chép toàn bộ recording rules vào Description, nhưng phải xác định owner, phiên bản và nơi truy cứu định nghĩa.

## 12. Time range, step, reduction và No data

Đây là nhóm yếu tố dễ tạo giá trị đúng cú pháp nhưng gây hiểu nhầm.

### 12.1. Ba tầng thời gian

| Tầng | Ví dụ | Cần hiểu gì? |
|---|---|---|
| Dashboard time range | Last 6 hours | Phạm vi lịch sử đang quan sát |
| Query range/window | rate(counter[5m]) | Mỗi điểm dùng 5 phút dữ liệu |
| Query resolution/step | 1m | Khoảng cách giữa hai điểm biểu đồ |

Last 6 hours không có nghĩa mỗi điểm tính trên 6 giờ. Bước 1 phút không thay cửa sổ rate 5 phút thành 1 phút.

### 12.2. Stat reduction

Stat có thể hiển thị **Last**, **Last non-null**, **Mean**, **Max**, **Min** hoặc reducer khác tùy cấu hình. Các reducers cho kết quả khác nhau:

- **Last:** giá trị điểm cuối khi có dữ liệu.
- **Last non-null:** giá trị không null cuối trong tập dữ liệu trả về, có thể cũ hơn mốc hiện tại.
- **Mean:** trung bình các điểm query trả về, không nhất thiết bằng trung bình theo request population.
- **Max:** giá trị lớn nhất trong các điểm, không phải p95/p99.

Description cho Stat phải nói “hiện tại”, “cao nhất trong 1 giờ” hay “trung bình các điểm”, đồng thời kiểm tra staleness. Không ghi “current” nếu reducer có thể lấy giá trị cũ mà người xem không biết.

### 12.3. Max data points và Min interval

Grafana có **Max data points** và **Min interval** trong query options. Các tùy chọn này ảnh hưởng số điểm/độ phân giải query, có thể làm biểu đồ mượt hoặc che spike ngắn. Đừng mô tả “mọi mẫu 1 giây” nếu panel/downsampling chỉ hiển thị một điểm mỗi phút.

### 12.4. No data, null, zero và stale

| Hiển thị | Ý nghĩa có thể có | Không nên kết luận |
|---|---|---|
| 0 | Query trả số 0 | “Mọi telemetry đều hoạt động” |
| No data | Không có series/điểm hợp lệ | “Không có lỗi” |
| Null/gap | Mất mẫu, không match, không thể tính | “Giá trị thực tế bằng 0” |
| NaN/Inf | Chia 0 hoặc phép tính không hữu hạn | “0%” hay “100%” nếu chưa kiểm tra |
| Last non-null cũ | Giá trị trước khi mất dữ liệu | “Hiện tại vẫn như cũ” |

Nếu dùng value mapping để thay No data bằng “Healthy” hoặc 0, cần bảo đảm riêng từ telemetry health; thông thường không nên làm thế.

## 13. Nguyên tắc thiết kế cho mô tả đọc nhanh

### 13.1. Viết theo thứ tự ưu tiên

1. **Định nghĩa metric:** câu đầu tiên.
2. **Population và cửa sổ:** tránh nhầm phạm vi.
3. **Giới hạn chính:** caveat có tác động lớn nhất tới quyết định.
4. **Link:** mở runbook hoặc metric specification khi cần.

Đừng mở đầu bằng “Biểu đồ theo dõi hiệu năng hệ thống” nếu không giải thích giá trị. Tránh câu “Metric dùng để kiểm tra lỗi” mà không nêu lỗi được tính thế nào.

### 13.2. Viết title, unit và legend nhất quán

| Chưa tốt | Cải thiện |
|---|---|
| “Latency” | “Checkout — HTTP p95 duration (ms)” |
| “Error %” | “Checkout — HTTP 5xx ratio (%)” |
| “Usage” | “Node memory used estimate (%)” |
| “Count” | “Loki error log entries / 5m” |
| “Requests” (query đếm spans) | “Server span rate (spans/s)” |

Legend nên nêu service, route, instance hoặc label phân nhóm thực tế. Đừng chỉ để “A”, “B”, “C” nếu người xem không hiểu đó là dimension nào.

### 13.3. Không chỉ dựa vào màu

Không dùng màu đỏ như định nghĩa lỗi duy nhất. Màu thay đổi theo theme, overrides, thresholds hoặc cách người xem nhận biết màu. Title/legend/tooltip cần chứa tên metric và đơn vị; thresholds phải gắn với giá trị rõ.

### 13.4. Mô tả phải phản ánh ranh giới dữ liệu

- **Nguồn:** Prometheus/Loki/Tempo hay recording rule.
- **Environment:** production, staging hoặc hỗn hợp.
- **Population:** request, response, session, event, span, host hoặc container.
- **Aggregation:** theo service, route, instance, cluster, tổng hay average.
- **Sampling/retention:** khi ảnh hưởng đáng kể đến kết quả.
- **Thời gian:** dashboard timezone và cửa sổ query khi có rủi ro nhầm.

Không cần nhét mọi thành phần vào mỗi Description. Chỉ giữ phần ảnh hưởng trực tiếp tới ý nghĩa số và quyết định của người dùng.

### 13.5. Giữ bí mật ngoài mô tả và liên kết

Description, title, annotations và links có thể xuất hiện trong screenshot, export hoặc dashboard được chia sẻ. Không nhúng API tokens, cookies, customer email, hostname nhạy cảm hoặc raw logs. Link tới runbook cần đúng quyền; không truyền credentials qua URL.

## 14. Quy trình viết và kiểm tra Description

~~~mermaid
flowchart TD
    A[Chọn panel và câu hỏi vận hành] --> B[Đọc query, datasource, transformations]
    B --> C[Xác định đại lượng, unit và population]
    C --> D[Xác định window, grouping và reducer]
    D --> E[Chọn giới hạn diễn giải quan trọng nhất]
    E --> F[Viết 1 đến 3 câu Description]
    F --> G[Kiểm tra Unit, legend, threshold]
    G --> H[Đọc lại như Viewer, thử variables và time range]
    H --> I{Có hiểu nhầm hoặc sai lệch?}
    I -->|Có| B
    I -->|Không| J[Lưu dashboard và gắn owner/runbook]
~~~

### 14.1. Mẫu chuẩn có thể sao chép

~~~text
Đo: [Đại lượng thực tế].
Tính: [Tử số/mẫu số, hàm, cửa sổ và cách tổng hợp].
Phạm vi: [Service/instance/route, unit].
Lưu ý: [Giới hạn quan trọng nhất; hành động khi No data].
~~~

Đây là **mẫu nội dung**, không phải format bắt buộc của Grafana. Với nhiều panels, có thể viết một đoạn 40–70 từ thay vì bốn dòng.

### 14.2. Kiểm tra chống “mô tả cũ, query mới”

Mỗi lần đổi selector, aggregation, reduction, unit, expression hoặc data source, phải rà soát Description. Các thay đổi dễ bị quên:

- Đổi filter 5xx thành 4xx+5xx mà title vẫn ghi “server errors”.
- Đổi [5m] thành [$__rate_interval] nhưng Description vẫn ghi “5 phút”.
- Từ một service sang All services nhưng Description vẫn nói checkout.
- Từ per-instance sang tổng mọi instances.
- Đổi Prometheus histogram sang Tempo TraceQL metrics làm thay đổi sampling semantics.
- Đổi Stat reducer từ Last sang Max nhưng title vẫn ghi “hiện tại”.

Nếu dashboard được provision bằng JSON/YAML/Terraform, đưa Description vào version-controlled artifact và review cùng query. Đừng coi Description là phần trang trí nằm ngoài quy trình thay đổi.

## 15. Lab — Chỉnh năm panel có mô tả mơ hồ

### 15.1. Chuẩn bị

Cần Grafana với quyền tạo/sửa dashboard lab, Prometheus data source chứa metrics demo hoặc dữ liệu được phép dùng, và tài khoản Viewer để kiểm tra. Nếu có Loki/Tempo, dùng nguồn lab tương ứng; không bắt buộc để hoàn thành phần metrics.

Nếu metrics/labels trong ví dụ không tồn tại, thay bằng schema thực tế. Không tạo số liệu giả rồi báo cáo như số liệu production.

### 15.2. Bước 1 — Panel “Request rate”

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

**Description gợi ý:**

> Tốc độ HTTP requests/giây, tính bằng rate của request counters trong cửa sổ 5 phút, nhóm theo service ở production. Không phải số người dùng duy nhất; mất scrape có thể làm thiếu traffic.

### 15.3. Bước 2 — Panel “Error %”

Dùng query tỷ lệ 5xx ở mục 6. Đặt title “HTTP 5xx ratio (%)”, unit Percent (0–100), Description nêu tử số, mẫu số, window và caveat khi traffic = 0. Đặt request rate cạnh nó.

### 15.4. Bước 3 — Panel “Latency”

Dùng query p95 ở mục 7. Đặt title “Checkout p95 request duration by route”; unit duration. Description nhắc histogram bucket approximation, 5-minute window và scope instrumentation.

### 15.5. Bước 4 — Panel “Memory used”

Dùng Linux Node Exporter metric ở mục 8. Đặt Percent (0–100); Description giải thích MemAvailable khác MemFree và đây là host estimate, không phải memory container.

### 15.6. Bước 5 — Panel “Error count”

Nếu có Loki, dùng LogQL ở mục 9. Đặt title “Error log entries / 5m”; Description nêu đó là log lines, không phải requests lỗi. Một request có thể tạo nhiều lines.

### 15.7. Bước 6 — Kiểm tra variables và biên dữ liệu

1. Đổi service/environment, xác minh Description không gọi sai phạm vi.
2. Đổi time range 30 phút thành 6 giờ, phân biệt dashboard range với rate window.
3. Chuyển từ một service sang All, xem aggregation còn hợp lý không.
4. Kiểm tra panel khi không có dữ liệu hoặc metric mất scrape.
5. Với Stat, đổi reducer Last/Max để thấy Description phải thay.
6. Kiểm tra tooltip và subtitle trên hai kích thước màn hình.
7. Cho Viewer không biết query đọc panel; hỏi họ metric đo gì, population nào, caveat chính là gì.

### 15.8. Biên bản kiểm thử

| Panel | Đo gì? | Công thức + window? | Population/unit? | Caveat? | Viewer hiểu đúng? |
|---|---|---|---|---|---|
| Request rate | Có | Có | Có | Có | Cần kiểm chứng |
| HTTP 5xx ratio | Có | Có | Có | Có | Cần kiểm chứng |
| p95 duration | Có | Có | Có | Có | Cần kiểm chứng |
| Memory used | Có | Có | Có | Có | Cần kiểm chứng |
| Error logs | Có | Có | Có | Có | Cần kiểm chứng |

**Điều kiện hoàn thành:** không mở query editor vẫn có thể diễn đạt công thức bằng lời, phân biệt unit và population, và nêu ít nhất một giới hạn của từng panel.

## 16. Lỗi thường gặp, chẩn đoán và chỉnh sửa

| Lỗi | Vì sao nguy hiểm? | Cách sửa |
|---|---|---|
| Title “Users affected” nhưng query đếm requests | Đánh đồng requests với users | Đổi title hoặc thiết kế distinct-user metric |
| “Error rate” không có mẫu số | Không rõ rate/ratio | Ghi “5xx ÷ all responses × 100” hoặc “5xx/s” |
| Description không nói window | Nhầm rate 5 phút với cả dashboard range | Nêu [5m] hoặc cửa sổ rate động |
| Query đổi thành dynamic interval nhưng giữ “5m” | Sai khi dashboard zoom | Rà soát Description cùng query |
| p95 có Unit Percent | Nhầm percentile với tỷ lệ % | Đặt unit duration |
| p95 được gọi là average | Sai quantile semantics | Viết “ước lượng phân vị 95” |
| Memory used = MemTotal − MemFree | Sai về reclaimable cache | Dùng MemAvailable và giải thích host semantics |
| CPU non-idle gọi compute busy | Có thể gộp iowait/steal | Đổi title/description hoặc công thức |
| Ratio No data được hiện 0% | Che mất scrape/ratio không xác định | Kiểm tra traffic và telemetry |
| Stat reducer Max nhưng title “current” | Giá trị có thể cũ/cao nhất | Nêu “max trong time range” |
| Log count được gọi error requests | Log lines không ánh xạ 1:1 | Ghi “log entries” |
| TraceQL p95 được gọi traffic p95 | Trace sampling có thể thiên lệch | Nêu p95 của stored spans |
| All chọn nhiều services nhưng title vẫn một service | Sai phạm vi | Sửa title/legend/description |
| Mô tả dài và khó đọc | Người xem bỏ qua | Giữ 1–3 câu, link runbook |
| Link chứa credential/PII | Lộ dữ liệu | Dùng link authenticated không nhúng secrets |

### 16.1. Quy trình kiểm chứng khi người đọc nghi số sai

1. Mở Description để xem định nghĩa và caveat.
2. Kiểm tra Unit và reducer trong panel options.
3. Mở **Inspect → Data** để xem giá trị và labels thực tế.
4. Mở Query editor để xem selectors, window, aggregation và expressions.
5. Xem transformations, overrides, value mappings và query options.
6. Đối chiếu nguồn độc lập nếu có.
7. Cập nhật query **và** Description, lưu dashboard version mới.

### 16.2. Checklist review trước publish

- [ ] Title cho biết đại lượng, đối tượng và khi cần thì đơn vị.
- [ ] Description nêu công thức bằng lời, không chỉ chép tên metric.
- [ ] Tử số/mẫu số có cùng population.
- [ ] Window của rate/quantile khác dashboard time range đã được làm rõ.
- [ ] Aggregation theo service/instance/route được nêu khi cần.
- [ ] Unit đúng với hệ số nhân 100, seconds/bytes.
- [ ] Stat reducer khớp Description.
- [ ] No data/NaN/zero không bị đánh đồng.
- [ ] Sampling, retention, scrape gaps và histogram approximation được nêu khi quan trọng.
- [ ] Variables nhiều giá trị/All không khiến mô tả sai.
- [ ] Tooltip/subtitle không quá dài; Viewer có thể đọc.
- [ ] Không chứa secrets, PII hoặc link vượt quyền.
- [ ] Owner/runbook/metric definition có thể truy cứu.

## 17. Bài tập tự kiểm tra

### Bài tập A — Phần trăm lỗi

Panel có query HTTP 5xx responses chia tất cả responses nhân 100. Title viết “2% customers failed”. Sai ở đâu?

**Đáp án:** mẫu số là responses, không phải customers. Đổi title thành “HTTP 5xx ratio (%)”, nêu population, window và caveat retries/multiple requests.

### Bài tập B — Rate window

Dashboard Last 24 hours, query `rate(requests_total[5m])`. Description ghi “request rate trung bình trong 24 giờ”. Đúng không?

**Đáp án:** không. Đó là các điểm rate tính trên cửa sổ 5 phút trải qua 24 giờ, không phải một phép tính duy nhất trên 24 giờ.

### Bài tập C — p95

Panel p95 = 700 ms. Người xem nói “95% khách hàng có latency 700 ms”. Hãy sửa.

**Đáp án:** đó là phân vị 95 của observations trong population đo; không đồng nghĩa mỗi khách hàng được đo một lần, và số là ước lượng nếu dùng classic histogram.

### Bài tập D — CPU 85%

Query CPU `1 - idle` cho 85%. Có thể nói CPU chạy compute 85%?

**Đáp án:** chưa; non-idle có thể gồm iowait/steal. Dùng công thức rõ hơn và xem CPU saturation/queue/PSI.

### Bài tập E — Stat “hiện tại”

Stat dùng Max reduction trên Last 1 hour. Description ghi “CPU hiện tại”. Sửa?

**Đáp án:** ghi “CPU lớn nhất trong một giờ đã chọn” hoặc dùng reducer thích hợp và kiểm tra staleness.

### Bài tập F — Logs

Loki trả 500 log lines chứa ERROR trong 5 phút. Có thể ghi “500 requests lỗi”?

**Đáp án:** không. Một request có thể ghi nhiều hoặc không ghi log; cần metric đếm requests để báo cáo request errors.

### Bài tập G — Trace sampling

TraceQL metrics p95 span = 150 ms, Prometheus request histogram p95 = 400 ms. Có thể kết luận một nguồn sai?

**Đáp án:** chưa. Kiểm tra selection, sampling, instrumentation, population, windows và histogram buckets; hai nguồn có thể đo tập khác nhau.

### Bài tập H — No data

Error ratio No data vì mẫu số không traffic và exporter mất scrape. Có nên đổi thành 0%?

**Đáp án:** không. Ratio không xác định hoặc telemetry thiếu; 0% tạo kết luận sai rằng không có lỗi.

### Bài tập I — Đổi query

Panel từng tính per-instance, nay đổi thành tổng mọi instances. Description vẫn ghi “mỗi host”. Sửa thế nào?

**Đáp án:** cập nhật title/description/legend thành tổng trên instances được chọn, kiểm tra transforms và variable All.

### Checklist hoàn thành

- [ ] Viết Description theo khung Đo gì → Tính ra sao → Phạm vi → Giới hạn.
- [ ] Chọn tooltip/subtitle theo mức độ quan trọng.
- [ ] Diễn đạt đúng rate, ratio, grouping và percentile.
- [ ] Phân biệt request, response, log entry, span và customer.
- [ ] Giải thích window, step, dashboard range và Stat reducer.
- [ ] Chọn Unit và legend phù hợp.
- [ ] Nêu giới hạn instrumentation, sampling, retention và No data.
- [ ] Chỉnh Description khi query, transform hoặc variable thay đổi.
- [ ] Kiểm thử cách hiểu với Viewer trước publish.

## 18. Tài liệu tham khảo chính thức

- [Grafana — Configure panel options: Title, Description, As subtitle](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-panel-options/).
- [Grafana — Configure standard options: Unit, Min/Max, Decimals](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-overrides/).
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/).
- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/stat/).
- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/).
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/).
- [Grafana Loki — LogQL metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/).
- [Grafana Tempo — TraceQL metrics](https://grafana.com/docs/tempo/latest/metrics-from-traces/metrics-queries/).

**Ghi nhớ:** một panel đáng tin không chỉ hiển thị số mà còn cho biết **số đó đo gì, được tính ra sao, áp dụng cho population nào và có những giới hạn gì**. Dùng Description ngắn, đúng với query/transformation/reducer; nêu window, unit, aggregation và caveat quan trọng. Không biến request ratio thành customer impact, p95 thành average, log count thành error requests, hay No data thành zero. Khi công thức thay đổi, mô tả phải được rà soát cùng lúc để dashboard tiếp tục hỗ trợ quyết định đúng.
