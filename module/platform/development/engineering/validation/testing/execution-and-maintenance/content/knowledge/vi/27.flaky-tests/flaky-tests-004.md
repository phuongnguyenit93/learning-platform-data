# Chạy lặp lại có kiểm soát để thu thập bằng chứng

Một test pass khi chạy lại chưa chứng minh lỗi trước đó đã biến mất. Kết quả có thể thay đổi vì seed, thứ tự test, trạng thái dữ liệu, worker, thời điểm, tải hệ thống hoặc dependency. Nếu chỉ bấm Retry đến khi xanh, nhóm có thể che mất failure đầu tiên và không biết xác suất lỗi thực sự.

Chạy lặp lại có kiểm soát là một thí nghiệm có mục tiêu: xác định yếu tố nào được giữ cố định, yếu tố nào được thay đổi, số lần chạy cần thiết và bằng chứng phải lưu cho từng lần. Mỗi lần chạy cần có định danh riêng, command và cấu hình rõ ràng, kết quả first-attempt được bảo toàn, cùng log và artifact đủ để so sánh.

## 1. Mục tiêu của việc chạy lặp lại

Chạy lặp lại giúp trả lời một hoặc nhiều câu hỏi:
- Failure có tái diễn khi giữ nguyên source, dữ liệu, seed và cấu hình không?
- Failure có phụ thuộc seed hoặc dữ liệu ngẫu nhiên không?
- Test có chỉ fail khi chạy sau một test khác không?
- Test có chỉ fail khi nhiều worker hoặc thread chạy đồng thời không?
- Kết quả có khác giữa cùng một JVM và process mới không?
- Failure có tập trung ở một runner, OS, JDK hoặc dependency version không?
- Tỷ lệ failure quan sát được là bao nhiêu trong một số lần chạy đã định?
- Bằng chứng nào cho thấy thay đổi vừa thực hiện đã giảm flakiness?

Mục tiêu không phải là tạo thật nhiều lần chạy. Mục tiêu là chọn số lần và điều kiện đủ để kiểm tra giả thuyết, sau đó lưu lại kết quả có thể truy vết.

### 1.1. Phân biệt rerun, retry và repeated execution

| Khái niệm | Hành vi | Rủi ro khi dùng để điều tra |
|---|---|---|
| Rerun | Chạy lại test hoặc job sau khi lần trước kết thúc | Có thể dùng dữ liệu, process hoặc môi trường mới |
| Retry trong test runner | Framework tự chạy lại test fail trong cùng execution/job | Có thể che first-attempt failure nếu chỉ xem kết quả cuối |
| Retry trong application | Code thử lại request/thao tác khi gặp lỗi | Có thể thay đổi side effect hoặc trạng thái dữ liệu |
| Repeated execution có kiểm soát | Tạo nhiều run/attempt có kế hoạch và metadata riêng | Cần quản lý số lần, đầu vào và artifact |
| Stress/load run | Tăng tải hoặc concurrency để tìm lỗi về tài nguyên | Không còn là phép đo lặp đơn giản nếu tải thay đổi nhiều yếu tố |

Một test pass sau retry vẫn phải được ghi là fail-then-pass. Không gộp nó thành pass sạch. Với mục tiêu thu thập bằng chứng, nên lưu mỗi lần chạy như một execution riêng để biết chính xác lần nào fail, lần nào pass và điều kiện nào đã thay đổi.

## 2. Định nghĩa thí nghiệm trước khi chạy

Trước khi lặp lại, viết câu hỏi và giả thuyết có thể kiểm tra.

Ví dụ:
- Giả thuyết A: test chỉ flaky khi chạy song song vì fixture dùng chung.
- Giả thuyết B: test phụ thuộc dữ liệu sinh ngẫu nhiên; một số seed tạo ra trạng thái biên.
- Giả thuyết C: failure xuất hiện khi chạy trong cùng JVM sau nhiều test vì static state không được reset.
- Giả thuyết D: timeout chỉ xuất hiện trên runner có CPU contention.
- Giả thuyết E: service trả response chậm theo thời điểm, khiến test vượt deadline.

Mỗi giả thuyết cần chỉ rõ:
1. Điều kiện được giữ nguyên.
2. Biến duy nhất được thay đổi trong thí nghiệm.
3. Test hoặc scenario được chạy.
4. Số lần chạy và lý do chọn số lần.
5. Metric/evidence dùng để đánh giá.
6. Điều kiện dừng hoặc bước tiếp theo.

Không thay seed, worker count, dependency version và timeout cùng lúc. Nếu kết quả đổi, sẽ không thể xác định yếu tố nào gây ra khác biệt.

### 2.1. Ma trận biến kiểm soát

| Nhóm | Ví dụ | Cách kiểm soát |
|---|---|---|
| Source | Commit, patch, generated source | Pin commit và lưu diff |
| Command | Module, test selector, profile | Lưu command line đầy đủ |
| Test data | Fixture, snapshot, seed | Reset hoặc tạo namespace riêng |
| Config | Timeout, retry, feature flag | Lưu resolved config đã redaction |
| Runtime | JDK, OS, browser, build tool | Pin version/image digest |
| Dependency | Database, API, broker, service | Ghi version và trạng thái |
| Ordering | Thứ tự test, randomized order | Lưu danh sách và seed |
| Parallelism | Worker, thread pool, shard | Ghi concurrency chính xác |
| Time | Clock, timezone, locale | Cố định nếu phù hợp hoặc ghi lại |
| Infrastructure | Runner, CPU/RAM, network | Ghi loại runner và resource metrics |

Đầu vào cần được pin theo khả năng thực tế. Nếu một dependency bên ngoài không thể cố định, ghi rõ version hoặc trạng thái quan sát được và coi đó là yếu tố chưa kiểm soát.

## 3. Bảo toàn failure đầu tiên

Trước lần chạy lặp lại đầu tiên, đóng băng bằng chứng của attempt fail:
- Test report gốc và exit code.
- Console log, application log và service log.
- Stack trace, assertion message và test ID.
- Screenshot, video, trace hoặc network evidence nếu có.
- Test Run ID, Test Execution ID, Attempt ID, worker và shard.
- Commit SHA, branch, staged/unstaged diff và untracked file liên quan.
- Command, working directory, profile và JVM arguments.
- Data seed, order seed, fixture revision và trạng thái dữ liệu trước test.
- Runtime, dependency version và runner metadata.

Không để rerun ghi đè report của attempt đầu. Tạo thư mục riêng theo run và attempt. Nếu pipeline chỉ upload artifact cuối cùng, cần bảo đảm attempt đầu đã được lưu trước khi tiếp tục.

### 3.1. Dùng định danh riêng cho từng lần chạy

Một quy ước có thể là:
 
```text
experiment_id: flaky-ORDER-1042
test_run_id: run-20261211-001
execution_id: OrderServiceTest.createsOrder
attempt_id: attempt-01
worker_id: worker-2
seed: 1042
mode: same-seed-parallel
```

Các giá trị trên chỉ minh họa. Trong hệ thống thật, mỗi lần chạy phải có Test Run ID và Attempt ID duy nhất. experiment_id liên kết các lần chạy cùng một thí nghiệm; attempt_id phân biệt từng execution.

## 4. Chạy cùng đầu vào để kiểm tra tính ổn định

Đây là thí nghiệm cơ bản nhất: giữ source, command, data, seed, config, dependency và execution mode giống nhau; chỉ tạo run mới.

Mục tiêu là xem failure có lặp lại trong cùng điều kiện hay không. Nếu test fail liên tục với cùng assertion, có thể là regression xác định hoặc fixture luôn tạo ra điều kiện lỗi. Nếu lúc fail lúc pass, có bằng chứng về tính không ổn định nhưng vẫn cần tìm yếu tố biến thiên chưa được kiểm soát.

### 4.1. Chạy cùng seed

Giữ seed giúp tái tạo cùng dữ liệu ngẫu nhiên hoặc thứ tự ngẫu nhiên, nếu test harness thực sự dùng seed đó. Ghi seed được truyền và seed thực tế mà test log ra; một property bị bỏ qua có thể khiến các lần chạy dùng seed mặc định khác nhau.

Chạy cùng seed nhiều lần có ích để kiểm tra:
- Race condition không phụ thuộc seed.
- Shared state giữa execution.
- Dependency timing.
- Resource contention.
- Process/JVM lifecycle.
- Tính ổn định của test khi cùng input.

Cùng seed không bảo đảm toàn bộ môi trường giống nhau. Clock, network, scheduling, CPU load và service state vẫn có thể thay đổi.

### 4.2. Chạy process mới và cùng process

Hai cách lặp lại trả lời câu hỏi khác nhau:

| Chế độ | Cách chạy | Có thể phát hiện |
|---|---|---|
| Process mới mỗi lần | Khởi chạy JVM/runner mới cho mỗi attempt | Phụ thuộc process startup, config và environment |
| Cùng JVM, lặp test | Chạy cùng test nhiều lần trong một process | Static state, cache, ThreadLocal và resource leak |
| Cùng suite, lặp test class | Chạy suite hoặc class nhiều vòng | State tích lũy giữa test |
| Cùng worker, nhiều task | Giữ worker sống qua nhiều task | Lifecycle và cleanup giữa task |
| Runner mới mỗi lần | Chuyển attempt sang runner instance khác | Khác biệt giữa host hoặc image |

Nếu failure chỉ xuất hiện ở vòng thứ 5 trong cùng JVM, khởi chạy JVM mới cho mỗi lần có thể che dấu vấn đề tích lũy. Ngược lại, nếu failure chỉ xuất hiện ở startup, lặp test method trong cùng process không kiểm tra đúng điều kiện.

## 5. Thay đổi một biến để tìm điều kiện gây lỗi

Sau khi có baseline cùng đầu vào, chọn một yếu tố cần kiểm tra và thay riêng yếu tố đó.

Ví dụ:
- Giữ seed, thay worker count từ 1 lên 4.
- Giữ worker count, thay order seed.
- Giữ data snapshot, chạy process mới thay vì reuse JVM.
- Giữ mọi thứ, đổi runner image hoặc JDK.
- Giữ source và data, đổi dependency sandbox.
- Giữ concurrency, thay timeout để xem failure có phải do deadline không.

| Thí nghiệm | Biến thay đổi | Những yếu tố cần giữ |
|---|---|---|
| Baseline | Không thay đổi | Tất cả đầu vào đã ghi |
| Seed sweep | Data/order seed | Source, config, worker, dependency |
| Parallel check | Worker/thread count | Seed, fixture, source và dependency |
| Order check | Test order | Source, data, config và worker count |
| Process lifecycle | Fresh JVM vs reused JVM | Test, data, seed và runtime |
| Environment comparison | Runner/OS/JDK | Source, command, data và config |
| Dependency comparison | Service version hoặc sandbox | Source, test, seed và runner |

Khi một biến thay đổi, ghi lại giá trị cũ/mới và lý do. Không dùng kết quả của thí nghiệm đã thay nhiều yếu tố để khẳng định một nguyên nhân duy nhất.

## 6. Kiểm tra seed và dữ liệu ngẫu nhiên

Nếu test dùng random input, phải ghi seed để tái tạo một trường hợp cụ thể. Sau đó tách hai mục tiêu:
- **Replay seed:** chạy lại chính seed gây failure để xác minh có thể tái hiện.
- **Seed sweep:** chạy nhiều seed khác nhau để tìm phạm vi dữ liệu tạo lỗi.

Ví dụ:
 
```text
baseline_seed = 1042
replay_seeds = [1042, 1042, 1042]
sweep_seeds = [1043, 1044, 1045, 1046, 1047]
```

Không dùng danh sách trên như quy tắc cố định; chọn số seed theo chi phí và độ hiếm của điều kiện cần phát hiện. Với property-based testing, lưu seed và shrunk counterexample nếu framework cung cấp. Counterexample thu nhỏ thường giúp hiểu điều kiện lỗi rõ hơn dữ liệu ngẫu nhiên ban đầu.

### 6.1. Kiểm tra seed có thật sự được áp dụng

- Log seed ở đầu test run.
- Xác nhận property/environment variable được test harness đọc.
- Kiểm tra test framework có seed riêng cho order và data hay không.
- Lưu thuật toán sinh dữ liệu và version của thư viện random.
- Lưu test ID cùng seed nếu seed được dẫn xuất theo test.
- Xác minh lần replay có cùng input đã sinh.

Nếu test không log seed thực tế, việc ghi seed trong command line chưa đủ để chứng minh test đã dùng giá trị đó.

## 7. Kiểm tra thứ tự test và shared state

Một test có thể pass khi chạy riêng nhưng fail sau một test khác vì test trước không cleanup, thay đổi static state, ghi dữ liệu dùng chung hoặc để lại message trong queue.

Thí nghiệm:
1. Chạy test lỗi riêng lẻ với baseline.
2. Chạy lại cả suite cùng thứ tự và seed.
3. Lưu danh sách test chạy trước test lỗi.
4. Chạy chuỗi test nghi vấn theo đúng thứ tự.
5. Thử đảo thứ tự có kiểm soát.
6. Giảm dần số test trước bằng delta debugging.
7. Kiểm tra fixture, static field, cache, ThreadLocal, database và external resource.

Nếu test chỉ fail sau một test cụ thể, lưu cả hai test cùng trạng thái dữ liệu giữa chúng. Việc chạy test lỗi riêng lẻ có thể không tái tạo được trạng thái mà test trước đã để lại.

## 8. Kiểm tra concurrency và race condition

Để phát hiện race condition, cần giữ cùng dữ liệu và tăng concurrency theo các mức có kiểm soát. Ví dụ chạy với 1, 2 và 4 worker; không nhảy đồng thời từ 1 lên 32 vì sẽ khó biết ngưỡng xuất hiện failure.

Với mỗi mức, ghi:
- Worker count và thread pool size.
- Shard assignment và test order.
- Số request/task đồng thời.
- Database connection, lock wait và queue depth.
- CPU, memory, network và service latency.
- Failure count, timeout và first-attempt result.

Test song song cần dữ liệu và resource được cô lập. Nếu mọi worker cùng ghi một customer, file hoặc queue, failure có thể là test interference chứ không phải race trong production code. Cần ghi rõ resource nào được chia sẻ và resource nào có namespace riêng.

### 8.1. Tăng tải từng nấc

Ví dụ ma trận:
 
| Mức | Worker | Mục đích |
|---|---:|---|
| W1 | 1 | Baseline tuần tự |
| W2 | 2 | Kiểm tra tranh chấp mức thấp |
| W4 | 4 | Kiểm tra mức concurrency thông dụng |
| W8 | 8 | Kiểm tra giới hạn tài nguyên nếu môi trường cho phép |

Đây là ví dụ, không phải mức mặc định. Chọn các nấc phù hợp với năng lực runner và dependency. Dừng tăng nếu service đã quá tải hoặc thí nghiệm có thể ảnh hưởng hệ thống dùng chung.

## 9. Chọn số lần chạy dựa trên xác suất phát hiện

Không có số lần lặp cố định phù hợp cho mọi test. Nếu failure hiếm, chạy 5 lần có thể không đủ. Nếu test luôn fail, chỉ cần vài lần để xác nhận tính lặp lại. Chọn số lần dựa trên xác suất failure cần phát hiện và chi phí thực thi.

Giả sử mỗi lần chạy độc lập có xác suất failure là p. Xác suất quan sát được ít nhất một failure sau n lần là:

```text
P(at least one failure) = 1 - (1 - p)^n
```

Nếu muốn xác suất phát hiện ít nhất một failure đạt mức C:

```text
n >= ln(1 - C) / ln(1 - p)
```

Ví dụ muốn có 95% cơ hội quan sát ít nhất một failure:
- Nếu xác suất failure thực là 10%, cần khoảng 29 lần chạy.
- Nếu xác suất failure thực là 5%, cần khoảng 59 lần chạy.
- Nếu xác suất failure thực là 1%, cần khoảng 299 lần chạy.

Đây là tính toán theo mô hình Bernoulli độc lập, cùng xác suất p qua các lần. Trong thực tế, các lần chạy liên tiếp có thể tương quan do cùng runner, cache, database, tải hoặc test order. Vì vậy, số lần trên chỉ là hướng dẫn lập kế hoạch, không bảo đảm phát hiện failure hiếm.

### 9.1. Khi không quan sát thấy failure

Nếu chạy n lần và không thấy failure, không thể kết luận xác suất failure bằng 0. Quy tắc gần đúng 3/n cho cận trên 95% của xác suất failure khi quan sát 0 failure trong n lần độc lập:
 
```text
Approximate 95% upper bound = 3 / n
```

| Số lần chạy không fail | Cận trên gần đúng 95% |
|---:|---:|
| 10 | 30% |
| 30 | 10% |
| 100 | 3% |
| 300 | 1% |

Ví dụ, 30 lần pass liên tiếp vẫn chưa đủ để kết luận test có tỷ lệ failure dưới 1%. Kết quả chỉ cho biết trong mẫu quan sát chưa xuất hiện failure; giới hạn suy luận phụ thuộc giả định độc lập và môi trường thử nghiệm.

### 9.2. Báo cáo tỷ lệ quan sát

Nếu có x failure trong n lần:
 
```text
observed_failure_rate = x / n
observed_pass_rate = (n - x) / n
```

Ví dụ 4 failure trong 50 lần tương ứng tỷ lệ failure quan sát 8%. Khi báo cáo, ghi cả tử số và mẫu số, không chỉ ghi 8% flaky. Nếu mẫu nhỏ hoặc các lần chạy tương quan, tỷ lệ này có độ bất định lớn. Có thể dùng Wilson interval hoặc exact binomial interval để trình bày khoảng tin cậy; không nên diễn giải point estimate như xác suất cố định cho mọi môi trường.

### 9.3. Tính số lần chạy theo ngân sách

Nếu mỗi lần chạy tốn trung bình t phút, n lần chạy cần khoảng n × t worker-minutes cho một worker, chưa tính setup và queue. Với nhiều worker, wall-clock có thể ngắn hơn nhưng chi phí tài nguyên tăng.

Lập ngân sách theo:
- Thời gian test và setup.
- Số runner/worker có thể dùng.
- Tải mà dependency chịu được.
- Dung lượng log và artifact.
- Mức xác suất failure muốn phát hiện.
- Thời hạn điều tra và mức độ nghiêm trọng của defect.

Không chạy hàng trăm lần trên môi trường dùng chung nếu việc đó có thể gây tải hoặc side effect. Có thể dùng sandbox riêng, test stub hoặc replay fixture cho một phần thí nghiệm, nhưng phải ghi rõ khác biệt với môi trường thật.

## 10. Lệnh chạy lặp lại và lưu artifact riêng

Mỗi lần chạy cần có output path riêng. Ví dụ PowerShell cho một test Maven:
 
```powershell
$experimentId = "flaky-order-1042"
$testSelector = "OrderServiceTest#createsOrder"
$runCount = 10

for ($i = 1; $i -le $runCount; $i++) {
    $attemptId = "attempt-{0:D2}" -f $i
    $runDir = Join-Path "artifacts/$experimentId" $attemptId
    New-Item -ItemType Directory -Force -Path $runDir | Out-Null

    $startedAt = Get-Date -Format o
    & ./mvnw -pl order-service "-Dtest=$testSelector" test *>&1 |
        Tee-Object -FilePath (Join-Path $runDir "console.log")
    $exitCode = $LASTEXITCODE
    $finishedAt = Get-Date -Format o

    [pscustomobject]@{
        ExperimentId = $experimentId
        AttemptId = $attemptId
        StartedAt = $startedAt
        FinishedAt = $finishedAt
        ExitCode = $exitCode
        TestSelector = $testSelector
    } | ConvertTo-Json |
        Set-Content -Encoding utf8 (Join-Path $runDir "manifest.json")
}
```

Đây là mẫu minh họa. Trong dự án thật, cần thêm source revision, seed, runner, config reference và test report path. Đảm bảo mỗi lần chạy reset fixture hoặc dùng namespace riêng theo thiết kế test. Nếu không reset dữ liệu, các lần lặp có thể không còn cùng điều kiện.

Ví dụ Bash:
 
```bash
experiment_id="flaky-order-1042"
test_selector="OrderServiceTest#createsOrder"
run_count=10

for i in $(seq 1 "$run_count"); do
  attempt_id=$(printf 'attempt-%02d' "$i")
  run_dir="artifacts/$experiment_id/$attempt_id"
  mkdir -p "$run_dir"

  started_at=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  ./mvnw -pl order-service "-Dtest=$test_selector" test \
    > "$run_dir/console.log" 2>&1
  exit_code=$?
  finished_at=$(date -u +%Y-%m-%dT%H:%M:%SZ)

  printf '%s\n' \
    "attempt_id=$attempt_id" \
    "started_at=$started_at" \
    "finished_at=$finished_at" \
    "exit_code=$exit_code" \
    "test_selector=$test_selector" \
    > "$run_dir/manifest.txt"
done
```

Shell loop trên chạy từng attempt trong process build riêng. Cần bổ sung seed, fixture reset, tool versions và artifact collection theo harness. Nếu muốn giữ cùng JVM qua nhiều invocation, phải thiết kế một test harness khác và ghi rõ đó là thí nghiệm same-process.

### 10.1. Ví dụ với Gradle

Chạy một test class:
 
```bash
./gradlew :order-service:test \
  --tests "com.example.order.OrderServiceTest" \
  --rerun-tasks
```

--rerun-tasks buộc Gradle thực thi task trong lần gọi đó; nó không phải lệnh chạy lại riêng từng test fail. Để có nhiều attempt độc lập, gọi build trong loop bên ngoài và lưu artifact riêng. Nếu dùng plugin retry, ghi rõ cấu hình plugin, số lần retry và kết quả của từng attempt.

### 10.2. Tách retry tự động khỏi experiment

Retry plugin hữu ích để phát hiện fail-then-pass và giữ pipeline hoạt động, nhưng cần cấu hình report để lưu từng attempt. Trong một experiment, ưu tiên tạo run riêng cho mỗi lần để:
- Mỗi run có log, report và exit code riêng.
- Mỗi lần có thể reset fixture.
- Có thể thay đổi một biến và gắn metadata.
- Không để kết quả pass cuối che mất failure trước đó.

Nếu phải dùng runner retry, lưu cả raw attempt result và final job status.

## 11. Kiểm soát dữ liệu và side effect giữa các lần chạy

Lặp lại một test có thể tạo dữ liệu trùng, gửi message nhiều lần hoặc thay đổi trạng thái dùng chung. Trước khi chạy, xác định:
- Test có idempotent không?
- Có tạo record, order, payment, email hoặc message không?
- Có cleanup sau failure không?
- Fixture có thể reset an toàn không?
- Có dùng namespace theo experiment/attempt không?
- Có dependency thật với side effect không thể đảo ngược không?

Ưu tiên:
1. Database/schema riêng cho experiment hoặc namespace theo run.
2. Fixture có seed và teardown rõ ràng.
3. Stub/sandbox cho side effect bên ngoài khi phù hợp.
4. Snapshot restore trước mỗi attempt nếu cần trạng thái chính xác.
5. Kiểm tra cleanup và số record/message sau mỗi lần.

Không dùng production account hoặc gửi side effect thật chỉ để tăng số lần chạy. Nếu phải test với dependency có side effect, dùng sandbox và giới hạn số lần theo ngân sách được phê duyệt.

## 12. Ghi nhận kết quả và phân loại failure

Mỗi attempt nên có một record tối thiểu:

| Trường | Nội dung |
|---|---|
| Experiment ID | Nhóm các lần chạy cùng thí nghiệm |
| Test Run ID | Định danh pipeline/run |
| Attempt ID | Lần chạy cụ thể |
| Source revision | Commit và patch |
| Test selector | Test/class/suite đã chạy |
| Seed/order | Data seed và test order seed |
| Environment | Runner, OS, JDK, build tool |
| Parallelism | Worker, shard, thread count |
| Data | Fixture revision, snapshot hoặc namespace |
| Result | PASS/FAIL/ERROR/TIMEOUT/ABORTED |
| Failure signature | Assertion, exception, stack hoặc timeout point |
| Duration | Queue/setup/execution/teardown nếu có |
| Evidence | Report, log, trace, screenshot và checksum |

Phân loại failure theo chữ ký:
- Cùng assertion và cùng dữ liệu.
- Cùng exception nhưng stack khác.
- Timeout ở cùng dependency.
- Timeout ở nhiều vị trí khác nhau.
- Setup/teardown failure.
- Runner/infrastructure failure.
- Test bị skip hoặc không được discover.

Hai lần fail cùng exit code chưa chắc cùng nguyên nhân. So sánh failure signature, stack, test state và dependency evidence.

## 13. Phân tích kết quả của một experiment

Một bảng tóm tắt nên thể hiện cả số lần và điều kiện:
 
| Điều kiện | Attempts | Failures | Failure rate quan sát | Nhận xét |
|---|---:|---:|---:|---|
| Cùng seed, 1 worker | 30 | 0 | 0% | Chưa thấy failure trong mẫu |
| Cùng seed, 4 worker | 30 | 4 | 13,3% | Có dấu hiệu phụ thuộc concurrency |
| Seed khác nhau, 1 worker | 30 | 2 | 6,7% | Có thể phụ thuộc dữ liệu/seed |
| Cùng JVM, 10 vòng | 10 | 3 | 30% | Cần kiểm tra state tích lũy |

Các con số trên là ví dụ giả định, không phải dữ liệu thực tế. Không so sánh các dòng như các nhóm độc lập nếu chúng dùng chung runner, database hoặc thời điểm có tương quan. Hãy lưu raw result để người khác có thể tính lại.

### 13.1. Dấu hiệu từ kết quả

- Fail liên tục cùng điều kiện: kiểm tra regression hoặc input luôn gây lỗi.
- Fail rải rác cùng seed: xem timing, race, resource hoặc dependency.
- Chỉ fail với seed nhất định: tìm data boundary và shrink counterexample.
- Chỉ fail khi chạy song song: kiểm tra shared state, lock, database contention và test isolation.
- Chỉ fail trong cùng JVM: kiểm tra static state, cache, ThreadLocal và cleanup.
- Chỉ fail trên một runner: kiểm tra OS, image, CPU, clock, filesystem và network.
- Chỉ fail sau test khác: kiểm tra order dependency và fixture leakage.
- Tỷ lệ fail tăng theo tải: kiểm tra capacity, timeout và retry amplification.

Các dấu hiệu định hướng điều tra; chúng không tự chứng minh root cause. Cần thêm evidence từ stack trace, logs, data state và dependency metrics.

## 14. Giảm nhiễu và tránh kết luận sai

### 14.1. Giữ điều kiện đủ ổn định

- Dùng cùng commit và toolchain.
- Pin container image digest.
- Dùng snapshot/fixture revision xác định.
- Ghi resolved config và secret reference version.
- Ghi seed và test order thực tế.
- Ghi worker count và runner metadata.
- Cố định clock nếu mục tiêu cho phép.
- Đo tải của dependency và runner trong mỗi attempt.

Không thể kiểm soát hết network và scheduling. Hãy ghi lại những biến chưa kiểm soát và giới hạn kết luận.

### 14.2. Tránh shared resource giữa experiment và workload khác

Một experiment chạy nhiều lần có thể làm database nóng, cache thay đổi hoặc queue backlog tăng. Nếu chạy cùng lúc với CI khác, kết quả có thể bị nhiễu. Cô lập namespace và theo dõi resource contention. Nếu không thể cô lập, ghi các workload cạnh tranh và tránh coi tỷ lệ quan sát là đặc tính ổn định của test.

### 14.3. Không dừng ngay khi test pass

Nếu test có failure hiếm, vài lần pass không đủ chứng minh đã hết flakiness. Quy định số lần chạy trước khi bắt đầu hoặc dùng sequential stopping rule được thống nhất trước. Không tiếp tục chạy đến khi có kết quả mong muốn rồi mới dừng; cách đó tạo selection bias.

Nếu cần dừng sớm vì chi phí hoặc rủi ro hạ tầng, ghi lý do và số mẫu đã thu. Kết luận phải phản ánh giới hạn mẫu.

## 15. Đánh giá hiệu quả sau khi sửa flaky test

Để xác nhận fix, so sánh trước/sau trên cùng protocol:
- Cùng test selector và source context tương ứng.
- Cùng số lần chạy hoặc cùng mục tiêu xác suất phát hiện.
- Cùng seed set hoặc seed distribution.
- Cùng concurrency và runner class.
- Cùng fixture và dependency version.
- Cùng cách phân loại first-attempt failure.

Có thể bổ sung một tập điều kiện mở rộng để kiểm tra fix không chỉ tối ưu cho một seed. Nếu trước fix failure chỉ xuất hiện ở 4 worker, sau fix cần lặp lại mức 4 worker và các mức liên quan.

Không so sánh 100 lần chạy trước fix với 5 lần chạy sau fix rồi kết luận tỷ lệ đã giảm mạnh. Báo cáo phải nêu cỡ mẫu và khoảng tin cậy hoặc giới hạn của mẫu.

## 16. Điều kiện dừng và bước tiếp theo

Dừng experiment khi:
- Đã đạt số lần chạy được xác định trước.
- Đã quan sát đủ failure để xác định chữ ký và điều kiện.
- Dependency hoặc runner có nguy cơ quá tải.
- Side effect vượt giới hạn an toàn.
- Evidence đã đủ để chuyển sang phân tích sâu hơn.
- Một biến thể hiện rõ tương quan với failure và cần thí nghiệm xác nhận riêng.

Sau khi dừng:
1. Đóng gói manifest và raw attempt results.
2. Kiểm tra artifact thiếu hoặc bị ghi đè.
3. Tính failure rate và ghi rõ mẫu số.
4. Phân loại điều kiện có/không có failure.
5. Ghi giả thuyết được hỗ trợ và giả thuyết bị bác bỏ.
6. Chọn thí nghiệm kế tiếp hoặc chuyển sang sửa lỗi.
7. Giữ nguyên evidence gốc để audit.

## 17. Mẫu manifest cho repeated-run experiment

Một manifest giúp người khác hiểu protocol và tái tạo cùng điều kiện:
 
```yaml
experiment:
  id: flaky-order-1042
  objective: detect-concurrency-sensitive-failure
  test_selector: OrderServiceTest.createsOrder
  planned_attempts: 30

source:
  revision: 4f2a8d1
  working_tree_clean: true

execution:
  command: "./mvnw -pl order-service -Dtest=OrderServiceTest#createsOrder test"
  jdk: "21"
  worker_count: 4
  process_mode: fresh-jvm
  data_seed: 1042
  order_seed: 8831

environment:
  runner_image: "test-runner@sha256:..."
  database_snapshot: "snapshot-ref-1042"
  config_reference: "ci-test-config-v12"

results:
  attempts_completed: 30
  failures: 4
  passes: 26
  failure_signature: "inventory assertion mismatch"
  artifacts_path: "artifacts/flaky-order-1042/"
```

Các giá trị chỉ minh họa cấu trúc. Manifest thực tế phải được tạo từ dữ liệu quan sát; không tự điền commit, image digest, seed hoặc failure signature nếu chưa có. Nếu một attempt bị hủy, ghi trạng thái riêng và không tính như pass.

## 18. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Bấm Retry đến khi pass | Che first-attempt failure | Lưu từng attempt và kết quả ban đầu |
| Không cố định seed | Không tái tạo input gây lỗi | Log và replay seed |
| Chạy cùng seed rồi kết luận mọi random path đều ổn | Không khảo sát các seed khác | Tách replay seed và seed sweep |
| Thay nhiều biến cùng lúc | Không xác định được yếu tố gây lỗi | Thay một biến mỗi thí nghiệm |
| Chỉ chạy test riêng | Bỏ qua order/shared-state failure | Chạy lại chuỗi hoặc suite gốc |
| Chỉ dùng process mới | Bỏ qua leak/state tích lũy trong JVM | Bổ sung same-process repetition |
| Tăng concurrency quá nhanh | Quá tải dependency và nhiễu kết quả | Tăng từng nấc có kiểm soát |
| Không reset fixture | Các attempt không cùng điều kiện | Snapshot restore hoặc namespace riêng |
| Dùng chung artifact path | Ghi đè evidence | Thư mục riêng theo attempt |
| Chỉ báo tỷ lệ phần trăm | Không thấy cỡ mẫu | Báo failures/attempts và giới hạn thống kê |
| Coi 0 failure là không flaky | Kết luận vượt quá bằng chứng | Nêu cận trên và giả định |
| Chạy đến khi có kết quả mong muốn | Selection bias | Định trước số lần hoặc stopping rule |
| Bỏ qua hạ tầng cạnh tranh | Nhầm tải môi trường với lỗi code | Ghi runner/dependency metrics |

## 19. Checklist chạy lặp lại có kiểm soát

**Thiết kế experiment**
- [ ] Có câu hỏi và giả thuyết cụ thể.
- [ ] Đã xác định biến giữ cố định và biến thay đổi.
- [ ] Đã chọn số lần chạy theo xác suất cần phát hiện và ngân sách.
- [ ] Đã xác định điều kiện dừng trước khi chạy.

**Đầu vào và môi trường**
- [ ] Source revision và patch được ghi lại.
- [ ] Command, selector, profile và runtime version được lưu.
- [ ] Data seed, order seed và fixture revision được ghi.
- [ ] Config đã resolve và secret reference được lưu an toàn.
- [ ] Dependency, runner, OS và concurrency được ghi.
- [ ] Dữ liệu/side effect được cô lập hoặc reset giữa attempt.

**Thực thi và evidence**
- [ ] Mỗi attempt có Test Run ID/Attempt ID riêng.
- [ ] First-attempt failure được bảo toàn.
- [ ] Log, report và artifact có path riêng, không ghi đè.
- [ ] Có exit code, start/end time và duration.
- [ ] Có kết quả raw của mọi attempt, kể cả skipped/aborted.
- [ ] Có metadata để liên kết attempt với experiment gốc.

**Phân tích**
- [ ] Báo cáo failures/attempts và failure rate quan sát.
- [ ] Nêu giới hạn mẫu và giả định độc lập.
- [ ] So sánh failure signature và điều kiện giữa các nhóm.
- [ ] Không kết luận 0 failure đồng nghĩa không flaky.
- [ ] Kết quả sau fix dùng protocol có thể so sánh.
- [ ] Evidence bundle và manifest được lưu để truy vết.

Chạy lặp lại có kiểm soát biến những lần retry rời rạc thành bằng chứng có thể phân tích. Giữ nguyên đầu vào để xác nhận khả năng tái diễn, sau đó thay từng biến như seed, thứ tự, process mode hoặc concurrency để tìm điều kiện gây lỗi. Chọn số lần theo xác suất phát hiện và chi phí, báo cáo cả failures lẫn tổng attempts, bảo toàn first-attempt result và lưu artifact riêng cho từng lần. Kết quả khi đó giúp nhóm đánh giá flakiness bằng dữ liệu, xác định hướng điều tra và kiểm chứng fix mà không che khuất failure ban đầu.
