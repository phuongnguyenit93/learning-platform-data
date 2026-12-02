# Bổ sung kiểm thử hồi quy cho điều kiện gây sự cố

> **Chương:** Cải tiến phòng ngừa  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

**Tình huống mở đầu.** Một incident xảy ra khi payment provider chậm phản hồi. Client tự retry ba lần, mỗi lần lại mở một request mới; nhiều worker cùng retry theo chu kỳ giống nhau. Traffic tăng đột biến, quota provider cạn nhanh hơn và một số giao dịch đã được xử lý nhưng response bị timeout. Đội vận hành giảm retry và khôi phục dịch vụ. Sau incident, nhóm thêm một test xác nhận API trả thành công khi provider phản hồi bình thường. Vài tuần sau, sự cố lặp lại khi provider chậm: retry storm và giao dịch UNKNOWN vẫn xuất hiện.

Test mới chỉ kiểm tra đường đi thành công. Nó không tái tạo điều kiện đã gây sự cố: timeout sau khi provider đã xử lý, retry đồng thời, thiếu jitter, deadline bị vượt, hoặc request lặp không giữ idempotency. Muốn ngăn tái diễn, cần biến những điều kiện đó thành các kiểm thử hồi quy có thể chạy lại và có oracle rõ ràng.

**Kiểm thử hồi quy cho điều kiện gây sự cố** là việc bổ sung hoặc điều chỉnh test để chứng minh rằng hành vi, invariant và guardrail liên quan đến incident vẫn được giữ đúng khi code, cấu hình, dependency hoặc môi trường thay đổi. Mục tiêu không phải chỉ chứng minh bản vá chạy được; mục tiêu là khóa lại điều kiện đã làm hệ thống thất bại và các đường tương tác có thể làm lỗi quay lại.

Trong DEVOPS_INCIDENT_MANAGEMENT, postmortem và incident record cung cấp bằng chứng để chọn điều kiện cần kiểm thử. Kỹ sư chuyển bằng chứng đó thành test ở tầng phù hợp, đưa vào pipeline, theo dõi độ ổn định và duy trì test cùng service. Một test có giá trị khi nó thất bại trước bản sửa, đạt sau bản sửa, phát hiện được regression có ý nghĩa và không phụ thuộc ngẫu nhiên vào thời gian hoặc dữ liệu ngoài kiểm soát.

**Kết quả học tập:** Sau bài này, người học có thể:

1. Phân biệt test hồi quy cho điều kiện gây sự cố với test chỉ kiểm tra happy path.
2. Trích xuất trigger, contributing conditions, failure mode và recovery gap từ incident.
3. Chuyển điều kiện gây sự cố thành invariant, assertion và test oracle.
4. Chọn unit, component, contract, integration, end-to-end hoặc resilience test phù hợp.
5. Thiết kế negative, boundary, concurrency, timeout, retry, failover và data integrity tests.
6. Tạo fixture và fault injection có thể tái lập.
7. Kiểm soát clock, randomness, scheduling, network và dependency trong test.
8. Tránh flaky tests, false positives và test gắn chặt với implementation.
9. Đặt test ở đúng bước CI/CD và xác định điều kiện chặn release.
10. Bảo vệ dữ liệu, secrets và production khi chạy test.
11. Quản lý ownership, test debt, coverage và hiệu quả phát hiện regression.
12. Chuyển postmortem actions thành test, guardrail và bằng chứng nghiệm thu.

## 1. Test hồi quy phải khóa điều kiện gây lỗi

Một test hồi quy có giá trị phải mô tả được điều kiện nào từng làm hệ thống sai và hành vi nào cần luôn đúng.

### 1.1. Test happy path chưa đủ

Ví dụ test hiện tại:

- Gửi một payment request;
- Provider trả HTTP 200;
- API trả success;
- Test pass.

Test này không kiểm tra:

- Provider xử lý request nhưng response bị mất;
- Client timeout và retry;
- Hai worker gửi cùng logical operation;
- Provider trả 429 với Retry-After;
- Retry vượt deadline;
- Provider status query tạm thời không khả dụng;
- Response callback đến sau hoặc sai thứ tự.

Nếu incident bắt nguồn từ một trong các điều kiện trên, test happy path không ngăn được lỗi tái diễn.

### 1.2. Test phải đại diện cho failure mode

Một test hồi quy nên ghi rõ:

- Trigger/condition: điều kiện nào xuất hiện?
- Failure mode: hệ thống đã phản ứng sai như thế nào?
- Expected invariant: điều gì phải luôn đúng?
- Test layer: tầng nào quan sát được hành vi đó?
- Oracle: dựa vào assertion nào để kết luận?
- Evidence: output nào chứng minh test đã kiểm tra đúng điều kiện?

### 1.3. Test là một kiểm soát phòng ngừa

Test không thay thế monitoring, runbook, capacity planning hoặc safe deployment. Nó bổ sung một lớp kiểm soát để thay đổi sau này không âm thầm phá vỡ hành vi đã được xác nhận.

## 2. Bắt đầu từ incident record và postmortem

Không viết test từ một câu kết luận quá rộng như “provider không ổn định” hoặc “hệ thống cần retry tốt hơn”. Trích xuất điều kiện cụ thể từ timeline, evidence và decision log.

### 2.1. Những dữ kiện cần lấy

- Thời điểm và điều kiện trigger;
- Service, component, version, config và environment;
- Request/trace/event references đã được redaction;
- Sequence các bước và trạng thái;
- Metrics, logs, traces và business outcomes;
- Dependency behavior;
- Retry/concurrency/timeout/capacity settings;
- Thay đổi ngay trước incident;
- Điều kiện làm mitigation thành công;
- Những kiểm tra đã thiếu hoặc không phát hiện lỗi.

### 2.2. Phân biệt trigger và contributing conditions

Ví dụ:

| Lớp | Ví dụ |
| --- | --- |
| Trigger | Provider response latency vượt client timeout |
| Failure mode | Client coi timeout là thất bại cuối cùng |
| Amplifier | Retry đồng thời làm tăng request volume |
| Latent condition | Không có shared retry budget và jitter |
| Data risk | Provider có thể đã xử lý request trước timeout |
| Detection gap | Alert chỉ theo HTTP errors, không theo logical operation outcome |
| Recovery gap | Không có status reconciliation path rõ ràng |

Test hồi quy có thể cần bao phủ nhiều lớp. Chỉ kiểm tra trigger ban đầu có thể bỏ sót amplifier hoặc data risk.

### 2.3. Giữ facts tách khỏi giả thuyết

Nếu postmortem chưa xác nhận một contributing factor, ghi nó là hypothesis và thiết kế phép kiểm tra để xác minh. Không biến suy đoán thành test requirement cố định.

## 3. Chuyển incident thành testable invariant

Invariant là điều kiện phải luôn đúng bất kể thứ tự request, trạng thái dependency hoặc cách hệ thống được triển khai.

### 3.1. Ví dụ invariant

- Một logical payment operation không được tạo nhiều lần charge chỉ vì client retry.
- Một request không được retry vượt deadline hoặc retry budget đã cấu hình.
- Một 429 có Retry-After phải được xử lý theo policy và không tạo retry storm.
- Một operation UNKNOWN không được tự động gửi lại như operation mới.
- Queue message không được mất hoặc xử lý lặp ngoài semantics đã định.
- Failover không được tạo hai writer cùng hoạt động.
- Một service không được tuyên bố healthy khi telemetry quan trọng stale.
- Một credential đã revoke không được tiếp tục được chấp nhận.

### 3.2. Từ invariant sang assertion

| Invariant | Assertion có thể kiểm tra |
| --- | --- |
| Idempotency | Cùng idempotency key và logical operation chỉ tạo một business effect |
| Retry budget | Tổng attempts không vượt giới hạn theo operation/deadline |
| Retry-After | Request kế tiếp không được gửi trước thời điểm cho phép |
| UNKNOWN safety | Không phát sinh retry mới trước status reconciliation |
| Queue delivery | Message được ack sau khi side effect bền vững; redelivery không tạo duplicate effect |
| Single writer | Tại mọi thời điểm chỉ có một writer được quyền commit |
| Recovery telemetry | Trạng thái thiếu dữ liệu được đánh dấu UNKNOWN, không phải healthy |
| Access revocation | Token/credential bị revoke không thể thực hiện hành động được bảo vệ |

### 3.3. Assertion phải đo outcome

Tránh chỉ assert một hàm nội bộ được gọi đúng số lần nếu invariant thực sự liên quan đến business effect. Có thể kiểm tra cả implementation detail khi cần, nhưng oracle chính nên phản ánh hành vi được bảo vệ.

## 4. Viết test oracle trước khi chọn công cụ

Test oracle là tiêu chí xác định kết quả đúng/sai. Nếu oracle mơ hồ, test có thể pass dù hệ thống vẫn sai.

### 4.1. Oracle cần có

- Input và initial state;
- Fault/condition được đưa vào;
- Expected observable behavior;
- Invariants không được vi phạm;
- Timeout/deadline cho test;
- Cleanup/rollback;
- Evidence cần thu.

### 4.2. Ví dụ oracle cho timeout sau khi provider đã xử lý

**Setup:** Provider simulator ghi nhận operation đã được xử lý, nhưng làm mất response trên đường về client.

**Action:** Client chờ đến timeout và bắt đầu recovery/status lookup.

**Expected:**

- Client không tạo idempotency key mới;
- Status được xác minh bằng cùng logical operation/reference;
- Không tạo thêm business effect;
- Operation giữ UNKNOWN/PENDING cho tới khi có final state;
- Kết quả cuối được lưu và có thể đối soát.

**Fail nếu:** Có charge thứ hai, operation bị đánh dấu thất bại khi chưa có evidence, hoặc retry mới được gửi trước reconciliation.

### 4.3. Không dùng sleep tùy tiện làm oracle

Dùng fake clock, controlled scheduler hoặc explicit synchronization. Test dựa trên sleep dài thường chậm và flaky, nhưng vẫn không chứng minh chính xác thứ tự hoặc thời điểm.

## 5. Chọn đúng tầng kiểm thử

Đặt test ở tầng thấp nhất có thể tái tạo điều kiện và quan sát invariant; bổ sung tầng cao hơn khi lỗi phụ thuộc tương tác giữa các thành phần.

| Tầng test | Phù hợp để kiểm tra | Ví dụ |
| --- | --- | --- |
| Unit | Thuật toán, boundary, state transition | Retry delay, backoff, idempotency state machine |
| Component | Một service với dependency giả lập | Timeout, circuit breaker, queue consumer |
| Contract | Giao kèo request/response/event giữa hai bên | Retry-After, schema, status mapping |
| Integration | Nhiều thành phần thật hoặc gần thật | DB transaction + outbox + consumer |
| End-to-end | User journey qua hệ thống | Payment authorize đến ledger/callback |
| Resilience/chaos | Fault behavior và recovery | Latency injection, packet loss, node failure |
| Operational validation | Alert, dashboard, runbook và recovery gates | Stale telemetry, failover alert, rollback |

### 5.1. Unit test

Dùng khi lỗi nằm trong logic có thể cô lập: tính retry delay, phân loại retriable errors, state transitions hoặc quota accounting.

### 5.2. Component/contract test

Dùng khi service phải tuân theo hành vi dependency: timeout, 429, Retry-After, duplicate response, schema change hoặc callback ordering.

### 5.3. Integration test

Dùng khi invariant phụ thuộc transaction, queue, cache, database, lock, outbox hoặc nhiều worker.

### 5.4. End-to-end test

Chọn một số journey đại diện để xác nhận kết quả người dùng và business state. Không biến toàn bộ test suite thành E2E vì test chậm, khó cô lập và dễ flaky.

### 5.5. Resilience test

Dùng fault injection có kiểm soát để xác minh timeout, partial failure, failover, resource exhaustion và recovery behavior. Xác định blast radius và stop conditions trước khi chạy.

## 6. Xác định phạm vi test từ failure chain

Một incident có thể đi qua nhiều boundary. Test cần bao phủ đúng boundary nơi invariant có thể bị phá vỡ.

~~~mermaid
flowchart LR
    A["Client request"] --> B["API / adapter"]
    B --> C["Retry and timeout policy"]
    C --> D["Network / dependency"]
    D --> E["Provider side effect"]
    E --> F["Response / callback"]
    F --> G["Ledger / business state"]
    G --> H["User-visible outcome"]
    I["Regression tests"] -.-> B
    I -.-> C
    I -.-> E
    I -.-> F
    I -.-> G
    I -.-> H
~~~

### 6.1. Một test có thể không đủ

Unit test xác nhận retry delay có thể pass, nhưng integration test vẫn phát hiện hai worker cùng retry một operation. Cần chọn test theo failure chain thay vì chỉ theo module sở hữu code.

### 6.2. Tránh test trùng lặp không tăng confidence

Nhiều test giống nhau ở cùng một layer làm suite chậm nhưng không mở rộng failure modes. Hãy ghi rõ mỗi test bảo vệ invariant nào và vì sao layer đó cần thiết.

## 7. Negative, boundary và equivalence cases

Incident thường xuất hiện ở điều kiện biên hoặc khi hệ thống nhận input không như mong đợi.

### 7.1. Boundary cases

- Timeout ngay trước/sau deadline;
- Retry budget bằng 0, bằng 1 và đạt giới hạn;
- Quota vừa đủ, vừa vượt;
- Queue capacity đầy;
- Token hết hạn ngay trong request;
- Replication lag sát recovery threshold;
- Payload ở kích thước giới hạn;
- Clock skew gần ngưỡng chấp nhận.

### 7.2. Negative cases

- Thiếu idempotency key;
- Idempotency key không hợp lệ;
- Provider trả response không đúng schema;
- Callback có signature sai;
- Duplicate event;
- Request đến sai region/account;
- Permission bị revoke giữa quy trình;
- Dependency trả lỗi không retriable.

### 7.3. Equivalence classes

Chia input thành nhóm có hành vi tương đương: retriable/non-retriable, transient/permanent, authenticated/unauthenticated, fresh/stale, unique/duplicate. Chọn đại diện cho từng nhóm thay vì chỉ test một input thuận lợi.

## 8. Kiểm thử timeout, retry và retry storm

Timeout và retry thường tương tác với nhau, vì vậy test phải kiểm tra cả client, service và dependency.

### 8.1. Điều kiện cần kiểm tra

- Connect timeout, read timeout và overall deadline;
- Retryable status/error classification;
- Maximum attempts;
- Exponential backoff và jitter;
- Retry-After;
- Per-operation và shared retry budget;
- Cancellation khi caller hết deadline;
- Không retry non-idempotent action nếu chưa có cơ chế bảo vệ;
- Circuit breaker/open-half-open-close transitions.

### 8.2. Test retry budget

Cho dependency timeout liên tục. Xác minh tổng attempts bị giới hạn, không có retry sau deadline và số request không tăng theo số tầng retry nhân với nhau.

### 8.3. Test jitter

Khởi tạo nhiều client với seed có kiểm soát. Xác minh thời điểm retry được phân tán trong khoảng policy, không đồng loạt tại một mốc.

### 8.4. Test Retry-After

Giả lập 429 kèm Retry-After dạng delta hoặc HTTP date. Xác minh client không gửi sớm hơn thời điểm được phép, đồng thời vẫn tôn trọng overall deadline.

### 8.5. Test retry amplification đa tầng

Nếu gateway, adapter và SDK đều retry, tổng số attempts có thể nhân lên. Test ở component/integration layer để xác minh chỉ một layer sở hữu retry hoặc tổng budget được phối hợp rõ.

## 9. Kiểm thử idempotency và operation UNKNOWN

Timeout không chứng minh provider chưa thực hiện side effect. Test cần mô phỏng cả trường hợp provider đã commit nhưng response không tới caller.

### 9.1. Các trường hợp cần có

- Cùng key, cùng payload, gửi lặp;
- Cùng key, payload khác;
- Key hết hạn;
- Hai request đồng thời cùng key;
- Provider commit rồi response timeout;
- Status query trả UNKNOWN;
- Callback đến trước status response;
- Callback duplicate hoặc sai thứ tự;
- Reconciliation hoàn tất sau retry window.

### 9.2. Invariants

- Một logical operation chỉ tạo một business effect;
- Cùng key nhưng payload khác phải bị từ chối hoặc xử lý theo contract;
- UNKNOWN không bị đổi thành FAILED chỉ vì timeout;
- Retry không tạo operation mới;
- Callback duplicate không tạo side effect lặp;
- Reconciliation ghi lại final state có audit.

### 9.3. Test concurrency

Chạy song song nhiều request cùng idempotency key và đồng bộ bằng barrier. Xác minh chỉ một execution tạo side effect; các request khác nhận cùng result hoặc trạng thái đang xử lý theo contract.

## 10. Kiểm thử callback, event ordering và queue

Incident có thể xuất hiện khi event đến trễ, lặp, sai thứ tự hoặc consumer crash giữa side effect và acknowledgement.

### 10.1. Test cases

- Duplicate delivery;
- Out-of-order callback;
- Delayed callback;
- Invalid signature;
- Consumer crash trước commit;
- Consumer crash sau commit nhưng trước ack;
- Poison message;
- DLQ redrive;
- Expired message;
- Partition rebalance;
- Visibility timeout hoặc lease expiry.

### 10.2. Invariants

- Consumer xử lý idempotent;
- Ack chỉ sau khi side effect bền vững;
- Event cũ không ghi đè state mới hơn;
- Message không mất khi retry/redelivery;
- DLQ có owner và replay policy;
- Ordering guarantee được tôn trọng ở đúng key/partition.

### 10.3. Test queue drain

Tạo backlog với nhiều loại message: valid, expired, duplicate và poison. Xác minh drain rate có giới hạn, không vượt downstream capacity, không bỏ qua expiry và không tạo thêm lỗi.

## 11. Kiểm thử concurrency, race condition và locking

Race condition thường khó tái hiện bằng test tuần tự.

### 11.1. Dùng synchronization rõ

Sử dụng barrier, latch, controlled scheduler hoặc test hook để buộc hai execution đi vào vùng cạnh tranh cùng lúc. Tránh dựa vào sleep để hy vọng race xuất hiện.

### 11.2. Các kịch bản

- Hai worker cùng claim một job;
- Hai request cùng cập nhật inventory;
- Lock lease hết hạn khi worker vẫn đang xử lý;
- Leader failover trong lúc transaction đang commit;
- Duplicate event tới hai consumer;
- Cache invalidation chạy đồng thời với read/write.

### 11.3. Invariants

- Không vượt invariant business (ví dụ inventory không âm);
- Một lease không cho phép hai owner hợp lệ cùng commit;
- Transaction có conflict được retry có kiểm soát;
- State transition không bị lùi về phiên bản cũ;
- Lock timeout không tạo execution trùng không được bảo vệ.

## 12. Kiểm thử failover, recovery và split brain

Failover không chỉ là chuyển traffic thành công. Nó cần bảo vệ consistency, ownership và khả năng quay lui.

### 12.1. Kịch bản

- Primary mất kết nối;
- Secondary có replication lag;
- Failover xảy ra khi request đang in-flight;
- Hai node cùng nghĩ mình là leader;
- DNS/connection cache giữ endpoint cũ;
- Client reconnect đồng loạt;
- Failback khi primary cũ trở lại.

### 12.2. Invariants

- Single-writer hoặc fencing token được bảo đảm;
- Không mất acknowledged writes theo durability contract;
- Client biết endpoint/leader hiện hành;
- In-flight operations có trạng thái được xác định hoặc reconciliation path;
- Failback không ghi đè dữ liệu mới;
- Recovery không tạo connection/retry storm.

### 12.3. Test fencing

Mô phỏng leader cũ tiếp tục hoạt động sau khi lease hết hạn. Xác minh write từ leader cũ bị từ chối bởi fencing token hoặc cơ chế tương đương.

## 13. Kiểm thử capacity, rate limit và load shedding

Incident có thể phát sinh khi traffic tăng, quota giảm hoặc một dependency chậm làm tài nguyên bị giữ lâu hơn.

### 13.1. Test cần bao gồm

- Traffic burst;
- Sustained load;
- Hot tenant/partition;
- Downstream quota thấp;
- Connection pool exhaustion;
- Thread/worker saturation;
- Queue growth;
- Load shedding;
- Admission control;
- Recovery ramp sau khi dependency trở lại.

### 13.2. Invariants

- Resource usage có giới hạn;
- Một tenant không làm cạn toàn bộ capacity nếu có isolation policy;
- Load shedding ưu tiên đúng class/operation;
- Backpressure lan truyền có kiểm soát;
- Recovery ramp không vượt downstream headroom;
- Latency và queue age có guardrails.

### 13.3. Không chỉ đo throughput cực đại

Đo cả latency tail, error rate, queue age, fairness, resource saturation và business completion. Throughput cao nhưng tạo duplicate hoặc bỏ message không phải kết quả tốt.

## 14. Kiểm thử data integrity và schema evolution

Incident có thể làm dữ liệu sai dù API trả success.

### 14.1. Các điều kiện cần kiểm tra

- Transaction commit/rollback;
- Dual-write và outbox consistency;
- Duplicate records;
- Partial writes;
- Schema backward/forward compatibility;
- Migration interrupted/resumed;
- Replay/reconciliation;
- Read replica lag;
- Event ordering;
- Precision/rounding/timezone.

### 14.2. Invariants

- Ledger balances theo business rule;
- Mỗi logical operation có final state hợp lệ;
- Outbox event không mất khi transaction commit;
- Consumer replay không tạo duplicate business effect;
- Schema cũ/mới tương thích trong rollout window;
- Migration có thể resume hoặc rollback theo kế hoạch.

### 14.3. Test migration interrupted

Dừng migration tại các checkpoint an toàn, khởi động lại và xác minh migration idempotent, dữ liệu không mất và application version tương thích.

## 15. Kiểm thử security và access regression

Fix incident có thể vô tình mở quyền hoặc làm yếu control để khôi phục nhanh.

### 15.1. Test cases

- Revoked credential;
- Expired token;
- Wrong tenant/account;
- Invalid signature;
- Replay request;
- Privilege escalation;
- Secret rotation overlap;
- Emergency access expiry;
- Audit event missing.

### 15.2. Invariants

- Least privilege vẫn được giữ;
- Revoked credentials bị từ chối;
- Tenant isolation không bị phá;
- Emergency access có expiry và audit;
- Redaction không làm lộ secret/PII;
- Recovery bypass không trở thành permanent bypass.

## 16. Kiểm thử monitoring và alerting cho điều kiện incident

Nếu incident từng không được phát hiện vì metric hoặc alert thiếu, test hồi quy cần kiểm tra cả pipeline quan sát.

### 16.1. Kiểm thử alert logic

- Metric threshold và duration;
- Minimum sample/denominator;
- Cohort/region segmentation;
- Missing/stale telemetry;
- Alert deduplication/grouping;
- Recovery/clear conditions;
- Notification routing và escalation.

### 16.2. Test stale telemetry

Ngừng cập nhật metric trong test environment. Xác minh dashboard/alert biểu diễn UNKNOWN hoặc telemetry unavailable, không chuyển thành zero errors/healthy.

### 16.3. Test alert end-to-end

Phát signal test qua pipeline để xác minh alert được tạo, route đúng owner, chứa context cần thiết và có runbook link hợp lệ. Không gửi test page vào on-call production nếu chưa được phê duyệt.

## 17. Fixture, test data và môi trường tái lập

Test hồi quy phải tái hiện điều kiện mà không phụ thuộc dữ liệu production thật.

### 17.1. Fixture cần có

- Initial state rõ;
- Input có version;
- Dependency behavior giả lập;
- Clock/timezone;
- Random seed nếu có randomness;
- Concurrency schedule;
- Expected output;
- Cleanup;
- Evidence reference.

### 17.2. Test data

- Dùng synthetic hoặc sanitized data;
- Không đưa PII, payment data hoặc secrets vào repository;
- Tạo data theo factory có thể tái lập;
- Xóa/cleanup fixture sau test;
- Tách test tenant/account khỏi production;
- Kiểm soát retention và quyền truy cập artifacts.

### 17.3. Contract simulator

Provider simulator nên hỗ trợ các trạng thái cần test: success, timeout-before-commit, commit-then-drop-response, 429, 5xx, delayed callback, duplicate callback, malformed response và status UNKNOWN. Simulator cần thể hiện contract thực tế, không chỉ mock một response thuận tiện.

## 18. Kiểm soát thời gian, randomness và scheduling

Nhiều regression test flaky vì phụ thuộc timing.

### 18.1. Fake clock

Inject clock abstraction để kiểm tra expiry, deadline, token TTL, Retry-After và backoff. Test có thể tiến thời gian có kiểm soát thay vì chờ thật.

### 18.2. Seeded randomness

Dùng seed cố định để tái lập jitter hoặc randomized test. Có thể chạy thêm nhiều seed trong nightly/property tests để tăng khả năng tìm lỗi.

### 18.3. Controlled scheduling

Dùng barrier/latch để tái tạo race và event ordering. Ghi lại schedule khi test thất bại để có thể replay.

### 18.4. Không làm test phụ thuộc wall clock không cần thiết

Nếu cần kiểm tra timestamp, dùng clock giả lập và timezone xác định. Tránh giả định giờ máy chạy CI hoặc thứ tự test.

## 19. Fault injection an toàn

Fault injection giúp xác minh hệ thống khi dependency hỏng, nhưng phải có containment.

### 19.1. Các loại fault

- Latency/delay;
- Timeout;
- Connection reset;
- Packet loss;
- DNS failure;
- HTTP 429/5xx;
- Partial response;
- Duplicate/out-of-order event;
- Process crash;
- Disk/CPU/memory pressure;
- Clock skew.

### 19.2. Guardrails

- Chỉ chạy trong environment và scope được duyệt;
- Có test account/tenant riêng;
- Giới hạn blast radius và thời lượng;
- Có kill switch;
- Có stop conditions;
- Có người giám sát;
- Không dùng production customer data;
- Không tạo side effect thật ở payment/booking;
- Có cleanup và recovery plan.

### 19.3. Production game day

Chỉ thực hiện theo quy trình game day/chaos được phê duyệt, có communication, rollback và abort criteria. Không biến một regression test thành fault injection production ngoài kế hoạch.

## 20. Flaky tests và false confidence

Một test không ổn định làm giảm niềm tin vào CI và khiến đội quen với việc retry cho tới khi pass.

### 20.1. Nguyên nhân phổ biến

- Sleep cố định;
- Shared mutable test data;
- Order-dependent tests;
- Race không được đồng bộ;
- Dependency bên ngoài không ổn định;
- Clock/timezone khác nhau;
- Resource contention trên CI;
- Cleanup không hoàn tất;
- Randomness không seed.

### 20.2. Cách xử lý

1. Thu thập failure artifacts;
2. Xác định test có nondeterministic hay product bug;
3. Reproduce với seed/schedule/input cố định;
4. Sửa nguyên nhân, không chỉ tăng timeout;
5. Tách external dependency hoặc dùng contract simulator;
6. Chỉ quarantine khi có owner và deadline;
7. Không bỏ qua test critical vô thời hạn.

### 20.3. Phân biệt flaky với intermittent product bug

Nếu test thất bại theo một interleaving hiếm nhưng hợp lệ, đó có thể là product bug. Không gắn nhãn flaky trước khi điều tra. Lưu schedule, logs và state snapshot để phân tích.

## 21. Đặt regression test vào CI/CD

Không phải test nào cũng chạy ở mọi commit. Chọn tầng và tần suất theo chi phí, độ tin cậy và rủi ro.

| Giai đoạn | Test phù hợp | Quyết định |
| --- | --- | --- |
| Pre-commit/local | Unit, fast component | Feedback nhanh |
| Pull request | Unit, component, contract, focused integration | Chặn merge nếu critical invariant fail |
| Build pipeline | Integration, migration, API compatibility | Chặn artifact không đạt |
| Pre-deploy | Smoke, deployment config, readiness | Chặn rollout nếu preconditions fail |
| Canary/staged rollout | SLI, synthetic, data integrity, guardrails | Pause/rollback theo policy |
| Post-deploy | Critical journey, alert routing, recovery checks | Xác minh production release |
| Nightly/periodic | Resilience, concurrency, broad E2E, property tests | Tạo action khi regression |

### 21.1. Test hồi quy critical nên chạy sớm

Test bảo vệ idempotency, data integrity hoặc authorization nên chạy ở PR/build stage phù hợp để lỗi không đi sâu vào rollout.

### 21.2. Canary không thay test

Canary quan sát hành vi production ở scope nhỏ. Nó không thay thế unit/contract/integration tests, đặc biệt với các tình huống hiếm như duplicate callback hoặc split brain.

### 21.3. Release gate cần có owner

Định nghĩa test nào là blocking, ai có quyền override, evidence cần lưu và cách xử lý khi test infrastructure lỗi. Override phải có lý do, expiry và audit.

## 22. Ưu tiên test theo rủi ro

Không thể test mọi permutation. Ưu tiên theo impact và khả năng tái diễn.

### 22.1. Tiêu chí ưu tiên

- Severity/customer impact của incident;
- Data loss/duplicate/security risk;
- Tần suất condition;
- Blast radius;
- Khả năng phát hiện bằng test;
- Chi phí test và độ ổn định;
- Mức độ thay đổi của component;
- Có workaround/guardrail khác hay không.

### 22.2. Ma trận ưu tiên minh họa

| Mức | Điều kiện | Kỳ vọng test |
| --- | --- | --- |
| Critical | Data corruption, duplicate charge, privilege escalation, split brain | Blocking regression test ở layer phù hợp |
| High | Retry storm, failover failure, queue loss, tenant isolation | Blocking hoặc release-gated test |
| Medium | Degraded performance, stale dashboard, delayed callback | CI/periodic test và alert validation |
| Low | Formatting, non-critical display issue | Test theo component/UI impact |

Mức ưu tiên thực tế phải theo risk policy của tổ chức.

## 23. Từ postmortem thành regression test

~~~mermaid
flowchart TD
    A["Incident / postmortem evidence"] --> B["Identify failure condition and invariant"]
    B --> C["Choose observable test oracle"]
    C --> D["Select test layer and fixture"]
    D --> E["Reproduce failure before fix"]
    E --> F["Implement fix and regression test"]
    F --> G["Run focused and full relevant suites"]
    G --> H{"Test stable and detects regression?"}
    H -->|"No"| D
    H -->|"Yes"| I["Add CI gate, owner and documentation"]
    I --> J["Monitor production and review test effectiveness"]
~~~

### 23.1. Bước 1 — Viết điều kiện gây sự cố

Mô tả trigger, initial state, sequence, dependency behavior và failure outcome. Dùng evidence có thể chia sẻ; redaction dữ liệu nhạy cảm.

### 23.2. Bước 2 — Viết invariant

Chuyển từ câu “không được xảy ra nữa” thành điều có thể kiểm tra, ví dụ “cùng logical operation không tạo hơn một charge”.

### 23.3. Bước 3 — Chọn layer và oracle

Chọn layer nhỏ nhất tái tạo đủ failure mode. Nếu invariant phụ thuộc nhiều service, bổ sung integration hoặc E2E test đại diện.

### 23.4. Bước 4 — Chứng minh test phát hiện lỗi

Chạy test với code/config cũ hoặc fault setup để xác nhận test fail đúng lý do. Sau fix, test pass. Nếu test luôn pass cả trước lẫn sau, nó chưa chứng minh regression.

### 23.5. Bước 5 — Tích hợp và duy trì

Đưa test vào pipeline phù hợp, chỉ định owner, lưu evidence, liên kết incident/postmortem và xác định khi nào review lại.

## 24. Mẫu mô tả regression test

~~~text
REGRESSION TEST ID:
<stable-id>

INCIDENT / POSTMORTEM:
<incident reference>

SERVICE / COMPONENT / VERSION:
<scope>

FAILURE CONDITION:
<trigger, initial state, sequence, dependency behavior>

FAILURE MODE:
<observable incorrect behavior>

INVARIANT:
<behavior that must always hold>

TEST LAYER:
<unit / component / contract / integration / E2E / resilience>

FIXTURE:
<data, dependency simulator, clock, seed, schedule>

ACTION:
<steps to reproduce>

ORACLE / ASSERTIONS:
<expected outcome, limits, side effects that must not occur>

NEGATIVE / BOUNDARY CASES:
<cases>

EVIDENCE:
<logs/metrics/state snapshots, sanitized>

CI STAGE:
<where it runs and blocking policy>

OWNER:
<role/team>

LAST VERIFIED:
<date/build/environment>

REVIEW TRIGGER:
<architecture/config/contract change>
~~~

## 25. Ví dụ BDD cho timeout sau provider commit

~~~gherkin
Feature: Preserve one business effect when a provider response is lost

  Scenario: Provider commits but client times out
    Given a logical payment operation with idempotency key K
    And the provider records the operation successfully
    And the provider response is dropped before reaching the client
    When the client deadline expires
    And the recovery flow checks the operation using the same reference
    Then no new logical payment operation is created
    And no second charge is recorded
    And the operation remains pending or unknown until its final state is verified
    And the final provider state is reconciled to the internal ledger
~~~

BDD là cách mô tả hành vi; test runner và simulator cần triển khai đúng contract thực tế.

## 26. Ví dụ YAML cho regression test catalog

~~~yaml
regression_test:
  id: REG-PAY-UNKNOWN-001
  title: Provider commit followed by response timeout
  incident_reference: "<sanitized-incident-id>"
  service: payment-adapter
  component: authorization
  risk: critical
  failure_condition:
    trigger: provider-response-timeout
    provider_side_effect: committed
    client_observation: timeout
    retry_behavior: recovery-status-query
  invariant:
    - one-business-effect-per-logical-operation
    - same-idempotency-key-on-retry
    - unknown-state-is-not-final-failure
  test:
    layer: integration
    fixture: provider-simulator-commit-then-drop
    clock: fake
    concurrency: controlled
    assertions:
      - no-second-charge
      - no-new-logical-operation
      - final-state-reconciled
  pipeline:
    stage: pull-request
    blocking: true
  ownership:
    team: payments
    reviewer: service-owner
  evidence:
    artifacts:
      - sanitized-state-transition-log
      - ledger-assertion
~~~

Các field chỉ là ví dụ thiết kế; dùng schema và naming convention của repository thực tế.

## 27. Case study A — Retry storm do timeout và thiếu jitter

### 27.1. Incident condition

Provider latency tăng vượt read timeout. Nhiều client retry theo cùng backoff cố định; gateway và adapter cùng retry nên số attempts tăng mạnh.

### 27.2. Regression tests

- Unit: exponential backoff và jitter nằm trong policy bounds;
- Unit: không retry non-retriable status;
- Component: deadline hết thì cancel request;
- Contract: 429/Retry-After được xử lý đúng;
- Integration: retry budget được chia sẻ qua các layer;
- Load/resilience: traffic burst không làm attempts tăng không giới hạn.

### 27.3. Oracle

- Attempts không vượt budget;
- Retry không bắt đầu sau deadline;
- Request times được phân tán;
- Circuit breaker và load shedding giữ guardrails;
- Logical completion không bị nhầm với attempt success.

## 28. Case study B — Duplicate payment do UNKNOWN

### 28.1. Incident condition

Provider đã charge nhưng response timeout. Client tạo idempotency key mới khi người dùng thử lại; hệ thống ghi hai charge cho cùng một logical purchase.

### 28.2. Regression tests

- Provider commit rồi drop response;
- Hai request cùng key chạy đồng thời;
- Retry cùng key nhưng payload khác;
- Callback đến trước status query;
- Status query tạm thời UNKNOWN;
- Reconciliation sau thời gian chờ.

### 28.3. Oracle

Một logical purchase chỉ có một charge; UNKNOWN giữ nguyên cho tới khi final state được xác minh; retry không tạo operation mới.

## 29. Case study C — Queue consumer ack trước khi commit

### 29.1. Incident condition

Consumer ack message trước khi transaction commit. Process crash khiến message bị mất khỏi queue nhưng business side effect chưa được lưu.

### 29.2. Regression tests

- Crash trước commit;
- Crash sau commit trước ack;
- Redelivery;
- Duplicate event;
- DLQ redrive.

### 29.3. Oracle

Message chỉ được ack sau khi side effect bền vững; redelivery không tạo duplicate effect; poison message có route và owner.

## 30. Case study D — Failover tạo hai writer

### 30.1. Incident condition

Network partition khiến primary cũ vẫn nhận write trong khi secondary được promote. Hai node cùng chấp nhận commit.

### 30.2. Regression tests

- Leader cũ tiếp tục write sau lease expiry;
- Fencing token cũ bị từ chối;
- Client reconnect trong failover;
- Failback khi primary cũ trở lại;
- Replication lag vượt gate.

### 30.3. Oracle

Chỉ một writer hợp lệ có thể commit; acknowledged writes được bảo vệ theo durability contract; failback không ghi đè dữ liệu mới.

## 31. Case study E — Alert healthy khi telemetry stale

### 31.1. Incident condition

Metric pipeline ngừng cập nhật nhưng dashboard giữ giá trị cuối cùng. Alert evaluation coi không có error mới là healthy.

### 31.2. Regression tests

- Ngừng ingest metric;
- Gửi timestamp cũ;
- Mất một partition/cohort;
- Clock skew;
- Recovery sau khi pipeline trở lại.

### 31.3. Oracle

Telemetry vượt freshness threshold được đánh dấu stale/UNKNOWN; dashboard không hiển thị healthy; alert route tới observability owner.

## 32. Case study F — Credential rotation làm gián đoạn dependency

### 32.1. Incident condition

Credential cũ bị revoke trước khi mọi workload nhận credential mới. Một nhóm instance liên tục bị 401 và retry làm tăng load.

### 32.2. Regression tests

- Rotation overlap;
- Credential mới chưa propagate;
- Credential cũ đã revoke;
- Cache refresh;
- Restart một phần fleet;
- Rollback/expiry behavior.

### 32.3. Oracle

Không workload nào tiếp tục dùng credential đã revoke sau grace period; lỗi auth không bị retry vô hạn; rotation có thể xác minh và audit.

## 33. Test ownership và test debt

Test hồi quy cũng là một tài sản cần quản lý.

### 33.1. Mỗi test cần owner

Ghi team/cá nhân chịu trách nhiệm sửa fixture, cập nhật contract, điều tra flaky failure và review khi service đổi.

### 33.2. Review khi có thay đổi

- Architecture/dependency change;
- API/schema/SDK version;
- Retry/timeout/quota config;
- Data model/migration;
- Security/access policy;
- SLO/alert/recovery gate;
- Test framework/simulator.

### 33.3. Test debt

Theo dõi test disabled/quarantined, flaky, quá chậm, fixture cũ, contract drift và tests không còn bảo vệ invariant. Mỗi quarantine cần owner, lý do, expiry/review date và risk acceptance.

## 34. Đo hiệu quả regression testing

Không chỉ đếm số test.

### 34.1. Chỉ số hữu ích

- Incident-causing conditions được ánh xạ thành test;
- Critical invariants có test ở layer phù hợp;
- Regression escape rate;
- Defect detection stage;
- Flaky rate và rerun rate;
- Mean time to diagnose test failures;
- Test suite duration;
- Quarantined/disabled test age;
- Test maintenance lead time;
- Post-incident actions hoàn tất và retested.

### 34.2. Mutation testing

Có thể cố ý thay đổi logic nhỏ (ví dụ bỏ idempotency check hoặc bỏ giới hạn retry) trong môi trường kiểm thử để xem test có phát hiện không. Mutation testing giúp đánh giá test có nhạy với lỗi mục tiêu hay không.

### 34.3. Coverage không phải bằng chứng đầy đủ

Line/branch coverage cao không chứng minh failure condition đã được tái tạo. Ưu tiên condition coverage, invariant coverage và khả năng phát hiện mutation liên quan.

## 35. An toàn dữ liệu và quyền trong regression suite

- Không dùng production secrets trong CI;
- Không commit raw incident logs có PII/payment data;
- Sanitize fixtures và test artifacts;
- Dùng test accounts/tenants riêng;
- Giới hạn quyền của test service accounts;
- Không gọi provider thật có thể tạo charge/booking;
- Mock/simulator phải kiểm tra contract và được cập nhật;
- Lưu artifacts theo retention policy;
- Không để test tạo traffic hoặc alert tới khách hàng/on-call thật.

Nếu cần production verification, dùng synthetic transactions đã được thiết kế, phê duyệt, giới hạn side effect và có cơ chế cleanup/reconciliation.

## 36. Diễn tập chuyển postmortem thành regression test

### 36.1. Mục tiêu

Người học có thể:

1. Đọc incident timeline và tìm failure conditions;
2. Tách trigger, amplifier, latent condition và detection gap;
3. Viết invariant;
4. Chọn test oracle và layer;
5. Tạo fixture tái lập;
6. Chứng minh test fail trước fix/pass sau fix;
7. Đưa test vào CI gate;
8. Chỉ định owner và review trigger.

### 36.2. Kịch bản tabletop 45 phút

| Mốc | Inject | Kỳ vọng |
| --- | --- | --- |
| 00:00 | Provider timeout sau khi đã xử lý request | Nhận diện UNKNOWN/idempotency risk |
| 00:05 | Client và adapter cùng retry | Xác định retry amplification |
| 00:10 | Callback duplicate và đến trễ | Viết event/idempotency invariant |
| 00:15 | Một test hiện tại chỉ kiểm tra HTTP 200 | Chỉ ra coverage gap |
| 00:20 | CI test flaky do sleep | Đề xuất fake clock/synchronization |
| 00:25 | Regression test pass cả trước và sau fix | Kiểm tra oracle và failure reproduction |
| 00:30 | Fault injection đề xuất chạy production | Đặt containment/approval/abort criteria |
| 00:35 | Test critical bị quarantine lâu ngày | Chỉ định owner/expiry/risk acceptance |
| 00:40 | Release sắp triển khai | Chọn gate và evidence cần có |

### 36.3. Tiêu chí PASS

- Test bắt nguồn từ incident evidence;
- Invariant có thể kiểm tra;
- Oracle quan sát được outcome;
- Layer phù hợp failure chain;
- Fixture deterministic;
- Test fail trước fix và pass sau fix;
- CI placement và blocking policy rõ;
- Owner, evidence và review trigger đầy đủ.

## 37. Checklist nghiệm thu regression test cho điều kiện gây sự cố

- [ ] Có incident/postmortem reference và failure condition cụ thể.
- [ ] Trigger, failure mode, amplifiers, latent conditions và detection gaps được phân biệt.
- [ ] Test bảo vệ một invariant hoặc hành vi quan sát được.
- [ ] Oracle mô tả expected outcome và điều kiện fail rõ ràng.
- [ ] Test tái tạo được điều kiện trước khi fix.
- [ ] Test fail trước fix và pass sau fix vì đúng lý do.
- [ ] Layer test phù hợp failure chain và chi phí bảo trì.
- [ ] Có negative, boundary và concurrency cases khi liên quan.
- [ ] Timeout/retry/deadline/budget/jitter/Retry-After được kiểm tra.
- [ ] Idempotency, UNKNOWN và partial side effect được kiểm tra.
- [ ] Callback duplicate/order, queue ack/redelivery/DLQ được kiểm tra.
- [ ] Failover, fencing, split brain và failback được kiểm tra khi liên quan.
- [ ] Capacity, quota, load shedding và recovery ramp có guardrails.
- [ ] Data integrity, migration, replay và reconciliation được kiểm tra.
- [ ] Security/access revocation/tenant isolation được bảo vệ.
- [ ] Monitoring freshness, missing data và alert routing được kiểm tra.
- [ ] Fixture, clock, randomness và scheduling có thể tái lập.
- [ ] Fault injection có scope, approval, kill switch và stop conditions.
- [ ] Test không dùng secrets/PII/production side effects trái phép.
- [ ] Flaky test có owner, evidence và deadline xử lý.
- [ ] CI stage, blocking policy và override audit rõ ràng.
- [ ] Có owner, review trigger và last verified evidence.
- [ ] Metrics đo khả năng phát hiện regression, không chỉ số lượng test/line coverage.
- [ ] Postmortem action có test/guardrail tương ứng và được retest.

**Ghi nhớ:** Bổ sung regression test nghĩa là biến điều kiện đã làm hệ thống thất bại thành một invariant có thể kiểm tra. Bắt đầu từ incident evidence, mô tả failure chain, viết oracle, chọn đúng layer và tái tạo được lỗi trước bản sửa. Bao phủ cả timeout, retry, UNKNOWN, concurrency, queue, failover, data, security và observability khi chúng liên quan. Làm test deterministic, có owner, đặt vào CI phù hợp và duy trì theo thay đổi của service. Một test chỉ có giá trị phòng ngừa khi nó thực sự phát hiện được hành vi sai mà incident đã phơi bày.
