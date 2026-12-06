# Trạng thái inactive, pending, firing và điều kiện trở về bình thường

## 1. Một ngưỡng bị vượt không có nghĩa lập tức có thông báo

Hãy tưởng tượng dịch vụ `checkout` bị lỗi scrape trong 30 giây rồi phục hồi. Nếu bạn cảnh báo trên mọi mẫu `up=0`, người trực vận hành có thể nhận thông báo vì những gián đoạn rất ngắn. Ngược lại, nếu chờ quá lâu, một sự cố thực có thể kéo dài trước khi có cảnh báo.

Prometheus giải quyết bài toán này bằng **vòng đời của mỗi alert instance**:

- **inactive**: biểu thức cảnh báo hiện không trả phần tử phù hợp cho bộ nhãn ấy; alert đó không còn active.
- **pending**: biểu thức đã trả phần tử, nhưng chưa thỏa thời gian chờ được khai báo trong `for`.
- **firing**: biểu thức vẫn trả phần tử đủ lâu theo `for`, hoặc rule không khai báo `for`; Prometheus có thể gửi alert firing tới Alertmanager.
- **resolved**: mô tả một **sự kiện chuyển từ firing sang bình thường** và thông điệp gửi cho hệ thống thông báo; đây không phải trạng thái active lâu dài thứ tư của một alerting rule trong Prometheus.

Một alert đang firing không nhất thiết đã gửi email/Slack/PagerDuty. Prometheus xác định **trạng thái**; Alertmanager quyết định **gộp, định tuyến, trì hoãn, im lặng hoặc gửi notification**.

Bài học thuộc chương **Quy tắc cảnh báo** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Kiến thức liên kết vận hành Prometheus từ scrape, discovery/relabeling, thiết kế nhãn, PromQL, recording/alerting rules, TSDB, Grafana đến hiệu năng và cardinality.

### Sau bài học, bạn có thể

1. Nêu điều kiện chuyển giữa `inactive`, `pending` và `firing`.
2. Phân biệt biểu thức trả mẫu có giá trị `0` và biểu thức trả **instant vector rỗng**.
3. Hiểu chính xác `for`, `keep_firing_for` và chu kỳ đánh giá rule group.
4. Dựng timeline từ lần vượt ngưỡng đầu tiên đến firing và phục hồi.
5. Giải thích khi nào một cảnh báo mất trạng thái do thay đổi labels hoặc mất telemetry.
6. Phân biệt Alertmanager silence/inhibition với quy tắc phục hồi ở Prometheus.
7. Kiểm tra trạng thái bằng Prometheus UI, metric `ALERTS`, HTTP API và `promtool`.
8. Thiết kế cảnh báo có runbook, test và hành vi trở lại bình thường rõ ràng.

## 2. Đọc một alerting rule trước khi xem state machine

Ví dụ file rules cho dịch vụ checkout:

~~~yaml
groups:
  - name: checkout-availability
    interval: 30s
    rules:
      - alert: CheckoutScrapeDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "Scrape checkout thất bại trên {{ $labels.instance }}"
          description: "Prometheus quan sát up=0 liên tục trong ít nhất 2 phút."
          runbook_url: "https://example.com/runbooks/checkout-scrape"
~~~

Đường dẫn runbook là ví dụ cần thay bằng tài liệu nội bộ thực. Nếu hệ thống không có nhãn `job="checkout"`, selector này sẽ không tạo alert.

Cấu trúc cần đọc:

| Trường | Vai trò |
| --- | --- |
| `groups[].name` | Tên nhóm rules, không phải danh tính mỗi alert instance |
| `interval: 30s` | Đề nghị đánh giá nhóm mỗi 30 giây (nếu cấu hình phù hợp) |
| `alert: CheckoutScrapeDown` | Tên alerting rule, trở thành nhãn `alertname` |
| `expr` | Biểu thức PromQL trả **instant vector** các điều kiện đang active |
| `for: 2m` | Phải tiếp tục active qua các lần đánh giá cho tới khi đủ ít nhất 2 phút |
| `labels` | Nhãn bổ sung, tham gia định danh/định tuyến alert |
| `annotations` | Nội dung mô tả và đường dẫn runbook; không dùng để định danh instance |
| `keep_firing_for` | Tùy chọn; giữ firing thêm thời gian sau khi điều kiện không còn đúng |

### 2.1. Một rule có thể tạo nhiều alert instances

Giả sử kết quả của:

~~~promql
up{job="checkout"} == 0
~~~

là:

~~~text
up{job="checkout",instance="10.0.1.10:8080"} 0
up{job="checkout",instance="10.0.1.11:8080"} 0
~~~

Prometheus theo dõi **hai alert instances** riêng, vì bộ nhãn `instance` khác nhau. Mỗi instance có thời điểm bắt đầu pending riêng.

Ví dụ cùng rule có thể có:

~~~text
checkout/10.0.1.10:8080  firing
checkout/10.0.1.11:8080  pending
checkout/10.0.1.12:8080  inactive
~~~

Đây không phải mâu thuẫn: **trạng thái thuộc mỗi bộ nhãn kết quả**, không phải một trạng thái chung bắt buộc cho tất cả targets trong một rule.

## 3. Cơ chế quyết định alert active: vector có phần tử hay không

Prometheus không đọc một alert expression như một biến boolean toàn cục duy nhất. Tại mỗi evaluation time, nó **đánh giá PromQL**, rồi xem **những phần tử nào có mặt** trong instant vector kết quả.

### 3.1. Comparison bình thường lọc phần tử

~~~promql
up{job="checkout"} == 0
~~~

Với đầu vào:

~~~text
up{job="checkout",instance="a"} 1
up{job="checkout",instance="b"} 0
~~~

biểu thức chỉ trả:

~~~text
{job="checkout",instance="b"} 0
~~~

Sample b **có giá trị 0 nhưng vẫn kích hoạt alert**, vì nó là phần tử của vector kết quả. Điều kiện `up==0` đã được dùng để **lọc** các target down; giá trị được giữ là giá trị mẫu gốc.

Cần phân biệt:

- **Phần tử tồn tại**: rule xem là active, dù giá trị mẫu bằng 0.
- **Vector rỗng**: không có alert instance active nào từ expression tại mốc đó.

### 3.2. Bẫy `bool`: mẫu giá trị 0 vẫn tạo alert

Một lỗi nghiêm trọng:

~~~yaml
# Sai nếu định chỉ cảnh báo target có up=0:
- alert: CheckoutScrapeWrong
  expr: up{job="checkout"} == bool 0
~~~

Biểu thức `up == bool 0` trả:

~~~text
{job="checkout",instance="a"} 0
{job="checkout",instance="b"} 1
~~~

Cả hai phần tử **đều hiện diện** nên nếu dùng trực tiếp làm alert expression, **cả a đang khỏe cũng có thể pending/firing**. Trong Prometheus alerting, sample có giá trị 0 **không bị coi là false** sau khi expression đã được tính xong.

Cách đúng:

~~~promql
up{job="checkout"} == 0
~~~

Với ratio/threshold, cũng dùng phép so sánh **không có `bool`**:

~~~promql
service:http_5xx_ratio:rate5m > 0.05
~~~

### 3.3. Không có sample khác với giá trị 0

| Tình huống | `up{job="checkout",instance="a"}` | `up==0` | Hệ quả |
| --- | --- | --- | --- |
| Scrape thành công | Giá trị 1 | Vector rỗng | Alert down inactive |
| Target được biết, scrape thất bại | Giá trị 0 | Có sample giá trị 0 | Alert down active |
| Target biến mất khỏi discovery | Có thể không có sample | Vector rỗng | Alert down có thể inactive |
| Prometheus/query rule lỗi | Không đánh giá thành công | Không được coi là bằng 0 hay bằng rỗng một cách hợp lệ | Cần giám sát rule evaluation và monitoring |

**Rủi ro vận hành:** khi target mất khỏi service discovery, `up == 0` có thể không còn sample. Một alert firing trước đó có thể **trở về inactive** mặc dù target vẫn không phục vụ traffic. Phải có cảnh báo missing target/telemetry độc lập nếu kỳ vọng target phải tồn tại.

### 3.4. `absent()` phát hiện mất cả nhóm, không phải từng replica

~~~promql
absent(up{job="checkout"})
~~~

Hàm này trả một sample 1 nếu **không có bất kỳ series `up`** thuộc job checkout ở evaluation time. Khi một replica còn hoạt động, toàn job không absent, ngay cả khi các replica khác đã biến mất.

Với tập replicas động, cần inventory/desired replicas hoặc metric phản ánh độ phủ kỳ vọng để phát hiện **từng đối tượng** bị mất. Không gắn `absent(up{job="checkout"})` với ý nghĩa “một Pod bất kỳ mất”.

## 4. State machine của mỗi alert instance

### 4.1. Luồng bình thường

~~~mermaid
stateDiagram-v2
    [*] --> inactive
    inactive --> pending: expr trả phần tử (for > 0)
    inactive --> firing: expr trả phần tử (không có for)
    pending --> pending: expr tiếp tục active, chưa đủ for
    pending --> firing: expr active đủ for
    pending --> inactive: expr không còn phần tử
    firing --> inactive: expr không còn phần tử, không giữ firing
    firing --> firing: expr tiếp tục active
    inactive --> [*]
~~~

Nếu cấu hình `keep_firing_for`, từ firing khi expr không còn active sẽ có giai đoạn **giữ firing** trước khi trở về inactive. Đó vẫn là **firing**, không phải trạng thái Prometheus mới tên “recovering”.

### 4.2. Ý nghĩa từng trạng thái

| Trạng thái | Expression tại mốc đánh giá | Đã đủ `for`? | Có thể có notification firing? |
| --- | --- | --- | --- |
| `inactive` | Không có phần tử cho label set | Không áp dụng | Không gửi firing mới |
| `pending` | Có phần tử | Chưa | Chưa gửi firing chỉ vì pending |
| `firing` | Có phần tử đủ lâu, hoặc đang trong `keep_firing_for` | Có / không cần `for` | Prometheus có thể gửi tới Alertmanager |
| “resolved” | Trước đó firing, nay không còn firing | Không áp dụng | Có thể gửi thông tin resolved, tùy pipeline |

Cần nhớ **một rule có thể inactive ở góc nhìn tổng thể** nếu không còn instance pending/firing nào, dù trước đây đã có nhiều instance firing. Kết quả từ biểu thức thay đổi theo thời gian.

### 4.3. Chuyển trạng thái không phải điều kiện SQL lưu thành hàng

Prometheus không chạy truy vấn “lấy tất cả hàng alert rồi gán trạng thái”. Rule engine lấy vector ở từng lần đánh giá, đối chiếu label sets với những alert instances đã hoạt động, cập nhật thời gian bắt đầu và state.

Nếu label set biến mất một lần khi đang pending, **chuỗi pending bị ngắt**. Khi phần tử cùng bộ nhãn xuất hiện lại ở lần đánh giá sau, nó thường bắt đầu một giai đoạn pending mới (trừ các cơ chế đặc biệt được cấu hình, không nên giả định có giữ pending tự động).

## 5. `for`: chờ điều kiện duy trì qua các lần đánh giá

### 5.1. Ví dụ từng mốc thời gian

Giả sử:

~~~yaml
- alert: CheckoutScrapeDown
  expr: up{job="checkout"} == 0
  for: 2m
~~~

Rule group có `interval: 30s`, đồng hồ và lịch chạy chính xác theo bảng minh họa. Target chuyển sang `up=0` ngay trước lần đánh giá 10:00.

| Mốc đánh giá | Giá trị `up` | Kết quả của `up == 0` | State |
| --- | --- | --- | --- |
| 09:59:30 | 1 | Rỗng | inactive |
| 10:00:00 | 0 | Có phần tử | pending, bắt đầu tính thời gian |
| 10:00:30 | 0 | Có phần tử | pending, đã 30 giây |
| 10:01:00 | 0 | Có phần tử | pending, đã 1 phút |
| 10:01:30 | 0 | Có phần tử | pending, đã 1 phút 30 giây |
| 10:02:00 | 0 | Có phần tử | firing, đủ 2 phút |
| 10:02:30 | 0 | Có phần tử | firing |
| 10:03:00 | 1 | Rỗng | inactive nếu không có `keep_firing_for` |

**Lưu ý:** thời điểm đánh giá thực, jitter và khoảng rule group quyết định thời điểm cập nhật trạng thái. “`for: 2m`” **không hứa chính xác 120 giây tính từ lúc ứng dụng thật sự bị lỗi**. Có thể phải chờ một lần scrape mới thấy 0 và một lần đánh giá tiếp theo mới cập nhật trạng thái.

### 5.2. Nếu điều kiện hồi phục trước khi đủ `for`

Ví dụ từ 10:00 pending, 10:01:30 target trở về `up=1` trước 10:02:

~~~text
10:00:00   pending
10:00:30   pending
10:01:00   pending
10:01:30   inactive (expr không còn mẫu)
10:02:00   inactive
~~~

Không có firing. Nếu target lỗi lại lúc 10:02:30, nó bắt đầu **pending mới**, không cộng thời gian pending của lần trước.

`for` hữu ích để giảm thông báo do các sự cố thoáng qua, nhưng đặt quá dài có thể trì hoãn phát hiện sự cố nghiêm trọng. Chọn khoảng dựa trên tác động kinh doanh, scrape interval và error budget.

### 5.3. Nếu không khai báo `for`

~~~yaml
- alert: CheckoutScrapeDownImmediate
  expr: up{job="checkout"} == 0
~~~

Alert có thể chuyển thành **firing ngay ở lần đánh giá đầu tiên trả phần tử**, không cần đợi một giai đoạn pending kéo dài. Với những sự cố mức độ cực cao, hành vi này có thể phù hợp; với lỗi scrape đơn lẻ, nó dễ gây nhiễu.

Không nên nhầm việc Alertmanager có `group_wait` với `for`: `group_wait` chỉ trì hoãn **notification**, không biến firing thành pending tại Prometheus.

## 6. `for` không phải cửa sổ PromQL `[5m]`

Đây là một nguồn hiểu sai phổ biến.

~~~yaml
- alert: CheckoutHighErrorRatio
  expr: |
    sum(rate(http_requests_total{job="checkout",status=~"5.."}[5m]))
    /
    sum(rate(http_requests_total{job="checkout"}[5m]))
    > 0.05
  for: 10m
~~~

Có **hai thời gian** khác nhau:

1. `[5m]`: mỗi lần đánh giá, `rate()` dùng samples trong cửa sổ dữ liệu **5 phút kết thúc tại evaluation time**. Đây là khoảng tính toán metric.
2. `for: 10m`: expression phải tiếp tục tạo phần tử matching **suốt ít nhất 10 phút đánh giá** trước khi state chuyển firing.

Vì cửa sổ `[5m]` trượt ở mỗi evaluation time, nó có thể bao gồm request từ vài phút trước. Ngay cả khi mọi request mới đã tốt, error ratio 5 phút có thể còn trên 5% một thời gian trước khi giảm xuống.

### 6.1. Bảng phân biệt các khoảng thời gian

| Tham số | Ở đâu? | Điều khiển gì? |
| --- | --- | --- |
| `scrape_interval: 15s` | Scrape configuration | Nhịp thu thập metrics |
| `evaluation_interval: 30s` | Prometheus global hoặc group interval | Nhịp đánh giá rules |
| `[5m]` | PromQL range selector | Cửa sổ samples dùng cho `rate`/`increase` |
| `for: 10m` | Alerting rule | Thời gian phải active trước khi firing |
| `keep_firing_for: 5m` | Alerting rule | Giữ firing sau lần cuối điều kiện được thỏa |
| `group_wait: 30s` | Alertmanager route | Đợi trước notification đầu tiên của nhóm |
| `group_interval: 5m` | Alertmanager route | Chu kỳ xem có thay đổi để gửi tiếp theo nhóm |
| `repeat_interval: 4h` | Alertmanager route | Nhắc lại notification nếu chưa có thay đổi và hết khoảng |

Vì thế **[5m] + for:10m** không tự động có nghĩa “chính xác 15 phút sau khi sự cố bắt đầu”; thời điểm thỏa điều kiện và lần đánh giá ban đầu phụ thuộc dữ liệu trong cửa sổ.

### 6.2. Rule interval quá lớn sẽ làm trạng thái cập nhật thưa

Nếu `for: 2m` nhưng group đánh giá mỗi 5 phút, alert có thể phải chờ tới một lần đánh giá sau **tối thiểu 5 phút** để xác nhận đủ thời gian. Cấu hình `for` không tự thêm các lần đánh giá ở giữa.

Nên đặt evaluation interval phù hợp với độ nhạy mong muốn của alert, tránh tăng tần suất quá nhiều gây tải query. Khi rule group chứa truy vấn đắt đỏ, theo dõi thời gian chạy và lần đánh giá bị bỏ qua.

## 7. `keep_firing_for`: giữ firing khi tín hiệu tạm biến mất

### 7.1. Khi nào cần?

Một target có thể dao động giữa `up=0` và `up=1` hoặc một metric ứng dụng mất vài lần scrape trong lúc sự cố thật chưa được khắc phục. Nếu không có cơ chế giảm dao động, alert có thể liên tục chuyển:

~~~text
firing → inactive → pending → firing → inactive ...
~~~

Mỗi lần firing trở lại có thể tạo notification mới và gây nhiễu cho người trực. Prometheus có tùy chọn `keep_firing_for`:

~~~yaml
- alert: CheckoutScrapeDown
  expr: up{job="checkout"} == 0
  for: 2m
  keep_firing_for: 3m
  labels:
    severity: warning
~~~

Nó giữ alert **ở state firing** thêm tối đa khoảng cấu hình sau khi expression lần cuối còn active. Nếu expression active trở lại trong giai đoạn giữ firing, alert tiếp tục firing mà không bắt đầu một chu kỳ pending mới.

### 7.2. Timeline minh họa

Giả sử trạng thái đã firing từ 10:02:

| Mốc | Expression | State với `keep_firing_for: 3m` |
| --- | --- | --- |
| 10:02:00 | Có phần tử `up=0` | firing |
| 10:02:30 | Có phần tử `up=0` | firing, cập nhật mốc thỏa điều kiện |
| 10:03:00 | Rỗng vì `up=1` | vẫn firing, bắt đầu giữ |
| 10:03:30 | Rỗng | vẫn firing |
| 10:04:00 | Rỗng | vẫn firing |
| 10:05:00 | Rỗng | vẫn firing |
| 10:06:00 | Rỗng | trở về inactive nếu lịch đánh giá xác nhận đủ khoảng |
| 10:06:30 | Vẫn rỗng | inactive |

Bảng giả định evaluation interval 30 giây, không bỏ lần đánh giá và thời điểm cuối điều kiện đúng nằm sát 10:03. Nếu điều kiện active trở lại trước khi hết 3 phút, timer giữ firing được kéo theo mốc active mới.

### 7.3. Phân biệt “sự cố đã hết” và “ngừng gửi firing”

Với `keep_firing_for`, khi `up=1` trở lại tại 10:03:

- **Biểu thức nghiệp vụ** đã không còn báo scrape failure.
- **Alert state** có thể vẫn firing đến khi hết thời gian giữ.
- **Alertmanager** có thể tiếp tục coi alert đang firing và chưa gửi resolved.

Điều này là chủ đích để chống flapping, nhưng cũng có tác dụng phụ: người xem dashboard phải biết **firing chưa chắc nghĩa là expression hiện tại vẫn đang thỏa** khi có keep-firing.

### 7.4. Cẩn thận khi áp dụng

Không dùng `keep_firing_for` dài hơn mức chịu đựng của quy trình khôi phục. Một alert đã thực sự phục hồi có thể còn firing một thời gian, khiến người trực tưởng hệ thống chưa hồi phục.

`keep_firing_for` được thiết kế để **giữ firing đã đạt được**, không phải rút ngắn `for` hay tự tạo alert từ vector chưa từng active. Với pending mất điều kiện trước khi đủ `for`, không được giả định `keep_firing_for` biến pending thành firing.

Với alert mất telemetry, keep-firing có thể giúp chống resolve giả trong vài lần scrape chập chờn, nhưng cần alert riêng phát hiện **Prometheus hoặc pipeline metrics ngừng hoạt động hoàn toàn**.

## 8. Điều kiện trở về bình thường: biểu thức không còn mẫu phù hợp

### 8.1. Phục hồi của alert scrape down

Rule:

~~~promql
up{job="checkout"} == 0
~~~

Với một target đã firing, khi mẫu `up=1` được quan sát và rule đánh giá, biểu thức lọc nó khỏi vector. Nếu **không có keep_firing_for**, alert instance trở về inactive ngay tại lần đánh giá đó.

**Không cần** khai báo một điều kiện `up == 1` riêng để cho phép rule tự resolve. Việc một phần tử **không còn xuất hiện** là đủ.

### 8.2. Phục hồi của alert threshold

Ví dụ:

~~~promql
queue_depth{queue="payments"} > 1000
~~~

- Lúc queue depth = 1200, expression trả phần tử; alert pending/firing tùy `for`.
- Lúc queue depth = 900, expression trả vector rỗng cho queue ấy; alert trở về inactive nếu không có keep-firing.
- Lúc queue depth = 1000, điều kiện `>1000` là **sai**, nên không trả phần tử. Không phải cần xuống 999.

Một cảnh báo threshold đơn thường có thể dao động gần biên 1000. Cần `for`, `keep_firing_for` hoặc thiết kế hai ngưỡng/hysteresis phù hợp nếu tình huống đòi hỏi.

### 8.3. Hysteresis không phải tính năng tự có của comparison

Giả sử muốn firing khi queue depth > 1000 nhưng chỉ resolve sau khi depth < 600. Một expression `queue_depth > 1000` **không tự cung cấp** hai ngưỡng khác nhau.

Có thể thiết kế xử lý stateful ở tầng phù hợp, recording rules/window hoặc nhiều tín hiệu, nhưng phải kiểm thử kỹ. Không tuyên bố `keep_firing_for` là hysteresis theo **giá trị**: keep-firing giữ trong **thời gian**, không đợi gauge xuống dưới ngưỡng 600.

### 8.4. Khi dữ liệu mất, alert có thể “resolve” giả

Ví dụ alert high latency:

~~~promql
histogram_quantile(
  0.95,
  sum by(service,le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
) > 0.5
~~~

Nếu histogram biến mất khỏi scrape hoặc một nhóm không còn sample, expression có thể trả **rỗng**, làm alert không còn active. Điều đó **không chứng minh latency đã tốt**. Cần theo dõi:

~~~promql
up{job="checkout"} == 0
~~~

và quy tắc phát hiện thiếu metrics/targets như:

~~~promql
absent(up{job="checkout"})
~~~

hoặc inventory của những service bắt buộc có telemetry.

**Phân biệt ba kết luận:**

- Threshold không còn vượt **và dữ liệu vẫn đầy đủ**: có chứng cứ phục hồi.
- Threshold không còn vượt vì **không có request**: SLO có thể không đủ số quan sát để kết luận.
- Threshold không còn mẫu vì **thiếu telemetry**: không có chứng cứ tình trạng ứng dụng đã bình thường.

## 9. Danh tính alert dựa trên labels, không dựa trên giá trị mẫu

### 9.1. Một alert instance là một label set

Giả sử rule:

~~~yaml
- alert: HighCheckoutErrorRatio
  expr: |
    sum by(cluster, service) (
      rate(http_requests_total{status=~"5.."}[5m])
    )
    /
    sum by(cluster, service) (
      rate(http_requests_total[5m])
    )
    > 0.05
  for: 10m
  labels:
    severity: warning
    team: payments
~~~

Output gồm:

~~~text
{alertname="HighCheckoutErrorRatio",cluster="prod",service="checkout",severity="warning",team="payments"}
~~~

Những labels từ expression và `labels:` xác định alert instance (cùng với `alertname`). Chúng phải **ổn định** nếu muốn trạng thái pending/firing được theo dõi liên tục.

### 9.2. Cạm bẫy: chèn `$value` vào labels

Ví dụ không nên làm:

~~~yaml
- alert: HighCheckoutErrorRatio
  expr: service:http_5xx_ratio:rate5m > 0.05
  for: 10m
  labels:
    severity: warning
    current_ratio: "{{ $value }}"
~~~

Vì tỷ lệ lỗi thường thay đổi mỗi lần đánh giá, nhãn `current_ratio` đổi theo. Prometheus có thể coi đó là **alert instance mới**, làm giai đoạn `for` bị reset, hoặc tạo chuỗi nhiều identities.

**Đúng hơn:** giữ labels ổn định, chuyển giá trị động vào annotations:

~~~yaml
- alert: HighCheckoutErrorRatio
  expr: service:http_5xx_ratio:rate5m > 0.05
  for: 10m
  labels:
    severity: warning
    team: payments
  annotations:
    summary: "Tỷ lệ lỗi vượt ngưỡng"
    current_ratio: "{{ $value }}"
~~~

Annotations mô tả trạng thái, không tham gia danh tính alert như labels.

### 9.3. Mất nhãn sau aggregation cũng ảnh hưởng danh tính

Khi dùng:

~~~promql
sum by(service) (rate(http_requests_total[5m]))
~~~

kết quả **không còn** nhãn `instance`. Trong annotations, `{{ $labels.instance }}` khi đó không có giá trị có nghĩa để hiển thị.

Nếu cần alert theo cluster và service, giữ nhãn trong `sum by(cluster,service)`. Không giữ nhãn per-request như `user_id` chỉ để thông báo chi tiết; cardinality cao sẽ khiến hàng nghìn alert instances.

### 9.4. Thay labels trong rollout

Khi pod labels thay đổi sau deployment, một alert pending của `instance="pod-old"` có thể biến mất; một alert pending mới cho `instance="pod-new"` bắt đầu từ đầu.

Nếu mục tiêu là cảnh báo **toàn dịch vụ**, tổng hợp về bộ nhãn ổn định như `cluster,namespace,service`. Nếu mục tiêu là **một Pod cụ thể**, giữ `instance/pod` và chấp nhận vòng đời instance thay đổi theo rollout.

External labels của Prometheus cũng quan trọng khi Alertmanager định danh/deduplicate alert từ nhiều replicas; thiết kế nhãn HA phải có chủ đích, không xóa mọi nhãn nguồn rồi làm hai sự cố khác nhau có cùng identity.

## 10. Sự khác biệt giữa Prometheus và Alertmanager

Một lỗi vận hành thường thấy: người trực nhìn giao diện Alertmanager và kết luận “Prometheus chưa firing” chỉ vì chưa thấy thông báo Slack. Hai lớp độc lập:

~~~mermaid
flowchart LR
    A["Scrape → TSDB"] --> B["PromQL expression"]
    B --> C["Prometheus rule engine<br/>inactive / pending / firing"]
    C -->|"firing / resolved"| D["Alertmanager"]
    D --> E["Group / Route / Deduplicate"]
    E --> F["Silence / Inhibition"]
    F --> G["Receiver<br/>Slack, email, pager"]
~~~

### 10.1. Alertmanager không quyết định `pending`

Pending thuộc Prometheus rule evaluation và `for`. Alertmanager chủ yếu nhận **firing/resolved** và xử lý gửi notifications. Vì vậy không nên sửa `group_wait` để rút ngắn trạng thái pending.

### 10.2. `group_wait`, `group_interval`, `repeat_interval`

| Cấu hình Alertmanager | Ý nghĩa |
| --- | --- |
| `group_wait` | Chờ trước khi gửi notification đầu tiên của một nhóm alert |
| `group_interval` | Nhịp xem những thay đổi trong nhóm để gửi tiếp |
| `repeat_interval` | Nhắc lại thông báo cho nhóm khi không có thay đổi và đủ thời gian |
| `send_resolved` | Tùy receiver; cho phép gửi notification khi alert resolved |
| Silence | Chặn notification phù hợp matcher trong thời gian áp dụng |
| Inhibition | Chặn notification của một alert khi alert khác thỏa điều kiện ức chế |

Các khoảng này **không thay đổi** expression/`for` của Prometheus. Thông báo có thể bị trì hoãn, gom nhóm hoặc không gửi dù alert Prometheus đang firing.

### 10.3. Ví dụ firing nhưng chưa có notification

Giả sử:

~~~text
10:02:00 Prometheus chuyển alert sang firing
10:02:00 Alertmanager nhận firing
group_wait: 30s
10:02:30 Nếu alert vẫn cần thông báo, nhóm có thể gửi lần đầu
~~~

Nếu alert đã resolved trước khi hết `group_wait`, Alertmanager có thể **không gửi notification ban đầu** cho alert đó. Đây là hành vi giảm nhiễu, không có nghĩa Prometheus chưa từng firing.

### 10.4. Silence và inhibition không phải phục hồi

Một alert có thể vẫn firing trong Prometheus khi:

- Alertmanager có silence cho `service="checkout"` trong bảo trì.
- Alertmanager inhibition chặn cảnh báo hậu quả do một alert cluster-down đang firing.
- Route chưa gắn receiver phù hợp hoặc notification có lỗi.

Khi silence hết hạn, alert có thể được gửi lại nếu vẫn firing. **Không tuyên bố đã khắc phục sự cố** chỉ vì Alertmanager không gửi notification.

### 10.5. Resolved notification khác trạng thái inactive

Prometheus chuyển alert về inactive khi điều kiện không còn active và hết keep-firing. Alertmanager cần thấy thông tin/điểm kết thúc alert để gửi resolved notification nếu receiver cấu hình. Notification resolved có thể đến muộn hoặc không gửi theo cấu hình; nó không tạo một trạng thái pending hay firing mới.

## 11. Các tình huống dễ hiểu sai: flapping, mất telemetry, không có traffic

### 11.1. Flapping quanh ngưỡng

Với rule:

~~~promql
queue_depth{queue="payments"} > 1000
~~~

và samples:

~~~text
09:00  1200  active
09:01   950  inactive
09:02  1050  active
09:03   990  inactive
~~~

Nếu `for: 5m`, nó không firing vì không duy trì active đủ lâu. Nếu đã firing từ trước và `keep_firing_for: 3m`, trạng thái có thể tiếp tục firing qua một số lần tụt dưới ngưỡng.

**Khuyến nghị:** chọn cửa sổ/hysteresis theo đặc điểm workload; tránh dùng keep-firing dài chỉ để “đỡ rung” khi bản chất metric hoặc threshold không tốt.

### 11.2. Mất toàn bộ target của một job

~~~promql
up{job="checkout"} == 0
~~~

không đủ để phát hiện job checkout đã bị **xóa khỏi discovery**. Bổ sung:

~~~promql
absent(up{job="checkout"})
~~~

với `for` phù hợp, hoặc inventory/expected replica metrics khi cần giám sát từng service/target.

### 11.3. Dịch vụ không có request

Ví dụ alert error ratio:

~~~promql
sum by(service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by(service) (
  rate(http_requests_total[5m])
)
> 0.05
~~~

Khi service không nhận request, mẫu số có thể bằng 0 hoặc vắng mặt; kết quả không nhất thiết là tỷ lệ 0. Dịch vụ cũng có thể chưa tạo series 5xx. Không diễn giải vector rỗng là “0% lỗi” mà không kiểm tra tổng traffic và availability.

Một biểu thức chỉ báo khi có traffic đủ lớn:

~~~promql
(
  (
    sum by(service) (
      rate(http_requests_total{status=~"5.."}[5m])
    )
    /
    sum by(service) (
      rate(http_requests_total[5m])
    )
  ) > 0.05
)
and on(service)
(
  sum by(service) (
    rate(http_requests_total[5m])
  ) > 1
)
~~~

Ngưỡng 1 request/s chỉ minh họa. Phải giám sát sự hiện diện và thành công của target/telemetry riêng.

### 11.4. Histogram p95 mất dữ liệu sau rollout

Một rule:

~~~promql
histogram_quantile(
  0.95,
  sum by(service, le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
) > 0.5
~~~

có thể không còn sample nếu classic buckets biến mất, collector đổi định dạng hoặc query thiếu dữ liệu. Alert p95 có thể trở về inactive **mà không chứng minh độ trễ phục hồi**. Cần kết hợp kiểm tra số targets, sự hiện diện của metric và tương thích histogram theo schema.

### 11.5. Alert trên recording rule phụ thuộc quá trình ghi dữ liệu

Nếu alert dùng:

~~~promql
service:http_5xx_ratio:rate5m > 0.05
~~~

thì recording rule `service:http_5xx_ratio:rate5m` cần được đánh giá thành công và có dữ liệu đúng mốc. Nếu recording rule bị lỗi, không còn series hoặc trễ cập nhật, alert có thể bị ảnh hưởng mà không phản ánh service thực sự tốt.

Theo dõi rule evaluation errors/missed evaluations và kiểm tra quy tắc raw khi recording result biến mất.

## 12. Quan sát state trực tiếp trong Prometheus

### 12.1. Trên giao diện

Trong Prometheus UI:

1. Mở **Alerts** để xem rule và các alert instances hiện **pending** hoặc **firing**.
2. Xem labels để xác định instance/service đang gặp vấn đề.
3. Xem biểu thức `expr` và kiểm tra trên trang **Query/Table**.
4. Xác định `for`, `keep_firing_for` và lần đánh giá hiện tại.
5. Với rule errors, xem mục **Rules**, logs và trạng thái evaluation thay vì coi No data là phục hồi.

Giao diện Prometheus cho thấy trạng thái mà **rule engine** đang quản lý, khác với kết quả sau Alertmanager routing/silence.

### 12.2. Synthetic metric `ALERTS`

Prometheus tạo synthetic series cho alerts đang active:

~~~promql
ALERTS{alertname="CheckoutScrapeDown"}
~~~

Ví dụ:

~~~text
ALERTS{alertname="CheckoutScrapeDown",alertstate="pending",instance="a",job="checkout",...} 1
ALERTS{alertname="CheckoutScrapeDown",alertstate="firing",instance="b",job="checkout",...} 1
~~~

Các series có sample giá trị **1** khi alert ở trạng thái pending/firing tương ứng. Khi trạng thái ấy kết thúc, series được đánh dấu stale. Không dựa vào việc `ALERTS` có sample 0 như một trạng thái inactive được lưu.

Đếm số alert instances đang firing theo tên:

~~~promql
count by(alertname) (
  ALERTS{alertstate="firing"}
)
~~~

Nếu không có bất cứ alert firing nào, phép `count by(alertname)` có thể trả vector rỗng, không tự tạo danh sách mọi alertname bằng 0.

### 12.3. HTTP API

Các endpoint thường dùng:

~~~bash
# Các alert instances Prometheus hiện quan sát.
curl --get 'http://127.0.0.1:9090/api/v1/alerts'

# Các rule groups, expression và alerts.
curl --get 'http://127.0.0.1:9090/api/v1/rules'
~~~

Có thể lọc response bằng `jq`:

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:9090/api/v1/alerts' \
  | jq '.data.alerts[] | {labels, state, activeAt, value}'
~~~

Đây là đường dẫn ví dụ khi Prometheus truy cập được ở loopback; trong production cần dùng URL/TLS/auth phù hợp. Không đưa token/sensitive details vào script commit hoặc dashboard công khai.

Các trường JSON/API có thể khác theo phiên bản và endpoint; hãy xác nhận schema từ tài liệu Prometheus của phiên bản đang triển khai.

### 12.4. Theo dõi chính rule engine

Một số metrics nội bộ của Prometheus về rule evaluation có thể giúp xác định lỗi:

~~~promql
prometheus_rule_evaluation_failures_total
~~~

~~~promql
prometheus_rule_group_last_duration_seconds
~~~

~~~promql
prometheus_rule_group_interval_seconds
~~~

Kiểm tra **labels thực tế của phiên bản Prometheus** trước khi xây alert, và dùng `rate()` với failure counter khi cần:

~~~promql
sum by(rule_group) (
  rate(prometheus_rule_evaluation_failures_total[5m])
)
~~~

Biểu thức trên minh họa cách tổng hợp nếu series thật có nhãn `rule_group`; trong nhiều bản triển khai nhãn có thể là `rule_group` hoặc tên khác, vì thế cần kiểm tra dữ liệu thực trước khi áp dụng nguyên xi.

Prometheus tự ngừng hoạt động sẽ không đánh giá được rules của chính nó; giám sát chéo/HA cần được thiết kế riêng.

## 13. Kiểm thử một vòng đời alert trước khi triển khai

### 13.1. Kiểm tra cú pháp

Dùng `promtool`:

~~~bash
promtool check rules /etc/prometheus/rules/checkout.yml
~~~

Lệnh giúp kiểm tra định dạng/cú pháp rules, **không** chứng minh alert chuyển trạng thái đúng với dữ liệu thực hoặc label set kỳ vọng.

### 13.2. Ví dụ kiểm thử trạng thái bằng `promtool test rules`

Giả sử file `checkout.rules.yml` dùng test rule đơn giản:

~~~yaml
groups:
  - name: checkout-alert-tests
    interval: 1m
    rules:
      - alert: CheckoutScrapeDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Checkout scrape failed"
~~~

File test minh họa `checkout.test.yml`:

~~~yaml
rule_files:
  - checkout.rules.yml
evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'up{job="checkout",instance="a"}'
        values: '1x1 0x5 1x3'
    alert_rule_test:
      # Mẫu ở 0m, 1m là 1; ở 2m..7m là 0.
      # 3m: mới active từ 2m, chưa đủ for: 2m.
      - eval_time: 3m
        alertname: CheckoutScrapeDown
        exp_alerts: []

      # 4m: điều kiện vẫn active, đủ 2m từ 2m.
      - eval_time: 4m
        alertname: CheckoutScrapeDown
        exp_alerts:
          - exp_labels:
              job: checkout
              instance: a
              severity: warning
            exp_annotations:
              summary: "Checkout scrape failed"

      # 8m: up đã về 1, không cấu hình keep_firing_for.
      - eval_time: 8m
        alertname: CheckoutScrapeDown
        exp_alerts: []
~~~

Chạy:

~~~bash
promtool test rules checkout.test.yml
~~~

Quy ước trong test: `1x1` tạo **hai** mẫu 1 ở 0m, 1m; `0x5` tạo **sáu** mẫu 0 ở 2m đến 7m; `1x3` tạo **bốn** mẫu 1 ở 8m đến 11m.

Test ở 3m không thấy **firing** vì alert còn pending; `alert_rule_test` kiểm tra **các alerts đang firing**, không nên hiểu exp_alerts rỗng nghĩa rule chưa từng active. Ở 4m alert firing; 8m đã hồi phục nên không firing.

Đây là ví dụ unit test định dạng theo Prometheus; nếu phiên bản `promtool` cũ, hãy đối chiếu cú pháp/semantics của phiên bản đi kèm Prometheus đang dùng.

### 13.3. Các kịch bản quan trọng phải test thêm

1. **Điều kiện hồi phục trước `for`**: không bao giờ firing.
2. **Điều kiện duy trì qua `for`**: firing tại evaluation đầu tiên đủ thời gian.
3. **Mất sample ở giữa pending**: pending reset nếu instance không active ở evaluation ấy.
4. **Target biến mất khỏi discovery**: `up==0` không còn sample; cần alert absence khác.
5. **`keep_firing_for`**: firing được giữ qua một quãng ngắt ngắn và giải quyết sau khoảng giữ.
6. **Labels thay đổi**: ví dụ `instance` đổi sau rollout; instance cũ và mới có lifecycle riêng.
7. **No traffic**: denominator của tỷ lệ lỗi thiếu/0; đảm bảo không coi no-data là healthy.
8. **Alertmanager silence/grouping**: firing tại Prometheus nhưng notification được xử lý đúng.
9. **Ranh giới `==`/`>`**: giá trị đúng bằng threshold có còn active không?
10. **Rule evaluation failure**: xác minh monitoring có phát hiện lỗi rule engine.

### 13.4. Thực hành có kiểm soát

Không cố ý làm production target ngừng hoạt động chỉ để thử alert nếu chưa có môi trường và quy trình thử sự cố an toàn. Nên chạy unit tests hoặc staging, sau đó quan sát trạng thái thực với quy tắc thử có receiver rõ ràng.

## 14. Runbook: “alert không firing” và “alert không resolve”

### 14.1. Khi alert không firing dù thấy metric vượt ngưỡng

Kiểm tra theo thứ tự:

1. **Rule đã được load chưa?** Xem Prometheus UI / Rules và `promtool check rules`.
2. **Evaluation có chạy thành công không?** Kiểm tra errors/last evaluation và logs.
3. **Expression có phần tử không?** Chạy expression nguyên văn ở chế độ Table tại cùng evaluation time.
4. **Bộ nhãn còn ổn định không?** Đừng để labels động làm thay identity mỗi lần.
5. **`for` đã đủ thời gian chưa?** Dùng timeline evaluation, không tính từ lúc deploy đoán chừng.
6. **Metric có đang stale/missing không?** Kiểm tra `up`, target discovery và kết quả riêng từng selector.
7. **Có mismatch khi vector matching không?** Hai vế riêng có sample nhưng phép chia rỗng vì nhãn khác nhau.
8. **Có dùng `bool` sai không?** Trường hợp này thường làm alert **firing quá nhiều**, nhưng vẫn nên kiểm tra.
9. **Alert đã firing ở Prometheus nhưng không notification?** Điều tra Alertmanager route/silence/inhibition, đừng sửa `for`.

### 14.2. Khi alert cứ firing dù ứng dụng đã phục hồi

1. Kiểm tra expression tại evaluation time **thực tế** (không chỉ giao diện app báo healthy).
2. Với `rate(...[5m])`, dữ liệu lỗi cũ còn trong cửa sổ trượt; threshold có thể vẫn vượt.
3. Xem `keep_firing_for`: alert có thể firing do timer giữ, dù expression đã rỗng.
4. Xem annotations và labels: bạn đang nhìn alert instance nào? Một Pod có thể khỏe nhưng Pod khác vẫn lỗi.
5. Xác nhận scrape mới đã được Prometheus nhận, không chỉ ứng dụng khởi động lại.
6. Nếu Prometheus đã inactive nhưng Alertmanager vẫn báo firing, xem pipeline cập nhật/resolved, kết nối và receiver.
7. Nếu notification “repeat” tiếp tục đến, kiểm tra Alertmanager `repeat_interval` và resolved routing.
8. Với replicated Prometheus, kiểm tra xem một replica còn gửi firing hay không.

### 14.3. Khi alert tự “hết” nhưng thực tế chưa xử lý sự cố

Đây thường là tình huống **dữ liệu không còn** hoặc nhãn thay đổi:

- Target biến mất khỏi discovery nên `up==0` không còn phần tử.
- Metric đã được đổi tên hoặc histogram bucket thay đổi sau rollout.
- Vector matching bỏ mất series phía numerator/denominator.
- Counter reset/recording rule ngừng cập nhật làm expression rỗng.
- Pod cũ đổi sang Pod mới với instance label khác.
- Query có matcher `namespace`/`job` không còn đúng.

Cần phân biệt **điều kiện không còn thỏa** với **không thể đo điều kiện**. Với những tín hiệu bắt buộc, thiết kế cả alerts về **missing telemetry**.

## 15. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Rule có `for: 5m` nhưng chưa firing sau 5m sự cố | Scrape/evaluation mới phát hiện, lịch đánh giá chưa đủ | Xem mốc đầu pending và evaluation interval |
| Alert pending rồi inactive khi metric lướt qua threshold | Điều kiện không duy trì đủ `for` | Kiểm tra cửa sổ metric và ngưỡng phù hợp |
| Alert firing trên target `up=1` | Dùng `up == bool 0` làm expression | Dùng `up == 0` để lọc |
| `up==0` không báo target đã bị xóa khỏi discovery | Không còn series `up` | Bổ sung absent/expected inventory |
| Alert chuyển inactive khi vẫn có sự cố thật | Metric/recording output mất hoặc nhãn đổi | Giám sát no-data và labels, không coi rỗng là phục hồi |
| Alert không resolve dù threshold đã trở lại | Có `keep_firing_for` hoặc range window còn lỗi cũ | Kiểm tra timer, biểu thức và dữ liệu cập nhật |
| Alert có nhiều instances cùng tên | Một rule sinh mỗi nhãn một alert | Chọn aggregation và grouping theo service/instance |
| Alert không giữ đủ `for` | Đưa `$value` hoặc timestamp biến động vào labels | Chuyển giá trị động sang annotations |
| Không thấy `$labels.instance` | Biểu thức `sum by(service)` loại `instance` | Dùng nhãn thật còn trên kết quả |
| Không có Slack khi Prometheus firing | Alertmanager group_wait, silence, inhibition hoặc lỗi route | Kiểm tra Alertmanager riêng |
| Notification resolved không xuất hiện | Receiver không gửi resolved, chưa hết giữ firing hoặc pipeline trễ | Kiểm tra `send_resolved` và kết nối |
| Alert p95 trống sau rollout | Histogram bị thiếu/mismatch, query rỗng | Chẩn đoán histogram và missing telemetry |
| Ratio alert không firing vì service không có traffic | Không có denominator phù hợp hoặc thiếu numerator | Giám sát availability/traffic riêng |
| Group alert query quá tốn tài nguyên | Metric cardinality cao, rate windows dài, nhiều rules | Dùng recording rules hợp lý, giảm labels động |
| `ALERTS` không có sample inactive | Synthetic series được stale khi inactive | Dùng Alerts UI hoặc rule definitions để xem toàn bộ rules |
| Count firing là No data | Không có sample `ALERTS{alertstate="firing"}` | Hiểu vector rỗng khác với alert count 0 |
| Query trên giao diện đúng nhưng rule vẫn sai | Query ở evaluation time/labels khác hoặc rule load lỗi | So expr chính xác, rule execution và timestamps |
| Sự cố Prometheus down nhưng không có alert từ chính nó | Rule engine cũng ngừng chạy | Giám sát chéo/HA ngoài Prometheus |
| Silence xong tưởng hệ thống đã hồi phục | Silence chỉ chặn notification | Xem Prometheus state và metric thực |
| Alert flapping liên tục | Ngưỡng sát noise, scrape không ổn hoặc keep-firing chưa phù hợp | Chỉnh metric window, `for`, keep-firing, runbook |
| `promtool check rules` PASS nhưng alert vẫn sai | Kiểm tra cú pháp khác kiểm tra behavior | Viết unit tests và chạy trên dữ liệu thật |

## 16. Bài tập tự đánh giá có đáp án

### Bài 1 — Điều kiện inactive

Rule `up{job="checkout"} == 0`, target có `up=1`. Trạng thái alert instance đó là gì?

**Đáp án:** inactive, vì biểu thức comparison bình thường **không trả sample** cho target này.

### Bài 2 — Giá trị 0 có nghĩa gì?

Rule `up == 0` trả một phần tử có sample value=0. Có phải phần tử đó không kích hoạt alert?

**Đáp án:** Không. Alert active theo **sự hiện diện của phần tử vector**. Giá trị 0 là giá trị `up` gốc đã vượt qua bộ lọc `==0`.

### Bài 3 — Bẫy `bool`

Vì sao `up == bool 0` có thể cảnh báo cả target khỏe?

**Đáp án:** Nó trả sample 0 cho target khỏe (vẫn hiện diện) và 1 cho target lỗi. Alert rule không coi sample 0 là “false” sau khi expression đã tính; phải dùng `up==0` để lọc.

### Bài 4 — Timeline pending

Group interval=30s, `for:2m`, expression bắt đầu active ở lần đánh giá 10:00 và active liên tục. Khi nào có thể firing?

**Đáp án:** ở lần đánh giá **10:02** trong lịch lý tưởng của ví dụ; ngoài đời phụ thuộc lịch scrape/evaluation và không phải chính xác hai phút từ khi ứng dụng bị lỗi.

### Bài 5 — Pending bị ngắt

Expression active 1 phút 30 giây rồi rỗng một lần đánh giá, sau đó active trở lại. Với `for:2m`, thời gian pending được cộng dồn?

**Đáp án:** Không. Instance ngắt pending khi không còn active; lần sau bắt đầu pending mới cho label set đó.

### Bài 6 — Phục hồi khi không có keep-firing

Alert firing, target `up` chuyển từ 0 sang 1 và được rule đánh giá. Không có `keep_firing_for` thì chuyện gì xảy ra?

**Đáp án:** Phần tử rời khỏi expression vector và alert instance trở về inactive ở lần đánh giá đó.

### Bài 7 — Thời gian giữ firing

Alert đã firing, `keep_firing_for: 3m` và expression rỗng từ 10:03 liên tục. Khi nào hết firing?

**Đáp án:** vào lần đánh giá đầu tiên sau khi hết thời gian giữ 3 phút kể từ lần cuối condition còn true, xấp xỉ **10:06** trong timeline lý tưởng.

### Bài 8 — `[5m]` và `for:10m`

Chúng có giống nhau không? Có thể gọi tổng là “15 phút chờ” không?

**Đáp án:** Không. `[5m]` là cửa sổ mẫu dùng tính metric; `for:10m` là thời gian biểu thức phải còn active. Hai khoảng không tự động cộng thành thời gian chờ chính xác.

### Bài 9 — Resolved trong Alertmanager

Prometheus đã chuyển inactive nhưng người trực chưa nhận notification resolved. Có phải Prometheus vẫn firing?

**Đáp án:** Không đủ căn cứ. Kiểm tra trạng thái Prometheus riêng; Alertmanager có `group_interval`, receiver `send_resolved` và cơ chế notification, nên message resolved có thể muộn hoặc không gửi.

### Bài 10 — Nhãn thay đổi

Rule có `for:10m` và label `current_error_ratio="{{ $value }}"`. Giá trị thay đổi mỗi phút. Điều gì có thể xảy ra?

**Đáp án:** Nhãn đổi làm identity khác nhau, pending có thể liên tục khởi động lại. Đưa giá trị động vào `annotations`.

### Bài 11 — Một Pod biến mất

Job có ba Pods a,b,c; c biến mất khỏi discovery, a/b vẫn có `up=1`. `absent(up{job="checkout"})` có trả 1 không?

**Đáp án:** Không. Selector còn series a/b. Dùng expected inventory/replica metrics nếu cần phát hiện từng Pod thiếu.

### Bài 12 — Unit test firing

Rule `for:2m`, metric `up=0` từ 2m đến 7m, 8m trở lại 1. Tại 3m, 4m, 8m alert có firing không?

**Đáp án:** 3m chưa firing (pending); 4m firing; 8m không firing nếu không có `keep_firing_for`.

### Bài 13 — Firing nhưng bị silence

Alertmanager silence `service="checkout"`, Prometheus rule đang firing. Sự cố đã được giải quyết?

**Đáp án:** Không. Silence chặn notification theo matcher, **không thay đổi** state của Prometheus.

### Bài 14 — Mất số liệu p95

P95 rule ngừng firing sau deploy, biểu thức p95 trả vector rỗng, `up` của exporter cũng biến mất. Có thể kết luận latency đã cải thiện?

**Đáp án:** Không. Đó là dấu hiệu mất telemetry/target hoặc thay đổi metric, phải điều tra riêng và có alert missing data.

## 17. Checklist vận hành alert lifecycle

- [ ] Định nghĩa rõ metric/điều kiện mà alert phải phát hiện.
- [ ] Kiểm tra expression ở dạng **instant vector** tại evaluation time.
- [ ] Hiểu sample value bằng 0 khác với **không có sample**.
- [ ] Không dùng comparison `bool` trực tiếp cho alert lọc threshold.
- [ ] Phân biệt `inactive`, `pending`, `firing` và thông điệp resolved.
- [ ] Chọn `for` theo thời gian sự cố được phép kéo dài trước firing.
- [ ] Kiểm tra scrape interval, rule group interval và range selector `[5m]`.
- [ ] Hiểu `for` tính theo những lần expression còn active, không cộng dồn khi bị ngắt.
- [ ] Chỉ dùng `keep_firing_for` khi muốn giữ firing qua nhiễu ngắn; chấp nhận resolve trễ.
- [ ] Không xem keep-firing là hysteresis theo **giá trị**.
- [ ] Kiểm thử cả phục hồi trước `for` và phục hồi sau firing.
- [ ] Kiểm thử khi metric absent, stale, đổi nhãn hoặc target biến mất khỏi discovery.
- [ ] Giám sát mất telemetry riêng với vượt ngưỡng nghiệp vụ.
- [ ] Dùng labels ổn định làm identity và định tuyến alerts.
- [ ] Chuyển `$value` và chi tiết thay đổi theo thời gian vào annotations.
- [ ] Giữ labels `cluster,service,namespace` phù hợp nếu muốn alert theo dịch vụ.
- [ ] Không tạo quá nhiều alert instances bởi nhãn request/user ID.
- [ ] Hiểu Alertmanager route/silence/inhibition/group_wait không thay đổi pending/firing.
- [ ] Kiểm tra `send_resolved` và trạng thái receiver khi cần notification phục hồi.
- [ ] Quan sát Alerts/Rules UI, `ALERTS` và HTTP API khi debug.
- [ ] Theo dõi health/rule evaluation failures và giám sát chính Prometheus từ ngoài.
- [ ] Chạy `promtool check rules` và `promtool test rules` trước production.
- [ ] Mỗi alert có owner/severity rõ ràng, annotations và runbook.
- [ ] Alert quan trọng có test về ngưỡng, pending, firing, hồi phục và data loss.
- [ ] Đối chiếu tình trạng ứng dụng với metric thực, không chỉ dựa vào notification.

**Điểm cốt lõi:** Một alerting rule không tự đánh giá “đúng/sai” như câu lệnh `if` thông thường. Nó tạo **instant vector các phần tử đang active**. Khi một phần tử lần đầu xuất hiện, alert sẽ **pending** nếu có `for`; nó chuyển **firing** sau khi điều kiện duy trì đủ thời gian. Khi phần tử biến mất, alert trở về **inactive**, trừ khi đã firing và đang được giữ bởi `keep_firing_for`. “Resolved” là thông tin phục hồi được chuyển tiếp, **không phải một trạng thái active ngang hàng với pending/firing**. Alertmanager điều khiển **notification**, còn độ tin cậy của cảnh báo phụ thuộc biểu thức PromQL, danh tính labels và việc phân biệt data loss với phục hồi thật.

## Tài liệu tham khảo

- [Prometheus — Alerting rules: for, keep_firing_for, labels và annotations](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Unit testing for rules: promtool test rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
- [Prometheus — Recording rules và promtool check rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — PromQL operators: comparison, bool, vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — PromQL basics: instant vectors, range selectors, staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Alertmanager concepts: grouping, silences, inhibition](https://prometheus.io/docs/alerting/latest/alertmanager/)
- [Prometheus — Alertmanager configuration: group_wait, group_interval, repeat_interval](https://prometheus.io/docs/alerting/latest/configuration/)
- [Prometheus — HTTP API: alerts và rules](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Alerting best practices](https://prometheus.io/docs/practices/alerting/)
