# Loại bỏ kịch bản trùng nhưng vẫn giữ bằng chứng bảo vệ

Bộ kiểm thử độ tin cậy thường lớn dần theo thời gian. Mỗi incident, defect hoặc thay đổi kiến trúc có thể bổ sung một test mới. Sau nhiều vòng cải tiến, nhiều test có thể kiểm tra cùng một đường xử lý hoặc cùng một failure mode với cấu hình gần như giống nhau. Chạy tất cả trong mọi pull request làm CI chậm, tăng chi phí môi trường và khiến nhóm khó nhận ra test nào thực sự bảo vệ một rủi ro riêng.

Tuy nhiên, xóa một test vì tên giống nhau hoặc vì nó có kết quả giống test khác có thể làm mất một lớp bảo vệ quan trọng. Hai kịch bản cùng trả về lỗi timeout có thể kiểm tra hai nguyên nhân khác nhau: một kịch bản làm dependency chậm, kịch bản kia làm connection pool cạn. Chúng có thể có cùng symptom nhưng chứng minh các hành vi phục hồi khác nhau.

Mục tiêu bảo trì là **loại bỏ phần thực thi trùng lặp nhưng vẫn giữ nguyên khả năng phát hiện lỗi và bằng chứng truy vết**. Điều đó đòi hỏi so sánh failure mechanism, precondition, fault, boundary, assertion, recovery path và evidence; sau đó hợp nhất có kiểm soát, xác minh lại coverage và lưu lịch sử quyết định.

Bài học này thuộc chương **Bảo trì và cải tiến** của module **kiểm thử độ tin cậy**, tập trung vào **Loại bỏ kịch bản trùng nhưng vẫn giữ bằng chứng bảo vệ**. Nội dung hướng dẫn kiểm kê suite, xác định mức tương đương giữa kịch bản, chọn test đại diện, giữ lại oracle và evidence, xác minh sau khi tinh gọn, đồng thời duy trì bảo vệ SLI/SLO, tính nhất quán dữ liệu và RTO/RPO.

## 1. Vì sao kịch bản trùng xuất hiện?

Một test suite thường được xây dựng dần theo nhiều nguồn:
- Regression test được thêm sau mỗi incident.
- Nhiều team viết test cho cùng một dependency hoặc API.
- Test được copy rồi đổi tên để kiểm tra một biến thể.
- Cùng một failure scenario được tự động hóa ở nhiều tầng.
- Một test cũ được thay thế nhưng không được gỡ khỏi pipeline.
- CI matrix chạy cùng scenario với các tham số không tạo ra coverage mới.
- Một test tổng hợp mới bao phủ các assertion của nhiều test cũ nhưng test cũ vẫn còn.
- Các test thủ công được chuyển sang automation mà không đánh dấu quan hệ kế thừa.

Suite lớn không nhất thiết xấu. Các test giống nhau có thể cần chạy ở những thời điểm, môi trường hoặc tầng khác nhau. Vấn đề xuất hiện khi chi phí thực thi tăng mà mức bảo vệ không tăng tương ứng, hoặc khi sự trùng lặp làm kết quả khó diễn giải.

### 1.1. Trùng tên không chứng minh trùng hành vi

Hai test có tên gần giống có thể khác nhau ở:
- Dependency hoặc failure domain.
- Điểm fault được inject.
- Mức tải và concurrency.
- Thời điểm fault trong workflow.
- Loại request hoặc transaction.
- Invariant được kiểm tra.
- Recovery path và điều kiện pass.
- SLI, RTO hoặc RPO được đo.
- Phiên bản protocol hoặc topology.

Ngược lại, hai test có tên khác nhau có thể thực thi cùng một request sequence, cùng fault profile và cùng assertion. Cần so sánh nội dung và hành vi thực tế thay vì dựa vào tên.

### 1.2. Chi phí của duplication

Kịch bản trùng có thể:
- Tăng thời gian CI và thời gian chờ feedback.
- Tăng chi phí cluster, database, traffic và fault-injection environment.
- Tạo nhiều alert hoặc failure report cho cùng một defect.
- Làm tăng số lần flaky failure mà không thêm coverage.
- Khiến nhóm sửa cùng một assertion ở nhiều nơi.
- Làm khó xác định test nào là nguồn evidence chính.
- Tạo false confidence khi dashboard đếm số test thay vì đo failure mode được bảo vệ.

Không nên đặt mục tiêu giảm số lượng test bằng mọi giá. Chỉ giảm khi có bằng chứng rằng protection được giữ nguyên hoặc tăng lên.

## 2. Phân biệt duplication, overlap và complementary coverage

Ba khái niệm cần được tách biệt.

### 2.1. Exact duplicate

Hai test là exact duplicate khi chúng kiểm tra cùng một contract trên cùng boundary, cùng precondition, cùng trigger, cùng failure mechanism, cùng oracle và cùng recovery expectation; khác biệt không tạo ra một điều kiện có ý nghĩa.

Ví dụ, hai test cùng:
1. Tạo một request đọc cùng loại dữ liệu.
2. Inject cùng một timeout vào cùng endpoint.
3. Xác minh cùng error response.
4. Đo cùng latency threshold.
5. Chạy trên cùng fixture và cùng profile.
6. Không kiểm tra thêm assertion nào khác.

Nếu một test chỉ đổi tên hoặc đổi test ID nhưng không thay đổi protection, có thể hợp nhất hoặc loại bỏ một bản.

### 2.2. Overlapping coverage

Hai test có thể chia sẻ một phần coverage nhưng mỗi test vẫn kiểm tra một rủi ro riêng.

Ví dụ:
- Test A inject latency vào dependency và kiểm tra retry budget.
- Test B reset connection đến dependency và kiểm tra connection pool được tái tạo.

Cả hai đều đi qua dependency client và có thể tạo timeout, nhưng cơ chế lỗi và resource recovery khác nhau. Chúng overlap ở service path, không phải duplicate.

Một test tổng hợp có thể thay thế hai test cũ nếu nó thực sự giữ tất cả assertion và tạo được cả hai failure mechanism. Chỉ gộp hai test vào cùng một file hoặc cùng một job không tự chứng minh coverage đã được giữ.

### 2.3. Complementary coverage

Hai test bổ sung cho nhau khi chúng kiểm tra các chiều khác nhau của cùng một rủi ro:
- Một test xác minh failover detection; test khác xác minh data consistency sau failover.
- Một test kiểm tra overload admission control; test khác kiểm tra queue drain sau khi tải giảm.
- Một test kiểm tra timeout của request; test khác kiểm tra cancellation có giải phóng connection.
- Một test kiểm tra primary failure; test khác kiểm tra failback và stale-writer fencing.

Các test này cần được giữ, hoặc chỉ thay thế bằng một thiết kế mới chứng minh đầy đủ mọi chiều.

### 2.4. Bảng quyết định ban đầu

| Quan hệ giữa hai test | Dấu hiệu | Hành động thường phù hợp |
|---|---|---|
| Exact duplicate | Cùng failure mechanism, boundary, assertion và recovery | Hợp nhất hoặc giữ một test đại diện |
| Overlap một phần | Có assertion hoặc trigger riêng | Giữ cả hai hoặc hợp nhất có traceability |
| Complementary | Bảo vệ các chiều khác nhau | Giữ cả hai |
| Khác tầng chạy | Cùng scenario nhưng khác mục tiêu smoke/regression/soak | Có thể giữ ở lịch chạy khác nhau |
| Chưa đủ evidence | Metadata hoặc artifact thiếu | Chưa xóa; bổ sung evidence trước |
| Flaky/không ổn định | Kết quả dao động giữa các lần chạy | Điều tra nguyên nhân; không coi là duplicate |

## 3. Định nghĩa chữ ký của một kịch bản

Để so sánh có hệ thống, mỗi scenario cần có metadata chuẩn hóa. Một chữ ký scenario có thể gồm:

1. **Risk/requirement:** rủi ro hoặc contract cần bảo vệ.
2. **SUT boundary:** service, dependency, resource và failure domain.
3. **Precondition:** topology, version, data state và baseline.
4. **Workload:** operation mix, rate, concurrency, duration và seed.
5. **Fault mechanism:** loại fault, target, intensity, timing và duration.
6. **Expected behavior:** degraded mode, timeout, retry, failover hoặc rejection.
7. **Oracle/assertion:** response, invariant, audit record, metric và trace.
8. **Recovery:** cách gỡ fault, resume, reconcile và stable window.
9. **Acceptance:** SLI/SLO, RTO/RPO, latency và correctness thresholds.
10. **Evidence:** manifest, logs, traces, metrics, reports và artifact references.

Hai scenario chỉ có thể được xem là tương đương khi các trường quan trọng tương đương theo mục tiêu kiểm thử. Có thể cho phép khác biệt không ảnh hưởng semantics, chẳng hạn tên fixture hoặc ID của run; nhưng không được bỏ qua khác biệt về fault timing, state transition hoặc oracle.

### 3.1. Scenario signature minh họa

~~~yaml
scenario_id: REL-DEP-014
risk_id: DEPENDENCY-TIMEOUT-RECOVERY
sut_boundary:
  - checkout-service
dependency: inventory-api
preconditions:
  topology: 3-replicas
  data_state: seeded-test-inventory
workload:
  operation: reserve-stock
  concurrency: 40
  arrival_rate_rps: 100
fault:
  type: response-latency
  target: inventory-api
  delay_ms: 1800
  timing: after-request-admission
assertions:
  - retry_budget_not_exceeded
  - no_duplicate_reservation
  - request_deadline_respected
  - pool_returns_to_baseline
recovery:
  fault_removed: true
  stable_window_seconds: 120
acceptance:
  critical_slo: checkout-availability
  rto_seconds: 30
  rpo: zero-acknowledged-write-loss
~~~

Chữ ký là mô tả có cấu trúc, không phải bằng chứng test đã thực sự chạy. Run manifest cần lưu actual values và actual events để xác minh scenario được thực hiện đúng.

## 4. So sánh theo failure mechanism, không chỉ theo symptom

Symptom là điều quan sát được; mechanism là cách lỗi được tạo ra. Nhiều mechanism có thể tạo cùng một symptom.

| Symptom | Mechanism A | Mechanism B | Bằng chứng cần phân biệt |
|---|---|---|---|
| Request timeout | Dependency response chậm | Connection pool cạn | Dependency latency, pool wait/usage |
| HTTP 503 | Circuit breaker mở | Admission control từ chối | Breaker state, rejection reason |
| Queue backlog | Consumer throughput giảm | Producer burst vượt capacity | Arrival/completion rate, consumer health |
| Read trả dữ liệu cũ | Replica lag | Cache chưa invalidation | Commit position, cache version |
| Failover chậm | Failure detection trễ | Promotion/recovery chậm | Detection và promotion timestamps |
| Worker xử lý lặp | Message redelivery | Retry tạo operation ID mới | Message ID, logical operation ID, dedupe audit |
| CPU tăng nhưng không tiến triển | Retry/livelock | Load generator tạo retry | Attempt source, useful completion rate |

Nếu hai test cùng assert HTTP 503 nhưng inject hai mechanism khác nhau, không thể loại một test chỉ vì response giống nhau. Một test có thể bảo vệ behavior ở lớp circuit breaker, test kia bảo vệ admission control.

### 4.1. Assertion phải gắn với contract

Không chỉ so sánh status code. Hãy hỏi:
- Request có được từ chối theo đúng reason không?
- Có giữ invariant dữ liệu không?
- Retry có bị giới hạn không?
- Resource có được giải phóng không?
- Queue có bounded không?
- Recovery có hoàn tất trong RTO không?
- Acknowledged writes có còn sau recovery không?
- Service có trở lại stable window không?

Test có thể cùng symptom nhưng assertion khác nhau và bảo vệ các contract riêng.

## 5. Xây coverage matrix trước khi gỡ test

Coverage matrix nối risk/requirement với scenario, fault mechanism, oracle và evidence. Đây là công cụ quan trọng để chứng minh việc xóa test không tạo lỗ hổng.

Ví dụ:

| Risk ID | Failure mechanism | Scenario đang bảo vệ | Oracle chính | Evidence |
|---|---|---|---|---|
| DEP-01 | Dependency latency | REL-DEP-014 | Retry budget, deadline | Trace + retry metrics |
| DEP-02 | Connection reset | REL-DEP-019 | Pool recovery, no leak | Pool metrics + client result |
| DATA-03 | Duplicate retry | REL-DATA-006 | Idempotency invariant | Transaction audit |
| FO-02 | Primary loss | REL-FO-011 | Failover RTO | Election timeline |
| FO-03 | Stale writer after failover | REL-FO-017 | Fencing invariant | Write audit + term |
| LOAD-04 | Queue overload | REL-LOAD-021 | Bounded queue and drain | Queue age + throughput |

Một scenario có thể bao phủ nhiều risk; một risk có thể cần nhiều scenario. Không ép quan hệ thành một-một.

### 5.1. Coverage dimensions

Ngoài risk ID, nên phân tầng coverage theo:
- Normal, peak và overload.
- Dependency type và failure domain.
- Process, node, zone và region.
- Cold start, warm state và post-failover.
- Read, write, transaction và background workflow.
- Before/during/after commit.
- Detection, containment, recovery và reconciliation.
- Tenant, workload class và priority.
- Code/config/schema version.

Một test chỉ bao phủ một số dimension không thể đại diện cho toàn bộ risk nếu các chiều còn lại có ý nghĩa.

## 6. Quy trình kiểm kê suite hiện tại

Trước khi thay đổi, thu thập metadata và execution history.

### 6.1. Lập danh sách scenario

Mỗi record nên có:
- Stable scenario ID.
- Tên và owner.
- Risk/requirement ID.
- Repo/path và test entry point.
- CI job/stage.
- Tags và test layer.
- SUT boundary và dependencies.
- Fault profile.
- Assertions/oracles.
- Last successful run và last failure.
- Runtime distribution.
- Flaky rate hoặc rerun count.
- Artifact retention location.
- Deprecation status nếu có.

### 6.2. Thu thập execution history

Không chỉ xem lần chạy gần nhất. Hãy kiểm tra một khoảng lịch sử đủ đại diện:
- Số lần chạy.
- Pass/fail/inconclusive.
- Failure signatures.
- Build/config versions.
- Runtime p50/p95.
- Số lần retry.
- Môi trường và topology.
- Defect/incident từng được test phát hiện.
- Evidence completeness.

Một test có thể ít khi fail nhưng bảo vệ một failure mode nghiêm trọng, hiếm gặp. Tần suất fail thấp không phải lý do đủ để xóa.

### 6.3. Xác định nguồn của test

Test có thể tồn tại ở:
- Unit/integration.
- Service contract.
- Component fault injection.
- End-to-end resilience.
- Soak/long-running.
- Scheduled disaster recovery.
- Manual operational exercise.

Cùng một scenario ở nhiều tầng có thể hợp lý vì mỗi tầng chứng minh một điều khác. Unit test có thể xác minh logic nhanh; fault-injection test xác minh hành vi tích hợp; DR exercise xác minh quy trình vận hành và recovery evidence.

## 7. Cách xác định exact duplicate có thể hợp nhất

Một quy trình thực tế:

1. Chuẩn hóa metadata và scenario signature.
2. Nhóm test theo risk ID, SUT boundary và failure mechanism.
3. So sánh precondition, workload, fault timing và target.
4. So sánh từng assertion và oracle.
5. So sánh recovery expectation và evidence output.
6. Kiểm tra execution history và incident lineage.
7. Đánh dấu exact duplicate, overlap, complementary hoặc unknown.
8. Đề xuất scenario đại diện và mapping từ test cũ sang test mới.
9. Chạy test đại diện trong cùng điều kiện với test cũ.
10. Chỉ gỡ test cũ sau khi coverage và evidence đã được xác minh.

Không xóa test chỉ vì hai file có nội dung gần giống hoặc cùng gọi một helper. Helper chung có thể che giấu khác biệt ở input, timing hoặc assertion.

### 7.1. Evidence cần có trước khi gỡ

Tối thiểu:
- Scenario cũ và scenario được chọn làm đại diện.
- Diff của precondition, fault và assertion.
- Coverage matrix trước/sau.
- Lý do các khác biệt không làm mất protection.
- Run mới chứng minh scenario đại diện hoạt động.
- Mapping từ ID cũ sang ID mới.
- Owner review và quyết định deprecation.
- Kế hoạch rollback nếu phát hiện coverage gap.

Nếu thiếu một trong các bằng chứng quan trọng, giữ test cho đến khi hoàn tất đánh giá.

## 8. Hợp nhất test mà không làm mất assertion

Khi hai test thực sự trùng, có thể tạo một scenario đại diện với nhiều assertion. Nhưng cần giữ mỗi assertion như một đơn vị kiểm tra có ID hoặc mô tả rõ.

Ví dụ, hai test cũ cùng inject dependency latency:
- Test A kiểm tra deadline và retry budget.
- Test B kiểm tra pool release và queue drain.

Nếu fault setup tương đương và một run có thể quan sát đầy đủ cả hai behavior, scenario mới có thể chứa cả bốn assertion. Nếu hai assertion yêu cầu timing hoặc state khác nhau, cần giữ thành hai phase rõ ràng hoặc hai scenario riêng.

### 8.1. Một run nhiều phase

Một test case có thể chứa nhiều phase nếu:
- Mỗi phase có precondition rõ.
- State được reset hoặc checkpoint đúng.
- Fault được apply/remove có xác minh.
- Assertions được gắn với phase tương ứng.
- Failure ở phase trước không làm phase sau bị bỏ qua mà vẫn báo pass.
- Evidence có thể phân biệt từng phase.

Nếu một phase fail và test runner dừng, không được báo rằng toàn bộ assertion đã được thực hiện. Report phải ghi phase nào đã chạy, phase nào chưa chạy và lý do.

### 8.2. Khi nào nên giữ test riêng?

Giữ test riêng khi:
- Fault mechanism khác nhau.
- Failure timing khác nhau.
- Recovery path khác nhau.
- Một test cần môi trường hoặc quyền fault riêng.
- Test có runtime rất khác và lịch chạy khác nhau.
- Một scenario có thể làm nhiễm state của scenario kế tiếp.
- Isolation giúp xác định root cause rõ hơn.
- Failure độc lập cần có CI gate hoặc owner riêng.

Tối ưu suite không nên làm việc chẩn đoán một lỗi trở nên khó hơn.

## 9. Chọn test đại diện theo mức rủi ro

Nếu cần giữ một test trong nhóm duplicate, chọn theo protection và chất lượng evidence, không chỉ theo tốc độ.

Tiêu chí:
- Bao phủ failure mechanism và boundary quan trọng.
- Assertion đầy đủ và độc lập.
- Có thể tái lập và ít flaky.
- Fault injector có xác minh apply/remove.
- Oracle có khả năng phát hiện lỗi.
- Có lịch sử bắt defect hoặc bảo vệ incident.
- Có runtime phù hợp với CI stage.
- Có owner và maintenance path.
- Artifact đủ để điều tra khi fail.

Một test nhanh nhưng chỉ kiểm tra HTTP response có thể kém giá trị hơn test dài hơn có transaction audit và recovery proof. Có thể giữ test nhanh làm smoke và chạy test sâu hơn theo lịch.

### 9.1. Phân tầng execution schedule

| Tầng | Mục tiêu | Lịch chạy có thể dùng |
|---|---|---|
| Fast smoke | Phát hiện regression cơ bản, setup và contract | Mỗi pull request |
| Component resilience | Kiểm tra dependency fault và recovery ở boundary hẹp | Mỗi merge hoặc nightly |
| End-to-end reliability | Xác minh journey, data consistency và failover | Nightly hoặc trước release |
| Soak/long-running | Phát hiện leak, drift và degradation theo thời gian | Scheduled |
| Disaster recovery | Chứng minh backup/restore, RTO/RPO và vận hành | Theo lịch hoặc release milestone |

Đây là cách phân tầng tham khảo. Lịch thực tế phụ thuộc criticality, chi phí và thời gian feedback. Một critical guardrail không được chuyển khỏi release gate chỉ vì test chạy lâu mà không có biện pháp bảo vệ thay thế.

## 10. Giữ bằng chứng bảo vệ khi deprecate test

Khi một test bị loại khỏi lịch chạy, evidence của nó vẫn có giá trị cho audit và truy vết. Không xóa artifact lịch sử cùng lúc với test source.

Một evidence record nên chứa:
- Scenario ID cũ.
- Scenario ID thay thế.
- Risk/requirement IDs được bảo vệ.
- Phiên bản test và harness.
- Build/config/environment.
- Workload và fault manifest.
- Actual fault application/removal events.
- Assertions đã chạy và kết quả.
- Metrics, traces, logs và invariant report.
- RTO/RPO measurement nếu có.
- Run ID và timestamps.
- Artifact checksum/digest.
- Retention policy và quyền truy cập.
- Lý do deprecation và reviewer.

### 10.1. Evidence lineage

Mỗi scenario mới cần liên kết về test cũ và risk đã được bảo vệ. Ví dụ:

~~~text
Risk DEP-01
   |
   +-- REL-DEP-014 (deprecated)
   |       |
   |       +-- Evidence run 2026-10-12
   |       +-- Incident regression INC-204
   |
   +-- REL-DEP-031 (replacement)
           |
           +-- Preserves assertions A-01, A-02
           +-- Adds assertion A-07
           +-- Evidence run 2026-12-10
~~~

Lineage giúp trả lời:
- Vì sao test cũ bị gỡ?
- Test mới bảo vệ risk nào?
- Assertion nào được giữ?
- Evidence lịch sử nằm ở đâu?
- Có regression nào từng được test cũ phát hiện?
- Khi test mới thay đổi, protection nào cần đánh giá lại?

Không dùng evidence lịch sử thay cho lần chạy hiện tại khi build, topology, config hoặc contract đã thay đổi đáng kể.

### 10.2. Giữ artifact bất biến

Artifact nên được lưu theo Run ID và có digest để phát hiện thay đổi. Nếu report được cập nhật hoặc redacted, giữ bản gốc theo retention policy hoặc ghi rõ transform và provenance. Không chỉ lưu dashboard screenshot; cần giữ dữ liệu máy có thể truy vấn nếu chính sách cho phép.

## 11. Chứng minh test đại diện giữ được protection

Sau khi hợp nhất, cần xác minh rằng test mới vẫn phát hiện được các lỗi mà test cũ từng bảo vệ.

Các cách:
- Chạy test mới và so sánh mọi assertion.
- Replay fault profile tương đương trong môi trường cô lập.
- Dùng historical regression fixture nếu có thể tái tạo.
- Mutation testing hoặc fault seeding để xác minh oracle phát hiện lỗi mục tiêu.
- Kiểm tra coverage matrix và traceability.
- So sánh output schema và evidence bundle.
- Kiểm tra failure ở từng phase không bị swallow.
- Review bởi owner của risk và test.

### 11.1. Mutation/fault seeding

Có thể cố ý đưa một defect nhỏ vào test fixture hoặc mock để xác minh assertion phát hiện được. Ví dụ:
- Bỏ giới hạn retry để kiểm tra retry-budget assertion.
- Không release connection để kiểm tra pool-recovery assertion.
- Bỏ fencing check trong fixture để kiểm tra stale-writer oracle.
- Không restore một key sau failover để kiểm tra reconciliation.
- Bỏ một event ack để kiểm tra message durability assertion.

Mutation phải nằm trong fixture hoặc environment cô lập. Không đưa fault thử nghiệm vào production. Nếu test mới không phát hiện mutation mà test cũ từng phát hiện, chưa đủ cơ sở để xóa test cũ.

### 11.2. So sánh protection, không chỉ so sánh pass/fail

Hai test cùng pass không chứng minh chúng tương đương. Cần so:
- Failure mode được kích hoạt.
- Assertion thực sự được thực thi.
- Oracle có đủ dữ liệu.
- Failure injection có hiệu lực.
- Recovery path có được chạy.
- Evidence có thể truy vết.
- Test có bắt được defect đại diện không.

Một test mới pass vì fault injector không áp dụng được là test không hợp lệ, không phải replacement thành công.

## 12. Quản lý flaky test trong quá trình tinh gọn

Flaky test thường bị nhầm với duplicate vì nó tạo nhiều CI noise. Nhưng flakiness và duplication là hai vấn đề khác nhau.

Flakiness có thể do:
- Race condition của SUT.
- Timing assumption trong test.
- Environment noise.
- Load generator saturation.
- Fault injector timing không xác định.
- Test data dùng chung.
- Cleanup không hoàn chỉnh.
- Assertion phụ thuộc vào thứ tự không được bảo đảm.

Cách xử lý:
1. Ghi failure signature và seed.
2. Phân loại product/environment/tool.
3. Xác định tính tái lập.
4. Sửa nguyên nhân hoặc đánh dấu inconclusive có thời hạn.
5. Giữ risk coverage trong thời gian điều tra.
6. Chỉ deprecate nếu có replacement chứng minh protection tương đương.

Không xóa một test bắt race hiếm chỉ vì nó thỉnh thoảng fail. Flaky failure có thể là evidence của lỗi reliability thực sự.

## 13. Bảo vệ SLI/SLO, RTO và RPO sau khi giảm suite

Việc loại test cần được đánh giá theo risk và operational objective.

### 13.1. SLI/SLO

Giữ lại:
- Request success/error rate.
- Tail latency.
- Retry và timeout budget.
- Queue age và throughput.
- Resource saturation/leak.
- Business invariant.
- Stable recovery window.

Nếu hai test đo cùng SLI nhưng ở hai failure mode khác nhau, có thể vẫn cần cả hai. Cùng một metric không có nghĩa cùng một risk.

### 13.2. RTO

Một test có thể đo detection time, promotion time, first successful request và stable recovery. Khi hợp nhất, phải giữ các mốc này riêng; một metric “total duration” có thể che mất giai đoạn nào chậm.

### 13.3. RPO

Giữ bằng chứng về:
- Acknowledged write IDs trước fault.
- Commit position hoặc durable log position.
- Data còn lại sau recovery.
- Missing/duplicate transaction.
- Reconciliation output.
- Thời điểm recovery point được xác nhận.

Không thay test RPO bằng một test chỉ kiểm tra health endpoint hoặc request success.

### 13.4. Data consistency

Giữ oracle cho:
- Lost update.
- Duplicate side effect.
- Stale read theo consistency contract.
- Split-brain/stale writer.
- Message loss hoặc redelivery.
- Invariant sau rollback và replay.

Nếu scenario bị xóa là nguồn duy nhất kiểm tra một invariant, phải chuyển assertion sang replacement trước khi deprecate.

## 14. Quy trình deprecation có kiểm soát

Một quy trình có thể thực hiện theo các bước:

1. **Inventory:** thu thập danh sách test và execution history.
2. **Normalize:** chuẩn hóa scenario signature và risk tags.
3. **Compare:** phân biệt exact duplicate, overlap, complementary và unknown.
4. **Map:** tạo coverage matrix trước/sau.
5. **Select:** chọn representative scenario theo risk và evidence quality.
6. **Merge:** hợp nhất assertion/fault phase nếu không làm mất isolation hoặc diagnosis.
7. **Validate:** chạy replacement và kiểm tra fault/oracle.
8. **Review:** owner xác nhận risk coverage và CI disposition.
9. **Deprecate:** ngừng schedule test cũ, giữ source/artifact lineage theo policy.
10. **Observe:** theo dõi các run sau thay đổi để phát hiện coverage gap.
11. **Rollback:** khôi phục test cũ nếu replacement không đạt hoặc xuất hiện regression.

Mỗi bước cần có owner và record. Không xóa hàng loạt test bằng một script chỉ dựa trên tên hoặc độ tương đồng văn bản.

### 14.1. Deprecate trước, delete sau

Có thể đánh dấu test cũ là deprecated và ngừng đưa vào CI gate trong một giai đoạn quan sát đã định, nhưng vẫn giữ source và lịch sử. Nếu replacement ổn định và review hoàn tất, việc xóa source có thể được thực hiện theo repository policy. Artifact lịch sử và mapping vẫn cần được giữ theo retention policy.

Đây là cách giảm rủi ro khi chưa đủ dữ liệu để chứng minh replacement tương đương qua nhiều build hoặc environment.

## 15. Ví dụ: hợp nhất hai test dependency timeout

Giả sử suite có hai test:

- REL-DEP-014: inject response latency vào inventory API; kiểm tra retry budget và request deadline.
- REL-DEP-022: inject response latency vào inventory API; kiểm tra connection release và queue recovery.

Cả hai có cùng topology, workload và fault duration. Khi xem chi tiết, fault mechanism giống nhau, nhưng assertions khác nhau.

Một replacement có thể:
1. Giữ cùng fault manifest.
2. Ghi retry attempts và deadline outcome.
3. Theo dõi connection pool wait/active/idle.
4. Theo dõi queue depth và oldest age.
5. Gỡ fault và xác minh pool/queue về stable window.
6. Chạy invariant checker để bảo đảm không có duplicate reservation.
7. Xuất evidence riêng cho từng assertion ID.

Trước khi deprecate test cũ:
- Chạy replacement với cùng seed và profile.
- Xác minh cả hai nhóm assertion đều thực thi.
- Inject mutation làm retry vượt budget để kiểm tra detector.
- Inject fixture giữ connection để kiểm tra pool leak assertion.
- So sánh artifacts và mapping.
- Giữ lịch sử REL-DEP-014/022 cùng evidence lineage.

Nếu hai test có khác biệt về timing hoặc một test kiểm tra connection reset thay vì latency, chúng không còn là exact duplicate; cần giữ riêng hoặc thiết kế phase riêng cho fault mechanism đó.

## 16. Ví dụ: không gộp hai test failover chỉ vì cùng đo RTO

Test A làm primary process crash và đo failover detection/promotion. Test B làm mất network giữa các failure domain và kiểm tra quorum, fencing, data consistency.

Cả hai có thể đo RTO và request availability, nhưng:
- Process crash không tạo cùng điều kiện với network partition.
- Network partition có nguy cơ stale writer hoặc split-brain.
- Assertion về quorum và fencing chỉ có ở test B.
- Recovery path và evidence khác nhau.

Không nên xóa một test chỉ vì dashboard hiển thị cùng metric RTO. Có thể chuẩn hóa report schema và dashboard, nhưng giữ hai scenario vì failure mechanism khác nhau.

## 17. Mẫu coverage mapping và deprecation record

~~~yaml
change_id: REL-SUITE-CLEANUP-008
decision: merge-exact-overlap
review_status: approved-pending-observation

retired_scenarios:
  - scenario_id: REL-DEP-014
    reason: same-fault-and-boundary
    evidence_archive: artifacts/REL-DEP-014/
  - scenario_id: REL-DEP-022
    reason: assertions-preserved-in-replacement
    evidence_archive: artifacts/REL-DEP-022/

replacement:
  scenario_id: REL-DEP-031
  risk_ids:
    - DEP-01
    - DEP-02
  preserved_assertions:
    - retry_budget_not_exceeded
    - request_deadline_respected
    - pool_returns_to_baseline
    - queue_drains_within_budget
    - no_duplicate_reservation
  added_assertions:
    - recovery_stable_window
  fault_manifest: manifests/REL-DEP-031.yml

validation:
  replacement_run_ids:
    - RUN-2026-12-10-001
    - RUN-2026-12-10-002
  fault_application_verified: true
  mutation_checks_passed: true
  evidence_bundle_complete: true

lineage:
  old_to_new:
    REL-DEP-014: REL-DEP-031
    REL-DEP-022: REL-DEP-031

retention:
  preserve_historical_artifacts: true
  preserve_run_manifests: true
  retain_source_during_observation: true

rollback:
  restore_retired_scenarios_if:
    - replacement_assertion_regresses
    - uncovered_failure_mode_detected
    - evidence_collection_becomes_incomplete
~~~

Record phải khớp với thực tế. Chỉ đặt approved khi review đã hoàn tất; không đánh dấu validation pass nếu fault hoặc mutation chưa được xác minh.

## 18. Mẫu CI gate sau khi tinh gọn

~~~yaml
reliability_suite:
  pull_request:
    - scenario_id: REL-DEP-031
      required: true
      timeout_minutes: 8
      evidence:
        - request_results
        - retry_metrics
        - pool_metrics
        - invariant_report

  nightly:
    - scenario_id: REL-FO-011
      required: true
      evidence:
        - failover_timeline
        - replication_position
        - rto_report
        - rpo_reconciliation
    - scenario_id: REL-LOAD-021
      required: true
      evidence:
        - queue_age
        - throughput
        - resource_metrics

  scheduled_soak:
    - scenario_id: REL-SOAK-004
      required: true
      evidence:
        - resource_trends
        - error_rate
        - latency_distribution
        - recovery_window

  deprecation_policy:
    require_coverage_mapping: true
    require_owner_review: true
    require_replacement_validation: true
    preserve_historical_artifacts: true
    allow_unmapped_retirement: false
~~~

CI gate cần giữ các risk-critical scenario ở lịch chạy phù hợp. Chuyển một test từ pull request sang nightly là thay đổi thời điểm feedback, không phải xóa coverage; tuy nhiên release policy phải xác định test nào cần pass trước khi phát hành.

## 19. Tiêu chí đạt và điều kiện dừng

### Tiêu chí đạt

- Mọi scenario có stable ID, owner, risk mapping và metadata đủ để so sánh.
- Exact duplicate được chứng minh bằng failure mechanism, boundary, precondition, assertion và recovery.
- Overlap và complementary coverage được giữ hoặc hợp nhất có mapping.
- Replacement thực thi mọi assertion đã cam kết.
- Fault application/removal được xác minh độc lập.
- Oracle phát hiện được mutation hoặc defect đại diện.
- Historical run và incident lineage được giữ.
- Artifact có Run ID, digest và retention metadata.
- SLI/SLO, consistency, RTO/RPO protection vẫn có test tương ứng.
- CI schedule sau thay đổi vẫn đáp ứng release risk policy.
- Có owner review, deprecation record và rollback path.
- Các run quan sát sau thay đổi không phát hiện coverage gap.

### Điều kiện dừng

- Không thể chứng minh hai scenario tương đương.
- Có assertion hoặc failure mechanism không được replacement bảo vệ.
- Fault injector hoặc oracle không hoạt động đúng.
- Historical evidence hoặc incident lineage bị mất.
- Replacement flaky hoặc không tái lập trong môi trường hợp lệ.
- SLI/SLO, RTO/RPO hoặc invariant quan trọng không còn được kiểm tra.
- Không có owner chịu trách nhiệm cho risk.
- Không có phương án khôi phục test cũ nếu phát hiện lỗ hổng.

Khi evidence chưa đủ, giữ scenario và tiếp tục thu thập dữ liệu. Chi phí chạy thêm một test thường dễ kiểm soát hơn chi phí phát hành một thay đổi làm mất lớp bảo vệ quan trọng.

## 20. Metric đánh giá chất lượng suite sau tinh gọn

Theo dõi:
- Tổng runtime theo CI stage.
- Runtime p50/p95 của từng scenario.
- Tỷ lệ test hợp lệ và inconclusive.
- Flaky rate và rerun rate.
- Số risk ID được bảo vệ.
- Số failure mechanism có test hợp lệ.
- Tỷ lệ assertion được thực thi thành công.
- Evidence completeness.
- Defect detection và regression escape.
- Chi phí environment/fault injection.
- Thời gian từ failure đến triage.
- Số scenario deprecated nhưng còn trong observation window.

Không dùng số lượng test làm chỉ số chất lượng duy nhất. Một suite nhỏ hơn có thể tốt hơn nếu coverage và evidence giữ nguyên; suite nhỏ hơn nhưng bỏ mất failure mode hiếm là một regression.

### 20.1. Đo coverage theo risk

Có thể tính tỷ lệ risk có ít nhất một scenario hợp lệ:

\[
RiskCoverage =
\frac{\text{Risk IDs có scenario hợp lệ}}
{\text{Tổng Risk IDs trong phạm vi}}
\]

Chỉ số này cần đi cùng mức độ quan trọng và chiều sâu coverage. Một risk có một smoke test đơn giản không tương đương risk được kiểm tra bằng fault injection, invariant oracle và recovery test.

## 21. Checklist loại bỏ kịch bản trùng nhưng giữ bằng chứng

- [ ] Đã kiểm kê scenario IDs, owner, risk IDs và execution history.
- [ ] Đã chuẩn hóa boundary, precondition, workload, fault và assertion.
- [ ] Đã phân biệt exact duplicate, overlap, complementary và unknown.
- [ ] Đã so sánh failure mechanism thay vì chỉ symptom hoặc test name.
- [ ] Đã tạo coverage matrix trước và sau thay đổi.
- [ ] Mọi assertion của test cũ có mapping đến replacement hoặc test còn lại.
- [ ] Replacement chạy với fault profile hợp lệ và xác minh được.
- [ ] Mutation/fault seeding chứng minh oracle còn phát hiện defect mục tiêu.
- [ ] SLI/SLO, data consistency, RTO/RPO và recovery evidence vẫn được bảo vệ.
- [ ] Historical artifacts, run manifests và incident lineage được giữ.
- [ ] Deprecation record có lý do, reviewer, owner và rollback path.
- [ ] CI schedule giữ critical guardrail ở đúng stage.
- [ ] Test flaky được điều tra riêng, không tự động xóa.
- [ ] Artifact có Run ID, digest và retention policy.
- [ ] Có observation window sau thay đổi và theo dõi regression escape.

## 22. Ghi nhớ

Hai kịch bản chỉ thực sự trùng khi chúng bảo vệ cùng một risk bằng cùng failure mechanism, boundary, precondition, oracle và recovery expectation. Cùng tên, cùng symptom, cùng metric hoặc cùng kết quả pass không đủ để kết luận tương đương. Overlap và complementary coverage thường vẫn cần được giữ.

Trước khi loại test, hãy tạo scenario signature và coverage matrix, chọn replacement theo risk, chuyển toàn bộ assertion, xác minh fault và oracle, rồi lưu evidence lineage từ test cũ sang test mới. Giữ artifacts lịch sử, RTO/RPO, SLI/SLO và data invariant có thể truy vết. Chỉ deprecate khi có bằng chứng protection được giữ và có đường rollback nếu coverage gap xuất hiện.
