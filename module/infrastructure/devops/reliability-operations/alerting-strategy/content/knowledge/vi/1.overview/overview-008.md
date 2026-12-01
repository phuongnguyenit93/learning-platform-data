# Các thuật ngữ chính và thứ tự học chiến lược cảnh báo

Chiến lược cảnh báo (alerting strategy) xác định tín hiệu nào cần được theo dõi, khi nào tín hiệu trở thành cảnh báo, cảnh báo được gửi cho ai và người nhận cần làm gì tiếp theo. Mục tiêu là phát hiện sớm sự cố ảnh hưởng đến người dùng hoặc đe dọa mục tiêu độ tin cậy, đồng thời giữ cho thông báo đủ ít và đủ rõ để đội trực có thể phản ứng.

Một hệ thống có nhiều biểu đồ và hàng nghìn chỉ số vẫn có thể có chiến lược cảnh báo kém nếu cảnh báo không gắn với tác động, không có người sở hữu hoặc không chỉ ra bước xử lý. Ngược lại, một bộ cảnh báo tốt bắt đầu từ sức khỏe dịch vụ và SLO, sau đó mới chọn tín hiệu, ngưỡng, cách gom nhóm, quy tắc ức chế, tuyến nhận và runbook.

Sau bài học này, bạn có thể:

- Phân biệt tín hiệu, SLI, SLO, error budget, alert, notification và incident.
- Giải thích ngưỡng, cửa sổ đánh giá, thời gian chờ, mức độ nghiêm trọng và trạng thái của một alert.
- Phân biệt grouping, deduplication, inhibition và silence để giảm nhiễu.
- Đọc một tuyến định tuyến tới đội trực và xác định các nhãn cần có.
- Xây dựng runbook ngắn, kiểm thử toàn bộ đường truyền cảnh báo và đánh giá chất lượng sau khi vận hành.

## 1. Bản đồ của một chiến lược cảnh báo

Một luồng cảnh báo thường có các bước sau:

~~~mermaid
flowchart LR
    A["Tín hiệu sức khỏe dịch vụ"] --> B["SLI, SLO và error budget"]
    B --> C["Quy tắc và ngưỡng alert"]
    C --> D["Alert manager"]
    D --> E["Gom nhóm, deduplicate, inhibition"]
    E --> F["Định tuyến theo nhãn và mức độ"]
    F --> G["Đội trực nhận thông báo"]
    G --> H["Runbook, xử lý và xác minh"]
    H --> I["Kiểm thử và cải tiến"]
~~~

Các thành phần có thể nằm trong nhiều hệ thống khác nhau. Chẳng hạn, Prometheus đánh giá biểu thức và tạo alert; Alertmanager xử lý grouping, inhibition, silence và routing; một hệ thống paging hoặc chat chuyển thông báo đến người trực. Tên sản phẩm có thể thay đổi, nhưng các khái niệm và trách nhiệm trong luồng vẫn tương tự.

Điểm cần giữ xuyên suốt là mỗi cảnh báo có một mục đích vận hành: phát hiện một vấn đề có ý nghĩa, gửi đến đúng người, trong khoảng thời gian phù hợp, kèm thông tin đủ để bắt đầu hành động.

## 2. Thuật ngữ về sức khỏe dịch vụ và độ tin cậy

| Thuật ngữ | Ý nghĩa | Cách dùng khi thiết kế cảnh báo |
|---|---|---|
| Telemetry | Dữ liệu quan sát được từ hệ thống, như metrics, logs, traces và kết quả health check. | Là nguồn tín hiệu để đánh giá dịch vụ. |
| Signal | Một phép đo hoặc sự kiện phản ánh trạng thái của dịch vụ. | Chọn tín hiệu có liên hệ với trải nghiệm người dùng hoặc khả năng vận hành. |
| SLI (Service Level Indicator) | Chỉ số đo một khía cạnh cụ thể của chất lượng dịch vụ. | Ví dụ: tỷ lệ request thành công, độ trễ p95 hoặc tỷ lệ tác vụ hoàn tất đúng hạn. |
| SLO (Service Level Objective) | Mục tiêu định lượng cho một SLI trong một khoảng thời gian. | Dùng làm cơ sở xác định mức độ suy giảm cần cảnh báo. |
| SLA (Service Level Agreement) | Cam kết dịch vụ với khách hàng hoặc bên liên quan, có thể kèm điều khoản và hệ quả hợp đồng. | Không nên xem SLA là ngưỡng alert trực tiếp; SLO nội bộ thường cần đủ dư địa để xử lý trước khi vi phạm SLA. |
| Error budget | Mức lỗi hoặc suy giảm được phép trong kỳ SLO. | Giúp đánh giá tốc độ tiêu thụ ngân sách độ tin cậy và ưu tiên phản ứng. |
| Burn rate | Tốc độ tiêu thụ error budget so với tốc độ tiêu thụ đều trong toàn kỳ SLO. | Dùng để phát hiện một sự cố đang tiêu hao ngân sách nhanh. |
| Threshold | Ngưỡng mà điều kiện đo lường vượt qua hoặc đi xuống dưới. | Phải gắn với mức ảnh hưởng, tải thực tế và mục tiêu dịch vụ. |
| Evaluation window | Khoảng dữ liệu dùng để tính điều kiện alert, ví dụ 5 phút hoặc 1 giờ. | Cửa sổ ngắn phản ứng nhanh nhưng dễ nhiễu; cửa sổ dài ổn định hơn nhưng phát hiện chậm hơn. |

### SLI, SLO và error budget liên hệ với nhau thế nào?

Giả sử dịch vụ checkout đặt SLO tỷ lệ request thành công là 99,9% trong 30 ngày. Với SLI dựa trên request, tỷ lệ lỗi cho phép tương ứng là 0,1% request đủ điều kiện trong kỳ đó. Phần 0,1% này là error budget. Nếu tỷ lệ lỗi thực tế tăng lên 2%, tốc độ tiêu thụ ngân sách xấp xỉ:

~~~text
burn rate = tỷ lệ lỗi thực tế / tỷ lệ lỗi cho phép
          = 2% / 0,1%
          = 20 lần
~~~

Burn rate bằng 20 nghĩa là ngân sách đang bị tiêu thụ nhanh gấp 20 lần tốc độ đều. Đây là tín hiệu mạnh để điều tra, nhưng quyết định page hay ticket còn phụ thuộc cửa sổ đo, độ tin cậy của dữ liệu, phạm vi người dùng bị ảnh hưởng và chính sách trực của tổ chức.

Không nhầm lẫn SLI với ngưỡng cảnh báo. SLI mô tả cách đo; SLO mô tả mục tiêu; ngưỡng alert là điều kiện vận hành để yêu cầu con người hành động. Một SLO có thể cần nhiều quy tắc cảnh báo với cửa sổ và mức độ khác nhau.

### Những tín hiệu thường gặp

- **Errors:** request thất bại, mã lỗi, tác vụ bị từ chối hoặc job không hoàn thành.
- **Latency:** thời gian phản hồi, thường quan sát nhiều phân vị như p50, p95 và p99.
- **Traffic:** lưu lượng request, số tác vụ hoặc số sự kiện. Lưu lượng bất thường có thể cho thấy tải tăng hoặc luồng vào bị gián đoạn.
- **Saturation:** mức sử dụng tài nguyên có giới hạn như CPU, bộ nhớ, connection pool, hàng đợi hoặc dung lượng đĩa.
- **Availability / health check:** khả năng truy cập và thực hiện được luồng chức năng quan trọng.
- **Business signal:** tỷ lệ thanh toán thành công, đơn hàng được tạo hoặc giao dịch hoàn tất. Đây thường là tín hiệu gần trải nghiệm người dùng hơn chỉ số hạ tầng.

Bốn tín hiệu errors, latency, traffic và saturation là điểm khởi đầu hữu ích, nhưng không phải danh sách đầy đủ cho mọi dịch vụ. Hãy bổ sung tín hiệu nghiệp vụ và kiểm tra tổng thể từ bên ngoài khi chúng phản ánh rủi ro mà metrics nội bộ không nhìn thấy.

## 3. Alert, notification và incident

Các thuật ngữ sau mô tả những lớp khác nhau của quy trình:

| Thuật ngữ | Ý nghĩa |
|---|---|
| Alert rule | Quy tắc đánh giá dữ liệu và xác định điều kiện cần phát cảnh báo. |
| Alert instance | Một alert cụ thể được tạo từ quy tắc cùng tập nhãn xác định nó, chẳng hạn dịch vụ, môi trường và cluster. |
| Pending | Điều kiện đã đúng nhưng chưa kéo dài đủ thời gian cấu hình để chuyển sang firing. |
| Firing | Điều kiện đã thỏa mãn thời gian chờ; alert đang hoạt động và có thể được gửi đi. |
| Resolved | Điều kiện không còn đúng và alert đã kết thúc. |
| Notification | Thông báo được gửi qua pager, email, chat, webhook hoặc hệ thống ticket. Một alert có thể tạo nhiều notification theo chính sách nhắc lại hoặc thay đổi nhóm. |
| Incident | Sự kiện vận hành cần phối hợp để khôi phục hoặc hạn chế tác động. Một incident có thể liên quan đến nhiều alert. |
| Receiver | Đích nhận notification, ví dụ tích hợp paging của đội checkout hoặc kênh chat của đội nền tảng. |
| Route | Quy tắc chọn receiver dựa trên nhãn và cấu trúc tuyến. |
| On-call | Người hoặc nhóm đang chịu trách nhiệm tiếp nhận và phản ứng trong một ca trực. |
| Escalation policy | Quy tắc chuyển cấp khi người trực chính không xác nhận hoặc không xử lý trong thời gian quy định. |
| Runbook | Hướng dẫn thực hành để hiểu, chẩn đoán, giảm tác động và xác minh việc khôi phục. |

Một alert firing không nhất thiết đồng nghĩa với một incident lớn. Ví dụ, cảnh báo một worker có CPU cao có thể chỉ cần theo dõi hoặc tạo ticket. Ngược lại, một incident thanh toán thất bại có thể đồng thời kích hoạt alert về tỷ lệ lỗi, độ trễ và hàng đợi. Đội trực cần nhìn thấy bức tranh chung thay vì xử lý từng thông báo như một sự cố độc lập.

## 4. Thiết kế alert có thể hành động

Một alert có thể hành động (actionable alert) giúp người nhận trả lời được bốn câu hỏi:

1. Dịch vụ hoặc luồng người dùng nào đang gặp vấn đề?
2. Mức độ ảnh hưởng và phạm vi ảnh hưởng là gì?
3. Vì sao hệ thống cho rằng cần hành động ngay lúc này?
4. Tôi nên bắt đầu kiểm tra hoặc giảm thiểu tác động ở đâu?

Trước khi tạo alert, hãy xác định:

- **Triệu chứng (symptom):** điều người dùng hoặc SLO đang trải qua, như tỷ lệ request lỗi tăng.
- **Nguyên nhân (cause):** yếu tố có thể gây ra triệu chứng, như CPU cao, database chậm hoặc pool kết nối cạn.
- **Đối tượng sở hữu:** đội có quyền và năng lực xử lý.
- **Hành động dự kiến:** page để xử lý ngay, tạo ticket trong giờ làm việc hay chỉ hiển thị trên dashboard.

Nên ưu tiên cảnh báo theo triệu chứng và tác động người dùng. Cảnh báo nguyên nhân vẫn hữu ích khi nó dự báo một nguy cơ sắp xảy ra hoặc có hành động rõ ràng. Ví dụ, CPU ở mức cao trong thời gian ngắn chưa chắc cần page nếu dịch vụ vẫn đáp ứng SLO; nhưng hàng đợi tăng liên tục và thời gian xử lý dự kiến vượt giới hạn có thể cần cảnh báo trước khi request bắt đầu thất bại.

### Chọn ngưỡng và cửa sổ đánh giá

Không có một ngưỡng đúng cho mọi dịch vụ. Khi chọn ngưỡng, cần xét:

- Mục tiêu SLO và mức error budget còn lại.
- Tỷ lệ lỗi, độ trễ hoặc mức bão hòa thực tế ở tải bình thường.
- Số lượng mẫu tối thiểu để tỷ lệ đo có ý nghĩa.
- Thời gian hệ thống có thể chịu được tình trạng đó trước khi người dùng bị ảnh hưởng.
- Độ trễ của pipeline metrics và thời gian cần để đội trực phản ứng.

Ngưỡng cố định phù hợp với giới hạn có ý nghĩa rõ, như dung lượng đĩa gần đầy. SLO burn rate phù hợp khi cần liên hệ cảnh báo với ngân sách độ tin cậy. Phát hiện bất thường (anomaly detection) có thể giúp tìm thay đổi so với hành vi nền, nhưng cần kiểm soát mùa vụ, biến động tải và tỷ lệ cảnh báo sai.

Trường **for** trong một số hệ thống đánh giá alert, chẳng hạn Prometheus, yêu cầu điều kiện đúng liên tục trong một khoảng thời gian trước khi alert chuyển sang firing. Nó giúp lọc dao động ngắn. Thời gian chờ quá dài có thể làm phát hiện trễ; quá ngắn có thể tạo nhiều cảnh báo thoáng qua. Chọn cửa sổ dựa trên tốc độ tác động và thời gian phản ứng cần thiết.

Nếu dịch vụ ít traffic, tỷ lệ lỗi có thể dao động mạnh chỉ vì một vài request. Hãy đặt điều kiện lưu lượng tối thiểu, dùng cửa sổ dài hơn hoặc kiểm tra số lượng lỗi tuyệt đối. Đồng thời, thiết kế một alert riêng cho trường hợp không có traffic hoặc health check thất bại; điều kiện tỷ lệ lỗi không thể phát hiện đáng tin cậy mọi trường hợp không có dữ liệu.

### Severity là mức độ cần phản ứng

Tên mức độ có thể khác nhau giữa tổ chức. Một quy ước mẫu:

| Mức độ | Phản ứng kỳ vọng | Ví dụ |
|---|---|---|
| **page / critical** | Đánh thức người trực ngay vì có tác động lớn hoặc rủi ro vi phạm SLO nhanh. | Checkout không xử lý được request; burn rate cao trên các cửa sổ liên quan. |
| **ticket / warning** | Ghi nhận và xử lý trong giờ làm việc hoặc theo SLA nội bộ của đội. | Dung lượng đang giảm dần nhưng còn đủ thời gian xử lý. |
| **info** | Theo dõi trên dashboard hoặc báo cáo, không yêu cầu phản ứng ngay. | Một thay đổi tải đã được dự kiến và chưa ảnh hưởng SLO. |

Severity phải thể hiện mức độ khẩn cấp và hành động cần thiết, không chỉ độ lớn của một con số. Đừng gắn page cho mọi cảnh báo chỉ để bảo đảm có người nhìn thấy; cách làm đó làm giảm khả năng đội trực nhận ra tín hiệu quan trọng.

## 5. Nhãn, nội dung và trạng thái của alert

Nhãn (labels) xác định alert và thường được dùng để nhóm, lọc và định tuyến. Một tập nhãn cơ bản có thể gồm:

- **service:** tên dịch vụ hoặc thành phần.
- **team:** đội sở hữu.
- **env:** môi trường như production hoặc staging.
- **cluster** hoặc **region:** phạm vi triển khai khi cần.
- **severity:** mức độ phản ứng.

Giữ nhãn ổn định và có số lượng giá trị hữu hạn. Tránh đưa request_id, user_id, URL đầy đủ, timestamp hoặc nội dung lỗi tự do vào labels. Những giá trị biến thiên liên tục làm tăng cardinality, tạo nhiều alert instance và khiến grouping, routing khó kiểm soát. Đưa chi tiết thay đổi theo từng lần đánh giá vào annotations hoặc liên kết tới log/trace phù hợp.

Annotations cung cấp nội dung cho người nhận, thường gồm:

- **summary:** một câu mô tả vấn đề.
- **description:** điều kiện, giá trị hiện tại, phạm vi và thời gian quan sát.
- **runbook_url:** liên kết tới hướng dẫn xử lý.
- Liên kết dashboard hoặc truy vấn hỗ trợ điều tra.

Nội dung cần ngắn, cụ thể và tránh kết luận nguyên nhân khi dữ liệu mới chỉ cho thấy triệu chứng. Một alert về tỷ lệ lỗi nên nói rõ tỷ lệ, cửa sổ và dịch vụ bị ảnh hưởng; không nên khẳng định database là nguyên nhân nếu chưa có bằng chứng.

Ví dụ quy tắc Prometheus minh họa cho dịch vụ checkout:

~~~yaml
groups:
  - name: checkout-slo
    rules:
      - alert: CheckoutHigh5xxRate
        expr: |
          (
            sum by (cluster) (rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
            /
            sum by (cluster) (rate(http_requests_total{service="checkout"}[5m]))
          ) > 0.02
          and
          sum by (cluster) (rate(http_requests_total{service="checkout"}[5m])) > 1
        for: 5m
        labels:
          service: checkout
          team: checkout
          env: production
          severity: page
        annotations:
          summary: "Tỷ lệ lỗi 5xx của checkout đang cao"
          description: "Tỷ lệ 5xx vượt 2% trong 5 phút với lưu lượng trên 1 request/giây."
          runbook_url: "https://runbooks.example.internal/checkout/high-5xx"
~~~

Đây là ví dụ về cấu trúc, không phải ngưỡng dùng chung cho mọi hệ thống. Giả sử metric có tên và labels như trong biểu thức; cần điều chỉnh theo instrumentation thực tế. Phép tổng hợp giữ lại nhãn cluster để mỗi cụm có alert riêng; metric cần có nhãn này hoặc được thay bằng nhãn phân vùng tương ứng. Ngưỡng 2%, điều kiện traffic trên 1 request/giây và for 5m chỉ là giá trị minh họa. Trong môi trường thật, hãy đối chiếu với SLO, phân bố traffic, mức độ ảnh hưởng và thời gian phản ứng. Điều kiện traffic tối thiểu cũng có nghĩa là trường hợp không có request cần một phép kiểm tra riêng.

## 6. Các kỹ thuật giảm nhiễu

Giảm nhiễu không có nghĩa là che giấu sự cố. Mục tiêu là để đội trực nhận được số thông báo phù hợp với số tình huống cần hành động, nhưng vẫn giữ được thông tin về phạm vi và mức độ ảnh hưởng.

| Kỹ thuật | Cách hoạt động | Câu hỏi cần trả lời |
|---|---|---|
| Deduplication | Nhận diện các notification lặp lại của cùng alert hoặc cùng nhóm trạng thái để tránh gửi lại không cần thiết. | Đây có phải cùng một alert/group đã được thông báo và chưa có thay đổi đáng kể? |
| Grouping | Gom nhiều alert liên quan thành một notification theo các nhãn được chọn. | Những alert nào nên được nhìn như một sự cố hoặc một đợt ảnh hưởng? |
| Inhibition | Tạm ức chế alert đích khi một alert nguồn có mức độ cao hơn đang firing và các nhãn liên hệ khớp nhau. | Alert nào trở nên ít hữu ích khi đã có alert nghiêm trọng hơn mô tả cùng sự cố? |
| Silence | Tạm thời bỏ qua notification khớp bộ điều kiện đã khai báo, thường có thời hạn. | Có bảo trì hoặc tình huống đã biết nào cần tạm ngừng gửi thông báo? |

### Grouping

Ví dụ, khi một dịch vụ có nhiều replica cùng gặp lỗi, đội trực thường cần một notification cho dịch vụ và cluster thay vì một notification cho từng pod. Các nhãn thường dùng trong group_by là alertname, service, cluster và env.

Các tham số thường gặp:

- **group_wait:** chờ một khoảng ngắn trước notification đầu tiên để các alert liên quan có thời gian xuất hiện và được gom lại.
- **group_interval:** khoảng chờ trước khi gửi cập nhật cho một group đã được thông báo.
- **repeat_interval:** khoảng thời gian trước khi nhắc lại nếu group vẫn còn firing.

Nếu group theo quá ít nhãn, những sự cố không liên quan có thể bị gộp chung. Nếu group theo quá nhiều nhãn, đặc biệt nhãn có giá trị biến thiên cao, mỗi alert có thể tạo thành một group riêng và mất tác dụng giảm nhiễu. Hãy chọn nhãn phản ánh ranh giới xử lý của đội.

### Inhibition

Giả sử CheckoutUnavailable ở mức page đã báo dịch vụ checkout không thể phục vụ. Các cảnh báo ticket về tỷ lệ lỗi hoặc độ trễ của cùng dịch vụ có thể không cần gửi riêng trong lúc sự cố lớn đang diễn ra. Inhibition có thể ức chế alert mức thấp nếu alert nguồn đang firing và các nhãn như env, cluster, service bằng nhau.

Inhibition không xóa alert nguồn hoặc alert đích khỏi hệ thống quan sát; nó điều khiển việc gửi notification. Quy tắc quá rộng có thể che mất vấn đề độc lập. Hãy giới hạn bằng các nhãn thể hiện cùng phạm vi ảnh hưởng, và kiểm tra cả trường hợp alert nguồn đã resolved.

### Silence

Silence thường dùng cho cửa sổ bảo trì hoặc một tình huống đã biết cần tạm dừng thông báo. Mỗi silence nên có matcher cụ thể, thời điểm hết hạn, người tạo và lý do. Tránh silence không thời hạn hoặc matcher quá rộng như chỉ khớp severity=page, vì chúng có thể che cả sự cố mới.

Silence là thao tác vận hành có chủ đích và cần được rà soát. Nó không thay thế việc sửa ngưỡng sai, grouping kém hoặc alert không có người sở hữu.

## 7. Định tuyến đến đúng đội trực

Routing chọn nơi nhận dựa trên labels và cấu trúc route. Để routing đáng tin cậy, mỗi alert cần có team, service, env và severity phù hợp với quy ước của tổ chức.

Một tuyến định tuyến minh họa:

~~~yaml
route:
  receiver: default
  group_by: ['alertname', 'env', 'cluster', 'service']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: checkout-oncall
      matchers:
        - team="checkout"
        - severity="page"
    - receiver: checkout-ticket
      matchers:
        - team="checkout"
        - severity="ticket"

inhibit_rules:
  - source_matchers:
      - alertname="CheckoutUnavailable"
      - severity="page"
    target_matchers:
      - team="checkout"
      - severity="ticket"
    equal: ['env', 'cluster', 'service']
~~~

Đoạn trên chỉ minh họa phần route và inhibition; các receiver default, checkout-oncall và checkout-ticket phải được khai báo với tích hợp nhận thông báo thực tế trong cấu hình đầy đủ. Cú pháp matcher cần phù hợp phiên bản Alertmanager đang dùng.

Khi đọc hoặc thiết kế routing, hãy xác minh:

1. Alert có đủ labels để khớp route không?
2. Route mặc định xử lý alert không khớp nhánh cụ thể như thế nào?
3. Page có đến hệ thống paging của đội đang trực không?
4. Ticket có đến đúng hàng đợi và có người chịu trách nhiệm không?
5. Nếu người trực không xác nhận, escalation policy có chuyển đến người dự phòng không?
6. Notification có chứa tên dịch vụ, môi trường, mức độ, summary và runbook không?

Quyền sở hữu phải rõ ràng. Một cảnh báo không có đội nhận thường bị chuyển tiếp nhiều lần hoặc bị bỏ qua. Khi dịch vụ có nhiều thành phần, xác định đội sở hữu theo ranh giới xử lý thực tế và ghi rõ cách chuyển cấp nếu cần hỗ trợ từ đội khác.

## 8. Runbook giúp biến cảnh báo thành hành động

Runbook là hướng dẫn ngắn cho người đang xử lý, thường được liên kết trực tiếp từ notification. Một runbook tốt không cần dự đoán mọi nguyên nhân; nó giúp người trực bắt đầu từ những kiểm tra có giá trị cao và giảm tác động an toàn.

Một runbook cơ bản nên có:

1. **Mục đích và tác động:** alert biểu thị điều gì, người dùng hoặc luồng nghiệp vụ nào có thể bị ảnh hưởng.
2. **Điều kiện kích hoạt:** ngưỡng, cửa sổ, labels quan trọng và các trường hợp có thể tạo cảnh báo sai.
3. **Kiểm tra ban đầu:** dashboard, truy vấn metrics, log hoặc trace cần mở; cách xác định phạm vi ảnh hưởng.
4. **Hướng xử lý:** các bước giảm thiểu đã được phê duyệt, thứ tự thực hiện và điều kiện dừng.
5. **Rollback hoặc escalation:** khi nào hoàn tác thay đổi, khi nào gọi đội phụ trách database, network hoặc nền tảng.
6. **Xác minh phục hồi:** SLI/SLO nào phải trở lại bình thường, trong bao lâu và cách xác nhận alert đã resolved.
7. **Liên hệ và quyền sở hữu:** đội chịu trách nhiệm, kênh hỗ trợ và ngày rà soát gần nhất.

Các bước thay đổi dữ liệu, xóa tài nguyên hoặc can thiệp production cần nêu rõ điều kiện và quyền hạn áp dụng. Không nên đưa một lệnh nguy hiểm vào runbook mà thiếu bước kiểm tra tác động và cách hoàn tác.

## 9. Thứ tự học và triển khai một chiến lược cảnh báo

Thứ tự dưới đây giúp xây dựng từ hiểu dịch vụ đến vận hành và cải tiến. Mỗi bước tạo đầu ra cần thiết cho bước tiếp theo.

| Bước | Nội dung học và thực hiện | Đầu ra cần có |
|---|---|---|
| 1. Hiểu dịch vụ | Vẽ luồng người dùng quan trọng, dependency, ranh giới service và đội sở hữu. | Sơ đồ phụ thuộc, danh sách luồng quan trọng và owner. |
| 2. Định nghĩa độ tin cậy | Chọn SLI, đặt SLO, xác định kỳ đo và error budget. | Tài liệu SLI/SLO có cách tính và nguồn dữ liệu rõ ràng. |
| 3. Chọn tín hiệu | Liên hệ errors, latency, traffic, saturation, health check và tín hiệu nghiệp vụ với SLI. | Danh sách tín hiệu có dashboard và chủ sở hữu. |
| 4. Thiết kế alert rule | Chọn ngưỡng, cửa sổ, thời gian chờ, điều kiện traffic tối thiểu và severity. | Bộ rule có mô tả tác động và hành động dự kiến. |
| 5. Chuẩn hóa labels và annotations | Xác định nhãn ổn định cho routing/grouping và nội dung notification. | Quy ước labels, summary, description và runbook link. |
| 6. Giảm nhiễu | Chọn group_by, thời gian group, dedup, inhibition và cách dùng silence. | Cấu hình giảm nhiễu đã được kiểm thử với các tình huống liên quan. |
| 7. Định tuyến và trực | Ánh xạ team/severity tới receiver, ca trực và escalation policy. | Bảng ownership và tuyến nhận đã xác nhận. |
| 8. Viết runbook | Viết kiểm tra ban đầu, giảm thiểu, escalation và xác minh phục hồi. | Runbook có thể thực hiện được bởi người trực không trực tiếp xây dịch vụ. |
| 9. Kiểm thử đầu cuối | Kiểm tra rule, trạng thái, grouping, inhibition, routing và việc nhận notification. | Bằng chứng kiểm thử cho toàn bộ đường truyền. |
| 10. Đánh giá định kỳ | Rà soát page sai, alert không hành động, sự cố không được phát hiện và thời gian phản ứng. | Danh sách cải tiến có người phụ trách và thời hạn. |

Không nên bắt đầu bằng việc tạo thật nhiều rule từ mọi metric đang có. Bắt đầu từ một vài luồng người dùng quan trọng, thiết kế tín hiệu và đường xử lý cho chúng, rồi mở rộng theo rủi ro và năng lực trực.

## 10. Kiểm thử toàn bộ đường truyền cảnh báo

Kiểm thử cú pháp rule chỉ xác nhận một phần. Một cảnh báo chỉ có giá trị vận hành khi điều kiện được đánh giá đúng, notification đi qua các bộ lọc cần thiết và đến được người có thể hành động.

Một vòng kiểm thử nên xác minh các chặng sau:

1. **Rule:** biểu thức chạy được, truy vấn trả về dữ liệu đúng và điều kiện kích hoạt đúng với dữ liệu thử.
2. **State:** alert chuyển từ inactive sang pending, firing và resolved đúng theo ngưỡng cùng thời gian chờ.
3. **Labels:** labels có đủ team, service, env, severity và không chứa giá trị động không cần thiết.
4. **Grouping và dedup:** nhiều alert cùng tình huống được gom hợp lý; notification lặp không tạo nhiễu.
5. **Inhibition và silence:** chỉ các alert khớp điều kiện dự kiến bị ức chế hoặc tạm ngừng thông báo; alert độc lập vẫn được gửi.
6. **Routing:** page, ticket và route mặc định đi tới đúng receiver.
7. **Delivery:** pager, chat, webhook hoặc hệ thống ticket thực sự nhận được nội dung; liên kết runbook mở được.
8. **Acknowledgement và escalation:** người trực có thể xác nhận; quá trình chuyển cấp hoạt động khi không có phản hồi.
9. **Recovery:** khi điều kiện hết, alert resolved và trạng thái thông báo được cập nhật phù hợp.

Với Prometheus, promtool check rules giúp kiểm tra rule và promtool test rules hỗ trợ kiểm thử rule bằng bộ dữ liệu mẫu. Với Alertmanager, amtool check-config có thể kiểm tra cấu hình. Các lệnh này cần chạy trong quy trình CI hoặc môi trường phù hợp với phiên bản công cụ đang triển khai.

Để xác minh delivery, hãy dùng staging, receiver thử nghiệm hoặc một alert tổng hợp có nhãn nhận diện rõ. Kiểm tra nội dung nhận được và hành vi khi có nhiều alert đồng thời. Không dùng một đợt thử nghiệm chưa kiểm soát để page ca trực production. Hãy kiểm tra riêng trường hợp không có traffic, mất telemetry hoặc exporter ngừng hoạt động vì các trường hợp này có thể khiến rule dựa trên tỷ lệ lỗi không phát hiện được vấn đề.

## 11. Đánh giá chất lượng sau khi vận hành

Theo dõi số lượng alert là chưa đủ. Hãy xem xét chất lượng và kết quả phản ứng:

- **Actionability:** bao nhiêu alert dẫn đến một hành động cụ thể?
- **False positive:** bao nhiêu alert firing nhưng không có vấn đề cần xử lý?
- **Missed detection:** có incident nào xảy ra mà không có alert phù hợp?
- **Time to acknowledge:** mất bao lâu để người trực xác nhận?
- **Time to mitigate / recover:** mất bao lâu để giảm tác động và khôi phục?
- **Page load:** mỗi ca trực nhận bao nhiêu page và có tập trung vào một số dịch vụ không?
- **Runbook usefulness:** người trực có làm theo được hướng dẫn và tìm được đúng dashboard không?
- **Suppression quality:** inhibition hoặc silence có từng che một vấn đề độc lập không?

Sau incident, hãy kiểm tra alert nào đã phát, alert nào bị ức chế, notification có đến đúng đội không và runbook có giúp rút ngắn thời gian xử lý không. Với alert không tạo hành động, xem lại ngưỡng, severity, ownership hoặc chuyển nó sang ticket/dashboard. Với incident không có alert, bổ sung SLI hoặc tín hiệu phù hợp và kiểm tra lại đường truyền.

## 12. Lỗi thiết kế thường gặp

- Cảnh báo mọi dao động metric mà không liên hệ với tác động người dùng.
- Dùng một ngưỡng cho mọi môi trường, dịch vụ hoặc mức tải.
- Đặt thời gian chờ quá ngắn khiến dao động thoáng qua tạo page, hoặc quá dài khiến phát hiện chậm.
- Dùng labels có cardinality cao làm nổ số alert instance và group.
- Group theo quá nhiều nhãn khiến mỗi instance thành một notification riêng.
- Inhibit theo nhãn quá rộng và vô tình che vấn đề độc lập.
- Tạo silence không thời hạn hoặc không ghi lý do.
- Không có route mặc định, team owner hoặc escalation policy.
- Notification thiếu phạm vi ảnh hưởng, dashboard hoặc runbook.
- Chỉ kiểm tra rule mà không kiểm tra notification thực sự tới người trực.
- Không có cách phát hiện mất telemetry hoặc không có traffic.

## 13. Checklist trước khi đưa alert vào production

- [ ] Alert gắn với tác động người dùng, SLI/SLO hoặc một nguy cơ vận hành có hành động rõ ràng.
- [ ] Ngưỡng, cửa sổ, thời gian chờ và điều kiện traffic đã được giải thích bằng dữ liệu.
- [ ] Severity phản ánh thời gian phản ứng cần thiết.
- [ ] Labels ổn định và đủ để xác định service, team, environment và receiver.
- [ ] Summary, description, dashboard và runbook link có ích cho người nhận.
- [ ] Grouping, dedup và inhibition đã được kiểm thử với các alert liên quan và độc lập.
- [ ] Silence có matcher cụ thể, người tạo, lý do và thời điểm hết hạn.
- [ ] Route, receiver, ca trực và escalation đã được xác nhận.
- [ ] Đã thử đường truyền từ rule đến notification và acknowledgement.
- [ ] Có cách phát hiện mất dữ liệu quan sát, mất traffic hoặc exporter ngừng hoạt động.
- [ ] Có người sở hữu và lịch rà soát chất lượng alert.

## Kết luận

Học chiến lược cảnh báo theo trình tự: hiểu dịch vụ và trải nghiệm người dùng, xác định SLI/SLO, chọn tín hiệu, thiết kế rule và severity, chuẩn hóa nhãn, giảm nhiễu, định tuyến, viết runbook, rồi kiểm thử và cải tiến. Các thuật ngữ như threshold, burn rate, grouping, inhibition hay receiver chỉ phát huy tác dụng khi chúng cùng phục vụ một quy trình phản ứng rõ ràng. Một cảnh báo tốt giúp đúng người hiểu đúng vấn đề và bắt đầu hành động đúng lúc.
