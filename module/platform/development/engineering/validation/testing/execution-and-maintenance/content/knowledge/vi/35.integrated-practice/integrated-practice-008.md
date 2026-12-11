# Quản lý flaky test từ phát hiện, cách ly đến khôi phục

Flaky test là test có thể cho kết quả khác nhau khi chạy lại trong điều kiện được cho là tương đương, dù source và hành vi sản phẩm không đổi. Một lần pass sau retry không chứng minh failure trước đó đã biến mất. Nếu nhóm chỉ retry đến khi pipeline xanh, first-attempt failure sẽ bị che khuất, defect có thể lọt qua và người phát triển dần mất niềm tin vào quality gate.

Quản lý flaky test là một quy trình có vòng đời: phát hiện bằng dữ liệu, bảo toàn evidence, triage và tìm điều kiện gây lỗi, cách ly đúng phạm vi khi cần, sửa nguyên nhân, xác minh bằng repeated execution, rồi khôi phục test vào gate bình thường. Mỗi bước cần owner, trạng thái, timestamp và bằng chứng để người khác có thể truy vết.

Bài thực hành này dùng một tình huống xuyên suốt: test checkout UI thỉnh thoảng timeout khi chạy song song trên CI. Người học sẽ xây dựng hồ sơ failure, lập kế hoạch tái hiện, quyết định quarantine, sửa fixture và synchronization, xác minh fix, rồi bật lại gate.

## 1. Mục tiêu và kết quả cần đạt

Sau bài thực hành, người học có thể:
- Phân biệt flaky test với regression xác định, lỗi hạ tầng và test data không hợp lệ.
- Nhận diện dấu hiệu từ first-attempt failure, retry, lịch sử test và môi trường.
- Thu thập đủ metadata để tái hiện và so sánh từng attempt.
- Thiết kế thí nghiệm thay đổi từng biến như seed, order, concurrency hoặc process mode.
- Tạo quarantine có scope hẹp, owner, expiry và biện pháp kiểm soát bù.
- Chọn cách sửa phù hợp với race condition, shared fixture, timing, dependency hoặc resource leak.
- Đặt acceptance criteria và xác minh fix theo protocol lặp.
- Khôi phục test vào quality gate và theo dõi tái phát.
- Đo hiệu quả bằng failure rate, quarantine age, repair cycle time và reopen rate.

Sản phẩm bàn giao gồm: failure record, experiment plan, quyết định triage, quarantine record nếu cần, remediation plan, evidence trước/sau và quyết định restore.

## 2. Tình huống thực hành

Một nhóm duy trì dịch vụ checkout. Pipeline pull request chạy unit, API integration và UI journey test. Gần đây, test checkout journey có một số lần timeout ở bước chờ order summary hiển thị. Khi pipeline tự retry, lần chạy sau thường pass.

Thông tin ban đầu:

| Thuộc tính | Giá trị minh họa |
|---|---|
| Test ID | UI-CHK-142 |
| Test selector | CheckoutJourneyTest.confirmsOrderSummary |
| Suite | checkout-ui |
| Branch | pull request vào main |
| Environment | CI staging |
| Runner | Linux container, browser headless |
| Failure signature | order-summary-visible timeout |
| First-attempt history | 5 failure trong 80 execution gần nhất |
| Retry behavior | Một số failure pass ở attempt tiếp theo |
| Impact | PR feedback chậm và giảm độ tin cậy của UI gate |
| Suspected area | Browser session và customer fixture dùng chung |

Các số liệu chỉ dùng để minh họa. Trong dự án thật, thay bằng Test Run ID, commit, log, trace và thống kê thực tế.

### 2.1. Điều gì đã biết và chưa biết?

**Đã biết:**
- Failure xuất hiện ở cùng test ID.
- Có first-attempt failure.
- Một số lần retry pass.
- Failure được quan sát trên CI staging.

**Chưa biết:**
- Test có flaky thật hay đang gặp regression theo dữ liệu cụ thể.
- Failure phụ thuộc concurrency, test order hay runner load.
- Browser session hoặc customer fixture có bị chia sẻ giữa worker không.
- Dependency checkout có trả response chậm hay không.
- Test có chờ sai condition hoặc dùng sleep cố định không.

Không biến giả thuyết thành root cause khi chưa có evidence. Bước tiếp theo là bảo toàn failure và thu metadata.

## 3. Phát hiện flaky test từ tín hiệu CI

Nguồn phát hiện có thể gồm:
- Test pass/fail không nhất quán qua các execution.
- First-attempt failure nhưng retry pass.
- Retry count tăng theo test ID hoặc suite.
- Test bị quarantine hoặc allow-failure trong thời gian dài.
- Failure tập trung ở một runner, browser, OS hoặc dependency.
- Test pass khi chạy riêng nhưng fail trong suite hoặc khi chạy song song.
- P95 duration tăng bất thường hoặc timeout xuất hiện rải rác.
- Defect được phát hiện sau release dù test tương ứng từng pass.

### 3.1. Không coi mọi fail-then-pass là flaky

Một failure rồi pass sau retry là tín hiệu cần điều tra, chưa đủ để kết luận. Có thể là:
- **Flaky test:** cùng behavior và điều kiện tương đương nhưng kết quả không ổn định.
- **Regression phụ thuộc dữ liệu:** chỉ một input cụ thể làm test fail; retry tình cờ dùng trạng thái khác.
- **Infrastructure failure:** runner, network, browser service hoặc dependency bị gián đoạn.
- **Test setup defect:** fixture không được reset, dữ liệu dùng chung hoặc môi trường không sẵn sàng.
- **Product race/defect:** sản phẩm có hành vi không xác định dưới concurrency.
- **Test discovery/reporting issue:** attempt đầu thực tế không chạy đúng test hoặc report không đầy đủ.

Phân loại cần dựa trên failure signature, đầu vào, environment và log, không dựa riêng vào trạng thái cuối của job.

### 3.2. Chỉ số phát hiện ban đầu

Với 5 first-attempt failure trong 80 execution:

```text
observed_first_attempt_failure_rate = 5 / 80 = 6.25%
```

Đây là tỷ lệ quan sát trong mẫu, không phải xác suất cố định của test. Cần ghi cả tử số và mẫu số, cửa sổ thời gian, số branch/run và cách tính execution. Nếu nhiều attempt cùng một pipeline có tương quan, không xem chúng như các mẫu độc lập.

Có thể dùng các tín hiệu:
- First-attempt failure rate theo test ID.
- Flaky test count theo suite.
- Retry amplification.
- Quarantine age.
- Tỷ lệ test bị skip/disabled.
- Failure rate theo runner/browser/concurrency.
- Số defect liên kết với test hoặc behavior được bảo vệ.

## 4. Bảo toàn evidence trước khi retry

Khi phát hiện failure, trước hết lưu bằng chứng của attempt đầu. Không để retry ghi đè report hoặc log.

Evidence tối thiểu:
- Test Run ID, execution ID và Attempt ID.
- Test ID, class/method và suite.
- Commit SHA, branch và diff liên quan.
- Command, selector, profile và build tool version.
- JDK, OS, browser và driver version.
- Runner image/digest, worker, shard và concurrency.
- Data seed, order seed, fixture revision và namespace.
- Start/end time, duration và exit code.
- Assertion, exception, stack trace và failure signature.
- Application/service log, browser console và network trace.
- Screenshot/video/trace nếu là UI test.
- Dependency health, latency và resource metrics.
- Kết quả của từng attempt, bao gồm fail, pass, aborted và skipped.

### 4.1. Failure record mẫu

```yaml
failure:
  id: FAIL-CHK-2026-051
  test_id: UI-CHK-142
  test_run_id: run-2026-12011
  attempt_id: attempt-01
  commit: 7ac91e2
  branch: pull/482
  environment: ci-staging
  runner_image: "ui-runner@sha256:..."
  browser: "Chromium 132"
  worker_count: 4
  data_seed: 1042
  order_seed: 8831
  fixture_revision: checkout-fixtures-18
  result: FAILED
  failure_signature: order-summary-visible-timeout
  evidence:
    - console.log
    - browser-trace.zip
    - screenshot.png
    - junit-report.xml
```

Đây là record minh họa. Giá trị thật phải lấy từ CI và artifact. Không ghi secret, token, cookie hoặc dữ liệu cá nhân nhạy cảm vào manifest; lưu reference an toàn tới nơi có kiểm soát truy cập nếu cần.

### 4.2. Tách run, execution và attempt

- **Test Run:** một pipeline/build tổng thể.
- **Execution:** một test hoặc suite được chạy trong run.
- **Attempt:** một lần thực thi cụ thể, bao gồm retry.

Một test có thể có nhiều attempt trong cùng run. Cần giữ raw result từng attempt và trạng thái cuối của job. Fail-then-pass phải tiếp tục hiển thị là có first-attempt failure.

## 5. Triage và phân loại nguyên nhân

Triage hoàn tất khi có phân loại sơ bộ, severity/priority, owner, evidence và next action. Không cần chờ tìm ra root cause.

Một cây quyết định ban đầu:

```mermaid
flowchart TD
    F[First-attempt failure] --> E{Evidence complete?}
    E -->|No| C[Collect logs, trace and metadata]
    C --> E
    E -->|Yes| R{Same failure signature?}
    R -->|No| M[Compare failure categories]
    R -->|Yes| D{Reproduces deterministically?}
    D -->|Yes| P[Check product regression or input]
    D -->|No| V{Depends on runner or dependency?}
    V -->|Yes| I[Investigate infrastructure/dependency]
    V -->|No| T[Investigate test timing, order and isolation]
    P --> O[Assign owner and next action]
    I --> O
    T --> O
    M --> O
```

### 5.1. Bảng phân loại

| Dấu hiệu | Nguyên nhân cần kiểm tra | Evidence hữu ích |
|---|---|---|
| Cùng assertion fail với cùng input | Regression xác định | Request/response, state, commit diff |
| Fail rải rác cùng seed | Timing, race hoặc resource contention | Trace, worker, lock, latency |
| Chỉ fail với seed nhất định | Data boundary hoặc generator | Seed, generated input, counterexample |
| Chỉ fail khi chạy song song | Shared state hoặc race | Worker mapping, namespace, database records |
| Chỉ fail sau test khác | Order dependency hoặc cleanup thiếu | Test order, fixture state |
| Chỉ fail trên runner/browser cụ thể | Environment hoặc driver | Image digest, browser logs, resource metrics |
| Timeout ở nhiều test cùng thời điểm | Dependency hoặc hạ tầng chung | Service health, queue, network |
| Report thiếu hoặc test không discover | Harness/configuration | Discovery count, raw report, command |

Đừng gán tất cả timeout cho flaky UI. Một service chậm hoặc product race có thể là defect thật và cần giữ quality gate.

## 6. Thiết kế experiment để tái hiện

Trước khi chạy lặp lại, viết giả thuyết và xác định biến được giữ cố định hoặc thay đổi.

Ví dụ giả thuyết:
- H1: hai worker dùng chung browser session.
- H2: hai test dùng chung customer ID và ghi đè trạng thái.
- H3: test chờ sleep cố định thay vì chờ điều kiện thực.
- H4: checkout service có tail latency cao khi runner chịu tải.
- H5: test chỉ fail sau một test khác do cleanup không hoàn tất.

### 6.1. Baseline

Giữ cố định:
- Source commit.
- Test selector.
- JDK, browser, driver và runner image.
- Fixture revision và data seed.
- Dependency version.
- Timeout và configuration.
- Test order nếu đang kiểm tra cùng một chuỗi.

Chạy test riêng và ghi mọi attempt. Sau đó chạy suite trong cùng thứ tự ban đầu để so sánh. Cùng seed không đảm bảo clock, scheduling, network hoặc service state giống nhau; ghi rõ biến chưa kiểm soát.

### 6.2. Thay đổi từng biến

| Experiment | Biến thay đổi | Giữ cố định |
|---|---|---|
| E0 baseline | Không thay đổi | Tất cả metadata đã pin |
| E1 concurrency | Worker 1 → 4 | Commit, seed, fixture, runner |
| E2 test order | Thứ tự test | Commit, data, worker count |
| E3 process mode | Fresh process vs reused process | Test, seed, runtime |
| E4 fixture isolation | Shared fixture vs namespace riêng | Test, runner, concurrency |
| E5 runner | Image/browser version | Commit, selector, data |
| E6 dependency | Sandbox/service version | Commit, test, fixture |

Không đổi concurrency, seed và browser version cùng lúc. Nếu kết quả thay đổi, bạn cần biết biến nào có liên quan.

### 6.3. Chọn số lần chạy

Nếu mỗi execution độc lập có xác suất failure p, xác suất thấy ít nhất một failure sau n lần là:

```text
P(detect >= 1 failure) = 1 - (1 - p)^n
```

Muốn đạt xác suất phát hiện mục tiêu C:

```text
n >= ln(1 - C) / ln(1 - p)
```

Ví dụ, nếu giả định p = 5% và mục tiêu C = 95%, cần khoảng 59 lần chạy. Đây là phép tính theo mô hình độc lập và p không đổi. Trong CI thực tế, các lần chạy có thể tương quan; dùng kết quả như hướng dẫn lập kế hoạch, không phải bảo đảm.

Nếu không quan sát failure trong n lần độc lập, quy tắc gần đúng 3/n cho cận trên 95% của failure probability. Ví dụ 30 lần pass liên tiếp chỉ cho cận trên xấp xỉ 10%, chưa chứng minh xác suất lỗi dưới 1%.

## 7. Phân tích sâu theo các nguyên nhân thường gặp

### 7.1. Shared browser session hoặc fixture

Dấu hiệu:
- Failure tăng khi worker count tăng.
- Hai test ghi vào cùng account/session.
- Test pass khi chạy riêng.
- Log cho thấy session bị thay đổi hoặc đăng xuất giữa chừng.

Cách kiểm tra:
1. Ghi session ID giả danh hoặc namespace, không log cookie/secret.
2. Liên kết worker với fixture owner.
3. Chạy tuần tự và song song với cùng seed.
4. Kiểm tra setup/teardown có dùng resource chung không.
5. Xem test có đóng browser/session do test khác sở hữu không.

Cách sửa:
- Tạo browser session riêng cho mỗi test/worker theo lifecycle.
- Tạo customer/order namespace riêng cho từng run hoặc attempt.
- Teardown chỉ xóa resource do test sở hữu.
- Tránh static mutable state hoặc singleton giữ session.
- Bảo đảm cleanup chạy cả khi assertion fail.

### 7.2. Sleep cố định và timing race

Một test như sau dễ flaky:

```java
clickSubmit();
Thread.sleep(1000);
assertTrue(orderSummary.isDisplayed());
```

Một giây có thể đủ trên runner nhàn rỗi nhưng không đủ khi CI tải cao; cũng có thể làm test chậm khi response đến sớm.

Nên chờ condition với deadline rõ ràng. Ví dụ dùng Awaitility:

```java
clickSubmit();

await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() ->
        assertTrue(orderSummary.isDisplayed())
    );
```

Ví dụ cần dependency Awaitility và cách truy cập element phù hợp với UI framework đang dùng. Wait condition không được bỏ qua lỗi thật hoặc chờ vô hạn. Timeout phải phản ánh SLA của hành vi cần kiểm tra và khi hết hạn phải giữ screenshot/trace.

### 7.3. Test order dependency

Nếu test chỉ fail sau một test cụ thể:
- Lưu order seed và danh sách test trước nó.
- Chạy test lỗi riêng.
- Chạy chuỗi nghi vấn theo đúng thứ tự.
- Đảo thứ tự có kiểm soát.
- Giảm dần chuỗi test để tìm test gây rò rỉ state.
- Kiểm tra static field, cache, database, queue và cleanup.

Sửa bằng fixture độc lập, teardown đúng ownership và không dựa vào state của test trước. Nếu có một dependency thứ tự chủ đích, khai báo rõ trong suite và kiểm tra lifecycle của dependency đó.

### 7.4. External dependency hoặc runner load

Nếu nhiều test fail đồng thời hoặc latency tăng:
- So sánh service latency với timeout.
- Kiểm tra queue depth, connection pool và retry.
- Kiểm tra runner CPU/memory và network.
- Đối chiếu service deployment/version.
- Dùng sandbox hoặc stub cho kiểm tra không cần dependency thật.
- Giữ integration test thực tế ở một lane phù hợp.

Không tăng timeout một cách mù quáng. Timeout dài hơn có thể giảm false failure nhưng cũng che service degradation và làm pipeline chậm.

## 8. Quyết định quarantine có kiểm soát

Quarantine là cách cô lập tạm thời một test đã có bằng chứng không ổn định để nó không làm sai lệch quyết định gate chính trong lúc được sửa. Quarantine không phải pass, không xóa failure và không miễn toàn bộ suite.

Chỉ quarantine khi:
- Test ID và failure signature được xác định.
- Có evidence và lịch sử first-attempt failure.
- Đã triage và có owner.
- Có issue/remediation ticket.
- Có expiry và ngày review.
- Có biện pháp kiểm soát bù.
- Rule không thuộc nhóm non-waivable theo chính sách tổ chức.

Không quarantine vì test khó sửa, vì pipeline đang gấp hoặc vì chưa biết failure đến từ đâu.

### 8.1. Scope phải hẹp

Nên giới hạn theo:
- Test ID cụ thể.
- Suite/job cụ thể.
- Branch hoặc trigger cụ thể.
- Environment cụ thể.
- Failure signature cụ thể nếu công cụ hỗ trợ.
- Khoảng thời gian hiệu lực.

Tránh rule như “bỏ qua toàn bộ UI tests” hoặc “allow failure cho mọi timeout”. Nếu tool chỉ hỗ trợ pattern rộng, cần review danh sách test match trước khi bật.

### 8.2. Quarantine record

```yaml
quarantine:
  id: Q-CHK-014
  test_id: UI-CHK-142
  suite: checkout-ui
  pipeline: pull-request
  environment: ci-staging
  failure_signature: order-summary-visible-timeout
  owner: team-checkout
  ticket: QA-8421
  starts_at: "2026-12-11T00:00:00Z"
  expires_at: "2026-12-18T00:00:00Z"
  observation_lane: checkout-ui-quarantine
  mitigation:
    - checkout-api-contract
    - checkout-critical-smoke
  status: active
```

Đây là record mẫu. Pipeline phải giữ raw result là FAILED hoặc FLAKY và ghi decision là QUARANTINED/WAIVED. Không sửa raw test result thành PASSED.

### 8.3. Biện pháp bù

Trong thời gian quarantine, có thể:
- Tiếp tục chạy test trong observation lane không chặn.
- Chạy API contract test cho behavior liên quan.
- Chạy critical journey smoke.
- Thêm monitoring hoặc assertion ở layer khác.
- Giới hạn feature/release nếu rủi ro yêu cầu.
- Theo dõi failure signature và dependency health.

Ghi rõ kiểm tra thay thế bao phủ behavior nào và behavior nào vẫn chưa được xác minh. Một contract test không nhất thiết thay thế được browser interaction hoặc end-to-end flow.

### 8.4. Hết hạn và thu hồi

Khi expiry tới:
- Gate quay về chính sách mặc định.
- Nếu chưa fix, owner phải xin review/gia hạn mới có bằng chứng.
- Không tự động gia hạn chỉ vì ticket còn mở.
- Nếu mitigation không chạy hoặc rủi ro tăng, revoke sớm.
- Mọi lần thay đổi scope/expiry phải có audit trail.

Nếu exception metadata không hợp lệ hoặc policy service không khả dụng, gate bắt buộc nên fail-closed theo chính sách tổ chức.

## 9. Lập remediation plan

Sau khi xác định nguyên nhân hoặc giả thuyết đủ mạnh, lập kế hoạch xử lý có thể review.

| Trường | Ví dụ |
|---|---|
| Debt/issue ID | TD-CHK-014 |
| Test ID | UI-CHK-142 |
| Root cause | Shared customer fixture giữa worker |
| Evidence | 5/80 first-attempt failure, worker trace |
| Action | Namespace customer/session theo worker |
| Owner | Checkout QA |
| Dependency | Test data factory |
| Target | Sprint 12 |
| Acceptance | Không dùng shared session; repeated run theo concurrency mục tiêu |
| Restore condition | Quality gate bình thường pass và quarantine được gỡ |

Nếu root cause chưa xác nhận, ghi hypothesis và thí nghiệm tiếp theo. Không ghi một giả thuyết thành root cause đã kết luận.

### 9.1. Chia việc thành thay đổi nhỏ

Một PR có thể tập trung:
1. Thêm metadata/namespace cho fixture.
2. Sửa lifecycle browser session.
3. Thay sleep cố định bằng wait condition.
4. Bổ sung artifact khi timeout.
5. Cập nhật CI quarantine/observation lane.

Nếu thay đổi nhiều yếu tố cùng lúc, vẫn có thể khó biết fix nào giải quyết vấn đề. Chọn cách chia dựa trên coupling và khả năng review; giữ protocol xác minh thống nhất.

## 10. Xác minh fix bằng repeated execution

Một lần pass không đủ để gỡ quarantine cho test từng flaky. Xác minh phải kiểm tra đúng điều kiện đã làm test fail.

Protocol có thể gồm:
- Cùng commit sau fix và test selector.
- Cùng fixture/data seed gây failure.
- Cùng test order hoặc order seed.
- Cùng worker count/concurrency mục tiêu.
- Cùng runner/browser class.
- Cùng dependency version hoặc sandbox.
- Lưu raw result cho từng attempt.
- Theo dõi duration và failure signature.

### 10.1. Ví dụ ma trận xác minh

| Điều kiện | Attempts | First-attempt failures | Mục đích |
|---|---:|---:|---|
| Test riêng, 1 worker | 30 | 0 | Baseline tuần tự |
| Suite, 4 worker | 60 | 0 | Kiểm tra concurrency mục tiêu |
| Seed gây failure cũ | 20 | 0 | Replay điều kiện cũ |
| Test sau nhóm test nghi vấn | 30 | 0 | Kiểm tra order dependency |

Các con số chỉ là ví dụ. Chọn số lần theo failure history, criticality, xác suất cần phát hiện và ngân sách. Các lần chạy trên cùng runner hoặc dependency có thể tương quan; nếu vậy, bổ sung runner/time window khác hoặc ghi rõ giới hạn.

### 10.2. Tiêu chí restore

Có thể gỡ quarantine khi:
- Root cause đã được sửa hoặc rủi ro còn lại đã được đánh giá lại.
- Test pass trên điều kiện mục tiêu.
- Repeated execution đạt protocol đã thống nhất.
- Không còn first-attempt failure ngoài ngưỡng chấp nhận đã định.
- Test discovery và report đầy đủ.
- Assertion vẫn kiểm tra đúng behavior.
- Fixture cleanup và isolation được xác minh.
- Owner và QA/test lead review evidence.
- Quality gate bình thường được bật lại.

Không đặt điều kiện chỉ “pass một lần”. Với test critical, có thể cần coverage bổ sung hoặc kiểm tra manual/contract theo release policy.

## 11. Khôi phục test vào quality gate

Khôi phục là một thay đổi vận hành có kiểm soát:
1. Xác nhận acceptance criteria đạt.
2. Lưu evidence trước/sau và link PR.
3. Xóa quarantine rule hoặc đổi trạng thái sang resolved.
4. Bật lại gate cho đúng branch/job/environment.
5. Kiểm tra test được discover và thực thi.
6. Chạy pipeline tiêu chuẩn trên commit đã xác minh.
7. Xác nhận raw result và gate decision hiển thị riêng.
8. Đóng issue/quarantine record sau khi evidence được lưu.

Nếu pipeline cache policy, cần xác nhận run mới dùng policy version đã cập nhật. Không tuyên bố restore thành công chỉ vì đã xóa label hoặc sửa YAML; cần kiểm tra behavior gate trên run thực tế.

### 11.1. Theo dõi sau restore

Trong một cửa sổ theo dõi phù hợp:
- First-attempt failure rate.
- Retry count.
- Failure signature mới.
- Duration P50/P90.
- Runner/browser/dependency liên quan.
- Reopen hoặc quarantine lại.
- Defect escape ở behavior được test bảo vệ.

Nếu test tái phát, tạo incident/debt item mới hoặc reopen item cũ theo chính sách; giữ lịch sử lần restore trước. Không xóa dữ liệu cũ để làm đẹp trend.

## 12. Cấu hình CI và hiển thị trạng thái trung thực

Một pipeline cần phân biệt:
- PASSED: test thực thi và pass ở attempt đầu theo policy.
- FAILED: test fail và gate chặn.
- FLAKY: có first-attempt failure nhưng attempt sau pass.
- QUARANTINED: test được cô lập theo exception còn hiệu lực.
- SKIPPED: test không thực thi.
- ABORTED: run bị hủy trước khi có kết quả hợp lệ.
- NOT_DISCOVERED: test không được tìm thấy trong selection.

Không gộp FLAKY, QUARANTINED hoặc SKIPPED thành PASSED. Dashboard có thể hiển thị pipeline tiếp tục theo exception, nhưng raw test status phải còn nguyên.

Ví dụ policy khái niệm:

```yaml
quality_gate:
  required_suites:
    - checkout-api
    - checkout-critical-ui

  quarantine:
    - test_id: UI-CHK-142
      branch_scope: pull-request
      environment: ci-staging
      expires_at: "2026-12-18T00:00:00Z"
      owner: team-checkout
      observation_lane: checkout-ui-quarantine

  reporting:
    preserve_first_attempt: true
    upload_all_attempts: true
    distinguish_waived_from_passed: true
```

Đây là ví dụ policy, không phải cấu hình áp dụng trực tiếp cho mọi CI provider. Kiểm tra schema, quyền, expiry và cách match test ID trước khi dùng.

## 13. Metric đánh giá vòng đời flaky test

| Metric | Cách đo | Dùng để |
|---|---|---|
| First-attempt failure rate | First attempts fail / total first attempts | Độ tin cậy ban đầu |
| Flaky test rate | Test có kết quả khác nhau trong cửa sổ / test được theo dõi | Phạm vi flakiness |
| Retry amplification | Tổng attempts / số first attempts | Chi phí retry |
| Time to triage | Failure detected → triage completed | Tốc độ phân loại |
| Repair cycle time | Ready for work → fix verified | Thời gian trả nợ |
| Quarantine age | Now hoặc resolved_at − quarantined_at | Nợ bị cô lập kéo dài |
| Restore success rate | Test không tái phát trong cửa sổ theo dõi / test đã restore | Độ bền của fix |
| Reopen rate | Item mở lại / item đã đóng | Chất lượng xác minh |
| Evidence completeness | Run có đủ artifact / run cần điều tra | Khả năng truy vết |

Báo cả tử số, mẫu số, cửa sổ thời gian và sample count. Không so sánh team chỉ bằng một tỷ lệ tổng nếu test mix, runner hoặc criticality khác nhau.

### 13.1. Dashboard theo trạng thái

Dashboard nên cho thấy:
- Flaky test mới phát hiện.
- Test đang triage và age.
- Test đang quarantine, owner và expiry.
- Test đang sửa và dependency bị block.
- Test đang verification pending.
- Test đã restore và cửa sổ theo dõi.
- Test tái phát hoặc quarantine lại.

Mỗi dòng nên link tới test ID, failure record, issue, CI run và evidence. Một dashboard chỉ có số đếm mà không drill down tới raw run sẽ khó giúp điều tra.

## 14. Runbook cho người trực CI

Khi nhận cảnh báo flaky test:

1. Mở Test Run và xác định first-attempt failure.
2. Lưu report/log/trace trước khi rerun.
3. Kiểm tra retry và các attempt sau.
4. So sánh commit, seed, worker, runner và dependency.
5. Kiểm tra test có failure history hoặc quarantine đang hoạt động không.
6. Phân loại sơ bộ và gán owner.
7. Nếu cần quarantine, xác nhận scope, expiry, mitigation và approver.
8. Tạo experiment plan để thay đổi từng biến.
9. Theo dõi remediation và verification.
10. Chỉ restore sau khi acceptance criteria đạt.

### 14.1. Thông tin không được bỏ qua

- Test ID và selector.
- First-attempt result.
- Run/attempt ID.
- Commit SHA.
- Failure signature.
- Runner/browser/dependency.
- Seed/order/concurrency.
- Evidence path.
- Owner và next action.
- Quarantine ID/expiry nếu có.

Không gửi token, cookie, credential hoặc dữ liệu cá nhân vào ticket/log công khai. Redact trước khi upload artifact.

## 15. Bài thực hành: xử lý UI-CHK-142

Hãy làm theo các giai đoạn dưới đây. Dùng dữ liệu mẫu trong bài hoặc thay bằng một test flaky đã được phép điều tra trong môi trường của nhóm.

### Giai đoạn A — Phát hiện và ghi nhận

1. Tạo failure record cho UI-CHK-142.
2. Ghi first-attempt failure và mọi retry riêng.
3. Liên kết Test Run ID, commit, runner, browser và fixture revision.
4. Tính tỷ lệ quan sát từ lịch sử 80 execution.
5. Viết rõ điều đã biết và điều chưa biết.

**Đầu ra:** failure record và evidence bundle.

### Giai đoạn B — Triage

1. Phân loại sơ bộ: product, test, environment, data hoặc unknown.
2. Chọn severity và owner.
3. Ghi next action.
4. Không kết luận root cause nếu chưa có evidence.
5. Ghi thời gian từ detected đến triage complete.

**Đầu ra:** triage record có classification, owner và timestamp.

### Giai đoạn C — Experiment

1. Chạy baseline cùng commit, selector, seed và runner.
2. Chạy test riêng rồi chạy trong suite.
3. Thử worker count 1 và 4.
4. So sánh fixture shared với namespace riêng.
5. Lưu mọi attempt và failure signature.
6. Ghi giả thuyết nào được hỗ trợ hoặc bị bác bỏ.

**Đầu ra:** experiment matrix và bảng kết quả.

### Giai đoạn D — Quarantine nếu cần

1. Xác định test ID và failure signature.
2. Giới hạn branch, job và environment.
3. Gán owner, ticket và approver.
4. Đặt expiry ngắn có cơ sở.
5. Chọn contract/smoke test làm mitigation.
6. Giữ test trong observation lane.
7. Xác nhận report vẫn hiển thị raw failure.

**Đầu ra:** quarantine record và mitigation evidence.

### Giai đoạn E — Remediation

1. Sửa shared session hoặc fixture theo evidence.
2. Thay sleep cố định bằng wait condition có deadline nếu phù hợp.
3. Bổ sung artifact khi timeout.
4. Xác minh cleanup và isolation giữa worker.
5. Review diff và acceptance criteria.

**Đầu ra:** PR/remediation record và test report.

### Giai đoạn F — Verification và restore

1. Chạy repeated execution theo điều kiện cũ.
2. Chạy suite ở concurrency mục tiêu.
3. Xác nhận first-attempt result và mọi retry.
4. Review failure rate, duration và evidence.
5. Gỡ quarantine và bật gate bình thường.
6. Chạy pipeline mới để xác nhận policy đã có hiệu lực.
7. Theo dõi sau restore.

**Đầu ra:** restore decision và evidence trước/sau.

## 16. Mẫu báo cáo kết thúc điều tra

```yaml
flaky_test_case:
  test_id: UI-CHK-142
  status: restored
  classification: test_defect
  root_cause: shared_customer_fixture_between_workers

  detection:
    first_attempt_failures: 5
    first_attempt_executions: 80
    observed_failure_rate: "6.25%"
    retry_passes: 4

  quarantine:
    used: true
    id: Q-CHK-014
    scope: pull-request/ci-staging/checkout-ui
    owner: team-checkout
    expired_or_removed_at: "2026-12-16T10:00:00Z"

  remediation:
    change: unique_customer_namespace_per_worker
    pull_request: PR-482
    verified_at: "2026-12-16T09:30:00Z"

  verification:
    protocol: "same seed, 4 workers, repeated execution"
    attempts: 60
    first_attempt_failures: 0
    evidence:
      - verification-report.xml
      - browser-trace-summary.txt

  restore:
    gate_enabled: true
    restore_run: run-restore-482
    owner_approval: qa-lead
```

Đây là mẫu báo cáo, không phải kết quả thực tế. Chỉ ghi restored khi test đã được chạy lại trên gate bình thường và có evidence. Nếu còn failure hoặc verification chưa đủ, trạng thái phải là verification_pending hoặc quarantined.

## 17. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Retry đến khi pass | Che first-attempt failure | Lưu raw result từng attempt |
| Gọi mọi timeout là flaky | Có thể bỏ sót product/infrastructure defect | Triage theo signature và evidence |
| Quarantine cả suite | Che failure không liên quan | Scope theo test ID và condition |
| Quarantine không expiry | Test bị loại khỏi gate vô thời hạn | Owner, deadline và review |
| Dừng chạy test khi quarantine | Mất dữ liệu về khả năng phục hồi | Observation lane |
| Tăng timeout vô điều kiện | Che degradation và làm CI chậm | Đo latency và đặt deadline theo behavior |
| Thay nhiều biến cùng lúc | Không xác định nguyên nhân | One-variable experiments |
| Chỉ chạy test riêng | Bỏ qua order/shared-state issue | Chạy lại suite/chuỗi nghi vấn |
| Gỡ quarantine sau một lần pass | Fix có thể chưa bền | Repeated verification |
| Đóng issue sau khi merge | Chưa chứng minh behavior ổn định | Đóng sau restore evidence |
| Không giữ artifact đầu tiên | Mất bằng chứng quan trọng | Upload artifact trước retry |
| Gộp waived thành passed | Báo cáo chất lượng sai | Giữ raw result và decision riêng |

## 18. Checklist vận hành

**Phát hiện và evidence**
- [ ] Có test ID, Test Run ID và Attempt ID.
- [ ] First-attempt failure được bảo toàn.
- [ ] Có commit, runner, browser, dependency và fixture metadata.
- [ ] Có log, report, trace/screenshot phù hợp.
- [ ] Secret và dữ liệu nhạy cảm đã được redacted.

**Triage và experiment**
- [ ] Đã phân loại sơ bộ và gán owner.
- [ ] Giả thuyết được ghi riêng với root cause.
- [ ] Có baseline và biến kiểm soát.
- [ ] Mỗi experiment thay đổi một biến chính.
- [ ] Có kết quả từng attempt và sample count.
- [ ] Có giới hạn thống kê và biến chưa kiểm soát.

**Quarantine và remediation**
- [ ] Quarantine chỉ match test/condition cần thiết.
- [ ] Có ticket, owner, approver và expiry.
- [ ] Có mitigation và observation lane.
- [ ] Raw failure vẫn hiển thị.
- [ ] Fix xử lý nguyên nhân theo evidence.
- [ ] Acceptance criteria đo được.

**Verification và restore**
- [ ] Repeated execution chạy theo điều kiện gây lỗi.
- [ ] Concurrency và test order mục tiêu được kiểm tra.
- [ ] Fixture cleanup và isolation được xác minh.
- [ ] Evidence trước/sau được lưu.
- [ ] Gate bình thường đã bật lại trên run mới.
- [ ] Quarantine được gỡ và audit trail cập nhật.
- [ ] Có cửa sổ theo dõi sau restore.

Quản lý flaky test kết thúc khi test đã được khôi phục vào quality gate với bằng chứng đủ mạnh, không phải khi pipeline vừa xanh sau retry. Giữ nguyên first-attempt failure, xác định điều kiện gây lỗi bằng thí nghiệm có kiểm soát, quarantine đúng phạm vi và có hạn, sửa nguyên nhân, rồi xác minh trên cùng điều kiện đã từng làm test thất bại. Theo dõi sau restore để phát hiện tái phát và giữ lịch sử đầy đủ cho những lần điều tra tiếp theo.
