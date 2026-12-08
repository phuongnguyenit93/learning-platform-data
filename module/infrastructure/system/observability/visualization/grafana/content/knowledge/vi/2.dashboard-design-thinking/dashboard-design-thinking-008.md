# Xác định nguồn, đơn vị và giới hạn diễn giải cho từng chỉ số trong dashboard Grafana

## 1. Vì sao cần mô tả từng chỉ số trước khi thiết kế panel?

Một dashboard có thể hiển thị đường biểu diễn rất mượt, số lớn nổi bật và ngưỡng màu rõ ràng nhưng vẫn đưa người xem đến kết luận sai. Ví dụ, con số **0,8** trên panel CPU có thể là **0,8 lõi CPU đang sử dụng**, **80% của một lõi**, hoặc **0,8%** nếu biểu thức và đơn vị không được ghi rõ. Tương tự, một panel ghi “Error rate” có thể đo **request HTTP 5xx / tất cả request**, **số dòng log mức ERROR mỗi giây**, hoặc **tỷ lệ trace lỗi trong tập trace được tìm thấy**. Ba phép đo này không tương đương.

Trong phần **Tư duy dashboard** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`, người học cần xác định ba thuộc tính cho **mỗi chỉ số (indicator)** trước khi chọn Time series, Stat, Gauge hay Table:

1. **Nguồn (source/provenance):** Ai phát sinh dữ liệu, qua pipeline nào, được lưu ở đâu và query nào tạo ra giá trị này?
2. **Đơn vị (unit):** Giá trị là số đếm, tốc độ, tỷ lệ, thời lượng, dung lượng hay phân vị? Giá trị thô và đơn vị hiển thị có khớp nhau không?
3. **Giới hạn diễn giải (interpretation limits):** Giá trị áp dụng cho tập đối tượng nào, cửa sổ thời gian nào, cách tổng hợp nào và những điều **không thể kết luận** từ nó?

Ba thuộc tính này tạo thành **hợp đồng ngữ nghĩa của chỉ số**: bất kỳ người vận hành nào mở dashboard cũng có thể truy ngược đến phép đo, giải thích cách tính và biết khi nào kết quả mất ý nghĩa.

> **Nguyên tắc:** Tên panel, query, đơn vị, phạm vi lọc và câu mô tả phải nói cùng một điều. Nếu thiếu một thành phần, dashboard có thể chính xác về mặt kỹ thuật nhưng gây hiểu nhầm về mặt vận hành.

## 2. Xác định nguồn: lần từ tác nhân đo đến panel

Trong Grafana, **data source** là cấu hình kết nối đến backend, không nhất thiết là nơi dữ liệu được tạo ra. Muốn xác định nguồn gốc một chỉ số, cần nhìn rộng hơn data source dropdown của panel.

```mermaid
flowchart LR
    A[Ứng dụng / host / exporter<br/>phát sinh telemetry]
    B[Agent / collector / scrape<br/>thu thập, lọc, gắn nhãn]
    C[(Backend<br/>Prometheus / Loki / Tempo)]
    D[Grafana data source<br/>endpoint, quyền, UID]
    E[Query<br/>lọc, tổng hợp, thời gian]
    F[Panel<br/>transformation, unit]
    G[Dashboard<br/>time range, variables]
    A --> B --> C
    C <--> D
    D --> E --> F --> G
```

Ví dụ, panel “Checkout p95 latency” có thể hình thành từ **instrumentation trong HTTP server** → exporter/endpoint metrics → Prometheus scrape → Prometheus data source `prom-prod` → PromQL `histogram_quantile(...)` → Time series với đơn vị giây. **Tên `prom-prod` chưa đủ để giải thích nguồn**: người viết dashboard còn cần biết metric đo tại server hay client, đã bao phủ mọi request chưa, các nhãn nào đại diện dịch vụ và histogram có bucket phù hợp không.

### Phiếu truy vết nguồn tối thiểu

| Thông tin | Câu hỏi kiểm chứng | Ví dụ minh họa |
|---|---|---|
| **Đối tượng đo** | Đo dịch vụ, pod, host, ingress hay dependency nào? | HTTP server của `checkout`, môi trường `prod` |
| **Điểm phát sinh** | Metric do ứng dụng, proxy, collector hay exporter nào tạo? | Instrumentation HTTP phía server |
| **Đường thu thập** | Pull/scrape hay push? Có lọc, đổi tên, gắn nhãn hoặc sampling? | Prometheus scrape mỗi 15 giây |
| **Backend và data source** | Dữ liệu nằm ở đâu, Grafana trỏ UID/endpoint nào? | Prometheus, data source `prom-prod` |
| **Tên và nhãn thực tế** | Metric/label có tồn tại, có thống nhất giữa các instance? | `http_requests_total{service="checkout",environment="prod"}` |
| **Query và biến** | Query nào tạo số, biến lọc chèn ra sao? | `sum(rate(...[$__rate_interval]))` |
| **Biến đổi tại panel** | Có join, reduce, phép tính hoặc lọc trường sau query không? | Lấy giá trị cuối để hiển thị Stat |
| **Độ tươi và độ phủ** | Thời điểm mẫu mới nhất, scrape lỗi, dữ liệu bị thiếu? | Một pod ngừng scrape làm thiếu traffic |

Đối với một metric quan trọng, nên lưu câu trả lời trong mô tả panel, tài liệu vận hành hoặc danh mục chỉ số của nhóm. Việc này đặc biệt hữu ích khi nhiều dashboard dùng chung một query hoặc khi thay đổi collector, tên nhãn và nguồn dữ liệu.

### Ba nguồn tín hiệu không mặc nhiên có cùng mẫu số

| Tín hiệu | Nguồn thường dùng trong Grafana | Dữ liệu ghi nhận | Giới hạn gốc cần hỏi |
|---|---|---|---|
| **Metrics** | Prometheus hoặc backend tương thích | Mẫu số theo thời gian từ counter, gauge, histogram | Có scrape đầy đủ? Metric đo request ở tầng nào? Bộ nhãn có loại trừ instance nào không? |
| **Logs** | Loki | Dòng log và nhãn stream | Có log bị lọc, trùng, thất lạc? Một request tạo bao nhiêu log? |
| **Traces** | Tempo | Trace/span của các request được instrument | Có head/tail sampling, thiếu span hoặc mất trace context? Trace được lưu có đại diện toàn bộ request không? |

**Không dùng số log lỗi hoặc số trace lỗi làm mẫu số thay thế cho HTTP request nếu chưa chứng minh cách thu thập và tính đại diện.** Chúng có thể hữu ích để giải thích *vì sao* metric biến động, nhưng không tự chứng minh tỷ lệ lỗi của toàn bộ request.

## 3. Xác định loại phép đo trước khi chọn đơn vị

Metric thô thường thuộc những loại sau; loại metric quyết định cách truy vấn và giải thích kết quả.

| Kiểu dữ liệu | Ý nghĩa của giá trị thô | Truy vấn/hiển thị phù hợp | Lỗi diễn giải thường gặp |
|---|---|---|---|
| **Counter** | Tổng số tích lũy, thường tăng rồi có thể reset khi process khởi động lại | `rate()` lấy tốc độ/giây; `increase()` ước lượng mức tăng trong cửa sổ | Coi tổng counter là lưu lượng hiện tại; lấy `rate(sum(counter))` khiến reset khó xử lý đúng |
| **Gauge** | Giá trị tại thời điểm đo, có thể tăng/giảm | Lấy gần nhất, trung bình, max/min theo mục tiêu | Lấy `rate()` cho mọi gauge; coi giá trị cũ là giá trị hiện tại |
| **Classic histogram** | Nhiều counter `*_bucket`, kèm `_sum`, `_count` cho phân phối | `histogram_quantile()` trên tốc độ bucket; rate từ `_sum/_count` cho trung bình | Lấy trung bình các p95, gộp histogram không tương thích hoặc coi p95 là request chậm nhất |
| **Summary** | Số đếm, tổng và có thể có quantile được tính tại client | Rate `_sum/_count` cho trung bình; quantile theo instance khi thích hợp | Trung bình/gộp các quantile của nhiều instance rồi gọi là p95 toàn dịch vụ |
| **Log event** | Dòng/sự kiện log có thời điểm và nội dung | LogQL lọc, đếm hoặc tính rate dòng log | Coi một dòng `ERROR` tương đương một HTTP 5xx |
| **Trace/span** | Đường thực thi của một request, độ dài từng span | Tra cứu theo trace ID hoặc TraceQL, xem waterfall | Ngoại suy một trace được chọn thành phân vị/tỷ lệ toàn hệ thống |

Grafana có thể áp dụng **transformations** như Reduce, Join và Organize fields, nhưng transformations không sửa được sự khác biệt gốc giữa counter, gauge và histogram. Nếu định nghĩa chỉ số không hợp lệ tại backend, đổi hình thức panel không làm phép đo đúng hơn.

### Ba khái niệm dễ bị gọi chung là “rate”

Giả sử ứng dụng đã xử lý 30.000 request trong 5 phút và 600 request trả HTTP 5xx:

- **Số đếm lỗi:** 600 request lỗi trong 5 phút, đơn vị **requests**.
- **Tốc độ lỗi trung bình:** `600 / 300 = 2` request lỗi/giây, đơn vị **requests/s**.
- **Tỷ lệ lỗi:** `600 / 30.000 = 0,02 = 2%`, là **tỷ số không thứ nguyên** biểu diễn dưới dạng phần trăm.

Các chỉ số trên có ý nghĩa khác nhau. “Error rate” trong tên panel thường mơ hồ; nên viết **HTTP 5xx ratio (%)** hoặc **5xx requests/s** cho đúng công thức. Nếu số request và số lỗi không được tính trên **cùng phạm vi** và **cùng thời gian**, phép chia có thể vô nghĩa dù Grafana vẫn vẽ được đường.

## 4. Chọn đơn vị hiển thị: giữ nhất quán từ query đến trục biểu đồ

Grafana cho phép chọn field unit ở lớp panel. Unit thường giúp **định dạng** con số, tỷ lệ và tiền tố; nó không thay đổi bản chất phép đo ở backend. Một số kiểu đơn vị tự co giãn theo bậc lớn, vì vậy trước tiên phải hiểu đơn vị đầu ra của query.

| Giá trị query | Đơn vị thực | Gợi ý unit ở Grafana | Cảnh báo |
|---|---|---|---|
| `rate(http_requests_total[5m])` | request/giây | `req/s` hoặc đơn vị tốc độ tự định nghĩa | Không ghi “requests” nếu chưa tích phân theo thời gian |
| `increase(http_requests_total[5m])` | request trong cửa sổ 5 phút (ước lượng) | `requests` / số đếm | Giá trị `increase()` có thể không nguyên vì ngoại suy đầu/cuối cửa sổ |
| `failed / total = 0.023` | tỷ số 0–1 | **Percent (0.0–1.0)** → 2,3% | Không nhân thêm 100 nếu đã dùng kiểu unit này |
| `100 * failed / total = 2.3` | phần trăm 0–100 | **Percent (0–100)** → 2,3% | Chọn nhầm kiểu unit sẽ phóng đại hoặc thu nhỏ 100 lần |
| Histogram duration `_seconds` | giây | `seconds (s)` hoặc đổi query rồi chọn milliseconds | Không đổi đơn vị hai lần |
| `*_bytes` | byte | `bytes (IEC)` hoặc `bytes (SI)` theo quy ước | 1 MiB = 1.048.576 B; 1 MB = 1.000.000 B |
| `rate(container_cpu_usage_seconds_total[5m])` | **CPU cores**, vì CPU-second/second | `cores` | 0,8 cores không nhất thiết là 80% CPU; cần mẫu số năng lực/quota rõ ràng |
| Queue depth, active requests | số đối tượng tại một thời điểm | `items`, `requests` hoặc `none` với tên rõ | Gauge không đại diện tổng số xử lý trong cửa sổ |
| p95 latency | thời lượng tại phân vị 95 | `seconds (s)` | p95 không phải max, cũng không phải “95% request thành công” |

**Đổi đơn vị có thể làm sai so sánh.** Ví dụ, `0,8 cores` là mức sử dụng khoảng 80% của **một lõi** nhưng 20% của **bốn lõi** nếu mẫu số là bốn lõi có sẵn; trong hệ thống quota, mẫu số phải dựa trên quota/limit phù hợp của workload và phương pháp đo. Đặt unit `%` trực tiếp lên số cores sẽ tạo ra một tỷ lệ vô căn cứ.

Với độ trễ, ứng dụng có thể xuất `duration_seconds` trong khi log in thời gian `ms`. Query trả `0,25` từ metric seconds tương đương **250 ms**; nếu Grafana được cấu hình unit seconds thì nó có thể chọn cách hiển thị thuận tiện. Nếu query đã nhân `1000` để ra ms, hãy đổi unit panel tương ứng. Ghi rõ đơn vị ở title/description khi người xem phải so sánh nhiều hệ thống.

## 5. Giới hạn diễn giải bắt đầu từ mẫu số và phạm vi quan sát

Một chỉ số chỉ có ý nghĩa khi ta biết **ai được tính**, **ai bị loại**, **cửa sổ thời gian** và **cách tổng hợp**.

### 5.1. Population và nhãn lọc

Giả sử panel tỷ lệ lỗi dùng:

```promql
sum(rate(http_requests_total{service="checkout",environment="prod",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout",environment="prod"}[5m]))
```

Phép đo chỉ áp dụng cho **những request được đếm trong `http_requests_total`** có cùng `service=checkout` và `environment=prod`, trong cửa sổ tính rate 5 phút. Nó **không tự bao phủ** lỗi xảy ra trước khi request đến nơi phát metric (ví dụ lỗi ở ingress), request bị drop trước khi đo hoặc các instance không được scrape. Nếu các series thiếu nhãn `status`, cách lọc tử/mẫu cũng cần được kiểm tra.

Đổi `service` hoặc `environment` ở panel hoặc dashboard là đổi **population**. Khi so sánh trước/sau triển khai, phải đảm bảo hai giai đoạn dùng cùng tập đối tượng và cùng điểm đo, hoặc ghi rõ khác biệt.

### 5.2. Cửa sổ thời gian và bước lấy mẫu

- `rate(counter[5m])` ước lượng tốc độ trung bình theo **cửa sổ trượt 5 phút**; mỗi điểm trên đồ thị là một ước lượng mới.
- `increase(counter[1h])` ước lượng mức tăng trong **một giờ**; không nên gắn unit `req/s`.
- **Dashboard time range** (ví dụ 6 giờ) quy định vùng dữ liệu đang xem; nó không nhất thiết bằng **cửa sổ thống kê** (5 phút) trong mỗi query.
- **Query step/resolution**, scrape interval và refresh interval ảnh hưởng độ mịn, độ trễ hiển thị và chi phí truy vấn. Chúng không biến giá trị trong khoảng 5 phút thành giá trị tức thời.

Trong dashboard Prometheus, `$__rate_interval` thường là lựa chọn thực tế cho các phép `rate()` vì gắn với độ phân giải và khoảng scrape; tuy nhiên khi mô tả chỉ số, cần ghi rõ đây là **cửa sổ có thể thay đổi** theo cấu hình. Nếu cần so sánh nghiêm ngặt giữa các dashboard, chọn cùng quy tắc cửa sổ và giải thích nó.

### 5.3. Tổng hợp có thể đổi ý nghĩa của chỉ số

| Phép tổng hợp | Hợp lý khi | Không nên làm |
|---|---|---|
| `sum(rate(request_counter[5m]))` | Cộng traffic của nhiều instance thuộc cùng phạm vi dịch vụ | Cộng cả tầng ingress và backend nếu mỗi request bị đếm hai lần |
| `sum(error_rate) / sum(request_rate)` | Tính tỷ lệ lỗi có trọng số theo lưu lượng trên tổng population | Lấy `avg(error_ratio_per_pod)` khi mỗi pod có traffic rất khác nhau |
| `histogram_quantile(0.95, sum by (le) (rate(bucket[5m])))` | Gộp classic histogram **tương thích** về đơn vị và ranh giới bucket | Lấy trung bình các p95 đã tính cho từng pod/endpoint rồi gọi là p95 toàn dịch vụ |
| `avg_over_time(gauge[1h])` | Cần mức trung bình trong giờ của gauge lấy mẫu phù hợp | Gọi kết quả là “giá trị hiện tại” hoặc bỏ qua các khoảng thiếu dữ liệu |

**Ví dụ hiệu ứng trung bình sai:** pod A phục vụ 1.000 request với tỷ lệ lỗi 1%, pod B phục vụ 10 request với tỷ lệ lỗi 50%. Trung bình đơn giản hai tỷ lệ là **25,5%**. Tỷ lệ chung từ tổng số request lỗi và tổng số request là `(10 + 5) / (1000 + 10) ≈ 1,49%`. Để thiết kế đúng panel, phải quyết định đang báo cáo **tình trạng trung bình của pod** hay **tỷ lệ request lỗi chung của dịch vụ**.

### 5.4. Dữ liệu khuyết, số 0 và tính đại diện

**`No data` không đồng nghĩa với `0`.** Không có series có thể do không phát sinh traffic, scrape thất bại, nhãn lọc sai, retention, quyền hoặc ingest bị gián đoạn. Query chia cho tổng traffic bằng 0 có thể cho `NaN`, `No data` hoặc kết quả không hữu dụng, tùy biểu thức và xử lý. Không nên tự dùng `or vector(0)` hay `clamp_min()` để che mọi trường hợp nếu điều đó khiến người xem tưởng hệ thống khỏe mạnh.

Ngoài ra, một đường latency “ổn định” có thể chỉ phản ánh **những request thành công** nếu instrumentation đo loại request đó; trace được chọn có thể chịu **sampling bias**; số log lỗi có thể giảm vì pipeline Loki mất dữ liệu. Các vấn đề này phải xuất hiện trong cách giải thích và bước kiểm chứng nguồn.

## 6. Ví dụ thiết kế dashboard cho dịch vụ checkout

Giả định ứng dụng `checkout` phát metric HTTP từ phía server đến Prometheus; log JSON đến Loki; trace được lưu tại Tempo. Các metric và label dưới đây **là tên minh họa**: trước khi áp dụng, dùng **Grafana Explore** kiểm tra tên thật, định dạng telemetry, cardinality và mức độ bao phủ từng nguồn. Không mặc định mọi hệ thống có các metric/label này.

### 6.1. Bảng định nghĩa các panel trước khi xây dựng

| Panel dự kiến | Data source / tín hiệu | Query hoặc công thức lõi | Unit / cách hiển thị | Kết luận có thể rút ra | Không thể tự kết luận |
|---|---|---|---|---|---|
| **Checkout throughput** | Prometheus, counter `http_requests_total` | Tổng `rate(counter)` theo `service`, `environment` | requests/s; Time series | Tốc độ request **được instrument** trong cửa sổ | Tổng traffic bên ngoài điểm đo |
| **Checkout 5xx ratio** | Prometheus, cùng counter | `sum(rate(5xx)) / sum(rate(all))` | percent 0–1; Time series | Tỷ lệ response 5xx trong các request đã được tính | “Availability toàn hệ thống” nếu không bao gồm lỗi trước điểm đo |
| **Checkout p95 duration** | Prometheus, classic histogram `http_request_duration_seconds_bucket` | `histogram_quantile(0.95, sum by(le)(rate(bucket)))` | seconds; Time series | Phân vị 95 của phân phối thời lượng trong phạm vi đo | Thời lượng lớn nhất hoặc thời lượng của mọi loại request |
| **Checkout queue depth** | Prometheus, gauge giả định `checkout_queue_depth` | `sum(gauge)` nếu các shard không trùng lặp | items; Stat/Time series | Số mục đang chờ tại thời điểm được đo | Tốc độ xử lý hoặc tổng số request đã hoàn thành |
| **Error log lines/s** | Loki, JSON logs | `sum(rate({selector} | json | level="error" [5m]))` | lines/s; Time series | Tần suất **dòng log** có mức error được ingest | Tỷ lệ request HTTP 5xx |
| **Example trace** | Tempo, spans của `checkout` | Tìm trace theo service/time hoặc trace ID | thời lượng span/trace; Trace view/link | Đường đi của **trace được tìm thấy** | p95 hoặc tỷ lệ lỗi toàn bộ request nếu có sampling |

Mỗi panel nên có tiêu đề cụ thể, mô tả ngắn cho người trực ca và liên kết tới Explore để xác minh query. Việc gộp những panel này vào một dashboard giúp đối chiếu **ngữ cảnh thời gian và dịch vụ** chứ không làm các phép đo có cùng mẫu số.

### 6.2. Query metrics và cách ghi đơn vị

**Tốc độ request** từ counter (trả số request mỗi giây):

```promql
sum(
  rate(http_requests_total{service="checkout",environment="prod"}[$__rate_interval])
)
```

Đặt unit thành **requests/s** và ghi rõ phạm vi `checkout`/`prod`. Đường biểu diễn có độ trễ thống kê theo khoảng `$__rate_interval`, không phải số request chính xác tại một phần giây.

**Tỷ lệ HTTP 5xx** (kết quả là tỷ số 0–1):

```promql
sum(
  rate(http_requests_total{service="checkout",environment="prod",status=~"5.."}[$__rate_interval])
)
/
sum(
  rate(http_requests_total{service="checkout",environment="prod"}[$__rate_interval])
)
```

Đặt unit **Percent (0.0–1.0)**. Query không tự nói được lỗi từ gateway, DNS, timeout client chưa đến server. Mẫu số phải dương và metric phải được instrument nhất quán. Không gọi kết quả này là “tỷ lệ lỗi request end-to-end” khi chưa kiểm tra điểm đo.

**Độ trễ p95** với classic histogram có nhãn `le` (đầu ra theo **giây**):

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout", environment="prod"
    }[$__rate_interval])
  )
)
```

Kết quả là **ước lượng phân vị** phụ thuộc bucket và phân phối trong cửa sổ, không phải thời gian phản hồi của một request duy nhất. Khi muốn chia theo route, hãy giữ `route` trong phép tổng hợp `sum by (le, route)` rồi biểu diễn từng series, thay vì lấy trung bình các p95 theo route. Công thức trên dành cho **classic histogram**; native histogram hoặc summary cần cách truy vấn phù hợp kiểu dữ liệu thực.

### 6.3. Query logs và traces: hai tín hiệu giải thích, không thay thế traffic

**Tốc độ dòng log mức error** khi bản ghi JSON có trường `level` và stream có label `service`/`environment`:

```logql
sum(
  rate(
    {service="checkout",environment="prod"}
      | json
      | level="error" [5m]
  )
)
```

Đây là **log lines/s** trong Loki, không phải error requests/s. Một request có thể tạo nhiều dòng error, không tạo dòng nào, hoặc mức log `ERROR` không liên quan trực tiếp đến response 5xx. Parser `json` và filter `level` chỉ phù hợp khi log thực sự theo định dạng giả định; phải thử trong Explore và kiểm tra lỗi parse.

**Tra cứu trace** trong Tempo theo service (TraceQL minh họa):

```traceql
{ resource.service.name = "checkout" }
```

Trace hỗ trợ nhìn span nào chiếm thời gian, lời gọi nào lỗi và dependency nào liên quan. Nhưng không được đếm số trace trả về rồi coi đó là mẫu số request nếu sampling, retention, search limit hoặc instrumentation chưa được làm rõ. Nếu log chứa `trace_id`, có thể cấu hình derived field trong Loki và liên kết đến Tempo; nếu metrics có exemplars và hệ thống hỗ trợ, có thể liên kết từ điểm metric đến trace cụ thể.

### 6.4. Vì sao các panel có thể cho tín hiệu không khớp?

Trong cùng 5 phút, panel **5xx ratio** tăng lên 2%, nhưng **Error log lines/s** gần như không đổi. Các khả năng cần kiểm tra bao gồm: ứng dụng không log mọi lỗi HTTP, log pipeline bị lọc, log dùng `level="ERROR"` thay vì `level="error"`, tầng phát metric khác tầng phát log, hoặc khoảng thời gian và biến lọc chưa đồng nhất. Không kết luận một nguồn sai chỉ từ việc hai đường không có cùng hình dạng.

Tương tự, một trace chậm 8 giây không phủ định p95 trên histogram bằng 300 ms: trace đó có thể nằm ở phần đuôi phân phối hoặc được sampling ưu tiên. Khi cần xác minh, điều chỉnh dashboard time range, kiểm tra label/filter tại từng data source và truy vết trace ID đúng của request.

## 7. Viết “hộ chiếu chỉ số” để người khác đọc đúng dashboard

Trước khi thêm panel vào dashboard production, ghi tối thiểu các trường sau trong tài liệu quản trị hoặc mô tả của panel.

| Trường | Nội dung cần ghi | Ví dụ cho `Checkout 5xx ratio` |
|---|---|---|
| **Tên và câu hỏi vận hành** | Tên tránh mơ hồ và mục đích theo dõi | “Tỷ lệ HTTP 5xx tại checkout server là bao nhiêu?” |
| **Chủ sở hữu / điểm đo** | Nhóm chịu trách nhiệm, vị trí instrumentation | Nhóm checkout; HTTP server |
| **Nguồn và pipeline** | Backend, data source UID, cách ingest/scrape | Prometheus `prom-prod`; scrape server metrics |
| **Công thức** | Biểu thức đủ để tái tạo; tử số, mẫu số | `sum(rate(5xx)) / sum(rate(all))` với cùng selector |
| **Phạm vi** | Service, environment, region, route, loại request | `service=checkout`, `environment=prod`, mọi status được đếm |
| **Đơn vị và quy ước** | Giá trị raw, unit, trường hợp chuyển đổi | Tỷ số 0–1; Grafana hiển thị `%` |
| **Thời gian** | Query window, time range, độ tươi, refresh | Cửa sổ `$__rate_interval`; dashboard 1 giờ |
| **Giả định và thiếu sót** | Sampling, nhãn, request bị loại, no data | Không bao gồm 5xx trước HTTP server; thiếu scrape làm sai tỷ lệ |
| **Ngưỡng và hành động** | Ngưỡng có căn cứ, liên kết runbook | Đối chiếu SLO; xem log và trace trong cùng cửa sổ |

Tên ngắn trên panel giúp scan nhanh, còn **description** ghi rõ định nghĩa và giới hạn. Trong quy trình quản lý dashboard bằng provisioning, nên lưu các mô tả, unit và query cùng cấu hình được version control để tránh UI và tài liệu tách rời nhau. Phân quyền folder, dashboard và data source phải phù hợp để người trực vận hành có thể xem số liệu và mở Explore mà không vô tình được cấp quyền rộng hơn cần thiết.

## 8. Quy trình kiểm chứng một chỉ số trong Grafana

```mermaid
flowchart TD
    A[Đọc tên panel và công thức] --> B{Biết nguồn và điểm đo?}
    B -- Không --> C[Tìm owner / exporter / collector / data source]
    C --> B
    B -- Có --> D[Chạy query thô trong Explore]
    D --> E{Metric, nhãn, time range đúng?}
    E -- Không --> F[Sửa selector / pipeline / thời gian]
    F --> D
    E -- Có --> G[Kiểm tra phép tính và đơn vị]
    G --> H[Kiểm tra phạm vi, coverage, sampling]
    H --> I[Đối chiếu panel với query, ghi giới hạn]
```

Thao tác thực tế:

1. **Mở panel editor và query.** Ghi lại data source, query, mọi biến `$service`/`$environment` và transformations. Kiểm tra unit/threshold của field, trục phụ và việc panel có relative time override hay không.
2. **Chạy query trong Explore.** Thử truy vấn đơn giản để xác nhận metric/stream tồn tại; mở rộng từng phần thay vì chỉ nhìn biểu đồ thành phẩm. Với tỷ lệ, chạy **tử số và mẫu số riêng**.
3. **Kiểm tra nguồn phát và ingestion.** Đối chiếu nhãn và điểm đo với instrumentation; kiểm tra scrape/ingest khi thiếu series. Với Loki, xác định stream label so với trường JSON; với Tempo, kiểm tra sampling và trace ID.
4. **Tính thử bằng tay.** Lấy một cửa sổ nhỏ, xác định giá trị đại lượng và đơn vị; so với một panel đã biết hoặc dữ liệu thô khi phù hợp. Kiểm tra `rate()` trước `sum()`, chuyển đổi 0–1 sang %, giây sang ms, byte sang MiB.
5. **Xác định giới hạn kết luận.** Chỉ rõ loại request, instance, vùng, khoảng thời gian và dữ liệu không được ghi nhận; tránh thay `No data` bằng 0 khi không có cơ sở.
6. **Ghi mô tả và kiểm tra hành vi dashboard.** Thử variable một/nhiều giá trị, thay time range, xem panel phản hồi ra sao; đánh giá độ tươi và cách báo lỗi để người đọc không nhầm dữ liệu cũ là hiện tại.
7. **Kiểm tra links và quyền.** Từ điểm lỗi mở Explore/log/trace khi có cấu hình; xác nhận các liên kết truyền đúng thời gian và định danh, không làm lộ bí mật trong URL hoặc dashboard JSON.

### Bảng chẩn đoán nhanh

| Triệu chứng trên dashboard | Giả thuyết cần xác minh | Hành động ưu tiên |
|---|---|---|
| CPU hiển thị 350% | `rate(cpu_seconds_total)` trả **3,5 cores**, unit % được dùng không rõ mẫu số | Tìm giới hạn CPU/quota và phép chuyển đổi trước khi đặt `%` |
| p95 “cải thiện” khi traffic sụt mạnh | Có thể có ít mẫu hoặc thay đổi population | Xem request/s, histogram count, nhãn và cửa sổ thống kê |
| Tỷ lệ lỗi hiển thị 200% | Sai unit hoặc tử/mẫu không cùng population; có thể double count | Xem query gốc, kiểm tra phép nhân 100 và định dạng Percent |
| `No data` từ một pod | Pod không được scrape, filter sai, service biến mất hoặc metric không phát | Kiểm tra series và scrape status; không mặc định giá trị 0 |
| Log error tăng nhưng 5xx bằng 0 | Error log có thể ghi cho retry, background job, lỗi đã xử lý | Đọc log, so service/time và điểm đo; không suy ra SLO lỗi |
| Một trace rất chậm nhưng p95 thấp | Outlier có thể nằm ngoài 95%; sampling có thể thiên lệch | Kiểm tra trace riêng và histogram cùng giai đoạn, không trung bình p95 |

## 9. Bài thực hành: phê duyệt một dashboard trước khi đưa vào sử dụng

**Tình huống:** một dashboard cho dịch vụ `checkout` hiển thị năm panel: `Requests`, `Error rate`, `Latency`, `CPU`, `Error logs`. Người viết chỉ ghi đơn vị `%` cho Error rate và CPU; query Error rate chia số log ERROR cho số request; query Latency lấy `avg` của p95 từ các pod. Trong ca trực, hệ thống trả nhiều lỗi nhưng panel Error rate gần bằng 0.

**Yêu cầu:**

1. Viết lại **tên, nguồn dữ liệu, query/công thức, unit, population, cửa sổ và giới hạn diễn giải** cho ba panel `Error rate`, `Latency` và `CPU`.
2. Chỉ ra **hai lý do độc lập** khiến “số log ERROR / số request” không đo được tỷ lệ HTTP 5xx một cách đáng tin cậy.
3. Sửa công thức latency nếu dữ liệu là **classic histogram** từ nhiều pod. Giải thích vì sao không lấy `avg(p95_pod)`.
4. Với `rate(container_cpu_usage_seconds_total[5m]) = 1.2`, cho biết đơn vị đầu ra và dữ kiện bổ sung cần có nếu muốn hiển thị tỷ lệ phần trăm theo CPU limit.
5. Nếu panel 5xx có `No data` sau khi người dùng chọn một environment khác, hãy nêu trình tự kiểm tra và chỉ ra tại sao chưa thể khẳng định tỷ lệ lỗi 0%.

**Gợi ý tự đối chiếu:** Error rate phải xuất phát từ counter request lỗi và tổng counter request **cùng điểm đo**, cùng phạm vi, dùng `%` phù hợp tỷ số; Latency p95 cần gộp các bucket đúng cách **trước** khi tính quantile; CPU từ CPU-second/second biểu thị **cores**; một panel `No data` cần kiểm tra nguồn, nhãn, time range và pipeline. Trong mọi trường hợp, thông tin thiếu phải được bổ sung hoặc ghi rõ trước khi dashboard dùng làm căn cứ quyết định.

## 10. Ghi nhớ để áp dụng trên dashboard thực tế

Một chỉ số chỉ đáng tin khi người xem trả lời được **nó được đo ở đâu, tính như thế nào, đơn vị nào, áp dụng cho những request/instance nào, trong bao lâu và thiếu dữ liệu gì**. Với Grafana, hành trình kiểm chứng đi từ instrumentation/collector qua Prometheus, Loki hoặc Tempo, đến query, transformations, panel và dashboard. **Đơn vị đúng** giúp so sánh, **mẫu số và phạm vi đúng** giúp tính toán, còn **giới hạn diễn giải được công bố** giúp tránh kết luận quá mức từ đường biểu diễn. Đây là nền tảng để thiết kế dashboard có thể sử dụng trong phân tích sự cố, theo dõi SLO, liên kết metrics–logs–traces và quản lý bằng provisioning.
