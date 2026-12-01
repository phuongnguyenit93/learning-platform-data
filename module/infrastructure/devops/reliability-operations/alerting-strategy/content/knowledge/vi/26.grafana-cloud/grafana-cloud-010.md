# Đối chiếu ngữ nghĩa trạng thái trước khi chuyển đổi công cụ

Chuyển một hệ thống cảnh báo sang công cụ khác không chỉ là sao chép PromQL, ngưỡng và tên alert. Hai nền tảng có thể dùng những tên trạng thái khác nhau, đánh giá dữ liệu thiếu theo cách khác nhau, giữ alert firing trong thời gian phục hồi khác nhau và phát notification theo vòng đời khác nhau. Nếu chỉ ánh xạ `firing` sang `Alerting` hoặc `resolved` sang `Normal`, đội vận hành có thể gặp page sớm hơn, muộn hơn, bị lặp hoặc biến mất trong quá trình chuyển đổi.

Với Prometheus, Alertmanager và Grafana Cloud Alerting, cần phân biệt ba lớp: **trạng thái rule evaluation**, **trạng thái alert instance** và **trạng thái notification/delivery**. Một rule có thể đang pending trong khi chưa có notification; alert instance có thể đã resolved nhưng notification resolved bị lỗi; một query có thể trả No Data mà không đồng nghĩa dịch vụ khỏe hoặc đã phục hồi. Bài học này giúp lập bảng đối chiếu ngữ nghĩa trước khi migrate, kiểm thử từng chuyển trạng thái và xác nhận hệ thống mới giữ được hành vi vận hành mong muốn.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt rule state, alert instance state và notification status.
- Đối chiếu vòng đời Prometheus alerting rule với Grafana Cloud Alerting.
- Phân biệt Prometheus-managed rule và Grafana-managed rule.
- Xử lý khác biệt giữa pending, firing/alerting, recovering, resolved/normal, No Data và Error.
- Xác định ảnh hưởng của `for`, pending period, keep-firing/recovery behavior và evaluation interval.
- Đối chiếu grouping, routing, silence/mute timing và resolved notifications.
- Viết bảng tương đương ngữ nghĩa và bộ test trước khi chuyển đổi production.
- Triển khai song song, so sánh kết quả và có kế hoạch rollback an toàn.

## 1. Vì sao phải đối chiếu ngữ nghĩa trạng thái?

Hai công cụ có thể hiển thị một nhãn trạng thái giống nhau nhưng ý nghĩa hoặc thời điểm chuyển trạng thái khác nhau. Ví dụ:

- Prometheus có trạng thái `pending` khi điều kiện alert đúng nhưng chưa đủ thời gian `for`.
- Grafana-managed alert rule cũng có thể có `Pending`, nhưng còn các tùy chọn xử lý No Data, Error và giữ trạng thái firing khi điều kiện đã hồi phục.
- Prometheus alert instance chuyển sang `firing`; Grafana thường hiển thị trạng thái rule/instance là `Alerting`.
- Prometheus alert instance không còn được trả về từ biểu thức sẽ chuyển sang trạng thái kết thúc và Alertmanager có thể nhận sự kiện resolved.
- Grafana rule có thể trở về `Normal`, hoặc đi qua `Recovering` nếu cấu hình giữ firing trong thời gian phục hồi; notification pipeline có trạng thái resolved riêng.
- Query trả vector rỗng trong Prometheus thường có nghĩa không có alert instance cho biểu thức đó; trong Grafana, No Data có thể được xử lý theo chính sách cấu hình riêng.

Những khác biệt này ảnh hưởng trực tiếp tới:

1. **Thời điểm paging:** người trực có thể nhận alert sớm hoặc muộn hơn dự kiến.
2. **Độ tin cậy:** dữ liệu mất hoặc query lỗi có thể bị hiểu nhầm là trạng thái bình thường.
3. **Thông báo kết thúc:** notification resolved có thể không tới cùng receiver/thread như firing.
4. **Số lượng incident:** một trạng thái No Data hoặc Error có thể tạo thêm alert riêng.
5. **Khả năng so sánh:** khi chạy song song hai nền tảng, số alert khác nhau có thể do semantics chứ không phải rule sai.

Vì vậy, migrate phải bảo toàn **hợp đồng vận hành**: điều kiện nào được phát hiện, sau bao lâu, khi thiếu dữ liệu thì làm gì, ai nhận thông báo và điều kiện nào được xem là phục hồi.

## 2. Phân biệt ba lớp trạng thái

Không nên dùng một bảng ánh xạ duy nhất cho tất cả khái niệm. Trước hết, xác định trạng thái thuộc lớp nào.

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Rule evaluation state | Lần đánh giá rule hiện tại có thành công và trả dữ liệu gì? | Evaluation success, No Data, Error |
| Alert instance/rule state | Điều kiện cảnh báo đang ở giai đoạn nào? | Inactive/Normal, Pending, Firing/Alerting, Recovering |
| Notification state | Sự kiện đã được gửi, nhắc lại, resolved hoặc giao tới receiver chưa? | Firing notification, resolved notification, delivery success/failure |

Một số nền tảng hiển thị trạng thái ở cấp rule; nền tảng khác hiển thị trạng thái của từng alert instance. Một rule có thể tạo nhiều instance theo labels. Ví dụ, một rule `HighErrorRate` có thể có một instance `region=ap-southeast-1` đang firing và một instance `region=eu-west-1` đang normal. Đừng so sánh trạng thái rule tổng thể với trạng thái từng instance mà không làm rõ phạm vi.

### 2.1. Ví dụ về ba lớp khác nhau

Giả sử query PromQL thành công và trả về một series có error ratio vượt ngưỡng:

1. Rule evaluation thành công.
2. Alert instance bắt đầu pending.
3. Sau thời gian chờ, alert instance firing.
4. Notification policy chọn receiver và tạo notification.
5. Receiver có thể gửi thành công, thất bại hoặc retry.
6. Khi điều kiện không còn đúng, alert instance kết thúc; notification resolved được tạo theo cấu hình.

Nếu bước 5 thất bại, alert vẫn có thể đang firing. Trạng thái delivery lỗi không có nghĩa rule đã resolve. Nếu query lỗi ở bước 1, trạng thái rule có thể là Error nhưng không thể kết luận alert condition bình thường.

## 3. Vòng đời alert trong Prometheus

Với Prometheus alerting rule, vòng đời phổ biến gồm:

```text
INACTIVE
   |
   | expression trả về series thỏa điều kiện
   v
PENDING
   |
   | điều kiện duy trì đủ thời gian `for`
   v
FIRING
   |
   | expression không còn trả về alert instance
   v
RESOLVED / INACTIVE
```

Các điểm cần ghi lại:

- Nếu rule không khai báo `for`, alert có thể chuyển firing ngay ở lần evaluation đầu tiên có kết quả.
- Nếu có `for: 5m`, điều kiện phải duy trì đủ thời gian trước khi chuyển firing.
- Khi biểu thức không còn trả về series, alert instance kết thúc theo rule semantics.
- `keep_firing_for` (ở các phiên bản Prometheus hỗ trợ) có thể giữ alert firing thêm một khoảng sau khi điều kiện không còn đúng để giảm flapping.
- Alertmanager nhận các trạng thái alert và quản lý grouping, routing, inhibition, silence cùng notification.

Ví dụ rule:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: checkout_error_ratio > 0.05
        for: 5m
        labels:
          service: checkout
          severity: page
        annotations:
          summary: "Checkout error ratio is high"
```

Rule trên có điều kiện vượt 5% và phải duy trì đủ 5 phút mới firing. `for` không phải thời gian gửi notification; đó là thời gian chờ trước khi alert instance chuyển firing. Alertmanager có các timer riêng như `group_wait`, `group_interval` và `repeat_interval`.

## 4. Vòng đời alert trong Grafana Cloud Alerting

Grafana Alerting có thể quản lý rule theo hai mô hình chính:

- **Grafana-managed alert rules:** Grafana thực hiện đánh giá rule theo datasource/query và lịch evaluation của rule group.
- **Data source-managed alert rules:** rule được quản lý/đánh giá bởi datasource tương thích, ví dụ Prometheus hoặc Mimir; Grafana hiển thị và có thể quản lý tùy khả năng datasource.

Hai mô hình này không nên được xem là giống nhau chỉ vì chúng xuất hiện trong cùng giao diện Grafana. Trước khi migrate, ghi lại rule thuộc mô hình nào, nơi thực hiện evaluation, nơi lưu trạng thái và nơi xử lý notification.

Grafana-managed alerting thường có các trạng thái rule/instance như:

| Trạng thái Grafana | Ý nghĩa tổng quát |
|---|---|
| `Normal` | Điều kiện cảnh báo không đang kích hoạt; rule được đánh giá bình thường |
| `Pending` | Điều kiện đã đúng nhưng chưa đủ pending period |
| `Alerting` | Điều kiện đã đủ thời gian và alert đang hoạt động |
| `Recovering` | Điều kiện đã trở lại bình thường nhưng rule còn giữ trạng thái alerting trong thời gian recovery/keep-firing nếu được cấu hình |
| `No Data` | Evaluation không có dữ liệu theo cách Grafana nhận diện là No Data |
| `Error` | Query hoặc evaluation gặp lỗi |

Tên trạng thái, tùy chọn xử lý No Data/Error và chi tiết chuyển trạng thái có thể phụ thuộc phiên bản Grafana, loại rule và cấu hình. Hãy xác minh trên phiên bản Grafana Cloud đang dùng và ghi lại state history của một rule thử. Không giả định mọi trạng thái đều xuất hiện trong mọi loại datasource-managed rule.

### 4.1. `Pending` và pending period

`Pending` biểu thị điều kiện đã được đáp ứng nhưng chưa vượt qua khoảng chờ. Khi migrate, so sánh:

- Prometheus `for` với Grafana pending period.
- Evaluation interval và độ trễ từ lúc metric thay đổi tới lần đánh giá kế tiếp.
- Thời điểm bắt đầu tính pending.
- Hành vi khi query không có dữ liệu trong khi đang pending.
- Hành vi khi điều kiện chập chờn rồi đúng trở lại.

Hai cấu hình đều ghi “5 phút” chưa chắc firing ở cùng thời điểm nếu evaluation interval, rule group scheduling hoặc cách xử lý No Data khác nhau.

### 4.2. `Alerting`, `Recovering` và `Normal`

`Alerting` là trạng thái cảnh báo đang hoạt động trong Grafana. Khi điều kiện không còn đúng, rule có thể trở về `Normal` ngay hoặc đi qua `Recovering` nếu có cấu hình giữ trạng thái firing trong khoảng phục hồi.

Không ánh xạ `Recovering` thành một alert mới nếu mục tiêu của nó chỉ là trì hoãn thông báo resolved. Cần kiểm tra:

- Notification firing có tiếp tục được xem là active trong recovery period không?
- Khi nào notification resolved được tạo?
- Nếu điều kiện firing trở lại trong recovery period, trạng thái chuyển như thế nào?
- Nếu query chuyển sang No Data/Error trong recovery period, chính sách nào được áp dụng?

`Normal` là trạng thái rule/instance bình thường; `resolved` thường là trạng thái của notification/event gửi tới contact point. Hai từ này liên quan nhưng không phải cùng một lớp.

## 5. Đối chiếu trạng thái Prometheus và Grafana

Bảng sau là bản đồ khái niệm ban đầu. Nó không thay thế việc kiểm thử theo phiên bản và loại rule cụ thể.

| Prometheus/Alertmanager | Grafana Cloud Alerting | Điều phải xác minh khi migrate |
|---|---|---|
| Không có alert instance / inactive | `Normal` | Query trả empty vector có được coi là normal hay No Data? |
| `pending` | `Pending` | Thời điểm bắt đầu pending, evaluation interval và reset behavior |
| `firing` | `Alerting` | Labels, instance identity, thời điểm chuyển và notification grouping |
| `firing` còn giữ sau khi điều kiện hồi phục với `keep_firing_for` | Có thể tương ứng `Recovering` hoặc hành vi keep-firing tùy rule model | Thời gian giữ firing và điều kiện gửi resolved |
| Alert instance kết thúc; Alertmanager có thể phát resolved | Rule/instance về `Normal`; notification có thể phát `resolved` | Notification resolved có được gửi và cập nhật đúng incident/thread không? |
| Query trả empty vector | Có thể là `Normal` hoặc `No Data` tùy query/rule và cấu hình Grafana | Phân biệt “không có alert result” với “datasource không trả dữ liệu” |
| Query/evaluation error | `Error` hoặc cách xử lý lỗi đã cấu hình | Error có tạo alert riêng, giữ state trước hay được xử lý theo chính sách khác? |
| Target không scrape được, `up == 0` | Alert condition true nếu query nhận được series `up=0` | Phân biệt `up=0` với series `up` biến mất hoàn toàn |
| Notification delivery failure | Delivery error/retry ở integration | Rule state có thể vẫn Alerting; cần metric/log delivery riêng |

### 5.1. Đừng ánh xạ máy móc empty vector sang No Data

Trong Prometheus, biểu thức `some_metric > 10` có thể trả vector rỗng khi không có series nào thỏa điều kiện. Đây là hành vi bình thường của PromQL; không nhất thiết là query không có dữ liệu.

Trong Grafana, No Data thường nói về kết quả query/evaluation không có dữ liệu theo quy tắc nhận diện của alert rule. Tùy cấu hình, Grafana có thể giữ trạng thái trước, chuyển rule sang Normal, chuyển sang No Data hoặc tạo alert instance đặc biệt cho tình trạng datasource No Data. Cần kiểm tra cách rule được cấu hình.

Ví dụ:

- Metric tồn tại với giá trị 5, điều kiện `> 10` trả empty vector: không có alert condition.
- Metric không tồn tại hoặc datasource trả rỗng cho query: có thể kích hoạt No Data tùy rule/query model.
- Datasource timeout hoặc query syntax lỗi: đây là Error, không phải No Data.

Khi migrate, test cả ba trường hợp: metric bình thường dưới ngưỡng, metric/series biến mất và datasource/query lỗi.

## 6. Xử lý No Data và Error là quyết định vận hành

Không nên chọn cùng một hành vi cho mọi rule. Với mỗi alert, xác định dữ liệu thiếu có nghĩa gì:

| Tình huống | Cách diễn giải có thể | Hành động gợi ý |
|---|---|---|
| Không có event mới nhưng source heartbeat mới | Có thể không có dữ liệu nghiệp vụ | Không page chỉ vì output count bằng 0 |
| Metric quan trọng biến mất ngoài dự kiến | Có thể instrumentation/exporter/discovery lỗi | Tạo alert telemetry hoặc No Data theo chính sách |
| Datasource timeout | Không thể kết luận sức khỏe service | Xử lý Error, giữ nhận biết trạng thái không xác định |
| Query trả empty vì điều kiện không thỏa | Không có alert instance | Normal/inactive theo semantics |
| Một partition không có series trong khi inventory kỳ vọng partition đó | Có thể mất một phần dữ liệu | Phát hiện missing partition bằng inventory/expected series |

Grafana có các lựa chọn xử lý No Data và Error ở cấp rule, nhưng tên lựa chọn và hành vi chi tiết phụ thuộc phiên bản. Có thể gặp các lựa chọn tương đương như chuyển sang alerting, normal, giữ trạng thái trước hoặc biểu diễn trạng thái No Data/Error. Hãy ghi rõ lựa chọn đang dùng trong migration mapping; không để mặc định không được xem xét.

Một số cấu hình có thể tạo alert instance đặc biệt cho datasource No Data hoặc datasource Error. Nếu bật, hãy kiểm tra labels, tên alert, routing và grouping của những instance này. Chúng có thể làm tăng số notification hoặc đi vào fallback receiver nếu chưa có route phù hợp.

## 7. `for`, pending period và recovery period

Ba khoảng thời gian dễ bị nhầm:

- **Evaluation interval:** tần suất rule được đánh giá.
- **Pending/`for`:** thời gian điều kiện phải duy trì trước khi alert chuyển sang firing/alerting.
- **Recovery/keep-firing:** thời gian giữ trạng thái cảnh báo sau khi điều kiện đã trở lại bình thường, nếu nền tảng hỗ trợ và được cấu hình.

Ví dụ Prometheus:

```yaml
- alert: ApiLatencyHigh
  expr: api_latency_p95_seconds > 0.8
  for: 5m
```

Ví dụ Grafana-managed rule có thể cấu hình evaluation interval, pending period và keep firing for qua giao diện hoặc provisioning. Không sao chép riêng giá trị `5m` mà bỏ qua evaluation interval và keep-firing behavior.

### 7.1. Lập timeline chuyển trạng thái

Giả sử evaluation mỗi phút, điều kiện bắt đầu đúng tại 10:01, pending period là 5 phút:

| Thời điểm | Điều kiện | Prometheus `for: 5m` | Grafana pending period 5m |
|---|---|---|---|
| 10:00 | Bình thường | Inactive | Normal |
| 10:01 | Vượt ngưỡng lần đầu | Pending | Pending |
| 10:03 | Vẫn vượt | Pending | Pending |
| 10:05 | Vẫn vượt | Pending (mới đủ 4 phút) | Pending (mới đủ 4 phút) |
| 10:06 | Vẫn vượt | Firing nếu lần evaluation xác nhận đủ 5 phút | Alerting nếu lần evaluation xác nhận đủ pending period |
| 10:07 | Điều kiện trở lại bình thường | Resolved/inactive theo rule semantics | Normal hoặc Recovering tùy cấu hình |

Bảng là timeline minh họa với giả định cả hai nền tảng đánh giá đúng mỗi phút và bắt đầu tính pending ở cùng mốc. Trong thực tế, scheduling, evaluation delay, rule group và thời điểm sample có thể làm thời gian khác đi. Hãy dùng test fixture hoặc alert history để xác nhận.

### 7.2. Hysteresis và giữ firing

Nếu metric dao động quanh ngưỡng, có thể dùng hai ngưỡng kích hoạt/phục hồi hoặc giữ firing thêm thời gian để tránh flapping. Khi chuyển đổi, so sánh cả:

- Điều kiện bắt đầu firing.
- Điều kiện ngừng firing.
- Khoảng giữ trạng thái.
- Số lần chuyển trạng thái trong một khoảng thời gian.
- Thời điểm notification resolved thực sự được gửi.

Nếu Grafana rule dùng recovery threshold hoặc keep-firing period, ghi rõ semantics của cấu hình đó và test tình huống metric vừa hồi phục rồi tăng lại trong thời gian recovery.

## 8. Alert instance identity và labels

Hai nền tảng chỉ có thể giữ cùng ý nghĩa grouping/routing nếu alert identity và labels được chuyển đổi nhất quán.

Trước khi migrate, lập bảng cho từng label:

| Label | Vai trò | Yêu cầu khi chuyển đổi |
|---|---|---|
| `alertname` | Nhận diện loại cảnh báo | Giữ tên ổn định hoặc có mapping rõ ràng |
| `service` | Service owner và phạm vi | Giá trị chuẩn hóa |
| `environment` | Phân biệt production/staging | Không để môi trường trộn lẫn |
| `region` / `cluster` | Failure domain | Giữ nếu lỗi có thể độc lập theo vùng/cluster |
| `team` | Định tuyến owner | Mapping tới team/contact point chính xác |
| `severity` | Mức phản ứng | Mapping page/warning/ticket có chủ đích |

Không đưa timestamp, request ID hoặc giá trị metric biến động vào labels. Những giá trị này có thể làm fingerprint thay đổi liên tục và tạo nhiều alert instance. Dùng annotations để hiển thị chi tiết thay đổi.

Grafana có thể bổ sung labels/metadata nội bộ hoặc datasource labels tùy loại rule. Khi import hoặc chuyển rule, kiểm tra labels thực tế của alert instance trong trạng thái firing, No Data và Error; không chỉ xem phần cấu hình rule.

## 9. Đối chiếu grouping và notification policies

Prometheus Alertmanager dùng route tree, `group_by`, `group_wait`, `group_interval` và `repeat_interval`. Grafana Alerting dùng notification policy tree, contact points và các thiết lập grouping/timing tương ứng. Tên và cấu trúc cấu hình có thể khác, nên cần so sánh hành vi thực tế.

| Alertmanager | Grafana Alerting | Câu hỏi cần xác minh |
|---|---|---|
| Receiver | Contact point | Đích nhận và credential có tương ứng không? |
| Route tree | Notification policy tree | Matcher và thứ tự/ưu tiên route có giữ ý nghĩa không? |
| `group_by` | Group by labels | Có giữ cùng failure domain không? |
| `group_wait` | Group wait | Notification đầu tiên có bị trì hoãn tương đương không? |
| `group_interval` | Group interval | Cập nhật group có cùng nhịp không? |
| `repeat_interval` | Repeat interval | Nhắc lại alert chưa xử lý có cùng chính sách không? |
| Silence | Silence | Matcher, thời gian và phạm vi có được chuyển đúng không? |
| Inhibition | Không nên giả định có ánh xạ một-một ở mọi mô hình; kiểm tra khả năng và cấu hình tương ứng | Alert phụ có bị che đúng failure domain không? |

Không đánh giá parity chỉ bằng số lượng receiver. Kiểm tra alert mẫu với labels đại diện, số group tạo ra, receiver cuối cùng và nội dung notification.

## 10. Silences, mute timings và trạng thái kết thúc

Alertmanager silence và Grafana silence/mute timing có thể khác về giao diện, cách quản lý và phạm vi áp dụng. Trước khi migrate, kiểm tra:

- Matcher có giữ nguyên ý nghĩa AND giữa các điều kiện không?
- Regex và giá trị label có được diễn giải tương đương không?
- Thời điểm bắt đầu/kết thúc, timezone và expiry có được giữ không?
- Silence có áp dụng cho alert instance, notification policy hay contact point theo cách nào?
- Có audit owner, comment và reference tới incident/change không?
- Khi silence kết thúc, alert còn firing có tạo notification theo đúng chính sách không?

Mute timing thường biểu diễn lịch không gửi notification trong một khoảng thời gian lặp lại; silence thường là một bộ matcher có thời hạn cho tập alert cụ thể. Không coi hai khái niệm là thay thế hoàn toàn nếu phạm vi và vòng đời khác nhau.

Đặc biệt kiểm tra notification resolved. Nếu firing bị gửi trước khi mute/silence bắt đầu, nhưng resolved xảy ra trong thời gian mute, cần biết người trực có nhận được cập nhật kết thúc hay không. Đây là một tình huống parity quan trọng để tránh incident bị bỏ mở.

## 11. Notification firing, resolved và delivery status

Trạng thái alert và trạng thái gửi thông báo phải được theo dõi riêng.

| Sự kiện | Ý nghĩa |
|---|---|
| Alert firing/Alerting | Điều kiện cảnh báo đang hoạt động |
| Notification firing | Notification về trạng thái cảnh báo đang hoạt động được tạo |
| Delivery success | Integration/contact point đã chấp nhận hoặc gửi thành công theo mức xác nhận mà nó cung cấp |
| Delivery failure | Gửi thất bại; alert có thể vẫn đang hoạt động |
| Alert resolved/Normal | Điều kiện cảnh báo không còn hoạt động theo rule semantics |
| Notification resolved | Bản cập nhật kết thúc được tạo/gửi theo cấu hình |

Một HTTP 200 từ webhook có thể chỉ chứng minh endpoint đã nhận request, không chứng minh người trực đã đọc hoặc acknowledge. Khi migrate, ghi rõ mức xác nhận cần thiết: accepted, delivered, acknowledged hay incident closed.

Kiểm tra contact point/integration có gửi resolved update không, có cập nhật cùng thread/incident không và có giữ reference ổn định không. Nếu hệ thống mới tạo message mới thay vì cập nhật thread, người trực vẫn cần tìm được incident tương ứng từ alertname, service, labels và incident ID.

## 12. Phân loại nguồn rule trước khi chuyển đổi

Trước khi import hoặc tái tạo rule, xác định nguồn quản lý:

| Nguồn | Nơi thực hiện evaluation | Việc cần kiểm tra |
|---|---|---|
| Prometheus alerting rules | Prometheus rule engine | PromQL, `for`, `keep_firing_for`, rule group interval và labels |
| Prometheus-compatible datasource-managed rules | Datasource như Prometheus/Mimir | Tính năng datasource, rule ownership, API và trạng thái được trả về Grafana |
| Grafana-managed alert rules | Grafana alert evaluator | Query model, expressions, pending/recovery, No Data/Error behavior |
| Legacy/externally managed alerts | Hệ thống nguồn bên ngoài | Mapping trạng thái và nơi thực hiện notification |

Không tạo một Grafana-managed rule mới trong khi rule datasource-managed cũ vẫn đang gửi notification mà chưa có kế hoạch cutover. Hai rule có thể tạo alert trùng dù tên và query giống nhau.

Nếu giữ datasource-managed rules, Grafana có thể chỉ là lớp hiển thị/notification tùy kiến trúc. Nếu chuyển sang Grafana-managed, cần kiểm tra biểu thức, datasource query model, rule evaluation interval và semantics trạng thái thay đổi ra sao.

## 13. Lập bảng hợp đồng ngữ nghĩa cho từng rule

Trước khi migrate, tạo một bảng cho từng rule quan trọng:

| Thuộc tính | Hệ thống hiện tại | Hệ thống đích | Bằng chứng cần có |
|---|---|---|---|
| Rule owner/source | Prometheus hay Grafana-managed? | Mô hình quản lý mới | Rule inventory và config |
| Query/expression | PromQL và labels | Query/condition tương ứng | Test cùng dữ liệu mẫu |
| Evaluation interval | Chu kỳ hiện tại | Chu kỳ mới | Timestamp state history |
| Pending/`for` | Thời gian và cách tính | Pending period | Test trước/sau mốc firing |
| Recovery/keep firing | Có/không và thời gian | Cấu hình tương ứng | Test resolve/flapping |
| No Data | Empty vector/missing series | Normal/No Data/Alerting/Keep Last State | Test dữ liệu rỗng và mất metric |
| Error | Rule/query error hiện tại | Error handling mới | Test datasource timeout/query error |
| Alert labels | Identity và routing | Labels mới | So sánh instance labels |
| Grouping/routing | Route/receiver | Policy/contact point | Test label set và receiver |
| Silence/mute | Matcher và thời hạn | Cấu hình mới | Test trong/ngoài cửa sổ |
| Resolved notification | Cách gửi/cập nhật | Cách gửi/cập nhật | Test cùng incident/thread |

Không ghi “tương đương” nếu chưa có test. Nếu một tính năng không có mapping trực tiếp, mô tả cách thay thế và rủi ro còn lại.

## 14. Ví dụ đối chiếu một rule error ratio

Rule hiện tại trong Prometheus:

```yaml
groups:
  - name: checkout-slo
    interval: 1m
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: checkout_error_ratio{environment="production"} > 0.05
        for: 5m
        labels:
          service: checkout
          team: payments
          severity: page
        annotations:
          summary: "Checkout error ratio above 5%"
          runbook_url: "https://runbooks.example.invalid/checkout-errors"
```

Khi tái tạo thành Grafana-managed rule, phải xác định:

- Query trả series theo cùng `environment`, `service` và `region` hay không.
- Condition dùng cùng toán tử `>` và cùng đơn vị tỷ lệ hay không.
- Pending period có bằng 5 phút và bắt đầu tại cùng thời điểm hay không.
- No Data được xử lý thế nào nếu metric `checkout_error_ratio` biến mất.
- Error được xử lý thế nào khi datasource timeout.
- Labels `service`, `team`, `severity` có xuất hiện trên alert instance để policy route không.
- Annotation summary và runbook link có được giữ và render đúng không.
- Khi query trở lại bình thường, alert có vào Recovering hay Normal và resolved notification được gửi khi nào.

Không chỉ so sánh tên rule hoặc ngưỡng 5%. Hãy chạy cùng chuỗi dữ liệu qua hai hệ thống và so sánh thời điểm Pending, Alerting/Firing, Normal/Resolved, cùng labels và notification.

## 15. Ma trận kiểm thử parity

Một bộ test migration nên có ít nhất các trường hợp sau:

| Kịch bản | Kết quả mong đợi cần đối chiếu |
|---|---|
| Metric bình thường | Cả hai hệ thống không tạo alert active |
| Vượt ngưỡng ngắn hơn pending period | Không firing/page |
| Vượt ngưỡng liên tục đủ pending period | Alert chuyển active trong sai số thời gian đã chấp nhận |
| Điều kiện phục hồi ngay sau firing | Cả hai gửi/biểu diễn resolved theo chính sách |
| Có recovery/keep-firing period | Thời gian giữ active và thời điểm resolved tương ứng |
| Query trả empty vector | Không nhầm với datasource No Data nếu semantics khác |
| Metric/series biến mất | No Data/absent behavior đã định nghĩa rõ |
| Datasource timeout hoặc query error | Error không bị hiểu nhầm là Normal |
| Một region lỗi, region khác khỏe | Instance labels và route giữ đúng failure domain |
| Alert có nhiều instance | Grouping và receiver tạo kết quả dự kiến |
| Silence/mute timing đang hoạt động | Notification bị chặn đúng phạm vi và thời gian |
| Receiver lỗi rồi phục hồi | Retry/resolved update không tạo duplicate incident |
| Alert firing lại trong recovery period | Trạng thái và notification được cập nhật theo chính sách |

Ghi lại sai số thời gian chấp nhận được. Hai hệ thống đánh giá ở chu kỳ khác nhau có thể lệch một evaluation interval; điều quan trọng là độ trễ có nằm trong hợp đồng phản ứng hay không.

## 16. Chạy song song và so sánh kết quả

Một phương án an toàn là chạy rule cũ và rule mới song song trong môi trường thử hoặc chế độ không gửi paging production:

1. Đồng bộ nguồn dữ liệu, timezone, scrape/evaluation interval và cửa sổ query.
2. Dùng cùng labels và tập test dữ liệu nếu có thể.
3. Tắt hoặc cô lập receiver production của hệ thống mới trong giai đoạn shadow để tránh gửi page trùng.
4. Thu state history và notification preview của cả hai nền tảng.
5. So sánh thời điểm pending, firing/alerting, recovering, normal/resolved và No Data/Error.
6. So sánh alert instance labels, grouping key, receiver/contact point và nội dung message.
7. Ghi lại chênh lệch, phân loại do semantics, query, datasource hay integration.
8. Chỉ bật gửi notification chính thức khi các chênh lệch quan trọng đã được giải thích và chấp nhận.

Không để cả hai hệ thống cùng paging một đội trong thời gian dài mà không có quy ước. Nếu cần shadow production, dùng contact point/kênh thử riêng, gắn nhãn `shadow=true` hoặc cấu hình policy không gửi ra kênh trực.

## 17. Quy trình cutover và rollback

### Trước cutover

- Hoàn tất inventory rule và hợp đồng ngữ nghĩa.
- Kiểm tra query, labels, pending/recovery, No Data/Error và notification policy.
- Test receiver, resolved update, silence/mute timing và escalation.
- Xác định thời điểm chuyển quyền gửi notification.
- Chuẩn bị cách khôi phục rule/receiver cũ và người chịu trách nhiệm.

### Trong cutover

1. Đưa hệ thống mới vào trạng thái sẵn sàng nhưng chưa paging production.
2. Xác minh rule evaluation và state history.
3. Chuyển routing/receiver theo từng nhóm service hoặc một phạm vi nhỏ.
4. Tắt đường gửi cũ tương ứng để tránh duplicate.
5. Theo dõi alert coverage, delivery success, MTTA và resolved updates.
6. Mở rộng theo từng đợt khi parity đạt yêu cầu.

### Điều kiện rollback

Rollback nếu có một trong các dấu hiệu:

- Alert quan trọng không firing hoặc firing trễ quá giới hạn.
- No Data/Error bị ánh xạ thành Normal và che mất lỗi datasource.
- Alert instance labels thay đổi khiến route/contact point sai.
- Resolved notification không tới đúng nơi hoặc incident không được cập nhật.
- Duplicate paging tăng hoặc notification bị mất.
- Silences/mute timings che cảnh báo ngoài phạm vi.

Khi rollback, khôi phục đường gửi và rule cũ theo kế hoạch; bảo đảm không bật cả hai đường paging cùng lúc. Ghi lại trạng thái alert đang hoạt động và đối soát các incident đã mở trong thời gian cutover.

## 18. Những lỗi thường gặp

- **Chỉ đổi tên `firing` thành `Alerting`:** bỏ qua pending, recovery và notification semantics. So sánh toàn bộ state transition.
- **Coi `Normal` là notification resolved:** rule state và notification event là hai lớp khác nhau. Test delivery resolved riêng.
- **Coi empty vector là No Data:** có thể tạo false positive hoặc thay đổi hành vi. Test query empty, missing series và datasource error riêng.
- **Bỏ qua Error handling:** query timeout có thể bị hiểu nhầm là không có cảnh báo. Xác định chính sách Error cho từng rule.
- **Giữ nguyên `for` nhưng đổi evaluation interval:** thời điểm firing có thể khác. So sánh timeline theo lần evaluation thực tế.
- **Không xét `keep_firing_for`/Recovering:** resolved notification đến sớm hoặc muộn hơn. Kiểm tra recovery period.
- **Migrate rule nhưng bỏ labels:** notification policy không match đúng team/service. So sánh labels của alert instance.
- **Đưa rule Prometheus-managed thành Grafana-managed mà không kiểm thử:** evaluation engine và No Data behavior có thể thay đổi. Chạy parity test.
- **Bật hai hệ thống paging cùng lúc:** người trực nhận duplicate. Dùng shadow receiver và cutover rõ ràng.
- **Không kiểm thử silence/mute timing:** cảnh báo mới có thể bị chặn hoặc resolved bị bỏ lỡ. Test trước, trong và sau thời gian mute.

## 19. Checklist trước khi chuyển đổi công cụ

- [ ] Đã xác định rule là Prometheus-managed, datasource-managed hay Grafana-managed.
- [ ] Đã phân biệt rule state, alert instance state và notification/delivery state.
- [ ] Có bảng mapping `inactive/normal`, `pending`, `firing/alerting`, `recovering`, `resolved`, `No Data` và `Error`.
- [ ] Đã xác minh query empty vector khác No Data và Error.
- [ ] Evaluation interval và pending period được so sánh bằng timeline.
- [ ] `keep_firing_for`/recovery behavior được giữ hoặc thay thế có chủ đích.
- [ ] Labels, annotations và alert identity được kiểm tra trên instance thực tế.
- [ ] Grouping, routing, contact points và receiver có parity theo failure domain.
- [ ] Silence và mute timings có matcher, expiry và owner phù hợp.
- [ ] Notification firing/resolved được test tới đúng channel/thread/incident.
- [ ] Có test cho datasource timeout, missing series, empty query và alert flapping.
- [ ] Đã chạy shadow song song mà không gửi duplicate paging production.
- [ ] Có điều kiện cutover, rollback và người chịu trách nhiệm.
- [ ] Sau cutover đã kiểm tra coverage, delivery, MTTA và incident closure.

### Bài tập vận dụng

Một rule Prometheus `CheckoutErrorRatioHigh` có `for: 5m`, firing khi error ratio vượt 5%. Khi metric trở lại bình thường, alert được resolved ngay. Rule mới được tạo dưới dạng Grafana-managed alert với pending period 5m, keep firing for 3m và No Data handling được đặt thành `Normal`. Trong quá trình chạy thử, datasource bị mất metric trong 4 phút; Grafana chuyển rule về Normal. Sau đó metric trở lại với error ratio 8%.

Hãy trả lời:

1. Vì sao hai rule không tương đương dù cùng threshold và pending period?
2. Rủi ro của việc đặt No Data thành Normal trong tình huống này là gì?
3. `keep firing for: 3m` làm thay đổi thời điểm resolved như thế nào?
4. Cần bổ sung những test nào trước khi cutover?

**Gợi ý đáp án:** Rule Grafana khác vì có recovery hold 3 phút trong khi Prometheus resolve ngay; No Data thành Normal có thể che việc metric/datasource mất trong khi dịch vụ chưa được xác nhận khỏe. Cần phân biệt empty query hợp lệ với mất metric và datasource error. Khi điều kiện hồi phục, Grafana có thể giữ trạng thái active trong recovery period trước khi resolved; phải kiểm tra behavior chính xác theo phiên bản và loại rule. Bổ sung test metric bình thường, empty vector, missing series, datasource timeout, firing đủ 5 phút, recovery trong 3 phút, firing lại trong recovery period, labels/route và resolved delivery tới cùng incident.

## Kết luận

Chuyển đổi công cụ cảnh báo phải bảo toàn ý nghĩa vận hành, không chỉ sao chép biểu thức và ngưỡng. Hãy tách rule evaluation, alert instance và notification delivery; lập bảng mapping trạng thái; kiểm tra riêng pending, firing/alerting, recovering, normal/resolved, No Data và Error. Xác định rule được đánh giá ở Prometheus, datasource hay Grafana; đối chiếu labels, grouping, routing, silence và notification resolved. Chạy song song với receiver shadow, kiểm thử các tình huống biên và chỉ cutover khi chênh lệch đã được giải thích, có thể đo và có đường rollback rõ ràng.
