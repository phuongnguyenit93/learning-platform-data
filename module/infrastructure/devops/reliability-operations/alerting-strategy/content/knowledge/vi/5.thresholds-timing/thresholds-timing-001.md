# Chọn ngưỡng theo tác động thực tế và khả năng xử lý

Ngưỡng cảnh báo là ranh giới tại đó đội vận hành cần thay đổi cách phản ứng. Một con số như CPU 85%, tỷ lệ lỗi 2% hay queue age 10 phút chỉ có ý nghĩa khi biết điều gì sẽ xảy ra nếu nó bị vượt qua, người dùng nào bị ảnh hưởng, còn bao nhiêu thời gian để giảm thiểu và đội trực có thể làm gì. Nếu đặt ngưỡng chỉ theo thói quen hoặc sao chép từ dịch vụ khác, cảnh báo có thể đến quá sớm để gây nhiễu hoặc quá muộn để ngăn sự cố.

Trong module `DEVOPS_ALERTING_STRATEGY`, việc chọn ngưỡng phải gắn với sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Ngưỡng cần phản ánh cả mức suy giảm lẫn khả năng phản ứng: thời gian phát hiện, thời gian gọi đúng người, thời gian thực hiện biện pháp giảm thiểu và thời gian còn lại trước khi cam kết dịch vụ bị vi phạm nghiêm trọng.

## 1. Ngưỡng là một quyết định vận hành

Một metric mô tả trạng thái; ngưỡng biến trạng thái đó thành quyết định. Trước khi chọn giá trị, hãy trả lời:

1. **Điều gì cần được bảo vệ?** Hành trình người dùng, SLI, SLO, dữ liệu hay giới hạn kỹ thuật nào?
2. **Khi nào tình trạng trở nên không thể chấp nhận?** Mức suy giảm nào gây ảnh hưởng đủ lớn hoặc đe dọa cam kết?
3. **Còn bao nhiêu thời gian để hành động?** Từ lúc phát hiện đến lúc tác động trở nên nghiêm trọng là bao lâu?
4. **Ai có thể xử lý?** Đội trực có quyền truy cập, công cụ, runbook và khả năng giảm thiểu phù hợp không?
5. **Hành động nào cần xảy ra?** Xác nhận, điều tra, scale, chuyển traffic, rollback, tắt tính năng hay gọi đội phụ thuộc?

Một ngưỡng tốt tạo ra khoảng thời gian đủ để người có trách nhiệm thực hiện hành động trước khi tác động vượt mức chấp nhận được. Ngưỡng phải đủ nhạy để phát hiện sớm, nhưng cũng cần có bằng chứng đủ tin cậy để tránh page cho biến động không cần can thiệp.

Cần phân biệt ba mốc:

- **Ngưỡng theo dõi:** dấu hiệu cho thấy xu hướng cần quan sát hoặc lập kế hoạch.
- **Ngưỡng cảnh báo:** mức cần tạo ticket, thông báo hoặc yêu cầu điều tra trong thời hạn xác định.
- **Ngưỡng khẩn cấp:** tình trạng cần người trực can thiệp ngay vì người dùng, SLO hoặc dữ liệu đang chịu rủi ro đáng kể.

Các mốc có thể dựa trên cùng một metric nhưng có hành động và người nhận khác nhau.

## 2. Bắt đầu từ tác động và cam kết dịch vụ

Ngưỡng nên xuất phát từ hậu quả nếu điều kiện tiếp tục xấu đi. Hãy xác định phạm vi ảnh hưởng theo các chiều:

- **Mức độ:** một thao tác phụ bị chậm hay chức năng cốt lõi không thể sử dụng?
- **Phạm vi:** một instance, một endpoint, một region hay toàn bộ người dùng?
- **Thời lượng:** ảnh hưởng chỉ xuất hiện vài giây hay kéo dài đủ lâu để làm hỏng hành trình?
- **Số lượng:** bao nhiêu request, giao dịch hoặc người dùng bị ảnh hưởng?
- **Tính không thể đảo ngược:** có nguy cơ mất dữ liệu, tạo giao dịch trùng hoặc làm sai trạng thái không?

Một lỗi đơn lẻ ở thao tác không quan trọng có thể phù hợp với ticket. Một tỷ lệ thanh toán thất bại tăng nhanh hoặc dữ liệu đơn hàng sai có thể cần phản ứng khẩn cấp, ngay cả khi tổng traffic chưa lớn. Tương tự, một sự cố ở một region có thể cần page nếu region đó phục vụ một nhóm người dùng lớn và không thể chuyển traffic.

### Liên hệ với SLI và SLO

SLI đo chất lượng thực tế, còn SLO xác định mục tiêu chất lượng trong cửa sổ thời gian. Ngưỡng cảnh báo nên dựa trên khoảng cách giữa SLI hiện tại và mục tiêu, cùng tốc độ suy giảm.

Ví dụ, dịch vụ có SLO availability 99,9% trong 30 ngày cho phép tỷ lệ lỗi 0,1% trong cửa sổ đó. Nếu tỷ lệ lỗi hiện tại là 0,2%, điều đó không tự động có nghĩa cần page. Điều quan trọng là tỷ lệ này duy trì bao lâu, lưu lượng bao nhiêu, có bao nhiêu người dùng bị ảnh hưởng và ngân sách lỗi đang bị tiêu thụ với tốc độ nào.

Ngân sách lỗi (error budget) giúp chuyển mục tiêu dài hạn thành quyết định vận hành. Khi ngân sách bị tiêu thụ nhanh, đội ngũ cần ưu tiên độ tin cậy, có thể tạm dừng phát hành rủi ro hoặc tập trung xử lý nguyên nhân gây lỗi.

### Burn rate làm cơ sở cho ngưỡng SLO

Burn rate là tốc độ tiêu thụ ngân sách lỗi so với tốc độ cho phép theo SLO:

`burn rate = tỷ lệ lỗi quan sát / tỷ lệ lỗi cho phép theo SLO`

Với SLO 99,9%, tỷ lệ lỗi cho phép là 0,1%. Nếu tỷ lệ lỗi quan sát là 1,44%, burn rate bằng 14,4 lần. Nếu tốc độ này kéo dài, ngân sách lỗi sẽ cạn nhanh hơn nhiều so với kế hoạch.

Một cách triển khai phổ biến là kết hợp cửa sổ dài và ngắn để tránh cảnh báo chỉ do một đợt dao động ngắn. Ví dụ, một cảnh báo fast burn có thể yêu cầu burn rate vượt 14,4 lần trên cả cửa sổ 1 giờ và 5 phút. Với SLO 30 ngày, mức này tương ứng khoảng 2% ngân sách lỗi bị tiêu thụ trong một giờ. Đây là ví dụ tham khảo; ngưỡng cần được điều chỉnh theo cửa sổ SLO, mức độ quan trọng và khả năng phản ứng của dịch vụ.

## 3. Tính ngược từ thời gian cần để xử lý

Khả năng xử lý là một phần của quyết định ngưỡng. Một tín hiệu có thể chưa gây tác động ngay, nhưng nếu tốc độ xấu đi nhanh hơn thời gian đội trực cần để phản ứng thì ngưỡng phải kích hoạt sớm hơn.

Có thể phân tích theo chuỗi thời gian:

`T_total = T_detect + T_notify + T_acknowledge + T_mitigate`

Trong đó:

- `T_detect`: thời gian từ lúc vấn đề bắt đầu đến lúc rule phát hiện.
- `T_notify`: thời gian để thông báo tới đúng người hoặc hệ thống trực.
- `T_acknowledge`: thời gian người trực xác nhận và bắt đầu xử lý.
- `T_mitigate`: thời gian thực hiện biện pháp giảm thiểu có hiệu quả.

Nếu một hàng đợi sẽ vượt deadline sau 12 phút, nhưng đội trực cần 5 phút để nhận thông báo và 10 phút để tăng worker, cảnh báo ở phút thứ 11 là quá muộn. Cần phát hiện sớm hơn, tự động scale, giảm tốc độ tiếp nhận hoặc có phương án khác rút ngắn thời gian xử lý.

Một nguyên tắc hữu ích:

`thời gian cảnh báo sớm cần có >= thời gian phản ứng + biên an toàn`

Biên an toàn phụ thuộc độ bất định của tải, độ trễ thông báo, thời gian triển khai thay đổi và rủi ro của hành động. Không nên giả định mọi lần xử lý đều diễn ra trong thời gian trung bình; hãy xem percentile cao của thời gian xác nhận và giảm thiểu.

### Phân biệt ngưỡng phát hiện và ngưỡng phải hành động

Có thể có nhiều ngưỡng trên cùng một metric:

- Khi queue age vượt 2 phút, tạo ticket để kiểm tra xu hướng.
- Khi queue age vượt 5 phút và tiếp tục tăng, báo đội vận hành.
- Khi queue age tiến gần deadline 10 phút, page đội trực hoặc kích hoạt biện pháp tự động.

Các con số chỉ minh họa. Nếu hệ thống có cam kết hoàn tất trong 10 phút, ngưỡng page phải tính tới thời gian còn lại để worker xử lý backlog. Một cảnh báo chỉ phát khi deadline đã bị vi phạm có thể hữu ích cho báo cáo SLO nhưng không đủ để ngăn vi phạm tiếp theo.

## 4. Chọn ngưỡng theo loại tín hiệu

Không nên áp dụng một tỷ lệ hoặc một thời gian duy trì cho tất cả metric. Mỗi tín hiệu có đơn vị, cách biến động và quan hệ khác nhau với tác động.

| Tín hiệu | Cách chọn ngưỡng | Tác động cần xem xét |
|---|---|---|
| Error rate | Dựa trên SLO, burn rate, số mẫu tối thiểu và cửa sổ đo | Request hoặc giao dịch thất bại |
| Latency | Dựa trên mục tiêu thời gian và percentile ở đúng ranh giới người dùng | Người dùng phải chờ hoặc timeout |
| Queue age | Dựa trên deadline hoàn tất và thời gian xử lý backlog | Công việc chậm, dữ liệu hoặc xác nhận đến muộn |
| Disk capacity | Dựa trên dung lượng còn lại, tốc độ tăng và thời gian mở rộng | Ghi dữ liệu thất bại, dịch vụ ngừng hoạt động |
| CPU / saturation | Kết hợp mức sử dụng, throttling, latency, queue và khả năng scale | Thiếu năng lực phục vụ |
| Dependency availability | Dựa trên mức phụ thuộc của hành trình và khả năng fallback | Luồng nghiệp vụ bị gián đoạn |

### Error rate và burn rate

Tỷ lệ lỗi cao trên rất ít request có thể không đại diện cho toàn dịch vụ. Nên xem cả tỷ lệ, số lượng lỗi, số request và phân loại lỗi nghiệp vụ. Với dịch vụ có SLO, burn rate giúp cảnh báo khi ngân sách lỗi đang bị tiêu thụ nhanh hơn mức cho phép.

Một rule Prometheus minh họa fast burn cho checkout với SLO 99,9%:

```yaml
groups:
  - name: checkout-slo
    rules:
      - alert: CheckoutFastErrorBudgetBurn
        expr: |
          (
            (
              sum(rate(http_requests_total{
                service="checkout", outcome="bad"
              }[5m]))
              /
              clamp_min(sum(rate(http_requests_total{
                service="checkout", outcome=~"good|bad"
              }[5m])), 0.000001)
            ) / 0.001 > 14.4
          )
          and
          (
            (
              sum(rate(http_requests_total{
                service="checkout", outcome="bad"
              }[1h]))
              /
              clamp_min(sum(rate(http_requests_total{
                service="checkout", outcome=~"good|bad"
              }[1h])), 0.000001)
            ) / 0.001 > 14.4
          )
        for: 2m
        labels:
          severity: page
          service: checkout
          team: payments
        annotations:
          summary: "Checkout đang tiêu thụ error budget rất nhanh"
          description: "Burn rate vượt 14,4 lần trên cửa sổ 5 phút và 1 giờ."
```

Metric và nhãn là ví dụ. Mẫu số `0.001` biểu thị tỷ lệ lỗi cho phép của SLO 99,9%. Biểu thức cần được kiểm tra với dữ liệu thực tế và quy ước phân loại good/bad event. Khi không có dữ liệu, biểu thức có thể không trả về chuỗi thời gian; cần có cảnh báo riêng cho scrape failure hoặc missing telemetry. Không dùng clamp để kết luận dịch vụ khỏe khi thiếu dữ liệu.

### Latency

Ngưỡng latency cần bám vào thời gian người dùng có thể chấp nhận và SLO đã thống nhất. Nếu SLO yêu cầu 99% request hoàn tất trong 500 ms, cảnh báo nên quan sát phân phối phù hợp với định nghĩa SLI đó, ví dụ tỷ lệ request vượt 500 ms hoặc percentile được chọn. Chỉ nhìn trung bình có thể bỏ sót phần đuôi chậm.

Cần đặt ngưỡng ở đúng ranh giới. Nếu đo handler trong service nhưng người dùng phải chờ gateway và dependency, giá trị đó không đại diện toàn bộ hành trình. Với tác vụ bất đồng bộ, đo thời gian từ lúc nhận việc đến khi kết quả sẵn sàng.

### Queue age và deadline

Queue depth cho biết số công việc đang chờ, còn queue age cho biết công việc cũ nhất đã chờ bao lâu. Nếu hệ thống có deadline, queue age thường gắn trực tiếp hơn với tác động. Ngưỡng cảnh báo cần chừa thời gian để xử lý backlog trước khi công việc vi phạm deadline.

Ví dụ: nếu cam kết hoàn tất trong 15 phút và p95 thời gian xử lý một công việc là 4 phút, đội vận hành cần tính đến thời gian chờ, retry và tốc độ tăng backlog. Ngưỡng 12 phút có thể đã quá muộn; cần phát hiện khi queue age tăng sớm hơn và xem thêm tốc độ đến/đi của công việc.

### Disk và thời gian còn lại trước khi đầy

Dung lượng sử dụng theo phần trăm không đủ để xác định mức khẩn cấp. Một volume lớn ở 90% có thể còn nhiều dung lượng tuyệt đối; một volume nhỏ ở 70% có thể đầy trong vài phút nếu tốc độ ghi tăng nhanh.

Có thể ước tính thời gian còn lại:

`time_to_full = dung lượng còn trống / tốc độ tăng dung lượng`

Nếu volume còn 20 GB và tăng 2 GB mỗi giờ, thời gian dự kiến tới khi đầy là khoảng 10 giờ, giả định tốc độ tăng giữ nguyên. Ngưỡng ticket có thể được kích hoạt khi thời gian còn lại thấp hơn thời gian cần để mở rộng; page khi thời gian còn lại thấp hơn thời gian xử lý khẩn cấp cộng biên an toàn.

Dự báo chỉ đáng tin khi tốc độ tăng có tính ổn định. Cần xét batch, retention, compaction, log rotation và lịch backup; không ngoại suy một đoạn dữ liệu ngắn qua mọi chế độ tải.

### CPU, memory và saturation

CPU 90% không tự động đồng nghĩa sự cố. Nếu autoscaling còn dư địa và SLI vẫn đạt, có thể chỉ cần theo dõi. Nhưng nếu CPU throttling tăng, request latency vượt SLO, queue age tăng và replica đã chạm giới hạn scale, ngưỡng đó cho thấy khả năng phục vụ bị đe dọa.

Với memory, cần phân biệt mức sử dụng cache có thể thu hồi với áp lực bộ nhớ dẫn tới OOM hoặc paging. Với connection pool, cần xem thời gian chờ lấy kết nối và số request bị timeout, không chỉ phần trăm pool đã dùng.

## 5. Phân tầng ngưỡng và mức độ phản ứng

Một metric thường cần nhiều mức để đội vận hành có thời gian chuẩn bị và xử lý theo mức ảnh hưởng.

| Mức phản ứng | Mục đích | Kênh và thời hạn mẫu |
|---|---|---|
| Observe | Theo dõi xu hướng, chưa cần người trực hành động | Dashboard hoặc báo cáo |
| Ticket / Warning | Cần điều tra hoặc lên kế hoạch trong giờ làm việc | Ticket có owner và hạn xử lý |
| Page / Critical | Tác động đang xảy ra hoặc sắp vượt giới hạn không thể chấp nhận | On-call, xác nhận nhanh và bắt đầu ứng phó |
| Automated mitigation | Có hành động tự động an toàn đã được kiểm chứng | Scale, failover hoặc giới hạn tải theo chính sách |

Các tên mức và thời hạn là quy ước minh họa. Mỗi tổ chức cần thống nhất severity, thời gian xác nhận và escalation. Tránh tạo nhiều mức mà người nhận không hiểu khác nhau ở hành động nào.

Ngưỡng Observe và Ticket giúp phát hiện sớm các xu hướng như dung lượng đĩa giảm dần hoặc backlog tăng. Page dành cho điều kiện có nguy cơ tác động lớn và cần can thiệp ngay. Automated mitigation phù hợp với hành động có phạm vi rõ, điều kiện an toàn, giới hạn tài nguyên và cơ chế rollback.

Không nên hạ severity chỉ vì đội trực đang thiếu người hoặc chưa có runbook. Nếu tác động thực tế là nghiêm trọng, cần cải thiện lịch trực, quyền truy cập, tự động hóa và phương án dự phòng để đáp ứng rủi ro. Khả năng xử lý ảnh hưởng đến thiết kế ngưỡng và cách định tuyến, nhưng không làm thay đổi mức độ thiệt hại mà người dùng đang chịu.

## 6. Đặt ngưỡng có xét khả năng và giới hạn của đội xử lý

Một ngưỡng page chỉ hữu ích khi thông báo đến đúng người và người đó có thể hành động. Khi thiết kế, cần xác nhận:

- Đội sở hữu dịch vụ và đội phụ thuộc đã rõ chưa?
- Có lịch trực và tuyến dự phòng không?
- Người trực có quyền truy cập dashboard, logs, traces, hệ thống triển khai và công cụ giảm thiểu không?
- Runbook có nêu bước đầu tiên, điều kiện rollback và điểm escalation không?
- Biện pháp giảm thiểu mất bao lâu để có hiệu lực?
- Có giới hạn an toàn cho autoscaling, failover hoặc rate limiting không?

Nếu thời gian phản ứng thực tế dài, ngưỡng cảnh báo sớm phải chừa đủ lead time. Có thể giảm thời gian bằng cách tự động hóa thao tác lặp lại, chuẩn bị runbook, rút ngắn tuyến xác nhận hoặc bổ sung cảnh báo dự báo. Cần đo thời gian phản ứng thực tế qua sự cố và diễn tập, thay vì chỉ dựa trên giả định.

### Khả năng xử lý tự động

Một hành động tự động có thể giảm thời gian phản ứng, ví dụ tăng worker khi queue age tăng. Tuy nhiên, tự động hóa cần có giới hạn để tránh làm tình trạng xấu hơn:

- Giới hạn số replica và tốc độ scale.
- Xác minh dependency còn đủ năng lực trước khi tăng tải.
- Có cooldown để tránh scale lên xuống liên tục.
- Có điều kiện dừng hoặc rollback khi health check thất bại.
- Ghi lại hành động và kết quả để người trực kiểm tra.

Nếu scale worker làm tăng tải lên database vốn đã quá tải, biện pháp tự động có thể khuếch đại sự cố. Runbook phải nêu các điều kiện không được scale và cách xác nhận hành động có hiệu quả.

## 7. Tránh ngưỡng gây nhiễu và ngưỡng không bao giờ kích hoạt

Một ngưỡng có thể quá nhạy, tạo page lặp lại trong các đợt biến động bình thường. Ngược lại, ngưỡng quá cao hoặc thời gian duy trì quá dài có thể không bao giờ kích hoạt trước khi người dùng đã bị ảnh hưởng.

Hãy đánh giá:

- Tần suất firing trong điều kiện bình thường.
- Số cảnh báo được xác nhận là cần hành động.
- Sự cố thật nào không được phát hiện.
- Thời gian từ lúc tác động bắt đầu đến lúc cảnh báo firing.
- Tỷ lệ cảnh báo bị đóng mà không cần hành động.
- Cảnh báo có nhấp nháy quanh ngưỡng hay không.

Dùng cửa sổ ngắn và dài phù hợp với mục tiêu. Cửa sổ ngắn phát hiện tình trạng nghiêm trọng đang diễn ra; cửa sổ dài xác nhận xu hướng không phải một đợt nhiễu nhất thời. Với điều kiện phục hồi, có thể dùng hysteresis hoặc ngưỡng phục hồi riêng để tránh trạng thái firing/resolved liên tục.

Không nên thêm quá nhiều điều kiện AND để giảm false positive nếu chúng khiến sự cố thực bị bỏ sót. Cần kiểm tra các tình huống mà một tín hiệu bị mất, một dependency không phát metric hoặc một vùng bị lỗi trong khi tổng thể vẫn bình thường.

## 8. Quy trình chọn và hiệu chỉnh ngưỡng

Có thể áp dụng quy trình sau cho mỗi cảnh báo mới:

1. **Xác định cam kết cần bảo vệ:** hành vi người dùng, SLI, SLO, deadline hoặc giới hạn kỹ thuật.
2. **Định lượng tác động:** phạm vi, số lượng người dùng/giao dịch, thời lượng và khả năng mất dữ liệu.
3. **Chọn tín hiệu:** ưu tiên số đo gần với tác động; thêm tín hiệu chẩn đoán nếu cần.
4. **Phân tích dữ liệu nền:** xem chu kỳ tải, phân phối, mẫu số, mùa vụ và trường hợp thiếu dữ liệu.
5. **Tính lead time:** ước lượng thời gian phát hiện, thông báo, xác nhận và giảm thiểu; thêm biên an toàn.
6. **Chọn mức phản ứng:** dashboard, ticket, page hoặc hành động tự động.
7. **Viết runbook và định tuyến:** xác định owner, tuyến dự phòng, bước đầu tiên và điều kiện escalation.
8. **Kiểm thử:** dùng dữ liệu bình thường, dữ liệu biên, sự cố tổng hợp, traffic thấp và mất telemetry.
9. **Theo dõi và điều chỉnh:** đánh giá false positive, false negative, detection delay và khả năng hành động sau triển khai.

Một ngưỡng cần được xem lại khi SLO thay đổi, lưu lượng tăng đáng kể, kiến trúc chuyển sang xử lý bất đồng bộ, dependency mới được thêm hoặc thời gian trực/giảm thiểu thay đổi. Ghi lại lý do chọn ngưỡng và người sở hữu để lần review sau có cơ sở so sánh.

## 9. Ví dụ đặc tả ngưỡng theo tác động

Giả sử một dịch vụ xử lý thanh toán có cam kết giao dịch hợp lệ được xác nhận trong 2 phút. Đội vận hành đã đo được rằng thông báo tới on-call thường mất dưới 1 phút, người trực cần khoảng 3 phút để xác nhận và biện pháp giảm thiểu mất thêm 4 phút để có hiệu lực. Tổng thời gian phản ứng dự kiến khoảng 8 phút, chưa tính biên an toàn.

Một thiết kế ngưỡng có thể như sau:

| Tín hiệu | Observe / Ticket | Page | Hành động |
|---|---|---|---|
| Tỷ lệ giao dịch lỗi | Tăng bất thường trong cửa sổ dài, ngân sách lỗi tiêu thụ nhanh vừa phải | Burn rate cao trên cửa sổ ngắn và dài | Kiểm tra payment provider, rollback thay đổi hoặc bật phương án dự phòng |
| Queue age | Tăng liên tục, còn đủ thời gian trước deadline | Tiến gần deadline sau khi trừ thời gian xử lý | Kiểm tra worker, backlog, dependency và giới hạn scale |
| Latency provider | Vượt baseline nhưng chưa ảnh hưởng SLI | Làm SLI thanh toán vượt mục tiêu hoặc timeout tăng rõ | Chuyển tuyến dự phòng nếu được hỗ trợ |
| Disk / storage | Dự báo còn ít giờ trước khi đầy | Thời gian còn lại thấp hơn thời gian mở rộng và biên an toàn | Mở rộng dung lượng hoặc giảm tải ghi theo runbook |

Bảng này không phải bộ ngưỡng dùng chung. Giá trị thực tế cần lấy từ SLO, dữ liệu lịch sử và thời gian xử lý đã đo. Nếu đội không thể hoàn tất giảm thiểu trước deadline, cần rút ngắn thời gian phản ứng bằng tự động hóa hoặc thiết kế lại đường xử lý.

## 10. Review ngưỡng như một phần của vận hành liên tục

Ngưỡng không phải cấu hình đặt một lần rồi bỏ quên. Sau mỗi sự cố, hãy so sánh thời điểm metric vượt ngưỡng, thời điểm alert firing, lúc người trực xác nhận, lúc biện pháp giảm thiểu bắt đầu có hiệu lực và lúc SLI phục hồi.

Nếu cảnh báo quá muộn, hãy kiểm tra cửa sổ đánh giá, thời gian duy trì, lead time và liệu tín hiệu có phản ánh tác động đủ sớm không. Nếu cảnh báo quá thường xuyên, xem lại baseline, mẫu số, phạm vi, mức severity và điều kiện phục hồi. Nếu người trực nhận được thông báo nhưng không có hành động khả thi, cần sửa runbook, quyền hạn hoặc thiết kế hệ thống.

Một review tốt không chỉ hỏi “ngưỡng bao nhiêu là đúng?” mà còn hỏi “đội ngũ có đủ thời gian và khả năng làm gì sau khi ngưỡng bị vượt?”. Khi ngưỡng gắn với tác động thực tế, ngân sách lỗi, deadline và năng lực ứng phó, cảnh báo sẽ đến đúng lúc để bảo vệ người dùng và giúp đội vận hành sử dụng sự chú ý vào nơi cần thiết nhất.
