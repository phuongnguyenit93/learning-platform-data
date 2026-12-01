# Chạy quan sát trước khi bật gọi trực cho quy tắc mới

Một quy tắc cảnh báo mới có thể đúng về cú pháp nhưng vẫn không phù hợp để gọi người trực. Ngưỡng quá nhạy tạo nhiều page giả; ngưỡng quá lỏng bỏ sót sự cố; label sai làm thông báo tới nhầm đội; điều kiện thiếu dữ liệu có thể khiến alert không bao giờ firing. Nếu bật gọi trực ngay khi triển khai, đội vận hành sẽ phải hiệu chỉnh rule trong lúc đang chịu áp lực từ thông báo thật.

Chạy quan sát (*observe mode* hoặc *shadow run*) là giai đoạn để rule được đánh giá trên dữ liệu thực nhưng chưa kích hoạt page tới người trực. Trong giai đoạn này, đội ngũ đo tần suất firing, thời lượng, mức độ lặp, độ chính xác, khả năng phát hiện sự cố và chất lượng routing. Khi có đủ bằng chứng, rule mới được chuyển dần sang ticket hoặc page theo mức độ ảnh hưởng.

Bài học này thuộc phạm vi **DEVOPS_ALERTING_STRATEGY**: thiết kế cảnh báo dựa trên sức khỏe dịch vụ, SLO và tác động tới người dùng; giảm nhiễu bằng grouping và inhibition; định tuyến tới đúng đội trực; xây runbook và kiểm thử toàn bộ đường truyền. Mục tiêu là biến việc bật page thành một quyết định có tiêu chí và có thể kiểm chứng.

Sau bài học, người học có thể:

- Phân biệt rule đang được đánh giá với rule đã được phép gọi trực.
- Thiết kế giai đoạn observe để thu thập bằng chứng mà không tạo page ngoài ý muốn.
- Đo false positive, false negative, flapping, notification volume và lead time.
- Kiểm tra labels, annotations, grouping, inhibition và routing trong điều kiện thực tế.
- Xác định tiêu chí promotion từ observe sang ticket/page.
- Triển khai canary, theo dõi sau promotion và rollback an toàn nếu rule gây nhiễu.

## 1. Observe mode giải quyết vấn đề gì?

Một alert rule thường trải qua các bước:

1. Prometheus scrape metric hoặc nhận metric từ nguồn quan sát.
2. Prometheus đánh giá biểu thức PromQL theo chu kỳ.
3. Alert instance chuyển qua trạng thái pending và firing theo điều kiện `for`.
4. Prometheus gửi alert firing/resolved tới Alertmanager.
5. Alertmanager grouping, deduplication, inhibition, routing và gửi notification.
6. Người trực tiếp nhận, xác minh và thực hiện runbook.

Lỗi có thể xuất hiện ở bất kỳ bước nào. Observe mode cho phép đánh giá phần lớn đường đi này trước khi notification được phép đánh thức đội trực.

Ví dụ, một rule `HighErrorRatio` có thể firing mỗi khi tỷ lệ lỗi vượt 5%. Kiểm tra cú pháp thành công không cho biết tỷ lệ này có thường xuyên vượt 5% trong giờ cao điểm hay không, traffic thấp có tạo ratio bất ổn hay không, hoặc lỗi chỉ xuất hiện trong một tenant thử nghiệm. Observe run cho thấy tần suất và ngữ cảnh của điều kiện trước khi đội ngũ quyết định có nên page.

### Những câu hỏi cần trả lời

- Rule có phát hiện đúng tình huống mà nó được thiết kế để phát hiện không?
- Khi nào rule firing, kéo dài bao lâu và có lặp lại theo chu kỳ không?
- Mỗi lần firing có tương ứng với một incident hoặc một hành động hữu ích không?
- Có sự cố đã biết nào xảy ra mà rule không phát hiện không?
- Label có đủ để xác định service, environment, region và owner không?
- Alertmanager có group đúng, không ức chế nhầm và gửi tới đúng receiver không?
- Runbook có đủ thông tin để người trực xác minh và hành động không?

Observe mode không chứng minh rule hoàn hảo. Nó tạo bằng chứng để giảm rủi ro trước khi bật page và chỉ ra những giới hạn còn cần kiểm thử.

## 2. Phân biệt observe, ticket và page

Đừng dùng một trạng thái chung cho mọi giai đoạn. Mỗi chế độ có mục đích và kênh phản ứng khác nhau.

| Chế độ | Mục đích | Kênh phù hợp | Kỳ vọng với người nhận |
|---|---|---|---|
| Observe | Đo hành vi rule, xác minh chất lượng tín hiệu và routing | Dashboard, event collector, webhook kiểm thử hoặc kênh quan sát không gọi trực | Theo dõi, phân tích, ghi nhận kết quả |
| Ticket | Đưa vấn đề cần xử lý vào backlog có owner và thời hạn | Ticketing hoặc thông báo nhóm | Tiếp nhận trong giờ làm việc hoặc theo SLA ticket |
| Page | Đánh thức đội trực vì cần phản ứng ngay | On-call paging/escalation | Ack, triage và thực hiện phản ứng theo runbook |

Một rule có thể đi qua observe, ticket rồi page, nhưng không bắt buộc mọi rule đều phải có đủ ba giai đoạn. Cảnh báo informational có thể chỉ cần dashboard; cảnh báo về nguy cơ mất dữ liệu hoặc sự cố nghiêm trọng đã được kiểm chứng có thể cần page ngay theo chính sách khẩn cấp.

### Observe không có nghĩa là tắt rule

Trong giai đoạn observe, Prometheus vẫn đánh giá rule và tạo alert instance. Đội ngũ cần quan sát được trạng thái pending/firing/resolved, labels, thời gian và fingerprint. Chỉ đường notification tới một receiver không gọi trực.

Không nên xóa rule, đặt biểu thức luôn false hoặc tắt metric để tránh page. Những cách đó không tạo được dữ liệu về hành vi thực tế của rule. Cũng không nên dùng silence dài hạn như cơ chế shadow mặc định: silence có thể che các alert khác nếu matcher quá rộng, khó thể hiện rõ giai đoạn thử nghiệm và dễ bị quên hết hạn.

## 3. Thiết kế đường đi observe trong Prometheus và Alertmanager

### Gắn nhãn cho giai đoạn quan sát

Một cách rõ ràng là gắn label ổn định như `alert_phase: observe` hoặc `notification_stage: observe` cho rule mới. Label này dùng để phân biệt rule đang thử nghiệm khi routing qua Alertmanager.

Ví dụ rule:

~~~yaml
groups:
  - name: checkout-observe
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (service, region) (
              rate(http_requests_total{service="checkout",status=~"5.."}[5m])
            )
            /
            sum by (service, region) (
              rate(http_requests_total{service="checkout"}[5m])
            )
          ) > 0.05
          and on (service, region)
          (
            sum by (service, region) (
              rate(http_requests_total{service="checkout"}[5m])
            ) > 1
          )
        for: 5m
        labels:
          alert_phase: observe
          severity: observe
          team: payments
          service: checkout
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt ngưỡng quan sát"
          description: "Kiểm tra error ratio theo region, traffic và SLO trước khi bật page."
          runbook_url: "https://runbooks.example/checkout-errors"
~~~

Ngưỡng lỗi 5%, traffic floor 1 request/giây, cửa sổ 5 phút và `for: 5m` chỉ là ví dụ. Phải thay bằng mục tiêu SLO, baseline và đặc điểm lưu lượng của service. Traffic floor giúp tránh đánh giá tỷ lệ từ mẫu quá nhỏ, nhưng không phù hợp với mọi luồng ít lưu lượng hoặc SLO theo event. Ví dụ này giả định metric có label `service`, `region` và `status`; cần xác nhận tên metric và label thực tế trước khi dùng.

### Route observe tới receiver không gọi trực

Alertmanager có thể route alert mang label observe tới receiver riêng. Receiver này nên lưu event hoặc gửi vào một kênh quan sát không có paging/escalation.

~~~yaml
route:
  receiver: default-notifications
  group_by: [alertname, service, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - alert_phase="observe"
      receiver: observe-event-collector
      continue: false

receivers:
  - name: observe-event-collector
    webhook_configs:
      - url: "https://events.example/alert-observe"
        send_resolved: true

  - name: default-notifications
    # Khai báo receiver thật theo cấu hình của tổ chức.
~~~

Đây là cấu hình minh họa, không dùng nguyên xi trong production. URL phải là endpoint event collector đã được phê duyệt; receiver mặc định cần được khai báo đầy đủ theo phiên bản Alertmanager đang chạy. Kiểm tra route order, matcher và hành vi khi label `alert_phase` bị thiếu. Alert observe không được rơi xuống route page do cấu hình fallback sai.

Receiver observe nên:

- Lưu được fingerprint, labels, annotations, trạng thái, thời điểm bắt đầu/kết thúc và số lần notification.
- Không kích hoạt cuộc gọi, SMS hoặc escalation ngoài ý muốn.
- Giới hạn quyền truy cập và thời gian lưu theo chính sách dữ liệu.
- Có dashboard hoặc truy vấn để so sánh alert với incident thực tế.
- Báo lỗi nếu collector không nhận được event, tránh hiểu nhầm không có alert là rule không firing.

### Tránh tạo một label mới cho từng lần thử

Label như `alert_phase` hoặc `rule_channel` có giá trị hữu hạn và ổn định. Không đưa timestamp, request ID, user ID hoặc nội dung query vào label. Mỗi tổ hợp label có thể tạo alert instance mới, làm tăng cardinality và phá deduplication.

### Giữ rule production hiện tại an toàn

Khi rule mới thay thế rule cũ, cần xác định rõ rule nào đang gửi page. Không để cả rule cũ và rule mới cùng route tới pager trong thời gian shadow nếu mục tiêu là quan sát rule mới. Có thể giữ rule cũ tiếp tục bảo vệ dịch vụ trong khi rule mới đi tới observe receiver.

Nếu rule mới là bổ sung cho một rủi ro chưa từng được phát hiện, đánh giá riêng mức độ khẩn cấp và chính sách tạm thời. Không trì hoãn một biện pháp bảo vệ cần thiết chỉ vì quy trình observe thông thường; quyết định ngoại lệ cần có owner, thời hạn và phương án kiểm soát.

## 4. Chuẩn bị trước khi bắt đầu observe

### Xác định mục tiêu và phạm vi

Trước khi triển khai, ghi rõ:

- Tên rule và service/workload liên quan.
- Sự cố hoặc điều kiện mà rule cần phát hiện.
- SLI/SLO hoặc SLA bị ảnh hưởng.
- Severity dự kiến sau promotion.
- Team owner và người review.
- Môi trường, region và tenant áp dụng.
- Thời lượng observe dự kiến và điều kiện kết thúc.
- Nguồn dữ liệu dùng để xác nhận đúng/sai.

Không nên bắt đầu shadow run với mục tiêu mơ hồ như "xem rule có ổn không". Hãy nêu một giả thuyết có thể kiểm tra, ví dụ: "Rule phát hiện checkout error ratio vượt ngưỡng SLO trong ít nhất 5 phút, đồng thời tránh page khi traffic quá thấp".

### Kiểm tra rule trước khi quan sát

Chạy các kiểm tra tĩnh và unit test trong môi trường phát triển:

~~~bash
promtool check rules /etc/prometheus/rules/checkout.yml
promtool test rules /etc/prometheus/tests/checkout-test.yml
~~~

Kiểm tra:

- PromQL đúng cú pháp và trả về đúng label set.
- Counter được xử lý bằng `rate()` hoặc `increase()` phù hợp.
- Mẫu số bằng 0 và no data được xử lý có chủ đích.
- `for`, interval và cửa sổ rate phù hợp.
- Labels/annotations đủ cho routing và triage.
- Test có tình huống firing, non-firing, counter reset và traffic thấp.
- Biểu thức không tạo cardinality hoặc chi phí query quá lớn.

Unit test không thay thế observe trên dữ liệu thực. Nó xác minh các tình huống đã mô hình hóa; shadow run giúp phát hiện traffic pattern và điều kiện vận hành chưa được dự đoán.

### Kiểm tra runbook và ownership

Trước khi cho rule đi vào observe, runbook tối thiểu cần có:

- Cách xác nhận tín hiệu bằng dashboard, metric hoặc synthetic check.
- Phạm vi người dùng/workload có thể bị ảnh hưởng.
- Dependency và các giả thuyết phổ biến.
- Hành động giảm tác động an toàn, điều kiện dừng và cách quay lui.
- Đội sở hữu, đường escalation và liên hệ hỗ trợ.
- Tiêu chí xác nhận phục hồi.

Runbook chưa hoàn chỉnh là một blocker cho promotion lên page, ngay cả khi rule firing rất chính xác.

## 5. Chọn thời lượng observe phù hợp

Không có một số ngày cố định phù hợp với mọi rule. Thời lượng phải đủ để quan sát những biến thiên có ý nghĩa của workload.

Hãy xét:

- Chu kỳ tải ngày/đêm và ngày làm việc/cuối tuần.
- Batch, billing, backup, reconciliation hoặc job chạy theo lịch.
- Giờ cao điểm và các đợt traffic tăng đột biến.
- Các region hoặc tenant có pattern khác nhau.
- Chu kỳ triển khai và thay đổi cấu hình.
- Tần suất sự cố lịch sử; rule cho sự kiện hiếm có thể cần kiểm thử tổng hợp hoặc dữ liệu lịch sử để xác minh khả năng phát hiện.

Một rule cho API tương tác có thể quan sát qua nhiều chu kỳ cao điểm trong vài ngày. Rule cho batch chạy hàng tuần cần ít nhất một lần chạy đại diện hoặc replay dữ liệu phù hợp. Với sự kiện rất hiếm, chỉ chờ đủ thời gian không chứng minh được recall; cần tạo test có kiểm soát hoặc replay incident đã biết.

### Ghi rõ giới hạn bằng chứng

Nếu observe run chưa gặp sự cố tương ứng, không thể kết luận rule không có false negative. Ghi rõ:

- Số giờ/ngày đã quan sát.
- Bao nhiêu chu kỳ tải hoặc job đã đi qua.
- Có bao nhiêu lần alert firing.
- Có bao nhiêu incident hoặc tình huống kiểm thử đối chiếu.
- Những failure mode nào chưa được kích hoạt hoặc chưa có dữ liệu.

Thời lượng dài hơn không tự động làm bằng chứng mạnh hơn nếu workload không đại diện hoặc telemetry không đầy đủ.

## 6. Thu thập và đánh giá chất lượng tín hiệu

### Các chỉ số nên theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Alert instance count | Số alert instance tạo ra trong giai đoạn observe |
| Firing episodes | Số lần điều kiện chuyển sang firing, phân biệt với số notification |
| Firing duration | Thời gian mỗi episode duy trì |
| Repeat/notification count | Số notification gửi tới receiver observe sau grouping/repeat interval |
| Flapping rate | Tần suất alert chuyển firing/resolved liên tục trong thời gian ngắn |
| False positive rate | Tỷ lệ episode không có điều kiện hoặc tác động tương ứng sau khi review |
| False negative/missed incident | Sự cố đã biết mà rule không phát hiện hoặc phát hiện quá muộn |
| Detection lead time | Khoảng thời gian từ lúc tác động bắt đầu tới lúc rule firing |
| Routing correctness | Tỷ lệ alert có service/team/region và receiver đúng |
| Actionability | Tỷ lệ alert có dashboard, runbook và bước kiểm tra phù hợp |

Đừng nhầm alert instance, firing episode và notification. Một alert có thể firing liên tục trong một giờ nhưng Alertmanager chỉ gửi một notification và một vài repeat notification. Ngược lại, một incident có thể tạo nhiều alert instance theo region hoặc service. Phải chọn đơn vị đếm phù hợp với câu hỏi.

### Đánh giá false positive

Một alert firing không nhất thiết là false positive chỉ vì người dùng chưa báo lỗi. Có thể đó là tín hiệu sớm, một rủi ro chưa chuyển thành tác động hoặc một điều kiện đã được hệ thống tự phục hồi. Khi review, phân loại:

- **True positive:** rule phát hiện đúng điều kiện cần xử lý.
- **Useful early warning:** chưa có tác động trực tiếp nhưng cho đội ngũ đủ thời gian phòng ngừa.
- **Expected behavior:** điều kiện hợp lệ theo lịch hoặc workload, không cần phản ứng.
- **False positive:** điều kiện firing không đại diện cho rủi ro mà rule tuyên bố phát hiện.
- **Insufficient evidence:** thiếu dữ liệu để xác định.

Không xóa một alert chỉ vì nó chưa dẫn tới incident. Hãy xác định mục tiêu rule là phát hiện tác động hiện hữu, cảnh báo sớm hay bảo vệ một ngưỡng tài nguyên.

### Đánh giá false negative

False negative khó đo hơn vì rule không tạo alert. Cần đối chiếu với:

- Incident đã được xác nhận bởi người dùng hoặc đội trực.
- SLI/SLO vi phạm nhưng rule không firing.
- Synthetic test hoặc test fault injection có kiểm soát.
- Timeline của sự cố trước đây được replay hoặc mô phỏng.
- Alert khác phát hiện cùng failure mode sớm hơn.

Nếu rule không firing trong giai đoạn không có sự cố, điều đó không chứng minh rule hoạt động đúng. Cần ít nhất một tập tình huống dương tính đại diện để kiểm tra khả năng phát hiện.

### Theo dõi flapping

Flapping xảy ra khi điều kiện liên tục vượt rồi lại xuống ngưỡng, khiến alert chuyển trạng thái nhiều lần. Nguyên nhân có thể là:

- Ngưỡng đặt quá gần baseline.
- Cửa sổ rate quá ngắn.
- Thiếu `for` hoặc thời gian duy trì không phù hợp.
- Metric có traffic thấp hoặc sample thưa.
- Không có hysteresis hoặc điều kiện phục hồi rõ.
- Workload dao động tự nhiên theo chu kỳ.

Có thể điều chỉnh cửa sổ, `for`, ngưỡng hoặc cách aggregation. Nếu dùng ngưỡng phục hồi riêng, hãy bảo đảm biểu thức và hành vi resolve được kiểm thử. `keep_firing_for` có thể giảm thông báo chập chờn ở một số phiên bản Prometheus, nhưng cần xác nhận hỗ trợ và hiểu tác động tới thời điểm resolve.

## 7. So sánh observe với incident thực tế

Để quyết định promotion, cần đối chiếu alert với sự kiện đã xảy ra.

### Dựng timeline

Với mỗi incident trong thời gian observe, ghi:

1. Thời điểm tác động bắt đầu theo SLI, synthetic check hoặc báo cáo đáng tin cậy.
2. Thời điểm metric đầu vào thay đổi.
3. Thời điểm alert pending và firing.
4. Thời điểm event tới receiver observe.
5. Thời điểm người vận hành phát hiện qua nguồn khác.
6. Thời điểm mitigation và phục hồi.

Timeline cho biết rule phát hiện sớm hay muộn, có firing trước khi tác động xuất hiện hay không và notification pipeline có độ trễ bất thường không.

### Ví dụ đánh giá

Một rule checkout error ratio có mục tiêu page khi tỷ lệ lỗi vượt ngưỡng trong 5 phút:

| Sự kiện | Thời điểm |
|---|---|
| Tỷ lệ giao dịch thành công bắt đầu giảm | 10:02 |
| Prometheus metric vượt ngưỡng | 10:03 |
| Alert bắt đầu pending | 10:03 |
| Alert chuyển firing sau `for` | 10:08 |
| Receiver observe nhận event | 10:08:04 |
| Đội vận hành phát hiện qua dashboard khác | 10:06 |

Rule đã phát hiện đúng nhưng chậm hơn dashboard 2 phút. Cần xem mục tiêu phản ứng có cho phép độ trễ đó không, `for` có quá dài không và có thể dùng SLO multi-window để phát hiện nhanh hơn mà vẫn tránh nhiễu không. Không nên giảm `for` chỉ để đạt thời gian tốt hơn nếu việc đó làm tăng page giả đáng kể.

## 8. Kiểm tra labels, annotations và Alertmanager routing

Một rule có thể phát hiện đúng nhưng không có giá trị vận hành nếu thiếu owner hoặc route sai.

### Kiểm tra labels

- `service`: service hoặc workload thực sự bị ảnh hưởng.
- `team`: đội chịu trách nhiệm.
- `environment`: production, staging hoặc môi trường tương ứng.
- `region`/`cluster`: failure domain để khoanh vùng.
- `severity` hoặc `priority`: mức phản ứng dự kiến sau promotion.
- `alert_phase`: observe, canary hoặc active theo quy ước.

Labels phải có giá trị ổn định, thống nhất với routing. Tránh label động như request ID, user ID, pod UID hoặc timestamp nếu chúng không thực sự cần cho alert identity.

### Kiểm tra annotations

Thông báo nên có summary, description, dashboard và runbook. Nội dung cần trả lời:

- Điều gì đang xảy ra?
- Service và phạm vi nào bị ảnh hưởng?
- Metric hiện tại so với ngưỡng ra sao?
- Người nhận nên kiểm tra dashboard hoặc runbook nào?
- Có điều kiện nào cần xác minh trước khi mitigation?

Trong observe run, annotation vẫn phải đầy đủ như khi page. Nếu chỉ điền annotation sau khi promotion, đội ngũ chưa kiểm tra được chất lượng thông tin trong giai đoạn thử nghiệm.

### Kiểm tra grouping và inhibition

Hãy kiểm tra:

- Alert cùng một incident có được group theo service/region/dependency phù hợp không?
- Alert của hai incident độc lập có bị gom nhầm không?
- Inhibition có ức chế alert observe hoặc alert user impact không mong muốn không?
- Khi source alert resolve, target alert có được gửi lại theo đúng policy không?
- Label equality có đủ và đúng ở mọi failure domain không?

Không dùng observe route để che lỗi cấu hình routing. Nếu mục tiêu là kiểm thử route page, dùng môi trường staging hoặc canary có kiểm soát và receiver thử nghiệm. Không gửi page thật trong giai đoạn observe chỉ để chứng minh route đang hoạt động.

## 9. Tiêu chí promotion từ observe sang gọi trực

Promotion phải dựa trên bằng chứng, không chỉ dựa trên việc rule đã chạy đủ số ngày.

Một checklist promotion có thể gồm:

| Tiêu chí | Bằng chứng cần có |
|---|---|
| Đúng mục tiêu | Rule phát hiện đúng failure mode hoặc rủi ro đã định nghĩa |
| Độ chính xác | False positive được review và nằm trong mức chấp nhận |
| Độ bao phủ | Có test dương tính đại diện; các incident quan trọng đã biết được phát hiện |
| Thời gian phát hiện | Lead time đáp ứng mục tiêu phản ứng của service |
| Ổn định | Không flapping bất thường; hành vi pending/resolved dễ giải thích |
| Ngữ cảnh | Labels, annotations, dashboard và runbook đầy đủ |
| Routing | Team owner, receiver, grouping và inhibition đã được kiểm thử |
| Hành động | Có người chịu trách nhiệm và runbook có thể thực hiện |
| Tác động vận hành | Notification volume và page load phù hợp với năng lực đội trực |
| Rollback | Có cách quay lại route/threshold trước nếu page noise tăng |

Không dùng một tỷ lệ false positive chung cho tất cả rule. Một cảnh báo tài nguyên có thể chấp nhận một số warning thừa; page cho sự cố nghiêm trọng cần độ tin cậy cao hơn và phải gắn với tác động hoặc rủi ro rõ ràng.

### Quyết định không promotion

Nếu rule chưa đạt, giữ ở observe, sửa biểu thức hoặc bổ sung telemetry và lặp lại đánh giá. Ghi rõ lý do chưa promotion, owner và ngày review tiếp theo. Không để rule ở observe vô thời hạn mà không ai chịu trách nhiệm; alert chưa được promotion vẫn tiêu tốn tài nguyên và có thể tạo dữ liệu nhiễu.

## 10. Promotion theo canary

Khi rule đã đạt tiêu chí observe, không nhất thiết bật page đồng loạt cho mọi region hoặc service cùng lúc.

Một lộ trình canary:

1. Chọn một service, region hoặc nhóm workload đại diện có owner sẵn sàng.
2. Chuyển alert sang receiver page cho phạm vi nhỏ đã xác định.
3. Giữ các phạm vi còn lại ở observe.
4. Theo dõi page volume, acknowledgement, actionability, false positive và SLO.
5. Mở rộng dần khi canary ổn định.
6. Nếu xuất hiện page giả hoặc route sai, quay về observe và sửa rule.

Canary phải được thiết kế sao cho có thể tắt hoặc rollback nhanh. Không chọn một vùng quá ít lưu lượng nếu mục tiêu là kiểm tra hành vi ở peak traffic; cũng không chọn toàn bộ vùng trọng yếu nếu chưa có bằng chứng.

### Ví dụ label cho canary

~~~yaml
labels:
  alert_phase: canary
  severity: page
  team: payments
  service: checkout
  region: region-a
~~~

Alertmanager route `alert_phase="canary"` tới receiver on-call thử nghiệm đã được xác nhận, trong khi `alert_phase="observe"` vẫn đi tới event collector. Chỉ dùng receiver thử nghiệm nếu nó không gây page ngoài phạm vi người đã đồng ý tham gia canary.

## 11. Ví dụ thực tế: rule cảnh báo latency mới

Một đội muốn thêm rule phát hiện p99 latency của API checkout vượt SLO. Trước đây dashboard chỉ hiển thị latency, chưa có page tự động.

**Chuẩn bị:** đội xác định SLO, nguồn histogram, cửa sổ tính quantile, traffic floor, owner và runbook. PromQL được kiểm thử bằng promtool; rule gắn `alert_phase: observe` và route tới event collector.

**Quan sát:** sau một tuần gồm giờ cao điểm và cuối tuần, rule tạo một số firing episode. Review cho thấy phần lớn episode xảy ra trong batch test nội bộ, không ảnh hưởng user traffic. Một lần latency tăng thật trong region-a cũng được rule phát hiện, nhưng alert firing trễ hơn synthetic check do `for` quá dài.

**Hiệu chỉnh:** đội loại workload test khỏi SLI theo nhãn đã được xác minh, điều chỉnh `for` dựa trên SLO và giữ điều kiện traffic phù hợp. Unit test bổ sung tình huống peak traffic, traffic thấp và lỗi theo region.

**Promotion:** rule chạy observe thêm qua chu kỳ đại diện. Sau khi lead time và false positive đạt mục tiêu, đội bật canary page cho region-a. Các region khác tiếp tục observe. Sau khi canary ổn định, mở rộng và theo dõi page load.

Ví dụ này cho thấy observe không chỉ đếm số lần firing. Nó giúp kiểm tra tính đại diện của metric, độ trễ phát hiện, phân loại traffic và chất lượng runbook.

## 12. Ví dụ thực tế: cảnh báo database connection pool

Một rule mới phát hiện pool utilization vượt 90%. Trong observe run, alert firing thường xuyên vào đầu giờ sáng khi các worker cùng khởi động, nhưng không có acquisition wait hoặc timeout. Nếu page ngay, đội trực sẽ nhận nhiều thông báo không cần hành động.

Đội bổ sung waiter count, acquisition latency và timeout rate. Rule mới yêu cầu utilization cao kéo dài đồng thời có waiter, hoặc timeout tăng. Họ đối chiếu với database active sessions và SLO của các job quan trọng.

Kết quả observe cho thấy số firing giảm đáng kể, trong khi một đợt pool leak thực sự vẫn được phát hiện. Runbook hướng dẫn xác định connection holder, transaction age và cách giảm concurrency an toàn. Sau khi kiểm thử routing và promotion canary, rule mới được bật page.

## 13. Theo dõi sau khi bật page

Promotion không kết thúc trách nhiệm của người sở hữu rule. Trong giai đoạn đầu sau khi bật page, theo dõi sát:

- Số page trên mỗi service/đội và theo từng ca trực.
- Tỷ lệ page được ack trong mục tiêu.
- Thời gian từ firing tới ack và mitigation.
- Tỷ lệ page không có hành động hữu ích.
- Số incident bị bỏ sót hoặc được phát hiện qua kênh khác.
- Flapping, repeat notification và grouping behavior.
- SLO burn rate và tác động người dùng thực tế.

Đặt khoảng review sau promotion, ví dụ sau một chu kỳ vận hành đại diện hoặc sau một số incident đầu tiên. Nếu page noise vượt ngưỡng, quay lại observe hoặc điều chỉnh severity theo quy trình thay đổi. Đừng để đội trực phải chịu một rule kém chất lượng chỉ vì nó đã được đánh dấu active.

### Quản lý phiên bản và rollback

Mọi thay đổi rule nên được lưu trong version control, có review và lịch sử promotion. Ghi rõ:

- Phiên bản rule và thời điểm promotion.
- Người phê duyệt và đội owner.
- Phạm vi canary và phạm vi còn observe.
- Ngưỡng, `for`, labels và route đã thay đổi.
- Chỉ số theo dõi và điều kiện rollback.

Rollback có thể là đưa label phase về observe, route sang receiver không paging hoặc khôi phục phiên bản rule trước. Chọn cách phù hợp với cơ chế triển khai; xác nhận thay đổi đã được Prometheus nạp và Alertmanager áp dụng. Nếu cần giữ bảo vệ tạm thời, không vô tình tắt rule cũ trước khi rule mới ổn định.

## 14. Kiểm thử end-to-end cho observe và promotion

Kiểm thử phải bao phủ cả trạng thái rule lẫn notification pipeline.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Rule observe chuyển pending rồi firing | Alert có mặt trong Prometheus với label `alert_phase=observe` |
| Alert observe được gửi tới Alertmanager | Event tới receiver quan sát, không tới pager |
| Alert observe resolve | Receiver nhận trạng thái resolved nếu cấu hình yêu cầu và collector ghi nhận thời điểm kết thúc |
| Label phase bị thiếu | Alert đi vào fallback đã xác định; không vô tình gọi trực ngoài ý muốn |
| Alert canary firing | Chỉ receiver canary nhận page theo phạm vi đã phê duyệt |
| Alert active firing sau promotion | Route tới đội trực đúng và có escalation |
| Alert cùng incident firing từ nhiều instance | Grouping/dedup giảm notification lặp |
| Alert nguyên nhân firing | Inhibition không che cảnh báo user impact hoặc data integrity cần thiết |
| Collector observe ngừng nhận event | Có cảnh báo cho chính đường thu thập observe |
| Rule bị rollback về observe | Page dừng theo route mới, alert vẫn tiếp tục được đánh giá và lưu trạng thái |

### Kiểm tra bằng promtool và môi trường staging

~~~bash
promtool check rules /etc/prometheus/rules/new-alerts.yml
promtool test rules /etc/prometheus/tests/new-alerts-test.yml
~~~

Sau đó triển khai staging hoặc môi trường thử nghiệm để xác nhận:

- Prometheus nạp đúng file và đánh giá rule.
- Alert labels và annotations có giá trị thực.
- Alertmanager match route observe/canary/active đúng.
- Receiver observe lưu cả firing và resolved.
- Receiver page thử nghiệm nhận đúng alert khi canary.
- Silence/inhibition không làm thay đổi ngoài dự kiến.
- Rollback đổi route về trạng thái an toàn.

Không dùng page thật để kiểm thử nếu chưa có sự đồng ý và kế hoạch canary rõ ràng. Có thể dùng receiver thử nghiệm hoặc môi trường staging có cấu hình tương đương.

## 15. Sai lầm thường gặp

- **Coi observe là tắt alert:** rule không chạy thì không có bằng chứng về tần suất, độ trễ hoặc flapping.
- **Dùng silence rộng làm shadow mode:** silence có thể che alert khác, khó audit và dễ hết hạn sai thời điểm.
- **Đếm notification thay cho firing episode:** grouping và repeat interval làm số notification khác số lần điều kiện xảy ra.
- **Chờ đủ ngày mà không đối chiếu incident:** thời gian quan sát không thay thế test dương tính và dữ liệu thực tế.
- **Chỉ đo false positive:** không kiểm tra false negative khiến rule yên lặng nhưng bỏ sót sự cố.
- **Không quan sát peak traffic hoặc batch cycle:** rule có thể hoạt động trong giờ thấp tải nhưng thất bại khi tải thực tăng.
- **Để alert observe rơi vào route page mặc định:** một label thiếu hoặc matcher sai có thể gọi trực ngoài ý muốn.
- **Không kiểm tra collector:** không có event có thể do collector lỗi, không phải rule không firing.
- **Promotion toàn bộ cùng lúc:** lỗi threshold hoặc routing ảnh hưởng mọi đội và vùng cùng lúc.
- **Không có rollback:** đội trực tiếp tục chịu page noise dù rule đã bộc lộ vấn đề.
- **Thiếu runbook hoặc owner:** alert chính xác nhưng không ai biết phải làm gì.
- **Không review sau promotion:** page load và độ chính xác có thể thay đổi khi traffic hoặc kiến trúc thay đổi.

## 16. Checklist cho người sở hữu rule

### Trước observe

- [ ] Mục tiêu rule và failure mode được mô tả rõ.
- [ ] SLI/SLO, ngưỡng, cửa sổ và `for` có lý do.
- [ ] PromQL, labels và annotations đã được review.
- [ ] Unit test bao gồm firing, non-firing, no data và traffic thấp.
- [ ] Alert được gắn phase observe và route tới receiver không paging.
- [ ] Collector, dashboard, owner và runbook đã sẵn sàng.
- [ ] Thời lượng observe và tiêu chí promotion được thống nhất.

### Trong observe

- [ ] Có dữ liệu qua các chu kỳ tải và workload đại diện.
- [ ] Firing episode được review, phân loại và đối chiếu với incident.
- [ ] False positive, false negative và flapping được ghi nhận.
- [ ] Lead time và notification volume được đo đúng đơn vị.
- [ ] Labels, annotations, grouping, inhibition và routing đã được xác minh.
- [ ] Lỗi telemetry hoặc collector có cảnh báo riêng.
- [ ] Các giới hạn bằng chứng được ghi rõ.

### Trước promotion

- [ ] Rule đạt tiêu chí độ chính xác và độ bao phủ.
- [ ] Detection lead time đáp ứng nhu cầu phản ứng.
- [ ] Team owner và người phê duyệt được xác nhận.
- [ ] Runbook đã được diễn tập.
- [ ] Canary scope, receiver và escalation đã được kiểm thử.
- [ ] Điều kiện rollback và phiên bản trước đã sẵn sàng.

### Sau promotion

- [ ] Page volume và acknowledgement được theo dõi.
- [ ] Không có page giả lặp lại hoặc route sai.
- [ ] SLI/SLO và incident thực tế phù hợp với alert.
- [ ] Đã review sau chu kỳ vận hành đại diện.
- [ ] Rule được cập nhật hoặc quay lại observe khi không đạt tiêu chí.

## 17. Tự kiểm tra

**Tình huống A:** rule firing 40 lần trong observe run nhưng Alertmanager chỉ gửi 5 notification do grouping và repeat interval. Có thể kết luận chỉ có 5 lần điều kiện xảy ra không?

Trả lời mong đợi: không. Cần phân biệt alert instance, firing episode và notification. Dùng trạng thái rule hoặc event collector để đếm episode; notification count chỉ phản ánh hành vi gửi thông báo.

**Tình huống B:** rule không firing trong bảy ngày observe. Có đủ bằng chứng để bật page không?

Trả lời mong đợi: chưa. Cần xác nhận workload đại diện, có test dương tính hoặc incident replay, telemetry đầy đủ và khả năng phát hiện đúng failure mode.

**Tình huống C:** alert observe thiếu label `alert_phase` và rơi vào route mặc định đang gửi page. Cần làm gì?

Trả lời mong đợi: sửa route/fallback và kiểm thử label thiếu trước khi triển khai lại. Không dựa vào giả định mọi alert luôn có label.

**Tình huống D:** rule đạt tiêu chí observe nhưng page volume tăng mạnh khi mở rộng từ một region ra toàn hệ thống. Điều này cho biết điều gì?

Trả lời mong đợi: cần review theo traffic và failure domain; canary nhỏ chưa đại diện toàn hệ thống. Có thể phải điều chỉnh grouping, ngưỡng, scope hoặc routing trước khi mở rộng tiếp.

## Kết luận

Chạy quan sát trước khi bật gọi trực giúp đội ngũ biết rule sẽ hành xử thế nào trên workload thật và đường notification thực tế. Hãy để Prometheus tiếp tục đánh giá rule, đưa alert tới receiver không paging, đo firing episode và đối chiếu với incident, đồng thời kiểm tra labels, routing, grouping, inhibition và runbook. Chỉ promotion khi có bằng chứng về độ chính xác, độ bao phủ, lead time và khả năng hành động; mở rộng bằng canary và giữ rollback sẵn sàng. Mục tiêu là để mỗi page tới người trực mang theo một tín hiệu đáng tin cậy và một việc cần làm rõ ràng.
