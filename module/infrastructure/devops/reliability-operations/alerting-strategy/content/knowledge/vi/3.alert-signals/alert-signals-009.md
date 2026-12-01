# Tránh cảnh báo chỉ vì một số đo thay đổi mà chưa cần hành động

Metric thay đổi là chuyện bình thường trong một hệ thống đang hoạt động. Lưu lượng tăng vào giờ cao điểm, CPU tăng khi có batch job, độ trễ dao động theo kích thước request, số kết nối thay đổi khi ứng dụng scale. Nếu mỗi lần một con số vượt khỏi mức quen thuộc đều tạo page, người trực sẽ nhận quá nhiều thông báo mà không biết thông báo nào cần ưu tiên. Theo thời gian, họ có thể bỏ qua cả những cảnh báo thực sự quan trọng.

Trong module `DEVOPS_ALERTING_STRATEGY`, mục tiêu là thiết kế cảnh báo vận hành có thể hành động dựa trên sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Vì vậy, một thay đổi của metric chỉ nên trở thành cảnh báo khi nó cung cấp bằng chứng đủ tin cậy về tình trạng cần xử lý, có phạm vi và mức độ rõ ràng, đồng thời có người chịu trách nhiệm cùng bước tiếp theo cụ thể.

## 1. Phân biệt biến động, bất thường và sự cố

Ba khái niệm này liên quan nhưng không đồng nghĩa:

- **Biến động (variation):** giá trị thay đổi theo thời gian. Đây là đặc tính tự nhiên của traffic, latency, tài nguyên và nhiều tín hiệu khác.
- **Bất thường (anomaly):** giá trị hoặc mẫu hình khác đáng kể so với hành vi kỳ vọng trong bối cảnh tương ứng. Bất thường có thể là dấu hiệu cần điều tra, nhưng chưa chắc ảnh hưởng người dùng.
- **Sự cố (incident):** tình trạng làm suy giảm hoặc đe dọa một dịch vụ hay cam kết đã xác định, cần phối hợp hành động để giảm thiểu hoặc khôi phục.

Ví dụ, CPU tăng từ 35% lên 82% trong lúc lưu lượng tăng gấp đôi có thể là phản ứng bình thường của hệ thống. Nếu latency và tỷ lệ lỗi vẫn trong SLO, đội trực có thể chỉ cần theo dõi. Nhưng CPU cao kéo dài, hàng đợi tăng liên tục, p95 vượt mục tiêu và tỷ lệ yêu cầu thành công giảm là bằng chứng mạnh hơn cho thấy năng lực phục vụ đang bị ảnh hưởng.

Một dashboard nên giúp quan sát biến động và bất thường. Cảnh báo gửi tới người trực cần chọn lọc hơn: nó phải chỉ ra điều kiện nào cần người nhận thực hiện hành động trong một khoảng thời gian xác định. Một bất thường không có hành động phù hợp có thể được ghi nhận để phân tích, nhưng chưa nhất thiết cần đánh thức đội trực.

## 2. Bắt đầu bằng câu hỏi: ai cần làm gì?

Trước khi tạo một alert rule, hãy mô tả hành động mà thông báo cần kích hoạt. Một cảnh báo có thể hành động thường trả lời được các câu hỏi:

1. Dịch vụ, luồng nghiệp vụ hoặc nhóm người dùng nào đang gặp vấn đề?
2. Điều gì đang xảy ra và bằng chứng nào cho thấy điều đó?
3. Ảnh hưởng hiện tại hoặc nguy cơ đối với SLO là gì?
4. Ai chịu trách nhiệm tiếp nhận?
5. Người nhận nên bắt đầu kiểm tra hoặc giảm thiểu từ đâu?

Nếu không có ai cần hành động ngay, hãy cân nhắc hiển thị metric trên dashboard, ghi nhận sự kiện, tạo ticket ưu tiên thấp hoặc gửi báo cáo theo lịch. Nếu cần điều tra nhưng chưa cần phản ứng khẩn cấp, có thể dùng cảnh báo mức thấp với thời hạn xử lý rõ ràng. Page nên dành cho tình huống cần người trực can thiệp nhanh.

Có thể dùng một tiêu chí ngắn để review:

`Actionable alert = tín hiệu đáng tin cậy + ảnh hưởng có ý nghĩa + hành động xác định + chủ sở hữu`

Đây là cách kiểm tra thiết kế, không phải công thức số học. Nếu thiếu chủ sở hữu, thông báo có thể bị bỏ quên. Nếu không có hành động cụ thể, người nhận sẽ phải tự tìm hiểu vì sao họ được đánh thức. Nếu tín hiệu không đáng tin cậy, ngay cả một cảnh báo có runbook tốt cũng tạo thêm nhiễu.

## 3. Hiểu biến động bình thường trước khi đặt ngưỡng

Một ngưỡng cố định chỉ có ý nghĩa khi hiểu được phân phối và bối cảnh của metric. Trước khi chọn giá trị, hãy quan sát dữ liệu qua nhiều chu kỳ hoạt động, bao gồm giờ cao điểm, thời gian ít tải, ngày làm việc, cuối tuần, batch job, lịch bảo trì và các đợt phát hành.

Những yếu tố thường tạo biến động bình thường:

- **Mùa vụ và lịch sử dụng:** traffic thay đổi theo giờ, ngày, chiến dịch hoặc mùa trong năm.
- **Thành phần request:** request lớn, truy vấn phức tạp hoặc tác vụ nền làm latency và CPU tăng.
- **Autoscaling và rolling deployment:** số instance, kết nối và tài nguyên có thể dao động trong quá trình thay đổi năng lực.
- **Cache và warm-up:** cache miss sau deploy hoặc sau khi một instance mới khởi động có thể làm latency tăng tạm thời.
- **Batch và tác vụ định kỳ:** backup, tổng hợp dữ liệu hoặc đồng bộ có thể tạo tải theo lịch.
- **Sai số đo lường:** sampling, scrape interval, độ trễ ingest và số mẫu nhỏ khiến số đo dao động.

Một baseline có ích phải được phân tách theo ngữ cảnh cần thiết. So sánh traffic của một endpoint thanh toán với traffic trang chủ có thể không có ý nghĩa. So sánh latency cuối tuần với giờ cao điểm ngày làm việc cũng có thể dẫn tới kết luận sai.

Hãy hỏi:

- Metric thường nằm trong khoảng nào ở từng chế độ hoạt động?
- Mức thay đổi nào là bình thường và kéo dài bao lâu?
- Có lịch hoặc sự kiện đã biết giải thích biến động không?
- Thay đổi đó có làm giảm chất lượng mà người dùng nhận được không?
- Có đủ dữ liệu để kết luận hay chỉ có vài mẫu quan sát?

Không nên xây baseline từ một khoảng thời gian ngắn có sự cố hoặc từ dữ liệu đã bị mất. Cũng cần cập nhật baseline khi tải, kiến trúc hoặc hành vi người dùng thay đổi lâu dài.

## 4. Kết hợp biên độ, thời gian và quy mô ảnh hưởng

Một giá trị vượt ngưỡng trong một lần đo chưa chắc đáng báo động. Thiết kế cảnh báo thường cần xem xét ít nhất ba chiều:

- **Biên độ:** mức vượt ngưỡng lớn đến đâu?
- **Thời gian:** điều kiện kéo dài bao lâu và có lặp lại không?
- **Quy mô:** bao nhiêu request, instance, giao dịch hoặc người dùng bị ảnh hưởng?

Ví dụ, p95 latency vượt mục tiêu 700 ms trong một chu kỳ scrape có thể do một đợt request lớn. Nếu vượt liên tục 10 phút trên một lượng request đủ lớn, khả năng đây là suy giảm thực sự cao hơn. Ngược lại, một dịch vụ có lưu lượng rất thấp có thể chỉ có hai request trong cửa sổ; p95 khi đó không ổn định và không nên tự động tạo page nếu không có tín hiệu bổ trợ.

### Cửa sổ đánh giá và thời gian duy trì

Cửa sổ đánh giá (evaluation window) xác định khoảng dữ liệu dùng để tính metric hoặc điều kiện. Thời gian duy trì (pending duration, chẳng hạn `for` trong Prometheus) yêu cầu điều kiện tiếp tục đúng trước khi alert chuyển sang firing.

Hai tham số này có vai trò khác nhau:

- Cửa sổ ngắn phản ứng nhanh nhưng nhạy với nhiễu.
- Cửa sổ dài làm mượt dao động nhưng có thể che mất sự cố ngắn.
- Thời gian duy trì lọc các lần vượt ngưỡng thoáng qua nhưng làm tăng thời gian phát hiện.

Không có một giá trị đúng cho mọi alert. Một sự cố mất hoàn toàn khả năng phục vụ cần được phát hiện nhanh; một xu hướng tăng dung lượng đĩa có thể cần cửa sổ dài hơn để tránh thông báo do một đợt ghi dữ liệu ngắn. Chọn tham số theo tốc độ tác động và thời gian đội ngũ có thể chờ trước khi hành động.

### Số mẫu tối thiểu và lưu lượng thấp

Tỷ lệ phần trăm dễ dao động khi mẫu số nhỏ. Một lỗi trên hai request tạo tỷ lệ lỗi 50%, nhưng điều đó không nhất thiết có nghĩa toàn dịch vụ đang gặp sự cố lớn. Hãy xem đồng thời tỷ lệ, số lượng tuyệt đối và số mẫu trong cửa sổ.

Với dịch vụ có traffic thấp, có thể:

- Dùng điều kiện số request tối thiểu trước khi đánh giá tỷ lệ.
- Kéo dài cửa sổ nếu phù hợp với cam kết phát hiện.
- Dùng synthetic check để kiểm tra hành trình quan trọng độc lập với traffic thật.
- Kết hợp nhiều tín hiệu, chẳng hạn tỷ lệ lỗi và số giao dịch thất bại.
- Tạo cảnh báo riêng khi không có traffic bất thường ở một luồng vốn phải hoạt động liên tục.

Cần phân biệt không có traffic vì không có nhu cầu với không có traffic do mất telemetry hoặc luồng người dùng bị hỏng. Đừng mặc định một mẫu số bằng không là tình trạng khỏe mạnh.

## 5. Dùng nhiều bằng chứng khi một metric riêng lẻ chưa đủ

Một tín hiệu đơn có thể không đủ để xác định vấn đề. Kết hợp metric có thể làm giảm cảnh báo sai, miễn là mỗi điều kiện có ý nghĩa và phép kết hợp không che mất sự cố.

Ví dụ, CPU cao có thể là tín hiệu chẩn đoán. Nếu CPU cao kéo dài đồng thời latency vượt SLO và queue age tăng, đây là bằng chứng rõ hơn rằng tài nguyên đang làm giảm khả năng phục vụ. Tương tự, một dependency có latency tăng chỉ cần page khi luồng người dùng phụ thuộc vào nó thực sự bị ảnh hưởng hoặc nguy cơ gián đoạn đã đủ cao.

Một số cách kết hợp:

| Tín hiệu ban đầu | Bằng chứng bổ sung | Cách diễn giải |
|---|---|---|
| CPU utilization cao | p95 latency tăng, queue age tăng | Có khả năng thiếu năng lực xử lý đang ảnh hưởng người dùng |
| Bộ nhớ tăng | OOM, restart hoặc latency suy giảm | Áp lực bộ nhớ đã có hậu quả vận hành |
| Tỷ lệ lỗi tăng | Số request đủ lớn, giao dịch thất bại tăng | Suy giảm có quy mô đáng kể |
| Queue depth tăng | Tuổi tác vụ cũ nhất vượt deadline | Công việc đang chờ lâu hơn cam kết |
| Dependency chậm | SLI của luồng phụ thuộc giảm | Dependency đang tác động tới dịch vụ phía trước |
| Traffic giảm | Synthetic check thất bại hoặc sự kiện nghiệp vụ biến mất bất thường | Có thể có lỗi ở đường tiếp nhận hoặc hành trình người dùng |

Có thể dùng logic AND khi muốn yêu cầu nhiều bằng chứng cùng đúng, hoặc OR khi từng điều kiện độc lập đều cần phản ứng. Tuy nhiên, tránh tạo một biểu thức phức tạp đến mức người trực không thể hiểu vì sao alert firing. Nên đặt tên và mô tả rõ vai trò từng tín hiệu, đồng thời giữ các cảnh báo quan trọng về mất hoàn toàn dịch vụ độc lập với điều kiện kết hợp.

## 6. Chọn cách đánh giá phù hợp với loại metric

### Ngưỡng cố định

Ngưỡng cố định phù hợp khi có giới hạn kỹ thuật hoặc cam kết rõ ràng, ví dụ disk còn dưới mức an toàn, latency vượt mục tiêu SLO hoặc queue age vượt deadline. Ưu điểm là dễ giải thích, kiểm thử và review. Hạn chế là không phản ánh tốt các chế độ tải khác nhau nếu baseline thay đổi mạnh.

Ngưỡng nên gắn với tác động hoặc giới hạn có ý nghĩa. Ví dụ, cảnh báo dung lượng đĩa nên cân nhắc tốc độ tăng và thời gian còn lại trước khi đầy, thay vì chỉ nhìn phần trăm sử dụng. Một volume 90% nhưng còn hàng trăm GB có thể khác đáng kể với volume 90% chỉ còn vài phút trước khi hết chỗ.

### Ngưỡng động và phát hiện bất thường

Ngưỡng động (dynamic threshold) hoặc anomaly detection so sánh giá trị hiện tại với baseline thay đổi theo thời gian hoặc ngữ cảnh. Cách này có thể hữu ích cho traffic, latency hoặc số lượng sự kiện có tính mùa vụ.

Tuy nhiên, một thuật toán phát hiện bất thường có thể tạo nhiều kết quả khi hành vi bình thường thay đổi, dữ liệu ít hoặc mô hình chưa được huấn luyện đủ. Bất thường chỉ là một đầu vào. Trước khi gửi page, cần xác định độ lệch đó có ảnh hưởng đến người dùng, có duy trì đủ lâu và có hành động phù hợp hay không.

Không nên dùng anomaly score như một nhãn severity tự động. Hãy kiểm tra false positive, false negative, độ trễ phát hiện và cách mô hình phản ứng với deploy, chiến dịch hoặc thay đổi traffic đã biết. Cần có cách quay về ngưỡng đơn giản nếu mô hình không đáng tin cậy.

### Tốc độ thay đổi và dự báo

Với metric tích lũy như dung lượng đĩa, backlog hoặc error budget, tốc độ thay đổi đôi khi hữu ích hơn giá trị tức thời. Nếu dung lượng còn 20% nhưng tăng 5% mỗi giờ, đội vận hành cần biết nguy cơ sắp đầy. Nếu dung lượng 90% nhưng không tăng và có kế hoạch mở rộng phù hợp, tình huống có thể ít khẩn cấp hơn.

Dự báo cần đủ dữ liệu và cần nêu rõ giả định. Không nên ngoại suy tuyến tính qua các chu kỳ batch hoặc mùa vụ nếu tốc độ tăng không ổn định. Dùng dự báo để tạo ticket hoặc cảnh báo sớm có thời hạn; nâng thành page khi thời gian còn lại ngắn và có hành động khẩn cấp rõ ràng.

## 7. Tránh cảnh báo nhấp nháy bằng hysteresis và điều kiện phục hồi

Một alert có thể liên tục chuyển giữa firing và resolved khi metric dao động quanh ngưỡng. Điều này tạo ra nhiều thông báo mở và đóng, dù vấn đề thực tế gần như không thay đổi.

**Hysteresis** dùng ngưỡng kích hoạt và ngưỡng phục hồi khác nhau để tạo vùng ổn định. Ví dụ, cảnh báo khi nhiệt độ vượt 80°C nhưng chỉ phục hồi khi giảm dưới 75°C. Với metric có nhiễu, khoảng cách giữa hai ngưỡng giúp tránh trạng thái bật tắt liên tục.

Các cách khác để ổn định trạng thái:

- Yêu cầu điều kiện duy trì trước khi firing.
- Dùng cửa sổ làm mượt hoặc rate phù hợp.
- Thiết lập điều kiện resolved rõ ràng.
- Chọn khoảng thời gian gửi lại thông báo hợp lý.
- Dùng grouping để gom các alert liên quan.

Hysteresis không nên trì hoãn việc nhận biết phục hồi thật sự quá lâu. Ngưỡng phục hồi cần hợp lý với cách metric hoạt động và SLO. Với cảnh báo dựa trên nhiều điều kiện, cần kiểm tra xem tất cả điều kiện phục hồi có thể trở về bình thường trong thực tế hay không.

## 8. Ví dụ: CPU tăng nhưng chưa cần page

Giả sử một dịch vụ checkout có CPU tăng lên 88% trong giờ cao điểm. Dashboard cho thấy traffic tăng tương ứng, p95 latency vẫn dưới mục tiêu, tỷ lệ giao dịch thành công ổn định và queue age không tăng. Đây là dấu hiệu hệ thống đang dùng thêm năng lực để đáp ứng nhu cầu; chưa có bằng chứng cho thấy người dùng bị ảnh hưởng. Một page chỉ dựa trên CPU có thể làm gián đoạn người trực không cần thiết.

Đội vận hành có thể theo dõi xu hướng CPU và dung lượng còn lại trên dashboard, đồng thời dùng một cảnh báo mức thấp nếu mức sử dụng cao kéo dài có thể dẫn đến thiếu năng lực. Nếu CPU tiếp tục cao, latency tăng vượt SLO, queue age vượt thời hạn và tỷ lệ thành công giảm, điều kiện đã khác: cần page tới đội sở hữu checkout.

Ví dụ Prometheus dưới đây minh họa cảnh báo p95 latency vượt 800 ms khi traffic đạt mức tối thiểu. Giá trị chỉ để minh họa; SLO, metric, nhãn và ngưỡng mẫu tối thiểu phải được xác định theo dịch vụ thực tế.

```yaml
groups:
  - name: checkout-user-impact
    rules:
      - alert: CheckoutLatencyDegraded
        expr: |
          (
            histogram_quantile(
              0.95,
              sum by (le) (
                rate(http_request_duration_seconds_bucket{
                  service="checkout"
                }[5m])
              )
            ) > 0.8
          )
          and
          (
            sum(rate(http_requests_total{
              service="checkout"
            }[5m])) > 5
          )
        for: 10m
        labels:
          severity: page
          service: checkout
          team: payments
        annotations:
          summary: "Checkout p95 latency vượt mục tiêu"
          description: "p95 đã vượt 800 ms trong 10 phút với traffic trên 5 request/giây."
          runbook_url: "https://runbooks.example/checkout/latency"
```

Điều kiện traffic ở ví dụ giúp tránh đánh giá percentile từ một số mẫu quá nhỏ, nhưng ngưỡng 5 request/giây có thể không phù hợp với dịch vụ khác. Nếu checkout có traffic bình thường thấp hơn, cần một cách đánh giá khác như cửa sổ dài hơn hoặc synthetic check. Ngoài ra, biểu thức không có chuỗi thời gian khi telemetry mất; cần một alert riêng cho scrape failure hoặc missing data.

Điểm quan trọng là cảnh báo được kích hoạt bởi trải nghiệm suy giảm có đủ mẫu và duy trì, còn CPU là tín hiệu hỗ trợ điều tra. Khi page đến, runbook có thể hướng dẫn kiểm tra CPU throttling, autoscaling, queue, dependency và thay đổi triển khai gần đây.

## 9. Thiết kế cảnh báo cho metric có nhiều chế độ bình thường

Một số metric có baseline khác nhau tùy thời điểm hoặc trạng thái hệ thống. Cần tránh áp dụng một ngưỡng duy nhất nếu nó gây nhiễu ở một chế độ và bỏ sót sự cố ở chế độ khác.

- **Traffic:** dùng baseline theo giờ hoặc theo lịch hoạt động, đồng thời phân biệt ngày có chiến dịch.
- **Latency:** phân tích theo endpoint hoặc loại thao tác; request đọc và ghi có đặc tính khác nhau.
- **CPU:** xem xét tải nền, số replica, CPU limit và hiện tượng throttling.
- **Queue:** theo dõi queue age và tốc độ tiêu thụ, không chỉ tổng số phần tử.
- **Disk:** kết hợp phần trăm sử dụng với tốc độ tăng và thời gian dự kiến còn lại.
- **Error rate:** kết hợp tỷ lệ với số lượng request và phân loại lỗi nghiệp vụ.

Khi deploy, bảo trì hoặc chạy batch job, có thể dùng lịch hoặc maintenance window để giảm thông báo dự kiến. Tuy nhiên, suppression cần có thời hạn, chủ sở hữu và phạm vi cụ thể. Không nên tắt toàn bộ cảnh báo dịch vụ trong một khoảng dài chỉ vì một tác vụ bảo trì; các cảnh báo về mất hoàn toàn khả năng phục vụ hoặc nguy cơ dữ liệu vẫn có thể cần hoạt động.

## 10. Kiểm tra chất lượng cảnh báo và điều chỉnh sau vận hành

Một rule chỉ thực sự tốt sau khi quan sát được hành vi của nó trong điều kiện thực tế. Theo dõi:

- **False positive:** cảnh báo firing nhưng không có ảnh hưởng hay hành động cần thiết.
- **False negative:** có sự cố nhưng không có cảnh báo phù hợp.
- **Detection delay:** thời gian từ lúc ảnh hưởng bắt đầu đến lúc thông báo được phát.
- **Alert flapping:** cảnh báo liên tục firing và resolved.
- **Actionability:** người trực có biết phải làm gì và có thể thực hiện được không?
- **Noise rate:** số thông báo không cần hành động so với tổng số thông báo.

Sau mỗi sự cố, hãy đối chiếu timeline với dữ liệu metrics, logs, traces và phản hồi của người dùng. Nếu cảnh báo đến quá sớm khi chỉ có biến động bình thường, hãy xem lại baseline, số mẫu, thời gian duy trì và mức độ. Nếu đến quá muộn, giảm thời gian chờ hoặc chọn tín hiệu nhạy hơn với ảnh hưởng. Nếu cảnh báo không dẫn đến hành động, hãy sửa nội dung, định tuyến hoặc chuyển nó thành thông tin theo dõi phù hợp hơn.

Một checklist review ngắn:

- Metric có định nghĩa và nguồn dữ liệu đáng tin cậy không?
- Ngưỡng có gắn với SLO, giới hạn kỹ thuật hoặc hành động cụ thể không?
- Đã xem xét mùa vụ, lưu lượng thấp và số mẫu tối thiểu chưa?
- Điều kiện có yêu cầu duy trì phù hợp với tốc độ tác động không?
- Có phân biệt missing data với trạng thái bình thường không?
- Có cách phục hồi ổn định để tránh alert flapping không?
- Thông báo có chủ sở hữu, mức độ và runbook không?
- Đã thử cả trường hợp bình thường, bất thường và sự cố thực sự chưa?

Tránh cảnh báo chỉ vì một số đo thay đổi là cách bảo vệ sự chú ý của người trực và giữ độ tin cậy cho hệ thống cảnh báo. Khi biến động được hiểu trong bối cảnh, ngưỡng gắn với ảnh hưởng, điều kiện được kiểm tra qua thời gian và thông báo luôn dẫn tới hành động rõ ràng, đội ngũ có thể tập trung vào những vấn đề thực sự đe dọa người dùng và SLO.
