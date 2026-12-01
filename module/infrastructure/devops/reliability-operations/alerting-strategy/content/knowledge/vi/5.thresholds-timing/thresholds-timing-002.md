# Phân biệt ngưỡng tuyệt đối, tỷ lệ và tốc độ thay đổi

Một ngưỡng cảnh báo tốt giúp đội vận hành nhận ra lúc nào một tín hiệu đã trở nên đáng quan tâm và cần hành động. Có nhiều cách đặt ngưỡng: so sánh giá trị với một con số cố định, so sánh tỷ lệ giữa hai đại lượng, hoặc theo dõi tốc độ mà một đại lượng đang thay đổi. Mỗi cách trả lời một câu hỏi khác nhau và phù hợp với những loại rủi ro khác nhau.

Trong chiến lược cảnh báo vận hành DEVOPS_ALERTING_STRATEGY, lựa chọn đúng kiểu ngưỡng giúp cảnh báo bám sát sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Một ngưỡng CPU tuyệt đối có thể phát hiện tài nguyên gần cạn. Một tỷ lệ lỗi có thể phản ánh chất lượng yêu cầu. Một tốc độ tăng backlog có thể cảnh báo rằng hàng đợi sắp vượt năng lực xử lý. Thời gian đánh giá và thời gian duy trì điều kiện quyết định tín hiệu nào đủ bền để đánh thức người trực.

Sau bài học này, bạn có thể:

- Phân biệt ngưỡng tuyệt đối, ngưỡng tỷ lệ và ngưỡng tốc độ thay đổi.
- Chọn kiểu ngưỡng phù hợp với metric, đơn vị và rủi ro cần phát hiện.
- Tính tỷ lệ đúng cách, kể cả khi lưu lượng thấp hoặc mẫu số bằng không.
- Dùng PromQL để biểu diễn điều kiện theo giá trị, tỷ lệ và độ dốc.
- Chọn cửa sổ truy vấn, thời gian duy trì và điều kiện phục hồi để giảm cảnh báo nhiễu.
- Kết hợp nhiều kiểu ngưỡng để phát hiện sự cố sớm mà vẫn giữ cảnh báo có thể hành động.

## 1. Ba cách đặt ngưỡng, ba câu hỏi khác nhau

Ba kiểu ngưỡng có thể được tóm tắt như sau:

| Kiểu ngưỡng | Câu hỏi | Ví dụ |
|---|---|---|
| Tuyệt đối (absolute) | Giá trị hiện tại đã vượt giới hạn cụ thể chưa? | Dung lượng trống dưới 10 GB |
| Tỷ lệ (ratio) | Một đại lượng chiếm bao nhiêu so với tổng hoặc giới hạn liên quan? | Tỷ lệ yêu cầu 5xx vượt 3% |
| Tốc độ thay đổi (rate of change) | Đại lượng đang tăng, giảm hoặc tiến tới giới hạn nhanh đến mức nào? | Backlog tăng hơn 20 message mỗi giây |

Không có kiểu ngưỡng nào luôn tốt nhất. Một dịch vụ có thể cần cả ba:

- Ngưỡng tuyệt đối phát hiện ổ đĩa sắp hết dung lượng.
- Ngưỡng tỷ lệ phát hiện chất lượng yêu cầu suy giảm dù lưu lượng thay đổi.
- Ngưỡng tốc độ thay đổi phát hiện backlog đang tăng nhanh trước khi chạm giới hạn.

Hãy bắt đầu bằng rủi ro cần phát hiện và hành động mà người trực cần thực hiện. Sau đó mới chọn metric, công thức, cửa sổ và giá trị ngưỡng.

## 2. Ngưỡng tuyệt đối: so sánh với một giới hạn cụ thể

Ngưỡng tuyệt đối so sánh giá trị metric với một con số được định nghĩa trước. Điều kiện có thể là lớn hơn, lớn hơn hoặc bằng, nhỏ hơn, hoặc nhỏ hơn hoặc bằng.

Ví dụ:

- Dung lượng filesystem còn trống dưới 10 GB.
- Độ sâu hàng đợi vượt 20.000 message.
- Số connection đang sử dụng đạt 450.
- Độ trễ p95 vượt 800 ms.
- Nhiệt độ thiết bị vượt giới hạn vận hành do nhà sản xuất quy định.

Một truy vấn Prometheus minh họa cho dung lượng filesystem còn trống:

    node_filesystem_avail_bytes{
      mountpoint="/var/lib/app",
      fstype!~"tmpfs|overlay"
    } < 10 * 1024 * 1024 * 1024

Điều kiện này so sánh số byte còn khả dụng với 10 GiB. Cần xác định đúng filesystem và loại trừ các mount ảo hoặc tạm thời không liên quan. Trên một hệ thống có nhiều volume, có thể nhóm theo instance và device để định tuyến cảnh báo tới đúng chủ sở hữu.

### Khi nào ngưỡng tuyệt đối phù hợp?

Ngưỡng tuyệt đối phù hợp khi bản thân giá trị có giới hạn vận hành rõ ràng:

- Dung lượng còn lại không được thấp hơn mức tối thiểu để ghi log hoặc tạo file tạm.
- Số worker đang hoạt động không được thấp hơn số tối thiểu để xử lý công việc.
- Độ sâu queue không được vượt giới hạn bộ nhớ hoặc giới hạn được cấu hình.
- Số connection phải còn đủ để phục vụ tải đỉnh dự kiến.
- Một SLI có giới hạn cụ thể đã được thống nhất, ví dụ p95 không vượt 500 ms.

Ngưỡng tuyệt đối dễ giải thích: giá trị hiện tại là bao nhiêu, giới hạn là bao nhiêu và còn bao nhiêu dư địa. Đây là lựa chọn tốt khi giới hạn xuất phát từ dung lượng vật lý, quota, cấu hình hoặc cam kết rõ ràng.

### Hạn chế của ngưỡng tuyệt đối

Một con số cố định có thể không phù hợp với mọi instance hoặc mọi thời điểm:

- 10 GB trống có thể đủ cho một volume 20 GB nhưng quá ít cho volume 10 TB.
- 90% CPU có thể bình thường với một tác vụ batch ngắn nhưng nguy hiểm với API có độ trễ nhạy cảm.
- Queue 5.000 message có thể bình thường với worker xử lý nhanh, nhưng đáng lo với worker chậm và message có thời hạn.
- Một độ trễ cố định có thể bỏ qua sự khác biệt giữa endpoint tương tác và tác vụ nền.

Khi năng lực hoặc workload khác nhau, hãy chuẩn hóa ngưỡng theo từng nhóm tài nguyên hoặc dùng tỷ lệ so với capacity. Không gom nhiều đối tượng có đặc tính khác nhau vào một ngưỡng chỉ vì chúng cùng tên metric.

## 3. Ngưỡng tỷ lệ: đặt giá trị trong ngữ cảnh

Ngưỡng tỷ lệ so sánh một đại lượng với tổng, mẫu số hoặc năng lực liên quan. Công thức phổ biến là:

\[
\text{Tỷ lệ}=\frac{\text{Tử số}}{\text{Mẫu số}}\times 100\%
\]

Ví dụ:

- Tỷ lệ yêu cầu thất bại trên tổng yêu cầu.
- Tỷ lệ CPU bận trên tổng thời gian CPU.
- Tỷ lệ memory đang sử dụng so với giới hạn container.
- Tỷ lệ connection đang dùng so với pool capacity.
- Tỷ lệ dung lượng đĩa đã dùng so với tổng dung lượng.

Tỷ lệ thường giúp so sánh các đối tượng có quy mô khác nhau. 5 GB trống có ý nghĩa khác nhau với volume 10 GB và volume 10 TB; tỷ lệ dung lượng đã dùng cho biết mỗi volume đang gần đầy đến mức nào.

### Tỷ lệ lỗi yêu cầu

Với API, một tỷ lệ lỗi có thể được tính từ tốc độ yêu cầu lỗi chia cho tốc độ tổng yêu cầu:

    (
      sum by (service) (
        rate(http_server_requests_total{
          service="checkout",
          status=~"5.."
        }[5m])
      )
      /
      sum by (service) (
        rate(http_server_requests_total{
          service="checkout"
        }[5m])
      )
    ) > 0.03

Biểu thức minh họa phát hiện tỷ lệ 5xx vượt 3% trong cửa sổ 5 phút. Tên metric và nhãn status phụ thuộc instrumentation của ứng dụng. Phải xác định rõ những phản hồi nào được tính là lỗi theo hợp đồng dịch vụ; không phải mọi phản hồi 4xx đều là lỗi vận hành.

Một tỷ lệ cao từ rất ít yêu cầu có thể không đại diện cho ảnh hưởng đáng kể. Ví dụ, một request lỗi trong một request tạo ra tỷ lệ lỗi 100%, nhưng chỉ có một người dùng bị ảnh hưởng. Ngược lại, tỷ lệ lỗi 1% ở dịch vụ xử lý hàng triệu request mỗi phút có thể là một sự cố nghiêm trọng.

Vì vậy, có thể kết hợp tỷ lệ lỗi với điều kiện lưu lượng tối thiểu:

    (
      (
        sum by (service) (
          rate(http_server_requests_total{
            service="checkout",
            status=~"5.."
          }[5m])
        )
        /
        sum by (service) (
          rate(http_server_requests_total{service="checkout"}[5m])
        )
      ) > 0.03
    )
    and on (service)
    sum by (service) (
      rate(http_server_requests_total{service="checkout"}[5m])
    ) > 5

Trong ví dụ, cảnh báo chỉ xét tỷ lệ 5xx vượt 3% khi tốc độ yêu cầu lớn hơn 5 request mỗi giây. Ngưỡng lưu lượng tối thiểu phải phù hợp với dịch vụ; một API ít lưu lượng hoặc một công việc chạy theo lịch có thể cần cách đánh giá khác.

### Tỷ lệ phần trăm và điểm phần trăm

Cần phân biệt phần trăm với điểm phần trăm:

- Tỷ lệ lỗi tăng từ 1% lên 2% là tăng 1 điểm phần trăm.
- Mức tăng tương đối là 100%, vì tỷ lệ mới gấp đôi tỷ lệ cũ.

Sự khác biệt này quan trọng khi mô tả tốc độ thay đổi hoặc so sánh với baseline. Câu “error rate tăng 1%” có thể mơ hồ: tăng thêm một điểm phần trăm hay tăng tương đối 1% so với trước đó? Cảnh báo và dashboard nên hiển thị cách tính rõ ràng.

### Mẫu số bằng không và lưu lượng thấp

Nếu mẫu số bằng 0, tỷ lệ không xác định. Không được tự động xem trường hợp này là 0% lỗi hoặc dịch vụ khỏe mạnh. Cần phân biệt ít nhất ba trạng thái:

1. Có lưu lượng và tỷ lệ lỗi thấp.
2. Không có lưu lượng theo đúng kỳ vọng.
3. Không có dữ liệu vì scrape, exporter hoặc pipeline telemetry gặp lỗi.

Với dịch vụ cần nhận yêu cầu liên tục, trạng thái không có lưu lượng có thể cần một cảnh báo riêng. Với batch job chỉ chạy theo lịch, không có request trong phần lớn thời gian là bình thường; hãy giám sát việc job bắt đầu và hoàn thành đúng lịch.

## 4. Ngưỡng tốc độ thay đổi: phát hiện xu hướng trước khi chạm giới hạn

Ngưỡng tốc độ thay đổi quan tâm đến hướng và tốc độ biến động của metric theo thời gian. Thay vì hỏi “queue hiện có bao nhiêu message?”, nó hỏi “queue đang tăng bao nhiêu message mỗi giây?”. Thay vì chỉ nhìn dung lượng đã dùng, nó hỏi “dung lượng đang bị tiêu thụ nhanh đến mức nào?”.

Một dạng đơn giản là độ dốc:

\[
\text{Tốc độ thay đổi}=\frac{\Delta \text{Giá trị}}{\Delta \text{Thời gian}}
\]

Ví dụ, backlog tăng từ 2.000 lên 5.000 message trong 60 giây:

\[
\frac{5.000-2.000}{60}=50\text{ message/giây}
\]

Nếu tốc độ xử lý không tăng tương ứng, queue có thể sớm vượt giới hạn. Ngưỡng tốc độ thay đổi cho phép đội trực phát hiện xu hướng trước khi ngưỡng tuyệt đối bị chạm.

### Dùng đúng hàm theo loại metric

Với counter tăng liên tục như tổng số request hoặc tổng số lỗi, dùng rate() để tính tốc độ tăng trung bình trong cửa sổ:

    sum by (service) (
      rate(http_server_requests_total{service="checkout"}[5m])
    )

Với gauge thể hiện trạng thái hiện tại như queue depth, có thể dùng deriv() để ước lượng độ dốc:

    deriv(queue_depth{queue="orders"}[10m]) > 20

Trong ví dụ, điều kiện phát hiện queue depth đang tăng nhanh hơn 20 message mỗi giây theo độ dốc ước lượng trên cửa sổ 10 phút. Đơn vị của kết quả là đơn vị metric trên giây. Hãy xác nhận metric queue_depth là gauge và có dữ liệu đủ đều trước khi dùng deriv().

Không dùng deriv() cho counter tích lũy như requests_total. Counter có thể reset khi tiến trình khởi động lại; rate() được thiết kế để xử lý các lần reset counter trong cửa sổ. Ngược lại, rate() không phù hợp để tính độ dốc cho một gauge biểu diễn giá trị hiện tại.

### Tốc độ tăng tương đối

Đôi khi mức tăng tương đối so với baseline hữu ích hơn độ dốc tuyệt đối. Ví dụ, số lỗi tăng từ 1 lên 10 mỗi giây là tăng gấp 10, nhưng từ 10.000 lên 10.009 mỗi giây gần như không đáng kể so với tổng lưu lượng.

Có thể so sánh trung bình hiện tại với trung bình của một khoảng trước đó:

    (
      avg_over_time(queue_depth{queue="orders"}[5m])
      /
      clamp_min(
        avg_over_time(queue_depth{queue="orders"}[5m] offset 1h),
        1
      )
    ) > 1.5

Điều kiện này phát hiện mức trung bình 5 phút hiện tại lớn hơn 1,5 lần mức trung bình của cửa sổ 5 phút cách đây một giờ. clamp_min() giúp tránh chia cho 0 khi baseline bằng 0; tuy nhiên, nó không thay thế việc hiểu ý nghĩa của baseline. Nếu queue bình thường bằng 0, một thay đổi nhỏ có thể tạo ra tỷ lệ tăng rất lớn. Hãy kết hợp với ngưỡng tuyệt đối hoặc ngưỡng tốc độ tăng tối thiểu.

### Dự đoán thời gian đến giới hạn

Khi biết giá trị hiện tại, giới hạn và tốc độ thay đổi, có thể ước tính thời gian còn lại trước khi chạm giới hạn:

\[
\text{Thời gian đến giới hạn}=
\frac{\text{Giới hạn}-\text{Giá trị hiện tại}}
{\text{Tốc độ tăng}}
\]

Ví dụ, volume còn 30 GB, giới hạn vận hành là 5 GB và đang tăng dung lượng sử dụng 1 GB mỗi giờ. Thời gian ước tính đến giới hạn là 25 giờ nếu tốc độ tăng giữ nguyên.

Ước tính này hữu ích để lên kế hoạch dọn dẹp hoặc mở rộng dung lượng. Nó chỉ đáng tin trong khoảng thời gian mà tốc độ tăng tương đối ổn định. Một đợt log burst hoặc batch job có thể làm tốc độ thay đổi mạnh; hãy hiển thị giả định và cập nhật ước tính theo dữ liệu mới.

## 5. Chọn kiểu ngưỡng theo rủi ro

| Rủi ro cần phát hiện | Kiểu ngưỡng thường phù hợp | Tín hiệu bổ sung |
|---|---|---|
| Dung lượng filesystem sắp hết | Tuyệt đối: số byte còn lại | Tỷ lệ đã dùng và tốc độ tăng dung lượng |
| API có tỷ lệ lỗi tăng | Tỷ lệ lỗi | Request rate tối thiểu và SLO |
| CPU gần hết năng lực | Tỷ lệ CPU bận hoặc quota đã dùng | Run queue, throttling, latency |
| Queue sắp tràn | Tuyệt đối: backlog so với giới hạn | Tốc độ tăng backlog và tốc độ xử lý |
| Số connection gần chạm pool limit | Tuyệt đối hoặc tỷ lệ sử dụng pool | Waiter, acquire timeout và tốc độ tăng connection |
| Dịch vụ suy giảm nhanh sau triển khai | Tốc độ thay đổi so với baseline | Error ratio, latency và mốc triển khai |
| SLO đang bị tiêu thụ nhanh | Burn rate so với error budget | Nhiều cửa sổ thời gian và mức ảnh hưởng người dùng |

Một quy tắc hữu ích là dùng ngưỡng tuyệt đối cho giới hạn cứng, tỷ lệ cho chất lượng hoặc mức sử dụng tương đối, và tốc độ thay đổi cho xu hướng. Nếu rủi ro cần nhiều góc nhìn, hãy kết hợp điều kiện để tăng độ tin cậy của tín hiệu.

Ví dụ, cảnh báo queue có thể chỉ page khi backlog vừa vượt mức đáng kể vừa tăng liên tục:

    queue_depth{queue="orders"} > 10000
    and
    deriv(queue_depth{queue="orders"}[10m]) > 20

Điều kiện đầu xác nhận lượng công việc tồn đã lớn; điều kiện thứ hai xác nhận backlog vẫn đang tăng nhanh. Nếu queue đã lớn nhưng đang giảm đều, đội trực có thể chỉ cần theo dõi. Nếu queue đang tăng nhanh nhưng còn rất nhỏ, có thể gửi cảnh báo mức thấp hoặc theo dõi xu hướng.

## 6. Chọn cửa sổ thời gian và thời gian duy trì

Ngưỡng chỉ có ý nghĩa khi biết dữ liệu được đánh giá trong khoảng nào và điều kiện phải kéo dài bao lâu. Cần phân biệt các khái niệm:

- **Evaluation interval:** tần suất hệ thống đánh giá rule, ví dụ mỗi 30 giây.
- **Range window:** khoảng dữ liệu dùng để tính metric, ví dụ rate trong 5 phút.
- **Pending duration:** thời gian điều kiện phải liên tục đúng trước khi alert chuyển sang firing; trong Prometheus thường cấu hình bằng for.
- **Recovery behavior:** cách hệ thống xác nhận điều kiện đã hết và xử lý thông báo resolved.
- **Notification timing:** thời điểm và tần suất gửi thông báo sau khi alert được chuyển tới hệ thống định tuyến.

Các khoảng thời gian này giải quyết những vấn đề khác nhau. Range window làm mượt dữ liệu. Evaluation interval quyết định độ thường xuyên kiểm tra. Pending duration lọc các vi phạm ngắn. Notification timing kiểm soát việc gửi thông báo và nhắc lại.

### Cửa sổ ngắn và cửa sổ dài

Cửa sổ ngắn phát hiện thay đổi nhanh nhưng dễ phản ứng với nhiễu. Cửa sổ dài ổn định hơn nhưng có thể làm chậm phát hiện.

| Cửa sổ | Ưu điểm | Hạn chế | Dùng khi |
|---|---|---|---|
| Ngắn, ví dụ 1–5 phút | Phát hiện sự cố nhanh | Dễ dao động, nhạy với ít mẫu | Sự cố ảnh hưởng ngay và có nhiều dữ liệu |
| Trung bình, ví dụ 5–15 phút | Cân bằng tốc độ và ổn định | Có thể làm trễ sự cố rất ngắn | Cảnh báo vận hành phổ biến |
| Dài, ví dụ 30–60 phút | Nhận biết suy giảm kéo dài | Có thể bỏ lỡ spike ngắn hoặc phát hiện chậm | Xu hướng, ticket và xác nhận mức độ kéo dài |

Độ dài cửa sổ phải tương xứng với lưu lượng và độ phân giải metric. Một API có hàng nghìn request mỗi giây có đủ mẫu để đánh giá tỷ lệ lỗi trong vài phút. Một dịch vụ chỉ nhận vài request mỗi giờ cần cửa sổ dài hơn hoặc tín hiệu synthetic riêng.

### Pending duration và chống dao động

Pending duration yêu cầu điều kiện tiếp tục đúng trong một khoảng thời gian trước khi cảnh báo chuyển sang firing. Ví dụ:

    groups:
      - name: service-thresholds
        rules:
          - alert: CheckoutHighLatency
            expr: |
              histogram_quantile(
                0.95,
                sum by (le, service) (
                  rate(http_server_request_duration_seconds_bucket{
                    service="checkout"
                  }[5m])
                )
              ) > 0.8
            for: 5m
            labels:
              severity: page
              team: checkout-oncall
            annotations:
              summary: Checkout p95 latency is above the threshold
              description: Verify request volume, affected routes and dependencies.

Ví dụ minh họa cảnh báo khi p95 vượt 0,8 giây trong cửa sổ 5 phút và duy trì điều kiện thêm 5 phút. Tổng thời gian phát hiện thực tế còn phụ thuộc evaluation interval, thời điểm vi phạm bắt đầu và cách metric được thu thập. Nếu cửa sổ 5 phút đã làm mượt tín hiệu, thêm pending duration quá dài có thể khiến cảnh báo đến muộn.

Pending duration không thay thế hysteresis. Hysteresis dùng điều kiện kích hoạt và điều kiện phục hồi khác nhau để tránh trạng thái bật/tắt liên tục khi metric dao động quanh một ngưỡng. Ví dụ, cảnh báo bật khi dung lượng trống dưới 10 GB và chỉ phục hồi khi dung lượng trống vượt 12 GB. Khoảng chênh này tạo vùng ổn định.

### Multi-window: xác nhận cả tốc độ và mức độ kéo dài

Với sự cố có thể gây ảnh hưởng người dùng, có thể yêu cầu điều kiện cùng đúng trên cửa sổ ngắn và dài. Ví dụ, error ratio vượt ngưỡng trong 1 giờ và vẫn vượt ngưỡng trong 5 phút gần nhất. Cửa sổ dài xác nhận mức suy giảm đáng kể; cửa sổ ngắn xác nhận tình trạng vẫn đang xảy ra.

Cách kết hợp này hữu ích với burn rate SLO và các tỷ lệ lỗi. Tuy nhiên, không nên thêm quá nhiều cửa sổ và điều kiện mà không có giả thuyết rõ ràng. Mỗi điều kiện bổ sung cần làm tăng độ tin cậy hoặc giúp phân biệt loại sự cố cụ thể.

## 7. Hysteresis và ngưỡng phục hồi

Nếu dùng cùng một ngưỡng cho cả kích hoạt và phục hồi, metric dao động quanh giới hạn có thể khiến cảnh báo liên tục firing và resolved. Hysteresis đặt hai mức khác nhau:

- Ngưỡng kích hoạt: điều kiện đủ nghiêm trọng để bắt đầu cảnh báo.
- Ngưỡng phục hồi: điều kiện phải tốt hơn một mức nhất định mới được xem là đã ổn định.

Ví dụ với nhiệt độ thiết bị:

- Kích hoạt khi nhiệt độ lớn hơn 80°C.
- Phục hồi khi nhiệt độ giảm dưới 75°C.

Ví dụ với dung lượng:

- Kích hoạt khi dung lượng trống nhỏ hơn 10 GB.
- Phục hồi khi dung lượng trống lớn hơn 12 GB.

Khoảng cách giữa hai ngưỡng nên dựa trên độ nhiễu của metric, tốc độ biến động và rủi ro. Khoảng quá nhỏ không lọc được dao động; khoảng quá lớn khiến cảnh báo kéo dài dù vấn đề đã được xử lý.

Với Prometheus, điều kiện alert thường tự chuyển về inactive khi biểu thức không còn trả về chuỗi thời gian tương ứng. Có thể thiết kế biểu thức hoặc logic bên ngoài để tạo vùng phục hồi; cũng cần hiểu hành vi keep_firing_for nếu phiên bản Prometheus đang dùng hỗ trợ. Không nên giả định mọi hệ thống cảnh báo đều triển khai hysteresis giống nhau.

## 8. Xây dựng ngưỡng từ dữ liệu thực tế

Không nên chọn ngưỡng chỉ vì một con số phổ biến trên Internet. Một ngưỡng phù hợp cần dựa trên:

1. **Mục tiêu dịch vụ:** SLO, SLA liên quan và hành trình người dùng quan trọng.
2. **Giới hạn kỹ thuật:** capacity, quota, timeout, connection pool, giới hạn thiết bị và headroom cần thiết.
3. **Baseline:** hành vi bình thường theo giờ, ngày, mùa vụ và loại workload.
4. **Khả năng khắc phục:** đội trực cần bao lâu để nhận tín hiệu và hành động.
5. **Chi phí của cảnh báo sai:** số lần đánh thức không cần thiết và nguy cơ bỏ qua cảnh báo thật.
6. **Dữ liệu kiểm thử:** tải mô phỏng, diễn tập sự cố và các đợt tăng tải đã quan sát.

Một quy trình thực hành:

- Thu thập dữ liệu trong nhiều chu kỳ vận hành đại diện.
- Phân loại các giai đoạn bình thường, tải cao có kế hoạch và sự cố thực tế.
- Xác định mức mà dịch vụ bắt đầu suy giảm, chẳng hạn latency tăng nhanh hoặc queue không còn giảm.
- Chọn ngưỡng ban đầu có đủ headroom để hành động trước khi đạt giới hạn cứng.
- Chạy cảnh báo ở chế độ quan sát hoặc gửi vào kênh thử để đo tần suất và độ trễ phát hiện.
- Điều chỉnh cửa sổ, pending duration và ngưỡng phục hồi dựa trên bằng chứng.
- Kiểm tra lại sau thay đổi năng lực, traffic pattern hoặc SLO.

Baseline không phải lúc nào cũng là một giá trị cố định. Một dịch vụ có thể có tải ngày và đêm khác nhau. Nếu dùng ngưỡng động theo mùa vụ hoặc theo cùng giờ của ngày trước, cần bảo đảm mô hình baseline không học theo sự cố kéo dài và không làm bình thường hóa một tình trạng suy giảm.

## 9. Ghép nhiều kiểu ngưỡng mà vẫn giữ cảnh báo dễ hiểu

Một rule có thể kết hợp nhiều điều kiện, nhưng người trực cần hiểu vì sao alert kích hoạt. Mỗi điều kiện nên có mục đích rõ ràng:

- Điều kiện chính xác nhận rủi ro.
- Điều kiện bổ sung loại bỏ trường hợp ít ảnh hưởng.
- Điều kiện xu hướng xác nhận tình trạng đang xấu đi.
- Điều kiện thời gian loại bỏ dao động ngắn.

Ví dụ cho API:

- Tỷ lệ 5xx vượt 3%.
- Tốc độ request lớn hơn một mức tối thiểu.
- Điều kiện kéo dài 5 phút.
- Có thể bổ sung burn rate SLO để xác định mức độ nghiêm trọng.

Ví dụ cho filesystem:

- Dung lượng trống dưới 10 GB.
- Hoặc tỷ lệ đã dùng trên 90% đối với volume đủ lớn.
- Tốc độ tăng dung lượng cho thấy sẽ chạm ngưỡng tối thiểu trong vòng 2 giờ.
- Ticket hoặc page tùy theo thời gian còn lại và khả năng tự động mở rộng.

Tránh tạo một biểu thức dài khó giải thích. Nếu các điều kiện đại diện cho các loại rủi ro khác nhau, hãy tạo các alert riêng với tên, severity và runbook phù hợp. Một alert duy nhất với nhiều nguyên nhân có thể khiến người nhận không biết phải bắt đầu điều tra từ đâu.

## 10. Kiểm thử ngưỡng và thời gian

Trước khi đưa rule vào trực ca, hãy kiểm thử cả thời điểm kích hoạt và phục hồi:

| Trường hợp | Cách kiểm tra | Kết quả mong đợi |
|---|---|---|
| Giá trị ngay dưới ngưỡng | Dùng dữ liệu thử dưới giới hạn | Alert không kích hoạt |
| Giá trị vượt ngưỡng trong thời gian ngắn | Tạo spike ngắn hơn pending duration | Alert không page nếu chính sách yêu cầu duy trì |
| Giá trị vượt ngưỡng kéo dài | Giữ điều kiện đúng lâu hơn pending duration | Alert chuyển sang firing đúng thời điểm |
| Tỷ lệ với lưu lượng thấp | Tạo vài request và một lỗi | Điều kiện volume guard ngăn cảnh báo tỷ lệ gây nhiễu |
| Mẫu số bằng không | Dừng lưu lượng thử hoặc mô phỏng thiếu dữ liệu | No traffic và telemetry failure được phân biệt |
| Tốc độ thay đổi tăng nhưng giá trị còn nhỏ | Tạo xu hướng tăng từ baseline thấp | Cảnh báo mức thấp hoặc cảnh báo xu hướng theo chính sách |
| Giá trị lớn nhưng đang giảm | Tạo backlog lớn rồi cho worker xử lý nhanh | Điều kiện xu hướng không tiếp tục page nếu rủi ro đã giảm |
| Phục hồi quanh ngưỡng | Làm metric dao động trong vùng hysteresis | Alert không bật/tắt liên tục |
| Dữ liệu ngừng cập nhật | Tạm ngắt scrape trong môi trường thử | Hệ thống báo mất dữ liệu theo chính sách |
| Định tuyến và runbook | Kích hoạt alert thử và theo dõi receiver | Đúng đội nhận được nội dung có hành động và hướng dẫn |

Dùng môi trường thử hoặc dữ liệu mô phỏng có giới hạn. Không gây cạn tài nguyên hay tạo lỗi có chủ đích trên production chỉ để kiểm tra ngưỡng.

## 11. Những sai lầm thường gặp

- **Dùng ngưỡng tuyệt đối cho hệ thống có capacity khác nhau.** Một giá trị giống nhau có thể an toàn với instance lớn nhưng nguy hiểm với instance nhỏ.
- **Dùng tỷ lệ mà không xem mẫu số.** Một lỗi trong một request tạo ra tỷ lệ 100%; hãy xem cùng volume và mức ảnh hưởng.
- **Nhầm phần trăm với điểm phần trăm.** Cần ghi rõ tỷ lệ thay đổi tương đối hay chênh lệch tuyệt đối.
- **Dùng tốc độ thay đổi trên sai loại metric.** Counter cần rate hoặc increase; gauge mới phù hợp với deriv trong trường hợp thích hợp.
- **Cảnh báo xu hướng từ baseline bằng không.** Tỷ lệ tăng có thể vô hạn hoặc rất lớn dù giá trị tuyệt đối không đáng kể.
- **Cửa sổ quá ngắn.** Metric ít mẫu hoặc nhiều nhiễu có thể gây page liên tục.
- **Cửa sổ hoặc pending duration quá dài.** Cảnh báo đến sau khi người dùng đã chịu ảnh hưởng đáng kể.
- **Không có ngưỡng phục hồi.** Alert dao động quanh một giới hạn và tạo nhiều thông báo.
- **Gộp nhiều nguyên nhân vào một rule khó hiểu.** Người trực không biết điều kiện nào kích hoạt và phải kiểm tra gì.
- **Không kiểm thử no data.** Mất telemetry có thể bị diễn giải nhầm thành không có lỗi.
- **Không hiệu chỉnh sau thay đổi hệ thống.** Capacity, lưu lượng, SLO và hành vi ứng dụng thay đổi theo thời gian.

## 12. Tự kiểm tra

1. Khi nào nên dùng ngưỡng tuyệt đối thay vì tỷ lệ?
2. Vì sao tỷ lệ 100% lỗi từ một request không nhất thiết cần page?
3. Phân biệt tăng 2 điểm phần trăm với tăng tương đối 2% như thế nào?
4. Vì sao dùng rate() cho counter và deriv() cho gauge?
5. Một queue depth đang ở mức 2.000 nhưng tăng 100 message mỗi giây. Vì sao tốc độ thay đổi có thể hữu ích hơn ngưỡng tuyệt đối?
6. Range window, evaluation interval và pending duration khác nhau ở điểm nào?
7. Hysteresis giải quyết vấn đề gì khi metric dao động quanh ngưỡng?
8. Cần kiểm thử những trạng thái nào trước khi bật cảnh báo trực ca?

**Gợi ý trả lời:** Ngưỡng tuyệt đối phù hợp với giới hạn cứng và đơn vị có ý nghĩa trực tiếp; tỷ lệ phù hợp khi cần so sánh với tổng hoặc capacity nhưng phải xét mẫu số. Tỷ lệ lỗi 100% từ một request có thể có ảnh hưởng nhỏ nên cần điều kiện volume hoặc phạm vi người dùng. Tăng 2 điểm phần trăm là chênh lệch trực tiếp giữa hai tỷ lệ; tăng tương đối 2% là thay đổi so với giá trị ban đầu. Counter tích lũy cần rate hoặc increase; gauge thể hiện giá trị hiện tại có thể dùng deriv để ước lượng độ dốc. Queue đang tăng nhanh báo hiệu có thể sớm chạm giới hạn dù giá trị hiện tại chưa lớn. Range window là dữ liệu dùng tính metric, evaluation interval là tần suất đánh giá rule, pending duration là thời gian điều kiện phải đúng trước khi firing. Hysteresis tạo khoảng cách giữa ngưỡng kích hoạt và phục hồi. Cần thử ngưỡng, thời gian duy trì, lưu lượng thấp, no data, xu hướng tăng/giảm, phục hồi và định tuyến.

Ngưỡng tuyệt đối, tỷ lệ và tốc độ thay đổi bổ sung cho nhau. Khi chọn đúng theo rủi ro, đặt cửa sổ và thời gian duy trì phù hợp, kiểm tra điều kiện phục hồi và xác minh đường truyền cảnh báo, đội vận hành có thể phát hiện sự cố đủ sớm mà vẫn giữ tín hiệu rõ ràng và có thể hành động.
