# Đưa kịch bản đã xác minh vào bộ hồi quy độ tin cậy

Một sự cố đã được tái hiện và khắc phục chỉ tạo ra giá trị lâu dài khi nhóm có thể kiểm tra lại nó một cách ổn định. Nếu kịch bản chỉ nằm trong ghi chú điều tra hoặc được chạy thủ công khi có thời gian, thay đổi sau này có thể vô tình đưa lỗi quay trở lại. Bộ hồi quy độ tin cậy (reliability regression suite) biến những failure mode đã hiểu thành các kiểm tra tự động, có dữ liệu đầu vào, điều kiện kích hoạt, oracle, ngưỡng đánh giá và bằng chứng rõ ràng.

Đưa một kịch bản vào bộ hồi quy không đơn giản là chép lại lệnh fault injection. Nhóm cần xác định chính xác invariant đã từng bị vi phạm, điều kiện khiến lỗi xuất hiện, phạm vi môi trường có thể tái hiện, hành vi mong đợi sau bản sửa và bằng chứng chứng minh hệ thống vẫn phục hồi đúng. Một bài kiểm thử chỉ được xem là hồi quy hữu ích khi nó phát hiện được lỗi đã biết, có thể phân biệt regression với lỗi môi trường và không tạo tác động ngoài phạm vi.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Trong chương Tự động hóa và CI, nội dung hướng dẫn cách chuyển kịch bản đã xác minh thành test có thể chạy lại trong pipeline; phân tầng mức kiểm tra; quản lý fixture, seed, cấu hình và dữ liệu; xác định tiêu chí pass/fail; lưu bằng chứng; theo dõi flaky test; và duy trì bộ hồi quy khi kiến trúc hoặc mục tiêu reliability thay đổi.

## 1. Kịch bản đã xác minh khác với test hồi quy như thế nào?

Trong quá trình điều tra, nhóm thường tạo một kịch bản thủ công hoặc một script tạm để chứng minh nguyên nhân. Kịch bản đó có thể dựa vào thao tác của người vận hành, thời điểm quan sát, dữ liệu production đã ẩn danh hoặc một trạng thái môi trường đặc biệt. Nó hữu ích cho điều tra nhưng chưa chắc phù hợp để chạy lặp trong CI.

Một test hồi quy cần biến tri thức điều tra thành hợp đồng kiểm tra có thể thực thi:

- **Trigger:** điều kiện nào kích hoạt failure mode?
- **Precondition:** hệ thống, dữ liệu và dependency phải ở trạng thái nào trước khi chạy?
- **Schedule:** các thao tác hoặc fault diễn ra theo thứ tự nào?
- **Oracle:** điều kiện nào chứng minh kết quả đúng hoặc sai?
- **Recovery check:** hệ thống phải trở lại trạng thái nào sau fault?
- **Evidence:** log, metric, trace, marker và kết quả nào được lưu?
- **Cleanup:** làm sao đưa môi trường về trạng thái an toàn kể cả khi test fail hoặc bị hủy?

Ví dụ, trong điều tra cache stampede, nhóm phát hiện nhiều request cùng tái tạo một hot key khiến database quá tải. Test hồi quy phải tạo một cache miss đồng thời có kiểm soát, đo số lần rebuild và tải nguồn, rồi xác minh request được phục vụ theo freshness policy. Chỉ kiểm tra “endpoint trả HTTP 200” sẽ không phát hiện được stampede nếu hệ thống vẫn trả kết quả nhưng đã phát hàng trăm truy vấn trùng lặp.

| Kịch bản điều tra | Test hồi quy cần bổ sung |
|---|---|
| Node cũ tiếp tục ghi sau khi lease hết hạn | Cho node cũ resume sau khi cấp lease mới; xác minh fencing từ chối write token cũ |
| Replica lag làm mất transaction đã ACK | Tạo marker/transaction, failover và đối chiếu marker sau phục hồi |
| Cache miss đồng thời tạo tải đột biến | Điều phối nhiều request cùng key; đếm logical rebuild, waiter và source query |
| Clock jump làm token hết hạn sai | Điều khiển clock provider; kiểm tra biên expiration và clock skew tolerance |
| Worker crash trước ACK gây xử lý trùng | Giữ worker sau side effect, dừng trước ACK, redeliver và kiểm tra idempotency |
| Dependency timeout tạo retry storm | Tiêm latency/error; xác minh retry budget, backoff, circuit breaker và dependency capacity |

## 2. Chỉ đưa vào hồi quy khi failure mode đã đủ rõ

Không nên tự động hóa một kịch bản mà nguyên nhân, điều kiện kích hoạt hoặc kết quả mong đợi vẫn chưa rõ. Một test mơ hồ thường trở thành flaky test hoặc chỉ kiểm tra chi tiết implementation hiện tại.

Trước khi chuyển kịch bản, cần có bằng chứng điều tra tối thiểu:

1. Failure mode đã được tái hiện ít nhất một lần trong môi trường có thể kiểm soát.
2. Nhóm hiểu điều kiện cần để kích hoạt lỗi, không chỉ biết lệnh cuối cùng làm test fail.
3. Có invariant hoặc SLI/SLO cụ thể từng bị vi phạm.
4. Có bản sửa hoặc biện pháp giảm thiểu với hành vi mong đợi rõ ràng.
5. Có oracle độc lập để xác minh kết quả, không chỉ dựa vào log của code vừa sửa.
6. Có cách reset fixture và cleanup an toàn.
7. Có phạm vi chạy phù hợp với CI, test environment và quyền fault injection.

Nếu chưa biết failure có thể xuất hiện do race, clock, data state hay network path nào, hãy giữ nó ở giai đoạn investigation/characterization. Không ép một test ngẫu nhiên thành regression chỉ để tăng số lượng test.

### 2.1. Viết failure statement

Một failure statement ngắn giúp reviewer hiểu test bảo vệ điều gì:

```text
Khi primary mất kết nối sau khi transaction đã được ACK nhưng trước khi
replica apply xong, failover có thể làm mất transaction đã xác nhận.

Invariant: mọi transaction đã ACK trước mốc fault phải tồn tại đúng một lần
trên hệ thống sau phục hồi.

Regression assertion: tất cả transaction marker thuộc tập ACK trước fault
được tìm thấy sau failover; không có duplicate operation; RPO thực tế không
vượt mục tiêu đã cấu hình.
```

Failure statement không thay thế test code. Nó giữ mối liên hệ giữa nguyên nhân, invariant và assertion khi implementation thay đổi.

### 2.2. Tách nguyên nhân gốc khỏi triệu chứng

Một lỗi có thể tạo nhiều triệu chứng. Ví dụ, replica apply chậm có thể gây stale read, timeout hoặc RPO vượt mục tiêu. Test nên nhắm vào invariant quan trọng nhất, rồi bổ sung các assertion phụ cho triệu chứng có giá trị.

Không tạo nhiều test chỉ khác nhau ở message lỗi nếu chúng cùng kiểm tra một invariant. Ngược lại, không gộp những failure mode có cơ chế khác nhau vào một test lớn khó chẩn đoán.

## 3. Chuyển điều tra thành đặc tả test

Trước khi viết automation, mô tả kịch bản theo một cấu trúc thống nhất. Điều này giúp test chạy được ở local, CI và môi trường kiểm thử dài hạn với cùng ý nghĩa.

| Thành phần | Nội dung cần xác định |
|---|---|
| ID/tên test | Định danh ổn định cho failure mode |
| Failure statement | Lỗi nào đã được xác minh? |
| Scope | Service, dependency, region, tenant hoặc capability nào? |
| Preconditions | Phiên bản, topology, dữ liệu và health baseline |
| Fixture | Seed, operation ID, marker, account hoặc namespace thử nghiệm |
| Trigger/fault | Crash, latency, partition, overload, clock change hoặc race schedule |
| Schedule | Thời điểm, thứ tự và thời lượng từng bước |
| Oracle | Invariant, response, data check, metric hoặc threshold |
| Recovery | Điều kiện phục hồi và cửa sổ ổn định |
| Cleanup | Gỡ fault, dừng process, xóa fixture và release lock |
| Evidence | Artifact, log, trace, metric, timeline và test result |
| Owner/review | Nhóm chịu trách nhiệm và lịch xem xét |

### 3.1. Xác định precondition và baseline

Một test chỉ có ý nghĩa khi bắt đầu từ trạng thái được biết. Ví dụ, test failover database cần biết primary/replica role, replication position, quorum, lag, traffic baseline và trạng thái transaction trước fault.

Precondition nên được kiểm tra bằng API hoặc telemetry có thể quan sát. Nếu replica đã lag trước khi test bắt đầu, kết quả RPO sau fault không thể quy hoàn toàn cho kịch bản vừa chạy.

### 3.2. Chọn oracle độc lập

Oracle là nguồn xác định test pass hay fail. Ưu tiên kiểm tra qua ranh giới độc lập với logic đang được thử:

- Đọc lại dữ liệu từ storage hoặc API công khai.
- Đối chiếu transaction marker với manifest được lưu ngoài node bị fault.
- Kiểm tra fencing token tại resource nhận write.
- Đo request success từ client probe.
- Đọc metric từ telemetry backend thay vì chỉ đọc log do test tự in.
- Xác minh routing/backend thực tế nhận traffic.

Nếu test chỉ kiểm tra biến nội bộ do code mới sửa tự báo “healthy”, nó có thể cùng chia sẻ bug với implementation. Kết hợp nhiều lớp oracle để giảm false pass.

## 4. Thiết kế fixture và dữ liệu có thể tái tạo

Fixture tạo ra trạng thái đầu vào nhất quán cho mỗi lần chạy. Dữ liệu cần đủ nhỏ để reset nhanh nhưng đủ đại diện cho failure mode.

### 4.1. Dùng run ID và namespace riêng

Mỗi lần chạy tạo `run_id` duy nhất. Mọi tài nguyên do test tạo nên gắn owner/run ID:

- Namespace, database schema hoặc tenant thử nghiệm.
- Queue/topic và consumer group.
- Cache key prefix.
- File/object storage prefix.
- Credential và token thử nghiệm.
- Fault rule, network policy và process/container.
- Transaction marker và operation ID.

Cleanup chỉ được xóa tài nguyên thuộc run ID đó. Không dùng tên chung như `test-data` nếu nhiều pipeline có thể chạy đồng thời.

### 4.2. Seed và dữ liệu xác định

Nếu test dùng random workload hoặc randomized schedule, lưu seed cùng test result. Khi phát hiện failure, seed cho phép tái tạo cùng input và một phần quyết định ngẫu nhiên.

Seed không đủ nếu các dependency khác cũng nondeterministic. Cần kiểm soát hoặc ghi lại clock, message order, external response, dataset version và scheduler decision quan trọng.

### 4.3. Manifest và marker

Với test có dữ liệu cần đối soát, lưu manifest bên ngoài thành phần có thể bị mất. Ví dụ manifest giao dịch:

```yaml
run_id: reliability-regression-20261210-001
scenario: acknowledged-write-survives-failover
operations:
  - operation_id: op-001
    idempotency_key: idem-001
    expected_state: committed
    acknowledged_before_fault: true
  - operation_id: op-002
    idempotency_key: idem-002
    expected_state: committed
    acknowledged_before_fault: true
```

Manifest phải được ghi bền vững trước khi fault xảy ra. Sau phục hồi, test đọc lại hệ thống và đối chiếu từng operation. Không lưu nguồn sự thật duy nhất trong container hoặc volume có thể bị xóa khi failover.

### 4.4. Idempotent fixture setup và cleanup

Setup có thể được gọi lại khi CI retry hoặc runner restart. Các bước tạo tài nguyên cần kiểm tra owner/run ID và trạng thái hiện có. Cleanup phải an toàn khi chạy nhiều lần, có deadline và báo resource chưa dọn được.

Nếu cleanup thất bại, không đánh dấu test hoàn toàn thành công chỉ vì assertion chính pass. Ghi riêng `test_result` và `cleanup_result`, rồi đưa resource còn sót vào reconciliation.

## 5. Chuyển fault injection thành bước tự động có guardrail

Fault injection là một hành động có thể làm giảm availability hoặc thay đổi dữ liệu. Bản hồi quy cần giới hạn rõ đối tượng và thời gian tác động.

Một fault profile nên khai báo:

- Loại fault: process stop, network latency/loss, dependency error, CPU/memory pressure, clock shift hoặc storage failure.
- Target selector: run ID, instance ID, namespace, tenant hoặc endpoint cụ thể.
- Cường độ và thời lượng.
- Thời điểm kích hoạt và điều kiện giải phóng.
- TTL tự hết hạn nếu controller mất liên lạc.
- Kill switch và tiêu chí dừng khẩn cấp.
- Bằng chứng xác nhận fault đã được áp dụng và đã gỡ.

### 5.1. Fault cần có scope hẹp

Test CI nên tác động vào tài nguyên riêng. Nếu không thể cô lập fault, chuyển kịch bản sang môi trường chuyên dụng hoặc một tier chạy có kiểm soát. Không để một test regression thay đổi routing, firewall hoặc database role dùng chung ngoài phạm vi đã phê duyệt.

### 5.2. Kiểm tra fault controller trước và sau

Trước fault, xác minh target đúng và baseline đạt. Sau khi gỡ fault, xác minh trạng thái control plane và hành vi thực tế đã trở về baseline. Lệnh “remove fault” trả thành công chưa đủ; cần probe traffic, health và policy state.

### 5.3. Thứ tự cleanup

Một thứ tự thường dùng:

1. Ngừng phát workload và request mới.
2. Gỡ fault hoặc kích hoạt cơ chế tự hết hạn.
3. Dừng worker/process con và chặn tác vụ cũ tiếp tục ghi.
4. Đối soát operation đang pending hoặc unresolved.
5. Thu thập log, metric, trace và marker cần giữ.
6. Xóa dữ liệu/tài nguyên riêng của run.
7. Thu hồi credential và release lock/lease.
8. Xác minh môi trường về baseline.

Thứ tự cụ thể phụ thuộc fault. Nếu fault có thể lan rộng, khôi phục trạng thái an toàn trước rồi mới thu thập phần bằng chứng còn lại. Nếu dữ liệu chẩn đoán sẽ mất khi gỡ fault, chụp artifact tối thiểu trước khi teardown.

## 6. Định nghĩa assertion cho reliability regression

Một regression test nên có assertion ở nhiều lớp. Không phải test nào cũng cần tất cả, nhưng cần chọn đúng lớp cho failure mode.

### 6.1. Functional assertion

Kiểm tra kết quả nghiệp vụ đúng: operation được tạo đúng một lần, trạng thái không lùi, response đúng schema và side effect đúng hợp đồng.

### 6.2. Availability và error assertion

Đo tỷ lệ request hợp lệ hoàn tất trong deadline, số timeout, lỗi kết nối, 5xx và rejection. Mẫu số cần bao gồm request bị ảnh hưởng bởi DNS/network nếu đó là hành trình người dùng đang được bảo vệ.

### 6.3. Latency assertion

Đo p50/p95/p99 hoặc thời gian hoàn tất theo deadline. Không chỉ dùng average vì tail latency có thể tăng mạnh trong failover hoặc overload.

### 6.4. Data integrity assertion

Đối chiếu marker, version, sequence, checksum, duplicate và invariant. Với eventual consistency, xác định cửa sổ hội tụ; không áp dụng read-after-write tức thời nếu hợp đồng không yêu cầu.

### 6.5. Recovery assertion

Xác định thời điểm user journey đầu tiên phục hồi, thời điểm mọi capability bắt buộc đạt SLI và cửa sổ ổn định. Kiểm tra queue drain, replica lag, cache warm-up hoặc capacity nếu chúng thuộc tiêu chí phục hồi.

### 6.6. Resource/cleanup assertion

Xác minh không còn fault rule, process, container, lock, credential hoặc queue tạm ngoài chính sách. Test pass nhưng để lại resource có thể làm các lần chạy sau thất bại hoặc ảnh hưởng môi trường.

## 7. Đưa SLI/SLO, RTO và RPO vào tiêu chí hồi quy

Không phải mọi regression test đều phải tái tính SLO dài hạn. Tuy nhiên, mỗi test nên bảo vệ một hoặc nhiều tín hiệu reliability có liên quan.

| Failure mode | Assertion chính | SLI/SLO hoặc mục tiêu |
|---|---|---|
| Dependency timeout | Request hoàn tất hoặc fail fast theo policy; retry có giới hạn | Request success, latency, dependency error rate |
| Cache stampede | Logical rebuild và source concurrency nằm trong budget | p95/p99, cache freshness, database saturation |
| Failover database | ACK transaction được bảo toàn; capability phục hồi trong giới hạn | RTO, RPO, data integrity, user journey success |
| Lease/fencing | Stale owner bị từ chối; không có split-brain write | Write correctness, leader transition time |
| Clock skew/expiration | Token/lease hết hạn theo tolerance; duration không bị méo | Expiration correctness, timeout latency |
| Queue backlog | Consumer phục hồi và backlog drain trong giới hạn | Queue age, processing success, recovery time |
| Resource exhaustion | Backpressure giữ dịch vụ cốt lõi hoạt động | Error rate, saturation, capacity SLO |

### 7.1. Ngưỡng pass/fail phải có căn cứ

Ngưỡng cần xuất phát từ SLO, capacity envelope, RTO/RPO hoặc kết quả baseline đã được phê duyệt. Tránh chọn ngưỡng sau khi xem kết quả test để biến một regression thành pass.

Với metric biến động, có thể dùng:

- Giới hạn cứng cho correctness, data loss và duplicate.
- Deadline cho từng operation hoặc user journey.
- Ngưỡng percentile cho latency.
- Giới hạn concurrency/query rate cho dependency.
- Cửa sổ ổn định liên tục sau recovery.
- Sai số đo và tolerance đã công bố.

### 7.2. Không đánh giá SLO dài hạn bằng một lần chạy nhỏ

Một test CI chạy 30 giây có thể xác minh một failure mode cụ thể nhưng không chứng minh SLO tháng hoặc hành vi soak nhiều ngày. Báo đúng phạm vi: regression test kiểm tra điều kiện và ngưỡng đã định; soak/production telemetry đánh giá độ bền theo thời gian và phân bố tải thực tế.

## 8. Phân tầng bộ hồi quy

Chạy mọi fault test trong mọi pull request thường quá chậm và có thể làm CI thiếu ổn định. Phân tầng theo thời gian, chi phí và blast radius giúp đưa kiểm tra phù hợp vào đúng điểm trong pipeline.

| Tier | Nội dung | Khi chạy | Đặc điểm |
|---|---|---|---|
| Tier 0 — deterministic unit | Clock, retry policy, state machine, parser và logic thuần | Mọi thay đổi liên quan | Nhanh, không cần hạ tầng phân tán |
| Tier 1 — component/integration | Cache, queue, database transaction, lock/fencing với dependency thử | Pull request hoặc merge gate | Scope nhỏ, fixture riêng |
| Tier 2 — service reliability | Fault injection, dependency degradation, failover và recovery | Main branch, nightly hoặc trước release | Cần môi trường có kiểm soát |
| Tier 3 — endurance/soak | Tải kéo dài, leak, queue growth, drift và suy giảm dần | Theo lịch hoặc trước mốc lớn | Chạy lâu, lưu time series |
| Tier 4 — environment/region exercise | Zone/region loss, restore, network partition diện rộng | Môi trường chuyên dụng theo kế hoạch | Blast radius cao, cần điều phối vận hành |

Phân tầng không phải phân loại mức độ quan trọng của lỗi. Một lỗi data loss nghiêm trọng có thể có test deterministic ở Tier 1 và một bài failover end-to-end ở Tier 2. Cùng một invariant có thể được bảo vệ bởi nhiều tier với phạm vi khác nhau.

### 8.1. Merge gate và lịch chạy

Merge gate nên tập trung vào test nhanh, ổn định và có oracle mạnh. Nightly có thể chạy nhiều seed, nhiều instance, fault profile đa dạng và workload dài hơn. Tier môi trường chuyên dụng có thể chạy restore hoặc failover toàn vùng với lịch riêng.

Nếu một test Tier 2/3 thất bại, quy trình cần giữ artifact, phân loại lỗi và quyết định có chặn release theo policy. Không tự động bỏ qua test lâu dài chỉ vì nó không chạy trong mỗi pull request.

### 8.2. Chọn theo thay đổi

Có thể dùng test selection theo component/dependency bị thay đổi, nhưng phải có bộ kiểm tra nền cho các invariant xuyên dịch vụ. Thay đổi thư viện networking có thể ảnh hưởng nhiều service; chỉ chạy test của package trực tiếp có thể bỏ sót tác động liên quan.

## 9. Thiết kế pipeline CI có thể quan sát

Một pipeline hồi quy reliability nên có các stage rõ ràng, mỗi stage tạo artifact và trạng thái riêng.

```mermaid
flowchart TD
    A[Checkout và xác định test selection] --> B[Validate config và fixture]
    B --> C[Provision isolated environment]
    C --> D[Baseline health và SLI]
    D --> E[Run deterministic regression]
    E --> F[Inject fault theo profile]
    F --> G[Assert correctness và user SLI]
    G --> H[Verify recovery và data reconciliation]
    H --> I[Collect evidence]
    I --> J[Cleanup và verify no residue]
    J --> K[Publish test result/artifacts]
```

### 9.1. Stage setup

Setup xác minh config, dependency version, permission, quota và namespace. Nếu precondition không đạt, test nên trả `BLOCKED/ENVIRONMENT_ERROR` thay vì ghi `FAILED` như thể đã chứng minh regression.

### 9.2. Stage baseline

Chạy probe và đo baseline trước khi fault. Ghi service version, topology, replica lag, queue depth, cache state và các SLI cần thiết. Nếu baseline ngoài ngưỡng, dừng trước fault để tránh kết quả không thể diễn giải.

### 9.3. Stage fault và assertion

Áp dụng fault với run ID, TTL và kill switch. Ghi thời điểm thực tế fault được áp dụng, không chỉ thời điểm CI gửi command. Chạy workload, thu kết quả và đánh giá oracle.

### 9.4. Stage recovery

Gỡ fault, xác minh control plane, probe user journey và data reconciliation. Đo recovery time theo mốc đã định. Tiếp tục quan sát trong stable window trước khi đánh dấu recovery pass.

### 9.5. Stage cleanup

Cleanup chạy trong context có deadline độc lập với test work. Nếu runner bị kill, manifest và janitor cần xử lý resource còn sót. Kết quả cleanup phải được lưu riêng và ảnh hưởng đến trạng thái cuối theo policy.

## 10. Trạng thái kết quả và phân loại lỗi

Một bộ hồi quy reliability cần phân biệt lỗi sản phẩm với lỗi test infrastructure. Nếu mọi failure đều thành `FAILED`, dashboard sẽ không cho biết bản sửa regression có thực sự hỏng hay runner mất kết nối.

Các trạng thái gợi ý:

| Status | Ý nghĩa | Xử lý |
|---|---|---|
| `PASSED` | Preconditions đạt, test hoàn tất và mọi assertion đạt | Lưu evidence và cleanup result |
| `REGRESSION_FAILED` | Invariant/SLI/SLO bị vi phạm trong điều kiện test hợp lệ | Chặn theo policy, tạo failure report |
| `ENVIRONMENT_BLOCKED` | Không đạt precondition hoặc dependency test không sẵn sàng | Không tính là pass/fail sản phẩm |
| `TEST_HARNESS_FAILED` | Controller, fixture hoặc oracle lỗi | Sửa harness và chạy lại |
| `TIMED_OUT` | Test hoặc operation vượt deadline | Thu trace, phân biệt product timeout với harness timeout |
| `CANCELLED` | Người dùng/pipeline yêu cầu hủy | Dừng workload và cleanup |
| `CLEANUP_FAILED` | Test xong nhưng tài nguyên chưa được dọn | Reconciliation bắt buộc |
| `INCONCLUSIVE` | Bằng chứng chưa đủ để kết luận | Giữ unresolved và điều tra |

Nếu assertion sản phẩm fail nhưng cleanup cũng fail, giữ cả hai trạng thái. Không ghi đè regression failure bằng cleanup error hoặc ngược lại.

### 10.1. Retry CI không được che lỗi

Tự động retry toàn bộ test đến khi pass có thể che một regression không ổn định. Nếu cần retry để phân loại flaky test, lưu tất cả lần chạy, seed và nguyên nhân; kết quả ban đầu vẫn phải được giữ. Một test chỉ pass sau retry không nên được báo như một lần chạy sạch.

Retry có giới hạn và policy rõ ràng: test harness có thể được retry theo điều kiện; regression failure không tự động biến mất khỏi kết quả; cleanup phải hoàn tất trước khi bắt đầu lần chạy mới.

## 11. Quản lý flaky test

Flaky test là test có cùng code và input nhưng cho kết quả khác nhau không do thay đổi hành vi sản phẩm được xác định. Trong reliability testing, cần phân biệt flakiness thật với failure phụ thuộc xác suất mà test đang cố tìm.

### 11.1. Phân loại nguyên nhân

- Schedule không được đồng bộ bằng event/barrier mà dựa vào sleep.
- Fixture hoặc namespace bị chia sẻ giữa pipeline chạy song song.
- Clock, random seed hoặc external dependency không được kiểm soát.
- Timeout quá sát với biến động của CI runner.
- Cleanup chưa hoàn tất trước lần chạy kế tiếp.
- Oracle đọc dữ liệu eventual consistency quá sớm.
- Fault controller áp dụng trễ hoặc không xác nhận target.
- Test phụ thuộc thứ tự suite hoặc dữ liệu từ test trước.

### 11.2. Quy trình xử lý

1. Giữ nguyên log, trace, seed, environment manifest và kết quả mọi retry.
2. Xác định failure nằm ở setup, trigger, product assertion, recovery hay cleanup.
3. Tái hiện với cùng seed/schedule trong môi trường cô lập.
4. Thay sleep bằng synchronization point hoặc predicate khi phù hợp.
5. Làm fixture riêng theo run ID và bảo đảm cleanup idempotent.
6. Nới timeout chỉ khi có bằng chứng baseline cho thấy ngân sách không đủ; không dùng tăng timeout để che deadlock.
7. Thêm telemetry để phân biệt test harness với product behavior.
8. Chỉ quarantine khi có owner, lý do, thời hạn và cách chạy thay thế.

Không xóa test chỉ vì nó phát hiện lỗi hiếm. Nếu failure là xác suất và thuộc mục tiêu reliability, hãy thiết kế randomized run có seed, ngân sách khám phá và cách lưu trace thay vì giả định mọi lần chạy phải giống nhau.

### 11.3. Quarantine có thời hạn

Một test bị quarantine không nên biến mất khỏi visibility. Ghi owner, issue/reference, lý do, thời điểm bắt đầu, deadline xem xét và tier thay thế. Dashboard phải thể hiện test đang quarantine để nhóm không nhầm coverage hiện tại với coverage đầy đủ.

## 12. Quản lý runtime, version và drift của test

Test hồi quy có thể trở nên lỗi thời khi API, topology, protocol hoặc SLO thay đổi. Mỗi test cần ghi version môi trường và giả định liên quan.

Thông tin nên lưu:

- Service/build version và commit under test.
- Image digest hoặc dependency version.
- Topology, replica count, quorum và region/zone.
- Fault controller version và profile.
- Dataset/schema version và fixture revision.
- Clock source/time provider và timezone khi liên quan.
- SLO/RTO/RPO threshold version.
- Test harness/schedule version.

Khi threshold thay đổi, cần review lý do và ảnh hưởng đến mục tiêu dịch vụ. Không tự cập nhật baseline theo kết quả gần đây nếu điều đó có thể hợp thức hóa suy giảm. Threshold cần được phê duyệt như một thay đổi của hợp đồng reliability.

### 12.1. Test contract và ownership

Mỗi test nên có owner chịu trách nhiệm khi nó fail hoặc trở nên không còn phù hợp. Test contract có thể ghi:

- Failure mode được bảo vệ.
- Invariant và oracle.
- Tier, runtime budget và environment requirement.
- Dependencies và quyền fault injection.
- Expected artifacts.
- Owner và cách liên hệ qua hệ thống quản lý công việc.
- Lịch review hoặc trigger review khi kiến trúc/SLO đổi.

## 13. Ví dụ: đưa lỗi failover database vào CI nightly

Giả sử trong một sự cố trước đây, primary database bị mất sau khi client nhận ACK nhưng trước khi replica apply xong. Sau failover, một số transaction đã xác nhận không xuất hiện ở primary mới. Nhóm đã sửa replication/acknowledgment policy và cần bảo vệ hành vi này.

### 13.1. Failure contract

- **Invariant:** transaction đã ACK trước mốc fault phải tồn tại đúng một lần sau failover.
- **RPO:** không vượt mục tiêu được cấu hình cho workload thử nghiệm.
- **RTO:** capability tạo và đọc đơn phải phục hồi trong deadline đã phê duyệt.
- **Correctness:** không có duplicate operation hoặc trạng thái order/payment mâu thuẫn.
- **Recovery:** queue drain và replica/cluster đạt stable window.

### 13.2. Fixture

1. Tạo namespace/database riêng cho run ID.
2. Ghi manifest operation ID và idempotency key vào artifact bền vững.
3. Khởi chạy workload có sequence marker.
4. Xác minh baseline replication lag và health.
5. Ghi primary/replica role, log position và cluster term.

### 13.3. Fault và assertion

1. Controller xác nhận target primary đúng rồi tiêm fault.
2. Client tiếp tục gửi request theo workload profile.
3. Ghi request/attempt outcome và ACK marker.
4. Cluster thực hiện failover.
5. Probe user journey đến khi phục hồi hoặc hết deadline.
6. Đọc manifest và đối chiếu toàn bộ transaction đã ACK.
7. Kiểm tra missing, duplicate, version regression và queue backlog.
8. Tính RTO/RPO actual theo timestamp và recovery point đã xác minh.

### 13.4. CI tier và bằng chứng

Test này phù hợp Tier 2/nightly vì cần database cluster và fault injection. Artifact cần gồm:

- Run manifest và environment version.
- Fault timeline và cluster election/promotion events.
- Request/operation results.
- Transaction marker reconciliation.
- RTO/RPO calculation và SLI chart.
- Cleanup report và trạng thái cluster sau test.

Nếu test bị timeout do runner mất kết nối, status phải phân biệt harness failure với database regression. Janitor cần tiếp tục cleanup namespace và cluster fixture theo manifest.

## 14. Ví dụ: đưa cache stampede vào merge gate

Giả sử một hot key hết hạn đã từng làm database nhận hàng trăm truy vấn trùng. Bản sửa bổ sung request coalescing và giới hạn concurrency.

Test hồi quy Tier 1 có thể:

1. Tạo key riêng và xác nhận cache đang miss.
2. Khởi chạy nhiều request đồng thời với barrier tại điểm sau cache lookup.
3. Làm chậm nguồn để giữ cửa sổ tái tạo đủ lâu.
4. Giải phóng request và ghi số leader/waiter.
5. Đếm logical rebuild và source query.
6. Kiểm tra mọi response đúng version và nằm trong freshness policy.
7. Kiểm tra dependency concurrency không vượt budget.

Assertion không nên chỉ yêu cầu “source query bằng 1” nếu implementation cho phép một refresh trên mỗi instance hoặc có retry hợp lệ. Định nghĩa phạm vi phối hợp rõ: per-process hay toàn cluster. Ngưỡng phải phản ánh thiết kế được phê duyệt.

## 15. Ví dụ: đưa race condition đã tái hiện vào regression suite

Giả sử hai request cùng đọc số tồn kho bằng 1 và cả hai cùng tạo reservation. Nhóm đã sửa bằng conditional update nguyên tử.

Test hồi quy có thể dùng barrier sau `read` để buộc hai actor nhìn cùng snapshot. Sau khi giải phóng, database chỉ cho một conditional update thành công. Oracle kiểm tra:

- Chỉ một reservation được xác nhận.
- Tồn kho không âm.
- Actor thua cuộc nhận kết quả conflict/insufficient stock đúng hợp đồng.
- Không có event hoặc side effect trùng.
- Retry với cùng idempotency key không tạo reservation mới.

Đưa test này vào Tier 1 giúp chạy nhanh trên mỗi thay đổi liên quan đến reservation. Một test stress bổ sung ở Tier 2 có thể tìm interleaving khác, nhưng không thay thế lịch deterministic đã bắt được lỗi.

## 16. Báo cáo regression và evidence bundle

Một test result cần cho phép người khác trả lời: test đã chạy trên phiên bản nào, điều kiện nào được tạo, assertion nào đạt, điều gì xảy ra khi recovery và môi trường có được dọn sạch không.

Evidence bundle gợi ý:

| Artifact | Nội dung |
|---|---|
| `test-manifest` | Run ID, scenario ID, seed, version, topology và config |
| `precondition` | Baseline health, SLI, replica/queue/cache state |
| `fault-timeline` | Fault request/apply/remove, target và timestamp |
| `schedule-trace` | Actor, synchronization point, interleaving và scheduler decision |
| `request-results` | Attempt ID, operation ID, latency và outcome |
| `data-reconciliation` | Marker, missing/duplicate, version/checksum và unresolved |
| `recovery-metrics` | RTO/RPO actual, stable window, queue drain và SLI |
| `cleanup-report` | Resource tạo, đã dọn, còn pending và janitor action |
| `test-summary` | Status, assertion, failure classification và owner |

Không đưa secret, token thật, dữ liệu cá nhân hoặc payload nhạy cảm vào artifact. Dùng dữ liệu giả lập, mask/redact và retention theo chính sách. Log/trace nên có correlation ID để liên kết các lớp mà không cần lưu dữ liệu nhạy cảm.

### 16.1. Một test result nên giải thích failure

Khi fail, báo:

- Assertion đầu tiên bị vi phạm.
- Expected và observed value.
- Mốc thời gian và actor/operation liên quan.
- Environment/precondition có đạt không.
- Fault đã được áp dụng đúng target không.
- Các assertion sau đó bị ảnh hưởng dây chuyền hay độc lập.
- Cleanup đã hoàn tất chưa.

Tránh chỉ trả về stack trace dài hoặc “expected true but was false”. Kết quả cần đủ thông tin để phân biệt regression, environment issue và lỗi harness.

## 17. Kiểm soát chi phí và độ ổn định của bộ hồi quy

Reliability regression có thể cần nhiều node, thời gian chạy và fault controller. Quản lý ngân sách giúp bộ test tiếp tục được sử dụng thay vì bị tắt vì quá chậm.

Theo dõi:

- Runtime p50/p95 của từng test và tier.
- Chi phí compute/storage và số resource tạm.
- Tỷ lệ environment blocked và harness failure.
- Flake rate và số lần retry.
- Tỷ lệ cleanup thành công và tuổi resource mồ côi.
- Thời gian thu thập artifact.
- Tỷ lệ test được chọn theo loại thay đổi.

Tối ưu bằng fixture nhỏ, reuse environment có kiểm soát, chạy test độc lập song song với namespace riêng, thu artifact có chọn lọc và dùng tier phù hợp. Không chia sẻ state mutable giữa test chỉ để tiết kiệm thời gian nếu điều đó tạo race mới hoặc khiến kết quả phụ thuộc thứ tự.

### 17.1. Chạy song song an toàn

Mỗi test cần namespace, key prefix, queue, account và fault target riêng. Resource dùng chung như database cluster hoặc fault controller cần concurrency budget và lock/lease phù hợp. Nếu hai test cùng muốn thay đổi cùng một topology, chúng phải được serialize hoặc chạy trên environment riêng.

Parallel execution không được làm thay đổi semantics của test. Ghi run ID và resource owner để cleanup không xóa tài nguyên của test khác.

### 17.2. Không tối ưu bằng cách bỏ assertion quan trọng

Có thể giảm thời lượng bằng cách thu hẹp dataset hoặc giảm số actor nếu invariant vẫn được kích hoạt. Không bỏ đối soát data loss, fencing, cleanup hoặc recovery chỉ để làm test nhanh hơn. Nếu một assertion tốn kém, chuyển nó sang tier phù hợp và ghi rõ coverage ở merge gate.

## 18. Duy trì và mở rộng bộ hồi quy

Bộ hồi quy là một tài sản sống. Khi kiến trúc, dependency hoặc SLO thay đổi, test cần được xem xét để tiếp tục bảo vệ đúng failure mode.

Các trigger review:

- Thay đổi topology, quorum, replication hoặc failover policy.
- Thay đổi timeout, retry, circuit breaker, cache TTL hoặc lease duration.
- Thay đổi API/consistency contract.
- Thay đổi RTO/RPO hoặc SLI/SLO.
- Thay đổi fault controller, runtime hoặc test harness.
- Một sự cố mới cho thấy failure mode chưa được kiểm tra.
- Test liên tục flaky, bị quarantine hoặc không còn chạy ở tier dự kiến.

Khi một incident mới xuất hiện, quy trình có thể là:

1. Tái hiện và xác định nguyên nhân.
2. Xác định invariant/SLI bị vi phạm.
3. Viết schedule hoặc fault profile tối thiểu.
4. Xác minh bản sửa bằng oracle độc lập.
5. Đưa test vào tier phù hợp.
6. Gắn owner và evidence.
7. Theo dõi flake rate, runtime và cleanup.

Không biến mỗi incident thành một test trùng lặp. Có thể mở rộng test hiện có bằng scenario mới nếu nó bảo vệ cùng invariant và giữ được chẩn đoán rõ ràng.

## 19. Quy trình chuyển một kịch bản đã xác minh vào CI

1. **Viết failure statement:** mô tả trigger, impact và invariant đã từng bị vi phạm.
2. **Xác minh bằng chứng:** giữ timeline, trace, dữ liệu và điều kiện tạo lỗi.
3. **Định nghĩa test contract:** precondition, fixture, schedule, fault, oracle, recovery và cleanup.
4. **Chọn tier:** xác định runtime, dependency, blast radius và lịch chạy.
5. **Tạo fixture cô lập:** run ID, seed, manifest và resource ownership.
6. **Tự động hóa trigger:** fault profile có scope, TTL, kill switch và verification.
7. **Viết assertion:** correctness, availability, latency, data integrity, RTO/RPO và cleanup theo phạm vi.
8. **Tích hợp evidence:** log, metric, trace, marker và environment manifest.
9. **Chạy baseline và fault:** xác minh test phát hiện được lỗi trước bản sửa khi có thể, và pass sau bản sửa.
10. **Đánh giá flakiness:** chạy lặp có seed, phân loại failure và xử lý nondeterminism.
11. **Thêm vào pipeline:** merge gate, nightly, soak hoặc environment exercise theo tier.
12. **Gán owner và duy trì:** theo dõi runtime, flake, cleanup, SLO drift và review trigger.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Incident hoặc failure đã xác minh] --> B[Failure statement và invariant]
    B --> C[Đặc tả precondition, fixture, fault và oracle]
    C --> D[Chọn CI tier và guardrail]
    D --> E[Tự động hóa trigger và recovery]
    E --> F[Chạy test với bản lỗi đã biết]
    F --> G[Chạy lại với bản sửa]
    G --> H{Assertion và cleanup đạt?}
    H -->|Không| I[Phân loại product/harness/environment]
    I --> C
    H -->|Có| J[Đưa vào pipeline và lưu evidence]
    J --> K[Theo dõi flake, runtime và SLO drift]
```

## 20. Tiêu chí hoàn tất và báo cáo

Một kịch bản chỉ nên được đánh dấu đã chuyển vào bộ hồi quy khi có:

- Failure statement và invariant được mô tả rõ.
- Bằng chứng tái hiện và nguyên nhân đã hiểu đủ để tạo trigger.
- Test contract gồm precondition, fixture, fault/schedule, oracle, recovery và cleanup.
- Tier, runtime budget, environment requirement và quyền fault injection.
- Run ID, seed, manifest và resource ownership.
- Assertion correctness, SLI/SLO và RTO/RPO phù hợp với failure mode.
- Test đã chứng minh phát hiện được lỗi mục tiêu trong điều kiện kiểm soát, nếu có thể tái hiện bản lỗi.
- Test pass với bản sửa và lưu evidence bundle.
- Cleanup được xác minh; resource còn sót được reconcile.
- Flake rate, retry policy, owner và lịch review.
- Phạm vi chưa được kiểm tra và giới hạn kết luận.

Không kết luận bộ hồi quy đã bảo vệ một failure mode chỉ vì test chạy xanh. Cần chứng minh test có thể kích hoạt đúng điều kiện, oracle phát hiện vi phạm khi lỗi tồn tại và bản sửa giữ invariant trong phạm vi đã định. Một test ở Tier 1 không chứng minh failover toàn vùng; một lần chạy ngắn không chứng minh soak nhiều ngày; một request thành công không chứng minh dữ liệu đã phục hồi đầy đủ.

Đưa kịch bản đã xác minh vào bộ hồi quy độ tin cậy giúp biến bài học từ sự cố thành kiểm tra liên tục. Khi failure statement, fixture, schedule, fault, oracle, SLI/SLO, recovery và cleanup được mô tả rõ, pipeline có thể phát hiện regression sớm, lưu bằng chứng đủ để điều tra và duy trì niềm tin rằng hệ thống vẫn đáp ứng mục tiêu reliability khi code, cấu hình hoặc dependency thay đổi.
