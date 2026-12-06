# Quan hệ giữa chu kỳ thu thập, đánh giá quy tắc và truy vấn

## Mục tiêu bài học

Sau bài này, người học có thể:

1. Phân biệt ba nhịp thời gian độc lập trong Prometheus: **thu thập (scrape)**, **đánh giá quy tắc (rule evaluation)** và **truy vấn PromQL**.
2. Giải thích một giá trị hiển thị trên Grafana hoặc một cảnh báo được tính từ những mẫu dữ liệu nào, vào thời điểm nào và vì sao có độ trễ.
3. Chọn khoảng thu thập, khoảng đánh giá, cửa sổ PromQL và bước truy vấn phù hợp với độ phân giải, mức trễ, tải và ngân sách lưu trữ.
4. Xác định nguyên nhân của dữ liệu trống, biểu đồ răng cưa, cảnh báo trễ hoặc các lần đánh giá quy tắc bị bỏ lỡ.

Bài học thuộc phần **Kiến trúc** của `OBSERVABILITY_METRICS_PROMETHEUS`. Prometheus vận hành một hệ thống metrics dạng chuỗi thời gian: tìm target qua service discovery và relabeling, định kỳ scrape endpoint, gắn nhãn và lưu mẫu vào TSDB, thực thi PromQL, recording rules và alerting rules, rồi phục vụ Grafana hoặc chuyển cảnh báo đến Alertmanager. Hiểu quan hệ thời gian giữa các hoạt động này là điều kiện để thiết kế giám sát chính xác và kiểm soát cardinality, hiệu năng.

## 1. Ba nhịp thời gian trong cùng một kiến trúc

`scrape_interval`, `evaluation_interval` và thời điểm/`step` của truy vấn trả lời ba câu hỏi khác nhau:

| Hoạt động | Đồng hồ điều khiển | Đầu vào | Đầu ra | Điều cần nhớ |
| --- | --- | --- | --- | --- |
| **Scrape** | `scrape_interval` trong cấu hình toàn cục hoặc từng `scrape_config` | Endpoint `/metrics` của target đã được discovery và relabel | Các sample kèm nhãn, timestamp được ghi vào TSDB; trạng thái `up` | Tạo ra **dữ liệu gốc** để những phần sau đọc |
| **Rule evaluation** | `evaluation_interval` toàn cục hoặc `interval` riêng của từng rule group | Các truy vấn PromQL đọc dữ liệu đã có trong TSDB tại thời điểm đánh giá | Recording rule tạo **chuỗi thời gian mới**; alerting rule cập nhật trạng thái cảnh báo | Không tự gọi `/metrics` và không đợi một scrape cụ thể hoàn tất |
| **PromQL query** | Thời điểm yêu cầu query; với range query còn có `start`, `end` và `step` | Chuỗi dữ liệu gốc và dữ liệu từ recording rule đã lưu trong TSDB | Instant vector, range graph, scalar... trả cho API, Prometheus UI, Grafana | Có thể truy vấn bất kỳ lúc nào, độc lập với hai lịch trên |

Ba hoạt động liên quan theo **dữ liệu**, không theo một đồng hồ chung. Đổi chu kỳ thu thập không tự động đổi lịch rule group hay tốc độ làm mới bảng Grafana.

```mermaid
flowchart LR
    A["Exporter / ứng dụng<br/>/metrics"] -->|scrape_interval| B["Prometheus scrape manager"]
    D["Service discovery +<br/>relabeling"] --> B
    B -->|ghi sample| C[("TSDB + WAL")]
    C -->|đọc PromQL theo lịch| E["Rule evaluator<br/>evaluation_interval / group interval"]
    E -->|recording rules ghi sample mới| C
    E -->|alert pending / firing| F["Alertmanager"]
    C -->|/api/v1/query hoặc /query_range| G["Query engine / API"]
    G --> H["Grafana / Prometheus UI"]
```

**Phân biệt hai kiểu truy vấn PromQL:** rule evaluator là một bên sử dụng công cụ truy vấn theo lịch; người dùng và dashboard gọi công cụ đó theo yêu cầu. Cùng một biểu thức PromQL có thể được tính tại các thời điểm khác nhau và cho kết quả khác nhau, vì các mẫu dữ liệu đã thu thập có thể thay đổi.

## 2. Chu kỳ thu thập: khi nào một giá trị thực sự xuất hiện?

Prometheus lấy metric bằng cách gọi endpoint target tại các mốc scrape. Khi scrape thành công, các sample có timestamp và bộ nhãn nhận dạng chuỗi, ví dụ:

```text
http_requests_total{job="demo-api",instance="localhost:8080",code="200"} 12035
```

Với `scrape_interval: 15s`, **mục tiêu cấu hình** là thu thập khoảng mỗi 15 giây cho target đó. Thời gian thực tế có thể chênh do lịch thực thi, độ trễ mạng, exporter xử lý chậm hoặc scrape thất bại. Không thể giả định một target luôn có sample đúng tại các mốc `:00`, `:15`, `:30`, `:45`.

- `scrape_timeout` giới hạn thời gian chờ của một lần scrape và **không được lớn hơn** khoảng scrape của target.
- Khi scrape target thất bại, metric `up{job=...,instance=...}` do Prometheus tạo có giá trị `0` cho lần đó; thành công là `1`. `up` không chứng minh mọi metric ứng dụng đều đúng.
- Các mẫu metric ứng dụng không được trả về có thể trở thành **stale**; target biến mất khỏi discovery khác với target còn tồn tại nhưng scrape lỗi.
- `relabel_configs` quyết định target và nhãn **trước** scrape; `metric_relabel_configs` lọc/biến đổi một số sample **sau** scrape trước khi ghi. Hai bước này không tạo ra lịch thu thập mới.
- Sample đã ghi là dữ liệu lịch sử: Prometheus không tự cập nhật số cũ khi exporter thay đổi giữa hai lần scrape.

Ví dụ exporter báo counter tăng từ `100` lên `160` trong 15 giây, nhưng Prometheus chỉ thấy các sample ở hai đầu khoảng. Với counter, `rate(...[5m])` tính tốc độ trung bình theo các điểm dữ liệu trong cửa sổ, có xử lý reset counter và ngoại suy; nó không quan sát được từng request xảy ra bên trong khoảng scrape.

## 3. Chu kỳ đánh giá: rules đọc những mẫu đã có

`evaluation_interval` quy định nhịp mặc định để đánh giá **recording rules** và **alerting rules**. Từng rule group có thể ghi `interval` riêng để ghi đè mặc định. Các quy tắc trong cùng nhóm sử dụng cùng một thời điểm đánh giá; theo cơ chế thông thường, chúng thực thi tuần tự nên rule phía sau có thể sử dụng kết quả recording rule phía trước. Các nhóm có thể chạy độc lập. Một số phiên bản/cấu hình có tính năng thực thi đồng thời các rule không phụ thuộc nhau, nhưng không nên mặc định dựa vào khả năng đó.

Tại mốc đánh giá `t_eval`, một recording rule thực thi biểu thức PromQL với thời điểm đó và ghi kết quả thành sample của một metric mới. Ví dụ:

```promql
sum by (job) (rate(http_requests_total[5m]))
```

Nếu được lưu bởi recording rule tên `job:http_requests:rate5m`, chuỗi mới sẽ có sample theo **nhịp rule group**, chẳng hạn mỗi 30 giây, dù các chuỗi `http_requests_total` gốc được scrape mỗi 15 giây. Query trực tiếp vào metric recording này chỉ thấy những kết quả **đã được tính và ghi**; query dashboard nhanh hơn không khiến recording rule chạy lại.

Alerting rules cũng đánh giá bằng PromQL, nhưng cập nhật trạng thái `inactive → pending → firing`:

- Khi biểu thức lần đầu trả ra một chuỗi thỏa điều kiện, alert có thể vào `pending` nếu có `for`.
- `for: 5m` yêu cầu điều kiện tiếp tục thỏa qua các lần đánh giá trong ít nhất khoảng thời gian đó. Thời điểm trở thành `firing` phụ thuộc lịch đánh giá, không chính xác tuyệt đối đến từng mili giây.
- `keep_firing_for` (nếu cấu hình) có thể duy trì trạng thái firing một thời gian sau khi điều kiện không còn thỏa, giúp giảm cảnh báo chập chờn.
- Prometheus gửi alert firing đến Alertmanager; thời gian nhóm/thông báo trong Alertmanager là một tầng trễ khác.

Nếu một rule group đánh giá quá lâu so với `interval`, lần đánh giá kế tiếp của **chính nhóm đó** có thể bị bỏ qua. Recording series sẽ có khoảng trống; alert có thể phản ứng chậm. Vì thế cần giám sát thời lượng đánh giá và số lần đánh giá bị bỏ lỡ.

## 4. Chu kỳ truy vấn: nhìn dữ liệu tại thời điểm nào?

### 4.1 Instant query

`/api/v1/query` chạy một biểu thức tại một **thời điểm đánh giá** `t_query`, mặc định là thời điểm nhận truy vấn nếu không truyền `time`. Ví dụ:

```promql
http_requests_total{job="demo-api"}
```

Với bộ chọn instant vector thông thường, Prometheus dùng **mẫu mới nhất có timestamp không vượt quá `t_query`**, trong khoảng tìm ngược (`lookback delta`) hợp lệ. Mặc định khoảng tìm ngược thường là **5 phút** và có thể cấu hình; nếu series đã được đánh dấu stale, Prometheus không tiếp tục dùng mẫu cũ sau dấu stale đó. Điều này giải thích vì sao query lúc 10:00:20 có thể đang hiển thị giá trị của sample 10:00:15, hoặc không còn series nào dù trước đó đã có dữ liệu.

### 4.2 Range query và `step`

`/api/v1/query_range` chạy biểu thức nhiều lần tại các mốc từ `start` đến `end`, cách nhau `step`. Ví dụ `step=30s` yêu cầu điểm đồ thị tại 10:00:00, 10:00:30, 10:01:00... Các mốc này là **mốc tính kết quả PromQL**, không phải lệnh scrape target vào những thời điểm tương ứng.

- `step=10s` trên dữ liệu scrape mỗi 30 giây có thể trả nhiều điểm bằng nhau cho gauge/instant selector; tăng số điểm query mà không tạo thêm dữ liệu gốc.
- `step=5m` trên dữ liệu scrape mỗi 15 giây có thể bỏ qua biến động ngắn khi thể hiện trên đồ thị; các sample gốc vẫn còn trong TSDB (trong thời gian retention).
- Grafana có lịch **refresh** panel riêng (ví dụ 10 giây) và tự chọn/chỉnh `step` dựa vào độ dài khoảng thời gian, kích thước panel, Min step. Refresh 10 giây không có nghĩa Prometheus scrape hoặc đánh giá rule mỗi 10 giây.
- Một range selector như `metric[5m]` là **cửa sổ dữ liệu đầu vào** lùi 5 phút ở *mỗi* mốc đánh giá; nó khác với `step=30s` là **khoảng cách giữa các mốc đầu ra**.

### 4.3 Rate cần cửa sổ đủ dài

`rate(counter[window])` cần ít nhất hai sample phù hợp trong cửa sổ để tính tốc độ; cửa sổ quá ngắn so với khoảng scrape dễ dẫn đến `No data`, nhiều khoảng trống hoặc kết quả thiếu ổn định.

Quy tắc vận hành hữu ích là dùng cửa sổ cho rate ít nhất khoảng **4 lần chu kỳ scrape**, và thường dài hơn để chịu được scrape trễ hoặc mất mẫu. Với `scrape_interval=15s`, `rate(http_requests_total[5m])` thường vững hơn `rate(...[15s])`. Cửa sổ dài làm mượt số liệu và cũng khiến thay đổi đột ngột thể hiện chậm hơn. Với alert muốn phát hiện nhanh, chọn cửa sổ dựa trên độ nhạy và tỷ lệ nhiễu chấp nhận được.

Trên Grafana, `$__rate_interval` là **biến của Grafana**, thông thường tính từ `max($__interval + scrape_interval, 4 * scrape_interval)`. Cần cấu hình scrape interval của data source hoặc Min step phù hợp với target thực tế. **Không chép biến Grafana này vào file recording/alerting rules** chạy trực tiếp trong Prometheus; ở đó nên dùng cửa sổ cụ thể như `[5m]`.

## 5. Ví dụ timeline: ba hoạt động không đồng bộ

Giả sử có lịch **minh họa lý tưởng** dưới đây; các mốc được chọn để thấy rõ sự lệch pha, không phải cam kết scheduler thực tế:

- Target scrape thành công mỗi 15 giây tại `10:00:00`, `10:00:15`, `10:00:30`, `10:00:45`.
- Rule group đánh giá mỗi 30 giây tại `10:00:05` và `10:00:35`.
- Người dùng thực hiện instant query tại `10:00:22` và `10:00:42`.

| Thời điểm | Sự kiện | Dữ liệu mới nhất có thể đọc khi không có lỗi/trễ |
| --- | --- | --- |
| 10:00:00 | Scrape thứ nhất | Sample gốc mốc 10:00:00 |
| 10:00:05 | Rule evaluation #1 | Đọc sample gốc đến 10:00:00; recording output tại nhịp đánh giá #1 |
| 10:00:15 | Scrape thứ hai | Sample gốc mốc 10:00:15 |
| 10:00:22 | Người dùng query | Query gốc có thể thấy mẫu 10:00:15; query recording thấy kết quả #1 |
| 10:00:30 | Scrape thứ ba | Sample gốc mốc 10:00:30 |
| 10:00:35 | Rule evaluation #2 | Đọc dữ liệu gốc đến 10:00:30; ghi recording output mới |
| 10:00:42 | Người dùng query | Query gốc có thể thấy mẫu 10:00:30; query recording thấy kết quả #2 |
| 10:00:45 | Scrape thứ tư | Sample gốc mới tiếp tục được ghi |

Hai hiện tượng đáng chú ý:

1. **Giá trị metric thô đổi trước metric recording**: sau scrape 10:00:15, dashboard truy vấn trực tiếp có dữ liệu mới, nhưng dashboard dùng recording rule vẫn thấy kết quả 10:00:05 cho đến lần evaluation 10:00:35.
2. **Một lần query không đồng nghĩa một lần thu thập**: chạy lại query ở 10:00:23 có thể nhận giá trị giống 10:00:22 vì chưa có sample hay recording output mới.

```text
Thời gian:      :00     :05     :15     :22     :30     :35     :42     :45
Scrape gốc:      S               S               S                       S
Rule group:              E                               E
Query người dùng:                        Q                               Q
TSDB:            raw0    rec0    raw1            raw2    rec1            raw3

S = scrape; E = evaluation; Q = truy vấn; rec = kết quả recording rule.
Các mốc minh họa chỉ có ý nghĩa tương đối, không bảo đảm thứ tự nếu
scrape và evaluation diễn ra sát nhau hoặc có độ trễ thực thi.
```

## 6. Cấu hình mẫu có thể áp dụng

Giả sử ứng dụng demo xuất `http_requests_total` tại `http://localhost:8080/metrics` và Prometheus đang chạy trên máy có thể truy cập địa chỉ này. Đây là **cấu hình ví dụ**, cần chỉnh target theo môi trường thực tế.

**`prometheus.yml`**

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

rule_files:
  - "rules/traffic.rules.yml"

scrape_configs:
  - job_name: demo-api
    static_configs:
      - targets: ["localhost:8080"]

  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
```

**`rules/traffic.rules.yml`**

```yaml
groups:
  - name: api-traffic
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total{job="demo-api"}[5m]))

      - alert: HighRequestRate
        expr: job:http_requests:rate5m{job="demo-api"} > 100
        for: 5m
        keep_firing_for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Tốc độ request cao ở job {{ $labels.job }}"
          description: "Thông lượng trung bình 5 phút vượt 100 req/s liên tục 5 phút."

      - alert: DemoTargetDown
        expr: up{job="demo-api"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Không scrape được target {{ $labels.instance }}"
```

**Đọc đúng ý nghĩa ví dụ:**

- Mỗi target được scrape khoảng **15 giây/lần**; timeout là **10 giây**.
- Nhóm `api-traffic` chạy khoảng **30 giây/lần**; rule ghi `job:http_requests:rate5m` dùng những sample counter nằm trong cửa sổ **5 phút** tại mốc đánh giá.
- Cảnh báo `HighRequestRate` chỉ chuyển sang firing sau khi biểu thức liên tục đúng qua các lần đánh giá trong ít nhất **5 phút**. Cửa sổ rate 5 phút và `for: 5m` là **hai cơ chế khác nhau**: một cái làm mượt số liệu đầu vào, một cái yêu cầu điều kiện bền vững.
- `DemoTargetDown` chỉ xử lý target **còn nằm trong danh sách scrape nhưng scrape thất bại** (`up=0`). Nếu target bị loại khỏi discovery, chuỗi `up` có thể biến mất; cần thiết kế thêm giám sát tính hiện diện, ví dụ `absent(up{job="demo-api"})` khi job phải luôn tồn tại.
- Nếu lưu lượng demo không thực sự xuất ra `http_requests_total`, rule recording không có chuỗi đầu ra; điều đó không có nghĩa Prometheus tự tạo metric ứng dụng.

Tự kiểm tra biểu thức trong Prometheus UI hoặc qua API:

```promql
up{job="demo-api"}
http_requests_total{job="demo-api"}
rate(http_requests_total{job="demo-api"}[5m])
job:http_requests:rate5m{job="demo-api"}
time() - timestamp(http_requests_total{job="demo-api"})
```

Biểu thức cuối đo **tuổi của sample ứng dụng gần nhất** tại thời điểm query; giá trị có thể khác nhau giữa các series và không chứng minh exporter khỏe mạnh.

Có thể kiểm tra cú pháp bằng công cụ đi kèm Prometheus:

```bash
promtool check config prometheus.yml
promtool check rules rules/traffic.rules.yml
```

Các lệnh trên là hướng dẫn thực hành để chạy trong môi trường có `promtool`; việc bài học được viết ra không đồng nghĩa đã chạy các lệnh đó trên một Prometheus thật.

## 7. Độ trễ quan sát và độ trễ cảnh báo

Xét một sự kiện xảy ra tại thời điểm `t0`, ví dụ service bắt đầu trả lỗi HTTP. Con đường phát hiện thường gồm các thành phần:

1. **Chờ sample**: sự kiện phải làm thay đổi metric mà exporter công bố; sau đó Prometheus phải scrape thành công và ghi mẫu. Nếu sự kiện vừa xảy ra sau một scrape, thường phải chờ gần một chu kỳ scrape tiếp theo.
2. **Chờ cửa sổ PromQL thể hiện tín hiệu**: `rate(...[5m])` lấy dữ liệu trong 5 phút gần nhất. Mức lỗi trung bình có thể tăng dần, đặc biệt khi trước đó có nhiều request khỏe mạnh.
3. **Chờ đánh giá quy tắc**: alerting rule chỉ kiểm tra theo lịch nhóm, nên dữ liệu vừa có có thể chưa được dùng ngay.
4. **Chờ `for`** (nếu có): điều kiện phải duy trì qua các lần đánh giá cho đủ thời gian yêu cầu.
5. **Chờ chuyển và gửi thông báo**: gửi đến Alertmanager và các tham số nhóm, chờ, lặp của Alertmanager có thể bổ sung độ trễ.

Không có công thức chính xác kiểu “trễ luôn bằng `scrape_interval + evaluation_interval`”. Trong điều kiện tốt, đó là một trực giác về **thành phần chờ lịch** trước khi tính thêm cửa sổ, `for` và thông báo; trễ thực còn phụ thuộc điều kiện kích hoạt, thời điểm xuất metric, scrape fail, tốc độ query và lịch thực thi.

Với cấu hình trên, alert `DemoTargetDown` có thể cần ít nhất một scrape thất bại, sau đó có thể mất thêm đến một kỳ evaluation để nhận diện và khoảng `for: 1m` để chuyển firing. Nếu dùng rule dựa trên `rate(...[5m])`, việc phát hiện biến động có thể chậm hơn cả khi các lịch khác rất nhanh.

### Giữ cân bằng ba chiều

| Điều chỉnh | Lợi ích có thể đạt | Chi phí hoặc giới hạn |
| --- | --- | --- |
| Giảm `scrape_interval` (30s → 15s) | Nhiều điểm gốc hơn; phát hiện biến động nhanh hơn | Tăng request, ingest, CPU, WAL, lưu trữ và nhu cầu xử lý của exporter |
| Giảm `evaluation_interval` (1m → 30s) | Recording và alerting rule kiểm tra thường hơn | Tăng số truy vấn rules; dễ quá tải nếu biểu thức nặng hoặc cardinality lớn |
| Giảm `step` query_range (1m → 10s) | Đồ thị có nhiều điểm đánh giá hơn | Tăng tải query và lượng dữ liệu trả về; không tăng độ phân giải mẫu gốc |
| Rút `rate[window]` (5m → 1m) | Nhạy hơn với dao động ngắn | Nhiễu hơn, dễ thiếu sample nếu scrape lỗi/chậm |
| Tăng `for` (1m → 10m) | Ít báo động giả do dao động ngắn | Cảnh báo bền vững đến chậm hơn |
| Tăng lịch refresh Grafana | Dashboard gọi Prometheus ít hơn | Người xem thấy số liệu cập nhật chậm hơn |

## 8. Các tình huống lỗi thường bị nhầm với nhau

| Hiện tượng | Nguyên nhân thời gian/dữ liệu cần kiểm tra | Cách kiểm chứng đầu tiên |
| --- | --- | --- |
| Dashboard refresh nhưng số không đổi | Chưa có scrape hoặc recording evaluation mới; panel đang đọc recording metric | So sánh `timestamp(metric_goc)` với `timestamp(metric_recording)` |
| `rate(...[30s])` rỗng dù `metric` có giá trị | Cửa sổ quá ngắn, không có đủ 2 sample counter | Thử `rate(...[5m])`, so sánh với scrape interval và các lần scrape lỗi |
| Đồ thị có điểm lặp/răng cưa | Query `step` nhỏ hơn độ phân giải scrape hoặc recording interval; các query step dùng lại sample gần nhất | Xem cấu hình `step`/Min step và interval thật của metric |
| Target up nhưng metric ứng dụng biến mất | Exporter ngừng xuất metric hoặc nhãn thay đổi; series có thể stale | Query metric gốc theo `job, instance`, kiểm tra endpoint `/metrics` |
| Target mất khỏi discovery | Không còn chuỗi `up` tương ứng; `up == 0` có thể không phát hiện | Xem trang Targets/Service Discovery; kiểm tra relabel và `absent()` theo yêu cầu nghiệp vụ |
| Rule ghi chậm hoặc bị gián đoạn | Query rule tốn thời gian, bỏ lỡ lượt đánh giá | Xem trang Rules, metric duration, evaluation failures, missed iterations |
| Alert đến trễ dù có dữ liệu mới | Nhịp evaluation, cửa sổ PromQL, `for`, Alertmanager grouping/delivery | Xem trạng thái Pending/Firing và mốc từ scrape đến rule |
| Query thô đúng nhưng recording metric khác | Recording có interval, nhóm nhãn hoặc cửa sổ riêng; output chưa chạy lại | Đối chiếu biểu thức recording, label set, `interval` và timestamp |
| Một query trả kết quả “cũ” kéo dài | Instant selector dùng mẫu gần nhất trong lookback; hoặc sample có timestamp do exporter cấp | Kiểm tra timestamp, staleness và lookback, tránh coi giá trị cũ là dữ liệu mới |
| Tăng tài nguyên Prometheus sau khi giảm các interval | Ingestion, TSDB cardinality, query rule và dashboard tăng | Đo số active series, số scrape, query/rule duration trước và sau |

Một số metric nội bộ hữu ích để xác minh vận hành (tùy phiên bản và cấu hình):

```promql
# Target khỏe và thời gian scrape.
up
scrape_duration_seconds

# Khoảng thời gian scrape thực đo được.
prometheus_target_interval_length_seconds

# Có bỏ lỡ đánh giá group vì chạy quá lâu?
increase(prometheus_rule_group_iterations_missed_total[15m])

# Số lần đánh giá rule lỗi.
increase(prometheus_rule_evaluation_failures_total[15m])

# Số series đang hoạt động trong TSDB.
prometheus_tsdb_head_series
```

Nếu `scrape_duration_seconds` gần `scrape_timeout`, cần xem nguyên nhân exporter/network trước khi tiếp tục rút scrape interval. Nếu rule group liên tục lỡ kỳ, việc đặt `evaluation_interval` nhỏ hơn nữa thường làm nặng thêm vấn đề.

## 9. Hiệu năng, nhãn và cardinality tác động ra sao?

Mỗi bộ giá trị nhãn khác nhau tạo một chuỗi thời gian riêng. Ví dụ `http_requests_total{job,instance,method,code,route}` có thể có nhiều chuỗi nếu mỗi chiều có nhiều giá trị. Gắn thêm `request_id` hoặc URL có ID người dùng vào label khiến số series tăng rất nhanh, làm nặng **cả ba nhịp**:

- Scrape phải nhận và ghi nhiều sample hơn; TSDB/WAL dùng thêm CPU, bộ nhớ và dung lượng.
- Recording rules phải đọc và gom nhiều series hơn; thời lượng evaluation dễ vượt interval.
- Query dashboard phải scan và truyền nhiều kết quả hơn; giảm `step` lại nhân số lần tính toán.

Ví dụ với 20 instance, 5 method, 6 mã HTTP và 100 route ổn định, **một metric** có thể tạo tối đa khoảng `20 × 5 × 6 × 100 = 60.000` chuỗi nếu tất cả tổ hợp xuất hiện. Đây chỉ là phép đếm minh họa, không phải số đo hệ thống thật.

Các nguyên tắc thực hành:

1. Dùng nhãn có tập giá trị hữu hạn, có ý nghĩa vận hành (`job`, `instance`, `method`, `code`, route đã chuẩn hóa). Tránh giá trị duy nhất theo request, session hoặc UUID.
2. Với rate theo nhóm, **tính `rate` trước rồi mới `sum`**: `sum by(job) (rate(http_requests_total[5m]))` cho phép xử lý reset counter trên từng chuỗi trước khi tổng hợp.
3. Dùng recording rules cho biểu thức nặng được dùng lại nhiều, nhưng chỉ ghi các mức tổng hợp cần thiết; recording rules cũng tiêu thụ tài nguyên TSDB.
4. Đánh giá lại `scrape_interval`, `evaluation_interval` và `step` dựa trên SLO quan sát, thời gian xử lý và khối lượng series; tăng tốc tất cả cùng lúc có thể gây quá tải.
5. Khi dữ liệu có độ trễ ingest (đặc biệt hệ thống nhận dữ liệu từ nguồn khác), có thể cân nhắc `query_offset` theo rule group hoặc `rule_query_offset` toàn cục trên phiên bản Prometheus hỗ trợ, chấp nhận tăng độ trễ logic để đánh giá trên dữ liệu đã hoàn tất.

## 10. Bài thực hành phân tích nhịp thời gian

**Bối cảnh:** Hệ thống có scrape 30 giây, rule group đánh giá 1 phút, Grafana refresh mỗi 10 giây với query range `step=15s`, recording rule tính `sum(rate(http_requests_total[2m]))`.

**Yêu cầu 1 — tính chất dữ liệu.** Trong một phút, panel có thể refresh 6 lần; khoảng 4 lần query range step được biểu diễn cho mỗi phút đồ thị, nhưng mỗi target chỉ có khoảng 2 lần scrape và recording rule có khoảng 1 kết quả mới. Giải thích vì sao refresh nhiều không tạo ra dữ liệu mới.

**Yêu cầu 2 — sửa query dễ trống.** Nếu truy vấn `rate(http_requests_total[30s])` không trả kết quả ổn định, hãy thử `[2m]` hoặc dài hơn và kiểm tra số sample hiện có. Với cửa sổ 30 giây và scrape 30 giây, ranh giới cửa sổ cùng lệch pha có thể khiến chỉ còn một điểm dùng được.

**Yêu cầu 3 — phân biệt sự cố.** Giả sử `up{job="demo-api"}` trả `1` nhưng `job:http_requests:rate5m` trống. Hãy kiểm tra tuần tự: ứng dụng có xuất `http_requests_total` không, counter có đủ mẫu cho `rate` không, rule file đã load không, rule group có lỗi không, nhãn `job` có bị thay đổi trong các bước relabeling không.

**Yêu cầu 4 — tính rủi ro tải.** Nếu tăng scrape từ 30 giây lên 10 giây, số lần scrape theo lịch tăng khoảng **3 lần** cho cùng số target. Điều này không đảm bảo dữ liệu chính xác hơn 3 lần; cần kiểm tra tài nguyên exporter, thời gian scrape, series count, ingest và tải query.

**Câu hỏi tự kiểm tra:**

1. Vì sao một query `step=5s` không đồng nghĩa có sample metric mới mỗi 5 giây?
2. Recording rule được tính lại bởi lịch của rule group hay mỗi lần Grafana mở panel?
3. `rate(counter[5m])` khác `for: 5m` về ý nghĩa thời gian thế nào?
4. Nếu `up == 0` không xuất hiện khi một target biến mất khỏi discovery, cần kiểm tra điều gì?
5. Khi rule group miss evaluations, có nên mặc định giảm interval để phát hiện nhanh hơn không?

**Đáp án định hướng:** (1) step là mốc tính PromQL; (2) theo lịch rule group; (3) cửa sổ đầu vào so với thời gian điều kiện cảnh báo phải duy trì; (4) discovery, trạng thái stale và sự hiện diện target, có thể dùng `absent()`; (5) không, cần giảm chi phí biểu thức/series hoặc điều chỉnh năng lực và nhịp đánh giá trước.

## 11. Checklist thiết kế trong môi trường thật

- [ ] Xác định cần phát hiện biến động nhanh đến mức nào và chấp nhận cảnh báo nhiễu đến đâu.
- [ ] Chọn scrape interval và scrape timeout phù hợp thời gian phản hồi exporter; kiểm tra scrape thành công.
- [ ] Dùng cửa sổ PromQL có đủ sample, đặc biệt cho counter rate; cân nhắc tỷ lệ cửa sổ với độ trễ tín hiệu.
- [ ] Đặt rule group interval dựa trên thời gian đánh giá thực tế và mục tiêu độ trễ; kiểm tra missed iterations.
- [ ] Tách rõ nhịp Grafana refresh, query_range step, recording interval và raw scrape interval.
- [ ] Thiết kế alert `for` và Alertmanager routing/grouping theo mục tiêu phản ứng thực tế.
- [ ] Đặt giới hạn label cardinality; đo chi phí ingest, TSDB, rule và query trước/sau thay đổi.
- [ ] Kiểm chứng bằng timestamp, `up`, rule state và metric nội bộ thay vì chỉ nhìn đồ thị.

## Tài liệu tham khảo

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_interval`, `scrape_timeout`, `evaluation_interval`, rule query offset, scrape configuration.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule group, interval, thực thi và đánh giá bị bỏ lỡ.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, pending/firing, `keep_firing_for`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range query, lookback, staleness.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/api/v1/query_range`, `step`.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__interval`, `$__rate_interval`.
- [Prometheus — Recording rule best practices](https://prometheus.io/docs/practices/rules/): naming convention và tổng hợp.
