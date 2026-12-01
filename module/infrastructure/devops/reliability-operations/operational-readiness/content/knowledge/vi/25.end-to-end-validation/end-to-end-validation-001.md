# Xây dựng kế hoạch kiểm chứng theo tiêu chí và mức rủi ro

Một dịch vụ có thể vượt qua unit test và integration test nhưng vẫn chưa sẵn sàng production. Người dùng có thể không hoàn tất được một hành trình nghiệp vụ xuyên nhiều service; alert có thể không tới đúng người; backup có thể chạy nhưng restore không đạt RTO; hoặc một dependency suy giảm làm queue tăng đến mức vượt deadline. Nếu chỉ kiểm tra theo danh sách test có sẵn mà không gắn với rủi ro và tiêu chí chấp nhận, đội ngũ khó biết đã kiểm chứng đủ điều kiện vận hành hay chưa.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, mục tiêu là đánh giá mức sẵn sàng vận hành của dịch vụ trước khi đưa vào production, từ quyền sở hữu, SLI/SLO và năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố. Kế hoạch kiểm chứng tổng thể cần biến các kỳ vọng đó thành tiêu chí có thể quan sát, test có phạm vi, bằng chứng truy xuất được và quyết định go/no-go có người chịu trách nhiệm.

Bài học này hướng dẫn cách xây dựng kế hoạch kiểm chứng theo tiêu chí và mức rủi ro: xác định mục tiêu/phạm vi, phân tích rủi ro, xây dựng acceptance criteria, liên kết yêu cầu với test và evidence, chọn phương pháp kiểm chứng, chuẩn bị môi trường/dữ liệu, ưu tiên theo mức độ rủi ro, tổ chức thực thi, xử lý defect và ngoại lệ, đánh giá residual risk, rồi đưa kết quả vào Operational Readiness Review (ORR).

## 1. Mục tiêu của kế hoạch kiểm chứng

Kế hoạch kiểm chứng (validation plan) mô tả cách tổ chức chứng minh một dịch vụ đáp ứng các điều kiện cần thiết để triển khai và bàn giao vận hành. Nó kết nối yêu cầu, rủi ro, tiêu chí chấp nhận, phương pháp test, người thực hiện và bằng chứng.

Một kế hoạch tốt trả lời:

- Dịch vụ hoặc thay đổi nào đang được đánh giá?
- Các hành trình nghiệp vụ và điều kiện vận hành quan trọng là gì?
- Điều gì có thể gây tác động lớn nếu không hoạt động đúng?
- Mỗi rủi ro được giảm thiểu hoặc phát hiện bằng kiểm soát nào?
- Tiêu chí nào phải đạt trước production?
- Phương pháp nào đủ sức kiểm tra từng tiêu chí?
- Môi trường, dữ liệu, quyền và dependency nào cần chuẩn bị?
- Ai thực hiện, ai review và ai quyết định chấp nhận kết quả?
- Bằng chứng được lưu ở đâu và truy xuất bằng cách nào?
- Điều kiện nào khiến kế hoạch dừng, chạy lại hoặc yêu cầu go/no-go review?

### Phân biệt verification và validation

- **Verification:** kiểm tra sản phẩm hoặc thành phần có được xây dựng đúng theo đặc tả hay không. Ví dụ: API trả schema đúng, policy được áp dụng, migration tạo đúng index.
- **Validation:** kiểm tra giải pháp có đáp ứng nhu cầu và điều kiện sử dụng thực tế hay không. Ví dụ: người dùng hoàn tất giao dịch trong thời gian mục tiêu, dịch vụ duy trì SLO và đội trực có thể phục hồi khi dependency lỗi.

Hai hoạt động bổ sung cho nhau. Một cấu hình có thể đúng cú pháp nhưng không đáp ứng capacity; một test component có thể pass nhưng luồng end-to-end vẫn thất bại do timeout giữa các service.

### Validation không chỉ là kiểm thử phần mềm

Phạm vi readiness còn bao gồm:

- Con người và quyền sở hữu.
- Monitoring, alert và telemetry.
- Runbook, escalation và on-call.
- Capacity, dependency và quota.
- Backup, restore và disaster recovery.
- Security, access và audit.
- Release, rollback và change control.
- Support, vendor và quy trình giao tiếp.

Kế hoạch cần kiểm chứng cả khả năng vận hành, không chỉ hành vi của code.

## 2. Xác định đối tượng và phạm vi kiểm chứng

Trước khi chọn test, hãy xác định rõ đối tượng cần chứng minh và ranh giới của kế hoạch. Phạm vi quá rộng làm kế hoạch không thể hoàn tất; phạm vi quá hẹp bỏ sót dependency hoặc hành trình quan trọng.

### Thông tin đầu vào

- Tên dịch vụ, owner và business capability.
- Kiến trúc và dependency graph.
- User journey hoặc business transaction chính.
- API/event contract và data flow.
- SLI/SLO và error budget.
- Risk register và yêu cầu bảo mật.
- Capacity model, traffic forecast và quota.
- Deployment topology, region và failure domain.
- Runbook, alert, on-call và escalation.
- Backup/restore, RTO/RPO và recovery procedure.
- Release/change record và các thay đổi gần đây.
- Vendor SLA, support plan và maintenance notice.

### Xác định scope

Ghi rõ:

- Service, component và phiên bản được đánh giá.
- Environment, region, cluster, tenant hoặc account.
- Các hành trình nghiệp vụ nằm trong phạm vi.
- Dependency nội bộ và bên ngoài.
- Những loại test được thực hiện.
- Những điều kiện không thể kiểm chứng trong kế hoạch này.
- Assumption và limitation.
- Thời gian bắt đầu/kết thúc và mốc quyết định.

Không dùng cụm “test toàn bộ hệ thống” nếu không liệt kê được thành phần, luồng và điều kiện cụ thể.

### In-scope và out-of-scope

| Phạm vi | Ví dụ |
|---|---|
| In-scope | Tạo đơn, thanh toán, ghi dữ liệu, publish event, xử lý async, alert và rollback |
| In-scope | SLO latency/availability, peak capacity và dependency failure |
| In-scope | Quyền production, runbook, on-call và support escalation |
| Out-of-scope có lý do | Tích hợp với vendor chưa có sandbox hoặc chưa được phép test |
| Out-of-scope có lý do | Disaster recovery toàn vùng nếu exercise được lên lịch riêng |
| Out-of-scope có lý do | Hành trình không được phát hành trong release hiện tại |

Mỗi out-of-scope cần ghi rủi ro còn lại, biện pháp thay thế và người chấp nhận. Không dùng out-of-scope để che một kiểm soát critical chưa được thực hiện.

## 3. Xây dựng risk assessment làm cơ sở ưu tiên

Risk-based validation dành nhiều công sức hơn cho các tình huống có khả năng xảy ra hoặc gây tác động lớn. Nó cũng giúp giải thích vì sao một test được chạy sâu, một test được lấy mẫu hoặc một hạng mục được hoãn có kiểm soát.

### Xác định rủi ro

Đặt câu hỏi:

- Điều gì có thể thất bại?
- Thành phần, dữ liệu hoặc hành trình nào bị ảnh hưởng?
- Điều kiện kích hoạt là gì?
- Hậu quả tới người dùng, doanh thu, dữ liệu, bảo mật hoặc nghĩa vụ vận hành?
- Khả năng phát hiện trước khi tác động xảy ra?
- Có kiểm soát phòng ngừa hoặc giảm thiểu nào?
- Thời gian phục hồi và blast radius có thể là bao nhiêu?

### Nhóm rủi ro phổ biến

- Functional: giao dịch sai, dữ liệu sai, workflow không hoàn tất.
- Availability: service hoặc dependency không truy cập được.
- Performance/capacity: latency, saturation, quota hoặc queue backlog.
- Resilience: mất node, zone, dependency hoặc network path.
- Data: mất, trùng, sai thứ tự hoặc không nhất quán dữ liệu.
- Security: quyền quá rộng, secret lộ, audit thiếu hoặc policy bypass.
- Change/release: rollout lỗi, migration không tương thích, rollback không khả thi.
- Observability: thiếu metric/log/trace, alert không phát hoặc sai routing.
- Operational: owner không rõ, runbook sai, on-call thiếu năng lực.
- Vendor/support: SLA, quota, escalation hoặc maintenance không đáp ứng.

### Chấm điểm rủi ro

Tổ chức có thể đánh giá likelihood và impact theo thang định tính hoặc định lượng. Ví dụ:

| Mức | Likelihood | Impact |
|---|---|---|
| 1 - Thấp | Hiếm gặp, có nhiều kiểm soát hiệu quả | Tác động nhỏ, dễ khôi phục |
| 2 - Trung bình | Có thể xảy ra trong điều kiện xác định | Ảnh hưởng một chức năng hoặc nhóm nhỏ |
| 3 - Cao | Đã xảy ra hoặc có điều kiện dễ tái diễn | Ảnh hưởng nghiệp vụ critical, SLO hoặc nhiều nhóm |
| 4 - Rất cao | Khả năng xảy ra thường xuyên hoặc kiểm soát yếu | Mất dữ liệu, security impact lớn hoặc outage nghiêm trọng |

Có thể dùng Risk Score = Likelihood × Impact để sắp xếp tương đối. Điểm số không thay thế judgement: một rủi ro bảo mật hoặc mất dữ liệu nghiêm trọng có thể cần ưu tiên cao dù likelihood thấp.

### Ghi residual risk

Sau khi có kiểm soát, đánh giá rủi ro còn lại:

- Control nào đã được triển khai?
- Control đã được test bằng cách nào?
- Bằng chứng cho thấy mức rủi ro giảm ra sao?
- Điều gì vẫn chưa được giải quyết?
- Ai có thẩm quyền chấp nhận residual risk?
- Chấp nhận trong bao lâu và khi nào review lại?

Không ghi risk là “low” chỉ vì đã tạo một ticket khắc phục. Cần xem trạng thái thực tế và bằng chứng kiểm soát.

## 4. Chuyển rủi ro thành validation criteria

Mỗi rủi ro quan trọng cần có tiêu chí chấp nhận đủ rõ để người khác có thể xác định pass/fail mà không phải suy đoán.

### Cấu trúc tiêu chí

Một criterion nên có:

- ID ổn định.
- Yêu cầu hoặc rủi ro được bao phủ.
- Điều kiện và phạm vi áp dụng.
- Kết quả mong đợi.
- Ngưỡng hoặc rule pass/fail.
- Phương pháp kiểm chứng.
- Nguồn evidence.
- Người chịu trách nhiệm và reviewer.

### Viết tiêu chí đo được

| Tiêu chí mơ hồ | Tiêu chí có thể kiểm chứng |
|---|---|
| Service phải nhanh | p95 của create-order dưới 800 ms ở workload đã xác định |
| Queue không được tồn nhiều | 99% message critical hoàn tất trong 2 phút và oldest age không vượt deadline |
| Backup phải tốt | Restore exercise chứng minh dữ liệu hợp lệ và đạt RTO/RPO đã phê duyệt |
| Alert phải hoạt động | Alert simulation tạo page tới primary, escalation tới secondary và có runbook link |
| Rollback phải an toàn | Rollback rehearsal khôi phục phiên bản ổn định và xác minh business transaction |
| Quyền phải an toàn | Role test chứng minh principal chỉ thực hiện được thao tác trong scope được cấp |

Các ngưỡng số trong ví dụ chỉ minh họa. Mục tiêu chính thức phải lấy từ SLO, yêu cầu nghiệp vụ, risk appetite và capacity model đã được phê duyệt.

### Điều kiện và giới hạn đo

Một criterion về performance cần ghi:

- Workload profile và concurrency.
- Payload, dataset và test duration.
- Region/network path.
- Phiên bản ứng dụng và dependency.
- Metric aggregation và percentile.
- Warm-up, steady state và cooldown.

Một criterion về recovery cần ghi:

- Failure scenario.
- Mốc bắt đầu tính thời gian.
- Định nghĩa recovered.
- Dữ liệu và transaction được kiểm tra.
- Điều kiện dừng và quyền thực hiện.

Không so sánh kết quả test nếu điều kiện đo khác nhau mà không giải thích.

## 5. Liên kết requirement, risk, test và evidence

Traceability matrix cho biết mỗi yêu cầu hoặc rủi ro được kiểm chứng ở đâu và có bằng chứng nào. Đây là cơ sở để nhận diện coverage gap trước ORR.

### Ma trận traceability

| Requirement/Risk ID | Criterion ID | Test ID | Kết quả | Evidence | Owner |
|---|---|---|---|---|---|
| R-AV-01 | AC-AV-01 | TC-E2E-01 | Pass/Fail | Link report | Service owner |
| R-PERF-02 | AC-PERF-02 | TC-LOAD-04 | Pass/Fail | Load result | Performance owner |
| R-REC-01 | AC-REC-01 | TC-DR-02 | Pass/Fail | Restore report | Recovery owner |
| R-OBS-03 | AC-OBS-03 | TC-ALERT-05 | Pass/Fail | Page event | SRE |
| R-SEC-04 | AC-SEC-04 | TC-IAM-03 | Pass/Fail | Access test | Security owner |

Ma trận thực tế cần liên kết tới record thật trong test management, issue tracker, CI/CD hoặc evidence repository. Không dùng trạng thái minh họa như kết quả đã chạy.

### Coverage theo nhiều chiều

- Requirement coverage: yêu cầu có criterion và test tương ứng.
- Risk coverage: rủi ro có control và phương pháp xác minh.
- Journey coverage: hành trình critical đã được chạy end-to-end.
- Component/dependency coverage: thành phần quan trọng đã được kiểm tra.
- Failure-mode coverage: các tình huống lỗi có kiểm soát đã được thử.
- Operational coverage: alert, runbook, access, on-call và recovery đã được xác minh.

Tỷ lệ coverage cao không tự động chứng minh readiness. Một test có thể được đánh dấu pass nhưng không đại diện cho rủi ro thực tế hoặc evidence không đủ tin cậy.

### Xác định test gap

Mỗi rủi ro chưa có test cần một trong các quyết định:

- Bổ sung test trước khi go/no-go.
- Dùng bằng chứng thay thế đã được chấp nhận.
- Giới hạn phạm vi rollout để giảm tác động.
- Chấp nhận residual risk bởi người có thẩm quyền, có hạn review.
- Hoãn release nếu rủi ro vượt ngưỡng.

Không để trống test mapping mà không có quyết định.

## 6. Chọn phương pháp kiểm chứng theo rủi ro

Không phải mọi rủi ro đều được kiểm tra bằng cùng một loại test. Chọn phương pháp phù hợp với điều cần chứng minh và mức tác động có thể gây ra.

### Functional và end-to-end test

Kiểm tra hành trình nghiệp vụ từ điểm bắt đầu tới kết quả cuối:

- Tạo và cập nhật giao dịch.
- Authentication và authorization.
- Gọi dependency và xử lý response.
- Publish/consume message.
- Idempotency, duplicate và ordering.
- Kết quả dữ liệu và side effect.

### Integration/contract test

Kiểm tra schema, API, protocol, compatibility, timeout, error mapping và version contract giữa các thành phần. Contract test hữu ích để phát hiện breaking change trước khi chạy full E2E.

### Performance/capacity test

Kiểm tra baseline, peak, burst, soak, saturation, queue growth và drain time. Cần tuân thủ giới hạn vendor và tránh tạo tải production không được phê duyệt.

### Resilience/failure test

Kiểm tra dependency timeout, node/zone loss, network interruption, retry storm, circuit breaker, failover và degraded mode. Chọn môi trường và blast radius phù hợp; không thực hiện fault injection nguy hiểm nếu chưa có approval.

### Recovery test

Kiểm chứng backup, restore, replication, failover, failback, reconciliation và RTO/RPO. Một backup job thành công không thay thế restore exercise.

### Security/access test

Kiểm tra least privilege, role boundary, secret handling, audit event, encryption, network policy và security control quan trọng.

### Operational readiness test

Kiểm tra alert routing, on-call acknowledgement, escalation, runbook walkthrough, handoff, support contact, dashboard drill-down và PIR/action workflow khi phù hợp.

### Evidence review

Một số tiêu chí có thể được xác minh bằng hồ sơ đã có như vendor certificate, audit report, contract hoặc test report trước đó. Cần xác định nguồn, thời hạn, phạm vi và tính phù hợp của bằng chứng; không mặc định tài liệu cũ còn hiệu lực.

## 7. Xây dựng test strategy theo các lớp

Test strategy mô tả lớp kiểm chứng và cách chúng bổ trợ nhau. Nên phát hiện lỗi sớm ở lớp phù hợp, sau đó dành E2E và exercise cho hành trình/rủi ro cần kiểm tra trong bối cảnh thực tế.

### Các lớp kiểm chứng

1. Static/configuration checks: schema, policy, IaC, secret reference và metadata.
2. Unit/component tests: logic trong phạm vi thành phần.
3. Contract/integration tests: giao tiếp giữa service và dependency.
4. System/E2E tests: hành trình nghiệp vụ xuyên các thành phần.
5. Non-functional tests: performance, capacity, resilience và security.
6. Operational exercises: alert, runbook, rollback, restore và on-call.
7. Production verification: canary, synthetic và SLI monitoring sau rollout.

Không cần chạy mọi test ở mọi tầng cho mọi release. Thay đổi nhỏ có thể dùng regression set phù hợp; thay đổi kiến trúc hoặc data migration cần phạm vi sâu hơn.

### Chọn E2E journey

Ưu tiên hành trình:

- Tạo ra giá trị nghiệp vụ chính.
- Đi qua nhiều dependency.
- Có side effect hoặc thay đổi dữ liệu khó đảo ngược.
- Có deadline/SLO rõ.
- Đã từng gây incident hoặc có risk score cao.
- Được sử dụng nhiều hoặc ảnh hưởng blast radius lớn.

Mỗi journey cần có dữ liệu đầu vào, precondition, các bước, expected result, side effect và cách xác minh trạng thái cuối.

### Tránh phụ thuộc quá mức vào một lớp test

Full E2E có thể chậm, flaky và khó xác định nguyên nhân. Unit/integration test nhanh nhưng không chứng minh toàn bộ đường đi. Operational exercise chứng minh quy trình và con người nhưng không thay thế kiểm tra correctness của code. Dùng kết hợp theo mục tiêu.

## 8. Xác định môi trường và dữ liệu kiểm chứng

Kết quả test chỉ có ý nghĩa khi môi trường đủ gần với điều kiện cần chứng minh hoặc giới hạn khác biệt đã được hiểu rõ.

### Environment parity

So sánh:

- Runtime và platform version.
- Network, DNS, TLS và routing.
- IAM, secret và permission model.
- Database engine, schema và index.
- Broker, queue, partition và consumer configuration.
- Feature flag và runtime config.
- Observability agent, exporter và alert rules.
- Resource limit, quota và autoscaling.

Ghi rõ khác biệt giữa staging và production. Không suy ra capacity production từ staging nhỏ hơn nếu không có mô hình hiệu chỉnh.

### Test data

Test data cần:

- Đại diện cho kích thước và phân bố thực tế.
- Có thể tạo lại và dọn dẹp an toàn.
- Không chứa dữ liệu cá nhân hoặc secret production không cần thiết.
- Bao phủ dữ liệu hợp lệ, biên, lỗi và trạng thái cũ.
- Hỗ trợ kiểm tra duplicate, ordering và reconciliation.
- Có định danh để truy vết qua log/trace.

Với dữ liệu nhạy cảm, dùng synthetic data hoặc masking theo policy. Không copy production database vào môi trường test nếu chưa được phê duyệt và bảo vệ.

### Quyền và account test

Chuẩn bị:

- Test identity cho user và workload.
- Role tối thiểu cần thiết.
- Vendor sandbox/test tenant.
- Credential được quản lý và có thời hạn.
- Audit log cho hành động kiểm chứng.
- Quy trình thu hồi quyền sau khi hoàn tất.

Không dùng chung credential cá nhân hoặc secret cố định trong test script.

## 9. Lập thứ tự ưu tiên theo rủi ro

Kế hoạch thường có nhiều test hơn thời gian hoặc capacity thực thi. Ưu tiên dựa trên rủi ro, dependency và giá trị bằng chứng.

### Nhóm ưu tiên tham khảo

| Mức | Đặc điểm | Cách xử lý |
|---|---|---|
| P0 - Gate | Rủi ro không thể chấp nhận hoặc điều kiện bắt buộc trước production | Phải đạt trước quyết định go |
| P1 - High | Tác động lớn hoặc khả năng tái diễn đáng kể | Thực hiện trước release hoặc rollout rộng |
| P2 - Medium | Tác động giới hạn, có workaround và monitoring | Lên kế hoạch trong validation window |
| P3 - Low | Rủi ro thấp, có thể kiểm tra theo chu kỳ | Theo dõi hoặc đưa vào backlog có owner |

Đây là cách nhóm tham khảo; dùng taxonomy của tổ chức nếu đã có. Một test P0 phải có criterion rõ và người có thẩm quyền chấp nhận kết quả.

### Ưu tiên theo dependency

Chạy các test nền tảng trước khi test end-to-end:

- Connectivity và identity.
- Schema/contract compatibility.
- Data migration prerequisite.
- Dependency quota và sandbox availability.
- Observability pipeline.

Nếu dependency cơ bản không hoạt động, E2E failure có thể không cung cấp thông tin hữu ích. Tuy nhiên, cần giữ lại một test end-to-end sau khi các prerequisite pass.

### Tính đến thời gian và chi phí

Ước lượng:

- Setup và cleanup.
- Thời gian chạy và thời gian chờ kết quả.
- Số lần lặp để xác nhận flaky behavior.
- Người cần tham gia và lịch vendor.
- Thời gian sửa defect và chạy lại.
- Window hoặc approval cần thiết.

Không lập lịch sát thời điểm go-live mà không có buffer cho defect và retest.

## 10. Xây dựng validation schedule và phân công vai trò

Validation schedule cần thể hiện thứ tự, dependency, owner và các điểm quyết định. Một test có thể có nhiều người tham gia nhưng cần một người chịu trách nhiệm kết quả.

### Vai trò

- Validation lead: quản lý scope, kế hoạch, tiến độ và traceability.
- Test owner: thiết kế và thực hiện test case.
- Service owner: xác nhận tiêu chí nghiệp vụ và readiness.
- Technical owner: hỗ trợ component/dependency.
- SRE/operations: kiểm tra SLI/SLO, alert, runbook, capacity và recovery.
- Security/data owner: xác minh control theo domain.
- Reviewer: đánh giá kết quả và evidence.
- Approver/go-no-go authority: quyết định theo policy.

### Schedule

Một schedule nên có:

- Test ID và criterion/risk liên quan.
- Owner, reviewer và collaborator.
- Prerequisite và dependency.
- Environment/data.
- Planned start/end và duration.
- Priority và risk.
- Status và blocker.
- Evidence location.
- Retest window.
- Go/no-go checkpoint.

### Dependency graph

~~~mermaid
flowchart TD
    A[Scope và risk assessment] --> B[Criteria và traceability]
    B --> C[Environment/data readiness]
    C --> D[Component/contract tests]
    D --> E[E2E business journeys]
    E --> F[Performance/resilience/recovery]
    F --> G[Operational exercises]
    G --> H[Evidence review]
    H --> I[Go/no-go decision]
~~~

Thứ tự có thể chạy song song ở các nhánh độc lập, nhưng các prerequisite phải đạt trước khi chạy test phụ thuộc. Ghi rõ khi nào một nhánh có thể bắt đầu và điều kiện dừng.

## 11. Chuẩn bị test case và execution record

Test case cần đủ chi tiết để một người khác có thể lặp lại và hiểu kết quả.

### Cấu trúc test case

- Test ID và title.
- Risk/requirement/criterion liên quan.
- Objective.
- Priority.
- Preconditions và environment.
- Test data.
- Steps hoặc workload profile.
- Expected result.
- Pass/fail rule.
- Cleanup.
- Evidence cần thu thập.
- Owner/reviewer.

### Execution record

Mỗi lần chạy cần lưu:

- Run ID, test ID và thời điểm.
- Commit/build/artifact và config version.
- Environment, region và dependency version.
- Data set và tham số chạy.
- Kết quả từng bước.
- Logs, traces, metrics, screenshots hoặc report.
- Pass/fail/blocked/skipped.
- Defect reference và người thực hiện.

Không ghi đè execution record cũ khi chạy lại. Mỗi lần run cần định danh riêng để so sánh trước/sau sửa lỗi.

### Kết quả không chỉ là Pass/Fail

Có thể dùng:

- Pass: criterion đạt với evidence đầy đủ.
- Fail: criterion không đạt.
- Blocked: không thể chạy vì prerequisite/dependency.
- Skipped: được quyết định không chạy, có lý do và approval nếu cần.
- Inconclusive: dữ liệu không đủ hoặc kết quả không ổn định.
- Not Applicable: criterion không áp dụng trong scope, có rationale.

Blocked, skipped và inconclusive không được tính là pass. Cần có quyết định xử lý trước go/no-go nếu liên quan gate.

## 12. Thu thập và quản lý evidence

Evidence cần đủ để reviewer độc lập xác nhận test đã chạy trong điều kiện nào và kết quả có đáp ứng criterion hay không.

### Evidence phù hợp

- Test report và execution record.
- CI/CD run, commit và artifact digest.
- Dashboard snapshot hoặc query reference.
- Metric time series và SLI/SLO report.
- Trace/log reference với correlation ID.
- Alert/page event và acknowledgement record.
- Backup/restore/failover report.
- Security scan và access test result.
- Vendor case, SLA/contract reference.
- Runbook exercise record và reviewer sign-off.
- Change approval và deployment event.

### Metadata của evidence

Ghi:

- Evidence ID.
- Test/criterion/risk liên quan.
- Nguồn và thời điểm.
- Environment/version.
- Người tạo và người review.
- Nội dung hoặc kết quả tóm tắt.
- Link lưu trữ có quyền truy cập phù hợp.
- Retention và classification nếu cần.

### Bảo vệ evidence

- Không lưu token, secret hoặc dữ liệu cá nhân không cần thiết.
- Dùng link tới kho được kiểm soát thay vì đính kèm payload rộng rãi.
- Giữ nguyên kết quả gốc và lịch sử sửa đổi.
- Ghi rõ evidence bị thiếu hoặc không thể truy cập.
- Bảo đảm reviewer và người ra quyết định có quyền xem.
- Giữ evidence theo retention policy.

Một screenshot không có timestamp, environment hoặc test ID có thể không đủ để chứng minh kết quả. Ưu tiên report tự động và record có metadata.

## 13. Quản lý defect, blocker và retest

Khi test không đạt, cần phân loại theo rủi ro và tác động. Không phải defect nào cũng ngăn production, nhưng mọi defect cần owner và quyết định rõ.

### Defect record

Ghi:

- Defect ID và test run.
- Criterion/risk bị ảnh hưởng.
- Expected và actual result.
- Steps to reproduce.
- Severity/priority và blast radius.
- Evidence/log/trace.
- Workaround hoặc mitigation.
- Owner, due date và target release.
- Retest requirement.

### Blocker

Blocker có thể là:

- Environment hoặc vendor sandbox không sẵn sàng.
- Thiếu quyền, test data hoặc approval.
- Dependency outage.
- Test harness không tin cậy.
- Evidence pipeline bị mất.
- Prerequisite chưa hoàn thành.

Ghi rõ blocker làm mất khả năng chứng minh điều gì. Nếu test P0 bị block, không thể coi gate đã pass chỉ vì không có failure.

### Retest và regression

Sau khi sửa:

1. Xác nhận fix/build/config version.
2. Chạy lại test thất bại.
3. Chạy regression cho hành trình và dependency liên quan.
4. Kiểm tra side effect hoặc thay đổi ngoài dự kiến.
5. Thu evidence mới và liên kết defect.
6. Reviewer xác nhận kết quả.

Giữ execution record trước và sau fix để có thể truy vết.

### Defect triage

Ưu tiên theo:

- Ảnh hưởng tới criterion P0/P1.
- Mất dữ liệu, security hoặc transaction correctness.
- Availability/latency/SLO impact.
- Khả năng tái hiện và phạm vi.
- Workaround và khả năng phát hiện.
- Thời gian cần để sửa và retest.

Không hạ severity chỉ để giữ lịch release.

## 14. Đánh giá tiêu chí vận hành end-to-end

Các tiêu chí readiness cần được kiểm chứng trên hành trình thật và trong failure scenario phù hợp.

### Ownership và support

- Service owner và dependency owner được xác định.
- Primary/secondary on-call có thể tiếp nhận page.
- Escalation contact và support path hoạt động.
- Quyền production và break-glass theo least privilege.

### SLI/SLO và observability

- SLI đo đúng hành trình nghiệp vụ.
- Dashboard phản ánh availability, latency, errors và saturation.
- Alert gắn với hành động, owner và runbook.
- Log/metric/trace liên kết được theo correlation context.
- Telemetry pipeline có health monitoring và retention.

### Capacity và dependency

- Peak/burst workload đáp ứng capacity objective.
- Quota và connection limit có headroom.
- Queue backlog và oldest age đáp ứng deadline.
- Dependency failure không tạo retry storm hoặc cascade failure.
- Fallback/degraded mode được kiểm chứng.

### Data protection và recovery

- Backup có thể restore.
- RTO/RPO đạt mục tiêu đã phê duyệt.
- Replication, consistency và reconciliation được kiểm tra.
- Rollback/failover/failback có runbook và evidence.
- Idempotency bảo vệ side effect khi retry/replay.

### Security và change

- IAM, secret, certificate và network policy được kiểm tra.
- Audit log ghi thao tác critical.
- Release artifact và configuration có thể truy vết.
- Migration có compatibility và recovery strategy.
- Change approval, maintenance window và communication sẵn sàng.

### Incident readiness

- Incident declaration và incident commander rõ.
- Người trực có thể triage và điều phối.
- Communication template và stakeholder path có sẵn.
- PIR và corrective action workflow có owner.
- Các gap đã biết được ghi nhận và xử lý theo risk.

## 15. Xác định go/no-go criteria

Go/no-go là quyết định dựa trên evidence và residual risk. Không nên để quyết định phụ thuộc vào cảm giác rằng “test đã chạy nhiều”.

### Điều kiện Go

Thông thường cần:

- Các gate P0 đạt.
- Critical business journeys pass.
- Không có defect nghiêm trọng chưa được xử lý hoặc chấp nhận hợp lệ.
- SLI/SLO, capacity và dependency phù hợp mục tiêu.
- Security/access control đạt yêu cầu.
- Monitoring, alert, runbook và on-call hoạt động.
- Backup/restore và rollback/recovery có bằng chứng phù hợp.
- Owner, support và escalation đã sẵn sàng.
- Evidence đầy đủ, truy xuất được và đã review.
- Residual risk có người có thẩm quyền chấp nhận.

### Điều kiện No-go

Ví dụ:

- Critical journey thất bại hoặc dữ liệu không đúng.
- Gate security hoặc data protection không đạt.
- Không có owner/on-call cho service critical.
- Không thể phát hiện hoặc ứng phó failure quan trọng.
- Backup/restore không đáp ứng mục tiêu đã cam kết.
- Capacity/quota không đủ cho workload dự kiến.
- Dependency critical không có mitigation hoặc risk acceptance.
- Evidence không đủ để xác nhận criterion bắt buộc.
- Blocker khiến test quan trọng chưa được thực hiện.

### Conditional Go

Một số tổ chức cho phép rollout có điều kiện nếu residual risk được giới hạn và có guardrail:

- Canary hoặc phased rollout với traffic giới hạn.
- Feature flag hoặc kill switch.
- Tăng cường monitoring và người trực.
- Thời hạn khắc phục ngắn, owner cụ thể.
- Rollback trigger và decision authority rõ.
- Không mở rộng rollout khi gate chưa đạt.

Conditional Go cần approval rõ ràng và không được dùng để bỏ qua control bắt buộc hoặc rủi ro không thể đảo ngược.

### Người ra quyết định

Ghi:

- Go/no-go authority.
- Service owner.
- Operations/SRE reviewer.
- Security/data approver khi liên quan.
- Risk owner cho ngoại lệ.
- Ngày, thời điểm và evidence được xem xét.
- Quyết định, điều kiện và hạn review.

## 16. Quản lý residual risk và ngoại lệ

Không phải mọi rủi ro đều có thể loại bỏ trước production. Tuy nhiên, rủi ro chưa xử lý phải được nhìn thấy, đánh giá và chấp nhận đúng thẩm quyền.

### Risk acceptance record

Ghi:

- Risk ID và mô tả.
- Lý do chưa thể xử lý.
- Likelihood/impact và residual risk.
- Phạm vi chịu ảnh hưởng.
- Mitigation/guardrail.
- Người chấp nhận rủi ro.
- Expiry hoặc review date.
- Điều kiện hủy chấp nhận.
- Evidence và liên kết tới action.

### Phân biệt exception với pass

Một criterion không đạt nhưng được chấp nhận có điều kiện vẫn là exception. Không đổi kết quả test thành pass để phản ánh quyết định kinh doanh. Giữ riêng:

- Test result.
- Risk decision.
- Approval.
- Mitigation.
- Expiry/review.

### Theo dõi sau go-live

Với residual risk được chấp nhận:

- Gắn alert hoặc metric theo dõi.
- Chỉ định người theo dõi và escalation.
- Đặt mốc review sau rollout.
- Định nghĩa điều kiện rollback hoặc dừng mở rộng.
- Đóng action khi fix được triển khai và xác minh.

## 17. Lập lịch validation và quản lý thay đổi trong quá trình test

Kế hoạch cần quản lý các lần thay đổi build, config, test data và môi trường để kết quả không bị gắn nhầm phiên bản.

### Test baseline

Mỗi execution nên ghi:

- Source commit.
- Build/artifact digest.
- Config/feature flag version.
- Database schema/migration version.
- Platform/runtime version.
- Dependency/vendor version nếu biết.
- Test data set.
- Environment và region.

Nếu bất kỳ yếu tố nào thay đổi, đánh giá test nào cần chạy lại. Không giả định kết quả cũ vẫn áp dụng cho artifact mới.

### Change trong validation

Khi phát hiện defect và sửa:

- Ghi change/defect reference.
- Xác định phạm vi test bị ảnh hưởng.
- Chọn regression suite.
- Cập nhật schedule và owner.
- Giữ kết quả cũ và mới.
- Đánh giá lại go/no-go date.

### Freeze và test window

Với validation cuối trước production, có thể cần freeze build/config để giữ tính nhất quán. Nếu có emergency fix, ghi rõ lý do, approval và phạm vi retest.

## 18. Ví dụ: kế hoạch kiểm chứng Order Service trước production

Giả sử Order Service xử lý tạo đơn, gọi payment provider, ghi database và publish event để inventory/notification worker xử lý. Dịch vụ cần đạt availability và latency SLO, đồng thời hỗ trợ rollback, on-call và phục hồi dữ liệu.

### Rủi ro chính

| Risk ID | Rủi ro | Mức | Lý do |
|---|---|---|---|
| R-01 | Đơn được tạo nhưng payment state không nhất quán | Critical | Ảnh hưởng giao dịch và đối soát |
| R-02 | Payment provider chậm gây retry storm | High | Có thể tạo backlog và cascade failure |
| R-03 | Migration không tương thích phiên bản trước | Critical | Rollback có thể thất bại hoặc mất dữ liệu |
| R-04 | Alert không phát khi oldest message age vượt deadline | High | Phát hiện trễ và ảnh hưởng người dùng |
| R-05 | Restore không đạt RTO/RPO | Critical | Kéo dài outage hoặc mất dữ liệu |
| R-06 | Primary on-call không có backup đã thực hành | High | Phản ứng phụ thuộc cá nhân |

### Tiêu chí và test

| Criterion | Phương pháp | Evidence |
|---|---|---|
| Create-order journey hoàn tất và dữ liệu nhất quán | E2E test với payment sandbox | Test report, DB/business reconciliation |
| Latency đáp ứng SLO ở workload dự kiến | Load test | Histogram, load report |
| Retry không khuếch đại provider failure | Dependency fault test | Retry/timeout metric và trace |
| Migration tương thích rollback | Migration rehearsal | Schema diff, rollback/roll-forward report |
| Queue critical hoàn tất trước deadline | Async load/recovery test | Oldest age, completion rate |
| Alert page đúng người và có runbook | Alert simulation | Paging event và acknowledgement |
| Restore đạt RTO/RPO | Restore exercise | Restore report và data validation |
| Backup on-call tiếp quản được | Handoff/response exercise | Exercise record và skill sign-off |

### Trình tự thực hiện

1. Chốt scope, artifact, config và risk register.
2. Xác nhận environment, test data, identity và dependency sandbox.
3. Chạy static/configuration, component và contract tests.
4. Chạy business E2E journeys và reconciliation.
5. Chạy performance, burst và dependency failure tests.
6. Thực hiện migration/rollback và restore rehearsal.
7. Kiểm tra alert, on-call, runbook và handoff.
8. Review defects, residual risks và evidence.
9. Tổ chức ORR và ghi quyết định go/no-go.
10. Nếu go, triển khai canary, theo dõi SLI và mở rộng theo điều kiện đã duyệt.

### Ví dụ quyết định

Nếu E2E transaction pass nhưng restore exercise không đạt RTO đã phê duyệt, gate recovery vẫn fail. Nhóm cần sửa recovery plan hoặc xin risk decision đúng thẩm quyền trước khi production. Không lấy kết quả tốt của functional test để bù cho một gate critical chưa đạt.

## 19. Mẫu validation plan

Mẫu YAML dưới đây minh họa cấu trúc có thể dùng để quản lý kế hoạch:

~~~yaml
validation_plan:
  id: "VAL-ORDER-PROD-001"
  service: "order-service"
  release: "2.8.0"
  environment: "pre-production"
  validation_lead: "reliability-validation-owner"
  decision_date: "2026-12-15"
scope:
  journeys:
    - "create-order-and-authorize-payment"
    - "publish-order-event-and-update-inventory"
  dependencies:
    - "payment-provider-sandbox"
    - "order-database"
    - "message-broker"
risks:
  - id: "R-01"
    description: "Payment state can diverge from order state"
    likelihood: "medium"
    impact: "critical"
    priority: "P0"
criteria:
  - id: "AC-01"
    risk_id: "R-01"
    description: "Order and payment state reconcile for every test transaction"
    method: "end-to-end-and-reconciliation"
    required: true
tests:
  - id: "TC-E2E-01"
    criterion_id: "AC-01"
    owner: "order-service-team"
    environment: "pre-production"
    status: "planned"
    evidence_ref: null
decision:
  gates:
    - "all-critical-criteria-pass"
    - "no-unaccepted-critical-defect"
    - "operational-owner-and-oncall-confirmed"
  authority: "release-go-no-go-board"
  status: "pending"
~~~

Các tên service, release, role và ngày là ví dụ. Kế hoạch thực tế cần liên kết tới risk/test/evidence record thật, ghi rõ tiêu chí định lượng và người phê duyệt.

## 20. Bằng chứng cần có trong Operational Readiness Review

ORR cần kiểm tra kế hoạch có dựa trên rủi ro, có tiêu chí rõ, đã thực thi đủ và có evidence để ra quyết định hay không.

| Bằng chứng | Điều cần xác nhận |
|---|---|
| Validation scope | Service, release, environment, journey và dependency |
| Risk assessment | Risk ID, likelihood/impact, control và residual risk |
| Acceptance criteria | Ngưỡng pass/fail, phạm vi và phương pháp đo |
| Traceability matrix | Liên kết requirement/risk/criterion/test/evidence |
| Test strategy | Functional, E2E, performance, resilience, recovery, security và operational |
| Environment/data readiness | Parity, test data, account, permission và dependency |
| Execution schedule | Owner, priority, prerequisite, duration và retest |
| Test reports | Kết quả, build/config version và run metadata |
| Defect register | Severity, blocker, owner, due date và retest status |
| Operational exercise | Alert, on-call, runbook, rollback và recovery evidence |
| Risk acceptance | Residual risk, approver, mitigation và expiry |
| Go/no-go record | Authority, quyết định, điều kiện và ngày review |

### Câu hỏi ORR

- Scope có bao phủ các business journey và dependency critical không?
- Risk assessment có dẫn dắt thứ tự và độ sâu của validation không?
- Mỗi risk P0/P1 có criterion, test và evidence không?
- Ngưỡng pass/fail có đo được và phù hợp SLO không?
- Test environment/data có đại diện hoặc có limitation được ghi rõ không?
- Các test blocked/skipped/inconclusive có được xử lý minh bạch không?
- Artifact/config version có khớp với release dự kiến không?
- Defect critical/high có được sửa, retest hoặc chấp nhận đúng thẩm quyền không?
- Alert, on-call, runbook, backup/restore và rollback đã được kiểm chứng chưa?
- Residual risk có owner, mitigation và expiry không?
- Người ra quyết định có xem evidence và có quyền chấp nhận ngoại lệ không?

Nếu một gate critical chưa có bằng chứng, ORR cần giữ trạng thái chưa đạt hoặc ghi một quyết định ngoại lệ có thẩm quyền. Không suy diễn pass từ việc test chưa phát hiện lỗi.

## 21. Checklist trước khi đưa ra quyết định go/no-go

Trước khi trình ORR:

- [ ] Scope, release, environment và business journey được xác định.
- [ ] Dependency graph và các ranh giới quan trọng được cập nhật.
- [ ] Risk assessment có likelihood, impact, control và residual risk.
- [ ] Critical risks được chuyển thành acceptance criteria đo được.
- [ ] Requirement/risk/criterion/test/evidence có traceability.
- [ ] Test strategy phù hợp với từng loại rủi ro.
- [ ] Environment, data, permission và dependency test sẵn sàng.
- [ ] Test schedule có owner, reviewer, prerequisite và retest buffer.
- [ ] Test execution ghi đúng build, config, environment và data version.
- [ ] Kết quả Pass/Fail/Blocked/Skipped/Inconclusive được phân biệt.
- [ ] Defect có severity, owner, due date và retest evidence.
- [ ] SLI/SLO, capacity, dependency và resilience được kiểm chứng.
- [ ] Security, audit, backup/restore và rollback có evidence.
- [ ] Alert, runbook, on-call, escalation và support đã được exercise.
- [ ] Residual risk và exception có approver, mitigation và expiry.
- [ ] Evidence được lưu, bảo vệ và reviewer truy xuất được.
- [ ] Go/no-go authority và điều kiện quyết định được xác định.
- [ ] Có kế hoạch canary/monitoring/rollback sau quyết định Go.

## Kết luận

Kế hoạch kiểm chứng theo tiêu chí và mức rủi ro giúp đội ngũ biết chính xác điều gì cần được chứng minh trước production. Risk assessment xác định nơi cần ưu tiên; acceptance criteria làm rõ thế nào là đạt; traceability liên kết yêu cầu với test và evidence; execution record giúp kết quả có thể lặp lại và review.

Readiness chỉ được xác nhận khi các gate quan trọng có bằng chứng phù hợp, defect và residual risk được xử lý đúng thẩm quyền, và người chịu trách nhiệm có thể giải thích quyết định go/no-go. Khi validation bao phủ cả hành trình nghiệp vụ lẫn con người, quy trình, dependency và khả năng phục hồi, ORR có cơ sở để quyết định triển khai và bàn giao an toàn.
