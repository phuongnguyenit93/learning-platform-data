# Quản lý flaky test và phân biệt lỗi ứng dụng với lỗi môi trường

## 1. Vấn đề: một test đỏ rồi xanh không có nghĩa lỗi đã biến mất

Trong quá trình phát triển ứng dụng **Android và iOS**, một UI test có thể **FAIL ở lần đầu, PASS khi chạy lại**, dù không đổi code hay dữ liệu fixture. Đó là dấu hiệu **không ổn định (flaky)**, nhưng chưa cho biết lỗi nằm trong ứng dụng, test harness, môi trường thiết bị, dịch vụ phụ thuộc hay bản thân yêu cầu sản phẩm. Nếu CI tự thử lại tới khi xanh rồi che lần lỗi đầu, đội phát triển có thể **phát hành lỗi mất chứng từ, sai tài khoản hoặc giao dịch bị xử lý lặp**.

Bài **“Quản lý flaky test và phân biệt lỗi ứng dụng với lỗi môi trường”** thuộc chương **“Chiến lược kiểm thử”** của module **MOBILE_APPLICATION_DEVELOPMENT**. Module tập trung thiết kế, kiểm thử và phát hành ứng dụng di động trên Android/iOS, làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá các giải pháp đa nền tảng. Ở đây ta học cách **phân loại, tái hiện, sửa và quản trị flaky test** mà không đánh đổi tính đúng đắn của sản phẩm để lấy bảng CI toàn màu xanh.

**Tình huống xuyên suốt — Delivery (dữ liệu giả định):** tài xế **A** thuộc `org-1` có quyền với đơn **73**, đã chụp `proof-73` dung lượng **18 MiB = 18.874.368 byte** và tạo outbox operation `op-73`. Tài xế **B** chỉ có quyền đơn **91** và dùng chung máy sau khi A đăng xuất. Backend phải tạo tối đa **một** biên nhận nghiệp vụ `BB-73` cho `op-73`. Test có thể quan sát “không thấy đơn 73” khi B mở app, hoặc kiểm tra “upload hoàn tất” sau khi mạng được bật lại. Nếu test thỉnh thoảng thấy chứng từ của A ở UI B, đây **không được mặc định là lỗi hạ tầng** chỉ vì chạy lại PASS.

Các ID `FL-xx`, `run-xx`, `rc2`, các mốc thời gian, tỷ lệ, ngưỡng và thiết bị ghi trong bài là **fixture học tập**, không phải log production hoặc cam kết SLA. Mỗi ca trong ma trận kiểm thử là **độc lập**, trừ trường hợp có timeline rõ ràng.

### Mục tiêu sau bài học

Người học có thể:

1. Định nghĩa flaky test dựa vào **sự không nhất quán của kết quả trong cùng điều kiện đã kiểm soát**, thay vì chỉ dựa vào một lần đỏ.
2. Phân biệt **lỗi ứng dụng**, **lỗi mã test/automation**, **lỗi môi trường/lab**, **dịch vụ phụ thuộc** và **đặc tả kỳ vọng sai**.
3. Lưu toàn bộ **first attempt, retry attempts, run seed, app/test build, OS/device, môi trường** để điều tra.
4. Dùng **synchronization, injected clock/scheduler, fake network, stable fixtures** thay `sleep` tùy ý trong Android/iOS tests.
5. Phân tích lỗi do **race, state leak, lifecycle, permission, background constraints, test sharding** và thứ tự test.
6. Ước lượng **first-run failure rate, fail→pass rate, infra-inconclusive rate** mà không che mẫu số hoặc đổi FAIL thành PASS.
7. Tái hiện lỗi theo phép thử kiểm soát: fixed seed, isolated device, changed one dimension, captured traces.
8. Áp dụng chính sách **quarantine có owner, thời hạn, thay thế coverage và điều kiện thoát**.
9. Đặt **release gate P0/P1** chặn lỗi bảo mật/mất dữ liệu, kể cả khi suite còn lại PASS.
10. Viết policy unit tests Kotlin/JUnit và Swift/XCTest, lập runbook và kiểm tra ca thực hành theo rubric.

## 2. Các định nghĩa cần thống nhất trước khi phân loại

| Thuật ngữ | Định nghĩa thao tác | Cần tránh kết luận |
| --- | --- | --- |
| **Deterministic pass** | Cùng input và trạng thái kiểm soát luôn đạt assertion đã định | “Test có chất lượng vì chạy nhanh” |
| **Consistent failure** | Lỗi tái hiện ổn định dưới một cấu hình | “Đây không thể là bug ứng dụng vì luôn đỏ” |
| **Flaky test** | Có PASS và FAIL giữa những attempts tưởng như tương đương | “Chắc chắn chỉ do CI” |
| **Intermittent app defect** | Hành vi **ứng dụng thực sự sai** theo timing/scheduling/state hiếm | “Chạy lại xanh nên không có product bug” |
| **Flaky test implementation** | Assertion/setup/wait của test sai hoặc thiếu đồng bộ; app có thể vẫn đúng | “Mọi timeout đều là bug app” |
| **Infrastructure/environment failure** | Runner, device, OS image, lab service, quota hay mạng test hỏng ngoài contract sản phẩm | “Cứ gặp network error thì miễn kiểm tra app” |
| **External dependency incident** | Backend staging, push provider, sandbox payment hoặc auth test provider không sẵn | “External ⇒ bỏ qua tất cả, kể cả app UX” |
| **Inconclusive** | Không đủ evidence kết luận đúng/sai | “PASS mặc định” |
| **Regression** | Bản build mới thay đổi behavior làm vi phạm requirement | “Lỗi xuất hiện trên OS mới nên hẳn do OS” |
| **Nondeterministic test result** | Lịch thực thi, ngẫu nhiên, đồng hồ, network hoặc state ảnh hưởng kết quả | “Ngẫu nhiên là không thể debug” |

**Flaky là thuộc tính quan sát của bài test, không phải root-cause category**. Một ca flaky có thể do **race trong ứng dụng thật** và là sự cố nghiêm trọng. Ngược lại, một ca luôn FAIL có thể do SDK path sai hoặc yêu cầu UI test lỗi thời. Không được dùng nhãn flaky làm lý do tự động hạ severity.

### 2.1. “Cùng điều kiện” thực sự bao gồm gì?

Hai attempts chỉ có thể so sánh khi ghi đầy đủ:
- **App build SHA**, test code SHA, variant debug/release, targetSdk/deployment target.
- OS/API/patch, model/OEM/ABI, physical vs emulator/Simulator, locale/timezone.
- Test fixture/account/tenant/order ID, DB state/permission, app data reset.
- Backend version, test environment, feature flags, provider sandbox, network shaping.
- Scheduler/clock/random seed, execution/sharding/order, concurrency/parallelism.
- Battery saver, storage, thermal/background state khi ảnh hưởng feature.

Nếu lần đầu chạy `rc1`, lần sau `rc2` hoặc iOS runtime khác, **đó không phải bằng chứng flakiness của cùng build**. Khi một yếu tố được thay có chủ đích, ghi đó là **controlled experiment**, không gộp đếm như retry tương đương.

## 3. Những dạng lỗi thường bị gộp sai thành “flaky”

### 3.1. Những ví dụ trong Delivery

1. Test mong button “Gửi” xuất hiện sau 300 ms, nhưng máy chậm mất 450 ms; UI sau đó đúng → **test synchronization/timeout issue** có thể là nguyên nhân, cần đo thời gian sản phẩm thực sự được phép đáp ứng.
2. `op-73` upload được backend commit hai lần khi ACK bị mất → **app/backend idempotency defect**, dù chỉ xảy ra 1/100 lần.
3. B thỉnh thoảng thấy cache ảnh của A sau account switch khi callback cũ đến muộn → **privacy defect P0**, không thể quarantine cho qua.
4. Firebase Test Lab báo device infrastructure error trước khi test method chạy → **environment/inconclusive**, chưa đánh giá app.
5. Test A/B dùng chung tài khoản staging và data cleanup của suite khác xóa đơn 73 → **fixture isolation/test environment defect**.
6. iOS screenshot golden fail chỉ vì máy bật chữ lớn mà fixture chưa cố định locale/dynamic type → có thể là **test setup defect**, nhưng nếu UI không đọc được ở chữ lớn thật, đó là **accessibility defect**.
7. Android WorkManager không dispatch đúng sau 5 giây dù constraint/power quota chưa thỏa → **test expectation sai** nếu đặc tả không hứa giờ dispatch; không tự khẳng định WorkManager hỏng.
8. Android app crash vì permission bị thu hồi khi quay lại foreground → **app defect**, dù dialog OS xuất hiện khác trên OEM.
9. Xcode runner không cài được app do signing/provisioning trong test lab → **environment/build deployment issue**, phải điều tra release config nếu chính release package cũng sai.
10. Mạng staging trả 503: nếu không có SLA staging, đây có thể là dependency outage; **nhưng app vẫn phải xử lý retry/error UI theo contract**, không được tự bỏ test phản ứng 503.

### 3.2. Câu hỏi đầu tiên không phải “ai chịu lỗi?”

Nên hỏi: **“Một hành vi user-visible hoặc invariant nghiệp vụ có thực sự bị vi phạm dưới điều kiện này không?”** Nếu có, giữ lỗi sản phẩm ngay cả khi trigger đến từ OS/OEM/mạng. Nếu test chạy trước khi app sẵn mà không đợi đúng signal, sửa test. Nếu runner chết trước khi app launch, cần báo hạ tầng và chạy lại trên thiết bị kiểm soát. Những câu hỏi này giúp tránh văn hóa đổ lỗi qua lại giữa QA, Android, iOS, backend và DevOps.

## 4. Taxonomy hai trục: nơi quan sát và nguyên nhân được xác minh

**Quan sát ở đâu** và **nguyên nhân là gì** là hai trục độc lập. Đừng chỉ có một nhãn `CI_FLAKY`.

| Trục **observed symptom** | Ví dụ evidence | Có thể do |
| --- | --- | --- |
| Assertion mismatch | Expected “1 receipt”, observed “2” | App/backend race hoặc fixture sai |
| Timeout | UI không hiển thị trong thời hạn test | App deadlock, sync test thiếu, device overload |
| Process crash/ANR | Tombstone, crash log | App defect, OS/hardware/library, OOM |
| Runner/bootstrap failure | Không chạy được test case | Signing, provisioning, ADB/Xcode runner, quota |
| HTTP/network failure | 401/403/429/503, DNS, TLS | Auth app, backend test, provider outage |
| Visual/snapshot diff | Pixel/font/insets/locale | Regression UI, font/rendering, golden sai |
| Missing event | Không thấy push/WorkManager/BGTask | OS dispatch policy, permission, test assumption, app |
| Duplicate side effect | Hai upload/charge/grant | Idempotency app/backend hoặc test đã kích hoạt hai lần |

| Trục **root-cause class** | Bằng chứng để gắn nhãn | Chủ sở hữu ban đầu |
| --- | --- | --- |
| `APP_DEFECT` | Behavior/invariant sai có thể tái hiện với setup hợp lệ | Feature owner Android/iOS |
| `BACKEND_DEFECT` | Server commit/auth/API invariant sai | Backend/API owner |
| `TEST_DEFECT` | Test script/assertion/wait/setup tạo fail, app vẫn đúng trong cùng contract | Test/feature author |
| `TEST_DATA_DEFECT` | Fixture chia sẻ, rác state, giả lập server inconsistency | QA/data platform |
| `LAB_INFRA_DEFECT` | Emulator/Simulator/ADB/Xcode/cloud device crash trước verdict app | CI/device-lab owner |
| `EXTERNAL_DEPENDENCY` | Provider/sandbox/dịch vụ staging ngoài phạm vi app lỗi, có outage evidence | Integration/operations |
| `SPEC_OR_EXPECTATION_DEFECT` | Assertion không phản ánh requirement/OS guarantee | Product + QA |
| `UNKNOWN` | Evidence chưa đủ để gán root cause | Triage owner chịu trách nhiệm tiếp |

**Nguyên tắc:** root cause **UNKNOWN** là trạng thái điều tra hợp lệ, **không** phải lý do tự PASS. `LAB_INFRA_DEFECT` chỉ được xác nhận nếu có dấu hiệu khách quan về lab: device unavailable, runner failed, cloud incident, device process không khởi động v.v.; không dùng “chỉ fail trên CI” làm bằng chứng đủ. Một test có thể có **hai nguyên nhân cùng lúc** (staging quá tải + app timeout handling sai), nên record có primary/secondary root causes và chỉ đóng khi invariant đã được đánh giá.

### 4.1. Ưu tiên bảo mật và dữ liệu vượt nhãn môi trường

Nếu test chạy khi mạng thật chập chờn và ứng dụng làm mất chứng từ, **mạng là trigger, app có lỗi xử lý**. Nếu OS giết process theo quyền bình thường và app khôi phục bằng session A khi B active, đó là **APP_DEFECT/P0**. Không hạ severity vì “đây là behavior OS”.

## 5. Severity, priority và trạng thái triage là ba trường khác nhau

| Trường | Câu hỏi | Giá trị ví dụ |
| --- | --- | --- |
| **Severity** | Lỗi gây hậu quả lớn đến đâu? | P0 privacy/data loss, P1 core flow, P2 cosmetic |
| **Priority** | Sửa khi nào so với công việc khác? | Fix before merge, before RC, scheduled |
| **Confidence** | Mức chắc chắn về root cause? | Confirmed, Probable, Suspected, Unknown |
| **Investigation status** | Đang ở bước nào? | New → Investigating → Reproduced → Fixed → Verified |
| **Flakiness signal** | Kết quả giữa attempts có thay đổi? | FlakyObserved, ConsistentlyFailing, Unknown |
| **Execution outcome** | Attempt cụ thể kết thúc ra sao? | PASS/FAIL/INCONCLUSIVE/NOT_RUN |
| **Quarantine status** | Có tạm rút khỏi blocking suite? | None/Approved/Expired |
| **Release decision** | Gate có được qua không? | GO/NO_GO/EXCEPTION_REVIEW |

Đừng dùng `PASS_AFTER_RETRY` làm root-cause class. Đó chỉ là **một pattern của attempts**; nó vẫn có thể là P0 product defect. Nếu cần trạng thái tổng hợp trên dashboard, dùng `FLAKY_OBSERVED` và giữ mảng attempts nguyên vẹn.

### 5.1. Một file log “Test failed” không chứng minh app fail

Ví dụ `AssertionError: expected tasksScreen` có thể xuất hiện khi test chưa đợi authentication restore. Root cause cần xem time trace:
- `t0` click shortcut.
- `t1` app khởi tạo DB.
- `t2` test assert màn tasks **trước** `t3` auth ready.
- `t4` UI tasks hiển thị đúng.

Nếu product UX không đòi tasks xuất hiện trước `t2` và test thiếu wait, đó là **TEST_DEFECT**. Nhưng nếu có SLA “mở trang công việc trong ≤2 giây” và app mất 10 giây do regression, phải coi **APP_PERFORMANCE_DEFECT**, không chỉ tăng wait 30 giây.

## 6. Quy trình triage: từ đỏ trên CI đến kết luận có bằng chứng

~~~mermaid
flowchart TD
    A["First attempt FAIL / INCONCLUSIVE"]
    B["Freeze evidence: build, device, logs, video, server state"]
    C{"Test actually started?"}
    D["Triage lab/bootstrap; rerun with provenance"]
    E{"Business invariant violated?"}
    F["Open APP/BACKEND P0/P1 issue"]
    G["Check test oracle, wait and fixtures"]
    H{"Root cause confirmed?"}
    I["Assign TEST/DATA/INFRA/EXTERNAL owner"]
    J["UNKNOWN: controlled experiments"]
    K["Fix root cause, add deterministic regression"]
    L["Run repeated + cross-device verification"]
    M["Gate review, document first failure + retry"]
    A --> B --> C
    C -->|No| D --> M
    C -->|Yes| E
    E -->|Yes| F --> K
    E -->|No/unclear| G --> H
    H -->|Yes| I --> K
    H -->|No| J --> K
    K --> L --> M
~~~

**Quan trọng:** nhánh “no/unclear” không phải phép chứng minh app đúng. Nếu chưa thể biết data có bị mất, giữ `UNKNOWN`, nêu rõ mức rủi ro và người phụ trách. Phép thử “run again” có ích để thu thêm evidence, **không phải thuật toán tự động phân loại root cause**.

### 6.1. Runbook lần đầu thấy lỗi

1. **Không xóa kết quả đầu:** lưu test name/attempt ID, build SHA, test revision, máy/OS/API/locale, video/logcat/xcresult, crash dumps, backend request IDs.
2. **Xác định boundary:** test có chạy tới app launch, màn liên quan, HTTP call, assertion không?
3. **Đọc assertion trước:** expectation có phản ánh UX/API contract hay là sleep/snapshot cũ?
4. **Xác nhận trạng thái môi trường:** thiết bị có đúng OS? quyền đã reset? staging/CI có outage? data fixture bị tranh chấp?
5. **Kiểm tra invariant nghiệp vụ:** owner A/B, một receipt, checksum file, quyền permission, server state; nếu sai, phân loại app/backend.
6. **Đề xuất giả thuyết:** race lifecycle, async wait, shared fixture, network throttling, OS quota, device CPU.
7. **Chạy thí nghiệm có kiểm soát:** cùng build/fixture/seed nhưng đổi **một trục**; ghi cả run FAIL/PASS.
8. **Gán owner và issue:** root cause đã đủ evidence? nếu chưa, ghi `UNKNOWN` và kế hoạch tái hiện.
9. **Sửa nguyên nhân và test:** fake clock, idling/expectations, account scope, backend CAS/unique constraint, device health.
10. **Xác minh ổn định:** nhiều attempts + OS/device có rủi ro + release build; không bỏ test P0 chỉ để CI xanh.

## 7. Gói bằng chứng: tối thiểu phải đủ để người khác tái hiện

Một record nên chứa **test execution**, không phải chỉ tên suite và màu xanh.

~~~json
{
  "runId": "run-2026-12-15-rc2",
  "testId": "FL-31",
  "attempt": 1,
  "build": {
    "appSha": "fixture-app-sha",
    "testSha": "fixture-test-sha",
    "variant": "signed-release-candidate"
  },
  "device": {
    "platform": "android",
    "osVersion": "16",
    "apiLevel": 36,
    "physical": true,
    "model": "fixture-android-phone",
    "manufacturer": "fixture-oem"
  },
  "conditions": {
    "network": "offline-then-wifi",
    "session": "account-A-epoch7",
    "locale": "vi-VN",
    "randomSeed": 314159,
    "fixtureNamespace": "FL31-unique-01",
    "batterySaver": false
  },
  "assertion": {
    "expected": "exactly one receipt for op-73",
    "observed": "two receipts"
  },
  "outcome": "FAIL",
  "symptom": "DUPLICATE_SIDE_EFFECT",
  "rootCause": "UNKNOWN",
  "attachments": [
    "artifact://example/attempt1-redacted-log",
    "artifact://example/attempt1-redacted-server-trace"
  ]
}
~~~

**Đây là JSON fixture, không phải lần chạy có thật; mọi `artifact://` là đường dẫn giả.** Trong production, lưu thêm start/end monotonic timestamps, id của test runner, scheduler/clock control, app logs đã sanitize và CI job/shard. Không ghi access token, FCM/APNs identifier, nguyên bản ảnh chứng từ hoặc thông tin khách thật trong artifact. Với iOS nên có `xcresult`, iOS patch/Xcode build, simulator/physical; Android cần logcat/tombstone/instrumentation result, Play services state khi liên quan.

### 7.1. Một retry hợp lệ phải giữ provenance

~~~text
testId = FL-31
build = rc2
fixture = FL31-unique-01
attempt 1: FAIL at t1, server receiptCount = 2
attempt 2: PASS at t2, server receiptCount = 1
attempt 3: PASS at t3, server receiptCount = 1

Aggregate:
  firstAttemptOutcome = FAIL
  observedFlaky = true
  rootCause = UNKNOWN
  releaseDecision = NO_GO while duplicate side-effect unresolved
~~~

**Không** cập nhật trực tiếp `attempt 1` từ FAIL thành PASS khi retry thành công. Đồng thời **không** dùng chung DB rows giữa attempts khi phép thử cần độc lập: phải reset fixture có kiểm soát hoặc cấp namespace mới; nếu test đang kiểm tra khả năng retry cùng operation ID thì vẫn giữ ID nghiệp vụ có chủ đích **trong một kịch bản**, không để test khác chen vào.

## 8. Các chỉ số đo flaky: định nghĩa mẫu số trước

| Metric | Công thức | Dùng để làm gì? |
| --- | --- | --- |
| **First-attempt failure rate** | first attempts FAIL / first attempts executed có verdict PASS/FAIL | Mức độ đỏ ban đầu, không bị retry che |
| **Fail→pass conditional rate** | test runs first FAIL nhưng có retry PASS / test runs first FAIL được retry | Dấu hiệu flaky; có selection bias |
| **Per-attempt failure rate** | tổng FAIL attempts / tổng PASS+FAIL attempts | Độ biến động dưới mẫu đã lấy |
| **Infra-inconclusive rate** | INCONCLUSIVE vì lab/runner / tất cả attempt slots được lên lịch | Sức khỏe môi trường, không đánh đồng app |
| **Confirmed root cause share** | cases gắn `APP/TEST/INFRA` có evidence / tổng investigated | Chất lượng triage, không đánh giá đúng sai |
| **Quarantine debt** | số test quarantined và tuổi/priority của chúng | Nợ coverage chưa được trả |
| **Detection latency** | thời gian phát hiện → có bug owner; hoặc → fix verified | Tốc độ xử lý |
| **P0 risk coverage** | obligations P0 có evidence đáng tin / obligations P0 yêu cầu | Release safety, khác test pass rate |

### 8.1. Ví dụ tính theo 100 test runs giả định

- **100** runs, mỗi run có **attempt 1**; **12** first attempts FAIL, **88** first attempts PASS.
- Cả **12** lần FAIL được retry thêm **tối đa một lần**; **9** retry PASS, **3** retry FAIL.
- Tổng attempts có verdict: \(100+12=112\), tổng FAIL attempts: \(12+3=15\), tổng PASS attempts: \(88+9=97\).
- **First-attempt failure rate = 12/100 = 12%**.
- **Conditional fail→pass rate = 9/12 = 75%**, nhưng chỉ trong tập initially failed và có retry.
- **Per-attempt failure rate = 15/112 ≈ 13,39%**; mẫu số bao gồm retry bị chọn có điều kiện, **không** phải xác suất lỗi tự nhiên của mọi test.
- Nếu dashboard chỉ hiển thị kết quả cuối, **97 runs PASS**, **3 runs FAIL** → “97% xanh” **che 9 initially failed runs**.

Không được báo “75% trường hợp không có bug” từ fail→pass, bởi retry PASS vẫn có thể là **intermittent app defect**. Cũng không so sánh per-attempt rate giữa pipelines nếu một pipeline retry tất cả và pipeline kia chỉ retry FAIL.

### 8.2. Phân tách infra-inconclusive

Giả sử ngoài 100 runs có **5 attempt slots** không khởi động được test vì device quota/unavailable; giữ các slot đó là **INCONCLUSIVE_INFRA**. Không tính chúng vào 12/100 first-attempt verdict rate nếu không có PASS/FAIL, nhưng phải báo **5/105 slots = 4,76% infra-inconclusive** theo mẫu số đã công bố. Nếu chúng chiếm nghĩa vụ release bắt buộc, obligation vẫn **BLOCKED**, không được lấy metric first-attempt xanh để coi đã được kiểm thử.

## 9. Xác suất và “chạy 20 lần PASS” không phải bằng chứng tuyệt đối

Giả định một test có xác suất FAIL độc lập và không đổi **p=0,10** ở mỗi lần thử. Khi chạy **20 lần**, xác suất **không lần nào FAIL** theo mô hình Bernoulli là:

\[
P(0\text{ FAIL trong }20)=(1-0{,}10)^{20}=0{,}9^{20}\approx0{,}1216.
\]

Xác suất **thấy ít nhất một FAIL** là \(1-0{,}9^{20}\approx87{,}84\%\). Điều này giải thích tại sao lặp nhiều lần có thể giúp tìm lỗi hiếm. Tuy nhiên **không thể lấy công thức để “bảo đảm” test không flaky**: attempts thường có tương quan (chung device nhiệt cao, cùng backend outage, state leak theo thứ tự). Cũng không thể tính p thật từ **1/20 FAIL** với độ tin cậy cao nếu thiếu kích thước mẫu/phân tầng.

### 9.1. Khi nào repeat hữu ích?

- Thấy fail có tính thời điểm: async callback, race, delayed UI animation.
- Cần **bắt đầu từ cùng seed/build** và thay run order/shard để phân biệt state leak.
- Test bị nghi thời gian, muốn chạy nhiều lần dưới fake/real clock có kiểm soát.
- Có device/OS-specific fail: lặp trên thiết bị đó, so một thiết bị đối chứng.
- Sau fix, kiểm tra regression mới không còn dưới stress đã tái hiện trước đó.

**Không nên** dùng repeat để thay invariant test: nếu server cần idempotency, hãy có một test chủ động gửi đồng thời nhiều request cùng operationId và assert receiptCount=1, thay vì mong UI test ngẫu nhiên kích hoạt race.

## 10. Chạy lại có chủ đích khác “retry until green”

| Cách làm | Có ích | Rủi ro |
| --- | --- | --- |
| **Rerun nguyên cấu hình** (same build, model, seed/fixture) | Kiểm tra reproducibility/variance | Có thể che test data leak nếu reset sai |
| **Change one dimension** (only device/locale/network) | Cô lập root cause | Không còn cùng điều kiện để đo flaky rate |
| **Run until first failure** | Phát hiện race hiếm có xác suất | Dễ tốn thời gian/quota, không chứng minh khi chưa fail |
| **Run until first success** | Tìm điều kiện để pass | Dễ khiến “đỏ rồi xanh” bị xem là ổn |
| **Fixed repetitions N** | Đo số FAIL/PASS trên một cấu hình rõ | Test có thể correlation; N không chứng minh tuyệt đối |
| **Auto retry failed suite** | Giảm hỏng CI vì infra tạm thời | Tốn quota và che product defect nếu chỉ báo last verdict |
| **Quarantine** | Giữ CI tốc độ khi đã triage và có coverage thay thế | Nợ kiểm thử kéo dài, có nguy cơ chôn P0 |
| **Delete test** | Có thể hợp lý nếu requirement đã bỏ và coverage được tái cấu trúc | Xóa bằng chứng rủi ro chỉ để CI xanh |

Với **Google Firebase Test Lab**, cờ `--num-flaky-test-attempts` có thể dùng để phát hiện flaky; tài liệu nêu **cả test execution được chạy lại**, không chỉ mỗi test method bị lỗi, và deflake reruns vẫn tính quota/chi phí. Lỗi infrastructure là **cơ chế riêng** với deflake rerun. Với **Xcode**, chức năng **Run Repeatedly** hỗ trợ dừng khi fail, dừng khi pass hoặc chạy tới số lượt tối đa; CLI có `-test-iterations`/`-run-tests-until-failure` và tùy chọn runner restart. **Trong cả hai trường hợp, giữ toàn bộ lịch sử attempts.**

### 10.1. Một lần PASS sau retry là thông tin, không phải verdict release

Nếu test P0 `FL-31` phát hiện duplicate `BB-73` ở attempt 1, rồi PASS ở attempts 2–5, **quyết định release không được tự chuyển GO**. Cần xác minh root cause, sửa backend/client idempotency và có regression test đáng tin. Một infra startup failure trước khi app chạy là trường hợp khác: có thể rerun sau khi lab khỏe, nhưng phải giữ **INCONCLUSIVE** ban đầu và xác nhận gate có **PASS** trên cấu hình thực sự cần.

## 11. Android: đồng bộ với UI đúng cách thay vì ngủ một khoảng cố định

Một nguồn flaky phổ biến là UI test **assert trước khi màn hình hoặc repository cập nhật**, nhất là Android Activity lifecycle, Compose recomposition, Room Flow, network call hoặc WorkManager. Chỉ thay `Thread.sleep(1000)` bằng `Thread.sleep(5000)` không sửa nguyên nhân: máy nhanh bị chậm không cần thiết, máy chậm vẫn có thể fail.

### 11.1. Mỗi cơ chế cần một signal phù hợp

| Mô hình Android | Cơ chế nên dùng | Điểm cần lưu ý |
| --- | --- | --- |
| **Jetpack Compose UI** | Compose test rule `waitForIdle()`, semantics assertions, `waitUntil` theo state | Compose main clock không tự đồng bộ mọi background job |
| **Views/Espresso** | Espresso `IdlingResource` cho tác vụ app quản lý | Không gắn idling vào một job background vô hạn |
| **Kotlin Coroutines unit** | `kotlinx-coroutines-test` `runTest` và `TestDispatcher`/virtual time | Cùng scheduler/test scope mới kiểm soát hết coroutine cần test |
| **Room/repository** | In-memory/ephemeral database, controlled transaction/Flow observation | Không dùng dữ liệu account từ lần test trước |
| **WorkManager unit/integration** | WorkManager testing utilities (TestDriver/TestWorkerBuilder khi phù hợp version) | OS dispatch/Doze/quota thật phải test trên thiết bị |
| **System UI permission** | Instrumentation/UI Automator với OS version + prompt state rõ | Không giả Compose idling điều khiển OS permission dialog |
| **Animations** | Compose main test clock, accessibility settings | Không dùng pixel screenshot ngay giữa animation |
| **Background/upload** | Backend receipt/file checksum/state transitions | Đừng assert “dispatch đúng sau N giây” khi OS không hứa |

Nguồn Android chính thức khuyến nghị **tránh chờ tùy ý bằng sleep**, đồng bộ bằng **idling resources hoặc điều kiện quan sát**; Compose có khả năng tự đồng bộ UI nhưng **không tự biết mọi coroutine/HTTP background**. Vì vậy test nên có **app-side state observable** hoặc idling bridge ở đúng boundary. Nếu app còn một mạng thật phụ thuộc chưa được mock, test vẫn có thể dao động, dù Compose ở trạng thái “idle”.

### 11.2. Ví dụ trước/sau: nút “Công việc của tôi”

~~~kotlin
// BAD: thời gian máy/DB/network khác nhau.
composeTestRule.onNodeWithTag("open_tasks").performClick()
Thread.sleep(1000)
composeTestRule.onNodeWithTag("tasks_loaded").assertExists()
~~~

~~~kotlin
// BETTER: dựa vào state/semantics của UI.
// Giả định app đặt testTag khi UI đã đạt invariant.
composeTestRule.onNodeWithTag("open_tasks").performClick()

composeTestRule.waitUntil(timeoutMillis = 5_000) {
    composeTestRule
        .onAllNodesWithTag("tasks_loaded")
        .fetchSemanticsNodes()
        .isNotEmpty()
}
composeTestRule.onNodeWithTag("tasks_loaded").assertExists()
~~~

**Đây là đoạn minh họa**; cần dependency Compose UI test, rule, `testTag` và fixture có thể quan sát. 5 giây là **giới hạn của test** chứ không phải đặc tả SLA sản phẩm; nếu có SLA “≤2 giây” phải có performance assertion riêng. Khi test dùng server thật, “loaded” cần phản ánh dữ liệu **đúng account** và được xác minh, không chỉ hiển thị skeleton đã biến mất. Test tags không được trở thành backdoor để bỏ authorization.

### 11.3. Tránh các “fix flaky” gây lỗi mới

- Không đặt `mainClock.autoAdvance=false` rồi quên advance frames: làm animation/state kẹt do test.
- Không đăng ký một `IdlingResource` chờ WorkManager retry vô hạn; test sẽ timeout mãi dù app hợp lệ.
- Không dùng `waitUntil { true }` cho có đồng bộ: điều kiện phải gắn vào **observable behavior**.
- Không dùng `assertExists()` như bằng chứng backend có một `BB-73`; cần server-state assertion.
- Không tắt animations hoặc permission prompts trong suite P0 nếu chúng là chính đối tượng kiểm thử.
- Không dựa vào một `Intent` từ cold start và cho rằng `onNewIntent` luôn được gọi trong mọi launch mode.
- Không chặn production UI code chỉ để test passed nếu behavior đó vi phạm user story.

## 12. Kotlin Coroutines: kiểm soát clock/scheduler và retry có cùng operation ID

Điểm khó của test bất đồng bộ là **thời gian trôi** và **thứ tự resume coroutine**. Trong unit test, dùng scheduler ảo để kiểm tra backoff ở chính ranh giới, không ngủ một giây thật. Ví dụ dưới đây mô phỏng **thử lại upload sau lỗi transport tạm thời**. Nó **chỉ test client retry policy**, không thay backend idempotency.

### 12.1. Mã logic có dependency giả lập được

~~~kotlin
interface ReceiptGateway {
    suspend fun submit(operationId: String): String
}

class TemporaryNetworkError : RuntimeException()

suspend fun submitWithOneRetry(
    gateway: ReceiptGateway,
    operationId: String,
    waitMillis: suspend (Long) -> Unit
): String {
    require(operationId.isNotBlank())

    return try {
        gateway.submit(operationId)
    } catch (error: TemporaryNetworkError) {
        // Cùng operationId; retry không phải nghiệp vụ mới.
        waitMillis(1_000L)
        gateway.submit(operationId)
    }
}
~~~

**Không retry mọi exception**: 401/403, invalid payload và user cancellation phải xử lý theo contract, không vào vòng thử lại. Retry trên backend phải có idempotency key/unique constraint vì client có thể crash **sau khi server commit nhưng trước khi nhận ACK**.

### 12.2. JUnit và virtual time với kotlinx-coroutines-test

~~~kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.delay
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(kotlinx.coroutines.ExperimentalCoroutinesApi::class)
class RetryPolicyTest {

    @Test
    fun retryIsDeterministicAndReusesOperationId() = runTest {
        val calls = mutableListOf<String>()
        var attempt = 0

        val gateway = object : ReceiptGateway {
            override suspend fun submit(operationId: String): String {
                calls += operationId
                attempt += 1
                if (attempt == 1) throw TemporaryNetworkError()
                return "BB-73"
            }
        }

        val deferred = async {
            submitWithOneRetry(
                gateway = gateway,
                operationId = "op-73",
                waitMillis = { ms -> delay(ms) }
            )
        }

        runCurrent()
        assertEquals(listOf("op-73"), calls)

        advanceTimeBy(999L)
        runCurrent()
        assertEquals(1, calls.size)

        advanceTimeBy(1L)
        runCurrent()
        assertEquals(listOf("op-73", "op-73"), calls)
        assertEquals("BB-73", deferred.await())
    }
}
~~~

Test đạt nếu delay 999 ms ảo **chưa retry**, thêm 1 ms ảo mới retry; **không phụ thuộc CPU/CI ảo thời gian thực**. Cần phiên bản `kotlinx-coroutines-test` tương thích với coroutines/project và đảm bảo mọi coroutine do code tạo ra dùng dispatcher/scheduler có thể kiểm soát. Code trên không tạo worker/background OS thật. Nó cũng **không chứng minh backend chỉ có một receipt**: phải có test server riêng với cùng operationId.

### 12.3. Khi nào test này vẫn flaky?

- Adapter `ReceiptGateway` thực tế bắn coroutine vào `Dispatchers.IO` riêng không được inject, trong khi test tưởng mọi việc do `runTest` kiểm soát.
- Production logic đọc `System.currentTimeMillis()` ngoài fake clock, khiến expiration/retry branch khác ở các lần chạy.
- Test dùng chung singleton repository/DataStore state với test khác.
- Mã dưới test nuốt `CancellationException` rồi tiếp tục retry sau logout.
- Mock network trả callback ở một native background thread mà test chưa có synchronization.
- Test dùng hệ thống HTTP thật thay fake trong unit test nhưng lại giả response đến ngay.

**Cách sửa** là thiết kế injection đúng *boundary* (dispatcher/clock/network), tách integration tests có HTTP/OS thật và giữ test chạy theo logic sản phẩm. Không nên thêm một `delay(3000)` vào production chỉ để test ổn định.

## 13. Android WorkManager, process death và các “timeout” không phải bug

Một WorkManager request có thể bị hoãn vì network constraint, pin, device idle, quota, OEM hoặc background restrictions. Test `assert work RUNNING within 5s` trên máy thật **không phải oracle hợp lệ** nếu app/business không cam kết thời điểm đó. Đối với Delivery:

| Observation | Điều cần phân biệt | Invariant phải giữ |
| --- | --- | --- |
| Worker chưa chạy khi offline | `NetworkType.CONNECTED/UNMETERED` chưa đạt | Outbox `op-73` còn bền |
| Worker dừng giữa upload | OS stop, retry/backoff, app crash | Không mất staged file |
| Callback muộn sau logout A→B | Background result stale | B không thấy dữ liệu A |
| Server đã commit nhưng ACK mất | Network timeout thật | Backend một `BB-73` |
| Worker tạo hai upload jobs cùng op | App scheduling bug hay test gửi hai action? | Server idempotent, client không double-submit |
| WorkManager test helper report SUCCESS | Worker logic dưới fake constraints đạt | Chưa chứng minh OS dispatch trên OEM |
| Process death test bằng Activity recreation | Chưa thực sự kill process | Phải chạy lifecycle test phù hợp |
| Force-stop/force-quit | OS behavior hạn chế background | Không hứa tự resume ngay |

### 13.1. Tách bốn tầng test WorkManager

1. **Pure policy:** cần mạng, backoff, account epoch, operationId, fake clock.
2. **Worker implementation:** TestWorkerBuilder và fake dependencies/DB; kiểm tra `Result.retry/failure/success`.
3. **WorkManager integration:** dùng WorkManager testing lib/TestDriver theo version, control constraints; xác minh enqueuing/unique work.
4. **Real OS/device:** staging/physical, process death/background/Doze/network transitions, kiểm tra eventual server receipt và privacy.

**Tránh hợp nhất** bốn tầng vào một test dài ngủ 30 giây. Tầng 4 khó deterministic theo thời gian dispatch, nên dựa vào event logs/correlation và **upper-bound test window có điều kiện**, không biến OS quota thành product failure khi OS không hứa gì.

## 14. iOS: XCTest/XCUITest nên đợi điều kiện, không dùng Thread.sleep

Với UIKit/SwiftUI, UI test dùng `XCUIElement.waitForExistence(timeout:)`, XCTest expectations/fulfillment hoặc query state để tránh race từ animation, network và scene initialization. Tuy nhiên **predicate “exists” phải thực sự biểu thị màn đã sẵn**, không chỉ màn splash tồn tại.

### 14.1. XCUITest chờ màn hiện đúng tài khoản

~~~swift
import XCTest

final class DeliveryNavigationUITests: XCTestCase {
    func testTasksScreenAppearsAfterLogin() {
        let app = XCUIApplication()
        app.launchArguments += [
            "-uiTesting",
            "-mockAccount", "A"
        ]
        app.launch()

        let button = app.buttons["open_tasks"]
        XCTAssertTrue(button.waitForExistence(timeout: 5))
        button.tap()

        let screen = app.otherElements["tasks_screen"]
        XCTAssertTrue(screen.waitForExistence(timeout: 5))

        // Một test khác phải assert account-scoped
        // order IDs/backend auth, không chỉ screen exists.
    }
}
~~~

**Đây là template**, chỉ chạy khi dự án cung cấp `accessibilityIdentifier` đúng, test-only DI/mock fixture phù hợp và launch arguments được xử lý an toàn. Không đưa credential thật vào `-mockAccount`. Test UI không được bỏ auth cho release build, và không thể dùng “screen exists” để xác nhận order 73 chỉ thuộc A.

### 14.2. XCTest expectation cho callback bất đồng bộ

Với delegate/closure callback, tạo `XCTestExpectation`, **kích hoạt chính callback cần thử**, rồi `await fulfillment(of:timeout:)` để chờ có giới hạn. Nếu mã sản xuất có API `async`, ưu tiên `await` trực tiếp và assert kết quả; không cần tạo expectation thừa. Đoạn hoàn chỉnh ở mục 14.3 dùng fake callback và không chờ thời gian tùy ý. Trường hợp cần **đúng một lần callback**, kiểm tra thêm số lần gọi/over-fulfill, không chỉ sự kiện đầu tiên.

### 14.3. Cách viết một XCTest async hoàn chỉnh với callback fake

~~~swift
import XCTest
import Foundation

final class CallbackSignaler {
    var completion: (() -> Void)?

    func finish() {
        completion?()
    }
}

final class CallbackExpectationTests: XCTestCase {
    func testCallbackIsObservedWithoutSleep() async {
        let signal = CallbackSignaler()
        let received = expectation(
            description: "callback fired"
        )

        signal.completion = {
            received.fulfill()
        }

        signal.finish() // fake completes synchronously
        await fulfillment(of: [received], timeout: 2)
    }
}
~~~

Đây là một ví dụ **tối giản minh họa API expectation**, không tạo race thực. Trong code production, `signal.finish()` có thể đến từ adapter/network/actor; test cần chuyển dữ liệu/chuyển actor đúng Swift concurrency và chỉ assert sau khi expectation đáp ứng. Nếu callback có thể fire nhiều lần, đặt `assertForOverFulfill=true` nếu thích hợp và kiểm tra **exactly-once** ở domain/backend, không chỉ `fulfill` đầu tiên.

## 15. Swift Concurrency: tách thời gian và scheduling khỏi quyết định nghiệp vụ

Swift `Task.sleep` trong unit tests thường bị lạm dụng để “đợi async xong”. Khi cần kiểm tra logic hết hạn hoặc retry, chuyển quyết định về hàm thuần với **clock truyền vào**; với actor và async stream cần fake adapter hoặc một test clock đã chọn theo SDK/project. `ContinuousClock`/`SuspendingClock` là abstractions thời gian thật; không được mặc định chúng là fake clocks có thể advance bằng tay.

### 15.1. Swift policy thuần kiểm tra kết quả callback cũ

~~~swift
import Foundation

struct CallbackEnvelope {
    let ownerAccount: String
    let sessionEpoch: Int
    let eventId: String
    let expiresAt: Date
}

enum CallbackVerdict: Equatable {
    case accept
    case expired
    case wrongAccount
    case staleSession
    case duplicate
}

func evaluateCallback(
    _ callback: CallbackEnvelope,
    currentAccount: String,
    currentEpoch: Int,
    alreadyHandled: Set<String>,
    now: Date
) -> CallbackVerdict {
    if now >= callback.expiresAt { return .expired }
    if callback.ownerAccount != currentAccount {
        return .wrongAccount
    }
    if callback.sessionEpoch != currentEpoch {
        return .staleSession
    }
    if callback.eventId.isEmpty ||
        alreadyHandled.contains(callback.eventId) {
        return .duplicate
    }
    return .accept
}
~~~

~~~swift
import XCTest

final class CallbackVerdictTests: XCTestCase {
    private let t0 = Date(timeIntervalSince1970: 1_000)

    func testOldAResultCannotUpdateB() {
        let envelope = CallbackEnvelope(
            ownerAccount: "A",
            sessionEpoch: 7,
            eventId: "evt-73",
            expiresAt: t0.addingTimeInterval(60)
        )

        XCTAssertEqual(
            evaluateCallback(
                envelope, currentAccount: "B",
                currentEpoch: 8,
                alreadyHandled: [],
                now: t0
            ),
            .wrongAccount
        )
    }

    func testDeadlineAtExactBoundary() {
        let envelope = CallbackEnvelope(
            ownerAccount: "A",
            sessionEpoch: 7,
            eventId: "evt-73",
            expiresAt: t0.addingTimeInterval(60)
        )

        XCTAssertEqual(
            evaluateCallback(
                envelope, currentAccount: "A",
                currentEpoch: 7,
                alreadyHandled: [],
                now: t0.addingTimeInterval(60)
            ),
            .expired
        )
    }

    func testSameEventIsNotHandledTwice() {
        let envelope = CallbackEnvelope(
            ownerAccount: "A",
            sessionEpoch: 7,
            eventId: "evt-73",
            expiresAt: t0.addingTimeInterval(60)
        )
        XCTAssertEqual(
            evaluateCallback(
                envelope, currentAccount: "A",
                currentEpoch: 7,
                alreadyHandled: ["evt-73"],
                now: t0
            ),
            .duplicate
        )
    }
}
~~~

**Đây là domain policy test, không tự chứng minh app iOS scene/URLSession/camera callback thật có cùng đường xử lý.** Với `@MainActor` UI state, cần thực thi mutation trên đúng actor và dùng immutable `sessionEpoch` trong request; không lấy global `currentUser` vào callback cũ rồi cấp nhầm quyền cho B.

## 16. iOS Test Plans, repeated testing và thiết bị thật

Apple Xcode hỗ trợ **Test Plans** và repeated testing để phân tích độ tin cậy:

- **Run Repeatedly** với lựa chọn dừng khi **FAIL đầu tiên**, dừng khi **PASS đầu tiên** hoặc hết lượt.
- `xcodebuild test` có các tùy chọn như `-test-iterations N`, `-run-tests-until-failure` hoặc các lựa chọn retry theo Xcode version; kiểm tra `xcodebuild -help` cho toolchain cụ thể.
- Có thể chọn **restart test runner** giữa repetitions để giảm state contamination, nhưng đôi khi cần **chủ động không restart** để tái hiện cross-test data leak; ghi điều kiện này.
- `.xctestplan` cấu hình language/region, test timeouts và repetition modes; một vài tùy chọn phụ thuộc phiên bản Xcode.
- Lưu `.xcresult` và screenshots/logs từng attempt, OS iOS/iPadOS patch, Simulator runtime/physical device, signing entitlements và test plan configuration.

**Không dùng Simulator PASS để phủ lên lỗi camera autofocus, thermal, APNs delivery hoặc background URLSession trên thiết bị thật.** Ngược lại, physical iPhone chậm hơn Simulator **không tự là bug app**: cần so expected behavior/performance SLA và log. iOS có device availability theo model/OS, không thể cài bất kỳ iOS nào lên mọi iPhone.

### 16.1. Điều kiện launcher/runner có thể làm test dao động

- Multi-scene iPadOS: test điều hướng nhầm window hoặc app root chưa ready.
- OS permission dialog đã cấp từ test trước, test sau giả đang Never Asked.
- Keychain item/app group data sống sót sau reinstall/test reset khác với sandbox DB.
- Xcode runner hoặc simulator process crash trước test method.
- Camera/background URLSession thực có network/radio/power policy riêng.
- UI accessibility identifiers thay sau localization/restructuring.
- Dynamic Type/Reduce Motion hoặc keyboard animation thay đổi timing snapshot.
- Sandbox StoreKit / APNs account/provider có trạng thái ngoài test isolation.
- Signing/provisioning lỗi ở RC nhưng debug chạy: có thể là **release engineering defect**, không hạ thành “CI environment” nếu bản phát hành cũng sẽ không cài/chạy được.

## 17. Network/backend: lỗi môi trường không miễn trách nhiệm xử lý lỗi của app

Các ca networking thường phát sinh intermittent failures. Cần phân biệt hai câu hỏi:

1. **Nguyên nhân request hỏng từ đâu?** DNS, proxy CI, staging 503, TLS certificate, auth token, API bug, provider quota, packet loss.
2. **Ứng dụng có phản ứng đúng contract không?** Offline UI, retry/backoff theo lỗi, không lộ dữ liệu, không double commit, giữ file và quyền sở hữu.

| Kịch bản | Root cause ban đầu có thể | Oracle nghiệp vụ |
| --- | --- | --- |
| Staging trả 503 | Dependency overload | App giữ outbox, backoff có giới hạn, không báo “Đã gửi” |
| Request timeout sau server commit | Network | Retry cùng `op-73`, chỉ một receipt |
| Backend trả 401 sau logout | Session transition | Không reuse access token A cho B |
| Backend trả 403 với đơn 73 của B | Server authorization đúng | UI B không preview/order A |
| Rate-limit 429 | Provider/test traffic hoặc app spam | Respect retry policy; không tight loop |
| DNS fail trong CI | Lab network | Test external integration inconclusive; app offline contract test riêng |
| HTTP mock trả thứ tự khác | Test scripted race | UI và repository dùng revision/epoch guard |
| TLS pin/cert fail trên release | Config/certificate | Có thể **app/release defect** cần sửa ngay |
| App gửi hai requests song song với cùng ID | Client concurrency | Server idempotent và không nhân side effects |
| Backend receipt xuất hiện trễ | Eventual consistency contract | Wait/reconcile state, không sleep tùy ý |

### 17.1. Tách unit fake và integration staging

- **Unit:** fake HTTP trả 200/401/429/503, có clock/scheduler và replay deterministic.
- **Repository integration:** DB/file transaction + fake HTTP local, test migration/outbox/account.
- **Backend contract:** staging với dữ liệu giả, authorization, receipt uniqueness, retry semantics.
- **End-to-end:** physical Android/iOS, OS lifecycle, network shaping, các service thật theo policy.
- **Production monitoring:** sau phát hành, quan sát lỗi trên máy thật/OS mà lab không tái hiện được.

Một test phụ thuộc **payment sandbox/FCM/APNs** không nên là blocker cho mọi PR khi provider có thể outage, nhưng phải có **separate integration gate** có lịch và tiêu chí rõ; đồng thời không cho phép test P0 về thanh toán/quyền riêng tư biến mất khỏi pre-release.

## 18. State contamination: lỗi do test chạy theo thứ tự khác nhau

Một bộ test có thể PASS khi chạy riêng nhưng FAIL khi chạy sau `LoginAsA` hoặc song song với suite khác. Nguyên nhân gồm:
- Dùng chung mutable singleton `SessionStore.currentAccount` giữa tests.
- Shared Room/SQLite DB hoặc UserDefaults/Keychain chưa reset.
- Shared backend fixtures/order IDs làm test A xóa record của test B.
- Mock HTTP server handler còn requests/clock từ test trước.
- Android permission đã cấp và không quay về “never asked”.
- iOS test app giữ Keychain/App Group data dù app container đã được xóa theo một số flow.
- WorkManager jobs/URLSession transfers từ test trước vẫn đang chạy.
- Tên file `proof.jpg` cố định bị hai test cùng ghi.
- Timezone/locale/animation settings được thay và chưa restore.
- Emulators trong CI không ở trạng thái “fresh image” như team giả định.

### 18.1. Thí nghiệm phân biệt lỗi state leak với race app

~~~text
Test X = LoginAsAAndStageProof
Test Y = LoginAsBAndAssertNoAData

Experiment E1:
  isolated Y on clean fixture × 20
  expected all PASS

Experiment E2:
  run X then Y on same test process × 20
  if Y FAIL only after X:
    investigate shared state / teardown / actual logout bug

Experiment E3:
  run X and Y on separate accounts/DB namespaces concurrently × 20
  if failures disappear:
    shared fixture interference suspected

Experiment E4:
  run real app A->logout->B in one deliberate user-flow test
  if B sees A:
    APP PRIVACY BUG, even if E3 is clean
~~~

Tất cả con số **20 lần** là số chọn để luyện thiết kế, không tiêu chuẩn thống kê bắt buộc. **Đừng “sửa” app privacy test bằng cách dọn cache trong test setup giữa logout và B login** nếu user thực tế không có bước reset đó: điều này có thể che bug sản phẩm. Ngược lại, giữa **hai test cases độc lập**, cleanup fixture là yêu cầu để có verdict đáng tin.

## 19. Thiết bị, OEM, OS và cloud lab: chứng cứ lỗi môi trường

Lỗi chỉ xảy ra trên **một thiết bị thật** có thể là firmware/OEM/performance khiến bug app lộ ra, hoặc là hỏng hóc riêng của lab. Cần dữ liệu thay vì suy đoán.

### 19.1. Bảng chẩn đoán

| Hiện tượng | Evidence nghiêng về môi trường | Evidence nghiêng về app |
| --- | --- | --- |
| Firebase Lab device unavailable/quota | Runner/Cloud API không bắt đầu test, provider báo infra | App không được đánh giá, chưa có |
| ADB install thất bại | USB disconnect/device storage, test runner chết trước launch | APK release corrupt/ABI/cert sai trên mọi thiết bị |
| iOS Simulator boot fail | Simulator runtime service logs, no app process | Không kết luận app crash |
| App crash trên một OEM/API | Nếu chỉ lab OS image hỏng, sạch image khác PASS | Stack trace app/null access, repro physical cùng OEM |
| Test flaky khi CPU load cao | Runner overload và test timeout trước state | App vi phạm SLA hoặc race/ANR do load hợp lệ |
| Test UI được chạy sai locale | Runner config mismatch | UI thật cũng cắt chữ locale đó nếu yêu cầu hỗ trợ |
| Push không nhận ở test account | Entitlement/sandbox/provider misconfigured | App không xử lý permission/token update đúng |
| WorkManager chưa chạy khi power saver | OS scheduling hợp lệ | App mất outbox hoặc không có fallback khi hồi mạng |
| Test suite hết 10 phút | CI/job timeout quá thấp | App deadlock hoặc operation vượt SLA |
| Android hardware camera thiếu | AVD camera fake không đủ capability | Code path fallback crash khi device thật không có sensor |

### 19.2. Firebase Test Lab: ba lưu ý được ghi trong tài liệu chính thức

- Kết quả **inconclusive** có thể phát sinh do **run bị hủy** hoặc **hạ tầng**; cần kiểm tra thông báo trạng thái, thử chạy lại và so thiết bị khác, nhưng không tự tính là PASS.
- `--num-flaky-test-attempts` **chạy lại cả execution khi có failure**, không chỉ test method đỏ; retries được tính chi phí/quota, không bảo đảm song song.
- Các lần **infrastructure retry** là cơ chế khác với deflake attempts; việc một job đã bị hệ thống retry nội bộ **không có nghĩa** app chạy nhiều attempts tương đương.

Ngoài ra, Firebase Test Lab phân biệt outcomes của **test matrix**, **test execution** và **test case**; một matrix có thể inconclusive/fail dù một case trong đó PASS. Trước khi tính flake rate, phải chọn **đúng đơn vị đo**, tránh cộng cả matrix retries vào denominator của một test method.

### 19.3. Physical device trục độc lập của bài test

Android API 36 trên Pixel-like AVD khác Android API 36 trên Samsung/OEM phone về camera/power management. iOS 26 Simulator khác iPhone thực về APNs, camera, nhiệt, network. Nếu requirement `P0 offline upload owner isolation` yêu cầu physical A-36P và I-26, hai simulator PASS **không thay** nghĩa vụ. Hạ tầng cloud không có máy cũng không chứng minh ứng dụng fail; đó là **BLOCKED_INFRA** và cần fallback/waiver theo criticality.

## 20. Health check của môi trường: có đủ điều kiện để test tạo verdict không?

Trước khi chạy các test nghiệp vụ, nên có **preflight của runner và môi trường**, nhưng preflight thành công **không chứng minh app đúng**. Mục tiêu chỉ là loại những lỗi khiến kết quả không thể diễn giải.

### 20.1. Checklist kiểm soát lab/runner

| Thành phần | Preflight evidence | Khi lỗi phải làm gì? |
| --- | --- | --- |
| Device inventory | OS/API/patch, model, serial opaque, physical/virtual khớp profile | `BLOCKED_INFRA` nếu sai profile |
| Emulator/Simulator boot | System boot complete, runner healthy, app installable | Rebuild image/reset runner có ghi log |
| Test APK/bundle | SHA/version/signing phù hợp test code | Fail release engineering nếu package hỏng thật |
| Storage/RAM | Có dung lượng hợp lý, không có system popup/update | Chữa lab; giữ evidence |
| Clock/timezone | NTP/time fixture, timezone được khai báo | Reset đúng setup, test time handling riêng |
| Runtime permission | Trạng thái Never Asked/Denied/Granted giống fixture | Setup lại hoặc phân loại TEST_DATA |
| Account/session | A/B fixtures thuộc tenant riêng, token staging đúng hạn | Không dùng production credentials |
| Backend sandbox | Health endpoint và auth API expected, fixture data seeded | Mark dependency incident nếu backend không sẵn |
| Device network | DNS/TLS, proxy, captive/shape đúng test | Phân biệt lab route với app network handling |
| CI/sharding | Không có hai test cùng ghi một fixture ID | Cấp namespace riêng/serial jobs |
| Browser/provider/external SDK | Sandbox service reachable, quota/certificate valid | Dependency triage, không auto PASS |
| Log/artifact collection | Output directory có quyền, redaction chạy | Không kết luận thiếu log = app PASS |

**Preflight fail** khiến một số ca là `INCONCLUSIVE`/**BLOCKED**, nhưng không được dùng preflight để tự động **skip toàn bộ suite khi app gặp bug**. Ví dụ một release build không cài được vì `minSdk`/ABI/signing thực sự không đáp ứng thiết bị được cam kết, đó là **release defect**, không chỉ môi trường.

### 20.2. Một health check có thể trở thành nguồn flaky

Nếu preflight hỏi backend health mỗi 100 ms và coi một 503 ngắn là “toàn hệ thống chết”, cả pipeline sẽ dao động. Dùng timeout/threshold dựa trên contract và phân biệt **dependency degraded** với **unavailable**. Không vô hiệu hóa hạ tầng monitoring chỉ vì làm test suite đỏ; nó giúp quyết định có nên tin vào test verdict.

## 21. Thí nghiệm tái hiện: chỉ đổi một yếu tố có ý nghĩa

Một báo cáo “test đỏ ngẫu nhiên” là điểm bắt đầu. Để biến thành giả thuyết có thể bác bỏ, tạo bảng thí nghiệm **cố định build/test code** và thay một chiều. Đừng thay luôn code, máy, backend, seed, dữ liệu và timeout trong một lần rồi tuyên bố đã tìm nguyên nhân.

### 21.1. Lộ trình phân biệt APP với TEST trên Delivery

| Thí nghiệm | Giữ nguyên | Thay đổi có chủ đích | Nếu FAIL tập trung ở đâu? |
| --- | --- | --- | --- |
| E1 — Clean repetition | `rc2`, A-36P, owner A, network fake, seed314159 | Chạy 20 attempts clean process | Có nondeterminism trong test/app ở môi trường cố định |
| E2 — Test order | `rc2`, same device, same business invariant | Chạy X→Y và Y riêng | `X→Y` fail gợi ý state leak/test order |
| E3 — Scheduler | `rc2`, fake backend, same A/B | Thay scheduling order/virtual clock | Tái hiện callback race |
| E4 — Network | `rc2`, same device/data | ACK lost vs normal reply | Duplicate receipt = idempotency defect |
| E5 — Account | `rc2`, app/profile, same proof | A-only vs A→logout→B | Rò A ở B = product privacy defect |
| E6 — Physical/virtual | `rc2`, same test script/contract | AVD API36 ↔ physical API36 | Firmware/sensor/OEM hoặc timing-sensitive app |
| E7 — Provider | `rc2`, same logical request | Fake FCM/APNs vs staging provider | Lỗi integration/provider/permission |
| E8 — Test design | `rc2`, same setup | Sleep fixed → event-based synchronization | Hết flake gợi ý test wait defect, vẫn kiểm invariant |
| E9 — Backend | `rc2`, same client request | Fake API vs live staging | Phân biệt server state/fixtures |
| E10 — OS lifecycle | `rc2`, same device/test data | Activity recreate vs actual process death | Lỗi restore/outbox/OS handling |

### 21.2. Cần ghi giả thuyết và tiêu chí kết luận trước khi chạy

Ví dụ: “Test Y fail vì test X để lại `currentAccount=A` trong singleton.”

- **Dự đoán:** Y chạy đơn lẻ PASS; X→Y FAIL; X→reset session→Y PASS.
- **Bằng chứng phụ:** trước Y có `sessionEpoch=7`, UI Y yêu cầu B epoch8; network outgoing request vẫn mang token A.
- **Kết luận:** nếu user flow A→B thật cũng sai, đó là **APP_DEFECT**, dù thêm teardown giúp test độc lập. Nếu chỉ shared test mock có bug nhưng production isolation đúng, **TEST_DEFECT**.
- **Fix:** xác định rõ lifetime của SessionStore; test teardown chỉ sửa isolation; app phải có logout cleanup và epoch guard.
- **Regression:** một test unit deterministic cho reducer và một physical integration test A→B.

**Không coi “20 attempts PASS sau một thay đổi” là bằng chứng duy nhất**. Phải có test bắt đúng invariant, xác nhận nguyên nhân và chạy trên môi trường có rủi ro tương đương với nơi đã FAIL.

## 22. Nhóm và ưu tiên sự cố flaky để không tạo 100 tickets trùng

Một release suite có thể sinh hàng chục failures do **một nguyên nhân chung**: Xcode runner không boot, Android permission dialog cũ, backend DB bị reset giữa tests, hoặc bug app concurrency. Nếu tạo 100 bug tickets không có liên hệ, triage mất tập trung; nếu gộp mọi FAIL dưới một label “flaky”, lại mất bằng chứng độc lập.

### 22.1. Fingerprint chứa những gì?

- **Test identity**: suite, test name, parameterized case, profile/app/test SHA.
- **Symptom category**: assertion, timeout, crash/ANR, runner setup, network, provider.
- **Failure signature**: exception type, stack top frames đã loại timestamp, screenshot diff region, HTTP status, backend correlation key.
- **Scope**: OS API/patch/OEM, physical vs virtual, locale, network shape, permission, auth state.
- **First-fail point**: trước app launch, sau navigation, sau server commit, trong cleanup.
- **Potential root cause**: APP/TEST/DATA/INFRA/DEPENDENCY/SPEC/UNKNOWN + confidence.
- **Severity** và **invariants**: privacy/account isolation, data loss, duplicate side effect, UI regression.
- **History**: attempts, hit rate, first seen/last seen, related build commits.

Fingerprint có thể dùng **hash của stack đã sanitize** để grouping; tránh hash raw account ID/token vì vẫn có thể làm dữ liệu có thể liên kết. Hai failures giống stack chưa chắc cùng nguyên nhân; một app bug có thể gây nhiều stack. Triage owner phải kiểm tra liên hệ trước khi merge.

### 22.2. Ưu tiên theo rủi ro, không theo số lần đỏ

| Nhóm | Tần suất giả định | Hậu quả | Ưu tiên |
| --- | --- | --- | --- |
| UI screenshot lệch 2 px, chỉ một Simulator | 12/100 | Cosmetic | P2, cập nhật golden nếu thiết kế được duyệt |
| B xem chứng từ A sau callback cũ | 1/100 | Privacy leak | **P0** dù tần suất thấp |
| Backend commit trùng `BB-73` | 2/100 | Dữ liệu nghiệp vụ sai | **P0** |
| Firebase Lab queue unavailable | 30/100 | Không chạy test | P1 infra availability và BLOCKED gate |
| Camera permission denied gây app crash | 3/100 | Chức năng trọng yếu hỏng | P1 hoặc P0 theo tác động |
| XCUITest sleep thiếu, app state sau 1s đúng | 25/100 | Test oracle yếu | P1 test debt vì CI nhiễu |
| User mất draft offline khi OS terminate | 1/200 | Mất dữ liệu | **P0** |

**Nhãn P0/P1/P2 là chính sách giả định của Delivery**. Không dùng tỷ lệ thấp để tự cho phép rò rỉ/mất dữ liệu. Cũng không dùng từ “hạ tầng” để miễn xử lý quota khiến mọi test OS mới bị BLOCKED trước release.

## 23. Quarantine: tạm cô lập test, không xóa yêu cầu chất lượng

**Quarantine** là đưa một test đã xác minh có vấn đề ra khỏi một **blocking suite cụ thể**, trong thời gian hữu hạn, để CI phục hồi khả năng phản hồi. Quarantine **không** đồng nghĩa test trở thành PASS, hết lỗi, hoặc xóa nghĩa vụ kiểm thử. Bài học và policy thực tế cần tách rõ **unit test health** với **product release safety**.

### 23.1. Điều kiện xem xét quarantine

1. Có **issue ID** và evidence của first failure/retries cùng môi trường.
2. Có **root cause giả thuyết hoặc confirmed**, severity, owner, deadline sửa.
3. Đã xác định invariant nghiệp vụ có/không bị vi phạm, không chỉ nhìn retry.
4. Có **coverage thay thế đủ mạnh**, đặc biệt cho P0/P1, hoặc dừng release nếu thiếu.
5. Có quyết định rõ nơi quarantine: PR smoke hay nightly vs pre-release.
6. Có cảnh báo riêng để test vẫn chạy định kỳ không blocking, không “mất hút”.
7. Có **exit criteria**: test/feature fix và pass nhiều lượt trên profile đã FAIL.
8. Có expiry tự động, review mỗi lần nâng SDK/OS hoặc có incident tương ứng.

### 23.2. Chính sách ví dụ của Delivery (không phải chuẩn ngành)

| Severity | Có quarantine PR suite không? | Release gate | Thời hạn điều tra giả định |
| --- | --- | --- | --- |
| **P0 privacy/data loss/double commit** | Chỉ có thể tạm chuyển test runner, **không bỏ invariant**, cần replacement blocking đáng tin | **NO_GO** nếu còn product failure hoặc thiếu bằng chứng P0 | Điều tra ngay, không waiver P0 |
| **P1 core flow** | Có thể sau triage/owner và replacement coverage | NO_GO nếu unresolved P1 theo policy sản phẩm | 48 giờ để xác minh/owner trong ví dụ |
| **P2 cosmetic/auxiliary** | Có thể với waiver, deadline và nightly tracking | Có thể conditional GO nếu không FAIL product và owner ký | 7 ngày để sửa trong ví dụ |
| **Infra startup failure** | Reroute device/runner; không “quarantine feature” | BLOCKED nếu target release bắt buộc chưa có evidence | Theo thời điểm phục hồi lab |

48 giờ/7 ngày là **ngưỡng quản trị giả định**, không hứa hẹn cho dự án thật. Trong sản phẩm an toàn/sức khỏe/tài chính, ngay cả P2 chưa có bằng chứng có thể là blocker do yêu cầu luật/khách hàng.

### 23.3. Record quarantine tối thiểu

~~~yaml
# Quarantine record - ví dụ, không phải config CI thực.
testId: FL-12
issueId: QA-1842
severity: P2
rootCause: TEST_DEFECT_SUSPECTED
owner: qa-mobile
approvedBy: release-owner
createdAt: "2026-12-15T09:00:00+07:00"
expiresAt: "2026-12-22T09:00:00+07:00"
affectedBuilds:
  - "rc2"
affectedProfiles:
  - "I-26S"
firstFailureEvidence: "artifact://example/fl12-attempt1"
blockingScope: "pr-ui-snapshot-only"
nonBlockingSuite: "nightly-quarantine"
replacementCoverage:
  - "semantics + accessibility on iPhone physical"
exitCriteria:
  - "fix merged and reviewed"
  - "repeated runs on original failing profile"
  - "no first-attempt failure after fix in verification window"
  - "signed RC smoke still passes"
~~~

Tập tin YAML này **chỉ là ví dụ trong bài**, không sinh file thật và không tự thay cấu hình CI. Nếu có email/PII hoặc purchase/FCM tokens trong evidence, phải redact trước khi liên kết. Khi hết hạn mà chưa sửa, **tự trở lại trạng thái cần quyết định**; không tự gia hạn im lặng.

### 23.4. Cách rút test khỏi quarantine

- Chạy test đã sửa **trên đúng profile xuất hiện FAIL** và **trên một profile đối chứng**; có first attempts xanh.
- Xác định fix loại bỏ nguyên nhân hay chỉ tăng timeout.
- Nếu trước đây có `FAIL→PASS` không rõ root, chạy repeated test có lưu seeds/orders.
- Khôi phục test vào blocking suite đã bị loại; xóa waiver sau khi reviewer xác nhận.
- Giữ issue/evidence/history, không “xóa sạch debt để báo cáo đẹp”.
- Nếu phát hiện app bug thật thay vì test defect, nâng severity và mở regressions thuộc product.

## 24. Release gate: không lấy tỷ lệ xanh sau retry làm giấy phép phát hành

Một release gate có thể dựa trên **nghĩa vụ test** (obligations) và evidence có trace, không đơn thuần một cột PASS. Delivery áp chính sách minh họa:

- **P0:** A/B isolation, offline no-data-loss, backend idempotency, unauthorized deep links **bắt buộc được kiểm tra đạt** trên các platform/profile yêu cầu; **P0 product FAIL hoặc UNKNOWN nghiêm trọng → NO_GO**.
- **P1:** camera permission, UI core flow, lifecycle resume và background recovery cần coverage đã chỉ định; unresolved failures chặn theo policy.
- **P2:** một số snapshot/non-critical translations có thể waiver nếu không có product impact, có owner/timebox và coverage tối thiểu.
- **Infrastructure:** nếu required profile Test Lab/physical iPhone unavailable, gate ghi **BLOCKED**, không coi có PASS chỉ vì một simulator khác xanh.
- **Flaky observed:** cả initial FAIL và retry PASS phải được review; nếu chưa biết invariant nào bị vi phạm, giữ `REVIEW_REQUIRED`.
- **Signed RC:** test kết quả từ `debug` hay `rc1` không tự được tính cho `rc2`.

### 24.1. Bảng quyết định mẫu

| Evidence | Phân loại thực tế | Gate |
| --- | --- | --- |
| `FL-21` B thấy ảnh A một lần, sau retry PASS | Product privacy defect P0 | **NO_GO** |
| `FL-30` backend có hai `BB-73` lần đầu | Backend idempotency P0 | **NO_GO** |
| `FL-04` Xcode Simulator boot fail trước app start, physical same build PASS theo obligation | Infra inconclusive + separate passing evidence | Review gate; không tính attempt boot fail là app PASS |
| `FL-12` snapshot lệch màu vì image baseline cũ, owner sửa/approve | Test/golden defect | Có thể GO khi obligations chính đạt |
| `FL-16` API33 notification denied app không crash, nhưng test timeout vì thiếu wait | TEST_DEFECT | Fix test; có thể chạy reliable coverage khác trước release |
| `FL-37` Android physical required nhưng cloud quota hết, chỉ AVD PASS | Missing mandatory physical evidence | **BLOCKED/NO_GO** theo chính sách P0 |
| `FL-42` P2 UI test quarantined có approved waiver và equivalent a11y suite PASS | Controlled exception | Conditional GO, phải hết hạn waiver |
| `FL-07` retry PASS nhưng chưa ai xem server trace | UNKNOWN | Không auto GO, triage |

### 24.2. Không đánh đồng “không có test failure” với “đã kiểm tra đủ”

Nếu một test P0 bị quarantine khỏi CI, pipeline có thể **không có FAIL** nhưng **bằng chứng bắt buộc bị thiếu**. Nghĩa vụ P0 vẫn chưa đạt trừ khi có test thay thế tương đương thực sự PASS trên đúng build/platform. Ngược lại, một infra error ở optional locale P2 không tự có nghĩa phải rollback mọi release, nếu policy/owner chấp nhận waiver có thời hạn và nghĩa vụ khác đầy đủ. Quy tắc phải được thống nhất **trước khi xem kết quả**, không tùy hứng sau khi CI đỏ.

## 25. Mô hình dữ liệu attempts: trạng thái run không được phép ghi đè lịch sử

Cần **append-only attempt history** trong báo cáo:

~~~text
TestCase       (testId, requirementId, severity)
ExecutionGroup (runId, appBuildSha, testBuildSha,
                profileId, fixtureNamespace)
Attempt        (attemptNo, startedAt, endedAt,
                verdict, symptom, suspectedRootCause,
                evidenceRefs, runnerVersion)
Investigation  (issueId, owner, rootCause, confidence,
                productInvariantViolated, fixCommit)
Quarantine     (approvedBy, blockingScope, expiresAt,
                replacementCoverage, exitCriteria)
ReleaseGate    (releaseId, mandatoryObligations,
                evidenceIds, decision, decisionOwner)
~~~

**Nhất thiết:** `attemptNo` có thứ tự, từ **1** với mỗi execution group; `appBuildSha` và `profileId` không đổi giữa những attempts được so sánh; nếu đổi build/OS, phải tạo group/thí nghiệm mới. Nếu dữ liệu có nhiều attempts thuộc các group, tính rate theo từng group rồi tổng hợp với mẫu số công khai, không flatten và mất provenance.

### 25.1. Chính sách tổng hợp bảo thủ

- Mọi attempts PASS, cùng build/profile, không có lỗi môi trường → `STABLE_PASS_OBSERVED` (vẫn chỉ là bằng chứng trong mẫu).
- Có PASS và FAIL → `FLAKY_OBSERVED_REVIEW`, bất kể last PASS.
- Có FAIL mà chưa có PASS → `CONSISTENT_OR_UNRESOLVED_FAIL`; không thể gọi deterministic fail khi chưa lặp đủ.
- Chỉ INCONCLUSIVE hoặc PASS + INCONCLUSIVE → `INCONCLUSIVE_REVIEW` trừ khi có quyết định triage/retake riêng.
- FAIL đã xác nhận vi phạm **app/backend invariant** → `BLOCK_PRODUCT`.
- “Tất cả PASS” sau fix phải là **new clean verification group**, không xóa history cũ.
- Với release gate thật, cần liên kết **case ↔ obligation ↔ device/platform/build** và triage signed evidence; một classifier chỉ dựa vào verdict chưa đủ.

## 26. Kotlin/JUnit: nhận diện fail→pass mà không đánh rơi first failure

Một hàm thuần có thể kiểm tra history và trả trạng thái bảo thủ. Nó **không tự đo root cause**; `source` là kết quả triage đã kèm evidence, không phải nhãn do runner đoán.

~~~kotlin
enum class AttemptVerdict {
    PASS, FAIL, INCONCLUSIVE
}

enum class FailureOrigin {
    APP_OR_BACKEND,
    TEST_CODE,
    TEST_DATA,
    LAB_INFRA,
    EXTERNAL_DEPENDENCY,
    UNKNOWN
}

data class AttemptEvidence(
    val number: Int,
    val buildSha: String,
    val profileId: String,
    val verdict: AttemptVerdict,
    val source: FailureOrigin? = null
)

enum class HistoryDisposition {
    STABLE_PASS_OBSERVED,
    FLAKY_REVIEW,
    FAILURE_REVIEW,
    INCONCLUSIVE_REVIEW,
    BLOCK_PRODUCT
}

data class AttemptHistorySummary(
    val first: AttemptVerdict,
    val flakyObserved: Boolean,
    val hasProductViolationSignal: Boolean,
    val disposition: HistoryDisposition
)

fun classifyHistory(
    evidence: List<AttemptEvidence>
): AttemptHistorySummary {
    require(evidence.isNotEmpty())
    val ordered = evidence.sortedBy { it.number }
    require(ordered.indices.all {
        ordered[it].number == it + 1
    })
    require(ordered.map { it.buildSha }.distinct().size == 1)
    require(ordered.map { it.profileId }.distinct().size == 1)
    require(ordered.all {
        it.verdict != AttemptVerdict.FAIL || it.source != null
    })

    val hasPass = ordered.any {
        it.verdict == AttemptVerdict.PASS
    }
    val hasFail = ordered.any {
        it.verdict == AttemptVerdict.FAIL
    }
    val hasInconclusive = ordered.any {
        it.verdict == AttemptVerdict.INCONCLUSIVE
    }
    val productSignal = ordered.any {
        it.verdict == AttemptVerdict.FAIL &&
        it.source == FailureOrigin.APP_OR_BACKEND
    }

    val disposition = when {
        productSignal -> HistoryDisposition.BLOCK_PRODUCT
        hasPass && hasFail -> HistoryDisposition.FLAKY_REVIEW
        hasFail -> HistoryDisposition.FAILURE_REVIEW
        hasInconclusive -> HistoryDisposition.INCONCLUSIVE_REVIEW
        else -> HistoryDisposition.STABLE_PASS_OBSERVED
    }

    return AttemptHistorySummary(
        first = ordered.first().verdict,
        flakyObserved = hasPass && hasFail,
        hasProductViolationSignal = productSignal,
        disposition = disposition
    )
}
~~~

**Giới hạn:** `APP_OR_BACKEND` chỉ là **tín hiệu xác nhận vi phạm** theo policy đang dùng, chưa phân P0/P1. `classifyHistory` yêu cầu các attempts thuộc **một build/profile và được đánh số liên tục**; nếu dùng một run ID chung cho nhiều devices, phải group trước. Một attempt đã FAIL rồi đội sửa code phải tạo **run/build mới**; không gộp thành history để được PASS. Nếu `UNKNOWN` sau một FAIL, disposition `FLAKY_REVIEW/FAILURE_REVIEW`, không auto GO.

### 26.1. JUnit: first failure không mất dù retry xanh

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class AttemptHistoryPolicyTest {
    private fun attempt(
        number: Int,
        verdict: AttemptVerdict,
        source: FailureOrigin? = null,
        build: String = "rc2",
        profile: String = "A-36P"
    ) = AttemptEvidence(
        number, build, profile, verdict, source
    )

    @Test fun allPassIsStableObservedOnly() {
        val summary = classifyHistory(listOf(
            attempt(1, AttemptVerdict.PASS),
            attempt(2, AttemptVerdict.PASS)
        ))
        assertEquals(
            HistoryDisposition.STABLE_PASS_OBSERVED,
            summary.disposition
        )
        assertFalse(summary.flakyObserved)
    }

    @Test fun failedThenPassedIsNotConvertedToSuccess() {
        val summary = classifyHistory(listOf(
            attempt(1, AttemptVerdict.FAIL, FailureOrigin.UNKNOWN),
            attempt(2, AttemptVerdict.PASS)
        ))
        assertEquals(AttemptVerdict.FAIL, summary.first)
        assertTrue(summary.flakyObserved)
        assertEquals(
            HistoryDisposition.FLAKY_REVIEW,
            summary.disposition
        )
    }

    @Test fun productViolationBlocksAfterLaterPass() {
        val summary = classifyHistory(listOf(
            attempt(
                1, AttemptVerdict.FAIL,
                FailureOrigin.APP_OR_BACKEND
            ),
            attempt(2, AttemptVerdict.PASS)
        ))
        assertEquals(
            HistoryDisposition.BLOCK_PRODUCT,
            summary.disposition
        )
        assertTrue(summary.hasProductViolationSignal)
    }

    @Test fun infrastructureInconclusiveIsNotCountedAsPass() {
        val summary = classifyHistory(listOf(
            attempt(
                1, AttemptVerdict.INCONCLUSIVE,
                FailureOrigin.LAB_INFRA
            ),
            attempt(2, AttemptVerdict.PASS)
        ))
        assertEquals(
            HistoryDisposition.INCONCLUSIVE_REVIEW,
            summary.disposition
        )
    }

    @Test fun failOnlyStillNeedsReview() {
        val summary = classifyHistory(listOf(
            attempt(
                1, AttemptVerdict.FAIL,
                FailureOrigin.TEST_DATA
            )
        ))
        assertEquals(
            HistoryDisposition.FAILURE_REVIEW,
            summary.disposition
        )
    }

    @Test(expected = IllegalArgumentException::class)
    fun mixingBuildsIsRejected() {
        classifyHistory(listOf(
            attempt(1, AttemptVerdict.FAIL,
                FailureOrigin.UNKNOWN, build = "rc1"),
            attempt(2, AttemptVerdict.PASS, build = "rc2")
        ))
    }

    @Test(expected = IllegalArgumentException::class)
    fun mixingDeviceProfilesIsRejected() {
        classifyHistory(listOf(
            attempt(1, AttemptVerdict.PASS, profile = "A-36P"),
            attempt(2, AttemptVerdict.PASS, profile = "I-26")
        ))
    }

    @Test(expected = IllegalArgumentException::class)
    fun missingFirstAttemptIsRejected() {
        classifyHistory(listOf(
            attempt(2, AttemptVerdict.PASS)
        ))
    }
}
~~~

**Test này kiểm tra policy báo cáo, không chứng minh UI/OS/backend không lỗi.** Cần tích hợp data source `AttemptEvidence` từ runner kết quả thực, đưa vào PR/nightly/release gates và xét riêng nếu test bị quarantine. Một lần `INCONCLUSIVE` do lab trước khi chạy app có thể được triage **và thay bằng một execution group hoàn chỉnh khác**; hàm giữ gốc làm hồ sơ, không tự xóa lịch sử.

## 27. Swift/XCTest: classifier độc lập ngăn báo PASS nhầm cho iOS

Ứng dụng iOS có thể dùng cùng ý tưởng để tổng hợp `.xcresult` attempts, nhưng nên giữ model thuần riêng khỏi UIKit/StoreKit và đảm bảo đúng app build/profile.

~~~swift
import Foundation

enum Verdict: Equatable {
    case pass, fail, inconclusive
}

enum FailureAttribution: Equatable {
    case product, testCode, testData, lab, dependency, unknown
}

struct AppleAttempt {
    let sequence: Int
    let buildId: String
    let profileId: String
    let verdict: Verdict
    let origin: FailureAttribution?
}

enum AttemptSummaryState: Equatable {
    case stablePassObserved
    case flakyReview
    case failureReview
    case inconclusiveReview
    case blockProduct
}

func summarizeAppleAttempts(
    _ input: [AppleAttempt]
) -> AttemptSummaryState? {
    guard !input.isEmpty else { return nil }

    let rows = input.sorted { $0.sequence < $1.sequence }
    let build = rows[0].buildId
    let profile = rows[0].profileId
    guard rows.enumerated().allSatisfy({
        $0.element.sequence == $0.offset + 1
    }) &&
    rows.allSatisfy({
        $0.buildId == build && $0.profileId == profile
    }) else { return nil }

    let pass = rows.contains { $0.verdict == .pass }
    let fail = rows.contains { $0.verdict == .fail }
    let inconclusive = rows.contains {
        $0.verdict == .inconclusive
    }
    let productViolation = rows.contains {
        $0.verdict == .fail && $0.origin == .product
    }

    if productViolation { return .blockProduct }
    if pass && fail { return .flakyReview }
    if fail { return .failureReview }
    if inconclusive { return .inconclusiveReview }
    return .stablePassObserved
}
~~~

~~~swift
import XCTest

final class AppleAttemptSummaryTests: XCTestCase {
    private func row(
        _ index: Int,
        _ verdict: Verdict,
        origin: FailureAttribution? = nil,
        build: String = "rc2",
        profile: String = "I-26"
    ) -> AppleAttempt {
        AppleAttempt(
            sequence: index, buildId: build,
            profileId: profile, verdict: verdict,
            origin: origin
        )
    }

    func testLaterPassDoesNotEraseFirstFailure() {
        let state = summarizeAppleAttempts([
            row(1, .fail, origin: .unknown),
            row(2, .pass)
        ])
        XCTAssertEqual(state, .flakyReview)
    }

    func testProductViolationStillBlocks() {
        XCTAssertEqual(
            summarizeAppleAttempts([
                row(1, .fail, origin: .product),
                row(2, .pass)
            ]),
            .blockProduct
        )
    }

    func testLabInconclusiveIsNotStablePass() {
        XCTAssertEqual(
            summarizeAppleAttempts([
                row(1, .inconclusive, origin: .lab),
                row(2, .pass)
            ]),
            .inconclusiveReview
        )
    }

    func testAllCleanAttemptsAreStableObserved() {
        XCTAssertEqual(
            summarizeAppleAttempts([
                row(1, .pass),
                row(2, .pass)
            ]),
            .stablePassObserved
        )
    }

    func testMixingDifferentBuildsIsRejected() {
        XCTAssertNil(
            summarizeAppleAttempts([
                row(1, .fail, origin: .unknown, build: "rc1"),
                row(2, .pass, build: "rc2")
            ])
        )
    }

    func testMixingPhysicalAndSimulatorProfilesIsRejected() {
        XCTAssertNil(
            summarizeAppleAttempts([
                row(1, .pass, profile: "I-26"),
                row(2, .pass, profile: "I-26S")
            ])
        )
    }
}
~~~

**Lưu ý:** Swift model chưa reject một FAIL có `origin=nil`; output vẫn là `failureReview/flakyReview` và **không** auto PASS, nhưng production ingestion nên validate đủ attribution fields hoặc gán UNKNOWN có lý do. Các tests không được chạy trên iPhone chỉ vì chúng dùng Swift/XCTest: đây là **policy unit tests**. Tương tự Kotlin, release gate cần đối chiếu build/version, physical vs Simulator, mandatory obligations và root-cause sign-off.

## 28. Ma trận 48 ca kiểm thử phân loại flaky và phát hành

Mỗi ca **độc lập** trừ khi ghi timeline trong cột điều kiện. Fixture Delivery: Android physical profile `A-36P` chạy Android 16/API36, iPhone physical `I-26` chạy iOS26 và `I-26S` là Simulator. A có quyền đơn 73, B chỉ đơn 91; `proof-73` 18 MiB, `op-73` là idempotency key và `BB-73` là biên nhận backend. Có thể dùng fake server/clock trên unit tests và staging trên integration. Không ghi PASS cho bất kỳ dòng nào **chỉ vì bài có expected**.

| ID | Tình huống/đầu vào | Kết luận mong đợi / cách kiểm |
| --- | --- | --- |
| FL-01 | Same build/profile: attempt1 FAIL, attempt2 PASS | `FLAKY_OBSERVED`; giữ cả hai attempts |
| FL-02 | Attempt1 PASS, attempt2 PASS với fixture reset | Chỉ `STABLE_PASS_OBSERVED` trong mẫu, không tuyệt đối |
| FL-03 | Attempt1 FAIL, attempt2 FAIL | `FAILURE_REVIEW`; cần cause, không tự gọi flaky |
| FL-04 | App chưa launch vì Android ADB runner mất kết nối | `INCONCLUSIVE_INFRA` nếu có runner evidence |
| FL-05 | Xcode Simulator boot timeout trước test | `INCONCLUSIVE_INFRA`, không đánh app fail |
| FL-06 | Test code revision khác giữa lần FAIL và PASS | Hai execution groups, không tính flaky cùng build |
| FL-07 | Test chạy API33 lần đầu, API36 lần sau | Không gộp như retry cùng profile |
| FL-08 | CI last verdict PASS sau retry nhưng first FAIL | Dashboard vẫn ghi first failure và review |
| FL-09 | Compose test `sleep(1000)` rồi assert loading done | Test synchronization cần sửa theo state |
| FL-10 | Compose `waitForIdle` nhưng HTTP background chưa xong | Chờ đúng observable state/idling, không suy idle network |
| FL-11 | Espresso IdlingResource vĩnh viễn busy vì job nền | Test adapter cần scope tác vụ phù hợp |
| FL-12 | Kotlin `runTest` dùng dispatcher riêng scheduler thật | Sửa injected TestDispatcher chung scheduler |
| FL-13 | Fake clock ở test nhưng app dùng system clock chỗ khác | Hoàn thiện clock injection, test deadline |
| FL-14 | Android WorkManager đợi mạng nhưng network offline | Không assert dispatch tức thời, outbox phải bền |
| FL-15 | Android process bị OS kill giữa upload | File/op giữ owner; không double backend receipt |
| FL-16 | Android API33 permission prompt đã được cấp từ test trước | Reset permission fixture, tách test contamination |
| FL-17 | XCUITest `Thread.sleep(2)` fail trên iPhone chậm | Chờ UI condition/expectation; kiểm SLA riêng |
| FL-18 | XCTest expectation chưa được fulfill | FAIL nếu callback không đến trong contract; kiểm wiring |
| FL-19 | XCT test chạy riêng PASS, sau một test khác FAIL | Điều tra shared Keychain/UserDefaults/scene state |
| FL-20 | iPhone Simulator PASS nhưng physical camera fail | Không coi simulator thay máy thật, điều tra hardware |
| FL-21 | Multi-scene iPadOS callback A tới scene B | **APP_DEFECT/P0** nếu lộ data A |
| FL-22 | iOS background URLSession event đến sau logout A | Không gắn response A vào B; account epoch guard |
| FL-23 | SwiftUI snapshot lệch vì Dynamic Type chưa cố định | Fix test setup **hoặc** bug accessibility theo contract |
| FL-24 | Xcode Run Repeatedly 20 lần không thấy FAIL | Ghi số lượt và điều kiện, không chứng minh p=0 |
| FL-25 | Firebase Test Lab cloud device unavailable | INCONCLUSIVE/infra, triage provider status/capacity |
| FL-26 | Test Lab `--num-flaky-test-attempts` | Entire execution rerun; lưu quota và mọi results |
| FL-27 | Test Lab internal infra retries, không có app test start | Không tính thành các FAIL attempts của app |
| FL-28 | Test suite có 12/100 first attempts FAIL | First-attempt failure rate **12%** |
| FL-29 | 9/12 initially FAIL có retry PASS | Fail→pass conditional rate **75%**, không suy bug-free |
| FL-30 | 15 FAIL/112 attempts tổng | Per-attempt failure rate **13,39%** dưới sampling này |
| FL-31 | Backend nhận `op-73` ba lần, tạo hai `BB-73` | **BACKEND_DEFECT/P0**, retry PASS không miễn |
| FL-32 | Backend commit một `BB-73`, ACK mất, app retry cùng ID | App/backend đúng nếu grant/receipt đúng một lần |
| FL-33 | Network staging 503 trước upload | Dependency có thể lỗi; app vẫn phải retry/giữ outbox đúng |
| FL-34 | Test A và test B cùng xóa fixture `order-73` | TEST_DATA_DEFECT, đặt namespace độc lập |
| FL-35 | A logout→B login, callback A về muộn và hiện ảnh A | **APP_DEFECT/P0**, không quarantine invariant |
| FL-36 | A logout offline, B mở cache chứng từ A | **APP_DEFECT/P0** nếu leak, bất kể OS/network |
| FL-37 | Cloud test thiếu physical Android bắt buộc, chỉ AVD PASS | Release obligation BLOCKED, không giả physical PASS |
| FL-38 | iOS real hardware push không tới, provider outage confirmed | Chẩn đoán dependency; vẫn test inbox fallback |
| FL-39 | HTTP 403 cho B truy cập đơn 73 | Backend authorization đúng; UI không mở cached data |
| FL-40 | Android build RC minify lỗi class cần reflection | Release app defect, không hạ thành infra |
| FL-41 | P0 privacy test fail 1/100, retry 99 PASS | **NO_GO** cho đến khi sửa và verify |
| FL-42 | P1 UI core flow còn UNKNOWN, không có test thay thế | NO_GO theo policy Delivery minh họa |
| FL-43 | P2 snapshot test quarantine có issue/owner/7 ngày | Conditional waiver nếu coverage khác và release owner duyệt |
| FL-44 | Quarantine P2 đã quá hạn nhưng nightly vẫn FAIL | Yêu cầu triage/escalation, không tự gia hạn |
| FL-45 | Xóa test P0 khỏi blocking suite để báo 100% xanh | **Sai**, mandatory obligation còn thiếu |
| FL-46 | Lặp 20 lần, 3 FAIL, 17 PASS cùng cấu hình | Empirical FAIL rate **15%**, cần điều tra |
| FL-47 | Điều tra thay app SHA trong retry mà giữ run ID cũ | INVALID provenance, tạo group mới |
| FL-48 | Quarantine được gỡ, regression trên original profile + signed RC | Chỉ đóng sau owner review và evidence đáng tin |

### 28.1. Đọc đúng expected thay vì biến expected thành evidence

- FL-04/05/25/27: infrastructure thường là **INCONCLUSIVE**, nhưng nếu release APK không cài được vì thiếu ABI/entitlement trên máy **được cam kết hỗ trợ**, phải mở **release defect**.
- FL-09/10/11/12/13/17/23: việc sửa timeout, idling, clock/golden chỉ hợp lệ sau khi xác nhận invariant UX thật vẫn đúng.
- FL-15/21/22/31/35/36/41: P0 liên quan lifecycle/account/idempotency; không thể chữa bằng “retry 3 lần cho xanh”.
- FL-28/29/30/46: các tỷ lệ dùng **những mẫu số khác nhau**, không trộn số test suites, executions và attempts.
- FL-37: nếu chính sách yêu cầu physical, một emulator/Simulator PASS không thể được ghi thành physical pass.
- FL-42/43/44/48: quarantine có **scope, owner, deadline và exit evidence**, không phải trạng thái vĩnh viễn “skip test”.

### 28.2. Test matrix theo tầng phù hợp

| Tầng | Ca tiêu biểu | Evidence chính |
| --- | --- | --- |
| Kotlin/JUnit pure | FL-01–03, 06–08, 12–13, 28–30, 46–47 | Attempt history + virtual clock/scheduler |
| Android Compose/Espresso | FL-09–11, 14–16 | Instrumentation, OS version, UI signals |
| iOS XCTest/XCUITest | FL-17–24 | `xcresult`, UI conditions, scene state |
| Firebase/cloud runner | FL-25–27, FL-37 | Matrix/test execution status, infra logs |
| Backend contract/integration | FL-31–34, FL-39 | DB unique receipt, HTTP trace, A/B ownership |
| Physical lifecycle/device | FL-15, 20–22, 35–36, 38, 40 | Camera/OS kill/permission/session evidence |
| Release governance | FL-41–45, FL-48 | Issue, owner, waiver, gate decision, retest |

**Không dùng unit classifier `classifyHistory` làm bằng chứng physical tests đã chạy.** Unit classifier chỉ xác nhận report policy: kết quả runner đưa vào phải có chữ ký/metadata để xác nhận đúng build và thiết bị. Ngược lại, một physical test PASS không chứng minh quy trình release có owner/quarantine debt tốt nếu không ghi lịch sử attempts.

## 29. Bài thực hành: quản lý flaky test cho Delivery sau khi nâng OS/SDK

### 29.1. Đề bài đầy đủ, không phụ thuộc tài liệu khác

Ứng dụng Delivery chuẩn bị phát hành `rc2` với các bối cảnh **giả định**:

- Android `minSdk=26`, `targetSdk=36`; test physical `A-36P` chạy Android 16/API36; Android cloud/AVD `A-33` chạy API33.
- iOS deployment target `17`; iPhone physical `I-26` chạy iOS26 và `I-26S` là iPhone Simulator.
- Nhân viên A/`org-1` có quyền đơn **73**, B chỉ đơn **91**, dùng chung thiết bị lần lượt.
- File `proof-73` có dung lượng **18 MiB = 18.874.368 byte**, outbox `op-73` và backend biên nhận `BB-73`.
- Khi A logout, callback cũ chỉ được phép hoàn tất/được xử lý theo account A nếu policy và session còn cho phép, **không cấp dữ liệu/hiển thị vào B**.
- User có thể mất mạng giữa upload; server phải **idempotent** với `op-73`. Điều kiện test chọn network offline→online, staging fixture không chứa dữ liệu khách thật.
- Team định nghĩa **P0 = privacy/data-loss/double-commit**, P1 = core flow/permission/background recovery, P2 = cosmetic snapshot. P0 **không waiver** trong chính sách bài.
- Quy tắc báo cáo: first FAIL giữ nguyên; attempts cùng **build/profile/test code SHA** mới được tính cùng execution group; infra fail trước test không là app FAIL.
- Chính sách P2 quarantine giả định tối đa **7 ngày**, có issue, owner, release sign-off, nightly evidence và coverage thay thế.
- Các con số bên dưới là **các nhánh độc lập**, không được gộp vào cùng timeline trừ khi nêu cụ thể.

### 29.2. Tập dữ liệu đo tỷ lệ (nhánh M, độc lập)

**M1 — Retry metrics:**

- Có **100 test runs**, mỗi run có một first attempt PASS/FAIL.
- First attempts: **88 PASS**, **12 FAIL**.
- Cả 12 FAIL được retry **một lần**; retry cho **9 PASS**, **3 FAIL**.
- Không có infra-inconclusive trong nhóm 100 runs này.

**M2 — Infrastructure:**

- Bên ngoài nhóm M1 có **5 attempt slots** đã xếp lịch nhưng runner không chạy test do device unavailable.
- Bài tính **infra-inconclusive rate** trên **105 first attempt slots** (100 có PASS/FAIL và 5 infra-inconclusive), không trộn vào M1 như app FAIL.

**M3 — Repetition:**

- Một test chạy **20 attempts**, độc lập với M1/M2: **3 FAIL**, **17 PASS** trên cùng build/profile.
- Kỹ thuật viên định “chạy lại tới khi xanh” rồi chỉ báo PASS, nhưng QA cần đánh giá flake signal.

**M4 — Mô hình xác suất:**

- Giả sử một fail event là Bernoulli độc lập với \(p=0{,}10\) và xác suất không đổi.
- Chạy **20 lần** dưới **mô hình lý thuyết này**, không được coi là đặc điểm thực đã đo của Delivery.

### 29.3. Mười tám tình huống độc lập cần phân loại

| Nhánh | Dữ kiện | Câu hỏi học viên |
| --- | --- | --- |
| **P01 — M1** | 88 first PASS, 12 first FAIL, 9 retry PASS, 3 retry FAIL | Tính first-fail, conditional fail→pass, per-attempt fail rate |
| **P02 — M2** | 5 runner unavailable trên 105 first slots | Tính infra-inconclusive rate và gate |
| **P03 — M3** | 3 FAIL/20 attempts | Tính empirical failure rate; có được báo PASS không? |
| **P04 — M4** | p=10%, n=20 independent | Tính xác suất thấy ít nhất một FAIL |
| **P05 — UI** | Android Compose test dùng `sleep(1s)`, UI cuối đúng sau 1,5s và không có SLA 1s | Phân loại và sửa |
| **P06 — Timeout** | iOS XCUITest chờ 2s, OS chậm 2,5s nhưng SLA nghiệp vụ là 2s | Có được tăng wait thành 10s rồi đóng bug không? |
| **P07 — Process** | OS kill Android giữa upload nhưng file staged biến mất | APP hay INFRA? Severity nào? |
| **P08 — Idempotency** | `op-73` retry ba lần, backend tạo hai `BB-73` | Root cause và gate? |
| **P09 — A/B** | Callback epoch A=7 tới B epoch=8 và màn B thấy `proof-73` | Root cause và quarantine? |
| **P10 — Lab** | Firebase device unavailable trước test start | Verdict/gate cần gì? |
| **P11 — Provider** | Staging 503, app vẫn giữ outbox, hiển thị retry phù hợp | Có thể coi app fail không? |
| **P12 — Device** | Simulator iOS PASS, physical iPhone camera fail autofocus | Ghi coverage thế nào? |
| **P13 — Fixture** | Suite X xóa shared order 73 làm suite Y fail | Sửa ở đâu? |
| **P14 — Provenance** | Attempt1 chạy `rc1`, attempt2 chạy `rc2` nhưng cùng run ID | Có tính flaky không? |
| **P15 — P2 quarantine** | Snapshot không ảnh hưởng nghiệp vụ, owner ký 7 ngày, a11y replacement PASS | Có thể conditional GO không? |
| **P16 — Expired quarantine** | P2 quá 7 ngày, chưa có fix, nightly FAIL | Tác vụ tiếp theo? |
| **P17 — Product defect** | Test P0 fail một lần rồi retry 9 lần PASS | Có release tự động không? |
| **P18 — Clean verification** | Fix đã merge, new signed RC, original failing physical profile chạy 30 attempts PASS + backend invariant test | Có thể đóng issue ngay không? |

### 29.4. Nhiệm vụ người học

1. Tạo taxonomy hai trục **symptom/source**, kèm rootCause confidence và severity cho từng tình huống P05–P17.
2. Tính **M1 first-run failure**, **conditional fail→pass**, **per-attempt failure** với mẫu số cụ thể.
3. Tính **M2 infra-inconclusive** nhưng không cộng 5 vào app FAIL của M1.
4. Tính **M3 empirical FAIL rate** và lý giải tại sao sample 20 còn bất định.
5. Tính **M4 xác suất ít nhất một FAIL trong 20 attempts** và nêu điều kiện độc lập quan trọng.
6. Viết một **JSON ExecutionGroup/Attempt** cho `FL-31`, chứa build/test SHA, A-36P, session owner, expected/observed và đường evidence giả đã sanitize.
7. Thiết kế backend test gửi `op-73` đồng thời nhiều lần; assert **một `BB-73`** theo unique constraint.
8. Thiết kế A→logout→B test có callback A đến sau khi B active; assert **B không nhìn thấy ảnh A**.
9. Thiết kế Android coroutine unit test dùng `runTest/TestDispatcher` và same operationId/backoff 1.000 ms ảo.
10. Viết một Compose/Espresso UI wait dựa trên **observable condition**, không dùng fixed sleep.
11. Viết XCUITest dùng `waitForExistence` và test expectation cho callback có thể đến muộn; phân biệt simulator/physical.
12. Thiết kế `setup/teardown` cho Account A/B và fixtures chạy song song, tránh xóa dữ liệu test khác.
13. Phân biệt **infra outage trước app launch** với **app crash sau launch**, kèm evidence tối thiểu.
14. Viết controlled experiment để phân biệt X→Y shared state leak với app flow A→B bug thật.
15. Đề xuất process cho `FL-31` trước release, kèm escalation owner/backend/regression.
16. Lập record quarantine `FL-12` P2 có approval, expiry, replacement coverage và exit criteria.
17. Chọn **ít nhất 24 ca FL-01…FL-48** làm test plan, ghi environment, expected, actual evidence, outcome.
18. Viết một báo cáo **GO/NO_GO** cho rc2, trong đó lỗi P0 chưa fix phải NO_GO dù CI last verdict xanh.
19. Nêu hai trường hợp được phép chuyển một infra-inconclusive sang **new clean verification run**, không sửa lịch sử attempt cũ.
20. Viết ít nhất năm biện pháp để giữ logs/screenshots/receipts **không chứa dữ liệu nhạy cảm**.

### 29.5. Đáp án tự đối chiếu (không phải evidence đã chạy)

| Nhánh | Hướng kết luận |
| --- | --- |
| P01 | First-fail \(12/100=12\%\); conditional fail→pass \(9/12=75\%\); attempts FAIL \(15/112≈13{,}39\%\) |
| P02 | Infra-inconclusive \(5/105≈4{,}76\%\); required obligations thiếu thì BLOCKED |
| P03 | \(3/20=15\%\) fail; flaky observed, phải triage/không báo tất cả PASS |
| P04 | \(1-0{,}9^{20}≈87{,}84\%\) **chỉ** dưới giả định độc lập |
| P05 | Test wait/synchronization defect khả dĩ; dùng Compose waitUntil/idling, kiểm oracle |
| P06 | **APP performance defect** nếu SLA 2s thực sự vi phạm; tăng wait không sửa |
| P07 | **APP data-loss/P0** nếu staged file phải bền theo contract, OS kill là trigger |
| P08 | **BACKEND idempotency/P0**; NO_GO, unique receipt+retry tests |
| P09 | **APP privacy/P0**; NO_GO, session epoch/owner guard và re-test |
| P10 | **INCONCLUSIVE_INFRA**; dùng runner/device khả thi và evidence mới |
| P11 | Dependency 503; app có thể **PASS error-handling contract**, service outage record riêng |
| P12 | Không có physical camera coverage; cần device regression/instrumentation |
| P13 | TEST_DATA/shared fixture; isolate namespace và kiểm user flow thật không lộ data |
| P14 | Invalid attempt group; hai builds khác nhau nên không suy flaky |
| P15 | **Có thể** conditional GO theo policy nếu đủ replacement/approval và không còn product FAIL |
| P16 | Escalate hết hạn, review gate; không tự gia hạn/quên test |
| P17 | **Không**, P0 FAIL chưa khắc phục, retry PASS không xóa invariant violation |
| P18 | **Chưa tự động**: reviewer phải xác nhận cause fixed, coverage/OS/profile/build/sign-off và regression suite; 30 PASS là evidence tốt, không phải chứng minh tuyệt đối |

**Tiêu chí đạt:** người học phân biệt được **flaky là tín hiệu**, **root cause phải có evidence**; biết khi nào CI lỗi vì environment nhưng app vẫn xử lý contract đúng, và khi nào OS/network chỉ là trigger khiến **app/backend vi phạm bất biến P0**. Bài làm phải giữ mọi attempts, có calculated metrics đúng mẫu số, quarantine có trách nhiệm và kết luận release dựa trên risk/obligations.

## 30. Checklist, sai lầm và tài liệu tham khảo chính thức

### 30.1. Những lỗi xử lý flaky cần tránh

| Sai lầm | Tác hại | Cách sửa |
| --- | --- | --- |
| “Retry PASS ⇒ bug đã hết” | Che intermittent app defect | Giữ first FAIL + triage |
| Đổi verdict đầu từ FAIL thành PASS | Mất provenance | Append-only attempts |
| “Chỉ FAIL trên CI ⇒ infra” | Bỏ sót race/timeouts thật | Device logs + repro |
| “Có mạng chập chờn ⇒ app được phép mất data” | Mất chứng từ | Verify offline/outbox invariant |
| Quarantine P0 mà không có coverage thay thế | Để lọt privacy/data loss | Hard release gate |
| Quarantine không expiry | Nợ test vĩnh viễn | Owner/timebox/alert |
| Đo tỷ lệ retry-pass trên tập tất cả runs nhưng gọi là conditional | Mẫu số sai | Khai định nghĩa đúng |
| Gộp result matrix với test case attempts | Metrics sai | Đúng đơn vị đo |
| Lấy API33 first fail và API36 retry pass | So sánh sai OS | Tách execution group |
| Trộn `rc1` FAIL với `rc2` PASS | Nhầm regression fix là flaky | Build-bound evidence |
| Lấy physical Android PASS thay iOS physical | Không đủ platform evidence | Profile-specific obligation |
| Dùng `Thread.sleep` dài hơn thay idling/clock | CI chậm, vẫn flaky | Signal-driven waits |
| `waitForIdle` là network fully ready | Assert sớm | Observe repository/HTTP state |
| Fake coroutine scheduler nhưng production dùng `Dispatchers.IO` riêng | Timing uncontrolled | Inject shared TestDispatcher |
| Test WorkManager yêu cầu chạy chính xác 5s | Sai OS guarantee | Assert durable work/outbox |
| iOS Simulator làm bằng chứng camera thật | False coverage | Physical hardware |
| Tăng timeout khi app đã vượt SLA | Che performance regression | Separate SLA assertion |
| Xóa DB giữa A logout và B login trong user-flow test | Che privacy bug | Reset **giữa independent tests**, không trong scenario |
| Chung fixture/order ID chạy song song | Test tự phá dữ liệu | Namespace/isolated DB |
| Bỏ server trace khi callback lặp | Không chứng minh idempotency | Unique receipt check |
| Không giữ log attempt thất bại | Không tái hiện được | Preserve sanitized evidence |
| Không test release signed build | Lỡ R8/signing/entitlements | Signed RC physical smoke |
| Thấy staging 503 rồi bỏ mọi error-handling tests | Miss retry/UI bug | Fake 503 contract + incident |
| Dùng `NOT_APPLICABLE` cho ca khó chạy | Che scope gap | BLOCKED + owner |
| Fail visual snapshot do locale mà auto update golden | Che real UI clipping | Review a11y/locale |
| Coi 20 PASS là 0% xác suất fail thật | Sai thống kê | Ghi confidence/assumptions |
| Không kiểm quota cloud lab | CI noise | Preflight/device inventory |
| Retry tất cả tests vô hạn | Thời gian/chi phí không kiểm soát | Bounded retries + budget |
| Retry không reset fixture/không giữ same op ID đúng scenario | So sánh mất ý nghĩa | Clear reset contract |
| Quarantine report không có người ký | Thiếu accountability | Owner/approval/expiry |
| Xóa test thay vì sửa root cause | Mất regression coverage | Fix/rewrite/add equivalent test |
| Team QA tự gắn lỗi backend mà không trace | Chẩn đoán sai | Cross-functional triage |

### 30.2. Checklist cho mỗi lần CI và release

- [ ] Mỗi attempt có app/test build SHA, profile/OS/API, testId, seed/fixture, observed và evidence.
- [ ] Các attempts cùng group thật sự cùng build/profile; thay một trục phải ghi thí nghiệm riêng.
- [ ] Giữ **first failure** và tất cả retry outcomes, không chỉ last verdict.
- [ ] Phân loại **symptom** riêng với **root-cause hypothesis/confidence**.
- [ ] Nếu test chưa khởi động, ghi `INCONCLUSIVE_INFRA` và log runner/device, không “FAIL app” hoặc “PASS”.
- [ ] Nếu app đã vi phạm invariant, giữ defect ngay cả khi network/OS/OEM làm trigger.
- [ ] Dùng Compose/Espresso idling/conditional waits thay fixed sleeps.
- [ ] Dùng `kotlinx-coroutines-test` test dispatcher/clock cho async unit tests; không bỏ uncontrolled threads.
- [ ] Dùng XCUITest `waitForExistence`, XCTest expectations/async phù hợp; ghi đúng toolchain.
- [ ] Không coi WorkManager/BGTaskScheduler dispatch chính xác theo giây là OS guarantee.
- [ ] Tách backend fixture reset với user-flow account A→B; không xóa state để che product bug.
- [ ] Có test Android/iOS real-device cho camera/permission/background khi requirement đòi.
- [ ] A/B ownership, proof file checksum, operation ID và một `BB-73` được kiểm chứng bởi backend.
- [ ] Test run có replay/correlated HTTP traces, server dedup và request cancellation đúng account.
- [ ] Khi provider/lab unavailable, có health/preflight evidence và đường retry/reroute hợp lệ.
- [ ] Firebase Test Lab matrix outcomes và deflake/infra retries được đếm **đúng cấp**.
- [ ] Xcode repeated testing lưu đầy đủ `xcresult` attempts, môi trường, stop condition.
- [ ] Flake rate báo riêng first-run, conditional fail→pass, per-attempt và infra-inconclusive.
- [ ] Không gộp kết quả test code khác revisions vào một history để “xanh”.
- [ ] Không lấy một attempt PASS để xác nhận một issue P0 đã fixed.
- [ ] Quarantine có severity, owner, issue, approval, expiry, replacement coverage và exit criteria.
- [ ] Quarantined tests vẫn chạy trong nightly/triage để có evidence, không bị quên.
- [ ] Test P0 product FAIL/UNKNOWN nghiêm trọng chặn release theo policy.
- [ ] Release obligations cần đúng app build và physical/virtual profile; không gắn Simulator PASS vào physical.
- [ ] Không dùng P2 waiver để hợp thức hóa P0/P1 data loss/privacy.
- [ ] Sau fix, có deterministic regression + repeated test trên original failing profile và signed release.
- [ ] CI report nêu những tổ hợp **BLOCKED/NOT_RUN**, không tô xanh thay vì evidence.
- [ ] Logs/videos/screenshots đã sanitize, dùng tài khoản/dữ liệu giả, retention và access control.
- [ ] Khi OS/SDK/permissions đổi, review test synchronizations và release gates.
- [ ] Chưa thực hiện STEP 6 Content QA/refactor học thuật ở bước viết Markdown này; kiểm thử thật phải chạy trong CI/device lab của sản phẩm.

### 30.3. Tài liệu Android, Firebase và Apple cần đối chiếu

- Android — [Big test stability](https://developer.android.com/training/testing/instrumented-tests/stability): synchronization, conditional waits, idling resources, retries và tránh sleep.
- Android — [Synchronize Compose tests](https://developer.android.com/develop/ui/compose/testing/synchronization): `MainTestClock`, `waitUntil`, `IdlingResource` và background work.
- Android — [Testing Kotlin coroutines](https://developer.android.com/kotlin/coroutines/test): `runTest`, shared TestScheduler, `advanceTimeBy` và dependency injection.
- Android — [Android testing fundamentals](https://developer.android.com/training/testing/fundamentals): scope unit/instrumented/OS test, test strategy.
- Android — [Test Worker implementation](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/worker-impl): WorkManager testing boundaries.
- Firebase — [Test Lab troubleshooting/FAQ](https://firebase.google.com/docs/test-lab/troubleshooting): infra-inconclusive, device capacity, `--num-flaky-test-attempts`.
- Firebase — [Analyze Android Test Lab results](https://firebase.google.com/docs/test-lab/android/analyzing-results): test matrix/execution/results và artifacts.
- Firebase — [Get started with Android Test Lab](https://firebase.google.com/docs/test-lab/android/get-started): devices, artifacts, console/CLI.
- Apple — [Running tests and interpreting results](https://developer.apple.com/documentation/xcode/running-tests-and-interpreting-results): Xcode **Run Repeatedly**, stop conditions và `xcodebuild` options.
- Apple — [Organizing tests with Test Plans](https://developer.apple.com/documentation/xcode/organizing-tests-to-improve-feedback): repetitions, timeouts, locale/config.
- Apple — [Asynchronous Tests and Expectations](https://developer.apple.com/documentation/xctest/asynchronous-tests-and-expectations): XCTest `async`, expectations và fulfillment.
- Apple — [XCTest](https://developer.apple.com/documentation/xctest): unit/UI testing và assertions.
- Apple — [Swift Testing](https://developer.apple.com/documentation/testing): framework test Swift hiện đại.
- Apple — [Testing a release build](https://developer.apple.com/documentation/xcode/testing-a-release-build): release configuration và physical-device verification.
- Apple — [Running on simulated or physical devices](https://developer.apple.com/documentation/xcode/running-your-app-on-simulated-or-physical-devices): giới hạn Simulator và device.
- Apple — [Background URLSession configuration](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background%28withidentifier%3A%29): background transfers và OS lifecycle.

Các liên kết trên cung cấp quy tắc SDK/framework; kiểm tra lại phiên bản Android Gradle Plugin, Kotlin Coroutines, Firebase Test Lab, Xcode/iOS và device catalog tại thời điểm dự án chạy. **Những ngưỡng 48 giờ, 7 ngày, P0/P1/P2 và bộ mã FL trong bài là policy/fixture giảng dạy, không phải quy định bắt buộc của Android, Apple hoặc Firebase.**

### 30.4. Câu hỏi tự ôn

1. Vì sao một test FAIL rồi PASS không chứng minh nguyên nhân là CI?
2. **Flaky observed** khác **root cause APP_DEFECT** như thế nào?
3. Khi nào một lỗi trước app launch là `INCONCLUSIVE_INFRA`?
4. Khi nào một network timeout phải được ghi thành bug nghiệp vụ?
5. Vì sao first-run failure rate cần báo riêng với last-verdict pass rate?
6. Nếu có 12 first FAIL trong 100 runs, 9 retry PASS và 3 retry FAIL, các tỷ lệ tương ứng là bao nhiêu?
7. Một test chạy 20 attempts FAIL 3 lần có được coi là “ổn định” không?
8. Vì sao `Thread.sleep(5000)` không phải giải pháp dài hạn cho flaky Compose/XCUITest?
9. `Compose waitForIdle` có tự chờ mọi HTTP background không?
10. Tại sao cần shared TestScheduler khi test Kotlin coroutines?
11. Khi WorkManager không chạy ngay do network constraint, phải assert gì?
12. Vì sao simulator iOS PASS không thay physical camera test?
13. Khi A logout và B login, callback cũ của A phải kiểm tra những trường nào?
14. `op-73` retry ba lần có được tạo ba `BB-73` không?
15. Khi test X→Y fail nhưng Y chạy riêng PASS, nên nghi vấn gì?
16. Nếu CI đổi app build giữa attempts, có thể tính là cùng một flaky history không?
17. Quarantine khác delete/skip test vĩnh viễn như thế nào?
18. Có thể waive P0 privacy test vì chỉ fail 1/100 không?
19. Khi Firebase Test Lab báo inconclusive, cần thu những evidence gì?
20. 20 PASS liên tiếp có chứng minh xác suất FAIL thực bằng 0 không?

**Hướng tự đối chiếu:** (1) có thể là race app; (2) signal vs cause; (3) runner/lab failure có evidence; (4) app mất file/lặp receipt/sai quyền; (5) retry che fail; (6) 12%, 75%, 13,39%; (7) không, 15% empirical FAIL; (8) timing vẫn thay đổi; (9) không; (10) virtual time phải thống nhất; (11) outbox/invariants, không dispatch wall-clock tùy ý; (12) hardware/OS behavior khác; (13) owner/session epoch/current authorization; (14) không, một receipt; (15) shared state/fixture/teardown rồi xác minh user flow; (16) không; (17) có owner/timebox/replacement; (18) không; (19) app-start state, device/OS/lab log, provider status và run ID; (20) không.

**Kết luận:** quản lý flaky test không phải “chạy lại đến khi pipeline xanh”. Một chiến lược kiểm thử di động đáng tin cậy phải **giữ tất cả attempts**, gắn đúng build/thiết bị/OS, phân biệt **test harness, test data, lab và dependency** với **lỗi ứng dụng/backend thực**, sử dụng đồng bộ/clock có thể điều khiển và thí nghiệm tái hiện có kiểm soát. Quarantine chỉ có giá trị khi **giới hạn thời gian, có người chịu trách nhiệm và không làm mất coverage trọng yếu**. Đặc biệt với dữ liệu nhạy cảm và workflow offline trên Android/iOS, một lần rò chứng từ A sang B hoặc một lần tạo trùng `BB-73` là tín hiệu **P0 phải sửa**, không thể bị xóa bởi mười lần retry PASS.

