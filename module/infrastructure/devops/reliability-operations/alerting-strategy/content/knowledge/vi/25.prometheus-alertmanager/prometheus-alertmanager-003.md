# Sử dụng thời gian chờ xác nhận phù hợp với chu kỳ đánh giá

Trong Prometheus, một điều kiện truy vấn đúng chưa đồng nghĩa cảnh báo phải được gửi ngay. Rule có thể giữ cảnh báo ở trạng thái `pending` trong một khoảng thời gian trước khi chuyển sang `firing`. Khoảng chờ này được cấu hình bằng `for` và giúp loại bỏ những dao động ngắn, nhưng cũng làm tăng thời gian phát hiện. Nếu chọn quá dài, cảnh báo đến sau khi người dùng đã chịu ảnh hưởng; nếu chọn quá ngắn, người trực bị đánh thức bởi những biến động thoáng qua.

Với `DEVOPS_ALERTING_STRATEGY`, thời gian chờ cần được thiết kế cùng chu kỳ scrape, chu kỳ đánh giá rule, cửa sổ truy vấn, SLO và thời gian đội trực cần để hành động. Bài học này giải thích cách `for` hoạt động, cách ước tính độ trễ phát cảnh báo, cách phân biệt nó với `group_wait` của Alertmanager và acknowledgement timeout của hệ thống trực, đồng thời hướng dẫn kiểm thử các lựa chọn thời gian.

## 1. Vòng đời của một Prometheus alert

Một alert rule thường đánh giá biểu thức PromQL theo chu kỳ. Khi biểu thức trả về một hoặc nhiều series thỏa điều kiện, Prometheus tạo một alert instance cho mỗi tập nhãn tương ứng. Trạng thái của từng instance thường đi qua ba giai đoạn:

| Trạng thái | Ý nghĩa | Điều xảy ra tiếp theo |
| --- | --- | --- |
| `inactive` | Biểu thức không trả về series thỏa điều kiện | Chờ điều kiện xuất hiện |
| `pending` | Biểu thức đang đúng, nhưng thời gian `for` chưa đủ | Tiếp tục đánh giá ở các chu kỳ sau; nếu điều kiện mất trước hạn, instance trở lại inactive |
| `firing` | Điều kiện đã duy trì đủ thời gian `for` | Alert được gửi tới Alertmanager theo cấu hình Prometheus |

Luồng cơ bản:

```mermaid
flowchart TD
    A[Rule được đánh giá] --> B{Biểu thức có trả về alert instance?}
    B -- Không --> C[Inactive]
    B -- Có --> D[Pending: bắt đầu tính for]
    D --> E{Điều kiện còn đúng ở lần đánh giá tiếp theo?}
    E -- Không --> C
    E -- Có, chưa đủ for --> D
    E -- Có, đã đủ for --> F[Firing]
    F --> G{Biểu thức còn đúng?}
    G -- Có --> F
    G -- Không --> H[Resolved hoặc giữ firing theo keep_firing_for]
```

`for` là một khoảng thời gian liên tục, không phải số lần đánh giá. Ví dụ `for: 5m` có nghĩa điều kiện phải tiếp tục đúng trong khoảng năm phút kể từ khi Prometheus lần đầu quan sát thấy alert instance ở trạng thái pending. Nếu điều kiện biến mất trước khi đủ thời gian, bộ đếm pending bị đặt lại. Nếu biểu thức tạo một tập nhãn khác, Prometheus coi đó là một alert instance khác; instance mới phải có thời gian pending riêng.

Nếu không khai báo `for`, alert có thể chuyển sang firing ngay trong lần đánh giá đầu tiên thấy điều kiện đúng. Điều đó phù hợp với tín hiệu cần phản ứng tức thì, nhưng nên được cân nhắc cùng khả năng nhiễu và độ tin cậy của metric.

## 2. Phân biệt các chu kỳ thời gian

Một cảnh báo có thể chịu độ trễ từ nhiều tầng. Không nên coi `for` là toàn bộ thời gian từ khi sự cố bắt đầu đến khi người trực nhận page.

| Thành phần | Cấu hình hoặc nguồn thời gian | Vai trò |
| --- | --- | --- |
| Scrape interval | `scrape_interval` | Khoảng thời gian Prometheus lấy mẫu metric từ target |
| Rule evaluation interval | `evaluation_interval` toàn cục hoặc `interval` của rule group | Tần suất Prometheus thực thi biểu thức cảnh báo |
| Query window | Ví dụ `[5m]` trong `rate()` hoặc `avg_over_time()` | Khoảng dữ liệu được dùng để tính tín hiệu; có thể làm chậm hoặc làm mượt lúc điều kiện vượt ngưỡng |
| Pending duration | `for` trong alert rule | Khoảng thời gian điều kiện phải duy trì trước khi alert firing |
| Keep-firing duration | `keep_firing_for` nếu phiên bản Prometheus hỗ trợ | Giữ alert ở trạng thái firing thêm một khoảng sau khi biểu thức không còn đúng |
| Initial notification wait | `group_wait` của Alertmanager | Chờ gom thêm alert vào group trước notification đầu tiên |
| Notification repeat | `repeat_interval` của Alertmanager | Nhắc lại notification khi group vẫn còn alert cần thông báo |
| Acknowledgement timeout | Chính sách của paging/on-call platform | Thời hạn người nhận phải xác nhận sau khi notification được gửi |

Các khoảng thời gian trên có mục đích khác nhau. `for` xác nhận điều kiện cảnh báo có duy trì đủ lâu hay không. `group_wait` gom các alert liên quan trước khi gửi thông báo. Acknowledgement timeout kiểm tra đã có người nhận trách nhiệm hay chưa. Không dùng một tham số để thay thế tham số khác.

### Scrape interval và evaluation interval

Giả sử Prometheus scrape metric mỗi 15 giây và đánh giá rule mỗi 30 giây. Dữ liệu mới chỉ có thể xuất hiện sau lần scrape tiếp theo; sau đó rule phải đợi lần đánh giá tiếp theo để quan sát dữ liệu. Vì vậy, một điều kiện bắt đầu ngay sau lần scrape có thể chưa được nhìn thấy trong tối đa gần một scrape interval cộng một evaluation interval, chưa tính độ trễ mạng hoặc ingest.

Nếu evaluation interval ngắn hơn scrape interval, rule có thể đánh giá lặp lại cùng một mẫu mới nhất. Điều đó không tạo thêm dữ liệu quan sát và không làm metric mới hơn. Nếu evaluation interval dài hơn nhiều so với scrape interval, dữ liệu vẫn được lấy mẫu thường xuyên nhưng rule có thể phát hiện điều kiện chậm hơn.

Thường nên chọn evaluation interval phù hợp với mục tiêu phát hiện và năng lực Prometheus. Không cần giảm mọi interval xuống vài giây nếu metric, query hoặc hệ thống scrape không thể cung cấp dữ liệu đáng tin cậy ở tần suất đó. Tần suất quá cao có thể làm tăng tải Prometheus và khiến rule group đánh giá không kịp.

### Query window không phải `for`

Biểu thức `rate(http_requests_total[5m])` sử dụng dữ liệu trong năm phút gần nhất. Nếu `rate()` chỉ vượt ngưỡng sau khi lỗi đã tích lũy trong cửa sổ đó, cảnh báo có thể xuất hiện muộn hơn so với một biểu thức dựa trên cửa sổ ngắn. Nếu sau đó đặt thêm `for: 5m`, hệ thống còn đợi điều kiện biểu thức đã tính tiếp tục đúng trong năm phút nữa.

Vì vậy, hãy xác định hai câu hỏi riêng:

1. **Query window:** cần bao nhiêu dữ liệu để tín hiệu đủ ổn định và có ý nghĩa?
2. **Pending duration:** sau khi tín hiệu đã vượt điều kiện, cần duy trì bao lâu để coi là bất thường đáng hành động?

Không cộng hai khoảng thời gian một cách máy móc trong mọi trường hợp, vì cửa sổ truy vấn là cửa sổ trượt và có thể đã chứa dữ liệu trước khi rule bắt đầu pending. Tuy nhiên, cần đo độ trễ thực tế của biểu thức khi thiết kế deadline phát hiện.

## 3. `for` được tính theo thời gian thực như thế nào?

Prometheus chỉ biết biểu thức đúng tại các thời điểm đánh giá. Khi lần đầu nhìn thấy một alert instance, nó đặt trạng thái pending và ghi nhận thời điểm bắt đầu. Các lần đánh giá tiếp theo xác nhận điều kiện vẫn còn đúng. Khi thời gian pending đã đạt `for`, alert chuyển sang firing ở lần đánh giá đủ điều kiện tiếp theo.

Giả sử rule group chạy mỗi 30 giây và có `for: 2m`:

| Thời điểm ví dụ | Kết quả đánh giá | Trạng thái |
| --- | --- | --- |
| 10:00:00 | Biểu thức lần đầu đúng | Bắt đầu pending |
| 10:00:30 | Biểu thức vẫn đúng | Pending 30 giây |
| 10:01:00 | Biểu thức vẫn đúng | Pending 1 phút |
| 10:01:30 | Biểu thức vẫn đúng | Pending 1 phút 30 giây |
| 10:02:00 | Biểu thức vẫn đúng, đủ 2 phút | Chuyển firing |

Trong ví dụ căn đúng mốc, alert firing sau hai phút kể từ lần đầu được quan sát. Nếu điều kiện thật bắt đầu lúc 10:00:01 nhưng Prometheus chỉ nhìn thấy ở lần đánh giá 10:00:30, thời gian từ lúc điều kiện bắt đầu đến firing sẽ dài hơn. Nếu lần đánh giá bị trễ hoặc bỏ lỡ do tải, firing có thể muộn hơn dự kiến.

Do đó, `for: 2m` không có nghĩa Prometheus sẽ phát alert chính xác hai phút sau khi sự cố bắt đầu. Nó có nghĩa alert instance phải được quan sát ở trạng thái đúng trong tối thiểu khoảng thời gian đó, và chỉ có thể chuyển trạng thái tại một lần đánh giá rule.

### Độ trễ phát hiện ước tính

Có thể lập ngân sách thời gian gần đúng:

\[
T_{page} \approx D_{data} + D_{eval-start} + F + D_{eval-end} + D_{notify}
\]

Trong đó:

- \(D_{data}\): độ trễ từ khi sự kiện xảy ra tới khi dữ liệu có thể được truy vấn, gồm scrape, truyền và ingest.
- \(D_{eval-start}\): thời gian chờ tới lần đánh giá đầu tiên nhìn thấy điều kiện, thường không quá gần một evaluation interval nếu rule group hoạt động bình thường.
- \(F\): thời gian `for`.
- \(D_{eval-end}\): thời gian từ khi đủ `for` tới lần đánh giá tiếp theo, thường gần một evaluation interval.
- \(D_{notify}\): độ trễ Alertmanager và receiver, có thể gồm `group_wait`, gửi webhook hoặc paging provider.

Đây là mô hình ngân sách, không phải giới hạn thời gian được bảo đảm. Query window, scrape timeout, độ trễ mạng, tải rule group và lỗi tích hợp có thể làm thời gian thực tế dài hơn. Hãy đo từ sự kiện thử nghiệm tới lúc notification đến thiết bị người trực để hiệu chỉnh.

## 4. Chọn `for` theo mức độ khẩn cấp và ngân sách phát hiện

`for` nên dài đủ để lọc dao động ngắn thường gặp, nhưng ngắn hơn thời gian còn lại trước khi tác động trở nên không chấp nhận được. Có thể bắt đầu bằng ba câu hỏi:

1. Tín hiệu bình thường thường dao động trong bao lâu trước khi tự phục hồi?
2. Nếu điều kiện kéo dài, sau bao lâu người dùng hoặc SLO bắt đầu bị ảnh hưởng đáng kể?
3. Sau khi cộng độ trễ scrape, evaluation, query và notification, đội trực còn đủ thời gian để hành động không?

### Ma trận lựa chọn ban đầu

| Loại tín hiệu | `for` khởi điểm tham khảo | Lý do và lưu ý |
| --- | --- | --- |
| Target quan trọng không scrape được | 0–1 chu kỳ đánh giá | Có thể cần phát hiện nhanh; kiểm tra thêm `up`, service discovery và alert mất telemetry |
| Tỷ lệ lỗi tăng đột ngột trên hành trình cốt lõi | 0–2 phút hoặc dựa trên multi-window SLO | Không nên chờ lâu nếu burn rate cao và người dùng đang thất bại |
| Độ trễ p95 vượt SLO trong thời gian ngắn | 1–3 phút | Lọc spike rất ngắn, nhưng phải tính cả cửa sổ histogram và deadline người dùng |
| CPU hoặc memory tăng dần | 5–10 phút | Thường cần duy trì để phân biệt burst ngắn với saturation kéo dài; điều chỉnh theo tốc độ cạn tài nguyên |
| Disk sắp đầy | 2–5 phút cho cảnh báo ngưỡng; cảnh báo dự báo riêng | Nếu tốc độ tăng nhanh, `for` dài có thể làm hết thời gian xử lý |
| Backlog hoặc message age tăng | 1–5 phút tùy deadline job | Dùng age và tốc độ drain; không chỉ dựa vào queue depth |
| Certificate sắp hết hạn | Thường 0–5 phút hoặc không cần `for` dài | Ngưỡng thời gian còn lại đã là tín hiệu dự báo; tạo ticket từ sớm theo ngày/tuần và page khi gần hạn |

Các khoảng trên chỉ là điểm bắt đầu minh họa. SLO, thời gian chịu đựng của người dùng, tốc độ tăng trưởng và lịch trực của từng dịch vụ phải quyết định giá trị cuối cùng. Một alert ảnh hưởng thanh toán không nên dùng `for: 10m` chỉ vì đội khác thường dùng thời gian đó cho CPU.

### Đừng đặt `for` dài hơn ngân sách xử lý

Giả sử SLO yêu cầu phát hiện lỗi thanh toán trong tối đa 3 phút. Scrape interval là 15 giây, evaluation interval là 30 giây, notification group wait là 20 giây và còn cần một khoảng nhỏ cho receiver. Nếu đặt `for: 3m`, riêng pending duration đã tiêu hết ngân sách phát hiện; page sẽ đến sau mục tiêu.

Trong tình huống đó, cần giảm `for`, tối ưu query hoặc scrape, giảm `group_wait` cho page khẩn cấp và kiểm tra đường truyền. Nếu tín hiệu rất nhiễu, có thể dùng điều kiện multi-window hoặc kết hợp tỷ lệ lỗi với volume floor thay vì tăng `for` đến mức làm mất giá trị cảnh báo.

## 5. Chọn `for` tương quan với evaluation interval

Vì Prometheus chỉ chuyển trạng thái tại lần đánh giá rule, độ phân giải thời gian của pending phụ thuộc vào evaluation interval. Nếu evaluation interval là 1 phút, một `for: 10s` không bảo đảm phát hiện sau 10 giây. Sau khi đủ 10 giây, rule phải chờ lần đánh giá kế tiếp; độ trễ làm tròn có thể gần một phút.

Một quy tắc thực hành là chọn `for` theo số chu kỳ đánh giá mà đội muốn điều kiện duy trì:

| Evaluation interval | `for` | Cách hiểu gần đúng |
| --- | --- | --- |
| 15 giây | 30 giây | Cần thấy điều kiện tồn tại qua khoảng hai chu kỳ |
| 30 giây | 2 phút | Khoảng bốn chu kỳ đánh giá |
| 1 phút | 5 phút | Khoảng năm chu kỳ đánh giá |
| 2 phút | 10 phút | Khoảng năm chu kỳ đánh giá |

Đây là cách chọn dễ giải thích và kiểm thử, không phải yêu cầu `for` luôn phải là bội số nguyên của interval. Nếu `for` ngắn hơn evaluation interval, nó vẫn có thể hoạt động nhưng thời điểm chuyển firing bị làm tròn tới lần đánh giá tiếp theo. Nếu `for` dài hơn nhiều interval, Prometheus có nhiều cơ hội xác nhận điều kiện duy trì; tuy nhiên, số lần đánh giá không làm thay đổi ý nghĩa thời gian thực của `for`.

Không nên giảm evaluation interval chỉ để làm cho một `for` ngắn có vẻ chính xác hơn. Trước tiên, kiểm tra scrape interval, độ trễ dữ liệu và tải rule group. Một hệ thống đánh giá rule mỗi 5 giây nhưng metric chỉ được scrape mỗi phút sẽ thường xuyên đánh giá cùng một mẫu cũ.

### Khi thay đổi interval

Nếu thay đổi `evaluation_interval` hoặc `interval` của một rule group, cần xem lại:

- Độ trễ phát hiện tối đa có thể chấp nhận.
- Giá trị `for` của các alert quan trọng.
- Chi phí truy vấn và thời gian chạy rule group.
- Số lần alert pending được quan sát trong một tình huống test.
- Các dashboard và SLO có đang giả định chu kỳ đánh giá cũ không.

Thay đổi interval không nhất thiết thay đổi độ dài `for` đã cấu hình, nhưng thay đổi độ phân giải mà Prometheus có thể quan sát thời điểm bắt đầu và kết thúc điều kiện. Ghi lại mốc thời gian trước và sau thay đổi để phát hiện độ trễ mới.

## 6. Cấu hình `for` trong Prometheus rule group

Ví dụ sau dùng evaluation interval 30 giây và đặt `for` cho cảnh báo tỷ lệ lỗi API:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - "rules/*.yml"
```

```yaml
groups:
  - name: api-availability
    interval: 30s
    rules:
      - alert: ApiHighErrorRatio
        expr: |
          (
            sum by (service, region) (
              rate(http_requests_total{environment="production",status=~"5.."}[5m])
            )
            /
            sum by (service, region) (
              rate(http_requests_total{environment="production"}[5m])
            )
          ) > 0.05
        for: 2m
        labels:
          severity: page
          team: commerce
        annotations:
          summary: "Tỷ lệ lỗi API vượt 5%"
          description: "Dịch vụ {{ $labels.service }} tại {{ $labels.region }} duy trì tỷ lệ lỗi cao trong ít nhất 2 phút."
          runbook_url: "https://runbooks.example.invalid/api/high-error-ratio"
```

Trong ví dụ, `interval: 30s` là chu kỳ đánh giá riêng của rule group. Biểu thức dùng cửa sổ `rate(...[5m])`; `for: 2m` yêu cầu tỷ lệ lỗi đã tính tiếp tục vượt 5% trong thời gian pending. URL `.example.invalid` là placeholder và phải được thay bằng runbook thực tế. Ngưỡng 5% cũng chỉ là giá trị minh họa, cần dựa trên SLO và traffic của dịch vụ.

### Lưu ý về labels trong alert rule

Mỗi alert instance được nhận diện bằng tập labels cuối cùng sau khi áp dụng labels từ rule và labels của series. Nếu label thay đổi giữa các lần đánh giá, Prometheus có thể tạo identity mới và thời gian pending của identity cũ không tiếp tục cho identity mới. Tránh đưa giá trị thay đổi theo từng lần đánh giá vào labels, ví dụ timestamp, request ID hoặc giá trị metric hiện tại.

Thông tin thay đổi như giá trị tỷ lệ lỗi, số request hoặc mô tả thời điểm nên được đặt trong annotations. Labels nên ổn định và phục vụ định tuyến, nhóm, inhibition như `service`, `team`, `environment`, `region` và `severity`.

## 7. Kết hợp `for` với điều kiện PromQL

`for` không thể sửa một biểu thức sai hoặc một SLI được định nghĩa không phù hợp. Trước khi tăng pending duration để giảm nhiễu, cần xác nhận biểu thức đang đo đúng hành vi.

### Dùng volume floor cho tỷ lệ lỗi

Ở dịch vụ ít traffic, chỉ một lỗi có thể làm tỷ lệ lỗi vượt ngưỡng. Có thể yêu cầu số request tối thiểu trong cùng cửa sổ:

```promql
(
  sum by (service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  /
  sum by (service) (
    rate(http_requests_total[5m])
  )
) > 0.05
and
sum by (service) (
  increase(http_requests_total[5m])
) > 100
```

Điều kiện này chỉ cảnh báo khi tỷ lệ lỗi vượt 5% và có hơn 100 request trong cửa sổ năm phút. Con số 100 cần được hiệu chỉnh theo traffic. Volume floor giúp tránh cảnh báo do mẫu quá nhỏ; nó không thay thế `for`, vì burst lỗi kéo dài vẫn cần được xác nhận theo thời gian.

### Dùng multi-window cho SLO burn rate

Với cảnh báo burn rate, biểu thức có thể kết hợp cửa sổ ngắn và dài để vừa phản ứng nhanh vừa xác nhận mức tiêu thụ error budget có ý nghĩa. Khi hai cửa sổ cùng vượt ngưỡng, `for` thường chỉ cần ngắn để tránh firing do một lần đánh giá chập chờn.

```yaml
- alert: ApiFastBurnRate
  expr: |
    (
      error_budget_burn_rate_5m > 14.4
    )
    and
    (
      error_budget_burn_rate_1h > 14.4
    )
  for: 1m
  labels:
    severity: page
```

Các metric burn rate trong ví dụ là recording rule giả định. Hãy kiểm tra vector matching và đảm bảo hai metric có cùng labels định danh service/region trước khi dùng `and`. Không nên tăng `for` quá dài với cảnh báo fast burn vì chính cửa sổ ngắn và dài đã thực hiện một phần việc xác nhận xu hướng.

### Dùng `for` cho điều kiện có hysteresis

Nếu một metric thường dao động quanh ngưỡng, có thể dùng ngưỡng bật và ngưỡng phục hồi khác nhau trong logic rule hoặc hệ thống giám sát. `for` giúp yêu cầu điều kiện bật tồn tại đủ lâu, nhưng không tự tạo hysteresis. Nếu cần ngăn alert bật/tắt liên tục quanh một điểm, hãy thiết kế ngưỡng, trạng thái hoặc quy tắc phục hồi phù hợp.

## 8. `keep_firing_for` dùng để làm gì?

`keep_firing_for` có mục đích ngược với `for` về thời điểm áp dụng:

- `for`: trì hoãn lúc alert bắt đầu firing cho đến khi điều kiện duy trì đủ lâu.
- `keep_firing_for`: giữ alert firing thêm một khoảng sau khi biểu thức không còn đúng, giúp tránh resolve quá nhanh khi tín hiệu chỉ vừa hồi phục trong chốc lát.

Ví dụ:

```yaml
- alert: WorkerUnavailable
  expr: up{job="background-worker"} == 0
  for: 1m
  keep_firing_for: 3m
  labels:
    severity: page
```

Ở đây, worker phải không scrape được đủ một phút mới firing. Sau khi biểu thức trở lại false, alert tiếp tục firing tối đa ba phút theo chính sách `keep_firing_for`, nếu phiên bản Prometheus triển khai hỗ trợ tùy chọn này. Điều đó giúp tránh notification resolved ngay sau một lần scrape thành công đơn lẻ.

Không dùng `keep_firing_for` để trì hoãn cảnh báo ban đầu hoặc để thay cho `for`. Nó kéo dài trạng thái firing sau khi điều kiện đã hồi phục, nên có thể làm người trực tiếp tục nhìn thấy cảnh báo trong một khoảng thời gian. Chọn giá trị vừa đủ để hấp thụ dao động hồi phục và đảm bảo thông báo resolved vẫn đến trong thời gian chấp nhận được.

## 9. Phân biệt `for` với `group_wait` và acknowledgement timeout

Đây là nhầm lẫn phổ biến khi thiết kế Prometheus và Alertmanager. Một page chỉ đến thiết bị sau nhiều giai đoạn:

```mermaid
flowchart LR
    A[Metric được scrape] --> B[Rule được đánh giá]
    B --> C[Alert pending theo for]
    C --> D[Alert firing]
    D --> E[Alertmanager group_wait]
    E --> F[Notification được gửi]
    F --> G[Paging platform]
    G --> H[Người trực acknowledge]
```

| Cấu hình | Bắt đầu tính từ đâu? | Kết thúc khi nào? | Dùng để làm gì? |
| --- | --- | --- | --- |
| Prometheus `for` | Lần đầu alert instance được quan sát ở pending | Đủ thời gian duy trì và được rule evaluation xác nhận | Loại bỏ dao động ngắn trước khi phát cảnh báo |
| Alertmanager `group_wait` | Alert đầu tiên của một group đến Alertmanager | Hết khoảng chờ gom nhóm | Gom thêm alert liên quan trước notification đầu tiên |
| Alertmanager `group_interval` | Notification gần nhất của group | Đến lượt gửi cập nhật khi group thay đổi | Giới hạn tần suất cập nhật group |
| Alertmanager `repeat_interval` | Notification đã gửi cho group | Đến hạn nhắc lại khi alert vẫn còn | Nhắc lại cảnh báo chưa được giải quyết |
| On-call acknowledgement timeout | Paging platform gửi page tới người nhận | Người nhận xác nhận hoặc timeout | Leo thang nếu chưa có người nhận trách nhiệm |

Ví dụ, nếu `for: 2m`, `group_wait: 30s` và acknowledgement timeout là 5 phút, người trực có thể nhận page sau hơn 2 phút kể từ khi Prometheus bắt đầu pending, rồi có thêm tối đa khoảng 5 phút để xác nhận theo chính sách trực. Acknowledgement timeout không làm alert firing nhanh hơn; nó chỉ quyết định lúc nào paging platform leo thang.

Không tăng `group_wait` để lọc tín hiệu nhiễu; hãy sửa biểu thức hoặc `for`. Không tăng `for` để gom các alert liên quan; hãy dùng grouping. Không tăng `repeat_interval` để bảo đảm có người nhận; hãy cấu hình acknowledgement và escalation trong hệ thống paging.

## 10. Ví dụ tính ngân sách phát hiện

Giả sử một API có yêu cầu page trong vòng 4 phút kể từ lúc tỷ lệ lỗi thực sự vượt ngưỡng. Cấu hình hiện tại:

| Thành phần | Giá trị |
| --- | ---: |
| Scrape interval | 15 giây |
| Evaluation interval | 30 giây |
| Query window | 5 phút |
| `for` | 2 phút |
| Alertmanager `group_wait` | 20 giây |
| Receiver delivery | 5 giây (mục tiêu đo thử) |

Ngay cả khi `for` chỉ là hai phút, query window năm phút có thể khiến biểu thức tỷ lệ lỗi cần thời gian để phản ánh thay đổi, tùy cách tính và traffic. Cộng scrape, evaluation, pending, group wait và delivery có thể vượt mục tiêu bốn phút. Cần kiểm thử biểu thức bằng dữ liệu phát sinh có kiểm soát và đo thời điểm nó lần đầu trả về series, thay vì chỉ cộng các tham số cấu hình.

Nếu query window được thiết kế phù hợp với SLO và đo thử cho thấy tín hiệu xuất hiện đủ sớm, có thể giữ cửa sổ năm phút nhưng giảm `for` xuống 30–60 giây. Nếu cần phản ứng nhanh hơn, có thể tạo một rule page dùng cửa sổ ngắn và một rule warning dùng cửa sổ dài hơn. Hai rule cần có severity, runbook và mục đích riêng để không tạo hai page cho cùng một hành động.

### Timeline ví dụ với rule group 30 giây

Giả sử metric đã có dữ liệu đủ sớm để biểu thức vượt ngưỡng ở lần đánh giá 14:00:30:

| Thời điểm | Sự kiện |
| --- | --- |
| 14:00:00 | Lỗi thật bắt đầu tăng |
| 14:00:15 | Prometheus scrape mẫu mới có lỗi |
| 14:00:30 | Rule thấy điều kiện đúng, alert bắt đầu pending |
| 14:01:00 | Điều kiện vẫn đúng |
| 14:01:30 | Điều kiện vẫn đúng |
| 14:02:00 | Đủ `for: 90s`, alert chuyển firing |
| 14:02:20 | Hết `group_wait: 20s`, Alertmanager gửi notification |
| 14:02:25 | Paging provider nhận notification (ví dụ) |

Timeline này minh họa một đường đi lý tưởng với các mốc cụ thể. Thời gian thực tế phụ thuộc lần scrape, lần đánh giá, độ trễ truy vấn, tải Prometheus và receiver. Cần đo p50/p95 của thời gian từ tín hiệu tới page để biết cấu hình có đáp ứng mục tiêu hay không.

## 11. Khi nào không nên dùng `for` dài?

Một số tín hiệu không nên chờ nhiều chu kỳ:

- Dịch vụ trọng yếu không khả dụng trên diện rộng.
- Tỷ lệ giao dịch thất bại tăng nhanh và burn rate cho thấy error budget sẽ cạn sớm.
- Tín hiệu bảo mật hoặc dữ liệu có nguy cơ bị hỏng không thể đảo ngược.
- Hàng đợi có message age vượt deadline nghiệp vụ và backlog tiếp tục tăng.
- Dependency quan trọng mất kết nối khiến nhiều hành trình người dùng thất bại.

Trong các trường hợp này, có thể phát page ngay hoặc dùng `for` rất ngắn, kết hợp với điều kiện volume, multi-window hoặc synthetic check. Mục tiêu là lọc nhiễu bằng chất lượng tín hiệu chứ không trì hoãn vô hạn.

Ngược lại, một số tín hiệu mang tính xu hướng như dung lượng đĩa, tăng trưởng backlog chậm hoặc mức tiêu thụ tài nguyên có thể dùng `for` dài hơn để phân biệt burst ngắn. Tuy nhiên, nên có cảnh báo dự báo hoặc cảnh báo tốc độ tăng riêng để người trực còn thời gian hành động trước khi đạt giới hạn.

## 12. Kiểm tra dữ liệu thiếu và evaluation bị trễ

Một alert không chuyển sang firing có thể do điều kiện không còn đúng, nhưng cũng có thể do biểu thức không còn trả về series hoặc rule không được đánh giá thành công. Cần phân biệt:

- **Điều kiện đã phục hồi:** metric có dữ liệu mới và giá trị nằm dưới ngưỡng.
- **Target không scrape được:** series `up` cho target hiện có chuyển thành 0; alert `up == 0` có thể phát hiện.
- **Target biến mất khỏi service discovery:** series có thể không còn, nên `up == 0` không nhất thiết bắt được; cân nhắc `absent()` hoặc kiểm tra inventory target.
- **Exporter hoặc scrape pipeline mất dữ liệu:** nhiều series biến mất; cần alert cho telemetry và Prometheus scrape health.
- **Rule evaluation lỗi hoặc chậm:** biểu thức không được đánh giá đúng lịch; cần theo dõi trạng thái rule group và lỗi đánh giá.

Không để một khoảng trống metric bị hiểu nhầm là hệ thống khỏe. Với tín hiệu quan trọng, hãy có alert riêng cho dữ liệu mất hoặc target không còn được giám sát. Khi evaluation interval ngắn nhưng rule group mất nhiều thời gian chạy, chu kỳ thực tế có thể trễ; theo dõi các metric vận hành Prometheus như thời gian chạy rule group, số lần bỏ lỡ iteration và lỗi evaluation theo phiên bản đang dùng.

Nếu biểu thức dùng `absent()` hoặc `absent_over_time()`, hãy kiểm tra semantics của vector và nhãn kết quả. Những hàm này hữu ích cho phát hiện thiếu series nhưng không tự biết một target có đáng lẽ tồn tại hay không nếu inventory mong đợi không được cung cấp.

## 13. Kiểm thử `for` theo chu kỳ đánh giá

Kiểm thử phải bao gồm thời điểm điều kiện bắt đầu, thời gian duy trì, lúc điều kiện mất và độ trễ notification. Có thể dùng dữ liệu test hoặc Prometheus rule unit tests với chuỗi sample có thời gian xác định.

| Kịch bản | Dữ liệu hoặc hành động thử | Kết quả mong đợi |
| --- | --- | --- |
| Spike ngắn hơn `for` | Điều kiện đúng một chu kỳ rồi trở lại false | Alert không firing; pending được reset |
| Điều kiện duy trì đủ `for` | Điều kiện đúng liên tục qua các lần đánh giá | Alert firing ở lần đánh giá đầu tiên sau khi đủ thời gian |
| Điều kiện mất sát hạn | Điều kiện đúng gần hết `for`, rồi false trước lần đánh giá kế tiếp | Không firing nếu lần đánh giá không xác nhận đủ thời gian |
| `for` ngắn hơn evaluation interval | Đặt `for: 10s`, evaluation interval 1m | Alert chỉ chuyển trạng thái tại lần evaluation tiếp theo; đo độ trễ làm tròn |
| Thay đổi labels | Một nhãn định danh thay đổi giữa các lần đánh giá | Alert identity mới bắt đầu pending riêng; không kế thừa thời gian cũ |
| Query window dài | Biểu thức dùng `rate(...[5m])` hoặc `avg_over_time(...[5m])` | Đo thời gian điều kiện thực sự xuất hiện; không nhầm window với `for` |
| Dữ liệu bị thiếu | Ngừng scrape hoặc làm series biến mất | Alert telemetry/target absence phát theo chính sách; không coi thiếu dữ liệu là phục hồi |
| Rule group quá tải | Dùng rule test có truy vấn nặng trong môi trường thử | Phát hiện evaluation duration tăng hoặc iteration bị trễ |
| `keep_firing_for` | Cho biểu thức false trong thời gian ngắn rồi true lại | Alert giữ firing theo thời gian cấu hình nếu tính năng được hỗ trợ |
| Notification delay | Dùng group wait và receiver test | Đo riêng firing-to-notification và notification-to-acknowledgement |

Với Prometheus, `promtool test rules` có thể kiểm tra trạng thái alert theo các mốc sample đã định nghĩa. Cần đảm bảo timestamp test tương ứng với evaluation interval và `for` mong muốn. Unit test rule không thay thế kiểm thử đường truyền thật tới Alertmanager và paging provider.

### Đo độ trễ end-to-end

Trong staging, tạo một tín hiệu có timestamp bắt đầu đã biết và quan sát các mốc:

1. Thời điểm metric được scrape.
2. Thời điểm alert chuyển pending.
3. Thời điểm alert chuyển firing.
4. Thời điểm Alertmanager gửi notification.
5. Thời điểm receiver nhận notification.
6. Thời điểm người trực hoặc người thử nghiệm acknowledge.

Tách các khoảng thời gian này để biết độ trễ đến từ scrape, evaluation, `for`, group wait hay paging. Nếu chỉ đo thời điểm người trực nhận page, rất khó biết nên điều chỉnh tham số nào.

## 14. Quy trình chọn và rà soát thời gian chờ

Khi tạo alert rule mới hoặc thay đổi chu kỳ đánh giá, thực hiện theo trình tự:

1. **Xác định mục tiêu phát hiện:** sự cố nào cần cảnh báo, ảnh hưởng người dùng ra sao và thời gian tối đa để đội trực bắt đầu hành động.
2. **Xác nhận SLI và biểu thức:** metric có đủ mẫu, đúng đơn vị, đúng nhãn và có xử lý trường hợp thiếu dữ liệu không.
3. **Chọn scrape/evaluation interval:** phù hợp với độ phân giải metric, độ trễ cần đạt và năng lực Prometheus.
4. **Chọn query window:** đủ dữ liệu để biểu thức ổn định, nhưng không che mất biến động cần phát hiện nhanh.
5. **Chọn `for`:** dựa trên dao động bình thường và phần ngân sách phát hiện còn lại sau độ trễ dữ liệu/evaluation.
6. **Chọn `keep_firing_for` nếu cần:** giảm flapping khi phục hồi ngắn, không dùng để trì hoãn firing.
7. **Chọn Alertmanager timing:** `group_wait`, `group_interval`, `repeat_interval` theo mức khẩn cấp và cách nhóm alert.
8. **Chọn acknowledgement/escalation:** xác định thời hạn người trực phải nhận và đường leo thang nếu không có xác nhận.
9. **Kiểm thử và đo:** dùng sample test, staging và diễn tập end-to-end; đo p50/p95 thời gian từ sự kiện tới page.
10. **Rà soát sau sự cố:** so sánh thời điểm bắt đầu ảnh hưởng với thời điểm firing; điều chỉnh nếu cảnh báo đến quá muộn hoặc tạo nhiều page nhiễu.

Mỗi alert rule nên có owner, lý do chọn `for`, SLO liên quan, evaluation interval, query window và đường dẫn runbook. Khi dịch vụ thay đổi lưu lượng hoặc SLO, rà soát lại thời gian chờ thay vì sao chép nguyên giá trị từ một dịch vụ khác.

## 15. Ví dụ xuyên suốt: chọn `for` cho cảnh báo thanh toán

Một dịch vụ thanh toán có SLO 99,9% thành công trong cửa sổ 30 ngày. Đội trực muốn phát page khi tỷ lệ lỗi giao dịch tăng nhanh và kéo dài, nhưng không muốn page vì một spike đơn lẻ trong lúc upstream retry.

Thiết kế ban đầu:

| Thành phần | Giá trị minh họa | Lý do |
| --- | --- | --- |
| Scrape interval | 15 giây | Đủ độ phân giải cho metric giao dịch |
| Evaluation interval | 30 giây | Rule được đánh giá hai lần mỗi phút |
| Query window nhanh | 5 phút | Phản ánh lỗi gần đây với đủ mẫu cho traffic hiện tại |
| Query window dài | 1 giờ | Xác nhận xu hướng tiêu thụ error budget |
| `for` | 1 phút | Cho phép vài lần đánh giá xác nhận, nhưng không trì hoãn page quá lâu |
| `group_wait` | 10 giây | Gom alert liên quan trong thời gian ngắn |
| Ack timeout | 3 phút | Leo thang nếu chưa có người xác nhận theo chính sách trực |

Rule page chỉ firing khi burn rate ở cả cửa sổ nhanh và dài vượt ngưỡng, đồng thời có đủ request. Với `for: 1m`, điều kiện phải duy trì thêm ít nhất khoảng một phút sau lần đầu được đánh giá là đúng. Nếu lỗi chỉ xuất hiện trong 20 giây rồi phục hồi, alert không firing. Nếu burn rate tiếp tục cao, alert firing ở lần đánh giá đủ thời gian tiếp theo, sau đó Alertmanager gửi notification sau group wait.

Trong diễn tập, đội nhận thấy biểu thức cửa sổ năm phút cần khoảng hai phút mới phản ánh đầy đủ spike do traffic thấp. Tổng thời gian tới page có nguy cơ vượt mục tiêu phát hiện. Đội điều chỉnh cách tính SLI và volume floor, đồng thời tạo một synthetic transaction để phát hiện hành trình thanh toán hỏng ngay cả khi traffic thấp. Sau thay đổi, nhóm đo lại thời gian từ giao dịch thử thất bại tới page và xác nhận nó nằm trong ngân sách.

Ví dụ này cho thấy tăng hoặc giảm `for` không phải giải pháp duy nhất. Nếu dữ liệu đầu vào xuất hiện muộn, query window quá dài hoặc receiver chậm, chỉ thay `for` có thể không giải quyết được mục tiêu end-to-end.

## 16. Checklist trước khi đưa thời gian chờ vào production

- [ ] Đã xác định thời điểm alert instance bắt đầu pending và hiểu `for` là thời gian liên tục, không phải số lần đánh giá.
- [ ] Đã ghi rõ `scrape_interval`, `evaluation_interval` hoặc `interval` của rule group.
- [ ] Đã phân biệt query window với pending duration.
- [ ] Đã tính ngân sách phát hiện gồm độ trễ dữ liệu, evaluation, `for` và notification.
- [ ] `for` ngắn hơn thời gian còn lại trước khi ảnh hưởng vượt ngưỡng chấp nhận.
- [ ] Alert khẩn cấp không bị trì hoãn quá mức; tín hiệu nhiễu được xử lý bằng SLI, volume floor hoặc multi-window phù hợp.
- [ ] Labels của alert ổn định để pending không bị reset do identity thay đổi ngoài ý muốn.
- [ ] Đã xem xét `keep_firing_for` riêng biệt nếu cần giảm flapping khi phục hồi.
- [ ] `group_wait`, `group_interval`, `repeat_interval` và acknowledgement timeout được cấu hình theo đúng mục đích.
- [ ] Có alert riêng cho mất telemetry hoặc target biến mất nếu dữ liệu thiếu có thể che giấu sự cố.
- [ ] Đã kiểm thử spike ngắn, điều kiện kéo dài, mất dữ liệu, evaluation trễ và notification chậm.
- [ ] Đã đo p50/p95 thời gian từ sự kiện tới page và acknowledgement trong staging hoặc diễn tập.
- [ ] Có owner và runbook giải thích lý do chọn thời gian chờ, SLO liên quan và cách rà soát.

Thời gian chờ xác nhận chỉ có giá trị khi phù hợp với cách Prometheus thu thập dữ liệu, đánh giá rule và cam kết phát hiện của dịch vụ. `for` lọc những điều kiện ngắn trước khi firing; query window quyết định cách tổng hợp tín hiệu; `group_wait` gom notification; acknowledgement timeout xác nhận đã có người tiếp nhận. Khi thiết kế từng khoảng thời gian theo đúng vai trò và đo toàn bộ đường truyền, cảnh báo vừa giảm nhiễu vừa đến đủ sớm để bảo vệ người dùng và SLO.
