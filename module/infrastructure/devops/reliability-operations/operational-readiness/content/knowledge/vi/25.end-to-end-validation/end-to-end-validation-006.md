# Kiểm chứng đường đi từ lỗi tới cảnh báo và hành động của người trực

Một hệ thống có dashboard đẹp và nhiều alert rule chưa chắc đã sẵn sàng vận hành. Khi một lỗi thực sự xảy ra, tín hiệu có thể không được thu thập, metric có thể không phản ánh đúng trải nghiệm người dùng, rule có thể không firing, notification có thể đến sai người hoặc người trực có thể không biết phải làm gì tiếp theo. Một kiểm tra riêng lẻ như “alert rule trả về firing” chỉ xác minh một đoạn của chuỗi. Operational readiness cần chứng minh cả đường đi từ lỗi đến phát hiện, thông báo, acknowledgement, hành động và xác minh phục hồi.

**Kiểm chứng end-to-end từ lỗi tới cảnh báo và hành động của người trực** là việc diễn tập có kiểm soát một tình huống lỗi đại diện, rồi theo dõi toàn bộ chuỗi xử lý qua các thành phần kỹ thuật và con người. Bài kiểm chứng phải xác nhận lỗi tạo ra tín hiệu phù hợp, telemetry đến đúng nơi, alert được đánh giá đúng điều kiện, notification được route đến đúng on-call, người trực nhận và hiểu cảnh báo, runbook có thể thực hiện, hành động được kiểm soát và kết quả phục hồi được xác minh bằng SLI hoặc bằng chứng nghiệp vụ.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đây là bước nối các năng lực riêng lẻ thành một quy trình vận hành production có thể tin cậy. Module tập trung vào ownership, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; vì vậy bài kiểm chứng cần bao gồm cả telemetry, alerting, routing, con người, quyền hạn, escalation và recovery. Operational Readiness Review (ORR) cần xem được bằng chứng thực thi toàn chuỗi, không chỉ danh sách dashboard hoặc tài liệu đã tồn tại.

## 1. Mục tiêu và phạm vi kiểm chứng

Một bài kiểm chứng end-to-end cần trả lời được:

1. Tình huống lỗi nào được tạo ra hoặc mô phỏng, trong phạm vi nào?
2. Người dùng hoặc workflow nào sẽ bị ảnh hưởng nếu lỗi xảy ra thật?
3. Thành phần nào phát telemetry và tín hiệu đó có đủ chính xác, kịp thời không?
4. Metric/SLI có phản ánh đúng triệu chứng và mức độ ảnh hưởng không?
5. Alert rule có firing đúng điều kiện, đúng severity và đúng thời điểm không?
6. Notification có đến đúng người/đội trực qua kênh dự kiến không?
7. Người trực có acknowledge, đánh giá impact và mở đúng runbook/playbook không?
8. Hành động có đúng quyền, đúng scope và không tạo thêm side effect không?
9. Tín hiệu nào chứng minh lỗi đã được khắc phục và workflow đã phục hồi?
10. Evidence nào chứng minh mỗi bước đã xảy ra, và giới hạn nào còn tồn tại?

Phạm vi thường bao gồm:

- Fault hoặc symptom injection có kiểm soát.
- Application/platform telemetry và pipeline thu thập.
- Metric, SLI, dashboard và alert evaluation.
- Alert grouping, deduplication, inhibition và routing.
- Notification channel, paging và escalation.
- Acknowledgement, incident declaration và phân vai.
- Runbook/playbook, quyền truy cập và thao tác khắc phục.
- Recovery validation, incident closure và evidence capture.

Không nhất thiết phải làm hỏng production để kiểm chứng. Có thể tạo lỗi trong staging, sandbox, test tenant hoặc phát một synthetic alert vào đường routing thật nhưng đã cô lập người nhận. Điều quan trọng là xác minh đúng thành phần của chuỗi và ghi rõ phần nào là mô phỏng, phần nào là kiểm thử thực tế.

## 2. Phân biệt kiểm tra từng thành phần và kiểm chứng end-to-end

Các bài kiểm tra riêng lẻ vẫn cần thiết, nhưng không thay thế được bài kiểm chứng toàn chuỗi.

| Loại kiểm tra | Xác minh điều gì | Ví dụ | Giới hạn |
|---|---|---|---|
| Unit/rule test | Logic điều kiện alert | Input metric vượt threshold thì rule trả firing | Không chứng minh telemetry hoặc notification hoạt động |
| Integration test | Kết nối giữa hai thành phần | Alert manager gửi event đến notification gateway | Có thể chưa kiểm tra routing và người nhận cuối |
| Synthetic monitoring | Một hành trình kiểm tra định kỳ | Gọi API health hoặc checkout test flow | Không nhất thiết tạo failure mode nội bộ cần kiểm tra |
| Fault injection | Phản ứng khi có lỗi được tạo ra | Làm một dependency test timeout trong staging | Có thể không bao phủ alert routing và con người |
| Tabletop exercise | Vai trò, quyết định và phối hợp | Nhóm diễn tập xử lý alert giả lập | Không chứng minh hệ thống kỹ thuật thực sự gửi alert |
| End-to-end validation | Chuỗi lỗi → tín hiệu → alert → người trực → hành động → recovery | Tạo lỗi có kiểm soát, nhận page và thực hiện runbook | Cần scope, safety guardrail và evidence đầy đủ |

### 2.1. Kiểm chứng đường đi, không chỉ kiểm tra điểm cuối

Nếu người trực nhận được page, điều đó chưa chứng minh alert phản ánh đúng lỗi. Có thể page đến từ một rule khác, alert bị gửi trùng hoặc người trực nhận được notification nhưng thiếu thông tin để xác định service. Ngược lại, alert có thể firing chính xác nhưng notification provider bị lỗi hoặc on-call schedule không có người nhận.

Vì vậy, bài test cần liên kết cùng một test/incident ID qua các bước. Dùng correlation ID, alert fingerprint, event reference hoặc label kiểm thử để theo dõi từ nguồn lỗi đến incident record. Không chỉ so sánh timestamp gần nhau rồi giả định chúng thuộc cùng một sự kiện.

### 2.2. Kiểm chứng cả đường phục hồi

Một cảnh báo được acknowledge không đồng nghĩa incident đã được xử lý. Bài test cần đi đến kết quả có thể đo: lỗi dừng, SLI trở lại guardrail, queue/backlog được xử lý hoặc business workflow hoàn tất. Nếu chỉ kiểm tra đến lúc page được gửi, đó là alert delivery test, chưa phải end-to-end operational validation.

## 3. Xác định kịch bản lỗi đại diện

Chọn tình huống dựa trên failure mode thực tế, critical user journey, dependency và các alert quan trọng của service.

### 3.1. Tiêu chí chọn kịch bản

- Có tác động rõ đến availability, latency, completion, freshness hoặc correctness.
- Có thể tạo trong môi trường kiểm soát và dừng được.
- Có telemetry đủ để quan sát.
- Có alert/routing/runbook dự kiến cần kiểm tra.
- Có owner chịu trách nhiệm và người trực tham gia.
- Có expected result và điều kiện rollback/abort.
- Phạm vi đủ nhỏ để tránh ảnh hưởng workload không liên quan.

Ví dụ kịch bản:

- Một dependency trong staging trả timeout kéo dài.
- Worker test ngừng xử lý message làm oldest queue age tăng.
- Một replica stateless trở nên unhealthy và bị loại khỏi service.
- Một synthetic transaction trả kết quả lỗi có chủ đích.
- Certificate test gần hết hạn tạo alert expiry.
- Error rate của một operation test vượt ngưỡng trong cửa sổ đã định.
- Telemetry collector ngừng gửi heartbeat để kiểm tra cảnh báo mất dữ liệu giám sát.

### 3.2. Chọn theo failure domain

Kịch bản phải chỉ rõ phạm vi: một process, pod, node, zone, region, dependency hoặc workflow. Không tạo lỗi ở một thành phần dùng chung nếu chưa đánh giá các service khác cùng phụ thuộc. Với shared platform, một thao tác nhỏ có thể ảnh hưởng nhiều tenant.

### 3.3. Xác định impact giả định

Trước khi test, ghi rõ nếu tình huống xảy ra thật thì:

- Operation nào bị ảnh hưởng?
- SLI nào dự kiến thay đổi?
- Tenant/region/version nào nằm trong scope?
- Có data loss, duplicate hoặc unknown transaction risk không?
- Severity dự kiến là gì?
- Ai là service owner và escalation contact?

Điều này giúp đánh giá alert có mô tả đúng tác động hay chỉ báo một triệu chứng hạ tầng.

## 4. An toàn khi tạo lỗi kiểm thử

Fault injection có thể tạo tác động thật. Cần có safety plan trước khi thực hiện.

### 4.1. Phân biệt môi trường và loại kiểm thử

| Cách kiểm thử | Phạm vi | Điều kiện |
|---|---|---|
| Local/sandbox | Thành phần cô lập | Dữ liệu giả, dependency giả hoặc test account |
| Staging/test environment | Đường đi gần production | Config, alert và routing tương đương trong khả năng cho phép |
| Production synthetic alert | Kiểm tra notification/on-call mà không làm hỏng service | Có test label/route riêng và không gây hiểu nhầm là incident thật |
| Production canary fault | Tạo lỗi giới hạn trên cohort/resource thật | Change approval, blast radius nhỏ, owner trực và abort criteria |
| Regional/site exercise | Kiểm tra continuity lớn | Kế hoạch được phê duyệt, stakeholder và DR authority tham gia |

### 4.2. Safety guardrails

Trước khi tạo lỗi, xác định:

- Test owner và người có quyền dừng.
- Change/experiment reference và thời gian thực hiện.
- Target resource/tenant/region được phép.
- Tối đa bao nhiêu request, instance hoặc thời gian bị tác động.
- Service SLI và dependency guardrail.
- Cách ngừng injection và khôi phục trạng thái.
- Kênh liên lạc nếu tác động vượt dự kiến.
- Người nhận alert đã biết đây là test hay chưa, tùy mục tiêu kiểm tra.

Không gửi test notification vào kênh production mà không có quy ước nhận diện và người chịu trách nhiệm. Nếu mục tiêu là kiểm tra khả năng nhận page như incident thật, cần thống nhất với người tham gia để không kích hoạt phản ứng ngoài kế hoạch.

### 4.3. Stop conditions

Dừng test ngay nếu:

- Tác động vượt target scope hoặc lan sang tenant/service khác.
- SLI người dùng vượt ngưỡng safety đã thống nhất.
- Dependency production bị bão hòa hoặc có lỗi ngoài dự kiến.
- Test không thể dừng hoặc trạng thái resource không xác định.
- Người có quyền dừng yêu cầu abort.
- Incident thật xuất hiện đồng thời và cần ưu tiên xử lý.

Sau khi dừng, khôi phục hệ thống và xác minh SLI trước khi tiếp tục kiểm tra khác.

## 5. Thiết kế chuỗi end-to-end

Một chuỗi kiểm chứng tham khảo:

```mermaid
flowchart TD
    A[Controlled fault or test event] --> B[Service behavior changes]
    B --> C[Telemetry emitted]
    C --> D[Collector and pipeline ingest]
    D --> E[Metric / SLI evaluated]
    E --> F{Alert rule matches?}
    F -->|No| X[Record detection gap]
    F -->|Yes| G[Alert manager groups and routes]
    G --> H[Notification channel delivers]
    H --> I[On-call receives and acknowledges]
    I --> J[Assess impact and declare incident if needed]
    J --> K[Open runbook / playbook]
    K --> L[Execute approved action]
    L --> M[Verify service and business recovery]
    M --> N[Close, hand off and retain evidence]
```

### 5.1. Mỗi chặng phải có expected result

| Chặng | Expected result | Evidence |
|---|---|---|
| Fault/event | Tình huống đúng target và thời gian | Experiment/test ID, target, start/stop time |
| Service behavior | Triệu chứng quan sát được xuất hiện | Response/error, resource state hoặc workflow result |
| Telemetry | Metric/log/trace/event được tạo | Query/reference và timestamp |
| Ingestion | Collector/pipeline nhận dữ liệu trong giới hạn | Ingest timestamp, lag, dropped count |
| SLI/rule | SLI thay đổi và rule đánh giá đúng | Dashboard, rule evaluation và alert state |
| Alert manager | Alert có đúng label, severity, group và route | Alert payload/fingerprint |
| Notification | Đúng người/kênh nhận được | Provider delivery record hoặc test receipt |
| Acknowledgement | On-call acknowledge trong target | Page/incident event và actor |
| Response | Runbook/action phù hợp được chọn | Incident timeline, command/change record |
| Recovery | SLI/workflow trở lại guardrail | Before/after metrics và business evidence |
| Closure | Kết quả, gap và follow-up được ghi | Incident/test report và action owners |

### 5.2. Correlation xuyên chuỗi

Dùng test ID hoặc incident ID nhất quán trong event, log, alert annotation và report. Với hệ thống không cho phép custom label, liên kết bằng alert fingerprint, target identity và time window đã xác định. Tránh thêm high-cardinality label vào metric production chỉ để test; có thể dùng log/event metadata hoặc synthetic route riêng.

### 5.3. Đồng bộ thời gian

Ghi timestamp UTC hoặc timestamp có timezone rõ ràng. Phân biệt:

- Fault start time.
- Metric event time.
- Telemetry ingest time.
- Alert evaluation/firing time.
- Notification enqueue/delivery time.
- On-call receipt/acknowledgement time.
- Action start/end time.
- Recovery verified time.

Nếu đồng hồ giữa các hệ thống lệch, ghi clock skew và không tính latency từ timestamp không tương thích.

## 6. Kiểm chứng telemetry trước alert

Alert chỉ tốt khi tín hiệu đầu vào đáng tin.

### 6.1. Kiểm tra metric/SLI semantics

Xác minh:

- Metric đo đúng operation hoặc resource cần theo dõi.
- Denominator và aggregation đúng.
- Error class được phân loại phù hợp.
- Latency dùng percentile/window thích hợp.
- Missing data được xử lý có chủ đích.
- Labels có service, environment, region và version cần thiết.
- Sampling/drop không làm metric bị hiểu sai.
- SLI phản ánh user journey thay vì chỉ process health.

Ví dụ, pod `Ready` không chứng minh checkout hoàn tất thành công. Cần có SLI cho operation hoặc synthetic journey nếu đó là cam kết quan trọng.

### 6.2. Telemetry freshness và completeness

Kiểm tra collector health, scrape interval, ingest lag, dropped samples, log pipeline backlog và trace sampling. Nếu exporter chết, metric có thể biến mất thay vì chuyển thành zero. Alert cho missing telemetry cần được kiểm chứng riêng.

### 6.3. Kiểm tra từ nguồn độc lập

Đối chiếu metric nội bộ với synthetic check, request logs hoặc business completion signal. Nguồn độc lập giúp phát hiện trường hợp ứng dụng tự báo healthy trong khi đường đi từ người dùng bị lỗi.

### 6.4. Kiểm tra dashboard cho người trực

Dashboard cần trả lời nhanh:

- Service/operation nào bị ảnh hưởng?
- Mức độ và thời gian bắt đầu?
- Region/version/tenant scope nào?
- SLI/SLO và error budget burn ra sao?
- Dependency hoặc saturation nào liên quan?
- Alert đang firing, resolved hay thiếu telemetry?
- Runbook và owner ở đâu?

Tránh dashboard chỉ có nhiều biểu đồ nhưng thiếu đơn vị, legend, time range mặc định hoặc link từ alert.

## 7. Kiểm chứng alert rule

### 7.1. Trigger đúng điều kiện

Xác minh rule:

- Dùng metric/label đúng.
- Threshold hoặc burn-rate condition phù hợp SLI/SLO.
- Evaluation interval và pending duration đúng mục tiêu.
- Severity phản ánh tác động và urgency.
- Không firing chỉ vì một spike ngắn nếu policy yêu cầu sustained condition.
- Không bỏ sót lỗi kéo dài do window/aggregation không phù hợp.

### 7.2. Phát hiện nhanh nhưng tránh nhiễu

Alert cần cân bằng detection latency và false positive. Một threshold quá thấp tạo page liên tục; threshold quá cao có thể phát hiện muộn. Kiểm tra trên dữ liệu representative và các pattern bình thường như peak traffic, batch window, deploy hoặc maintenance.

### 7.3. Alert state và lifecycle

Kiểm tra trạng thái pending, firing, resolved, inhibited, silenced và stale. Xác minh alert không bị giữ firing sau khi lỗi hết hoặc tự resolve do telemetry biến mất. Nếu alert tự resolve, cần biết điều kiện resolve và cách người trực xác minh recovery.

### 7.4. Grouping và deduplication

Một failure domain có thể tạo hàng trăm alert từ replica, pod hoặc endpoint. Alert manager cần group/deduplicate để người trực nhận được thông tin hữu ích mà không bị flood.

Kiểm tra:

- Alert cùng incident có được group hợp lý không.
- Hai service độc lập có bị group nhầm không.
- Group key có giữ lại dimension quan trọng như region/service/severity không.
- Repeat notification có đúng interval không.
- Resolved notification có được gửi nếu policy yêu cầu không.
- Inhibition có vô tình che mất alert độc lập quan trọng không.

### 7.5. Silence và maintenance window

Silence phải có owner, lý do, scope và thời điểm hết hạn. Kiểm chứng rằng silence cho một service/region không che alert của service khác. Maintenance window cần kết thúc đúng giờ và có cảnh báo nếu silence tồn tại quá hạn.

Không dùng silence như cách xử lý alert noisy lâu dài mà không có action item sửa rule.

## 8. Kiểm chứng routing, notification và escalation

Một alert firing chỉ có giá trị vận hành nếu nó đến đúng người trong thời gian phù hợp.

### 8.1. Routing matrix

Đối chiếu:

- Service/team owner.
- Severity và urgency.
- Environment/region.
- On-call schedule và timezone.
- Primary và secondary responder.
- Kênh notification: pager, phone, SMS, email hoặc chat theo policy.
- Escalation target và thời gian chờ.
- Vendor escalation nếu dependency bên ngoài.

Alert của production critical không được route vào một channel không có người trực. Alert staging/test cần route tách biệt để không tạo page giả.

### 8.2. Delivery không đồng nghĩa receipt

Notification provider báo `accepted` hoặc `delivered` chưa chắc con người đã nhìn thấy. Nếu mục tiêu là page response, cần xác minh receipt/acknowledgement ở hệ thống paging và actor thực tế.

Kiểm tra:

- Notification được enqueue và gửi thành công.
- Provider không rate limit hoặc suppress.
- On-call schedule có người trực tại thời điểm test.
- Primary responder nhận được page.
- Nếu không acknowledge, secondary/escalation nhận đúng thời điểm.
- Người nhận có thể mở incident link và runbook bằng quyền hiện tại.

### 8.3. Kiểm thử kênh dự phòng

Nếu kênh paging chính lỗi, quy trình có phương án thay thế như phone tree hoặc contact bridge. Kênh dự phòng phải được kiểm tra định kỳ và có danh sách liên hệ được bảo vệ, cập nhật.

### 8.4. Tránh alert test bị hiểu là incident thật

Với test route, dùng test label, test tenant hoặc channel riêng khi không cần kiểm tra người trực như incident thật. Nếu mục tiêu là đo khả năng nhận page thực, thông báo trước cho người tham gia về thời gian và quy trình kết thúc test, nhưng vẫn giữ tính chân thực của thao tác họ cần thực hiện.

## 9. Kiểm chứng hành động của người trực

Người trực cần nhận đủ ngữ cảnh để bắt đầu xử lý, không phải chỉ nhìn một dòng “CPU high”.

### 9.1. Nội dung alert hữu ích

Một alert nên có:

- Tên và mô tả triệu chứng.
- Service/operation/environment/region bị ảnh hưởng.
- Severity và lý do page.
- Metric/SLI, threshold và time window.
- Dashboard/query link với time range phù hợp.
- Runbook/playbook link.
- Owner và escalation path.
- Test/incident correlation reference nếu có.
- Gợi ý bước đầu an toàn, không tự động áp đặt root cause.

Không đưa secret, personal data hoặc payload nhạy cảm vào alert annotation.

### 9.2. Acknowledgement và incident declaration

Định nghĩa thời gian mục tiêu từ page đến acknowledgement. Khi người trực acknowledge, kiểm tra họ có thể:

- Xác nhận alert và scope.
- Đánh giá đây là test, symptom hay incident thật.
- Mở dashboard, logs/traces và runbook.
- Xác định service owner và escalation.
- Tạo incident record nếu severity yêu cầu.
- Ghi timeline và quyết định ban đầu.

Acknowledgement chỉ xác nhận đã nhận trách nhiệm xem xét, không phải xác nhận đã xử lý xong.

### 9.3. Runbook có thể thực hiện

Kiểm tra runbook link mở được bằng role của on-call. Các bước cần có precondition, lệnh/query hoặc dashboard cụ thể, expected result, stop condition, approval và recovery verification. Nếu runbook chỉ nói “kiểm tra service” hoặc link đến tài liệu không có quyền, bài kiểm chứng phải ghi gap.

### 9.4. Quyền và separation of duties

Người trực cần đủ quyền cho thao tác được ủy quyền nhưng không tự động có quyền admin toàn hệ thống. Với action high-impact, kiểm tra approval path, JIT/break-glass, audit và người có thẩm quyền. Không thực hiện failover, sửa dữ liệu hoặc replay diện rộng chỉ vì runbook có một lệnh.

### 9.5. Escalation và handoff

Nếu người trực không xác định được nguyên nhân, không có quyền hoặc impact vượt scope, họ cần biết khi nào gọi service owner, technical lead, data owner, security hoặc incident commander. Kiểm tra cả việc handoff giữa ca trực và việc người nhận có thể truy cập evidence.

## 10. Kiểm chứng hành động và recovery

Hành động khắc phục phải có scope, owner, expected result và stop condition.

### 10.1. Trước hành động

- Xác nhận target resource/environment.
- Kiểm tra trạng thái hiện tại và evidence.
- Đánh giá blast radius và dependency.
- Kiểm tra approval/quyền cần thiết.
- Xác nhận hành động idempotent hoặc có cách xử lý retry.
- Ghi state/metrics trước thay đổi.
- Xác định cách dừng, rollback hoặc compensation.

### 10.2. Sau hành động

- Kiểm tra resource state và application health.
- Xác minh SLI/error rate/latency/completion.
- Kiểm tra downstream dependency và capacity.
- Kiểm tra queue/backlog, retry và DLQ.
- Xác minh business invariant và transaction state nếu có.
- Quan sát đủ cửa sổ để phát hiện lỗi tái xuất hiện.
- Ghi command/change reference, actor, timestamp và result.

### 10.3. Recovery criteria

Không đóng bài test khi chỉ có một pod `Ready` hoặc alert đã resolved. Tiêu chí nên bao gồm:

- Triệu chứng ban đầu đã dừng.
- SLI liên quan trở lại guardrail.
- Telemetry pipeline healthy và dữ liệu mới đã đến.
- Critical workflow hoàn tất thành công.
- Backlog/data reconciliation đạt hoặc có owner/deadline rõ.
- Không có side effect mới hoặc alert khác bị che.
- Incident/test record có evidence và follow-up.

## 11. Đo thời gian của từng chặng

Thời gian end-to-end giúp tìm điểm nghẽn trong hệ thống cảnh báo và phản ứng.

Các khoảng đo:

- **Detection latency:** fault start → metric/SLI phản ánh.
- **Ingestion latency:** telemetry event → data available for evaluation.
- **Alert evaluation latency:** condition met → alert firing.
- **Notification latency:** alert firing → notification delivery.
- **Human acknowledgement latency:** notification receipt → acknowledgement.
- **Triage latency:** acknowledgement → impact/owner xác định.
- **Mitigation latency:** decision → action completed.
- **Recovery verification latency:** action completed → recovery evidence đạt.
- **End-to-end response time:** fault start → service/workflow recovery verified.

Không gộp mọi khoảng thành MTTR mà không giữ các thành phần. Nếu detection nhanh nhưng page chậm, cần sửa notification path; nếu page nhanh nhưng triage lâu, cần cải thiện alert context/runbook hoặc ownership.

## 12. Kịch bản kiểm thử end-to-end

Một bộ kịch bản nên bao phủ cả lỗi kỹ thuật, lỗi telemetry và lỗi quy trình con người.

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| E2E-01 | Error rate của operation test tăng vượt ngưỡng | SLI đổi, alert firing đúng severity và route đúng team |
| E2E-02 | Dependency timeout trong staging | Trace/log chỉ ra dependency, alert có dashboard/runbook phù hợp |
| E2E-03 | Worker ngừng xử lý queue | Oldest age/lag tăng, page đến owner, runbook hỗ trợ recovery |
| E2E-04 | Telemetry collector ngừng gửi | Missing-data/telemetry-health alert firing, không báo service healthy |
| E2E-05 | Notification primary channel lỗi | Retry/escalation hoặc fallback channel hoạt động |
| E2E-06 | Primary on-call không acknowledge | Secondary/escalation được gọi theo thời gian cấu hình |
| E2E-07 | Alert bị group/deduplicate | Một incident hữu ích được tạo, không flood hoặc che alert độc lập |
| E2E-08 | Silence/maintenance window hết hạn | Alert được gửi lại khi điều kiện còn tồn tại |
| E2E-09 | Runbook link hoặc permission sai | Gap được phát hiện, owner và remediation được ghi |
| E2E-10 | Hành động remediation bị từ chối do thiếu approval | Automation/operator dừng an toàn và escalation đúng |
| E2E-11 | Mitigation thành công nhưng backlog còn | Không đóng recovery trước khi backlog được xử lý/phân loại |
| E2E-12 | Metric phục hồi nhưng business transaction còn unknown | Incident/test vẫn mở phần data reconciliation |
| E2E-13 | Alert firing do test nhưng route nhầm production | Bài test fail; sửa routing và lặp lại kiểm chứng |
| E2E-14 | Alert flap quanh threshold | Grouping/pending policy tránh page lặp không cần thiết |

### 12.1. Kiểm thử alert mất telemetry

Đây là trường hợp dễ bị bỏ sót. Nếu exporter hoặc collector chết, metric có thể ngừng cập nhật. Alert rule chỉ kiểm tra giá trị metric có thể không firing khi dữ liệu biến mất. Cần có heartbeat, `up`/scrape health hoặc telemetry freshness signal độc lập để phát hiện pipeline bị đứt.

### 12.2. Kiểm thử người không acknowledge

Không chỉ xác minh page đến primary. Tạo tình huống test không acknowledge trong cửa sổ đã thống nhất để kiểm tra secondary escalation. Dùng người tham gia được chỉ định và channel test/diễn tập; kết thúc test phải xác nhận escalation dừng và không còn page lặp.

### 12.3. Kiểm thử alert resolved

Sau khi dừng lỗi, xác minh rule chuyển resolved theo logic mong muốn, notification resolved có được gửi nếu policy cần, và người trực không nhầm alert resolved với business recovery đã hoàn tất.

## 13. Thiết kế test case và expected evidence

Mỗi test case nên có contract để có thể lặp lại và so sánh giữa các lần.

### 13.1. Trường thông tin

| Trường | Nội dung |
|---|---|
| Test ID | Định danh duy nhất |
| Objective | Đường đi hoặc control cần kiểm chứng |
| Scenario | Lỗi/symptom được tạo |
| Environment/scope | Service, region, tenant, resource và version |
| Preconditions | Owner, approval, telemetry, test route và safety check |
| Injection method | Cách tạo lỗi/sự kiện và cách dừng |
| Expected telemetry | Metric/log/trace/event cần xuất hiện |
| Expected alert | Rule, severity, labels và timing |
| Expected route | Team, on-call và escalation path |
| Expected human action | Acknowledge, triage, runbook và decision |
| Recovery criteria | SLI/business evidence để kết thúc |
| Stop conditions | Điều kiện abort |
| Evidence references | Query, event, page, incident và action record |
| Result | Pass/fail/blocked và gap |

### 13.2. Pass/fail criteria

Định nghĩa trước ngưỡng pass. Ví dụ:

- Metric được cập nhật trong một khoảng thời gian xác định.
- Alert firing trong detection budget.
- Notification đến đúng on-call trong delivery budget.
- Escalation xảy ra khi primary không acknowledge.
- Runbook mở được và thao tác test hoàn thành trong scope.
- Recovery SLI đạt trong observation window.

Không thay expected result sau khi test chỉ để biến một lần fail thành pass. Nếu ngưỡng không khả thi, ghi kết quả, phân tích và phê duyệt thay đổi mục tiêu riêng.

## 14. Evidence và báo cáo kết quả

Một bài kiểm chứng có giá trị khi người khác có thể xem lại chuỗi và tái tạo kết luận.

### 14.1. Evidence register

Thu thập tối thiểu:

- Test/change ID và người điều phối.
- Fault injection start/stop và target scope.
- Metric/SLI snapshot trước, trong và sau test.
- Telemetry event/log/trace reference.
- Alert evaluation/firing/resolved event.
- Alert payload/fingerprint và routing labels.
- Notification provider delivery/receipt.
- On-call acknowledgement và escalation event.
- Incident timeline, decision và runbook version.
- Action/change execution record.
- Recovery metric/business validation.
- Stop/abort event và side effect nếu có.

### 14.2. Provenance và bảo vệ dữ liệu

Ghi nguồn, query, filter, time range, actor, collected_at và limitation. Mask token, personal data và business payload. Lưu link có RBAC thay vì đưa raw evidence vào chat hoặc tài liệu phổ biến.

### 14.3. Báo cáo gap theo chặng

Phân loại gap:

- **Detection gap:** fault không tạo được telemetry/SLI phù hợp.
- **Evaluation gap:** metric có nhưng alert rule không phát hiện đúng.
- **Routing gap:** alert firing nhưng route sai hoặc bị suppress.
- **Delivery gap:** notification không đến người nhận.
- **Response gap:** người trực không acknowledge/triage hoặc không có quyền.
- **Execution gap:** runbook không thực hiện được hoặc action không an toàn.
- **Recovery gap:** không chứng minh được SLI/workflow/data phục hồi.
- **Evidence gap:** thiếu timestamp, query, correlation hoặc audit.
- **Ownership gap:** không có team/người chịu trách nhiệm.

Mỗi gap cần severity, impact, owner, due date, mitigation tạm thời và cách retest.

## 15. Ví dụ thực hành: queue worker ngừng xử lý

Một worker test bị pause trong staging. Queue tiếp tục nhận message, processing rate giảm về 0 và oldest message age tăng.

### 15.1. Expected chain

1. Broker và worker metrics ghi nhận arrival rate lớn hơn processing rate.
2. Queue oldest age vượt ngưỡng alert đã định.
3. Alert firing với service, consumer group, environment và severity đúng.
4. Alert manager group các partition liên quan nhưng không che alert độc lập.
5. Notification đến `messaging-oncall` hoặc test responder được chỉ định.
6. Người trực acknowledge, mở dashboard và runbook queue consumer.
7. Người trực xác minh worker state, backlog, DLQ và downstream health.
8. Trong staging, thực hiện resume/restart theo runbook test.
9. Processing rate phục hồi và backlog drain theo dự kiến.
10. Business completion/synthetic workflow đạt, alert resolved và evidence được lưu.

### 15.2. Những gì cần kiểm tra

- Alert có dùng oldest age hay chỉ queue depth?
- Telemetry có tiếp tục cập nhật khi worker không hoạt động không?
- Có route nhầm sang production on-call không?
- Runbook có chỉ rõ consumer group/partition và stop condition không?
- Có nguy cơ replay duplicate khi worker resume không?
- Backlog có được drain trước deadline không?
- Người trực có xác minh downstream correctness không?

## 16. Ví dụ thực hành: lỗi checkout qua dependency

Trong test environment, payment dependency được cấu hình trả timeout cho một tỷ lệ request. Mục tiêu là xác minh alert dựa trên user-facing SLI và hành động của người trực.

Expected chain:

1. Synthetic checkout hoặc test traffic tạo request có correlation ID.
2. Checkout API ghi nhận timeout/error ở operation tương ứng.
3. SLI success rate/latency thay đổi theo đúng window.
4. Alert firing theo severity đã định; payload có operation, region và dashboard link.
5. Page đến payment/checkout on-call.
6. Người trực kiểm tra trace và xác định dependency timeout là giả thuyết có bằng chứng.
7. Người trực mở playbook, đánh giá scope và chọn degraded mode hoặc disable test feature theo quyền.
8. Test fault được dừng, dependency trả bình thường.
9. SLI phục hồi và test transaction được đối chiếu.
10. Báo cáo ghi rõ đây là injected fault, không phải vendor outage thật.

Không gửi payment thật hoặc tạo giao dịch tài chính thật để diễn tập nếu chưa có môi trường/provider test được phê duyệt.

## 17. Bàn giao và vận hành sau bài test

Sau khi test kết thúc:

- Xác nhận fault injection đã dừng và tài nguyên trở về trạng thái mong muốn.
- Xác nhận test alert/silence/feature flag được dọn đúng cách.
- Kiểm tra notification/escalation không còn lặp.
- Đóng test incident với nhãn rõ ràng.
- Ghi lại gap và remediation owner/deadline.
- Cập nhật runbook/alert metadata qua change process.
- Lên lịch retest cho gap đã sửa.
- Chuyển thông tin cho ca trực tiếp theo nếu còn tác động.

Không xóa evidence chỉ vì test đã kết thúc. Giữ reference theo retention policy để ORR và post-incident review có thể kiểm tra.

## 18. Mẫu end-to-end test plan

```yaml
e2e_validation:
  test_id: E2E-QUEUE-001
  objective: "Verify queue failure to on-call action and recovery"
  owner: reliability-operations
  service: notification-worker
  environment: staging
  scope:
    consumer_group: notification-worker-test
    partitions: ["[test partition]"]
    max_duration: "[approved duration]"
  safety:
    change_reference: "[test/change ID]"
    stop_owner: "[authorized test lead]"
    max_affected_messages: "[bounded count]"
    production_traffic_allowed: false
    abort_if: ["unexpected tenant impact", "dependency saturation", "real incident"]
  injection:
    method: "pause designated test consumer"
    expected_symptom: "oldest message age increases"
  expected_chain:
    telemetry: "queue age and processing rate updated"
    alert: "QUEUE-OLDEST-AGE fires at expected severity"
    route: "messaging-oncall test route"
    acknowledgement: "within approved response target"
    runbook: "[queue consumer runbook reference]"
    action: "resume consumer within test scope"
    recovery: "processing rate restored and backlog drains"
  evidence:
    - "[metrics/query reference]"
    - "[alert fingerprint and state events]"
    - "[notification receipt and acknowledgement]"
    - "[runbook/action record]"
    - "[recovery validation]"
  result:
    status: pending
    gaps: []
```

Đây là mẫu minh họa. Thay scope, target, timeout, alert ID và runbook bằng cấu hình đã được phê duyệt của môi trường thực tế. Không để placeholder hoặc test route trở thành cấu hình production mặc định.

## 19. Mẫu kết quả kiểm chứng

| Chặng | Expected | Actual | Evidence | Result |
|---|---|---|---|---|
| Fault injection | Target lỗi đúng scope | [ghi nhận] | [test event] | Pass/Fail |
| Telemetry | Metric/log xuất hiện đúng hạn | [ghi nhận] | [query] | Pass/Fail |
| Alert | Đúng rule/severity | [ghi nhận] | [alert event] | Pass/Fail |
| Routing | Đúng team/on-call | [ghi nhận] | [route record] | Pass/Fail |
| Delivery | Notification đến đúng kênh | [ghi nhận] | [delivery receipt] | Pass/Fail |
| Acknowledgement | Người trực nhận và acknowledge | [ghi nhận] | [page event] | Pass/Fail |
| Triage | Scope/runbook được xác định | [ghi nhận] | [incident timeline] | Pass/Fail |
| Action | Thao tác đúng quyền và scope | [ghi nhận] | [change/action record] | Pass/Fail |
| Recovery | SLI/workflow đạt | [ghi nhận] | [before/after evidence] | Pass/Fail |
| Closure | Evidence/gap/owner đầy đủ | [ghi nhận] | [test report] | Pass/Fail |

Kết quả tổng thể nên phân biệt `PASS`, `FAIL`, `BLOCKED` và `NOT_TESTED`. `BLOCKED` có nghĩa bài test không thể tiếp tục do precondition hoặc safety gate; không được tính như pass. `NOT_TESTED` cần ghi lý do và rủi ro còn lại.

## 20. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ test alert rule | Không phát hiện lỗi pipeline, route hoặc người trực | Kiểm chứng toàn chuỗi tới recovery |
| Chỉ test notification provider | Không biết alert có đúng symptom hay không | Gắn test ID và xác minh từ fault tới alert |
| Không có test scope | Tạo tác động ngoài dự kiến | Target cụ thể, giới hạn và stop conditions |
| Test alert gửi nhầm production page | Gây incident giả và alert fatigue | Test route/label riêng hoặc thông báo diễn tập có kiểm soát |
| Không kiểm tra telemetry freshness | Metric cũ hoặc missing data bị hiểu là healthy | Theo dõi ingest lag và collector heartbeat |
| Alert thiếu context/runbook | Người trực mất thời gian triage | Thêm scope, SLI, dashboard, owner và runbook link |
| Không kiểm tra escalation | Primary không phản hồi nhưng không ai tiếp nhận | Diễn tập non-ack và secondary route |
| Silence không được dọn | Alert thật bị suppress sau test | Owner, expiry và cleanup verification |
| Acknowledge bị coi là recovery | Incident đóng khi lỗi vẫn tồn tại | Kiểm tra action và recovery criteria riêng |
| Chỉ nhìn pod health | User workflow vẫn có thể lỗi | Xác minh SLI và business transaction |
| Không lưu evidence | Không thể chứng minh ORR hoặc tìm gap | Evidence register, timestamps và references |
| Không retest sau sửa | Không biết remediation có hiệu quả không | Gắn retest với action item và owner |

## 21. Checklist ORR cho end-to-end validation

Reviewer cần xác nhận:

1. Có kịch bản lỗi đại diện cho failure mode và critical user journey.
2. Test scope, owner, approval, safety guardrail và abort criteria được xác định.
3. Có thể liên kết test event, telemetry, alert, notification và incident bằng correlation/evidence.
4. Metric/SLI có semantics, denominator, window và label đúng.
5. Telemetry freshness, completeness, sampling và collector health được kiểm tra.
6. Alert rule có threshold, pending duration, severity và resolve behavior phù hợp.
7. Grouping, deduplication, inhibition, silence và maintenance window được kiểm thử.
8. Routing đến đúng service owner/on-call theo severity và environment.
9. Notification delivery, receipt, acknowledgement và escalation được chứng minh.
10. Alert có context, dashboard, runbook/playbook và owner link.
11. Người trực có quyền cần thiết, biết stop condition và escalation authority.
12. Hành động được thực hiện trong scope, có approval/audit và cách phục hồi.
13. Recovery được xác minh bằng SLI, business workflow, data và backlog.
14. Có đo detection, ingestion, evaluation, delivery, acknowledgement, mitigation và recovery latency.
15. Evidence register có source, query, timestamp, actor, limitation và RBAC.
16. Test alert/silence/feature flag được dọn; action item có owner/deadline và retest.
17. Đã kiểm tra ít nhất một tình huống telemetry gap hoặc notification/escalation failure.

Các thiếu sót có thể chặn phát hành gồm: lỗi critical không tạo alert; alert không đến đúng người; không có escalation khi on-call không phản hồi; runbook không truy cập được hoặc không an toàn; người trực không có quyền/không biết người phê duyệt; không thể chứng minh recovery; hoặc bài test không có safety/abort control. Ngoại lệ cần người chấp nhận rủi ro đúng thẩm quyền, biện pháp giảm thiểu và thời hạn.

## 22. Tiêu chí hoàn thành

Đường đi từ lỗi tới hành động của người trực được kiểm chứng khi nhóm có thể trình bày:

- Lỗi được tạo hoặc mô phỏng ở đâu, với phạm vi và safety control nào?
- Telemetry nào phản ánh triệu chứng và dữ liệu có đủ mới/đủ đại diện không?
- SLI/alert rule nào phát hiện, firing sau bao lâu và vì sao severity phù hợp?
- Alert được group, route và gửi đến ai?
- Người trực nhận, acknowledge và mở đúng dashboard/runbook như thế nào?
- Quyết định và thao tác nào được thực hiện, bởi ai, theo quyền nào?
- Tín hiệu nào chứng minh service và business workflow phục hồi?
- Các chặng có timestamp/evidence đủ để đo latency và tái dựng không?
- Gap nào còn lại, owner/deadline là gì và khi nào retest?

Kiểm chứng end-to-end biến các thành phần monitoring, alerting, paging và runbook thành một năng lực phản ứng có thể chứng minh. Khi lỗi được phát hiện đúng, cảnh báo đến đúng người, người trực có hướng dẫn và quyền phù hợp, hành động được kiểm soát và recovery được xác minh bằng SLI cùng bằng chứng nghiệp vụ, nhóm có cơ sở vững chắc để xác nhận mức sẵn sàng vận hành trước khi đưa dịch vụ vào production.
