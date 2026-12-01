# Cập nhật quy tắc từ phân tích sau sự cố

Một sự cố đã kết thúc nhưng giá trị học được chỉ được giữ lại khi hệ thống vận hành thay đổi. Nếu postmortem xác định rằng cảnh báo đến muộn, không nhận ra tác động tới người dùng, gửi sai đội hoặc không phát hiện một failure mode quan trọng, cần chuyển phát hiện đó thành thay đổi cụ thể trong telemetry, alert rule, routing, runbook và kiểm thử. Nếu chỉ ghi action item chung chung như “cải thiện monitoring”, cùng một khoảng trống có thể xuất hiện ở sự cố tiếp theo.

Bài học này thuộc chương **Đánh giá và cải tiến** của module **DEVOPS_ALERTING_STRATEGY** — thiết kế cảnh báo vận hành có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Trọng tâm là chuyển bằng chứng sau sự cố thành quy tắc cảnh báo có thể kiểm chứng, có owner, có hành động và có tiêu chí đánh giá sau triển khai.

Sau bài học, người vận hành có thể:

- Trích xuất khoảng trống phát hiện và phản hồi từ timeline, tác động người dùng và nguyên nhân đã xác minh.
- Phân biệt hành động cải tiến telemetry, alert rule, routing, runbook và quy trình ứng phó.
- Viết rule dựa trên tín hiệu trực tiếp của người dùng, SLI/SLO và failure mode đã quan sát.
- Chọn threshold, cửa sổ đánh giá, thời gian duy trì và severity phù hợp với ngân sách phát hiện.
- Bổ sung owner, annotation, dashboard và runbook để alert có thể hành động.
- Viết kiểm thử hồi quy cho tình huống đã xảy ra và các trường hợp biên.
- Triển khai thay đổi an toàn, đo kết quả và quản lý vòng đời của rule.

## 1. Từ postmortem đến thay đổi có thể kiểm chứng

Postmortem cung cấp bằng chứng về điều gì đã xảy ra, vì sao hệ thống không ngăn được hoặc không phát hiện sớm, người dùng bị ảnh hưởng ra sao và đội vận hành đã phản ứng như thế nào. Alert rule chỉ là một trong nhiều biện pháp có thể giải quyết khoảng trống đó.

Một kết luận sau sự cố nên được chuyển thành câu hỏi cụ thể:

- Tín hiệu nào đã thay đổi trước hoặc trong lúc tác động xảy ra?
- Tín hiệu đó đã được thu thập chưa, có đủ mới và đủ độ phân giải không?
- Rule hiện tại có theo dõi tín hiệu đó không?
- Nếu rule đã firing, vì sao notification không đến đúng người hoặc không dẫn tới hành động?
- Nếu rule không firing, thiếu metric, thiếu điều kiện, sai ngưỡng hay sai phạm vi?
- Cần kiểm thử nào để chứng minh khoảng trống đã được khắc phục?

Không phải mọi nguyên nhân gốc đều nên tạo một alert mới. Một lỗi do thiếu capacity có thể cần autoscaling, quota hoặc load test; alert chỉ phát hiện tình trạng tiến gần giới hạn. Một lỗi do thao tác triển khai có thể cần guardrail trong CI/CD và rollback; alert là lớp phát hiện bổ sung. Một vấn đề đã được phát hiện nhanh và xử lý tốt có thể chỉ cần cải thiện runbook hoặc ghi nhận tri thức, không cần thêm rule.

### Phân loại đầu ra của postmortem

| Loại phát hiện | Ví dụ | Đầu ra phù hợp |
|---|---|---|
| Thiếu tín hiệu | Không có metric về tuổi message trong queue | Instrumentation/exporter và dashboard |
| Có tín hiệu nhưng không có rule | Backlog tăng nhiều giờ nhưng không phát cảnh báo | Alert rule với ngưỡng và thời gian duy trì |
| Rule phát hiện muộn | Chỉ alert khi error rate đã rất cao | Dùng SLI/SLO burn rate hoặc tín hiệu sớm hơn |
| Rule quá nhạy | Spike ngắn gây page dù người dùng không bị ảnh hưởng | Điều chỉnh window, threshold, mẫu số hoặc severity |
| Không rõ tác động | Alert chỉ báo CPU cao mà không nêu service hoặc user impact | Bổ sung SLI, dashboard và annotation |
| Định tuyến sai | Alert đến đội consumer trong khi owner là đội nền tảng | Sửa ownership metadata và route |
| Thiếu hướng dẫn | On-call phải tự tìm lệnh và dashboard | Cập nhật runbook, liên kết trong alert |
| Thiếu kiểm thử | Rule cũ bị thay đổi mà không có regression test | Thêm rule unit test và routing test |

Mỗi action item nên có một đầu ra quan sát được. Ví dụ “thêm alert cho queue” chưa đủ cụ thể. Một action tốt hơn là “tạo metric queue oldest-message age, cảnh báo warning khi vượt 2 phút liên tục 10 phút, route tới đội Messaging, kèm runbook kiểm tra consumer lag và test dữ liệu tăng/giảm”.

## 2. Đọc timeline để tìm khoảng trống phát hiện

Bắt đầu bằng timeline có các mốc tối thiểu:

1. Thay đổi hoặc điều kiện khởi phát.
2. Thời điểm tín hiệu đầu tiên xuất hiện.
3. Thời điểm người dùng đầu tiên bị ảnh hưởng.
4. Thời điểm alert đầu tiên firing.
5. Thời điểm notification tới đúng đội.
6. Thời điểm người trực acknowledge.
7. Thời điểm bắt đầu giảm tác động.
8. Thời điểm dịch vụ phục hồi và alert resolved.

Từ các mốc này, tính những khoảng thời gian quan trọng:

- **Time to detect (TTD):** từ khi tác động bắt đầu hoặc tín hiệu đủ điều kiện xuất hiện đến khi alert firing.
- **Time to notify:** từ alert firing đến khi notification được receiver chấp nhận.
- **Time to acknowledge (TTA):** từ notification đến khi người trực xác nhận.
- **Time to mitigate (TTM):** từ lúc phát hiện đến khi tác động được giảm đáng kể.
- **Time to recover:** từ lúc sự cố bắt đầu đến khi dịch vụ phục hồi.

Cần thống nhất mốc bắt đầu. TTD tính từ lúc tác động tới người dùng khác với thời gian từ lúc metric đổi trạng thái. Nếu không có bằng chứng chính xác về thời điểm bắt đầu, ghi rõ khoảng ước lượng thay vì tạo độ chính xác giả.

Ví dụ:

| Mốc | Thời gian |
|---|---|
| Queue bắt đầu tăng nhanh | 10:02 |
| Người dùng thấy kết quả xử lý chậm | 10:07 |
| Alert CPU firing | 10:14 |
| On-call nhận notification | 10:16 |
| Phát hiện consumer bị kẹt | 10:21 |
| Giảm concurrency và khôi phục consumer | 10:29 |
| Backlog trở về mức bình thường | 10:46 |

Timeline cho thấy alert CPU không phải tín hiệu tốt nhất để phát hiện tác động. Queue age và consumer progress đã thay đổi trước đó. Một rule mới có thể phát hiện sớm hơn, nhưng cần xác nhận rằng queue age tăng đủ lâu mới biểu thị nguy cơ với người dùng và không tạo page khi batch workload hợp lệ.

### Phân biệt nguyên nhân và tín hiệu

Nguyên nhân gốc trả lời vì sao sự cố xảy ra; tín hiệu cảnh báo trả lời khi nào hệ thống cần người hành động. Hai thứ liên quan nhưng không nhất thiết giống nhau.

Ví dụ, nguyên nhân là connection pool bị cạn do một phiên bản mới giữ connection quá lâu. Tín hiệu hữu ích có thể là tỷ lệ request timeout, queue wait time hoặc SLO burn rate. Alert “phiên bản X có bug” thường quá đặc thù và có thể mất giá trị khi kiến trúc thay đổi. Rule nên theo dõi điều kiện vận hành và tác động ổn định hơn, còn version/deployment metadata giúp khoanh vùng điều tra.

## 3. Chọn failure mode cần được cảnh báo

Không biến mọi dòng trong phần nguyên nhân gốc thành alert. Trước khi viết rule, mô tả failure mode theo cấu trúc:

- **Điều kiện:** thành phần hoặc luồng nào đang suy giảm?
- **Tác động:** người dùng, SLO hoặc hoạt động vận hành nào bị ảnh hưởng?
- **Tín hiệu:** metric/event nào chứng minh điều kiện?
- **Ngưỡng và thời gian:** khi nào cần hành động?
- **Owner:** đội nào có thể xử lý?
- **Hành động:** người trực cần làm gì sau khi nhận alert?

Ví dụ:

| Failure mode | Tác động | Tín hiệu ưu tiên |
|---|---|---|
| Consumer dừng xử lý message | Kết quả nghiệp vụ bị trễ | Oldest message age, processing rate |
| Dependency timeout tăng | Request của người dùng chậm hoặc lỗi | Dependency error ratio, request latency |
| Certificate sắp hết hạn | Kết nối có thể thất bại sau thời điểm hết hạn | Certificate expiry time |
| Database connection pool cạn | Request chờ hoặc timeout | Pool saturation, wait duration, error rate |
| Replication lag tăng | Dữ liệu đọc bị cũ hoặc failover rủi ro | Replication lag và SLO liên quan |
| Một vùng mất traffic bất thường | Người dùng vùng đó không truy cập được | Request volume theo region, synthetic probe |
| Retry storm | Tải khuếch đại và làm dependency suy giảm | Retry ratio, request amplification |

Ưu tiên tín hiệu gần trải nghiệm người dùng hoặc SLO. Tín hiệu nguyên nhân như CPU, memory, queue depth rất hữu ích để chẩn đoán và cảnh báo sớm, nhưng chỉ nên paging khi có quan hệ đủ rõ với nguy cơ hoặc tác động. Một CPU cao trong thời gian ngắn không tự động đồng nghĩa dịch vụ không khỏe.

Có thể chia alert thành ba nhóm:

- **User-impact alert:** SLI/SLO cho thấy người dùng đang bị ảnh hưởng; thường là tín hiệu paging chính.
- **Early-warning alert:** dấu hiệu sớm cho thấy failure mode có thể xảy ra; thường là warning tới owner.
- **Diagnostic alert:** giúp khoanh vùng nguyên nhân; có thể hiển thị trên dashboard hoặc gửi notification không paging.

## 4. Viết action item có thể thực hiện

Một action item tốt gắn phát hiện sau sự cố với một thay đổi và tiêu chí nghiệm thu. Có thể dùng mẫu:

| Trường | Nội dung cần ghi |
|---|---|
| Finding | Điều gì đã xảy ra và bằng chứng ở đâu |
| Gap | Vì sao alert hiện tại không phát hiện hoặc không dẫn tới hành động |
| Change | Metric, rule, route, runbook hoặc test nào sẽ thay đổi |
| Owner | Người/đội chịu trách nhiệm thực hiện |
| Priority | Mức ưu tiên theo tác động và rủi ro |
| Due date | Hạn hoàn thành |
| Acceptance criteria | Điều kiện đo được để xác nhận |
| Regression test | Dữ liệu hoặc kịch bản phải chạy |
| Rollback | Cách quay lại nếu rule gây nhiễu hoặc mất tín hiệu |

Ví dụ action item:

- Finding: backlog của queue thanh toán tăng trong 9 phút trước khi error rate vượt ngưỡng.
- Gap: chỉ có alert CPU và pod restart; không đo tuổi message cũ nhất.
- Change: export metric oldest-message age; tạo warning khi lớn hơn 120 giây trong 10 phút; tạo critical khi lớn hơn 300 giây và SLO thanh toán đang burn nhanh.
- Owner: đội Messaging phối hợp đội Checkout.
- Acceptance: test tăng backlog phải firing đúng mức; khi consumer phục hồi alert phải resolved; alert tới đúng receiver và có runbook.
- Regression: kiểm thử batch window hợp lệ, traffic thấp, metric missing và queue age thực sự tăng.
- Rollback: tắt rule mới nếu metric sai đơn vị hoặc tạo page không kiểm soát; giữ metric để điều tra.

Không dùng action item “điều chỉnh threshold” nếu chưa ghi rõ threshold mới dựa trên baseline hoặc SLO nào. Không đặt owner là “DevOps” chung chung nếu tổ chức có đội sở hữu cụ thể.

## 5. Thiết kế rule từ SLI/SLO và tín hiệu sự cố

Một rule cần trả lời bốn điều:

1. Điều kiện có ý nghĩa với người dùng hoặc failure mode đã xác minh là gì?
2. Ngưỡng được suy ra từ SLO, baseline, capacity hoặc thời gian phục hồi như thế nào?
3. Cần điều kiện duy trì bao lâu để loại nhiễu mà không phát hiện quá muộn?
4. Khi firing, ai cần hành động và hành động nào được kỳ vọng?

### Ưu tiên SLO burn rate cho tác động người dùng

Nếu postmortem cho thấy người dùng bị ảnh hưởng trước khi metric hạ tầng vượt ngưỡng, hãy cân nhắc alert theo mức tiêu thụ error budget. Ví dụ SLO availability là 99.9%, tỷ lệ lỗi cho phép là 0.1% (0.001). Burn rate là tỷ lệ lỗi quan sát được chia cho tỷ lệ lỗi cho phép.

Ví dụ rule nhiều cửa sổ:

~~~yaml
groups:
  - name: checkout-slo-alerts
    rules:
      - alert: CheckoutAvailabilityBudgetBurnFast
        expr: |
          (
            sum by (service) (
              rate(http_requests_total{service="checkout",status=~"5.."}[5m])
            )
            /
            sum by (service) (
              rate(http_requests_total{service="checkout"}[5m])
            )
          ) > 14.4 * 0.001
          and on (service)
          (
            sum by (service) (
              rate(http_requests_total{service="checkout",status=~"5.."}[1h])
            )
            /
            sum by (service) (
              rate(http_requests_total{service="checkout"}[1h])
            )
          ) > 14.4 * 0.001
        for: 2m
        labels:
          severity: critical
          owner_team: checkout-platform
          alert_family: slo
        annotations:
          summary: "Checkout đang tiêu thụ error budget quá nhanh"
          description: "Tỷ lệ lỗi vượt ngưỡng burn rate ở cả cửa sổ 5 phút và 1 giờ. Kiểm tra SLO và runbook."
          runbook_url: "REPLACE_WITH_CHECKOUT_RUNBOOK"
~~~

Ngưỡng 14.4 là ví dụ fast-burn; cần xác định cửa sổ, thời gian phát hiện và phần error budget chấp nhận tiêu thụ theo SLO thực tế. Kiểm tra metric có đúng nhãn status, mẫu số và traffic. Khi không có traffic, phép chia có thể không trả chuỗi thời gian; cần một alert riêng cho missing telemetry hoặc traffic bất thường. Không dùng rule này như công thức mặc định cho mọi dịch vụ.

### Cảnh báo failure mode đã quan sát

Nếu postmortem chỉ ra queue age tăng trước khi người dùng bị ảnh hưởng, có thể thêm rule cảnh báo sớm:

~~~yaml
groups:
  - name: checkout-queue-alerts
    rules:
      - alert: CheckoutQueueOldestMessageAgeHigh
        expr: |
          max by (queue, service) (
            queue_oldest_message_age_seconds{service="checkout"}
          ) > 120
        for: 10m
        labels:
          severity: warning
          owner_team: messaging-platform
          alert_family: dependency
        annotations:
          summary: "Tuổi message cũ nhất của queue checkout tăng cao"
          description: "Oldest message age vượt 120 giây liên tục 10 phút. Kiểm tra consumer progress và backlog."
          runbook_url: "REPLACE_WITH_MESSAGING_RUNBOOK"
~~~

Metric và label trong ví dụ là minh họa; exporter thực tế có thể dùng tên khác. Ngưỡng 120 giây phải dựa trên SLA xử lý nghiệp vụ, tốc độ tăng backlog và thời gian khôi phục. Nếu batch job được phép chờ lâu, cần tách queue hoặc workload class thay vì áp dụng cùng ngưỡng.

### Dùng tín hiệu nguyên nhân như cảnh báo hỗ trợ

Một rule về pool saturation có thể giúp owner phát hiện sớm:

~~~yaml
- alert: CheckoutConnectionPoolSaturated
  expr: |
    (
      db_pool_connections_in_use{service="checkout"}
      /
      db_pool_connections_max{service="checkout"}
    ) > 0.9
  for: 10m
  labels:
    severity: warning
    owner_team: checkout-platform
    alert_family: capacity
  annotations:
    summary: "Connection pool checkout gần cạn"
    description: "Mức sử dụng pool vượt 90% trong 10 phút. Kiểm tra wait time, timeout và tải dependency."
    runbook_url: "REPLACE_WITH_CHECKOUT_RUNBOOK"
~~~

Rule này phù hợp làm early warning nếu pool saturation thường dẫn tới timeout trong sự cố đã phân tích. Nếu pool có thể ở mức 95% bình thường mà không gây wait, cần kết hợp wait duration hoặc timeout ratio để tránh false positive.

## 6. Đặt threshold, cửa sổ và severity từ bằng chứng

Không chọn ngưỡng chỉ vì nó tròn số hoặc dễ nhớ. Dùng dữ liệu postmortem và baseline để xác định:

- Giá trị bình thường theo giờ, ngày, mùa vụ và loại workload.
- Mức bắt đầu gây tác động hoặc làm error budget burn nhanh.
- Khoảng thời gian từ tín hiệu sớm tới tác động.
- Thời gian đội trực cần để can thiệp trước khi tình hình xấu đi.
- Khả năng metric dao động hoặc thiếu mẫu.

Nếu tín hiệu bắt đầu lúc 10:02 và người dùng bị ảnh hưởng lúc 10:07, một rule có for 10 phút chắc chắn phát hiện quá muộn. Nhưng giảm for xuống 0 có thể gây page vì spike ngắn. Hãy chọn cửa sổ sao cho thời gian phát hiện cộng thời gian notify vẫn nằm trong khoảng có thể giảm tác động, và dùng SLO burn alert cho trường hợp tác động đã xảy ra.

| Mức | Mục đích | Ví dụ |
|---|---|---|
| Info | Ghi nhận thay đổi để phân tích | Metric bất thường nhẹ, chưa cần hành động |
| Warning | Owner cần kiểm tra hoặc xử lý trong giờ làm việc | Queue age tăng kéo dài nhưng SLO chưa bị ảnh hưởng |
| Critical | Cần đội trực hành động ngay | SLO burn nhanh, luồng nghiệp vụ bị gián đoạn hoặc failover thất bại |

Severity phải gắn với hành động, thời gian phản hồi và escalation policy. Không nâng tất cả alert mới lên critical chỉ vì chúng xuất phát từ postmortem nghiêm trọng. Không hạ severity để giảm số page nếu failure mode vẫn có thể gây tác động lớn.

## 7. Bổ sung metadata và ngữ cảnh hành động

Rule mới hoặc rule được sửa phải có ownership rõ ràng. Metadata tối thiểu thường gồm:

- service hoặc dependency ID ổn định.
- owner_team khớp service catalog.
- severity theo chính sách phản hồi.
- alert_family để grouping và review.
- summary nêu service và triệu chứng.
- description nêu ngưỡng, cửa sổ và tác động cần xác minh.
- runbook_url và dashboard_url hợp lệ.

Ví dụ annotation không nên chỉ ghi “high latency”. Hãy nêu rõ p99 hoặc SLO nào vượt ngưỡng, trong khoảng nào, service/route nào bị ảnh hưởng và link runbook nào hướng dẫn xử lý.

Không đưa request ID, user ID, token, email cá nhân hoặc payload nhạy cảm vào labels. Labels cần ổn định và cardinality thấp; dữ liệu điều tra chi tiết nên nằm trong trace/log có kiểm soát truy cập.

Nếu postmortem cho thấy alert tới sai đội, hãy sửa ownership catalog và routing cùng với rule. Không chỉ thêm owner_team vào rule rồi giả định notification tự tới đúng nơi; cần kiểm tra receiver, route matcher, escalation policy và fallback khi owner không hợp lệ.

## 8. Cập nhật runbook cùng lúc với rule

Một rule mới có thể tăng số alert nhưng không tăng khả năng xử lý nếu người trực không biết làm gì. Mỗi thay đổi cần xem runbook có cần cập nhật không.

Runbook nên ghi:

1. Ý nghĩa alert và failure mode đã được xác minh.
2. SLI/SLO hoặc ngưỡng metric liên quan.
3. Dashboard và query dùng để xác nhận.
4. Các nguyên nhân có khả năng và thứ tự khoanh vùng.
5. Hành động giảm tác động đã được kiểm thử.
6. Điều kiện rollback hoặc failover và người có quyền thực hiện.
7. Tiêu chí xác nhận phục hồi.
8. Owner và đường escalation.

Ví dụ, postmortem xác định consumer bị kẹt do connection pool. Runbook cần hướng dẫn kiểm tra active/idle connections, wait duration, retry rate, consumer lag và thay đổi deploy gần nhất. Không chỉ thêm lệnh restart consumer nếu restart có thể làm tăng retry storm hoặc gây duplicate processing.

Giữ runbook URL ổn định và kiểm tra truy cập trong CI hoặc quy trình review. Nếu URL thay đổi, sửa annotation của rule cùng lúc.

## 9. Kiểm thử hồi quy từ sự cố đã xảy ra

Mỗi alert rule được tạo hoặc thay đổi từ postmortem cần có test case đại diện cho failure mode đã gặp và tình huống bình thường dễ gây false positive.

### Bộ test tối thiểu

| Kịch bản | Kết quả mong đợi |
|---|---|
| Tín hiệu giống sự cố cũ | Rule firing trong thời gian mục tiêu |
| Tín hiệu ở mức bình thường | Không firing |
| Spike ngắn dưới thời gian duy trì | Không page nếu policy yêu cầu kéo dài |
| Traffic thấp hoặc bằng 0 | Không tạo tỷ lệ giả; missing-data được xử lý riêng |
| Metric bị stale hoặc mất scrape | Có cảnh báo telemetry nếu cần |
| Consumer phục hồi | Alert resolved sau điều kiện phục hồi |
| Alert critical | Gửi đúng receiver và escalation |
| Owner không hợp lệ | Route tới fallback |
| Nhiều instance cùng gặp lỗi | Grouping giảm notification trùng nhưng vẫn giữ phạm vi cần thiết |
| Dependency lỗi ở một vùng | Alert không bị gộp nhầm với vùng khỏe |

Dùng promtool check rules để kiểm tra cú pháp rule và promtool test rules để xác minh trạng thái firing/resolved với chuỗi dữ liệu mẫu. Với Alertmanager, kiểm tra cấu hình bằng amtool check-config và chạy routing test trong staging. Test rule không chứng minh notification tới được người trực; cần kiểm tra cả đường gửi.

Ví dụ cấu trúc rule test:

~~~yaml
rule_files:
  - alerts.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'queue_oldest_message_age_seconds{service="checkout",queue="payments"}'
        values: '0 30 60 130 140 150 160 170 180 190 200 210'
    alert_rule_test:
      - eval_time: 13m
        alertname: CheckoutQueueOldestMessageAgeHigh
        exp_alerts:
          - exp_labels:
              service: checkout
              queue: payments
              severity: warning
              owner_team: messaging-platform
              alert_family: dependency
~~~

Đây là ví dụ khung để minh họa cách kiểm tra. Dữ liệu test, eval_time, label set và số lần vượt ngưỡng phải được căn chỉnh với rule thực tế; xác minh file bằng phiên bản promtool đang triển khai trước khi đưa vào CI.

### Test ngược để tránh regression

Không chỉ chứng minh rule mới firing khi sự cố cũ tái hiện. Cũng cần chứng minh:

- Một thay đổi metric name hoặc label không làm rule im lặng.
- Một route mới không chặn alert của service khác.
- Inhibition không che alert có hành động độc lập.
- Thay đổi threshold không làm detection latency vượt ngân sách.
- Rule cũ được thay thế hoặc loại bỏ có chủ đích, không để hai rule trùng cùng page.

## 10. Triển khai và rollback an toàn

Quy trình thay đổi nên có review, kiểm thử và quan sát sau triển khai:

1. Gắn action item với incident/postmortem và failure mode cụ thể.
2. Kiểm tra metric có sẵn, đơn vị, nhãn, cardinality và freshness.
3. Viết rule cùng annotation, owner và runbook.
4. Thêm test firing, resolved, normal, missing-data và route.
5. Chạy lint/check và unit test trong CI.
6. Triển khai ở staging hoặc một phạm vi canary trước.
7. Theo dõi số alert, false positive, detection latency và delivery success.
8. Mở rộng phạm vi khi kết quả phù hợp.
9. Rollback rule hoặc route nếu tạo page storm, route sai hoặc làm mất tín hiệu.
10. Cập nhật postmortem action và catalog khi hoàn tất.

Nên dùng version control cho rule files và review thay đổi như code. Mỗi pull request nên ghi liên kết incident, lý do thay đổi, metric/threshold mới, test evidence và cách rollback.

Không xóa rule cũ trước khi xác nhận rule mới bao phủ cùng failure mode hoặc có biện pháp thay thế. Khi thay thế, ghi rõ thời điểm chuyển đổi và kiểm tra xem hai rule có cùng firing gây duplicate trong giai đoạn rollout không.

## 11. Đo kết quả sau khi cập nhật quy tắc

Một thay đổi chỉ được coi là có hiệu quả khi có bằng chứng. Đo trước và sau trên cửa sổ đủ đại diện, đồng thời kiểm tra cả khả năng phát hiện lẫn nhiễu.

| Chỉ số | Cách đo | Điều cần cải thiện |
|---|---|---|
| Detection latency | Thời gian từ tín hiệu/tác động tới alert firing | Phát hiện trong khoảng có thể giảm tác động |
| Notification latency | Từ firing tới receiver accepted | Đúng thời hạn theo severity |
| Actionable rate | Episode cần hành động / episode đã review | Alert dẫn tới hành động có ích |
| False positive rate | Episode false positive / episode đã review | Giảm cảnh báo sai |
| Duplicate notification ratio | Notification trùng / tổng notification | Giảm lặp không có thông tin mới |
| Owner coverage | Rule production có owner hợp lệ / tổng rule | Không có alert mồ côi |
| Runbook success | Lần xử lý dùng đúng runbook / lần cần runbook | Hướng dẫn có thể dùng thực tế |
| Missed detection | Failure test hoặc incident không có alert phù hợp | Giảm khoảng trống phát hiện |

Không tối ưu một chỉ số riêng lẻ. False positive rate giảm nhưng missed detection tăng là kết quả xấu. Số notification giảm nhưng notification latency tăng hoặc alert bị drop cũng không phải cải thiện.

Ghi nhận baseline trước thay đổi. Nếu chưa có dữ liệu, triển khai đo lường trước rồi mới đặt mục tiêu. Phân tách theo severity, service, region và alert family để tránh một nhóm warning lớn che chất lượng của critical page.

Có thể dùng metric review tùy chỉnh để theo dõi số episode theo disposition:

~~~promql
sum(increase(alert_review_events_total{disposition="false_positive"}[30d]))
/
sum(increase(alert_review_events_total[30d]))
~~~

Metric alert_review_events_total trong ví dụ là metric do tổ chức tự instrument, không phải metric mặc định của Prometheus. Mẫu số chỉ bao gồm episode đã được review; cần công bố tỷ lệ review coverage và cách lấy mẫu.

## 12. Quản lý vòng đời và tránh rule lỗi thời

Sau sự cố, rule mới có thể hữu ích trong một giai đoạn nhưng mất ý nghĩa khi kiến trúc, SLO hoặc workload thay đổi. Mỗi rule nên có owner và được review định kỳ.

Rà soát khi:

- Service đổi SLO, endpoint, dependency hoặc traffic profile.
- Metric được đổi tên hoặc instrumentation thay đổi.
- Đội sở hữu hoặc escalation policy thay đổi.
- Alert liên tục không actionable hoặc không có lần firing trong thời gian dài.
- Postmortem mới cho thấy rule không còn phát hiện đúng failure mode.
- Một rule mới thay thế rule cũ.

Không xóa alert chỉ vì nó ít firing. Kiểm tra failure mode mà rule bảo vệ, mức rủi ro và test coverage. Nếu rule không còn phù hợp, ghi rõ quyết định retire, người phê duyệt, rule thay thế và thời điểm hiệu lực.

Nên duy trì registry cho alert rules gồm tên, mục tiêu phát hiện, owner, severity, SLI/SLO liên quan, runbook, incident đã dẫn tới thay đổi, test file và ngày review gần nhất.

## 13. Những lỗi thường gặp khi chuyển postmortem thành alert

- **Tạo rule từ mọi nguyên nhân gốc:** làm tăng số alert nhưng không tăng khả năng hành động. Chọn failure mode và tín hiệu có thể quan sát.
- **Chỉ theo dõi metric hạ tầng:** bỏ lỡ tác động người dùng. Bổ sung SLI/SLO và tín hiệu nghiệp vụ.
- **Chọn threshold tùy ý:** rule quá nhạy hoặc phát hiện muộn. Dựa trên baseline, timeline và ngân sách phát hiện.
- **Bỏ qua missing data:** hệ thống im lặng bị hiểu là khỏe. Tạo kiểm tra freshness và telemetry riêng.
- **Không thêm owner:** alert mới không có người xử lý. Kiểm tra catalog, route và fallback.
- **Không cập nhật runbook:** on-call nhận thêm page nhưng vẫn phải tự điều tra từ đầu. Cập nhật hướng dẫn cùng rule.
- **Chỉ test firing:** không phát hiện false positive, resolved sai hoặc route lỗi. Thêm test normal, missing, recovery và routing.
- **Không đo sau rollout:** không biết thay đổi có giảm nhiễu hoặc cải thiện detection. So sánh baseline và kết quả sau triển khai.
- **Giữ rule cũ và mới không kiểm soát:** tạo duplicate page hoặc mâu thuẫn severity. Có kế hoạch thay thế và thời gian chuyển tiếp.
- **Đóng action khi PR merge:** thay đổi đã triển khai chưa chắc hiệu quả. Chỉ đóng khi có test, vận hành và chỉ số sau thay đổi.

## 14. Checklist hoàn tất một action item từ postmortem

- [ ] Finding có bằng chứng và timeline rõ ràng.
- [ ] Failure mode và tác động tới người dùng được mô tả.
- [ ] Đã xác định khoảng trống thuộc telemetry, rule, route, runbook hay response process.
- [ ] Metric có đơn vị, nhãn, freshness và cardinality phù hợp.
- [ ] Threshold/window/for được suy ra từ SLO, baseline hoặc thời gian phục hồi.
- [ ] Severity gắn với hành động và thời gian phản hồi.
- [ ] Rule có owner, summary, description, dashboard và runbook.
- [ ] Có test cho failure mode cũ, trạng thái bình thường, missing data và recovery.
- [ ] Route, grouping, inhibition và fallback đã được kiểm tra.
- [ ] Thay đổi có review, version control, rollout và rollback.
- [ ] Có baseline và chỉ số đo sau triển khai.
- [ ] Action chỉ đóng khi bằng chứng nghiệm thu đã được lưu.

Phân tích sau sự cố chỉ trở thành cải tiến khi một khoảng trống cụ thể được chuyển thành tín hiệu, quy tắc, người chịu trách nhiệm và bài kiểm thử có thể lặp lại. Khi mỗi thay đổi alert đều liên kết với bằng chứng, có tiêu chí nghiệm thu và được đo sau triển khai, hệ thống cảnh báo sẽ học từ sự cố mà không tích lũy thêm những rule thiếu mục đích.

