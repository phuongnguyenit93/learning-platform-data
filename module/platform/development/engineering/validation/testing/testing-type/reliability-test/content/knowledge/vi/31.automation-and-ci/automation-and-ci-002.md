# Chạy theo thay đổi, lịch hoặc yêu cầu có phạm vi rõ

## Mục tiêu bài học

Kiểm thử độ tin cậy cần được kích hoạt đúng lúc và đúng phạm vi. Một thay đổi ở retry policy có thể cần chạy ngay các kiểm tra component và integration liên quan; một diễn tập failover cần được chạy theo lịch đã điều phối; một nhóm vận hành có thể cần yêu cầu kiểm tra một dependency hoặc một hành trình nghiệp vụ cụ thể sau khi xử lý sự cố.

Ba cách kích hoạt thường gặp là theo thay đổi, theo lịch và theo yêu cầu có phạm vi rõ. Mỗi cách có mục đích, độ khẩn cấp, cách chọn test suite và yêu cầu kiểm soát riêng. Nếu chạy mọi thứ sau mọi thay đổi, pipeline sẽ chậm và tốn tài nguyên. Nếu chỉ chạy theo lịch, lỗi mới có thể chờ quá lâu mới được phát hiện. Nếu cho phép yêu cầu tùy ý mà không xác định scope, hệ thống có thể chạy sai môi trường hoặc tạo tác động ngoài dự kiến.

Sau bài học, bạn có thể:

- Phân biệt trigger theo thay đổi, trigger theo lịch và trigger theo yêu cầu.
- Ánh xạ thay đổi code, config, dependency và hạ tầng đến tập kiểm thử phù hợp.
- Thiết kế lịch chạy định kỳ theo rủi ro, cửa sổ vận hành và tài nguyên.
- Xác định một yêu cầu chạy test bằng scope, mục tiêu, owner, môi trường và giới hạn rõ ràng.
- Điều phối run với deduplication, concurrency limit, timeout, cancellation và retry có kiểm soát.
- Thiết lập guardrail, approval và quyền tác động tương ứng với phạm vi.
- Theo dõi kết quả, lưu bằng chứng và liên kết run với change/release/incident.

## 1. Ba cách kích hoạt reliability testing

### 1.1. Chạy theo thay đổi (change-driven)

Change-driven testing được kích hoạt khi một thay đổi có thể ảnh hưởng đến thuộc tính reliability. Nguồn trigger có thể là pull request, commit, merge, thay đổi cấu hình, nâng dependency, thay đổi schema, cập nhật infrastructure-as-code hoặc một release candidate.

Ví dụ:

- Thay retry policy của Order Service: chạy component tests cho timeout, retry và idempotency; sau đó chạy integration test với dependency liên quan.
- Thay database driver: chạy component checks, integration tests với database tương ứng và system scenario cho giao dịch quan trọng.
- Thay routing hoặc network policy: chạy kiểm tra cấu hình và system test; có thể cần diễn tập rộng nếu thay đổi ảnh hưởng failure domain.

Mục tiêu là phát hiện regression gần thời điểm thay đổi, khi ngữ cảnh code/config còn rõ và chi phí điều tra thấp.

### 1.2. Chạy theo lịch (scheduled)

Scheduled testing chạy theo thời gian định trước, không phụ thuộc một commit cụ thể. Nó phù hợp với các kiểm tra cần thời lượng dài, tải ổn định, dữ liệu tích lũy hoặc phối hợp nhiều nhóm.

Ví dụ:

- Soak test hằng tuần để phát hiện memory leak hoặc backlog tăng dần.
- Kiểm tra restore định kỳ để chứng minh backup còn sử dụng được.
- Diễn tập failover theo tháng hoặc sau thay đổi topology.
- Chạy workload baseline vào giờ thấp điểm để so sánh capacity theo thời gian.

Lịch chạy phải tính đến cửa sổ bảo trì, traffic, quota, chi phí và khả năng khôi phục. Một lịch tự động không có nghĩa mọi lần chạy đều được phép bắt đầu bất kể môi trường đang có incident.

### 1.3. Chạy theo yêu cầu có phạm vi rõ (scoped on-demand)

On-demand testing được khởi chạy bởi người hoặc hệ thống có thẩm quyền khi cần trả lời một câu hỏi cụ thể. Yêu cầu có thể xuất hiện sau incident, trước một release đặc biệt, khi điều tra dependency hoặc khi cần xác minh remediation.

Ví dụ:

- Sau khi sửa circuit breaker, owner yêu cầu chạy lại scenario dependency timeout trên staging.
- Trước khi chuyển region, reliability lead yêu cầu kiểm tra failover của một hành trình thanh toán trong môi trường cô lập.
- Sau khi thay cấu hình broker, nhóm vận hành yêu cầu một integration run với topic và consumer group test cụ thể.

Một yêu cầu hợp lệ phải chỉ rõ mục tiêu, môi trường, thành phần, test suite, dữ liệu, thời lượng, owner, giới hạn tác động và bằng chứng cần thu thập. “Chạy toàn bộ reliability test” là yêu cầu chưa đủ phạm vi nếu không có lý do và kế hoạch tài nguyên.

## 2. So sánh ba trigger

| Tiêu chí | Theo thay đổi | Theo lịch | Theo yêu cầu có scope |
|---|---|---|---|
| Sự kiện kích hoạt | Code/config/dependency/infrastructure change | Thời điểm hoặc chu kỳ | Người/nhóm gửi yêu cầu đã xác định |
| Mục tiêu chính | Phát hiện regression do thay đổi | Phát hiện suy giảm theo thời gian và kiểm chứng định kỳ | Trả lời một câu hỏi vận hành cụ thể |
| Thời điểm chạy | Gần PR, merge hoặc release | Theo cửa sổ định trước | Khi cần, sau kiểm tra quyền và readiness |
| Scope | Suy ra từ change impact và policy | Định nghĩa sẵn trong lịch | Khai báo trong request và được xác thực |
| Tập test | Tập liên quan đến vùng thay đổi | Suite định kỳ theo rủi ro | Suite được chọn cho mục tiêu yêu cầu |
| Kiểm soát chính | Dependency mapping và CI gates | Lịch, concurrency và maintenance window | Authorization, scope validation và approval |
| Ví dụ | Retry change → timeout/retry tests | Soak test mỗi tuần | Kiểm tra failover sau incident |

Ba trigger có thể phối hợp. Một thay đổi hạ tầng có thể kích hoạt integration test ngay, đồng thời tạo yêu cầu diễn tập failover theo lịch sớm hơn bình thường. Tuy nhiên, mỗi run vẫn cần một mục tiêu và một phạm vi có thể truy vết.

## 3. Chạy theo thay đổi: từ diff đến test suite

Điểm quan trọng của change-driven testing là ánh xạ thay đổi đến rủi ro và test phù hợp. Chạy quá ít có thể bỏ sót tác động; chạy quá nhiều làm CI chậm và gây nhiễu.

### 3.1. Phân loại thay đổi

Một pipeline có thể phân loại thay đổi theo các nhóm:

- **Application code:** logic, exception handling, concurrency, cache hoặc state management.
- **Reliability configuration:** timeout, retry, circuit breaker, rate limit, pool size và health check.
- **API/message contract:** schema, serialization, event type, producer/consumer behavior.
- **Data layer:** schema migration, index, transaction isolation, backup hoặc replication.
- **Infrastructure:** network, routing, DNS, load balancer, node pool, storage và region.
- **Observability:** metric, alert, trace propagation và log format.
- **Deployment/runtime:** container image, runtime version, resource request/limit và rollout policy.

Mỗi loại thay đổi có thể ánh xạ đến một hoặc nhiều tầng test. Thay đổi ở thư viện dùng chung có thể ảnh hưởng nhiều service dù diff chỉ nằm trong một package.

### 3.2. Dựa vào dependency graph

Không chỉ dùng tên folder hoặc file path để chọn test. Một thay đổi trong HTTP client dùng chung có thể ảnh hưởng nhiều service; một thay đổi ở module chỉ dùng bởi báo cáo có thể không cần chạy toàn bộ checkout suite.

Dependency graph nên thể hiện:

- Module/package phụ thuộc trực tiếp và gián tiếp.
- Service sử dụng thư viện hoặc contract đã thay đổi.
- Database, broker và API liên quan.
- Test suite bao phủ từng component và hành trình nghiệp vụ.
- Criticality hoặc mức blast radius của các consumer.

Khi graph không đầy đủ, dùng một tập regression rộng hơn theo policy và ghi rõ giới hạn của phép chọn test. Không tự suy luận rằng một thay đổi chỉ ảnh hưởng một service vì tên file nằm trong thư mục service đó.

### 3.3. Quy tắc chọn test suite

Một ma trận đơn giản có thể giúp bắt đầu:

| Thay đổi | Kiểm tra tối thiểu | Có thể cần mở rộng |
|---|---|---|
| Retry/timeout/circuit breaker | Component tests | Integration và system scenario nếu critical path thay đổi |
| Shared client/library | Component + contract tests | Integration của các consumer quan trọng |
| Database schema | Migration/component checks | Integration, data validation và system flow |
| Broker/message schema | Serialization/contract tests | Integration consumer/producer và backlog recovery |
| Network/routing/IaC | Config validation | System scenario hoặc full-system exercise |
| Backup/restore/replication | Tool/config checks | Restore test, data reconciliation và RTO/RPO exercise |
| Metric/alert changes | Query/rule validation | Scenario test xác minh signal trong điều kiện fault |

Đây là baseline. Chủ sở hữu dịch vụ cần bổ sung các trường hợp riêng của kiến trúc và lịch sử sự cố.

### 3.4. PR feedback và post-merge checks

Không nhất thiết mọi test phải chặn PR. Có thể chia thành:

- **Required checks:** nhanh, ổn định và trực tiếp bảo vệ correctness/reliability; phải đạt trước merge.
- **Post-merge checks:** cần môi trường tích hợp hoặc thời gian dài hơn; chạy sau merge nhưng trước release gate.
- **Release qualification:** kiểm tra system scenario, migration, rollout và recovery trước khi phát hành.
- **Scheduled exercises:** kiểm tra dài hạn hoặc phạm vi rộng theo lịch.

Nếu một test quan trọng chỉ chạy sau merge, pipeline phải chỉ rõ release có bị giữ lại cho đến khi kết quả đạt hay không. Không để trạng thái “đang chạy” bị hiểu nhầm là “đã đạt”.

## 4. Chạy theo lịch: cadence, cửa sổ và tài nguyên

Scheduled testing kiểm tra những đặc tính mà một lần chạy ngắn theo commit khó phát hiện: suy giảm tích lũy, drift cấu hình, backup không thể restore, capacity thay đổi và quy trình failover theo thời gian.

### 4.1. Chọn cadence theo mục tiêu

| Mục tiêu | Cadence tham khảo | Lý do |
|---|---|---|
| Component regression | Mỗi PR/commit | Phản hồi nhanh với thay đổi |
| Integration contract | Mỗi build chính hoặc hằng ngày | Phát hiện drift giữa service/dependency |
| System reliability scenario | Mỗi release candidate hoặc hằng tuần | Kiểm tra hành trình nghiệp vụ và SLI/SLO |
| Soak/load trend | Hằng tuần hoặc theo chu kỳ tải | Phát hiện leak, queue growth và saturation |
| Backup restore/PITR | Theo chính sách dữ liệu, thường xuyên đủ để chứng minh restore | Kiểm tra backup và log chain thực tế |
| Full-system failover | Theo rủi ro, lịch vận hành hoặc thay đổi topology | Kiểm chứng failure domain và quy trình phối hợp |

Các mốc này chỉ là gợi ý. Cadence cuối cùng cần dựa trên criticality, RTO/RPO, lịch sử sự cố, chi phí và yêu cầu nội bộ.

### 4.2. Chọn cửa sổ chạy

Trước khi lập lịch, kiểm tra:

- Traffic production hoặc shared staging trong khung giờ đó.
- Batch, backup, data refresh và job định kỳ có thể cạnh tranh tài nguyên.
- Maintenance window và thay đổi hạ tầng đã lên lịch.
- Nhân sự cần thiết để quan sát và xử lý nếu test vượt ngưỡng.
- Giới hạn quota, chi phí cloud và dung lượng lưu artifact.
- Khả năng cleanup và khôi phục trước khi workload kế tiếp bắt đầu.

Full-system exercise không nên khởi chạy tự động chỉ vì đồng hồ đến giờ nếu đang có incident hoặc môi trường chưa đạt readiness gate.

### 4.3. Lịch cần có điều kiện bỏ qua hoặc hoãn

Một scheduled run nên có trạng thái như `SKIPPED`, `DEFERRED` hoặc `BLOCKED` khi:

- Có incident đang diễn ra ảnh hưởng đến môi trường hoặc dependency.
- Một run khác đang sở hữu cùng target hoặc failure domain.
- Baseline không ổn định.
- Capacity hoặc quota không đủ.
- Không có owner/on-call phù hợp cho diễn tập cần giám sát.
- Backup, dataset hoặc môi trường test chưa sẵn sàng.

Hoãn có kiểm soát tốt hơn bắt đầu một fault injection trong điều kiện không thể quan sát hoặc khôi phục.

### 4.4. Tránh lịch chạy đồng loạt

Nhiều suite cùng chạy đầu giờ có thể tạo đỉnh tải lên shared staging, broker, database hoặc runner fleet. Dùng jitter, phân tán lịch, concurrency limit và resource reservation để giảm cạnh tranh.

Đặc biệt, không để một đợt soak test, restore test và system load test cùng tác động một dependency dùng chung nếu kết quả cần được phân tích độc lập.

## 5. Yêu cầu chạy theo phạm vi rõ

On-demand run cần một hợp đồng yêu cầu rõ ràng để người gửi, người thực thi và người đọc kết quả hiểu cùng một mục tiêu.

### 5.1. Trường thông tin tối thiểu

| Trường | Nội dung cần cung cấp |
|---|---|
| `request_id` | ID duy nhất cho yêu cầu |
| `requested_by` | Người hoặc nhóm chịu trách nhiệm yêu cầu |
| `owner` | Người/nhóm nhận kết quả và xử lý follow-up |
| `purpose` | Câu hỏi reliability cần trả lời |
| `environment` | Môi trường và account/cluster cụ thể |
| `target_scope` | Service, component, tenant, region hoặc resource được phép tác động |
| `test_suite` | Scenario/test ID cụ thể cần chạy |
| `workload` | Tải, dữ liệu và thời lượng dự kiến |
| `fault_profile` | Fault type, intensity, duration và target nếu có |
| `time_window` | Thời gian chạy và timezone |
| `guardrails` | Ngưỡng dừng, quota và blast-radius limit |
| `approval` | Phê duyệt cần thiết theo chính sách |
| `evidence` | Metric, log, trace, data checks và báo cáo cần lưu |

Yêu cầu không cần tất cả trường nếu test không dùng đến fault hoặc workload, nhưng các trường áp dụng phải được xác định. Không tự điền giá trị nhạy cảm hoặc đoán scope khi request thiếu thông tin.

### 5.2. Mục tiêu phải kiểm chứng được

Yêu cầu “kiểm tra hệ thống ổn định” quá chung. Một mục tiêu tốt mô tả điều kiện và kết quả mong đợi.

Ví dụ:

“Trong staging, làm chậm Inventory test endpoint tối đa 800 ms trong 5 phút; xác minh Order API giữ goodput của luồng tra cứu trong ngưỡng baseline, retry không vượt policy, không tạo đơn trùng và backlog trở lại mức bình thường sau khi gỡ fault.”

Mục tiêu này cho biết môi trường, dependency, loại fault, cường độ, thời lượng và tiêu chí đánh giá. Nếu muốn chạy ở phạm vi lớn hơn, phải khai báo riêng target và phê duyệt tương ứng.

### 5.3. Kiểm tra quyền và phê duyệt

Hệ thống điều phối cần xác minh người yêu cầu có quyền chạy test suite và tác động đến target. Quyền chạy component test không tự động bao gồm quyền dừng service, thay routing hoặc phục hồi database.

Với fault injection, failover, restore hoặc phạm vi nhiều dịch vụ, cần approval theo chính sách và xác định người chịu trách nhiệm quyết định dừng. Yêu cầu có thể được từ chối nếu target nằm ngoài allowlist hoặc thiếu owner.

### 5.4. Không biến yêu cầu thành quyền tác động không giới hạn

Một request có scope phải có giới hạn về tài nguyên, tenant, cường độ, thời lượng và số target. Nếu selector trả về nhiều resource hơn dự kiến, run phải dừng trước khi apply. Nếu không xác minh được môi trường hoặc resource identity, không tiếp tục.

## 6. Điều phối run: deduplication, concurrency và cancellation

Khi nhiều trigger đến gần nhau, cùng một test suite có thể được yêu cầu nhiều lần. Một bộ điều phối cần xử lý việc trùng lặp và cạnh tranh tài nguyên.

### 6.1. Deduplicate trigger

Ví dụ, một commit tạo ra nhiều webhook do retry; một scheduler gửi lại sự kiện vì chưa nhận ACK; một người bấm chạy lại khi run trước đang khởi tạo. Nếu không deduplicate, nhiều run có thể cùng tác động một target.

Có thể tạo idempotency key từ các thuộc tính phù hợp:

```text
dedup_key = hash(
  trigger_type,
  source_revision_or_schedule_slot,
  test_suite_id,
  environment,
  target_scope
)
```

Đây là ví dụ khái niệm. Key thực tế cần phân biệt các run có chủ đích khác nhau, đồng thời nhận diện được webhook/schedule event gửi lặp.

Nếu trigger trùng với run đang hoạt động, có thể gắn trigger mới vào run hiện tại hoặc đánh dấu `DUPLICATE_SUPPRESSED`, tùy chính sách. Không tạo run thứ hai chỉ vì request đầu chưa phản hồi.

### 6.2. Concurrency limit và resource lock

Giới hạn số run đồng thời theo:

- Test suite hoặc service.
- Environment, cluster, region hoặc namespace.
- Database, broker, tenant hoặc resource dùng chung.
- Runner capacity và quota.
- Fault domain có thể bị ảnh hưởng.

Với test có fault injection, dùng lock hoặc lease theo target/failure domain để ngăn hai run cùng gây lỗi lên một tài nguyên. Lease cần có TTL và cơ chế giải phóng khi runner chết.

### 6.3. Timeout và cancellation

Mỗi run cần timeout tổng và timeout theo giai đoạn. Khi người dùng hủy hoặc guardrail kích hoạt:

1. Ngừng tạo fault mới hoặc mở rộng target.
2. Gửi cancellation đến runner và các bước hỗ trợ hủy.
3. Gỡ fault đang hoạt động theo runbook.
4. Đợi operation đang chạy đến điểm an toàn hoặc xác định trạng thái cuối.
5. Cleanup resource tạm và giải phóng lock.
6. Đối soát dữ liệu, queue và trạng thái môi trường.
7. Lưu kết quả cuối là `CANCELLED`, `ABORTED` hoặc trạng thái phù hợp, kèm lý do.

Đóng giao diện hoặc mất kết nối của người yêu cầu không chứng minh run đã dừng. Bộ điều phối phải theo dõi trạng thái phía runner và fault controller.

### 6.4. Retry của bộ điều phối

Retry một thao tác điều phối khác với retry một test case. Khi runner mất kết nối, bộ điều phối cần kiểm tra run ID và trạng thái hiện tại trước khi tạo attempt mới. Các thao tác apply/cleanup cần idempotent hoặc có cơ chế phát hiện trạng thái đã áp dụng.

Không retry mù một lệnh gây fault có side effect. Nếu kết quả apply chưa rõ, tra cứu target state và event log trước khi gửi lại.

## 7. Guardrail và readiness gate

Trigger chỉ xác định khi nào cần chạy; readiness gate quyết định môi trường có đủ điều kiện để chạy hay không.

### 7.1. Guardrail chung

- Environment, account, cluster và target khớp request.
- Test suite và artifact/version đã được xác định.
- Owner, approval và quyền tác động hợp lệ.
- Target nằm trong allowlist; denylist không bị vi phạm.
- Số target, traffic share, fault intensity và duration nằm trong giới hạn.
- Baseline và telemetry hoạt động.
- Có stop condition, kill switch và recovery plan.
- Không có run khác đang giữ cùng resource lock.

### 7.2. Guardrail theo tầng

Component checks có thể chỉ cần timeout, resource limit và dữ liệu cô lập. Integration/system tests cần thêm dependency health, namespace và quota. Full-system exercise cần exercise lead, approval, communication plan, blast-radius boundary, stop condition và recovery owner.

Không áp dụng cùng một bộ guardrail tối thiểu cho mọi phạm vi. Kiểm soát phải tăng theo mức tác động có thể xảy ra.

### 7.3. Dừng khi điều kiện không còn đúng

Readiness chỉ đúng tại thời điểm kiểm tra. Trong lúc chờ lịch hoặc queue, environment có thể thay đổi. Ngay trước khi chạy, kiểm tra lại target, incident state, capacity, lock và approval expiry.

Trong lúc chạy, dừng khi SLI vượt ngưỡng, blast radius mở rộng, telemetry mất, target thay đổi hoặc recovery path không còn khả dụng. Ghi lại lý do và trạng thái cleanup.

## 8. Trạng thái run và vòng đời điều phối

Một mô hình trạng thái rõ giúp tránh nhầm lẫn giữa yêu cầu đã nhận và test đã hoàn tất.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATING
    VALIDATING --> REJECTED
    VALIDATING --> QUEUED
    QUEUED --> DEFERRED
    QUEUED --> RUNNING
    DEFERRED --> QUEUED
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> ABORTED
    RUNNING --> ABORTED
    SUCCEEDED --> [*]
    FAILED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
    ABORTED --> [*]
```

Ý nghĩa tham khảo:

- `REQUESTED`: đã nhận trigger/request.
- `VALIDATING`: đang kiểm tra quyền, scope, target và readiness.
- `QUEUED`: hợp lệ và đang chờ tài nguyên/cửa sổ.
- `DEFERRED`: được hoãn có lý do, chờ điều kiện hoặc lịch mới.
- `RUNNING`: test đang thực thi.
- `SUCCEEDED`: hoàn tất và mọi assertion bắt buộc đạt.
- `FAILED`: test hoàn tất nhưng có assertion không đạt hoặc lỗi thực thi.
- `REJECTED`: request không hợp lệ hoặc không có quyền.
- `CANCEL_REQUESTED`: đã nhận yêu cầu hủy nhưng chưa xác nhận dừng.
- `CANCELLED`: đã dừng theo yêu cầu và cleanup đạt.
- `ABORTED`: bị dừng do guardrail, incident hoặc lỗi điều phối; cần đọc lý do.

Không đánh dấu `SUCCEEDED` chỉ vì runner thoát với exit code 0 nếu chưa xác minh artifact và assertion. Không đánh dấu `CANCELLED` khi fault vẫn còn hiệu lực hoặc operation nền chưa được xử lý.

## 9. Kết quả, thông báo và bằng chứng

Kết quả phải trả lời được ai yêu cầu, vì sao chạy, test nào đã chạy, scope nào bị tác động, điều kiện nào được kiểm tra và điều gì còn chưa được chứng minh.

### 9.1. Metadata cần lưu

- Trigger type và trigger event ID.
- Request ID, run ID và deduplication key.
- Requested by, owner, approver và exercise lead nếu có.
- Commit/revision, artifact digest, config version và dependency versions.
- Environment, cluster, tenant, resource scope và test suite.
- Start/end time, queue wait, execution duration và cancellation/cleanup time.
- Guardrail, fault profile, target list và kết quả dry-run.
- Trạng thái cuối, assertion result, lý do fail/skip/defer.
- Link hoặc tham chiếu metric, log, trace, artifact và data reconciliation.

### 9.2. Metric vận hành của hệ thống test

Ngoài metric reliability của ứng dụng được thử, theo dõi chính hệ thống điều phối:

- Số run theo trigger type và trạng thái.
- Queue depth và queue wait time.
- Run duration theo suite/tier.
- Tỷ lệ pass/fail/skip/defer/reject.
- Số trigger trùng bị suppress.
- Runner utilization và concurrency saturation.
- Tỷ lệ cleanup thành công và run còn resource sau khi kết thúc.
- Thời gian từ change event đến kết quả test.
- Tỷ lệ scheduled run hoàn tất trong cửa sổ dự kiến.

Các chỉ số này giúp phát hiện pipeline quá tải, lịch chạy không thực tế hoặc run thường xuyên bị hoãn.

### 9.3. Thông báo kết quả

Thông báo nên chứa run ID, trạng thái, mục tiêu, scope, kết quả chính và liên kết evidence. Khi fail, nêu rõ assertion hoặc giai đoạn thất bại, owner và hành động tiếp theo. Khi skip/defer, nêu lý do và điều kiện để chạy lại.

Không gửi thông báo chỉ ghi “test failed” nếu người nhận không thể xác định test nào, revision nào hoặc môi trường nào bị ảnh hưởng.

## 10. Ví dụ: ba trigger cho cùng một reliability scenario

Giả sử có scenario `ORDER-DEPENDENCY-RESILIENCE` kiểm tra Order Service khi Inventory dependency chậm.

### 10.1. Theo thay đổi

Một PR sửa timeout trong Order Service. Dependency mapping xác định scenario này có liên quan, vì vậy CI chạy component checks và integration test. System scenario chỉ chạy nếu thay đổi chạm critical path hoặc policy yêu cầu.

Run được gắn với commit SHA, pull request và test suite version. Nếu test fail, merge gate giữ trạng thái không đạt.

### 10.2. Theo lịch

Mỗi tuần, scenario chạy trên staging với workload đại diện để phát hiện drift về dependency latency, connection pool hoặc cấu hình. Scheduler chọn cửa sổ thấp tải, kiểm tra không có run đang giữ target và hoãn nếu staging có incident.

Kết quả được so sánh với baseline các tuần trước, có lưu goodput, p95/p99 latency, retry amplification và backlog recovery.

### 10.3. Theo yêu cầu

Sau incident do Inventory chậm, service owner yêu cầu chạy lại scenario với một profile cụ thể trên namespace test. Request nêu mục tiêu, owner, target, fault duration, stop threshold và evidence cần lưu. Bộ điều phối kiểm tra quyền, scope, resource lock và readiness trước khi xếp hàng.

Ba run dùng chung scenario definition nhưng có trigger, revision, workload, thời gian và mục tiêu khác nhau. Không gộp kết quả thành một pass duy nhất; cần phân biệt điều kiện từng run.

## 11. Ví dụ cấu hình trigger policy

```yaml
reliability_automation:
  suite: ORDER-DEPENDENCY-RESILIENCE
  change_triggers:
    - paths:
        - services/order/**
        - libraries/http-client/**
        - contracts/inventory/**
      run:
        - component-timeout-retry
        - inventory-contract
      required_before_merge: true
    - paths:
        - infrastructure/network/**
        - deployment/routing/**
      run:
        - routing-integration
        - checkout-system-scenario
      required_before_release: true
  schedule:
    cadence: weekly
    window: "02:00-04:00 UTC"
    timezone: UTC
    defer_if:
      - active_incident
      - target_locked
      - baseline_unhealthy
  on_demand:
    allowed_requesters:
      - order-platform-team
      - reliability-operations
    required_fields:
      - purpose
      - environment
      - target_scope
      - test_suite
      - owner
    require_approval_for:
      - full_system
      - failover
      - restore
  orchestration:
    max_concurrent_per_environment: 2
    deduplicate: true
    run_timeout: 45m
    require_cleanup: true
```

Đây là cấu trúc minh họa. Cú pháp thực tế tùy CI/orchestrator. Path filter cần được kiểm tra với dependency graph; lịch cần dùng timezone rõ; quyền và approval cần lấy từ hệ thống định danh có thẩm quyền. Không dùng YAML mẫu này làm policy production mà chưa hiệu chỉnh và xác minh.

## 12. Những sai lầm thường gặp

- **Chạy toàn bộ suite sau mọi thay đổi:** làm CI chậm và tiêu tốn tài nguyên không cần thiết.
- **Chỉ chạy theo lịch:** regression do thay đổi có thể tồn tại đến kỳ chạy kế tiếp.
- **Lịch không xét incident hoặc maintenance:** fault test có thể chồng lên sự cố thật.
- **On-demand request thiếu scope:** không rõ target, owner hoặc điều kiện dừng.
- **Path filter thay dependency graph:** bỏ sót consumer của thư viện dùng chung.
- **Không deduplicate webhook:** một change tạo nhiều run giống nhau.
- **Không giới hạn concurrency:** nhiều run cùng gây tải hoặc fault lên shared dependency.
- **Retry lệnh apply khi kết quả chưa rõ:** có thể áp dụng fault nhiều lần.
- **Hủy UI nhưng runner tiếp tục:** resource hoặc fault còn tồn tại sau khi người dùng tưởng run đã dừng.
- **Không kiểm tra lại readiness trước execution:** môi trường đã thay đổi sau khi run được xếp hàng.
- **Không lưu trigger/revision/scope:** kết quả không thể liên hệ với thay đổi hoặc yêu cầu.
- **Đồng nhất skipped với passed:** test chưa chạy không cung cấp bằng chứng đạt.
- **Cleanup không thành công nhưng vẫn đóng run:** để lại tài nguyên và làm sai trạng thái môi trường.

## 13. Checklist hoàn thành

- [ ] Đã định nghĩa rõ ba trigger: theo thay đổi, theo lịch và theo yêu cầu.
- [ ] Change mapping xét code, config, dependency, contract, data và infrastructure.
- [ ] Test selection dùng dependency graph và risk policy, không chỉ tên file.
- [ ] Required checks, post-merge checks và release qualification có gate rõ.
- [ ] Scheduled cadence có mục tiêu, timezone, cửa sổ và điều kiện defer.
- [ ] Lịch xét incident, maintenance, capacity, quota và target lock.
- [ ] On-demand request có purpose, owner, environment, target, suite và guardrail.
- [ ] Authorization và approval phù hợp với mức blast radius.
- [ ] Deduplication ngăn webhook/schedule/request lặp tạo run trùng.
- [ ] Concurrency limit và resource lock bảo vệ dependency dùng chung.
- [ ] Run có timeout, cancellation và cleanup được xác minh.
- [ ] Readiness được kiểm tra lại ngay trước execution và trong lúc chạy.
- [ ] Trạng thái run phân biệt success, fail, reject, defer, cancel và abort.
- [ ] Evidence liên kết trigger, revision, run ID, scope, metric, log và trace.
- [ ] Hệ thống test được theo dõi queue, duration, pass/fail, cleanup và runner capacity.
- [ ] Kết quả chưa chạy hoặc bị hoãn không bị báo cáo như kết quả đạt.

Chạy theo thay đổi giúp phát hiện regression gần thời điểm code/config thay đổi; chạy theo lịch giúp kiểm tra xu hướng và năng lực phục hồi định kỳ; chạy theo yêu cầu có scope giúp trả lời một câu hỏi vận hành cụ thể. Khi cả ba dùng chung định nghĩa scenario nhưng có trigger, quyền, phạm vi, điều phối và bằng chứng riêng, reliability testing có thể diễn ra thường xuyên mà vẫn kiểm soát được chi phí, blast radius và khả năng truy vết.
