# Phân loại lỗi sản phẩm, môi trường và công cụ gây lỗi

Một bài kiểm thử độ tin cậy thất bại chưa tự động chứng minh sản phẩm có lỗi. Request timeout có thể do service xử lý chậm, network của môi trường test bị mất gói, load generator không phát đủ tải hoặc collector không ghi nhận response. Ngược lại, một test runner báo lỗi hạ tầng không có nghĩa sản phẩm được miễn đánh giá: hệ thống có thể đã làm mất dữ liệu trước khi runner mất kết nối.

Muốn đưa ra quyết định đúng, nhóm cần xác định lỗi thuộc **sản phẩm (product)**, **môi trường (environment)** hay **công cụ (tool)**, đồng thời giữ lại bằng chứng về những gì đã xảy ra. Phân loại sai làm CI chặn nhầm bản phát hành, bỏ lọt lỗi reliability hoặc khiến nhóm mất nhiều thời gian điều tra lại một test không hợp lệ.

Bài học này thuộc chương **Tự động hóa và CI** của module **kiểm thử độ tin cậy**, tập trung vào **Phân loại lỗi sản phẩm, môi trường và công cụ gây lỗi**. Mục tiêu là thiết kế taxonomy, xác định ranh giới trách nhiệm, thu thập bằng chứng, tự động phân loại có mức độ tin cậy và quyết định test nào được tính là pass, fail hay inconclusive. Các kết luận cần gắn với SLI/SLO, fault injection, RTO/RPO và tính toàn vẹn dữ liệu.

## 1. Vì sao phải phân loại nguyên nhân?

Trong reliability testing, cùng một triệu chứng có thể xuất phát từ nhiều nguyên nhân. Ví dụ, p99 latency tăng có thể do:
- SUT xử lý request chậm hoặc giữ connection quá lâu.
- Database dùng chung bị noisy neighbor hoặc throttling ngoài phạm vi test.
- Load generator chạy hết CPU và tạo tải không đều.
- Metrics collector scrape chậm hoặc gộp sai cửa sổ.
- Fault injector vô tình tạo mức packet loss lớn hơn kịch bản đã khai báo.

Nếu mọi trường hợp đều được ghi là product failure, nhóm có thể sửa sai thành phần hoặc làm giảm độ tin cậy của CI. Nếu mọi trường hợp đều bị gán cho môi trường, lỗi sản phẩm có thể bị che khuất. Nếu một tool failure được retry cho đến khi xanh mà không lưu lần chạy đầu, báo cáo sẽ đánh mất bằng chứng quan trọng.

Phân loại phục vụ bốn quyết định:

1. **Tính hợp lệ của lần chạy:** test có thực sự thực hiện đúng workload, fault và điều kiện đã định không?
2. **Đánh giá sản phẩm:** SUT có vi phạm contract hoặc acceptance criteria trong điều kiện hợp lệ không?
3. **Hành động tiếp theo:** sửa code/config, khôi phục môi trường, sửa harness/tool hay điều tra thêm?
4. **CI disposition:** fail build, đánh dấu infrastructure failure, retry có kiểm soát hay chuyển sang review thủ công?

Một lần chạy có thể có nhiều sự kiện và nhiều nguyên nhân. Phân loại cần gắn với từng failure event và từng kết luận của test, không chỉ gắn một nhãn duy nhất cho toàn pipeline.

## 2. Ba nhóm lỗi chính

### 2.1. Product failure — lỗi sản phẩm

Product failure xảy ra khi sản phẩm được kiểm thử (system under test, SUT) không đáp ứng contract, invariant hoặc acceptance criteria trong điều kiện test hợp lệ.

Ví dụ:
- Service không chuyển sang degraded mode khi dependency lỗi theo kịch bản.
- Failover hoàn tất nhưng request quan trọng vượt RTO đã cam kết.
- Acknowledged write bị mất sau failover, vượt durability/RPO contract.
- Retry tạo giao dịch trùng hoặc làm sai dữ liệu.
- Connection pool không được giải phóng sau timeout và cuối cùng làm cạn tài nguyên.
- SLI error rate hoặc tail latency vượt ngưỡng trong workload hợp lệ.
- Recovery hoàn tất ở health probe nhưng business journey vẫn không thể sử dụng.
- Leader cũ tiếp tục ghi sau khi quyền đã chuyển và fencing contract bị vi phạm.

Product failure không nhất thiết là bug trong source code. Cấu hình sản phẩm, policy retry, timeout, resource limit, migration hoặc cách triển khai cũng thuộc phạm vi sản phẩm nếu nhóm sở hữu và cam kết hành vi đó.

### 2.2. Environment failure — lỗi môi trường

Environment failure xảy ra khi điều kiện bên ngoài SUT không đáp ứng precondition của test hoặc lệch khỏi môi trường mục tiêu đã khai báo.

Ví dụ:
- Node test bị reboot ngoài kịch bản.
- Network testbed mất kết nối do sự cố hạ tầng không được inject có chủ đích.
- Database dùng chung bị throttling bởi workload khác.
- DNS, certificate, secret hoặc credential của môi trường test sai/hết hạn.
- Quota cloud hoặc disk capacity của test environment bị cạn ngoài profile.
- Clock synchronization lệch quá giới hạn khiến timeline hoặc lease test không hợp lệ.
- Dependency giả lập không chạy đúng version hoặc endpoint.
- Test data bị thay đổi bởi một job khác.
- Cluster thiếu replica so với topology được khai báo.

Ranh giới môi trường phải được định nghĩa trước. Một dependency có thể thuộc sản phẩm trong một test scope nhưng là môi trường trong test scope khác. Ví dụ, nếu mục tiêu là kiểm thử toàn bộ checkout platform gồm service và database, lỗi database có thể là product/system failure. Nếu mục tiêu chỉ kiểm thử service adapter với database test fixture do nhóm khác vận hành, database fixture không sẵn sàng có thể là environment failure.

### 2.3. Tool failure — lỗi công cụ

Tool failure xảy ra khi công cụ thực hiện, điều phối, đo hoặc thu thập test không hoạt động đúng theo contract.

Ví dụ:
- Load generator không phát được arrival rate đã yêu cầu.
- Test runner bị crash hoặc mất worker giữa chừng.
- Fault injector không áp dụng fault, áp dụng sai target hoặc không gỡ fault.
- Monitoring agent drop metrics hoặc ghi sai timestamp.
- Test script tạo request không đúng payload hoặc không kiểm tra response.
- Artifact collector không lưu log, trace hoặc report.
- CI orchestrator hủy job do timeout cấu hình sai.
- Harness tính throughput bằng attempt count thay vì logical operations.

Tool failure có thể làm test không hợp lệ, nhưng cần kiểm tra xem SUT có side effect hoặc lỗi độc lập trước thời điểm tool hỏng hay không. Không được tự động xóa mọi product evidence chỉ vì tool cũng gặp sự cố.

### 2.4. Mixed và inconclusive

Một lần chạy có thể chứa nhiều nhóm:
- Tool phát tải vượt mức cấu hình, khiến môi trường quá tải và SUT cũng vi phạm contract.
- Environment network bị chập chờn, SUT xử lý một phần request sai, collector đồng thời mất trace.
- Fault injector áp dụng đúng, nhưng cleanup tool không gỡ fault và môi trường tiếp tục suy giảm.
- SUT gây resource leak, sau đó runner hết thời gian chờ và bị hủy.

Dùng **mixed** khi có bằng chứng cho thấy nhiều nhóm cùng góp phần. Dùng **inconclusive** khi evidence chưa đủ để xác định nguyên nhân hoặc tính hợp lệ của test. Không ép mọi trường hợp vào một trong ba nhóm chỉ để dashboard không có trạng thái trống.

## 3. Xác định ranh giới SUT trước khi chạy

Phân loại chỉ đáng tin khi biết thành phần nào nằm trong phạm vi sản phẩm.

Ghi rõ:
- SUT services, process, containers và node.
- Dependency thuộc sản phẩm, dependency bên ngoài và test doubles.
- Database, queue, cache, network và identity provider.
- Control plane và data plane.
- Load generator, runner, chaos/fault injector và monitoring.
- CI orchestration, artifact storage và test data provisioning.
- Owner của từng thành phần và SLA/SLO liên quan.

Một sơ đồ đơn giản có thể giúp xác định trách nhiệm:

~~~text
CI Orchestrator
   |
   +---- Test Runner / Harness -------- Tool scope
   |          |
   |          +---- Load Generator ---- Tool scope
   |          +---- Fault Controller - Tool scope
   |          +---- Metrics Collector - Tool scope
   |
   +---- Test Environment ------------- Environment scope
   |          |
   |          +---- Network / DNS
   |          +---- Test Cluster / Nodes
   |          +---- External Test Dependency
   |
   +---- System Under Test ------------ Product scope
              |
              +---- Service
              +---- Database / Queue (if in product contract)
              +---- Cache / Failover / Recovery path
~~~

Sơ đồ phải phản ánh phạm vi của bài test cụ thể. Nếu database nằm trong product boundary, không được gán database outage thành environment failure chỉ vì database do một team khác quản lý.

### 3.1. Ghi owner và contract

Mỗi dependency nên có:
- Owner/team.
- Version hoặc build.
- Endpoint/identity.
- Health signal.
- Capacity/quota.
- Expected behavior khi unavailable.
- Có nằm trong SUT boundary hay không.
- Evidence source độc lập.

Ranh giới không nên thay đổi sau khi test thất bại chỉ để chuyển trách nhiệm. Nếu scope ban đầu sai, ghi nhận thay đổi và đánh giá lại tính hợp lệ.

## 4. Phân biệt injected fault với environment failure

Reliability test chủ động tạo lỗi. Vì vậy, không thể gán mọi network error, process restart hoặc dependency timeout là environment failure.

**Injected fault** là điều kiện được khai báo trong test plan, áp dụng lên đúng target, trong đúng thời gian và cường độ, có bằng chứng xác nhận. Ví dụ: chặn 20% packet trên một link test trong 60 giây.

**Unexpected environment failure** là biến động ngoài kịch bản hoặc vượt phạm vi cho phép. Ví dụ: cả test cluster mất kết nối quản trị do sự cố switch ngoài fault domain.

**Product response to injected fault** là hành vi SUT cần được đánh giá. Ví dụ: khi dependency test bị chặn, SUT phải giới hạn retry và giữ error rate trong ngưỡng degraded mode.

**Tool-induced invalidity** xảy ra khi fault injector không áp dụng đúng profile, target hoặc duration. Ví dụ: tool báo inject 20% packet loss nhưng thực tế áp dụng lên toàn bộ cluster hoặc không áp dụng được.

Mỗi fault cần có manifest và audit:
- Fault ID và Run ID.
- Target selector.
- Fault type và tham số.
- Requested start/end.
- Actual applied/removed timestamps.
- Agent/controller identity.
- Result và error từ controller.
- Telemetry xác nhận trạng thái fault trên target.

Không chỉ dựa vào log “command succeeded” của injector; cần một tín hiệu độc lập để xác minh fault thực sự có hiệu lực.

## 5. Định nghĩa failure event và test outcome

Một test run có thể chứa nhiều failure event. Ví dụ, dependency timeout bắt đầu ở phút thứ hai; SUT mở circuit breaker ở phút thứ ba; runner mất kết nối ở phút thứ tư; collector ghi lại recovery sau đó nhưng thiếu một số metric.

Nên lưu hai lớp dữ liệu:

- **Failure event:** sự kiện cụ thể như timeout, process crash, invariant violation, injector error hoặc collector gap.
- **Test outcome:** kết luận tổng thể của run theo acceptance criteria và evidence.

Một taxonomy outcome có thể gồm:

| Outcome | Ý nghĩa | CI disposition thường dùng |
|---|---|---|
| PASS | Test hợp lệ, mọi acceptance criteria đạt | Pass |
| PRODUCT_FAIL | Test hợp lệ, SUT vi phạm criteria | Fail build hoặc policy gate |
| ENVIRONMENT_FAIL | Precondition môi trường không đạt hoặc có sự cố ngoài scope | Infrastructure failure, sửa môi trường rồi chạy lại |
| TOOL_FAIL | Harness/tool không thực hiện hoặc đo test đúng | Tool failure, sửa tool rồi chạy lại |
| MIXED | Có nhiều nguyên nhân đã xác nhận | Review theo evidence; không tự động bỏ product finding |
| INCONCLUSIVE | Không đủ evidence để kết luận | Manual triage hoặc rerun có kiểm soát |
| ABORTED | Test dừng theo stop condition hoặc người vận hành | Ghi lý do; không coi là pass |

Outcome phải phản ánh acceptance criteria. Một test aborted vì SUT làm mất invariant vẫn là product finding, dù pipeline đã dừng sớm.

## 6. Thu thập evidence trước khi phân loại

Không phân loại chỉ dựa trên một dòng exception hoặc exit code. Tối thiểu cần có:

### 6.1. Run identity và cấu hình

- Run ID, test case ID và attempt ID.
- Commit/build/image digest của SUT.
- Config revision và feature flag revision.
- Environment ID, region, cluster và node labels.
- Workload profile, arrival rate, concurrency và duration.
- Fault manifest và actual fault events.
- Test runner, load generator, injector và collector version.
- Start/end time và deadline.

### 6.2. SUT evidence

- Application logs, structured errors và traces.
- Request/operation ID, attempt ID và correlation ID.
- Health/readiness/liveness transitions.
- Resource metrics: CPU, memory, threads, connections, queue.
- Dependency latency/error và retry count.
- Database transaction/commit records.
- Failover, leader election, replication lag và fencing events.
- Business invariant checker và reconciliation result.

### 6.3. Environment evidence

- Node/container/VM events.
- Network, DNS, storage và certificate health.
- Cloud quota, throttling và provider events.
- Dependency health và version.
- Clock synchronization và time offset.
- Test data version và mutation audit.
- Co-tenant/noisy-neighbor signals nếu có.

### 6.4. Tool evidence

- Runner logs và worker heartbeat.
- Load generator achieved rate, dropped iterations và local saturation.
- Fault injector requested vs actual state.
- Collector scrape errors, dropped samples và clock health.
- Artifact upload/download status.
- CI job cancellation/timeout reason.
- Harness assertions, test script version và exit status.

Một evidence bundle tốt có thể nối các nguồn bằng Run ID, operation ID, node ID, fault ID và timestamp.

## 7. Timeline: phân biệt nguyên nhân với hệ quả

Thứ tự sự kiện thường giúp loại trừ giả thuyết.

Ví dụ:
- Nếu load generator CPU đã bão hòa trước khi SUT latency tăng, tool có thể là nguyên nhân đầu tiên.
- Nếu SUT connection pool cạn trước khi runner mất heartbeat, product failure có thể đã xảy ra trước tool failure.
- Nếu node test bị reboot trước khi fault injector chạy, environment failure có thể làm test không hợp lệ.
- Nếu fault injector báo lỗi nhưng target không đổi trạng thái, test không chứng minh SUT xử lý fault đó.
- Nếu collector mất metrics nhưng application logs và client results vẫn đầy đủ, chỉ một phần evidence bị thiếu.

Tạo timeline thống nhất với:
- UTC wall-clock timestamps cho đối chiếu hệ thống.
- Monotonic durations trong từng process để đo elapsed time.
- Event sequence number hoặc revision.
- Run ID, fault ID và correlation ID.
- Requested time và actual time cho mọi action.

Clock skew có thể làm thứ tự timestamp giữa host sai. Hãy dùng sequence, trace parent-child, commit position hoặc event source có thứ tự để xác minh.

### 7.1. Causality không đồng nghĩa tương quan

Hai sự kiện xuất hiện gần nhau không chứng minh sự kiện đầu gây ra sự kiện sau. Cần bằng chứng:
- Sự kiện đầu xảy ra trước.
- Có đường tác động hợp lý.
- Target/identity khớp.
- Có counterfactual hoặc rerun giúp xác nhận khi cần.
- Không có một biến môi trường thứ ba giải thích cả hai.

Ghi mức độ tin cậy của kết luận: confirmed, probable, possible hoặc unknown.

## 8. Dấu hiệu phân biệt theo nhóm

| Dấu hiệu | Product | Environment | Tool |
|---|---|---|---|
| SUT vi phạm invariant trong test hợp lệ | Mạnh | Yếu nếu precondition đạt | Yếu |
| Node test reboot ngoài fault plan | Không trực tiếp | Mạnh | Yếu |
| Load generator achieved rate thấp do CPU local | Không đủ để kết luận | Yếu | Mạnh |
| Fault injector không tác động target | Không chứng minh product response | Có thể | Mạnh |
| SUT crash khi nhận workload hợp lệ | Mạnh | Cần loại trừ host failure | Cần loại trừ harness |
| Collector mất sample nhưng client logs đầy đủ | Chưa đủ kết luận | Không nhất thiết | Mạnh |
| Database test fixture hết quota ngoài profile | Tùy boundary | Mạnh nếu ngoài SUT | Yếu |
| SUT retry vô hạn sau dependency 503 được inject đúng | Mạnh | Không | Không |
| Runner timeout sau khi SUT đã ghi duplicate | Product finding vẫn có thể tồn tại | Có thể phụ trợ | Tool issue thứ cấp |
| Clock skew làm lease test không hợp lệ | Có thể ảnh hưởng SUT nếu clock là contract | Mạnh nếu ngoài scope | Có thể nếu clock của agent |

Bảng này là heuristic. Quyết định cuối cần dựa vào scope, contract và evidence của run.

## 9. Quy trình phân loại theo từng bước

### Bước 1: Xác nhận test có hợp lệ không

Kiểm tra:
- Precondition đạt trước khi bắt đầu.
- Đúng build/config và topology.
- Workload generator đạt profile trong sai số cho phép.
- Fault được áp dụng đúng target, intensity và duration.
- Test data và credentials hợp lệ.
- Monitoring và evidence source hoạt động đủ.
- Không có sự kiện ngoài scope làm thay đổi điều kiện.

Nếu test không hợp lệ, không dùng kết quả để chứng minh pass. Tuy nhiên, vẫn giữ lại mọi product finding độc lập đã có bằng chứng.

### Bước 2: Xác định acceptance criterion bị vi phạm

Ví dụ:
- Error rate vượt SLO.
- p99 vượt latency budget.
- Failover duration vượt RTO.
- Data loss vượt RPO.
- Invariant bị vi phạm.
- Queue không drain trong recovery window.
- Retry amplification vượt budget.
- Một workload class bị starvation.

Gắn từng violation với event, metric và operation IDs cụ thể.

### Bước 3: Xác định thành phần tạo sự kiện đầu tiên

Đối chiếu SUT, environment và tool timeline. Phân biệt symptom với trigger:
- Request timeout là symptom.
- Dependency latency, thread starvation hoặc injector action có thể là trigger.
- CI job canceled là outcome của orchestration, không nhất thiết là root cause.

### Bước 4: Kiểm tra ownership boundary

Xác định thành phần trigger thuộc SUT, environment hay tool theo scope đã khai báo. Nếu dependency nằm ngoài scope, xác minh nó có đáp ứng precondition hay không.

### Bước 5: Kiểm tra các nguyên nhân đồng thời

Không dừng ở nguyên nhân đầu tiên nếu còn evidence về product defect. Ví dụ, network testbed bị chập chờn có thể làm SUT lỗi; nếu SUT contract yêu cầu chịu được mức jitter đó, đây vẫn là product failure.

### Bước 6: Gán category và confidence

Mỗi finding có:
- Primary category.
- Contributing categories nếu có.
- Confidence.
- Evidence references.
- Acceptance criterion.
- Impact và severity.
- Next action/owner.

Nếu chưa đủ bằng chứng, dùng inconclusive thay vì đoán.

### Bước 7: Quyết định CI

Áp dụng policy đã thống nhất: product failure chặn release; environment/tool failure tạo infrastructure/tool status và rerun có kiểm soát; mixed cần giữ product findings; inconclusive không được tự đổi thành pass.

## 10. Product failure trong reliability testing

Một số tình huống product failure điển hình:

### 10.1. Dependency failure

Fault injector chặn đúng dependency theo manifest. SUT:
- Retry không giới hạn.
- Không mở circuit breaker theo policy.
- Giữ thread/connection vô hạn.
- Không trả degraded response.
- Tạo duplicate operation khi retry.
- Không phục hồi sau khi dependency trở lại.

Nếu precondition và injection đều hợp lệ, đây là product finding.

### 10.2. Failover và recovery

Node primary bị cô lập đúng kịch bản, standby đủ điều kiện. Product failure có thể gồm:
- Failover vượt RTO.
- Split-brain hoặc stale writer.
- Acknowledged write bị mất ngoài RPO.
- Read/write path không hội tụ.
- Failback quá sớm làm dữ liệu lùi version.
- Service báo healthy nhưng business journey chưa phục hồi.

### 10.3. Long-running execution

Workload chạy đúng duration và profile, nhưng:
- Memory tăng liên tục đến OOM.
- Latency/error rate xấu dần theo thời gian.
- Resource leak làm pool cạn.
- Retry/queue backlog không được drain.
- Process restart không khôi phục checkpoint.
- Dữ liệu bị duplicate sau replay.

Đây là product failure nếu môi trường và tool không gây sai lệch.

### 10.4. Concurrency và consistency

Trong contention hợp lệ:
- Lost update.
- Duplicate side effect.
- Transaction invariant violation.
- Stale read vượt consistency contract.
- Starvation vượt wait budget.
- Lock/lease không được giải phóng.
- Queue consumer làm mất message đã acknowledge.

Không gán thành environment failure chỉ vì database hoặc queue là nơi phát hiện lỗi; hãy xem boundary và contract của hệ thống.

## 11. Environment failure trong reliability testing

### 11.1. Topology lệch so với manifest

Ví dụ test yêu cầu ba replica nhưng chỉ có hai node Ready trước khi chạy; hoặc test yêu cầu hai availability zone nhưng cả hai replica nằm cùng một zone. Kết quả failover không phản ánh topology đã cam kết.

Cần chặn test trước khi inject nếu topology không đạt.

### 11.2. Capacity hoặc quota ngoài profile

Nếu test environment bị giới hạn CPU/memory/network thấp hơn cấu hình đã khai báo, load profile có thể không hợp lệ. Nếu SUT tự yêu cầu resource limit đó như một phần product deployment contract, cần phân loại theo ownership; không mặc định là environment.

### 11.3. Dependency test không khỏe

Nếu mock/stub hoặc external test dependency không đáp ứng precondition trước test, không thể kết luận SUT xử lý failure scenario. Kiểm tra health và version của dependency trước khi chạy.

### 11.4. Clock, DNS, identity và secret

Các lỗi này có thể tạo triệu chứng giống product:
- Clock skew làm token hết hạn hoặc lease timeout.
- DNS trả endpoint cũ.
- Certificate hết hạn.
- Secret rotation chưa đồng bộ.
- Identity provider test không sẵn sàng.

Cần ghi health của những dịch vụ nền và kiểm tra precondition độc lập.

## 12. Tool failure trong reliability automation

### 12.1. Load generator

Kiểm tra:
- Achieved arrival rate so với target.
- Dropped/late iterations.
- Generator CPU, memory và network.
- Số generator worker thực sự hoạt động.
- Clock/timer resolution.
- Connection pool của generator.
- Local queue và retry của generator.

Nếu generator chỉ phát 60% tải mục tiêu, test không chứng minh SUT chịu được tải đã yêu cầu. Không tăng concurrency của SUT để bù một generator bị nghẽn mà không ghi nhận.

### 12.2. Fault injector

Kiểm tra:
- Target selector có khớp node/service không.
- Fault được apply hay chỉ command được enqueue.
- Intensity và duration thực tế.
- Cleanup/rollback có hoàn tất không.
- Có tác động ngoài target không.
- Audit event có correlation với Run ID không.

Nếu injector không thể chứng minh fault đã áp dụng, kết quả test fault scenario là inconclusive hoặc tool failure.

### 12.3. Metrics và trace collector

Kiểm tra:
- Scrape/export errors.
- Dropped spans/samples.
- Buffer overflow.
- Label cardinality và sampling.
- Clock offset.
- Missing time windows.
- Dashboard query/version.

Thiếu telemetry không nhất thiết chứng minh SUT fail. Nhưng nếu acceptance criterion cần metric đó và không có nguồn thay thế, test không đủ evidence để pass.

### 12.4. Test runner và CI orchestrator

Kiểm tra:
- Worker heartbeat.
- Job cancellation reason.
- Runner resource limits.
- Test timeout và global timeout.
- Artifact upload.
- Exit code mapping.
- Retry policy của CI.
- Cleanup hook và environment teardown.

Runner crash sau khi SUT đã tạo side effect không xóa nghĩa vụ đối soát side effect đó.

## 13. Phân loại tự động: dùng rule trước, ML sau

Có thể tự động phân loại một phần bằng các rule có thể giải thích. Không nên để một classifier dựa trên exception text duy nhất tự động gán root cause.

Ví dụ rule:
- Nếu preflight topology fail trước test start → environment failure.
- Nếu injector apply result là failed và independent target verification không thấy fault → tool failure/test invalid.
- Nếu achieved load thấp do generator saturation → tool failure/test invalid.
- Nếu SUT invariant checker báo violation trong run hợp lệ → product failure.
- Nếu collector thiếu metric nhưng client results và audit đầy đủ → tiếp tục đánh giá với evidence còn lại; ghi tool telemetry gap.
- Nếu nhiều nhóm cùng có evidence causal → mixed.
- Nếu không đủ evidence hoặc timeline mâu thuẫn → inconclusive.

Rule nên có:
- Input evidence cụ thể.
- Version và owner.
- Reason code.
- Confidence.
- False-positive handling.
- Manual override có audit.

Machine learning có thể hỗ trợ gợi ý dựa trên lịch sử, nhưng quyết định gate quan trọng nên có rule và evidence có thể giải thích. Không dùng model score để xóa một invariant violation đã được xác nhận.

## 14. CI disposition và retry policy

### 14.1. Product failure

- Mark run là product fail.
- Giữ artifacts và evidence.
- Gắn owner theo SUT component.
- Chặn gate theo severity/policy.
- Không retry tự động để biến kết quả thành pass.
- Rerun chỉ nhằm tái hiện hoặc xác nhận fix, vẫn giữ kết quả ban đầu.

### 14.2. Environment failure

- Mark infrastructure/environment failure.
- Ghi thành phần và precondition vi phạm.
- Khôi phục môi trường.
- Chỉ rerun sau khi health check xác nhận sẵn sàng.
- Không ghi pass cho lần chạy không hợp lệ.
- Giữ evidence để phân tích nếu environment failure có thể tác động SUT.

### 14.3. Tool failure

- Mark tool failure.
- Ghi tool/version/worker và thao tác thất bại.
- Sửa hoặc khôi phục tool.
- Kiểm tra side effect và cleanup trước rerun.
- Không retry vô hạn; có giới hạn số lần và reason code.

### 14.4. Mixed và inconclusive

Mixed cần giữ tất cả finding đã xác nhận. Inconclusive cần nêu rõ evidence còn thiếu và cách thu thập lại. Cả hai không nên tự động đổi thành pass.

### 14.5. Flaky test

Flaky là test có kết quả thay đổi giữa các lần chạy tương đương mà không có thay đổi sản phẩm hoặc điều kiện được giải thích. Flakiness là thuộc tính của test/run behavior, không phải category nguyên nhân độc lập.

Một flaky test có thể do:
- Race condition của sản phẩm.
- Environment noise.
- Non-deterministic test data.
- Load generator timing.
- Collector sampling.
- Assertion thiếu ổn định.

Không quarantine test mà không ghi owner, thời hạn, lý do và phạm vi gate bị ảnh hưởng. Nếu flake bắt nguồn từ race condition SUT, đó vẫn có thể là product failure.

## 15. Ví dụ 1: dependency timeout và load generator saturation

Kịch bản yêu cầu 2.000 request/giây trong 10 phút, có inject latency vào dependency.

Trong run:
- Generator chỉ đạt 900 request/giây.
- CPU generator chạm giới hạn.
- SUT latency thấp hơn baseline peak.
- Fault injector xác nhận delay đã áp dụng đúng target.
- Không có invariant violation.

Không thể kết luận SUT pass ở 2.000 request/giây vì workload chưa đạt target. Primary classification của test validity là tool failure do generator saturation. Tuy nhiên, dữ liệu 900 request/giây có thể được giữ như quan sát phụ, không được trình bày như bằng chứng cho target 2.000.

Nếu SUT cũng có một lỗi duplicate độc lập được xác nhận trong 900 request/giây, giữ product finding đó dù run tổng thể không hợp lệ cho capacity criterion.

## 16. Ví dụ 2: failover test và topology sai

Test yêu cầu primary ở zone A, standby ở zone B. Preflight phát hiện cả hai replica thực tế đều ở zone A vì scheduler placement constraint không được áp dụng.

Nếu vẫn kill node A, test có thể tạo outage toàn bộ service. Kết quả không đo được cross-zone failover như mục tiêu.

Phân loại là environment failure trước khi test bắt đầu. Hành động:
1. Không inject fault.
2. Lưu topology evidence.
3. Sửa placement hoặc environment provisioning.
4. Chạy lại preflight.
5. Chỉ bắt đầu khi replica thực sự ở hai failure domain khác nhau.

Nếu placement constraint là cấu hình deployment do chính sản phẩm quản lý và thuộc acceptance criteria, cần phân loại theo product boundary đã thống nhất; không tự động đẩy sang environment.

## 17. Ví dụ 3: runner mất kết nối sau khi SUT commit

Một test gửi logical payment operation. SUT commit authorization thành công, nhưng runner mất kết nối trước khi nhận response. Runner báo timeout và CI job bị hủy.

Không được kết luận operation đã fail hoặc aborted chỉ từ runner timeout. Cần:
1. Tra cứu provider/database audit bằng logical operation ID và idempotency key.
2. Xác minh authorization đã commit hay chưa.
3. Đối chiếu transaction và side effect.
4. Xác định runner mất kết nối là tool failure.
5. Nếu SUT đã commit nhưng retry tạo authorization thứ hai, ghi product failure riêng.
6. Reconcile test data trước khi rerun.

Đây là ví dụ một tool failure có thể đồng thời phơi bày product defect.

## 18. Evidence bundle và report schema

Một report nên chứa kết luận có thể truy vết, không chỉ category.

~~~yaml
run_id: REL-CLASSIFY-009-R01
test_case: dependency-failover-under-load
sut:
  build: app-build-2026.12.10
  config_revision: 42
  boundary:
    - checkout-service
    - order-database
environment:
  environment_id: reliability-staging-a
  topology_preflight: PASS
  dependency_preflight: PASS
tools:
  runner_version: 4.8.1
  load_generator_version: 2.6.0
  fault_injector_version: 1.9.2
  collector_version: 3.4.0
workload:
  target_rps: 2000
  achieved_rps: 1987
  dropped_iterations: 0
fault:
  fault_id: F-009
  target: inventory-dependency
  requested_profile: latency-1500ms-for-120s
  apply_verified: true
  remove_verified: true
findings:
  - finding_id: FIND-001
    event: retry-amplification-exceeded
    category: PRODUCT
    confidence: CONFIRMED
    acceptance_criterion: retry-budget
    evidence:
      - application-trace
      - retry-counter
      - dependency-access-log
    impact: critical-journey-degraded
    owner: checkout-service
outcome:
  classification: PRODUCT_FAIL
  test_validity: VALID
  ci_disposition: FAIL
  next_action: investigate-retry-budget
  evidence_complete: true
~~~

Đây là schema minh họa. Không ghi secret, token hoặc dữ liệu người dùng thật vào report. Các evidence reference nên trỏ đến artifact có quyền truy cập và retention policy phù hợp.

### 18.1. Trường bắt buộc cho mỗi finding

- Finding ID.
- Run ID và test case.
- Category: product/environment/tool/mixed/unknown.
- Trigger, symptom và impact.
- Acceptance criterion bị ảnh hưởng.
- Timeline và evidence reference.
- Confidence.
- Owner/next action.
- Có ảnh hưởng test validity hay không.
- Có side effect cần reconciliation không.

## 19. Gắn phân loại với SLI/SLO, RTO và RPO

Phân loại nguyên nhân không thay thế đánh giá tác động. Cần báo cáo:
- SLI nào bị ảnh hưởng.
- SLO/threshold nào bị vi phạm.
- Thời lượng degraded.
- Error budget consumed.
- Failover detection và recovery duration.
- RTO thực tế so với mục tiêu.
- RPO thực tế dựa trên acknowledged writes và recovery point.
- Duplicate, missing hoặc stale business state.
- Có test validity gap nào khiến metric không đáng tin.

Một environment failure có thể làm test không hợp lệ nhưng vẫn tạo sự kiện tác động đến SUT. Ví dụ, network partition ngoài plan có thể vượt fault tolerance mà SUT cam kết. Cần giữ cả environment classification và product impact nếu contract áp dụng.

RTO/RPO chỉ được báo cáo khi mốc thời gian và dữ liệu phục hồi có evidence đủ tin cậy. Nếu collector mất thời điểm bắt đầu hoặc commit audit thiếu, ghi rõ khoảng không chắc chắn.

## 20. Confidence và mức độ bằng chứng

Có thể dùng thang confidence:

- **CONFIRMED:** nhiều nguồn độc lập phù hợp, timeline và ownership rõ.
- **PROBABLE:** bằng chứng mạnh nhưng thiếu một nguồn xác nhận.
- **POSSIBLE:** có giả thuyết hợp lý nhưng còn nhiều giải thích khác.
- **UNKNOWN:** evidence thiếu hoặc mâu thuẫn.

Confidence không phải severity. Một product failure có thể confirmed nhưng impact thấp; một sự kiện có impact lớn nhưng root cause unknown.

Không nâng confidence chỉ vì cùng một log được copy sang nhiều dashboard. Nguồn độc lập nghĩa là evidence có cơ chế thu thập khác nhau, không chỉ là nhiều bản trình bày của cùng dữ liệu.

## 21. Những sai lầm thường gặp

- **Gán mọi test fail cho product:** bỏ qua test validity và tool/environment faults.
- **Gán mọi timeout cho environment:** có thể che giấu SUT giữ tài nguyên hoặc xử lý chậm.
- **Dùng exit code làm root cause:** exit code chỉ là một tín hiệu.
- **Coi injected fault là environment failure:** fault đúng kế hoạch chính là điều kiện để đánh giá product response.
- **Không xác minh injector:** command thành công không chứng minh fault có hiệu lực.
- **Không đo achieved load:** test có thể chưa tạo được workload đã yêu cầu.
- **Retry cho đến khi CI xanh:** làm mất failure evidence và che flaky/product defect.
- **Quarantine không thời hạn:** biến lỗi chưa giải quyết thành trạng thái bình thường.
- **Không định nghĩa SUT boundary:** các team chuyển trách nhiệm cho nhau.
- **Gộp mixed thành một category:** làm mất các finding độc lập.
- **Đánh dấu inconclusive thành pass:** không có bằng chứng không đồng nghĩa đạt.
- **Bỏ qua side effect khi runner crash:** có thể để lại giao dịch test hoặc dữ liệu dở dang.
- **Không giữ timeline:** không phân biệt trigger và hệ quả.
- **Dựa vào một metric:** một counter đơn lẻ có thể bị sai hoặc mất mẫu.

## 22. Checklist trước khi đóng một reliability test failure

- [ ] SUT boundary, dependency ownership và tool scope được ghi rõ.
- [ ] Precondition và topology được xác minh trước test.
- [ ] Build, config, feature flag và test data revision được ghi nhận.
- [ ] Achieved workload nằm trong tolerance của target.
- [ ] Fault target, intensity, start/end và cleanup được xác minh độc lập.
- [ ] SUT, environment và tool evidence có Run ID và timeline liên kết.
- [ ] Acceptance criterion và invariant bị ảnh hưởng được xác định.
- [ ] Trigger được phân biệt với symptom và downstream consequence.
- [ ] Product finding độc lập được giữ lại ngay cả khi tool/environment cũng lỗi.
- [ ] Category và confidence có evidence hỗ trợ.
- [ ] Test validity và CI disposition được ghi riêng.
- [ ] Retry/quarantine có giới hạn, owner và expiry.
- [ ] Side effect, transaction và test data được reconcile trước rerun.
- [ ] SLI/SLO, RTO/RPO và impact được báo cáo khi evidence đủ.
- [ ] Mixed/inconclusive không bị tự động chuyển thành pass.
- [ ] Artifact và evidence được lưu theo retention/access policy.

## 23. Ghi nhớ

Phân loại lỗi reliability cần bắt đầu từ ranh giới SUT và tính hợp lệ của test. Product failure là SUT vi phạm contract trong điều kiện hợp lệ; environment failure là điều kiện nền ngoài scope không đáp ứng precondition; tool failure là harness, runner, injector hoặc collector không thực hiện/đo đúng. Mixed và inconclusive cần được giữ khi evidence cho thấy nhiều nguyên nhân hoặc chưa đủ cơ sở kết luận.

Hãy gắn từng finding với timeline, acceptance criterion, operation ID và evidence độc lập. Xác minh workload đạt target, fault thực sự được áp dụng, dữ liệu và side effect được đối soát. CI chỉ nên pass khi test hợp lệ và criteria đạt; retry hoặc infrastructure status không được xóa product finding đã xác nhận. Kết luận cuối cần cho biết tác động lên SLI/SLO, RTO/RPO và hành động tiếp theo có owner rõ ràng.
