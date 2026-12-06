# Dashboard khác kết quả truy vấn do mốc thời gian, bước hoặc phép biến đổi hiển thị

## 1. Tình huống: cùng một metric nhưng ba con số khác nhau

Đội vận hành theo dõi lưu lượng request bằng Prometheus và Grafana. Trong Prometheus Expression browser, câu truy vấn:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

trả kết quả gần **120 requests/s** tại thời điểm người trực kiểm tra. Trong dashboard Grafana, panel Time series chỉ hiển thị mức **110 requests/s** ở điểm cuối, còn ô Stat cùng metric báo **135 requests/s**. Một nhân viên kết luận “Grafana tính sai”, người khác cho rằng Prometheus đang mất samples.

Trước khi sửa bất kỳ cấu hình nào, cần phân biệt **ba phép tính đang được thực hiện**:

- **Prometheus instant query:** evaluate một biểu thức tại **một mốc thời gian** (mặc định là thời điểm request, hoặc mốc `time` được chỉ định).
- **Grafana Time series:** thường dùng **range query** gồm hàng loạt thời điểm đánh giá từ `start` tới `end`, cách nhau `step`. Panel có thể vẽ điểm cuối nhận được ở một timestamp **khác** với lần query instant.
- **Grafana Stat:** thường nhận kết quả range rồi áp một phép **Reduce/Calculation** như Last, Last not null, Mean, Max hoặc Total. Con số thống kê có thể là giá trị cuối, trung bình hay cực đại của **tập điểm đã lấy mẫu**, chứ không phải PromQL instant result.

Ngay cả khi tất cả đều hỏi cùng Prometheus, **khác evaluation time, step, range window hoặc phép biến đổi là đủ tạo kết quả khác nhau mà không có lỗi dữ liệu nào**.

Bài học thuộc chương **Xử lý sự cố** trong module `OBSERVABILITY_METRICS_PROMETHEUS`: vận hành Prometheus từ time-series model, scrape/discovery/relabeling đến PromQL, thiết kế nhãn, recording/alerting rules, local TSDB, Grafana, hiệu năng và cardinality. Chủ đề tập trung vào cách **tái hiện, chứng minh, định vị và sửa** sai khác giữa dashboard và một câu truy vấn so sánh.

### 1.1. Mục tiêu học tập

Sau bài, học viên có thể:

1. Tách các khái niệm **scrape timestamp**, **PromQL evaluation timestamp**, **dashboard end time**, **query range step** và **panel rendering timestamp**.
2. Đối chiếu Prometheus `/api/v1/query` với `/api/v1/query_range` trên cùng datasource/tenant và timestamp.
3. Giải thích vì sao `$__interval`, `$__rate_interval`, Min interval/Min step, Max data points và kích thước panel làm query khác nhau.
4. Phân biệt **PromQL range selector `[5m]`** với HTTP `query_range`/`step`: hai loại “range” phục vụ hai mục đích khác nhau.
5. Nhận diện lookback/staleness, sample age, counter resets, downsampling và query có quá ít samples.
6. Kiểm tra Grafana transformations: Reduce, Filter, Join, Merge, Group by, Add field from calculation, Sort và field overrides.
7. Giải thích cách biểu đồ tạo cảm giác sai do zero/null handling, units, decimals, stacking, y-axis scale hoặc missing data.
8. Điều tra lỗi tỷ lệ, percentiles/histograms và trung bình của tỷ lệ ở các bước tổng hợp khác nhau.
9. Xây lab ba services (exporter synthetic, Prometheus, Grafana) để thay đổi step, range và panel calculation một cách có kiểm soát.
10. Lập bảng bằng chứng và runbook cho sự cố dashboard lệch số; đặt guardrails cho SLI/SLO/alerts và tránh kết luận sai từ ảnh chụp màn hình.

### 1.2. Phạm vi và quy ước an toàn

- Các metric/giá trị trong bảng ví dụ, ngoài lab, **là số minh họa**. Không gán chúng cho hệ thống production cụ thể.
- Các lệnh thử gửi tới Prometheus sandbox; không bật admin/lifecycle/remote-write receiver API trên production để làm thí nghiệm.
- Không chép URL chứa credentials, authorization headers, nhãn nhạy cảm hoặc tenant identifiers chưa được phép vào ticket.
- Các UI controls của Grafana có thể đổi vị trí/tên theo phiên bản; dùng **Query inspector/Explore và data frame** làm chứng cứ thay vì tin hoàn toàn vào vị trí nút.
- `SPECIAL_NOTE` được giao rỗng; không có hướng dẫn đặc biệt ngoài tiêu đề và phạm vi module.

## 2. Bốn “đồng hồ” cần đối chiếu trước mọi phép so sánh

### 2.1. Một metric đi qua các thời điểm khác nhau

~~~mermaid
flowchart LR
    E["Event tại ứng dụng"] --> X["Exporter /metrics"]
    X -->|"scrape lúc t_s"| P[("Prometheus TSDB")]
    P -->|"evaluate tại t_e"| Q["PromQL API"]
    Q -->|"response timestamps"| G["Grafana data frame"]
    G -->|"Reduce / Transform / Draw"| V["Điểm vẽ / số hiển thị"]
~~~

Các thời điểm:

| Ký hiệu | Ý nghĩa | Ai quyết định? |
| --- | --- | --- |
| `t_event` | Sự kiện thật được ghi nhận | Application/exporter |
| `t_scrape` | Mẫu được Prometheus scrape/ghi (nếu không có explicit timestamp) | Scrape scheduler |
| `t_eval` | Thời điểm engine đánh giá PromQL expression | Instant query `time` hoặc từng bước range query |
| `t_panel` | Trục thời gian, pixel/điểm cuối hoặc phép Reduce của panel | Grafana/dashboard/visualization |

Với metric thông thường, **Prometheus thường gắn timestamp tại scrape**, không phải thời điểm business event. Nếu exporter cung cấp explicit timestamps và cấu hình cho phép, nguồn timestamp có thể khác; cần kiểm tra thực tế. Trục thời gian của panel có thể hiện múi giờ cục bộ, trong khi API timestamps đại diện cùng thời điểm tuyệt đối theo UTC.

### 2.2. Đồng hồ scrape không đồng nghĩa đồng hồ evaluation

Ví dụ:

~~~text
Scrape interval: 15s
Scrape timestamps: 10:00:02, 10:00:17, 10:00:32, 10:00:47, 10:01:02

Range query step: 60s
Evaluation timestamps: 10:00:00, 10:01:00, 10:02:00, ...
~~~

Một evaluation tại **10:01:00** có thể sử dụng sample **10:00:47** cho instant vector; ở thời điểm **10:01:02** sample mới nhất có thể là **10:01:02**. Với counter rate, cả hai evaluation còn dùng những samples nằm trong cửa sổ `[5m]` tương ứng. Vì vậy cùng query text có thể trả kết quả khác tại hai evaluation timestamps lệch vài giây.

### 2.3. `time()` không phải timestamp của một sample

~~~promql
time()

timestamp(up{job="api"})

time() - timestamp(up{job="api"})
~~~

- `time()` trả thời gian **đang đánh giá expression** tính bằng Unix seconds.
- `timestamp(up)` trả timestamp của **sample được chọn** trong instant vector.
- Hiệu có thể ước lượng tuổi sample tại evaluation time; nó **không** đo thời gian truyền business event đến exporter nếu metric không chứa event timestamp riêng.

Trong range query, `time()` có giá trị khác tại từng evaluation step.

### 2.4. Múi giờ chỉ đổi cách hiển thị cùng một thời điểm

~~~text
2026-12-06T03:00:00Z
= 2026-12-06 10:00:00 tại Asia/Ho_Chi_Minh (UTC+07:00)
~~~

Nếu Grafana display timezone là Browser/local trong khi người trực ghi mốc UTC ở API, nhãn trên trục x khác **7 giờ** nhưng hai timestamps có thể chỉ cùng một thời điểm. Phải quy tất cả evidence về ISO 8601 UTC hoặc Unix epoch. DST ở các khu vực có daylight-saving có thể tạo những giờ địa phương trùng/mất vào ngày đổi giờ; điều đó không làm TSDB tự thay đổi timestamp thực.

### 2.5. “Now” luôn dịch chuyển

Hai thao tác cách nhau 20 giây:

~~~text
10:00:00  Prometheus instant query query=... (time mặc định now)
10:00:20  Grafana dashboard Last 1h → end=now mới
~~~

không có cùng end/evaluation time. Ngay cả khi query text giống hệt, nguồn dữ liệu có thể đã thêm một hoặc nhiều scrape samples. Để kiểm chứng tái lập, **đóng băng mốc thời gian** thay vì mở hai tab rồi nhìn nhanh.

## 3. Instant query và range query: hai yêu cầu không tương đương

### 3.1. Prometheus instant endpoint

~~~http
GET /api/v1/query?query=up&time=2026-12-06T03%3A00%3A00Z
~~~

Tại timestamp được chọn, Prometheus đánh giá toàn bộ expression **một lần**. Response `data.resultType` có thể là `vector`, `scalar`, `matrix` hoặc `string` tùy expression/API, và trả các samples tương ứng. Khi không truyền `time`, engine dùng thời điểm request/now theo runtime.

### 3.2. Prometheus range endpoint

~~~http
GET /api/v1/query_range?query=up&start=...&end=...&step=60
~~~

Range endpoint đánh giá expression tại chuỗi timestamps `start, start+step, ...` tới `end` nếu bước cuối nằm trong khoảng. Với cùng biểu thức instant-vector và nhiều evaluation times, response thường là `matrix` (mỗi series có nhiều `values`).

**Quan trọng:** `query_range` không có nghĩa “trả mọi raw samples trong TSDB” và `step` không phải cách Prometheus **ghi** samples. Nó chạy **một phép tính PromQL lặp lại** với khoảng cách evaluation do client yêu cầu.

### 3.3. Range selector trong PromQL khác HTTP range

~~~promql
rate(http_requests_total[5m])
~~~

`[5m]` là cửa sổ dữ liệu mà **mỗi lần đánh giá** `rate` đọc ngược từ thời điểm evaluation. Một HTTP request:

~~~text
start = 10:00:00
end   = 10:05:00
step  = 60s
query = rate(http_requests_total[5m])
~~~

sẽ đánh giá tại `10:00, 10:01, ... 10:05`, và **mỗi thời điểm** lại đọc các samples trong cửa sổ 5 phút tính về quá khứ của chính nó. `step=60` **không đổi `[5m]` thành 60 giây**.

### 3.4. Bảng phân biệt các tham số thường bị trộn

| Thành phần | Ví dụ | Tác động |
| --- | --- | --- |
| `scrape_interval` | `15s` | Nhịp thu samples vào TSDB |
| `evaluation_interval` | `30s` | Nhịp recording/alerting rule; không phải step mọi query UI |
| Instant query `time` | `2026-12-06T03:00:00Z` | Mốc evaluation đơn |
| Range query `start`/`end` | Last 1h | Khoảng evaluations |
| Range query `step` | `30s` | Khoảng cách giữa evaluations trả về |
| PromQL range selector | `rate(x[5m])` | Cửa sổ samples được đọc tại mỗi evaluation |
| Grafana Max data points | `600` | Đề xuất độ phân giải points cho panel |
| Grafana `$__interval` | `30s` | Macro được thay theo range/resolution/Min interval |
| Grafana `$__rate_interval` | `1m` hoặc lớn hơn | Macro hướng đến range thích hợp cho `rate`/`increase` |
| Stat reducer | `Last` / `Mean` | Phép tính trên giá trị data frame được panel nhận |
| Unit/axis | requests/s, ms, % | Biểu diễn/định dạng không nhất thiết thay data |

### 3.5. Cùng câu truy vấn text nhưng khác `step`

Giả sử metric gauge bật ở 100 trong 20 giây rồi về 0:

~~~text
Time          10:00   10:00:20   10:00:40   10:01
Gauge value      0       100         0          0
~~~

Range query step `10s` có thể bắt gặp đỉnh 100; step `60s` với evaluation đúng phút có thể chỉ thấy 0 ở cả đầu và cuối. Đây là **mất thông tin do lấy mẫu evaluation thưa**, không phải mất raw samples trong TSDB. Thay đổi start alignment cũng có thể làm bước 60 giây rơi vào thời điểm khác và bất ngờ thấy đỉnh.

### 3.6. Các điểm vẽ không phải lúc nào là raw timestamp

Một Time series panel có thể render points/lines giữa các evaluation timestamps từ API. Một Stat panel có thể tính Max/Mean trên **những points đã trả về**. Nếu query step thưa bỏ lỡ đỉnh, Stat(Max) cũng bỏ lỡ đỉnh, ngay cả khi series có raw samples cực đại trước đó. Muốn biết **max raw gauge trong khoảng** với granularity theo samples, có thể dùng `max_over_time(gauge[1h])` tại một evaluation time được kiểm soát thay vì giả định Max panel trên downsampled points bằng raw maximum.

## 4. Đối chiếu hai kết quả bằng một phép so sánh có thể tái hiện

### 4.1. Bảy yếu tố phải giống nhau

Muốn nói “Grafana khác Prometheus”, trước hết đối chiếu:

1. **Datasource URL, datasource UID, tenant, Prometheus shard/replica hoặc global query backend** — không nhầm local Prometheus với long-term backend.
2. **Expanded PromQL expression** — sau khi Grafana thay macros và template variables.
3. **Evaluation time** hoặc toàn bộ `start`/`end`/`step`.
4. **Query type** — Instant hay Range.
5. **Scrape/recording rule label context** — `job`, `instance`, `cluster`, `replica`.
6. **Response JSON** — `resultType`, actual `values` và warnings/infos/errors.
7. **Grafana transformations + calculations + units + overrides** — những thao tác sau response.

Nếu một yếu tố khác, **chưa có bằng chứng engine tính sai**.

### 4.2. Query inspector là bằng chứng ở ranh giới mạng

Trên một Grafana panel (đường dẫn UI thay đổi theo phiên bản), dùng **Inspect → Query** hoặc **Query inspector** để xem:

- Câu query thực tế gửi đi và các macro đã expand.
- Query mode `instant`/`range`.
- Requested `start`, `end`, `step`/`intervalMs`/`maxDataPoints`.
- Datasource UID/URL (đọc an toàn, không copy credentials).
- Raw response/trace và warnings/errors.

**Panel editor text không đủ:** một expression nhìn như `rate(x[$__rate_interval])` chưa phải PromQL cuối cùng gửi đi; macro có thể expand khác khi kéo thời gian hoặc thay chiều rộng panel.

### 4.3. Cố định thời gian thay vì so “now” trên hai tab

Một kịch bản:

~~~text
Dashboard time range: 2026-12-06 03:00:00Z → 03:30:00Z
Panel step:             30s
Actual query:           sum(rate(http_requests_total[5m]))
Metric source:          same Prometheus / same tenant
Calculation:            Last not null
~~~

Truy vấn lại Prometheus `/api/v1/query_range` với **chính xác các tham số** trên; so response points với Grafana **Table view trước transformations**. Nếu raw points đã giống, kết quả sai khác xuất hiện **sau API**, trong reducer/transform/unit/visualization. Nếu raw points khác, kiểm tra source/cache/HA/downsampling/time params trước.

### 4.4. Mẫu bằng chứng kiểm toán

~~~text
Incident ID:
Compared at UTC:
Grafana version / panel URL (quyền truy cập nội bộ):
Grafana datasource UID / tenant / query backend:
Prometheus version / endpoint:
Panel query original:
Query inspector expanded PromQL:
Query mode instant/range:
HTTP start/end/step or time:
PromQL range selectors:
Actual response resultType + sample timestamps:
Panel transformations in order:
Panel reducer and field calculations:
Unit / decimals / axis scale / stacking / null handling:
Observed dashboard value:
Observed API value at same timestamp:
Conclusion: source/query/step/transform/render:
Owner, change/rollback, verification:
~~~

Ghi times dưới dạng UTC/epoch và source identity. Không đính kèm raw payload nếu chứa customer labels/secrets; chỉ giữ synthetic series hoặc extract đã được duyệt.

## 5. Grafana tự chọn `step` và độ rộng cửa sổ như thế nào?

### 5.1. Kích thước panel có thể thay query

Grafana thường tính khoảng điểm mục tiêu từ **độ dài time range và độ phân giải hiển thị/Max data points**. Ví dụ:

~~~text
Time range = 6 giờ = 21.600 giây
Max data points ≈ 600
Khoảng cách ban đầu ≈ 21.600/600 = 36 giây
Sau làm tròn/lựa chọn min interval → step có thể thành 1m
~~~

Con số cuối phụ thuộc datasource plugin, Prometheus scrape config, Grafana version, panel width, Min interval/Min step và các giới hạn truy vấn. **Không coi 36 giây là một kết quả bắt buộc**: kiểm tra `step` thực tế trong Query inspector.

Khi cùng dashboard:

- Panel A rộng 1.200 px có thể hỏi dày hơn Panel B chỉ rộng 300 px.
- Thu nhỏ cửa sổ trình duyệt có thể làm `step` tăng.
- Phóng to một khoảng 10 phút có thể làm `step` giảm.
- Mở “Last 7 days” có thể làm step lớn hơn nhiều so với “Last 15 minutes”.

Do đó **screenshot của hai panel cùng query không phải phép thử công bằng** nếu chưa đối chiếu resolution.

### 5.2. `$__interval` là macro truy vấn, không chỉ thuộc tính hiển thị

Giả sử panel dùng:

~~~promql
sum(rate(http_requests_total[$__interval]))
~~~

Khi người dùng đổi time range hoặc panel width, `$__interval` được Grafana expand thành giá trị khác. Biểu thức thực tế có thể lần lượt là:

~~~promql
sum(rate(http_requests_total[15s]))

sum(rate(http_requests_total[1m]))

sum(rate(http_requests_total[10m]))
~~~

Các biểu thức trên **không tương đương**, vì cửa sổ tính `rate()` thay đổi. Nếu scrape interval là 15 giây, `rate(x[15s])` có thể không có đủ hai samples do pha lịch; khi mở range lớn hơn, `rate(x[10m])` trả kết quả ổn hơn nhưng làm mượt spike. Vì thế dùng `$__interval` trực tiếp trong `rate()` là nguồn sai khác khá phổ biến.

### 5.3. `$__rate_interval` được thiết kế cho Counter rates

Trong Grafana Prometheus datasource hiện đại, macro `$__rate_interval` thường được thiết kế đủ dài cho `rate()`/`increase()` và tránh range quá ngắn so với scrape interval. Công thức mô tả phổ biến:

\[
\text{rateInterval}
=\max(\text{query interval}+\text{scrape interval},\,4\times\text{scrape interval}).
\]

Việc xác định **scrape interval** ở đây dựa trên cấu hình datasource/Min step và version; Grafana không tự đọc mọi `scrape_interval` riêng biệt của từng target. Giá trị `$__rate_interval` phải được kiểm chứng trong **expanded query**, đặc biệt khi jobs scrape không cùng nhịp.

Với scrape interval 15 giây:

~~~text
4 × scrape interval = 60 giây
Nếu query interval = 15 giây → rate window thường không nhỏ hơn 60 giây
Nếu query interval = 5 phút → rate window có thể lớn hơn 5 phút
~~~

Điều này **không** biến Grafana thành một nguồn sự thật mới. Nếu muốn đối chiếu với câu lệnh Prometheus viết cố định `rate(x[5m])`, phải so với **biểu thức đã expand**, không giả định `$__rate_interval` bằng 5 phút.

### 5.4. Min interval, Min step và scrape interval không cùng một mục đích

| Tham số | Vai trò | Sai lầm thường gặp |
| --- | --- | --- |
| Prometheus `scrape_interval` | Nhịp thu samples của job | Tưởng đổi Grafana step sẽ làm scrape nhanh hơn |
| Grafana Min interval | Giới hạn resolution đề xuất cho query/biểu đồ tùy query type/datasource | Đặt quá lớn để “giảm tải” rồi bỏ lỡ spike |
| Grafana Prometheus Min step | Gợi ý/lấy giá trị scrape interval cho tính macros và bước tối thiểu theo plugin | Khai báo 1 phút dù job thực scrape 15 giây rồi so với `rate[1m]` |
| Max data points | Số điểm dữ liệu mong muốn panel nhận/vẽ | Tưởng đây là số raw samples được lưu |
| Query range `step` | Bước đánh giá PromQL | Tưởng nó thay đổi TSDB retention |
| PromQL `[5m]` | Cửa sổ samples cho function | Tưởng đó là 5 phút time range của dashboard |

Theo phiên bản Grafana, các tuỳ chọn có thể nằm ở datasource configuration, panel Query options hoặc query editor. Chỉ ghi **giá trị thực tế đã được gửi đến Prometheus** là bằng chứng quyết định.

### 5.5. Vì sao Grafana Time series và Prometheus Graph lệch khi zoom?

Giả sử hai giao diện chọn resolution tự động khác nhau:

~~~text
Grafana:          start=10:00, end=11:00, step=10s
Prometheus Graph: start=10:00, end=11:00, step=60s
Query:            max_over_time(queue_depth[1m])
~~~

Mỗi điểm tại từng timestamp lại lấy maximum trong 1 phút trước đó, nhưng hai bộ timestamps được đánh giá khác nhau. Một spike 20 giây nằm **giữa** những lần evaluation step 60 giây có thể vẫn nằm trong cửa sổ 1 phút ở một điểm, hoặc không, tùy pha/trục. Không khẳng định mọi spike đều mất; hãy **chạy lại cùng start/end/step** để kiểm tra.

### 5.6. Time range override và time shift ở cấp panel

Một panel có thể override dashboard “Last 6h” thành “Last 24h” hoặc time shift “1w”. Nếu bạn so biểu đồ:

~~~text
Dashboard global range: Last 6h
Panel override:          Last 24h
Panel time shift:        1w
~~~

thì tập điểm và evaluation timestamps khác toàn bộ. Kiểm tra panel Query options/Time range/Time shift, không chỉ timezone toàn dashboard. Trong Grafana, time override có hành vi cụ thể khi dùng absolute range tùy version; **query inspector là nguồn xác nhận**.

### 5.7. Biên `start`/`end` và làm tròn bước

Hai client có thể căn chỉnh `start`/`end` theo ranh giới step để cache và tạo trục x ổn định:

~~~text
Client A: start=10:00:05, end=10:05:05, step=30s
Client B: start=10:00:00, end=10:05:00, step=30s
~~~

Chỉ lệch 5 giây có thể làm:

- Một scrape mới được đưa vào window ở A nhưng chưa vào B.
- Một sample cũ rời cửa sổ ở A trước B.
- Một value xuất hiện ở “last point” khác nhau.
- `rate` extrapolation thay đổi.

Với counter có nhiều đột biến hoặc gauge lên/xuống nhanh, chênh lệch có thể đáng kể. Đừng ép kết luận “backend inconsistent” khi request timestamps không bằng nhau.

## 6. Lookback, staleness và no-data làm con số “Last” khó hiểu

### 6.1. Instant selector tìm mẫu gần nhất chứ không tạo sample mới

Prometheus instant-vector selector thường chọn mẫu gần `t_eval` trong khoảng lookback (mặc định phổ biến là 5 phút nếu cấu hình không thay đổi), miễn không bị stale semantics loại. Khi exporter ngừng xuất metric hoặc target biến mất:

- Điểm dữ liệu cuối có thể vẫn nằm trong range hiển thị.
- Query tại cuối range có thể trả **vector rỗng**.
- Grafana Last not null có thể hiển thị **một điểm cũ**, tùy data frame/panel calculation.

Một ô Stat hiển thị 85 vì chọn **Last not null** trên range không đủ chứng minh hiện tại metric còn khỏe.

### 6.2. `Last` khác `Last not null`

Giả sử một data frame có các giá trị:

~~~text
10:00  60
10:01  62
10:02  null
10:03  null
~~~

Những lựa chọn tính toán:

| Calculation | Ví dụ kết quả | Ý nghĩa |
| --- | --- | --- |
| Last | Có thể null/no value | Dữ liệu ở cuối không có giá trị |
| Last not null | 62 | Giá trị hợp lệ gần nhất **trong data frame** |
| Mean | 61 (nếu chỉ tính 60 và 62) | Trung bình các points không-null tùy reducer |
| Max | 62 | Giá trị cực đại trong points |
| Total | 122 | Tổng các values trong data frame, không nhất thiết là tổng events |

Không lấy bảng trên như định nghĩa mọi version/plugin: cách xử lý NaN/null và data frames có thể khác. Cần **Inspect → Data → Frame** và xác minh reducer chính xác. Nếu panel chọn “Last not null”, nên hiển thị kèm freshness/age để không che telemetry stale.

### 6.3. `timestamp` và độ mới mẫu

~~~promql
time() - timestamp(up{job="checkout-api"})

time() - timestamp(http_requests_total{job="checkout-api"})
~~~

Các biểu thức này đo tuổi **sample được chọn** so với evaluation time, không phải tuổi event nghiệp vụ. Có thể phát hiện ingest lag/stale trong phạm vi selector vẫn trả series; nếu selector rỗng hoàn toàn, biểu thức age cũng rỗng — cần thêm **absence/expected inventory**.

### 6.4. Missing samples trong cửa sổ của `rate()`

~~~promql
rate(http_requests_total[1m])

count_over_time(http_requests_total[1m])
~~~

Nếu chỉ có một sample trong khoảng một phút, `rate` thường không trả kết quả. Grafana có thể “No data” ở những điểm zoom sâu, còn Prometheus instant với `[5m]` có đủ mẫu và trả số hợp lý.

Không chữa bằng cách:

~~~promql
rate(http_requests_total[1m]) or vector(0)
~~~

trừ khi bạn đã chứng minh absence **thực sự có nghĩa 0** trong nghiệp vụ. Metric chưa đủ samples khác với 0 requests.

### 6.5. `up=0` và mất target khác nhau

~~~promql
up{job="checkout-api"} == 0

absent_over_time(up{job="checkout-api"}[10m])
~~~

`up=0` chỉ thấy targets còn trong scrape pool nhưng scrape fail. Nếu target bị loại khỏi service discovery, series `up` có thể không tồn tại; một panel được cấu hình nối line/null có thể che mất thời điểm mất target. Một rule `absent_over_time` khi Prometheus còn chạy có thể báo **toàn job** mất dữ liệu, không mặc nhiên nhận diện từng instance trong job nhiều targets.

### 6.6. Staleness không thể “sửa” bằng cách kết nối điểm vẽ

Grafana có chế độ nối null gaps, render disconnected, zero-value hoặc span nulls tùy plugin/version. Một line nối qua một khoảng không có samples làm hình ảnh **trông liên tục**, nhưng không tạo lại quan sát đã thiếu trong Prometheus.

Với SLI, cân nhắc biểu diễn:

- Gaps để phát hiện thiếu đo.
- Đường riêng `up`/freshness.
- Trạng thái “No data / Unknown” thay cho 0 khi monitoring degraded.
- Alert về scrape failure/expected source coverage.

Không dùng mode “Connect null values” như phương án khôi phục dữ liệu.

## 7. Counter, `rate()`, `increase()` và mối quan hệ với step

### 7.1. Counter không phải requests/s

Counter tổng:

~~~promql
http_requests_total{job="checkout-api"}
~~~

thường tăng theo thời gian và reset khi process restart. Muốn requests/s:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

Muốn ước lượng số requests trong cửa sổ:

~~~promql
sum by (job) (
  increase(http_requests_total{job="checkout-api"}[5m])
)
~~~

`increase(counter[5m])` gần tương đương `rate(counter[5m]) * 300` với extrapolation/counter reset handling tương ứng. Không so một **số events trong 5 phút** với một **tốc độ events/s** như hai con số phải bằng nhau.

### 7.2. `rate` được tính tại từng bước evaluation

Ví dụ một counter có các bursts:

~~~text
10:00–10:04  10 requests/s
10:04–10:05  100 requests/s
10:05–10:09  10 requests/s
~~~

Ở evaluation 10:05:

- `rate(counter[1m])` gần burst 100 requests/s nếu có đủ mẫu và chất lượng quan sát tốt.
- `rate(counter[5m])` gần trung bình có trọng số theo thời gian trong 5 phút, thấp hơn nhiều so với 100.
- `rate(counter[10m])` làm mượt burst thêm.

Khi query text dùng `$__rate_interval`, việc Grafana thay window là một thay đổi **toán học**, không đơn thuần đổi số điểm vẽ.

### 7.3. Counter reset và `irate()`

`irate()` dùng hai samples cuối của cửa sổ để tính tốc độ tức thời, nhạy với biến động, thường phù hợp biểu đồ quan sát hơn alert/SLO ổn định. Khi thay evaluation step, hai samples “cuối” có thể khác và spike lớn, trong khi `rate()` dùng nhiều samples.

Không so:

~~~promql
irate(http_requests_total[5m])
~~~

với:

~~~promql
rate(http_requests_total[5m])
~~~

rồi cho rằng Grafana hoặc Prometheus tính sai. Chúng là hai functions khác nhau. `rate()` tự xử lý counter resets; khi tổng hợp nên **rate trước, rồi sum**, tránh `rate(sum(counter)[5m:])` gom các resets/identity theo cách có thể làm sai kết quả.

### 7.4. Subquery `[range:resolution]` tạo thêm nhịp đánh giá

~~~promql
max_over_time(
  sum(rate(http_requests_total[5m]))[1h:30s]
)
~~~

Ở mỗi outer evaluation, inner subquery đánh giá biểu thức `sum(rate(...[5m]))` trên một giờ với resolution 30 giây, rồi lấy maximum. Thay `[1h:30s]` thành `[1h:5m]` có thể bỏ lỡ những đỉnh giữa các bước; thay outer HTTP `step` lại tạo một tập outer evaluations khác.

Cần phân biệt **ba kích thước**:

1. Inner function window `[5m]`.
2. Subquery range/resolution `[1h:30s]`.
3. HTTP query_range `start/end/step`.

Các layers này không tự đồng bộ với nhau chỉ vì panel đang dùng “Last 1h”.

### 7.5. `@` và `offset` làm query cố định hoặc dịch chuyển thời điểm

~~~promql
http_requests_total offset 1h

http_requests_total @ 1735689600
~~~

`offset` dịch thời gian selector; `@` gắn selector vào timestamp Unix cụ thể (nếu phiên bản Prometheus hỗ trợ syntax tương ứng). Một panel so cùng expression với một query chứa `offset` có thể hiển thị dữ liệu trước đó. Đừng bỏ qua các modifier trong expanded PromQL hoặc Grafana panel Time shift.

### 7.6. Khi cần cố định peak hoặc count thật

Từ dữ liệu gauge:

~~~promql
max_over_time(demo_queue_depth{service="alpha"}[1h])
~~~

đo maximum **trên samples trong range** tại một evaluation time. Nếu panel dùng Time series reducer Max trên một range query step=10m, Max chỉ nhìn maximum **của các points được trả**, trừ khi bản thân expression đã dùng đủ cửa sổ/rules để bảo toàn đỉnh. Hai giá trị này có thể khác. Chọn phép đo phù hợp mục đích: **peak over raw samples**, **mean of evaluation points** hay **time-weighted average** không tự tương đương.

## 8. Grafana transformations: nhận cùng response nhưng hiển thị kết quả khác

### 8.1. Phân biệt nơi phép tính xảy ra

~~~mermaid
flowchart LR
    QUERY["PromQL expression"] --> API["Prometheus API response"]
    API --> FRAME["Grafana data frame"]
    FRAME --> TRANS["Panel transformations"]
    TRANS --> RED["Calculations / Reduce"]
    RED --> DISP["Units, overrides, axes, drawing"]
~~~

**PromQL** chạy ở query engine; **Transformations** và nhiều **Field calculations** của Grafana được áp sau khi datasource trả data frames. Tùy plugin/engine, một số transformations có thể diễn ra theo đường backend hoặc frontend. Điểm cần kiểm chứng không phải nơi chạy cụ thể mà là **response đầu vào và kết quả sau phép biến đổi có khác nhau không**.

### 8.2. Ví dụ Time series và Stat có cùng PromQL

Giả sử range query trả các điểm:

| Timestamp UTC | Requests/s |
| --- | ---: |
| 10:00 | 80 |
| 10:01 | 120 |
| 10:02 | 100 |
| 10:03 | 160 |
| 10:04 | 90 |

Một panel Time series vẽ **năm điểm**. Panel Stat có thể hiển thị:

| Calculation | Kết quả |
| --- | ---: |
| Last | 90 |
| Max | 160 |
| Min | 80 |
| Mean (arithmetic trên năm điểm) | 110 |
| Total (tổng năm giá trị) | 550 |

**“Total = 550” không nghĩa có 550 HTTP requests**: nó chỉ cộng năm giá trị requests/s tại năm evaluation timestamps. Muốn số requests trong 5 phút, sử dụng biểu thức có semantics đúng với Counter, ví dụ `increase(counter[5m])` tại một evaluation time hoặc phép tích phân/tổng hợp phù hợp qua các cửa sổ không chồng nhau.

### 8.3. Reduce nên nằm ở bước nào?

Hai cách:

~~~promql
# PromQL trả một series tổng RPS theo thời gian.
sum(rate(http_requests_total[5m]))
~~~

sau đó Stat Reduce Max trên các điểm range query.

So với:

~~~promql
# Tại một mốc evaluation, lấy max của RPS
# trên subquery một giờ với resolution 30 giây.
max_over_time(
  sum(rate(http_requests_total[5m]))[1h:30s]
)
~~~

Hai cách có thể cho số khác vì:

- Stat reducer chỉ có **những điểm range query đã trả**.
- Subquery có resolution riêng và cửa sổ riêng.
- Outer evaluation time có thể khác point cuối.
- Kết quả cũng chịu ảnh hưởng lookback/staleness và rule/source coverage.

Nếu operational requirement là “peak RPS trong một giờ, độ phân giải 30s”, hãy định nghĩa rõ phép tính ở **PromQL/query layer** và kiểm thử nó; đừng phụ thuộc ngầm vào width của panel.

### 8.4. Transformation `Reduce`, `Merge`, `Join`, `Group by`

| Transformation phổ biến | Có thể làm gì? | Rủi ro so với PromQL |
| --- | --- | --- |
| Reduce | Thu một series thành Last/Mean/Max/Total/Count | Giá trị không còn là sample tại `t_eval` |
| Filter fields by name | Chỉ giữ một số series/fields | “Mất” một series sau API |
| Join by field/time | Nối frames theo time/label | Mất rows khi timestamps không khớp, tùy join type |
| Merge series/tables | Gộp records hoặc frames | Lặp/dồn fields nếu keys không duy nhất |
| Group by | Gom fields và tính toán nhóm | Semantics khác `sum by()` nếu làm trên rows/points khác |
| Add field from calculation | Tạo tỷ lệ, tổng hoặc phép toán nhị phân | Dễ chia sai denominator hoặc cộng khác timeframe |
| Labels to fields | Chuyển series labels thành table columns | Series bị tách/gộp theo keys và transforms tiếp theo |
| Organize/Sort | Đổi thứ tự hoặc ẩn fields | “Last row” có thể không còn là timestamp mới nhất nếu sort sai |

Tên/behavior cụ thể thay đổi theo Grafana version và visualization plugin. Một panel có **nhiều transformations theo thứ tự**; đổi thứ tự có thể đổi kết quả, đặc biệt Filter trước Join, Join trước Reduce, Group by trước calculation.

### 8.5. Join theo timestamp có thể loại dữ liệu hợp lệ

Giả sử Query A trả:

~~~text
t=10:00:00  A=5
t=10:01:00  A=8
~~~

Query B trả:

~~~text
t=10:00:30  B=2
t=10:01:30  B=3
~~~

Nếu Grafana dùng một phép join **yêu cầu timestamp bằng nhau**, có thể không còn row nào. Điều đó không chứng minh metric B không tồn tại trên Prometheus. Cần kiểm tra exact timestamps, outer/inner join semantics và đã resample/alignment đúng hay chưa.

**Đừng tự join “theo thời điểm gần nhất” để tính SLO** nếu không có ràng buộc kỹ thuật rõ về time tolerance. Điều đó có thể ghép numerator ở phút khác denominator.

### 8.6. Transformation tính ratio khác PromQL vector matching

Với hai queries:

~~~promql
# A: số lỗi/s theo service
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)

# B: tổng requests/s theo service
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Nếu bạn thêm Grafana “Add field from calculation: A/B”, cần kiểm tra:

- Series được ghép **theo service + timestamp** hay theo thứ tự field/row?
- Các services không có series lỗi có bị thiếu hoặc coi thành 0 sai cách?
- Query A/B có dùng cùng `start/end/step/window`?
- Missing denominator/0 denominator được xử lý ra sao?
- Panel field có label `service`/`cluster` chính xác không?

Thường dễ kiểm soát hơn khi định nghĩa tỷ lệ ngay bằng PromQL:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Khi đó Prometheus vector matching được xác định rõ theo labelsets (vẫn cần xem labels/denominator). Trong Grafana, giữ transform chỉ phục vụ trình bày nếu có thể.

### 8.7. Khi panel hiển thị nhiều fields “cùng tên”

Time series có thể có nhiều labelsets:

~~~text
{service="checkout",instance="a"} 40
{service="checkout",instance="b"} 60
~~~

Một panel `Legend: service` có thể khiến cả hai lines có display name “checkout”, trông như bị lặp/ghi đè. Prometheus vẫn trả **hai series khác nhau**. Kiểm tra full labels trong Inspect Data, không dùng legend alias làm series identity.

## 9. Field overrides, units, null handling và hình vẽ có thể gây hiểu sai

### 9.1. Unit conversion không thay đổi số gốc

Ví dụ Prometheus trả:

~~~text
http_request_duration_seconds_sum / count = 0.325 seconds
~~~

Nếu Grafana set unit **milliseconds (ms)**, panel hiển thị **325 ms**. Nếu một panel để `seconds`, người xem thấy **0.325 s**. Hai số nhìn khác nhưng cùng đại lượng.

Với tỷ lệ:

~~~text
PromQL result = 0.042
Display unit "Percent (0.0-1.0)" → 4.2%
Display unit "Percent (0-100)"   → 0.042%
~~~

Không nhân 100 **và** chọn unit tự nhân 100 lần nữa. Định nghĩa contract: query trả tỷ lệ trong `[0,1]` hoặc phần trăm `[0,100]`, rồi cấu hình unit phù hợp.

### 9.2. Decimals và rounding che sai khác nhỏ

Grafana có thể format:

~~~text
Raw:       0.9996
Displayed: 1.00  (hai chữ số thập phân)
~~~

Một threshold alert ở 0.9995 có thể thay trạng thái dù ô Stat trông như “1.00”. Để điều tra SLO, kiểm tra **raw response precision** và threshold thực, không dựa vào con số đã làm tròn trên ảnh.

### 9.3. Y-axis range, log scale và clipping

Một biểu đồ cố định y-axis min=0/max=100 có thể cắt dữ liệu 120; log scale phóng đại/thu hẹp biến động; dual axis khiến hai đường có tương quan hình ảnh sai. Đây là khác biệt về **hiển thị**, không phải PromQL.

Trong lúc chẩn đoán:

1. Tắt stacked/filled/transform nếu cần kiểm chứng.
2. Đặt linear scale và auto y-axis tạm thời trên panel copy trong sandbox.
3. Đối chiếu raw sample values/timestamps ở Inspect Data.
4. Chỉ khôi phục styling đã review khi số liệu đúng.

### 9.4. Stacking không nhất thiết là phép tổng hợp trong engine

Nếu hai series `alpha=20` và `beta=2` được vẽ dạng stacked, đường top của beta có thể nằm ở **22** trên trục y, dù raw beta value vẫn là **2**. Một người hover sai vùng hoặc nhìn top line có thể báo “beta 22”. Tắt stacking hoặc dùng legend/raw Inspect Data để xác minh. Phép **sum by()** trong PromQL mới là aggregation logic có thể dùng cho alert/SLI.

### 9.5. “Null as zero” có thể biến mất đo thành hiệu năng tốt

Metric latency/p95 biến mất vì histogram bị lọc hoặc target DOWN. Nếu panel chuyển null thành **0 ms**, dashboard có thể báo “latency về 0” đúng lúc dịch vụ mất telemetry, khiến SLO trông đẹp giả.

Đúng hơn:

- Giữ No data hoặc Missing/Unknown cho telemetry thiếu.
- Hiển thị sức khỏe nguồn `up` và expected population.
- Chỉ fill zero nếu metric contract thật sự xác nhận absence nghĩa zero.
- Không dùng field overrides của Grafana để “sửa” dữ liệu đã mất trên TSDB.

### 9.6. Stat `Show: All values` và `Calculate`

Một Stat visualization có thể hiển thị **nhiều fields/rows** hoặc một giá trị tổng hợp, tùy cấu hình:

~~~text
Time series result: alpha requests/s, beta requests/s
Stat Show All values:    hai giá trị hoặc nhiều dòng
Stat Calculate Last:     một giá trị cho mỗi field
Stat Transform Reduce:  có thể tạo một bảng với các phép tính trước render
~~~

Nếu một panel hiển thị một con số 22 và panel khác hiển thị alpha=20, beta=2, cần xem nó có **sum** bằng PromQL hay đã Reduce/Merge fields sau API. “Stat luôn là instant query” là suy luận sai.

### 9.7. Threshold color, mappings và display name

Color đỏ/vàng/xanh, value mappings như “0 → OK”, display name templates và field overrides có thể thay **cách người dùng hiểu dữ liệu**, nhưng không nhất thiết sửa numeric value. Một mapping có thể hiển thị “Healthy” cho 0 trong khi 0 là lỗi; panel có thể gắn sai unit cho field A vì override regex match nhầm fields.

Khi incident, ghi raw value, mapped label và rule threshold riêng. Không dùng màu/nhãn hiển thị làm bằng chứng Prometheus trả một giá trị khác.

## 10. Histogram, percentiles và SLI: không được nhầm phép tổng hợp

### 10.1. Phép tính latency p95 với histogram cổ điển

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

`histogram_quantile` ước lượng phân vị từ bucket counters của classic histogram; độ chính xác bị giới hạn bởi bucket boundaries và phân bố dữ liệu. Bỏ label `le` khỏi aggregation sẽ làm hàm không có đủ thông tin. Sử dụng khác nhau giữa `rate(...[5m])` và `rate(...[$__rate_interval])` có thể tạo p95 khác nhau khi panel zoom.

Native histogram dùng biểu thức/khả năng hỗ trợ phù hợp theo version, ví dụ `histogram_quantile(0.95, sum by (service) (rate(native_histogram_metric[5m])))`; đừng mặc định native histogram có `_bucket`/`le` như classic.

### 10.2. Trung bình p95 giữa instances thường sai

Giả sử:

~~~text
instance a: 100 requests, p95 100 ms
instance b: 900 requests, p95 500 ms
~~~

Lấy trung bình hai p95 là 300 ms **không phải** global p95. Percentiles không có tính cộng/tuyến tính như counters, và traffic weights cũng không tự làm cho average-of-p95 thành đúng. Phải tổng hợp **bucket rates/distributions trước**, sau đó tính phân vị từ phân bố đã gộp đúng scope.

Nếu Grafana Transformation Mean trên hai fields `p95_a`/`p95_b`, kết quả là **mean of percentiles**, không phải `histogram_quantile` của global distribution.

### 10.3. Trung bình error ratios cũng sai khi traffic khác

| Service | Requests | Errors | Error ratio |
| --- | ---: | ---: | ---: |
| Alpha | 100 | 10 | 10% |
| Beta | 900 | 9 | 1% |
| Toàn hệ thống | 1.000 | 19 | **1,9%** |

Trung bình không trọng số `(10%+1%)/2=5,5%` sai. Query tổng:

~~~promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
~~~

Miễn numerator/denominator từ **cùng data scope/time window**, query trả tỷ lệ lỗi tổng theo tốc độ requests. Cần kiểm tra thiếu series ở numerator không bị diễn giải sai, và denominator >0.

### 10.4. Range query trước rồi Stat Mean khác tỷ lệ trên tổng traffic

Giả sử error ratio tại hai phút:

~~~text
10:00  ratio=50%, total traffic=2 requests
10:01  ratio=1%,  total traffic=1.000 requests
~~~

Grafana Stat Mean của hai ratio points là **25,5%**. Tỷ lệ lỗi trên tổng hai khoảng là gần **1,1%** nếu 1 lỗi trong 2 requests cộng 10 lỗi trong 1.000 requests. Đó là hai đại lượng khác nhau; để tính **tỷ lệ lỗi trên toàn time range**, phải tổng numerator/denominator trên cùng range, không lấy Mean của các điểm tỷ lệ không cùng trọng số.

### 10.5. Trộn dữ liệu thiếu và phép làm mượt

Một dashboard có thể dùng recording rules với cadence 1 phút, panel query raw histogram ở cadence 15 giây. Hai expressions cùng chữ “p95” nhưng:

- Recording rule đã làm tròn hoặc sum theo label sets khác.
- Rule chỉ được đánh giá mỗi phút.
- Có khoảng mất rule evaluation, sai khác so với raw query chạy sau.
- Recording metric có thể bị stale khi rule group không tạo output.
- Query raw lấy cửa sổ 5 phút kết thúc ở thời điểm khác.

Không dùng panel transformations để nối một “đường” giả giữa hai dữ liệu không đồng nhất. Khi cần so, chạy **chính raw rule expression** tại từng timestamp của recording output và xem rule evaluation health.

## 11. Không chỉ là panel: datasource, query backend và lịch sử cũng có thể khác

### 11.1. “Cùng metric name” không có nghĩa cùng dataset

~~~text
Grafana datasource A → local Prometheus instance 1
Grafana datasource B → global query / HA dedup tier
Grafana datasource C → long-term remote storage
~~~

Một metric có `service="checkout"` trong cả ba nhưng:

- Local instance 1 chỉ giữ một subset targets hoặc retention ngắn.
- Global query tier hợp nhiều clusters/shards và xử lý HA replica labels.
- Long-term backend có tenant partition, compaction, downsampling hoặc dữ liệu đến trễ do remote write.

Nếu Query inspector cho thấy datasource khác, **không được** kết luận Grafana visualization sai trước khi xác minh **backend dataset**.

### 11.2. HA replicas và double count

Hai Prometheus replicas cùng scrape một logical target có thể tạo hai chuỗi khác `replica`:

~~~text
http_requests_total{job="checkout",replica="a"} 1000
http_requests_total{job="checkout",replica="b"} 1000
~~~

Query trên một HA-aware global tier có thể **dedup** dữ liệu, nhưng local query gộp cả hai với `sum` có thể đếm đôi. `sum without(replica)` **vẫn cộng các giá trị**; nó không tự dedup. Không coi chênh lệch x2 là lỗi Grafana chỉ vì cả hai panel dùng cùng tên metric.

### 11.3. Downsampling, compaction và range rất dài

Một số long-term backends (không phải cơ chế bắt buộc của Prometheus local) hỗ trợ dữ liệu downsampled hoặc tự chọn resolution dựa trên range/step. Khi hỏi Last 90 days:

- Mức resolution có thể khác Last 1h.
- Điểm cực trị ngắn có thể bị làm mượt trong đường downsampled.
- Query trên backend A với raw blocks khác backend B với pre-aggregated/downsampled blocks.
- Storage tier có retention khác nhau cho raw samples và aggregates.

Muốn kết luận, kiểm tra product-specific flags/Query Inspector, resolution params và data retention policy. Không mặc định mọi Prometheus-compatible backend đều có downsampling hoặc cùng semantics.

### 11.4. Cache và refresh interval

Grafana và các query proxies/backends có thể cache những kết quả range query giống nhau. Nếu một người đang xem dashboard Auto refresh 5m, còn người khác instant query Prometheus trực tiếp, hai quan sát có thể lệch theo **thời điểm làm mới** hoặc cache behavior.

Để kiểm chứng:

1. Ghi dashboard Last refresh time và time range.
2. Kiểm tra query request/response, cache headers/flags nếu có.
3. Dùng một absolute time range đã đóng băng để so.
4. Refresh panel một lần theo quy trình nhưng không phá cache production toàn hệ thống.
5. Nếu query historic data vẫn khác, điều tra source/remote ingestion/compaction/retention.

Đừng mặc nhiên nói “Grafana cache 30 giây” nếu không có bằng chứng cấu hình hoặc HTTP response.

### 11.5. Remote write có thể đến muộn, không phải đổi thời gian PromQL

Prometheus local có sample tại 10:00:05, nhưng remote backend chỉ ingest sau vài giây/phút do queue/backpressure. Khi query cùng time range:

~~~text
Local Prometheus:  có sample mới
Remote backend:    có thể tạm thiếu sample mới
~~~

Đây là khác biệt **data availability**, không phải bước đánh giá. Kiểm tra remote write health/lag, receiver tenant/permissions, duplicate/out-of-order samples và query scope. Đừng tăng `$__rate_interval` vô hạn để che thiếu ingest.

### 11.6. Recording rules không tạo lại lịch sử ngay sau khi deploy

Một panel raw query:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

có thể có dữ liệu từ hôm qua, nhưng panel query:

~~~promql
job:http_requests:rate5m
~~~

chỉ mới có series từ khi recording rule được tạo/chạy. Rule được đánh giá trên lịch riêng và ghi output tại evaluation times, **không tự backfill trước đó**. Nếu chọn Last 24h, một panel có gap hoặc Mean khác dù thời điểm hiện tại hai biểu thức gần giống. Kiểm tra `/api/v1/rules` và source samples.

### 11.7. Tenant, permissions và query gateway

Một datasource được cấp token tenant A có thể không thấy series tenant B; một token khác thấy hợp cả hai. Không tự sửa Grafana permission hoặc tenant header để “lấy số cho khớp” nếu đó là biên giới bảo mật có chủ đích. Khi chẩn đoán:

- Chỉ so trong **cùng data authorization scope** được cấp phép.
- Dùng synthetic metrics nếu cần cross-tenant negative tests.
- Không đưa credentials thật vào câu lệnh/ticket.
- Nếu kết quả khác do policy, ghi là **khác query scope**, không gán là query engine bug.

### 11.8. Một thay đổi deploy tạo hai ý nghĩa metric khác nhau

Giả sử trước deploy metric `http_requests_total` đếm cả health checks, sau deploy loại chúng. Panel Historical 24h còn dữ liệu theo hợp đồng cũ, instant now theo hợp đồng mới. Ngay cả khi `start/end/step` được cố định, số liệu mô tả **hai population khác nhau**. Cần đọc metric contract, deployment timestamps, relabeling và release notes; không mặc nhiên gắn tất cả sai khác cho Grafana.

## 12. Cây quyết định: từ panel lệch số đến nguyên nhân đã chứng minh

### 12.1. Đi từ data source tới data frame rồi đến hình vẽ

~~~mermaid
flowchart TD
    A["Dashboard khác API result"] --> B{"Cùng backend/tenant và PromQL expanded?"}
    B -->|"Không"| SRC["Sửa so sánh source/query scope trước"]
    B -->|"Có"| C{"Cùng instant/range, timestamps, step, window?"}
    C -->|"Không"| TIME["Khóa time + macros + step; replay"]
    C -->|"Có"| D{"Raw API response JSON giống nhau?"}
    D -->|"Không"| BACK["Backend/cache/HA/remote/downsampling/warnings"]
    D -->|"Có"| E{"Grafana Inspect data trước/sau transforms giống?"}
    E -->|"Không"| TR["Reduce/Join/Group/calculation order"]
    E -->|"Có"| VIS["Units/precision/axis/stack/null/view options"]
    SRC --> DONE["Evidence + fix + regression"]
    TIME --> DONE
    BACK --> DONE
    TR --> DONE
    VIS --> DONE
~~~

**Lưu ý:** nếu chỉ nhìn hai screenshots, bạn chưa biết mình đang ở nhánh nào. Bằng chứng quan trọng nhất là **request parameters và raw data** tại ranh giới query.

### 12.2. Bộ bốn câu hỏi xử lý trong 5 phút đầu

1. Grafana thực sự gửi **PromQL gì** sau macro/variables? Có đúng datasource/tenant không?
2. Grafana gửi **instant hay range query**, với `time` hoặc `start/end/step` nào?
3. Response values/timestamps từ API **có giống** bảng Inspect Data chưa qua Transform không?
4. Nếu giống, panel đã **Reduce, Join, Stack, Convert unit, Fill null hay Round** thế nào?

Nếu trả lời đủ bốn câu này, thường đã xác định lớp chịu trách nhiệm mà không cần restart Prometheus.

### 12.3. Bảng chẩn đoán nhanh theo triệu chứng

| Triệu chứng | Khả năng đầu tiên | Phép kiểm phân biệt |
| --- | --- | --- |
| Chỉ lệch khi zoom in/out | `$__interval`/`$__rate_interval` thay đổi, step khác | Inspect expanded PromQL và step mỗi range |
| Chỉ lệch cuối biểu đồ | End time/alignment/last point/staleness | Fix UTC evaluation timestamp, compare last sample |
| Grafana Stat khác Time series | Reduce Last/Mean/Max/Total | Inspect Data + Stat calculation |
| RPS khác đúng x60 | requests/s vs requests/min hoặc rate vs increase | Unit + query function/window |
| Ratio khác x100 | Unit Percent(0–1)/(0–100) hoặc nhân 100 hai lần | Raw ratio và unit |
| p95 global khác mean p95 | Percentile aggregation sai | Sum buckets before histogram_quantile |
| Chỉ khác khi panel nhỏ | Max data points / step | Giữ cùng step/API rồi đối chiếu |
| Spike “biến mất” ở Last 7d | Coarse step/downsample | Dùng raw range nhỏ, fixed step hoặc max_over_time |
| Stat còn giá trị dù exporter DOWN | Last not null và historical range | `up`/sample age/last field |
| Panel báo 0 lúc scrape thiếu | Null-as-zero/value mappings | Inspect raw null/missing data |
| Grafana “No data” nhưng Prometheus có | Sai datasource/tenant/time range/step/query | Inspect request fields |
| Dashboard 2× Prometheus local | HA replicas hoặc stacking | Labels `replica` và backend dedup |
| Local hôm nay có, remote mới nhất thiếu | Remote write lag/retention | So last sample timestamp by backend |
| Query “Now” hôm nay khác history | New scrape/record rule/metric contract | Freeze time, compare source labels |
| Hai tables join thành rỗng | Timestamp/label join keys không đồng nhất | Inspect frames pre/post join |
| Lines trông khác nhưng tooltip raw giống | Axis, stacking, min/max, interpolation | Turn off render options on duplicate panel |
| Counter rate rỗng ở zoom sâu | Window quá ngắn, chưa đủ samples | `count_over_time` và scrape interval |
| Chỉ mất khi filter dashboard variable | Matcher/label value khác | Expanded query + bare selector có scope an toàn |
| Stat Mean sai so với SLI toàn khoảng | Mean unweighted ratios | Numerator/denominator total contract |
| Hiện latency 325 thay vì 0.325 | Millisecond/second units | Raw value + unit config |

### 12.4. Những cách chữa “nhanh” thường làm chẩn đoán tệ hơn

- **Tăng retention** khi panel chỉ bị wrong timezone → không liên quan.
- **Giảm scrape interval** khi chỉ khác Stat Mean/Last → tốn tài nguyên, không sửa calculation.
- **Bật connect nulls** khi series stale → che telemetry outage.
- **Thêm `or vector(0)`** để lấp mọi No data → biến mất đo thành 0 giả.
- **Mở data source/tenant rộng hơn** để các panels có cùng số → có thể phá phân quyền.
- **Xóa cache/TSDB blocks** trước khi replay query → mất evidence và có thể mất dữ liệu.
- **Tăng Max data points vô hạn** trên production cardinality cao → query nặng, OOM/timeouts.
- **Nhân 100** trong PromQL khi panel đã dùng Percent(0–1) → double conversion.
- **Cộng HA replicas** để “trùng chiều cao stacked area” → double count.
- **So p95 trung bình** thay bucket aggregation → thay đổi ý nghĩa SLI.

Luôn kiểm thử trên panel copy/sandbox và giữ baseline query/response làm mốc.

## 13. Quy trình đối chiếu API chính xác bằng `curl`

### 13.1. Chọn một timestamp cố định

Giả sử cần so tại thời điểm:

~~~text
Evaluation timestamp = 2026-12-06T03:30:00Z
Query = sum(rate(demo_http_requests_total[1m]))
~~~

HTTP request:

~~~bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=sum(rate(demo_http_requests_total[1m]))' \
  --data-urlencode 'time=2026-12-06T03:30:00Z'
~~~

Ở thời điểm hiện tại tương lai/khác timezone, giá trị có thể rỗng nếu lab không chạy tại timestamp đó. Đây là **mốc minh họa cấu trúc request**, không phải giá trị magic phải có data. Chọn thời điểm nằm trong đoạn samples thực của lab.

### 13.2. Cố định cả range và step

~~~bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/query_range' \
  --data-urlencode 'query=sum(rate(demo_http_requests_total[1m]))' \
  --data-urlencode 'start=2026-12-06T03:20:00Z' \
  --data-urlencode 'end=2026-12-06T03:30:00Z' \
  --data-urlencode 'step=30s'
~~~

Để replay một incident thật, dùng **thời gian** và **step** chính xác từ Query inspector thay vì copy timestamp ví dụ. API có giới hạn maximum samples/query time tùy server config; không chạy range nhiều ngày với step vài milliseconds trên production.

### 13.3. Kiểm tra trực tiếp timestamp/values

Response minh họa:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {},
        "values": [
          [1796527200, "20"],
          [1796527230, "21"]
        ]
      }
    ]
  }
}
~~~

Các timestamps và values chỉ minh họa format, không phải output xác nhận của lab. Cần so từng cặp `[Unix_timestamp, sample_value]` với Grafana Inspect Data, không so bằng vị trí điểm sau khi biến đổi. Query response có thể chứa `warnings`/`infos` ngoài `data` và HTTP errors; phải đọc chúng khi có mixed histogram/series annotations hoặc partial backend responses.

### 13.4. Đọc lại Query inspector từ Grafana

Trên panel:

1. Mở Query inspector/Inspect Query và copy **query đã được expand** (không lộ credentials).
2. Ghi `start/end/step` hoặc `time`.
3. Ghi datasource UID, query mode và time range override.
4. Dùng `curl` tới **chính backend** theo quyền để replay params.
5. So raw JSON với Inspect Data **trước transformations**.
6. Bật từng transformation một để xem sai khác bắt đầu từ bước nào.
7. So Field calculation/unit/render settings sau cùng.

Nếu Grafana dùng query proxy có riêng auth/tenant/caching, raw `curl` gọi thẳng Prometheus có thể **không tương đương**. Khi không được phép replay cùng token/tenant, ghi hạn chế và nhờ owner của datasource thực hiện kiểm chứng, không tự tìm cách bypass policy.

### 13.5. Kiểm tra value 0 và vector rỗng

~~~promql
demo_queue_depth{service="alpha"}

count_over_time(demo_queue_depth{service="alpha"}[5m])

time() - timestamp(demo_queue_depth{service="alpha"})
~~~

Với sample value 0, first selector trả một vector element có **giá trị 0**; với metric không tồn tại, nó trả **empty vector**, và `count_over_time` cũng rỗng nếu không có samples. Không tự biến empty thành zero để làm dashboard “đẹp”.

## 14. Lab Docker Compose: Prometheus và Grafana nhìn cùng dữ liệu nhưng hiển thị khác

### 14.1. Mục tiêu và giới hạn

Lab dựng:

~~~mermaid
flowchart LR
    E["Synthetic exporter<br/>Counters + spike Gauge"] -->|"scrape 5s"| P["Prometheus TSDB"]
    P -->|"instant / query_range"| C["curl API client"]
    P -->|"datasource proxy"| G["Grafana"]
    G --> X["Time series / Stat / Transform / Unit"]
~~~

Người học có thể thay `step`, time range, biểu thức `rate()`, Stat calculation và stacking trên **chính cùng dataset**. Một synthetic exporter cung cấp:

- Counter `demo_http_requests_total{service="alpha",code="200"}` tăng xấp xỉ 20/s.
- Counter `demo_http_requests_total{service="alpha",code="500"}` tăng xấp xỉ 1/s.
- Counter `demo_http_requests_total{service="beta",code="200"}` tăng xấp xỉ 2/s.
- Counter `demo_http_requests_total{service="beta",code="500"}` tăng xấp xỉ 1/s.
- Gauge `demo_queue_depth{service="alpha"}` thay đổi theo pha: 0 hoặc 120 trong những khoảng ngắn.
- Gauge `demo_queue_depth{service="beta"}` ổn định ở 10.

Tất cả là dữ liệu **giả lập**. Counter tăng theo đồng hồ monotonic và làm tròn số nguyên, không có traffic thật; rate ở những cửa sổ ngắn có thể dao động nhẹ quanh tốc độ lý thuyết. Exporter restart sẽ reset Counters, được `rate` xử lý theo semantics Counter. Nhịp scrape 5 giây giúp lab dễ quan sát nhưng **không khuyến nghị làm mặc định cho production**.

**Cảnh báo:** không chạy lab trên máy production, không kết nối Grafana vào datasource thật và không dùng `latest` không pin cho production. Các ports bind `127.0.0.1`; Grafana dùng credential **chỉ cho sandbox**.

### 14.2. Cấu trúc tệp

~~~text
grafana-query-diff-lab/
  compose.yaml
  exporter.py
  prometheus.yml
  grafana/
    datasources.yml
~~~

Không cần chỉnh API production, không cần tạo business events và không cần script bên ngoài. Học viên lưu nội dung dưới đây vào thư mục lab mới của họ. **Các code blocks chỉ là tài liệu**, worker không thực thi các lệnh và không tạo tệp lab khác ngoài Markdown được giao.

### 14.3. File `exporter.py` — tạo Counters và Gauge spike theo đồng hồ

~~~python
import math
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

START = time.monotonic()
PORT = int(os.environ.get("PORT", "8080"))


def exposition():
    elapsed = max(0.0, time.monotonic() - START)
    # Counter đơn điệu trong một process.
    # beta 500 được đặt bằng 1 event/s để minh họa
    # sự khác nhau của weighted vs unweighted ratios.
    counters = [
        ("alpha", "200", 20.0),
        ("alpha", "500", 1.0),
        ("beta", "200", 2.0),
        ("beta", "500", 1.0),
    ]

    lines = [
        "# HELP demo_http_requests_total Synthetic HTTP requests.",
        "# TYPE demo_http_requests_total counter",
    ]
    for service, code, rate in counters:
        value = math.floor(elapsed * rate)
        lines.append(
            f'demo_http_requests_total{{service="{service}",code="{code}"}} '
            f"{value}"
        )

    # Pha 120 giây; alpha chỉ tăng 120 trong một cửa sổ 20 giây.
    phase = (math.floor(elapsed / 20.0) % 6)
    alpha_depth = 120 if phase == 3 else 0
    lines.extend(
        [
            "# HELP demo_queue_depth Synthetic queue depth.",
            "# TYPE demo_queue_depth gauge",
            f'demo_queue_depth{{service="alpha"}} {alpha_depth}',
            'demo_queue_depth{service="beta"} 10',
            "# HELP demo_exporter_uptime_seconds Synthetic uptime.",
            "# TYPE demo_exporter_uptime_seconds gauge",
            f"demo_exporter_uptime_seconds {elapsed:.3f}",
        ]
    )
    return "\n".join(lines) + "\n"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        route = urlsplit(self.path).path
        if route == "/metrics":
            body = exposition().encode("utf-8")
            self.send_response(200)
            self.send_header(
                "Content-Type", "text/plain; version=0.0.4; charset=utf-8"
            )
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if route == "/healthz":
            body = b"ok\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self.send_error(404)


if __name__ == "__main__":
    print(f"Exporter started port={PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
~~~

**Lưu ý ngữ nghĩa:** code sử dụng `elapsed` để mô phỏng Counter tăng không âm, nên nếu exporter restart thì counter reset — đó là dữ liệu synthetic cố ý. `demo_queue_depth` không phải Counter; không dùng `rate()` trên Gauge này để tính request rates. Nếu container quá tải hoặc scrape bị trễ, các điểm Gauge spike có thể bị thiếu; kiểm tra `up` trước khi kết luận do query `step`.

### 14.4. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 5s
  scrape_timeout: 3s
  evaluation_interval: 5s

scrape_configs:
  - job_name: synthetic-app
    static_configs:
      - targets: ["exporter:8080"]
        labels:
          environment: lab
~~~

Không có remote write, recording rules hay metric relabeling; Prometheus giữ tất cả sample names của lab để so sánh một datasource duy nhất. `job` và `instance` được thêm vào series khi scrape; labels `service/code` đến từ exporter.

### 14.5. File `grafana/datasources.yml`

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus-Lab
    uid: prometheus-lab
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
    jsonData:
      timeInterval: 5s
~~~

`url` được truy cập bởi **Grafana container backend** qua Docker Compose network, không phải trình duyệt laptop. `timeInterval: 5s` mô tả scrape interval dự kiến cho Grafana Prometheus datasource và những macro/range calculations liên quan; không thay scrape thật ở `prometheus.yml`.

### 14.6. File `compose.yaml`

~~~yaml
services:
  exporter:
    image: python:3.12-alpine
    command: ["python", "/app/exporter.py"]
    environment:
      PORT: "8080"
    volumes:
      - ./exporter.py:/app/exporter.py:ro
    networks: [lab-net]
    ports:
      - "127.0.0.1:18080:8080"

  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    networks: [lab-net]
    ports:
      - "127.0.0.1:19090:9090"
    depends_on:
      - exporter

  grafana:
    image: grafana/grafana:latest
    environment:
      GF_SECURITY_ADMIN_USER: labadmin
      GF_SECURITY_ADMIN_PASSWORD: lab-only-change-me
      GF_USERS_ALLOW_SIGN_UP: "false"
      GF_AUTH_ANONYMOUS_ENABLED: "false"
    volumes:
      - ./grafana/datasources.yml:/etc/grafana/provisioning/datasources/datasources.yml:ro
      - grafana-data:/var/lib/grafana
    networks: [lab-net]
    ports:
      - "127.0.0.1:13000:3000"
    depends_on:
      - prometheus

networks:
  lab-net: {}

volumes:
  prometheus-data: {}
  grafana-data: {}
~~~

**Mật khẩu trên chỉ dùng trong máy lab bind loopback.** Không tái sử dụng, không commit tệp chứa mật khẩu production. Trong môi trường thật: pin image tags/digests, cấp secret an toàn, TLS/SSO/RBAC và network policy; `depends_on` chỉ đảm bảo thứ tự khởi động, không đảm bảo services Ready.

### 14.7. Kiểm tra cấu hình và khởi động

~~~bash
# Trong thư mục grafana-query-diff-lab.
docker compose config

docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
docker compose logs --tail=40 prometheus
docker compose logs --tail=40 grafana
~~~

Các đường truy cập:

| Ứng dụng | Địa chỉ host |
| --- | --- |
| Exporter raw `/metrics` | `http://127.0.0.1:18080/metrics` |
| Prometheus UI/API | `http://127.0.0.1:19090` |
| Grafana UI | `http://127.0.0.1:13000` |

Grafana đăng nhập `labadmin` / `lab-only-change-me` trên máy thử. Tên datasource được provision là **Prometheus-Lab**. Các UI menu có thể khác theo Grafana version.

### 14.8. Xác minh dữ liệu có thật trước khi so dashboard

~~~bash
curl --fail --silent --show-error \
  'http://127.0.0.1:18080/metrics'

curl --fail --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="synthetic-app"}'
~~~

Kỳ vọng `up=1` sau một scrape và exporter response có sáu synthetic series (bốn Counter children, hai queue gauges) cùng `demo_exporter_uptime_seconds`. Nếu `up=0`, xem targets/logs/network trước; việc so Grafana chưa có ý nghĩa.

### 14.9. Chọn thời lượng quan sát tối thiểu

Exporter có chu kỳ Gauge khoảng **120 giây** và spike 20 giây. Để quan sát nhiều pha, chạy lab đủ lâu để có ít nhất **hai hoặc ba chu kỳ** rồi chọn một absolute range đã xảy ra. Trong thời gian đầu mới start, `rate()[1m]` cũng cần đủ samples; không xem vector rỗng trong vài giây khởi động là lỗi.

Nếu đang dùng Windows PowerShell, các lệnh `curl` trong tài liệu được viết cho Bash/curl command-line; nên chạy từ shell hỗ trợ curl đúng semantics hoặc chuyển sang `curl.exe`/Invoke-WebRequest với tham số tương ứng. Không nhầm PowerShell alias `curl` trên một số phiên bản với Unix curl.

### 14.10. Phép thử A — Instant query RPS

Trên Prometheus hoặc Grafana Explore ở chế độ Instant:

~~~promql
sum by (service) (
  rate(demo_http_requests_total[1m])
)
~~~

Khi lab ổn định, giá trị gần:

~~~text
alpha ≈ 21 requests/s (20 success + 1 error)
beta  ≈  3 requests/s (2 success + 1 error)
Tổng  ≈ 24 requests/s
~~~

Vì Counter làm tròn số nguyên và scrape interval/jitter, kết quả ở cửa sổ ngắn **không nhất thiết chính xác tuyệt đối**. Có thể tăng `[2m]` để làm ổn tốc độ nhưng phải hiểu cửa sổ dài làm mượt thay đổi.

Truy vấn tổng:

~~~promql
sum(rate(demo_http_requests_total[1m]))
~~~

Kỳ vọng gần 24/s. Nếu panel có vẻ hiển thị 24 *một đơn vị khác*, xem unit. Nếu hai series alpha/beta được stacked, đỉnh top của beta có thể gần 24, dù raw beta vẫn chỉ gần 3.

### 14.11. Phép thử B — Grafana Time series so với Stat

Tạo một dashboard mới trong **Grafana lab**, với datasource Prometheus-Lab:

1. Panel Time series, query `sum by (service) (rate(demo_http_requests_total[1m]))`, Query type **Range**, range Last 10m.
2. Panel Stat, dùng **cùng query** và Query type **Range**, Calculation **Last not null**.
3. Trên bản sao panel Stat, đổi Calculation thành **Mean**, **Max**, rồi **Total** và ghi số.
4. Mở Inspect Data/Query và đối chiếu panel points, calculation, timestamps.
5. Chuyển một panel Stat sang Query type **Instant** để so với Prometheus instant ở **cùng evaluation time** hoặc sát thời gian hiện tại, ghi sự khác nhau về thời điểm.

**Kỳ vọng:** Last/Mean/Max có thể gần nhau trên Counter rate ổn định, nhưng không nhất thiết bằng nhau; Total có thể lớn hơn vì cộng các points requests/s và phụ thuộc số điểm/step, **không phải total HTTP requests**.

### 14.12. Phép thử C — Spike Gauge và step

Trên Prometheus query:

~~~promql
demo_queue_depth{service="alpha"}

max_over_time(demo_queue_depth{service="alpha"}[2m])
~~~

Trong một cửa sổ hai phút đã đi qua đầy đủ chu kỳ spike, giá trị max gần **120**; instant gauge ở nhiều thời điểm có thể **0**.

Trên Grafana Time series:

- Dùng `demo_queue_depth{service="alpha"}`, khoảng Last 10m.
- So Query options Max data points nhỏ và lớn; ghi step được gửi.
- Dùng cùng exact start/end nhưng query_range step `5s` và `120s` ở API.
- Lưu vị trí các điểm spike mà mỗi request thực sự trả về.

**Kỳ vọng:** step 120s **có thể** chỉ bắt một pha 0 hoặc chỉ pha 120 tùy alignment với chu kỳ, nên **không đảm bảo mỗi lần thử đều bỏ lỡ spike**. Để khẳng định lỗi visualization, phải chỉ ra raw series có spike ở range nhưng bộ evaluation timestamps coarse không bắt được nó. Query `max_over_time` trên 2 phút giúp quan sát maximum của raw samples tại từng evaluation.

### 14.13. Phép thử D — Các phép tính không tương đương

Tạo hai panels:

~~~promql
# Panel A: tỷ lệ lỗi toàn bộ traffic.
sum(rate(demo_http_requests_total{code="500"}[2m]))
/
sum(rate(demo_http_requests_total[2m]))
~~~

~~~promql
# Panel B: tỷ lệ lỗi mỗi service.
sum by (service) (
  rate(demo_http_requests_total{code="500"}[2m])
)
/
sum by (service) (
  rate(demo_http_requests_total[2m])
)
~~~

Trong trạng thái ổn định:

~~~text
Alpha: 1/21 ≈ 4.76%
Beta:  1/3  ≈ 33.33%
Global: 2/24 ≈ 8.33%
Mean(alpha_ratio, beta_ratio) ≈ 19.05%  (không đúng global)
~~~

Nếu panel Grafana lấy Mean của hai series ratios rồi báo 19.05% cho “Total error rate”, đó là lỗi **phép tổng hợp ở panel**, không phải sai của Prometheus. Dùng numerator/denominator tổng tại cùng window/source.

### 14.14. Phép thử E — Unit Percent(0–1) và Percent(0–100)

Với global ratio `~0.0833`:

1. Giữ PromQL trả `0.0833` và panel unit **Percent (0.0–1.0)** → hiển thị khoảng **8.33%**.
2. Chuyển unit **Percent (0–100)** mà không sửa query → hiển thị khoảng **0.0833%**.
3. Giữ Percent (0–100) nhưng sửa query nhân `*100` → hiển thị khoảng **8.33%**.
4. Không nhân 100 **đồng thời** chọn Percent (0.0–1.0) nếu muốn tránh hiển thị **833%**.

Chỉ thay field unit không làm thay raw PromQL response. Lưu evidence trước/sau và thống nhất ratio contract cho dashboard/alerts.

### 14.15. Phép thử F — Macro `$__interval` và `$__rate_interval`

Trong Grafana tạo hai query panels:

~~~promql
# Dễ thay đổi toán học khi zoom/đổi width.
sum(rate(demo_http_requests_total[$__interval]))
~~~

~~~promql
# Ưu tiên cho Counter rates ở panel động.
sum(rate(demo_http_requests_total[$__rate_interval]))
~~~

Thử:

1. Last 15m rồi Last 2h (sau khi dữ liệu đã tích lũy đủ cho khoảng thứ hai thì mới so).
2. Panel width hẹp và rộng.
3. Max data points nhỏ/lớn.
4. Inspect Query để đọc `step` và **PromQL được expand**.
5. Với cùng expanded query, replay bằng Prometheus API.

Trên các panel dùng `$__interval` làm range, khi khoảng expand quá ngắn so với scrape 5s, `rate` có thể rỗng. `$__rate_interval` giúp đặt range phù hợp hơn. Nhưng nếu các panel dùng **cửa sổ khác nhau**, raw values vẫn có thể khác vì averaging window khác; đó là toán học, không phải một bản Grafana tự tính đúng hơn.

### 14.16. Phép thử G — Stacking và hai series

Giữ query:

~~~promql
sum by (service) (
  rate(demo_http_requests_total[1m])
)
~~~

Tạo hai Time series panels:

- Panel thứ nhất: **Stacking Off**. Alpha ~21, beta ~3.
- Panel thứ hai: **Stacking Normal**. Đường/diện tích top có thể đạt ~24 ở cùng thời điểm.

So Inspect Data:

~~~text
Series alpha: ~21
Series beta:  ~3
~~~

Giá trị raw hai series không bị đổi thành 21 và 24. **24 là vị trí của stack sau cộng trực quan**, không phải giá trị metric beta. Nếu muốn một series tổng 24/s có ý nghĩa trong query, dùng `sum(rate(demo_http_requests_total[1m]))`.

### 14.17. Phép thử H — Cố định `start/end/step` bằng API

Chọn một khoảng lab đã có samples. Trên Bash hoặc shell tương đương:

~~~bash
# Chọn end "now" một lần, rồi giữ nguyên trong mọi request.
END="$(date -u +%s)"
START="$((END - 600))"

# Range query lấy mỗi 5s.
curl --fail --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/query_range' \
  --data-urlencode 'query=demo_queue_depth{service="alpha"}' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=5s'

# Cùng khoảng nhưng chỉ đánh giá mỗi 120s.
curl --fail --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/query_range' \
  --data-urlencode 'query=demo_queue_depth{service="alpha"}' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=120s'
~~~

Trong response JSON, so `values[]`:

- Cùng `start/end`, nhưng **số evaluation timestamps** khác.
- Bộ step 5s thường thấy nhiều điểm trong pha spike 20s nếu scrape 5s đang hoạt động.
- Bộ step 120s có thể bỏ lỡ spike hoặc alias vào đúng pha spike tùy căn chỉnh.
- Cả hai query không sửa một byte của TSDB.

Nếu dùng Windows PowerShell, lấy epoch một lần rồi gọi curl.exe trực tiếp:

~~~powershell
$end = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
$start = $end - 600
curl.exe -G "http://127.0.0.1:19090/api/v1/query_range" --data-urlencode 'query=demo_queue_depth{service="alpha"}' --data-urlencode "start=$start" --data-urlencode "end=$end" --data-urlencode 'step=120s'
~~~

PowerShell 5.1 có thể dùng `curl` làm alias của Invoke-WebRequest; dùng `curl.exe` khi cần chính xác các flags Unix curl. Không ghép cú pháp của hai shells trong cùng câu lệnh.

### 14.18. Phép thử I — Instant tại chính evaluation time của một point

Chọn timestamp một point từ range query result, ví dụ `T_POINT` trong `values[]`. So:

~~~bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=demo_queue_depth{service="alpha"}' \
  --data-urlencode "time=$END"
~~~

Lưu ý lệnh trên dùng `END` đã chọn trước, không tự động bằng timestamp điểm cuối của range response nếu `END` không nằm trên evaluation grid. **Để so tuyệt đối**, thay `time=$END` bằng đúng timestamp từ `values[]` của điểm cần kiểm. Với cùng backend, expression và timestamp, PromQL instant evaluation sẽ có semantics tương đương evaluation range tại điểm ấy (trừ thay đổi dữ liệu đang ingest/compaction, query flags hoặc backend features). Chênh lệch lúc này cần điều tra nguồn/caching/partial responses thay vì đổ ngay cho panel.

### 14.19. Phép thử J — Stat(Max) trên points thưa so với `max_over_time`

Tạo hai ô Stat:

- **Stat A:** Query type Range, query `demo_queue_depth{service="alpha"}`, Calculation **Max**; xem step thực tế.
- **Stat B:** Query type Instant, query `max_over_time(demo_queue_depth{service="alpha"}[10m])`, Calculation Last; chốt một evaluation time sau khi lab đã chạy đủ 10 phút nếu muốn toàn range có dữ liệu.

Khi step của A thưa, Max(A) **có thể nhỏ hơn** Max(B) vì chỉ xét các evaluation points. Nếu step của A trùng pha spike, chúng có thể bằng nhau. `max_over_time` đọc samples trong cửa sổ ở time evaluation, nên có thể bảo toàn các đỉnh đã scrape trong cửa sổ ngay cả khi API step lớn.

Không suy Max(B) là “đỉnh thực 100%” nếu spike ngắn hơn scrape interval đến mức **không sample nào được scrape tại đỉnh**. Mỗi hệ thống có giới hạn độ phân giải quan sát riêng.

### 14.20. Phép thử K — Join timestamp, transformations và data frames

Trong Grafana lab:

1. Tạo query A: `demo_queue_depth{service="alpha"}` ở chế độ Range.
2. Tạo query B: `demo_queue_depth{service="beta"}` ở chế độ Range, nhưng đặt query options/interval khác nhau nếu plugin/version hỗ trợ.
3. Ghi Inspect Data trước transforms (chỉ dữ liệu synthetic).
4. Thêm transformation Labels to fields hoặc Join by field/Time (tùy UI/version).
5. So số rows/timestamps và fields trước/sau.
6. Thêm Reduce/Group by, quan sát khi phép tính trên một frame vs nhiều frames khác nhau.

Không đảm bảo hai queries **tự nhiên** khác timestamp: Grafana Prometheus datasource có thể cùng căn chỉnh time range/step, nên bước thử cần kiểm tra thực tế. Nếu muốn bảo đảm thấy mismatch, dùng một **panel copy hoặc transformation test dataset** với timestamp offset trong sandbox. Mục tiêu là hiểu cơ chế join và kiểm tra bằng chứng, không ép tạo lỗi giả.

### 14.21. Phiếu kết quả lab

| Thử nghiệm | Dấu hiệu cần ghi | Kết luận đúng |
| --- | --- | --- |
| A — Instant RPS | Alpha ~21, beta ~3, sum ~24 | Tốc độ/s, không phải Counter total |
| B — Time series vs Stat | Last/Mean/Max/Total reducer | Cùng response có thể ra các con số khác |
| C — Gauge spike | Points với step 5s vs 120s | Query resolution quyết định points được trả |
| D — Error ratio | Alpha ~4,76%, beta ~33,33%, global ~8,33% | Ratio tổng không phải Mean các ratios |
| E — Display unit | 0,0833 raw và 8,33% hiển thị | Unit formatting/conversion |
| F — Macro | Expanded `rate` windows khác theo zoom | Query text khác về toán học |
| G — Stacking | Raw beta ~3, stacked top ~24 | Chiều cao stacked không phải raw beta |
| H — API query_range | Cùng start/end, khác step | TSDB không mất raw samples do step |
| I — Instant vs range point | Same eval timestamp → same raw query semantics | So đúng thời điểm mới có ý nghĩa |
| J — Max points vs max raw samples | A có thể thấp hơn B | Panel reducer không bảo đảm peak mẫu gốc |
| K — Join | Rows/fields sau join | Transformation có thể đổi tập dữ liệu |

### 14.22. Dọn lab

~~~bash
docker compose down
~~~

Mặc định lệnh giữ named volumes. Nếu chạy lại với cùng volumes, Prometheus/Grafana có thể còn historical series, dashboard config và Grafana user state; synthetic exporter clock bắt đầu mới khi container khởi tạo. Không dùng lệnh xóa volumes bừa bãi và **không đụng local TSDB production** để làm sạch một thí nghiệm. Khi muốn một lab hoàn toàn mới, tạo project disposable riêng theo quy trình có quyền.

### 14.23. Những điều lab không chứng minh

- Không đo độ chính xác latency/CPU/Grafana performance của production.
- Không kiểm chứng remote storage/downsampling hoặc HA dedup vì chỉ có một Prometheus.
- Không kiểm chứng dashboards của doanh nghiệp có đúng datasource hoặc data permissions.
- Không chạy tự động trong quy trình viết bài này; ví dụ cần được người học thực thi/quan sát trên sandbox.
- Không khẳng định mọi version Grafana hiển thị và tính reducer giống hệt; kiểm tra Query inspector/Inspect Data của version sử dụng.

**Kết luận lab:** Với cùng một TSDB không đổi, thay `step` có thể thay các điểm được đánh giá, thay `$__rate_interval` có thể thay cửa sổ tính rate, thay Calculation có thể đổi con số Stat, và đổi Unit/Stacking có thể đổi số/đường nhìn thấy. Chỉ có đối chiếu **expanded query + exact time params + raw response + phép biến đổi** mới xác nhận nguyên nhân.

## 15. Mười hai tình huống lỗi thực tế và cách chứng minh

### 15.1. Case A — Grafana Stat khác Prometheus instant nhưng API hoàn toàn bình thường

**Quan sát:** Prometheus instant tại 09:00 trả 120 requests/s. Stat hiển thị 108 requests/s.

**Bằng chứng:** Query inspector Stat cho thấy Range trong 1 giờ; Calculation Mean. Data frame có nhiều points 90–120 requests/s. Mean có thể bằng 108, không phải instant last value.

**Sửa:** Nếu yêu cầu “RPS hiện tại”, dùng query Instant hoặc Range với Last tại mốc được kiểm soát và freshness; nếu yêu cầu “RPS trung bình trong 1 giờ”, dùng biểu thức/SLI contract có ý nghĩa **trung bình đúng** thay vì vô tình lấy Mean của evaluation points thưa.

### 15.2. Case B — Phóng to biểu đồ thì đường Counter rate biến mất

**Quan sát:** Last 24h panel có RPS, Last 1m “No data”.

**Bằng chứng:** Prometheus scrape mỗi 30s; expanded `rate(counter[$__interval])` thành `[10s]` và không có hai samples. Khi Last 24h, window macro dài hơn.

**Sửa:** Dùng `$__rate_interval` hoặc một window phù hợp `scrape_interval` và detection SLO; xác minh resulting expression trong Query inspector. Không điền 0 để che insufficient samples.

### 15.3. Case C — Trong cùng một dashboard, panel hẹp báo đỉnh thấp hơn

**Quan sát:** Panel lớn thấy queue depth 200, panel nhỏ chỉ 50.

**Bằng chứng:** Cùng raw gauge nhưng query_range `step` khác do Max data points/panel width. Dữ liệu có spike ngắn giữa hai evaluation points coarse.

**Sửa:** Tăng resolution hợp lý hoặc tính `max_over_time(gauge[range])` để biểu diễn đúng peak trong contract. Cẩn thận performance và cardinality khi step quá nhỏ.

### 15.4. Case D — Trục thời gian lệch bảy giờ

**Quan sát:** Grafana ghi 10:00 ở Asia/Ho_Chi_Minh, Prometheus API log ghi 03:00Z.

**Bằng chứng:** Hai giá trị là cùng UTC instant (UTC+7). Raw Unix timestamps khớp.

**Sửa:** Chuẩn hóa incident evidence bằng UTC/epoch và thiết lập timezone nhất quán cho người dùng; không thay TSDB timestamps.

### 15.5. Case E — Dashboard 1h và dashboard 24h khác “Last value” ngay cả khi end=now

**Quan sát:** Stat Last not null trong Last 24h vẫn hiển thị 80, trong Last 1h hiện No data.

**Bằng chứng:** Source stale từ 3 giờ trước; range 24h còn một point cũ nhưng range 1h không có sample. Last not null không xét tuổi “hợp lệ nghiệp vụ”.

**Sửa:** Bổ sung data freshness/expected target alerts, biểu diễn Unknown/No data; không che bằng Last not null trên range rất dài.

### 15.6. Case F — 0,045 thành 4,5% hoặc 0,045%

**Quan sát:** Hai panels “Error ratio” khác đúng hệ số 100.

**Bằng chứng:** Query raw cùng 0.045, panel A unit Percent(0–1), panel B unit Percent(0–100) nhưng không nhân 100 trong PromQL.

**Sửa:** Chuẩn hóa query trả fraction `[0,1]` và dùng Percent(0–1), hoặc nhân 100 một lần với Percent(0–100); kiểm tra Stat overrides.

### 15.7. Case G — Grafana báo tổng lỗi cao gấp đôi

**Quan sát:** Cùng metric request counter, Grafana global datasource báo 400/s còn local Prometheus báo 200/s.

**Bằng chứng:** Query layer gộp HA replicas nhưng chưa dedup hoặc panel stacking cả replicas. Hai series `replica=a/b` cùng logical target.

**Sửa:** Dùng HA-aware dedup ở backend/query tier, xác nhận source identity; không dùng `sum without(replica)` như phép dedup và không chia cứng 2 khi một replica có thể DOWN.

### 15.8. Case H — Dashboard “latency khỏe hơn” khi metrics biến mất

**Quan sát:** p95 latency rơi về 0 đúng lúc exporter có `up=0`.

**Bằng chứng:** Data frames có null, panel Transform/Value mapping chuyển null→0; Prometheus raw percentile query trả empty.

**Sửa:** Không fill zero cho metric latency thiếu, đặt trạng thái No data/Unknown và alert về telemetry coverage. Xem missing labelsets để không tính thiếu population.

### 15.9. Case I — Global p95 khác trung bình p95 các pods

**Quan sát:** Grafana Group by Mean trên cột p95 pod cho ra 200ms, PromQL global histogram_quantile cho ra 450ms.

**Bằng chứng:** Mean-of-p95 là một phép tính khác, và pod traffic/distributions không đều. Không thể khôi phục global percentile từ chỉ một percentile mỗi pod.

**Sửa:** Aggregate histogram buckets/distribution ở query layer rồi `histogram_quantile`, kiểm tra bucket schema và sampling window.

### 15.10. Case J — Dashboard còn dữ liệu cũ trước khi query service chuyển phiên bản

**Quan sát:** Dashboard Last 30d có KPI, nhưng Instant query recording metric hiện tại rỗng vài phút sau rollout.

**Bằng chứng:** Rule group chưa được load/đã lỗi hoặc output name mới; historical samples trong range chưa stale/đã tồn tại trước rollout.

**Sửa:** Xác minh `/api/v1/rules` và deployment rule context, sau đó so raw expression cùng mốc. Không sửa Grafana visualization để tạo ra samples thiếu.

### 15.11. Case K — Prometheus local có data, Grafana long-term backend thiếu điểm cuối

**Quan sát:** Local query at now có metric, dashboard global datasource chỉ cập nhật đến 5 phút trước.

**Bằng chứng:** Datasource là remote store, remote write queue/receiver có lag hoặc khác tenant/retention. Instant query local không có cùng dataset/sync state.

**Sửa:** Điều tra ingestion lag, queue metrics, receiver/auth và query backend freshness; khi so phải xác định backend source, không chỉ copy PromQL text.

### 15.12. Case L — Join hai queries tạo bảng rỗng

**Quan sát:** Hai PromQL queries độc lập đều trả nhiều samples, nhưng Grafana Table transformation không còn rows.

**Bằng chứng:** Join by time/field dùng keys không trùng (evaluation timestamps lệch 30s, nhãn `service`/`job` khác hoặc dùng inner join). Transformations/filter trước đó cũng có thể loại fields.

**Sửa:** Kiểm tra các input data frames và join keys; thống nhất query timestamps/labels hoặc dùng PromQL vector matching phù hợp khi tính metrics. Không ép nối numerator/denominator ở hai thời điểm khác nhau nếu SLO đòi cùng observation window.

## 16. Runbook: xử lý sai khác giữa dashboard và kết quả truy vấn

### 16.1. Quy trình chung trong incident

**Mục tiêu:** giữ evidence, xác định đầu tiên nơi hai kết quả tách nhau, không làm thay đổi TSDB hoặc bộc lộ dữ liệu ngoài quyền.

1. **Xác định đối tượng so sánh:** panel ID, datasource UID, tenant/cluster/shard, tên metric, owner và symptom.
2. **Khóa thời gian:** đổi “now” sang absolute UTC start/end, ghi timezone; tránh chạy đi chạy lại theo thời gian hiện tại.
3. **Chụp query thực:** Query inspector expanded PromQL, mode instant/range, step, maxDataPoints và intervalMs.
4. **Kiểm tra source:** cùng Prometheus/query backend và permission scope không? Có recording/remote-write/HA dedup không?
5. **Replay API:** gọi cùng query, start/end/step; kiểm tra sample values/timestamps/warnings và response metadata.
6. **So Inspect Data:** trước transformations có bằng raw API không? Nếu không, xem datasource proxy/cache/backend/time.
7. **Tắt transformations trên panel copy:** bật lại Reduce/Join/Group/Calculation theo thứ tự để tìm phép đầu tiên làm khác.
8. **Kiểm tra field display:** unit, decimals, stack, null connect/fill, y-axis, overrides, value mappings.
9. **Đánh giá semantics:** Counter vs Gauge, window `rate`, weighted ratio, histograms, no-data và expected population.
10. **Sửa tối thiểu:** vào đúng lớp, review impact, capacity và data permission.
11. **Kiểm chứng:** cùng fixed timestamp/step trước–sau, so alerts/SLIs khác sử dụng query.
12. **Ghi kết luận:** nguồn khác/query khác/render khác và regression test; cập nhật dashboard owner/runbook.

### 16.2. Khi chỉ khác ở `step` hoặc query interval

Chọn một absolute range, giữ PromQL constant và test:

~~~text
Request A:
  /api/v1/query_range?start=T0&end=T1&step=15s

Request B:
  /api/v1/query_range?start=T0&end=T1&step=120s
~~~

Đối chiếu:

- Những evaluation timestamps nào trùng?
- Ở những timestamp **trùng nhau**, value có khớp không?
- Những điểm cực trị nào chỉ tồn tại ở request dày?
- Có dùng macro thay `[5m]` thành các windows khác giữa A/B không?
- Data source/backend có dùng downsampling theo step không?

Nếu cùng expression/backend/timestamp mà raw values khác ngoài các nguyên nhân ingestion/change/caching, hãy nâng mức điều tra query layer. Nếu chỉ những điểm **không được query ở B** gây khác biệt, đây là sampling/resolution, không phải TSDB xóa dữ liệu.

### 16.3. Khi `rate()` khác nhau

Checklist:

1. Scrape interval thực theo job; có mixed scrape cadences không?
2. Range selector tại mỗi điểm: `[1m]`, `[5m]` hay `$__rate_interval` expand bao nhiêu?
3. `count_over_time(counter[window])` có ít nhất hai samples?
4. Counter reset gần đây hay gauge bị dùng sai `rate`?
5. Window kết thúc tại timestamp nào, có lệch pha scrape không?
6. Có Counter samples bị drop/mất target/remote lag?
7. `sum(rate(...))` có đúng labelsets/replicas và cùng scope không?
8. Người đang so tốc độ/s hay số events/window?

Không đổi `scrape_interval` hoặc tăng window production ngay nếu chưa biết nguyên nhân.

### 16.4. Khi Stat khác Graph/Time series

Theo thứ tự:

~~~text
Prometheus raw response
   ↓
Grafana Data frame
   ↓
Transformations (Filter, Merge, Join, Group)
   ↓
Stat Calculation (Last / Last not null / Mean / Max / Total)
   ↓
Field unit / display name / decimals / thresholds
~~~

Một **Stat Mean** có thể phản ánh trung bình của các **evaluation points**; nó không tự trở thành time-weighted mean trên raw samples hoặc tổng Counter increase. Nếu mục tiêu sản phẩm là KPI rõ ràng, ưu tiên biểu thức PromQL (đủ labels/weighting/window), dùng Stat chỉ để hiển thị **một kết quả với unit được định nghĩa**.

### 16.5. Khi panel báo 0 nhưng API trả empty

Không gọi 0 là “dữ liệu đã phục hồi”. Phân biệt:

- **Empty vector:** selector không có sample tại query time.
- **NaN/+Inf:** kết quả số đặc biệt, có thể do phép chia/mixed samples/semantics function.
- **Null/missing point:** data frame biểu diễn không có quan sát tại timestamp.
- **Numeric 0:** một sample/biểu thức có giá trị zero thật.
- **Rendered 0:** transform/value mapping/No value display được cấu hình để hiện 0.

Kiểm tra JSON result trước, sau đó transformations. Với alert/SLI, missing/Unknown nên được quản lý như một trạng thái riêng; không dùng `or vector(0)` tràn lan.

### 16.6. Khi chênh lệch chỉ xuất hiện trên Grafana long-term datasource

1. Xác minh tenant, backend product/version và datasources khác nhau.
2. Chọn cùng absolute time range và raw query.
3. So timestamps hiện diện ở local và remote.
4. Kiểm tra remote write backlog/rejection/lag.
5. Kiểm tra long-term retention/downsampling/resolution/cache/HA dedup.
6. Nếu query dùng recording metric, kiểm tra source rule eval cadence/history.
7. Nếu dữ liệu ở different time ranges/retention, nêu rõ giới hạn.
8. Không vô hiệu hóa quyền tenant để làm hai nguồn “bằng nhau”.

### 16.7. Khi sai khác do múi giờ hoặc trục hiển thị

Quy đổi một điểm có timestamp UTC:

~~~text
Raw event / sample timestamp UTC → browser timezone label
same Unix epoch                 → no data mutation
~~~

Nếu timestamp epoch khớp và chỉ nhãn hiển thị khác, đây là timezone/display issue. Nếu *giờ dữ liệu* thực lệch, kiểm tra source exporter explicit timestamps, clock sync và query time/offset. Không kết luận “sai timezone” chỉ vì hai biểu đồ trông lệch: dùng một exact sample timestamp để chứng minh.

### 16.8. Khi chưa được phép truy cập cùng backend

Đôi khi người trực không có quyền query production datasource trực tiếp. Họ vẫn có thể:

- Ghi query mode, expanded expression, time/step từ panel họ được xem.
- Yêu cầu owner được phép replay trên backend với synthetic labels/samples.
- So dữ liệu đã được phép công bố/aggregation.
- Ghi rõ “chưa xác minh cùng authorization scope”, không suy đoán nguồn gốc sai khác.

Không lấy token hoặc chỉnh tenant header từ phiên làm việc người khác để kiểm tra.

### 16.9. Báo cáo nguyên nhân có bằng chứng

**Kết luận không đủ:**

> “Grafana tính sai nên cần restart dashboard.”

**Kết luận có bằng chứng:**

> “Với datasource UID `prometheus-prod` và khoảng 10:00–11:00 UTC, Query inspector cho thấy panel Stat yêu cầu `query_range` với step 60s và biểu thức `rate(http_requests_total[5m])`. Raw response có 61 điểm. Stat được cấu hình Calculation=Max nên hiển thị 173.4 requests/s, trong khi instant query Prometheus tại 11:00 UTC trả 118.2 requests/s. Khi đổi Stat sang Last và replay instant tại đúng point cuối, các raw values khớp. Không có evidence mất samples; nguyên nhân là phép Reduce khác mục đích so sánh.”

Chỉ viết những con số từ **evidence thật** của incident; ví dụ trên là mẫu lý luận, không phải phép đo hệ thống đang vận hành.

## 17. Biện pháp phòng ngừa: thiết kế dashboard không đánh tráo ngữ nghĩa

### 17.1. Viết hợp đồng cho mỗi KPI

Một dashboard card SLI quan trọng nên có:

~~~text
Name:        Global 5xx error ratio
Numerator:   sum(rate(http_requests_total{status=~"5.."}[5m]))
Denominator: sum(rate(http_requests_total[5m]))
Value unit:  Fraction [0,1]
Display:     Percent(0.0–1.0)
Type:        Instant Stat hoặc Time series tùy mục tiêu
Expected:    All prod logical instances, HA deduped
No data:     Unknown/telemetry degraded, không tự zero
Owner:       SRE / service owner
Evidence:    Explicit timestamp, window, datasource, revision
~~~

Nếu mục tiêu là “lỗi trong 24 giờ” thay vì “trong 5 phút gần nhất”, đừng chỉ kéo dashboard time range 24h rồi lấy **Mean của các điểm 5 phút**. Phải định nghĩa tỷ lệ phù hợp cho khoảng 24h bằng tổng numerator/denominator hoặc counter increase với cùng contract.

### 17.2. Đặt tên dashboard theo window và phép tính

| Tên không rõ | Tên rõ hơn |
| --- | --- |
| RPS | RPS trung bình trượt 5m, tại thời điểm cuối |
| Peak traffic | Max RPS tính trên subquery 1h, resolution 30s |
| Error rate | 5xx / tổng requests trong 5m, weighted |
| Latency P95 | p95 histogram bucket, gộp toàn service, window 5m |
| Requests | Estimated requests trong 1h từ Counter increase |
| Healthy | Target UP + expected source coverage, không phải Last not null |

Tên đúng hạn chế người dùng so **hai đại lượng không tương đương** rồi báo lỗi.

### 17.3. Cố định hoặc ghi rõ `step` của báo cáo yêu cầu tái lập

Một screenshot cho daily operational review nên kèm:

- Absolute start/end UTC.
- Expanded query và evaluation window.
- Datasource/tenant/query layer.
- Query `step`/resolution và Max data points nếu ảnh hưởng tính toán.
- Panel calculation và units.
- Các data gaps/partial response warnings.

Nếu cần số phục vụ đối soát, ưu tiên query có contract/timestamp cố định và lưu kết quả snapshot được kiểm toán, không lấy screenshot tự động từ dashboard “Now”.

### 17.4. Dùng recording rules khi cần hợp đồng tính toán chung

Ví dụ:

~~~yaml
groups:
  - name: service.rps
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
~~~

Grafana đọc `service:http_requests:rate5m` để giữ **logic window 5m nhất quán** trên nhiều panels. Tuy nhiên:

- Recording rule đánh giá mỗi 30s; nó không tự có giá trị ở mọi giây.
- Query engine có thể đọc last sample trong lookback, dẫn đến point positions khác raw evaluation.
- Recording rule chỉ ghi từ lúc bắt đầu/không tự backfill.
- Phải giám sát `/rules` health, missed evaluations và recording metric coverage.
- SLI/alert tiêu thụ rule này phải tôn trọng time range/window/labels contract.

Không coi recording rule là cách làm một panel luôn bằng raw expression ở **mọi evaluation timestamp**.

### 17.5. Alerting rules và dashboard nên dùng cùng semantics

Một alert:

~~~yaml
- alert: CheckoutHighErrorRatio
  expr: |
    sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
    /
    sum(rate(http_requests_total{service="checkout"}[5m]))
    > 0.05
  for: 10m
~~~

Dashboard nếu lấy Stat **Mean của error ratios mỗi instance trong Last 1h** không mô tả chính điều kiện alert. Khi điều tra “dashboard xanh nhưng alert firing”, so **chính alert expression tại evaluation time**, `for`/pending/firing state, Grafana query window và data completeness. Một cảnh báo có trạng thái FIRING không phụ thuộc màu threshold/overrides của panel.

### 17.6. Có dashboard telemetry health song song KPI

~~~promql
up{job="checkout-api"}

scrape_samples_scraped{job="checkout-api"}

time() - timestamp(up{job="checkout-api"})

prometheus_rule_group_last_duration_seconds
~~~

Tên self-metrics/labels và Prometheus version phải được kiểm tra ở `/metrics` thực tế; không áp rule bằng tên không tồn tại. Một panel có KPI đẹp nhưng nguồn thiếu targets/metric stale là **observability degraded**, không phải business performance tốt lên.

### 17.7. Hạn chế query cost/cardinality khi debug

Một thao tác “fix bằng cách Max data points rất lớn” trên 30-day range của metric có hàng triệu series có thể gây:

- Tăng số evaluations và samples đọc.
- Tăng CPU/RAM/query timeout trên Prometheus/remote backend.
- Tăng dữ liệu truyền và processing ở Grafana.
- Dashboard freeze hoặc query partial results.

Thực hành:

1. Hạn chế job/service/tenant labels bằng filters đúng quyền.
2. Chọn range ngắn trên sandbox/canary khi thử step.
3. Dùng recording rules/aggregates cho panels lâu dài.
4. Đo query stats, cardinality và performance trước khi tăng resolution.
5. Giữ query budget, timeouts/concurrency; không tăng global limits chỉ để sửa một panel.

### 17.8. Review mỗi lần đổi dashboards

Checklist code review/provisioning nên hỏi:

- Query dùng `$__interval` trong `rate` hay `$__rate_interval`?
- Min step mô tả đúng scrape interval của job chính không?
- Có Stat Mean/Total trên rate mà tên panel gọi là “requests” không?
- Có Join/Group/Reduce transformations làm sai time alignment không?
- Có field overrides/units gây chuyển đổi tỷ lệ hai lần không?
- Có “Null as zero” che missing data không?
- HA dedup và source coverage đã được kiểm chứng chưa?
- Panel dùng datasource/tenant được duyệt chưa?
- Một khi thay time range/width, metric semantics còn giữ được không?
- Có query replay test tại absolute UTC timestamp để so với golden values không?

## 18. Checklist nghiệm thu một sự cố dashboard lệch số

### 18.1. Đầu vào và mốc thời gian

- [ ] Đã ghi Grafana panel URL/ID, version và owner.
- [ ] Có datasource UID/backend URL/tenant và permissions scope đúng.
- [ ] Đã lấy expanded PromQL từ Query inspector.
- [ ] Biết query Instant hay Range.
- [ ] Ghi `time` hoặc `start/end/step` bằng UTC/Unix epoch.
- [ ] Dashboard relative time/time shift/panel overrides được kiểm tra.
- [ ] Browser/dashboard timezone và DST được xem xét khi cần.
- [ ] Mốc end không còn tự dịch chuyển trong phép so.
- [ ] Chọn đúng server/region/shard/HA query tier.
- [ ] Không dùng screenshot làm chứng cứ duy nhất.

### 18.2. Query math và dữ liệu

- [ ] `scrape_interval` và `evaluation_interval` thực được phân biệt.
- [ ] Đã ghi PromQL range selectors, `offset`, `@` và subquery resolution nếu có.
- [ ] `$__interval` và `$__rate_interval` đã được expand và kiểm chứng.
- [ ] Min interval/Min step và Max data points được ghi rõ.
- [ ] `count_over_time` đủ samples cho `rate()`/`irate()`.
- [ ] Counter reset, staleness/lookback và sample age đã được xem xét.
- [ ] Các query sources không bị thiếu region/tenant/shard.
- [ ] HA replica dedup không bị cộng nhầm.
- [ ] Metric type classic/native histogram/float được hiểu đúng.
- [ ] Errors/warnings/infos/partial results từ query API đã được kiểm tra.
- [ ] Remote write lag/retention/downsampling/cache nếu dùng backend khác được điều tra.
- [ ] Recording rule health/evaluation cadence/output history nếu dùng rule đã xác minh.

### 18.3. Grafana transformations và hiển thị

- [ ] Inspect Data trước transform khớp raw API response.
- [ ] Đã xem thứ tự các transformations.
- [ ] Reduce Calculation là Last/Last not null/Mean/Max/Total đúng contract.
- [ ] Join keys/timestamps/labels không làm mất dữ liệu.
- [ ] Fields bị ẩn/filtered/renamed do transformations được xác định.
- [ ] Percent(0–1) vs Percent(0–100) đúng query value.
- [ ] Seconds vs milliseconds đúng unit.
- [ ] Decimals/rounding không che threshold boundary.
- [ ] Stacking/y-axis/dual-axis không bị hiểu thành raw series value.
- [ ] Null/No data không bị lấp 0 sai ngữ nghĩa.
- [ ] Threshold color/value mapping không được dùng thay raw data.
- [ ] Stat reducer không bị gọi nhầm là instant value hoặc tổng events.

### 18.4. Sửa đổi, validation và hồi quy

- [ ] Đã xác định lớp đầu tiên làm số liệu tách nhau.
- [ ] Có test trước/sau trên same source/query/time/step.
- [ ] Có rollback/config revision owner.
- [ ] Không sửa TSDB/retention hoặc admin APIs không liên quan.
- [ ] Không làm lộ secrets/PII/tenant data ngoài quyền.
- [ ] Không tăng query load/cardinality vượt ngân sách vì tăng resolution.
- [ ] Dashboard/recording/alerting consumers khác vẫn đúng semantics.
- [ ] Có regression cho time zoom/step/Stat calculations/units nếu dashboard quan trọng.
- [ ] Incident note ghi rõ “khác toán học”, “khác query source” hay “render sai”.
- [ ] Người sử dụng đã được thông báo ý nghĩa KPI/đơn vị/time window sau sửa.

## 19. Câu hỏi tự kiểm tra và bài tập ứng dụng

### 19.1. Bảy mươi hai câu hỏi về thời gian, step và phép hiển thị

1. Vì sao cùng một PromQL expression có thể trả hai giá trị khác nếu chạy cách nhau 20 giây?
2. Phân biệt `t_event`, `t_scrape` và `t_eval`.
3. `time()` trả thời gian scrape cuối hay thời gian evaluation?
4. `timestamp(up)` đo timestamp nào?
5. Có thể dùng `time() - timestamp(metric)` như bằng chứng event-to-ingestion latency tuyệt đối không?
6. Một timestamp 03:00 UTC có thể hiển thị thành mấy giờ ở Asia/Ho_Chi_Minh?
7. Tại sao screenshot “Last 1h” của hai người không phải phép thử tuyệt đối?
8. `/api/v1/query` và `/api/v1/query_range` khác nhau ở điểm chính nào?
9. `query_range` có trả tất cả raw TSDB samples trong khoảng không?
10. `step=60s` có thay scrape interval thành 60 giây không?
11. `rate(counter[5m])` đọc cửa sổ nào tại evaluation time 10:00?
12. Cùng `rate(counter[5m])` với HTTP step 30s và 120s có dùng cùng window length không?
13. `evaluation_interval` áp dụng chủ yếu cho workload nào?
14. Cách cố định một instant query để replay sự cố là gì?
15. Khi nào phải so timestamp từ `values[]` thay vì chỉ so giá trị sau render?
16. Tại sao browser timezone và UTC có thể làm hai ảnh trông lệch mà samples không sai?
17. Grafana `$__interval` được xác định dựa vào những yếu tố nào?
18. Nếu dùng `rate(metric[$__interval])`, đổi panel width có thể đổi gì?
19. `$__rate_interval` khác `$__interval` ở mục đích gì?
20. Công thức mô tả thường dùng để tính `$__rate_interval` là gì?
21. Vì sao một job scrape 15s dùng `rate(counter[15s])` có thể rỗng?
22. Min interval và Prometheus `scrape_interval` có phải một thứ không?
23. Max data points có thay số raw samples được TSDB lưu không?
24. Step thưa có thể bỏ lỡ spike Gauge theo cơ chế nào?
25. Nếu tăng step có làm `max_over_time(gauge[1h])` luôn sai không?
26. Cần những dữ kiện nào để tái hiện đúng query do Grafana gửi?
27. Query inspector có ích gì hơn đọc panel query editor text?
28. Cần kiểm tra những gì trước khi nói Grafana và Prometheus cùng một datasource?
29. Vì sao Grafana Stat khác Time series dù dùng cùng expression?
30. Stat Calculation Mean trên RPS points có tương đương số requests trong range không?
31. Khi Stat Total trên một series requests/s cho ra 550, có phải 550 HTTP requests không?
32. `Last` và `Last not null` khác nhau khi có gap cuối range thế nào?
33. Chỉ số stale có thể trông healthy trong Stat do cấu hình nào?
34. “Connect null values” có phục hồi một sample bị thiếu trong TSDB không?
35. Empty vector, null và numeric zero có giống nhau không?
36. Vì sao không nên mặc định thêm `or vector(0)` khi panel No data?
37. Một `rate(counter[1m])` cần bao nhiêu samples tối thiểu trong range?
38. `count_over_time(counter[1m])` cho biết số Counter events hay số sample points?
39. `rate()` và `irate()` khác nhau ra sao khi counter spike?
40. Counter reset sau restart nên được xử lý trước hay sau sum giữa instances?
41. Subquery `[1h:30s]` có resolution nghĩa gì?
42. Mức `step` của outer HTTP query có thay inner subquery resolution không?
43. `offset 1h` có thay đổi thời điểm lấy samples không?
44. `@ 1735689600` tác động tới evaluation của selector thế nào?
45. Grafana Transform Reduce có chạy cùng phép tính như PromQL `sum by` không?
46. Vì sao Join by time có thể tạo bảng rỗng khi hai query độc lập đều có dữ liệu?
47. Transformation Filter fields có thể làm người xem tưởng metric biến mất thế nào?
48. Vì sao thứ tự Filter → Join và Join → Filter có thể khác kết quả?
49. “Legend checkout” có chứng minh hai time series cùng labelset không?
50. Cần đọc những gì khi một panel có nhiều fields cùng display name?
51. Với raw ratio 0.042, Percent(0.0–1.0) hiển thị bao nhiêu phần trăm?
52. Với cùng raw 0.042, Percent(0–100) hiển thị bao nhiêu phần trăm?
53. Raw latency 0.325 seconds tương đương bao nhiêu milliseconds?
54. Vì sao decimals=2 có thể che SLO threshold boundary?
55. Time series stacking có biến raw beta=3 thành một sample 24 không?
56. Vì sao log scale/dual axis có thể khiến xu hướng nhìn khác?
57. Làm sao chứng minh Grafana chỉ khác ở render mà không khác query result?
58. Vì sao Mean của hai tỷ lệ lỗi 10% và 1% không nhất thiết là error ratio toàn hệ thống?
59. Với 100 requests/10 errors và 900 requests/9 errors, tỷ lệ tổng bằng bao nhiêu?
60. Vì sao trung bình p95 các pods không bằng global p95?
61. Muốn classic histogram p95 toàn service, phải giữ label nào khi sum buckets?
62. Một native histogram có luôn xuất `_bucket`/`le` như classic không?
63. Local Prometheus và remote backend có thể khác latest data vì lý do gì?
64. Vì sao `sum without(replica)` không tự dedup HA copies?
65. Grafana “Last 90d” có thể dùng long-term downsampling ở mọi backend không?
66. Query cache có thể làm hai người thấy dữ liệu khác trong thời gian nào?
67. Recording rule được tạo hôm nay có tự có samples của tuần trước không?
68. Nếu alert firing nhưng dashboard xanh, cần đối chiếu những gì?
69. Trong lab, service alpha và beta lần lượt có RPS tổng gần bao nhiêu?
70. Trong lab, global error ratio xấp xỉ bao nhiêu?
71. Trong lab, vì sao Query range step 120s có thể không bắt được spike 20s?
72. Nêu tám loại bằng chứng tối thiểu trước khi đóng ticket dashboard khác query do mốc thời gian, bước hoặc phép biến đổi.

### 19.2. Đáp án định hướng

- **1–4.** (1) Lượt scrape mới, `t_eval` khác, raw data/cửa sổ rate đổi. (2) Event ở app, mẫu được thu/đóng timestamp, và mốc engine đánh giá expression. (3) Thời gian evaluation. (4) Timestamp của sample được instant selector chọn.
- **5–8.** (5) Không, trừ khi có timestamp event riêng và end-to-end pipeline được đo. (6) 10:00 cùng ngày (UTC+7). (7) `now` và thời điểm refresh khác. (8) Một evaluation so với nhiều evaluations theo `start/end/step`.
- **9–12.** (9) Không, nó đánh giá PromQL nhiều lần. (10) Không. (11) Các samples thuộc 5 phút trước 10:00 theo range selector. (12) Có, cùng 5 phút tại mỗi evaluation; chỉ các evaluation times khác.
- **13–16.** (13) Recording/alerting rule groups. (14) Truyền `time` tuyệt đối. (15) Để so đúng evaluation timestamps và không nhầm points sau transform. (16) Hiển thị timezone khác nhưng Unix epoch giống.
- **17–20.** (17) Panel range, resolution/Max data points, min interval và datasource/plugin behavior. (18) Macro expand thành window khác, ảnh hưởng toán `rate`. (19) Chọn window đủ dài tương đối với scrape interval. (20) `max(query interval + scrape interval, 4 × scrape interval)` theo mô tả phổ biến, phải kiểm chứng actual macro expansion.
- **21–24.** (21) Có thể ít hơn hai samples do pha scrape. (22) Không. (23) Không, nó ảnh hưởng số evaluation points query/visualization. (24) Không đánh giá đúng thời điểm peak, có sampling alias.
- **25–28.** (25) Không nhất thiết; `max_over_time` trong một window vẫn có thể bắt max raw samples, nhưng hiệu ứng outer step/coverage phải xét. (26) Source/tenant, expanded PromQL, mode, time/start/end/step, response và transforms. (27) Cho thấy query cuối và tham số request. (28) Backend/URL/UID/tenant/shard/HA query layer và quyền.
- **29–32.** (29) Stat dùng Reduce/Calculation. (30) Không; trung bình points không phải tổng events. (31) Không; đó là tổng các tốc độ tại points. (32) Last theo phần tử cuối vs Last not null bỏ qua các phần tử missing khi có.
- **33–36.** (33) Last not null trên range dài. (34) Không, chỉ vẽ/nối điểm. (35) Không. (36) Dễ che missing telemetry thành 0 và thay labelset.
- **37–40.** (37) Ít nhất hai samples hợp lệ trong window. (38) Số sample points. (39) `irate` dùng hai samples cuối, nhạy spike; `rate` dùng samples trong window và extrapolation. (40) Rate theo từng counter rồi sum; không sum raw counters trước.
- **41–44.** (41) Inner subquery đánh giá theo bước 30 giây trong range 1h. (42) Không tự thay resolution được viết rõ trong subquery. (43) Có, dịch selector về lịch sử. (44) Gắn selector vào timestamp cụ thể theo PromQL/version.
- **45–48.** (45) Không mặc nhiên; Reduce trên data frame/points khác PromQL sum vector labels. (46) Join keys timestamps không bằng nhau. (47) Ẩn/loại field sau API. (48) Input rows/fields khác trước khi matching.
- **49–52.** (49) Không, display name có thể bỏ các labels phân biệt. (50) Full labels, values/timestamps và transformations/overrides. (51) 4,2%. (52) 0,042%.
- **53–56.** (53) 325 ms. (54) Số đã làm tròn không cho biết raw value vượt hay chưa vượt threshold. (55) Không, stacking chỉ thay vị trí trực quan. (56) Scaling/axes/stack có thể bóp méo cảm giác xu hướng.
- **57–60.** (57) Replay same API request và đối chiếu Inspect Data trước transforms; raw giống, render khác. (58) Denominators/traffic khác nhau. (59) 19/1000 = **1,9%**. (60) Percentiles không có tính cộng/tuyến tính.
- **61–64.** (61) `le` cùng các grouping labels cần giữ, sum bucket rates trước histogram_quantile. (62) Không, representation khác. (63) Queue lag, tenant/source scope, retention hoặc downsampling/caching. (64) `sum` vẫn cộng cả giá trị của hai replicas.
- **65–68.** (65) Không; chỉ backends hỗ trợ và cấu hình dùng downsampled resolution. (66) Theo chính sách cache/refresh thực, phải xem evidence. (67) Không tự backfill. (68) Chính alert expression/evaluation time/for, datasource, missing data và panel semantics.
- **69–72.** (69) Alpha ~21/s, beta ~3/s. (70) 2/24 ≈ **8,33%**. (71) Các evaluations cách 120s có thể cùng pha 0 và bỏ đỉnh 20s. (72) Tối thiểu backend/tenant, expanded query, mode, absolute time/start/end/step, raw API values/timestamps, transforms/Calculation, units/axis/null mode, version/revision và evidence before/after.

### 19.3. Bài tập 1 — Điều tra panel RPS lệch sau khi người dùng zoom

**Bối cảnh:** Prometheus scrape một API mỗi 30 giây. Grafana dùng:

~~~promql
sum(rate(http_requests_total[$__interval]))
~~~

Ở “Last 24h” panel có RPS; tại “Last 2m” panel hiển thị No data.

Hãy nộp:

1. Bảng so `scrape_interval`, Query inspector `step` và `$__interval` được expand tại hai ranges.
2. Phép `count_over_time` chứng minh số samples trong cửa sổ nhỏ.
3. Một phiên bản query dùng `$__rate_interval` hoặc một window cố định phù hợp mục đích.
4. Negative test khi exporter DOWN/metric stale, tránh hiển thị 0 giả.
5. Đánh giá trade-off latency detection vs smoothing khi tăng rate window.

**Tiêu chí đạt:** xác định thiếu samples do cửa sổ và pha evaluation, không sửa TSDB, không che No data; có bằng chứng expanded query và replay timestamp.

### 19.4. Bài tập 2 — Thiết kế Stat cho toàn bộ error ratio

**Bối cảnh:** Service A có 100 requests/10 errors, service B có 900 requests/9 errors trong cùng kỳ. Grafana dùng transformations tính ratio từng service rồi lấy Mean, hiển thị 5,5%.

Yêu cầu:

1. Chứng minh bằng số error ratio thật của toàn traffic.
2. Viết PromQL numerator/denominator với cùng window/scope.
3. Chọn Grafana unit để giá trị fraction có hiển thị 1,9% đúng.
4. Diễn giải điều gì xảy ra khi một service mất metric hoặc denominator=0.
5. Viết test regression để không tái diễn Mean-of-ratios khi panel được đổi.

**Tiêu chí đạt:** global ratio = 19/1000 = 1,9%, không phải trung bình hai ratios; khi dữ liệu thiếu phải báo telemetry degraded theo policy, không tự zero.

### 19.5. Bài tập 3 — Peak Gauge bị biến mất trên dashboard Last 7d

**Bối cảnh:** Mỗi 2 phút queue depth đạt 120 trong 20 giây, còn lại là 0. Prometheus scrape mỗi 5 giây. Dashboard Last 7d có Max data points=500, và Stat(Max) đôi khi chỉ báo 0.

Hãy đề xuất:

1. Phép kiểm raw exporter/Prometheus tại spike timestamps.
2. Replay range query với cùng `start/end` và hai `step` khác nhau.
3. Phép tính maximum phù hợp bằng `max_over_time` hoặc query/recording rule, kèm window/granularity.
4. Cách ghi rõ “max trong 7 ngày” vs “max của 500 points trả về”.
5. Cách giữ query cost/TSDB load an toàn trên dữ liệu cardinality cao.

**Tiêu chí đạt:** chứng minh sampling alias khi step lớn, nhưng không khẳng định mọi coarse step đều bỏ lỡ spike; có evidence từ raw samples và logic Max đúng yêu cầu.

## 20. Tài liệu chính thức và kết luận

### 20.1. Tài liệu về Prometheus query-time semantics

Các địa chỉ dưới đây dùng để đối chiếu **với đúng phiên bản Prometheus/Grafana và plugin đang vận hành**. Không giả định mọi feature flag, native-histogram behavior, tooltip, query option hoặc transformation luôn hiện diện và có cùng tên trên mọi release:

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range selectors, evaluation time, staleness, lookback, `offset` và `@`.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — vector matching, arithmetic, comparisons, aggregation, `or`/`unless`.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `irate`, `increase`, `max_over_time`, `count_over_time`, `timestamp`, histogram functions.
- [Prometheus — Subquery support](https://prometheus.io/blog/2019/01/28/subquery-support/) — dạng `[range:resolution]` và inner/outer evaluation times.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `/api/v1/query`, `/api/v1/query_range`, `time`, `start`, `end`, `step`, JSON samples và warnings/infos.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/) — metric identity, labels, timestamps và giá trị mẫu.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/) — phân phối, buckets và hạn chế tổng hợp percentiles.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/) — representation và semantics cho native histogram samples.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — group interval, evaluation và output series.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — `for`, rule expressions và trạng thái alert.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `scrape_interval`, `evaluation_interval`, retention/query options và service discovery.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — local TSDB và retention, hiểu historical data gaps.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/) — queue/lag trong chuyển metrics tới backend khác.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/) — query API, permissions và tránh lộ thông tin qua labels.

### 20.2. Tài liệu Grafana về truy vấn và data frames

- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — cấu hình URL, scrape interval/Min step và query datasource.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/) — Instant/Range, Query options, resolution và `$__rate_interval`.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/) — template variables/macros theo range và datasource.
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/) — Reduce, Join, Group by, Add field, Filter fields và thứ tự transformations.
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/) — Query inspector, data frames và cách query data source.
- [Grafana — Configure field options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/) — units, display names, decimals, thresholds và field settings.
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/) — axes, stacking, lines và null/connect options.
- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/stat/) — calculations, values, fields và hiển thị Stat.
- [Grafana — Dashboard time range](https://grafana.com/docs/grafana/latest/dashboards/use-dashboards/) — timezone, absolute/relative ranges, refresh và time controls.

Những trang trên là nơi **tra cứu chính sách hiện hành của sản phẩm**, không phải bằng chứng rằng lab đã được chạy hay mọi trường hợp nêu trong bài đều mặc định ở version mới nhất.

### 20.3. Bảng điều tra một phút khi đang trực

| Nếu thấy | Đừng kết luận vội | Hãy làm |
| --- | --- | --- |
| Grafana khác instant query | “Grafana tính sai” | Khóa time + hỏi query mode/step |
| Chỉ khác khi zoom | “TSDB mất samples” | So `$__interval`/`$__rate_interval`/step |
| Stat khác Time series | “Nguồn dữ liệu khác” | So Reducer Last/Mean/Max/Total |
| Không thấy spike ở biểu đồ dài ngày | “Spike không xảy ra” | Query raw range dày hoặc `max_over_time` |
| Metric ở Prometheus nhưng Grafana no data | “Grafana hỏng” | So datasource UID/tenant/expanded query/time |
| Panel báo 0 khi exporter DOWN | “Ứng dụng đã hồi phục” | Kiểm tra null handling và `up` |
| Một con số khác x100 | “Có lỗi ingest” | Kiểm tra Percent unit và nhân 100 |
| RPS khác x60 | “Sai Counter” | Phân biệt /s và /min, rate vs increase |
| Biểu đồ stacked cao hơn raw | “Tổng metrics tăng” | Tắt stacking, xem Inspect Data |
| Global p95 khác mean p95 pods | “Query engine lỗi” | Gộp distributions/buckets trước phân vị |
| Chỉ remote backend cập nhật chậm | “Grafana cache chắc chắn” | Kiểm tra remote write lag và nguồn |
| Alert firing nhưng Stat xanh | “Alert false-positive” | So exact alert expression/time/for + panel calculation |

### 20.4. Quy tắc nghiệm thu đơn giản

Một báo cáo khắc phục chỉ đạt khi trả lời được cả bốn câu:

1. **Hai bên thực sự đang hỏi cùng dữ liệu và quyền truy vấn chưa?** Nếu không, chênh lệch do source/tenant/query layer phải được ghi rõ.
2. **Cùng biểu thức và cùng thời điểm đánh giá chưa?** Nếu không, chênh lệch do step/window/timestamp không thể quy cho Grafana rendering.
3. **Raw API response và Grafana Inspect Data có giống không?** Nếu không, điều tra query proxy/source/caching/response conversion.
4. **Transformation/Calculation/Unit/Render nào đã làm hai con số trông khác?** Nếu có, chứng minh từng bước bằng dữ liệu/timestamp trước và sau.

Không đóng ticket chỉ vì người xem thấy hai screenshot gần giống sau khi kéo time range.

**Kết luận:** Một dashboard Grafana khác kết quả truy vấn Prometheus **không đồng nghĩa dữ liệu bị sai**. Trước hết phải thống nhất **datasource và quyền dữ liệu, PromQL đã expand, instant/range mode, evaluation timestamps, start/end/step và cửa sổ các hàm**. `step` điều khiển nơi PromQL được đánh giá, không thay đổi nhịp scrape hay raw TSDB samples; `$__interval`/`$__rate_interval` có thể làm chính phép tính `rate` thay đổi; lookback/staleness và thiếu samples có thể khiến điểm cuối khác hoặc rỗng. Sau khi raw API values khớp, kiểm tra **Grafana transformations, Stat Reduce/Calculation, join, units, stacking, time zone, null handling và rounding**. Với SLI, ưu tiên **tỷ lệ từ tổng tử số/mẫu số**, **histogram distributions được gộp đúng** và không tự lấp telemetry missing bằng 0. Dùng lab synthetic, Query inspector và API replay với **cùng timestamp/step** để chứng minh điểm tách đầu tiên; sửa **đúng lớp** và giữ regression tests để một thay đổi panel width, dashboard refresh hoặc phiên bản plugin không âm thầm đổi ý nghĩa số liệu vận hành.
