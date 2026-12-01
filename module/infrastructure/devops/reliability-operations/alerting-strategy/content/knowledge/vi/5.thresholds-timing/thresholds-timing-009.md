# Kiểm soát sự khác biệt giữa cảnh báo một lần và lỗi kéo dài

Không phải mọi lần một chỉ số vượt ngưỡng đều là sự cố cần đánh thức đội trực. Một đỉnh độ trễ trong vài giây có thể do tải tăng đột ngột, một lần garbage collection hoặc một mẫu đo bất thường. Ngược lại, một mức suy giảm nhỏ nhưng kéo dài có thể âm thầm tiêu thụ error budget và làm nhiều người dùng bị ảnh hưởng. Chiến lược cảnh báo cần phân biệt được tín hiệu thoáng qua với tình trạng dai dẳng, đồng thời vẫn phát hiện ngay những sự kiện đơn lẻ có hậu quả nghiêm trọng.

Trong `DEVOPS_ALERTING_STRATEGY`, kiểm soát thời gian là một phần của việc thiết kế cảnh báo có thể hành động dựa trên sức khỏe dịch vụ, SLO và tác động người dùng. Mục tiêu là chọn cửa sổ đo, ngưỡng, thời gian duy trì và thời gian gửi thông báo phù hợp với từng loại rủi ro. Không có một giá trị `for` hoặc một cửa sổ thời gian dùng đúng cho mọi cảnh báo.

## 1. Phân biệt tín hiệu thoáng qua và lỗi kéo dài

Một tín hiệu thoáng qua (transient signal) là điều kiện bất thường xuất hiện trong thời gian ngắn rồi tự trở lại bình thường. Một lỗi kéo dài (sustained degradation) là điều kiện tiếp tục tồn tại đủ lâu, lặp lại thường xuyên hoặc tích lũy đủ tác động để cần người xử lý.

| Đặc điểm | Tín hiệu thoáng qua | Lỗi kéo dài |
|---|---|---|
| Thời gian | Ngắn, có thể chỉ một vài lần đánh giá | Tồn tại qua nhiều lần đánh giá hoặc nhiều cửa sổ đo |
| Ví dụ | CPU tăng trong 20 giây khi tác vụ nền chạy | CPU cao liên tục khiến request chậm |
| Tác động | Có thể không ảnh hưởng người dùng hoặc chỉ ảnh hưởng nhỏ | Có thể làm suy giảm SLI, tiêu thụ error budget hoặc gây gián đoạn |
| Phản ứng thường gặp | Ghi nhận, quan sát hoặc cảnh báo mức thấp | Tạo cảnh báo cần điều tra, page nếu tác động đủ nghiêm trọng |
| Rủi ro khi xử lý sai | Page quá nhiều, tạo nhiễu | Phát hiện muộn và để sự cố kéo dài |

Thời gian không phải tiêu chí duy nhất. Một lần thất bại trong thao tác ghi dữ liệu quan trọng, một lần xóa nhầm dữ liệu hoặc một giao dịch tài chính sai lệch có thể cần phản ứng ngay dù chỉ xảy ra một lần. Ngược lại, một chỉ số CPU cao kéo dài nhưng không có tác động, không có nguy cơ vượt giới hạn và không cần hành động tức thời có thể chỉ cần theo dõi.

Vì vậy, hãy đánh giá mỗi tín hiệu theo ba yếu tố: **mức độ nghiêm trọng**, **thời gian tồn tại** và **phạm vi ảnh hưởng**. Thời gian duy trì giúp lọc dao động ngắn; mức độ nghiêm trọng và tác động quyết định có được phép chờ hay không.

## 2. Vòng đời của một alert trong Prometheus

Với Prometheus alerting rules, một điều kiện có thể đi qua các trạng thái sau:

1. **Inactive:** biểu thức không trả về series thỏa điều kiện.
2. **Pending:** biểu thức đã thỏa điều kiện, nhưng chưa duy trì liên tục đủ thời gian `for`.
3. **Firing:** điều kiện vẫn đúng sau khoảng `for`; alert được gửi tới Alertmanager theo cấu hình.

Nếu biểu thức trở thành sai trước khi hết `for`, alert quay về `Inactive` và không chuyển sang `Firing`. Nếu không khai báo `for`, alert có thể chuyển sang `Firing` ngay ở lần đánh giá đầu tiên mà biểu thức đúng. Thời điểm thực tế còn phụ thuộc vào chu kỳ đánh giá rule và thời điểm Prometheus lấy mẫu dữ liệu.

Ví dụ:

```yaml
groups:
  - name: service-latency
    interval: 30s
    rules:
      - alert: CheckoutLatencyHigh
        expr: |
          histogram_quantile(
            0.95,
            sum by (le) (
              rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
            )
          ) > 0.8
        for: 4m
        labels:
          severity: page
          team: checkout
        annotations:
          summary: "Độ trễ p95 của checkout cao kéo dài"
          description: "p95 vượt 800 ms trong cửa sổ đo 5 phút và duy trì điều kiện trong 4 phút."
```

Trong ví dụ, `[5m]` là cửa sổ dữ liệu dùng để ước tính phân vị p95; `for: 4m` yêu cầu biểu thức tiếp tục đúng trong bốn phút; `interval: 30s` là chu kỳ đánh giá nhóm rule. Ba giá trị này có vai trò khác nhau. Không nên diễn giải `for: 4m` thành “chỉ đo dữ liệu trong bốn phút”.

`for` hữu ích khi một điều kiện đơn lẻ thường dao động và chỉ cần hành động khi nó kéo dài. Tuy nhiên, nó cũng làm tăng độ trễ phát hiện. Nếu người dùng đang gặp lỗi nghiêm trọng, chờ thêm nhiều phút có thể làm sự cố nặng hơn. Hãy chọn thời gian chờ dựa trên ngân sách thời gian phản ứng của SLO và hậu quả khi phát hiện muộn.

## 3. Chọn cửa sổ đo và thời gian duy trì

Hai tham số thường bị nhầm lẫn là cửa sổ truy vấn và thời gian duy trì:

- **Cửa sổ đo** (range window), chẳng hạn `[5m]`, xác định khoảng dữ liệu được dùng để tính rate, độ trễ hoặc tỷ lệ lỗi.
- **Thời gian duy trì** (`for`), chẳng hạn `for: 3m`, xác định điều kiện biểu thức phải đúng liên tục bao lâu trước khi alert chuyển sang firing.

Cửa sổ quá ngắn khiến kết quả nhạy với dao động, ít mẫu và nhiễu. Cửa sổ quá dài làm mượt dữ liệu nhưng có thể che mất sự cố mới hoặc khiến tín hiệu phục hồi chậm. `for` quá ngắn dễ page vì một đợt bất thường nhỏ; `for` quá dài có thể làm đội trực biết sự cố quá muộn.

Khi chọn giá trị, hãy xem xét:

1. **Tần suất scrape:** cửa sổ cần đủ mẫu để hàm như `rate()` tính toán có ý nghĩa. Cửa sổ ngắn hơn nhiều so với chu kỳ scrape có thể không ổn định.
2. **Chu kỳ đánh giá rule:** `for` được kiểm tra theo các lần đánh giá; thời điểm chuyển trạng thái không nhất thiết trùng chính xác với thời điểm điều kiện bắt đầu đúng.
3. **Nhịp biến động bình thường:** lưu lượng theo giờ, batch job, lịch deploy, autoscaling và tác vụ định kỳ có thể tạo dao động có quy luật.
4. **Độ trễ chấp nhận được:** xác định dịch vụ có thể chịu tình trạng này bao lâu trước khi người dùng hoặc SLO bị ảnh hưởng đáng kể.
5. **Lưu lượng:** tỷ lệ phần trăm trên một số lượng request rất nhỏ có thể thay đổi mạnh. Có thể bổ sung điều kiện lưu lượng tối thiểu, nhưng phải có cách phát hiện riêng cho dịch vụ ít traffic.
6. **Mức độ nghiêm trọng:** tín hiệu rủi ro cao cần cửa sổ và thời gian chờ ngắn hơn; tín hiệu tài nguyên ít liên quan trực tiếp đến người dùng có thể cần thời gian duy trì dài hơn.

Một cách thực tế là xem lại dữ liệu lịch sử trong các giai đoạn bình thường và sự cố đã biết. Đặt ngưỡng sao cho nó tách được dao động bình thường khỏi tình trạng cần hành động, sau đó phát lại dữ liệu hoặc mô phỏng các tình huống để đo độ trễ phát hiện và số lần cảnh báo giả.

## 4. Ví dụ: lọc một đỉnh CPU ngắn nhưng giữ cảnh báo lỗi kéo dài

Giả sử một worker thỉnh thoảng tăng CPU khi chạy tác vụ nền. Một cảnh báo CPU vượt 85% ngay lập tức có thể tạo nhiều page không cần thiết. Có thể dùng thời gian duy trì dài hơn và để cảnh báo ở mức warning:

```yaml
groups:
  - name: worker-resource
    rules:
      - alert: WorkerCpuUsageHigh
        expr: |
          100 *
          (1 - avg by (instance) (
            rate(node_cpu_seconds_total{mode="idle", job="worker-nodes"}[5m])
          )) > 85
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "CPU worker cao kéo dài"
          description: "CPU trên 85% trong ít nhất 10 phút; kiểm tra tải và hàng đợi worker."
```

Trong khi đó, tỷ lệ lỗi của luồng thanh toán có thể cần phản ứng sớm hơn vì tác động trực tiếp tới người dùng:

```yaml
groups:
  - name: checkout-errors
    rules:
      - alert: CheckoutErrorRateHigh
        expr: |
          (
            sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
            /
            clamp_min(sum(rate(http_requests_total{service="checkout"}[5m])), 1)
          ) > 0.02
          and
          sum(rate(http_requests_total{service="checkout"}[5m])) > 1
        for: 2m
        labels:
          severity: page
          team: checkout
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt ngưỡng"
          description: "Tỷ lệ HTTP 5xx trên 2% trong khi lưu lượng vượt 1 request/giây."
```

Các ngưỡng 85%, 2%, 10 phút, 2 phút và lưu lượng 1 request/giây chỉ là giá trị minh họa. Cần điều chỉnh theo baseline, lưu lượng, SLO và hành động mà đội nhận cảnh báo có thể thực hiện. Với checkout có lưu lượng thấp, điều kiện `> 1` request/giây có thể che mất một lỗi nghiêm trọng; khi đó cần thêm kiểm tra giao dịch tổng hợp hoặc quy tắc theo số lỗi tuyệt đối.

## 5. Sự kiện đơn lẻ cần cảnh báo ngay

Không nên áp dụng `for` một cách máy móc cho mọi alert. Có những sự kiện chỉ cần xảy ra một lần đã đủ nghiêm trọng, ví dụ:

- Một lần phát hiện sai lệch số dư hoặc vi phạm tính toàn vẹn dữ liệu.
- Một lần thất bại của thao tác khôi phục hoặc backup quan trọng.
- Một chứng thư hoặc khóa bảo mật bị thu hồi.
- Một lần kích hoạt cơ chế bảo vệ cho biết dữ liệu có nguy cơ bị mất.

Với những trường hợp này, điều kiện cần được phát hiện ngay khi dữ liệu tới hệ thống giám sát. Ví dụ nếu counter `critical_integrity_failures_total` tăng khi phát hiện lỗi toàn vẹn, có thể dùng:

```yaml
groups:
  - name: critical-events
    rules:
      - alert: DataIntegrityFailureDetected
        expr: increase(critical_integrity_failures_total[10m]) > 0
        labels:
          severity: page
          team: data-platform
        annotations:
          summary: "Phát hiện lỗi toàn vẹn dữ liệu"
          description: "Có ít nhất một sự kiện lỗi toàn vẹn trong 10 phút gần nhất."
          runbook: "/runbooks/data/integrity-failure"
```

Không khai báo `for` nghĩa là không chờ điều kiện duy trì thêm trước khi firing. Cửa sổ `increase(...[10m])` giúp sự kiện counter tăng vẫn được nhìn thấy trong một khoảng thời gian, ngay cả khi mức counter không còn tăng ở lần đánh giá sau. Tuy nhiên, mẫu này phụ thuộc vào counter được scrape và giữ đúng qua vòng đời tiến trình. Với sự kiện không được phép mất, nên lưu sự kiện bền vững trong hệ thống event/log hoặc queue, có ID và cơ chế xác nhận; metric chỉ nên là tín hiệu bổ sung. Cần kiểm thử cả trường hợp process restart, scrape gap và sự kiện đến muộn.

Một sự kiện đơn lẻ không nghiêm trọng có thể chỉ cần ghi log hoặc tăng metric. Chỉ chọn phản ứng tức thời khi có hậu quả đáng kể và người nhận có hành động khẩn cấp rõ ràng.

## 6. Dùng SLO và error budget để chọn thời gian

SLO giúp xác định mức suy giảm có thể chấp nhận và thời gian phản ứng còn lại. Nếu dịch vụ có SLO availability 99,9%, error budget cho phép tỷ lệ lỗi 0,1% trong kỳ đo. Khi tỷ lệ lỗi tăng nhanh, điều quan trọng không chỉ là tỷ lệ hiện tại mà còn là tốc độ tiêu thụ error budget (error budget burn rate).

Burn rate được tính bằng tỷ lệ lỗi quan sát chia cho tỷ lệ lỗi cho phép. Với SLO 99,9%, tỷ lệ lỗi cho phép là `1 - 0.999 = 0.001`. Burn rate 10 nghĩa là dịch vụ đang tiêu thụ error budget nhanh gấp 10 lần tốc độ tương ứng với SLO.

Một cảnh báo burn rate nhanh có thể kết hợp cửa sổ ngắn và dài để tránh phản ứng với một đỉnh rất ngắn nhưng vẫn phát hiện sớm tình trạng nghiêm trọng. Ví dụ dưới đây minh họa ngưỡng 14,4 lần cho SLO 99,9%:

```yaml
groups:
  - name: checkout-slo
    rules:
      - alert: CheckoutFastErrorBudgetBurn
        expr: |
          (
            sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
            /
            clamp_min(sum(rate(http_requests_total{service="checkout"}[5m])), 1)
          ) > 0.0144
          and
          sum(rate(http_requests_total{service="checkout"}[5m])) > 1
          and
          (
            sum(rate(http_requests_total{service="checkout", status=~"5.."}[1h]))
            /
            clamp_min(sum(rate(http_requests_total{service="checkout"}[1h])), 1)
          ) > 0.0144
          and
          sum(rate(http_requests_total{service="checkout"}[1h])) > 1
        for: 2m
        labels:
          severity: page
          team: checkout
        annotations:
          summary: "Checkout đang tiêu thụ error budget rất nhanh"
          description: "Tỷ lệ lỗi vượt 14,4 lần ngân sách trong cả cửa sổ 5 phút và 1 giờ."
```

Điều kiện hai cửa sổ cùng đúng giúp loại bớt một số đỉnh rất ngắn: tỷ lệ lỗi phải cao ở cửa sổ 5 phút và vẫn cao khi nhìn trên cửa sổ 1 giờ. Điều kiện lưu lượng lớn hơn 1 request/giây ở cả hai cửa sổ làm rõ phạm vi áp dụng của mẫu số được chặn dưới bằng 1; đây chỉ là ngưỡng minh họa và cần hiệu chỉnh theo traffic thực tế. `for: 2m` tiếp tục yêu cầu điều kiện tổng hợp duy trì trước khi page. Đây là ví dụ đơn giản; triển khai thực tế cần bảo đảm numerator và denominator cùng định nghĩa SLI, xử lý riêng dịch vụ ít traffic và cân nhắc các cặp cửa sổ phù hợp với kỳ SLO.

Với suy giảm chậm hơn, có thể dùng ngưỡng burn rate thấp hơn và cửa sổ dài hơn, đồng thời định tuyến tới ticket hoặc cảnh báo mức warning. Mục tiêu là cho đội đủ thời gian xử lý trước khi hết error budget, thay vì đợi tới lúc SLO đã vi phạm.

## 7. Giảm cảnh báo chập chờn bằng cơ chế giữ trạng thái

Alert chập chờn (flapping) là alert liên tục chuyển giữa firing và resolved vì chỉ số dao động quanh ngưỡng. Điều này làm người nhận bị gửi thông báo lặp lại, khó biết sự cố đã ổn định hay chưa.

Có một số cách xử lý:

- **Dùng `for`:** yêu cầu điều kiện đúng liên tục trước khi firing. Cách này lọc các đợt tăng ngắn trước khi alert bắt đầu.
- **Dùng `keep_firing_for` nếu phiên bản Prometheus hỗ trợ:** giữ alert ở trạng thái firing thêm một khoảng sau khi biểu thức không còn đúng, giúp tránh resolve rồi firing lại do dao động ngắn. Đây là thời gian giữ trạng thái sau firing, khác với `for` trước firing.
- **Chọn ngưỡng có khoảng cách:** nếu hệ thống hỗ trợ hysteresis, dùng ngưỡng kích hoạt và ngưỡng phục hồi khác nhau, ví dụ bật cảnh báo khi nhiệt độ vượt 80°C và chỉ phục hồi khi xuống dưới 75°C. Trong Prometheus, không nên giả định chỉ một biểu thức ngưỡng đơn giản tự tạo hysteresis; có thể cần recording rule/state metric hoặc cơ chế điều khiển có trạng thái.
- **Làm mượt tín hiệu hợp lý:** dùng rate hoặc cửa sổ trung bình phù hợp với bản chất metric. Không làm mượt quá nhiều đến mức che mất sự cố thật.
- **Tách mức độ:** warning cho xu hướng bất thường, page cho tác động nghiêm trọng. Hai mức có thể có ngưỡng và thời gian duy trì khác nhau.

Ví dụ `keep_firing_for`:

```yaml
- alert: ApiErrorRateElevated
  expr: api:error_ratio:rate5m > 0.02
  for: 3m
  keep_firing_for: 5m
  labels:
    severity: page
```

Trong cấu hình này, biểu thức phải đúng liên tục 3 phút để firing. Khi biểu thức trở thành sai, alert có thể tiếp tục firing thêm 5 phút trước khi resolve. Cần xác nhận phiên bản Prometheus đang chạy hỗ trợ trường này trước khi triển khai; nếu không hỗ trợ, hãy dùng cách quản lý trạng thái khác và kiểm thử hành vi phục hồi.

Không nên kéo dài thời gian giữ firing quá mức. Nếu dịch vụ đã phục hồi nhưng alert vẫn firing lâu, đội trực có thể tiếp tục điều tra không cần thiết hoặc bỏ qua thông báo về một sự cố mới.

## 8. Phân biệt thời gian phát hiện với thời gian gửi thông báo

Prometheus rule evaluation và Alertmanager notification timing là hai lớp riêng:

| Cấu hình | Vai trò | Ảnh hưởng |
|---|---|---|
| Scrape interval | Chu kỳ thu thập metric | Ảnh hưởng độ mới và độ phân giải của dữ liệu |
| Rule `evaluation_interval` hoặc group `interval` | Chu kỳ đánh giá biểu thức | Ảnh hưởng thời điểm phát hiện điều kiện đúng/sai |
| Range window như `[5m]` | Khoảng dữ liệu dùng để tính toán | Điều chỉnh độ mượt và độ nhạy của tín hiệu |
| `for` | Thời gian điều kiện phải đúng trước khi firing | Lọc bất thường ngắn, nhưng tăng độ trễ phát hiện |
| `keep_firing_for` | Thời gian giữ firing sau khi biểu thức hết đúng | Giảm resolve/firing liên tục |
| Alertmanager `group_wait` | Chờ trước thông báo đầu tiên của một nhóm mới | Cho các alert liên quan có thời gian xuất hiện để được gom nhóm |
| Alertmanager `group_interval` | Khoảng chờ trước khi gửi cập nhật cho nhóm đã thông báo | Kiểm soát nhịp gửi thay đổi của nhóm |
| Alertmanager `repeat_interval` | Khoảng thời gian gửi nhắc lại nếu alert vẫn firing | Tránh nhắc quá dày nhưng vẫn nhắc sự cố chưa xử lý |

Ví dụ cấu hình Alertmanager:

```yaml
route:
  receiver: default
  group_by: [alertname, service, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

`group_wait` không thay thế `for`. Nếu rule chưa firing, Alertmanager chưa nhận alert để chờ gửi. Ngược lại, tăng `group_wait` không lọc điều kiện metric thoáng qua ở lớp Prometheus; nó chỉ trì hoãn thông báo đầu tiên sau khi Alertmanager nhận alert. Không nên tăng `repeat_interval` để che giấu flapping hoặc sửa một ngưỡng sai.

Tổng thời gian từ lúc vấn đề xảy ra đến khi người trực nhận được thông báo có thể bao gồm thời gian chờ tới lần scrape tiếp theo, độ trễ của cửa sổ tính toán, thời gian `for`, thời gian tới lần đánh giá rule tiếp theo, `group_wait` và độ trễ của kênh gửi. Hãy đo toàn bộ đường truyền trong kiểm thử thay vì chỉ nhìn vào giá trị `for`.

## 9. Xử lý dữ liệu mất hoặc không cập nhật

Một biểu thức không trả về series không đồng nghĩa dịch vụ khỏe mạnh. Nếu metric biến mất, alert dựa trên metric đó có thể trở về inactive vì không còn dữ liệu để đánh giá. Đây là một loại rủi ro khác với giá trị vượt ngưỡng và cần được phát hiện riêng.

Ví dụ, `up == 0` phát hiện target đang được Prometheus scrape nhưng scrape thất bại. Nếu cả series `up` biến mất, có thể cần kiểm tra sự vắng mặt trong một khoảng thời gian:

```promql
absent_over_time(up{job="checkout"}[5m])
```

Quy tắc missing-series cần được thiết kế theo cách target được phát hiện và nhãn mong đợi. Với metric nghiệp vụ, có thể theo dõi timestamp lần cuối nguồn gửi dữ liệu hoặc một heartbeat riêng. Hãy phân biệt “không có request vì dịch vụ ít traffic” với “collector hoặc ứng dụng ngừng xuất metric”.

Không dùng một giá trị mặc định bằng 0 để lấp khoảng trống dữ liệu nếu 0 có nghĩa là khỏe mạnh hoặc không có lỗi. Trạng thái “không biết” cần được hiển thị và cảnh báo theo chính sách riêng.

## 10. Kiểm thử thời gian và hành vi phục hồi

Trước khi đưa một rule vào production, hãy kiểm tra cả lúc kích hoạt và lúc phục hồi. Bộ tình huống tối thiểu gồm:

1. Chỉ số vượt ngưỡng trong thời gian ngắn hơn `for`: alert không được firing.
2. Chỉ số vượt ngưỡng liên tục lâu hơn `for`: alert chuyển pending rồi firing.
3. Chỉ số dao động quanh ngưỡng: kiểm tra alert có flapping hay không và `keep_firing_for` có tạo thời gian giữ phù hợp không.
4. Sự kiện đơn lẻ nghiêm trọng: xác nhận alert không bị trì hoãn bởi một `for` không cần thiết.
5. Lưu lượng thấp hoặc bằng không: kiểm tra tỷ lệ lỗi và điều kiện volume guard không che mất luồng quan trọng.
6. Metric ngừng gửi hoặc scrape thất bại: xác nhận cảnh báo freshness/missing-series hoạt động.
7. Sự cố kéo dài qua nhiều cửa sổ: xác nhận ngưỡng SLO hoặc burn rate phát hiện đúng mức độ.
8. Dịch vụ phục hồi: xác nhận alert resolve đúng lúc và không gửi lặp thông báo không cần thiết.
9. Đường truyền thông báo: kiểm tra rule, labels, routing, grouping, inhibition, `group_wait` và kênh nhận cuối cùng.

Prometheus hỗ trợ kiểm thử rule bằng `promtool test rules`. Có thể tạo dữ liệu chuỗi thời gian giả lập cho các trường hợp tăng đột biến, kéo dài, dao động và phục hồi để kiểm tra biểu thức cùng trạng thái alert. Cũng nên kiểm tra trực tiếp Alertmanager và kênh nhận trong môi trường thử nghiệm để đo thời gian end-to-end.

## 11. Quy trình chọn thời gian cho một cảnh báo mới

Khi tạo alert, hãy đi theo trình tự sau:

1. **Xác định điều cần bảo vệ:** SLI, SLO, luồng nghiệp vụ, dữ liệu hoặc tài nguyên nào có rủi ro?
2. **Xác định tác động:** một lần xảy ra đã nghiêm trọng hay chỉ khi kéo dài mới đáng lo? Có người dùng, dữ liệu hoặc quy trình quan trọng bị ảnh hưởng không?
3. **Chọn tín hiệu và ngưỡng:** dùng metric đại diện đúng ý nghĩa, xác định đơn vị, volume và baseline.
4. **Chọn cửa sổ đo:** đủ mẫu và phù hợp với tốc độ biến động của tín hiệu.
5. **Chọn thời gian duy trì:** cân bằng khả năng lọc nhiễu với thời gian phản ứng cho phép. Với sự kiện nghiêm trọng đơn lẻ, cân nhắc phát hiện ngay.
6. **Chọn hành vi phục hồi:** quyết định có cần giữ firing, hysteresis hoặc phân mức warning/page không.
7. **Chọn thời gian thông báo:** cấu hình grouping và nhịp gửi của Alertmanager theo nhu cầu người trực.
8. **Kiểm thử toàn bộ vòng đời:** đo thời gian từ lúc sự kiện xảy ra đến lúc nhận thông báo và thời điểm alert resolve.

Mỗi cảnh báo cần nêu rõ trong annotation điều kiện nào đã xảy ra, duy trì bao lâu, tác động có thể có và hành động đầu tiên. Runbook nên hướng dẫn cách xác minh vấn đề còn tiếp diễn hay đã phục hồi, cách kiểm tra SLI/SLO và cách xử lý nếu tín hiệu chỉ là bất thường thoáng qua.

## 12. Những sai lầm thường gặp

- **Dùng `for` quá dài cho mọi alert:** có thể trì hoãn phát hiện sự cố nghiêm trọng. Hãy phân loại theo tác động và thời gian phản ứng cho phép.
- **Bỏ `for` cho mọi metric:** tạo page vì các đỉnh ngắn không cần hành động. Chỉ bỏ thời gian chờ khi sự kiện đơn lẻ đủ nghiêm trọng hoặc tín hiệu đã được làm bền vững.
- **Nhầm cửa sổ đo với thời gian duy trì:** `[5m]` và `for: 5m` giải quyết hai vấn đề khác nhau; cần cấu hình và giải thích riêng.
- **Dùng `group_wait` để lọc nhiễu:** thời gian chờ gửi của Alertmanager không thay thế logic phát hiện ở Prometheus.
- **Không kiểm tra lúc phục hồi:** alert có thể firing/resolved liên tục hoặc tiếp tục firing sau khi dịch vụ đã ổn định.
- **Dựa vào tỷ lệ khi traffic rất thấp:** một request lỗi có thể tạo tỷ lệ 100%; cần xem cả số lượng, volume và luồng nghiệp vụ.
- **Bỏ qua dữ liệu mất:** series biến mất có thể khiến biểu thức không còn phát cảnh báo; cần theo dõi freshness và sự vắng mặt riêng.
- **Không đo end-to-end:** rule đúng nhưng scrape, evaluation, routing hoặc notification chậm vẫn khiến đội trực nhận tin muộn.

## 13. Tự kiểm tra trước khi phát hành rule

Với mỗi cảnh báo, hãy trả lời được:

- Đây là tín hiệu thoáng qua, lỗi kéo dài hay sự kiện đơn lẻ nghiêm trọng?
- Một lần xảy ra có đủ gây tác động không, hay cần duy trì trong một khoảng thời gian?
- Cửa sổ đo, chu kỳ scrape, chu kỳ đánh giá và `for` có phù hợp không?
- Thời gian phát hiện cộng thời gian gửi thông báo có nằm trong giới hạn phản ứng của SLO không?
- Điều kiện lưu lượng thấp, metric mất và dữ liệu đến muộn được xử lý thế nào?
- Alert có flapping không; hành vi giữ firing và phục hồi có rõ ràng không?
- Ai nhận cảnh báo, họ làm gì đầu tiên và runbook nào hướng dẫn xử lý?
- Các kịch bản ngắn, kéo dài, dao động, đơn lẻ và phục hồi đã được kiểm thử chưa?

Kiểm soát tốt sự khác biệt giữa cảnh báo một lần và lỗi kéo dài giúp đội trực tập trung vào vấn đề cần hành động. Cửa sổ đo và `for` lọc dao động ngắn; cảnh báo sự kiện bảo vệ các tình huống nghiêm trọng không thể chờ; cơ chế giữ trạng thái giúp tránh thông báo chập chờn; còn cấu hình Alertmanager quyết định cách thông báo được gom và gửi. Khi các lớp này được thiết kế theo SLO và tác động người dùng, hệ thống cảnh báo vừa đủ nhạy để phát hiện sớm, vừa đủ ổn định để đội trực tin tưởng.
