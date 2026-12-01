# Duy trì tiêu chí chất lượng khi số dịch vụ và đội vận hành tăng

Khi một nền tảng chỉ có vài service và một đội trực, chất lượng cảnh báo thường được duy trì bằng trao đổi trực tiếp: mọi người biết ai sở hữu service, ngưỡng nào có ý nghĩa và runbook nằm ở đâu. Khi số service, môi trường, region và đội vận hành tăng lên, cách làm dựa vào trí nhớ không còn đủ. Một service mới có thể phát page mà không có owner; hai đội có thể dùng severity khác nhau cho cùng một mức ảnh hưởng; rule được sao chép nhưng giữ nguyên threshold không phù hợp; dashboard và runbook có thể lỗi thời sau một lần đổi kiến trúc.

Duy trì chất lượng ở quy mô lớn đòi hỏi một tiêu chuẩn chung, quy trình onboarding và review có thể lặp lại, cùng số liệu cho thấy hệ thống cảnh báo đang giúp đội trực hay làm họ quá tải. Tiêu chuẩn phải đủ rõ để các đội tự triển khai, nhưng vẫn cho phép khác biệt hợp lý giữa API tương tác, pipeline dữ liệu, database và dịch vụ nền.

Bài học này thuộc phạm vi **DEVOPS_ALERTING_STRATEGY**: thiết kế cảnh báo vận hành có thể hành động dựa trên sức khỏe dịch vụ, SLO và ảnh hưởng tới người dùng; đặt ngưỡng, giảm nhiễu bằng grouping/inhibition, định tuyến tới đội trực, xây runbook và kiểm thử đường truyền. Mục tiêu là duy trì chất lượng đồng đều khi tổ chức mở rộng mà không biến quy trình thành một bộ thủ tục hình thức.

Sau bài học, người học có thể:

- Xây dựng bộ tiêu chí tối thiểu dùng chung cho mọi service và alert.
- Phân biệt tiêu chuẩn bắt buộc với phần được tùy chỉnh theo đặc tính workload.
- Quản lý service ownership, SLO, severity, labels, runbook và routing nhất quán.
- Thiết kế onboarding và quality gate trước khi một service được phép page.
- Đo chất lượng cảnh báo bằng actionability, noise, coverage, detection delay và phản hồi của đội trực.
- Tổ chức review định kỳ, xử lý ngoại lệ có thời hạn và cải tiến theo dữ liệu.

## 1. Vì sao mở rộng số service làm chất lượng cảnh báo suy giảm?

Mỗi service mới thêm vào hệ thống đều có thể mang theo metric, alert rule, dashboard, runbook, dependency và một nhóm chịu trách nhiệm. Nếu không có chuẩn chung, tổ chức sẽ tích lũy nhiều cách định nghĩa và vận hành khác nhau.

Những vấn đề thường xuất hiện:

- **Severity không nhất quán:** một đội dùng page cho CPU 80%, đội khác chỉ page khi user journey thất bại.
- **Không rõ ownership:** alert có tên service nhưng không có team nhận hoặc escalation path.
- **Rule sao chép thiếu ngữ cảnh:** threshold của service lớn được dùng cho service nhỏ, hoặc ngưỡng API áp vào batch job.
- **Thiếu SLO:** cảnh báo dựa trên CPU, memory và pod count mà không cho biết người dùng đang bị ảnh hưởng ra sao.
- **Nhiễu tăng theo số lượng:** mỗi replica hoặc dependency tạo một alert riêng, khiến một incident thành hàng trăm notification.
- **Runbook không đồng bộ:** liên kết hỏng, lệnh lỗi thời hoặc hướng dẫn không còn phù hợp với kiến trúc mới.
- **Không có kiểm thử chung:** một đội test route và receiver, đội khác chỉ kiểm tra cú pháp PromQL.
- **Không đo chất lượng:** tổ chức đếm số alert nhưng không biết bao nhiêu alert dẫn tới hành động hữu ích hoặc bao nhiêu incident bị bỏ sót.

Khi số service tăng, vấn đề không chỉ là có nhiều rule hơn. Số mối quan hệ giữa service, dependency, owner và notification cũng tăng. Một thay đổi trong shared database hoặc identity provider có thể ảnh hưởng nhiều đội; nếu mỗi đội định nghĩa alert độc lập, cùng một sự cố có thể tạo nhiều incident rời rạc.

## 2. Xác định một tiêu chuẩn chung có thể áp dụng

Tiêu chuẩn chất lượng cần mô tả điều kiện tối thiểu để một cảnh báo được xem là vận hành được. Không nên ép mọi service dùng cùng một ngưỡng hoặc cùng một dashboard. Chuẩn chung tập trung vào câu hỏi, metadata và bằng chứng mà mọi đội phải cung cấp.

### Các nguyên tắc nền tảng

1. **Tác động trước hạ tầng:** page phải gắn với user impact, SLO/SLA hoặc rủi ro vận hành cần phản ứng ngay.
2. **Một owner rõ ràng:** mọi alert có một đội chịu trách nhiệm chính và đường escalation.
3. **Có thể hành động:** thông báo nêu triệu chứng, phạm vi, mức độ, dashboard và runbook.
4. **Đo được chất lượng:** rule có thể kiểm thử và đánh giá bằng incident thực tế.
5. **Giảm nhiễu có kiểm soát:** grouping, deduplication và inhibition phải giữ lại tín hiệu quan trọng.
6. **Thay đổi có truy vết:** rule, ngưỡng, routing và runbook được quản lý trong version control hoặc hệ thống có lịch sử.
7. **Khác biệt phải có lý do:** service được phép tùy chỉnh theo workload, nhưng phải ghi rõ giả định và owner.

### Bộ tiêu chí tối thiểu cho một alert

| Tiêu chí | Yêu cầu |
|---|---|
| Mục tiêu | Nêu failure mode hoặc rủi ro cần phát hiện |
| Tác động | Liên hệ tới user journey, SLO/SLA hoặc tài nguyên có giới hạn |
| Severity | Dùng taxonomy chung và có lý do |
| Ownership | Có service owner, team trực và escalation |
| Tín hiệu | Metric có đơn vị, kiểu dữ liệu, label và nguồn rõ ràng |
| Điều kiện | Threshold, window, for và xử lý no data được giải thích |
| Ngữ cảnh | Summary, description, dashboard và runbook |
| Routing | Đã kiểm thử route, grouping và inhibition |
| Kiểm thử | Có test firing, non-firing và trường hợp biên |
| Vận hành | Có tiêu chí ack, mitigation và xác nhận phục hồi |

Một alert không đạt đủ điều kiện page có thể vẫn hữu ích dưới dạng dashboard, warning hoặc ticket. Không cần xóa mọi tín hiệu chưa đủ chất lượng; cần phân loại kênh và không gọi trực khi chưa có owner hoặc hành động rõ ràng.

## 3. Phân tầng service theo mức độ quan trọng

Không phải service nào cũng cần cùng mức đầu tư cảnh báo. Hãy phân tầng theo hậu quả khi service suy giảm, phụ thuộc downstream và khả năng khôi phục.

Ví dụ mô hình phân tầng:

| Tier | Đặc điểm | Kỳ vọng cảnh báo |
|---|---|---|
| Tier 0 – Nền tảng thiết yếu | Identity, network control plane, shared database hoặc thành phần có thể ảnh hưởng nhiều luồng cốt lõi | SLI/SLO rõ, page cho tác động nghiêm trọng, telemetry độc lập, runbook và diễn tập thường xuyên |
| Tier 1 – Luồng nghiệp vụ cốt lõi | Checkout, payment, login, order hoặc API chính | User journey SLI, burn-rate alert, owner trực và mitigation đã kiểm chứng |
| Tier 2 – Dịch vụ hỗ trợ | Search phụ trợ, reporting, internal API hoặc worker có workaround | Cảnh báo theo SLA, queue age, error rate và ticket/page theo tác động |
| Tier 3 – Công cụ nội bộ hoặc workload không khẩn cấp | Báo cáo, tác vụ định kỳ có thể chạy lại, môi trường thử nghiệm | Dashboard/ticket; page chỉ khi có rủi ro đặc biệt hoặc ảnh hưởng lan rộng |

Tier không phải nhãn để hạ thấp tầm quan trọng của người dùng. Một service Tier 3 có thể xử lý dữ liệu tài chính hoặc dữ liệu không thể tái tạo; trong trường hợp đó, hậu quả mất dữ liệu có thể khiến nó cần một số alert page riêng.

### Xác định tier bằng tác động

Đánh giá:

- Người dùng hoặc quy trình nào phụ thuộc vào service?
- Sự cố có làm dừng giao dịch, mất dữ liệu hoặc vi phạm nghĩa vụ hợp đồng không?
- Có workaround hoặc cơ chế failover không?
- Bao nhiêu service khác phụ thuộc vào nó?
- Thời gian phục hồi mục tiêu và thời gian chịu gián đoạn tối đa là bao lâu?
- Ai có khả năng thực hiện mitigation và có trực ngoài giờ không?

Tier nên được review khi kiến trúc, traffic, dependency hoặc nghiệp vụ thay đổi. Không dùng số lượng request làm tiêu chí duy nhất.

## 4. Quản lý service catalog và ownership

Một tiêu chuẩn alerting chỉ hoạt động khi biết service nào tồn tại, ai sở hữu và nó cung cấp chức năng gì. Service catalog là nguồn dữ liệu chung cho những thông tin đó.

Mỗi service nên có tối thiểu:

- Tên định danh ổn định và mô tả ngắn.
- Team owner và kênh liên hệ vận hành.
- Tier và môi trường được hỗ trợ.
- User journey hoặc workload quan trọng.
- SLO/SLA và liên kết dashboard.
- Dependency chính và failure domain.
- Runbook, repository và lịch sử thay đổi.
- Lịch trực và escalation path.

Labels trong Prometheus và Alertmanager nên dùng cùng giá trị với service catalog. Tránh để mỗi đội tự đặt team, service hoặc environment theo cách riêng khiến route matcher không đáng tin cậy.

### Ownership phải có người thay thế

Một team owner duy nhất giúp tránh mơ hồ, nhưng cần có primary và backup contact. Nếu team đổi tên, giải thể hoặc chuyển trách nhiệm, catalog, alert labels, route và runbook phải được cập nhật cùng một thay đổi.

Alert không có owner cần được đưa vào danh sách cần xử lý. Nếu alert page đang hoạt động nhưng owner không xác định, đó là rủi ro vận hành cần được escalation tới người quản lý service catalog.

### Quy tắc ownership cho shared dependency

Với shared database hoặc message broker:

- Đội platform/database sở hữu sức khỏe của thành phần dùng chung.
- Đội ứng dụng sở hữu user impact và cách service phản ứng với dependency.
- Incident commander điều phối khi nhiều service cùng bị ảnh hưởng.
- Alert gốc cần có owner dependency; alert user impact vẫn cần route tới owner của hành trình nghiệp vụ.

Không route tất cả cảnh báo downstream về đội database chỉ vì database là dependency. Đội ứng dụng vẫn chịu trách nhiệm về hành vi retry, timeout, fallback và trải nghiệm người dùng.

## 5. Chuẩn hóa SLO và cách dùng severity

SLO giúp các đội dùng một ngôn ngữ chung về độ tin cậy. Mỗi service cần xác định SLI đại diện cho kết quả mà người dùng quan tâm, cửa sổ đánh giá và mục tiêu tương ứng.

Ví dụ:

- API tương tác: tỷ lệ request thành công và latency.
- Checkout: tỷ lệ giao dịch hoàn tất, không chỉ HTTP 2xx.
- Background job: tỷ lệ hoàn thành đúng hạn và tuổi job cũ nhất.
- Data pipeline: freshness, completeness và correctness.
- Notification service: tỷ lệ gửi thông báo thành công và delivery latency.

### Severity taxonomy dùng chung

| Severity | Ý nghĩa | Kênh phản ứng điển hình |
|---|---|---|
| Page | Tác động nghiêm trọng đang diễn ra hoặc nguy cơ gần, cần người trực phản ứng ngay | On-call paging và escalation |
| Ticket | Vấn đề cần xử lý có thời hạn nhưng chưa cần đánh thức người trực | Ticket hoặc nhóm vận hành |
| Warning | Bất thường cần theo dõi, điều tra hoặc chủ động xử lý | Dashboard, chat hoặc ticket theo policy |
| Info | Sự kiện trạng thái phục vụ điều tra và audit | Log/event/dashboards |

Severity phải mô tả mức độ phản ứng, không phải mức CPU hay độ hiếm của metric. Một CPU alert có thể là warning nếu chưa có tác động; một lỗi business transaction có thể là page dù CPU thấp.

### Dùng burn rate để thống nhất mức độ khẩn cấp

Burn rate so sánh error ratio hiện tại với error budget fraction của SLO. Cảnh báo nhiều cửa sổ giúp phân biệt sự cố bùng phát nhanh với suy giảm kéo dài.

Các đội cần thống nhất:

- Cách định nghĩa SLI và error budget.
- Cửa sổ ngắn/dài dùng cho cảnh báo.
- Mức burn rate page và warning phù hợp từng tier.
- Cách xử lý traffic thấp hoặc không có sample.
- Cách phân biệt no data với không có lỗi.

Không bắt buộc mọi service có cùng SLO hoặc cùng threshold. Điều bắt buộc là mỗi mục tiêu có chủ sở hữu, lý do và cách kiểm chứng.

## 6. Chuẩn hóa labels, annotations và naming

Metadata nhất quán là điều kiện để grouping, inhibition, routing và phân tích liên service hoạt động.

### Bộ labels cơ bản

~~~yaml
labels:
  service: checkout
  team: payments
  environment: production
  region: region-a
  severity: page
  tier: tier-1
  category: user-impact
~~~

Tên và giá trị trên chỉ là ví dụ. Tổ chức cần có danh mục giá trị hợp lệ, quy tắc viết thường và quy trình thay đổi. Tránh label không ổn định như request ID, user ID, pod UID hoặc nội dung query vì cardinality có thể tăng mạnh.

### Annotations tối thiểu

~~~yaml
annotations:
  summary: "Tỷ lệ checkout thất bại tăng tại region-a"
  description: "Kiểm tra SLI checkout, payment dependency và traffic theo tenant."
  impact: "Người dùng có thể không hoàn tất giao dịch"
  dashboard_url: "https://monitoring.example/d/checkout"
  runbook_url: "https://runbooks.example/checkout"
~~~

Summary cần ngắn và mô tả điều đang xảy ra. Description cung cấp hướng kiểm tra. Impact nói rõ hệ quả. Dashboard và runbook phải truy cập được với đội nhận alert.

### Quy ước naming

Tên alert nên mô tả điều kiện hoặc tác động, ví dụ CheckoutHighErrorRatio, DatabaseLockWaitSustained, BackgroundJobAgeTooHigh. Recording rule nên thể hiện cấp aggregation, metric và cửa sổ như service:http_errors:rate5m.

Không thay đổi alertname hoặc labels tùy tiện vì chúng ảnh hưởng fingerprint, silence, deduplication, routing và báo cáo lịch sử. Nếu cần đổi, hãy có kế hoạch chuyển tiếp và kiểm thử.

## 7. Tạo bộ mẫu và thư viện rule dùng chung

Template giúp đội mới bắt đầu từ cấu trúc đã được review. Tuy nhiên, template chỉ là điểm xuất phát; threshold và expression phải được điều chỉnh theo metric, SLO và workload thực tế.

Một thư viện có thể chia theo:

- SLI/SLO cho HTTP API và user journey.
- Database, connection pool, lock và query.
- Background job, queue và data pipeline.
- Infrastructure, node, storage và network.
- Telemetry, scrape và alert delivery.

Mỗi template cần có:

- Mục đích và failure mode.
- Metric đầu vào, đơn vị và label yêu cầu.
- PromQL expression và giả định.
- Threshold/window/for có giải thích.
- Labels/annotations chuẩn.
- Test case dương tính, âm tính và dữ liệu biên.
- Dashboard và runbook tham khảo.
- Owner của template và lịch review.

### Ví dụ template page theo SLO

~~~yaml
groups:
  - name: service-slo-alerts
    interval: 30s
    rules:
      - alert: ServiceHighErrorRatio
        expr: |
          service:http_error_ratio:rate5m
          > on (service) group_left
          service:slo_error_budget_fraction
        for: 5m
        labels:
          severity: page
          category: user-impact
          team: service-owner
        annotations:
          summary: "Error ratio của service vượt ngưỡng SLO"
          description: "Kiểm tra SLI, burn rate, region và dependency."
          runbook_url: "https://runbooks.example/service-slo"
~~~

Đây là cấu trúc minh họa, không phải biểu thức dùng chung nguyên xi. Cần xác nhận metric, vector matching, cách biểu diễn error budget fraction và labels thực tế. Trong thực tế, alert burn rate thường cần logic nhiều cửa sổ và phân loại theo SLO cụ thể.

### Template không thay thế review

Một đội có thể dùng cùng template nhưng khác:

- SLI và cửa sổ đo.
- Threshold dựa trên SLO.
- Traffic floor.
- Severity và kênh phản ứng.
- Region/tenant cần phân rã.
- Runbook và hành động mitigation.

Review cần xác nhận những khác biệt này có lý do, không chỉ kiểm tra file giống mẫu.

## 8. Quality gate khi onboarding service mới

Không nên cho một service mới gửi page tới on-call chỉ vì nó đã có một rule firing. Onboarding cần một cổng chất lượng tối thiểu trước khi chuyển sang production paging.

### Giai đoạn 1: Đăng ký service

- Service có catalog entry, owner và backup.
- Tier, user journey và dependency được xác định.
- Team trực và escalation path có hiệu lực.

### Giai đoạn 2: Định nghĩa SLI/SLO

- Có ít nhất một SLI đại diện kết quả quan trọng.
- Mục tiêu và cửa sổ đánh giá có lý do.
- Metric có thể quan sát và phân rã theo failure domain cần thiết.
- No data và telemetry loss được xử lý riêng.

### Giai đoạn 3: Xây dựng alert và runbook

- Alert page gắn với tác động hoặc rủi ro cần phản ứng ngay.
- Labels/annotations theo chuẩn.
- Grouping/inhibition không che user impact.
- Runbook có xác minh, mitigation, điều kiện dừng và rollback.

### Giai đoạn 4: Kiểm thử

- Rule syntax và unit test đạt.
- Có test no data, traffic thấp và counter reset nếu phù hợp.
- Alertmanager route và receiver được xác minh.
- Notification tới đúng đội trong staging hoặc receiver thử nghiệm.
- Runbook đã được diễn tập.

### Giai đoạn 5: Observe và promotion

- Rule chạy observe qua workload đại diện.
- False positive, firing episodes và lead time được review.
- Owner chấp nhận page load dự kiến.
- Có canary scope và rollback.

Quality gate nên có kết quả rõ: ready for observe, ready for ticket, ready for page hoặc blocked. Nếu chưa đạt, nêu thiếu sót, owner và hạn hoàn thành; tránh trạng thái gần xong không có người chịu trách nhiệm.

## 9. Quản lý grouping, inhibition và routing trên quy mô nhiều đội

Khi nhiều service cùng dùng dependency, grouping và inhibition phải dựa trên failure domain có ý nghĩa, không chỉ dựa vào severity.

### Grouping

Chọn group key theo cách một đội có thể xử lý một incident:

- alertname, service, region cho cảnh báo theo service.
- cluster, database cho nhiều ứng dụng cùng phụ thuộc database.
- incident_key nếu có mã sự cố được chia sẻ.

Group quá rộng làm các sự cố độc lập bị gộp; group quá hẹp tạo notification storm. Review group key bằng các kịch bản một dependency lỗi, nhiều service lỗi và hai incident độc lập xảy ra cùng lúc.

### Inhibition

Inhibition có thể giảm alert thứ cấp khi alert nguyên nhân cấp cao đã firing. Nhưng cần:

- Source alert có owner và bằng chứng đủ tin cậy.
- Equality labels phản ánh đúng failure domain.
- Target chỉ gồm cảnh báo thực sự bị giải thích bởi source.
- User impact, data integrity và alert mất telemetry quan trọng vẫn được nhìn thấy.
- Có test khi label thiếu, cluster khác nhau và source resolve.

### Routing

Routing phải dùng service/team catalog làm nguồn chuẩn. Mỗi route page có receiver chính và escalation dự phòng. Khi shared dependency gây ảnh hưởng nhiều đội, incident command cần điều phối; alert user impact vẫn tới owner nghiệp vụ tương ứng.

## 10. Đo chất lượng cảnh báo ở cấp tổ chức

Đếm alert firing không đủ để đánh giá chất lượng. Một tổ chức cần một bộ chỉ số cân bằng giữa độ bao phủ, độ chính xác, khả năng hành động và gánh nặng cho đội trực.

### Chỉ số nên theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Actionable page rate | Tỷ lệ page dẫn tới hành động hoặc xác minh có ích |
| Non-actionable page rate | Tỷ lệ page không cần hành động sau review |
| False positive rate | Tỷ lệ alert firing không phản ánh điều kiện/rủi ro đã định nghĩa |
| Missed incident rate | Tỷ lệ incident đủ điều kiện không được phát hiện đúng hạn |
| Detection delay | Thời gian từ impact bắt đầu tới alert firing |
| Acknowledgement latency | Thời gian từ notification tới ack |
| Routing correctness | Tỷ lệ alert tới đúng owner/receiver |
| Runbook usability | Tỷ lệ lần runbook được mở và thực hiện thành công khi cần |
| Duplicate notification rate | Tỷ lệ thông báo lặp cho cùng một incident |
| Alert ownership coverage | Tỷ lệ alert có owner và escalation hợp lệ |

Định nghĩa mẫu số trước khi so sánh giữa các đội. Ví dụ, missed incident rate chỉ tính incident thuộc phạm vi rule và có bằng chứng đủ; không lấy tổng số ticket hỗ trợ làm mẫu số nếu nhiều ticket không phải sự cố vận hành.

### Phân tích theo team và service tier

Không dùng bảng xếp hạng đơn giản để phạt đội có nhiều alert. Tier 0 có thể có nhiều page hơn do mức độ quan trọng; một đội có ít page có thể là vì họ bỏ sót sự cố. Cần phân tích theo:

- Service tier và loại workload.
- Traffic volume và số user journey.
- Số incident thực tế.
- Mức độ phức tạp dependency.
- Số page có hành động hữu ích.
- Coverage và miss rate.

Mục tiêu là tìm service cần hỗ trợ và pattern thiết kế chung, không tạo động cơ để đội giảm page bằng cách nâng ngưỡng tùy tiện.

### Theo dõi xu hướng thay vì một kỳ đơn lẻ

Page load có thể tăng theo mùa vụ, traffic hoặc thay đổi kiến trúc. Review theo chu kỳ đủ dài và so sánh cùng điều kiện. Khi một chỉ số thay đổi đột ngột, kiểm tra cả thay đổi trong hệ thống cảnh báo và thay đổi trong dịch vụ.

## 11. Thiết lập nhịp review và quản trị ngoại lệ

Chất lượng cảnh báo cần được duy trì liên tục, không chỉ khi onboarding.

### Review sau incident

Sau incident nghiêm trọng hoặc missed incident:

1. Xác định alert nào đã phát hiện, alert nào bỏ sót hoặc tới sai nơi.
2. Kiểm tra timeline, SLI, rule, grouping, inhibition và delivery.
3. Tạo action item có owner và hạn hoàn thành.
4. Bổ sung test hồi quy từ failure mode.
5. Cập nhật runbook và service catalog.

### Review định kỳ

Tần suất phụ thuộc tier và mức thay đổi:

- Tier 0/Tier 1: review thường xuyên hơn, đặc biệt sau release lớn hoặc thay đổi dependency.
- Tier 2: review theo chu kỳ vận hành và sau incident đáng kể.
- Tier 3: review khi workload hoặc owner thay đổi và theo lịch định kỳ.

Trong mỗi lần review, kiểm tra alert không firing lâu ngày, owner không còn hợp lệ, runbook link hỏng, route không có receiver và rule có query cost bất thường.

### Ngoại lệ phải có thời hạn

Một service có thể chưa đáp ứng tiêu chuẩn vì thiếu metric hoặc đang trong quá trình migration. Ngoại lệ cần:

- Lý do và rủi ro chấp nhận.
- Phạm vi service/rule được áp dụng.
- Owner chịu trách nhiệm.
- Biện pháp tạm thời.
- Ngày hết hạn hoặc ngày review.
- Điều kiện để đóng ngoại lệ.

Không dùng ngoại lệ vô thời hạn để hợp thức hóa alert không có owner hoặc page không có runbook. Nếu ngoại lệ hết hạn, hệ thống cần nhắc owner và đưa vấn đề lên cấp quản lý phù hợp.

## 12. Ví dụ: tổ chức mở rộng từ 8 lên 60 service

Một nền tảng ban đầu có 8 service do một đội vận hành. Khi mở rộng lên 60 service và 5 đội, mỗi nhóm tự tạo dashboard và alert. Sau vài tháng:

- Một incident database tạo hơn 70 notification.
- Một số page route tới đội cũ sau khi ownership đã đổi.
- Có service chỉ cảnh báo CPU, không có SLI nghiệp vụ.
- Một số alert có runbook URL trả 404.
- Không ai biết rule nào còn được dùng và ai chịu trách nhiệm.

Tổ chức triển khai service catalog với owner, tier, SLO và dependency. Một bộ labels chung được áp dụng; thư viện template cung cấp rule theo loại workload; quality gate yêu cầu runbook và route test trước khi page.

Đội platform tạo dashboard chất lượng cảnh báo theo tier, gồm actionable page rate, missed incident, routing correctness và owner coverage. Các đội tự quản lý threshold và SLI trong phạm vi chuẩn chung. Ngoại lệ được ghi owner và thời hạn.

Sau một quý, số notification trùng lặp giảm do grouping theo dependency; route sai được phát hiện qua quality gate; missed incident review dẫn tới thêm SLI theo region cho hai service. Page volume không nhất thiết giảm ở mọi đội, nhưng các page còn lại có ngữ cảnh và hành động rõ hơn.

## 13. Ví dụ: một template chung nhưng threshold khác nhau

Hai service dùng cùng template alert latency:

- Service A xử lý API tương tác với SLO p99 dưới 300 ms.
- Service B là báo cáo nội bộ, có SLO hoàn thành dưới 10 phút.

Nếu copy threshold 300 ms cho cả hai, Service B có thể page liên tục dù workload hoàn toàn bình thường. Nếu dùng threshold 10 phút cho Service A, người dùng có thể chịu latency cao trong thời gian dài trước khi cảnh báo.

Template chung nên chuẩn hóa tên, labels, annotations, test và cách liên kết SLO. Mỗi service cung cấp mục tiêu, metric và window phù hợp. Review cần kiểm tra threshold dựa trên SLO được phê duyệt, không dựa trên việc hai file có giống nhau hay không.

## 14. Quản lý thay đổi và kiểm soát chất lượng theo vòng đời

Mọi thay đổi rule hoặc routing có thể làm thay đổi hành vi trực của tổ chức. Quy trình thay đổi cần lưu:

- Người đề xuất và reviewer.
- Service, tier và owner.
- Lý do thay đổi và incident/metric hỗ trợ.
- Diff của expression, labels, annotations và route.
- Kết quả promtool/unit test.
- Kết quả observe hoặc canary nếu thay đổi có ảnh hưởng page.
- Kế hoạch rollback.

### Review theo mức rủi ro

- Thay đổi wording annotation có thể cần review nhẹ nhưng vẫn kiểm tra link.
- Thay đổi threshold hoặc for cần đánh giá detection delay và noise.
- Thay đổi labels, group key hoặc inhibition cần test routing và suppression.
- Thay đổi SLI/SLO cần owner nghiệp vụ và platform review.
- Thay đổi receiver/escalation cần kiểm thử notification delivery.

Không phải mọi thay đổi đều cần cùng quy trình phê duyệt. Mức kiểm soát phải tương xứng với khả năng làm bỏ sót incident hoặc tạo page diện rộng.

### Quản lý thay đổi alertname/fingerprint

Đổi alertname hoặc labels định danh có thể tạo fingerprint mới, làm silence cũ không còn khớp và lịch sử thống kê bị chia tách. Khi đổi, cần:

- Xác định ảnh hưởng tới dashboard, silence, inhibition và route.
- Có kế hoạch chuyển tiếp hoặc chấp nhận fingerprint mới.
- Kiểm tra alert cũ resolve và alert mới firing đúng.
- Thông báo cho đội trực về thay đổi có ảnh hưởng notification.

## 15. Sai lầm thường gặp khi mở rộng

- **Áp một threshold cho mọi service:** workload và SLO khác nhau; chỉ chuẩn hóa cấu trúc và cách giải thích.
- **Không có service catalog:** team labels và ownership nhanh chóng lỗi thời.
- **Đếm alert thay cho chất lượng:** số page thấp có thể là bỏ sót, số page cao có thể là incident thực sự.
- **Dùng template như chính sách cứng:** template không thay thế SLO, runbook và review theo service.
- **Chỉ đo false positive:** bỏ qua missed incident và coverage.
- **Không có owner backup:** route đúng team nhưng không ai nhận khi team đổi hoặc người trực vắng.
- **Inhibition quá rộng:** giảm nhiễu bằng cách che luôn user impact.
- **Ngoại lệ không hết hạn:** tiêu chuẩn chung bị phân mảnh theo thời gian.
- **Review chỉ sau incident lớn:** alert lỗi nhỏ và runbook hỏng tích tụ cho tới khi xảy ra sự cố nghiêm trọng.
- **Không kiểm thử sau đổi routing:** notification có thể đi sai đội dù Prometheus rule vẫn firing.
- **Khuyến khích đội giảm page bằng mọi giá:** tạo động cơ nâng threshold và làm giảm coverage.

## 16. Checklist duy trì chất lượng ở quy mô tổ chức

### Nền tảng chung

- [ ] Service catalog có owner, backup, tier và dependency.
- [ ] Taxonomy severity và quy tắc routing được thống nhất.
- [ ] Labels/annotations có schema và giá trị hợp lệ.
- [ ] SLO/SLI được xác định cho user journey hoặc workload quan trọng.
- [ ] Template và thư viện rule có owner, version và test.

### Onboarding service

- [ ] Service đăng ký owner và tier.
- [ ] Có SLI/SLO, dashboard và metric đủ tin cậy.
- [ ] Alert page có tác động, threshold và window có lý do.
- [ ] Runbook có xác minh, mitigation, rollback và escalation.
- [ ] Grouping/inhibition và route đã được test.
- [ ] Observe/canary hoàn tất trước promotion khi phù hợp.

### Vận hành liên tục

- [ ] Có chỉ số actionability, noise, coverage và detection delay.
- [ ] Missed incident được review từ nguồn độc lập.
- [ ] Runbook, owner và receiver được kiểm tra định kỳ.
- [ ] Ngoại lệ có owner và ngày hết hạn.
- [ ] Thay đổi rule có review, test và rollback.
- [ ] Có nhịp review sau incident và theo tier.

## 17. Tự kiểm tra

**Tình huống A:** một đội có page volume thấp nhất tổ chức nhưng cũng có ba incident không được alert phát hiện. Có thể xem đội đó có chất lượng alert tốt nhất không?

Trả lời mong đợi: không. Cần đánh giá missed incident, coverage, SLO và actionability. Page volume thấp không chứng minh chất lượng cao.

**Tình huống B:** một service mới có Prometheus rule và dashboard nhưng không có owner backup hoặc runbook. Có thể bật page không?

Trả lời mong đợi: chưa. Cần owner, escalation và runbook có thể hành động; trong thời gian hoàn thiện có thể quan sát hoặc ticket theo chính sách.

**Tình huống C:** hai service dùng cùng template nhưng có SLO latency khác nhau đáng kể. Có cần dùng cùng threshold để giữ tiêu chuẩn không?

Trả lời mong đợi: không. Chuẩn hóa cấu trúc, metadata, test và quy trình; threshold phải dựa trên SLO và workload của từng service.

**Tình huống D:** một ngoại lệ cho phép alert thiếu runbook đã quá hạn nhưng vẫn đang page. Cần làm gì?

Trả lời mong đợi: đưa ngoại lệ lên owner và quản lý chịu trách nhiệm, đánh giá rủi ro, hoàn thiện runbook hoặc chuyển kênh phản ứng an toàn theo quy trình. Không để ngoại lệ vô thời hạn.

## Kết luận

Khi số service và đội vận hành tăng, chất lượng cảnh báo cần được duy trì bằng tiêu chuẩn chung, service catalog, SLO, ownership, template, quality gate và review dựa trên dữ liệu. Chuẩn hóa cách mô tả, định tuyến và kiểm thử giúp các đội phối hợp; ngưỡng và SLI vẫn phải phản ánh workload riêng. Theo dõi cả page hữu ích lẫn incident bị bỏ sót, quản lý ngoại lệ có thời hạn và kiểm tra sau thay đổi để hệ thống cảnh báo tiếp tục đáng tin cậy khi tổ chức mở rộng.
