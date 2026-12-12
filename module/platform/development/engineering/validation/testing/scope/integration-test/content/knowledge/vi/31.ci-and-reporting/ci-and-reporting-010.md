# Thiết lập quality gate theo kết quả và rủi ro đã xác định

## 1. Vì sao một integration-test suite xanh chưa đủ để hợp nhất hoặc phát hành?

Một dịch vụ Spring Boot có API đặt hàng, PostgreSQL, Kafka, Redis và một cổng thanh toán giả lập. CI báo:

~~~text
Executed 210 tests
Passed 208
Failed 1: PaymentIdempotencyIT.mustNotDoubleCharge
Skipped 1: InventoryReservationIT.preventOversell
Pass rate among executed: over 99%
~~~

Có nên cho merge vì tỷ lệ pass trên 99%? **Không.** Một lỗi double charge hoặc một bài kiểm tra no-oversell bị bỏ qua có thể nghiêm trọng hơn hàng trăm tests ít quan trọng đạt kết quả tốt. Ngược lại, một metadata log formatting lỗi trong suite nightly không nhất thiết phải chặn mọi phát hành trong mọi trường hợp nếu đã có đánh giá rủi ro, owner và đường xử lý ngoại lệ hợp lệ từ trước.

**Quality gate** là một **quyết định dựa trên chính sách và bằng chứng** về việc có cho thay đổi đi qua ranh giới tiếp theo (merge, deploy, promote, release) hay không. Gate phải trả lời được:

- Các rủi ro và **bất biến nghiệp vụ** nào bắt buộc được bảo vệ?
- Các kiểm thử tương ứng đã **thực sự được discover, chạy và kết thúc** chưa?
- Kết quả có phải `PASSED`, `FAILED`, `SKIPPED`, `ERRORED`, `CANCELLED` hay chưa có bằng chứng?
- Báo cáo có đúng commit SHA, môi trường và phiên bản policy không?
- Với độ nghiêm trọng đã thống nhất, kết quả hiện tại là **PASS**, **BLOCK** hay **REVIEW REQUIRED**?
- Có ngoại lệ nào được phê duyệt, giới hạn phạm vi, có ngày hết hạn và ghi audit trail?

Bài này thuộc chương **CI và báo cáo** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`: học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

### Kết quả học tập

Sau khi học, bạn có thể:

1. Chuyển yêu cầu nghiệp vụ thành bảng `risk → invariant → test → evidence → gate rule`.
2. Phân loại lỗi chức năng, lỗi hạ tầng, lỗi test discovery, timeout, skip và flaky rerun.
3. Xây gate theo PR, merge queue, push `main`, staging và release.
4. Không để tỷ lệ pass trung bình che lỗi critical hoặc `0 tests executed` biến thành green giả.
5. Tổng hợp kết quả nhiều module/shard theo nguyên tắc fail-closed.
6. Gắn run ID, SHA, test/environment provenance và policy version vào decision.
7. Đưa waiver/quarantine vào quy trình phê duyệt có owner, scope, expiry và audit.
8. Tích hợp JUnit XML, Maven Failsafe, Gradle, Testcontainers và CI jobs.
9. Kiểm tra chính bộ gate bằng các trường hợp missing report, canceled, skipped, critical fail.
10. Theo dõi selection misses, flaky rate, CI cost và sự suy giảm độ tin cậy của gate.

## 2. Gate khác trigger, selector, runner và reporter

~~~mermaid
flowchart TD
    A[PR or release candidate] --> B[Risk classification]
    B --> C[Select required integration evidence]
    C --> D[JUnit Spring Testcontainers execution]
    D --> E[Collect reports job outcomes and artifacts]
    E --> F[Validate completeness and provenance]
    F --> G[Apply versioned risk policy]
    G --> H{Decision}
    H -->|PASS| I[Allow next stage]
    H -->|BLOCK| J[Stop merge or deployment]
    H -->|REVIEW| K[Authorized exception review]
    J --> L[Diagnose and remediate]
    K --> M[Approve scoped exception or block]
~~~

| Thành phần | Trách nhiệm | Không tự chứng minh |
| --- | --- | --- |
| Event/trigger | Chạy khi PR/push/schedule/manual | Test đúng đã được chọn |
| Risk selector | Chọn lanes theo thay đổi/risks | JUnit discover classes thật |
| Runner | Gọi Maven/Gradle/Testcontainers | Reports đầy đủ và đúng SHA |
| Reporter | Ghi XML, logs, results | Không có missing shard |
| Policy evaluator | So kết quả với risk contract | Không tự sửa lỗi application |
| Required check | Trả kết luận cho branch protection | Không thay human release approval |
| Human reviewer | Xử lý ngoại lệ cho phép | Không hợp pháp hóa mọi safety violation |

Một lệnh `mvn verify` exit 0 chỉ là **một tín hiệu**. Nếu `-DskipITs` đang bật, build vẫn có thể xanh mà không chạy integration tests. Nếu report bị thiếu từ một shard hỏng, aggregator không được chỉ tổng kết những XML còn lại.

### 2.1. Đơn vị mà gate đang quyết định

- **PR gate:** PR merge ref/head SHA tương ứng.
- **Merge queue gate:** merge group SHA có thể chứa nhiều PR.
- **Main health gate:** commit đã được hợp nhất.
- **Deployment gate:** artifact digest/image và target configuration.
- **Release gate:** version artifact, migrations, dependencies và environment cụ thể.

Không lấy report của SHA A rồi cho image build từ SHA B đi qua. Định danh tối thiểu: repository, ref, commit SHA, artifact digest nếu cần, policy version, execution environment.

### 2.2. Test outcome và gate decision phải riêng

Một test `FAILED` thì test outcome vẫn là `FAILED` ngay cả nếu policy cho phép exception tạm thời. Một waiver không được sửa JUnit XML thành PASSED. Gate decision là kết quả **diễn giải evidence theo policy đã duyệt**.

### 2.3. Không lỗi không đồng nghĩa có đủ chứng cứ

Nếu security IT chưa chạy do selector, ta có **missing evidence**, không phải bằng chứng cross-tenant authorization đúng. Nếu Docker daemon chết, cả suite không chạy: hạ tầng không cung cấp bằng chứng, không được báo business correctness.

## 3. Xác định rủi ro trước khi đặt gate thresholds

Một rủi ro có thể được đánh giá theo:

- **Tác động:** mất tiền, hỏng dữ liệu, lộ PII, gián đoạn, compliance.
- **Khả năng xuất hiện:** mức độ phức tạp và điều kiện kích hoạt.
- **Mức tiếp xúc:** bao nhiêu tenants/requests/regions bị ảnh hưởng.
- **Khả năng phát hiện/khôi phục:** có phát hiện kịp, rollback/compensate được không?
- **Độ tin cậy bằng chứng:** oracle có mạnh, boundary có thật, test có chạy đúng config không?

Công thức thô `riskScore=impact×likelihood` hỗ trợ ưu tiên nhưng **không thể thay quy tắc chặn các safety violations**. Một lỗi double-charge, oversell nghiêm trọng hoặc cross-tenant data leak có thể phải BLOCK bất kể số tests pass và điểm likelihood thấp.

### 3.1. Risk register cho integration testing

| Risk ID | Rủi ro | Chủ sở hữu | Bằng chứng chính |
| --- | --- | --- | --- |
| R-PAY-001 | Thu tiền lặp sau timeout | Payments | Provider ledger + idempotency |
| R-SEC-001 | Cross-tenant access/write | Security | Protected API + no DB side effect |
| R-ORD-001 | Order commit mà không có outbox | Orders | Transaction both-or-neither |
| R-MSG-001 | Kafka event bị replay tạo effect trùng | Messaging | Consumer ledger + DB effects |
| R-INV-001 | Oversell khi concurrent checkout | Inventory | Stock/reservation invariants |
| R-MIG-001 | Flyway migration phá dữ liệu cũ | Platform | Real PostgreSQL migration |
| R-CACHE-001 | Redis projection không hội tụ | Orders | DB version + read API |
| R-JOB-001 | Background job không tới terminal | Platform | Job state/retry/lease ledger |

Các mã và owners là ví dụ học tập, không phải danh mục chính thức của dự án. Risk register phải được stakeholder xác nhận, versioned và review khi architecture/domain đổi.

### 3.2. Ví dụ policy rút gọn

~~~yaml
risks:
  - id: R-PAY-001
    severity: critical
    owner: payments
    invariant: one successful charge per intent
    requiredLogicalTests: [payment-idempotency-it]
    releaseDecisionOnFailure: BLOCK

  - id: R-CACHE-001
    severity: medium
    owner: order-platform
    invariant: read projection converges to committed version
    requiredLogicalTests: [order-projection-it]
    reviewEligible: true
~~~

Đây là policy schema **minh họa**, không phải syntax GitHub Actions. Không tự đặt `reviewEligible=true` chỉ vì test fail; quy tắc phải được đồng thuận trước.

### 3.3. Rủi ro thuộc về domain, không thuộc về thời gian chạy test

Một `PaymentIdempotencyIT` mất 20 giây vẫn có thể bảo vệ rủi ro cao hơn 100 unit tests rất nhanh. Một test Kafka nặng chỉ kiểm logging metadata có thể phù hợp lane không chặn. Chọn dựa trên business invariant và contract, không chỉ fast/slow.

## 4. Coverage contract: liên kết rủi ro, bất biến và oracle

| Risk | Invariant | Logical test | Ranh giới thật | Oracle |
| --- | --- | --- | --- | --- |
| R-PAY-001 | Mỗi intent charge tối đa một lần | `payment-idempotency-it` | API → HTTP simulator → ledger | successfulCharges = 1 |
| R-SEC-001 | Không cross-tenant write | `order-authorization-it` | Security → Service → DB | 403 + DB unchanged |
| R-ORD-001 | Order/outbox commit atomic | `order-outbox-tx-it` | Spring Tx → PostgreSQL | both or neither |
| R-MSG-001 | Replay E không nhân effect | `consumer-replay-it` | Kafka → consumer → DB | exactly one effect |
| R-INV-001 | Reserved ≤ capacity | `inventory-concurrency-it` | Threads → DB/locks | quantity constraints |
| R-MIG-001 | Data cũ sống sau migration | `migration-compat-it` | Flyway → real PostgreSQL | schema/data assertions |
| R-CACHE-001 | Projection tới version ≥ V | `projection-convergence-it` | DB → Redis → GET | version/status matched |

Gate không chỉ cần số test executed mà cần biết **required logical test IDs** có chứng cứ pass. Nếu class bị đổi tên/tag, test bị `@Disabled` hoặc Failsafe includes bỏ sót, policy phải nhìn ra missing risk coverage.

### 4.1. Đừng nhầm mock invocation với business effect

`verify(paymentClient).charge(times(1))` trong unit test không chứng minh provider chỉ charge một lần khi response bị mất. Với critical financial risk, test phải dùng stateful HTTP provider simulator ghi charges theo idempotency key và đối chiếu DB ledger.

### 4.2. Negative assertion cần bằng chứng đã xử lý

Một HTTP 403 không đủ nếu service ghi dữ liệu trước filter deny. Query committed DB để chứng minh no unauthorized write. Với Kafka unauthorized event, cần evidence consumer đã reject/skip E trước khi kết luận không có effect; “chưa thấy” không bằng “đã xử lý và không tạo”.

### 4.3. Không đếm một test làm coverage cho mọi boundary

Test kiểm order/outbox cùng PostgreSQL transaction chưa chứng minh Kafka consumer đã chạy. Cần oracle riêng ở consumer/business effect boundary hoặc mô tả rõ coverage gap. Risk mapping là lời hứa kiểm chứng, không phải bảng trang trí.

### 4.4. Stable logical IDs

~~~java
@Tag("integration")
@Tag("risk_R_PAY_001")
class PaymentIdempotencyIT {
    @Test
    void responseLossDoesNotDoubleCharge() {
        // Trigger once, await provider reconciliation.
        // Assert exactly one committed charge by intent ID.
    }
}
~~~

JUnit `@Tag` giúp lọc test nhưng không bảo đảm class được runner discover. Report XML thông thường cũng có thể không chứa tag; cần manifest/mapping test IDs và đối chiếu executed tests, không chỉ search tag text trong XML.

## 5. Tier và gate action: lỗi critical không được bù bằng average

Ví dụ taxonomy:

| Tier | Ảnh hưởng | PR gate | Release gate |
| --- | --- | --- | --- |
| **Critical** | Financial integrity, cross-tenant leak, mất dữ liệu | Block khi fail/missing | Block theo safety policy |
| **High** | Broken migration, mất event, oversell | Block khi required/affected | Block hoặc process exception rõ |
| **Medium** | Cache lag beyond budget, report phụ sai | Block nếu thuộc required scope; review nếu được policy cho | Contextual review |
| **Low** | Diagnostic metadata/format | Advisory hoặc block theo policy | Track remediation |

Không mặc định medium/low failure được bỏ qua. Nếu một test là required cho lane đó, failure thường vẫn BLOCK trừ khi waiver được áp dụng đúng phạm vi.

### 5.1. Không dùng tỷ lệ pass để xóa lỗi fatal

~~~text
criticalSafetyFailures > 0 → BLOCK
missingCriticalEvidence > 0 → BLOCK
requiredTestFailures > 0    → BLOCK
approvedNonCriticalGap      → REVIEW / CONDITIONAL
otherwise                   → candidate PASS
~~~

Logic gate là một tập predicates **AND của yêu cầu bắt buộc**, không phải phép tính trung bình cho phép 99 tests thành công bù một rủi ro không thể chấp nhận.

### 5.2. Context của phase có thể khác nhau

Docs-only PR có thể skip integration tests với lý do hợp lệ, trong khi release candidate phải chạy full scope. Một PR đổi Flyway migration cần DB/HTTP/messaging tests liên quan dù tỷ lệ thay đổi rất nhỏ. Mức rủi ro quyết định minimum evidence và quyền exception, không cho phép đổi test outcome.

### 5.3. Rủi ro thiếu hạ tầng

Nếu PostgreSQL Testcontainer không start, IT không thể kiểm invariant; gate không được PASS nhưng owner xử lý có thể là platform/runner team thay vì application team. Phân loại giúp triage, không làm giảm yêu cầu evidence.

## 6. Chuẩn hóa test outcome khác với kết quả job CI

Các nguồn JUnit, Maven, Gradle, Testcontainers và CI platform có trạng thái khác nhau:

| Quan sát | Outcome nội bộ | PASS evidence? |
| --- | --- | --- |
| Assertion thành công và chạy thật | `PASSED` | Có nếu scope/provenance đúng |
| Assertion thất bại | `FAILED_ASSERTION` | Không |
| Test method ném exception | `ERRORED` | Không |
| `@Disabled`/assumption skipped | `SKIPPED` | Không phải pass |
| Runner không discover test | `NO_TESTS` | Không |
| Conditional job bị bỏ qua | `NOT_EXECUTED` | Không, trừ approved skip |
| Docker/PostgreSQL startup lỗi | `INFRA_FAILED` | Không |
| Job bị hủy | `CANCELLED` | Không |
| Runner hết giờ | `TIMED_OUT` | Không |
| JUnit XML thiếu/hỏng | `REPORT_INVALID` | Không |
| First attempt fail, rerun pass | `FLAKY_RERUN_PASS` | Có điều kiện; giữ first-failure evidence |
| Docs-only skip được duyệt | `SKIPPED_APPROVED` | Có thể PASS với reason |

Các tên outcome trên là **schema nội bộ**, không phải native GitHub/GitLab/Jenkins statuses. CI adapter phải giữ raw source, normalized status và mapping version.

### 6.1. Kết quả ba tầng

1. **Observed outcome:** JUnit thông báo test đã xảy ra điều gì.
2. **Evidence sufficiency:** các tests/reports có đủ, đúng SHA và đúng config/boundary không?
3. **Gate decision:** policy theo phase/risk cho `PASS/BLOCK/REVIEW_REQUIRED`?

Một waiver không biến `FAILED_ASSERTION` thành `PASSED`; nó chỉ thay quyết định theo phạm vi hợp lệ, đồng thời ghi rủi ro còn lại.

### 6.2. Không tìm thấy tests không có nghĩa tests pass

~~~text
Maven exit code = 0
Selected lane = messaging-it
Required logical tests = [consumer-replay-it]
JUnit XML files = 0
~~~

Không thể cho PASS chỉ từ build exit 0. Trường hợp docs-only không cần IT phải có `SKIPPED_APPROVED(DOCS_ONLY)` trong selection manifest; hoàn toàn khác với `NO_TESTS` do Failsafe discovery sai.

### 6.3. Skipped by policy khác runtime skip

`NOT_SELECTED(DOCS_ONLY)` là quyết định scope được duyệt. Một test **được chọn** nhưng có `@Disabled` hoặc JUnit assumption skip thì thiếu evidence cho required risk. Không gộp cả hai thành boolean `skipped=true`.

## 7. Fail-closed: thiếu bằng chứng không thể là PASS

Nguyên tắc:

> Với một bất biến hoặc test bắt buộc, không có bằng chứng hợp lệ cho thấy đã kiểm và đạt thì gate không được cho qua.

Các case:

- Selector không biết diff/impact → fallback broad/full hoặc FAIL.
- Runner OOM trước report → BLOCK; không mặc định pass vì test failure count=0.
- Shard chưa hoàn tất → WAIT có deadline, sau đó BLOCK nếu mất; không aggregate sớm.
- Critical required test `@Disabled` → BLOCK trừ policy exception rõ ràng và được phép.
- Report chạy SHA khác candidate → BLOCK.
- Testcontainers startup fail → INFRA_FAILED, chưa có evidence.
- Test fail nhưng CI `continue-on-error` → evaluator đọc raw test outcome, không chỉ outer job success.
- Report rỗng không có expected logical ID → discovery failure.

### 7.1. Missing trigger cũng là missing evidence

Nếu branch protection đòi `integration-gate` nhưng workflow chỉ trigger trên `src/**`, một docs-only PR có thể để check pending. Thiết kế gate always-on cho PR; selector quyết định chạy/safe skip bên trong, với reason được hiển thị. Kiểm semantics bằng rehearsal thật trên SCM.

### 7.2. Provenance phải khớp candidate

Tối thiểu: repository, ref, candidate commit SHA, artifact digest khi deploy, policy version, environment, test report source. Không dùng report của SHA A để cho artifact B đi tiếp. Một kết quả PASS nhưng mất provenance là evidence không đủ.

### 7.3. Average pass rate không được bù lỗi critical

Một ngưỡng overall pass≥95% không bảo vệ payment/security. Gate phải đánh giá **hard conditions** trước aggregate metrics; percentage phù hợp monitoring hoặc noncritical thresholds được định nghĩa trước, không dùng để hợp lý hóa safety violation.

## 8. Quy tắc quyết định PASS, BLOCK và REVIEW_REQUIRED

Một candidate PASS khi tất cả điều kiện bắt buộc:

~~~text
policyVersionValid
AND candidateShaMatchesReports
AND selectorValid
AND requiredLanesKnown
AND allRequiredJobsCompleted
AND allRequiredShardsHaveReports
AND requiredTestsDiscoveredAndExecuted
AND noUnwaivedRequiredTestFailures
AND noCriticalRiskCoverageGap
AND infraAndTestConfigurationValid
AND allSkipsApprovedByPolicy
AND evidenceAndAuditSatisfyPolicy
~~~

**REVIEW_REQUIRED không phải PASS.** CI/SCM phải giữ chặn đến khi approval được xác nhận; không bật green check chỉ vì “đang chờ con người”.

### 8.1. Sơ đồ logic ưu tiên

~~~mermaid
flowchart TD
    A[Collect results for exact candidate] --> B{Reports complete and correct SHA?}
    B -->|No| X[BLOCK missing evidence]
    B -->|Yes| C{Critical failure or gap?}
    C -->|Yes| X
    C -->|No| D{Other required failure or gap?}
    D -->|Yes| E{Valid eligible waiver?}
    E -->|No| X
    E -->|Yes| R[REVIEW REQUIRED]
    D -->|No| F{Unapproved skip?}
    F -->|Yes| X
    F -->|No| P[PASS]
~~~

| Điều kiện | Decision |
| --- | --- |
| Mọi required pass, reports/provenance đủ | PASS |
| Critical test fail hoặc missing | BLOCK |
| Required high/medium test fail, không waiver | BLOCK |
| Waiver đủ điều kiện nhưng chưa approve | REVIEW_REQUIRED |
| Waiver hết hạn/sai risk/SHA | BLOCK |
| Một shard canceled hoặc XML malformed | BLOCK |
| Docs-only approved skip và không có critical impact | PASS cùng skip reason |
| Selector fallback broad/full và tests đạt | Đánh giá như broad/full |
| Unknown impact + selector lỗi | BLOCK |
| Rerun pass sau first fail | Theo flaky policy; không xóa first failure |

### 8.2. Logic AND chứ không phải tổng điểm

Nếu `criticalFailed=true` và `approvedLowRiskWaiver=true`, decision vẫn BLOCK. Giữ **danh sách toàn bộ failure reasons** và ưu tiên `BLOCK > REVIEW_REQUIRED > PASS`. Đừng để câu lệnh ghi `decision=PASS` ở cuối ghi đè BLOCK từ điều kiện đầu.

### 8.3. Policy không đổi tùy tiện sau khi test fail

Risk tier, threshold, mandatory test IDs hoặc exemption policy phải được review và versioned. Nếu ngay sau failure hạ risk tier để pass, gate mất chức năng kiểm soát. Waiver tạm thời khác với thay chính sách dài hạn.

## 9. Coverage contract của từng integration-test lane

Một lane `db-it` không đủ được định nghĩa bằng `mvn verify`. Nó cần hợp đồng: dependencies thực, logical tests, minimum execution và report:

~~~yaml
lanes:
  db-it:
    expectedLogicalTests:
      - order-outbox-tx-it
      - migration-compat-it
    requiredDependencies: [postgres-testcontainer]
    minExecuted: 2
    requireJUnitXml: true
    allowAllSkipped: false

  messaging-it:
    expectedLogicalTests:
      - consumer-replay-it
    requiredDependencies:
      - postgres-testcontainer
      - kafka-testcontainer
    minExecuted: 1
    requireJUnitXml: true
~~~

`minExecuted` chỉ chống zero-tests green, **không thay exact IDs**. Hai test khác pass không chứng minh `consumer-replay-it`.

### 9.1. Stable logical test catalog

~~~yaml
logicalTests:
  payment-idempotency-it:
    class: com.example.payment.PaymentIdempotencyIT
    riskIds: [R-PAY-001]
    requiredTags: [integration, payment]
    oracle: providerChargeLedger
  order-outbox-tx-it:
    class: com.example.order.OrderOutboxTransactionIT
    riskIds: [R-ORD-001]
    oracle: committedDbRows
~~~

Nếu class rename, mapping phải đổi và được kiểm bằng discovery. JUnit XML tiêu chuẩn có thể không chứa tags/risk IDs; cần đối chiếu catalog với class/method/result và test-discovery manifest đúng build.

### 9.2. Required set thay đổi theo phase

- Docs-only PR: có thể approved skip, reason rõ.
- PR sửa migration: DB/affected API IT.
- PR sửa Avro schema: producer/consumer compatibility IT.
- Merge group: broad/full trên merge candidate.
- Main/release: catalog critical và wider integration suite.
- Manual recovery: subset có scope nhưng không thay release gate.

“Không được chọn theo policy” khác “được chọn rồi bị skip”.

### 9.3. Coverage confidence phụ thuộc boundary

Một test tên `PaymentIdempotencyIT` nhưng chỉ dùng Mockito thuần không chứng minh remote simulated charge effect. Coverage contract phải mô tả oracle/boundary và được review; không tin tên class làm evidence.

## 10. Bằng chứng integration phải đủ mạnh

| Evidence | Chứng minh | Chưa chứng minh |
| --- | --- | --- |
| HTTP 202 | API accepted | Background worker completed |
| PostgreSQL row visible | Committed readable state | Redis projection converged |
| Outbox dispatched marker | Relay ghi checkpoint | Consumer business commit |
| Kafka producer ACK | Broker accepted send | Handler DB update |
| Processed-event ledger | Ledger committed | Provider remote charge không trùng |
| Provider stub charges=1 | Simulated remote business effect | Production gateway tuyệt đối không lỗi |
| Redis version V | Projection đã tới V lúc đọc | Không bị stale event ghi lùi về sau |
| JUnit PASS | Test oracle đạt | Đúng SHA nếu thiếu provenance |

### 10.1. Negative assertion cần completion marker

Một unauthorized Kafka event vừa send, DB count=0 ngay có thể pass chỉ vì listener chưa nhận. Đợi handler rejection/skip/DLT completion marker rồi mới kiểm no-side-effect. Gate không thể sửa oracle yếu; do đó review test semantics là phần của risk coverage.

### 10.2. Chờ async bằng bounded polling

~~~java
await("order becomes CONFIRMED")
    .atMost(Duration.ofSeconds(12))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(orderDao.status(orderId, tenantId))
            .isEqualTo(OrderStatus.CONFIRMED));
~~~

Không dùng `Thread.sleep(5000)` cố định. Fixture cần COMMIT trước khi listener ở thread khác truy vấn; polling dùng transaction/snapshot mới để thấy committed state. JPA persistence context cũ có thể làm observer đọc PENDING mãi dù DB đã đổi.

### 10.3. Đúng dependency và test profile

H2 không thay PostgreSQL locking/migrations; một fake service có thể không tái hiện Kafka redelivery semantics. Gate nên biết container versions, Spring profile, mock/stub scope và source-of-truth. Nếu test chạy sai boundary, kết quả PASS không đủ làm evidence cho risk.

### 10.4. Snapshot muộn không thay timeout

Nếu Awaitility timeout ở giây 12 rồi collector đọc thấy CONFIRMED ở giây 12.3, kết quả vẫn TIMEOUT. Evidence cho biết completion muộn, cần xét SLA/CI load; không đảo PASS khi đã quá deadline.

## 11. Chống no-tests green trong Maven, Gradle và CI

Những đường thiếu test:

1. Workflow không trigger.
2. Selector chọn empty scope không lý do.
3. Maven/Gradle chạy nhưng discover 0 tests.
4. JUnit discover tests nhưng tất cả `@Disabled`/assumptions skipped.
5. Tests fail nhưng shell pipeline/`continue-on-error` nuốt exit code.
6. XML bị mất sau crash hoặc các shards không báo đủ.

### 11.1. Maven Failsafe convention

~~~text
*Test.java                -> Maven Surefire unit tests
*IT.java / IT*.java       -> Maven Failsafe integration tests
mvn verify                -> Failsafe integration-test + verify
~~~

Ví dụ Failsafe fragment:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-failsafe-plugin</artifactId>
  <version>PINNED_PLUGIN_VERSION</version>
  <executions>
    <execution>
      <goals>
        <goal>integration-test</goal>
        <goal>verify</goal>
      </goals>
    </execution>
  </executions>
  <configuration>
    <includes>
      <include>**/*IT.java</include>
      <include>**/IT*.java</include>
    </includes>
    <failIfNoTests>true</failIfNoTests>
  </configuration>
</plugin>
~~~

Đây là snippet cho `pom.xml` khi đặt trong build plugins, không phải POM đầy đủ; pin đúng plugin version và cấu hình includes/filter của dự án. Với Failsafe nên dùng `mvn verify`, không chỉ `mvn integration-test` vì `verify` xử lý result/failure lifecycle.

### 11.2. Gradle và caching

Gradle task `integrationTest` có thể trả `NO-SOURCE` hoặc `UP-TO-DATE`. CI gate phải hiểu test task thực sự chạy, đang tái sử dụng cache được policy cho phép hay không có tests. JUnit XML phải có expected counts, class IDs và source/build inputs provenance; `./gradlew check` exit 0 không tự chứng minh mọi integration assertions đã được thực thi.

### 11.3. Exact required IDs và counters

~~~text
requiredLogicalTests=6
discoveredMappedTests=5
executedMappedTests=5
failed=0
missing=[consumer-replay-it]
decision=BLOCK/MISSING_REQUIRED_COVERAGE
~~~

Gate cần check cả counts lẫn test identities, skipped count và optional quarantine catalog. 100 tests khác pass vẫn không bù missing critical ID.

### 11.4. Shell pipeline có thể che Maven exit code

~~~bash
./mvnw -B -ntp verify | tee build.log
~~~

Nếu Bash không bật `pipefail`, exit code của pipeline có thể là `tee` thành công. Dùng `set -euo pipefail` khi cần, và gate đọc raw test outcome, không chỉ outer job. Không dùng `|| true` quanh required integration suite rồi báo SUCCESS.

## 12. Flaky, rerun và quarantine: giữ nguyên first failure

Flaky test có thể pass/fail giữa các lần chạy trên cùng source/config vì race, Testcontainers readiness, shared fixtures, transaction scope, clock hoặc runner contention. Một số lần flake là bug production concurrency thật, không chỉ lỗi test.

### 12.1. Rerun để chẩn đoán, không “làm xanh đến khi được”

~~~text
attempt1=FAILED_ASSERTION
attempt2=PASSED
normalizedOutcome=FLAKY_RERUN_PASS
firstFailureEvidence=RETAINED
decision=according_to_risk_policy
~~~

Với critical safety test, rerun pass thường không xóa critical risk. Nếu tổ chức cho phép noncritical rerun pass, quy tắc phải giới hạn số lần, gắn owner và audit. Không rerun vô hạn.

### 12.2. Quarantine là khoản nợ có expiry

Một test có thể tạm chuyển khỏi required PR gate nếu có:

- Owner, issue và root-cause hypothesis.
- Ngày hết hạn/xem xét lại.
- Risk tier và replacement coverage khi cần.
- Suite còn chạy test (nightly/quarantine).
- Manifest ghi `QUARANTINED(testId,owner,until)`.
- Monitoring age/count và escalation khi hết hạn.

Không `@Disabled` critical test chỉ để gate xanh mà không có coverage thay thế và phê duyệt.

### 12.3. Rerun phải cùng điều kiện để so sánh

Nếu rerun dùng image PostgreSQL/Kafka khác, env khác hoặc random seed khác, hai outcomes không trực tiếp chứng minh flakiness. Giữ SHA, dependency/container versions, profile, test data seed và resource isolation trong evidence.

### 12.4. Deadline dài không chữa event mất

Nếu Kafka listener chưa assigned với `auto.offset.reset=latest` khi event được gửi, tăng Awaitility 10s→60s không làm event xuất hiện. Nếu fixture không COMMIT, worker vẫn không thấy row. Sửa readiness/transaction, không tăng thời gian chờ để che mất nguyên nhân.

## 13. Infrastructure failure: triage khác, quyết định vẫn phải bảo vệ

Các nhóm lỗi:

| Failure class | Ví dụ | Owner thường gặp | Quy tắc gate |
| --- | --- | --- | --- |
| `ASSERTION_FAILED` | DB business state sai | Feature team | BLOCK nếu required |
| `DISCOVERY_FAILED` | Failsafe 0 tests | Build/QA | BLOCK |
| `SELECTOR_FAILED` | Không tính được changed paths | CI/Platform | Fallback broad hoặc BLOCK |
| `INFRA_FAILED` | Docker unavailable, Kafka chưa ready | CI/Platform | Không PASS |
| `CONFIG_FAILED` | Sai Spring test profile, wrong DB URL | Platform/Service | BLOCK |
| `REPORT_INVALID` | XML thiếu hoặc malformed | CI/Reporting | BLOCK theo required report |
| `TEST_TIMEOUT` | Awaitility hết deadline | Service/Infrastructure | BLOCK và chẩn đoán |
| `CANCELLED` | Run bị người dùng/job mới hủy | CI owner | Không PASS |
| `QUARANTINE_GAP` | Test bị cách ly không waiver | Risk owner | BLOCK |
| `SKIP_APPROVED` | Docs-only không cần IT | Policy owner | Có thể PASS có lý do |

Phân loại lỗi nhằm **giao đúng người sửa và tìm đúng nguyên nhân**, không cho phép infra failure tự chuyển thành PASS. Nếu runner Docker chết, nó không chứng minh API → DB → Kafka chạy đúng; gate nên dùng neutral failure class hoặc block release vì chưa có bằng chứng.

### 13.1. Đừng biến mọi timeout thành lỗi ứng dụng

Nếu Testcontainers Kafka khởi động mất 45 giây và listener chưa ready, đó có thể là setup problem. Nếu worker đã bắt đầu, command COMMIT và không đạt terminal outcome trong deadline, đó có thể là liveness regression. Chụp checkpoints để phân biệt container readiness, transaction commit, broker ACK, consumer processed và API projection.

### 13.2. Budget theo tầng

~~~text
Runner/container startup budget:          separate
Spring context and migrations readiness: separate
Required test execution deadline:        bounded
Per HTTP/JDBC read:                      smaller bounded timeout
Evidence collection after failure:       bounded best effort
CI job outer timeout:                    final guard
~~~

Nếu JUnit `@Timeout(5s)` bọc Awaitility `atMost(15s)`, JUnit có thể cắt test trước khi condition timeout ghi last observation. Cần cấu hình hợp lý cho diagnostics và cleanup; tránh thêm rất nhiều timeout chồng nhau không rõ thứ tự.

### 13.3. Retry infrastructure có điều kiện

Một transient registry outage có thể được retry job setup một lần. Nhưng nếu container startup fail ở một commit và retry pass, giữ first failure evidence và phân loại INFRA_INTERMITTENT. Không bỏ qua lỗi migration SQL bằng cách retry 10 lần — đó có thể là regression deterministic.

### 13.4. CI cancel không được tính pass

Một required job bị cancel do concurrency policy khi có PR push mới. Candidate SHA cũ không được báo PASS; SHA mới cần đủ required check. Aggregator không được lấy “latest green report” không đối chiếu SHA để lấp missing result.

## 14. Mọi gate cần policy version, input provenance và output có thể giải thích

Một decision artifact nên trả lời “vì sao”, không chỉ true/false:

~~~json
{
  "schemaVersion": 1,
  "policyVersion": "it-gate-v4",
  "candidateSha": "abc123",
  "stage": "pull-request",
  "selectedRiskIds": ["R-PAY-001", "R-ORD-001"],
  "requiredTestIds": [
    "payment-idempotency-it",
    "order-outbox-tx-it"
  ],
  "decision": "BLOCK",
  "reasons": [
    {"code": "CRITICAL_TEST_FAILED", "riskId": "R-PAY-001"}
  ],
  "evidence": {
    "expectedShards": 2,
    "receivedShards": 2,
    "executedTestCases": 42,
    "failedTestCases": 1
  }
}
~~~

Một kết quả tốt nên chứa:

- Input commit SHA, ref/target, artifact digest nếu promotion.
- Policy version/hash, selector version và change reason codes.
- Expected lanes/shards/required logical test IDs.
- Actual executed/skipped/fail/error + job statuses.
- Rủi ro bị thiếu coverage và severity.
- Waiver IDs đã áp dụng (nếu có), owner, expiry, scope.
- Decision/reasons/next action.
- Link/artifact IDs tới JUnit XML và sanitized diagnostics.

### 14.1. Không đưa secrets vào decision artifact

Không xuất raw JWT, DB password, payment card, Kafka payload hoặc signed object URL. Rủi ro có thể được định danh bằng safe IDs/codes. CI artifact có retention policy và quyền tải.

### 14.2. Policy-as-code phải review được

Lưu risk register, thresholds, mappings và exception rules dưới version control của team. Một thay đổi hạ severity hoặc bỏ required test nên cần review của domain/security owner. Nếu policy có thể sửa cùng PR đang được kiểm, phải có governance phù hợp (ví dụ protected policy changes hoặc trusted evaluation policy) để người tạo PR không tự xóa guard.

### 14.3. Timestamp phải nói đúng thời điểm

Ghi lúc chạy test, lúc thu report, lúc evaluate policy và expiry của waiver. Không dùng một `LocalDateTime` không timezone để so waiver expiry; dùng UTC instant hoặc offset-aware timestamp. Monotonic elapsed dùng cho timeout; wall-clock UTC dùng audit.

### 14.4. Missing field không được tự điền giá trị tốt

Nếu job không cung cấp `candidateSha`, đừng tự giả đây là SHA hiện hành. Nếu source XML thiếu, không gán `failed=0` rồi PASS. Input validation lỗi → `BLOCK(INPUT_INVALID)` hoặc chạy fallback phù hợp trước policy evaluation.

## 15. Một schema kết quả giữa runner và gate aggregator

Mỗi lane/shard tạo **result envelope**:

~~~json
{
  "schemaVersion": 1,
  "lane": "messaging-it",
  "shardId": "msg-1",
  "candidateSha": "abc123",
  "jobResult": "success",
  "testEngine": "JUnit-Jupiter",
  "reports": {
    "present": true,
    "valid": true,
    "tests": 12,
    "failures": 0,
    "errors": 0,
    "skipped": 0
  },
  "logicalTestResults": [
    {
      "id": "consumer-replay-it",
      "outcome": "PASSED"
    }
  ]
}
~~~

Một result envelope không được coi là đủ nếu không có bảo đảm rằng nó được sinh bởi trusted runner và đối chiếu với raw XML/build exit code. Không nên chấp nhận manifest do code PR tự tạo báo `PASSED` mà không kiểm source actual test results. Có thể tạo envelope bằng trusted post-processing step với quyền thấp và immutable CI artifacts.

### 15.1. Expected shards phải có manifest độc lập

~~~text
selector:
  expectedShards = [db-0, http-1, msg-2]
execution:
  receivedShards = [db-0, http-1]

missing = [msg-2]
decision = BLOCK / MISSING_SHARD
~~~

Nếu aggregator chỉ đọc những files tồn tại mà không biết expected shards, nó có thể PASS dù shard msg-2 bị hủy trước khi sinh report.

### 15.2. Test counts có thể bị đếm trùng

Maven Surefire và Failsafe, JUnit XML từ multiple modules, retry reports và shards có thể ghi trùng class/testcase names. Report parser cần gắn `lane/module/shard/attempt`; khi tổng hợp “actual execution” phải xác định deduplication policy. Không dùng sum raw XML count để kết luận số unique risk tests nếu same test được chạy nhiều lần.

### 15.3. Retry attempts và final outcome

Một test critical fail attempt 1, pass attempt 2. Summary không nên chỉ giữ “pass lần cuối”. Envelope cần attempt history/first failure reference hoặc normalized `FLAKY_RERUN_PASS`; policy quyết định liệu nó chặn hay cần review.

### 15.4. Không tin `jobResult=success` khi XML fail

Nếu workflow dùng `continue-on-error` hoặc `|| true`, outer step/job success có thể mâu thuẫn XML failures. Aggregator nên BLOCK với `CONTRADICTORY_RESULT` hoặc dựa vào raw failure để BLOCK, đồng thời báo nguồn sai. Ngược lại, XML pass nhưng job crash khi cleanup có thể là failure khác; không bỏ job status.

## 16. Bộ quyết định deterministic theo thứ tự ưu tiên

Có thể viết policy như hàm thuần:

~~~text
evaluate(policy, candidate, selection, expectedJobs, actualJobs,
         reports, waivers) -> GateDecision
~~~

Thuật toán:

~~~text
1. Validate policy version and candidate provenance.
2. Validate selector output, risk IDs, required logical tests.
3. Validate all expected jobs/shards completed on candidate SHA.
4. Parse reports; verify actual test discovery/execution/skip/errors.
5. Build coverage map riskId -> verified passing test evidence.
6. Mark failures/gaps; classify severity and origin.
7. Reject missing critical evidence and any unwaived required failures.
8. Validate eligible noncritical waivers (scope, approver, expiry).
9. Decide BLOCK / REVIEW_REQUIRED / PASS.
10. Emit decision with all reasons and source artifact references.
~~~

### 16.1. Không return PASS quá sớm

Phản mẫu:

~~~text
if testsFailed == 0:
    return PASS
~~~

Nó bỏ qua required risk test missing, 0 tests, canceled job và wrong SHA.

### 16.2. Check completeness trước severity

Không thể xếp rủi ro từ một shard không có báo cáo một cách đáng tin. Missing report tự là BLOCK và có code riêng, ngay cả nếu các shards còn lại có no critical failures.

### 16.3. Không đánh đổi risk critical bằng waiver thấp

Waiver phải có `riskId`, `testId`, `stage`, `candidateScope`, `expiry`, `approval`. Một waiver cho cache-metadata không áp dụng cho payment-safety. Nếu `criticalCannotWaive=true` trong policy, mọi request waiver critical là invalid.

### 16.4. Decision nên chứa mọi lý do

Nếu có một shard missing và hai tests fail, report cả ba để giảm vòng debug, nhưng decision ưu tiên BLOCK. Lý do cần có stable error codes (MISSING_SHARD, CRITICAL_FAILED, REQUIRED_SKIPPED...) và safe entity refs.

## 17. Ví dụ policy reducer đơn giản: testable và fail-closed

Đoạn Python dưới đây minh họa **phần quyết định thuần**, không phải công cụ CI production hoàn chỉnh. Nó nhận các objects đã được một *trusted adapter* xác minh từ JUnit XML, CI job API và selection manifest. Không nhận trực tiếp một JSON do code PR tùy ý ghi và coi nó là sự thật.

~~~python
from dataclasses import dataclass
from typing import Mapping, Sequence

@dataclass(frozen=True)
class Decision:
    status: str
    reasons: tuple[str, ...]

def evaluate(
    candidate_sha: str,
    selected: Mapping,
    expected_jobs: Sequence[str],
    reports: Mapping[str, Mapping],
    required_tests: Sequence[str],
    critical_tests: Sequence[str],
) -> Decision:
    reasons = []

    if not candidate_sha:
        reasons.append("CANDIDATE_SHA_MISSING")
    if selected.get("candidateSha") != candidate_sha:
        reasons.append("SELECTOR_SHA_MISMATCH")
    if selected.get("valid") is not True:
        reasons.append("SELECTOR_INVALID")

    if not expected_jobs:
        if selected.get("skipReason") != "DOCS_ONLY_APPROVED":
            reasons.append("NO_EXPECTED_JOBS_WITHOUT_APPROVED_SKIP")

    # Trust is established before this reducer: reports come from
    # completed CI jobs + validated XML, not arbitrary PR input.
    for job in expected_jobs:
        report = reports.get(job)
        if report is None:
            reasons.append("MISSING_JOB:" + job)
            continue
        if report.get("candidateSha") != candidate_sha:
            reasons.append("JOB_SHA_MISMATCH:" + job)
        if report.get("jobResult") != "success":
            reasons.append("JOB_NOT_SUCCESS:" + job)
        if report.get("xmlValid") is not True:
            reasons.append("REPORT_INVALID:" + job)
        if report.get("executed", 0) <= 0:
            reasons.append("ZERO_EXECUTION:" + job)
        if report.get("failures", 0) > 0:
            reasons.append("TEST_FAILURE:" + job)
        if report.get("errors", 0) > 0:
            reasons.append("TEST_ERROR:" + job)

    # Only completed expected jobs with valid candidate/report evidence.
    outcomes = {}
    for job in expected_jobs:
        report = reports.get(job)
        if report is None or report.get("jobResult") != "success":
            continue
        if report.get("candidateSha") != candidate_sha:
            continue
        if report.get("xmlValid") is not True:
            continue
        for item in report.get("logicalResults", []):
            test_id = item.get("id")
            state = item.get("outcome")
            outcomes.setdefault(test_id, []).append(state)

    for test_id in required_tests:
        states = outcomes.get(test_id, [])
        if not states:
            reasons.append("REQUIRED_TEST_MISSING:" + test_id)
        elif not all(state == "PASSED" for state in states):
            reasons.append("REQUIRED_TEST_NOT_PASSED:" + test_id)

    for test_id in critical_tests:
        states = outcomes.get(test_id, [])
        if not states or any(state != "PASSED" for state in states):
            reasons.append("CRITICAL_EVIDENCE_MISSING:" + test_id)

    return Decision(
        "BLOCK" if reasons else "PASS",
        tuple(sorted(set(reasons))),
    )
~~~

Đây là reducer **cố tình khắt khe**: nó không hiện thực waiver/review hay multi-attempt selection, không phân biệt một job được policy cho skip với một job bị skip ngoài ý muốn, và không chứng minh `logicalResults` thực sự tương ứng XML. Những chức năng đó phải được xử lý rõ trong adapter/schema/các bước sau trước khi dùng cho production. Điểm sư phạm là **chỉ PASS khi mọi điều kiện bắt buộc đã có chứng cứ**; không có fallback mặc định “lỗi chưa biết thì cho qua”.

### 17.1. Khóa đầu vào của reducer

Một triển khai thực tế phải validate:

- `selected.valid` và signed/trusted source khi cần.
- `expected_jobs` được sinh độc lập từ policy, không để kết quả job tự đề xuất danh sách rút gọn.
- Không có duplicate/conflicting result envelopes cho cùng shard/attempt.
- Kết quả JUnit XML được parse đúng schema, có mapping logical IDs.
- Báo cáo từng shard thuộc đúng candidate và đúng build stage.
- `report.xmlValid` không được chỉ là một boolean do test code PR tự ghi.
- Deadline và CI job status có thể kiểm tra qua provider API.
- `required_tests`/`critical_tests` được lấy từ policy version đã được phê duyệt.

### 17.2. Kiểm hàm quyết định theo bảng cases

| Case | Input sửa | Expected |
| --- | --- | --- |
| Happy path | All jobs/report/tests pass | PASS |
| Empty expected jobs | Không approved skip | BLOCK |
| One missing shard | Mất report job | BLOCK |
| One malformed XML | xmlValid=false | BLOCK |
| Wrong SHA | A report có SHA cũ | BLOCK |
| Required disabled test | outcome SKIPPED | BLOCK |
| Critical test fail | outcome FAILED | BLOCK |
| CI job canceled | jobResult=cancelled | BLOCK |
| Maven exit success but XML fail | failures=1 | BLOCK |
| Test ID rename không cập nhật catalog | Missing logical ID | BLOCK |
| Docs-only approved skip | No required tests, approved selection | PASS theo policy |
| Noncritical waiver request | Không có approval | REVIEW_REQUIRED trong phiên bản đầy đủ |

Bài tập mở rộng là thêm `GatePolicy` và `Waiver` objects vào reducer mà vẫn bảo đảm không waiver critical và không cho waiver che missing report/unknown SHA.

## 18. Đọc JUnit XML: test count khác số test được kiểm đúng

Các tool hay sinh `TEST-*.xml` theo cấu trúc JUnit-style:

~~~xml
<testsuite name="OrderConsumerIT"
           tests="3" failures="1" errors="0" skipped="1">
  <testcase classname="OrderConsumerIT"
            name="commitsOnceAfterReplay">
  </testcase>
  <testcase classname="OrderConsumerIT"
            name="rejectsForbiddenTenant">
    <failure message="Unexpected DB row"/>
  </testcase>
  <testcase classname="OrderConsumerIT"
            name="handlesExpiredToken">
    <skipped message="Disabled temporarily"/>
  </testcase>
</testsuite>
~~~

Khi tính gate:

- Testcase không có `failure/error/skipped` và suite hợp lệ mới được xét PASS.
- `<failure>` là failed assertion; `<error>` là execution error; `<skipped>` là missing pass evidence.
- Đọc `classname`, `name` và module/lane/shard để mapping logical IDs.
- Một số runners có `testsuites` root, nested suites, extra metadata; parser phải hỗ trợ reporter thực tế.
- Duplicate testcase từ retries/shards không thể được cộng bừa thành unique coverage.
- XML có thể malformed/truncated nếu JVM crash; parser fail và gate BLOCK theo reporting requirement.

### 18.1. XML count không phải contract chất lượng

`tests=100 failures=0` chưa chứng minh required security test đang chạy, vì nó có thể nằm ngoài pattern hoặc bị disabled. Dùng catalog test IDs và expected test manifest.

### 18.2. Đừng parse XML bằng grep duy nhất

Một `grep '<failure>'` có thể bỏ qua self-closing tags, namespace, CDATA, encodings và XML malformed. Dùng parser XML đáng tin, giới hạn file size/quantity, kiểm input từ CI artifacts và schema assumptions. Không cho payload tùy ý mở external entities/network; reporter XML cũng là một nguồn cần được xử lý an toàn.

### 18.3. Tổng hợp đúng trạng thái job trước XML

Nếu CI step bị cancel trước tests, không có XML là `NOT_EXECUTED/REPORT_MISSING`, không phải 0 failures. Nếu test XML pass nhưng cleanup container fail, job result thất bại là một điều kiện khác cần triage và có thể BLOCK. Nếu reports có testcase fail nhưng outer job success do `continue-on-error`, gate không được bỏ qua raw failures.

### 18.4. Có thể xác minh smoke risk qua runtime metadata

JUnit 5 tags không nhất thiết được export trong Failsafe XML. Để đối chiếu logical IDs, dùng một trusted test manifest được sinh từ discovery/listener/plugin hoặc một versioned mapping file được kiểm rằng class/method có tồn tại. Không giả định test pass chỉ vì class được liệt kê trong một bảng tĩnh.

## 19. CI required gate: cấu trúc job luôn ra quyết định

Một pipeline GitHub Actions mô tả cách đặt quality gate ở cuối, bao gồm results từ jobs khác:

~~~yaml
name: integration-quality-gate

on:
  pull_request:
  merge_group:
    types: [checks_requested]
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  selection:
    runs-on: ubuntu-latest
    outputs:
      scope: ${{ steps.select.outputs.scope }}
    steps:
      - uses: actions/checkout@v4
      - id: select
        run: ./ci/select-integration-risk-scope.sh

  integration:
    needs: selection
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - name: Run selected IT
        run: ./mvnw -B -ntp verify -Pci-integration
      - name: Preserve XML and safe evidence
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: integration-${{ github.run_id }}
          path: |
            **/target/failsafe-reports/TEST-*.xml
            **/target/it-evidence/**
          if-no-files-found: warn

  integration-gate:
    if: ${{ always() }}
    needs: [selection, integration]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Download test evidence
        uses: actions/download-artifact@v4
        with:
          pattern: integration-*
          path: gate-input
          merge-multiple: true
      - name: Evaluate risk policy
        shell: bash
        env:
          SELECT_RESULT: ${{ needs.selection.result }}
          IT_RESULT: ${{ needs.integration.result }}
          CANDIDATE_SHA: ${{ github.sha }}
        run: |
          set -euo pipefail
          ./ci/evaluate-integration-gate.sh
~~~

**Đây là cấu trúc minh họa**, không thể copy chạy đầy đủ nếu thiếu scripts, policy, test XML parser và kiểm chứng artifact. `ci/evaluate-integration-gate.sh` phải xử lý đúng `needs.*.result`, missing reports, wrong SHA, selected logical tests và actual runner exit code. `actions/download-artifact` có thể fail khi không có artifact; đó là missing evidence, không được tự sửa bằng ignore-error. `if: always()` không đảm bảo job được chạy khi toàn workflow bị hủy/runner mất, vì vậy SCM branch protection vẫn phải đòi **completed successful required check cho đúng candidate**.

### 19.1. Gate không tự sửa kết quả upstream

`needs.integration.result=success` không tự đủ: test step có thể `continue-on-error` hoặc reports thiếu. `result=skipped` cũng không mặc nhiên PASS; phải có approved skip reason từ selector và policy. Cần đọc state của selection job để quyết định, không đoán từ số file.

### 19.2. Cùng candidate SHA qua mọi job

Các jobs phải checkout cùng merge ref/commit SHA, không mỗi job checkout `main` mới nhất khác nhau. Với release, cần bind test evidence với image digest/artifact dùng để deploy. Missing provenance là BLOCK.

### 19.3. Gate job name là một hợp đồng SCM

Nếu branch protection/ruleset yêu cầu `integration-gate`, đổi tên job hoặc tách reusable workflow có thể khiến required check cũ không xuất hiện. Trước rollout, rehearsal trên docs-only PR, failing PR và merge-group ref.

### 19.4. Report upload phải bảo tồn evidence

`if: always()` trên artifact upload giúp giữ XML khi test fail, nhưng runner có thể bị OOM/canceled trước upload. Gate thấy thiếu report → BLOCK; không in `failed=0` vì không có XML.

## 20. Matrix, sharding và quality gate tổng hợp

Khi có nhiều modules và 1.000 integration tests, team có thể shard:

~~~text
Selected required work:
  shard-db-0: PostgreSQL/Flyway
  shard-api-1: HTTP/Auth
  shard-msg-2: Kafka/outbox
  shard-cache-3: Redis/read model

Expected shards = 4
Reports received = [db-0, api-1, cache-3]
Missing = msg-2
Decision = BLOCK (MISSING_SHARD)
~~~

Không được tổng hợp “3/3 shards pass” khi plan ban đầu là 4. Gate phải lấy **expected set** từ policy/selector, không từ danh sách report files đã có.

### 20.1. Partition manifest có tính đầy đủ

~~~text
selectedClasses = discover_required_classes(risk_catalog)
partition selectedClasses deterministically into N shards
assert union(shardClasses) == selectedClasses
assert no class omitted
assert no unintended duplicate class
~~~

Nếu dùng dynamic tests/parameterized tests, granularities có thể không phải class. Dùng stable test IDs hoặc unique invocations theo contract. Một class có thể có tests quan trọng/không quan trọng; mapping phải ghi exact method hoặc logical test ID.

### 20.2. Khi một shard bị cancel

Một shard `CANCELLED` không tương đương “không có failure”. Nếu PR có commit mới, cancel run SHA cũ là chuyện bình thường nhưng run mới phải thực hiện đầy đủ gate. Không tái sử dụng các artifacts từ canceled run cũ để bù missing tests của SHA mới.

### 20.3. Tránh race trong shared test infrastructure

Nếu các shards dùng chung Kafka topic/group, RabbitMQ queue, Redis keys hoặc PostgreSQL schema, một job có thể tiêu thụ event của job khác. Resource ownership theo `testRunId/tenantId/topic/groupId`, containers per-run khi có thể, cleanup sau background workers settle. Gate không chỉ đo fail mà nên có diagnostics để biết lỗi do test contamination.

### 20.4. Parallelism không đồng nghĩa tốc độ tốt hơn

Một runner có 8 GB RAM không đủ cho 8 shards đồng thời khởi 8 Kafka, 8 PostgreSQL và 8 Redis stacks. Resource contention có thể làm suite vừa chậm vừa flaky. Đo CPU, memory, disk, container startup p95, DB connection pool và job queue time; chỉnh concurrency/shard count theo dữ liệu.

### 20.5. Missing XML từ một selected module

Nếu aggregator tải report `api` và `db` nhưng `msg` có XML malformed, fail với `REPORT_INVALID(msg)`. Nếu `msg` job success nhưng XML valid và executed=0, fail với `NO_TESTS(msg)`. Mỗi failure code chỉ ra một bước khắc phục khác nhau.

## 21. PR, merge queue và main: phạm vi gate khác nhau

Một ma trận minh họa:

| Event/phase | Selection | Critical requirement | Gate outcome |
| --- | --- | --- | --- |
| PR docs-only | Explicit approved skip | Không có changed critical code | PASS with reason |
| PR order-service change | Baseline + impacted | Order tx, auth, messaging relevant | BLOCK on failure/gap |
| PR payment-client change | Payment/idempotency + baseline | No double-charge | BLOCK on failure/gap |
| PR Flyway migration | DB/migration + affected flows | Data preservation/transaction | BLOCK on failure/gap |
| Merge group | Broad/full on merged candidate | Cross-PR interactions | BLOCK on any required regression |
| Push main | Full/broad integration | Production-like configuration | Alert, release hold if failed |
| Release candidate | Full + compatibility + risk signoff | All critical invariants and artifact provenance | BLOCK unless approved allowed exceptions |
| Manual investigation | Validated selected scope | Không tự thay required gate | Report with separate status |

### 21.1. PR head khác merge candidate

Một PR có thể PASS ở SHA riêng nhưng conflict với PR khác khi merge: duplicate migrations, Spring beans, Kafka schema mismatches. Nếu dùng merge queue, phải trigger đúng `merge_group` event và đối chiếu merge-group SHA. Required check của PR head không thay check merge group.

### 21.2. Change selector không được lờ shared modules

Nếu `common-security` đổi, các order/payment/report apps phụ thuộc nó có thể bị ảnh hưởng. Tính **reverse dependencies**, không chỉ modules chứa changed paths. Nếu impact detection không chắc, chạy broad/full hoặc fail selector; đừng cho empty lane.

### 21.3. Main đỏ sau merge cần chính sách vận hành

Sau khi code đã ở `main`, gate không thể “undo merge” tự động. Cần owner triage, alert, hold release/promotion hoặc revert theo policy. Chỉ upload XML mà không có người xử lý làm main đỏ lâu ngày và mất tác dụng của kiểm thử.

### 21.4. Đừng chuyển critical regression sang nightly để PR chạy nhanh

Một thay đổi payment idempotency có thể merge và deploy trước nightly. Nếu risk critical, cần một version test đủ nhanh trên PR/merge queue hoặc release protection khác được đánh giá rõ, không dựa vào lịch chạy sau khi thay đổi đã vào production.

### 21.5. Branch protection required check phải luôn có kết quả

Nếu path filters khiến workflow không trigger trên docs-only PR, required check có thể pending. Always-on selector/gate có explicit skip reason phù hợp hơn. Đổi tên job/reusable workflow có thể phá mapping branch protection; rehearsal trước rollout.

## 22. Release quality gate: artifact, schema và cấu hình là một phần của candidate

Khi promote một container image, quyết định không chỉ thuộc commit SHA; còn thuộc:

- Artifact digest/version được kiểm thử.
- Flyway/Liquibase migrations theo đúng schema/data baseline.
- Kafka/Avro/Protobuf producer-consumer compatibility.
- Spring profile và environment-specific config.
- Database/broker/Redis versions nằm trong support matrix.
- External service stub/sandbox coverage và các ràng buộc đã test.
- Rollback/compensation khi deploy không thành công.
- Critical risk catalog đã đạt tại phiên bản đó.
- Release approvals và exception policy.

Một PR gate PASS không tự đủ cho release nếu integration suite được chạy trên Testcontainers local mà production deployment có cấu hình xác thực/messaging hoàn toàn khác. Cần môi trường rehearsal/contract checks trong phạm vi cần thiết, với quyền hạn và dữ liệu test an toàn.

### 22.1. Artifact provenance

~~~text
commitSha = abc123
buildId = ci-485
containerDigest = sha256:...
migrationVersion = V42
policyVersion = it-gate-v4
integrationEvidenceRun = it-485
targetEnvironment = staging
~~~

Gắn report vào image digest phù hợp thay vì chỉ ghi branch name có thể di chuyển. Nếu deploy dùng image đã rebuild sau tests với dependency khác, artifact provenance phải làm gate BLOCK hoặc yêu cầu chạy kiểm lại.

### 22.2. Compatibility matrix đúng rủi ro

Một project có thể kiểm:

| Trục | Values ví dụ | Bảo vệ |
| --- | --- | --- |
| PostgreSQL | 15, 16 | SQL syntax/migrations |
| Kafka | broker version đang dùng | Serializer/consumer behavior |
| JDK | 21 | Bytecode/runtime/Spring compatibility |
| Redis | version supported | Commands/TTL semantics |
| Deployment config | staging-like profile | Auth endpoints/network/secrets |

Không cần chạy cross-product mọi phiên bản trên mọi PR nếu chi phí lớn; risk-based policy chọn tối thiểu, nightly/weekly bổ sung, release kiểm required support matrix. Quan trọng là những gaps phải có lý do, không trở thành pass mặc định.

### 22.3. Release waiver khó hơn PR advisory

Một medium informational gap có thể được phê duyệt tạm nếu có fallback, monitoring, rollback và owner. Nhưng release với critical payment double-charge fail có thể bị policy cấm override. Chính sách **không để người trực tiếp đẩy release tự phê duyệt ngoại lệ cho mình** với rủi ro cao.

## 23. Waiver, exception và human approval đúng thẩm quyền

Một waiver hợp lệ phải có:

~~~yaml
id: WAIVER-2026-018
riskId: R-CACHE-001
logicalTestId: order-projection-it
stage: pull-request
scope:
  repository: order-service
  allowedCommitRange: approved-change-range
owner: order-platform
approver: independent-risk-owner
reason: transient cache lag; fallback API available
mitigations:
  - feature-flag-off-in-prod
  - staging-read-after-write-monitor
expiresAtUtc: "2026-12-20T00:00:00Z"
maxDurationDays: 8
~~~

Các giá trị chỉ minh họa. `allowedCommitRange` phải được triển khai bằng scope rule xác thực được, không chấp nhận raw free-form string mà policy evaluator không hiểu. Waiver cần gắn vào policy version và lưu trong audit log.

### 23.1. Kiểm điều kiện waiver theo thứ tự

1. Waiver tồn tại ở trusted repository/system; ID không giả.
2. Risk/test ID có khớp failure?
3. Tier có thuộc loại được waiver?
4. Stage/ref/SHA/artifact/env có thuộc scope?
5. Expiry chưa qua theo UTC?
6. Approver có quyền và độc lập theo policy?
7. Mitigations vẫn hợp lệ?
8. Waiver chưa bị revoke hoặc đã sử dụng vượt giới hạn?
9. Quyết định ghi lại remaining risk và revalidation plan.

Nếu bất kỳ điều kiện nào fail → waiver invalid. Không dùng một wildcard waiver cho “all integration failures” hoặc cho cả reporting/infra missing evidence.

### 23.2. Không waiver lỗi vì muốn merge nhanh

Một người quản lý thay severity sau failure không phải là một quyết định có kiểm soát. Trong gate, waiver phải hiển thị công khai reason, owner, expiry và risk; sau hết hạn auto BLOCK hoặc yêu cầu review lại. Đừng để `@Disabled` trong code là cơ chế phê duyệt.

### 23.3. REVIEW_REQUIRED không phải màu xanh

Một job có `decision=REVIEW_REQUIRED` nhưng exit 0 khiến branch protection cho qua trước khi human approval là lỗi policy. Có thể dùng environment protected approvals hoặc một decision job sau approval; trước approval phải **chưa cho phép bước tiếp theo**. Khi approval đã thực hiện, decision nên là `PASS_WITH_APPROVED_EXCEPTION` có điều kiện và lưu waiver, không ghi “tests all passed”.

### 23.4. Emergency override cần break-glass protocol riêng

Trong tình huống khẩn cấp, tổ chức có thể có emergency release process. Nó cần người có quyền, ticket/incident ID, phạm vi, timebox, monitoring/rollback và audit; có những safety/compliance violations không được break-glass. Bài này không gợi ý bỏ qua critical safety test vì lý do khẩn cấp thông thường.

## 24. Bằng chứng chẩn đoán khi gate BLOCK

Một gate báo:

~~~text
decision=BLOCK
reason=CRITICAL_TEST_FAILED
risk=R-PAY-001
test=PaymentIdempotencyIT.responseLostDoesNotDoubleCharge
candidateSha=abc123
expected=successfulCharges 1
observed=successfulCharges 2
tenantId=T paymentIntent=P
providerStubAttempts=2
localLedgerEntries=1
artifact=it-evidence/payment-idempotency.json
~~~

Thông báo có giá trị hơn `210 tests, 1 failed`. Nó gắn failure với **risk/invariant** và chứng cứ ở nguồn authoritative, chỉ ra lỗi remote/local ledger không nhất quán.

### 24.1. Chụp đúng trạng thái, không dump toàn hệ thống

Ở integration test fail, ưu tiên:

- Last committed PostgreSQL rows theo IDs.
- Outbox event/consumer processed ledger, retry code.
- Stateful payment HTTP stub journal counts và outcome.
- Kafka topic/group/partition/offset metadata read-only.
- Redis projection status/version/TTL theo test-owned key.
- JUnit XML test failure/stack trace đã sanitize.
- Spring TestContext/Testcontainers readiness và log tail bounded.

Không `SELECT *` toàn bảng, không dùng RabbitMQ `basicGet` cướp message, không tạo Kafka observer cùng consumer group hoặc POST payment để “debug”. Evidence collector phải read-only, bounded, redacted và chụp **trước fixture cleanup**.

### 24.2. Không làm lỗi collector thay failure gốc

Nếu Redis probe timeout khi chuẩn bị diagnostics, giữ original `ConditionTimeoutException`/assertion failure, bổ sung `redis=UNAVAILABLE`. Report lỗi chẩn đoán riêng dưới suppressed/metadata; không xóa stack trace chính.

### 24.3. Có thể có missing evidence mà vẫn biết risk

Nếu Docker daemon không hoạt động, không thể chụp PostgreSQL rows; báo `INFRA_FAILED(DOCKER_UNAVAILABLE)`, cùng runner/container logs. Không bịa database status. Gate vẫn BLOCK vì required evidence chưa có, nhưng điều tra bắt đầu từ infra chứ không buộc feature team tìm SQL bug.

### 24.4. Diễn đạt causal checkpoints trung thực

`Kafka producer ACK` không phải consumer commit; `outbox.dispatched_at` không đồng nghĩa business effect; Redis `PTTL=-2` nghĩa key absent, không phải connection timeout. Gate/reporter nên dùng các tên mốc chính xác để giảm chẩn đoán nhầm.

## 25. Bảo mật của policy, runner và artifacts

Quality gate là một cơ chế bảo vệ phát hành, vì vậy cần threat model riêng.

### 25.1. Code từ PR không được tự phê duyệt quality gate

Một contributor có thể sửa build scripts/tests hoặc gửi code chạy trên runner. Nếu cùng job có quyền ghi repository, push deployment, xem production secrets và sửa gate output, gate không còn ranh giới tin cậy. Nên tách:

- Untrusted PR test execution với token read-only, test-only credentials.
- Trusted policy evaluation và protected config.
- Human approvals/permissions để thay đổi risk policy.
- Release promotion từ artifact digest được attest/verify theo hạ tầng đang dùng.

Đặc biệt cẩn trọng với `pull_request_target` trên GitHub Actions: chạy trong ngữ cảnh base repository có quyền cao; không checkout rồi execute untrusted PR code với production secrets/quyền ghi.

### 25.2. Không dùng tests để truy cập production dữ liệu

Integration Testcontainers cần datasource URL/test profile được ràng buộc rõ. Thêm fail-fast guard cho external host allowlist/test-owned database và deny-by-default network egress nếu môi trường cho phép. Một YAML sai khiến datasource trỏ production là nguy cơ nghiêm trọng, không chỉ là lỗi CI.

### 25.3. Giới hạn dữ liệu trong reports

JUnit XML, logs và JSON evidence có thể chứa raw HTTP bodies/JWT, JDBC URL, Redis values và Kafka payload. Dùng allowlist, synthetic fixture IDs, redaction, max rows/bytes và retention policy. Nếu CI artifacts chứa PII, một gate PASS vẫn có thể đi kèm sự cố security.

### 25.4. Trusted evidence cần integrity

Một PR có thể sửa script tạo fake JSON `testsPassed=100`. Gate nên dựa vào JUnit XML từ trusted runner và CI job metadata, đối chiếu policy/selection manifest lấy từ trusted source. Một decision artifact cần có provenance và access controls; không cho untrusted code sửa chính risk catalog để hạ severity ngay cùng run mà không review.

### 25.5. Docker daemon quyền mạnh

Testcontainers có thể cần Docker socket/daemon; trên self-hosted runner, quyền socket thường rất cao. Không dùng privileged Docker cho untrusted forks mà chưa có sandbox/threat mitigation. Test isolation là cả vấn đề test data **và** runner security.

## 26. Đo độ tin cậy quality gate, không chỉ độ dài CI

Một gate có thể trông nghiêm nhưng vẫn sai vì selector bỏ sót, oracle yếu hoặc reports thiếu. Các metrics:

| Chỉ số | Cách đo | Điều cần chú ý |
| --- | --- | --- |
| Critical risk coverage | Critical invariants có valid pass evidence | Không thay review oracle |
| Evidence completeness | Required IDs có valid results / tổng required | Skip không tính pass |
| False PASS incidents | Regression lọt gate do selector/reporting | Rất nguy hiểm với safety |
| False BLOCK incidents | Gate chặn do infra/flaky/report bug | Điều tra, không tắt gate |
| Selection miss rate | Full suite thấy bug mà PR scope bỏ qua | So đúng SHA/env |
| First-failure flaky rate | First fail, rerun pass | Giữ first failure evidence |
| Infra-failure rate | Docker/broker/runner/setup | Tách app regression |
| Zero-tests incidents | Required lane không chạy tests | Mục tiêu không xảy ra |
| Quarantine debt | Count × age × risk tier | Owner/expiry |
| Decision latency | PR update → required check final | Queue/setup/test/report |
| CI cost | Runner minutes, artifacts, containers | Không cắt critical coverage |
| Schedule freshness | Last completed full run/SHA | Missed nightly không xanh |

### 26.1. False BLOCK và false PASS

- **False BLOCK:** gate chặn change đúng vì flaky test, infrastructure hoặc reporting defect.
- **False PASS:** gate cho qua regression đáng lẽ risk catalog/test coverage phải phát hiện.

False PASS ở payment/security critical thường nghiêm trọng hơn; nhưng gate hay đỏ giả cũng khiến developer mất niềm tin và tìm bypass. Giảm cả hai bằng oracle mạnh, readiness, fixture isolation và reporting đúng.

### 26.2. Không tối ưu bằng bỏ test khó

Nếu PR gate mất 20 phút, đo runner queue, Testcontainers startup, test execution và artifact upload. Tối ưu context reuse an toàn, risk-based selection có fallback, bounded sharding theo capacity. Không chuyển test chống double-charge chỉ sang weekly nếu không có protection thay thế.

### 26.3. Time to gate khác test execution

~~~text
queue wait
+ dependency startup
+ test execution
+ report/diagnostic upload
+ aggregator/policy decision
+ authorized approval if required
= time to final decision
~~~

Nếu artifact upload là bottleneck, giảm Awaitility timeout không giải quyết. Tách metrics từng phase.

### 26.4. Scheduled freshness có thể là precondition release

Nếu nightly không chạy ba ngày, dashboard “last run green” không đủ. Ghi last completed SHA, UTC time, age, status và missed runs. Policy release có thể yêu cầu full evidence đủ mới.

## 27. Triển khai gate từng giai đoạn: shadow rồi enforce

### Giai đoạn A — Risk workshop và inventory

- Liệt kê HTTP APIs, PostgreSQL transactions, Kafka/RabbitMQ, Redis và provider clients.
- Xác định critical failure modes/owners/severity.
- Liên kết risk IDs với invariants/tests có oracle thật.
- Đo discovery counts, flaky rate, infra errors và runtime.

### Giai đoạn B — Shadow evaluator

- Selector xuất changed-path reasons và required logical IDs.
- Runner xuất actual execution counts, JUnit XML, commit provenance.
- Policy evaluator tính hypothetical PASS/BLOCK nhưng chưa required.
- Đối chiếu shadow decisions với CI hiện tại.
- Phát hiện missing reports, tag mismatch, 0-tests green.

### Giai đoạn C — Enforce critical risks

- Required check cho critical tests/coverage trên PR/merge queue.
- BLOCK khi critical fail/skipped/missing/wrong SHA.
- Chuẩn hóa sanitized evidence và owner triage.
- Rehearsal docs-only, intentional fail, missing test, canceled job.
- Bảo vệ policy để contributor không tự bỏ critical guard.

### Giai đoạn D — Mở rộng high/medium

- Risk-based PR selection, fallback broad khi unknown.
- Versioned waiver/quarantine với expiry.
- Main/nightly/release gates theo support matrix.
- Phân loại infra/report/discovery/functional failures.
- Release evidence gắn exact artifact digest.

### Giai đoạn E — Đo và hiệu chỉnh

- Theo dõi critical coverage, selection misses, false PASS/BLOCK, flakiness.
- Kiểm policy reducer mỗi khi đổi workflow/plugin/catalog.
- Tối ưu parallelism theo runner capacity.
- Alert expired waiver, quarantine debt, missing nightly.
- Có fallback về broad/full required suite nếu selector skip nhầm.

### 27.1. Shadow mode không phải protection

Một hypothetical BLOCK không chặn merge khi gate chưa required. Cần ghi người chịu trách nhiệm, tiêu chí chuyển enforcement và thời điểm chính thức áp dụng.

### 27.2. Policy change là thay đổi có rủi ro

Nếu PR xóa critical logical test ID khỏi catalog, quality gate có thể xanh giả. Cần risk/security owner review, protected policy và separation of duties. Người sửa feature không nên tự approve waiver cho chính feature.

### 27.3. Broad fallback tốn chi phí nhưng không được vô hạn

Fallback broad/full khi selector lỗi giúp tránh skip nhầm. Theo dõi số lần fallback; sửa classifier để không biến mọi PR thành full-run rồi tạo áp lực bypass gate.

## 28. Case study: migration, Kafka và thanh toán trong release candidate

Release candidate thay:

~~~text
db/migration/V42__payment_unique_intent.sql
src/main/java/.../PaymentRetryService.java
schemas/order-confirmed.avsc
src/main/resources/application-prod.yml
~~~

### 28.1. Rủi ro đã xác định

| Risk ID | Mối nguy | Tier | Required evidence |
| --- | --- | --- | --- |
| R-PAY-001 | Charge hai lần khi provider timeout | Critical | Stateful payment ledger + retry IT |
| R-MIG-001 | Migration mất/duplicate payment intents | High | Real PostgreSQL upgrade from old fixture |
| R-MSG-001 | Consumer không đọc schema mới/replay | High | Kafka producer/consumer compatibility IT |
| R-CONFIG-001 | Production config trỏ nhầm endpoint | High | Validation + test egress guard |
| R-CACHE-001 | Projection stale beyond budget | Medium | PostgreSQL/Redis read API IT |

Không chỉ chọn tests thuộc file `PaymentRetryService.java`: migration/schema/config tác động nhiều boundaries. Release policy yêu cầu full critical coverage.

### 28.2. Selection manifest

~~~json
{
  "stage": "release",
  "candidateSha": "abc123",
  "scope": "full",
  "reasons": [
    "DATABASE_MIGRATION",
    "PAYMENT_RETRY",
    "EVENT_CONTRACT",
    "PROD_CONFIG"
  ],
  "requiredRisks": [
    "R-PAY-001",
    "R-MIG-001",
    "R-MSG-001",
    "R-CONFIG-001"
  ],
  "expectedJobs": [
    "db-it",
    "payment-it",
    "messaging-it",
    "config-it"
  ]
}
~~~

### 28.3. Actual evidence và gate decision

~~~text
db-it:       PASS, migration read-back verified
payment-it:  FAIL, two successful charges for one intent
messaging-it:PASS, consumer effect count one
config-it:   PASS, no real external calls in IT scope
reports:     all complete, candidate SHA consistent

DECISION=BLOCK
REASON=CRITICAL_TEST_FAILED(R-PAY-001)
~~~

Dù 3/4 jobs pass, không dùng điểm trung bình để cho release qua. Payment double-charge đã là safety violation theo policy.

### 28.4. Sau khi sửa code

Sửa retry idempotency/unique guard, tạo commit/artifact mới, chạy required scope lại đúng SHA/digest. Không tái sử dụng report PASS của SHA cũ cho artifact mới. Giữ first failure evidence để xác nhận root cause và regression test.

### 28.5. Nếu payment-it chỉ fail do Docker

Nếu Docker daemon unavailable và `payment-it` không chạy, decision vẫn BLOCK nhưng reason chính là `INFRA_FAILED(DOCKER_UNAVAILABLE)`, không gán `DOUBLE_CHARGE_CONFIRMED` khi không có evidence. Chẩn đoán chính xác giúp điều phối platform owner.

## 29. Kiểm thử chính policy evaluator và required gate

Quality gate là code có thể sai. Bài kiểm tra chất lượng của chính gate nên bao các trường hợp **adversarial** sau:

| Case giả lập | Expected decision |
| --- | --- |
| Mọi required logical IDs pass | PASS |
| Docs-only approved skip | PASS có skip reason |
| Docs-only không có approved decision | BLOCK |
| Unknown changed paths, no fallback | BLOCK |
| Selector diff error | BROAD hoặc BLOCK, không empty PASS |
| Required test 0 executed | BLOCK |
| Critical test disabled/skipped | BLOCK |
| Critical test failed, 999 others pass | BLOCK |
| High required test failed, no waiver | BLOCK |
| Noncritical waiver pending | REVIEW_REQUIRED, chưa cho qua |
| Waiver expired/revoked | BLOCK |
| Waiver sai riskId/stage/SHA | BLOCK |
| Missing shard job | BLOCK |
| Job canceled/timed out | BLOCK |
| XML malformed/truncated | BLOCK |
| XML contains failure, outer job success | BLOCK |
| XML all pass nhưng job cleanup fail | BLOCK hoặc policy-specific failure |
| Source SHA khác candidate | BLOCK |
| Candidate artifact digest mismatch | BLOCK |
| First fail then rerun pass (critical) | Không auto PASS |
| One risk ID mapped to renamed missing class | BLOCK |
| Gate job canceled | Không có required check success |
| Reporting artifact upload failure | Không che test failure |
| Owner tự approve critical waiver trái policy | BLOCK |
| Scheduled full run không xảy ra | Mark STALE / alert, không assume PASS |
| Required check đổi tên | Branch ruleset cần xác minh, không pending lâu |
| Unexpected extra report with falsified PASS | Không được bù required missing job |
| Report contains multiple conflicting attempts | BLOCK/explicit normalized flaky |
| One test disabled via assumption | Missing evidence if required |
| Multiple shards report same logical test failed/pass | Không collapse fail thành pass |

### 29.1. Test pure reducer riêng

Dùng input fixtures JSON đã xác định, assert decision và reason codes, không chỉ test Boolean. Nếu sửa policy để thêm `REVIEW_REQUIRED`, test đảm bảo SCM vẫn chặn khi review chưa được approve.

### 29.2. Rehearsal trên CI thực

Ngoài unit tests của reducer, thử trong isolated branch/repository:

~~~text
Intentional failing integration test
  → runner nonzero
  → XML available
  → gate BLOCK
  → branch protection disallows merge
~~~

Dùng một test cố ý fail trong sandbox, **không** đưa nó lên main. Thử thêm docs-only, missing XML, wrong SHA, cancel, merge queue ref và unknown paths để kiểm workflow execution semantics thực tế.

### 29.3. Test no-tests green bằng một profile sai

Trong sandbox, cố ý chọn profile/tag không có tests. Kỳ vọng gate `BLOCK(NO_TESTS)`, không report “build successful, no failures”. Cần kiểm path runner → XML → reducer, không chỉ test hàm evaluate.

### 29.4. Thử failure injection vào hạ tầng

Làm Docker unavailable hoặc một Kafka container không ready trên runner thử; gate phải phân loại INFRA_FAILED và block, không gọi business test pass. Một lỗi infra phổ biến có thể tạo hàng chục assertion errors; report nên có shared root-cause để tránh 50 tickets độc lập.

### 29.5. Guard against “risk-averaging” regression

Một test unit cho reducer:

~~~text
criticalFailed = true
lowRiskPassed = 999
validWaiverForLowRisk = true
expectedDecision = BLOCK
~~~

Một test khác:

~~~text
criticalPassed = true
requiredMediumTestMissing = true
otherTestsPassed = 999
expectedDecision = BLOCK
~~~

Không để phép cộng điểm hoặc if/else ordering làm kết luận chuyển thành PASS khi critical/required evidence thiếu.

### 29.6. Kiểm expired waivers bằng Clock injected

Khi test waiver expiry, dùng controllable UTC `Clock`:

~~~text
waiver.expiresAt = 2026-12-20T00:00:00Z
at 2026-12-19T23:59:59Z → eligible if all other checks pass
at 2026-12-20T00:00:00Z → expired
~~~

Không `Thread.sleep` chờ expiry. Dùng `Instant` và timezone/clock rõ ràng; quyết định ở đúng boundary.

## 30. Bài tập thực hành: viết và kiểm một quality gate đáng tin

Mỗi bài yêu cầu **đầu vào rủi ro, bằng chứng kỳ vọng, quyết định và lý do**, không chỉ chọn PASS/FAIL bằng cảm tính.

### Bài 1 — 99% tests pass nhưng payment fail

Một suite 300 tests có 299 pass và `PaymentIdempotencyIT` failed.

**Yêu cầu:** quyết định gate và giải thích vì sao pass rate không được bù safety regression.

**Gợi ý:** `R-PAY-001` tier critical → BLOCK, ghi first failure/provider ledger.

### Bài 2 — Critical test bị disabled

`OrderAuthorizationIT` có `@Disabled` vì flaky, tất cả tests khác pass.

**Yêu cầu:** phân biệt missing critical coverage với expected skip.

**Gợi ý:** thiếu waiver được policy cho phép → BLOCK; tìm replacement coverage, owner.

### Bài 3 — Maven báo build success nhưng 0 IT

`mvn verify` exit 0, Failsafe XML không có, selection ghi `messaging-it`.

**Yêu cầu:** thiết kế discovery validation.

**Gợi ý:** expected logical IDs, `failIfNoTests`, XML/actual executed count → BLOCK.

### Bài 4 — Docs-only PR và required check pending

Workflow có `paths: ['src/**']`, branch protection yêu cầu `integration-gate`.

**Yêu cầu:** thiết kế always-on check không cần chạy Testcontainers trên docs-only.

**Gợi ý:** selector trả `DOCS_ONLY_APPROVED` và gate xuất result có reason.

### Bài 5 — Một shard missing

Bốn shards được lên kế hoạch, chỉ ba report XML được upload.

**Yêu cầu:** chẩn đoán và quyết định.

**Gợi ý:** so expected shard manifest với actual, `MISSING_SHARD` → BLOCK.

### Bài 6 — Trộn SHA khi aggregate

Job DB chạy commit A, job Kafka chạy commit B; aggregator gom cả hai.

**Yêu cầu:** design provenance validation.

**Gợi ý:** same candidateSha/image digest; mismatch BLOCK.

### Bài 7 — Rerun critical lần hai xanh

Payment test fail do hai charges trong provider journal ở attempt 1, attempt 2 pass.

**Yêu cầu:** có thể tự merge không?

**Gợi ý:** giữ first failure evidence, định mức critical, không auto PASS chỉ vì rerun.

### Bài 8 — Noncritical waiver đã hết hạn

Waiver cho cache projection expired 00:00 UTC, test fail 00:01.

**Yêu cầu:** đánh giá waiver.

**Gợi ý:** invalid, BLOCK hoặc REVIEW theo policy mới; không tự gia hạn.

### Bài 9 — Người sửa PR tự đổi risk tier

Feature PR sửa `PaymentRetryService` và đổi `R-PAY-001` từ critical thành low.

**Yêu cầu:** nêu governance controls.

**Gợi ý:** protected policy, independent owner review, effective version, no self-approval.

### Bài 10 — Docker daemon unavailable

Không một Testcontainer nào start, unit tests pass.

**Yêu cầu:** phân loại kết quả và gate.

**Gợi ý:** INFRA_FAILED, missing required evidence, BLOCK và điều phối platform owner.

### Bài 11 — Report mismatch với exit code

JUnit XML có failure nhưng shell script dùng `|| true`, job status success.

**Yêu cầu:** xác định nguồn truth và phát hiện mâu thuẫn.

**Gợi ý:** parse raw XML/test outcome; `CONTRADICTORY_RESULT` → BLOCK.

### Bài 12 — Cross-tenant security test yếu

Test assert HTTP 403 nhưng không kiểm DB side effects.

**Yêu cầu:** nâng oracle theo risk.

**Gợi ý:** test unauthorized request, committed DB unchanged, event rejection completion khi async.

### Bài 13 — Kafka ACK được coi là DONE

Test `consumer-replay-it` chỉ assert producer `send().get()` completed.

**Yêu cầu:** sửa coverage contract.

**Gợi ý:** committed processed ledger, business effect count, idempotency on replay.

### Bài 14 — Gradle task UP-TO-DATE

Required `integrationTest` được Gradle skip do cache, không có test execution evidence của candidate.

**Yêu cầu:** phân loại và policy.

**Gợi ý:** cache provenance/allowed policy hoặc require rerun, không tự count executed.

### Bài 15 — Merge queue kết hợp hai PRs

Hai PR riêng PASS, merge group fail Flyway migration.

**Yêu cầu:** gate nào chặn merge?

**Gợi ý:** subscribe merge-group event, run broad/full on merged candidate.

### Bài 16 — Release với wrong image digest

Integration report PASS SHA A, release image digest được rebuild sau dependency update.

**Yêu cầu:** có đủ evidence không?

**Gợi ý:** BLOCK provenance mismatch, test exact digest.

### Bài 17 — Shadow selector bỏ sót test

Nightly full trên cùng SHA phát hiện failure ở consumer mà PR selector không chọn.

**Yêu cầu:** tính selection miss, hành động sửa.

**Gợi ý:** reverse dependency graph, risk map update, shadow compare, gate fallback.

### Bài 18 — Quarantine payment test

Team muốn quarantine `PaymentSafetyIT` 30 ngày không owner/expiry/coverage thay thế.

**Yêu cầu:** đánh giá policy.

**Gợi ý:** không hợp lệ, critical invariant missing → BLOCK.

### Bài 19 — Waiver được approve nhưng sai stage

Waiver hợp lệ cho PR cache lag nhưng được đưa vào release gate.

**Yêu cầu:** quyết định.

**Gợi ý:** waiver scope mismatch → BLOCK; human approval không vượt chính sách stage.

### Bài 20 — CI canceled trong lúc cleanup

Kafka worker vẫn chạy, job mới dùng cùng Redis key.

**Yêu cầu:** test isolation và decision.

**Gợi ý:** canceled không pass, resources test-owned, cleanup bounded, late-write diagnostics.

### Bài 21 — Missing nightly nhưng dashboard xanh

Last successful full integration run là 4 ngày trước.

**Yêu cầu:** freshness metric và release rule.

**Gợi ý:** required lastCompletedSha/UTC age, missed-run alert, stale evidence không tự pass.

### Bài 22 — Viết pure policy reducer

Input gồm candidate SHA, expected shards, report outcomes, required logical IDs, waivers.

**Yêu cầu:** trả `PASS/BLOCK/REVIEW_REQUIRED` với all reason codes.

**Gợi ý:** validate provenance/completeness trước; hard critical conditions; no auto waiver for missing XML.

### Bài 23 — Kiểm reducer khi 1000 low tests pass

Một critical test fail cùng 1.000 low tests pass.

**Yêu cầu:** viết unit test chứng minh risk score không làm PASS.

**Gợi ý:** `criticalFailure > 0` luôn BLOCK theo policy.

### Bài 24 — Phân biệt regression và infrastructure

Order confirmation test timeout. Kafka Testcontainer running, nhưng consumer chưa assigned.

**Yêu cầu:** evidence nào cần để phân loại và sửa?

**Gợi ý:** topic/group assignment, producer ACK, committed DB/outbox, listener readiness; không tăng timeout vô hạn.

## 31. Checklist review trước khi bật required integration quality gate

### 31.1. Rủi ro và policy

- [ ] Có risk register theo invariant, severity, owner và business impact.
- [ ] Mỗi critical invariant có logical test ID và oracle rõ.
- [ ] Test coverage mô tả boundary thật, không chỉ tên class.
- [ ] Critical failures/missing evidence không bị bù bằng average pass rate.
- [ ] Các thresholds/tiers được duyệt trước failure.
- [ ] Policy được versioned, review và bảo vệ khỏi PR tự hạ mức.
- [ ] Các event/phases PR, merge queue, main, release có scope riêng.
- [ ] Unknown impact/diff error có broad fallback hoặc BLOCK.
- [ ] Docs-only skip có explicit approved reason, không silent empty scope.
- [ ] Critical risks không bị chuyển hết sang nightly chỉ vì chậm.

### 31.2. Test discovery và evidence

- [ ] Selected lanes có expected logical test IDs.
- [ ] Class naming, JUnit tags, Maven/Gradle filters khớp với catalog.
- [ ] Kiểm actual executed count và exact required IDs.
- [ ] Selected lane 0 tests không được PASS.
- [ ] All skipped/disabled selected tests không được tính passed.
- [ ] Failsafe `verify` goal được chạy trong Maven integration lane.
- [ ] Gradle `NO-SOURCE`/`UP-TO-DATE`/cache semantics được phân biệt.
- [ ] Test reports được parse/validate bằng parser, không chỉ grep.
- [ ] JUnit XML malformed/missing bị coi là thiếu evidence.
- [ ] Failures/errors/skips được phân biệt trong test outcome.
- [ ] Report chứa module/lane/shard/test/attempt IDs và SHA.
- [ ] Test producer ACK không thay bằng chứng consumer DB commit.
- [ ] Stateful provider ledger kiểm business charges, không chỉ HTTP attempts.
- [ ] Authorization negative test kiểm no-side-effect sau processing completion.
- [ ] PostgreSQL, Kafka, Redis, Testcontainers versions/profile phù hợp risk.

### 31.3. Tổng hợp kết quả và quality gate

- [ ] Có manifest expected jobs/shards độc lập với artifacts nhận được.
- [ ] Mất shard/cancel/timeout không bị tính PASS.
- [ ] Reports chỉ dùng từ đúng candidate SHA/ref/digest.
- [ ] Gate đọc raw XML/test outcome dù CI job `continue-on-error`.
- [ ] Critical hard conditions được đánh giá trước metrics tổng.
- [ ] Required failures không waiver → BLOCK.
- [ ] Waiver chỉ áp dụng đúng risk/test/stage/SHA và chưa hết hạn.
- [ ] Reviewer có thẩm quyền độc lập, policy không cho self-approval critical.
- [ ] `REVIEW_REQUIRED` chưa có approval không mở merge/deploy.
- [ ] Decision output có status, reason codes và evidence references.
- [ ] Không overwrite first failure bằng final rerun green.
- [ ] Quarantined tests có owner, issue, expiry và replacement coverage khi cần.
- [ ] Gate luôn xuất check cho required PR/merge-group refs.
- [ ] Branch protection job name và reusable workflow được rehearsal.

### 31.4. CI, hạ tầng và bảo mật

- [ ] Infrastructure/selector/reporting errors khác functional regression.
- [ ] CI Docker runtime/Testcontainers readiness được kiểm.
- [ ] PostgreSQL migrations/fixture commit đúng với async tests.
- [ ] Kafka listener assignment được đồng bộ trước trigger khi cần.
- [ ] Resource ownership theo testRunId/tenant/topic/group/key rõ.
- [ ] Background tasks được stop/settle trước fixture cleanup.
- [ ] Runner/token có least privilege, PR untrusted không có prod secrets.
- [ ] Trusted policy evaluation không dựa vào file PASS do PR tự giả tạo.
- [ ] Logs/JSON/XML diagnostics được redacted và bounded.
- [ ] JUnit/artifact uploads có retention/permissions phù hợp.
- [ ] CI job outer timeout có headroom cho report/cleanup.
- [ ] Artifact/report upload failure không che test failure gốc.
- [ ] GitHub/GitLab/Jenkins event/job semantics được thử thực tế.
- [ ] Canceled run trên SHA cũ không bù results cho SHA mới.
- [ ] Không để CI path filters khiến required check pending.
- [ ] Manual override có audit và không bypass release gate tùy tiện.

### 31.5. Vận hành và kiểm chính gate

- [ ] Pure evaluator có tests happy path, critical fail, missing shard và wrong SHA.
- [ ] Có tests zero-tests green, disabled test, expired waiver và unknown selector.
- [ ] Rehearsal intentional test failure xác minh branch protection BLOCK.
- [ ] Rehearsal report missing và runner canceled.
- [ ] Main/nightly/release gate có owner xử lý failures.
- [ ] Nightly freshness/missed-run monitor không coi “không đỏ” là PASS.
- [ ] Selection miss/false PASS/false BLOCK được đo và triage.
- [ ] Flaky rerun giữ evidence lần đầu, không unlimited retries.
- [ ] Quarantine debt/waiver expiry được monitor.
- [ ] CI runtime/resource cost đo trước khi tăng shards hoặc cắt tests.
- [ ] Có fallback switch về broad/full nếu selector regression.
- [ ] Có policy version và decision artifact để audit kết luận cũ.

## 32. Tổng kết

**Quality gate theo kết quả và rủi ro không phải một công thức “bao nhiêu phần trăm test xanh”**. Nó là một hợp đồng chứng cứ: những bất biến nghiệp vụ nào phải được bảo vệ, kiểm thử nào thực sự xác minh chúng, báo cáo nào đầy đủ và đáng tin, và điều kiện nào cho phép tiếp tục hay bắt buộc dừng.

Một chuỗi quyết định tốt gồm: **candidate SHA/artifact → risk catalog → required invariant/test scope → JUnit + Spring + Testcontainers execution → report completeness/provenance validation → severity/waiver evaluation → PASS, BLOCK hoặc REVIEW_REQUIRED → artifact/diagnostics/audit**.

Không có required test không phải test pass. Kafka ACK không đồng nghĩa consumer commit; HTTP 202 không đồng nghĩa worker hoàn tất; retry xanh không xóa first critical failure; một waiver hợp lệ cho rủi ro thấp không được áp dụng cho critical payment/security. Khi hạ tầng lỗi, báo **không đủ bằng chứng** thay vì gọi regression chưa được xác minh; gate vẫn không được cho qua các điều kiện bắt buộc.

Triển khai từ risk workshop và shadow evaluator, bảo vệ critical invariants trước, mở rộng impact selection có fallback, rồi kiểm chính reducer/CI workflow qua các tình huống missing shard, malformed report, canceled run và wrong SHA. Giữ policy có chủ, exception có hạn và evidence có thể đọc được nhưng không lộ secrets.

**Một quality gate đáng tin không hứa rằng mọi bug đã biến mất; nó chứng minh rằng các rủi ro được chấp nhận đã có mức kiểm chứng phù hợp, các rủi ro không được phép vượt qua đã bị chặn, và mọi quyết định đều có thể truy nguyên từ kết quả kiểm thử tích hợp thực sự.**
