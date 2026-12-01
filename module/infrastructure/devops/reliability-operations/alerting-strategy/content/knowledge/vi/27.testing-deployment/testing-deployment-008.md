# Triển khai từng phần và so sánh với quy tắc hiện hữu

Thay đổi một alert rule có thể làm thay đổi thời điểm cảnh báo, số lượng alert instance, severity hoặc đội nhận page. Một biểu thức mới có thể giảm false positive nhưng cũng có thể bỏ sót sự cố trước đây được phát hiện. Nếu thay toàn bộ rule cùng lúc, rất khó biết thay đổi nào gây ra page storm, cảnh báo biến mất hoặc routing sai.

Với DEVOPS_ALERTING_STRATEGY, triển khai từng phần giúp đội vận hành kiểm chứng thay đổi trong phạm vi nhỏ trước khi mở rộng. Quy tắc hiện hữu đóng vai trò baseline; quy tắc mới được đánh giá trên cùng dữ liệu và cùng điều kiện, sau đó chạy ở staging, shadow hoặc canary. Chỉ chuyển quyền gửi notification khẩn cấp khi đã hiểu rõ các khác biệt và có phương án rollback.

Bài học thuộc chương **Kiểm thử và triển khai**. Sau bài học này, bạn có thể:

- Lập baseline từ rule hiện hữu trước khi sửa.
- So sánh rule cũ và rule mới trên cùng dữ liệu, cửa sổ và label scope.
- Phân biệt kiểm tra cú pháp, unit test, replay, shadow evaluation và canary rollout.
- Triển khai thay đổi theo service, environment, region hoặc nhóm alert có kiểm soát.
- Đo số lần firing, thời điểm bắt đầu, thời lượng, page volume và khả năng phát hiện sự cố.
- Nhận diện alert trùng, alert bị mất, thay đổi fingerprint và routing ngoài dự kiến.
- Chuyển quyền paging theo từng giai đoạn và ngừng rule cũ an toàn.
- Đặt tiêu chí dừng, rollback và người có quyền quyết định.

## 1. Vì sao cần triển khai từng phần?

Alerting là một hệ thống điều khiển phản ứng của con người. Một rule không chỉ tạo ra một dòng trạng thái; nó có thể đánh thức người trực, mở incident, kích hoạt escalation hoặc làm một tín hiệu quan trọng bị bỏ qua.
Thay đổi một lần trên diện rộng có thể tạo ra các rủi ro:

- Threshold mới quá nhạy làm page volume tăng đột biến.
- Threshold mới quá cao khiến sự cố thật không firing.
- Label thay đổi làm Alertmanager route không còn khớp.
- Thay đổi group_by làm nhiều alert bị gộp sai phạm vi.
- Inhibition mới che mất alert độc lập.
- Annotation hoặc template thay đổi làm người trực thiếu context.
- Rule mới dùng metric hoặc label chưa có ở một số region.
- Một số service chưa được nâng cấp instrumentation nhưng rule đã triển khai.

Triển khai từng phần giảm blast radius và cho phép quan sát kết quả thực tế. Khi một bước có vấn đề, đội có thể dừng ở phạm vi nhỏ và sửa nguyên nhân trước khi tiếp tục.

## 2. Xác định baseline từ quy tắc hiện hữu

Trước khi thay đổi, cần ghi nhận cách rule hiện tại hoạt động. Baseline không chỉ là nội dung YAML; nó gồm cả hành vi khi chạy và cách notification tới người trực.

Với từng alert liên quan, ghi lại:

- Alert name và mục đích vận hành.
- PromQL expression và metric phụ thuộc.
- Range window, evaluation interval và for duration.
- Labels dùng để định danh, grouping và routing.
- Annotations, runbook và dashboard.
- Severity và receiver hiện tại.
- Các region, service hoặc environment nằm trong phạm vi.
- Tần suất firing, thời lượng firing và page volume.
- Sự cố đã được phát hiện hoặc bị bỏ sót trong quá khứ.
- Các silence, inhibition hoặc route có liên quan.
- Owner và người phê duyệt thay đổi.
Thu thập dữ liệu trong khoảng đủ đại diện cho traffic và chu kỳ vận hành. Một tuần có thể không phản ánh workload theo tháng, ngày lễ hoặc batch job. Chọn khoảng quan sát dựa trên chu kỳ dịch vụ và lịch sử sự cố.

### Ghi lại hành vi chứ không chỉ lưu cấu hình

Một rule có thể tồn tại trong repository nhưng chưa từng firing do thiếu traffic hoặc sai label. Vì vậy, baseline nên có cả cấu hình và bằng chứng vận hành:

| Nội dung | Baseline cần lưu |
|---|---|
| Điều kiện | Expression, threshold, range window, for |
| Phạm vi | Service, environment, region, cluster, route |
| Hành vi | Thời điểm firing/resolved và thời lượng |
| Tác động | Page, ticket, chat hoặc không gửi notification |
| Chất lượng | True positive, false positive, missed detection đã biết |
| Phụ thuộc | Metric, recording rule, route, inhibition, receiver |
| Chủ sở hữu | Service owner, alert owner và on-call team |

Nếu không có lịch sử firing hoặc sự cố được gắn với alert, hãy ghi rõ baseline thiếu dữ liệu. Không suy luận rằng rule hiện tại tốt chỉ vì chưa có phản hồi tiêu cực.

## 3. Định nghĩa mục tiêu thay đổi trước khi viết rule mới

Một thay đổi tốt cần có giả thuyết kiểm chứng được. Ví dụ:

- Giảm page do traffic thấp làm error ratio dao động.
- Phát hiện sớm hơn khi SLO burn rate tăng.
- Tách cảnh báo dependency khỏi cảnh báo service.
- Giảm duplicate pages khi nhiều region cùng gặp một nguyên nhân.
- Bổ sung label để định tuyến tới đúng owner.
- Giữ khả năng phát hiện sự cố cũ trong khi loại false positive đã xác nhận.

Viết rõ điều gì phải cải thiện và điều gì không được suy giảm. Ví dụ:
    Mục tiêu:
    - Giảm page không hành động được do mẫu số request quá thấp.
    - Giữ phát hiện khi error ratio vượt ngưỡng trong traffic đủ lớn.
    - Không tăng thời gian phát hiện sự cố P1.
    - Không thay đổi team receiver của alert.

    Phạm vi:
    - Service: checkout
    - Environment: production
    - Region: ap-southeast-1 trước, sau đó mở rộng

    Điều kiện chấp nhận:
    - Unit tests cho traffic thấp và traffic bình thường đều đạt.
    - Shadow comparison không phát hiện missed case đã biết.
    - Page volume không tăng ngoài giới hạn đã thống nhất.
    - Runbook và routing giữ đúng owner.

Mục tiêu cần có số đo hoặc tình huống kiểm chứng. Tránh mục tiêu chung như “làm alert tốt hơn” mà không nêu hành vi mong muốn.

## 4. So sánh công bằng giữa rule cũ và rule mới

Rule cũ và rule mới cần được đánh giá trên cùng nguồn dữ liệu, cùng thời điểm và cùng phạm vi. Nếu rule cũ dùng metric A còn rule mới dùng metric B với scrape interval khác nhau, khác biệt có thể đến từ dữ liệu chứ không phải logic.

Khi so sánh, cố gắng giữ cố định:

- Time range và evaluation timestamps.
- Input series hoặc cùng bản dữ liệu lịch sử.
- Label scope: service, environment, region và route.
- Evaluation interval.
- Các recording rules phụ thuộc.
- Điều kiện missing data và traffic bằng không.
- Thời gian for, hoặc phải ghi rõ đây là thay đổi đang được đánh giá.
- Cách quy đổi output thành alert instances.

Nếu thay đổi nhiều yếu tố cùng lúc, hãy chia thành các thay đổi nhỏ hoặc thiết kế test để biết yếu tố nào tạo ra khác biệt.

### So sánh biểu thức trên cùng dữ liệu

Giả sử rule cũ cảnh báo error ratio vượt 5%:
    sum by (service, region) (
      rate(http_requests_total{code=~"5.."}[5m])
    )
    /
    sum by (service, region) (
      rate(http_requests_total[5m])
    ) > 0.05

Rule mới yêu cầu traffic tối thiểu và dùng cửa sổ dài hơn:

    (
      sum by (service, region) (
        rate(http_requests_total{code=~"5.."}[10m])
      )
      /
      sum by (service, region) (
        rate(http_requests_total[10m])
      )
    ) > 0.05
    and on (service, region)
    (
      sum by (service, region) (
        rate(http_requests_total[10m])
      ) > 1
    )

Đây là ví dụ minh họa. Metric labels, đơn vị request/second và threshold phải được xác nhận trong hệ thống thật. Khi so sánh, chạy cả hai biểu thức trên cùng khoảng lịch sử và lưu kết quả theo cùng evaluation timestamps.

Nếu rule mới dùng 10 phút thay cho 5 phút, kết quả sẽ phản ứng chậm hơn với spike ngắn. Đây là trade-off cần đánh giá bằng các incident hoặc test case đã biết, không chỉ nhìn số false positive giảm.

## 5. So sánh kết quả firing theo thời gian

Không chỉ đếm số lần alert firing. Hãy so sánh thời điểm bắt đầu, kết thúc, thời lượng và phạm vi từng alert instance.

| Chỉ số so sánh | Câu hỏi cần trả lời |
|---|---|
| First firing time | Rule mới phát hiện sớm hơn hay muộn hơn? |
| Last firing time | Rule mới resolve sớm hơn hay giữ trạng thái lâu hơn? |
| Firing duration | for và range window làm thay đổi thời lượng ra sao? |
| Alert instance count | Số service/region/route bị ảnh hưởng có thay đổi không? |
| Page count | Người trực nhận bao nhiêu page theo từng rule? |
| Duplicate count | Có hai rule cùng page cho một nguyên nhân không? |
| Missing cases | Có sự cố cũ mà rule mới không phát hiện? |
| New cases | Rule mới phát hiện tình huống mà rule cũ bỏ qua? |
| Routing result | Alert có tới đúng receiver và escalation policy không? |

Nên chuẩn hóa alert instance theo các label có ý nghĩa vận hành. Nếu rule mới đổi alertname hoặc label set, fingerprint sẽ khác; không thể chỉ so sánh chuỗi fingerprint rồi kết luận đó là một sự cố mới.
Tạo bảng mapping giữa rule cũ và rule mới: alert nào thay thế alert nào, label nào đổi, và trường hợp nào cố ý tách thành nhiều alert.

## 6. Phân loại khác biệt: tương đương, cải thiện hay regression

Mỗi khác biệt giữa rule cũ và mới cần được phân loại:
- Tương đương: cùng phát hiện một điều kiện trong khoảng thời gian tương đương.
- Cải thiện: phát hiện đúng hơn, sớm hơn hoặc giảm nhiễu mà không mất tình huống cần hành động.
- Regression: bỏ sót sự cố, phát hiện chậm quá mức, tạo duplicate page hoặc định tuyến sai.
Ví dụ ma trận:

| Tình huống | Rule cũ | Rule mới | Đánh giá |
|---|---|---|---|
| Error ratio cao, traffic bình thường | Firing | Firing | Tương đương |
| Error ratio cao trong traffic rất thấp | Firing | Không firing | Có thể cải thiện; cần xác minh không bỏ sót lỗi thật |
| Spike lỗi ngắn dưới 2 phút | Firing | Không firing | Cần đánh giá theo SLO và mức ảnh hưởng |
| Lỗi kéo dài 10 phút | Firing | Firing sau ngưỡng | Chấp nhận nếu thời gian phát hiện còn trong mục tiêu |
| Một region thiếu metric | Không firing rõ ràng | Không có series | Chưa an toàn; cần xử lý telemetry missing |
| Label team thay đổi | Route cũ đúng | Default receiver | Regression routing |

Không gắn nhãn “cải thiện” chỉ vì số alert giảm. Mỗi trường hợp rule mới không firing cần được đối chiếu với tác động người dùng hoặc incident history.

## 7. Các tầng kiểm tra trước rollout

Triển khai từng phần nên có nhiều tầng xác minh. Mỗi tầng phát hiện một loại lỗi khác nhau.

| Tầng | Phương pháp | Điều được xác minh |
|---|---|---|
| Static validation | YAML parse, promtool check rules, amtool check-config | Cấu trúc và cú pháp hợp lệ |
| Unit test | promtool test rules với input series | Logic expression, for và labels |
| Historical replay | Đánh giá rule cũ/mới trên cùng dữ liệu lịch sử | Khác biệt theo thời gian và phạm vi |
| Staging | Chạy với telemetry môi trường thử | Instrumentation, labels và integration |
| Shadow evaluation | Rule mới tính kết quả nhưng không page | Hành vi thực tế mà không ảnh hưởng người trực |
| Canary rollout | Kích hoạt notification ở phạm vi nhỏ | Routing, delivery và tải trực |
| Progressive expansion | Mở rộng theo service/region | Hành vi khi quy mô tăng |
| Full rollout | Chuyển toàn bộ phạm vi | Hệ thống mới trở thành cấu hình chính |

Không bỏ qua static validation hoặc unit tests chỉ vì đã có staging.
Mỗi tầng nên có tiêu chí pass/fail cụ thể và ghi lại artifact hoặc commit được kiểm tra.

## 8. Shadow evaluation: chạy quy tắc mới mà chưa page

Shadow evaluation cho phép rule mới được đánh giá trong production hoặc trên dữ liệu tương đương production, nhưng kết quả không được gửi tới receiver khẩn cấp.

Một cách triển khai là:

- Giữ rule cũ đang paging.
- Nạp rule mới với alertname riêng để phân biệt.
- Gắn label rollout_stage=shadow.
- Route alert shadow tới receiver thử nghiệm hoặc loại khỏi paging route.
- Ghi lại firing/resolved state để so sánh.
- Không tạo silence rộng có thể vô tình chặn alert cũ.

Ví dụ rule shadow:

    - alert: CheckoutHighErrorRatioCandidate
      expr: <candidate-expression>
      for: 5m
      labels:
        service: checkout
        team: checkout-oncall
        environment: production
        severity: info
        rollout_stage: shadow
      annotations:
        summary: Candidate rule for comparison
        description: This alert is evaluated for comparison and must not page.

Ví dụ này chỉ minh họa cấu trúc. Trong thực tế, expression phải là PromQL hợp lệ và route shadow cần được kiểm tra bằng test. Không dựa vào severity=info đơn lẻ để đảm bảo không page; cần một route rõ ràng cho rollout_stage=shadow tới receiver không khẩn cấp hoặc môi trường quan sát riêng.
### Rủi ro của shadow rule

- Alertname mới có fingerprint khác và có thể tạo series alert riêng.
- Label rollout_stage có thể làm thay đổi grouping hoặc matcher.
- Nếu route shadow thiếu, alert có thể rơi vào default receiver.
- Nếu dùng cùng alertname và labels, rule cũ và mới có thể xung đột hoặc khó phân biệt.
- Shadow alert vẫn tiêu thụ tài nguyên evaluation và lưu trữ.
- Nếu shadow receiver không được theo dõi, dữ liệu so sánh có thể bị mất.

Hãy xác minh route shadow bằng fixture trước khi nạp vào production. Kiểm tra notification không đi tới pager, nhưng trạng thái firing vẫn có thể được quan sát trong hệ thống so sánh.

## 9. Canary theo service, region hoặc nhóm alert

Sau khi shadow đủ tin cậy, chuyển sang canary: chỉ một phần phạm vi nhận hành vi mới hoặc nhận notification theo rule mới.

Các chiều rollout thường dùng:

- Một service có owner và traffic đại diện.
- Một region trước khi mở rộng nhiều region.
- Một environment ít rủi ro trước production.
- Một nhóm alert có cùng semantics.
- Một nhóm receiver hoặc on-call team đã sẵn sàng.

Ví dụ thứ tự:

    Staging
       |
       v
    Production / Region A
       |
       v
    Production / Region B
       |
       v
    Các service còn lại
       |
       v
    Full rollout

Đây là thứ tự minh họa. Chọn canary có telemetry đại diện, owner sẵn sàng và khả năng rollback độc lập.
### Không phải lúc nào cũng có thể rollout theo phần trăm traffic

Prometheus rule thường đánh giá theo time series và label scope. Nếu không có dimension ổn định để chọn 10% workload, không thể đơn giản yêu cầu rule chỉ áp dụng 10% request. Canary có thể chọn theo region, cluster, service hoặc instance group nếu metric labels hỗ trợ.

Không tạo label ngẫu nhiên hoặc cardinality cao chỉ để chia phần trăm rollout. Nếu cần canary theo instance, hãy dùng nhóm instance ổn định và có giới hạn, đồng thời kiểm tra biểu thức aggregation không làm mất dimension cần thiết.

### Xác định phạm vi canary rõ ràng

Mỗi giai đoạn cần ghi:

- Selector hoặc label scope được áp dụng.
- Rule cũ hay rule mới đang có quyền page.
- Receiver nhận alert.
- Người theo dõi kết quả.
- Thời gian quan sát tối thiểu.
- Ngưỡng dừng và rollback.
- Điều kiện để mở rộng sang phạm vi tiếp theo.

Không để một service hoặc region vô tình nằm trong cả hai chính sách paging mà không có quy tắc deduplication và quyền sở hữu rõ.

## 10. Quản lý overlap giữa rule cũ và rule mới

Trong giai đoạn chuyển đổi, rule cũ và mới có thể cùng firing. Nếu cả hai đều gửi page, người trực nhận duplicate. Nếu rule mới thay alertname hoặc labels, Alertmanager có thể coi đó là hai alert instance khác nhau.
Các cách xử lý:

1. **Shadow non-paging:** rule mới được đánh giá nhưng chỉ gửi tới nơi quan sát.
2. **Single paging owner:** chỉ một rule có quyền page trong mỗi phạm vi canary.
3. **Explicit migration mapping:** ghi rõ alert mới thay thế alert cũ nào.
4. **Controlled overlap:** chỉ cho phép hai rule cùng page khi cần xác nhận chuyển tiếp, có giới hạn thời gian và receiver biết đây là thử nghiệm.
5. **Retire after evidence:** chỉ tắt rule cũ sau khi rule mới đạt tiêu chí và có rollback plan.

Không dùng inhibition để che duplicate một cách tùy tiện. Inhibition dựa trên quan hệ source-target và có thể che mất cảnh báo độc lập. Không dùng grouping như thể nó bảo đảm hai rule khác fingerprint sẽ luôn thành một notification.

### Thay đổi alertname và label

Đổi alertname có thể ảnh hưởng dashboard, silence, routing matcher, runbook, alert catalog và lịch sử incident. Đổi label có thể thay fingerprint và group key. Trước khi migration, tìm tất cả nơi phụ thuộc vào tên và labels đó trong phạm vi repository và hệ thống triển khai được phép kiểm tra.

Trong pull request, mô tả:

- Tên cũ và tên mới.
- Label cũ và mapping mới.
- Receiver trước và sau.
- Thời điểm rule cũ ngừng paging.
- Cách xử lý silence đang hoạt động.
- Cách rollback nếu alert mới không tương đương.

## 11. Đo hiệu quả trong giai đoạn canary

Chỉ quan sát trạng thái firing là chưa đủ. Cần theo dõi cả chất lượng phát hiện và tác động tới người trực.

Các chỉ số hữu ích:

- Số alert instances firing theo rule và scope.
- Số notification và page theo receiver.
- Tỷ lệ duplicate pages.
- Thời gian từ điều kiện bắt đầu tới firing.
- Thời gian từ firing tới acknowledge.
- Tỷ lệ alert được đánh giá là actionable.
- False positive được xác nhận.
- Missed detection hoặc regression so với incident đã biết.
- Tỷ lệ alert thiếu labels hoặc annotation.
- Số notification vào default receiver ngoài dự kiến.
- Tài nguyên evaluation và lỗi reload.
Có thể lập bảng so sánh theo ngày hoặc theo từng incident:

| Chỉ số | Rule hiện hữu | Rule candidate | Mục tiêu |
|---|---:|---:|---|
| Page count | 42 | 28 | Giảm page không hành động được |
| Duplicate page | 8 | 1 | Giảm trùng |
| Known incident detected | 6/6 | 6/6 | Không mất coverage |
| Median detection delay | 2 phút | 3 phút | Không vượt mục tiêu |
| Missing-label alerts | 0 | 0 | Không tăng lỗi schema |

Các số trong bảng chỉ là dữ liệu giả định minh họa, không phải mục tiêu mặc định. Đội cần xác định mục tiêu từ SLO, lịch sử incident và khả năng phản ứng.

### Đánh giá theo sự cố, không chỉ theo trung bình

Một rule có thể giảm 50% page tổng thể nhưng bỏ sót một P1. Không được xem đó là cải thiện. Phân tích theo incident severity và tình huống quan trọng; giữ lại các test case đại diện cho sự cố trước đây.

## 12. Tiêu chí mở rộng, dừng và rollback

Trước khi bắt đầu canary, xác định tiêu chí quyết định. Không đợi tới lúc page storm mới bàn xem có rollback hay không.

### Điều kiện mở rộng

Có thể mở rộng khi:

- Unit tests và static validation đều pass.
- Shadow comparison không có missed case chưa được giải thích.
- Alert mới có labels và annotations đầy đủ.
- Receiver và escalation policy đã được xác nhận.
- Page volume nằm trong giới hạn đã thống nhất.
- Không có regression về thời gian phát hiện cho tình huống quan trọng.
- Owner và on-call team xác nhận nội dung hữu ích.
- Có artifact và rollback version sẵn sàng.
### Điều kiện dừng hoặc rollback

Dừng rollout nếu:

- Alert P1/P2 đã biết không còn firing.
- Notification đi tới sai team hoặc default receiver ngoài dự kiến.
- Page volume tăng vượt ngưỡng kiểm soát.
- Shadow và canary khác nhau mà chưa giải thích được.
- Metric thiếu hoặc label scope không đầy đủ.
- Rule evaluation hoặc reload lỗi.
- Inhibition che mất alert độc lập.
- Template thiếu nội dung cần hành động.
- Người trực không thể xác nhận hoặc xử lý notification mới.

Rollback có thể gồm quay lại rule cũ, tắt paging của candidate, phục hồi route hoặc template trước, rồi xác nhận delivery. Không chỉ revert file; cần xác nhận cấu hình đã reload và alert path hoạt động lại.

## 13. Ví dụ rollout thay đổi threshold cho Checkout

Giả sử CheckoutHighErrorRatio hiện firing khi error ratio vượt 3% trong cửa sổ 5 phút, for 3 phút. Đội muốn thay bằng cửa sổ 10 phút và yêu cầu traffic tối thiểu để giảm nhiễu.

### Bước 1: baseline

Thu thập lịch sử firing, page, incident và các khoảng traffic thấp. Chọn ít nhất một incident thật mà rule cũ đã phát hiện đúng và một giai đoạn false positive đã được xác nhận.

### Bước 2: test trên cùng dữ liệu

Dùng cùng input series để chạy rule cũ và candidate. Kiểm tra:

- Incident thật vẫn được phát hiện.
- Traffic thấp không tạo page giả.
- Spike ngắn không bị bỏ qua nếu nó gây tác động đáng kể.
- Label service, region, team và severity không thay đổi ngoài ý muốn.
- Thời gian phát hiện vẫn đáp ứng mục tiêu.
### Bước 3: shadow

Nạp candidate với alertname riêng và rollout_stage=shadow. Route tới receiver quan sát. Rule cũ vẫn là rule duy nhất có quyền page.

### Bước 4: canary

Chọn một region có traffic và owner đại diện. Chuyển quyền paging sang candidate trong region đó; giữ rule cũ cho các region còn lại hoặc giữ rule cũ ở chế độ quan sát theo thiết kế. Không để cả hai cùng page cho cùng một phạm vi.

### Bước 5: so sánh

Trong thời gian quan sát, so sánh firing time, page volume, incident detection và missing cases. Nếu candidate bỏ qua một sự cố quan trọng, dừng mở rộng và điều chỉnh biểu thức.

### Bước 6: mở rộng và retire

Sau khi các tiêu chí đạt, mở rộng từng region. Khi toàn bộ phạm vi đã dùng candidate ổn định, loại rule cũ theo một thay đổi riêng, cập nhật catalog/runbook và giữ commit rollback có thể triển khai.

## 14. Kiểm thử các tương tác ngoài biểu thức

Rule có thể đúng khi chạy riêng nhưng sai khi kết hợp với phần còn lại của hệ thống.

Kiểm tra:

- Alert labels có khớp route và inhibition không?
- Grouping có làm mất phân biệt region hoặc service không?
- Receiver có lịch on-call và escalation hoạt động không?
- Template có đọc được labels mới không?
- Silence hiện hữu có còn khớp sau khi đổi alertname/labels không?
- Dashboard và runbook có còn tìm đúng alert không?
- Recording rule được triển khai trước alert rule phụ thuộc chưa?
- Alertmanager có reload cấu hình mới thành công không?
- Default route có nhận alert không mong muốn không?
- Resolved notification có đến đúng receiver không?

Kiểm thử end-to-end cần một alert thử trong môi trường phù hợp, xác nhận từ Prometheus tới Alertmanager và tới kênh nhận. Không dùng page giả trên lịch production nếu chưa có kế hoạch diễn tập được phê duyệt.
## 15. Rollback và phục hồi trạng thái cũ

Một rollback tốt cần biết chính xác phiên bản trước và phạm vi thay đổi.

Quy trình:

1. Xác định commit/artifact đã triển khai trước candidate.
2. Dừng mở rộng rollout.
3. Tắt hoặc đưa candidate về non-paging theo kế hoạch.
4. Khôi phục rule, route và template đã biết hoạt động.
5. Kiểm tra Prometheus rules đã nạp và alert state được đánh giá lại.
6. Kiểm tra Alertmanager reload, receiver và notification delivery.
7. Gửi synthetic alert để xác minh đường truyền.
8. Theo dõi page volume và alert coverage sau rollback.
9. Ghi lại nguyên nhân, phạm vi ảnh hưởng và quyết định.
10. Tạo thay đổi mới với test bổ sung trước khi thử lại.

Nếu thay đổi đã tạo silence, inhibition hoặc state phụ thuộc vào label mới, rollback cần xem xét các trạng thái đó. Không giả định revert commit sẽ tự xóa silence hoặc khôi phục mọi notification đã bị chặn.

## 16. Những sai lầm thường gặp

- **Thay toàn bộ rule cùng lúc.** Không xác định được thay đổi nào gây regression.
- **Không lưu baseline.** Không có cơ sở để chứng minh rule mới tốt hơn.
- **So sánh trên dữ liệu hoặc time range khác nhau.** Khác biệt không phản ánh riêng logic rule.
- **Chỉ đếm alert giảm.** Có thể đã bỏ sót sự cố.
- **Cho cả rule cũ và mới cùng page.** Người trực nhận duplicate và khó biết rule nào là nguồn chính.
- **Shadow route không được kiểm tra.** Candidate có thể rơi vào default pager.
- **Canary chọn phạm vi không đại diện.** Kết quả không dự báo được các region hoặc service còn lại.
- **Không tính tới label/fingerprint migration.** Silence, route và dashboard có thể bị ảnh hưởng.
- **Không kiểm tra missing data.** Candidate không firing vì telemetry mất nhưng bị hiểu là khỏe.
- **Không đặt rollback trigger.** Quyết định bị trì hoãn khi có regression.
- **Chỉ kiểm tra PromQL.** Routing, template, receiver và on-call path có thể vẫn lỗi.
- **Xóa rule cũ quá sớm.** Không còn đường quay lại khi candidate thất bại.

## 17. Tự kiểm tra
1. Baseline của một alert rule cần lưu những thông tin nào?
2. Vì sao rule cũ và mới phải được so sánh trên cùng dữ liệu và cùng evaluation timestamps?
3. Khác nhau giữa static validation, unit test, historical replay và shadow evaluation?
4. Shadow rule cần được định tuyến như thế nào để không tạo page?
5. Có thể chọn canary theo những chiều nào khi Prometheus rule đánh giá theo time series?
6. Vì sao không nên để hai rule cùng page cho một phạm vi trong giai đoạn migration?
7. Những chỉ số nào cần theo dõi ngoài số lần firing?
8. Làm thế nào phân biệt cải thiện với regression khi rule mới ít firing hơn?
9. Những điều kiện nào cho phép mở rộng rollout?
10. Cần kiểm tra gì sau rollback để chắc chắn alert path đã hoạt động?

**Gợi ý trả lời:** Baseline gồm expression, threshold, for, labels, annotations, receiver, firing history, page volume, incident và owner. Cùng dữ liệu và timestamps giúp tách khác biệt do logic khỏi khác biệt do traffic hoặc telemetry. Static validation kiểm tra cấu trúc; unit test kiểm tra input/output xác định; historical replay so sánh dữ liệu quá khứ; shadow đánh giá candidate trên dữ liệu thực nhưng không page. Shadow cần route tới receiver quan sát hoặc hệ thống riêng và có test chứng minh không tới pager. Canary có thể chọn service, environment, region, cluster hoặc nhóm instance ổn định. Hai rule cùng page tạo duplicate và làm mờ quyền sở hữu. Cần theo dõi detection delay, missed cases, page volume, duplicate, routing, labels và evaluation errors. Ít firing chỉ là cải thiện khi các incident quan trọng vẫn được phát hiện. Chỉ mở rộng khi test, shadow, routing, owner và rollback đều đạt tiêu chí. Sau rollback cần xác nhận reload, rules, receiver, synthetic delivery và coverage.

Triển khai từng phần biến thay đổi alerting thành một chuỗi quyết định có bằng chứng. Khi rule hiện hữu được dùng làm baseline, candidate được so sánh trên cùng dữ liệu, shadow không gây page, canary có phạm vi và owner rõ ràng, đội có thể mở rộng thay đổi mà vẫn kiểm soát được missed alert, duplicate notification và khả năng quay lại phiên bản đã biết hoạt động.
