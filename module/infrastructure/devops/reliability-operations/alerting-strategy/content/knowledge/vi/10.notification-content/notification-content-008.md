# Thông báo thay đổi mức độ và kết thúc sự cố rõ ràng

Thông báo cảnh báo cần giúp người nhận hiểu trạng thái hiện tại của sự cố và biết bước tiếp theo cần thực hiện. Khi mức độ ảnh hưởng tăng, người trực cần nhận được cập nhật rõ ràng về thay đổi và hành động cần thiết. Khi sự cố đã được xử lý, thông báo kết thúc cần nêu phạm vi đã phục hồi, thời điểm kết thúc và bằng chứng xác nhận. Nếu chỉ gửi một thông báo firing ban đầu rồi im lặng, các đội liên quan có thể không biết sự cố đã nghiêm trọng hơn, đã được chuyển giao hay đã kết thúc.

Trong chiến lược cảnh báo vận hành DEVOPS_ALERTING_STRATEGY, nội dung thông báo là một phần của quy trình xử lý. Thông báo phải có ngữ cảnh đủ để hành động, giữ được mối liên hệ giữa các lần cập nhật và phân biệt rõ firing, thay đổi mức độ, nhắc lại, phục hồi và đóng incident. Nội dung cần nhất quán với SLI, SLO, phạm vi ảnh hưởng và quyền sở hữu dịch vụ.

Sau bài học này, bạn có thể:

- Thiết kế nội dung cho thông báo bắt đầu, cập nhật mức độ, nhắc lại và kết thúc sự cố.
- Phân biệt severity, priority, escalation và trạng thái resolved.
- Giải thích cách thay đổi label có thể tạo alert identity mới.
- Thiết kế thông báo cập nhật mà không tạo nhiễu hoặc làm mất lịch sử.
- Cấu hình grouping, repeat interval và gửi thông báo resolved phù hợp.
- Viết nội dung ngắn gọn, có bằng chứng, người chịu trách nhiệm và hành động tiếp theo.
- Kiểm thử đầy đủ vòng đời thông báo từ firing đến resolved.

## 1. Thông báo là một phần của vòng đời sự cố

Một alert thường đi qua nhiều trạng thái và có thể tạo ra nhiều thông báo. Người nhận cần hiểu thông báo hiện tại liên hệ thế nào với thông báo trước đó.

Một vòng đời thường gặp:

    Điều kiện cảnh báo được phát hiện
                |
                v
       Thông báo ban đầu
                |
                v
       Đội trực xác nhận
                |
        +-------+-------+
        |               |
        v               v
   Mức độ giữ nguyên   Ảnh hưởng tăng
        |               |
        |               v
        |        Cập nhật mức độ
        |        và mở rộng đội nhận
        |               |
        +-------+-------+
                |
                v
        Giảm thiểu và theo dõi
                |
                v
       Xác nhận phục hồi ổn định
                |
                v
        Thông báo resolved
                |
                v
       Theo dõi incident và hậu kiểm

Thông báo không thay thế incident management. Alert cho biết một điều kiện kỹ thuật hoặc SLI đang cần chú ý. Incident là quy trình phối hợp để đánh giá tác động, chỉ định người chỉ huy, phân công xử lý, cập nhật trạng thái và kết thúc công việc. Một alert có thể resolved trong khi incident vẫn mở để theo dõi hoặc hoàn thành hậu kiểm.

Cần phân biệt các loại thông báo:

- **Firing:** điều kiện cảnh báo đã được xác nhận và cần người nhận xem xét hoặc hành động.
- **Severity change:** mức độ ảnh hưởng hoặc mức khẩn cấp đã thay đổi.
- **Escalation:** trách nhiệm hoặc phạm vi người nhận được mở rộng theo chính sách.
- **Reminder:** nhắc lại một alert còn firing theo lịch hoặc chính sách.
- **Resolved:** điều kiện cảnh báo đã kết thúc theo rule và chính sách phục hồi.
- **Incident closed:** quy trình xử lý sự cố đã hoàn tất, bao gồm các việc theo sau.

Không nên dùng một thông báo chung cho mọi trạng thái. Người nhận cần biết đây là sự kiện mới, cập nhật của sự kiện đang diễn ra hay thông báo kết thúc.

## 2. Severity, priority và escalation

Ba khái niệm này có liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Câu hỏi |
|---|---|---|
| Severity | Mức độ ảnh hưởng hoặc rủi ro của sự cố | Người dùng, dữ liệu hoặc dịch vụ bị ảnh hưởng nghiêm trọng đến đâu? |
| Priority | Thứ tự cần xử lý so với công việc khác | Việc này cần được xử lý trước những việc nào? |
| Escalation | Chuyển hoặc mở rộng trách nhiệm xử lý | Ai cần được gọi tiếp theo và khi nào? |

Một severity cao thường dẫn đến priority cao, nhưng tổ chức có thể cân nhắc nhiều yếu tố như số người dùng bị ảnh hưởng, hành trình nghiệp vụ, thời gian kéo dài, nghĩa vụ pháp lý và khả năng có workaround.

Severity cần có định nghĩa rõ và dùng nhất quán. Ví dụ:

| Mức | Mô tả tác động | Hành động thông báo gợi ý |
|---|---|---|
| P1 / Critical | Dịch vụ cốt lõi ngừng hoạt động hoặc hành trình quan trọng bị ảnh hưởng trên diện rộng | Page ngay đội trực chính và người chịu trách nhiệm sự cố |
| P2 / High | Một phần đáng kể người dùng hoặc chức năng quan trọng bị suy giảm | Page đội sở hữu; mở rộng người nhận nếu không xác nhận trong thời hạn |
| P3 / Medium | Ảnh hưởng giới hạn, có workaround hoặc chưa đe dọa SLO ngay lập tức | Ticket hoặc thông báo trong giờ làm việc |
| P4 / Low | Tín hiệu chẩn đoán hoặc rủi ro cần theo dõi | Dashboard, digest hoặc ticket theo kế hoạch |

Tên và ngưỡng P1–P4 chỉ là ví dụ. Mỗi tổ chức cần định nghĩa mức severity theo tác động và thời gian phản hồi đã thống nhất. Không nên đặt severity chỉ dựa vào phần trăm CPU hoặc một metric hạ tầng nếu chưa biết ảnh hưởng tới dịch vụ.

### Severity nên phản ánh tác động, không phải độ lớn của metric

Ví dụ CPU 95% trên một node có thể là P3 nếu dịch vụ vẫn khỏe và còn năng lực dự phòng. Ngược lại, error ratio 2% trên hành trình thanh toán có thể là P1 nếu hàng nghìn giao dịch bị ảnh hưởng và không có workaround.

Một thông báo severity change nên nêu:

- Mức cũ và mức mới.
- Điều gì đã thay đổi trong phạm vi hoặc tác động.
- Bằng chứng mới, chẳng hạn số người dùng, tỷ lệ lỗi, region hoặc hành trình bị ảnh hưởng.
- Hành động mới cần thực hiện.
- Đội hoặc vai trò vừa được bổ sung.

Không chỉ đổi chữ P2 thành P1 mà không giải thích lý do. Người nhận cần hiểu điều gì đã khiến sự cố trở nên khẩn cấp hơn.

## 3. Alert identity và thay đổi label

Trong Prometheus, alert instance được định danh bởi tập label của nó. Alertmanager dùng fingerprint của tập label để nhận biết alert. Nếu label thay đổi, hệ thống có thể xem đó là một alert instance khác.

Ví dụ, alert ban đầu có:

    alertname="CheckoutErrorRatioHigh"
    service="checkout"
    severity="warning"
    region="ap-southeast-1"

Sau khi thay đổi mức độ:

    alertname="CheckoutErrorRatioHigh"
    service="checkout"
    severity="critical"
    region="ap-southeast-1"

Do severity là label, tập label đã thay đổi. Alert mới có thể xuất hiện với fingerprint khác; alert cũ có thể kết thúc khi không còn được gửi từ Prometheus. Tùy cấu hình và thời điểm cập nhật, người nhận có thể thấy một alert resolved và một alert firing thay vì một bản cập nhật đơn giản trên cùng identity.

Điều này có hệ quả với grouping, deduplication, silence và lịch sử thông báo. Nếu severity là một phần của alert identity, thay đổi severity phải được xử lý như một chuyển trạng thái có chủ đích.

Không nên tùy tiện thay label chỉ để thay đổi cách hiển thị. Hãy quyết định trước:

- Những label nào xác định đối tượng sự cố, chẳng hạn alertname, service, region hoặc cluster?
- Severity có phải là label định tuyến và identity trong thiết kế hiện tại không?
- Khi severity thay đổi, alert cũ được kết thúc và alert mới bắt đầu như thế nào?
- Hệ thống incident management có giữ một incident ID xuyên suốt các lần cập nhật không?
- Người nhận có nhìn thấy quan hệ giữa cảnh báo cũ và cảnh báo mới không?

Nếu cần giữ một incident xuyên suốt khi mức độ thay đổi, nên có một định danh incident ổn định do hệ thống quản lý incident cấp hoặc một cơ chế correlation phù hợp. Không dùng giá trị severity thay đổi làm khóa duy nhất để nối lịch sử sự cố.

## 4. Nội dung tối thiểu của một thông báo có thể hành động

Một thông báo tốt phải trả lời nhanh các câu hỏi: chuyện gì xảy ra, ở đâu, ảnh hưởng thế nào, bắt đầu khi nào, ai chịu trách nhiệm và cần làm gì tiếp theo?

Các trường thường hữu ích:

| Trường | Mục đích | Ví dụ |
|---|---|---|
| Trạng thái | Phân biệt firing, update, resolved | FIRING, SEVERITY UPDATED, RESOLVED |
| Tên alert | Nhận biết điều kiện đã xảy ra | CheckoutHighErrorRatio |
| Severity / priority | Xác định mức khẩn cấp | P1 / Critical |
| Service và environment | Xác định hệ thống, môi trường | checkout / production |
| Phạm vi | Region, route, cluster hoặc tenant được phép hiển thị | ap-southeast-1 |
| Summary | Một câu mô tả điều gì đang xảy ra | Tỷ lệ lỗi thanh toán vượt mục tiêu |
| Impact | Tác động đã xác nhận tới người dùng hoặc nghiệp vụ | 8% giao dịch trong region bị lỗi |
| Evidence | Giá trị, ngưỡng, cửa sổ và thời điểm | 8% trong 5 phút; ngưỡng 3% |
| Started at / updated at | Mốc thời gian và thời lượng | Bắt đầu 10:12 UTC |
| Owner / on-call | Người hoặc đội chịu trách nhiệm | checkout-oncall |
| Next action | Bước đầu tiên cần thực hiện | Mở dashboard, kiểm tra dependency payment |
| Runbook | Hướng dẫn xử lý | Liên kết runbook |
| Dashboard / incident | Nơi xem dữ liệu và lịch sử | Dashboard SLI, incident ID |

Không phải kênh nào cũng cần hiển thị mọi trường. Một push notification trên điện thoại cần tiêu đề và hành động ngắn; trang incident có thể chứa đầy đủ bằng chứng và lịch sử. Hãy bảo đảm thông tin quan trọng nhất xuất hiện ngay trong phần xem trước.

### Summary và description

Summary nên ngắn, cụ thể và mô tả sự kiện. Tránh các câu chung chung như “Service alert” hoặc “Something is wrong”.

Tốt hơn:

- “Checkout error ratio vượt 3% tại region ap-southeast-1”
- “Queue orders có message cũ nhất vượt 15 phút”
- “API p95 latency cao hơn SLO trong 10 phút”

Description cung cấp ngữ cảnh:

- Giá trị hiện tại và ngưỡng.
- Cửa sổ đo và thời điểm bắt đầu.
- Phạm vi bị ảnh hưởng.
- Điều kiện cần xác minh.
- Link dashboard và runbook.

Tránh đưa toàn bộ log hoặc stack trace vào nội dung thông báo. Hãy cung cấp liên kết tới nơi điều tra có kiểm soát quyền truy cập.

## 5. Thiết kế thông báo ban đầu

Thông báo ban đầu nên đủ ngắn để người trực hiểu và bắt đầu hành động. Ví dụ:

    [FIRING][P2] Checkout error ratio cao
    Service: checkout
    Environment: production
    Region: ap-southeast-1
    Impact: 4.2% request trả về 5xx trong 5 phút gần nhất
    Threshold: 3%
    Started: 10:12 UTC
    Owner: checkout-oncall

    Next action:
    1. Xác nhận error ratio và request volume trên dashboard.
    2. Kiểm tra dependency payment và lần triển khai gần nhất.
    3. Thực hiện runbook nếu ảnh hưởng vẫn tiếp diễn.

    Dashboard: <dashboard-link>
    Runbook: <runbook-link>
    Incident: <incident-link>

Đây là cấu trúc minh họa; các link phải được thay bằng địa chỉ nội bộ thực tế. Nếu chưa xác định được impact, hãy nói rõ “impact chưa xác minh” thay vì tự suy đoán số người dùng bị ảnh hưởng.

Thông báo ban đầu nên chỉ rõ hành động đầu tiên. Không nên yêu cầu người trực đọc một đoạn dài rồi tự tìm xem cần mở dashboard nào hoặc liên hệ đội nào.

## 6. Thông báo khi severity thay đổi

Khi mức độ tăng hoặc giảm, thông báo cần thể hiện thay đổi so với trạng thái trước đó.

Ví dụ:

    [SEVERITY UPDATED][P1] Checkout incident
    Incident: INC-4821
    Previous severity: P2 / High
    Current severity: P1 / Critical

    What changed:
    Lỗi đã lan sang hai region; 18% giao dịch thanh toán
    hiện không hoàn tất trong 5 phút gần nhất.

    Impact:
    Thanh toán bị gián đoạn trên diện rộng.
    Workaround: chưa xác nhận.

    Required action:
    Incident commander tập hợp đội checkout, database
    và payment integration. Đội trực tiếp tục giảm thiểu.

    Updated: 10:24 UTC
    Dashboard: <dashboard-link>
    Runbook: <runbook-link>
    Incident: <incident-link>

Một bản cập nhật tốt trả lời bốn điều:

1. Mức mới khác mức cũ ở đâu?
2. Bằng chứng nào hỗ trợ thay đổi?
3. Tác động hoặc phạm vi đã thay đổi như thế nào?
4. Ai cần làm gì tiếp theo?

Nếu severity giảm, vẫn cần nêu điều kiện nào đã cải thiện và phần nào còn rủi ro. Không nên dùng severity giảm như bằng chứng incident đã đóng. Ví dụ P1 giảm xuống P2 có thể chỉ có nghĩa một region đã phục hồi trong khi các region khác vẫn đang được theo dõi.

### Tránh cập nhật mức độ liên tục

Nếu metric dao động quanh ngưỡng, severity có thể thay đổi qua lại nhiều lần. Dùng hysteresis, thời gian xác nhận, mức ảnh hưởng tối thiểu và quy tắc chuyển mức rõ ràng. Mỗi lần chuyển mức cần có lý do có thể kiểm chứng.

Không tự động tăng severity chỉ vì alert đã firing lâu nếu chưa có chính sách được thống nhất. Thời gian kéo dài có thể là một tín hiệu escalation, nhưng cần kết hợp với việc chưa có người xác nhận, chưa có tiến triển hoặc ảnh hưởng tiếp tục tăng.

## 7. Escalation và nhắc lại thông báo

Escalation là mở rộng hoặc chuyển trách nhiệm xử lý theo chính sách. Ví dụ:

- Đội trực chính nhận page ngay.
- Nếu không xác nhận trong thời hạn, gọi người trực thứ hai.
- Nếu vẫn chưa có người tiếp nhận, báo incident commander hoặc quản lý vận hành.
- Nếu tác động vượt phạm vi một dịch vụ, mở rộng tới các đội phụ thuộc.

Escalation cần có trigger rõ ràng: không acknowledge, không có tiến triển trong một khoảng thời gian, phạm vi ảnh hưởng tăng hoặc một ngưỡng SLO quan trọng bị vượt.

**Repeat notification không tự động đồng nghĩa với escalation.** Alertmanager có repeat_interval để gửi lại notification cho alert vẫn còn firing sau một khoảng thời gian. Việc gửi lặp không tự thay đổi severity, không tự chuyển owner và không bảo đảm gọi người cấp cao hơn. Nếu cần escalation theo thời gian, phải cấu hình chính sách ở hệ thống on-call/incident management hoặc automation có trách nhiệm rõ ràng.

Ví dụ bảng escalation:

| Điều kiện | Hành động | Người nhận |
|---|---|---|
| Alert P1 firing | Page ngay | Primary on-call |
| Chưa acknowledge sau 5 phút | Page lại và gọi người trực dự phòng | Secondary on-call |
| Chưa có incident owner sau 10 phút | Chuyển cấp điều phối | Incident commander |
| Ảnh hưởng lan sang dịch vụ phụ thuộc | Mở rộng phối hợp | Các service owner liên quan |
| Có workaround và SLI cải thiện ổn định | Cập nhật trạng thái, giảm mức theo chính sách | Các đội đang tham gia |

Thời gian và vai trò chỉ là ví dụ. Cần đồng bộ với lịch trực, thời gian phản hồi và quy trình incident của tổ chức.

## 8. Grouping, repeat interval và cập nhật trong Alertmanager

Alertmanager có thể nhóm các alert có cùng group labels thành một notification. Các tham số thời gian thường gặp:

- group_wait: thời gian chờ trước notification đầu tiên của một group, giúp các alert đến gần nhau được gom lại.
- group_interval: khoảng chờ trước khi gửi notification cập nhật khi group thay đổi.
- repeat_interval: khoảng thời gian trước khi gửi lại notification cho group vẫn còn firing.

Ví dụ cấu hình minh họa:

    route:
      receiver: platform-oncall
      group_by:
        - alertname
        - service
        - cluster
      group_wait: 30s
      group_interval: 5m
      repeat_interval: 4h

    receivers:
      - name: platform-oncall
        slack_configs:
          - channel: '#platform-oncall'
            send_resolved: true

Cấu hình thực tế phụ thuộc receiver và phiên bản Alertmanager. send_resolved cần được bật ở integration phù hợp nếu muốn receiver nhận thông báo kết thúc. Không nên giả định mọi kênh đều gửi resolved giống nhau hoặc có cùng định dạng.

Grouping nên dựa trên phạm vi mà một người hoặc một đội có thể xử lý cùng nhau. Ví dụ alert cùng service và cluster có thể được gom. Nếu group_by quá rộng, sự cố độc lập có thể bị trộn vào cùng thông báo; nếu quá chi tiết, người trực nhận quá nhiều notification.

Khi một alert mới xuất hiện trong group hoặc một alert thay đổi trạng thái, group có thể tạo notification cập nhật theo group_interval. repeat_interval phục vụ nhắc lại group còn firing, không phải lịch escalation.

### Grouping có thể che khuất thông tin nếu template không rõ

Một notification group có thể chứa nhiều alert instance. Template cần phân biệt alert đang firing và alert đã resolved, đồng thời liệt kê phạm vi bị ảnh hưởng. Nếu chỉ hiển thị CommonLabels mà bỏ danh sách alert cụ thể, người nhận có thể không biết route hoặc region nào còn lỗi.

## 9. Thông báo resolved và kết thúc sự cố

Thông báo resolved cần trả lời:

- Alert hoặc phạm vi nào đã kết thúc?
- Kết thúc lúc nào?
- Những tín hiệu nào đã trở lại vùng khỏe?
- Phục hồi đã được xác nhận qua khoảng thời gian nào?
- Có phần nào vẫn đang được theo dõi?
- Incident đã đóng hay chỉ alert đã resolved?

Ví dụ:

    [RESOLVED][P2] Checkout error ratio
    Incident: INC-4821
    Service: checkout
    Region: ap-southeast-1

    Recovery evidence:
    - Error ratio dưới 1% trong 10 phút liên tục.
    - p95 latency dưới 600 ms.
    - Request volume đã trở lại mức bình thường.
    - Không còn 5xx tăng bất thường tại region này.

    Resolved at: 11:06 UTC
    Incident status: Monitoring
    Follow-up: Điều tra nguyên nhân gốc và cập nhật post-incident review.

Thông báo resolved không nên tuyên bố toàn bộ incident đã đóng nếu chỉ một alert instance kết thúc. Nếu region khác vẫn lỗi, phải nêu rõ phạm vi đã phục hồi và phần còn mở.

Trong Prometheus, alert trở về trạng thái không firing khi biểu thức không còn khớp và các chính sách giữ trạng thái đã kết thúc. Alertmanager có thể gửi notification resolved tùy cấu hình receiver. Thông báo resolved cho biết alert instance đã kết thúc theo rule; nó không tự chứng minh tất cả trải nghiệm người dùng đã phục hồi. Điều kiện phục hồi cần được thiết kế riêng theo SLI và dữ liệu telemetry.

### Tránh thông báo resolved gây hiểu nhầm

Không gửi “All systems operational” khi chỉ một metric đã xuống dưới ngưỡng. Không ghi “incident closed” nếu incident management vẫn đang theo dõi. Không coi thiếu dữ liệu là phục hồi. Nếu không đủ bằng chứng, dùng trạng thái “Monitoring” hoặc “Recovery not yet confirmed” trong hệ thống incident thay vì khẳng định dịch vụ đã khỏe.

## 10. Mẫu cấu hình nội dung trong Prometheus

Annotations của alert rule có thể cung cấp summary, description và liên kết runbook. Ví dụ:

    groups:
      - name: checkout-alerts
        rules:
          - alert: CheckoutHighErrorRatio
            expr: |
              (
                sum by (service, region) (
                  rate(http_requests_total{
                    service="checkout",
                    code=~"5.."
                  }[5m])
                )
                /
                sum by (service, region) (
                  rate(http_requests_total{
                    service="checkout"
                  }[5m])
                )
              ) > 0.03
            for: 5m
            labels:
              severity: page
              team: checkout-oncall
            annotations:
              summary: Checkout error ratio is above the service threshold
              description: |
                Error ratio is {{ $value | humanizePercentage }}.
                Verify request volume, affected region and dependencies.
              runbook_url: https://runbooks.example.invalid/checkout/high-error-ratio
              dashboard_url: https://monitoring.example.invalid/d/checkout-sli

Các URL example.invalid chỉ là placeholder, cần thay bằng link nội bộ. Biểu thức ví dụ giả định metric và label có tồn tại. Nếu mẫu số bằng 0 hoặc không có series, cần có chính sách riêng cho no traffic và telemetry failure. Giá trị severity và routing label phải theo quy ước tổ chức.

Alertmanager template có thể dùng các trường như .Status, .CommonLabels, .CommonAnnotations, .Alerts.Firing và .Alerts.Resolved để dựng nội dung. Cần kiểm tra cấu trúc dữ liệu template theo phiên bản và receiver đang dùng. Đặc biệt, một group notification có thể chứa cả alert firing và resolved; không nên chỉ dùng trạng thái chung của group để suy ra trạng thái của từng alert.

Một cách tổ chức nội dung là:

    Title: [{{ .Status }}] {{ .CommonLabels.alertname }}

    Service: {{ .CommonLabels.service }}
    Environment: {{ .CommonLabels.environment }}

    Firing alerts:
    {{ range .Alerts.Firing }}
    - [{{ .Labels.severity }}] {{ .Labels.region }}: {{ .Annotations.summary }}
      Started: {{ .StartsAt }}
    {{ end }}

    Resolved alerts:
    {{ range .Alerts.Resolved }}
    - [{{ .Labels.severity }}] {{ .Labels.region }}: {{ .Annotations.summary }}
      Ended: {{ .EndsAt }}
    {{ end }}

Mẫu trên minh họa cấu trúc; phải kiểm tra label có tồn tại trước khi truy cập và tránh giả định tất cả alert trong group có cùng severity hoặc region. Nếu các alert khác severity được gom chung, template cần hiển thị severity theo từng alert hoặc tách group phù hợp.

## 11. Nội dung an toàn và phù hợp từng kênh

Thông báo thường đi qua email, chat, push notification, SMS, webhook hoặc hệ thống on-call. Mỗi kênh có giới hạn khác nhau.

- **Push hoặc SMS:** tiêu đề ngắn, severity, service, tác động và link mở chi tiết.
- **Chat:** summary, evidence, owner, bước tiếp theo và liên kết dashboard/runbook.
- **Email:** có thể chứa diễn biến, phạm vi, các mốc thời gian và công việc theo sau.
- **Incident platform:** lưu timeline, acknowledge, assignment, severity change và trạng thái phục hồi.
- **Webhook:** payload có schema ổn định, timestamp, alert identity và trạng thái rõ ràng.

Không đưa mật khẩu, token, dữ liệu cá nhân, nội dung giao dịch hoặc payload nhạy cảm vào alert label, annotation hay notification. Link nên trỏ tới hệ thống có xác thực và phân quyền. Người nhận cần có quyền xem dashboard và runbook tương ứng.

Nếu một thông báo có thể được chuyển tiếp ra ngoài tổ chức, chỉ đưa thông tin cần thiết cho người nhận. Tránh để lộ tên khách hàng, địa chỉ email, ID giao dịch hoặc chi tiết nội bộ không cần cho hành động.

## 12. Kiểm thử vòng đời thông báo

Kiểm thử không chỉ xác nhận notification đầu tiên được gửi. Cần kiểm tra cả thay đổi severity, grouping, escalation và resolved.

| Tình huống | Cách kiểm thử | Kết quả mong đợi |
|---|---|---|
| Alert bắt đầu firing | Kích hoạt rule trong môi trường thử | Đúng receiver nhận thông báo ban đầu với owner và runbook |
| Nhiều alert cùng group | Kích hoạt nhiều route hoặc instance | Notification gom đúng phạm vi và vẫn liệt kê alert cụ thể |
| Severity tăng | Thay đổi điều kiện tác động theo kịch bản thử | Mức mới, lý do và hành động tiếp theo được hiển thị |
| Label severity thay đổi | Kiểm tra fingerprint và trạng thái alert cũ/mới | Không mất liên hệ lịch sử; xử lý resolved/firing đúng |
| Không acknowledge | Bỏ qua page trong môi trường thử | Escalation xảy ra đúng lịch và tới đúng vai trò |
| Alert còn firing | Giữ điều kiện quá repeat_interval | Reminder được gửi theo chính sách |
| Alert resolved | Khôi phục SLI qua cửa sổ xác nhận | Receiver nhận resolved nếu integration bật send_resolved |
| Phục hồi một phần | Khôi phục một region, giữ region khác lỗi | Chỉ phạm vi đã phục hồi được thông báo resolved |
| Group có firing và resolved | Cho một alert trong group phục hồi | Template hiển thị riêng hai danh sách |
| Receiver lỗi | Mô phỏng endpoint webhook không nhận | Có tín hiệu lỗi giao nhận và quy trình dự phòng |
| Nội dung thiếu link | Bỏ cấu hình runbook trong môi trường thử | Kiểm thử phát hiện thiếu ngữ cảnh trước production |
| Nội dung nhạy cảm | Dùng dữ liệu giả có trường nhạy cảm | Payload được lọc trước khi gửi |

Sau kiểm thử, hãy lưu bằng chứng về thời điểm firing, update, escalation, resolved và người nhận. Đo thời gian từ lúc alert phát hiện tới khi người trực nhận được page, acknowledge và thực hiện hành động đầu tiên.

## 13. Những lỗi thường gặp

- **Chỉ gửi thông báo ban đầu.** Người nhận không biết mức độ tăng, phạm vi mở rộng hoặc trạng thái phục hồi.
- **Đổi severity mà không giải thích.** Người nhận không biết điều gì khiến sự cố nghiêm trọng hơn.
- **Nhầm repeat notification với escalation.** Gửi lại không tự chuyển trách nhiệm hoặc tăng mức độ.
- **Thay label severity mà không xét alert identity.** Có thể tạo alert mới và kết thúc alert cũ.
- **Dùng summary chung chung.** Người trực phải mở nhiều hệ thống mới hiểu điều gì đang xảy ra.
- **Không nêu tác động đã xác minh.** Dễ khiến đội phản ứng sai mức hoặc đưa ra kết luận thiếu căn cứ.
- **Thông báo resolved quá sớm.** Một metric tốt trong một mẫu chưa chứng minh dịch vụ ổn định.
- **Nhầm alert resolved với incident closed.** Công việc điều tra và theo dõi có thể vẫn còn.
- **Template chỉ hiển thị CommonLabels.** Có thể bỏ mất trạng thái và phạm vi của từng alert trong group.
- **Grouping quá rộng.** Sự cố độc lập bị trộn vào một notification khó xử lý.
- **Không bật hoặc không kiểm tra send_resolved.** Người nhận không nhận được thông báo kết thúc như kỳ vọng.
- **Đưa dữ liệu nhạy cảm vào notification.** Nội dung có thể bị chuyển tiếp hoặc lưu ở nhiều hệ thống.
- **Không kiểm thử receiver lỗi.** Alert có thể được tạo nhưng không đến được người chịu trách nhiệm.

## 14. Tự kiểm tra

1. Severity, priority và escalation khác nhau như thế nào?
2. Vì sao thay đổi label severity có thể tạo alert identity mới?
3. Một thông báo severity change cần nêu những thông tin nào?
4. repeat_interval khác escalation như thế nào?
5. Một thông báo resolved cần bằng chứng gì?
6. Vì sao alert resolved không đồng nghĩa incident closed?
7. Khi notification group chứa cả alert firing và resolved, template nên trình bày ra sao?
8. Vì sao cần kiểm thử send_resolved và receiver lỗi?
9. Thông tin nào không nên xuất hiện trong notification?
10. Làm thế nào để bảo đảm lịch sử sự cố liên tục khi severity thay đổi?

**Gợi ý trả lời:** Severity mô tả mức ảnh hưởng; priority xác định thứ tự xử lý; escalation chuyển hoặc mở rộng trách nhiệm. Severity là label nên thay đổi có thể tạo fingerprint mới. Bản cập nhật cần nêu mức cũ/mới, bằng chứng, tác động và hành động. repeat_interval chỉ gửi lại notification cho alert còn firing; escalation cần chính sách và người nhận tiếp theo. Resolved cần SLI khỏe ổn định, telemetry mới và phạm vi đã xác minh. Incident có thể tiếp tục mở sau khi alert kết thúc. Template nên liệt kê firing và resolved riêng theo từng alert. Cần kiểm thử receiver và send_resolved để xác nhận đường truyền. Không gửi token, mật khẩu, dữ liệu cá nhân hoặc payload nhạy cảm. Dùng incident ID ổn định và timeline của incident management để nối các lần thay đổi.

Thông báo tốt giúp đội trực hiểu điều gì đã thay đổi, ai cần hành động và khi nào có thể xem sự cố là kết thúc. Khi thiết kế rõ severity, escalation, alert identity, grouping, nội dung resolved và bằng chứng phục hồi, thông báo trở thành một phần đáng tin cậy của quy trình xử lý sự cố thay vì chỉ là một dòng cảnh báo kỹ thuật.
