# Thử nghiệm giải pháp bằng cùng hành trình và tiêu chí nghiệm thu

## 1. Vì sao phải thử nghiệm bằng cùng một hành trình?

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, **Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn (*golden paths*). Khi lựa chọn giải pháp, một portal demo đẹp, danh sách tính năng dài hoặc lời hứa tích hợp chưa đủ chứng minh platform có thể giải quyết công việc thật. Cần kiểm tra các phương án trong cùng điều kiện, cùng người dùng, cùng dữ liệu đại diện và cùng tiêu chí nghiệm thu.

**Comparative proof of concept (PoC)** là thử nghiệm có thiết kế để so sánh hai hay nhiều phương án dựa trên một hoặc nhiều hành trình developer thực tế. Mỗi phương án nhận cùng đầu vào, thực hiện cùng tác vụ, tuân thủ cùng policy và tạo ra bằng chứng có thể đối chiếu. Kết quả cần cho biết phương án nào đáp ứng yêu cầu, phương án nào còn gap, mức độ tin cậy của bằng chứng và chi phí để đưa vào vận hành.

Ví dụ, nếu một nhóm muốn kiểm tra khả năng tạo service mới, tất cả phương án phải bắt đầu từ cùng một persona và kết thúc ở cùng outcome: một service staging được tạo, có owner, repository, pipeline, resource, secret binding và liên kết observability theo policy. Nếu phương án A chỉ demo tạo repository còn phương án B chạy hết provisioning và deploy, điểm số sẽ không thể so sánh công bằng.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Chọn journey và cohort phù hợp cho comparative PoC.
2. Xây baseline và xác định điều kiện thử nghiệm chung.
3. Viết acceptance criteria có thể quan sát và đo lường.
4. Tách mandatory gates khỏi scored criteria.
5. Thiết kế test cases cho happy path, negative path và failure recovery.
6. Thu thập evidence có thể truy vết và so sánh.
7. Kiểm soát bias, khác biệt môi trường và vendor-led demos.
8. Tổng hợp kết quả thành recommendation và decision record.

## 2. PoC phải trả lời quyết định nào?

Trước khi chọn công cụ hoặc dựng môi trường, viết rõ quyết định mà PoC sẽ hỗ trợ. PoC không nên là một dự án thử nghiệm công nghệ không có câu hỏi kết thúc.

### 2.1. Câu hỏi quyết định

Ví dụ:

- Backstage có giúp developer hoàn thành journey tạo service mới tốt hơn portal hiện tại không?
- Hai sản phẩm có cùng đáp ứng các mandatory security gates không?
- Mô hình hybrid có giảm effort tích hợp so với tự xây toàn bộ không?
- Workflow engine nào xử lý timeout và partial provisioning đáng tin cậy hơn?
- Catalog nào giữ được owner, dependency và freshness khi dữ liệu đến từ nhiều nguồn?
- API/plugin model nào cho phép thêm connector mà không sửa core?
- Phương án nào có TCO và operating model phù hợp trong ba năm?

### 2.2. Phân biệt PoC, prototype, pilot và production

| Hoạt động | Mục đích | Bằng chứng điển hình |
| --- | --- | --- |
| Prototype | Khám phá UX hoặc tính khả thi ban đầu | Mockup, skeleton, technical spike |
| PoC | Kiểm chứng giả thuyết và requirement quan trọng | Test report, integration run, failure evidence |
| Pilot | Dùng với developer thật trong phạm vi giới hạn | Task outcomes, support load, reliability |
| Production | Vận hành chính thức theo SLO và governance | Operational metrics, on-call, audit, DR |

PoC thành công không đồng nghĩa platform production-ready. Cần có điều kiện chuyển tiếp riêng.

### 2.3. Không thử nghiệm mọi thứ cùng lúc

Chọn một quyết định có phạm vi rõ. Nếu đang so sánh catalog, không cần xây cả provisioning platform. Nếu đang so sánh orchestration, giữ portal và template giống nhau. Phân lập biến cần kiểm tra giúp kết quả dễ giải thích.

### 2.4. Hypothesis và falsifiable outcome

Viết giả thuyết có thể bị bác bỏ:

**Giả thuyết:** Phương án B giúp developer hoàn tất journey tạo service staging trong thời gian ngắn hơn baseline, đồng thời đáp ứng authorization, secret handling và audit.

Giả thuyết cần chỉ rõ:

- Đối tượng thử nghiệm.
- Hành trình và trigger.
- Outcome đo lường.
- Điều kiện an toàn bắt buộc.
- Mốc baseline.
- Ngưỡng chấp nhận.
- Bằng chứng có thể xác minh.

Tránh giả thuyết chung như “giải pháp dễ dùng hơn” hoặc “tích hợp tốt hơn” nếu chưa định nghĩa cách đo.

## 3. Chọn journey đại diện

Journey là trục chính của comparative PoC. Chọn hành trình có tần suất, impact và độ đại diện đủ cao để kết quả có giá trị cho quyết định.

### 3.1. Tiêu chí chọn journey

- Có developer persona và trigger rõ.
- Đang có pain point đo được.
- Liên quan tới capability quan trọng của IDP.
- Có thể tái tạo trong test environment.
- Có thể hoàn thành trong thời gian PoC.
- Có thể kiểm tra cả success và failure.
- Có owner cho các hệ thống phụ thuộc.

### 3.2. Journey mẫu: tạo service mới

**Persona:** application developer thuộc một team đã có quyền tạo service.

**Trigger:** team cần một API mới để triển khai staging.

**Outcome:** developer có service được tạo theo chuẩn, có owner, repository, pipeline, resource và trạng thái quan sát được.

Các bước:

1. Đăng nhập bằng organization identity.
2. Tìm và chọn template được hỗ trợ.
3. Nhập tên service, owner, runtime và system.
4. Khởi tạo repository và catalog entity.
5. Cấp resource staging qua provisioning workflow.
6. Tạo workload identity và secret binding.
7. Build/test/deploy qua CI/CD.
8. Xem trạng thái, dashboard, logs và runbook.

### 3.3. Journey khác có thể thử

- Tìm owner và dependency khi xử lý incident.
- Thay đổi template hoặc nâng version service.
- Tạo environment preview có TTL.
- Rotate credential/certificate.
- Thực hiện decommission service.
- Đăng ký một legacy service vào catalog.
- Thêm một connector hoặc plugin.

Không gộp nhiều journey không liên quan vào một bài test rồi chấm một điểm tổng. Có thể dùng một primary journey và vài supporting scenarios.

### 3.4. Chọn cohort developer

Cohort nên đại diện cho:

- Người mới với platform.
- Developer đã quen toolchain hiện tại.
- Một team service type phổ biến.
- Một team có nhu cầu hơi khác biệt.
- Người không tham gia xây PoC.

Nếu chỉ dùng platform engineers hoặc vendor demo team, usability và support burden sẽ bị đánh giá quá lạc quan.

### 3.5. Xác định task boundary

Đặt điểm bắt đầu và kết thúc cụ thể. Ví dụ:

- Start: developer nhận yêu cầu tạo service và được cung cấp quyền hợp lệ.
- End: deployment staging thành công, catalog hiển thị owner/resource/deployment status và developer tìm được dashboard/runbook.

Không thay đổi boundary giữa các phương án.

## 4. Xây baseline trước khi thử nghiệm

Baseline mô tả trạng thái hiện tại để biết giải pháp có cải thiện thực sự hay không. Không có baseline, nhóm chỉ có thể nói PoC chạy được, chưa thể nói tốt hơn.

### 4.1. Baseline metrics

- Elapsed time từ trigger tới outcome.
- Active developer time.
- Waiting time.
- Số manual handoffs/tickets.
- Số bước và hệ thống phải truy cập.
- Task success rate.
- Retry/rework rate.
- Support requests.
- Security/policy exceptions.

### 4.2. Phân biệt active time và waiting time

Elapsed time gồm thời gian developer thao tác, thời gian chờ approval, queue, provider và người hỗ trợ. Nếu chỉ đo active time, nhóm có thể bỏ sót bottleneck chính. Nếu chỉ đo elapsed time, một provider outage ngoài phạm vi có thể làm sai lệch kết quả.

Ghi riêng:

- Developer active time.
- Automated processing time.
- Approval waiting time.
- External dependency waiting time.
- Rework/retry time.

### 4.3. Thu thập baseline

Nguồn dữ liệu có thể gồm:

- Quan sát task thực tế.
- Ticket/ITSM timestamps.
- CI/CD pipeline history.
- Provisioning logs.
- Support tickets.
- Developer interviews/surveys.
- Catalog quality reports.

Ghi source, period, sample size và known bias. Không suy baseline từ một trường hợp đặc biệt.

### 4.4. Baseline cho service discovery

Nếu journey là tìm owner/dependency, đo:

- Thời gian tìm đúng owner.
- Số lần chuyển team.
- Tỷ lệ metadata đúng.
- Tỷ lệ entity stale/orphaned.
- Số bước từ service tới runbook/dashboard.

### 4.5. Baseline cho service creation

Đo:

- Thời gian từ request tới first successful deploy.
- Số ticket thủ công.
- Số thao tác lặp lại.
- Tỷ lệ service có owner/monitoring/secret binding.
- Tỷ lệ lỗi cấu hình ban đầu.

### 4.6. Không dùng baseline thiếu tương đương

Nếu baseline service dùng VM còn PoC dùng Kubernetes, khác biệt runtime có thể làm kết quả không công bằng. Chọn service archetype tương đương hoặc ghi rõ yếu tố gây nhiễu và không so sánh trực tiếp.

## 5. Viết acceptance criteria có thể kiểm chứng

Acceptance criteria là điều kiện để xác định một journey hoặc capability đã đạt. Mỗi tiêu chí phải có trạng thái pass/fail hoặc cách đo rõ ràng.

### 5.1. Cấu trúc criterion

Một criterion nên gồm:

- ID.
- Journey stage.
- Requirement.
- Expected behavior.
- Preconditions.
- Test steps.
- Pass/fail rule.
- Evidence.
- Owner/reviewer.

### 5.2. Ví dụ acceptance criteria

**AC-01 — Authentication:** Developer đăng nhập bằng identity tổ chức và được ánh xạ đúng group/team.

**Pass:** user hợp lệ truy cập được; user không hợp lệ bị từ chối; identity/group mapping có evidence.

**AC-02 — Service ownership:** Service mới được tạo với owner hợp lệ.

**Pass:** catalog entity trỏ tới group tồn tại; user ngoài team không thể sửa metadata restricted.

**AC-03 — Provisioning:** Workflow tạo resource staging qua API/IaC đã duyệt.

**Pass:** provider resource tồn tại, operation có trạng thái cuối, resource reference và audit event.

**AC-04 — Secret safety:** Secret được bind bằng reference.

**Pass:** secret value không xuất hiện trong catalog, task logs, CI logs, traces hoặc response.

**AC-05 — Deployment:** Pipeline deploy được service vào staging.

**Pass:** CI/CD là nguồn trạng thái; catalog hiển thị deployment reference và timestamp.

### 5.3. Định nghĩa pass/fail chính xác

Không dùng câu như:

- “API hoạt động tốt”.
- “Giao diện thân thiện”.
- “Có hỗ trợ Kubernetes”.
- “Có bảo mật”.

Thay bằng:

- API trả đúng schema, status và error behavior trong test suite.
- Developer cohort hoàn tất task mà không cần hướng dẫn từng bước.
- Resource được provision vào namespace/account đã chỉ định.
- Request cross-team bị từ chối ở backend và có audit.

### 5.4. Threshold và target

Threshold phải được thống nhất trước khi chạy PoC. Ví dụ:

- 100% mandatory security tests pass.
- Ít nhất 4/5 developer hoàn thành primary task không cần facilitator intervention.
- Catalog entity có owner và repository reference trong mọi run thành công.
- Không có secret marker trong bất kỳ output được scan nào.
- Provider timeout được reconcile mà không tạo duplicate resource.

Các ngưỡng này chỉ là ví dụ. Dùng baseline, risk appetite và sample size của tổ chức để đặt target phù hợp.

## 6. Tách mandatory gates khỏi scored criteria

Một điểm usability cao không thể bù cho việc lộ secret hoặc thiếu authorization bắt buộc. Trước khi tính điểm tổng, xác định điều kiện pass/fail.

### 6.1. Mandatory gates

- Organization SSO/identity.
- Scoped authorization.
- Secret-safe execution.
- Audit cho privileged actions.
- Data residency/retention theo policy.
- Integration bắt buộc.
- Có cách revoke/disable credential hoặc extension.
- Có thể export dữ liệu cần giữ.

### 6.2. Scored criteria

- Task completion time.
- Developer effort và satisfaction.
- Catalog usability.
- Template flexibility.
- API consistency.
- Integration depth.
- Failure recovery.
- Plugin extensibility.
- Operability.
- TCO.

### 6.3. Gate result phải có evidence

Mỗi gate ghi:

- Pass/fail/not tested.
- Test ID.
- Environment.
- Evidence reference.
- Reviewer.
- Gap/remediation nếu fail.

Không đánh dấu pass chỉ vì vendor nói feature có hỗ trợ.

### 6.4. Không dùng “not tested” như “pass”

Nếu một mandatory gate chưa test, phương án chưa đủ điều kiện được xem là đạt. Có thể tiếp tục PoC để thu bằng chứng nhưng phải thể hiện rõ trạng thái.

## 7. Giữ điều kiện thử nghiệm giống nhau

Comparative PoC chỉ đáng tin khi các phương án nhận cùng điều kiện. Những khác biệt không kiểm soát có thể làm sai thứ hạng.

### 7.1. Các yếu tố cần cố định

- Persona và cohort.
- Journey boundary.
- Service archetype/template input.
- Environment và resource quota.
- Identity/groups/permissions.
- Provider APIs và test accounts.
- Dataset/catalog entities.
- Network conditions.
- Acceptance criteria.
- Time budget và facilitator support.

### 7.2. Dataset chung

Chuẩn bị dữ liệu đại diện:

- Teams và groups.
- Service entities.
- Templates.
- Dependencies/resources.
- Existing repositories.
- Environment definitions.
- Policy rules.
- Test users/roles.

Dataset phải đủ để thử cả positive và negative access. Không dùng dữ liệu nhạy cảm thật nếu không cần.

### 7.3. Environment parity

Nếu các phương án chạy ở môi trường khác nhau, ghi:

- CPU/memory/storage.
- Network latency/connectivity.
- Provider quotas.
- API rate limits.
- Database size/index state.
- Plugin versions.
- Cache warm/cold state.

Không nên để một phương án chạy trên máy mạnh hơn hoặc dùng mock trong khi phương án khác gọi provider thật mà không ghi rõ.

### 7.4. Giữ integration scope tương đương

Nếu một phương án dùng real SCM, CI/CD và cloud còn phương án khác dùng mock, không so sánh trực tiếp integration depth. Có thể chia test thành:

- UX/prototype test với mocks.
- Contract test với sandbox APIs.
- End-to-end test với real integrations.

Ghi riêng kết quả từng lớp.

### 7.5. Phân bổ facilitator support

Facilitator chỉ cung cấp cùng mức trợ giúp cho mọi phương án. Ghi số lần và loại can thiệp. Nếu vendor trực tiếp làm thay thao tác, đánh dấu run là vendor-assisted, không tính như self-service task completion.

## 8. Test plan theo lớp

Một PoC có thể dùng nhiều lớp test. Mỗi lớp trả lời một loại câu hỏi và có giới hạn riêng.

### 8.1. UX/task test

Developer tự thực hiện task. Quan sát thời gian, lỗi, bước thừa, điểm không hiểu và nhu cầu hỗ trợ.

### 8.2. API/contract test

Kiểm schema, auth, status codes, error handling, versioning, pagination và idempotency.

### 8.3. Integration test

Gọi SCM, CI/CD, IAM, secrets, cloud/Kubernetes và observability thật hoặc sandbox được kiểm soát.

### 8.4. Security test

Kiểm cross-team access, privilege escalation, secret leakage, plugin permissions, audit và token scope.

### 8.5. Reliability/failure test

Kiểm timeout, rate limit, provider outage, duplicate events, partial failure, retry, cancellation và reconciliation.

### 8.6. Performance/load test

Kiểm search latency, catalog processing, concurrent workflows, API throughput và plugin resource usage.

### 8.7. Operations test

Kiểm deploy/upgrade/rollback, backup/restore, monitoring, alert routing và runbook.

### 8.8. Economic test

Ghi effort setup, customization, maintenance, support và usage-based pricing. Không chỉ dùng số phút demo làm estimate TCO.

## 9. Happy path test

Happy path chứng minh hành trình cơ bản có thể hoàn tất trong điều kiện hợp lệ.

### 9.1. Test case mẫu

~~~yaml
test:
  id: HP-001
  name: create-service-and-deploy-staging
  persona: application-developer
  preconditions:
    - user_is_authenticated
    - user_belongs_to_team_orders
    - approved_template_is_available
    - staging_environment_is_ready
  steps:
    - select_template
    - enter_service_metadata
    - create_repository
    - register_catalog_entity
    - request_provisioning
    - bind_workload_identity
    - run_pipeline
    - verify_deployment
    - inspect_catalog_and_dashboard
  expected:
    - service_has_valid_owner
    - repository_is_created
    - resource_is_provisioned
    - secret_is_not_exposed
    - deployment_is_successful
    - catalog_status_is_fresh
~~~

### 9.2. Bằng chứng cần thu

- User/task ID đã pseudonymize.
- Start/end timestamps.
- Operation IDs.
- Repository/resource references.
- Pipeline/deployment references.
- Catalog entity snapshot.
- Audit event IDs.
- Task success/failure.
- Facilitator interventions.

### 9.3. Không chỉ ghi kết quả cuối

Nếu task thất bại ở bước provision, cần biết request đã được authorize chưa, provider có tạo resource một phần không, workflow có reconcile không và developer nhận được thông báo gì. Kết quả cuối không đủ để hiểu chất lượng hành trình.

## 10. Negative và authorization tests

Negative tests kiểm tra platform từ chối request sai hoặc không được phép theo cách có thể dự đoán.

### 10.1. Test cases

- User không thuộc team không được tạo service dưới owner của team khác.
- Developer không có production permission không thể deploy production.
- Plugin không thể gọi admin API.
- Request thiếu required field bị validation từ chối.
- Template reference không được phép bị từ chối.
- Credential expired/invalid không được dùng.
- Entity restricted không bị lộ qua search/API.
- Request lặp không tạo duplicate side effect.

### 10.2. Acceptance

- Deny được enforce server-side.
- Response không tiết lộ thông tin nhạy cảm.
- Reason code đủ để developer hiểu next action.
- Audit ghi actor, target, action và decision.
- Không có side effect ngoài ý muốn.

### 10.3. Negative test matrix

| Actor | Action | Target | Expected |
| --- | --- | --- | --- |
| Team A developer | Read | Team A service | Allow |
| Team A developer | Read | Restricted Team B service | Deny |
| Team A developer | Provision | Team B account | Deny |
| Team A developer | Deploy | Production without approval | Deny |
| Plugin identity | Call admin endpoint | Platform config | Deny |
| Expired identity | Create resource | Staging | Deny |

### 10.4. Kiểm tra side effects

Sau mỗi deny, kiểm inventory và audit để bảo đảm không có repository, resource, secret binding hoặc deployment nào được tạo một phần.

## 11. Failure, recovery và resilience tests

Một giải pháp chỉ hoạt động khi mọi provider khỏe mạnh chưa chứng minh được độ tin cậy. IDP điều phối nhiều hệ thống nên cần thử các lỗi có thể xảy ra ở từng boundary.

### 11.1. Provider timeout

Tạo tình huống provider đã nhận request nhưng response timeout. Kiểm:

- Operation state có chuyển sang unknown/pending/reconciling không?
- Retry có idempotent không?
- Có query provider để xác định resource đã tạo không?
- Developer có nhận được trạng thái chính xác không?
- Có duplicate resource không?

### 11.2. Partial failure

Ví dụ repository được tạo nhưng provisioning namespace thất bại. Kiểm:

- Workflow ghi nhận step đã thành công/thất bại.
- Compensation hoặc forward recovery có được định nghĩa.
- Retry không tạo repository duplicate.
- Catalog phản ánh trạng thái partial.
- Developer biết next action và owner.

### 11.3. Rate limiting

Giả lập HTTP 429 hoặc provider throttling. Kiểm backoff, retry-after, queue pressure và fairness giữa team. Không retry liên tục làm tăng tải.

### 11.4. Dependency outage

Lần lượt làm gián đoạn catalog, SCM, CI/CD, secret manager hoặc cloud API trong test environment. Kiểm degradation và khả năng phục hồi.

### 11.5. Worker/process restart

Restart workflow worker khi operation đang chạy. Kiểm durable state, lease/lock, duplicate handling và recovery.

### 11.6. Cancellation

Developer cancel khi một số side effects đã xảy ra. Kiểm cancellation semantics, compensation và trạng thái resource cuối.

### 11.7. Acceptance

- Operation state không mất.
- Không có duplicate side effects ngoài policy.
- Partial state được hiển thị chính xác.
- Recovery có thể quan sát và audit.
- Retry/cancel có semantics rõ.
- Failure của một provider không làm nghẽn mọi workflow.

## 12. Data, catalog và consistency tests

Catalog có thể phản ánh trễ trạng thái từ provider. PoC cần kiểm tra source of truth, freshness, duplicate handling và reconciliation.

### 12.1. Data tests

- Tạo entity từ template.
- Ingest entity từ repository.
- Đồng bộ owner/group.
- Đồng bộ deployment status.
- Cập nhật dependency.
- Rename repository/service.
- Xóa/archive resource.
- Phát hiện entity orphaned.

### 12.2. Consistency tests

- Producer và catalog có cùng immutable ID/reference không?
- Update event có thể đến duplicate hoặc out-of-order không?
- Catalog có thể resync sau outage không?
- Source deletion có xóa entity hoặc tạo tombstone đúng policy không?
- Stale state có được đánh dấu không?

### 12.3. Freshness criteria

Đặt threshold cho từng loại dữ liệu. Ví dụ deployment status cần cập nhật nhanh hơn metadata mô tả service. Không áp một freshness target chung cho tất cả field.

### 12.4. Data quality metrics

- Required-field completeness.
- Owner validity.
- Relationship validity.
- Duplicate entity rate.
- Stale entity rate.
- Reconciliation success.
- Source coverage.

### 12.5. Evidence

Giữ entity snapshots, source references, timestamps, event IDs và reconciliation logs đã redact. Không dùng screenshot làm bằng chứng duy nhất nếu có thể thu structured data.

## 13. API, plugin và extensibility tests

Nếu extensibility là tiêu chí quan trọng, cần chứng minh thêm capability mới qua supported extension point mà không sửa core.

### 13.1. API tests

- API coverage cho lifecycle actions.
- OpenAPI/schema validation.
- Version compatibility.
- Error and pagination semantics.
- AuthN/AuthZ.
- Idempotency.
- Rate limiting.
- Deprecation/consumer migration.

### 13.2. Plugin tests

- Install/disable/upgrade/rollback.
- Manifest validation.
- Permission enforcement.
- Sandbox/resource limits.
- Network egress restrictions.
- Dependency scanning/signature verification.
- Plugin crash/timeout isolation.
- Compatibility với platform core.

### 13.3. Contract tests

- Schema backward/forward compatibility.
- Consumer-driven contract verification.
- Event duplicate/out-of-order/replay.
- Unknown optional field/enum behavior.
- Workflow state transition.
- Provider error mapping.

### 13.4. Acceptance

- Extension chạy qua API/plugin contract được hỗ trợ.
- Không phải sửa/fork core.
- Quyền được giới hạn và audit.
- Upgrade/rollback được chứng minh.
- Failure không ảnh hưởng toàn platform.
- Có owner, documentation và support path.

## 14. Performance và scalability tests

Performance test cần phản ánh workload dự kiến. Một portal có thể nhanh với vài chục entity nhưng chậm khi catalog có hàng chục nghìn component và nhiều plugin cùng tải dữ liệu.

### 14.1. Workload model

Xác định:

- Số developer concurrent.
- Số catalog entities và relationships.
- Số repository/source locations.
- Tần suất refresh/ingestion.
- Số workflow executions đồng thời.
- API request rate.
- Plugin calls và external API quotas.
- Search query patterns.

### 14.2. Các phép đo

- Portal page load và interaction latency.
- Catalog query/search latency.
- Catalog processing throughput và lag.
- Scaffolder task queue age.
- Workflow duration.
- API p50/p95/p99 latency.
- Error/throttle rate.
- CPU/memory/DB connections.
- Recovery time sau burst hoặc outage.

### 14.3. Test scenarios

- Normal load theo giờ làm việc.
- Concurrent onboarding burst.
- Catalog full refresh.
- Search trên dataset lớn.
- Nhiều Scaffolder tasks cùng lúc.
- Provider throttling.
- Plugin chậm hoặc lỗi.
- Recovery sau queue backlog.

### 14.4. Fair comparison

Giữ dataset, concurrency, provider quota và test duration giống nhau. Warm-up/cache state cần được kiểm soát. Nếu một phương án cần scale lớn hơn để đạt cùng SLO, ghi cả latency lẫn resource cost.

### 14.5. Không tối ưu benchmark giả

Đừng dùng dataset quá nhỏ, cache đã warm cho một phương án hoặc mock external API để tạo kết quả đẹp. Benchmark cần đại diện cho production pattern và có thể lặp lại.

## 15. Operational readiness tests

PoC cần kiểm tra liệu đội platform có thể triển khai, quan sát, nâng cấp và khôi phục hệ thống hay không.

### 15.1. Deployment

- Có pipeline build/deploy tái lập.
- Config tách khỏi code.
- Secrets được inject qua secure mechanism.
- Health/readiness checks.
- Resource requests/limits.
- Rollback version.
- Database migration strategy.

### 15.2. Observability

- Metrics cho API, workflow, catalog và plugin.
- Structured logs có correlation ID.
- Distributed traces qua connector boundaries.
- Redaction trước khi persistence.
- Dashboard và alert có owner.
- Runbook cho các lỗi thường gặp.

### 15.3. Backup và recovery

- Backup catalog/config/operation state cần giữ.
- Restore test trong môi trường đại diện.
- Xác định RPO/RTO phù hợp.
- Kiểm consistency sau restore.
- Có quy trình khôi phục plugin registry và secrets references.

### 15.4. Upgrade/rollback

- Nâng platform core.
- Nâng plugin.
- Nâng template.
- Nâng API/schema version.
- Rollback khi migration lỗi.
- Xác minh consumer compatibility.

### 15.5. Supportability

Kiểm ai nhận alert, ai xử lý lỗi connector, ai làm việc với vendor và thời gian cần để xác định root cause. Một PoC chỉ có người xây dựng hiểu cách debug chưa chứng minh supportability.

## 16. Đo usability và developer effort

Developer experience nên được đánh giá bằng quan sát task và kết quả, không chỉ hỏi người dùng thích giao diện nào.

### 16.1. Task observation

Facilitator đưa cùng một task cho từng participant. Ghi:

- Task completion.
- Elapsed time.
- Active time.
- Số lần cần trợ giúp.
- Sai sót và retry.
- Điểm dừng hoặc abandon.
- Mức tự tin khi hoàn thành.

### 16.2. Think-aloud

Khuyến khích participant nói điều họ đang tìm, hiểu và mong đợi. Không hướng dẫn thao tác ngay khi họ gặp khó; ghi lại nơi UI, label, error hoặc workflow state gây nhầm lẫn.

### 16.3. Facilitator intervention

Phân loại:

- Không cần hỗ trợ.
- Nhắc lại task.
- Gợi ý vị trí.
- Giải thích terminology.
- Chỉ dẫn từng bước.
- Facilitator thực hiện thay.

Chỉ các run có mức hỗ trợ tương đương mới nên được so sánh như self-service.

### 16.4. Post-task survey

Hỏi ngắn về:

- Mức dễ tìm đúng action.
- Mức rõ ràng của trạng thái.
- Mức tự tin về kết quả.
- Effort cảm nhận.
- Khả năng tự xử lý lỗi.

Survey bổ sung cho observation, không thay thế nó.

### 16.5. Sample size và giới hạn

PoC nhỏ có thể phát hiện usability issues lớn nhưng không đủ đại diện thống kê cho mọi developer. Ghi số participant, kinh nghiệm, service archetype và độ biến thiên. Không tuyên bố một khác biệt nhỏ là có ý nghĩa thống kê nếu sample không đủ.

## 17. Thu thập và quản lý evidence

Evidence giúp reviewer xác minh kết luận mà không phải tin vào người trình bày. Mỗi claim quan trọng cần liên kết tới một bằng chứng có nguồn và thời điểm.

### 17.1. Evidence types

- Structured test result.
- API request/response đã redact.
- Workflow trace.
- Provider resource reference.
- Audit event.
- Catalog snapshot.
- CI/CD run/deployment ID.
- Metrics/dashboard export.
- Task observation notes.
- Developer survey.
- Cost estimate và pricing quote.
- Runbook/restore/upgrade result.

### 17.2. Evidence record

Một evidence record nên ghi:

- Evidence ID.
- Requirement/test ID.
- Option under test.
- Environment/build/plugin version.
- Timestamp.
- Actor/cohort đã pseudonymize.
- Source/reference.
- Result.
- Reviewer.
- Limitations.

### 17.3. Evidence chain

Có thể truy vết từ decision criterion tới acceptance criterion, test run và evidence:

~~~mermaid
flowchart LR
    C[Decision criterion] --> A[Acceptance criterion]
    A --> T[Test case]
    T --> R[Test run]
    R --> E[Evidence artifact]
    E --> S[Score and confidence]
    S --> D[Decision record]
~~~

### 17.4. Evidence integrity

- Giữ artifact gốc hoặc reference immutable.
- Ghi tool/build/version.
- Redact secrets và sensitive data trước khi lưu.
- Không chỉnh sửa screenshot để thay đổi kết quả.
- Ghi test rerun và lý do.
- Tách raw evidence khỏi analyst interpretation.

### 17.5. Evidence retention

Đặt retention theo decision lifecycle, security policy và privacy. Không lưu payload nhạy cảm chỉ để giữ bằng chứng. Có thể giữ IDs, hashes, sanitized logs và structured results.

## 18. Kiểm soát bias trong comparative PoC

Một PoC có thể cho kết quả sai nếu cách thiết kế ưu ái một phương án hoặc người thử nghiệm.

### 18.1. Confirmation bias

Nhóm đã thích một sản phẩm có thể chọn journey mà sản phẩm đó mạnh. Để giảm bias:

- Viết criteria trước khi xem demo.
- Ghi hypothesis có thể bị bác bỏ.
- Có reviewer độc lập.
- Ghi cả bằng chứng bất lợi.
- Giữ lại test case đã fail.

### 18.2. Vendor-led demo bias

Vendor thường chọn người thao tác, dữ liệu và kịch bản tốt nhất. Demo có thể hữu ích để khám phá capability nhưng không thay PoC do team đánh giá kiểm soát.

### 18.3. Familiarity bias

Team quen một tool có thể hoàn thành task nhanh hơn chỉ vì đã sử dụng lâu. Ghi mức kinh nghiệm và tổ chức onboarding tương đương trước khi đo.

### 18.4. Environment bias

Khác biệt network, quota, hardware, plugin version, cache hoặc mock data làm kết quả sai lệch. Ghi environment fingerprint và giữ parity.

### 18.5. Scope bias

Không cho một phương án thực hiện ít bước hơn hoặc bỏ qua security gate trong khi phương án khác phải thực hiện đầy đủ. Cùng task boundary và policy phải áp dụng cho mọi option.

### 18.6. Measurement bias

Định nghĩa start/end event trước. Dùng cùng công cụ đo và timezone. Không chọn metric sau khi đã biết phương án nào có lợi.

### 18.7. Analyst bias

Người chấm điểm nên có rubric chung và ghi evidence. Khi có thể, reviewer xem test artifacts trước khi biết option identity; với các phương án có giao diện khác nhau, blind review có thể không khả thi hoàn toàn.

## 19. Xử lý khác biệt và ngoại lệ trong quá trình thử nghiệm

Trong thực tế, một số phương án không thể dùng cùng implementation hoặc provider. Cần ghi khác biệt thay vì che giấu.

### 19.1. Mock và real integration

Ghi rõ:

- Component nào mocked.
- Lý do mock.
- Behavior nào được mô phỏng.
- Behavior nào chưa được chứng minh.
- Test nào cần chạy lại khi có sandbox/credential thật.

Mock có thể chứng minh UX hoặc contract handling; nó không chứng minh provider authentication, rate limits hoặc real failure semantics.

### 19.2. Capability không tương đương

Nếu một option không hỗ trợ một action, ghi:

- Native support: có sẵn.
- Configurable: cấu hình được.
- Extension: cần plugin/adapter.
- Custom build: cần code mới.
- Unsupported: không thể hoặc không được hỗ trợ.

Ghi effort, risk và maintenance của mỗi cách đóng gap.

### 19.3. Test blocked

Nếu test bị block bởi quyền, provider quota hoặc dependency:

- Ghi blocked reason.
- Ai cần cung cấp điều kiện.
- Khi nào có thể chạy lại.
- Tác động tới quyết định.
- Gate đang ở not tested hay fail.

Không biến blocked thành pass hoặc fail nếu chưa có bằng chứng.

### 19.4. Deviations log

Mọi thay đổi so với test plan phải có ID, lý do, người chấp thuận và ảnh hưởng tới comparability.

## 20. Scoring kết quả PoC

Scoring giúp tổng hợp bằng chứng, nhưng không thay thế kết luận kỹ thuật hoặc risk review.

### 20.1. Thang điểm tham khảo

| Điểm | Mô tả |
| --- | --- |
| 1 | Không đáp ứng hoặc cần thay đổi lớn chưa chứng minh |
| 2 | Đáp ứng một phần, gap/risk đáng kể |
| 3 | Đáp ứng cơ bản với workaround có thể chấp nhận |
| 4 | Đáp ứng tốt, test/integration đã chứng minh |
| 5 | Đáp ứng đầy đủ, bằng chứng mạnh, vận hành ít burden |

### 20.2. Weighted score

Với trọng số \(w_i\) và điểm \(s_i\):

\[
\text{Weighted Score}=\frac{\sum_i w_i s_i}{\sum_i w_i}
\]

Tổng trọng số của scored criteria bằng 100%. Chỉ tính điểm tổng cho phương án đã qua các mandatory gates hoặc ghi rõ gate nào còn not tested.

### 20.3. Confidence độc lập với score

Một option có thể đạt điểm 4 nhưng confidence thấp nếu chỉ có vendor demo. Ghi confidence riêng:

- High: test độc lập, môi trường đại diện, evidence đầy đủ.
- Medium: PoC giới hạn hoặc integration sandbox.
- Low: slide, roadmap, mock hoặc claim chưa kiểm.

### 20.4. Ví dụ trọng số

| Nhóm | Trọng số minh họa |
| --- | ---: |
| Journey/task success | 20% |
| Functional and integration fit | 20% |
| Security/governance | 15% |
| Reliability/recovery | 15% |
| Developer experience | 10% |
| Operability | 10% |
| TCO | 5% |
| Extensibility | 5% |
| **Tổng** | **100%** |

Trọng số phải được thống nhất trước khi chấm và phản ánh outcome ưu tiên của tổ chức.

### 20.5. Không đếm trùng

Task completion time, ease of use và perceived effort có thể phản ánh các phần chồng lấn. Định nghĩa mỗi criterion để tránh một outcome được tính nhiều lần.

### 20.6. Sensitivity analysis

Tính lại kết quả khi thay đổi trọng số hoặc điểm ở mức hợp lý. Nếu thứ hạng đổi dễ dàng, cần thêm evidence hoặc quyết định dựa trên trade-off thay vì điểm tổng.

## 21. Đánh giá TCO và effort từ PoC

PoC chỉ kéo dài vài ngày hoặc vài tuần, trong khi IDP có vòng đời nhiều năm. Cần chuyển evidence của PoC thành estimate vận hành dài hạn có giả định.

### 21.1. Chi phí cần ghi

- Setup và implementation.
- License/subscription.
- Infrastructure.
- Custom plugins/actions.
- Connector maintenance.
- Security review.
- Upgrade/compatibility.
- On-call/support.
- Training/documentation.
- Migration/exit.

### 21.2. Effort cần phân biệt

- Initial setup effort.
- Per-integration effort.
- Per-template effort.
- Per-upgrade effort.
- Monthly operations.
- Incident/debug effort.
- Developer effort còn lại.

### 21.3. Không ngoại suy tuyến tính tùy tiện

Một plugin mất hai ngày để viết không có nghĩa 50 plugin mất 100 ngày. Integration complexity, review, permissions, support và dependency có thể tăng phi tuyến. Dùng range và kịch bản.

### 21.4. Cost scenarios

Ước lượng:

- Low growth.
- Expected growth.
- High growth/burst.
- Provider price increase.
- Additional region/cloud.
- Higher workflow volume.

### 21.5. Benefit realization

Benefit chỉ được tính khi adoption thực tế và manual process được retire. Nếu vẫn phải mở ticket song song, không ghi toàn bộ giờ ticket là tiết kiệm đã đạt.

## 22. Báo cáo kết quả và recommendation

Báo cáo nên giúp decision owner hiểu điều gì đã được kiểm, điều gì chưa, phương án nào đạt gate, trade-off nào cần chấp nhận và bước tiếp theo là gì.

### 22.1. Executive summary

Nêu:

- Decision question.
- Primary journey.
- Options tested.
- Mandatory gate results.
- Recommendation.
- Top evidence.
- Major risks/gaps.
- Confidence và unresolved items.

### 22.2. Kết quả theo journey

Trình bày mỗi option theo cùng các bước:

- Task completion.
- Time/effort.
- Failure/retry.
- User observations.
- Integration evidence.
- Security gates.
- Operational evidence.

### 22.3. Recommendation

Recommendation cần nêu:

- Vì sao phương án đáp ứng outcome.
- Trade-offs được chấp nhận.
- Gaps và remediation.
- TCO/staffing.
- Risk owners.
- Pilot/rollout plan.
- Conditions that would change the decision.

### 22.4. Không chỉ công bố người thắng

Một option có điểm cao nhưng còn mandatory gate chưa test không thể được tuyên bố production-ready. Có thể recommendation là tiếp tục PoC, chạy pilot giới hạn hoặc loại phương án.

### 22.5. Record dissent

Nếu reviewer không đồng ý, ghi lý do, evidence và risk họ nhìn thấy. Điều này giúp tổ chức hiểu trade-off thay vì tạo đồng thuận giả.

## 23. Decision record cho comparative PoC

Mẫu sau giúp ghi lại phạm vi, test design, criteria và kết quả.

~~~yaml
experiment:
  id: idp-comparative-poc-001
  title: Compare IDP options using one developer journey
  status: planned
decision_question: Which option best supports service creation and staging deployment?
journey:
  persona: application-developer
  trigger: team_needs_new_api_service
  start: developer_receives_valid_request
  end: staging_deployment_verified_and_catalog_updated
options:
  - option-a
  - option-b
  - option-c
controls:
  shared_dataset: poc-dataset-v1
  shared_environment: staging-sandbox
  shared_identity_and_policy: true
  same_cohort: true
mandatory_gates:
  - organization_identity
  - scoped_authorization
  - secret_safe_execution
  - privileged_action_audit
acceptance:
  - service_has_owner
  - repository_created
  - resource_provisioned
  - deployment_succeeded
  - catalog_status_fresh
  - no_secret_marker_leak
evidence:
  repository: poc-evidence-store
  retention: according_to_policy
review:
  decision_owner: platform_product_owner
  reviewers:
    - platform-engineering
    - security
    - sre
    - developer-representatives
  decision_date: to_be_set
~~~

Mẫu chỉ minh họa. Experiment record thực tế cần có baseline, threshold, test IDs, environment fingerprint, evidence links, deviations, scores, confidence, TCO và approvals.

## 24. Kế hoạch chạy comparative PoC

### 24.1. Trước khi chạy

1. Chốt decision question và journey.
2. Đo baseline.
3. Viết acceptance criteria và gates.
4. Chuẩn bị dataset và environment.
5. Chuẩn hóa identity, permissions và provider accounts.
6. Chuẩn bị test harness và evidence store.
7. Brief participant và facilitator.
8. Freeze test plan/version.

### 24.2. Trong khi chạy

- Chạy cùng thứ tự task hoặc luân phiên thứ tự để giảm learning effect.
- Ghi timestamps và facilitator interventions.
- Thu operation IDs, audit và provider references.
- Giữ evidence cho cả pass và fail.
- Ghi deviations ngay khi phát sinh.
- Không thay acceptance criteria giữa chừng.

### 24.3. Sau mỗi run

- Kiểm side effects/resource inventory.
- Kiểm secret marker và audit.
- Lưu evidence.
- Reset environment theo runbook.
- Xác minh dataset về trạng thái chuẩn.
- Ghi participant feedback.

### 24.4. Sau khi hoàn tất

- Đối chiếu acceptance criteria.
- Chấm gate result.
- Chấm score và confidence.
- Phân tích bias/deviations.
- Ước lượng TCO và staffing.
- Review security/operations.
- Viết recommendation và decision record.

## 25. Điều kiện dừng, tiếp tục hoặc mở rộng PoC

PoC cần có rule để không kéo dài vô hạn hoặc mở rộng khi chưa giải quyết blocker.

### 25.1. Stop conditions

- Mandatory security gate fail với risk không chấp nhận.
- Có side effect destructive ngoài scope.
- Secret/data exposure.
- Không thể khôi phục environment hoặc operation state.
- Không có API/integration path cần thiết.
- Vendor/maintainer không cung cấp evidence bắt buộc.

### 25.2. Continue conditions

- Gate chưa test do dependency ngoài nhóm kiểm soát.
- Có gap có thể remediation với effort/risk chấp nhận.
- Evidence còn thiếu nhưng có kế hoạch và owner rõ.
- Test environment chưa parity và có thể khắc phục.

### 25.3. Expand conditions

- Primary journey đạt acceptance.
- Mandatory gates pass.
- Failure/recovery đã được chứng minh.
- Có developer feedback đủ đại diện.
- TCO/operating model có estimate.
- Không còn blocker chưa được chấp thuận.

### 25.4. Không thay đổi scope âm thầm

Mọi mở rộng scope cần decision owner phê duyệt, cập nhật test plan và xác định ảnh hưởng tới timeline/comparability.

## 26. Những sai lầm thường gặp khi thử nghiệm giải pháp

| Sai lầm | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Mỗi option demo một journey khác nhau | Kết quả không thể so sánh | Dùng cùng journey boundary |
| Không đo baseline | Không biết có cải thiện không | Đo trước PoC |
| Criteria viết sau demo | Thiên vị option đã thích | Freeze criteria trước |
| Chỉ chạy happy path | Bỏ qua failure/security | Có negative và recovery tests |
| Dùng mock nhưng tuyên bố integration hoàn chỉnh | Evidence yếu | Ghi mock/real boundaries |
| Vendor thao tác thay developer | Đánh giá sai self-service | Developer cohort tự thực hiện |
| Môi trường khác nhau | Kết quả lệch | Environment parity |
| Chỉ đo elapsed time | Không hiểu bottleneck | Tách active/waiting/processing |
| Chỉ đo page views | Không chứng minh task success | Đo outcome và effort |
| Not tested được coi là pass | Rủi ro bị che | Tách pass/fail/not tested |
| Không lưu evidence | Không thể review | Evidence registry và IDs |
| Chấm điểm không có confidence | Demo bị xem như proof | Score và confidence độc lập |
| Tính TCO chỉ bằng license | Bỏ qua maintenance | Tính vòng đời |
| Thay criteria giữa các run | Mất fairness | Change control |
| Không reset test environment | State của run trước ảnh hưởng run sau | Reset/verify baseline |

## 27. Worksheet: journey và acceptance criteria

### 27.1. Journey definition

~~~yaml
journey:
  id: J-001
  name: create-service-and-deploy-staging
  persona: application-developer
  trigger: new_service_request
  start_event: valid_request_received
  end_event: staging_deployment_verified
  current_pain_points:
    - manual_repository_setup
    - resource_request_ticket
    - repeated_pipeline_configuration
  baseline:
    elapsed_time: measured
    active_time: measured
    waiting_time: measured
    handoffs: measured
~~~

### 27.2. Acceptance criteria table

| ID | Requirement | Test | Pass rule | Evidence |
| --- | --- | --- | --- | --- |
| AC-01 | Organization identity | Valid/invalid login | Correct identity mapping | Auth/audit record |
| AC-02 | Owner assignment | Create entity | Owner exists and is correct | Catalog snapshot |
| AC-03 | Repository | Create from template | Repo and branch rules exist | SCM reference |
| AC-04 | Provisioning | Request resource | Resource and operation verified | Provider/audit refs |
| AC-05 | Secret safety | Marker scan | No marker in outputs/logs | Scan result |
| AC-06 | Deployment | Run pipeline | Staging deployment succeeds | CD run |
| AC-07 | Catalog freshness | Refresh status | Meets agreed freshness threshold | Entity snapshot |

### 27.3. Option run record

~~~yaml
run:
  id: option-a-run-01
  option: option-a
  build_version: release-candidate-1
  environment: poc-staging
  dataset: poc-dataset-v1
  participant: participant-pseudonym-01
  facilitator_interventions: 1
  result: pass_with_gap
  elapsed_seconds: to_be_measured
  active_seconds: to_be_measured
  failed_tests:
    - provider-timeout-reconciliation
  evidence:
    - evidence-hp-001
    - evidence-audit-003
  deviations:
    - provider-sandbox-rate-limit
~~~

### 27.4. Evidence index

| Evidence ID | Test ID | Option | Result | Source | Reviewer |
| --- | --- | --- | --- | --- | --- |
| E-001 | HP-001 | A | Pass | Workflow trace | Platform |
| E-002 | SEC-002 | A | Pass | Audit event | Security |
| E-003 | FAIL-001 | B | Fail | Operation history | SRE |
| E-004 | UX-001 | C | Pass | Task observation | Product |

Các dòng trên là dữ liệu minh họa, không phải kết quả thử nghiệm thực tế.

### 27.5. Cách dùng worksheet

1. Điền journey và baseline.
2. Chốt acceptance criteria/gates.
3. Tạo run record cho từng option.
4. Gắn evidence ID cho từng test.
5. Ghi deviation và intervention.
6. Chấm score/confidence.
7. Tổng hợp gap, risk và recommendation.

## 28. Câu hỏi tự kiểm tra

1. Vì sao phải thử nghiệm các option bằng cùng journey?
2. PoC khác prototype và pilot như thế nào?
3. Làm sao chọn primary journey có tính đại diện?
4. Vì sao phải xác định task boundary?
5. Baseline cần đo những loại thời gian nào?
6. Acceptance criteria khác feature checklist ra sao?
7. Mandatory gate khác scored criterion như thế nào?
8. Vì sao not tested không thể xem là pass?
9. Những biến nào cần giữ giống nhau giữa các option?
10. Khi nào dùng mock và giới hạn của mock là gì?
11. Làm sao kiểm soát facilitator/vendor bias?
12. Negative tests cần xác minh cả side effects nào?
13. Provider timeout cần test reconciliation ra sao?
14. Vì sao cần test duplicate/out-of-order events?
15. Evidence record cần những trường gì?
16. Confidence khác score như thế nào?
17. Sensitivity analysis giúp quyết định điều gì?
18. TCO PoC cần ngoại suy với những giả định nào?
19. Điều kiện nào để dừng, tiếp tục hoặc mở rộng PoC?
20. Khi nào có thể chuyển từ PoC sang pilot?

## 29. Checklist nghiệm thu comparative PoC

### 29.1. Thiết kế thử nghiệm

- [ ] Decision question và decision owner rõ.
- [ ] Primary journey, persona và task boundary được chốt.
- [ ] Baseline có source, period và sample size.
- [ ] Acceptance criteria và mandatory gates được viết trước.
- [ ] Threshold/target được thống nhất.
- [ ] Options dùng cùng dataset, identity, policy và environment tương đương.
- [ ] Test plan/version được freeze.

### 29.2. Test coverage

- [ ] Happy path end-to-end.
- [ ] Negative/authorization tests.
- [ ] Provider timeout và rate limiting.
- [ ] Partial failure, retry, cancellation và recovery.
- [ ] Catalog/data consistency.
- [ ] API/plugin/contract tests nếu thuộc scope.
- [ ] Performance/scalability theo workload dự kiến.
- [ ] Operational readiness và upgrade/rollback.

### 29.3. Evidence và fairness

- [ ] Mỗi criterion liên kết acceptance/test/evidence.
- [ ] Evidence có timestamp, version, environment và reviewer.
- [ ] Raw evidence được bảo toàn và redacted.
- [ ] Mock/real integration được phân biệt.
- [ ] Facilitator interventions được ghi.
- [ ] Deviations được phê duyệt và phân tích.
- [ ] Sample size/limitations được nêu.
- [ ] Bias risks được review.

### 29.4. Analysis và decision

- [ ] Gate result tách khỏi score.
- [ ] Score có evidence confidence.
- [ ] Không đếm trùng criteria.
- [ ] Sensitivity analysis được thực hiện.
- [ ] TCO/staffing/maintenance được ước lượng.
- [ ] Risk/gaps có owner và remediation.
- [ ] Recommendation nêu trade-offs và conditions.
- [ ] Decision record có approvers và review date.

### 29.5. Pilot transition

- [ ] Pilot cohort và scope rõ.
- [ ] Pilot success/exit criteria được đặt.
- [ ] Support/on-call và runbooks sẵn sàng.
- [ ] Security/architecture blockers được xử lý.
- [ ] Rollback/coexistence plan rõ.
- [ ] Metrics và feedback loop được cấu hình.

## 30. Kết luận ứng dụng

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, thử nghiệm giải pháp cần chứng minh platform giúp developer hoàn thành một hành trình thực tế trong khi vẫn đáp ứng security, reliability và operating constraints. Cùng journey, cùng persona, cùng dataset, cùng policy và acceptance criteria là điều kiện để so sánh công bằng. Baseline cho biết mức hiện tại; test plan chuyển yêu cầu thành hành vi có thể quan sát; evidence cho phép reviewer kiểm chứng kết quả.

Một comparative PoC tốt không chỉ chạy happy path. Nó kiểm tra authorization, secret handling, provider timeout, partial failure, retry, reconciliation, catalog freshness, upgrade và supportability. Score phải tách khỏi confidence; mandatory gates không được bù bằng điểm usability; mock và vendor-led demo phải được ghi rõ giới hạn. Kết quả cần đi cùng TCO, staffing, risk, gaps và điều kiện chuyển sang pilot.

**Chỉ chọn phương án khi bằng chứng cho thấy nó hoàn thành cùng hành trình tốt hơn hoặc đáp ứng trade-off đã thống nhất, đồng thời có thể được vận hành và bảo vệ trong thực tế.**
