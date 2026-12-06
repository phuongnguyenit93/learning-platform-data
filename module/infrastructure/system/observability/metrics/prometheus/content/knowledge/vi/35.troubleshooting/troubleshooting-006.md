# Truy vấn rỗng do cửa sổ thời gian, lookback hoặc nhãn không khớp

Một dashboard Grafana của dịch vụ <code>checkout</code> bỗng hiện **No data**. Prometheus Targets vẫn báo exporter <code>UP</code>, và khi bỏ bộ lọc <code>namespace="production"</code> thì lại nhìn thấy dữ liệu. Một bảng điều khiển khác có mẫu Counter rõ ràng nhưng biểu thức <code>rate(...[1m])</code> không xuất series nào sau khi scrape interval được đổi thành 60 giây. Một người khác khắc phục bằng <code>or vector(0)</code>, khiến hệ thống hiển thị 0% lỗi trong khi thực ra không còn metrics để đánh giá.

Ba triệu chứng có vẻ giống nhau nhưng nằm ở **ba ranh giới khác nhau**: *không có sample trong khoảng thời gian cần dùng*, *instant selector không tìm được sample hợp lệ theo lookback/staleness*, hoặc *label matcher/vector matching loại mất mọi chuỗi*. Nếu không tìm được ranh giới thực, việc đổi retention, tăng timeout hay thay tất cả label filters có thể làm mất cảnh báo quan trọng.

Bài thuộc chương **Xử lý sự cố** của module **OBSERVABILITY_METRICS_PROMETHEUS**, sử dụng kiến thức về time-series model, scrape/discovery/relabeling, PromQL, recording/alerting rules, TSDB và Grafana. Trọng tâm là **truy vấn trả vector rỗng hoặc không có dòng**, khác với query bị cú pháp sai, timeout, giá trị 0 hoặc NaN. Mọi hostname, label và số liệu minh họa đều là fixtures; các lệnh vận hành là **read-only trên hệ thống được cấp quyền**.

> **Quy tắc xử lý:** Không tự sửa query để ép ra số 0, không tăng lookback vô hạn, không xóa dữ liệu TSDB và không thay production scrape configuration chỉ vì panel No data. Hãy xác nhận *sample tồn tại ở đâu và lúc nào*, rồi kiểm nhãn/selector và ngữ nghĩa từng toán tử.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **empty vector**, sample có giá trị <code>0</code>, <code>NaN</code>, PromQL error và HTTP API error.
2. Hiểu instant query evaluation timestamp và lookback mặc định khoảng **5 phút**, cùng staleness markers.
3. Phân biệt <code>metric[5m]</code>, <code>query_range</code> với <code>step</code>, subquery <code>[5m:1m]</code> và Grafana resolution.
4. Chọn cửa sổ <code>rate</code> phù hợp scrape interval, scrape gaps và yêu cầu tối thiểu hai samples.
5. Dùng <code>timestamp()</code>, <code>time()</code>, <code>count_over_time()</code>, <code>last_over_time()</code> và <code>present_over_time()</code> để tìm vị trí dữ liệu.
6. Phân biệt lookback của instant selector với explicit range selector và các tác động của stale markers.
7. Kiểm label keys/values thực, matcher <code>=</code>, <code>!=</code>, <code>=~</code>, <code>!~</code>, missing labels và regex anchors.
8. Truy dấu target labels sau relabeling, metric relabeling, <code>honor_labels</code> và recorded metric labels.
9. Chẩn đoán vector matching <code>on()</code>/<code>ignoring()</code>/<code>group_left()</code> khi hai vế đều có dữ liệu nhưng kết quả rỗng.
10. Biết điều kiện <code>up=0</code>, target bị xóa khỏi discovery, metric không được export và query sai nhãn khác nhau ra sao.
11. Dùng Prometheus UI/HTTP API và Grafana Explore để so cùng datasource, thời gian, timezone và query.
12. Viết runbook, test fixture, checklist và alert missing-data độc lập, có cân nhắc HA/remote read và cardinality.

## 2. Ma trận các tình trạng dễ bị gọi chung là “không có dữ liệu”

| Hiện tượng | Ví dụ | Nguyên nhân/ý nghĩa |
|---|---|---|
| **Empty instant vector** | <code>http_requests_total{service="ghost"}</code> → <code>[]</code> | Selector không match sample hợp lệ tại evaluation timestamp |
| **Có sample bằng 0** | <code>up{job="api",instance="b"} = 0</code> | Target đã được biết và lần scrape tương ứng thất bại |
| **Có NaN** | <code>0 / 0</code> | Phép tính hợp lệ về cú pháp nhưng không có giá trị số hữu hạn |
| **Query parse error** | Thiếu dấu ngoặc | Engine từ chối query, không phải empty vector |
| **Many-to-many error** | Join RHS có duplicate keys | Vector matching không hợp lệ; engine báo lỗi |
| **Query timeout/limit** | Query quá đắt | HTTP API trả lỗi/partial tùy hệ thống, không quy về missing samples |
| **Dòng mất sau toán tử** | <code>A / B</code> hai nhãn không match | Input vẫn có, output bị lọc do matching |
| **Historical data vẫn có** | Query một ngày trước có, hiện tại rỗng | Series hết hạn theo lookback/staleness hoặc exporter ngừng phát |
| **Grafana No data** | Datasource sai hoặc time picker khác | Chưa biết lỗi là TSDB hay lớp visualization |

**Kết luận ban đầu:** một panel ghi No data **không** chứng minh Prometheus đã xóa toàn bộ lịch sử. Đầu tiên, hỏi “PromQL có trả về mẫu tại thời điểm cụ thể không?”.

## 3. Quy trình chẩn đoán nhanh: nới dần ràng buộc

~~~mermaid
flowchart TD
  START["Dashboard/query trả rỗng"] --> API{"Instant query metric gốc có data?"}
  API -->|Không| TIME["Kiểm UTC eval time, scrape, lookback, staleness"]
  API -->|Có| LABEL["Nới label filters từng bước"]
  TIME --> TARGET{"Target trong Targets API?"}
  TARGET -->|Không| DISC["Discovery/target relabel/đã xóa"]
  TARGET -->|Có, down| SCR["Scrape failure, target health, lastError"]
  TARGET -->|Có, up| EXP["Metric tồn tại ở /metrics? metric relabel?"]
  LABEL --> OPER{"Hai vế toán tử đều có series?"}
  OPER -->|Không| MATCH["Sai label selector/denominator/recording rule"]
  OPER -->|Có| JOIN["Kiểm vector matching và phép lọc"]
  JOIN --> RESULT["Xác nhận labels, values, timestamp, cardinality"]
  EXP --> RESULT
  SCR --> RESULT
  DISC --> RESULT
~~~

Thứ tự này giữ nguyên một nguyên tắc: **query gốc trước, toán tử sau**. Nếu query nguyên thủy có samples nhưng <code>sum</code>, <code>/</code> hoặc <code>and</code> rỗng, đừng sửa exporter khi nguyên nhân là phép matching.

## 4. Instant selector lấy mẫu gần mốc nào?

Khi gửi:

~~~promql
http_requests_total{job="api",instance="a"}
~~~

Prometheus đánh giá tại một timestamp <code>t</code>. Với instant vector selector, engine tìm **sample gần nhất tại hoặc trước t**, trong giới hạn **lookback** và miễn là không có staleness marker làm series đã kết thúc. Default lookback trong Prometheus Server thường là **5 phút**, có thể thay bằng server flag <code>--query.lookback-delta</code> hoặc HTTP API parameter <code>lookback_delta</code> (phiên bản/API phải hỗ trợ).

Ví dụ timeline:

~~~text
10:00:00 sample = 120
10:01:00 sample = 125
10:02:00 sample = 130
10:03:00 mất scrape (không có mẫu tiếp theo)
10:07:30 instant query metric tại t=10:07:30
~~~

Nếu **không có stale marker** và lookback=5m, last sample ở 10:02:00 đã cách 5m30s nên instant query trả **empty vector**. Ngay sau 10:02, selector vẫn có thể chọn sample 10:02 trong cửa sổ, dù giá trị của Counter là cũ. Nếu có stale marker ở 10:03, series có thể biến mất sớm hơn; không coi 5m là “độ trễ bắt buộc” cho mọi series.

## 5. Staleness marker: không phải một sample có value 0

Prometheus đánh dấu series stale khi target hoặc rule evaluation trước đó xuất metric nhưng nay không còn, hoặc khi target rời discovery (timing phụ thuộc đường ingest/phiên bản). Sau stale marker, instant query **không tự quay lại sample cũ trước marker**. Nếu sau đó series lại có samples mới, instant query sẽ thấy nó trở lại.

~~~text
t=0m    metric{pod="a"} 17
t=1m    metric{pod="a"} 19
t=2m    stale marker cho metric{pod="a"}
t=3m    instant query => empty (không phải 0)
t=4m    metric{pod="a"} 23 mới xuất lại
t=4m    instant query => 23
~~~

Trường hợp exporter gắn explicit timestamps có thể khác theo cấu hình/track-timestamps-staleness; Prometheus docs nêu các series có own timestamps có hành vi lookback khác. Vì vậy, khi hiện tượng không giống dự đoán, kiểm exposition timestamps, scrape metadata và server flags thay vì khẳng định mọi exporter cùng semantics.

## 6. Explicit range selector khác lookback instant

Hai biểu thức:

~~~promql
http_requests_total{job="api"}
http_requests_total{job="api"}[30m]
~~~

khác kiểu kết quả và cửa sổ:

| Biểu thức | Type | Đọc thế nào |
|---|---|---|
| <code>metric</code> | Instant vector | Mẫu gần t nhất trong lookback, có xét stale |
| <code>metric[30m]</code> | Range vector | Các samples thuộc cửa sổ (t−30m, t] |
| <code>last_over_time(metric[30m])</code> | Instant vector | Mẫu mới nhất trong range, có thể là historical |
| <code>count_over_time(metric[30m])</code> | Instant vector | Số samples trong range (nếu có) |

Một metric đã biến mất khỏi instant query **vẫn có thể** có các mẫu non-stale bên trong explicit range dài hơn. <code>last_over_time(metric[30m])</code> có thể đưa ra **một giá trị cũ**, nên hãy dùng nó để **chẩn đoán**, không âm thầm thay metric hiện tại bằng lịch sử rồi coi service đang khỏe.

## 7. Biên thời gian range selector trong Prometheus v3

Tài liệu Prometheus v3 dùng khoảng **trái mở, phải đóng**:

~~~text
metric[5m] tại 10:05:00
→ nhận samples có timestamp > 10:00:00 và <= 10:05:00
→ sample đúng 10:00:00 bị loại
~~~

Migration guide xác nhận v3 thay từ behavior v2 trái đóng/phải đóng thành trái mở/phải đóng cho lookback và range selectors. Điều này có thể tạo khác biệt ở **bài test đặt mẫu đúng biên thời gian**, nhất là với scrape interval bằng cửa sổ và chỉ vài mẫu.

Không tự nâng lookback hoặc sửa data vì một kết quả tại đúng một timestamp boundary; thử thêm mốc <code>t+1s</code>, kiểm sample timestamps, và pin phiên bản Prometheus khi so tests.

## 8. <code>query_range</code> không phải <code>[5m]</code>

Hai cách diễn đạt thường bị nhầm:

~~~text
PromQL: rate(http_requests_total[5m])
API:    /api/v1/query_range?start=...&end=...&step=60s
~~~

- <code>[5m]</code> là **cửa sổ dữ liệu cho mỗi lần tính rate**.
- <code>step=60s</code> là **khoảng cách giữa những lần engine đánh giá cùng một expression**.
- <code>start</code> và <code>end</code> chỉ **mốc đầu/cuối của dải evaluation timestamps**.
- Query range có thể trả một ma trận mà vài mốc có samples, vài mốc không; Grafana có thể vẽ khoảng trống nếu tất cả mốc nằm ngoài data.

Ví dụ dashboard xem 3 ngày qua, step=1h và `rate(...[1m])` có thể bỏ lỡ các khoảng có đủ samples ở những mốc đánh giá. Không sửa bằng cách tùy ý đổi step nhỏ nhất nếu tốn tài nguyên; điều chỉnh cửa sổ `rate` và panel resolution phù hợp scrape cadence.

## 9. Rate cần đủ samples trong range

`rate(counter[W])` cần **ít nhất hai samples usable** trong cửa sổ cho một series để tính tốc độ. Với scrape interval **60s** và window **1m**:

~~~text
Scrapes ở 10:00, 10:01, 10:02...
Tính rate(counter[1m]) tại 10:02
Range trong v3: (10:01, 10:02]
→ có sample 10:02, loại sample ở đúng 10:01
→ chỉ 1 sample → rate không có series
~~~

Đây là **empty vector**, không phải Counter tăng 0. Với scrapes có jitter hoặc một lần thất bại, window quá ngắn càng dễ không đủ hai mẫu.

Khởi điểm vận hành thường chọn rate window **ít nhất khoảng 4 × scrape_interval** (Grafana `$__rate_interval` hỗ trợ mô hình này, theo cấu hình resolution), nhưng cần cân nhắc mục tiêu alert: window quá dài làm tín hiệu chậm và pha loãng spikes.

## 10. Grafana <code>$__interval</code> và <code>$__rate_interval</code>

Trong Grafana Prometheus datasource, hai macros có vai trò khác:

| Macro | Dùng cho | Thường phụ thuộc |
|---|---|---|
| <code>$__interval</code> | Độ phân giải query/aggregation theo dashboard width/time range | Panel resolution và time picker |
| <code>$__rate_interval</code> | Cửa sổ hợp lý để gọi <code>rate()</code>/<code>increase()</code> | Scrape interval và <code>$__interval</code> |

Ví dụ panel:

~~~promql
sum by(service) (
  rate(http_requests_total{service="checkout"}[$__rate_interval])
)
~~~

Macro chỉ được **Grafana thay thế trước khi gửi query**, không phải cú pháp PromQL chuẩn để dán trực tiếp trong Prometheus expression browser. Khi một panel rỗng, mở Query Inspector để xem **PromQL sau interpolation, start/end/step và datasource**. Nếu dán nguyên <code>$__rate_interval</code> vào Prometheus UI, parser có thể báo lỗi chứ không trả empty vector.

## 11. Phép thử đầu tiên: còn sample ở hiện tại không?

Với metric nghi ngờ:

~~~promql
http_requests_total

# Nới các điều kiện một cách có kiểm soát.
http_requests_total{job="api"}
http_requests_total{job="api",service="checkout"}
http_requests_total{job="api",service="checkout",namespace="prod"}
~~~

Nếu dòng đầu có nhiều samples nhưng dòng cuối trống, nhiều khả năng là **label filter không đúng**. Nếu ngay dòng đầu cũng trống, chưa thể kết luận metric chưa từng tồn tại; kiểm historical range, metric name thật, scrape status và timestamp.

Hãy thực hiện trong Prometheus expression browser ở chế độ **Table/Instant** tại cùng thời điểm t. Nếu dùng Grafana, ghi rõ datasource ID và query đã được macro nội suy để so trực tiếp.

## 12. Đo “tuổi sample” bằng <code>timestamp()</code>

~~~promql
# Tuổi theo seconds của các instant-vector samples còn hiện diện.
time() - timestamp(http_requests_total{job="api"})

# Samples có tuổi > 90 giây, nếu vẫn nằm trong lookback.
(time() - timestamp(http_requests_total{job="api"})) > 90
~~~

`time()` phản ánh thời điểm evaluation của query; <code>timestamp(metric)</code> cho timestamp của sample được chọn. Dùng phép trừ này để tìm source lâu không cập nhật **khi series vẫn còn được instant selector nhìn thấy**.

**Giới hạn quan trọng:** nếu series đã stale hoặc vượt lookback, vế <code>timestamp(metric)</code> cũng rỗng nên không có dòng “tuổi rất lớn”. Vì vậy đây **không phải** alert đầy đủ cho missing targets. Khi cần giám sát thiếu target, phải có expected inventory hoặc monitoring độc lập.

## 13. Hỏi lịch sử bằng <code>count_over_time</code> và <code>last_over_time</code>

~~~promql
# Có bao nhiêu samples trong 30 phút qua, theo từng series?
count_over_time(http_requests_total{job="api"}[30m])

# Một series có ít nhất một sample trong 30 phút qua?
present_over_time(http_requests_total{job="api"}[30m])

# Mẫu cuối trong khoảng, để chẩn đoán lịch sử.
last_over_time(http_requests_total{job="api"}[30m])
~~~

Diễn giải:

| Instant selector | Range 30m | Khả năng |
|---|---|---|
| Có | Có | Series còn xuất hiện hoặc vừa có sample; kiểm timestamp |
| Không | Có | Series đã stale/vượt instant lookback nhưng lịch sử còn |
| Không | Không | Không có mẫu trong 30m hoặc nhãn/metric name sai |
| Có | Không | Bất thường nếu cùng nguồn/thời điểm/cửa sổ và mẫu còn mới; kiểm datasource/query timestamp, data types, boundary/version |

**Không dùng <code>last_over_time</code> thay metric hiện tại trên production mà không chú thích:** nó có thể giữ lại một giá trị cũ hàng chục phút khiến một dashboard “xanh” giả. Để biết dữ liệu từng tồn tại, nó hữu ích; để xác nhận workload hiện còn hoạt động, cần freshness/scrape signals.

## 14. Phân biệt query hiện tại với query quá khứ bằng <code>offset</code>

~~~promql
# Một giờ trước:
http_requests_total{job="api"} offset 1h

# Tốc độ requests tại thời điểm một giờ trước:
rate(http_requests_total{job="api"}[5m] offset 1h)
~~~

`offset` dịch **mốc đọc dữ liệu của selector**, không làm dashboard tự đổi time range. Nó cần đứng ngay sau vector/range selector; <code>sum(metric) offset 1h</code> là cú pháp sai, còn <code>sum(metric offset 1h)</code> hợp lệ.

Nếu <code>metric offset 1h</code> có dữ liệu nhưng hiện tại không có, có thể:

1. Job/target bị gỡ sau thời điểm đó.
2. Exporter đổi tên metric hoặc labels.
3. Target down/stale.
4. Dữ liệu mới không còn được ingest vì metric relabel/rule lỗi.
5. Data source đang query dữ liệu lịch sử khác (remote read/layer/cache).

**Không** dùng <code>offset</code> để im lặng thay thế dữ liệu hiện tại trong SLO nếu ứng dụng cần fresh signals.

## 15. <code>@</code> modifier: cố định mốc đối chiếu

Trong PromQL hỗ trợ <code>@</code>:

~~~promql
# Đọc tại một Unix timestamp minh họa.
up{job="api"} @ 1735689600

# Với range selector cũng có thể cố định mốc.
rate(http_requests_total{job="api"}[5m] @ 1735689600)
~~~

Khi cần so **cùng dữ liệu tại một mốc** giữa Prometheus UI, API và Grafana, dùng một timestamp tuyệt đối cố định hoặc truyền <code>time=...</code> vào instant API. Điều này tránh một trường hợp thường gặp: hai người chạy query “now” cách nhau 5 phút rồi so kết quả như thể cùng timestamp.

Không nhầm <code>@</code> với <code>offset</code>: <code>@</code> neo mốc tuyệt đối, <code>offset</code> dịch tương đối. Trong các phiên bản mới còn có <code>start()</code>/<code>end()</code> cho ngữ cảnh range query; khi viết runbook để chạy qua nhiều release nên ưu tiên timestamp cố định rõ ràng.

## 16. Dùng HTTP API để cố định truy vấn và thời gian

Trên Prometheus có quyền đọc và không yêu cầu auth trong môi trường sandbox:

~~~bash
# Instant query tại RFC3339 UTC cụ thể, không phụ thuộc đồng hồ dashboard.
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="api"}' \
  --data-urlencode 'time=2026-12-06T04:00:00Z'

# Range query trên cửa sổ minh họa 30 phút, step 1 phút.
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=rate(http_requests_total{job="api"}[5m])' \
  --data-urlencode 'start=2026-12-06T03:30:00Z' \
  --data-urlencode 'end=2026-12-06T04:00:00Z' \
  --data-urlencode 'step=60s'
~~~

Đầu ra HTTP API cần kiểm:

- <code>status="success"</code> hay <code>"error"</code>.
- <code>data.resultType</code> là <code>vector</code>, <code>matrix</code> hay kiểu khác.
- <code>data.result</code> là mảng **rỗng** hay có series với sample value <code>"0"</code>.
- <code>warnings</code>/<code>infos</code> nếu API trả về: các phiên bản hiện đại có thể cảnh báo khi histogram/mixed samples bị bỏ.
- Timestamp thật của từng sample và labels của nó.

**Bảo mật:** ví dụ URL HTTP chỉ dành cho localhost sandbox. Production có thể yêu cầu HTTPS, TLS và auth; không công khai config API/targets hoặc Bearer tokens chỉ để debug.

## 17. Mở rộng có kiểm soát với <code>lookback_delta</code>

API hiện hành có tùy chọn per-query:

~~~bash
# Chỉ CHẨN ĐOÁN để biết có sample cũ lọt vào cửa sổ dài hơn hay không.
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="api"}' \
  --data-urlencode 'time=2026-12-06T04:00:00Z' \
  --data-urlencode 'lookback_delta=15m'
~~~

Nếu query mặc định rỗng mà sau tăng lookback có mẫu, khả năng có một **sample cũ** với tuổi giữa các ngưỡng. Nhưng nếu stale marker đã xuất hiện, tăng lookback **không vượt qua** staleness marker để hồi sinh sample cũ.

**Không cấu hình global lookback dài hàng giờ như phương án sửa lỗi scrape:** làm vậy có thể khiến metrics đã ngừng cập nhật vẫn trông có vẻ đang tồn tại. Chỉ tăng khi use case hợp lệ với sparse sampling, có ghi rõ freshness policy và alert riêng cho missing data.

## 18. Targets API: metric không có có thể do không có target

~~~bash
# GET chỉ đọc trên Prometheus được cấp quyền.
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

Một target record có thể cung cấp:

~~~text
scrapePool, scrapeUrl, labels, discoveredLabels
health, lastError, lastScrape, scrapeInterval, scrapeTimeout
~~~

Các tình huống:

| Targets | <code>up</code> | Query metric ứng dụng | Nguyên nhân cần xem |
|---|---|---|---|
| Target còn, health up | 1 | Có | Source bình thường (kiểm labels/time) |
| Target còn, health up | 1 | Rỗng | Exporter không xuất metric; metric relabel/drop; tên sai |
| Target còn, health down | 0 | Có thể stale/rỗng | Scrape fail; xem lastError (TLS, timeout, HTTP, parsing...) |
| Target không còn vì relabel/drop | Có thể rỗng | Có thể còn lịch sử | Service discovery/target relabel |
| Target không còn vì resource bị xóa | Series up cũ sẽ stale | Có thể còn lịch sử | Pod/service lifecycle; expected inventory |

**Quan trọng:** target bị gỡ khỏi discovery không bắt buộc có một sample <code>up=0</code> mới; nó có thể biến mất sau staleness. Do đó <code>up == 0</code> **không** bảo đảm bắt được mọi trường hợp “target đã biến mất”.

## 19. Metadata API có thể thấy label của series cũ

Prometheus HTTP API hỗ trợ:

~~~bash
# Liệt kê labelsets từng match trong một thời gian (read-only).
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=http_requests_total' \
  --data-urlencode 'start=2026-12-06T03:00:00Z' \
  --data-urlencode 'end=2026-12-06T04:00:00Z'

# Giá trị label hiện có trong metadata:
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/label/job/values'
~~~

**Bẫy quan trọng được tài liệu API nói rõ:** <code>/api/v1/series</code> có thể liệt kê metadata của series mà **không có sample trong khoảng yêu cầu**, hoặc đã bị đánh dấu deleted, tùy implementation. Vì vậy, “Series API có tên” **không chứng minh instant query tại t có sample hợp lệ**.

Sử dụng API để **tìm nhãn thật**, sau đó xác minh bằng instant selector hoặc <code>count_over_time(metric[W])</code> với timestamp cụ thể. Với TSDB lớn, dùng selectors hẹp/tránh query all series metadata vì endpoint này có thể rất tốn tài nguyên.

## 20. Bộ lọc nhãn: dấu bằng khác regex

| Matcher | Ý nghĩa | Lỗi dễ gặp |
|---|---|---|
| <code>service="checkout"</code> | Chính xác chuỗi checkout | Production value thật là checkout-api |
| <code>service!="checkout"</code> | Không bằng checkout | Có thể match series **không có** nhãn service |
| <code>service=~"checkout|billing"</code> | Regex match toàn bộ value | Regex khác kỳ vọng contains substring |
| <code>service!~"checkout.*"</code> | Không match regex | Có thể giữ cả series missing service |
| <code>namespace=""</code> | Nhãn rỗng hoặc vắng nhãn | Không phải phép kiểm namespace có tồn tại |
| <code>namespace=~".+"</code> | Giá trị có ít nhất một ký tự | Không match label missing/empty |

Regex matchers trong PromQL được **neo toàn bộ label value**. Do đó <code>service=~"api"</code> không match <code>"checkout-api"</code>; cần regex có chủ đích (ví dụ <code>.*api.*</code>), nhưng nên ưu tiên exact matcher khi đã biết label.

Nên nới điều kiện từng bước và so **labelsets đầy đủ**. Một bộ lọc quá rộng có thể trả hàng triệu series, làm query tốn RAM; giữ truy vấn tạm ở phạm vi hẹp và chỉ dùng quy mô lớn khi có approval.

## 21. Label vắng mặt khác label có giá trị rỗng

Giả sử TSDB có:

~~~text
http_requests_total{job="api",service="checkout"} 100
http_requests_total{job="api",service="checkout",namespace=""} 200
http_requests_total{job="api",service="checkout",namespace="prod"} 300
~~~

Các selector:

~~~promql
# Match cả series không có namespace lẫn namespace="".
http_requests_total{namespace=""}

# Match những series có namespace không rỗng.
http_requests_total{namespace=~".+"}

# KHÔNG chứng minh namespace label tồn tại:
http_requests_total{namespace!="prod"}
~~~

PromQL coi một matcher **có thể match chuỗi rỗng** là cũng có thể match series **không chứa label đó**. Vì vậy dùng <code>namespace!="prod"</code> để tìm những namespace khác prod sẽ vô tình gồm cả các series không có nhãn namespace. Khi debug query rỗng, nên kiểm <code>namespace=~".+"</code> để biết label này có giá trị thực hay không.

## 22. Cảnh giác regex và hoa/thường

PromQL regex matchers không tự insensitive với chữ hoa/thường. Hai labels:

~~~text
environment="Production"
environment="production"
~~~

không tương đương với <code>environment="production"</code>. Nếu muốn chẩn đoán hai variants:

~~~promql
http_requests_total{environment=~"Production|production"}
~~~

Đừng dùng regex không kiểm soát <code>.*</code> để giải quyết tất cả khác biệt. Vấn đề thường nằm ở **hợp đồng nhãn không nhất quán giữa teams**; giải pháp bền vững là chuẩn hóa producer/relabel rules theo owner, còn query tạm dùng regex để tìm nguyên nhân.

Với Prometheus v3, dấu <code>.</code> trong regex có behavior match newline khác v2; khi chuyển version có thể làm regex rộng hơn. Đừng coi regex là hoàn toàn bất biến qua nâng cấp engine.

## 23. Metric name sai hoặc đổi tên cũng gây empty

Ví dụ:

~~~promql
# Metric mà dashboard cũ sử dụng:
http_request_duration_seconds_bucket

# Instrumentation mới có thể xuất tên khác:
http_server_request_duration_seconds_bucket
~~~

Một exporter có thể chuyển từ classic histogram sang native histogram, đổi metric family, hoặc một middleware/framework đổi tên label <code>status</code> thành <code>code</code>. Khi metric selector rỗng, hãy thử kiểm **endpoint exposition** và metric names thật trước khi tăng lookback.

Để tìm các metric names tương tự từ TSDB:

~~~promql
# Chỉ dùng query hẹp để tránh materialize quá nhiều series.
{__name__=~"http_.*duration.*"}
~~~

Nếu label values/names chứa Unicode hoặc dấu chấm theo OpenMetrics/schema mới, syntax selector có thể khác theo phiên bản PromQL. Kiểm docs đúng phiên bản; không ép đổi tên metric production khi chỉ cần sửa consumer contract.

## 24. Target relabeling: nhãn khám phá chưa chắc tồn tại sau scrape

Kubernetes service discovery có thể đưa:

~~~text
__meta_kubernetes_namespace="prod"
__meta_kubernetes_pod_name="checkout-a"
__meta_kubernetes_pod_label_app="checkout"
~~~

Những <code>__meta_*</code> chỉ tồn tại trong **discovery/relabel stage**, không tự động được lưu thành nhãn time series. Nếu muốn lưu namespace/app, cần cấu hình relabel phù hợp:

~~~yaml
scrape_configs:
  - job_name: api-pods
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: app
~~~

Đây là **trích đoạn cấu hình minh họa**, không phải complete Kubernetes scrape config cho production. Nếu thực tế <code>__meta_kubernetes_pod_label_app</code> không tồn tại hoặc bị sanitize tên khác, output <code>app</code> có thể không được gắn như kỳ vọng.

Nếu dashboard query <code>http_requests_total{namespace="prod"}</code> rỗng, hãy kiểm target labelset **sau relabeling**, không chỉ nhìn Pod metadata từ <code>kubectl</code>.

## 25. <code>metric_relabel_configs</code>: target UP nhưng metric bị loại

Hai giai đoạn riêng biệt:

~~~text
Discovery -> target relabel -> HTTP scrape -> metric relabel -> TSDB append
~~~

Ví dụ chính sách loại metrics:

~~~yaml
scrape_configs:
  - job_name: api
    static_configs:
      - targets: ["api-metrics.example.internal:9100"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'http_debug_.*'
        action: drop
~~~

Khi exporter vẫn trả metric <code>http_debug_requests_total</code>, Prometheus có thể scrape thành công và <code>up{job="api"}=1</code>, nhưng không ghi metric ấy vào TSDB vì nó bị drop sau scrape.

**Quan trọng:** <code>metric_relabel_configs</code> không áp dụng cho automatically-generated series như <code>up</code>. Vì vậy <code>up=1</code> **không chứng minh** mọi application metric đã được lưu.

Kiểm bằng sự khác biệt giữa <code>scrape_samples_scraped</code> và <code>scrape_samples_post_metric_relabeling</code>, nhưng nhớ hai số này còn chịu các cơ chế/loại mẫu khác theo phiên bản; muốn xác nhận một metric cụ thể bị drop phải đối chiếu active config và raw endpoint.

## 26. <code>honor_labels</code> có thể đổi tên nhãn mong đợi

Nếu exporter tự xuất:

~~~text
requests_total{job="application",instance="app-01"} 50
~~~

trong khi Prometheus scrape target với <code>job="scraper"</code>, <code>instance="10.1.2.3:9100"</code>, mặc định thường <code>honor_labels: false</code>. Khi có conflict, exporter-supplied labels có thể chuyển thành:

~~~text
requests_total{
  job="scraper",
  instance="10.1.2.3:9100",
  exported_job="application",
  exported_instance="app-01"
}
~~~

Nếu <code>honor_labels: true</code>, exporter labels thắng các conflicting target labels, theo quy định config. Lúc đó dashboard đang filter <code>job="scraper"</code> có thể rỗng dù metric tồn tại với <code>job="application"</code>.

Không bật/tắt <code>honor_labels</code> chỉ để cứu một dashboard, vì nó ảnh hưởng hợp đồng nhãn và khả năng collision toàn job. Hãy quan sát labelsets thực và chọn sửa cấu hình/query với owner.

## 27. <code>external_labels</code> chưa chắc nhìn thấy trong local PromQL

Cấu hình:

~~~yaml
global:
  external_labels:
    cluster: cluster-a
    replica: prometheus-0
~~~

<code>external_labels</code> chủ yếu dùng khi **Prometheus trao đổi dữ liệu ra bên ngoài** như remote write, federation và alerts, và được áp khi series chưa có label tương ứng. Chúng **không tự động trở thành nhãn của mọi local TSDB series**.

Do đó:

~~~promql
http_requests_total{cluster="cluster-a"}
~~~

có thể rỗng trong **local Prometheus UI**, trong khi query cùng metric qua remote backend có external cluster label lại match. Đây là một nguyên nhân phổ biến của “Grafana từ datasource A có dữ liệu nhưng Prometheus local datasource B lại rỗng”.

**Đừng thêm <code>cluster</code> vào local query trừ khi thực sự có cluster label ở local samples hoặc recorded metrics**. Kiểm từng datasource và nơi external labels được áp.

## 28. <code>sum by</code> và <code>sum without</code> làm thay đổi output labels

Giả sử:

~~~text
http_requests_total{service="checkout",method="GET",instance="a",region="vn"}
http_requests_total{service="checkout",method="GET",instance="b",region="sg"}
~~~

~~~promql
sum by(service, method) (rate(http_requests_total[5m]))
~~~

sẽ cố ý cho output chỉ giữ <code>service</code> và <code>method</code>. Còn:

~~~promql
sum without(instance) (rate(http_requests_total[5m]))
~~~

sẽ vẫn giữ <code>region</code> nên có thể cho **hai series**, không phải một. Nếu bước sau lại filter <code>region="global"</code>, toàn bộ output có thể rỗng.

Tách query thành:

~~~promql
sum by(service,method) (rate(http_requests_total[5m]))

sum by(service,method,region) (rate(http_requests_total[5m]))
~~~

để chọn **hợp đồng nhãn có chủ ý**. Không dùng <code>without</code> như đồng nghĩa của <code>by</code>.

## 29. Vector arithmetic: hai vế có dữ liệu vẫn có thể rỗng

Giả sử:

~~~text
# Vế trái:
http_errors:rate5m{service="checkout",job="api"} 1

# Vế phải:
http_requests:rate5m{service="checkout",job="frontend"} 4
~~~

Query:

~~~promql
http_errors:rate5m / http_requests:rate5m
~~~

**Trả empty**, vì mặc định vector-to-vector arithmetic chỉ ghép các series có cùng **labelsets (ngoài metric name)**. Hai vế khác <code>job</code> nên không match, dù các samples đều tồn tại.

Nếu contract cho phép ghép theo đúng service:

~~~promql
http_errors:rate5m
  / on(service)
http_requests:rate5m
~~~

Khi mỗi service chỉ có **một series mỗi vế**, output dự kiến <code>{service="checkout"} 0.25</code>. Nếu thực tế một vế có nhiều series cùng service, engine có thể báo lỗi matching cardinality; không biến <code>on(service)</code> thành lệnh tự động hợp nhất series.

## 30. <code>on()</code>, <code>ignoring()</code>, <code>group_left()</code> khác gì?

| Modifier | Khi dùng | Bẫy |
|---|---|---|
| Không modifier | Hai vế có cùng tập nhãn và giá trị | Khác một label như job/instance là không match |
| <code>on(service)</code> | Chỉ dùng service làm khóa | Nếu RHS có nhiều series/service → lỗi |
| <code>ignoring(job)</code> | Bỏ nhãn job khi so matching keys | Các nhãn còn lại vẫn phải match |
| <code>group_left(label_team)</code> | Nhiều series LHS match một RHS unique | RHS phải unique theo khóa on/ignoring |
| <code>group_right</code> | Một LHS match nhiều RHS | LHS phải unique theo key |

Đối với vấn đề query rỗng, hãy kiểm từng vế:

~~~promql
count by(service,job) (http_errors:rate5m)
count by(service,job) (http_requests:rate5m)
~~~

Sau đó so nhãn có ý nghĩa. Nếu hai vế cùng có service nhưng RHS thiếu đúng nhãn join, cần xác định dữ liệu đầu vào hay hợp đồng join sai. **Không dùng group_left để lách matching duplicate:** khi RHS có nhiều series cùng key, đó thường là **error**, khác empty vector.

## 31. Set operators <code>and</code>, <code>or</code>, <code>unless</code> là phép chọn sự hiện diện

Ví dụ:

~~~text
LHS: container_cpu_cores{namespace="prod",pod="a"} = 0.8
RHS: kube_pod_status_ready{namespace="prod",pod="a"} = 0
~~~

Biểu thức:

~~~promql
container_cpu_cores
  and on(namespace,pod)
kube_pod_status_ready
~~~

**Vẫn giữ** container CPU của Pod a, vì set operator <code>and</code> chỉ xét **sự tồn tại series match key**, không coi RHS value=0 là false. Nếu yêu cầu Pod Ready:

~~~promql
container_cpu_cores
  and on(namespace,pod)
(kube_pod_status_ready == 1)
~~~

Lúc này RHS với value 0 bị phép so sánh **lọc bỏ trước**, nên LHS mất tương ứng. Đó là empty do điều kiện nghiệp vụ, không phải missing raw data.

Tương tự, <code>unless</code> loại series LHS khi RHS có key, còn <code>or</code> hợp các series theo matching labels. Khi debug, kiểm RHS sau mỗi phép lọc để biết series bị loại ở đâu.

## 32. So sánh thường và <code>bool</code> khác nhau

Cho:

~~~text
up{job="api",instance="a"} 1
up{job="api",instance="b"} 0
~~~

~~~promql
# Lọc: chỉ giữ instance a.
up{job="api"} == 1

# Bool: a=1, b=0 (đều là series đang tồn tại).
up{job="api"} == bool 1
~~~

Với <code>bool</code>, **chỉ những series đã tồn tại/match được** mới nhận giá trị 0 hoặc 1; không tự tạo sample cho target đã biến mất. Nếu đem kết quả <code>== bool 1</code> đưa vào <code>count()</code>, bạn có thể đếm cả những series 0. Đếm số target UP nên dùng:

~~~promql
count by(job) (up{job="api"} == 1)
~~~

**Caveat:** nếu không target nào UP, <code>count by(job)(...)</code> có thể không trả series cho job, thay vì trả job value 0. Nếu dashboard cần một dòng 0 cho job được mong đợi, phải thiết kế baseline/inventory và fallback thích hợp.

## 33. <code>absent()</code> và <code>absent_over_time()</code> có phạm vi rất cụ thể

~~~promql
# Không có bất kỳ up series đang hiện diện cho job api?
absent(up{job="api"})

# Không có sample nào của job api trong 10 phút?
absent_over_time(up{job="api"}[10m])
~~~

Khi không có dữ liệu, hàm có thể trả sample value=1 với nhãn suy từ equality matchers. Khi có ít nhất một series phù hợp, nó trả **empty vector**. Do đó:

- <code>absent(up{job="api"})</code> không phát hiện riêng <code>instance="b"</code> mất nếu instance a vẫn có series.
- Nếu target tồn tại và DOWN với <code>up=0</code>, <code>absent(up...)</code> không fire vì vẫn có sample.
- Nếu toàn bộ job đã biến mất khỏi discovery, absent có thể hữu ích, nhưng cần **expected job inventory** để phân biệt chủ đích scale-to-zero và sự cố.
- <code>absent_over_time</code> nhìn explicit window; nó có thể chưa fire nếu có một sample trong 10 phút trước.

Cảnh báo “mất một replica” cần biết replica đó **đáng lẽ phải tồn tại**, từ inventory/metadata/monitoring ngoài đường scrape, không thể chỉ dựa vào số series còn sống.

## 34. Vì sao <code>or vector(0)</code> không phải thuốc chữa mọi No data

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
  or vector(0)
~~~

Khi vế trái rỗng, query trên thường trả một sample **không nhãn** với value=0. Điều này có thể hữu ích cho một panel thống kê scalar **nếu ý nghĩa nghiệp vụ cho phép**. Nhưng:

1. Nếu exporter chết, 0 có thể bị hiểu nhầm là không có traffic.
2. Khi vế trái có **nhãn**, vế phải <code>vector(0)</code> có labelset rỗng, nên phép <code>or</code> có thể còn tạo thêm **một series không nhãn**, không tự điền các service/instance bị thiếu.
3. Query fallback không mang <code>service</code> để Alertmanager/Grafana route đúng.
4. Khi input có NaN, phép <code>or</code> dựa vào **sự hiện diện series**, không biến NaN thành 0.

Vì vậy, trong runbook **đầu tiên phân biệt data missing và value=0**, sau đó mới quyết định cách biểu diễn. Nếu SLI cần số 0 khi request rate thực sự bằng 0, hãy dùng một metric nguồn còn sống và baseline rõ; nếu exporter ngừng scrape, cần alert availability riêng.

## 35. Division trả rỗng, bằng 0 hay <code>NaN</code>?

Cho:

~~~text
errors{service="checkout"} = 0
all{service="checkout"} = 0
~~~

~~~promql
errors / on(service) all
~~~

Kết quả có thể là **series NaN** vì 0/0, khác với **empty vector** khi không có denominator hoặc hai vế không match nhãn.

| LHS | RHS | Kết quả |
|---|---|---|
| value 0, service checkout | value 4, service checkout | value 0 |
| value 0, service checkout | value 0, service checkout | NaN |
| value 1, service checkout | không có series | empty |
| value 1, job api | value 4, job proxy, không có modifier | empty |
| value 1, job api | value 4, job proxy, <code>on(service)</code> với service giống nhau | 0.25 nếu matching unique |

Đừng sửa denominator rỗng bằng <code>clamp_min(...,1)</code> nếu điều đó thay đổi định nghĩa ratio. Trước tiên thống nhất chính sách zero traffic và missing telemetry với người sở hữu SLO.

## 36. Recording rule có thể trễ hoặc chưa từng sinh series

Giả sử dashboard query:

~~~promql
service:http_requests:rate5m{service="checkout"}
~~~

nhưng raw data vẫn có:

~~~promql
sum by(service) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Có thể là:

- Rule file chưa được nạp hoặc reload thất bại.
- Rule group interval dài, evaluation chưa chạy tại thời điểm được hỏi.
- Rule expression trả empty vì input không đủ samples/missing labels.
- Rule definition ghi một metric name khác với dashboard.
- Rule group có evaluation failures/timeouts hoặc bị disable ở cấu hình.
- Output labels thay đổi (ví dụ <code>service</code> bị loại) làm selector recorded metric không match.
- Historical query nhìn khoảng **trước khi recording rule được tạo**; Prometheus không tự backfill recorded series cho quá khứ.

Các lệnh chỉ đọc:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=record'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
~~~

API config có thể chứa topology, thông tin nhạy cảm của hệ thống; giữ kết quả trong môi trường được cấp quyền. Có thể quan sát <code>prometheus_rule_evaluation_failures_total</code> và các metrics về rule group duration/iterations missed **nếu release xuất chúng**; không khẳng định rule chưa chạy chỉ vì metric chưa xuất ở một bản khác.

## 37. Rule eval interval khác scrape interval và query time

~~~text
Exporter scrape interval:    60s
Recording rule interval:     2m
Dashboard query_range step:  30s
Raw rate window:             5m
~~~

Recorded series được tạo **định kỳ**, nên một instant query ở mốc giữa hai lần evaluate sẽ lấy mẫu ghi gần nhất trong lookback. Nếu rule interval quá dài so với lookback hoặc rule evaluations liên tục bị bỏ qua/thất bại, selector recorded metric có thể rỗng; điều đó **không** nhất thiết có nghĩa raw exporter metrics mất.

Khi query quá khứ trước thời điểm deploy rule, không có recorded samples là đúng. Prometheus không tự backfill lịch sử chỉ vì có file recording rule mới. Nếu cần historical data, phải thiết kế quy trình backfill/remote storage theo change policy; không tự sửa TSDB trực tiếp.

## 38. Histogram: nhầm metric family hoặc mất nhãn <code>le</code>

Classic histogram:

~~~promql
# Raw bucket series:
http_request_duration_seconds_bucket{le="+Inf"}

# Đúng cho p95 theo service:
histogram_quantile(
  0.95,
  sum by(service,le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Query có thể không trả giá trị hữu ích vì:

1. Exporter dùng **native histogram**, không xuất classic <code>_bucket</code>.
2. Selector <code>le="0.5"</code> không match vì bucket boundary thật là <code>0.4</code>/<code>0.6</code>.
3. Aggregation **bỏ nhãn <code>le</code>** khiến classic histogram quantile không còn bucket dimension.
4. <code>rate(...[1m])</code> không đủ hai samples, làm bucket rates rỗng.
5. Các native histogram/float samples bị trộn, functions có thể bỏ samples và trả warnings/info.

Đầu tiên query bucket metric trực tiếp, kiểm <code>le</code>, số samples và sample types. Một phép <code>histogram_quantile</code> trả **NaN** vì thiếu buckets/không có observations cũng khác với đầu ra **empty vector** khi source hoàn toàn không có series; kiểm kết quả API trước khi chẩn đoán.

## 39. Sparse event metrics: Counter không được export liên tục

Exporter chỉ khởi tạo series khi có sự kiện:

~~~text
event_failures_total{type="timeout"}  # chưa từng có timeout: chưa có series
~~~

Khi chưa có event, selector rỗng không phải value 0, dù application vẫn khỏe. Counter được **khởi tạo trước bằng 0** cho các labels hữu hạn có thể giúp phân biệt “0 events” và “metric chưa từng xuất hiện”; nhưng không khởi tạo vô hạn series với labels như request_id/user_id.

Nếu exporter chỉ phát Counter ở đúng lúc event và ngừng phát ở scrapes tiếp theo, <code>rate</code> thường không đủ samples trong cửa sổ. Giải pháp tốt hơn là instrumentation **liên tục xuất Counter** với các labelsets hữu hạn và có ý nghĩa, hoặc có signal availability độc lập — không biến mọi missing Counter thành giá trị 0 trên dashboard.

## 40. Retention và remote storage: lịch sử có thể không còn ở datasource này

Khi query dữ liệu vài tuần trước trả empty:

~~~promql
http_requests_total offset 4w
~~~

hỏi:

- Local <code>--storage.tsdb.retention.time</code> và <code>--storage.tsdb.retention.size</code> còn giữ giai đoạn đó không?
- Grafana dùng datasource **local Prometheus**, Thanos Query, Mimir, VictoriaMetrics hay một query frontend khác?
- Remote read/datasource long-term có hoạt động và thực sự chứa metric đó không?
- Query range step/resolution có bị downsampling làm thiếu số mẫu cần tính <code>rate[W]</code> không?
- Recording rule đã tồn tại ở mốc đó hay được tạo sau?
- Raw samples bị drop bằng metric relabel/write relabel tại thời điểm ingest?

Empty trong local retention **không chứng minh** remote backend cũng mất dữ liệu. Ngược lại, dữ liệu có trong remote backend không bảo đảm **Prometheus local** tự truy vấn được nó. Ghi rõ datasource và retention để tìm đúng failure domain.

## 41. Timezone, Grafana time picker và Panel override

Một query trong Prometheus UI dùng thời gian UTC, còn người vận hành nhìn Grafana ở timezone khu vực, lại chọn “Last 15 minutes” với panel override riêng. Cùng biểu thức nhưng **khác interval start/end** có thể cho kết quả khác.

Checklist:

1. Chuyển mọi mốc sự cố sang RFC3339 UTC và ghi chính xác thời điểm.
2. Kiểm Grafana dashboard time picker và panel-specific relative time/time shift.
3. Kiểm Explore và Dashboard có dùng **cùng datasource UID**.
4. Mở Query Inspector lấy query sau interpolation, start, end, step, interval, Min step/Min interval.
5. Gửi lại truy vấn qua <code>/api/v1/query</code> với <code>time</code> cụ thể.
6. Chỉ so kết quả khi datasource, metric labels, query và timestamp thật sự trùng.

Lưu ý: một panel có transformation/field filter loại series sau khi API trả dữ liệu có thể hiển thị No data dù Prometheus query response không rỗng. Khi đó vấn đề nằm ở **visualization processing**, không phải lookback.

## 42. Cửa sổ <code>rate</code> nên chọn theo scrape cadence và yêu cầu phát hiện

| Scrape interval | Cửa sổ dễ rỗng | Điểm bắt đầu tương đối thực tế |
|---|---|---|
| 15s | <code>[15s]</code>, đôi khi <code>[30s]</code> khi scrape gap | <code>[1m]</code> hoặc window phù hợp |
| 30s | <code>[30s]</code> | <code>[2m]</code> |
| 60s | <code>[1m]</code> | <code>[4m]</code> đến <code>[5m]</code> |
| 2m | <code>[2m]</code> | <code>[8m]</code> hoặc dài hơn |
| 5m | <code>[5m]</code> | <code>[20m]</code> hoặc dài hơn |

Con số **4 × scrape_interval** là heuristic để có một vài mẫu và chịu một lần scrape mất; **không có đảm bảo tuyệt đối** khi targets down hoặc lag lớn. Window càng dài, kết quả càng mượt nhưng có thể che spikes, tăng độ trễ alert và làm SLO khó phản ánh short outages.

Khi rate vẫn rỗng, đo:

~~~promql
count_over_time(http_requests_total{job="api"}[5m])

# Kiểm series có >=2 samples trong range.
count_over_time(http_requests_total{job="api"}[5m]) >= 2
~~~

Phép so sánh <code>>= 2</code> mặc định là **filter**; series ít samples sẽ mất khỏi output. Điều đó không có nghĩa sample value của Counter bằng 0.

## 43. Phân biệt mất dữ liệu thực với biến mất do nhãn Pod

Kubernetes có Pod <code>checkout-7dd8a</code>, sau rollout đổi thành <code>checkout-9f55b</code>. Query:

~~~promql
container_cpu_usage_seconds_total{
  namespace="prod",
  pod="checkout-7dd8a"
}
~~~

sẽ rỗng sau khi Pod cũ stale, dù deployment vẫn chạy dưới Pod mới. Thay vì hardcode tên Pod dễ thay đổi:

~~~promql
sum by(namespace) (
  rate(container_cpu_usage_seconds_total{
    namespace="prod",
    container!="",
    container!="POD"
  }[5m])
)
~~~

Đây chỉ là một tổng CPU minh họa; phải lọc authoritative scrape job để tránh **double-count** nếu vừa có <code>/metrics/cadvisor</code> vừa có <code>/metrics/resource</code>. Muốn query theo workload, cần mapping đúng Pod→Deployment/owner labels; không suy từ regex Pod name trong môi trường có nhiều workloads.

**Tín hiệu chẩn đoán:** query theo namespace còn data nhưng selector theo một Pod cũ trống thì nhiều khả năng là lifecycle label churn, không phải mất toàn bộ TSDB.

## 44. Case study A — Thay scrape interval 15s thành 60s, rate panel trống

**Trước thay đổi:**

~~~text
scrape_interval = 15s
Panel expression = rate(http_requests_total[1m])
Expected samples/window ~4
~~~

**Sau thay đổi:**

~~~text
scrape_interval = 60s
Panel vẫn dùng rate(...[1m])
Expected usable samples/window ~1 (tùy phase/step)
Prometheus raw metric vẫn có samples.
~~~

### Điều tra

1. Dùng Targets API xác minh <code>scrapeInterval=1m</code>, health up.
2. Instant query <code>http_requests_total</code> còn samples.
3. Query <code>count_over_time(http_requests_total[1m])</code> thường bằng 1 (khi sample không nằm đúng biên bị loại).
4. Thử trong sandbox <code>rate(http_requests_total[5m])</code> tại cùng timestamp, so series/labels.
5. Kiểm Grafana đang nội suy <code>$__rate_interval</code> hay hardcode <code>[1m]</code>.

**Khắc phục đúng:** chọn cửa sổ rate chịu được scrape cadence và outage profile, cập nhật rules/panels qua change review, kiểm ảnh hưởng alert latency. Không tăng query lookback để “bù” cho <code>rate</code> chỉ có một sample: explicit range selector vẫn cần đủ mẫu riêng.

**Kết luận:** source data tồn tại; query trống do window toán học không đủ observations.

## 45. Case study B — Một nhãn <code>namespace</code> làm toàn bộ query biến mất

Một Pod có metadata namespace <code>payments</code> trong Kubernetes; metric endpoint:

~~~text
http_requests_total{job="api",service="checkout",code="200"} 9012
~~~

nhưng Grafana query:

~~~promql
sum(rate(http_requests_total{
  namespace="payments",
  service="checkout"
}[5m]))
~~~

được empty vì **không có nhãn namespace trong metric series**. Người vận hành lầm tưởng Kubernetes metadata luôn được Prometheus lưu như label.

### Điều tra

1. Bỏ matcher namespace: <code>http_requests_total{service="checkout"}</code>.
2. So labels raw từ <code>/api/v1/query</code> và nhãn target trong Targets API.
3. Kiểm <code>__meta_kubernetes_namespace</code> trong discovery và target relabel rules có chuyển nó sang <code>namespace</code> không.
4. Kiểm metrics có bị remote query layer gắn nhãn không có trên local hay không.
5. Chỉ thêm namespace label qua config/relabel đúng scope sau review (hoặc sửa consumer contract), không tạo một nhãn tùy ý bằng query để giả danh nguồn.

**Kết luận:** metadata Kubernetes và labels đã ingest vào TSDB là hai lớp; cùng tên namespace bên ngoài không đủ để selector match.

## 46. Case study C — Hai vế đều có samples, tỷ lệ lỗi vẫn rỗng

Fixtures:

~~~text
errors:rate5m{service="checkout",job="api"} 1
requests:rate5m{service="checkout",job="ingress"} 4
~~~

Query:

~~~promql
errors:rate5m / requests:rate5m
~~~

cho empty vì mặc định matching yêu cầu nhãn job bằng nhau. Dễ nhận nhầm thành “denominator = 0” rồi thêm <code>clamp_min</code>, nhưng vế phải không hề 0.

### Điều tra và sửa

~~~promql
# Kiểm riêng hai vế.
errors:rate5m
requests:rate5m

# Kiểm uniqueness theo service.
count by(service) (errors:rate5m)
count by(service) (requests:rate5m)

# Khi mỗi service đúng 1 series mỗi vế:
errors:rate5m / on(service) requests:rate5m
~~~

Expected <code>{service="checkout"} 0.25</code>. Nếu mỗi vế có nhiều series/service, phải quyết định aggregation/dedup đúng nghiệp vụ trước khi join; không dùng <code>group_left</code> tùy tiện.

**Kết luận:** empty vector có thể phát sinh **ở lớp vector matching**, dù không thiếu dữ liệu đầu vào.

## 47. Case study D — Pod thay tên, <code>up=1</code> nhưng query theo Pod cũ rỗng

Deployment rollout:

~~~text
Trước: pod="checkout-5d8c1"  (đã bị terminate)
Sau:   pod="checkout-8a6d3"  (đang Running)
~~~

Grafana filter cố định <code>pod="checkout-5d8c1"</code>. Sau staleness, query rỗng, dù job kubelet/cAdvisor vẫn có <code>up=1</code> và metrics của Pod mới.

### Các bước

1. So target/job ở Prometheus; <code>up=1</code> có thể chỉ là kubelet scrape thành công, không chứng minh Pod cũ vẫn tồn tại.
2. Query theo namespace/cluster mà **không** filter Pod cụ thể, kiểm labels hiện tại.
3. Đối chiếu Pod inventory, OwnerReferences/Deployment state (KSM khi có).
4. Cập nhật Grafana variables cho Pods hiện đang tồn tại, hoặc aggregate theo stable workload/owner label sau mapping đúng.
5. Giữ lịch sử Pod cũ theo retention; không chỉnh TSDB hoặc cố loại staleness marker.

**Kết luận:** metrics theo Pod UID/name có lifecycle; selector cứng cho một Pod đã xóa **nên** trả rỗng sau khi stale.

## 48. Case study E — Grafana mất đường biểu diễn, Prometheus API vẫn có dữ liệu

Một dashboard có time picker “Last 30d”, datasource Thanos Query và <code>step=1h</code>. Panel query:

~~~promql
rate(http_requests_total{service="checkout"}[1m])
~~~

Trong khi Prometheus local vẫn scrape mỗi 15s và truy vấn <code>rate(...[5m])</code> trên khoảng vài phút gần đây có dữ liệu.

Giả thuyết cần tách:

1. Datasource remote có lưu raw data ở mốc lịch sử không?
2. Thanos/backend đang trả samples đã downsample có khoảng cách lớn hơn 1m không?
3. Query range đánh giá tại các mốc step=1h không có đủ **hai samples trong [1m]** không?
4. Grafana Min step/resolution hoặc panel time shift có tạo timestamp khác không?
5. Grafana transformation đang loại series sau khi API đã trả samples không?

**Thử có kiểm soát:** cùng datasource, cùng start/end, so query raw metric và <code>count_over_time(metric[1h])</code>; chuyển sang cửa sổ phù hợp với resolution/downsampling nếu SLI cho phép. So với local datasource chỉ sau khi ghi rõ differences về retention và sample resolution.

**Kết luận:** No data trên Grafana có thể là vấn đề **query execution time/resolution/backend**, không phải exporter ngừng hoạt động.

## 49. Lab A — Phân biệt instant lookback với historical range

**Mục tiêu:** dự đoán kết quả bằng tay trước khi thử với Prometheus sandbox. Dữ liệu giả định:

~~~text
metric: queue_depth{job="worker"}
10:00:00  value 4
10:01:00  value 5
10:02:00  value 6
Không còn mẫu sau 10:02, giả định KHÔNG có stale marker
Lookback=5m
~~~

### Câu hỏi

1. Instant query tại **10:04:00** trả gì?
2. Instant query tại **10:08:00** trả gì?
3. <code>last_over_time(queue_depth[10m])</code> tại 10:08 trả gì?
4. <code>count_over_time(queue_depth[10m])</code> tại 10:08 trả gì?
5. Nếu có stale marker ở 10:03:00, instant query tại 10:04 trả gì?

### Đáp án có giải thích

| Câu | Kết quả |
|---|---|
| 1 | value **6** từ 10:02 vì vẫn trong lookback |
| 2 | **Empty vector**, sample cuối đã cách sáu phút |
| 3 | **value 6** từ range lịch sử có các samples trong 10m |
| 4 | **3 samples** tại 10:00, 10:01, 10:02 |
| 5 | **Empty vector** vì stale marker chặn việc giữ sample cũ |

**PASS lab A:** không nhầm <code>last_over_time</code> trả 6 với việc metric ở hiện tại vẫn tươi mới; phân biệt sample cũ hợp lệ theo range với instant stale.

## 50. Lab B — Vì sao <code>rate[1m]</code> rỗng ở scrape interval 1m?

Tạo một Counter giả định:

~~~text
t=10:00  http_requests_total{job="api"} 0
t=10:01  http_requests_total{job="api"} 60
t=10:02  http_requests_total{job="api"} 120
t=10:03  http_requests_total{job="api"} 180
~~~

Với Prometheus v3 range semantics tại **10:03**:

~~~promql
rate(http_requests_total[1m])
rate(http_requests_total[4m])
count_over_time(http_requests_total[1m])
count_over_time(http_requests_total[4m])
~~~

### Kết quả kỳ vọng

| Query | Expected |
|---|---|
| <code>count_over_time(metric[1m])</code> | 1 (chỉ sample 10:03 trong (10:02,10:03]) |
| <code>rate(metric[1m])</code> | Empty vector, vì thiếu hai samples |
| <code>count_over_time(metric[4m])</code> | 4 |
| <code>rate(metric[4m])</code> | ~1 request/s với Counter tăng đều, không reset |

**PASS lab B:** giải thích đúng biên trái mở, số sample và lý do rate cần hai samples. Không coi empty rate là traffic 0.

## 51. Lab C — Tìm nhãn thiếu từ một series thực

**Điều kiện:** có Prometheus được cấp quyền query, không cần quyền chỉnh scrape config.

### Bước 1 — Bắt đầu bằng selector hẹp

~~~promql
http_requests_total{job="api"}
~~~

Trong Table, ghi lại **đúng các labels tồn tại**, kể cả <code>job</code>, <code>instance</code>, <code>service</code>, <code>namespace</code>, <code>code</code>.

### Bước 2 — Thêm từng matcher

~~~promql
http_requests_total{job="api",service="checkout"}
http_requests_total{job="api",service="checkout",namespace="prod"}
http_requests_total{job="api",service="checkout",namespace=""}
http_requests_total{job="api",service="checkout",namespace=~".+"}
~~~

### Bước 3 — So với nhãn sau relabel

Dùng Targets API để thấy target labels, sau đó nếu cần xem config đã nạp qua API có quyền. Không cho rằng một <code>__meta_kubernetes_namespace</code> trong discoveredLabels tự động trở thành nhãn đã ingest.

**PASS lab C:** xác định chính xác **matcher nào loại toàn bộ series** và phân biệt label missing với label empty; đề xuất sửa target/metric relabel hoặc query dựa trên contract được chủ sở hữu xác nhận.

## 52. Lab D — Hai vế có dữ liệu nhưng join rỗng

Fixtures:

~~~text
left_errors{service="checkout",job="api"} 1
right_total{service="checkout",job="ingress"} 4
~~~

### Bước 1 — Query từng vế

~~~promql
left_errors
right_total
~~~

Cả hai có một series.

### Bước 2 — Chẩn đoán matching

~~~promql
left_errors / right_total

left_errors / on(service) right_total
~~~

Expected:

~~~text
Không modifier:   EMPTY (job labels khác nhau).
on(service):      {service="checkout"} 0.25, khi mỗi vế unique.
~~~

### Bước 3 — Dự đoán lỗi RHS duplicate

Nếu có thêm <code>right_total{service="checkout",job="proxy"} 4</code>, query <code>/ on(service)</code> không còn one-to-one unique; kết quả có thể là **matching cardinality error**, không phải empty. Cần aggregate RHS có nghĩa nghiệp vụ hoặc chọn một nguồn authoritative.

**PASS lab D:** phân biệt **no match**, **many-to-many error** và phép tính hợp lệ; không sửa bằng cách xóa ngẫu nhiên nhãn ở raw metrics.

## 53. Lab E — Ba trạng thái: target DOWN, target biến mất, metric bằng 0

Cho các fixtures:

~~~text
Scenario A: up{job="api",instance="a"} = 0
Scenario B: không có bất kỳ up{job="api"} nào
Scenario C: up{job="api",instance="a"} = 1
            http_error_count{job="api"} = 0
~~~

Đánh giá:

~~~promql
up{job="api"} == 0
absent(up{job="api"})
absent_over_time(up{job="api"}[10m])
http_error_count{job="api"} == 0
~~~

| Scenario | Ý nghĩa | Tín hiệu phù hợp |
|---|---|---|
| A | Target tồn tại, scrape thất bại | <code>up == 0</code> có sample |
| B | Không có target sample hiện tại, có thể bị gỡ | <code>absent(up)</code> nếu toàn job absent; inventory để biết expected |
| C | Target được scrape và metric ghi nhận 0 lỗi | Giá trị 0 của metric cụ thể, không phải No data |

Ở B, <code>absent_over_time</code> có thể chưa fire nếu series tồn tại trong 10m trước — không nhầm với immediate <code>absent</code>.

**PASS lab E:** thiết kế được **hai alerts độc lập** cho target-down và target-missing, giải thích vì sao zero counter không đồng nghĩa zero targets.

## 54. Lab F — So Grafana với API tại cùng mốc UTC

### Bước 1 — Ghi chứng cứ Grafana

~~~text
Datasource UID: ...
Dashboard timezone: ...
Panel time override: ...
Time picker UTC start/end: ...
Query sau macro interpolation: ...
Step thực tế: ...
Min interval / scrape interval: ...
~~~

### Bước 2 — Truy vấn API cùng datasource

~~~bash
# Sandbox example: dùng cùng query/time như Query Inspector.
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=rate(http_requests_total{job="api"}[5m])' \
  --data-urlencode 'start=2026-12-06T03:00:00Z' \
  --data-urlencode 'end=2026-12-06T04:00:00Z' \
  --data-urlencode 'step=60s'
~~~

### Bước 3 — Đối chiếu

1. API có series nhưng Grafana không hiển thị → xem panel transformations, field filters, legend, axes.
2. API trả empty tại một mốc, raw metric có samples lịch sử → xem rate window/step/lookback.
3. API local có nhưng remote datasource không → xem retention, query frontend/downsampling.
4. Query Inspector thực tế khác query trong editor do macros/template variables → ghi lại biểu thức **đã nội suy**.

**PASS lab F:** xác định được lỗi ở datasource/time selection/query engine hoặc visualization layer. Không dùng quyền ghi và không đưa token/headers nhạy cảm vào báo cáo.

## 55. Runbook 10 phút: từ No data đến nguyên nhân có bằng chứng

Mục đích runbook là đưa ra một **chuỗi kiểm tra**, không hứa chắc hoàn tất incident trong 10 phút. Các bước có thể cần lâu hơn khi source/datasource phức tạp; không sửa production trước khi phân loại.

### 1. Cố định thời điểm và nguồn

~~~text
Query nguyên văn:
Datasource/Prometheus version:
UTC eval time:
Grafana start/end/step:
Scrape interval / rule evaluation interval:
Expected metric + labelset:
Expected recent data hay historical data:
~~~

### 2. Kiểm lỗi API so với empty vector

Gửi instant query tại một timestamp. Đọc <code>status</code>, <code>resultType</code>, <code>result</code>, <code>warnings</code>. Nếu API báo parse/matching/timeout error, đây **không phải** một kết quả rỗng thông thường.

### 3. Query metric gốc rồi nới filters

~~~promql
http_requests_total
http_requests_total{job="api"}
http_requests_total{job="api",service="checkout"}
~~~

Ghi matcher đầu tiên khiến series biến mất. Không thử full inventory không kiểm soát trên TSDB lớn; bắt đầu từ job/metric đã biết.

### 4. Kiểm thời gian và samples

~~~promql
time() - timestamp(http_requests_total{job="api"})
count_over_time(http_requests_total{job="api"}[30m])
last_over_time(http_requests_total{job="api"}[30m])
~~~

Nếu instant empty nhưng range có data, kiểm lookback/stale/mốc thời gian; nếu rate empty, kiểm có **hai samples** trong cửa sổ và scrape interval thật.

### 5. Kiểm scrape/discovery

Targets API: health, lastError, scrapeUrl, labels/discoveredLabels. Phân biệt target **DOWN** với target **không còn trong discovery**. Khi target UP mà metric rỗng, kiểm exporter exposition và metric relabeling.

### 6. Kiểm labels đã ingest

Quan sát labelsets thật qua Table/API. Kiểm missing/empty labels, regex, case sensitivity, relabeling, <code>honor_labels</code>, external labels ở remote vs local datasource.

### 7. Chia query phức tạp thành nhiều vế

~~~promql
# Tử và mẫu:
sum by(service)(rate(http_requests_total{code=~"5.."}[5m]))
sum by(service)(rate(http_requests_total[5m]))
~~~

Nếu cả hai có data, kiểm matching keys, <code>on/ignoring</code>, cardinality và các phép lọc như <code>and</code>/<code>==</code>/<code>bool</code>.

### 8. Với recording rule hoặc alert, kiểm lifecycle

Đọc <code>/api/v1/rules</code>, rule group interval, failed evaluations và input selectors. Đừng chờ recorded metrics có dữ liệu ở khoảng **trước khi rule được tạo**.

### 9. Chỉ sửa đúng lớp và canary

- Rate window quá ngắn → chọn cửa sổ có đủ samples và độ nhạy hợp lý.
- Label mismatch → sửa producer/relabel/query contract dựa vào owner.
- Matching mismatch → aggregate/select đúng khóa, test uniqueness.
- Source mất → sửa scrape/target/permissions, không ép No data thành zero.
- Grafana step/datasource → sửa panel/datasource settings, không chạm TSDB.

### 10. Nghiệm thu bằng ba tín hiệu

**PASS** khi (1) dữ liệu tại mốc đánh giá trở lại hoặc sự vắng mặt được giải thích đúng, (2) expected labels/units/cardinality chính xác, và (3) alert riêng cho scrape failures/missing targets không bị che. Ghi lại nguyên nhân, thời điểm và tác động tới SLO/rules.

## 56. Câu hỏi tự đánh giá kèm đáp án

**1. Empty instant vector khác một sample bằng 0 như thế nào?**

**Đáp án:** empty vector không có series/sample nào phù hợp tại evaluation timestamp. Giá trị 0 là một sample **có hiện diện**, với nhãn và timestamp xác định.

**2. Lookback mặc định của instant selector Prometheus thường bao lâu?**

**Đáp án:** khoảng **5 phút**, có thể cấu hình bằng <code>--query.lookback-delta</code> hoặc per-query <code>lookback_delta</code>.

**3. Lookback 5m có nghĩa phải đợi 5m sau scrape fail mới mất series không?**

**Đáp án:** không. Stale marker có thể khiến series biến mất sớm hơn, và các exporter dùng explicit timestamps có chi tiết khác.

**4. Một metric hiện tại rỗng nhưng <code>last_over_time(metric[30m])</code> có giá trị: kết luận gì?**

**Đáp án:** có ít nhất một sample trong lịch sử 30m; không chứng minh nguồn hiện đang còn phát hoặc scraper khỏe.

**5. <code>metric[5m]</code> có phải lời gọi range query API không?**

**Đáp án:** không. Đây là range selector PromQL cho một evaluation timestamp; <code>/query_range</code> thực hiện nhiều lần evaluate cách nhau theo <code>step</code>.

**6. <code>step</code> 60s và window <code>[5m]</code> có cùng ý nghĩa không?**

**Đáp án:** không. Step là khoảng cách giữa các evaluation timestamps, còn 5m là cửa sổ data cho mỗi phép tính.

**7. Vì sao <code>rate(counter[1m])</code> có thể rỗng khi scrape interval 60s?**

**Đáp án:** range 1m có thể chỉ chứa **một sample**, còn <code>rate</code> cần ít nhất hai samples.

**8. Bắt đầu thiết kế rate window theo scrape cadence thế nào?**

**Đáp án:** thường dùng heuristic khoảng **4× scrape interval** để có đủ samples và chịu một gap, rồi điều chỉnh theo SLO/signal latency và kiểm thực tế.

**9. Trong Prometheus v3, biên range <code>[5m]</code> được chọn như thế nào?**

**Đáp án:** **trái mở, phải đóng**: samples có timestamp thuộc (t−5m,t], không gồm mẫu đúng tại biên trái.

**10. Vì sao cần biết phiên bản Prometheus khi so query sát biên thời gian?**

**Đáp án:** v3 thay đổi range/lookback boundary so với v2; cùng samples sát biên có thể cho output khác.

**11. <code>timestamp(metric)</code> giúp gì khi debug?**

**Đáp án:** lấy timestamp của sample được instant selector chọn, từ đó tính <code>time() - timestamp(metric)</code> để biết tuổi của mẫu còn hiện diện.

**12. Vì sao <code>time() - timestamp(metric)</code> không phát hiện mọi metric mất?**

**Đáp án:** khi selector đã stale/rỗng, hàm timestamp cũng không có series, nên không sinh giá trị “tuổi vô hạn”.

**13. <code>count_over_time(metric[30m])</code> trả gì?**

**Đáp án:** số samples có trong 30m của mỗi series, nếu có, không phải số lượng targets hoặc request rate.

**14. <code>present_over_time(metric[30m])</code> có chứng minh sample mới nhất còn tươi không?**

**Đáp án:** không. Nó chỉ xác nhận có ít nhất một sample trong window; có thể là mẫu cũ.

**15. `offset 1h` có ý nghĩa gì?**

**Đáp án:** đọc dữ liệu ở mốc lùi một giờ so với evaluation timestamp, giúp đối chiếu hiện tại với quá khứ.

**16. <code>@ 1735689600</code> khác <code>offset 1h</code> ở đâu?**

**Đáp án:** <code>@</code> neo mốc tuyệt đối (Unix timestamp), còn <code>offset</code> dịch mốc tương đối.

**17. Nếu <code>up{job="api"}</code> rỗng nhưng Targets API không có job api thì điều tra gì?**

**Đáp án:** target discovery, selector, target relabeling, job đã bị gỡ, namespace/scope; không mặc định exporter trả 500.

**18. Nếu <code>up{job="api"}=0</code>, điều đó nói gì?**

**Đáp án:** target đã được biết nhưng lần scrape thất bại; xem lastError để phân biệt TLS, HTTP, timeout hoặc exposition parse error.

**19. Nếu <code>up=1</code> nhưng metric ứng dụng rỗng, có thể vì sao?**

**Đáp án:** exporter không xuất metric, metric name/label đổi, <code>metric_relabel_configs</code> drop, hoặc query time/filter sai.

**20. <code>/api/v1/series</code> liệt kê một labelset có chứng minh instant query hiện tại có sample không?**

**Đáp án:** không. Metadata API có thể trả series không có sample trong range hoặc series đã bị delete; phải query samples thực.

**21. PromQL regex <code>service=~"api"</code> có match <code>"checkout-api"</code> không?**

**Đáp án:** không. Regex matcher được neo toàn chuỗi; dùng exact matcher phù hợp hoặc regex <code>.*api.*</code> nếu thật sự cần contains.

**22. Nhãn <code>namespace=""</code> có match series không có label namespace không?**

**Đáp án:** có. Matcher match empty string cũng match missing labels.

**23. Muốn chọn series có namespace thực sự không rỗng thì dùng gì?**

**Đáp án:** <code>namespace=~".+"</code> là một phép kiểm hữu ích, vì không match missing/empty.

**24. <code>namespace!="prod"</code> có chỉ chọn các namespace khác prod được gắn nhãn không?**

**Đáp án:** không. Nó còn có thể match series thiếu namespace, vì missing label được xử lý như empty đối với matcher phù hợp.

**25. Nhãn <code>__meta_kubernetes_namespace</code> có tự lưu vào TSDB không?**

**Đáp án:** không. Đây là discovery label, cần relabel để tạo nhãn thông thường như <code>namespace</code>.

**26. <code>metric_relabel_configs</code> có áp dụng cho tự sinh <code>up</code> không?**

**Đáp án:** không. Vì vậy <code>up=1</code> không chứng minh mọi exported metric đã được ghi.

**27. <code>honor_labels</code> có thể làm bộ lọc job đổi kết quả không?**

**Đáp án:** có. Khi exporter/target conflict, nhãn có thể bị đổi thành <code>exported_job</code> hoặc exporter label được giữ tùy chính sách.

**28. <code>external_labels.cluster</code> có luôn hiện trong local PromQL không?**

**Đáp án:** không. External labels chủ yếu áp khi gửi data/alerts ra bên ngoài, không tự động thêm vào mọi local TSDB series.

**29. Vì sao <code>sum by(service)</code> và <code>sum without(instance)</code> có thể khác nhau?**

**Đáp án:** <code>by</code> chỉ giữ các nhãn liệt kê, <code>without</code> chỉ loại một số nhãn và giữ các nhãn mới như region.

**30. Hai vế của phép chia có samples nhưng output rỗng: nguyên nhân nổi bật?**

**Đáp án:** labels không match theo quy tắc vector matching; cần kiểm keys, values và cardinality trước khi sửa toán học.

**31. <code>on(service)</code> có tự gộp nhiều series cùng service không?**

**Đáp án:** không. Nếu matching cardinality không hợp lệ, engine có thể báo lỗi. Phải aggregate/normalize trước theo nghiệp vụ.

**32. <code>group_left</code> có cho phép nhiều RHS series cùng join key không?**

**Đáp án:** không. Bên “one” phải unique theo khóa; duplicate RHS có thể gây matching error.

**33. <code>and on(service)</code> có xét RHS value 0 như false không?**

**Đáp án:** không. Set operator <code>and</code> xét sự tồn tại RHS series match key; dùng filter <code>RHS == 1</code> trước nếu muốn giá trị có nghĩa.

**34. <code>up == bool 1</code> có tạo sample 0 cho target chưa từng tồn tại không?**

**Đáp án:** không. Nó chỉ tạo 0/1 cho những series đầu vào hiện diện.

**35. <code>absent(up{job="api"})</code> có phát hiện mỗi replica thiếu không?**

**Đáp án:** không. Nếu job vẫn còn một up series, absent trả empty; cần expected inventory theo replica.

**36. `or vector(0)` có luôn là cách đúng để chữa No data không?**

**Đáp án:** không. Nó có thể che lỗi telemetry, tạo sample không nhãn và không điền những labelsets mất.

**37. Kết quả của 0/0 trong một phép chia vector đã match là gì?**

**Đáp án:** thông thường là một sample **NaN**, không phải empty vector; cần kiểm response/API warnings và zero-traffic policy.

**38. Vì sao recording rule selector có thể rỗng dù raw PromQL có dữ liệu?**

**Đáp án:** rule chưa load, chưa evaluate, fail, khác metric name/labels, interval, hoặc query mốc trước khi rule được tạo.

**39. Classic histogram quantile cần nhãn nào còn lại sau bucket aggregation?**

**Đáp án:** cần giữ <code>le</code> trong <code>sum by(...,le)</code>, sau đó <code>histogram_quantile</code> tính quantile và loại <code>le</code> khỏi output.

**40. Trước khi chốt “mất dữ liệu”, cần ba bằng chứng gì?**

**Đáp án:** (1) datasource/UTC evaluation timestamp và actual API result; (2) raw samples/scrape/labelsets thật; (3) nơi expression mất kết quả: time range/lookback, selector labels hay vector matching/filters.

## 57. Bảng chẩn đoán nhanh: triệu chứng, phép kiểm và hành động tiếp theo

| Triệu chứng | Phép kiểm đầu tiên | Nhóm nguyên nhân |
|---|---|---|
| Metric hiện tại rỗng, 10 phút trước có | <code>metric offset 10m</code>, target state | Lookback/staleness/target lifecycle |
| Instant rỗng, <code>last_over_time[30m]</code> có | Sample timestamp + staleness | Series không còn tươi |
| <code>rate[1m]</code> rỗng, raw Counter có | <code>count_over_time[1m]</code> | Thiếu hai samples trong range |
| Dashboard dài hạn trống nhưng short-range có | Query Inspector step + backend resolution | Query range/downsampling |
| Chỉ biến mất khi thêm namespace matcher | Query labelsets thực, nới filters | Label missing/wrong value |
| Label <code>job</code> không như mong đợi | Target labels, honor_labels | Exported vs target conflict |
| Local query không thấy cluster | External labels vs local TSDB | Sai datasource/label scope |
| <code>up=1</code>, application metric rỗng | Raw endpoint + metric relabel | Metric không xuất/đã drop |
| <code>up=0</code> | Targets API lastError | Scrape thất bại |
| Không còn <code>up</code> | Targets list/discovery/inventory | Target đã bị loại hoặc stale |
| Hai vế phép chia có data, phép chia rỗng | So raw labelsets, <code>on/ignoring</code> | Vector matching |
| Join báo many-to-many | <code>count by(keys)</code> hai vế | Cardinality error, không phải empty |
| <code>and</code> trả nhiều hơn kỳ vọng | RHS filter value trước set op | Presence-based matching |
| <code>==</code> trả ít series | So với <code>== bool</code> | Comparison filter |
| Tỷ lệ lỗi hiện NaN | Kiểm denominator, <code>0/0</code> | Zero traffic, không phải No data |
| <code>absent</code> không fire khi một replica mất | Expected inventory theo instance | Scope của absence test |
| Recorded metric mất nhưng raw rate còn | Rules API, eval failures/interval | Rule chưa ghi samples |
| Histogram p95 rỗng/NaN | Metric family, <code>le</code>, buckets/rate window | Classic/native mismatch |
| Pod dashboard trống sau rollout | Query namespace và Pod names hiện tại | Label churn |
| <code>/series</code> có metric, instant rỗng | Query actual samples/time | Metadata không đồng nghĩa data hiện tại |
| Grafana No data, API có values | Query Inspector, transformations | Visualization layer |

Khi điều tra, thay đổi **một giả thuyết mỗi lần** và giữ truy vấn ban đầu. Nếu sửa selector, window, datasource và rules cùng lúc, bạn có thể làm dashboard có dữ liệu nhưng không biết nguyên nhân thật, khó ngăn tái phát.

## 58. Checklist nghiệm thu quy trình xử lý query rỗng

| Nhóm | Điều kiện đạt |
|---|---|
| **Thời gian** | Đã ghi UTC evaluation timestamp, datasource UID và Prometheus version? |
| Thời gian | Biết time picker, panel overrides, query_range start/end/step? |
| Thời gian | Phân biệt explicit range selector và default instant lookback? |
| Thời gian | Đã kiểm stale markers và trường hợp exporter có own timestamps? |
| Thời gian | Đã xét Prometheus v2/v3 range-boundary semantics? |
| **Samples** | Raw metric có sample tại đúng thời điểm không? |
| Samples | Đã chạy <code>count_over_time</code> cho cửa sổ nghi ngờ? |
| Samples | <code>rate</code> có ít nhất hai samples đúng series? |
| Samples | Đã phân biệt empty vector, zero, NaN và API error? |
| Samples | Đã kiểm Counter/Gauge/histogram semantics không? |
| **Scrape** | Target còn tồn tại trong discovery và trạng thái health đúng? |
| Scrape | Đã đọc <code>lastError</code>, scrape URL, interval và timeout? |
| Scrape | Đã kiểm exporter thực sự phát metric cần tìm? |
| Scrape | Đã kiểm target/metric relabeling không đổi hoặc drop labels? |
| Scrape | Hiểu <code>up=1</code> không chứng minh application metric tồn tại? |
| **Labels** | Metric name/labels đã đối chiếu từ actual sample, không đoán từ Pod metadata? |
| Labels | Có phân biệt missing label, empty label và matcher không? |
| Labels | Regex anchored/case sensitivity đúng? |
| Labels | Đã kiểm <code>honor_labels</code> và exported_job/exported_instance khi relevant? |
| Labels | Đã phân biệt external labels của remote với local TSDB? |
| Labels | Aggregation <code>by/without</code> giữ đúng nhãn business? |
| **Matching** | Hai vế của vector op đã chạy riêng và có data? |
| Matching | <code>on/ignoring</code> dùng khóa có ý nghĩa/unique? |
| Matching | Không nhầm matching error với empty vector? |
| Matching | Set ops <code>and/unless</code> và comparison <code>bool</code> được hiểu đúng? |
| **Absence** | Có expected target/instance inventory để biết lúc nào missing là lỗi? |
| Absence | <code>up==0</code> và <code>absent(up)</code> có alerts riêng khi phù hợp? |
| Absence | Không dùng <code>or vector(0)</code> che source-down/No data? |
| **Rules** | Rule metric tồn tại, group được load, eval interval/failures được kiểm? |
| Rules | Không mong có recorded series trước khi rule được tạo? |
| **Backend** | Retention/remote read/downsampling phù hợp historical query? |
| Backend | Query frontend/datasource resolution không làm rate window thiếu samples? |
| **Grafana** | Query sau interpolation và resultType đã đối chiếu với API? |
| Grafana | Transformations/field filters không loại output hợp lệ? |
| **Release** | Đã thử canary read-only và test nhãn, giá trị, cardinality ở mốc đúng? |
| Release | Đã ghi root cause, tác động tới dashboard/rules/alerts/SLO và owner? |

**PASS cuối cùng:** người vận hành có bằng chứng rõ rằng query rỗng do **time/sample**, **label/selector**, **binary operator**, hay **visualization/backend**; sửa đúng nguyên nhân và không tạo trạng thái “0 giả” che missing telemetry.

## 59. Tài liệu tham khảo chính thức

Tài liệu cần được đối chiếu theo **Prometheus/Grafana version đang chạy**:

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range selectors, lookback delta, staleness, label matching, offset/@ và subquery syntax.
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): <code>by</code>/<code>without</code>, arithmetic matching, <code>on/ignoring</code>, <code>group_left/right</code>, comparison <code>bool</code>, set operators và no-match handling.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>timestamp</code>, <code>rate</code>, <code>count_over_time</code>, <code>last_over_time</code>, <code>present_over_time</code>, <code>absent</code>, <code>absent_over_time</code> và histograms.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/query</code>, <code>/query_range</code>, <code>/targets</code>, <code>/series</code>, <code>/label/.../values</code>, <code>/rules</code> và kết quả vector/matrix.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape interval/timeout, <code>relabel_configs</code>, <code>metric_relabel_configs</code>, <code>honor_labels</code>, <code>external_labels</code>, target metadata và recording rule files.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): định kỳ evaluate, metric name/labels và cơ chế nạp rule groups.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): target identity, <code>up</code>, scrape-generated series và cách phân biệt job/instance.
- [Prometheus — v3 Migration guide](https://prometheus.io/docs/prometheus/latest/migration/): thay đổi left-open range/lookback và regex matching newline.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): retention time/size, historical data, local TSDB lifecycle.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): mock samples, <code>eval_time</code>, stale marker fixtures và kiểm expected outputs của PromQL.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): datasource configuration, query editor và thông số scraping/rate intervals.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): <code>$__interval</code>, <code>$__rate_interval</code>, Query Inspector và Query type.
- [Grafana — Troubleshoot panels](https://grafana.com/docs/grafana/latest/panels-visualizations/panel-troubleshooting/): kiểm panel, data, transformations và lỗi visualization.

Các URL <code>http://127.0.0.1:9090</code>, nhãn <code>api/checkout/prod</code>, timestamp, sample values và target names là **minh họa**. Những lệnh curl là GET/read-only; production có thể yêu cầu HTTPS/auth/RBAC, và không có credential thực hoặc thay đổi runtime nào trong tài liệu này.

## 60. Kết luận

Một PromQL query **trả rỗng** không tự nói dữ liệu đã mất. Nó thường chỉ ra rằng **không có sample hợp lệ tại evaluation time**, bộ chọn **không match labelset nào**, hoặc **các phép toán/filter loại mọi series ở bước sau**. Muốn xử lý nhanh, cố định thời điểm UTC và datasource, query raw metric, xem <code>timestamp</code>/<code>count_over_time</code>/<code>last_over_time</code>, đối chiếu scrape health, rồi mở từng matcher và phép toán một cách có kiểm soát.

Về **thời gian**, cần phân biệt default lookback 5m với explicit range, stale markers với mẫu cũ, <code>query_range step</code> với cửa sổ <code>[W]</code>, và nhớ <code>rate</code> cần ít nhất hai samples. Về **nhãn**, đừng nhầm Kubernetes <code>__meta_*</code> với nhãn trong TSDB, không coi external labels là nhãn local, không nhầm <code>namespace=""</code> với một namespace thực, và xác minh <code>by/without</code>, <code>honor_labels</code> và relabeling sau ingestion. Về **toán tử**, hai vế đều có dữ liệu vẫn có thể không match; <code>and</code> xét sự hiện diện, <code>bool</code> chỉ tạo 0/1 cho series đã có và <code>absent</code> có phạm vi theo selector chứ không biết expected replicas.

Cuối cùng, **No data ≠ 0 ≠ NaN ≠ lỗi query**. Không dùng <code>or vector(0)</code> để che exporter/recording-rule failures; luôn có cảnh báo target-down và missing-target phù hợp. Với Grafana/remote backends, phải so đúng datasource, UTC time, step và resolution trước khi kết luận. Chẩn đoán đạt khi xác định được **bước nào làm mất series**, khôi phục hoặc giải thích đúng output contract (labels, values, freshness), và giữ được tín hiệu cảnh báo khi telemetry thật sự biến mất.
