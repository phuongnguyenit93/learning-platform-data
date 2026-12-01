# Giảm dao động cảnh báo bằng ngưỡng kích hoạt và ngưỡng phục hồi khác nhau

Một cảnh báo vận hành có thể liên tục chuyển giữa hai trạng thái `firing` và `resolved` khi metric dao động quanh một ngưỡng duy nhất. Hiện tượng này thường được gọi là *alert flapping* hoặc *chattering*. Người trực nhận nhiều thông báo lặp lại, khó phân biệt sự cố mới với sự cố cũ và có thể mất niềm tin vào hệ thống cảnh báo.

Một cách giảm hiện tượng này là dùng **ngưỡng kích hoạt** và **ngưỡng phục hồi** khác nhau. Khi metric xấu đi, cảnh báo chỉ kích hoạt sau khi đạt ngưỡng kích hoạt. Khi metric cải thiện, cảnh báo chỉ phục hồi sau khi metric đi sâu vào vùng an toàn, qua một ngưỡng phục hồi riêng và duy trì đủ lâu. Khoảng giữa hai ngưỡng tạo thành vùng trễ (hysteresis band), giúp hệ thống giữ trạng thái ổn định khi tín hiệu dao động nhẹ.

Trong `DEVOPS_ALERTING_STRATEGY`, kỹ thuật này cần gắn với SLI, SLO và mức độ ảnh hưởng tới người dùng. Mục tiêu là phát cảnh báo đúng lúc, giữ cảnh báo trong suốt thời gian vấn đề còn đáng quan tâm và chỉ kết thúc khi dịch vụ đã phục hồi đủ chắc chắn.

## 1. Vì sao một ngưỡng duy nhất dễ gây dao động

Metric thực tế hiếm khi đứng yên. Độ trễ có thể tăng giảm theo lưu lượng; độ dài hàng đợi thay đổi theo nhịp producer và worker; tỷ lệ lỗi có thể dao động khi số yêu cầu trong cửa sổ nhỏ. Nếu cùng một ngưỡng được dùng cho cả kích hoạt lẫn phục hồi, một thay đổi rất nhỏ quanh ngưỡng cũng có thể làm trạng thái cảnh báo liên tục bật rồi tắt.

Ví dụ, một cảnh báo được kích hoạt khi độ trễ p95 lớn hơn 800 ms và tự phục hồi ngay khi p95 giảm xuống dưới 800 ms. Nếu số đo thay đổi như sau:

| Thời điểm | p95 | Trạng thái với một ngưỡng 800 ms |
| --- | ---: | --- |
| 10:00 | 790 ms | Bình thường |
| 10:01 | 805 ms | Firing |
| 10:02 | 798 ms | Resolved |
| 10:03 | 812 ms | Firing |
| 10:04 | 799 ms | Resolved |
| 10:05 | 808 ms | Firing |

Người trực có thể nhận ba page trong vài phút dù dịch vụ chỉ đang ở sát ranh giới và chưa có bằng chứng phục hồi ổn định. Nếu hệ thống gửi cả thông báo firing và resolved, kênh chat hoặc pager càng trở nên ồn ào.

Chattering có thể xuất phát từ nhiều nguyên nhân:

- Metric dao động tự nhiên quanh ngưỡng, nhất là khi lưu lượng thấp hoặc cửa sổ tính quá ngắn.
- Một đợt tải tăng giảm theo chu kỳ khiến giá trị liên tục cắt qua ngưỡng.
- Số mẫu nhỏ làm tỷ lệ lỗi hoặc phân vị độ trễ biến động mạnh.
- Dữ liệu đến không đều, scrape bị trễ hoặc pipeline telemetry có khoảng trống.
- Ngưỡng được đặt quá sát mức bình thường hoặc không tính đến độ trễ phục hồi thực tế.

Trước khi thay ngưỡng, cần xác nhận metric có chất lượng đủ tốt. Hysteresis giúp ổn định quyết định trạng thái; nó không sửa được dữ liệu sai, thiếu hoặc không đại diện.

## 2. Hysteresis là gì

Hysteresis là cơ chế mà trạng thái hiện tại phụ thuộc vào cả giá trị tín hiệu lẫn trạng thái trước đó. Với một metric mà giá trị cao biểu thị tình trạng xấu, ta thường đặt:

- **Ngưỡng kích hoạt** `T_on`: khi metric tăng tới hoặc vượt ngưỡng này, hệ thống bắt đầu xem xét kích hoạt cảnh báo.
- **Ngưỡng phục hồi** `T_off`: khi metric giảm tới hoặc thấp hơn ngưỡng này, hệ thống bắt đầu xem xét kết thúc cảnh báo.
- **Vùng hysteresis:** khoảng từ `T_off` tới `T_on`. Khi metric nằm trong vùng này, hệ thống giữ nguyên trạng thái trước đó.

Với tình trạng xấu khi metric tăng:

\[
T_{off} < T_{on}
\]

Ví dụ p95 latency có `T_on = 800 ms` và `T_off = 600 ms`. Khi dịch vụ bình thường, p95 tăng tới 810 ms thì cảnh báo có thể kích hoạt. Sau đó p95 giảm xuống 700 ms, cảnh báo vẫn tiếp tục firing vì metric chưa xuống dưới 600 ms. Chỉ khi p95 thấp hơn hoặc bằng 600 ms đủ lâu, hệ thống mới chuyển sang resolved.

Sơ đồ trạng thái rút gọn cho metric càng cao càng xấu:

```mermaid
flowchart LR
    N["NORMAL"] -->|"metric >= T_on đủ lâu"| F["FIRING"]
    F -->|"metric <= T_off"| R["RECOVERY_PENDING"]
    R -->|"metric > T_off: đặt lại bộ đếm"| F
    R -->|"metric <= T_off đủ lâu"| N
    F -->|"metric nằm trong vùng hysteresis"| F
    N -->|"metric dưới T_on"| N
```

Khi metric nằm giữa `T_off` và `T_on`, cảnh báo giữ trạng thái trước đó. Đường metric tăng qua `T_on` để kích hoạt; sau đó phải giảm qua `T_off` và duy trì đủ lâu mới trở về `NORMAL`.

Với metric mà giá trị thấp biểu thị tình trạng xấu, chiều của hai ngưỡng đảo lại. Ví dụ dung lượng đĩa còn trống: kích hoạt khi phần trăm trống giảm xuống dưới 10%, chỉ phục hồi khi tăng lên trên 15%. Khi giá trị nằm trong khoảng 10–15%, giữ trạng thái hiện tại.

## 3. Xây dựng máy trạng thái cho cảnh báo

Để triển khai đúng, hãy mô tả cảnh báo như một máy trạng thái thay vì chỉ có một biểu thức so sánh. Với metric càng cao càng xấu, có thể dùng bốn trạng thái:

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
| --- | --- | --- |
| `NORMAL` | Chưa có vấn đề cần cảnh báo | Metric đạt hoặc vượt `T_on` thì chuyển sang `PENDING` |
| `PENDING` | Điều kiện kích hoạt đang được kiểm tra | Metric duy trì trên `T_on` đủ thời gian thì sang `FIRING`; nếu giảm dưới `T_on` trước hạn thì trở về `NORMAL` |
| `FIRING` | Cảnh báo đang có hiệu lực | Metric giảm xuống bằng hoặc thấp hơn `T_off` thì sang `RECOVERY_PENDING`; nếu vẫn cao hơn thì tiếp tục `FIRING` |
| `RECOVERY_PENDING` | Điều kiện phục hồi đang được kiểm tra | Metric duy trì dưới `T_off` đủ lâu thì sang `NORMAL`; nếu tăng trở lại trên `T_off` thì về `FIRING` |

Trong vùng giữa hai ngưỡng, máy trạng thái giữ nguyên trạng thái đang có. Nhờ đó, metric giảm nhẹ sau khi cảnh báo đã kích hoạt không làm cảnh báo tự kết thúc. Tương tự, metric tăng nhẹ khi hệ thống đang bình thường nhưng chưa vượt ngưỡng kích hoạt sẽ không tạo cảnh báo.

Pseudocode minh họa:

```text
state = NORMAL
activation_timer = 0
recovery_timer = 0

for each evaluation_interval:
    value = current_metric()

    if value is missing or stale:
        activation_timer = NONE
        recovery_timer = NONE
        emit_telemetry_quality_alert()
        continue  # giữ trạng thái cảnh báo; không firing/resolved từ dữ liệu thiếu

    if state == NORMAL:
        if value >= T_on:
            state = PENDING
            activation_timer = now()

    elif state == PENDING:
        if value < T_on:
            state = NORMAL
            activation_timer = NONE
        elif activation_timer is NONE:
            activation_timer = now()
        elif now() - activation_timer >= activation_duration:
            state = FIRING
            send_firing_notification()

    elif state == FIRING:
        if value <= T_off:
            state = RECOVERY_PENDING
            recovery_timer = now()

    elif state == RECOVERY_PENDING:
        if value > T_off:
            state = FIRING
            recovery_timer = NONE
        elif recovery_timer is NONE:
            recovery_timer = now()
        elif now() - recovery_timer >= recovery_duration:
            state = NORMAL
            send_resolved_notification()
```

Đây là pseudocode mô tả nguyên tắc. Triển khai thực tế cần xử lý trường hợp metric không có dữ liệu, timestamp không tăng, evaluator khởi động lại và trạng thái được lưu ở đâu. Không nên coi `missing` là giá trị thấp để tự động phục hồi; khi dữ liệu mất, cần một trạng thái dữ liệu riêng hoặc một cảnh báo giám sát telemetry.

Với metric càng thấp càng xấu, điều kiện kích hoạt và phục hồi đổi chiều. Ví dụ: từ `NORMAL` sang `PENDING` khi `value <= T_on`; từ `FIRING` sang `RECOVERY_PENDING` khi `value >= T_off`, trong đó `T_off > T_on`.

## 4. Chọn khoảng cách giữa hai ngưỡng

Khoảng cách giữa `T_on` và `T_off` cần đủ lớn để bỏ qua dao động bình thường, nhưng không quá lớn khiến cảnh báo tiếp tục firing lâu sau khi dịch vụ đã phục hồi đáng kể.

Hãy xem xét các yếu tố sau:

- **Biên độ nhiễu bình thường:** quan sát phân bố metric trong các giai đoạn khỏe mạnh, bao gồm giờ cao điểm và thấp điểm.
- **Mức ảnh hưởng tới người dùng:** xác định từ mức nào trải nghiệm bắt đầu không chấp nhận được và mức nào có thể xem là đã hồi phục.
- **SLO và ngân sách lỗi:** ngưỡng kích hoạt phải phát hiện đủ sớm để còn thời gian xử lý; ngưỡng phục hồi phải tránh đóng cảnh báo khi SLO vẫn đang bị đe dọa.
- **Độ trễ của hệ thống:** tính tới scrape interval, evaluation interval, cửa sổ truy vấn và thời gian gửi thông báo.
- **Tốc độ phục hồi:** một số metric giảm chậm tự nhiên sau khi sự cố kết thúc; cần hiểu độ trễ bình thường trước khi đặt ngưỡng phục hồi.
- **Chi phí của cảnh báo lặp:** page liên tục có thể gây mệt mỏi, nhưng giữ firing quá lâu cũng làm người trực khó nhận ra sự cố mới.

Không nên chọn khoảng cách chỉ bằng một tỷ lệ tùy ý, chẳng hạn luôn đặt ngưỡng phục hồi thấp hơn 10%. Hãy dùng dữ liệu lịch sử để xác định vùng dao động bình thường và diễn tập các tình huống gần ranh giới. Có thể bắt đầu với một khoảng bảo thủ, đo số lần chattering và thời gian cảnh báo còn firing sau phục hồi, rồi hiệu chỉnh.

Với hệ thống có tải thay đổi theo mùa hoặc thời gian trong ngày, ngưỡng có thể được tính từ baseline theo từng khung thời gian. Tuy nhiên, cần giới hạn biên độ thay đổi, tránh baseline học theo một sự cố đang diễn ra và vẫn giữ một ngưỡng tuyệt đối bảo vệ SLO. Hysteresis không thay thế việc xác định baseline tốt.

## 5. Kết hợp hysteresis với thời gian duy trì

Hai ngưỡng giải quyết dao động theo giá trị; thời gian duy trì giải quyết dao động theo thời gian. Nên thiết kế cả hai:

- **Activation duration:** điều kiện vượt `T_on` phải tồn tại bao lâu trước khi phát cảnh báo.
- **Recovery duration:** điều kiện xuống dưới `T_off` phải tồn tại bao lâu trước khi gửi resolved.

Ví dụ với checkout:

| Tham số | Giá trị minh họa | Mục đích |
| --- | ---: | --- |
| Ngưỡng kích hoạt p95 | Trên 800 ms | Nhận biết suy giảm rõ rệt |
| Thời gian kích hoạt | 5 phút liên tục | Bỏ qua spike ngắn |
| Ngưỡng phục hồi p95 | Dưới hoặc bằng 600 ms | Xác nhận đã trở về vùng tốt hơn |
| Thời gian phục hồi | 10 phút liên tục | Tránh resolved do một khoảng giảm ngắn |
| Cửa sổ đo p95 | 5 phút | Làm mượt metric và giảm nhiễu mẫu |

Nếu p95 vượt 800 ms trong 5 phút, cảnh báo chuyển sang firing. Khi p95 giảm còn 700 ms, cảnh báo vẫn firing. Nếu p95 giảm xuống 580 ms trong 4 phút rồi tăng lên 650 ms, bộ đếm phục hồi được đặt lại. Chỉ khi p95 duy trì ở mức không quá 600 ms trong đủ 10 phút, cảnh báo mới resolved.

Thời gian phục hồi có thể dài hơn thời gian kích hoạt vì cần chắc chắn dịch vụ ổn định trước khi kết thúc sự cố. Tuy nhiên, nếu recovery duration quá dài, cảnh báo có thể tiếp tục mở dù tác động đã chấm dứt. Hãy đo thời gian phục hồi thực tế và phân biệt thời gian metric hồi phục với thời gian người dùng hết bị ảnh hưởng.

## 6. Áp dụng cho metric càng thấp càng xấu

Với metric như dung lượng đĩa còn trống, số worker sẵn sàng hoặc tỷ lệ replica healthy, giá trị giảm mới là tín hiệu xấu. Khi đó, ngưỡng kích hoạt phải thấp hơn ngưỡng phục hồi.

Ví dụ theo dõi phần trăm dung lượng đĩa còn trống:

| Điều kiện | Hành động |
| --- | --- |
| Dung lượng trống lớn hơn 15% | Bình thường nếu không có cảnh báo đang mở |
| Giảm xuống 10% hoặc thấp hơn trong 5 phút | Kích hoạt cảnh báo dung lượng thấp |
| Đang firing và dung lượng trống tăng lên 12% | Giữ cảnh báo mở |
| Tăng lên ít nhất 15% trong 10 phút | Đủ điều kiện phục hồi |
| Dữ liệu dung lượng biến mất | Đánh dấu telemetry không xác định và kiểm tra pipeline |

Vùng 10–15% giúp tránh bật/tắt cảnh báo khi dung lượng dao động quanh 10%. Ngưỡng cụ thể cần xét tốc độ tăng dữ liệu, tốc độ mở rộng volume, thời gian cần để dọn dẹp hoặc tăng dung lượng và mức độ quan trọng của workload. Nếu đĩa có thể đầy trong vài phút, cần thêm cảnh báo dự báo theo tốc độ tăng trưởng thay vì chỉ đợi chạm ngưỡng thấp.

Một ví dụ khác là tỷ lệ replica healthy: kích hoạt khi thấp hơn 80%, chỉ phục hồi khi đạt ít nhất 95% liên tục trong một khoảng thời gian. Khoảng giữa giữ trạng thái firing trong lúc hệ thống đang tái tạo replica.

## 7. Ví dụ cấu hình và giới hạn của Prometheus

Prometheus alerting rule hỗ trợ điều kiện biểu thức, thời gian `for` trước khi alert chuyển sang firing và `keep_firing_for` để giữ alert firing thêm một khoảng sau khi biểu thức không còn đúng. Ví dụ:

```yaml
groups:
  - name: checkout-latency
    rules:
      - alert: CheckoutHighLatency
        expr: |
          histogram_quantile(
            0.95,
            sum by (le) (
              rate(http_request_duration_seconds_bucket{
                service="checkout"
              }[5m])
            )
          ) > 0.8
        for: 5m
        keep_firing_for: 10m
        labels:
          service: checkout
          severity: page
        annotations:
          summary: "Độ trễ checkout p95 cao"
          description: "p95 vượt 800 ms trong ít nhất 5 phút."
```

Trong ví dụ, `0.8` tương ứng 800 ms vì histogram được tính theo giây. `for: 5m` yêu cầu biểu thức đúng liên tục trước khi firing. `keep_firing_for: 10m` giữ alert firing thêm tối đa 10 phút sau khi biểu thức trở thành false, giúp tránh resolved ngay khi điều kiện vừa tạm thời biến mất. Cơ chế này không phân biệt metric đã phục hồi với metric bị mất; nếu series biến mất, alert cũng có thể được giữ trong khoảng này rồi resolved. Vì vậy, cần có cảnh báo riêng cho dữ liệu thiếu và không dùng `keep_firing_for` làm bảo đảm rằng alert luôn mở khi telemetry bị gián đoạn.

Điểm cần phân biệt: `keep_firing_for` là cơ chế giữ trạng thái theo **thời gian**, không phải ngưỡng phục hồi riêng. Cấu hình alerting rule Prometheus thông thường không có trường `recover_when` để khai báo một giá trị p95 thấp hơn như 600 ms. Nếu yêu cầu hysteresis theo hai ngưỡng thực sự, cần một thành phần đánh giá có trạng thái (stateful evaluator/controller) lưu trạng thái trước đó, hoặc một cơ chế tương đương đã được kiểm chứng. Alertmanager xử lý grouping, routing, inhibition và notification; nó không tự tính ngưỡng metric phục hồi.

Một policy mang tính mô tả có thể được ghi như sau để đội triển khai thống nhất yêu cầu:

```yaml
alert_policy:
  name: CheckoutHighLatency
  metric: checkout_p95_latency_seconds
  activation:
    condition: greater_than
    threshold: 0.8
    for: 5m
  recovery:
    condition: less_than_or_equal
    threshold: 0.6
    for: 10m
  on_missing_data: unknown
```

Đây là YAML mô tả chính sách, không phải cấu hình native của Prometheus hay Alertmanager. Thành phần thực thi phải bảo đảm lưu trạng thái, khởi động lại không làm mất trạng thái cảnh báo đang mở, xử lý dữ liệu thiếu đúng cách và phát thông báo chuyển trạng thái đúng một lần. Nếu chọn `keep_firing_for` thay cho stateful evaluator, cần ghi rõ rằng đó là cách giữ firing theo thời gian, không thực hiện ngưỡng phục hồi 600 ms.

## 8. Hysteresis không thay thế các cơ chế giảm nhiễu khác

Hysteresis xử lý việc metric cắt qua ranh giới kích hoạt và phục hồi. Nó thường được kết hợp với các kỹ thuật khác:

- **Smoothing / rolling window:** dùng trung bình, phân vị hoặc tỷ lệ trên cửa sổ phù hợp để giảm ảnh hưởng của một mẫu bất thường. Cửa sổ dài làm tín hiệu ổn định hơn nhưng tăng độ trễ phát hiện.
- **`for` hoặc debounce:** yêu cầu điều kiện duy trì đủ lâu trước khi chuyển trạng thái. Cơ chế này lọc spike ngắn nhưng không tạo ngưỡng phục hồi khác.
- **Grouping và deduplication:** gom các cảnh báo cùng sự cố và tránh gửi lặp thông báo có cùng fingerprint. Chúng giảm số thông báo nhưng không sửa logic firing/resolved.
- **Inhibition:** tạm ngừng cảnh báo phụ thuộc khi cảnh báo gốc đã chỉ ra sự cố lớn hơn. Cần so khớp đúng service, region và các label liên quan.
- **Silence:** tạm ngừng gửi thông báo trong thời gian bảo trì có kiểm soát. Silence không phải cách xử lý lâu dài cho ngưỡng dao động.

Không nên dùng grouping hoặc inhibition để che một rule chattering. Cần sửa điều kiện và trạng thái của rule trước, sau đó dùng cơ chế giảm nhiễu ở tầng thông báo để xử lý các cảnh báo liên quan.

## 9. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Hai ngưỡng quá gần nhau | Nhiễu nhỏ vẫn làm trạng thái dao động | Đo phân bố metric khỏe mạnh và mở rộng vùng hysteresis hợp lý |
| Ngưỡng phục hồi quá thấp hoặc quá cao | Cảnh báo kéo dài dù tác động đã hết, hoặc resolved quá sớm | Liên kết ngưỡng phục hồi với SLI/SLO và thời gian phục hồi thực tế |
| Thời gian `for` quá ngắn | Spike ngắn gây page | Chọn cửa sổ và thời gian duy trì dựa trên dữ liệu, nhưng vẫn đáp ứng mục tiêu phát hiện |
| Recovery duration quá dài | Alert vẫn firing lâu sau khi dịch vụ đã ổn định | Đo thời gian hồi phục và hiệu chỉnh theo mức độ dịch vụ |
| Xem missing là giá trị tốt | Telemetry mất khiến cảnh báo tự resolved | Dùng trạng thái unknown và cảnh báo riêng cho pipeline telemetry |
| Không lưu trạng thái qua lần khởi động lại | Cảnh báo đang mở có thể mất lịch sử hoặc chuyển trạng thái sai | Lưu trạng thái bền vững hoặc tái dựng an toàn từ dữ liệu và lịch sử alert |
| Dùng `keep_firing_for` như thể là ngưỡng phục hồi | Hiểu sai hành vi và thời điểm resolved | Phân biệt giữ trạng thái theo thời gian với hysteresis theo giá trị |
| Chỉ xem metric tổng thể | Một vùng hoặc cohort vẫn lỗi trong khi tổng thể đã phục hồi | Đánh giá theo các chiều có ý nghĩa vận hành |

## 10. Kiểm thử logic kích hoạt và phục hồi

Không nên đưa hysteresis vào production chỉ dựa trên một ví dụ bình thường. Hãy kiểm thử các đường chuyển trạng thái, nhất là các trường hợp nằm sát ngưỡng.

Với metric càng cao càng xấu, bộ dữ liệu thử nên gồm:

1. Giá trị luôn thấp hơn `T_on`: cảnh báo không được kích hoạt.
2. Giá trị vượt `T_on` trong thời gian ngắn hơn activation duration: cảnh báo không được firing.
3. Giá trị duy trì trên `T_on` đủ lâu: cảnh báo firing đúng một lần.
4. Sau khi firing, giá trị giảm nhưng vẫn cao hơn `T_off`: cảnh báo tiếp tục mở.
5. Giá trị xuống dưới `T_off` nhưng chưa đủ recovery duration: cảnh báo vẫn mở.
6. Giá trị quay lên trên `T_off` trong thời gian phục hồi: bộ đếm phục hồi được đặt lại và cảnh báo tiếp tục firing.
7. Giá trị duy trì dưới `T_off` đủ lâu: cảnh báo resolved đúng một lần.
8. Metric mất hoặc stale khi đang firing: cảnh báo không tự resolved chỉ vì không còn dữ liệu.
9. Evaluator khởi động lại khi alert đang firing hoặc recovery pending: trạng thái được khôi phục theo chính sách đã định nghĩa.
10. Hai sự cố riêng biệt xảy ra gần nhau: thông báo và fingerprint đủ rõ để đội trực phân biệt.

Kiểm thử thêm trường hợp metric thay đổi theo chu kỳ ngày/đêm, traffic thấp, deploy mới và vùng có lưu lượng khác biệt. Với metric có phân vị, xác nhận số mẫu đủ lớn để p95 có ý nghĩa. Với SLI theo tỷ lệ, kiểm tra denominator bằng không và retry không làm sai kết quả.

Sau khi triển khai, theo dõi ít nhất các chỉ số: số lần firing/resolved trong một khoảng thời gian, số lần cảnh báo bị mở lại, thời gian từ firing tới resolved, tỷ lệ page dẫn tới hành động và số lần sự cố thật bị phát hiện muộn. Nếu số lần chuyển trạng thái giảm nhưng thời gian phát hiện tăng vượt mục tiêu, cần điều chỉnh lại vùng hysteresis hoặc thời gian duy trì.

## 11. Ví dụ tổng hợp: ổn định cảnh báo độ trễ checkout

Giả sử checkout có SLO về độ trễ và tỷ lệ thành công. Đội vận hành phát hiện p95 latency thường dao động trong khoảng 450–650 ms khi lưu lượng thay đổi. Khi p95 vượt 800 ms kéo dài, tỷ lệ bỏ dở giao dịch bắt đầu tăng. Khi p95 giảm xuống dưới 600 ms, trải nghiệm thường đã trở lại vùng chấp nhận được.

Đội thiết kế policy:

1. Tính p95 trên cửa sổ 5 phút, đồng thời yêu cầu đủ số lượng yêu cầu để phân vị có ý nghĩa.
2. Chuyển cảnh báo sang firing khi p95 lớn hơn 800 ms liên tục 5 phút.
3. Giữ cảnh báo firing khi p95 nằm trong vùng 600–800 ms; không gửi resolved chỉ vì metric vừa giảm dưới 800 ms.
4. Bắt đầu kiểm tra phục hồi khi p95 không quá 600 ms và chỉ resolved sau 10 phút liên tục ở vùng này.
5. Nếu metric quay lên trên 600 ms trong thời gian chờ phục hồi, hủy bộ đếm và giữ cảnh báo mở.
6. Nếu dữ liệu p95 biến mất, đánh dấu tình trạng telemetry unknown và phát cảnh báo chất lượng dữ liệu tới đội phụ trách.
7. Sau khi resolved, tiếp tục theo dõi SLI và burn rate để xác nhận dịch vụ ổn định, đồng thời xem lại sự cố nếu cảnh báo mở lại nhiều lần.

Với policy này, một đợt giảm p95 ngắn từ 850 ms xuống 700 ms không làm alert kết thúc. Người trực vẫn thấy một sự cố liên tục và có thể tập trung xử lý nguyên nhân. Khi p95 đã xuống vùng tốt và duy trì đủ lâu, thông báo resolved mới được gửi. Kết quả cần được kiểm chứng bằng dữ liệu thực tế và điều chỉnh theo SLO, traffic, vùng triển khai và hành vi người dùng.

## 12. Nguyên tắc cần ghi nhớ

- Với metric càng cao càng xấu, đặt ngưỡng phục hồi thấp hơn ngưỡng kích hoạt; với metric càng thấp càng xấu, đặt ngưỡng phục hồi cao hơn ngưỡng kích hoạt.
- Giữ nguyên trạng thái khi metric nằm giữa hai ngưỡng; đây là phần cốt lõi của hysteresis.
- Kết hợp khoảng cách ngưỡng với activation duration và recovery duration để xử lý cả dao động theo giá trị lẫn theo thời gian.
- Chọn ngưỡng từ SLI, SLO, dữ liệu lịch sử và tác động người dùng; không dùng một tỷ lệ tùy ý cho mọi metric.
- Phân biệt hysteresis theo giá trị với `for`, debounce và `keep_firing_for` theo thời gian.
- Không tự động resolved khi telemetry mất; dữ liệu không xác định cần có trạng thái và cảnh báo riêng.
- Kiểm thử đầy đủ các chuyển trạng thái, vùng sát ngưỡng, khởi động lại evaluator và điều kiện phục hồi.
- Đánh giá đồng thời mức giảm chattering, thời gian phát hiện, thời gian cảnh báo mở và khả năng phản ứng của đội trực.
