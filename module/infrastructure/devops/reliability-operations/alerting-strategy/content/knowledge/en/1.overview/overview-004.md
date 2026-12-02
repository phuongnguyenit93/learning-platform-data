# Luồng từ tín hiệu đến phát hiện, thông báo và hành động

Trong vận hành dịch vụ, một cảnh báo chỉ có giá trị khi nó giúp người chịu trách nhiệm nhận ra một vấn đề có ý nghĩa, hiểu mức độ ảnh hưởng và bắt đầu hành động phù hợp. Một biểu đồ vượt ngưỡng hoặc một thông báo được gửi thành công chưa đủ để chứng minh hệ thống cảnh báo đang hoạt động tốt. Cần có một luồng hoàn chỉnh từ dữ liệu quan sát được đến quyết định xử lý, rồi xác nhận rằng dịch vụ đã phục hồi.

Trong phạm vi **DEVOPS_ALERTING_STRATEGY**, luồng này được thiết kế dựa trên sức khỏe dịch vụ, SLO và tác động tới người dùng. Các ngưỡng phát hiện cần phản ánh mức độ khẩn cấp; grouping, deduplication và inhibition giúp giảm nhiễu; routing đưa thông báo đến đúng đội trực; runbook hướng dẫn hành động; kiểm thử đầu cuối xác nhận tín hiệu thực sự đến được người có trách nhiệm.

## 1. Bức tranh tổng thể

Một luồng cảnh báo vận hành thường có các chặng sau:

```mermaid
flowchart TD
    A[Ứng dụng và hạ tầng] --> B[Metrics, logs, traces, synthetic checks]
    B --> C[Chuẩn hóa tín hiệu và nhãn]
    C --> D[Rule và đánh giá SLI/SLO]
    D --> E{Điều kiện cảnh báo?}
    E -- Chưa --> F[Tiếp tục quan sát]
    F --> D
    E -- Có --> G[Pending rồi Firing]
    G --> H[Deduplicate, group, inhibit, silence]
    H --> I[Routing theo dịch vụ, đội và mức độ]
    I --> J[Pager, ticket hoặc kênh thông tin]
    J --> K[Người trực xác nhận và phân loại]
    K --> L[Runbook và hành động khắc phục]
    L --> M[Kiểm tra phục hồi và đóng sự cố]
    M --> N[Đánh giá, điều chỉnh rule và runbook]
    N --> D
```

Mỗi chặng có một câu hỏi cần trả lời:

| Chặng | Câu hỏi vận hành | Kết quả cần có |
|---|---|---|
| Thu thập tín hiệu | Dịch vụ đang hoạt động ra sao? | Dữ liệu đủ mới, đúng nhãn và có thể truy nguyên |
| Phát hiện | Điều gì cho thấy người dùng hoặc SLO đang bị ảnh hưởng? | Điều kiện cảnh báo có ý nghĩa, có thời gian xác nhận |
| Xử lý cảnh báo | Nhiều tín hiệu có cùng một nguyên nhân không? | Sự kiện được gom, loại trùng hoặc ức chế hợp lý |
| Định tuyến | Ai có trách nhiệm xử lý và cần phản hồi nhanh đến mức nào? | Thông báo đến đúng đội và đúng kênh |
| Hành động | Người trực cần làm gì tiếp theo? | Runbook, người nhận trách nhiệm và tiêu chí phục hồi rõ ràng |
| Phản hồi | Cảnh báo có giúp xử lý nhanh hơn không? | Dữ liệu để cải thiện ngưỡng, routing và quy trình |

Luồng cần hoạt động cả khi sự cố xảy ra ngoài giờ làm việc. Vì vậy, việc gửi thông báo phải có người nhận, cơ chế xác nhận, đường escalation khi không có phản hồi và cách kiểm tra rằng chính hệ thống cảnh báo vẫn khỏe mạnh.

## 2. Thu thập và chọn tín hiệu có ý nghĩa

Tín hiệu là dữ liệu quan sát được từ ứng dụng, nền tảng và trải nghiệm người dùng. Các loại dữ liệu thường bổ trợ cho nhau:

| Loại tín hiệu | Dùng để làm gì | Ví dụ |
|---|---|---|
| Metrics | Phát hiện xu hướng và điều kiện định lượng | Tỷ lệ lỗi HTTP, độ trễ p95, số request, mức sử dụng CPU |
| Logs | Giải thích sự kiện cụ thể và lỗi phát sinh | Exception, mã lỗi, thông tin một lần xử lý thất bại |
| Traces | Tìm đoạn xử lý gây chậm hoặc lỗi trong một request | Span gọi cơ sở dữ liệu mất nhiều thời gian |
| Synthetic checks | Kiểm tra luồng quan trọng từ góc nhìn bên ngoài | Đăng nhập hoặc tạo đơn hàng thử nghiệm thất bại |
| Sự kiện thay đổi | Đặt tín hiệu vào ngữ cảnh vận hành | Triển khai phiên bản mới, thay đổi cấu hình, mở rộng cụm |

Metrics thường phù hợp để kích hoạt cảnh báo vì có thể tổng hợp, tính tỷ lệ và đánh giá theo cửa sổ thời gian. Logs và traces thường giúp người trực điều tra sau khi cảnh báo đã kích hoạt. Synthetic checks hữu ích khi metrics nội bộ vẫn bình thường nhưng người dùng không thể hoàn thành một hành trình quan trọng.

Nên bắt đầu từ các tín hiệu phản ánh trải nghiệm người dùng. Với dịch vụ HTTP, nhóm chỉ số RED gồm **Rate** (lưu lượng), **Errors** (lỗi) và **Duration** (thời gian xử lý) giúp nhận ra dịch vụ có đang phục vụ request hay không, request có thất bại hay không và người dùng phải chờ bao lâu. Với tài nguyên, nhóm USE gồm **Utilization** (mức sử dụng), **Saturation** (mức tranh chấp hoặc hàng đợi) và **Errors** (lỗi) giúp phát hiện nguy cơ năng lực.

Không nên biến mọi chỉ số tài nguyên thành cảnh báo khẩn cấp. CPU cao trong thời gian ngắn có thể không gây ảnh hưởng; tỷ lệ lỗi tăng hoặc độ trễ vượt SLO mới là bằng chứng trực tiếp hơn về tác động. Chỉ số tài nguyên vẫn quan trọng để phát hiện sớm nguy cơ cạn năng lực, nhưng mức độ và kênh xử lý cần phù hợp với thời gian còn lại trước khi người dùng bị ảnh hưởng.

### Chất lượng dữ liệu đầu vào

Trước khi viết rule, cần xác nhận:

- Dữ liệu được thu thập liên tục và có timestamp hợp lệ.
- Nhãn `service`, `environment`, `cluster` và `team` nhất quán giữa các nguồn liên quan.
- Các metric dạng bộ đếm được tính tốc độ bằng cửa sổ đủ dài để tránh nhiễu do ít mẫu.
- Phân biệt rõ giá trị bằng không với dữ liệu bị thiếu. Không có mẫu không đồng nghĩa với dịch vụ khỏe mạnh.
- Nhãn không chứa các giá trị có cardinality quá cao như request ID, user ID hoặc URL tùy biến.
- Có tín hiệu giám sát chính pipeline thu thập, đánh giá rule và gửi cảnh báo.

Nếu telemetry ngừng cập nhật, rule có thể không phát hiện được sự cố. Do đó cần một cảnh báo riêng cho scrape target mất kết nối, heartbeat bị mất hoặc dữ liệu quá cũ. Đây là lớp bảo vệ để tránh trạng thái “không có cảnh báo” bị hiểu nhầm là “không có vấn đề”.

## 3. Phát hiện vấn đề bằng ngưỡng, thời gian và SLO

Rule cảnh báo biến tín hiệu thành một điều kiện có thể đánh giá tự động. Một rule tốt trả lời được: điều kiện nào đang xảy ra, ảnh hưởng đến dịch vụ nào, cần phản hồi trong bao lâu và ai sở hữu việc xử lý.

### Chọn cách đặt ngưỡng

Không có một kiểu ngưỡng phù hợp cho mọi chỉ số. Có thể phối hợp các cách sau:

| Cách đặt ngưỡng | Phù hợp khi | Điểm cần chú ý |
|---|---|---|
| Ngưỡng cố định | Có giới hạn kỹ thuật hoặc cam kết rõ ràng | Tránh chọn một con số tùy tiện không gắn với tác động |
| Ngưỡng theo baseline | Tải có tính mùa vụ hoặc thay đổi theo giờ | Cần đủ dữ liệu lịch sử và kiểm soát thay đổi hành vi |
| Ngưỡng theo SLO/error budget | Muốn phát hiện tốc độ suy giảm độ tin cậy | Phải xác định đúng SLI, mục tiêu và cửa sổ đánh giá |
| Ngưỡng dự báo | Muốn cảnh báo trước khi cạn dung lượng hoặc năng lực | Dự báo cần được kiểm chứng và thường phù hợp với ticket hơn page |

Với ngưỡng cố định, có thể dùng CPU, dung lượng đĩa hoặc độ dài hàng đợi. Với dịch vụ hướng người dùng, nên ưu tiên tỷ lệ lỗi, độ trễ và tỷ lệ hoàn thành hành trình. Một ngưỡng chỉ nên kích hoạt page khi người trực có thể thực hiện hành động kịp thời để giảm tác động.

### Gắn cảnh báo với SLO và error budget

SLI là phép đo chất lượng dịch vụ, chẳng hạn tỷ lệ request thành công hoặc tỷ lệ request hoàn tất dưới một mức độ trễ. SLO là mục tiêu đặt cho SLI trong một cửa sổ thời gian. Error budget là phần sai lệch cho phép trước khi dịch vụ không còn đáp ứng mục tiêu.

Ví dụ, SLO có tỷ lệ request thành công **99,9% trong 30 ngày** cho phép tỷ lệ lỗi tối đa 0,1% trong cửa sổ đó. Nếu tỷ lệ lỗi thực tế cao gấp nhiều lần mức cho phép, error budget sẽ bị tiêu thụ nhanh. Burn rate biểu thị tốc độ tiêu thụ error budget so với tốc độ tương ứng khi vừa chạm SLO:

\[
\text{burn rate} = \frac{\text{tỷ lệ lỗi quan sát được}}{1 - \text{SLO mục tiêu}}
\]

Với SLO 99,9%, tỷ lệ lỗi 1,44% tương ứng burn rate 14,4. Một cửa sổ ngắn giúp phát hiện sự cố mới xảy ra; một cửa sổ dài xác nhận vấn đề không chỉ là một đợt nhiễu thoáng qua. Kết hợp nhiều cửa sổ giúp giảm cảnh báo giả mà vẫn phát hiện được sự suy giảm nghiêm trọng.

Ví dụ minh họa rule Prometheus cho tỷ lệ lỗi HTTP 5xx trên một dịch vụ:

```yaml
groups:
  - name: service-slo-alerts
    rules:
      - alert: HighErrorRate
        expr: |
          (
            sum by (service) (rate(http_requests_total{status=~"5.."}[5m]))
            /
            clamp_min(sum by (service) (rate(http_requests_total[5m])), 0.001)
          ) > 0.05
        for: 5m
        labels:
          severity: page
          team: checkout
        annotations:
          summary: "Tỷ lệ lỗi 5xx cao trên {{ $labels.service }}"
          description: "Tỷ lệ lỗi 5xx vượt 5% liên tục trong 5 phút."
          runbook_url: "https://runbooks.example/services/http-errors"
```

Đây là ví dụ về cấu trúc, không phải ngưỡng mặc định cho mọi hệ thống. Tên metric, label, mức 5%, thời gian `for` và đội sở hữu phải được thay bằng dữ liệu cùng cam kết thực tế của dịch vụ. Trong hệ thống có lưu lượng rất thấp, cần chọn cách xử lý mẫu số nhỏ và cửa sổ dài phù hợp để một vài request lỗi không tạo ra page không cần thiết.

### Tránh rule chập chờn và cảnh báo thiếu ngữ cảnh

Thời gian `for` yêu cầu điều kiện tồn tại liên tục trước khi chuyển sang firing. Có thể dùng hysteresis hoặc hai ngưỡng riêng cho lúc kích hoạt và lúc hồi phục để tránh trạng thái bật tắt liên tục. Tuy nhiên, thời gian chờ không được dài đến mức làm chậm phản ứng với một sự cố nghiêm trọng.

Một rule có thể được xem là sẵn sàng khi có đủ:

- Điều kiện kích hoạt đo được và có đơn vị hoặc tỷ lệ rõ ràng.
- Cửa sổ đánh giá, thời gian xác nhận và điều kiện hồi phục.
- Phạm vi dịch vụ, môi trường và đội sở hữu.
- Mức độ nghiêm trọng gắn với tác động và thời gian cần phản hồi.
- Mô tả dễ hiểu, liên kết dashboard và runbook.
- Kiểm tra tình huống dữ liệu thiếu, lưu lượng thấp và metric không tồn tại.

## 4. Vòng đời của một cảnh báo

Trong các hệ thống rule phổ biến, cảnh báo thường đi qua các trạng thái:

1. **Inactive:** điều kiện chưa đúng.
2. **Pending:** điều kiện đúng nhưng chưa đủ thời gian xác nhận, ví dụ chưa hết `for: 5m`.
3. **Firing:** điều kiện đã được xác nhận và sự kiện cần được xử lý.
4. **Resolved:** điều kiện không còn đúng và sự kiện được đánh dấu đã hồi phục.

Trạng thái firing biểu thị điều kiện đã xảy ra; nó không tự chứng minh nguyên nhân hoặc mức độ ảnh hưởng. Người trực cần đối chiếu dashboard, logs, traces và các thay đổi gần đây để xác định phạm vi sự cố. Khi điều kiện trở lại bình thường, hệ thống gửi trạng thái resolved để người trực và các kênh nhận biết sự kiện đã kết thúc.

Vòng đời cảnh báo cũng cần phân biệt với vòng đời sự cố. Một sự cố có thể tạo ra nhiều alert, và một alert có thể được resolve trong khi sự cố tổng thể vẫn đang được điều tra. Vì vậy, quy trình vận hành cần có nơi ghi nhận incident, người chỉ huy hoặc người chịu trách nhiệm, cập nhật tình hình và quyết định đóng sự cố.

## 5. Giảm nhiễu trước khi gửi thông báo

Một sự cố có thể tạo ra hàng chục alert: dịch vụ phụ thuộc không phản hồi, request tăng độ trễ, hàng đợi đầy và nhiều instance cùng báo lỗi. Nếu gửi từng alert riêng lẻ, người trực phải xử lý một lượng lớn thông báo trùng nhau trong lúc áp lực cao.

### Deduplication

Deduplication nhận diện các lần gửi lặp lại của cùng một alert dựa trên tập nhãn nhận dạng. Nó ngăn một sự kiện đang firing tạo ra nhiều thông báo giống nhau mỗi khi hệ thống đánh giá rule hoặc gửi lại payload. Khóa nhận dạng phải giữ các chiều phân biệt cần thiết, chẳng hạn `alertname`, `service`, `environment` và `cluster`; không nên đưa nhãn biến động theo từng request vào khóa.

### Grouping

Grouping gom các alert liên quan thành một thông báo. Có thể nhóm theo `alertname`, `service`, `cluster` hoặc một tổ hợp phù hợp với cách đội trực điều tra. Ví dụ, khi nhiều instance của cùng dịch vụ cùng lỗi, một nhóm theo dịch vụ và cluster giúp người trực nhìn thấy phạm vi chung thay vì nhận một tin cho mỗi instance.

Các tham số thường gặp:

- `group_wait`: đợi một khoảng ngắn trước khi gửi thông báo đầu tiên để các alert cùng sự cố có thời gian xuất hiện và được gom chung.
- `group_interval`: khoảng chờ trước khi gửi cập nhật cho một nhóm đã tồn tại khi có thay đổi mới.
- `repeat_interval`: khoảng thời gian trước khi nhắc lại một nhóm vẫn chưa được giải quyết.

Đặt `group_wait` quá dài có thể trì hoãn page quan trọng; đặt `repeat_interval` quá ngắn có thể làm người trực bị nhắc liên tục. Cần chọn theo mức độ khẩn cấp và quy trình xác nhận của đội.

### Inhibition

Inhibition tạm ngăn một alert đích gửi thông báo khi một alert nguồn có mức độ cao hơn đang firing và các nhãn được chỉ định khớp nhau. Ví dụ, khi `ServiceDown` đã báo dịch vụ ngừng hoạt động, có thể ức chế các cảnh báo độ trễ và tỷ lệ lỗi của chính dịch vụ đó. Alert chi tiết vẫn có thể được giữ trong giao diện để phục vụ điều tra; inhibition chủ yếu giảm thông báo trùng lặp.

Điều kiện `equal` phải chứa các nhãn xác định đúng cùng phạm vi, chẳng hạn `cluster` và `service`. Nếu thiếu nhãn hoặc dùng tập nhãn quá rộng, một sự cố ở dịch vụ này có thể vô tình ức chế cảnh báo của dịch vụ khác. Cần kiểm thử cả trường hợp khớp và không khớp.

### Silence

Silence là khoảng tạm ngừng thông báo theo một tập matcher, thường dùng trong bảo trì có kế hoạch hoặc khi đội trực đang xử lý một sự kiện đã biết. Silence cần có người tạo, lý do, thời điểm hết hạn và phạm vi hẹp. Không nên dùng silence kéo dài để che một rule gây nhiễu; cần sửa điều kiện hoặc routing tại nguồn.

## 6. Định tuyến đến đúng người và đúng mức độ

Routing quyết định alert đi đến đội, người trực và kênh nào. Các nhãn định tuyến nên được chuẩn hóa ngay từ rule, tối thiểu gồm:

| Nhãn | Ý nghĩa | Ví dụ |
|---|---|---|
| `service` | Dịch vụ bị ảnh hưởng | `checkout-api` |
| `team` | Đội chịu trách nhiệm | `checkout` |
| `environment` | Môi trường | `production` |
| `severity` | Mức độ và cách phản hồi | `page`, `ticket`, `info` |
| `cluster` | Phạm vi hạ tầng | `prod-ap-southeast-1` |

Một quy ước mức độ đơn giản có thể là:

- **page:** tác động người dùng đang diễn ra hoặc nguy cơ nghiêm trọng cần người trực phản hồi ngay. Gửi qua kênh đánh thức như pager/on-call.
- **ticket:** vấn đề cần xử lý có kế hoạch, chưa cần đánh thức người trực ngay. Tạo ticket cho đội sở hữu với thời hạn rõ ràng.
- **info:** sự kiện phục vụ theo dõi hoặc cung cấp ngữ cảnh, không yêu cầu hành động tức thời.

Tên severity không tự xác định chính sách. Mỗi đội cần định nghĩa tiêu chí tác động, thời gian phản hồi, giờ trực và cách escalation tương ứng. Không nên đặt `page` chỉ vì một metric vượt ngưỡng nếu chưa có hành động cụ thể mà người trực cần thực hiện.

Ví dụ cấu hình Alertmanager rút gọn:

```yaml
route:
  receiver: default-notifications
  group_by: [alertname, service, environment, cluster]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: production-oncall
    - matchers:
        - severity="ticket"
      receiver: team-ticket-queue

inhibit_rules:
  - source_matchers:
      - alertname="ServiceDown"
    target_matchers:
      - alertname=~"HighLatency|HighErrorRate"
    equal: [service, environment, cluster]
```

Cấu hình trên minh họa cách phân nhóm, định tuyến theo severity và ức chế cảnh báo chi tiết khi dịch vụ đã down. Tên receiver phải được khai báo trong cấu hình tích hợp tương ứng; cần bảo đảm route mặc định có người hoặc hệ thống nhận và mọi alert production đều có nhãn định tuyến hợp lệ. Với cấu hình thực tế, cần kiểm tra thứ tự route, matcher, quyền sở hữu và hành vi khi thiếu nhãn.

Kênh gửi cũng cần phù hợp với mục đích. Pager hoặc cuộc gọi dùng cho page; hệ thống ticket dùng cho công việc cần theo dõi; chat có thể cung cấp ngữ cảnh hoặc phối hợp nhưng không nên là kênh duy nhất cho cảnh báo cần đánh thức người trực nếu không có cơ chế xác nhận và escalation đáng tin cậy.

## 7. Từ thông báo đến hành động: runbook và trách nhiệm

Thông báo cần giúp người nhận trả lời nhanh bốn câu hỏi: chuyện gì đang xảy ra, dịch vụ nào bị ảnh hưởng, mức độ khẩn cấp ra sao và bước tiếp theo là gì. Một alert có nội dung hữu ích thường có:

- Tên ngắn mô tả triệu chứng, không khẳng định nguyên nhân khi chưa có bằng chứng.
- `service`, `environment`, `cluster` và `team` để xác định phạm vi, chủ sở hữu.
- Severity và thời điểm bắt đầu; nếu có, thêm mức độ hoặc xu hướng tác động.
- Liên kết dashboard, truy vấn liên quan, logs/traces và runbook.
- Tiêu chí xác nhận phục hồi và hướng escalation khi bước đầu không hiệu quả.

Runbook nên được viết như một hướng dẫn thao tác cho người đang trực, kể cả người chưa quen dịch vụ. Một cấu trúc thực dụng gồm:

1. **Mục tiêu và tác động:** triệu chứng nào kích hoạt runbook, người dùng hoặc luồng nghiệp vụ nào có thể bị ảnh hưởng.
2. **Xác nhận:** dashboard và truy vấn cần xem để phân biệt sự cố thật, lỗi telemetry hoặc cảnh báo giả.
3. **Chẩn đoán:** các nguyên nhân thường gặp và cách thu thập bằng chứng an toàn.
4. **Giảm thiểu:** hành động được phép, điều kiện áp dụng, người cần phối hợp và cách quay lui.
5. **Xác minh:** chỉ số hoặc hành trình người dùng nào phải trở lại bình thường, trong bao lâu.
6. **Escalation:** đội hoặc vai trò tiếp theo khi không thể khôi phục trong thời gian mục tiêu.
7. **Đóng và ghi nhận:** cập nhật incident, thời điểm phục hồi, nguyên nhân đã xác nhận và việc cần làm tiếp.

Ví dụ, với cảnh báo tỷ lệ lỗi 5xx tăng trên `checkout-api`, người trực có thể xác nhận tỷ lệ lỗi và lưu lượng trên dashboard, so sánh thời điểm triển khai gần nhất, kiểm tra trace để tìm dependency lỗi, rồi thực hiện rollback hoặc chuyển lưu lượng theo quy trình đã được phê duyệt. Sau hành động, người trực kiểm tra tỷ lệ lỗi, độ trễ và một giao dịch checkout thử nghiệm. Chỉ đóng sự cố khi các tín hiệu phục hồi ổn định và tác động đến người dùng đã chấm dứt.

Runbook không nên yêu cầu thao tác phá hủy hoặc thay đổi production mà không nêu điều kiện, quyền hạn và phương án quay lui. Nếu cần quyền quản trị hoặc quyết định của một vai trò khác, runbook phải chỉ rõ cách gọi người đó.

## 8. Kiểm thử toàn bộ đường truyền cảnh báo

Một rule có thể đúng về mặt cú pháp nhưng vẫn thất bại trong vận hành: metric không được thu thập, nhãn không khớp route, receiver bị cấu hình sai, lịch trực không có người nhận hoặc liên kết runbook đã hỏng. Vì vậy, kiểm thử phải đi từ tín hiệu đến người nhận và hành động.

### Các lớp kiểm thử

| Lớp | Cách kiểm tra | Điều cần xác nhận |
|---|---|---|
| Dữ liệu | Tạo hoặc phát lại metric/log mẫu | Tín hiệu có đúng nhãn, đúng đơn vị và đủ mới |
| Rule | Dùng dữ liệu kiểm thử hoặc công cụ kiểm tra rule | Điều kiện kích hoạt, `for`, nhãn và annotation đúng |
| Grouping/dedup | Phát nhiều alert cùng nhóm và alert trùng | Một thông báo có đủ thành viên, không gửi lặp vô ích |
| Inhibition/silence | Tạo cặp alert nguồn/đích và matcher kiểm thử | Chỉ alert đúng phạm vi bị ức chế hoặc silence |
| Routing | Gửi alert với từng severity, team và environment | Đúng receiver, đúng kênh và có fallback |
| Giao nhận | Gửi thông báo thử đến hệ thống nhận | Có thể nhận, xác nhận, escalation và resolve |
| Hành động | Diễn tập theo runbook | Người trực tìm được hướng xử lý và tiêu chí phục hồi |

Nên có một alert kiểm tra đường truyền định kỳ, gửi đến một receiver thử nghiệm và được xác nhận tự động hoặc bởi người phụ trách. Cảnh báo watchdog giúp phát hiện trường hợp hệ thống đánh giá rule hoặc gửi thông báo bị ngừng. Cần giám sát cả lỗi gửi, độ trễ từ lúc firing đến lúc receiver nhận được và các alert bị bỏ do thiếu nhãn.

### Kịch bản diễn tập đầu cuối

Với một dịch vụ production có SLO 99,9%, có thể diễn tập tình huống tỷ lệ lỗi tăng:

1. Phát dữ liệu thử nghiệm làm tỷ lệ lỗi vượt điều kiện đã định nghĩa trong khoảng thời gian xác nhận.
2. Xác nhận rule chuyển từ pending sang firing và gắn đúng `service`, `team`, `environment`, `severity`.
3. Phát thêm alert liên quan để kiểm tra grouping; phát lại cùng alert để kiểm tra dedup.
4. Kích hoạt alert nguồn và đích để xác nhận inhibition chỉ áp dụng trong cùng service, environment và cluster.
5. Kiểm tra page đến đúng lịch trực; xác nhận người trực có thể mở dashboard và runbook.
6. Thực hiện các bước diễn tập đã được duyệt, sau đó đưa dữ liệu về bình thường.
7. Xác nhận alert resolved, trạng thái incident được cập nhật và không còn thông báo lặp ngoài chính sách.
8. Ghi lại thời gian phát hiện, giao nhận, xác nhận, hành động và phục hồi; tạo việc sửa nếu có bước thất bại.

Không nên tạo tải hoặc lỗi trên production để thử cảnh báo nếu chưa có kế hoạch, giới hạn tác động và người chịu trách nhiệm. Có thể dùng môi trường staging, metric giả lập hoặc cơ chế test receiver để kiểm tra các bước không cần gây ảnh hưởng thật.

## 9. Đo chất lượng của hệ thống cảnh báo

Số lượng alert được tạo không phải thước đo chất lượng. Cần đo xem cảnh báo có đúng, có đến đúng người và có giúp giảm thời gian xử lý hay không.

| Chỉ số | Ý nghĩa | Cách dùng |
|---|---|---|
| Alert-to-page delay | Thời gian từ khi điều kiện đủ tiêu chuẩn đến khi page được gửi | Phát hiện chậm ở rule hoặc pipeline |
| Delivery success rate | Tỷ lệ thông báo được receiver chấp nhận | Tìm lỗi tích hợp hoặc cấu hình |
| Acknowledgement time | Thời gian từ lúc gửi page đến khi người trực xác nhận | Đánh giá routing và lịch trực |
| MTTD | Thời gian trung bình để phát hiện sự cố | Đánh giá khả năng phát hiện |
| MTTA | Thời gian trung bình đến khi có người tiếp nhận | Đánh giá khả năng phản hồi |
| MTTR | Thời gian trung bình để phục hồi dịch vụ | Theo dõi kết quả vận hành cùng các yếu tố liên quan |
| Actionable alert ratio | Tỷ lệ alert dẫn đến một hành động hoặc quyết định hợp lệ | Tìm rule gây nhiễu hoặc thiếu ngữ cảnh |
| Repeat/noise rate | Tần suất thông báo lặp, false positive hoặc alert không có chủ sở hữu | Ưu tiên cải thiện grouping, ngưỡng và routing |

Các chỉ số thời gian cần có định nghĩa mốc bắt đầu và kết thúc thống nhất. Ví dụ, MTTD có thể tính từ lúc sự cố bắt đầu đến khi hệ thống phát hiện; acknowledgement time tính từ lúc page được gửi đến khi người trực xác nhận. Không nên so sánh số liệu giữa các đội nếu cách đo khác nhau.

Sau mỗi sự cố hoặc đợt diễn tập, hãy xem lại alert nào thực sự giúp quyết định, alert nào đến muộn, alert nào bị ức chế sai, người trực thiếu thông tin gì và runbook có bước nào không còn đúng. Từ đó điều chỉnh ngưỡng, nhãn, grouping, inhibition, lịch trực và nội dung hướng dẫn. Cảnh báo không còn hành động hữu ích nên được sửa hoặc loại bỏ có kiểm soát.

## 10. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Page trên mọi ngưỡng tài nguyên | Người trực bị đánh thức bởi tín hiệu không có tác động tức thời | Gắn mức độ với SLO, tác động và hành động cần thiết |
| Chỉ kiểm tra một cửa sổ rất ngắn | Dễ phát sinh cảnh báo giả do spike | Kết hợp thời gian xác nhận và cửa sổ dài hơn |
| Bỏ qua dữ liệu thiếu | Pipeline hỏng có thể tạo cảm giác hệ thống bình thường | Có alert cho scrape, heartbeat và dữ liệu stale |
| Group theo nhãn quá chi tiết | Một sự cố tạo ra quá nhiều nhóm | Chọn nhãn phản ánh cách đội trực xử lý |
| Inhibit theo nhãn quá rộng | Cảnh báo của dịch vụ khác bị ức chế nhầm | Chỉ định rõ service, environment và cluster trong `equal` |
| Silence không có hạn hoặc lý do | Sự cố thật bị che trong thời gian dài | Yêu cầu lý do, chủ sở hữu và thời điểm hết hạn |
| Route dựa trên severity nhưng thiếu team | Alert đến một kênh chung không ai sở hữu | Chuẩn hóa nhãn owner và kiểm tra fallback |
| Thông báo không có runbook | Người trực mất thời gian tìm bước xử lý | Bổ sung hướng dẫn xác nhận, giảm thiểu và phục hồi |
| Chỉ kiểm thử rule, không kiểm thử receiver | Rule firing nhưng người trực không nhận được | Diễn tập toàn bộ đường truyền định kỳ |

## 11. Nguyên tắc hoàn thiện một luồng cảnh báo

Trước khi đưa một cảnh báo vào vận hành, đội sở hữu nên có thể trả lời rõ:

1. Tín hiệu nào chứng minh dịch vụ hoặc trải nghiệm người dùng đang có vấn đề?
2. Điều kiện, cửa sổ thời gian và tiêu chí hồi phục đã được xác định như thế nào?
3. Mức độ cảnh báo có tương ứng với tác động và thời gian cần phản hồi không?
4. Alert được nhận diện, gom nhóm, loại trùng và ức chế trong phạm vi nào?
5. Đội nào nhận cảnh báo, qua kênh nào và ai tiếp nhận khi người trực chính không phản hồi?
6. Người nhận có đủ dashboard, ngữ cảnh và runbook để hành động không?
7. Đã kiểm thử từ dữ liệu đầu vào đến thông báo, xác nhận, hành động và trạng thái resolved chưa?

Một luồng tốt đưa đúng tín hiệu đến đúng người vào đúng thời điểm, kèm đủ thông tin để bắt đầu xử lý. Khi kết hợp SLO với ngưỡng phù hợp, giảm nhiễu có kiểm soát, định tuyến theo quyền sở hữu và runbook đã được diễn tập, hệ thống cảnh báo trở thành một phần đáng tin cậy của vận hành dịch vụ thay vì chỉ là nguồn phát thông báo.
