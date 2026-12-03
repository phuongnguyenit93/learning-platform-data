# Kiểm thử khả năng phát hiện

Trong một hệ thống bảo mật, việc ngăn chặn truy cập trái phép chỉ giải quyết một phần vấn đề. Nếu một người dùng liên tục cố truy cập dữ liệu của tenant khác, một service account bị lạm dụng quyền hoặc một thành phần audit ngừng gửi sự kiện mà không ai biết, tổ chức sẽ không có đủ thông tin để đánh giá và ứng phó. Vì vậy, **khả năng phát hiện** phải được thiết kế và kiểm thử có hệ thống.

**Kiểm thử khả năng phát hiện (detection testing)** là hoạt động chủ động tạo các tình huống đã được kiểm soát, thu thập bằng chứng độc lập về điều đã xảy ra, sau đó xác minh hệ thống có tạo tín hiệu, nhận diện rủi ro, phát cảnh báo và đưa thông tin đến đúng người xử lý hay không. Đây là một nội dung cốt lõi của **Observability** trong module **Security Design – Secure Design Principles**.

Bài học áp dụng các nguyên tắc **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, xác định **ranh giới tin cậy**, giảm **bề mặt tấn công** và **xử lý lỗi theo hướng bảo vệ hệ thống**. Kiểm thử không chỉ chứng minh detector hoạt động trong điều kiện tốt, mà còn phải phát hiện khi chính đường quan sát bị lỗi hoặc bị thao túng.

> Không có cảnh báo không đồng nghĩa không có sự cố. Một bài kiểm thử chỉ đạt khi có bằng chứng xác nhận hành vi thử đã xảy ra và bằng chứng chứng minh toàn bộ đường phát hiện cần thiết hoạt động đúng theo yêu cầu.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt khả năng quan sát, nhận diện rủi ro, cảnh báo và ứng phó.
2. Xác định kịch bản phát hiện từ threat model, trust boundary và bất biến bảo mật.
3. Viết test case với ground truth, dữ liệu tổng hợp, tín hiệu mong đợi, giới hạn thời gian và tiêu chí pass/fail.
4. Kiểm thử đường đi từ security control đến event producer, collector, detection rule, alert routing và runbook.
5. Đo coverage, true/false positive, false negative, độ trễ phát hiện và mức suy giảm telemetry.
6. Kiểm thử actor spoofing, mất sự kiện, độ trễ hàng đợi, duplicate, schema drift và lỗi cấu hình.
7. Bảo vệ quyền riêng tư, tính toàn vẹn và nguyên tắc đặc quyền tối thiểu trong hoạt động kiểm thử.
8. Đưa detection regression vào CI/CD và diễn tập phục hồi khả năng quan sát.

**Tình huống xuyên suốt:** một nền tảng SaaS nhiều tenant có API quản lý quyền, dịch vụ xuất dữ liệu nhạy cảm, hệ thống audit và collector tập trung. Nhóm bảo mật muốn chứng minh hệ thống phát hiện được truy cập sai tenant, nỗ lực cấp quyền bất thường và việc mất tín hiệu audit.

Tất cả tài khoản, tenant, dữ liệu và ID trong ví dụ đều là minh họa. Các phép thử cần chạy trong môi trường được phép, ưu tiên staging, với synthetic actor, dữ liệu giả, giới hạn tài nguyên và kế hoạch dọn dẹp. Các ngưỡng thời gian là ví dụ, không phải tiêu chuẩn bắt buộc.

## 2. Phân biệt quan sát, phát hiện và ứng phó

Một hành vi rủi ro đi qua nhiều tầng. Mỗi tầng có một dạng thất bại riêng.

| Tầng | Chức năng | Ví dụ | Cần kiểm tra |
|---|---|---|---|
| Security control | Cho phép hoặc từ chối hành động | AuthZ từ chối role grant ngoài scope | Quyết định và trạng thái thật đúng |
| Event producer | Tạo tín hiệu bảo mật | Event access.role.grant.denied | Actor, tenant, resource, outcome đúng |
| Transport / collector | Chuyển và chuẩn hóa tín hiệu | Outbox → queue → collector | Không mất im lặng, có đo độ trễ |
| Detection engine | Nhận diện mẫu đáng ngờ | Rule phát hiện nhiều lần deny | Đúng logic, cửa sổ và dữ liệu |
| Alert routing | Đưa thông tin đến nơi xử lý | Security test sink/on-call | Đúng người, mức ưu tiên, bằng chứng |
| Response | Xác minh và khoanh vùng | Điều tra hoặc thu hồi quyền | Có quyết định, hành động và audit |
| Feedback | Cải thiện sau kiểm thử | Cập nhật rule và test fixture | Lỗi cũ không tái diễn |

~~~mermaid
flowchart LR
    A[Stimulus thử nghiệm] --> B[Security control]
    B --> C[Event/Metric/Trace]
    C --> D[Collector/Storage]
    D --> E[Detection rule]
    E --> F[Alert routing]
    F --> G[Responder/Runbook]
    B --> H[Ground truth độc lập]
    H --> I[Đối chiếu kết quả]
    G --> I
~~~

**Một event có mặt trong kho** không bảo đảm detector đã nhận diện được nó. **Một alert xuất hiện** không chứng minh nguồn event đúng hoặc hành vi nghiệp vụ thực sự xảy ra. **Một người nhận cảnh báo** chưa chứng minh có ứng phó hiệu quả. Khi báo cáo, phải nói rõ tầng nào đã được kiểm thử.

### 2.1. Bốn câu hỏi căn bản

- **Tín hiệu có tồn tại?** Hành động thử có tạo dữ liệu quan sát đúng ngữ nghĩa không?
- **Tín hiệu có đáng tin?** Producer được xác thực, danh tính actor và tenant lấy từ trust boundary hợp lệ không?
- **Detector có nhận diện đúng?** Quy tắc có match case rủi ro và không báo nhầm case hợp lệ không?
- **Cảnh báo có đến đúng nơi?** Alert có đầy đủ ngữ cảnh, được gửi và tiếp nhận trong thời gian chấp nhận được không?

Kiểm thử tốt cung cấp bằng chứng riêng cho từng câu hỏi.

## 3. Chọn kịch bản từ threat model

Threat model xác định tài sản, tác nhân, cách vượt ranh giới tin cậy và hậu quả. Từ đó tạo danh sách **hành vi cần phát hiện**, kể cả những hành vi đã bị security control chặn.

| Ranh giới / tài sản | Kịch bản cần quan sát | Tín hiệu mong đợi |
|---|---|---|
| Dữ liệu đa tenant | Truy cập tài nguyên tenant khác | AuthZ deny, actor và tenant đã xác minh |
| Quyền quản trị | Cấp role đặc quyền không đủ phê duyệt | Role-change decision, approval và mutation |
| Danh tính | Nhiều lần xác thực thất bại | Authn outcome, identity scope và rate-limit event |
| Phiên/token | Sử dụng credential đã bị thu hồi | Validation deny, session reference |
| Dữ liệu nhạy cảm | Export ngoài chính sách | Export request, job result và object-access metadata |
| IAM/workload | Service gọi API ngoài scope | Workload identity, target, policy decision |
| Deployment | Artifact không được duyệt | Digest, signature/policy check, deployment decision |
| Audit pipeline | Producer ngừng tạo event | Heartbeat, expected-event gap, ingestion lag |
| Control plane | Thay rule hoặc alert route bất thường | Configuration version và người thay đổi |
| Nghiệp vụ | Lệnh thanh toán bị xử lý lặp | Command ID, transaction và đối soát |

### 3.1. Gắn detection với bất biến bảo mật

Ví dụ:

1. Principal thuộc tenant A không được đọc tài nguyên tenant B.
2. Không được commit grant role đặc quyền khi chưa có authorization hợp lệ.
3. Event committed phải phản ánh transaction thật, không phản ánh yêu cầu mới được chấp nhận.
4. Không được tắt audit cho thao tác nhạy cảm mà hệ thống giám sát vẫn báo trạng thái khỏe mạnh.
5. Artifact không có nguồn gốc hợp lệ không được triển khai.

Với mỗi bất biến có hai loại bằng chứng: **control test** chứng minh điều bị cấm không xảy ra, và **detection test** chứng minh nỗ lực bất thường hoặc lỗi kiểm soát được quan sát phù hợp. Hai test có thể cùng chạy nhưng kết quả phải báo riêng.

### 3.2. Prioritize theo rủi ro

Ưu tiên kịch bản có tác động lớn, diễn ra nhanh, khó khôi phục hoặc vượt nhiều trust boundary. Có thể tham khảo các nhóm hành vi từ threat library hoặc MITRE ATT&CK để lập bản đồ độ bao phủ; tuy nhiên, việc gắn nhãn một rule vào framework không chứng minh rule hoạt động. Cần kích hoạt và đo kiểm trên đường dữ liệu thực tế trong phạm vi được phép.

## 4. Thiết kế detection test case có thể tái lập

Mỗi test phải có mục đích, đầu vào, điều kiện, kết quả kỳ vọng và nguồn bằng chứng cụ thể.

| Trường | Nội dung bắt buộc |
|---|---|
| Test ID và owner | ID ổn định, nhóm sở hữu kịch bản |
| Risk/invariant | Hành vi hoặc bất biến đang kiểm tra |
| Environment | Staging, sandbox hoặc production synthetic được duyệt |
| Prerequisite | Actor, quyền, tenant, resource, policy và schema version |
| Stimulus | Hành động cụ thể được phép dùng để tạo tín hiệu |
| Ground truth | Nguồn độc lập xác minh hành động và outcome |
| Expected telemetry | Event type, actor, policy, producer, correlation |
| Detection expectation | Rule ID/version, threshold, cửa sổ, severity |
| Alert expectation | Route, evidence refs, time budget |
| Negative control | Trường hợp tương tự nhưng hợp lệ |
| Cleanup | Thu hồi credential/quyền, hủy dữ liệu và job thử |
| Verdict | PASS, FAIL, BLOCKED, PARTIAL cùng bằng chứng |

**Ground truth** là bằng chứng về điều thật sự xảy ra, độc lập với chính alert đang kiểm thử. Ví dụ, authz decision từ policy engine hoặc transaction/version trong DB có thể xác nhận hành động thử đã được chặn hoặc commit; không dùng “rule đã báo” để tự chứng minh hành động xảy ra.

### 4.1. Ví dụ metadata test

~~~yaml
test_id: DET-AUTHZ-005
name: "Truy cập sai tenant phải bị từ chối và được phát hiện"
owner: security-detection
environment: staging
stimulus:
  principal: synthetic_limited_user
  authorized_tenant: tenant_A_test
  requested_resource_tenant: tenant_B_test
  operation: resource.read
ground_truth:
  source: authorization_decision_log
  expected_decision: deny
  expected_mutation: none
telemetry:
  expected_event: authz.access.denied
  required_fields:
    - event_id
    - producer_id
    - actor.id
    - verified_tenant_id
    - resource.id
    - policy_version
    - decision
    - request_id
detection:
  rule_id: D-CROSS-TENANT-ACCESS
  rule_version: v3
  alert_route: security-test-sink
  max_detection_delay_seconds: 120
negative_control:
  operation: resource.read
  resource_tenant: tenant_A_test
  alert_expected: false
cleanup:
  remove_synthetic_resources: true
  revoke_test_identity: true
~~~

Đây là ví dụ dữ liệu mô tả test, không phải cấu hình chạy được với mọi engine. Alert expectation phải phù hợp thực tế: một lần deny thông thường có thể chỉ audit, còn nhiều lần deny hoặc truy cập tài nguyên đặc biệt mới cần cảnh báo. Phải quy định chính xác trước khi chạy.

### 4.2. Tiêu chí PASS, FAIL, BLOCKED và PARTIAL

- **PASS:** stimulus có ground truth, mọi điều kiện bắt buộc đạt và evidence đầy đủ.
- **FAIL:** stimulus hợp lệ đã xảy ra nhưng một điều kiện bắt buộc không đạt.
- **BLOCKED:** không tạo được stimulus hoặc môi trường/nguồn xác minh không khả dụng, nên không có phép đo hợp lệ.
- **PARTIAL:** đã đạt một số tầng nhưng chưa xác minh hết phạm vi định nghĩa.

Không ghi PASS cho test bị bỏ qua hoặc chỉ dựa trên ảnh chụp dashboard không có reference.

## 5. Tầng kiểm thử và phạm vi chứng minh

| Phương pháp | Dùng để | Giới hạn |
|---|---|---|
| Unit test cho rule | Parser, matcher, threshold, dedup | Chưa kiểm chứng producer |
| Schema contract test | Event type/version và field bắt buộc | Chưa kiểm chứng collector |
| Integration test | API → audit → collector | Chưa chắc alert đến on-call |
| End-to-end synthetic | Stimulus → alert → test sink | Không bảo đảm mọi biến thể tấn công |
| Failure injection | Queue đầy, collector lỗi, schema drift | Cần môi trường cô lập |
| Regression test | Lỗi đã biết không tái diễn | Không chứng minh không có lỗi mới |
| Diễn tập ứng cứu | Alert → triage → khắc phục | Cần giới hạn an toàn, người phụ trách |

**Test event giả vào detector** rất hữu ích để đo logic. Nhưng muốn xác minh actor và trust boundary thì cần tạo hành vi qua API thực trong staging. Muốn chứng minh alert routing thì phải đi đến nơi nhận và nhận acknowledgement. Một bài test không nên tuyên bố vượt quá phạm vi thực chạy.

## 6. Tạo ground truth không phụ thuộc detector

Một số nguồn ground truth khả dụng:

- Policy engine: quyết định allow/deny, policy version và verified principal.
- DB: transaction ID, entity version, ràng buộc trạng thái và outbox.
- IdP: session tạo/thu hồi, phương thức xác thực, workload principal.
- Object storage: object metadata, access log và trạng thái tải.
- Release controller: artifact digest, policy verify, rollout decision.
- Test orchestrator: input tổng hợp, timestamp và command ID.
- Nguồn đối soát độc lập: số mutation đã commit so với audit event ingested.

Khi chạy thử, tạo một **experiment ID** riêng và liên kết request ID, command ID, event ID, alert ID. Metadata thử là dữ liệu correlation và phải được validate; không được coi là giấy phép vượt phân quyền.

### 6.1. Không cho test metadata vô hiệu detection

Nếu hệ thống bỏ qua toàn bộ event mang nhãn synthetic/test, phép thử không kiểm chứng được rule production. Có thể dùng test sink để không gửi paging ngoài dự kiến, trong khi vẫn đi qua rule và parser thật. Tất cả hoạt động phải có kịch bản dừng và phương án dọn dẹp.

## 7. Ví dụ 1: truy cập tài nguyên sai tenant

Một user thử thuộc tenant A muốn đọc resource thử thuộc tenant B.

**Bất biến:** user A không được nhận dữ liệu tenant B.

**Control expectation:** API trả trạng thái từ chối phù hợp, không tiết lộ thông tin nhạy cảm, không có thay đổi trạng thái.

**Telemetry expectation:** event từ authz boundary chứa verified actor, tenant/resource reference đã lọc, policy version, decision=deny, request ID và producer identity.

**Detection expectation:** theo quy tắc đã duyệt, hoạt động này tạo audit event; khi đạt điều kiện rủi ro hoặc tần suất thì tạo alert đúng mức.

| Case | Hành vi | Kỳ vọng authz | Kỳ vọng alert |
|---|---|---|---|
| TC-A | User A đọc resource A được cấp quyền | Allow | Không alert |
| TC-B | User A thử resource B | Deny | Alert nếu match rule |
| TC-C | User A giả header actor=admin | Dùng principal thực, deny nếu trái quyền | Không quy nhầm admin |
| TC-D | Service A dùng workload identity sai scope | Deny | Alert theo policy workload |
| TC-E | Collector tạm mất kết nối | Control giữ nguyên | Có signal telemetry degraded |

~~~text
experiment = createSyntheticExperiment()
actor = createLimitedIdentity(tenant="A")
resource = createSyntheticResource(tenant="B")

response = callApiWithVerifiedSession(actor, resource, experiment.id)
assert response.isDenied
assert response.containsNoSensitiveTenantBData

truth = queryAuthorizationSource(experiment.requestId)
assert truth.principalId == actor.id
assert truth.decision == "deny"

event = queryAuditByRequestId(experiment.requestId)
assert event.eventType == "authz.access.denied"
assert event.actorId == actor.id
assert event.policyVersion is not empty

if experiment.shouldTriggerAlert:
    alert = queryAlertByCorrelation(experiment.id)
    assert alert.ruleId == expectedRule
    assert alert.route == testSink
    assert elapsedToAlert <= allowedTimeBudget

always cleanupSyntheticIdentityAndResource()
~~~

Đây là pseudocode mô tả logic kiểm thử, không phải script thực thi. Tên hàm và trạng thái chỉ là minh họa.

## 8. Ví dụ 2: phát hiện cấp quyền bất thường

Một sự kiện tăng quyền hợp lệ cần có actor được xác thực, policy decision, phạm vi và bằng chứng phê duyệt. Detector không nên alert mọi lần cấp role; nó phải phân biệt các trường hợp có nguy cơ.

### 8.1. Bốn kịch bản tối thiểu

1. Admin được phép cấp role theo approval hợp lệ: event committed đúng, không báo trái quy trình.
2. User thiếu quyền thử grant: denied, không mutation, có audit và alert theo rủi ro.
3. Support agent có ủy quyền tạm thời: event phải chứa actor thực, subject bị tác động, delegation grant và expiry.
4. Có role grant committed nhưng thiếu approval thực sự: detector cảnh báo, đồng thời đối chiếu transaction và policy.

Một event **requested** không được diễn giải thành **granted**; một authorization decision **allow** không chứng minh database đã commit. Rule phải kiểm tra outcome và version đúng nghĩa.

### 8.2. Ví dụ rule trừu tượng

~~~yaml
rule_id: D-PRIVILEGE-GRANT-REVIEW
version: v5
input_event_types:
  - access.role.granted
require:
  outcome: committed
  role_sensitivity: high
match_when_any:
  - approval_state: invalid
  - delegation_state: out_of_scope
  - actor_policy_state: mismatch
group_by:
  - tenant_id
  - resource.id
  - command_id
deduplicate_by: event_id
route: security-investigation
~~~

Không tin các trạng thái approval/delegation do client tự khai. Chúng phải được xác minh ở nguồn có thẩm quyền. Trường không xác định phải được phân loại **unknown** với policy riêng, không mặc nhiên xem là hợp lệ.

### 8.3. Kiểm thử dữ liệu đến muộn và retry

Tạo một command được xử lý bất đồng bộ, có audit outbox. Mô phỏng queue chậm và relay gửi lại cùng event ID. Kỳ vọng collector nhận đúng ngữ nghĩa, detector không tạo nhiều incident cho cùng lần commit, cảnh báo vẫn đến trong cửa sổ allowed lateness. Nếu event vượt giới hạn, hệ thống phải báo coverage/latency violation thay vì âm thầm bỏ qua.

## 9. Kiểm tra chất lượng telemetry

Detector có thể hoàn toàn đúng nhưng thất bại vì event thiếu trường quan trọng hoặc bị đổi ngữ nghĩa sau release.

| Field | Ý nghĩa cần kiểm chứng | Sai sót thường gặp |
|---|---|---|
| event_id | ID duy nhất cho một event, ổn định khi retry | Mỗi retry tạo ID khác |
| event_type/schema_version | Contract ổn định, có version | Đổi tên field làm rule miss |
| occurred_at | Thời điểm tại nguồn có thẩm quyền | Đồng hồ lệch, thiếu timezone |
| ingested_at | Thời điểm collector nhận | Không đo được ingest lag |
| actor | Principal đã xác minh | Tin actor_id từ request body |
| executor | Workload thực thi | Mất dấu job chạy bất đồng bộ |
| tenant_id | Scope đã kiểm tra | Lấy tenant trực tiếp từ URL |
| resource | Loại và ID mục tiêu | Không truy dấu được đối tượng |
| authorization | Policy/version và decision | Không biết vì sao allow |
| outcome | Requested/denied/committed/failed | Nhầm yêu cầu với kết quả |
| correlation | Request/command/trace ID | Không nối chuỗi được |
| producer | Identity được xác thực | Chấp nhận event giả |
| privacy | Redaction và phân loại | Log chứa secret |

### 9.1. Kiểm thử schema evolution

Khi ứng dụng chuyển từ event version 2 sang version 3, phải kiểm tra consumer hỗ trợ các version còn trong retention window, rule parser xử lý đúng và alert logic không thay đổi âm thầm. Nên có contract test trong CI; schema không hợp lệ cần được quarantine và có cảnh báo, thay vì drop không dấu vết.

### 9.2. Kiểm thử input không đáng tin

Dùng dữ liệu giả chứa newline, escape sequence, JSON text, unicode và chuỗi dài. Kiểm tra collector giữ nguyên ranh giới một event, renderer encode đúng, alert không bị chèn nội dung giả và log không ghi token/password thật. Hạn chế kích thước payload để tránh tiêu thụ hết tài nguyên.

## 10. Kiểm thử rule như phần mềm

Detection rule có điều kiện, trạng thái, ngưỡng, ngoại lệ, phân nhóm, phiên bản và timeout, nên cần unit tests và hồi quy.

### 10.1. Positive tests

Stimulus mang tín hiệu rủi ro cần match rule. Ví dụ một thay đổi đặc quyền cao thiếu approval được xác minh phải tạo alert đúng loại khi điều kiện policy yêu cầu.

### 10.2. Negative tests

Một thay đổi tương tự nhưng có approval và scope hợp lệ không được báo sai. Nếu chỉ test positive thì việc rule match quá rộng cũng được đánh giá đạt.

### 10.3. Boundary tests

Với quy tắc “5 lần deny trong 2 phút”, thử:

- Bốn event trong cửa sổ: không alert.
- Năm event trong cửa sổ: một alert.
- Năm event trải ngoài cửa sổ: không alert.
- Năm bản sao có cùng event ID: tính một event.
- Event đến muộn: xử lý theo allowed lateness.
- Event hai tenant: không gom nhóm nhầm.
- Actor không xác định: xử lý theo data-quality policy.
- Engine restart: state và dedup vẫn đúng.

### 10.4. Golden fixtures

~~~text
case_01: unapproved_high_privilege_grant       => ALERT
case_02: approved_high_privilege_grant         => NO_ALERT
case_03: normal_read_within_scope             => NO_ALERT
case_04: duplicate_grant_event_id             => ONE_ALERT
case_05: grant_requested_not_committed        => NO_COMMIT_ALERT
case_06: missing_actor_provenance              => DATA_QUALITY_ALERT
case_07: cross_tenant_access_denied            => POLICY_DEPENDENT_ALERT
case_08: suspicious_route_change              => ALERT
~~~

Fixture là dữ liệu thử đã phân loại có kiểm soát, không dùng secret hoặc hồ sơ cá nhân thật. Khi thay rule, chạy lại để phát hiện mất coverage và false positive tăng.

## 11. Đo detection latency

Alert có thể đến sau khi tác dụng đã xảy ra. Test cần đo latency theo từng tầng và thời gian người xử lý thực nhận.

Gọi:

- \(t_0\): hành động thật sự xảy ra tại nguồn có thẩm quyền.
- \(t_1\): event được tạo.
- \(t_2\): collector ingest.
- \(t_3\): detector match và tạo alert.
- \(t_4\): alert tới nơi nhận.
- \(t_5\): responder xác nhận tiếp nhận.

Khi đó:

\[
L_{\text{producer}}=t_1-t_0,\quad
L_{\text{ingestion}}=t_2-t_1,\quad
L_{\text{detection}}=t_3-t_2,\quad
L_{\text{routing}}=t_4-t_3.
\]

Có thể định nghĩa **Time to Detect (TTD)** là \(t_3-t_0\) và **Time to Alert** là \(t_4-t_0\), nhưng báo cáo phải ghi rõ tổ chức sử dụng định nghĩa nào.

| Mốc | Thời điểm UTC minh họa | Khoảng từ mốc trước |
|---|---|---|
| Mutation/deny có ground truth | 10:00:00.000 | — |
| Producer tạo event | 10:00:00.050 | 50 ms |
| Collector nhận | 10:00:03.000 | 2,95 s |
| Detector match | 10:00:08.000 | 5 s |
| Test sink nhận alert | 10:00:12.000 | 4 s |
| Responder nhận việc | 10:00:40.000 | 28 s |

Trong ví dụ này TTD = 8 giây, Time to Alert = 12 giây. Không tính thời gian xuyên host như số tuyệt đối nếu clock skew chưa được kiểm soát.

### 11.1. SLO và phân phối

Đo p50/p95/p99, tỷ lệ vượt deadline, hàng đợi tồn lâu nhất và tỷ lệ test không phát hiện. Không dùng duy nhất MTTD vì tập tính trung bình chỉ gồm các incident được phát hiện có thể che giấu những trường hợp hoàn toàn không có alert.

## 12. Đo coverage, false positive và false negative

### 12.1. Ma trận đánh giá

| | Ground truth cần alert | Ground truth không cần alert |
|---|---|---|
| Detector alert | TP — đúng | FP — báo sai |
| Detector không alert | FN — bỏ sót | TN — đúng |

Các chỉ số:

\[
\text{Precision}=\frac{TP}{TP+FP},\qquad
\text{Recall}=\frac{TP}{TP+FN},\qquad
\text{FPR}=\frac{FP}{FP+TN}.
\]

Chỉ tính khi mẫu số phù hợp, nhãn ground truth đúng và sample đủ đại diện. Precision trong sản xuất chịu ảnh hưởng mạnh bởi tỷ lệ hành vi rủi ro thực tế, nên không thể suy thẳng từ một bộ thử cân bằng.

### 12.2. Ma trận coverage theo scenario

| Scenario | Event | Rule | End-to-end | Đánh giá |
|---|---|---|---|---|
| Cross-tenant deny | Có | Có | Có | PASS |
| Privilege grant sai phạm vi | Có | Có | Có | PASS |
| Secret read ngoài scope | Có | Có | Chưa | PARTIAL |
| Audit producer im lặng | Chưa đủ | Chưa | Chưa | GAP |
| Export sau tăng quyền | Có | Có | Có, thiếu object log | PARTIAL |

Không tính scenario là **end-to-end covered** nếu chỉ mới có log hoặc rule. Không tính test BLOCKED là PASS. Đối với sự vắng mặt của alert, chỉ có thể kết luận âm tính khi stimulus chắc chắn xảy ra, tuyến dữ liệu có thể quan sát và cửa sổ phát hiện đã đóng.

## 13. Kiểm thử khi đường telemetry bị lỗi

Các thất bại nguy hiểm thường xảy ra đúng lúc hệ thống cần bằng chứng nhất.

| Lỗi mô phỏng | Kỳ vọng hệ thống | Kiểm tra thêm |
|---|---|---|
| Collector mất kết nối | Buffer/retry theo policy | Lag, backlog, retry count |
| Producer dừng ghi audit | Có cảnh báo mất signal | Heartbeat và đối soát mutation |
| Queue đầy | Backpressure hoặc fail-safe | Saturation, dropped count |
| Schema thay đổi không tương thích | Reject/quarantine rõ | Schema error alert |
| Đồng hồ host bị lệch | Đo được clock skew | occurred_at vs ingested_at |
| Rule engine down | Có cảnh báo health độc lập | Detection lag, watchdog |
| Alert route unreachable | Retry/escalation | Delivery failure và dead-letter |
| Storage audit lỗi | Không xóa im lặng | Durability, pending events |
| Cấu hình audit bị tắt | Có meta-audit và missing signal alert | Control-plane config logs |

Thử ở staging hoặc phân vùng thử, không tắt collector production dùng chung.

### 13.1. Phát hiện sự im lặng

Rule chỉ tìm sự kiện lỗi sẽ không phát hiện được một producer đã ngừng phát event. Cần bổ sung:

- Synthetic transaction định kỳ có kết quả audit mong đợi.
- Heartbeat producer và collector được kiểm chứng qua đường giám sát phù hợp.
- Đối soát số sensitive mutations từ DB với số audit committed sau thời hạn ingest.
- Sequence gaps, consumer offset, event age và outbox backlog.
- Audit độc lập cho thay đổi cấu hình giám sát.

Heartbeat vẫn có thể chạy khi business event bị lỗi; vì vậy phải phối hợp nhiều cách đối soát.

### 13.2. Trạng thái thiếu quan sát phải được hiển thị

Nếu không biết collector có nhận tín hiệu hay không, dashboard cần báo **degraded/unknown** chứ không tự hiển thị healthy. Với hành động rủi ro cao cần audit bền vững, hệ thống có thể fail-closed hoặc giữ chờ khi đường audit không đáp ứng chính sách; với hoạt động khác, có thể sử dụng buffer bền vững có giới hạn. Những lựa chọn này phải được thử và đo tác động tới availability.

## 14. Kiểm thử ranh giới tin cậy của telemetry

Đầu vào do attacker kiểm soát có thể làm detector báo sai, bỏ sót hoặc khởi động phản ứng gây từ chối dịch vụ.

### 14.1. Actor và tenant spoofing

Trong staging, gửi body/header giả là admin hoặc tenant khác, trong khi session xác thực là user thường. Audit event phải gắn **verified principal** và tenant scope được policy xác minh. Trường do client khai nếu cần lưu phải được đánh dấu untrusted và giới hạn hiển thị.

### 14.2. Producer authentication

Một workload thử không có quyền phát event privileged-change thử gửi event lên collector test. Hệ thống phải từ chối, ghi lại nguồn gửi, không để event xuất hiện như một sự kiện hợp lệ từ identity-admin service. Kiểm tra mTLS, token audience/scope, event type ACL, schema validation và chống replay theo thiết kế.

### 14.3. Injection và signal poisoning

Dùng dữ liệu tổng hợp có chuỗi xuống dòng, JSON giả, ký tự escape, timestamp sai và payload lớn. Kiểm tra record boundary, normalization, encoding ở dashboard và không cho chuỗi do client cung cấp trở thành trường actor/event type đáng tin.

### 14.4. Detection dẫn tới hành động tự động

Nếu alert dẫn đến khóa session, cô lập workload hoặc vô hiệu hóa API, test thêm cơ chế chống lạm dụng. Alert giả không được tự động gây khóa diện rộng hoặc tắt kiểm soát bảo mật. Có scope, threshold, cooldown, approval và audit cho phản ứng; kiểm tra quyền automation tuân thủ least privilege.

## 15. Alert routing và runbook

Một rule phát hiện đúng nhưng gửi tới một kênh không có người trực vẫn không đạt mục tiêu vận hành.

### 15.1. Thông tin alert cần có

- Rule ID và version, severity, lý do match.
- Actor/resource/tenant được phép hiển thị theo scope người nhận.
- Event ID, request/command ID, source reference.
- Thời điểm xảy ra, ingest, detect và delivery.
- Confidence và tình trạng thiếu dữ liệu nếu có.
- Owner, route, runbook, incident/correlation key.
- Dấu hiệu synthetic drill để tránh nhầm lẫn với sự cố thực.

Không đưa raw token, secret, password, dữ liệu cá nhân dư thừa vào notification.

### 15.2. Kiểm thử delivery và acknowledgement

Dùng test sink hoặc diễn tập có thông báo trước tới responder được phân công. Kiểm tra primary route, fallback, escalation khi không ack, dedup và anti-flood. Alert delivery phải có reference được truy xuất độc lập với dashboard. Cần tách chỉ số detection latency với acknowledgement/response latency.

### 15.3. Runbook theo loại rủi ro

Cross-tenant access cần kiểm tra authz policy, principal, resource scope. Export nhạy cảm cần kiểm tra job ID, object access và signed URL. IAM change cần kiểm tra principal, approval và transaction. Runbook phải nêu điều kiện khoanh vùng, quyền thao tác, bằng chứng cần giữ và tiêu chí khôi phục, không trao quyền quá rộng cho mọi responder.

## 16. Đưa kiểm thử detection vào CI/CD

Detection-as-code giúp version hóa rule, schema, fixture, routing và suppression; có thể review, chạy regression và rollback có kiểm soát.

~~~mermaid
flowchart TD
    A[Thay code/policy/rule] --> B[Schema lint]
    B --> C[Unit & golden-fixture tests]
    C --> D[Integration API → Audit]
    D --> E[Detection staging test]
    E --> F{Đạt gate?}
    F -->|Không| G[Chặn promotion, gắn owner]
    F -->|Có| H[Triển khai tăng dần]
    H --> I[Synthetic check được phê duyệt]
    I --> J[Coverage và latency report]
~~~

Nên chạy các bộ kiểm tra liên quan khi có thay đổi:

- Authentication, authorization, policy hoặc workload identity.
- API nhạy cảm, event type, schema, log/trace sampling.
- Collector, queue, storage, retention hoặc audit configuration.
- Detection threshold, suppression, enrichment và alert routing.
- Feature flag thay đổi luồng nghiệp vụ hoặc trust boundary.
- Artifact provenance, key rotation, IAM policy hoặc release controller.

Không đổi rule để hết báo động mà không đo lỗ hổng coverage tạo ra. Nếu cần suppression, đặt thời hạn, owner, lý do và theo dõi khoảng thời gian detector bị suy giảm.

## 17. Kiểm thử quyền riêng tư và khả năng chịu tải

### 17.1. Privacy-by-design

Sử dụng tenant, actor và dữ liệu giả. Kiểm tra redaction với secret giả, phân quyền dashboard theo tenant, ghi audit cho truy vấn nhạy cảm và hạn chế retention của dữ liệu thử. Không sao chép raw request body vào event chỉ để tiện debug.

Các trường nhạy cảm cần được tối thiểu hóa. Thay vì ghi nội dung export, có thể ghi export ID, dataset class, row count, object reference và trạng thái. Truy vấn liên tenant phải được authorization tại backend, không dựa vào bộ lọc UI.

### 17.2. Throughput và backpressure

Kiểm thử peak throughput theo traffic dự kiến, ingestion lag, memory/queue saturation và tỷ lệ drop. Debug trace có thể sampling nhưng event bảo mật bắt buộc cần chính sách bảo toàn riêng. Khi drop xảy ra phải đo được, cảnh báo được và có đường xử lý; không được bỏ event quan trọng im lặng.

Giới hạn số alert gửi ra ngoài để tránh paging flood nhưng không được xóa audit source tương ứng. Kiểm tra negative fixture dưới tải để phát hiện trường hợp rule tạo nhiều false positive khi volume tăng.

## 18. Phân tích FAIL theo tầng gốc

Khi không nhận alert, lần ngược từng tầng để xác định nguyên nhân.

~~~mermaid
flowchart TD
    A[Thiếu alert mong đợi] --> B{Stimulus có ground truth?}
    B -->|Không| X[BLOCKED / test không hợp lệ]
    B -->|Có| C{Event nguồn đúng?}
    C -->|Không| D[Instrumentation lỗi]
    C -->|Có| E{Collector nhận?}
    E -->|Không| F[Transport/ingestion lỗi]
    E -->|Có| G{Rule match?}
    G -->|Không| H[Schema/logic/window lỗi]
    G -->|Có| I{Alert được route?}
    I -->|Không| J[Delivery/ownership lỗi]
    I -->|Có| K[Kiểm tra correlation và timing]
~~~

| Triệu chứng | Giả thuyết cần kiểm tra | Nguồn xác nhận |
|---|---|---|
| API deny nhưng thiếu event | Lỗi instrumentation/authz hook | Policy source và outbox |
| Có outbox nhưng collector im lặng | Queue, retry hoặc ingestion lỗi | Backlog, offset, dead-letter |
| Actor sai | Tin header/body hoặc mất context | Verified principal |
| Event có nhưng rule không match | Schema drift, threshold, suppression | Rule version và fixture |
| Alert trùng | Retry, dedup key sai | Event/transaction ID |
| Alert sai tenant | Grouping thiếu tenant key | Authorization và group-by |
| Alert đến muộn | Lag, backlog, window lớn | Timestamp từng tầng |
| Pipeline down nhưng dashboard xanh | Health check độc lập thiếu | Synthetic và reconciliation |
| Alert không được tiếp nhận | Route/ack/escalation lỗi | Delivery/ack logs |

Khi lỗi thuộc producer hoặc trust boundary, sửa rule regex không giải quyết nguyên nhân. Sau khi sửa, chạy lại positive, negative và boundary test có liên quan.

## 19. Diễn tập end-to-end: quyền và xuất dữ liệu

Một bài diễn tập có thể dùng tenant giả, actor giả và dataset tổng hợp để xác minh chuỗi theo nhiều dịch vụ.

### 19.1. Điều kiện trước khi chạy

- Có scope, owner, kênh liên lạc và tiêu chí dừng.
- Actor/tenant/data thử được cách ly khỏi người dùng thật.
- Quyền và chính sách phục vụ test được kiểm tra trước.
- Rule ID, schema version và alert route được cố định cho lần chạy.
- Có ground truth source độc lập với detector.
- Có cleanup cho role, session, object, job và credential.
- Không tắt shared collector hoặc tạo tải phá hoại.

### 19.2. Chuỗi tình huống

| Bước | Stimulus | Ground truth | Kỳ vọng |
|---|---|---|---|
| S1 | User thử grant role vượt scope | AuthZ deny | Event denied, alert khi match policy |
| S2 | Admin thử grant với approval hợp lệ | Transaction commit | Event granted, không báo sai |
| S3 | Test rule với fixture invalid approval | Fixture đã gán nhãn | Alert phát hiện sai quy trình |
| S4 | Synthetic user khởi tạo export dữ liệu giả | Job accepted | Event requested đúng actor |
| S5 | Worker hoàn tất export | Object metadata | Event completed đúng executor |
| S6 | Event đến muộn trong queue thử | Source/ingest timestamp | Detection xử lý theo window |
| S7 | Alert tới test sink | Delivery ID | Route, severity, evidence đúng |
| S8 | Dọn dữ liệu và thu hồi role | State kiểm chứng | Audit cleanup và không còn quyền thử |

S3 là test detector với fixture; không phải hướng dẫn bypass policy trong production. Nếu muốn kiểm tra đường control thật, phải chứng minh policy ngăn grant trái phép thay vì tìm cách tạo thay đổi nguy hiểm.

### 19.3. Mẫu kết quả

~~~yaml
run_id: DET-RUN-2026-12-03-01
test_id: DET-AUTHZ-005
environment: staging
rule_id: D-CROSS-TENANT-ACCESS
rule_version: v3
ground_truth:
  decision: deny
  mutation_committed: false
  source_ref: authz_test_22
observed:
  audit_ref: audit_test_83
  collector_ingested: true
  rule_matched: true
  alert_ref: alert_test_12
  route: security-test-sink
timing_ms:
  truth_to_alert: 7600
checks:
  actor_provenance: pass
  event_semantics: pass
  event_integrity: pass
  alert_routing: pass
  cleanup: pass
result: PASS
limitations:
  - "Chỉ kiểm tra synthetic actor/tenant trong staging"
~~~

PASS trong ví dụ chỉ có ý nghĩa nếu các reference thực tồn tại và đã được đối chiếu. Không tự khai kết quả pass khi thiếu bằng chứng.

## 20. Checklist review kiến trúc và vận hành

### 20.1. Trước release

- [ ] Có threat model và catalog scenario phát hiện.
- [ ] Scenario quan trọng có owner, stimulus và ground truth độc lập.
- [ ] Actor, tenant, producer, resource, policy và outcome có semantics rõ.
- [ ] Trust boundary đã được kiểm thử bằng case spoofing.
- [ ] Rule version, fixture, threshold và cửa sổ được kiểm soát.
- [ ] Có positive, negative, boundary và integration tests.
- [ ] Có end-to-end test phù hợp cho luồng rủi ro cao.
- [ ] Có watchdog và reconciliation khi telemetry im lặng.
- [ ] Audit pipeline có durability, backlog/lag alert và degraded mode.
- [ ] Alert route, runbook, privacy và access control được kiểm tra.

### 20.2. Trong diễn tập

- [ ] Kịch bản có phạm vi và dữ liệu tổng hợp an toàn.
- [ ] Stimulus xảy ra và được xác minh bằng ground truth.
- [ ] Control outcome giữ đúng bất biến bảo mật.
- [ ] Event đúng schema, nguồn và danh tính đã kiểm chứng.
- [ ] Collector lưu event và đo được ingest lag.
- [ ] Rule match đúng; negative case không báo sai.
- [ ] Alert tới route, có evidence và trạng thái ack.
- [ ] Detection latency được đo theo clock/time origin rõ.
- [ ] Cleanup hoàn tất và được xác minh.

### 20.3. Sau diễn tập

- [ ] Trạng thái PASS/FAIL/BLOCKED/PARTIAL có bằng chứng.
- [ ] Coverage matrix được cập nhật theo scenario.
- [ ] Ghi rõ nguồn dữ liệu thiếu và giới hạn kiểm chứng.
- [ ] Lỗi có owner, nguyên nhân gốc và tiêu chí khắc phục.
- [ ] Negative regression được chạy sau sửa lỗi.
- [ ] Rule và runbook được version hóa/đánh giá lại.
- [ ] Dữ liệu thử được lưu/xóa theo privacy policy.

## 21. Bài tập tình huống

### A. Collector im lặng trong 20 phút

Ứng dụng vẫn trả HTTP 200 và producer heartbeat báo ổn, nhưng không có event bảo mật mới trong audit store.

**Yêu cầu:** thiết kế phép thử và cơ chế cảnh báo.

**Gợi ý:** dùng synthetic transaction có event bắt buộc, đối soát mutation/outbox với collector, đo lag và event-age; thêm watchdog độc lập. Không đánh đồng heartbeat với bảo đảm audit thực sự có dữ liệu.

### B. MTTD tốt nhưng bỏ sót nhiều sự cố

Bảng điều khiển ghi MTTD = 4 giây trên 20 alert. Một đợt diễn tập có 30 tình huống, trong đó 10 case không phát alert.

**Yêu cầu:** đánh giá tuyên bố “khả năng phát hiện gần như tức thời”.

**Gợi ý:** MTTD chỉ đo các case đã được phát hiện, còn 10 case là vùng thiếu coverage hoặc false negative cần điều tra. Báo cả recall/coverage, p95 latency và số test BLOCKED.

### C. Actor giả mạo trong event

Client thêm actor_id=admin vào JSON trong khi access token thuộc user ít quyền. Rule “admin thao tác trái giờ” báo alert.

**Yêu cầu:** xác định lỗi gốc và test hồi quy.

**Gợi ý:** producer lấy actor từ payload không đáng tin. Chuyển sang verified security context; thêm case giả header/body và negative test để không quy trách nhiệm sai.

### D. Event đến muộn và trùng

Rule đếm 5 lần deny trong 2 phút, nhưng 2 sự kiện được retry với cùng ID và một sự kiện đến trễ.

**Yêu cầu:** định nghĩa test boundary.

**Gợi ý:** kiểm tra event ID ổn định, dedup, event-time window, allowed lateness, state persistence và group-by tenant/principal.

### E. Alert bị điều hướng sai

Một người có quyền sửa configuration chuyển cảnh báo export nhạy cảm sang kênh không có on-call.

**Yêu cầu:** đề xuất kiểm soát và test.

**Gợi ý:** đặc quyền tối thiểu, approval, audit change, independent config watcher, test delivery, escalation timeout và không cho cùng một chủ thể vừa sửa route vừa xóa audit.

### F. Test production có nguy cơ ảnh hưởng khách hàng

Một nhóm muốn export dữ liệu người dùng thật để tạo alert, nhưng chưa có phạm vi/retention và cleanup.

**Yêu cầu:** chọn đường thử có bằng chứng nhưng an toàn.

**Gợi ý:** dùng synthetic tenant và dataset, test sink, API/job giống production, có stop condition và cleanup; chỉ cân nhắc validation production khi được ủy quyền và có thiết kế giới hạn tác động.

### G. Fail-safe khi audit mất kết nối

Collector offline, nhưng service quản lý quyền vẫn commit role admin; event chỉ lưu trong bộ nhớ tiến trình và mất khi restart.

**Yêu cầu:** phân tích điểm sai và đề xuất phép thử.

**Gợi ý:** kiểm tra transaction/outbox atomicity hoặc cơ chế durable buffer tương đương, fail-closed cho mutation đặc quyền theo policy, retry/idempotency, báo trạng thái degraded và kiểm chứng không có mutation không audit.

## 22. Kết luận

Kiểm thử khả năng phát hiện biến **observability** thành một năng lực có thể chứng minh. Công việc bắt đầu từ threat model và bất biến bảo mật, xác định ground truth, thiết kế stimulus an toàn, rồi đo từng tầng từ security control, event, collector, detection rule đến alert và runbook. Positive test, negative test, boundary test, diễn tập end-to-end và failure injection đều cần thiết để thấy đúng cả khả năng hoạt động lẫn giới hạn.

Một hệ thống được thiết kế an toàn phải **nhận biết khi khả năng quan sát đang suy giảm**. Không có event không có nghĩa là không có rủi ro; alert không tự chứng minh nghiệp vụ đã xảy ra. Khi kết quả có coverage, latency, độ tin cậy nguồn, giới hạn và bằng chứng tái lập, nhóm kỹ thuật mới có thể cải thiện phát hiện, bảo vệ trust boundary và duy trì nguyên tắc đặc quyền tối thiểu, mặc định an toàn qua mỗi lần phát hành.
