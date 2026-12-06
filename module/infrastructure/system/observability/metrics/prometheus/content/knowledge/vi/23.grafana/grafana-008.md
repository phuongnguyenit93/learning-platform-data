# Kiểm chứng dữ liệu hiển thị bằng truy vấn gốc và cùng mốc thời gian

Một panel Grafana hiện **20% lỗi**, trong khi kỹ sư chạy PromQL trực tiếp trong Prometheus lại thấy **10%**. Hai số này có thể đều đúng trong hai bối cảnh khác nhau: panel đang dùng kết quả **Range** rồi tính trung bình, còn Prometheus trả **Instant** ở thời điểm cuối; hoặc Grafana thay biến **$__rate_interval**, làm tròn phạm vi theo **step**, áp dụng transformations, lấy nhầm datasource hay đổi đơn vị hiển thị.

Vì vậy, không thể xác minh panel chỉ bằng cách chép dòng PromQL nhìn thấy trong trình chỉnh sửa rồi chạy ở thời điểm “now” bất kỳ. Phải đối chiếu **truy vấn đã được Grafana thực sự gửi, cùng datasource, cùng nhãn lọc, cùng evaluation timestamps, cùng range/step và cùng các phép xử lý sau truy vấn**.

Bài học thuộc chương **Grafana** của module **OBSERVABILITY_METRICS_PROMETHEUS**: vận hành Prometheus từ scrape, discovery/relabeling, thiết kế nhãn và PromQL đến recording/alerting rules, TSDB, Grafana và tối ưu hiệu năng/cardinality. Trọng tâm là **kiểm chứng dữ liệu hiển thị bằng truy vấn PromQL gốc tại cùng mốc thời gian**, không phải chỉ hướng dẫn tạo một panel đẹp.

**Mục tiêu học tập**

1. Phân tách dữ liệu **raw Prometheus → kết quả PromQL → response datasource → Grafana data frame → transformations/reducers → visual display**.
2. Cố định dashboard time range thành **mốc tuyệt đối**, kiểm tra timezone và **thời gian hiệu lực của panel override**, nhận ra thời điểm cuối sau khi Grafana căn chỉnh theo step.
3. Dùng **Query inspector** lấy **PromQL đã nội suy**, query type Instant/Range/Both, start/end/step và dữ liệu đã trả về.
4. Tái hiện truy vấn bằng **/api/v1/query** hoặc **/api/v1/query_range** trên **cùng datasource/backend** và **cùng thời điểm đánh giá**.
5. Phân biệt khác biệt do **$__interval, $__rate_interval, Min step, max data points, missing samples, staleness, recording rules**, biến template và các lớp HA/remote.
6. Kiểm tra **Transformations, Reduce calculations, value mappings, units, thresholds, overrides, legend và stacking** trước khi kết luận PromQL sai.
7. Viết được runbook, bài thực hành đối chiếu số liệu tính tay và bộ tiêu chí nghiệm thu cho dashboard/SLO production.

## 1. Vì sao số trên Grafana có thể khác số Prometheus?

### 1.1. Sáu lớp từ metric đến pixel

~~~mermaid
flowchart TB
  A["Exporter / ứng dụng: raw metrics"] --> B["Prometheus scrape, labels, TSDB"]
  B --> C["PromQL đã nội suy tại T hoặc start/end/step"]
  C --> D["HTTP API / datasource: vector hoặc matrix"]
  D --> E["Grafana data frame"]
  E --> F["Transformations / Expressions / Reduce"]
  F --> G["Unit, mappings, overrides, legend, stacking"]
  G --> H["Panel mà người dùng nhìn thấy"]
~~~

Mỗi bước có thể ảnh hưởng kết quả hoặc **cách biểu diễn kết quả**:

| Lớp | Ví dụ làm thay đổi số/điều người xem hiểu | Bằng chứng cần lấy |
|---|---|---|
| **Instrumentation/scrape** | Target thiếu, Counter reset, label đổi | Raw series, up, scrape timestamps |
| **PromQL** | Sum theo service khác sum theo instance; selector environment khác | Expression hoàn chỉnh đã nội suy |
| **Evaluation time** | Panel end=12:02 nhưng query thủ công chạy 12:03 | Epoch timestamp, start/end, step |
| **Datasource** | Grafana dùng remote backend có HA dedup; terminal gọi local Prometheus | UID/URL, tenant, headers, backend |
| **Grafana processing** | Join, Filter, Calculate, Reduce Last/Mean | Transformations và expressions |
| **Presentation** | Đơn vị Percent nhầm 0–1/0–100; mapping 0 thành “Healthy” | Field options, overrides, thresholds |

**Nguyên tắc:** chỉ kết luận **lỗi ở PromQL/dữ liệu nguồn** sau khi đã loại trừ trường hợp **đang so hai truy vấn hoặc hai thời điểm khác nhau**.

### 1.2. “Truy vấn gốc” cần được định nghĩa chính xác

Trong bài này, **truy vấn gốc** là **PromQL và tham số thực thi mà Grafana gửi tới Prometheus-compatible datasource sau khi tất cả dashboard variables/macros được nội suy**, trước khi Grafana áp dụng transformations, field options và visualization.

Ví dụ panel editor hiển thị:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="$environment",
    service=~"$service"
  }[$__rate_interval])
)
~~~

Truy vấn đã nội suy có thể là:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="production",
    service=~"checkout|payments"
  }[1m])
)
~~~

Để kiểm chứng phải dùng **bản nội suy thực tế**, không tự suy đoán giá trị của biến **$service**, thời gian **[1m]** hoặc cách escape regex.

### 1.3. Một khác biệt chưa chắc là lỗi

Ví dụ panel Time series có data points:

~~~text
12:00  ->  5 requests/s
12:01  ->  8 requests/s
12:02  -> 12 requests/s
~~~

Một Stat panel dùng phép **Mean** trên ba điểm sẽ hiển thị:

~~~text
(5+8+12)/3 = 8,333... requests/s
~~~

Trong khi instant query tại **12:02** có thể trả **12 requests/s**. Hai số trả lời **hai câu hỏi khác nhau**: giá trị trung bình trên các điểm đã vẽ và giá trị tức thời ở mốc cuối.

Nếu Stat panel dùng **Last** trên đúng ba điểm, nó có thể hiển thị **12 requests/s**. Nếu có nulls, **Last**, **Last not null** và các phép reduce khác có thể lại cho kết quả khác nhau.

### 1.4. Mục tiêu là xác minh tương đương theo hợp đồng

Để gọi một đối chiếu là hợp lệ, tối thiểu cần:

~~~text
Same datasource/backend + tenant
Same final PromQL
Same query type: Instant hoặc Range
Same evaluation T hoặc start/end/step
Same time resolution / lookback behavior
Same result series labels
Same data processing rule
Same output unit / value mapping
~~~

Khi tất cả các điều kiện này giống nhau, **kết quả số của PromQL** kỳ vọng tương ứng, trừ các khác biệt dữ liệu đến muộn, cache, consistency/replica dedup, version hoặc sai số float. Việc hiển thị trên panel vẫn có thể khác vì lớp formatting.

## 2. Khóa thời gian trước khi so sánh

### 2.1. Không dùng hai lần “now” độc lập

Giả sử panel được mở lúc 12:00:20, nhưng kỹ sư copy PromQL sang tab Prometheus rồi chạy lúc 12:01:07. Nếu metric thay đổi theo traffic mỗi 15 giây, việc khác kết quả là bình thường.

Cần **đổi time picker từ relative sang absolute** cho cả hai phía so sánh. Ví dụ dùng một cửa sổ cố định:

~~~text
Dashboard absolute from: 2025-01-01T11:55:00Z
Dashboard absolute to:   2025-01-01T12:05:00Z
Time zone:               UTC
~~~

Các mốc này là **dữ liệu minh họa**, không phải thời điểm hiện tại. Trong lab thật chọn thời gian còn trong retention. Lưu cả dạng UTC và offset người dùng nhìn thấy.

### 2.2. UTC và giờ Việt Nam

Ví dụ sự cố lúc **19:00 giờ Việt Nam (UTC+07:00)** ngày 01/01/2025 tương đương:

~~~text
2025-01-01T19:00:00+07:00
2025-01-01T12:00:00Z
Unix seconds = 1735732800
~~~

Trong API, time nhận RFC3339 hoặc Unix seconds. Khi dùng RFC3339 có dấu **+**, phải URL encode đúng để không bị xử lý thành dấu cách.

**Một thao tác chỉ đổi timezone hiển thị** từ UTC sang Asia/Ho_Chi_Minh **không làm dịch mốc epoch của dữ liệu**. Nhưng nếu người dùng nhập **19:00** như một datetime không có timezone rồi hệ thống hiểu theo UTC thay vì +07, truy vấn sẽ lệch bảy giờ.

### 2.3. Thời gian panel có thể khác dashboard

Một dashboard có range cố định, nhưng panel cụ thể có thể đặt:

- **Relative time override**: ví dụ panel luôn xem last 1h, không dùng toàn bộ phạm vi dashboard trong các hoàn cảnh được hỗ trợ.
- **Time shift**: ví dụ panel so dữ liệu cách đây 1 ngày.
- **Panel query options / Min step**: có thể làm mốc đánh giá thực tế được căn theo step.
- **Refresh interval**: khi dùng relative time, “now” dịch theo mỗi lần refresh.

**Không suy mốc T của panel chỉ từ thanh time picker dashboard.** Mở phần Query/JSON của inspector để xác nhận các timestamps thực tế. Theo phiên bản và loại panel, hành vi của overrides khi dashboard dùng absolute range có thể khác; lấy **request thực tế** làm nguồn kiểm chứng.

### 2.4. Step alignment có thể dịch đầu/cuối

Grafana Prometheus datasource thường căn **start/end** theo step để các mốc thống nhất và thuận tiện caching. Ví dụ query range step 60 giây:

~~~text
Khoảng người dùng chọn: 12:00:17 -> 12:10:49
Mốc đánh giá range được căn có thể như: 12:00:00, 12:01:00, ... 12:10:00
~~~

Ví dụ chỉ minh họa ý tưởng căn bước; chính xác start/end được gửi tùy cài đặt và datasource. **Không tự gán last datapoint = thời điểm user đã chọn ở mép phải.**

Nếu truy vấn thủ công dùng một instant query tại **12:10:49**, nó có thể khác last datapoint của range query tại **12:10:00** dù cùng PromQL. Đối chiếu đúng phải query **12:10:00**, hoặc thống nhất mốc đánh giá được điều chỉnh.

### 2.5. Mốc đánh giá khác timestamp raw sample

Một instant vector selector:

~~~promql
up{job="checkout"}
~~~

tại T=12:02:00 có thể dùng raw sample được scrape tại **12:01:45** (nếu còn hợp lệ trong lookback). JSON result trả timestamp của kết quả **T**, không nhất thiết timestamp của sample nguồn.

Để kiểm tra tuổi sample:

~~~promql
timestamp(up{job="checkout"})
~~~

và:

~~~promql
time() - timestamp(up{job="checkout"})
~~~

**time()** là evaluation time T; **timestamp(metric)** trả timestamp nguồn được selector chọn. Nếu series đã stale, nó có thể biến mất hoàn toàn khỏi hai biểu thức này; cần so thêm target inventory.

### 2.6. Ghi “biên bản thời gian” tối thiểu

Trong mỗi lần kiểm chứng, lưu:

~~~text
User-selected range + timezone
Panel override/time shift nếu có
Actual executed start, end, step hoặc instant time
Data source UID và backend thực tế
PromQL sau nội suy Grafana variables
Thời điểm chạy đối chiếu
Scrape interval và evaluation interval của rule nếu có
~~~

Bản ghi này giúp tái hiện nguyên nhân thay vì tranh luận “cùng lúc mở dashboard thì phải ra cùng số”.

## 3. Query inspector: lấy truy vấn Grafana thực sự đã chạy

### 3.1. Tìm inspector ở đúng chỗ

Tùy phiên bản Grafana và quyền người dùng, có thể:

- Trên panel dashboard, mở menu panel rồi chọn **Inspect** hoặc **Inspect → Query**.
- Trong chế độ chỉnh sửa panel, chọn **Query inspector** phía dưới query editor.
- Trong **Explore**, chạy query và mở **Query inspector**.

Tên nút/menu có thể khác theo phiên bản, plugin và quyền sửa panel. Không cần quyền thay đổi cấu hình Prometheus để **xem** inspector nếu tổ chức đã cho phép xem thông tin query.

### 3.2. Các vùng dữ liệu trong inspector

| Vùng thường gặp | Dùng để làm gì? | Cẩn trọng |
|---|---|---|
| **Query** | Xem request thực sự được gửi, PromQL, timestamps, step và response nếu có | Có thể là request qua proxy Grafana, không phải URL Prometheus trực tiếp |
| **Data** | Xem data frame/series và giá trị ở phía Grafana | Có thể đã chịu transformations; phải xem trạng thái trước/sau transformation và field formatting |
| **Stats** | Đọc thời gian query, số rows/response size hoặc chỉ số sẵn có | Latency không đồng nghĩa CPU server |
| **JSON** | Xem panel JSON, data frame JSON và cấu hình hiển thị | JSON này không luôn là raw Prometheus API response |
| **Errors/notices** | Xem lỗi/notice từ datasource và Grafana | Một số tabs chỉ hiện khi có thông báo |

Ở các phiên bản Grafana hiện hành, **Data tab có thể hiển thị dữ liệu đã qua transformations**; field overrides và value mappings thường không được áp dụng mặc định theo cùng cách. Vì thế khi cần **raw server response**, hãy ưu tiên **Query request/response** và chế độ **trước transformations**, không gọi bất kỳ bảng Data nào là “raw Prometheus” mà chưa kiểm chứng.

### 3.3. Quy trình ghi nhận Query tab

1. Đặt dashboard vào **absolute time range**.
2. Cố định **biến template**: environment, service, cluster, route, data source.
3. Mở panel, ghi **type** của Prometheus query: **Range**, **Instant** hoặc **Both**.
4. Mở Query inspector, chọn **Query** rồi làm mới một lần có kiểm soát.
5. Ghi PromQL **đã nội suy**; không chép bản chứa **$__rate_interval** nguyên văn.
6. Ghi **start/end/step** (range) hoặc **time** (instant), bao gồm units Unix seconds/milliseconds ở từng lớp.
7. Ghi datasource UID, request target/tenant nếu được phép.
8. Xem raw response và warnings/errors (nếu inspector cung cấp).
9. Ghi dữ liệu ở Data tab và danh sách transformations/field options riêng.
10. Không chia sẻ request JSON nếu chứa token hoặc nhãn nhạy cảm; redaction trước khi gửi cho nhóm khác.

### 3.4. Phân biệt Range, Instant và Both

Grafana Prometheus query editor hiện hỗ trợ ba kiểu:

| Type | Ý nghĩa | Đầu ra điển hình |
|---|---|---|
| **Range** | Chạy PromQL nhiều lần ở các timestamps start→end theo step | Matrix/time series |
| **Instant** | Đánh giá PromQL một lần ở mốc mà panel chọn (thường cuối phạm vi) | Một sample mỗi series |
| **Both** | Chạy cả Range và Instant cho cùng biểu thức | Có thể có hai tập dữ liệu/requests |

Nếu panel có Type **Both**, cần kiểm tra **query refId và response nào** thực sự được dùng bởi visualization hoặc expressions. **Đừng so một Instant query ở Prometheus với một mean của Range trong Grafana** rồi gọi là lỗi dữ liệu.

### 3.5. Data tab: xác nhận đâu là giá trị PromQL, đâu là giá trị đã biến đổi

Ví dụ inspector Data hiển thị cột:

~~~text
Time                    Error ratio
2025-01-01T12:00:00Z     0.10
2025-01-01T12:01:00Z     0.05
2025-01-01T12:02:00Z     0.20
~~~

Nếu panel Stat hiển thị **11,67%**, có thể đang dùng **Mean** của ba điểm, không phải Last=20%. Nhưng nếu inspector Data đã qua một transformation **Reduce/Calculate**, các số trong bảng chưa chắc còn tương ứng one-to-one với raw PromQL result.

Cần mở danh sách **Transformations**, vô hiệu hóa tạm **trong bản sao panel/lab** hoặc so chế độ before/after khi inspector hỗ trợ; đừng sửa live production dashboard của người khác chỉ để thử.

### 3.6. Khi Query tab hiển thị request Grafana proxy

Một số Grafana deployments truy vấn thông qua API proxy/backend của Grafana, không phải gọi trực tiếp **http://prometheus:9090/api/v1/query_range** từ browser. JSON có thể bao gồm thông tin query model, refId, datasource UID, intervalMs và các tham số khác.

Khi cần so ở Prometheus, **trích PromQL và thời gian thực thi đã resolved** rồi gửi tới **đúng Prometheus-compatible endpoint phía sau datasource** bằng phương thức được cho phép. Không tự đoán rằng URL frontend **/api/ds/query** có thể thay thế y hệt URL /api/v1/query_range hoặc rằng terminal của bạn có cùng quyền tenant/auth như Grafana.

### 3.7. Xác định nguồn bằng chứng đủ mạnh

Dựa trên mục đích, chọn:

- **Muốn biết Grafana đã hỏi gì:** Query tab và panel query JSON.
- **Muốn biết backend đã trả gì:** response trong Query inspector hoặc gọi API gốc với cùng parameters.
- **Muốn biết Grafana đã biến đổi gì:** Transformations, Expressions, Data before/after.
- **Muốn biết người xem thấy gì:** Stat calculation, field units, value mapping, overrides, thresholds, legend/stacking.

Không có một ảnh chụp màn hình panel nào tự chứng minh cả bốn lớp này đúng.

## 4. $__interval, $__rate_interval, Min step và độ phân giải

### 4.1. Cùng một PromQL trong editor có thể trở thành hai truy vấn khác nhau

Grafana có các biến built-in như:

| Biến | Ý nghĩa | Dùng điển hình |
|---|---|---|
| **$__interval** | Khoảng thời gian Grafana suy ra từ time range và độ rộng/độ phân giải panel, chịu cài đặt step tối thiểu | Cửa sổ gom nhóm cho một số truy vấn, hoặc tham khảo khoảng giữa điểm dữ liệu |
| **$__interval_ms** | $__interval theo milliseconds | Cấu hình tính toán cần đơn vị ms |
| **$__range** | Độ dài của toàn bộ time range | Phân tích dữ liệu theo khoảng đang chọn |
| **$__range_s** | Range length tính bằng giây | Chuyển thành range selector khi phù hợp |
| **$__range_ms** | Range length tính bằng milliseconds | Dùng khi cần đơn vị ms |
| **$__rate_interval** | Cửa sổ dành cho **rate/increase** với Prometheus data source | rate(counter[$__rate_interval]) |

Ví dụ editor:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="production"
  }[$__rate_interval])
)
~~~

Với hai dashboard có **khoảng thời gian, độ rộng, Max data points, Min step** khác nhau, biểu thức có thể được gửi đi như **rate(...[1m])** ở panel này và **rate(...[5m])** ở panel kia. Vì mẫu Counter được lấy trên các cửa sổ khác nhau, kết quả tại cùng T có thể khác nhau **mà không phải bug của Prometheus**.

### 4.2. Công thức $__rate_interval của Grafana

Theo tài liệu Grafana Prometheus datasource hiện hành:

\[
\text{\$__rate_interval} =
\max(\text{\$__interval} + s,\;4s)
\]

trong đó **s** là scrape interval Grafana sử dụng để tính macro: ưu tiên **Min step** đặt riêng cho truy vấn nếu có; nếu không có thì dùng **Scrape interval** ở cấu hình datasource.

Ví dụ **s=15s** và $__interval=30s:

~~~text
$__rate_interval = max(30+15, 4×15)
                 = max(45,60)
                 = 60 giây = 1m
~~~

Ví dụ **s=30s** và $__interval=60s:

~~~text
$__rate_interval = max(60+30, 4×30)
                 = max(90,120)
                 = 120 giây = 2m
~~~

Hệ số 4 được thiết kế để cửa sổ có đủ cơ hội chứa samples khi scrape đều. **Nó không cam kết đủ samples nếu target mất scrape, data stale hoặc datasource cấu hình sai interval**.

### 4.3. Khi Grafana cấu hình scrape interval sai

Giả sử Prometheus scrape thực tế mỗi **60 giây**, nhưng Grafana datasource để mặc định **15 giây**:

~~~text
Grafana giả định s=15s
$__interval=15s
$__rate_interval=max(15+15,4×15)=60s
~~~

Một cửa sổ **[1m]** trên series được scrape mỗi 60 giây có thể chỉ chứa một sample tại một số thời điểm do biên khoảng và jitter, khiến **rate() rỗng**.

Nếu cấu hình s=60s đúng:

~~~text
$__rate_interval=max(15+60,4×60)=240s = 4m
~~~

Phép rate có thêm nhiều cơ hội lấy mẫu và thường ổn định hơn. Nhưng không phải vì tăng window lên 4m mà các samples đã bị mất được khôi phục.

**Cách kiểm chứng:** đọc **Query inspector** để xem interval cuối cùng thật sự được gửi đi; đối chiếu với scrape interval của Prometheus target và configuration datasource. Không chỉ nhìn macro trong editor.

### 4.4. Min step và panel Min interval không giống nhau

Grafana có nhiều ngữ cảnh đặt interval:

- **Min step** trong Prometheus query editor: giới hạn tối thiểu của khoảng bước query và tham gia xác định s trong $__rate_interval theo tài liệu datasource.
- **Panel Min interval / Query options**: ảnh hưởng cách chọn độ phân giải hoặc $__interval, nhưng không nhất thiết thay s theo cùng cách.
- **Max data points**: hướng tới số điểm data tối đa của panel; Grafana điều chỉnh interval/step từ range và kích thước hiển thị.
- **Scrape interval datasource**: giá trị khai báo để Grafana tạo macro; phải tương ứng nguồn metrics thật.

Không coi **step**, **scrape interval**, **rate window** và **rule evaluation interval** là một đại lượng. Chúng liên quan nhưng có chức năng khác.

### 4.5. Width và Max data points có thể thay query khi panel đổi kích thước

Một dashboard được mở trên màn hình rộng và màn hình hẹp có thể chọn $__interval khác nhau. Nếu PromQL dùng **$__rate_interval** thì **cửa sổ rate** cũng có thể đổi, làm số liệu ngắn hạn khác nhau.

Chẳng hạn:

~~~text
Panel A: $__interval = 15s, s=15s -> $__rate_interval = 1m
Panel B: $__interval = 4m, s=15s -> $__rate_interval = 4m15s
~~~

Cùng mốc T và cùng Counter, rate 1m phản ánh biến động ngắn hơn, rate 4m15s làm mượt dài hơn. Muốn kiểm chứng chính xác phải copy **rate window đã được nội suy** và hiểu rủi ro thay cửa sổ khi resize.

### 4.6. Không thay $__rate_interval bằng $__interval khi chưa xét scrape

~~~promql
rate(http_requests_total[$__interval])
~~~

có thể trở thành **rate(...[15s])** trong khi Prometheus scrape mỗi 15 giây. Cửa sổ 15 giây có thể không đủ hai samples để **rate()** tạo giá trị.

Tài liệu Grafana khuyến nghị **$__rate_interval** cho **rate()** và **increase()** trong panel Prometheus. Nếu cần một cửa sổ **cố định đúng với định nghĩa SLI**, ví dụ **rate(...[5m])** của recording/alert rule, hãy giữ cố định và ghi rõ đó là lựa chọn có chủ đích, không hoán đổi macro chỉ để làm số khớp bất kỳ.

### 4.7. Macro chỉ tồn tại trong Grafana

Câu sau không thể chạy nguyên văn trong Prometheus built-in UI:

~~~promql
sum(rate(http_requests_total[$__rate_interval]))
~~~

Prometheus không biết biến Grafana **$__rate_interval**. Muốn tái hiện bằng API, thay bằng giá trị inspector ghi nhận, ví dụ:

~~~promql
sum(rate(http_requests_total[1m]))
~~~

Tương tự, biến custom **$environment** hoặc **$service** phải được thay bằng label matcher đúng. Nếu chạy query chưa nội suy, lỗi cú pháp hoặc “no data” không chứng minh panel nguồn sai.

### 4.8. Phép tính tại điểm cuối vẫn phụ thuộc step

Dù rate window đã cố định là [5m], một Range query có điểm cuối **12:00** còn Instant query ở **12:00:45** sẽ dùng hai cửa sổ năm phút có biên khác nhau:

~~~text
Range last T = 12:00:00 -> đọc Counter trong (11:55:00,12:00:00]
Instant T    = 12:00:45 -> đọc Counter trong (11:55:45,12:00:45]
~~~

Khác biệt có thể đến từ chính dữ liệu và resets trong 45 giây cuối, không chỉ từ macro. Vì thế **khớp PromQL nhưng sai evaluation timestamp vẫn chưa phải cùng một phép thử**.

## 5. Chạy lại truy vấn bằng Prometheus HTTP API tại đúng timestamps

### 5.1. Chọn đúng endpoint theo query type

| Grafana query type | Prometheus HTTP API tương đương | Tham số thời gian |
|---|---|---|
| Instant | **GET/POST /api/v1/query** | **time=T** |
| Range | **GET/POST /api/v1/query_range** | **start, end, step** |
| Both | Có thể cần chạy cả hai | **time** và **start/end/step** |

Các endpoint này trả kết quả PromQL **trước các transformations/field options của Grafana**. Nếu datasource phía sau Grafana là Mimir/Thanos/Prometheus-compatible khác, cần dùng đúng API và quyền truy cập của backend đó; đừng mặc định một Prometheus local bất kỳ là nguồn tương đương.

### 5.2. Ví dụ Instant tại T cố định

Giả sử inspector cho thấy:

~~~text
Backend: http://localhost:9090 (chỉ trong lab)
Type: Instant
PromQL: sum(rate(http_requests_total{job="checkout"}[5m]))
Evaluation T: 2025-01-01T12:02:00Z
~~~

Yêu cầu tương đương:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'time=2025-01-01T12:02:00Z'
~~~

**Đọc data.resultType và data.result**, không chỉ HTTP 200. Nếu kết quả rỗng vì lab không có dữ liệu năm 2025, phải chọn T trong retention rồi cập nhật cả Grafana và curl về cùng T mới.

### 5.3. Ví dụ Range tại ba bước 60 giây

Inspector hiển thị:

~~~text
Type: Range
start = 2025-01-01T12:00:00Z
end   = 2025-01-01T12:02:00Z
step  = 1m
query = sum(rate(http_requests_total{job="checkout"}[5m]))
~~~

Gửi:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=sum(rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'start=2025-01-01T12:00:00Z' \
  --data-urlencode 'end=2025-01-01T12:02:00Z' \
  --data-urlencode 'step=1m'
~~~

Đánh giá ở các mốc 12:00, 12:01, 12:02 khi khoảng chia đều và gồm cả hai đầu. **Đừng tái hiện bằng một instant query ở giờ hiện tại**, vì nó chỉ cung cấp một điểm khác.

### 5.4. Tương đương timestamp ở dạng Unix seconds

Các mốc thời gian trên:

~~~text
2025-01-01T12:00:00Z = 1735732800
2025-01-01T12:01:00Z = 1735732860
2025-01-01T12:02:00Z = 1735732920
~~~

Câu Range tương đương:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=sum(rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'start=1735732800' \
  --data-urlencode 'end=1735732920' \
  --data-urlencode 'step=60'
~~~

Prometheus API thường nhận Unix timestamps **tính bằng giây**, còn một số Grafana JSON fields dùng **milliseconds** như **intervalMs** hoặc epoch milliseconds. Không copy 1735732920000 thành **end** của Prometheus mà bỏ chia 1000.

### 5.5. Đọc JSON output float vector

Nếu một Instant query tại T=1735732920 trả:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {},
        "value": [1735732920, "5"]
      }
    ]
  }
}
~~~

thì **5** là value của expression **sum(rate(...))** tại T (đơn vị requests/giây). **value[0]** là evaluation timestamp của kết quả, không chứng minh raw Counter được scrape đúng giây đó.

Nếu query có **group by(service)**, trường **metric** thường chứa service và những labels còn lại sau aggregation. Không loại nhãn trên giấy khi so response; series identity rất quan trọng.

### 5.6. Đọc JSON output range matrix

Với truy vấn Range ba mốc, output giả định:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {},
        "values": [
          [1735732800, "5"],
          [1735732860, "8"],
          [1735732920, "12"]
        ]
      }
    ]
  }
}
~~~

Dữ liệu chỉ minh họa định dạng. Cùng expression nhưng nếu panel Stat lấy **Mean** trên ba điểm sẽ hiển thị **8,33 requests/s**, không phải **12 requests/s** như instant result ở T cuối.

Cũng không giả định **Data inspector** sẽ trả nguyên matrix JSON: Grafana chuyển đổi sang data frame và có thể áp transformations; khi đối chiếu dùng raw query response và kiểm tra mọi layer.

### 5.7. Giới hạn và warnings phải nhất quán

Các tham số **limit, timeout, lookback_delta** có thể ảnh hưởng response, nhất là khi selector thưa samples. Nếu Grafana/backend đặt cấu hình khác với terminal:

- **lookback_delta** khác → số series hiện diện có thể khác.
- **limit** khác → response có thể bị cắt số output series.
- **timeout** khác → bên này trả error, bên kia trả result.
- **Query backend dedup** khác → số series/values khác.
- **Các headers/tenant context** khác → thực chất là tập dữ liệu khác.

**HTTP 200/status=success** không có nghĩa mọi series mong muốn hiện diện. Đọc **warnings**, **infos** và resultType khi có; phân biệt **empty vector** với sample giá trị 0.

### 5.8. Truy vấn từ terminal có đủ quyền không?

Một dashboard có datasource chạy qua Grafana backend với authentication và tenant headers; terminal người dùng có thể:

- Không truy cập được host nội bộ.
- Không có TLS client certificate hoặc API token.
- Truy cập một gateway khác có tenant mặc định khác.
- Nhìn thấy một Prometheus replica không được HA dedup như nguồn Grafana.

Nếu không thể gọi trực tiếp đúng backend, nên **dùng inspector/query response có quyền** và ghi rõ giới hạn, không “chứng minh sai” bằng kết quả từ một endpoint hoàn toàn khác. Không tự vượt cơ chế kiểm soát quyền truy cập để cho số liệu khớp.

## 6. Xác định chênh lệch ở lớp nào: raw series, PromQL hay Grafana

### 6.1. So từng bậc một

Một quy trình phân tách nguyên nhân:

~~~mermaid
flowchart TD
  A["Panel hiển thị khác dự kiến"] --> B["Khoá T + datasource + variables"]
  B --> C["Lấy query resolved và request trong inspector"]
  C --> D["Tái chạy API cùng T/start,end,step"]
  D --> E{"API raw có khớp inspector response?"}
  E -->|Không| F["Kiểm tra backend, tenant, HA, delay, cache và tham số"]
  E -->|Có| G{"Data frame trước transformations khớp?"}
  G -->|Không| H["Kiểm tra format, data type, response conversion"]
  G -->|Có| I{"Data sau transformations khớp?"}
  I -->|Không| J["Kiểm tra join/filter/calculate/reduce/expressions"]
  I -->|Có| K["Kiểm tra unit, mapping, threshold, stacking, display"]
~~~

Không bỏ qua các bậc trung gian. Nếu dữ liệu API và data frame trước transformations đã khớp, không có lý do sửa histogram buckets hay scrape config chỉ vì Stat panel sai phần trăm.

### 6.2. Raw input trước khi áp aggregation

Ví dụ một panel dùng:

~~~promql
sum by (service) (
  rate(http_requests_total{
    job="checkout",
    environment="production"
  }[5m])
)
~~~

Khi kết quả bất thường, chạy thêm từng mức:

~~~promql
http_requests_total{
  job="checkout",
  environment="production"
}
~~~

~~~promql
rate(http_requests_total{
  job="checkout",
  environment="production"
}[5m])
~~~

~~~promql
sum by (service) (
  rate(http_requests_total{
    job="checkout",
    environment="production"
  }[5m])
)
~~~

Tất cả chạy ở **cùng T**. Kiểm tra **Counter resets**, labels, những series vắng, và số output groups sau sum. Không so raw Counter tổng từ lúc process start với **rate/giây** rồi kết luận panel sai đơn vị.

### 6.3. Nhãn đầu ra là một phần của phép kiểm chứng

Hai query:

~~~promql
sum by (service) (rate(http_requests_total[5m]))
~~~

~~~promql
sum by (service, environment, cluster) (
  rate(http_requests_total[5m])
)
~~~

có thể cho số hoàn toàn khác: query đầu có thể trộn production và staging hoặc nhiều clusters. Không thể kiểm chứng cùng một business metric nếu khác nhãn phân nhóm.

Nếu Grafana variable **$environment** đang chọn nhiều giá trị nhưng curl chỉ lọc production, chúng không cùng dataset. Hãy so raw labelsets và nội dung resolved selector trong inspector.

### 6.4. Khi các series tương ứng không khớp nhau

Một error ratio đúng theo service:

~~~promql
sum by (service) (
  rate(http_requests_total{status_class="5xx"}[5m])
)
/
on(service)
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Nếu tử và mẫu không có các sample phù hợp, kết quả của phép chia vector-vector có thể **vắng** chứ không bằng 0. Nếu PromQL thêm **or vector(0)** hoặc Grafana value mapping hiển thị “0%”, panel có thể che tình trạng thiếu dữ liệu.

Để chẩn đoán, query từng phía và kiểm tra các nhóm service và nhãn identity. Nếu numerator Counter lỗi không sinh ở zero traffic, phải quyết định cơ chế tạo zero hợp lệ theo instrumentation/SLO, không tự điền số 0 cho mọi trường hợp missing.

### 6.5. Counter reset và tốc độ thay đổi theo cửa sổ

Một biểu thức:

~~~promql
rate(http_requests_total[1m])
~~~

và:

~~~promql
rate(http_requests_total[5m])
~~~

sẽ phản ứng khác với traffic spike và restart. Cùng T nhưng **cửa sổ khác** thì kết quả không cần bằng nhau. Phải đọc đúng giá trị macro trong request và không tự thay [1m] bằng [5m] vì cho rằng nó “ổn định hơn”.

**Rate trước sum** để Prometheus xử lý reset theo từng Counter series:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

Không cộng raw Counters từ nhiều instances rồi tính rate trên kết quả đã cộng bằng subquery nếu điều đó làm mất thông tin reset theo instance.

### 6.6. Kết quả bằng 0, null, NaN và “No data” khác nhau

| Trạng thái | Ý nghĩa ở tầng dữ liệu | Panel có thể hiển thị |
|---|---|---|
| Sample float **0** | Có sample, value=0 | 0, 0%, “Healthy” nếu mapping |
| **Empty vector** | Không có series phù hợp tại T | No data hoặc placeholder |
| **NaN** | Giá trị không hữu hạn, ví dụ 0/0 | NaN, No value, hoặc bị lọc |
| **+Inf/-Inf** | Giá trị vô hạn, ví dụ phép chia số 0 | Inf, được formatting đặc biệt |
| **Null trong data frame** | Điểm thiếu sau alignment/join/transform | Gap, connect-null, Last not null |
| **Stale Prometheus series** | Không còn sample hợp lệ cho instant selector | Vắng khỏi result |

Một panel với **No value = 0** chỉ thay cách hiển thị chỗ thiếu, **không sửa raw Prometheus**. Khi kiểm chứng SLO, missing data có thể cần cảnh báo telemetry riêng thay vì hiển thị 0%.

### 6.7. Các mức chính xác khi so số float

Công thức PromQL trả số thực dấu chấm động. Có thể thấy:

~~~text
API value = 0.1999999998
Grafana formatted = 20.0%
~~~

Đây có thể chỉ là khác biệt floating point/formatting. Khi so máy tự động, dùng **ngưỡng sai số tuyệt đối và tương đối** phù hợp nghiệp vụ; với tỷ lệ 0–1 có thể so tolerance cỡ 1e-6 nếu không có yêu cầu chính xác nghiêm ngặt hơn.

Nhưng **không dùng tolerance lớn** để che sai lệch do nhãn, cửa sổ, missing data hoặc các transformation làm đổi 10% thành 20%.

### 6.8. Để định vị lỗi nhanh, thay từng điều kiện một

Một chiến lược có thể kiểm chứng:

1. Giữ T và datasource, dùng raw PromQL trong inspector.
2. Nếu API kết quả khác, so exact request và quyền tenant/HA.
3. Nếu API khớp, so series/labels và data frame trước transforms.
4. Tắt từng transformation **trên bản sao panel** để tìm khối thay đổi giá trị.
5. Nếu data sau transform đã khớp, xem unit/legend/thresholds/overrides.
6. Chỉ sau khi xác định tầng lỗi mới thay query, datasource hoặc config monitoring.

Tránh cùng lúc sửa rate window, selector và format đơn vị: sau đó không thể biết thay đổi nào thực sự khắc phục vấn đề.

## 7. Transformations, Reduce và field options: cùng dữ liệu, khác số hiển thị

### 7.1. Ba dữ liệu cần phân biệt

Một panel có thể có ba tập giá trị khác nhau:

1. **Query result:** samples trả về từ Prometheus API, với timestamps và labels.
2. **Data frame sau Transformations/Expressions:** kết quả join, filter, reduce, calculate, organize fields.
3. **Displayed value:** số được visualization chọn từ data frame, định dạng theo unit/decimals, mappings/thresholds/overrides.

Mục tiêu kiểm chứng không chỉ hỏi “Prometheus trả 0,2 phải không?”, mà còn phải hỏi “Grafana lấy **0,2** ở trường nào, tại **timestamp nào**, đã **tính toán** hay **chỉ đổi đơn vị**?”.

### 7.2. Stat: Last khác Mean

Giả sử một series đã được PromQL trả tại các timestamps:

| UTC time | Error ratio (giá trị 0–1) |
|---|---:|
| 12:00 | 0,10 |
| 12:01 | 0,05 |
| 12:02 | 0,20 |

Các phép Reduce cho kết quả:

| Calculation | Giá trị 0–1 | Hiển thị Percentage (0.0–1.0) |
|---|---:|---:|
| **Last** | 0,20 | **20%** |
| **Mean** | (0,10+0,05+0,20)/3 = 0,116666… | **11,67%** |
| **Min** | 0,05 | **5%** |
| **Max** | 0,20 | **20%** |
| **Sum** | 0,35 | **35%** nhưng không phải tỷ lệ requests toàn kỳ |

Stat panel chọn calculation nào phải được xem trong **Panel options/Value options** hoặc transformations tương ứng. Một **Sum của ba fractions theo thời gian** không đại diện cho tỷ lệ tổng requests trừ khi đã tính numerator và denominator với trọng số đúng.

### 7.3. Last và Last not null khi có data gap

Giả sử time series:

~~~text
12:00  0.10
12:01  0.05
12:02  null
~~~

**Last** (điểm cuối kể cả null) có thể trả null/no value, trong khi **Last not null** trả **0,05**. Kết quả phụ thuộc cách series được biểu diễn sau frame alignment và cài đặt reduce trong phiên bản/panel; kiểm tra calculation thực tế thay vì đoán từ ảnh panel.

Đặt **No value = 0%** hoặc value mapping “No data → Good” có thể làm người xem nhầm telemetry bị mất thành SLO tốt. Đây là lỗi trình bày, không phải sample 0 được Prometheus trả.

### 7.4. Rate trung bình theo thời gian không phải tỷ lệ tổng requests

Giả sử hai cửa sổ có traffic khác nhau:

~~~text
Cửa sổ A: 10 requests, 9 nhanh -> 90% tốt
Cửa sổ B: 1000 requests, 990 nhanh -> 99% tốt
~~~

Trung bình hai fractions:

~~~text
(90% + 99%)/2 = 94,5%
~~~

Tỷ lệ requests tổng hai cửa sổ:

~~~text
(9+990)/(10+1000)=999/1010 ≈ 98,91%
~~~

Nếu dashboard muốn SLO tỷ lệ requests toàn kỳ, phải lấy **tổng good / tổng total** trong cùng kỳ. Không sử dụng **Reduce Mean** của các điểm fraction theo time làm tỷ lệ SLO 30 ngày khi số requests giữa các bước khác nhau.

Trên Prometheus, nếu metric Counter có bucket đúng ngưỡng:

~~~promql
sum(increase(http_request_duration_seconds_bucket{
  le="0.3", environment="production"
}[30d]))
/
sum(increase(http_request_duration_seconds_count{
  environment="production"
}[30d]))
~~~

mới là một công thức dạng tổng good/total trên cả kỳ 30 ngày, nếu backend lưu đủ dữ liệu, instrumentation đúng, resets được xử lý và không thiếu groups.

### 7.5. Transformations có thể thực sự thay dữ liệu

Một số transformation phổ biến:

| Transformation | Thay đổi | Điều phải xác minh |
|---|---|---|
| **Filter data by values** | Loại rows/fields không thỏa điều kiện | Có làm biến mất samples 0 hoặc negatives? |
| **Filter fields by name** | Loại series/fields | Có bỏ bớt routes/instances? |
| **Join by field / Join by time** | Ghép nhiều frames | Join key có đúng T và labels? Có tạo null? |
| **Add field from calculation** | Tạo tỷ lệ, cộng/trừ/nhân/chia fields | Đơn vị, mẫu số, null behavior |
| **Reduce** | Gom time series thành một hoặc vài giá trị | Last, Mean, Min, Max, Total khác nhau |
| **Group by** | Gom/aggregate rows theo trường | Có trộn cluster/tenant không? |
| **Organize fields** | Đổi tên, ẩn, sắp xếp fields | Người dùng có thấy đúng series không? |
| **Labels to fields** | Chuyển labels thành columns | Những labels nào trở thành keys? |

Nếu Query inspector Data đã hiển thị data **sau transformations**, hãy xem chế độ before/after (nếu phiên bản hỗ trợ) hoặc raw response ở tab Query. Chỉ từ transformed data không thể kết luận Prometheus trả đúng giá trị hiển thị.

### 7.6. Join dữ liệu hai query có thể làm sai tỷ lệ

Giả sử query A lấy lỗi theo service:

~~~promql
sum by (service, instance) (
  rate(http_requests_total{status_class="5xx"}[5m])
)
~~~

Query B lấy tất cả requests:

~~~promql
sum by (service, instance) (
  rate(http_requests_total[5m])
)
~~~

Nếu Grafana join chỉ bằng **service**, nhiều instances cùng service sẽ tạo quan hệ không duy nhất. Khi kết quả A/B lệch timestamps, join by time có thể sinh nulls hoặc các hàng không ghép được. Một phép chia ở lớp Grafana có thể khác một phép chia PromQL có **on(service,instance)** rõ ràng.

Để kiểm chứng, so cả **nhãn và timestamps** của từng query A/B trước, xem phép join/Calculate trong Grafana, và đối chiếu một phép PromQL đúng semantics:

~~~promql
sum by (service) (
  rate(http_requests_total{status_class="5xx"}[5m])
)
/
on(service)
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Đây là tỷ lệ lỗi theo **mọi requests trong service**, không phải trung bình per-instance ratios.

### 7.7. Grafana Expressions không đồng nhất với PromQL engine

Một expression kiểu Math trong Grafana có thể tham chiếu query refs như **$A / $B**. Nó được xử lý bởi cơ chế expressions của Grafana và có quy tắc join/labels riêng theo phiên bản, không được giả định giống hệt vector matching **on/ignoring/group_left** của PromQL.

Muốn xác minh phép chia:

1. Chạy A và B độc lập ở cùng thời điểm.
2. Kiểm tra labels, số series và units.
3. Kiểm tra expression và cách Grafana ghép series.
4. Viết một PromQL tương đương chỉ khi labels/aggregation cho phép.
5. So kết quả số **trước** field formatting.

Nếu hai tầng có semantics không giống nhau, ghi rõ lựa chọn nào là định nghĩa SLI chuẩn và điều chỉnh panel theo contract đó.

### 7.8. Field options chỉ định dạng, không sửa Prometheus

Standard options thường gồm:

- **Unit**: seconds, milliseconds, bytes, req/s, percent.
- **Decimals**: số chữ số thập phân khi hiển thị.
- **Display name**: tên series trên panel.
- **Min/Max**: phạm vi gauge/visual scale hoặc tính toán màu tùy visualization.
- **No value**: chữ/số hiển thị khi dữ liệu null/empty.
- **Thresholds**: màu hoặc mức cảnh báo trực quan.
- **Value mappings**: ánh xạ số/range/null sang text/màu.

Các options này thường **không làm Prometheus API đổi sample**, nhưng **làm người xem hiểu khác**. Ví dụ Unit là “bytes” nhưng metric trả “MiB” đã được chia trong PromQL có thể khiến panel tự scale một lần nữa.

### 7.9. Percent 0–1 và Percent 0–100

Một tỷ lệ:

~~~promql
sum(rate(http_requests_total{status_class="5xx"}[5m]))
/
sum(rate(http_requests_total[5m]))
~~~

trả **0,20** cho 20% lỗi. Hai cách hiển thị đúng:

| PromQL output | Grafana Unit | Hiển thị |
|---:|---|---:|
| **0,20** | Percent (0.0–1.0) | **20%** |
| **20** (đã nhân 100) | Percent (0–100) | **20%** |

Nếu output=0,20 nhưng chọn Percent (0–100), panel có thể hiện **0,2%**. Nếu output=20 nhưng chọn Percent (0.0–1.0), panel có thể hiện **2.000%**.

Để kiểm chứng, dùng giá trị thô trong inspector và ghi lại đơn vị/scale **trước khi so số đã format**.

### 7.10. Value mappings và overrides có thể che con số

Ví dụ panel có mapping:

~~~text
0      -> "OK"
1      -> "FAIL"
null   -> "No signal"
~~~

Nếu field thực là **up**, mapping 1 thành FAIL đã đảo ngược ngữ nghĩa scrape. Nếu field là số lỗi, mapping 0 thành OK có thể hợp lý. Không thể đánh giá mapping tách rời định nghĩa metric.

**Field overrides** còn có thể thay unit/decimals chỉ cho một series, kể cả khi standard options của panel đúng. Cần xem overrides cụ thể khi hai series cùng loại có format khác.

### 7.11. Legend và stacking thay đổi cách nhìn

Một panel có thể có:

~~~text
{service="checkout",cluster="vn-a"} = 5 req/s
{service="checkout",cluster="vn-b"} = 8 req/s
~~~

Nếu legend chỉ hiển thị **{{service}}**, cả hai đường cùng tên checkout, rất dễ hiểu lầm chúng là một series. Dùng **{{cluster}}/{{service}}** khi cần phân biệt.

Stacking cộng các chuỗi để vẽ chiều cao tổng; **100% normalized stacking** trình bày phần đóng góp tương đối. Các phép này có thể làm panel trông như hiển thị tổng/percent mà raw PromQL vẫn trả hai values 5 và 8.

Muốn kiểm chứng số thực của từng series, tạm dùng chế độ **không stacking** trên bản sao panel hoặc xem bảng raw values và labels.

### 7.12. Kiểm tra thứ tự transformations

Nhiều transformations có thể được áp dụng theo thứ tự. Ví dụ:

~~~text
A: rate errors
B: rate requests
-> Join by service/time
-> Filter out null rows
-> Add field error_ratio=A/B
-> Reduce Mean
-> Unit Percent
~~~

Nếu **Filter out null** đứng trước việc nhìn missing series, panel có thể âm thầm bỏ qua những phút telemetry mất. Nếu **Reduce Mean** ở cuối, nó tính mean của các bước còn lại, không phải lỗi tổng trên toàn requests.

Khi tìm lỗi, tạm vô hiệu từng transformation **trong bản sao dashboard/panel** và ghi giá trị ở mỗi bước để xác định nơi thay đổi xuất hiện.

## 8. Một ví dụ định lượng: panel 11,67% nhưng Instant 20%

### 8.1. Giả định dữ liệu PromQL đã tính

Một service checkout ở production có ratio lỗi theo thời điểm đánh giá:

| T (UTC) | Rate tất cả requests/s | Rate 5xx/s | Error ratio |
|---|---:|---:|---:|
| 2025-01-01 12:00:00 | 5 | 0,50 | **0,10 = 10%** |
| 2025-01-01 12:01:00 | 5 | 0,25 | **0,05 = 5%** |
| 2025-01-01 12:02:00 | 5 | 1,00 | **0,20 = 20%** |

Các rate values là **kết quả giả định của các phép rate trên Counter** tại mỗi T; không phải sample Counter raw hay dữ liệu thật của một Prometheus. Chúng có thể đại diện cho tình huống rate errors thay đổi theo thời gian.

PromQL chuẩn cho tập scope này:

~~~promql
sum(
  rate(http_requests_total{
    job="checkout",
    environment="production",
    status_class="5xx"
  }[5m])
)
/
sum(
  rate(http_requests_total{
    job="checkout",
    environment="production"
  }[5m])
)
~~~

### 8.2. Cách Grafana Range query thấy ba điểm

Query inspector giả định ghi:

~~~text
type  = Range
start = 1735732800
end   = 1735732920
step  = 60
query = (expression ở mục 8.1, đã resolve)
~~~

Raw Prometheus matrix tương ứng giả định:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {},
        "values": [
          [1735732800, "0.1"],
          [1735732860, "0.05"],
          [1735732920, "0.2"]
        ]
      }
    ]
  }
}
~~~

### 8.3. Vì sao panel có thể hiện 11,67%?

Nếu Stat dùng **Mean** trên ba points:

\[
\text{Mean}=\frac{0{,}10+0{,}05+0{,}20}{3}
=\frac{0{,}35}{3}
\approx0{,}1166667
\]

Với Grafana unit **Percent (0.0–1.0)**, panel hiển thị xấp xỉ **11,67%**.

Nếu dùng **Last** trên series trên, hiển thị **20%**.

Nếu dùng **Max**, cũng là **20%**, nhưng ý nghĩa khác: max của các điểm trên dải, không nhất thiết là giá trị ở thời điểm cuối trong mọi bộ dữ liệu.

### 8.4. Vì sao instant query ra 20%?

Gọi:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(http_requests_total{job="checkout",environment="production",status_class="5xx"}[5m]))/sum(rate(http_requests_total{job="checkout",environment="production"}[5m]))' \
  --data-urlencode 'time=1735732920'
~~~

Với dữ liệu giả định, kết quả:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {"metric": {}, "value": [1735732920, "0.2"]}
    ]
  }
}
~~~

Nó khớp **Last** của range tại cùng T cuối, nhưng không khớp **Mean**. Như vậy đây là vấn đề **định nghĩa số panel đang trình bày**, chưa phải lỗi Prometheus.

### 8.5. Một cách đối chiếu đúng hơn

Nếu mục tiêu của panel là “error ratio tại thời điểm cuối phạm vi”, hãy so **Instant API tại T cuối** với **Last** của range (khi các timestamps thực sự trùng và không có null). Nếu mục tiêu là “trung bình ba điểm sampled ratios”, dùng **Mean** ở Grafana và tính mean trên đúng ba values đã returned, không so với instant tại T cuối.

Nếu mục tiêu là **error ratio trên tất cả requests trong cả khoảng**, các samples time series ratio không đủ để suy ra một tổng có trọng số theo traffic; cần query **numerator và denominator counts/increases** trên đúng khoảng business muốn đánh giá.

### 8.6. Cùng interval nhưng chọn Mean có thể phụ thuộc độ rộng panel

Nếu panel có **step=1m**, ba points nhận được là 0,1;0,05;0,2 → mean 11,67%.

Nếu resize panel hoặc tăng Min step để query range chỉ trả hai points, Mean sẽ được tính trên **hai điểm nhận được**, có thể ra số khác dù dữ liệu nguồn không đổi. Vì vậy không dùng Mean của số điểm do panel resolution quyết định làm SLO ratio chuẩn.

Nếu cần một giá trị không phụ thuộc pixel width, định nghĩa nó trực tiếp bằng PromQL (ví dụ ratio của increase numerator/denominator trên một cửa sổ cố định) hoặc một phép tích phân/trọng số phù hợp mục đích.

### 8.7. Tình huống khác: hai instances, trung bình sai

Ở cùng một T, giả sử:

| Instance | Requests/s | 5xx/s | Ratio riêng |
|---|---:|---:|---:|
| checkout-a | 4 | 0,2 | **5%** |
| checkout-b | 1 | 0,3 | **30%** |

Lấy trung bình hai ratios:

~~~text
(5% + 30%)/2 = 17,5%
~~~

Tỷ lệ thật của toàn bộ requests:

~~~text
(0,2+0,3)/(4+1) = 0,5/5 = 0,10 = 10%
~~~

Nếu panel có một series per instance và Stat hiển thị Mean “theo series”, nó có thể trả **17,5%**; PromQL tổng numerator/denominator trả **10%**. Cần xác định aggregation nào trả lời SLI business, không gọi cả hai là cùng một error rate.

### 8.8. Tổng hợp nguyên nhân của bốn con số

| Số nhìn thấy | Nguồn tính | Ý nghĩa |
|---|---|---|
| **20%** | Instant at 12:02 hoặc Last của Range | Ratio 5m tại T cuối |
| **11,67%** | Mean của ba sampled ratios 12:00–12:02 | Trung bình không trọng số của ba điểm thời gian |
| **17,5%** | Mean của hai instance ratios 5% và 30% | Trung bình không trọng số giữa instances |
| **10%** | Sum(error rates)/sum(total rates) tại dữ liệu instance a/b | Ratio toàn requests, có trọng số traffic |

Không số nào có thể được tuyên bố “đúng duy nhất” nếu chưa xác định **đang hỏi gì, dữ liệu nào, T nào và lớp nào tính toán**.

## 9. Những tình huống dễ gây khác biệt dù truy vấn trông giống nhau

### 9.1. Tập labels khác sau interpolation

Editor hiển thị:

~~~promql
http_requests_total{
  service=~"$service",
  environment="$env"
}
~~~

Một lúc **$service** chọn checkout, lúc khác chọn checkout và payments. Nếu query inspector có:

~~~promql
service=~"checkout|payments"
~~~

nhưng terminal chạy:

~~~promql
service="checkout"
~~~

thì không cùng population. Việc query per service có kết quả khác là điều bình thường.

Với variables nhiều lựa chọn, Grafana có thể dùng regex matching; cần xem giá trị đã nội suy và escaping. Đừng tự thay matcher **=~** bằng **=** khi tái hiện nếu biến gồm nhiều giá trị.

### 9.2. Lỗi unit duration: seconds và milliseconds

Prometheus metric:

~~~promql
http_request_duration_seconds_sum
/
http_request_duration_seconds_count
~~~

trả duration trung bình đơn vị **giây** nếu metric thiết kế đúng. Giá trị API **0,25** tương đương **250 ms**.

Nếu panel chọn unit **milliseconds** trên giá trị vẫn là 0,25 mà không đổi phép tính, việc Grafana format có thể không chuyển thành 250 ms theo kỳ vọng vì unit options thường giả định số đầu vào đã ở đơn vị tương ứng. Cách đúng: chọn unit **seconds** để Grafana tự scale hiển thị khi hỗ trợ, hoặc **nhân 1000 trong PromQL** rồi chọn unit **milliseconds**. Luôn kiểm tra raw value và cách scale thực của plugin/panel.

### 9.3. Counter không được rate trước sum

Đúng:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Khi một instance reset, rate tính trên từng series trước giúp phát hiện/reset Counter. Một phép sum raw Counter trước rồi tính rate trên tổng có thể tạo spikes sai sau restart. Nếu Grafana editor và Prometheus terminal không dùng cùng công thức, so giá trị là vô nghĩa.

### 9.4. Histogram p95, classic bucket và nhãn le

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

với **classic histogram**, cần giữ nhãn **le** để histogram_quantile dựng phân phối. Nếu panel bỏ **le** trong sum nhưng terminal giữ le, kết quả không cùng semantics. Tương tự, Grafana Time series panel có format **Heatmap** xử lý buckets để trực quan hóa; giá trị màu ở một ô không nhất thiết bằng raw cumulative bucket Counter.

### 9.5. Recording rules có evaluation interval khác raw query

~~~promql
service:http_requests:rate5m
~~~

là kết quả đã tính và được ghi tại mỗi rule evaluation. Query raw:

~~~promql
sum by (service) (rate(http_requests_total[5m]))
~~~

tại một T nằm giữa hai lần rule evaluation có thể khác, vì recorded selector chọn sample cũ hơn T trong lookback. Để so đúng, query raw tại đúng **timestamp recorded sample được ghi**, hoặc ghi nhận sự sai lệch cadence được chấp nhận trong dashboard.

### 9.6. Mất series nhưng “0” được format để che dữ liệu

Một service không có metrics vì target biến mất khỏi discovery sẽ làm instant vector có thể rỗng. Nếu panel dùng **No value = 0**, người xem thấy số 0; nếu biến 0 thành nhãn “Healthy”, thậm chí có thể suy ra hệ thống khỏe.

Không coi **value mapping hoặc null fill** là bằng chứng từ Prometheus. Khi một metric bắt buộc phải có, cần giám sát **up**, inventory và missing metric alerts riêng.

### 9.7. HA dedup, federation và remote write lag

Một Grafana datasource truy vấn backend tập trung có thể sử dụng HA dedup và external labels, trong khi terminal query một Prometheus replica local:

- Local có thể chỉ thấy một phần clusters.
- Remote có thể thấy nhiều clusters và nhãn đã thêm qua remote write.
- Nếu replicas chưa được dedup, tổng Counter rate có thể nhân đôi.
- Khi remote write chậm, cùng T có thể thiếu một số recent samples ở remote.
- Backend query cache có thể phục vụ snapshot đã lưu, trong khi local query đọc dữ liệu mới.

Phải kiểm tra **backend, tenant, headers, HA configuration, query cache và độ trễ ingest** trước khi kết luận Grafana tính sai.

### 9.8. Exemplar và annotations

Exemplars có thể bổ sung dấu mốc/trace link trên một biểu đồ nhưng không thay đổi raw sample value của series. Khi query inspector có warnings/infos hoặc plugin gửi nhiều request (ví dụ exemplar query), không lấy nhầm dữ liệu exemplar làm sample chính.

Trên Grafana hiện hành, **Exemplars** không hỗ trợ Instant query type giống Range. Sự khác biệt về dấu chú thích không chứng minh khác biệt của phép tính PromQL.

### 9.9. Time comparison hoặc time shift

Các phiên bản Grafana mới có tính năng **panel time settings/time comparison** để hiển thị dữ liệu hiện tại cạnh thời kỳ trước đó. Nếu panel đang so “tuần trước” với “tuần này”, có thể có hai tập dữ liệu với các timestamp nguồn khác nhau được đặt cạnh nhau cho so sánh trực quan.

Để kiểm chứng, xác định **mỗi đường đang lấy từ mốc thời gian nào**, không mặc định mọi series trong cùng panel đều dùng chung một raw time window. Các UI controls này thay đổi theo phiên bản và gói Grafana; Query inspector vẫn là điểm kiểm chứng request đã thực thi.

## 10. Runbook: panel Grafana khác dữ liệu gốc

### 10.1. Ma trận triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Bằng chứng đầu tiên |
|---|---|---|
| Panel Stat 11,67% nhưng instant 20% | Stat Mean, Instant Last | Stat calculation, query Type |
| Số đổi sau mỗi refresh | Relative “now” | Khóa absolute time và request |
| Hai panel cùng PromQL editor nhưng khác số | Variables hoặc $__rate_interval/step | Query inspector của cả hai |
| Grafana No data nhưng terminal có data | Khác datasource, tenant hoặc time | UID, labels và resolved PromQL |
| Local rỗng, remote có data | Federation hoặc backend khác | External labels, HA dedup |
| Last Range khác Instant | Last T bị căn theo step | So evaluation timestamps |
| 0,2 hiện 0,2% | Unit Percent (0–100) | Raw sample và field options |
| 20 hiện 2.000% | Nhân 100 rồi Percent (0–1) | Query và unit |
| Panel hiện 0 dù API result=[] | No value/mapping/null fill | Raw response, panel options |
| Series biến mất sau transform | Filter/Join/Reduce | Data frame trước/sau |
| Hai clusters chung legend | Display name thiếu cluster | Raw labels |
| Resize panel làm thay giá trị | Macro $__interval/rate window | Request trước/sau resize |
| Ratio biến động sau rollout | Labels, Counter reset, population | Tách numerator và denominator |
| Query p95 khác ở Prometheus | Thiếu le, range window hoặc T | Exact expression |
| Dashboard lệch 7 giờ | UTC và UTC+07 | Unix timestamps |
| Query inspector có warnings/infos | Query engine ghi annotation | Đọc warnings, infos |
| Range query chậm | Step quá mịn, scope rộng | Stats, matched series |

### 10.2. Bước 1 — xác nhận câu hỏi nghiệp vụ

Ví dụ:

~~~text
Metric: http_requests_total
SLI: tỷ lệ HTTP 5xx trên tất cả HTTP requests
Phạm vi: checkout, production, mỗi cluster
Cửa sổ: rate(...[5m]) tại T
Công thức: sum(error rates)/sum(total rates)
Đơn vị raw: 0–1; hiển thị: %
~~~

Nếu panel thật sự muốn **trung bình của các tỷ lệ thời gian**, cần ghi rõ nó khác **tỷ lệ mọi requests trong cả khoảng**. Chọn công thức có ý nghĩa trước khi so số.

### 10.3. Bước 2 — khóa thời gian và kiểm tra panel overrides

Đặt absolute time range, ghi UTC offsets, kiểm tra time shift/time comparison của panel và lấy **actual start/end/step hoặc instant time** trong inspector. Trong một số phiên bản, absolute range ảnh hưởng hiệu lực của panel relative overrides; lấy request đã gửi làm bằng chứng.

### 10.4. Bước 3 — xác nhận nguồn và quyền

Ghi data source UID, endpoint nếu có quyền xem, tenant, environment, cluster, replica labels và HA dedup. Không lấy Prometheus local làm nguồn tương đương nếu dashboard dùng Mimir/Thanos/remote backend hay một tenant khác.

### 10.5. Bước 4 — copy PromQL đã nội suy

Trong Query inspector ghi:

~~~text
Final PromQL after variables and macros
Query Type: Range, Instant hoặc Both
Executed time hoặc start/end/step
Datasource / tenant identity
HTTP errors, warnings/infos
~~~

Ví dụ:

~~~text
Editor:   rate(http_requests_total[$__rate_interval])
Executed: rate(http_requests_total[4m])
~~~

Muốn tái hiện phải dùng **[4m]**, không tự thay bằng [5m] vì thấy giá trị mượt hơn.

### 10.6. Bước 5 — gọi API ở đúng timestamps

Instant:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=2025-01-01T12:02:00Z'
~~~

Range:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'start=2025-01-01T12:00:00Z' \
  --data-urlencode 'end=2025-01-01T12:02:00Z' \
  --data-urlencode 'step=60'
~~~

Các lệnh dùng localhost trong lab. Nếu không thể gọi đúng backend vì quyền truy cập, dùng inspector request/response đã được phép và báo giới hạn, không bypass authentication.

### 10.7. Bước 6 — ghép theo labels và result timestamps

Ví dụ:

~~~text
{service="checkout",cluster="vn-a"} at 1735732920 -> 0.20
{service="checkout",cluster="vn-b"} at 1735732920 -> 0.10
~~~

So labelsets, sample values, timestamps và resultType, không dựa vào thứ tự result array. Raw scrape timestamp có thể khác evaluation result timestamp.

### 10.8. Bước 7 — thử PromQL theo từng tầng

Nếu query:

~~~promql
sum by (service) (rate(http_requests_total{job="checkout"}[5m]))
~~~

có số bất thường, tại cùng T chạy:

~~~promql
http_requests_total{job="checkout"}
~~~

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

~~~promql
sum by (service) (rate(http_requests_total{job="checkout"}[5m]))
~~~

Với ratio, chạy riêng numerator/denominator; kiểm tra scope, missing series, Counter resets và labels.

### 10.9. Bước 8 — xem transformations và calculations

Trong bản sao panel:

1. Xem raw query response và data frame trước transforms.
2. Xem đầu ra sau Join, Filter, Calculate, Reduce theo thứ tự.
3. Ghi data trước field formatting.
4. Xác định Stat dùng Last, Mean, Min, Max, Last not null hay phép khác.
5. So từng phép với tính toán tay.

Nếu 0,10+0,05+0,20 chia 3 là 11,67%, đó là phép Mean đúng với dữ liệu đã cho; có thể sai mục đích nghiệp vụ, nhưng không phải lỗi Prometheus.

### 10.10. Bước 9 — kiểm tra field options

Kiểm tra Percent (0–1)/(0–100), seconds/ms, decimals, No value, mapping, overrides, legend và stacking. Đừng sửa exporter nếu nguồn PromQL đúng mà panel format sai.

### 10.11. Bước 10 — đóng vòng với bằng chứng

Báo cáo điều tra cần có:

- Đại lượng nghiệp vụ, source metrics và phạm vi labels.
- Datasource/tenant và timeframe UTC.
- Exact PromQL, query Type, time/start/end/step.
- Raw response series/value/timestamp và warnings.
- Data frame/transformations, reducer và unit.
- Tầng đầu tiên gây chênh lệch.
- Phép sửa nhỏ nhất, kết quả kiểm tra lại, kế hoạch rollback.

Không sửa dashboard production ngoài quy trình review; dùng canary hoặc bản sao cho phép thử.

## 11. Đối chiếu tự động có kiểm soát

### 11.1. Thông tin đầu vào cần cố định

Một bảng so sánh có thể tái hiện nên ghi:

~~~text
Datasource và tenant: backend thật của Grafana
Final PromQL: biểu thức đã nội suy
Query Type: Range hoặc Instant
Time: T hoặc start/end/step dạng UTC/Unix seconds
Expected labels: danh tính các series
Panel reduction: Last/Mean/Max/...
Display unit: ví dụ Percent (0.0–1.0)
~~~

Nếu thiếu bất cứ thành phần nào, script có thể đang so một biểu thức khác mà không nhận ra.

### 11.2. Ví dụ Python lấy Instant tại T cố định

Đây là mã **minh họa** chạy tại lab có quyền truy cập, không thực thi trong quy trình soạn bài:

~~~python
import math
import requests

base_url = "http://localhost:9090"
query = (
    'sum(rate(http_requests_total{job="checkout",'
    'environment="production",status_class="5xx"}[5m]))'
    '/'
    'sum(rate(http_requests_total{job="checkout",'
    'environment="production"}[5m]))'
)
time = "2025-01-01T12:02:00Z"

res = requests.get(
    base_url + "/api/v1/query",
    params={"query": query, "time": time, "timeout": "10s"},
    timeout=12,
)
res.raise_for_status()
body = res.json()

if body.get("status") != "success":
    raise RuntimeError(body.get("error", "query failed"))
if body.get("data", {}).get("resultType") != "vector":
    raise TypeError("Expected vector")

for warning in body.get("warnings", []):
    print("warning:", warning)
for info in body.get("infos", []):
    print("info:", info)

results = body["data"]["result"]
if not results:
    print("NO_DATA")
else:
    for item in results:
        labels = item.get("metric", {})
        if "value" not in item:
            print("Histogram or unsupported sample:", labels)
            continue
        ts, value_text = item["value"]
        value = float(value_text)
        if math.isfinite(value):
            print(labels, ts, value)
        else:
            print(labels, ts, "non-finite", value_text)
~~~

Khi không có dữ liệu lịch sử năm 2025 trong lab, **NO_DATA** là kết quả có thể dự đoán. Để kiểm chứng production, cần copy đúng T từ inspector và dùng datasource/tenant hợp lệ. Không coi local Prometheus mặc định là backend Grafana.

### 11.3. Ví dụ Python lấy Range tại start/end/step

~~~python
import requests

base = "http://localhost:9090"
query = 'sum(rate(http_requests_total{job="checkout"}[5m]))'

r = requests.get(
    base + "/api/v1/query_range",
    params={
        "query": query,
        "start": 1735732800,
        "end": 1735732920,
        "step": 60,
    },
    timeout=12,
)
r.raise_for_status()

payload = r.json()
if payload.get("status") != "success":
    raise RuntimeError(payload.get("error", "Range query failed"))
if payload["data"]["resultType"] != "matrix":
    raise TypeError("Expected matrix result")

for series in payload["data"]["result"]:
    labels = series.get("metric", {})
    for ts, text_value in series.get("values", []):
        print(labels, ts, float(text_value))
~~~

Muốn so với Instant at T cuối, lấy **đúng timestamp của điểm cuối thực sự** trong Range response và query lại Instant tại mốc đó. Không mặc định endpoint always trả điểm cuối đúng giờ người dùng chọn nếu Grafana đã căn step.

**Giới hạn:** script chỉ đọc các float samples. Native histograms cần xử lý **histograms** (matrix) hoặc **histogram** (vector). Nếu có NaN/Inf, thêm logic cho các giá trị không hữu hạn.

### 11.4. Ghép kết quả theo labels, không theo thứ tự

Khi so data, khóa logic nên gồm:

~~~text
Series identity = metric name và toàn bộ labels còn sau PromQL
Point identity = series identity + evaluation timestamp
Comparison = cùng sample type và numeric value theo tolerance
~~~

Thứ tự các phần tử result trong API không phải hợp đồng xếp hạng. Nếu một bên thiếu cluster label hoặc thay nhãn instance do relabeling, cần xác định đây có còn là cùng danh tính series hay không.

### 11.5. Tolerance số thực và trạng thái dữ liệu thiếu

Một phép so float có thể dùng:

~~~text
abs(a-b) <= abs_tol + rel_tol * max(abs(a),abs(b))
~~~

Ví dụ abs_tol=rel_tol=1e-6 chỉ minh họa cho ratio 0–1 thông thường. Nhưng:

~~~text
NO_DATA != 0
NaN != 0
+Inf != số hữu hạn
timestamps khác nhau != cùng điểm dữ liệu
labels khác != chắc chắn cùng metric semantics
~~~

Không dùng một tolerance lớn để lờ đi sai biệt 20% và 11,67%; đó thường là khác phép reduce, không phải rounding.

### 11.6. PowerShell gửi form POST

~~~powershell
$params = @{
  Uri = 'http://localhost:9090/api/v1/query'
  Method = 'Post'
  ContentType = 'application/x-www-form-urlencoded'
  Body = @{
    query = 'sum(rate(http_requests_total{job="checkout"}[5m]))'
    time = '2025-01-01T12:02:00Z'
  }
}

$response = Invoke-RestMethod @params
$response.status
$response.data.resultType
$response.data.result
~~~

Nếu dùng Windows PowerShell với curl, có thể cần gọi **curl.exe** thay vì alias curl. Không đưa access token hoặc dữ liệu nhạy cảm vào script công khai.

### 11.7. Bảo vệ backend khi xác minh

Một truy vấn rộng với hàng trăm nghìn series và step 1 giây có thể làm Prometheus tốn CPU/RAM đáng kể. Nên:

- Thu hẹp labels và absolute time range.
- Tránh retry vô hạn lỗi 503/timeout.
- Dùng query timeout/client timeout, giới hạn concurrency.
- Không chạy cùng query nặng hàng nghìn lần để chứng minh một điểm.
- Giữ quyền tenant và TLS/auth theo quy trình công ty.
- Loại bỏ credentials/PII khi lưu report.
- Không dùng endpoint khác quyền để giả vờ kết quả tương đương.

Mục đích là **kiểm chứng dữ liệu** mà không gây sự cố cho chính hệ thống monitoring.

## 12. Lab: chứng minh panel hiển thị khác dữ liệu gốc vì đâu

### 12.1. Mục tiêu và điều kiện

Lab sử dụng dữ liệu mô phỏng, không yêu cầu sửa Prometheus thật. Nếu muốn thực hiện bằng Grafana, chỉ dùng **dashboard bản sao trong môi trường lab hoặc hệ thống mà bạn có quyền**.

Mục tiêu là xác minh sáu dạng sai khác: **Mean/Last**, Percent unit, T không khớp, cửa sổ rate không khớp, missing data và aggregation thiếu trọng số theo traffic.

### 12.2. Bộ dữ liệu giả định A — ba mốc thời gian

| UTC timestamp | Requests/s | Errors/s | Error fraction |
|---|---:|---:|---:|
| 2025-01-01 12:00 | 5 | 0,50 | 0,10 |
| 2025-01-01 12:01 | 5 | 0,25 | 0,05 |
| 2025-01-01 12:02 | 5 | 1,00 | 0,20 |

Các rates đã được tính theo một query window tương ứng, không phải raw Counter values. Để kiểm thử trên Prometheus thật, cần metrics có nhãn và sample history phù hợp; không kỳ vọng mọi Prometheus tự có bộ dữ liệu này.

### 12.3. Bài A — Stat Mean

Giả sử Grafana query Type **Range**, trả ba points và Stat calculation **Mean**.

~~~text
Mean = (0,10 + 0,05 + 0,20)/3
     = 0,116666...
     = 11,67% nếu unit Percent (0.0–1.0)
~~~

Nếu dashboard hiện 11,67%, đó là kết quả của Mean trên ba points, không phải error ratio tại T cuối.

### 12.4. Bài B — Stat Last

Giữ nguyên range/PromQL và đổi calculation sang **Last** trong **bản sao panel**:

~~~text
Last = 0,20 = 20%
~~~

Nếu Instant query tại **2025-01-01T12:02:00Z** trả 0,20 thì Last và Instant khớp ở ví dụ này. Nếu có null tại điểm cuối hoặc Grafana căn step khác, phải xác nhận last datapoint thực sự được dùng.

### 12.5. Bài C — chọn sai Percent unit

Raw ratio vẫn là **0,20**, nhưng đổi Unit thành **Percent (0–100)**.

~~~text
Input value = 0,20
Display     = 0,2%
~~~

Để hiển thị 20%, chọn **Percent (0.0–1.0)**. Hoặc nếu query đã nhân 100 và trả 20, dùng **Percent (0–100)**. Sai unit không làm Prometheus trả sai số.

### 12.6. Bài D — instant query sai mốc

Nếu inspector ghi Range cuối **12:02** nhưng terminal chạy Instant ở **12:01**, kết quả kỳ vọng theo bảng là **5%**, không phải 20%.

Yêu cầu lab:

1. Đọc **actual last timestamp** từ matrix result.
2. Chạy Instant với **time** bằng chính mốc đó.
3. Chỉ so value sau khi timestamps khớp.
4. Ghi một sự sai khác nếu dữ liệu đến muộn hoặc backend khác nhau.

### 12.7. Bài E — khác cửa sổ rate

Editor:

~~~promql
rate(http_requests_total[$__rate_interval])
~~~

Inspector resolved thành:

~~~promql
rate(http_requests_total[2m])
~~~

Terminal không được tự dùng:

~~~promql
rate(http_requests_total[5m])
~~~

rồi gọi là cùng biểu thức. Lab yêu cầu ghi **scrape interval**, **Min step** và **$__interval**, xác minh công thức macro rồi chạy exact **[2m]**. Sau đó có thể so [5m] như một thí nghiệm riêng về smoothing.

### 12.8. Bài F — No data bị hiển thị như 0

Giả sử Prometheus trả **result=[]** ở T vì target mất scrape, nhưng panel đặt **No value = 0** và value mapping 0 thành “Healthy”.

Hãy:

- Xem Query inspector raw response.
- Xác nhận không có sample value=0.
- Tìm mapping/no-value/transform tạo hiển thị.
- Kiểm tra **up**, stale và expected target inventory.
- Đề xuất hiển thị **No data** hoặc cảnh báo telemetry khi không có dữ liệu bắt buộc.

Không dùng **or vector(0)** hoặc kéo lookback thật dài chỉ để giấu sự cố telemetry.

### 12.9. Bộ dữ liệu giả định B — hai instances

| Instance | Requests/s | 5xx/s | Error ratio |
|---|---:|---:|---:|
| checkout-a | 4 | 0,2 | 5% |
| checkout-b | 1 | 0,3 | 30% |

Mean(per-instance ratios):

~~~text
(5% + 30%)/2 = 17,5%
~~~

Tổng errors/tổng requests:

~~~text
(0,2+0,3)/(4+1) = 0,5/5 = 10%
~~~

Một Grafana transformation Mean trên ratios có thể hiện **17,5%**. Nhưng nếu SLI được định nghĩa là **tỷ lệ mọi requests lỗi** thì giá trị chính xác là **10%**. Cần sum numerator/denominator trước khi chia.

### 12.10. Bài G — hai clusters cùng service

Giả sử:

~~~text
{cluster="vn-a",service="checkout"} -> 10 req/s
{cluster="vn-b",service="checkout"} -> 20 req/s
~~~

PromQL:

~~~promql
sum by(service) (rate(http_requests_total[5m]))
~~~

trả **30 req/s** nếu metric input đúng như mô tả. Nếu muốn tách theo cluster:

~~~promql
sum by(cluster,service) (rate(http_requests_total[5m]))
~~~

chỉ hợp lệ khi label cluster tồn tại đúng trên source. Kiểm tra legend có phân biệt cluster hay không; hai series cùng tên checkout có thể làm người xem nhầm.

### 12.11. Bài H — dashboard có datasource remote

Grafana kết nối một Prometheus-compatible backend tập trung, nhưng bạn chỉ có quyền query local Prometheus.

Cách làm đúng: xác minh Query inspector request/response, datasource UID, transformations và các mốc UTC trong phạm vi được phép, rồi ghi **giới hạn của việc chưa có kết quả độc lập từ cùng backend**. Không tự giả định local Prometheus và remote backend có cùng data/HA dedup.

### 12.12. Bài I — kiểm tra thật trong môi trường được cấp quyền

Thứ tự thực hiện:

1. Chọn một panel dashboard bản sao và một Prometheus datasource có quyền đọc.
2. Đặt một **absolute time range** còn trong retention.
3. Chọn environment/service/cluster cố định, ghi các variable values.
4. Mở Query inspector, đọc exact **PromQL sau nội suy** và Type.
5. Ghi time hoặc start/end/step, datasource identity và raw response.
6. Truy vấn cùng expression bằng **/query** hoặc **/query_range** trên đúng backend.
7. Đối chiếu từng labelset và timestamp; xem warnings/infos.
8. Kiểm tra Data frame **trước transformations**, rồi sau từng step.
9. Kiểm tra **Last/Mean/Last not null** và unit/overrides/mappings.
10. Nếu có khác biệt, phân loại theo tầng và chỉ thay một yếu tố trong bản sao panel.
11. Đối chiếu lại raw/visual và viết kết luận kèm timestamps.
12. Không để lại dashboard production bị sửa nếu chưa được review.

### 12.13. Tiêu chí đạt lab

Người học phải giải thích được:

- Tại sao **11,67%** và **20%** cùng xuất hiện với một tập points.
- Tại sao raw **0,20** có thể bị trình bày thành **0,2%**.
- Vì sao Instant tại **12:01** không thể so trực tiếp với Last tại **12:02**.
- Vì sao rate([2m]) khác rate([5m]) dù cùng Counter.
- Vì sao **result=[]** không được coi là sample **0**.
- Vì sao error ratio toàn requests là **10%**, không phải mean 17,5% của hai instances.
- Vì sao phải giữ tenant/cluster và dùng đúng datasource khi so sánh.
- Cách ghi lại **đầy đủ bằng chứng** để kỹ sư khác lặp lại phép kiểm chứng.

## 13. Bài tập kiểm chứng và câu hỏi tình huống có đáp án

### 13.1. Bài 1 — cùng một PromQL, nhưng hai lần mở dashboard

**Đề:** một panel dùng thời gian tương đối **now-5m → now**, được xem lúc 12:00 và chạy lại lúc 12:03. Hai lần đều có cùng editor PromQL. Có bắt buộc trả cùng giá trị không?

**Đáp án:** Không. Evaluation timestamps và cửa sổ dữ liệu đã dịch theo “now”; nếu panel dùng $__rate_interval, các tham số còn có thể thay theo bước/độ phân giải. Để so đúng, khóa absolute range rồi kiểm tra request thực tế ở inspector.

### 13.2. Bài 2 — đổi timezone nhưng không đổi epoch

**Đề:** 12:00 UTC cùng 19:00 Asia/Ho_Chi_Minh. Người xem đổi timezone hiển thị từ UTC sang GMT+7 nhưng giữ nguyên absolute epoch. Data values có cần thay đổi không?

**Đáp án:** Không chỉ vì đổi timezone hiển thị. Absolute epoch của time range không đổi; cách ghi nhãn thời gian thay đổi. Nếu người dùng nhập lại giờ không có offset, có thể vô tình chọn epoch khác và lúc đó data thay đổi.

### 13.3. Bài 3 — tính $__rate_interval

**Đề:** $__interval=45s và scrape interval s=30s trong Grafana Prometheus datasource. Tính rate window.

**Đáp án:**

~~~text
max(45+30, 4×30)
= max(75,120)
= 120 giây
= 2m
~~~

Phải kiểm tra per-query Min step có ghi đè s hay không trước khi kết luận cấu hình thực.

### 13.4. Bài 4 — cấu hình scrape interval bị lệch

**Đề:** Prometheus scrape thật 60s, datasource Grafana giả định 15s và $__interval=15s. Giá trị macro được tính là bao nhiêu? Nếu s đúng là 60s thì bao nhiêu?

**Đáp án:**

~~~text
s=15s: max(15+15, 4×15) = 60s
s=60s: max(15+60, 4×60) = 240s
~~~

Range 60s có thể thiếu đủ samples cho rate trên nguồn scrape 60s. Nên đặt scrape interval đúng hoặc Min step phù hợp, rồi xem query resolved trong inspector; không tự đổ lỗi cho PromQL.

### 13.5. Bài 5 — step alignment

**Đề:** panel được chọn end=12:02:45 nhưng Range response có last timestamp=12:02:00. Một kỹ sư chạy Instant tại 12:02:45 và thấy giá trị khác. Có phải dữ liệu sai?

**Đáp án:** Chưa đủ bằng chứng. Last range point được đánh giá 45 giây trước Instant. Phải chạy Instant tại 12:02:00, hoặc chạy Range có các mốc thực sự đồng nhất, rồi mới so cùng expression và backend.

### 13.6. Bài 6 — số bước của range query

**Đề:** start=12:00, end=12:02, step=60s. Có bao nhiêu điểm đánh giá tối đa khi chuỗi luôn hiện diện?

**Đáp án:** Ba: 12:00, 12:01, 12:02. Mỗi mốc lại đánh giá expression riêng. Một expression dùng rate([5m]) không chuyển thành “chỉ tính một lần rate cho toàn dải”.

### 13.7. Bài 7 — Stat Mean và Last

**Đề:** Range values ở 12:00,12:01,12:02 lần lượt 0,10;0,05;0,20. Tính Mean và Last.

**Đáp án:**

~~~text
Mean = (0,10+0,05+0,20)/3 ≈ 0,116667 -> 11,67%
Last = 0,20 -> 20%
~~~

Hai kết quả có semantics khác nhau. Một Instant tại T=12:02 có thể khớp Last khi các điều kiện khác giống và không có trường hợp null/missing.

### 13.8. Bài 8 — unit bị đặt sai

**Đề:** API trả ratio=0,25. Nếu panel dùng Percent (0–100), nó hiển thị bao nhiêu? Cách đúng để hiện 25%?

**Đáp án:** Có thể hiển thị **0,25%**. Muốn **25%**, chọn **Percent (0.0–1.0)** cho raw 0,25; hoặc nhân PromQL với 100 để trả 25 và dùng **Percent (0–100)**.

### 13.9. Bài 9 — null và Last not null

**Đề:** frame có [0,10, 0,05, null]. Last và Last not null có thể khác thế nào?

**Đáp án:** Last có thể lấy null cuối, hiển thị No value; Last not null lấy **0,05**. Cần xem calculation thực trong panel, không suy đoán panel tự hiểu null là 0.

### 13.10. Bài 10 — có dữ liệu 0 hay không có dữ liệu?

**Đề:** Prometheus trả result=[] nhưng panel hiển thị 0 vì **No value=0**. Có bằng chứng metric thật bằng 0 tại T không?

**Đáp án:** Không. Đây là placeholder trên lớp visualization. Kiểm tra scrape, raw selector, lookback/staleness và expected targets trước khi quyết định có cần telemetry alert.

### 13.11. Bài 11 — mean ratios giữa instances

**Đề:** A có 4 req/s, 0,2 errors/s; B có 1 req/s, 0,3 errors/s. Tỷ lệ lỗi toàn requests và trung bình tỷ lệ từng instance khác nhau thế nào?

**Đáp án:**

~~~text
A = 0,2/4 = 5%
B = 0,3/1 = 30%
Avg instance ratios = (5+30)/2 = 17,5%
All requests ratio = (0,2+0,3)/(4+1)=10%
~~~

Nếu SLI định nghĩa phần request lỗi trong mọi requests, phải dùng **10%**.

### 13.12. Bài 12 — range query và instant query cùng expression

**Đề:** hai query cùng expression rate(http_requests_total[5m]), nhưng một là Range (start, end, step), một là Instant time=T. Chúng có luôn trả cùng resultType không?

**Đáp án:** Không. Range thường trả **matrix** nhiều timestamps; Instant với expression trên trả **vector** một timestamp. So numeric ở đúng T sau khi ghép labels và xác nhận last Range timestamp=T.

### 13.13. Bài 13 — variable multi-value

**Đề:** Grafana resolved **service=~"checkout|payments"**, terminal tự đổi thành **service="checkout"** và nhận số khác. Có đủ để nói Grafana sai?

**Đáp án:** Không, vì terminal đã chọn population khác. Tái hiện chính selector sau nội suy; không tự đổi regex thành exact match.

### 13.14. Bài 14 — metric được ghi từ recording rule

**Đề:** rule chạy mỗi 60s, raw scrape 15s. Instant query tại 12:02:40 đọc recorded rate; raw rate trực tiếp tại 12:02:40 khác. Vì sao?

**Đáp án:** Recorded metric có thể lấy sample của lần rule evaluation trước, trong khi raw expression tính tại T=12:02:40 và có samples mới hơn. Kiểm tra **timestamp(recorded_metric)** và query raw tại mốc recorded sample để so, đồng thời xem rule failures/missed iterations.

### 13.15. Bài 15 — HA replicas và double-count

**Đề:** backend chứa cùng một Counter được scrape hai lần bởi HA replicas chưa dedup. Có thể dùng sum without(replica) để thay dedup không?

**Đáp án:** Không. Nó cộng các bản dữ liệu, có thể double-count. Cần cấu hình HA dedup ở tầng backend phù hợp và hiểu các nhãn replica; so đúng nguồn backend với Grafana trước.

### 13.16. Bài 16 — Grafana legend trùng tên

**Đề:** hai series có labels khác cluster nhưng Grafana legend chỉ hiện checkout. Chúng có chắc cùng một series không?

**Đáp án:** Không. Xem full metric labels trong inspector. Dùng legend **{{cluster}}/{{service}}** nếu cần phân biệt; thay legend không đổi underlying values.

### 13.17. Bài 17 — màu đỏ không có nghĩa data đã sai

**Đề:** API trả latency=0,25 giây; panel hiển thị 250ms và màu đỏ. Có phải giá trị API đã bị đổi?

**Đáp án:** Không nhất thiết. Đổi từ giây sang ms là formatting/unit scale có thể hợp lệ; màu đỏ có thể do threshold. Kiểm tra raw value, unit, thresholds và việc có phép nhân 1000 lặp lại không.

### 13.18. Bài 18 — Panel Query inspector Data có phải raw API?

**Đề:** Data tab hiển thị một field ratio sau phép join và reduce. Có thể trích nó và khẳng định đây là raw Prometheus result không?

**Đáp án:** Không. Data có thể đã chịu transformations. Cần xem **Query request/response** hoặc chế độ data trước transformations, cùng các configs trong panel. Không gọi một data frame đã transformed là “raw PromQL”.

### 13.19. Bài 19 — muốn snapshot cùng thời điểm

**Đề:** ba panel dùng “now”, nhưng làm mới lệch nhau 10 giây. Cần làm gì để xác minh đồng thời?

**Đáp án:** Chọn một **absolute T** và sử dụng nó cho tất cả các query tương đương, ghi datasource, labels, resolved expression. Nếu kiểm chứng nhiều mốc, giữ cùng start/end/step. Không dựa vào việc các panels nằm trên cùng dashboard là đã có chung evaluation T.

### 13.20. Bài 20 — quyền truy cập backend

**Đề:** bạn thấy dữ liệu Grafana nhưng không có quyền trực tiếp tới remote Prometheus API. Có nên lấy token khác để chạy curl “cho nhanh” không?

**Đáp án:** Không. Dùng các dữ liệu inspector/Explore được cấp phép, báo rõ giới hạn của việc chưa kiểm chứng trực tiếp cùng backend, hoặc đề nghị người có quyền thích hợp thực hiện một phép kiểm tra được phê duyệt. Không bypass auth.

### 13.21. Bài 21 — high cardinality và limit

**Đề:** một Range query trên 500.000 series trả chậm. Thêm API **limit=100** có đảm bảo chỉ đọc 100 series không?

**Đáp án:** Không. Limit thường giới hạn **số output series được trả**, không phải đầu vào query engine phải scan. Cần thu hẹp selectors, điều chỉnh step/range, tổng hợp sớm phù hợp và đo query cost.

### 13.22. Bài 22 — chọn test đúng cho SLO

**Đề:** panel SLO một ngày được tính Mean của các ratios 5 phút với traffic khác nhau, trong khi PromQL tại cuối ngày trả một error ratio 5 phút. Hai số có thể dùng thay nhau không?

**Đáp án:** Không. Cả hai đều không mặc nhiên là ratio tổng requests trong một ngày. Muốn SLO ngày, tính **số good/total hoặc error/total trên cùng toàn bộ ngày**, với dữ liệu retention đủ và đúng population; không dùng Mean của các tỷ lệ từng bước nếu traffic không đều.

### 13.23. Tiêu chí hoàn thành bài tập

Người học đạt yêu cầu khi xác định đúng phạm vi và mốc thời gian, tính lại ít nhất các giá trị **11,67%, 20%, 17,5%, 10%**, giải thích được các trường hợp empty/0/null, đọc Query inspector và tái chạy Prometheus API cùng T, đồng thời có thể chỉ rõ tầng tạo ra sai lệch trên một panel cụ thể.

## 14. Checklist nghiệm thu trước khi dùng panel cho vận hành và SLO

### 14.1. Kiểm tra định nghĩa dữ liệu

- [ ] Có mô tả rõ **đại lượng nghiệp vụ**: requests/s, error ratio, latency p95 hay SLO fraction?
- [ ] Với Counter, có sử dụng **rate/increase** hợp lý và rate trước sum?
- [ ] Với tỷ lệ, đã tổng hợp **numerator và denominator riêng rồi chia** khi muốn tỷ lệ trên toàn requests?
- [ ] Có xác minh trạng thái zero traffic/denominator=0 và missing metrics?
- [ ] Có xác minh histogram classic cần nhãn **le** khi dùng histogram_quantile?
- [ ] Có kiểm tra đơn vị nguồn từ tên metric: seconds, bytes, seconds_total, v.v.?
- [ ] Có kiểm tra label cardinality, route templates và tránh PII/raw URL?
- [ ] Có giữ nhãn tenant, cluster, environment, namespace khi cần cách ly data?
- [ ] Nếu dùng recording rule, có ghi interval/label grouping và tính phù hợp của dữ liệu tại T?

### 14.2. Kiểm tra Grafana và Query inspector

- [ ] Đã chọn đúng **datasource UID/backend và tenant**?
- [ ] Đã khóa **absolute time range** khi cần một phép đối chiếu tái hiện?
- [ ] Đã ghi timezone và panel **time shift/time comparison/overrides** thực sự có hiệu lực?
- [ ] Đã kiểm tra **Query Type** Range, Instant hay Both?
- [ ] Đã lấy **PromQL resolved**, không chỉ chép chuỗi editor còn variables?
- [ ] Đã ghi **time** hoặc **start/end/step** thực tế, kể cả step alignment?
- [ ] Đã xem **$__interval**, **$__rate_interval**, Min step, Max data points?
- [ ] Scrape interval khai báo trong Grafana có khớp interval thực của nguồn?
- [ ] Đã kiểm tra query inspector **Query** request/response và **Stats** nếu query chậm?
- [ ] Đã phân biệt inspector **Data sau transformation** với raw Prometheus API?
- [ ] Đã xem warnings, infos, notices hoặc errors có ảnh hưởng tới data?

### 14.3. Kiểm tra phép đối chiếu từ Prometheus

- [ ] Đã chạy đúng **/api/v1/query** cho Instant hoặc **/api/v1/query_range** cho Range?
- [ ] Có đúng **cùng backend**, cùng các nhãn selector và context HA dedup không?
- [ ] Đã match kết quả bằng **series labels + timestamp**, không bằng vị trí trong array?
- [ ] Có phân biệt **result timestamp** và **raw scrape timestamp**?
- [ ] Nếu khác ở mốc cuối, đã so last Range timestamp với instant **time**?
- [ ] Nếu khác rate, có chắc hai bên dùng **cùng window**?
- [ ] Có phân biệt API_ERROR, NO_DATA, SAMPLE_ZERO, NaN và Inf?
- [ ] Có kiểm tra target discovery, **up**, stale và khả năng dữ liệu đến muộn?
- [ ] Có ghi kết quả raw và sai số số thực phù hợp ngữ nghĩa metric?

### 14.4. Kiểm tra Transformations và hiển thị

- [ ] Có liệt kê toàn bộ **Transformations/Expressions** theo thứ tự?
- [ ] Đã xem trước/sau Join, Filter, Calculate và Reduce?
- [ ] Có kiểm tra keys khi join nhiều frames theo time/service/cluster?
- [ ] Stat chọn **Last/Mean/Last not null/Max** đúng mục đích nghiệp vụ?
- [ ] Nếu là SLO nhiều cửa sổ, có tránh **Mean không trọng số** của ratios?
- [ ] Unit **Percent (0–1)** hay **Percent (0–100)** khớp raw value?
- [ ] Duration source seconds có được hiển thị ms đúng mà không nhân 1000 hai lần?
- [ ] Có kiểm tra **No value**, value mappings, thresholds và field overrides?
- [ ] Legend có đủ nhãn phân biệt series, tránh hai clusters cùng tên?
- [ ] Nếu dùng stacking/normalized stacking, đã xác định số nào là raw và số nào là hình vẽ cộng dồn?

### 14.5. Kiểm tra vận hành và thay đổi production

- [ ] Có bản sao/canary khi cần thay đổi cấu hình panel?
- [ ] Có chọn một nguyên nhân được chứng minh trước khi sửa?
- [ ] Có so lại panel với raw API tại **cùng T** sau khi sửa?
- [ ] Có kiểm tra những panels khác dùng chung template variables không?
- [ ] Có giữ kết quả làm bằng chứng nhưng loại token, PII và headers nhạy cảm?
- [ ] Có tôn trọng TLS/auth/tenant isolation, không truy cập trái phép backend?
- [ ] Có tránh query scope quá rộng, refresh quá dày và retry vô hạn?
- [ ] Có xem lại alerting/recording rule cadence nếu dashboard dùng để điều tra một incident?
- [ ] Có tài liệu rollback, reviewer và chủ sở hữu dashboard/SLI?
- [ ] Không dùng “zero fill” hoặc kéo lookback vô lý để che telemetry mất?

### 14.6. Mẫu biên bản đối chiếu dùng trong incident

Có thể điền bằng thông tin đã khử nhạy cảm:

~~~text
INCIDENT/CASE:
  Mô tả: Grafana hiển thị ...; Prometheus direct query hiển thị ...
  Chỉ số nghiệp vụ: ...
  Prometheus metric family: ...
  Datasource UID/backend/tenant: ...
  Grafana version/plugin: ...
  Time picker: ... (absolute UTC)
  Panel time settings/shift: ...
  Executed PromQL: ...
  Query Type: Instant / Range / Both
  Actual instant time: ...
  Actual start/end/step: ...
  Resolved $__rate_interval: ...
  Raw result labels + timestamps + values: ...
  Query warnings/errors: ...
  Transformations/Expressions: ...
  Calculation: Last / Mean / ...
  Units, mappings, overrides: ...
  Difference appears first at: ...
  Root cause: ...
  Fix and rollback: ...
  Verification after fix: ...
~~~

Một biên bản như vậy hữu ích hơn chỉ ghi “Grafana khác Prometheus 10%” vì nó cho phép người khác **tái chạy đúng phép tính ở cùng bối cảnh**.

## 15. Tổng kết và tài liệu tham khảo chính thức

### 15.1. Mười điểm cần ghi nhớ

1. **Bắt đầu từ câu hỏi nghiệp vụ.** Một error ratio service khác avg của ratios theo instance; một SLO toàn kỳ khác mean của các points 5 phút.
2. **Khóa T trước khi so.** Hai query cùng PromQL nhưng khác time/step/range không cần có kết quả giống nhau.
3. **Query inspector là nguồn bằng chứng về request Grafana đã thực thi.** Đừng tự nội suy variables theo trí nhớ.
4. **Dùng đúng backend và quyền tenant.** Local Prometheus không phải lúc nào cũng tương đương remote Grafana datasource.
5. **Phân biệt Instant, Range và Both.** Một Range có nhiều evaluation timestamps; Instant chỉ có một.
6. **Hiểu $__rate_interval.** Macro tính từ step, scrape interval của datasource/Min step; nó không tự tồn tại trong PromQL gốc.
7. **So raw results trước transformations.** Join, Filter, Calculate, Reduce có thể đổi số; Data tab không luôn là raw Prometheus response.
8. **So số raw trước units.** Ratio 0,20 có thể hiển thị đúng 20% hoặc sai 0,2% tùy Unit.
9. **No data không phải 0.** Staleness, missing targets và null có ý nghĩa khác sample 0; phải giám sát telemetry.
10. **Sửa đúng tầng.** Nếu PromQL/API khớp mà panel khác, tập trung vào transformations/formatting trước, không vội sửa scraper hay TSDB.

### 15.2. Tài liệu Grafana chính thức

1. [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): Builder/Code, query Type Range/Instant/Both, Min step, Format, Legend và Query inspector.
2. [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): $__interval, $__range, $__rate_interval và công thức max(interval+scrape,4×scrape).
3. [Grafana — Troubleshoot Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): sai scrape interval, dữ liệu rỗng, macro rate và kiểm tra request.
4. [Grafana — Panel inspect view](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): Query/Data/Stats/JSON, export CSV, errors/notices và giới hạn data đã qua transformations.
5. [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/): query options, Max data points, transformations và panel time overrides.
6. [Grafana — Transformations](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/): Filter, Join, Add field from calculation, Reduce, Group by và thứ tự transforms.
7. [Grafana — Standard options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/): Unit, Decimals, Min/Max, No value.
8. [Grafana — Field overrides](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-overrides/): quy tắc format riêng cho fields/series.
9. [Grafana — Value mappings](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-value-mappings/): ánh xạ giá trị thành text/màu và quan hệ với unit formatting.
10. [Grafana — Use dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/use-dashboards/): absolute/relative time, timezone, auto-refresh và controls.
11. [Grafana — Dashboard settings](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/modify-dashboard-settings/): timezone, now delay, refresh settings.
12. [Grafana — Panel time settings and time comparison](https://grafana.com/whats-new/2026-09-24-panel-time-settings-and-time-comparison-are-now-generally-available/): thay đổi UI và time comparison ở các phiên bản mới (Grafana v13.3.0 theo thông báo).

### 15.3. Tài liệu Prometheus chính thức

13. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): /query, /query_range, time/start/end/step, result JSON, warnings/infos và errors.
14. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): evaluation timestamps, range vectors, lookback, stale markers, offset và @.
15. [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase, timestamp, time, histogram_quantile và xử lý Counter resets.
16. [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): sum by, on/ignoring và vector matching.
17. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): cadence và samples đã ghi của recording rules.
18. [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): job/instance và ngữ nghĩa scrape metric up.
19. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): series identity, labels và timestamps.
20. [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB retention, blocks và bối cảnh raw dữ liệu lịch sử.

**Lưu ý về phiên bản:** Grafana và các plugins có thể đổi vị trí menu, tên cấu hình và khả năng hiển thị inspector; một số tính năng như panel time settings/time comparison chỉ có ở các phiên bản phù hợp. Các backend Prometheus-compatible cũng có thể khác về cache, tenant headers, HA dedup và dữ liệu native histograms. Với mọi hệ thống thực, **request đã được thực thi và response được nhận** là bằng chứng quan trọng hơn một sơ đồ UI lấy từ phiên bản khác.

**Kết luận:** kiểm chứng dữ liệu Grafana là một phép đối chiếu nhiều lớp, không đơn thuần là so hai con số trên màn hình. Hãy chọn **cùng backend và tập nhãn**, khóa **cùng evaluation timestamp hoặc start/end/step**, lấy **PromQL sau nội suy** từ Query inspector, tái chạy API và so raw values/labels trước khi xét Transformations, Reduce, Units và overrides. Khi các điều kiện này được giữ đúng, mọi chênh lệch còn lại có thể được khoanh vùng bằng bằng chứng, thay vì sửa ngẫu nhiên PromQL hoặc coi dữ liệu vắng là bằng 0.
