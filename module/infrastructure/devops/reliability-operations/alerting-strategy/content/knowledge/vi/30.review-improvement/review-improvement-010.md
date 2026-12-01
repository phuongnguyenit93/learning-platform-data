# Loại bỏ cảnh báo lỗi thời và xác minh không mất khả năng phát hiện

Theo thời gian, hệ thống cảnh báo thường tích lũy nhiều rule: một số rule đã được thay thế, một số metric đổi tên, service đã ngừng hoạt động, owner chuyển nhóm hoặc một luồng nghiệp vụ không còn được sử dụng. Xóa các rule này giúp giảm chi phí đánh giá, giảm thông báo trùng và làm danh mục dễ vận hành hơn. Nhưng một rule ít khi firing chưa chắc là rule thừa. Nó có thể bảo vệ một tình huống hiếm nhưng nghiêm trọng, chẳng hạn mất vùng, hỏng backup hoặc cạn error budget.

Mục tiêu của việc dọn dẹp là giảm cảnh báo không còn giá trị mà vẫn giữ nguyên hoặc cải thiện khả năng phát hiện sự cố. Với **DEVOPS_ALERTING_STRATEGY**, mọi thay đổi cần gắn với SLI/SLO, mức ảnh hưởng tới người dùng, owner, runbook và bằng chứng kiểm thử. Không đánh giá một rule chỉ bằng số lần nó đã gửi thông báo.

Bài học này trình bày quy trình kiểm kê, phân loại, thay thế, kiểm thử song song, cutover và rollback khi loại bỏ cảnh báo lỗi thời.

## 1. Phân biệt cảnh báo lỗi thời với cảnh báo ít khi xảy ra

Một alert có thể ít firing vì hệ thống khỏe, vì sự kiện hiếm, vì metric không còn được thu thập hoặc vì rule đang bị silence/inhibition. Những trường hợp này có ý nghĩa rất khác nhau.

| Trạng thái | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Lỗi thời | Service, endpoint hoặc dependency đã ngừng tồn tại | Xác minh phụ thuộc rồi retire |
| Đã được thay thế | Có rule mới bao phủ cùng điều kiện và đã kiểm thử | Chạy song song, so sánh rồi cutover |
| Trùng lặp | Nhiều rule phát cùng một triệu chứng, cùng owner và hành động | Hợp nhất khi chứng minh không mất phạm vi |
| Nhiễu | Rule thường firing nhưng không cần hành động hoặc ngưỡng không phù hợp | Sửa semantics, ngưỡng, grouping hoặc severity |
| Ít xảy ra nhưng quan trọng | Rule bảo vệ tình huống hiếm, hậu quả lớn | Giữ lại và kiểm thử chủ động |
| Mất khả năng quan sát | Metric, target hoặc exporter biến mất | Sửa telemetry và tạo cảnh báo cho blind spot |
| Bị suppression | Silence, inhibition hoặc route khiến notification không đến | Rà soát policy; không coi là rule lỗi thời |

Một rule không firing trong 90 ngày không đủ căn cứ để xóa. Nếu rule bảo vệ mất primary region, credential hết hạn hoặc backup không chạy, cần kiểm thử theo lịch để xác nhận nó vẫn hoạt động.

## 2. Xác định điều gì phải tiếp tục được phát hiện

Trước khi sửa hoặc xóa rule, viết detection contract cho tình huống mà rule đang bảo vệ. Contract mô tả:

- **Tình huống:** lỗi hoặc suy giảm nào cần phát hiện.
- **Tác động:** người dùng, dữ liệu hoặc cam kết SLO nào bị ảnh hưởng.
- **Tín hiệu:** metric, log, trace, synthetic check hoặc business event nào chứng minh tình huống.
- **Điều kiện:** phép tính, ngưỡng, cửa sổ và thời gian duy trì.
- **Phạm vi:** service, route, region, tenant hoặc dependency.
- **Độ trễ phát hiện tối đa:** thời gian từ khi lỗi bắt đầu đến khi alert phải firing.
- **Hành động:** ai nhận, mở dashboard nào và runbook nào cần thực hiện.
- **Kiểm thử:** cách tạo hoặc replay tình huống và kết quả mong đợi.

Contract giúp so sánh rule cũ với rule mới theo khả năng phát hiện, thay vì chỉ so sánh tên hoặc biểu thức.

### Ví dụ detection contract

| Thuộc tính | Ví dụ |
|---|---|
| Tình huống | Checkout trả lỗi cho request người dùng vượt mức SLO |
| Tác động | Người dùng không tạo được đơn |
| SLI | Error ratio trên logical request ở ingress |
| Điều kiện | Burn rate nhanh và chậm cùng vượt ngưỡng đã duyệt |
| Phạm vi | Production, service checkout, theo region |
| Detection objective | Firing trong tối đa 5 phút sau khi sự cố đạt điều kiện |
| Owner | Payments |
| Hành động | Page on-call, mở dashboard checkout và runbook availability |
| Kiểm thử | Replay dữ liệu incident và inject lỗi 5xx trong staging |

Các ngưỡng và thời gian chỉ là ví dụ. Dùng SLO và response objective thực tế của dịch vụ.

## 3. Kiểm kê toàn bộ vòng đời của một alert

Đừng chỉ tìm file rule. Một cảnh báo đi qua nhiều thành phần và có thể mất hiệu lực ở bất kỳ chặng nào:

1. Instrumentation tạo metric hoặc event.
2. Collector, exporter hoặc agent thu thập dữ liệu.
3. Backend lưu và đánh giá query.
4. Rule chuyển sang pending hoặc firing.
5. Alertmanager hoặc Grafana Alerting áp dụng grouping, inhibition, silence và routing.
6. Contact point hoặc receiver gửi thông báo.
7. Người trực nhận, xác nhận và thực hiện runbook.
8. Khi điều kiện phục hồi, alert resolved và thông báo đóng được chuyển đi nếu policy yêu cầu.

Khi kiểm kê, ghi lại:

- Alert name và rule group.
- Query, metric và labels được dùng.
- Data source, scrape job hoặc exporter liên quan.
- Severity, owner team và service.
- Pending period, evaluation interval và recovery behavior.
- Alertmanager route, receiver, grouping key và inhibition rule.
- Silence hoặc mute timing có thể áp dụng.
- Dashboard, runbook và ticket liên quan.
- Ngày sửa gần nhất, người duy trì và trạng thái triển khai.
- Test case, lịch sử firing và bằng chứng delivery.

Một rule có thể còn trong repository nhưng không còn được load; ngược lại, rule có thể được tạo trực tiếp trong UI mà không xuất hiện trong source control. Hãy kiểm tra cả nguồn cấu hình thực tế và nơi quản lý chuẩn của tổ chức.

### Mẫu inventory

| Trường | Mô tả |
|---|---|
| rule_id | Định danh ổn định của rule |
| alert_name | Tên alert hiện tại |
| service / scope | Dịch vụ và phạm vi |
| owner | Đội chịu trách nhiệm |
| signal_source | Metric, log, trace, synthetic hoặc event |
| route / receiver | Đường gửi hiện tại |
| detection_contract | Tình huống được bảo vệ |
| replacement | Rule hoặc cơ chế thay thế nếu có |
| last_verified | Ngày kiểm thử thành công gần nhất |
| decision | Keep, tune, merge, replace hoặc retire |
| evidence | Test run, incident replay, dashboard hoặc change record |

Không dùng last_fired làm trường quyết định duy nhất. Với cảnh báo hiếm, trường last_verified và test evidence quan trọng hơn số lần firing tự nhiên.

## 4. Phân loại và ưu tiên xử lý

Sau inventory, xếp rule vào nhóm hành động:

- **Keep:** còn cần thiết và đang hoạt động đúng.
- **Tune:** điều kiện còn giá trị nhưng ngưỡng, cửa sổ hoặc labels chưa phù hợp.
- **Merge:** trùng lặp về tín hiệu và hành động, có thể hợp nhất mà không mất chiều quan sát.
- **Replace:** có cách đo mới tốt hơn nhưng cần giai đoạn chuyển tiếp.
- **Retire:** service hoặc rủi ro đã biến mất, không còn detection contract cần bảo vệ.
- **Investigate:** chưa đủ bằng chứng về owner, dữ liệu hoặc hành vi.

Ưu tiên rà soát theo mức rủi ro:

1. Rule đang route sai hoặc không gửi được thông báo.
2. Rule bị disable, silence kéo dài hoặc bị inhibition quá rộng.
3. Rule không có owner hoặc runbook.
4. Rule trùng lặp tạo nhiều page cho cùng một sự cố.
5. Rule tham chiếu metric đã đổi tên hoặc data source đã ngừng.
6. Rule có chi phí query cao hoặc cardinality lớn.
7. Rule ít dùng nhưng có detection contract rõ ràng.

Không bắt đầu bằng việc xóa hàng loạt rule ít firing. Trước hết phải biết mỗi rule bảo vệ điều gì và ai chịu trách nhiệm.

## 5. Tìm dấu hiệu một rule thực sự lỗi thời

Các dấu hiệu cần điều tra:

- Service hoặc endpoint đã được decommission và không còn traffic.
- Metric không còn được phát, nhưng không có thay thế tương đương.
- Rule tham chiếu label hoặc tên metric cũ sau một lần migration.
- Owner team không tồn tại hoặc đã chuyển trách nhiệm.
- Runbook và dashboard đều trỏ tới tài nguyên đã xóa.
- Rule chỉ còn trong môi trường không được triển khai.
- Một rule khác đã thay thế, với coverage và delivery được kiểm chứng.
- Điều kiện alert không còn gắn với rủi ro hoặc SLO hiện hành.

Trước khi kết luận, xác minh:

- Service discovery và deployment inventory.
- Traffic thật và synthetic traffic.
- Metric series hiện có và scrape health.
- Consumer hoặc hệ thống downstream còn phụ thuộc không.
- Lịch batch, maintenance và mùa vụ.
- Owner của service và owner của alert.

Không dùng metric absence làm bằng chứng service không còn tồn tại. Metric có thể biến mất vì exporter lỗi, scrape thất bại hoặc thay đổi label.

## 6. Xây bản đồ detection coverage

Một rule mới chỉ thay thế được rule cũ khi nó bao phủ các tình huống cần phát hiện. Tạo ma trận giữa failure mode, tín hiệu và alert:

| Failure mode | Tín hiệu cần có | Alert hiện tại | Alert thay thế | Test |
|---|---|---|---|---|
| API trả 5xx tăng | Request error ratio | Checkout5xxHigh | CheckoutBurnRate | Replay + inject 5xx |
| Request timeout trước app | Gateway timeout metric | GatewayTimeout | EdgeAvailability | Inject upstream timeout |
| Không có request bất thường | Ingress traffic, synthetic | TrafficDrop | UserJourneyUnavailable | Chặn route staging |
| Metric không được scrape | up, absent hoặc collector health | ExporterDown | TelemetryTargetMissing | Dừng exporter |
| Queue không tiến triển | Oldest message age | QueueDepthHigh | QueueAgeDeadline | Dừng consumer |

Ma trận phải bao gồm các chiều có ý nghĩa:

- Service và operation.
- Region hoặc availability zone.
- Dependency quan trọng.
- Tình huống có traffic và không có traffic.
- Lỗi tại application và lỗi trước application.
- Mất telemetry hoặc query evaluation.
- Firing, resolved và notification delivery.

Nếu rule cũ phát hiện một trường hợp mà rule mới không có tín hiệu thay thế, chưa được retire. Hãy bổ sung metric, synthetic check hoặc rule riêng trước khi tiếp tục.

## 7. Đánh giá coverage bằng nhiều nguồn bằng chứng

Không có một phép kiểm tra duy nhất chứng minh hệ thống vẫn phát hiện mọi lỗi. Kết hợp:

**Lịch sử sự cố:** replay query và rule trên dữ liệu của incident đã biết. Xác nhận thời điểm alert chuyển pending/firing và labels được giữ.

**Fault injection:** tạo lỗi có kiểm soát trong staging hoặc môi trường thử nghiệm, ví dụ tăng 5xx, dừng exporter, làm queue age vượt deadline hoặc ngắt dependency.

**Synthetic check:** chạy hành trình người dùng độc lập để phát hiện lỗi khi traffic thật thấp hoặc không tới được application metric.

**Unit và static validation:** kiểm tra cú pháp rule, query, labels, annotation và cấu hình route.

**End-to-end delivery test:** xác nhận firing đi qua đúng receiver, notification policy và người trực thử nghiệm; kiểm tra resolved nếu được cấu hình.

**No-data/error test:** xác minh khi metric biến mất hoặc data source lỗi, hệ thống không âm thầm coi trạng thái là khỏe.

**Review thủ công:** owner và người trực xác nhận alert có thể hành động và runbook vẫn đúng.

Replay lịch sử giúp đánh giá nhiều tình huống đã xảy ra nhưng không thay thế fault injection. Một incident cũ không thể đại diện cho mọi failure mode tương lai.

## 8. Thay thế rule bằng giai đoạn shadow

Khi có rule mới, chạy song song với rule cũ trong một khoảng quan sát phù hợp. Rule mới ở shadow mode vẫn được đánh giá nhưng không gửi page production.

Shadow mode cần trả lời:

- Rule mới firing khi nào so với rule cũ?
- Có failure mode nào rule cũ bắt được nhưng rule mới bỏ sót?
- Rule mới có firing quá sớm hoặc quá muộn?
- Labels, severity và owner có đúng?
- Query có No Data hoặc Error trong tình huống bình thường không?
- Nếu cùng một incident làm cả hai firing, có tạo notification trùng không?

Đặt shadow receiver riêng hoặc route sang kênh thử nghiệm. Không chỉ thêm nhãn shadow nhưng để rule đi vào receiver paging thật.

### Ví dụ rule mới ở shadow

~~~yaml
groups:
  - name: checkout-alert-migration
    rules:
      - alert: CheckoutBurnRateV2Shadow
        expr: |
          service:checkout_error_ratio:rate5m > 0.02
        for: 2m
        labels:
          service: checkout
          owner_team: payments
          severity: warning
          alert_migration: shadow
        annotations:
          summary: "Shadow: checkout error ratio vượt ngưỡng"
          runbook_url: "https://runbooks.example.invalid/checkout"
~~~

Đây là ví dụ minh họa. Metric recording rule phải tồn tại và được kiểm tra trước. Nhãn alert_migration cần được route tới receiver thử nghiệm trong cấu hình Alertmanager hoặc Grafana Alerting.

### Ví dụ route shadow riêng

~~~yaml
route:
  receiver: default
  routes:
    - matchers:
        - alert_migration="shadow"
      receiver: shadow-test
      continue: false
~~~

Đảm bảo route shadow được đặt đúng thứ tự và không bị route cha hoặc policy khác gửi tiếp tới kênh paging. Kiểm tra bằng test notification thực tế trong môi trường được phép.

## 9. So sánh rule cũ và mới theo cùng điều kiện

So sánh công bằng cần dùng cùng dữ liệu, cùng time range và cùng failure scenario. Không so sánh một rule trên production với rule còn lại trên staging rồi kết luận tương đương.

Các chỉ số so sánh:

- **Detection coverage:** số failure mode quan trọng được phát hiện.
- **Detection delay:** thời gian từ khi điều kiện bắt đầu đến khi alert firing.
- **Missed detection:** tình huống cũ bắt được nhưng rule mới bỏ sót.
- **False positive:** alert firing khi không có điều kiện cần hành động.
- **Duplicate notification:** nhiều alert cho cùng một hành động.
- **Alert cardinality:** số alert instance theo service, route và region.
- **Query reliability:** tỷ lệ evaluation thành công, No Data và Error.
- **Delivery correctness:** đúng receiver, owner, severity và nội dung.

Ví dụ bảng replay:

| Scenario | Rule cũ | Rule mới | Detection delay | Kết luận |
|---|---|---|---:|---|
| 5xx tăng 5% | Firing | Firing | 2 phút / 2 phút | Tương đương |
| Gateway timeout trước app | Firing | Normal | Không phát hiện | Coverage gap |
| Metric exporter mất | Firing | No Data | 3 phút / không có | Cần bổ sung telemetry alert |
| Spike 10 giây | Firing | Normal | 10 giây / không firing | Đánh giá theo policy |

Chỉ được retire khi mọi gap quan trọng đã được giải quyết hoặc có owner chấp nhận rủi ro bằng change record.

## 10. Kiểm tra routing, grouping, inhibition và silence

Rule firing chưa chứng minh người trực sẽ nhận được thông báo. Trong giai đoạn thay thế, kiểm tra toàn bộ policy:

- Label mới có khớp notification policy không?
- Alert có bị route sang team hoặc receiver khác không?
- Grouping key có làm gộp các service/region khác nhau không?
- Inhibition có suppress alert mới do source alert khác không?
- Silence có matcher rộng hơn dự kiến không?
- Contact point có hoạt động và credential còn hợp lệ không?
- Resolved notification có được gửi theo policy không?

Không dùng silence để che một rule cũ trong thời gian dài rồi xem như đã retire. Silence chỉ tạm ngừng thông báo theo điều kiện và thời hạn; rule vẫn có thể đang firing. Khi đánh giá coverage, phải phân biệt rule state với notification state.

Nếu thay đổi labels hoặc alert name, fingerprint có thể thay đổi. Điều đó ảnh hưởng grouping, deduplication, inhibition và liên kết incident. Kiểm tra các policy phụ thuộc labels trước khi cutover.

## 11. Quy trình cutover an toàn

Sau khi shadow và replay đạt yêu cầu:

1. Owner xác nhận detection contract và ma trận coverage.
2. Kiểm tra rule mới đã được triển khai tới đúng backend và environment.
3. Kiểm thử route shadow và route production trong môi trường phù hợp.
4. Chuyển rule mới sang severity, owner và receiver production đã duyệt.
5. Theo dõi rule mới trong phạm vi nhỏ nếu có thể.
6. Xác nhận alert firing, notification delivery và resolved đúng.
7. Disable rule cũ theo change record; giữ cấu hình và lịch sử trong source control.
8. Theo dõi các failure mode trong coverage matrix.
9. Chỉ xóa cấu hình cũ sau thời gian rollback đã thống nhất và khi không còn dependency.
10. Cập nhật inventory, owner, dashboard, runbook và tài liệu.

Với service quan trọng, không nên disable rule cũ và rule mới trong cùng một thay đổi không thể kiểm chứng. Chọn thời điểm có owner trực, có quan sát và có phương án quay lại.

## 12. Rollback khi rule mới làm giảm khả năng phát hiện

Rollback phải được chuẩn bị trước cutover. Xác định:

- Điều kiện kích hoạt rollback.
- Người có quyền quyết định.
- Phiên bản rule cũ và cách khôi phục.
- Thời gian tối đa để phục hồi detection.
- Route/receiver cần phục hồi.
- Cách xác nhận firing và delivery sau rollback.

Các trigger rollback thường gặp:

- Một failure mode quan trọng không còn firing.
- Detection delay vượt objective.
- No Data hoặc Error xuất hiện ở rule mới.
- Labels khiến alert route sai hoặc bị inhibition ngoài dự kiến.
- Notification không tới receiver hoặc người trực.
- Query load gây ảnh hưởng backend.
- Rule mới tạo nhiều false negative hơn mức chấp nhận.

Rollback không chỉ là bật lại file cũ. Phải xác nhận rule được load, query có dữ liệu, Alertmanager/Grafana đánh giá được và notification đi tới đúng nơi.

## 13. Giám sát sức khỏe của chính hệ thống cảnh báo

Để xác minh không mất khả năng phát hiện, cần quan sát cả pipeline alert:

- Rule evaluation failures.
- Số rule đang active, disabled và không có owner.
- Số alert firing theo severity và service.
- No Data và Error state.
- Alert bị silence hoặc inhibition.
- Notification attempts, failures và latency.
- Contact point/receiver health.
- Synthetic alert test và thời điểm thành công gần nhất.

Các metric cụ thể phụ thuộc Prometheus, Alertmanager, Grafana và phiên bản triển khai. Không giả định mọi backend có cùng tên metric. Hãy xác định telemetry thật của hệ thống rồi xây dashboard tương ứng.

### Chỉ số review hữu ích

| Chỉ số | Ý nghĩa |
|---|---|
| Active rule coverage | Tỷ lệ detection contract có ít nhất một rule đang hoạt động |
| Verified coverage | Tỷ lệ failure mode có test thành công trong chu kỳ review |
| Unowned rule count | Số rule không có owner rõ ràng |
| Stale dependency count | Số rule tham chiếu metric, route hoặc service đã ngừng |
| Evaluation error rate | Tỷ lệ lần đánh giá rule lỗi |
| Notification delivery success | Tỷ lệ thông báo được receiver chấp nhận |
| Detection delay | Thời gian từ sự cố đến firing |
| Missed scenario count | Số failure mode bị bỏ sót trong replay hoặc drill |
| Suppressed critical alerts | Alert quan trọng bị silence hoặc inhibition |

Không đặt mục tiêu giảm số lượng alert bằng mọi giá. Một danh mục ít rule hơn nhưng có coverage tốt và delivery được xác minh mới là kết quả có giá trị.

## 14. Lịch rà soát và trách nhiệm sở hữu

Alert lifecycle cần owner rõ:

- **Service owner:** xác nhận tác động, SLI/SLO và failure mode.
- **Alert owner:** duy trì query, threshold, labels và runbook.
- **Platform/SRE:** quản lý rule engine, routing, receiver và telemetry pipeline.
- **On-call:** phản hồi về khả năng hành động, độ trễ và cảnh báo nhiễu.
- **Change reviewer:** kiểm tra coverage, test evidence và rollback plan.

Lịch review tùy mức rủi ro:

- Sau mỗi incident: xem alert có phát hiện đủ sớm và đúng nơi không.
- Sau deploy/migration lớn: xác minh metric, labels, route và runbook.
- Hàng tháng hoặc hàng quý: rà soát owner, rule trùng, dependency lỗi thời và silence dài hạn.
- Trước khi decommission service: kiểm tra consumer, dashboard, alert và lịch batch phụ thuộc.
- Sau khi đổi receiver hoặc notification policy: chạy end-to-end delivery test.

Một rule không có owner không nên tự động bị xóa. Gán owner tạm thời và xác định quyết định Keep, Tune, Replace hoặc Retire.

## 15. Ví dụ quyết định retire một cảnh báo

Một hệ thống có hai rule:

- Checkout5xxHigh: theo dõi tỷ lệ 5xx ở application.
- CheckoutUserAvailabilityBurn: theo dõi error budget burn từ metric ingress, bao gồm timeout trước application.

Rule mới có vẻ bao phủ rule cũ, nhưng cần kiểm tra:

1. Cùng environment và logical request scope chưa?
2. Rule mới có phát hiện gateway timeout trước khi request tới app không?
3. Có route riêng theo region và operation không?
4. Có xử lý no traffic và telemetry missing không?
5. Detection delay có đáp ứng objective không?
6. Rule mới có route đúng owner và receiver không?
7. Các incident lịch sử có được replay và phát hiện không?
8. Có fault injection để xác nhận timeout trước app không?

Nếu rule mới chỉ đo 5xx từ application, nó chưa thay thế hoàn toàn rule cũ nếu rule cũ còn bao phủ gateway timeout hoặc một route quan trọng khác. Có thể giữ hai rule, hợp nhất query hoặc bổ sung SLI ở edge trước khi retire.

## 16. Checklist trước khi xóa hoặc disable rule

### Hiểu mục đích

- [ ] Rule có detection contract và owner.
- [ ] Failure mode và tác động người dùng đã rõ.
- [ ] Đã kiểm tra service, metric, route và consumer còn tồn tại.
- [ ] Đã phân biệt rule ít firing với rule thực sự lỗi thời.
- [ ] Silence, inhibition và routing không bị nhầm là rule đã ngừng.

### Chứng minh coverage

- [ ] Có ma trận failure mode và tín hiệu thay thế.
- [ ] Replay incident lịch sử đã thành công.
- [ ] Fault injection cho các tình huống quan trọng đã thành công.
- [ ] No Data, Error và telemetry loss được kiểm tra.
- [ ] Detection delay không vượt objective.
- [ ] Labels, severity, owner và runbook đúng.
- [ ] Firing, notification và resolved được xác minh.

### Cutover và rollback

- [ ] Rule mới đã chạy shadow và được review.
- [ ] Shadow receiver không page nhầm production.
- [ ] Notification policy, grouping và inhibition đã được kiểm tra.
- [ ] Có change record, người duyệt và thời điểm cutover.
- [ ] Có rollback plan và phiên bản rule cũ.
- [ ] Inventory và tài liệu đã cập nhật.
- [ ] Rule cũ chỉ bị xóa sau thời gian rollback và xác nhận không còn dependency.

## 17. Bài tập tự kiểm tra

Đội vận hành muốn xóa alert QueueDepthHigh vì rule không firing trong 120 ngày. Queue vẫn được dùng cho tác vụ gửi thông báo. Một dashboard mới theo dõi queue oldest age, và rule QueueOldestAgeSLO đang ở shadow mode. Trong lần replay, rule mới phát hiện queue bị kẹt sau 4 phút; rule cũ phát hiện sau 2 phút. Cả hai cùng route tới đội Platform.

**Câu hỏi 1:** Có thể xóa QueueDepthHigh chỉ vì 120 ngày không firing không?

**Đáp án gợi ý:** Không. Cần biết rule cũ bảo vệ failure mode nào và liệu queue depth có phát hiện một tình huống mà oldest age không phát hiện hay không. Lịch sử không firing không chứng minh rule vô dụng.

**Câu hỏi 2:** Rule mới đã thay thế được rule cũ chưa?

**Đáp án gợi ý:** Chưa đủ bằng chứng. Rule mới phát hiện chậm hơn 2 phút trong replay. Phải so với detection objective và kiểm tra các failure mode khác, chẳng hạn queue tăng nhanh nhưng oldest age chưa vượt ngưỡng.

**Câu hỏi 3:** Cần làm gì trước cutover?

**Đáp án gợi ý:** Chạy shadow đủ chu kỳ, replay thêm incident, inject tình huống queue depth tăng và consumer dừng, kiểm tra route/delivery, điều chỉnh ngưỡng hoặc giữ rule cũ nếu coverage chưa tương đương.

**Câu hỏi 4:** Nếu rule mới firing nhưng receiver thử nghiệm không nhận được thông báo thì coverage đã đạt chưa?

**Đáp án gợi ý:** Chưa. Detection và notification delivery là hai chặng khác nhau. Cần sửa receiver hoặc routing và chạy end-to-end test.

**Câu hỏi 5:** Khi nào được xóa cấu hình cũ?

**Đáp án gợi ý:** Sau khi owner duyệt detection contract, ma trận coverage đạt, replay/fault injection thành công, rule mới route và delivery đúng, hết thời gian rollback và xác nhận không còn consumer phụ thuộc.

## Ghi nhớ

Loại bỏ cảnh báo lỗi thời là một thay đổi về coverage, không chỉ là dọn cấu hình. Hãy kiểm kê rule cùng metric, route, receiver, owner và runbook; xác định failure mode mà rule bảo vệ; chứng minh rule thay thế bằng ma trận coverage, replay và fault injection. Chạy song song ở shadow mode, kiểm tra No Data/Error, grouping, inhibition và delivery tới người trực trước khi cutover. Giữ rollback và lịch sử cấu hình, chỉ xóa rule cũ khi không còn gap hoặc dependency. Theo dõi sức khỏe của chính pipeline alert và rà soát định kỳ để danh mục luôn gọn mà không tạo điểm mù phát hiện sự cố.
