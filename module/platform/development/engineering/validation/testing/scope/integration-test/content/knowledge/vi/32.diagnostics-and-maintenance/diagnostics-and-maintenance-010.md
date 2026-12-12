# Quản lý người phụ trách, test bị cách ly và thời hạn xử lý

## 1. Một integration test đỏ thuộc trách nhiệm của ai?

Giả sử một repository Spring Boot có 420 kiểm thử tích hợp, chạy trên CI với PostgreSQL, Kafka, Redis, HTTP stub và Testcontainers. Mỗi lần pipeline đỏ, ba đội cùng đưa ra nhận định:

- Đội Order: “Kafka consumer đôi khi không nhận record; đó là lỗi runner”.
- Đội Platform: “Container vẫn chạy, test của Order phải sửa”.
- Đội QA: “Đã rerun xanh, hãy cách ly test này để khỏi cản PR”.

Sau hai tuần, `OrderEventIT.shouldUpdateOrderAfterPayment` được đánh dấu `@Disabled`, hàng trăm PR xanh nhưng một regression consumer thật không bị phát hiện. Issue không có chủ sở hữu, ngày xử lý ghi “sớm nhất có thể”, không còn evidence từ lần lỗi đầu.

Vấn đề không chỉ là test flaky. **Thiếu cơ chế chịu trách nhiệm (ownership), quyết định cách ly có kiểm soát (quarantine) và thời hạn khắc phục có thể cưỡng chế (deadline/expiry)** đã biến một báo cáo đỏ thành một khoảng trống kiểm thử.

Bài này thuộc chương **Chẩn đoán và bảo trì**, trong module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`: thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trên CI.

**Mục tiêu học tập:** khi hoàn thành, bạn có thể gắn owner cho từng test/risk, phân loại failure theo evidence, quyết định khi nào được cách ly, viết quarantine record có phạm vi và ngày hết hạn, bảo vệ quality gate trước missing coverage, đặt SLA/SLO xử lý phù hợp, tự động cảnh báo và tái nhập test vào required suite với tiêu chí kiểm chứng rõ.

## 2. Ba khái niệm cốt lõi không được nhập làm một

| Khái niệm | Câu hỏi quản trị | Sản phẩm đầu ra |
| --- | --- | --- |
| **Ownership** | Ai phải phản hồi, điều tra và chịu trách nhiệm khôi phục coverage? | Primary owner + backup + escalation |
| **Quarantine** | Test có được tạm rời required gate không, trong phạm vi nào và vì sao? | Quyết định giới hạn rủi ro, có approval |
| **Deadline** | Khi nào phải triage, sửa, xác minh và hết hạn ngoại lệ? | UTC timestamps, SLA, escalation, expiry |

Một test thất bại không tự động là flaky. Một flaky test không tự động có quyền quarantine. Một test đang quarantine không có nghĩa được xóa khỏi repository hoặc bị bỏ theo dõi. Và một issue được tạo ra không đồng nghĩa đã có người chịu trách nhiệm.

### 2.1. Test outcome và tình trạng quản trị khác nhau

~~~text
JUnit outcome: FAILED / PASSED / SKIPPED / ERRORED
Investigation: NEW / TRIAGING / ROOT_CAUSE_KNOWN / FIXING
Quarantine: NONE / REQUESTED / APPROVED / ACTIVE / EXPIRED / REVOKED
Delivery gate: PASS / BLOCK / REVIEW_REQUIRED
~~~

Cần lưu các chiều riêng. `QUARANTINED` không nên được ghi đè lên `FAILED` trong test report để biến lịch sử thành xanh. Quality gate quyết định liệu hiện tại có đủ bằng chứng cho critical invariants, dựa trên kết quả thật cùng ngoại lệ hợp lệ.

### 2.2. Thí dụ quyết định khác nhau

| Tình huống | Ownership | Quarantine | Gate |
| --- | --- | --- | --- |
| Payment double-charge fail lặp lại | Payments chịu trách nhiệm | Không mặc định cho phép | BLOCK critical |
| Test DB fail do fixture chưa commit | Team sở hữu test, Platform hỗ trợ | Có thể không cần, sửa ngay | BLOCK khi required |
| Kafka integration flaky 1/20, chưa rõ nguyên nhân | Messaging + test owner | REQUESTED, chưa ACTIVE | BLOCK cho đến approval |
| Report UI noncritical diff metadata, có test thay thế | Reporting | Có thể ACTIVE có expiry | Theo policy/approved risk |
| Missing JUnit XML do runner OOM | CI Platform | Không quarantine một test chưa chạy | BLOCK evidence missing |

Điểm quan trọng: owner chịu trách nhiệm triage **không nhất thiết là đội gây ra bug**. Chủ sở hữu cần điều phối đến khi nguyên nhân được xác nhận.

## 3. Bối cảnh xuyên suốt: đặt hàng và thanh toán bất đồng bộ

Một hệ thống minh họa:

~~~mermaid
flowchart LR
    T[JUnit integration test] --> API[Order API]
    API --> DB[(PostgreSQL orders / outbox)]
    DB --> R[Outbox relay]
    R --> K[(Kafka)]
    K --> C[Order consumer]
    C --> P[Payment HTTP simulator]
    C --> DB
    C --> RD[(Redis projection)]
    T -. read-only evidence .-> DB
    T -. read-only evidence .-> RD
    T -. read-only evidence .-> P
~~~

Bộ test có:

- `OrderCreationIT`: HTTP 202 → order/outbox commit atomically.
- `OrderEventIT`: outbox → Kafka → consumer → trạng thái order đổi.
- `PaymentIdempotencyIT`: retry sau response lost không tạo double charge.
- `InventoryConcurrencyIT`: hai requests đồng thời không oversell.
- `OrderProjectionIT`: Redis/read API hội tụ theo version.
- `TenantAuthorizationIT`: request tenant khác không gây business side effect.

Nếu `OrderEventIT` fail ngẫu nhiên, quyết định quản trị phải dựa trên việc nó bảo vệ **ranh giới/rủi ro nào**, không chỉ thời gian chạy hoặc mức độ khó chịu của developer.

### 3.1. Những nguyên nhân rất khác nhau nhưng cùng thấy timeout

~~~text
ConditionTimeoutException:
Expected order status CONFIRMED, observed PENDING after 12s.
~~~

Nó có thể là:

1. Consumer chưa assigned partition khi producer gửi.
2. Fixture nằm trong transaction `@Transactional` chưa commit.
3. Redis projection stale, trong khi PostgreSQL đã CONFIRMED.
4. Worker crash sau payment side effect trước DB update.
5. Một test song song đã dùng chung topic/consumer group.
6. Test đọc lại JPA entity được cache trong persistence context.
7. Runner bị CPU/memory contention, hệ thống xử lý thật sự quá deadline.
8. Logic consumer/regression sản xuất mất event.

Không thể dùng một dòng timeout để kết luận “chỉ flaky infrastructure”. Khi nguyên nhân chưa rõ, vẫn cần owner và kiểm soát rủi ro.

### 3.2. Vai trò của SERVICE_NAME trong quản trị test

Trong phạm vi `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, ownership phải bao phủ **boundary thực**: HTTP, Spring Security, JPA/transaction, Testcontainers Postgres, broker, Redis và HTTP external service stubs. Không chỉ hỏi “ai tạo test file” mà phải hỏi “ai sở hữu invariant nó bảo vệ và ai có thể sửa fixture/infra”.

## 4. Ownership model: một accountable owner và nhiều bên hỗ trợ

Một mô hình dễ vận hành:

| Vai trò | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Accountable test owner** | Nhận alert, triage, theo dõi deadline, khôi phục test | Order service team |
| Risk/domain owner | Quyết định mức độ critical, chấp nhận/không chấp nhận coverage gap | Payments lead/security |
| CI/platform owner | Runner, Docker, shared pipeline, report completeness | Developer platform |
| Supporting service owner | Kafka config, Redis, external test stub theo subsystem | Messaging platform |
| Reviewer/approver | Phê duyệt quarantine hợp lệ và kiểm soát độc lập | Tech lead / quality council |
| Backup/on-call | Nhận việc khi primary owner vắng mặt | Team rotation |
| Escalation owner | Giải quyết quá SLA, yêu cầu resource hoặc rollback scope | Engineering manager |

**Một test phải có một primary accountable owner rõ ràng**, dù lỗi có thể liên quan nhiều đội. Người này không bị mặc định quy kết là tác giả bug; nhiệm vụ trước tiên là đưa failure tới đúng nơi và không để mất coverage.

### 4.1. Ai sở hữu test khi code được dùng chung?

Ví dụ `common-kafka` thay đổi làm `OrderEventIT` fail. Chủ test Order vẫn chịu trách nhiệm triage ban đầu, tag Messaging platform là contributing owner và chuyển remediation work khi có evidence. Không đổi issue giữa hai teams vô hạn chỉ vì chưa kết luận root cause.

### 4.2. Ownership theo risk mạnh hơn ownership theo thư mục

Một `PaymentIdempotencyIT` nằm trong module `order` nhưng bảo vệ chống double-charge. Payment domain owner phải có tiếng nói đối với quarantine, dù file `src/test/.../order` do Order team sửa.

### 4.3. Một người và một nhóm là hai lớp khác nhau

Có thể registry ghi `ownerTeam=orders` để tránh phụ thuộc một cá nhân lâu dài, và issue hiện tại chỉ định `assignee` cụ thể có availability/backup. Không dùng một mailing list không ai đọc làm “owner” duy nhất. Khi người nghỉ việc/chuyển nhóm, update assignment và contact routing, không mất test inventory.

### 4.4. Owner được kiểm như một invariant của catalog

Nếu test được thêm mà không khai báo risk ID hoặc owner hợp lệ, catalog validation nên báo lỗi hay warning theo giai đoạn rollout; với critical integration test, nên bắt buộc ngay. Một required test không có người chịu trách nhiệm là technical debt vận hành.

## 5. Thiết kế test ownership catalog

Không nên suy owner chỉ từ lỗi cuối cùng trong stack trace. Một registry có version trong repository hoặc hệ thống quản trị giúp truy ra owner của **mọi** test, kể cả test đã rename.

Ví dụ YAML **mang tính minh họa**, không phải định dạng GitHub/GitLab chuẩn:

~~~yaml
schemaVersion: 1
tests:
  - id: order-event-consumer-it
    testClass: com.example.order.OrderEventIT
    suite: messaging-it
    ownerTeam: orders
    backupTeam: messaging-platform
    riskIds:
      - R-MSG-001
      - R-ORD-002
    tier: high
    requiredOn:
      - affected-pr
      - main
      - release
    evidence:
      - committed-order-row
      - processed-event-ledger

  - id: payment-idempotency-it
    testClass: com.example.payment.PaymentIdempotencyIT
    suite: payment-it
    ownerTeam: payments
    backupTeam: finance-platform
    riskIds: [R-PAY-001]
    tier: critical
    requiredOn:
      - payment-pr
      - merge-group
      - release
    evidence:
      - provider-successful-charge-ledger
~~~

### 5.1. Vì sao cần stable logical ID?

Tên class, package, tag có thể thay khi refactor. Nếu issue chỉ ghi `OrderEventIT.java` rồi file rename, CI report và dashboard có thể mất liên kết. Stable logical `order-event-consumer-it` nối test catalog, lịch sử failure, owner, quarantine record và risk coverage qua thời gian.

### 5.2. Catalog nên được kiểm tự động

Các điều kiện:

- ID không trùng.
- `ownerTeam` tồn tại trong allowed team registry/contact route.
- Với critical risk, có owner và approved evidence oracle.
- Class/method mapping tương ứng test discovery của build hiện tại.
- Nếu một test bị xóa/rename, catalog được cập nhật và reviewed.
- `requiredOn` không trống cho critical risk.
- Không có quarantine reference mồ côi tới ID đã xóa.

Một bảng đẹp nhưng không được đối chiếu với JUnit discovery có thể tạo coverage ảo.

### 5.3. CODEOWNERS chỉ là một công cụ hỗ trợ

CODEOWNERS có thể tự yêu cầu code reviewers cho test folders hoặc policy files, nhưng một file có nhiều domain risks không nhất thiết được giải quyết bằng glob. Risk-owner approval và runtime incident assignee vẫn cần explicit registry/process; không coi tên reviewer GitHub là trạng thái issue đã được nhận.

### 5.4. Không đặt sensitive contacts vào public artifact

Có thể công bố team slug công khai nội bộ, không phải số điện thoại cá nhân, token của PagerDuty, email private escalation hay raw secrets trong CI logs. Routing thực nên qua hệ thống quyền truy cập phù hợp.

## 6. Khi CI đỏ: quy trình tiếp nhận và triage chuẩn

Một dòng xử lý hiệu quả:

~~~mermaid
flowchart TD
    A[CI test failure] --> B[Capture first-failure evidence]
    B --> C[Find logical test ID and primary owner]
    C --> D{Environment or test executed?}
    D -->|No| E[Infra or discovery incident]
    D -->|Yes| F[Inspect invariant and actual effects]
    E --> G[Assign responsible team and due time]
    F --> H{Deterministic regression?}
    H -->|Yes| I[Fix code / gate stays blocking]
    H -->|Unknown or flaky| J[Root-cause investigation]
    J --> K{Quarantine eligibility?}
    K -->|No| I
    K -->|Yes| L[Request risk-based approval]
    L --> M[Time-bound quarantine or reject]
    M --> N[Repair, verify, reinstate]
    I --> N
~~~

### 6.1. Bước đầu tiên: giữ evidence từ lần fail đầu

Tối thiểu lưu:

- `testRunId`, commit SHA, branch/ref, CI run URL và lane/shard.
- Test ID, risk ID, ownerTeam, last expected/actual assertion.
- JUnit XML/stack trace đã sanitize.
- Spring context/profile, JDK/build, Testcontainers image versions.
- Timestamps UTC và deadline bị vượt.
- Correlation IDs `orderId/eventId/paymentIntentId/tenantId`.
- PostgreSQL authoritative state/outbox/consumer ledger, Redis projection hoặc HTTP stub journal khi có liên quan.
- First failure artifacts **trước khi** rerun hoặc cleanup fixture.

Không dump raw Kafka payload, JWT, database passwords hoặc PII. Artifact retention/access policy phải đáp ứng môi trường và thời gian điều tra.

### 6.2. Triage theo trạng thái, không đoán bằng cảm giác

| Triệu chứng | Evidence cần phân biệt | Nguyên nhân có thể |
| --- | --- | --- |
| Docker refused | Docker daemon/container startup logs | Runner misconfigured |
| 0 test executed | Failsafe/Gradle discovery report | Tag/pattern mismatch |
| API returns 403 | Security context + committed DB effects | Expected deny hay regression |
| Kafka ACK, DB unchanged | Consumer assignment + ledger | Consumer not ready/rollback |
| Order DB confirmed, Redis pending | DB version + Redis version | Cache convergence lag |
| Two HTTP payment requests | Provider charge ledger | Retry hợp lệ hay double-charge |
| Flaky only under parallelism | Unique IDs/topics/schema + timing | Shared state/race |
| Fail only on nightly | Runtime/JDK/DB version matrix | Compatibility drift |

### 6.3. Chủ test không được tự động đổ lỗi cho infra

Một test lỗi do `@Transactional` giữ fixture chưa commit là lỗi test design, không phải Docker “chậm”. Một Kafka consumer bị race vì `auto.offset.reset=latest` là vấn đề readiness/semantics, không thể chữa bằng unlimited reruns. Owner cần điều tra causal checkpoints.

### 6.4. Incident có thể chuyển owner, nhưng phải có handoff

Khi bằng chứng xác nhận Platform bug, chuyển remediation issue cho Platform với timeline, artifacts, triage notes và deadline. Vẫn giữ một chủ sở hữu coverage (domain team) chịu trách nhiệm theo dõi test được bật lại; không để issue “assigned platform” rồi mất liên kết với missing protection.

## 7. Flaky test là gì, và không phải là gì?

Một test được coi là **flaky** khi trên cùng logical source/config và tương đương environment, kết quả có thể pass/fail giữa những executions không có thay đổi business logic liên quan. Flakiness là một mô tả hiện tượng, **không phải root cause**.

### 7.1. Những tình huống dễ bị gán nhầm flaky

- **Deterministic regression:** test pass trên main trước, luôn fail ở PR mới.
- **Test data pollution:** chỉ fail khi cả suite chạy do shared fixture.
- **Infra instability:** Kafka container không bootstrap được.
- **Scheduling race:** consumer chưa assigned khi event publish.
- **Business concurrency bug:** hai requests tạo duplicate charges hiếm gặp.
- **Reporting failure:** test thực sự pass nhưng JUnit XML bị mất.
- **Wrong oracle:** test đòi exactly-once delivery thay vì exactly-once effect.

Mọi loại có thể xuất hiện ngẫu nhiên trong CI, nhưng cách sửa và quyết định quarantine rất khác.

### 7.2. Rerun pass chưa chứng minh không có regression

~~~text
commitSha=abc123
attempt1=FAILED OrderEventIT
attempt2=PASSED OrderEventIT
normalized=FLAKY_RERUN_PASS
firstFailureEvidence=preserved
owner=orders
~~~

Đây là tín hiệu cần điều tra. Với security/payment/concurrency safety, một lần failure có thể cho thấy bug race thật; rerun PASS không được xóa failure evidence hoặc tự cho merge.

### 7.3. Đo flaky rate có nghĩa

Có thể ước tính theo một tập runs tương đương:

~~~text
first-attempt fail then same-SHA rerun pass = intermittent signal
flakeRateEstimate = intermittentRuns / comparableRuns
~~~

Ghi rõ sample size, thời gian, môi trường và confidence. Một tỷ lệ `1/20` chưa chứng minh xác suất thực đúng 5%; sample nhỏ và runner state khác có thể làm sai lệch. Dùng tỷ lệ để ưu tiên triage, không để tự động hạ risk tier.

### 7.4. Nguyên nhân phổ biến trong Spring/Testcontainers

- `@DirtiesContext` hoặc dynamic properties khiến context cache bị phá không chủ đích.
- Container lifetime theo class nhưng Spring ApplicationContext được reuse với port cũ.
- `@Transactional` trong test khiến worker thread không thấy uncommitted rows.
- Dùng `Thread.sleep` thay Awaitility/condition-based readiness.
- Kafka listener chưa assigned hoặc shared consumerGroup với test khác.
- Redis keys không có prefix run ID, còn TTL từ run trước.
- Test fixture chạy multi-thread/parallel mà cleanup trước background completion.
- HTTP MockWebServer request journal bị đọc mang tính destructive.

Quản owner/quarantine chỉ hữu ích khi nó dẫn tới sửa **đúng nguyên nhân**, không chỉ tăng timeout.

## 8. Quarantine nghĩa là gì và không có nghĩa gì?

**Quarantine** là sự tách biệt **có thời hạn và được phê duyệt** một test không ổn định ra khỏi một hoặc vài quality gates, trong khi vẫn tiếp tục chạy/ghi nhận nó ở lane riêng khi khả thi.

Quarantine *không phải*:

- Xóa test khỏi repository.
- Đánh `@Disabled` vô hạn và coi như đã giải quyết.
- Sửa JUnit XML `FAILED` thành `PASSED`.
- Cho phép một critical invariant mất hết kiểm soát.
- Một quyết định đơn phương của người đang bị test chặn.
- Cách xóa lịch sử flaky/rerun failure.

### 8.1. Các hình thức cách ly

| Hình thức | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| Separate nonblocking quarantine lane | Test vẫn được chạy và thu report | Cần triage nếu lane liên tục fail |
| Exclude khỏi PR required, giữ main/nightly | Giảm PR chặn tạm thời | Khoảng trống trước merge |
| Reduce concurrency for flaky test | Giữ test required nhưng chạy isolated | Tốn runtime, có thể che shared-state bug |
| Temporarily increase bounded wait sau đo latency | Không bỏ coverage | Có thể che liveness regression |
| `@Disabled` có deadline và catalog | Test không chạy nên thiếu evidence | Khó phục hồi và dễ bị quên |

Ưu tiên cách ly **để quan sát được test**, không biến nó thành missing tests vĩnh viễn. Một test còn chạy ở quarantine lane giúp biết fix có hiệu quả và không để ownership biến mất.

### 8.2. Quarantine là rủi ro còn lại, không phải trạng thái kỹ thuật

Một issue phải nói rõ “Trong thời gian cách ly, invariants nào chưa được gate bảo vệ?”. Ví dụ `OrderProjectionIT` bị cách ly có thể khiến PR không còn kiểm version monotonicity; cần alternative contract/smoke assertion và monitoring phù hợp nếu muốn chấp nhận tạm.

### 8.3. Tách quarantine vì test defect và vì product defect

Nếu test deterministic fail do bug production, quarantine nó có thể che regression. Nếu test bị lỗi teardown do shared MockWebServer journal, có thể tạm cách ly **với mitigation và deadline** nếu risk low/medium. Cần kết luận có evidence hoặc ghi rõ uncertainty; unknown root cause phải đánh giá nghiêm, không tự cho phép.

## 9. Điều kiện đủ để yêu cầu quarantine

Một **yêu cầu**, chưa phải approval, tối thiểu chứa:

1. Stable logical test ID, owner, risk IDs/tier.
2. First failure run/SHA/links và evidence đã giữ.
3. Tần suất và cách tái hiện flakiness, sample size.
4. Giả thuyết root cause và việc đã thử.
5. Risk exposure khi bỏ test khỏi gate nào.
6. Coverage thay thế hoặc mitigation trong thời gian chờ.
7. Lý do tại sao không thể sửa ngay và chi phí gate BLOCK.
8. Phạm vi PR/main/release và commit/branch nếu cần.
9. Ngày bắt đầu, expiry UTC, các mốc triage/remediation.
10. Người duyệt độc lập theo mức rủi ro và phương án re-enable.

**Không đủ thông tin → trạng thái REQUESTED, không ACTIVE.**

### 9.1. Quy tắc quyết định theo risk

| Tier | Thông lệ khuyến nghị |
| --- | --- |
| Critical | Không quarantine nếu mất invariant protection; giữ BLOCK cho đến khi có coverage thay thế đủ mạnh và approval risk owner theo policy |
| High | Chỉ cân nhắc khi root cause/mitigation rõ, thời hạn ngắn, reviewer được chỉ định |
| Medium | Có thể tạm chuyển nonblocking lane kèm owner/expiry/monitoring |
| Low | Có thể quarantine phạm vi hẹp, nhưng không indefinite |

Đây là khung minh họa; policy mỗi tổ chức phải xác định ai có quyền và loại rủi ro nào hoàn toàn không waiver. Không có điểm số trung bình nào làm double-charge thành low risk.

### 9.2. Một lần lỗi có thể đủ để chặn

Nếu `PaymentIdempotencyIT` thấy hai successful provider charges cho cùng intent chỉ một lần, đó có thể là bug nghiêm trọng chứ không phải dữ liệu nhiễu. Dừng merge/release theo critical gate, điều tra và thêm fault injection regression; đừng yêu cầu “flaky 3 lần” mới công nhận.

### 9.3. Quarantine scope càng hẹp càng tốt

Nếu chỉ có scenario `OrderProjectionIT.cacheExpiresAcrossRestart` flaky, không loại toàn bộ class `OrderProjectionIT` khi các tests còn lại ổn. Nếu chỉ flaky trên Windows runner JDK 21, đừng bỏ nó khỏi Linux/PostgreSQL integration matrix. Scope phải theo logical ID, môi trường, event lane và expiry.

## 10. Quarantine record: định dạng để người và CI đều đọc được

Một registry có thể chứa các records đã duyệt, version-controlled cùng policy. Ví dụ minh họa:

~~~yaml
schemaVersion: 1
quarantines:
  - id: Q-2026-042
    logicalTestId: order-event-consumer-it
    riskIds: [R-MSG-001]
    severity: high
    ownerTeam: orders
    assignee: assigned-through-issue-tracker
    reviewerTeam: quality-platform
    issue: "ENG-842"
    firstFailureRun: "ci-32481"
    firstFailureSha: "abc1234"
    reasonCode: KAFKA_ASSIGNMENT_RACE_UNDER_INVESTIGATION
    hypothesis: "Listener subscription may be late on shared runner"
    scope:
      stages: [pull-request]
      platforms: [linux]
      excludedTestIds: [order-event-consumer-it]
    mitigatingTests:
      - order-outbox-tx-it
      - consumer-replay-smoke-it
    observedFlake:
      attempts: 30
      intermittentFailures: 3
    decision:
      state: APPROVED
      approvedByRole: independent-quality-owner
      approvedAtUtc: "2026-12-12T03:00:00Z"
    milestones:
      triageDueAtUtc: "2026-12-13T12:00:00Z"
      fixDueAtUtc: "2026-12-17T12:00:00Z"
      expiresAtUtc: "2026-12-19T00:00:00Z"
    reporting:
      quarantineLane: integration-quarantine
      alertOnFailure: true
      keepFirstFailureEvidence: true
~~~

Đây là **mẫu dữ liệu giáo dục**, không phải file do worker tự tạo và không phải schema của JUnit/GitHub có sẵn. Production implementation cần validate referential integrity, người phê duyệt, revoke status, timezone và scope chống wildcard. Các thời điểm chỉ minh họa.

### 10.1. Không lưu mỗi ngày hết hạn

`expiresAtUtc` là hard cutoff cho quyền cách ly. `triageDueAtUtc` là thời hạn xác định giả thuyết nguyên nhân; `fixDueAtUtc` là thời hạn sửa và chuẩn bị verify. Nếu chỉ có expiry, team có thể không làm gì trong cả khoảng rồi vội xin gia hạn.

### 10.2. Scope xác định chính xác coverage được nới

`stages: [pull-request]` không cho phép skip cùng test ở merge queue/main/release. `excludedTestIds` không được chứa tests khác ngoài record. Nếu class rename, quarantine chỉ áp đúng logical ID sau khi catalog mapping xác thực; không nên dùng glob `**/*IT` để vô hiệu hóa hàng loạt.

### 10.3. Approved record không tự là thay đổi risk

Record ghi risk tier và missing coverage; nó không sửa severity trong risk catalog và không làm assertion cũ PASS. Nếu risk critical mà policy cấm quarantine, validator phải bác bỏ dù record có `state: APPROVED`.

### 10.4. Evidence first failure phải sống lâu đủ để sửa

Nếu artifact CI chỉ giữ một ngày nhưng fix deadline bảy ngày, evidence có thể hết hạn trước khi điều tra. Gắn retention/evidence snapshot được sanitized vào issue hoặc artifact store quyền hạn phù hợp với chính sách lưu giữ; tránh sao chép secrets và không dump raw HTTP/Kafka payload.

## 11. Vòng đời cách ly với trạng thái có ý nghĩa

Một state machine hữu ích:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE_REQUIRED
    ACTIVE_REQUIRED --> INVESTIGATING: failure observed
    INVESTIGATING --> FIXING: root cause known
    INVESTIGATING --> QUARANTINE_REQUESTED: eligible risk, evidence
    QUARANTINE_REQUESTED --> ACTIVE_REQUIRED: rejected
    QUARANTINE_REQUESTED --> QUARANTINED: approved + validated
    QUARANTINED --> FIXING: remediation in progress
    FIXING --> VERIFYING: change ready
    VERIFYING --> ACTIVE_REQUIRED: stability + coverage verified
    VERIFYING --> FIXING: still failing
    QUARANTINED --> EXPIRED: expiry reached
    EXPIRED --> ACTIVE_REQUIRED: gate restores protection
    EXPIRED --> QUARANTINE_REQUESTED: new review required
~~~

Trạng thái `ACTIVE_REQUIRED` nghĩa test được đưa vào required selection theo policy, **không** bảo đảm đã pass. `QUARANTINED` nghĩa có record hợp lệ cho đúng scope, không có nghĩa test bị xóa khỏi mọi pipeline.

### 11.1. Các chuyển trạng thái cần kiểm soát

| Từ | Đến | Ai quyết định? | Bằng chứng |
| --- | --- | --- | --- |
| ACTIVE_REQUIRED | INVESTIGATING | CI bot + owner auto assignment | First failure |
| INVESTIGATING | FIXING | Owner/assignee | Root-cause hypothesis |
| INVESTIGATING | REQUESTED | Accountable owner | Risk, mitigation, deadline |
| REQUESTED | QUARANTINED | Independent risk/quality reviewer | Approved scoped record |
| REQUESTED | ACTIVE_REQUIRED | Reviewer reject | Reject rationale |
| QUARANTINED | VERIFYING | Fix author + CI | Fix PR, isolated repeats |
| VERIFYING | ACTIVE_REQUIRED | Test/risk owner | Stable CI + invariants covered |
| QUARANTINED | EXPIRED | Policy automation | UTC expiry reached |
| EXPIRED | REQUESTED | Owner + new reviewer | New justification and mitigation |

Không cho `REQUESTED → QUARANTINED` chỉ bằng comment “được rồi” không có audit/role; không cho `EXPIRED → QUARANTINED` tự động bằng cách sửa expiry không review.

### 11.2. Hai đồng hồ khác nhau

**Business remediation clock:** bao lâu từ first failure đến root cause/fix.  
**Gate exception clock:** bao lâu được phép thiếu required evidence theo waiver.

Một test có thể chưa sửa xong khi expiry đến; gate phải **khôi phục trạng thái chặn**, dù issue vẫn ở FIXING. Deadline quá hạn không làm bug biến mất.

### 11.3. Revoke quarantine ngay khi giả thuyết thay đổi

Một test được cách ly vì cho là flaky setup, nhưng điều tra thấy một duplicate payment effect thật. Reviewer phải revoke/đánh lại tier ngay; không đợi expiry. Gate theo critical policy BLOCK. State machine cần transition `QUARANTINED → REVOKED → ACTIVE_REQUIRED` với audit.

## 12. Quarantine lane: giữ chạy để không đánh mất tín hiệu

Một pattern tốt tách:

~~~text
PR required lane:
    all required tests except narrowly approved quarantine IDs
    critical invariants still protected

Quarantine lane:
    run approved test IDs on same SHA where practical
    report PASS/FAIL/FLAKY without blocking only within approved scope
    publish owner + expiry + age to dashboard
    alert owner when fail or expired

Main/release lane:
    according to independent risk policy
    may still require quarantined test for release
~~~

Một test được tạm loại khỏi PR required không nhất thiết bị loại khỏi `main` hoặc nightly. Quarantine lane có thể giúp quan sát failure rate và xác nhận fix.

### 12.1. Quarantine không có nghĩa JUnit SKIPPED trên mọi run

Nếu test được đánh `@Disabled` trực tiếp, quarantine lane cũng không chạy được. Cách tổ chức thường tốt hơn là dùng selector/tag/profile tách nhóm mà test code vẫn executable. Khi bắt buộc phải `@Disabled` do hạ tầng không chạy được, cần record thiếu observation, fallback smoke coverage và deadline ngắn hơn.

### 12.2. Phạm vi nào còn required?

Nếu test high-risk `OrderEventIT` bị cách ly khỏi PR, các critical invariants khác như outbox atomic commit và payment idempotency vẫn cần required coverage. Không được để selector chỉ gọi một tag `integration` rồi filter cả nhóm với điều kiện bỏ một test.

### 12.3. Không để quarantine lane tự pollute suite chính

Chạy quarantine tests với own tenant IDs, Kafka consumerGroup/topic, Redis namespace và Testcontainers lifecycle. Nếu quarantine test bị flaky do shared state, chạy nó trong cùng resources có thể làm required lane cũng flake.

### 12.4. Quarantine lane fail vẫn cần người đọc

Nonblocking không có nghĩa không có SLA. Owner vẫn nhận alert; nếu test fail liên tiếp hoặc xuất hiện severity mới, escalation. Dashboard phải hiển thị quarantined failures, không đặt nó ngoài màn hình mặc định.

## 13. Mức thời hạn: triage, RCA, fix, verify và expiry

Đặt **nhiều mốc** thay vì một dòng “deadline: ASAP”. Một ma trận SLA minh họa (tùy tổ chức cân chỉnh):

| Risk tier | Owner acknowledge | Initial triage | Workaround/mitigation | Fix/verify mục tiêu | Quarantine tối đa |
| --- | --- | --- | --- | --- | --- |
| Critical | Trong ca trực hiện tại | Trong vài giờ | Ngay, ưu tiên stop release | Khẩn cấp theo incident process | Thường không được mất coverage |
| High | Trong ngày làm việc | 1 ngày làm việc | 1–2 ngày | 3–5 ngày làm việc | Rất ngắn, duyệt độc lập |
| Medium | 1 ngày làm việc | 2 ngày | 3 ngày | Một sprint/đã định ngày | Có hạn và review |
| Low | 2 ngày làm việc | 3–5 ngày | Khi cần | Theo backlog hạn định | Có expiry và owner |

Những con số trên là **ví dụ chính sách**, không phải chuẩn SLA phổ quát. Một cơ sở có yêu cầu tuân thủ nghiêm có thể dùng thời hạn ngắn hơn, không cho quarantine high/critical hoặc escalations đặc biệt.

### 13.1. Deadline bắt đầu từ sự kiện nào?

Khuyến nghị lưu:

~~~text
firstFailureAtUtc
alertCreatedAtUtc
acknowledgedAtUtc
triageStartedAtUtc
rootCauseConfirmedAtUtc
fixMergedAtUtc
verificationCompletedAtUtc
quarantineApprovedAtUtc
quarantineExpiresAtUtc
~~~

Nếu SLA triage tính từ lúc issue được tạo thủ công sau một tuần, số liệu trở nên đẹp giả. Phải xác định source event time và bù các late/missed CI notifications.

### 13.2. Ngày làm việc và UTC phải rõ

SLA “trong một ngày” có thể là 24 giờ liên tục hoặc next business day; ghi policy calendar/timezone rõ. Automated expiry nên dùng offset-aware UTC `Instant`, không dựa vào local DST. Với critical incident, có thể tính liên tục; với low-risk triage, lịch làm việc có thể hợp lý.

### 13.3. Tách fix due với verify due

Fix PR merge không chứng minh test ổn định. `fixDueAtUtc` có thể là mốc code ready; `verifyDueAtUtc` hoặc expiry cần có buffer để chạy repeat tests, parallel suite và full integration. Nếu hết hạn trước verify, gate phải BLOCK thay vì tự kéo dài quarantine.

### 13.4. Không đổi deadline để xoá vi phạm SLA

Một ticket vượt hạn vẫn giữ historical breach dù reviewer đồng ý deadline mới. Lưu previous due, new due, reason, approver, timestamp; đo original SLA và revised target riêng. Không sửa firstFailureAt để “reset tuổi issue”.

## 14. Đặt expiry làm một điều kiện máy kiểm được

Một quarantine chỉ có hiệu lực nếu tất cả predicates đúng:

~~~text
record exists
AND record.approval == APPROVED
AND approver authorized and independent
AND policy allows quarantine for risk tier
AND logical test ID exactly matches
AND candidate stage/ref/environment matches scope
AND current UTC time is before expiresAtUtc
AND mitigation coverage still exists and passes
AND no revocation or superseding critical incident
~~~

Nếu không đạt một điều kiện, CI gate không được tự mặc định skip test. Với test critical bắt buộc, missing evidence/failure → BLOCK.

### 14.1. Biên của expiry

~~~text
expiresAtUtc = 2026-12-20T00:00:00Z
now = 2026-12-19T23:59:59Z → potentially active
now = 2026-12-20T00:00:00Z → expired
~~~

So sánh `now.isBefore(expiresAtUtc)`, không dùng `<=` tùy tiện. Nếu policy dùng ngày cuối thay vì timestamp, phải định nghĩa lúc nào hết hạn theo timezone, không đoán.

### 14.2. Valid waiver không biến missing report thành pass

Nếu Kafka Testcontainer chết và không có test evidence, một quarantine cho `OrderEventIT` chỉ có thể làm thay đổi selection scope theo policy cho PR, không thay việc kiểm readiness/reporting của các lanes khác. Không dùng waiver một test để che toàn bộ pipeline failure.

### 14.3. Hết hạn phải phản ánh trong gate ngay

CI run bắt đầu trước expiry nhưng quyết định xảy ra sau expiry cần quy tắc rõ: thường nên đánh giá eligibility tại **thời điểm gate decision** hoặc frozen policy timestamp đã duyệt. Cần ghi reference timestamp để audit; đừng để một run cũ pass sau expiry rồi được tái sử dụng cho commit mới.

### 14.4. Không phát hành khi exception đã cấm ở release

Một quarantine có `stages: [pull-request]` không áp dụng cho `release`. Gate release phải dùng required risk catalog riêng; nếu test chưa được sửa, release BLOCK hoặc áp dụng emergency governance hợp lệ nơi policy cho phép.

## 15. Tự động phát hiện quarantine quá hạn

Một checker có thể chạy ở hai nơi:

1. **Trong mỗi required CI gate:** validate tất cả quarantine records ảnh hưởng candidate ngay khi evaluate.
2. **Theo lịch:** hàng ngày báo trước expiry, sau expiry và những issues không cập nhật.

Pseudo-code:

~~~text
for each quarantine in catalog:
    validate schema and owner
    if state == ACTIVE:
        if now >= expiresAtUtc:
            mark EXPIRED
            block required gate where risk needs this test
            notify owner, risk reviewer, escalation owner
        else if now >= expiresAtUtc - warningLead:
            notify upcoming expiry
        if now >= triageDueAtUtc and no triage evidence:
            escalate missed triage
        if fixDueAtUtc passed and fix not verified:
            escalate missed fix
~~~

Phân biệt `mark EXPIRED` trong policy evaluator với **ghi thay đổi vào repository**: runtime checker có thể tính derived effective state, không bắt buộc tự sửa YAML. Nếu bot mở PR để cập nhật registry, phải giữ audit và không tự approve.

### 15.1. Alert trước hạn để tránh surprise gate BLOCK

Ví dụ gửi reminder tại T-72h, T-24h, T-0; cadence tùy severity. Nội dung gồm test ID, owner, risk, issue, first failure, remaining time, due items và đường xử lý. Không spam mọi người khi cùng một record chưa thay đổi; deduplicate theo quarantine ID và alert stage.

### 15.2. Không chỉ nhắc trên PR đang chạy

Một quarantine hết hạn vào Chủ nhật nhưng repository không có PR có thể không được phát hiện nếu chỉ validate khi CI chạy. Daily scheduled scan hoặc quản lý issue có điều kiện giúp phát hiện stale records; khi có PR mới, gate vẫn enforce độc lập.

### 15.3. Khi hệ thống thông báo bị lỗi

Nếu notification webhook down, record vẫn expiry. “Không nhận được email” không gia hạn quyền skip. Có dashboard và escalation owner; checker có thể fail/alert hạ tầng nhưng không làm waiver tự pass.

### 15.4. Quá hạn nhưng chưa sửa được thì sao?

Không làm im lặng. Gate mặc định BLOCK; owner trình bày risk, interim mitigations và đề nghị reapproval mới nếu policy cho phép. Giữ lịch sử vi phạm SLA, bắt review độc lập và đẩy priority tương xứng. Quarantine không phải quyền được gia hạn liên tục.

## 16. Escalation và chuyển quyền sở hữu không đánh rơi trách nhiệm

Một chuỗi escalation rõ ràng:

~~~text
First failure
  → test primary owner
  → owner team lead if no acknowledgement
  → risk owner/quality reviewer when quarantine requested
  → engineering/platform escalation when triage/fix overdue
  → release authority if critical risk threatens deployment
~~~

### 16.1. Escalate theo điều kiện có thể quan sát

| Sự kiện | Hành động |
| --- | --- |
| Không có owner trong catalog | Block catalog validation; assign backup team |
| Alert chưa acknowledged quá SLA | Ping backup/on-call + team lead |
| Không có root-cause hypothesis quá triage deadline | Tạo escalation issue và ưu tiên triage |
| Fix deadline vượt | Tăng visibility, review scope/mitigation |
| Quarantine sắp hết hạn | Báo owner + risk reviewer |
| Quarantine expired | Gate khôi phục required coverage / BLOCK |
| Critical outcome phát hiện trong quarantine lane | Revoke ngay, đánh giá release impact |
| Test bị rename/deleted nhưng quarantine còn | Catalog consistency failure |
| Owner chuyển đội/nghỉ việc | Reassign + handoff, giữ audit |

### 16.2. Handoff có bằng chứng

Một handoff tốt từ Order sang Platform gồm: testRunId, SHAs, JUnit XML, Testcontainers versions, Kafka assignment timeline, reproducibility và hypothesis. Sau handoff, Platform owner fix infra, Order owner vẫn theo dõi coverage re-enable. Không có tình trạng “bên kia nhận rồi” mà cả hai đều bỏ.

### 16.3. Nếu primary owner vắng mặt

Registry cần backup/rotation. Khi alert ở ngoài giờ, urgency phụ thuộc risk tier; không tạo yêu cầu trực đêm cho mọi test low-risk. Critical safety failures có thể theo incident rota riêng. SLA phải phản ánh lịch làm việc và severity thực.

## 17. Một issue/ticket đủ để team khác tiếp quản

Mẫu ticket:

~~~text
Title: [IT-QUARANTINE][HIGH] order-event-consumer-it intermittent
Issue: ENG-842
Service: VALIDATION_TESTING_SCOPE_INTEGRATION_TEST
Logical Test: order-event-consumer-it
Primary Owner: Orders
Supporting Owner: Messaging Platform
Risk IDs: R-MSG-001, R-ORD-002
First Failed Run: CI-32481 / commit abc1234
Affected Lane: pull-request/messaging-it
Expected: order CONFIRMED with processed event E
Observed: order PENDING, consumer ledger absent
Failure Class: INVESTIGATING
Evidence: sanitized JUnit XML + Kafka assignment + Postgres snapshot
Hypothesis: listener assigned after event publish
Reproduction: 3 intermittent failures / 30 comparable runs
Mitigation: isolated consumer smoke remains required
Quarantine: REQUESTED (not yet active)
Triage Due UTC: 2026-12-13T12:00:00Z
Fix Due UTC: 2026-12-17T12:00:00Z
Expiry UTC: 2026-12-19T00:00:00Z
Exit Criteria: run on same SHA/config; isolate both test and full suite;
               no missing critical coverage; policy validator PASS
~~~

### 17.1. Các field “nice to have” khác

- Link PR sửa lỗi, test owner reviewer, code owner.
- Expected start and completion timestamps, flakiness trend.
- Runner OS/JDK/container image digest, database migration state.
- Exact test selectors/profiles để reproduce.
- Ảnh hưởng lên main/release và dependent services.
- Last failed run and most recent passing run, not only latest success.
- Timeline của approvals/waivers/reassignment.

### 17.2. Không thay ticket bằng một comment trong code

~~~java
@Disabled("flaky, TODO fix later")
~~~

Không có owner, issue, expiry, risk hoặc đường auto-enforcement. Code comment có thể giúp context, nhưng registry/ticket và CI policy mới điều khiển deadline. Nếu dùng `@Disabled`, một job phải kiểm active registry và kéo test vào inventory thay vì để nó biến mất khỏi report.

### 17.3. Ticket phải mô tả điều đã quan sát, không khẳng định nguyên nhân khi chưa chắc

`Observed: consumer ledger absent` là quan sát. `Hypothesis: listener not assigned before publish` là giả thuyết. Nếu chưa xác nhận, đừng ghi “Kafka bug” làm root cause chắc chắn và chuyển issue sai team.

## 18. JUnit 5: không dùng @Disabled làm công cụ quản trị chính

Một cách xử lý dễ nhưng nguy hiểm:

~~~java
@Disabled("Flaky Kafka test. Fix later.")
class OrderEventIT {
    @Test
    void processesOrderEvent() { /* ... */ }
}
~~~

`@Disabled` khiến test không chạy trong mọi lane; nếu không có catalog và expiry, nó có thể bị bỏ mãi. JUnit XML có thể ghi SKIPPED, nhưng khi runner không discover class thì thậm chí không có XML row.

### 18.1. Tag là metadata, không phải waiver

~~~java
@Tag("integration")
@Tag("messaging")
class OrderEventIT {

    @Test
    void processesOrderEvent() {
        // Real Kafka and PostgreSQL; verify committed business effect.
    }
}
~~~

`@Tag` hỗ trợ chọn nhóm; **quarantine phải được quyết định bởi trusted registry** theo logical test ID, stage, risk tier và expiry. Nếu chỉ thêm `@Tag("quarantined")` rồi đặt mọi test có tag này ngoài required suite, người sửa PR có thể tự né quality gate.

### 18.2. Không lọc cả nhóm vì một method flaky

Một cấu hình Maven Failsafe exclude `messaging` để bỏ `OrderEventIT.processesOrderEvent` cũng bỏ những tests Kafka lành mạnh. Quarantine phải scope ở stable logical ID/cụ thể method khi cần; dùng runner selector phù hợp, sau đó **kiểm executed IDs thật** để tránh lọt cả class/domain.

### 18.3. JUnit extension giúp report nhưng không tự quản waiver

Một `TestWatcher` hoặc JUnit Platform listener có thể ghi failure/trace metadata. Nhưng callback order với `@AfterEach` có thể làm dữ liệu bị cleanup trước capture; nên chụp read-only evidence trước teardown bằng hook được thiết kế. Logic owner/approval/deadline không nên nằm rải rác ở annotations tùy ý.

### 18.4. Tag cùng tên không có nghĩa cùng rủi ro

`@Tag("integration")` trên `PaymentIdempotencyIT` và `OrderProjectionIT` không làm safety risk của hai bài giống nhau. Gate phải dùng risk catalog và business oracle, không cho một waiver tag áp vào mọi test.

## 19. Maven Failsafe và Gradle: required lane và quarantine lane

Một mô hình vận hành:

| Lane | Test selection | Gate policy | Report |
| --- | --- | --- | --- |
| `required-it` | Required tests trừ exclusions hợp lệ | Blocking | JUnit XML bắt buộc |
| `quarantine-it` | Exact approved quarantined test IDs | Nonblocking trong scope duyệt | XML + attempts + owner |
| `catalog-validation` | Owner, expiry, risk, ID mappings | Fail nếu metadata sai | Validation summary |
| `nightly-full` | Full tests theo policy | Alert + promotion hold khi cần | Full JUnit report |
| `recovery-it` | Retry, concurrency, migration critical flows | Blocking khi required | Evidence của effects |

### 19.1. Không dùng @Disabled cho cả hai lanes

Nếu test bị `@Disabled` trong code, quarantine lane cũng không chạy được. Ưu tiên để test executable và dùng test-selection policy lọc exact IDs. Khi bắt buộc disable do môi trường hỏng, ghi thiếu observation, mitigation và deadline riêng; không nói nó vẫn được monitor.

### 19.2. Maven Failsafe cần chạy đúng lifecycle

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
    </includes>
    <failIfNoTests>true</failIfNoTests>
  </configuration>
</plugin>
~~~

Đây là fragment minh họa trong `pom.xml`, không phải POM đầy đủ; phải ghép đúng plugin version, tags/filters và includes thực tế. Nên gọi `mvn verify`, không chỉ goal `integration-test`; Failsafe `verify` quyết định build failure theo reports. `failIfNoTests` chống required lane rỗng nhưng quarantine lane trống **có chủ đích** cần explicit outcome, không im lặng sửa cờ của required lane.

### 19.3. Gradle task và caching

Gradle có thể dùng `integrationTest` task/JVM Test Suites. `--tests` pattern cần kiểm đúng matching class/method/parameterized cases theo version. `NO-SOURCE` hoặc `UP-TO-DATE` trên required lane không tự chứng minh các risk tests đã thực thi lần hiện tại; nếu policy cho cached results, phải xác minh source/cache provenance. Khi verify flaky fix, re-execute tests, không đếm cached PASS như các lần chạy độc lập.

### 19.4. Quarantine riêng không được phá dữ liệu test chính

Quarantine lane dùng riêng testRunId, Kafka topic/group, Redis key namespace, schema/tenant và Testcontainers lifecycle. Một flaky test có shared state có thể làm required suite thất bại nếu hai lanes dùng resources chung.

## 20. Gate cần đối chiếu quarantine registry với actual test discovery

Input của required gate:

~~~text
planned required logical IDs from risk policy
approved active quarantine IDs within stage/ref/time
actual discovered and executed JUnit IDs
skipped, failed, errored and missing test outcomes
job status, report completeness and candidate SHA
risk IDs, tier, owner, mitigation coverage
~~~

Reducer concept:

~~~text
planned = riskPolicy.required(stage, candidate)
eligible = validateQuarantineRecords(nowUtc, stage, candidate)

if any critical invariant loses mandatory protection:
    return BLOCK

required = planned minus eligible.testIds
assert every required test was discovered and PASSED
assert every eligible quarantine is visible in registry/dashboard
assert quarantine lane ran it OR explicit nonexecution reason exists
assert no unknown SKIPPED required test
assert all required reports/jobs belong to correct candidate
return policy decision with reasons and missing coverage
~~~

### 20.1. Coverage gap không biến mất khỏi báo cáo

~~~text
Risk R-MSG-001:
  originally required tests: 3
  approved quarantined: 1 (test X)
  alternate smoke: 1
  current risk coverage: MITIGATED_PARTIAL
  owner: messaging-platform
  expiry: 2026-12-19T00:00:00Z
~~~

Không báo “3/3 tests pass” khi thực ra một test bị loại khỏi required set; báo **2 pass + 1 quarantined** và mitigation rõ.

### 20.2. Unapproved skip/disabled test phải BLOCK khi required

Nếu `TenantAuthorizationIT` bị `@Disabled` không có record, status SKIPPED không phải PASS. Nếu class không discover, catalog validation phải tìm ra required logical ID không có result. Một suite 100 tests pass khác không bù coverage của invariant cross-tenant.

### 20.3. Gate không tự sửa policy

Gate được quyền BLOCK, tạo báo cáo và có thể đề xuất issue/update alert thông qua quyền hẹp. Không tự kéo dài expiry, đổi owner hoặc xóa exclusions không review. Một bot mở PR cần quy trình approval độc lập.

### 20.4. Continue-on-error không biến test fail thành pass

Một quarantine job có `continue-on-error` sẽ cho pipeline đi tiếp trong scope phê duyệt, nhưng reporter phải giữ raw JUnit failure. Gate không suy từ job success rằng quarantine test pass. Nếu ở đó xuất hiện critical safety effect, cần revoke/escalate ngay.

## 21. Policy validator với Java Clock/Instant

Một pure function nhỏ giúp kiểm các ràng buộc:

~~~java
import java.time.Instant;
import java.util.Set;

record QuarantineDecision(boolean eligible, String code) {}

record QuarantineRule(
    String logicalTestId,
    String severity,
    String approvalState,
    Set<String> stages,
    Instant expiresAtUtc,
    boolean revoked,
    boolean replacementCoverageVerified
) {}

final class QuarantinePolicy {
    static QuarantineDecision evaluate(
            QuarantineRule q, String testId,
            String stage, Instant nowUtc) {

        if (!q.logicalTestId().equals(testId))
            return new QuarantineDecision(false, "WRONG_TEST");
        if (!q.approvalState().equals("APPROVED"))
            return new QuarantineDecision(false, "NOT_APPROVED");
        if (q.revoked())
            return new QuarantineDecision(false, "REVOKED");
        if (!q.stages().contains(stage))
            return new QuarantineDecision(false, "WRONG_STAGE");
        if (!nowUtc.isBefore(q.expiresAtUtc()))
            return new QuarantineDecision(false, "EXPIRED");
        if (q.severity().equals("critical"))
            return new QuarantineDecision(false, "CRITICAL_NOT_WAIVABLE");
        if (!q.replacementCoverageVerified())
            return new QuarantineDecision(false, "MISSING_MITIGATION");

        return new QuarantineDecision(true, "APPROVED_SCOPED");
    }
}
~~~

Đây là **ví dụ học thuật có chủ ý rút gọn**, chưa kiểm authorized approver, risk catalog thực, commit SHA, target environment, waiver signature, null fields hoặc concurrent update. Production policy phải lấy severity từ **trusted risk registry**, không tin `severity` do contributor tự ghi trong waiver.

### 21.1. Unit test biên expiry

~~~java
Instant expiry =
    Instant.parse("2026-12-20T00:00:00Z");

// Assume q is valid: correct testId, stage, medium risk,
// approved, not revoked, replacement coverage verified.
assertThat(QuarantinePolicy.evaluate(
    q, "order-event-consumer-it", "pull-request",
    expiry.minusMillis(1)).eligible()).isTrue();

assertThat(QuarantinePolicy.evaluate(
    q, "order-event-consumer-it", "pull-request",
    expiry).eligible()).isFalse();
~~~

Không cần `Thread.sleep`; `Clock.fixed`/`Instant` cho tests deterministic.

### 21.2. Bảng test conditions

| Rule state | Tier | Expiry | Scope | Mitigation | Expected |
| --- | --- | --- | --- | --- | --- |
| APPROVED | medium | Future | Match | Verified | Eligible |
| REQUESTED | medium | Future | Match | Verified | Reject |
| APPROVED | critical | Future | Match | Verified | Reject theo policy |
| APPROVED | medium | Past | Match | Verified | Reject |
| APPROVED | medium | Future | Wrong stage | Verified | Reject |
| APPROVED | medium | Future | Match | Missing | Reject |
| APPROVED revoked | medium | Future | Match | Verified | Reject |

### 21.3. Malformed registry: fail closed

Thiếu expiry, owner, tier hoặc schema version không được coi record đang có hiệu lực. Validator nên fail policy evaluation; nếu affected critical test không có evidence thì BLOCK.

## 22. CI workflow: owner catalog, required suite và quarantine suite

Một cấu trúc GitHub Actions minh họa:

~~~yaml
name: integration-test-maintenance

on:
  pull_request:
    branches: [main]
  merge_group:
    types: [checks_requested]
  schedule:
    - cron: "21 3 * * *"
  workflow_dispatch:

permissions:
  contents: read

jobs:
  catalog-check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Validate ownership and quarantine expiry
        run: ./ci/validate-it-ownership.sh

  required-it:
    needs: catalog-check
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run required integration tests
        run: ./mvnw -B -ntp verify -Pci-required-it
      - name: Upload JUnit reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: required-it-${{ github.run_id }}
          path: "**/target/failsafe-reports/TEST-*.xml"
          if-no-files-found: warn

  quarantine-it:
    needs: catalog-check
    runs-on: ubuntu-latest
    continue-on-error: true
    steps:
      - uses: actions/checkout@v4
      - name: Run active approved quarantines
        run: ./ci/run-active-quarantined-tests.sh
      - name: Upload quarantine reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: quarantine-it-${{ github.run_id }}
          path: "**/target/quarantine-reports/**"
          if-no-files-found: warn

  integration-gate:
    if: ${{ always() }}
    needs: [catalog-check, required-it, quarantine-it]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Evaluate risk and exception policy
        env:
          CATALOG_RESULT: ${{ needs.catalog-check.result }}
          REQUIRED_RESULT: ${{ needs.required-it.result }}
          QUARANTINE_RESULT: ${{ needs.quarantine-it.result }}
        run: ./ci/evaluate-it-maintenance-gate.sh
~~~

**Mẫu này không phải workflow production có thể copy chạy ngay.** Các scripts và Maven profiles chỉ minh họa; phải tự xây, test và xác minh truy cập reports/CI metadata. Gate thực cần download/parse JUnit XML, expected logical test IDs, candidate SHA, risk tiers, expiry, approval và job/shard completeness. `continue-on-error` trên quarantine job có thể làm status success không phản ánh raw test outcomes. `if: always()` cũng không bảo đảm job chạy nếu toàn workflow bị hủy hoặc runner chết; required check phải successful trên đúng commit/ref.

### 22.1. Required lane không thể chỉ dựa profile tự khai

Nếu `-Pci-required-it` trong PR tự sửa để exclude test critical, một build xanh không đáng tin. Trusted policy/selection manifest phải so planned IDs với actual discovered/executed IDs; profile config changes cần review và guard.

### 22.2. Catalog validation vẫn phải chạy cho docs-only PR

Một docs-only PR có thể được approved skip IT, nhưng required check vẫn cần explicit decision. Nếu workflow path filter khiến check pending hoặc catalog không chạy, phải điều chỉnh trigger/required status policy, không quy “không có test fail” thành PASS.

### 22.3. Nonblocking lane vẫn có người chịu trách nhiệm

`quarantine-it` failures phải xuất hiện trong dashboard, linked ticket và alerts owner; không phải chỉ download artifacts khi ai đó nhớ. Nếu risk tăng hoặc observed critical effect, escalation/revoke ngay.

### 22.4. Secrets và runner isolation

PR không tin cậy không nên chạy với production tokens, staging passwords hoặc quyền tự sửa registry/approvals. Một CI job có Docker socket cho Testcontainers cần threat model và ephemeral runner; trusted policy evaluation và release approval là quyền khác.

## 23. Đồng bộ issue tracker và routing tự động

Mục tiêu của automation là **không để failure không có người phụ trách**, nhưng không tự động chấp nhận quarantine.

~~~text
On first failed logical test ID:
    locate ownerTeam from trusted catalog
    open issue with first-failure evidence
    assign available primary/backup
    set triage due time based on risk policy
    notify owner and track acknowledgement

On repeated failure:
    append runId/SHA/evidence, update observed frequency
    do not erase first failure or reset age
    escalate if severity or deadline breached

On candidate quarantine:
    create REQUESTED record
    notify independent reviewer
    do not activate exclusion until approved + validated

On fix verification:
    close quarantine scope and restore required selection
    archive audit record, close issue after stability check
~~~

### 23.1. Dedup key theo logical ID và root-cause cluster

`repo + logicalTestId + rootCauseCluster` có thể là khóa tốt hơn class name; một test có thể có hai failure modes độc lập. Nếu một CI run bị retry 4 lần, không tạo 4 issues cùng nguyên nhân; vẫn ghi attempt history. Nhưng cũng đừng gộp mọi timeout vào một root cause khi evidence khác nhau.

### 23.2. Bot không là reviewer được ủy quyền

Bot có thể điền test ID, owner, first run, severity từ catalog, predicted due time. Nó chỉ đặt `REQUESTED` và có thể mở pull request; approval thuộc người/nhóm đúng role. Bot không tự kéo dài expiry vì KPI đang xấu.

### 23.3. API issue tracker lỗi không đổi business outcome

Nếu ticket service trả 503, primary assertion failure vẫn tồn tại. Báo thêm tracking failure và có retry/backoff an toàn; nếu policy yêu cầu issue ghi được mới cho waiver, không cho waiver tự có hiệu lực khi lưu audit thất bại.

### 23.4. Hạn chế thông tin nhạy cảm trong ticket

Ticket thường có audience rộng hơn CI logs. Chỉ để test IDs, safe event IDs, sanitized summary và links tới access-controlled evidence. Không paste raw Authorization headers, customer data, card details hoặc Kafka payload.

## 24. Exit criteria: khi nào test trở lại required gate?

Một quarantine phải có điều kiện kết thúc rõ hơn “đã sửa”:

1. Root cause có evidence, hoặc hypothesis được kiểm chứng bằng fault injection/traces.
2. Có fix cho application/test/fixture/infrastructure ở đúng nơi.
3. Regression oracle kiểm được invariant ban đầu.
4. Test executed thật với đúng JUnit/Failsafe/Gradle selectors.
5. Chạy isolated để chứng minh baseline.
6. Chạy cùng impacted/full/parallel suite để lộ shared-state bug.
7. Có đủ số comparable CI runs theo risk policy, không dựa cached results.
8. Spring TestContext/Testcontainers lifecycle và cleanup không tạo late writes.
9. Risk owner xác nhận coverage restored, reviewer chấp thuận đóng waiver.
10. Exclusion bị gỡ trên required lanes và CI report từ candidate mới PASS.

### 24.1. Một ngưỡng N pass không chứng minh tuyệt đối hết flaky

Ví dụ yêu cầu 20 runs liên tiếp PASS chỉ là quy ước thực dụng. Với failure xác suất thấp như 1/200, 20 pass không chứng minh không còn race. Kết hợp **fix causal mechanism + test scenario tái hiện lỗi trước fix + repeat suite evidence** thay vì chỉ đếm xanh.

### 24.2. Isolated-only PASS có thể đánh lừa

Shared Kafka group/Redis namespace contamination thường chỉ xuất hiện trong parallel suite. Sau fix, phải chạy trong concurrency cấu hình thực tế, với unique IDs và cleanup readiness; nếu chỉ chạy single class 10 lần rồi re-enable, có thể lại fail trên main.

### 24.3. Resolved phải đồng nghĩa coverage restored

Một issue có thể chuyển RESOLVED khi fix PR merge, nhưng quarantine record phải chờ **verificationCompletedAtUtc** và selector removal. Nếu test vẫn excluded/disabled, risk protection chưa trở lại.

### 24.4. Giữ history để kiểm recurrence

Không xóa record Q ngay sau fix. Chuyển ARCHIVED/RESOLVED kèm firstFailedAt, dates, approver, fix PR, verification runs và original cause. Nếu fail lại, dashboard có thể thấy recurrence theo logical ID dù class đổi package.

## 25. Metrics giúp owner hành động thay vì tạo KPI ảo

| Metric | Điều cần đọc |
| --- | --- |
| Required tests without owner | Mục tiêu 0 |
| Active quarantines by severity | Có critical exceptions trái policy? |
| Quarantine age p50/p95 | Đợt backlog lâu nhất |
| Overdue triage/fix/expiry | Cần escalation |
| Time to acknowledge | Owner/backup routing hiệu quả |
| Time to root cause | Bằng chứng có đủ không |
| Time to restore coverage | Đã hết thiếu protection bao lâu |
| Flaky first-failure rate | Test/environment thật sự ổn định không |
| Failure recurrence | Root cause được sửa triệt để chưa |
| Critical risk evidence completeness | Gate còn kiểm đủ invariants không |
| Rerun CI minutes | Flaky gây chi phí thế nào |
| Missed schedule/alert | Có lỗi mà không ai nhìn không |

### 25.1. Đừng thưởng số quarantine thấp bằng cách xóa test

Nếu KPI chỉ là số tests quarantine, người viết có thể xóa test/đánh `@Disabled` và không khai catalog. Dashboard phải so cùng test inventory, disabled/removed tests, JUnit executed counts và risk coverage. Mục tiêu là giảm **unprotected risk**, không chỉ số ticket.

### 25.2. Tuổi incident không reset vì đổi assignee

Ngày first failure là gốc tính tuổi, không đổi khi issue reassign, được approve waiver mới hoặc chuyển team. Có thể ghi revised deadlines nhưng vẫn lưu historical SLA breaches.

### 25.3. Tỷ lệ có denominator trung thực

`quarantineRate = activeQuarantines / knownIntegrationTests` có thể giảm giả khi team thêm nhiều tests không critical. Kèm theo risk-weighted gap và actual missing critical logical IDs. Đừng kết luận “tỷ lệ giảm” đồng nghĩa quality cải thiện.

### 25.4. Dashboard tối thiểu

Một record có: test ID, service/chapter, owner/backup, severity, CI lane, issue, state, first/last fail, triage due, fix due, expiry UTC, days overdue, mitigation, re-enable PR. Mọi ô cần click được tới bằng chứng hoặc người phụ trách, không chỉ biểu đồ.

## 26. Case study: test Kafka flaky do listener assignment race

Một PR thay Kafka consumer serialization, pipeline phát hiện:

~~~text
Test: OrderEventIT.processesOrderEvent
Logical ID: order-event-consumer-it
Risk: R-MSG-001 (high)
First failed SHA: abc123
Observed: order PENDING after 12 seconds
Broker: producer ACK offset=42
Consumer group: no assigned partitions at send time
DB processed_events for E: absent
Attempt 2 on same SHA: PASS
~~~

### 26.1. Bước 1 — Người phụ trách nhận và phân loại

Catalog chỉ `ownerTeam=orders`, backup `messaging-platform`. CI tạo ticket với first failure, test ID, SHA, Docker/Testcontainers/Kafka versions và correlation IDs. Order owner xác nhận đã nhận theo SLA, không ghi “Kafka bug” chắc chắn; hypothesis là consumer chưa ready khi producer send.

### 26.2. Bước 2 — Kiểm giả thuyết nhân quả

Owner chạy scenario nhiều lần với cùng SHA và container version. Thêm test-only readiness barrier đợi listener assigned và xác định committed position trước produce; kiểm lại Spring context lifecycle và shared consumer group. Khi barrier có mặt, reproduction tần suất giảm; để xác nhận root cause cần đối chiếu timing/failure evidence và một test chứng minh behavior không bị miss.

Không dùng test observer KafkaConsumer cùng group vì nó có thể **tự gây rebalance**. Nếu muốn xem assignment/committed offsets, dùng AdminClient read-only hoặc application readiness callback. Không dùng `Thread.sleep(5000)` làm giải pháp chính.

### 26.3. Bước 3 — Xét quarantine khi PR đang bị chặn

Nếu high risk và còn uncertainty, có thể REQUESTED time-bound quarantine cho đúng logical ID trên PR lane, nhưng phải chỉ ra:

- Outbox transaction IT còn required.
- Consumer replay smoke IT độc lập đã kiểm business effect.
- Main/merge-group/release policy vẫn được review riêng.
- Owner/backup, first evidence, deadline, expiry UTC.
- Phê duyệt risk reviewer độc lập.

Nếu những điều kiện này chưa đạt, gate vẫn BLOCK. Không tự gắn `@Disabled` vì một lần rerun xanh.

### 26.4. Bước 4 — Fix, verify và re-enable

Fix test setup: chờ listener ready trước emit, tách consumer groups per testRunId và commit fixture trước trigger. Verify isolated runs cùng full parallel suite; JUnit XML phải chứng minh test thực thi và pass, không chỉ outer build exit code. Gỡ exact quarantine exclusion, cập nhật record RESOLVED cùng verification runs.

### 26.5. Nếu điều tra phát hiện bug nghiệp vụ khác

Giả sử event đã được consumer nhận, nhưng exception rollback vì missing unique idempotency key; đó là business regression, không phải đơn thuần readiness. Reclassify root cause/risk, revoke quarantine khi cần, giao remediation cho domain owner và chặn release theo safety policy. **Quy trình phải cho phép thay giả thuyết mà không mất accountability.**

## 27. Phản mẫu và cách sửa

| Phản mẫu | Hậu quả | Cách thay thế |
| --- | --- | --- |
| “Flaky, rerun pass” rồi đóng issue | Mất lần lỗi đầu | Giữ evidence, triage root cause |
| Không có owner | Alert không ai nhận | Catalog primary + backup |
| Giao owner theo người viết code gần nhất | Dễ đổ lỗi/không đúng domain | Accountable owner theo invariant |
| Ticket không có deadline | Debt tồn vô hạn | Triage/fix/verify/expiry timestamps |
| Chỉ ghi “ASAP” | Không đo SLA, không tự alert | UTC due và policy calendar |
| Tự động gia hạn quarantine mỗi đêm | Vĩnh viễn thiếu coverage | Hard expiry, independent reapproval |
| `@Disabled` không issue/expiry | Test biến mất | Registry + quarantine lane |
| Exclude toàn tag `messaging` | Bỏ nhiều tests lành mạnh | Exact logical IDs |
| Critical test bị quarantine không coverage thay thế | Safety regression lọt | BLOCK và risk-owner process |
| Owner đổi team rồi reset tuổi | Che SLA breach | Giữ firstSeen/previous due |
| Quarantine lane không có người xem | Nonblocking = forgotten | Owner alert và dashboard |
| Rerun PASS tính như 5 independent green runs | Đánh giá sai confidence | Comparable runs + attempt history |
| Verify isolated only | Shared-state flakiness quay lại | Parallel/full suite verification |
| `minExecuted>0` thay exact IDs | 1 test khác bù critical missing | Risk-to-test catalog |
| Report thiếu mà outer job SUCCESS | Green giả | XML/completeness validation |
| Waiver cho PR áp sang release | Scope vượt quyền | Stage/ref/env/expiry check |
| Dashboard chỉ số quarantine thấp | Khuyến khích xóa test | Coverage + disabled inventory |
| Token/PII trong ticket | Lộ dữ liệu | Sanitized artifacts và ACL |
| Dựa vào `container.isRunning()` | Nhầm startup với readiness | Check migrations/assignment |
| Thấy Redis key absent rồi bảo order không commit | Sai nguồn authoritative | DB + projection version |
| Thấy Kafka ACK rồi bảo event processed | Nhầm transport với business | Consumer ledger + DB effect |
| Dùng Kafka observer cùng group | Tự làm test flaky | AdminClient / independent observer |
| Cleanup trước evidence capture | Mất nguyên nhân | Capture khi fail trước teardown |
| Bot tự approve quarantine | Không có separation of duties | Independent reviewer + audit |
| Expiry check chỉ trên nightly | PR có thể lọt giữa ngày | Validate ở required gate và schedule |
| Hạ risk tier khi test fail | Policy mất ý nghĩa | Protected policy review |

### 27.1. Đừng biến ownership thành chỉ tiêu đổ lỗi

Một test owner chịu trách nhiệm *điều phối* chẩn đoán, không nhất thiết là người gây regression. Nếu chỉ dùng ownership để quy trách nhiệm cá nhân khi lỗi xuất hiện, đội ngũ sẽ giấu/flakiness, xóa test hoặc né review. Đo thời gian khôi phục coverage và chất lượng root cause hơn là “ai viết lỗi”.

### 27.2. Đừng phản ứng với mọi flake bằng tăng deadline

Timeout 12 giây có thể quá thấp trên overloaded CI runner, nhưng trước khi tăng phải tách setup/startup budgets, đo latency p95/p99, kiểm transaction visibility, Kafka assignment và Redis cache. Nếu event đã bị miss, đợi thêm không giúp; tăng timeout chỉ làm feedback chậm hơn.

### 27.3. Không biến deadline thành triết lý “đến ngày tự sửa”

Deadline chỉ có tác dụng khi có assignee, năng lực sửa, mitigation, alerts, escalation và quyền gate. Một test high-risk quá hạn mà không ai có giờ làm việc phân bổ sẽ không được sửa chỉ vì bot gửi thêm 20 notifications. Escalation cần ra quyết định priority/resources.

## 28. Áp dụng vào đội ngũ theo từng giai đoạn

### Giai đoạn A — Inventory, không chặn quá sớm

- Lập danh sách mọi integration tests, tags/classes và actual executed counts.
- Gắn primary owner, backup, risk IDs/tier và boundaries.
- So JUnit XML với catalog để tìm disabled/missing tests.
- Thu first-failure evidence/CI links, bắt đầu theo dõi flaky rate.
- Đặt baseline về không owner, SLA breaches, quarantine debt.

### Giai đoạn B — Vận hành ticket và triage

- Tự route alerts theo catalog, deduplicate issues.
- Định nghĩa acknowledge/triage/fix/verify deadlines tùy tier.
- Thu evidence từ PostgreSQL/Kafka/Redis/Testcontainers/HTTP stubs có giới hạn.
- Đặt backup/escalation khi primary owner không nhận.
- Review root cause và test isolation thay vì dùng rerun làm giải pháp.

### Giai đoạn C — Quarantine policy với expiry

- Chỉ dùng stable logical IDs và scoped records.
- Risk owner/quality reviewer độc lập kiểm mitigation/approval.
- Gate validate expiry theo UTC và strict required coverage.
- Quarantine lane chạy nonblocking khi đúng scope, owner vẫn nhận alerts.
- Không cho critical gaps đi qua trái policy.

### Giai đoạn D — Tự động và kiểm chính hệ thống

- Tạo scheduled expiry reminders/escalations.
- Viết unit tests cho quarantine policy validator và boundary dates.
- Rehearsal missing reports/zero tests/disabled/expired waiver.
- Tích hợp GitHub/GitLab/Jenkins required checks đúng ref.
- Thêm release approval theo artifact SHA/digest/risks.

### Giai đoạn E — Cải tiến từ dữ liệu

- Theo dõi time-to-triage/root-cause/restore, p95 quarantine age.
- Ưu tiên nhóm tests có risk-weighted coverage gap lớn.
- Đo CI resource contention và giảm flaky bởi isolation/readiness.
- Xóa các exemptions đã hết tác dụng sau khi verification PASS.
- Review catalog khi thay architecture/owner/chapter và release cadence.

### 28.1. Không áp mọi thay đổi cùng một lúc

Một monorepo 2.000 integration tests có thể chưa có stable IDs; đầu tiên xây catalog từ discovery và map risk critical, sau đó áp required validation từng nhóm. Trong thời gian chuyển đổi, ghi rõ coverage gaps và shadow policy outcomes; không tuyên bố hệ thống đã quản trị đầy đủ khi mới có dashboard.

### 28.2. Tiêu chí thành công

Không còn required tests vô chủ; không còn quarantine không expiry; mỗi ACTIVE record có owner, issue, reviewer, mitigation; expired quarantine làm gate BLOCK theo policy; first-failure artifacts được lưu; tests được re-enable sau verified fix. Quan trọng nhất, rủi ro critical không bị mất protection chỉ vì CI báo nhiều màu đỏ.

## 29. Bài tập thực hành

Các bài sau có thể làm trong một repository Spring Boot/JUnit giả định với PostgreSQL Testcontainer, Kafka, Redis và HTTP payment simulator. Không cần production credentials, không gọi real external services. Mỗi bài nên nộp **quyết định và evidence**, không chỉ một câu “quarantine hay không”.

### Bài 1 — Test thất bại nhưng không có owner

`OrderEventIT` liên tục fail trên PR, CODEOWNERS chỉ có một file globs chung và issue không ai nhận.

**Yêu cầu:** thiết kế `primaryOwner`, `backupOwner`, risk owner và hành động khi không acknowledge trong SLA.

**Gợi ý:** accountable owner duy nhất theo test ID; backup escalation, không đổ lỗi theo stack trace.

### Bài 2 — Critical payment test rerun xanh

`PaymentIdempotencyIT` ở attempt đầu cho thấy provider simulator đã tạo hai charges; rerun cùng SHA pass.

**Yêu cầu:** có quyền quarantine để PR merge không? Phân biệt flake với safety regression.

**Gợi ý:** lưu first-failure provider ledger và risk critical; rerun không xóa business violation; BLOCK theo policy.

### Bài 3 — Kafka assignment race

Test timeout PENDING sau 12s, producer ACK đã nhận nhưng consumer group chưa assigned lúc gửi.

**Yêu cầu:** viết timeline observation, hypothesis và đề xuất fix.

**Gợi ý:** chờ listener assignment/position; tránh observer cùng consumer group; không chỉ tăng timeout.

### Bài 4 — @Disabled vô thời hạn

Một test có annotation `@Disabled("flaky")` từ sáu tháng trước. Không có ticket hoặc expiry.

**Yêu cầu:** catalog/gate phải xử lý thế nào?

**Gợi ý:** missing required evidence, fail validator nếu critical; tạo owner/ticket và triage, không coi là approved quarantine.

### Bài 5 — Quarantine trong PR nhưng không ở release

Record `stages=[pull-request]` còn hiệu lực, release pipeline gặp test không chạy.

**Yêu cầu:** release gate có được reuse waiver PR không?

**Gợi ý:** không, vì stage mismatch; chọn required evidence hoặc review process theo release policy.

### Bài 6 — Đồng hồ expiry

Expiry là `2026-12-20T00:00:00Z`.

**Yêu cầu:** quyết định eligibility tại 23:59:59.999Z và đúng 00:00:00Z, viết unit test Java.

**Gợi ý:** `Instant.isBefore(expiry)`; dùng Clock injected, không sleep.

### Bài 7 — SLA “ngày mai” mơ hồ

Một issue high-risk được giao thứ Sáu cuối ngày, deadline ghi “ngày mai”.

**Yêu cầu:** định nghĩa business-day vs 24h, timezone và escalation.

**Gợi ý:** policy calendar/UTC, due type rõ; critical có thể tính liên tục.

### Bài 8 — Chuyển owner để tránh quá hạn

Issue quá hạn 3 ngày, được chuyển từ Order sang Platform, system reset `firstFailureAt`.

**Yêu cầu:** nêu lỗi số liệu và cách giữ accountability.

**Gợi ý:** giữ first seen/previous due; handoff có evidence, old/new assignee.

### Bài 9 — Retry không đồng nghĩa double charge

Payment HTTP stub ghi 3 requests nhưng 1 successful charge do idempotency key.

**Yêu cầu:** test report nên ghi gì và risk có vi phạm chưa?

**Gợi ý:** tách requestAttempts khỏi provider business effects, đừng suy luận chỉ từ attempts.

### Bài 10 — Missing report trong quarantine lane

`quarantine-it` chạy nhưng runner OOM trước khi upload XML.

**Yêu cầu:** báo dashboard thế nào, required gate có được pass không?

**Gợi ý:** `REPORT_MISSING`/`INFRA_FAILED` cho quarantine lane; gate dựa policy từng stage, không bịa test PASS. Nếu thiếu required evidence, BLOCK.

### Bài 11 — Đề xuất quarantine không có mitigation

High-risk test `OrderConsumerReplayIT` flaky, record có owner và expiry nhưng không có test thay thế hoặc recovery plan.

**Yêu cầu:** approved hay rejected?

**Gợi ý:** reject/request mitigation; missing business protection không được tự bỏ qua.

### Bài 12 — Một @Tag ảnh hưởng quá nhiều test

Team muốn exclude `@Tag("messaging")` để cách ly một test flaky.

**Yêu cầu:** rủi ro và cách lọc.

**Gợi ý:** stable logical ID, exact method/class selector với discovery validation; không bỏ toàn domain.

### Bài 13 — Quarantine lane có kết quả đỏ nhưng không ai xem

Nonblocking test fail nightly trong 10 ngày liên tiếp, issue không được cập nhật.

**Yêu cầu:** thiết kế alerts/escalations.

**Gợi ý:** owner + backup, first/last failure, overdue fix/expiry, dashboard visible.

### Bài 14 — Re-enable sau fix

Fix PR đã merge, test pass 10 lần isolated nhưng fail khi chạy parallel suite.

**Yêu cầu:** có được close quarantine chưa?

**Gợi ý:** chưa, vì exit criteria full/parallel suite không đạt; điều tra shared state và test ownership.

### Bài 15 — Spring @Transactional fixture chưa commit

Test dùng `@Transactional` seed order rồi send Kafka event; listener không thấy row.

**Yêu cầu:** root cause thuộc test hay production, sửa thế nào?

**Gợi ý:** commit fixture trước trigger qua API/TransactionTemplate; triage không đổ chung cho Docker.

### Bài 16 — Redis cache stale

PostgreSQL order CONFIRMED v3 nhưng Redis v2 sau 3 giây; SLA convergence là 5 giây.

**Yêu cầu:** assertion có thực sự fail theo contract không, nên ghi evidence gì?

**Gợi ý:** bounded wait tới deadline, per-source timestamps/version; chưa kết luận regression ở giây 3.

### Bài 17 — Owner nghỉ phép

Critical test thất bại, primary owner không online và backup không được khai báo.

**Yêu cầu:** sửa registry/routing.

**Gợi ý:** team/rotation backup, incident escalation theo risk tier, người chịu trách nhiệm coverage.

### Bài 18 — Quarantine sai môi trường

Test flaky trên Windows nhưng Linux CI ổn, waiver scope `platforms=[windows]`.

**Yêu cầu:** có được skip test trên Linux PR không?

**Gợi ý:** không; validate platform/stage exact match, giữ test required ở Linux.

### Bài 19 — Reviewer tự approve issue mình tạo

Feature author sửa code và tự đặt `approvedByRole=quality-owner` vào YAML.

**Yêu cầu:** hạn chế privilege escalation.

**Gợi ý:** trusted approval source, signature/role validation, protected policy, independent reviewer.

### Bài 20 — Làm rõ owner của lỗi shared infra

`OrderEventIT` fail do shared Kafka Testcontainers image startup bug; Order team muốn đóng issue và giao cho Platform.

**Yêu cầu:** handoff nhưng không đánh rơi test coverage.

**Gợi ý:** Platform owns infra remediation, Orders remains accountable test owner until re-enabled; links/dates preserved.

### Bài 21 — Bảng SLA đang tạo incentive sai

Dashboard chỉ đo số ngày từ issue created đến closed. Test bị phát hiện lỗi trước issue 8 ngày.

**Yêu cầu:** định nghĩa metrics mới.

**Gợi ý:** firstFailedAt → ack/triage/verified restore; revised due và original breach đều có lịch sử.

### Bài 22 — Nightly bị mất

Không có scheduled quarantine scan 4 ngày; expired records vẫn xuất hiện active trên dashboard.

**Yêu cầu:** kiến trúc expiry cần chống missed schedules thế nào?

**Gợi ý:** validate trực tiếp trong required gate; daily scan giúp alert, không là nguồn duy nhất.

### Bài 23 — Test đã rename

Class `OrderEventIT` chuyển package, logical ID giữ nguyên; quarantine record vẫn trỏ class cũ.

**Yêu cầu:** phát hiện lỗi mapping.

**Gợi ý:** catalog validation đối chiếu discovery; không silently drop test vì class missing.

### Bài 24 — Thiết kế báo cáo weekly

Một dự án có 12 quarantines, 3 overdue, 2 high-risk, 1 owner trống.

**Yêu cầu:** dashboard và hành động ưu tiên.

**Gợi ý:** ownerless required test là urgent, overdue/high-risk ưu tiên, nêu risk coverage và re-enable plan.

### Bài 25 — Quality gate vẫn xanh khi critical test skipped

JUnit XML chứa `skipped=1`, `failures=0` cho `TenantAuthorizationIT`; outer build EXIT=0.

**Yêu cầu:** gate phải trả mã nào?

**Gợi ý:** `REQUIRED_TEST_NOT_EXECUTED`/`CRITICAL_COVERAGE_MISSING`; không dùng failures=0 để PASS.

### Bài 26 — Thiết kế quarantine record đầy đủ

Bạn chỉ được nhận một email “Kafka flaky, disable vài ngày”.

**Yêu cầu:** chuyển thành record hợp lệ với minimum fields và các trạng thái approval.

**Gợi ý:** logical test, owner, risk, evidence, scope, first failure, mitigation, reviewer, three due dates, expiry, nonblocking lane.

### Bài 27 — Quarantine hết hạn đúng lúc PR bắt đầu

PR chạy test lúc 23:50Z, gate evaluate lúc 00:05Z sau expiry 00:00Z.

**Yêu cầu:** ghi policy timestamp và decision.

**Gợi ý:** xác định reference instant nhất quán; thường hiệu lực xét ở lúc gate ra quyết định; không reuse decision cho SHA khác.

### Bài 28 — Bảo mật CI artifacts

First-failure evidence chứa JWT và request body có địa chỉ khách hàng trong issue public.

**Yêu cầu:** quy trình xử lý và sửa collector.

**Gợi ý:** revoke/remove exposed data theo incident policy, redact/allowlist, giới hạn access/retention, dùng synthetic fixtures.

## 30. Playbook vận hành hằng ngày và hằng tuần

### 30.1. Mỗi khi CI có failure mới

1. Xác minh test ID và run SHA, giữ first failure.
2. Lookup primary owner/backup và risk tier.
3. Nếu critical safety invariant vi phạm, BLOCK và triage ngay.
4. Phân loại functional/test/infra/unknown bằng evidence, không đoán.
5. Tạo/cập nhật issue, set acknowledgement/triage deadlines.
6. Nếu cần quarantine, request riêng có mitigation và approval.
7. Không thay JUnit result hoặc kéo dài timeout bừa bãi.

### 30.2. Mỗi ngày làm việc

- Kiểm ownerless tests và các issues chưa acknowledge.
- Kiểm quarantine sắp expiry, overdue triage/fix.
- Xem quarantined lane failures/first evidence mới.
- Kiểm jobs scheduled có thực sự chạy và đầy đủ XML.
- Escalate high/critical hoặc expired records đúng route.
- Theo dõi resource contention làm tăng flakiness.

### 30.3. Mỗi tuần

- Review top aged quarantines, nguyên nhân lặp lại, owner capacity.
- Đối chiếu catalog với JUnit discovery và risk coverage.
- Đánh giá các waivers được gia hạn, lý do và remaining risk.
- Chọn tests có thể re-enable sớm theo fixes/isolated + parallel verification.
- Báo cáo SLA breaches cả original và revised deadlines.
- Đặt hành động cụ thể cho mỗi item high/critical, không chỉ trình chiếu chart.

### 30.4. Trước release

- Kiểm `critical risks` đều có valid passing integration evidence.
- Kiểm quarantine scope PR không tự lan sang release.
- Xác minh không có expired waiver được áp dụng.
- Gate đánh giá exact artifact SHA/digest/config.
- Không bỏ qua infra missing/0 tests/disabled required tests.
- Có approval và mitigation thật cho noncritical exceptions nếu policy cho phép.

### 30.5. Khi issue được đóng

Đóng chỉ sau khi verification completed, required lane restored và risk owner xác nhận. Lưu first-failure evidence, fix PR và event lịch sử; tiếp tục theo dõi recurrence. Nếu chỉ có code fix merged nhưng test vẫn excluded, issue chưa giải quyết xong theo nghĩa **coverage đã được khôi phục**.

## 31. Checklist review ownership, quarantine và deadline

### 31.1. Ownership và catalog

- [ ] Mỗi required integration test có stable logical ID.
- [ ] Có một primary accountable owner và backup team/rotation.
- [ ] Risk/domain owner được khai báo khác với test file owner khi cần.
- [ ] Owner team vẫn tồn tại và contact/escalation route hợp lệ.
- [ ] Test catalog được version-controlled và review khi đổi code.
- [ ] Mapping logical ID → JUnit class/method/tag được đối chiếu discovery.
- [ ] Có registry entry cho các tests rename/deleted/disabled.
- [ ] Tests bảo vệ critical risks có oracle và required stages rõ.
- [ ] CODEOWNERS không bị dùng thay duy nhất cho incident ownership.
- [ ] Người nhận triage có đủ context, không phải tự hỏi run ID từ đầu.

### 31.2. First-failure evidence và triage

- [ ] Bằng chứng lần fail đầu được lưu, không bị rerun overwrite.
- [ ] Có commit SHA/ref và CI run/lane/shard IDs.
- [ ] Có risk IDs, expected/actual và loại failure.
- [ ] Có testRunId/tenantId/orderId/eventId hoặc correlation keys an toàn.
- [ ] Read-only DB snapshots theo exact keys, không `SELECT *`.
- [ ] Messaging evidence phân biệt broker ACK và consumer commit.
- [ ] Payment retries phân biệt HTTP attempts và successful charges.
- [ ] Redis absent/stale khác Redis connection unavailable.
- [ ] Testcontainers running khác service/listener readiness.
- [ ] Có per-source timestamps khi chụp nhiều hệ thống.
- [ ] Diagnostic collector không tạo side effects làm test khác hành vi.
- [ ] Evidence capture trước cleanup khi cần.
- [ ] Không ghi raw JWT, secrets, PII hoặc event payload vào ticket/log.
- [ ] Root-cause hypothesis được phân biệt với điều đã quan sát.
- [ ] Rerun pass không khiến first-failure evidence biến mất.

### 31.3. Quarantine eligibility và approval

- [ ] Có issue, root-cause hypothesis, observed flake/repro evidence.
- [ ] Quarantine REQUESTED không được tự coi ACTIVE.
- [ ] Reviewer độc lập có quyền đúng risk tier đã approval.
- [ ] Critical safety tests không mất toàn bộ protection trái policy.
- [ ] Có mitigation hoặc replacement test khi required.
- [ ] Scope giới hạn chính xác test ID, stage, ref, platform, environment.
- [ ] Không exclude cả class/tag/module vì một test method khi không cần.
- [ ] Test code vẫn executable trong quarantine lane nếu khả thi.
- [ ] Quarantine lane có XML, actual executed count và owner alerts.
- [ ] `@Disabled` không thay thế registry/waiver policy.
- [ ] Không sửa JUnit FAILED thành PASSED vì waiver.
- [ ] Candidate SHA/policy version được đối chiếu khi áp ngoại lệ.
- [ ] Record malformed, revoked, expired hoặc wrong scope bị từ chối.
- [ ] Waiver high/critical không được approve tự động bởi bot.
- [ ] Có lịch sử phê duyệt, reapproval và thay đổi scope.

### 31.4. Deadline, expiry và escalation

- [ ] Có firstFailureAtUtc, acknowledgedAtUtc và triage due.
- [ ] Có fix due, verification due hoặc buffer trước expiry.
- [ ] Expiry là timestamp UTC có timezone/format rõ.
- [ ] Business-day/24-hour SLA được định nghĩa theo severity.
- [ ] Checker xét `now < expiresAtUtc` theo boundary policy nhất quán.
- [ ] Quarantine expired không còn eligible trong required gate.
- [ ] Scheduled scan thông báo upcoming/overdue nhưng không là guard duy nhất.
- [ ] Có alert owner/backup khi không acknowledge đúng hạn.
- [ ] Có escalation khi RCA/fix deadline vượt.
- [ ] Đổi assignee không reset original first failure/violation.
- [ ] Gia hạn phải có lý do, approval và audit; không tự kéo dài.
- [ ] Notification failure không tự kéo dài expiry.
- [ ] Có process revoke ngay khi risk classification nghiêm trọng hơn.
- [ ] Có dashboard thể hiện overdue days và người phụ trách.

### 31.5. CI, báo cáo và quality gate

- [ ] Required lane chạy các logical tests đúng selection manifest.
- [ ] Không có `0 tests executed` nhưng gate PASS khi lane required.
- [ ] Missing shard/XML/report không bị coi là zero failures.
- [ ] `continue-on-error` ở quarantine lane không xóa raw test outcome.
- [ ] CI gate kiểm risk tier, waiver scope và current policy time.
- [ ] Quarantine PR không mặc định áp dụng merge group/main/release.
- [ ] Docker/Testcontainers profile và resource scope là test-owned.
- [ ] Parallel tests có tenant/topic/group/Redis key riêng.
- [ ] Background tasks settle/stop trước fixture cleanup.
- [ ] CI artifact retention đủ cho triage và tuân thủ data policy.
- [ ] Gate trả BLOCK/REVIEW/PASS có reason codes, không chỉ màu.
- [ ] Ownerless critical test là governance violation.
- [ ] Test đã được chọn nhưng `@Disabled` bị coi là missing evidence.
- [ ] Rerun success ở SHA khác không thay first failure cùng SHA.
- [ ] Branch protection required check xuất kết quả cho đúng ref/commit.
- [ ] Trusted evaluator tách khỏi quyền chỉnh sửa PR khi cần.

### 31.6. Restore coverage và theo dõi hiệu quả

- [ ] Fix giải quyết causal root cause, không chỉ tăng timeout.
- [ ] Regression test bảo vệ invariant ban đầu.
- [ ] Verify actual JUnit execution, không đếm cached/disabled result.
- [ ] Verify cả isolated và impacted/parallel/full suite.
- [ ] Re-enable đúng required lanes và xóa exclusion hợp lệ.
- [ ] Owner/risk reviewer xác nhận effective coverage restored.
- [ ] Quarantine record được archive với history, không xóa audit.
- [ ] Có monitoring recurrence sau re-enable.
- [ ] Dashboard hiển thị ownerless tests, active/expired quarantines và age.
- [ ] Metrics tính từ first failure, giữ original/revised deadlines.
- [ ] Báo cáo risk-weighted coverage gap cạnh quarantine percentage.
- [ ] Không khuyến khích xóa test để làm KPI đẹp hơn.
- [ ] Có weekly review và ưu tiên xử lý tests có impact cao nhất.

## 32. Tổng kết

**Quản lý người phụ trách, test bị cách ly và thời hạn xử lý là một cơ chế giữ chất lượng kiểm thử tích hợp theo thời gian.** Một integration test đỏ không được để tồn tại như tiếng ồn vô chủ, và một test bị cách ly không được biến mất khỏi hệ thống đo lường. Hãy phân biệt rõ ai chịu trách nhiệm đưa test trở lại, rủi ro nào đang thiếu bảo vệ, bằng chứng nào đã được quan sát và ngày nào quyền exception chấm dứt.

Mô hình có thể vận hành gồm: **stable logical test ID → accountable owner/backup/risk owner → first-failure evidence → triage có SLA → quarantine request nếu đủ điều kiện → independent approval và phạm vi hẹp → nonblocking quarantine lane có theo dõi → expiry UTC và escalation tự động → root-cause fix → isolated + full-suite verification → restore required coverage và lưu audit**.

Với JUnit, Spring TestContext và Testcontainers, việc sửa flakiness đòi hỏi hiểu transaction commit, listener readiness, scope fixture, Redis namespace, Kafka consumer group và lifecycle của các nguồn phụ thuộc. Rerun xanh không xóa một failure critical; `@Disabled` không thay được waiver; quá hạn không phải được gia hạn mặc định; một issue chuyển nhóm không làm mất accountable owner.

Cuối cùng, hãy đánh giá thành công bằng **thời gian từ lỗi đầu tiên tới lúc invariant được bảo vệ trở lại**, chứ không phải bằng số ticket đã đóng hoặc tỷ lệ pipeline xanh sau khi loại bỏ tests khó. Một quy trình bảo trì tốt cho phép đội phát triển tiếp tục làm việc với chi phí CI hợp lý nhưng vẫn biết chính xác rủi ro nào còn mở, ai xử lý nó, bằng chứng ở đâu và khi nào quality gate buộc phải chặn lại.
