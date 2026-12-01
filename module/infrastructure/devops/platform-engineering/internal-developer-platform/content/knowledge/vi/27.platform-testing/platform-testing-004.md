# Kiểm thử toàn hành trình từ yêu cầu đến tài nguyên sẵn sàng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả một **end-to-end (E2E) provisioning journey** trong Internal Developer Platform (IDP), từ lúc developer gửi yêu cầu self-service đến khi tài nguyên thực sự sẵn sàng và được workload sử dụng.
2. Phân biệt E2E testing với unit, component, contract, integration và synthetic monitoring; xác định ranh giới và bằng chứng cần thiết ở mỗi lớp.
3. Mô hình hóa workflow bằng state machine, operation ID, correlation ID, dependency graph, timeout, idempotency và compensation.
4. Thiết kế test scenarios cho happy path, validation failure, policy denial, approval, quota/capacity, provider outage, partial provisioning, retry, cancellation và cleanup.
5. Xác minh readiness nhiều lớp: control plane, resource state, network, identity, data plane, application binding và khả năng thực hiện thao tác thực tế.
6. Kiểm thử security và isolation xuyên suốt hành trình, bao gồm identity propagation, authorization, tenant boundaries, secret delivery, audit và least privilege.
7. Xây dựng test harness tạo dữ liệu và tài nguyên cô lập, theo dõi asynchronous operations, thu evidence và dọn resource ngay cả khi runner bị gián đoạn.
8. Tích hợp E2E tests vào CI/CD, preview environment, scheduled verification và release gates mà vẫn kiểm soát thời gian, quota và chi phí.
9. Chẩn đoán lỗi theo operation trace, state transition, provider request, resource inventory và event timeline.
10. Đo chất lượng golden path bằng journey success rate, time-to-ready, readiness correctness, recovery, cleanup và developer task completion.

## 1. Bối cảnh: request thành công nhưng developer vẫn chưa dùng được tài nguyên

Một developer mở portal của IDP, chọn template backend service và yêu cầu một workspace kèm PostgreSQL, object storage và secret binding. Portal trả thông báo “Request accepted”. Vài phút sau, database xuất hiện trong cloud console, nhưng ứng dụng không kết nối được. Object storage đã tạo nhưng chưa có policy; secret đã lưu nhưng workload identity không đọc được; catalog hiển thị service là READY dù deployment vẫn đang chờ network rule.

Một số tình huống khác:
- API nhận request và trả HTTP 202, nhưng operation không được worker xử lý do event bị mất.
- Policy validation pass ở portal nhưng self-service API không kiểm tra lại, dẫn đến tạo tài nguyên ngoài region được phép.
- Quota được kiểm tra trước khi provisioning, nhưng nhiều request đồng thời cùng tiêu thụ phần quota cuối cùng.
- Database đã tạo, network binding thất bại; retry tạo database thứ hai.
- Provider báo operation complete nhưng DNS hoặc TLS chưa sẵn sàng.
- Resource đã READY nhưng secret binding chưa được cập nhật vào workload.
- Workload dùng nhầm credential của tenant khác do binding scope sai.
- Approval được cấp nhưng request thay đổi sau approval; platform vẫn tiếp tục provision payload mới.
- Resource hết TTL nhưng controller không thu hồi; chi phí tiếp tục phát sinh.
- Developer hủy request trong khi cloud provider đang tạo resource; tài nguyên hoàn tất nhưng không có owner theo dõi.
- Portal chỉ hiển thị “Provisioning failed” mà không có operation ID, failed step hay hướng khắc phục.
- Test E2E chạy xanh vì chỉ kiểm tra response 202 và record trong database, không xác minh ứng dụng kết nối được resource.

Những vấn đề này nằm ở **toàn hành trình và sự phối hợp giữa nhiều thành phần**. Một API có thể đúng contract, adapter có thể pass integration test, provider có thể tạo resource thành công, nhưng journey vẫn thất bại nếu state, identity, network, binding hoặc cleanup không đồng bộ.

Trong mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như một sản phẩm nội bộ giúp developer tự tạo service, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Service catalog, template, self-service API, policy engine, workflow orchestrator, provider adapters và runtime platform phải phối hợp để đưa yêu cầu tới trạng thái có thể sử dụng. E2E testing kiểm chứng rằng golden path thực sự hoàn thành theo cam kết.

> **Nguyên tắc:** “Resource created” là một mốc kỹ thuật. “Developer can use the resource safely” mới là kết quả của hành trình.

## 2. E2E testing nằm ở đâu trong chiến lược kiểm thử?

E2E testing xác minh một workflow đi qua các ranh giới quan trọng của hệ thống với dữ liệu, identity và dependency đủ thực tế để chứng minh kết quả mong muốn.

| Lớp kiểm thử | Phạm vi | Bằng chứng chính |
|---|---|---|
| Unit | Hàm/domain logic nhỏ | Input/output và invariant |
| Component | Một service hoặc module | Hành vi component với dependency cô lập |
| Contract | Consumer/provider boundary | Request, response, schema và behavior cam kết |
| Integration | Hai hay nhiều thành phần | Kết nối và tương tác thực |
| **End-to-end** | Một hành trình từ actor tới outcome | Developer đạt kết quả qua workflow thật |
| Synthetic monitoring | Journey định kỳ trên môi trường đang chạy | Khả năng sử dụng theo thời gian |

### 2.1. E2E không thay thế test tầng thấp

Một E2E test fail có thể do portal, API, queue, policy, provider, DNS, secret broker hoặc test harness. Nếu chỉ có E2E, nguyên nhân rất khó định vị. Unit/contract/integration tests giúp khoanh vùng nhanh; E2E xác minh các lớp phối hợp đúng.

### 2.2. Không phải mọi bước đều phải dùng production dependency

E2E có thể chạy trên sandbox/preview environment với provider thật cho các ranh giới quan trọng, còn một số hệ thống phụ trợ được giả lập nếu chúng không phải mục tiêu kiểm thử. Điều cần rõ là:
- Thành phần nào thật?
- Thành phần nào giả lập?
- Hành vi nào được kiểm chứng?
- Hành vi nào chưa được kiểm chứng?
- Test evidence có đủ để kết luận journey đạt không?

Ví dụ, nếu mục tiêu là kiểm chứng database provisioning và connectivity, không nên mock database provider. Nhưng notification email có thể được gửi vào sink test thay vì hệ thống gửi email thật.

### 2.3. Chọn số lượng E2E test có chủ đích

E2E thường chậm, dễ phụ thuộc môi trường và tốn quota. Tập trung vào critical golden paths, authorization boundaries, resource lifecycle và các failure modes có hậu quả lớn. Kiểm thử chi tiết từng biến thể input ở unit/contract layers; không nhân bản hàng nghìn E2E cases cho mọi field.

## 3. Xác định journey và outcome trước khi viết test

### 3.1. Viết outcome theo góc nhìn developer

Ví dụ outcome:

“Developer thuộc team Commerce tạo được workspace từ service catalog, chọn profile node-medium và database PostgreSQL, nhận được endpoint/secret binding đúng scope, chạy health check và một truy vấn database thành công, thấy service/resource ownership trong catalog, sau đó có thể thu hồi workspace và tài nguyên theo TTL.”

Outcome cụ thể giúp xác định điểm bắt đầu, điểm kết thúc và bằng chứng thành công.

### 3.2. Journey map

| Giai đoạn | Actor/system | Hành động | Bằng chứng |
|---|---|---|---|
| Discover | Developer/Portal | Chọn component/template/profile | Metadata và options hiển thị đúng |
| Request | Developer/Portal | Gửi yêu cầu self-service | Request accepted, operation ID |
| Validate | API/Policy | Kiểm tra schema, identity, owner, region, quota | Decision và violations |
| Approve | Approval workflow | Xin phê duyệt nếu policy yêu cầu | Approval gắn request revision |
| Orchestrate | Workflow engine | Lập dependency graph và thực thi steps | Operation state/event timeline |
| Provision | Provider adapters | Tạo compute, DB, storage, network | Provider resource IDs |
| Configure | Platform controllers | Tạo identity, policy, secret binding | Binding references và permissions |
| Verify | Readiness checks | Kiểm tra control/data plane | Readiness evidence |
| Register | Catalog | Cập nhật component/resource metadata | Owner, links, lifecycle |
| Consume | Workload/Developer | Kết nối và dùng tài nguyên | Smoke operation thành công |
| Teardown | Developer/TTL controller | Thu hồi resource và binding | Cleanup/reconciliation evidence |

### 3.3. Xác định boundary của journey

Không cần bắt đầu từ mọi hệ thống. Chọn một journey có giá trị và các boundary liên quan. Nếu journey phụ thuộc deployment pipeline thì đưa deployment vào scope; nếu chỉ cấp workspace và database, không cần thêm release production.

Viết rõ:
- Actor và principal.
- Request entrypoint.
- Required inputs.
- Expected state transitions.
- External dependencies.
- Approval conditions.
- Resource dependencies.
- Readiness criteria.
- Terminal outcomes.
- Teardown expectations.
- Timeout/SLO.
- Data classification và security boundary.

## 4. Mô hình hóa workflow bằng state machine

Một journey bất đồng bộ cần state model rõ ràng. Nếu chỉ có một boolean `success`, platform khó phân biệt đang chờ, thất bại một phần hay đã sẵn sàng.

### 4.1. Operation state gợi ý

| State | Ý nghĩa | Terminal? |
|---|---|---|
| REQUESTED | Request được ghi nhận | Không |
| VALIDATING | Đang kiểm tra input, identity và policy | Không |
| AWAITING_APPROVAL | Chờ approver | Không |
| REJECTED | Policy/approver từ chối | Có |
| QUEUED | Đã xếp hàng thực thi | Không |
| PROVISIONING | Đang tạo resource | Không |
| CONFIGURING | Đang gắn network, identity, secret, policy | Không |
| VERIFYING | Đang xác minh readiness | Không |
| READY | Outcome đủ điều kiện sử dụng | Có theo operation |
| FAILED | Journey thất bại | Có, có thể cần cleanup |
| CANCELLING | Đang hủy và thu hồi phần đã tạo | Không |
| CANCELLED | Hủy hoàn tất theo contract | Có |
| EXPIRED | Lease/TTL kết thúc | Có |
| CLEANUP_REQUIRED | Journey kết thúc nhưng còn resource cần xử lý | Không/operational |
| CLEANED | Tài nguyên thuộc journey đã được xác minh thu hồi | Có |

Tổ chức có thể chọn tên khác, nhưng cần phân biệt operation state với từng resource state. Một operation READY không có nghĩa mọi resource đều có cùng provider state; nó có nghĩa mọi điều kiện outcome đã đạt.

### 4.2. State transition phải được kiểm tra

Ví dụ:
- REQUESTED → VALIDATING → QUEUED.
- VALIDATING → REJECTED khi policy deny.
- VALIDATING → AWAITING_APPROVAL → QUEUED.
- PROVISIONING → CONFIGURING → VERIFYING → READY.
- PROVISIONING/CONFIGURING → FAILED → CLEANUP_REQUIRED → CLEANED.
- READY → CANCELLING → CANCELLED/CLEANED.
- READY → EXPIRED → CLEANUP_REQUIRED → CLEANED.

Không cho phép transition ngược tùy tiện như READY → PROVISIONING nếu không có một operation update/resize mới. Update operation nên có ID và lifecycle riêng.

### 4.3. State machine test

Test từng transition hợp lệ và không hợp lệ; duplicate event; event đến sai thứ tự; process restart; timeout; retry; cancellation race; terminal state; state persistence; concurrent updates. Khi nhận event lặp, state machine phải idempotent.

### 4.4. Operation state và resource state

Một journey có thể cấp ba resource:
- Workspace compute: READY.
- Database: READY.
- Secret binding: FAILED.

Operation phải là FAILED hoặc DEGRADED/CLEANUP_REQUIRED theo contract, không READY. Cần hiển thị resource-level status để developer biết step nào chưa hoàn tất.

## 5. Kiến trúc orchestration và dependency graph

### 5.1. Một journey thường gồm nhiều bước

Ví dụ workspace + database:
1. Validate request.
2. Reserve quota.
3. Create network namespace/subnet.
4. Create database.
5. Create workspace compute.
6. Configure identity binding.
7. Create secret reference.
8. Attach network policy.
9. Run readiness checks.
10. Register resource/component in catalog.
11. Mark operation READY.

Một số bước có thể chạy song song. Những bước phụ thuộc phải chờ predecessor.

### 5.2. Dependency graph

~~~mermaid
flowchart TD
    Request["Self-service request"] --> Validate["Validate identity / policy / quota"]
    Validate --> Reserve["Reserve quota"]
    Reserve --> Network["Create network access"]
    Reserve --> DB["Provision database"]
    Reserve --> Compute["Provision workspace"]
    Network --> Bind["Configure workload identity and secret binding"]
    DB --> Bind
    Compute --> Bind
    Bind --> Verify["Verify DNS / TLS / auth / data plane"]
    Verify --> Catalog["Register catalog state"]
    Catalog --> Ready["Mark operation READY"]
~~~

Sơ đồ là một graph ví dụ; thứ tự thực tế phải phản ánh dependency của provider và platform. Không đánh dấu READY trước khi các predecessor critical hoàn tất.

### 5.3. Orchestrator và saga

Workflow dài có thể dùng durable orchestrator hoặc saga:
- Ghi intent và operation state.
- Gọi step idempotent.
- Lưu kết quả/resource IDs.
- Retry transient failure.
- Chạy compensating action nếu workflow không thể tiếp tục.
- Phát event state transition.
- Resume sau restart.

Compensation không phải lúc nào cũng là rollback hoàn hảo. Nếu database đã chứa dữ liệu hoặc resource có retention, có thể cần giữ resource và chuyển cho operator thay vì xóa mù quáng.

### 5.4. Kiểm thử dependency order

Test rằng:
- Validation hoàn tất trước side effect.
- Approval hoàn tất trước resource provisioning khi required.
- Network/identity dependency có trước workload binding.
- Secret được tạo/authorize trước khi workload đọc.
- Readiness check chỉ chạy khi resource có endpoint.
- Catalog chỉ hiển thị READY sau verification.
- Cleanup xóa theo dependency order phù hợp.

## 6. Thiết kế E2E test harness

### 6.1. Harness phải tạo một journey độc lập

Mỗi run nên có:
- journeyRunId duy nhất.
- Test actor/principal và team giả.
- Project/component fixture.
- Request payload và request hash.
- Template/profile version.
- Provider account/region.
- Resource ownership tags.
- Operation ID và correlation ID.
- Time budget/deadline.
- TTL và cleanup policy.
- Evidence/report destination.

Không dùng ID cố định hoặc shared mutable fixture khiến test chạy song song va chạm.

### 6.2. Luồng harness

~~~mermaid
flowchart TD
    Setup["Create isolated test actor and fixture"] --> Request["Submit request through Portal/API"]
    Request --> Trace["Capture operation and correlation IDs"]
    Trace --> Poll["Poll operation state / consume events"]
    Poll --> Inspect["Inspect resource inventory and policy"]
    Inspect --> Ready["Verify control plane and data plane"]
    Ready --> Use["Execute real developer task"]
    Use --> Teardown["Delete binding and resources"]
    Teardown --> Reconcile["Verify cleanup and TTL"]
    Reconcile --> Report["Publish evidence and release test lease"]
~~~

### 6.3. Test actor và data

Dùng principal tổng hợp có quyền đúng với scenario. Dữ liệu nên có:
- Team/test project được tạo riêng.
- Component catalog fixture.
- Repository fixture nếu cần.
- Input có deterministic seed.
- Data classification không nhạy cảm.
- Test credentials ngắn hạn.
- Owner tags để cleanup.

Không dùng account cá nhân của developer hoặc production data. Test principal cần được cấp và thu hồi tự động.

### 6.4. Gọi entrypoint thật

Nếu journey nhằm kiểm chứng portal, hãy bắt đầu qua UI/API workflow mà developer dùng. Nếu UI chỉ là lớp hiển thị và API là contract chính, có thể chạy API-level E2E để ổn định; nhưng cần một số browser journeys kiểm chứng UI, session, form validation và status presentation.

Không gọi thẳng provider adapter rồi tuyên bố đã test self-service journey; điều đó bỏ qua API, policy, orchestration và portal.

## 7. Submit request và validate policy

### 7.1. Request contract

Một request nên có:
- Component/service reference.
- Template/profile version.
- Owner/team context.
- Repository/ref nếu cần.
- Resource options.
- Region/environment.
- Data classification.
- TTL/expiry.
- Idempotency key.
- Correlation/request ID.

Server phải xác định principal từ identity provider, kiểm tra quyền và resolve owner theo catalog. Không tin owner/team hoặc classification do client tự khai nếu không được authorize.

### 7.2. Positive tests

- Developer có quyền tạo resource trong team.
- Template/profile đang active.
- Region được phép.
- Quota còn.
- Required approvals đã có hoặc không cần.
- Idempotency key mới hợp lệ.
- Request được nhận và trả operation ID.

### 7.3. Negative tests

- Unauthenticated/expired identity.
- Developer thuộc team khác.
- Component không tồn tại hoặc private.
- Template/profile deprecated.
- Region bị cấm.
- Data classification không phù hợp.
- Quota không đủ.
- Missing/invalid field.
- Idempotency key trùng với payload khác.
- Caller cố chỉ định owner/role vượt quyền.

Assert rằng request bị từ chối trước side effect. Không chỉ kiểm tra HTTP 403/400; kiểm tra provider inventory không có resource mới và audit record phản ánh decision.

### 7.4. Approval flow

Nếu request cần approval:
- Operation vào AWAITING_APPROVAL.
- Approver phải đúng role/scope.
- Approval gắn request revision/hash.
- Approval hết hạn hoặc bị thu hồi thì không được tiếp tục.
- Payload thay đổi sau approval phải yêu cầu review lại.
- Rejection có reason code.
- Duplicate approval không chạy provisioning hai lần.
- Audit ghi actor, approver, timestamp và decision.

## 8. Quota reservation và concurrency

Quota có thể thay đổi giữa validation và provisioning. Một check read-only “quota còn đủ” không bảo vệ khỏi race.

### 8.1. Reservation flow

1. Validate request và estimated resource cost.
2. Atomically reserve quota/budget.
3. Gắn reservation ID vào operation.
4. Provision resources.
5. Commit reservation khi đạt trạng thái theo policy.
6. Release reservation khi request reject/cancel/fail.
7. Reconcile reservation nếu worker crash.

### 8.2. Test concurrency

- Hai request cùng tiêu thụ quota cuối.
- Retry cùng idempotency key.
- Hai request khác key nhưng cùng resource name.
- Request cancel khi reservation vừa commit.
- Provision fail sau một số resource.
- Reservation TTL hết khi worker bị dừng.

Chỉ một request được cấp quota khi capacity không đủ. Không được oversubscribe do race. Test phải xác minh reservation không bị leak.

### 8.3. Quota khác capacity

Quota là quyền sử dụng; capacity là khả năng cấp thực tế tại provider/region. Một request có quota nhưng provider hết capacity có thể được queue hoặc trả lỗi theo contract. Portal nên hiển thị nguyên nhân khác nhau để developer chọn profile/region phù hợp.

## 9. Provisioning nhiều tài nguyên và partial failure

### 9.1. Resource graph

Một workflow có thể tạo compute, database, storage, network, DNS, identity và secret binding. Mỗi resource có provider ID, state, owner, dependency và cleanup behavior.

Test cần xác minh:
- Resource ID được lưu sau mỗi bước.
- Tag/label chứa journeyRunId và component owner.
- Dependency graph được giữ.
- Step retry không tạo duplicate.
- Failed step có error category và provider request ID.
- Compensation chỉ tác động resource thuộc operation.
- Resource retained có cleanup obligation và owner.

### 9.2. Partial failure scenarios

| Failure point | Kết quả có thể xảy ra | Điều cần test |
|---|---|---|
| Network create fail | Chưa có dependency | Không tạo compute/database nếu chưa thể tiếp tục |
| DB create fail | Network đã tạo | Cleanup network hoặc giữ theo policy |
| Compute create fail | DB đã tạo | Compensation hoặc resource handoff |
| Identity binding fail | Resource tồn tại nhưng chưa dùng được | Không báo READY; retry/cleanup |
| Secret delivery fail | Workload không có credential | Không log secret; giữ FAILED/DEGRADED |
| Readiness fail | Provider resource tồn tại nhưng không dùng được | Poll/retry bounded; remediation |
| Catalog update fail | Resource usable nhưng catalog stale | Reconcile catalog, không provision lại |
| Cleanup fail | Resource còn tồn tại | CLEANUP_REQUIRED và alert |

### 9.3. Compensation và data retention

Không phải lúc nào cũng xóa resource khi một step fail:
- Database có thể chứa dữ liệu cần giữ.
- Snapshot/backup có retention policy.
- Provider delete có thể asynchronous.
- Resource có thể đang được một operation khác tham chiếu.
- Policy có thể yêu cầu manual approval để xóa.

E2E test phải kiểm tra đúng compensation contract, bao gồm khi nào giữ resource, ai là owner và làm sao tiếp tục cleanup.

## 10. Kiểm tra asynchronous operation và event delivery

### 10.1. Polling và event notification

Operation có thể được theo dõi bằng polling API, event stream, webhook hoặc push notification. Test nên xác minh:
- Operation ID ổn định.
- State transitions được persist.
- Event có sequence/version hoặc timestamp đủ để xử lý.
- Duplicate/out-of-order events không làm state sai.
- Poll API và event stream không mâu thuẫn.
- Retry/backoff không vượt deadline.
- Client có thể resume sau reload/session restart.

### 10.2. Event delivery tests

- Event READY đến trước event PROVISIONING do delivery reorder.
- Event duplicate.
- Event bị delay.
- Consumer restart.
- Event schema version mới.
- Event không có correlation ID.
- Event cho operation đã cancel.
- Event đến sau khi TTL cleanup bắt đầu.

State machine cần bỏ qua hoặc reconcile event cũ theo operation/resource revision. Không để một event READY muộn hồi sinh resource đã bị hủy.

### 10.3. Timeout semantics

Tách:
- Request acceptance timeout.
- Approval timeout.
- Queue wait timeout.
- Provider create timeout.
- Readiness timeout.
- Overall journey deadline.
- Cleanup timeout.

Timeout không tự động có nghĩa provider side effect chưa xảy ra. Sau timeout phải reconcile operation/resource trước khi retry hoặc compensation.

## 11. Readiness: từ control plane tới data plane

### 11.1. Readiness nhiều lớp

| Lớp | Kiểm tra | Bằng chứng |
|---|---|---|
| Control plane | Operation/resource state | API/provider describe |
| Configuration | Profile, labels, policy, schema | Config inspection |
| Network | DNS, route, port, security policy | Connection test |
| TLS | Certificate chain và hostname | TLS handshake |
| Identity | Workload principal và token | Authenticated identity |
| Authorization | Principal có quyền cần thiết | Allowed/denied operation |
| Secret binding | Secret reference được mount/fetch đúng scope | Binding status, secret metadata |
| Data plane | Có thể query/read/write theo quyền | Smoke operation |
| Application | Workload chạy với binding mới | Health/readiness + app task |
| Catalog | Owner, links, lifecycle phản ánh đúng | Catalog readback |

### 11.2. READY là một predicate, không chỉ là một provider state

Một resource được xem là usable khi:
- Provider state đạt target.
- Configuration và policy đúng.
- Endpoint có thể truy cập từ đúng network.
- Identity được xác thực.
- Authorization đủ cho workload.
- Secret binding sẵn sàng.
- Smoke operation thành công.
- Ownership/catalog metadata được cập nhật nếu là điều kiện journey.

Không nhất thiết mọi resource cần mọi check. Predicate phải được định nghĩa theo resource profile và outcome.

### 11.3. Readiness checks phải bounded

Dùng polling có deadline, backoff và jitter. Tránh sleep cố định dài vì làm test chậm và không phản ánh latency thật. Log lần check, latency, failure category và endpoint reference đã redacted.

### 11.4. Không dùng liveness thay readiness

Liveness cho biết process còn sống; readiness cho biết có thể nhận traffic hoặc thực hiện task. Một service trả health 200 nhưng database binding chưa hoạt động không nên được đánh dấu journey READY.

## 12. Kiểm tra workload thực sự sử dụng tài nguyên

E2E journey cần một hành động đại diện cho nhu cầu developer:
- Workspace chạy một command build.
- Service thực hiện query database.
- Workload ghi/đọc một object test trong bucket.
- Service resolve DNS và gọi dependency qua private network.
- Workload lấy secret bằng identity được cấp.
- CI job lấy artifact hoặc tạo deployment preview.
- Application phát một message và consumer xử lý.

### 12.1. Smoke test có ý nghĩa

Smoke test nên:
- Tạo dữ liệu synthetic có unique run ID.
- Thực hiện một thao tác đọc/ghi nhỏ.
- Xác minh kết quả và authorization.
- Cleanup dữ liệu.
- Không chạy workload nặng.
- Không dùng dữ liệu production.

Ví dụ database smoke:
1. Kết nối bằng workload identity/credential binding.
2. Xác minh database/schema đúng.
3. Tạo một record test.
4. Đọc lại record.
5. Xóa record.
6. Đóng connection.

Chỉ kiểm tra TCP port mở không chứng minh app có thể dùng database.

### 12.2. Verify isolation

Test principal A không đọc/ghi resource của tenant B. Secret binding chỉ hiển thị trong workspace được phép. Object storage prefix/bucket không bị cross-tenant. Network policy chặn đường truy cập ngoài scope.

### 12.3. Không để smoke test tạo side effect khó dọn

Mọi test data cần marker, TTL hoặc exact ID. Dùng transaction rollback khi phù hợp; nếu không, cleanup theo resource identity. Tránh test gửi email thật, tạo billing event hoặc trigger production webhook.

## 13. Security và trust boundaries xuyên suốt journey

Security không phải một bước scan ở cuối. Nó phải được kiểm tra ở từng boundary.

### 13.1. Identity propagation

Theo dõi:
- Developer identity tại portal.
- Principal/claims tại self-service API.
- Service identity của orchestrator.
- Provider workload identity.
- Workload identity trong workspace.
- Approval identity.
- Cleanup identity.

Không chuyển nguyên bearer token của developer tới provider nếu kiến trúc không thiết kế như vậy. Dùng workload identity và delegated authorization theo scope.

### 13.2. Authorization matrix

| Actor | Hành động | Kết quả mong đợi |
|---|---|---|
| Developer thuộc team | Tạo resource cho component được phép | Allow |
| Developer team khác | Tạo resource trong project private | Deny |
| Approver đúng scope | Approve request | Allow + audit |
| Approver không liên quan | Approve request | Deny |
| Orchestrator identity | Provision trong sandbox scope | Allow |
| Orchestrator identity | Tạo resource production ngoài scope | Deny |
| Workspace workload | Đọc secret được bind | Allow |
| Workspace workload | Đọc secret của tenant khác | Deny |
| Cleanup identity | Delete resource của journey | Allow |
| Cleanup identity | Delete resource khác | Deny |

### 13.3. Secret lifecycle

Test:
- Secret được tạo qua secret manager/broker.
- Secret value không xuất hiện trong API response, logs, traces hoặc artifacts.
- Binding trỏ đúng workload identity và resource.
- Rotation cập nhật binding theo policy.
- Revocation khiến credential cũ không còn dùng được.
- Cleanup thu hồi binding và credential.
- Workload restart vẫn nhận credential hợp lệ nếu contract yêu cầu.

Có thể kiểm tra secret metadata/version/lease mà không đọc hoặc in raw value.

### 13.4. Audit trail

Audit event cần actor, action, target, decision, timestamp, request/operation ID và policy reference. Test negative cases phải xác minh deny được audit; approval và cleanup cũng có audit trail.

## 14. Catalog, ownership và developer feedback

### 14.1. Catalog chỉ phản ánh state đã xác minh

Catalog entry nên:
- Trỏ đúng component/repository.
- Có owner đã authorize.
- Có resource references chính xác.
- Hiển thị lifecycle/health state phù hợp.
- Liên kết operation status và runbook.
- Không chứa secret hoặc internal credential.
- Không báo READY trước readiness predicate.

### 14.2. Portal feedback

Khi journey chạy, developer cần biết:
- Request/operation ID.
- Current step/state.
- Thời gian chờ hoặc estimated phase nếu có cơ sở.
- Approval required/owner.
- Resource đã tạo và resource còn pending.
- Failure category và failed step.
- Remediation hoặc support route.
- Hành động retry/cancel an toàn.

Không hiển thị “99% complete” nếu không có tiến độ có thể đo. State chính xác hữu ích hơn phần trăm giả định.

### 14.3. Test UX theo failure path

E2E browser/API tests nên xác minh:
- Form validation có chỉ rõ field.
- Policy denial có reason dễ hiểu.
- Approval request có đúng approver.
- Operation page cập nhật state.
- Reload không mất operation.
- Cancel không tạo side effect mới.
- Failure hiển thị correlation ID và next step.
- READY chỉ xuất hiện sau readiness checks.
- Cleanup status dễ nhận biết.

## 15. Test scenarios cho toàn hành trình

Một suite E2E nên có scenario theo outcome và risk.

| Scenario | Hành vi | Assertion |
|---|---|---|
| Happy path | Request, provision, bind, verify, consume | READY và task thành công |
| Policy denied | Request ngoài region/scope | Reject trước side effect |
| Approval required | Request cần phê duyệt | Chờ đúng approver rồi tiếp tục |
| Approval rejected | Approver từ chối | Không provision |
| Quota exceeded | Capacity/quota không đủ | Error/queue đúng, reservation không leak |
| Provider throttled | Provider trả 429 | Bounded retry, không duplicate |
| Provider timeout | Timeout sau create | Reconcile trước retry |
| Partial failure | Một resource step fail | Compensation/cleanup đúng |
| Identity failure | Binding/auth denied | Không READY, không lộ secret |
| DNS/network failure | Data plane chưa kết nối | Readiness pending/fail đúng |
| Event duplicate | Event được giao nhiều lần | State/side effect idempotent |
| Event out of order | Event cũ tới muộn | Không hồi sinh state |
| Cancel during provision | Developer hủy | Dừng/compensate resource |
| TTL expiry | Lease hết hạn | Cleanup và catalog update |
| Catalog failure | Catalog update lỗi | Reconcile, không provision lại |
| Cleanup failure | Provider delete fail | CLEANUP_REQUIRED và alert |
| Tenant isolation | Principal khác truy cập | Deny |
| Recovery | Worker restart | Resume operation không duplicate |

### 15.1. Test happy path không đủ

Happy path chứng minh luồng cơ bản. Nhưng provisioning platform có nhiều side effect và dependency nên failure-path tests rất quan trọng. Ưu tiên các lỗi có thể gây:
- Resource/secret rò rỉ giữa tenant.
- Chi phí do orphaned resource.
- Duplicate provisioning.
- READY giả.
- Data loss do compensation sai.
- Privilege escalation.
- Operation mắc kẹt vô thời hạn.

### 15.2. Test theo criticality

Một template service không cần E2E mọi resource combination mỗi commit. Nhưng create workspace + identity + secret + database là critical journey có thể được chạy trên sandbox thường xuyên; các region/provider combinations khác chạy nightly hoặc release candidate.

## 16. Cancellation, update, expiry và teardown

### 16.1. Cancel là một workflow

Cancel có thể xảy ra trước provision, giữa provision, khi verify hoặc sau READY. Test:
- Cancel request idempotent.
- Không nhận side effect mới sau cancellation boundary.
- In-flight provider operations được theo dõi.
- Resource đã tạo được cleanup theo policy.
- Approval/reservation được release.
- Operation kết thúc ở CANCELLED hoặc CLEANUP_REQUIRED.
- Event READY đến muộn không đảo ngược cancellation.

### 16.2. Update/resize

Update nên là operation riêng với revision và state. Test:
- Patch hợp lệ.
- Immutable fields không đổi.
- Quota delta được reserve.
- Concurrent update conflict.
- Provider partial update.
- Readiness re-check.
- Rollback/compensation theo capability.
- Catalog/resource metadata cập nhật.

### 16.3. TTL expiry

Khi workspace hết hạn:
1. Đánh dấu EXPIRING/EXPIRED theo policy.
2. Thông báo owner nếu cần.
3. Ngừng cấp access mới.
4. Thu hồi binding/credential.
5. Cleanup resources theo dependency order.
6. Xác minh provider inventory.
7. Cập nhật catalog.
8. Ghi audit và cost result.

Test clock/TTL bằng time abstraction hoặc sandbox lease ngắn. Không chờ hàng ngày để test expiry.

### 16.4. Teardown không đồng nghĩa delete mọi dữ liệu

Data retention, backup, audit và legal hold có thể tồn tại sau khi runtime resource bị xóa. Contract cần phân biệt resource live, credential, snapshot/backup và retained records. Test xác minh đúng retention policy thay vì xóa hết cho đơn giản.

## 17. Kiểm thử resilience và recovery

### 17.1. Fault injection theo boundary

Có thể mô phỏng:
- Queue unavailable.
- Worker restart.
- Provider API 429/5xx.
- Network partition.
- Credential expiry.
- Secret broker timeout.
- DNS propagation delay.
- Database connection refused.
- Catalog API unavailable.
- Approval service timeout.
- Event duplicate/delay.
- Cleanup provider failure.

Chạy trên sandbox và có scope/TTL. Không gây lỗi vào production hoặc shared critical dependencies chỉ để test E2E.

### 17.2. Recovery assertions

- Operation có thể resume sau restart.
- Durable state không mất step đã hoàn tất.
- Retry không duplicate side effect.
- Failed dependency được phân loại.
- Compensation được thực thi theo policy.
- Cleanup obligation không bị mất.
- Portal hiển thị state chính xác.
- Audit và correlation chain còn nguyên.

### 17.3. Circuit breaker và backpressure

Test provider outage kéo dài:
- Circuit mở sau ngưỡng.
- Request mới được queue/reject có thông báo.
- Không tạo retry storm.
- Half-open probe có giới hạn.
- Circuit đóng lại sau recovery.
- Operation đang chạy tiếp tục hoặc fail theo deadline.

## 18. E2E test data, environment và isolation

### 18.1. Environment contract

Mỗi E2E environment cần mô tả:
- Provider/account/region.
- Catalog fixture/version.
- Template/profile version.
- Identity issuer và test principals.
- Network paths và egress.
- Quota/concurrency limits.
- Secret broker.
- Queue/event transport.
- TTL/budget.
- Supported scenarios.
- Cleanup owner/runbook.

Không gọi environment là “staging-like” nếu không ghi rõ những capability khác production.

### 18.2. Per-run isolation

Dùng:
- Unique journeyRunId.
- Dedicated namespace/tenant/project khi có thể.
- Resource tags/labels.
- Unique database/schema/queue names.
- Short-lived credentials.
- Separate test data.
- Lease/concurrency controller.
- TTL janitor.

Tránh shared database hoặc bucket prefix cố định. Parallel runs phải không đọc/xóa dữ liệu của nhau.

### 18.3. Cleanup layers

1. Teardown trong test harness.
2. CI post-job cleanup.
3. TTL/lease expiry.
4. Scheduled janitor.
5. Reconciliation report.
6. Manual runbook cho resource không thể tự xóa.

Cleanup phải xác minh exact resource ID, owner và run ID. Không xóa theo prefix mơ hồ.

## 19. CI/CD và lịch chạy E2E

### 19.1. Test pyramid cho provisioning journey

| Suite | Tần suất | Phạm vi |
|---|---|---|
| Unit/domain/state machine | Mỗi commit | Rất rộng, nhanh |
| Contract/adapter | Mỗi PR | Boundary semantics |
| Component/integration | Mỗi PR | Orchestrator, queue, policy |
| E2E fast sandbox | Critical PR hoặc pre-merge có giới hạn | Một golden path nhỏ |
| E2E full journey | Nightly | Positive/negative/resource lifecycle |
| Multi-provider/region | Scheduled/release candidate | Capability matrix |
| Resilience/chaos | Scheduled có kiểm soát | Restart, outage, partial failure |
| Synthetic production-safe | Định kỳ | Health của journey đã chọn, không tạo tài nguyên lớn |

### 19.2. CI pipeline tham khảo

~~~mermaid
flowchart TD
    PR["Platform change"] --> Unit["Unit / state machine tests"]
    Unit --> Contract["API / provider contract tests"]
    Contract --> Component["Orchestrator and policy integration"]
    Component --> Lease["Acquire isolated E2E environment"]
    Lease --> Journey["Run critical provisioning journey"]
    Journey --> Ready["Verify data-plane task"]
    Ready --> Cleanup["Teardown and reconcile"]
    Cleanup --> Evidence["Publish traces, reports and cost"]
    Evidence --> Gate["Evaluate release criteria"]
~~~

### 19.3. Không chạy full E2E cho mọi commit nếu không cần

Chạy fast tests thường xuyên, E2E critical path khi thay đổi ảnh hưởng workflow, full matrix theo lịch và release candidate. Tuy nhiên nếu một thay đổi ảnh hưởng authorization, secret binding hoặc resource deletion, E2E security/lifecycle checks cần được nâng thành gate phù hợp.

### 19.4. Test selection theo impact

Map code ownership/dependency graph:
- Portal form change → browser journey, API validation.
- Policy engine change → allow/deny journeys.
- Orchestrator change → state/retry/compensation.
- Provider adapter change → provider lifecycle and readiness.
- Secret broker change → identity/binding/security journey.
- Catalog integration change → metadata and state readback.
- TTL controller change → expiry/cleanup journey.

Nếu impact không xác định được, chạy suite rộng hơn hoặc giữ scheduled evidence trong release gate.

## 20. Observability và evidence của một E2E run

### 20.1. Correlation chain

Mỗi journey cần liên kết:
- journeyRunId.
- User/test principal ID.
- Request ID và payload hash.
- Operation ID.
- Approval ID.
- Workflow execution ID.
- Step ID.
- Provider request/operation IDs.
- Resource IDs.
- Event IDs.
- Trace IDs.
- Cleanup run ID.

Không lưu raw secrets hoặc payload nhạy cảm. Dùng references và sanitized metadata.

### 20.2. Timeline

Một report hữu ích cho biết:
- Request accepted at.
- Validation completed at.
- Approval granted at.
- Queue started at.
- Resource create started/completed.
- Binding completed.
- Readiness checks passed.
- First developer task succeeded.
- Teardown started/completed.
- Orphan reconciliation completed.

Từ timeline có thể tính queue time, provisioning duration, readiness latency và cleanup latency.

### 20.3. Distributed tracing

Propagate trace context qua API, queue, orchestrator, adapter và readiness checks. Với async events, lưu trace/correlation context trong message metadata. Không yêu cầu một trace duy nhất sống hàng giờ; có thể tạo linked spans/traces theo operation và dùng operation ID nối chúng.

### 20.4. E2E evidence package

Mỗi run nên chứa:
- Scenario/fixture version.
- Environment profile revision.
- Test actor/role alias.
- Request/operation IDs.
- State transition timeline.
- Provider resource inventory snapshot.
- Readiness check results.
- Smoke task result.
- Security/policy decisions.
- Logs/traces/report links.
- Cleanup/reconciliation result.
- Duration/cost.
- Overall pass/fail và failure category.

## 21. Failure taxonomy và troubleshooting

| Nhóm lỗi | Dấu hiệu | Hướng điều tra |
|---|---|---|
| Request/validation | 400/422, missing field | Schema, parameter, client |
| Authorization/policy | 401/403, policy deny | Principal, owner, claims, policy revision |
| Approval | Chờ lâu/rejected | Approver, revision/hash, timeout |
| Queue/orchestration | Operation mắc QUEUED | Queue lag, worker, durable state |
| Quota/capacity | Denied/queued | Reservation, region, provider capacity |
| Provider | 429/5xx/timeout | Provider request ID, SDK, retry |
| Partial provisioning | Một số resource tồn tại | Step graph, compensation, inventory |
| Network/readiness | DNS/TLS/connection fail | Route, endpoint, security group |
| Identity/secret | Token/binding denied | Workload identity, audience, scope, rotation |
| Catalog | State/owner sai | Catalog sync/reconciliation |
| Event/state | Duplicate/out-of-order | Event ID, sequence, state revision |
| Cleanup | Resource còn sau teardown | Exact IDs, TTL, delete operation, janitor |
| Test harness | Fixture/runner fail | Lease, test data, environment contract |

### 21.1. Tái tạo lỗi theo operation

1. Lấy journeyRunId và operation ID.
2. Tải timeline/state transitions.
3. Xác định step cuối cùng hoàn tất.
4. Xem failed step, normalized error và provider request ID.
5. Đối chiếu resource inventory.
6. Kiểm tra identity/policy revision.
7. Reproduce trong environment cùng profile.
8. Chạy recovery/cleanup theo runbook.

Không chỉ retry toàn bộ journey khi chưa biết side effect trước đó. Trước tiên phải reconcile resource và operation state.

### 21.2. Phân biệt lỗi product và lỗi môi trường

Ghi riêng:
- Product/adapter defect.
- Provider outage.
- Sandbox quota/capacity.
- Test identity/policy misconfiguration.
- Test harness/runner issue.
- External dependency latency.
- Flaky assertion.

Nếu sandbox outage khiến E2E blocked, report cần thể hiện evidence và thời điểm; không đánh dấu pass hoặc quy kết sai cho code.

## 22. SLO và KPI của toàn hành trình

| KPI | Định nghĩa gợi ý | Ý nghĩa |
|---|---|---|
| **Journey success rate** | Journeys đạt outcome / valid journeys bắt đầu | Golden path reliability |
| **Time to ready P50/P95** | Request accepted đến readiness predicate pass | Developer waiting time |
| **Time to first usable task** | Request đến developer task thành công | Outcome thật |
| **False-ready rate** | Journey báo READY nhưng task/readiness thực tế fail / journeys READY | State correctness |
| **Approval latency** | Request chờ approval | Governance friction |
| **Provisioning failure rate** | Provisioning workflows fail / workflows được thực thi | Provider/orchestrator reliability |
| **Partial failure rate** | Journey cần compensation/reconciliation / provisioning attempts | Workflow resilience |
| **Recovery success rate** | Failed operations được phục hồi theo policy / operations đủ điều kiện recovery | Resilience |
| **Cleanup success rate** | Resources được xác minh thu hồi / resources phải cleanup | Cost/security hygiene |
| **Orphaned resource age** | Thời gian resource tồn tại ngoài owner/lease hợp lệ | Risk/cost |
| **E2E test flakiness** | Scenario không ổn định cùng điều kiện / executions | Test reliability |
| **Developer task completion** | Tác vụ developer hoàn tất / tác vụ được thử | DX |
| **Policy rejection precision** | Rejections đúng policy / total rejections được review | Policy usability |
| **Cost per successful journey** | Sandbox/provider cost / successful journeys | Efficiency |

### 22.1. Ví dụ journey success rate

Trong một tuần:
- 200 valid journeys được bắt đầu.
- 184 đạt readiness predicate và hoàn tất first usable task.
- 10 bị từ chối đúng policy trước provisioning.
- 6 thất bại trong provisioning.

Nếu metric chỉ tính journeys đủ điều kiện provisioning, mẫu số phải loại policy denials theo định nghĩa đã công bố. Với ví dụ này:
- Eligible journeys = 190.
- Successful journeys = 184.

~~~text
Journey success rate = 184 / 190 × 100% = 96.8%
Provisioning failure rate = 6 / 190 × 100% = 3.2%
~~~

Đây là số liệu giả định. Không trộn policy rejection hợp lệ với provisioning failures. Báo cả tỷ lệ request bị policy từ chối để theo dõi usability/governance.

### 22.2. False-ready rate cần được theo dõi riêng

Nếu portal báo READY nhưng smoke task thất bại, đây là lỗi state/readiness nghiêm trọng. Có thể đo false-ready theo resource profile, provider và readiness check. Không tính một dependency outage sau nhiều giờ như false-ready lúc provision nếu resource ban đầu thực sự usable; cần định nghĩa observation window.

### 22.3. P95 quan trọng hơn chỉ average

Một số region/provider có thể làm phần lớn journeys nhanh nhưng một nhóm developer phải chờ lâu. Xem P50/P95 theo template, resource profile, region, provider, approval path và team cohort.

## 23. Lộ trình triển khai E2E testing cho IDP

1. **Chọn critical journey:** ví dụ tạo workspace + database + secret binding.
2. **Viết outcome/SLO:** định nghĩa READY và first usable task.
3. **Inventory dependencies:** portal, API, policy, approval, queue, orchestrator, provider, identity, secret, network, catalog.
4. **Mô hình state machine:** operation/resource states, terminal conditions và timeout.
5. **Định nghĩa test environment:** sandbox, identity, quota, region, TTL, cost và supported capabilities.
6. **Xây harness:** test actor, run ID, request, polling/event tracking, resource inventory.
7. **Happy path:** request → provision → readiness → consume → cleanup.
8. **Negative/security paths:** deny, approval, tenant isolation, secret access.
9. **Failure/recovery:** timeout, duplicate, partial failure, restart, cancellation.
10. **CI strategy:** fast PR, bounded E2E, nightly matrix, release candidate.
11. **Observability:** correlation, trace, timeline, reports, cleanup and cost.
12. **Measure/improve:** journey success, time-to-ready, false-ready, cleanup, task completion.

### 23.1. MVP có ích

MVP có thể gồm:
- Một developer journey có giá trị cao.
- Một test actor/team sandbox.
- Một template/profile cố định.
- Một resource provider hoặc một database + workspace.
- Operation ID và correlation chain.
- Poll operation state.
- Control-plane và data-plane readiness checks.
- Một first usable task.
- Teardown + reconciliation.
- E2E report có timeline, resource IDs và cleanup result.
- Dashboard journey success và time-to-ready.

Sau khi MVP ổn định, mở rộng approval, quota concurrency, multi-provider, event replay, cancellation và scheduled synthetic checks.

## 24. Bài tập tình huống: kiểm thử journey tạo workspace cho team Commerce

**Bối cảnh:** Developer Portal cung cấp một golden path tạo workspace Node.js cho team Commerce. Developer chọn component checkout-api, profile node-medium, PostgreSQL sandbox và secret binding. Orchestrator gọi Compute Adapter, Database Adapter, Network Controller, Secret Broker và Catalog API. Provider xử lý create bất đồng bộ. Sandbox có quota nhỏ và TTL 60 phút.

Hiện trạng:
- Portal trả 202 ngay khi nhận request.
- Operation đôi khi mắc ở PROVISIONING.
- Compute và database có thể được tạo song song.
- Network binding chạy sau khi cả hai resource tồn tại.
- Secret broker có lúc timeout.
- Portal đôi khi báo READY trước khi DNS hoạt động.
- Retry create sau timeout đôi lúc tạo database duplicate.
- Cancel trong lúc provisioning không dọn hết compute.
- Catalog cập nhật owner sau khi resource đã READY.
- Test E2E chỉ assert HTTP 202 và operation record.
- CI chạy nhiều journey đồng thời trên một sandbox quota nhỏ.

### Yêu cầu thực hành

1. **Journey outcome:** viết tiêu chí developer có thể dùng workspace và query database.
2. **State model:** xác định operation/resource states, transitions và terminal conditions.
3. **Dependency graph:** xác định compute, database, network, identity, secret, readiness và catalog dependencies.
4. **Test harness:** thiết kế testRunId, principal, fixture, lease, TTL và cleanup manifest.
5. **Happy path:** submit request, poll operation, verify resource IDs, connect database, run task.
6. **Policy/approval:** kiểm thử user đúng team, team khác, region bị cấm và approval required.
7. **Quota:** kiểm thử hai request cùng tranh quota cuối và reservation release.
8. **Async/idempotency:** mô phỏng timeout sau create và retry cùng key.
9. **Readiness:** kiểm tra provider state, DNS, TLS, workload identity, secret binding và smoke query.
10. **Partial failure:** secret broker timeout sau khi compute/database đã tạo; thiết kế retry/compensation.
11. **Cancel:** hủy khi compute đang provision và event READY đến muộn.
12. **Catalog:** chỉ hiển thị READY sau readiness; owner và resource links đúng.
13. **Cleanup:** verify compute/database/network/binding đã thu hồi; TTL janitor xử lý runner crash.
14. **CI:** chọn fast PR path, nightly matrix và release candidate gates.
15. **Metrics:** định nghĩa journey success, time-to-ready, false-ready, cleanup success và cost per journey.

### Gợi ý hướng giải

Bắt đầu bằng outcome: workspace READY chỉ khi compute chạy được, database có thể kết nối bằng identity của workspace, secret binding hợp lệ và smoke query thành công. API 202 chỉ xác nhận request được nhận. State machine cần có VALIDATING, QUEUED, PROVISIONING, CONFIGURING, VERIFYING, READY, FAILED, CANCELLING và CLEANUP_REQUIRED.

Compute và database có thể provision song song sau quota reservation. Network/identity/secret binding phải hoàn tất trước data-plane smoke. Khi secret broker timeout, retry bounded nếu idempotent; nếu không phục hồi, operation không được READY và orchestrator phải cleanup hoặc giữ resource có owner/cleanup obligation. Timeout sau create phải reconcile theo idempotency key/resource metadata trước khi retry.

CI cần lease để giới hạn concurrency theo quota. E2E report phải có operation/resource/provider IDs, state timeline, readiness evidence, first task result và cleanup status. Portal chỉ hiển thị READY khi predicate đạt, đồng thời có link tới failed step/remediation.

### Tiêu chí đánh giá

| Tiêu chí | Bài làm đạt khi |
|---|---|
| **Outcome** | Định nghĩa được “usable”, không dừng ở HTTP 202 |
| **State machine** | Transition, terminal state và retry rõ |
| **Orchestration** | Dependency graph và compensation hợp lý |
| **Readiness** | Control plane, network, identity, data plane được xác minh |
| **Security** | Tenant isolation, approval và secret scope đúng |
| **Idempotency** | Timeout/retry không tạo duplicate |
| **Recovery** | Restart/cancel/partial failure không làm mất cleanup obligation |
| **Catalog/Portal** | State, owner và remediation chính xác |
| **CI/Environment** | Lease, TTL, budget và isolation được kiểm soát |
| **Evidence/KPI** | Traceable report và metric có mẫu số rõ |

## 25. Câu hỏi tự kiểm tra

1. E2E testing khác integration testing ở điểm nào?
2. Vì sao HTTP 202 không chứng minh provisioning hoàn tất?
3. Một journey outcome nên được viết theo góc nhìn nào?
4. Khi nào cần test qua portal UI và khi nào API-level E2E phù hợp?
5. Operation state khác resource state như thế nào?
6. Vì sao READY phải là một predicate gồm nhiều điều kiện?
7. Dependency graph giúp kiểm tra điều gì?
8. Saga compensation khác database rollback như thế nào?
9. Làm sao bảo đảm approval gắn với đúng request revision?
10. Vì sao quota cần reservation thay vì chỉ read-only check?
11. Khi provider create timeout, làm sao tránh duplicate?
12. Event duplicate hoặc out-of-order có thể làm sai state ra sao?
13. Control-plane readiness khác data-plane readiness thế nào?
14. Vì sao TCP port open chưa đủ để chứng minh workload dùng được database?
15. Làm sao kiểm tra secret binding mà không in secret value?
16. Khi một resource trong journey fail, khi nào cleanup và khi nào giữ lại?
17. Cancellation giữa provisioning cần xử lý event muộn như thế nào?
18. TTL expiry nên thu hồi identity, binding và resource theo thứ tự nào?
19. Vì sao E2E test cần testRunId và resource ownership tags?
20. Cleanup trong finally có đủ khi CI runner bị kill không?
21. Những bước nào nên chạy mỗi PR và bước nào nightly?
22. Correlation chain cần những ID nào?
23. Làm sao phân biệt provider outage với adapter defect?
24. Journey success rate cần mẫu số nào để không trộn policy denial?
25. False-ready rate cho biết vấn đề gì mà success rate có thể bỏ qua?

## Thuật ngữ tham khảo

| Thuật ngữ | Nghĩa |
|---|---|
| **End-to-end testing** | Kiểm thử một hành trình từ entrypoint tới outcome sử dụng được |
| **Journey** | Chuỗi bước và quyết định tạo nên trải nghiệm developer |
| **Golden path** | Workflow chuẩn được IDP hỗ trợ |
| **Operation ID** | Định danh một workflow bất đồng bộ |
| **Correlation ID** | Định danh liên kết logs/events/steps của một request |
| **State machine** | Mô hình state và transition hợp lệ |
| **Orchestrator** | Thành phần điều phối workflow nhiều bước |
| **Saga** | Mẫu điều phối giao dịch dài bằng steps và compensating actions |
| **Compensation** | Hành động bù khi workflow thất bại một phần |
| **Readiness predicate** | Tập điều kiện xác định resource có thể sử dụng |
| **Control plane** | Lớp quản lý, cấu hình và điều phối resource |
| **Data plane** | Lớp thực hiện kết nối và workload traffic thực tế |
| **Test harness** | Bộ công cụ tạo, chạy, quan sát và dọn test journey |
| **Test lease** | Quyền sử dụng môi trường/tài nguyên test trong thời hạn |
| **Idempotency** | Retry cùng logical operation không tạo side effect trùng |
| **Reconciliation** | Đối chiếu desired state với trạng thái resource thực tế |
| **False-ready rate** | Tỷ lệ journey báo READY nhưng outcome chưa sử dụng được |
| **Time-to-ready** | Thời gian từ request tới readiness predicate pass |
| **Orphaned resource** | Resource còn tồn tại nhưng không còn owner/lease hợp lệ |
| **Synthetic monitoring** | Chạy journey đại diện định kỳ để theo dõi khả năng sử dụng |

## Kết luận

**Kiểm thử toàn hành trình từ yêu cầu đến tài nguyên sẵn sàng** xác minh IDP hoàn thành lời hứa self-service: developer gửi yêu cầu, platform kiểm tra policy/quota, điều phối provisioning, cấu hình identity/network/secret, xác minh readiness và cung cấp tài nguyên có thể sử dụng. Một journey chỉ thành công khi outcome thực tế đạt; response 202, provider resource state hay health endpoint riêng lẻ chưa đủ.

E2E testing cần state machine, dependency graph, idempotency, bounded retries, compensation, readiness predicate, tenant isolation, correlation chain và cleanup/reconciliation. Kết hợp unit/contract/integration tests với một số critical journeys trong sandbox, nightly matrix và release gates giúp kiểm soát chi phí mà vẫn phát hiện lỗi phối hợp. Trong **Internal Developer Platform**, đo **journey success rate, time-to-ready, first usable task, false-ready rate, recovery và cleanup success** cho thấy golden path có thực sự giúp developer tự phục vụ an toàn, nhất quán và có thể dự đoán hay không.

