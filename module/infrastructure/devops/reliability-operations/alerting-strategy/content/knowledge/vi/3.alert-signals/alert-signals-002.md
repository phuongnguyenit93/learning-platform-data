# Bốn tín hiệu chính: độ trễ, lưu lượng, lỗi và mức bão hòa

Muốn biết một dịch vụ có đang khỏe hay không, đội vận hành cần quan sát những tín hiệu phản ánh cả trải nghiệm người dùng lẫn khả năng phục vụ của hệ thống. Một cách tiếp cận phổ biến là theo dõi bốn tín hiệu chính (Four Golden Signals): **độ trễ (latency), lưu lượng (traffic), lỗi (errors) và mức bão hòa (saturation)**.

Với `DEVOPS_ALERTING_STRATEGY`, bốn tín hiệu này là nền tảng để thiết kế cảnh báo có thể hành động. Chúng giúp trả lời bốn câu hỏi khác nhau:

- Dịch vụ phản hồi nhanh hay chậm?
- Dịch vụ đang xử lý bao nhiêu công việc?
- Có bao nhiêu công việc thất bại?
- Dịch vụ còn bao nhiêu năng lực để tiếp tục xử lý?

Không một tín hiệu riêng lẻ nào mô tả đầy đủ sức khỏe dịch vụ. Lưu lượng tăng có thể là tăng trưởng bình thường hoặc dấu hiệu quá tải; độ trễ tăng có thể xuất hiện trước khi tỷ lệ lỗi tăng; mức bão hòa cao có thể cảnh báo rủi ro trước khi người dùng nhận thấy vấn đề. Cần quan sát chúng cùng nhau, gắn với SLI/SLO và bối cảnh của từng dịch vụ.

## 1. Độ trễ (Latency)

Độ trễ là thời gian cần để hoàn thành một thao tác mà dịch vụ cung cấp. Với API đồng bộ, đó thường là thời gian từ lúc nhận yêu cầu đến khi gửi phản hồi. Với thao tác nghiệp vụ, cần xác định rõ điểm bắt đầu và kết thúc, ví dụ thời gian từ khi người dùng xác nhận thanh toán đến khi nhận được kết quả cuối cùng.

### Đo độ trễ đúng cách

Không nên chỉ dùng thời gian phản hồi trung bình. Một số ít yêu cầu rất chậm có thể ảnh hưởng nghiêm trọng tới người dùng nhưng bị che khuất bởi số lượng lớn yêu cầu nhanh. Hãy xem phân phối độ trễ và các percentile như:

- **p50:** một nửa yêu cầu hoàn thành trong khoảng thời gian này hoặc nhanh hơn; phản ánh trải nghiệm điển hình.
- **p90/p95:** cho thấy nhóm yêu cầu chậm hơn phần lớn còn lại.
- **p99:** giúp quan sát phần đuôi chậm, thường hữu ích với API hoặc luồng nghiệp vụ quan trọng.

Histogram là lựa chọn phổ biến khi cần tổng hợp độ trễ từ nhiều instance. Với Prometheus, có thể tính p99 từ histogram bucket:

```promql
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Ví dụ trên giả định metric histogram có label `service` và được thu thập nhất quán. Các bucket phải đủ chi tiết quanh ngưỡng SLO; nếu bucket quá thưa, percentile ước tính sẽ kém chính xác. Không nên lấy trung bình các p99 riêng lẻ của từng instance để tạo p99 toàn dịch vụ. Hãy tổng hợp histogram bucket trước rồi mới tính percentile.

Độ trễ cũng cần được phân tích theo loại yêu cầu hoặc endpoint. Một API tìm kiếm có thể chấp nhận độ trễ khác API xác nhận thanh toán. Nếu gộp mọi endpoint vào một con số, một endpoint lưu lượng lớn có thể che lấp một luồng ít lưu lượng nhưng rất quan trọng.

### Những điểm dễ hiểu sai

- **Phân biệt thời gian thành công và thất bại:** một yêu cầu thất bại nhanh có thể làm độ trễ trung bình trông tốt hơn trong khi trải nghiệm thực tế xấu đi. Theo dõi độ trễ cùng tỷ lệ lỗi và, khi cần, tách riêng yêu cầu thành công/thất bại.
- **Chọn đúng điểm đo:** thời gian ở gateway, ứng dụng và toàn bộ hành trình người dùng có thể khác nhau. SLI phải phản ánh đúng điều dịch vụ cam kết.
- **Xét tải và mẫu:** p99 ở lưu lượng rất thấp có thể dao động mạnh. Có thể dùng cửa sổ dài hơn hoặc số mẫu tối thiểu để tránh cảnh báo từ vài yêu cầu đơn lẻ.
- **Phân biệt độ trễ xử lý với thời gian chờ:** với hệ thống bất đồng bộ, thời gian nằm trong queue có thể chiếm phần lớn tổng thời gian hoàn thành. Chỉ đo thời gian worker xử lý sẽ bỏ qua phần chờ mà người dùng hoặc hệ thống phụ thuộc phải chịu.

### Khi nào nên cảnh báo?

Đặt cảnh báo khi độ trễ của luồng quan trọng vượt ngưỡng gắn với SLO trong một khoảng thời gian đủ dài, hoặc khi độ trễ tăng nhanh và có nguy cơ tiêu thụ error budget. Ngưỡng phải phản ánh cam kết dịch vụ và mức ảnh hưởng; không dùng một ngưỡng p99 chung cho tất cả endpoint.

## 2. Lưu lượng (Traffic)

Lưu lượng là lượng công việc dịch vụ phải xử lý trong một đơn vị thời gian. Với HTTP API, thường đo bằng yêu cầu mỗi giây (requests per second, RPS). Với hệ thống khác, đơn vị phù hợp có thể là:

- Số message được nhận hoặc xử lý mỗi giây.
- Số job được đưa vào hoặc hoàn thành mỗi phút.
- Số giao dịch, sự kiện hoặc bản ghi được xử lý trong một khoảng thời gian.
- Số kết nối đồng thời hoặc số phiên đang hoạt động, nếu đó là yếu tố quyết định tải.

Ví dụ, tổng RPS của một dịch vụ trong 5 phút có thể được tính như sau:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Lưu lượng giúp hiểu quy mô công việc hiện tại và cung cấp mẫu số để diễn giải các tín hiệu khác. Tỷ lệ lỗi 1% ở 100 yêu cầu/giây tương ứng khoảng một lỗi mỗi giây; cùng tỷ lệ đó ở 100.000 yêu cầu/giây tương ứng khoảng 1.000 lỗi mỗi giây. Cùng một tỷ lệ phần trăm nhưng mức ảnh hưởng tuyệt đối có thể rất khác.

### Lưu lượng tăng và giảm đều cần được chú ý

Lưu lượng tăng đột biến có thể do chiến dịch hợp lệ, mùa vụ, một khách hàng lớn, retry storm hoặc traffic bất thường. Nếu tăng vượt năng lực hiện có, độ trễ và mức bão hòa thường tăng theo. Hãy xem tốc độ tăng, phân bố theo endpoint/tenant/khu vực và năng lực phục vụ.

Lưu lượng giảm bất thường cũng có thể là sự cố. Ví dụ, gateway không chuyển tiếp yêu cầu, DNS sai, một luồng sự kiện bị dừng hoặc người dùng không thể truy cập. Nếu chỉ cảnh báo khi tải cao, đội vận hành có thể bỏ lỡ trường hợp dịch vụ không còn nhận được công việc.

Không nên đặt cảnh báo đơn giản kiểu “RPS thấp” cho mọi thời điểm. Lưu lượng thay đổi theo giờ, ngày trong tuần, mùa vụ và hành vi người dùng. Hãy so sánh với baseline phù hợp, lịch hoạt động hoặc nguồn độc lập như số lượt gọi từ upstream. Với hệ thống ít lưu lượng, một kiểm tra tổng hợp (synthetic check) có thể hữu ích hơn việc chờ một yêu cầu thật xuất hiện.

### Khi nào nên cảnh báo?

Cảnh báo lưu lượng khi có biến động bất thường có ý nghĩa vận hành, chẳng hạn lưu lượng giảm mạnh trong thời gian dịch vụ lẽ ra phải hoạt động, hoặc tăng vượt khả năng đã kiểm chứng. Xác định rõ baseline và lịch áp dụng. Nếu không có hành động cụ thể khi RPS thay đổi, hãy dùng metric này trên dashboard để cung cấp ngữ cảnh thay vì page đội trực.

## 3. Lỗi (Errors)

Lỗi là tỷ lệ hoặc số lượng thao tác không hoàn thành đúng như mong đợi. Lỗi có thể được biểu diễn bằng:

- Tỷ lệ yêu cầu thất bại trên tổng số yêu cầu.
- Số lỗi tuyệt đối trong một khoảng thời gian.
- Tỷ lệ giao dịch nghiệp vụ không hoàn tất.
- Số lần timeout, retry hết giới hạn hoặc message bị đưa vào dead-letter queue.

Với HTTP API, tỷ lệ phản hồi 5xx thường là một tín hiệu quan trọng:

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

Metric và label trong ví dụ là quy ước minh họa; hệ thống thực tế có thể đặt tên khác. Cần bảo đảm tử số và mẫu số dùng cùng phạm vi dịch vụ, endpoint, thời gian và cách phân loại yêu cầu. Khi mẫu số bằng không, biểu thức có thể không trả về giá trị hữu ích; quy tắc cảnh báo phải xử lý trường hợp không có traffic riêng.

### Định nghĩa lỗi theo hành vi dịch vụ

Không phải mọi phản hồi HTTP 4xx đều là lỗi của dịch vụ. `400` có thể là dữ liệu đầu vào không hợp lệ; `401` có thể là người dùng chưa xác thực; `404` có thể là kết quả hợp lệ theo hợp đồng API. Ngược lại, một yêu cầu trả `200` vẫn có thể là thất bại nghiệp vụ nếu payload cho biết giao dịch bị từ chối hoặc xử lý không hoàn tất.

Vì vậy, hãy định nghĩa lỗi theo hợp đồng và kỳ vọng của từng thao tác. Có thể cần metric riêng cho:

- Lỗi kỹ thuật do dịch vụ hoặc phụ thuộc gây ra.
- Thất bại nghiệp vụ mà hệ thống cam kết phải xử lý thành công.
- Yêu cầu bị từ chối hợp lệ do quyền, giới hạn hoặc dữ liệu người dùng.
- Timeout, retry và lỗi cuối cùng sau khi hết số lần thử.

Đừng để retry che giấu lỗi. Nếu một thao tác phải thử ba lần mới thành công, tỷ lệ phản hồi cuối cùng có thể vẫn tốt nhưng hệ thống đang tiêu tốn thêm tài nguyên và tăng độ trễ. Theo dõi cả số lần retry và tỷ lệ thành công cuối cùng khi retry có ý nghĩa vận hành.

### Kết hợp tỷ lệ và số lỗi tuyệt đối

Tỷ lệ lỗi cho biết mức độ thất bại tương đối; số lỗi tuyệt đối cho biết quy mô tác động. Khi lưu lượng thấp, một lỗi có thể làm tỷ lệ tăng rất cao nhưng không cần page. Khi lưu lượng lớn, một tỷ lệ nhỏ vẫn có thể tạo ra hàng nghìn lỗi. Cân nhắc cả hai, cùng mức độ quan trọng của luồng nghiệp vụ và SLO.

## 4. Mức bão hòa (Saturation)

Mức bão hòa mô tả mức độ một tài nguyên hoặc thành phần đang tiến gần giới hạn năng lực phục vụ. Đây là tín hiệu về **headroom** còn lại: hệ thống có thể tiếp nhận thêm bao nhiêu công việc trước khi hiệu năng suy giảm hoặc yêu cầu bị từ chối.

Các tài nguyên và điểm nghẽn thường cần quan sát gồm:

- CPU: mức sử dụng, thời gian chờ CPU và giới hạn CPU được cấp.
- Bộ nhớ: dung lượng khả dụng, áp lực bộ nhớ, swap hoặc nguy cơ bị OOM kill.
- Đĩa: dung lượng còn trống, tốc độ đọc/ghi và độ trễ I/O.
- Kết nối: connection pool, số kết nối đang dùng so với giới hạn.
- Hàng đợi: độ sâu queue, tuổi của message cũ nhất và thời gian chờ trước khi xử lý.
- Worker/thread: số worker bận, số worker còn rảnh và thời gian chờ lấy worker.

Ví dụ, CPU utilization trung bình theo instance có thể được ước tính từ thời gian CPU ở trạng thái idle:

```promql
1 - avg by (instance) (
  rate(node_cpu_seconds_total{mode="idle"}[5m])
)
```

Giá trị gần `1` nghĩa là CPU gần như luôn bận trong cửa sổ đo. Tuy nhiên, CPU cao không tự động có nghĩa là sự cố: tác vụ tính toán chuyên sâu có thể sử dụng CPU cao một cách bình thường. Cần kiểm tra đồng thời độ trễ, queue, throttling và năng lực dự phòng.

Với bộ nhớ, `MemAvailable` thường hữu ích hơn chỉ nhìn bộ nhớ đã dùng vì hệ điều hành có thể dùng RAM trống làm cache. Với hàng đợi, độ sâu queue cần được xem cùng tốc độ xử lý và tuổi message cũ nhất: queue có thể dài nhưng vẫn khỏe nếu worker xử lý nhanh hơn tốc độ message đến; queue nhỏ nhưng message bị kẹt lâu vẫn có thể là vấn đề.

### Cảnh báo trước khi chạm giới hạn

Nếu đợi tài nguyên đạt 100% mới cảnh báo, đội trực có thể không còn đủ thời gian xử lý. Hãy chọn ngưỡng theo thời gian dự kiến đến khi cạn năng lực, tốc độ tăng tải và thời gian cần để mở rộng hoặc giảm tải. Với dung lượng đĩa, có thể quan tâm cả phần trăm còn trống lẫn tốc độ tăng dữ liệu; với queue, quan tâm tốc độ backlog tăng và tuổi message.

Không có một ngưỡng bão hòa phù hợp cho mọi thành phần. CPU 85% có thể bình thường với một workload ổn định, trong khi connection pool 85% có thể là rủi ro nếu thời gian mở kết nối dài và burst thường xuyên xảy ra. Ngưỡng phải dựa trên kiểm thử tải, giới hạn thực tế và hành vi của dịch vụ.

## 5. Đọc bốn tín hiệu cùng nhau

Bốn tín hiệu trở nên hữu ích nhất khi được đặt cạnh nhau. Bảng sau minh họa một số cách diễn giải thường gặp:

| Quan sát | Cách diễn giải có thể có | Hướng điều tra |
|---|---|---|
| Độ trễ tăng, lỗi tăng, CPU hoặc pool gần bão hòa | Dịch vụ có thể đã chạm giới hạn năng lực | Xác định tài nguyên/điểm nghẽn, xem tải, giới hạn và phụ thuộc |
| Lưu lượng tăng mạnh, sau đó độ trễ tăng | Tải tăng có thể vượt năng lực dự phòng | Kiểm tra nguồn traffic, phân bố endpoint, autoscaling và queue |
| Lưu lượng giảm đột ngột, CPU cũng giảm | Yêu cầu có thể không tới được dịch vụ | Kiểm tra gateway, DNS, upstream, routing và synthetic check |
| Độ trễ tăng nhưng lỗi chưa tăng | Hệ thống có thể đang suy giảm trước khi thất bại | Kiểm tra queue, I/O, dependency latency và percentile đuôi |
| Lỗi tăng nhưng CPU thấp | Có thể là lỗi ứng dụng, cấu hình, xác thực hoặc phụ thuộc | Xem loại lỗi, log, trace, deploy và trạng thái dependency |
| Saturation tăng nhưng độ trễ/lỗi ổn định | Có thể còn headroom hoặc tải cao là bình thường | Xem xu hướng, thời gian đến giới hạn và năng lực dự phòng |

Các mối liên hệ này là giả thuyết điều tra, không phải bằng chứng kết luận nguyên nhân. Ví dụ, lỗi tăng trong khi CPU thấp không loại trừ sự cố CPU ở một instance riêng lẻ hoặc nghẽn ở một dependency khác. Hãy phân rã metric theo service, instance, endpoint, zone hoặc dependency khi cần, nhưng tránh tạo label có cardinality quá cao.

## 6. Từ tín hiệu đến quy tắc cảnh báo có thể hành động

Một quy tắc cảnh báo cần xác định ít nhất: tín hiệu được đo, phạm vi áp dụng, ngưỡng, cửa sổ đánh giá, thời gian duy trì, mức độ nghiêm trọng, đội sở hữu và hướng dẫn xử lý. Ví dụ sau minh họa cách tổ chức bốn quy tắc Prometheus. Metric, ngưỡng và baseline chỉ là ví dụ; phải thay bằng số liệu thực tế và SLO của dịch vụ trước khi triển khai.

```yaml
groups:
  - name: api-golden-signals
    rules:
      - alert: ApiHighTailLatency
        expr: |
          histogram_quantile(
            0.99,
            sum by (le, service) (
              rate(http_request_duration_seconds_bucket{service="api"}[5m])
            )
          ) > 0.8
        for: 10m
        labels:
          signal: latency
          severity: page
          team: api
        annotations:
          summary: "p99 latency của API vượt ngưỡng"
          description: "p99 lớn hơn 800 ms trong 10 phút. Kiểm tra SLI, endpoint và dependency."
          runbook: "/runbooks/api/high-latency"

      - alert: ApiTrafficDropped
        expr: |
          (
            sum(rate(http_requests_total{service="api"}[5m]))
            /
            sum(rate(http_requests_total{service="api"}[5m] offset 1d))
          ) < 0.5
          and
          sum(rate(http_requests_total{service="api"}[5m] offset 1d)) > 1
        for: 10m
        labels:
          signal: traffic
          severity: warning
          team: api
        annotations:
          summary: "Lưu lượng API giảm mạnh so với cùng thời điểm hôm trước"
          description: "RPS hiện tại thấp hơn một nửa baseline tham chiếu. Kiểm tra upstream và lịch hoạt động."
          runbook: "/runbooks/api/traffic-drop"

      - alert: ApiHighErrorRatio
        expr: |
          (
            sum(rate(http_requests_total{service="api", status=~"5.."}[5m]))
            /
            sum(rate(http_requests_total{service="api"}[5m]))
          ) > 0.02
          and
          sum(rate(http_requests_total{service="api"}[5m])) > 1
        for: 5m
        labels:
          signal: errors
          severity: page
          team: api
        annotations:
          summary: "Tỷ lệ lỗi 5xx của API tăng cao"
          description: "Tỷ lệ 5xx vượt 2% với lưu lượng lớn hơn 1 yêu cầu/giây."
          runbook: "/runbooks/api/high-error-ratio"

      - alert: ApiHighCpuUtilization
        expr: |
          1 - avg by (instance) (
            rate(node_cpu_seconds_total{mode="idle", service="api"}[5m])
          ) > 0.9
        for: 15m
        labels:
          signal: saturation
          severity: warning
          team: platform
        annotations:
          summary: "CPU của instance phục vụ API gần bão hòa"
          description: "CPU utilization vượt 90% trong 15 phút. Đối chiếu latency, throttling và tải."
          runbook: "/runbooks/platform/cpu-saturation"
```

Các quy tắc trên cho thấy cách gắn nhãn `signal` để phân biệt mục đích, nhưng không có nghĩa mọi hệ thống đều nên page theo đúng mức `severity` trong ví dụ. Cảnh báo độ trễ và lỗi thường gắn trực tiếp với trải nghiệm người dùng nên có thể được định tuyến tới đội trực dịch vụ. Cảnh báo traffic drop cần được đánh giá theo lịch hoạt động và baseline. Cảnh báo CPU có thể phù hợp với warning nếu chưa có tác động hoặc chưa cần hành động khẩn cấp.

Một số lưu ý khi áp dụng ví dụ:

- So sánh traffic với `offset 1d` chỉ là baseline đơn giản. Dịch vụ có tính mùa vụ hoặc khác biệt theo thứ trong tuần nên dùng baseline phù hợp hơn; cần loại trừ thời gian bảo trì và thời điểm không có hoạt động dự kiến.
- Điều kiện RPS tối thiểu giúp tránh tỷ lệ lỗi tăng do mẫu quá nhỏ, nhưng không phù hợp với mọi luồng ít lưu lượng. Luồng quan trọng có thể cần synthetic check hoặc đếm lỗi tuyệt đối.
- CPU metric phải được ghép đúng với instance và service. Nếu exporter không có label `service`, cần tạo quan hệ target/label phù hợp trong cấu hình scrape hoặc dùng metric ứng dụng tương ứng.
- Các ví dụ dùng histogram classic với `_bucket`. Nếu hệ thống dùng native histogram hoặc metric schema khác, cần điều chỉnh truy vấn.
- Ngưỡng thời gian và phần trăm phải được kiểm chứng bằng dữ liệu sản xuất, thử tải và mục tiêu SLO; không sao chép nguyên xi vào môi trường thật.

## 7. Chọn cửa sổ, ngưỡng và mức ưu tiên

Một tín hiệu có thể dao động tự nhiên. Cửa sổ quá ngắn làm cảnh báo nhạy với spike; cửa sổ quá dài khiến đội trực phát hiện muộn. Thời gian `for` giúp yêu cầu điều kiện tồn tại đủ lâu trước khi alert chuyển sang firing, nhưng cũng làm tăng độ trễ phát hiện. Hãy cân bằng dựa trên tốc độ diễn biến và thời gian phản ứng cần thiết.

Với cảnh báo gắn SLO, có thể dùng error budget và burn rate để quyết định mức độ khẩn cấp thay vì chỉ dựa vào một ngưỡng metric cố định. Burn rate cho biết tốc độ tiêu thụ error budget so với tốc độ cho phép theo SLO. Một burn rate cao kéo dài có thể cần page ngay; mức tăng nhỏ và ngắn có thể chỉ cần theo dõi. Nhiều cửa sổ thời gian giúp phát hiện cả sự cố nhanh lẫn suy giảm kéo dài, đồng thời giảm báo động do dao động ngắn.

Hãy chọn mức ưu tiên dựa trên tác động và hành động:

- **Page:** có ảnh hưởng đáng kể tới người dùng hoặc nguy cơ vi phạm SLO trong thời gian ngắn; cần người trực phản ứng ngay.
- **Warning/ticket:** có dấu hiệu rủi ro hoặc cần điều tra trong giờ làm việc, nhưng chưa cần đánh thức đội trực.
- **Dashboard:** hữu ích để hiểu xu hướng và cung cấp ngữ cảnh, chưa có điều kiện hành động rõ ràng.

Mức ưu tiên không nên chỉ dựa vào tên tín hiệu. CPU cao không mặc định là page; một luồng nghiệp vụ có độ trễ vượt SLO có thể cần page ngay cả khi CPU, RAM và traffic đều bình thường.

## 8. Đưa tín hiệu vào vận hành

Trước khi bật một cảnh báo, hãy xác nhận metric có tồn tại, đơn vị và label đúng, dữ liệu không bị thiếu, và truy vấn trả về kết quả hợp lý khi tải bình thường. Kiểm tra cả trường hợp không có traffic, instance biến mất, metric reset và một thành phần không phát metric. Một truy vấn trả về rỗng không nhất thiết có nghĩa hệ thống khỏe.

Mỗi alert cần có owner và runbook. Runbook nên chỉ rõ dashboard cần mở, cách xác nhận tác động, các câu hỏi điều tra ban đầu, hành động an toàn, điều kiện rollback và cách xác nhận phục hồi. Với cảnh báo liên quan nhiều thành phần, định tuyến theo đội chịu trách nhiệm hành động đầu tiên; các đội phụ thuộc có thể được bổ sung trong quy trình xử lý sự cố.

Khi nhiều quy tắc cùng kích hoạt, dùng label ổn định như `service`, `team`, `environment` và `signal` để grouping các thông báo thuộc cùng một dịch vụ hoặc sự cố. Inhibition có thể giảm cảnh báo mức thấp khi một cảnh báo tác động nghiêm trọng hơn đang hoạt động, nhưng phải giới hạn theo đúng dịch vụ và môi trường để không che mất sự cố độc lập. Việc giảm thông báo không được làm mất dữ liệu cần thiết để điều tra.

Cuối cùng, kiểm thử toàn bộ đường truyền: tạo điều kiện kích hoạt trong môi trường kiểm thử, xác nhận rule chuyển sang firing, Alertmanager nhận alert, grouping/inhibition hoạt động như dự kiến, đúng đội nhận được thông báo và liên kết runbook mở được. Sau đó khôi phục điều kiện, xác nhận alert resolved và kiểm tra không còn thông báo lặp ngoài dự kiến. Một quy tắc đúng về PromQL nhưng không tới được người chịu trách nhiệm vẫn chưa phải cảnh báo vận hành hoàn chỉnh.

## 9. Checklist thiết kế bốn tín hiệu

Với mỗi dịch vụ hoặc luồng nghiệp vụ quan trọng, hãy kiểm tra:

- **Độ trễ:** đã đo đúng hành trình cần bảo vệ chưa; có theo dõi p95/p99 và phân tách endpoint quan trọng không?
- **Lưu lượng:** đã đo đúng đơn vị công việc chưa; có phát hiện cả tăng đột biến lẫn giảm bất thường theo baseline phù hợp không?
- **Lỗi:** định nghĩa lỗi có khớp hợp đồng dịch vụ và kết quả nghiệp vụ không; đã xem cả tỷ lệ, số lỗi tuyệt đối và retry chưa?
- **Bão hòa:** đã xác định các điểm nghẽn thật, giới hạn và headroom chưa; cảnh báo có đủ sớm để hành động không?
- **Hành động:** mỗi cảnh báo có ngưỡng, cửa sổ, owner, severity, runbook và kênh định tuyến rõ ràng không?
- **Kiểm thử:** đã xác nhận từ metric đến thông báo, người nhận và trạng thái resolved chưa?

Bốn tín hiệu chính cung cấp một bức tranh cân bằng: độ trễ và lỗi phản ánh chất lượng phục vụ, lưu lượng mô tả lượng công việc, còn mức bão hòa cho biết khả năng tiếp tục đáp ứng tải. Khi đo đúng, diễn giải trong bối cảnh và gắn mỗi cảnh báo với hành động cụ thể, đội vận hành có thể phát hiện suy giảm sớm, ưu tiên theo SLO và giảm nhiễu cho người trực.
