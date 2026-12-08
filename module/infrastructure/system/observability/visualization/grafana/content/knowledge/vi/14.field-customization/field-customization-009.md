# Giữ đơn vị và cách trình bày nhất quán giữa các panel trong Grafana

## 1. Vì sao cùng một dữ liệu không nên trông như nhiều đại lượng khác nhau?

Khi thiết kế dashboard Grafana, người học thường tạo từng panel độc lập: **Stat** cho tỷ lệ lỗi mới nhất, **Time series** cho lịch sử tỷ lệ lỗi, **Gauge** cho mức sử dụng tài nguyên, **Table** để so nhiều dịch vụ. Nếu mỗi panel tự chọn đơn vị, độ chính xác, màu, cách giảm dữ liệu hoặc phạm vi thời gian, người trực có thể thấy **0.024**, **2,4%**, **2.4**, và **màu đỏ/xanh** mà không biết chúng có đang nói về **cùng một đại lượng** hay không.

Trong chương **Tùy biến trường** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`, mục tiêu là thiết kế dashboard truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để điều tra sự cố. Một dashboard có đơn vị và quy tắc trình bày nhất quán giúp người khác **so sánh đúng giữa các panel**, phát hiện bất thường và drilldown mà không phải đoán mỗi hình đang dùng quy ước nào.

Sau bài học, người học có thể:

1. Xây **quy ước hiển thị** cho một nhóm chỉ số: đại lượng, nguồn, đơn vị raw, unit trong Grafana, công thức, độ chính xác và thời gian.
2. Đồng bộ **units, decimals, min/max, thresholds, colors, legends, display names và value mappings** giữa những panel có cùng ngữ nghĩa.
3. Phân biệt **nhất quán hình thức** với **nhất quán phép đo**: cùng màu, cùng tên hoặc cùng unit không biến hai số đo khác nhau thành một.
4. Kiểm tra **Range/Instant, Reduce, time range, step, variable và transformations** để tránh so giá trị ở hai ngữ cảnh khác nhau.
5. Thiết lập field standard options, overrides, library panels/provisioning khi phù hợp và kiểm chứng bằng Explore, Table và Query inspector.
6. Phát hiện lỗi thường gặp: nhân phần trăm hai lần, dùng sai giây/mili giây, lấy p95 của một nguồn so với average của nguồn khác, làm tròn thành 0, che `No data` hoặc tùy tiện gắn màu ngưỡng.

> **Nguyên tắc:** Hai panel chỉ đáng so sánh khi chúng dùng **cùng định nghĩa đại lượng, population, khoảng thời gian và đơn vị**; còn màu sắc, tên, số lẻ, trục và bố cục phải giúp người xem nhận ra điều đó. **Một kiểu hiển thị thống nhất không thể cứu một công thức không nhất quán.**

## 2. Bốn lớp cần thống nhất, không chỉ một trường Unit

```mermaid
flowchart LR
    S[Nguồn & instrumentation<br/>metric/log/trace có nghĩa gì?]
    Q[Query & tính toán<br/>rate, sum, ratio, quantile]
    F[Data frame / Reduce<br/>series, time, values]
    P[Field presentation<br/>unit, decimals, name,<br/>thresholds, color]
    V[Panel + dashboard<br/>time range, links, access]
    S --> Q --> F --> P --> V
```

### Lớp 1 — Định nghĩa phép đo ở nguồn

Ví dụ, Prometheus counter `http_requests_total` tại **ingress** có thể đếm khác counter cùng tên ở **service**. Loki đếm **dòng log**; Tempo lưu **span/trace** (có thể bị sampling). Cùng gắn nhãn “Errors” không khiến ba nguồn đo cùng số request lỗi.

### Lớp 2 — Query và biểu thức tạo ra đại lượng

Counter raw khác `rate(counter[5m])`; `increase(counter[30m])` khác `rate`; p95 khác mean; error ratio khác error count. Muốn thống nhất biểu đồ, phải thống nhất **công thức và điểm đo**, không chỉ đơn vị hiển thị.

### Lớp 3 — Time range, giảm dữ liệu và biến đổi

Một Stat dùng `Last` có thể khác Gauge dùng `Max` dù cùng PromQL và unit. Hai Time series dùng cửa sổ rate 5 phút và 30 phút có thể phản ứng với spike khác nhau. Transformations như Calculate field, Reduce, Group by, Join có thể tạo **dữ liệu khác** để hiển thị, dù không ghi ngược vào backend.

### Lớp 4 — Quy tắc trình bày và thao tác

Unit, decimals, trục min/max, field overrides, màu và mappings chủ yếu điều khiển **cách đọc** các giá trị. Quy ước thống nhất giúp người xem không phải tự quy đổi “seconds” ở panel này, “milliseconds” ở panel kia hoặc tưởng “đỏ” luôn mang cùng mức khẩn cấp.

**Nhất quán không đồng nghĩa mọi panel dùng cùng unit hoặc cùng màu.** CPU cores, request/s, seconds và tỷ lệ lỗi là các đại lượng **khác nhau**; mỗi loại phải có đơn vị và quy tắc riêng, nhưng được áp dụng **nhất quán cho mọi nơi hiển thị cùng đại lượng đó**.

## 3. Lập “hợp đồng hiển thị” cho nhóm chỉ số

Trước khi tạo nhiều panel, hãy lập bảng mô tả những đại lượng nhóm sẽ dùng. Ví dụ một **bộ quy ước minh họa** cho dịch vụ `checkout`:

| Chỉ số chuẩn | Cách tính / raw value | Unit trong Grafana | Cách trình bày nên nhất quán |
|---|---|---|---|
| **HTTP throughput** | `sum(rate(http_requests_total[...]))`, requests/s | requests/s | 0–1 số lẻ tùy quy mô; legend “Traffic” |
| **HTTP 5xx ratio** | `5xx rate / all rate`, tỷ số 0–1 | **Percent (0.0–1.0)** | Thường 1–2 số lẻ; cùng thresholds SLO |
| **HTTP p95 duration** | `histogram_quantile(...)`, seconds | **seconds** | Tương đương ms nếu formatter hỗ trợ; cùng quy tắc giữa panel |
| **CPU usage** | `rate(container_cpu_usage_seconds_total[...])`, cores | CPU cores | Không hiển thị % nếu chưa có mẫu số |
| **Memory used** | Một metric memory bytes đúng định nghĩa | Bytes (SI/IEC theo quy ước) | Cùng hệ hiển thị như MiB/GiB, không pha MB/MiB |
| **Queue utilization** | `queue_depth / queue_capacity`, tỷ số 0–1 | Percent (0.0–1.0) | Min=0, Max=1; ngưỡng theo sức chứa |
| **Timeout log rate** | `rate(LogQL...[5m])`, log lines/s | log lines/s | Tên nói rõ “log”, không gọi HTTP error rate |
| **Scrape success** | `up`, 0 hoặc 1 theo target | Numeric/status | Mapping 1=“Scrape OK”, 0=“Scrape failed”; No data riêng |

Các tên metric, labels và mức định dạng ở đây là **giả định cho bài học**. Cần dùng Explore để xác minh hệ thống thật trước khi áp dụng. Nhóm có thể quản lý bảng này trong tài liệu nội bộ hoặc quy định tạo dashboard.

### 3.1. Những thuộc tính nên cố định cho mỗi chỉ số

Một “hợp đồng hiển thị” tối thiểu nên nêu:

- **Tên có nghĩa:** “HTTP 5xx ratio”, không chỉ “Errors”.
- **Nguồn và điểm đo:** Prometheus tại ingress hay service; Loki/Tempo trong pipeline nào.
- **Population:** service, environment, region, route, tenant và đối tượng được tính.
- **Công thức:** tử/mẫu, phép tổng hợp, cách xử lý counter/histogram.
- **Cửa sổ tính:** `rate(...[5m])` hoặc `$__rate_interval`, cách chọn Instant/Range.
- **Đơn vị gốc và unit hiển thị:** ratio 0–1, percent 0–100, seconds, bytes, cores...
- **Precision:** số chữ số thập phân và khi nào cần tooltip với giá trị chính xác.
- **Thang và ngưỡng:** min/max, chiều tốt/xấu, nguồn quyết định warning/critical.
- **No data/staleness:** khi nào không đủ dữ liệu, giá trị cuối có được coi là hiện tại không.
- **Tương tác:** biến lọc, data link, mô tả, quyền và hành động của người trực.

Không nhất thiết mọi chỉ số phải có **ngưỡng màu**. Ví dụ traffic cao có thể là doanh số tốt hoặc tải bất thường tùy ngữ cảnh; gắn “đỏ khi trên 1000 req/s” mà không có capacity test hay SLO sẽ gây hiểu nhầm.

## 4. Chuẩn hóa đơn vị: đúng miền số trước khi đẹp mắt

### 4.1. Tỷ số 0–1 và phần trăm 0–100

Đây là nguồn lệch số thường gặp nhất khi panel Stat, Gauge, Table và Time series được tạo bởi nhiều người.

| Query/raw | Ý nghĩa | Unit đúng | Người xem đọc |
|---:|---|---|---|
| `0.024` | Tỷ số lỗi 0–1 | **Percent (0.0–1.0)** | 2,4% |
| `2.4` | Đã nhân 100, miền 0–100 | **Percent (0–100)** | 2,4% |
| `0.024` | Tỷ số lỗi, nhưng gắn Percent (0–100) | **Sai lựa chọn** | 0,024% — thấp hơn thực tế 100 lần |
| `2.4` | Đã nhân 100, nhưng gắn Percent (0.0–1.0) | **Sai lựa chọn** | 240% — cao hơn thực tế 100 lần |

Trong ví dụ `error_ratio=0.024`, nếu query **không nhân 100**, toàn bộ Stat, Gauge, Time series và Table dùng **Percent (0.0–1.0)**. Nếu một panel cố ý dùng query đã nhân 100, phải ghi rõ và sử dụng **Percent (0–100)** cùng các thresholds tương ứng.

**Unit là lớp trình bày**, không thay định nghĩa phép đo ở backend. Tuy nhiên nó ảnh hưởng trực tiếp việc người trực hiểu số gì; nên quy tắc “đơn vị nào cho giá trị raw nào” cần được kiểm thử chéo.

### 4.2. Giây, mili giây và giá trị ước lượng phân vị

Nếu metric Prometheus có hậu tố `_seconds`, ví dụ classic histogram `http_request_duration_seconds_bucket`, biểu thức `histogram_quantile()` thường trả **giây**. Chọn unit **seconds**, để Grafana format phù hợp (có thể biểu diễn 0.25 s hoặc 250 ms tùy formatter và setting).

Đừng lấy raw `0.25 seconds` rồi chỉ chọn unit **milliseconds** để hy vọng Grafana tự đổi phép đo sang 250 ms: khi chỉ định đơn vị sai với raw, số hiển thị có thể bị hiểu thành 0.25 ms. Muốn chủ động chuyển số sang milliseconds cho downstream computations, hãy **nhân 1000 trong query/transformations**, rồi chỉ định unit **milliseconds**.

Khi cùng một dashboard có p50/p95/p99, tất cả cần:

1. Cùng phạm vi và đơn vị (`seconds` hoặc quy ước chuyển thật).
2. Cùng loại measurement (ví dụ server request duration) và cửa sổ đánh giá phù hợp.
3. Công thức lượng hóa phân vị đúng theo histogram đã instrument.
4. Mô tả rõ “p95” không phải mean, max hay duration của một trace cụ thể.

Nếu một panel là **p95 request latency từ Prometheus** còn panel khác là **một span 800 ms trong Tempo**, cùng đơn vị milliseconds **không khiến hai đại lượng tương đương**.

### 4.3. Bytes, bits, SI và IEC

Với dung lượng nhớ/đĩa, chỉ số raw thường theo **bytes**. Grafana có các đơn vị hiển thị byte theo tiền tố SI hoặc IEC; ví dụ:

\[
1\ \mathrm{MiB} = 1{,}048{,}576\ \mathrm{bytes},\quad
1\ \mathrm{MB} = 1{,}000{,}000\ \mathrm{bytes}
\]

Nếu panel A hiển thị **MiB/GiB** và panel B dùng **MB/GB** mà không nói rõ, hai số có thể khác dù raw bytes giống nhau. Chọn một quy ước có lý do (ví dụ IEC cho bộ nhớ, SI hoặc IEC cho storage tùy hệ thống) và giữ thống nhất trong cùng nhóm chỉ số. Đừng gắn nhãn `Mb` (megabits) cho raw `bytes`.

### 4.4. CPU cores không tự là phần trăm CPU

Trong Prometheus, `rate(container_cpu_usage_seconds_total[5m])` trả **CPU-seconds/second**, thường diễn giải là **số cores sử dụng**. Giá trị `0.8` có nghĩa gần 0,8 core; chỉ số này chỉ là **80%** nếu mẫu số phù hợp bằng **1 core**.

Nếu cần CPU utilization %, hãy xác định capacity hoặc quota phù hợp theo container/pod/node rồi tính tỷ lệ ở query/transformations. **Đổi unit sang Percent 0–1 không tự tạo mẫu số.** Trên các panel so pod, một pod có giới hạn 1 core và pod khác 4 cores cần cách chuẩn hóa rõ nếu mục tiêu là mức bão hòa.

### 4.5. Count khác rate

| Query hoặc phép đo | Đơn vị đúng | Nhãn panel nên rõ |
|---|---|---|
| Raw counter `http_requests_total` | Số tích lũy, có reset | “HTTP cumulative count” khi thực sự cần |
| `rate(http_requests_total[5m])` | requests/second | “HTTP requests/s” |
| `increase(http_requests_total[30m])` | requests trong cửa sổ 30 phút (ước lượng) | “Requests over 30m” |
| `count_over_time({selector}[5m])` từ Loki | log lines trong 5 phút | “Timeout log lines / 5m” |
| `rate({selector}[5m])` từ Loki | log lines/second | “Timeout log lines/s” |

Không trình bày count của 30 phút ở một panel và rate/giây ở panel khác với cùng nhãn “Traffic”. Nếu cần so hai cách đo, phải giữ nguyên đơn vị khác nhau và giải thích phép chuyển đổi hoặc cửa sổ thống kê.

## 5. Đồng bộ số chữ số thập phân mà không che tín hiệu nhỏ

**Decimals** là định dạng hiển thị, thường không sửa giá trị raw trong data frame. Với tỷ lệ lỗi raw `0.02483`, unit Percent (0.0–1.0):

| Decimals | Hiển thị dự kiến (làm tròn thông thường) | Raw |
|---:|---:|---:|
| 3 | 2,483% | 0.02483 |
| 2 | 2,48% | 0.02483 |
| 1 | 2,5% | 0.02483 |
| 0 | 2% | 0.02483 |

**Không áp “mọi panel một chữ số lẻ” bất kể loại dữ liệu.** p95 0.012 seconds cần đủ precision để không biến thành 0.0 s; tỷ lệ lỗi 0.004% có thể bị làm tròn thành 0% nếu chỉ giữ một chữ số. Với count nguyên không nên thêm hai chữ số thập phân vô nghĩa.

Một chính sách thực dụng:

- **Count nguyên:** 0 decimals trừ khi một phép tính trung bình tạo số không nguyên.
- **Tỷ lệ %:** 1–2 decimals cho dashboard tổng quan; hiển thị nhiều hơn khi giá trị thấp và có SLO nhỏ.
- **Latency:** dùng seconds với tự động tiền tố hoặc số lẻ phù hợp độ lớn; không ép tất cả về 0.0.
- **Bytes:** chọn tiền tố thích hợp, thường 1–2 decimals nếu cần.
- **Giá trị cần audit:** có thể thêm Table/tooltip/Explore để xem raw đầy đủ, không phụ thuộc số đã làm tròn.

Mục tiêu là **cùng đại lượng có mức chi tiết tương đương**, không phải tất cả các panel có số ký tự bằng nhau. Độ chính xác của màn hình không vượt độ chính xác của instrumentation.

## 6. Cùng tên và cùng legend để không nhầm đối tượng

Tên panel nên mô tả **đại lượng + đối tượng + phép tính/ngữ cảnh cần thiết**, thay vì viết mơ hồ:

| Tên không rõ | Tên đề xuất | Vì sao |
|---|---|---|
| “Requests” | “HTTP requests/s by service” | Phân biệt tốc độ với số tích lũy |
| “Errors” | “HTTP 5xx ratio – checkout” | Phân biệt tỷ lệ 5xx với log ERROR |
| “Latency” | “HTTP server p95 duration” | Chỉ rõ phân vị và điểm đo |
| “CPU” | “Container CPU usage (cores)” | Tránh hiểu nhầm thành % |
| “Timeouts” | “Loki timeout log lines/s” | Phân biệt số log với số request |
| “Health” | “Prometheus scrape success” | `up` không phải end-to-end application health |

Trong nhiều panel, **legend** cần dùng cùng convention cho service/region/route/pod. Nếu dashboard có ba Time series “checkout”, “catalog”, “payment”, nên dùng tên series đồng nhất để màu và đối chiếu trực quan ổn định. Nếu một nguồn dùng `service` và nguồn khác dùng `service_name`, cần ánh xạ/filter có chủ đích; **đổi Display name không sửa nhãn backend**.

### 6.1. Display name khác renaming trong transformations

**Display name** là cách hiển thị field; không tự đổi metric name, labels hay giá trị truy vấn. Transformation như **Organize fields** có thể đặt alias/ẩn/sắp xếp field trong data frame kết quả panel, có thể ảnh hưởng bước hiển thị tiếp theo, nhưng không sửa schema lưu ở backend.

Nếu một panel hiển thị `checkout` còn panel khác là `service=checkout`, hãy dùng conventions về Display name/legend phù hợp, đừng tạo hai tên nghe như hai thực thể khác nhau.

### 6.2. Tên có mục tiêu, mô tả có định nghĩa

Title/legend cần ngắn để quét nhanh; phần **Description** có thể ghi công thức, unit raw, số liệu bao phủ, time window, ngưỡng và giới hạn. Không cần đưa toàn bộ PromQL vào title. Khi có liên kết đến Explore, giữ đúng service/tenant/time range để người xem xem lại query nền.

## 7. Đồng bộ màu và thresholds theo ý nghĩa vận hành

Màu nhất quán nghĩa là **cùng màu thể hiện cùng một ý nghĩa trong cùng loại chỉ số**, không phải “càng đỏ càng lớn” cho mọi panel.

| Loại đại lượng | Chiều cần lưu ý | Quy tắc hiển thị ví dụ |
|---|---|---|
| HTTP 5xx ratio | Cao hơn thường xấu | Green → yellow → red khi vượt ngưỡng lỗi đã phê duyệt |
| Disk used % | Cao hơn thường xấu | Vàng/đỏ khi gần đầy |
| Availability/success ratio | Thấp hơn thường xấu | Red → yellow → green khi tăng đạt mục tiêu |
| Remaining capacity % | Thấp hơn thường xấu | Đỏ ở mức còn rất ít |
| CPU cores / requests/s | Không có ngưỡng phổ quát | Màu theo series hoặc ngưỡng dựa capacity khi đã được xác nhận |
| Scrape success | 0/1 theo target | 0 = scrape thất bại, 1 = scrape thành công; missing riêng |

### 7.1. Chọn thresholds theo **giá trị raw** hoặc đã transform

Giả sử một quy tắc **minh họa** dành cho 5xx ratio: dưới 1% là bình thường, từ 1% cần chú ý, từ 3% là nghiêm trọng.

Nếu query trả **ratio 0–1**, cấu hình Standard options:

- Unit: **Percent (0.0–1.0)**.
- Threshold mode: **Absolute**.
- Base: xanh; warning: `0.01` vàng; critical: `0.03` đỏ.

Nếu query/Calculate field đã nhân `100` để trả **percent 0–100**, giữ cùng ý nghĩa nhưng đổi:

- Unit: **Percent (0–100)**.
- Thresholds Absolute: **1** và **3**, không còn là 0.01/0.03.

**Thresholds và Unit phải cùng miền giá trị dữ liệu**. Nếu panel Stat đặt warning 0.01 nhưng Gauge dùng warning 1 trong khi cả hai query trả 0.024, màu của hai panel sẽ mâu thuẫn dù hiển thị cùng số 2,4%.

### 7.2. Threshold Percentage khác Unit Percent

Grafana có thể cho chọn **Absolute** hoặc **Percentage** trong threshold mode. **Percentage threshold** được xác định theo vị trí trong **Min–Max** của field, không phải mặc định “tỷ lệ HTTP lỗi”. Ví dụ thang 10–30, ngưỡng tại 75% chiều thang nghĩa là raw **25**.

Nếu cần ngưỡng SLO cố định có thể kiểm toán, dùng Absolute theo **raw unit** và giữ thống nhất. Với Gauge/Bar gauge, min/max cũng phải rõ: một Gauge đặt Max=0.05 và một Gauge đặt Max=1 cho cùng ratio 2,4% sẽ có mức đầy rất khác, dù text đều “2,4%”.

### 7.3. Màu của series và màu trạng thái là hai quy ước khác nhau

- **Màu series:** một màu cố định để nhận diện `checkout` trên nhiều biểu đồ.
- **Màu ngưỡng/status:** thay theo giá trị, có thể chuyển xanh → vàng → đỏ.

Nếu dùng màu checkout cố định và cùng lúc dùng màu threshold trên cùng panel, hãy xác định cái nào được ưu tiên: ở Time series, việc tô cả đường theo ngưỡng có thể làm người đọc mất nhận diện series; ở Stat/Gauge, màu ngưỡng hữu ích hơn. **Không áp một quy ước vào tất cả visualization mà không kiểm tra cách đọc.**

Màu không nên là tín hiệu duy nhất: dùng title, số, threshold markers, legend và mô tả để người dùng phân biệt kể cả khi khó phân biệt màu sắc.

### 7.4. Panel thresholds không tự là alert rules

Đổi màu panel sang đỏ **không tự tạo** thông báo Grafana Alerting. Alert rule có query, Reduce, evaluation interval, pending period, No Data/Error handling và routing riêng. Khi làm cả hai, nên đảm bảo cùng **đại lượng, cửa sổ và ý nghĩa ngưỡng**, đồng thời kiểm tra chúng có thật sự tương thích.

Không lặp lại màu đỏ chỉ để thể hiện giá trị cao nếu metric không có giới hạn tốt/xấu được xác định.

## 8. Thống nhất time range, step, query type và phép Reduce

Hai panel có cùng unit nhưng vẫn không so được nếu **đại diện cho những thời điểm khác nhau**.

| Thành phần | Ví dụ khác nhau | Hệ quả |
|---|---|---|
| **Dashboard time range** | Panel A xem Last 15m, panel B dùng override Last 24h | So giá trị “cùng hiện tại” có thể sai |
| **Instant vs Range** | Stat dùng Instant; Time series dùng Range | Một giá trị tại điểm đánh giá khác đường lịch sử |
| **Reduce** | Stat `Last`, Gauge `Max` trong 1h | Gauge có thể đỏ vì spike cũ trong khi Stat đã phục hồi |
| **Rate window** | `rate(counter[1m])` vs `rate(counter[15m])` | Cùng requests/s nhưng độ nhạy spike khác |
| **Step / max data points** | 30s/điểm vs 5m/điểm | Độ mịn và peak hiển thị khác |
| **Timezone** | UTC so với Asia/Ho_Chi_Minh | Giờ trên trục khác dù có thể cùng timestamp |
| **Refresh** | 10s vs 1m, ingest khác | Giá trị “mới nhất” không cùng độ tươi |

### 8.1. So hai panel khác visualization nhưng cùng metric

Giả sử panel **Time series – Checkout 5xx ratio** dùng Range query với `rate(...[$__rate_interval])`; bên cạnh là **Stat – Checkout 5xx ratio current**.

Nếu muốn so giá trị cuối:

1. Đảm bảo cả hai dùng cùng Prometheus data source/tenant, selector, population và công thức.
2. Kiểm tra Instant evaluation time của Stat và điểm cuối của Time series; chúng có thể khác do step/refresh.
3. Đảm bảo không có time override/time shift hoặc Reduce như Mean/Max không được mô tả.
4. Đặt cùng Unit Percent (0–1), decimals và thresholds; nếu kết quả khác, kiểm tra dữ liệu/query trước khi đổ lỗi format.

**Instant query có `rate(counter[5m])` vẫn tính trên cửa sổ 5 phút**, chỉ được đánh giá tại một thời điểm. Và nếu Rate window thay đổi theo độ phân giải `$__rate_interval`, hai panel có thể thực sự tính trên các cửa sổ khác nhau; cần xem query sau nội suy.

### 8.2. Last, Last not null, Mean và Max khác nghĩa

Giả sử tỷ lệ lỗi qua bốn điểm thời gian là 1%, 7%, 3%, 2%:

- **Last = 2%**: giá trị cuối của các điểm đang có.
- **Max = 7%**: đỉnh quan sát trong phạm vi.
- **Mean = 3,25%**: trung bình đơn giản của bốn tỷ lệ tại các điểm ví dụ.

Không đặt tiêu đề “Tỷ lệ lỗi hiện tại” cho panel dùng Max. Và **trung bình các tỷ lệ tại từng bước không nhất thiết bằng tỷ lệ lỗi toàn khoảng**, vì số request của mỗi bước có thể khác nhau. Muốn error ratio cả khoảng, tính từ **tổng lỗi/tổng request** cùng population; không chỉ Reduce Mean.

**Last not null** có thể giữ giá trị cuối dù backend ngừng gửi mẫu. “Last known” và “current” phải được phân biệt; nên có phép kiểm tra freshness hoặc trạng thái scrape khi xây dashboard vận hành.

## 9. Chuẩn hóa cách hiển thị giữa các visualization

### 9.1. Stat: tóm tắt một giá trị theo định nghĩa rõ

Stat hữu ích cho SLI mới nhất hoặc tổng có cửa sổ cụ thể. Cần cố định **Calculation**, Unit, Decimals và thresholds; mô tả khi giá trị là `Last`, `Max`, `Sum` hay đã được query tính trực tiếp.

### 9.2. Gauge/Bar gauge: thang chuẩn phải nhất quán

Với queue utilization ratio 0–1:

- Cùng **Min=0, Max=1** cho các pod/service cùng phép đo.
- Cùng warning/critical nếu capacity và chính sách đồng nhất.
- Mỗi bar/gauge hiển thị cùng unit Percent (0–1).

Nếu panel A đặt Max=1, panel B Max=0.8, cả hai có thể hiển thị 60% nhưng hình ảnh mức đầy khác. Đừng chọn trục Max tự động khi người trực cần so cùng một thang giữa các đối tượng, trừ khi khác biệt được trình bày rõ.

### 9.3. Time series: đường và trục phải hỗ trợ so sánh thật

- Cùng đại lượng có thể giữ màu series/legend nhất quán.
- Chọn axis **có unit**, ngưỡng và scale phù hợp; với tỷ lệ 0–1 có thể chọn trục theo mức ý nghĩa thay vì auto min/max tùy tiện.
- **Không stack** p95, các tỷ lệ độc lập hoặc metric khác unit.
- Không dùng **dual axis** mà không giải thích: đường requests/s và error ratio có thể trông cùng độ dốc do scale khác nhau.
- Để lộ khoảng thiếu dữ liệu khi scrape gap có ý nghĩa; không tự nối null thành giá trị liên tục.

Nếu mục tiêu so cùng một service theo thời gian, tách **throughput**, **error ratio** và **p95 duration** thành các Time series panel đồng bộ time range thường dễ đọc hơn ba đường khác đơn vị trong một panel.

### 9.4. Table: đồng bộ trên **từng field**, không toàn bảng

Một Table có thể chứa:

| service | request_rate | error_ratio | p95_seconds | memory_bytes |
|---|---:|---:|---:|---:|
| checkout | 120 | 0.024 | 0.325 | 1073741824 |
| catalog | 85 | 0.006 | 0.142 | 536870912 |

Không đặt một Unit Percent cho toàn bộ bảng. Dùng **field overrides**:

- `request_rate`: requests/s.
- `error_ratio`: Percent (0.0–1.0).
- `p95_seconds`: seconds.
- `memory_bytes`: bytes (chọn quy ước SI/IEC rõ).

Overrides là cách áp Standard options cho **field được chọn theo tên/regex/type**, tùy phiên bản Grafana. Chúng định dạng field, **không biến 0.325 seconds thành raw 325 milliseconds**. Khi tên field thay đổi do variable/transform, cần kiểm tra matcher vẫn đúng.

### 9.5. Bar chart và Top N: đơn vị/miền dữ liệu phải đồng nhất

Với grouped/stacked bars theo danh mục, chỉ stack các phần **cộng được** cùng đơn vị/time/population. Nếu hai panel vẽ `requests/s by route`, hãy giữ trục 0, cùng unit và cùng quy tắc tính/nhóm; không so một panel tính count 30 phút với panel kia tính rate 5 phút nhưng cùng nhãn “Traffic”.

## 10. Thiết lập Standard options và Overrides trong Panel editor

Giao diện Grafana có thể thay đổi theo phiên bản, nhưng quy trình cấu hình nhất quán:

1. **Khởi đầu từ Explore:** xác minh data source, metric, nhãn, đơn vị raw, time range và query. Xem số liệu thực trước khi định dạng.
2. **Đặt panel title và description** theo mẫu quy ước của nhóm.
3. Trong **Field / Standard options**, chọn Unit, Decimals, Display name, Min/Max, Color scheme, Thresholds và No value phù hợp visualization.
4. Với panel có nhiều field, tạo **Overrides** cho từng field hoặc nhóm field đồng nghĩa (matcher theo name/regex/type khi có).
5. Đảm bảo **màu/thang/thresholds** giống panel khác đang thể hiện **cùng đại lượng và cùng chính sách**.
6. Kiểm tra phần **Value options/Calculation** khi visualization tự Reduce Range thành một giá trị; ghi rõ Last/Max/Mean.
7. Mở **Inspect/Table** để so giá trị data frame với số đã format; Query inspector có thể giúp so query thực gửi, thời gian và response tùy plugin/version.
8. Thử nhiều dashboard variables, time ranges và trường hợp No data; kiểm tra field matcher/override có lệch khi tập series thay đổi.
9. Lưu dashboard vào folder phù hợp, kiểm tra quyền người xem và liên kết drilldown.
10. Với dashboard được **provision** hoặc quản lý bằng mã, cập nhật định nghĩa vào nguồn version-controlled thay vì chỉ chỉnh UI rồi để lần đồng bộ sau ghi đè.

### 10.1. Ví dụ cấu hình JSON cho một field (minh họa)

Đoạn JSON sau mô tả **ý tưởng field configuration**, không phải dashboard JSON hoàn chỉnh để import. Trong các phiên bản Grafana phổ biến, field config có `defaults` và `overrides`; unit id/thuộc tính cụ thể cần xác minh với phiên bản đang triển khai:

```json
{
  "fieldConfig": {
    "defaults": {
      "unit": "percentunit",
      "decimals": 2,
      "min": 0,
      "max": 1,
      "thresholds": {
        "mode": "absolute",
        "steps": [
          { "color": "green",  "value": null },
          { "color": "yellow", "value": 0.01 },
          { "color": "red",    "value": 0.03 }
        ]
      }
    },
    "overrides": []
  }
}
```

Đây là quy ước **minh họa** cho **một field error ratio 0–1** và policy warning 1%, critical 3%; không áp nguyên xi cho latency/throughput hoặc mọi công ty. Khi panel có nhiều field, không nên đặt default `percentunit` cho tất cả mà cần dùng overrides riêng, ví dụ theo tên `error_ratio`, `p95_seconds`.

### 10.2. Mẫu quyết định khi một panel bị lệch với những panel còn lại

```mermaid
flowchart TD
    A[Hai panel hiển thị khác nhau]
    B{Cùng nguồn, population<br/>và công thức?}
    C[Chuẩn hóa query, labels,<br/>điểm đo, rate window]
    D{Cùng time range, step,<br/>Reduce và độ tươi?}
    E[Kiểm tra Instant/Range,<br/>Last/Max, scrape delay]
    F{Raw value cùng miền số<br/>và cùng unit?}
    G[Kiểm tra nhân 100,<br/>seconds/ms, bytes, cores]
    H[So Standard options,<br/>Overrides, màu/ngưỡng]
    I[Đối chiếu Explore, Inspect<br/>và mô tả panel]
    A --> B
    B -->|Không| C --> I
    B -->|Có| D
    D -->|Không| E --> I
    D -->|Có| F
    F -->|Không| G --> I
    F -->|Có| H --> I
```

## 11. Ví dụ Prometheus: cùng tỷ lệ lỗi trên Stat, Time series và Table

Giả sử ứng dụng instrument counter `http_requests_total` với labels `service`, `environment` và `status` (đây là ví dụ; tên và nhãn cần xác minh trong Explore).

Một PromQL tính **HTTP 5xx ratio theo service**:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[$__rate_interval])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[$__rate_interval])
)
```

Kết quả có **tỷ số 0–1** khi mẫu số tồn tại và khác 0; mỗi service có cùng phạm vi giữa tử/mẫu. Cần kiểm tra instrumentation đo có bao phủ tất cả response ở cùng điểm, labels status có tồn tại và target không bị thiếu scrape. **Không coi No data như 0% lỗi.**

### 11.1. Panel A — Time series “HTTP 5xx ratio by service”

Chọn **Range query**, unit **Percent (0.0–1.0)**, precision phù hợp, legend `service` rõ. Dùng trục và thresholds theo một quy ước nhất quán; time range chung của dashboard. Đây là panel trả lời **“khi nào tỷ lệ lỗi tăng, và trong bao lâu?”**.

### 11.2. Panel B — Stat “Checkout HTTP 5xx ratio – current”

Lọc đúng `service="checkout"`, dùng Instant hoặc Reduce **Last** theo mục đích, cùng công thức/query scope, unit Percent (0–1), decimals và thresholds. Nếu Stat đỏ nhưng đường cuối Time series xanh, cần so query sau nội suy, Instant evaluation time, rate window, panel override, time shift và freshness — **không sửa màu để làm hai panel giống nhau**.

### 11.3. Panel C — Table “HTTP 5xx ratio by service”

Chọn query trả mỗi service một giá trị, dùng Table với field `service` và `error_ratio`. Override unit **Percent (0–1)**, decimals/thresholds phù hợp. Nếu Table còn field `request_rate`, nó phải có unit requests/s riêng, không kế thừa percent.

### 11.4. Đừng trộn lỗi tuyệt đối và lỗi tương đối

Một service có 20 lỗi trên 200 request (10%) và service khác 100 lỗi trên 10.000 request (1%) cho hai câu hỏi khác nhau:

- **Tỷ lệ lỗi:** service thứ nhất xấu hơn về tỉ lệ.
- **Số lỗi tuyệt đối:** service thứ hai nhiều response lỗi hơn.

Nếu dùng cùng màu đỏ cho “20 requests” và “10%” mà title/units không rõ, người trực có thể chọn sai ưu tiên. Nên hiển thị cả **error ratio, absolute error rate/count và traffic denominator** khi phân tích mức độ ảnh hưởng.

## 12. Loki và Tempo: thống nhất ngữ nghĩa khi liên kết tín hiệu

### 12.1. Loki: dòng log lỗi không phải HTTP 5xx requests

Ví dụ metric query LogQL:

```logql
sum by (service) (
  rate(
    {environment="prod", service="checkout"}
      |= "timeout"
    [5m]
  )
)
```

Kết quả là **log lines/second** chứa `timeout` từ Loki. Không đặt panel này tên **“HTTP errors/s”** nếu không chứng minh mỗi dòng log tương ứng một request lỗi HTTP, và không dùng ngưỡng HTTP 5xx ratio 1%/3% cho log lines/s.

Giữ khác biệt trong title và units:

- Prometheus: `HTTP 5xx requests/s` hoặc `HTTP 5xx ratio %`.
- Loki: `Timeout log lines/s` hoặc `Log ERROR lines/5m`.
- Tempo: một trace cụ thể có span durations; không mặc nhiên là p95 chung.

### 12.2. Tempo: một trace duration không thay p95 của dịch vụ

Một TraceQL tìm service:

```traceql
{ resource.service.name = "checkout" }
```

Một trace có thể có span 800 ms; chọn unit milliseconds để đọc nhanh là hợp lý. Nhưng không gọi `800 ms` của **một trace** là **p95 service latency**. Phân vị p95 cần nguồn thống kê trên tập request đủ đại diện, có thể là histogram từ Prometheus hoặc span metrics được sinh với điều kiện sampling/phạm vi đã xác minh.

### 12.3. Drilldown giữ nguyên ngữ cảnh

Một dashboard phối hợp nên truyền **time range**, `service`/`environment`, `route`/`pod` khi có và `trace_id` (nếu log có và Tempo hỗ trợ) qua data links/derived fields/exemplars. Khi sang nguồn khác, tên label có thể khác; phải ánh xạ đúng và kiểm tra quyền/retention.

**Đồng bộ đơn vị không làm đồng bộ dữ liệu còn thiếu.** Prometheus scrape metrics mỗi khoảng, Loki ingest log với độ trễ, Tempo sampling traces. Dashboard phải giải thích những giới hạn này thay vì dùng cùng một màu và kết luận chúng cùng đo một tập sự kiện.

## 13. No data, số 0, giá trị cũ và trạng thái không xác định

Một quy ước hiển thị nhất quán phải xử lý **thiếu dữ liệu** thống nhất:

| Trạng thái | Ý nghĩa có thể có | Cách trình bày đề xuất |
|---|---|---|
| **Số 0 thật** | Query với nguồn hợp lệ trả 0 | Hiển thị 0 theo unit phù hợp |
| **No data** | Không có series/giá trị hợp lệ trong phạm vi | Hiển thị thiếu dữ liệu rõ, không gắn “OK” |
| **Null hoặc NaN** | Thiếu mẫu hoặc phép tính không xác định | Giữ trạng thái riêng, kiểm tra phép chia/scrape |
| **Last known nhưng stale** | Giá trị cũ từ trước khi pipeline dừng | Hiển thị thời điểm sample hoặc dấu hiệu freshness |
| **Giá trị quá nhỏ bị làm tròn 0** | Decimals quá ít | Tăng precision / xem raw |

Không cấu hình panel A `No data → 0%`, panel B `No data → “healthy”` còn panel C ẩn hoàn toàn series thiếu dữ liệu. Quy ước giám sát tốt cần làm lộ **sự không chắc chắn**: có dữ liệu hợp lệ, không có dữ liệu, hay lỗi query/kết nối.

Với `up`, mapping 1 → “Scrape OK”, 0 → “Scrape failed” nói về **scrape target**, không chứng minh mọi request của ứng dụng thành công. Đừng mapping 1 → “Dịch vụ khỏe toàn diện” nếu không có phép đo end-to-end.

## 14. Duy trì tính nhất quán khi dashboard phát triển

### 14.1. Shared conventions và tái sử dụng

Nhóm có thể dùng:

- **Checklist/hợp đồng hiển thị** cho từng KPI, lưu tên, unit, raw domain, threshold, time window.
- **Library panels** nếu tính năng được bật và phù hợp việc tái sử dụng một panel ở nhiều dashboard. Một library panel giúp cùng một cấu hình được quản lý nhất quán; nhưng variables, time range, quyền và nguồn dữ liệu của dashboard chứa nó vẫn cần kiểm tra.
- **Dashboard JSON/provisioning bằng mã** để review/diff các thay đổi field config, queries và transformations trước khi áp production.
- **Code review** tập trung vào sự khác nhau giữa thay hình thức và thay phép đo: sửa `decimals` thường ít tác động hơn sửa mẫu số lỗi hoặc thay `rate()` bằng `increase()`.

Đừng nhân bản vô hạn dashboard/panel rồi chỉnh từng bản không có chủ sở hữu: quy ước màu, unit và công thức sẽ dần lệch nhau.

### 14.2. Quyền và dữ liệu nhạy cảm

Đồng bộ field display không thay thế **quyền data source, dashboard/folder, tenant và kiểm soát secrets**. Dùng transformations ẩn cột email trong Table không phải biện pháp bảo vệ PII nếu query response vẫn chứa email. Cần loại bỏ/giới hạn dữ liệu nhạy cảm ở nguồn/query và áp quyền backend phù hợp.

Không đưa token, password hoặc địa chỉ cá nhân vào legend, tooltip, panel description, data links hay dashboard JSON. Khi dùng provisioning, secrets cho data sources phải quản lý theo cơ chế an toàn, không hardcode trong dashboard.

### 14.3. Kiểm thử sau thay đổi

Mỗi lần sửa field config, query, threshold hay transformation của KPI dùng chung:

1. So sánh **raw query result** trước/sau trong Explore.
2. So **data frame sau transformations** và **formatted display**.
3. Thử các giá trị **dưới, đúng bằng, trên** threshold.
4. Thử No data, ratio mẫu số bằng 0, series thiếu, mẫu cũ.
5. Thử variables thay service/region/environment và quyền người xem.
6. Kiểm tra Stat, Gauge, Table, Time series có dùng cùng unit, decimals, policies và scope.
7. Kiểm tra alert rule riêng có còn cùng định nghĩa KPI và threshold hay không.
8. Ghi bản thay đổi/cơ sở chọn ngưỡng trong quy trình review/provisioning.

## 15. Bài thực hành: chuẩn hóa một dashboard có ba lỗi trình bày

**Bối cảnh giả định:** dashboard checkout ở `prod` có các panel được tạo bởi ba thành viên:

- **Panel A — Time series “5xx ratio”:** query Prometheus trả `0.024` nhưng unit Percent (0–100), trên màn hình là **0,024%**.
- **Panel B — Stat “Errors”:** cùng tỷ số raw `0.024`, unit Percent (0–1), hiển thị **2,4%**, nhưng threshold cảnh báo dùng raw `1` thay vì `0.01`.
- **Panel C — Table:** cột `error_ratio` raw `0.024` và `p95_seconds` raw `0.325`; người viết đã áp unit Percent (0–1) cho **tất cả numeric fields**, làm latency nhìn như **32,5%**.

Không có sự thay đổi hệ thống thật trong bộ số liệu minh họa; vấn đề chỉ nằm ở quy tắc query/field config.

### Phần A — Khảo sát và sửa lỗi

1. Dùng Explore xác nhận query Prometheus trả raw `0.024` và công thức là **5xx rate / all request rate** với cùng population.
2. Sửa Panel A sang Unit **Percent (0.0–1.0)**, hiển thị khoảng **2,4%**; không nhân 100 vào query.
3. Giữ Unit Panel B và sửa thresholds **Absolute** theo chính sách minh họa warning `0.01`, critical `0.03`. Giải thích vì sao raw 0.024 sẽ nằm trong vùng warning chứ chưa critical.
4. Trong Panel C, dùng **field overrides**: `error_ratio` Percent (0–1); `p95_seconds` seconds. Kiểm tra latency **0.325 s** không bị diễn giải là 32,5%.
5. Thống nhất title/legend: “Checkout HTTP 5xx ratio” cho A/B, “HTTP server p95 duration” cho latency; mô tả nguồn/time window.

### Phần B — Đồng bộ thời gian và phép tính

6. Giả sử Stat B dùng **Max trong 1 giờ**, còn Time series A dùng Range trong 15 phút. Vì sao hai giá trị khác nhau không phải lỗi format? Hãy chọn phép Reduce/time range phù hợp rồi ghi rõ trong title hoặc description.
7. Chuyển rate window từ 5 phút sang 15 phút cho một panel, giữ panel khác 5 phút. Quan sát khác biệt khi có spike; giải thích vì sao cùng unit requests/s hay % vẫn chưa chắc so trực tiếp được.
8. Kiểm tra tình huống **No data**: một panel đã mapping null thành 0. Hãy đổi thành trạng thái thiếu dữ liệu rõ ràng, thêm kiểm tra freshness/scrape khi cần.

### Phần C — Liên kết metrics, logs, traces

9. Thêm panel Loki “Checkout timeout log lines/s” từ LogQL metric query. Không gán cho nó unit requests/s hoặc ngưỡng 5xx ratio.
10. Tạo data link sang Loki logs cùng service/time range; từ log có `trace_id` liên kết Tempo nếu đủ quyền và có dữ liệu.
11. Mở một trace 800 ms. Phân biệt duration của trace/span với p95 metric 0.325 s; đề xuất biểu diễn chúng ở hai nơi có đơn vị đúng.
12. Đưa quy ước field config chung vào version-controlled dashboard/provisioning hoặc tài liệu nhóm; thử một thay đổi unit và kiểm tra ba panel không lệch nhau.

### Tiêu chí đạt

| Nội dung | Bằng chứng cần trình bày |
|---|---|
| Unit | Raw 0.024 được hiển thị 2,4%, không phải 0,024% hoặc 240% |
| Thresholds | Cảnh báo 1%=0.01, nghiêm trọng 3%=0.03 ở miền 0–1 |
| Overrides | Ratio và duration trong Table có unit riêng |
| Time semantics | Nêu được Instant/Range, Last/Max, cửa sổ rate và time override |
| Ngữ nghĩa | Không gọi log lines/s là HTTP 5xx requests/s |
| Missing data | Không che No data thành 0 hoặc “healthy” |
| Quản trị | Cùng quy tắc ở nhiều panel, có review/provisioning phù hợp |
| Drilldown | Giữ thời gian, service, quyền khi chuyển Loki/Tempo |

## 16. Tự kiểm tra kiến thức

1. Hai panel hiển thị cùng giá trị **2,4%**, nhưng một query trả 0.024, một query trả 2.4. Phải đặt Unit nào và vì sao thresholds Absolute khác nhau?
2. Vì sao cùng Unit seconds chưa đủ để so **p95 latency** với **duration của một trace cụ thể**?
3. Một dashboard có memory `1073741824 bytes`. Tại sao dùng MiB/GiB ở một panel và MB/GB ở panel khác có thể làm người xem hiểu lầm?
4. CPU rate là `0.8 cores`. Có được gắn Percent 0–1 để trình bày 80% nếu chưa biết quota không?
5. Stat dùng Max 1h = 7% còn Time series cuối = 2%. Chúng mâu thuẫn về số liệu hay trả lời hai câu hỏi khác?
6. Tại sao một panel “Scrape OK” không chứng minh dịch vụ không có HTTP 5xx?
7. Nếu một panel tự map No data thành 0%, quy ước chung bị ảnh hưởng ra sao?
8. Tại sao màu đỏ của Stat không đồng nghĩa Grafana đã gửi alert?
9. Khi thay đổi biến service, vì sao field override theo regex cần được kiểm tra lại?
10. Cần so những lớp nào khi một người báo “hai panel có số khác nhau”?

**Gợi ý:** (1) Percent 0–1 với 0.024 và Percent 0–100 với 2.4, thresholds phải theo raw; (2) khác population/phép thống kê; (3) SI/IEC; (4) không; (5) khác Reduce/time range; (6) chỉ đo scrape; (7) che mất telemetry gap; (8) alert rule độc lập; (9) field name/labels có thể đổi; (10) nguồn, query, frame/transform, display và thời gian.

## 17. Ghi nhớ

**Giữ đơn vị và trình bày nhất quán giữa các panel** là giữ **cùng định nghĩa đại lượng, mẫu số, population, cửa sổ thời gian, raw unit và quy tắc hiển thị** trên các Stat, Gauge, Bar gauge, Time series, Table và các phần dashboard có cùng ý nghĩa. Unit, decimals, title, legend, thresholds, min/max và màu giúp người xem đọc kết quả; còn query, Reduce và transformations có thể tạo **giá trị khác**. Muốn so đúng, hãy bắt đầu từ dữ liệu, không bắt đầu từ màu: kiểm tra **source → query → frame → field config → panel**, giữ riêng No data với 0, và dùng Explore cùng drilldown sang Loki/Tempo để xác minh khi có sự cố. Chính sách hiển thị nên được review và quản lý thống nhất qua tài liệu, library panels hoặc provisioning phù hợp thay vì mỗi người đặt một quy ước riêng.
